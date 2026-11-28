"""MAVLink identities of the clients of one autopilot (D-027). Each client has its own sysid, component ID and signing
link ID, as on the real aircraft. The autopilot keys its signing streams by (sysid, compid, link_id), so distinct identities
never share a stream. Overridable from the environment (VNAV_ID_<NAME>="sysid,compid,link_id") for test setups.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Identity:
    name: str
    sysid: int
    compid: int
    link_id: int
    role: str


# companion computer: the vehicle system (sysid 1) with the onboard-computer component ID (MAV_COMP_ID_ONBOARD_COMPUTER 191)
FC_BRIDGE = Identity("fc_bridge", 1, 191, 1, "companion computer (Jetson on the aircraft)")
# ground station: the standard GCS system ID 255 with the mission-planner component ID (MAV_COMP_ID_MISSIONPLANNER 190)
GROUND = Identity("ground", 255, 190, 2, "ground station (director in the SITL runs)")
# signing probe (BIT): the same companion identity on another signing link ID, so its signing stream never shares timestamps
# with the flight link; it runs over a non-zero channel (channel 0 accepts bad signatures, measured 28 Nov 2026)
PROBE = Identity("fc_probe", 1, 191, 4, "signing probe on a non-zero channel (BIT only)")
# simulator only: not a vehicle component; component 200 is outside the standard list and is used only by the simulator
SIM = Identity("sim", 253, 200, 3, "simulator-side bridge (SITL only; never a real aircraft)")


def resolve(ident: Identity, env=None) -> Identity:
    """Apply VNAV_ID_<NAME>="sysid,compid,link_id" if set. Values are range-checked."""
    env = os.environ if env is None else env
    raw = env.get(f"VNAV_ID_{ident.name.upper()}")
    if not raw:
        return ident
    sysid, compid, link_id = (int(x) for x in raw.split(","))
    if not (1 <= sysid <= 255 and 0 <= compid <= 255 and 0 <= link_id <= 255):
        raise ValueError(f"identity {ident.name}: out of range: {raw}")
    return Identity(ident.name, sysid, compid, link_id, ident.role)
