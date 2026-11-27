#!/bin/bash
# Corrected-filter matrix on closed_loop_v6.py (coast spread only airborne; no model noise when stationary;
# posterior floor; error-model VIO from takeoff; fitted velocity accuracy; background frame writer).
set -u
cd /home/jetson/vnav
S=scripts/run_case_v6.sh
$S v6_h0.5_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5
$S v6_h1.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5
$S v6_h2.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5
$S v6_h1.0_s0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5
$S v6_h1.0_s3.0 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0
$S v6_nominal --vio model
$S v6_drop25 --vio model --drop 0.25
$S v6_drop50 --vio model --drop 0.50
$S v6_drop75 --vio model --drop 0.75
echo "MATRIX V6 DONE $(date +%T)"
