"""Direct V4L2 mono capture (mmap streaming) with the KERNEL buffer timestamp.

Each dequeued buffer carries the driver's timestamp (V4L2_BUF_FLAG_TIMESTAMP_MONOTONIC: CLOCK_MONOTONIC,
set at end of frame for the OV9281 driver, see logs/v4l2_ts_ov9281_60s.txt). The returned timestamp is that
value, not the arrival time. Structs are for 64-bit Linux (aarch64); their sizes are asserted at import.
read() returns (gray HxW uint8, kernel_ts_ns, receive_ns); self.last_seq holds the driver sequence number."""
import ctypes as C, fcntl, mmap, os, time
import numpy as np

V4L2_BUF_TYPE_VIDEO_CAPTURE = 1
V4L2_MEMORY_MMAP = 1
V4L2_BUF_FLAG_TIMESTAMP_MASK = 0x0000E000
V4L2_BUF_FLAG_TIMESTAMP_MONOTONIC = 0x00002000


class _Timeval(C.Structure):
    _fields_ = [("tv_sec", C.c_long), ("tv_usec", C.c_long)]


class _Timecode(C.Structure):
    _fields_ = [("type", C.c_uint), ("flags", C.c_uint), ("frames", C.c_ubyte), ("seconds", C.c_ubyte),
                ("minutes", C.c_ubyte), ("hours", C.c_ubyte), ("userbits", C.c_ubyte * 4)]


class _BufM(C.Union):
    _fields_ = [("offset", C.c_uint), ("userptr", C.c_ulong), ("planes", C.c_void_p), ("fd", C.c_int)]


class _Buffer(C.Structure):
    _fields_ = [("index", C.c_uint), ("type", C.c_uint), ("bytesused", C.c_uint), ("flags", C.c_uint),
                ("field", C.c_uint), ("timestamp", _Timeval), ("timecode", _Timecode), ("sequence", C.c_uint),
                ("memory", C.c_uint), ("m", _BufM), ("length", C.c_uint), ("reserved2", C.c_uint),
                ("request_fd", C.c_int)]


class _PixFormat(C.Structure):
    _fields_ = [(n, C.c_uint) for n in ("width", "height", "pixelformat", "field", "bytesperline", "sizeimage",
                                         "colorspace", "priv", "flags", "ycbcr_enc", "quantization", "xfer_func")]


class _FmtU(C.Union):
    _fields_ = [("pix", _PixFormat), ("_align", C.c_void_p), ("raw_data", C.c_ubyte * 200)]


class _Format(C.Structure):
    _fields_ = [("type", C.c_uint), ("fmt", _FmtU)]


class _ReqBuffers(C.Structure):
    _fields_ = [("count", C.c_uint), ("type", C.c_uint), ("memory", C.c_uint), ("capabilities", C.c_uint),
                ("flags", C.c_ubyte), ("reserved", C.c_ubyte * 3)]


assert C.sizeof(_Buffer) == 88 and C.sizeof(_Format) == 208 and C.sizeof(_ReqBuffers) == 20, "V4L2 struct layout"


def _ioc(d, t, n, size):
    return (d << 30) | (size << 16) | (ord(t) << 8) | n


_IOWR = lambda t, n, size: _ioc(3, t, n, size)
_IOW = lambda t, n, size: _ioc(1, t, n, size)
VIDIOC_S_FMT = _IOWR("V", 5, C.sizeof(_Format))
VIDIOC_REQBUFS = _IOWR("V", 8, C.sizeof(_ReqBuffers))
VIDIOC_QUERYBUF = _IOWR("V", 9, C.sizeof(_Buffer))
VIDIOC_QBUF = _IOWR("V", 15, C.sizeof(_Buffer))
VIDIOC_DQBUF = _IOWR("V", 17, C.sizeof(_Buffer))
VIDIOC_STREAMON = _IOW("V", 18, C.sizeof(C.c_int))
VIDIOC_STREAMOFF = _IOW("V", 19, C.sizeof(C.c_int))


class _Control(C.Structure):
    _fields_ = [("id", C.c_uint), ("value", C.c_int)]


assert C.sizeof(_Control) == 8, "v4l2_control layout"
VIDIOC_G_CTRL = _IOWR("V", 27, C.sizeof(_Control))
VIDIOC_S_CTRL = _IOWR("V", 28, C.sizeof(_Control))
# control ids as listed by v4l2-ctl on this camera (26 Nov 2026): exposure 0x00980911, analogue_gain 0x009e0903
CTRL_EXPOSURE = 0x00980911
CTRL_ANALOGUE_GAIN = 0x009e0903


def get_control(fd, ctrl_id):
    """Read one V4L2 control value from an open device fd."""
    buf = bytearray(C.sizeof(_Control))
    c = _Control.from_buffer(buf)
    c.id = ctrl_id
    fcntl.ioctl(fd, VIDIOC_G_CTRL, buf)
    return int(c.value)


