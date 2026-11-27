"""Runner tests without SITL: startup, heartbeat, graceful degradation (a missing input does not stop the service),
crash containment (FAILED is published and the exception propagates), clean shutdown, setup failure exit code."""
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
from services.common.bus import Publisher, Subscriber  # noqa: E402
from services.common.runner import Runner, ServiceBody  # noqa: E402


class Counter(ServiceBody):
    name = "counter"

    def __init__(self):
        self.n = 0
        self.setup_called = False
        self.torn_down = False

    def setup(self, bus):
        self.setup_called = True

    def step(self, now_ns):
        self.n += 1

    def teardown(self):
        self.torn_down = True


class Degraded(ServiceBody):
    """Needs an optional input that never arrives: must keep running and report DEGRADED."""
    name = "degraded"

    def __init__(self):
        self.n = 0
        self.got = None

    def setup(self, bus):
        self.bus = bus

    def step(self, now_ns):
        self.n += 1
        m = self.bus.receive(50)
        if m is not None:
            self.got = m

    def status(self):
        return (Health.DEGRADED, "NO_INPUT") if self.got is None else (Health.OK, "NONE")


class Crashing(ServiceBody):
    name = "crashing"

    def step(self, now_ns):
        raise RuntimeError("boom")


class BadSetup(ServiceBody):
    name = "badsetup"

    def setup(self, bus):
        raise OSError("camera not found")


class TestRunner(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-run-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _collect(self, name):
        sub = Subscriber(self.d, [name])
        time.sleep(0.2)
        return sub

    def test_startup_heartbeat_and_clean_shutdown(self):
        body = Counter()
        r = Runner(body, self.d, heartbeat_s=0.0)
        sub = Subscriber(self.d, ["counter"])
        time.sleep(0.3)                       # subscription connects before the run starts
        rc = r.run(max_steps=5)
        self.assertEqual(rc, 0)
        self.assertTrue(body.setup_called)
        self.assertTrue(body.torn_down)
        self.assertEqual(body.n, 5)
        types = []
        for _ in range(60):
            m = sub.recv(50)
            if m is not None:
                types.append(m["type"])
                if m.get("stopped"):
                    break
        self.assertIn("Heartbeat", types)
        sub.close()

    def test_missing_optional_input_degrades_and_keeps_running(self):
        pub_dir = self.d
        body = Degraded()
        r = Runner(body, pub_dir, subscribe=["nobody"], heartbeat_s=0.0)
        r.run(max_steps=20)
        self.assertEqual(body.n, 20)                # kept running
        self.assertEqual(r.health, Health.DEGRADED)
        self.assertEqual(r.reason, "NO_INPUT")

    def test_input_arriving_recovers_status(self):
        pub = Publisher(self.d, "src")
        time.sleep(0.2)
        body = Degraded()
        r = Runner(body, self.d, subscribe=["src"], heartbeat_s=0.0)
        time.sleep(0.3)                       # let the subscription connect (PUB/SUB slow joiner)
        pub.send("X", {"v": 1})
        r.run(max_steps=10)
        self.assertIsNotNone(body.got)
        self.assertEqual(r.health, Health.OK)
        pub.close()

    def test_crash_is_published_as_failed_and_propagates(self):
        r = Runner(Crashing(), self.d, heartbeat_s=0.0)
        sub = Subscriber(self.d, ["crashing"])
        time.sleep(0.3)
        with self.assertRaises(RuntimeError):
            r.run(max_steps=3)
        self.assertEqual(r.health, Health.FAILED)
        seen = []
        for _ in range(40):
            m = sub.recv(50)
            if m is not None:
                seen.append(m)
                if m.get("crashed"):
                    break
        self.assertTrue(any(m.get("crashed") for m in seen))
        sub.close()

    def test_setup_failure_returns_nonzero_without_running_steps(self):
        rc = Runner(BadSetup(), self.d).run(max_steps=3)
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
