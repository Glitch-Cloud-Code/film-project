"""Bodies, clothes and weapons for character.py. Pure Python: a recipe goes in, a mesh with joints comes out.

Metres, z up. A character looks at -y, so its left side is +x (bones .L). Every solid follows one bone.
A colour is a name from COLOURS or #rrggbb. "glow:#rrggbb" shines.
"""
import math, random

COLOURS = dict(bronze="#8a5a2b", iron="#6e6a66", steel="#a3a5ab", black="#2b2a2e", blue="#3d4a80", green="#3f6b42", teal="#4c8290", gold="#c79a2a", silver="#c4c6cc", white="#d8d4c8", red="#8f2424",
               brown="#5f4128", tan="#a88555", grey="#77736b", darkgrey="#45423e", purple="#5b3472", orange="#b8641e", yellow="#c9aa3c", olive="#66662f", navy="#28305a", cream="#cfc19a", wood="#6b4a2b", leather="#74502c",
               dirty="#6d6149", moss="#54603a", blonde="#c9a758", ginger="#a4501f", bone="#d2c8a6", straw="#cbb060")
METALS = ["bronze", "iron", "steel", "black", "blue", "green", "teal"]
SKINS = ["#c98f68", "#d9a780", "#b57a52", "#8d5a3b", "#6a4330"]; HAIRS = ["brown", "black", "blonde", "ginger", "grey", "#3f2a1a"]

# joints in metres, before `size`. hw, hd, hh: half width, half depth and height of the head. arm, leg: thickness
BODIES = {
    "man": dict(rig="human", ankle=.09, knee=.49, hip=.92, hipx=.10, waist=1.04, neck=1.49, sh=1.41, shx=.222, elbow=1.12, wrist=.86, chest=.20, depth=.125, arm=.056, leg=.082, hw=.105, hd=.107, hh=.267, belly=0.0, item=1.0, lean=0, skin=SKINS),
    "woman": dict(rig="human", ankle=.08, knee=.47, hip=.89, hipx=.095, waist=1.03, neck=1.42, sh=1.35, shx=.192, elbow=1.08, wrist=.84, chest=.172, depth=.112, arm=.046, leg=.080, hw=.098, hd=.100, hh=.258, belly=0.0, item=.95, lean=0, slim=1, skin=SKINS),
    "goblin": dict(rig="human", ankle=.07, knee=.27, hip=.47, hipx=.085, waist=.55, neck=.86, sh=.82, shx=.180, elbow=.58, wrist=.36, chest=.155, depth=.12, arm=.043, leg=.058, hw=.135, hd=.117, hh=.23, belly=.05, item=.72, lean=14, skin=["#5f7d34", "#6f8a3a", "#4f6d3a", "#7b8740"]),
    "boss": dict(rig="human", ankle=.22, knee=.82, hip=1.45, hipx=.29, waist=1.68, neck=2.72, sh=2.62, shx=.76, elbow=1.90, wrist=1.18, chest=.68, depth=.46, arm=.20, leg=.30, hw=.27, hd=.29, hh=.60, belly=.18, item=2.1, lean=12, skin=["#6d5a4c", "#5a6350", "#74493c"]),
    "boar": dict(rig="four", skin=["#4a3626", "#3b2c22", "#5b4430"]),
    "wolf": dict(rig="four", skin=["#6f6e6c", "#4d4b4a", "#86796a", "#2f2e30"]),
}
# head outline from chin to top: height, half width, half depth, half width of the flat front (parts of hh, hw, hd, hw)
HEADS = {"man": [(.03, .50, .86, .34), (.14, .80, .98, .48), (.34, 1, 1, .60), (.60, 1, 1, .60), (.67, .96, .93, .40), (.92, .72, .74, .30), (1, .34, .36, .14)],
         "woman": [(.04, .38, .84, .24), (.15, .68, .96, .38), (.36, .98, 1, .58), (.60, 1, 1, .58), (.67, .96, .93, .40), (.92, .72, .74, .30), (1, .34, .36, .14)],
         "goblin": [(.02, .44, .84, .26), (.20, .86, .98, .50), (.46, 1.08, 1, .64), (.64, .98, .97, .52), (.90, .64, .66, .26), (1, .26, .30, .12)],
         "boss": [(.02, .72, .88, .44), (.20, 1.06, 1.04, .62), (.48, 1.02, 1, .64), (.66, .98, .98, .52), (.90, .74, .74, .30), (1, .40, .40, .16)]}
# painted faces, 8 squares wide, from the brows down. b brow, k eye, n nose, m mouth, t tooth
FACES = {"goblin": ["b......b", ".bb..bb.", ".k....k.", "...nn...", "..nnnn..", ".mmmmmm.", ".t....t."],
         "boss": ["bb....bb", ".bb..bb.", ".kk..kk.", "...nn...", "..nnnn..", "........", ".mmmmmm.", ".t.tt.t."]}

SLOTS = {}                                                       # slot -> item -> (default colours, text)
SLOT_ORDER = ("hair", "beard", "hat", "torso", "legs", "feet", "hands", "back", "right", "left")


def slot(name, cols, text=""):
    def reg(f):
        s, _, item = name.partition("."); SLOTS.setdefault(s, {})[item] = (cols, text, f); return f
    return reg


class CharError(Exception):
    pass


def add(a, b, k=1.0): return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def unit(a):
    l = math.sqrt(dot(a, a)) or 1; return (a[0] / l, a[1] / l, a[2] / l)


def colour(c):
    glow = c.startswith("glow:"); c = c[5:] if glow else c; c = COLOURS.get(c, c)
    if not (len(c) == 7 and c[0] == "#" and all(x in "0123456789abcdefABCDEF" for x in c[1:])):
        raise CharError("unknown colour '%s'. Use #rrggbb or: %s" % (c, ", ".join(COLOURS)))
    return ("glow:" if glow else "") + c


def shade(c, k):
    c = colour(c)
    if c.startswith("glow:"):
        return c
    return "#" + "".join("%02x" % max(0, min(255, round(int(c[i:i + 2], 16) * k))) for i in (1, 3, 5))


