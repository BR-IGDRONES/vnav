"""
Envelope script: turns a calibration (YAML from calib tooling) into a camera profile folder.
Refuses 'bench-verified' unless the calibration meets the bench criteria (vnav_calib.passes_bench_criteria).
Usage:
  python3 -I scripts/make_profile.py --calib <calibration_standard.yaml> --report <report.json> \
      --profile-id <id> --approval "calculated" | "bench-verified" --out <dir>
Default base profile: the active profile (camera, lens metadata and config are copied; intrinsics replaced).
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import vnav_calib as c
import vnav_profile as vp

ap = argparse.ArgumentParser()
ap.add_argument("--calib", required=True); ap.add_argument("--report", required=True)
ap.add_argument("--profile-id", required=True); ap.add_argument("--approval", required=True,
                choices=["calculated", "bench-verified", "flight-verified"])
ap.add_argument("--out", default=os.path.join(vp.PROFILES))
ap.add_argument("--base-profile", default=None, help="profile id to copy metadata from (default: active)")
a = ap.parse_args()

rep = json.load(open(a.report))
import yaml
calib = yaml.safe_load(open(a.calib))
crit = c.passes_bench_criteria(calib, rep["straight_line_px"], rep.get("holdout_views", 0))
if a.approval == "bench-verified" and not crit["passed"]:
    sys.exit(f"REFUSED: bench-verified requires the criteria. Result: {crit}")
if a.approval == "flight-verified":
    sys.exit("REFUSED: flight-verified needs measured flight data (match rate and error per altitude band).")
base = vp.load_profile(a.base_profile)
evidence = {"calibration_file": os.path.abspath(a.calib), "report_file": os.path.abspath(a.report),
            "criteria": crit, "calibration_model": calib["model"]}
d = c.write_profile_from_calibration(a.calib, base, a.out, a.profile_id, a.approval, evidence)
print("profile written:", d)
print("criteria:", crit)
