"""Flythrough solve test: the solver on frames along the tavern walk.

The frames come from world/flythrough_solve_render.py (removed
2026-12-27; git history keeps it): the camera walks
the flythrough path (village path, door, ground floor, stair, hall) while
tag plates sit on the ground and first-floor walls. This test solves
those frames against the known path and checks the chain end to end.

Checks:
- at least half the frames solve,
- solved poses sit near the ground truth path,
- detected tag ids are only tags that exist in the world.

Run: python tests/scenario_flythrough_solve.py
"""

import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from solver.intrinsics import Intrinsics
from solver.detection import MarkerDetector
from solver.pipeline import solve_sequence
from solver.synthetic import camera_pose, rotation_error_deg

REPO = os.path.dirname(ROOT)
TEST_DIR = os.path.join(REPO, "world", "flythroughtest")
FRAMES_DIR = os.path.join(TEST_DIR, "frames")

WIDTH = 960
HEIGHT = 540
FOCAL_MM = 24.0
UP = np.array([0.0, 0.0, 1.0])  # the tavern world is Z-up

MIN_SOLVED_FRACTION = 0.5
# Integration tolerance: the walk sees tags at oblique angles and over
# long distances, so errors are larger than the head-on marker test.
MAX_POS_ERROR_MM = 150.0
MAX_ROT_ERROR_DEG = 2.5
# Tags farther than this are too small on screen for a stable PnP; the
# test reports them but leaves them out of the error statistics.
MAX_TAG_DEPTH_MM = 5000.0


def load_json(name):
    with open(os.path.join(TEST_DIR, name)) as handle:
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
    gt = load_json("gt.json")
    layout = {int(k): np.asarray(v, dtype=np.float64)
              for k, v in load_json("layout.json").items()}
    if len(images) != len(gt):
        print(f"frame and gt count mismatch: {len(images)} vs {len(gt)}")
        return 1

    intrinsics = Intrinsics(focal_mm=FOCAL_MM, sensor_width_mm=36.0,
                            width=WIDTH, height=HEIGHT)
    results = solve_sequence(images, layout, intrinsics)

    ok = [r for r in results if r["ok"]]
    detector = MarkerDetector("apriltag")
    unknown_ids = set()
    pos_errors, rot_errors = [], []
    deep_frames = 0
    for r, pose in zip(results, gt):
        if not r["ok"]:
            continue
        detections = detector.detect(images[r["frame"]])
        for det in detections:
            if det.tag_id not in layout:
                unknown_ids.add(det.tag_id)
        centre_true = np.asarray(pose["center_mm"], dtype=np.float64)
        target = np.asarray(pose["target_mm"], dtype=np.float64)
        R_true, _ = camera_pose(centre_true, target, up=UP)
        # Skip frames whose nearest tag is too far for a stable PnP.
        depths = []
        for det in detections:
            centre = layout[det.tag_id].mean(axis=0)
            depths.append(float(((centre - centre_true) @ R_true.T)[2]))
        if depths and min(depths) > MAX_TAG_DEPTH_MM:
            deep_frames += 1
            continue
        C_rec = np.array([r["cx_mm"], r["cy_mm"], r["cz_mm"]])
        R_rec = cv2.Rodrigues(np.array(r["rvec"]))[0]
        pos_errors.append(float(np.linalg.norm(C_rec - centre_true)))
        rot_errors.append(rotation_error_deg(R_true, R_rec))
    pos_mean = float(np.mean(pos_errors)) if pos_errors else float("nan")
    rot_mean = float(np.mean(rot_errors)) if rot_errors else float("nan")

    print("=== Flythrough solve test ===")
    print(f"frames: {len(images)}, solved: {len(ok)} "
          f"({len(ok) / len(images):.0%})")
    print(f"frames skipped, tags beyond {MAX_TAG_DEPTH_MM:.0f} mm: "
          f"{deep_frames}")
    print(f"position error mm: mean {pos_mean:.2f} (limit {MAX_POS_ERROR_MM})")
    print(f"rotation error deg: mean {rot_mean:.3f} (limit {MAX_ROT_ERROR_DEG})")
    print(f"unknown tag ids detected: {sorted(unknown_ids)}")

    report = {
        "frames": len(images),
        "solved": len(ok),
        "deep_frames_skipped": deep_frames,
        "pos_mean_mm": pos_mean,
        "rot_mean_deg": rot_mean,
        "unknown_ids": sorted(unknown_ids),
    }
    with open(os.path.join(TEST_DIR, "solve_report.json"), "w") as handle:
        json.dump(report, handle, indent=1)
    print(f"report written to {TEST_DIR}")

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
    raise SystemExit(main())