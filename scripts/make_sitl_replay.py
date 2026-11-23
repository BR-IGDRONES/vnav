"""Replay video of a closed-loop SITL run, rendered from its logged ticks (not a screen recording).
Labels: SITL, SYNTHETIC world, calculated OV9281 2.8 mm profile, VIO ERROR MODEL (not image-based VIO).
Encoding: raw RGB frames piped to ffmpeg with ffvhuff (lossless). This ffmpeg build has no scale filter,
so frames must already be RGB; no pixel conversion is done."""
import json, subprocess, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

run, out = sys.argv[1], sys.argv[2]
R = [json.loads(l) for l in open(f"{run}/ticks.jsonl")]
R = [r for r in R if r.get("truth_E") is not None][::3]          # 0.3 s of flight per video frame
fps = 10
fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10, 5), gridspec_kw={"width_ratios": [2, 1]})
fig.suptitle("SITL closed-loop replay (logged). VIO error model, not image-based VIO. Synthetic world.", fontsize=9)
ax.set_aspect("equal"); ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)")
ax.set_xlim(-60, 640); ax.set_ylim(-60, 340)
ax.plot([0, 600, 600, 0, 0], [0, 0, 300, 300, 0], ":", color="0.7", label="planned route")
tr, = ax.plot([], [], "k-", lw=1, label="truth (SIM)")
pf, = ax.plot([], [], "b-", lw=1, label="particle filter")
ek, = ax.plot([], [], "r-", lw=1, label="EKF3 (ArduPilot)")
dot, = ax.plot([], [], "ko")
ax.legend(loc="upper right", fontsize=7)
ax2.set_xlim(0, R[-1]["t"]); ax2.set_ylim(-5, 180); ax2.set_xlabel("time (s)"); ax2.set_ylabel("AGL (m)")
alt, = ax2.plot([], [], "g-")
txt = ax.text(0.02, 0.02, "", transform=ax.transAxes, fontsize=8)
fig.tight_layout(rect=[0, 0, 1, 0.94])
W, H = fig.canvas.get_width_height()
proc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                         "-s", f"{W}x{H}", "-r", str(fps), "-i", "pipe:0", "-c:v", "ffvhuff", "-pix_fmt", "rgb24", "-y", out],
                        stdin=subprocess.PIPE)
for i in range(len(R)):
    s = R[: i + 1]
    tr.set_data([r["truth_E"] for r in s], [r["truth_N"] for r in s])
    pf.set_data([r["pf_E"] for r in s], [r["pf_N"] for r in s])
    e = [r for r in s if r.get("ekf_EN")]
    ek.set_data([r["ekf_EN"][0] for r in e], [r["ekf_EN"][1] for r in e])
    dot.set_data([R[i]["truth_E"]], [R[i]["truth_N"]])
    alt.set_data([r["t"] for r in s], [r["agl_meas"] for r in s])
    txt.set_text(f"t={R[i]['t']:.0f}s  phase={R[i]['phase']}  health={R[i]['health']}  PF err={R[i].get('pf_err', 0):.1f} m")
    fig.canvas.draw()
    frame = np.asarray(fig.canvas.buffer_rgba())[:, :, :3]
    proc.stdin.write(np.ascontiguousarray(frame).tobytes())
proc.stdin.close(); rc = proc.wait()
print("ffmpeg exit", rc, "frames", len(R), "wrote", out)
