"""Expanded village layout: spine road, lane ring, new cottages with
doors onto the road, church + market square, crop fields, chicken
coops, complete fences, and woods around the outside.

Only the existing tavern / smithy / cottage modules are reused for the
old core; everything new is built here as simple masses.

Run headless:
    blender.exe --background --python build_village_layout.py
"""

import os
import random
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_tavern as bt
import build_smithy as bs
import build_cottage as bc
import osrs_style as S

OUT_DIR = os.path.join(HERE, "village")
RENDER_DIR = os.path.join(OUT_DIR, "renders")
BLEND_PATH = os.path.join(OUT_DIR, "village_layout.blend")

WALL = None


def wall():
    global WALL
    if WALL is None:
        WALL = S.material("wall")
    return WALL


def roof():
    return S.material("roof")


def _box(name, loc, size, colour):
    return S.box(name, loc, size, colour)


def _fence(name, x0, y0, x1, y1, gate=None, gate_w=2.0):
    """Closed rectangular fence with one gate gap on side gate."""
    edges = {
        "s": ((x0, y0), (x1, y0), "x"),
        "n": ((x0, y1), (x1, y1), "x"),
        "w": ((x0, y0), (x0, y1), "y"),
        "e": ((x1, y0), (x1, y1), "y"),
    }
    gi = 0
    for side, ((ax, ay), (bx, by), axis) in edges.items():
        length = abs(bx - ax) + abs(by - ay)
        n = max(2, int(length / 1.8) + 1)
        skip_lo = skip_hi = None
        if side == gate:
            mid = (ax + bx) / 2 if axis == "x" else (ay + by) / 2
            skip_lo, skip_hi = mid - gate_w / 2, mid + gate_w / 2
        for i in range(n):
            t = i / (n - 1)
            p = ax + (bx - ax) * t, ay + (by - ay) * t
            coord = p[0] if axis == "x" else p[1]
            if skip_lo is not None and skip_lo <= coord <= skip_hi:
                continue
            _box(f"{name}_post{gi}", (p[0], p[1], 0.55), (0.12, 0.12, 1.1),
                 "wood_dark")
            gi += 1
        # Rails: two horizontal runs either side of the gap.
        for j, (lo, hi) in enumerate(((None, skip_lo), (skip_hi, None))
                                     if skip_lo is not None
                                     else ((None, None),)):
            a = lo if axis == "x" else None
            b = hi if axis == "x" else None
            if axis == "x":
                s0 = lo if lo is not None else ax
                s1 = hi if hi is not None else bx
                if s1 - s0 < 0.2:
                    continue
                _box(f"{name}_rail{j}", ((s0 + s1) / 2, ay, 0.85),
                     (s1 - s0, 0.08, 0.1), "wood_mid")
                _box(f"{name}_rail{j}b", ((s0 + s1) / 2, ay, 0.45),
                     (s1 - s0, 0.08, 0.1), "wood_mid")
            else:
                s0 = lo if lo is not None else ay
                s1 = hi if hi is not None else by
                if s1 - s0 < 0.2:
                    continue
                _box(f"{name}_rail{j}", (ax, (s0 + s1) / 2, 0.85),
                     (0.08, s1 - s0, 0.1), "wood_mid")
                _box(f"{name}_rail{j}b", (ax, (s0 + s1) / 2, 0.45),
                     (0.08, s1 - s0, 0.1), "wood_mid")


