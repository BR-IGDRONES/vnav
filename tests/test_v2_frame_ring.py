"""Shared-memory frame ring: round trip, torn write, overwritten slot, stale frame, writer restart (epoch), reader restart,
sequence numbers and timestamps carried with each frame. Runs without SITL and without ZeroMQ."""
import sys
import os
import time
import unittest
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.common.frame_ring import (FrameRing, OK, NOT_READY, OVERWRITTEN, TORN, STALE,  # noqa: E402
                                         EPOCH_CHANGED, STATE_WRITING, HDR)


def img(v, h=8, w=8):
    return np.full((h, w, 1), v, dtype=np.uint8)


class TestFrameRing(unittest.TestCase):
    def setUp(self):
        self.name = f"vnav-test-{os.getpid()}-{time.monotonic_ns() % 10**9}"
        self.w = FrameRing(self.name, slots=4, height=8, width=8)
        self.w.open_writer()

    def tearDown(self):
        try:
            self.w.close(unlink=True)
        except Exception:
            pass

    def reader(self):
        r = FrameRing(self.name, slots=4, height=8, width=8)
        r.open_reader()
        return r

    def test_round_trip_carries_seq_epoch_and_capture_time(self):
        seq, ep, t = self.w.write(img(7), t_ns=123_456)
        r = self.reader()
        res = r.read(seq, ep, now_ns=123_500)
        self.assertEqual(res.status, OK)
        self.assertTrue(np.array_equal(res.image, img(7)))
        self.assertEqual((res.seq, res.epoch, res.t_ns), (seq, ep, 123_456))
        r.close()

    def test_frames_are_independent_copies(self):
        seq, ep, t = self.w.write(img(1), t_ns=10)
        r = self.reader()
        res = r.read(seq, ep, now_ns=20)
        self.w.write(img(9), t_ns=30)              # overwrite the slot only after the read
        self.assertEqual(int(res.image[0, 0, 0]), 1)
        r.close()

    def test_overwritten_slot_is_reported_not_used(self):
        first = self.w.write(img(1), t_ns=10)
        for i in range(5):                          # 4 slots: the first frame's slot is reused
            self.w.write(img(2 + i), t_ns=20 + i)
        r = self.reader()
        res = r.read(first[0], first[1], now_ns=30)
        self.assertEqual(res.status, OVERWRITTEN)
        self.assertIsNone(res.image)
        r.close()

    def test_frame_not_yet_written_is_not_ready(self):
        r = self.reader()
        res = r.read(1, self.w.epoch, now_ns=10)
        self.assertEqual(res.status, NOT_READY)
        r.close()

    def test_writer_in_progress_is_torn_not_used(self):
        seq, ep, t = self.w.write(img(4), t_ns=10)
        # simulate the writer starting the next write into the same slot: state WRITING
        off = (seq % self.w.slots) * self.w.stride
        HDR.pack_into(self.w.shm.buf, off, seq, t, ep, 0, STATE_WRITING)
        r = self.reader()
        res = r.read(seq, ep, now_ns=20)
        self.assertIsNone(res.image)
        self.assertIn(res.status, (NOT_READY, TORN))
        r.close()

    def test_stale_frame_is_reported_not_used(self):
        seq, ep, t = self.w.write(img(5), t_ns=0)
        r = self.reader()
        res = r.read(seq, ep, now_ns=time.monotonic_ns() + 2_000_000_000, stale_ns=500_000_000)
        self.assertEqual(res.status, STALE)
        self.assertIsNone(res.image)
        r.close()

    def test_writer_restart_gives_new_epoch_and_old_frames_are_rejected(self):
        seq, old_ep, _ = self.w.write(img(3), t_ns=10)
        r = self.reader()
        self.w.close()                              # writer process stops (ring kept: no unlink)
        w2 = FrameRing(self.name, slots=4, height=8, width=8)
        w2.open_writer()                            # restart: new epoch, sequence starts at 1
        self.assertNotEqual(w2.epoch, old_ep)
        new_seq, new_ep, _ = w2.write(img(6), t_ns=50)
        self.assertEqual(new_seq, 1)
        res_old = r.read(seq, old_ep, now_ns=60)    # reader still holding the old doorbell
        self.assertIn(res_old.status, (EPOCH_CHANGED, NOT_READY, OVERWRITTEN))
        self.assertIsNone(res_old.image)
        res_new = r.read(new_seq, new_ep, now_ns=60)
        self.assertEqual(res_new.status, OK)
        self.assertEqual(int(res_new.image[0, 0, 0]), 6)
        r.close()
        w2.close(unlink=True)
        self.w = FrameRing(self.name, slots=4, height=8, width=8)   # so tearDown still has a writer object
        self.w.writer = False

    def test_reader_restart_starts_from_the_latest_doorbell(self):
        for i in range(3):
            self.w.write(img(i + 1), t_ns=10 + i)
        r1 = self.reader()
        r1.close()                                  # reader process restarts
        r2 = self.reader()
        db = r2.latest_doorbell()
        self.assertEqual(db[0], 3)
        res = r2.read(db[0], db[1], now_ns=20)
        self.assertEqual(res.status, OK)
        self.assertEqual(int(res.image[0, 0, 0]), 3)
        r2.close()

    def test_shape_mismatch_is_refused(self):
        with self.assertRaises(ValueError):
            self.w.write(np.zeros((4, 4, 1), dtype=np.uint8))


if __name__ == "__main__":
    unittest.main()
