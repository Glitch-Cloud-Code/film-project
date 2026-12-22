r"""Import the test footage into a Blender scene with the matched camera.

This is the bridge from the solver output into Blender. It reads the
solved camera poses and builds a scene that a person can open and check.

Run headless with Blender 5.2:
  D:\Blender\blender.exe --background --python scripts/import_test_footage.py

It reads from the newest run folder under data/test_footage:
  test_camera.csv   solved camera poses (frame, rvec, centre mm, ok flag)
  gt.json           ground-truth camera matrices and surveyed tag corners
  test_footage.mp4  the rendered clip to place in the scene
  tags/*.png        the four tag images for the 3D markers

It writes:
  test_footage_scene.blend   the scene, ready to open in Blender
  check_frames/check_NNN.png alignment renders (footage + 3D markers)

The scene camera uses the intrinsics stored in gt.json, so it matches the
test footage exactly. Real Pocket 3 footage uses different intrinsics.

What the scene contains:
  - a camera keyed from the solved poses (test_camera.csv), optionally
    smoothed over a window to remove per-frame solve jitter
  - 13 3D marker quads built from the surveyed tag corners (gt.json)
  - the footage as a movie clip, in the VSE and in the compositor
  - room geometry, three-point lights and a static person
  - a footage card that faces the camera and shows the CorridorKey
    keyed sequence when the keyed frames exist, else the raw clip
  - a labelled compositor group: the footage plate behind, the 3D marker
    layer in front. The alpha used by the over node comes from the 3D
    render layer (transparent film), not from the footage. On real
    footage its keyed alpha will replace the opaque plate.

Film is transparent, so the 3D render is only the markers. The aligned
check renders hide the set geometry so the footage plate stays visible
behind the markers; the mute variants keep it visible. Muting the plate
node shows the 3D scene alone; muting the 3D layer node shows the
footage alone. If a marker lands on its tag in the footage, the camera
solve is aligned.
"""

import argparse
import csv
import glob
import json
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import paths

DATA = paths.run_dir("test_footage")
CSV_PATH = os.path.join(DATA, "test_camera.csv")
GT_PATH = os.path.join(DATA, "gt.json")
MP4_PATH = os.path.join(DATA, "test_footage.mp4")
GLB_PATH = paths.asset("person.glb")
KEYED_DIR = os.path.join(DATA, "corridorkey_out")
TAG_DIR = os.path.join(DATA, "tags")
CHECK_DIR = os.path.join(DATA, "check_frames")
SCENE_PATH = os.path.join(DATA, "test_footage_scene.blend")


def set_run(name):
    """Point every path constant at a named run folder."""
    global DATA, CSV_PATH, GT_PATH, MP4_PATH, KEYED_DIR, TAG_DIR, CHECK_DIR
    global SCENE_PATH
    DATA = paths.run_dir("test_footage", name)
    CSV_PATH = os.path.join(DATA, "test_camera.csv")
    GT_PATH = os.path.join(DATA, "gt.json")
    MP4_PATH = os.path.join(DATA, "test_footage.mp4")
    KEYED_DIR = os.path.join(DATA, "corridorkey_out")
    TAG_DIR = os.path.join(DATA, "tags")
    CHECK_DIR = os.path.join(DATA, "check_frames")
    SCENE_PATH = os.path.join(DATA, "test_footage_scene.blend")

# Scene frames to render for the alignment check. Chosen solved frames.
CHECK_FRAMES = (1, 45, 75)


def rodrigues(rvec):
    """Rotation matrix from an OpenCV rotation vector."""
    w = float(np.linalg.norm(rvec))
    if w < 1e-12:
        return np.eye(3)
    k = np.asarray(rvec, dtype=np.float64) / w
    K = np.array([[0.0, -k[2], k[1]],
                  [k[2], 0.0, -k[0]],
                  [-k[1], k[0], 0.0]])
    return np.eye(3) + math.sin(w) * K + (1.0 - math.cos(w)) * (K @ K)


