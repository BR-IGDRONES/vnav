#!/bin/bash
# Regression with the fixes (26 Nov 2026): 3 instances in parallel, reduced rendering. Worker W = instance W.
W=$1
R=/home/jetson/vnav/scripts/run_instance.sh
cd /home/jetson/vnav
run() { echo "[$(date +%T)] reg w$W START $1"; $R $W "$@" > logs/sweep/reg_$1.out 2>&1; echo "[$(date +%T)] reg w$W END $1 rc=$?"; }
case $W in
0) run reg_failsafe --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --stream-stop 60 ;;
1) run reg_forced_lost --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --lost-from 20 --lost-for 30 ;;
2) run reg_nominal --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end ;;
esac
echo "REGRESSION W$W DONE $(date +%T)"
