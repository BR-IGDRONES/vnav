"""Service lifecycle on the merged base (services/common/service.py) over the real ZeroMQ BusTransport:
startup, heartbeat, degradation with a missing input (keeps running), crash containment, clean shutdown."""
import os
import shutil
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.common.health import Health  # noqa: E402
from services.common.bus import Publisher  # noqa: E402
from services.common.service import Service, BusTransport  # noqa: E402


class Degraded(Service):
    name = "degraded"
    subscribes = ["nobody"]

    def __init__(self):
        super().__init__(heartbeat_s=0.0)
        self.n = 0
        self.got = None

    def step(self, now_ns):
        self.n += 1
        m = self.receive(50)
        if m is not None:
            self.got = m

    def assess(self):
        return (Health.DEGRADED, "NO_INPUT") if self.got is None else (Health.OK, "NONE")


class Crashing(Service):
    name = "crashing"

    def step(self, now_ns):
        raise RuntimeError("boom")


class TestLifecycle(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-run-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_heartbeat_and_clean_shutdown_over_bus(self):
        class Counter(Service):
            name = "counter"
            def __init__(self):
                super().__init__(heartbeat_s=0.0)
                self.n = 0
            def step(self, now_ns):
                self.n += 1
        from services.common.bus import Subscriber
        sub = Subscriber(self.d, ["counter"])
        time.sleep(0.3)
        body = Counter()
        t = BusTransport(self.d, "counter")
        body.attach(t)
        time.sleep(0.3)                    # subscriber connects before the first message (slow joiner)
        self.assertEqual(body.run(max_steps=5), 0)
        self.assertEqual(body.n, 5)
        types = []
        for _ in range(80):
            m = sub.recv(50)
            if m is not None:
                types.append(m)
                if m.get("stopped"):
                    break
        self.assertTrue(any(m.get("type") == "Heartbeat" for m in types))
        self.assertTrue(any(m.get("stopped") for m in types))
        sub.close()
        t.close()

    def test_missing_optional_input_degrades_and_keeps_running(self):
        body = Degraded()
        body.attach(BusTransport(self.d, "degraded", body.subscribes))
        body.run(max_steps=20)
        self.assertEqual(body.n, 20)
        self.assertEqual(body.status.health, Health.DEGRADED)
        self.assertEqual(body.status.reason, "NO_INPUT")

    def test_input_arriving_recovers_status(self):
        pub = Publisher(self.d, "src")
        body = Degraded()
        body.subscribes = ["src"]
        t = BusTransport(self.d, "degraded", ["src"])
        body.attach(t)
        time.sleep(0.3)
        pub.send("X", {"v": 1}, health="OK", reason="NONE")
        body.run(max_steps=10)
        self.assertIsNotNone(body.got)
        self.assertEqual(body.status.health, Health.OK)
        t.close()
        pub.close()

    def test_crash_is_published_as_failed_and_propagates(self):
        from services.common.bus import Subscriber
        sub = Subscriber(self.d, ["crashing"])
        time.sleep(0.3)
        body = Crashing(heartbeat_s=0.0)
        t = BusTransport(self.d, "crashing")
        body.attach(t)
        time.sleep(0.3)
        with self.assertRaises(RuntimeError):
            body.run(max_steps=3)
        self.assertEqual(body.status.health, Health.FAILED)
        seen = []
        for _ in range(40):
            m = sub.recv(50)
            if m is not None:
                seen.append(m)
                if m.get("crashed"):
                    break
        self.assertTrue(any(m.get("crashed") for m in seen))
        sub.close()
        t.close()


if __name__ == "__main__":
    unittest.main()
