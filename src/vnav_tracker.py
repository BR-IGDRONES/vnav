"""
Feature tracker shared by live runs, replay and tests (identical code path).

Detect : Shi-Tomasi corners, then an ABSOLUTE strength gate (min eigenvalue >= MIN_EIG_ABS),
         so a plain surface gives few or no features (relative thresholds always find something).
Track  : pyramidal Lucas-Kanade, forward; then backward check (forward-backward error <= FB_PX).
Check  : RANSAC homography over the surviving tracks (planar-scene consistency).
Health : GOOD / LOW_TEXTURE / LOST per frame, from counts and quality.

Thresholds marked (provisional) are set from measurements on this camera (see status.md 5F)
and must be re-checked with the test set.
"""
import queue, threading, time
import cv2
import numpy as np

LK = dict(winSize=(21, 21), maxLevel=3,
          criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
MIN_EIG_ABS = 0.004      # (provisional) absolute min-eigenvalue gate, normalised units. Flat wall max ~0.0017
FB_PX = 1.0              # forward-backward error limit, px
RANSAC_PX = 3.0          # homography inlier threshold, px
GOOD_MIN_TRACKS = 60     # (provisional) GOOD needs at least this many tracks
LOST_MAX_TRACKS = 15     # (provisional) fewer than this = LOST
GOOD_MIN_INLIER = 0.6    # (provisional)
GOOD_MIN_FB = 0.6        # (provisional) share of tracks surviving forward-backward


class FeatureTracker:
    def __init__(self, max_corners=300, redetect_below=120, min_eig=MIN_EIG_ABS):
        self.max_corners = max_corners
        self.redetect_below = redetect_below
        self.min_eig = min_eig
        self.prev = None
        self.pts = None              # N x 1 x 2 float32, current positions
        self.tracks = []             # list of lists of (x, y)
        self.finished_lengths = []   # lifetimes of tracks that ended
        self.redetects = 0

    def _detect(self, gray, room):
        """One eigenvalue pass, absolute gate, local-maximum suppression, then strongest-first
        selection with a minimum spacing of 8 px."""
        if room <= 0:
            return None
        eig = cv2.cornerMinEigenVal(gray, 5)
        cand = (eig >= self.min_eig) & (eig >= cv2.dilate(eig, np.ones((7, 7), np.uint8)))
        ys, xs = np.nonzero(cand)
        self.redetects += 1
        if len(xs) == 0:
            return None
        strength = eig[ys, xs]
        order = np.argsort(-strength)[:3000]          # cap the candidate list
        occupied = np.zeros(gray.shape, np.uint8)
        chosen = []
        for k in order:
            x, y = int(xs[k]), int(ys[k])
            if occupied[y, x]:
                continue
            chosen.append((x, y))
            if len(chosen) >= room:
                break
            cv2.circle(occupied, (x, y), 8, 1, -1)   # minimum spacing 8 px
        if not chosen:
            return None
        return np.array(chosen, np.float32).reshape(-1, 1, 2)

    def update(self, gray):
        t = {}
        T0 = time.perf_counter()
        res = {"n_prev": 0, "fb_kept": 0, "lk_ok": 0, "inliers": 0, "inlier_ratio": None,
               "residual_px": None, "new": 0}
        if self.prev is None:
            t0 = time.perf_counter()
            self.pts = self._detect(gray, self.max_corners)
            self.tracks = [[tuple(p[0])] for p in self.pts] if self.pts is not None else []
            t["detect_ms"] = (time.perf_counter() - t0) * 1e3
        else:
            n_prev = 0 if self.pts is None else len(self.pts)
            res["n_prev"] = n_prev
            if n_prev > 0:
                t0 = time.perf_counter()
                nxt, st, _ = cv2.calcOpticalFlowPyrLK(self.prev, gray, self.pts, None, **LK)
                t["lk_ms"] = (time.perf_counter() - t0) * 1e3
                t0 = time.perf_counter()
                back, st2, _ = cv2.calcOpticalFlowPyrLK(gray, self.prev, nxt, None, **LK)
                fb_err = np.linalg.norm(back.reshape(-1, 2) - self.pts.reshape(-1, 2), axis=1)
                st = st.reshape(-1).astype(bool) & st2.reshape(-1).astype(bool)
                nxt2 = nxt.reshape(-1, 2)
                inb = (nxt2[:, 0] >= 0) & (nxt2[:, 0] < gray.shape[1]) & (nxt2[:, 1] >= 0) & (nxt2[:, 1] < gray.shape[0])
                keep = np.nonzero(st & (fb_err <= FB_PX) & inb)[0]
                res["lk_ok"] = int(st.sum())
                res["fb_kept"] = int(len(keep))
                src = self.pts.reshape(-1, 2)[keep]
                dst = nxt2[keep]
                # lifetimes of tracks that die here
                alive = set(keep.tolist())
                for i in range(n_prev):
                    if i not in alive:
                        self.finished_lengths.append(len(self.tracks[i]))
                self.tracks = [self.tracks[i] + [tuple(nxt2[i])] for i in keep]
                self.pts = dst.reshape(-1, 1, 2).astype(np.float32)
                t["fb_ms"] = (time.perf_counter() - t0) * 1e3
                # geometric consistency (planar scene)
                if len(keep) >= 8:
                    t0 = time.perf_counter()
                    H, mask = cv2.findHomography(src.astype(np.float32), dst.astype(np.float32), cv2.RANSAC, RANSAC_PX)
                    if H is not None and mask is not None:
                        m = mask.reshape(-1).astype(bool)
                        res["inliers"] = int(m.sum())
                        res["inlier_ratio"] = float(m.mean())
                        proj = cv2.perspectiveTransform(src[m].reshape(-1, 1, 2).astype(np.float32), H).reshape(-1, 2)
                        res["residual_px"] = float(np.median(np.linalg.norm(proj - dst[m], axis=1))) if m.any() else None
                    t["ransac_ms"] = (time.perf_counter() - t0) * 1e3
            else:
                self.tracks = []
            # top up when the track count falls
            if self.pts is None or len(self.pts) < self.redetect_below:
                t0 = time.perf_counter()
                room = self.max_corners - (0 if self.pts is None else len(self.pts))
                fresh = self._detect(gray, room)
                if fresh is not None and len(fresh):
                    base = self.pts if self.pts is not None else np.empty((0, 1, 2), np.float32)
                    self.pts = np.vstack([base, fresh]).astype(np.float32)
                    self.tracks += [[tuple(p[0])] for p in fresh]
                    res["new"] = len(fresh)
                t["detect_ms"] = (time.perf_counter() - t0) * 1e3
        self.prev = gray
        n_tr = 0 if self.pts is None else len(self.pts)
        res["tracked"] = n_tr
        res["fb_share"] = (res["fb_kept"] / res["n_prev"]) if res["n_prev"] else None
        res["flag"] = health_flag(n_tr, res["inlier_ratio"], res["fb_share"])
        t["total_ms"] = (time.perf_counter() - T0) * 1e3
        res["timing"] = t
        return res

    def lifetimes(self):
        return list(self.finished_lengths)


def health_flag(n_tracked, inlier_ratio, fb_share):
    if n_tracked < LOST_MAX_TRACKS:
        return "LOST"
    if n_tracked < GOOD_MIN_TRACKS:
        return "LOW_TEXTURE"
    if (inlier_ratio is not None and inlier_ratio < GOOD_MIN_INLIER) or (fb_share is not None and fb_share < GOOD_MIN_FB):
        return "LOW_TEXTURE"
    return "GOOD"


def draw(gray, tracks, caption, flag=None):
    vis = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    for t in tracks:
        if len(t) >= 2:
            for p0, p1 in zip(t[:-1], t[1:]):
                cv2.line(vis, (int(p0[0]), int(p0[1])), (int(p1[0]), int(p1[1])), (0, 200, 255), 1)
        cv2.circle(vis, (int(t[-1][0]), int(t[-1][1])), 3, (0, 255, 0), -1)
    colour = {"GOOD": (0, 255, 0), "LOW_TEXTURE": (0, 200, 255), "LOST": (0, 0, 255)}.get(flag, (255, 255, 255))
    for k, line in enumerate(caption):
        cv2.putText(vis, line, (10, 28 + 26 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    colour if k == 0 else (255, 255, 255), 2)
    return vis


class StillWriter:
    """Background JPEG writer. Drops (and counts) a still rather than blocking tracking."""
    def __init__(self, maxsize=2):
        self.q = queue.Queue(maxsize=maxsize)
        self.dropped = 0; self.written = 0
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()

    def submit(self, gray, tracks, caption, flag, path):
        try:
            self.q.put_nowait((gray.copy(), [list(t) for t in tracks], list(caption), flag, path))
        except queue.Full:
            self.dropped += 1

    def _run(self):
        while True:
            item = self.q.get()
            if item is None:
                break
            gray, tracks, caption, flag, path = item
            cv2.imwrite(path, draw(gray, tracks, caption, flag))
            self.written += 1

    def close(self):
        self.q.put(None)
        self.th.join()


def result_digest(i, res, tracks):
    """Canonical per-frame digest used to compare live and replay outputs."""
    import hashlib
    h = hashlib.sha256()
    ends = np.array([t[-1] for t in tracks], dtype=np.float64).round(3) if tracks else np.zeros((0, 2))
    h.update(np.int64(i).tobytes()); h.update(ends.tobytes())
    h.update(str(res["flag"]).encode()); h.update(np.int64(res["tracked"]).tobytes())
    return h.hexdigest()
