"""Duration profiles and evidence summarization for OV9281 V4L2 camera soaks."""
from __future__ import annotations

PROFILES_SECONDS = {"QUICK": 120, "DEVELOPMENT": 300, "QUALIFICATION": 1800}
FPS_MIN = 79.9 * 0.8
FRAME_INTERVAL_MAX_MS = 25.0


def summarize(profile: str, target_s: float, rows: list[dict], start_mono_ns: int,
              end_mono_ns: int, error: str | None = None, clean_shutdown: bool = True) -> dict:
    if profile not in PROFILES_SECONDS:
        raise ValueError(f"unknown profile {profile!r}")
    duration = max(0.0, (end_mono_ns - start_mono_ns) / 1e9)
    recv = [int(r["recv_ns"]) for r in rows]
    pts = [int(r["pts_ns"]) for r in rows]
    seq = [int(r["seq"]) for r in rows if r.get("seq") is not None]
    recv_span = (recv[-1] - recv[0]) / 1e9 if len(recv) > 1 else 0.0
    intervals = [(b-a)/1e6 for a, b in zip(pts, pts[1:])]
    seq_gaps = [((b-a) & 0xffffffff)-1 for a,b in zip(seq,seq[1:]) if ((b-a)&0xffffffff)>1]
    interval_over = sum(x > FRAME_INTERVAL_MAX_MS for x in intervals)
    fps = (len(rows)-1)/recv_span if recv_span > 0 else 0.0
    complete = duration >= target_s * 0.99
    pass_test = bool(complete and fps >= FPS_MIN and not seq_gaps and not interval_over and clean_shutdown and not error)
    return {
        "profile": profile, "target_duration_s": target_s, "actual_duration_s": duration,
        "complete": complete, "frames": len(rows), "measured_fps": fps,
        "pts_interval_ms_median": sorted(intervals)[len(intervals)//2] if intervals else None,
        "pts_interval_ms_max": max(intervals) if intervals else None,
        "pts_nonpositive_intervals": sum(x <= 0 for x in intervals),
        "pts_intervals_over_25ms": interval_over, "sequence_gap_events": len(seq_gaps),
        "sequence_frames_missing": sum(seq_gaps), "capture_error": error,
        "clean_shutdown": clean_shutdown, "acceptance_pass": pass_test,
        "qualification_pass": bool(profile == "QUALIFICATION" and pass_test),
        "acceptance_note": "Qualification PASS applies only to the QUALIFICATION profile; shorter profiles are development checks.",
    }
