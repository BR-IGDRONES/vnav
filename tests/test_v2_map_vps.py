"""Map wiring for vps (v2) without SITL: a synthetic signed map package, the tile source (verification on open, tamper
detection), the map service's MapState, and the SIFT tile matcher recovering the true position from a nadir view."""
import json
import os
import shutil
import sys
import tempfile
import unittest
import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))

from services.map.core import PackageError, file_checksums, write_metadata  # noqa: E402
from services.map.tiles import TileSource  # noqa: E402
from services.vps.matcher import SiftTileMatcher  # noqa: E402

KEY = b"m" * 32
MPP = 0.5
SIZE_PX = 1000            # 500 m square


def make_package(d):
    rng = np.random.default_rng(5)
    base = rng.integers(0, 255, (SIZE_PX, SIZE_PX), dtype=np.uint8)
    tex = cv2.GaussianBlur(base, (0, 0), 1.2)
    np.save(os.path.join(d, "map.npy"), tex)
    meta = {"format": "2.0", "m_per_px": MPP,
            "bounds": {"e_min": 0.0, "e_max": SIZE_PX * MPP, "n_min": 0.0, "n_max": SIZE_PX * MPP},
            "files": file_checksums(d)}
    write_metadata(d, meta, KEY)
    return tex


class TestMapWiring(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-map-tiles-")
        self.tex = make_package(self.d)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_tile_source_opens_a_signed_package(self):
        t = TileSource(self.d, KEY)
        self.assertEqual(t.package_id, json.load(open(os.path.join(self.d, "metadata.json")))["signature"])
        win, (x0, y0) = t.window(250.0, 250.0, 50.0)
        self.assertEqual(win.shape[0], win.shape[1])
        self.assertTrue(np.array_equal(win, self.tex[y0:y0 + win.shape[0], x0:x0 + win.shape[1]]))

    def test_tampered_tile_is_refused_before_any_match(self):
        np.save(os.path.join(self.d, "map.npy"), np.zeros((SIZE_PX, SIZE_PX), np.uint8))
        with self.assertRaises(PackageError):
            TileSource(self.d, KEY)

    def test_wrong_key_is_refused(self):
        with self.assertRaises(PackageError):
            TileSource(self.d, b"x" * 32)

    def test_matcher_recovers_the_true_position_from_a_nadir_view(self):
        t = TileSource(self.d, KEY)
        agl, f_px = 200.0, 400.0                     # frame metres per pixel = agl / f_px = MPP, so the query is 1:1
        true_e, true_n = 240.0, 260.0
        side_px = int(200.0 / MPP)                   # 200 m footprint
        x0 = int((true_e - 100.0) / MPP)
        y0 = int((SIZE_PX * MPP - true_n - 100.0) / MPP)
        query = np.ascontiguousarray(self.tex[y0:y0 + side_px, x0:x0 + side_px])
        m = SiftTileMatcher(t, f_px)
        out = m(query, true_e + 30.0, true_n - 20.0, 25.0, agl)      # prior 36 m away
        self.assertIsNotNone(out)
        mr, fe, fn = out
        self.assertLess(np.hypot(fe - true_e, fn - true_n), 3.0)
        self.assertGreaterEqual(mr.inliers, 25)

    def test_matcher_refuses_invalid_altitude(self):
        t = TileSource(self.d, KEY)
        m = SiftTileMatcher(t, 400.0)
        self.assertIsNone(m(np.zeros((10, 10), np.uint8), 0.0, 0.0, 10.0, 0.0))


if __name__ == "__main__":
    unittest.main()


class TestVpsStartup(unittest.TestCase):
    """vps process startup: the body is built from the environment with the map package, and a missing setting is a
    named failure (never a silent start without a matcher)."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vnav-vps-start-")
        self.tex = make_package(self.d)
        self.kdir = tempfile.mkdtemp(prefix="vnav-vps-key-")      # the key is never inside the package
        self.keyfile = os.path.join(self.kdir, "key.bin")
        open(self.keyfile, "wb").write(KEY)
        os.chmod(self.keyfile, 0o600)                 # the loader refuses any other mode (production rule)
        self.env = {"VNAV_MAP_DIR": self.d, "VNAV_MAP_KEY_FILE": self.keyfile,
                    "VNAV_FRAME_SHAPE": "400,400,1", "VNAV_F_PX": "400", "VNAV_FRAME_RING": "vnav-start-frames"}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)
        shutil.rmtree(self.kdir, ignore_errors=True)

    def test_starts_with_tiles_and_matcher_from_the_map_package(self):
        from services.vps.__main__ import build_body
        body = build_body(self.env)
        self.assertEqual(body.name, "vps")
        self.assertIn("map", body.subscribes)
        self.assertIsNotNone(body.matcher)
        self.assertIsNone(body.map_id)                 # no package identity until the map service confirms it

    def test_missing_map_setting_is_a_named_failure(self):
        from services.vps.__main__ import build_body
        env = dict(self.env)
        del env["VNAV_MAP_DIR"]
        with self.assertRaises(RuntimeError) as cm:
            build_body(env)
        self.assertIn("VNAV_MAP_DIR", str(cm.exception))

    def test_tampered_package_stops_startup(self):
        from services.vps.__main__ import build_body
        np.save(os.path.join(self.d, "map.npy"), np.zeros((SIZE_PX, SIZE_PX), np.uint8))
        with self.assertRaises(PackageError):
            build_body(self.env)


class TestBoresightWiring(unittest.TestCase):
    """Regression (28 Nov 2026): the vps entry point never passed the calibrated boresight estimate, so no flight applied the
    boresight correction. The built body must carry the calibrated estimate (1.5 deg true + the 0.2 deg residual rule)."""

    def test_built_body_carries_the_calibrated_boresight_estimate(self):
        import tempfile, shutil
        from services.vps.__main__ import build_body, _calibrated_boresight_deg
        d = tempfile.mkdtemp(prefix="vnav-bore-")
        try:
            make_package(d)
            kdir = tempfile.mkdtemp(prefix="vnav-bore-k-")
            kf = os.path.join(kdir, "k.bin")
            open(kf, "wb").write(KEY)
            os.chmod(kf, 0o600)
            env = {"VNAV_MAP_DIR": d, "VNAV_MAP_KEY_FILE": kf, "VNAV_FRAME_SHAPE": "400,640,1", "VNAV_F_PX": "400"}
            body = build_body(env)
            self.assertAlmostEqual(body.bore_est_deg, _calibrated_boresight_deg())
            self.assertNotEqual(body.bore_est_deg, 0.0)
            shutil.rmtree(kdir, ignore_errors=True)
        finally:
            shutil.rmtree(d, ignore_errors=True)
