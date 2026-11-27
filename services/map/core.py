"""Map package verification (v2, P7, SE-04, IR-04). Pure logic and stdlib only.

A package is a directory with metadata.json (name, version, bounds, resolution, licence notices, the
SHA-256 of every file, and an HMAC-SHA256 signature over the canonical metadata). The loader refuses
any package whose checksum or signature fails, and any package whose coverage does not include the
planned route with the required margin (pre-flight no-go, SR-10).
The signing key is loaded from a file outside git (same rule as the MAVLink key).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import dataclass

FORMAT_VERSION = "2.0"


class PackageError(ValueError):
    pass


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical(meta: dict) -> bytes:
    body = {k: v for k, v in meta.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign(meta: dict, key: bytes) -> str:
    return hmac.new(key, canonical(meta), hashlib.sha256).hexdigest()


def write_metadata(path: str, meta: dict, key: bytes) -> None:
    meta = dict(meta)
    meta["signature"] = sign(meta, key)
    with open(os.path.join(path, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, sort_keys=True)


def file_checksums(path: str) -> dict:
    out = {}
    for root, _dirs, files in os.walk(path):
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, path)
            if rel == "metadata.json":
                continue
            out[rel] = _sha256(full)
    return out


@dataclass
class Bounds:
    e_min: float
    e_max: float
    n_min: float
    n_max: float

    def contains(self, e: float, n: float, margin: float = 0.0) -> bool:
        return (self.e_min + margin <= e <= self.e_max - margin
                and self.n_min + margin <= n <= self.n_max - margin)


def verify_package(path: str, key: bytes, route_en: list[tuple[float, float]] | None = None,
                   margin_m: float = 500.0) -> dict:
    """Return the verified metadata, or raise PackageError with a reason. Checks in this order:
    metadata present and parseable, format version, signature, every file checksum, coverage."""
    mp = os.path.join(path, "metadata.json")
    if not os.path.isfile(mp):
        raise PackageError("NO_METADATA")
    try:
        with open(mp, encoding="utf-8") as f:
            meta = json.load(f)
    except (ValueError, OSError) as e:
        raise PackageError("BAD_METADATA") from e
    if str(meta.get("format", "")).split(".")[0] != FORMAT_VERSION.split(".")[0]:
        raise PackageError("SCHEMA")
    sig = meta.get("signature", "")
    if not hmac.compare_digest(sig, sign(meta, key)):
        raise PackageError("CHECKSUM")
    declared = meta.get("files", {})
    actual = file_checksums(path)
    if set(declared) != set(actual):
        raise PackageError("CHECKSUM")
    for rel, digest in declared.items():
        if not hmac.compare_digest(digest, actual[rel]):
            raise PackageError("CHECKSUM")
    b = meta["bounds"]
    bounds = Bounds(b["e_min"], b["e_max"], b["n_min"], b["n_max"])
    if route_en is not None:
        for e, n in route_en:
            if not bounds.contains(e, n, margin_m):
                raise PackageError("COVERAGE")
    return meta
