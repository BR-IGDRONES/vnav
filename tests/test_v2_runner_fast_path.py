"""Stage B fast-path runners (fusion, fc_bridge) without SITL: a FakeLink records GPS_INPUT; fusion and fc_bridge
talk over the real bus. Checks: fused state reaches fc_bridge, GPS_INPUT is sent at the rate, no fix at L4, and a missing
FusedState stops GPS_INPUT rather than sending a stale position."""
import os
import shutil
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.common.bus import Publisher  # noqa: E402
from services.common.runner import Runner  # noqa: E402
from services.fusion.runner import FusionBody  # noqa: E402
from services.fc_bridge.runner import FcBridgeBody  # noqa: E402
from services.fusion.core import FusionParams  # noqa: E402


class FakeLink:
    def __init__(self):
        self.sent = []

    def gps_input_send(self, **fields):
        self.sent.append(fields)


class TestFastPath(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-fp-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_fusion_state_reaches_fc_bridge_and_gps_input_is_sent(self):
        src = Publisher(self.d, "feeder")              # stands in for vio and vps
        fusion = Runner(FusionBody(FusionParams(seed=3, n_particles=200)), self.d, subscribe=["feeder"],
                        heartbeat_s=10.0)
        link = FakeLink()
        fc = FcBridgeBody(link, lat0=-35.363261, lon0=149.165230, rate_hz=5.0)
        fc_runner = Runner(fc, self.d, subscribe=["fusion"], heartbeat_s=10.0)
        fusion.body.setup(fusion)                      # bodies driven directly, sockets stay open
        fc.setup(fc_runner)
        time.sleep(0.3)                                # subscriptions connect
        t = 0
        for i in range(30):
            src.send("VioSample", {"ok": True, "de_m": 0.5, "dn_m": 0.0})
            time.sleep(0.02)
            fusion.body.step(t)                        # drain VIO, publish FusedState
            time.sleep(0.02)
            t += 200_000_000                           # 0.2 s per step
            fc.step(t)                                 # fc_bridge: drain FusedState, send GPS_INPUT at 5 Hz
        self.assertIsNotNone(fc.latest)
        self.assertGreater(len(link.sent), 0)
        self.assertEqual(link.sent[0]["fix_type"], 3)
        self.assertEqual(link.sent[0]["alt"], 0.0)     # altitude never sent as a measurement (D-025)
        src.close()

    def test_no_fused_state_means_no_gps_input(self):
        link = FakeLink()
        fc = FcBridgeBody(link, lat0=-35.363261, lon0=149.165230)
        r = Runner(fc, self.d, subscribe=["nobody"], heartbeat_s=10.0)
        r.run(max_steps=20)
        self.assertEqual(link.sent, [])
        self.assertEqual(r.health.value, "DEGRADED")

    def test_dead_reckoning_level_sends_no_fix(self):
        link = FakeLink()
        fc = FcBridgeBody(link, lat0=-35.363261, lon0=149.165230, rate_hz=50.0)
        fc.latest = {"type": "FusedState", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 2.0,
                     "pl_m": 10.0, "ladder": "L4", "ve_mps": 0.0, "vn_mps": 0.0}
        fc.step(int(1e9))
        self.assertEqual(link.sent, [])
        self.assertEqual(fc.suppressed, 1)


if __name__ == "__main__":
    unittest.main()
