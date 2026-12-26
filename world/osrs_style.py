"""Old School RuneScape style helpers for Blender world building.

The OSRS look: low-poly chunky geometry, flat shading, plain saturated
colours, no textures. Every helper here creates one object with one
material and forces flat shading, so scenes stay consistent.

World units are metres. Z is up. Run inside Blender headless:
  blender.exe --background --python some_scene.py
"""

import bpy
import numpy as np

PALETTE = {
    "wood_dark":  (0.22, 0.14, 0.08),
    "wood_mid":   (0.30, 0.19, 0.10),
    "wood_light": (0.44, 0.29, 0.15),
    "stone":      (0.44, 0.44, 0.42),
    "stone_dark": (0.30, 0.30, 0.29),
    "plaster":    (0.74, 0.68, 0.56),
    "roof":       (0.33, 0.23, 0.14),
    "brick":      (0.46, 0.22, 0.15),
    "metal":      (0.38, 0.38, 0.42),
    "glass_dark": (0.10, 0.12, 0.16),
    "glass":      (0.62, 0.72, 0.78),
    "brass":      (0.62, 0.48, 0.20),
    "green":      (0.24, 0.42, 0.17),
    "soil":       (0.30, 0.24, 0.17),
    "fire":       (1.00, 0.45, 0.10),
    "lantern":    (1.00, 0.60, 0.25),
    # Bottle tints for the back bar.
    "bottle_green": (0.15, 0.35, 0.12),
    "bottle_brown": (0.35, 0.20, 0.08),
    "bottle_amber": (0.55, 0.35, 0.10),
    "bottle_blue":  (0.12, 0.22, 0.40),
    # Interior decor.
    "paper":        (0.85, 0.82, 0.70),
    "rug_red":      (0.30, 0.09, 0.08),
}

BOTTLE_TINTS = ("bottle_green", "bottle_brown", "bottle_amber", "bottle_blue")

_materials = {}


def reset_materials():
    """Clear the material cache after a factory reset.

    read_factory_settings purges datablocks, so cached references raise
    ReferenceError on first use. Every entry point that resets the scene
    must call this before building.
    """
    _materials.clear()


# Triplanar surface tiles per palette family: (pattern name, world scale).
# Keeps the OSRS flat-colour read but breaks up large flat planes.
SURFACE_FAMILIES = {
    "wood_dark": ("wood", 1.0),
    "wood_mid": ("wood", 1.0),
    "wood_light": ("wood", 1.0),
    "plaster": ("speckle", 1.0),
    "roof": ("roof", 1.0),
    "stone": ("stone", 1.0),
    "stone_dark": ("stone", 1.0),
    "brick": ("brick", 1.0),
    "soil": ("speckle", 1.0),
    "green": ("speckle", 1.0),
    "metal": ("metal", 2.0),
}

_PATTERN_SEEDS = {"wood": 11, "roof": 22, "stone": 33, "brick": 44,
                  "speckle": 55, "metal": 66}
_patterns = {}


