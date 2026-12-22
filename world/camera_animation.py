"""Flythrough of the tavern: path, door, ground floor, stair, first floor.

The camera walks from the village path to the open door, crosses the
ground floor past the hearth, climbs the back-wall stair and ends at the
bar on the first floor. Positions and look-at targets are waypoints; a
Catmull-Rom spline through them is baked as keyframes and the scene
renders straight to MPEG-4.

Run headless:
  blender.exe --background --python camera_animation.py

Writes world/flythrough/tavern_flythrough.mp4.
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_tavern as bt
import osrs_style as S

OUT_DIR = os.path.join(HERE, "flythrough")
VIDEO_PATH = os.path.join(OUT_DIR, "tavern_flythrough.mp4")

FPS = 24
SECONDS = int(os.environ.get("FLY_SECONDS", "14"))
LENS_MM = 24.0
WIDTH, HEIGHT = 640, 360

# Waypoints as (camera position, look-at target), metres, Z up.
# The route: village path, through the open door, past the hearth on the
# right wall, to the foot of the back-wall stair, up it, then to the bar.
WAYPOINTS = [
    ((2.0, -11.0, 1.7), (0.0, -2.9, 2.2)),
    ((0.3, -5.0, 1.6), (0.0, -2.9, 1.7)),
    ((0.15, -2.9, 1.55), (2.5, 0.0, 1.2)),
    ((0.5, 0.0, 1.5), (3.1, 0.0, 0.9)),
    ((1.5, 0.8, 1.6), (3.2, 2.35, 1.4)),
    ((3.0, 1.6, 1.7), (1.5, 2.35, 2.2)),
    ((2.0, 2.35, 2.6), (0.0, 2.35, 3.0)),
    ((0.8, 2.3, 3.4), (-1.5, 0.0, 3.6)),
    ((2.2, 1.5, 4.2), (-1.4, -2.2, 3.6)),
    ((0.6, -0.6, 4.3), (-1.4, -2.6, 3.8)),
    ((0.9, -0.4, 4.4), (-1.4, -2.7, 3.9)),
]
WAYPOINT_POSITIONS = [w[0] for w in WAYPOINTS]
WAYPOINT_TARGETS = [w[1] for w in WAYPOINTS]


def catmull_rom(points, t):
    """Sample a Catmull-Rom spline through points at t in [0, 1]."""
    n = len(points) - 1
    scaled = t * n
    i = min(int(scaled), n - 1)
    frac = scaled - i
    p0 = points[max(i - 1, 0)]
    p1 = points[i]
    p2 = points[i + 1]
    p3 = points[min(i + 2, n)]
    out = []
    for axis in range(len(p1)):
        a, b, c, d = p0[axis], p1[axis], p2[axis], p3[axis]
        v = 0.5 * ((2.0 * b) + (-a + c) * frac
                   + (2.0 * a - 5.0 * b + 4.0 * c - d) * frac * frac
                   + (-a + 3.0 * b - 3.0 * c + d) * frac * frac * frac)
        out.append(v)
    return tuple(out)


def sample_pose(t):
    """Camera position and look-at target at spline time t."""
    pos = catmull_rom(WAYPOINT_POSITIONS, t)
    tgt = catmull_rom(WAYPOINT_TARGETS, t)
    return pos, tgt


def look_rotation(centre, target):
    from mathutils import Vector
    return (Vector(target) - Vector(centre)).to_track_quat("-Z", "Y").to_euler()


def bake_camera(scene):
    """One animated camera with keyframes on every frame."""
    cam_data = bpy.data.cameras.new("cam_flythrough")
    cam_data.lens = LENS_MM
    cam = bpy.data.objects.new("cam_flythrough", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    n_frames = FPS * SECONDS
    for frame in range(1, n_frames + 1):
        t = (frame - 1) / (n_frames - 1.0)
        pos, tgt = sample_pose(t)
        cam.location = pos
        cam.rotation_euler = look_rotation(pos, tgt)
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)

    # Linear interpolation between baked frames keeps the walk steady.
    set_linear_interpolation(cam.animation_data.action)
    return cam


def set_linear_interpolation(action):
    """Set LINEAR on every fcurve, old or layered (Blender 5.x)."""
    fcurves = getattr(action, "fcurves", None)
    if fcurves is None:
        fcurves = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", ()):
                    fcurves.extend(bag.fcurves)
    for fcurve in fcurves:
        for point in fcurve.keyframe_points:
            point.interpolation = "LINEAR"


def render_video(scene, cam):
    os.makedirs(OUT_DIR, exist_ok=True)
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = FPS * SECONDS
    # Blender 5.x splits media type from file format: pick VIDEO first,
    # then the FFmpeg container becomes available.
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.filepath = VIDEO_PATH
    bpy.ops.render.render(animation=True)
    print(f"wrote {VIDEO_PATH}")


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
    bt.set_engine(scene)

    cam = bake_camera(scene)
    render_video(scene, cam)
    print("done")


if __name__ == "__main__":
    main()