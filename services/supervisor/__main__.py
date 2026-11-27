"""Process entry for vnav-supervisor.service (python -I -m services.supervisor). Configured from the environment.
A missing required input stops the unit with a named reason (exit code 1), never a guessed value."""
import os
import sys

from services.common.service import run_process
from services.supervisor.runner import SupervisorBody


def _need_frames(name):
    raise RuntimeError(f"{name}: no frame source configured (shared-memory reader not yet written, see docs/status.md)")


def _need_link():
    raise RuntimeError("fc_bridge: no MAVLink link configured (set VNAV_FC_LINK; SITL/FC link only)")


def main() -> int:
    bus_dir = os.environ.get("VNAV_BUS_DIR", "/run/vnav/bus")
    body = SupervisorBody(expected=os.environ.get('VNAV_EXPECTED', 'capture,imu,vio,vps,fusion,fc_bridge,flight_memory,recorder').split(','))
    return run_process(body, bus_dir)


if __name__ == "__main__":
    sys.exit(main())
