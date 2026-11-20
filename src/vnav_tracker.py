"""
Feature tracker shared by live runs and replay, so both run identical code.
Detect: Shi-Tomasi corners (goodFeaturesToTrack). Track: pyramidal Lucas-Kanade.
Still images are written by a background thread, so disk writes never block tracking.
"""
import queue, threading, time
import cv2
import numpy as np

LK = dict(winSize=(21, 21), maxLevel=3,
          criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))


class FeatureTracker:
    def __init__(self, max_corners=300, redetect_below=120):
        self.max_corners = max_corners
        self.redetect_below = redetect_below
        self.prev = None
        self.pts = None          # N x 1 x 2 float32
        self.tracks = []         # list of lists of (x, y)
        self.redetects = 0

    def _detect(self, gray, room):
        fresh = cv2.goodFeaturesToTrack(gray, room, 0.01, 8)
        self.redetects += 1
        return fresh

    def update(self, gray):
        """Process one frame. Returns (tracks, dt_ms)."""
        t0 = time.perf_counter()
        if self.prev is None:
            self.pts = self._detect(gray, self.max_corners)
            self.tracks = [[tuple(p[0])] for p in self.pts] if self.pts is not None else []
        else:
            if self.pts is not None and len(self.pts) > 0:
                nxt, st, _ = cv2.calcOpticalFlowPyrLK(self.prev, gray, self.pts, None, **LK)
                st = st.reshape(-1); nxt = nxt.reshape(-1, 2)
                keep = [i for i in range(len(st))
                        if st[i] and 0 <= nxt[i][0] < gray.shape[1] and 0 <= nxt[i][1] < gray.shape[0]]
                self.tracks = [self.tracks[i] + [tuple(nxt[i])] for i in keep]
                self.pts = nxt[keep].reshape(-1, 1, 2).astype(np.float32)
            if self.pts is None or len(self.pts) < self.redetect_below:
                room = self.max_corners - (0 if self.pts is None else len(self.pts))
                fresh = self._detect(gray, self.max_corners) if room > 0 else None
                if fresh is not None and room > 0:
                    add = fresh[:room]
                    base = self.pts if self.pts is not None else np.empty((0, 1, 2), np.float32)
                    self.pts = np.vstack([base, add]).astype(np.float32)
                    self.tracks += [[tuple(p[0])] for p in add]
        self.prev = gray
        return self.tracks, (time.perf_counter() - t0) * 1e3


def draw(gray, tracks, text):
    vis = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    for t in tracks:
        if len(t) >= 2:
            for p0, p1 in zip(t[:-1], t[1:]):
                cv2.line(vis, (int(p0[0]), int(p0[1])), (int(p1[0]), int(p1[1])), (0, 200, 255), 1)
        cv2.circle(vis, (int(t[-1][0]), int(t[-1][1])), 3, (0, 255, 0), -1)
    cv2.putText(vis, text, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 2)
    return vis


class StillWriter:
    """Background JPEG writer. Drops a still (and counts it) rather than blocking tracking."""
    def __init__(self, maxsize=2):
        self.q = queue.Queue(maxsize=maxsize)
        self.dropped = 0
        self.written = 0
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()

    def submit(self, gray, tracks, text, path):
        try:
            self.q.put_nowait((gray.copy(), [list(t) for t in tracks], text, path))
        except queue.Full:
            self.dropped += 1

    def _run(self):
        while True:
            item = self.q.get()
            if item is None:
                break
            gray, tracks, text, path = item
            cv2.imwrite(path, draw(gray, tracks, text))
            self.written += 1

    def close(self):
        self.q.put(None)
        self.th.join()
