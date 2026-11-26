"""Browser view for the tracking tool: an MJPEG stream over HTTP (standard library only).

MjpegServer serves:
  /        a page with the live image
  /stream  multipart/x-mixed-replace JPEG stream (about 10 frames per second at most)
  /frame   the latest JPEG (for a single snapshot)
set_frame() is called from a producer thread; the server never blocks the producer.
"""
import http.server
import socket
import threading
import time

PAGE = b"""<!doctype html><html><head><meta charset="utf-8"><title>OV9281 tracking</title>
<style>body{background:#111;color:#ddd;font-family:sans-serif;margin:0;padding:12px}
img{max-width:100%;height:auto;border:1px solid #333}</style></head>
<body><h3>OV9281 live tracking (uncalibrated, reduced demo)</h3>
<img src="/stream" alt="live tracking image"></body></html>"""


def lan_ip():
    """The address other machines on the LAN can reach (best effort; falls back to 127.0.0.1)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


class MjpegServer:
    def __init__(self, port=8080, host="0.0.0.0", max_fps=10.0):
        self.port = int(port)
        self.host = host
        self.min_gap = 1.0 / max_fps
        self._cond = threading.Condition()
        self._jpeg = None
        self._seq = 0
        self._httpd = None
        self._thread = None

    def set_frame(self, jpeg_bytes):
        with self._cond:
            self._jpeg = jpeg_bytes
            self._seq += 1
            self._cond.notify_all()

    def _make_handler(self):
        server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):          # keep the console quiet
                pass

            def do_GET(self):
                if self.path in ("/", "/index.html"):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(PAGE)))
                    self.end_headers()
                    self.wfile.write(PAGE)
                elif self.path == "/frame":
                    with server._cond:
                        data = server._jpeg
                    if data is None:
                        self.send_error(503, "no frame yet")
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                elif self.path == "/stream":
                    self.send_response(200)
                    self.send_header("Age", "0")
                    self.send_header("Cache-Control", "no-cache, private")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                    self.end_headers()
                    last = -1
                    try:
                        while True:
                            with server._cond:
                                server._cond.wait_for(lambda: server._seq != last, timeout=2.0)
                                data, last = server._jpeg, server._seq
                            if data is None:
                                continue
                            self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\n"
                                             b"Content-Length: " + str(len(data)).encode() + b"\r\n\r\n")
                            self.wfile.write(data)
                            self.wfile.write(b"\r\n")
                            time.sleep(server.min_gap)
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        return                      # the viewer went away
                else:
                    self.send_error(404)

        return Handler

    def start(self):
        self._httpd = http.server.ThreadingHTTPServer((self.host, self.port), self._make_handler())
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, name="mjpeg", daemon=True)
        self._thread.start()
        return self

    def url(self):
        return f"http://{lan_ip()}:{self.port}"

    def stop(self):
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
