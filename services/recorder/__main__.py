"""Process entry for vnav-recorder.service (python -I -m services.recorder). VNAV_LOG_DIR (default /var/log/vnav/flights)
and VNAV_RUN_ID name the flight directory. Records every flight-bus message it subscribes to."""
import os
import sys

from services.common.service import ALL_SERVICES, SIM, run_process
from services.recorder.runner import RecorderBody


def main() -> int:
    body = RecorderBody(root=os.environ.get("VNAV_LOG_DIR", "/var/log/vnav/flights"),
                        run_id=os.environ.get("VNAV_RUN_ID", "run"))
    body.subscribes = ALL_SERVICES + [SIM]
    return run_process(body)


if __name__ == "__main__":
    sys.exit(main())
