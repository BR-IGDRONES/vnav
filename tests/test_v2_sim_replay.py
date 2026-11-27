"""Replay determinism on a synthetic record file (no SITL): two replays of the same inputs are identical."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from sim.v2.replay import replay_check  # noqa: E402


class TestReplay(unittest.TestCase):
    def test_two_replays_identical(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "inputs_outputs.jsonl")
        with open(path, "w") as f:
            for i in range(60):
                rec = {"phase": "flight", "t_s": i * 0.1, "vio": [0.1, 0.0, True],
                       "fix": [0.1 * (i + 1), 0.0, 0.8] if i % 10 == 0 else None,
                       "agl": 160.0, "ladder": "L0", "east_m": 0.0, "north_m": 0.0, "sigma_h_m": 1.0}
                f.write(json.dumps(rec) + "\n")
        rep = replay_check(path)
        self.assertTrue(rep["replay_vs_replay_identical"])
        self.assertEqual(rep["records"], 60)


if __name__ == "__main__":
    unittest.main()
