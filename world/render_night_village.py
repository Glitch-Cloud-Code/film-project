"""Render the village at night: tavern and smithy under a dim blue sun.

Builds the combined village scene, applies the night lighting from
render_night, and renders one wide shot into world/village/renders/ with
a night_ prefix.

Run headless:
  blender.exe --background --python render_night_village.py
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_tavern as bt
import build_smithy as bs
import build_world as bw
import render_night as rn
import osrs_style as S

RENDER_DIR = os.path.join(HERE, "village", "renders")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    bt.build_all()
    bs.build_pad()
    bs.build_frame()
    bs.build_roof()
    bs.build_forge()
    bs.build_anvil_area()
    bw.build_village_path()
    bt.add_lights(scene)
    bt.set_engine(scene)
    rn.night_lights()

    cam_data = bpy.data.cameras.new("cam_village_night")
    cam_data.lens = 24.0
    cam = bpy.data.objects.new("cam_village_night", cam_data)
    cam.location = (-8.0, -12.0, 5.0)
    scene.collection.objects.link(cam)
    scene.camera = cam
    bt.aim(cam, (-4.5, 0.5, 1.6))

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"

    os.makedirs(RENDER_DIR, exist_ok=True)
    scene.render.filepath = os.path.join(RENDER_DIR, "night_cam_village.png")
    bpy.ops.render.render(write_still=True)
    print("rendered night_cam_village")
    print("done")


if __name__ == "__main__":
    main()