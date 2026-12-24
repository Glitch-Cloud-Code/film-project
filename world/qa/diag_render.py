"""Diagnostic close-ups: render named spots from the saved village blend.

    blender.exe --background --python diag_render.py

Writes out/qa/diag/<name>.png for each camera below.
"""
import os
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out", "qa", "diag")
os.makedirs(OUT, exist_ok=True)

SPOTS = {
    # name: (cam location, look-at target)
    "bar": ((1.6, 0.6, 4.7), (-1.2, -2.3, 3.9)),
    "stairs": ((1.7, 0.4, 2.3), (1.7, 2.35, 0.8)),
    "ffhole": ((2.6, -1.2, 4.6), (1.7, 2.2, 2.8)),
    "back": ((0.0, 7.0, 3.2), (0.0, 2.9, 2.6)),
    "corner": ((-6.5, -6.5, 3.0), (-3.9, -2.9, 2.2)),
    "win": ((2.6, -6.5, 4.2), (2.6, -2.9, 4.2)),
    "door": ((0.9, -5.0, 1.7), (0.7, -3.0, 1.0)),
}

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "..", "village", "village.blend"))

scene = bpy.context.scene
for name, (loc, tgt) in SPOTS.items():
    cam_data = bpy.data.cameras.new(f"diag_{name}")
    cam = bpy.data.objects.new(f"diag_{name}", cam_data)
    scene.collection.objects.link(cam)
    cam.location = loc
    direction = Vector(tgt) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.resolution_x = 800
    scene.render.resolution_y = 600
    scene.render.filepath = os.path.join(OUT, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"rendered {name}")