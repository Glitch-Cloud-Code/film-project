"""Build the OSRS-style tavern: a two-floor building, bar on the first floor.

The building follows the British reading: the ground floor holds the
entrance, the hearth and storage; a stair runs up to the first floor,
which is the tavern hall with the bar counter, the back bar and the
tables. Everything is low-poly, flat shaded and plain coloured, in the
Old School RuneScape manner (see osrs_style.py).

Run headless:
  blender.exe --background --python build_tavern.py

Writes world/tavern/tavern.blend and renders four preview stills into
world/tavern/renders/.
"""

import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import osrs_style as S
import ai_props as AI
AI_GLB = os.path.join(HERE, "ai_assets")

OUT_DIR = os.path.join(HERE, "out", "tavern")
RENDER_DIR = os.path.join(OUT_DIR, "renders")
BLEND_PATH = os.path.join(OUT_DIR, "tavern.blend")

# Building shell, metres, Z up.
# Footprint x -4..4, y -3..3. Wall thickness 0.2.
# Ground floor z 0..2.6, slab 2.6..2.8, first floor 2.8..5.2.
# Roof: eaves z 5.05 at y +/-3.4, ridge z 6.8 along x.
WALL_T = 0.2
GF_H = 2.6          # ground floor wall height
SLAB_Z0, SLAB_Z1 = 2.6, 2.8
FF_Z0 = 2.8         # first floor surface (slab top)
FF_H = 2.4          # first floor wall height
FF_TOP = FF_Z0 + FF_H
RIDGE_Z = 6.8
EAVE_Z = 5.05
EAVE_Y = 3.4
# First floor front windows. Glass is HALL_GLASS_W x HALL_GLASS_H and the
# frame stands FRAME_T outside the glass on every side, so a stud must keep
# clear of an opening (glass + 2 * FRAME_T) square. HALL_MARGIN is the clear
# gap from every stud edge to every window frame edge, which is what makes
# the stud/window rhythm read evenly across the facade.
# Rhythm west to east: stud, window, stud, window, stud.
HALL_GLASS_W, HALL_GLASS_H = 0.9, 0.98
HALL_WIN_Z = 4.2
STUD_W = 0.18         # front stud width, x
FRAME_T = 0.08        # window frame bar thickness
HALL_MARGIN = 0.17    # clear gap, stud edge to window frame edge
HALL_FRAME_HW = HALL_GLASS_W / 2.0 + FRAME_T

# The back bar carcass ends at x = 0.505, so the run starts just clear of it.
HALL_STUD_X, HALL_WIN_X = [], []
_cursor = 0.51
for _kind in ("stud", "win", "stud", "win", "stud"):
    _half = (STUD_W if _kind == "stud" else 2.0 * HALL_FRAME_HW) / 2.0
    (HALL_STUD_X if _kind == "stud" else HALL_WIN_X).append(_cursor + _half)
    _cursor += 2.0 * _half + HALL_MARGIN
HALL_WIN = tuple((x, HALL_WIN_Z) for x in HALL_WIN_X)


def _hall_frame_half():
    return (HALL_GLASS_W / 2.0 + FRAME_T,
            HALL_GLASS_H / 2.0 + FRAME_T)


def aim(obj, target):
    """Point one object at a world target."""
    from mathutils import Vector
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# ---------------------------------------------------------------- shell

def build_shell():
    """Walls for both floors, with the ground-floor door gap."""
    # Ground floor front wall with a door gap x -0.6..0.6, z 0..2.0.
    wfl = S.box("wall_front_gf_left", (-2.225, -2.9, GF_H / 2 - 0.05),
                (3.25, WALL_T, GF_H + 0.1), "plaster")
    wfr = S.box("wall_front_gf_right", (2.225, -2.9, GF_H / 2 - 0.05),
                (3.25, WALL_T, GF_H + 0.1), "plaster")
    S.cut(wfl, (-2.2, -2.9, 1.5), (0.94, WALL_T + 0.4, 0.9))
    S.cut(wfr, (2.2, -2.9, 1.5), (0.94, WALL_T + 0.4, 0.9))
    S.box("wall_front_gf_lintel", (0.0, -2.9, 2.3), (1.2, WALL_T, 0.6),
          "plaster")
    # Ground floor back, left, right walls.
    S.box("wall_back_gf", (0.0, 2.9, GF_H / 2 - 0.05), (7.7, WALL_T, GF_H + 0.1),
          "plaster")
    S.box("wall_left_gf", (-3.9, 0.0, GF_H / 2 - 0.05), (WALL_T, 5.7, GF_H + 0.1),
          "plaster")
    S.box("wall_right_gf", (3.9, 0.0, GF_H / 2 - 0.05), (WALL_T, 5.7, GF_H + 0.1),
          "plaster")
    # First floor walls, full.
    wff = S.box("wall_front_ff", (0.0, -2.9, FF_Z0 + FF_H / 2),
                (7.7, WALL_T, FF_H), "plaster")
    for _wx, _wz in HALL_WIN:
        S.cut(wff, (_wx, -2.9, _wz),
              (HALL_GLASS_W, WALL_T + 0.4, HALL_GLASS_H + 0.02))
    S.box("wall_back_ff", (0.0, 2.9, FF_Z0 + FF_H / 2 - 0.05), (7.7, WALL_T, FF_H + 0.1),
          "plaster")
    S.box("wall_left_ff", (-3.9, 0.0, FF_Z0 + FF_H / 2 - 0.05), (WALL_T, 5.7, FF_H + 0.1),
          "plaster")
    S.box("wall_right_ff", (3.9, 0.0, FF_Z0 + FF_H / 2 - 0.05), (WALL_T, 5.7, FF_H + 0.1),
          "plaster")
    # Close the 0.2 m band between the floors all the way round, so the
    # facade reads continuous instead of a half-width patch at the back.
    for name, (bx, by, bw, bd) in {
        "front": (0.0, -2.9, 7.9, WALL_T + 0.04),
        "back": (0.0, 2.9, 7.9, WALL_T + 0.04),
        "west": (-3.9, 0.0, WALL_T + 0.04, 5.9),
        "east": (3.9, 0.0, WALL_T + 0.04, 5.9),
    }.items():
        S.box(f"wall_band_{name}", (bx, by, (GF_H + FF_Z0) / 2),
              (bw, bd, FF_Z0 - GF_H), "plaster")
    # Ground floor: stone slab floor.
    S.box("floor_gf", (0.0, 0.0, -0.05), (7.96, 5.96, 0.1), "stone")
    # Timber posts and beams, the Tudor look.
    for x, y in ((-3.85, -2.85), (3.85, -2.85), (-3.85, 2.85), (3.85, 2.85),
                 (0.0, 2.85), (-3.85, 0.0), (3.85, 0.0)):
        S.box(f"post_{x}_{y}", (x, y, GF_H / 2), (0.16, 0.16, GF_H),
              "wood_dark")
        S.box(f"post_ff_{x}_{y}", (x, y, FF_Z0 + FF_H / 2),
              (0.16, 0.16, FF_H), "wood_dark")
    for y in (-2.85, 2.85):
        S.box(f"beam_gf_x{y}", (0.0, y, GF_H - 0.12), (7.7, 0.14, 0.2),
              "wood_dark")
    for x in (-3.85, 3.85):
        S.box(f"beam_gf_y{x}", (x, 0.0, GF_H - 0.12), (0.14, 5.7, 0.2),
              "wood_dark")


