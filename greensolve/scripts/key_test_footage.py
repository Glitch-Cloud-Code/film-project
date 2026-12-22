"""Key test_footage.mp4 with CorridorKey and wait for the render.

Imports the CorridorKey extension directly (no panel needed), wires the
clip through its node, starts the render, and waits until the keyed
sequence is complete. Writes under corridorkey_out in the newest run
folder under data/test_footage.

Run headless:
  blender.exe --background --python scripts/key_test_footage.py
"""

import importlib
import os
import re
import sys
import time

import bpy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

DATA = paths.run_dir("test_footage")
FOOTAGE = os.path.join(DATA, "test_footage.mp4")
OUT = os.path.join(DATA, "corridorkey_out")
N_FRAMES = 90


def _corridorkey_modules():
    for package in ("bl_ext.user_default.corridorkey", "corridorkey"):
        try:
            node_mod = importlib.import_module(package + ".node")
            ops_mod = importlib.import_module(package + ".operators")
            return node_mod, ops_mod
        except Exception:
            continue
    return None, None


def _newest_render_folder(root):
    """Return the highest-numbered Render folder under root."""
    renders = []
    for name in os.listdir(root):
        full = os.path.join(root, name)
        match = re.fullmatch(r"Render (\d+)", name)
        if match and os.path.isdir(full):
            renders.append((int(match.group(1)), full))
    return max(renders)[1] if renders else root


def count_rendered(folder):
    """Count keyed frames in the newest CorridorKey render folder.

    Only the newest folder counts, so a re-run cannot be satisfied by an
    earlier complete render.
    """
    if not os.path.isdir(folder):
        return 0
    newest = _newest_render_folder(folder)
    return len([f for f in os.listdir(newest) if f.lower().endswith(".exr")])


def main():
    node_mod, ops_mod = _corridorkey_modules()
    if node_mod is None:
        print("corridorkey extension not importable")
        return 1

    scene = bpy.context.scene
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = N_FRAMES

    tree = getattr(scene, "compositing_node_group", None)
    if tree is None:
        tree = bpy.data.node_groups.new("Compositor NodeTree",
                                        "CompositorNodeTree")
        if hasattr(scene, "compositing_node_group"):
            scene.compositing_node_group = tree
        else:
            scene.node_tree = tree

    node = node_mod.add_corridorkey_node(tree)
    clip = bpy.data.movieclips.load(FOOTAGE, check_existing=True)
    source = tree.nodes.new("CompositorNodeMovieClip")
    source.clip = clip
    tree.links.new(source.outputs[0], node.inputs[0])

    os.makedirs(OUT, exist_ok=True)
    state = node_mod.settings(node)
    state.render_folder = OUT

    started = ops_mod.start_render(node, scene)
    print("start_render:", started)
    if not started:
        return 1

    deadline = time.time() + 1800
    while time.time() < deadline:
        n = count_rendered(OUT)
        if n >= N_FRAMES:
            print(f"keyed {n} frames into {OUT}")
            return 0
        time.sleep(3)
    print(f"timeout with {count_rendered(OUT)} of {N_FRAMES} frames")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())