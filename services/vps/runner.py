"""vps as a service process (Stage B). Reads usable frames from the processed frame ring (doorbells from capture), takes
the prior position and its sigma from FusedState, altitude and grazing angle from SimState (simulator on the VPS; the
rangefinder/barometer and geometry on the Jetson). The matcher is injected: matcher(image, prior_e, prior_n, prior_sigma)
-> (MatchResult, fix_e, fix_n) or None. Every candidate goes through the core verify() gate; only a verified fix is
published as accepted=True. A stale or unreadable frame is never matched."""
from __future__ import annotations


from services.common.frame_ring import FrameRing, OK
from services.common.health import Health
from services.common.service import SIM, Service
from services.common.frame_ring import reason_for
from services.vps.core import VpsParams, boresight_corrected, envelope, fix_uncertainty, verify


class VpsBody(Service):
    name = "vps"
    subscribes: list = ["capture", "fusion", "map", "fc_bridge", SIM]

    def __init__(self, frames_ring: str, shape: tuple, matcher, params: VpsParams | None = None, slots: int = 8,
                 bore_est_deg: float = 0.0, bore_unc_deg: float = 0.2, min_interval_s: float = 1.0,
                 grazing_deg: float = 90.0):
        super().__init__()
        # the camera is nadir: the grazing angle at the image centre is 90 deg (reference rule). The 0 deg default that
        # was here rejected every verified match (verify() needs >= 25 deg): found on the dumped flight query, S2h.
        self.grazing_deg = grazing_deg
        from services.vps.georef import GeorefCheck
        self.georef = GeorefCheck()           # SR-37: the take-off check of the map georeference
        self.pending_takeoff = False
        import os as _os
        # the map's georeferencing uncertainty (metres, 1 sigma): a per-map-package value, stated. 0 for the synthetic world;
        # about 3 m for the Sentinel-2 pair (Session 3's measured inter-scene registration). Set per package by the operator.
        self.georef_sd_m = float(_os.environ.get("VNAV_MAP_GEOREF_SD_M", "0.0"))
        # boresight: the pipeline corrects each accepted fix by the calibrated estimate and reports the residual
        # uncertainty (same rule as the validated harness, D-013/D-015). min_interval_s: one attempt per second (reference).
        self.bore_est_deg, self.bore_unc_deg, self.min_interval_s = bore_est_deg, bore_unc_deg, min_interval_s
        self.last_attempt_t = None
        self.frames_name, self.shape, self.slots = frames_ring, shape, slots
        self.matcher = matcher
        self.p = params or VpsParams()
        self.ring: FrameRing | None = None
        self.prior = None                      # (e, n, sigma)
        self.map_id = None                     # package identity from the map service (MapState); None until verified
        self.agl_m: float | None = None
        self.pending = None                    # image of the newest usable frame, matched once then cleared
        self.accepted = 0
        self.rejected = 0
        self.dump_dir = None                   # diagnostics: save the first query images (set by the entry point)
        self.dumps = 0
        self.last_reason = "NO_INPUT"
        self.off = False

    def setup(self):
        self.ring = FrameRing(self.frames_name, self.slots, self.shape[0], self.shape[1], self.shape[2])
        self.ring.open_reader_wait(timeout_s=60.0)   # capture creates the processed ring; any start order

    def step(self, now_ns: int) -> None:
        for _ in range(64):
            m = self.receive(0)
            if m is None:
                break
            t = m.get("type")
            if t == "FusedState":
                self.prior = (float(m["east_m"]), float(m["north_m"]), float(m["sigma_h_m"]))
            elif t == "MapState" and m.get("ok"):
                self.map_id = m.get("package_id")
            elif t == "FcState" and m.get("agl_m") is not None:
                self.agl_m = float(m["agl_m"])            # AGL as the FC reports it (EKF relative altitude)
            elif t == "SimState":
                self.agl_m = float(m["agl_m"]) if m.get("agl_m") is not None else None
                pass                                       # grazing is the nadir constant above (not from the sim state)
            elif t == "FrameReady" and m.get("usable"):
                r = self.ring.read(int(m["seq"]), int(m["epoch"]), now_ns=now_ns)
                if r.status == OK:
                    self.pending = r.image[:, :, 0]
                    self.pending_t = r.t_ns / 1e9
                else:
                    self.pending = None
                    self.last_reason = reason_for(r.status)
        if self.pending is None or self.prior is None or self.agl_m is None or self.map_id is None:
            return
        image, self.pending = self.pending, None
        t_frame = getattr(self, "pending_t", None)
        if t_frame is not None and self.last_attempt_t is not None and t_frame - self.last_attempt_t < self.min_interval_s:
            return                                   # one attempt per second of sim time, as the reference
        if t_frame is not None:
            self.last_attempt_t = t_frame
        agl = self.agl_m
        env = envelope(agl, self.p)
        if env is not None:
            self.off = True
            self.last_reason = env.reason
            return
        self.off = False
        pe, pn, ps = self.prior
        if self.dump_dir and self.dumps < 3:
            import numpy as _np
            _np.savez(f"{self.dump_dir}/query_{self.dumps}.npz", image=image, prior_e=pe, prior_n=pn, prior_sigma=ps,
                      agl=agl, t_s=t_frame if t_frame is not None else -1.0)
            self.dumps += 1
        if self.georef.state == "MAP_OFFSET":
            self.rejected += 1
            self.last_reason = "MAP_OFFSET"
            self.publish("VpsFix", {"accepted": False, "reason": "MAP_OFFSET"}, health="DEGRADED", reason="MAP_OFFSET")
            return
        res = self.matcher(image, pe, pn, ps, agl)
        if res is None:
            self.rejected += 1
            self.last_reason = "NO_MATCH"
            self.publish("VpsFix", {"accepted": False, "reason": "NO_MATCH"}, health="DEGRADED", reason="NO_MATCH")
            return
        m, fe, fn = res
        fe = boresight_corrected(fe, agl, self.bore_est_deg)        # boresight BEFORE the prior/consistency check
        v = verify(m, agl, self.grazing_deg, pe, pn, ps, fe, fn, self.p)
        if v.accepted:
            # SR-37 take-off check: median of the first accepted in-band fixes against the take-off point, the limit scaled
            # by the fix's expected accuracy. PENDING: the fix is not used yet. MAP_OFFSET: persistent disagreement.
            gsd = getattr(getattr(self.matcher, "tiles", None), "mpp", 0.5)
            st = self.georef.takeoff(fe, fn, agl_m=agl, sigma_m=m.sigma_m, gsd_m=gsd, bore_resid_deg=self.bore_unc_deg)
            if st == "MAP_OFFSET":
                self.rejected += 1
                self.last_reason = "MAP_OFFSET"
                self.publish("VpsFix", {"accepted": False, "reason": "MAP_OFFSET", "east_m": fe, "north_m": fn},
                             health="DEGRADED", reason="MAP_OFFSET")
                return
            # PENDING: the fix is used (the verification gate already passed; status only). Withholding the first fixes made
            # the estimate drift on VIO alone, the later fixes followed the drift, and the check refused a correct map
            # (flight merge-b-final2-nominal-s7, 28 Nov 2026). After a MAP_OFFSET no later fix is used.
            self.pending_takeoff = st == "PENDING"
            # fix uncertainty (28 Nov 2026): match, boresight residual x AGL, map georeferencing, half-pixel; the bias allowance
            # goes into the protection level (fusion core)
            sigma, bias = fix_uncertainty(m.sigma_m, agl, self.bore_unc_deg, gsd, self.georef_sd_m)
            m.sigma_m = sigma
            self.last_bias_m = bias
            self.accepted += 1
            self.last_reason = "PENDING" if self.pending_takeoff else "NONE"
        else:
            self.rejected += 1
            self.last_reason = v.reason
        self.publish("VpsFix", {"accepted": v.accepted, "east_m": fe, "north_m": fn, "sigma_m": m.sigma_m,
                                "bias_m": getattr(self, "last_bias_m", 0.0),
                                "reason": v.reason}, health=v.health, reason=v.reason)

    def teardown(self):
        if self.ring is not None:
            self.ring.close()

    def assess(self):
        if self.off:
            return Health.OFF, self.last_reason
        if self.map_id is None or self.prior is None or self.last_reason == "NO_INPUT":
            return Health.DEGRADED, "NO_INPUT"
        if self.last_reason == "NONE":
            return Health.OK, "NONE"
        return Health.DEGRADED, self.last_reason       # OK never carries a reason (health.Status)
