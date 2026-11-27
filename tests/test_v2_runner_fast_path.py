"""Fast path over the real bus (fusion -> fc_bridge) without SITL. A FakeLink records GPS_INPUT. Checks: fused state
reaches fc_bridge, GPS_INPUT is sent at the rate with a sentinel altitude, no fix at L4, and a missing FusedState stops
GPS_INPUT rather than sending a stale position."""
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
from services.common.service import BusTransport  # noqa: E402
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
        src = Publisher(self.d, "feeder")                 # stands in for vio and vps
        fusion = FusionBody(FusionParams(seed=3, n_particles=200))
        fusion.subscribes = ["feeder"]
        fusion.attach(BusTransport(self.d, "fusion", ["feeder"]))
        link = FakeLink()
        fc = FcBridgeBody(link, lat0=-35.363261, lon0=149.165230, rate_hz=5.0)
        fc.attach(BusTransport(self.d, "fc_bridge", ["fusion"]))
        time.sleep(0.3)                                   # subscriptions connect
        t = 0
        for _ in range(30):
            src.send("VioSample", {"ok": True, "de_m": 0.5, "dn_m": 0.0}, health="OK", reason="NONE")
            time.sleep(0.02)
            fusion.step(t)
            time.sleep(0.02)
            t += 200_000_000
            fc.step(t)
        self.assertIsNotNone(fc.latest)
        self.assertGreater(len(link.sent), 0)
        self.assertEqual(link.sent[0]["fix_type"], 3)
        self.assertEqual(link.sent[0]["alt"], 0.0)        # altitude never sent as a measurement (D-025)
        src.close()

    def test_no_fused_state_means_no_gps_input(self):
        link = FakeLink()
        fc = FcBridgeBody(link, lat0=-35.363261, lon0=149.165230)
        fc.step(int(1e9))
        self.assertEqual(link.sent, [])
        self.assertEqual(fc.assess()[0].value, "DEGRADED")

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
