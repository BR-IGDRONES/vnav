"""Shared runner for the 12 service processes (v2, Stage B).

A service process = one runner + one service "body". The body is a plain object with:
  - name                  : service name (matches the systemd unit vnav-<name>.service)
  - setup(bus)            : open any hardware or files (may raise; the runner reports FAILED and exits non-zero)
  - step(now_ns)          : one unit of work; returns None. It must not block for long (bounded per call).
  - status()              : (Health, reason) for the heartbeat
  - teardown()            : release resources on clean shutdown

The runner provides: the bus publisher (heartbeats and the service's own messages), subscribers, the heartbeat at a
fixed period, sd_notify READY / WATCHDOG / STATUS, SIGTERM/SIGINT -> clean stop, and crash containment (an exception in
step() marks FAILED, publishes it, and re-raises so systemd restarts the unit; the other services keep running).
"""
from __future__ import annotations

import signal
import time
from typing import Callable

from . import sdnotify
from .bus import Publisher, Subscriber
from .health import Health


class ServiceBody:
    name = "service"

    def setup(self, bus: "Runner") -> None:      # pragma: no cover - overridden
        pass

    def step(self, now_ns: int) -> None:         # pragma: no cover - overridden
        pass

    def status(self) -> tuple[Health, str]:
        return Health.OK, "NONE"

    def teardown(self) -> None:
        pass


class Runner:
    def __init__(self, body: ServiceBody, bus_dir: str, subscribe: list[str] | None = None,
                 heartbeat_s: float = 1.0, clock: Callable[[], int] = time.monotonic_ns):
        self.body = body
        self.name = body.name
        self.bus_dir = bus_dir
        self.clock = clock
        self.heartbeat_s = heartbeat_s
        self.pub = Publisher(bus_dir, self.name)
        self.sub = Subscriber(bus_dir, subscribe or []) if subscribe else None
        self._stop = False
        self._last_hb = -1e9
        self.health = Health.OK
        self.reason = "NONE"
        self.steps = 0

    # --- public helpers for the body --------------------------------------------------------------
    def publish(self, msg_type: str, body: dict, health: str | None = None, reason: str | None = None) -> int:
        """Publish a message. health/reason default to this service's current state."""
        h = health if health is not None else self.health.value
        r = reason if reason is not None else self.reason
        return self.pub.send(msg_type, body, health=h, reason=r)

    def receive(self, timeout_ms: int = 0) -> dict | None:
        return self.sub.recv(timeout_ms) if self.sub else None

    def request_stop(self, *_args) -> None:
        self._stop = True

    # --- lifecycle --------------------------------------------------------------------------------
    def heartbeat(self, now_s: float) -> dict:
        st = self.body.status()
        self.health, self.reason = st[0], st[1]
        self._last_hb = now_s
        msg = {"service": self.name, "steps": self.steps,
               "rejected": self.sub.rejected if self.sub else 0,
               "gaps": self.sub.gaps if self.sub else 0}
        self.publish("Heartbeat", msg)
        sdnotify.watchdog()
        sdnotify.status(f"{self.health.value} {self.reason}")
        return msg

    def run(self, max_steps: int | None = None) -> int:
        """Main loop. Returns 0 on a clean stop, 1 on setup failure, and re-raises a step() crash after marking FAILED."""
        signal.signal(signal.SIGTERM, self.request_stop)
        signal.signal(signal.SIGINT, self.request_stop)
        try:
            self.body.setup(self)
        except Exception as ex:  # noqa: BLE001
            self.health, self.reason = Health.FAILED, "NO_INPUT"
            self.publish("Heartbeat", {"service": self.name, "setup_error": repr(ex)})
            return 1
        sdnotify.ready()
        try:
            while not self._stop:
                self.body.step(self.clock())
                self.steps += 1
                now_s = time.monotonic()
                if now_s - self._last_hb >= self.heartbeat_s:
                    self.heartbeat(now_s)
                if max_steps is not None and self.steps >= max_steps:
                    break
        except Exception:
            self.health, self.reason = Health.FAILED, "NONE"
            self.publish("Heartbeat", {"service": self.name, "crashed": True})
            raise
        finally:
            try:
                self.body.teardown()
            finally:
                self.publish("Heartbeat", {"service": self.name, "stopped": True})
                sdnotify.stopping()
                self.pub.close()
                if self.sub:
                    self.sub.close()
        return 0


def main_for(body_factory: Callable[[], ServiceBody], bus_dir: str, subscribe: list[str] | None = None) -> int:
    """Entry point used by services/<name>/__main__.py."""
    body = body_factory()
    return Runner(body, bus_dir, subscribe=subscribe).run()
