"""Import TripoSG-generated meshes and restyle them to OSRS style.

TripoSG outputs detailed, smooth-shaded, multi-part GLB scenes in an
arbitrary unit scale. The OSRS look wants chunky low-poly geometry, flat
shading and one plain colour per prop. import_prop does the whole
conversion in one call:

  1. import the GLB and join its parts into a single mesh
  2. decimate down to a target face count
  3. move the mesh so its base centre sits on the object origin
  4. scale it to a target height in metres
  5. flat-shade it and give it one palette material (optionally glowing)
  6. place, rotate and optionally add a point light

Positions are metres, Z up, matching osrs_style helpers.
"""

import bpy

import osrs_style as S


def import_prop(name, glb_path, location, height, colour,
                rotation_z=0.0, faces=800, glow=False, glow_strength=2.0,
                light_energy=None):
    """Import one GLB prop, restyle it, and place it.

    height is the target world height in metres. faces caps the polygon
    count after decimation. glow applies the emissive lantern material and,
    when light_energy is set, adds a warm point light at the prop.
    Returns the placed object.
    """
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=glb_path)
    imported = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    if not imported:
        raise RuntimeError(f"no mesh in {glb_path}")

    bpy.ops.object.select_all(action="DESELECT")
    for o in imported:
        o.select_set(True)
    bpy.context.view_layer.objects.active = imported[0]
    if len(imported) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name

    # Decimate to the face cap.
    cur = len(obj.data.polygons)
    if faces > 0 and cur > faces:
        mod = obj.modifiers.new("decimate", "DECIMATE")
        mod.ratio = faces / cur
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Recenter the mesh so the base centre is the origin.
    coords = [v.co for v in obj.data.vertices]
    min_z = min(c.z for c in coords)
    cx = (min(c.x for c in coords) + max(c.x for c in coords)) / 2.0
    cy = (min(c.y for c in coords) + max(c.y for c in coords)) / 2.0
    height_units = max(c.z for c in coords) - min_z
    for v in obj.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= min_z

    scale = height / height_units if height_units > 0 else 1.0
    obj.scale = (scale, scale, scale)
    # Bake the yaw into the mesh: object-level rotation did not survive
    # the join/decimate path reliably, and props must face the right way.
    if rotation_z:
        import math
        c, s = math.cos(rotation_z), math.sin(rotation_z)
        for v in obj.data.vertices:
            x, y = v.co.x, v.co.y
            v.co.x = c * x - s * y
            v.co.y = s * x + c * y
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.location = location

    # One material, flat shading.
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_flat()
    obj.data.materials.clear()
    if glow:
        obj.data.materials.append(
            S.emission_material("lantern", glow_strength))
    else:
        obj.data.materials.append(S.material(colour))

    if light_energy is not None:
        light_data = bpy.data.lights.new(f"{name}_light", "POINT")
        light_data.energy = light_energy
        light_data.color = (1.0, 0.72, 0.42)
        light_data.shadow_soft_size = 0.08
        # The scene already sits near EEVEE's shadow buffer limit; the
        # prop light contributes colour, not cast shadows.
        light_data.use_shadow = False
        light = bpy.data.objects.new(f"{name}_light", light_data)
        light.location = (location[0], location[1], location[2] + height * 0.6)
        bpy.context.collection.objects.link(light)

    obj.select_set(False)
    return obj