"""Process entry for vnav-fc_bridge.service (python -I -m services.fc_bridge). Owns the flight-controller link.
VNAV_FC_URL (default tcp:127.0.0.1:5760 on the VPS; the serial device on the Jetson) and VNAV_KEY_FILE (the MAVLink
signing key, outside git) are required. A missing key or link stops the unit with a named reason."""
import os
import sys

from services.common.service import run_process
from services.fc_bridge.core import load_signing_key
from services.fc_bridge.runner import FcBridgeBody, MavLinkFc

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def build_body(env=None):
    env = os.environ if env is None else env
    key_file = env.get("VNAV_KEY_FILE")
    if not key_file:
        raise RuntimeError("fc_bridge: VNAV_KEY_FILE is not set (MAVLink signing key, outside git)")
    key = load_signing_key(key_file, repo_root=ROOT)
    link = MavLinkFc(env.get("VNAV_FC_URL", "tcp:127.0.0.1:5760"), key)
    return FcBridgeBody(link)


def main() -> int:
    return run_process(build_body())


if __name__ == "__main__":
    sys.exit(main())
