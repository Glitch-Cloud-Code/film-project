"""Movement for character.py. Pure Python: joints + a list of steps go in, one key per joint and time comes out.

Actions are in kits/actions/*.json. Angles are degrees in body terms, so they fit every body:
  arm    [swing forward, out from the body, in to the middle]     elbow [bend, out, in]     hand the same
  spine, hips, head, neck   [lean forward, to its left, turn to its left]
  leg    [swing forward, out, in]   knee [bend]   (the body is then put on the ground by its lowest point)
  step   [forward, out, up, toe down]   where a foot stands, in leg lengths. Without leg or step the feet stay planted.
  move   [forward, to its left, up]     the hips, in leg lengths
  reach  [forward, out, up]             where a hand goes, in arm lengths, measured from `reach_from` (face or chest)
`arms`, `elbows`, `hands`, `legs`, `knees`, `steps`, `reaches` set both sides.
"""
import bisect, glob, json, math, os, random
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIDES = {"arms": "arm", "elbows": "elbow", "hands": "hand", "legs": "leg", "knees": "knee", "steps": "step", "reaches": "reach", "f_legs": "f_leg", "h_legs": "h_leg", "f_knees": "f_knee", "h_knees": "h_knee", "f_steps": "f_step", "h_steps": "h_step"}
LIMB = {"arm": "upper_arm", "elbow": "fore_arm", "hand": "hand", "leg": "thigh", "knee": "shin", "f_leg": "f_thigh", "f_knee": "f_shin", "h_leg": "h_thigh", "h_knee": "h_shin"}
TRUNK = ("hips", "spine", "neck", "head", "jaw", "tail", "cape")
KEYS = {"t", "move", *TRUNK, *SIDES, *[k + e for k in SIDES.values() for e in (".L", ".R")]}
IDLE = 4.0                                                        # seconds of one idle round


class AnimError(Exception):
    pass


