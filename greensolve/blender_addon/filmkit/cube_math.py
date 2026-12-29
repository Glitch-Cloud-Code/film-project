"""Geometry of the printed tag cube. numpy only: used inside Blender by
cubes.py and outside Blender by cube_follow.py.

A pose is (R, T): a point X of the cube (mm, origin in the middle, x right,
y up, z out of the front) is at R @ X + T in front of the camera (x right,
y down, z away from the camera). A View turns that into picture positions in
pixels of the footage, where the middle of the first pixel is 0.
"""

import numpy as np

FACE, TAG = 65.0, 52.0      # mm, as printed by scripts/make_tag_block.py
H = FACE / 2
# side: tag number, top left corner, direction to the right, direction down
SIDES = {
    "top": (100, (-H, H, -H), (1, 0, 0), (0, 0, 1)),
    "front": (101, (-H, H, H), (1, 0, 0), (0, -1, 0)),
    "bottom": (102, (-H, -H, H), (1, 0, 0), (0, 0, -1)),
    "back": (103, (-H, -H, -H), (1, 0, 0), (0, 1, 0)),
    "left": (104, (-H, H, -H), (0, 0, 1), (0, -1, 0)),
    "right": (105, (H, H, H), (0, 0, -1), (0, -1, 0)),
}
NAMES = list(SIDES)
CORNERS = np.array([(x, y, z) for x in (-H, H) for y in (-H, H)
                    for z in (-H, H)])
EDGES = [(a, b) for a in range(8) for b in range(a + 1, 8)
         if np.count_nonzero(CORNERS[a] != CORNERS[b]) == 1]


def side_points(name, inset=0.0):
    """Top left, top right, bottom right, bottom left of a side (mm)."""
    _, start, right, down = SIDES[name]
    start, right, down = (np.array(v, float) for v in (start, right, down))
    a, b = inset, FACE - inset
    return np.array([start + right * i + down * j
                     for i, j in ((a, a), (b, a), (b, b), (a, b))])


def side_normal(name):
    _, _, right, down = SIDES[name]
    return np.cross(down, right).astype(float)


def _all_turns():
    """The 24 ways to put a cube into the same outline."""
    out = []
    for a in SIDES:
        x = side_normal(a)
        for b in SIDES:
            y = side_normal(b)
            if abs(x @ y) < 0.5:
                out.append(np.column_stack([x, y, np.cross(x, y)]))
    return out


TURNS = _all_turns()


# ---------------------------------------------------------------- rotations

def rot(v):
    """Rotation matrix from a rotation vector."""
    v = np.asarray(v, float)
    angle = np.sqrt(v @ v)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    if angle < 1e-9:
        return np.eye(3) + K
    K /= angle
    return np.eye(3) + np.sin(angle) * K + (1 - np.cos(angle)) * (K @ K)


def log(R):
    """Rotation vector from a rotation matrix."""
    c = np.clip((R[0, 0] + R[1, 1] + R[2, 2] - 1) / 2, -1, 1)
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    if c > 1 - 1e-12:
        return w / 2
    angle = np.arccos(c)
    if c < -1 + 1e-6:       # half a turn: the axis is in the symmetric part
        A = (R + np.eye(3)) / 2
        k = int(np.argmax(np.diag(A)))
        axis = A[:, k] / np.sqrt(A[k, k])
        return axis * angle * (-1 if w @ axis < 0 else 1)
    return w * angle / (2 * np.sin(angle))


def clean(R):
    """Nearest true rotation."""
    U, _, V = np.linalg.svd(R)
    return U @ np.diag([1, 1, np.linalg.det(U @ V)]) @ V


def between(a, b, k):
    return rot(log(b[0] @ a[0].T) * k) @ a[0], a[1] + (b[1] - a[1]) * k


def distance(a, b):
    """(mm, degrees) between two poses."""
    d = a[1] - b[1]
    return (float(np.sqrt(d @ d)),
            float(np.degrees(np.linalg.norm(log(a[0] @ b[0].T)))))


# ---------------------------------------------------------------- picture

class View:
    def __init__(self, f, w, h):
        self.f, self.w, self.h = float(f), int(w), int(h)
        self.c = np.array([w / 2 - 0.5, h / 2 - 0.5])

    def project(self, pose, points):
        X = np.asarray(points) @ pose[0].T + pose[1]
        return X[:, :2] / np.maximum(X[:, 2:], 1.0) * self.f + self.c

    def corners(self, pose):
        return self.project(pose, CORNERS)

    def quad(self, pose, side):
        return self.project(pose, side_points(side))


