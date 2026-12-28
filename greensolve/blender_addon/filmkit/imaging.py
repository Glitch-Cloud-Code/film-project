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


STUDIO = 255


def solid_mask(img):
    """Everything on a half-size plate that is not green screen."""
    g = img[..., 1]
    solid = (np.maximum(img[..., 0], img[..., 2]) > 0.52 * g) | (g < 0.18)
    return grow(shrink(solid, 1), 1)


def shifted(a, dx, dy):
    """Move a picture by whole pixels; what comes in is zero."""
    out = np.zeros_like(a)
    h, w = a.shape[:2]
    if abs(dx) < w and abs(dy) < h:
        out[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)] = \
            a[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
    return out


def spread(labels, allowed, steps=10000):
    """Let labels grow into the allowed area, nearest label first."""
    out = labels.copy()
    for _ in range(steps):
        before = out
        free = allowed & (out == 0)
        if not free.any():
            break
        pad = np.pad(out, 1)
        out = out.copy()
        for near in (pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2],
                     pad[1:-1, 2:]):
            take = free & (out == 0) & (near > 0)
            out[take] = near[take]
        if (out == before).all():
            break
    return out


def _centre(mask):
    ys, xs = np.nonzero(mask)
    return np.array([xs.mean(), ys.mean()])


