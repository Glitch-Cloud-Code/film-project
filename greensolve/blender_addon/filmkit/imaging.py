"""Image and geometry maths for Film Kit. Pure numpy: no Blender, no OpenCV.

Images are float arrays, rows from the top, values 0-1, display (sRGB) colour.
"""

import numpy as np


# ---------------------------------------------------------------- basics

def blur(img, radius, passes=3):
    """Box blurs; three passes are close to a gaussian of sigma = radius."""
    r = max(1, int(round(radius)))
    out = np.asarray(img, np.float32)
    for _ in range(passes):
        for axis in (0, 1):
            pad = [(0, 0)] * out.ndim
            pad[axis] = (r + 1, r)
            total = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis,
                              dtype=np.float64)
            width = 2 * r + 1
            total = np.moveaxis(total, axis, 0)
            out = np.moveaxis(((total[width:] - total[:-width]) / width)
                              .astype(np.float32), 0, axis)
    return out


def grow(mask, r):
    """Dilate a boolean mask by a square of half-width r."""
    out = mask
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        total = np.cumsum(np.pad(out.astype(np.int32), pad), axis=axis)
        total = np.moveaxis(total, axis, 0)
        out = np.moveaxis(total[2 * r + 1:] - total[:-2 * r - 1], 0, axis) > 0
    return out


def shrink(mask, r):
    return ~grow(~mask, r)


def half(img):
    h, w = img.shape[0] // 2 * 2, img.shape[1] // 2 * 2
    i = img[:h, :w]
    return (i[::2, ::2] + i[1::2, ::2] + i[::2, 1::2] + i[1::2, 1::2]) / 4


def components(mask):
    """Connected areas. Returns (labels, [(x, y, w, h, area), ...]).

    labels holds 0 for background and i + 1 for entry i of the list.
    """
    h, w = mask.shape
    edge = np.diff(np.pad(mask.astype(np.int8), ((0, 0), (1, 1))), axis=1)
    rows, starts = np.nonzero(edge == 1)
    _, ends = np.nonzero(edge == -1)
    n = len(rows)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first = np.searchsorted(rows, np.arange(h + 1))
    s, e = starts.tolist(), ends.tolist()
    for y in range(1, h):
        a, a1, b, b1 = first[y - 1], first[y], first[y], first[y + 1]
        while a < a1 and b < b1:
            if s[a] <= e[b] and s[b] <= e[a]:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)
            if e[a] < e[b]:
                a += 1
            else:
                b += 1
    labels = np.zeros((h, w), np.int32)
    if not n:
        return labels, []
    roots, ids = np.unique([find(i) for i in range(n)], return_inverse=True)
    k = len(roots)
    x0, y0 = np.full(k, w), np.full(k, h)
    x1, y1, area = np.zeros(k, int), np.zeros(k, int), np.zeros(k, int)
    np.minimum.at(x0, ids, starts)
    np.maximum.at(x1, ids, ends)
    np.minimum.at(y0, ids, rows)
    np.maximum.at(y1, ids, rows + 1)
    np.add.at(area, ids, ends - starts)
    for r, a, b, i in zip(rows.tolist(), s, e, ids.tolist()):
        labels[r, a:b] = i + 1
    return labels, [tuple(int(v) for v in q)
                    for q in zip(x0, y0, x1 - x0, y1 - y0, area)]


# ---------------------------------------------------------------- plate

def is_green(img):
    return ((np.maximum(img[..., 0], img[..., 2]) < 0.62 * img[..., 1])
            & (img[..., 1] > 0.2))


def rough_mask(img, previous=None):
    """Rough mask of the actor on a half-size plate, or None.

    The actor is the part that is not green, near the middle, that does not
    touch the left, right or top edge. With a previous mask, the part that
    overlaps it most wins, so the choice stays on one person.
    """
    g = img[..., 1]
    solid = (np.maximum(img[..., 0], img[..., 2]) > 0.52 * g) | (g < 0.18)
    solid = grow(shrink(solid, 1), 1)
    labels, parts = components(solid)
    h, w = solid.shape
    best, score = None, 0.0
    for i, (x, y, bw, bh, area) in enumerate(parts):
        if area < 0.002 * h * w:
            continue
        if previous is not None:
            value = float((labels[previous] == i + 1).sum())
        else:
            if x <= 2 or y <= 2 or x + bw >= w - 2:
                continue
            middle = abs((x + bw / 2) / w - 0.5)
            value = area * (1.2 - middle)
        if value > score:
            best, score = i, value
    if best is None:
        return rough_mask(img) if previous is not None else None
    x, y, bw, bh, _ = parts[best]
    keep = labels == best + 1
    near = grow(keep, 4)
    for i in np.unique(labels[near]):
        if i and i != best + 1:
            px, py, pw, ph, _ = parts[i - 1]
            if (px >= x - 5 and py >= y - 5 and px + pw <= x + bw + 5
                    and py + ph <= y + bh + 5):
                keep |= labels == i
    return shrink(grow(keep, 3), 3)


