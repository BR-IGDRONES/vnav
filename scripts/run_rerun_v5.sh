#!/bin/bash
# Full-length cases on the runner with the background frame writer (closed_loop_v5.py), after the v4 matrix.
set -u
cd /home/jetson/vnav
until grep -q "MATRIX V4 DONE" logs/matrix_v4_driver.log 2>/dev/null; do sleep 30; done
S=scripts/run_case_v5.sh
$S v5_drop50 --vio model --drop 0.50
$S v5_drop75 --vio model --drop 0.75
echo "RERUN V5 DONE $(date +%T)"
