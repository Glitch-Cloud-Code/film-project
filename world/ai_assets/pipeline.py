# Texturing pipeline for ai_assets: palette from references, drawn per-model, baked to PNGs, GLB out.
import bpy, json, os, math, time
import numpy as np
from mathutils import Color, Vector

SRC = r"X:\film-project\world\ai_assets"
REF = os.path.join(SRC, "refs")
OUT_GLB = os.path.join(SRC, "textured")
OUT_TEX = os.path.join(SRC, "textures")
QA = os.path.join(SRC, "qa")

FAMILIES = {}
for _n in ("apple", "banana", "cherry", "coconut", "grape", "lemon", "lime",
           "mango", "melon", "orange", "peach", "pear", "pineapple", "plum",
           "pomegranate", "strawberry", "watermelon"):
    FAMILIES["fruit_" + _n] = "fruit"
for _n in ("cabbage", "carrot", "corn", "cucumber", "garlic", "leek", "onion",
           "pea", "potato", "pumpkin", "radish", "tomato", "turnip"):
    FAMILIES["veg_" + _n] = "veg"
for _n in ("belt", "boot", "cloak", "dress", "glove", "hat", "mitten", "robe",
           "scarf", "tunic", "sack"):
    FAMILIES["cloth_" + _n] = "cloth"
FAMILIES["cloth_sack"] = "cloth"
for _n in ("awl", "axe", "chisel", "file", "hammer", "handsaw", "needle_thread",
           "pliers", "scissors", "shovel"):
    FAMILIES["tool_" + _n] = "metal"
for _n in ("barrel", "barrel_detail", "bed", "bookcase", "chair", "crate",
           "crate_detail", "osrs_chair", "sample", "test_chair"):
    FAMILIES[_n] = "wood"
for _n in ("bullseye_lantern", "candle_lantern", "candle_lantern_detail",
           "oil_lantern", "oil_lantern_detail", "tankard", "tankard_detail"):
    FAMILIES[_n] = "metal"
FAMILIES["pot"] = "terracotta"

# Reference file for palette: cloth_/fruit_/veg_/tool_ names match directly;
# props use osrs_*.
REFMAP = {}
for _n in FAMILIES:
    if _n.startswith(("cloth_", "fruit_", "veg_", "tool_")):
        REFMAP[_n] = _n
    else:
        REFMAP[_n] = "osrs_" + _n
REFMAP["pot"] = "osrs_pot_detail"
REFMAP["sample"] = None
REFMAP["test_chair"] = None

HIRES = {"barrel", "barrel_detail", "bed", "bookcase", "bullseye_lantern",
         "candle_lantern", "candle_lantern_detail", "chair", "crate",
         "crate_detail", "oil_lantern", "oil_lantern_detail", "osrs_chair",
         "pot", "sack", "sample", "tankard", "tankard_detail", "test_chair"}


def palette(name, n=4):
    """Dominant colors of the reference image, sorted by frequency."""
    ref = REFMAP.get(name, name)
    if ref is None:
        return [(0.55, 0.45, 0.35), (0.35, 0.3, 0.25), (0.7, 0.65, 0.6)]
    path = os.path.join(REF, ref + ".png")
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    mask = px[:, :, 3] > 0.5
    if mask.sum() < 16:
        mask = np.ones((h, w), dtype=bool)
    rgb = px[:, :, :3][mask]
    step = max(1, len(rgb) // 4000)
    rgb = rgb[::step]
    q = np.round(rgb * 31).astype(np.int32)
    key = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    vals, counts = np.unique(key, return_counts=True)
    order = np.argsort(-counts)
    picks = []
    for i in order:
        c = int(vals[i])
        col = np.array([(c >> 10) & 31, (c >> 5) & 31, c & 31], dtype=np.float32) / 31.0
        if all(abs(col - p).sum() > 0.35 for p in picks):
            picks.append(col)
        if len(picks) >= n:
            break
    bpy.data.images.remove(img)
    if not picks:
        picks = [np.array([0.5, 0.5, 0.5], dtype=np.float32)]
    return [tuple(p) for p in picks]


def hsv(col):
    c = Color(col[:3])
    h, s, v = c.to_hsv()
    return h, s, v


def desat(col, s, v=None):
    h, _s, vv = hsv(col)
    v = vv if v is None else v
    c = Color((h, s, v)).to_rgb()
    return (c[0], c[1], c[2])


def new_nodes(nt):
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return bsdf


def mat_fruit(nt, bsdf, pal):
    base = pal[0]
    accent = pal[min(1, len(pal) - 1)]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 9.0
    noise.inputs["Detail"].default_value = 5.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*base, 1.0)
    mix.inputs[7].default_value = (*accent, 1.0)
    nt.links.new(noise.outputs["Fac"], mix.inputs[0])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.30
    rough.inputs["To Max"].default_value = 0.50
    nt.links.new(noise.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])