def _house(name, cx, cy, door_north=True, w=4.0, d=3.0):
    """Small cottage: plinth, walls, door on the road side, gable roof."""
    hw, hd = w / 2, d / 2
    h = 2.4
    _box(f"{name}_floor", (cx, cy, 0.05), (w + 0.2, d + 0.2, 0.2), "stone")
    # Side walls.
    _box(f"{name}_w_e", (cx + hw - 0.1, cy, h / 2 + 0.1), (0.2, d, h), "plaster")
    _box(f"{name}_w_w", (cx - hw + 0.1, cy, h / 2 + 0.1), (0.2, d, h), "plaster")
    for side, sign in (("s", -1), ("n", 1)):
        wy = cy + sign * (hd - 0.1)
        if (side == "n") == door_north:
            seg = (w - 1.2) / 2
            for sx in (-1, 1):
                _box(f"{name}_w_{side}{sx}",
                     (cx + sx * (0.6 + seg / 2), wy, h / 2 + 0.1),
                     (seg, 0.2, h), "plaster")
            _box(f"{name}_door", (cx, wy, 1.1), (1.0, 0.12, 2.0), "wood_dark")
        else:
            _box(f"{name}_w_{side}", (cx, wy, h / 2 + 0.1), (w, 0.2, h),
                 "plaster")
    # Gable roof as two slanted slabs.
    e = 0.3
    for sign in (-1, 1):
        _box(f"{name}_roof{sign}", (cx, cy + sign * (hd / 2 + e / 2),
                                    h + 0.5), (w + 2 * e, hd + e, 0.12), "roof",
             rotation=(sign * 0.62, 0, 0))
    _box(f"{name}_ridge", (cx, cy, h + 0.95), (w + 2 * e, 0.2, 0.2), "wood_dark")


def _field(name, cx, cy, w, d):
    _box(f"{name}_soil", (cx, cy, 0.06), (w, d, 0.12), "soil")
    rows = max(2, int(d / 1.2))
    for i in range(rows):
        y = cy - d / 2 + (i + 0.5) * d / rows
        _box(f"{name}_furrow{i}", (cx, y, 0.14), (w - 0.4, 0.18, 0.06),
             "wood_dark")


def _tree(name, x, y, s=1.0):
    _box(f"{name}_trunk", (x, y, 0.9 * s), (0.35 * s, 0.35 * s, 1.8 * s),
         "wood_dark")
    S.sphere(f"{name}_can", (x, y, 2.3 * s), 1.3 * s, "green", segments=8,
             rings=5)


def _well(name, x, y):
    S.cylinder(f"{name}_ring", (x, y, 0.45), 0.9, 0.9, "stone", vertices=12)
    _box(f"{name}_post_l", (x - 0.9, y, 1.3), (0.14, 0.14, 1.8), "wood_dark")
    _box(f"{name}_post_r", (x + 0.9, y, 1.3), (0.14, 0.14, 1.8), "wood_dark")
    _box(f"{name}_beam", (x, y, 2.2), (2.0, 0.16, 0.16), "wood_dark")


def _stall(name, x, y):
    _box(f"{name}_counter", (x, y, 0.55), (2.0, 0.9, 0.12), "wood_light")
    for sx in (-1, 1):
        for sy in (-1, 1):
            _box(f"{name}_leg{sx}{sy}", (x + sx * 0.85, y + sy * 0.35, 0.3),
                 (0.1, 0.1, 0.6), "wood_dark")
    for sx in (-1, 1):
        _box(f"{name}_pole{sx}", (x + sx * 0.95, y, 1.4), (0.1, 0.1, 1.6),
             "wood_dark")
    _box(f"{name}_cloth", (x, y, 2.2), (2.2, 1.3, 0.08), "cloth_red",
         rotation=(0.15, 0, 0))