def build_slab():
    """First-floor slab: one stone slab and one wood overlay, cut.

    The slab used to be tiled from six boxes. The tiles met edge to edge but
    the wood overlay inset the outer tiles 2 cm, leaving open seams that read
    as gaps in the floor. Cutting one continuous slab and one continuous
    overlay gives a flat surface and a clean stairwell edge.
    """
    zc = (SLAB_Z0 + SLAB_Z1) / 2
    # Stairwell opening. x -0.15..3.45 clears the whole run and the top step,
    # which stands 0.06 above the floor; y 1.85..2.85 clears the tread depth
    # and runs into the back wall.
    hc, hs = (1.65, 2.35), (3.6, 1.0)
    slab = S.box("slab", (0.0, 0.0, zc), (7.96, 5.96, SLAB_Z1 - SLAB_Z0), "stone")
    S.cut(slab, (hc[0], hc[1], zc), (hs[0], hs[1], SLAB_Z1 - SLAB_Z0 + 0.02))
    wood = S.box("slab_wood", (0.0, 0.0, FF_Z0 + 0.03), (7.96, 5.96, 0.06),
                "wood_mid")
    S.cut(wood, (hc[0], hc[1], FF_Z0 + 0.03), (hs[0], hs[1], 0.2))


def build_roof():
    """Steep gable roof, two sloped planes and plaster gable ends."""
    dy = EAVE_Y
    dz = RIDGE_Z - EAVE_Z
    length = math.sqrt(dy * dy + dz * dz)
    angle = math.atan2(dz, dy)
    mid_y = dy / 2.0
    mid_z = (RIDGE_Z + EAVE_Z) / 2.0
    S.box("roof_south", (0.0, -mid_y, mid_z), (8.6, length + 0.15, 0.12),
          "roof", rotation=(angle, 0.0, 0.0))
    S.box("roof_north", (0.0, mid_y, mid_z), (8.6, length + 0.15, 0.12),
          "roof", rotation=(-angle, 0.0, 0.0))
    # Gable ends: triangular prisms at both x ends.
    for side, x in (("west", -4.0), ("east", 3.8)):
        tri_a = [(x, -3.0, FF_TOP), (x, 3.0, FF_TOP), (x, 0.0, RIDGE_Z)]
        tri_b = [(x + 0.2, -3.0, FF_TOP), (x + 0.2, 3.0, FF_TOP),
                 (x + 0.2, 0.0, RIDGE_Z)]
        S.tri_prism(f"gable_{side}", tri_a, tri_b, "plaster")
    # Ridge beam.
    S.box("ridge", (0.0, 0.0, RIDGE_Z + 0.05), (8.6, 0.16, 0.16),
          "wood_dark")


def build_chimney():
    """Chimney from the hearth through the roof, with a cap."""
    # Offset 5 cm past the east wall face so the chimney does not share
    # a plane with the wall or gable (coplanar flicker).
    S.box("chimney", (3.6, 0.0, 3.65), (0.9, 1.1, 7.3), "stone_dark")
    S.box("chimney_cap", (3.6, 0.0, 7.35), (1.1, 1.3, 0.12), "stone_dark")


# ---------------------------------------------------------------- ground

