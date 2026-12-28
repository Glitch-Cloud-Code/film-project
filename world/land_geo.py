"""Geometry for landscape.py: routes, carved water beds, roads, bridges and trees. No Blender here."""
import heapq, math
import numpy as np
from kit_geo import Frame, Mesh

PRESET = {"creek": dict(width=1.4, depth=.35, bank=1.0, free=.12), "river": dict(width=5.0, depth=1.0, bank=2.2, free=.25),
          "road": dict(width=3.0, material="earth"), "path": dict(width=1.3, material="earth")}
MAX_CUT = 2.2
STEP = .25


class LandError(Exception):
    pass


class Terrain:
    """The untouched terrain: a regular grid, split into the same triangles as in Blender."""
    def __init__(self, d):
        V = np.array(d["verts"], float); self.d = d; self.xs = np.unique(np.round(V[:, 0], 3)); self.ys = np.unique(np.round(V[:, 1], 3)); nx, ny = len(self.xs), len(self.ys)
        if nx * ny != len(V) or np.ptp(np.diff(self.xs)) > .01 or np.ptp(np.diff(self.ys)) > .01:
            raise LandError("the terrain is not a regular grid any more")
        self.c = float(self.xs[1] - self.xs[0]); self.cy = float(self.ys[1] - self.ys[0]); ix = np.rint((V[:, 0] - self.xs[0]) / self.c).astype(int); iy = np.rint((V[:, 1] - self.ys[0]) / self.cy).astype(int)
        self.H = np.zeros((nx, ny)); self.H[ix, iy] = V[:, 2]; self.diag = np.zeros((nx - 1, ny - 1), bool); self.mat = np.zeros((nx - 1, ny - 1), int); self.box = (self.xs[0], self.ys[0], self.xs[-1], self.ys[-1])
        for f, m in zip(d["faces"], d["fm"]):                     # diag True: the cut runs from the low-x low-y corner to the opposite one
            i, j = min(ix[k] for k in f), min(iy[k] for k in f); self.mat[i, j] = m; a = [(ix[f[k]], iy[f[k]]) for k in (0, 2)]; self.diag[i, j] = (i, j) in a

    def h(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); u = np.clip((x - self.xs[0]) / self.c, 0, len(self.xs) - 1 - 1e-9); v = np.clip((y - self.ys[0]) / self.cy, 0, len(self.ys) - 1 - 1e-9); i, j = u.astype(int), v.astype(int); u, v = u - i, v - j
        H = self.H; a, b, c, d = H[i, j], H[i + 1, j], H[i + 1, j + 1], H[i, j + 1]
        one = np.where(u >= v, a + (b - a) * u + (c - b) * v, a + (c - d) * u + (d - a) * v); two = np.where(u + v <= 1, a + (b - a) * u + (d - a) * v, c + (d - c) * (1 - u) + (b - c) * (1 - v))
        return np.where(self.diag[i, j], one, two)

    def inside(self, x, y, m=0.0):
        a, b, c, d = self.box; return (x >= a + m) & (x <= c - m) & (y >= b + m) & (y <= d - m)


def near(P, Q):
    """Nearest path point for each P: distance and index."""
    D = np.empty(len(P)); I = np.empty(len(P), int)
    for k in range(0, len(P), 4000):
        d = ((P[k:k + 4000, None] - Q[None]) ** 2).sum(2); I[k:k + 4000] = d.argmin(1); D[k:k + 4000] = np.sqrt(d.min(1))
    return D, I


def half_width(d, Q):
    """Half the water width at each path point. It widens into the pond at the end."""
    w = np.full(len(Q), d["width"] / 2); r = d.get("pond", 0)
    if r:
        w = np.maximum(w, np.sqrt(np.maximum(r * r - ((Q - Q[-1]) ** 2).sum(1), 0)))
    return w


def resample(P, step=STEP):
    P = np.array(P, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; keep = np.r_[True, np.diff(d) > 1e-9]; P, d = P[keep], d[keep]; n = max(2, int(round(d[-1] / step)) + 1); s = np.linspace(0, d[-1], n)
    return np.c_[np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])]


