"""QA audit for a world scene: geometry checks + multi-view renders.

Runs inside Blender headless:

    blender.exe --background --python qa_audit.py -- --scene village

Checks (per mesh object):
  floating   bottom above ground level, no support beneath
  sunken     top below ground level (buried)
  degenerate empty mesh, near-zero dimension, validate() had to repair
  nonmanifold open or doubled edges
  clipping   bounding boxes interpenetrating across families
  coplanar   near-parallel faces within a small gap (z-fighting)
Scene checks: dead lights, meshes without material, missing textures,
no camera, objects far outside the village pad.

Known-good exceptions live in ignore.json (per scene, per rule).
Writes report.json and report.md next to the renders, exit code 1 if
any new (non-whitelisted) issue was found.
"""

import argparse
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out", "qa")

GROUND_Z = -0.1       # top of the grass plane
FLOAT_TOL = 0.05      # metres above ground before "floating"
SUNK_TOL = -0.15      # metres below ground before "sunken"
SUPPORT_GAP = 0.06    # support top may sit this far below the bottom
CLIP_MIN = 0.05       # bbox overlap depth that counts as clipping
GAP_MAX = 0.06        # face-to-face miss contact that counts as a gap
CONTACT_TOL = 0.002   # smaller separations count as touching, not gaps
STRUCT = {"wall", "floor", "plinth", "stair", "shelf", "counter",
          "bar", "bench", "step"}   # pieces meant to touch
INFO_RULES = {"clipping"}

# (loc, target, lens) for the render pass. Loc/target are computed from
# the scene bounds in main(); angles and heights are relative.
VIEWS = [
    ("orbit_e", 0.0), ("orbit_n", 90.0), ("orbit_w", 180.0),
    ("orbit_s", 270.0), ("top", None), ("overview", 45.0),
    ("street", 180.0),
]


def load_ignore(scene):
    path = os.path.join(HERE, "ignore.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh).get(scene, {})


def whitelisted(rule, keys, ignore):
    entries = ignore.get(rule, [])
    for entry in entries:
        if "|" in entry:
            pair = tuple(entry.split("|"))
            if tuple(keys) == pair or tuple(reversed(keys)) == pair:
                return True
        elif any(k == entry or k.startswith(entry + "_") for k in keys):
            return True
    return False


def world_bbox(obj):
    mw = obj.matrix_world
    coords = [mw @ v.co for v in obj.data.vertices]
    if not coords:
        return None
    xs = [c.x for c in coords]
    ys = [c.y for c in coords]
    zs = [c.z for c in coords]
    return (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))


def family(name):
    return name.split("_")[0]


def boxes_overlap(a, b):
    """Positive-volume intersection of two bounding boxes, else 0."""
    ox = min(a[3], b[3]) - max(a[0], b[0])
    oy = min(a[4], b[4]) - max(a[1], b[1])
    oz = min(a[5], b[5]) - max(a[2], b[2])
    if ox <= 0 or oy <= 0 or oz <= 0:
        return 0.0
    return ox * oy * oz


def xy_overlap_ratio(a, b):
    """Overlap area of two bboxes in XY, over the smaller footprint."""
    ox = min(a[3], b[3]) - max(a[0], b[0])
    oy = min(a[4], b[4]) - max(a[1], b[1])
    if ox <= 0 or oy <= 0:
        return 0.0
    area_a = (a[3] - a[0]) * (a[4] - a[1])
    area_b = (b[3] - b[0]) * (b[4] - b[1])
    return (ox * oy) / max(min(area_a, area_b), 1e-9)


def face_data(obj):
    """World-space faces as (center, normal, bbox)."""
    mw = obj.matrix_world
    out = []
    for poly in obj.data.polygons:
        n = (mw.to_3x3() @ poly.normal).normalized()
        center = mw @ poly.center
        verts = [mw @ obj.data.vertices[vi].co for vi in poly.vertices]
        xs = [v.x for v in verts]
        ys = [v.y for v in verts]
        zs = [v.z for v in verts]
        out.append((center, n, (min(xs), min(ys), min(zs),
                                max(xs), max(ys), max(zs))))
    return out


