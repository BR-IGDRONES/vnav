"""The single service base (v2). Every service process is one subclass of Service.

A subclass provides hooks:
  setup()            open resources (may raise; run() then reports FAILED and returns 1)
  step(now_ns)       one bounded unit of work; called in a loop
  assess()           (Health, reason) for the heartbeat; default OK
  teardown()         release resources on clean shutdown

The base provides: a transport (ZeroMQ bus, see BusTransport, or a fake in tests) with publish()/receive(); heartbeats
(published on the bus and reported to sd_notify); metrics; SIGTERM/SIGINT -> clean stop (COMPLETE via teardown and a
stopped heartbeat); crash containment (an exception in step() sets FAILED, publishes a crashed heartbeat and re-raises,
so systemd restarts only this process).
"""
from __future__ import annotations

import signal
import time
from typing import Optional

from . import sdnotify
from .health import Health, Status
from .metrics import Metrics


class Service:
    name = "service"
    subscribes: list = []          # publisher names this service receives from (ZeroMQ bus)
    idle_sleep_s = 0.001           # yield the CPU between steps (sources are paced by their own clocks)

    def __init__(self, clock=None, heartbeat_s: float = 1.0):
        self.clock = clock
        self.heartbeat_s = heartbeat_s
        self.metrics = Metrics()
        self.status = Status(self.name, Health.OK, "NONE")
        self._stop = False
        self._last_hb = -1e9
        self._transport = None

    # ---- transport ---------------------------------------------------------------------------------
    def attach(self, transport) -> None:
        """transport: object with publish(msg_type, body, health=, reason=) and receive(timeout_ms)."""
        self._transport = transport

    def publish(self, msg_type: str, body: dict, health: Optional[str] = None, reason: Optional[str] = None) -> int:
        if self._transport is None:
            return 0
        h = health if health is not None else self.status.health.value
        r = reason if reason is not None else self.status.reason
        return self._transport.publish(msg_type, body, health=h, reason=r)

    def receive(self, timeout_ms: int = 0):
        return self._transport.receive(timeout_ms) if self._transport is not None else None

    # ---- hooks -------------------------------------------------------------------------------------
    def setup(self) -> None:
        pass

    def step(self, now_ns: int) -> None:             # pragma: no cover - overridden
        pass

    def assess(self) -> tuple:
        return Health.OK, "NONE"

    def teardown(self) -> None:
        pass

    # ---- lifecycle ---------------------------------------------------------------------------------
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
        health, reason = self.assess()
        self.set_status(health, reason)
        body = {"service": self.name, "status": self.status.as_dict(), "metrics": self.metrics.snapshot()}
        self.publish("Heartbeat", body)
        sdnotify.watchdog()
        sdnotify.status(f"{self.status.health.value} {self.status.reason}")
        return body

    def run(self, max_steps: Optional[int] = None, should_stop=None) -> int:
        """Returns 0 on a clean stop, 1 when setup() fails. A step() exception is re-raised after FAILED is set."""
        self.install_signals()
        try:
            self.setup()
        except Exception as ex:  # noqa: BLE001
            import sys
            self.set_status(Health.FAILED, "NO_INPUT")
            print(f"{self.name}: setup failed: {ex!r}", file=sys.stderr, flush=True)   # the reason goes to the journal
            self.publish("Heartbeat", {"service": self.name, "setup_error": repr(ex)})
            return 1
        sdnotify.ready()
        steps = 0
        try:
            while not self._stop and not (should_stop and should_stop()):
                self.step(self.now_ns())
                steps += 1
                if self.idle_sleep_s:
                    time.sleep(self.idle_sleep_s)
                now_s = time.monotonic()
                if self.heartbeat_due(now_s):
                    self.heartbeat(now_s)
                if max_steps is not None and steps >= max_steps:
                    break
        except Exception:
            self.set_status(Health.FAILED, "NONE")
            self.metrics.inc("crashes")
            self.publish("Heartbeat", {"service": self.name, "crashed": True})
            raise
        finally:
            try:
                self.teardown()
            finally:
                self.publish("Heartbeat", {"service": self.name, "stopped": True})
                sdnotify.stopping()
        return 0


class BusTransport:
    """ZeroMQ transport for one service: a publisher under its own name and subscribers to named publishers."""

    def __init__(self, bus_dir: str, name: str, subscribe=None):
        from .bus import Publisher, Subscriber
        self.pub = Publisher(bus_dir, name)
        self.sub = Subscriber(bus_dir, list(subscribe)) if subscribe else None

    def publish(self, msg_type: str, body: dict, health: str = "OK", reason: str = "NONE") -> int:
        return self.pub.send(msg_type, body, health=health, reason=reason)

    def receive(self, timeout_ms: int = 0):
        return self.sub.recv(timeout_ms) if self.sub is not None else None

    def close(self) -> None:
        if self.sub is not None:
            self.sub.close()
        self.pub.close()


ALL_SERVICES = ["capture", "imu", "vio", "vps", "map", "flight_memory", "recorder", "supervisor", "gcs_status",
                "web_view", "fusion", "fc_bridge", "camera", "imu_driver", "vio_model"]
SIM = "sim"        # the harness on the VPS (simulated camera, IMU and SITL link); on the Jetson it is the drivers


def run_process(body: Service, bus_dir: str | None = None) -> int:
    """Process entry: open the bus transport, attach it, run, close it."""
    import os
    bus_dir = bus_dir or os.environ.get("VNAV_BUS_DIR", "/run/vnav/bus")
    transport = BusTransport(bus_dir, body.name, body.subscribes)
    body.attach(transport)
    try:
        return body.run()
    finally:
        transport.close()
