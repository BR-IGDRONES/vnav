"""Active camera profile loader. Nothing else in the code may hardcode camera values."""
import os
import yaml

ROOT = os.path.expanduser("~/vnav")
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
