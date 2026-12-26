"""Believable medieval village layout.

A winding lane over gently rolling ground through irregular clusters of
houses and yards, the tavern and smithy placed by resource (green,
stream), fields beyond the last house, a ford on the lane, woods closing
in at the edges, and a green with the church and market at the centre.

Run: blender.exe --background --python build_village.py
"""

import math
import os
import random
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import osrs_style as S
import build_tavern as bt
import build_smithy as bs
import build_cottage as bc

OUT = os.path.join(HERE, "village")
BLEND = os.path.join(OUT, "village_layout.blend")
RENDERS = os.path.join(OUT, "renders")

rng = random.Random(11)

# Lane control points; houses and the ford key off this polyline.
LANE_PTS = [(-58, -8), (-40, -14), (-22, -6), (-4, -13),
            (14, -5), (32, -12), (50, -6), (62, -10)]


def lane_point(t):
    """Point on the winding lane, t in [0, 1]."""
    seg = min(int(t * (len(LANE_PTS) - 1)), len(LANE_PTS) - 2)
    u = t * (len(LANE_PTS) - 1) - seg
    x0, y0 = LANE_PTS[seg]
    x1, y1 = LANE_PTS[seg + 1]
    return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u


def lane_angle(t):
    dx, dy = lane_point(min(t + 0.01, 1.0))
    x0, y0 = lane_point(max(t - 0.01, 0.0))
    return math.atan2(dy - y0, dx - x0)


# Stream crosses the lane near t=0.3; the ground dips along it.
SX = lane_point(0.3)[0]


def stream_x(y):
    return SX + 3.0 * math.sin((y + 40) / 6 * 0.7)


def terrain_h(x, y):
    """Rolling ground with a shallow valley along the stream."""
    roll = (4.5 * math.sin(x / 34) * math.cos(y / 24)
            + 1.4 * math.sin(x / 13 + 2) * math.sin(y / 16 + 1))
    d = (x - stream_x(y)) / 8.0
    return roll - 3.0 * math.exp(-d * d)


def build_terrain():
    step = 2.0
    nx, ny = 76, 51
    verts, faces = [], []
    for j in range(ny):
        y = -50 + j * step
        for i in range(nx):
            x = -75 + i * step
            verts.append((x, y, terrain_h(x, y)))
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    mesh = bpy.data.meshes.new("terrain")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new("terrain", mesh)
    bpy.context.collection.objects.link(obj)
    S._finish(obj, "green")
    return obj


def box(name, loc, size, colour, rot=0.0):
    if isinstance(rot, tuple):
        return S.box(name, loc, size, colour, rotation=rot)
    return S.box(name, loc, size, colour, rotation=(0.0, 0.0, rot))


def house(name, x, y, w, d, h=2.6, ang=0.0):
    z = terrain_h(x, y) - 0.7
    box(f"{name}_walls", (x, y, z + h / 2), (w, d, h), "plaster", ang)
    box(f"{name}_roof", (x, y, z + h + 0.8), (w + 0.7, d + 0.7, 1.6),
        "roof", ang)
    dx = x - math.sin(ang) * (d / 2)
    dy = y - math.cos(ang) * (d / 2)
    box(f"{name}_door", (dx, dy, z + 1.0), (1.2, 0.2, 2.0), "wood_dark",
        ang)
    box(f"{name}_chimney", (x + w / 4, y + d / 4, z + h + 1.8), (0.6, 0.6,
        1.6), "stone", ang)
    for sx in (-w / 4, w / 4):
        wx = x + sx * math.cos(ang) + (d / 2 + 0.06) * math.sin(ang)
        wy = y + sx * math.sin(ang) - (d / 2 + 0.06) * math.cos(ang)
        box(f"{name}_win{sx:+.0f}", (wx, wy, z + 1.7), (0.9, 0.12, 0.9),
            "glass", ang)


def yard(name, x, y, w, d, ang):
    """Rough fence rectangle with a gate gap on the lane side."""
    g = 2.4
    ca, sa = math.cos(ang), math.sin(ang)
    corners = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2),
               (-w / 2, d / 2)]
    world = [(x + cx * ca - cy * sa, y + cx * sa + cy * ca)
             for cx, cy in corners]
    for i in range(4):
        ax, ay = world[i]
        bx, by = world[(i + 1) % 4]
        length = math.hypot(bx - ax, by - ay)
        n = max(1, int(length / 1.8))
        for j in range(n + 1):
            t = j / n
            px, py = ax + (bx - ax) * t, ay + (by - ay) * t
            if i == 0 and abs(t - 0.5) * length < g / 2:
                continue
            box(f"{name}_p{i}_{j}", (px, py, terrain_h(px, py) + 0.35),
                (0.12, 0.12, 1.1), "wood_dark")