class Body:
    """Collects solids and joints."""
    def __init__(self, spec):
        self.spec = spec; self.P = dict(BODIES[spec["body"]]); self.skin = colour(spec["skin"]); self.solids = []; self.bones = []; self.legs = []; self.stance = {}; self.held = {}
        (self.human if self.P["rig"] == "human" else self.four)()

    # ------------------------------------------------ solids
    def bone(self, name, parent, head, tail): self.bones.append(dict(name=name, parent=parent, head=tuple(head), tail=tuple(tail)))

    def solid(self, bone, V, F, col):
        c = [sum(v[i] for v in V) / len(V) for i in range(3)]; vol = 0
        for f in F:
            for i in range(1, len(f) - 1):
                a, b, d = [tuple(V[k][j] - c[j] for j in range(3)) for k in (f[0], f[i], f[i + 1])]; vol += dot(a, cross(b, d))
        if vol < 0:
            F = [f[::-1] for f in F]
        self.solids.append((bone, V, F, colour(col)))

    def tube(self, bone, pts, radii, col, sides=6, side=(1, 0, 0), axis=None):
        """Skin over rings along pts. radii: a number or (along `side`, across it). axis keeps all rings parallel."""
        off = 0 if sides == 6 else math.pi / sides; k = 1 if sides == 6 else 1 / math.cos(math.pi / sides); V, F = [], []
        for i, p in enumerate(pts):
            t = axis or unit(add(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)], -1)); s = add(side, t, -dot(side, t))
            s = unit(s if dot(s, s) > 1e-3 else cross(t, (0, 1, 0) if abs(t[1]) < .9 else (0, 0, 1))); o = cross(t, s); r = radii[i]; r = r if isinstance(r, (tuple, list)) else (r, r)
            for j in range(sides):
                a = off + 2 * math.pi * j / sides; V.append(add(add(p, s, r[0] * k * math.cos(a)), o, r[1] * k * math.sin(a)))
        for i in range(len(pts) - 1):
            for j in range(sides):
                a, b = i * sides + j, i * sides + (j + 1) % sides; F.append((a, b, b + sides, a + sides))
        F += [tuple(range(sides)), tuple(range(len(V) - sides, len(V)))[::-1]]; self.solid(bone, V, [f[::-1] for f in F], col)

    def box(self, bone, a, b, col):
        V = [(x, y, z) for z in (a[2], b[2]) for x, y in ((a[0], a[1]), (b[0], a[1]), (b[0], b[1]), (a[0], b[1]))]; self.solid(bone, V, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], col)

    def plate(self, bone, poly, thick, col):
        """Flat outline (3D points) with thickness (a vector)."""
        n = len(poly); V = [tuple(p) for p in poly] + [add(p, thick) for p in poly]; self.solid(bone, V, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], col)

    # ------------------------------------------------ people
    def human(self):
        P = self.P; h = P["hh"]; nz = P["neck"]; hz = P["waist"] - .03 * P["item"]; W = P["waist"]; it = P["item"]
        self.bone("hips", None, (0, 0, hz), (0, 0, W)); self.bone("spine", "hips", (0, 0, W), (0, 0, nz)); self.bone("head", "spine", (0, 0, nz), (0, 0, nz + h))
        self.bone("cape", "spine", (0, P["depth"], P["sh"]), (0, P["depth"], P["knee"])); self.toe = P["ankle"] * 1.9 + P["leg"] * .3
        for s, e in ((1, ".L"), (-1, ".R")):
            x = s * P["shx"]; self.bone("upper_arm" + e, "spine", (x, 0, P["sh"]), (x, 0, P["elbow"])); self.bone("fore_arm" + e, "upper_arm" + e, (x, 0, P["elbow"]), (x, 0, P["wrist"]))
            self.bone("hand" + e, "fore_arm" + e, (x, 0, P["wrist"]), (x, 0, P["wrist"] - .16 * it)); g = (x, -.01 * it, P["wrist"] - .085 * it); self.bone("item" + e, "hand" + e, g, add(g, (0, -.2 * it, 0)))
            x = s * P["hipx"]; self.bone("thigh" + e, "hips", (x, 0, P["hip"]), (x, 0, P["knee"])); self.bone("shin" + e, "thigh" + e, (x, 0, P["knee"]), (x, .01 * it, P["ankle"])); self.bone("foot" + e, "shin" + e, (x, .01 * it, P["ankle"]), (x, -self.toe, P["ankle"] * .3))
            self.legs.append(dict(up="thigh" + e, lo="shin" + e, foot="foot" + e, back=0, phase=0.0 if s > 0 else .5))
        self.stance = {"spine": [P["lean"], 0, 0], "head": [-P["lean"], 0, 0], "upper_arm.L": [0, 7 if P["item"] < 1.5 else 14, 0], "upper_arm.R": [0, 7 if P["item"] < 1.5 else 14, 0], "fore_arm.L": [14, 0, 0], "fore_arm.R": [14, 0, 0]}
        # what covers what, decided by the clothes
        self.sleeve = [self.skin, self.skin]; self.trouser = [self.skin, self.skin]; self.chestcol = self.hipcol = self.skin; self.fat = 0.0; self.shoe = self.skin; self.glove = self.skin; self.hairok = True; self.flat = self.closed = False; self.robe = None; self.after = []
        S = self.spec
        for k in ("legs", "feet", "hands", "torso", "hat", "hair", "beard", "back", "right", "left"):
            v = S.get(k, "none")
            if v == "none" or (k == "hair" and not self.hairok) or (k == "beard" and self.closed):
                continue
            n, _, c = v.partition(":"); SLOTS[k][n][2](self, c or SLOTS[k][n][0][0])
        self.flesh()
        for f in self.after:
            f()

    def ring(self, t):
        """Half width, half depth and forward shift of the chest at t = 0 (waist) .. 1 (neck)."""
        P = self.P; A = [(0, .66, .78), (.35, .80, .92), (.62, .98, 1.12), (.80, 1.03, .92), (.92, .90, .76), (1, .36, .52)] if P.get("slim") else [(0, .76, .84), (.35, .90, .97), (.68, 1.0, 1.06), (.82, 1.03, .95), (.93, .90, .78), (1, .36, .52)]
        for a, b in zip(A, A[1:]):
            if t <= b[0]:
                k = (t - a[0]) / (b[0] - a[0]); w, d = a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k; break
        bel = P["belly"] * max(0, 1 - abs(t - .22) / .55); return P["chest"] * w + bel * .5, P["depth"] * d + bel * .6, -bel * .5 - (.012 if P.get("slim") and .5 < t < .75 else 0)

    def chest(self, t0, t1, col, grow=0.0, n=5, bone="spine"):
        """A layer around the chest."""
        P = self.P; T = [t0 + (t1 - t0) * i / n for i in range(n + 1)]; R = [self.ring(t) for t in T]; self.tube(bone, [(0, r[2], P["waist"] + (P["neck"] - P["waist"]) * t) for r, t in zip(R, T)], [(r[0] + grow, r[1] + grow) for r in R], col, 8, axis=(0, 0, 1))

    def limb(self, bone, a, b, col, grow=0.0, t0=0.0, t1=1.0):
        """A layer around an arm or leg part. a, b: thickness at both ends."""
        B = next(q for q in self.bones if q["name"] == bone); d = add(B["tail"], B["head"], -1); T = (t0, (t0 + t1) / 2, t1); f = lambda t: (a + (b - a) * t) * (1 + .22 * math.sin(math.pi * min(1, t * 1.25)) * (b < a)) + grow
        self.tube(bone, [add(B["head"], d, t) for t in T], [f(t) for t in T], col, axis=(0, 0, 1))

    def flesh(self):
        P = self.P; g = self.fat; a, l = P["arm"], P["leg"]; hz = P["hip"]; W = P["waist"]; w0, d0, y0 = self.ring(0); it = P["item"]; T = [0, .35, .68, .82, .93, 1]; self.chest(0, 1, self.chestcol, g, 6)
        k = 1.14 if P.get("slim") else 1.0; lo = hz - l * .9; self.tube("hips", [(0, 0, lo), (0, y0 * .5, (hz + W) / 2), (0, y0, W + .02 * it)], [(P["hipx"] + l * .55, d0 * .8 + g), ((P["hipx"] + l * .98) * k + g * .5, d0 * 1.06 + g), (w0 + g * .8, d0 + g * .8)], self.hipcol, 8, axis=(0, 0, 1))
        self.tube("spine", [(0, 0, P["neck"] - .05 * it), (0, -.005, P["neck"] + .05 * it)], [P["hw"] * .62, P["hw"] * .58], self.skin)
        for e, s0 in ((".L", 1), (".R", -1)):
            u, f = self.sleeve; gu = g * .6 if u != self.skin else 0; gf = g * .6 if f != self.skin else 0
            B = next(q for q in self.bones if q["name"] == "upper_arm" + e)["head"]; self.tube("upper_arm" + e, [(B[0] - s0 * a * .55, 0, B[2] + a * .80), (B[0] - s0 * a * .1, 0, B[2] + a * .15), (B[0], 0, B[2] - a * 1.2)], [a * .75 + gu, a * 1.25 + gu, a * 1.1 + gu], u, axis=(0, 0, 1))
            self.limb("upper_arm" + e, a, a * .84, u, gu, 0, 1.06); self.limb("fore_arm" + e, a * .88, a * .66, f, gf, -.04, 1)
            H = next(q for q in self.bones if q["name"] == "hand" + e)["head"]; s = 1 if e == ".L" else -1; h = .16 * it; gl = .008 * it if self.glove != self.skin else 0
            self.tube("hand" + e, [(H[0], 0, H[2] + .01), (H[0], -.006 * it, H[2] - h * .45), (H[0], -.012 * it, H[2] - h)], [(a * .55 + gl, a * .66 + gl), (a * .62 + gl, a * .95 + gl), (a * .45 + gl, a * .6 + gl)], self.glove, axis=(0, 0, 1))
            self.tube("hand" + e, [(H[0] - s * a * .3, -a * .5, H[2] - h * .2), (H[0] - s * a * .5, -a * 1.25, H[2] - h * .55)], [a * .3, a * .22], self.glove, 4)
            u, f = self.trouser; gu = .012 * it if u != self.skin else 0; gf = .01 * it if f != self.skin else 0
            if self.robe:
                x = B[0] and (1 if e == ".L" else -1); hx = x * P["hipx"]; r = self.robe; w = P["hipx"] + l; c0, zk, za = r["col"], P["knee"], P["ankle"] + r.get("end", .02) * it; dy = d0 + g
                self.tube("thigh" + e, [(hx * .80, y0 * .4, hz + .05 * it), (hx * .92, 0, zk - .02 * it)], [(w * .50, dy * .98), (w * .62, dy * 1.12)], c0, 4, axis=(0, 0, 1))
                if r.get("long", True):
                    self.tube("shin" + e, [(hx * .92, 0, zk + .05 * it), (hx * 1.0, 0, za)], [(w * .61, dy * 1.10), (w * .72, dy * 1.3)], c0, 4, axis=(0, 0, 1))
            if self.robe and u == self.skin:
                u, gu = shade(self.robe["col"], .7), 0
            self.limb("thigh" + e, l, l * .74, u, gu, -.08, 1.04); self.limb("shin" + e, l * .78, l * .50, f, gf, -.03, 1.02)
            A = next(q for q in self.bones if q["name"] == "foot" + e)["head"]; sh = .012 * it if self.shoe != self.skin else 0; toe = -self.toe; x = A[0]; an = P["ankle"]
            self.tube("foot" + e, [(x, .075 * it + sh, an * .42), (x, -.02 * it, an * .56), (x * 1.04, toe * .62, an * .36), (x * 1.06, toe - sh, an * .24)], [(l * .50 + sh, an * .42), (l * .60 + sh, an * .56), (l * .72 + sh, an * .36), (l * .5 + sh, an * .24)], self.shoe, 4, axis=(0, 1, 0))
            self.tube("foot" + e, [(x, .01 * it, an * .7), (x, .01 * it, an * 1.25)], [l * .56 + sh, l * .54 + sh], self.shoe if self.shoe != self.skin else f if f != self.skin else self.skin, axis=(0, 0, 1))
        self.face_()

    def z(self, t): return self.P["neck"] + self.P["hh"] * t

    def skull(self, T, col, grow=0.0, back=1.0):
        """Head outline at the heights T with a flat front. back: how far it goes round (1 = whole head, .1 = a beard)."""
        P = self.P; w, d = P["hw"], P["hd"]; R = HEADS[self.spec["body"]]; V, F = [], []
        for t in T:
            p, q = next(((p, q) for p, q in zip(R, R[1:]) if t <= q[0]), R[-2:]); k = max(0, (t - p[0]) / (q[0] - p[0])); a, b, c = [p[i] + (q[i] - p[i]) * k for i in (1, 2, 3)]
            X, Y, f = w * a + grow, d * b + grow, w * c + grow * .6; bk = d * back * (b if t > .2 else .55); ch = min(Y * .5, (X - f) * 1.15); cb = ch if back > .5 else 0
            V += [(x, y, self.z(t)) for x, y in ((-f, -Y), (f, -Y), (X, ch - Y), (X, bk - cb), (f, bk), (-f, bk), (-X, bk - cb), (-X, ch - Y))]
        for i in range(0, len(V) - 8, 8):
            F += [(i + j, i + (j + 1) % 8, i + 8 + (j + 1) % 8, i + 8 + j) for j in range(8)]
        self.solid("head", V, F + [tuple(range(8))[::-1], tuple(range(len(V) - 8, len(V)))], col)

    def paint(self, x, t, hx, ht, col, over=.0015):
        """A flat square on the face. x, hx in half head widths; t, ht in head heights."""
        P = self.P; R = HEADS[self.spec["body"]]; o = over * P["item"]; y = []
        for v in (t - ht, t + ht):
            p, q = next(((p, q) for p, q in zip(R, R[1:]) if v <= q[0]), R[-2:]); y.append(-P["hd"] * (p[2] + (q[2] - p[2]) * max(0, (v - p[0]) / (q[0] - p[0]))) - o)
        w = P["hw"]; self.plate("head", [((x - hx) * w, y[0], self.z(t - ht)), ((x + hx) * w, y[0], self.z(t - ht)), ((x + hx) * w, y[1], self.z(t + ht)), ((x - hx) * w, y[1], self.z(t + ht))], (0, .012 * P["item"], 0), col)

    def face_(self):
        P = self.P; w, d, h = P["hw"], P["hd"], P["hh"]; kind = self.spec["body"]; s = self.skin; z = self.z; f = -d; dark = "#241813"
        if self.closed:                                          # narrow enough for the inside of a closed helmet
            self.tube("head", [(0, 0, z(t)) for t in (.05, .20, .45, .72, .92, 1)], [(w * a, d * b) for a, b in ((.50, .60), (.80, .84), (.94, .94), (.94, .94), (.70, .72), (.34, .36))], s, 8, axis=(0, 0, 1)); return
        self.skull([r[0] for r in HEADS[kind]], s)
        for q in (1, -1):
            if kind == "goblin":
                self.tube("head", [(q * w * .9, .01, z(.44)), (q * w * 1.6, .03, z(.60)), (q * w * 2.3, .06, z(.72))], [(.012, .05), (.012, .042), (.004, .008)], s, 4, side=(0, 1, 0))
            elif kind == "boss":
                self.tube("head", [(q * w * .5, f * .98, z(.12)), (q * w * .72, f * 1.28, z(.22)), (q * w * .74, f * 1.30, z(.46))], [.048, .040, .006], "bone", 6)
                self.tube("head", [(q * w * .72, 0, z(.80)), (q * w * 1.5, .02, z(.92)), (q * w * 2.0, -.06, z(1.22)), (q * w * 1.85, -.22, z(1.55))], [.10, .085, .055, .008], shade("bone", .8), 6); self.tube("head", [(q * w * .92, .02, z(.45)), (q * w * 1.35, .09, z(.56))], [(.05, .09), (.01, .015)], s, 4)
            else:
                self.box("head", (q * w * .94, -.016, z(.38)), (q * w * 1.10, .020, z(.54)), shade(s, .93))
        c = .148; ct = c * w / h                                 # one square
        if kind in FACES:
            K = dict(b=shade(s, .55), k="glow:#ff5a14" if kind == "boss" else dark, n=shade(s, .84), m=shade(s, .62), t="#e9e2d2")
            for r, row in enumerate(FACES[kind]):
                for j, ch in enumerate(row):
                    if ch != ".":
                        self.paint((j - 3.5) * c + (0 if ch != "k" or kind == "boss" else .04 if j > 3 else -.04), .565 - r * ct, c / 2, ct / 2, K[ch])
            return
        for q in (1, -1):
            self.paint(q * .41, .478, c / 2, ct, dark)
        self.paint(0, .39, c, ct / 2, shade(s, .84)); beard = self.spec.get("beard", "none").partition(":")[0]; lip = "#%02x%02x%02x" % tuple(round(int(s[i:i + 2], 16) * .5 + x * .5) for i, x in ((1, 0x9c), (3, 0x53), (5, 0x48))) if kind == "woman" else shade(s, .74)
        if beard in ("short", "long"):
            self.paint(0, .205, .15, .011, shade(s, .62), .0125)
        else:                                                    # a quiet mouth: a thin line, the ends a little higher
            self.paint(0, .205, .13, .011, lip)
            for q in (1, -1):
                self.paint(q * .165, .219, .035, .011, lip)

    def hold(self, e, pole=False, arm=True):
        """Place in the hand. Gives f(along the thing, sideways, third)."""
        G = next(q for q in self.bones if q["name"] == "item" + e)["head"]; k = self.P["item"]; st = self.stance
        if arm:
            st["upper_arm" + e] = [16 if pole else 4, 9 if k < 1.5 else 18, 0]; st["fore_arm" + e] = [66 if pole else 26, 0, 0]; st["hand" + e] = [-82 if pole else 0, 0, 0]
        self.held[e] = True; return (lambda u, v=0.0, w=0.0: (G[0] + v * k, G[1] - w * k, G[2] + u * k)) if pole else (lambda u, v=0.0, w=0.0: (G[0] + v * k, G[1] - u * k, G[2] + w * k))

    def rod(self, e, f, prof, col, sides=6):
        k = self.P["item"]; a = unit(add(f(1), f(0), -1)); self.tube("item" + e, [f(u) for u, _ in prof], [r * k for _, r in prof], col, sides, axis=a)

    def cut(self, e, f, poly, th, col, v=0.0):
        k = self.P["item"]; self.plate("item" + e, [f(u, v - th / 2, w) for u, w in poly], (th * k, 0, 0), col)

    # ------------------------------------------------ animals
    def four(self):
        boar = self.spec["body"] == "boar"; s = self.skin; dk, lt = shade(s, .66), shade(s, 1.32)
        Q = dict(z=.56, rear=.40, front=-.34, hx=.13, fx=.13, knee=.30, ankle=.075, neck=(-.44, .62), head=(-.60, .60), l=.062) if boar else dict(z=.66, rear=.40, front=-.36, hx=.105, fx=.10, knee=.36, ankle=.075, neck=(-.42, .76), head=(-.62, .93), l=.058); L = Q["l"]
        self.bone("hips", None, (0, Q["rear"] - .05, Q["z"]), (0, 0, Q["z"])); self.bone("spine", "hips", (0, 0, Q["z"]), (0, Q["neck"][0], Q["neck"][1])); self.bone("neck", "spine", (0, *Q["neck"]), (0, *Q["head"])); self.bone("head", "neck", (0, *Q["head"]), (0, Q["head"][0] - .3, Q["head"][1] - .06))
        if boar:
            B = [(.56, .58, .05, .06), (.48, .58, .15, .17), (.28, .57, .21, .23), (.02, .56, .235, .25)]; C = [(.05, .56, .23, .245), (-.16, .58, .235, .265), (-.36, .61, .205, .26), (-.50, .62, .15, .20)]
            H = [(-.46, .62, .145, .17), (-.60, .60, .135, .155), (-.72, .55, .105, .12), (-.86, .50, .070, .075), (-.97, .485, .060, .062)]
        else:
            B = [(.52, .67, .05, .07), (.44, .67, .125, .13), (.24, .66, .125, .135), (.02, .66, .135, .15)]; C = [(.05, .66, .132, .148), (-.16, .67, .15, .185), (-.34, .70, .145, .195), (-.46, .74, .10, .14)]
            H = [(-.55, .90, .085, .09), (-.64, .93, .105, .105), (-.74, .93, .095, .095), (-.80, .905, .058, .058), (-.97, .885, .040, .040)]
        for b, R in (("hips", B), ("spine", C), ("head", H)):
            self.tube(b, [(0, y, z) for y, z, _, _ in R], [(a, c) for _, _, a, c in R], s, 8, axis=(0, -1, 0))
        hy, hz = Q["head"]
        if boar:
            self.tube("neck", [(0, -.40, .62), (0, -.56, .61)], [(.185, .235), (.15, .18)], s, 8, axis=(0, -1, 0)); self.tube("head", [(0, -.965, .485), (0, -.99, .485)], [(.066, .066), (.062, .062)], "#8a5f52", 8)
            for q in (1, -1):
                self.box("head", (q * .025 - .010, -.996, .475), (q * .025 + .010, -.985, .50), "#2a1a17"); self.tube("head", [(q * .055, -.84, .455), (q * .105, -.90, .47), (q * .112, -.92, .56)], [.018, .015, .003], "bone"); self.box("head", (q * .098 - .012, -.725, .585), (q * .098 + .012, -.695, .608), "#15100d")
                self.plate("head", [(q * .05, -.56, .72), (q * .13, -.56, .69), (q * .16, -.58, .82)], (0, .03, 0), dk)
            self.plate("spine", [(-.018, .05, .79), (-.018, -.08, .90), (-.018, -.14, .85), (-.018, -.24, .95), (-.018, -.30, .88), (-.018, -.42, .94), (-.018, -.47, .80), (-.018, -.2, .78)], (.036, 0, 0), dk); self.plate("hips", [(-.016, .42, .72), (-.016, .30, .84), (-.016, .22, .79), (-.016, .10, .87), (-.016, .02, .79), (-.016, .2, .74)], (.032, 0, 0), dk)
            self.plate("neck", [(-.018, -.42, .78), (-.018, -.48, .90), (-.018, -.56, .80), (-.018, -.60, .72), (-.018, -.5, .7)], (.036, 0, 0), dk); jaw = [(-.66, .47, .075, .035), (-.92, .435, .045, .022)]; tail = [((0, .55, .64), .018), ((0, .62, .58), .014), ((0, .64, .45), .010), ((0, .645, .40), .022), ((0, .645, .34), .004)]
        else:
            self.tube("neck", [(0, -.36, .72), (0, -.50, .84), (0, -.62, .92)], [(.125, .165), (.115, .145), (.095, .10)], s, 8); self.tube("spine", [(0, -.42, .62), (0, -.47, .72), (0, -.46, .80)], [(.06, .05), (.085, .07), (.05, .05)], lt)
            self.box("head", (-.022, -.99, .895), (.022, -.955, .925), "#151313")
            for q in (1, -1):
                self.plate("head", [(q * .03, -.66, 1.01), (q * .098, -.66, .99), (q * .078, -.65, 1.13)], (0, .03, 0), dk); self.box("head", (q * .066 - .014, -.802, .945), (q * .066 + .014, -.775, .965), "glow:#d8a81e"); self.tube("head", [(q * .025, -.94, .868), (q * .027, -.94, .835)], [.008, .001], "bone", 4)
            self.tube("spine", [(0, .05, .775), (0, -.2, .845), (0, -.4, .885)], [(.05, .035), (.075, .04), (.055, .03)], dk); jaw = [(-.74, .862, .050, .022), (-.94, .848, .030, .014)]; tail = [((0, .50, .70), .035), ((0, .64, .60), .062), ((0, .76, .46), .058), ((0, .82, .36), .008)]
        self.bone("jaw", "head", (0, jaw[0][0] + .02, jaw[0][1] + .02), (0, jaw[1][0], jaw[1][1])); self.tube("jaw", [(0, y, z) for y, z, _, _ in jaw], [(a, b) for _, _, a, b in jaw], lt if not boar else shade(s, .85), 4, axis=(0, -1, 0)); self.bone("tail", "hips", tail[0][0], tail[-1][0]); self.tube("tail", [p for p, _ in tail], [r for _, r in tail], s if not boar else dk)
        for t, y, hx, nm in ((0, Q["rear"], Q["hx"], "h_"), (1, Q["front"], Q["fx"], "f_")):
            for q, e in ((1, ".L"), (-1, ".R")):
                x = q * hx; up = Q["z"] - (.02 if t == 0 else .0); by = .055 if t == 0 else .03; H, K, A = (x, y, up), (x, y + by, Q["knee"] + (.0 if t == 0 else .02)), (x, y + (.01 if t == 0 else 0), Q["ankle"]); mid = add(H, add(K, H, -1), .5)
                self.bone(nm + "thigh" + e, "hips" if t == 0 else "spine", H, K); self.bone(nm + "shin" + e, nm + "thigh" + e, K, A); self.bone(nm + "foot" + e, nm + "shin" + e, A, add(A, (0, -.09, -.05))); k = 1.0 if t == 0 else .86; fr = (0, 0, 1)
                self.tube(nm + "thigh" + e, [add(H, (0, 0, .10)), mid, add(K, (0, 0, -.02))], [(L * .9 * k, L * 1.9 * k), (L * 1.05 * k, L * 1.75 * k), (L * .72, L * .85)], s, axis=fr); self.tube(nm + "shin" + e, [add(K, (0, 0, .03)), add(A, (0, 0, -.01))], [(L * .66, L * .78), (L * .50, L * .55)], dk if boar else s, axis=fr)
                self.tube(nm + "foot" + e, [add(A, (0, .035, -.03)), add(A, (0, -.03, -.03)), (x, A[1] - .085, .022)], [(L * .62, .043), (L * .74, .043), (L * .55, .022)], "#1f1a17" if boar else shade(s, .8), 4, axis=(0, -1, 0)); self.legs.append(dict(up=nm + "thigh" + e, lo=nm + "shin" + e, foot=nm + "foot" + e, back=1, phase={"h_.L": 0, "f_.L": .25, "h_.R": .5, "f_.R": .75}[nm + e], run={"h_.L": 0, "h_.R": .12, "f_.L": .52, "f_.R": .64}[nm + e]))

    # ------------------------------------------------ result
    def mesh(self):
        k = self.spec.get("size", 1.0); idx = {b["name"]: i for i, b in enumerate(self.bones)}; V, F, C, vb = [], [], [], []; rng = random.Random(7)
        for bone, vs, fs, col in self.solids:
            n = len(V); V += [tuple(round(c * k, 5) for c in v) for v in vs]; vb += [idx[bone]] * len(vs)
            for f in fs:
                F.append([n + i for i in f]); C.append(shade(col, rng.uniform(.93, 1.05)))
        top = max(v[2] for v, b in zip(V, vb) if self.bones[b]["name"] in ("head", "spine", "hips")); r = max(math.hypot(v[0], v[1]) for v, b in zip(V, vb) if self.bones[b]["name"] in ("spine", "hips", "head")) if self.P["rig"] == "four" else (self.P["shx"] + self.P["arm"]) * k
        return dict(verts=V, faces=F, cols=C, vb=vb, bones=[dict(b, head=tuple(c * k for c in b["head"]), tail=tuple(c * k for c in b["tail"])) for b in self.bones], legs=self.legs, stance=self.stance, held=sorted(self.held), rig=self.P["rig"], height=round(top, 3), radius=round(r, 3), size=k)


