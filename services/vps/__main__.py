"""Process entry for vnav-vps.service (python -I -m services.vps). The VPS needs a map tile source and a matcher
(SIFT on the VPS, ONNX/TensorRT on the Jetson). Neither is wired yet, so the unit stops with a named reason."""
import sys


def main() -> int:
    raise RuntimeError("vps: no map tile source or matcher configured (map tile reader and matcher wiring not yet written)")


if __name__ == "__main__":
    sys.exit(main())