def build_door():
    """Double door in the front gap; the right leaf stands open.

    The open leaf leaves the gap clear so a walking camera passes
    through without clipping a panel. The hanging sign sits outside.
    """
    S.box("door_left", (-0.31, -2.9, 1.0), (0.58, 0.09, 2.0), "wood_dark")
    # Right leaf swings wide open flat against the facade, hinge at the
    # opening edge x=0.6. An inward swing buried the leaf corner in the
    # wall stub beside the gap; flat-open keeps the gap clear and the
    # leaf outside the wall face.
    S.box("door_right", (0.89, -3.20, 1.0), (0.58, 0.07, 2.0), "wood_dark")
    # Handles: left leaf fixed, right leaf on the open panel's free end.
    S.box("door_handle_left", (-0.06, -2.83, 1.05), (0.05, 0.05, 0.16),
          "metal")
    S.box("door_handle_right", (1.08, -3.26, 1.05), (0.05, 0.05, 0.16),
          "metal")
    # Hanging sign outside, the OSRS tavern way. Post base sits on the
    # ground plane at z -0.1; the board top meets the arm bottom.
    S.box("sign_post", (1.6, -3.35, 1.3), (0.1, 0.1, 2.8), "wood_dark")
    S.box("sign_arm", (1.6, -3.6, 2.7), (0.08, 0.55, 0.08), "wood_dark")
    S.box("sign_board", (1.6, -3.75, 2.44), (0.7, 0.06, 0.45), "wood_mid")


def build_hearth():
    """Open hearth on the right wall: fire glow, logs and a warm light."""
    # Chimney breast inside the room.
    S.box("hearth_breast", (3.55, 0.0, 1.3), (0.7, 1.6, 2.6), "stone_dark")
    S.box("hearth_opening", (3.18, 0.0, 0.75), (0.08, 0.95, 0.95),
          "wood_dark")
    S.box("hearth_fire", (3.12, 0.0, 0.55), (0.06, 0.6, 0.45), "fire",
          glow=True, glow_strength=1.2)
    for dy in (-0.12, 0.12):
        S.cylinder(f"hearth_log_{dy}", (3.10, dy, 0.07), 0.07, 0.5,
                   "wood_dark", rotation=(math.pi / 2, 0.0, 0.0),
                   vertices=6)
    S.cylinder("hearth_log_top", (3.10, 0.0, 0.21), 0.07, 0.5,
               "wood_dark", rotation=(math.pi / 2, 0.0, 0.0), vertices=6)
    # Rug in front of the hearth.
    S.box("hearth_rug", (2.5, 0.0, 0.01), (1.4, 1.0, 0.02), "rug_red")
    # Mantel above the opening.
    S.box("hearth_mantel", (3.15, 0.0, 1.35), (0.35, 1.3, 0.12),
          "wood_dark")
    light_data = bpy.data.lights.new("hearth_light", "POINT")
    light_data.energy = 18.0
    light_data.color = (1.0, 0.5, 0.2)
    light_data.shadow_soft_size = 0.15
    light = bpy.data.objects.new("hearth_light", light_data)
    light.location = (2.85, 0.0, 0.7)
    bpy.context.collection.objects.link(light)


def build_stairs():
    """Solid step stair from the ground floor to the first floor.

    The stair runs along the back wall from x 3.4 down to x 0, rising
    0.2 m per step. The slab hole above it is cut in build_slab.
    """
    n_steps = 14
    rise, tread = 0.2, 0.25
    for i in range(1, n_steps + 1):
        x = 3.4 - tread * (i - 0.5)
        # The top step meets the first-floor surface exactly.
        top = 2.86 if i == n_steps else rise * i
        S.box(f"step_{i:02d}", (x, 2.35, top / 2), (tread, 0.9, top),
              "wood_dark")


def build_ground_floor():
    build_door()
    build_hearth()
    build_stairs()
    # Two tables with stools on the left side.
    for i, (tx, ty) in enumerate(((-2.3, -0.9), (-2.3, 1.3))):
        S.round_table(f"gf_table_{i}", (tx, ty, 0.0))
        S.stool(f"gf_stool_{i}a", (tx - 0.8, ty + 0.2, 0.0))
        S.stool(f"gf_stool_{i}b", (tx + 0.5, ty - 0.6, 0.0))
    # Barrels in the back-left corner.
    S.barrel("gf_barrel_a", (-3.4, 2.35, 0.0))
    S.barrel("gf_barrel_b", (-2.6, 2.45, 0.0), colour="wood_dark")
    # One lantern near the door. The rod reaches the slab above.
    S.lantern("gf_lantern", (-1.3, -2.3, 2.1))


# ---------------------------------------------------------------- first

