"""Launcher for the split runs (D-026). Starts SITL and each process of a stage as a NAMED systemd user unit
(vnav-<tag>-<name>), waits for the flight link, runs the director in the foreground, collects each unit's journal, and
stops every unit by name. Nothing is killed by PID or pattern. SITL only; never a flight controller.

  python -m sim.v2.split.launch --stage s1 --tag s1a --out /srv/victim/sitl_work/split-s1a --seed 7
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re

import numpy as np
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
PY = "/srv/victim/venvs/vnav2/bin/python"
BIN = "/srv/victim/src/ardupilot-4.7.3/build/sitl/bin/arducopter"
DEFAULTS = "/srv/victim/src/ardupilot-4.7.3/Tools/autotest/default_params/copter.parm"
VNAV_PARM = os.path.join(ROOT, "deploy", "sitl", "vnav_s1.parm")   # loaded after the stock defaults (D-027)
HOME = (-35.363261, 149.165230, 584.0)
# Gazebo mode (--sim gz): the terrain world of the real-imagery area; home at the crop centre, the vehicle at 200.3 m
GZ_HOME = (28.4676140, 77.5030149, 200.12)
GZ_DIR = os.path.join(ROOT, "sim", "v2", "gazebo")          # repository copy: world, terrain and models (see NOTICE.md)
GZ_WORLD = os.path.join(GZ_DIR, "worlds", "vnav_terrain.sdf")   # launched from its own directory (relative references)
GZ_RESOURCES = ":".join([os.path.join(GZ_DIR, "models"), os.path.join(GZ_DIR, "worlds")])
GZ_PLUGINS = "/srv/victim/src/ardupilot_gazebo/build"
GZ_MAP_DIR = "/srv/victim/sitl_work/gz-aoi/keyfix/mappkg"
KEY_FILE = "/srv/victim/keys/sitl_test.key"

# stage -> ordered process list: (unit suffix, module)
STAGES = {
    "s3": [("recorder", "services.recorder"), ("simbridge", "sim.v2.split.sim_bridge"), ("fcbridge", "services.fc_bridge"),
           ("simcam", "sim.v2.split.sim_camera"), ("simvio", "sim.v2.split.sim_vio"),
           ("simimu", "sim.v2.split.sim_imu"), ("map", "services.map"), ("capture", "services.capture"),
           ("vio", "services.vio"), ("vps", "services.vps"), ("fusion", "services.fusion"),
           ("flight_memory", "services.flight_memory"), ("imu", "services.imu"), ("supervisor", "services.supervisor"),
           ("gcs", "services.gcs_status"), ("web", "services.web_view")],
    "s2": [("recorder", "services.recorder"), ("simbridge", "sim.v2.split.sim_bridge"), ("fcbridge", "services.fc_bridge"),
           ("simcam", "sim.v2.split.sim_camera"), ("simvio", "sim.v2.split.sim_vio"),
           ("map", "services.map"), ("capture", "services.capture"), ("vps", "services.vps"),
           ("fusion", "services.fusion")],
    "s1": [("recorder", "services.recorder"), ("simbridge", "sim.v2.split.sim_bridge"), ("fcbridge", "services.fc_bridge"),
           ("simcam", "sim.v2.split.sim_camera"), ("simvio", "sim.v2.split.sim_vio"),
           ("fusion", "services.fusion")],
}


def _port_heartbeat(url: str, timeout: float) -> bool:
    os.environ.setdefault("MAVLINK20", "1")
    from pymavlink import mavutil
    mavutil.set_dialect("ardupilotmega")
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = mavutil.mavlink_connection(url, source_system=251, source_component=190)
            m.wait_heartbeat(timeout=3)
            m.close()
            return True
        except Exception:  # noqa: BLE001
            time.sleep(1)
    return False


UNITS_FILE = "units.json"
_RECORD = {"path": None}


def systemd_run(unit: str, cmd: list, env: dict, cwd: str) -> None:
    """Start a named unit and record its command, environment and cwd (fault.py restarts it from this record)."""
    if _RECORD["path"]:
        rec = {}
        if os.path.exists(_RECORD["path"]):
            with open(_RECORD["path"]) as f:
                rec = json.load(f)
        rec[unit] = {"cmd": cmd, "env": env, "cwd": cwd}
        with open(_RECORD["path"], "w") as f:
            json.dump(rec, f, indent=1)
    args = ["systemd-run", "--user", f"--unit={unit}", "--collect", f"--working-directory={cwd}"]
    for k, v in env.items():
        args.append(f"--setenv={k}={v}")
    subprocess.run(args + cmd, check=True, capture_output=True, text=True)


def _listening(port: int) -> bool:
    import socket
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def wait_listening(port: int, timeout: float) -> bool:
    """SITL opens its serial ports in order and only after the previous link is connected. Wait with a plain socket
    check, never a MAVLink connection that closes again (that stalls SITL's port sequence)."""
    end = time.time() + timeout
    while time.time() < end:
        if _listening(port):
            return True
        time.sleep(1)
    return False


def unit_state(unit: str) -> str:
    r = subprocess.run(["systemctl", "--user", "show", unit, "--property=ActiveState"], capture_output=True, text=True)
    return r.stdout.strip().split("=", 1)[-1]


def stop_units(units: list) -> None:
    for u in units:
        subprocess.run(["systemctl", "--user", "stop", u], capture_output=True, text=True)


def journal(unit: str, path: str) -> None:
    r = subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-n", "400"], capture_output=True, text=True)
    with open(path, "w") as f:
        f.write(r.stdout + r.stderr)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=sorted(STAGES), required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--memory-fix", action="store_true",
                    help="A7 memory product path ON for this run (VNAV_MEMORY_FIX=1 in every unit; default OFF)")
    ap.add_argument("--cruise-agl", type=float, default=40.0)
    ap.add_argument("--climb-timeout-scaled", action="store_true",
                    help="climb wait = 90 s + 0.5 s per metre of cruise above 100 m (higher cruise scenarios); default 90 s")
    ap.add_argument("--route", choices=["s1", "s2"], default="s1")
    ap.add_argument("--stop-after", type=float, default=None, help="failsafe gate: GPS stream stops after this route time")
    ap.add_argument("--lane", choices=["s1", "s2", "s3"], default="s1",
                    help="port lane: s1 = 5760-5799 (units vnav-<tag>-*, default); s2 = 5800-5839 (tag starts with a-); "
                         "s3 = 5840-5879 (tag starts with b-)")
    ap.add_argument("--vps-band", default="reference",
                    help="VPS altitude band: 'reference' (default, the 2.8 mm profile band 145.8-466.7 m), 'auto' (from this map's "
                         "pixel size: upper = GSD x f_px, lower = 291.6 x GSD), or 'MIN,MAX' in metres (test override)")
    ap.add_argument("--gz-world", default=None,
                    help="a Gazebo world directory (world.sdf, heightmap.png, texture.png, manifest.json) instead of the repository "
                         "world; needs --sim gz and an explicit --map-dir. SITL's home altitude and the terrain pose come from the "
                         "heightmap as it renders at home (ground at home = z 0)")
    ap.add_argument("--sim", choices=["synthetic", "gz"], default="synthetic",
                    help="synthetic: SITL built-in physics and synthetic world (default); gz: Gazebo terrain world, "
                         "SITL JSON backend, camera from Gazebo")
    ap.add_argument("--map-dir", default=None,
                    help="signed map package (a shifted package is the map-georeference fault injection)")
    ap.add_argument("--bit-only", type=float, default=0.0, help="ground BIT check: run this many seconds, no flight")
    ap.add_argument("--freeze-from-s", type=float, default=200.0, help="freeze fault: simulated time the camera freezes")
    ap.add_argument("--freeze-until-s", type=float, default=260.0, help="freeze fault: simulated time it recovers")
    ap.add_argument("--fault", default="none", choices=["none", "freeze", "camera", "imu", "map_route", "param", "no_fc", "service",
                                                        "signing", "client", "gps"],
                    help="one injected BIT fault (ground run)")
    a = ap.parse_args()
    from sim.v2.split.lanes import LANE_TAG_PREFIX, lane_ports
    lane = a.lane
    P = lane_ports(lane)                                  # this run's ports (S1 = 5760, 5762, 5763, 5790, 5791)
    os.environ["VNAV_LANE"] = lane                        # the launcher's own lane guard checks use this lane
    if LANE_TAG_PREFIX[lane] and not a.tag.startswith(LANE_TAG_PREFIX[lane]):
        raise SystemExit(f"lane {lane} needs a tag starting with {LANE_TAG_PREFIX[lane]!r} (units vnav-{LANE_TAG_PREFIX[lane]}*)")
    explicit_map = a.map_dir is not None
    if a.map_dir is None:
        a.map_dir = GZ_MAP_DIR if a.sim == "gz" else "/srv/victim/sitl_work/mappkg-s2"
    home = GZ_HOME if a.sim == "gz" else HOME
    gz_hires = None
    if a.gz_world:
        if a.sim != "gz":
            raise SystemExit("--gz-world needs --sim gz")
        if not explicit_map:
            raise SystemExit("--gz-world needs an explicit --map-dir (the package for that world)")
        from sim.v2.gazebo.tools.render_terrain import elevation_array, home_ground
        import json as _json
        man = _json.load(open(os.path.join(a.gz_world, "manifest.json")))
        zmin, size_z = float(man["zmin_m"]), float(man["sdf_size_z_m"])
        hg = home_ground(os.path.join(a.gz_world, "heightmap.png"), zmin, size_z)
        el = elevation_array(os.path.join(a.gz_world, "heightmap.png"), zmin, size_z)
        spacing = float(man["extent_m"]) / (el.shape[0] - 1)
        gz_hires = {"home_ground": hg, "zmin": zmin, "size_z": size_z, "spacing": spacing, "elev": el}
        home = (GZ_HOME[0], GZ_HOME[1], hg)
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(os.path.join(a.out, "flights"), exist_ok=True)
    _RECORD["path"] = os.path.join(a.out, UNITS_FILE)
    uid = os.getuid()
    base = f"/run/user/{uid}/vnav-{a.tag}"
    fb, sb = os.path.join(base, "fb"), os.path.join(base, "sb")
    for d in (fb, sb):
        os.makedirs(d, exist_ok=True)
    env = {"VNAV_RUN_ID": a.tag, "VNAV_HOME": f"{home[0]},{home[1]},{home[2]}", "VNAV_BUS_DIR": fb, "VNAV_SIM_BUS_DIR": sb, "VNAV_KEY_FILE": KEY_FILE,
           "VNAV_TRUTH_REST_OFFSET_M": "0.193" if a.sim == "gz" else "0.0",
           "VNAV_TRUTH_DSM": (os.path.join(a.out, "truth_terrain.npy") if gz_hires else
                              os.path.join(GZ_DIR, "worlds", "dsm_crop_513.npy")) if a.sim == "gz" else "",
           "VNAV_TRUTH_SPACING_M": (f"{gz_hires['spacing']:.6f}" if gz_hires else "10.0"),
           "VNAV_LOG_DIR": os.path.join(a.out, "flights"), "VNAV_SEED": str(a.seed),
           # SITL wiring (mirrors the aircraft): serial 0 = simulator (clock), serial 1 = companion (channel 1, TELEM2 on the
           # aircraft), serial 2 = ground station and signing probe. Channel 0 is never the companion (BIT CHANNEL_ZERO).
           "VNAV_LANE": lane, "VNAV_VPS_BAND": a.vps_band,
           "VNAV_FC_URL": f"tcp:127.0.0.1:{P['fc']}", "VNAV_FC_CHANNEL": "1", "VNAV_SIGN_PROBE_URL": f"tcp:127.0.0.1:{P['ground']}",
           "VNAV_SIM_URL": f"tcp:127.0.0.1:{P['sim']}",
           "VNAV_FRAME_SHAPE": "400,640,1", "VNAV_F_PX": "933.3", "MAVLINK20": "1",
           "VNAV_MAP_DIR": a.map_dir,
           "VNAV_ROUTE": "0,0;300,0;300,200;0,200;0,0", "VNAV_FC_PORT": str(P['fc']), "VNAV_WEB_PORT": str(P['web']),
           "VNAV_GPS_STOP_FLAG": os.path.join(a.out, "gps_stop.flag"), "VNAV_VPS_DUMP_DIR": os.path.join(a.out, "vps_dump"), "VNAV_MAP_KEY_FILE": "/srv/victim/keys/map_sitl.key",
           "MAVLINK_DIALECT": "ardupilotmega", "VNAV_LANE_GUARD": "1", "VNAV_WAIT_RECORDER": "1", "PYTHONPATH": os.pathsep.join([ROOT, os.path.join(ROOT, "libs")])}
    sitl_unit = f"vnav-{a.tag}-sitl"
    defaults = f"{DEFAULTS},{VNAV_PARM}"
    if a.fault == "map_route":
        env["VNAV_ROUTE"] = "0,0;900,0;900,200"        # the planned route is outside the map: COVERAGE
    if a.fault == "gps":
        defaults = DEFAULTS                             # no VNAV parameter file: the u-blox receiver stays active
    if a.fault == "param":
        bad = os.path.join(a.out, "fault_param.parm")
        with open(VNAV_PARM) as src, open(bad, "w") as dst:
            dst.write(src.read() + "EK3_SRC1_POSZ 3\n")   # GPS height instead of barometer: a wrong parameter
        defaults = f"{DEFAULTS},{bad}"
    if a.fault == "signing":
        wrong = os.path.join(a.out, "wrong_key.bin")
        with open(wrong, "wb") as f:
            f.write(os.urandom(32))
        os.chmod(wrong, 0o600)
        env["VNAV_KEY_FILE"] = wrong                    # the companion signs with a key the autopilot does not hold
    units = [sitl_unit]
    result = {"tag": a.tag, "stage": a.stage, "seed": a.seed, "cruise_agl_m": a.cruise_agl,
              "labels": ["SITL 4.7.3", "SYNTHETIC world", "HONEST SIMULATION", "VIO ERROR MODEL",
                         "split processes (D-026)", "not a flight result"]}
    try:
        sitl_dir = os.path.join(a.out, "sitl")
        os.makedirs(sitl_dir, exist_ok=True)
        from sim.v2.split.lanelock import hold_lane
        hold_lane(P["sim"], tag=a.tag)                    # one run per lane, held until this run exits
        from sim.v2.split.lanes import assert_lane
        for port in (P["sim"], P["fc"], P["ground"]):
            assert_lane(port)                             # nothing foreign on our ports before we start
        for stale in ("eeprom.bin", "terrain", "logs"):   # stored SITL state from an earlier run is never reused
            path = os.path.join(sitl_dir, stale)
            if os.path.isdir(path):
                import shutil
                shutil.rmtree(path, ignore_errors=True)
            elif os.path.exists(path):
                os.remove(path)
        if a.sim == "gz":
            # Gazebo first (named unit), then SITL on the JSON backend; the camera comes from Gazebo.
            # The vehicle's JSON port is set per lane in a copy of the assets for this run (the repository copy is not changed).
            import shutil
            gz_run = os.path.join(a.out, "gazebo")
            if os.path.isdir(gz_run):
                shutil.rmtree(gz_run)
            if gz_hires:
                os.makedirs(os.path.join(gz_run, "worlds"))
                for name in ("world.sdf", "heightmap.png", "texture.png"):
                    shutil.copy(os.path.join(a.gz_world, name), os.path.join(gz_run, "worlds", name))
                shutil.copytree(os.path.join(GZ_DIR, "models"), os.path.join(gz_run, "models"))
                np.save(os.path.join(a.out, "truth_terrain.npy"), gz_hires["elev"].astype(np.float32))
                wpath = os.path.join(gz_run, "worlds", "world.sdf")
                wtxt = open(wpath).read()
                pose_old = re.search(r'(<model name="terrain"><static>true</static><pose>)([^<]*)(</pose>)', wtxt)
                assert pose_old is not None, "terrain pose not found in the world"
                pose_new = f"0 0 {-(gz_hires['home_ground'] - gz_hires['zmin']):.6f} 0 0 0"
                wtxt = wtxt.replace(pose_old.group(0), pose_old.group(1) + pose_new + pose_old.group(3), 1)
                # the texture is set over the whole terrain (1474.56 m) but has 2459 px at 0.3 m (737.7 m): Gazebo stretched it
                # to 0.6 m per pixel, so the render and the 0.3 m map disagree on scale by 2. Set the texture tile to its real
                # extent (it repeats outside the central 737.7 m; the flight stays inside +/-300 m).
                tex_m = float(man["texture_px"]) * float(man["texture_m_per_px"])
                tex_old = re.search(r'(<texture><diffuse>texture\.png</diffuse><normal>texture\.png</normal><size>)([^<]*)(</size>)', wtxt)
                assert tex_old is not None, "texture tile size not found in the world"
                wtxt = wtxt.replace(tex_old.group(0), tex_old.group(1) + f"{tex_m:.3f}" + tex_old.group(3), 1)
                with open(wpath, "w") as f:
                    f.write(wtxt)
            else:
                shutil.copytree(GZ_DIR, gz_run)
            mdl = os.path.join(gz_run, "models", "iris_with_gimbal", "model.sdf")
            txt = open(mdl).read()
            assert txt.count("<fdm_port_in>5791</fdm_port_in>") == 1, "vehicle model: JSON port tag not found exactly once"
            with open(mdl, "w") as f:
                f.write(txt.replace("<fdm_port_in>5791</fdm_port_in>", f"<fdm_port_in>{P['json']}</fdm_port_in>"))
            gz_world = os.path.join(gz_run, "worlds", "world.sdf" if gz_hires else "vnav_terrain.sdf")
            # the camera topic carries the world's own name (the repository world and the high-resolution world differ)
            wname = re.search(r'<world name="([^"]+)"', open(gz_world).read())
            assert wname, "world name not found in the world file"
            gz_cam_topic = (f"/world/{wname.group(1)}/model/iris/model/iris_with_standoffs/link/cam_link/sensor/down_cam/image")
            gz_res = ":".join([os.path.join(gz_run, "models"), os.path.join(gz_run, "worlds")])
            gz_unit = f"vnav-{a.tag}-gz"
            units.append(gz_unit)
            systemd_run(gz_unit, ["gz", "sim", "-s", "-r", "--headless-rendering", "-v", "2", os.path.basename(gz_world)],
                        {"GZ_SIM_RESOURCE_PATH": gz_res, "GZ_SIM_SYSTEM_PLUGIN_PATH": GZ_PLUGINS}, os.path.dirname(gz_world))
            time.sleep(20)
            model = "JSON"
        else:
            model = "+"
        systemd_run(sitl_unit, [BIN, "-S", "--model", model, "--speedup", "1", "--home",
                                f"{home[0]},{home[1]},{home[2]},353", "--defaults", defaults, "-w", f"-I{(P['sim'] - 5760) // 10}"]
                    + (["--sim-port-out", str(P["json"])] if a.sim == "gz" else []),
                    {}, sitl_dir)
        # Key provisioning (ground step): the autopilot must hold the expected key BEFORE any signed traffic. The correct key is
        # always provisioned; the signing fault gives the companion a wrong key, so the probe must refuse it.
        prov = subprocess.run([PY, "-m", "sim.v2.split.provision", "--url", f"tcp:127.0.0.1:{P['sim']}", "--key-file", KEY_FILE],
                              cwd=ROOT, env={**os.environ, "PYTHONPATH": os.pathsep.join([ROOT, os.path.join(ROOT, "libs")])},
                              capture_output=True, text=True, timeout=200)
        result["provisioned"] = prov.returncode == 0
        if prov.returncode != 0:
            raise RuntimeError("key provisioning failed: " + prov.stderr[-300:])
        # SITL serial 0 (the simulator) connects next; the companion on serial 1 starts after it
        order = sorted(STAGES[a.stage], key=lambda sm: 0 if sm[0] == "fcbridge" else 1)

        for suffix, module in order:
            unit = f"vnav-{a.tag}-{suffix}"
            units.append(unit)
            # the signing fault affects the companion only: the simulator and the ground station keep the correct key
            unit_env = dict(env) if suffix == "fcbridge" else {**env, "VNAV_KEY_FILE": KEY_FILE}
            if a.memory_fix:
                unit_env["VNAV_MEMORY_FIX"] = "1"          # the A7 memory product path, for this run only
            if suffix == "simbridge":                          # truth for the truth-based criteria (simulation only)
                unit_env["VNAV_TRUTH_FILE"] = os.path.join(a.out, "truth.jsonl")
            if a.fault == "freeze" and suffix == "simcam":     # CAMERA_FROZEN fault: the camera repeats its content
                unit_env.update({"VNAV_CAM_FREEZE_FROM_S": str(a.freeze_from_s), "VNAV_CAM_FREEZE_UNTIL_S": str(a.freeze_until_s)})
            if a.sim == "gz" and suffix == "simcam":          # the camera comes from the Gazebo vehicle
                module = "sim.v2.split.gz_camera"
                unit_env["VNAV_GZ_CAMERA_TOPIC"] = gz_cam_topic
            systemd_run(unit, [PY, "-m", module], unit_env, ROOT)
            time.sleep(4.0)                              # fc_bridge connects and must stay connected
            if suffix == "fcbridge" and "active" != unit_state(unit).lower():
                raise RuntimeError(f"fc_bridge did not stay connected to SITL port {P['fc']}")
        if a.fault in ("camera", "imu", "no_fc", "service"):
            victim = {"camera": "simcam", "imu": "simimu", "no_fc": "fcbridge", "service": "vps"}[a.fault]
            subprocess.run(["systemctl", "--user", "stop", f"vnav-{a.tag}-{victim}"], capture_output=True, text=True)
        if a.fault == "client":
            extra = f"vnav-{a.tag}-extra"
            units.append(extra)
            systemd_run(extra, [PY, "-c", "import time,os;os.environ['MAVLINK20']='1';from pymavlink import mavutil;"
                        f"m=mavutil.mavlink_connection('tcp:127.0.0.1:{P['fc']}',source_system=77,source_component=190);"
                        f"time.sleep({max(a.bit_only, 30.0) + 30.0})"], env, ROOT)
        if a.bit_only > 0:
            time.sleep(a.bit_only)
            bits = []
            for path in glob.glob(os.path.join(a.out, "flights", "*", "part*.jsonl")):
                with open(path) as f:
                    bits += [json.loads(x) for x in f if '"BitState"' in x]
            last = bits[-1] if bits else None
            result["bit"] = {"fault": a.fault, "messages": len(bits), "go": last["go"] if last else None,
                             "failed": [(x["name"], x["reason"], x["detail"][:90]) for x in (last or {}).get("failed", [])]}
            raise SystemExit(0)
        time.sleep(8)                                    # subscriptions connect before the flight
        d = subprocess.run([PY, "-m", "sim.v2.split.director", "--url", f"tcp:127.0.0.1:{P['ground']}",
                            "--out", os.path.join(a.out, "director.json"), "--cruise-agl", str(a.cruise_agl),
                            "--key-file", KEY_FILE, "--route", a.route]
                           + (["--climb-timeout-scaled"] if a.climb_timeout_scaled else [])
                           + (["--gps-stop-flag", os.path.join(a.out, "gps_stop.flag"), "--stop-after", str(a.stop_after)]
                              if a.stop_after is not None else []),
                           cwd=ROOT, env={**os.environ, "VNAV_RUN_ID": a.tag, "VNAV_LANE": lane, "VNAV_HOME": f"{home[0]},{home[1]},{home[2]}", "PYTHONPATH": os.pathsep.join([ROOT, os.path.join(ROOT, "libs")])}, capture_output=True, text=True,
                           timeout=1500)
        result["director_rc"] = d.returncode
        result["director_out"] = d.stdout[-800:] + d.stderr[-800:]
        result["unit_states"] = {u: unit_state(u) for u in units}
    except Exception as ex:  # noqa: BLE001
        result["error"] = repr(ex)
    finally:
        for u in units:
            journal(u, os.path.join(a.out, f"{u}.journal.txt"))
        stop_units(units)
        result["stopped_units"] = units
        with open(os.path.join(a.out, "launch.json"), "w") as f:
            json.dump(result, f, indent=2, default=str)
        print(json.dumps({k: result.get(k) for k in ("director_rc", "error")}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
