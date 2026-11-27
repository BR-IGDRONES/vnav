"""Service base (v2). Every service: a pure core (testable, no sockets), a runner that owns the loop, a
heartbeat published on the bus, a health status with a reason code, sd_notify READY and WATCHDOG pings,
clean shutdown on SIGTERM, and metrics. A crash in one service never stops the others (systemd restarts it)."""
from __future__ import annotations

import signal
import time
from typing import Callable, Optional

from . import sdnotify
from .health import Health, Status
from .metrics import Metrics


class Service:
    name = "service"

    def __init__(self, clock=None, heartbeat_s: float = 1.0):
        self.clock = clock
        self.heartbeat_s = heartbeat_s
        self.metrics = Metrics()
        self.status = Status(self.name, Health.OK, "NONE")
        self._stop = False
        self._last_hb = -1e9
        self._publish: Optional[Callable[[dict], None]] = None

    # ---- lifecycle -------------------------------------------------------
    def now_ns(self) -> int:
        return self.clock.now_ns() if self.clock is not None else time.monotonic_ns()

    def set_status(self, health: Health, reason: str = "NONE") -> None:
        new = Status(self.name, health, reason)
        if new != self.status:
            self.metrics.inc("status_changes")
        self.status = new

    def request_stop(self, *_args) -> None:
        self._stop = True

    def install_signals(self) -> None:
        signal.signal(signal.SIGTERM, self.request_stop)
        signal.signal(signal.SIGINT, self.request_stop)

    def heartbeat_due(self, now_s: float) -> bool:
        return now_s - self._last_hb >= self.heartbeat_s

    def heartbeat(self, now_s: float) -> dict:
        self._last_hb = now_s
        hb = {"type": "Heartbeat", "service": self.name, "status": self.status.as_dict(),
              "metrics": self.metrics.snapshot()}
        if self._publish is not None:
            self._publish(hb)
        sdnotify.watchdog()
        sdnotify.status(f"{self.status.health.value} {self.status.reason}")
        return hb

    def run(self, step: Callable[[], None], should_stop: Optional[Callable[[], bool]] = None) -> None:
        """Main loop: call step() until stopped. Exceptions in step() set FAILED and are re-raised so
        systemd restarts the process (Restart=on-failure)."""
        self.install_signals()
        sdnotify.ready()
        try:
            while not self._stop and not (should_stop and should_stop()):
                step()
                now_s = time.monotonic()
                if self.heartbeat_due(now_s):
                    self.heartbeat(now_s)
        except Exception:
            self.set_status(Health.FAILED, "NONE")
            self.metrics.inc("crashes")
            raise
        finally:
            sdnotify.stopping()
