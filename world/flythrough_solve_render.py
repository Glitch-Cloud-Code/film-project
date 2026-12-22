"""Render tavern frames along the flythrough path for a solver test.

The camera follows the flythrough waypoints from camera_animation.py.
First-floor tag plates come from marker_test_render; two extra ground-
floor tags (21 on the right wall, 22 on the back wall) are added so the
walk past the hearth and the stair also has tags in view. Writes frames,
gt.json (camera centres and targets, millimetres) and layout.json (tag
corners, millimetres) into world/flythroughtest/.

Run headless:
  blender.exe --background --python flythrough_solve_render.py
"""

import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_tavern as bt
import osrs_style as S
import camera_animation as ca
import marker_test_render as mr

OUT_DIR = os.path.join(HERE, "flythroughtest")
FRAMES_DIR = os.path.join(OUT_DIR, "frames")

N_FRAMES = 20
WIDTH = 960
HEIGHT = 540

# Ground-floor tags for the walk portion of the path. Right wall faces
# -X into the room, back wall faces -Y. Tag 22 sits above the stair
# steps so no step crosses the plate.
GROUND_TAGS = {
    21: ((3.78, -1.5, 1.5), "-X"),
    22: ((1.5, 2.78, 2.0), "-Y"),
}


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

    mr.TAGS.update(GROUND_TAGS)
    mr.place_tags()
    layout = mr.layout_corners(mr.TAG_SIDE_M / 2.0)

    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.image_settings.file_format = "PNG"

    cam_data = bpy.data.cameras.new("cam_flysolve")
    cam_data.lens = mr.FOCAL_MM
    cam = bpy.data.objects.new("cam_flysolve", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    os.makedirs(FRAMES_DIR, exist_ok=True)
    poses = []
    for i in range(N_FRAMES):
        t = i / (N_FRAMES - 1.0)
        pos, tgt = ca.sample_pose(t)
        cam.location = pos
        cam.rotation_euler = ca.look_rotation(pos, tgt)
        scene.render.filepath = os.path.join(FRAMES_DIR, f"frame_{i:03d}.png")
        bpy.ops.render.render(write_still=True)
        poses.append({
            "center_mm": [v * 1000.0 for v in pos],
            "target_mm": [v * 1000.0 for v in tgt],
        })
        print(f"rendered frame {i}")

    with open(os.path.join(OUT_DIR, "gt.json"), "w") as handle:
        json.dump(poses, handle, indent=1)
    with open(os.path.join(OUT_DIR, "layout.json"), "w") as handle:
        json.dump({str(k): v for k, v in layout.items()}, handle, indent=1)
    print("wrote gt.json and layout.json")
    print("done")


if __name__ == "__main__":
    main()