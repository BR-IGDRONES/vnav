"""Structured JSON logs (v2, production P8). One JSON object per line. Every line carries the run ID,
software version, schema version, map version and configuration hash (OR-05)."""
from __future__ import annotations

import json
import os
import sys
import time
import uuid
from typing import Any, Dict, Optional, TextIO

from . import __version__ as SOFTWARE_VERSION
from .schemas import SCHEMA_VERSION


class JsonLogger:
    def __init__(self, service: str, config_hash: str, map_version: str = "none",
                 run_id: Optional[str] = None, stream: Optional[TextIO] = None, clock=None):
        self.service = service
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.config_hash = config_hash
        self.map_version = map_version
        self.stream = stream or sys.stdout
        self.clock = clock          # optional Clock; default wall-clock stamp is logged only, never used for order

    def log(self, level: str, event: str, **fields: Any) -> None:
        rec: Dict[str, Any] = {
            "run_id": self.run_id,
            "service": self.service,
            "software": SOFTWARE_VERSION,
            "schema": SCHEMA_VERSION,
            "map": self.map_version,
            "config_hash": self.config_hash,
            "level": level,
            "event": event,
            "wall_time": time.time(),
        }
        if self.clock is not None:
            rec["t_mono_ns"] = self.clock.now_ns()
        rec.update(fields)
        self.stream.write(json.dumps(rec, sort_keys=True, default=str) + "\n")
        self.stream.flush()

    def info(self, event: str, **f): self.log("INFO", event, **f)
    def warn(self, event: str, **f): self.log("WARN", event, **f)
    def error(self, event: str, **f): self.log("ERROR", event, **f)
