"""Fusion core (v2): particle filter (2-D ENU), integrity (protection level), health ladder L0-L5 with
hysteresis, and the output smoothness limiter. Pure, deterministic (seeded), no sockets.

Labels: parameters are TARGETS until measured in Phase 4 (A2, A6, A8). Units: metres, seconds.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

LADDER = ("L0", "L1", "L2", "L3", "L4", "L5")   # full, coast, flight memory, recovery search, ArduPilot DR, land
NONFINITE = "DIVERGED"


@dataclass
class FusionParams:
    n_particles: int = 600                  # target 300-1000 (master guide Module E)
    sigma_per_m: float = 0.05               # predict noise per metre travelled (target)
    floor_m: float = 0.05                   # predict noise floor (target)
    gate_sigma: float = 3.0                 # Mahalanobis gate (master guide Module E)
    inject_spread_m: float = 30.0           # inject when spread above this and a strong fix appears
    inject_fraction: float = 0.15           # target 10-20 %
    alert_limit_m: float = 50.0             # horizontal alert limit, cruise (target, A2 sets per phase)
    hpl_k: float = 6.0                      # protection level = k * sigma_major (target, A2)
    coast_degraded_s: float = 5.0           # target
    coast_lost_s: float = 20.0              # target
    coast_dist_degraded_m: float = 150.0    # target
    coast_dist_lost_m: float = 600.0        # target
    recovery_confirm_s: float = 5.0         # time of good evidence before stepping up (target)
    min_dwell_s: float = 2.0                # minimum time at a level before stepping up (target)
    max_step_m: float = 2.5                 # output rate limit per update (target, A6; S-2 fails it)
    scale_sd_frac: float = 0.01             # coast drift: VIO scale uncertainty (demo-v4 filter prior 1 %, D-017)
    heading_sd_deg: float = 1.5             # coast drift: VIO heading uncertainty (demo-v4 filter prior 1.5 deg, D-017)
    lag_protection: bool = False            # algo-a: sigma and protection level cover the smoothing lag. OFF = v2 behaviour
    coast_corr_frac: float = 0.0            # SYSTEMATIC VIO error per metre travelled (image VIO). 0 = legacy behaviour
    coast_unknown_sd_m: float = 0.0         # per lost-VIO tick: unknown motion (vehicle moves, VIO gives none). 0 = legacy
    seed: int = 0


@dataclass
class Estimate:
    east_m: float
    north_m: float
    sigma_major_m: float
    cov: tuple
    neff: float
    protection_level_m: float
    ladder: str
    reason: str


class ParticleFilter:
    """2-D particle filter (east, north). Deterministic for a given seed and input order."""

    def __init__(self, p: FusionParams, init_en=(0.0, 0.0), init_sigma_m: float = 5.0):
        self.p = p
        self.rng = np.random.default_rng(p.seed)
        self.n = p.n_particles
        self.parts = self.rng.normal(0.0, 1.0, (self.n, 2)) * init_sigma_m + np.array(init_en, float)
        self.w = np.full(self.n, 1.0 / self.n)
        self.nonfinite = False
        self.corr_D = 0.0                   # distance travelled since the last accepted fix (systematic VIO error)

    def predict(self, dE: float, dN: float, stationary: bool = False) -> None:
        if not (math.isfinite(dE) and math.isfinite(dN)):
            self.nonfinite = True
            return
        d = math.hypot(dE, dN)
        # a stationary vehicle (the autopilot says landed) gets no motion noise: a per-tick random walk would
        # spread the estimate over a long wait on the ground (observed 1.8 m to 3.7 m in 240 s, run 21)
        if stationary:
            sd = 0.005
            sd_corr = 0.0
        else:
            # coast drift: scale error x distance, heading error x distance, and the floor, added in quadrature
            hd = math.radians(self.p.heading_sd_deg)
            sd = math.sqrt((self.p.sigma_per_m * d) ** 2 + (self.p.scale_sd_frac * d) ** 2 + (hd * d) ** 2) + self.p.floor_m
            # systematic (correlated) VIO error: the error grows with the distance travelled, so the per-tick variance
            # is the increment of (frac * D)^2. The increments telescope to (frac * D)^2 since the last fix.
            D_old = self.corr_D
            self.corr_D += d
            sd_corr = self.p.coast_corr_frac * math.sqrt(max(self.corr_D ** 2 - D_old ** 2, 0.0))
        self.parts += np.array([dE, dN]) + self.rng.normal(0.0, math.sqrt(sd ** 2 + sd_corr ** 2), self.parts.shape)

    def diffuse(self, sd: float) -> None:
        """Unknown motion over a tick with no VIO sample: each particle gets independent spread sd (metres)."""
        if sd > 0:
            self.parts += self.rng.normal(0.0, sd, self.parts.shape)

    def mean_cov(self):
        m = np.average(self.parts, axis=0, weights=self.w)
        dx = self.parts - m
        cov = (dx * self.w[:, None]).T @ dx
        return m, cov

    def neff(self) -> float:
        return 1.0 / float(np.sum(self.w ** 2))

    def update_fix(self, fE: float, fN: float, sigma_m: float) -> str:
        """Returns 'accepted', 'gated' or 'rejected_nonfinite'. Gate first, then weight, resample if needed."""
        if not (math.isfinite(fE) and math.isfinite(fN) and math.isfinite(sigma_m) and sigma_m > 0):
            return "rejected_nonfinite"
        m, cov = self.mean_cov()
        diff = np.array([fE, fN]) - m
        try:
            maha = float(diff @ np.linalg.inv(cov + np.eye(2) * sigma_m ** 2) @ diff)
        except np.linalg.LinAlgError:
            return "rejected_nonfinite"
        if math.sqrt(max(maha, 0.0)) > self.p.gate_sigma and self.spread() < self.p.inject_spread_m:
            return "gated"
        d2 = np.sum((self.parts - np.array([fE, fN])) ** 2, axis=1)
        lik = np.exp(-0.5 * d2 / sigma_m ** 2)
        self.w = self.w * lik + 1e-300
        self.w /= self.w.sum()
        if self.spread() > self.p.inject_spread_m:
            k = int(self.n * self.p.inject_fraction)
            idx = self.rng.choice(self.n, k, replace=False)
            self.parts[idx] = self.rng.normal(0.0, sigma_m, (k, 2)) + np.array([fE, fN])
            self.w[idx] = 1.0 / self.n
            self.w /= self.w.sum()
        if self.neff() < self.n / 2:
            self._resample()
        return "accepted"

    def spread(self) -> float:
        _, cov = self.mean_cov()
        return float(math.sqrt(max(np.trace(cov), 0.0)))

    def _resample(self) -> None:
        positions = (self.rng.random() + np.arange(self.n)) / self.n
        cum = np.cumsum(self.w)
        cum[-1] = 1.0
        idx = np.searchsorted(cum, positions)
        self.parts = self.parts[idx]
        self.w = np.full(self.n, 1.0 / self.n)


def protection_level(cov, k: float) -> tuple[float, float]:
    """Horizontal protection level and the major sigma of a 2x2 covariance: PL = k * sigma_major."""
    vals = np.linalg.eigvalsh(np.asarray(cov, float))
    sigma_major = math.sqrt(max(float(vals[-1]), 0.0))
    return k * sigma_major, sigma_major


class Ladder:
    """Health ladder L0..L5 with immediate step-down and confirmed, dwell-limited step-up."""

    def __init__(self, p: FusionParams):
        self.p = p
        self.level = 0
        self._good_since: float | None = None
        self._since: float = 0.0

    @property
    def name(self) -> str:
        return LADDER[self.level]

    def _set(self, level: int, now: float) -> None:
        self.level = level
        self._since = now
        self._good_since = None

    def update(self, now: float, *, target: int, good_evidence: bool) -> str:
        """target: the level the current evidence supports (0 = full). Worse levels apply at once;
        better ones only after good evidence lasts recovery_confirm_s and the dwell time has passed."""
        if target > self.level:
            self._set(target, now)
        elif target < self.level:
            if self._good_since is None:
                self._good_since = now if good_evidence else None
            elif not good_evidence:
                self._good_since = None
            if (self._good_since is not None
                    and now - self._good_since >= self.p.recovery_confirm_s
                    and now - self._since >= self.p.min_dwell_s):
                self._set(self.level - 1, now)   # step up one level at a time
        else:
            self._good_since = None
        return self.name


def target_level(*, vps_age_s: float, vio_ok: bool, coast_dist_m: float, nonfinite: bool,
                 hpl_over_alert: bool, p: FusionParams, memory_ok: bool = False, dr_ok: bool = True,
                 vio_lost_s: float = 0.0) -> tuple[int, str]:
    """Map evidence to the level it supports. Returns (level, reason).

    A short VIO loss (for example no trackable features while the vehicle is still close to the ground) is a
    coast, governed by the same timers as a missing VPS fix. Only a VIO loss longer than coast_lost_s steps down
    to ArduPilot dead reckoning (L4) or land (L5). A diverged estimate or a protection level above the alert limit
    steps down at once."""
    if nonfinite:
        return 4, "DIVERGED"
    if hpl_over_alert:
        return 3, "WRONG_FIX_RISK"
    # dead reckoning only after the VIO itself has been lost longer than coast_lost_s (D-005, D-011)
    if not vio_ok and vio_lost_s > p.coast_lost_s:
        return (4 if dr_ok else 5), "NO_INPUT"
    if vps_age_s <= p.coast_degraded_s and vio_ok:
        return 0, "NONE"
    if vps_age_s > p.coast_lost_s or coast_dist_m > p.coast_dist_lost_m:
        return (2 if memory_ok else 3), "COAST_TIME"
    if vps_age_s > p.coast_degraded_s or coast_dist_m > p.coast_dist_degraded_m or not vio_ok:
        return 1, ("COAST_TIME" if vio_ok else "FEATURES_LOW")
    return 0, "NONE"


class Smoother:
    """Output rate limiter: the published position moves at most max_step_m per update. A larger
    requested jump is clamped and counted (metric 'ekf_style_jump_clamped'). No jump on mode change."""

    def __init__(self, max_step_m: float):
        self.max_step = max_step_m
        self.pos: tuple[float, float] | None = None
        self.clamped = 0

    def step(self, e: float, n: float) -> tuple[float, float]:
        if self.pos is None:
            self.pos = (e, n)
            return self.pos
        de, dn = e - self.pos[0], n - self.pos[1]
        d = math.hypot(de, dn)
        if d > self.max_step:
            self.clamped += 1
            s = self.max_step / d
            de, dn = de * s, dn * s
        self.pos = (self.pos[0] + de, self.pos[1] + dn)
        return self.pos


MEMORY_BIAS_M = 0.5      # A7 memory fixes carry a stated 0.5 m systematic allowance (Session 2's A2 redesign)


@dataclass
class Fusion:
    """Assembles the parts. The service calls predict() on every VIO sample, update_fix() on every
    accepted VPS fix, and step() once per output tick to get the Estimate."""
    p: FusionParams = field(default_factory=FusionParams)
    init_en: tuple = (0.0, 0.0)
    init_sigma_m: float = 1.0      # known take-off point, survey accuracy 1 m (D-006); not a free tuning value

    def __post_init__(self):
        self.pf = ParticleFilter(self.p, self.init_en, init_sigma_m=self.init_sigma_m)
        self.ladder = Ladder(self.p)
        self.smoother = Smoother(self.p.max_step_m)
        self.t_last_fix: float | None = None
        self.fix_bias_m = 0.0                 # systematic part of the last accepted fix (protection level allowance)
        self.t0 = 0.0
        self.coast_dist = 0.0
        self.vio_ok = True
        self.t_last_vio_ok = 0.0
        self.last_fix_reason = "NONE"
        self.held_reason = "NONE"          # the reason that set the currently held ladder level (see step)
        # online VIO heading-bias estimate (D-020)
        self.heading_bias_rad = 0.0
        self._vio_sum = (0.0, 0.0)          # raw VIO displacement since the last accepted fix
        self._fix_ref: tuple | None = None  # fused position at the last accepted fix
        self._hb_samples: list[float] = []
        self._hb_weights: list[float] = []

    def predict(self, dE: float, dN: float, vio_ok: bool = True, stationary: bool = False) -> None:
        if not vio_ok and not stationary and self.p.coast_unknown_sd_m > 0:
            self.pf.diffuse(self.p.coast_unknown_sd_m)     # the vehicle may have moved while VIO gave nothing
        if math.isfinite(dE) and math.isfinite(dN):
            self._vio_sum = (self._vio_sum[0] + dE, self._vio_sum[1] + dN)
            c, s_ = math.cos(-self.heading_bias_rad), math.sin(-self.heading_bias_rad)
            dE, dN = c * dE - s_ * dN, s_ * dE + c * dN      # remove the learned VIO heading bias
        self.pf.predict(dE, dN, stationary=stationary)
        self.coast_dist += math.hypot(dE, dN) if math.isfinite(dE + dN) else 0.0
        self.vio_ok = vio_ok

    def heading_sd_deg_now(self) -> float:
        """Heading uncertainty used for the drift: the prior until 3 samples exist, then the standard error of the
        learned bias (sample spread over sqrt(n)), floored at 0.05 deg (D-021)."""
        n = len(self._hb_samples)
        if n < 3:
            return self.p.heading_sd_deg
        mean = self.heading_bias_rad
        var = sum((x - mean) ** 2 for x in self._hb_samples) / (n - 1)
        se = math.sqrt(var / n)
        return max(0.05, math.degrees(se))

    def drift_m(self) -> float:
        """Modelled coast drift (1 sigma, metres): scale and heading uncertainty times distance since the last fix."""
        return math.hypot(self.p.scale_sd_frac * self.coast_dist, math.radians(self.heading_sd_deg_now()) * self.coast_dist)

    def _learn_heading(self, fE: float, fN: float) -> None:
        """Heading-bias sample from the VIO displacement since the last fix versus the fix-to-fix displacement (D-020)."""
        if self._fix_ref is None:
            self._fix_ref = (fE, fN)
            return
        dfx, dfy = fE - self._fix_ref[0], fN - self._fix_ref[1]
        vx, vy = self._vio_sum
        L = math.hypot(dfx, dfy)
        if L < 100.0:
            return                                  # short baseline: fix noise dominates; keep accumulating
        # the VIO sum is the raw (uncorrected) displacement; its angle relative to the fix displacement is the bias
        ang_v = math.atan2(vy, vx)
        ang_f = math.atan2(dfy, dfx)
        d = (ang_v - ang_f + math.pi) % (2 * math.pi) - math.pi
        self._hb_samples.append(d)
        self._hb_weights.append(L)
        w = sum(self._hb_weights)
        self.heading_bias_rad = sum(x * y for x, y in zip(self._hb_samples, self._hb_weights)) / w
        self._vio_sum = (0.0, 0.0)
        self._fix_ref = (fE, fN)

    def fix(self, now: float, fE: float, fN: float, sigma_m: float, bias_m: float = 0.0) -> str:
        r = self.pf.update_fix(fE, fN, sigma_m)
        if r == "accepted":
            self.fix_bias_m = max(0.0, float(bias_m))      # systematic part of this fix (protection level allowance)
            self._learn_heading(fE, fN)
            self.t_last_fix = now
            self.coast_dist = 0.0
            self.pf.corr_D = 0.0
        self.last_fix_reason = r
        return r

    def accept_memory_fix(self, now: float, fE: float, fN: float, kf_sigma_m: float, match_sigma_m: float) -> str:
        """A7 memory fix intake (product path). The fix is never more certain than its keyframe: its sigma is the
        keyframe's stored sigma combined with the match sigma. Callers rate-limit per keyframe (one per 5 s)."""
        if not (math.isfinite(kf_sigma_m) and math.isfinite(match_sigma_m) and kf_sigma_m >= 0 and match_sigma_m > 0):
            return "REJECTED_NONFINITE"
        return self.fix(now, fE, fN, math.hypot(kf_sigma_m, match_sigma_m), bias_m=MEMORY_BIAS_M)

    def step(self, now: float) -> Estimate:
        if self.t_last_fix is None:
            self.t_last_fix = self.t0
        age = now - self.t_last_fix
        m, cov = self.pf.mean_cov()
        pl, sig = protection_level(cov, self.p.hpl_k)
        # coast drift is systematic (a scale or heading bias), so the particle spread cannot show it: add the
        # modelled drift since the last accepted fix to the reported sigma and protection level (D-018)
        drift = self.drift_m()
        if drift > 0:
            sig = math.hypot(sig, drift)
            pl = self.p.hpl_k * sig
        pl = pl + self.fix_bias_m            # systematic error of the fix the estimate rests on (zero when no bias given)
        hpl_over = pl > self.p.alert_limit_m
        if self.vio_ok:
            self.t_last_vio_ok = now
        target, reason = target_level(vps_age_s=age, vio_ok=self.vio_ok, coast_dist_m=self.coast_dist,
                                      nonfinite=self.pf.nonfinite, hpl_over_alert=hpl_over, p=self.p,
                                      vio_lost_s=now - self.t_last_vio_ok)
        # evidence is 'good' for stepping up whenever it supports a level BETTER than the current one (a target of 0 is
        # not required; a coasting target of 3 from L4 is an improvement). Otherwise the ladder can never recover.
        good = target < self.ladder.level
        name = self.ladder.update(now, target=target, good_evidence=good)
        if hpl_over and self.ladder.level < 3:
            self.ladder._set(3, now)   # integrity drop is immediate, never waits for confirmation
            name = self.ladder.name
            reason = "WRONG_FIX_RISK"
        # the reported reason must describe the level that is reported. While the ladder is held worse than the evidence
        # (dwell or confirmation before a step up), the reason is the one that set the held level; it returns to NONE only
        # at L0. (Found 28 Nov 2026: L2/L3 were reported with reason NONE during recovery.)
        level = self.ladder.level
        if level == 0:
            self.held_reason = "NONE"
            reason_out = "NONE"
        elif target >= level and reason != "NONE":
            self.held_reason = reason
            reason_out = reason
        else:
            reason_out = self.held_reason if self.held_reason != "NONE" else reason
            self.held_reason = reason_out
        e, n = (float(m[0]), float(m[1])) if not self.pf.nonfinite else (float("nan"), float("nan"))
        remaining = 0.0
        if math.isfinite(e) and math.isfinite(n):
            e_f, n_f = e, n
            e, n = self.smoother.step(e, n)
            # the published position lags the filter mean while a correction is being blended in: the reported sigma and
            # protection level must cover the part not yet applied (design rule: smoothness)
            remaining = math.hypot(e_f - e, n_f - n)
            if remaining > 0 and self.p.lag_protection:
                sig = math.hypot(sig, remaining)
                pl = max(pl, self.p.hpl_k * sig)
        return Estimate(e, n, sig, tuple(float(x) for x in cov.ravel()), self.pf.neff(), pl, name,
                        reason_out)
