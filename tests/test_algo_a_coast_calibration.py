"""Coast-drift calibration for image VIO (Session 2, A5/A2 calibration). SYNTHETIC drift sequences, offline."""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from services.fusion.core import Fusion, FusionParams  # noqa: E402

# calibrated for image VIO (replayed on logged chained-VIO data: coverage 98.9 % at these values)
CAL = dict(coast_corr_frac=0.15, coast_unknown_sd_m=0.5)


def _sequence(seed, n=2000, step=0.1, frac_true=0.09, lost_frac=0.05):
    """Vehicle moves on a route; VIO gives a displacement with a systematic error of frac_true x distance (random
    direction per run) plus per-tick noise; a fraction of ticks lose VIO entirely (the vehicle still moves)."""
    rng = np.random.default_rng(seed)
    ang = rng.uniform(0, 2 * np.pi)
    bias_dir = np.array([np.cos(ang), np.sin(ang)])
    truth = [np.zeros(2)]
    vio = []
    for k in range(n):
        heading = 2 * np.pi * (k // 400) / 4.0                  # square-ish route: a turn every 400 ticks
        d = step * 5.0 * 0.1 * np.array([np.cos(heading), np.sin(heading)])
        truth.append(truth[-1] + d)
        lost = rng.uniform() < lost_frac
        if lost:
            vio.append(None)
        else:
            err = frac_true * np.linalg.norm(d) * bias_dir + rng.normal(0, 0.005, 2)
            vio.append(d + err)
    return np.array(truth), vio


def _coverage(seed, params):
    truth, vio = _sequence(seed)
    f = Fusion(FusionParams(n_particles=300, seed=seed, **params), init_en=(0.0, 0.0), init_sigma_m=0.5)
    ok = 0
    n = 0
    for k, v in enumerate(vio):
        if v is None:
            f.predict(0.0, 0.0, vio_ok=False)
        else:
            f.predict(v[0], v[1], vio_ok=True, stationary=False)
        m, c = f.pf.mean_cov()
        sig = np.sqrt(max(np.linalg.eigvalsh(c)[-1], 1e-12))
        e = np.hypot(*(m - truth[k + 1]))
        n += 1
        ok += e <= 2.0 * sig
    return 100.0 * ok / n


def test_calibrated_coast_model_covers_the_error_at_least_90_percent_of_the_time():
    # three independent drift sequences (different bias directions and loss patterns)
    cov = [_coverage(seed, CAL) for seed in (1, 2, 3)]
    assert min(cov) >= 90.0, cov


def test_legacy_model_is_over_confident_on_the_same_sequences():
    cov = [_coverage(seed, {}) for seed in (1, 2, 3)]
    assert max(cov) < 90.0, cov