def build_bar():
    """L-shaped bar counter with the back bar, shelves and taps.

    The main counter runs along the front wall, the return along the
    left wall. The back bar stands against the front wall behind the
    counter: back panel, two side panels, three shelves, bottles.
    """
    # Main counter.
    S.box("bar_main_panel", (-1.4, -1.35, 3.35), (3.8, 0.6, 0.98),
          "wood_dark")
    S.box("bar_main_top", (-1.645, -1.35, 3.87), (4.49, 0.78, 0.06),
          "wood_light")
    # Return counter along the left wall. Panel sits on the wall face;
    # the top butts the main top at the L corner without overlapping.
    S.box("bar_return_panel", (-3.5, -0.25, 3.35), (0.6, 1.6, 0.98),
          "wood_dark")
    S.box("bar_return_top", (-3.5, -0.175, 3.87), (0.78, 1.75, 0.06),
          "wood_light")
    # Back bar carcass.
    S.box("backbar_back", (-1.4, -2.76, 3.93), (3.8, 0.07, 2.14),
          "wood_dark")
    S.box("backbar_side_w", (-3.27, -2.765, 3.93), (0.07, 0.23, 2.14),
          "wood_dark")
    S.box("backbar_side_e", (0.47, -2.765, 3.93), (0.07, 0.23, 2.14),
          "wood_dark")
    for shelf, z in enumerate((3.35, 3.95, 4.55)):
        S.box(f"backbar_shelf_{shelf}", (-1.4, -2.65, z), (3.66, 0.3, 0.05),
              "wood_mid")
        for k in range(10):
            x = -3.05 + k * 0.36
            tint = S.BOTTLE_TINTS[(shelf + k) % len(S.BOTTLE_TINTS)]
            S.bottle(f"bottle_{shelf}_{k}", (x, -2.65, z + 0.025), tint)
    # Three brass taps on the main counter.
    for k, x in enumerate((-2.3, -1.7, -1.1)):
        S.cylinder(f"tap_{k}", (x, -1.55, 3.98), 0.03, 0.16, "brass",
                   vertices=6)
        S.sphere(f"tap_handle_{k}", (x, -1.55, 4.08), 0.035, "brass",
                 segments=8, rings=5)


def build_hall():
    """First-floor hall: tables, stools, lanterns, ceiling beams, windows."""
    # Tables with stools, clear of the stair hole at y > 1.8.
    # Second table sits west of the chimney: its east stool at the old
    # position stood inside the chimney breast.
    for i, (tx, ty) in enumerate(((1.6, -1.2), (2.3, 0.7))):
        S.round_table(f"ff_table_{i}", (tx, ty, FF_Z0 + 0.06))
        S.stool(f"ff_stool_{i}a", (tx - 0.75, ty + 0.3, FF_Z0 + 0.06))
        S.stool(f"ff_stool_{i}b", (tx + 0.45, ty - 0.6, FF_Z0 + 0.06))
        S.stool(f"ff_stool_{i}c", (tx + 0.2, ty + 0.75, FF_Z0 + 0.06))
    # A barrel used as a side table.
    S.barrel("ff_barrel", (0.9, 1.2, FF_Z0 + 0.06), colour="wood_dark",
             radius=0.3, height=0.7)
    # Ceiling beams and two hanging lanterns.
    for y in (-1.5, 0.0, 1.5):
        S.box(f"ceiling_beam_{y}", (0.0, y, FF_TOP - 0.15), (7.7, 0.18, 0.26),
              "wood_dark")
    # Lanterns hang under beams at y -1.5 and 1.5; rods reach the beams.
    # Both sit off the cam_bar axis and off the marker orbit so their
    # glass never fills the frame.
    S.lantern("ff_lantern_a", (-1.0, -1.5, 4.55))
    S.lantern("ff_lantern_b", (-1.0, 1.5, 4.55))
    # Two windows in the front wall, both east of the back bar so the
    # carcass never buries them. Warm light outside.
    for k, (x, z) in enumerate(HALL_WIN):
        S.window(f"window_{k}", x, -2.92, z, HALL_GLASS_W, HALL_GLASS_H)
        light_data = bpy.data.lights.new(f"window_light_{k}", "AREA")
        light_data.energy = 90.0
        light_data.size = 0.8
        light_data.color = (1.0, 0.85, 0.65)
        light = bpy.data.objects.new(f"window_light_{k}", light_data)
        light.location = (x, -2.85, 4.2)
        bpy.context.collection.objects.link(light)
        aim(light, (x * 0.5, 0.6, 3.0))
    # A soft warm fill above the hall centre keeps the room readable.
    fill_data = bpy.data.lights.new("hall_fill", "POINT")
    fill_data.energy = 80.0
    fill_data.color = (1.0, 0.8, 0.6)
    fill_data.shadow_soft_size = 0.3
    fill = bpy.data.objects.new("hall_fill", fill_data)
    fill.location = (0.0, -0.5, 4.5)
    bpy.context.collection.objects.link(fill)


def build_exterior_timber():
    """Dark timber boards on the outside of the first floor, the Tudor look.

    Vertical studs and two horizontal bands on the front, east and west
    walls. The ground floor keeps its plaster and door.

    Front studs that would cross a window opening are split into a lower
    and an upper run, so the timber reads as framing around the glass
    rather than a bar through it.
    """
    for k, x in enumerate(HALL_STUD_X):
        runs = [(FF_Z0, FF_TOP)]
        hw, hh = _hall_frame_half()
        hit = [w for w in HALL_WIN if abs(x - w[0]) < hw + STUD_W / 2]
        if hit:
            lo = min(w[1] - hh for w in hit)
            hi = max(w[1] + hh for w in hit)
            runs = [(FF_Z0, lo), (hi, FF_TOP)]
        for part, (z0, z1) in enumerate(runs):
            if z1 - z0 < 0.05:
                continue
            S.box(f"timber_front_v{k}_{part}", (x, -3.03, (z0 + z1) / 2),
                  (STUD_W, 0.07, z1 - z0), "wood_dark")
    for k, z in enumerate((FF_Z0 + 0.1, FF_TOP - 0.1)):
        S.box(f"timber_front_h{k}", (0.0, -3.03, z), (7.7, 0.10, 0.18),
              "wood_dark")
    for wall, x in (("east", 4.03), ("west", -4.03)):
        for k, y in enumerate((-2.5, -1.5, -0.5, 0.5, 1.5, 2.5)):
            S.box(f"timber_{wall}_v{k}", (x, y, FF_Z0 + FF_H / 2),
                  (0.07, 0.18, FF_H), "wood_dark")
        for k, z in enumerate((FF_Z0 + 0.1, FF_TOP - 0.1)):
            S.box(f"timber_{wall}_h{k}", (x, 0.0, z), (0.10, 5.7, 0.18),
                  "wood_dark")


