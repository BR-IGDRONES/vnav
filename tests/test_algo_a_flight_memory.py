"""A7 flight memory: relative displacement from an image keyframe (services/flight_memory/image_memory.py).
Session 2 (algo-a). SYNTHETIC world renders with known offsets, offline."""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "sim", "v2", "algo_a"), os.path.join(ROOT, "libs")]

from sim.v2 import live  # noqa: E402
from sim.v2.world import World, render_view  # noqa: E402
from attitude_render import render_attitude_crop  # noqa: E402
from services.flight_memory.image_memory import make_keyframe, relative_displacement  # noqa: E402
from services.vio.heading import ry  # noqa: E402

F = live.F_PX
_W = World(seed=7)


def _frame(e, n, agl, pitch_deg=0.0):
    big = render_view(_W, e, n, agl, F, size=(800, 1280), lighting_gain=0.9, lighting_offset=5.0, boresight_deg=0.0)
    R = ry(np.radians(pitch_deg))
    return render_attitude_crop(big, R, F, live.CAM), R


def _keyframe():
    img, R = _frame(120.0, 40.0, 160.0, 0.0)
    return make_keyframe(0, 0.0, 120.0, 40.0, 160.0, F, img, R)


def test_relative_displacement_is_accurate_across_altitude_and_attitude():
    kf = _keyframe()
    for dE, dN, agl, pitch in [(10.0, 4.0, 100.0, 5.0), (0.0, 0.0, 100.0, 0.0), (-6.0, 8.0, 120.0, -4.0),
                               (20.0, -10.0, 80.0, 8.0), (3.0, -2.0, 150.0, 2.0)]:
        img, R = _frame(120.0 + dE, 40.0 + dN, agl, pitch)
        res, inl = relative_displacement(kf, img, R, agl, F)
        assert res is not None, (dE, dN, agl, inl)
        assert np.hypot(res[0] - dE, res[1] - dN) < 0.2, (dE, dN, agl, res)
        assert inl >= 25


def test_unrelated_frame_gives_no_verified_match():
    kf = _keyframe()
    other = World(seed=99)                                  # a different world: no shared texture
    big = render_view(other, 500.0, -300.0, 100.0, F, size=(800, 1280), lighting_gain=0.9, lighting_offset=5.0,
                      boresight_deg=0.0)
    img = render_attitude_crop(big, ry(0.0), F, live.CAM)
    res, inl = relative_displacement(kf, img, ry(0.0), 100.0, F)
    assert res is None
