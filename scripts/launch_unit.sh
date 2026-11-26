#!/bin/bash
# Launch a long job as a transient systemd user unit (own cgroup, outside the Claude Code session scope).
# Usage: launch_unit.sh <unit-name> <logfile> <command...>
# Check: systemctl --user status <unit-name>   Stop: systemctl --user stop <unit-name>  (only this unit)
set -eu
UNIT=$1; LOG=$2; shift 2
systemd-run --user --unit="$UNIT" --collect --working-directory=/home/jetson/vnav \
  --property=StandardOutput=append:"$LOG" --property=StandardError=append:"$LOG" "$@"
