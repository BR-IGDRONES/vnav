#!/usr/bin/env python3
"""Fetch the ALIKED and LightGlue weight files used to build the ONNX matchers, verify sha256, keep them out of git.

Default model dir: /srv/victim/models/vnav-matchers (outside the repository). Licences: see docs/licences.md
(ALIKED code BSD-3, weights PARTIAL: no weight licence stated; LightGlue Apache-2.0, weights per README).
Usage: fetch_models.py [--model-dir DIR]   (exit 0 when every pinned file is present with the pinned sha256)
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import urllib.request

PINNED = {
    "aliked-n16.pth": (
        "https://github.com/Shiaoming/ALIKED/raw/main/models/aliked-n16.pth",
        "5be8704840ed662d9d8c561bf7279c222092674e7eb05fd0feab94899e9d82f2", 2738091),
    "aliked_lightglue_v0-1_arxiv.pth": (
        "https://github.com/cvg/LightGlue/releases/download/v0.1_arxiv/aliked_lightglue.pth",
        "d975e965b105311a6143194852297dff4f02aea5cc2e10cecfed966ca0e22503", 47632827),
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="/srv/victim/models/vnav-matchers")
    a = ap.parse_args()
    os.makedirs(a.model_dir, exist_ok=True)
    ok = True
    for name, (url, digest, size) in PINNED.items():
        dst = os.path.join(a.model_dir, name)
        if not (os.path.isfile(dst) and sha256(dst) == digest):
            tmp = dst + ".part"
            urllib.request.urlretrieve(url, tmp)
            if sha256(tmp) != digest:
                os.remove(tmp)
                print(f"FAIL {name}: sha256 mismatch after download")
                ok = False
                continue
            os.replace(tmp, dst)
        print(f"OK   {name} ({os.path.getsize(dst)} bytes, sha256 pinned)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
