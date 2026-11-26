#!/bin/bash
# MoP 1.17: 30 minutes of OV9281 capture (GREY 1280x800) with tegrastats, run as a systemd user unit
# (scripts/launch_unit.sh). Usage: ov9281_long_test.sh <outdir>. Frames are discarded; the V4L2 log keeps the timing.
set -u
OUT=$1; mkdir -p "$OUT"; cd /home/jetson/vnav
timeout 1830 sudo -n tegrastats --interval 1000 > "$OUT/tegrastats.txt" 2>&1 &
TPID=$!
echo "[$(date +%T)] start 30 min capture" > "$OUT/status.txt"
v4l2-ctl -d /dev/video0 --set-fmt-video=width=1280,height=800,pixelformat=GREY --stream-mmap --stream-count=144000 --verbose > "$OUT/v4l2_long.txt" 2>&1
echo "v4l2 exit $?" >> "$OUT/status.txt"; echo "[$(date +%T)] capture finished" >> "$OUT/status.txt"
dmesg 2>/dev/null | tail -n 30 > "$OUT/dmesg_tail.txt"
sudo -n pkill -P $$ tegrastats 2>/dev/null; kill $TPID 2>/dev/null
echo "[$(date +%T)] DONE" >> "$OUT/status.txt"