# ---------------------------------------------------------------- hair and beards
def scalp(b, c, t0, grow=.012, bone="head", back=0.0):
    P = b.P; w, d, h, n = P["hw"], P["hd"], P["hh"], P["neck"]; k = P["item"] * grow
    b.tube(bone, [(0, d * back + .012, n + h * t) for t in (t0, .74, .93, 1.02 + grow * .5)], [(w * 1.0 + k, d * (.98 - back * .3) + k), (w + k, d + k * .6), (w * .76 + k, d * .78 + k), (w * .34 + k, d * .36 + k)], c, 8, axis=(0, 0, 1))


@slot("hair.short", HAIRS)
def _(b, c): scalp(b, c, .66); b.box("head", (-b.P["hw"], b.P["hd"] * .35, b.P["neck"] + b.P["hh"] * .34), (b.P["hw"], b.P["hd"] * 1.12, b.P["neck"] + b.P["hh"] * .8), c)


@slot("hair.messy", HAIRS)
def _(b, c):
    SLOTS["hair"]["short"][2](b, c); P = b.P
    for i in range(0 if b.flat else 7):
        a = i * .9; x, y = math.cos(a) * P["hw"] * .7, math.sin(a) * P["hd"] * .7; z = P["neck"] + P["hh"] * .92; b.tube("head", [(x, y, z), (x * 1.5, y * 1.5, z + .055)], [.03, .004], c, 4)


