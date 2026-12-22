"""Phase 0: validate the solver on a synthetic clip.

Renders a green-screen scene with known fiducial geometry and a known
camera path. Runs the solver. Compares recovered poses against ground
truth. Writes frames and reports into data/synthetic/run_001.

Run: python tests/test_synthetic_solve.py
"""

import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths
from solver.detection import MarkerDetector
from solver.intrinsics import Intrinsics
from solver.pipeline import export_camera_csv, export_report, solve_sequence, summarize
from solver.synthetic import (
    camera_path,
    make_layout,
    make_tag_images,
    render_frame,
)

DATA_DIR = os.path.join(paths.DATA, "synthetic", "run_001")
FRAMES_DIR = os.path.join(DATA_DIR, "frames")

N_FRAMES = 30
SIZE = (1920, 1080)

# Tolerances for clean synthetic data. The real-footage numbers will be
# looser; these catch gross errors only.
MAX_POS_ERROR_MM = 20.0
MAX_ROT_ERROR_DEG = 1.0
MAX_MEAN_REPROJ_PX = 1.0
MIN_SOLVED_FRACTION = 0.9


def rotation_error_deg(R_true, R_rec):
    dR = R_true @ R_rec.T
    cos = (np.trace(dR) - 1.0) / 2.0
    cos = min(1.0, max(-1.0, cos))
    return float(np.degrees(np.arccos(cos)))


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(FRAMES_DIR, exist_ok=True)

    intrinsics = Intrinsics(focal_mm=35.0, sensor_width_mm=36.0,
                            width=SIZE[0], height=SIZE[1])
    layout = make_layout()
    detector = MarkerDetector("apriltag")
    tag_images = make_tag_images(detector.dictionary, list(layout.keys()), side_px=200)

    centers, rotations, _ = camera_path(N_FRAMES)
    frames = [
        render_frame(R, C, intrinsics, layout, tag_images, size=SIZE)
        for C, R in zip(centers, rotations)
    ]
    for i in (0, N_FRAMES // 2, N_FRAMES - 1):
        cv2.imwrite(os.path.join(FRAMES_DIR, f"frame_{i:03d}.png"), frames[i])

    results = solve_sequence(frames, layout, intrinsics)
    summary = summarize(results)

    pos_errors = []
    rot_errors = []
    for r, C_true, R_true in zip(results, centers, rotations):
        if not r["ok"]:
            continue
        C_rec = np.array([r["cx_mm"], r["cy_mm"], r["cz_mm"]])
        R_rec = cv2.Rodrigues(np.array(r["rvec"]))[0]
        pos_errors.append(float(np.linalg.norm(C_rec - C_true)))
        rot_errors.append(rotation_error_deg(R_true, R_rec))

    pos_mean = float(np.mean(pos_errors)) if pos_errors else float("nan")
    pos_max = float(np.max(pos_errors)) if pos_errors else float("nan")
    rot_mean = float(np.mean(rot_errors)) if rot_errors else float("nan")
    rot_max = float(np.max(rot_errors)) if rot_errors else float("nan")

    export_camera_csv(results, os.path.join(DATA_DIR, "camera_path.csv"))
    export_report(results, summary, os.path.join(DATA_DIR, "solve_report.json"))

    print("=== Phase 0 synthetic validation ===")
    print(f"frames: {summary['frames']}, solved: {summary['solved_frames']} "
          f"({summary['solved_fraction']:.0%})")
    print(f"position error mm: mean {pos_mean:.2f}, max {pos_max:.2f} "
          f"(limit mean {MAX_POS_ERROR_MM})")
    print(f"rotation error deg: mean {rot_mean:.3f}, max {rot_max:.3f} "
          f"(limit mean {MAX_ROT_ERROR_DEG})")
    print(f"reprojection px: mean {summary['mean_reproj_mean_px']}, "
          f"max {summary['max_reproj_px']} "
          f"(limit mean {MAX_MEAN_REPROJ_PX})")

    checks = [
        ("solved fraction", summary["solved_fraction"] >= MIN_SOLVED_FRACTION),
        ("mean position error", pos_mean <= MAX_POS_ERROR_MM),
        ("mean rotation error", rot_mean <= MAX_ROT_ERROR_DEG),
        ("mean reprojection", summary["mean_reproj_mean_px"] <= MAX_MEAN_REPROJ_PX),
    ]
    failed = [name for name, passed in checks if not passed]
    if failed:
        print("FAILED checks: " + ", ".join(failed))
        return 1
    print("All checks passed.")
    print(f"Outputs written to {DATA_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())