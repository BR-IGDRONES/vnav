#!/bin/bash
# One closed-loop case with its own SITL (setsid, PID recorded from the live process, zombies skipped),
# the case, stop of ONLY that PID, then the evidence report. Usage: run_case.sh <name> [runner args...]
set -u
cd /home/jetson/vnav
source scripts/case_lock.sh
case_lock_acquire || exit 3
trap case_lock_release EXIT
name=$1; shift
cd /home/jetson/ardupilot
setsid nohup build/sitl/bin/arducopter -S -M + -w -O 12.9716,77.5946,920,0 \
  --defaults /home/jetson/vnav/sitl/copter_sitl_defaults.parm,/home/jetson/vnav/sitl/vnav_sitl.parm \
  > /home/jetson/vnav/logs/case_${name}_sitl.log 2>&1 < /dev/null &
sleep 15
SP=$(ps -eo pid,stat,comm | awk '$3=="arducopter" && $2 !~ /Z/ {print $1}' | tail -1)
echo "$SP" > /home/jetson/vnav/sitl/arducopter.pid
echo "[$(date +%T)] case $name start, SITL pid $SP"
cd /home/jetson/vnav
mkdir -p "logs/closed_loop/$name"
# tegrastats for the evidence folder: the timeout (not a kill) ends it after the run's time limit
sudo -n timeout 900 tegrastats --interval 1000 > "logs/closed_loop/$name/tegrastats.txt" 2>&1 &
( timeout 900 ~/vnav/.venv/bin/python -I sitl/closed_loop_v7.py --name "$name" "$@" > "logs/case_${name}.out" 2>&1 & echo $! > "logs/case_${name}.runner.pid"; wait $!; echo "runner exit $?" )
echo "[$(date +%T)] case $name finished"
[ "$(ps -o comm= -p "$SP" 2>/dev/null)" = "arducopter" ] && kill "$SP" && echo "stopped our SITL $SP"
sleep 4
timeout 1500 ~/vnav/.venv/bin/python -I scripts/make_run_report.py "logs/closed_loop/$name" > "logs/case_${name}_report.out" 2>&1
echo "[$(date +%T)] report written for $name"
echo "CASE DONE $name $(date +%T)"
