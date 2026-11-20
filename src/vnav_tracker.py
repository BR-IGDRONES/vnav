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
STATIC_DOMINANT_PX = 1.5   # dominant image motion (px over 2 steps) above which static tracks are suspect
STATIC_TRACK_PX = 0.5      # a track moving less than this over 2 steps is 'static in the image'
CONSISTENCY_PX = 1.5       # tracks disagreeing with the frame similarity model by more than this are removed. 1.5 px: live page unchanged (96% GOOD); occlusion fake tracks mostly removed (130 -> 14 events). 1.0 px removes all but 1 but drops live GOOD to 80%. Operator decision needed.
CONTAMINATION_MIN_TRACKS = 5  # and at least this many removed (avoids flagging small pools)
CONTAMINATION_FLAG = 0.03  # share of tracks removed as static above which the step is LOW_TEXTURE
PERSIST_STEPS = 3       # a track counts toward the health flag only after surviving this many steps
DETECT_CELL = 12        # px: detection keeps the strongest pixel per 12x12 cell (spacing >= 12 px)
MAX_TRACK_AGE_MIN = 8   # steps
MAX_TRACK_AGE = 15      # steps (0.5 s at 30 Hz). Bounds accumulated drift: synthetic rotation 2 deg/step, median error 1.7 px at no limit -> 0.5 px


