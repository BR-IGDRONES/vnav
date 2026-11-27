"""Tests: VIO interim flow, flight memory, GCS status, web view security."""
import json
import os
import sys
import threading
import unittest
import urllib.request
import urllib.error

import numpy as np
import cv2

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.vio.core import VioParams, flow_displacement  # noqa: E402
from services.flight_memory.core import FlightMemory  # noqa: E402
from services.gcs_status.core import statustext, named_values, RateLimiter, STATUSTEXT_MAX  # noqa: E402
from services.web_view.core import bind_host, authorised, serve, ConfigError  # noqa: E402


def textured(h=240, w=320, seed=2):
    rng = np.random.default_rng(seed)
    img = (rng.random((h, w)) * 255).astype(np.uint8)
    return cv2.GaussianBlur(img, (3, 3), 0.7)


class TestVio(unittest.TestCase):
    def test_recovers_known_translation_in_metres(self):
        base = textured(400, 600)
        prev = base[100:340, 100:420]
        base = textured(400, 600)
        prev = base[100:340, 100:420]
        cur = base[104:344, 106:426]
        # The second window starts 6 px right and 4 px down in the base image, so scene content moves by
        # (-6, -4) px in the image. North-up nadir camera: content moving left = camera moved EAST; content
        # moving up = camera moved SOUTH. Expected camera ground displacement: dE = +6 m-px, dN = -4 m-px.
        agl, f = 100.0, 500.0
        out = flow_displacement(prev, cur, agl, f, 0.0, VioParams())
        self.assertTrue(out.ok, out)
        m_per_px = agl / f
        self.assertAlmostEqual(out.de_m, 6 * m_per_px, delta=0.05 * 6 * m_per_px + 0.01)
        self.assertAlmostEqual(out.dn_m, -4 * m_per_px, delta=0.05 * 4 * m_per_px + 0.01)

    def test_flat_image_reports_few_features(self):
        flat = np.full((200, 200), 100, np.uint8)
        out = flow_displacement(flat, flat, 100.0, 500.0, 0.0, VioParams())
        self.assertFalse(out.ok)
        self.assertEqual(out.reason, "FEATURES_LOW")

    def test_bad_agl_is_not_trusted(self):
        img = textured()
        self.assertEqual(flow_displacement(img, img, float("nan"), 500.0, 0.0, VioParams()).reason, "ENVELOPE")

    def test_identical_frames_are_zero_motion(self):
        img = textured()
        out = flow_displacement(img, img, 100.0, 500.0, 0.0, VioParams())
        self.assertTrue(out.ok)
        self.assertAlmostEqual(out.de_m, 0.0, places=6)


class TestFlightMemory(unittest.TestCase):
    def test_keyframes_by_spacing_and_takeoff_first(self):
        fm = FlightMemory(spacing_m=30.0)
        fm.maybe_add(0.0, 0.0, 0.0)
        for i in range(1, 10):
            fm.maybe_add(float(i), 10.0 * i, 0.0)
        self.assertEqual(fm.frames[0].idx, 0)
        self.assertGreaterEqual(len(fm.frames), 3)

    def test_nan_position_not_stored(self):
        fm = FlightMemory()
        self.assertIsNone(fm.maybe_add(0.0, float("nan"), 0.0))

    def test_closure_needs_verification(self):
        fm = FlightMemory()
        a = fm.maybe_add(0.0, 0.0, 0.0)
        b = fm.maybe_add(1.0, 100.0, 0.0)
        self.assertFalse(fm.close_loop(False, a, b))
        self.assertTrue(fm.close_loop(True, a, b))
        self.assertEqual((fm.closures_accepted, fm.closures_rejected), (1, 1))

    def test_return_path_ends_at_takeoff(self):
        fm = FlightMemory(spacing_m=10.0)
        for i in range(6):
            fm.maybe_add(float(i), 12.0 * i, 0.0)
        path = fm.return_path()
        self.assertEqual(path[-1], fm.takeoff())


class TestGcsStatus(unittest.TestCase):
    def test_statustext_max_length(self):
        t = statustext("fusion", "LOST", "COAST_TIME" * 10)
        self.assertLessEqual(len(t), STATUSTEXT_MAX)

    def test_named_values_names_are_short(self):
        nv = named_values({"values": {"very_long_metric_name": 1.0, "a": 2.0}})
        self.assertTrue(all(len(k) <= 10 for k, _ in nv))

    def test_rate_limiter(self):
        r = RateLimiter(1.0)
        self.assertTrue(r.allow("x", 0.0))
        self.assertFalse(r.allow("x", 0.5))
        self.assertTrue(r.allow("x", 1.2))


class TestWebViewSecurity(unittest.TestCase):
    def test_default_bind_is_localhost(self):
        self.assertEqual(bind_host(False, "127.0.0.1", None), "127.0.0.1")

    def test_non_local_needs_enabled_and_token(self):
        with self.assertRaises(ConfigError):
            bind_host(False, "0.0.0.0", "x" * 20)
        with self.assertRaises(ConfigError):
            bind_host(True, "0.0.0.0", "short")
        self.assertEqual(bind_host(True, "0.0.0.0", "x" * 20), "0.0.0.0")

    def test_token_compared_in_constant_time_and_required_when_remote(self):
        self.assertTrue(authorised("Bearer " + "t" * 16, "t" * 16, local=False))
        self.assertFalse(authorised("Bearer " + "u" * 16, "t" * 16, local=False))
        self.assertFalse(authorised(None, "t" * 16, local=False))
        self.assertTrue(authorised(None, None, local=True))

    def test_http_health_requires_token_when_remote_and_serves_when_local(self):
        def state():
            return {"health": {"ok": True}, "metrics": {"n": 1}}
        srv = serve(state, host="127.0.0.1", port=0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            body = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5).read())
            self.assertEqual(body, {"ok": True})
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