def build_outdoor():
    """OSRS village props around the tavern.

    A dirt path to the door, a fence with a gate gap, a stone well,
    stacked crates, a market stall and one barrel by the wall. All props
    stand on the ground plane, whose top sits at z = -0.10.
    """
    S.box("dirt_path", (0.0, -4.8, -0.09), (1.4, 3.6, 0.02), "soil")
    for k, x in enumerate((-7.0, -5.6, -4.2, -2.8, -1.4)):
        S.box(f"fence_l_post{k}", (x, -6.2, 0.45), (0.12, 0.12, 1.1),
              "wood_dark")
    for k, x in enumerate((1.4, 2.8, 4.2, 5.6, 7.0)):
        S.box(f"fence_r_post{k}", (x, -6.2, 0.45), (0.12, 0.12, 1.1),
              "wood_dark")
    for side, xc in (("l", -4.2), ("r", 4.2)):
        for r, z in enumerate((0.35, 0.75)):
            S.box(f"fence_{side}_rail{r}", (xc, -6.2, z), (5.6, 0.06, 0.10),
                  "wood_dark")
    # Well east of the tavern. Posts reach the roof edge, not past it.
    S.cylinder("well_base", (6.8, 1.5, 0.35), 0.75, 0.9, "stone")
    S.cylinder("well_rim", (6.8, 1.5, 0.86), 0.82, 0.14, "stone_dark")
    S.box("well_post_a", (6.8, 0.8, 1.4), (0.10, 0.10, 1.2), "wood_dark")
    S.box("well_post_b", (6.8, 2.2, 1.4), (0.10, 0.10, 1.2), "wood_dark")
    S.box("well_crossbar", (6.8, 1.5, 1.85), (0.08, 1.4, 0.08), "wood_dark")
    S.cylinder("well_rope", (6.8, 1.5, 1.79), 0.02, 0.10, "wood_dark",
               vertices=6)
    S.cylinder("well_bucket", (6.8, 1.5, 1.62), 0.16, 0.30, "metal",
               vertices=8)
    S.tri_prism("well_roof",
                ((6.1, 0.6, 2.0), (6.1, 2.4, 2.0), (6.1, 1.5, 2.6)),
                ((7.5, 0.6, 2.0), (7.5, 2.4, 2.0), (7.5, 1.5, 2.6)),
                "roof")
    # Crates stacked by the east wall.
    S.box("crate_a", (5.0, 2.6, 0.2), (0.6, 0.6, 0.6), "wood_mid")
    S.box("crate_b", (5.7, 2.6, 0.2), (0.6, 0.6, 0.6), "wood_mid")
    S.box("crate_c", (5.35, 2.6, 0.8), (0.6, 0.6, 0.6), "wood_mid")
    # Market stall on the front left.
    S.box("stall_top", (-6.5, -4.5, 0.66), (1.8, 0.9, 0.08), "wood_light")
    for k, (dx, dy) in enumerate(((-0.8, -0.35), (0.8, -0.35),
                                  (-0.8, 0.35), (0.8, 0.35))):
        S.box(f"stall_leg{k}", (-6.5 + dx, -4.5 + dy, 0.26),
              (0.08, 0.08, 0.72), "wood_dark")
    for k, (dx, dy) in enumerate(((-0.85, -0.4), (0.85, -0.4),
                                  (-0.85, 0.4), (0.85, 0.4))):
        # Posts run up to the tilted canopy underside at their y.
        h = 2.19 + 0.247 * dy
        S.box(f"stall_post{k}", (-6.5 + dx, -4.5 + dy, -0.1 + h / 2),
              (0.08, 0.08, h), "wood_dark")
    S.box("stall_awning", (-6.5, -4.5, 2.12), (2.2, 1.4, 0.06), "brick",
          rotation=(0.25, 0.0, 0.0))
    S.bottle("stall_bottle_a", (-6.9, -4.5, 0.70), "bottle_green")
    S.bottle("stall_bottle_b", (-6.5, -4.4, 0.70), "bottle_amber")
    S.bottle("stall_bottle_c", (-6.1, -4.6, 0.70), "bottle_brown")
    # One barrel by the tavern wall.
    S.barrel("out_barrel", (4.9, -2.2, -0.1))


