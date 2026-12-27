"""Simple low-poly props from a short recipe. No GPU, no Blender, about 2 seconds. Guide: PROP_KIT.md

    python prop_kit.py make NAME ...     prop_specs/NAME.json -> textured/gen_NAME.glb and qa/NAME_sheet.png
    python prop_kit.py list              recipes, and which have a prop
    python prop_kit.py sheet A B C ...   one picture of several finished recipes
"""
import copy, glob, json, math, os, random, struct, sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); SPEC, OUT, QA, REFS = (os.path.join(HERE, d) for d in ("prop_specs", "textured", "qa", "refs"))
COMMON = {"shape", "color", "at", "turn", "metal", "rough", "glow", "copies", "mirror", "id"}
SHAPES = {"ball": ({"size"}, {"sides", "rings", "bumps", "seed"}), "lathe": ({"profile"}, {"sides", "scale"}), "box": ({"size"}, {"top"}), "bar": ({"from", "to", "w"}, {"h", "w2", "h2", "sides"}), "outline": ({"points", "thick"}, {"bevel"}), "tube": ({"path", "r"}, {"sides"}), "leaf": ({"path", "w"}, {"fold"})}


class Bad(Exception):
    pass


def rot(t):
    a, b, c = (math.radians(v) for v in t); X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]); Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]]); Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]); return Z @ Y @ X


def rings(R, cap=True):
    """Faces between loops of equal length."""
    V = [p for r in R for p in r]; n = len(R[0]); F = [[i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k] for i in range(len(R) - 1) for k in range(n)]
    if cap:
        F += [list(range(n))[::-1], [(len(R) - 1) * n + k for k in range(n)]]
    return V, F


def sweep(P, r, sides, flat=1.0, twist=0.0):
    P = [np.array(p, float) for p in P]; r = r if isinstance(r, list) else [r] * len(P); R = []; up = None
    if len(r) != len(P):
        raise Bad("r needs one number, or one for every point of the path (%d)" % len(P))
    for i, p in enumerate(P):
        d = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]; d = d / (np.linalg.norm(d) or 1)
        if up is None:
            up = np.array([0, 0, 1.0]) if abs(d[2]) < .9 else np.array([0, 1.0, 0])
        s = np.cross(d, up); s /= np.linalg.norm(s); up = np.cross(s, d); R.append([tuple(p + max(r[i], 1e-4) * (math.cos(2 * math.pi * (k + .5) / sides) * s + flat * math.sin(2 * math.pi * (k + .5) / sides) * up)) for k in range(sides)])
    return rings(R)


