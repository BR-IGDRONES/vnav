"""
SYNTHETIC world, downward camera renderer, and sensor simulator (test data for the whole chain).

Everything here is SYNTHETIC. It is not imagery of a real place and not a flight result.

World   : a raster in local ENU. Row 0 is the north edge. x = (E - E0)/r, y = (N_top - N)/r, r = metres per pixel.
Camera  : pinhole model from a calibrated (or nominal) profile: K from profile intrinsics, image size from config.
          Nadir camera: optical axis points down. Image right = east, image down = south (at zero yaw).
          Small roll/pitch/yaw perturbations are applied in the body frame.
Render  : ground-plane homography G = K [r0 r1 -R C]; world pixel = S (E,N,1). Blur, rolling shutter, lighting.
Sensors : IMU (accel, gyro) and barometer/AGL samples from the true trajectory, with known noise and bias.
"""
import math
import numpy as np
import cv2

SYNTH_LABEL = "SYNTHETIC"


# ----------------------------------------------------------------- world
def make_world(size_px=(2000, 2000), r_m_per_px=0.5, seed=1):
    """Textured synthetic ground: fields, roads, buildings and fine grain. Deterministic.
    Returns (img uint8 HxW, dict meta)."""
    rng = np.random.default_rng(seed)
    h, w = size_px[1], size_px[0]
    base = np.zeros((h, w), np.float32)
    # multi-octave value noise for fields and soil
    for scale, amp in ((64, 60), (16, 35), (4, 18)):
        small = rng.normal(0, 1, (h // scale + 2, w // scale + 2)).astype(np.float32)
        base += amp * cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
    base += 120
    # roads
    for _ in range(12):
        x1, y1 = rng.integers(0, w), rng.integers(0, h)
        x2, y2 = rng.integers(0, w), rng.integers(0, h)
        cv2.line(base, (int(x1), int(y1)), (int(x2), int(y2)), 90.0, int(rng.integers(6, 16)))
    # buildings: bright rectangles with dark roofs edges
    for _ in range(900):
        x, y = rng.integers(0, w - 40), rng.integers(0, h - 40)
        bw, bh = rng.integers(8, 36), rng.integers(8, 36)
        v = float(rng.integers(160, 235))
        base[y:y + bh, x:x + bw] = v
        cv2.rectangle(base, (int(x), int(y)), (int(x + bw), int(y + bh)), 60.0, 1)
    # fine grain (ground texture at the scale of a few metres)
    base += rng.normal(0, 6, (h, w)).astype(np.float32)
    img = np.clip(base, 0, 255).astype(np.uint8)
    meta = {"label": SYNTH_LABEL, "size_px": [w, h], "r_m_per_px": r_m_per_px, "seed": seed,
            "origin_note": "north-west corner is E0, N_top (set by caller)"}
    return img, meta


def world_from_ground(E0, N_top, r):
    """Homography: ENU ground point (E, N, 1) -> world pixel (x, y, 1)."""
    return np.array([[1.0 / r, 0.0, -E0 / r], [0.0, -1.0 / r, N_top / r], [0.0, 0.0, 1.0]])


# ----------------------------------------------------------------- camera
def rotation_from_rpy(roll, pitch, yaw):
    """Body-to-world rotation for ENU (roll about x=E, pitch about y=N, yaw about z=U), radians."""
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def camera_rotation(roll, pitch, yaw):
    """Camera-from-world rotation for a nadir camera (optical axis down).
    Base: x_c = E, y_c = -N, z_c = -U. Then the body attitude is applied."""
    base = np.array([[1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, -1.0]])
    Rb = rotation_from_rpy(roll, pitch, yaw)          # body->world
    return base @ Rb.T                                 # world->camera (base * world->body)


def ground_homography(K, R_cw, C):
    """Maps ground (E, N, 1) to image pixels. C = camera centre (E, N, U)."""
    t = -R_cw @ np.asarray(C, np.float64)
    G = np.hstack([R_cw[:, 0:1], R_cw[:, 1:2], t.reshape(3, 1)])
    return np.asarray(K, np.float64) @ G


def render_view(world, E0, N_top, r, K, size, C, roll=0.0, pitch=0.0, yaw=0.0,
                ground_speed=(0.0, 0.0), exposure_s=0.004, rolling_readout_s=0.0,
                gain=1.0, brightness=0.0, noise_sd=0.0, seed=0):
    """Render one downward view. C = (E, N, U_camera). AGL = U - 0 (flat synthetic ground).
    ground_speed (m/s) causes motion blur over the exposure and, with rolling_readout_s, a per-row shift.
    Returns uint8 image (h, w)."""
    w, h = size
    R_cw = camera_rotation(roll, pitch, yaw)
    G = ground_homography(K, R_cw, C)
    S = world_from_ground(E0, N_top, r)
    Fw = G @ np.linalg.inv(S)                          # world px -> image px
    # image px -> world px for sampling (warpPerspective samples src at inverse of the matrix given)
    img = cv2.warpPerspective(world, Fw, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    # motion blur: image motion in px = speed * exposure / GSD (GSD at this height, approx from G)
    gsd = float(C[2]) * 1.0 / float(K[0][0])           # metres per px at nadir (approx)
    vx, vy = ground_speed
    blur_px = math.hypot(vx, vy) * exposure_s / max(gsd, 1e-9)
    if blur_px >= 1.0:
        k = int(round(blur_px))
        kern = np.zeros((k, k), np.float32)
        kern[k // 2, :] = 1.0 / k                       # horizontal blur approximation (image x ~ east)
        img = cv2.filter2D(img, -1, kern)
    # rolling shutter: rows read out over time -> shift proportional to row index
    if rolling_readout_s > 0.0 and (vx != 0.0 or vy != 0.0):
        shift_x = (vx / max(gsd, 1e-9)) * rolling_readout_s * (np.arange(h) / h)
        mx = np.tile(np.arange(w, dtype=np.float32), (h, 1)) + shift_x[:, None].astype(np.float32)
        my = np.tile(np.arange(h, dtype=np.float32)[:, None], (1, w))
        img = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    out = img.astype(np.float32) * gain + brightness
    if noise_sd > 0:
        rng = np.random.default_rng(seed)
        out += rng.normal(0, noise_sd, out.shape).astype(np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


# ----------------------------------------------------------------- trajectory and sensors
def route_trajectory(waypoints_en, speed_mps, alt_m, dt=1.0 / 30.0):
    """Piecewise-linear route through ENU waypoints at constant speed and altitude.
    Returns a list of dicts: t, E, N, U, vE, vN."""
    pts = [np.asarray(p, float) for p in waypoints_en]
    out = []; t = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        seg = b - a; L = float(np.linalg.norm(seg))
        if L < 1e-9:
            continue
        u = seg / L; v = u * speed_mps
        n = int(math.ceil(L / (speed_mps * dt)))
        for k in range(n):
            s = min(L, k * speed_mps * dt)
            p = a + u * s
            out.append({"t": t, "E": float(p[0]), "N": float(p[1]), "U": float(alt_m), "vE": float(v[0]), "vN": float(v[1])})
            t += dt
    p = pts[-1]
    out.append({"t": t, "E": float(p[0]), "N": float(p[1]), "U": float(alt_m), "vE": 0.0, "vN": 0.0})
    return out


def imu_from_truth(traj, accel_noise=0.02, gyro_noise=0.002, accel_bias=(0.01, -0.01, 0.02),
                   gyro_bias=(0.001, -0.0005, 0.0008), rate_hz=200.0, seed=2):
    """Simulated IMU in the ENU frame (specific force = accel - g), with white noise and constant bias.
    Uses finite differences of the truth velocity. Returns list of dicts (t, ax, ay, az, gx, gy, gz)."""
    rng = np.random.default_rng(seed)
    t = np.arange(traj[0]["t"], traj[-1]["t"], 1.0 / rate_hz)
    Ts = np.array([p["t"] for p in traj]); Es = np.array([p["E"] for p in traj]); Ns = np.array([p["N"] for p in traj])
    E = np.interp(t, Ts, Es); N = np.interp(t, Ts, Ns)
    aE = np.gradient(np.gradient(E, t), t); aN = np.gradient(np.gradient(N, t), t)
    out = []
    for k in range(len(t)):
        ax = aE[k] + accel_bias[0] + rng.normal(0, accel_noise)
        ay = aN[k] + accel_bias[1] + rng.normal(0, accel_noise)
        az = 9.81 + accel_bias[2] + rng.normal(0, accel_noise)    # specific force on a level, stationary-in-z model
        out.append({"t": float(t[k]), "ax": float(ax), "ay": float(ay), "az": float(az),
                    "gx": gyro_bias[0] + rng.normal(0, gyro_noise), "gy": gyro_bias[1] + rng.normal(0, gyro_noise),
                    "gz": gyro_bias[2] + rng.normal(0, gyro_noise)})
    return out


def baro_agl_from_truth(traj, agl_noise=0.15, bias=0.0, rate_hz=20.0, seed=3):
    """Simulated altitude (AGL, flat synthetic ground) with white noise and bias."""
    rng = np.random.default_rng(seed)
    t = np.arange(traj[0]["t"], traj[-1]["t"], 1.0 / rate_hz)
    Ts = np.array([p["t"] for p in traj]); Us = np.array([p["U"] for p in traj])
    U = np.interp(t, Ts, Us)
    return [{"t": float(t[k]), "agl_m": float(U[k] + bias + rng.normal(0, agl_noise))} for k in range(len(t))]
