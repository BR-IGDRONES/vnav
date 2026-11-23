"""SITL link helpers (pymavlink, venv). SITL only: nothing here connects to a real flight controller."""
import time
from pymavlink import mavutil


def connect(url="tcp:127.0.0.1:5760", timeout=60):
    m = mavutil.mavlink_connection(url, source_system=255, source_component=190)
    hb = m.wait_heartbeat(timeout=timeout)
    if hb is None:
        raise TimeoutError("no heartbeat from SITL")
    return m


def fetch_params(m, names, timeout=5.0):
    """Read parameters from the RUNNING vehicle (PARAM_REQUEST_READ). Returns {name: value}."""
    out = {}
    for n in names:
        m.mav.param_request_read_send(m.target_system, m.target_component, n.encode(), -1)
        t0 = time.time()
        while time.time() - t0 < timeout:
            msg = m.recv_match(type="PARAM_VALUE", blocking=True, timeout=1)
            if msg is not None and msg.param_id.strip("\x00") == n:
                out[n] = msg.param_value
                break
        else:
            out[n] = None
    return out


def firmware_version(m, timeout=10):
    """AUTOPILOT_VERSION from the running vehicle (flight_sw_version encodes major.minor.patch)."""
    m.mav.autopilot_version_request_send(m.target_system, m.target_component)
    msg = m.recv_match(type="AUTOPILOT_VERSION", blocking=True, timeout=timeout)
    if msg is None:
        return None
    v = msg.flight_sw_version
    return {"major": (v >> 24) & 0xFF, "minor": (v >> 16) & 0xFF, "patch": (v >> 8) & 0xFF,
            "fw_type": (v) & 0xFF, "git_hash": bytes(msg.flight_custom_version).hex()}
