"""Print the texture/quality test table from logs/runs.jsonl (one row per run label).
Usage: python3 -I scripts/texture_table.py [label ...]   (no labels = all runs with a label)"""
import json, os, sys
rows = [json.loads(l) for l in open(os.path.expanduser("~/vnav/logs/runs.jsonl"))]
rows = [r for r in rows if r.get("label")]
if len(sys.argv) > 1:
    rows = [r for r in rows if r["label"] in sys.argv[1:]]
cols = [("label", "label"), ("frames", "frames_delivered"), ("GOOD", None), ("LOW_TEX", None), ("LOST", None),
        ("tracked med", "tracked_median"), ("inliers med", "inlier_ratio_median"), ("FB ok med", "fb_share_median"),
        ("resid px med", "residual_px_median"), ("life med", "track_lifetime_frames_median"),
        ("proc p99 ms", "proc_ms_p99"), ("cam missing", "camera_frames_missing_est"), ("exp ms", None)]
print("| " + " | ".join(c[0] for c in cols) + " |")
print("|" + "---|" * len(cols))
for r in rows:
    f = r.get("flags", {})
    vals = []
    for name, key in cols:
        if name == "GOOD": v = f.get("GOOD")
        elif name == "LOW_TEX": v = f.get("LOW_TEXTURE")
        elif name == "LOST": v = f.get("LOST")
        elif name == "exp ms": v = (r.get("exposure_us_last") or 0) / 1000 or None
        else: v = r.get(key)
        if isinstance(v, float): v = round(v, 2)
        vals.append("-" if v is None else str(v))
    print("| " + " | ".join(vals) + " |")
