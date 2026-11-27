"""Process entry for vnav-vio.service (python -I -m services.vio). Requires VNAV_FRAME_SHAPE and VNAV_F_PX (focal length in
pixels from the camera profile); a missing value stops the unit with a named reason."""
import os
import sys

from services.common.frame_ring import default_name
from services.common.service import run_process
from services.vio.runner import VioBody


def main() -> int:
    raw = os.environ.get("VNAV_FRAME_SHAPE")
    f_px = os.environ.get("VNAV_F_PX")
    if not raw:
        raise RuntimeError("vio: VNAV_FRAME_SHAPE is not set")
    if not f_px:
        raise RuntimeError("vio: VNAV_F_PX (focal length in pixels) is not set")
    shape = tuple(int(x) for x in raw.split(","))
    body = VioBody(frames_ring=os.environ.get("VNAV_FRAME_RING", default_name("frames")), shape=shape,
                   f_px=float(f_px))
    return run_process(body)


if __name__ == "__main__":
    sys.exit(main())