def build_scene():
    # Old core: tavern, smithy, two cottages (existing modules).
    bt.build_all()

    # Spine road east-west through the village.
    S.box("road_spine", (-4.0, -8.0, -0.09), (56.0, 3.0, 0.02), "soil")
    # North lane serving the cottage row.
    S.box("road_north", (-4.0, 2.0, -0.09), (40.0, 2.5, 0.02), "soil")
    # Lane from spine to the farm fields.
    S.box("road_farm", (18.0, -14.0, -0.09), (2.5, 12.0, 0.02), "soil")
    # Door stubs: every house door meets a road.
    for x in (-26, -18, -10, -2, 6, 14):
        S.box(f"stub_s{x}", (x, -6.0, -0.09), (1.4, 2.0, 0.02), "soil")
    for x in (-24, -16, -8, 0, 8, 16, 24):
        S.box(f"stub_n{x}", (x, 0.0, -0.09), (1.4, 2.0, 0.02), "soil")

    # South cottage row, doors face north onto the spine.
    for i, x in enumerate((-26, -18, -10, -2, 6, 14)):
        bc_house = f"house_s{i}"
        _house(bc_house, x, -4.0, door_north=True)
    # North cottage row, doors face south onto the north lane.
    for i, x in enumerate((-24, -16, -8, 0, 8, 16, 24)):
        _house(f"house_n{i}", x, 4.5, door_north=False)

    # Church on a rise north-east, market square in front.
    _church(20.0, 10.0)
    S.box("market_square", (20.0, 4.0, -0.08), (10.0, 7.0, 0.02), "stone")
    for i, x in enumerate((16.0, 20.0, 24.0)):
        _stall(f"stall{i}", x, 4.0)
    _well("well", 20.0, 1.0)

    # Crop fields south-east, fenced.
    _field("field_a", 26.0, -14.0, 8.0, 6.0)
    _field("field_b", 26.0, -21.0, 8.0, 6.0)
    _fence("field_a_fence", 21.0, -17.5, 31.0, -10.5, gate="w")
    _fence("field_b_fence", 21.0, -24.5, 31.0, -17.5, gate="w")

    # Chicken coops near the west cottages.
    _coop("coop_w", -30.0, -4.0)
    _coop("coop_e", 18.0, -4.0)

    # Complete fence around the whole settlement.
    _fence("palisade", -34.0, -26.0, 34.0, 12.0, gate="w")

    # Woods around the outside.
    _woods()


def _init_reserved():
    pass


def _woods():
    rng = random.Random(11)
    placed = 0
    for x0, y0, x1, y1 in ((-46, -30, -36, 14), (36, -30, 46, 14),
                           (-34, 14, 34, 26), (-34, -34, 34, -28)):
        tries = 0
        while placed < 70 and tries < 600:
            tries += 1
            x = rng.uniform(x0, x1)
            y = rng.uniform(y0, y1)
            _tree(f"tree{placed}", x, y, rng.uniform(0.8, 1.5))
            placed += 1


def _house(name, cx, cy, door_north=True):
    _house_i = 0
    _house_simple(name, cx, cy, door_north)


def _house_simple(name, cx, cy, door_north):
    _house_box(name, cx, cy, door_north)


def _house_box(name, cx, cy, door_north):
    hw, hd = 2.0, 1.5
    h = 2.4
    _box(f"{name}_floor", (cx, cy, 0.05), (4.2, 3.2, 0.2), "stone")
    _box(f"{name}_w_e", (cx + hw - 0.1, cy, h / 2 + 0.1), (0.2, 3.0, h),
         "plaster")
    _box(f"{name}_w_w", (cx - hw + 0.1, cy, h / 2 + 0.1), (0.2, 3.0, h),
         "plaster")
    for side, sign in (("s", -1), ("n", 1)):
        wy = cy + sign * (hd - 0.1)
        if (side == "n") == door_north:
            seg = (4.0 - 1.2) / 2
            for sx in (-1, 1):
                _box(f"{name}_w_{side}{sx}", (cx + sx * (0.6 + seg / 2), wy,
                                              h / 2 + 0.1), (seg, 0.2, h),
                     "plaster")
            _box(f"{name}_door", (cx, wy, 1.1), (1.0, 0.12, 2.0), "wood_dark")
        else:
            _box(f"{name}_w_{side}", (cx, wy, h / 2 + 0.1), (4.0, 0.2, h),
                 "plaster")
    for sign in (-1, 1):
        _box(f"{name}_roof{sign}", (cx, cy + sign * 0.9, h + 0.5),
             (4.6, 1.9, 0.12), "roof", rotation=(sign * 0.62, 0, 0))
    _box(f"{name}_ridge", (cx, cy, h + 0.95), (4.6, 0.2, 0.2), "wood_dark")


def main():
    pass
