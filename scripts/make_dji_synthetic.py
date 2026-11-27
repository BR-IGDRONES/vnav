"""SYNTHETIC drone footage in the shape of a DJI flight: a downward video, a DJI-style .SRT log (GPS, relative
altitude, gimbal yaw per frame), and the map package for the same synthetic ground. For testing
scripts/footage_vps.py only. Nothing here is real data.

Usage: python3 -I scripts/make_dji_synthetic.py --out logs/synthetic_dji --seconds 40
"""
import argparse, math, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import cv2
import numpy as np
import vnav_geo
import vnav_map
import vnav_world as vw

LAT0, LON0 = 12.9716, 77.5946          # the ENU origin of the synthetic map (same as the SITL home)
E0, N_TOP, R = -375.0, 375.0, 0.5      # map: 750 m x 750 m at 0.5 m/px, as in the simulation tests
W, H = 1280, 720                       # synthetic camera (not a real DJI sensor)
F_PX = 800.0                           # synthetic focal length in pixels (stated; the tool takes it as input)
AGL = 150.0                            # m
GROUND_SPEED = 8.0                     # m/s, straight leg east, then the view yaw swings


def srt_time(t):
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)) % 1000:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=40.0)
    ap.add_argument("--fps", type=float, default=10.0)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    world, _ = vw.make_world(size_px=(int(750 / R), int(750 / R)), r_m_per_px=R, seed=a.seed)
    frame = vnav_map.MapFrame(LAT0, LON0, E0, N_TOP, R)
    raster = world
    vnav_map.build_package(raster, frame, os.path.join(a.out, "map_package"),
                           imagery_source="SYNTHETIC world (test only)", licence="synthetic, no licence",
                           synthetic=True)
    K = np.array([[F_PX, 0, (W - 1) / 2], [0, F_PX, (H - 1) / 2], [0, 0, 1.0]])
    enu = vnav_geo.LocalENU(LAT0, LON0, 0.0)
    vw_path = os.path.join(a.out, "flight.mp4")
    # H.264 ('avc1') is preferred. The OpenCV 4.8 pip wheel has no H.264 encoder, so fall back to
    # MPEG-4 part 2 ('mp4v') in the same .mp4 container. The file name does not change.
    writer = cv2.VideoWriter(vw_path, cv2.VideoWriter_fourcc(*"avc1"), a.fps, (W, H), isColor=False)
    if not writer.isOpened():
        writer = cv2.VideoWriter(vw_path, cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (W, H), isColor=False)
    if not writer.isOpened():
        raise SystemExit("no OpenCV MP4 writer available (tried avc1, mp4v)")
    srt = []
    n = int(a.seconds * a.fps)
    for k in range(n):
        t = k / a.fps
        E = -200.0 + GROUND_SPEED * t                      # leg east, starts inside the map
        N = 0.0 + 20.0 * math.sin(0.15 * t)                # small north wander
        yaw = math.radians(12.0 * math.sin(0.4 * t))       # gimbal yaw swing (degrees in the SRT)
        img = vw.render_view(world, E0, N_TOP, R, K, (W, H), (E, N, AGL), roll=0.0, pitch=0.0, yaw=yaw,
                             ground_speed=(0.0, 0.0), exposure_s=0.002, noise_sd=2.0, seed=k)
        writer.write(img)
        lat, lon, _ = enu.to_geodetic(E, N, 0.0)
        srt.append(f"{k + 1}\n{srt_time(t)} --> {srt_time(t + 1.0 / a.fps)}\n"
                   f"<font size=\"28\">FrameCnt: {k + 1}, DiffTime: {int(1000 / a.fps)}ms</font>\n"
                   f"[latitude: {lat:.7f}] [longitude: {lon:.7f}] [rel_alt: {AGL:.3f} abs_alt: {920 + AGL:.3f}] "
                   f"[gb_yaw: {math.degrees(yaw):.3f}] [gb_pitch: -90.000]\n\n")
    writer.release()
    with open(os.path.join(a.out, "flight.SRT"), "w") as fh:
        fh.write("".join(srt))
    print(f"SYNTHETIC: {n} frames -> {vw_path}; SRT; map package in {a.out}/map_package")


if __name__ == "__main__":
    main()
