"""Where the heads of the villagers and animals are in a finished shot.

blender -b --factory-startup --python post/chat/npc_heads.py -- SHOT.blend FIRST LAST OUT.json [SETUP.py]

Only reads the .blend, never saves it. FIRST and LAST are the Blender frames of
the finished film. Every second frame is worked out, the rest is in between.
"""
import json
import sys

import bpy
from mathutils import Vector

blend, first, last, out, *setup = sys.argv[sys.argv.index("--") + 1:]
first, last = int(first), int(last)
bpy.ops.wm.open_mainfile(filepath=blend)
for path in setup:
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"))
scene = bpy.context.scene
W, H = scene.render.resolution_x, scene.render.resolution_y
sets = [s for s in (scene, scene.background_set) if s]
people = []
for body in [o for s in sets for o in s.objects]:
    rig = body.parent
    if body.type != "MESH" or not body.name.endswith("_body") or not rig or rig.type != "ARMATURE":
        continue
    group = body.vertex_groups.get("head")
    if not group or body.hide_render:
        continue
    own = [v.index for v in body.data.vertices
           if any(g.group == group.index and g.weight > .5 for g in v.groups)]
    if own:
        people.append((rig.name, body, own, {}))



village = scene.background_set or scene
village.view_layers[0].update()
solid = village.view_layers[0].depsgraph      # houses stand still, so once is enough


def seen_from(eye, mid):
    """Is no part of the village in the way? People and animals do not count."""
    way = (mid - eye).normalized()
    start, left = eye, (mid - eye).length - .6
    for _ in range(12):
        if left <= 0:
            return True
        hit, place, _n, _i, thing, _m = village.ray_cast(solid, start, way, distance=left)
        if not hit:
            return True
        if not thing.name.startswith("FK_") and not thing.name.endswith("_body"):
            return False
        left -= (place - start).length + .01
        start = place + way * .01
    return True


frames = sorted(set(range(first, last + 1, 2)) | {last})
for f in frames:
    scene.frame_set(f)
    deps = bpy.context.evaluated_depsgraph_get()
    cam = scene.camera.evaluated_get(deps)
    view = cam.matrix_world.inverted()
    lens = cam.calc_matrix_camera(deps, x=W, y=H)
    eye = cam.matrix_world.translation
    for name, body, own, path in people:
        ob = body.evaluated_get(deps)
        world = ob.matrix_world
        rough = view @ world @ Vector(ob.bound_box[0])
        if rough.z > 5 or rough.z < -70:
            continue
        pts = [world @ ob.data.vertices[i].co for i in own]
        seen = [lens @ (view @ p).to_4d() for p in pts]
        if min(p.w for p in seen) < .2:
            continue
        xs = [(p.x / p.w + 1) / 2 * W for p in seen]
        ys = [(1 - p.y / p.w) / 2 * H for p in seen]
        size = max(ys) - min(ys)
        x, y = (min(xs) + max(xs)) / 2, min(ys)
        if not -200 < x < W + 200 or not -300 < y < H:
            continue
        mid = sum(pts, Vector()) / len(pts)
        path[f - first] = [round(x, 1), round(y, 1), round(size, 1), int(size > 14 and seen_from(eye, mid))]
found = {name: path for name, _, _, path in people if path}
json.dump(found, open(out, "w"))
print("NPC", blend, {n: (len(p), min(p), max(p), max(v[2] for v in p.values()),
                          round(sum(v[3] for v in p.values()) / len(p), 2)) for n, p in found.items()})
