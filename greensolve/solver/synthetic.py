"""Synthetic green-screen scene for Phase 0 validation.

The renderer draws fiducials on a uniform green background with a known
camera path. Ground-truth poses make the solver error measurable without
any real footage. World units are millimetres. World axes: X right,
Y up, Z toward the camera. The green wall sits at z=0 and the floor at
y=0.
"""

import cv2
import numpy as np

from .intrinsics import Intrinsics

GREEN_BGR = (34, 165, 64)
WORLD_UP = np.array([0.0, 1.0, 0.0], dtype=np.float64)


def rotation_error_deg(R_true, R_rec):
    """Angle between two rotation matrices, in degrees."""
    dR = R_true @ R_rec.T
    cos = (np.trace(dR) - 1.0) / 2.0
    cos = min(1.0, max(-1.0, cos))
    return float(np.degrees(np.arccos(cos)))


def camera_pose(center, target, up=WORLD_UP):
    """World-to-camera rotation and translation for a look-at camera.

    Returns (R, tvec) in the OpenCV convention. X right, Y down, Z
    forward in camera coordinates. R has determinant +1, so it is a true
    rotation. The camera x axis is down cross forward. Up defaults to the
    synthetic world's Y axis; pass another axis for Z-up worlds.
    """
    center = np.asarray(center, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    up = np.asarray(up, dtype=np.float64)
    forward = target - center
    forward = forward / np.linalg.norm(forward)
    up_perp = up - np.dot(up, forward) * forward
    norm = np.linalg.norm(up_perp)
    if norm < 1e-9:
        # Up parallel to forward: fall back to the other world axis.
        up = WORLD_UP if up[2] > 0.5 else np.array([0.0, 0.0, 1.0])
        up_perp = up - np.dot(up, forward) * forward
        norm = np.linalg.norm(up_perp)
    up_perp = up_perp / norm
    down = -up_perp
    R = np.vstack([np.cross(down, forward), down, forward])
    tvec = -R @ center
    return R, tvec


def make_layout(tag_side_mm=120.0):
    """Wall tags plus floor tags. Corners in mm, order TL, TR, BR, BL.

    Wall tags sit on the z=0 plane. Floor tags sit on the y=0 plane.
    """
    h = tag_side_mm / 2.0
    layout = {}
    wall_positions = {10: (-1200.0, 400.0), 11: (1200.0, 400.0),
                      12: (-400.0, 1400.0), 13: (400.0, 1400.0)}
    # Corner order must match the marker bitmap as seen from the camera
    # side: TL, TR, BR, BL. A reversed cycle mirrors the tag and the
    # AprilTag decoder rejects mirrors.
    for tag_id, (x, y) in wall_positions.items():
        layout[tag_id] = np.array(
            [[x - h, y + h, 0.0], [x + h, y + h, 0.0],
             [x + h, y - h, 0.0], [x - h, y - h, 0.0]],
            dtype=np.float64,
        )
    floor_positions = {20: (-800.0, 1500.0), 21: (800.0, 1500.0)}
    for tag_id, (x, z) in floor_positions.items():
        layout[tag_id] = np.array(
            [[x - h, 0.0, z - h], [x + h, 0.0, z - h],
             [x + h, 0.0, z + h], [x - h, 0.0, z + h]],
            dtype=np.float64,
        )
    return layout


def make_two_floor_layout(tag_side_mm=120.0):
    """Two-floor set: wall tags on both levels plus ground floor tags.

    Ground floor: wall tags on the z=0 plane at y=400 and y=1400, floor
    tags on the y=0 plane. Second floor: wall tags on the z=0 plane at
    y=2400 and y=3000 (2.4 m floor-to-floor placeholder until the real
    set measurements arrive). Wall tags avoid the mirror problem for
    cameras below the second-floor slab.
    """
    layout = make_layout(tag_side_mm)
    h = tag_side_mm / 2.0
    upper_positions = {30: (-1200.0, 2400.0), 31: (1200.0, 2400.0),
                       32: (-400.0, 3000.0), 33: (400.0, 3000.0)}
    for tag_id, (x, y) in upper_positions.items():
        layout[tag_id] = np.array(
            [[x - h, y + h, 0.0], [x + h, y + h, 0.0],
             [x + h, y - h, 0.0], [x - h, y - h, 0.0]],
            dtype=np.float64,
        )
    return layout


def make_cross_positions(layout, offset_mm=110.0, arm_mm=60.0):
    """Secondary registration marks: one cross beside every tag.

    Returns dict key -> {"center": (3,), "arm": (3,), "half": float}.
    The cross sits offset_mm from the tag centre, along world X for wall
    tags (z constant) and along world Z for floor tags (y constant). The
    arm direction lies in the tag plane. Crosses give extra correspondences
    and keep alignment consistent when a tag is partly obstructed.
    """
    crosses = {}
    for tag_id, corners in layout.items():
        corners = np.asarray(corners, dtype=np.float64)
        centre = corners.mean(axis=0)
        if abs(corners[0, 2] - corners[3, 2]) < 1e-9:
            # Wall tag: plane z constant, arms along world X and Y.
            centre = centre + np.array([offset_mm, 0.0, 0.0])
            arms = [np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])]
        else:
            # Floor tag: plane y constant, arms along world X and Z.
            centre = centre + np.array([0.0, 0.0, offset_mm])
            arms = [np.array([1.0, 0.0, 0.0]), np.array([0.0, 0.0, 1.0])]
        crosses[f"cross_{tag_id}"] = {
            "center": centre, "arm": arms[0], "half": arm_mm / 2.0,
            "arm2": arms[1],
        }
    return crosses


