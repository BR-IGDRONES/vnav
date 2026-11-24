"""Telemetry recorder for a SITL or Gazebo run (no camera, no truth): writes ticks.jsonl, events.json, summary.json
in the same folder layout as closed-loop runs, so the run can be reported. Read-only: it sends no commands.
Usage: python3 -I scripts/record_telemetry.py <out_folder> <seconds> [label ...]
"""
import json, os, sys, time
sys.path.insert(0, "/home/jetson/vnav/src")
import vnav_sitl as s

out, secs = sys.argv[1], float(sys.argv[2])
labels = sys.argv[3:] or ["SITL"]
os.makedirs(out, exist_ok=True)
CONN = os.environ.get("VNAV_CONN")          # e.g. udpin:127.0.0.1:14560 when MAVProxy forwards telemetry
if CONN:
    from pymavlink import mavutil
    m = mavutil.mavlink_connection(CONN)
    m.wait_heartbeat(timeout=60)
else:
    m = s.connect()
ticks = open(os.path.join(out, "ticks.jsonl"), "w")
events = []
t0 = time.time(); mode = None; armed = None; alt = None
while time.time() - t0 < secs:
    x = m.recv_match(blocking=True, timeout=0.2)
    if x is not None:
        ty = x.get_type()
        if ty == "HEARTBEAT":
            if x.custom_mode != mode:
                events.append({"t": round(time.time() - t0, 2), "type": "mode", "mode": int(x.custom_mode)})
            mode = x.custom_mode; armed = bool(x.base_mode & 128)
        elif ty == "STATUSTEXT":
            events.append({"t": round(time.time() - t0, 2), "type": "statustext", "text": x.text})
        elif ty == "COMMAND_ACK":
            events.append({"t": round(time.time() - t0, 2), "type": "ack", "command": int(x.command), "result": int(x.result)})
        elif ty == "GLOBAL_POSITION_INT":
            alt = x.relative_alt / 1000.0
    # one row per 0.1 s
    rec = {"t": round(time.time() - t0, 2), "phase": "telemetry", "agl_meas": alt, "mode": mode, "armed": armed}
    ticks.write(json.dumps(rec) + "\n")
    time.sleep(0.1)
ticks.close()
json.dump(events, open(os.path.join(out, "events.json"), "w"), indent=1)
json.dump({"labels": labels, "stop_reason": "recorder time limit", "ticks": None, "route_ticks": 0,
           "note": "telemetry only: no camera, no truth, no filter"}, open(os.path.join(out, "summary.json"), "w"), indent=1)
print("recorded", out)
