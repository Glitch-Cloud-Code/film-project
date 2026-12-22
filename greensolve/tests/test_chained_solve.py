"""Validate temporal chaining in the sequence solver.

The scenario reproduces the real-footage failure mode: some frames show
only one tag because the camera sits close to it. Independent per-frame
PnP can drift or flip on those frames. Chaining feeds the previous
solved pose as the initial guess, which anchors the single-tag frames.

The test also exercises the large-step guard: a frame rendered from a
camera far from its neighbours must raise the large_step flag.

Run: python tests/test_chained_solve.py
"""

import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from solver.intrinsics import Intrinsics
from solver.pipeline import solve_sequence
from solver.synthetic import (
    camera_pose,
    make_layout,
    make_tag_images,
    render_frame,
)

SIZE = (1920, 1080)

MAX_POS_ERROR_MM = 20.0
MAX_ROT_ERROR_DEG = 1.0


def rotation_error_deg(R_true, R_rec):
    dR = R_true @ R_rec.T
    cos = (np.trace(dR) - 1.0) / 2.0
    cos = min(1.0, max(-1.0, cos))
    return float(np.degrees(np.arccos(cos)))


def build_scenes():
    """Return (frames, centers, rotations) for the near/far scenario."""
    intrinsics = Intrinsics(focal_mm=35.0, sensor_width_mm=36.0,
                            width=SIZE[0], height=SIZE[1])
    layout = make_layout()

    from solver.detection import MarkerDetector
    detector = MarkerDetector("apriltag")
    tag_images = make_tag_images(detector.dictionary, list(layout.keys()),
                                 side_px=200)

    # Near poses: close to tag 10, single tag in view.
    # Far poses: centred, tags 10 and 11 in view.
    near = [(-900.0, 400.0, 700.0), (-850.0, 450.0, 750.0),
            (-950.0, 380.0, 650.0)]
    far = [(0.0, 400.0, 2500.0), (50.0, 420.0, 2500.0)]
    plan = [near[0], far[0], near[1], far[1], near[2],
            far[0], near[0], far[1], near[1], far[0]]
    # One far-away outlier frame to exercise the large-step guard.
    plan.append((0.0, 400.0, 6000.0))

    centers = [np.array(c, dtype=np.float64) for c in plan]
    rotations = []
    for C in centers:
        # Near frames look at tag 10; far frames look straight at the wall.
        target = np.array([-1200.0, 400.0, 0.0]) if C[2] < 1500.0 \
            else np.array([0.0, 400.0, 0.0])
        R, _ = camera_pose(C, target)
        rotations.append(R)

    frames = [render_frame(R, C, intrinsics, layout, tag_images, size=SIZE)
              for C, R in zip(centers, rotations)]
    return frames, centers, rotations, intrinsics, layout


def pose_errors(results, centers, rotations):
    """Per-frame position and rotation errors for solved frames."""
    pos, rot = [], []
    for r, C_true, R_true in zip(results, centers, rotations):
        if not r["ok"]:
            pos.append(float("inf"))
            rot.append(float("inf"))
            continue
        C_rec = np.array([r["cx_mm"], r["cy_mm"], r["cz_mm"]])
        R_rec = cv2.Rodrigues(np.array(r["rvec"]))[0]
        pos.append(float(np.linalg.norm(C_rec - C_true)))
        rot.append(rotation_error_deg(R_true, R_rec))
    return pos, rot


def mean(xs):
    """Mean over finite values only; failed frames are covered by other
    checks (solved count), so they must not distort the error mean."""
    xs = np.asarray(xs, dtype=np.float64)
    finite = xs[np.isfinite(xs)]
    return float(np.mean(finite)) if finite.size else float("nan")


def main():
    frames, centers, rotations, intrinsics, layout = build_scenes()

    # Sanity: count tags visible per frame with the detector.
    from solver.detection import MarkerDetector
    detector = MarkerDetector("apriltag")
    n_tags = [len(detector.detect(f)) for f in frames]
    single_tag_frames = [i for i, n in enumerate(n_tags) if n == 1]

    plain = solve_sequence(frames, layout, intrinsics, chain=False)
    chained = solve_sequence(frames, layout, intrinsics, chain=True,
                             max_center_step_mm=2500.0)

    plain_pos, plain_rot = pose_errors(plain, centers, rotations)
    chain_pos, chain_rot = pose_errors(chained, centers, rotations)
    # The last frame is the deliberate outlier; accuracy stats skip it.
    plain_pos, plain_rot = plain_pos[:-1], plain_rot[:-1]
    chain_pos, chain_rot = chain_pos[:-1], chain_rot[:-1]

    print("=== Chained solve validation ===")
    print(f"frames: {len(frames)}, tags per frame: {n_tags}")
    print(f"single-tag frames: {single_tag_frames}")
    print(f"plain  : solved {sum(r['ok'] for r in plain)}/{len(frames)}, "
          f"mean pos {mean(plain_pos):.2f} mm, mean rot {mean(plain_rot):.3f} deg")
    print(f"chained: solved {sum(r['ok'] for r in chained)}/{len(frames)}, "
          f"mean pos {mean(chain_pos):.2f} mm, mean rot {mean(chain_rot):.3f} deg")
    for i, (p, c) in enumerate(zip(plain_pos, chain_pos)):
        print(f"  frame {i}: plain {p:8.2f} mm | chained {c:8.2f} mm")

    # The guard must flag the far-away outlier frame (index 10).
    guard_ok = chained[10].get("large_step", False)
    # Every other solved frame must be inside the step budget.
    guard_fp = [i for i, r in enumerate(chained[:-1])
                if r["ok"] and r.get("large_step", False)]
    print(f"large_step flag on outlier frame: {guard_ok}, "
          f"false positives on other frames: {guard_fp}")

    # The guard must never let a chained result be worse than the plain one.
    guard_regression = [
        i for i, (p, c) in enumerate(zip(plain, chained))
        if p["ok"] and c["ok"]
        and c["reproj_mean_px"] > p["reproj_mean_px"] + 1e-9
    ]
    any_guessed = any(r.get("guessed", False) for r in chained)

    checks = [
        ("chained solves all frames",
         sum(r["ok"] for r in chained) == len(frames)),
        ("chained no worse than plain (solved count)",
         sum(r["ok"] for r in chained) >= sum(r["ok"] for r in plain)),
        ("chained mean position error", mean(chain_pos) <= MAX_POS_ERROR_MM),
        ("chained mean rotation error", mean(chain_rot) <= MAX_ROT_ERROR_DEG),
        ("scenario has single-tag frames", len(single_tag_frames) > 0),
        ("single-tag frames solved",
         all(chained[i]["ok"] for i in single_tag_frames)),
        ("chaining is used somewhere", any_guessed),
        ("guard never regresses reprojection", not guard_regression),
        ("guard flags the outlier", guard_ok),
        ("guard has no false positives", not guard_fp),
    ]
    failed = [name for name, ok in checks if not ok]
    if failed:
        print("FAILED checks: " + ", ".join(failed))
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())