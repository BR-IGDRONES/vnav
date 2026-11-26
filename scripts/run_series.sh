#!/bin/bash
# Runs closed-loop SITL cases one after another. Each case: fresh SITL started with setsid, its real PID recorded,
# the case run, then ONLY that recorded PID is stopped, then the evidence report is written.
set -u
cd /home/jetson/vnav
run_case() {
  name=$1; shift
  cd /home/jetson/ardupilot
  setsid nohup build/sitl/bin/arducopter -S -M + -w -O 12.9716,77.5946,920,0 \
    --defaults /home/jetson/vnav/sitl/copter_sitl_defaults.parm,/home/jetson/vnav/sitl/vnav_sitl.parm \
    > /home/jetson/vnav/logs/series_${name}_sitl.log 2>&1 < /dev/null &
  sleep 15
  SP=$(ps -eo pid,stat,comm | awk '$3=="arducopter" && $2 !~ /Z/ {print $1}' | tail -1)
  echo "$SP" > /home/jetson/vnav/sitl/arducopter.pid
  echo "[$(date +%T)] case $name start, SITL pid $SP"
  cd /home/jetson/vnav
  timeout 900 ~/vnav/.venv/bin/python -I sitl/closed_loop.py --name "$name" "$@" > logs/series_${name}.out 2>&1
  echo "[$(date +%T)] case $name finished (exit $?)"
  [ "$(ps -o comm= -p "$SP" 2>/dev/null)" = "arducopter" ] && kill "$SP" && echo "stopped our SITL $SP"
  sleep 4
  timeout 1500 ~/vnav/.venv/bin/python -I scripts/make_run_report.py "logs/closed_loop/$name" > "logs/series_${name}_report.out" 2>&1
  echo "[$(date +%T)] report written for $name"
}
run_case nominal_landed --vio model
run_case fail_drop25 --vio model --drop 0.25
run_case fail_drop50 --vio model --drop 0.50
run_case fail_drop75 --vio model --drop 0.75
run_case fail_lost30 --vio model --lost-from 60 --lost-for 30
run_case fail_streamstop --vio model --stream-stop 60
echo "SERIES DONE $(date +%T)"
