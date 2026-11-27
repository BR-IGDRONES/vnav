"""Message bus for the service processes (v2, Stage B). ZeroMQ PUB/SUB over IPC sockets in one directory.

Every service owns one PUB socket named after itself. Other services subscribe to the names they consume.
Messages are JSON dicts that carry the schema header (libs/vnav_core/schemas.py, version and source). A message
that fails the schema check is dropped and counted, never passed on. Images do not go through this bus: they use
the shared-memory ring (services/common/shm.py) with this bus only for the frame reference.
"""
from __future__ import annotations

import json
import os
import time

import zmq

SCHEMA = "2.0"


class BusError(RuntimeError):
    pass


def _addr(bus_dir: str, name: str) -> str:
    return f"ipc://{os.path.join(bus_dir, name + '.sock')}"


class Publisher:
    def __init__(self, bus_dir: str, name: str, ctx: zmq.Context | None = None):
        os.makedirs(bus_dir, exist_ok=True)
        self.name = name
        self.ctx = ctx or zmq.Context.instance()
        self.sock = self.ctx.socket(zmq.PUB)
        self.sock.setsockopt(zmq.LINGER, 0)
        self.sock.setsockopt(zmq.SNDHWM, 100)
        path = os.path.join(bus_dir, name + ".sock")
        if os.path.exists(path):
            os.remove(path)
        self.sock.bind(f"ipc://{path}")
        self.seq = 0

    def send(self, msg_type: str, body: dict, health: str = "OK", reason: str = "NONE") -> int:
        self.seq += 1
        now = time.monotonic_ns()
        msg = {"type": msg_type, "header": {"schema": SCHEMA, "seq": self.seq, "source": self.name,
                                           "t_capture_ns": int(body.pop("_t_capture_ns", now)),
                                           "t_publish_ns": now, "health": health, "reason": reason}}
        msg.update(body)
        self.sock.send(json.dumps(msg, sort_keys=True).encode("utf-8"))
        return self.seq

    def close(self) -> None:
        # linger briefly so the last messages (for example a 'crashed' notice) are delivered before the socket closes
        self.sock.setsockopt(zmq.LINGER, 500)
        self.sock.close()


class Subscriber:
    def __init__(self, bus_dir: str, names: list[str], ctx: zmq.Context | None = None):
        self.ctx = ctx or zmq.Context.instance()
        self.sock = self.ctx.socket(zmq.SUB)
        self.sock.setsockopt(zmq.LINGER, 0)
        self.sock.setsockopt(zmq.RCVHWM, 100)
        self.sock.setsockopt(zmq.SUBSCRIBE, b"")
        for n in names:
            self.sock.connect(_addr(bus_dir, n))
        self.rejected = 0
        self.last_seq: dict[str, int] = {}
        self.gaps = 0

    def recv(self, timeout_ms: int = 0) -> dict | None:
        if not self.sock.poll(timeout_ms):
            return None
        raw = self.sock.recv()
        try:
            msg = json.loads(raw)
            h = msg["header"]
            if h["schema"].split(".")[0] != SCHEMA.split(".")[0]:
                raise BusError("major schema mismatch")
            src = h["source"]
            prev = self.last_seq.get(src)
            if prev is not None and h["seq"] > prev + 1:
                self.gaps += h["seq"] - prev - 1
            self.last_seq[src] = h["seq"]
            return msg
        except (ValueError, KeyError, BusError):
            self.rejected += 1
            return None

    def close(self) -> None:
        self.sock.close(0)
