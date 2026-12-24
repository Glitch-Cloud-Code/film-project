"""Check renders: cart close-up and tavern hall windows from inside."""
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import build_tavern as bt

bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "village", "village.blend"))
bt.set_engine(bpy.context.scene)
scene = bpy.context.scene

cam = bpy.data.objects.get("check_cam")
if cam is None:
    data = bpy.data.cameras.new("check_cam")
    cam = bpy.data.objects.new("check_cam", data)
    bpy.context.collection.objects.link(cam)


def aim(target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


scene.render.resolution_x = 800
scene.render.resolution_y = 600
out = os.path.join(ROOT, "out", "checks")
os.makedirs(out, exist_ok=True)

cam.location = (8.5, -3.5, 2.2)
aim((5.6, -0.5, 0.6))
scene.camera = cam
scene.render.filepath = os.path.join(out, "chk_cart.png")
bpy.ops.render.render(write_still=True)

cam.location = (0.0, 1.5, 4.0)
aim((2.6, -2.9, 4.2))
scene.render.filepath = os.path.join(out, "chk_hall_win.png")
bpy.ops.render.render(write_still=True)
print("done")