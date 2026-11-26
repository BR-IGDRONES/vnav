"""Real-footage VPS tool, end to end on SYNTHETIC DJI-shaped data (10 s flight). Not real footage.
Checks: the synthetic generator writes video, SRT and map package; the tool matches the frames and its error vs the
logged GPS is small; a flipped yaw sign gives clearly worse matching (the convention is checked)."""
import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PY = sys.executable


class TestFootageVps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="vnav_dji_")
        subprocess.run([PY, "-I", os.path.join(ROOT, "scripts", "make_dji_synthetic.py"), "--out", cls.dir,
                        "--seconds", "10"], check=True, cwd=ROOT, capture_output=True, timeout=900)

    def run_tool(self, sign, out):
        r = subprocess.run([PY, "-I", os.path.join(ROOT, "scripts", "footage_vps.py"),
                            "--video", os.path.join(self.dir, "flight.mp4"),
                            "--srt", os.path.join(self.dir, "flight.SRT"),
                            "--map", os.path.join(self.dir, "map_package"),
                            "--focal-px", "800", "--out", os.path.join(self.dir, out),
                            "--step-s", "2", "--yaw-sign", str(sign)],
                           cwd=ROOT, capture_output=True, text=True, timeout=900)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.load(open(os.path.join(self.dir, out, "summary.json")))

    def test_generator_outputs_exist(self):
        for f in ["flight.mp4", "flight.SRT", os.path.join("map_package", "metadata.json")]:
            self.assertTrue(os.path.exists(os.path.join(self.dir, f)), f)

    def test_tool_matches_and_agrees_with_logged_gps(self):
        s = self.run_tool(+1, "plus")
        self.assertGreaterEqual(s["match_rate"], 0.8)
        self.assertLess(s["error_vs_logged_gps_m"]["median"], 2.0)
        self.assertIn("SYNTHETIC", " ".join(s["labels"]))

    def test_flipped_yaw_sign_is_worse(self):
        good = self.run_tool(+1, "plus2")
        bad = self.run_tool(-1, "minus")
        self.assertGreater(good["match_rate"], bad["match_rate"])


if __name__ == "__main__":
    unittest.main()
