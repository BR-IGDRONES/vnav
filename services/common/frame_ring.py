"""Shared-memory frame ring (v2, Stage B). Pixel data never travels over ZeroMQ: the writer copies a frame into a slot,
and the reader gets a small doorbell message {seq, epoch, t_ns} over the bus, then reads the slot.

Slot layout: header (seq, t_ns, epoch, t_written, state) followed by the pixel bytes.
Staleness is judged from t_written (same host, same monotonic clock), never from t_ns: the capture time of a simulated
camera is simulation time, which is not the reader clock (measured: every frame read as STALE before this change). Every reader check is made on the header:
  - the slot must hold the requested sequence number, from the requested writer epoch, in STATE_COMMITTED;
  - the header is read again after the copy; a change means the writer overwrote the slot during the read (torn);
  - a slot already reused by a newer frame means this reader fell behind (OVERWRITTEN);
  - a frame older than stale_ns is reported STALE (never used as current);
  - a slot from another epoch means the writer restarted (EPOCH_CHANGED), and no frame is returned.
A frame that fails any check is NOT returned: read() returns (status, None). Nothing is silently used.

Writer restart: a new writer takes a new random epoch and restarts sequence numbers at 1. Readers that hold the old epoch
see EPOCH_CHANGED. Reader restart: a reader holds no state; it starts from the next doorbell.
Labels: the VPS uses this with the simulated camera; the Jetson camera driver writes the same layout (Jetson test pending).
"""
from __future__ import annotations

import os
import secrets
import struct
import time
from dataclasses import dataclass
from multiprocessing import shared_memory

import numpy as np

# seq, t_ns (source capture time, e.g. SITL seconds), epoch, t_written (this host CLOCK_MONOTONIC at write), state
HDR = struct.Struct("<QQQQI4x")
STATE_EMPTY, STATE_WRITING, STATE_COMMITTED = 0, 1, 2

OK = "OK"
NOT_READY = "NOT_READY"
OVERWRITTEN = "OVERWRITTEN"
TORN = "TORN"
STALE = "STALE"
EPOCH_CHANGED = "EPOCH_CHANGED"


def reason_for(status: str) -> str:
    """The health reason code (services/common/health.py REASONS) for a ring read status. A stale frame is STALE_INPUT; any
    other failed read means no usable frame (NO_INPUT). Ring statuses are not health codes, so they must not be passed through."""
    if status == OK:
        return "NONE"
    if status == STALE:
        return "STALE_INPUT"
    return "NO_INPUT"


@dataclass
class ReadResult:
    status: str
    image: np.ndarray | None
    seq: int
    t_ns: int
    epoch: int


