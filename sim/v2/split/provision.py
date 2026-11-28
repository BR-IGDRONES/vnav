"""Key provisioning (ground step, D-027 security section). Sends SETUP_SIGNING with the key once, disarmed, before the
companion, the simulator bridge and the director start. Normal starts never send SETUP_SIGNING: the autopilot must already
hold the expected key, and the BIT checks that by a signed probe on a non-zero channel. SITL only; the aircraft procedure
is in docs/system_design_v2.md."""
from __future__ import annotations

import argparse
import sys
import time

from services.fc_bridge.core import load_signing_key


def main() -> int:
    import os
    os.environ.setdefault("MAVLINK20", "1")     # signing is a MAVLink 2 feature; pymavlink picks the protocol at import
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="a link to the autopilot (SITL: serial 0, tcp:127.0.0.1:5760)")
    ap.add_argument("--key-file", required=True)
    a = ap.parse_args()
    from pymavlink import mavutil
    mavutil.set_dialect("ardupilotmega")
    key = load_signing_key(a.key_file, repo_root=None)
    m = mavutil.mavlink_connection(a.url, source_system=250, source_component=190)   # the provisioning tool
    m.wait_heartbeat(timeout=120)
    m.mav.setup_signing_send(m.target_system, m.target_component, list(key), int((time.time() - 1420070400) * 1e5))
    time.sleep(2)                                   # the autopilot saves the key (it refuses when armed)
    m.close()
    print("provisioned", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