def build_ground_decor():
    """Ground-floor dressing: firewood stack, hanging pot, wall shelf.

    The firewood sits against the right wall, clear of the hearth breast
    and the stair run. The pot hangs from the slab in front of the fire.
    The shelf holds three pots on the left wall.
    """
    # Firewood: five logs against the right wall, two rows.
    firewood_spots = ((1.25, 0.07), (1.45, 0.07), (1.65, 0.07),
                      (1.35, 0.21), (1.55, 0.21))
    for k, (y, z) in enumerate(firewood_spots):
        S.cylinder(f"firewood_{k}", (3.55, y, z), 0.07, 0.45, "wood_dark",
                   rotation=(0.0, math.pi / 2, 0.0), vertices=6)
    # Pot hanging from the slab in front of the fire opening, clear of
    # the mantel.
    S.cylinder("hearth_pot_chain", (2.8, 0.0, 1.79), 0.015, 1.62, "metal",
               vertices=5)
    S.cylinder("hearth_pot", (2.8, 0.0, 0.86), 0.17, 0.22, "metal",
               vertices=8)
    S.cylinder("hearth_pot_rim", (2.8, 0.0, 0.98), 0.18, 0.03, "metal",
               vertices=8)
    # Storage beside the stair foot: a barrel and a crate.
    S.barrel("gf_barrel_stair", (2.2, 1.45, 0.0), radius=0.3, height=0.75,
             colour="wood_dark")
    S.box("gf_crate_stair", (2.9, 1.3, 0.25), (0.5, 0.5, 0.5), "wood_mid")
    # Bench along the back wall, left of the stair run. The seat stops
    # short of the top steps.
    S.box("gf_bench_seat", (-1.3, 2.55, 0.45), (1.8, 0.45, 0.08),
          "wood_mid")
    for k, x in enumerate((-2.0, -0.5)):
        S.box(f"gf_bench_leg{k}", (x, 2.55, 0.2), (0.1, 0.4, 0.4),
              "wood_dark")
    # Notice board on the front wall, beside the door.
    S.box("gf_notice_board", (-2.6, -2.77, 1.6), (0.7, 0.05, 0.5),
          "wood_dark")
    for k, dx in enumerate((-0.18, 0.15)):
        S.box(f"gf_notice_paper_{k}", (-2.6 + dx, -2.74, 1.6),
              (0.18, 0.02, 0.24), "paper")
    # Shelf with three pots on the left wall.
    S.box("gf_shelf", (-3.65, 0.8, 1.5), (0.25, 1.6, 0.05), "wood_mid")
    for k, y in enumerate((0.35, 0.8, 1.25)):
        S.cylinder(f"gf_pot_{k}", (-3.65, y, 1.60), 0.06, 0.15, "wood_dark",
                   vertices=6)


def build_hall_decor():
    """First-floor hall dressing: wainscot, rug, notice board, tankards.

    Wood wainscot panels run along the lower wall on three sides. The
    front wall keeps its east section only, west of which the back bar
    already covers the wall.
    """
    wainscot_h, wainscot_z = 0.84, FF_Z0 + 0.42
    cap_z = FF_Z0 + wainscot_h + 0.03
    # Back wall panels, split clear of the top stair steps at x -0.15..0.45.
    S.box("wainscot_back_w", (-1.975, 2.775, wainscot_z),
          (3.65, 0.05, wainscot_h), "wood_mid")
    S.box("wainscot_back_w_cap", (-1.975, 2.77, cap_z),
          (3.65, 0.09, 0.06), "wood_dark")
    S.box("wainscot_back_e", (2.125, 2.775, wainscot_z),
          (3.35, 0.05, wainscot_h), "wood_mid")
    S.box("wainscot_back_e_cap", (2.125, 2.77, cap_z),
          (3.35, 0.09, 0.06), "wood_dark")
    # Left wall panels, split clear of the bar return at y -2.0..-0.3.
    S.box("wainscot_left_s", (-3.775, -2.375, wainscot_z),
          (0.05, 0.75, wainscot_h), "wood_mid")
    S.box("wainscot_left_s_cap", (-3.77, -2.375, cap_z),
          (0.09, 0.75, 0.06), "wood_dark")
    S.box("wainscot_left_n", (-3.775, 1.225, wainscot_z),
          (0.05, 3.05, wainscot_h), "wood_mid")
    S.box("wainscot_left_n_cap", (-3.77, 1.225, cap_z),
          (0.09, 3.05, 0.06), "wood_dark")
    # Right wall panel, clear of everything at this height.
    S.box("wainscot_right", (3.775, 0.0, wainscot_z),
          (0.05, 5.5, wainscot_h), "wood_mid")
    S.box("wainscot_right_cap", (3.77, 0.0, cap_z),
          (0.09, 5.5, 0.06), "wood_dark")
    # Front wall east section, clear of the back bar carcass.
    S.box("wainscot_front_e", (2.2, -2.775, wainscot_z), (3.2, 0.05,
                                                          wainscot_h),
          "wood_mid")
    S.box("wainscot_front_e_cap", (2.2, -2.77, cap_z),
          (3.2, 0.09, 0.06), "wood_dark")
    # Rug under the first table.
    S.box("hall_rug", (1.6, -1.2, FF_Z0 + 0.075), (2.0, 1.5, 0.02),
          "rug_red")
    # Notice board on the back wall, beside the stair head.
    S.box("notice_board", (-2.0, 2.75, 4.0), (0.9, 0.06, 0.7), "wood_dark")
    for k, dx in enumerate((-0.25, 0.1, 0.3)):
        S.box(f"notice_paper_{k}", (-2.0 + dx, 2.71, 4.0 + (k % 2) * 0.08),
              (0.2, 0.02, 0.26), "paper")
    # One tankard on each table top.
    S.tankard("ff_tankard_a", (1.75, -1.05, FF_Z0 + 0.875))
    S.tankard("ff_tankard_b", (2.55, 0.85, FF_Z0 + 0.875))


