"""Configuration (v2): one validated schema; per platform, airframe, camera profile and altitude band.

A configuration is a plain dict, validated against SCHEMA before use. The canonical JSON of the
validated configuration gives a SHA-256 hash that is stamped into every log (production P6, P8).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict

SCHEMA: Dict[str, Dict[str, Any]] = {
    "platform": {"type": str, "choices": ("vps", "jetson")},
    "airframe": {"type": str},
    "camera_profile": {"type": str},
    "altitude_bands": {"type": list},
    "fast_path": {"type": dict, "required_keys": ("budget_p99_ms",)},
    "health": {"type": dict, "required_keys": ("degraded_coast_s", "lost_coast_s")},
    "gps_input_hz": {"type": (int, float), "min": 1, "max": 20},
    "clock": {"type": str, "choices": ("monotonic", "simulated")},
}


class ConfigError(ValueError):
    pass


def validate(cfg: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(cfg, dict):
        raise ConfigError("configuration must be a mapping")
    unknown = set(cfg) - set(SCHEMA)
    if unknown:
        raise ConfigError(f"unknown keys: {sorted(unknown)}")
    for key, rule in SCHEMA.items():
        if key not in cfg:
            raise ConfigError(f"missing key: {key}")
        v = cfg[key]
        if not isinstance(v, rule["type"]) or (isinstance(v, bool) and rule["type"] is not bool):
            raise ConfigError(f"{key}: wrong type")
        if "choices" in rule and v not in rule["choices"]:
            raise ConfigError(f"{key}: must be one of {rule['choices']}")
        if "min" in rule and v < rule["min"]:
            raise ConfigError(f"{key}: below {rule['min']}")
        if "max" in rule and v > rule["max"]:
            raise ConfigError(f"{key}: above {rule['max']}")
        for rk in rule.get("required_keys", ()):
            if rk not in v:
                raise ConfigError(f"{key}: missing {rk}")
    for band in cfg["altitude_bands"]:
        if not isinstance(band, dict) or not {"name", "min_agl_m", "max_agl_m"} <= set(band):
            raise ConfigError("each altitude band needs name, min_agl_m, max_agl_m")
        if band["min_agl_m"] >= band["max_agl_m"]:
            raise ConfigError(f"band {band.get('name')}: min must be below max")
    return cfg


def config_hash(cfg: Dict[str, Any]) -> str:
    """SHA-256 of the canonical JSON of a validated configuration."""
    canon = json.dumps(cfg, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def load_yaml(path: str) -> Dict[str, Any]:
    import yaml
    with open(path, encoding="utf-8") as f:
        return validate(yaml.safe_load(f))
