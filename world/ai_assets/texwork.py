# Per-model texturing toolkit for the Tripo library (ai_assets).
#
# The MECHANISM is scripted (import -> join -> recenter -> UV -> material ->
# bake -> export -> QA render). The ART DIRECTION is manual: every model gets
# a spec in art_specs.py written by the artist after inspecting its reference.
# Materials are zone-based (colour bands / masks on object coordinates) so they
# read at any texel density, unlike the old uniform-noise families.
#
# Run inside the live Blender session via the MCP bridge. Work happens in a
# throwaway "texwork" scene; the live village scene is never touched.

import bpy
import math
import os

import numpy as np

from mathutils import Vector

SRC = r"X:\film-project\world\ai_assets"
OUT_GLB = os.path.join(SRC, "textured")
OUT_TEX = os.path.join(SRC, "textures")
QA = os.path.join(SRC, "qa")


def _s2l(c):
    """sRGB 0-1 triple -> linear (spec colours are read off references)."""
    def f(x):
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]))


def _l2s(x):
    return x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1.0 / 2.4) - 0.055


# ---------------------------------------------------------------- scene utils

def _work_scene(tag):
    sc = bpy.data.scenes.new("texwork_" + tag)
    bpy.context.window.scene = sc
    return sc


def _back(orig, sc):
    bpy.context.window.scene = orig
    for o in list(sc.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.scenes.remove(sc)


def _bbox(obj):
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for c in obj.bound_box:
        w = obj.matrix_world @ Vector(c)
        mn = Vector(map(min, mn, w))
        mx = Vector(map(max, mx, w))
    return mn, mx


# ---------------------------------------------------------------- prep

def prep(name):
    """Import gen_<name>.glb into a work scene, join, rebase, UV unwrap."""
    sc = _work_scene(name)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, "gen_%s.glb" % name))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("no mesh in gen_%s.glb" % name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name
    # rebase: base centre on origin, Z up from 0
    mn, mx = _bbox(obj)
    for v in obj.data.vertices:
        v.co.x -= (mn.x + mx.x) / 2.0
        v.co.y -= (mn.y + mx.y) / 2.0
        v.co.z -= mn.z
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.03)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.data.update()
    return {"name": name, "verts": len(obj.data.vertices),
            "faces": len(obj.data.polygons),
            "height": round(mx.z - mn.z, 3), "scene": sc.name}


def drop_tiny(name, max_verts=200):
    """Delete loose mesh islands smaller than max_verts (Tripo debris)."""
    obj = bpy.context.scene.objects[name]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")
    kept = []
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        if len(o.data.vertices) < max_verts:
            bpy.data.objects.remove(o, do_unlink=True)
        else:
            kept.append(o)
    if len(kept) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in kept:
            o.select_set(True)
        bpy.context.view_layer.objects.active = kept[0]
        bpy.ops.object.join()
    bpy.context.view_layer.objects.active.name = name
    return {"kept": len(kept)}


# ---------------------------------------------------------------- material

def _mix(nt, a_out, b_col, fac_out, blend="MIX"):
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = blend
    nt.links.new(fac_out, mix.inputs[0])
    nt.links.new(a_out, mix.inputs[6])
    mix.inputs[7].default_value = (*b_col, 1.0)
    return mix.outputs[2]


def _mixf(nt, a_out, b_val, fac_out):
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "FLOAT"
    nt.links.new(fac_out, mix.inputs[0])
    nt.links.new(a_out, mix.inputs[2])
    mix.inputs[3].default_value = b_val
    return mix.outputs[0]