def part(p):
    """Points and faces of one part, around its own zero point."""
    k = p["shape"]
    if k == "ball":
        n, m = int(p.get("sides", 8)), int(p.get("rings", 5)); sx, sy, sz = (v / 2 for v in p["size"]); rng = random.Random(p.get("seed", 1)); b = p.get("bumps", 0); R = []
        for i in range(1, m):
            a = math.pi * i / m; R.append([tuple(c * (1 + rng.uniform(-b, b)) for c in (sx * math.sin(a) * math.cos(2 * math.pi * (j + .5 * (i % 2)) / n), sy * math.sin(a) * math.sin(2 * math.pi * (j + .5 * (i % 2)) / n), -sz * math.cos(a))) for j in range(n)])
        V, F = rings(R, False); N = len(V); V += [(0, 0, -sz), (0, 0, sz)]; F = [t for i, q in enumerate(F) for t in (([q[0], q[1], q[2]], [q[0], q[2], q[3]]) if (i // n) % 2 == 0 else ([q[0], q[1], q[3]], [q[1], q[2], q[3]]))]; F += [[N, (j + 1) % n, j] for j in range(n)] + [[N + 1, (m - 2) * n + j, (m - 2) * n + (j + 1) % n] for j in range(n)]; return V, F
    if k == "lathe":
        n = int(p.get("sides", 8)); q = p.get("scale", [1, 1]); return rings([[(max(r, 1e-4) * math.cos(2 * math.pi * (j + .5) / n) * q[0], max(r, 1e-4) * math.sin(2 * math.pi * (j + .5) / n) * q[1], z) for j in range(n)] for r, z in p["profile"]])
    if k == "box":
        x, y, z = p["size"]; t = p.get("top", [1, 1]); return rings([[(-x / 2 * a, -y / 2 * b, h), (x / 2 * a, -y / 2 * b, h), (x / 2 * a, y / 2 * b, h), (-x / 2 * a, y / 2 * b, h)] for a, b, h in ((1, 1, 0), (t[0], t[1], z))])
    if k == "bar":
        s = int(p.get("sides", 4)); w, w2 = p["w"], p.get("w2", p["w"]); f = p.get("h", w) / w; c = math.cos(math.pi / s); return sweep([p["from"], p["to"]], [w / 2 / c, w2 / 2 / c], s, f)
    if k == "tube":
        return sweep(p["path"], p["r"], int(p.get("sides", 6)))
    if k == "outline":
        P = [tuple(q) for q in p["points"]]; t = p["thick"] / 2; b = p.get("bevel", 0)
        if sum(P[i - 1][0] * P[i][1] - P[i][0] * P[i - 1][1] for i in range(len(P))) < 0:
            P = P[::-1]
        c = np.mean(P, 0); sh = [tuple(np.array(q) + (c - q) * b) for q in P]; return rings([[(x, y, z) for x, z in Q] for y, Q in (((-t, sh), (0, P), (t, sh)) if b else ((-t, P), (t, P)))])
    if k == "leaf":
        P = [np.array(q, float) for q in p["path"]]; w = p["w"] if isinstance(p["w"], list) else [p["w"] * v for v in np.sin(np.linspace(.35, math.pi, len(P)))]; V, F = [], []
        if len(w) != len(P):
            raise Bad("w needs one number, or one for every point of the path (%d)" % len(P))
        for i, q in enumerate(P):
            d = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]; s = np.cross(d, (0, 0, 1.0)); s = s / np.linalg.norm(s) if np.linalg.norm(s) > 1e-6 else np.array([1.0, 0, 0]); u = np.cross(s, d); u /= np.linalg.norm(u) or 1; h = w[i] / 2; V += [tuple(q - s * h + u * h * p.get("fold", .4)), tuple(q), tuple(q + s * h + u * h * p.get("fold", .4))]
        for i in range(len(P) - 1):
            a = i * 3; F += [[a, a + 1, a + 4, a + 3], [a + 1, a + 2, a + 5, a + 4]]
        return V, F


def triangles(P, F):
    """Splits faces. Outlines may have dents, so ears are cut off one by one."""
    T = []
    for f in F:
        if len(f) < 5:
            T += [[f[0], f[i], f[i + 1]] for i in range(1, len(f) - 1)]; continue
        Q = P[f]; n = sum(np.cross(Q[i - 1], Q[i]) for i in range(len(f))); ax = int(np.argmax(abs(n))); a, b = [(1, 2), (2, 0), (0, 1)][ax]; s = 1 if n[ax] > 0 else -1; q = {i: (P[i][a] * s, P[i][b]) for i in f}; I = list(f); cr = lambda o, u, v: (q[u][0] - q[o][0]) * (q[v][1] - q[o][1]) - (q[u][1] - q[o][1]) * (q[v][0] - q[o][0])
        while len(I) > 3:
            for k in range(len(I)):
                o, u, v = I[k - 1], I[k], I[(k + 1) % len(I)]
                if cr(o, u, v) > 0 and not any(cr(o, u, x) >= 0 and cr(u, v, x) >= 0 and cr(v, o, x) >= 0 for x in I if x not in (o, u, v)):
                    T.append([o, u, v]); I.pop(k); break
            else:
                T += [[I[0], I[i], I[i + 1]] for i in range(1, len(I) - 1)]; I = I[:3]; break
        else:
            T.append(I)
    return T


def build(spec, name):
    if set(spec) - {"parts", "about"} or not isinstance(spec.get("parts"), list) or not spec["parts"]:
        raise Bad('%s.json must look like {"about": "...", "parts": [ ... ]}' % name)
    L = []
    for i, p in enumerate(spec["parts"]):
        w = "part %d (%s)" % (i + 1, p.get("id") or p.get("shape")); k = p.get("shape")
        if k not in SHAPES:
            raise Bad("%s: shape '%s' is unknown. Shapes: %s" % (w, k, ", ".join(SHAPES)))
        need, opt = SHAPES[k]; miss = need - set(p); more = set(p) - need - opt - COMMON
        if miss or more:
            raise Bad("%s: %s. A %s needs %s and may have %s" % (w, "; ".join((["missing " + ", ".join(sorted(miss))] if miss else []) + (["unknown " + ", ".join(sorted(more))] if more else [])), k, ", ".join(sorted(need)), ", ".join(sorted(opt | COMMON - {"shape"}))))
        c = p.get("color", "")
        if not (isinstance(c, str) and len(c) == 7 and c[0] == "#" and all(x in "0123456789abcdefABCDEF" for x in c[1:])):
            raise Bad('%s: color must look like "#8a6230"' % w)
        try:
            V, F = part(p); V = np.array(V, float); M = rot(p.get("turn", [0, 0, 0])); at = np.array(p.get("at", [0, 0, 0]), float); V = V @ M.T + at; C = [V]; cp = p.get("copies")
            if cp:
                if not isinstance(cp, dict) or set(cp) - {"ring", "r", "start", "list", "sweep"} or not ("ring" in cp or "list" in cp):
                    raise Bad('copies is {"ring": 6, "r": 0.1} or {"list": [[x, y, z, turn], ...]}')
                if "list" in cp:
                    C = [V @ rot([0, 0, (list(q) + [0])[3] if len(q) > 3 else 0]).T + np.array(q[:3], float) for q in cp["list"]]
                else:
                    n = int(cp["ring"]); C = [(V + [cp.get("r", 0), 0, 0]) @ rot([0, 0, cp.get("start", 0) + cp.get("sweep", 360) * j / n]).T for j in range(n)]
            T = triangles(np.array(part(p)[0], float), F)
        except Bad as e:
            raise Bad("%s: %s" % (w, e))
        except (TypeError, ValueError, IndexError, ZeroDivisionError) as e:
            raise Bad("%s: a value has the wrong form (%s). See PROP_KIT.md" % (w, e))
        T = np.array(T)
        for Q in C:
            for m in ((1, -1) if p.get("mirror") else (1,)):
                W = Q.copy()
                if m < 0:
                    W[:, {"x": 0, "y": 1}.get(p["mirror"], 0)] *= -1
                t = W[T]; vol = np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum(); c0 = W.mean(0); u = t - c0; vol = np.einsum("ij,ij->i", u[:, 0], np.cross(u[:, 1], u[:, 2])).sum()
                if vol < 0 and k != "leaf":
                    t = t[:, ::-1]
                ar = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1); L.append(dict(name=w, tri=t[ar > 1e-10], color=c.lower(), metal=float(p.get("metal", 0)), rough=float(p.get("rough", .85)), glow=float(p.get("glow", 0))))
    A = np.concatenate([q["tri"].reshape(-1, 3) for q in L]); lo, hi = A.min(0), A.max(0); off = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    for q in L:
        q["tri"] = q["tri"] - off
    return L, hi - lo


def loose(L, size):
    """Parts that touch nothing."""
    S = []
    for q in L:
        t = q["tri"]; n = 5; W = [(i / n, j / n) for i in range(n + 1) for j in range(n + 1 - i)]; S.append(np.concatenate([t[:, 0] * (1 - a - b) + t[:, 1] * a + t[:, 2] * b for a, b in W]))
    gap = max(size) * .025; g = list(range(len(L)))

    def root(i):
        while g[i] != i:
            i = g[i]
        return i
    for i in range(len(L)):
        for j in range(i):
            if root(i) != root(j) and (S[i].min(0) - gap <= S[j].max(0)).all() and (S[j].min(0) - gap <= S[i].max(0)).all():
                a, b = S[i][:: max(1, len(S[i]) // 1500)], S[j][:: max(1, len(S[j]) // 1500)]
                box = ((S[j] > S[i].min(0)) & (S[j] < S[i].max(0))).all(1).any() and ((S[i] > S[j].min(0)) & (S[i] < S[j].max(0))).all(1).any()
                if box or min(np.linalg.norm(b - p, axis=1).min() for p in a) < gap:
                    g[root(i)] = root(j)
    R = {}
    for i in range(len(L)):
        R.setdefault(root(i), []).append(i)
    big = max(R.values(), key=len); return sorted({L[i]["name"] for r in R.values() if r is not big and min(S[k][:, 2].min() for k in r) > gap for i in r})


def lin(c): return [((int(c[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 if int(c[i:i + 2], 16) > 10 else int(c[i:i + 2], 16) / 255 / 12.92 for i in (1, 3, 5)]


def glb(L, name, path):
    G = {}
    for q in L:
        G.setdefault((q["color"], q["metal"], q["rough"], q["glow"]), []).append(q["tri"])
    b = b""; views, acc, mats, prims = [], [], [], []
    for (c, m, r, g), T in G.items():
        t = np.concatenate(T)[:, :, [0, 2, 1]] * [1, 1, -1]; n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None]; P = t.reshape(-1, 3).astype("<f4"); N = np.repeat(n, 3, 0).astype("<f4"); mt = dict(name="%s_%s" % (name, c[1:]), doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=lin(c) + [1], metallicFactor=m, roughnessFactor=r))
        if g:
            mt["emissiveFactor"] = [min(1, v * g) for v in lin(c)]
        mats.append(mt)
        for A in (P, N):
            views.append(dict(buffer=0, byteOffset=len(b), byteLength=A.nbytes, target=34962)); acc.append(dict(bufferView=len(views) - 1, componentType=5126, count=len(A), type="VEC3", **(dict(min=[float(v) for v in A.min(0)], max=[float(v) for v in A.max(0)]) if A is P else {}))); b += A.tobytes()
        prims.append(dict(attributes=dict(POSITION=len(acc) - 2, NORMAL=len(acc) - 1), material=len(mats) - 1))
    j = json.dumps(dict(asset=dict(version="2.0", generator="prop_kit"), scene=0, scenes=[dict(nodes=[0], name="prop_kit")], nodes=[dict(mesh=0, name=name)], meshes=[dict(name=name, primitives=prims)], materials=mats, accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(b))])).encode(); j += b" " * (-len(j) % 4); tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(b)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(b), b"BIN\0") + b)
    os.replace(tmp, path)


def picture(L, size, az, el, px=420):
    ss = 2; W = px * ss; a, e = math.radians(az), math.radians(el); f = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)]); r = np.array([math.cos(a), math.sin(a), 0]); u = np.cross(f, r); u = u if u[2] >= 0 else -u; c = np.array([0, 0, size[2] / 2]); A = np.concatenate([q["tri"].reshape(-1, 3) for q in L]) - c; k = W * .43 / max(abs(A @ r).max(), abs(A @ u).max(), 1e-6); im = np.full((W, W, 3), (205, 201, 196), np.float32); Z = np.full((W, W), -1e9, np.float32); sun = np.array([-.45, -.6, .75]); sun /= np.linalg.norm(sun)
    for q in L:
        col = np.array([int(q["color"][i:i + 2], 16) for i in (5, 3, 1)], float)
        for t in q["tri"]:
            n = np.cross(t[1] - t[0], t[2] - t[0]); n /= np.linalg.norm(n) or 1; n = n if n @ f > 0 else -n; s = t - c; X, Y, D = W / 2 + s @ r * k, W / 2 - s @ u * k, s @ f; x0, x1, y0, y1 = max(0, int(X.min())), min(W - 1, int(X.max()) + 1), max(0, int(Y.min())), min(W - 1, int(Y.max()) + 1); d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
            if abs(d) < 1e-9 or x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)); a_ = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / d; b_ = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / d; z = a_ * D[0] + b_ * D[1] + (1 - a_ - b_) * D[2]; w = (a_ >= -1e-6) & (b_ >= -1e-6) & (a_ + b_ <= 1 + 1e-6) & (z > Z[y0:y1 + 1, x0:x1 + 1]); Z[y0:y1 + 1, x0:x1 + 1][w] = z[w]; im[y0:y1 + 1, x0:x1 + 1][w] = np.minimum(255, col * (1.1 if q["glow"] else .55 + .55 * max(0, n @ sun)))
    return cv2.resize(im.astype(np.uint8), (px, px), interpolation=cv2.INTER_AREA)