@slot("hair.long", HAIRS)
def _(b, c): scalp(b, c, .66); P = b.P; b.tube("head", [(0, P["hd"] * .62, P["neck"] + P["hh"] * t) for t in (.85, .3, -.25)], [(P["hw"] * 1.08, P["hd"] * .55), (P["hw"] * 1.16, P["hd"] * .52), (P["hw"] * .9, P["hd"] * .3)], c, 8, axis=(0, 0, 1))


@slot("hair.ponytail", HAIRS)
def _(b, c): SLOTS["hair"]["short"][2](b, c); P = b.P; b.tube("head", [(0, P["hd"] * 1.0, P["neck"] + P["hh"] * .75), (0, P["hd"] * 1.7, P["neck"] + P["hh"] * .6), (0, P["hd"] * 1.75, P["neck"] - P["hh"] * .1)], [.03, .04, .008], c)


@slot("hair.bun", HAIRS)
def _(b, c): SLOTS["hair"]["short"][2](b, c); P = b.P; z = P["neck"] + P["hh"] * (.50 if b.flat else .92); b.tube("head", [(0, P["hd"] * .8, z - .03), (0, P["hd"] * 1.05, z + .02), (0, P["hd"] * 1.2, z + .07)], [.03, .055, .025], c)


@slot("hair.bald_top", HAIRS)
def _(b, c): P = b.P; b.tube("head", [(0, P["hd"] * .28, P["neck"] + P["hh"] * t) for t in (.36, .68)], [(P["hw"] * 1.1, P["hd"] * .86), (P["hw"] * 1.08, P["hd"] * .84)], c, 8, axis=(0, 0, 1))


def lip_hair(b, c, over):
    P = b.P; y = -P["hd"] - over; w = P["hw"]
    for q in (1, -1):
        b.plate("head", [(x * w, y, b.z(t)) for x, t in ((0, .300), (q * .12, .300), (q * .42, .238), (q * .38, .222), (0, .250))], (0, .02, 0), c)


@slot("beard.moustache", HAIRS)
def _(b, c): lip_hair(b, c, .008)


@slot("beard.short", HAIRS)
def _(b, c):
    b.skull([.03, .14, .235], c, .010, .10); lip_hair(b, c, .013); w = b.P["hw"]
    for q in (1, -1):
        b.plate("head", [(q * x * w, -b.P["hd"] - .004, b.z(t)) for x, t in ((.42, .22), (.62, .22), (.60, .35), (.54, .35))], (0, .012, 0), c)


@slot("beard.long", HAIRS)
def _(b, c): SLOTS["beard"]["short"][2](b, c); P = b.P; b.tube("head", [(0, -P["hd"] * .80, b.z(t)) for t in (.12, -.3, -.75)], [(P["hw"] * .7, .05), (P["hw"] * .62, .045), (P["hw"] * .12, .012)], c, axis=(0, 0, 1))


