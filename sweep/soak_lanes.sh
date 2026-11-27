#!/bin/bash
# Overnight soak (26-27 Nov 2026): 30 nominal repeats + seed-1 short cases, reduced rendering, 3 lanes.
# Lane W uses SITL instance W. No report/video during the soak (VNAV_NO_VIDEO=1); summary.json is the record.
R=/home/jetson/vnav/scripts/run_instance.sh
cd /home/jetson/vnav
export VNAV_NO_VIDEO=1
run() { W=$1; N=$2; shift 2; if [ -f /home/jetson/vnav/logs/closed_loop/$N/summary.json ]; then echo "[$(date +%T)] soak w$W SKIP (summary exists) $N"; return; fi; echo "[$(date +%T)] soak w$W START $N"; $R $W "$N" "$@" > logs/sweep/soak_$N.out 2>&1; echo "[$(date +%T)] soak w$W END $N rc=$?"; }
case $1 in
0)
run 0 soak_nom_1 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_2 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_3 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_4 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_6 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_7 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_8 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_9 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_nom_10 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 0 soak_s1_h0.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-scale-pct 1.5 --seed 1 --vio-heading-deg 0.5
run 0 soak_s1_h1.0 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-scale-pct 1.5 --seed 1 --vio-heading-deg 1.0
;;
1)
run 1 soak_nom_11 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_12 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_13 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_14 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_15 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_16 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_17 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_18 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_19 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_nom_20 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 1 soak_s1_h2.0 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-scale-pct 1.5 --seed 1 --vio-heading-deg 2.0
run 1 soak_s1_h1.0_s3 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-scale-pct 1.5 --seed 1 --vio-heading-deg 1.0 --vio-scale-pct 3.0
;;
2)
run 2 soak_nom_21 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_22 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_23 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_24 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_25 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_26 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_27 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_28 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_29 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_nom_30 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end
run 2 soak_s1_h1.0_s0.5 --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio model --render-on-demand --end-at-route-end --route-scale 0.5 --vio-scale-pct 1.5 --seed 1 --vio-heading-deg 1.0 --vio-scale-pct 0.5
;;
esac
echo "SOAK LANE $1 DONE $(date +%T)"
