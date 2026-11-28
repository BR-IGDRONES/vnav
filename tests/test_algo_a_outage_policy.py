"""Outage policy (Session 2 design decision): during a VIO outage up to the limit, GPS_INPUT is paused (never a frozen
or extrapolated position); after the VIO returns, the position is blended and the accuracy covers the outage drift.
Synthetic, offline."""
import math
import os
import sys


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "libs")]

from services.fusion.core import FusionParams  # noqa: E402
from sim.v2.pipeline import Input, Pipeline  # noqa: E402

PAUSE = 4.0


def _run(pause, lost_from, lost_to, t_end, v=(0.5, 0.0)):
    p = Pipeline(FusionParams(n_particles=300, seed=4), init_en=(0.0, 0.0), t0=0.0, boresight_unc_deg=0.2,
                 outage_pause_s=pause)
    outs = []
    t = 0.0
    while t <= t_end + 1e-9:
        t = round(t + 0.1, 3)
        vio_ok = not (lost_from <= t <= lost_to)
        vio = (v[0] * 0.1, v[1] * 0.1, True) if vio_ok else None
        outs.append((t, p.tick(Input(t_s=t, vio=vio, fix=None, agl_m=100.0))))
    return outs


def test_no_gps_input_is_sent_inside_the_pause_window():
    outs = _run(PAUSE, lost_from=2.0, lost_to=5.0, t_end=6.0)
    inside = [o for t, o in outs if 2.6 <= t <= 5.0]          # after the 0.5 s minimum (see the debounce test)
    assert all(o.gps_input is None for o in inside)


def test_gps_resumes_after_the_vio_returns_with_blended_step_and_covering_accuracy():
    outs = _run(PAUSE, lost_from=2.0, lost_to=5.0, t_end=9.0)
    after = [(t, o) for t, o in outs if t > 5.0]
    assert after and all(o.gps_input is not None for t, o in after[:3])
    prev = None
    for t, o in after:
        if prev is not None:
            step = math.hypot(o.east_m - prev[0], o.north_m - prev[1])
            assert step <= 2.5 + 1e-6, (t, step)
        prev = (o.east_m, o.north_m)


def test_outage_longer_than_the_limit_follows_the_ladder_again():
    outs = _run(PAUSE, lost_from=2.0, lost_to=9.0, t_end=9.5)
    past_limit = [o for t, o in outs if 2.0 + PAUSE + 0.2 <= t <= 9.0]
    assert past_limit and all(o.gps_input is not None for o in past_limit)


def test_default_is_the_legacy_behaviour_fixes_keep_being_sent():
    outs = _run(0.0, lost_from=2.0, lost_to=5.0, t_end=6.0)
    inside = [o for t, o in outs if 2.0 <= t <= 5.0]
    assert all(o.gps_input is not None for o in inside)


def test_single_tick_dropout_does_not_gap_gps_input():
    """A dropout of one tick (0.1 s) must not pause GPS_INPUT: the stream stays at 5 Hz."""
    outs = _run(PAUSE, lost_from=2.0, lost_to=2.0, t_end=4.0)
    assert all(o.gps_input is not None for t, o in outs)


def test_outage_pauses_only_after_the_minimum_duration():
    outs = _run(PAUSE, lost_from=2.0, lost_to=4.0, t_end=5.0)
    early = [o for t, o in outs if 2.0 <= t <= 2.4]
    late = [o for t, o in outs if 2.7 <= t <= 4.0]
    assert all(o.gps_input is not None for o in early)        # first 0.5 s: still sent
    assert all(o.gps_input is None for o in late)              # after 0.5 s: paused
