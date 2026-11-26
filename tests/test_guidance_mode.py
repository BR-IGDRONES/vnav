"""S-1b: guidance commands only in GUIDED mode (health board S-1b). Fails before the fix (no guidance_allowed)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "sitl"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


class TestGuidanceMode(unittest.TestCase):
    def test_guidance_only_in_guided(self):
        import closed_loop_v7 as cl
        self.assertTrue(cl.guidance_allowed(4))          # GUIDED
        self.assertFalse(cl.guidance_allowed(9))         # LAND (after an EKF failsafe)
        self.assertFalse(cl.guidance_allowed(6))         # RTL
        self.assertFalse(cl.guidance_allowed(None))      # mode not known yet

    def test_runner_guards_the_position_target(self):
        import closed_loop_v7 as cl
        src = open(cl.__file__).read()
        self.assertIn("guidance_allowed(st[\"mode\"])", src)


if __name__ == "__main__":
    unittest.main()
