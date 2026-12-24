"""Moving-occluder scenario: a prop slides across the wall tags.

Static boxes test one occlusion state. Real props move: an actor or a
pushed stool crosses the frame. This test slides one box in front of
wall tag 11 across the whole camera arc, renders the frames with
crosses, and checks that the solver and the detector behave per frame:

- a fully covered tag is never detected,
- a fully visible tag is detected whenever it is inside the frame,
- the chained solver still solves most frames within the error limits,
- crosses beside the box stay detectable near their true positions.

Run: python tests/scenario_moving_occluder.py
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
    rotation_error_deg,
)

SIZE = (1920, 1080)
N_FRAMES = 30  # 0.5 s at 60 fps
CROSS_MATCH_PX = 10.0

MAX_POS_ERROR_MM = 20.0
MAX_ROT_ERROR_DEG = 1.0
MIN_SOLVED_FRACTION = 0.9
MIN_PARTIALLY_HIDDEN_FRAMES = 8

# The sliding box: same size as the static occlusion box, centre y 450
# and z 600, in front of wall tag 11 at (1200, 400, 0). It travels from
# far left to far right across the arc, so tag 11 is hidden in the
# middle frames and clear at the ends.
BOX_SIZE = (1100.0, 900.0, 500.0)
BOX_X_START = -2200.0
BOX_X_END = 2200.0


def box_at(index):
    """The sliding box corners at one frame index."""
    t = index / (N_FRAMES - 1.0)
    x = BOX_X_START + (BOX_X_END - BOX_X_START) * t
    return make_box((x, 450.0, 600.0), BOX_SIZE)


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


def uv_inside(corners, C, index, rotations, intrinsics):
    """True when the whole tag projects inside the frame.

    A tag clipped at the frame edge is skipped: the detector needs the
    full fiducial.
    """
    for corner in corners:
        uv = project(corner, rotations[index], C, intrinsics)
        if uv is None or not (0 <= uv[0] <= SIZE[0] and 0 <= uv[1] <= SIZE[1]):
            return False
    return True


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

    detector = MarkerDetector("apriltag")
    tag_images = make_tag_images(detector.dictionary, list(layout.keys()),
                                 side_px=200)

    centers, rotations, _ = camera_path(N_FRAMES)
    boxes = [box_at(i) for i in range(N_FRAMES)]
    frames = [
        render_frame(R, C, intrinsics, layout, tag_images, size=SIZE,
                     crosses=crosses, occluders=[box])
        for box, C, R in zip(boxes, centers, rotations)
    ]

    # Ground-truth visibility of wall tag 11: count covered corners per
    # frame and record whether the tag centre is inside the frame. A tag
    # counts as fully visible only when neither its corners nor the
    # midpoints of its edges are behind the box, so a box edge grazing
    # part of the face does not count as visible.
    wall_tag = np.asarray(layout[11], dtype=np.float64)
    centre = wall_tag.mean(axis=0)
    edge_midpoints = [
        (wall_tag[i] + wall_tag[(i + 1) % 4]) / 2.0 for i in range(4)
    ]
    hidden_all, hidden_some, in_frame = [], [], []
    for index, C in enumerate(centers):
        covered = sum(ray_hits_box(C, c, boxes[index]) for c in wall_tag)
        hidden_all.append(covered == len(wall_tag))
        hidden_some.append(covered > 0)
        grazing = any(ray_hits_box(C, p, boxes[index])
                      for p in edge_midpoints)
        in_frame.append(uv_inside(wall_tag, C, index, rotations, intrinsics)
                        and not grazing)

    # Detection check per frame: fully covered means never detected,
    # fully visible inside the frame means always detected.
    wrong_hidden, wrong_visible, checked_visible = 0, 0, 0
    missed_visible = []
    for index, frame in enumerate(frames):
        dets = detector.detect(frame)
        seen = any(d.tag_id == 11 for d in dets)
        if hidden_all[index]:
            if seen:
                wrong_hidden += 1
        elif in_frame[index] and not hidden_some[index]:
            checked_visible += 1
            if not seen:
                wrong_visible += 1
                missed_visible.append(index)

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

    # Cross check on the middle frame, the frame where the box covers
    # most of the wall. Crosses behind the box are not expected.
    mid = N_FRAMES // 2
    expected = []
    for cross in crosses.values():
        cross_centre = np.asarray(cross["center"], dtype=np.float64)
        if ray_hits_box(centers[mid], cross_centre, boxes[mid]):
            continue
        uv = project(cross_centre, rotations[mid], centers[mid], intrinsics)
        if uv is not None and 0 <= uv[0] <= SIZE[0] and 0 <= uv[1] <= SIZE[1]:
            expected.append(np.asarray(uv))
    detected = detect_crosses(frames[mid])
    matched, distances, false_positives = match_crosses(
        np.asarray(detected), expected)

    # Save the frame where tag 11 is most covered, for inspection.
    most = max(range(N_FRAMES), key=lambda i: hidden_some[i])
    out_dir = os.path.join(paths.DATA, "synthetic", "run_005_moving_occluder")
    os.makedirs(out_dir, exist_ok=True)
    cv2.imwrite(os.path.join(out_dir, f"frame_{most:03d}.png"), frames[most])

    print("=== Moving-occluder scenario ===")
    print(f"frames: {len(frames)}, solved: {len(ok)} "
          f"({len(ok) / len(frames):.0%})")
    print(f"position error mm: mean {pos_mean:.2f} (limit {MAX_POS_ERROR_MM})")
    print(f"rotation error deg: mean {rot_mean:.3f} (limit {MAX_ROT_ERROR_DEG})")
    print(f"tag 11 fully hidden on {sum(hidden_all)} frames, "
          f"partially hidden on {sum(hidden_some)}")
    print(f"hidden tag wrongly detected: {wrong_hidden}")
    print(f"visible tag checked on {checked_visible} frames, "
          f"wrongly missed: {wrong_visible} (frames {missed_visible})")
    print(f"crosses expected in frame {mid}: {len(expected)}, "
          f"detected: {len(detected)}, matched: {matched}, "
          f"false positives: {false_positives}")
    if distances:
        print(f"match distance px: mean {np.mean(distances):.2f}, "
              f"max {np.max(distances):.2f}")
    print(f"sample frame written to {out_dir}")

    checks = [
        ("solved fraction", len(ok) / len(frames) >= MIN_SOLVED_FRACTION),
        ("mean position error", pos_mean <= MAX_POS_ERROR_MM),
        ("mean rotation error", rot_mean <= MAX_ROT_ERROR_DEG),
        ("occlusion happens", sum(hidden_some) >= MIN_PARTIALLY_HIDDEN_FRAMES),
        ("hidden tag not detected", wrong_hidden == 0),
        ("visible tag always detected", wrong_visible == 0),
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