#!/bin/bash
# Shared flight launcher for the demo. Everything long runs as systemd user units (own cgroup, survives a
# Claude Code session end). Units: vnav-demo-sitl (ArduCopter SITL), vnav-demo-mavproxy (the single TCP
# client of SITL; forwards to the closed loop on udpin:127.0.0.1:14560 and, if given, to the laptop on UDP 14550),
# vnav-demo-flight (closed_loop_v7.py). Only these units are stopped at the end. Nothing is sent to hardware.
# Usage (called by the run_*_demo.sh wrappers): lib_flight.sh <case-name> <laptop-ip|-> [runner extra args...]
set -u
VNAV=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
ARDU=$(readlink -f "$VNAV/../ardupilot")
# the user bus address is needed by systemd-run when this script itself runs inside a unit
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
export DBUS_SESSION_BUS_ADDRESS=${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}
NAME=$1; LAPTOP=$2; shift 2
EXTRA="$*"
STAMP=$(date +%H%M%S)
RUN="${NAME}_${STAMP}"
OUTD="$VNAV/logs/demo/$RUN"; mkdir -p "$OUTD" "$VNAV/logs/closed_loop/$RUN"
say() { echo "[$(date +%T)] $*"; }
fail() { say "FAILED: $*"; systemctl --user stop vnav-demo-flight vnav-demo-mavproxy vnav-demo-sitl 2>/dev/null; exit 1; }

# 1. nothing else may own SITL's port; the demo does not stop other people's processes
if (exec 3<>/dev/tcp/127.0.0.1/5760) 2>/dev/null; then fail "port 5760 is busy (another SITL or client). Stop it first."; fi
for u in vnav-demo-sitl vnav-demo-mavproxy vnav-demo-flight; do
  if systemctl --user is-active --quiet $u; then fail "unit $u is already running"; fi
done
FREE_GB=$(df -BG --output=avail "$VNAV" | tail -1 | tr -dc 0-9)
[ "$FREE_GB" -ge 8 ] || fail "only ${FREE_GB} GB free (need 8)"
say "run $RUN; outputs in $OUTD and logs/closed_loop/$RUN"

# 2. SITL (same command as run_case_v7.sh: default copter parameters + vnav SITL parameters)
systemd-run --user --unit=vnav-demo-sitl --collect --working-directory=$ARDU \
  --property=StandardOutput=append:$OUTD/sitl.log --property=StandardError=append:$OUTD/sitl.log \
  /bin/bash -c "exec build/sitl/bin/arducopter -S -M + -w -O 12.9716,77.5946,920,0 --defaults $VNAV/sitl/copter_sitl_defaults.parm,$VNAV/sitl/vnav_sitl.parm" >/dev/null || fail "could not start SITL unit"
for i in $(seq 1 60); do (exec 3<>/dev/tcp/127.0.0.1/5760) 2>/dev/null && break; sleep 1; done
(exec 3<>/dev/tcp/127.0.0.1/5760) 2>/dev/null || fail "SITL did not open port 5760"
say "SITL up on 5760"

# 3. MAVProxy: the one TCP client; hub for the closed loop and the optional laptop
OUTS="--out udp:127.0.0.1:14560"
[ "$LAPTOP" != "-" ] && OUTS="$OUTS --out udp:$LAPTOP:14550"
systemd-run --user --unit=vnav-demo-mavproxy --collect --working-directory=$OUTD \
  --property=StandardOutput=append:$OUTD/mavproxy.log --property=StandardError=append:$OUTD/mavproxy.log \
  /bin/bash -c "exec $VNAV/.venv/bin/python -I $VNAV/scripts/mavproxy_vnav.py --master tcp:127.0.0.1:5760 $OUTS --non-interactive" >/dev/null || fail "could not start MAVProxy unit"
sleep 8
if [ "$LAPTOP" != "-" ]; then say "MAVProxy forwards telemetry to $LAPTOP:14550 (UDP)"; else say "no laptop IP: no telemetry forwarding"; fi

# 4. closed loop (listens on udpin:127.0.0.1:14560, the MAVProxy hub); tegrastats for the evidence folder
systemd-run --user --unit=vnav-demo-flight --collect --working-directory=$VNAV \
  --property=StandardOutput=append:$OUTD/flight.log --property=StandardError=append:$OUTD/flight.log \
  /bin/bash -c "sudo -n timeout 1700 tegrastats --interval 1000 > $VNAV/logs/closed_loop/$RUN/tegrastats.txt 2>&1 & \
    VNAV_CONN=udpin:127.0.0.1:14560 timeout 1600 $VNAV/.venv/bin/python -I $VNAV/sitl/closed_loop_v7.py --name $RUN $EXTRA; echo RUNNER_EXIT \$?" >/dev/null \
  || fail "could not start the flight unit"
say "flight started (unit vnav-demo-flight). Watch on the laptop if forwarding is on."

# 5. wait for the flight to end (print progress every minute)
while systemctl --user is-active --quiet vnav-demo-flight; do
  sleep 60
  say "flight running: $(tail -n 1 $VNAV/logs/closed_loop/$RUN/ticks.jsonl 2>/dev/null | grep -o "\"t\": [0-9.]*, \"phase\": \"[a-z]*\"\|\"phase\": \"[a-z]*\"" | tr "\n" " ")"
done
say "flight ended: $(grep -o 'RUNNER_EXIT.*' $OUTD/flight.log | tail -1)"

# 6. evidence: report and side-by-side video (same generator as the matrix)
timeout 1500 $VNAV/.venv/bin/python -I $VNAV/scripts/make_run_report.py $VNAV/logs/closed_loop/$RUN > $OUTD/report_generation.log 2>&1
say "report: $VNAV/logs/closed_loop/$RUN/report.md"
say "video:  $VNAV/logs/closed_loop/$RUN/sitl_replay.mp4"

# 7. stop only the units this script started
systemctl --user stop vnav-demo-mavproxy vnav-demo-sitl 2>/dev/null
say "SITL and MAVProxy stopped. Done."
