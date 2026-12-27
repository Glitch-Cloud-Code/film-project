"""World solve test: the solver on rendered tavern frames.

The tavern world carries six AprilTag plates (the render script
world/marker_test_render.py was removed 2026-12-27; git history keeps
it). This test solves the rendered frames against the known
camera path and checks the whole chain end to end: detection on real 3D
geometry, pose recovery against ground truth, and tag identity.

Checks:
- most frames solve,
- solved poses sit near the ground truth path,
- detected tag ids are only tags that exist in the world.

Run: python tests/scenario_world_solve.py
"""

import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from solver.intrinsics import Intrinsics
from solver.pipeline import solve_sequence
from solver.synthetic import camera_pose, rotation_error_deg

REPO = os.path.dirname(ROOT)
MARKER_DIR = os.path.join(REPO, "world", "markertest")
FRAMES_DIR = os.path.join(MARKER_DIR, "frames")

WIDTH = 1280
HEIGHT = 720
FOCAL_MM = 24.0
UP = np.array([0.0, 0.0, 1.0])  # the tavern world is Z-up

MAX_POS_ERROR_MM = 40.0
MAX_ROT_ERROR_DEG = 2.0
MIN_SOLVED_FRACTION = 0.7


def load_layout():
    with open(os.path.join(MARKER_DIR, "layout.json")) as handle:
        raw = json.load(handle)
    return {int(key): np.asarray(value, dtype=np.float64)
            for key, value in raw.items()}


def load_gt():
    with open(os.path.join(MARKER_DIR, "gt.json")) as handle:
        return json.load(handle)


def main():
    if not os.path.isdir(FRAMES_DIR):
        print(f"missing frames: {FRAMES_DIR}; the render script was "
              "removed 2026-12-27 (see git history)")
        return 1
    frames = sorted(
        os.path.join(FRAMES_DIR, name)
        for name in os.listdir(FRAMES_DIR)
        if name.endswith(".png")
    )
    if not frames:
        print(f"no frames in {FRAMES_DIR}; the render script was "
              "removed 2026-12-27 (see git history)")
        return 1
    images = [cv2.imread(path) for path in frames]
    gt = load_gt()
    layout = load_layout()
    if len(images) != len(gt):
        print(f"frame and gt count mismatch: {len(images)} vs {len(gt)}")
        return 1

    intrinsics = Intrinsics(focal_mm=FOCAL_MM, sensor_width_mm=36.0,
                            width=WIDTH, height=HEIGHT)
    results = solve_sequence(images, layout, intrinsics)

    ok = [r for r in results if r["ok"]]
    pos_errors, rot_errors = [], []
    for r, pose in zip(results, gt):
        if not r["ok"]:
            continue
        centre_true = np.asarray(pose["center_mm"], dtype=np.float64)
        target = np.asarray(pose["target_mm"], dtype=np.float64)
        R_true, _ = camera_pose(centre_true, target, up=UP)
        C_rec = np.array([r["cx_mm"], r["cy_mm"], r["cz_mm"]])
        R_rec = cv2.Rodrigues(np.array(r["rvec"]))[0]
        pos_errors.append(float(np.linalg.norm(C_rec - centre_true)))
        rot_errors.append(rotation_error_deg(R_true, R_rec))
    pos_mean = float(np.mean(pos_errors)) if pos_errors else float("nan")
    rot_mean = float(np.mean(rot_errors)) if rot_errors else float("nan")

    # Tag identity check: every detected id must exist in the world.
    from solver.detection import MarkerDetector

    detector = MarkerDetector("apriltag")
    unknown_ids = set()
    for image in images:
        for det in detector.detect(image):
            if det.tag_id not in layout:
                unknown_ids.add(det.tag_id)

    print("=== World solve test ===")
    print(f"frames: {len(images)}, solved: {len(ok)} "
          f"({len(ok) / len(images):.0%})")
    print(f"position error mm: mean {pos_mean:.2f} (limit {MAX_POS_ERROR_MM})")
    print(f"rotation error deg: mean {rot_mean:.3f} (limit {MAX_ROT_ERROR_DEG})")
    print(f"unknown tag ids detected: {sorted(unknown_ids)}")

    report = {
        "frames": len(images),
        "solved": len(ok),
        "pos_mean_mm": pos_mean,
        "rot_mean_deg": rot_mean,
        "unknown_ids": sorted(unknown_ids),
    }
    with open(os.path.join(MARKER_DIR, "solve_report.json"), "w") as handle:
        json.dump(report, handle, indent=1)
    print(f"report written to {MARKER_DIR}")

    checks = [
        ("solved fraction", len(ok) / len(images) >= MIN_SOLVED_FRACTION),
        ("mean position error", pos_mean <= MAX_POS_ERROR_MM),
        ("mean rotation error", rot_mean <= MAX_ROT_ERROR_DEG),
        ("no unknown tags", not unknown_ids),
    ]
    failed = [name for name, passed in checks if not passed]
    if failed:
        print("FAILED checks: " + ", ".join(failed))
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())