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

    def process_attitude(self, gray, t_ns, agl_m, att, cx=639.5, cy=399.5):
        """Attitude-compensated VIO step. att = (roll, pitch, yaw) in the camera convention of
        vnav_world.camera_rotation. Each frame is first warped (pure camera rotation, homography
        K R_ref R_cur^T K^-1) to the north-up nadir reference orientation, then tracked. The tracker
        then sees only translation, so rotation cannot be read as motion and large yaw keeps the tracks.
        The same reference-orientation frame is the north-up input the VPS needs.
        Without this: a 2 deg pitch shifts the image by f*tan(2 deg) = 33 px; 3 deg/frame yaw loses tracks."""
        import vnav_world as vw
        R = vw.camera_rotation(*att)
        K = np.array([[self.f_px, 0.0, cx], [0.0, self.f_px, cy], [0.0, 0.0, 1.0]])
        R_ref = vw.camera_rotation(0.0, 0.0, 0.0)
        M = K @ R_ref @ R.T @ np.linalg.inv(K)
        h, w = gray.shape[:2]
        warped = cv2.warpPerspective(gray, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
        self.last_warped = warped                              # north-up nadir frame (also the VPS input)
        small = cv2.resize(warped, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA)
        # valid-pixel mask of the warp (black corners appear when the attitude changes). Eroded, so the
        # sharp valid/invalid edge is not tracked: edge tracks move with the attitude and bias the median.
        valid = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (w, h), flags=cv2.INTER_NEAREST, borderValue=0)
        valid = cv2.erode(valid, np.ones((9, 9), np.uint8))
        valid_s = cv2.resize(valid, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        res = self.trk.update(small)
        dx = dy = 0.0
        def _ok(pt):
            x, y = int(round(pt[0])), int(round(pt[1]))
            return 0 <= y < valid_s.shape[0] and 0 <= x < valid_s.shape[1] and valid_s[y, x]
        pairs = [(t[-2], t[-1]) for t in self.trk.tracks if len(t) >= 2 and _ok(t[-2]) and _ok(t[-1])]
        if len(pairs) >= 8:
            disp = np.float64([q for _, q in pairs]) - np.float64([p for p, _ in pairs])
            # consensus translation: tracks that did not follow the scene (stuck or mismatched) pull a plain
            # median towards zero. Take the median, then the mean of the tracks within 1 tracker px of it.
            med = np.median(disp, axis=0)
            inl = np.linalg.norm(disp - med, axis=1) < 1.0
            if inl.sum() >= 5:
                med = disp[inl].mean(axis=0)
            dx = float(med[0]) / self.scale                    # tracker px -> full-resolution px
            dy = float(med[1]) / self.scale
        m_per_px = agl_m / self.f_px                           # full-resolution pixel -> metres at nadir
        dt = 0.0 if self.prev_t is None else (t_ns - self.prev_t) / 1e9
        self.prev_t = t_ns
        dE = -dx * m_per_px; dN = dy * m_per_px
        self.E += dE; self.N += dN; self.yaw = float(att[2])
        vE = dE / dt if dt > 0 else 0.0; vN = dN / dt if dt > 0 else 0.0
        s = VioSample(int(t_ns), self.E, self.N, vE, vN, self.yaw, res["flag"], res["tracked"])
        self.buffer.append(s)
        return s, dE, dN


def warp_north_up(gray, f_px, att, cx=639.5, cy=399.5):
    """North-up nadir warp of one frame, the same homography as InterimVio.process_attitude (K R_ref R^T K^-1).
    Used by render-on-demand: VPS and the run evidence need only this warped frame, not the tracker."""
    import vnav_world as vw
    R = vw.camera_rotation(*att)
    K = np.array([[f_px, 0.0, cx], [0.0, f_px, cy], [0.0, 0.0, 1.0]])
    R_ref = vw.camera_rotation(0.0, 0.0, 0.0)
    M = K @ R_ref @ R.T @ np.linalg.inv(K)
    h, w = gray.shape[:2]
    return cv2.warpPerspective(gray, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)

