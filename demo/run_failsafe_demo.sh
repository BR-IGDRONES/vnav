#!/bin/bash
# DEMO 2: the same nominal flight, but the GPS_INPUT stream stops 60 s after route start.
# The EKF3 failsafe (FS_EKF_ACTION 1 = LAND) should trigger and the vehicle should land on its own.
# Usage: run_failsafe_demo.sh [laptop-ip]
LAPTOP=${1:--}
if [ "$LAPTOP" != "-" ] && ! [[ "$LAPTOP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then echo "laptop IP must be an IPv4 address"; exit 2; fi
exec "$(dirname "$(readlink -f "$0")")/lib_flight.sh" demo_failsafe "$LAPTOP" --vio model --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --stream-stop 60
