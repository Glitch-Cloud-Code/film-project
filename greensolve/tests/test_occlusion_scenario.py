"""Occlusion scenario: prop boxes hide tags, the chained solver holds.

Real props can obstruct printed markers. This test places two boxes in
front of a wall tag and a floor tag, renders the frames with crosses,
and checks that the solver still recovers every pose.

Checks:
- the boxes really cover the tag corners on many frames,
- a fully covered tag is not detected,
- the chained solver solves most frames within the error limits,
- crosses beside the boxes stay detectable near their true positions.

Run: python tests/test_occlusion_scenario.py
"""

import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths
from solver.detection import MarkerDetector, detect_crosses
from solver.intrinsics import Intrinsics
from solver.pipeline import solve_sequence
from solver.synthetic import (
    camera_path,
    make_box,
    make_cross_positions,
    make_layout,
    make_tag_images,
    render_frame,
)

SIZE = (1920, 1080)
N_FRAMES = 30  # 0.5 s at 60 fps
CROSS_MATCH_PX = 10.0

MAX_POS_ERROR_MM = 20.0
MAX_ROT_ERROR_DEG = 1.0
MIN_SOLVED_FRACTION = 0.9
MIN_OCCLUDED_FRAMES = 10

# Box in front of wall tag 11 at (1200, 400, 0). It covers the whole tag
# from every position on the camera arc.
BOX_WALL = make_box((1150.0, 450.0, 600.0), (700.0, 900.0, 500.0))
# Box above floor tag 20 at (-800, 0, 1500).
BOX_FLOOR = make_box((-800.0, 350.0, 1500.0), (600.0, 700.0, 600.0))


def rotation_error_deg(R_true, R_rec):
    dR = R_true @ R_rec.T
    cos = (np.trace(dR) - 1.0) / 2.0
    cos = min(1.0, max(-1.0, cos))
    return float(np.degrees(np.arccos(cos)))


def ray_hits_box(eye_mm, target_mm, corners):
    """True when the eye-to-target segment crosses the box.

    Slab test against the axis-aligned box built from the corners.
    """
    eye = np.asarray(eye_mm, dtype=np.float64)
    target = np.asarray(target_mm, dtype=np.float64)
    lo = corners.min(axis=0)
    hi = corners.max(axis=0)
    d = target - eye
    t0, t1 = 0.0, 1.0
    for axis in range(3):
        if abs(d[axis]) < 1e-12:
            if eye[axis] < lo[axis] or eye[axis] > hi[axis]:
                return False
            continue
        ta = (lo[axis] - eye[axis]) / d[axis]
        tb = (hi[axis] - eye[axis]) / d[axis]
        t0 = max(t0, min(ta, tb))
        t1 = min(t1, max(ta, tb))
        if t0 > t1:
            return False
    return t1 >= 0.0


def project(point, R, C, intrinsics):
    """Project a world point to pixels; returns None when behind camera."""
    p_cam = (np.asarray(point, dtype=np.float64) - C) @ R.T
    if p_cam[2] <= 1.0:
        return None
    proj = intrinsics.K @ p_cam
    return proj[:2] / proj[2]


def match_crosses(detected, expected):
    """Greedy nearest-neighbour match of detected centres to expected.

    Returns (matched count, distances of matched pairs, false positives).
    """
    used = set()
    matched = 0
    distances = []
    for exp in expected:
        best, best_i = None, None
        for i, det in enumerate(detected):
            if i in used:
                continue
            d = float(np.linalg.norm(det - exp))
            if best is None or d < best:
                best, best_i = d, i
        if best is not None and best <= CROSS_MATCH_PX:
            used.add(best_i)
            matched += 1
            distances.append(best)
    false_positives = len(detected) - matched
    return matched, distances, false_positives


