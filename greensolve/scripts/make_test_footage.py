"""Build and render a test-footage scene in Blender.

Scene contents:
  - green backdrop wall, floor, two side walls
  - 13 AprilTag marker planes at known world positions (emission shaders)
  - a person model (downloaded GLB, procedural mannequin as fallback)
  - animated camera on an arc, three-point lighting
  - renders 90 frames at 1280x720 / 30 fps into the run folder

Also writes gt.json with per-frame camera matrices and tag corner points
in millimetres, for later solver validation.

Run headless:
  blender.exe --background --python scripts/make_test_footage.py

By default the script writes into the newest run folder under
data/test_footage. Options after a double dash:
  <N>            frame count, default 90
  --new-run      create the next numbered run folder
  --run=NAME     write into a named run folder
"""

import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import paths

try:
    DATA = paths.latest_run("test_footage")
except FileNotFoundError:
    DATA = paths.run_dir("test_footage", create=True)
TAG_DIR = os.path.join(DATA, "tags")
GLB = paths.asset("person.glb")

TAG_SIDE_MM = 300.0
H_MM = TAG_SIDE_MM / 2.0
H_M = TAG_SIDE_MM / 2000.0

# (tag id, centre mm, normal, up). Right vector r = up x normal.
# More tags than the minimum: the camera arc sees different subsets per
# frame, so a dense set keeps every frame well constrained and cuts the
# per-frame solve jitter.
TAGS = [
    (10, (-3000.0, 1000.0, 1500.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    (11, (3000.0, 2000.0, 1600.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    (12, (-2200.0, 2950.0, 1400.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    (13, (2000.0, 800.0, 2.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    (14, (-1500.0, 2950.0, 600.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    (15, (0.0, 2950.0, 2300.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    (16, (1500.0, 2950.0, 700.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    (17, (-3450.0, 1800.0, 900.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    (18, (3450.0, 1500.0, 2100.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    (19, (-1500.0, -600.0, 2.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    (20, (0.0, 1900.0, 2.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    (21, (700.0, 595.0, 300.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    (22, (700.0, 900.0, 602.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
]

N_FRAMES = 90
FPS = 30
RES_X, RES_Y = 1280, 720
LENS_MM = 35.0
SENSOR_MM = 36.0


def tag_frame(c_mm, normal, up):
    """Return (rotation matrix columns r,u,n, r vector) for a tag plane."""
    u = Vector(up)
    n = Vector(normal)
    r = u.cross(n)
    rot = Matrix((
        (r.x, u.x, n.x, 0.0),
        (r.y, u.y, n.y, 0.0),
        (r.z, u.z, n.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    return rot, r


def tag_corners(c_mm, r, up):
    """Corner points in millimetres, order TL, TR, BR, BL (image order)."""
    c = Vector(c_mm)
    u = Vector(up)
    rv = Vector(r)
    return [
        list(c + H_MM * u - H_MM * rv),
        list(c + H_MM * u + H_MM * rv),
        list(c - H_MM * u + H_MM * rv),
        list(c - H_MM * u - H_MM * rv),
    ]


def make_emission_material(name, image_path):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path)
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    out = nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(tex.outputs["Color"], emit.inputs["Color"])
    mat.node_tree.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def simple_material(name, rgb):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9
    return mat


def add_plane(name, location, rotation, size, mat):
    bpy.ops.mesh.primitive_plane_add(size=size, location=location,
                                     rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def build_room():
    green = simple_material("green_screen", (0.05, 0.55, 0.15))
    grey = simple_material("floor_grey", (0.35, 0.35, 0.38))
    wall = simple_material("wall_grey", (0.5, 0.5, 0.52))

    add_plane("backdrop", (0.0, 3.0, 2.5), (math.pi / 2, 0.0, 0.0), 12.0, green)
    add_plane("floor", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 12.0, grey)
    add_plane("wall_left", (-3.5, 0.0, 2.0), (0.0, math.pi / 2, 0.0), 12.0, wall)
    add_plane("wall_right", (3.5, 0.0, 2.0), (0.0, -math.pi / 2, 0.0), 12.0, wall)

    # A prop box carrying tags 21 (front) and 22 (top). Props can obstruct
    # other markers on the real set, so testing obstruction now is useful.
    prop_mat = simple_material("prop_grey", (0.45, 0.42, 0.40))
    bpy.ops.mesh.primitive_cube_add(size=0.6, location=(0.7, 0.9, 0.3))
    prop = bpy.context.active_object
    prop.name = "prop_box"
    prop.data.materials.append(prop_mat)

    layout = {}
    for tag_id, c_mm, normal, up in TAGS:
        rot, r = tag_frame(c_mm, normal, up)
        mat = make_emission_material(
            f"tag_{tag_id}", os.path.join(TAG_DIR, f"tag_{tag_id}.png"))
        bpy.ops.mesh.primitive_plane_add(size=1.0)
        obj = bpy.context.active_object
        obj.name = f"marker_{tag_id}"
        obj.matrix_world = (Matrix.Translation(Vector(c_mm) / 1000.0)
                            @ rot @ Matrix.Scale(2.0 * H_M, 4))
        obj.data.materials.append(mat)
        layout[str(tag_id)] = tag_corners(c_mm, r, up)
    return layout


def world_z_bounds(objs):
    lo, hi = 1e9, -1e9
    for obj in objs:
        for corner in obj.bound_box:
            z = (obj.matrix_world @ Vector(corner)).z
            lo = min(lo, z)
            hi = max(hi, z)
    return lo, hi


def import_person():
    """Import the GLB if present, else build a simple mannequin.

    Returns the root object used for animation.
    """
    if os.path.isfile(GLB) and os.path.getsize(GLB) > 10000:
        bpy.ops.import_scene.gltf(filepath=GLB)
        stray = bpy.data.objects.get("Icosphere")
        if stray is not None:
            bpy.data.objects.remove(stray)
        arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
        arm = arms[0]
        arm.name = "person_rig"
        skin_meshes = [o for o in bpy.data.objects
                       if o.type == "MESH" and o.parent is arm]
        lo, hi = world_z_bounds(skin_meshes)
        height = hi - lo
        if height > 0.01:
            factor = 1.75 / height
            arm.scale = (arm.scale.x * factor, arm.scale.y * factor,
                         arm.scale.z * factor)
            bpy.context.view_layer.update()
            lo, _ = world_z_bounds(skin_meshes)
            arm.location = (arm.location.x, arm.location.y,
                            arm.location.z - lo)
        # Pose source: keep the Walk track, drop its object-level channels
        # so the limbs walk in place while a parent empty carries the path.
        anim = arm.animation_data
        if anim is not None:
            anim.action = None
            for track in list(anim.nla_tracks):
                track.mute = track.name != "Walk"
            walk = next((t for t in anim.nla_tracks if t.name == "Walk"), None)
            if walk is not None:
                for strip in walk.strips:
                    length = max(strip.frame_end - strip.frame_start, 1)
                    strip.repeat = max(1, int(math.ceil(N_FRAMES / length)))
                    try:
                        bags = list(strip.channelbags)
                    except AttributeError:
                        bags = []
                    for bag in bags:
                        for fc in list(bag.fcurves):
                            if fc.data_path in ("location", "rotation_quaternion",
                                               "scale", "rotation_euler"):
                                bag.fcurves.remove(fc)
        bpy.context.view_layer.update()
        return arm, True

    # Fallback mannequin from primitives.
    skin = simple_material("skin", (0.75, 0.55, 0.45))
    cloth = simple_material("cloth", (0.2, 0.25, 0.5))
    root = bpy.data.objects.new("person_root", None)
    bpy.context.collection.objects.link(root)

    def part(name, kind, loc, mat, **kw):
        if kind == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(0, 0, 0))
        else:
            bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=1.0,
                                                location=(0, 0, 0))
        obj = bpy.context.active_object
        obj.name = name
        obj.parent = root
        obj.location = loc
        obj.scale = kw.get("scale", (0.1, 0.1, 0.1))
        obj.data.materials.append(mat)
        return obj

    part("torso", "cylinder", (0, 0, 1.15), cloth, scale=(0.16, 0.12, 0.30))
    part("head", "sphere", (0, 0, 1.62), skin, scale=(0.11, 0.11, 0.12))
    part("pelvis", "sphere", (0, 0, 0.82), cloth, scale=(0.15, 0.12, 0.12))
    for side, y in (("L", 0.20), ("R", -0.20)):
        part(f"arm_{side}", "cylinder", (0, y, 1.15), cloth,
             scale=(0.05, 0.05, 0.28))
    for side, y in (("L", 0.09), ("R", -0.09)):
        part(f"leg_{side}", "cylinder", (0, y, 0.42), cloth,
             scale=(0.06, 0.06, 0.40))
    return root, False


def animate_person(root, has_armature):
    """Move the person across the set.

    With a rig, the Walk clip drives the limbs in place and a parent empty
    carries the path. Without a rig, the mannequin root moves directly.
    """
    keys = [(1, (-1.6, 0.5)), (45, (-0.1, 0.6)), (90, (1.5, 0.5))]
    if has_armature:
        carrier = bpy.data.objects.new("person_root", None)
        bpy.context.collection.objects.link(carrier)
        root.parent = carrier
        # Face along the walking direction so the camera sees a profile.
        carrier.rotation_euler = (0.0, 0.0, -math.pi / 2)
        carrier.keyframe_insert("rotation_euler", frame=1)
        for frame, (x, y) in keys:
            carrier.location = (x, y, 0.0)
            carrier.keyframe_insert("location", frame=frame)
        return
    z0 = root.location.z
    for frame, (x, y) in keys:
        root.location = (x, y, z0)
        root.keyframe_insert("location", frame=frame)
    for frame, rz in ((1, 0.0), (50, 0.0), (62, -1.4), (90, -1.4)):
        root.rotation_euler = (0.0, 0.0, rz)
        root.keyframe_insert("rotation_euler", frame=frame)


def animate_camera(scene):
    cam_data = bpy.data.cameras.new("film_camera")
    cam_data.lens = LENS_MM
    cam_data.sensor_width = SENSOR_MM
    cam = bpy.data.objects.new("film_camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    centre = Vector((0.0, 0.5, 1.2))
    radius = 4.2
    matrices = []
    for frame in range(1, N_FRAMES + 1):
        t = (frame - 1) / (N_FRAMES - 1)
        theta = math.radians(-115.0 + 50.0 * t)
        pos = Vector((centre.x + radius * math.cos(theta),
                      centre.y + radius * math.sin(theta),
                      centre.z + 0.4))
        target = Vector((-1.6 + 3.1 * t, 0.5, 1.1))
        direction = target - pos
        quat = direction.to_track_quat("-Z", "Y")
        cam.location = pos
        cam.rotation_euler = quat.to_euler()
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_euler", frame=frame)
        matrices.append((Matrix.Translation(pos) @ quat.to_matrix().to_4x4()))
    return cam, matrices


def add_lights(scene):
    def aim(obj, target):
        d = Vector(target) - obj.location
        obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    sun_data = bpy.data.lights.new("key_sun", "SUN")
    sun_data.energy = 3.0
    sun_data.angle = math.radians(6.0)
    sun = bpy.data.objects.new("key_sun", sun_data)
    scene.collection.objects.link(sun)
    sun.location = (3.0, -3.0, 5.0)
    aim(sun, (0.0, 0.5, 1.0))

    fill_data = bpy.data.lights.new("fill_area", "AREA")
    fill_data.energy = 150.0
    fill_data.size = 2.0
    fill = bpy.data.objects.new("fill_area", fill_data)
    scene.collection.objects.link(fill)
    fill.location = (-2.5, -3.0, 3.0)
    aim(fill, (0.0, 0.5, 1.0))

    rim_data = bpy.data.lights.new("rim_area", "AREA")
    rim_data.energy = 80.0
    rim_data.size = 1.0
    rim = bpy.data.objects.new("rim_area", rim_data)
    scene.collection.objects.link(rim)
    rim.location = (0.5, 2.5, 2.5)
    aim(rim, (0.0, 0.5, 1.2))

    world = bpy.data.worlds.new("dark_world")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.01, 0.01, 0.015, 1.0)
    scene.world = world


def enable_gpu_render(scene):
    """Point Cycles at the GPU when one is available."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for ctype in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = ctype
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == ctype for d in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type in ("OPTIX", "CUDA")
            scene.cycles.device = "GPU"
            return ctype
    return None


def main():
    global N_FRAMES, DATA, TAG_DIR
    argv = sys.argv
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        for arg in rest:
            if arg == "--new-run":
                DATA = paths.run_dir("test_footage", create=True)
            elif arg.startswith("--run="):
                DATA = paths.run_dir("test_footage", arg.split("=", 1)[1])
            elif arg.isdigit():
                N_FRAMES = int(arg)
    TAG_DIR = os.path.join(DATA, "tags")
    os.makedirs(DATA, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    layout = build_room()
    root, has_armature = import_person()
    animate_person(root, has_armature)
    cam, cam_matrices = animate_camera(scene)
    add_lights(scene)

    scene.render.resolution_x = RES_X
    scene.render.resolution_y = RES_Y
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = N_FRAMES
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 24
        enable_gpu_render(scene)
    scene.render.image_settings.file_format = "PNG"
    os.makedirs(os.path.join(DATA, "frames"), exist_ok=True)
    scene.render.filepath = os.path.join(DATA, "frames", "frame_")

    gt = {
        "frames": [
            [[float(v) for v in row] for row in m] for m in cam_matrices
        ],
        "tags": layout,
        "intrinsics": {"focal_mm": LENS_MM, "sensor_width_mm": SENSOR_MM,
                       "width": RES_X, "height": RES_Y},
    }
    with open(os.path.join(DATA, "gt.json"), "w") as fh:
        json.dump(gt, fh, indent=1)

    print(f"rendering {N_FRAMES} frames ...")
    bpy.ops.render.render(animation=True)
    print("render done, frames written")


if __name__ == "__main__":
    main()