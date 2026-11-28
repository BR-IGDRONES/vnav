"""IMU noise model from Allan variance (services/vio/imu_noise_model.py)."""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.vio.imu_noise_model import allan_deviation, derive_params, simulate  # noqa: E402

RATE = 200.0
TAUS = [0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0]


def _known(n_db=2e-3, k=2e-4, seconds=2000, seed=1):
    rng = np.random.default_rng(seed)
    return simulate(int(seconds * RATE), RATE, {"N": n_db, "K": k}, rng)


def test_white_noise_density_is_recovered_from_allan():
    x = _known(k=0.0)
    p = derive_params(allan_deviation(x, RATE, TAUS))
    assert p["N"] is not None and abs(p["N"] - 2e-3) / 2e-3 < 0.1


def test_random_walk_is_recovered_from_allan():
    x = _known(n_db=1e-9, k=2e-4)
    p = derive_params(allan_deviation(x, RATE, TAUS))
    assert p["K"] is not None and abs(p["K"] - 2e-4) / 2e-4 < 0.25


def test_both_terms_recovered_together():
    # the random walk dominates above ~17 s: a long record (6000 s) gives enough segments there
    x = _known(seconds=6000)
    p = derive_params(allan_deviation(x, RATE, TAUS + [100.0]))
    assert abs(p["N"] - 2e-3) / 2e-3 < 0.15
    assert abs(p["K"] - 2e-4) / 2e-4 < 0.35


def test_simulated_noise_has_the_requested_white_std():
    rng = np.random.default_rng(5)
    x = simulate(400_000, RATE, {"N": 2e-3, "K": 0.0}, rng)
    assert abs(np.std(x) / (2e-3 * np.sqrt(RATE)) - 1.0) < 0.02


def test_needs_enough_averaging_times():
    try:
        derive_params({0.1: 1.0, 1.0: 0.5})
        assert False, "expected ValueError"
    except ValueError:
        pass
