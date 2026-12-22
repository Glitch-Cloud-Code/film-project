"""Old School RuneScape style helpers for Blender world building.

The OSRS look: low-poly chunky geometry, flat shading, plain saturated
colours, no textures. Every helper here creates one object with one
material and forces flat shading, so scenes stay consistent.

World units are metres. Z is up. Run inside Blender headless:
  blender.exe --background --python some_scene.py
"""

import bpy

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
    "brass":      (0.62, 0.48, 0.20),
    "green":      (0.24, 0.42, 0.17),
    "soil":       (0.30, 0.24, 0.17),
    "fire":       (1.00, 0.45, 0.10),
    "lantern":    (1.00, 0.75, 0.35),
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


def lantern(name, location):
    """A hanging lantern: glowing box on a short rod, plus a light.

    Returns the object name of the glowing box.
    """
    x, y, z = location
    cylinder(f"{name}_rod", (x, y, z + 0.25), 0.012, 0.5, "metal",
             vertices=5)
    box(f"{name}_body", (x, y, z), (0.14, 0.14, 0.20), "lantern", glow=True,
        glow_strength=2.0)
    box(f"{name}_cap", (x, y, z + 0.13), (0.18, 0.18, 0.04), "metal")
    light_data = bpy.data.lights.new(f"{name}_light", "POINT")
    light_data.energy = 80.0
    light_data.color = (1.0, 0.72, 0.42)
    light_data.shadow_soft_size = 0.10
    light = bpy.data.objects.new(f"{name}_light", light_data)
    light.location = (x, y, z)
    bpy.context.collection.objects.link(light)
    return f"{name}_body"