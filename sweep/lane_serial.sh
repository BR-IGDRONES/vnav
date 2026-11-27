#!/bin/bash
# Serial sweep on SITL instance 0 (one flight at a time: parallel flights were invalid, see health board H-0).
# Continues after a failure; a run is complete when its summary.json has stop_reason completed or climb_only.
R=/home/jetson/vnav/scripts/run_instance.sh
cd /home/jetson/vnav
run() { echo "[$(date +%T)] START $1"; $R 0 "$@" > logs/sweep/serial_$1.out 2>&1; echo "[$(date +%T)] END $1 rc=$?"; }
mkdir -p logs/sweep
run sw_nominal --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model
run sw_failsafe --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --stream-stop 60
run sw_forced_lost --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --lost-from 20 --lost-for 30
run sw_drop25 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --drop 0.25
run sw_drop50 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --drop 0.50
run sw_drop75 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --drop 0.75
run sw_h0.5_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5
run sw_h1.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5
run sw_h2.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5
run sw_h1.0_s0.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5
run sw_h1.0_s3.0 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0
run sw_seed1_h0.5_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5 --seed 1
run sw_seed1_h1.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5 --seed 1
run sw_seed1_h2.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5 --seed 1
run sw_seed1_h1.0_s0.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5 --seed 1
run sw_seed1_h1.0_s3.0 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0 --seed 1
echo "SERIAL SWEEP DONE $(date +%T)"
