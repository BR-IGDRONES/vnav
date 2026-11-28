"""Fast path without SITL (D-026): fusion ticks on VioSample with SOURCE time and publishes FusedState with the GPS_INPUT
fields from the validated pipeline; fc_bridge sends GPS_INPUT only from a fresh FusedState, never sends at L4/L5 (gps None),
and stops when the estimate goes stale. A FakeLink records what would go to the FC."""
import os, shutil, sys, tempfile, time, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.common.health import Health  # noqa: E402
from services.fc_bridge.runner import FcBridgeBody  # noqa: E402
from services.fusion.runner import FusionBody  # noqa: E402


class FakeLink:
    def __init__(self, fc_msgs=()):
        self.sent = []
        self.fc_msgs = list(fc_msgs)

    def gps_input_send(self, **fields):
        self.sent.append(fields)

    def pump(self):
        out, self.fc_msgs = self.fc_msgs, []
        return out

    def signed_ping(self):
        self.pings = getattr(self, "pings", 0) + 1

    def timesync_request(self, ts1_ns):
        self.timesyncs = getattr(self, "timesyncs", 0) + 1

    def request_param(self, name):
        self.requested = getattr(self, "requested", []) + [name]


class Feed:
    """Drives a body directly: messages go into its inbox, and its published messages are recorded."""
    def __init__(self):
        self.inbox = []
        self.out = []

    def receive(self, timeout_ms=0):
        return self.inbox.pop(0) if self.inbox else None

    def publish(self, msg_type, body, health=None, reason=None):
        self.out.append((msg_type, dict(body)))
        return len(self.out)


class TestFusion(unittest.TestCase):
    def test_ticks_on_vio_with_source_time_and_publishes_gps_fields(self):
        f = FusionBody()
        feed = Feed()
        f.attach(feed)
        for i in range(20):
            if i == 0:
                feed.inbox.append({"type": "FcState", "agl_m": 0.2})   # a normal start: on the ground, before any tick
            feed.inbox.append({"type": "VioSample", "t_s": 0.1 * (i + 1), "ok": True, "de_m": 0.3, "dn_m": 0.0})
        f.step(0)
        fused = [b for t, b in feed.out if t == "FusedState"]
        self.assertEqual(len(fused), 20)
        self.assertEqual(fused[-1]["t_s"], 2.0)                       # source time, not the local clock
        self.assertIsNotNone(fused[-1]["gps"])
        self.assertEqual(fused[-1]["gps"]["fix_type"], 3)

    def test_out_of_order_sample_never_ticks_backwards(self):
        f = FusionBody()
        feed = Feed()
        f.attach(feed)
        feed.inbox = [{"type": "FcState", "agl_m": 0.2},
                      {"type": "VioSample", "t_s": 1.0, "ok": True, "de_m": 0.0, "dn_m": 0.0},
                      {"type": "VioSample", "t_s": 0.5, "ok": True, "de_m": 0.0, "dn_m": 0.0}]
        f.step(0)
        self.assertEqual(len([1 for t, _ in feed.out if t == "FusedState"]), 1)

    def test_no_input_is_degraded(self):
        self.assertEqual(FusionBody().assess(), (Health.DEGRADED, "NO_INPUT"))


class TestFcBridge(unittest.TestCase):
    def fused(self, gps=None, t=0.0):
        return {"type": "FusedState", "t_s": t, "gps": gps}

    def gps(self):
        return {"fix_type": 3, "lat": 1, "lon": 2, "alt": 0.0, "ignore_flags": 1 | 16 | 128}

    def test_sends_gps_input_from_fresh_fused_state(self):
        link = FakeLink()
        b = FcBridgeBody(link, rate_hz=5.0)
        feed = Feed()
        feed.inbox = [self.fused(self.gps())]
        b.attach(feed)
        b.step(0)
        self.assertEqual(len(link.sent), 1)
        self.assertEqual(link.sent[0]["alt"], 0.0)                   # altitude never a measurement (D-025)
        self.assertIn("time_usec", link.sent[0])

    def test_no_fix_at_ladder_l4_sends_nothing(self):
        link = FakeLink()
        b = FcBridgeBody(link, rate_hz=50.0)
        feed = Feed()
        feed.inbox = [self.fused(None)]
        b.attach(feed)
        b.step(0)
        self.assertEqual(link.sent, [])
        self.assertEqual(b.suppressed, 1)

    def test_stale_estimate_stops_gps_input(self):
        link = FakeLink()
        b = FcBridgeBody(link, rate_hz=50.0, stale_s=0.05)
        feed = Feed()
        feed.inbox = [self.fused(self.gps())]
        b.attach(feed)
        b.step(0)
        self.assertEqual(len(link.sent), 1)
        time.sleep(0.1)
        b.step(0)
        self.assertEqual(len(link.sent), 1)                           # no resend of an old estimate

    def test_fc_state_is_published_from_the_link(self):
        link = FakeLink([("HEARTBEAT", {"armed": True, "mode": 4}),
                         ("EXTENDED_SYS_STATE", {"landed": 2}),
                         ("GLOBAL_POSITION_INT", {"t_boot_s": 12.5, "agl_m": 40.0})])
        b = FcBridgeBody(link)
        feed = Feed()
        b.attach(feed)
        b.step(0)
        fc = [x for t, x in feed.out if t == "FcState"]
        self.assertEqual(fc[-1]["armed"], True)
        self.assertEqual(fc[-1]["landed"], 2)
        self.assertEqual(fc[-1]["agl_m"], 40.0)


if __name__ == "__main__":
    unittest.main()
