"""Camera models for the high-fidelity simulator: OV9281 2.8 mm and AR0234 6/12/25 mm profiles.
Every parameter carries a provenance label: MEASURED, CALCULATED (formula or repo profile), or ASSUMED (a stated model
value, to be replaced by calibration). Nothing here is a hardware claim.

apply_camera(img_ideal_uint8, profile, rng, exposure_ms, speed_mps, agl_m) -> the simulated sensor image:
  1. optics blur (Gaussian, sigma_px)              ASSUMED
  2. motion blur along x: speed x exposure / GSD   CALCULATED from the exposure and speed
  3. radial distortion (k1, k2) on the pixel grid   CALCULATED form; coefficients ASSUMED 0 until calibration
  4. vignetting (cos^4-like falloff)                ASSUMED strength
  5. exposure/gain: linear gain and offset          ASSUMED (gain policy open)
  6. shot + read noise (electrons -> DN)            ASSUMED (full well and read noise are not measured)
"""
from __future__ import annotations
from dataclasses import dataclass, field
import math
import cv2
import numpy as np

@dataclass
class Profile:
    name: str
    width: int
    height: int
    pitch_mm: float                 # effective pixel pitch
    focal_mm: float
    shutter: str                    # global or rolling
    labels: dict = field(default_factory=dict)   # field -> MEASURED | CALCULATED | ASSUMED | UNVERIFIED
    k1: float = 0.0
    k2: float = 0.0
    full_well_e: float = 10000.0
    read_noise_e: float = 3.0
    blur_sigma_px: float = 0.6
    vignetting: float = 0.10
    exposure_cap_ms: float = 2.0

    @property
    def f_px(self) -> float:
        return self.focal_mm / self.pitch_mm

    @property
    def cx(self) -> float:
        return (self.width - 1) / 2.0

    @property
    def cy(self) -> float:
        return (self.height - 1) / 2.0

PROFILES = {
    "ov9281-2p8": Profile(
        name="OV9281 2.8 mm (M12, global shutter, mono)", width=1280, height=800, pitch_mm=0.003, focal_mm=2.8,
        shutter="global", exposure_cap_ms=2.0,
        labels={"width/height": "CALCULATED (repo profile OV9281_2p8mm_calculated)", "pitch": "CALCULATED (repo profile)",
                "focal": "CALCULATED (nominal 2.8 mm; lens to choose)", "k1/k2": "ASSUMED 0 (calibration pending)",
                "full_well/read_noise": "ASSUMED", "blur": "ASSUMED", "vignetting": "ASSUMED", "exposure cap": "CALCULATED (repo profile)"}),
    "ar0234-6": Profile(
        name="AR0234 6 mm", width=1920, height=1200, pitch_mm=0.003, focal_mm=6.0, shutter="global",
        labels={"width/height": "UNVERIFIED (AR0234 datasheet not read in this repo)", "pitch": "UNVERIFIED (3.0 um, live.py PROFILES)",
                "focal": "CALCULATED (nominal 6 mm)", "k1/k2": "ASSUMED 0", "full_well/read_noise": "ASSUMED",
                "blur": "ASSUMED", "vignetting": "ASSUMED", "exposure cap": "ASSUMED"}),
    "ar0234-12": Profile(
        name="AR0234 12 mm", width=1920, height=1200, pitch_mm=0.003, focal_mm=12.0, shutter="global",
        labels={"width/height": "UNVERIFIED", "pitch": "UNVERIFIED (3.0 um)", "focal": "CALCULATED (nominal 12 mm)",
                "k1/k2": "ASSUMED 0", "full_well/read_noise": "ASSUMED", "blur": "ASSUMED", "vignetting": "ASSUMED",
                "exposure cap": "ASSUMED"}),
    "ar0234-25": Profile(
        name="AR0234 25 mm", width=1920, height=1200, pitch_mm=0.003, focal_mm=25.0, shutter="global",
        labels={"width/height": "UNVERIFIED", "pitch": "UNVERIFIED (3.0 um)", "focal": "CALCULATED (nominal 25 mm)",
                "k1/k2": "ASSUMED 0", "full_well/read_noise": "ASSUMED", "blur": "ASSUMED", "vignetting": "ASSUMED",
                "exposure cap": "ASSUMED"}),
}

def apply_camera(img: np.ndarray, p: Profile, rng: np.random.Generator, exposure_ms: float = 2.0,
                 speed_mps: float = 0.0, agl_m: float = 100.0, gain: float = 1.0, offset: float = 0.0) -> np.ndarray:
    """img: ideal grey uint8 of size (p.height, p.width). Returns the simulated sensor image (uint8)."""
    if img.shape != (p.height, p.width):
        img = cv2.resize(img, (p.width, p.height), interpolation=cv2.INTER_AREA)
    x = img.astype(np.float32)
    # 1 optics blur
    if p.blur_sigma_px > 0:
        x = cv2.GaussianBlur(x, (0, 0), p.blur_sigma_px)
    # 2 motion blur along x (CALCULATED): blur length in pixels = speed x exposure / GSD
    gsd = agl_m * p.pitch_mm / p.focal_mm                     # m per pixel on the ground
    blur_px = speed_mps * (exposure_ms / 1000.0) / max(gsd, 1e-9)
    if blur_px >= 1.0:
        k = int(round(blur_px))
        kern = np.ones((1, k), np.float32) / k
        x = cv2.filter2D(x, -1, kern, borderType=cv2.BORDER_REFLECT)
    # 3 radial distortion (form CALCULATED; k1/k2 ASSUMED 0 until calibration)
    if p.k1 or p.k2:
        K = np.array([[p.f_px, 0, p.cx], [0, p.f_px, p.cy], [0, 0, 1]], np.float64)
        dist = np.array([p.k1, p.k2, 0, 0, 0], np.float64)
        mapx, mapy = cv2.initUndistortRectifyMap(K, dist, None, K, (p.width, p.height), cv2.CV_32FC1)
        x = cv2.remap(x, mapx, mapy, cv2.INTER_LINEAR)
    # 4 vignetting (ASSUMED strength)
    yy, xx = np.mgrid[0:p.height, 0:p.width].astype(np.float32)
    r = np.hypot((xx - p.cx) / p.width, (yy - p.cy) / p.width)
    x = x * (1.0 - p.vignetting * (r / r.max()) ** 2)
    # 5 exposure and gain (ASSUMED gain policy)
    x = x * (gain * exposure_ms / p.exposure_cap_ms) + offset
    x = np.clip(x, 0, None)
    # 6 shot + read noise in electrons, mapped to DN (ASSUMED full well and read noise)
    dn_per_e = 255.0 / p.full_well_e
    e = np.clip(x / 255.0 * p.full_well_e, 0, p.full_well_e)
    e = rng.poisson(e).astype(np.float32) + rng.normal(0, p.read_noise_e, e.shape).astype(np.float32)
    out = np.clip(e * dn_per_e, 0, 255)
    return np.round(out).astype(np.uint8)
