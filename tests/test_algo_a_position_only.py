"""A5 option B (Session 2): position-only GPS_INPUT. Velocity fields zero, ignore flags set; the boot parameter
EK3_SRC1_VELXY is NONE. Synthetic, offline."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.fusion.core import FusionParams  # noqa: E402
from sim.v2.pipeline import Input, Pipeline  # noqa: E402

VEL_HORIZ, VEL_VERT, SPEED_ACC = 8, 16, 32     # ArduPilot GPS_INPUT_IGNORE_FLAG_* (AP_GPS_MAV.cpp, pymavlink)


def _tick_outputs(mode, steps=20):
    p = Pipeline(FusionParams(n_particles=200, seed=2), init_en=(0.0, 0.0), t0=0.0, boresight_unc_deg=0.2,
                 velocity_mode=mode)
    outs = []
    for k in range(steps):
        outs.append(p.tick(Input(t_s=0.1 * (k + 1), vio=(0.3, 0.0, True), fix=None, agl_m=100.0)))
    return [o.gps_input for o in outs if o.gps_input is not None]


def test_position_only_sends_zero_velocity_and_sets_the_velocity_ignore_flags():
    fields = _tick_outputs("none")
    assert fields
    for f in fields:
        assert f["ve"] == 0.0 and f["vn"] == 0.0
        assert f["ignore_flags"] & VEL_HORIZ and f["ignore_flags"] & VEL_VERT and f["ignore_flags"] & SPEED_ACC


def test_legacy_mode_still_sends_the_vio_velocity():
    fields = _tick_outputs("legacy")
    assert any(abs(f["vn"]) > 0 or abs(f["ve"]) > 0 for f in fields)


def test_boot_parameter_file_sets_velocity_source_to_none():
    path = os.path.join(ROOT, "sim", "v2", "algo_a", "boot_position_only.parm")
    lines = [ln.split() for ln in open(path) if ln.strip() and not ln.startswith("#")]
    assert ["EK3_SRC1_VELXY", "0"] in lines
