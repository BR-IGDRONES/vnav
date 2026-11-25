"""Evidence package for one closed-loop SITL run: plots, report.md and a side-by-side H.264 MP4.

Usage: python3 -I scripts/make_run_report.py <run_folder>

Reads: summary.json, ticks.jsonl, events.json, gps_input_sends.json, params.json (if present),
       frames/warp_*.jpg (if present).
Writes: plots/*.png, report.md, sitl_replay.mp4 in the run folder.
Every output carries the labels from summary.json. Nothing is sent anywhere.
"""
import glob, json, math, os, sys
import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

run = os.path.abspath(sys.argv[1])
name = os.path.basename(run)
S = json.load(open(os.path.join(run, "summary.json")))
T = [json.loads(l) for l in open(os.path.join(run, "ticks.jsonl"))]
EV = json.load(open(os.path.join(run, "events.json"))) if os.path.exists(os.path.join(run, "events.json")) else []
def _read_sends(path):
    """Lenient reader: the runner's end-of-run write can be cut short; keep every complete record."""
    if not os.path.exists(path):
        return [], False
    txt = open(path).read()
    dec = json.JSONDecoder(); out = []; i = txt.find("[") + 1; complete = True
    while True:
        while i < len(txt) and txt[i] in " ,\n\t":
            i += 1
        if i >= len(txt) or txt[i] == "]":
            break
        try:
            obj, i = dec.raw_decode(txt, i)
        except ValueError:
            complete = False
            break
        out.append(obj)
    return out, complete
SENDS, SENDS_COMPLETE = _read_sends(os.path.join(run, "gps_input_sends.json"))
PAR = json.load(open(os.path.join(run, "params.json"))) if os.path.exists(os.path.join(run, "params.json")) else None
FR = {int(os.path.basename(f)[5:10]): f for f in glob.glob(os.path.join(run, "frames", "warp_*.jpg"))}
os.makedirs(os.path.join(run, "plots"), exist_ok=True)

labels = S.get("labels", [])
_ov = os.path.join(run, "labels_override.json")
if os.path.exists(_ov):
    labels = json.load(open(_ov))["labels"]          # explicit, recorded correction (see the file's note)
vio_label = [l for l in labels if "VIO" in l]
commit = os.popen("git -C /home/jetson/vnav rev-parse --short HEAD").read().strip()
t = np.array([r["t"] for r in T])
has_truth = np.array([r.get("truth_E") is not None for r in T])
route = np.array([r["phase"] == "route" for r in T])

# ---------- tegrastats (CPU, RAM, temperature) if the run has it
import re
TEG = []
tp = os.path.join(run, "tegrastats.txt")
if os.path.exists(tp):
    for line in open(tp, errors="replace"):
        m_ram = re.search(r"RAM (\d+)/(\d+)MB", line)
        m_cpu = re.findall(r"(\d+)%@\d+", line.split("CPU")[1].split("]")[0]) if "CPU [" in line else []
        m_t = re.search(r"tj@([\d.]+)C", line)
        if m_ram and m_cpu and m_t:
            TEG.append((int(m_ram.group(1)), int(m_ram.group(2)), np.mean([int(c) for c in m_cpu]), float(m_t.group(1))))
if TEG:
    tt = np.arange(len(TEG))
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    a1.plot(tt, [x[2] for x in TEG], "k-", label="CPU mean over cores (%)"); a1.plot(tt, [100 * x[0] / x[1] for x in TEG], "b-", label="RAM used (%)")
    a1.legend(fontsize=7); a1.set_ylabel("%")
    a2.plot(tt, [x[3] for x in TEG], "r-"); a2.set_ylabel("tj (C)"); a2.set_xlabel("seconds from tegrastats start")
    fig.suptitle(f"tegrastats (CPU, RAM, temperature): peak RAM {max(x[0] for x in TEG)} MB of {TEG[0][1]} MB; peak tj {max(x[3] for x in TEG):.1f} C", fontsize=8)
    savefig(fig, "06_cpu_ram_temp.png") if False else None
    fig.tight_layout(); fig.savefig(os.path.join(run, "plots", "06_cpu_ram_temp.png"), dpi=110); plt.close(fig)

# ---------- plots
def savefig(fig, fname):
    fig.tight_layout(); fig.savefig(os.path.join(run, "plots", fname), dpi=110); plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 6))
