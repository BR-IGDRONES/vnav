"""fc_bridge as a service process (Stage B). Consumes FusedState, builds GPS_INPUT with the tested rules (fix or no fix by
ladder level, honest accuracy, vertical fields ignored, D-023/D-025), and sends it on the MAVLink link through the link
object it is given. A missing FusedState stops GPS_INPUT (never a stale position). The link is injected, so the body is
testable without SITL. Signing uses the key from services/fc_bridge/core.load_signing_key (file outside git)."""
from __future__ import annotations

from services.common.health import Health
from services.common.service import Service
from services.fc_bridge.core import FixInputs, LinkWatch, gps_input_fields, gps_week_and_ms
from vnav_core.frames import LocalENU


class FcBridgeBody(Service):
    name = "fc_bridge"
    subscribes = ["fusion"]

    def __init__(self, link, lat0: float, lon0: float, rate_hz: float = 5.0):
        super().__init__()
        self.link = link                     # object with gps_input_send(**fields); injected (SITL or test double)
        self.lat0, self.lon0 = lat0, lon0
        self.enu = LocalENU(lat0, lon0, 0.0)
        self.period = 1.0 / rate_hz
        self.last_send = -1e9
        self.latest: dict | None = None
        self.sent = 0
        self.suppressed = 0
        self.watch = LinkWatch(timeout_s=2.0)

    def setup(self):
        pass

    def step(self, now_ns: int) -> None:
        now = now_ns / 1e9
        for _ in range(64 if self._transport is not None else 0):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") == "FusedState":
                self.latest = m
        if self.latest is None:
            return
        if now - self.last_send < self.period:
            return
        f = self.latest
        lat, lon, _h = self.enu.to_geodetic(f["east_m"], f["north_m"], 0.0)
        fields = gps_input_fields(
            FixInputs(lat_deg=lat, lon_deg=lon, alt_m=0.0, sigma_h_m=f["sigma_h_m"],
                      sigma_v_m=2.0, ve_mps=f["ve_mps"], vn_mps=f["vn_mps"], ladder=f["ladder"],
                      protection_level_m=f["pl_m"]),
            t_usec=int(now * 1e6), unix_s=f.get("unix_s", now), hz=1.0 / self.period)
        if fields is None:
            self.suppressed += 1            # ladder L4/L5 or a non-finite estimate: no fix is sent
            self.last_send = now
            return
        week, ms = gps_week_and_ms(f.get("unix_s", now))
        fields["time_week"], fields["time_week_ms"] = week, ms
        self.link.gps_input_send(**fields)
        self.sent += 1
        self.last_send = now

    def assess(self):
        if self.latest is None:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"
