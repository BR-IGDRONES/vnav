"""VIO ERROR MODEL (not image-based VIO). Same role as InterimVio.process_attitude in the closed loop:
it returns the per-frame horizontal displacement (dE, dN) and a VioSample-like record.
Source of motion: SIM truth displacement between frames (SITL), with STATED errors:
  - scale drift: 1.5 % of the distance travelled (default; range 1-2 % of distance)
  - heading bias: 1.0 deg (default; range 1-2 deg)
  - noise: 0.02 m standard deviation per frame
Every result that uses this model is labelled "VIO error model, not image-based VIO". VPS stays image-based."""
import math
from dataclasses import dataclass
import numpy as np

LABEL = "VIO error model, not image-based VIO"


@dataclass
class ModelSample:
    t_ns: int
    E: float
    N: float
    vE: float
    vN: float
    flag: str
    label: str = LABEL


class VioErrorModel:
    def __init__(self, scale_frac=0.015, heading_bias_deg=1.0, noise_m=0.02, seed=0, E0=0.0, N0=0.0):
        self.scale_frac = float(scale_frac)
        self.heading_bias = math.radians(float(heading_bias_deg))
        self.noise_m = float(noise_m)
        self.rng = np.random.default_rng(seed)
        self.E = float(E0); self.N = float(N0)
        self.prev_t = None
        self.buffer = []
        self.stationary_no_noise = False

    def process(self, truth_dE, truth_dN, t_ns, dt_s, flag="GOOD"):
        """truth_dE, truth_dN: SIM truth displacement since the previous frame (m). Returns (sample, dE, dN)."""
        d = math.hypot(truth_dE, truth_dN)
        c, s = math.cos(self.heading_bias), math.sin(self.heading_bias)
        still = self.stationary_no_noise and d < 1e-9
        nz = 0.0 if still else self.noise_m          # a stationary vehicle has no displacement to report (opt-in)
        dE = (1 + self.scale_frac) * (c * truth_dE - s * truth_dN) + self.rng.normal(0, nz)
        dN = (1 + self.scale_frac) * (s * truth_dE + c * truth_dN) + self.rng.normal(0, nz)
        self.E += dE; self.N += dN
        vE = dE / dt_s if dt_s > 0 else 0.0; vN = dN / dt_s if dt_s > 0 else 0.0
        smp = ModelSample(int(t_ns), self.E, self.N, vE, vN, flag)
        self.buffer.append(smp)
        return smp, dE, dN
