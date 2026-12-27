"""Small pixel textures for build_kit.py: 64 x 64 for 2 x 2 m, like the village's 32-pixel patterns."""
import hashlib, os
import cv2
import numpy as np

BASE = dict(plaster="#d9cfb8", stone="#8b8a84", stone_light="#b9b5a8", brick="#8a4f3c", planks="#7d5c3c", wood_dark="#523c2a", wood_mid="#80603f",
            shingles="#80603f", slate="#5c6672", thatch="#b39650", cloth="#a02020", stripes="#a02020,#e0d8c0", iron="#3a3b3f", gold="#c9a227", dirt="#6b5138", glass="#8fb0c0", fire="#ffb347", clay="#a8623c",
            leaves="#4f7d3a", needles="#2f5a3c", bark="#5a4330", birch="#cfcabc", water="#3f7488", gravel="#8a7f6a", cobble="#85827a", earth="#a5805f")
GLASS = ["#8fb0c0"]; STAINED = ["#b03030", "#2f5fae", "#d8a830", "#3b8a4a", "#7a3f90"]


def rgb(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def blocks(rng, rows, cols, joint, lo, hi, shift=.5):
    """Brick-like brightness map with darker joints."""
    im = np.ones((64, 64)); rh, cw = 64 // rows, 64 // cols
    for r in range(rows):
        off = int(cw * shift) * (r % 2)
        for c in range(cols):
            xs = (np.arange(cw) + c * cw + off) % 64; im[np.ix_(range(r * rh, r * rh + rh), xs)] = rng.uniform(lo, hi)
            if joint:
                im[r * rh:r * rh + rh, xs[0]] = joint
        if joint:
            im[r * rh, :] = joint
    return im


def tile(mat):
    base, _, col = mat.partition(":"); rng = np.random.default_rng(int(hashlib.md5(base.encode()).hexdigest()[:8], 16)); cols = (col or BASE[base]).split(","); n = rng.uniform(.96, 1.04, (32, 32)).repeat(2, 0).repeat(2, 1)
    if base == "stripes":
        im = np.zeros((64, 64, 3))
        for i in range(8):
            im[:, i * 8:i * 8 + 8] = rgb(cols[i % len(cols)])
        return np.clip(im * n[..., None], 0, 255)
    if base in ("stone", "stone_light"):
        v = blocks(rng, 8, 4, .72, .86, 1.1)
    elif base == "brick":
        v = blocks(rng, 16, 8, .7, .85, 1.12)
    elif base == "slate":
        v = blocks(rng, 8, 8, .74, .86, 1.12)
    elif base == "shingles":
        v = blocks(rng, 8, 8, .66, .82, 1.14)
    elif base == "planks":
        v = np.repeat(rng.uniform(.86, 1.12, 8), 8)[None].repeat(64, 0); v = v * np.repeat(rng.uniform(.93, 1.05, (8, 64)), 8, 0); v[:, ::8] = .62
    elif base in ("wood_dark", "wood_mid"):
        v = np.repeat(rng.uniform(.84, 1.12, (4, 32)), 16, 0).repeat(2, 1)
    elif base == "cobble":
        v = blocks(rng, 8, 8, .68, .82, 1.14)
    elif base in ("leaves", "needles", "gravel", "earth"):
        v = rng.uniform(*((.93, 1.07) if base == "earth" else (.8, 1.16)), (16, 16)).repeat(4, 0).repeat(4, 1)
    elif base == "birch":
        v = np.ones((64, 64)); v[rng.integers(0, 64, 18)] = .55; v[:, ::7] = 1.0
    elif base == "water":
        y, x = np.mgrid[0:64, 0:64]; v = 1 + .07 * np.sign(np.sin(2 * np.pi * (y / 16 + .25 * np.sin(2 * np.pi * x / 32)))) + .05 * (rng.random((16, 16)).repeat(4, 0).repeat(4, 1) > .85)
    elif base == "thatch":
        v = np.repeat(rng.uniform(.74, 1.14, (8, 64)), 8, 0); v[::16] *= .8
    else:
        v = np.ones((64, 64)); n = 1 + (n - 1) * (.6 if base in ("cloth", "iron", "gold", "clay", "fire") else 1.4)
    return np.clip(rgb(cols[0]) * (v * n)[..., None], 0, 255)


def glass(g):
    W, H = [int(max(16, min(256, round(g[k] * 48)))) for k in "wh"]; cols = [rgb(c) for c in (g["colors"] or (STAINED if g["pattern"] in ("stained", "rose", "twin") else GLASS))]; rng = np.random.default_rng(3)
    im = np.zeros((H, W, 3)); lead = np.array([38, 38, 42.]); y, x = np.mgrid[0:H, 0:W]
    if g["pattern"] == "rose":
        n = g["sections"]; a = (np.arctan2(H / 2 - y - .5, x + .5 - W / 2) - np.pi / 2) % (2 * np.pi); r = np.hypot((x + .5 - W / 2) / W, (y + .5 - H / 2) / H) * 2; k = (a / (2 * np.pi) * n).astype(int) % n; ring = np.digitize(r, [.28, .62])
        for i in range(n):
            for j in range(3):
                im[(k == i) & (ring == j)] = cols[(i + j * 2) % len(cols)] if j else cols[2 % len(cols)]
        edge = np.zeros((H, W), bool); idx = k * 3 + ring; edge[:, 1:] |= idx[:, 1:] != idx[:, :-1]; edge[1:] |= idx[1:] != idx[:-1]; im[edge] = lead
    elif g["pattern"] in ("stained", "twin"):
        cw, ch = max(5, W // max(2, round(g["w"] / .22))), 11; idx = (y // ch) * 97 + (x + (y // ch % 2) * cw // 2) // cw
        for i in np.unique(idx):
            im[idx == i] = cols[rng.integers(len(cols))] * rng.uniform(.85, 1.15)
        edge = np.zeros((H, W), bool); edge[:, 1:] |= idx[:, 1:] != idx[:, :-1]; edge[1:] |= idx[1:] != idx[:-1]; im[edge] = lead
    else:
        im[:] = cols[0]; im *= (1 + .10 * (((x + y) // 7) % 3 - 1))[..., None]
        if g["pattern"] == "diamond":
            im[((x + y) % 9 == 0) | ((x - y) % 9 == 0)] = lead
    return np.clip(im, 0, 255)


def make(mats, glasses, folder):
    """Writes the pictures and returns the material settings for Blender."""
    os.makedirs(folder, exist_ok=True); out = {}
    for m in mats:
        g = glasses.get(m); base = m.partition(":")[0]; name = "kit_" + (("glass_" + hashlib.md5(m.encode()).hexdigest()[:8]) if g else m.replace(":", "_").replace("#", "").replace(",", "_"))
        p = os.path.join(folder, name + ".png"); cv2.imwrite(p, (glass(g) if g else tile(m)).astype(np.uint8)[:, :, ::-1])
        out[m] = dict(name=name, image=p.replace("\\", "/"), rough=.25 if g else .12 if base == "water" else .5 if base in ("iron", "gold") else .95, metal=.6 if base == "gold" else 0.0, lit=bool(g and g["lit"]) or base == "fire")
    return out