def build_exterior_decor():
    """Exterior dressing: plinth, ground windows, door trim, cart, ivy.

    A stone plinth skirts the wall bases. Two shuttered windows light
    the front ground wall. A spoked-wheel hand cart stands east of the
    door. Ivy patches climb the wall corners.
    """
    # Stone plinth, protruding past the walls. The front run leaves the
    # door gap clear so the plinth does not fill the doorway.
    S.box("plinth_front_w", (-2.395, -3.05, 0.125), (3.31, 0.2, 0.45),
          "stone_dark")
    S.box("plinth_front_e", (2.395, -3.05, 0.125), (3.31, 0.2, 0.45),
          "stone_dark")
    S.box("plinth_back", (0.0, 3.05, 0.125), (8.1, 0.2, 0.45), "stone_dark")
    S.box("plinth_west", (-4.05, 0.0, 0.125), (0.2, 6.36, 0.44), "stone_dark")
    S.box("plinth_east", (4.05, 0.0, 0.125), (0.2, 6.36, 0.44), "stone_dark")
    # Ground-floor windows with shutters, one each side of the door.
    for k, x in enumerate((-2.2, 2.2)):
        S.window(f"gf_window_{k}", x, -2.92, 1.5, 0.9, 0.88)
        for side, sx in (("w", -0.75), ("e", 0.75)):
            S.box(f"gf_shutter_{k}{side}", (x + sx, -3.05, 1.5),
                  (0.3, 0.06, 0.95), "wood_dark")
        # Warm light inside each window, aimed into the room.
        light_data = bpy.data.lights.new(f"gf_window_light_{k}", "AREA")
        light_data.energy = 40.0
        light_data.size = 0.7
        light_data.color = (1.0, 0.8, 0.6)
        light = bpy.data.objects.new(f"gf_window_light_{k}", light_data)
        light.location = (x, -2.5, 1.5)
        bpy.context.collection.objects.link(light)
        aim(light, (x * 0.3, 0.5, 0.8))
    # Door trim: jambs and header on the wall face.
    for dx in (-0.68, 0.68):
        S.box(f"door_jamb_{dx}", (dx, -3.05, 1.05), (0.12, 0.1, 2.1),
              "wood_dark")
    S.box("door_header", (0.0, -3.05, 2.16), (1.48, 0.1, 0.12), "wood_dark")
    # Flower boxes under the hall windows, set clear of the timber studs.
    for k, x in enumerate(HALL_WIN_X):
        S.box(f"flower_box_{k}", (x, -3.18, 3.5), (1.0, 0.22, 0.22),
              "wood_dark")
        for j, jx in enumerate((-0.3, 0.0, 0.3)):
            S.sphere(f"flower_{k}_{j}", (x + jx, -3.18, 3.66), 0.07, "green",
                     segments=6, rings=4)
    # Hand cart east of the door, per the reference: spoked wheels under a
    # railed plank bed, shafts sloping down to a ground crossbar rest.
    cx, cy = 5.6, -0.5
    S.box("cart_bed", (cx, cy + 0.25, 0.62), (0.75, 1.30, 0.08), "wood_dark")
    for side, sx in (("a", -1), ("b", 1)):
        x = cx + sx * 0.45
        wheel = S.cylinder(f"cart_wheel_{side}", (x, cy - 0.45, 0.35), 0.45,
                           0.10, "wood_dark",
                           rotation=(0.0, math.pi / 2, 0.0), vertices=12)
        S.cut_cylinder(wheel, (x, cy - 0.45, 0.35), 0.33, 0.30,
                       rotation=(0.0, math.pi / 2, 0.0))
        S.cylinder(f"cart_hub_{side}", (x, cy - 0.45, 0.35), 0.10, 0.18,
                   "wood_mid", rotation=(0.0, math.pi / 2, 0.0), vertices=8)
        for i in range(6):
            S.box(f"cart_spoke_{side}_{i}", (x, cy - 0.45, 0.35),
                  (0.05, 0.06, 0.70), "wood_mid",
                  rotation=(i * math.pi / 6, 0.0, 0.0))
        S.box(f"cart_shaft_{side}", (cx + sx * 0.32, cy - 1.319, 0.285),
              (0.07, 1.30, 0.07), "wood_dark", rotation=(0.506, 0.0, 0.0))
        for i, sy in enumerate((-0.75, -0.25, 0.25)):
            S.box(f"cart_stake_{side}_{i}", (cx + sx * 0.34, cy + sy, 0.86),
                  (0.06, 0.06, 0.45), "wood_dark")
        S.box(f"cart_rail_{side}", (cx + sx * 0.34, cy - 0.25, 1.06),
              (0.07, 1.30, 0.07), "wood_dark")
    S.box("cart_rest", (cx, cy - 1.888, -0.04), (0.60, 0.12, 0.12),
          "wood_dark")
    for px in (cx - 0.22, cx + 0.22):
        S.box(f"cart_peg_{px:.2f}", (px, cy - 1.888, 0.06),
              (0.06, 0.06, 0.20), "wood_dark")
    # Ivy patches on the wall corners.
    S.box("ivy_front_corner", (-3.6, -3.05, 0.9), (0.5, 0.06, 0.7), "green")
    S.box("ivy_front_corner_hi", (-3.7, -3.05, 1.7), (0.3, 0.06, 0.6),
          "green")
    S.box("ivy_west_wall", (-4.05, 2.0, 1.2), (0.06, 0.6, 0.8), "green")


def build_ground_exterior():
    """Grass ground plane and the chimney outside the building."""
    S.box("ground", (0.0, 0.0, -0.16), (26.0, 26.0, 0.12), "green")
    build_chimney()


# ---------------------------------------------------------------- scene

