r"""Import the test footage into a Blender scene with the matched camera.

This is the bridge from the solver output into Blender. It reads the
solved camera poses and builds a scene that a person can open and check.

Run headless with Blender 5.2:
  D:\Blender\blender.exe --background --python scripts/import_test_footage.py

It reads from data/test_footage:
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
  - a camera keyed from the solved poses (test_camera.csv)
  - four 3D marker quads built from the surveyed tag corners (gt.json)
  - the footage as a movie clip, in the VSE and in the compositor
  - the compositor blends the 3D markers over the footage, so a render
    shows whether the solved camera lines up with the tags

Film is transparent, so the 3D render is only the markers. The compositor
places those markers over the footage. If a marker lands on its tag in the
footage, the camera solve is aligned.
"""

import csv
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data", "test_footage")
CSV_PATH = os.path.join(DATA, "test_camera.csv")
GT_PATH = os.path.join(DATA, "gt.json")
MP4_PATH = os.path.join(DATA, "test_footage.mp4")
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
    """
    group = bpy.data.node_groups.new("FootageOverlay", "CompositorNodeTree")
    scene.compositing_node_group = group

    group.interface.new_socket(name="Image", in_out='OUTPUT',
                               socket_type='NodeSocketColor')

    movie_node = group.nodes.new("CompositorNodeMovieClip")
    movie_node.clip = movieclip
    render_node = group.nodes.new("CompositorNodeRLayers")
    over_node = group.nodes.new("CompositorNodeAlphaOver")
    out_node = group.nodes.new("NodeGroupOutput")

    # Footage behind, 3D markers in front.
    group.links.new(movie_node.outputs["Image"], over_node.inputs[0])
    group.links.new(render_node.outputs["Image"], over_node.inputs[1])
    group.links.new(over_node.outputs["Image"], out_node.inputs[0])

    scene.render.use_compositing = True
    # Render the overlay through the compositor. The VSE strip is kept for
    # playback only; a sequencer render would put the opaque movie on top
    # and cover the 3D markers.
    scene.render.use_sequencer = False
    return group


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


def render_checks(scene):
    """Render the alignment check frames with the compositor on."""
    os.makedirs(CHECK_DIR, exist_ok=True)
    scene.render.use_compositing = True
    for frame in CHECK_FRAMES:
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(CHECK_DIR, f"check_{frame:03d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered check frame {frame}")


def main():
    poses = read_solve()
    gt = read_gt()
    intrinsics = gt["intrinsics"]
    print(f"solved poses: {len(poses)}; intrinsics {intrinsics}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = intrinsics["width"]
    scene.render.resolution_y = intrinsics["height"]
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = len(gt["frames"])
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = True
    set_engine(scene)

    build_camera(scene, poses, intrinsics)
    check_camera_against_gt(poses, gt)
    build_markers(scene, gt)
    movieclip = build_footage(scene)
    build_compositor(scene, movieclip)

    bpy.ops.wm.save_as_mainfile(filepath=SCENE_PATH)
    print(f"saved scene: {SCENE_PATH}")

    render_checks(scene)
    print("done")


if __name__ == "__main__":
    main()