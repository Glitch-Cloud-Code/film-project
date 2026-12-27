"""Farm fields with furrows, crops, a fence and a gate, laid on the ground. Guide: LANDSCAPE.md

    python fields.py make field1 --at 50.2 -29 --size 10 6 --crop wheat --gate north [--turn 0]
    python fields.py remove field1
    python fields.py list

Crops: wheat, cabbage, pumpkin, carrot, leek, bare. `make` with a used name replaces that field.
Then run `python meadow.py ground` and `python meadow.py grow`. It never saves the open .blend.
"""
import argparse, json, math, os, re
import numpy as np
import kit_tex
import land_geo as lg
import landscape
import world_move as wm

CROPS = ("wheat", "cabbage", "pumpkin", "carrot", "leek", "bare"); ROW = dict(wheat=.5, cabbage=.75, pumpkin=1.5, carrot=.6, leek=.6, bare=.75); GAP = dict(wheat=.24, cabbage=.55, pumpkin=1.15, carrot=.26, leek=.28)


def plan(land, a):
    W, H = a.size; t = math.radians(a.turn); c, s = math.cos(t), math.sin(t); at = lambda x, y: (a.at[0] + x * c - y * s, a.at[1] + x * s + y * c); z = lambda P: land.ground(np.array(P)[:, 0], np.array(P)[:, 1]); rng = np.random.default_rng(a.seed); row = ROW[a.crop]; n = max(2, int(round((H - .9) / row))); row = (H - .9) / n
    ys = [-H / 2]; hs = [-.25]; ys += [-H / 2 + .02]; hs += [.05]                                      # skirt, flat rim, ridges
    for i in range(n):
        y = -H / 2 + .45 + row * i; ys += [y, y + row * .28, y + row * .72]; hs += [.05, .20, .20]
    ys += [H / 2 - .45, H / 2 - .02, H / 2]; hs += [.05, .05, -.25]; xs = np.r_[-W / 2, -W / 2 + .02, np.linspace(-W / 2 + .4, W / 2 - .4, int(W / .5)), W / 2 - .02, W / 2]; V = []; F = []; U = []
    for i, x in enumerate(xs):
        side = i in (0, len(xs) - 1); rim = i in (1, len(xs) - 2); P = [at(x, y) for y in ys]; Z = np.max([land.ground([p[0] + d for p in P], [p[1] + e for p in P]) for d, e in ((0, 0), (.25, 0), (-.25, 0), (0, .25), (0, -.25))], 0); V += [(*p, float(g + (-.25 if side else min(h, .05) if rim else h))) for p, g, h in zip(P, Z, hs)]
    m = len(ys)
    for i in range(len(xs) - 1):
        for j in range(m - 1):
            q = (i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1); F.append(q); U += [((xs[i] if k in (0, 3) else xs[i + 1]) / 2, ys[j if k in (0, 1) else j + 1] / 2) for k in range(4)]
    plants = []
    if a.crop != "bare":
        for i in range(n):
            y = -H / 2 + .45 + row * (i + .5); k = int((W - 1.2) / GAP[a.crop])
            for j in range(k):
                if rng.random() < .05:
                    continue
                p = at(-W / 2 + .6 + (j + .5) * (W - 1.2) / k + rng.uniform(-.04, .04), y + rng.uniform(-.05, .05)); plants.append((*p, rng.uniform(0, 6.283), rng.uniform(.82, 1.15)))
        Z = z([p[:2] for p in plants]); plants = [[a.crop, round(p[0], 3), round(p[1], 3), round(float(g) + .19, 3), round(p[2], 2), round(p[3], 2)] for p, g in zip(plants, Z)]
    w, h = W / 2 + .45, H / 2 + .45; C = [(-w, -h), (w, -h), (w, h), (-w, h)]; side = dict(south=0, east=1, north=2, west=3)[a.gate]; posts = []; rails = []; gate = []
    for i in range(4):
        A, B = np.array(C[i]), np.array(C[(i + 1) % 4]); d = B - A; L = np.hypot(*d); d /= L; cuts = [(0, L)]
        if i == side:
            cuts = [(0, L / 2 - .8), (L / 2 + .8, L)]; gate = [at(*(A + d * (L / 2 - .8))), at(*(A + d * (L / 2 + .8)))]
        for u, v in cuts:
            k = max(1, int(round((v - u) / 1.9))); Q = [at(*(A + d * (u + (v - u) * e / k))) for e in range(k + 1)]; posts += Q; rails += list(zip(Q, Q[1:]))
    uniq = []
    [uniq.append(p) for p in posts if all(math.dist(p, q) > .05 for q in uniq)]; g3 = lambda p: (float(p[0]), float(p[1]), float(land.ground([p[0]], [p[1]])[0]))
    return dict(verts=V, faces=F, uv=U, plants=plants, posts=[g3(p) for p in uniq], rails=[(g3(p), g3(q)) for p, q in rails], gate=[g3(p) for p in gate], hull=[at(*p) for p in C])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True); p = sub.add_parser("make"); p.add_argument("name"); p.add_argument("--at", nargs=2, type=float, required=True); p.add_argument("--size", nargs=2, type=float, default=[10, 6]); p.add_argument("--turn", type=float, default=0); p.add_argument("--crop", choices=CROPS, default="wheat"); p.add_argument("--gate", choices=("north", "east", "south", "west"), default="south"); p.add_argument("--seed", type=int, default=1); sub.add_parser("remove").add_argument("name"); sub.add_parser("list"); a = ap.parse_args()
    raw = open(wm.REG, encoding="utf-8").read(); reg = json.loads(raw); T = reg["things"]
    if a.cmd == "list":
        print("\n".join("%-10s %s" % (k, t.get("crop", "old field")) for k, t in T.items() if k.startswith("field"))); return
    if not re.fullmatch(r"field[a-z0-9_]*", a.name):
        wm.die("the name must start with `field`, for example field4")
    if a.cmd == "remove" and a.name not in T:
        wm.die("there is no field '%s'" % a.name)
    q = dict(cmd="field", reg=reg, name=a.name, old=T.get(a.name, {}).get("body", []), field=None)
    if a.cmd == "make":
        if not 3 <= min(a.size) <= max(a.size) <= 30:
            wm.die("--size goes from 3 to 30 m")
        I = landscape.blender(dict(cmd="land_info", reg=reg)); land = lg.Land(lg.Terrain(I["terrain"]), I["features"]); f = plan(land, a); H = f["hull"]; G = np.array([[(H[0][k] * (1 - u) + H[1][k] * u) * (1 - v) + (H[3][k] * (1 - u) + H[2][k] * u) * v for k in (0, 1)] for u in np.linspace(0, 1, 40) for v in np.linspace(0, 1, 30)])
        if not land.t.inside(G[:, 0], G[:, 1], .3).all():
            wm.die("the field reaches over the edge of the land")
        hit = sorted({n for n, h, _e in I["blocks"] if n != a.name and T.get(n, {}).get("kind") and lg.in_hull(G, h, .3).any()} | {n for n, d in I["features"].items() if "path" in d and lg.near(G, np.array(d["path"]))[0].min() < d["width"] / 2 + .1} | {n for n, d in I["features"].items() if d["kind"] == "forest" and any(lg.in_hull(np.array([t[:2]]), H, .7 if t[2] not in ("bush", "rock") else .3).any() for t in d["trees"])})
        if hit:
            wm.die("no room there: it touches %s. Choose another place or --size" % ", ".join(hit))
        q.update(field=f, mats=kit_tex.make(["earth:#6f4f33", "wood_mid"], {}, os.path.join(wm.STATE, "tex")))
    r = wm.blender(q, ("world_move_bl.py", "build_kit_bl.py", "meadow_bl.py", "fields_bl.py"))
    if not r["ok"]:
        wm.die("Nothing was changed. " + "\n".join(r["lines"]))
    gone = set(r["gone"]); reg["along_ground"] = [n for n in reg["along_ground"] if n not in gone]
    if a.cmd == "make":
        T[a.name] = dict(kind="fixed", crop=a.crop, body=r["made"])
    else:
        del T[a.name]
    open(wm.REG, "w", encoding="utf-8", newline="\n").write(json.dumps(reg, indent=1, ensure_ascii=False) + ("\n" if raw.endswith("\n") else "")); print("\n".join(r["lines"])); print("Next: python meadow.py ground, then python meadow.py grow. The .blend is NOT saved.")


if __name__ == "__main__":
    main()
