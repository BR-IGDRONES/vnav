"""Velocity for GPS_INPUT from the displacement of recent ticks (S-1 fix, 26 Nov 2026).

Old arithmetic (sitl/closed_loop_v7.py before this fix): velocity = sum of the last 5 displacements / (5 x 0.1 s).
Two faults: (1) the 0.1 s tick is assumed, but ticks run in wall-clock time and can be longer under load;
(2) a 5-tick average lags behind turns and speed changes (about 0.25 s), which gave errors of several m/s.
The EKF is told the velocity is accurate to 0.15 m/s, so it rejects those samples as a GPS glitch.

New: velocity = sum of the last 2 displacements / sum of their REAL time steps; the stated accuracy grows
with the measured acceleration times the lag of the average (about 0.1 s).
"""
import math


def ground_velocity(hist):
    """hist: list of (dE, dN, dt) for the most recent ticks (metres, metres, seconds). Returns (vE, vN) in m/s."""
    if not hist:
        return 0.0, 0.0
    dt = sum(h[2] for h in hist)
    if dt <= 0:
        return 0.0, 0.0
    return sum(h[0] for h in hist) / dt, sum(h[1] for h in hist) / dt


def velocity_accuracy(base_mps, v_now, v_prev, dt, lag_s=0.1):
    """Stated 1-sigma velocity accuracy: the base value plus the change of velocity over the averaging lag."""
    if dt <= 0:
        return base_mps
    accel = math.hypot(v_now[0] - v_prev[0], v_now[1] - v_prev[1]) / dt
    return base_mps + accel * lag_s
