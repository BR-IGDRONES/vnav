"""Argus (nvarguscamerasrc) grayscale capture with per-frame timestamps, configured from a profile."""
import gi
gi.require_version("Gst", "1.0"); gi.require_version("GstApp", "1.0")
from gi.repository import Gst

from vnav_profile import load_profile


def build_pipeline(profile, exposure_ns=None, gain=None, max_buffers=8):
    cfg = profile["config"]
    w, h, fps = cfg["width"], cfg["height"], cfg["fps"]
    sid = profile["camera"]["argus_sensor_id"]
    cap_max = int(cfg["exposure_cap_ms"] * 1e6)
    if exposure_ns:
        exp = f'"{int(exposure_ns)} {int(exposure_ns)}"'
    else:
        exp = f'"13000 {cap_max}"'
    extra = ""
    if gain:
        extra = f" gainrange='\"{gain} {gain}\"'"
    return (f"nvarguscamerasrc sensor-id={sid} sensor-mode={cfg['sensor_mode']} "
            f"exposuretimerange='{exp}'{extra} ! "
            f"video/x-raw(memory:NVMM),width={w},height={h},framerate={fps}/1 ! "
            "nvvidconv ! video/x-raw,format=GRAY8 ! "
            f"appsink name=sink drop=false max-buffers={max_buffers} sync=false")


class GrayCapture:
    def __init__(self, profile=None, max_buffers=8, **kw):
        self.profile = profile or load_profile()
        Gst.init(None)
        self.pipe = Gst.parse_launch(build_pipeline(self.profile, max_buffers=max_buffers, **kw))
        self.sink = self.pipe.get_by_name("sink")
        self.clock = self.pipe.get_pipeline_clock()

    def start(self):
        self.pipe.set_state(Gst.State.PLAYING)

    def read(self):
        """Returns (gray ndarray HxW uint8, pts_ns relative to pipeline start, receive_ns on monotonic clock)."""
        import time
        import numpy as np
        s = self.sink.emit("pull-sample")
        recv = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        if s is None:
            return None
        buf = s.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if not ok:
            return None
        try:
            frame = np.ndarray((self.profile["config"]["height"], self.profile["config"]["width"]),
                               dtype=np.uint8, buffer=info.data).copy()
        finally:
            buf.unmap(info)
        return frame, buf.pts, recv

    def stop(self):
        self.pipe.set_state(Gst.State.NULL)


class V4L2GrayCapture:
    """V4L2 mono capture (vnav_v4l2.V4L2Mono, kernel buffer timestamps). Same read() contract as GrayCapture:
    (gray HxW uint8, timestamp_ns, receive_ns). For the timestamp, pts_ns is the KERNEL timestamp (CLOCK_MONOTONIC,
    end of frame), not the arrival time. Streaming starts in __init__; start() is kept for interface parity."""
    def __init__(self, profile, max_buffers=8, exposure_ctrl=None, analogue_gain_ctrl=None):
        from vnav_v4l2 import V4L2Mono, set_control, get_control, CTRL_EXPOSURE, CTRL_ANALOGUE_GAIN
        self.profile = profile
        cap = profile["capture"]
        self.cam = V4L2Mono(cap["device"], cap["width"], cap["height"], fourcc="GREY", nbuf=max_buffers)
        self.last_seq = None
        # Controls are set only when asked (raw driver values; units not verified, see docs/exposure_units.md).
        if exposure_ctrl is not None:
            set_control(self.cam.fd, CTRL_EXPOSURE, exposure_ctrl)
        if analogue_gain_ctrl is not None:
            set_control(self.cam.fd, CTRL_ANALOGUE_GAIN, analogue_gain_ctrl)
        self.ctrl_readback = {"exposure_ctrl": get_control(self.cam.fd, CTRL_EXPOSURE),
                              "analogue_gain_ctrl": get_control(self.cam.fd, CTRL_ANALOGUE_GAIN)}

    def start(self):
        return None

    def read(self):
        frame, ts_ns, recv = self.cam.read()
        self.last_seq = self.cam.last_seq
        return frame, ts_ns, recv

    def stop(self):
        self.cam.close()


def open_capture(profile, **kw):
    """Selects the capture path from the profile: capture.backend = 'v4l2' or 'argus' (default argus)."""
    backend = (profile.get("capture") or {}).get("backend", "argus")
    if backend == "v4l2":
        return V4L2GrayCapture(profile, max_buffers=kw.get("max_buffers", 8),
                               exposure_ctrl=kw.get("exposure_ctrl"), analogue_gain_ctrl=kw.get("analogue_gain_ctrl"))
    if backend == "argus":
        return GrayCapture(profile, **kw)
    raise ValueError(f"unknown capture backend {backend!r} in profile {profile.get('profile_id')}")


def v4l2_set_command(device, exposure=None, analogue_gain=None):
    """v4l2-ctl command that fixes exposure and analogue gain on a V4L2 camera (OV9281). None if nothing to set."""
    parts = []
    if exposure is not None:
        parts.append(f"exposure={int(exposure)}")
    if analogue_gain is not None:
        parts.append(f"analogue_gain={int(analogue_gain)}")
    if not parts:
        return None
    return ["v4l2-ctl", "-d", device, "--set-ctrl", ",".join(parts)]