def parts(name):
    """Import, join, split loose parts; list (index, verts, bbox) for art direction."""
    sc = _work_scene(name)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, "gen_%s.glb" % name))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("no mesh in gen_%s.glb" % name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name
    mn, mx = _bbox(obj)
    for v in obj.data.vertices:
        v.co.x -= (mn.x + mx.x) / 2.0
        v.co.y -= (mn.y + mx.y) / 2.0
        v.co.z -= mn.z
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")
    out = []
    for i, o in enumerate(sorted(bpy.context.scene.objects, key=lambda o: o.name)):
        if o.type != "MESH":
            continue
        omn, omx = _bbox(o)
        out.append({"i": i, "name": o.name, "verts": len(o.data.vertices),
                    "centre": [round((omn[k] + omx[k]) / 2, 3) for k in range(3)],
                    "size": [round(omx[k] - omn[k], 3) for k in range(3)]})
    return out


def _zone_fac(nt, zone, sep, rnorm, znorm):
    """Boolean factor (0/1) for a zone's mask conditions, ANDed."""
    fac = None
    for c in zone.get("when") or [zone]:
        kind = c["kind"]
        if kind == "zband":
            g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"
            g.inputs[1].default_value = c["z0"]
            nt.links.new(znorm.outputs[0], g.inputs[0])
            l = nt.nodes.new("ShaderNodeMath"); l.operation = "LESS_THAN"
            l.inputs[1].default_value = c["z1"]
            nt.links.new(znorm.outputs[0], l.inputs[0])
            f = nt.nodes.new("ShaderNodeMath"); f.operation = "MULTIPLY"
            nt.links.new(g.outputs[0], f.inputs[0])
            nt.links.new(l.outputs[0], f.inputs[1])
        elif kind == "zabove":
            g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"
            g.inputs[1].default_value = c["z"]
            nt.links.new(znorm.outputs[0], g.inputs[0])
            f = g
        elif kind == "zbelow":
            l = nt.nodes.new("ShaderNodeMath"); l.operation = "LESS_THAN"
            l.inputs[1].default_value = c["z"]
            nt.links.new(znorm.outputs[0], l.inputs[0])
            f = l
        elif kind == "core":
            l = nt.nodes.new("ShaderNodeMath"); l.operation = "LESS_THAN"
            l.inputs[1].default_value = c["r"]
            nt.links.new(rnorm.outputs[0], l.inputs[0])
            f = l
        elif kind == "coreband":
            l = nt.nodes.new("ShaderNodeMath"); l.operation = "LESS_THAN"
            l.inputs[1].default_value = c["r"]
            nt.links.new(rnorm.outputs[0], l.inputs[0])
            g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"
            g.inputs[1].default_value = c["z0"]
            nt.links.new(znorm.outputs[0], g.inputs[0])
            h = nt.nodes.new("ShaderNodeMath"); h.operation = "LESS_THAN"
            h.inputs[1].default_value = c["z1"]
            nt.links.new(znorm.outputs[0], h.inputs[0])
            a = nt.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY"
            nt.links.new(l.outputs[0], a.inputs[0])
            nt.links.new(g.outputs[0], a.inputs[1])
            f = nt.nodes.new("ShaderNodeMath"); f.operation = "MULTIPLY"
            nt.links.new(a.outputs[0], f.inputs[0])
            nt.links.new(h.outputs[0], f.inputs[1])
        elif kind == "yband":
            g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"
            g.inputs[1].default_value = c["y0"]
            nt.links.new(sep.outputs["Y"], g.inputs[0])
            l = nt.nodes.new("ShaderNodeMath"); l.operation = "LESS_THAN"
            l.inputs[1].default_value = c["y1"]
            nt.links.new(sep.outputs["Y"], l.inputs[0])
            f = nt.nodes.new("ShaderNodeMath"); f.operation = "MULTIPLY"
            nt.links.new(g.outputs[0], f.inputs[0])
            nt.links.new(l.outputs[0], f.inputs[1])
        elif kind == "yabove":
            g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"
            g.inputs[1].default_value = c["y"]
            nt.links.new(sep.outputs["Y"], g.inputs[0])
            f = g
        else:
            raise ValueError("zone kind " + kind)
        if fac is None:
            fac = f.outputs[0]
        else:
            m = nt.nodes.new("ShaderNodeMath"); m.operation = "MULTIPLY"
            nt.links.new(fac, m.inputs[0])
            nt.links.new(f.outputs[0], m.inputs[1])
            fac = m.outputs[0]
    return fac

def _build_material(label, spec, obj):
    m = bpy.data.materials.new("tex_" + label)
    m.use_nodes = True
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(coord.outputs["Object"], sep.inputs["Vector"])
    mn, mx = _bbox(obj)
    H = max(mx[2] - mn[2], 1e-6)
    R = max((mx - mn).length / 2.0, 1e-6)
    znorm = nt.nodes.new("ShaderNodeMath")
    znorm.operation = "DIVIDE"
    znorm.inputs[1].default_value = H
    nt.links.new(sep.outputs["Z"], znorm.inputs[0])
    v3 = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], v3.inputs["X"])
    nt.links.new(sep.outputs["Y"], v3.inputs["Y"])
    length = nt.nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    nt.links.new(v3.outputs["Vector"], length.inputs[0])
    rnorm = nt.nodes.new("ShaderNodeMath")
    rnorm.operation = "DIVIDE"
    rnorm.inputs[1].default_value = R
    nt.links.new(length.outputs["Value"], rnorm.inputs[0])
    color = nt.nodes.new("ShaderNodeRGB")
    color.outputs[0].default_value = (*_s2l(spec["base"]), 1.0)
    cur = color.outputs[0]
    for z in spec.get("zones", []):
        conds = z.get("when") or [z]
        fac = None
        for c in conds:
            kind = c["kind"]
            if kind == "zband":
                g = nt.nodes.new("ShaderNodeMath")
                g.operation = "GREATER_THAN"
                g.inputs[1].default_value = c["z0"]
                nt.links.new(znorm.outputs[0], g.inputs[0])
                l = nt.nodes.new("ShaderNodeMath")
                l.operation = "LESS_THAN"
                l.inputs[1].default_value = c["z1"]
                nt.links.new(znorm.outputs[0], l.inputs[0])
                f = nt.nodes.new("ShaderNodeMath")
                f.operation = "MULTIPLY"
                nt.links.new(g.outputs[0], f.inputs[0])
                nt.links.new(l.outputs[0], f.inputs[1])
            elif kind == "zabove":
                g = nt.nodes.new("ShaderNodeMath")
                g.operation = "GREATER_THAN"
                g.inputs[1].default_value = c["z"]
                nt.links.new(znorm.outputs[0], g.inputs[0])
                f = g
            elif kind == "zbelow":
                l = nt.nodes.new("ShaderNodeMath")
                l.operation = "LESS_THAN"
                l.inputs[1].default_value = c["z"]
                nt.links.new(znorm.outputs[0], l.inputs[0])
                f = l
            elif kind == "core":
                l = nt.nodes.new("ShaderNodeMath")
                l.operation = "LESS_THAN"
                l.inputs[1].default_value = c["r"]
                nt.links.new(rnorm.outputs[0], l.inputs[0])
                f = l
            elif kind == "coreband":
                l = nt.nodes.new("ShaderNodeMath")
                l.operation = "LESS_THAN"
                l.inputs[1].default_value = c["r"]
                nt.links.new(rnorm.outputs[0], l.inputs[0])
                g = nt.nodes.new("ShaderNodeMath")
                g.operation = "GREATER_THAN"
                g.inputs[1].default_value = c["z0"]
                nt.links.new(znorm.outputs[0], g.inputs[0])
                h = nt.nodes.new("ShaderNodeMath")
                h.operation = "LESS_THAN"
                h.inputs[1].default_value = c["z1"]
                nt.links.new(znorm.outputs[0], h.inputs[0])
                a = nt.nodes.new("ShaderNodeMath")
                a.operation = "MULTIPLY"
                nt.links.new(l.outputs[0], a.inputs[0])
                nt.links.new(g.outputs[0], a.inputs[1])
                b = nt.nodes.new("ShaderNodeMath")
                b.operation = "MULTIPLY"
                nt.links.new(a.outputs[0], b.inputs[0])
                nt.links.new(h.outputs[0], b.inputs[1])
                f = b
            elif kind == "yband":
                g = nt.nodes.new("ShaderNodeMath")
                g.operation = "GREATER_THAN"
                g.inputs[1].default_value = c["y0"]
                nt.links.new(sep.outputs["Y"], g.inputs[0])
                l = nt.nodes.new("ShaderNodeMath")
                l.operation = "LESS_THAN"
                l.inputs[1].default_value = c["y1"]
                nt.links.new(sep.outputs["Y"], l.inputs[0])
                f = nt.nodes.new("ShaderNodeMath")
                f.operation = "MULTIPLY"
                nt.links.new(g.outputs[0], f.inputs[0])
                nt.links.new(l.outputs[0], f.inputs[1])
            elif kind == "yabove":
                g = nt.nodes.new("ShaderNodeMath")
                g.operation = "GREATER_THAN"
                g.inputs[1].default_value = c["y"]
                nt.links.new(sep.outputs["Y"], g.inputs[0])
                f = g
            elif kind == "ybelow":
                l = nt.nodes.new("ShaderNodeMath")
                l.operation = "LESS_THAN"
                l.inputs[1].default_value = c["y"]
                nt.links.new(sep.outputs["Y"], l.inputs[0])
                f = l
            else:
                raise ValueError("zone kind " + kind)
            if fac is None:
                fac = f.outputs[0]
            else:
                mul = nt.nodes.new("ShaderNodeMath")
                mul.operation = "MULTIPLY"
                nt.links.new(fac, mul.inputs[0])
                nt.links.new(f.outputs[0], mul.inputs[1])
                fac = mul.outputs[0]
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(fac, mix.inputs[0])
        nt.links.new(cur, mix.inputs[6])
        mix.inputs[7].default_value = (*_s2l(z["color"]), 1.0)
        cur = mix.outputs[2]
    var = spec.get("variation")
    if var:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = var.get("scale", 6.0)
        noise.inputs["Detail"].default_value = var.get("detail", 4.0)
        nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 0.0
        mr.inputs["To Max"].default_value = var.get("amount", 0.15)
        nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = var.get("blend", "MIX")
        nt.links.new(mr.outputs["Result"], mix.inputs[0])
        nt.links.new(cur, mix.inputs[6])
        mix.inputs[7].default_value = (*_s2l(var.get("color", spec["base"])), 1.0)
        cur = mix.outputs[2]
    nt.links.new(cur, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = spec.get("rough", 0.6)
    # per-zone metallic / emission overrides
    mv = nt.nodes.new("ShaderNodeValue")
    mv.outputs[0].default_value = spec.get("metallic", 0.0)
    mcur = mv.outputs[0]
    ec = nt.nodes.new("ShaderNodeRGB")
    ec.outputs[0].default_value = (*spec.get("emit", {}).get("color", (0, 0, 0)), 1.0)
    ecur = ec.outputs[0]
    es = nt.nodes.new("ShaderNodeValue")
    es.outputs[0].default_value = spec.get("emit", {}).get("strength", 0.0)
    escur = es.outputs[0]
    for z in spec.get("zones", []):
        fac = _zone_fac(nt, z, sep, rnorm, znorm)
        zm = z.get("metallic")
        if zm is not None:
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "FLOAT"
            nt.links.new(fac, mx.inputs[0])
            nt.links.new(mcur, mx.inputs[2])
            mx.inputs[3].default_value = zm
            mcur = mx.outputs[2]
        ze = z.get("emit")
        if ze:
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            nt.links.new(fac, mx.inputs[0])
            nt.links.new(ecur, mx.inputs[6])
            mx.inputs[7].default_value = (*ze["color"], 1.0)
            ecur = mx.outputs[2]
            ms = nt.nodes.new("ShaderNodeMix")
            ms.data_type = "FLOAT"
            nt.links.new(fac, ms.inputs[0])
            nt.links.new(escur, ms.inputs[2])
            ms.inputs[3].default_value = ze.get("strength", 0.0)
            escur = ms.outputs[2]
    nt.links.new(mcur, bsdf.inputs["Metallic"])
    nt.links.new(ecur, bsdf.inputs["Emission Color"])
    nt.links.new(escur, bsdf.inputs["Emission Strength"])
    return m


def assign_parts(name, assignments):
    """assignments: list of (part_index, spec)."""
    objs = sorted([o for o in bpy.context.scene.objects if o.type == "MESH"],
                  key=lambda o: o.name)
    built = []
    for idx, spec in assignments:
        obj = objs[idx]
        mat = _build_material(name + "_p%d" % idx, spec, obj)
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        built.append(obj.name)
    return built


def apply_spec(name, spec):
    """Build the zone-based material for the prepped object, from a spec."""
    obj = bpy.context.scene.objects[name]
    for m in list(bpy.data.materials):
        if m.name == "tex_" + name or m.name.startswith("tex_" + name + "."):
            bpy.data.materials.remove(m)
    mat = _build_material(name, spec, obj)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return {"name": name, "zones": len(spec.get("zones", [])),
            "rough": spec.get("rough", 0.6)}


def _amount(nt, noise, amt):
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = amt
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    return mr.outputs["Result"]




# ---------------------------------------------------------------- bake / finish

def bake(name, res=512):
    obj = bpy.context.scene.objects[name]
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 4
    sc.cycles.device = "CPU"
    base_img = bpy.data.images.new("bake_base_%s" % name, res, res, alpha=False)
    rough_img = bpy.data.images.new("bake_rough_%s" % name, res, res, alpha=False)
    m = obj.data.materials[0]
    nt = m.node_tree
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = base_img
    nt.nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=8, use_clear=True)
    node.image = rough_img
    bpy.ops.object.bake(type="ROUGHNESS", margin=8, use_clear=True)
    for img, tag in ((base_img, "basecolor"), (rough_img, "rough")):
        if tag == "basecolor":
            # store the PNG sRGB-encoded so the file reads like the reference
            px = np.array(base_img.pixels[:], dtype=np.float32).reshape(-1, 4)
            px[:, :3] = np.clip(px[:, :3], 0.0, 1.0)
            px[:, :3] = np.where(px[:, :3] <= 0.0031308,
                                 px[:, :3] * 12.92,
                                 1.055 * px[:, :3] ** (1.0 / 2.4) - 0.055)
            base_img.pixels[:] = px.ravel().tolist()
        img.filepath_raw = os.path.join(OUT_TEX, "%s_%s.png" % (name, tag))
        img.file_format = "PNG"
        img.save()
    # rewire baked maps into the material
    for n in [n for n in nt.nodes if n.type == "TEX_IMAGE"]:
        nt.nodes.remove(n)
    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = base_img
    bc.image.colorspace_settings.name = "sRGB"
    bsdf = nt.nodes["Principled BSDF"]
    nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])
    rg = nt.nodes.new("ShaderNodeTexImage")
    rg.image = rough_img
    rg.image.colorspace_settings.name = "Non-Color"
    nt.links.new(rg.outputs["Color"], bsdf.inputs["Roughness"])
    return {"name": name, "res": res,
            "base": os.path.basename(base_img.filepath_raw)}


