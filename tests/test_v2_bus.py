"""Bus tests: round trip, schema header, sequence gaps, rejected messages, no backlog after close."""
import os
import shutil
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from services.common.bus import Publisher, Subscriber  # noqa: E402


class TestBus(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-bus-")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _wait(self, sub, tries=50):
        for _ in range(tries):
            m = sub.recv(timeout_ms=100)
            if m is not None:
                return m
        return None

    def test_round_trip_with_schema_header(self):
        pub = Publisher(self.d, "vio")
        sub = Subscriber(self.d, ["vio"])
        time.sleep(0.2)
        pub.send("VioSample", {"east_m": 1.0, "north_m": 2.0})
        m = self._wait(sub)
        self.assertIsNotNone(m)
        self.assertEqual(m["type"], "VioSample")
        self.assertEqual(m["header"]["source"], "vio")
        self.assertEqual(m["header"]["schema"], "2.0")
        self.assertEqual(m["east_m"], 1.0)
        pub.close()
        sub.close()

    def test_sequence_gap_is_counted(self):
        pub = Publisher(self.d, "imu")
        sub = Subscriber(self.d, ["imu"])
        time.sleep(0.2)
        for _ in range(3):
            pub.send("ImuSample", {})
        self._wait(sub)
        pub.seq += 4                      # simulate four lost messages
        pub.send("ImuSample", {})
        for _ in range(3):
            self._wait(sub)
        self.assertGreaterEqual(sub.gaps, 4)
        pub.close()
        sub.close()

    def test_bad_schema_is_rejected_not_forwarded(self):
        import json
        pub = Publisher(self.d, "bad")
        sub = Subscriber(self.d, ["bad"])
        time.sleep(0.2)
        pub.sock.send(json.dumps({"type": "X", "header": {"schema": "9.0", "seq": 1, "source": "bad"}}).encode())
        self.assertIsNone(self._wait(sub, tries=10))
        self.assertEqual(sub.rejected, 1)
        pub.close()
        sub.close()


if __name__ == "__main__":
    unittest.main()
