"""Lane lock (Session 1, 28 Nov 2026): one run per lane; a second launch on the same lane is refused; the lock is released when
the holder exits (a crashed run cannot leave a stale lock)."""
import os, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from sim.v2.split import lanelock  # noqa: E402


class TestLaneLock(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="vnav-locks-")
        self._old = lanelock.LOCK_DIR
        lanelock.LOCK_DIR = self.dir
        lanelock._HELD.clear()

    def tearDown(self):
        for fd in lanelock._HELD:
            os.close(fd)
        lanelock._HELD.clear()
        lanelock.LOCK_DIR = self._old
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_lanes_match_the_agreed_ports(self):
        self.assertEqual(lanelock.lane_of(5760), "integration")
        self.assertEqual(lanelock.lane_of(5799), "integration")
        self.assertEqual(lanelock.lane_of(5800), "algo-a")
        self.assertEqual(lanelock.lane_of(5879), "algo-b")
        with self.assertRaises(ValueError):
            lanelock.lane_of(5880)

    def test_second_launch_on_the_same_lane_is_refused_in_another_process(self):
        lanelock.hold_lane(5760, tag="first")
        code = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
                "from sim.v2.split import lanelock\n"
                "lanelock.LOCK_DIR = %r\n"
                "try:\n"
                "    lanelock.hold_lane(5765, tag='second')\n"
                "    print('ACQUIRED')\n"
                "except lanelock.LaneBusy as e:\n"
                "    print('BUSY', e)\n") % (ROOT, os.path.join(ROOT, "libs"), self.dir)
        out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True).stdout
        self.assertTrue(out.startswith("BUSY"), out)

    def test_other_lane_is_free(self):
        lanelock.hold_lane(5760, tag="first")
        self.assertEqual(lanelock.hold_lane(5800, tag="algo-a run"), "algo-a")

    def test_released_when_the_holder_exits(self):
        code = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
                "from sim.v2.split import lanelock\n"
                "lanelock.LOCK_DIR = %r\n"
                "lanelock.hold_lane(5840, tag='exits')\n") % (ROOT, os.path.join(ROOT, "libs"), self.dir)
        subprocess.run([sys.executable, "-I", "-c", code], check=True)
        self.assertEqual(lanelock.hold_lane(5840, tag="after"), "algo-b")


if __name__ == "__main__":
    unittest.main()