class FeatureTracker:
    """Per-track age limits are drawn from [MAX_TRACK_AGE_MIN, MAX_TRACK_AGE] so that retirements
    are spread over time (a single shared limit empties the pool in one step)."""
    def __init__(self, max_corners=300, redetect_below=120, min_eig=MIN_EIG_ABS, max_age=MAX_TRACK_AGE,
                 max_age_min=MAX_TRACK_AGE_MIN, seed=0, static_mask=None):
        self.static_mask = static_mask   # uint8 image (tracking resolution), 1 = ignore, or None
        self.max_corners = max_corners
        self.redetect_below = redetect_below
        self.min_eig = min_eig
        self.max_age = max_age
        self.max_age_min = max_age_min
        self.rng = np.random.default_rng(seed)
        self.prev = None
        self.pts = None              # N x 1 x 2 float32, current positions
        self.tracks = []             # list of lists of (x, y)
        self.limits = []             # per-track age limit (steps)
        self.finished_lengths = []   # lifetimes of tracks that ended
        self.redetects = 0

    def _new_limits(self, n):
        return [int(x) for x in self.rng.integers(self.max_age_min, self.max_age + 1, size=n)]

    def _detect(self, gray, room, cell=DETECT_CELL):
        """Vectorised detection: the strongest pixel in each cell x cell block (absolute gate applied),
        then the strongest cells up to `room`. Spacing is at least `cell` px, with no Python loop."""
        if room <= 0:
            return None
        eig = cv2.cornerMinEigenVal(gray, 5)
        self.redetects += 1
        h, w = eig.shape
        hc, wc = h // cell, w // cell
        blk = eig[:hc * cell, :wc * cell].reshape(hc, cell, wc, cell).transpose(0, 2, 1, 3).reshape(hc, wc, cell * cell)
        arg = blk.argmax(axis=2)
        val = np.take_along_axis(blk, arg[..., None], axis=2)[..., 0]
        ok = val >= self.min_eig
        if self.static_mask is not None:       # known airframe parts: never detect inside them
            ok &= self.static_mask[(np.arange(hc) * cell)[:, None] + cell // 2, (np.arange(wc) * cell)[None, :] + cell // 2] == 0
        if not ok.any():
            return None
        cy, cx = np.nonzero(ok)
        strength = val[cy, cx]
        order = np.argsort(-strength)[:room]
        a = arg[cy[order], cx[order]]
        xs = cx[order] * cell + (a % cell)
        ys = cy[order] * cell + (a // cell)
        return np.stack([xs, ys], axis=1).astype(np.float32).reshape(-1, 1, 2)

    def update(self, gray):
        t = {}
        T0 = time.perf_counter()
        res = {"n_prev": 0, "fb_kept": 0, "lk_ok": 0, "inliers": 0, "inlier_ratio": None,
               "residual_px": None, "new": 0}
        if self.prev is None:
            t0 = time.perf_counter()
            fresh = self._detect(gray, self.max_corners)
            self.pts = fresh
            self.tracks = [[tuple(p[0])] for p in fresh] if fresh is not None else []
            self.limits = self._new_limits(len(self.tracks))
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
                alive = set(keep.tolist())
                for i in range(n_prev):
                    if i not in alive:
                        self.finished_lengths.append(len(self.tracks[i]))
                new_tracks = [self.tracks[i] + [tuple(nxt2[i])] for i in keep]
                new_limits = [self.limits[i] for i in keep]
                self.pts = dst.reshape(-1, 1, 2).astype(np.float32)
                # static-in-image check: when the dominant motion is clearly non-zero, tracks that stay
                # put over 2 steps are not on the scene (airframe part, lens dirt, occluder edge)
                stat_idx = set()
                long_i = [i for i, tr in enumerate(new_tracks) if len(tr) >= 3]
                if long_i:
                    d2 = np.array([np.hypot(new_tracks[i][-1][0] - new_tracks[i][-3][0],
                                            new_tracks[i][-1][1] - new_tracks[i][-3][1]) for i in long_i])
                    dom = float(np.median(d2))
                    res["dominant_px_2steps"] = round(dom, 3)
                    if dom >= STATIC_DOMINANT_PX:
                        stat_idx = {i for i, dd in zip(long_i, d2) if dd < STATIC_TRACK_PX}
                if self.static_mask is not None:
                    for i in range(len(new_tracks)):
                        x, y = int(new_tracks[i][-1][0]), int(new_tracks[i][-1][1])
                        if 0 <= y < self.static_mask.shape[0] and 0 <= x < self.static_mask.shape[1] and self.static_mask[y, x]:
                            stat_idx.add(i)
                res["static_removed"] = len(stat_idx)
                res["static_share"] = (len(stat_idx) / n_prev) if n_prev else 0.0   # static part only; consistency added below
                if stat_idx:
                    keep_s = [i for i in range(len(new_tracks)) if i not in stat_idx]
                    self.finished_lengths += [len(new_tracks[i]) for i in stat_idx]
                    new_tracks = [new_tracks[i] for i in keep_s]
                    new_limits = [new_limits[i] for i in keep_s]
                    dst = dst[keep_s]; src = src[keep_s]
                # consistency check: tracks that disagree with the frame's similarity motion (edges that slide)
                res["consistency_removed"] = 0
                if len(src) >= 8:
                    Ac, _ = cv2.estimateAffinePartial2D(src.astype(np.float32), dst.astype(np.float32),
                                                        method=cv2.RANSAC, ransacReprojThreshold=2.0)
                    if Ac is not None:
                        pred = src @ Ac[:, :2].T + Ac[:, 2]
                        resid = np.linalg.norm(pred - dst, axis=1)
                        bad = np.nonzero(resid > CONSISTENCY_PX)[0]
                        if len(bad):
                            bad_set = set(bad.tolist())
                            keep_c = [i for i in range(len(new_tracks)) if i not in bad_set]
                            self.finished_lengths += [len(new_tracks[i]) for i in bad.tolist()]
                            new_tracks = [new_tracks[i] for i in keep_c]
                            new_limits = [new_limits[i] for i in keep_c]
                            dst = dst[keep_c]; src = src[keep_c]
                            self.pts = dst.reshape(-1, 1, 2).astype(np.float32)
                            res["consistency_removed"] = int(len(bad))
                    self.pts = dst.reshape(-1, 1, 2).astype(np.float32)
                # per-track age limit: retire tracks older than their own limit
                kept_t, kept_l, kept_p = [], [], []
                for k, (tr, lim) in enumerate(zip(new_tracks, new_limits)):
                    if len(tr) > lim:
                        self.finished_lengths.append(len(tr))
                    else:
                        kept_t.append(tr); kept_l.append(lim); kept_p.append(k)
                self.tracks = kept_t; self.limits = kept_l
                self.pts = self.pts[kept_p] if kept_p else np.empty((0, 1, 2), np.float32)
                t["fb_ms"] = (time.perf_counter() - t0) * 1e3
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
                self.tracks = []; self.limits = []
            if self.pts is None or len(self.pts) < self.redetect_below:
                t0 = time.perf_counter()
                room = self.max_corners - (0 if self.pts is None else len(self.pts))
                fresh = self._detect(gray, room)
                if fresh is not None and len(fresh):
                    base = self.pts if self.pts is not None else np.empty((0, 1, 2), np.float32)
                    self.pts = np.vstack([base, fresh]).astype(np.float32)
                    self.tracks += [[tuple(p[0])] for p in fresh]
                    self.limits += self._new_limits(len(fresh))
                    res["new"] = len(fresh)
                t["detect_ms"] = (time.perf_counter() - t0) * 1e3
        self.prev = gray
        n_tr = 0 if self.pts is None else len(self.pts)
        n_persist = sum(1 for tr in self.tracks if len(tr) >= PERSIST_STEPS)
        res["tracked"] = n_tr
        res["persistent"] = n_persist
        res["fb_share"] = (res["fb_kept"] / res["n_prev"]) if res["n_prev"] else None
        res["flag"] = health_flag(n_persist, res["inlier_ratio"], res["fb_share"])
        contam = (res.get("static_removed", 0) + res.get("consistency_removed", 0)) / max(1, res["n_prev"])
        res["contamination_share"] = round(contam, 4)
        removed_n = res.get("static_removed", 0) + res.get("consistency_removed", 0)
        if contam > CONTAMINATION_FLAG and removed_n >= CONTAMINATION_MIN_TRACKS and res["flag"] == "GOOD":
            res["flag"] = "LOW_TEXTURE"; res["reason"] = "tracks removed: static-in-image or inconsistent with motion"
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
