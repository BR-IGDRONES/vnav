"""Process entry for vnav-map.service (python -I -m services.map). Configured from the environment.
A missing required input stops the unit with a named reason (exit code 1), never a guessed value."""
import os
import sys

from services.common.service import run_process
from services.map.runner import MapBody


def _need_frames(name):
    raise RuntimeError(f"{name}: no frame source configured (shared-memory reader not yet written, see docs/status.md)")


def _need_link():
    raise RuntimeError("fc_bridge: no MAVLink link configured (set VNAV_FC_LINK; SITL/FC link only)")


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def main() -> int:
    from services.fc_bridge.core import load_signing_key
    pkg = os.environ.get("VNAV_MAP_DIR")
    key_file = os.environ.get("VNAV_MAP_KEY_FILE")
    if not pkg or not key_file:
        raise RuntimeError("map: VNAV_MAP_DIR and VNAV_MAP_KEY_FILE must be set (signed package and its key)")
    body = MapBody(package_dir=pkg, key=load_signing_key(key_file, repo_root=ROOT))
    return run_process(body)


if __name__ == "__main__":
    sys.exit(main())
