"""Render the tavern at night: dark sun, warm interior.

Rebuilds the tavern, then swaps the lighting to night: a dim blue sun,
window fills off, stronger hearth and lantern glow. Renders three stills
(exterior, bar, hall) into world/tavern/renders/ with a night_ prefix.

Run headless:
  blender.exe --background --python render_night.py
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_tavern as bt
import osrs_style as S

RENDER_DIR = os.path.join(HERE, "tavern", "renders")

NIGHT_SUN = (0.55, 0.65, 1.0)
NIGHT_BG = (0.02, 0.02, 0.05)


def night_lights():
    for obj in bpy.data.objects:
        if obj.type != "LIGHT":
            continue
        if obj.name.startswith("sun"):
            obj.data.energy = 0.25
            obj.data.color = NIGHT_SUN
        elif obj.name.startswith("window_light"):
            obj.data.energy = 0.0
        elif obj.name == "hall_fill":
            obj.data.energy = 110.0
        elif obj.name == "hearth_light":
            obj.data.energy = 260.0
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type != "EMISSION":
                continue
            if mat.name.startswith("lantern_glow"):
                node.inputs["Strength"].default_value = 8.0
            elif mat.name.startswith("fire_glow"):
                node.inputs["Strength"].default_value = 4.0
    world = bpy.context.scene.world
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (*NIGHT_BG, 1.0)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    bt.build_shell()
    bt.build_slab()
    bt.build_roof()
    bt.build_exterior_timber()
    bt.build_outdoor()
    bt.build_ground_exterior()
    bt.build_ground_floor()
    bt.build_bar()
    bt.build_hall()
    bt.add_lights(scene)
    bt.set_engine(scene)
    night_lights()

    cameras = bt.add_cameras(scene)
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"

    os.makedirs(RENDER_DIR, exist_ok=True)
    for name in ("cam_exterior", "cam_bar", "cam_hall"):
        scene.camera = cameras[name]
        scene.render.filepath = os.path.join(RENDER_DIR, f"night_{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered night_{name}")
    print("done")


if __name__ == "__main__":
    main()