#!/bin/bash
# FIXED BENCHMARK SUITE (N-1/N-2/N-3 + failsafe). SITL, SYNTHETIC, HONEST SIMULATION. Serial on instance 0,
# full rendering (no render-on-demand) so latency is a solo measurement. Usage: bench_suite.sh <prefix>
# Cases: honest nominal x3 (seeds 0-2), honest 50 % fix removal x3, look-alike map x1, short loss (30 s) x1,
# GPS_INPUT stream stop (failsafe) x1. Each case: logs/closed_loop/<prefix>_<case>/summary.json.
P=${1:?prefix}
R=/home/jetson/vnav/bench/run_instance_v8.sh
cd /home/jetson/vnav || exit 2
export VNAV_NO_VIDEO=1
COMMON="--honest --vio model --end-at-route-end --pf-scale-sd 0.01 --pf-heading-deg 1.5 --vps-floor-m 0.5 --vio-scale-pct 2.0 --vio-heading-deg 1.5 --consensus --sigma-adapt"
run() { N=$1; shift; if [ -f logs/closed_loop/$N/summary.json ]; then echo "[$(date +%T)] SKIP $N (summary exists)"; return; fi
  mkdir -p logs/closed_loop/$N
  systemd-run --user --unit=vnav-bench-sysmon --collect /home/jetson/vnav/.venv/bin/python -I /home/jetson/vnav/bench/sysmon.py /home/jetson/vnav/logs/closed_loop/$N/sysmon.csv >/dev/null
  echo "[$(date +%T)] START $N"; $R 0 "$N" $COMMON "$@" > logs/sweep/$N.out 2>&1; RC=$?
  systemctl --user stop vnav-bench-sysmon 2>/dev/null; echo "[$(date +%T)] END $N rc=$RC"; }
mkdir -p logs/sweep
for s in 0 1 2; do run ${P}_nominal_s$s --seed $s; done
for s in 0 1 2; do run ${P}_drop50_s$s --seed $s --drop 0.5; done
run ${P}_lookalike_s0 --seed 0 --decoy
run ${P}_shortloss_s0 --seed 0 --lost-from 150 --lost-for 30
run ${P}_failsafe_s0 --seed 0 --stream-stop 60
echo "BENCH SUITE $P DONE $(date +%T)"
