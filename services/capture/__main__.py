"""Process entry for vnav-capture.service (python -I -m services.capture). Configured from the environment:
VNAV_FRAME_SHAPE='h,w,c' is required (a missing value stops the unit with a named reason)."""
import os
import sys

from services.common.frame_ring import default_name
from services.common.service import run_process
from services.capture.runner import CaptureBody


def main() -> int:
    raw = os.environ.get("VNAV_FRAME_SHAPE")
    if not raw:
        raise RuntimeError("capture: VNAV_FRAME_SHAPE is not set (height,width,channels of the camera frames)")
    shape = tuple(int(x) for x in raw.split(","))
    body = CaptureBody(cam_ring=os.environ.get("VNAV_CAM_RING", default_name("cam")),
                       out_ring=os.environ.get("VNAV_FRAME_RING", default_name("frames")), shape=shape)
    return run_process(body)


if __name__ == "__main__":
    sys.exit(main())
