#!/bin/bash
# Sweep lane A on SITL instance 0. Continues after a failure; records every result. No fixes during the sweep.
R=/home/jetson/vnav/scripts/run_instance.sh
cd /home/jetson/vnav
run() { echo "[$(date +%T)] START $1"; $R 0 "$@" > logs/sweep/lane_a_$1.out 2>&1; echo "[$(date +%T)] END $1 rc=$?"; }
mkdir -p logs/sweep
run sw_nominal --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model
run sw_failsafe --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --stream-stop 60
run sw_forced_lost --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --lost-from 20 --lost-for 30
run sw_drop50 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --drop 0.50
run sw_h0.5_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5
run sw_h1.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5
run sw_h2.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5
run sw_h1.0_s0.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5
run sw_h1.0_s3.0 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0
echo "LANE A DONE $(date +%T)"
