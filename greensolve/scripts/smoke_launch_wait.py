import os
import time

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

props = bpy.context.scene.filmkit
props.footage = os.path.join(ROOT, "data", "demo", "footage.mp4")
bpy.ops.filmkit.launch_corridorkey()
print("STATUS:", props.status)

deadline = time.time() + 300
frames = None
while time.time() < deadline:
    out = props.keyed
    if os.path.isdir(out):
        for name in sorted(os.listdir(out), reverse=True):
            full = os.path.join(out, name)
            if os.path.isdir(full):
                found = [f for f in os.listdir(full)
                         if f.lower().endswith((".exr", ".png"))]
                if found:
                    frames = os.path.join(full, sorted(found)[0])
                    break
    if frames:
        break
    time.sleep(2)
print("FRAMES:", frames)

if frames:
    bpy.ops.filmkit.add_keyed()
    print("ADD STATUS:", props.status)
    print("OBJECTS:", sorted(o.name for o in bpy.data.objects))