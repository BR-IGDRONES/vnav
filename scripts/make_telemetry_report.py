"""Report for a telemetry-only run (no camera, no truth): altitude, mode and arming over time.
Usage: python3 -I scripts/make_telemetry_report.py <folder>. Writes report.md and plots/altitude_mode.png."""
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

run = os.path.abspath(sys.argv[1]); name = os.path.basename(run)
S = json.load(open(os.path.join(run, "summary.json")))
T = [json.loads(l) for l in open(os.path.join(run, "ticks.jsonl"))]
E = json.load(open(os.path.join(run, "events.json")))
T = [r for r in T if r.get("mode") is not None]
os.makedirs(os.path.join(run, "plots"), exist_ok=True)
fig, ax = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
ax[0].plot([r["t"] for r in T], [r["agl_meas"] or 0 for r in T], "g-"); ax[0].set_ylabel("relative alt (m)")
ax[1].step([r["t"] for r in T], [r["mode"] for r in T], where="post", color="m"); ax[1].set_ylabel("custom mode (4 = GUIDED)")
ax[1].set_xlabel("time (s)")
fig.suptitle("Telemetry only (no camera, no truth). " + " | ".join(S["labels"]), fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(run, "plots", "altitude_mode.png"), dpi=110); plt.close(fig)
alt = [r["agl_meas"] for r in T if r["agl_meas"] is not None]
armed = [r["t"] for r in T if r.get("armed")]
md = [f"# Run report: {name}", "", "**Labels:** " + " · ".join(f"**{l}**" for l in S["labels"]), "",
      "**Evidence type:** telemetry only (SITL MAVLink heartbeat and GLOBAL_POSITION_INT, read by a passive recorder). "
      "No camera, no truth, no estimator: the chain was not run in this test.", "",
      "## Outcome",
      f"- The recorder started after the MAVProxy commands had been sent, so the GUIDED and arm transitions are NOT in this recording. "
      f"The first telemetry it heard (t = {T[0]['t'] if T else 'n/a'} s on this clock, after its own start-up) already showed mode {T[0]['mode'] if T else 'n/a'} and armed {T[0]['armed'] if T else 'n/a'}.",
      f"- Relative altitude over the recording: max {max(alt) if alt else 'n/a'} m, min {min(alt) if alt else 'n/a'} m, last {alt[-1] if alt else 'n/a'} m; "
      f"rows at 4.9-5.1 m: {sum(1 for a in alt if 4.9 <= a <= 5.1)} of {len(alt)}",
      f"- Recorder rows: {len(T)}; status texts are not forwarded by MAVProxy UDP in this setup (events list holds mode changes only)", "",
      "## Plot", "![altitude and mode](plots/altitude_mode.png)", "",
      "## Video", "None: no camera in this test (Gazebo camera not used, sensor rendering not part of the smoke test).", "",
      "## Files", "- ticks.jsonl (telemetry rows), events.json, summary.json, plots/altitude_mode.png, report.md"]
open(os.path.join(run, "report.md"), "w").write("\n".join(md) + "\n")
print("report", os.path.join(run, "report.md"))
