"""Process entry for vnav-supervisor.service (python -I -m services.supervisor). Needs the signed map package and its key
(VNAV_MAP_DIR, VNAV_MAP_KEY_FILE) and the planned route (VNAV_ROUTE: 'x,y;x,y;...' in metres ENU). A missing input stops the
unit with a named reason."""
import os
import sys

from services.common.service import run_process
from services.fc_bridge.core import load_signing_key
from services.supervisor.runner import SupervisorBody

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def build_body(env=None):
    env = os.environ if env is None else env
    pkg, key_file, route = env.get("VNAV_MAP_DIR"), env.get("VNAV_MAP_KEY_FILE"), env.get("VNAV_ROUTE")
    if not pkg or not key_file or not route:
        raise RuntimeError("supervisor: VNAV_MAP_DIR, VNAV_MAP_KEY_FILE and VNAV_ROUTE must be set")
    route_en = [tuple(float(v) for v in p.split(",")) for p in route.split(";")]
    key = load_signing_key(key_file, repo_root=ROOT)
    return SupervisorBody(pkg, key, route_en, log_dir=env.get("VNAV_LOG_DIR", "/tmp"),
                          fc_port=int(env.get("VNAV_FC_PORT", "5760")) if env.get("VNAV_FC_PORT", "5760") else None)


def main() -> int:
    return run_process(build_body())


if __name__ == "__main__":
    sys.exit(main())
