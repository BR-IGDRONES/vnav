"""web_view as a service process. Serves the latest heartbeats as JSON on a local port. Binding follows the core
bind_host policy: 127.0.0.1 by default; any other address needs the enabled flag and a token. The HTTP server runs in a
thread started at setup and is shut down at teardown."""
from __future__ import annotations

import threading

from services.common.health import Health
from services.common.service import Service, ALL_SERVICES, SIM
from services.web_view.core import serve


class WebViewBody(Service):
    name = "web_view"
    subscribes = ALL_SERVICES + [SIM]

    def __init__(self, port: int = 8080, host: str = "127.0.0.1", token: str | None = None, enabled: bool = False):
        super().__init__()
        self.port, self.host, self.token, self.enabled = port, host, token, enabled
        self.state: dict = {}
        self.server = None
        self.thread = None

    def _state(self):
        return dict(self.state)

    def setup(self):
        pass
        self.server = serve(self._state, host=self.host, port=self.port, token=self.token, enabled=self.enabled)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def step(self, now_ns: int) -> None:
        for _ in range(256 if self._transport is not None else 0):
            m = self.receive(0)
            if m is None:
                break
            if m.get("type") == "BitState":
                self.state["bit"] = {"go": m.get("go"), "failed": m.get("failed", [])}
            if m.get("type") == "Heartbeat" and m.get("service"):
                self.state[m["service"]] = {"health": m.get("health"), "reason": m.get("reason")}

    def teardown(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()

    def assess(self):
        return Health.OK, "NONE"