def tree(name, x, y, s=1.0):
    z = terrain_h(x, y)
    box(f"{name}_trunk", (x, y, z + 0.7 * s), (0.3 * s, 0.3 * s, 1.8 * s),
        "wood_dark")
    S.sphere(f"{name}_canopy", (x, y, z + 2.2 * s), 1.3 * s, "green",
             segments=8, rings=5)


def lane_clear(x, y, min_dist=5.8):
    """True if the point is clear of the lane ribbon."""
    for i in range(len(LANE_PTS) - 1):
        x0, y0 = LANE_PTS[i]
        x1, y1 = LANE_PTS[i + 1]
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy
        u = ((x - x0) * dx + (y - y0) * dy) / length2
        u = max(0.0, min(1.0, u))
        px, py = x0 + u * dx, y0 + u * dy
        if math.hypot(x - px, y - py) < min_dist:
            return False
    return True


def main():
    build_terrain()

    # Lane ribbon follows the ground.
    n = 40
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        x0, y0 = lane_point(t0)
        x1, y1 = lane_point(t1)
        length = math.hypot(x1 - x0, y1 - y0)
        ang = math.atan2(y1 - y0, x1 - x0)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        pitch = math.atan2(terrain_h(x1, y1) - terrain_h(x0, y0), length)
        box(f"lane_{i}", (mx, my, terrain_h(mx, my) - 0.06),
            (length * 1.05, 3.2, 0.25), "soil", (0.0, -pitch, ang))

    # Houses in irregular clusters along the lane.
    clusters = [(0.12, 4), (0.38, 5), (0.62, 4), (0.85, 3)]
    idx = 0
    for ct, count in clusters:
        for k in range(count):
            t = ct + (k - count / 2) * 0.05 + rng.uniform(-0.01, 0.01)
            x, y = lane_point(t)
            ang = lane_angle(t)
            side = 1 if k % 2 == 0 else -1
            off = side * rng.uniform(6.0, 10.0)
            hx = x - math.sin(ang) * off
            hy = y + math.cos(ang) * off
            # Push houses clear of the lane ribbon.
            for _ in range(12):
                if lane_clear(hx, hy):
                    break
                off += side * 1.0
                hx = x - math.sin(ang) * off
                hy = y + math.cos(ang) * off
            hw = rng.uniform(5.0, 7.0)
            hd = rng.uniform(4.0, 5.5)
            house(f"house{idx}", hx, hy, hw, hd,
                  ang=ang + rng.uniform(-0.3, 0.3))
            yard(f"yard{idx}", hx, hy, hw + 4, hd + 5,
                 ang + rng.uniform(-0.2, 0.2))
            mx, my = (hx + x) / 2, (hy + y) / 2
            sang = math.atan2(y - hy, x - hx)
            span = math.hypot(x - hx, y - hy)
            pitch = math.atan2(terrain_h(x, y) - terrain_h(hx, hy), span)
            box(f"spur{idx}", (mx, my, terrain_h(mx, my) - 0.06),
                (span, 1.4, 0.25), "soil", (0.0, -pitch, sang))
            idx += 1

    # Outbuildings near clusters.
    for i, (t, side, kind) in enumerate([
            (0.10, 1, "coop"), (0.16, -1, "pen"), (0.36, 1, "coop"),
            (0.42, -1, "granary"), (0.60, 1, "pen"), (0.66, -1, "coop"),
            (0.84, 1, "granary")]):
        x, y = lane_point(t)
        ang = lane_angle(t)
        ox = x - math.sin(ang) * side * 14
        oy = y + math.cos(ang) * side * 14
        z = terrain_h(ox, oy)
        if kind == "coop":
            box(f"coop{i}", (ox, oy, z + 0.7), (2.2, 1.8, 1.4), "wood_mid",
                ang)
            box(f"coop_roof{i}", (ox, oy, z + 1.5), (2.6, 2.2, 0.2), "roof",
                ang)
        elif kind == "pen":
            box(f"pen{i}", (ox, oy, z + 0.6), (3.0, 2.4, 1.2), "wood_mid",
                ang)
        else:
            box(f"granary{i}", (ox, oy, z + 1.0), (2.6, 2.0, 2.0),
                "wood_mid", ang)
            box(f"granary_roof{i}", (ox, oy, z + 2.2), (3.0, 2.4, 0.2),
                "roof", ang)

    # Tavern and smithy from the asset builders, lifted onto the ground.
    gx, gy = lane_point(0.5)
    before = {o.name for o in bpy.data.objects}
    bt.build_all()
    moved = [o for o in bpy.data.objects if o.name not in before]
    dz = terrain_h(gx + 6, gy + 10) - min(o.location.z for o in moved) - 0.3
    for o in moved:
        o.location.x += gx + 6
        o.location.y += gy + 10
        o.location.z += dz
    before = {o.name for o in bpy.data.objects}
    bs.build_pad()
    bs.build_frame()
    bs.build_roof()
    bs.build_forge()
    bs.build_anvil_area()
    moved = [o for o in bpy.data.objects if o.name not in before]
    dz = terrain_h(52, -18) - min(o.location.z for o in moved) - 0.3
    for o in moved:
        o.location.x += 52
        o.location.y += -18
        o.location.z += dz

    # Church on the green with the marketplace in front of it.
    gx, gy = lane_point(0.5)
    cx, cy = gx + 2, gy + 16
    z = terrain_h(cx, cy)
    box("church_nave", (cx, cy, z + 3), (8, 14, 6), "plaster")
    box("church_roof", (cx, cy, z + 6.8), (8.6, 14.6, 1.2), "roof")
    box("church_tower", (cx - 3, cy + 5, z + 6), (3.4, 3.4, 12), "stone")
    box("church_tower_roof", (cx - 3, cy + 5, z + 12.6), (3.8, 3.8, 1.4),
        "roof")
    box("market_square", (cx, cy - 10, terrain_h(cx, cy - 10) - 0.05),
        (16, 10, 0.2), "stone")
    for i, (sx, sy) in enumerate(((cx - 5, cy - 9), (cx, cy - 9),
                                 (cx + 5, cy - 9), (cx - 5, cy - 12),
                                 (cx + 5, cy - 12))):
        zs = terrain_h(sx, sy)
        box(f"stall{i}", (sx, sy, zs + 1.0), (2.6, 1.5, 0.2), "wood_light")
        box(f"stall_cloth{i}", (sx, sy, zs + 3.0), (3.0, 1.9, 0.12),
            "rug_red", (0.12, 0, 0))
    wx, wy = cx + 8, cy - 6
    S.cylinder("well_ring", (wx, wy, terrain_h(wx, wy) + 0.5), 1.1, 1.0,
               "stone", vertices=12)
    box("well_post_l", (wx - 1.2, wy, terrain_h(wx, wy) + 1.6), (0.2, 0.2,
        2.4), "wood_dark")
    box("well_post_r", (wx + 1.2, wy, terrain_h(wx, wy) + 1.6), (0.2, 0.2,
        2.4), "wood_dark")
    box("well_beam", (wx, wy, terrain_h(wx, wy) + 2.9), (2.6, 0.25, 0.25),
        "wood_dark")

    # Fields beyond the last house, as separate fenced strips.
    for i in range(4):
        t = 0.86 + i * 0.03
        x, y = lane_point(t)
        ang = lane_angle(t)
        fx = x + math.cos(ang) * (i * 3)
        fy = y + math.sin(ang) * (i * 3) - 14 - (i % 2) * 8
        z = terrain_h(fx, fy)
        box(f"field{i}", (fx, fy, z), (10, 6, 0.2), "soil", ang)
        for r in range(4):
            ry = fy - 2.2 + r * 1.5
            box(f"field{i}_fur{r}", (fx, ry, z + 0.12), (9.4, 0.2, 0.08),
                "wood_dark", ang)
        for px in (-5, 0, 5):
            for py in (-3, 3):
                wx = fx + px * math.cos(ang) - py * math.sin(ang)
                wy = fy + px * math.sin(ang) + py * math.cos(ang)
                box(f"field{i}_f{px}_{py}", (wx, wy, terrain_h(wx, wy)
                      + 0.55), (0.12, 0.12, 1.1), "wood_dark")

    # Stream crossing the lane with a ford.
    for i in range(14):
        sy = -40 + i * 6
        wx = stream_x(sy)
        box(f"stream{i}", (wx, sy, terrain_h(wx, sy) + 0.02), (2.4, 6.4,
              0.06), "glass", math.sin(i * 0.7) * 0.3)
    for i in range(3):
        fx = SX - 1.5 + i * 1.5
        fy = lane_point(0.3)[1]
        box(f"ford{i}", (fx, fy, terrain_h(fx, fy) + 0.1), (1.2, 1.2,
              0.3), "stone")

    # Rocks along the stream and haystacks by the fields.
    for i in range(6):
        sy = -30 + i * 12
        wx = stream_x(sy) + rng.choice([-2.2, 2.2])
        S.sphere(f"rock{i}", (wx, sy, terrain_h(wx, sy) + 0.3), 0.5,
                 "stone", segments=8, rings=5)
    for i in range(3):
        hx = 46 + i * 5
        hy = -34 - (i % 2) * 4
        S.cylinder(f"hay{i}", (hx, hy, terrain_h(hx, hy) + 0.6), 1.3, 1.2,
                   "wood_light", vertices=10)

    # A few trees breaking up the green near the village.
    for i, (tx, ty) in enumerate([(-30, 6), (-14, 14), (24, 10), (40, 4),
                                 (8, -26), (-40, -24)]):
        tree(f"gtree{i}", tx, ty, rng.uniform(1.0, 1.5))

    # Woods at the edges.
    for i in range(60):
        x = rng.uniform(-72, 72)
        y = rng.choice([rng.uniform(34, 46), rng.uniform(-46, -34)])
        tree(f"tree{i}", x, y, rng.uniform(0.8, 1.7))

    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


if __name__ == "__main__":
    main()