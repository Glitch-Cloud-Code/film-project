# Manual bed colouring with a fine brush: per-face region selection using
# position AND surface-normal constraints, so bedding stays on top-facing
# surfaces and region boundaries follow the geometry instead of cutting sides.

import bpy
import math
import os
import numpy as np
from mathutils import Vector

SRC = r"X:\film-project\world\ai_assets"
OUT_GLB = os.path.join(SRC, "textured")
OUT_TEX = os.path.join(SRC, "textures")


def _s2l(c):
    def f(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]))


WOOD = (0.40, 0.28, 0.16)
SHEET = (0.93, 0.91, 0.87)
BLANKET = (0.44, 0.46, 0.15)
PILLOW = (0.88, 0.85, 0.74)


def region_of(nx, ny, nz, x, y, z):
    """Return region index for one face. Straight y-plane boundaries on top."""
    if y > 0.78 and z > 0.30:
        return 0                         # headboard + posts (wood)
    if z < 0.35:
        return 0                         # base box + legs (wood)
    if nz > 0.4:                         # top (upward) surface only
        if y > 0.55 and z > 0.50:
            return 1                     # pillow (cream), raised bulge
        if y < 0.15 and z > 0.45:
            return 3                     # blanket (olive), straight top slab
        return 2                         # sheet band (white)
    return 2                             # sides read as sheets


def assign(o):
    polys = o.data.polygons
    n = len(polys)
    idx = np.zeros(n, dtype=np.int32)
    for i, p in enumerate(polys):
        c = p.center
        idx[i] = region_of(p.normal.x, p.normal.y, p.normal.z, c.x, c.y, c.z)
    mats = []
    for i, rgb in enumerate((WOOD, PILLOW, SHEET, BLANKET)):
        m = bpy.data.materials.new("bed_face_%d" % i)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*_s2l(rgb), 1.0)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
        mats.append(m)
    o.data.materials.clear()
    for m in mats:
        o.data.materials.append(m)
    for i, p in enumerate(polys):
        p.material_index = int(idx[i])
    counts = np.bincount(idx, minlength=len(mats))
    return counts


def bake(o, res=512):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 4
    sc.cycles.device = "CPU"
    base = bpy.data.images.new("bake_base_bed", res, res, alpha=False)
    rough = bpy.data.images.new("bake_rough_bed", res, res, alpha=False)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    # every material needs an active image node so all faces bake
    nodes = []
    for m in o.data.materials:
        nd = m.node_tree.nodes.new("ShaderNodeTexImage")
        nd.image = base
        m.node_tree.nodes.active = nd
        nodes.append((m, nd))
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=1, use_clear=True)
    for m, nd in nodes:
        nd.image = rough
    bpy.ops.object.bake(type="ROUGHNESS", margin=1, use_clear=True)
    base.filepath_raw = os.path.join(OUT_TEX, "bed_basecolor.png")
    base.file_format = "PNG"; base.save()
    rough.filepath_raw = os.path.join(OUT_TEX, "bed_rough.png")
    rough.file_format = "PNG"; rough.save()
    for m in o.data.materials:
        for nn in [nn for nn in m.node_tree.nodes if nn.type == "TEX_IMAGE"]:
            m.node_tree.nodes.remove(nn)
    # single baked material
    m = bpy.data.materials.new("bed_baked")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.8
    bc = nt.nodes.new("ShaderNodeTexImage"); bc.image = base
    bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])
    rg = nt.nodes.new("ShaderNodeTexImage"); rg.image = rough
    rg.image.colorspace_settings.name = "Non-Color"
    nt.links.new(rg.outputs["Color"], bsdf.inputs["Roughness"])
    o.data.materials.clear()
    o.data.materials.append(m)


def render_views():
    QA = os.path.join(SRC, "qa")
    V = Vector
    for s in list(bpy.data.scenes):
        if s.name.startswith("bedview"):
            bpy.data.scenes.remove(s)
    sc = bpy.data.scenes.new("bedview")
    bpy.context.window.scene = sc
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_GLB, "gen_bed.glb"))
    meshes = [o for o in sc.objects if o.type == "MESH"]
    mn = V((1e9, 1e9, 1e9)); mx = V((-1e9, -1e9, -1e9))
    for o in meshes:
        for c in o.bound_box:
            w = o.matrix_world @ V(c); mn = V(map(min, mn, w)); mx = V(map(max, mx, w))
    ctr = (mn + mx) / 2; span = (mx - mn).length
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.25, 1)
    for loc, energy in [((2, -2, 3), 4), ((-2, -1, 2), 2), ((0, 2, 2), 2)]:
        L = bpy.data.objects.new("L", bpy.data.lights.new("L", "AREA")); L.data.energy = energy; L.data.size = 3
        sc.collection.objects.link(L); L.location = V(loc) * span
        d = ctr - L.location; L.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.engine = "CYCLES"; sc.cycles.samples = 32; sc.cycles.device = "CPU"
    sc.render.resolution_x = 420; sc.render.resolution_y = 420
    for i, (az, el) in enumerate([(-55, 25), (35, 20), (180, 15)]):
        a = math.radians(az); e = math.radians(el); r = span * 1.4
        cam.location = ctr + V((math.cos(e)*math.cos(a)*r, math.cos(e)*math.sin(a)*r, math.sin(e)*r + span*0.1))
        d = ctr - cam.location; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(QA, "bed_%d.png" % i)
        bpy.ops.render.render(write_still=True)
    orig = bpy.data.scenes.get("Scene") or bpy.data.scenes.new("Scene")
    bpy.context.window.scene = orig
    for ob in list(sc.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.scenes.remove(sc)


def run():
    for s in list(bpy.data.scenes):
        if s.name.startswith("bedman"):
            bpy.data.scenes.remove(s)
    orig = bpy.context.window.scene
    sc = bpy.data.scenes.new("bedman")
    bpy.context.window.scene = sc
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, "gen_bed.glb"))
    meshes = [o for o in sc.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = "bed"; o.data.name = "bed"
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9))
    for v in o.data.vertices:
        mn = Vector(map(min, mn, v.co)); mx = Vector(map(max, mx, v.co))
    for v in o.data.vertices:
        v.co.x -= (mn.x + mx.x) / 2; v.co.y -= (mn.y + mx.y) / 2; v.co.z -= mn.z
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.03)
    bpy.ops.object.mode_set(mode="OBJECT")
    counts = assign(o)
    bake(o)
    out = os.path.join(OUT_GLB, "gen_bed.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True,
                              use_active_scene=True)  # else every open scene is written too
    bpy.context.window.scene = orig
    for ob in list(sc.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.scenes.remove(sc)
    return {"exported": out, "face_counts": counts.tolist()}
