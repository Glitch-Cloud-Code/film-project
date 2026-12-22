"""Fast lateral pan at 60 fps across a marker wall.

A fast handheld whip pan moves the camera 4.8 m sideways in 0.65 s,
close to the wall and looking ahead of itself. Tags stream in and out
of view, so the edge frames carry only one or two tags. The chained
solver must anchor those sparse frames from the previous pose instead
of drifting.

Checks:
- sparse frames exist, so the scenario is meaningful,
- the chained solver solves most frames within the error limits,
- rotation error stays low during the fast move,
- no large-step QC flag fires right after a solved frame.

Run: python tests/test_fast_pan_60fps.py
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
from solver.pipeline import solve_sequence
from solver.synthetic import (
    camera_pose,
    make_layout,
    make_tag_images,
    render_frame,
)

SIZE = (1920, 1080)
N_FRAMES = 40          # 0.65 s at 60 fps
LATERAL_MM = 4800.0    # 4.8 m sideways move, about 7.4 m/s: a fast whip
DEPTH_MM = 1600.0      # close to the wall so the view holds few tags
MAX_CENTER_STEP_MM = 150.0  # about 1.2 frames of travel at this speed

MAX_POS_ERROR_MM = 20.0
MAX_ROT_ERROR_DEG = 1.0
MIN_SOLVED_FRACTION = 0.9
MIN_SPARSE_FRAMES = 4


def rotation_error_deg(R_true, R_rec):
    dR = R_true @ R_rec.T
    cos = (np.trace(dR) - 1.0) / 2.0
    cos = min(1.0, max(-1.0, cos))
    return float(np.degrees(np.arccos(cos)))


def fast_pan_path(n_frames):
    """Fast lateral move with a tilt. Returns centers and R.

    The camera stays close to the wall and looks ahead of itself while
    the target tilts up and down, so tags stream past the frame edges
    and sparse frames appear.
    """
    centers = []
    rotations = []
    for i in range(n_frames):
        t = i / (n_frames - 1)
        x = -LATERAL_MM / 2.0 + LATERAL_MM * t
        C = np.array([x, 900.0, DEPTH_MM], dtype=np.float64)
        target = np.array([x * 0.6,
                           700.0 + 300.0 * np.sin(2.0 * np.pi * t),
                           0.0], dtype=np.float64)
        R, _ = camera_pose(C, target)
        centers.append(C)
        rotations.append(R)
    return centers, rotations


def main():
    intrinsics = Intrinsics(focal_mm=24.0, sensor_width_mm=36.0,
                            width=SIZE[0], height=SIZE[1])
    layout = make_layout(120.0)

    detector = MarkerDetector("apriltag")
    tag_images = make_tag_images(detector.dictionary, list(layout.keys()),
                                 side_px=200)

    centers, rotations = fast_pan_path(N_FRAMES)
    frames = [
        render_frame(R, C, intrinsics, layout, tag_images, size=SIZE)
        for C, R in zip(centers, rotations)
    ]

    results = solve_sequence(frames, layout, intrinsics,
                             max_center_step_mm=MAX_CENTER_STEP_MM)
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

    sparse = [r["frame"] for r in results if r["ok"] and r["n_tags"] <= 2]
    # A large-step flag is only unexpected when the previous frame solved
    # fine: the pan itself moves about 123 mm per frame. Across a failed
    # frame the step legitimately doubles or triples.
    unexpected_steps = []
    for i, r in enumerate(results):
        if r["ok"] and r["large_step"]:
            prev_ok = i > 0 and results[i - 1]["ok"]
            if prev_ok:
                unexpected_steps.append(r["frame"])

    print("=== Fast pan 60 fps scenario ===")
    print(f"frames: {len(frames)}, solved: {len(ok)} "
          f"({len(ok) / len(frames):.0%})")
    print(f"position error mm: mean {pos_mean:.2f} (limit {MAX_POS_ERROR_MM})")
    print(f"rotation error deg: mean {rot_mean:.3f} (limit {MAX_ROT_ERROR_DEG})")
    print(f"sparse frames (2 or fewer tags): {len(sparse)} {sparse}")
    print(f"large-step flags after a solved frame: {unexpected_steps}")

    # Save one sample frame for inspection.
    out_dir = os.path.join(paths.DATA, "synthetic", "run_004_fast_pan")
    os.makedirs(out_dir, exist_ok=True)
    mid = N_FRAMES // 2
    cv2.imwrite(os.path.join(out_dir, f"frame_{mid:03d}.png"), frames[mid])
    print(f"sample frame written to {out_dir}")

    checks = [
        ("solved fraction", len(ok) / len(frames) >= MIN_SOLVED_FRACTION),
        ("mean position error", pos_mean <= MAX_POS_ERROR_MM),
        ("mean rotation error", rot_mean <= MAX_ROT_ERROR_DEG),
        ("sparse frames exist", len(sparse) >= MIN_SPARSE_FRAMES),
        ("no unexpected large-step flags", len(unexpected_steps) == 0),
    ]
    failed = [name for name, passed in checks if not passed]
    if failed:
        print("FAILED checks: " + ", ".join(failed))
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())