"""Process entry for vnav-fusion.service (python -I -m services.fusion). No configuration: the estimate is the validated
pipeline; inputs arrive on the flight bus (vio, vps, fc_bridge)."""
import sys

from services.common.service import run_process
from services.fusion.runner import FusionBody


def main() -> int:
    return run_process(FusionBody())


if __name__ == "__main__":
    sys.exit(main())