def facing(pose):
    """{side: how squarely it faces the camera}, 1 is straight on."""
    out = {}
    for name in SIDES:
        n = side_normal(name)
        m = pose[0] @ (n * H) + pose[1]
        out[name] = float(-(pose[0] @ n) @ m / np.linalg.norm(m))
    return out


def visible_sides(pose, least=0.08):
    """Sides turned to the camera, best first."""
    q = facing(pose)
    return sorted((s for s in q if q[s] > least), key=lambda s: -q[s])


def inside(quad, point):
    """Is the point inside the four corners?"""
    q = np.asarray(quad, float)
    e = np.roll(q, -1, 0) - q
    d = np.asarray(point, float) - q
    s = e[:, 0] * d[:, 1] - e[:, 1] * d[:, 0]
    return bool((s > 0).all() or (s < 0).all())


# ---------------------------------------------------------------- pose

def fit(view, pose, points, uv, steps=30):
    """Least squares pose from points (mm) and their places in the picture.
    Returns (pose, mean error in pixels)."""
    points, uv = np.asarray(points, float), np.asarray(uv, float)
    R, T = pose

    def error(R, T):
        X = points @ R.T + T
        if (X[:, 2] < 20).any():
            return X, None, 1e18
        r = X[:, :2] / X[:, 2:] * view.f + view.c - uv
        return X, r, float((r ** 2).sum())

    lam = 1e-3
    X, r, e = error(R, T)
    if r is None:
        return pose, 1e9
    for _ in range(steps):
        z = X[:, 2]
        A = np.zeros((len(X), 2, 3))
        A[:, 0, 0] = A[:, 1, 1] = view.f / z
        A[:, :, 2] = -view.f * X[:, :2] / z[:, None] ** 2
        P = X - T
        S = np.zeros((len(X), 3, 3))        # turning moves a point by w x P
        S[:, 0, 1], S[:, 0, 2] = P[:, 2], -P[:, 1]
        S[:, 1, 0], S[:, 1, 2] = -P[:, 2], P[:, 0]
        S[:, 2, 0], S[:, 2, 1] = P[:, 1], -P[:, 0]
        J = np.concatenate([A @ S, A], 2).reshape(-1, 6)
        M, g = J.T @ J, J.T @ r.ravel()
        for _ in range(8):
            d = -np.linalg.solve(M + np.diag(np.diag(M) * lam + 1e-9), g)
            R1, T1 = rot(d[:3]) @ R, T + d[3:]
            X1, r1, e1 = error(R1, T1)
            if e1 < e:
                break
            lam *= 5
        else:
            break
        done = e - e1 < 1e-10 * (e + 1e-9)
        R, T, X, r, e, lam = R1, T1, X1, r1, e1, lam / 5
        if done:
            break
    return (clean(R), T), float(np.sqrt(e / len(points)))


def other_tilt(view, pose, side):
    """The second pose that gives nearly the same four corners of a side."""
    pts = side_points(side)
    middle = pose[0] @ pts.mean(0) + pose[1]
    v = middle / np.linalg.norm(middle)
    n = side_normal(side)
    _, _, right, down = SIDES[side]
    a = pose[0] @ np.array(right, float)
    b = pose[0] @ np.array(down, float)
    a, b = a - 2 * (a @ v) * v, b - 2 * (b @ v) * v     # mirrored in depth
    here = np.column_stack([a, b, np.cross(b, a)])
    own = np.column_stack([np.array(right, float), np.array(down, float), n])
    R = clean(here @ own.T)
    T = middle - R @ pts.mean(0)
    return fit(view, (R, T), pts, view.quad(pose, side))[0]


def from_quad(view, quad, side):
    """Both tilts for four dragged corners of a side.
    Returns [(pose, error), (pose, error)], the better fit first, or []."""
    quad, pts = np.asarray(quad, float), side_points(side)
    A = []
    s = pts - pts.mean(0)
    _, _, right, down = SIDES[side]
    right, down = np.array(right, float), np.array(down, float)
    local = np.stack([s @ right, s @ down], 1)
    ray = (quad - view.c) / view.f
    for (x, y), (u, w) in zip(local, ray):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        A.append([0, 0, 0, x, y, 1, -w * x, -w * y, -w])
    G = np.linalg.svd(np.array(A) * np.array([1, 1, H] * 3))[2][-1]
    G = (G * np.array([1, 1, H] * 3)).reshape(3, 3)
    size = np.sqrt(np.linalg.norm(G[:, 0]) * np.linalg.norm(G[:, 1]))
    if size < 1e-12:
        return []
    G /= size * (1 if G[2, 2] > 0 else -1)
    if G[2, 2] < 20:
        return []
    a, b = G[:, 0], G[:, 1]
    R = clean(np.column_stack([a, b, np.cross(b, a)])
              @ np.column_stack([right, down, np.cross(down, right)]).T)
    T = G[:, 2] - R @ pts.mean(0)
    one = fit(view, (R, T), pts, quad)
    two = fit(view, other_tilt(view, one[0], side), pts, quad)
    out = sorted((p for p in (one, two)
                  if facing(p[0])[side] > 0 and p[1] < 1e6),
                 key=lambda p: p[1])
    return out