def boost(green):
    """Flatten the lighting of the green channel so that marks stand out."""
    g = blur(green, 1, 1)
    base = blur(green[::4, ::4], 11)
    base = np.repeat(np.repeat(base, 4, 0), 4, 1)[:g.shape[0], :g.shape[1]]
    base = blur(base, 4, 1)
    return np.clip(0.588 + 1.647 * (g - base) / (base + 0.078), 0, 1)


def find_marks(boosted, green, actor):
    """Marks (dark or light) on green, half-size input. [(x, y, area)] in
    full-size pixels."""
    diff = np.abs(boosted - 0.588)
    labels, parts = components(diff > 0.15)
    h, w = green.shape
    blocked = grow(actor, 8) if actor is not None else np.zeros((h, w), bool)
    out = []
    for i, (x, y, bw, bh, area) in enumerate(parts):
        if not (9 < area < 1200 and x > 1 and y > 1 and x + bw < w - 1
                and y + bh < h - 1 and bw < 66 and bh < 66
                and area > 0.25 * bw * bh):
            continue
        p = 6
        box = (slice(max(0, y - p), y + bh + p),
               slice(max(0, x - p), x + bw + p))
        mine = labels[box] == i + 1
        ring = ~grow(mine, 2)
        if blocked[box].any() or green[box][ring].mean() < 0.97:
            continue
        ys, xs = np.nonzero(mine)
        weight = diff[box][ys, xs]
        out.append((2 * ((xs * weight).sum() / weight.sum() + box[1].start) + 1,
                    2 * ((ys * weight).sum() / weight.sum() + box[0].start) + 1,
                    4 * area))
    return out


def link_marks(per_frame, shortest=20):
    """Follow marks from frame to frame. [[(frame, x, y, area), ...], ...]"""
    chains, live = [], []
    for k, points in enumerate(per_frame):
        frame, used, still = k + 1, set(), []
        for c in live:
            gap = frame - c[-1][0]
            px, py = c[-1][1:3]
            if len(c) > 4:
                span = max(1, c[-1][0] - c[-5][0])
                px += (c[-1][1] - c[-5][1]) / span * gap
                py += (c[-1][2] - c[-5][2]) / span * gap
            near = min(((np.hypot(q[0] - px, q[1] - py), j)
                        for j, q in enumerate(points) if j not in used),
                       default=(99.0, 0))
            if near[0] < 9 and 0.5 < points[near[1]][2] / c[-1][3] < 2:
                used.add(near[1])
                c.append((frame, *points[near[1]]))
                still.append(c)
            elif gap < 4:
                still.append(c)
        for j, q in enumerate(points):
            if j not in used:
                c = [(frame, *q)]
                chains.append(c)
                still.append(c)
        live = still
    return [c for c in chains if len(c) >= shortest]


# ---------------------------------------------------------------- lens

class Lens:
    """Blender's polynomial lens. All three k values matter at the edges."""

    def __init__(self, f_px, k1, k2, k3, width, height):
        self.f, self.k = f_px, (k1, k2, k3)
        self.w, self.h = width, height

    def _gain(self, r2):
        k1, k2, k3 = self.k
        return 1 + r2 * (k1 + r2 * (k2 + r2 * k3))

    def ray(self, px, py):
        """Direction in camera space (x right, y up, looks along -z)."""
        dx = (px - self.w / 2) / self.f
        dy = (py - self.h / 2) / self.f
        x, y = dx, dy
        for _ in range(30):
            g = self._gain(x * x + y * y)
            x, y = dx / g, dy / g
        return np.array([x, -y, -1.0])

    def source_maps(self):
        """For each pixel of the straight picture: where it is in the plate."""
        x = (np.arange(self.w) + 0.5 - self.w / 2) / self.f
        y = (np.arange(self.h) + 0.5 - self.h / 2) / self.f
        x, y = np.meshgrid(x.astype(np.float32), y.astype(np.float32))
        g = self._gain(x * x + y * y)
        return (x * g * self.f + self.w / 2 - 0.5,
                y * g * self.f + self.h / 2 - 0.5)


def straighten(img, u, v):
    """Sample img at (u, v), bilinear, zero outside."""
    h, w = img.shape[:2]
    inside = (u >= 0) & (u < w - 1) & (v >= 0) & (v < h - 1)
    u, v = np.clip(u, 0, w - 1.001), np.clip(v, 0, h - 1.001)
    x, y = u.astype(np.int32), v.astype(np.int32)
    fx, fy = (u - x)[..., None], (v - y)[..., None]
    out = ((img[y, x] * (1 - fx) + img[y, x + 1] * fx) * (1 - fy)
           + (img[y + 1, x] * (1 - fx) + img[y + 1, x + 1] * fx) * fy)
    return out * inside[..., None]