def load(n):
    p = os.path.join(SPEC, n + ".json")
    if not os.path.exists(p):
        raise Bad("there is no recipe %s. Copy one like it: %s" % (p, ", ".join(sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(SPEC, "*.json")))[:30])))
    try:
        return json.load(open(p, encoding="utf-8"))
    except ValueError as e:
        raise Bad("%s is not correct JSON: %s" % (p, e))


def make(n):
    L, size = build(load(n), n); os.makedirs(OUT, exist_ok=True); os.makedirs(QA, exist_ok=True); glb(L, n, os.path.join(OUT, "gen_%s.glb" % n)); t = sum(len(q["tri"]) for q in L); I = []
    for lab, az, el in (("front", 0, 8), ("from the left, above", -40, 30), ("side", 90, 8), ("above", 0, 80)):
        im = picture(L, size, az, el); cv2.putText(im, lab, (8, 20), 0, .5, (60, 60, 60), 1, cv2.LINE_AA); I.append(im)
    r = next((f for f in (os.path.join(REFS, n + e) for e in (".png", ".jpg")) if os.path.exists(f)), None); im = np.vstack([np.hstack(I[:2]), np.hstack(I[2:])])
    if r is not None and (a := cv2.imread(r)) is not None:
        k = min(420 / a.shape[1], 400 / a.shape[0]); a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); c = np.full((840, 420, 3), 230, np.uint8); c[30:30 + a.shape[0], :a.shape[1]] = a; cv2.putText(c, "REFERENCE", (8, 20), 0, .5, (0, 0, 0), 1); im = np.hstack([im, c])
    p = os.path.join(QA, n + "_sheet.png"); cv2.imwrite(p, im); print("%s: %d triangles, %.2f x %.2f x %.2f m (wide, deep, high)" % (n, t, *size)); W = []
    if t > 1500:
        W.append("%d triangles is a lot. Use fewer sides or parts (small prop: under 600)." % t)
    W += ["%s touches nothing. Move it until it meets the prop." % x for x in loose(L, size)]
    if max(size) > 4 or max(size) < .015:
        W.append("the size is strange. Units are metres.")
    for w in W:
        print("CHECK: " + w)
    print("GLB: textured/gen_%s.glb\nLOOK AT THIS IMAGE NOW: %s" % (n, p)); return not W


