#!/usr/bin/env python3
"""Secret scan (production P7, SE-05). Stdlib only. Scans tracked files for common credential patterns.
Exit 1 if any match. Patterns are conservative: a hit means 'look at it', not proof of a leak."""
import re
import subprocess
import sys

PATTERNS = {
    "private key block": re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA |)PRIVATE KEY-----"),
    "AWS access key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "Slack token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    "generic secret assignment": re.compile(r"(?i)\b(password|passwd|secret|api[_-]?key|token)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"),
}
SKIP = (".png", ".jpg", ".pdf", ".docx", ".mp4", ".gz", ".zip", ".so", ".bin")


def tracked_files():
    out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if not f.lower().endswith(SKIP)]


def scan(paths):
    hits = []
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="strict") as f:
                for n, line in enumerate(f, 1):
                    for name, pat in PATTERNS.items():
                        if pat.search(line):
                            hits.append((p, n, name))
        except (UnicodeDecodeError, OSError):
            continue
    return hits


if __name__ == "__main__":
    hits = scan(sys.argv[1:] or tracked_files())
    for p, n, name in hits:
        print(f"{p}:{n}: possible {name}")
    print(f"secret scan: {len(hits)} possible hit(s)")
    sys.exit(1 if hits else 0)
