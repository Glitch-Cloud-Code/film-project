"""Build two OSRS-style cottages: livable single-floor houses.

Cottage A (the larger one) takes the five generated house props: a bed,
a bookcase, a chair, a pot and a sack, each restyled by ai_props.import_prop
to the low-poly OSRS look. Cottage B is smaller and furnished with style
kit primitives plus one generated pot on its shelf.

Both cottages follow the tavern idiom: plaster walls, dark timber posts
and bands, steep gable roofs, stone plinths, shuttered windows and an
open hearth with a chimney.

Run headless:
  blender.exe --background --python build_cottage.py

Writes world/cottage/cottage.blend and renders preview stills into
world/cottage/renders/. build_world.py imports this module to place both
cottages in the village scene.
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

OUT_DIR = os.path.join(HERE, "out", "cottage")
RENDER_DIR = os.path.join(OUT_DIR, "renders")
BLEND_PATH = os.path.join(OUT_DIR, "cottage.blend")

WALL_T = 0.2
DOOR_W = 1.2
DOOR_H = 2.0

# Cottage A, metres, Z up: footprint x 6.5..11.5, y 3.5..7.5.
A_CX, A_CY, A_W, A_D = 9.0, 5.5, 5.0, 4.0
A_WALL_H, A_RIDGE = 2.3, 4.0
# Cottage B, metres, Z up: footprint x -11.0..-7.0, y 4.5..8.0.
B_CX, B_CY, B_W, B_D = -9.0, 6.25, 4.0, 3.5
B_WALL_H, B_RIDGE = 2.2, 3.9


def _aim(obj, target):
    """Point one object at a world target."""
    from mathutils import Vector
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# ---------------------------------------------------------------- shell

def _shell(prefix, cx, cy, w, d, wall_h, win_offs=()):
    """Plaster walls with a south door gap, floors, posts and Tudor bands.

    The floor slab top sits at z 0.0 and the wood overlay at z 0.06, so
    furniture stands at z 0.06. The plinth skirts the wall bases with a
    gap at the door.
    """
    hx, hy = w / 2.0, d / 2.0
    # South (front) wall, split around the door gap.
    seg_w = hx - DOOR_W / 2.0 - 0.075
    seg_cx = DOOR_W / 2.0 + seg_w / 2.0
    for side, sign in (("w", -1.0), ("e", 1.0)):
        obj = S.box(f"{prefix}_wall_front_{side}",
                    (cx + sign * seg_cx, cy - hy + WALL_T / 2.0, wall_h / 2.0),
                    (seg_w, WALL_T, wall_h), "plaster")
        for off in win_offs:
            if sign * off > 0:
                S.cut(obj, (cx + off, cy - hy + WALL_T / 2.0, 1.4),
                      (0.8, WALL_T + 0.4, 0.8))
    S.box(f"{prefix}_wall_front_lintel", (cx, cy - hy + WALL_T / 2.0,
                                          (DOOR_H + wall_h) / 2.0),
          (DOOR_W, WALL_T, wall_h - DOOR_H), "plaster")
    # Back, east and west walls, full.
    S.box(f"{prefix}_wall_back", (cx, cy + hy - WALL_T / 2.0, wall_h / 2.0),
          (w - 0.15, WALL_T, wall_h), "plaster")
    S.box(f"{prefix}_wall_east", (cx + hx - WALL_T / 2.0, cy, wall_h / 2.0),
          (WALL_T, d - 0.15, wall_h), "plaster")
    S.box(f"{prefix}_wall_west", (cx - hx + WALL_T / 2.0, cy, wall_h / 2.0),
          (WALL_T, d - 0.15, wall_h), "plaster")
    # Floor: stone slab with a wood overlay inside the walls.
    S.box(f"{prefix}_floor", (cx, cy, -0.05), (w, d, 0.1), "stone")
    S.box(f"{prefix}_floor_wood", (cx, cy, 0.03),
          (w - 2 * WALL_T, d - 2 * WALL_T, 0.06), "wood_mid")
    # Stone plinth, split around the door gap.
    plinth_h = 0.45
    for side, sign in (("w", -1.0), ("e", 1.0)):
        S.box(f"{prefix}_plinth_front_{side}",
              (cx + sign * seg_cx, cy - hy - 0.05, plinth_h / 2.0),
              (seg_w, 0.2, plinth_h), "stone_dark")
    S.box(f"{prefix}_plinth_back", (cx, cy + hy + 0.05, plinth_h / 2.0),
          (w + 0.1, 0.2, plinth_h), "stone_dark")
    for side, sign in (("w", -1.0), ("e", 1.0)):
        S.box(f"{prefix}_plinth_{side}", (cx + sign * (hx + 0.05), cy,
                                          plinth_h / 2.0),
              (0.2, d + 0.36, plinth_h - 0.01), "stone_dark")
    # Corner posts and exterior Tudor bands, the tavern idiom.
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        S.box(f"{prefix}_post_{i}",
              (cx + sx * (hx - 0.15), cy + sy * (hy - 0.15), wall_h / 2.0),
              (0.16, 0.16, wall_h), "wood_dark")
    for k, z in enumerate((0.12, wall_h - 0.12)):
        # The lower band splits around the door gap, like the plinth, so
        # it does not read as a bar across the doorway.
        if k == 0:
            for side, sign in (("w", -1.0), ("e", 1.0)):
                S.box(f"{prefix}_band_front_{side}_{k}",
                      (cx + sign * seg_cx, cy - hy - 0.03, z),
                      (seg_w, 0.10, 0.18), "wood_dark")
        else:
            S.box(f"{prefix}_band_front_{k}", (cx, cy - hy - 0.03, z),
                  (w - 0.15, 0.10, 0.18), "wood_dark")
        for side, sign in (("w", -1.0), ("e", 1.0)):
            S.box(f"{prefix}_band_{side}_{k}",
                  (cx + sign * (hx + 0.03), cy, z),
                  (0.10, d - 0.15, 0.18), "wood_dark")
    # Vertical studs on the front wall, clear of the door gap.
    for k, sx in enumerate((-hx + 0.4, -DOOR_W / 2.0 - 0.5,
                           DOOR_W / 2.0 + 0.5, hx - 0.4)):
        S.box(f"{prefix}_stud_front_{k}",
              (cx + sx, cy - hy - 0.03, wall_h / 2.0),
              (0.18, 0.07, wall_h), "wood_dark")


def _gable_roof(prefix, cx, cy, w, d, wall_h, ridge_z):
    """Steep gable roof, two sloped planes and plaster gable ends."""
    eave_y = d / 2.0 + 0.4
    eave_z = wall_h - 0.15
    dy = eave_y
    dz = ridge_z - eave_z
    length = math.sqrt(dy * dy + dz * dz)
    angle = math.atan2(dz, dy)
    mid_z = (ridge_z + eave_z) / 2.0
    for side, sign in (("south", -1.0), ("north", 1.0)):
        S.box(f"{prefix}_roof_{side}", (cx, cy + sign * dy / 2.0, mid_z),
              (w + 0.8, length + 0.15, 0.12), "roof",
              rotation=(-sign * angle, 0.0, 0.0))
    # Gable ends: triangular prisms at both x ends.
    for side, sign in (("west", -1.0), ("east", 1.0)):
        gx = cx + sign * w / 2.0
        tri_a = [(gx, cy - d / 2.0, wall_h), (gx, cy + d / 2.0, wall_h),
                 (gx, cy, ridge_z)]
        tri_b = [(gx - sign * 0.2, cy - d / 2.0, wall_h),
                 (gx - sign * 0.2, cy + d / 2.0, wall_h),
                 (gx - sign * 0.2, cy, ridge_z)]
        S.tri_prism(f"{prefix}_gable_{side}", tri_a, tri_b, "plaster")
    S.box(f"{prefix}_ridge", (cx, cy, ridge_z + 0.05),
          (w + 0.8, 0.16, 0.16), "wood_dark")


def _chimney(prefix, x, y, top_z):
    """Stone chimney stack with a cap, from below ground to above the ridge."""
    z0, z1 = -0.1, top_z
    S.box(f"{prefix}_chimney", (x, y, (z0 + z1) / 2.0),
          (0.9, 1.1, z1 - z0), "stone_dark")
    S.box(f"{prefix}_chimney_cap", (x, y, z1 + 0.06),
          (1.1, 1.3, 0.12), "stone_dark")


def _door(prefix, cx, cy, d):
    """Closed single door with jambs, header and a metal handle."""
    face_y = cy - d / 2.0
    S.box(f"{prefix}_door", (cx, face_y + WALL_T / 2.0, DOOR_H / 2.0),
          (DOOR_W - 0.04, 0.09, DOOR_H), "wood_dark")
    for dx in (-(DOOR_W / 2.0 + 0.08), DOOR_W / 2.0 + 0.08):
        S.box(f"{prefix}_door_jamb_{dx}", (cx + dx, face_y - 0.02, 1.05),
              (0.12, 0.1, 2.1), "wood_dark")
    S.box(f"{prefix}_door_header", (cx, face_y - 0.02, 2.16),
          (1.48, 0.1, 0.12), "wood_dark")
    S.box(f"{prefix}_door_handle", (cx + 0.35, face_y + 0.03, 1.05),
          (0.05, 0.05, 0.16), "metal")


def _window(prefix, name, x, y, z, light_at=None, shutters=True):
    """Shuttered window with dark glass; an optional warm area light.

    y is the wall centreline. The glass sits inside the wall; the frames
    and shutters sit on the outside face, which is the -y side. The light
    sits just inside the room and casts no shadow, so the scene stays
    inside EEVEE's shadow budget. Set shutters=False where the wall
    segment is too narrow for them.
    """
    S.box(f"{prefix}_window_{name}_glass", (x, y, z), (0.8, 0.08, 0.8),
          "glass")
    for part, dz in (("t", 0.45), ("b", -0.45)):
        S.box(f"{prefix}_window_{name}_{part}", (x, y - 0.11, z + dz),
              (0.95, 0.1, 0.08), "wood_dark")
    for part, dx in (("s_w", -0.44), ("s_e", 0.44)):
        S.box(f"{prefix}_window_{name}_{part}", (x + dx, y - 0.11, z),
              (0.08, 0.1, 0.98), "wood_dark")
    if shutters:
        for part, dx in (("sh_w", -0.62), ("sh_e", 0.62)):
            S.box(f"{prefix}_window_{name}_{part}", (x + dx, y - 0.14, z),
                  (0.28, 0.06, 0.85), "wood_dark")
    if light_at is not None:
        light_data = bpy.data.lights.new(f"{prefix}_window_light_{name}",
                                         "AREA")
        light_data.energy = 30.0
        light_data.size = 0.7
        light_data.color = (1.0, 0.85, 0.65)
        light_data.use_shadow = False
        light = bpy.data.objects.new(f"{prefix}_window_light_{name}",
                                     light_data)
        light.location = light_at
        bpy.context.collection.objects.link(light)


def _hearth_west(prefix, wall_inner_x, cy):
    """Open hearth against the west wall: breast, fire glow, logs, mantel.

    The fire light casts no shadow. The rug sits on the wood floor.
    """
    S.box(f"{prefix}_hearth_breast", (wall_inner_x + 0.35, cy, 1.15),
          (0.7, 1.4, 2.3), "stone_dark")
    S.box(f"{prefix}_hearth_opening", (wall_inner_x + 0.70, cy, 0.78),
          (0.08, 0.9, 0.9), "wood_dark")
    S.box(f"{prefix}_hearth_fire", (wall_inner_x + 0.76, cy, 0.55),
          (0.06, 0.55, 0.4), "fire", glow=True, glow_strength=0.8)
    for i, dy in enumerate((-0.12, 0.12)):
        S.cylinder(f"{prefix}_hearth_log_{i}",
                   (wall_inner_x + 0.76, cy + dy, 0.42), 0.06, 0.45,
                   "wood_dark", rotation=(math.pi / 2, 0.0, 0.0),
                   vertices=6)
    S.box(f"{prefix}_hearth_rug", (wall_inner_x + 1.3, cy, 0.07),
          (1.3, 0.9, 0.02), "rug_red")
    S.box(f"{prefix}_hearth_mantel", (wall_inner_x + 0.85, cy, 1.42),
          (0.3, 1.25, 0.12), "wood_dark")
    light_data = bpy.data.lights.new(f"{prefix}_hearth_light", "POINT")
    light_data.energy = 12.0
    light_data.color = (1.0, 0.5, 0.2)
    light_data.shadow_soft_size = 0.12
    light_data.use_shadow = False
    light = bpy.data.objects.new(f"{prefix}_hearth_light", light_data)
    light.location = (wall_inner_x + 0.55, cy, 0.5)
    bpy.context.collection.objects.link(light)


def _firewood(prefix, spots):
    """A small log stack on the ground; log centres sit at z -0.03."""
    for k, (x, y) in enumerate(spots):
        S.cylinder(f"{prefix}_firewood_{k}", (x, y, -0.03), 0.07, 0.45,
                   "wood_dark", rotation=(0.0, math.pi / 2, 0.0),
                   vertices=6)


# ---------------------------------------------------------------- cottages

def build_cottage_a():
    """The larger cottage, furnished with the five generated house props.

    Contents: bed at the back wall, bookcase on the east wall, chair by
    the hearth, pot beside the hearth, sack in the door corner, a side
    table with a generated oil lantern, and a firewood stack outside.
    The interior floor top sits at z 0.06.
    """
    _shell("ca", A_CX, A_CY, A_W, A_D, A_WALL_H, win_offs=(-1.7, 1.7))
    _gable_roof("ca", A_CX, A_CY, A_W, A_D, A_WALL_H, A_RIDGE)
    _chimney("ca", A_CX - A_W / 2.0 - 0.05, A_CY, A_RIDGE + 0.5)
    _door("ca", A_CX, A_CY, A_D)
    _window("ca", "w", A_CX - 1.7, A_CY - A_D / 2.0 + 0.1, 1.4,
            light_at=(A_CX - 1.7, A_CY - A_D / 2.0 - 0.45, 1.4))
    _window("ca", "e", A_CX + 1.7, A_CY - A_D / 2.0 + 0.1, 1.4)
    _hearth_west("ca", A_CX - A_W / 2.0 + WALL_T, A_CY)
    _firewood("ca", ((A_CX - A_W / 2.0 - 0.4, A_CY - 1.2),
                     (A_CX - A_W / 2.0 - 0.2, A_CY - 1.0),
                     (A_CX - A_W / 2.0 - 0.4, A_CY - 0.8)))
    S.barrel("ca_out_barrel", (A_CX + 1.3, A_CY - A_D / 2.0 - 0.5, -0.1),
             colour="wood_mid")

    # Generated house props, restyled by ai_props.
    AI.import_prop("ai_bed", f"{AI_GLB}\\gen_bed.glb",
                   (A_CX - 1.5, A_CY + 1.3, 0.06), 0.55, "wood_mid",
                   rotation_z=0.0, faces=700)
    # Base mesh is long along X; rotate to lie against the east wall.
    AI.import_prop("ai_bookcase", f"{AI_GLB}\\gen_bookcase.glb",
                   (A_CX + 2.0, A_CY + 0.1, 0.06), 1.7, "wood_mid",
                   rotation_z=math.pi / 2.0, faces=600)
    AI.import_prop("ai_chair", f"{AI_GLB}\\gen_chair.glb",
                   (A_CX - 0.7, A_CY - 0.6, 0.06), 0.9, "wood_dark",
                   rotation_z=-math.pi / 2.0, faces=500)
    AI.import_prop("ai_pot", f"{AI_GLB}\\gen_pot.glb",
                   (A_CX - 1.3, A_CY - 0.9, 0.06), 0.35, "metal",
                   faces=300)
    AI.import_prop("ai_sack", f"{AI_GLB}\\gen_sack.glb",
                   (A_CX + 1.9, A_CY - 1.4, 0.06), 0.55, "wood_light",
                   rotation_z=0.6, faces=350)
    # A side table with a generated oil lantern beside the bed.
    S.round_table("ca_table", (A_CX + 1.0, A_CY + 0.7, 0.06),
                  radius=0.4, height=0.62)
    AI.import_prop("ai_lantern", f"{AI_GLB}\\gen_oil_lantern.glb",
                   (A_CX + 1.0, A_CY + 0.7, 0.715), 0.26, "lantern",
                   glow=True, glow_strength=1.0, light_energy=15.0,
                   faces=300)
    # A bullseye lantern by the door outside, and a candle lantern on the
    # mantel: two more warm sources the plain cottage lacked.
    # The generated bullseye carries a long hanging spike; a plain
    # hanging lantern by the door reads cleaner.
    S.lantern("ca_door_lantern", (A_CX + 0.9, A_CY - A_D / 2.0 - 0.12, 1.75),
              energy=12.0)
    AI.import_prop("ai_candle_mantel", f"{AI_GLB}\\gen_candle_lantern_detail.glb",
                   (A_CX - 1.45, A_CY + 0.4, 1.48), 0.22, "lantern",
                   glow=True, glow_strength=1.0, light_energy=12.0, faces=300)


def build_cottage_b():
    """The smaller cottage: hearth, bed frame, table and stools.

    Contents: a plank bed frame with a pillow against the east wall, a
    round table with two stools, a wall shelf with one generated pot, and
    a firewood stack outside. No window light, so the hearth carries it.
    """
    _shell("cb", B_CX, B_CY, B_W, B_D, B_WALL_H, win_offs=(1.2,))
    _gable_roof("cb", B_CX, B_CY, B_W, B_D, B_WALL_H, B_RIDGE)
    _chimney("cb", B_CX - B_W / 2.0 - 0.05, B_CY, B_RIDGE + 0.5)
    _door("cb", B_CX, B_CY, B_D)
    # The east wall segment is narrow: the window fits without shutters.
    _window("cb", "e", B_CX + 1.2, B_CY - B_D / 2.0 + 0.1, 1.4,
            shutters=False)
    _hearth_west("cb", B_CX - B_W / 2.0 + WALL_T, B_CY)
    _firewood("cb", ((B_CX + B_W / 2.0 + 0.4, B_CY - 1.3),
                     (B_CX + B_W / 2.0 + 0.6, B_CY - 1.1),
                     (B_CX + B_W / 2.0 + 0.4, B_CY - 0.9)))
    S.barrel("cb_out_barrel", (B_CX - 1.2, B_CY - B_D / 2.0 - 0.5, -0.1),
             colour="wood_dark")

    # Bed frame with a pillow against the east wall.
    S.box("cb_bed_frame", (B_CX + 1.25, B_CY + 0.75, 0.28),
          (0.9, 1.8, 0.44), "wood_mid")
    S.box("cb_bed_pillow", (B_CX + 1.25, B_CY + 1.45, 0.54),
          (0.5, 0.35, 0.08), "paper")
    # Round table with two stools.
    S.round_table("cb_table", (B_CX + 0.5, B_CY - 0.45, 0.06),
                  radius=0.45, height=0.7)
    S.stool("cb_stool_a", (B_CX + 1.2, B_CY - 0.85, 0.06))
    S.stool("cb_stool_b", (B_CX + 0.2, B_CY + 0.15, 0.06))
    # Wall shelf with one generated pot.
    S.box("cb_shelf", (B_CX + 0.4, B_CY + B_D / 2.0 - 0.25, 1.35),
          (1.5, 0.28, 0.05), "wood_mid")
    AI.import_prop("ai_pot_shelf", f"{AI_GLB}\\gen_pot.glb",
                   (B_CX + 0.4, B_CY + B_D / 2.0 - 0.25, 1.375), 0.3,
                   "metal", faces=250)
    AI.import_prop("ai_candle_shelf", f"{AI_GLB}\\gen_candle_lantern_detail.glb",
                   (B_CX + 0.9, B_CY + B_D / 2.0 - 0.25, 1.375), 0.22,
                   "lantern", glow=True, glow_strength=1.0, light_energy=12.0,
                   faces=300)
    AI.import_prop("ai_tankard_table", f"{AI_GLB}\\gen_tankard_detail.glb",
                   (B_CX + 0.35, B_CY - 0.25, 0.76), 0.12, "wood_dark",
                   faces=250)


def build_all():
    """Build both cottages, without lights or cameras."""
    build_cottage_a()
    build_cottage_b()


def add_lights(scene):
    """Sun plus a dark world, matching the village scene."""
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 1.6
    sun_data.angle = math.radians(4.0)
    sun_data.color = (1.0, 0.95, 0.85)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.location = (-7.0, -9.0, 8.0)
    scene.collection.objects.link(sun)
    _aim(sun, (0.0, 0.0, 2.0))

    world = bpy.data.worlds.new("cottage_world")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.09, 0.09, 0.12, 1.0)
    scene.world = world


def add_cameras(scene):
    """Preview cameras: both cottages from outside and one inside."""
    from mathutils import Vector
    specs = [
        ("cam_cottage_a", (A_CX + 3.5, A_CY - 5.5, 4.0),
         (A_CX, A_CY, 1.2), 28.0),
        ("cam_cottage_a_in", (A_CX + 1.4, A_CY - A_D / 2.0 + 0.3, 1.8),
         (A_CX - 2.0, A_CY + 1.3, 0.5), 22.0),
        ("cam_cottage_b", (B_CX + 5.0, B_CY - 7.5, 4.5),
         (B_CX, B_CY, 1.0), 28.0),
    ]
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
    """Reuse the tavern engine setup."""
    import build_tavern as bt
    return bt.set_engine(scene)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    S.box("ground", (0.0, 0.0, -0.16), (26.0, 26.0, 0.12), "green")
    build_all()
    add_lights(scene)
    set_engine(scene)

    cameras = add_cameras(scene)
    scene.camera = cameras["cam_cottage_a"]

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"saved scene: {BLEND_PATH}")

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"
    for name, cam in cameras.items():
        scene.camera = cam
        scene.render.filepath = os.path.join(RENDER_DIR, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered {name}")
    print("done")


if __name__ == "__main__":
    main()