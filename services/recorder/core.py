"""Flight recorder core (v2, P8). Stdlib only.

- One directory per flight (run id). JSON-lines files, rotated by size.
- Retention: a total size cap. When the cap is exceeded, the OLDEST COMPLETED flight is deleted first;
  the current flight is never deleted (its directory is protected while active).
- Post-flight report: accuracy against GPS where GPS truth exists, health timeline, ladder transitions,
  integrity alerts, latency summary, counts.
- Replay: yields the recorded input messages in time order for a deterministic re-run (SimClock).
"""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass


@dataclass
class RetentionPolicy:
    max_total_bytes: int = 2 * 1024 ** 3     # 2 GB cap for logs on the Jetson (target; sized to the NVMe)
    max_file_bytes: int = 64 * 1024 ** 2     # rotate a file at 64 MB


def dir_size(path: str) -> int:
    total = 0
    for root, _d, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


class FlightRecorder:
    def __init__(self, root: str, run_id: str, policy: RetentionPolicy | None = None):
        self.root = root
        self.run_id = run_id
        self.policy = policy or RetentionPolicy()
        self.dir = os.path.join(root, run_id)
        os.makedirs(self.dir, exist_ok=True)
        self._idx = 0
        self._fh = None
        self._written = 0
        self.dropped_records = 0
        self._open()
        self.completed = False

    def _open(self) -> None:
        if self._fh:
            self._fh.close()
        self._fh = open(os.path.join(self.dir, f"part{self._idx:04d}.jsonl"), "a", encoding="utf-8")
        self._written = 0

    def record(self, rec: dict) -> bool:
        line = json.dumps(rec, sort_keys=True, default=str) + "\n"
        if self._written + len(line) > self.policy.max_file_bytes:
            self._idx += 1
            self._open()
        self._fh.write(line)
        self._fh.flush()
        self._written += len(line)
        return True

    def close(self, completed: bool = True) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None
        self.completed = completed
        with open(os.path.join(self.dir, "COMPLETE" if completed else "INCOMPLETE"), "w") as f:
            f.write(self.run_id)

    def enforce_retention(self) -> list[str]:
        """Delete oldest completed flights until the cap holds. Returns the deleted run ids."""
        deleted = []
        flights = []
        for name in os.listdir(self.root):
            p = os.path.join(self.root, name)
            if not os.path.isdir(p) or name == self.run_id:
                continue
            flights.append((os.path.getmtime(p), name, p))
        flights.sort()
        total = dir_size(self.root)
        for _mtime, name, p in flights:
            if total <= self.policy.max_total_bytes:
                break
            if not os.path.isfile(os.path.join(p, "COMPLETE")):
                continue            # never delete an incomplete (possibly active) flight
            total -= dir_size(p)
            shutil.rmtree(p)
            deleted.append(name)
        return deleted


def replay(run_dir: str):
    """Yield recorded records in file order (which is time order: the recorder writes as it runs)."""
    for name in sorted(os.listdir(run_dir)):
        if not name.endswith(".jsonl"):
            continue
        with open(os.path.join(run_dir, name), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    yield json.loads(line)


def post_flight_report(run_dir: str) -> dict:
    """Summarise a recorded flight. Accuracy is computed only where a GPS truth record exists."""
    recs = list(replay(run_dir))
    ladder = []
    prev = None
    alerts = 0
    err_sq = []
    fused = 0
    lat = []
    health = {}
    for r in recs:
        t = r.get("t_s")
        if r.get("type") == "Fused":
            fused += 1
            lvl = r.get("ladder")
            if lvl != prev:
                ladder.append({"t_s": t, "from": prev, "to": lvl, "reason": r.get("reason", "NONE")})
                prev = lvl
            if r.get("reason") == "WRONG_FIX_RISK":
                alerts += 1
            if "truth_e" in r and "east_m" in r:
                err_sq.append((r["east_m"] - r["truth_e"]) ** 2 + (r["north_m"] - r["truth_n"]) ** 2)
        if r.get("type") == "Latency" and isinstance(r.get("ms"), (int, float)):
            lat.append(r["ms"])
        if r.get("type") == "Heartbeat":
            svc = r.get("service")
            health[svc] = r.get("status", {}).get("health")
    lat.sort()
    rep = {
        "records": len(recs),
        "fused_samples": fused,
        "ladder_transitions": ladder,
        "integrity_alerts": alerts,
        "latency_ms": ({"n": len(lat), "median": lat[len(lat) // 2], "p99": lat[min(len(lat) - 1, int(0.99 * len(lat)))]}
                       if lat else {"n": 0}),
        "final_health": health,
        "accuracy_rmse_m": (sum(err_sq) / len(err_sq)) ** 0.5 if err_sq else None,
        "accuracy_samples": len(err_sq),
    }
    return rep