def smooth(P, it=3):
    P = [tuple(p) for p in P]
    for _ in range(it):
        Q = [P[0]]
        for a, b in zip(P, P[1:]):
            Q += [(a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25), (a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75)]
        P = Q + [P[-1]]
    return P


def normals(P):
    t = np.gradient(P, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]; return np.c_[-t[:, 1], t[:, 0]], t


def in_hull(P, h, grow=0.0):
    """P closer than `grow` to a convex, counter-clockwise outline. Negative: at least that deep inside."""
    r = np.full(len(P), -1e9); D = np.full(len(P), 1e9)
    for a, b in zip(h, h[1:] + h[:1]):
        l = math.dist(a, b)
        if l > 1e-6:
            x, y = P[:, 0] - a[0], P[:, 1] - a[1]; ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; r = np.maximum(r, x * uy - y * ux); t = np.clip(x * ux + y * uy, 0, l); D = np.minimum(D, np.hypot(x - t * ux, y - t * uy))
    return np.where(r > 0, D, r) < grow


class Land:
    def __init__(self, terrain, features):
        self.t = terrain; self.f = features; self.water = [(n, d, np.array(d["path"]), np.array(d["level"]), np.array(d["cut"])) for n, d in features.items() if d["kind"] in ("creek", "river")]

    def ground(self, x, y, skip=None):
        """Terrain height with every water bed carved in."""
        P = np.c_[np.ravel(x), np.ravel(y)].astype(float); z = self.t.h(P[:, 0], P[:, 1])
        for n, d, Q, L, C in self.water:
            if n == skip:
                break
            W = half_width(d, Q); w, m = W.max(), d["bank"] + 1.3 * C.max() + 1; k = np.flatnonzero((P[:, 0] > Q[:, 0].min() - w - m) & (P[:, 0] < Q[:, 0].max() + w + m) & (P[:, 1] > Q[:, 1].min() - w - m) & (P[:, 1] < Q[:, 1].max() + w + m))
            if not len(k):
                continue
            D, I = near(P[k], Q); w = W[I]; l = L[I]; b = d["bank"] + 1.3 * C[I]; g = z[k]; s = np.clip((D - w) / b, 0, 1); s = s * s * (3 - 2 * s); bed = l - d["depth"] * np.sqrt(np.clip(1 - (D / w) ** 2, 0, 1)); z[k] = np.where(D < w, np.minimum(bed, g), np.minimum(g, l + (g - l) * s))
        return z.reshape(np.shape(x))

    def wet(self, P, extra=0.0, skip=None):
        """Names of the water at each point, or None; and its level."""
        r = [None] * len(P); lv = np.full(len(P), -1e9)
        for n, d, Q, L, C in self.water:
            if n != skip:
                D, I = near(P, Q)
                for i in np.flatnonzero(D < half_width(d, Q)[I] + extra):
                    r[i] = n; lv[i] = max(lv[i], L[I[i]])
        return r, lv

    # ---- terrain mesh
    def mesh(self):
        t = self.t; nx, ny = len(t.xs) - 1, len(t.ys) - 1; div = np.ones((nx, ny), int); cx, cy = np.meshgrid(t.xs[:-1] + t.c / 2, t.ys[:-1] + t.cy / 2, indexing="ij"); C = np.c_[cx.ravel(), cy.ravel()]
        kmax = max([1] + [int(min(6, max(3, math.ceil(t.c / max(.3, min(d["width"] / 3, .6)))))) for _, d, _, _, _ in self.water])      # one size everywhere: no cracks where waters meet
        for n, d, Q, L, cut in self.water:
            D, I = near(C, Q); hit = D < half_width(d, Q)[I] + d["bank"] + 1.3 * cut[I] + t.c * .75; div[hit.reshape(nx, ny)] = kmax
        pts, idx, faces, fm = [], {}, [], []
        def v(x, y):
            k = (round(x, 4), round(y, 4))
            if k not in idx:
                idx[k] = len(pts); pts.append(k)
            return idx[k]
        for i in range(nx):
            for j in range(ny):
                k = div[i, j]; X = t.xs[i] + t.c * np.arange(k + 1) / k; Y = t.ys[j] + t.cy * np.arange(k + 1) / k
                for a in range(k):
                    for b in range(k):
                        q = [v(X[a], Y[b]), v(X[a + 1], Y[b]), v(X[a + 1], Y[b + 1]), v(X[a], Y[b + 1])]; faces.append(q if t.diag[i, j] else q[1:] + q[:1]); fm.append(int(t.mat[i, j]) if k == 1 else -1 - int(t.mat[i, j]))
        P = np.array(pts); z = self.ground(P[:, 0], P[:, 1]); F = np.array(faces); fm = np.array(fm); fine = np.flatnonzero(fm < 0); M = P[F[fine]].mean(1); bed = np.zeros(len(fine), bool)
        for n, d, Q, L, C in self.water:
            D, I = near(M, Q); bed |= D < half_width(d, Q)[I] + .3
        fm[fine] = np.where(bed, len(t.d["mats"]), -1 - fm[fine]); return dict(verts=np.c_[P, z].round(5).tolist(), faces=F.tolist(), fm=fm.tolist(), uv=(P[F].reshape(-1, 2) / 2).round(4).ravel().tolist(), mats=t.d["mats"] + ["kit:gravel"], smooth=t.d["smooth"])


