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
