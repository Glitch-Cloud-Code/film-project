"""Find coplanar face pairs (z-fighting candidates) in a world scene.

For every pair of meshes whose world bounding boxes interpenetrate,
compare face pairs: normals nearly parallel, planes within a small
distance, and 2D footprints overlapping. Reports each pair with the
overlap area so the worst flicker sources come first.

Run headless:
  blender.exe --background --python coplanar_scan.py -- village
"""

import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = sys.argv[-1] if len(sys.argv) > 1 else "village"
ROOT = os.path.dirname(HERE)
BLEND = next(p for p in (os.path.join(HERE, TARGET, f"{TARGET}.blend"),
                          os.path.join(ROOT, TARGET, f"{TARGET}.blend"),
                          os.path.join(ROOT, "out", TARGET, f"{TARGET}.blend"))
              if os.path.exists(p))

PLANE_TOL = 0.002     # metres: faces closer than this count as coplanar
DOT_MIN = 0.999       # normals must be nearly parallel (same or opposite)
AREA_MIN = 0.0004     # m^2 of footprint overlap to report


def mesh_faces(obj):
    """World-space faces as (center, normal, footprint axes/extent)."""
    mw = obj.matrix_world
    out = []
    for poly in obj.data.polygons:
        n = (mw.to_3x3() @ poly.normal).normalized()
        center = mw @ poly.center
        verts = [mw @ obj.data.vertices[vi].co for vi in poly.vertices]
        xs = [v.x for v in verts]
        ys = [v.y for v in verts]
        zs = [v.z for v in verts]
        bb = (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))
        out.append((center, n, bb, len(verts)))
    return out


def footprint_overlap(a, b, n):
    """2D overlap of two face bounding boxes projected perpendicular to n."""
    dominant = max(range(3), key=lambda i: abs(n[i]))
    rest = [i for i in range(3) if i != dominant]
    ox = min(a[rest[0] + 3], b[rest[0] + 3]) - max(a[rest[0]], b[rest[0]])
    oy = min(a[rest[1] + 3], b[rest[1] + 3]) - max(a[rest[1]], b[rest[1]])
    if ox <= 0 or oy <= 0:
        return 0.0
    return ox * oy


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    data = {}
    for o in meshes:
        faces = mesh_faces(o)
        if faces:
            coords = [o.matrix_world @ vert.co for vert in o.data.vertices]
            xs = [v.x for v in coords]
            ys = [v.y for v in coords]
            zs = [v.z for v in coords]
            mat = o.data.materials[0].name if o.data.materials else "-"
            data[o.name] = (faces, (min(xs), min(ys), min(zs),
                                    max(xs), max(ys), max(zs)), mat)

    names = sorted(data)
    hits = []
    for i, a in enumerate(names):
        fa, ba, ma = data[a]
        for b in names[i + 1:]:
            fb, bb, mb = data[b]
            # Bounding boxes must interpenetrate at all.
            dx = min(ba[3], bb[3]) - max(ba[0], bb[0])
            dy = min(ba[4], bb[4]) - max(ba[1], bb[1])
            dz = min(ba[5], bb[5]) - max(ba[2], bb[2])
            if dx <= 0 or dy <= 0 or dz <= 0:
                continue
            for ca, na, bba, va in fa:
                for cb, nb, bbb, vb in fb:
                    dot = na.dot(nb)
                    if abs(dot) < DOT_MIN:
                        continue
                    if dot < 0:
                        # Opposite-facing coplanar faces are hidden seams.
                        continue
                    # Plane distance between the two faces.
                    d = abs((ca - cb).dot(na))
                    if d > PLANE_TOL:
                        continue
                    area = footprint_overlap(bba, bbb, na)
                    if area >= AREA_MIN:
                        hits.append((area, a, ma, b, mb, d))
    hits.sort(key=lambda h: -h[0])
    print(f"coplanar scan {TARGET}: {len(hits)} coplanar face pairs")
    for area, a, ma, b, mb, d in hits[:80]:
        print(f"  {a}[{ma}] X {b}[{mb}]: area {area:.4f} m^2, gap {d:.5f}")


if __name__ == "__main__":
    main()