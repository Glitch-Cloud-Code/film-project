"""Follow printed tag cubes through a clip. Runs outside Blender, because it
needs OpenCV: Film Kit starts it with a normal Python that has numpy and
opencv-python. It never changes the user's corrections: it reads cubes.json
and writes its own answer file.

    python cube_follow.py JOB.json

JOB: task (read, follow, redo, fit), folder (grey pictures, tags.json) and
what the task needs, see the functions run_*. Progress lines on stdout:
"P fraction text".
"""

import json
import multiprocessing as mp
import multiprocessing.connection
import os
import sys
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cube_math as cm  # noqa: E402

GOOD, LEAST, GAP = 0.8, 0.45, 10
SAMPLES = 26            # print samples along one side of the cube
CHANCE = 0.45           # a side that is not there can fit this well
CLOSE = 40.0            # mm: two cubes cannot be nearer than this


def tell(fraction, text):
    print(f"P {fraction:.4f} {text}", flush=True)


def grey_file(folder, frame):
    return os.path.join(folder, "grey", f"{frame:04d}.jpg")


# ---------------------------------------------------------------- reading

def source_frames(job):
    """Yields the frames of the footage as BGR pictures."""
    if job.get("files"):
        for path in job["files"]:
            data = np.fromfile(path, np.uint8)      # any letters in the path
            yield cv2.imdecode(data, cv2.IMREAD_COLOR)
        return
    movie = cv2.VideoCapture(job["movie"])
    while True:
        ok, frame = movie.read()
        if not ok:
            return
        yield frame


def tag_finder():
    a = cv2.aruco
    p = a.DetectorParameters()
    p.cornerRefinementMethod = a.CORNER_REFINE_APRILTAG
    p.cornerRefinementWinSize = 5
    p.cornerRefinementMaxIterations = 30
    p.cornerRefinementMinAccuracy = 0.01
    return a.ArucoDetector(
        a.getPredefinedDictionary(a.DICT_APRILTAG_36H11), p)


def read_one(folder, frame, img, squeeze, width):
    w = int(round(img.shape[1] * squeeze))
    size = min(1.0, width / w)
    w, h = int(round(w * size / 2)) * 2, int(round(img.shape[0] * size / 2)) * 2
    if (h, w) != img.shape[:2]:
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ok, data = cv2.imencode(".jpg", grey, [cv2.IMWRITE_JPEG_QUALITY, 95])
    data.tofile(grey_file(folder, frame))
    known = {v[0] for v in cm.SIDES.values()}
    corners, ids, _ = tag_finder().detectMarkers(grey)
    tags = []
    for c, tag in zip(corners, [] if ids is None else np.ravel(ids)):
        if int(tag) not in known:
            continue
        c = np.asarray(c, float).reshape(4, 2)
        m, paper = c.mean(0), []
        for x, y in m + (c - m) * 1.1:      # the light edge around the tag
            x, y = int(np.clip(x, 2, w - 3)), int(np.clip(y, 2, h - 3))
            paper.append(img[y - 2:y + 3, x - 2:x + 3].reshape(-1, 3).mean(0))
        paper = np.median(paper, 0)
        colour = float((paper.max() - paper.min()) / max(paper.max(), 1))
        tags.append(dict(tag=int(tag), corners=c.tolist(), colour=colour))
    return tags, w, h


def run_read(job):
    """movie or files, frames, squeeze, key -> grey pictures and tags.json"""
    folder, n = job["folder"], job["frames"]
    os.makedirs(os.path.join(folder, "grey"), exist_ok=True)
    tags, size = [], None
    with ThreadPoolExecutor(4) as pool:
        waiting = []

        def take():
            nonlocal size
            found, w, h = waiting.pop(0).result()
            tags.append(found)
            size = (w, h)
            tell(len(tags) / n, "reading the footage at full size")

        for i, img in enumerate(source_frames(job)):
            if i >= n:
                break
            waiting.append(pool.submit(read_one, folder, i + 1, img,
                                       job["squeeze"], 3840))
            if len(waiting) >= 8:
                take()
        while waiting:
            take()
    if not tags:
        raise RuntimeError("the footage cannot be read")
    with open(os.path.join(folder, "tags.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(key=job["key"], width=size[0], height=size[1],
                       frames=len(tags), tags=tags), fh)
    return dict(frames=len(tags), width=size[0], height=size[1])


# ---------------------------------------------------------------- matching