def main():
    a = sys.argv[1:]
    try:
        if a[:1] == ["list"]:
            for f in sorted(glob.glob(os.path.join(SPEC, "*.json"))):
                n = os.path.basename(f)[:-5]; print("%-22s %s" % (n, "ready" if os.path.exists(os.path.join(OUT, "gen_%s.glb" % n)) else "not made"))
        elif a[:1] == ["make"] and a[1:]:
            bad = 0
            for n in a[1:]:
                try:
                    make(n)
                except Bad as e:
                    print("STOP: %s: %s" % (n, e)); bad = 1
            sys.exit(bad)
        elif a[:1] == ["sheet"] and a[1:]:
            I = []
            for n in a[1:]:
                L, s = build(load(n), n); im = picture(L, s, -35, 25, 260); cv2.putText(im, n, (6, 250), 0, .5, (0, 0, 160), 1, cv2.LINE_AA); I.append(im)
            while len(I) % 6 and len(I) > 6:
                I.append(np.full_like(I[0], 201))
            p = os.path.join(QA, "props_sheet.png"); os.makedirs(QA, exist_ok=True); cv2.imwrite(p, np.vstack([np.hstack(I[i:i + 6]) for i in range(0, len(I), 6)])); print("LOOK AT THIS IMAGE NOW: " + p)
        else:
            print(__doc__); sys.exit(2)
    except Bad as e:
        print("STOP: %s" % e); sys.exit(1)


if __name__ == "__main__":
    main()
