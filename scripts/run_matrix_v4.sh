#!/bin/bash
# Same matrix on the corrected filter (posterior floor, coast spread, error-model VIO from takeoff, fitted velocity accuracy).
# Waits for the v3 matrix to finish first (never runs two SITL at once). Uses run_case_v4.sh.
set -u
cd /home/jetson/vnav
until grep -q "MATRIX DONE" logs/matrix_driver.log 2>/dev/null; do sleep 30; done
S=scripts/run_case_v4.sh
$S v4_h0.5_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5
$S v4_h1.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5
$S v4_h2.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5
$S v4_h1.0_s0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5
$S v4_h1.0_s3.0 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0
$S v4_nominal --vio model
$S v4_drop25 --vio model --drop 0.25
$S v4_drop50 --vio model --drop 0.50
$S v4_drop75 --vio model --drop 0.75
echo "MATRIX V4 DONE $(date +%T)"
