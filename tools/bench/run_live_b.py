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

import fcntl
import importlib.util
import json
import math
import os
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LIVE = os.path.join(ROOT, "sim", "v2", "live.py")
LANE_LOCK = "/srv/victim/sitl_work/.lane_5840.lock"   # held for the whole flight; one flight on this lane at a time
_LANE_FH = None


def acquire_lane_lock():
    """Refuse to start if another process holds the lane. Held until this process exits."""
    global _LANE_FH
    os.makedirs(os.path.dirname(LANE_LOCK), exist_ok=True)
    fh = open(LANE_LOCK, "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit(f"lane 5840 is busy: lock {LANE_LOCK} is held by another run; refusing to start")
    fh.write(f"pid {os.getpid()} started {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    fh.flush()
    _LANE_FH = fh                                         # keep the file open: the lock lasts as long as it is open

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


WP_SPD_UP_CMS = None   # set by --wp-spd-up; boot-time override (climb speed for guided takeoff)


def start_sitl_lane(work: str):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    from sim.v2.split.lanelock import hold_lane          # lane lock (Session 1, 28 Nov): one run per lane
    hold_lane(PORT, tag="algo-b run_live_b")             # refuses if the algo-b lane is already held; held until exit
    os.environ["VNAV_LANE_HELD"] = "1"                   # live.py runs in this process: it must not take the integration lane
    lg.check_port(PORT)                                  # lane guard before every launch
    os.makedirs(work, exist_ok=True)
    unit = f"vnav-b-sitl-{int(time.time())}"
    defaults = live.DEFAULTS
    if WP_SPD_UP_CMS is not None:
        ov = os.path.join(work, "wrapper_overrides.parm")
        with open(ov, "w") as f:
            f.write(f"WP_SPD_UP {WP_SPD_UP_CMS}\n")
        defaults = f"{live.DEFAULTS},{ov}"              # ArduPilot loads the comma-separated list in order
    cmd = [live.BIN, "-S", "--model", "+", "--speedup", "1",
           "--home", f"{live.HOME[0]},{live.HOME[1]},{live.HOME[2]},353",
           "--defaults", defaults, "-w", f"-I{INSTANCE}"]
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
if "--wp-spd-up" in sys.argv:
    i = sys.argv.index("--wp-spd-up")
    WP_SPD_UP_CMS = float(sys.argv[i + 1])
    del sys.argv[i:i + 2]
    EXTRA["wp_spd_up_cms"] = (f"WP_SPD_UP={WP_SPD_UP_CMS} cm/s at boot (default 250): climb speed of guided takeoff, "
                              "so the climb to 90 % of the cruise height fits the harness 90 s takeoff window")
def _pop(flag, n):
    """Remove a wrapper-only flag and its n values from sys.argv; return the values (or None)."""
    if flag not in sys.argv:
        return None
    i = sys.argv.index(flag)
    vals = sys.argv[i + 1:i + 1 + n]
    assert len(vals) == n, f"{flag} needs {n} value(s)"
    del sys.argv[i:i + 1 + n]
    return vals


_map_shift = _pop("--map-shift", 1)   # GLOBAL map georeferencing shift (not a look-alike)
_vbore = _pop("--verify-after-boresight", 0)   # fix the reference order: correct fe by the boresight BEFORE verify()
_vlog = _pop("--log-vps-verdicts", 0)   # diagnostic: every verify() verdict to vps_verdicts.jsonl in --out
_win_fp = _pop("--window-footprint", 0)   # VPS window = camera footprint + 6 sigma (wrapper override, see docs)
_periodic = _pop("--periodic-map", 3)   # SYNTHETIC look-alike field: PERIOD_M E0 E1 (map only)
_duplicate = _pop("--duplicate", 4)   # SRC_E SRC_N OFFSET_M SIZE_M: copy a map patch OFFSET_M east (map only)
_vps_block = _pop("--vps-block", 2)
_cam_stall = _pop("--cam-stall", 2)
if _map_shift is not None:
    shift_m = float(_map_shift[0])
    EXTRA["map_georeferencing_shift"] = (f"GLOBAL map georeferencing error: the whole map raster is shifted {shift_m} m east; "
                                         "the camera world is unchanged. Not a look-alike: every match is consistent with the shifted map.")
    _OrigWorld = live.World

    class LookAlikeWorld(_OrigWorld):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            px = int(round(shift_m / self.r))
            self.raster = np.roll(self.raster, px, axis=1).copy()   # the map is shifted east; the camera is not
    live.World = LookAlikeWorld

if _vbore is not None:
    _bore_mode = sys.argv[sys.argv.index("--boresight-mode") + 1] if "--boresight-mode" in sys.argv else "calibrated"
    _bore_deg = float(sys.argv[sys.argv.index("--boresight-deg") + 1]) if "--boresight-deg" in sys.argv else 1.5
    _resid = float(np.random.default_rng(3).normal(0.0, 0.2))          # the harness's own calibration residual
    _bore_est = (_bore_deg + _resid) if _bore_mode == "calibrated" else 0.0
    _pre_orig_verify = live.verify

    def _verify_after_bore(m, agl, grazing, pe, pn, psig, fe, fn, p):
        return _pre_orig_verify(m, agl, grazing, pe, pn, psig,
                                fe - agl * math.tan(math.radians(_bore_est)), fn, p)
    live.verify = _verify_after_bore
    EXTRA["verify_after_boresight"] = (
        f"fix corrected by the boresight estimate ({_bore_est:.3f} deg) BEFORE verify(). The reference harness calls "
        "verify() on the uncorrected fix and corrects after acceptance, so at 3 km (78 m shift) every fix fails the "
        "prior gate. Wrapper override; the harness's own correction after acceptance is unchanged. Needed fix for services/vps.")

if _vlog is not None:
    _orig_verify = live.verify
    _vout = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "/tmp"
    os.makedirs(_vout, exist_ok=True)
    _vfile = os.path.join(_vout, "vps_verdicts.jsonl")

    def _logged_verify(m, agl, grazing, pe, pn, psig, fe, fn, p):
        v = _orig_verify(m, agl, grazing, pe, pn, psig, fe, fn, p)
        with open(_vfile, "a") as f:
            f.write(json.dumps({"agl": round(float(agl), 1), "inliers": int(m.inliers), "total": int(m.total),
                                "scale": round(float(m.scale), 3), "rot_deg": round(float(m.rotation_deg), 2),
                                "prior_sigma": round(float(psig), 2),
                                "fix_minus_prior_m": round(math.hypot(fe - pe, fn - pn), 2),
                                "accepted": bool(v.accepted), "reason": v.reason}) + "\n")
        return v
    live.verify = _logged_verify

if _win_fp is not None:
    WIN_CAP_M = 2600.0
    _FP = {"agl": None, "f": None}
    _orig_render_fp = live.render_view

    def _render_recording(world, e, n, agl, f_px, *a, **k):
        _FP["agl"], _FP["f"] = float(agl), float(f_px)
        return _orig_render_fp(world, e, n, agl, f_px, *a, **k)
    live.render_view = _render_recording

    def _widen(orig_map_window):
        def map_window(self, e, n, half_m):
            agl, f = _FP["agl"], _FP["f"]
            if agl:
                fp_half = 0.5 * 640 * agl / f                       # half of the long footprint axis, m
                sigma = max(0.0, (half_m - 109.0) / 3.0)            # the harness uses half = 3 sigma + 109
                half_m = min(WIN_CAP_M, max(half_m, fp_half + 6.0 * sigma + 20.0))
            return orig_map_window(self, e, n, half_m)
        return map_window
    import sim.v2.world as _w, sim.v2.world_raster as _wr
    _w.World.map_window = _widen(_w.World.map_window)
    _wr.RasterWorld.map_window = _widen(_wr.RasterWorld.map_window)
    EXTRA["vps_window_footprint"] = (
        "VPS window = camera footprint half-width + 6 sigma (+20 m), capped at 2600 m half (wrapper override; "
        "the reference uses 3 sigma + 109 m capped at 400 m, which is smaller than the footprint at 3 km on a 10 m/px map). "
        "A needed change to services/vps for Session 1.")

if _periodic is not None:
    per_m, e0m, e1m = (float(v) for v in _periodic)
    EXTRA["synthetic_periodic_field"] = (
        f"SYNTHETIC look-alike trap (map only): the map between E={e0m} and E={e1m} m is a {per_m:.0f} m block repeated "
        "exactly along east (repeating crop rows / a regular grid). The camera world is the unchanged texture; the true "
        "area is one of the identical copies.")
    _OrigWorld3 = live.World

    class PeriodicWorld(_OrigWorld3):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            c0 = int(round((e0m - self.E0) / self.r))
            c1 = int(round((e1m - self.E0) / self.r))
            P = int(round(per_m / self.r))
            R = self.raster.copy()
            for c in range(c0, min(c1, R.shape[1])):
                R[:, c] = self.raster[:, c0 + ((c - c0) % P)]
            self.raster = R
    live.World = PeriodicWorld

if _duplicate is not None:
    se, sn, off, size = (float(v) for v in _duplicate)
    EXTRA["true_lookalike_duplicate"] = (
        f"map only: the {size:.0f} m patch centred at E={se}, N={sn} is copied {off:.0f} m east (duplicate of the true area, "
        "same texture; the camera world is unchanged). A TRUE look-alike, not a georeferencing shift.")
    _OrigWorld2 = live.World

    class DuplicateWorld(_OrigWorld2):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            r = self.r
            sx, sy = self.px_of(se - size / 2, sn + size / 2)     # top-left pixel of the source patch
            dx, dy = self.px_of(se + off - size / 2, sn + size / 2)
            n = int(round(size / r))
            sx, sy, dx, dy = int(round(sx)), int(round(sy)), int(round(dx)), int(round(dy))
            self.raster = self.raster.copy()
            self.raster[dy:dy + n, dx:dx + n] = self.raster[sy:sy + n, sx:sx + n]
    live.World = DuplicateWorld

if _vps_block is not None:
    b0, bn = int(_vps_block[0]), int(_vps_block[1])
    EXTRA["vps_block"] = (f"SIFT returns no match for VPS attempts {b0} to {b0 + bn - 1} (1 attempt per s): short-loss / F1 injection")
    _OrigSift = live.SiftBackend
    _attempts = {"n": 0}

    class BlockingSift(_OrigSift):
        def match(self, query, window):
            _attempts["n"] += 1
            if b0 <= _attempts["n"] < b0 + bn:
                return None
            return super().match(query, window)
    live.SiftBackend = BlockingSift

if _cam_stall is not None:
    c0, cn = int(_cam_stall[0]), int(_cam_stall[1])
    EXTRA["cam_stall"] = (f"camera repeats its last frame for ticks {c0} to {c0 + cn - 1}: F4 camera-stall injection (image VIO)")
    _OrigRender = live.render_view
    _frames = {"n": 0, "last": None}

    def _stalling_render(*a, **k):
        _frames["n"] += 1
        if c0 <= _frames["n"] < c0 + cn and _frames["last"] is not None:
            return _frames["last"]
        _frames["last"] = _OrigRender(*a, **k)
        return _frames["last"]
    live.render_view = _stalling_render

if "--haze" in sys.argv:
    sys.argv.remove("--haze")
    EXTRA["haze"] = "camera view blended 0.6 with level 200 (tools/matchers/conditions.py haze)"
    _orig_render = live.render_view

    def _hazy_render(*args, **kwargs):
        v = _orig_render(*args, **kwargs).astype(np.float32)
        return np.clip(0.6 * v + 0.4 * 200.0, 0, 255).astype(np.uint8)
    live.render_view = _hazy_render

if __name__ == "__main__":
    acquire_lane_lock()
    out_dir = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    sys.argv[0] = LIVE
    live.main()
    if out_dir and os.path.isdir(out_dir):
        meta = {"code_path": "reference harness sim/v2/live.py unmodified; run by tools/bench/run_live_b.py (lane 5840)",
                "wrapper_conditions": EXTRA, "argv": sys.argv[1:]}
        with open(os.path.join(out_dir, "run_meta.json"), "w") as f:
            json.dump(meta, f, indent=2)
