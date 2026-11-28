"""A7 memory selection (services/flight_memory/image_memory.select_memory_fix) and the fusion memory-fix intake.
Session 2 (algo-a). Pure logic, offline."""
import math
import os
import sys
from types import SimpleNamespace

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.flight_memory.image_memory import footprint_half_extent_m, select_memory_fix  # noqa: E402
from services.fusion.core import Fusion, FusionParams  # noqa: E402

F = 933.3


def _kf(idx, e, n, agl=160.0):
    return SimpleNamespace(idx=idx, e=e, n=n, agl=agl)


def test_nearest_rate_limited_keyframe_is_skipped_not_blocking():
    kf0 = _kf(0, 0.0, 15.0)        # nearest, but rate-limited
    kf26 = _kf(26, 0.0, 43.0)      # second nearest, verified
    calls = []

    def try_match(kf):
        calls.append(kf.idx)
        return (0.0, -28.0), 250

    best = select_memory_fix([kf0, kf26], 0.0, 0.0, 100.0, F, try_match,
                             can_try=lambda kf: kf.idx != 0)
    assert best is not None and best[0].idx == 26
    assert calls == [26]           # the rate-limited keyframe was never matched


def test_takes_the_verified_match_with_the_most_inliers_among_the_nearest_k():
    kfs = [_kf(1, 0.0, 10.0), _kf(2, 0.0, 20.0), _kf(3, 0.0, 30.0), _kf(4, 0.0, 40.0)]
    inliers = {1: 60, 2: 300, 3: 120, 4: 900}     # keyframe 4 is outside the nearest K = 3
    best = select_memory_fix(kfs, 0.0, 0.0, 100.0, F, lambda kf: ((0.0, 0.0), inliers[kf.idx]),
                             can_try=lambda kf: True, k_nearest=3)
    assert best[0].idx == 2 and best[2] == 300


def test_unverified_matches_give_no_fix():
    kfs = [_kf(1, 0.0, 10.0)]
    best = select_memory_fix(kfs, 0.0, 0.0, 100.0, F, lambda kf: (None, 5), can_try=lambda kf: True)
    assert best is None


def test_keyframe_outside_the_footprint_reach_is_not_tried():
    far = _kf(9, 300.0, 0.0, agl=60.0)            # footprint 60 * 0.343 = 21 m; current 100 m: 34 m; reach 55 m
    tried = []
    best = select_memory_fix([far], 0.0, 0.0, 100.0, F, lambda kf: (tried.append(kf.idx) or ((0, 0), 300)),
                             can_try=lambda kf: True)
    assert best is None and tried == []


def test_footprint_grows_with_altitude():
    assert footprint_half_extent_m(160.0, F) > footprint_half_extent_m(60.0, F) > 0


def test_fusion_memory_fix_sigma_is_never_below_the_keyframe_sigma():
    class Spy(Fusion):
        seen = []

        def fix(self, now, fE, fN, sigma_m, bias_m=0.0):     # bias_m: the memory fix's stated allowance (added 28 Nov)
            Spy.seen.append(sigma_m)
            return "accepted"

    f = Spy(FusionParams(n_particles=100, seed=1), init_en=(0.0, 0.0), init_sigma_m=1.0)
    f.accept_memory_fix(10.0, 1.0, 2.0, kf_sigma_m=3.0, match_sigma_m=2.0)
    f.accept_memory_fix(12.0, 1.0, 2.0, kf_sigma_m=3.0, match_sigma_m=2.0)   # the same keyframe again: no shrinking
    assert all(s >= math.hypot(3.0, 2.0) - 1e-12 for s in Spy.seen)
    assert f.accept_memory_fix(14.0, 0.0, 0.0, kf_sigma_m=float("nan"), match_sigma_m=2.0) == "REJECTED_NONFINITE"
