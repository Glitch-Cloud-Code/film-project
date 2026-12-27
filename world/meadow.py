"""Ground textures, grass, flowers, pebbles and mushrooms for the open village. Guide: LANDSCAPE.md

    python meadow.py grow [--grass 1.0] [--flowers 1.0] [--seed 1]     make it, or make it again
    python meadow.py remove
    python meadow.py ground [--seed 1]        blended ground: meadow, lush, dry, forest floor, worn earth at roads, damp earth at water
    python meadow.py ground --plain           the old plain green again

Run `ground` and `grow` again after a new road, river, forest or building: the plants make room.
It never saves the open .blend.
"""
import argparse, json, math, os
import numpy as np
import ground_tex
import land_geo as lg
import landscape
import world_move as wm

FILES = ("world_move_bl.py", "meadow_bl.py")


def noise(P, size, rng):
    """Soft random patches, 0 to 1."""
    G = rng.random((80, 80)); q = (P + 200) / size; i = np.floor(q).astype(int) % 79; f = q - np.floor(q); f = f * f * (3 - 2 * f); a, b = G[i[:, 0], i[:, 1]], G[i[:, 0] + 1, i[:, 1]]; c, d = G[i[:, 0], i[:, 1] + 1], G[i[:, 0] + 1, i[:, 1] + 1]
    return (a * (1 - f[:, 0]) + b * f[:, 0]) * (1 - f[:, 1]) + (c * (1 - f[:, 0]) + d * f[:, 0]) * f[:, 1]


def dist_hull(P, H):
    """Distance to a shape, 0 inside."""
    H = np.array(H, float); r = np.full(len(P), 1e9)
    for a, b in zip(H, np.roll(H, -1, 0)):
        e = b - a; t = np.clip(((P - a) @ e) / max(e @ e, 1e-9), 0, 1); r = np.minimum(r, np.hypot(*(P - a - t[:, None] * e).T))
    return np.where(lg.in_hull(P, H), 0, r)


def dist_way(P, Q, half):
    r = np.empty(len(P))
    for i in range(0, len(P), 4000):
        D, k = lg.near(P[i:i + 4000], Q); r[i:i + 4000] = D - (half[k] if np.ndim(half) else half)
    return r