# ---------------------------------------------------------------- finding a way
def route(land, kind, points, half, blocks, seed=1, roads=()):
    """Way between the points that goes round buildings. Water prefers low ground, roads prefer gentle slopes."""
    t = land.t; x0, y0, x1, y1 = t.box; X = np.arange(math.ceil(x0) + 1, x1); Y = np.arange(math.ceil(y0) + 1, y1); gx, gy = np.meshgrid(X, Y, indexing="ij"); P = np.c_[gx.ravel(), gy.ravel()]; Z = land.ground(gx, gy); wet = kind in ("creek", "river")
    block = np.full(len(P), -1); names = []
    for n, h, extra in blocks:
        k = in_hull(P, h, half + extra); block[k & (block < 0)] = len(names); names.append(n)
    block = block.reshape(gx.shape); rng = np.random.default_rng(seed); a, b, c, d = rng.uniform(0, 6.28, 4); noise = .5 + .25 * np.sin(gx / 4.7 + gy / 9 + a) + .25 * np.sin(gy / 5.3 - gx / 11 + b)
    base = 1 + noise * (2.2 if wet else .35) + (2.5 * (Z - Z.min()) / max(np.ptp(Z), .1) if wet else 0)
    for h in roads if wet else ():                                # cross a road, do not run along it
        base[in_hull(P, h, half + .5).reshape(gx.shape)] = 4
    if not wet and land.water:
        w, _ = land.wet(P, 1.0); base += 5.0 * np.array([q is not None for q in w]).reshape(gx.shape)
    def cell(p):
        i, j = int(round(p[0] - X[0])), int(round(p[1] - Y[0])); i, j = min(max(i, 0), len(X) - 1), min(max(j, 0), len(Y) - 1)
        if block[i, j] < 0:
            return i, j
        k = np.argwhere(block < 0); q = k[((k - (i, j)) ** 2).sum(1).argmin()]
        if math.dist(q, (i, j)) > 5:
            raise LandError("%.1f %.1f is inside or too close to '%s'. Choose another point" % (p[0], p[1], names[block[i, j]]))
        return tuple(int(v) for v in q)
    way = []; N = [(i, j) for i in (-2, -1, 0, 1, 2) for j in (-2, -1, 0, 1, 2) if math.gcd(i, j) == 1]
    for p, q in zip(points, points[1:]):
        s, g = cell(p), cell(q); best = {s: 0.0}; prev = {}; heap = [(math.dist(s, g), s)]; done = set()
        while heap:
            _, u = heapq.heappop(heap)
            if u == g:
                break
            if u in done:
                continue
            done.add(u)
            for di, dj in N:
                v = (u[0] + di, u[1] + dj)
                if not (0 <= v[0] < len(X) and 0 <= v[1] < len(Y)) or v in done or block[v] >= 0 or (abs(di) + abs(dj) == 3 and block[u[0] + (di > 0) - (di < 0), u[1] + (dj > 0) - (dj < 0)] >= 0):
                    continue
                l = math.hypot(di, dj); dz = Z[v] - Z[u]; c = best[u] + l * (base[v] + (10 * max(0, dz) / l if wet else 14 * (dz / l) ** 2 + 1.5 * abs(dz) / l))
                if c < best.get(v, 1e18):
                    best[v] = c; prev[v] = u; heapq.heappush(heap, (c + math.dist(v, g), v))
        if g not in prev and g != s:
            raise LandError("there is no way from %.0f %.0f to %.0f %.0f: buildings or fields are in between. Use a smaller --width or add --via X Y" % (*p, *q))
        r = [g]
        while r[-1] != s:
            r.append(prev[r[-1]])
        r = [(float(X[i]), float(Y[j])) for i, j in r[::-1]]; way += r if not way else r[1:]
    if math.dist(points[0], way[0]) < 1.5:
        way[0] = tuple(points[0])
    if math.dist(points[-1], way[-1]) < 1.5:
        way[-1] = tuple(points[-1])
    return way