ax.plot([0, 600, 600, 0, 0], [0, 0, 300, 300, 0], ":", color="0.7", label="planned route")
tv = [r for r in T if r.get("truth_E") is not None]
ax.plot([r["truth_E"] for r in tv], [r["truth_N"] for r in tv], "k-", lw=1, label="truth (SIM)")
ax.plot([r["pf_E"] for r in T], [r["pf_N"] for r in T], "b-", lw=1, label="particle filter")
ev = [r for r in T if r.get("ekf_EN")]
ax.plot([r["ekf_EN"][0] for r in ev], [r["ekf_EN"][1] for r in ev], "r-", lw=1, label="EKF3 (ArduPilot)")
ax.set_aspect("equal"); ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)"); ax.legend(fontsize=8)
ax.set_title("Top-down: truth, filter, EKF3\n" + " | ".join(labels), fontsize=8)
savefig(fig, "01_topdown.png")

fig, ax = plt.subplots(figsize=(9, 4))
err = np.array([r.get("pf_err", np.nan) for r in T], float)
sig = np.array([r.get("pf_sigma", np.nan) for r in T], float)
ax.plot(t, err, "k-", lw=1, label="|filter - truth| (m)")
ax.plot(t, 2 * sig, "b--", lw=1, label="reported 2-sigma")
ekf = np.array([r.get("ekf_err", np.nan) if r.get("ekf_err") is not None else np.nan for r in T], float)
ax.plot(t, ekf, "r-", lw=0.8, alpha=0.7, label="|EKF3 - truth| (m)")
ax.set_xlabel("time (s)"); ax.set_ylabel("m"); ax.legend(fontsize=8); ax.set_title("Error over time with reported 2-sigma band", fontsize=9)
savefig(fig, "02_error_2sigma.png")

fig, ax = plt.subplots(figsize=(9, 3.5))
ax.plot(t, [r["agl_meas"] for r in T], "g-", lw=1)
ax.set_xlabel("time (s)"); ax.set_ylabel("AGL measured (m)"); ax.set_title("Altitude", fontsize=9)
for e in EV:
    if e.get("type") in ("route_start", "route_done_land", "stream_stopped", "forced_lost_on", "forced_lost_off"):
        ax.axvline(e["t"], color="0.5", ls=":"); ax.text(e["t"], 5, e["type"], rotation=90, fontsize=6)
savefig(fig, "03_altitude.png")

states = ["GOOD", "DEGRADED", "LOST", "UNRECOVERED", "COMPANION_DOWN"]
fig, ax = plt.subplots(figsize=(9, 2.5))
ax.step(t, [states.index(r["health"]) if r["health"] in states else -1 for r in T], where="post", color="m")
ax.set_yticks(range(len(states))); ax.set_yticklabels(states, fontsize=7); ax.set_xlabel("time (s)")
ax.set_title("Health state over time", fontsize=9)
savefig(fig, "04_health.png")

ages = [s_["age_ms"] for s_ in SENDS] if SENDS else []
fig, ax = plt.subplots(figsize=(6, 3))
if ages:
    ax.hist(ages, bins=40, color="0.4"); ax.axvline(250, color="r", ls="--", label="ArduPilot limit 250 ms")
    ax.legend(fontsize=8)
ax.set_xlabel("frame-to-send age (ms)"); ax.set_ylabel("count"); ax.set_title("Latency histogram (GPS_INPUT)", fontsize=9)
savefig(fig, "05_latency_hist.png")

# ---------- MoP checks (MoP 9.2, 9.x, 11.4 as recorded in docs/installation_mop_v2.md)
pf_med = (S.get("pf_err_m") or {}).get("median"); pf_p95 = (S.get("pf_err_m") or {}).get("p95")
cov = S.get("pf_2sigma_coverage"); lat = S.get("frame_to_send_ms") or {}
rate = S.get("gps_input_rate_hz")
checks = [
    ("GPS1_DELAY_MS within ArduPilot limit (<= 250 ms)", None if PAR is None else
     (PAR["read_back"].get("GPS1_DELAY_MS") or 999) <= 250),
    ("Frame-to-send max < 250 ms", None if lat.get("max") is None else lat["max"] < 250),
    ("GPS_INPUT rate 5-10 Hz", None if rate is None else 5 <= rate <= 10),
    ("Filter median error <= 15 m (MoP phase 9)", None if pf_med is None else pf_med <= 15),
    ("Filter p95 error <= 50 m (MoP phase 9)", None if pf_p95 is None else pf_p95 <= 50),
    ("Reported 2-sigma covers truth >= 90 % (MoP 9.2)", None if cov is None else cov >= 0.90),
    ("Arming checks on (ARMING_SKIPCHK 0)", None if PAR is None else PAR["read_back"].get("ARMING_SKIPCHK") == 0),
]

