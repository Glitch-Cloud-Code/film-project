"""Geometry for build_kit.py. Pure Python: a parts list goes in, meshes come out. No Blender here.

Building space: x right, y back, z up, metres. The front looks at -y. The ground floor is z = 0.
Every part has its own frame: x right, y back, z up, seen from its front.
"""
import difflib, math

WALLS = ("front", "right", "back", "left")
MATERIALS = ("plaster stone stone_light brick planks wood_dark wood_mid shingles slate thatch cloth stripes iron gold dirt glass fire clay leaves needles bark birch water gravel cobble earth").split()


class KitError(Exception):
    pass


# ---------------------------------------------------------------- small vector helpers
def add(a, b, k=1.0): return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def norm(a):
    l = math.sqrt(dot(a, a)); return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-9 else (0, 0, 0)


class Frame:
    def __init__(self, o=(0, 0, 0), x=(1, 0, 0), y=(0, 1, 0), z=(0, 0, 1)):
        self.o, self.x, self.y, self.z = o, x, y, z

    def p(self, v): return add(add(add(self.o, self.x, v[0]), self.y, v[1]), self.z, v[2])
    def d(self, v): return sub(self.p(v), self.o)
    def at(self, v): return Frame(self.p(v), self.x, self.y, self.z)

    def turn(self, deg, axis="z"):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
        R = {"z": ((c, s, 0), (-s, c, 0), Z), "x": (X, (0, c, s), (0, -s, c)), "y": ((c, 0, -s), Y, (s, 0, c))}[axis]
        return Frame(self.o, *[self.d(r) for r in R])


class Mesh:
    def __init__(self):
        self.f = []                                               # (points, uvs, material)
        self.g = 0; self.tag = []                                 # which simple solid each face belongs to

    def face(self, F, pts, uv, mat, n):
        """pts in frame F, n = outward direction in F."""
        P, U = [], []
        for p, t in zip(pts, uv):
            q = F.p(p)
            if not P or max(abs(a - b) for a, b in zip(q, P[-1])) > 1e-5:
                P.append(q); U.append(t)
        while len(P) > 1 and max(abs(a - b) for a, b in zip(P[0], P[-1])) < 1e-5:
            P.pop(); U.pop()
        if len(P) < 3:
            return
        N = (0, 0, 0)
        for a, b in zip(P, P[1:] + P[:1]):
            N = add(N, cross(sub(a, P[0]), sub(b, P[0])))
        if dot(N, N) < 1e-12:
            return
        if dot(N, F.d(n)) < 0:
            P.reverse(); U.reverse()
        self.f.append((P, U, mat)); self.tag.append(self.g)

    def solids(self, first=0):
        """Bounding box of every simple solid from group `first` on."""
        r = {}
        for (P, _, _), g in zip(self.f, self.tag):
            if g >= first:
                b = r.setdefault(g, [9e9, 9e9, 9e9, -9e9, -9e9, -9e9])
                for p in P:
                    for i in range(3):
                        b[i] = min(b[i], p[i]); b[i + 3] = max(b[i + 3], p[i])
        return list(r.values())

    def box(self, F, a, b, mat, grain="z", skip=""):
        """Box between corners a and b. grain = axis the wood runs along."""
        self.g += 1
        g = "xyz".index(grain); S = [(a[i], b[i]) for i in range(3)]
        for ax in range(3):
            for s in (0, 1):
                if ("-+"[s] + "xyz"[ax]) in skip.split():
                    continue
                i, j = [k for k in range(3) if k != ax]
                if j != g and i == g:
                    i, j = j, i                                   # texture v follows the grain
                q = []
                for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = [0, 0, 0]; p[ax] = S[ax][s]; p[i] = S[i][u]; p[j] = S[j][v]; q.append(tuple(p))
                n = [0, 0, 0]; n[ax] = (-1, 1)[s]
                self.face(F, q, [(p[i], p[j]) for p in q], mat, tuple(n))

    def prism(self, F, poly, y0, y1, mat, side=None, closed=True):
        """Outline in x,z given thickness from y0 to y1. Concave outlines are fine."""
        self.g += 1
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
        if area < 0:
            poly = poly[::-1]
        if closed:
            for y, n in ((min(y0, y1), (0, -1, 0)), (max(y0, y1), (0, 1, 0))):
                self.face(F, [(p[0], y, p[1]) for p in poly], poly, mat, n)
        run = 0
        for a, b in zip(poly, poly[1:] + poly[:1]):
            l = math.dist(a, b)
            self.face(F, [(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])],
                      [(y0, run), (y0, run + l), (y1, run + l), (y1, run)], side or mat, (b[1] - a[1], 0, a[0] - b[0])); run += l

    def ring(self, F, outer, inner, y0, y1, mat):
        """Frame between two outlines with the same number of points (counter-clockwise, x,z)."""
        self.g += 1
        n = len(outer); run = 0
        for i in range(n):
            j = (i + 1) % n; a, b, c, d = outer[i], outer[j], inner[j], inner[i]; l = math.dist(a, b); w = math.dist(a, d)
            for y, s in ((min(y0, y1), -1), (max(y0, y1), 1)):
                self.face(F, [(p[0], y, p[1]) for p in (a, b, c, d)], [(0, run), (0, run + l), (w, run + l), (w, run)], mat, (0, s, 0))
            for p, q, k in ((a, b, 1), (d, c, -1)):
                self.face(F, [(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1])],
                          [(y0, run), (y0, run + l), (y1, run + l), (y1, run)], mat, (k * (q[1] - p[1]), 0, -k * (q[0] - p[0])))
            run += l

    def bar(self, F, a, b, w, h, mat, up=(0, 0, 1), sides=4):
        """Beam from a to b. w = across, h = along `up`."""
        z = norm(sub(b, a)); L = math.dist(a, b)
        if L < 1e-6:
            raise KitError("a bar has the same start and end")
        if abs(dot(z, norm(up))) > .99:
            up = (0, 1, 0) if abs(z[1]) < .9 else (1, 0, 0)
        x = norm(cross(up, z)); y = cross(z, x); G = Frame(F.p(a), F.d(x), F.d(y), F.d(z))
        if sides == 4:
            self.box(G, (-w / 2, -h / 2, 0), (w / 2, h / 2, L), mat)
        else:
            self.lathe(G, [(0, 0), (w / 2, 0), (w / 2, L), (0, L)], sides, mat)

    def lathe(self, F, prof, sides, mat):
        self.g += 1
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            for i in range(sides):
                a, b = [2 * math.pi * k / sides for k in (i, i + 1)]; m = (a + b) / 2; run = r0 + r1 or 1
                q = [(r0 * math.cos(a), r0 * math.sin(a), z0), (r0 * math.cos(b), r0 * math.sin(b), z0), (r1 * math.cos(b), r1 * math.sin(b), z1), (r1 * math.cos(a), r1 * math.sin(a), z1)]
                dz, dr = z1 - z0, r1 - r0; l = math.hypot(dz, dr); h = z0 if abs(dz) > abs(dr) else r0
                self.face(F, q, [(a * run / 2, h), (b * run / 2, h), (b * run / 2, h + l), (a * run / 2, h + l)], mat, (math.cos(m) * dz, math.sin(m) * dz, -dr))

    def pack(self):
        V, idx, faces, uv, mats, fm = [], {}, [], [], [], []
        for P, U, m in self.f:
            f = []
            for p in P:
                k = tuple(round(c, 4) for c in p)
                if k not in idx:
                    idx[k] = len(V); V.append(k)
                f.append(idx[k])
            if len(set(f)) != len(f):
                continue
            if m not in mats:
                mats.append(m)
            faces.append(f); uv += [round(c / 2, 4) for t in U for c in t]; fm.append(mats.index(m))      # textures cover 2 m
        return dict(verts=V, faces=faces, uv=uv, mats=mats, fm=fm)