# ---------------------------------------------------------------- hats and helmets
def brim(b, c, w, t0=.70, t1=1.08, taper=.72, band=None, bend=0.0):
    b.flat = True; P = b.P; Z = lambda t: P["neck"] + P["hh"] * t; k = .016 * P["item"]; W, D = P["hw"] + k, P["hd"] + k; b.tube("head", [(0, 0, Z(t0) - .008), (0, 0, Z(t0) + .012)], [(W + w, D + w), (W + w * .9, D + w * .9)], c, 8, axis=(0, 0, 1))
    b.tube("head", [(0, 0, Z(t0)), (0, bend * .3, Z((t0 + t1) / 2)), (0, bend, Z(t1))], [(W, D), (W * .95, D * .95), (W * taper, D * taper)], c, 8, axis=(0, 0, 1))
    if band:
        b.tube("head", [(0, 0, Z(t0) + .012), (0, 0, Z(t0) + .05)], [(W + .006, D + .006)] * 2, band, 8, axis=(0, 0, 1))


@slot("hat.cap", ["brown", "red", "blue", "olive"])
def _(b, c): P = b.P; b.flat = True; scalp(b, c, .70, .024); z = P["neck"] + P["hh"] * .70; b.plate("head", [(-P["hw"] * .8, -P["hd"], z), (P["hw"] * .8, -P["hd"], z), (P["hw"] * .5, -P["hd"] * 1.65, z - .012), (-P["hw"] * .5, -P["hd"] * 1.65, z - .012)], (0, 0, .014), c)


@slot("hat.straw_hat", ["straw"])
def _(b, c): brim(b, c, .13, .70, 1.06, .8, "brown")


@slot("hat.wide_hat", ["brown", "black", "olive", "darkgrey"])
def _(b, c): brim(b, c, .10, .70, 1.12, .7, shade(c, .6))


@slot("hat.crushed_hat", ["dirty", "darkgrey", "brown"])
def _(b, c): brim(b, c, .055, .72, .98, .86, shade(c, .6), .02); P = b.P; b.box("head", (.02, -P["hd"] - .022, P["neck"] + P["hh"] * .82), (.07, -P["hd"] + .01, P["neck"] + P["hh"] * .95), "red")


@slot("hat.wizard_hat", ["blue", "purple", "black"])
def _(b, c): brim(b, c, .12, .70, 1.95, .05, "gold", .10)


@slot("hat.hood", ["brown", "olive", "darkgrey", "purple"])
def _(b, c):
    P = b.P; b.hairok = False; Z = lambda t: P["neck"] + P["hh"] * t; k = .02 * P["item"]; W, D = P["hw"] + k, P["hd"] + k; b.tube("head", [(0, D * .30, Z(t)) for t in (-.06, .25, .74)], [(W * 1.12, D * .95), (W * 1.05, D * .86), (W * 1.0, D * .82)], c, 8, axis=(0, 0, 1)); b.tube("head", [(0, D * .10, Z(.72)), (0, D * .2, Z(.95)), (0, D * .6, Z(1.14))], [(W * 1.02, D * 1.14), (W * .84, D * .92), (W * .2, D * .22)], c, 8, axis=(0, 0, 1))
    b.tube("spine", [(0, .0, P["neck"] + .02 * P["item"]), (0, 0, P["neck"] - .10 * P["item"])], [(W * .95, D * .95), (P["chest"] * .92, P["depth"] * 1.12)], c, 8, axis=(0, 0, 1))


@slot("hat.bandana", ["red", "black", "blue", "olive"])
def _(b, c): b.hairok = False; scalp(b, c, .62, .012); P = b.P; b.tube("head", [(0, P["hd"], P["neck"] + P["hh"] * .66), (.03, P["hd"] * 1.6, P["neck"] + P["hh"] * .42)], [(.02, .01), (.035, .006)], c, 4)


def helm(b, c, t0, open_face=True):
    P = b.P; b.hairok = False; Z = lambda t: P["neck"] + P["hh"] * t; k = .018 * P["item"]; W, D = P["hw"] + k, P["hd"] + k
    b.tube("head", [(0, 0, Z(t)) for t in (.66, .80, .97, 1.09)], [(W, D), (W, D), (W * .72, D * .74), (W * .16, D * .16)], c, 8, axis=(0, 0, 1)); b.tube("head", [(0, D * .34, Z(t0)), (0, D * .34, Z(.68))], [(W * 1.02, D * .74), (W, D * .70)], c, 8, axis=(0, 0, 1)); b.tube("head", [(0, 0, Z(.63)), (0, 0, Z(.70))], [(W * 1.05, D * 1.05)] * 2, shade(c, .78), 8, axis=(0, 0, 1))
    return Z, W, D


@slot("hat.helm", METALS)
def _(b, c): Z, W, D = helm(b, c, .22); b.box("head", (-.012 * b.P["item"], -D * 1.10, Z(.34)), (.012 * b.P["item"], -D * .95, Z(.68)), shade(c, .8))


@slot("hat.full_helm", METALS)
def _(b, c):
    b.closed = True; Z, W, D = helm(b, c, .0); b.tube("head", [(0, 0, Z(-.02)), (0, -D * .03, Z(.22)), (0, 0, Z(.49))], [(W * .70, D * .84), (W * .98, D * 1.05), (W * 1.0, D * 1.04)], c, 8, axis=(0, 0, 1)); b.tube("head", [(0, 0, Z(.48)), (0, 0, Z(.64))], [(W * .97, D * .98)] * 2, "#111013", 8, axis=(0, 0, 1)); b.box("head", (-.010, -D * 1.09, Z(.2)), (.010, -D * .95, Z(.66)), shade(c, 1.15))
    for x in (-.045, .045):
        b.box("head", (x - .012, -D * 1.055, Z(.20)), (x + .012, -D * .8, Z(.25)), "#111013"); b.box("head", (x - .012, -D * 1.055, Z(.31)), (x + .012, -D * .8, Z(.36)), "#111013")


@slot("hat.plumed_helm", METALS)
def _(b, c): SLOTS["hat"]["full_helm"][2](b, c); P = b.P; z = P["neck"] + P["hh"]; b.plate("head", [(-.014, -.05, z + .02), (-.014, -.02, z + .13), (-.014, .10, z + .15), (-.014, .20, z + .02), (-.014, .21, z - .12), (-.014, .11, z - .02)], (.028, 0, 0), "red")


@slot("hat.horned_helm", METALS)
def _(b, c):
    Z, W, D = helm(b, c, .3); k = b.P["item"]
    for q in (1, -1):
        b.tube("head", [(q * W * .85, 0, Z(.78)), (q * (W + .07 * k), 0, Z(.86)), (q * (W + .095 * k), -.01, Z(1.2))], [.030 * k, .024 * k, .003], "bone")


@slot("hat.crown", ["gold"])
def _(b, c):
    P = b.P; Z = lambda t: P["neck"] + P["hh"] * t; k = P["item"]; W, D = P["hw"] * .98 + .012 * k, P["hd"] * .98 + .012 * k; b.tube("head", [(0, 0, Z(.76)), (0, 0, Z(.90))], [(W, D), (W * 1.03, D * 1.03)], c, 8, axis=(0, 0, 1))
    for i in range(8):
        a = math.pi / 8 + i * math.pi / 4; x, y = W * 1.04 * math.cos(a), D * 1.04 * math.sin(a); b.tube("head", [(x, y, Z(.86)), (x * 1.05, y * 1.05, Z(1.08))], [.022 * k, .003 * k], c, 4)
    b.box("head", (-.016 * k, -D * 1.1, Z(.79)), (.016 * k, -D * .9, Z(.88)), "red")


# ---------------------------------------------------------------- body
def belt(b, c, t=.02, buckle="gold"):
    P = b.P; w, d, y = b.ring(0); k = P["item"]; g = b.fat + .012 * k; z = P["waist"]; b.after.append(lambda: (b.tube("hips", [(0, y, z - .03 * k), (0, y, z + .03 * k)], [(w + g, d + g)] * 2, c, 8, axis=(0, 0, 1)), b.box("hips", (-.026 * k, y - d - g - .012 * k, z - .024 * k), (.026 * k, y - d, z + .024 * k), buckle)))


@slot("torso.shirt", ["cream", "white", "red", "blue", "green", "olive", "tan"])
def _(b, c): b.chestcol = c; b.sleeve = [c, c]; b.fat = .008 * b.P["item"]; b.hipcol = b.hipcol if b.hipcol != b.skin else c


@slot("torso.short_shirt", ["cream", "white", "tan", "olive"])
def _(b, c): b.chestcol = c; b.sleeve = [c, b.skin]; b.fat = .008 * b.P["item"]; b.hipcol = b.hipcol if b.hipcol != b.skin else c


@slot("torso.tunic", ["red", "blue", "green", "olive", "brown", "purple"])
def _(b, c): b.chestcol = b.hipcol = c; b.sleeve = [c, "cream"]; b.fat = .013 * b.P["item"]; b.robe = b.robe or dict(col=c, long=False); belt(b, "brown")


@slot("torso.vest", ["brown", "leather", "olive", "darkgrey"])
def _(b, c): b.chestcol = "cream"; b.sleeve = ["cream", "cream"]; b.fat = .006; b.after.append(lambda: (b.chest(.0, .93, c, .018 * b.P["item"]), b.plate("spine", [(-.045, -b.P["depth"] * 1.34 - .012, b.P["waist"] + .02), (.045, -b.P["depth"] * 1.34 - .012, b.P["waist"] + .02), (.075, -b.P["depth"] * 1.2 - .012, b.P["sh"] - .02), (-.075, -b.P["depth"] * 1.2 - .012, b.P["sh"] - .02)], (0, .05, 0), "cream")))


