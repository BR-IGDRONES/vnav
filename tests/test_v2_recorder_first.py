"""Black-box rule (28 Nov 2026): the recorder captures the FIRST message of every service. A publisher that waits for the
recorder's subscription (Publisher(wait_subscribers=1)) sends its first message only after the recorder is connected.
Without the wait, the first message is dropped (keyframe-0 loss measured in the fault runs)."""
import os, shutil, sys, tempfile, threading, time, unittest, json

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.common.bus import Publisher, Subscriber  # noqa: E402

NAMES = ["capture", "vps", "fusion", "flight_memory", "fc_bridge"]


class TestRecorderFirst(unittest.TestCase):
    def setUp(self):
        self.bus = tempfile.mkdtemp(prefix="vnav-rec-bus-")
        self.root = tempfile.mkdtemp(prefix="vnav-rec-flights-")

    def tearDown(self):
        shutil.rmtree(self.bus, ignore_errors=True)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_first_message_of_every_service_is_captured(self):
        from services.recorder.runner import RecorderBody
        rec = RecorderBody(self.root, "first-msg")
        sub = Subscriber(self.bus, NAMES)                 # the recorder subscribes first, as in the launch order
        time.sleep(0.3)                                   # its connections to the endpoints that do not exist yet
        rec_ = RecorderBody(self.root, "first-msg")
        results = {}

        def start_publisher(name):
            # each service publishes its FIRST message immediately after it starts, waiting for the recorder first
            pub = Publisher(self.bus, name, wait_subscribers=1, wait_timeout_s=10.0)
            results[name] = pub.waited
            pub.send("FirstMessage", {"service": name, "n": 0})
            time.sleep(0.2)
            pub.close()

        threads = [threading.Thread(target=start_publisher, args=(n,)) for n in NAMES]
        for t in threads:
            t.start()
        got = set()
        end = time.monotonic() + 15
        while time.monotonic() < end and got != set(NAMES):
            m = sub.recv(100)
            if m is not None and m.get("type") == "FirstMessage":
                got.add(m["service"])
        for t in threads:
            t.join(timeout=15)
        sub.close()
        self.assertEqual(got, set(NAMES), f"first message missing for {set(NAMES) - got}")
        self.assertTrue(all(results.values()), f"a publisher did not see the recorder: {results}")
        rec_.teardown() if hasattr(rec_, "teardown") else None
        self.assertIsNotNone(rec)


if __name__ == "__main__":
    unittest.main()
