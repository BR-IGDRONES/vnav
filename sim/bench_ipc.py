#!/usr/bin/env python3
"""IPC cost measurement (v2 transport decision). LABEL: VPS, relative numbers only (not Jetson).

Measures, between two processes on one host:
  A. small messages over ZeroMQ PUB/SUB (a JSON schema message of about 250 bytes), 1 kHz offered rate
  B. full frames 1280x800 uint8 (grey, the OV9281 format) at 60 fps:
     B1 copy through ZeroMQ (serialised bytes)
     B2 shared-memory ring (multiprocessing.shared_memory) with a ZeroMQ doorbell carrying only the slot index
Reports the median and p99 of publish-to-receive latency, and CPU time per frame.
"""
import json
import multiprocessing as mp
import os
import statistics
import time
from multiprocessing import shared_memory

import numpy as np
import zmq

W, H = 1280, 800
FRAME_BYTES = W * H
N_SMALL = 5000
N_FRAMES = 600
RING = 8
PORT_SMALL, PORT_BIG, PORT_DOOR = 5601, 5602, 5603


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def small_pub(n):
    ctx = zmq.Context.instance()
    s = ctx.socket(zmq.PUB); s.bind(f"tcp://127.0.0.1:{PORT_SMALL}")
    time.sleep(0.5)
    for i in range(n):
        msg = {"type": "VioSample", "header": {"schema": "2.0", "seq": i, "source": "vio",
               "t_capture_ns": time.monotonic_ns(), "t_publish_ns": time.monotonic_ns(), "health": "OK", "reason": ""},
               "east_m": 1.0, "north_m": 2.0, "up_m": 3.0, "yaw_rad": 0.1,
               "cov_pos_m2": [0.1, 0, 0, 0, 0.1, 0, 0, 0, 0.1], "features": 120}
        s.send(json.dumps(msg).encode())
        time.sleep(0.001)


def small_sub(q, n):
    ctx = zmq.Context.instance()
    s = ctx.socket(zmq.SUB); s.connect(f"tcp://127.0.0.1:{PORT_SMALL}"); s.setsockopt(zmq.SUBSCRIBE, b"")
    lat = []
    got = 0
    while got < n:
        b = s.recv()
        t = time.monotonic_ns()
        m = json.loads(b)
        lat.append((t - m["header"]["t_capture_ns"]) / 1e6)
        got += 1
    q.put(("small", lat))


def big_zmq_pub(n):
    ctx = zmq.Context.instance()
    s = ctx.socket(zmq.PUB); s.bind(f"tcp://127.0.0.1:{PORT_BIG}"); s.setsockopt(zmq.SNDHWM, 2)
    time.sleep(0.5)
    frame = np.random.randint(0, 255, (H, W), dtype=np.uint8)
    for i in range(n):
        head = np.array([i, time.monotonic_ns()], dtype=np.int64).tobytes()
        s.send_multipart([head, frame.tobytes()], copy=True)
        time.sleep(1 / 60)


def big_zmq_sub(q, n):
    ctx = zmq.Context.instance()
    s = ctx.socket(zmq.SUB); s.connect(f"tcp://127.0.0.1:{PORT_BIG}"); s.setsockopt(zmq.SUBSCRIBE, b"")
    s.setsockopt(zmq.RCVHWM, 2)
    lat = []
    c0 = time.process_time()
    got = 0
    while got < n:
        head, data = s.recv_multipart()
        t = time.monotonic_ns()
        _i, tc = np.frombuffer(head, dtype=np.int64)
        np.frombuffer(data, dtype=np.uint8).reshape(H, W)
        lat.append((t - int(tc)) / 1e6)
        got += 1
    q.put(("big_zmq", lat, (time.process_time() - c0) / got * 1e3))


