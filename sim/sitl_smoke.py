#!/usr/bin/env python3
"""Headless ArduCopter SITL smoke test: start, wait for EKF, arm, take off to 10 m, land, disarm.

SITL ONLY. This script never connects to a real flight controller. It starts the ArduCopter SITL
binary (ArduPilot Copter-4.7.3) and talks to it over TCP with pymavlink. No arming check is disabled.
Writes a JSON result to <work>/smoke_result.json.

Usage:
  python3 sim/sitl_smoke.py --binary <arducopter> --defaults <copter.parm> --work <dir>
"""
import argparse
import json
import os
import subprocess
import sys
import time

HOME = "-35.363261,149.165230,584,353"   # standard ArduPilot SITL home (Canberra)


def start_sitl(binary, defaults, work, log):
    os.makedirs(work, exist_ok=True)
    cmd = [binary, "-S", "--model", "+", "--speedup", "1", "--home", HOME,
           "--defaults", defaults, "-w", "-I0"]
    f = open(log, "w")
    return subprocess.Popen(cmd, cwd=work, stdout=f, stderr=subprocess.STDOUT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", required=True)
    ap.add_argument("--defaults", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--url", default="tcp:127.0.0.1:5760")
    ap.add_argument("--target-alt", type=float, default=10.0)
    ap.add_argument("--timeout", type=float, default=600.0)
    a = ap.parse_args()

    from pymavlink import mavutil
    result = {"binary": a.binary, "defaults": a.defaults, "steps": [], "passed": False}

    def step(name, ok, detail=""):
        result["steps"].append({"step": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + (f" ({detail})" if detail else ""), flush=True)
        return ok

    sitl = start_sitl(a.binary, a.defaults, a.work, os.path.join(a.work, "sitl.log"))
    try:
        m = None
        t0 = time.time()
        while time.time() - t0 < 60:
            try:
                m = mavutil.mavlink_connection(a.url, source_system=255)
                m.wait_heartbeat(timeout=5)
                break
            except Exception:
                m = None
                time.sleep(1)
        if not step("heartbeat", m is not None):
            raise SystemExit(1)
        result["sysid"] = m.target_system

        # request EKF_STATUS_REPORT (193), GLOBAL_POSITION_INT (33) and SYS_STATUS (1) at 2 Hz (5 Hz for position)
        for mid, hz in ((193, 2), (33, 5), (1, 2)):
            m.mav.command_long_send(m.target_system, m.target_component,
                                    mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0, mid, int(1e6 / hz), 0, 0, 0, 0, 0)

        # wait for EKF to report attitude and absolute horizontal position ok (no arming checks are changed)
        ekf_ok = False
        last_flags = None
        t0 = time.time()
        while time.time() - t0 < a.timeout:
            msg = m.recv_match(type=["EKF_STATUS_REPORT"], blocking=True, timeout=2)
            if msg is not None:
                last_flags = int(msg.flags)
                if msg.flags & (1 << 0) and msg.flags & (1 << 4):   # EKF_ATTITUDE (bit 0) and EKF_POS_HORIZ_ABS (bit 4)
                    ekf_ok = True
                    break
        result["last_ekf_flags"] = last_flags
        step("ekf_position_ok", ekf_ok, f"{time.time()-t0:.0f}s, last EKF flags {last_flags}")
        if not ekf_ok:
            raise SystemExit(1)

        # GUIDED mode (4)
        m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 4)
        time.sleep(1)

        # arm
        m.mav.command_long_send(m.target_system, m.target_component,
                                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
        armed = False
        t0 = time.time()
        while time.time() - t0 < 60:
            hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=2)
            if hb and hb.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED:
                armed = True
                break
        step("arm", armed)
        if not armed:
            raise SystemExit(1)

        # takeoff
        m.mav.command_long_send(m.target_system, m.target_component,
                                mavutil.mavlink.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, 0, a.target_alt)
        reached = False
        t0 = time.time()
        max_alt = 0.0
        while time.time() - t0 < 120:
            p = m.recv_match(type="GLOBAL_POSITION_INT", blocking=True, timeout=2)
            if p:
                alt = p.relative_alt / 1000.0
                max_alt = max(max_alt, alt)
                if alt >= a.target_alt * 0.9:
                    reached = True
                    break
        step("takeoff", reached, f"max relative alt {max_alt:.1f} m")
        if not reached:
            raise SystemExit(1)

        # land (LAND mode = 9)
        m.mav.set_mode_send(m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 9)
        disarmed = False
        t0 = time.time()
        while time.time() - t0 < 240:
            hb = m.recv_match(type="HEARTBEAT", blocking=True, timeout=2)
            if hb and not (hb.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED):
                disarmed = True
                break
        step("land_and_disarm", disarmed, f"{time.time()-t0:.0f}s")
        result["passed"] = disarmed
    except SystemExit:
        pass
    finally:
        sitl.terminate()
        try:
            sitl.wait(timeout=20)
        except Exception:
            sitl.kill()
        with open(os.path.join(a.work, "smoke_result.json"), "w") as f:
            json.dump(result, f, indent=2)
        print("RESULT", "PASS" if result["passed"] else "FAIL", flush=True)
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