def set_control(fd, ctrl_id, value):
    """Write one V4L2 control value. The driver clamps or refuses out-of-range values (checked by the caller)."""
    buf = bytearray(C.sizeof(_Control))
    c = _Control.from_buffer(buf)
    c.id = ctrl_id
    c.value = int(value)
    fcntl.ioctl(fd, VIDIOC_S_CTRL, buf)
    return int(c.value)


class V4L2Mono:
    def __init__(self, device, width, height, fourcc="GREY", nbuf=8):
        self.w, self.h = width, height
        self.fd = os.open(device, os.O_RDWR)
        self.maps, self.bufs = [], []
        try:
            f = bytearray(C.sizeof(_Format))
            fm = _Format.from_buffer(f)
            fm.type = V4L2_BUF_TYPE_VIDEO_CAPTURE
            fm.fmt.pix.width, fm.fmt.pix.height = width, height
            fm.fmt.pix.pixelformat = int.from_bytes(fourcc.encode("ascii"), "little")
            fm.fmt.pix.field = 1          # V4L2_FIELD_NONE
            fcntl.ioctl(self.fd, VIDIOC_S_FMT, f)
            got = fm.fmt.pix
            if (got.width, got.height) != (width, height) or got.pixelformat != int.from_bytes(fourcc.encode(), "little"):
                raise RuntimeError(f"driver gave {got.width}x{got.height} fourcc {got.pixelformat:#x}, wanted {width}x{height} {fourcc}")
            if got.sizeimage != width * height:
                raise RuntimeError(f"sizeimage {got.sizeimage} != {width * height}")
            r = bytearray(C.sizeof(_ReqBuffers))
            rq = _ReqBuffers.from_buffer(r)
            rq.count, rq.type, rq.memory = nbuf, V4L2_BUF_TYPE_VIDEO_CAPTURE, V4L2_MEMORY_MMAP
            fcntl.ioctl(self.fd, VIDIOC_REQBUFS, r)
            self.n = rq.count
            for i in range(self.n):
                b = bytearray(C.sizeof(_Buffer))
                bb = _Buffer.from_buffer(b)
                bb.index, bb.type, bb.memory = i, V4L2_BUF_TYPE_VIDEO_CAPTURE, V4L2_MEMORY_MMAP
                fcntl.ioctl(self.fd, VIDIOC_QUERYBUF, b)
                self.maps.append(mmap.mmap(self.fd, bb.length, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE,
                                           offset=bb.m.offset))
                self.bufs.append(b)
            for i in range(self.n):
                self._qbuf(i)
            fcntl.ioctl(self.fd, VIDIOC_STREAMON, C.c_int(V4L2_BUF_TYPE_VIDEO_CAPTURE))
        except Exception:
            self.close()
            raise
        self.last_seq = None

    def _qbuf(self, i):
        b = bytearray(C.sizeof(_Buffer))
        bb = _Buffer.from_buffer(b)
        bb.index, bb.type, bb.memory = i, V4L2_BUF_TYPE_VIDEO_CAPTURE, V4L2_MEMORY_MMAP
        fcntl.ioctl(self.fd, VIDIOC_QBUF, b)

    def read(self):
        b = bytearray(C.sizeof(_Buffer))
        bb = _Buffer.from_buffer(b)
        bb.type, bb.memory = V4L2_BUF_TYPE_VIDEO_CAPTURE, V4L2_MEMORY_MMAP
        fcntl.ioctl(self.fd, VIDIOC_DQBUF, b)
        recv = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        i = bb.index
        if (bb.flags & V4L2_BUF_FLAG_TIMESTAMP_MASK) != V4L2_BUF_FLAG_TIMESTAMP_MONOTONIC:
            raise RuntimeError(f"buffer timestamp is not CLOCK_MONOTONIC (flags {bb.flags:#x})")
        ts_ns = bb.timestamp.tv_sec * 1_000_000_000 + bb.timestamp.tv_usec * 1000
        frame = np.frombuffer(self.maps[i], dtype=np.uint8, count=self.w * self.h).reshape(self.h, self.w).copy()
        self.last_seq = bb.sequence
        self._qbuf(i)
        return frame, ts_ns, recv

    def close(self):
        try:
            if getattr(self, "fd", None) is not None and self.maps:
                fcntl.ioctl(self.fd, VIDIOC_STREAMOFF, C.c_int(V4L2_BUF_TYPE_VIDEO_CAPTURE))
        except OSError:
            pass
        for m in self.maps:
            m.close()
        self.maps = []
        if getattr(self, "fd", None) is not None:
            os.close(self.fd)
            self.fd = None
