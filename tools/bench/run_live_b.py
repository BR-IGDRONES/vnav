#!/usr/bin/env python3
"""Run the UNMODIFIED sim/v2/live.py on Session 3's SITL lane (ArduPilot instance 8, TCP 5840).

Pattern: load live.py as a module (not edited), then override ONLY two of its functions at run time:
  - start_sitl: launches ArduCopter with -I8 inside a transient systemd user unit named vnav-b-sitl-<stamp>.
    live.py's shutdown calls proc.terminate()/wait()/kill(); the adapter maps those onto systemctl --user stop.
  - connect: connects to tcp:127.0.0.1:5840 only after lane_guard.approve() passes (port in 5840-5879 AND the listener
    belongs to a vnav-b-* unit). The guard runs before every connect attempt.
The lane guard also runs before every SITL launch (check_port).
Everything else (flight logic, criteria, records) is live.py as it is.

Usage: python tools/bench/run_live_b.py --mode nominal --out /srv/victim/sitl_work/b_<tag> [live.py options]
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LIVE = os.path.join(ROOT, "sim", "v2", "live.py")
sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))
import lane_guard as lg  # noqa: E402

INSTANCE = 8
PORT = 5760 + 10 * INSTANCE            # ArduPilot SITL TCP port for instance 8 = 5840
URL = f"tcp:127.0.0.1:{PORT}"

spec = importlib.util.spec_from_file_location("live_unmodified", LIVE)
live = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live)          # the unmodified harness


class UnitProc:
    """Stands in for subprocess.Popen: live.py only uses terminate, wait and kill."""

    def __init__(self, unit: str):
        self.unit = unit

    def _sh(self, *args):
        return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True)

    def terminate(self):
        self._sh("stop", self.unit)

    def kill(self):
        self._sh("kill", "--signal=SIGKILL", self.unit)
        self._sh("stop", self.unit)

    def wait(self, timeout=None):
        t0 = time.time()
        limit = timeout if timeout is not None else 60
        while time.time() - t0 < limit:
            if self._sh("is-active", self.unit).stdout.strip() != "active":
                return 0
            time.sleep(0.5)
        raise subprocess.TimeoutExpired(self.unit, limit)


def start_sitl_lane(work: str):
    lg.check_port(PORT)                                  # lane guard before every launch
    os.makedirs(work, exist_ok=True)
    unit = f"vnav-b-sitl-{int(time.time())}"
    cmd = [live.BIN, "-S", "--model", "+", "--speedup", "1",
           "--home", f"{live.HOME[0]},{live.HOME[1]},{live.HOME[2]},353",
           "--defaults", live.DEFAULTS, "-w", f"-I{INSTANCE}"]
    log = os.path.join(work, "sitl.log")
    r = subprocess.run(["systemd-run", "--user", f"--unit={unit}", "--collect", f"--working-directory={work}",
                        f"--property=StandardOutput=file:{log}", f"--property=StandardError=file:{log}", *cmd],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"systemd-run failed: {r.stderr.strip()}")
    print(f"[lane] SITL launched in unit {unit}.service on instance {INSTANCE}, port {PORT}", flush=True)
    return UnitProc(f"{unit}.service")


def connect_lane(url: str = URL, tries: int = 90):
    if url != URL:
        raise lg.LaneViolation(f"live.py asked for {url}; this wrapper only serves {URL}")
    for _ in range(tries):
        try:
            unit = lg.approve(url)                       # guard before every connect attempt
        except lg.LaneViolation as e:
            if "nothing listens" in str(e):
                time.sleep(1)
                continue
            raise
        print(f"[lane] connect {url} approved (listener owned by {unit})", flush=True)
        return _orig_connect(url, tries=3)
    raise RuntimeError("no SITL listener on the lane; guard did not approve a connection")


_orig_connect = live.connect
live.start_sitl = start_sitl_lane
live.connect = connect_lane

# Wrapper-only conditions (never edit live.py). --haze: the camera view is blended like the matcher haze condition
# (0.6 contrast, level 200). It applies wherever live.py renders a camera view (image VIO and the VPS query).
EXTRA = {}
if "--haze" in sys.argv:
    sys.argv.remove("--haze")
    EXTRA["haze"] = "camera view blended 0.6 with level 200 (tools/matchers/conditions.py haze)"
    _orig_render = live.render_view

    def _hazy_render(*args, **kwargs):
        v = _orig_render(*args, **kwargs).astype(np.float32)
        return np.clip(0.6 * v + 0.4 * 200.0, 0, 255).astype(np.uint8)
    live.render_view = _hazy_render

if __name__ == "__main__":
    out_dir = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    sys.argv[0] = LIVE
    live.main()
    if out_dir and os.path.isdir(out_dir):
        meta = {"code_path": "reference harness sim/v2/live.py unmodified; run by tools/bench/run_live_b.py (lane 5840)",
                "wrapper_conditions": EXTRA, "argv": sys.argv[1:]}
        with open(os.path.join(out_dir, "run_meta.json"), "w") as f:
            json.dump(meta, f, indent=2)
