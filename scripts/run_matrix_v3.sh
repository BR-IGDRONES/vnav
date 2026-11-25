#!/bin/bash
# Sequence of cases for the 25 Nov filter check (copy of run order; uses run_case_v3.sh, never edited while running).
set -u
cd /home/jetson/vnav
S=scripts/run_case_v3.sh
$S m_h0.5_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 0.5 --vio-scale-pct 1.5
$S m_h2.0_s1.5 --vio model --route-scale 0.5 --vio-heading-deg 2.0 --vio-scale-pct 1.5
$S m_h1.0_s0.5 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 0.5
$S m_h1.0_s3.0 --vio model --route-scale 0.5 --vio-heading-deg 1.0 --vio-scale-pct 3.0
$S v3_nominal --vio model
$S v3_drop25 --vio model --drop 0.25
$S v3_drop50 --vio model --drop 0.50
$S v3_drop75 --vio model --drop 0.75
echo "MATRIX DONE $(date +%T)"