def rx(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def full(v, n=3): return list(v) + [0] * (n - len(v))


def quat(M):
    t = M[0, 0] + M[1, 1] + M[2, 2]
    if t > 0:
        s = math.sqrt(t + 1) * 2; q = (s / 4, (M[2, 1] - M[1, 2]) / s, (M[0, 2] - M[2, 0]) / s, (M[1, 0] - M[0, 1]) / s)
    else:
        i = int(np.argmax(np.diag(M))); j, k = (i + 1) % 3, (i + 2) % 3; s = math.sqrt(max(1e-12, 1 + M[i, i] - M[j, j] - M[k, k])) * 2; v = [0, 0, 0]; v[i] = s / 4; v[j] = (M[j, i] + M[i, j]) / s; v[k] = (M[k, i] + M[i, k]) / s; q = ((M[k, j] - M[j, k]) / s, *v)
    return np.array(q) / np.linalg.norm(q)


def matrix(q):
    w, x, y, z = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


# ---------------------------------------------------------------- actions
def load_actions():
    A = {}
    for f in sorted(glob.glob(os.path.join(HERE, "kits", "actions", "*.json"))):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise AnimError("%s is not correct JSON: line %d, column %d: %s" % (os.path.basename(f), e.lineno, e.colno, e.msg))
        for n, a in d.items():
            where = "%s, action '%s': " % (os.path.basename(f), n); K = a.get("keys")
            if a.get("rig") not in ("human", "four") or not K or not a.get("length"):
                raise AnimError(where + "needs rig (human or four), length and keys")
            bad = set(a) - {"rig", "length", "keys", "about", "loop", "hold", "free", "seat", "reach_from", "ground", "blend"}
            for k in K:
                bad |= set(k) - KEYS
                if not isinstance(k.get("t"), (int, float)) or any(not isinstance(v, list) or not 1 <= len(v) <= 4 or any(not isinstance(x, (int, float)) for x in v) for q, v in k.items() if q != "t"):
                    raise AnimError(where + "every key needs a time t and lists of numbers")
            if bad:
                raise AnimError(where + "unknown words: %s. Known: %s" % (", ".join(sorted(bad)), ", ".join(sorted(KEYS))))
            if [k["t"] for k in K] != sorted(k["t"] for k in K) or K[-1]["t"] > a["length"] + 1e-6:
                raise AnimError(where + "times must go up and stay inside the length")
            T = {}
            for k in K:
                for q, v in k.items():
                    if q != "t":
                        for r in ([SIDES[q] + ".L", SIDES[q] + ".R"] if q in SIDES else [q]):
                            T.setdefault(r, []).append((float(k["t"]), full(v, 4)))
            A[(a["rig"], n)] = dict(a, tracks=T)
    return A


def track(K, t, length, loop):
    if len(K) == 1:
        return K[0][1]
    if loop:
        t %= length
        if K[0][0] > 0 or K[-1][0] < length - 1e-6:
            K = [(K[-1][0] - length, K[-1][1])] + K + [(K[0][0] + length, K[0][1])]
    if t <= K[0][0]:
        return K[0][1]
    for (a, u), (b, v) in zip(K, K[1:]):
        if t <= b:
            w = ease((t - a) / (b - a)) if b > a else 1; return [x + (y - x) * w for x, y in zip(u, v)]
    return K[-1][1]


# ---------------------------------------------------------------- the body
class Rig:
    def __init__(self, m):
        self.m = m; self.names = [b["name"] for b in m["bones"]]; self.i = {n: k for k, n in enumerate(self.names)}; self.par = [self.i.get(b["parent"], -1) for b in m["bones"]]
        order = []
        while len(order) < len(self.names):
            order += [k for k in range(len(self.names)) if k not in order and (self.par[k] < 0 or self.par[k] in order)]
        self.order = order; self.head = np.array([b["head"] for b in m["bones"]]); self.tail = np.array([b["tail"] for b in m["bones"]]); self.V = np.array(m["verts"]); self.vb = np.array(m["vb"]); self.human = m["rig"] == "human"
        L = m["legs"][0]; self.l = float(self.head[self.i[L["up"]]][2] - self.head[self.i[L["foot"]]][2]); self.hipz = float(self.head[self.i[L["up"]]][2]); skip = [self.i[n] for n in ("item.L", "item.R", "cape", "tail") if n in self.i]; self.solid = ~np.isin(self.vb, skip)
        self.stance = {k: full(v) for k, v in m["stance"].items()}; k = math.sqrt(self.l / .83); self.speed = (1.3 * k, 3.4 * k) if self.human else (1.25 * k, 5.6 * k); self.stride = (1.52 * self.l, 2.9 * self.l) if self.human else (1.45 * self.l, 4.2 * self.l)
        self.sole = {q["foot"]: self.V[self.vb == self.i[q["foot"]]] - self.head[self.i[q["foot"]]] for q in m["legs"]}; self.arms = np.isin(self.vb, [self.i[n] for n in ("hand.L", "hand.R", "fore_arm.L", "fore_arm.R") if n in self.i])
        if self.human:
            self.la = [float(np.linalg.norm(self.head[self.i["fore_arm.L"]] - self.head[self.i["upper_arm.L"]])), float(np.linalg.norm(self.head[self.i["hand.L"]] - self.head[self.i["fore_arm.L"]])) + .08 * m["size"]]
            h = self.V[self.vb == self.i["head"]]; n = self.head[self.i["head"]]; t = self.tail[self.i["head"]]; f = h[abs(h[:, 2] - (n[2] + .3 * (t[2] - n[2]))) < .12 * (t[2] - n[2])]; self.face = np.array([0, (f[:, 1].min() if len(f) else -.1), n[2] + .42 * (t[2] - n[2])]); c = self.V[self.vb == self.i["spine"]]; self.chest = np.array([0, c[:, 1].min(), self.head[self.i["upper_arm.L"]][2]])

    @staticmethod
    def limb(v, s, knee=False):
        a, b, c = v[:3]; return rx(a) if knee else rz(-c * s) @ ry(-b * s) @ rx(-a)

    @staticmethod
    def trunk(v): return rz(v[2]) @ ry(v[1]) @ rx(v[0])

    def solve(self, tracks, move=(0, 0, 0), feet=None, free="", seat=None, reach_from="chest", ground=False, again=False):
        """Pose -> rotation of every joint. tracks: name -> angles. feet: leg number -> [forward, out, up, toe] in metres."""
        n = len(self.names); L = [None] * n; R = [None] * n; T = [None] * n; l = self.l; loc = np.array([move[1] * l, -move[0] * l, move[2] * l]); legs = {}
        if seat:
            loc += (0, .42 * l, seat + self.V[self.vb == self.i["thigh.L"]][:, 0].std() * 1.2 - self.hipz)
        for k, q in enumerate(self.m["legs"]):
            legs[self.i[q["up"]]] = (k, q)
        done = set(); fk = {}
        for name, v in tracks.items():
            b, dot, e = name.partition("."); s = 1 if e == "L" else -1
            if b in LIMB:
                fk[self.i[LIMB[b] + "." + e]] = self.limb(v, s, "knee" in b)
            elif b in TRUNK and b in self.i:
                st = self.stance.get(b, (0, 0, 0)); fk[self.i[b]] = self.trunk([v[0] + st[0], v[1] + st[1], v[2] + st[2]])
        for name, v in self.stance.items():
            if self.i[name] not in fk:
                fk[self.i[name]] = self.limb(v, 1 if name.endswith(".L") else -1) if "." in name else self.trunk(v)
        for b in self.order:
            p = self.par[b]; Rp, Tp = (R[p], T[p]) if p >= 0 else (np.eye(3), loc)
            if b not in done:
                M = fk.get(b, np.eye(3)); nm = self.names[b]
                if b in legs and b not in fk and self.i[legs[b][1]["lo"]] not in fk:
                    k, q = legs[b]; s = 1 if q["up"].endswith(".L") else -1; f = feet.get(k, (0, 0, 0, 0)) if feet else (0, 0, 0, 0); b1, b2 = self.i[q["lo"]], self.i[q["foot"]]; H, K, A = self.head[b], self.head[b1], self.head[b2]; F = self.sole[q["foot"]]; G = F @ rx(f[3]).T; c = G[:, 2].argmin(); A = A + (0, F[c][1] - G[c][1], F[c][2] - G[c][2])      # roll over heel or toe
                    d = Rp.T @ (A + (s * f[1], -f[0], f[2]) - Tp) - H; A = self.head[b2]; l1, l2 = np.linalg.norm(K - H), np.linalg.norm(A - K); phi = math.degrees(math.atan2(-d[0], -d[2])); y, z = d[1], -math.hypot(d[0], d[2]); D = math.hypot(y, z); c = min(max(D, abs(l1 - l2) * 1.02), (l1 + l2) * .9995); y, z = y * c / D, z * c / D
                    a = math.acos(max(-1, min(1, (l1 * l1 + c * c - l2 * l2) / (2 * l1 * c)))); th = math.atan2(y, -z) + (a if q["back"] else -a); u0 = math.atan2(K[1] - H[1], H[2] - K[2]); v0 = math.atan2(A[1] - K[1], K[2] - A[2]); ky, kz = l1 * math.sin(th), -l1 * math.cos(th); be = math.atan2(y - ky, -(z - kz))
                    M = ry(phi) @ rx(math.degrees(th - u0)); L[b1] = rx(math.degrees(be - v0 - th + u0)); L[b2] = (Rp @ M @ L[b1]).T @ rx(f[3]); done |= {b1, b2}
                elif nm.startswith("upper_arm") and "reach" + nm[-2:] in tracks:
                    v = tracks["reach" + nm[-2:]]; s = 1 if nm.endswith("L") else -1; l1, l2 = self.la; al = l1 + l2; an = self.i["head" if reach_from == "face" else "spine"]; P = (self.face if reach_from == "face" else self.chest) + (s * v[1] * al, -v[0] * al, v[2] * al)
                    if reach_from == "face":                      # the head turns on the same chest
                        hb = self.head[an]; Lh = fk.get(an, np.eye(3)); P = hb + Lh @ (P - hb)
                    d = P - self.head[b]; D = np.linalg.norm(d); d = d / D; D = min(max(D, abs(l1 - l2) + .02 * al), al * .999); hint = np.array([s * .75, .35, -1.0]); hint -= d * hint.dot(d); hint /= np.linalg.norm(hint); a = math.acos(max(-1, min(1, (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D)))); u = d * math.cos(a) + hint * math.sin(a); w = d * D - u * l1; w /= np.linalg.norm(w); bend = math.acos(max(-1, min(1, float(u.dot(w))))); pn = w - u * u.dot(w); pn = pn / (np.linalg.norm(pn) + 1e-9)
                    M = np.column_stack([np.cross(-pn, -u), -pn, -u]); fb = self.i["fore_arm" + nm[-2:]]; L[fb] = rx(-math.degrees(bend)); done.add(fb); hb = self.i["hand" + nm[-2:]]
                    if "hand" + nm[-2:] not in tracks:
                        L[hb] = np.eye(3); done.add(hb)
                L[b] = M
            R[b] = Rp @ L[b]; T[b] = Tp + Rp @ (self.head[b] - L[b] @ self.head[b])
        if ground:
            V = self.skin(R, T); loc = loc - (0, 0, float(V[self.solid][:, 2].min()))
        elif self.arms.any() and not again:                       # long arms: do not reach through the floor
            low = float(self.skin(R, T)[self.arms][:, 2].min())
            if low < .01:
                return self.solve(tracks, (move[0], move[1], move[2] + (.01 - low) / l), feet, free, seat, reach_from, ground, True)
        return np.array([quat(m) for m in L]), loc, np.array([0.0 if "L" in free else 1.0, 0.0 if "R" in free else 1.0])

    def skin(self, R, T): R, T = np.array(R), np.array(T); return np.einsum("nij,nj->ni", R[self.vb], self.V) + T[self.vb]

    def points(self, q, loc, hide=(1, 1)):
        """Mesh in this pose, for draft pictures and tests."""
        n = len(self.names); R = [None] * n; T = [None] * n
        for b in self.order:
            p = self.par[b]; Rp, Tp = (R[p], T[p]) if p >= 0 else (np.eye(3), np.array(loc)); M = matrix(q[b]); s = hide[0] if self.names[b] == "item.L" else hide[1] if self.names[b] == "item.R" else 1; M = M * max(s, .001); R[b] = Rp @ M; T[b] = Tp + Rp @ (self.head[b] - M @ self.head[b])
        return self.skin(R, T)

    # ------------------------------------------------ walking
    def gait(self, ph, run, S, rise=lambda d: 0.0, turn=False):
        """ph: rounds of the step cycle. S: way per round. rise(d): how much higher the ground is d metres ahead."""
        l = self.l; duty = (.36 if run else .60) if self.human else (.27 if run else .64); lift = (.22 if run else .10) * l; feet = {}; cos = lambda x: math.cos(2 * math.pi * x)
        for k, q in enumerate(self.m["legs"]):
            p = (ph - (q["run"] if run and "run" in q else q["phase"])) % 1.0; h = duty * S / 2
            if p < duty:
                u = p / duty; f = h * (1 - 2 * u); up = 0; toe = -14 * (1 - ease(u / .18)) + (34 if self.human else 20) * ease((u - .68) / .32)
            else:
                u = (p - duty) / (1 - duty); f = h * (2 * ease(u) - 1); up = lift * math.sin(math.pi * u); toe = (34 if self.human else 20) * (1 - ease(u / .7)) - 14 * ease((u - .6) / .4)
            feet[k] = (f, 0, up + rise(f), toe * (.4 if turn else 1))
        if self.human:
            A = 42 if run else 20; sw = {}
            for e, s in ((".L", 0), (".R", .5)):
                a, f = self.stance["upper_arm" + e], self.stance["fore_arm" + e]; k = .25 if abs(f[0]) > 40 else 1; w = -cos(ph - s) * (.3 if turn else 1); sw["arm" + e] = [a[0] + A * w * k, a[1], a[2]]; sw["elbow" + e] = [f[0] + ((58 if run else 8) + 12 * w) * k, f[1], f[2]]
                if "hand" + e in self.stance and k < 1:           # keep a pole upright
                    sw["hand" + e] = [self.stance["hand" + e][0] - A * w * k - (58 if run else 8) * k - 12 * w * k, 0, 0]
            c = cos(ph) * (.3 if turn else 1); mv = (0, 0, (-.075 if run else -.062) - (.045 if run else .016) * cos(2 * (ph - (.18 if run else .05)))); T = dict(sw, hips=[6 if run else 1, 0, -6 * c], spine=[8 if run else 2, 0, 12 * c], head=[-8 if run else -2, 0, -6 * c], cape=[34 + 6 * cos(2 * ph) if run else 9 + 4 * cos(2 * ph), 0, 0])
        else:
            c = cos(ph); mv = (0, 0, -.05 + (.06 * cos(ph - .75) if run else .012 * cos(2 * ph))); T = dict(hips=[9 * cos(ph - .3) if run else 0, 0, 0 if run else 2 * c], spine=[-12 * cos(ph - .25) if run else 0, 0, 0 if run else -3 * c], neck=[8 * cos(ph - .2) if run else 3 * cos(2 * ph), 0, 0], tail=[26 if run else 6, 0, 8 * c], head=[-4 * cos(ph - .2) if run else 0, 0, 0])
        return self.solve(T, mv, feet)

    def act(self, a, t):
        """One action at time t."""
        lp = a.get("loop", False); T = {k: track(K, t, a["length"], lp) for k, K in a["tracks"].items()}; mv = T.pop("move", (0, 0, 0)); feet = {}; l = self.l
        for k, q in enumerate(self.m["legs"]):
            pre, e = ("", q["up"][-2:]) if self.human else (q["up"][:2], q["up"][-2:]); v = T.pop(pre + "step" + e, None)
            if v:
                feet[k] = (v[0] * l, v[1] * l, v[2] * l, v[3])
        fk = any("leg" in k or "knee" in k for k in T)
        return self.solve(T, mv, feet, a.get("free", ""), a.get("seat"), a.get("reach_from", "chest"), a.get("ground", fk))


def blend(a, b, w):
    q = np.where((a[0] * b[0]).sum(1)[:, None] < 0, -b[0], b[0]); q = a[0] * (1 - w) + q * w; return q / np.linalg.norm(q, axis=1)[:, None], a[1] * (1 - w) + b[1] * w, a[2] * (1 - w) + b[2] * w


# ---------------------------------------------------------------- steps -> keys
class Path:
    """A way on the ground: place, height and direction after s metres."""
    def __init__(self, pts):
        self.P = np.array(pts, float); d = np.linalg.norm(np.diff(self.P[:, :2], axis=0), axis=1); self.S = np.concatenate([[0], np.cumsum(d)]); self.D = float(self.S[-1])

    def at(self, s): s = min(max(s, 0), self.D); return np.array([np.interp(s, self.S, self.P[:, k]) for k in range(3)])
    def heading(self, s): a, b = self.at(s - .22), self.at(s + .22); return math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))       # 0 looks at -y


