"""SITL bring-up probe (ArduCopter 4.7.3, SITL physics, headless). GPS_INPUT from a fixed home point
is the only position source. Arming checks are NOT disabled. SITL only: nothing goes to a real FC."""
import sys, time, datetime, json
sys.path.insert(0, "/home/jetson/vnav/src")
import vnav_sitl as s
import vnav_mavlink as vm
from pymavlink import mavutil

HOME = (12.9716, 77.5946, 920.0)
GUIDED, LAND = 4, 9
m = s.connect()
mav = vm.make_mav()

def gps_week_ms(unix_s):
    gps_s = unix_s - 315964800 + 18          # GPS-UTC offset 18 s (2026)
    return int(gps_s // 604800), int((gps_s % 604800) * 1000)

def send_gps(health="GOOD", sig=0.5):
    now = time.time(); wk, ms = gps_week_ms(now)
    msg = vm.build_gps_input(mav, int(now * 1e6), HOME[0], HOME[1], HOME[2], sig, sig * 1.5,
                             0.0, 0.0, 0.0, health, 10, gps_week=wk, gps_ms=ms)
    m.mav.send(msg)

def truth():
    x = m.recv_match(type="SIM_STATE", blocking=False)
    return None if x is None else (x.lat / 1e7, x.lon / 1e7, x.alt, x.roll, x.pitch, x.yaw)

def gps_alt():
    x = m.recv_match(type="GLOBAL_POSITION_INT", blocking=False)
    return None if x is None else x.relative_alt / 1000.0

log = []; statustext = []; acks = {}
t0 = time.time(); phase = "gps_wait"; t_phase = t0; last_send = 0.0; alt_max = 0.0
while time.time() - t0 < 150:
    now = time.time()
    if now - last_send >= 0.2:
        send_gps(); last_send = now
    while True:
        x = m.recv_match(blocking=False)
        if x is None: break
        ty = x.get_type()
        if ty == "STATUSTEXT": statustext.append((round(now - t0, 1), x.text))
        elif ty == "COMMAND_ACK": acks[x.command] = x.result
        elif ty == "SIM_STATE": last_truth = x
        elif ty == "GLOBAL_POSITION_INT": alt = x.relative_alt / 1000.0; alt_max = max(alt_max, alt); log.append((round(now - t0, 1), round(alt, 2)))
    if phase == "gps_wait" and now - t_phase > 8:
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0, 1, GUIDED, 0, 0, 0, 0, 0)
        phase, t_phase = "mode", now
    elif phase == "mode" and now - t_phase > 3:
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 0, 1, 0, 0, 0, 0, 0, 0)
        phase, t_phase = "arm", now
    elif phase == "arm" and now - t_phase > 4:
        if acks.get(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM) == 0:
            m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, 0, 160.0)
            phase, t_phase = "takeoff", now
        else:
            print("ARM not accepted; ack =", acks.get(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM)); break
    elif phase == "takeoff" and now - t_phase > 60:
        m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0, 1, LAND, 0, 0, 0, 0, 0)
        phase, t_phase = "land", now
    elif phase == "land" and now - t_phase > 40:
        break
    time.sleep(0.01)

print("phase reached:", phase, "| max relative alt m:", round(alt_max, 2))
print("acks:", {k: v for k, v in acks.items()})
print("STATUSTEXT:", statustext[-25:])
print("alt samples (t, rel alt m):", log[::max(1, len(log)//12)])
