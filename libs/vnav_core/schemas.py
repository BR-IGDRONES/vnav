"""Versioned message schemas (v2). Every message carries a header: schema version, sequence, source,
capture time, publish time, and health. Compatibility: the MAJOR version must match; a higher MINOR
version may add optional fields that an older reader ignores.

Message contract tests: tests/test_v2_contracts.py.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from typing import Any, Dict

SCHEMA_VERSION = "2.0"          # major.minor for all messages in this release
HEALTH_STATES = ("OK", "DEGRADED", "LOST", "OFF")


class SchemaError(ValueError):
    pass


@dataclass
class Header:
    schema: str                 # e.g. "2.0"
    seq: int                    # per-source sequence number, +1 per message
    source: str                 # producing service, e.g. "vio", "vps"
    t_capture_ns: int           # monotonic time the measurement was taken
    t_publish_ns: int           # monotonic time it was published
    health: str = "OK"          # one of HEALTH_STATES
    reason: str = ""            # short reason when not OK


@dataclass
class VioSample:
    header: Header
    east_m: float
    north_m: float
    up_m: float
    yaw_rad: float
    cov_pos_m2: tuple            # 3x3 covariance, row-major, 9 numbers (ENU)
    features: int = 0


@dataclass
class VpsFix:
    header: Header
    east_m: float
    north_m: float
    sigma_m: float
    accepted: bool
    reason: str = ""
    inliers: int = 0
    protection_level_m: float = float("nan")


@dataclass
class FusedState:
    header: Header
    east_m: float
    north_m: float
    up_m: float
    sigma_h_m: float
    protection_level_m: float
    ladder: str                  # "L0".."L5"


_MESSAGES = {"VioSample": VioSample, "VpsFix": VpsFix, "FusedState": FusedState}


def to_dict(msg) -> Dict[str, Any]:
    d = asdict(msg)
    d["type"] = type(msg).__name__
    return d


def to_json(msg) -> str:
    return json.dumps(to_dict(msg), sort_keys=True, allow_nan=True)


def _check_header(h: Dict[str, Any]) -> Header:
    try:
        hdr = Header(**h)
    except TypeError as e:
        raise SchemaError(f"bad header: {e}") from e
    if not hdr.schema or hdr.schema.split(".")[0] != SCHEMA_VERSION.split(".")[0]:
        raise SchemaError(f"incompatible major schema version: {hdr.schema!r} (reader is {SCHEMA_VERSION})")
    if hdr.health not in HEALTH_STATES:
        raise SchemaError(f"unknown health state {hdr.health!r}")
    if hdr.t_publish_ns < hdr.t_capture_ns:
        raise SchemaError("publish time earlier than capture time")
    return hdr


def from_dict(d: Dict[str, Any]):
    t = d.get("type")
    if t not in _MESSAGES:
        raise SchemaError(f"unknown message type {t!r}")
    cls = _MESSAGES[t]
    body = {k: v for k, v in d.items() if k != "type"}
    header = _check_header(body.pop("header", {}))
    known = {f.name for f in fields(cls)} - {"header"}
    # keep only known fields (a newer minor version may add fields)
    # JSON has no tuples: lists are restored as tuples (no message field is a list)
    extra = {k: (tuple(v) if isinstance(v, list) else v) for k, v in body.items() if k in known}
    try:
        return cls(header=header, **extra)
    except TypeError as e:
        raise SchemaError(f"bad {t}: {e}") from e


def from_json(s: str):
    return from_dict(json.loads(s))
