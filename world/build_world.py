"""Build the village scene: tavern, smithy and two cottages on one
ground plane.

Combines the two building modules into a single scene with a shared
grass ground and a dirt path from the tavern's west wall to the smithy
pad, and renders one village wide shot into world/village/renders/.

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
import build_cottage as bc
import osrs_style as S

OUT_DIR = os.path.join(HERE, "village")
RENDER_DIR = os.path.join(OUT_DIR, "renders")
BLEND_PATH = os.path.join(OUT_DIR, "village.blend")


def build_village_path():
    """Dirt path from the tavern's west wall to the smithy pad."""
    S.box("path_west", (-5.7, -1.0, -0.09), (3.4, 1.2, 0.02), "soil")
    S.box("path_west_turn", (-8.0, 0.2, -0.09), (1.2, 2.6, 0.02), "soil")
    # A signpost at the path junction points both ways.
    S.box("sign_post", (-6.2, -1.9, 0.55), (0.08, 0.08, 1.3), "wood_dark")
    S.box("sign_board_tavern", (-6.2, -1.9, 1.05), (0.62, 0.06, 0.18),
          "wood_light")
    S.box("sign_board_smithy", (-6.2, -1.9, 0.8), (0.62, 0.06, 0.18),
          "wood_light", rotation=(0.0, 0.0, 0.5))
    # Stubs reaching the two cottage doors. The east stub starts clear
    # of the stacked crates at (5.0, 2.6) and (5.7, 2.6).
    S.box("path_cottage_a", (7.65, 2.9, -0.09), (3.1, 1.0, 0.02), "soil")
    S.box("path_cottage_b", (-9.0, 4.05, -0.09), (1.0, 1.1, 0.02), "soil")


def build_scene():
    """Build the village scene: tavern, smithy, cottages and path."""
    bt.build_all()
    bs.build_pad()
    bs.build_frame()
    bs.build_roof()
    bs.build_forge()
    bs.build_anvil_area()
    bc.build_all()
    build_village_path()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    build_scene()

    bt.add_lights(scene)
    bt.set_engine(scene)

    cam_data = bpy.data.cameras.new("cam_village")
    cam_data.lens = 24.0
    cam = bpy.data.objects.new("cam_village", cam_data)
    cam.location = (-8.0, -12.0, 5.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    bt.aim(cam, (-4.5, 0.5, 1.6))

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

    # A high overview of the whole village: tavern, smithy and cottages.
    cam_data = bpy.data.cameras.new("cam_cottages")
    cam_data.lens = 18.0
    cam = bpy.data.objects.new("cam_cottages", cam_data)
    cam.location = (13.0, -14.0, 12.0)
    scene.collection.objects.link(cam)
    bt.aim(cam, (-3.0, 3.5, 0.5))
    scene.camera = cam
    scene.render.filepath = os.path.join(RENDER_DIR, "cam_cottages.png")
    bpy.ops.render.render(write_still=True)
    print("rendered cam_cottages")
    print("done")


if __name__ == "__main__":
    main()