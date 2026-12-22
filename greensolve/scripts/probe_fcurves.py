"""Dump the solved camera's animation channels from the saved scene.

Opens test_footage_scene.blend headless and prints every F-curve on the
camera object: data path, array index, and the first and last keys. This
shows whether the rotation channels are keyed and with which values.
"""

import os
import sys

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

DATA = paths.run_dir("test_footage")
SCENE = os.path.join(DATA, "test_footage_scene.blend")

bpy.ops.wm.open_mainfile(filepath=SCENE)
scene = bpy.context.scene
cam = scene.camera
print("camera:", cam.name, "rotation_mode:", cam.rotation_mode)

anim = cam.animation_data
print("has animation_data:", anim is not None)
if anim is None:
    raise SystemExit
action = anim.action
print("action:", action.name if action else None)
if action is None:
    raise SystemExit

n_curves = 0
for layer in action.layers:
    for strip in layer.strips:
        for bag in strip.channelbags:
            for curve in bag.fcurves:
                n_curves += 1
                pts = curve.keyframe_points
                first = pts[0].co
                last = pts[-1].co
                print(f"curve {curve.data_path}[{curve.array_index}] "
                      f"n_keys={len(pts)} first=({first[0]:.0f},{first[1]:.4f}) "
                      f"last=({last[0]:.0f},{last[1]:.4f})")
print(f"total curves: {n_curves}")
print("done")