def curve(way, blocks, half, name):
    """Soft bends. Follows the found way more closely if a soft bend would touch something."""
    for k in (4, 3, 2, 1):
        P = resample(smooth([way[0]] + (way[k:-k:k] if len(way) > 2 * k else []) + [way[-1]]) if len(way) > 2 else way)
        try:
            check_way(P, half, blocks, name); return P
        except LandError:
            if k == 1:
                raise


def check_way(P, half, blocks, name):
    for n, h, extra in blocks:
        k = np.flatnonzero(in_hull(P, h, half * .9 + min(extra, 0)))
        if len(k):
            raise LandError("%s would run into '%s' at %.1f %.1f. Add --via X Y to go round it" % (name, n, *P[k[0]]))


def pond_site(land, r, end, blocks):
    """A low, fairly level, free place for a pond of radius r (with its bank) near `end`."""
    g = np.arange(-20, 21, 1.0); x, y = np.meshgrid(g, g); C = np.c_[x.ravel(), y.ravel()] + end; C = C[(np.hypot(*(C - end).T) <= 20) & land.t.inside(C[:, 0], C[:, 1], r + .5)]
    for n, h, extra in blocks:
        C = C[~in_hull(C, h, r + .1 + min(extra, 0))]
    if not len(C):
        return None
    a = np.linspace(0, 2 * np.pi, 16, False); Z = land.ground(C[:, 0, None] + np.cos(a) * r, C[:, 1, None] + np.sin(a) * r); s = Z.min(1) * 3 + np.hypot(*(C - end).T) * .25 + np.where(np.ptp(Z, 1) > 1.5, 1e6, 0); i = int(s.argmin()); return tuple(C[i]) if s[i] < 1e5 else None


