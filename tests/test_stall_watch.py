"""StallWatch (closed_loop_v7): the watchdog must not log stalls once the flight loop has ended.
Fix for 'stall at end-of-run I/O' (health board item H-1). Fails before the fix (no stop())."""
import json, os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sitl"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class TestStallWatch(unittest.TestCase):
    def test_stall_is_logged_while_loop_is_silent_then_not_after_stop(self):
        import closed_loop_v7 as cl
        d = tempfile.mkdtemp()
        w = cl.StallWatch(d)
        time.sleep(0.6)                      # loop silent: must log a stall
        w.log.flush()
        before = [json.loads(l) for l in open(os.path.join(d, "stall_log.jsonl")) if '"stall"' in l]
        self.assertGreaterEqual(len(before), 1, "a silent loop must produce a stall event")
        w.stop()                             # loop has ended: no more stall events
        n_at_stop = len([l for l in open(os.path.join(d, "stall_log.jsonl")) if '"stall"' in l])
        time.sleep(0.8)
        w.log.flush()
        n_after = len([l for l in open(os.path.join(d, "stall_log.jsonl")) if '"stall"' in l])
        self.assertEqual(n_after, n_at_stop, "no stall may be logged after stop() (end-of-run writes)")


if __name__ == "__main__":
    unittest.main()
