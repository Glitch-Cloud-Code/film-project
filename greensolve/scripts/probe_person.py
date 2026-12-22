import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

GLB = paths.asset("person.glb")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
for o in bpy.data.objects:
    parent = o.parent.name if o.parent else None
    print(f"OBJ {o.name!r} type={o.type} parent={parent} loc={tuple(round(v,3) for v in o.location)} scale={tuple(round(v,4) for v in o.scale)} dim={tuple(round(v,3) for v in o.dimensions)}")
    if o.type == "MESH":
        lo, hi = 1e9, -1e9
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = min(lo, w.z); hi = max(hi, w.z)
        print(f"   world z {lo:.3f}..{hi:.3f} verts={len(o.data.vertices)}")
    if o.type == "ARMATURE":
        ad = o.animation_data
        if ad is not None and ad.action is not None:
            print(f"   action={ad.action.name!r} slots={len(ad.action.slots)}")
        print(f"   bones={[b.name for b in o.data.bones][:25]}")
