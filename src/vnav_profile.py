"""Active camera profile loader. Nothing else in the code may hardcode camera values."""
import os
import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PROFILES = os.path.join(ROOT, "calib", "profiles")


def active_profile_id():
    with open(os.path.join(ROOT, "calib", "ACTIVE_PROFILE")) as fh:
        return fh.read().strip()


def load_profile(profile_id=None):
    pid = profile_id or active_profile_id()
    path = os.path.join(PROFILES, pid, "profile.yaml")
    with open(path) as fh:
        prof = yaml.safe_load(fh)
    if prof.get("profile_id") != pid:
        raise ValueError(f"{path}: profile_id mismatch")
    return prof


def static_mask(profile, shape, full_size=None):
    """Uint8 mask (1 = ignore) for known airframe parts. Polygons are in FULL-sensor pixels
    (profile['static_mask']['polygons_full_res_px']); `shape` is the tracking image (h, w).
    Returns None when the profile has no mask."""
    import numpy as np, cv2
    sm = (profile or {}).get("static_mask") or {}
    polys = sm.get("polygons_full_res_px") or []
    if not polys:
        return None
    fw = full_size[0] if full_size else profile["config"]["width"]
    fh = full_size[1] if full_size else profile["config"]["height"]
    h, w = shape
    sx, sy = w / fw, h / fh
    mask = np.zeros((h, w), np.uint8)
    for poly in polys:
        pts = np.array([[x * sx, y * sy] for x, y in poly], np.int32)
        cv2.fillPoly(mask, [pts], 1)
    return mask


def synthetic_6mm_profile():
    """SYNTHETIC test profile: the production-candidate 6 mm class lens on the IMX477 geometry, nominal intrinsics.
    Used only for simulation and replay tests. Its own id, never the bench 35 mm profile."""
    import copy
    base = load_profile("imx477_35mm_nominal_f3m_F4")
    p = copy.deepcopy(base)
    p["profile_id"] = "SYNTHETIC_imx477_6mm_nominal"
    p["approval_level"] = "calculated, nominal, uncalibrated (SYNTHETIC test only)"
    p["lens"]["focal_mm_nominal"] = 6.0
    p["lens"]["model"] = "SYNTHETIC 6 mm class lens (test only)"
    p["intrinsics"] = {"model": "pinhole, nominal", "fx_px": 6.0 / p["config"]["pixel_pitch_mm_effective"],
                       "fy_px": 6.0 / p["config"]["pixel_pitch_mm_effective"],
                       "cx_px": (p["config"]["width"] - 1) / 2, "cy_px": (p["config"]["height"] - 1) / 2,
                       "distortion": {"model": "none", "coefficients": [0, 0, 0, 0, 0]}}
    p["synthetic"] = True
    p["use"] = "SYNTHETIC simulation and replay tests only. Not a real camera."
    return p


def sim_profile():
    """Simulation and synthetic default: the OV9281 2.8 mm CALCULATED profile (calib/SIM_PROFILE)."""
    with open(os.path.join(ROOT, "calib", "SIM_PROFILE")) as fh:
        return load_profile(fh.read().strip())
