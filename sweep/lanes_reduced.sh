#!/bin/bash
# Reduced-rendering sweep, up to 3 instances in parallel (26 Nov 2026). Worker W uses SITL instance W.
# Filter cases: --render-on-demand (REDUCED RENDERING, not for latency claims) and --end-at-route-end.
# Complete = summary.json present and stop_reason completed / route_complete (not timeout).
W=$1
R=/home/jetson/vnav/scripts/run_instance.sh
cd /home/jetson/vnav
run() { echo "[$(date +%T)] inst$W START $1"; $R $W "$@" > logs/sweep/red_$1.out 2>&1; echo "[$(date +%T)] inst$W END $1 rc=$?"; }
mkdir -p logs/sweep
case $W in
0)
run sw_reduced_forced_lost --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --lost-from 20 --lost-for 30 
run rep1_nominal --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run rep1_drop25 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.25
run rep1_drop50 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.50
run rep1_drop75 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.75
run sw_reduced_h0.5_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5
;;
1)
run rep2_nominal --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run rep2_drop25 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.25
run rep2_drop50 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.50
run rep2_drop75 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.75
run sw_reduced_h1.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5
run sw_reduced_h2.0_s1.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5
;;
2)
run rep3_nominal --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run rep3_drop25 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.25
run rep3_drop50 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.50
run rep3_drop75 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --drop 0.75
run sw_reduced_h1.0_s0.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5
run sw_reduced_h1.0_s3.0 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0
;;
esac
echo "REDUCED WORKER $W DONE $(date +%T)"
