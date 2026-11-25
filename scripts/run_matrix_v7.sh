#!/bin/bash
# Filter-check matrix on closed_loop_v7.py with ONE fixed filter setting (26 Nov 2026):
#   posterior floor 0.5 m per axis (bias part of the VPS fix error), per-particle scale prior 1 %, heading prior 1.5 deg.
# Cases: short injected-error cases (seed 0), full-length nominal and fix removal 25/50/75 %, short cases (seed 1).
set -u
cd /home/jetson/vnav
S=scripts/run_case_v7.sh
F="--pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5"
$S v7_h0.5_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5 $F
$S v7_h1.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5 $F
$S v7_h2.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5 $F
$S v7_h1.0_s0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5 $F
$S v7_h1.0_s3.0 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0 $F
$S v7_nominal --vio model $F
$S v7_drop25 --vio model --drop 0.25 $F
$S v7_drop50 --vio model --drop 0.50 $F
$S v7_drop75 --vio model --drop 0.75 $F
$S v7_h0.5_s1.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5 --seed 1 $F
$S v7_h1.0_s1.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 1.5 --seed 1 $F
$S v7_h2.0_s1.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5 --seed 1 $F
$S v7_h1.0_s0.5_seed1 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5 --seed 1 $F
$S v7_h1.0_s3.0_seed1 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0 --seed 1 $F
echo "MATRIX V7 DONE $(date +%T)"
