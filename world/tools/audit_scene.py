"""Audit a world scene for clipping: report intersecting object pairs.

Opens a blend, computes world-space bounding boxes, and reports pairs
whose bounding boxes overlap by more than a threshold on every axis.
Multi-part families (barrel body + rims, window frames, stool parts)
share a base name before the first underscore and are skipped, since
their parts are meant to touch.

Run headless:
  blender.exe --background --python audit_scene.py -- tavern
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = sys.argv[-1] if len(sys.argv) > 1 else "tavern"
ROOT = os.path.dirname(HERE)
BLEND = next(p for p in (os.path.join(HERE, TARGET, f"{TARGET}.blend"),
                          os.path.join(ROOT, TARGET, f"{TARGET}.blend"),
                          os.path.join(ROOT, "out", TARGET, f"{TARGET}.blend"))
              if os.path.exists(p))

DEPTH_MIN = 0.02  # metres of overlap on all axes to count as clipping


def family(name):
    """Base name shared by the parts of one prop."""
    return name.split("_")[0]


def world_bbox(obj):
    coords = [obj.matrix_world @ v.co for v in obj.data.vertices]
    if not coords:
        return None
    xs = [c.x for c in coords]
    ys = [c.y for c in coords]
    zs = [c.z for c in coords]
    return (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    boxes = {}
    for o in meshes:
        bb = world_bbox(o)
        if bb:
            boxes[o.name] = bb

    report = []
    names = sorted(boxes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if family(a) == family(b):
                continue
            ba, bb_ = boxes[a], boxes[b]
            # Overlap depth per axis: positive means the boxes intersect.
            dx = min(ba[3], bb_[3]) - max(ba[0], bb_[0])
            dy = min(ba[4], bb_[4]) - max(ba[1], bb_[1])
            dz = min(ba[5], bb_[5]) - max(ba[2], bb_[2])
            if dx > DEPTH_MIN and dy > DEPTH_MIN and dz > DEPTH_MIN:
                report.append((a, b, dx, dy, dz))

    print(f"audit {TARGET}: {len(meshes)} meshes, {len(report)} overlapping pairs")
    for a, b, dx, dy, dz in sorted(report, key=lambda r: -min(r[2:])):
        print(f"  {a} X {b}: depth {dx:.3f} {dy:.3f} {dz:.3f}")


if __name__ == "__main__":
    main()