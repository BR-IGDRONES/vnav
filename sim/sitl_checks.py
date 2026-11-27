#!/usr/bin/env python3
"""SITL checks on the built ArduCopter 4.7.3 binary (SITL ONLY, never a flight controller).

1. Parameter names: the names the v2 design relies on exist in the running binary
   (GPS1_DELAY_MS, FS_DR_ENABLE, FS_DR_TIMEOUT, EK3_SRC1_POSXY, FS_EKF_ACTION, FS_EKF_THRESH,
   EK3_GPS_CHECK, and the GCS options parameter name, read from the list).
   The legacy GPS_DELAY_MS must NOT exist.
2. MAVLink 2 signing (system design 4.1), on a second link (serial 1, TCP 5762):
   a. SETUP_SIGNING sent on link 0 while disarmed is accepted (no 'ERROR' STATUSTEXT),
   b. an unsigned COMMAND_LONG on link 1 gets NO COMMAND_ACK (rejected),
   c. a signed COMMAND_LONG with the same key on link 1 gets a COMMAND_ACK (accepted).
   The random 32-byte key is generated at run time and never written to the repository.

Usage:
  python3 sim/sitl_checks.py --binary <arducopter> --defaults <copter.parm> --work <dir> --out <json>
"""
import argparse
import json
import os
import secrets
import subprocess
import sys
import time

HOME = "-35.363261,149.165230,584,353"


def start(binary, defaults, work):
    os.makedirs(work, exist_ok=True)
    cmd = [binary, "-S", "--model", "+", "--speedup", "1", "--home", HOME, "--defaults", defaults, "-w", "-I0"]
    return subprocess.Popen(cmd, cwd=work, stdout=open(os.path.join(work, "sitl.log"), "w"), stderr=subprocess.STDOUT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", required=True)
    ap.add_argument("--defaults", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from pymavlink import mavutil

    res = {"label": "SITL, ArduCopter 4.7.3 binary, VPS. Not a flight result. Not sent to any flight controller.",
           "params": {}, "signing": {}, "passed": False}
    sitl = start(a.binary, a.defaults, a.work)
    try:
        m0 = None
        for _ in range(90):
            try:
                m0 = mavutil.mavlink_connection("tcp:127.0.0.1:5760", source_system=255)
                m0.wait_heartbeat(timeout=3)
                break
            except Exception:
                time.sleep(1)
        assert m0 is not None, "no heartbeat on link 0"

        # 1. parameter names: request the full list (may take a while)
        m0.mav.param_request_list_send(m0.target_system, m0.target_component)
        names = set()
        last = time.time()
        while time.time() - last < 25:
            msg = m0.recv_match(type="PARAM_VALUE", blocking=True, timeout=3)
            if msg:
                names.add(msg.param_id.rstrip("\x00"))
                last = time.time()
        want = ["GPS1_DELAY_MS", "FS_DR_ENABLE", "FS_DR_TIMEOUT", "EK3_SRC1_POSXY", "FS_EKF_ACTION",
                "FS_EKF_THRESH", "EK3_GPS_CHECK", "EK3_SRC_OPTIONS", "GPS1_TYPE"]
        for w in want:
            res["params"][w] = w in names
        res["params"]["GPS_DELAY_MS (must be absent)"] = "GPS_DELAY_MS" in names
        res["param_count"] = len(names)
        res["gcs_options_names"] = sorted(n for n in names if n.startswith("SR") and n.endswith("_OPTIONS"))
        print("params:", res["params"], "count", len(names), "gcs options:", res["gcs_options_names"], flush=True)

        # 2. signing
        key = secrets.token_bytes(32)
        ts = int((time.time() - 1420070400) * 100000)  # MAVLink 2 timestamp: 10 us units since 2015-01-01
        m0.mav.setup_signing_send(m0.target_system, m0.target_component, list(key), ts)
        time.sleep(2)
        err = False
        t0 = time.time()
        while time.time() - t0 < 3:
            st = m0.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
            if st and "ERROR" in st.text.upper() and "SIGNING" in st.text.upper():
                err = True
        res["signing"]["setup_accepted"] = not err

        # link 1 (serial 1, TCP 5762), unsigned then signed
        def link1(sign):
            c = mavutil.mavlink_connection("tcp:127.0.0.1:5762", source_system=254)
            if sign:
                c.setup_signing(bytearray(key), initial_timestamp=ts + 1000)
            c.wait_heartbeat(timeout=10)
            return c

        c1u = link1(False)
        # MAV_CMD_REQUEST_AUTOPILOT_CAPABILITIES (520): harmless, always answered with COMMAND_ACK
        c1u.mav.command_long_send(c1u.target_system, c1u.target_component, 520, 0, 1, 0, 0, 0, 0, 0, 0)
        ack_unsigned = c1u.recv_match(type="COMMAND_ACK", blocking=True, timeout=5) is not None
        c1u.close()
        time.sleep(1)
        c1s = link1(True)
        c1s.mav.command_long_send(c1s.target_system, c1s.target_component, 520, 0, 1, 0, 0, 0, 0, 0, 0)
        ack_signed = c1s.recv_match(type="COMMAND_ACK", blocking=True, timeout=5) is not None
        c1s.close()
        res["signing"]["unsigned_command_acked"] = ack_unsigned
        res["signing"]["signed_command_acked"] = ack_signed
        res["passed"] = bool(
            all(res["params"][w] for w in want)
            and not res["params"]["GPS_DELAY_MS (must be absent)"]
            and res["signing"]["setup_accepted"]
            and (not ack_unsigned)
            and ack_signed
        )
    except AssertionError as e:
        res["error"] = str(e)
    finally:
        sitl.terminate()
        try:
            sitl.wait(timeout=20)
        except Exception:
            sitl.kill()
        with open(a.out, "w") as f:
            json.dump(res, f, indent=2)
        print("RESULT", "PASS" if res["passed"] else "FAIL", json.dumps(res["signing"]), flush=True)
    sys.exit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
