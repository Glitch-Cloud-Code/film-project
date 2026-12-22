"""Demo stage 1: render green-screen footage with a marker rig and an actor.

Writes data/demo/footage.mp4 plus PNG stills for the composite stage.
The actor is a flat gray silhouette projected from a known world point so
the keying stage has a foreground subject to extract.
"""

import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solver import synthetic as S
from solver.intrinsics import Intrinsics

N_FRAMES = 30
SIZE = (1280, 720)
FOCAL_MM = 35.0
SENSOR_MM = 36.0
SELECTED = (0, 15, 29)
ACTOR_BASE = (0.0, 0.0, 300.0)
ACTOR_BGR = (110, 110, 110)

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "demo")


def project_points(R, C, intrinsics, points_mm):
    """Project world points to pixel coordinates and camera depth."""
    uv = {}
    depths = {}
    for key, point in points_mm.items():
        p_cam = (np.asarray(point, dtype=np.float64) - C) @ R.T
        depths[key] = float(p_cam[2])
        if p_cam[2] <= 1.0:
            uv[key] = None
            continue
        proj = intrinsics.K @ p_cam
        uv[key] = (float(proj[0] / proj[2]), float(proj[1] / proj[2]))
    return uv, depths


def draw_actor(frame, R, C, intrinsics, base):
    """Draw a simple humanoid silhouette at a known world position."""
    x, _y, z = base
    points = {
        "foot_l": (x - 54.0, 0.0, z),
        "foot_r": (x + 54.0, 0.0, z),
        "hip_l": (x - 96.0, 540.0, z),
        "hip_r": (x + 96.0, 540.0, z),
        "sh_l": (x - 132.0, 870.0, z),
        "sh_r": (x + 132.0, 870.0, z),
        "head": (x, 930.0, z),
    }
    uv, depths = project_points(R, C, intrinsics, points)
    depth = 0.5 * (depths["hip_l"] + depths["hip_r"])
    if depth <= 1.0 or any(v is None for v in uv.values()):
        return
    scale = float(intrinsics.K[0, 0]) / depth
    legs = np.array([uv["hip_l"], uv["foot_l"]], dtype=np.float32)
    cv2.polylines(frame, [legs.astype(np.int32)], False, ACTOR_BGR,
                  max(2, int(54.0 * scale)))
    legs = np.array([uv["hip_r"], uv["foot_r"]], dtype=np.float32)
    cv2.polylines(frame, [legs.astype(np.int32)], False, ACTOR_BGR,
                  max(2, int(54.0 * scale)))
    torso = np.array([uv["sh_l"], uv["sh_r"], uv["hip_r"], uv["hip_l"]],
                     dtype=np.int32)
    cv2.fillPoly(frame, [torso], ACTOR_BGR)
    head_uv = uv["head"]
    cv2.circle(frame, (int(head_uv[0]), int(head_uv[1])),
               max(2, int(66.0 * scale)), ACTOR_BGR, -1)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    intrinsics = Intrinsics(FOCAL_MM, SENSOR_MM, SIZE[0], SIZE[1])
    layout = S.make_layout(120.0)
    dictionary = cv2.aruco.getPredefinedDictionary(
        cv2.aruco.DICT_APRILTAG_36H11
    )
    tag_images = S.make_tag_images(dictionary, list(layout.keys()), 200)
    centers, rotations, translations = S.camera_path(N_FRAMES)

    video_path = os.path.join(OUT_DIR, "footage.mp4")
    writer = cv2.VideoWriter(video_path, cv2.VideoWriter_fourcc(*"mp4v"),
                             30.0, SIZE)
    for i in range(N_FRAMES):
        frame = S.render_frame(rotations[i], centers[i], intrinsics,
                               layout, tag_images, SIZE)
        draw_actor(frame, rotations[i], centers[i], intrinsics, ACTOR_BASE)
        writer.write(frame)
        if i in SELECTED:
            cv2.imwrite(os.path.join(OUT_DIR, f"footage_{i:03d}.png"), frame)
    writer.release()
    print(f"wrote {video_path} with {N_FRAMES} frames")
    print(f"wrote stills for frames {SELECTED}")


if __name__ == "__main__":
    main()