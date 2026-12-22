import os
import sys

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

GLB = paths.asset("person.glb")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
arm = bpy.data.objects["Character"]
ad = arm.animation_data
act = ad.action
paths = set()
try:
    for fc in act.fcurves:
        paths.add(fc.data_path)
except AttributeError:
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    paths.add(fc.data_path)
print("F CURVE PATHS:", sorted(paths))
print("NLA TRACKS:", [t.name for t in ad.nla_tracks] if ad else None)
print("MESH HIDE:", [(o.name, o.hide_render, o.hide_viewport) for o in bpy.data.objects if o.type == "MESH"])
