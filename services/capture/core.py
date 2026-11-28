"""Capture core (v2): frame sequence and timing validation for the camera stream. Pure logic.

Checks per frame: sequence gap (dropped frames), duplicate sequence, timestamp monotonicity, frame interval
bounds (rate), clock jump, and image quality gates (sharpness, brightness). Each failure is a reason code.
Labels: thresholds are TARGETS; the Jetson capture is measured on the Jetson (camera tests, Jetson-only).
"""
from __future__ import annotations

from dataclasses import dataclass


# CAMERA_FROZEN (SR-41, F23): a frozen camera repeats its content. Real sensor noise makes consecutive frames differ, so a
# run of near-identical frames is a camera fault, whatever the vehicle is doing (a hover is not a frozen image either).
FROZEN_WINDOW = 5                 # consecutive near-identical frames before the camera is declared frozen (target)
FROZEN_MAX_MEAN_DIFF = 1.0        # mean absolute grey difference between consecutive frames at or below this is "same" (target)
FROZEN_MIN_SPEED_MPS = 1.0        # SR-41 as specified: frozen content counts only while the FC reports horizontal motion above this


class FrozenDetector:
    """Counts consecutive near-identical frames. feed() returns True while the camera is frozen."""

    def __init__(self, window: int = FROZEN_WINDOW, max_mean_diff: float = FROZEN_MAX_MEAN_DIFF,
                 min_speed_mps: float = FROZEN_MIN_SPEED_MPS):
        self.window = window
        self.max_mean_diff = max_mean_diff
        self.min_speed_mps = min_speed_mps
        self.prev = None
        self.prev_raw = None
        self.same_run = 0

    def feed(self, img, speed_mps: float | None = None) -> bool:
        """Production rule (decided 28 Nov 2026). A live sensor always has noise, so:
        - a bit-identical repeat of the previous frame is CAMERA_FROZEN at once, whatever the vehicle is doing;
        - near-identical frames (mean grey difference at or below max_mean_diff, below the noise floor) for `window` frames
          are CAMERA_FROZEN only while the FC reports horizontal motion above min_speed_mps. Unknown speed counts as moving."""
        import numpy as np
        raw = np.asarray(img)
        cur = raw.astype(np.float32)
        frozen = False
        if self.prev_raw is not None and raw.shape == self.prev_raw.shape and np.array_equal(raw, self.prev_raw):
            frozen = True                                   # bit-identical: no sensor noise, the camera has stopped
        if self.prev is not None and cur.shape == self.prev.shape:
            diff = float(np.mean(np.abs(cur - self.prev)))
            self.same_run = self.same_run + 1 if diff <= self.max_mean_diff else 0
        self.prev = cur
        self.prev_raw = raw
        moving = speed_mps is None or speed_mps > self.min_speed_mps
        return frozen or (self.same_run >= self.window and moving)


@dataclass
class CaptureParams:
    nominal_fps: float = 60.0         # IMX477 mode 2 (KB §6) and OV9281 (79.9 fps delivered, KB §11)
    min_fps_ratio: float = 0.8        # below 80 % of nominal the rate is RATE_LOW (target)
    max_gap_frames: int = 2           # gaps of this size or less are counted, larger ones degrade
    sharp_min: float = 0.0            # Laplacian variance floor; set per profile after calibration (target)
    bright_min: int = 8               # mean grey below this is dark (target)
    bright_max: int = 247             # mean grey above this is saturated (target)
    stale_s: float = 0.5              # no frame for this long is LOST (target)


@dataclass
class FrameVerdict:
    usable: bool                      # frame may go to VIO and VPS
    health: str                       # OK / DEGRADED / LOST
    reason: str
    gap: int                          # frames missing before this one
    interval_ms: float


class CaptureChecker:
    def __init__(self, p: CaptureParams):
        self.p = p
        self.last_seq: int | None = None
        self.last_t_ns: int | None = None
        self.dropped = 0
        self.duplicates = 0
        self.bad_time = 0

    def check(self, seq: int, t_ns: int, mean_grey: float | None = None,
              sharpness: float | None = None) -> FrameVerdict:
        gap = 0
        interval_ms = 0.0
        if self.last_t_ns is not None:
            if t_ns < self.last_t_ns:
                self.bad_time += 1
                return FrameVerdict(False, "LOST", "CLOCK_JUMP", 0, 0.0)
            if t_ns == self.last_t_ns and seq == self.last_seq:
                self.duplicates += 1
                return FrameVerdict(False, "DEGRADED", "DUPLICATE", 0, 0.0)
            interval_ms = (t_ns - self.last_t_ns) / 1e6
        if self.last_seq is not None:
            if seq <= self.last_seq:
                self.duplicates += 1
                return FrameVerdict(False, "DEGRADED", "DUPLICATE", 0, interval_ms)
            gap = seq - self.last_seq - 1
            if gap > 0:
                self.dropped += gap
        self.last_seq, self.last_t_ns = seq, t_ns
        if gap > self.p.max_gap_frames:
            return FrameVerdict(True, "DEGRADED", "SEQ_GAP", gap, interval_ms)
        per_frame_ms = interval_ms / (gap + 1) if interval_ms > 0 else 0.0   # a dropped frame spans two intervals
        if per_frame_ms > 0 and (1000.0 / per_frame_ms) / self.p.nominal_fps < self.p.min_fps_ratio:
            # measured fps (1000 / interval) below the minimum ratio of nominal: frames arrive too slowly
            return FrameVerdict(True, "DEGRADED", "RATE_LOW", gap, interval_ms)
        if mean_grey is not None and mean_grey >= self.p.bright_max:
            return FrameVerdict(False, "DEGRADED", "SATURATED", gap, interval_ms)
        if mean_grey is not None and mean_grey <= self.p.bright_min:
            return FrameVerdict(False, "DEGRADED", "BLUR", gap, interval_ms)   # too dark to match
        if sharpness is not None and sharpness < self.p.sharp_min:
            return FrameVerdict(False, "DEGRADED", "BLUR", gap, interval_ms)
        return FrameVerdict(True, "OK", "NONE", gap, interval_ms)

    def stale(self, now_ns: int) -> bool:
        return self.last_t_ns is None or (now_ns - self.last_t_ns) / 1e9 > self.p.stale_s