def tick(x):
    return "PASS" if x is True else ("FAIL" if x is False else "not measured")

# ---------- video: side by side (camera north-up view | top-down map), labels on every frame
W, H = 1280, 520
fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
axc = fig.add_axes([0.02, 0.08, 0.40, 0.80]); axm = fig.add_axes([0.50, 0.12, 0.47, 0.72])
txt = fig.text(0.02, 0.02, "", fontsize=9)
top = fig.text(0.02, 0.95, " | ".join(labels), fontsize=9, weight="bold")
mx = [r["truth_E"] for r in tv] + [r["pf_E"] for r in T]
my = [r["truth_N"] for r in tv] + [r["pf_N"] for r in T]
axm.set_xlim(min(mx) - 40, max(mx) + 40); axm.set_ylim(min(my) - 40, max(my) + 40); axm.set_aspect("equal")
axm.set_xlabel("East (m)", fontsize=8); axm.set_ylabel("North (m)", fontsize=8); axm.tick_params(labelsize=7)
axm.plot([0, 600, 600, 0, 0], [0, 0, 300, 300, 0], ":", color="0.7")
axc.set_axis_off(); axc.set_title("camera: north-up warped view (every 0.5 s)", fontsize=8)
im = axc.imshow(np.zeros((200, 320), np.uint8), cmap="gray", vmin=0, vmax=255)
trace, = axm.plot([], [], "k-", lw=1); pft, = axm.plot([], [], "b-", lw=1); ekt, = axm.plot([], [], "r-", lw=1)
dot, = axm.plot([], [], "ko", ms=4)
STEP = 3
frames_idx = list(range(0, len(T), STEP))
vw_ = cv2.VideoWriter(os.path.join(run, "sitl_replay.mp4"), cv2.VideoWriter_fourcc(*"avc1"), 10, (W, H))
if not vw_.isOpened():
    raise SystemExit("OpenCV H.264 writer not available")
last_frame = None
fr_keys = sorted(FR)
for i in frames_idx:
    r = T[i]
    # nearest saved camera frame at or before this tick
    k = max([f for f in fr_keys if f <= i], default=None)
    if k is not None:
        last_frame = cv2.imread(FR[k], cv2.IMREAD_GRAYSCALE)
    if last_frame is not None:
        im.set_data(last_frame)
    past = T[: i + 1]
    tr_pts = [(q["truth_E"], q["truth_N"]) for q in past if q.get("truth_E") is not None]
    if tr_pts:
        trace.set_data([p[0] for p in tr_pts], [p[1] for p in tr_pts])
        dot.set_data([tr_pts[-1][0]], [tr_pts[-1][1]])
    pft.set_data([q["pf_E"] for q in past], [q["pf_N"] for q in past])
    ek_pts = [q["ekf_EN"] for q in past if q.get("ekf_EN")]
    if ek_pts:
        ekt.set_data([p[0] for p in ek_pts], [p[1] for p in ek_pts])
    txt.set_text(f"t = {r['t']:6.1f} s   phase {r['phase']:<7}   AGL {r['agl_meas']:6.1f} m   health {r['health']:<9}"
                 f"   filter err {r.get('pf_err', float('nan')):5.1f} m   camera frame {'%05d' % k if k is not None else 'none'}")
    fig.canvas.draw()
    rgb = np.asarray(fig.canvas.buffer_rgba())[:, :, :3]
    bgr = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2BGR)
    if bgr.shape[1] != W or bgr.shape[0] != H:
        bgr = cv2.resize(bgr, (W, H))
    vw_.write(bgr)
vw_.release(); plt.close(fig)