# ---------------------------------------------------------------- floor

def find_floor(points, up, below, tolerance=0.002):
    """Plane with most marks that is roughly level and below the camera.

    points: (n, 3); up: average up of the camera; below: camera position.
    Returns (centre, normal, index list) or None.
    """
    n = len(points)
    size = np.linalg.norm(np.ptp(points, axis=0)) * tolerance
    best = (0, None)
    for a in range(n):
        for b in range(a + 1, n):
            for c in range(b + 1, n):
                normal = np.cross(points[b] - points[a], points[c] - points[a])
                length = np.linalg.norm(normal)
                if length < 1e-6:
                    continue
                normal /= length
                if normal @ up < 0:
                    normal = -normal
                if normal @ up < 0.8 or (below - points[a]) @ normal <= 0:
                    continue
                d = (points - points[a]) @ normal
                on = np.abs(d) < size
                # nothing real lies under the floor
                count = on.sum() - 2 * (d < -3 * size).sum()
                if count > best[0]:
                    best = (count, on)
    if best[1] is None:
        return None
    index = np.nonzero(best[1])[0]
    centre, normal = fit_plane(points[index], up)
    return centre, normal, index.tolist()


def fit_plane(points, up):
    centre = points.mean(0)
    normal = np.linalg.svd(points - centre)[2][2]
    return centre, normal if normal @ up > 0 else -normal


def smooth(values, reach):
    """Median then mean over time; rows of nan are filled first."""
    v = np.array(values, float)
    t = np.arange(len(v))
    for c in range(v.shape[1]):
        good = np.isfinite(v[:, c])
        if good.any():
            v[:, c] = np.interp(t, t[good], v[good, c])
    for fn in (np.median, np.mean):
        p = np.pad(v, ((reach, reach), (0, 0)), mode="edge")
        v = np.stack([fn(p[i:i + 2 * reach + 1], axis=0) for i in t])
    return v


# ---------------------------------------------------------------- relight

def despill(rgb):
    out = rgb.copy()
    out[..., 1] = np.minimum(out[..., 1], (out[..., 0] + out[..., 2]) / 2)
    return out


def _double(a, shape):
    b = np.repeat(np.repeat(a, 2, 0), 2, 1)
    b = np.pad(b, ((0, max(0, shape[0] - b.shape[0])),
                   (0, max(0, shape[1] - b.shape[1]))), mode="edge")
    return b[:shape[0], :shape[1]]


def inflate(alpha):
    """Round surface from a matte. Returns (nx, ny, nz), y up.

    Solves laplace(p) = -1 inside the matte; for a circle that gives exactly a
    ball, for an arm or a leg about a cylinder.
    """
    levels = [alpha]
    while min(levels[-1].shape) > 24 and len(levels) < 5:
        levels.append(half(levels[-1]))
    p = np.zeros_like(levels[-1])
    for i, a in enumerate(reversed(levels)):
        if i:
            p = _double(p, a.shape) * 4
        inside = np.clip(a * 1.5 - 0.25, 0, 1)
        for _ in range(60):
            q = np.pad(p, 1)
            p = (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]
                 + 1) / 4 * inside
    p = blur(p, 1)
    gy, gx = np.gradient(p)
    nx, ny, nz = -gx, gy, np.sqrt(np.maximum(p, 0)) + 1e-3
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    return nx / length, ny / length, nz / length


def relight_pass(rgb, alpha):
    """Pass for the relight material, same size as the input crop.

    R, G: surface direction x and y as 0-1. B: square root of the soft studio
    light on the actor (linear), which the material divides out. A: 1.
    """
    h, w = alpha.shape
    pad = ((0, -h % 4 + 8), (0, -w % 4 + 8))
    a = half(half(np.pad(alpha, pad)))
    nx, ny, _ = inflate(a)
    lum = np.maximum(rgb, 0) @ np.float32([0.2126, 0.7152, 0.0722])
    lin = half(half(np.pad(lum, pad))) ** 2.2
    soft = blur(a, 1) + 1e-4
    fine = blur(lin * a, 1) / soft
    r = max(3, a.shape[0] // 30)
    broad = blur(lin * a, r) / (blur(a, r) + 1e-4)
    gy, gx = np.gradient(fine / (broad + 0.02))
    small = [np.clip(nx - 0.6 * gx * a, -1, 1) * 0.5 + 0.5,
             np.clip(ny + 0.6 * gy * a, -1, 1) * 0.5 + 0.5,
             np.sqrt(np.clip(broad, 0, 1))]
    big = np.stack([_double(_double(s, (a.shape[0] * 2, a.shape[1] * 2)),
                            (a.shape[0] * 4, a.shape[1] * 4))
                    for s in small], -1)
    big = blur(big, 2)[:h, :w]
    return np.concatenate([big, np.ones((h, w, 1), np.float32)], -1)