def _pattern_image(name):
    """32x32 nearest-neighbour grey multiplier tile for one family."""
    img = _patterns.get(name)
    if img is not None:
        return img
    n = 32
    rng = np.random.default_rng(_PATTERN_SEEDS[name])
    y, x = np.mgrid[0:n, 0:n]
    j = rng.random((n, n))
    if name == "wood":
        v = rng.random(n // 8)[x // 8]
        v = np.where(x % 8 == 0, v * 0.7, v)
    elif name == "roof":
        v = rng.random(n // 8)[y // 8]
        v = np.where(y % 8 == 0, v * 0.72, v)
    elif name == "stone":
        v = rng.random((n // 16, n // 16))[y // 16, x // 16]
        v = np.where((x % 16 == 0) | (y % 16 == 0), v * 0.7, v)
    elif name == "brick":
        off = ((y // 4) % 2) * 4
        v = rng.random((8, 8))[(y // 4) % 8, ((x + off) // 8) % 8]
        v = np.where((y % 4 == 0) | ((x + off) % 8 == 0), v * 0.65, v)
    elif name == "metal":
        v = 1.0 - 0.08 * j
    else:
        v = 1.0 - 0.18 * j
    v = np.clip(v * (1.0 + 0.05 * (j - 0.5)), 0.5, 1.0)
    img = bpy.data.images.new(f"pat_{name}", n, n)
    img.colorspace_settings.name = "Non-Color"
    arr = np.empty((n * n, 4), dtype=np.float32)
    arr[:, 0] = v.ravel()
    arr[:, 1] = v.ravel()
    arr[:, 2] = v.ravel()
    arr[:, 3] = 1.0
    img.pixels.foreach_set(arr.ravel())
    img.pack()
    _patterns[name] = img
    return img


def _add_surface(mat, rgb, pattern, freq):
    """Triplanar grey tile multiplied into the base colour, plus bump."""
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = nodes.get("Principled BSDF")
    geo = nodes.new("ShaderNodeNewGeometry")
    img = _pattern_image(pattern)
    sepn = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geo.outputs["Normal"], sepn.inputs[0])
    absn = []
    for i in range(3):
        a = nodes.new("ShaderNodeMath")
        a.operation = "ABSOLUTE"
        links.new(sepn.outputs[i], a.inputs[0])
        absn.append(a)
    s1 = nodes.new("ShaderNodeMath")
    s1.operation = "ADD"
    links.new(absn[0].outputs[0], s1.inputs[0])
    links.new(absn[1].outputs[0], s1.inputs[1])
    s2 = nodes.new("ShaderNodeMath")
    s2.operation = "ADD"
    links.new(s1.outputs[0], s2.inputs[0])
    links.new(absn[2].outputs[0], s2.inputs[1])

    sepP = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geo.outputs["Position"], sepP.inputs[0])

    def sample(ix, iy):
        mx = nodes.new("ShaderNodeMath")
        mx.operation = "MULTIPLY"
        mx.inputs[1].default_value = freq
        links.new(sepP.outputs[ix], mx.inputs[0])
        my = nodes.new("ShaderNodeMath")
        my.operation = "MULTIPLY"
        my.inputs[1].default_value = freq
        links.new(sepP.outputs[iy], my.inputs[0])
        c = nodes.new("ShaderNodeCombineXYZ")
        links.new(mx.outputs[0], c.inputs[0])
        links.new(my.outputs[0], c.inputs[1])
        t = nodes.new("ShaderNodeTexImage")
        t.image = img
        t.interpolation = "Closest"
        t.extension = "REPEAT"
        links.new(c.outputs[0], t.inputs[0])
        return t

    tx = sample("Y", "Z")
    ty = sample("X", "Z")
    tz = sample("X", "Y")
    d1 = nodes.new("ShaderNodeMath")
    d1.operation = "ADD"
    links.new(absn[0].outputs[0], d1.inputs[0])
    links.new(absn[1].outputs[0], d1.inputs[1])
    f1 = nodes.new("ShaderNodeMath")
    f1.operation = "DIVIDE"
    links.new(absn[0].outputs[0], f1.inputs[0])
    links.new(d1.outputs[0], f1.inputs[1])
    m1 = nodes.new("ShaderNodeMixRGB")
    links.new(tx.outputs[0], m1.inputs[1])
    links.new(ty.outputs[0], m1.inputs[2])
    links.new(f1.outputs[0], m1.inputs[0])
    m2 = nodes.new("ShaderNodeMixRGB")
    links.new(m1.outputs[0], m2.inputs[1])
    links.new(tz.outputs[0], m2.inputs[2])
    links.new(absn[2].outputs[0], m2.inputs[0])
    mult = nodes.new("ShaderNodeMixRGB")
    mult.blend_type = "MULTIPLY"
    mult.inputs[0].default_value = 1.0
    mult.inputs[1].default_value = (*rgb, 1.0)
    links.new(m2.outputs[0], mult.inputs[2])
    links.new(mult.outputs[0], bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    links.new(m2.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def material(colour):
    """Return the shared flat material for a palette colour name."""
    mat = _materials.get(colour)
    if mat is not None:
        return mat
    rgb = PALETTE[colour]
    mat = bpy.data.materials.new(colour)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95
    if colour == "glass":
        # Pane glass: tinted, low roughness, alpha blended so rooms read
        # through it instead of showing a solid card.
        bsdf.inputs["Roughness"].default_value = 0.12
        bsdf.inputs["Alpha"].default_value = 0.22
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        elif hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    if colour in SURFACE_FAMILIES:
        _add_surface(mat, rgb, *SURFACE_FAMILIES[colour])
    _materials[colour] = mat
    return mat


def emission_material(colour, strength=6.0):
    """Return a glowing material for fire, lanterns and lamps.

    The cache key includes the strength, so two strengths for one colour
    stay separate. read_factory_settings purges datablocks, so call
    reset_materials() after a scene reset in the same Blender session.
    """
    name = f"{colour}_glow_{strength}"
    mat = _materials.get(name)
    if mat is not None:
        return mat
    rgb = PALETTE[colour]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*rgb, 1.0)
    emit.inputs["Strength"].default_value = strength
    out = nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    _materials[name] = mat
    return mat


def _finish(obj, colour, glow=False, glow_strength=6.0):
    """Apply one material and flat shading to one object."""
    obj.data.materials.append(
        emission_material(colour, glow_strength) if glow else material(colour))
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_flat()
    obj.select_set(False)
    return obj


def box(name, location, size, colour, rotation=(0.0, 0.0, 0.0), glow=False,
        glow_strength=6.0):
    """Add one axis-scaled box at location with size in metres."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location,
                                    rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.context.view_layer.update()
    return _finish(obj, colour, glow, glow_strength)


def cut(obj, location, size):
    """Boolean-punch a box hole through an existing object."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    cutter = bpy.context.active_object
    cutter.name = obj.name + "_cutter"
    cutter.scale = size
    bpy.context.view_layer.update()
    mod = obj.modifiers.new(name="hole", type="BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    mod.solver = "EXACT"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_flat()
    return obj


def cut_cylinder(obj, location, radius, depth, rotation=(0.0, 0.0, 0.0)):
    """Boolean-punch a cylindrical hole through an existing object."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius,
                                        depth=depth, location=location,
                                        rotation=rotation)
    cutter = bpy.context.active_object
    cutter.name = obj.name + "_cutter"
    bpy.context.view_layer.update()
    mod = obj.modifiers.new(name="hole", type="BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    mod.solver = "EXACT"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_flat()
    return obj


def cylinder(name, location, radius, depth, colour,
             rotation=(0.0, 0.0, 0.0), vertices=10, glow=False):
    """Add one low-segment cylinder, the chunky OSRS way."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                        depth=depth, location=location,
                                        rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj, colour, glow)


def sphere(name, location, radius, colour, segments=10, rings=6, glow=False):
    """Add one low-poly sphere."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings,
                                         radius=radius, location=location)
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj, colour, glow)


def tri_prism(name, points_a, points_b, colour):
    """Add one triangular prism between two parallel triangles.

    points_a and points_b are (x, y, z) triples of the two end faces.
    The prism spans the vector from the a-triangle centre to the
    b-triangle centre. Used for gable ends and wedges.
    """
    mesh = bpy.data.meshes.new(name)
    verts = [tuple(p) for p in points_a] + [tuple(p) for p in points_b]
    faces = [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    mesh.from_pydata(verts, [], faces)
    mesh.validate()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return _finish(obj, colour)


# ---------------------------------------------------------------- props

def barrel(name, location, colour="wood_mid", radius=0.32, height=0.8):
    """A chunky barrel: low-segment body with two dark rim rings."""
    x, y, z = location
    body = cylinder(name, (x, y, z + height / 2.0), radius, height, colour,
                    vertices=10)
    for i, ring_z in enumerate((z + 0.12, z + height - 0.12)):
        cylinder(f"{name}_rim{i}", (x, y, ring_z), radius * 1.06, 0.05,
                 "wood_dark", vertices=10)
    return body


def stool(name, location):
    """A three-legged stool: round top on a centre post."""
    x, y, z = location
    top = cylinder(f"{name}_top", (x, y, z + 0.45), 0.20, 0.06, "wood_light",
                   vertices=8)
    cylinder(f"{name}_leg", (x, y, z + 0.22), 0.06, 0.44, "wood_dark",
             vertices=6)
    return top


def round_table(name, location, radius=0.55, height=0.78):
    """A round table: thick top on a chunky centre post and foot."""
    x, y, z = location
    cylinder(f"{name}_top", (x, y, z + height), radius, 0.07, "wood_light",
             vertices=10)
    cylinder(f"{name}_post", (x, y, z + height / 2.0), 0.08, height,
             "wood_dark", vertices=6)
    cylinder(f"{name}_foot", (x, y, z + 0.04), 0.28, 0.08, "wood_dark",
             vertices=8)


def bottle(name, location, tint):
    """A small bottle for the back-bar shelves."""
    x, y, z = location
    cylinder(name, (x, y, z + 0.11), 0.035, 0.22, tint, vertices=6)
    cylinder(f"{name}_neck", (x, y, z + 0.245), 0.015, 0.05, tint,
             vertices=5)


def tankard(name, location, colour="wood_dark"):
    """A small tankard: chunky cylinder body with a side handle."""
    x, y, z = location
    cylinder(f"{name}_body", (x, y, z + 0.05), 0.045, 0.10, colour,
             vertices=8)
    box(f"{name}_handle", (x + 0.06, y, z + 0.05), (0.03, 0.03, 0.06),
        "wood_dark")


def lantern(name, location, energy=25.0):
    """A hanging lantern: glowing box on a short rod, plus a light.

    Returns the object name of the glowing box.
    """
    x, y, z = location
    cylinder(f"{name}_rod", (x, y, z + 0.25), 0.012, 0.5, "metal",
             vertices=5)
    box(f"{name}_body", (x, y, z), (0.14, 0.14, 0.20), "lantern", glow=True,
        glow_strength=1.0)
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        box(f"{name}_post_{sx}{sy}", (x + sx * 0.075, y + sy * 0.075, z),
            (0.025, 0.025, 0.24), "wood_dark")
    box(f"{name}_base", (x, y, z - 0.13), (0.18, 0.18, 0.04), "metal")
    box(f"{name}_cap", (x, y, z + 0.13), (0.18, 0.18, 0.04), "metal")
    light_data = bpy.data.lights.new(f"{name}_light", "POINT")
    light_data.energy = energy
    light_data.color = (1.0, 0.60, 0.30)
    light_data.shadow_soft_size = 0.10
    light = bpy.data.objects.new(f"{name}_light", light_data)
    light.location = (x, y, z)
    bpy.context.collection.objects.link(light)
    return f"{name}_body"


def window(prefix, cx, cy, cz, glass_w, glass_h, *, frame_t=0.08,
           frame_d=0.10, glass_t=0.05, out=0.11):
    """Glass pane plus a four-bar frame standing on the outside wall face.

    cx, cy, cz is the wall centreline; the frame sits on the -y side. The
    head and sill span the full frame width and the stiles span the gap
    between them, so no two bars share a face and no corner z-fights.
    Returns the frame outer half-width, for callers that must keep clear
    of the opening.
    """
    y_f = cy - out
    box(f"{prefix}_glass", (cx, cy, cz), (glass_w, glass_t, glass_h), "glass")
    half_w = glass_w / 2.0 + frame_t
    for part, dz in (("t", (glass_h + frame_t) / 2.0),
                     ("b", -(glass_h + frame_t) / 2.0)):
        box(f"{prefix}_frame_{part}", (cx, y_f, cz + dz),
            (2.0 * half_w, frame_d, frame_t), "wood_dark")
    for part, dx in (("w", -(glass_w + frame_t) / 2.0),
                     ("e", (glass_w + frame_t) / 2.0)):
        box(f"{prefix}_frame_s{part}", (cx + dx, y_f, cz),
            (frame_t, frame_d, glass_h), "wood_dark")
    return half_w