def places(I, grass, flowers, seed):
    land = lg.Land(lg.Terrain(I["terrain"]), I["features"]); b = land.t.box; rng = np.random.default_rng(seed); n = 60000; P = rng.uniform((b[0] + .3, b[1] + .3), (b[2] - .3, b[3] - .3), (n, 2)); wall = np.full(n, 99.0); way = wall.copy(); wet = wall.copy(); tree = wall.copy()
    for _, h, _e in I["blocks"]:
        c = np.mean(h, 0); m = np.hypot(*(P - c).T) < np.ptp(np.array(h), 0).max() + 3
        wall[m] = np.minimum(wall[m], dist_hull(P[m], h))
    for f in I["features"].values():
        if "path" in f:
            Q = np.array(f["path"]); d = dist_way(P, Q, lg.half_width(f, Q) if "bank" in f else f["width"] / 2)
            if "bank" in f:
                wet = np.minimum(wet, d)
                if f.get("pond"):
                    wet = np.minimum(wet, np.hypot(*(P - Q[-1]).T) - f["pond"] - f["bank"])
            else:
                way = np.minimum(way, d)
        elif f["kind"] == "forest":
            T = np.array([t[:2] for t in f["trees"]]); [tree.__setitem__(slice(i, i + 4000), np.minimum(tree[i:i + 4000], np.hypot(P[i:i + 4000, None, 0] - T[None, :, 0], P[i:i + 4000, None, 1] - T[None, :, 1]).min(1))) for i in range(0, n, 4000)]
    free = (wall > .1) & (way > .12) & (wet > .05) & (tree > .3); near = np.exp(-wall / .5) * .9 + np.exp(-np.maximum(way, 0) / .45) * .55 + np.exp(-np.maximum(wet, 0) / .7) * .6 + np.exp(-tree / 1.1) * .4; p1 = noise(P, 7, rng); p2 = noise(P, 11, rng); kind_patch = noise(P, 16, rng); u = rng.random(n); out = []
    g = free & (u < np.clip(.05 + .28 * np.clip((p1 - .42) * 3, 0, 1) + near, 0, .85) * .42 * grass)
    for q, k in zip(P[g], rng.random(int(g.sum()))):
        big = k < .14
        for j in range(int(rng.integers(2, 6))):                  # grass stands in groups
            a, d = rng.uniform(0, 6.283), rng.uniform(0, .5) if j else 0; out.append((q + d * np.array((math.cos(a), math.sin(a))), "tall" if big and j < 2 else "tuft"))
    v = rng.random(n); fl = free & ~g & (v < np.clip(.55 * np.clip((p2 - .62) * 4, 0, 1) + .10 * np.exp(-wall / .8) + .02 * np.exp(-np.maximum(way, 0) / .8), 0, .5) * .22 * flowers) & (tree > .8)
    names = ("daisy", "buttercup", "poppy", "cornflower", "lavender")
    for q, k, r in zip(P[fl], kind_patch[fl], rng.random(int(fl.sum()))):
        i = int(np.clip((k - .2) / .6 * 5, 0, 4.99)); name = names[i if r < .75 else int(r * 997) % 5]
        for j in range(int(rng.integers(3, 8))):
            a, d = rng.uniform(0, 6.283), rng.uniform(.15, .95) if j else 0; out.append((q + d * np.array((math.cos(a), math.sin(a))), name if rng.random() < .85 else "tuft"))
    w = rng.random(n); pe = free & ~g & ~fl & (w < .008 + .09 * np.exp(-np.maximum(way, 0) / .4) + .10 * np.exp(-np.maximum(wet, 0) / .5)); out += [(q, "pebble") for q in P[pe]]
    mu = free & ~g & ~fl & ~pe & (tree < 1.6) & (w > .985); out += [(q, "mushroom") for q in P[mu]]
    X = np.array([q for q, _ in out]); ok = land.t.inside(X[:, 0], X[:, 1], .2)     # the groups must not reach over an edge
    for _, h, _e in I["blocks"]:
        ok &= ~lg.in_hull(X, h, .08)
    for f in I["features"].values():
        if "path" in f:
            Q = np.array(f["path"]); ok &= dist_way(X, Q, lg.half_width(f, Q) if "bank" in f else f["width"] / 2) > .1
            if f.get("pond"):
                ok &= np.hypot(*(X - Q[-1]).T) > f["pond"] + f["bank"]
    out = [o for o, k in zip(out, ok) if k]; X = X[ok]; Z = land.ground(X[:, 0], X[:, 1]); R = rng.uniform(0, 2 * math.pi, len(out)); E = rng.uniform(.75, 1.3, len(out))
    return [[k, round(float(q[0]), 3), round(float(q[1]), 3), round(float(z), 3), round(float(r), 2), round(float(e), 2)] for (q, k), z, r, e in zip(out, Z, R, E)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True); g = sub.add_parser("grow"); g.add_argument("--grass", type=float, default=1.0); g.add_argument("--flowers", type=float, default=1.0); g.add_argument("--seed", type=int, default=1); sub.add_parser("remove"); g = sub.add_parser("ground"); g.add_argument("--seed", type=int, default=1); g.add_argument("--plain", action="store_true"); a = ap.parse_args()
    reg = json.load(open(wm.REG, encoding="utf-8")); L = []
    if a.cmd == "grow":
        if not 0 <= a.grass <= 3 or not 0 <= a.flowers <= 3:
            wm.die("--grass and --flowers go from 0 to 3. 1 is normal")
        L = places(landscape.blender(dict(cmd="land_info", reg=reg)), a.grass, a.flowers, a.seed)
    if a.cmd == "ground":
        q = dict(cmd="ground", reg=reg, plain=a.plain)
        if not a.plain:
            I = landscape.blender(dict(cmd="land_info", reg=reg)); land = lg.Land(lg.Terrain(I["terrain"]), I["features"]); q.update(box=list(land.t.box), files=ground_tex.make(land, I["blocks"], [t[:2] for f in I["features"].values() if f["kind"] == "forest" for t in f["trees"] if t[2] not in ("bush", "rock")], a.seed, os.path.join(wm.STATE, "tex")))
    else:
        q = dict(cmd="meadow", reg=reg, plants=L, seed=getattr(a, "seed", 1))
    r = wm.blender(q, FILES)
    if not r["ok"]:
        wm.die("Nothing was changed. " + "\n".join(r["lines"]))
    print("\n".join(r["lines"])); print("The .blend is NOT saved. Save only after the user agrees.")


if __name__ == "__main__":
    main()
