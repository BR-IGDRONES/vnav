"""Browser view core (v2, P7, P9). Security rules, enforced here and tested:
- binds to 127.0.0.1 by default (no port open to the network),
- binding to any other address requires enabled=True AND a token of at least 16 characters,
- every request to a non-local binding needs the token (Authorization: Bearer ...), compared in constant time.
Serves /health (JSON status) and /metrics (JSON). MJPEG frames are added by the service runner.
"""
from __future__ import annotations

import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class ConfigError(ValueError):
    pass


def bind_host(enabled: bool, host: str, token: str | None) -> str:
    if host in ("127.0.0.1", "localhost", "::1"):
        return "127.0.0.1"
    if not enabled:
        raise ConfigError("non-local bind requires enabled: true")
    if not token or len(token) < 16:
        raise ConfigError("non-local bind requires a token of at least 16 characters")
    return host


def authorised(header: str | None, token: str | None, local: bool) -> bool:
    if local:
        return True
    if not token or not header or not header.startswith("Bearer "):
        return False
    return hmac.compare_digest(header[len("Bearer "):], token)


def make_handler(state_fn, token: str | None, local: bool):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):   # keep logs in the structured logger, not on stderr
            return

        def _send(self, code: int, body: bytes, ctype: str = "application/json"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not authorised(self.headers.get("Authorization"), token, local):
                return self._send(401, b'{"error": "unauthorised"}')
            if self.path == "/health":
                return self._send(200, json.dumps(state_fn().get("health", {})).encode())
            if self.path == "/metrics":
                return self._send(200, json.dumps(state_fn().get("metrics", {})).encode())
            return self._send(404, b'{"error": "not found"}')
    return Handler


def serve(state_fn, host: str = "127.0.0.1", port: int = 8080, token: str | None = None,
          enabled: bool = False):
    real_host = bind_host(enabled, host, token)
    local = real_host == "127.0.0.1"
    handler = make_handler(state_fn, token, local)
    return ThreadingHTTPServer((real_host, port), handler)