def mat_veg(nt, bsdf, pal):
    mat_fruit(nt, bsdf, pal)


def mat_wood(nt, bsdf, pal):
    light = desat(pal[0], 0.45, 0.75)
    dark = desat(pal[min(1, len(pal) - 1)], 0.5, 0.35)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapn = nt.nodes.new("ShaderNodeMapping")
    mapn.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    nt.links.new(coord.outputs["Object"], mapn.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 3.0
    wave.inputs["Distortion"].default_value = 2.0
    wave.inputs["Detail"].default_value = 2.0
    nt.links.new(mapn.outputs["Vector"], wave.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*light, 1.0)
    ramp.color_ramp.elements[1].color = (*dark, 1.0)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    grain = nt.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 14.0
    gmap = nt.nodes.new("ShaderNodeMapping")
    gmap.inputs["Scale"].default_value = (1.0, 7.0, 1.0)
    nt.links.new(mapn.outputs["Vector"], gmap.inputs["Vector"])
    nt.links.new(gmap.outputs["Vector"], grain.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 0.25
    nt.links.new(ramp.outputs["Color"], mix.inputs[6])
    nt.links.new(grain.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.55
    rough.inputs["To Max"].default_value = 0.75
    nt.links.new(grain.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])


def mat_metal(nt, bsdf, pal):
    base = desat(pal[0], 0.12, 0.62)
    nt.links.new(nt.nodes.new("ShaderNodeRGB").outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    coord = nt.nodes.new("ShaderNodeTexCoord")
    gmap = nt.nodes.new("ShaderNodeMapping")
    gmap.inputs["Scale"].default_value = (1.0, 1.0, 14.0)
    nt.links.new(coord.outputs["Object"], gmap.inputs["Vector"])
    streak = nt.nodes.new("ShaderNodeTexNoise")
    streak.inputs["Scale"].default_value = 6.0
    nt.links.new(gmap.outputs["Vector"], streak.inputs["Vector"])
    rough = nt.nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.22
    rough.inputs["To Max"].default_value = 0.48
    nt.links.new(streak.outputs["Fac"], rough.inputs["Value"])
    nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])


def mat_cloth(nt, bsdf, pal):
    base = pal[0]
    accent = desat(pal[min(1, len(pal) - 1)], 0.35, 0.6)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    wx = nt.nodes.new("ShaderNodeTexWave")
    wx.inputs["Scale"].default_value = 70.0
    wx.bands_direction = "X"
    wy = nt.nodes.new("ShaderNodeTexWave")
    wy.inputs["Scale"].default_value = 70.0
    wy.bands_direction = "Y"
    nt.links.new(coord.outputs["Object"], wx.inputs["Vector"])
    nt.links.new(coord.outputs["Object"], wy.inputs["Vector"])
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 0.5
    nt.links.new(wx.outputs["Fac"], mx.inputs[6])
    nt.links.new(wy.outputs["Fac"], mx.inputs[7])
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.inputs[6].default_value = (*base, 1.0)
    tint.inputs[7].default_value = (*accent, 1.0)
    nt.links.new(mx.outputs[2], tint.inputs[0])
    nt.links.new(tint.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85


MATFN = {"fruit": mat_fruit, "veg": mat_veg, "wood": mat_wood,
         "metal": mat_metal, "cloth": mat_cloth, "terracotta": mat_fruit}


def process(name, res=1024):
    t0 = time.time()
    fam = FAMILIES[name]
    pal = palette(name)
    glb = os.path.join(SRC, "gen_%s.glb" % name)
    scene = bpy.data.scenes.new("texwork_" + name)
    orig = bpy.context.window.scene
    bpy.context.window.scene = scene
    bpy.ops.import_scene.gltf(filepath=glb)
    objs = [o for o in scene.objects if o.type == "MESH"]
    mats = []
    for o in objs:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")
        m = bpy.data.materials.new("mat_%s" % name)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = new_nodes(nt)
        MATFN[fam](nt, bsdf, pal)
        o.data.materials.clear()
        o.data.materials.append(m)
        mats.append((o, m, bsdf))
    # bake base color + roughness per object into one atlas per map
    size = res
    base_img = bpy.data.images.new("base_%s" % name, size, size, alpha=False)
    rough_img = bpy.data.images.new("rough_%s" % name, size, size, alpha=False)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    for i, (o, m, bsdf) in enumerate(mats):
        for other in scene.objects:
            other.select_set(False)
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        nt = m.node_tree
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = base_img
        nt.nodes.active = node
        for n in nt.nodes:
            n.select = False
        node.select = True
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=8, use_clear=(i == 0))
        node.image = rough_img
        bpy.ops.object.bake(type="ROUGHNESS", margin=8, use_clear=(i == 0))
    for img, tag in ((base_img, "basecolor"), (rough_img, "rough")):
        img.filepath_raw = os.path.join(OUT_TEX, "%s_%s.png" % (name, tag))
        img.file_format = "PNG"
        img.save()
    # final material: baked maps
    for o, m, bsdf in mats:
        nt = m.node_tree
        bc = nt.nodes.new("ShaderNodeTexImage")
        bc.image = base_img
        bc.image.colorspace_settings.name = "sRGB"
        nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])
        rg = nt.nodes.new("ShaderNodeTexImage")
        rg.image = rough_img
        rg.image.colorspace_settings.name = "Non-Color"
        nt.links.new(rg.outputs["Color"], bsdf.inputs["Roughness"])
    for s in bpy.data.scenes:
        for vl in s.view_layers:
            for o in vl.objects:
                o.select_set(False, view_layer=vl)
    for o, _, _ in mats:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mats[0][0]
    out = os.path.join(OUT_GLB, "gen_%s.glb" % name)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True,
                              use_active_scene=True)  # else every open scene is written too
    # cleanup
    for o in list(scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in bpy.data.materials:
        if m.name.startswith("mat_"):
            bpy.data.materials.remove(m)
    for img in (base_img, rough_img):
        bpy.data.images.remove(img)
    bpy.context.window.scene = orig
    bpy.data.scenes.remove(scene)
    return {"name": name, "family": fam, "palette": [[round(c, 3) for c in p] for p in pal],
            "objs": len(objs), "sec": round(time.time() - t0, 1)}


if __name__ == "__main__":
    pass
def qa_render(name, size=512):
    scene = bpy.data.scenes.new("qa_" + name)
    orig = bpy.context.window.scene
    bpy.context.window.scene = scene
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT_GLB, "gen_%s.glb" % name))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    mins = Vector((1e9, 1e9, 1e9)); maxs = Vector((-1e9, -1e9, -1e9))
    for o in scene.objects:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mins = Vector(map(min, mins, w)); maxs = Vector(map(max, maxs, w))
    center = (mins + maxs) / 2
    radius = (maxs - mins).length / 2
    cam.location = center + Vector((radius * 1.5, -radius * 1.5, radius * 1.1))
    cam.rotation_euler = (center - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    scene.collection.objects.link(sun)
    sun.rotation_euler = (0.6, 0.2, 0.8)
    world = bpy.data.worlds.new("qa_w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    scene.world = world
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except Exception:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.filepath = os.path.join(QA, name + ".png")
    bpy.ops.render.render(write_still=True)
    for o in list(scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.window.scene = orig
    bpy.data.scenes.remove(scene)
    return os.path.join(QA, name + ".png")
