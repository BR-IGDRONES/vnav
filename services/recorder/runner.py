"""recorder as a service process (P8). Records every message it receives on the bus to a JSON-lines flight
directory, with the size-capped retention of the core. The flight is marked COMPLETE on a clean stop and INCOMPLETE on a
crash. A failed write is reported as DEGRADED (never silently dropped)."""
from __future__ import annotations

from services.common.health import Health
from services.common.service import Service, ALL_SERVICES, SIM
from services.recorder.core import FlightRecorder


class RecorderBody(Service):
    name = "recorder"
    subscribes = ALL_SERVICES + [SIM]

    def __init__(self, root: str, run_id: str):
        super().__init__()
        self.root = root
        self.run_id = run_id
        self.rec: FlightRecorder | None = None
        self.written = 0
        self.errors = 0

    def setup(self):
        pass
        self.rec = FlightRecorder(self.root, self.run_id)

    def step(self, now_ns: int) -> None:
        for _ in range(256 if self._transport is not None else 0):
            m = self.receive(0)
            if m is None:
                break
            try:
                self.rec.record(dict(m))
                self.written += 1
            except OSError:
                self.errors += 1

    def teardown(self):
        if self.rec is not None:
            self.rec.close(completed=self.errors == 0)

    def assess(self):
        if self.rec is None:
            return Health.FAILED, "NO_INPUT"
        if self.errors:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"