@slot("torso.apron", ["leather", "white", "darkgrey"])
def _(b, c):
    b.chestcol = "tan"; b.sleeve = ["tan", b.skin]; b.fat = .008; P = b.P; y = -P["depth"] * 1.12 - .016
    b.after.append(lambda: (b.plate("spine", [(-P["chest"] * .62, y, P["waist"]), (P["chest"] * .62, y, P["waist"]), (P["chest"] * .5, y, P["sh"] - .06), (-P["chest"] * .5, y, P["sh"] - .06)], (0, .04, 0), c), b.plate("hips", [(-P["chest"] * .68, y, P["waist"] + .02), (P["chest"] * .68, y, P["waist"] + .02), (P["chest"] * .74, y - .05, P["knee"] + .12), (-P["chest"] * .74, y - .05, P["knee"] + .12)], (0, .014, 0), c))); belt(b, shade(c, .7), buckle=shade(c, .7))


@slot("torso.robe", ["blue", "purple", "brown", "darkgrey", "red"])
def _(b, c): b.chestcol = b.hipcol = c; b.sleeve = [c, c]; b.fat = .018 * b.P["item"]; b.robe = dict(col=c); belt(b, shade(c, .6))


@slot("torso.dress", ["blue", "green", "red", "cream", "brown"])
def _(b, c): b.chestcol = b.hipcol = c; b.sleeve = ["cream", "cream"]; b.fat = .010 * b.P["item"]; b.robe = dict(col=c, end=.10); belt(b, "brown", buckle="brown"); b.after.append(lambda: b.plate("hips", [(-.11, -b.P["depth"] * 1.24, b.P["waist"]), (.11, -b.P["depth"] * 1.24, b.P["waist"]), (.14, -b.P["depth"] * 1.5, b.P["knee"] + .05), (-.14, -b.P["depth"] * 1.5, b.P["knee"] + .05)], (0, .014, 0), "white"))


@slot("torso.rags", ["dirty", "moss", "grey", "brown"])
def _(b, c):
    b.chestcol = b.hipcol = c; b.sleeve = [shade(c, .85), b.skin]; b.fat = .010 * b.P["item"]; P = b.P; k = P["item"]; belt(b, "tan", buckle="tan"); rng = random.Random(3); d = b.ring(.4)[1]

    def patch():
        for i in range(3):
            x, z = rng.uniform(-.5, .5) * P["chest"], P["waist"] + rng.uniform(.25, .75) * (P["neck"] - P["waist"]); s = rng.uniform(.03, .045) * k; b.box("spine", (x - s, -d * 1.16 - .012 * k, z - s), (x + s, -d * .7, z + s), shade(c, (1.35, .6, 1.2)[i]))
        n = 9                                                     # torn hem
        for i in range(n):
            a = 2 * math.pi * i / n; w, dd, y = b.ring(0); x, yy = math.cos(a) * w * 1.12, math.sin(a) * dd * 1.2; b.tube("hips", [(x, yy, P["waist"] - .03 * k), (x * 1.1, yy * 1.1, P["waist"] - rng.uniform(.14, .24) * k)], [.05 * k, .008 * k], c, 4)
    b.after.append(patch)


@slot("torso.leather", ["leather", "brown", "olive", "black"])
def _(b, c):
    b.chestcol = b.hipcol = c; b.sleeve = [shade(c, .85), shade(c, .7)]; b.fat = .016 * b.P["item"]; b.robe = b.robe or dict(col=shade(c, .8), long=False); belt(b, shade(c, .6)); P = b.P; k = P["item"]; d = b.ring(.5)[1] + b.fat
    b.after.append(lambda: [b.box("spine", (-.012 * k + q * .05 * k, -d * 1.10 - .004, P["waist"] + (P["neck"] - P["waist"]) * t), (.012 * k + q * .05 * k, -d * .8, P["waist"] + (P["neck"] - P["waist"]) * t + .022 * k), "steel") for t in (.25, .42, .59) for q in (-1, 1)])


@slot("torso.chain", METALS)
def _(b, c): b.chestcol = b.hipcol = shade(c, .85); b.sleeve = [shade(c, .85), "leather"]; b.fat = .016 * b.P["item"]; b.robe = b.robe or dict(col=shade(c, .85), long=False); belt(b, "brown"); b.after.append(lambda: [b.chest(t, t + .035, shade(c, 1.1), b.fat + .003, 1) for t in (.18, .34, .50, .66, .80)])


def pads(b, c, spikes=False):
    P = b.P; k = P["item"]; a = P["arm"]
    for q, e in ((1, ".L"), (-1, ".R")):
        x, z = q * P["shx"], P["sh"]; b.tube("upper_arm" + e, [(x + q * a * .15, 0, z - a * 1.5), (x + q * a * .2, 0, z - a * .1), (x - q * a * .1, 0, z + a * 1.5)], [a * 1.75, a * 1.85, a * .75], c, 8, axis=(0, 0, 1))
        b.tube("upper_arm" + e, [(x + q * a * .15, 0, z - a * 1.75), (x + q * a * .15, 0, z - a * 1.35)], [a * 1.86, a * 1.86], shade(c, 1.2), 8, axis=(0, 0, 1))
        for i in range(3 if spikes else 0):
            t = (i - 1) * .7; b.tube("upper_arm" + e, [(x + q * a * .7, t * a * 1.1, z + a * .7), (x + q * a * 2.4, t * a * 2.0, z + a * 2.5)], [a * .42, .004], "bone")


@slot("torso.plate", METALS)
def _(b, c):
    P = b.P; k = P["item"]; b.chestcol = c; b.hipcol = shade(c, .8); b.sleeve = [shade(c, .8), c]; b.fat = .022 * k; belt(b, "brown"); d = b.ring(.6)[1] + b.fat
    def go():
        pads(b, c); b.tube("spine", [(0, 0, P["neck"] - .055 * k), (0, 0, P["neck"] + .02 * k)], [(P["hw"] * 1.12, P["hd"] * 1.0), (P["hw"] * .98, P["hd"] * .9)], shade(c, 1.15), 8, axis=(0, 0, 1)); b.plate("spine", [(-.014 * k, -d * .95, P["waist"] + .05 * k), (-.014 * k, -d * 1.16, P["waist"] + (P["neck"] - P["waist"]) * .62), (-.014 * k, -d * .9, P["waist"] + (P["neck"] - P["waist"]) * .88)], (.028 * k, 0, 0), shade(c, 1.2))
        for q, e in ((1, ".L"), (-1, ".R")):
            b.tube("fore_arm" + e, [(q * P["shx"], 0, P["elbow"] - .02 * k), (q * P["shx"], 0, P["elbow"] + .05 * k)], [P["arm"] * 1.28] * 2, shade(c, 1.15), axis=(0, 0, 1)); b.tube("thigh" + e, [(q * P["hipx"] * 1.15, 0, P["hip"] + .03 * k), (q * P["hipx"] * 1.25, 0, P["hip"] - .16 * k)], [(P["leg"] * 1.18, P["depth"] * 1.12), (P["leg"] * 1.3, P["depth"] * 1.2)], shade(c, .92), 8, axis=(0, 0, 1))
    b.after.append(go)


@slot("torso.tabard", ["red", "blue", "green", "purple", "white", "gold"])
def _(b, c):
    SLOTS["torso"]["plate"][2](b, "steel"); P = b.P; k = P["item"]; d = b.ring(.6)[1] + b.fat

    def go():
        H = P["neck"] - P["waist"]
        for q in (-1, 1):
            y = q * (d * 1.16 + .008); b.plate("spine", [(-P["chest"] * .55, y, P["waist"]), (P["chest"] * .55, y, P["waist"]), (P["chest"] * .55, y * .96, P["waist"] + H * .85), (-P["chest"] * .55, y * .96, P["waist"] + H * .85)], (0, -q * .03 * k, 0), c); b.plate("hips", [(-P["chest"] * .55, y, P["waist"] + .02 * k), (P["chest"] * .55, y, P["waist"] + .02 * k), (P["chest"] * .6, y * 1.12, P["knee"] + .1 * k), (-P["chest"] * .6, y * 1.12, P["knee"] + .1 * k)], (0, -q * .012 * k, 0), c)
        z = P["waist"] + H * .52; y = -d * 1.16 - .016
        for a, h in ((.018, .085), (.06, .018)):
            b.box("spine", (-a * k, y, z - h * k), (a * k, y + .02, z + h * k), "gold" if c != "gold" else "red")
    b.after.append(go)


@slot("torso.spiked_plate", ["black", "bronze", "iron"])
def _(b, c):
    P = b.P; k = P["item"]; b.fat = .01 * k; b.hipcol = shade(c, .8); belt(b, shade("leather", .7), buckle="bone")

    def go():
        pads(b, c, True); H = P["neck"] - P["waist"]
        for q in (-1, 1):                                         # crossed straps with a big plate
            d = b.ring(.6)[1] + b.fat; b.tube("spine", [(q * P["chest"] * .82, -d * .80, P["waist"] + H * .88), (0, -d * 1.13, P["waist"] + H * .5), (-q * P["chest"] * .7, -d * .92, P["waist"] + H * .08)], [(.05 * k, .025 * k)] * 3, shade("leather", .7), 4); b.tube("spine", [(q * P["chest"] * .82, d * .80, P["waist"] + H * .88), (0, d * 1.08, P["waist"] + H * .5), (-q * P["chest"] * .7, d * .86, P["waist"] + H * .08)], [(.05 * k, .025 * k)] * 3, shade("leather", .7), 4)
        b.tube("spine", [(0, -d * 1.02, P["waist"] + H * .5), (0, -d * 1.22, P["waist"] + H * .5)], [.10 * k, .075 * k], c, 8); b.tube("spine", [(0, -d * 1.2, P["waist"] + H * .5), (0, -d * 1.45, P["waist"] + H * .5)], [.035 * k, .003], "bone")
        for e in (".L", ".R"):
            b.limb("fore_arm" + e, P["arm"] * .98, P["arm"] * .86, c, .012 * k, .35, .95)
    b.after.append(go)


