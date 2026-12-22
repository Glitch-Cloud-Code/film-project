"""Temporary probe: render one still per flythrough waypoint.

Run headless: blender.exe --background --python probe_waypoints.py
Writes world/flythrough/probe_XX.png for each waypoint.
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_tavern as bt
import camera_animation as ca


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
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

    scene.render.resolution_x = 640
    scene.render.resolution_y = 360
    scene.render.image_settings.file_format = "PNG"

    cam_data = bpy.data.cameras.new("probe_cam")
    cam_data.lens = ca.LENS_MM
    cam = bpy.data.objects.new("probe_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    out = os.path.join(HERE, "flythrough")
    os.makedirs(out, exist_ok=True)
    for i, (pos, tgt) in enumerate(ca.WAYPOINTS):
        cam.location = pos
        cam.rotation_euler = ca.look_rotation(pos, tgt)
        scene.render.filepath = os.path.join(out, f"probe_{i:02d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"probe {i:02d}")
    print("done")


if __name__ == "__main__":
    main()