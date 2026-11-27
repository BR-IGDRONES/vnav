#!/bin/bash
# Sweep lane B on SITL instance 1. Continues after a failure; records every result. No fixes during the sweep.
R=/home/jetson/vnav/scripts/run_instance.sh
cd /home/jetson/vnav
run() { echo "[$(date +%T)] START $1"; $R 1 "$@" > logs/sweep/lane_b_$1.out 2>&1; echo "[$(date +%T)] END $1 rc=$?"; }
mkdir -p logs/sweep
run sw_drop25 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --drop 0.25
run sw_drop75 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --drop 0.75
run sw_seed1_h0.5_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5 --seed 1
run sw_seed1_h1.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5 --seed 1
run sw_seed1_h2.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5 --seed 1
run sw_seed1_h1.0_s0.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5 --seed 1
run sw_seed1_h1.0_s3.0 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0 --seed 1
echo "LANE B DONE $(date +%T)"