# ---------------------------------------------------------------- legs, feet, hands
@slot("legs.trousers", ["brown", "darkgrey", "olive", "navy", "tan"])
def _(b, c): b.trouser = [c, c]; b.hipcol = c


@slot("legs.short_trousers", ["brown", "dirty", "olive", "darkgrey"])
def _(b, c):
    b.trouser = [c, b.skin]; b.hipcol = c; b.after.append(lambda: [b.limb("shin" + e, b.P["leg"] * .86, b.P["leg"] * .6, c, .012 * b.P["item"], -.03, .32) for e in (".L", ".R")])


@slot("legs.skirt", ["brown", "blue", "green", "red", "grey"])
def _(b, c): b.hipcol = c; b.robe = dict(col=c, end=.10)


@slot("legs.loincloth", ["leather", "dirty", "brown", "red"])
def _(b, c):
    P = b.P; k = P["item"]; b.hipcol = c; w, d, y = b.ring(0)
    b.after.append(lambda: [b.plate("hips", [(-w * .55, q * (d + .03 * k), P["waist"]), (w * .55, q * (d + .03 * k), P["waist"]), (w * .5, q * (d * 1.15 + .03 * k), (P["hip"] + P["knee"]) / 2), (0, q * (d * 1.2 + .03 * k), P["knee"] + .05 * k), (-w * .5, q * (d * 1.15 + .03 * k), (P["hip"] + P["knee"]) / 2)], (0, .015 * k, 0), c) for q in (-1, 1)])


@slot("legs.plate_legs", METALS)
def _(b, c):
    P = b.P; b.trouser = [shade(c, .9), c]; b.hipcol = shade(c, .8); b.after.append(lambda: [b.tube("shin" + e, [(q * P["hipx"], -.01, P["knee"] - .06 * P["item"]), (q * P["hipx"], -.01, P["knee"] + .06 * P["item"])], [P["leg"] * 1.0] * 2, shade(c, 1.15), axis=(0, 0, 1)) for q, e in ((1, ".L"), (-1, ".R"))])


@slot("feet.shoes", ["brown", "black", "leather"])
def _(b, c): b.shoe = c


@slot("feet.boots", ["brown", "black", "leather", "darkgrey"])
def _(b, c): b.shoe = c; b.after.append(lambda: [b.limb("shin" + e, b.P["leg"] * .80, b.P["leg"] * .60, c, .017 * b.P["item"], .42, 1.05) for e in (".L", ".R")])


@slot("feet.plate_boots", METALS)
def _(b, c): SLOTS["feet"]["boots"][2](b, c)


@slot("feet.wraps", ["dirty", "tan", "grey"])
def _(b, c): b.shoe = shade(c, .8); b.after.append(lambda: [b.limb("shin" + e, b.P["leg"] * .74, b.P["leg"] * .54, shade(c, k), .010 * b.P["item"], t, t + .13) for e in (".L", ".R") for t, k in ((.55, 1), (.72, .8), (.88, 1))])


@slot("hands.gloves", ["brown", "black", "leather"])
def _(b, c): b.glove = c


@slot("hands.gauntlets", METALS)
def _(b, c): b.glove = shade(c, .85); b.after.append(lambda: [b.limb("fore_arm" + e, b.P["arm"] * .86, b.P["arm"] * .92, c, .012 * b.P["item"], .5, 1.0) for e in (".L", ".R")])


# ---------------------------------------------------------------- back
@slot("back.cape", ["red", "blue", "green", "black", "purple", "brown"])
def _(b, c):
    P = b.P; k = P["item"]; y = P["depth"] * 1.10 + .02 * k; b.stance["cape"] = [-P["lean"], 0, 0]; w = P["chest"]; zt, zb = P["sh"] + .02 * k, (P["knee"] + P["ankle"]) / 2 + .05 * k; b.plate("cape", [(-w * .9, y, zt), (w * .9, y, zt), (w * 1.25, y + .10 * k, zb), (-w * 1.25, y + .10 * k, zb)], (0, .016 * k, 0), c)
    b.after.append(lambda: b.tube("spine", [(0, .01, P["neck"] - .05 * k), (0, .01, P["neck"] - .01 * k)], [(P["chest"] * .80 + b.fat, P["depth"] * 1.12 + b.fat), (P["hw"] * 1.0, P["hd"] * .9)], c, 8, axis=(0, 0, 1)))


@slot("back.torn_cape", ["dirty", "moss", "darkgrey", "red"])
def _(b, c):
    P = b.P; k = P["item"]; y = P["depth"] * 1.10 + .02 * k; b.stance["cape"] = [-P["lean"], 0, 0]; w = P["chest"]; zb = P["knee"]; X = [-1.1, -.8, -.5, -.15, .2, .45, .8, 1.1]; D = [.1, .34, .05, .28, .0, .3, .12, .25]; b.plate("cape", [(w * .85, y, P["sh"]), (-w * .85, y, P["sh"])] + [(w * x, y + .07 * k, zb + d * k) for x, d in zip(X, D)], (0, .014 * k, 0), c)


@slot("back.pack", ["leather", "olive", "brown"])
def _(b, c): P = b.P; k = P["item"]; y = P["depth"] + .02 * k; z = P["waist"] + .10 * k; b.tube("spine", [(0, y + .08 * k, z - .06 * k), (0, y + .10 * k, z + .12 * k), (0, y + .07 * k, z + .30 * k)], [(.13 * k, .08 * k), (.15 * k, .10 * k), (.11 * k, .07 * k)], c, 8, axis=(0, 0, 1)); b.tube("spine", [(-.17 * k, y + .09 * k, z + .33 * k), (.17 * k, y + .09 * k, z + .33 * k)], [.05 * k] * 2, shade(c, 1.35), 6, (0, 1, 0))


@slot("back.quiver", ["leather", "brown"])
def _(b, c):
    P = b.P; k = P["item"]; y = P["depth"] + .07 * k; A, B = (.10 * k, y, P["waist"] + .02), (-.10 * k, y, P["sh"] + .02); b.tube("spine", [A, B], [.045 * k, .06 * k], c)
    for dx in (-.02, .015, .04):
        q = add(B, (dx * k, (dx - .01) * k, 0)); b.tube("spine", [q, add(q, (-.045 * k, 0, .11 * k))], [.012 * k] * 2, "white", 4)


# ---------------------------------------------------------------- right hand
@slot("right.sword", METALS)
def _(b, c): f = b.hold(".R"); b.cut(".R", f, [(.07, -.032), (.72, -.026), (.86, 0), (.72, .026), (.07, .032)], .016, c); b.cut(".R", f, [(.05, -.12), (.085, -.12), (.085, .12), (.05, .12)], .035, shade(c, .7)); b.rod(".R", f, [(-.11, .016), (.06, .016)], "leather"); b.rod(".R", f, [(-.15, .028), (-.10, .028)], shade(c, .7))


@slot("right.dagger", METALS)
def _(b, c): f = b.hold(".R"); b.cut(".R", f, [(.06, -.026), (.24, -.022), (.34, 0), (.24, .022), (.06, .026)], .014, c); b.cut(".R", f, [(.045, -.065), (.07, -.065), (.07, .065), (.045, .065)], .03, shade(c, .7)); b.rod(".R", f, [(-.08, .015), (.05, .015)], "leather")


@slot("right.axe", METALS)
def _(b, c): f = b.hold(".R"); b.rod(".R", f, [(-.22, .017), (.56, .017)], "wood"); b.cut(".R", f, [(.36, .015), (.30, .19), (.42, .23), (.56, .19), (.50, .015)], .03, c); b.cut(".R", f, [(.38, -.015), (.38, -.07), (.48, -.07), (.48, -.015)], .035, shade(c, .8))


@slot("right.mace", METALS)
def _(b, c):
    f = b.hold(".R"); b.rod(".R", f, [(-.16, .017), (.42, .017)], "wood"); b.rod(".R", f, [(.36, .035), (.44, .07), (.52, .07), (.60, .03)], c, 8)
    for v, w in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        b.tube("item.R", [f(.48, v * .06, w * .06), f(.48, v * .115, w * .115)], [.022 * b.P["item"], .003], shade(c, 1.2), 4)


@slot("right.hammer", ["iron", "steel", "bronze"])
def _(b, c): f = b.hold(".R"); b.rod(".R", f, [(-.14, .015), (.30, .015)], "wood"); b.cut(".R", f, [(.26, -.09), (.35, -.09), (.35, .09), (.26, .09)], .075, c)


@slot("right.club", ["wood", "brown", "bone"])
def _(b, c): f = b.hold(".R"); b.rod(".R", f, [(-.13, .022), (.10, .025), (.42, .055), (.58, .060), (.64, .035)], c)


