"""
Module G: health monitor (Master Guide Module G) and envelope rules (Module H, runtime part).

States: GOOD, DEGRADED, LOST, UNRECOVERED (LOST longer than T), COMPANION_DOWN (no messages from the Jetson).
Inputs per evaluation: filter estimate sigma, multimodal flag, VIO flag, age of the last accepted VPS fix,
AGL and the VPS band, age of the newest input. Thresholds are the Master Guide targets (tuned in Phase 12).
Every state carries its reasons so logs can explain every transition.
"""
from dataclasses import dataclass, field, asdict

SIGMA_GOOD_M = 10.0          # target
SIGMA_LOST_M = 50.0          # target
FIX_AGE_GOOD_S = 5.0         # target: fix within the last N seconds for GOOD
UNRECOVERED_AFTER_S = 30.0   # target: LOST longer than this -> UNRECOVERED (RTL/land request)
STALE_INPUT_S = 1.0          # any input older than this -> LOST reason (stale-data check)
COMPANION_DOWN_S = 2.0       # no output message from the Jetson for this long


@dataclass
class HealthState:
    t_ns: int
    state: str
    reasons: list = field(default_factory=list)
    vps_enabled: bool = True
    def as_dict(self):
        return asdict(self)


class HealthMonitor:
    def __init__(self, vps_band_m):
        self.h_min, self.h_max = vps_band_m
        self.lost_since_ns = None

    def evaluate(self, t_ns, sigma_m, multimodal, vio_flag, fix_age_s, agl_m, input_age_s):
        reasons = []
        vps_enabled = self.h_min <= agl_m <= self.h_max
        if not vps_enabled:
            reasons.append("outside_vps_envelope")
        if input_age_s is not None and input_age_s > COMPANION_DOWN_S:
            state = "COMPANION_DOWN"; reasons.append("no_messages_from_companion")
            return HealthState(t_ns, state, reasons, vps_enabled)
        if vio_flag == "LOST":
            reasons.append("vio_lost")
        if multimodal:
            reasons.append("filter_multimodal")
        if sigma_m is not None and sigma_m > SIGMA_LOST_M:
            reasons.append("sigma_above_lost_threshold")
        if input_age_s is not None and input_age_s > STALE_INPUT_S:
            reasons.append("stale_input")
        lost = bool(reasons) and any(r in ("vio_lost", "filter_multimodal", "sigma_above_lost_threshold", "stale_input") for r in reasons)
        if lost:
            if self.lost_since_ns is None:
                self.lost_since_ns = t_ns
            held = (t_ns - self.lost_since_ns) / 1e9
            if held > UNRECOVERED_AFTER_S:
                return HealthState(t_ns, "UNRECOVERED", reasons + ["lost_for_%ds" % held], vps_enabled)
            return HealthState(t_ns, "LOST", reasons, vps_enabled)
        self.lost_since_ns = None
        if sigma_m is not None and sigma_m > SIGMA_GOOD_M:
            reasons.append("sigma_above_good_threshold")
        if fix_age_s is None or fix_age_s > FIX_AGE_GOOD_S:
            reasons.append("no_recent_vps_fix")
        if not vps_enabled:
            reasons.append("coasting_on_vio")
        state = "GOOD" if not reasons else "DEGRADED"
        if state == "DEGRADED" and not vps_enabled:
            pass
        return HealthState(t_ns, state, reasons, vps_enabled)
