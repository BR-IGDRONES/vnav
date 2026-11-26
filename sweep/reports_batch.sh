#!/bin/bash
# Report batch (26 Nov 2026): report.md and plots for every listed run, 3 in parallel.
# Videos only for the demo fallback set (VIDEO_SET). Others: VNAV_NO_VIDEO=1.
cd /home/jetson/vnav
VIDEO_SET=" ref_solo_full reg_failsafe reg_forced_lost reg_nominal rep1_drop50 "
RUNS="$*"
for r in $RUNS; do
  if [[ "$VIDEO_SET" == *" $r "* ]]; then echo "$r"; else echo "$r:noVideo"; fi
done | xargs -P 3 -I{} bash -c '
  item="{}"; name="${item%%:*}"; flag="${item#*:}"
  if [ "$flag" = "noVideo" ]; then export VNAV_NO_VIDEO=1; fi
  if [ ! -f logs/closed_loop/$name/summary.json ]; then echo "SKIP no summary: $name"; exit 0; fi
  timeout 1500 ~/vnav/.venv/bin/python -I scripts/make_run_report.py logs/closed_loop/$name > logs/sweep/report_$name.out 2>&1
  echo "[$(date +%T)] report $name rc=$?"
'
echo "REPORTS DONE $(date +%T)"
