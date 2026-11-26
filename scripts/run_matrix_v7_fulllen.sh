#!/bin/bash
# Remaining full-length fix-removal cases of the v7 matrix (26 Nov 2026). Launched as a systemd user unit
# (see scripts/launch_unit.sh), not as a session child, so a Claude Code session end does not stop it.
set -u
cd /home/jetson/vnav
S=scripts/run_case_v7.sh
F="--pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5"
$S v7_drop25 --vio model --drop 0.25 $F
$S v7_drop50 --vio model --drop 0.50 $F
$S v7_drop75 --vio model --drop 0.75 $F
echo "MATRIX V7 FULLLEN DONE $(date +%T)"
