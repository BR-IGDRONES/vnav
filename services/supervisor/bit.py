"""Pre-flight built-in test (production item P2). Pure logic: the caller gathers the measurements (from the services on the
bus, from the SITL link, from the map package) and passes them in a context dict. Each check of the P2 list returns
ok or a named no-go reason (services/common/health.REASONS). A measurement that is not provided is a failure with reason
NO_INPUT: a missing input never passes. Any failed check is a no-go. Thresholds are TARGETS, labelled as such.
"""
from __future__ import annotations

from services.supervisor.core import PreflightReport
from services.map.core import PackageError, verify_package

CAMERA_MAX_AGE_S = 0.5        # target
CAMERA_MIN_RATE = 0.8         # fraction of nominal fps (target)
CAMERA_MIN_USABLE = 0.95      # fraction of frames usable (target)
IMU_MIN_RATE = 0.8            # fraction of nominal (target)
CAL_MAX_BORESIGHT_UNC_DEG = 0.5   # calibration residual the pipeline can accept (target)
DISK_MIN_GB = 8.0             # matches deploy/install.sh (P5)
TEMP_MAX_C = 80.0             # target
FC_TIME_TOL_MS = 50.0        # target
LINK_MAX_AGE_S = 2.0         # target
ROUTE_MATCHABLE_MIN = 0.9    # target
POWER_MODE_OK = "MAXN"       # target: the Jetson power mode used for the flight


def _get(ctx, *keys):
    cur = ctx
    for k in keys:
        if not isinstance(cur, dict) or k not in cur or cur[k] is None:
            return None
        cur = cur[k]
    return cur


def _check(rep: PreflightReport, name: str, value, ok_fn, reason_bad: str, detail: str = ""):
    """value None -> NO_INPUT. ok_fn(value) -> bool. reason_bad is the named no-go reason."""
    if value is None:
        rep.add(name, False, "NO_INPUT", "measurement not provided")
        return
    ok = bool(ok_fn(value))
    rep.add(name, ok, "NONE" if ok else reason_bad, detail or str(value))