# ---------------------------------------------------------------- outlines
def shape(kind, w, h, seg=8, dy=0.0):
    """Lower and upper edge of an opening at the same x positions, centred on x = 0."""
    if kind == "square":
        xs = [-w / 2, w / 2]; return [(x, dy) for x in xs], [(x, dy + h) for x in xs]
    if kind == "round":
        P = [(-w / 2 * math.cos(math.pi * i / seg), h / 2 * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
        return [(x, dy + h / 2 - y) for x, y in P], [(x, dy + h / 2 + y) for x, y in P]
    if kind == "arch":
        r = min(w / 2, h * .6); top = [(-w / 2 * math.cos(math.pi * i / seg), r * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
    elif kind == "pointed":                                       # two arcs, each centred on the other side
        r = min(w * .866, h * .6); k = seg // 2; half = []
        for i in range(k + 1):
            a = math.pi / 3 * i / k; half.append((w / 2 - w * math.cos(a), r * math.sin(a) / math.sin(math.pi / 3)))
        top = half + [(-x, y) for x, y in half[-2::-1]]
    else:
        raise KitError("shape must be square, arch, pointed or round, not '%s'" % kind)
    return [(x, dy) for x, _ in top], [(x, dy + h - r + y) for x, y in top]


def loop(lo, hi): return lo + hi[::-1]


def edge(chain, x):
    for (a, ya), (b, yb) in zip(chain, chain[1:]):
        if a - 1e-9 <= x <= b + 1e-9:
            return ya + (yb - ya) * ((x - a) / (b - a) if b > a else 0)
    return None


def cut_poly(poly, axis, v, keep_low):
    out = []; k = 1 if keep_low else -1
    for a, b in zip(poly, poly[1:] + poly[:1]):
        da, db = k * (a[axis] - v), k * (b[axis] - v)
        if da <= 1e-9:
            out.append(a)
        if (da < -1e-9 and db > 1e-9) or (da > 1e-9 and db < -1e-9):
            t = da / (da - db); out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def inside(poly, x, y):
    r = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            r = not r
    return r


CROSSES = {
    "latin": [(-.09, 0), (.09, 0), (.09, .6), (.32, .6), (.32, .78), (.09, .78), (.09, 1), (-.09, 1), (-.09, .78), (-.32, .78), (-.32, .6), (-.09, .6)],
    "flared": [(-.14, 0), (.14, 0), (.07, .6), (.34, .53), (.34, .81), (.07, .74), (.13, 1), (-.13, 1), (-.07, .74), (-.34, .81), (-.34, .53), (-.07, .6)]}

# ---------------------------------------------------------------- parts: keys and default values. None = required
PLACE = dict(on="", against="", at=0, touch=False, z=0.0, out=0.0, rot=0.0, repeat=0, turn=0)
WALLPART = dict(on=None, at="50%", repeat=0)
PARTS = {
    "room": (dict(size=[6.0, 5.0], height=2.6, wall="plaster", thick=.25, at=[0, 0], attach="", above="", jetty=0.0, base="", base_height=.6, gable="", floor="planks", inner=""), "Four walls with a floor. `attach`:'hall.right' puts it against a wall, `above`:'hall' makes an upper floor of the same size plus `jetty` (its own size is not used)."),
    "gable_roof": (dict(on=None, pitch=45, overhang=.4, ridge="", material="shingles", thick=.14, trim="wood_dark"), "Roof with two slopes. `ridge`: x or y."),
    "spire": (dict(on=None, height=3.0, overhang=.25, sides=4, material="slate"), "Pointed roof. Use a low height for a hip roof. `sides`: 4 or 8."),
    "battlement": (dict(on=None, height=.7, material="stone"), "Flat roof with a castle edge."),
    "door": (dict(WALLPART, size=[1.0, 2.1], shape="square", double=False, material="planks", frame="wood_dark", iron="iron", steps=True, step_material="stone", open=0), "Door with frame, straps and steps down to the ground."),
    "archway": (dict(WALLPART, size=[1.6, 2.4], shape="arch", frame="stone_light"), "Opening without a door. Also cuts through an attached room behind it."),
    "window": (dict(WALLPART, size=[.9, 1.1], sill=1.0, shape="square", pattern="cross", colors=[], frame="wood_dark", ledge=True, hood=False, shutters="", flowers=False, lit=False, sections=8), "`pattern`: plain, cross, diamond, stained, twin, rose."),
    "timber": (dict(on=None, spacing=1.2, rails=[], braces=True, material="wood_dark", width=.16), "Timber frame on one wall ('hall.front') or all walls ('hall')."),
    "buttress": (dict(WALLPART, width=.5, depth=.7, height=.8, material="stone"), "Wall support. `height`: part of the wall height."),
    "chimney": (dict(on=None, at=["50%", "50%"], size=[.7, .7], above=.8, material="stone", stack=False), "`stack`: true starts at the floor of that room, for a stack that comes up from a fireplace below. On a room: at [x%, y%]. On a wall ('hall.left'): at '50%', stands outside."),
    "porch": (dict(WALLPART, size=[2.0, 1.4], height=2.3, pitch=40, material="shingles", posts="wood_dark"), "Small roof on two posts in front of a door."),
    "stall": (dict(PLACE, size=[2.6, 1.8], height=2.1, material="wood_mid", cloth="stripes:#a02020,#e0d8c0", roof="gable", counter=.9, shelf=True), "Market stall. `roof`: gable or slope."),
    "gallery": (dict(PLACE, size=[4.0, 1.6], height=2.4, material="wood_mid", posts=3, railing=["front"], access="ladder"), "Raised platform (tribune) on posts. `access`: ladder, stairs or none, at its right end."),
    "stairs": (dict(PLACE, width=1.0, height=2.4, material="wood_mid", tread=.28, solid=False, railing=False), "Goes up towards the back. `z` is where it starts."),
    "ladder": (dict(PLACE, height=2.6, width=.45, lean=15, material="wood_mid"), "Leans to the back by `lean` degrees."),
    "railing": (dict(PLACE, length=2.0, height=.95, material="wood_mid", spacing=.25), "Along x, centred."),
    "cross": (dict(PLACE, height=1.0, style="latin", thick=.1, material="stone_light"), "`style`: latin, flared, celtic. On a roof: on 'nave.apex_front' or 'tower.apex'."),
    "column": (dict(PLACE, height=3.0, radius=.2, sides=8, material="stone_light"), "Round column with foot and head."),
    "bench": (dict(PLACE, size=[2.0, .45], back=True, material="wood_mid"), "Bench or church pew. You sit looking to the front."),
    "table": (dict(PLACE, size=[1.6, .8], height=.8, solid=False, material="wood_mid"), "`solid`: true makes a block, for an altar or counter."),
    "hatch": (dict(on=None, at=[0, 0], access="ladder", rot=0, width=.8, railing=True, material="wood_mid"), "INSIDE: hole in the floor of an upper room ('on': 'loft') with a ladder or stairs from the room below. `at` = middle of the hole. `rot`: 0, 90, 180, 270; at 0 you climb towards the back."),
    "partition": (dict(on=None, along="y", at="50%", door="50%", span=[], door_size=[.95, 2.0], thick=.12, material="plaster", frame="wood_dark"), "INSIDE: wall that divides a room. `span`: [from, to] in metres makes only a part of it; `door` then counts from the start of that part. `along`: y runs front to back, x runs left to right. `at`: where, from the left or front. `door`: where along it, or \"\" for none."),
    "beams": (dict(on=None, count=4, material="wood_dark"), "INSIDE: ceiling beams under an upper floor."),
    "prop": (dict(PLACE, model=None, height=0.0), "INSIDE: a finished model: bed, bookcase, chair, crate, barrel, sack, pot, tankard, candle_lantern, candle_lantern_lit, oil_lantern."),
    "fireplace": (dict(PLACE, size=[1.6, .65], height=0.0, material="stone", lit=True), "INSIDE: hearth with hood up to the ceiling."),
    "cupboard": (dict(PLACE, size=[1.0, .45], height=1.8, material="wood_mid"), "INSIDE: with two doors."),
    "chest": (dict(PLACE, size=[.9, .5], height=.55, material="wood_mid"), "INSIDE: with round lid and iron bands."),
    "shelf": (dict(PLACE, size=[1.2, .28], boards=2, items="jars", material="wood_mid"), "INSIDE: hangs on a wall. Set `z` (about 1.3). `items`: jars, books, plates or none."),
    "stool": (dict(PLACE, height=.45, material="wood_mid"), "INSIDE: three legs."),
    "rug": (dict(PLACE, size=[1.8, 1.2], material="stripes:#7a2f2f,#b08a50"), "INSIDE: things may stand on it."),
    "candle": (dict(PLACE, height=.22, lit=True), "INSIDE: for a table: 'on': 'table.top'. Gives light."),
    "lantern": (dict(PLACE, drop=.5, lit=True), "INSIDE: hangs from a ceiling: 'on': 'hall.ceiling'. Gives light."),
    "light": (dict(PLACE, power=40.0, color="#ffd9a0"), "INSIDE: invisible lamp."),
    "bar": (dict(PLACE, **{"from": None, "to": None}, size=[.1, .1], sides=4, material="wood_mid"), "SHAPE TOOL: beam from point to point."),
    "outline": (dict(PLACE, points=None, thick=.1, material="stone_light"), "SHAPE TOOL: a flat drawing [[x, z], ...] with thickness."),
    "lathe": (dict(PLACE, profile=None, sides=10, material="wood_mid"), "SHAPE TOOL: [[radius, z], ...] from bottom to top, spun round."),
    "sweep": (dict(PLACE, path=None, size=[.1, .1], closed=False, sides=4, material="wood_mid"), "SHAPE TOOL: beam along many points [[x, y, z], ...]."),
}
# size of the finished models: metres high, as they stand
MODELS = dict(bed=1.04, bookcase=1.35, chair=.95, crate=.6, barrel=.9, sack=.55, pot=.4, tankard=.16, candle_lantern=.4, candle_lantern_lit=.42, oil_lantern=.4)
FREE = [k for k, (d, _) in PARTS.items() if "out" in d]
LISTS = dict(size=2, span=None, at=None, colors=None, rails=None, railing=None, points=None, profile=None, path=None)


def number(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


class Room:
    def __init__(s, id, x0, y0, x1, y1, z0, H, t, p):
        s.id, s.x0, s.y0, s.x1, s.y1, s.z0, s.H, s.t, s.p = id, x0, y0, x1, y1, z0, H, t, p
        s.used = {w: [] for w in WALLS}; s.holes = {w: [] for w in WALLS}; s.roof = None; s.child = None; s.att = None; s.zones = []; s.cut = []

    def wall(s, w):
        """Frame at the left end of the wall seen from outside: x right along it, y into the building."""
        x0, y0, x1, y1, z = s.x0, s.y0, s.x1, s.y1, s.z0
        return {"front": (Frame((x0, y0, z)), x1 - x0), "right": (Frame((x1, y0, z), (0, 1, 0), (-1, 0, 0)), y1 - y0),
                "back": (Frame((x1, y1, z), (-1, 0, 0), (0, -1, 0)), x1 - x0), "left": (Frame((x0, y1, z), (0, -1, 0), (1, 0, 0)), y1 - y0)}[w]

    def rise(s):
        return (s.y1 - s.y0 if s.roof["ridge"] == "x" else s.x1 - s.x0) / 2 * math.tan(math.radians(s.roof["pitch"])) if s.roof and "pitch" in s.roof else 0

    def gabled(s, w):
        return bool(s.rise()) and (w in ("front", "back")) == (s.roof["ridge"] == "y")

    def under(s, x, y):
        """Height of the ceiling above the room's floor level at a place."""
        if not s.rise():
            return s.H
        d = min(y - s.y0, s.y1 - y) if s.roof["ridge"] == "x" else min(x - s.x0, s.x1 - x); return s.H + d * math.tan(math.radians(s.roof["pitch"]))

    def top(s, w, u):
        L = s.wall(w)[1]; return s.H + (min(u, L - u) * math.tan(math.radians(s.roof["pitch"])) if s.gabled(w) else 0)


class Kit:
    def __init__(self, spec, library, models=None):
        self.lib = library; self.models = models or {}; self.lights = []; self.props = []; self.solid = []; self.spot = {}; self.err = []; self.rooms = {}; self.out = []; self.doors = []; self.feet = []; self.glass = {}; self.names = set()
        if not isinstance(spec, dict) or not isinstance(spec.get("parts"), list) or not spec["parts"]:
            raise KitError("the file needs a \"parts\" list")
        bad = set(spec) - {"kind", "floor_above", "parts", "note"}
        if bad:
            raise KitError("unknown key at the top: %s. Allowed: kind, floor_above, parts, note" % ", ".join(sorted(bad)))
        self.kind = spec.get("kind", "building")
        if self.kind not in ("building", "prop"):
            raise KitError("kind must be building or prop")
        self.parts = [self.read(p, i, i + 1) for i, p in enumerate(spec["parts"])]
        self.stop()
        for step in (self.make_rooms, self.set_roofs, self.reserve, self.build):
            for p in self.parts:
                try:
                    step(p)
                except KitError as e:
                    self.err.append("%s: %s" % (p["id"], e))
            self.stop()
        for d in self.doors:                                      # steps start in front of a porch
            d["out"] = max([p["size"][1] for p in self.parts if p["part"] == "porch" and p["on"] == d["room"] + "." + d["wall"] and abs(p["where"][0] - d["u"]) < p["size"][0] / 2] + [0])
        for r in self.rooms.values():
            self.emit(r.id, lambda m, r=r: self.room_mesh(m, r))

    def stop(self):
        if self.err:
            raise KitError("\n".join(self.err[:8]))

    # ---- reading and checking
    def read(self, p, i, label, free_only=False):
        tag = "part %s" % label
        try:
            if not isinstance(p, dict) or "part" not in p:
                raise KitError("needs a \"part\" name")
            k = p["part"]; custom = k in self.lib; tag = str(p.get("id") or "%s%d" % (k, i + 1))
            if k not in PARTS and not custom:
                near = difflib.get_close_matches(str(k), list(PARTS) + list(self.lib), 3)
                raise KitError("there is no part '%s'. %s" % (k, "Did you mean: " + ", ".join(near) if near else "Run `parts`."))
            if free_only and k not in FREE:
                raise KitError("'%s' cannot be used inside a saved part" % k)
            keys = dict(PLACE, scale=1.0) if custom else PARTS[k][0]
            q = dict(keys); q.update(part=k, id=tag, custom=custom)
            for a, v in p.items():
                if a in ("part", "id", "note"):
                    continue
                if a not in keys:
                    near = difflib.get_close_matches(a, list(keys), 1)
                    raise KitError("unknown key '%s'. %s" % (a, "Did you mean '%s'?" % near[0] if near else "Allowed: " + ", ".join(keys)))
                d = keys[a]
                if a not in ("at", "repeat") and d is not None:
                    want = "true or false" if isinstance(d, bool) else "a number" if number(d) else "a list" if isinstance(d, list) else "text"
                    good = isinstance(v, bool) if isinstance(d, bool) else number(v) if number(d) else isinstance(v, list) if isinstance(d, list) else isinstance(v, str)
                    if not good:
                        raise KitError("'%s' must be %s" % (a, want))
                if a == "size" and not (isinstance(v, list) and len(v) == 2 and all(number(x) and x > 0 for x in v)):
                    raise KitError("'size' must be two positive numbers, for example [6, 5]")
                if a in ("height", "width", "depth", "thick", "radius", "tread", "spacing", "scale", "length") and (v < 0 or (v == 0 and d != 0)):
                    raise KitError("'%s' must be more than 0" % a)
                if a == "sides" and not 3 <= v <= 32:
                    raise KitError("'sides' must be 3 to 32")
                if a in ("from", "to") and not (isinstance(v, list) and len(v) == 3 and all(map(number, v))):
                    raise KitError("'%s' must be [x, y, z]" % a)
                if a in ("points", "profile", "path"):
                    n = 3 if a == "path" else 2; least = 3 if a == "points" else 2
                    if not (isinstance(v, list) and len(v) >= least and all(isinstance(t, list) and len(t) == n and all(map(number, t)) for t in v)):
                        raise KitError("'%s' must be a list of at least %d points with %d numbers each" % (a, least, n))
                q[a] = v
            miss = [a for a, d in keys.items() if d is None and a not in p]
            if miss:
                raise KitError("missing key: " + ", ".join(miss))
            for a in ("material", "wall", "base", "gable", "floor", "inner", "frame", "iron", "trim", "cloth", "shutters", "step_material"):
                if q.get(a):
                    self.material(q[a])
            if k == "porch":
                self.material(q["posts"])
            if "pitch" in q and not 15 <= q["pitch"] <= 75:
                raise KitError("'pitch' must be 15 to 75 degrees")
            if not tag.replace("_", "a").isalnum() or tag in ("foundation", "steps"):
                raise KitError("an id has letters, numbers and _ only, and is not 'foundation' or 'steps'")
            if q["id"] in self.names:
                raise KitError("the id '%s' is used twice" % q["id"])
            if not free_only:
                self.names.add(q["id"])
            return q
        except KitError as e:
            self.err.append("%s: %s" % (tag, e)); return dict(part="?", id=tag)

    def material(self, m):
        base, _, col = m.partition(":")
        if base not in MATERIALS:
            raise KitError("there is no material '%s'. Use: %s" % (base, ", ".join(MATERIALS)))
        for c in col.split(",") if col else []:
            if not (len(c) == 7 and c[0] == "#" and all(h in "0123456789abcdefABCDEF" for h in c[1:])):
                raise KitError("a colour looks like cloth:#a02020, not '%s'" % m)

    def room(self, name):
        if name not in self.rooms:
            raise KitError("there is no room '%s'. Rooms: %s" % (name, ", ".join(self.rooms) or "none; list the room first"))
        return self.rooms[name]

    def wall_of(self, on):
        r, _, w = on.partition("."); room = self.room(r)
        if w not in WALLS:
            raise KitError("'on' must name a wall, for example '%s.front' (front, right, back, left)" % r)
        return room, w

    @staticmethod
    def pos(v, L):
        if isinstance(v, str) and v.endswith("%"):
            try:
                return float(v[:-1]) / 100 * L
            except ValueError:
                pass
        if number(v):
            return float(v)
        raise KitError("position must be metres (2.5) or a part of the length (\"25%\")")

    def spots(self, p, L):
        if p["repeat"]:
            if not isinstance(p["repeat"], int) or not 1 <= p["repeat"] <= 60:
                raise KitError("'repeat' must be a whole number, 1 to 60")
            return [L * (i + .5) / p["repeat"] for i in range(p["repeat"])]
        return [self.pos(v, L) for v in (p["at"] if isinstance(p["at"], list) else [p["at"]])]

    # ---- rooms and roofs
    def make_rooms(self, p):
        if p["part"] != "room":
            return
        w, d = p["size"]; z = 0.0; att = None
        if p["height"] < 1.8 or min(w, d) < 1.2:
            raise KitError("a room is at least 1.2 m wide and 1.8 m high")
        if p["attach"] and p["above"]:
            raise KitError("use `attach` or `above`, not both")
        if p["above"]:
            b = self.room(p["above"]); j = p["jetty"]; z = b.z0 + b.H + .18
            if b.child:
                raise KitError("'%s' already has a room above it" % b.id)
            x0, x1, y0, y1 = b.x0 - j, b.x1 + j, b.y0 - j, b.y1 + j; b.child = p["id"]
        elif p["attach"]:
            b, wn = self.wall_of(p["attach"]); F, L = b.wall(wn); u = self.pos(p["at"] if p["at"] != [0, 0] else "50%", L); side = wn in ("left", "right")
            deep, wide = (w, d) if side else (d, w); c = F.p((u, -(deep / 2 - .03), 0)); x0, x1, y0, y1 = c[0] - w / 2, c[0] + w / 2, c[1] - d / 2, c[1] + d / 2; z = b.z0; att = (b, wn, u, wide)
        else:
            if not (isinstance(p["at"], list) and len(p["at"]) == 2 and all(map(number, p["at"]))):
                raise KitError("a room's `at` is its centre [x, y] in metres")
            x, y = p["at"]; x0, x1, y0, y1 = x - w / 2, x + w / 2, y - d / 2, y + d / 2
        for o in self.rooms.values():
            if abs(o.z0 - z) < .5 and min(x1, o.x1) - max(x0, o.x0) > .1 and min(y1, o.y1) - max(y0, o.y0) > .1:
                raise KitError("overlaps room '%s'. Use `attach` to put it against a wall" % o.id)
        r = Room(p["id"], x0, y0, x1, y1, z, p["height"], p["thick"], p); self.rooms[r.id] = r; r.att = att
        if att:
            b, wn, u, wide = att
            b.used[wn].append((u - wide / 2, u + wide / 2, 0, r.H, "room '%s'" % r.id))
            opp = WALLS[(WALLS.index(wn) + 2) % 4]; L = r.wall(opp)[1]; b.att_side = wn; r.back = opp
        if z == 0:
            self.feet.append((x0, y0, x1, y1))

    def set_roofs(self, p):
        if p["part"] not in ("gable_roof", "spire", "battlement"):
            return
        r = self.room(p["on"])
        if r.child:
            raise KitError("'%s' has a room above it. Put the roof on '%s'" % (r.id, r.child))
        if r.roof:
            raise KitError("'%s' already has a roof" % r.id)
        if p["part"] == "gable_roof":
            if not p["ridge"]:
                p["ridge"] = ("y" if r.att[1] in ("front", "back") else "x") if r.att else ("x" if r.x1 - r.x0 >= r.y1 - r.y0 else "y")
            if p["ridge"] not in ("x", "y"):
                raise KitError("'ridge' must be x or y")
        r.roof = p

    # ---- things on walls: check the space first
    def claim(self, room, w, u0, u1, v0, v1, what, top=True):
        L = room.wall(w)[1]
        if u0 < .1 or u1 > L - .1:
            raise KitError("does not fit on %s.%s: the wall is %.2f m long, this needs %.2f to %.2f m. Use `at` between %.2f and %.2f" % (room.id, w, L, u0, u1, (u1 - u0) / 2 + .1, L - (u1 - u0) / 2 - .1)
                           if u1 - u0 < L - .2 else "is wider (%.2f m) than the wall %s.%s (%.2f m)" % (u1 - u0, room.id, w, L))
        limit = min(room.top(w, u0), room.top(w, u1)) - .08
        if top and v1 > limit:
            raise KitError("is too high for %s.%s: top is at %.2f m, the wall allows %.2f m there" % (room.id, w, v1, limit))
        if room.att and w == room.back:
            b = room.att[0]
            if v0 < b.H + b.rise():
                raise KitError("%s.%s is against '%s' there. Use another wall, or an `archway`" % (room.id, w, b.id))
        for a0, a1, b0, b1, other in room.used[w]:
            if u0 < a1 - .01 and u1 > a0 + .01 and v0 < b1 - .01 and v1 > b0 + .01:
                raise KitError("overlaps %s on %s.%s. %s" % (other, room.id, w, self.free(room, w, u1 - u0, v0, v1)))
        room.used[w].append((u0, u1, v0, v1, what))

    def free(self, room, w, wide, v0, v1):
        L = room.wall(w)[1]; r = []; x = wide / 2 + .1; start = None
        while x <= L - wide / 2 - .1 + .001:
            ok = not any(x - wide / 2 < a1 and x + wide / 2 > a0 and v0 < b1 and v1 > b0 for a0, a1, b0, b1, _ in room.used[w])
            if ok and start is None:
                start = x
            if not ok and start is not None:
                r.append((start, x - .05)); start = None
            x += .05
        if start is not None:
            r.append((start, x - .05))
        return "Free `at` values: " + ", ".join("%.2f to %.2f" % q for q in r) if r else "There is no free space of this size on that wall"

    def zone(self, r, F, x0, x1, y0, y1, z0, z1, what):
        """Space inside room r that furniture must keep free."""
        q = [F.p(v) for v in ((x0, y0, z0), (x1, y1, z1))]; r.zones.append(([min(a[i] for a in q) for i in range(3)] + [max(a[i] for a in q) for i in range(3)], what))

    def reserve(self, p):
        k = p["part"]
        if k == "hatch":
            up = self.room(p["on"]); low = next((r for r in self.rooms.values() if r.child == up.id), None)
            if not low:
                raise KitError("'on' must be an upper room (made with `above`)")
            if p["rot"] not in (0, 90, 180, 270) or p["access"] not in ("ladder", "stairs"):
                raise KitError("`rot` must be 0, 90, 180 or 270 and `access` ladder or stairs")
            x, y = self.xy(p["at"]); h = up.z0 - low.z0; w = p["width"]
            if p["access"] == "ladder":
                t = math.tan(math.radians(10)); run = h * t; a, b = run - .72, run + .14
            else:
                n = math.ceil(h / .2); run = n * .26; a, b = max(0, (low.H - 1.95) / (h / n) * .26), run
            cx, cy = (up.x0 + up.x1) / 2 + x, (up.y0 + up.y1) / 2 + y; C = Frame((cx, cy, low.z0)).turn(p["rot"]); F = C.at((0, -(a + b) / 2, 0)); q = [F.p((s * (w / 2 + .02), v, 0)) for s in (-1, 1) for v in (a, b)]
            box = (min(v[0] for v in q), min(v[1] for v in q), max(v[0] for v in q), max(v[1] for v in q)); foot = [F.p((s * w / 2, v, 0)) for s in (-1, 1) for v in (0, b)]
            for name, pts in (("the hole", q), ("the %s" % p["access"], foot)):
                if min(v[0] for v in pts) < low.x0 + low.t or max(v[0] for v in pts) > low.x1 - low.t or min(v[1] for v in pts) < low.y0 + low.t or max(v[1] for v in pts) > low.y1 - low.t:
                    raise KitError("%s goes into a wall. It needs %.1f x %.1f m. Move `at` or change `rot`" % (name, w, max(b, run) - min(0, a)))
            room = min(up.under(v[0], v[1]) for v in q[1::2] + [C.o])
            if room < 1.4:
                raise KitError("only %.1f m high under the roof there. Put it closer to the middle" % room)
            up.cut.append(box); p.update(F=F, h=h, run=run, hole=(a, b), low=low); self.zone(up, Frame(), box[0], box[2], box[1], box[3], up.z0 - .1, up.z0 + 1.8, "covers the opening of '%s'" % p["id"])
            self.zone(up, F, -w / 2, w / 2, b, b + .5, h + .05, h + 1.6, "blocks the way off '%s'" % p["id"]); self.zone(low, F, -w / 2, w / 2, -.55, 0, .05, 1.8, "blocks the foot of '%s'" % p["id"]); return
        if k == "partition":
            r = self.room(p["on"])
            if p["along"] not in ("x", "y"):
                raise KitError("`along` must be x or y")
            W, D = r.x1 - r.x0, r.y1 - r.y0; at = self.pos(p["at"], W if p["along"] == "y" else D); L = (D if p["along"] == "y" else W) - 2 * r.t
            if not r.t + .5 < at < (W if p["along"] == "y" else D) - r.t - .5:
                raise KitError("leaves less than 0.5 m on one side")
            F = Frame((r.x0 + at, r.y0 + r.t, r.z0), (0, 1, 0), (-1, 0, 0)) if p["along"] == "y" else Frame((r.x0 + r.t, r.y0 + at, r.z0)); s = p["span"] or [0, L]
            if len(s) != 2 or not 0 <= s[0] < s[1] <= L + .011:
                raise KitError("`span` is [from, to], between 0 and %.2f" % L)
            p.update(G=F, full=L, start=s[0]); F = F.at((s[0], 0, 0)); L = min(s[1], L) - s[0]; p.update(F=F, L=L)
            if p["door"] != "":
                w, h = p["door_size"]; u = self.pos(p["door"], L); p["u"] = u
                if u - w / 2 < .1 or u + w / 2 > L - .1 or h > r.H - .1:
                    raise KitError("its door does not fit: use `door` between %.2f and %.2f" % (w / 2 + .1, L - w / 2 - .1))
                self.zone(r, F, u - w / 2, u + w / 2, -.7, .7, .05, 1.8, "blocks the door in '%s'" % p["id"])
            return
        if k not in ("door", "window", "archway", "buttress", "porch") and not (k == "chimney" and "." in p["on"]):
            return
        r, w = self.wall_of(p["on"]); F, L = r.wall(w); p["where"] = []
        if k == "chimney":
            at = p["at"] if not isinstance(p["at"], list) else "50%"; u = self.pos(at, L); self.claim(r, w, u - p["size"][0] / 2, u + p["size"][0] / 2, 0, r.H, p["id"], False); p["where"] = [u]
            q = [F.p((u + s * p["size"][0] / 2, y, 0)) for s in (-1, 1) for y in (0, -p["size"][1])]; self.feet.append((min(a[0] for a in q), min(a[1] for a in q), max(a[0] for a in q), max(a[1] for a in q))); return
        if k == "porch":
            u = self.pos(p["at"], L); p["where"] = [u]
            if r.z0 or p["repeat"]:
                raise KitError("a porch stands once, on a ground floor wall")
            q = [F.p((u + s * p["size"][0] / 2, y, 0)) for s in (-1, 1) for y in (0, -p["size"][1])]; self.feet.append((min(a[0] for a in q), min(a[1] for a in q), max(a[0] for a in q), max(a[1] for a in q)))
            r.used[w].append((u - p["size"][0] / 2 - .2, u + p["size"][0] / 2 + .2, p["height"] - .1, p["height"] + p["size"][0] / 2 * math.tan(math.radians(p["pitch"])) + .3, p["id"])); return
        for u in self.spots(p, L):
            if k == "buttress":
                self.claim(r, w, u - p["width"] / 2 if u > .4 else .1, u + p["width"] / 2 if u < L - .4 else L - .1, 0, r.H * min(p["height"], 1), p["id"], False)
                q = [F.p((u + s * p["width"] / 2, y, 0)) for s in (-1, 1) for y in (0, -p["depth"])]; self.feet.append((min(a[0] for a in q), min(a[1] for a in q), max(a[0] for a in q), max(a[1] for a in q)))
            else:
                a, h = p["size"]; v = p["sill"] if k == "window" else 0; m = .08 if p["frame"] else 0; sh = a / 2 if p.get("shutters") else 0
                if k == "window" and v < .1:
                    raise KitError("'sill' must be at least 0.1 m")
                if k == "window" and p["shape"] == "round" and abs(a - h) > 1e-6:
                    raise KitError("a round window needs the same width and height")
                lo, hi = shape(p["shape"], a, h)
                hole = ([(u + x, v + y) for x, y in lo], [(u + x, v + y) for x, y in hi])
                if k == "archway":
                    hit = [c for c in self.rooms.values() if c.att and ((c.att[0] is r and c.att[1] == w and abs(u - c.att[2]) < c.att[3] / 2) or (c is r and c.back == w))]
                    if hit:                                       # cut both walls
                        c = hit[0]; o, ow = (c, c.back) if c is not r else (r.att[0], r.att[1]); G, OL = o.wall(ow); q = F.p((u, 0, 0)); ou = dot(sub(q, G.o), G.x)
                        if ou - a / 2 < .3 or ou + a / 2 > OL - .3 or u - a / 2 < .3 or u + a / 2 > L - .3 or h > min(o.H, r.H) - .1:
                            raise KitError("the archway does not fit in both walls")
                        r.holes[w].append(hole); o.holes[ow].append(([(ou + x, y) for x, y in lo], [(ou + x, y) for x, y in hi])); p["where"].append(u)
                        self.zone(r, F, u - a / 2, u + a / 2, r.t, r.t + .6, .05, 1.8, "blocks '%s'" % p["id"]); self.zone(o, G, ou - a / 2, ou + a / 2, o.t, o.t + .6, .05, 1.8, "blocks '%s'" % p["id"]); continue
                self.claim(r, w, u - a / 2 - m - sh, u + a / 2 + m + sh, max(v - m, 0), v + h + m, "'%s'" % p["id"]); r.holes[w].append(hole)
                self.zone(r, F, u - a / 2, u + a / 2, r.t, r.t + (.3 if k == "window" else .8), v + .05, v + (h if k == "window" else 1.8), ("covers" if k == "window" else "blocks") + " '%s'" % p["id"])
            p["where"].append(u)
            if k == "door" and p["steps"] and r.z0 == 0:
                self.doors.append(dict(F=F, u=u, w=p["size"][0], room=r.id, wall=w, mat=p["step_material"]))

    # ---- building meshes
    def emit(self, name, fn):
        m = Mesh(); fn(m)
        if m.f:
            self.out.append(dict(name=name, **m.pack()))

    def build(self, p):
        k = p["part"]
        if k in ("room",):
            return
        if p["part"] == "ladder" and p["against"]:
            raise KitError("a ladder between floors is the part `hatch`")
        if k in FREE or p["custom"]:
            def go(m):
                for F in self.frames(p):
                    first = m.g + 1; np = len(self.props); nl = len(self.lights)
                    if p["against"]:
                        F = self.lean_on(p, F)
                    self.free_part(m, F, p); self.inside_check(p, m.solids(first) + [q["box"] for q in self.props[np:]], F)
            return self.emit(p["id"], go)
        self.emit(p["id"], lambda m: getattr(self, "p_" + k)(m, p))

    def room_mesh(self, m, r):
        p = r.p; t = r.t
        for w in WALLS:
            F, L = r.wall(w); holes = r.holes[w]; lift = t * math.tan(math.radians(r.roof["pitch"])) if r.rise() and not r.gabled(w) else 0      # inner face meets the roof
            for a, b, y, n in ((0, L, 0, -1), (t, L - t, t, 1)):
                xs = {a, b} | {x for lo, _ in holes for x, _ in lo if a < x < b} | ({L / 2} if r.gabled(w) else set()); xs = sorted(xs)
                for x0, x1 in zip(xs, xs[1:]):
                    if x1 - x0 < 1e-6:
                        continue
                    mid = (x0 + x1) / 2; act = sorted([h for h in holes if h[0][0][0] < mid < h[0][-1][0]], key=lambda h: edge(h[0], mid))
                    lo = (0, 0); pieces = []
                    for h in act:
                        pieces.append((lo, (edge(h[0], x0), edge(h[0], x1)))); lo = (edge(h[1], x0), edge(h[1], x1))
                    k = lift if n > 0 else 0; pieces.append((lo, (r.top(w, x0) + k, r.top(w, x1) + k)))
                    for (a0, a1), (b0, b1) in pieces:
                        poly = [(x0, a0), (x1, a1), (x1, b1), (x0, b0)]
                        for q, mat in self.bands(poly, r, n):
                            if len(q) >= 3:
                                m.face(F, [(u, y, v) for u, v in q], q, mat, (0, n, 0))
            for lo, hi in holes:                                  # inside faces of each opening
                q = loop(lo, hi); c = (sum(x for x, _ in q) / len(q), sum(y for _, y in q) / len(q))
                for a, b in zip(q, q[1:] + q[:1]):
                    if a[1] < 1e-6 and b[1] < 1e-6:
                        continue
                    n = (c[0] - (a[0] + b[0]) / 2, 0, c[1] - (a[1] + b[1]) / 2)
                    m.face(F, [(a[0], 0, a[1]), (b[0], 0, b[1]), (b[0], t, b[1]), (a[0], t, a[1])], [(0, a[1]), (0, b[1] + (a[0] - b[0]) * .999), (t, b[1] + (a[0] - b[0]) * .999), (t, a[1])], p["wall"], n)
            if not r.gabled(w):
                m.face(F, [(0, 0, r.H), (L, 0, r.H), (L - t, t, r.H + lift), (t, t, r.H + lift)], [(0, 0), (L, 0), (L - t, t), (t, t)], p["wall"], (0, 0, 1))
            else:
                for s0, s1 in ((0, L / 2), (L / 2, L)):
                    i0, i1 = max(s0, t), min(s1, L - t); q = [(s0, 0, r.top(w, s0)), (s1, 0, r.top(w, s1)), (i1, t, r.top(w, i1)), (i0, t, r.top(w, i0))]
                    m.face(F, q, [(a[0], a[1]) for a in q], p["wall"], (0, 0, 1))
        G = Frame()
        if r.z0 > .01:                                            # upper floor: its edge shows as a beam
            a, b = r.z0 - .18, r.z0; m.box(G, (r.x0, r.y0, a), (r.x1, r.y1, b), "wood_dark", "x", "-z +z"); xs = sorted({r.x0, r.x1} | {c[i] for c in r.cut for i in (0, 2)}); ys = sorted({r.y0, r.y1} | {c[i] for c in r.cut for i in (1, 3)})
            for x0, x1 in zip(xs, xs[1:]):
                for y0, y1 in zip(ys, ys[1:]):
                    if not any(c[0] < (x0 + x1) / 2 < c[2] and c[1] < (y0 + y1) / 2 < c[3] for c in r.cut):
                        q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                        for z, n, mat in ((a, -1, "planks"), (b, 1, p["floor"] or "planks")):
                            m.face(G, [(*v, z) for v in q], [(v[1], v[0]) for v in q], mat, (0, 0, n))
            for x0, y0, x1, y1 in r.cut:
                for p0, p1, n in (((x0, y0), (x1, y0), (0, 1, 0)), ((x0, y1), (x1, y1), (0, -1, 0)), ((x0, y0), (x0, y1), (1, 0, 0)), ((x1, y0), (x1, y1), (-1, 0, 0))):
                    l = math.dist(p0, p1); m.face(G, [(*p0, a), (*p1, a), (*p1, b), (*p0, b)], [(0, 0), (0, l), (.18, l), (.18, 0)], "wood_dark", n)
        elif p["floor"]:
            m.box(G, (r.x0 + t, r.y0 + t, 0), (r.x1 - t, r.y1 - t, .04), p["floor"], "x", "-z -x +x -y +y")
        else:
            m.box(G, (r.x0 + t, r.y0 + t, 0), (r.x1 - t, r.y1 - t, .001), "dirt", "x", "-z -x +x -y +y")

    @staticmethod
    def bands(poly, r, n):
        p = r.p; out = [(poly, p["wall"] if n < 0 else p["inner"] or p["wall"])]
        if n < 0 and p["base"]:
            out = [(cut_poly(poly, 1, p["base_height"], True), p["base"]), (cut_poly(poly, 1, p["base_height"], False), p["wall"])]
        if n < 0 and p["gable"] and r.rise():
            top = out.pop(); out += [(cut_poly(top[0], 1, r.H, True), top[1]), (cut_poly(top[0], 1, r.H, False), p["gable"])] if len(top[0]) >= 3 else []
        return out

    def p_gable_roof(self, m, p):
        r = self.room(p["on"]); tan = math.tan(math.radians(p["pitch"])); z = r.z0 + r.H; o, t = p["overhang"], p["thick"] / math.cos(math.radians(p["pitch"]))
        along = r.x1 - r.x0 if p["ridge"] == "x" else r.y1 - r.y0; half = (r.y1 - r.y0 if p["ridge"] == "x" else r.x1 - r.x0) / 2
        F = Frame((r.x0, (r.y0 + r.y1) / 2, z), (0, 1, 0), (1, 0, 0)) if p["ridge"] == "x" else Frame(((r.x0 + r.x1) / 2, r.y0, z))
        rise = half * tan; a, b = -o, along + o                   # frame: x across, y along the ridge
        if r.att and (r.att[1] in ("left", "right")) == (p["ridge"] == "x"):
            q = r.att[0]; ext = 0.0
            if q.roof and q.rise() and not q.gabled(r.att[1]):
                ext = max(0, (z + rise + t - q.z0 - q.H) / math.tan(math.radians(q.roof["pitch"]))) ; ext = min(ext, (q.y1 - q.y0 if p["ridge"] == "y" else q.x1 - q.x0) / 2)
            if (r.back in ("front", "left")):
                a = -ext
            else:
                b = along + ext
        p["ends"] = (F.p((0, a, rise + t)), F.p((0, b, rise + t))); e = half + o; ez = -o * tan; L = math.hypot(e, rise - ez)
        for s in (-1, 1):
            m.face(F, [(s * e, a, ez + t), (s * e, b, ez + t), (0, b, rise + t), (0, a, rise + t)], [(a, 0), (b, 0), (b, L), (a, L)], p["material"], (s * tan, 0, 1))
            m.face(F, [(s * e, a, ez), (s * e, b, ez), (0, b, rise), (0, a, rise)], [(0, a), (0, b), (L, b), (L, a)], p["trim"] or p["material"], (-s * tan, 0, -1))
            m.face(F, [(s * e, a, ez), (s * e, b, ez), (s * e, b, ez + t), (s * e, a, ez + t)], [(0, a), (0, b), (t, b), (t, a)], p["trim"] or p["material"], (s, 0, 0))
            for y, n in ((a, -1), (b, 1)):
                m.face(F, [(s * e, y, ez), (0, y, rise), (0, y, rise + t), (s * e, y, ez + t)], [(0, 0), (0, L), (t, L), (t, 0)], p["trim"] or p["material"], (0, n, 0))
        m.box(F, (-.1, a - .03, rise + t - .06), (.1, b + .03, rise + t + .07), p["trim"] or p["material"], "y")

    def p_spire(self, m, p):
        r = self.room(p["on"]); o = p["overhang"]; z = r.z0 + r.H; cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2; hx, hy = (r.x1 - r.x0) / 2 + o, (r.y1 - r.y0) / 2 + o; F = Frame((cx, cy, z))
        if p["sides"] not in (4, 8):
            raise KitError("'sides' must be 4 or 8")
        base = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]; m.box(F, (-hx, -hy, 0), (hx, hy, .14), "wood_dark", "x"); z0 = .14
        if p["sides"] == 8:                                       # square foot, then eight sides
            k = min(hx, hy) * .586; q = [(-hx + k, -hy), (hx - k, -hy), (hx, -hy + k), (hx, hy - k), (hx - k, hy), (-hx + k, hy), (-hx, hy - k), (-hx, -hy + k)]
            f = min(p["height"] * .2, 1.0); base = [(x * .8, y * .8) for x, y in q]; foot = [(-hx, -hy), (hx, -hy), (hx, -hy), (hx, hy), (hx, hy), (-hx, hy), (-hx, hy), (-hx, -hy)]
            for i in range(8):
                j = (i + 1) % 8; a, b, c, d = foot[i], foot[j], base[j], base[i]; w = max(math.dist(a, b), math.dist(c, d))
                m.face(F, [(*a, z0), (*b, z0), (*c, z0 + f), (*d, z0 + f)], [(0, 0), (w, 0), (w, f * 1.4), (0, f * 1.4)], p["material"], (c[0] + d[0], c[1] + d[1], 1))
            z0 += f
        n = len(base)
        for i in range(n):
            a, b = base[i], base[(i + 1) % n]; w = math.dist(a, b); mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); l = math.hypot(math.hypot(*mid), p["height"] + .14 - z0)
            m.face(F, [(*a, z0), (*b, z0), (0, 0, p["height"] + .14)], [(0, 0), (w, 0), (w / 2, l)], p["material"], (mid[0], mid[1], .1))
        p["ends"] = (F.p((0, 0, p["height"] + .14)),) * 2

    def p_battlement(self, m, p):
        r = self.room(p["on"]); z = r.z0 + r.H; h = p["height"]; x0, x1, y0, y1 = r.x0 - .12, r.x1 + .12, r.y0 - .12, r.y1 + .12; G = Frame(); m.box(G, (x0, y0, z), (x1, y1, z + .2), p["material"], "x")
        p["ends"] = (((x0 + x1) / 2, (y0 + y1) / 2, z + .2),) * 2; big = Room("b", x0, y0, x1, y1, z + .2, h, .3, {})
        for w in WALLS:
            F, L = big.wall(w); m.box(F, (0, 0, 0), (L - .3, .3, h * .4), p["material"], "x", "-z"); n = max(2, round(L / 1.1)); s = L / (2 * n - 1)
            for i in range(n - 1):
                m.box(F, (2 * i * s, 0, h * .4), ((2 * i + 1) * s, .3, h), p["material"], "x", "-z")

    def ring_frame(self, m, F, p, w, h, f, y0, y1, mat, floor=False, grow=0.0):
        g = grow; A = loop(*shape(p["shape"], w + 2 * g, h + (g if floor else 2 * g), dy=0 if floor else -g)); B = loop(*shape(p["shape"], w - 2 * f, h - (f if floor else 2 * f), dy=0 if floor else f)); m.ring(F, A, B, y0, y1, mat)

    def p_door(self, m, p):
        r, wn = self.wall_of(p["on"]); G, _ = r.wall(wn); w, h = p["size"]; f = .09
        for u in p["where"]:
            F = G.at((u, 0, 0)); y = min(.1, r.t * .5)
            if p["frame"]:
                self.ring_frame(m, F, p, w, h, f, -.05, y + .06, p["frame"], True, .08)
            lo, hi = shape(p["shape"], w - 2 * f, h - f); poly = loop(lo, hi); iw = w / 2 - f
            m.box(F, (-w / 2, -.08, 0), (w / 2, r.t, .025), p["step_material"], "x", "-z")
            leaves = [(cut_poly(poly, 0, -.006, True), -iw, 1), (cut_poly(poly, 0, .006, False), iw, -1)] if p["double"] else [(poly, -iw, 1)]
            for q, hinge, s in leaves:
                H = F.at((hinge, y, 0)).turn(-s * p["open"]); q = [(x - hinge, max(z, .02)) for x, z in q]; far = max(q, key=lambda a: abs(a[0]))[0]; m.prism(H, q, 0, .06, p["material"]); top = min(z for x, z in q if z > .5)
                for v in (.18, .82):
                    z = top * v; m.box(H, (min(0, far * .85), -.02, z - .035), (max(0, far * .85), .0, z + .035), p["iron"], "x")
                x = far * .86; m.box(H, (x - .025, -.05, h * .45), (x + .025, 0, h * .45 + .14), p["iron"])

    def p_archway(self, m, p):
        r, wn = self.wall_of(p["on"]); G, _ = r.wall(wn)
        two = any(c.att and ((c.att[0] is r and c.att[1] == wn) or (c is r and c.back == wn)) for c in self.rooms.values())
        for u in p["where"]:
            m.box(G.at((u, 0, 0)), (-p["size"][0] / 2, -.32 if two else -.06, .0), (p["size"][0] / 2, r.t + .02, .038), "stone", "x", "-z")
            if p["frame"]:
                self.ring_frame(m, G.at((u, 0, 0)), p, *p["size"], .1, -.06, r.t + .06, p["frame"], True, .12)

    def p_window(self, m, p):
        r, wn = self.wall_of(p["on"]); G, _ = r.wall(wn); w, h = p["size"]; f = min(.07, w * .12); pat = p["pattern"]; b = max(.035, min(.06, w * .05))
        if pat not in ("plain", "cross", "diamond", "stained", "twin", "rose"):
            raise KitError("'pattern' must be plain, cross, diamond, stained, twin or rose")
        if pat == "rose" and p["shape"] != "round":
            raise KitError("the rose pattern needs \"shape\": \"round\"")
        if pat == "twin" and p["shape"] not in ("arch", "pointed"):
            raise KitError("the twin pattern needs \"shape\": \"pointed\" or \"arch\"")
        for c in p["colors"]:
            self.material("cloth:" + str(c))
        mat = p["frame"] or "wood_dark"; g = "glass:" + "|".join([pat, p["shape"], "%.2f" % w, "%.2f" % h, ",".join(p["colors"]), "lit" if p["lit"] else ""]); self.glass[g] = dict(pattern=pat, w=w, h=h, colors=p["colors"], lit=p["lit"], sections=int(p["sections"]))
        lo, hi = shape(p["shape"], w - 2 * f, h - 2 * f, dy=f); poly = loop(lo, hi)
        for u in p["where"]:
            F = G.at((u, 0, p["sill"])); y = min(.12, r.t * .55); self.ring_frame(m, F, p, w, h, f, -.03, y + .04, mat, False, .06 if p["frame"] else 0)
            m.face(F, [(x, y, z) for x, z in poly], [((x + w / 2) / w * 2, z / h * 2) for x, z in poly], g, (0, -1, 0))
            m.face(F, [(x, y + .02, z) for x, z in poly], [((x + w / 2) / w * 2, z / h * 2) for x, z in poly], g, (0, 1, 0))
            y0, y1 = y - .05, y + .01
            if pat == "cross":
                m.box(F, (-b / 2, y0, edge(lo, 0) if len(lo) > 2 else f), (b / 2, y1, edge(hi, 0) if len(hi) > 2 else h - f), mat); z = min(h * .58, hi[0][1]) if p["shape"] != "round" else h / 2
                m.box(F, (-w / 2 + f, y0, z - b / 2), (w / 2 - f, y1, z + b / 2), mat, "x")
            elif pat == "twin":
                iw = w - 2 * f; sw = iw / 2; rise = h - f - hi[0][1]; sh = hi[0][1] - f + min(sw * .866, rise * .5)
                for s in (-1, 1):
                    A = [(x + s * sw / 2, z) for x, z in loop(*shape(p["shape"], sw + b * .6, sh, dy=f))]; B = [(x + s * sw / 2, z) for x, z in loop(*shape(p["shape"], sw - b, sh - b, dy=f))]; m.ring(F, A, B, y0, y1, mat)
                best = (0, 0)
                for i in range(1, 40):                            # biggest circle that fits above the two arches
                    cz = f + sh * .8 + (h - f - sh * .8 - f) * i / 40; R = min(math.dist((0, cz), self.near((0, cz), a, c)) for a, c in zip(poly, poly[1:] + poly[:1]))
                    for s in (-1, 1):
                        Q = [(x + s * sw / 2, z) for x, z in loop(*shape(p["shape"], sw, sh, dy=f))]
                        R = min(R, *(math.dist((0, cz), self.near((0, cz), a, c)) for a, c in zip(Q, Q[1:] + Q[:1]))) if not inside(Q, 0, cz) else 0
                    best = max(best, (R, cz))
                R, cz = best
                if R > .08:
                    m.ring(F, loop(*shape("round", 2 * R + b * .5, 2 * R + b * .5, 12, cz - R - b * .25)), loop(*shape("round", 2 * R - b, 2 * R - b, 12, cz - R + b / 2)), y0, y1, mat)
            elif pat == "rose":
                n = int(p["sections"]); R = w / 2 - f; C = F.at((0, 0, h / 2))
                if not 4 <= n <= 16:
                    raise KitError("'sections' must be 4 to 16")
                c = R * .28; circ = lambda q: loop(*shape("round", 2 * q, 2 * q, 12, -q)); m.ring(C, circ(c + b / 2), circ(c - b / 2), y0, y1, mat); k = R * math.sin(math.pi / n) / (1 + math.sin(math.pi / n)) * .96
                for i in range(n):
                    a = 2 * math.pi * i / n + math.pi / 2; d = (math.cos(a), math.sin(a)); e = a + math.pi / n; m.bar(C, (d[0] * c, (y0 + y1) / 2, d[1] * c), (d[0] * R, (y0 + y1) / 2, d[1] * R), b, y1 - y0, mat, (0, 1, 0))
                    q = (math.cos(e) * (R - k), math.sin(e) * (R - k)); sh = lambda t: [(x + q[0], z + q[1]) for x, z in loop(*shape("round", 2 * t, 2 * t, 8, -t))]; m.ring(C, sh(k), sh(k - b * .8), y0 + .004, y1 - .004, mat)
            if p["ledge"] and p["shape"] != "round":
                m.box(F, (-w / 2 - .12, -.12, -.12), (w / 2 + .12, .02, -.03), mat, "x")
            if p["hood"]:
                self.ring_hood(m, F, p, w, h, mat)
            if p["shutters"]:
                for s in (-1, 1):
                    x0, x1 = sorted((s * (w / 2 + .07), s * (w + .05))); m.box(F, (x0, -.05, 0), (x1, 0, h), p["shutters"])
                    for v in (.2, .8):
                        m.box(F, (x0, -.075, h * v - .04), (x1, -.05, h * v + .04), "wood_dark", "x")
            if p["flowers"]:
                m.box(F, (-w / 2, -.3, -.3), (w / 2, -.12, -.12), "wood_mid", "x"); n = max(3, int(w / .16))
                for i in range(n):
                    x = -w / 2 + w * (i + .5) / n; c = ("#c03030", "#e0c040", "#d070a0")[i % 3]; m.lathe(F.at((x, -.21, -.14)), [(0, 0), (.09, .05), (.06, .13), (0, .15)], 5, "cloth:#3f7a35"); m.lathe(F.at((x, -.23, -.02)), [(0, 0), (.05, .03), (0, .07)], 5, "cloth:" + c)

    def ring_hood(self, m, F, p, w, h, mat):
        A, B = [shape(p["shape"], w + 2 * g, h + g, dy=0)[1] for g in (.2, .1)]
        m.ring(F, B + A[::-1], [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(B + A[::-1], A + B[::-1])], -.1, 0, mat)

    @staticmethod
    def near(p, a, b):
        d = (b[0] - a[0], b[1] - a[1]); l = d[0] ** 2 + d[1] ** 2; t = max(0, min(1, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / l)) if l else 0; return a[0] + d[0] * t, a[1] + d[1] * t

    def p_timber(self, m, p):
        rn, _, wn = p["on"].partition("."); r = self.room(rn); walls = [self.wall_of(p["on"])[1]] if wn else [w for w in WALLS if not (r.att and w == r.back)]; b, mat = p["width"], p["material"]; c = -.05
        for w in walls:
            F, L = r.wall(w); used = [(u0, u1, v0, v1) for u0, u1, v0, v1, _ in r.used[w]]
            def seg(u0, u1, v0, v1):                              # a straight beam with gaps at doors and windows
                up = v1 - v0 > u1 - u0; cuts = sorted(((q[2], q[3]) if up else (q[0], q[1])) for q in used if (q[0] < u1 and q[1] > u0 if up else q[2] < v1 and q[3] > v0)); a, e = (v0, v1) if up else (u0, u1)
                for s, t in cuts + [(e, e)]:
                    if min(s, e) - a > (.3 if up else .12):
                        m.box(F, (u0, c, a) if up else (a, c - .01, v0), (u1, .02, min(s, e)) if up else (min(s, e), .02, v1), mat, "z" if up else "x")
                    a = max(a, t)
            base = r.p["base_height"] if r.p["base"] else 0; rails = [(base, base + b), (r.H - b, r.H)] + [(z - b / 2, z + b / 2) for z in p["rails"] if number(z)]
            for v0, v1 in rails:
                seg(0, L, v0, v1)
            n = max(1, round((L - b) / p["spacing"])); xs = [(L - b) * i / n for i in range(n + 1)]
            for x in xs:
                seg(x, x + b, base + b, r.H - b)
            if p["braces"]:
                for x0, x1, s in ((xs[0] + b, xs[1], 1), (xs[-2] + b, xs[-1], -1)):
                    z0, z1 = base + b, r.H - b
                    if x1 - x0 > .3 and not any(q[0] < x1 and q[1] > x0 and q[2] < z1 and q[3] > z0 for q in used):
                        a, e = ((x0, z0), (x1, z1)) if s < 0 else ((x1, z0), (x0, z1)); m.bar(F, (a[0], c / 2 + .008, a[1]), (e[0], c / 2 + .008, e[1]), b * .8, .05, mat, (0, 1, 0))
            if r.gabled(w):
                k = L / 2; T = r.top(w, k); seg(k - b / 2, k + b / 2, r.H, T - b * .8)
                for s in (0, 1):
                    q = [(0, r.H), (k, T), (k, T - b * 1.3), (b * 1.3 / math.tan(math.radians(r.roof["pitch"])), r.H)]; m.prism(F, [(u if not s else L - u, v) for u, v in q], c - .005, .02, mat)

    def p_buttress(self, m, p):
        r, wn = self.wall_of(p["on"]); G, _ = r.wall(wn); H = r.H * min(p["height"], 1); d, w = p["depth"], p["width"]; S = [(0, 0), (d, 0), (d, H * .5), (d * .62, H * .62), (d * .62, H * .85), (0, H)]
        for u in p["where"]:
            F = G.at((u, .02, 0)); m.prism(Frame(F.o, tuple(-c for c in F.y), F.x, F.z), S, -w / 2, w / 2, p["material"])

    def p_chimney(self, m, p):
        w, d = p["size"]; mat = p["material"]
        if "." in p["on"]:
            r, wn = self.wall_of(p["on"]); F, _ = r.wall(wn); F = F.at((p["where"][0], -d / 2 + .03, 0)); z0 = 0
        else:
            r = self.room(p["on"])
            if not (isinstance(p["at"], list) and len(p["at"]) == 2):
                raise KitError("`at` must be [x%, y%], for example [\"80%\", \"50%\"]")
            F = Frame((r.x0 + self.pos(p["at"][0], r.x1 - r.x0), r.y0 + self.pos(p["at"][1], r.y1 - r.y0), r.z0)); z0 = .02 if p["stack"] else r.H - .3
        t = r
        while t.child:                                            # up past every floor above
            t = self.rooms[t.child]
        top = t.z0 - r.z0 + t.H + (t.rise() or (t.roof or {}).get("height", 0) * .5) + p["above"]
        first = m.g + 1; m.box(F, (-w / 2, -d / 2, z0), (w / 2, d / 2, top), mat, skip="-z")
        if p["stack"] and "." not in p["on"]:
            self.solid.append((p["id"], r.id, m.solids(first)))
        m.box(F, (-w / 2 - .08, -d / 2 - .08, top), (w / 2 + .08, d / 2 + .08, top + .14), mat); m.box(F, (-w / 4, -d / 4, top + .14), (w / 4, d / 4, top + .32), "brick")

    def p_porch(self, m, p):
        r, wn = self.wall_of(p["on"]); G, _ = r.wall(wn); F = G.at((p["where"][0], 0, 0)); w, d = p["size"]; h = p["height"]
        m.box(F, (-w / 2, -d, 0), (w / 2, 0, .04), "planks", "x", "-z")
        for s in (-1, 1):
            x = s * (w / 2 - .1); m.box(F, (x - .07, -d + .03, .04), (x + .07, -d + .17, h - .12), p["posts"]); m.box(F, (x - .06, -d, h - .12), (x + .06, 0, h), p["posts"], "y"); m.bar(F, (x, -d + .1, h - .55), (x - s * .45, -d + .1, h - .1), .09, .08, p["posts"], (0, 1, 0))
        m.box(F, (-w / 2, -d + .03, h - .13), (w / 2, -d + .17, h + .01), p["posts"], "x"); c = self.rooms.get(r.child); out = 0
        if c and h + (w / 2 + .2) * math.tan(math.radians(p["pitch"])) > c.z0 - .18:      # stop at an upper floor that sticks out, not inside it
            out = max(0, {"front": r.y0 - c.y0, "back": c.y1 - r.y1, "left": r.x0 - c.x0, "right": c.x1 - r.x1}[wn]); out += -.02 if out else 0
        self.canopy(m, F.at((0, -(d + out) / 2, h)), w, d - out, p["pitch"], p["material"], p["posts"], .2, .08, True)

    @staticmethod
    def canopy(m, F, w, d, pitch, mat, trim, o, t, flush=False):
        """Two slopes, ridge front to back, centred on the frame."""
        tan = math.tan(math.radians(pitch)); e = w / 2 + o; z0 = -o * tan; z1 = w / 2 * tan; L = math.hypot(e, z1 - z0); a, b = -d / 2 - o, d / 2 + (0 if flush else o)
        for s in (-1, 1):
            for dz, n in ((t, 1), (0, -1)):
                m.face(F, [(s * e, a, z0 + dz), (s * e, b, z0 + dz), (0, b, z1 + dz), (0, a, z1 + dz)], [(a, 0), (b, 0), (b, L), (a, L)], mat, (s * tan * n, 0, n))
            m.face(F, [(s * e, a, z0), (s * e, b, z0), (s * e, b, z0 + t), (s * e, a, z0 + t)], [(a, 0), (b, 0), (b, t), (a, t)], trim or mat, (s, 0, 0))
            for y, n in ((a, -1), (b, 1)):
                m.face(F, [(s * e, y, z0), (0, y, z1), (0, y, z1 + t), (s * e, y, z0 + t)], [(0, 0), (0, L), (t, L), (t, 0)], trim or mat, (0, n, 0))
        for y in (-d / 2 + .02,) if flush else (-d / 2 + .02, d / 2 - .06):
            m.prism(F, [(-w / 2, 0), (w / 2, 0), (0, z1)], y, y + .04, trim or mat)

    # ---- inside
    def lean_on(self, p, F):
        """Back to the wall, front into the room. F is already at the right place along the wall."""
        t = Mesh(); np, nl = len(self.props), len(self.lights); self.free_part(t, Frame().turn(p["rot"]), p); B = t.solids() + [q["box"] for q in self.props[np:]]; del self.props[np:], self.lights[nl:]
        return F.at((0, -max(b[4] for b in B) - .02, 0)).turn(p["rot"]) if B else F

    def inside_check(self, p, boxes, F):
        """Furniture must stay in the room, off other furniture, and away from doors and windows."""
        name = p["against"] or p["on"]; rn, _, where = name.partition(".")
        if where == "top":
            rn = self.spot[rn]["room"]
        if rn not in self.rooms or not (p["against"] or where in ("floor", "top", "ceiling", "")) or not boxes:
            return
        r = self.rooms[rn]; e = .03; all_ = [min(b[i] for b in boxes) for i in range(3)] + [max(b[i + 3] for b in boxes) for i in range(3)]
        self.spot.setdefault(p["id"], dict(room=rn, boxes=boxes, F=Frame(((all_[0] + all_[3]) / 2, (all_[1] + all_[4]) / 2, 0), F.x, F.y, (0, 0, 1))))
        if p["touch"]:
            return
        lim = (r.x0 + r.t, r.y0 + r.t, r.x1 - r.t, r.y1 - r.t); over = [n for n, d in (("left", lim[0] - all_[0]), ("front", lim[1] - all_[1]), ("right", all_[3] - lim[2]), ("back", all_[4] - lim[3])) if d > e]
        if over:
            raise KitError("goes %.2f m into the %s wall of '%s'. The room is %.1f x %.1f m inside" % (max(lim[0] - all_[0], lim[1] - all_[1], all_[3] - lim[2], all_[4] - lim[3]), over[0], rn, lim[2] - lim[0], lim[3] - lim[1]))
        for b in boxes:
            roof = min(r.under(x, y) for x in (max(b[0], r.x0), min(b[3], r.x1)) for y in (max(b[1], r.y0), min(b[4], r.y1)))
            if b[5] - r.z0 > roof + e:
                raise KitError("is too high: the ceiling of '%s' is %.2f m there" % (rn, roof))
        hit = lambda a, b: all(a[i] < b[i + 3] - e and b[i] < a[i + 3] - e for i in range(3))
        solid = [b for b in boxes if b[5] - b[2] > .06 or where == "top"]
        for z, what in r.zones:
            if any(hit(b, z) for b in solid):
                raise KitError("%s. Move it to another place" % what)
        for other, oroom, ob in self.solid:
            if oroom == rn and any(hit(a, b) for a in solid for b in ob):
                raise KitError("goes through '%s'. Move one of them, or set \"touch\": true if you want this" % other)
        if not p["against"] and (p["part"] in ("chest", "cupboard", "fireplace", "shelf") or p.get("model") == "bookcase"):
            i = 0 if abs(F.y[0]) > abs(F.y[1]) else 1; free = (all_[i] - lim[i]) if F.y[i] > 0 else (lim[i + 2] - all_[i + 3])
            if free < .45:
                raise KitError("its front looks at the wall, %.2f m away. Turn it with `rot` (180 = the other way), or use `against`" % free)
        self.solid.append((p["id"], rn, solid))

    def p_hatch(self, m, p):
        F, h, w, (a, b), mat = p["F"], p["h"], p["width"], p["hole"], p["material"]; first = m.g + 1
        if p["access"] == "ladder":
            self.f_ladder(m, F.at((0, 0, .02)), dict(height=h + .85, width=w - .28, lean=10, material=mat))
        else:
            self.f_stairs(m, F.at((0, 0, .02)), dict(height=h - .02, width=w - .04, tread=.26, solid=False, railing=False, material=mat))
        self.solid.append((p["id"], p["low"].id, [q for q in m.solids(first)]))
        if p["railing"]:
            f2 = m.g + 1; q = dict(height=.85, spacing=.22, material=mat)
            for s in (-1, 1):
                self.f_railing(m, F.at((s * (w / 2 + .08), (a + b) / 2, h)).turn(90), dict(q, length=b - a + .06))
            if p["access"] == "ladder" or a > .3:
                self.f_railing(m, F.at((0, a - .08, h)), dict(q, length=w + .2))
            self.solid.append((p["id"], p["on"], m.solids(f2)))

    def p_partition(self, m, p):
        r = self.room(p["on"]); F, L, t, mat = p["F"], p["L"], p["thick"], p["material"]; o = F.p((L / 2, 0, 0)); across = r.rise() and (r.roof["ridge"] == "y") != (p["along"] == "y"); H = r.H if across or not r.rise() else r.under(o[0], o[1]); first = m.g + 1
        if p["door"] == "":
            m.box(F, (0, -t / 2, .03), (L, t / 2, H), mat)
        else:
            u, (w, h) = p["u"], p["door_size"]
            for a, b, z in ((0, u - w / 2, .03), (u + w / 2, L, .03), (u - w / 2, u + w / 2, h)):
                m.box(F, (a, -t / 2, z), (b, t / 2, H), mat)
            for s in (-1, 1):
                x = u + s * (w / 2 + .01); m.box(F, (x - .05, -t / 2 - .03, .03), (x + .05, t / 2 + .03, h + .05), p["frame"])
            m.box(F, (u - w / 2 - .1, -t / 2 - .035, h), (u + w / 2 + .1, t / 2 + .035, h + .1), p["frame"], "x")
        if across:
            tan = math.tan(math.radians(r.roof["pitch"])); A, M, z = p["start"], p["full"], lambda x: H + r.t * tan + min(x, p["full"] - x) * 2 / p["full"] * (r.rise() - r.t * tan); m.prism(p["G"], [(A, H), (A + L, H)] + [(x, z(x)) for x in sorted({A, A + L} | ({M / 2} if A < M / 2 < A + L else set()), reverse=True)], -t / 2, t / 2, mat)
        self.solid.append((p["id"], r.id, m.solids(first)))

    def p_beams(self, m, p):
        r = self.room(p["on"]); n = int(p["count"])
        if not r.child or not 1 <= n <= 20:
            raise KitError("needs a room with an upper floor, and `count` 1 to 20")
        W, D = r.x1 - r.x0, r.y1 - r.y0; z = r.z0 + r.H; cut = self.rooms[r.child].cut
        for i in range(n):
            if W >= D:
                x = r.x0 + W * (i + .5) / n; S = [(r.y0 + r.t, r.y1 - r.t)]; hit = [(c[1], c[3]) for c in cut if c[0] - .1 < x < c[2] + .1]
            else:
                x = r.y0 + D * (i + .5) / n; S = [(r.x0 + r.t, r.x1 - r.t)]; hit = [(c[0], c[2]) for c in cut if c[1] - .1 < x < c[3] + .1]
            for a, b in hit:                                      # stop at a hatch
                S = [q for s in S for q in ((s[0], min(s[1], a)), (max(s[0], b), s[1])) if q[1] - q[0] > .1]
            for a, b in S:
                m.box(Frame(), (x - .08, a, z - .16) if W >= D else (a, x - .08, z - .16), (x + .08, b, z) if W >= D else (b, x + .08, z), p["material"], "y" if W >= D else "x")

    def lamp(self, F, at, power, color="#ffb060"):
        self.lights.append(dict(pos=F.p(at), power=power, color=color))

    def f_prop(self, m, F, p):
        k = p["model"]; d = self.models.get(k)
        if d is None:
            raise KitError("there is no finished model '%s'. Models: %s" % (k, ", ".join(sorted(self.models)) or "none"))
        h = p["height"] or MODELS.get(k)
        if not h:
            raise KitError("give the real `height` of '%s' in metres" % k)
        s = h / (d["max"][2] - d["min"][2]); q = [F.p((d[a][0] * s, d[b][1] * s, z)) for a in ("min", "max") for b in ("min", "max") for z in (0, h)]
        self.props.append(dict(model=k, id=p["id"], scale=s, o=F.p((0, 0, -d["min"][2] * s)), x=F.x, y=F.y, z=F.z, box=[min(v[i] for v in q) for i in range(3)] + [max(v[i] for v in q) for i in range(3)]))
        if k == "candle_lantern_lit":
            self.lamp(F, (0, 0, h * .5), 12)

    def f_light(self, m, F, p):
        self.material("cloth:" + p["color"]); self.lamp(F, (0, 0, 0), p["power"], p["color"])

    def f_fireplace(self, m, F, p):
        w, d = p["size"]; mat = p["material"]; rn = (p["against"] or p["on"]).partition(".")[0]; r = self.rooms.get(rn); H = p["height"] or (r.H - .06 if r else 2.4)
        if w < 1 or d < .45 or H < 1.5:
            raise KitError("needs at least size [1, 0.45] and 1.5 m height")
        j = .22
        for s in (-1, 1):
            x0, x1 = sorted((s * w / 2, s * (w / 2 - j))); m.box(F, (x0, -d / 2, 0), (x1, d / 2, 1.0), mat)
        m.box(F, (-w / 2 + j, d / 2 - .1, 0), (w / 2 - j, d / 2, 1.0), "brick"); m.box(F, (-w / 2 + j, -d / 2 + .03, 0), (w / 2 - j, d / 2 - .1, .08), "brick", "x"); m.box(F, (-w / 2 - .06, -d / 2 - .08, 1.0), (w / 2 + .06, d / 2, 1.14), "wood_dark", "x")
        m.g += 1; a = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]; b = [(-w * .3, -d * .05), (w * .3, -d * .05), (w * .3, d / 2), (-w * .3, d / 2)]
        for i in range(4):
            k = (i + 1) % 4; u = math.dist(a[i], a[k]); n = (a[k][1] - a[i][1], a[i][0] - a[k][0], .2); m.face(F, [(*a[i], 1.14), (*a[k], 1.14), (*b[k], H), (*b[i], H)], [(0, 1.14), (u, 1.14), (u * .8, H), (u * .2, H)], mat, n)
        for i, (x, y, r_) in enumerate(((-.16, .02, 20), (.14, .0, -25), (0, .06, 80))):
            G = F.at((x, y, .13 + .05 * (i == 2))).turn(r_); m.bar(G, (-.22, 0, 0), (.22, 0, 0), .1, .1, "wood_dark", sides=6)
        if p["lit"]:
            for x, y, h, q in ((0, .03, .42, .15), (-.15, .05, .28, .1), (.15, .02, .32, .1)):
                m.lathe(F.at((x, y, .16)), [(0, 0), (q, .08), (q * .6, h * .55), (0, h)], 6, "fire")
            self.lamp(F, (0, -d / 2 - .15, .55), 60, "#ff8a3c")

    def f_cupboard(self, m, F, p):
        w, d = p["size"]; h, mat = p["height"], p["material"]; m.box(F, (-w / 2, -d / 2 + .03, .06), (w / 2, d / 2, h - .05), mat); m.box(F, (-w / 2 + .04, -d / 2 + .05, 0), (w / 2 - .04, d / 2 - .02, .06), "wood_dark", "x"); m.box(F, (-w / 2 - .04, -d / 2 - .02, h - .05), (w / 2 + .04, d / 2, h), "wood_dark", "x")
        for s in (-1, 1):
            x0, x1 = sorted((s * .012, s * (w / 2 - .04))); m.box(F, (x0, -d / 2, .12), (x1, -d / 2 + .03, h - .12), "planks"); m.box(F, (s * .06 - .015, -d / 2 - .03, h * .5), (s * .06 + .015, -d / 2, h * .5 + .1), "iron")

    def f_chest(self, m, F, p):
        w, d = p["size"]; h, mat = p["height"], p["material"]; b = h * .62; R = [(d / 2 * math.cos(math.pi * i / 6), b + (h - b) * math.sin(math.pi * i / 6)) for i in range(7)]
        m.box(F, (-w / 2, -d / 2, 0), (w / 2, d / 2, b), mat, "x"); G = F.turn(90); m.prism(G, R, -w / 2, w / 2, mat)
        for x in (-w * .3, w * .3):
            m.box(F, (x - .03, -d / 2 - .012, 0), (x + .03, d / 2 + .0, b), "iron"); m.prism(G.at((0, -x, 0)), [(q[0] * 1.03, b + (q[1] - b) * 1.05) for q in R], -.03, .03, "iron")
        m.box(F, (-.05, -d / 2 - .03, b - .08), (.05, -d / 2, b + .05), "gold")

    def f_shelf(self, m, F, p):
        w, d = p["size"]; n = int(p["boards"]); mat = p["material"]
        if p["items"] not in ("jars", "books", "plates", "none") or not 1 <= n <= 5:
            raise KitError("`items` must be jars, books, plates or none, and `boards` 1 to 5")
        for s in (-1, 1):
            x0, x1 = sorted((s * w / 2, s * (w / 2 - .04))); m.box(F, (x0, -d / 2, -.08), (x1, d / 2, .38 * n - .04), mat)
        for i in range(n):
            z = i * .38; m.box(F, (-w / 2 + .04, -d / 2, z), (w / 2 - .04, d / 2, z + .035), mat, "x"); x = -w / 2 + .1; k = i
            while p["items"] != "none" and x < w / 2 - .1:
                k = (k * 7 + 3) % 11; g = F.at((x, .02, z + .035))
                if p["items"] == "jars":
                    r = .045 + .004 * (k % 4); q = .13 + .012 * (k % 5); m.lathe(g, [(0, 0), (r * .8, 0), (r, q * .4), (r * .6, q * .8), (r * .7, q), (0, q)], 7, ("clay", "clay:#6f7f5a", "clay:#c9b48a")[k % 3]); x += .16 + .02 * (k % 3)
                elif p["items"] == "books":
                    t = .035 + .005 * (k % 4); q = .18 + .012 * (k % 6); m.box(g, (0, -.08, 0), (t, .08, q), "cloth:" + ("#6b2a2a", "#2f4a6b", "#3e5a34", "#7a5a2a")[k % 4]); x += t + (.12 if k == 5 else .004)
                else:
                    m.lathe(Frame(g.p((.08, .06, .09)), g.x, g.z, tuple(-c for c in g.y)), [(0, 0), (.05, 0), (.09, .02), (.0, .021)], 10, ("clay:#c9c0a8", "clay")[k % 2]); x += .22

    def f_stool(self, m, F, p):
        h, mat = p["height"], p["material"]; m.lathe(F, [(0, h - .05), (.17, h - .05), (.17, h), (0, h)], 8, mat)
        for i in range(3):
            a = 2 * math.pi * i / 3 + .5; m.bar(F, (math.cos(a) * .15, math.sin(a) * .15, 0), (math.cos(a) * .09, math.sin(a) * .09, h - .05), .045, .045, mat)

    def f_rug(self, m, F, p):
        w, d = p["size"]; m.box(F, (-w / 2, -d / 2, 0), (w / 2, d / 2, .015), p["material"], "x", "-z")

    def f_candle(self, m, F, p):
        h = p["height"]; m.lathe(F, [(0, 0), (.07, 0), (.075, .015), (.02, .02), (.02, h * .3), (.035, h * .35), (0, h * .35)], 8, "gold"); m.lathe(F, [(0, h * .35), (.018, h * .35), (.018, h), (0, h)], 6, "plaster")
        if p["lit"]:
            m.lathe(F, [(0, h), (.014, h + .02), (0, h + .06)], 5, "fire"); self.lamp(F, (0, 0, h + .12), 20)

    def f_lantern(self, m, F, p):
        z = -p["drop"]
        if p["drop"] < .1:
            raise KitError("`drop` must be 0.1 or more")
        m.bar(F, (0, 0, z), (0, 0, 0), .015, .015, "iron"); m.lathe(F, [(0, z), (.03, z), (.13, z - .08), (.13, z - .1), (0, z - .1)], 4, "iron"); m.box(F, (-.1, -.1, z - .36), (.1, .1, z - .33), "iron")
        for x in (-.085, .085):
            for y in (-.085, .085):
                m.box(F, (x - .01, y - .01, z - .33), (x + .01, y + .01, z - .1), "iron")
        m.lathe(F, [(0, z - .33), (.03, z - .33), (.03, z - .22), (0, z - .22)], 6, "plaster")
        if p["lit"]:
            m.lathe(F, [(0, z - .22), (.025, z - .19), (0, z - .13)], 5, "fire"); self.lamp(F, (0, 0, z - .45), 60)

    # ---- free parts
    def frames(self, p):
        on = p["on"]; at = p["at"]; z = p["z"]
        if p["against"]:
            if on:
                raise KitError("use `on` or `against`, not both")
            r, w = self.wall_of(p["against"]); F, L = r.wall(w); F = F.at((self.pos(at if at != 0 else "50%", L), r.t, .04 + z)); F = Frame(F.o, tuple(-c for c in F.x), tuple(-c for c in F.y), F.z); p = dict(p, rot=0, turn=0)
        elif on.partition(".")[2] == "top":
            q = self.spot.get(on.partition(".")[0])
            if not q:
                raise KitError("there is no '%s' inside a room yet. List it before the things on it" % on.partition(".")[0])
            x, y = self.xy(at); F = q["F"].at((x, y, 0)); tops = [b[5] for b in q["boxes"] if b[0] - .01 <= F.o[0] <= b[3] + .01 and b[1] - .01 <= F.o[1] <= b[4] + .01]
            if not tops:
                raise KitError("`at` is beside '%s', not on it. It is measured from its middle" % on.partition(".")[0])
            F = Frame((F.o[0], F.o[1], max(tops) + z), F.x, F.y, F.z)
        elif on.partition(".")[2] == "ceiling":
            r = self.room(on.partition(".")[0]); x, y = self.xy(at); cx, cy = (r.x0 + r.x1) / 2 + x, (r.y0 + r.y1) / 2 + y; F = Frame((cx, cy, r.z0 + r.under(cx, cy) + z))
        elif on:
            rn, _, where = on.partition("."); r = self.room(rn)
            if where in WALLS:
                F, L = r.wall(where); F = F.at((self.pos(at if at != 0 else "50%", L), -p["out"], z))
            elif where in ("apex", "apex_front", "apex_back", "apex_left", "apex_right"):
                if not r.roof:
                    raise KitError("'%s' has no roof" % rn)
                a, b = r.roof["ends"]; q = b if where in ("apex_back", "apex_right") else a if where != "apex" else tuple((i + j) / 2 for i, j in zip(a, b)); F = Frame((q[0], q[1], q[2] - .05 + z))
                if where in ("apex_front", "apex_left"):
                    F = F.at((.0, .15, 0) if where == "apex_front" else (.15, 0, 0))
                if where in ("apex_back", "apex_right"):
                    F = F.at((0, -.15, 0) if where == "apex_back" else (-.15, 0, 0))
            elif where in ("floor", ""):
                x, y = self.xy(at); F = Frame(((r.x0 + r.x1) / 2 + x, (r.y0 + r.y1) / 2 + y, r.z0 + .04 + z))
                if not (r.x0 <= F.o[0] <= r.x1 and r.y0 <= F.o[1] <= r.y1):
                    raise KitError("is outside room '%s'. `at` is measured from the middle of the room" % rn)
            else:
                raise KitError("'on' must be a wall (%s.front), %s.floor, %s.ceiling, %s.apex, %s.apex_front, %s.apex_back or the top of furniture (table.top)" % (rn, rn, rn, rn, rn, rn))
        else:
            x, y = self.xy(at); F = Frame((x, y, z + (at[2] if isinstance(at, list) and len(at) == 3 else 0)))
        F = F.turn(p["rot"]); F = F.turn(p["turn"], "y") if p["turn"] else F; rep = p["repeat"]
        if not rep:
            return [F]
        if not isinstance(rep, dict) or not isinstance(rep.get("count"), int) or not 1 <= rep["count"] <= 100 or set(rep) - {"count", "step", "circle", "axis"} or ("step" in rep) == ("circle" in rep):
            raise KitError("'repeat' looks like {\"count\": 5, \"step\": [0, 1.2, 0]} or {\"count\": 8, \"circle\": 1.5}")
        if "step" in rep:
            s = rep["step"]
            if not (isinstance(s, list) and len(s) == 3 and all(map(number, s))):
                raise KitError("'step' must be [x, y, z]")
            return [F.at(tuple(c * i for c in s)) for i in range(rep["count"])]
        ax = rep.get("axis", "z")
        if ax not in ("x", "y", "z") or not number(rep["circle"]):
            raise KitError("'circle' is a radius in metres, 'axis' is x, y or z")
        return [F.turn(360 * i / rep["count"], ax).at((0, -rep["circle"], 0) if ax == "z" else (0, 0, rep["circle"])) for i in range(rep["count"])]

    @staticmethod
    def xy(at):
        if at == 0:
            return 0, 0
        if isinstance(at, list) and len(at) in (2, 3) and all(map(number, at)):
            return at[0], at[1]
        raise KitError("`at` must be [x, y] or [x, y, z] in metres")

    def free_part(self, m, F, p, depth=0):
        if p["custom"]:
            if depth > 4:
                raise KitError("saved parts use each other in a circle")
            k = p["scale"]; G = Frame(F.o, *[tuple(c * k for c in a) for a in (F.x, F.y, F.z)]); before = len(self.err)
            for i, q in enumerate(self.lib[p["part"]].get("parts", [])):
                q = self.read(q, i, "%d in '%s'" % (i + 1, p["part"]), True)
                if q["part"] == "?":
                    continue
                if q["on"] or q["against"]:
                    raise KitError("'%s' in a saved part cannot use `on` or `against`; use `at`" % q["id"])
                for H in self.frames(q):
                    self.free_part(m, Frame(G.p(H.o), *[G.d(a) for a in (H.x, H.y, H.z)]), q, depth + 1)
            if len(self.err) > before:
                e = self.err[before:]; del self.err[before:]; raise KitError("; ".join(e))
            return
        getattr(self, "f_" + p["part"])(m, F, p)

    def f_bar(self, m, F, p): m.bar(F, tuple(p["from"]), tuple(p["to"]), *p["size"], p["material"], sides=int(p["sides"]))
    def f_outline(self, m, F, p): m.prism(F, [tuple(q) for q in p["points"]], -p["thick"] / 2, p["thick"] / 2, p["material"])

    def f_lathe(self, m, F, p):
        q = [tuple(a) for a in p["profile"]]
        if min(r for r, _ in q) < 0:
            raise KitError("a radius cannot be negative")
        q = ([(0, q[0][1])] if q[0][0] else []) + q + ([(0, q[-1][1])] if q[-1][0] else []); m.lathe(F, q, int(p["sides"]), p["material"])

    def f_sweep(self, m, F, p):
        P = [tuple(q) for q in p["path"]]; n = len(P); w, h = p["size"]; s = int(p["sides"]); rings = []; c = p["closed"]
        prof = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)] if s == 4 else [(w / 2 * math.cos(2 * math.pi * i / s), h / 2 * math.sin(2 * math.pi * i / s)) for i in range(s)]
        up0 = (0, 0, 1) if any(abs(a[0] - b[0]) + abs(a[1] - b[1]) > 1e-6 for a, b in zip(P, P[1:])) and len({round(q[2], 4) for q in P}) == 1 else None
        if up0 is None:                                           # path in a standing plane: keep the profile square to it
            N = (0, 0, 0)
            for a, b in zip(P, P[1:]):
                N = add(N, cross(sub(a, P[0]), sub(b, P[0])))
            up0 = norm(N) if dot(N, N) > 1e-9 else (0, 0, 1)
        for i in range(n):
            a, b = norm(sub(P[i], P[i - 1])) if i or c else None, norm(sub(P[(i + 1) % n], P[i])) if i < n - 1 or c else None; t = norm(add(a, b)) if a and b else a or b
            if t == (0, 0, 0):
                raise KitError("the path turns back on itself or repeats a point")
            up = up0 if abs(dot(t, up0)) < .95 else ((0, 1, 0) if abs(t[1]) < .9 else (1, 0, 0)); x = norm(cross(up, t)); y = cross(t, x); k = 1 / max(.4, dot(t, a or b)); rings.append([add(add(P[i], x, u * k), y, v) for u, v in prof])
        run = 0
        for i in range(n if c else n - 1):
            A, B = rings[i], rings[(i + 1) % n]; l = math.dist(P[i], P[(i + 1) % n]); mid = tuple((a + b) / 2 for a, b in zip(P[i], P[(i + 1) % n]))
            for j in range(len(prof)):
                k = (j + 1) % len(prof); q = [A[j], A[k], B[k], B[j]]; e = math.dist(A[j], A[k]); m.face(F, q, [(j * e, run), (j * e + e, run), (j * e + e, run + l), (j * e, run + l)], p["material"], sub(tuple(sum(a[d] for a in q) / 4 for d in range(3)), mid))
            run += l
        if not c:
            m.face(F, rings[0], prof, p["material"], sub(P[0], P[1])); m.face(F, rings[-1], prof, p["material"], sub(P[-1], P[-2]))

    def f_cross(self, m, F, p):
        h = p["height"]; s = p["style"]
        if s not in ("latin", "flared", "celtic"):
            raise KitError("'style' must be latin, flared or celtic")
        m.prism(F, [(x * h, z * h) for x, z in CROSSES["flared" if s == "flared" else "latin"]], -p["thick"] / 2, p["thick"] / 2, p["material"])
        if s == "celtic":
            C = F.at((0, 0, h * .69)); q = lambda r: loop(*shape("round", 2 * r * h, 2 * r * h, 12, -r * h)); m.ring(C, q(.26), q(.19), -p["thick"] * .35, p["thick"] * .35, p["material"])

    def f_ladder(self, m, F, p):
        h, w, mat = p["height"], p["width"], p["material"]
        if not 0 <= p["lean"] <= 45:
            raise KitError("'lean' must be 0 to 45 degrees")
        k = math.tan(math.radians(p["lean"])); n = max(2, int(h / .3))
        for s in (-1, 1):
            m.bar(F, (s * w / 2, 0, 0), (s * w / 2, h * k, h), .06, .08, mat, (0, 1, 0))
        for i in range(n):
            z = h * (i + .6) / n; m.bar(F, (-w / 2, z * k, z), (w / 2, z * k, z), .045, .045, mat)

    def f_railing(self, m, F, p):
        L, h, mat = p["length"], p["height"], p["material"]; n = max(1, round(L / p["spacing"])); m.box(F, (-L / 2, -.05, h - .07), (L / 2, .05, h), mat, "x"); m.box(F, (-L / 2, -.03, .1), (L / 2, .03, .16), mat, "x")
        for i in range(n + 1):
            x = -L / 2 + L * i / n; e = .045 if i in (0, n) else .022; x = min(max(x, -L / 2 + e), L / 2 - e); m.box(F, (x - e, -e, 0 if e > .03 else .16), (x + e, e, h - .07), mat)

    def f_stairs(self, m, F, p):
        h, w, t, mat = p["height"], p["width"], p["tread"], p["material"]; n = max(1, math.ceil(h / .2)); r = h / n
        for i in range(n):
            m.box(F, (-w / 2, i * t, 0 if p["solid"] else (i + 1) * r - .05), (w / 2, (i + 1) * t + (0 if p["solid"] else .02), (i + 1) * r), mat, "x")
        if not p["solid"]:
            for s in (-1, 1):
                x = s * (w / 2 - .03); m.prism(F.at((x, 0, 0)).turn(90), [(0, 0), (t, 0), (n * t, h - r * .9), (n * t, h - .05), (n * t - t, h - .05), (0, r - .05)], -.03, .03, mat)
        if p["railing"]:
            for s in (-1, 1):
                x = s * (w / 2 - .03); m.bar(F, (x, t / 2, r + .9), (x, (n - .5) * t, h + .9), .06, .06, mat)
                for i in range(0, n, 2):
                    m.box(F, (x - .025, (i + .5) * t - .025, (i + 1) * r), (x + .025, (i + .5) * t + .025, (i + 1) * r + .9), mat)

    def f_gallery(self, m, F, p):
        w, d = p["size"]; h, mat = p["height"], p["material"]; n = int(p["posts"]); m.box(F, (-w / 2, -d / 2, h - .08), (w / 2, d / 2, h), "planks", "x")
        if n < 2 or p["access"] not in ("ladder", "stairs", "none") or set(map(str, p["railing"])) - set(WALLS):
            raise KitError("needs 2 or more `posts`, `access` ladder, stairs or none, and `railing` sides from front, right, back, left")
        for y in (-d / 2 + .1, d / 2 - .1):
            m.box(F, (-w / 2, y - .07, h - .24), (w / 2, y + .07, h - .08), mat, "x")
            for i in range(n):
                x = -w / 2 + .1 + (w - .2) * i / (n - 1); m.box(F, (x - .08, y - .08, 0), (x + .08, y + .08, h - .24), mat)
        base = dict(height=.95, material=mat, spacing=.25)
        for s in p["railing"]:
            o, L, a = {"front": ((0, -d / 2 + .06, h), w, 0), "back": ((0, d / 2 - .06, h), w, 0), "left": ((-w / 2 + .06, 0, h), d - .2, 90), "right": ((w / 2 - .06, 0, h), d - .2, 90)}[s]; self.f_railing(m, F.at(o).turn(a), dict(base, length=L))
        if p["access"] == "ladder":
            self.f_ladder(m, F.at((w / 2 + (h + .6) * math.tan(math.radians(15)) - .1, 0, 0)).turn(90), dict(height=h + .6, width=.45, lean=15, material=mat))
        elif p["access"] == "stairs":
            k = math.ceil(h / .2); self.f_stairs(m, F.at((w / 2 + k * .28, 0, 0)).turn(90), dict(height=h, width=min(1.0, d), tread=.28, material=mat, solid=False, railing=True))

    def f_column(self, m, F, p):
        h, r = p["height"], p["radius"]; b = r * 1.45; m.box(F, (-b, -b, 0), (b, b, r * .5), p["material"]); m.box(F, (-b, -b, h - r * .5), (b, b, h), p["material"])
        m.lathe(F, [(r * 1.25, r * .5), (r, r * 1.1), (r * .92, h - r * 1.3), (r * 1.3, h - r * .5)], int(p["sides"]), p["material"])

    def f_bench(self, m, F, p):
        w, d = p["size"]; mat = p["material"]; m.box(F, (-w / 2, -d / 2, .42), (w / 2, d / 2, .48), mat, "x")
        for s in (-1, 1):
            x0, x1 = sorted((s * w / 2, s * (w / 2 - .07)))
            m.box(F, (x0, -d / 2 + .02, 0), (x1, d / 2 - .02, .42), mat)
            if p["back"]:
                m.box(F, (x0, d / 2 - .07, .48), (x1, d / 2 - .01, .95), mat)
        if p["back"]:
            m.box(F, (-w / 2, d / 2 - .06, .62), (w / 2, d / 2 - .02, .92), mat, "x")

    def f_table(self, m, F, p):
        w, d = p["size"]; h, mat = p["height"], p["material"]; m.box(F, (-w / 2, -d / 2, h - .07), (w / 2, d / 2, h), mat, "x")
        if p["solid"]:
            m.box(F, (-w / 2 + .08, -d / 2 + .08, 0), (w / 2 - .08, d / 2 - .08, h - .07), mat)
        else:
            for x in (-w / 2 + .1, w / 2 - .1):
                for y in (-d / 2 + .1, d / 2 - .1):
                    m.box(F, (x - .05, y - .05, 0), (x + .05, y + .05, h - .07), mat)

    def f_stall(self, m, F, p):
        w, d = p["size"]; h, mat, cl = p["height"], p["material"], p["cloth"]
        if p["roof"] not in ("gable", "slope") or not .5 <= p["counter"] <= h - .6:
            raise KitError("`roof` must be gable or slope, `counter` 0.5 m or more and well below `height`")
        back = h + (.45 if p["roof"] == "slope" else 0)
        for x in (-w / 2, w / 2):
            for y, t in ((-d / 2, h), (d / 2, back)):
                m.box(F, (x - .05, y - .05, -.25), (x + .05, y + .05, t), mat)
            m.bar(F, (x, -d / 2, h - .04), (x, d / 2, back - .04), .07, .07, mat)
        for y, t in ((-d / 2, h), (d / 2, back)):
            m.box(F, (-w / 2, y - .035, t - .08), (w / 2, y + .035, t), mat, "x")
        c = p["counter"]; e = min(.7, d * .45); m.box(F, (-w / 2 - .1, -d / 2 - .1, c - .06), (w / 2 + .1, -d / 2 + e, c), mat, "x"); m.box(F, (-w / 2 + .05, -d / 2 + .02, .12), (w / 2 - .05, -d / 2 + .05, c - .06), "planks")
        if p["shelf"]:
            m.box(F, (-w / 2 + .05, d / 2 - .4, c + .1), (w / 2 - .05, d / 2 - .02, c + .15), mat, "x"); m.box(F, (-w / 2 + .05, d / 2 - .4, .25), (w / 2 - .05, d / 2 - .02, .3), mat, "x")
        if p["roof"] == "gable":
            self.canopy(m, F.at((0, 0, h)), w, d, 32, cl, None, .22, .04); y, z, k = -d / 2 - .22, h - .22 * math.tan(math.radians(32)), 0
        else:
            y0, y1 = -d / 2 - .45, d / 2 + .2; s = (back - h) / d; z = h + (y0 + d / 2) * s; zb = h + (y1 + d / 2) * s
            for dz, n in ((.04, 1), (.0, -1)):
                m.face(F, [(-w / 2 - .2, y0, z + dz), (w / 2 + .2, y0, z + dz), (w / 2 + .2, y1, zb + dz), (-w / 2 - .2, y1, zb + dz)], [(-w / 2 - .2, y0), (w / 2 + .2, y0), (w / 2 + .2, y1), (-w / 2 - .2, y1)], cl, (0, -s * n, n))
            n = max(4, round((w + .4) / .3)); q = (w + .4) / n
            for i in range(n):                                    # hanging edge
                x = -w / 2 - .2 + i * q; m.prism(F, [(x, z + .04), (x + q, z + .04), (x + q, z - .12), (x + q / 2, z - .22), (x, z - .12)], y0 - .012, y0 + .012, cl)


def ground_parts(kit, bottom, profiles):
    """Foundation and steps, made after the place is known. bottom = lowest ground, below the floor (negative)."""
    F = Mesh(); S = Mesh(); G = Frame(); lost = []
    for i, (x0, y0, x1, y1) in enumerate(kit.feet):
        e = .1 - .004 * (i % 12); F.box(G, (x0 - e, y0 - e, bottom - .4), (x1 + e, y1 + e, -.002 * (i % 12)), "stone", "z", "-z")
    for d, prof in zip(kit.doors, profiles):
        k = 0; o = d["out"]; H = d["F"].at((d["u"], -o, 0)); w = d["w"] / 2 + .25; rise, tread = .17, .3
        for k in range(1, 26):
            g = prof[min(len(prof) - 1, int((k - .5) * tread / .1))]
            if g is None or -k * rise <= g + .03:
                break
            S.box(H, (-w, -k * tread, g - .35), (w, -(k - 1) * tread, -k * rise), d["mat"], "x", "-z")
        else:
            lost.append(d["room"] + "." + d["wall"])
    return [dict(name=n, **m.pack()) for n, m in (("foundation", F), ("steps", S)) if m.f], lost
