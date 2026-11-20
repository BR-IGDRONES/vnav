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
