import os

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEMO = os.path.join(ROOT, "data", "demo")

props = bpy.context.scene.filmkit
props.footage = os.path.join(DEMO, "footage.mp4")
bpy.ops.filmkit.import_footage()
print("OBJ", sorted(o.name for o in bpy.data.objects))
props.keyed = os.path.join(DEMO, "final_015.png")
bpy.ops.filmkit.add_keyed()
print("OBJ2", sorted(o.name for o in bpy.data.objects))
bpy.ops.filmkit.launch_corridorkey()
print("STATUS", props.status)