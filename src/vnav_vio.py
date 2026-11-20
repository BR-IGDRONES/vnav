"""
Module C: VIO interface (Master Guide Module C), INTERIM implementation behind the final interface.

The interim odometry is frame-to-frame feature tracking (vnav_tracker) with a similarity fit per step. Metric
scale comes from AGL and the calibration (flat-ground assumption): metres per tracking pixel = AGL / f_px / scale.
It does NOT use the IMU yet. OpenVINS (or another VIO) replaces it later behind the same VioSample interface.

Frames: nadir camera, image x right = east, image y down = south (yaw 0 nominal). The scene moves opposite to
the camera: camera dE = -dx * m_per_px, dN = +dy * m_per_px (dx, dy = feature displacement in image pixels).

Health: GOOD / LOW_TEXTURE / LOST from the tracker (persistent tracks, inliers, forward-backward survival).
"""
from dataclasses import dataclass, asdict
import math

import cv2
import numpy as np

import vnav_tracker as vt


@dataclass
class VioSample:
    t_ns: int
    E: float
    N: float
    vE: float
    vN: float
    yaw_rad: float
    flag: str
    tracked: int
    source: str = "interim_tracker"

    def as_dict(self):
        return asdict(self)


class InterimVio:
    def __init__(self, f_px, track_scale=0.5, E0=0.0, N0=0.0):
        self.f_px = float(f_px)
        self.scale = float(track_scale)
        self.trk = vt.FeatureTracker(max_corners=300)
        self.E = float(E0); self.N = float(N0); self.yaw = 0.0
        self.prev_t = None
        self.buffer = []             # VioSample history for the pose buffer (Module E)

    def process(self, gray, t_ns, agl_m):
        """gray: full-resolution frame. Returns VioSample for this frame."""
        small = cv2.resize(gray, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA)
        res = self.trk.update(small)
        m_per_track_px = (agl_m / self.f_px) / self.scale
        dx = dy = 0.0; dyaw = 0.0
        pairs = [(t[-2], t[-1]) for t in self.trk.tracks if len(t) >= 2]
        # motion needs enough track pairs; the health flag (which needs persistent tracks) is reported separately
        if len(pairs) >= 8:
            src = np.float32([p for p, _ in pairs]); dst = np.float32([q for _, q in pairs])
            A, _ = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2.0)
            if A is not None:
                # median displacement of the scene (more robust than the fitted translation when scale varies)
                dx = float(A[0, 2]); dy = float(A[1, 2])
                dyaw = math.atan2(A[1, 0], A[0, 0])
        dt = 0.0 if self.prev_t is None else (t_ns - self.prev_t) / 1e9
        self.prev_t = t_ns
        dE = -dx * m_per_track_px; dN = dy * m_per_track_px
        self.E += dE; self.N += dN; self.yaw += dyaw
        vE = dE / dt if dt > 0 else 0.0; vN = dN / dt if dt > 0 else 0.0
        s = VioSample(int(t_ns), self.E, self.N, vE, vN, self.yaw, res["flag"], res["tracked"])
        self.buffer.append(s)
        return s, dE, dN
