"""sim_bridge (simulator only, D-026): owns SITL port 2 (TCP 5762). Reads SIM_STATE (physical truth) and
GLOBAL_POSITION_INT (time base only) and publishes SimTruth {t_s, e, n, agl} on the SIMULATOR bus. Truth never goes on the
flight bus. SITL only; never a flight controller."""
from __future__ import annotations

import json

import numpy as np
import os
import time
import sys

from services.common.health import Health
from services.common.service import Service
from vnav_core.frames import LocalENU

HOME = (-35.363261, 149.165230, 584.0)

def run_home(default):
    """The run's home (lat, lon, alt): VNAV_HOME='lat,lon,alt' set by the launcher; default keeps the synthetic run."""
    import os as _os
    raw = _os.environ.get("VNAV_HOME")
    if not raw:
        return default
    lat, lon, alt = (float(x) for x in raw.split(","))
    return (lat, lon, alt)
MSG_SIM_STATE = 108
MSG_GLOBAL_POSITION_INT = 33


class SimBridgeBody(Service):
    name = "sim"

    def __init__(self, link, home=None):
        home = run_home(HOME) if home is None else home
        super().__init__()
        self.link = link
        self.enu = LocalENU(home[0], home[1], home[2])
        self.home_alt = home[2]
        # the simulated vehicle model rests 0.193 m above its ground contact (iris model origin, measured at rest in Gazebo);
        # the truth AGL is measured to the ground contact (Gazebo mode sets VNAV_TRUTH_REST_OFFSET_M; synthetic keeps 0)
        self.rest_offset_m = float(os.environ.get("VNAV_TRUTH_REST_OFFSET_M", "0.0"))
        # Gazebo mode: the ground under the vehicle (DSM crop, home at its centre, 10 m) is subtracted, not the home altitude
        dsm = os.environ.get("VNAV_TRUTH_DSM")
        self._dsm = None if not dsm else np.load(dsm).astype(float)
        self._spacing = float(os.environ.get("VNAV_TRUTH_SPACING_M", "10.0"))   # sample spacing of the truth terrain
        self.t_boot = None
        self.truth_count = 0
        self._truth_f = None

    def terrain_rel_home(self, e: float, n: float) -> float:
        """Ground height at (e, n) relative to the home point (bilinear on the 10 m DSM crop centred on home)."""
        if self._dsm is None:
            return 0.0
        sp = self._spacing
        h = self._dsm.shape[0] // 2                        # the home point is the centre sample
        c = h + e / sp
        r = h - n / sp
        c0, r0 = int(np.floor(c)), int(np.floor(r))
        fc, fr = c - c0, r - r0
        d = self._dsm
        z = (d[r0, c0] * (1 - fc) * (1 - fr) + d[r0, c0 + 1] * fc * (1 - fr)
             + d[r0 + 1, c0] * (1 - fc) * fr + d[r0 + 1, c0 + 1] * fc * fr)
        return float(z - d[h, h])

    def step(self, now_ns: int) -> None:
        for kind, f in self.link.pump():
            if kind == "GLOBAL_POSITION_INT":
                self.t_boot = f["t_boot_s"]            # time base only; its position is the EKF estimate
            elif kind == "SIM_STATE" and self.t_boot is not None:
                e, n, _ = self.enu.to_enu(f["lat"], f["lon"], 0.0)
                agl = f["alt"] - self.home_alt - self.rest_offset_m - self.terrain_rel_home(e, n)
                self.truth_count += 1
                self.publish("SimTruth", {"t_s": self.t_boot, "e": e, "n": n, "agl": agl})
                if self._truth_f is not None:      # truth for the truth-based criteria (SIMULATION ONLY; not on any bus)
                    self._truth_f.write(json.dumps({"t_s": self.t_boot, "e": e, "n": n, "agl": agl}) + "\n")

    def assess(self):
        if self.truth_count == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"


class MavSimLink:
    """Reads SIM_STATE and GLOBAL_POSITION_INT on one SITL link (port 2). Requests both at 10 Hz."""

    def __init__(self, url: str, key: bytes | None = None):
        os.environ.setdefault("MAVLINK20", "1")
        os.environ.setdefault("MAVLINK_DIALECT", "ardupilotmega")
        from pymavlink import mavutil
        from services.fc_bridge.core import sign_mavlink_link
        mavutil.set_dialect("ardupilotmega")
        from services.common.identity import SIM, resolve
        from sim.v2.split.lanes import assert_lane
        assert_lane(int(url.rsplit(":", 1)[1]))
        ident = resolve(SIM)
        self.m = mavutil.mavlink_connection(url, source_system=ident.sysid, source_component=ident.compid)
        self.m.wait_heartbeat(timeout=60)
        if key is not None:
            sign_mavlink_link(self.m, key, mavutil, link_id=ident.link_id)   # SITL rejects unsigned commands once a key is set
        self._seen = set()
        self._last_req = -1e9
        time.sleep(2.0)                # SITL needs the new link to settle before it accepts requests
        self._request()

    def _request(self):
        """SITL drops the first stream request sent right after the heartbeat. Re-send until each message arrives."""
        for mid in (MSG_SIM_STATE, MSG_GLOBAL_POSITION_INT):
            if mid not in self._seen:
                self.m.mav.command_long_send(self.m.target_system, self.m.target_component, 511, 0, mid, 100000,
                                             0, 0, 0, 0, 0)
        self._last_req = time.time()

    def pump(self):
        out = []
        if time.time() - self._last_req >= 1.0 and len(self._seen) < 2:
            self._request()
        while True:
            msg = self.m.recv_match(blocking=True, timeout=0.02)   # non-blocking reads miss SITL's stream here
            if msg is None:
                break
            t = msg.get_type()
            if t == "GLOBAL_POSITION_INT":
                self._seen.add(MSG_GLOBAL_POSITION_INT)
                out.append(("GLOBAL_POSITION_INT", {"t_boot_s": msg.time_boot_ms / 1000.0}))
            elif t == "SIM_STATE":
                self._seen.add(MSG_SIM_STATE)
                out.append(("SIM_STATE", {"lat": msg.lat_int / 1e7, "lon": msg.lon_int / 1e7, "alt": msg.alt}))
        return out


def main() -> int:
    from sim.v2.split.transport import SplitTransport
    from services.fc_bridge.core import load_signing_key
    key = load_signing_key(os.environ["VNAV_KEY_FILE"], repo_root=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
    body = SimBridgeBody(MavSimLink(os.environ.get("VNAV_SIM_URL", "tcp:127.0.0.1:5762"), key))
    body.attach(SplitTransport(os.environ["VNAV_SIM_BUS_DIR"], "sim", []))
    if os.environ.get("VNAV_TRUTH_FILE"):
        body._truth_f = open(os.environ["VNAV_TRUTH_FILE"], "w", buffering=1)
    return body.run()


if __name__ == "__main__":
    sys.exit(main())
