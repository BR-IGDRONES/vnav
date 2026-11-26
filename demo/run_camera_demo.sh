#!/bin/bash
# DEMO 3: OV9281 live tracking on the Jetson desktop (V4L2 path, profile OV9281_hw_lens_pending).
# Shows: fps, health flag (GOOD / LOW_TEXTURE / LOST), processing latency and capture jitter.
# Run from the desktop terminal. Close the window or press Ctrl+C to stop.
# Headless test: add --headless (no window).
SECONDS_RUN=${SECONDS_RUN:-300}
EXTRA=""
if [ "${1:-}" = "--headless" ]; then EXTRA=""; else EXTRA="--show"; fi
ROOT=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
cd "$ROOT" && exec "$ROOT/.venv/bin/python" -I scripts/track_view.py --seconds "$SECONDS_RUN" --scale 0.5 --profile OV9281_hw_lens_pending $EXTRA --label "OV9281 demo (desktop)"