def bake_emission(name, res=512, strength=1.0):
    """Bake the emission mask to a texture so glTF preserves the glow."""
    obj = bpy.context.scene.objects[name]
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 4
    sc.cycles.device = "CPU"
    img = bpy.data.images.new("bake_emit_%s" % name, res, res, alpha=False)
    img.colorspace_settings.name = "sRGB"
    m = obj.data.materials[0]
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    strength_input = bsdf.inputs["Emission Strength"]
    for link in list(strength_input.links):
        nt.links.remove(link)
    strength_input.default_value = 1.0
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = img
    nt.nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
    px[:, :3] = np.clip(px[:, :3], 0.0, 1.0)
    px[:, :3] = np.where(px[:, :3] <= 0.0031308,
                         px[:, :3] * 12.92,
                         1.055 * px[:, :3] ** (1.0 / 2.4) - 0.055)
    img.pixels[:] = px.ravel().tolist()
    img.filepath_raw = os.path.join(OUT_TEX, "%s_emit.png" % name)
    img.file_format = "PNG"
    img.save()
    nt.nodes.remove(node)
    for link in list(bsdf.inputs["Emission Color"].links):
        nt.links.remove(link)
    ec = nt.nodes.new("ShaderNodeTexImage")
    ec.image = img
    ec.image.colorspace_settings.name = "sRGB"
    nt.links.new(ec.outputs["Color"], bsdf.inputs["Emission Color"])
    for link in list(strength_input.links):
        nt.links.remove(link)
    strength_input.default_value = strength
    return {"name": name, "emit": os.path.basename(img.filepath_raw)}