class Footage:
    """Grey pictures, and blurred pieces of them with their slopes."""

    def __init__(self, folder, view, memory=3e9):
        self.folder, self.view = folder, view
        self.whole, self.pieces = OrderedDict(), OrderedDict()
        self.keep = max(4, int(memory / (view.w * view.h)))

    def grey(self, i):
        if i not in self.whole:
            data = np.fromfile(grey_file(self.folder, i + 1), np.uint8)
            self.whole[i] = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
            if len(self.whole) > self.keep:
                self.whole.popitem(last=False)
        return self.whole[i]

    def piece(self, i, s, x, y, size):
        w, h = self.view.w, self.view.h
        R = 448 if size < 600 else 960
        x0 = int(np.clip(round(x / 128) * 128 - R, 0, max(0, w - 2 * R)))
        y0 = int(np.clip(round(y / 128) * 128 - R, 0, max(0, h - 2 * R)))
        key = (i, s, x0, y0, R)
        if key not in self.pieces:
            im = cv2.GaussianBlur(
                self.grey(i)[y0:y0 + 2 * R, x0:x0 + 2 * R], (0, 0), s
            ).astype(np.float32)
            self.pieces[key] = (
                im, cv2.Sobel(im, cv2.CV_32F, 1, 0, ksize=3) / 8,
                cv2.Sobel(im, cv2.CV_32F, 0, 1, ksize=3) / 8, x0, y0)
            if len(self.pieces) > 60:
                self.pieces.popitem(last=False)
        return self.pieces[key]


def prints():
    """Sample points of each side, its direction, and light and dark there."""
    g = (np.arange(SAMPLES) + 0.5) / SAMPLES * cm.FACE
    A, B = (v.reshape(-1, 1) for v in np.meshgrid(g, g))
    book = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
    P, N, L = [], [], []
    for name, (tag, start, right, down) in cm.SIDES.items():
        P.append(np.array(start, float) + A * np.array(right, float)
                 + B * np.array(down, float))
        N.append(cm.side_normal(name))
        m = np.ones((10, 10))
        m[1:9, 1:9] = cv2.aruco.generateImageMarker(
            book, tag, 8, borderBits=1) > 128
        big = cv2.GaussianBlur(np.kron(m, np.ones((26, 26))), (0, 0), 7)
        L.append(cv2.resize(big, (SAMPLES, SAMPLES),
                            interpolation=cv2.INTER_AREA).ravel() * 2 - 1)
    return np.array(P), np.array(N), np.array(L)


def sample(im, u, v):
    return cv2.remap(im, u[None], v[None], cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REPLICATE)[0].astype(float)


