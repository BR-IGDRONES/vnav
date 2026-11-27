"""Tests for services/common: health reason codes, sd_notify, metrics, service base."""
import os
import socket
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.common.health import Health, Status, REASONS  # noqa: E402
from services.common import sdnotify  # noqa: E402
from services.common.metrics import Metrics  # noqa: E402
from services.common.service import Service  # noqa: E402


class TestHealth(unittest.TestCase):
    def test_ok_carries_no_reason(self):
        with self.assertRaises(ValueError):
            Status("x", Health.OK, "NO_INPUT")

    def test_unknown_reason_rejected(self):
        with self.assertRaises(ValueError):
            Status("x", Health.LOST, "MADE_UP")

    def test_as_dict_has_text(self):
        d = Status("vio", Health.DEGRADED, "FEATURES_LOW").as_dict()
        self.assertEqual(d["reason_text"], REASONS["FEATURES_LOW"])


class TestSdNotify(unittest.TestCase):
    def test_noop_without_socket(self):
        old = os.environ.pop("NOTIFY_SOCKET", None)
        try:
            self.assertFalse(sdnotify.ready())
            self.assertIsNone(sdnotify.watchdog_interval_s())
        finally:
            if old is not None:
                os.environ["NOTIFY_SOCKET"] = old

    def test_ready_and_watchdog_reach_socket(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "notify.sock")
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        srv.bind(path)
        os.environ["NOTIFY_SOCKET"] = path
        try:
            self.assertTrue(sdnotify.ready())
            self.assertEqual(srv.recv(100), b"READY=1")
            self.assertTrue(sdnotify.watchdog())
            self.assertEqual(srv.recv(100), b"WATCHDOG=1")
        finally:
            del os.environ["NOTIFY_SOCKET"]
            srv.close()

    def test_watchdog_interval_is_half(self):
        os.environ["WATCHDOG_USEC"] = "4000000"
        try:
            self.assertAlmostEqual(sdnotify.watchdog_interval_s(), 2.0)
        finally:
            del os.environ["WATCHDOG_USEC"]


class TestMetrics(unittest.TestCase):
    def test_latency_summary(self):
        m = Metrics()
        for v in range(1, 101):
            m.observe_latency_ms("fast", float(v))
        s = m.latency_summary("fast")
        self.assertEqual(s["n"], 100)
        self.assertEqual(s["median_ms"], 50.0)
        self.assertEqual(s["p99_ms"], 99.0)
        self.assertEqual(s["max_ms"], 100.0)

    def test_counters(self):
        m = Metrics()
        m.inc("frames", 3)
        self.assertEqual(m.snapshot()["counters"]["frames"], 3)


class Dummy(Service):
    name = "dummy"

    def __init__(self):
        super().__init__(heartbeat_s=0.0)
        self.n = 0

    def step(self, now_ns):
        self.n += 1
        if self.n >= 5:
            self.request_stop()


class Recorder:
    """Fake transport: keeps every published message."""
    def __init__(self):
        self.sent = []

    def publish(self, msg_type, body, health=None, reason=None):
        self.sent.append((msg_type, dict(body), health, reason))
        return len(self.sent)

    def receive(self, timeout_ms=0):
        return None


class TestServiceBase(unittest.TestCase):
    def test_loop_runs_until_stop_and_heartbeats(self):
        s = Dummy()
        t = Recorder()
        s.attach(t)
        self.assertEqual(s.run(), 0)
        self.assertEqual(s.n, 5)
        self.assertTrue(any(m[0] == "Heartbeat" for m in t.sent))
        self.assertEqual(t.sent[-1][1].get("stopped"), True)

    def test_exception_sets_failed_and_propagates(self):
        class Boom(Service):
            name = "boom"

            def step(self, now_ns):
                raise RuntimeError("x")
        b = Boom(heartbeat_s=0.0)
        with self.assertRaises(RuntimeError):
            b.run()
        self.assertEqual(b.status.health, Health.FAILED)
        self.assertEqual(b.metrics.counters["crashes"], 1)

    def test_setup_failure_returns_one(self):
        class BadSetup(Service):
            name = "badsetup"

            def setup(self):
                raise OSError("no camera")
        self.assertEqual(BadSetup().run(max_steps=3), 1)


if __name__ == "__main__":
    unittest.main()
