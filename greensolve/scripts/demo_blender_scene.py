"""Demo stage 3: build a simple 3D scene in Blender and render matched frames.

Run inside Blender:  blender --background --python scripts/demo_blender_scene.py
Reads data/demo/demo_camera.csv, builds a small lit world, and renders the
selected frames from the solved camera poses.
"""

import csv
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "demo")
SELECTED = (0, 15, 29)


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


def read_poses():
    poses = {}
    path = os.path.join(DATA, "demo_camera.csv")
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["ok"] != "True":
                continue
            poses[int(row["frame"])] = (
                np.array([float(row["rvec_x"]), float(row["rvec_y"]),
                          float(row["rvec_z"])]),
                np.array([float(row["cx_mm"]), float(row["cy_mm"]),
                          float(row["cz_mm"])]) / 1000.0,
            )
    return poses


def add_material(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (*color, 1.0)
    node.inputs["Roughness"].default_value = 0.6
    return mat


def aim(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    floor_mat = add_material("floor", (0.25, 0.25, 0.27))
    wall_mat = add_material("wall", (0.30, 0.34, 0.40))
    prop_a = add_material("prop_a", (0.90, 0.45, 0.10))
    prop_b = add_material("prop_b", (0.10, 0.55, 0.55))
    prop_c = add_material("prop_c", (0.85, 0.75, 0.15))

    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0.0, 0.0, 1.0),
                                     rotation=(-math.pi / 2.0, 0.0, 0.0))
    bpy.context.object.data.materials.append(floor_mat)

    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0.0, 2.0, -0.05))
    bpy.context.object.data.materials.append(wall_mat)

    bpy.ops.mesh.primitive_cube_add(size=0.9, location=(-0.9, 0.45, 0.5))
    bpy.context.object.data.materials.append(prop_a)

    bpy.ops.mesh.primitive_cube_add(size=0.7, location=(1.0, 0.35, 0.75))
    bpy.context.object.data.materials.append(prop_b)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=1.1,
                                        location=(0.45, 0.55, 0.3),
                                        rotation=(math.pi / 2.0, 0.0, 0.0))
    bpy.context.object.data.materials.append(prop_c)

    sun_data = bpy.data.lights.new("sun", type="SUN")
    sun_data.energy = 3.0
    sun_data.angle = math.radians(6.0)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.location = (4.0, 6.0, 6.0)
    bpy.context.collection.objects.link(sun)
    aim(sun, (0.0, 1.0, 2.0))

    area_data = bpy.data.lights.new("area", type="AREA")
    area_data.energy = 150.0
    area_data.size = 2.0
    area = bpy.data.objects.new("area", area_data)
    area.location = (-3.0, 3.0, 4.0)
    bpy.context.collection.objects.link(area)
    aim(area, (0.0, 1.0, 2.0))

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.04, 0.05, 0.07, 1.0)
    bg.inputs[1].default_value = 1.0
    bpy.context.scene.world = world

    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens = 35.0
    cam_data.sensor_width = 36.0
    cam = bpy.data.objects.new("cam", cam_data)
    bpy.context.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def set_pose(cam, rvec, center_m):
    """Place the Blender camera from an OpenCV solve result."""
    R = rodrigues(rvec)
    right = R.T[:, 0]
    down = R.T[:, 1]
    forward = R.T[:, 2]
    M = Matrix((
        (right[0], -down[0], -forward[0], center_m[0]),
        (right[1], -down[1], -forward[1], center_m[1]),
        (right[2], -down[2], -forward[2], center_m[2]),
        (0.0, 0.0, 0.0, 1.0),
    ))
    cam.matrix_world = M


def main():
    cam = build_scene()
    scene = bpy.context.scene
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 24
        scene.cycles.device = "CPU"

    poses = read_poses()
    for frame in SELECTED:
        if frame not in poses:
            print(f"frame {frame}: no solved pose, skipped")
            continue
        rvec, center_m = poses[frame]
        set_pose(cam, rvec, center_m)
        scene.render.filepath = os.path.join(DATA, f"world_{frame:03d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered frame {frame}")


if __name__ == "__main__":
    main()