def shm_pub(n, name_q):
    shm = shared_memory.SharedMemory(create=True, size=RING * FRAME_BYTES)
    name_q.put(shm.name)
    ctx = zmq.Context.instance()
    door = ctx.socket(zmq.PUB); door.bind(f"tcp://127.0.0.1:{PORT_DOOR}"); door.setsockopt(zmq.SNDHWM, 4)
    time.sleep(0.5)
    frame = np.random.randint(0, 255, (H, W), dtype=np.uint8)
    buf = np.ndarray((RING, H, W), dtype=np.uint8, buffer=shm.buf)
    for i in range(n):
        slot = i % RING
        buf[slot] = frame                      # one copy into the shared ring
        door.send(np.array([i, slot, time.monotonic_ns()], dtype=np.int64).tobytes())
        time.sleep(1 / 60)
    time.sleep(0.5)
    shm.close()
    try:
        shm.unlink()
    except FileNotFoundError:
        pass   # already removed by the resource tracker at shutdown


def shm_sub(q, n, name):
    shm = shared_memory.SharedMemory(name=name)
    buf = np.ndarray((RING, H, W), dtype=np.uint8, buffer=shm.buf)
    ctx = zmq.Context.instance()
    s = ctx.socket(zmq.SUB); s.connect(f"tcp://127.0.0.1:{PORT_DOOR}"); s.setsockopt(zmq.SUBSCRIBE, b"")
    lat = []
    c0 = time.process_time()
    got = 0
    while got < n:
        i, slot, tp = np.frombuffer(s.recv(), dtype=np.int64)
        view = buf[slot]                       # zero copy read
        _ = int(view[0, 0])
        t = time.monotonic_ns()
        lat.append((t - int(tp)) / 1e6)
        got += 1
    q.put(("shm", lat, (time.process_time() - c0) / got * 1e3))
    shm.close()


def run(target, *args):
    p = mp.Process(target=target, args=args)
    p.start()
    return p


def main():
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    res = {}
    # A. small messages
    p = ctx.Process(target=small_pub, args=(N_SMALL,)); sub = ctx.Process(target=small_sub, args=(q, N_SMALL))
    sub.start(); time.sleep(0.2); p.start()
    kind, lat = q.get(); p.join(); sub.join()
    res["small_json_zmq"] = {"n": len(lat), "median_ms": round(statistics.median(lat), 4),
                             "p99_ms": round(pct(lat, 99), 4), "max_ms": round(max(lat), 4)}
    print("small", res["small_json_zmq"], flush=True)
    # B1. full frames over zmq
    p = ctx.Process(target=big_zmq_pub, args=(N_FRAMES,)); sub = ctx.Process(target=big_zmq_sub, args=(q, N_FRAMES))
    sub.start(); time.sleep(0.2); p.start()
    kind, lat, cpu = q.get(); p.join(); sub.join()
    res["frame_zmq_copy"] = {"n": len(lat), "median_ms": round(statistics.median(lat), 3),
                             "p99_ms": round(pct(lat, 99), 3), "max_ms": round(max(lat), 3),
                             "cpu_ms_per_frame_receiver": round(cpu, 3)}
    print("zmq frames", res["frame_zmq_copy"], flush=True)
    # B2. shared-memory ring + zmq doorbell
    nq = ctx.Queue()
    p = ctx.Process(target=shm_pub, args=(N_FRAMES, nq))
    p.start(); name = nq.get()
    sub = ctx.Process(target=shm_sub, args=(q, N_FRAMES, name))
    sub.start(); kind, lat, cpu = q.get(); sub.join(); p.join()
    res["frame_shm_doorbell"] = {"n": len(lat), "median_ms": round(statistics.median(lat), 3),
                                 "p99_ms": round(pct(lat, 99), 3), "max_ms": round(max(lat), 3),
                                 "cpu_ms_per_frame_receiver": round(cpu, 3)}
    print("shm frames", res["frame_shm_doorbell"], flush=True)
    res["label"] = "VPS (x86_64, 8 vCPU), relative only; not Jetson"
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "ipc_bench_vps.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(res, f, indent=2)
    print("wrote", out)


if __name__ == "__main__":
    main()