class Matcher:
    """Compares the whole print of the cube with the picture."""

    def __init__(self, footage, others):
        """others: tracks of the other cubes, which may cover this one"""
        self.footage, self.view = footage, footage.view
        self.P, self.N, self.L = prints()
        self.others = others
        self._hide = {}

    def cover(self, i):
        """Outlines of the other cubes in frame i: [(small mask, depth)]"""
        if i not in self._hide:
            self._hide[i] = []
            for track in self.others:
                e = track[i] if i < len(track) else None
                pose = cm.pose_of(e)
                if pose is None or (e["kind"] == "auto" and e["q"] < 0.6):
                    continue
                m = np.zeros((self.view.h // 4, self.view.w // 4), np.uint8)
                hull = cv2.convexHull(self.view.corners(pose)
                                      .astype(np.float32)) / 4
                cv2.fillConvexPoly(m, hull.astype(int), 1)
                self._hide[i].append((cv2.dilate(m, np.ones((5, 5))) > 0,
                                      pose[1][2]))
        return self._hide[i]

    def taken(self, i, pose):
        """Is this really one of the other cubes?"""
        for track in self.others:
            e = track[i] if i < len(track) else None
            other = cm.pose_of(e)
            if (other is not None
                    and (e["kind"] == "hand"
                         or e["kind"] == "auto" and e["q"] > GOOD)
                    and np.linalg.norm(other[1] - pose[1]) < CLOSE):
                return True
        return False

    def terms(self, i, pose, s):
        """Normal equations for a better pose, and two scores of this one.
        q: how well the visible sides fit, 0-1. e: how much print is
        explained in total. q prefers a tilt that turns the second side
        away; e does not, so e decides between tilts."""
        R, T = pose
        f, (cx, cy), w, h = (self.view.f, self.view.c, self.view.w,
                             self.view.h)
        JJ, Jr, fits, area = np.zeros((6, 6)), np.zeros(6), [], 0.0
        if not 100 < T[2] < 6000:
            return JJ, Jr, 0.0, 0.0
        im, gx, gy, x0, y0 = self.footage.piece(
            i, s, f * T[0] / T[2] + cx, f * T[1] / T[2] + cy,
            f * cm.FACE * 1.7 / T[2])
        for P, n, light in zip(self.P, self.N, self.L):
            X = P @ R.T + T
            m = X.mean(0)
            q = -(R @ n) @ m / np.linalg.norm(m)
            if q < 0.15:
                continue
            u = f * X[:, 0] / X[:, 2] + cx
            v = f * X[:, 1] / X[:, 2] + cy
            ok = (u > 2) & (u < w - 3) & (v > 2) & (v < h - 3)
            for mask, depth in self.cover(i):
                if m[2] > depth:
                    ok &= ~mask[
                        np.clip(v / 4, 0, mask.shape[0] - 1).astype(int),
                        np.clip(u / 4, 0, mask.shape[1] - 1).astype(int)]
            part = ok.mean()
            if part < 0.2:
                continue
            area += q * part
            X, t = X[ok], light[ok]
            u = (u[ok] - x0).astype(np.float32)
            v = (v[ok] - y0).astype(np.float32)
            I = sample(im, u, v)
            k = np.ones(len(I))
            for _ in range(4):      # brightness and contrast, without fingers
                W = k * k
                total = W.sum()
                mt, mi = (W @ t) / total, (W @ I) / total
                gain = (W @ ((t - mt) * (I - mi))) / max(W @ (t - mt) ** 2,
                                                         1e-9)
                r = I - mi - gain * (t - mt)
                noise = max(3, 1.48 * np.median(np.abs(r)))
                k = 1 / (1 + (r / (1.5 * noise)) ** 2)
            if gain < 4:
                continue
            W = k * k
            Gx, Gy, z = sample(gx, u, v), sample(gy, u, v), X[:, 2]
            d = np.stack([Gx * f / z, Gy * f / z,
                          -(Gx * X[:, 0] + Gy * X[:, 1]) * f / z ** 2], 1)
            a = X - T
            J = np.stack([a[:, 1] * d[:, 2] - a[:, 2] * d[:, 1],
                          a[:, 2] * d[:, 0] - a[:, 0] * d[:, 2],
                          a[:, 0] * d[:, 1] - a[:, 1] * d[:, 0],
                          d[:, 0], d[:, 1], d[:, 2]], 1)
            J -= (W @ J) / W.sum()
            g = (W / (noise * noise) / 12)[:, None]     # samples overlap
            JJ += (J * g).T @ J
            Jr += (J * g).T @ r
            total = k.sum()
            a, b = I - (k @ I) / total, t - (k @ t) / total
            fits.append((q * part, (k @ (a * b))
                         / np.sqrt((k @ a ** 2) * (k @ b ** 2) + 1e-9)
                         * min(1, k.mean() / 0.5)))
        fits.sort(reverse=True)
        num = sum(w * c for w, c in fits)
        # a narrow side easily fits a little by chance: only a clear fit counts
        e = sum(w * (c if k == 0 else max(0, c - CHANCE) / (1 - CHANCE))
                for k, (w, c) in enumerate(fits))
        return JJ, Jr, num / area if area > 0.1 else 0.0, e

    def align(self, i, pose, steps=((9, 5), (4, 5), (1.6, 5))):
        """Move the pose onto the print. Returns (R, T, q, e)."""
        R, T = pose[:2]
        for s, turns in steps:
            for _ in range(turns):
                JJ, Jr, q, _ = self.terms(i, (R, T), s)
                if q == 0:
                    return R, T, 0.0, 0.0
                d = -np.linalg.solve(
                    JJ + np.diag(np.diag(JJ) * 1e-3 + 1e-6), Jr)
                a, b = np.linalg.norm(d[:3]), np.linalg.norm(d[3:])
                d *= min(1, 0.15 / max(a, 1e-9), 25 / max(b, 1e-9))
                R, T = cm.rot(d[:3]) @ R, T + d[3:]
                if a < 3e-4 and b < 0.05:
                    break
        return (R, T, *self.terms(i, (R, T), 1.6)[2:])

    def other_tilt_score(self, i, pose):
        """e of the other tilt, 0 if it ends in the same place."""
        sides = cm.visible_sides(pose, 0.15)
        if not sides:
            return 0.0
        alt = cm.other_tilt(self.view, pose, sides[0])
        if cm.distance(alt, pose)[1] < 6:
            return 0.0
        found = self.align(i, alt, ((4, 4), (1.6, 4)))
        return 0.0 if cm.distance(found, pose)[1] < 6 else found[3]


    def search(self, i, start):
        """Look around the expected place: shifts, then turns."""
        R, T = start[:2]
        z, f, tries = T[2], self.view.f, []
        for dx in range(-60, 61, 15):
            for dy in range(-60, 61, 15):
                T1 = T + np.array([dx * z / f, dy * z / f, 0])
                tries.append((self.terms(i, (R, T1), 9)[2], T1))
        tries.sort(key=lambda p: -p[0])
        for _, T1 in tries[:2]:
            for turn in ((0, 0, 0), (0, .25, 0), (0, -.25, 0), (.25, 0, 0),
                         (-.25, 0, 0)):
                yield self.align(i, (cm.rot(turn) @ R, T1),
                                 ((9, 4), (4, 4), (1.6, 4)))

    def step(self, i, before, run):
        """The cube in frame i, coming from the frames next to it."""
        starts = [run]
        if before is not None:
            d, a = cm.distance(before, run)
            if d < 40 and a < 20:
                starts.append(cm.between(before, run, 2.0))
        return max((self.align(i, s) for s in starts),
                   key=lambda q: q[2]), starts[-1]

    # The jobs below run in the helper processes, see Crew.

    def job_tags(self, i, tags):
        """Poses from the tags that could be read in frame i."""
        names, out = {v[0]: k for k, v in cm.SIDES.items()}, []
        for tag in tags:
            quad = tag_to_side(np.array(tag["corners"]))
            for pose, _ in cm.from_quad(self.view, quad, names[tag["tag"]]):
                out.append(self.align(i, pose, ((3, 6), (1.6, 5))))
        return out

    def job_chain(self, frames, before, run, wide):
        """Carry the cube through frames, one after the other."""
        out = []
        for i in frames:
            q, start = self.step(i, before, run)
            out.append((i, q))
            if wide and q[2] < GOOD:
                for r in self.search(i, start):
                    if r[2] > q[2] + 0.01:
                        out.append((i, r))
                        q = r
            if q[2] <= 0.5 or self.taken(i, q):
                break
            before, run = run, q
        return out

    def job_tilts(self, rows):
        """The other tilt of each pose."""
        out = []
        for i, pose in rows:
            sides = cm.visible_sides(pose, 0.15)
            out.append(self.align(i, cm.other_tilt(self.view, pose, sides[0]),
                                  ((4, 4), (1.6, 4))) if sides else None)
        return out

    def job_terms(self, rows, s):
        return [self.terms(i, pose, s) for i, pose in rows]

    def job_final(self, rows):
        out = []
        for i, pose in rows:
            q, e = self.terms(i, pose, 1.6)[2:]
            # above 0: the other tilt explains more of the picture
            alt = self.other_tilt_score(i, pose) - e if q > 0.4 else -1
            out.append((q, alt))
        return out

    def job_reach(self, track, start, step):
        """How far a correction changes things: up to the next frame fixed by
        the user, or to where the old result says the same as the new one."""
        i, last, agree = start + step, start, 0
        run, before = cm.pose_of(track[start]), None
        bad = {k for k, _ in cm.doubts(track)}
        while 0 <= i < len(track):
            e = track[i]
            if e and e["kind"] != "auto":
                break
            old = cm.pose_of(e)
            same = fine = old is not None and i not in bad
            if run is not None:     # lost: go on to the next good frames
                q = self.step(i, before, run)[0]
                if q[2] > 0.5:
                    before, run = run, q
                    d, a = cm.distance(q, old) if fine else (99, 99)
                    same = d < 5 and a < 4
                else:
                    run = before = None
            agree = agree + 1 if same else 0
            if agree == 3:
                break
            if not same:
                last = i
            i += step
        return last


# ---------------------------------------------------------------- crew

def _quit_with_parent():
    """Esc in Blender ends the main process; do not finish the work then."""
    mp.connection.wait([mp.parent_process().sentinel])
    os._exit(1)


def _worker(pipe, folder, view, memory):
    threading.Thread(target=_quit_with_parent, daemon=True).start()
    cv2.setNumThreads(1)
    footage, matcher = Footage(folder, view, memory), None
    while True:
        try:
            at, name, args = pipe.recv()
        except EOFError:        # Film Kit was stopped
            return
        try:
            if name == "cube":
                matcher, out = Matcher(footage, *args), None
            else:
                out = getattr(matcher, "job_" + name)(*args)
            pipe.send((at, True, out))
        except Exception as error:
            pipe.send((at, False, repr(error)))


class Crew:
    """A few processes that share the frames. Frames that lie together go to
    the same process, which keeps their pictures in memory."""

    def __init__(self, folder, view, frames):
        self.size = max(1, min(6, (os.cpu_count() or 4) - 2, frames))
        self.frames, self.pipes = frames, []
        for _ in range(self.size):
            here, there = mp.Pipe()
            mp.Process(target=_worker, daemon=True, args=(
                there, folder, view, 3e9 / self.size)).start()
            there.close()
            self.pipes.append(here)

    def home(self, i):
        return i * self.size // self.frames

    def cube(self, others):
        self.do([(k, "cube", (others,)) for k in range(self.size)])

    def do(self, jobs, busy=None):
        """jobs: [(process or None for any, name, arguments)]"""
        out, todo = [None] * len(jobs), [[] for _ in self.pipes]
        free = []
        for at, (k, name, args) in enumerate(jobs):
            (free if k is None else todo[k]).append((at, name, args))
        running, done = {}, 0

        def give(k):
            queue = todo[k] or free
            if queue:
                self.pipes[k].send(queue.pop(0))
                running[self.pipes[k]] = k

        for k in range(self.size):
            give(k)
        while running:
            for pipe in mp.connection.wait(list(running)):
                at, ok, result = pipe.recv()
                if not ok:
                    raise RuntimeError(result)
                out[at] = result
                done += 1
                if busy:
                    busy(done / len(jobs))
                give(running.pop(pipe))
        return out

    def split(self, name, rows, *more):
        """rows: [(frame, ...)], answers in the same order"""
        groups = {}
        for at, row in enumerate(rows):
            groups.setdefault(self.home(row[0]), []).append(at)
        keys = list(groups)
        got = self.do([(k, name, ([rows[a] for a in groups[k]], *more))
                       for k in keys])
        out = [None] * len(rows)
        for k, answers in zip(keys, got):
            for a, answer in zip(groups[k], answers):
                out[a] = answer
        return out


def solve_chain(D, E, F, y):
    """Solve for all frames at once when each frame is tied only to the next
    two. D, E, F: blocks (k, k), (k, k + 1), (k, k + 2)."""
    m = len(D)
    if m % 2:
        D, E, F = (np.concatenate([a, np.zeros((1, 6, 6))])
                   for a in (D, E, F))
        D[-1] = np.eye(6)
        y = np.concatenate([y, np.zeros((1, 6))])
    c = len(D) // 2
    A, B, g = np.zeros((c, 12, 12)), np.zeros((c, 12, 12)), y.reshape(c, 12)
    A[:, :6, :6], A[:, 6:, 6:], A[:, :6, 6:] = D[::2], D[1::2], E[::2]
    A[:, 6:, :6] = E[::2].transpose(0, 2, 1)
    B[:, :6, :6], B[:, 6:, 6:], B[:, 6:, :6] = F[::2], F[1::2], E[1::2]
    A, g = A.copy(), g.copy()
    for k in range(1, c):
        W = np.linalg.solve(A[k - 1], B[k - 1]).T
        A[k] -= W @ B[k - 1]
        g[k] -= W @ g[k - 1]
    x = np.zeros((c, 12))
    for k in range(c - 1, -1, -1):
        r = g[k] - (B[k] @ x[k + 1] if k + 1 < c else 0)
        x[k] = np.linalg.solve(A[k], r)
    return x.reshape(-1, 6)[:m]


# ---------------------------------------------------------------- following

class Range:
    """Finds the best way of one cube through the frames lo to hi."""

    def __init__(self, crew, matcher, track, tags, look, lo, hi, text, share):
        self.crew, self.m, self.track, self.tags = crew, matcher, track, tags
        self.look, self.lo, self.hi = look, lo, hi
        self.text, self.share = text, share
        self.cand = {i: [] for i in range(lo, hi + 1)}
        # frames next to the range hold its ends
        self.fixed = {}
        for i in range(max(0, lo - 2), min(len(track), hi + 3)):
            e = track[i]
            pose = cm.pose_of(e)
            if pose is not None and (i < lo or i > hi or e["kind"] == "hand"):
                self.fixed[i] = (*pose, 1.0, 0.0)
        self.shut = {i for i in range(lo, hi + 1)
                     if track[i] and track[i]["kind"] in ("hidden", "bridge")}

    def tell(self, k):
        a, b = self.share
        tell(a + (b - a) * k, self.text)

    def add(self, i, q):
        if q[2] < LEAST or i in self.shut or i in self.fixed:
            return False
        if self.m.taken(i, q):
            return False
        row = self.cand[i]
        for k, o in enumerate(row):
            d, a = cm.distance(o, q)
            if d < 3 and a < 2:
                if q[2] > o[2] + 0.002:
                    row[k] = q
                return False
        row.append(q)
        row.sort(key=lambda p: -p[2])
        del row[6:]
        return True

    def from_tags(self):
        jobs, frames = [], []
        for i in self.cand:
            tags = [t for t in self.tags[i] if self.look == "ANY"
                    or (t["colour"] > 0.33) == (self.look == "COLOUR")]
            if tags and i not in self.shut and i not in self.fixed:
                jobs.append((self.crew.home(i), "tags", (i, tags)))
                frames.append(i)
        found = self.crew.do(jobs, lambda k: self.tell(0.4 * k))
        for i, row in zip(frames, found):
            for q in row:
                self.add(i, q)
        return len(frames)

    def path(self, gap=6.0):
        """Best chain: high score, smooth motion; a frame may stay empty."""
        first = min([self.lo] + list(self.fixed))
        last = max([self.hi] + list(self.fixed))
        rows, cost, back = [], [], []
        for i in range(first, last + 1):
            if i in self.fixed:
                row = [self.fixed[i]]
                own = [0.0]
            else:
                row = self.cand.get(i, []) + [None]
                most = max((q[3] for q in row[:-1]), default=0)
                own = [8 * (1 - q[2]) + 20 * (most - q[3])
                       for q in row[:-1]] + [gap]
            if not rows:
                cost.append(own)
                back.append([-1] * len(own))
            else:
                now, frm = [], []
                for q, c in zip(row, own):
                    best = (1e18, -1)
                    for j, (p, pc) in enumerate(zip(rows[-1], cost[-1])):
                        if p is None or q is None:
                            t = 1.5
                        else:
                            d, a = cm.distance(p, q)
                            t = min((d / 9) ** 2 + (a / 5) ** 2, 14)
                        if pc + t < best[0]:
                            best = (pc + t, j)
                    now.append(best[0] + c)
                    frm.append(best[1])
                cost.append(now)
                back.append(frm)
            rows.append(row)
        k, out = int(np.argmin(cost[-1])), {}
        for step in range(len(rows) - 1, -1, -1):
            out[first + step] = rows[step][k]
            k = back[step][k]
        return out

    def fill(self):
        """Carry the cube from frame to frame where no tag was read."""
        for turn in range(3):
            P, jobs = self.path(), []
            for back in (False, True):
                run = before = None
                weak = []
                for i in sorted(P, reverse=back) + [None]:
                    p = P.get(i)
                    solid = i in self.fixed or (p is not None and p[2] > GOOD)
                    if i is None or solid or i in self.shut:
                        if weak and run is not None:
                            jobs.append((None, "chain",
                                         (weak, before, run, turn < 2)))
                        weak = []
                        before, run = (run, p) if solid else (None, None)
                    else:
                        weak.append(i)
            jobs.sort(key=lambda j: -len(j[2][0]))      # long ones first
            new = 0
            for row in self.crew.do(jobs, lambda k: self.tell(
                    0.4 + 0.4 * (turn + k) / 3)):
                for i, q in row:
                    new += self.add(i, q)
            if not new:
                break

    def both_tilts(self):
        """Offer both tilts in every frame; path() chooses."""
        rows = [(i, p[:2]) for i, p in self.path().items()
                if p is not None and i not in self.fixed]
        for (i, _), q in zip(rows, self.crew.split("tilts", rows)):
            if q is not None:
                self.add(i, q)

    def smooth(self):
        """All frames together: the print, plus smooth motion."""
        P = self.path()
        have = [i for i in sorted(P) if P[i] is not None]
        parts = []
        for i in have:
            if parts and (i - parts[-1][-1] - 1 <= GAP) and not any(
                    j in self.shut for j in range(parts[-1][-1], i)):
                parts[-1].append(i)
            else:
                parts.append([i])
        for at, part in enumerate(parts):
            if all(i in self.fixed for i in part) and part[-1] - part[0] \
                    == len(part) - 1:
                continue
            self._smooth_part(P, part, at / len(parts), 1 / len(parts))

    def _smooth_part(self, P, have, begin, share):
        lo, hi = have[0], have[-1]
        m = hi - lo + 1
        R, T = [], []
        for i in range(lo, hi + 1):
            a = max(j for j in have if j <= i)
            b = min(j for j in have if j >= i)
            r, t = cm.between(P[a], P[b], 0 if a == b else (i - a) / (b - a))
            R.append(r)
            T.append(t)
        still = {k for k in range(m) if lo + k in self.fixed}
        free = [k for k in range(m) if k not in still]
        w = np.r_[np.full(3, 1 / np.radians(1.5)), np.full(3, 1 / 2.0)] ** 2
        links = ((-1, 1), (0, -2), (1, 1))
        for turn in range(14):
            self.tell(0.8 + 0.17 * (begin + share * turn / 14))
            D, E, F = (np.zeros((m, 6, 6)) for _ in range(3))
            y = np.zeros((m, 6))
            got = self.crew.split("terms", [(lo + k, (R[k], T[k]))
                                            for k in free],
                                  3 if turn < 5 else 1.6)
            for k, (JJ, Jr, q, _) in zip(free, got):
                if q > 0.4:
                    D[k] += JJ
                    y[k] += Jr
            for k in range(1, m - 1):
                e = np.r_[cm.log(R[k + 1] @ R[k].T)
                          - cm.log(R[k] @ R[k - 1].T),
                          T[k + 1] - 2 * T[k] + T[k - 1]]
                rw = w / (1 + (e @ (w * e)) / 25)   # a real jerk is allowed
                for a, ca in links:
                    y[k + a] += ca * rw * e
                    D[k + a] += np.diag(ca * ca * rw)
                E[k - 1] += np.diag(-2 * rw)
                E[k] += np.diag(-2 * rw)
                F[k - 1] += np.diag(rw)
            D += np.eye(6) * 1e-3
            for k in still:         # these frames do not move
                D[k], y[k], E[k], F[k] = np.eye(6), 0, 0, 0
                if k > 0:
                    E[k - 1] = 0
                if k > 1:
                    F[k - 2] = 0
            for k, v in enumerate(-solve_chain(D, E, F, y)):
                v = v * min(1, 0.1 / max(np.linalg.norm(v[:3]), 1e-9),
                            15 / max(np.linalg.norm(v[3:]), 1e-9))
                R[k], T[k] = cm.rot(v[:3]) @ R[k], T[k] + v[3:]
        rows = [(lo + k, (cm.clean(R[k]), T[k])) for k in free
                if self.lo <= lo + k <= self.hi]
        for (i, pose), (q, alt) in zip(rows, self.crew.split("final", rows)):
            self.track[i] = cm.entry(pose, q, "auto", alt)

    def run(self):
        """Fills self.track between lo and hi."""
        seen = self.from_tags()
        self.fill()
        self.both_tilts()
        for i in range(self.lo, self.hi + 1):
            if i not in self.shut and i not in self.fixed:
                self.track[i] = None
        self.smooth()
        cm.rebridge(self.track)
        self.tell(1)
        return seen


def tag_to_side(corners):
    """Corners of the tag in the picture -> corners of the side around it."""
    k = (cm.FACE - cm.TAG) / 2 / cm.TAG
    src = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], np.float32)
    dst = np.array([(-k, -k), (1 + k, -k), (1 + k, 1 + k), (-k, 1 + k)],
                   np.float32)
    G = cv2.getPerspectiveTransform(src, corners.astype(np.float32))
    return cv2.perspectiveTransform(dst[None], G)[0].astype(float)


