"""Build the village scene: tavern and smithy on one ground plane.

Combines the two building modules into a single scene with a shared
grass ground and a dirt path between them, and renders one village wide
shot into world/village/renders/.

Run headless:
  blender.exe --background --python build_world.py
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_tavern as bt
import build_smithy as bs
import osrs_style as S

OUT_DIR = os.path.join(HERE, "village")
RENDER_DIR = os.path.join(OUT_DIR, "renders")
BLEND_PATH = os.path.join(OUT_DIR, "village.blend")


def build_village_path():
    """Dirt path from the tavern door west to the smithy pad."""
    S.box("path_west", (-5.6, -1.0, -0.09), (3.6, 1.2, 0.02), "soil")
    S.box("path_west_turn", (-8.0, 0.2, -0.09), (1.2, 2.6, 0.02), "soil")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    # Ground and tavern.
    bt.build_ground_exterior()
    bt.build_shell()
    bt.build_slab()
    bt.build_roof()
    bt.build_exterior_timber()
    bt.build_outdoor()
    bt.build_ground_floor()
    bt.build_bar()
    bt.build_hall()

    # Smithy on the same ground.
    bs.build_pad()
    bs.build_frame()
    bs.build_roof()
    bs.build_forge()
    bs.build_anvil_area()
    build_village_path()

    bt.add_lights(scene)
    bt.set_engine(scene)

    from mathutils import Vector
    cam_data = bpy.data.cameras.new("cam_village")
    cam_data.lens = 24.0
    cam = bpy.data.objects.new("cam_village", cam_data)
    cam.location = (-8.0, -12.0, 5.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    d = Vector((-4.5, 0.5, 1.6)) - Vector(cam.location)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"

    os.makedirs(RENDER_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"saved scene: {BLEND_PATH}")

    scene.render.filepath = os.path.join(RENDER_DIR, "cam_village.png")
    bpy.ops.render.render(write_still=True)
    print("rendered cam_village")
    print("done")


if __name__ == "__main__":
    main()