def main():
    scene_name = "village"
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", default=scene_name)
    args, _ = parser.parse_known_args(argv)
    scene_name = args.scene

    blend = os.path.join(ROOT, "village", "village.blend")
    if scene_name != "village":
        blend = os.path.join(OUT, scene_name, f"{scene_name}.blend")
    if not os.path.exists(blend):
        print(f"no blend for scene {scene_name!r} at {blend}")
        return 2
    bpy.ops.wm.open_mainfile(filepath=blend)
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue

    meshes = [o for o in scene.objects if o.type == "MESH"]
    boxes = {o.name: world_bbox(o) for o in meshes}
    boxes = {k: v for k, v in boxes.items() if v}

    def axis_sep(a, b):
        return [max(0.0, a[0] - b[3], b[0] - a[3]),
                max(0.0, a[1] - b[4], b[1] - a[4]),
                max(0.0, a[2] - b[5], b[2] - a[5])]

    def touching(a, b):
        nz = [x for x in axis_sep(a, b) if x > 0]
        return len(nz) == 1 and nz[0] <= CONTACT_TOL
    ignore = load_ignore(scene_name)
    issues = []
    info = []  # contacts that are normal in this style; listed, not failed

    def add(rule, keys, detail):
        entry = {"rule": rule, "keys": list(keys), "detail": detail,
                 "whitelisted": whitelisted(rule, keys, ignore)}
        (info if rule in INFO_RULES else issues).append(entry)

    # Floating and sunken. Support counts vertically (something under
    # the bottom) or laterally (something joined at the same height,
    # like a wheel on an axle or a rail between posts).
    for name, bb in sorted(boxes.items()):
        lo, hi = bb[2], bb[5]
        if lo > FLOAT_TOL:
            supported = False
            for other, obb in boxes.items():
                if other == name:
                    continue
                if boxes_overlap(bb, obb) > 0:
                    supported = True
                    break
                if touching(bb, obb):
                    supported = True
                    break
                if xy_overlap_ratio(bb, obb) > 0.2:
                    top = obb[5]
                    if lo - SUPPORT_GAP <= top <= lo + 0.01:
                        supported = True
                        break
            if not supported:
                add("floating", (name,),
                    f"bottom at z={lo:.3f} with no support beneath")
        if hi < SUNK_TOL:
            add("sunken", (name,), f"top at z={hi:.3f}, below ground")

    # Degenerate geometry.
    for obj in meshes:
        bb = boxes.get(obj.name)
        if bb is None:
            add("degenerate", (obj.name,), "no vertices")
            continue
        dims = (bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2])
        if min(dims) < 1e-4:
            add("degenerate", (obj.name,),
                f"near-zero dimension {min(dims):.2e}")
        if not obj.data.polygons:
            add("degenerate", (obj.name,), "no faces")
        elif obj.data.validate(verbose=False):
            add("degenerate", (obj.name,), "mesh.validate() repaired data")

    # Non-manifold edges.
    import bmesh
    for obj in meshes:
        if not obj.data.polygons:
            continue
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bad = sum(1 for e in bm.edges if not e.is_manifold)
        bm.free()
        if bad:
            add("nonmanifold", (obj.name,), f"{bad} non-manifold edges")

    # Clipping between distinct props. The ground plane and paths sit
    # under everything, so they are excluded from pairing.
    names = sorted(boxes)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if family(a) == family(b):
                continue
            if family(a) in ("ground", "path") or family(b) in ("ground", "path"):
                continue
            ba, bb2 = boxes[a], boxes[b]
            dx = min(ba[3], bb2[3]) - max(ba[0], bb2[0])
            dy = min(ba[4], bb2[4]) - max(ba[1], bb2[1])
            dz = min(ba[5], bb2[5]) - max(ba[2], bb2[2])
            if min(dx, dy, dz) > CLIP_MIN:
                add("clipping", (a, b),
                    f"bbox overlap {dx:.3f} x {dy:.3f} x {dz:.3f}")

    # Missed contacts: structural pieces meant to touch but sitting a
    # small gap apart (face-to-face near miss in one axis).
    for i, a in enumerate(names):
        if family(a) not in STRUCT:
            continue
        for b in names[i + 1:]:
            if family(b) not in STRUCT:
                continue
            ba, bb2 = boxes[a], boxes[b]
            sep = [max(0.0, ba[0] - bb2[3], bb2[0] - ba[3]),
                   max(0.0, ba[1] - bb2[4], bb2[1] - ba[4]),
                   max(0.0, ba[2] - bb2[5], bb2[2] - ba[5])]
            if not any(sep):
                continue  # overlapping: the clipping rule covers that
            nz = [x for x in axis_sep(ba, bb2) if x > 0]
            if len(nz) == 1 and CONTACT_TOL < nz[0] <= GAP_MAX:
                add("gap", (a, b), f"bbox gap {nz[0]:.3f}")

    # Coplanar faces (z-fighting candidates).
    copl = []
    faces = {o.name: face_data(o) for o in meshes if o.data.polygons}
    copl_names = sorted(faces)
    for i, a in enumerate(copl_names):
        for b in copl_names[i + 1:]:
            ba, bb2 = boxes.get(a), boxes.get(b)
            if not ba or not bb2:
                continue
            if min(min(ba[3], bb2[3]) - max(ba[0], bb2[0]),
                   min(ba[4], bb2[4]) - max(ba[1], bb2[1]),
                   min(ba[5], bb2[5]) - max(ba[2], bb2[2])) <= 0:
                continue
            for ca, na, bba in faces[a]:
                for cb, nb, bbb in faces[b]:
                    dot = na.dot(nb)
                    if abs(dot) < 0.999 or dot < 0:
                        continue
                    if abs((ca - cb).dot(na)) > 0.002:
                        continue
                    dom = max(range(3), key=lambda k: abs(na[k]))
                    rest = [k for k in range(3) if k != dom]
                    ox = min(bba[rest[0] + 3], bbb[rest[0] + 3]) \
                        - max(bba[rest[0]], bbb[rest[0]])
                    oy = min(bba[rest[1] + 3], bbb[rest[1] + 3]) \
                        - max(bba[rest[1]], bbb[rest[1]])
                    if ox > 0 and oy > 0 and ox * oy >= 0.0004:
                        copl.append((ox * oy, a, b))

    # Scene sanity.
    lights = [o for o in scene.objects if o.type == "LIGHT"]
    if not any(o.type == "CAMERA" for o in scene.objects):
        add("sanity", ("scene",), "no camera in scene")
    for o in lights:
        if o.data.energy <= 0:
            add("sanity", (o.name,), "light with zero energy")
    for o in meshes:
        if not o.data.materials:
            add("sanity", (o.name,), "mesh without material")
        else:
            for mat in o.data.materials:
                if mat and mat.node_tree:
                    for node in mat.node_tree.nodes:
                        img = getattr(node, "image", None)
                        if img and img.source == "FILE" and img.filepath:
                            path = bpy.path.abspath(img.filepath)
                            if not os.path.exists(path):
                                add("sanity", (o.name,),
                                    f"missing texture {img.filepath}")

    # Objects far outside the village pad.
    for name, bb in boxes.items():
        if (max(abs(bb[0]), abs(bb[3])) > 30
                or max(abs(bb[1]), abs(bb[4])) > 30
                or bb[5] > 40 or bb[2] < -10):
            add("stray", (name,), "outside village bounds")

    # Renders.
    lo = [min(bb[i] for bb in boxes.values()) for i in (0, 1, 2)]
    hi = [max(bb[i] for bb in boxes.values()) for i in (0, 1, 2)]
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    rad = max(hi[0] - lo[0], hi[1] - lo[1]) / 2
    cz = (lo[2] + hi[2]) / 2

    cam_data = bpy.data.cameras.new("qa_cam")
    cam_data.lens = 35
    cam = bpy.data.objects.new("qa_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x = 640
    scene.render.resolution_y = 448
    scene.render.image_settings.file_format = "PNG"

    from bpy_extras.object_utils import world_to_camera_view

    issue_keys = sorted({k for it in issues for k in it["keys"]})
    inter_boxes = {}
    for it in issues:
        if it["rule"] != "clipping":
            continue
        a, b = boxes.get(it["keys"][0]), boxes.get(it["keys"][1])
        if not a or not b:
            continue
        lo = (max(a[0], b[0]), max(a[1], b[1]), max(a[2], b[2]))
        hi = (min(a[3], b[3]), min(a[4], b[4]), min(a[5], b[5]))
        if hi[0] > lo[0] and hi[1] > lo[1] and hi[2] > lo[2]:
            inter_boxes["|".join(it["keys"])] = \
                (lo[0], lo[1], lo[2], hi[0], hi[1], hi[2])
    rect_keys = sorted(set(issue_keys) | set(inter_boxes))

    def render(name, loc, target, lens=35):
        cam.location = loc
        d = Vector(target) - Vector(loc)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        path = os.path.join(OUT, "views", f"{name}.png")
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        rects = {}
        for key in rect_keys:
            bb = boxes.get(key) or inter_boxes.get(key)
            if not bb:
                continue
            corners = [Vector((xi, yi, zi))
                       for xi in (bb[0], bb[3])
                       for yi in (bb[1], bb[4])
                       for zi in (bb[2], bb[5])]
            proj = [world_to_camera_view(scene, cam, c) for c in corners]
            if any(p.z <= 0 for p in proj):
                continue  # part of the box behind the camera
            px = [p.x * scene.render.resolution_x for p in proj]
            py = [(1 - p.y) * scene.render.resolution_y for p in proj]
            rects[key] = [min(px), min(py), max(px), max(py)]
        rendered.append({"name": name, "path": path, "rects": rects})
        print(f"rendered {name}")

    rendered = []
    for name, angle in VIEWS:
        if name == "top":
            loc = (cx + 0.01, cy + 0.01, hi[2] + rad * 2 + 8)
            target = (cx, cy, cz)
        elif name == "street":
            loc = (cx, cy - rad * 1.3, 1.7)
            target = (cx, cy, 1.6)
        else:
            a = math.radians(angle)
            loc = (cx + math.cos(a) * (rad * 1.5 + 4),
                   cy + math.sin(a) * (rad * 1.5 + 4),
                   rad * 0.8 + 3)
            target = (cx, cy, cz)
        render(name, loc, target)

    # Interior pass: hide roofs and ridges, then look into each floor.
    for obj in meshes:
        if any(t in obj.name for t in ("roof", "ridge", "ceiling")):
            obj.hide_render = True
    render("dollhouse", (cx + rad * 1.1, cy - rad * 1.1, rad * 1.2 + 6),
           (cx, cy, 1.0))
    scene.view_settings.exposure = 1.0
    floors = [(o.name, boxes[o.name]) for o in meshes
              if "floor" in o.name and boxes.get(o.name)
              and (boxes[o.name][3] - boxes[o.name][0])
              * (boxes[o.name][4] - boxes[o.name][1]) > 4.0]
    for name, bb in sorted(floors):
        top = bb[5]
        render(f"room_{name}", (bb[0] + 0.7, bb[1] + 0.7, top + 1.5),
               (bb[3] - 0.7, bb[4] - 0.7, top + 0.9), lens=24)
        render(f"room_{name}_b", (bb[3] - 0.7, bb[1] + 0.7, top + 1.5),
               (bb[0] + 0.7, bb[4] - 0.7, top + 0.9), lens=24)
    scene.view_settings.exposure = 0.0

    copl.sort(key=lambda t: -t[0])
    report = {
        "scene": scene_name,
        "issues": issues,
        "info": info,
        "views": rendered,
        "counts": {},
        "coplanar_top": [{"a": a, "b": b, "area": round(ar, 4)}
                         for ar, a, b in copl[:20]],
    }
    for rule in sorted({it["rule"] for it in issues}):
        rule_issues = [it for it in issues if it["rule"] == rule]
        report["counts"][rule] = {
            "total": len(rule_issues),
            "new": sum(1 for it in rule_issues if not it["whitelisted"]),
        }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)

    lines = [f"# QA {scene_name}", ""]
    for rule, c in report["counts"].items():
        flag = "OK" if c["new"] == 0 else f"{c['new']} NEW"
        lines.append(f"- {rule}: {c['total']} ({flag})")
    for it in issues:
        if not it["whitelisted"]:
            lines.append(f"  NEW {it['rule']}: {' x '.join(it['keys'])} "
                         f"- {it['detail']}")
    lines.append(f"- contacts (info): {len(info)}")
    for it in info[:10]:
        lines.append(f"    {it['rule']}: {' x '.join(it['keys'])} "
                     f"- {it['detail']}")
    lines.append(f"- coplanar pairs (info): {len(copl)}, top:")
    for ar, a, b in copl[:8]:
        lines.append(f"    {a} x {b}: {ar:.4f} m^2")
    with open(os.path.join(OUT, "report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[:12]))

    new = sum(1 for it in issues if not it["whitelisted"])
    return 1 if new else 0


OUT = os.path.join(ROOT, "out", "qa")

if __name__ == "__main__":
    sys.exit(main())