# ---------------------------------------------------------------- tasks

def load(job):
    with open(job["cubes"], encoding="utf-8") as fh:
        data = json.load(fh)
    with open(os.path.join(job["folder"], "tags.json"),
              encoding="utf-8") as fh:
        tags = json.load(fh)["tags"]
    view = cm.View(data["f"], data["width"], data["height"])
    return data, tags, Footage(job["folder"], view)


def cube_of(data, uid):
    cube = next(c for c in data["cubes"] if c["uid"] == uid)
    others = [c["track"] for c in data["cubes"] if c is not cube]
    return cube, others


def run_follow(job):
    """uids -> the whole clip; hand, bridged and hidden frames stay."""
    data, tags, footage = load(job)
    crew = Crew(job["folder"], footage.view, data["frames"])
    out, n = {}, len(job["uids"])
    for at, uid in enumerate(job["uids"]):
        cube, others = cube_of(data, uid)
        crew.cube(others)
        seen = Range(crew, Matcher(footage, others), cube["track"], tags,
                     cube["look"], 0, data["frames"] - 1,
                     f"following {cube['name']}",
                     (at / n, (at + 1) / n)).run()
        out[uid] = dict(track=cube["track"], seen=seen)
    return out


def run_redo(job):
    """uid, frames (corrected ones) or range -> only the frames around them
    change."""
    data, tags, footage = load(job)
    crew = Crew(job["folder"], footage.view, data["frames"])
    cube, others = cube_of(data, job["uid"])
    crew.cube(others)
    track, spans = cube["track"], []
    if job.get("range"):
        spans = [list(job["range"])]
    else:
        tell(0.02, "looking how far this reaches")
        frames = [i for i in sorted(job["frames"])
                  if cm.pose_of(track[i]) is not None]
        ends = crew.do([(None, "reach", (track, i, step))
                        for i in frames for step in (-1, 1)],
                       lambda k: tell(0.3 * k, "looking how far this reaches"))
        for lo, hi in zip(ends[::2], ends[1::2]):
            if spans and lo <= spans[-1][1] + 1:
                spans[-1][1] = max(spans[-1][1], hi)
            else:
                spans.append([lo, hi])
    for k, (lo, hi) in enumerate(spans):
        a, b = (0.3 + 0.7 * j / len(spans) for j in (k, k + 1))
        old = {i: track[i] for i in range(lo, hi + 1)}
        m = Matcher(footage, others)
        r = Range(crew, m, track, tags, cube["look"],
                  lo, hi, f"redoing frames {lo + 1} to {hi + 1}", (a, b))
        for i, e in old.items():        # the old result is one of the choices
            if e and e["kind"] == "auto":
                r.add(i, (*cm.pose_of(e), *m.terms(i, cm.pose_of(e), 1.6)[2:]))
        r.run()
    return dict(track=track, spans=spans)


