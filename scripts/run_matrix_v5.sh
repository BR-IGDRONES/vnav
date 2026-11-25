#!/bin/bash
# Filter-check matrix on closed_loop_v5.py (v4 filter changes + v6 fixes + coast limits + whole-flight error model
# + background frame writer). ONE fixed filter setting. Starts after the running v6 case (PID given) has exited.
set -u
cd /home/jetson/vnav
WAIT_PID=${1:-0}
while [ "$WAIT_PID" != "0" ] && kill -0 "$WAIT_PID" 2>/dev/null; do sleep 20; done
S=scripts/run_case_v5.sh
$S v5_h0.5_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5
$S v5_h1.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5
$S v5_h2.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5
$S v5_h1.0_s0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5
$S v5_h1.0_s3.0 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0
$S v5_nominal --vio model
$S v5_drop25 --vio model --drop 0.25
$S v5_drop50 --vio model --drop 0.50
$S v5_drop75 --vio model --drop 0.75
$S v5_h0.5_s1.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5 --seed 1
$S v5_h1.0_s1.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5 --seed 1
$S v5_h2.0_s1.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5 --seed 1
$S v5_h1.0_s0.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5 --seed 1
$S v5_h1.0_s3.0_seed1 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0 --seed 1
echo "MATRIX V5 DONE $(date +%T)"
