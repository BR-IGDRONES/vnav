"""
Synthetic calibration test (no camera): render ChArUco views with KNOWN intrinsics and distortion,
run the full pipeline, and compare the recovered parameters with the truth.
Usage: python3 -I scripts/calib_synth_run.py [--views 40] [--out ~/vnav/logs/calib_synth]
Output is labelled SYNTHETIC. It proves the tooling, not the real camera.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np, cv2
import vnav_calib as c

ap = argparse.ArgumentParser(); ap.add_argument("--views", type=int, default=40)
ap.add_argument("--out", default=os.path.expanduser("~/vnav/logs/calib_synth"))
ap.add_argument("--seed", type=int, default=0)
a = ap.parse_args()
SIZE = (960, 540)
K_TRUE = np.array([[900.0, 0, 479.5], [0, 900.0, 269.5], [0, 0, 1]])
D_TRUE = np.array([-0.28, 0.09, 0.0005, -0.0007, -0.02])
tpl = c._board_template()
rng = np.random.default_rng(a.seed)
imgs = []; truth = []
for k in range(a.views):
    rv, tv = c.random_pose(rng, K=K_TRUE, size=SIZE)
    imgs.append(c.render_view(tpl, K_TRUE, D_TRUE, rv, tv, SIZE, noise_sd=1.5, seed=100 + k))
    truth.append((rv, tv))
meta = {"profile_id": "SYNTHETIC_test", "mode": "synthetic 960x540", "lens": "synthetic f=900 px, k1=-0.28",
        "focus": "n/a", "aperture": "n/a", "calibration_status": "SYNTHETIC test, not a real camera"}
rep = c.run_pipeline(imgs, SIZE, a.out, meta)
out = {"synthetic": True, "views": a.views, "usable": rep.get("usable_views"), "detection_rate": rep.get("detection_rate")}
if "standard" in rep:
    Ks = np.array(rep["standard"]["K"]); Dss = np.array(rep["standard"]["D"])
    Kr = np.array(rep["rational"]["K"])
    out["truth"] = {"fx": 900.0, "fy": 900.0, "cx": 479.5, "cy": 269.5, "D": D_TRUE.tolist()}
    out["standard"] = {"fx_err_pct": round(100 * (Ks[0, 0] - 900) / 900, 3), "fy_err_pct": round(100 * (Ks[1, 1] - 900) / 900, 3),
                       "cx_err_px": round(Ks[0, 2] - 479.5, 3), "cy_err_px": round(Ks[1, 2] - 269.5, 3),
                       "k1_err": round(Dss[0] - D_TRUE[0], 4), "fit_rms_px": rep["standard"]["fit_rms_px"],
                       "holdout_rms_px": rep["standard"]["holdout_rms_px"]}
    out["rational"] = {"fx_err_pct": round(100 * (Kr[0, 0] - 900) / 900, 3), "fit_rms_px": rep["rational"]["fit_rms_px"],
                       "holdout_rms_px": rep["rational"]["holdout_rms_px"]}
    out["straight_line_px"] = rep["straight_line_px"]
    out["coverage_cells_share"] = rep["coverage"]["cells_covered_share"]
    out["criteria_standard"] = rep["criteria_standard"]
print(json.dumps(out, indent=1))