def draw_cross_segments(frame, cross, R, C, intrinsics, color, thickness=3):
    """Draw one cross by projecting both arm segments.

    cross: one entry from make_cross_positions. Arms are drawn as true
    projected segments, so oblique views stay correct.
    """
    centre = np.asarray(cross["center"], dtype=np.float64)
    half = float(cross["half"])
    for key in ("arm", "arm2"):
        direction = np.asarray(cross[key], dtype=np.float64)
        ends = []
        for sign in (-1.0, 1.0):
            p_cam = (centre + direction * half * sign - C) @ R.T
            if p_cam[2] <= 1.0:
                ends = None
                break
            proj = intrinsics.K @ p_cam
            ends.append(proj[:2] / proj[2])
        if ends is None:
            continue
        u1, u2 = ends
        if not (0.0 <= u1[0] <= frame.shape[1] and 0.0 <= u1[1] <= frame.shape[0]
                and 0.0 <= u2[0] <= frame.shape[1] and 0.0 <= u2[1] <= frame.shape[0]):
            continue
        cv2.line(frame, (int(u1[0]), int(u1[1])), (int(u2[0]), int(u2[1])),
                 color, thickness, cv2.LINE_AA)


def make_box(center_mm, size_mm):
    """Return the 8 corners of an axis-aligned box, in mm.

    Bottom face first: the ring (x-, z-), (x+, z-), (x+, z+), (x-, z+)
    at y below the centre, then the same ring at y above the centre.
    Indices 0-3 are the bottom face, 4-7 the top face. The box works as
    an occluder prop: real props can hide printed markers on the set.
    """
    c = np.asarray(center_mm, dtype=np.float64)
    half = np.asarray(size_mm, dtype=np.float64) / 2.0
    ring = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    corners = []
    for dy in (-half[1], half[1]):
        for dx, dz in ring:
            corners.append(c + np.array([dx * half[0], dy, dz * half[2]]))
    return np.array(corners, dtype=np.float64)