# ---------- report.md
files = sorted(os.path.relpath(os.path.join(dp, f), run) for dp, _, fs in os.walk(run) for f in fs)
md = []
md.append(f"# Run report: {name}\n")
md.append("**Labels:** " + " · ".join(f"**{l}**" for l in labels) + "\n")
md.append(f"**Git commit (report generated from):** `{commit}`  \n**Run folder:** `{run}`\n")
md.append("## Outcome\n")
md.append(f"- Stop reason: **{S.get('stop_reason')}**; route ticks {S.get('route_ticks')}; total ticks {S.get('ticks')}")
md.append(f"- Drop share of VPS fixes {S.get('drop_share')}; forced LOST window {S.get('lost_window_s')}; stream stop {S.get('stream_stop_s')}")
md.append(f"- VPS attempts {S.get('vps_attempts')}, accepted {S.get('vps_accepted')}, reasons {S.get('vps_reasons')}")
md.append(f"- Filter vs truth (route): median {S.get('pf_err_m', {}).get('median')} m, p95 {S.get('pf_err_m', {}).get('p95')} m, max {S.get('pf_err_m', {}).get('max')} m")
md.append(f"- EKF3 vs truth (route): median {S.get('ekf_err_m', {}).get('median')} m, p95 {S.get('ekf_err_m', {}).get('p95')} m, max {S.get('ekf_err_m', {}).get('max')} m")
md.append(f"- Reported 2-sigma coverage: {S.get('pf_2sigma_coverage')}")
md.append(f"- Frame-to-send latency (ms): median {lat.get('median')}, p95 {lat.get('p95')}, p99 {lat.get('p99')}, max {lat.get('max')}")
md.append(f"- GPS_INPUT rate: {rate} Hz; largest EKF jump per tick: {S.get('ekf_jump_max_m_per_tick')} m")
md.append(f"- EKF flags seen: {S.get('ekf_flags_seen')}; max position variance {S.get('ekf_pos_h_var_max')}")
md.append(f"- Mode/ack results: {S.get('acks')}\n")
over = [x for x in SENDS if x.get("age_ms", 0) > 250]
md.append(f"- **Frame-to-send ages above 250 ms: {len(over)} of {len(SENDS)} sends**" + ("" if SENDS_COMPLETE else " (sends file cut short at end of run: counts use the complete records only)") + (
    "" if not over else "; first at t = %.1f s (age %.0f ms)" % (over[0]["t"] if "t" in over[0] else -1, over[0]["age_ms"])))
md.append("  (SENDS are GPS_INPUT sends; their ages are staleness of the state at send time. See stall_log.jsonl if present.)")
if os.path.exists(os.path.join(run, "stall_log.jsonl")):
    st_ = [json.loads(l) for l in open(os.path.join(run, "stall_log.jsonl"))]
    md.append(f"- Watchdog: {sum(1 for x in st_ if x['event']=='stall')} main-loop stalls over 300 ms; "
              f"{sum(1 for x in st_ if x['event']=='gc')} garbage-collection pauses over 50 ms")
md.append("")
md.append("## MoP pass checks\n")
md.append("| Check | Result |\n|---|---|")
for c, v in checks:
    md.append(f"| {c} | **{tick(v)}** |")
md.append("")
md.append("## Parameters (read back from the running SITL at the start of this run)\n")
if PAR:
    md.append("| Parameter | Value |\n|---|---|")
    for k_, v_ in PAR["read_back"].items():
        md.append(f"| {k_} | {v_} |")
    md.append(f"\nRun settings: VIO `{PAR.get('vio')}`, VIO attitude `{PAR.get('vio_attitude')}`, drop {PAR.get('drop')}, "
              f"LOST window {PAR.get('lost_from')} s + {PAR.get('lost_for')} s, stream stop {PAR.get('stream_stop')} s\n")
else:
    md.append("No params.json in this run (written only by runs after 24 Nov 2026 14:00): parameters not recorded.\n")
md.append("## Failsafe and mode events (time in s from script start)\n")
md.append("| t (s) | type | text |\n|---|---|---|")
for e in EV:
    if e.get("type") in ("statustext", "mode", "route_start", "route_done_land", "stream_stopped", "forced_lost_on", "forced_lost_off"):
        md.append(f"| {e['t']} | {e['type']} | {e.get('text', e.get('mode', ''))} |")
md.append("")
md.append("## Plots\n")
for f in ["01_topdown.png", "02_error_2sigma.png", "03_altitude.png", "04_health.png", "05_latency_hist.png"]:
    md.append(f"![{f}](plots/{f})")
if TEG:
    md.append("![cpu ram temp](plots/06_cpu_ram_temp.png)")
md.append("")
md.append(f"## Video\n\n`sitl_replay.mp4` (H.264, side by side: camera north-up view and top-down map; labels on every frame). "
          f"The camera panel shows the most recent saved frame (one every 0.5 s when frames were saved).\n")
md.append("## Files in this folder\n")
md.append("\n".join(f"- `{f}`" for f in files if not f.startswith("plots/") and not f.startswith("frames/")))
md.append(f"- plots/ (5 PNG), frames/ ({len(FR)} JPEG camera frames)\n")
open(os.path.join(run, "report.md"), "w").write("\n".join(md))
print("report:", os.path.join(run, "report.md"), "video frames", len(frames_idx))
