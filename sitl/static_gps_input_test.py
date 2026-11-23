"""Milestone: SITL accepts MAVLink GPS_INPUT as its only position source (static, at home). SITL only."""
import sys, time, math, json
sys.path.insert(0, "/home/jetson/vnav/src")
from pymavlink import mavutil
import vnav_sitl as s, vnav_mavlink as vm
m = s.connect()
m.mav.param_set_send(m.target_system, m.target_component, b"GPS1_TYPE", 14, mavutil.mavlink.MAV_PARAM_TYPE_INT32)
def set_interval(msgid, hz):
    m.mav.command_long_send(m.target_system, m.target_component, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL, 0, msgid, int(1e6 / hz), 0, 0, 0, 0, 0)
for mid in (24, 193, 32, 33, 230):   # GPS_RAW_INT, EKF_STATUS_REPORT, LOCAL_POSITION_NED, GLOBAL_POSITION_INT, ESTIMATOR_STATUS
    set_interval(mid, 5)
time.sleep(1)
print("GPS1_TYPE now:", s.fetch_params(m, ["GPS1_TYPE"]))
mav = vm.make_mav()
import datetime as _dt
def gps_week_and_ms(now_utc=None):
    now = now_utc or _dt.datetime.now(_dt.timezone.utc)
    gps = now + _dt.timedelta(seconds=18)          # GPS-UTC offset since 2017
    epoch = _dt.datetime(1980, 1, 6, tzinfo=_dt.timezone.utc)
    secs = (gps - epoch).total_seconds()
    week = int(secs // 604800)
    return week, int((secs - week * 604800) * 1000)
t0 = time.time(); last = 0; reports = []
while time.time() - t0 < 60:
    pass_ = None
    now = time.time()
    if now - last >= 0.2:       # 5 Hz
        last = now
        wk, wms = gps_week_and_ms()
        msg = vm.build_gps_input(mav, int((now - t0) * 1e6), 12.9716, 77.5946, 920.0, 1.0, 1.5, 0, 0, 0, "GOOD", 10, gps_week=wk, gps_ms=wms)
        m.mav.send(msg)
    st = m.recv_match(type=["EKF_STATUS_REPORT", "GPS_RAW_INT", "LOCAL_POSITION_NED", "STATUSTEXT", "ESTIMATOR_STATUS"], blocking=False)
    if st is not None and st.get_type() == "EKF_STATUS_REPORT":
        reports.append(("ekf", round(time.time() - t0, 1), st.flags))
    if st is not None and st.get_type() == "GPS_RAW_INT":
        reports.append(("gps", round(time.time() - t0, 1), st.fix_type))
    if st is not None and st.get_type() == "ESTIMATOR_STATUS":
        reports.append(("est", round(time.time() - t0, 1), st.flags, round(st.pos_horiz_ratio, 2), round(st.vel_horiz_ratio, 2)))
    if st is not None and st.get_type() == "STATUSTEXT":
        reports.append(("text", round(time.time() - t0, 1), st.text))
    if st is not None and st.get_type() == "LOCAL_POSITION_NED":
        reports.append(("pos", round(time.time() - t0, 1), round(st.x, 2), round(st.y, 2)))
    time.sleep(0.01)
print("GPS_RAW_INT / EKF flags seen (last 8):", reports[-8:])
print("texts:", [r for r in reports if r[0] == "text"][-10:])
print("last positions:", [r for r in reports if r[0] == "pos"][-3:])
print("estimator (last 4):", [r for r in reports if r[0] == "est"][-4:])
print("distinct EKF flags:", sorted(set(r[2] for r in reports if r[0] == "ekf")))
print("counts:", {k: sum(1 for r in reports if r[0] == k) for k in ("ekf", "gps")})
print("GPS1_TYPE check:", s.fetch_params(m, ["GPS1_TYPE"]))