def add_lights(scene):
    """Sun plus a dark world; interior warmth comes from props."""
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 1.6
    sun_data.angle = math.radians(4.0)
    sun_data.color = (1.0, 0.95, 0.85)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.location = (-7.0, -9.0, 8.0)
    scene.collection.objects.link(sun)
    aim(sun, (0.0, 0.0, 2.0))

    world = bpy.data.worlds.new("tavern_world")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.09, 0.09, 0.12, 1.0)
    scene.world = world


def add_cameras(scene):
    """Four preview cameras: exterior, ground floor, bar, hall overview."""
    specs = [
        ("cam_exterior", (13.5, -12.5, 5.5), (0.0, -1.0, 2.2), 32.0),
        ("cam_ground", (0.4, -2.0, 1.5), (3.0, 0.2, 1.0), 24.0),
        ("cam_bar", (2.3, 0.2, 4.5), (-1.7, -2.4, 3.3), 24.0),
        ("cam_hall", (3.2, 2.2, 4.9), (-1.0, -0.8, 3.0), 20.0),
    ]
    from mathutils import Vector
    cameras = {}
    for name, loc, target, lens in specs:
        cam_data = bpy.data.cameras.new(name)
        cam_data.lens = lens
        cam = bpy.data.objects.new(name, cam_data)
        cam.location = loc
        scene.collection.objects.link(cam)
        d = Vector(target) - Vector(loc)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cameras[name] = cam
    return cameras


def set_engine(scene):
    """Prefer EEVEE, fall back to Cycles on the GPU.

    The view transform is Standard: flat, saturated colours in the OSRS
    manner. AgX would wash the palette out and darken the interiors.
    """
    scene.view_settings.view_transform = "Standard"
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            print(f"render engine: {engine}")
            return engine
        except TypeError:
            continue
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for ctype in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = ctype
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == ctype for d in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type in ("OPTIX", "CUDA")
            scene.cycles.device = "GPU"
            print(f"cycles on {ctype}")
            break
    return scene.render.engine


def render_previews(scene, cameras):
    os.makedirs(RENDER_DIR, exist_ok=True)
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"
    for name, cam in cameras.items():
        scene.camera = cam
        scene.render.filepath = os.path.join(RENDER_DIR, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered {name}")


def crate(name, location, size, colour="wood_mid"):
    """A banded crate: plain box with dark corner posts and a mid band.

    Posts sit half outside the box faces and the band proud of them, so
    no face is coplanar with the box (no z-fighting).
    """
    x, y, z = location
    S.box(name, (x, y, z + size / 2.0), (size, size, size), colour)
    t = size * 0.10
    for dx in (-1, 1):
        for dy in (-1, 1):
            S.box(f"{name}_post{dx}{dy}",
                  (x + dx * size / 2.0, y + dy * size / 2.0,
                   z + size / 2.0), (t, t, size), "wood_dark")
    S.box(f"{name}_band", (x, y, z + size * 0.72),
          (size * 1.04, size * 1.04, t), "wood_dark")


def build_ai_props():
    """Generated props restyled low-poly, placed around the tavern."""
    # The detail refs give staves and slats the plain refs lacked.
    AI.import_prop("ai_barrel_ground", f"{AI_GLB}\\gen_barrel_detail.glb",
                   (-2.9, -2.2, 0.0), 0.7, "wood_mid", rotation_z=0.4,
                   faces=600)
    AI.import_prop("ai_barrel_ext", f"{AI_GLB}\\gen_barrel_detail.glb",
                   (6.9, -2.7, -0.1), 0.8, "wood_dark", rotation_z=0.7,
                   faces=600)
    # The generated crate decimates into loose slat shards; plain crates
    # read better at this scale.
    crate("crate_ext", (1.2, -4.2, -0.1), 0.6)
    crate("crate_hall", (2.5, -2.4, FF_Z0 + 0.06), 0.55)
    AI.import_prop("ai_lantern_bar", f"{AI_GLB}\\gen_candle_lantern_detail.glb",
                   (-0.5, -1.35, 3.90), 0.28, "lantern", glow=True,
                   glow_strength=1.0, light_energy=20.0, faces=400)
    AI.import_prop("ai_tankard_a", f"{AI_GLB}\\gen_tankard_detail.glb",
                   (-2.0, -1.2, 3.90), 0.12, "wood_dark", faces=250)
    AI.import_prop("ai_tankard_b", f"{AI_GLB}\\gen_tankard_detail.glb",
                   (-3.45, -0.8, 3.90), 0.12, "wood_dark", rotation_z=1.2,
                   faces=250)
    # The generated bullseye carries a long hanging spike; a plain
    # hanging lantern reads cleaner by the notice board and the door.
    S.lantern("lantern_hall", (-2.0, 2.65, 4.6), energy=20.0)
    S.lantern("lantern_door", (1.45, -3.13, 1.75), energy=12.0)


def build_all():
    """Build every tavern part, without lights or cameras."""
    build_shell()
    build_slab()
    build_roof()
    build_exterior_timber()
    build_outdoor()
    build_ground_exterior()
    build_exterior_decor()
    build_ground_floor()
    build_bar()
    build_hall()
    build_ground_decor()
    build_hall_decor()
    build_ai_props()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    build_all()
    add_lights(scene)

    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 1
    set_engine(scene)

    cameras = add_cameras(scene)
    scene.camera = cameras["cam_bar"]

    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"saved scene: {BLEND_PATH}")

    render_previews(scene, cameras)
    print("done")


if __name__ == "__main__":
    main()