"""Build an OSRS-style smithy west of the tavern.

An open-front shed on a stone pad: four posts, a back wall, a sloped
roof, a forge with fire glow and a bellows, an anvil on a stump and a
quench barrel. Low-poly, flat shaded, plain colours (osrs_style.py).

Run headless:
  blender.exe --background --python build_smithy.py

Writes two preview stills into world/smithy/renders/.
"""

import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import osrs_style as S

OUT_DIR = os.path.join(HERE, "out", "smithy")
RENDER_DIR = os.path.join(OUT_DIR, "renders")

# Smithy footprint, metres, Z up: x -10.8..-7.2, y 0.6..3.4.
CX, CY = -9.0, 2.0


def build_pad():
    S.box("smithy_pad", (CX, CY, -0.04), (4.4, 3.4, 0.12), "stone")


def build_frame():
    posts = ((-10.8, 0.6), (-7.2, 0.6), (-10.8, 3.4), (-7.2, 3.4))
    for i, (x, y) in enumerate(posts):
        S.box(f"smithy_post_{i}", (x, y, 1.25), (0.16, 0.16, 2.4), "wood_dark")
    # Back wall and west wall; the east and front sides stay open.
    # Heights stay below the roof underside so nothing pokes through.
    S.box("smithy_back_wall", (CX, 3.4, 1.5), (3.6, 0.18, 2.9), "stone_dark")
    S.box("smithy_west_wall", (-10.8, CY, 1.25), (0.18, 2.8, 2.4), "plaster")
    # Plates between posts for the Tudor look.
    S.box("smithy_front_band", (CX, 0.6, 2.38), (3.6, 0.12, 0.16), "wood_dark")
    S.box("smithy_west_band", (-10.8, CY, 2.38), (0.12, 2.8, 0.16), "wood_dark")


def build_roof():
    """Single-slope shed roof, low at the open front, high at the back."""
    angle = math.atan2(0.5, 3.0)
    S.box("smithy_roof", (CX, CY, 2.75), (4.2, 3.3, 0.1), "roof",
          rotation=(angle, 0.0, 0.0))
    S.box("smithy_roof_beam", (CX, 3.3, 3.02), (4.2, 0.14, 0.16), "wood_dark")


def build_forge():
    """Forge against the back wall with fire glow and a bellows."""
    S.box("smithy_forge", (-8.2, 2.8, 0.495), (1.5, 1.0, 0.95), "stone_dark")
    # Stone rim around a recessed fire pit, so the glow sits in a hole.
    for k, dy in enumerate((0.425, -0.425)):
        S.box(f"smithy_forge_rim_y{k}", (-8.2, 2.8 + dy, 1.01),
              (1.6, 0.25, 0.08), "stone")
    for k, dx in enumerate((0.625, -0.625)):
        S.box(f"smithy_forge_rim_x{k}", (-8.2 + dx, 2.8, 1.01),
              (0.35, 0.6, 0.08), "stone")
    S.box("smithy_forge_fire", (-8.2, 2.8, 0.99), (0.9, 0.6, 0.06), "fire",
          glow=True, glow_strength=2.0)
    # Bellows at the forge side, rod toward the fire.
    S.box("smithy_bellows", (-7.1, 2.8, 0.9), (0.6, 0.42, 0.42), "wood_mid")
    S.cylinder("smithy_bellows_rod", (-7.62, 2.8, 1.0), 0.03, 0.45, "metal",
               rotation=(0.0, math.pi / 2, 0.0), vertices=6)
    light_data = bpy.data.lights.new("smithy_forge_light", "POINT")
    light_data.energy = 35.0
    light_data.color = (1.0, 0.45, 0.15)
    light_data.shadow_soft_size = 0.12
    light = bpy.data.objects.new("smithy_forge_light", light_data)
    light.location = (-8.2, 2.8, 1.15)
    bpy.context.collection.objects.link(light)


def build_anvil_area():
    """Anvil on a stump with a quench barrel beside it."""
    S.cylinder("smithy_stump", (-9.3, 1.5, 0.27), 0.24, 0.5, "wood_dark",
               vertices=8)
    S.box("smithy_anvil_base", (-9.3, 1.5, 0.60), (0.3, 0.26, 0.16), "metal")
    S.box("smithy_anvil_top", (-9.3, 1.5, 0.74), (0.55, 0.22, 0.12), "metal")
    S.cylinder("smithy_quench", (-10.0, 1.5, 0.32), 0.34, 0.6, "wood_dark",
               vertices=8)
    # Tool rack on the back wall: two shafts and blades.
    for k, x in enumerate((-9.9, -9.5)):
        S.box(f"smithy_tool_shaft_{k}", (x, 3.30, 1.5), (0.05, 0.05, 1.1),
              "wood_mid")
        S.box(f"smithy_tool_head_{k}", (x, 3.30, 2.05), (0.16, 0.06, 0.22),
              "metal")


def add_lights(scene):
    import build_tavern as bt
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 1.6
    sun_data.angle = math.radians(4.0)
    sun_data.color = (1.0, 0.95, 0.85)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.location = (-7.0, -9.0, 8.0)
    scene.collection.objects.link(sun)
    bt.aim(sun, (0.0, 0.0, 2.0))

    world = bpy.data.worlds.new("smithy_world")
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.09, 0.09, 0.12, 1.0)
    scene.world = world


def add_cameras(scene):
    from mathutils import Vector
    specs = [
        ("cam_smithy", (-4.6, -3.2, 2.4), (CX, CY, 1.2), 28.0),
        ("cam_forge", (-6.4, 0.7, 1.7), (-8.2, 2.6, 0.9), 30.0),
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


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    S.box("ground", (0.0, 0.0, -0.16), (26.0, 26.0, 0.12), "green")
    build_pad()
    build_frame()
    build_roof()
    build_forge()
    build_anvil_area()
    add_lights(scene)

    import build_tavern as bt
    bt.set_engine(scene)

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"

    cameras = add_cameras(scene)
    os.makedirs(RENDER_DIR, exist_ok=True)
    for name, cam in cameras.items():
        scene.camera = cam
        scene.render.filepath = os.path.join(RENDER_DIR, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered {name}")
    print("done")


if __name__ == "__main__":
    main()