def read_solve():
    """Return {scene_frame: (rvec, centre_metres)} for solved frames."""
    poses = {}
    with open(CSV_PATH, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["ok"] != "True":
                continue
            rvec = np.array([float(row["rvec_x"]), float(row["rvec_y"]),
                             float(row["rvec_z"])])
            centre_m = np.array([float(row["cx_mm"]), float(row["cy_mm"]),
                                 float(row["cz_mm"])]) / 1000.0
            poses[int(row["frame"]) + 1] = (rvec, centre_m)
    return poses


def read_gt():
    """Return the ground-truth dict from gt.json."""
    with open(GT_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def smooth_poses(poses, window):
    """Uniform temporal filter over the solved poses.

    Replaces each pose with the mean of its solved neighbours within the
    window. This removes per-frame solve jitter while keeping the camera
    on the true path, because the path is smooth and the noise is not.
    Returns (smoothed poses, max deviation from the raw solve).
    """
    frames = sorted(poses)
    if window <= 1 or len(frames) < 3:
        return poses, 0.0
    # The window counts solved neighbours. A gap from a failed frame
    # widens the window in scene frames; at full solve rate the two agree.
    idx = {f: i for i, f in enumerate(frames)}
    half = window // 2
    out = {}
    max_delta = 0.0
    for f in frames:
        i = idx[f]
        sel = frames[max(0, i - half):min(len(frames), i + half + 1)]
        rv = np.mean([poses[g][0] for g in sel], axis=0)
        centre = np.mean([poses[g][1] for g in sel], axis=0)
        out[f] = (rv, centre)
        raw_rv, raw_centre = poses[f]
        max_delta = max(max_delta,
                        float(np.linalg.norm(centre - raw_centre)),
                        float(np.linalg.norm(rv - raw_rv)))
    return out, max_delta


def jitter_score(poses):
    """Mean second difference of camera centres: a jitter measure."""
    frames = sorted(poses)
    if len(frames) < 3:
        return 0.0
    second = []
    for i in range(1, len(frames) - 1):
        p_prev = poses[frames[i - 1]][1]
        p_now = poses[frames[i]][1]
        p_next = poses[frames[i + 1]][1]
        second.append(float(np.linalg.norm(p_prev - 2.0 * p_now + p_next)))
    return float(np.mean(second))


def blender_matrix(rvec, centre_m):
    """Build a Blender camera world matrix from an OpenCV solve result.

    Verified conventions (test footage, against gt.json):
      - csv row N is the solve of footage frame N+1 (gt index N), so the
        camera is keyed at scene frame N+1 (see read_solve).
      - rvec is the OpenCV world->camera rotation vector; the camera
        centre in metres is cx/cy/cz divided by 1000.
    """
    R = rodrigues(rvec)
    right = R.T[:, 0]
    down = R.T[:, 1]
    forward = R.T[:, 2]
    return Matrix((
        (right[0], -down[0], -forward[0], centre_m[0]),
        (right[1], -down[1], -forward[1], centre_m[1]),
        (right[2], -down[2], -forward[2], centre_m[2]),
        (0.0, 0.0, 0.0, 1.0),
    ))


def build_camera(scene, poses, intrinsics):
    """Create the scene camera and key it from the solved poses."""
    cam_data = bpy.data.cameras.new("solved_cam")
    cam_data.lens = intrinsics["focal_mm"]
    cam_data.sensor_width = intrinsics["sensor_width_mm"]
    cam = bpy.data.objects.new("solved_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    # Blender gotcha: keyframing rotation_quaternion while rotation_mode is
    # XYZ leaves the rotation stuck at the base value. QUATERNION mode makes
    # the quaternion channels authoritative.
    cam.rotation_mode = "QUATERNION"

    for frame in sorted(poses):
        rvec, centre_m = poses[frame]
        cam.matrix_world = blender_matrix(rvec, centre_m)
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_quaternion", frame=frame)
    return cam


def check_camera_against_gt(poses, gt):
    """Compare the converted solve poses to the ground-truth matrices."""
    worst_pos = 0.0
    worst_rot = 0.0
    checked = 0
    for frame, (rvec, centre_m) in poses.items():
        gt_m = np.array(gt["frames"][frame - 1], dtype=np.float64)
        c_gt = gt_m[:3, 3]
        pos_err = float(np.linalg.norm(centre_m - c_gt))
        rw = gt_m[:3, :3]
        r_gt = np.stack([rw[:, 0], -rw[:, 1], -rw[:, 2]], axis=0)
        r_solve = rodrigues(rvec)
        angle = np.arccos(np.clip(
            (np.trace(r_solve.T @ r_gt) - 1.0) / 2.0, -1.0, 1.0))
        worst_pos = max(worst_pos, pos_err)
        worst_rot = max(worst_rot, float(np.degrees(angle)))
        checked += 1
    print(f"camera check over {checked} frames: "
          f"max position error {worst_pos * 1000.0:.1f} mm, "
          f"max rotation error {worst_rot:.3f} deg")


def build_markers(scene, gt):
    """Build one quad per surveyed tag, textured with its tag image."""
    objects = []
    for tag_id, corners_mm in gt["tags"].items():
        verts = [tuple(np.array(c, dtype=np.float64) / 1000.0)
                 for c in corners_mm]
        mesh = bpy.data.meshes.new(f"marker_{tag_id}")
        mesh.from_pydata(verts, [], [[0, 1, 2, 3]])
        mesh.update()

        uv_layer = mesh.uv_layers.new(name="UVMap")
        # Corner order in gt.json is TL, TR, BR, BL. Map to image UVs.
        corner_uv = ((0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0))
        for poly in mesh.polygons:
            for i, loop_index in enumerate(poly.loop_indices):
                uv_layer.data[loop_index].uv = corner_uv[i]

        obj = bpy.data.objects.new(f"marker_{tag_id}", mesh)
        scene.collection.objects.link(obj)

        mat = bpy.data.materials.new(f"tagmat_{tag_id}")
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        nodes.clear()
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(
            os.path.join(TAG_DIR, f"tag_{tag_id}.png"))
        emit = nodes.new("ShaderNodeEmission")
        emit.inputs["Strength"].default_value = 1.0
        out = nodes.new("ShaderNodeOutputMaterial")
        mat.node_tree.links.new(tex.outputs["Color"], emit.inputs["Color"])
        mat.node_tree.links.new(emit.outputs["Emission"],
                                out.inputs["Surface"])
        obj.data.materials.append(mat)
        objects.append(obj)
    return objects


def _simple_material(name, rgb):
    """Flat diffuse material for set geometry."""
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9
    return mat


def build_room(scene):
    """Set geometry matching make_test_footage.py, plus two props.

    The 3D scene needs real geometry so the camera sees a room in the
    layout panel, not an empty void behind the markers.
    """
    green = _simple_material("green_screen", (0.05, 0.55, 0.15))
    grey = _simple_material("floor_grey", (0.35, 0.35, 0.38))
    wall = _simple_material("wall_grey", (0.5, 0.5, 0.52))
    prop = _simple_material("prop_grey", (0.45, 0.42, 0.40))

    def plane(name, location, rotation, size, mat):
        bpy.ops.mesh.primitive_plane_add(size=size, location=location,
                                         rotation=rotation)
        obj = bpy.context.active_object
        obj.name = name
        obj.data.materials.append(mat)
        return obj

    plane("backdrop", (0.0, 3.0, 2.5), (math.pi / 2, 0.0, 0.0), 12.0, green)
    plane("floor", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 12.0, grey)
    plane("wall_left", (-3.5, 0.0, 2.0), (0.0, math.pi / 2, 0.0), 12.0, wall)
    plane("wall_right", (3.5, 0.0, 2.0), (0.0, -math.pi / 2, 0.0), 12.0, wall)

    bpy.ops.mesh.primitive_cube_add(size=0.6, location=(0.7, 0.9, 0.3))
    box = bpy.context.active_object
    box.name = "prop_box"
    box.data.materials.append(prop)

    # The drum sits off the sight line from the solved camera arc to the
    # footage card. At (-2.2, 1.6) it stood in front of the card and the
    # keyed figure read as standing on the drum. (-1.2, 2.6) clears the
    # card ray at every check frame and stays clear of the person.
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=0.5,
                                        location=(-1.2, 2.6, 0.25))
    drum = bpy.context.active_object
    drum.name = "prop_drum"
    drum.data.materials.append(prop)


def add_lights(scene):
    """Three-point rig matching make_test_footage.py so the room is lit.

    Without lights the Principled room surfaces render black and the
    no-plate view looks empty.
    """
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


def add_person(scene):
    """Static person at the set, scaled to 1.75 m, no animation.

    The imported action is dropped so the person stays frozen.
    """
    if not os.path.isfile(GLB_PATH) or os.path.getsize(GLB_PATH) < 10000:
        print("person.glb missing; skipped person")
        return None
    bpy.ops.import_scene.gltf(filepath=GLB_PATH)
    stray = bpy.data.objects.get("Icosphere")
    if stray is not None:
        bpy.data.objects.remove(stray)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    if not arms:
        print("person.glb has no armature; skipped person")
        return None
    arm = arms[0]
    arm.name = "person_rig"
    # Freeze the person: dropping the action keeps the rig static between
    # runs and away from any keyframe edits on other objects.
    if arm.animation_data is not None:
        arm.animation_data.action = None
    # The importer leaves empty end-bone nodes behind. They sit at the
    # source file's internal unit scale and read as spikes far outside
    # the room. A static person needs none of them.
    def remove_empties(parent):
        for child in list(parent.children):
            if child.type == "EMPTY":
                remove_empties(child)
                bpy.data.objects.remove(child, do_unlink=True)
    remove_empties(arm)
    # The bone display keeps the source units, so it does not match the
    # skinned mesh. Hide the armature in the viewport; the armature
    # modifier keeps deforming the meshes regardless.
    arm.hide_set(True)
    skin = [o for o in bpy.data.objects
            if o.type == "MESH" and o.parent is arm]
    lo, hi = 1e9, -1e9
    for obj in skin:
        for corner in obj.bound_box:
            z = (obj.matrix_world @ Vector(corner)).z
            lo, hi = min(lo, z), max(hi, z)
    height = hi - lo
    if height > 0.01:
        factor = 1.75 / height
        arm.scale = arm.scale * factor
        bpy.context.view_layer.update()
        lo = min((obj.matrix_world @ Vector(c)).z
                 for obj in skin for c in obj.bound_box)
        arm.location = (arm.location.x, arm.location.y, arm.location.z - lo)
    arm.location.x += 0.2
    arm.location.y += 0.6
    print(f"person placed at ({arm.location.x:.2f}, {arm.location.y:.2f})")
    return arm


def _latest_keyed_folder():
    """Return the newest CorridorKey render folder under KEYED_DIR."""
    if not os.path.isdir(KEYED_DIR):
        return None
    renders = []
    for name in os.listdir(KEYED_DIR):
        full = os.path.join(KEYED_DIR, name)
        match = re.fullmatch(r"Render (\d+)", name)
        if match and os.path.isdir(full):
            renders.append((int(match.group(1)), full))
    if not renders:
        return None
    return max(renders)[1]


def add_footage_card(scene):
    """Billboard plane showing the keyed sequence, else the raw clip.

    The card makes the footage visible inside the 3D scene, so the layout
    panel shows what was shot without the compositor overlay. A billboard
    constraint keeps it facing the active camera.
    """
    folder = _latest_keyed_folder()
    if folder:
        frames = sorted(glob.glob(os.path.join(folder, "*.exr")))
        if frames:
            # CorridorKey writes premultiplied alpha; the card material
            # un-premultiplies it in the shader (see below).
            # A SEQUENCE source walks sibling frames by filename pattern.
            image = bpy.data.images.load(frames[0], check_existing=True)
            image.source = "SEQUENCE"
            alpha = True
            source = "corridorkey sequence"
        else:
            folder = None
    if not folder:
        movieclip = bpy.data.movieclips.load(MP4_PATH, check_existing=True)
        image = bpy.data.images.new("footage_raw", 16, 9)
        image.source = "MOVIE"
        image.filepath = MP4_PATH
        alpha = False
        source = "raw clip"

    bpy.ops.mesh.primitive_plane_add(size=1.8, location=(-2.6, 2.2, 1.2),
                                     rotation=(math.pi / 2, 0.0, 0.0))
    card = bpy.context.active_object
    card.name = "footage_card"
    # Blender 5.x has no billboard constraint. Track the scene camera with
    # the plane normal (local Z) pointed at it, so the card faces the
    # camera from any position.
    con = card.constraints.new("TRACK_TO")
    con.target = scene.camera
    con.track_axis = "TRACK_Z"
    con.up_axis = "UP_Y"

    mat = bpy.data.materials.new("footage_card_mat")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    bsdf = nodes["Principled BSDF"]
    if alpha:
        # CorridorKey writes premultiplied alpha: the stored colour is
        # already colour * alpha. Principled assumes straight alpha, so
        # the raw colour darkens every edge. Un-premultiply in the shader
        # instead of accepting the halo: divide each channel by alpha,
        # guarded against zero so transparent pixels stay finite.
        sep = nodes.new("ShaderNodeSeparateColor")
        guard = nodes.new("ShaderNodeMath")
        guard.operation = "MAXIMUM"
        guard.inputs[1].default_value = 0.001
        comb = nodes.new("ShaderNodeCombineColor")
        # The 5.2 Separate Color node exposes Red, Green and Blue only,
        # so the guard takes alpha straight from the texture node.
        links.new(tex.outputs["Color"], sep.inputs["Color"])
        links.new(tex.outputs["Alpha"], guard.inputs[0])
        for channel in ("Red", "Green", "Blue"):
            div = nodes.new("ShaderNodeMath")
            div.operation = "DIVIDE"
            links.new(sep.outputs[channel], div.inputs[0])
            links.new(guard.outputs["Value"], div.inputs[1])
            links.new(div.outputs["Value"], comb.inputs[channel])
        links.new(comb.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        try:
            mat.surface_render_method = "BLENDED"
        except AttributeError:
            mat.blend_method = "BLEND"
    else:
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    card.data.materials.append(mat)
    print(f"footage card added from {source}")
    return card


def build_footage(scene):
    """Load the clip as a MovieClip and add a VSE strip for playback."""
    movieclip = bpy.data.movieclips.load(MP4_PATH)
    print(f"movieclip: {movieclip.name} fps={movieclip.fps} "
          f"frames={movieclip.frame_duration}")

    try:
        scene.sequence_editor_create()
        editor = scene.sequence_editor
        strip = editor.strips.new_movie("test_footage", MP4_PATH,
                                        channel=1, frame_start=1)
        print(f"VSE strip added: {strip.name}")
    except Exception as exc:
        print(f"VSE strip skipped: {exc}")
    return movieclip


def build_compositor(scene, movieclip):
    """Blend the 3D markers over the footage in the compositor.

    Blender 5.x has no Composite node. The node group carries an
    interface output socket, and a Group Output node feeds the render.
    Every node carries a label so the graph reads as three plain steps:
    plate, 3D layer, over. Returns a dict of the named nodes.
    """
    group = bpy.data.node_groups.new("FootagePlateAndMarkers",
                                     "CompositorNodeTree")
    scene.compositing_node_group = group

    group.interface.new_socket(name="Image", in_out='OUTPUT',
                                socket_type='NodeSocketColor')

    movie_node = group.nodes.new("CompositorNodeMovieClip")
    movie_node.clip = movieclip
    movie_node.name = "footage_plate"
    movie_node.label = "1 FOOTAGE PLATE (mute = 3D scene only)"

    render_node = group.nodes.new("CompositorNodeRLayers")
    render_node.name = "three_d_layer"
    render_node.label = "2 3D LAYER: markers, alpha from transparent film"

    over_node = group.nodes.new("CompositorNodeAlphaOver")
    over_node.name = "markers_over_plate"
    over_node.label = "3 OVER: markers on top of the plate"

    out_node = group.nodes.new("NodeGroupOutput")
    out_node.name = "render_out"

    # Footage behind, 3D markers in front. The alpha channel of the over
    # node comes from the 3D layer, not from the footage.
    group.links.new(movie_node.outputs["Image"], over_node.inputs[0])
    group.links.new(render_node.outputs["Image"], over_node.inputs[1])
    group.links.new(over_node.outputs["Image"], out_node.inputs[0])

    # If a link is ever removed, the over node falls back to these socket
    # defaults: opaque black plate, transparent 3D layer. A muted node
    # contributes its own default output instead of these.
    over_node.inputs[0].default_value = (0.0, 0.0, 0.0, 1.0)
    over_node.inputs[1].default_value = (0.0, 0.0, 0.0, 0.0)

    scene.render.use_compositing = True
    # Render the overlay through the compositor. The VSE strip is kept for
    # playback only; a sequencer render would put the opaque movie on top
    # and cover the 3D markers.
    scene.render.use_sequencer = False
    return {"plate": movie_node, "layer": render_node,
            "over": over_node, "out": out_node, "group": group}


def set_engine(scene):
    """Prefer EEVEE, fall back to Cycles on GPU."""
    for name in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = name
            print(f"render engine: {name}")
            return
        except TypeError:
            continue
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = True
    except Exception:
        pass
    print("render engine: CYCLES (GPU)")


_SET_OBJECTS = ("backdrop", "floor", "wall_left", "wall_right",
                "prop_box", "prop_drum", "footage_card")


def _hide_set_geometry():
    """Hide room, props, person and card for the render. Returns them."""
    hidden = [bpy.data.objects[n] for n in _SET_OBJECTS
              if bpy.data.objects.get(n)]
    rig = bpy.data.objects.get("person_rig")
    if rig is not None:
        hidden.append(rig)
        hidden.extend(o for o in bpy.data.objects if o.parent is rig)
    for obj in hidden:
        obj.hide_render = True
    return hidden


def _show_set_geometry(hidden):
    for obj in hidden:
        obj.hide_render = False


def render_checks(scene, nodes):
    """Render alignment checks plus both mute variants at one frame.

    The aligned checks hide the set geometry, so the footage plate stays
    visible behind the markers and the alignment is readable. The mute
    variants keep the set visible: no_plate shows the 3D scene alone,
    no_overlay shows the plate alone.
    """
    os.makedirs(CHECK_DIR, exist_ok=True)
    scene.render.use_compositing = True

    hidden = _hide_set_geometry()
    for frame in CHECK_FRAMES:
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(CHECK_DIR, f"check_{frame:03d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered check frame {frame}")
    _show_set_geometry(hidden)

    frame = CHECK_FRAMES[len(CHECK_FRAMES) // 2]
    scene.frame_set(frame)
    nodes["plate"].mute = True
    scene.render.filepath = os.path.join(CHECK_DIR,
                                         f"check_{frame:03d}_no_plate.png")
    bpy.ops.render.render(write_still=True)
    nodes["plate"].mute = False
    nodes["layer"].mute = True
    scene.render.filepath = os.path.join(CHECK_DIR,
                                         f"check_{frame:03d}_no_overlay.png")
    bpy.ops.render.render(write_still=True)
    nodes["layer"].mute = False
    print(f"rendered mute variants for frame {frame}")


def parse_args():
    """Parse CLI options. Blender passes script args after '--'.

    Under Blender, sys.argv can also carry Blender's own command line.
    Only the arguments after '--' belong to this script. Without a '--'
    separator the script runs with defaults.
    """
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Import test footage.")
    parser.add_argument("--smooth", type=int, default=7,
                        help="temporal smoothing window in frames; 1 = off")
    parser.add_argument("--run", default=None,
                        help="run folder name, default the newest run")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    if args.run is not None:
        set_run(args.run)
    raw = read_solve()
    gt = read_gt()
    intrinsics = gt["intrinsics"]
    print(f"solved poses: {len(raw)}; intrinsics {intrinsics}")

    poses, delta = smooth_poses(raw, args.smooth)
    print(f"smoothing window {args.smooth}: max pose change "
          f"{delta * 1000.0:.1f} mm, jitter raw "
          f"{jitter_score(raw) * 1000.0:.2f} mm -> smoothed "
          f"{jitter_score(poses) * 1000.0:.2f} mm")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = intrinsics["width"]
    scene.render.resolution_y = intrinsics["height"]
    scene.frame_start = 1
    scene.frame_end = len(gt["frames"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = True
    set_engine(scene)

    build_camera(scene, poses, intrinsics)
    check_camera_against_gt(raw, gt)
    build_markers(scene, gt)
    build_room(scene)
    add_lights(scene)
    add_person(scene)
    add_footage_card(scene)
    movieclip = build_footage(scene)
    scene.render.fps = max(1, int(round(movieclip.fps)))
    print(f"scene fps set to {scene.render.fps} from the clip")
    nodes = build_compositor(scene, movieclip)

    bpy.ops.wm.save_as_mainfile(filepath=SCENE_PATH)
    print(f"saved scene: {SCENE_PATH}")

    render_checks(scene, nodes)
    print("done")


if __name__ == "__main__":
    main()