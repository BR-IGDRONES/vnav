"""Smoothness rule (system_design_v2): a large correction is blended, not stepped. Session 2 (algo-a). Synthetic."""
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.fusion.core import FusionParams, Smoother  # noqa: E402
from sim.v2.pipeline import Input, Pipeline  # noqa: E402

LIMIT = 2.5            # max_step_m, per update


def _pipe(seed=3):
    # lag_protection is algo-a's option; it is OFF by default (it failed a gate flight on the default path, 28 Nov 2026)
    return Pipeline(FusionParams(n_particles=300, seed=seed, lag_protection=True), init_en=(0.0, 0.0), t0=0.0, boresight_unc_deg=0.2)


def test_twenty_metre_correction_is_blended_within_the_step_limit():
    p = _pipe()
    for k in range(5):                                   # settle at the origin
        p.tick(Input(t_s=0.1 * (k + 1), vio=(0.0, 0.0, True), fix=None, agl_m=100.0))
    p.f.pf.parts += np.array([20.0, 0.0])                 # a 20 m correction enters the filter mean at once
    prev = None
    for k in range(60):
        t = 0.6 + 0.1 * k
        out = p.tick(Input(t_s=t, vio=(0.0, 0.0, True), fix=None, agl_m=100.0))
        m, _ = p.f.pf.mean_cov()
        remaining = math.hypot(m[0] - out.east_m, m[1] - out.north_m)
        if prev is not None:
            step = math.hypot(out.east_m - prev[0], out.north_m - prev[1])
            assert step <= LIMIT + 1e-6, (k, step)        # no per-tick step above the limit
        assert out.sigma_h_m + 1e-9 >= remaining, (k, out.sigma_h_m, remaining)   # accuracy covers what is not applied
        prev = (out.east_m, out.north_m)
    assert abs(prev[0] - m[0]) < 0.5                       # and the blend does finish


def test_correction_does_not_change_the_sent_velocity():
    a = _pipe(seed=5)
    b = _pipe(seed=5)
    for k in range(5):
        a.tick(Input(t_s=0.1 * (k + 1), vio=(0.05, 0.0, True), fix=None, agl_m=100.0))
        b.tick(Input(t_s=0.1 * (k + 1), vio=(0.05, 0.0, True), fix=None, agl_m=100.0))
    b.f.pf.parts += np.array([20.0, 0.0])                  # only b receives the correction
    for k in range(20):
        t = 0.6 + 0.1 * k
        oa = a.tick(Input(t_s=t, vio=(0.05, 0.0, True), fix=None, agl_m=100.0))
        ob = b.tick(Input(t_s=t, vio=(0.05, 0.0, True), fix=None, agl_m=100.0))
        if oa.gps_input and ob.gps_input:
            assert abs(oa.gps_input["ve"] - ob.gps_input["ve"]) < 1e-9
            assert abs(oa.gps_input["vn"] - ob.gps_input["vn"]) < 1e-9


def test_smoother_never_exceeds_the_limit_on_a_direct_jump():
    s = Smoother(LIMIT)
    s.step(0.0, 0.0)
    out = s.step(20.0, 0.0)
    assert math.hypot(out[0], out[1]) <= LIMIT + 1e-9
