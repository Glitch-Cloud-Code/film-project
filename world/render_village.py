"""Render overview stills with a sun so the layout is readable."""
import math
import os
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.join(HERE, "village", "village_layout.blend")
OUT = os.path.join(HERE, "village", "renders")
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=BLEND)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720

sun_data = bpy.data.lights.new("sun", "SUN")
sun_data.energy = 3.0
sun_data.angle = math.radians(2)
sun = bpy.data.objects.new("sun", sun_data)
scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(50), 0, math.radians(35))

cam_data = bpy.data.cameras.new("overview")
cam = bpy.data.objects.new("overview", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.lens = 35


def place(loc, target):
    from mathutils import Vector
    cam.location = loc
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


place((0, 0, 150), (0, 0, 0))
scene.render.filepath = os.path.join(OUT, "layout_top.png")
bpy.ops.render.render(write_still=True)

place((0, -120, 80), (0, 0, 0))
scene.render.filepath = os.path.join(OUT, "layout_angled.png")
bpy.ops.render.render(write_still=True)
print("renders written")