def run_bit(ctx: dict, route_en=None, map_dir: str | None = None, map_key: bytes | None = None,
            required_params: dict | None = None, map_margin_m: float = 500.0) -> PreflightReport:
    rep = PreflightReport()

    cam = _get(ctx, "camera")
    _check(rep, "camera_stream", None if cam is None else cam.get("age_s"),
           lambda a: a <= CAMERA_MAX_AGE_S, "STALE_INPUT", "newest frame age (s)")
    _check(rep, "camera_timing", _get(ctx, "camera", "gap_max"),
           lambda g: g <= 2, "SEQ_GAP", "largest frame gap")
    _check(rep, "camera_rate", _get(ctx, "camera", "rate_ratio"),
           lambda r: r >= CAMERA_MIN_RATE, "RATE_LOW", "fraction of nominal fps")
    frozen = _get(ctx, "camera", "frozen")
    if frozen is None:
        rep.add("camera_frozen", False, "NO_INPUT", "measurement not provided")
    else:
        rep.add("camera_frozen", not frozen, "NONE" if not frozen else "CAMERA_FROZEN",
                "frozen frames in the window" if frozen else "no frozen frames in the window")
    _check(rep, "camera_usable", _get(ctx, "camera", "usable_ratio"),
           lambda r: r >= CAMERA_MIN_USABLE, "BLUR", "fraction of usable frames")

    _check(rep, "imu_rate", _get(ctx, "imu", "rate_ratio"),
           lambda r: r >= IMU_MIN_RATE, "RATE_LOW", "fraction of nominal rate")
    _check(rep, "imu_timestamps", _get(ctx, "imu", "clock_ok"),
           lambda ok: ok is True, "CLOCK_JUMP", "timestamps monotonic")

    _check(rep, "calibration_valid", _get(ctx, "calibration", "boresight_unc_deg"),
           lambda u: u <= CAL_MAX_BORESIGHT_UNC_DEG, "BIT_FAIL", "boresight calibration uncertainty (deg)")

    # map package: presence, signature and checksums, coverage of the planned route with margin
    if map_dir is None or map_key is None:
        rep.add("map_present", False, "NO_INPUT", "no map package configured")
        rep.add("map_signed", False, "NO_INPUT", "no map package configured")
        rep.add("map_covers_route", False, "NO_INPUT", "no map package configured")
    else:
        try:
            verify_package(map_dir, map_key, route_en, margin_m=map_margin_m)
            reason = None
        except PackageError as ex:
            reason = str(ex)
        # verification stops at the first failing step, in this order: metadata, signature and checksums, coverage
        present = reason != "NO_METADATA"
        signed = reason is None or reason == "COVERAGE"          # signature and checksums passed
        covers = reason is None
        rep.add("map_present", present, "NONE" if present else "NO_INPUT", reason or "")
        rep.add("map_signed", signed, "NONE" if signed else reason, reason or "")
        if reason is None or reason == "COVERAGE":
            rep.add("map_covers_route", covers, "NONE" if covers else "COVERAGE", reason or "")
        else:
            rep.add("map_covers_route", False, "NO_INPUT", f"not verified: stopped at {reason}")

    _check(rep, "dem_present", _get(ctx, "dem", "present"), lambda p: p is True, "NO_INPUT", "DEM tiles")
    _check(rep, "route_matchable", _get(ctx, "route", "matchable_fraction"),
           lambda f: f >= ROUTE_MATCHABLE_MIN, "NO_MATCH", "fraction of route with matchable ground")

    _check(rep, "disk_space", _get(ctx, "disk", "free_gb"),
           lambda g: g >= DISK_MIN_GB, "DISK_LOW", "free GB")
    _check(rep, "temperature", _get(ctx, "system", "temp_c"),
           lambda t: t <= TEMP_MAX_C, "TEMP_HIGH", "degrees C")
    _check(rep, "power_mode", _get(ctx, "system", "power_mode"),
           lambda m: m == POWER_MODE_OK, "BIT_FAIL", "power mode")

    # time sync: the round trip of the TIMESYNC exchange on the flight link (the clock offset is not measured yet, D-028)
    _check(rep, "fc_time_sync", _get(ctx, "fc", "timesync_rtt_ms"),
           lambda t: t <= FC_TIME_TOL_MS, "BAD_TIMESTAMP", "FC TIMESYNC round trip (ms)")
    _check(rep, "mavlink_link", _get(ctx, "fc", "heartbeat_age_s"),
           lambda a: a <= LINK_MAX_AGE_S, "LINK_LOST", "FC heartbeat age (s)")

    params = _get(ctx, "fc", "params")
    if required_params is None:
        rep.add("fc_params_readback", False, "NO_INPUT", "no required parameters given")
    elif params is None:
        rep.add("fc_params_readback", False, "NO_INPUT", "parameters not read back from the FC")
    else:
        wrong = {k: (params.get(k), v) for k, v in required_params.items() if params.get(k) != v}
        rep.add("fc_params_readback", not wrong, "NONE" if not wrong else "PARAM_WRONG",
                "" if not wrong else f"read back != required: {wrong}")

    # the active GPS driver must be the MAVLink one: the autopilot's own GPS_RAW_INT must match what fc_bridge sends.
    # Parameters such as GPS1_TYPE take effect only after a reboot (docs/system_design_v2.md, ArduPilot configuration plan).
    gps = _get(ctx, "gps")
    if gps is None:
        rep.add("gps_driver_active", False, "NO_INPUT", "GPS_RAW_INT from the FC and the GPS_INPUT last sent not provided")
    else:
        match = (gps.get("fc_fix_type") == gps.get("sent_fix_type") and gps.get("fc_fix_type") is not None
                 and gps.get("fc_sats") == gps.get("sent_sats") and gps.get("fc_sats") is not None)
        rep.add("gps_driver_active", match, "NONE" if match else "GPS_DRIVER_WRONG",
                f"FC fix {gps.get('fc_fix_type')} sats {gps.get('fc_sats')} vs sent fix {gps.get('sent_fix_type')} "
                f"sats {gps.get('sent_sats')}")

    # signing: a command signed with the companion's key must be acknowledged by the autopilot (a wrong key gets no ack).
    # Procedure: docs/system_design_v2.md, security section (keys change only on the ground, controlled procedure).
    sig = _get(ctx, "signing")
    _check(rep, "signing_key", None if sig is None else sig.get("signed_ack"),
           lambda ok: ok is True, "KEY_MISMATCH", "signed command acknowledged by the autopilot")
    # SR-11: the map georeference take-off check. PENDING is not a failure: the check needs the first fix in the band,
    # which the ground cannot give. MAP_OFFSET is a no-go, and the VPS refuses every fix after it.
    tk = _get(ctx, "map", "takeoff")
    if tk is None:
        rep.add("map_takeoff", False, "NO_INPUT", "no VPS state given")
    elif tk == "MAP_OFFSET":
        rep.add("map_takeoff", False, "MAP_OFFSET", "take-off check failed: the map disagrees with the take-off point")
    else:
        rep.add("map_takeoff", True, "NONE", "take-off check: " + tk +
                (" (pending until the first in-band fix; the mission gate)" if tk == "PENDING" else ""))
    # the companion must be on a non-zero channel (TELEM2 on the aircraft). Channel 0 is USB, which accepts bad signatures.
    chan = _get(ctx, "link", "channel")
    _check(rep, "companion_channel", chan, lambda c: c >= 1, "CHANNEL_ZERO", f"companion link channel: {chan}")
    # exactly one MAVLink client on the flight link: the companion. Anything else is refused before arming.
    clients = _get(ctx, "fc", "clients")
    _check(rep, "single_fc_client", clients, lambda n: n == 1, "UNEXPECTED_CLIENT",
           f"clients on the flight link: {clients}")

    services = _get(ctx, "services")
    if services is None:
        rep.add("services_healthy", False, "NO_INPUT", "no service status given")
    else:
        # OFF with reason ENVELOPE is a normal ground state (the VPS is outside its band before the climb): not a failure
        def down_state(h):
            return h in ("FAILED", "LOST", None)
        down = sorted(n for n, h in services.items() if down_state(h[0] if isinstance(h, tuple) else h))
        rep.add("services_healthy", not down, "NONE" if not down else "SERVICE_DOWN", f"down: {down}")
    return rep