class Follower:
    """Tells the people and props of a shot apart and follows each of them.

    follow() takes half-size plates in order and returns a label picture:
    0 background, 1..n one number per subject, STUDIO for equipment that
    touches the left, right or top edge. Subjects whose outlines touch are
    split by position and colour, compared with the last frame and with the
    last frame in which each stood clear. So a person who passes behind
    another keeps the number.
    """

    def __init__(self):
        self.labels = self.img = None
        self.speed, self.colour, self.size = {}, {}, {}
        self.lost, self.apart, self.births = set(), {}, []
        self.count = self.frame = 0
        self.clear = {}     # last clear view of each: (mask, picture)
        self.moved = {}     # way since that view, while touching another
        self.known, self.single = {}, {}    # its size, frames since contact
        self.hidden = {}    # frames since somebody covered it completely
        self.alone = {}     # largest clear view: (area, frame)

    def _new(self, colour, area):
        for k in sorted(self.lost):
            if (np.abs(self.colour[k] - colour).max() < 0.07
                    and 0.4 < area / self.size[k] < 2.5):
                self.lost.discard(k)
                break
        else:
            if self.count >= 60:
                return STUDIO
            self.count += 1
            k = self.count
        self.births.append((k, self.frame))
        self.speed[k] = np.zeros(2)
        return k

    def _match(self, img, k, others):
        """Way of a subject since its clear view: best colour match."""
        mask, view = self.clear[k]
        ys, xs = np.nonzero(mask)
        pick = slice(None, None, max(1, len(ys) // 1500))
        ys, xs = ys[pick], xs[pick]
        old = view[ys, xs]
        h, w = mask.shape
        aim = self.moved[k] + self.speed[k]
        base = np.round(aim).astype(int)
        shown = int((self.labels == k).sum()) / max(1, int(mask.sum()))
        over = None
        if shown < 0.85:
            # Somebody stands in front: compare only what sticks out from
            # the known outlines of the others.
            over = np.zeros((h, w), bool)
            for j in others:
                if j != k and j in self.clear:
                    way = np.round(self.moved.get(j, (0, 0))).astype(int)
                    over |= grow(shifted(self.clear[j][0], *way), 3)

        def cost(dx, dy):
            y, x = ys + dy, xs + dx
            ok = (y >= 0) & (y < h) & (x >= 0) & (x < w)
            if over is not None:
                ok[ok] = ~over[y[ok], x[ok]]
            if ok.sum() < max(20, 0.25 * len(ys)):
                return 9.0
            d = np.minimum(np.abs(img[y[ok], x[ok]] - old[ok]).sum(-1), 0.3)
            return d.mean() + 0.003 * np.hypot(dx - aim[0], dy - aim[1])

        if cost(*base) > 8:             # too little to see: keep the pace
            return aim
        for reach, step in ((18, 3), (2, 1)):
            tries = [(cost(base[0] + i, base[1] + j), base[0] + i, base[1] + j)
                     for i in range(-reach, reach + 1, step)
                     for j in range(-reach, reach + 1, step)]
            base = np.array(min(tries)[1:])
        return base.astype(float) if min(tries)[0] < 0.27 else aim

    def _split(self, img, comp, claims, step):
        """Share one touching area between the subjects in claims."""
        ys, xs = np.nonzero(comp)
        box = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1))
        inside, part = comp[box], img[box]
        cost = np.full((len(claims),) + inside.shape, 9.0, np.float32)
        for n, k in enumerate(claims):
            views = [(self.labels == k, self.img, step.get(k, (0, 0)), 0.0)]
            known = None
            if k in self.clear:
                known = grow(shifted(self.clear[k][0], *np.round(
                    self.moved[k]).astype(int)), 6)[box]
                views.append((*self.clear[k], self.moved[k], 0.02))
            for mask, view, move, extra in views:
                dx, dy = np.round(move).astype(int)
                mask = shifted(mask, dx, dy)[box]
                diff = np.minimum(np.abs(part - shifted(view, dx, dy)[box])
                                  .sum(-1), 0.5)
                diff = blur(diff, 2, 1) + extra
                if known is not None and extra == 0:
                    # outside its known outline a subject has a weak claim
                    diff = diff + 0.3 * ~known
                cost[n] = np.where(mask, np.minimum(cost[n], diff), cost[n])
        owner = np.array(claims, np.uint8)[cost.argmin(0)]
        owner[(cost.min(0) > 8) | ~inside] = 0
        # loose crumbs go to the neighbour that surrounds them
        for k in claims:
            lab, parts = components(owner == k)
            top = max((q[4] for q in parts), default=0)
            whole = self.size.get(k, 0)
            for i, q in enumerate(parts):
                if ((q[4] < 0.05 * top and q[4] < 150)
                        or q[4] < 0.004 * whole or top < 0.03 * whole):
                    owner[lab == i + 1] = 0
        return box, spread(owner, inside)

    def follow(self, img):
        self.frame += 1
        solid, green = solid_mask(img), is_green(img)
        comps, parts = components(solid)
        h, w = solid.shape
        unit = h * w / 518400       # sizes below are for 960 x 540
        out = np.zeros((h, w), np.uint8)
        guess, claims, share = {}, [[] for _ in parts], {}
        old = self.labels
        if old is not None:
            for k in range(1, self.count + 1):
                mask = shifted(old == k, *np.round(self.speed.get(
                    k, np.zeros(2))).astype(int))
                if k in self.moved:
                    way = np.round(self.moved[k] + self.speed[k]).astype(int)
                    mask = mask | shifted(self.clear[k][0], *way)
                if mask.any() and k not in self.lost:
                    guess[k] = mask
            if (old == STUDIO).any():
                guess[STUDIO] = old == STUDIO
        for k, mask in guess.items():
            hits = np.bincount(comps[mask], minlength=len(parts) + 1)[1:]
            need = 200 * unit if k == STUDIO else max(8, 0.02 * mask.sum())
            for i in np.nonzero(hits)[0]:
                if hits[i] > min(need, 0.5 * parts[i][4]):
                    claims[i].append(k)
                    share[i, k] = hits[i] / hits.sum()
        # two subjects have parted: the one who is mostly elsewhere lets go
        for i, who in enumerate(claims):
            if len(who) < 2:
                continue
            x, y, bw, bh, area = parts[i]
            box = slice(y, y + bh), slice(x, x + bw)
            comp = comps[box] == i + 1
            owner = [k for k in who if k != STUDIO and share[i, k] > 0.6
                     and (grow(guess[k], 8)[box] & comp).sum() > 0.85 * area]
            if owner:
                claims[i] = [k for k in who if k == STUDIO or k in owner
                             or share[i, k] > 0.35]
        merged, pieces, steps = set(), {}, {}
        for i, who in enumerate(claims):
            comp = None
            people = [k for k in who if k != STUDIO]
            if len(who) > 1 and people:
                comp = comps == i + 1
                for k in people:
                    if k in steps:      # in two pieces, matched already
                        continue
                    if k not in self.moved:
                        self.moved[k] = np.zeros(2)
                    way = self._match(img, k, people)
                    steps[k] = way - self.moved[k]
                    self.moved[k] = way
                box, owner = self._split(img, comp, who, steps)
                out[box] = np.where(owner > 0, owner, out[box])
                merged.update(people)
            elif people:
                pieces.setdefault(people[0], []).append(i)
                out[comps == i + 1] = people[0]
        # a small thing that moved fast has no overlap: look around for it
        for k in guess:
            if k == STUDIO or (out == k).any():
                continue
            if k in merged:
                self.hidden[k] = self.hidden.get(k, 0) + 1
                if self.hidden[k] < 120:
                    continue
                self.moved.pop(k)
                self.lost.add(k)
                continue
            mask = guess[k]
            c, area = _centre(mask), float(self.size[k])
            near = []
            for i, (x, y, bw, bh, a) in enumerate(parts):
                far = np.hypot(x + bw / 2 - c[0], y + bh / 2 - c[1])
                if (not claims[i] and 0.4 < a / area < 2.5
                        and far < max(30, 4 * area ** 0.5)):
                    near.append((far, i))
            if near and area > 60 * unit:
                i = min(near)[1]
                claims[i].append(k)
                out[comps == i + 1] = k
            else:
                self.moved.pop(k, None)
                self.lost.add(k)
        # new subjects, studio equipment and small bits
        for i in sorted(range(len(parts)), key=lambda i: -parts[i][4]):
            x, y, bw, bh, area = parts[i]
            if any(k != STUDIO for k in claims[i]):
                continue
            free = x > 2 and y > 2 and x + bw < w - 2
            # tape crosses are small and fill little of their box
            thing = area > 1500 * unit or (area > 250 * unit
                                           and area > 0.62 * bw * bh)
            comp = comps == i + 1
            if free and thing:      # equipment is not surrounded by green
                ring = grow(comp, 6) & ~grow(comp, 3)
                free = green[ring].mean() > 0.6
            if free and thing:
                near = np.unique(out[grow(comp, 4)])
                near = [k for k in near if k not in (0, STUDIO)]
                # e.g. a leg below a green gap belongs to the body above it
                if near and area < max(1500 * unit,
                                       0.25 * (out == near[0]).sum()):
                    out[comp] = near[0]
                else:
                    out[comp] = self._new(img[comp].mean(0), area)
            elif area > 250 * unit and not free:
                out[comps == i + 1] = STUDIO
            elif area < 1500 * unit:
                ring = (slice(max(0, y - 4), y + bh + 4),
                        slice(max(0, x - 4), x + bw + 4))
                near = np.unique(out[ring])
                near = [k for k in near if k not in (0, STUDIO)]
                if near:
                    ys, xs = np.nonzero(out == near[0])
                    if (x >= xs.min() - 5 and x + bw <= xs.max() + 6
                            and y >= ys.min() - 5 and y + bh <= ys.max() + 6):
                        out[ring][comps[ring] == i + 1] = near[0]
        self._put_down(img, out, comps, parts, pieces, merged, unit)
        for k in range(1, self.count + 1):
            mask = out == k
            area = int(mask.sum())
            if not area:
                continue
            closed = shrink(grow(mask, 3), 3) & (out == 0)
            out[closed] = k
            self.hidden.pop(k, None)
            if k in merged:
                self.single.pop(k, None)
                # a half covered subject keeps its pace: matches are poor then
                new = 0.4 if area > 0.85 * self.size[k] else 0.08
                self.speed[k] = (1 - new) * self.speed[k] + new * steps[k]
            else:
                before = old == k if old is not None else None
                if before is not None and before.any():
                    self.speed[k] = _centre(mask) - _centre(before)
                self.colour[k], self.size[k] = img[mask].mean(0), area
                # just after a contact something of the other may still stick
                fits = 0.87 < area / self.known.get(k, area) < 1.15
                self.single[k] = self.single.get(k, 0) + 1
                if k not in self.moved or fits or self.single[k] > 15:
                    self.clear[k], self.known[k] = (mask, img), area
                    self.moved.pop(k, None)
                else:
                    self.moved[k] = self.moved[k] + self.speed[k]
                if k not in self.moved and area > self.alone.get(k, (0, 0))[0]:
                    self.alone[k] = (area, self.frame)
            self.size.setdefault(k, area)
            self.colour.setdefault(k, img[mask].mean(0))
            self.clear.setdefault(k, (mask, img))
        self.labels, self.img = out, img
        return out

    def _put_down(self, img, out, comps, parts, pieces, merged, unit):
        """A piece that stays clear of its subject becomes a new one."""
        seen = {}
        for k, own in pieces.items():
            if k in merged or len(own) < 2:
                continue
            own.sort(key=lambda i: -parts[i][4])
            zone = grow(comps == own[0] + 1, max(6, out.shape[0] // 40))
            for i in own[1:]:
                x, y, bw, bh, area = parts[i]
                if area < 250 * unit or area < 0.6 * bw * bh:
                    continue
                piece = comps == i + 1
                if (zone & piece).any():
                    continue
                last = [v for key, v in self.apart.items() if key[0] == k
                        and np.hypot(v[1] - x, v[2] - y) < 40]
                times = 1 + (last[0][0] if last else 0)
                if times >= 8:
                    out[piece] = self._new(img[piece].mean(0), area)
                else:
                    seen[(k, i)] = (times, x, y)
        self.apart = seen


def trace_back(img, labels, later, speed):
    """Where a subject was one frame earlier, or None.

    later: its mask in the next frame. Only takes area that no other subject
    has, so a person who walks in is found while still at the picture edge.
    """
    dx, dy = np.round(speed).astype(int)
    guess = shifted(later, dx, dy)
    free = solid_mask(img) & ((labels == 0) | (labels == STUDIO))
    comps, parts = components(free)
    hits = np.bincount(comps[guess], minlength=len(parts) + 1)
    hits[0] = 0
    keep = np.isin(comps, np.nonzero(hits > 0.02 * guess.sum() + 5)[0]) & free
    if keep.sum() > 1.25 * later.sum():
        keep &= grow(guess, 5)      # it touches equipment
    return keep if keep.sum() > max(60, 0.05 * later.sum()) else None


def ownership(labels, groups, reach=45, overlap=2):
    """One mask per group for cutting a key into subjects.

    Soft edges and hair reach past the rough labels, so every label first
    grows. Neighbours overlap a little: both cards show the same picture
    there, which hides the seam.
    """
    full = spread(labels, np.ones(labels.shape, bool), reach)
    return [grow(np.isin(full, g), overlap) for g in groups]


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