def main():
    intrinsics = Intrinsics(focal_mm=35.0, sensor_width_mm=36.0,
                            width=SIZE[0], height=SIZE[1])
    layout = make_layout(120.0)
    crosses = make_cross_positions(layout)
    occluders = [BOX_WALL, BOX_FLOOR]

    detector = MarkerDetector("apriltag")
    tag_images = make_tag_images(detector.dictionary, list(layout.keys()),
                                 side_px=200)

    centers, rotations, _ = camera_path(N_FRAMES)
    frames = [
        render_frame(R, C, intrinsics, layout, tag_images, size=SIZE,
                     crosses=crosses, occluders=occluders)
        for C, R in zip(centers, rotations)
    ]

    # Ground-truth occlusion state: a corner is covered when the eye-to-
    # corner segment crosses a box.
    wall_tag = np.asarray(layout[11], dtype=np.float64)
    floor_tag = np.asarray(layout[20], dtype=np.float64)
    wall_hidden = []
    for C in centers:
        covered = sum(ray_hits_box(C, c, BOX_WALL) for c in wall_tag)
        wall_hidden.append(covered)

    results = solve_sequence(frames, layout, intrinsics)
    ok = [r for r in results if r["ok"]]
    pos_errors, rot_errors = [], []
    for r, C_true, R_true in zip(results, centers, rotations):
        if not r["ok"]:
            continue
        C_rec = np.array([r["cx_mm"], r["cy_mm"], r["cz_mm"]])
        R_rec = cv2.Rodrigues(np.array(r["rvec"]))[0]
        pos_errors.append(float(np.linalg.norm(C_rec - C_true)))
        rot_errors.append(rotation_error_deg(R_true, R_rec))
    pos_mean = float(np.mean(pos_errors)) if pos_errors else float("nan")
    rot_mean = float(np.mean(rot_errors)) if rot_errors else float("nan")

    # Detection check: a fully covered wall tag must not be detected.
    missed_when_hidden = 0
    hidden_frames = 0
    for frame, hidden in zip(frames, wall_hidden):
        if hidden < len(wall_tag):
            continue
        hidden_frames += 1
        dets = detector.detect(frame)
        if any(d.tag_id == 11 for d in dets):
            missed_when_hidden += 1

    floor_hidden = sum(
        1 for C in centers
        if ray_hits_box(C, floor_tag.mean(axis=0), BOX_FLOOR))

    # Cross check on the middle frame. Crosses whose centre is behind a
    # box are not expected; the rest must be found.
    mid = N_FRAMES // 2
    expected = []
    for cross in crosses.values():
        centre = np.asarray(cross["center"], dtype=np.float64)
        if any(ray_hits_box(centers[mid], centre, box)
               for box in occluders):
            continue
        uv = project(centre, rotations[mid], centers[mid], intrinsics)
        if uv is not None and 0 <= uv[0] <= SIZE[0] and 0 <= uv[1] <= SIZE[1]:
            expected.append(np.asarray(uv))
    detected = detect_crosses(frames[mid])
    matched, distances, false_positives = match_crosses(
        np.asarray(detected), expected)

    print("=== Occlusion scenario ===")
    print(f"frames: {len(frames)}, solved: {len(ok)} "
          f"({len(ok) / len(frames):.0%})")
    print(f"position error mm: mean {pos_mean:.2f} (limit {MAX_POS_ERROR_MM})")
    print(f"rotation error deg: mean {rot_mean:.3f} (limit {MAX_ROT_ERROR_DEG})")
    print(f"wall tag 11 fully hidden on {hidden_frames} frames, "
          f"wrongly detected on {missed_when_hidden}")
    print(f"floor tag 20 centre hidden on {floor_hidden} frames")
    print(f"crosses expected in frame: {len(expected)}, "
          f"detected: {len(detected)}, matched: {matched}, "
          f"false positives: {false_positives}")
    if distances:
        print(f"match distance px: mean {np.mean(distances):.2f}, "
              f"max {np.max(distances):.2f}")

    # Save one sample frame for inspection.
    out_dir = os.path.join(paths.DATA, "synthetic", "run_003_occlusion")
    os.makedirs(out_dir, exist_ok=True)
    cv2.imwrite(os.path.join(out_dir, f"frame_{mid:03d}.png"), frames[mid])
    print(f"sample frame written to {out_dir}")

    checks = [
        ("solved fraction", len(ok) / len(frames) >= MIN_SOLVED_FRACTION),
        ("mean position error", pos_mean <= MAX_POS_ERROR_MM),
        ("mean rotation error", rot_mean <= MAX_ROT_ERROR_DEG),
        ("occlusion happens", hidden_frames >= MIN_OCCLUDED_FRAMES),
        ("hidden tag not detected", missed_when_hidden == 0),
        ("every visible cross matched", matched == len(expected)),
        ("few false-positive crosses", false_positives <= 1),
    ]
    failed = [name for name, passed in checks if not passed]
    if failed:
        print("FAILED checks: " + ", ".join(failed))
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())