@slot("right.spiked_club", ["wood", "brown", "bone"])
def _(b, c):
    f = b.hold(".R"); b.rod(".R", f, [(-.16, .030), (.12, .034), (.50, .085), (.78, .100), (.88, .06)], c, 8); b.rod(".R", f, [(.40, .082), (.47, .088)], "iron", 8)
    for i in range(12):
        a = i * 2 * math.pi / 4 + (i // 4) * .8; u = .55 + .11 * (i // 4); r = .085; b.tube("item.R", [f(u, r * math.cos(a), r * math.sin(a)), f(u + .02, (r + .10) * math.cos(a), (r + .10) * math.sin(a))], [.022 * b.P["item"], .003], "iron", 4)


@slot("right.spear", METALS)
def _(b, c): f = b.hold(".R", True); b.rod(".R", f, [(-.74, .015), (1.02, .015)], "wood"); b.cut(".R", f, [(1.0, -.02), (1.08, -.05), (1.28, 0), (1.08, .05), (1.0, .02)], .02, c)


@slot("right.staff", ["wood", "black", "white"])
def _(b, c): f = b.hold(".R", True); b.rod(".R", f, [(-.74, .018), (.70, .022), (.80, .04)], c); b.rod(".R", f, [(.78, .02), (.85, .055), (.92, .055), (.99, .012)], "glow:#4aa8e8")


@slot("right.stick", ["wood", "brown"])
def _(b, c): f = b.hold(".R", True); b.tube("item.R", [f(-.74), f(-.2, .015), f(.2, -.015), f(.42, .02)], [.016, .018, .020, .022], c, axis=(0, 0, 1))


@slot("right.bindle", ["red", "tan", "olive"])
def _(b, c): f = b.hold(".R"); b.stance["fore_arm.R"] = [128, 0, 0]; b.stance["upper_arm.R"] = [8, 12, 0]; b.rod(".R", f, [(-.12, .014), (.72, .012)], "wood"); b.tube("item.R", [f(.62, 0, .06), f(.66, 0, .0), f(.68, 0, -.10), f(.66, 0, -.18)], [.02, .09, .12, .06], c, 8)


@slot("right.pitchfork", ["iron", "wood"])
def _(b, c):
    f = b.hold(".R", True); b.rod(".R", f, [(-.74, .015), (.80, .015)], "wood"); b.cut(".R", f, [(.78, -.11), (.81, -.11), (.81, .11), (.78, .11)], .02, c)
    for w in (-.10, 0, .10):
        b.tube("item.R", [f(.80, 0, w), f(1.08, 0, w)], [.011, .004], c, 4)


@slot("right.broom", ["straw"])
def _(b, c): f = b.hold(".R", True); b.rod(".R", f, [(-.50, .013), (.62, .013)], "wood"); b.rod(".R", f, [(-.74, .075), (-.48, .035)], c)


@slot("right.torch", ["wood"])
def _(b, c): f = b.hold(".R", True); b.rod(".R", f, [(-.16, .017), (.24, .026)], c); b.rod(".R", f, [(.20, .036), (.27, .036)], "iron"); b.rod(".R", f, [(.25, .032), (.32, .055), (.40, .035), (.50, .003)], "glow:#ff9a2e")


@slot("right.mug", ["wood", "steel"])
def _(b, c): f = b.hold(".R", True); b.rod(".R", f, [(-.06, .045), (.07, .045)], c, 8); b.rod(".R", f, [(.065, .040), (.085, .036)], "white", 8)


# ---------------------------------------------------------------- left hand
def shield(b):
    P = b.P; k = P["item"]; b.held[".L"] = True; b.stance["upper_arm.L"] = [6, 14, 0]; b.stance["fore_arm.L"] = [72, 0, 38]; next(q for q in b.bones if q["name"] == "item.L")["parent"] = "fore_arm.L"
    x = P["shx"] + P["arm"] * 1.05 + .02 * k; z = (P["elbow"] * .45 + P["wrist"] * .55); return lambda u, v, w=0.0: (x + w * k, v * k, z + u * k)     # u along the arm, v across, w outward


@slot("left.round_shield", ["wood", "red", "blue", "green", "iron"])
def _(b, c): f = shield(b); k = b.P["item"]; X = (1, 0, 0); b.tube("item.L", [f(0, 0), f(0, 0, .035)], [.27 * k, .25 * k], c, 10, (0, 1, 0), X); b.tube("item.L", [f(0, 0, -.006), f(0, 0, .02)], [.30 * k] * 2, "iron", 10, (0, 1, 0), X); b.tube("item.L", [f(0, 0, .03), f(0, 0, .085)], [.075 * k, .03 * k], "steel", 8, (0, 1, 0), X)


def crest(b, f, pts, c, trim):
    k = b.P["item"]; cu = sum(p[0] for p in pts) / len(pts); b.plate("item.L", [f(u, v, 0) for u, v in pts], (.022 * k, 0, 0), trim); b.plate("item.L", [f(cu + (u - cu) * .86, v * .84, .01) for u, v in pts], (.024 * k, 0, 0), c)
    for a, h in ((.018, .13), (.10, .02)):
        b.plate("item.L", [f(cu - a + (0 if a < .05 else .03), -h, .02), f(cu + a + (0 if a < .05 else .03), -h, .02), f(cu + a + (0 if a < .05 else .03), h, .02), f(cu - a + (0 if a < .05 else .03), h, .02)], (.022 * k, 0, 0), "gold")


@slot("left.kite_shield", ["blue", "red", "green", "black", "white"])
def _(b, c): f = shield(b); crest(b, f, [(.20, .27), (.0, .30), (-.20, .27), (-.24, .05), (-.16, -.22), (0, -.46), (.16, -.22), (.24, .05)], c, "steel")


@slot("left.square_shield", ["wood", "red", "blue", "iron"])
def _(b, c): f = shield(b); crest(b, f, [(.20, .24), (-.20, .24), (-.20, -.26), (.20, -.26)], c, "iron")


@slot("left.lantern", ["iron"])
def _(b, c):
    f = b.hold(".L", True); b.rod(".L", f, [(-.30, .06), (-.28, .06)], c); b.rod(".L", f, [(-.28, .042), (-.13, .042)], "glow:#ffc45a"); b.rod(".L", f, [(-.13, .065), (-.07, .02), (-.02, .006)], c)


@slot("left.basket", ["straw", "wood"])
def _(b, c): f = b.hold(".L", True); b.rod(".L", f, [(-.36, .10), (-.20, .14), (-.18, .14)], c, 8); b.rod(".L", f, [(-.19, .11), (-.13, .06)], "red", 8); b.tube("item.L", [f(-.19, 0, -.13), f(-.03, 0, -.08), f(.0, 0, 0), f(-.03, 0, .08), f(-.19, 0, .13)], [.01] * 5, shade(c, .7), 4)


@slot("left.book", ["red", "blue", "brown"])
def _(b, c): f = b.hold(".L", True); b.cut(".L", f, [(-.02, -.02), (.0, .22), (.05, .22), (.03, -.02)], .19, "white"); b.cut(".L", f, [(-.03, -.03), (-.01, .23), (.0, .23), (-.015, -.03)], .21, c)


# ---------------------------------------------------------------- recipes
def pick(preset, rng, name):
    """One recipe from a preset. Values: fixed, or a list to choose from. `size`: [low, high]."""
    bad = set(preset) - {"body", "size", "skin", "about", *SLOT_ORDER}
    if bad:
        raise CharError("preset '%s': unknown keys %s. Known: body, size, skin, %s" % (name, ", ".join(sorted(bad)), ", ".join(SLOT_ORDER)))
    one = lambda v: rng.choice(v) if isinstance(v, list) else v; body = one(preset.get("body", ["man", "woman"]))
    if body not in BODIES:
        raise CharError("there is no body '%s'. Bodies: %s" % (body, ", ".join(BODIES)))
    s = preset.get("size", 1.0); out = dict(body=body, size=round(rng.uniform(*s), 3) if isinstance(s, list) else float(s), skin=one(preset.get("skin", BODIES[body]["skin"])))
    for k in SLOT_ORDER:                                          # always draw, so one slot does not change the others
        v = one(preset.get(k, "none")); r = rng.random()
        if isinstance(v, dict):                                   # {"man": [...], "woman": [...]}
            v = one(v.get(body, "none"))
        n, _, c = v.partition(":")
        if n != "none" and BODIES[body]["rig"] == "human":
            if n == "any":
                n = sorted(SLOTS[k])[int(r * len(SLOTS[k]))]
            check(k, n); cols = SLOTS[k][n][0]; out[k] = n + ":" + (c or cols[int(r * 9973) % len(cols)])
    if out.get("hair") and out.get("beard"):
        out["beard"] = out["beard"].partition(":")[0] + ":" + out["hair"].partition(":")[2]
    return out


def check(k, n):
    if k not in SLOTS:
        raise CharError("there is no slot '%s'. Slots: %s" % (k, ", ".join(SLOT_ORDER)))
    if n not in SLOTS[k]:
        raise CharError("there is no '%s' for %s. Choose: none, any, %s" % (n, k, ", ".join(SLOTS[k])))


def change(spec, sets, rng):
    """Apply hat=crown, right=axe:steel, skin=#..., size=1.1 to a recipe."""
    spec = dict(spec)
    for s in sets:
        k, _, v = s.partition("=")
        if not v:
            raise CharError("write a change like hat=crown or right=axe:steel, not '%s'" % s)
        if k == "size":
            try:
                spec["size"] = float(v)
            except ValueError:
                raise CharError("size must be a number, for example size=1.1")
            if not .3 <= spec["size"] <= 4:
                raise CharError("size must be from 0.3 to 4")
        elif k == "skin":
            spec["skin"] = colour(v)
        elif k == "body":
            if v not in BODIES or BODIES[v]["rig"] != BODIES[spec["body"]]["rig"]:
                raise CharError("body can change only between: " + ", ".join(b for b in BODIES if BODIES[b]["rig"] == BODIES[spec["body"]]["rig"]))
            spec["body"] = v
        else:
            if BODIES[spec["body"]]["rig"] != "human":
                raise CharError("a %s cannot wear things. Only skin and size can change." % spec["body"])
            n, _, c = v.partition(":")
            if n != "none":
                n = rng.choice(sorted(SLOTS.get(k, {"": 0}))) if n == "any" else n
            check(k, n) if n != "none" or k not in SLOTS else None; spec.pop(k, None)
            if n != "none":
                spec[k] = n + ":" + (c or rng.choice(SLOTS[k][n][0])); colour(spec[k].partition(":")[2])
    return spec


def make(spec): return Body(spec).mesh()