class FrameRing:
    def __init__(self, name: str, slots: int, height: int, width: int, channels: int = 1):
        if slots < 2:
            raise ValueError("a frame ring needs at least 2 slots")
        self.name = name
        self.slots = slots
        self.shape = (height, width, channels)
        self.pixel_bytes = height * width * channels
        self.stride = HDR.size + self.pixel_bytes
        self.size = slots * self.stride
        self.shm: shared_memory.SharedMemory | None = None
        self.epoch = 0
        self.seq = 0
        self.writer = False

    # ---- lifecycle ----------------------------------------------------------------------------------
    def open_writer(self) -> None:
        """Create the ring if it does not exist, else attach. Always starts a new epoch."""
        try:
            self.shm = shared_memory.SharedMemory(name=self.name, create=True, size=self.size)
            for i in range(self.slots):
                HDR.pack_into(self.shm.buf, i * self.stride, 0, 0, 0, 0, STATE_EMPTY)
        except FileExistsError:
            self.shm = shared_memory.SharedMemory(name=self.name, create=False)
            self._untracked = _unregister_attached(self.shm)
            if self.shm.size < self.size:
                raise ValueError(f"ring {self.name} is smaller than the requested layout")
        self.writer = True
        self.epoch = secrets.randbits(62) | 1            # non-zero, new for every writer start
        self.seq = 0

    def open_reader(self) -> None:
        self.shm = shared_memory.SharedMemory(name=self.name, create=False)
        self._untracked = _unregister_attached(self.shm)
        self.writer = False

    def open_reader_wait(self, timeout_s: float = 60.0, poll_s: float = 0.5) -> None:
        """Services start in any order: wait for the producer's ring, up to timeout_s. Raises FileNotFoundError after."""
        import time as _t
        end = _t.monotonic() + timeout_s
        while True:
            try:
                self.open_reader()
                return
            except FileNotFoundError:
                if _t.monotonic() >= end:
                    raise
                _t.sleep(poll_s)

    def close(self, unlink: bool = False) -> None:
        if self.shm is not None:
            self.shm.close()
            if unlink and self.writer:
                try:
                    if getattr(self, "_untracked", False) and self.shm._name in _UNTRACKED:
                        from multiprocessing import resource_tracker
                        resource_tracker.register(self.shm._name, "shared_memory")   # balance the bookkeeping
                        _UNTRACKED.discard(self.shm._name)
                    self.shm.unlink()
                except FileNotFoundError:
                    pass
            self.shm = None

    # ---- writer -------------------------------------------------------------------------------------
    def write(self, image: np.ndarray, t_ns: int | None = None) -> tuple[int, int, int]:
        """Copy one frame into the next slot. Returns the doorbell (seq, epoch, t_ns)."""
        if not self.writer or self.shm is None:
            raise RuntimeError("write() on a reader")
        img = np.ascontiguousarray(image, dtype=np.uint8)
        if img.shape != self.shape:
            raise ValueError(f"frame shape {img.shape} does not match ring {self.shape}")
        self.seq += 1
        t = int(time.monotonic_ns() if t_ns is None else t_ns)
        off = (self.seq % self.slots) * self.stride
        buf = self.shm.buf
        HDR.pack_into(buf, off, self.seq, t, self.epoch, 0, STATE_WRITING)
        buf[off + HDR.size: off + self.stride] = img.tobytes()
        HDR.pack_into(buf, off, self.seq, t, self.epoch, time.monotonic_ns(), STATE_COMMITTED)
        return self.seq, self.epoch, t

    # ---- reader -------------------------------------------------------------------------------------
    def read(self, seq: int, epoch: int, now_ns: int | None = None, stale_ns: int = 500_000_000) -> ReadResult:
        if self.shm is None:
            raise RuntimeError("ring is not open")
        off = (seq % self.slots) * self.stride
        buf = self.shm.buf
        now = int(time.monotonic_ns() if now_ns is None else now_ns)

        def header():
            return HDR.unpack_from(buf, off)

        s, t, e, tw, st = header()
        if st == STATE_EMPTY:
            return ReadResult(NOT_READY, None, seq, t, e)
        if e != epoch:
            return ReadResult(EPOCH_CHANGED, None, seq, t, e)
        if s > seq:
            return ReadResult(OVERWRITTEN, None, seq, t, e)
        if s < seq or st != STATE_COMMITTED:
            return ReadResult(NOT_READY, None, seq, t, e)
        data = bytes(buf[off + HDR.size: off + self.stride])
        s2, t2, e2, tw2, st2 = header()
        if (s2, t2, e2, tw2, st2) != (s, t, e, tw, STATE_COMMITTED):
            return ReadResult(OVERWRITTEN if s2 > seq else TORN, None, seq, t, e)
        if now - tw > stale_ns:
            return ReadResult(STALE, None, seq, t, e)
        img = np.frombuffer(data, dtype=np.uint8).reshape(self.shape).copy()
        return ReadResult(OK, img, seq, t, e)

    def latest_doorbell(self) -> tuple[int, int, int] | None:
        """(seq, epoch, t_ns) of the newest committed slot, for a reader that has just started."""
        if self.shm is None:
            return None
        best = None
        for i in range(self.slots):
            s, t, e, _tw, st = HDR.unpack_from(self.shm.buf, i * self.stride)
            if st == STATE_COMMITTED and (best is None or s > best[0]):
                best = (s, e, t)
        return best


def _unregister_attached(shm) -> bool:
    """Python 3.12 registers EVERY SharedMemory with the resource tracker, and the tracker unlinks it when the process
    exits. An attached reader (or a writer restart) must not own the segment: that would destroy a live ring when one
    consumer exits. Only the creator keeps the registration (measured: a reader exit removed the ring)."""
    if shm._name in _UNTRACKED:
        return True                         # already removed from the tracker in this process
    try:
        from multiprocessing import resource_tracker
        resource_tracker.unregister(shm._name, "shared_memory")
        _UNTRACKED.add(shm._name)
        return True
    except Exception:  # noqa: BLE001  (not all platforms register; nothing to undo then)
        return False


_UNTRACKED: set = set()


def default_name(role: str) -> str:
    """Ring name per role and run; the run id comes from VNAV_RUN_ID so two runs never share memory."""
    return f"vnav-{os.environ.get('VNAV_RUN_ID', 'local')}-{role}"