def run_fit(job):
    """uid, frame, side, tilts, snap: which way round the print is, and the
    exact place if the print is near the four corners drawn by the user.
    tilts: the chosen pose, then the other one; picked: the user chose."""
    data, _, footage = load(job)
    cube, others = cube_of(data, job["uid"])
    m, i, track = Matcher(footage, others), job["frame"], cube["track"]
    tilts = [cm.pose_of(t) for t in job["tilts"]]
    corners = cm.side_points(job["side"])
    quad = m.view.project(tilts[0], corners)
    near = [cm.pose_of(track[j])
            for r in range(1, 16) for j in (i - r, i + r)
            if 0 <= j < len(track) and track[j]
            and cm.pose_of(track[j]) is not None
            and (track[j]["kind"] == "hand" or track[j]["q"] > 0.75)][:1]
    # Drawn corners give the tilt only roughly: start between the two as well.
    starts = list(tilts)
    if len(tilts) > 1:
        starts += [cm.between(tilts[0], tilts[1], k)
                   for k in (0.25, 0.5, 0.75)]
    starts = [cm.fit(m.view, p, corners, quad, steps=3)[0] if k > 1 else p
              for k, p in enumerate(starts)]
    # Which way round: the four drawn corners lie on a known side of the draft
    rows = []
    for t, turn in enumerate(cm.TURNS):
        q = max(m.terms(i, (R @ turn, T), s)[2]
                for R, T in starts for s in (9, 4))
        close = near and min(cm.distance(near[0], (R @ turn, T))[1]
                             for R, T in tilts) < 40
        rows.append((q + (0.15 if close else 0), t))
    rows.sort(reverse=True)
    best = []
    for _, t in rows[:4]:
        turn = cm.TURNS[t]
        close = near and min(cm.distance(near[0], (R @ turn, T))[1]
                             for R, T in tilts) < 40
        # coarse steps reach further, fine ones do not lose a narrow side
        for (R, T), steps in ((p, w) for p in starts for w in (
                ((9, 5), (4, 5), (1.6, 5)), ((3, 8), (1.6, 8)))):
            R1, T1, q, e = m.align(i, (R @ turn, T), steps)
            back = R1 @ turn.T, T1      # as the side that the user holds
            off = np.abs(m.view.project(back, corners) - quad).max()
            if off > 0.005 * m.view.w:
                continue
            if job["picked"] and len(tilts) > 1 and (
                    cm.distance(back, tilts[1])[1]
                    < cm.distance(back, tilts[0])[1]):
                continue
            best.append((e + (0.1 if close else 0), q, (R1, T1), t))
    best.sort(key=lambda p: -p[0])
    if best and best[0][1] >= 0.5:
        _, q, pose, t = best[0]
        if job["snap"]:
            return dict(entry=cm.entry(pose, q, "hand"), snapped=True)
        pose = tilts[0][0] @ cm.TURNS[t], tilts[0][1]
    else:       # print cannot be read: same way round as the frame next to it
        turned = [(tilts[0][0] @ t, tilts[0][1]) for t in cm.TURNS]
        pose = (min(turned, key=lambda p: cm.distance(p, near[0])[1])
                if near else tilts[0])
    return dict(entry=cm.entry(pose, m.terms(i, pose, 1.6)[2], "hand"),
                snapped=False)


def main():
    with open(sys.argv[1], encoding="utf-8") as fh:
        job = json.load(fh)
    cv2.setNumThreads(1)
    tasks = dict(read=run_read, follow=run_follow, redo=run_redo, fit=run_fit)
    result = tasks[job["task"]](job)
    with open(job["answer"], "w", encoding="utf-8") as fh:
        json.dump(result, fh)


if __name__ == "__main__":
    main()