def draw_box(frame, corners, R, C, intrinsics, color):
    """Fill the projected silhouette of one convex box.

    corners: 8 world points in mm from make_box. The box is convex, so
    filling all six faces far-to-near gives the correct silhouette.
    Boxes behind the camera plane are skipped, matching the tag path:
    any corner at camera-space z <= 1.0 mm makes the projection invalid.
    """
    p_cam = (corners - C) @ R.T
    if p_cam[:, 2].min() <= 1.0:
        return
    proj = (intrinsics.K @ p_cam.T).T
    uv = proj[:, :2] / proj[:, 2:3]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 3, 7, 4), (1, 2, 6, 5),
             (0, 1, 5, 4), (3, 2, 6, 7)]
    depths = np.array([p_cam[list(f), 2].mean() for f in faces])
    order = np.argsort(depths)[::-1]
    for idx in order:
        pts = uv[list(faces[idx])].astype(np.int32)
        cv2.fillPoly(frame, [pts], color, cv2.LINE_AA)


def make_tag_images(dictionary, tag_ids, side_px=200):
    """Render the fiducial bitmaps for the given tag ids."""
    return {
        tag_id: cv2.aruco.generateImageMarker(dictionary, tag_id, side_px, 1)
        for tag_id in tag_ids
    }


def render_frame(R, C, intrinsics, layout, tag_images,
                 size=(1920, 1080), background=GREEN_BGR,
                 crosses=None, cross_color=(20, 20, 20),
                 occluders=None, occluder_color=(60, 60, 60)):
    """Render one frame of the synthetic scene.

    R, C: world-to-camera rotation and camera centre in mm.
    Tags are composited far-to-near (painter's algorithm).
    crosses: optional dict from make_cross_positions; drawn over the tags.
    occluders: optional list of corner arrays from make_box. They are
    drawn last, so they cover tags and crosses that sit behind them.
    """
    W, H = size
    frame = np.full((H, W, 3), background, dtype=np.uint8)
    ids = list(layout.keys())

    depths = []
    for tag_id in ids:
        corners = np.asarray(layout[tag_id], dtype=np.float64)
        p_cam = (corners - C) @ R.T
        depths.append(float(p_cam[:, 2].mean()))
    order = np.argsort(np.asarray(depths))[::-1]

    for idx in order:
        tag_id = ids[idx]
        corners = np.asarray(layout[tag_id], dtype=np.float64)
        p_cam = (corners - C) @ R.T
        if np.any(p_cam[:, 2] <= 1.0):
            continue  # tag is behind or at the camera plane
        proj = (intrinsics.K @ p_cam.T).T
        uv = proj[:, :2] / proj[:, 2:3]
        tag = tag_images[tag_id]
        s = tag.shape[0]
        src = np.array(
            [[0.0, 0.0], [s - 1.0, 0.0], [s - 1.0, s - 1.0], [0.0, s - 1.0]],
            dtype=np.float32,
        )
        M = cv2.getPerspectiveTransform(src, uv.astype(np.float32))
        warped = cv2.warpPerspective(tag, M, (W, H))
        warped = cv2.cvtColor(warped, cv2.COLOR_GRAY2BGR)
        mask_src = np.full((s, s), 255, dtype=np.uint8)
        mask = cv2.warpPerspective(mask_src, M, (W, H), borderValue=0)
        keep = mask > 127
        frame[keep] = warped[keep]

    if crosses:
        for cross in crosses.values():
            draw_cross_segments(frame, cross, R, C, intrinsics, cross_color)
    if occluders:
        for corners in occluders:
            draw_box(frame, corners, R, C, intrinsics, occluder_color)
    return frame


def camera_path(n_frames, radius_x=600.0, height=1500.0, depth=2500.0,
                target=(0.0, 900.0, 0.0)):
    """A gentle arc in front of the wall. Returns (centers, R, tvec) lists."""
    centers = []
    rotations = []
    translations = []
    for i in range(n_frames):
        theta = np.linspace(-0.35, 0.35, n_frames)[i]
        C = np.array(
            [radius_x * np.sin(theta), height, depth * np.cos(theta)],
            dtype=np.float64,
        )
        R, tvec = camera_pose(C, np.asarray(target, dtype=np.float64))
        centers.append(C)
        rotations.append(R)
        translations.append(tvec)
    return centers, rotations, translations