"""Render the tavern world with AprilTag plates for a solver test.

Rebuilds the tavern through build_tavern, places six emission tag
planes on the first-floor walls, then renders twelve frames from a slow
orbit inside the hall. Writes gt.json (camera centres and look-at
targets, millimetres) and layout.json (tag corners, millimetres, order
TL TR BR BL as seen from the room) next to the frames.

Run headless:
    D:\\Blender\\blender.exe --background --python marker_test_render.py
"""

import json
import math
import os
import sys

import bpy
import mathutils

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import build_tavern as bt
import osrs_style as S
OUT_DIR = os.path.join(HERE, "markertest")
FRAMES_DIR = os.path.join(OUT_DIR, "frames")
TAG_DIR = os.path.join(OUT_DIR, "tags")

WIDTH = 1280
HEIGHT = 720
N_FRAMES = 12
FOCAL_MM = 24.0

TAG_SIDE_MM = 320.0
TAG_SIDE_M = TAG_SIDE_MM / 1000.0

# Tag plates on the first-floor walls: centre in metres and facing.
# The back bar blocks the front wall, so tags go to the clear side walls
# plus the clear right part of the front wall. Front wall faces +Y into
# the room, left wall +X, right wall -X.
TAGS = {
    11: ((-3.78, -1.5, 4.3), "+X"),
    12: ((-3.78, 0.0, 4.3), "+X"),
    13: ((-3.78, 1.5, 4.3), "+X"),
    14: ((3.78, -1.0, 4.3), "-X"),
    15: ((3.78, 1.0, 4.3), "-X"),
    16: ((3.0, -2.78, 4.3), "+Y"),
}

# Facing to (right, up, normal) in world axes, for the corner order.
FACING_AXES = {
    "+Y": ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    "+X": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)),
    "-X": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0)),
    "-Y": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
}

CAM_HEIGHT_M = 4.5
CAM_RX_M = 2.4
CAM_RY_M = 1.4
CAM_Y_OFFSET_M = -1.4


def tag_material(tag_id):
    """One emissive material carrying the tag plate image."""
    mat = bpy.data.materials.new(f"tag_{tag_id}")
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
    mat.node_tree.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def place_tags():
    """Add one plane per tag, oriented to its facing."""
    half = TAG_SIDE_M / 2.0
    for tag_id, (centre, facing) in TAGS.items():
        right, up, normal = (mathutils.Vector(v)
                             for v in FACING_AXES[facing])
        c = mathutils.Vector(centre)
        matrix = mathutils.Matrix((
            (right.x, up.x, normal.x, c.x),
            (right.y, up.y, normal.y, c.y),
            (right.z, up.z, normal.z, c.z),
            (0.0, 0.0, 0.0, 1.0),
        ))
        bpy.ops.mesh.primitive_plane_add(size=0.40, location=centre)
        obj = bpy.context.active_object
        obj.name = f"tag_plate_{tag_id}"
        obj.matrix_world = matrix
        obj.data.materials.append(tag_material(tag_id))
    return half


def layout_corners(half_m):
    """Tag corners in millimetres, order TL TR BR BL from the room."""
    h = half_m * 1000.0
    layout = {}
    for tag_id, (centre, facing) in TAGS.items():
        right, up, _ = FACING_AXES[facing]
        cx, cy, cz = (v * 1000.0 for v in centre)
        rx, ry, rz = right
        ux, uy, uz = up
        corners = []
        for sr, su in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            corners.append([
                cx + sr * rx * h + su * ux * h,
                cy + sr * ry * h + su * uy * h,
                cz + sr * rz * h + su * uz * h,
            ])
        layout[tag_id] = corners
    return layout


def camera_path():
    """Twelve camera poses: centre and target in millimetres.

    The camera orbits inside the hall while the look-at target sweeps
    across the front wall, so every frame faces the tags head-on.
    """
    poses = []
    for i in range(N_FRAMES):
        t = i / (N_FRAMES - 1.0)
        angle = math.radians(-50.0 + 100.0 * t)
        centre = (
            CAM_RX_M * math.sin(angle),
            CAM_Y_OFFSET_M + CAM_RY_M * math.cos(angle),
            CAM_HEIGHT_M,
        )
        # Look-at sweeps the left wall tags first, then the right wall.
        if t < 0.5:
            target = (-3.78, -1.5 + 6.0 * t, 4.3)
        else:
            target = (3.78, -1.0 + 4.0 * (t - 0.5) * 2.0, 4.3)
        poses.append({
            "center_mm": [v * 1000.0 for v in centre],
            "target_mm": [v * 1000.0 for v in target],
        })
    return poses


def look_at_rotation(centre, target):
    """Camera rotation aiming -Z at the target with Y up."""
    direction = mathutils.Vector(target) - mathutils.Vector(centre)
    quat = direction.to_track_quat("-Z", "Y")
    return quat.to_euler()


def render_frames(scene):
    cam_data = bpy.data.cameras.new("path_cam")
    cam_data.lens = FOCAL_MM
    cam_data.sensor_width = 36.0
    cam = bpy.data.objects.new("path_cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.image_settings.file_format = "PNG"
    poses = camera_path()
    os.makedirs(FRAMES_DIR, exist_ok=True)
    for i, pose in enumerate(poses):
        centre = [v / 1000.0 for v in pose["center_mm"]]
        target = [v / 1000.0 for v in pose["target_mm"]]
        cam.location = centre
        cam.rotation_euler = look_at_rotation(centre, target)
        scene.render.filepath = os.path.join(FRAMES_DIR, f"frame_{i:03d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered frame {i}")
    return poses


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    S.reset_materials()

    bt.build_shell()
    bt.build_slab()
    bt.build_roof()
    bt.build_exterior_timber()
    bt.build_outdoor()
    bt.build_ground_exterior()
    bt.build_ground_floor()
    bt.build_bar()
    bt.build_hall()
    bt.add_lights(scene)

    place_tags()
    bt.set_engine(scene)

    poses = render_frames(scene)

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "gt.json"), "w") as handle:
        json.dump(poses, handle, indent=1)
    with open(os.path.join(OUT_DIR, "layout.json"), "w") as handle:
        json.dump(layout_corners(TAG_SIDE_M / 2.0), handle, indent=1)
    print("wrote gt.json and layout.json")
    print("done")


if __name__ == "__main__":
    main()