def near(a, ref):
    """The same direction as a, as close to ref as possible."""
    return ref + (a - ref + 180) % 360 - 180


def compile(rig, actions, plan, start, heading, fps, first=0, until=None, loop=False, seed="", every=None):
    """plan: [{"do": name, "sec": s}, {"move": [[x, y, z], ...], "run": 0/1}, {"turn": degrees}].
    Gives frames, place, heading, joint quaternions, hip offsets and hand scales, and the time of every step."""
    kind = "human" if rig.human else "four"; idle = actions[(kind, "idle")]; off = random.Random(str(seed)).uniform(0, IDLE); pos = np.array(start, float); hd = float(heading); segs = []; t = 0.0
    zero = lambda u: rig.act(idle, u + off)

    def put(sec, pose, root, bl, **k):
        nonlocal t
        segs.append(dict(t0=t, t1=t + sec, pose=pose, root=root, bl=bl, **k)); t += sec

    def stand(p, h): return lambda u: (p, h)
    if plan and "do" not in plan[0]:
        put(.3, zero, stand(pos, hd), 0, idle=True)
    for n, s in enumerate(plan):
        if "do" in s:
            a = actions.get((kind, s["do"]))
            if a is None:
                raise AnimError("there is no action '%s' for this body. Actions: %s" % (s["do"], ", ".join(sorted(k[1] for k in actions if k[0] == kind))))
            sec = s.get("sec") or a["length"] * (1 if not a.get("loop") else max(1, round(2 / a["length"]))); fk = any("leg" in k or "knee" in k for k in a["tracks"]) or a.get("seat")
            put(sec, zero if s["do"] == "idle" else (lambda u, a=a, t0=t: rig.act(a, u)) if a.get("loop") else (lambda u, a=a: rig.act(a, min(u, a["length"]))), stand(pos, hd), a.get("blend", .55 if fk else .28), slow=bool(fk), hold=a.get("hold"), step=n, idle=s["do"] == "idle")
        elif "turn" in s:
            h = near(s["turn"], hd); d = h - hd
            if abs(d) < 4:
                continue
            sec = max(.35, abs(d) / 230); N = max(.5, round(2 * sec * 1.5) / 2); put(sec, lambda u, sec=sec, N=N: rig.gait(.3 + N * min(1, u / sec), False, .02, turn=True), lambda u, p=pos, a=hd, d=d, sec=sec: (p, a + d * ease(u / sec)), .15, step=n); hd = h
        else:
            P = Path(s["move"]); r = int(bool(s.get("run"))); D = P.D
            if D < .05:
                continue
            h0 = near(P.heading(0), hd)
            if abs(h0 - hd) > 25:
                sec = max(.3, abs(h0 - hd) / 260); put(sec, lambda u, sec=sec: rig.gait(.3 + .5 * min(1, u / sec), False, .02, turn=True), lambda u, p=pos, a=hd, d=h0 - hd, sec=sec: (p, a + d * ease(u / sec)), .15, step=n); hd = h0
            v = rig.speed[r] * s.get("speed", 1.0); ta = min(.4 if not r else .6, D / v); sec = D / v + ta; S0 = rig.stride[r]; N = max(.5, round(2 * D / S0) / 2); S = D / N
            way = lambda u, D=D, v=v, ta=ta, sec=sec: v * u * u / 2 / ta if u < ta else v * (u - ta / 2) if u < sec - ta else D - v * max(0, sec - u) ** 2 / 2 / ta
            H = [hd]; X = np.arange(0, D + .1, .1)
            for x in X[1:]:
                H.append(near(P.heading(x), H[-1]))
            H[0] = H[1] if len(H) > 1 else H[0]
            put(sec, lambda u, P=P, S=S, r=r, way=way: rig.gait(.3 + way(u) / S, r, S, lambda f, s0=way(u): P.at(s0 + f)[2] - P.at(s0)[2]), lambda u, P=P, way=way, X=X, H=H: (P.at(way(u)), float(np.interp(way(u), X, H))), .22, step=n); pos = P.at(D); hd = H[-1]
    end = t; last = segs[-1] if segs else None
    if loop:
        T = math.ceil((t + .35) / IDLE) * IDLE; put(T - t, zero, stand(pos, hd), .3, idle=True)
        segs[0]["pose0"] = True
    elif last is None or not last.get("hold"):
        put(max((until or 0) - t, 1.0), zero, stand(pos, hd), .55 if last and last.get("slow") else .3, idle=True)
    else:
        last["t1"] = max(last["t1"], until or 0)
    T = segs[-1]["t1"]; step = every or max(1, round(fps / 12)); frames = list(range(0, int(math.ceil(T * fps)) + 1, step)); out = dict(frames=[], loc=[], heading=[], quat=[], hips=[], scale=[]); starts = [s["t0"] for s in segs]

    def pose(i, u, depth=0):
        s = segs[i]; g = u - s["t0"]; me = s["pose"](u if s.get("idle") else g); bl = max(s["bl"], .55 if i and segs[i - 1].get("slow") else 0); bl = min(bl, (s["t1"] - s["t0"]) * .8)
        if i and g < bl and depth < 3:
            me = blend(pose(i - 1, u if segs[i - 1].get("idle") else min(u, segs[i - 1]["t1"] + (0 if "do" not in plan[segs[i - 1].get("step", 0)] else 9)), depth + 1), me, ease(g / bl))
        return me
    if loop and frames[-1] != round(T * fps):
        frames = [f for f in frames if f < round(T * fps)] + [round(T * fps)]
    prev = None
    for f in frames:
        u = min(f / fps, T); i = max(0, bisect.bisect_right(starts, u + 1e-9) - 1); s = segs[i]; p, h = s["root"](min(u - s["t0"], s["t1"] - s["t0"])); q, loc, sc = pose(i, u)
        if prev is not None:
            q = np.where((q * prev).sum(1)[:, None] < 0, -q, q)
        prev = q; out["frames"].append(first + f); out["loc"].append([round(float(x), 4) for x in p]); out["heading"].append(round(h, 2)); out["quat"].append(q); out["hips"].append(loc); out["scale"].append(sc)
    out["end"] = first + int(round(end * fps)); out["times"] = [(s.get("step"), round(s["t0"], 2), round(s["t1"], 2)) for s in segs]; out["pos"] = [float(x) for x in pos]; out["last_heading"] = hd; return out


def packed(o):
    """For the way to Blender."""
    return dict(frames=o["frames"], loc=o["loc"], heading=o["heading"], quat=np.round(np.array(o["quat"]), 4).tolist(), hips=np.round(np.array(o["hips"]), 4).tolist(), scale=np.round(np.array(o["scale"]), 3).tolist())
