"""Render the 3D tag markers alone (no footage) through the solved camera.

Opens the saved scene, turns the compositor off, and renders the check
frames so the markers sit on a transparent background. A follow-up blend
step overlays these on the footage to show camera alignment.
"""

import os
import sys

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

DATA = paths.run_dir("test_footage")
SCENE = os.path.join(DATA, "test_footage_scene.blend")
FRAMES = (1, 45, 75)

bpy.ops.wm.open_mainfile(filepath=SCENE)
scene = bpy.context.scene
scene.render.use_compositing = False
scene.render.use_sequencer = False
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"

for frame in FRAMES:
    scene.frame_set(frame)
    scene.render.filepath = os.path.join(DATA, f"markers_{frame:03d}.png")
    bpy.ops.render.render(write_still=True)
    print(f"rendered markers for frame {frame}")
print("done")