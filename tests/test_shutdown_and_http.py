"""Clean exit (H-3) and the MJPEG browser view (no camera needed).
Fails before the change (modules did not exist)."""
import os, subprocess, sys, textwrap, unittest, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
ROOT = os.path.join(os.path.dirname(__file__), "..")


class TestExitClean(unittest.TestCase):
    def test_exit_clean_returns_0_with_a_live_native_like_thread(self):
        code = textwrap.dedent("""
            import sys, threading, time
            sys.path.insert(0, "src")
            import vnav_shutdown
            threading.Thread(target=time.sleep, args=(60,), daemon=False).start()   # would block a normal exit
            print("work done", flush=True)
            vnav_shutdown.exit_clean(0)
        """)
        r = subprocess.run([sys.executable, "-I", "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("work done", r.stdout)
        self.assertNotIn("terminate called", r.stderr)
        self.assertNotIn("Aborted", r.stderr)


class TestMjpeg(unittest.TestCase):
    def test_serves_page_snapshot_and_stream(self):
        import vnav_http
        srv = vnav_http.MjpegServer(port=0, max_fps=10).start()
        try:
            base = f"http://127.0.0.1:{srv.port}"
            self.assertEqual(urllib.request.urlopen(base + "/", timeout=5).status, 200)
            srv.set_frame(b"\xff\xd8 test frame \xff\xd9")
            self.assertIn(b"test frame", urllib.request.urlopen(base + "/frame", timeout=5).read())
            resp = urllib.request.urlopen(base + "/stream", timeout=5)
            self.assertIn("multipart/x-mixed-replace", resp.headers["Content-Type"])
            chunk = resp.read1(4096)
            self.assertIn(b"--frame", chunk)
            resp.close()
        finally:
            srv.stop()


class TestCameraShutdown(unittest.TestCase):
    @unittest.skipUnless(os.path.exists("/dev/video0"), "needs the OV9281 at /dev/video0")
    def test_sigint_clean_exit_and_camera_released(self):
        import signal, time
        p = subprocess.Popen([sys.executable, "-I", "scripts/track_view.py", "--seconds", "120", "--scale", "0.5",
                              "--profile", "OV9281_hw_lens_pending", "--label", "shutdown test"],
                             cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(8)                              # capture running
        p.send_signal(signal.SIGINT)
        out, err = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 0, err[-800:])
        self.assertNotIn("terminate called", err)
        self.assertNotIn("Aborted", err)
        fd = os.open("/dev/video0", os.O_RDWR | os.O_NONBLOCK)   # free again: opening must succeed
        os.close(fd)


if __name__ == "__main__":
    unittest.main()
