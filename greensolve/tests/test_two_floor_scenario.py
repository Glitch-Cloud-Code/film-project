"""Two-floor 60 fps scenario with secondary cross marks.

Renders a synthetic two-floor green screen: wall tags on both levels,
ground floor tags, and one dark cross registration mark beside every
tag. The camera path is a gentle 0.5 s move (30 frames at 60 fps).

Checks:
- the chained solver recovers poses across both floors,
- the cross detector finds the registration marks near their projected
  ground-truth positions.

Run: python tests/test_two_floor_scenario.py
"""

import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from solver.detection import MarkerDetector, detect_crosses
from solver.intrinsics import Intrinsics
from solver.pipeline import solve_sequence
from solver.synthetic import (
    camera_path,
    make_cross_positions,
    make_tag_images,
    make_two_floor_layout,
    render_frame,
)

SIZE = (1920, 1080)
N_FRAMES = 30  # 0.5 s at 60 fps

MAX_POS_ERROR_MM = 20.0
MAX_ROT_ERROR_DEG = 1.0
MIN_SOLVED_FRACTION = 0.9
CROSS_MATCH_PX = 10.0


def rotation_error_deg(R_true, R_rec):
    dR = R_true @ R_rec.T
    cos = (np.trace(dR) - 1.0) / 2.0
    cos = min(1.0, max(-1.0, cos))
    return float(np.degrees(np.arccos(cos)))


def project(point, R, C, intrinsics):
    """Project a world point to pixels; returns None when behind camera."""
    p_cam = (np.asarray(point, dtype=np.float64) - C) @ R.T
    if p_cam[2] <= 1.0:
        return None
    proj = intrinsics.K @ p_cam
    return proj[:2] / proj[2]


def match_crosses(detected, expected):
    """Greedy nearest-neighbour match of detected centres to expected.

    Returns (matched count, distances of matched pairs, number of
    detected centres left over as false positives).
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
    # Wider lens so one camera sees both floors.
    intrinsics = Intrinsics(focal_mm=18.0, sensor_width_mm=36.0,
                            width=SIZE[0], height=SIZE[1])
    layout = make_two_floor_layout()
    crosses = make_cross_positions(layout)

    detector = MarkerDetector("apriltag")
    tag_images = make_tag_images(detector.dictionary, list(layout.keys()),
                                 side_px=200)

    centers, rotations, _ = camera_path(
        N_FRAMES, radius_x=300.0, height=1500.0, depth=3000.0,
        target=(0.0, 1600.0, 0.0),
    )
    frames = [
        render_frame(R, C, intrinsics, layout, tag_images, size=SIZE,
                     crosses=crosses)
        for C, R in zip(centers, rotations)
    ]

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

    print("=== Two-floor 60 fps scenario ===")
    print(f"frames: {len(frames)}, solved: {len(ok)} "
          f"({len(ok) / len(frames):.0%})")
    print(f"position error mm: mean {pos_mean:.2f} (limit {MAX_POS_ERROR_MM})")
    print(f"rotation error deg: mean {rot_mean:.3f} (limit {MAX_ROT_ERROR_DEG})")

    # Cross check on the middle frame.
    mid = N_FRAMES // 2
    expected = []
    for cross in crosses.values():
        uv = project(cross["center"], rotations[mid], centers[mid], intrinsics)
        if uv is not None and 0 <= uv[0] <= SIZE[0] and 0 <= uv[1] <= SIZE[1]:
            expected.append(np.asarray(uv))
    detected = detect_crosses(frames[mid])
    matched, distances, false_positives = match_crosses(
        np.asarray(detected), expected)
    print(f"crosses expected in frame: {len(expected)}, "
          f"detected: {len(detected)}, matched: {matched}, "
          f"false positives: {false_positives}")
    if distances:
        print(f"match distance px: mean {np.mean(distances):.2f}, "
              f"max {np.max(distances):.2f}")

    checks = [
        ("solved fraction", len(ok) / len(frames) >= MIN_SOLVED_FRACTION),
        ("mean position error", pos_mean <= MAX_POS_ERROR_MM),
        ("mean rotation error", rot_mean <= MAX_ROT_ERROR_DEG),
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