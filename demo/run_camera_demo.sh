#!/bin/bash
# DEMO 3: OV9281 live tracking (V4L2 path, profile OV9281_hw_lens_pending).
# Shows: fps, health flag (GOOD / LOW_TEXTURE / LOST), processing latency and capture jitter.
#
# Usage:
#   demo/run_camera_demo.sh              window on the desktop (+ browser view on port 8080)
#   demo/run_camera_demo.sh --headless   no window, browser view only (for tests)
# Environment: SECONDS_RUN (default 300), HTTP_PORT (default 8080, 0 = off).
# Stop: Ctrl+C or q in the window. The camera is released and the exit code is 0.
#
# Display: if DISPLAY is empty (tmux, text console, SSH), the script looks for the running Xorg
# display and its Xauthority file. If none is reachable, it prints a warning and runs the browser view only.

SECONDS_RUN=${SECONDS_RUN:-300}
HTTP_PORT=${HTTP_PORT:-8080}
MODE=show
[ "${1:-}" = "--headless" ] && MODE=browser

find_display() {
    # the running X server: its display number and -auth file come from its command line
    local line disp auth cand n
    line=$(ps -eo args | grep -E '[X]org |[X]wayland ' | head -1)
    disp=$(echo "$line" | grep -oE ' :[0-9]+' | head -1 | tr -d ' ')
    auth=$(echo "$line" | grep -oE -- '-auth [^ ]+' | head -1 | awk '{print $2}')
    for cand in "$disp" ":0" ":1"; do
        [ -z "$cand" ] && continue
        n=${cand#:}
        if [ -S "/tmp/.X11-unix/X$n" ]; then
            export DISPLAY="$cand"
            for xa in "$auth" "$HOME/.Xauthority" "/run/user/$(id -u)/gdm/Xauthority"; do
                if [ -n "$xa" ] && [ -r "$xa" ]; then export XAUTHORITY="$xa"; break; fi
            done
            return 0
        fi
    done
    return 1
}

if [ "$MODE" = show ] && [ -z "${DISPLAY:-}" ]; then
    if find_display; then
        echo "display found: DISPLAY=$DISPLAY XAUTHORITY=${XAUTHORITY:-unset}"
    fi
fi
if [ "$MODE" = show ] && [ -z "${DISPLAY:-}" ]; then
    echo "WARNING: no display reachable (DISPLAY is empty and no running X server was found)."
    echo "         For the window, run this from the desktop terminal on the Jetson."
    echo "         Continuing with the browser view only (no window)."
    MODE=browser
fi

EXTRA=""
[ "$MODE" = show ] && EXTRA="--show"
ROOT=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
cd "$ROOT" || exit 2
exec "$ROOT/.venv/bin/python" -I scripts/track_view.py --seconds "$SECONDS_RUN" --scale 0.5 \
    --profile OV9281_hw_lens_pending --http-port "$HTTP_PORT" $EXTRA --label "OV9281 demo"
