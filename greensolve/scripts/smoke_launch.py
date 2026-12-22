import os

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FOOTAGE = os.path.join(ROOT, "data", "demo", "footage.mp4")

props = bpy.context.scene.filmkit
props.footage = FOOTAGE
bpy.ops.filmkit.launch_corridorkey()
print("STATUS:", props.status)
print("KEYED:", props.keyed)