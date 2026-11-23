"""
CALCULATED camera profiles for the Arducam OV9281 (global shutter, mono, 1280x800, 3 um pixel).
f_px = f_mm / 0.003. Nominal intrinsics (no calibration). Mark: "calculated, not hardware".
Writes calib/profiles/OV9281_<f>mm_calculated/profile.yaml. Does NOT change calib/ACTIVE_PROFILE.
Fps and exposure limits are unverified (open items): fps is left None until the sensor datasheet is read.
"""
import copy, datetime as dt, math, os, sys
import yaml
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import vnav_profile as vp

LENSES_MM = [1.3, 2.2, 2.8, 3.6, 6.0]     # lens options named by the operator
# MoP v2.0 section 2.1 decision C2 (23 Nov 2026): the MoP values come from the vendor horizontal FOV.
# For 1.3 mm (110 deg) and 2.2 mm (83 deg) the focal length is taken from the FOV: f_px = (W/2)/tan(FOV/2).
# Other lenses: f_px = f_mm / 0.003 (the MoP table agrees with this for 2.8, 3.6, 6 mm).
FOV_H_DEG = {1.3: 110.0, 2.2: 83.0}
W, H, PIX = 1280, 800, 0.003
base = vp.load_profile("imx477_35mm_nominal_f3m_F4")
for f in LENSES_MM:
    pid = f"OV9281_{f:.1f}mm_calculated".replace(".", "p")
    p = copy.deepcopy(base)
    if f in FOV_H_DEG:
        fpx = (W / 2) / math.tan(math.radians(FOV_H_DEG[f]) / 2)
        fpx_source = f"vendor horizontal FOV {FOV_H_DEG[f]} deg (MoP v2.0 section 2.1, decision C2): f_px = (W/2)/tan(FOV/2)"
    else:
        fpx = f / PIX
        fpx_source = "formula f_px = f_mm / 0.003 mm (3 um pixel)"
    p.update({"profile_id": pid, "version": 1, "approval_level": "calculated, not hardware",
              "created": dt.date.today().isoformat(), "synthetic": False,
              "use": "CALCULATED profile for simulation and synthetic work. Not hardware, not calibrated."})
    p["camera"] = {"model": "Arducam OV9281 (Jetson version, SKU B0223), global shutter, mono, M12",
                   "device": "not connected", "argus_sensor_id": None, "kernel_name": "not installed",
                   "csi_connector": "not verified", "driver_status": "Jetvariety V4L2, L4T 39.2.1 test build, not installed (open risk)"}
    p["lens"] = {"model": f"M12 {f} mm (option, to choose)", "focal_mm_nominal": f, "focus_m": "infinity (planned)",
                 "aperture_f": None, "lock": "to define"}
    p["config"] = {"sensor_mode": None, "width": W, "height": H, "fps": None,
                   "pixel_pitch_mm_effective": PIX, "processing": "grayscale (mono sensor)",
                   "timestamp_convention": "unverified (driver not installed)",
                   "exposure_cap_ms": 2.0, "exposure_flight_target_ms": "unverified",
                   "gain_policy": "to define"}
    p["intrinsics"] = {"model": "pinhole, nominal", "fx_px": fpx, "fy_px": fpx,
                       "cx_px": (W - 1) / 2, "cy_px": (H - 1) / 2,
                       "distortion": {"model": "none (nominal)", "coefficients": [0, 0, 0, 0, 0]},
                       "reprojection_error_px": None, "validated": False}
    p["calibration_status"] = "NOT calibrated. Nominal intrinsics from f_mm / 0.003 mm."
    p["intrinsics"]["fx_source"] = fpx_source
    p["intrinsics"]["fov_h_deg_vendor"] = FOV_H_DEG.get(f)
    p["envelope"] = {"status": "calculated (Module H); bands for both map resolutions (MoP decision C3)",
                     "map_resolution_options_m_per_px": [0.5, 1.0],
                     "vps_lower_agl_m_footprint_200m": round(200 * fpx / W, 1),
                     "vps_band_agl_m_0.5mpx": [round(200 * fpx / W, 1), round(0.5 * fpx, 1)],
                     "vps_band_agl_m_1.0mpx": [round(200 * fpx / W, 1), round(1.0 * fpx, 1)],
                     "vps_upper_agl_m_0.5mpx": round(0.5 * fpx, 1), "vps_upper_agl_m_1mpx": round(1.0 * fpx, 1),
                     "footprint_width_m_at_100m": round(100 * W / fpx, 1)}
    p["evidence"] = {"source": "operator-supplied sensor values (3 um pixel, 1280x800, global shutter); formula only"}
    d = os.path.join(vp.PROFILES, pid); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "profile.yaml"), "w") as fh:
        yaml.safe_dump(p, fh, sort_keys=False, allow_unicode=True)
    e = p["envelope"]
    print(f"{pid}: f_px {fpx:.1f} ({fpx_source.split(':')[0]}); VPS band 0.5 m/px {e['vps_band_agl_m_0.5mpx']} m; 1.0 m/px {e['vps_band_agl_m_1.0mpx']} m")
# simulation default: the 2.8 mm calculated profile
with open(os.path.expanduser("~/vnav/calib/SIM_PROFILE"), "w") as fh:
    fh.write("OV9281_2p8mm_calculated\n")
print("calib/SIM_PROFILE set; calib/ACTIVE_PROFILE unchanged:", open(os.path.expanduser("~/vnav/calib/ACTIVE_PROFILE")).read().strip())
