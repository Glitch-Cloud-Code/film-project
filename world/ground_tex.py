"""Ground pictures for meadow.py: six small pixel textures and the maps that say where each one shows."""
import os
import cv2
import numpy as np

N = 128                                                           # pixels of a texture, for 4 x 4 m
TEX = dict(meadow=("#6d8a3c", "#7f9c48", "#587630"), lush=("#4f7a34", "#649242", "#3c6228"), dry=("#979248", "#b3a85c", "#7d7f3c"), forest=("#54592f", "#6c5a34", "#3f4a28"), worn=("#94744f", "#a98a63", "#7c6040"), bank=("#6b5a40", "#7d7a5c", "#544632"))
MAP = 10                                                          # map pixels per metre


def rgb(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def soft(rng, shape, cell):
    """Soft random patches 0 to 1 that repeat at the edges only for whole cells."""
    h, w = shape; g = rng.random((int(np.ceil(h / cell)) + 3, int(np.ceil(w / cell)) + 3)).astype("f"); y, x = np.mgrid[0:h, 0:w].astype("f") / cell; return cv2.remap(cv2.GaussianBlur(g, (0, 0), .6), x + 1, y + 1, cv2.INTER_CUBIC)


def spread(a):
    """Stretches patches so that they fill 0 to 1."""
    lo, hi = np.percentile(a, (4, 96)); return np.clip((a - lo) / (hi - lo), 0, 1)


def tile(kind, rng):
    base, light, dark = [rgb(c) for c in TEX[kind]]; im = np.ones((N, N, 3)) * base; im *= rng.uniform(.95, 1.05, (N // 4, N // 4)).repeat(4, 0).repeat(4, 1)[..., None]

    def put(y, x, c, a=1.0):
        im[y % N, x % N] = im[y % N, x % N] * (1 - a) + c * a
    if kind in ("meadow", "lush", "dry"):                         # short blades in small groups
        for _ in range(dict(meadow=330, lush=430, dry=380)[kind]):
            y, x = rng.integers(0, N, 2); c = light if rng.random() < .55 else dark; h = int(rng.integers(2, 5)); lean = int(rng.integers(-1, 2))
            for k in range(h):
                put(y - k, x + (lean if k > h // 2 else 0), c, .75)
        if kind == "lush":                                        # clover
            for _ in range(46):
                y, x = rng.integers(0, N, 2); [put(y + a, x + b, light * 1.08, .8) for a, b in ((0, 0), (0, 1), (1, 0), (1, 1), (-1, 0), (0, -1))]
    elif kind == "forest":                                        # needles and old leaves
        for _ in range(420):
            y, x = rng.integers(0, N, 2); d = [(0, 1), (1, 0), (1, 1), (1, -1)][rng.integers(4)]; c = light if rng.random() < .5 else dark
            for k in range(3):
                put(y + d[0] * k, x + d[1] * k, c, .7)
        for _ in range(60):
            y, x = rng.integers(0, N, 2); c = rgb(["#8a5f30", "#77682f", "#9a7434"][rng.integers(3)]); [put(y + a, x + b, c, .8) for a in (0, 1) for b in (0, 1, 2)]
    else:                                                         # earth with stones
        im *= rng.uniform(.93, 1.07, (N // 8, N // 8)).repeat(8, 0).repeat(8, 1)[..., None]
        for _ in range(150 if kind == "worn" else 210):
            y, x = rng.integers(0, N, 2); c = light if rng.random() < .5 else dark; w, h = rng.integers(1, 4), rng.integers(1, 3); [put(y + a, x + b, c, .7) for a in range(h) for b in range(w)]
        for _ in range(26 if kind == "worn" else 44):
            y, x = rng.integers(0, N, 2); g = rng.uniform(.85, 1.1); s = rgb("#9a958a") * g; [put(y + a, x + b, s * (1.1 if a == 0 else .86), .95) for a in range(2) for b in range(3)]
    return np.clip(im, 0, 255).astype(np.uint8)


def maps(land, blocks, trees_of, seed):
    """Two colour maps of the whole land. a: lush, dry, forest. b: worn, bank, brightness (0.5 is unchanged)."""
    x0, y0, x1, y1 = land.t.box; w, h = int(round((x1 - x0) * MAP)), int(round((y1 - y0) * MAP)); rng = np.random.default_rng(seed); px = lambda P: np.round((np.array(P, float).reshape(-1, 2) - (x0, y0)) * MAP * 16).astype(np.int32).reshape(-1, 1, 2); blank = lambda: np.zeros((h, w), np.uint8)
    away = lambda m: cv2.distanceTransform((m == 0).astype(np.uint8), cv2.DIST_L2, 5) / MAP if m.any() else np.full((h, w), 99.0, "f")
    road, path, wet, wall, busy, soil = [blank() for _ in range(6)]
    for f in land.f.values():
        if "path" not in f:
            continue
        if "bank" in f:
            cv2.polylines(wet, [px(f["path"])], False, 255, max(1, int((f["width"] + f["bank"]) * MAP)), cv2.LINE_8, 4)
            if f.get("pond"):
                c = px(f["path"][-1])[0, 0]; cv2.circle(wet, (int(c[0]), int(c[1])), int((f["pond"] + f["bank"] * .5) * MAP * 16), 255, -1, cv2.LINE_8, 4)
        else:
            cv2.polylines(road if f["kind"] == "road" else path, [px(f["path"])], False, 255, max(1, int(f["width"] * MAP)), cv2.LINE_8, 4)
    for n, H, _e in blocks:
        m = soil if n.startswith("field") else busy if n.startswith(("stall", "market", "smithy")) else wall; cv2.fillPoly(m, [px(H)], 255, cv2.LINE_8, 4)
    crumb = rng.random((h // 3 + 1, w // 3 + 1)).repeat(3, 0).repeat(3, 1)[:h, :w]; rough = .55 * soft(rng, (h, w), 9) + .45 * crumb; big = spread(soft(rng, (h, w), 95) * .6 + soft(rng, (h, w), 38) * .4); big2 = spread(soft(rng, (h, w), 120) * .55 + soft(rng, (h, w), 45) * .45)
    edge = lambda d, reach, up=1.0: np.clip((1 - d / reach) * 1.5 + (rough - .5) * 1.7, 0, 1) * (d < reach * 1.7) * up
    dr, dp, dw, db, dm, ds = [away(m) for m in (road, path, wet, wall, busy, soil)]; worn = np.maximum.reduce([edge(dr, 1.1), edge(dp, .6, .9), edge(db, .45, .75), edge(dm, 1.8, .9), edge(ds, .7, .8)]); bank = edge(dw, 1.3)
    wood = blank().astype("f"); T = trees_of
    for x, y in T:
        i, j = int((x - x0) * MAP), int((y - y0) * MAP)
        if 0 <= i < w and 0 <= j < h:
            wood[j, i] = 1
    k = 2.6 * MAP; wood = cv2.GaussianBlur(wood, (0, 0), k) * 2 * np.pi * k * k; forest = np.clip((np.clip(wood * .75, 0, 1.15) - .32) * 1.7 + (rough - .5) * .9, 0, 1) * (wood > .12)
    blocky = (rough - .5) * .9; lush = np.clip((big - .56) * 3.2 + blocky + np.clip(1.5 - dw / 3.2, 0, 1.1), 0, 1); dry = np.clip((big2 - .62) * 3.0 + blocky, 0, 1) * np.clip(dw / 5, 0, 1) * .85
    light = np.clip(.5 + (soft(rng, (h, w), 210) - .5) * .55 + (soft(rng, (h, w), 60) - .5) * .30, 0, 1)
    to = lambda *c: (np.dstack(c) * 255).clip(0, 255).astype(np.uint8)[::-1]
    return to(lush, dry, forest), to(worn, bank, light)


def make(land, blocks, trees, seed, folder):
    os.makedirs(folder, exist_ok=True); rng = np.random.default_rng(seed + 7); out = {}
    for k in TEX:
        out[k] = os.path.join(folder, "ground_%s.png" % k); cv2.imwrite(out[k], tile(k, rng)[:, :, ::-1])
    for k, im in zip(("map_a", "map_b"), maps(land, blocks, trees, seed)):
        out[k] = os.path.join(folder, "ground_%s.png" % k); cv2.imwrite(out[k], im[:, :, ::-1])
    return {k: v.replace("\\", "/") for k, v in out.items()}
