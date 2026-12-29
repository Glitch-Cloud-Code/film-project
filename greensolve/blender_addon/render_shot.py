"""Render a saved shot in the background, with a bar in every open Film Kit.

blender -b --factory-startup --python render_shot.py -- SHOT.blend OUTFOLDER
    FRAMES NAME [SETUP.py]

FRAMES is 1-557 or 1,60,200. Pictures become OUTFOLDER/f_0001.png and so on;
frames that are already there are skipped. Two halves with the same NAME can
run side by side and show as one bar. Render a copy of the .blend if somebody
still works in it. SETUP.py runs after the file is opened, for changes that
a .blend cannot keep, such as hiding things of the linked village.
"""

import os
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filmkit                                                  # noqa: E402
from filmkit import progress                                    # noqa: E402

blend, out, frames, name, *setup = sys.argv[sys.argv.index("--") + 1:]
if "-" in frames:
    first, last = map(int, frames.split("-"))
    frames = range(first, last + 1)
else:
    frames = [int(v) for v in frames.split(",")]
filmkit.register()
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
scene = bpy.context.scene
if bpy.data.objects.get("FK_Spot"):
    bpy.ops.filmkit.refresh()
for path in setup:
    with open(path, encoding="utf-8") as file:
        exec(compile(file.read(), path, "exec"))
r = scene.render
r.use_sequencer = False
r.image_settings.media_type = "IMAGE"
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
path = os.path.join(os.path.abspath(out), "f_{:04d}.png")
todo = [f for f in frames if not os.path.exists(path.format(f))]
progress.begin(name, len(todo))
state = "stopped"
try:
    for f in todo:
        scene.frame_set(f)
        r.filepath = path.format(f)
        bpy.ops.render.render(write_still=True)
        progress.step()
    state = "done"
finally:
    progress.end(state)
print("RENDERED", len(todo), "frames", state)