def water_level(land, d, P, name):
    """Water height along the way. It never rises downstream. Returns the way in flow direction."""
    w = d["width"] / 2; N, _ = normals(P); off = np.linspace(-1, 1, 9) * (w + d["bank"] * .6); S = P[:, None] + N[:, None] * off[None, :, None]; ok = land.t.inside(S[..., 0], S[..., 1]); G = np.where(ok, land.ground(S[..., 0], S[..., 1], name), 1e9); raw = G.min(1); r, lv = land.wet(P, 0, name); own = np.array([q is not None for q in r]); raw = np.where(own, lv + d["free"], raw)
    k = max(3, len(P) // 8); r = d.get("pond", 0)
    if not r and raw[-k:].mean() > raw[:k].mean():
        P, raw, own, lv = P[::-1], raw[::-1], own[::-1], lv[::-1]
    if r:                                                         # the pond is flat: its lowest shore decides
        a = np.linspace(0, 2 * np.pi, 48, False); E = P[-1] + np.c_[np.cos(a), np.sin(a)] * (r + d["bank"] * .6)
        if not land.t.inside(E[:, 0], E[:, 1], .5).all():
            raise LandError("the pond does not fit on the land. Move the end or use a smaller --pond")
        g = land.ground(E[:, 0], E[:, 1], name); raw[((P - P[-1]) ** 2).sum(1) < (r + 1.5) ** 2] = g.min()
    raw = raw - d["free"]; L = np.minimum.accumulate(raw); n = 9; e = np.r_[np.full(n // 2, L[0]), L, np.full(n // 2, L[-1])]; L = np.minimum.accumulate(np.minimum(np.convolve(e, np.ones(n) / n, "valid"), raw))
    if r:
        L[((P - P[-1]) ** 2).sum(1) < (r + 1) ** 2] = L[-1]
    cut = np.maximum(land.ground(P[:, 0], P[:, 1], name) - L, 0); cut[own] = 0; cut[-1] = max(cut[-1], g.max() - L[-1] if r else 0); i = int(cut.argmax())
    if cut[i] > MAX_CUT:
        j = int(raw.argmin()); raise LandError("at %.0f %.0f the land rises %.1f m above the water (limit %.1f). Water cannot flow uphill. The lowest ground on this way is at %.0f %.0f: end it there with --pond 4, or go another way with --via X Y. `map` shows the heights" % (*P[i], cut[i], MAX_CUT, *P[j]))
    ends = []
    for q in (P[-1],):
        if not land.t.inside(q[0], q[1], 3) or own[-1] or r:
            break
        ends = ["NOTE: the water ends on land at %.0f %.0f. Let it run to the edge of the map or into other water, or end it in a pond: --pond 5." % tuple(q)]
    return P, L, cut, ends


# ---------------------------------------------------------------- meshes
def blob(m, c, r, h, rng, mat, sides=7):
    """Low-poly crown."""
    m.g += 1; R = [(0, 0), (.72, .14), (1, .42), (.8, .75), (0, 1)]; rows = []
    for k, z in R:
        rows.append([(c[0] + math.cos(2 * math.pi * i / sides) * r * k * rng.uniform(.85, 1.12), c[1] + math.sin(2 * math.pi * i / sides) * r * k * rng.uniform(.85, 1.12), c[2] + h * (z + (rng.uniform(-.05, .05) if 0 < z < 1 else 0))) for i in range(sides)] if k else [(c[0], c[1], c[2] + h * z)] * sides)
    for a, b in zip(rows, rows[1:]):
        for i in range(sides):
            j = (i + 1) % sides; q = [a[i], a[j], b[j], b[i]]; o = tuple(sum(p[k] for p in q) / 4 - (c[k] + (h * .45 if k == 2 else 0)) for k in range(3))
            for T in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                m.face(Frame(), T, [(p[0] + p[1], p[2]) for p in T], mat, o)


def plant(kind, v, autumn=False):
    rng = np.random.default_rng(hash_id(kind) + v); m = Mesh(); F = Frame(); g = ("#4f7d3a", "#5b8640", "#456f36")[v % 3]
    if autumn and kind in ("oak", "birch"):
        g = ("#b5702c", "#c79a35", "#9c4a2a")[v % 3]
    leaf = "leaves:" + g
    if kind == "oak":
        h = rng.uniform(1.7, 2.4); m.lathe(F, [(0, -.3), (.34, -.3), (.24, .3), (.18, h + .6), (0, h + .6)], 6, "bark"); blob(m, (0, 0, h - .3), rng.uniform(1.6, 2.0), rng.uniform(2.6, 3.2), rng, leaf, 8)
        for i in range(2):
            a = rng.uniform(0, 6.28); blob(m, (math.cos(a) * 1.0, math.sin(a) * 1.0, h - .1), 1.1, 1.8, rng, leaf, 7)
    elif kind == "pine":
        h = rng.uniform(5, 7); m.lathe(F, [(0, -.3), (.24, -.3), (.1, h * .8), (0, h * .8)], 6, "bark"); n = 4
        for i in range(n):
            r = 1.55 * (1 - i / (n + .6)); z = 1.0 + (h - 1.3) * i / n; m.lathe(F.at((0, 0, z)).turn(rng.uniform(0, 60)), [(0, .12), (r, -.15), (r * .18, (h - 1.3) / n * 1.45), (0, (h - 1.3) / n * 1.5)], 8, "needles")
    elif kind == "birch":
        h = rng.uniform(2.6, 3.4); m.lathe(F, [(0, -.3), (.15, -.3), (.09, h + 1), (0, h + 1)], 6, "birch"); blob(m, (0, 0, h - .8), rng.uniform(1.0, 1.25), rng.uniform(3.0, 3.6), rng, "leaves:#7f9c48" if not autumn else leaf, 7)
    elif kind == "bush":
        blob(m, (0, 0, -.12), rng.uniform(.5, .8), rng.uniform(.7, 1.0), rng, leaf, 7); blob(m, (.45, .1, -.12), .45, .6, rng, leaf, 6)
    elif kind == "rock":
        blob(m, (0, 0, -.2), rng.uniform(.4, .7), rng.uniform(.6, .9), rng, "stone", 6)
    else:
        raise LandError("trees are oak, pine, birch, bush or rock, not '%s'" % kind)
    return m.pack()


def hash_id(s): return sum((i + 1) * ord(c) for i, c in enumerate(s))


def ribbon(m, P, N, off, Z, mat, skip=None, skirt=.3, box=None):
    """Strip along a path. off: distances to the left, per point and column. Z: heights."""
    n, c = Z.shape; F = Frame(); Q = [[(P[i][0] + N[i][0] * off[i][j], P[i][1] + N[i][1] * off[i][j], Z[i][j]) for j in range(c)] for i in range(n)]
    if box:                                                       # nothing hangs over the edge of the map
        Q = [[(min(max(x, box[0]), box[2]), min(max(y, box[1]), box[3]), z) for x, y, z in r] for r in Q]
    for i in range(n - 1):
        if skip is not None and (skip[i] or skip[i + 1]):
            continue
        for j in range(c - 1):
            q = [Q[i][j], Q[i + 1][j], Q[i + 1][j + 1], Q[i][j + 1]]; m.face(F, q, [(p[0], p[1]) for p in q], mat, (0, 0, 1))
        if skirt:
            for j, s in ((0, -1), (c - 1, 1)):
                a, b = Q[i][j], Q[i + 1][j]; m.face(F, [a, b, (b[0], b[1], b[2] - skirt), (a[0], a[1], a[2] - skirt)], [(0, 0), (STEP * 2, 0), (STEP * 2, skirt), (0, skirt)], mat, (N[i][0] * s, N[i][1] * s, 0))


def water_mesh(land, name):
    d = land.f[name]; P = np.array(d["path"]); L = np.array(d["level"]); k = np.r_[np.arange(0, len(P) - 1, 2), len(P) - 1]; P2, L2 = P[k], L[k]; N, _ = normals(P2); w = d["width"] / 2; W = half_width(d, P); o = np.repeat(np.linspace(-1, 1, 5)[None] * (w + .3), len(P2), 0); m = Mesh(); box = land.t.box; cut = d.get("pond") and (((P2 - P2[-1]) ** 2).sum(1) < max(.1, d["pond"] ** 2 - (w + .2) ** 2)).tolist(); Z = np.repeat(L2[:, None], 5, 1); ribbon(m, P2, N, o, Z, "water", cut or None, 0, box); rng = np.random.default_rng(hash_id(name)); n = len(P)
    for i in range(6, n - 6, max(3, int(5 / STEP / max(1, 3 / w)) // 3)):           # stones and reeds on the banks
        s = rng.choice((-1, 1)); a = P[i] + normals(P[max(0, i - 2):i + 3])[0][min(2, i)] * s * (W[i] + rng.uniform(-.15, .5)); g = float(land.ground(a[0], a[1]))
        if rng.random() < .65:
            r = rng.uniform(.1, .32); blob(m, (a[0], a[1], g - r * .4), r, r * 1.3, rng, "stone", 6)
        else:
            for _ in range(5):
                x, y = a + rng.uniform(-.2, .2, 2); h = rng.uniform(.45, .85); z = float(land.ground(x, y)) - .05; m.lathe(Frame((x, y, z)), [(.025, 0), (.012, h * .8), (0, h)], 4, "leaves:#6f8a3c")
    if d.get("pond"):
        r = d["pond"] + .3; R = [(P[-1][0] + r * math.cos(math.pi * i / 16), P[-1][1] + r * math.sin(math.pi * i / 16), L[-1] - .006) for i in range(32)]
        for i in range(32):
            q = [(*P[-1], L[-1] - .006), R[i], R[(i + 1) % 32]]; m.face(Frame(), q, [(p[0], p[1]) for p in q], "water", (0, 0, 1))
    return m.pack()


def spans(land, P, width, full=False):
    """Pieces of a way that need a bridge. full: reach over the whole carved bank, not only the water."""
    wet = np.zeros(len(P), bool)
    for n, d, Q, L, C in land.water:
        D, I = near(P, Q); wet |= D < half_width(d, Q)[I] + (d["bank"] + 1.3 * C[I] if full else d["bank"] * .45 + .5 * C[I] + .3)
    r = []; i = 0
    while i < len(P):
        if wet[i]:
            j = i
            while j + 1 < len(P) and wet[j + 1]:
                j += 1
            r.append((max(0, i - 1), min(len(P) - 1, j + 1))); i = j
        i += 1
    return r


def bridge(m, land, P, i0, i1, width, flat):
    """Wooden bridge along the way between two points. flat: follow the old road surface."""
    Q = P[i0:i1 + 1]; n = len(Q); N, T = normals(Q) if n > 2 else (np.repeat(normals(P)[0][i0:i0 + 1], n, 0), None); s = np.linspace(0, 1, n); z = land.t.h(Q[:, 0], Q[:, 1]); L = (n - 1) * STEP; F = Frame(); hw = width / 2 + .2
    if flat:
        top = z - .03
    else:
        a, b = float(land.ground(*Q[0])) + .07, float(land.ground(*Q[-1])) + .07; top = a + (b - a) * s + np.sin(np.pi * s) * min(.5, L * .06)
    p = lambda i, o, h: (Q[i][0] + N[i][0] * o, Q[i][1] + N[i][1] * o, top[i] + h)
    for i in range(n - 1):                                        # planks
        m.g += 1; g = .02; A = [p(i, -hw, 0), p(i, hw, 0), p(i + 1, hw, 0), p(i + 1, -hw, 0)]; m.face(F, A, [(0, i * STEP), (2 * hw, i * STEP), (2 * hw, (i + 1) * STEP), (0, (i + 1) * STEP)][::1], "planks", (0, 0, 1)); B = [(x, y, h - .1) for x, y, h in A]; m.face(F, B, [(0, 0), (2 * hw, 0), (2 * hw, STEP), (0, STEP)], "planks", (0, 0, -1))
        for u, v in ((0, 3), (1, 2)):
            m.face(F, [A[u], A[v], B[v], B[u]], [(0, 0), (STEP, 0), (STEP, .1), (0, .1)], "wood_dark", tuple(N[i] * (-1 if u == 0 else 1)) + (0,))
    for i, k in ((0, 3), (n - 1, 1)):
        j = min(1, n - 1) if i == 0 else n - 2; q = [p(i, -hw, 0), p(i, hw, 0), p(i, hw, -.1), p(i, -hw, -.1)]; o = Q[i] - Q[j]; m.face(F, q, [(0, 0), (hw * 2, 0), (hw * 2, .1), (0, .1)], "wood_dark", (o[0], o[1], 0))
    k = max(1, round(L / 1.5)); I = sorted({round((n - 1) * j / k) for j in range(k + 1)})
    for side in (-1, 1):
        o = side * (hw - .08)
        for a, b in zip(I, I[1:]):
            m.bar(F, p(a, side * hw * .7, -.18), p(b, side * hw * .7, -.18), .16, .18, "wood_dark"); m.bar(F, p(a, o, .95), p(b, o, .95), .09, .08, "wood_mid"); m.bar(F, p(a, o, .5), p(b, o, .5), .06, .06, "wood_mid")
        for a in I:
            m.bar(F, p(a, o, -.1), p(a, o, 1.0), .11, .11, "wood_dark", (1, 0, 0))
    if L > 4.5:                                                   # posts in the water
        for a in [i for i in I[1:-1]]:
            for side in (-1, 1):
                x, y, h = p(a, side * hw * .7, -.25); m.bar(F, (x, y, float(land.ground(x, y)) - .4), (x, y, h), .22, .22, "wood_dark", (1, 0, 0))


def road_mesh(land, name):
    d = land.f[name]; P = np.array(d["path"]); N, _ = normals(P); w = d["width"] / 2; S = spans(land, P, d["width"], d.get("span") == "bank"); skip = np.zeros(len(P), bool); m = Mesh()
    for a, b in S:
        skip[a:b + 1] = True
    k = np.arange(0, len(P)); c = max(3, int(math.ceil(2 * w / .4)) + 1); rng = np.random.default_rng(hash_id(name)); wob = np.convolve(rng.uniform(-1, 1, len(P) + 8), np.ones(9) / 9, "valid") * .35 * min(1, w); wob2 = np.convolve(rng.uniform(-1, 1, len(P) + 8), np.ones(9) / 9, "valid") * .35 * min(1, w)
    off = np.array([np.linspace(-w + wob[i], w + wob2[i], c) for i in k]); X = P[:, None, 0] + N[:, None, 0] * off; Y = P[:, None, 1] + N[:, None, 1] * off; Z = np.max([land.ground(X + a, Y + b) for a, b in ((0, 0), (.18, 0), (-.18, 0), (0, .18), (0, -.18))], 0) + .045
    if not d.get("old"):
        for a, b in S:                                            # keep one column at each bridge head
            skip[a] = skip[b] = False
        ribbon(m, P, N, off, Z, d["material"], [skip[i] for i in k], .3, land.t.box)
    for a, b in S:
        if b - a >= 2:
            bridge(m, land, P, a, b, d["width"], d.get("old"))
    return (m.pack() if m.f else None), len(S)


def scatter(land, d, name, blocks, taken):
    """Tree places: natural spacing, thinner at the edge, off roads, water, buildings and other trees."""
    rng = np.random.default_rng(d["seed"] + hash_id(name)); A = np.array(d["area"], float); lo, hi = A.min(0), A.max(0); size = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(A, np.roll(A, -1, 0)))) / 2; want = int(size / 100 * d["density"])
    if want > 700:
        raise LandError("this would be %d trees (limit 700). Use a smaller area or a lower --density" % want)
    gap = .62 * math.sqrt(100 / d["density"]); r = []; P = rng.uniform(lo, hi, (max(200, want * 40), 2)); edge = np.full(len(P), 1e9); inside = np.zeros(len(P), bool)
    for a, b in zip(A, np.roll(A, -1, 0)):
        t = np.clip(((P - a) @ (b - a)) / max((b - a) @ (b - a), 1e-9), 0, 1); edge = np.minimum(edge, np.hypot(*(P - a - t[:, None] * (b - a)).T)); inside ^= ((a[1] > P[:, 1]) != (b[1] > P[:, 1])) & (P[:, 0] < (b[0] - a[0]) * (P[:, 1] - a[1]) / (b[1] - a[1] + 1e-12) + a[0])
    ok = inside & land.t.inside(P[:, 0], P[:, 1], .5) & (rng.random(len(P)) < np.clip(.25 + edge / 4, 0, 1))
    for n, f in land.f.items():
        if f["kind"] in PRESET:
            Q = np.array(f["path"]); D, I = near(P, Q); ok &= D > half_width(f, Q)[I] + (f["bank"] * .8 if "bank" in f else 1.0)
    for n, h, extra in blocks:
        ok &= ~in_hull(P, h, 1.8 if extra >= 0 else 1.0)
    P = P[ok]; T = np.array(taken, float).reshape(-1, 3); mix = d["mix"]
    for p in P:
        if len(r) >= want:
            break
        big = rng.random() > d["bushes"]; k = mix[int(rng.integers(len(mix)))] if big else ("bush" if rng.random() < .75 else "rock"); g = gap if big else gap * .5
        if (len(T) and (np.hypot(*(T[:, :2] - p).T) < T[:, 2] + (1.0 if big else .3)).any()) or any(math.dist(q[:2], p) < (g if q[2] not in ("bush", "rock") else gap * .5) for q in r):
            continue
        r.append([round(float(p[0]), 3), round(float(p[1]), 3), k, int(rng.integers(3)), round(float(rng.uniform(.8, 1.25)), 3), round(float(rng.uniform(0, 6.283)), 3)])
    return r
