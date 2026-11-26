#!/bin/bash
# DEMO 1: nominal closed-loop flight (SITL + VIO error model + VPS + particle filter + EKF3 via GPS_INPUT).
# Usage: run_sitl_demo.sh [laptop-ip]     e.g. run_sitl_demo.sh 192.168.1.50   (UDP 14550 on the laptop)
#        run_sitl_demo.sh                 (no forwarding)
LAPTOP=${1:--}
if [ "$LAPTOP" != "-" ] && ! [[ "$LAPTOP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then echo "laptop IP must be an IPv4 address"; exit 2; fi
exec "$(dirname "$(readlink -f "$0")")/lib_flight.sh" demo_nominal "$LAPTOP" --vio model --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5
