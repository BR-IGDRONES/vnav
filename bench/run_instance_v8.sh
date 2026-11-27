#!/bin/bash
# One closed-loop case on SITL instance N (0 or 1), for parallel batches. Instance N uses:
#   SITL TCP port 5760+10N (ArduPilot -I N adds 10*N to all ports), MAVProxy hub udp 14560+10N,
#   its own working directory sitl/instances/inst<N> (eeprom.bin and logs are per directory),
#   its own lock sitl/instance<N>.lock (refuses if the port is open or the lock PID is alive),
#   systemd units vnav-inst<N>-sitl, vnav-inst<N>-mavproxy, vnav-inst<N>-flight.
# Results: logs/closed_loop/<name>/. A parallel run is NOT for latency claims: two flights share the CPU.
# Usage: run_instance.sh <N> <case-name> [closed_loop_v7 args...]
set -u
VNAV=/home/jetson/vnav
N=$1; NAME=$2; shift 2
case "$N" in 0|1|2) ;; *) echo "instance must be 0, 1 or 2"; exit 2;; esac
P=$((5760 + 10*N)); HUB=$((14560 + 10*N))
LOCK=$VNAV/sitl/instance$N.lock
U=vnav-inst$N
D=$VNAV/sitl/instances/inst$N; mkdir -p "$D" "$VNAV/logs/closed_loop/$NAME"
say() { echo "[$(date +%T)] inst$N $*"; }
cleanup() { systemctl --user stop $U-flight $U-mavproxy $U-sitl 2>/dev/null; rm -f "$LOCK"; }
fail() { say "FAILED: $*"; cleanup; exit 1; }

# lock: refuse if another run holds this instance, or the port is open
if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK")" 2>/dev/null; then fail "instance $N is locked by PID $(cat "$LOCK")"; fi
if (exec 3<>/dev/tcp/127.0.0.1/$P) 2>/dev/null; then fail "port $P is busy"; fi
echo $$ > "$LOCK"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
export DBUS_SESSION_BUS_ADDRESS=${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}

systemd-run --user --unit=$U-sitl --collect --working-directory=$D \
  --property=StandardOutput=append:$D/sitl.log --property=StandardError=append:$D/sitl.log \
  /bin/bash -c "exec /home/jetson/ardupilot/build/sitl/bin/arducopter -S -M + -w -I $N -O 12.9716,77.5946,920,0 --defaults $VNAV/sitl/copter_sitl_defaults.parm,$VNAV/sitl/vnav_sitl.parm" >/dev/null || fail "SITL unit"
for i in $(seq 1 60); do (exec 3<>/dev/tcp/127.0.0.1/$P) 2>/dev/null && break; sleep 1; done
(exec 3<>/dev/tcp/127.0.0.1/$P) 2>/dev/null || fail "SITL did not open port $P"
say "SITL up on $P"

systemd-run --user --unit=$U-mavproxy --collect --working-directory=$D \
  --property=StandardOutput=append:$D/mavproxy.log --property=StandardError=append:$D/mavproxy.log \
  /bin/bash -c "exec $VNAV/.venv/bin/python -I $VNAV/scripts/mavproxy_vnav.py --master tcp:127.0.0.1:$P --out udp:127.0.0.1:$HUB --non-interactive" >/dev/null || fail "MAVProxy unit"
sleep 8

systemd-run --user --unit=$U-flight --collect --working-directory=$VNAV \
  --property=StandardOutput=append:$D/flight.log --property=StandardError=append:$D/flight.log \
  /bin/bash -c "VNAV_CONN=udpin:127.0.0.1:$HUB timeout 1600 $VNAV/.venv/bin/python -I $VNAV/sitl/closed_loop_v8.py --name $NAME $*; echo RUNNER_EXIT \$?" >/dev/null || fail "flight unit"
say "flight $NAME started"
while systemctl --user is-active --quiet $U-flight; do sleep 15; done
say "flight ended: $(grep -o 'RUNNER_EXIT.*' $D/flight.log | tail -1)"
timeout 1500 $VNAV/.venv/bin/python -I $VNAV/scripts/make_run_report.py $VNAV/logs/closed_loop/$NAME > $D/report_generation.log 2>&1
say "report: $VNAV/logs/closed_loop/$NAME/report.md (parallel run, not for latency claims)"
cleanup
say "done"
