"""Field recording mode (Session 1, 28 Nov 2026). One clock (CLOCK_MONOTONIC on the companion, nanoseconds) for every stream:
camera frames (raw, lossless: one .npy per frame, uncompressed, with the sensor timestamp, frame number and exposure in an index),
IMU (>= 200 Hz), GPS, rangefinder, and the flight controller's time sync (its time_boot_ms against the companion clock, so the
dataflash can be aligned). A post-landing data-quality check reads the index and the streams and writes a report.

SITL test only: the streams are what the simulator and the split flight produce. Real sensor rates and exposure are measured
on the Jetson (docs/jetson_handoff.md). The thresholds below are targets."""
from __future__ import annotations

import json
import os
import time

import numpy as np

IMU_MIN_HZ = 200.0          # target: the IMU stream must reach 200 Hz
FRAME_GAP_MAX = 2           # target: frame numbers with a gap of more than 2 are reported
TIME_SYNC_MAX_MS = 5.0      # target: the FC time offset must be stable to 5 ms


class FieldRecorder:
    def __init__(self, root: str):
        self.root = root
        self.frames_dir = os.path.join(root, "frames")
        os.makedirs(self.frames_dir, exist_ok=True)
        self.index = open(os.path.join(root, "frames.jsonl"), "a", encoding="utf-8")
        self.streams = {k: open(os.path.join(root, f"{k}.jsonl"), "a", encoding="utf-8")
                        for k in ("imu", "gps", "rangefinder", "timesync")}
        self.frame_no = 0

    def frame(self, image: np.ndarray, sensor_t_ns: int, exposure_us: float | None = None,
              frame_no: int | None = None) -> int:
        """Store one frame losslessly. frame_no is the SENSOR's frame counter (a dropped frame shows as a gap); the local
        counter is used only when the caller has none."""
        n = self.frame_no if frame_no is None else int(frame_no)
        self.frame_no = n + 1
        np.save(os.path.join(self.frames_dir, f"{n:08d}.npy"), np.ascontiguousarray(image))
        rec = {"frame": n, "sensor_t_ns": int(sensor_t_ns), "mono_ns": time.monotonic_ns(),
               "exposure_us": exposure_us, "shape": list(image.shape), "dtype": str(image.dtype)}
        self.index.write(json.dumps(rec) + "\n")
        return n

    def sample(self, stream: str, t_ns: int, **values) -> None:
        """An IMU, GPS, rangefinder or time-sync sample on the companion clock."""
        self.streams[stream].write(json.dumps({"t_ns": int(t_ns), **values}) + "\n")

    def close(self) -> None:
        self.index.close()
        for f in self.streams.values():
            f.close()


def _read(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def quality_check(root: str) -> dict:
    """Post-landing data-quality report: frame gaps and timestamp order, IMU rate, GPS and rangefinder presence, and the FC time
    sync stability. Returns a dict with a 'pass' flag and the measured values (never a guessed value)."""
    frames = _read(os.path.join(root, "frames.jsonl"))
    imu = _read(os.path.join(root, "imu.jsonl"))
    gps = _read(os.path.join(root, "gps.jsonl"))
    rng = _read(os.path.join(root, "rangefinder.jsonl"))
    sync = _read(os.path.join(root, "timesync.jsonl"))
    rep = {"frames": len(frames), "imu": len(imu), "gps": len(gps), "rangefinder": len(rng), "timesync": len(sync)}
    nums = [f["frame"] for f in frames]
    gaps = [b - a - 1 for a, b in zip(nums, nums[1:]) if b - a - 1 > 0]
    rep["frame_gap_max"] = max(gaps) if gaps else 0
    rep["frame_gaps_over_limit"] = sum(1 for g in gaps if g > FRAME_GAP_MAX)
    st = [f["sensor_t_ns"] for f in frames]
    rep["sensor_time_monotonic"] = all(b > a for a, b in zip(st, st[1:]))
    if len(imu) >= 2:
        span = (imu[-1]["t_ns"] - imu[0]["t_ns"]) / 1e9
        rep["imu_hz"] = round((len(imu) - 1) / span, 1) if span > 0 else None
    else:
        rep["imu_hz"] = None
    off = [s["fc_minus_companion_ms"] for s in sync if "fc_minus_companion_ms" in s]
    rep["timesync_spread_ms"] = round(max(off) - min(off), 3) if off else None
    rep["pass"] = bool(frames and rep["frame_gaps_over_limit"] == 0 and rep["sensor_time_monotonic"]
                       and rep["imu_hz"] is not None and rep["imu_hz"] >= IMU_MIN_HZ and gps and rng
                       and rep["timesync_spread_ms"] is not None and rep["timesync_spread_ms"] <= TIME_SYNC_MAX_MS)
    return rep
