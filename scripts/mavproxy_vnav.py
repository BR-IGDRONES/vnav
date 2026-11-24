"""Launcher for MAVProxy in this project (copter lab). Runs MAVProxy unchanged, except for one fix.

Cause (found 24 Nov 2026): pymavlink's mavutil.mavfile_state sets a default vehicle type of MAV_TYPE_FIXED_WING
(mavutil.py, line ~151). MAVProxy's active system id is 0 until its main loop processes a heartbeat, and a
--cmd runs before that. The name lookup in `mode NAME` then uses the Plane table, where GUIDED = 15, which is
AUTOTUNE on a copter. Result: "Mode change to Autotune failed". Numeric modes were never affected.

Fix here: the default type becomes MAV_TYPE_QUADROTOR (copter). Only this process is affected; no venv files
are changed. Use it as:  python3 -I scripts/mavproxy_vnav.py --master tcp:127.0.0.1:5760 --non-interactive --cmd="mode GUIDED"
"""
import runpy
import sys
from pymavlink import mavutil

_orig_init = mavutil.mavfile_state.__init__


def _copter_default_init(self):
    _orig_init(self)
    self.mav_type = mavutil.mavlink.MAV_TYPE_QUADROTOR


mavutil.mavfile_state.__init__ = _copter_default_init
sys.argv[0] = "mavproxy.py"
runpy.run_module("MAVProxy.mavproxy", run_name="__main__")