def finish(name, drop_work=True):
    """Export the textured GLB and clean the work scene."""
    sc = bpy.context.scene
    obj = sc.objects[name]
    # selections leak across scenes: clear every view layer, then pick ours
    for s in bpy.data.scenes:
        for vl in s.view_layers:
            for o in vl.objects:
                o.select_set(False, view_layer=vl)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out = os.path.join(OUT_GLB, "gen_%s.glb" % name)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True,
                              use_active_scene=True)  # else every open scene is written too
    import json as _json
    import struct as _struct
    with open(out, "rb") as f:
        data = f.read()
    ln = _struct.unpack("<I", data[12:16])[0]
    j = _json.loads(data[20:20 + ln])
    return {"name": name, "glb": out, "nodes": [n.get("name") for n in j.get("nodes", [])],
            "mats": [m.get("name") for m in j.get("materials", [])],
            "images": len(j.get("images", []))}


def cleanup(name, orig=None):
    for o in list(bpy.data.objects):
        if o.name == name or o.name.startswith(name + "."):
            bpy.data.objects.remove(o, do_unlink=True)
    sc = bpy.data.scenes.get("texwork_" + name)
    if sc is None:
        return {"cleaned": False}
    if orig is not None:
        bpy.context.window.scene = orig
    else:
        bpy.context.window.scene = bpy.data.scenes[0]
    for o in list(sc.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for img in list(bpy.data.images):
        if img.name.startswith("bake_"):
            bpy.data.images.remove(img)
    for m in list(bpy.data.materials):
        if m.name.startswith("tex_") and m.users == 0:
            bpy.data.materials.remove(m)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.scenes.remove(sc)
    return {"cleaned": True}


# ---------------------------------------------------------------- QA render

def qa(name, size=480):
    orig = bpy.context.window.scene
    sc = _work_scene("qa_" + name)
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_GLB, "gen_%s.glb" % name))
    meshes = [o for o in sc.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("no mesh in gen_%s.glb" % name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    mn, mx = _bbox(obj)
    centre = (mn + mx) / 2
    radius = (mx - mn).length / 2
    cam = bpy.data.objects.new("qacam", bpy.data.cameras.new("qacam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = centre + Vector((radius * 1.6, -radius * 1.6, radius * 1.0))
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    sun = bpy.data.objects.new("qasun", bpy.data.lights.new("qasun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 2.0
    sun.rotation_euler = (0.6, 0.2, 0.8)
    fill = bpy.data.objects.new("qafill", bpy.data.lights.new("qafill", "SUN"))
    sc.collection.objects.link(fill)
    fill.data.energy = 1.0
    fill.rotation_euler = (1.9, -0.5, -2.2)
    w = bpy.data.worlds.new("qaw")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sc.world = w
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except Exception:
            continue
    sc.render.resolution_x = size
    sc.render.resolution_y = size
    paths = []
    views = ((1.6, -1.6, 1.0), (-1.6, 1.6, 1.0), (0.0, -2.2, 0.35))
    for i, (dx, dy, dz) in enumerate(views):
        cam.location = centre + Vector((radius * dx, radius * dy, radius * dz))
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(QA, "%s_%d.png" % (name, i))
        bpy.ops.render.render(write_still=True)
        paths.append(sc.render.filepath)
    _back(orig, sc)
    return {"qa": paths}