# ---------------------------------------------------------------- frames
# A track is a list with one entry per frame: None (no result) or a dict with
#   kind  auto, hand (fixed by the user), bridge, hidden
#   R, T  the pose (not for hidden)
#   q     how well the print fits the picture, 0-1
#   alt   above 0: the other tilt explains more of the picture

WEAK, JUMP_MM, JUMP_DEG = 0.65, 8.0, 6.0


def pose_of(entry):
    if not entry or "R" not in entry:
        return None
    return np.array(entry["R"], float), np.array(entry["T"], float)


def entry(pose, q, kind="auto", alt=None):
    out = dict(kind=kind, R=np.round(pose[0], 7).tolist(),
               T=np.round(pose[1], 4).tolist(), q=round(float(q), 4))
    if alt is not None:
        out["alt"] = round(float(alt), 4)
    return out


def jumps(track):
    """{frame index: text} where the motion has a sudden jerk."""
    out = {}
    P = [pose_of(e) for e in track]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1:i + 2]
        if a is None or b is None or c is None:
            continue
        mm = np.linalg.norm(c[1] - 2 * b[1] + a[1])
        deg = np.degrees(np.linalg.norm(log(c[0] @ b[0].T)
                                        - log(b[0] @ a[0].T)))
        if mm > JUMP_MM or deg > JUMP_DEG:
            out[i] = f"jump {mm:.0f} mm, {deg:.0f} deg"
    return out


def doubts(track):
    """[(frame index, reason)] that a person should look at."""
    jump, out = jumps(track), []
    for i, e in enumerate(track):
        if e is None:
            out.append((i, "no result"))
        elif e["kind"] != "auto":
            continue
        elif e["q"] < WEAK:
            out.append((i, f"low score {e['q']:.2f}"))
        elif i in jump:
            out.append((i, jump[i]))
        elif e.get("alt", -1) > -0.02:
            out.append((i, "tilt not sure"))
    return out


def runs(track, kind):
    """[(first, last)] of neighbouring frames of one kind."""
    out = []
    for i, e in enumerate(track):
        if e and e["kind"] == kind:
            if out and out[-1][1] == i - 1:
                out[-1][1] = i
            else:
                out.append([i, i])
    return out


def rebridge(track):
    """Fill every bridged range from the frames next to it. Changes track.
    Returns the frames that could not be filled."""
    failed = []
    for lo, hi in runs(track, "bridge"):
        a = pose_of(track[lo - 1]) if lo else None
        b = pose_of(track[hi + 1]) if hi + 1 < len(track) else None
        if a is None and b is None:
            failed += range(lo, hi + 1)
            for i in range(lo, hi + 1):
                track[i] = None
            continue
        gap = hi - lo + 2

        def speed(i, step):
            """mm per frame next to the range, over up to three frames"""
            far = i
            while (abs(far - i) < 3 and 0 <= far + step < len(track)
                   and pose_of(track[far + step]) is not None
                   and track[far + step]["kind"] != "bridge"):
                far += step
            if far == i:
                return None
            d = (pose_of(track[i])[1] - pose_of(track[far])[1]) / (i - far)
            return d

        if a is not None and b is not None:
            way = b[1] - a[1]
            limit = 2 * np.linalg.norm(way) / gap + 1
            ends = []
            for v in (speed(lo - 1, -1), speed(hi + 1, 1)):
                v = way / gap if v is None else v
                ends.append(v * min(1, limit / max(np.linalg.norm(v), 1e-9)))
        for i in range(lo, hi + 1):
            if a is None or b is None:
                pose = a or b
            else:
                k = (i - lo + 1) / gap
                R = between(a, b, k)[0]
                T = ((2 * k ** 3 - 3 * k ** 2 + 1) * a[1]
                     + (k ** 3 - 2 * k ** 2 + k) * gap * ends[0]
                     + (3 * k ** 2 - 2 * k ** 3) * b[1]
                     + (k ** 3 - k ** 2) * gap * ends[1])
                pose = (R, T)
            track[i] = entry(pose, 0, "bridge")
    return failed
