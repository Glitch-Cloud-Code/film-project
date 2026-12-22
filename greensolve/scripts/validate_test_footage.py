"""Validate the camera solver on the rendered test footage.

Reads test_footage.mp4 from the newest run folder under data/test_footage.
It solves every frame against the known tag layout and compares the
solved camera poses with the ground truth in gt.json. Pass --run=NAME
to validate a named run folder.

Run from anywhere (paths resolve against the repo):
  python greensolve/scripts/validate_test_footage.py
"""

import argparse
import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from solver.intrinsics import Intrinsics
from solver.pipeline import (export_camera_csv, export_report, solve_sequence,
                             summarize)

import paths


def main():
    parser = argparse.ArgumentParser(description="Validate the camera solve.")
    parser.add_argument("--run", default=None,
                        help="run folder name, default the newest run")
    args = parser.parse_args()
    data = paths.run_dir("test_footage", args.run)

    with open(os.path.join(data, "gt.json")) as fh:
        gt = json.load(fh)

    intr = gt["intrinsics"]
    intrinsics = Intrinsics(intr["focal_mm"], intr["sensor_width_mm"],
                            intr["width"], intr["height"])
    layout = {int(k): np.array(v, dtype=np.float64)
              for k, v in gt["tags"].items()}

    cap = cv2.VideoCapture(os.path.join(data, "test_footage.mp4"))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    print(f"read {len(frames)} frames from the clip")

    results = solve_sequence(frames, layout, intrinsics)
    summary = summarize(results)

    pos_errors = []
    rot_errors = []
    offsets = []
    for result, matrix in zip(results, gt["frames"]):
        if not result["ok"]:
            offsets.append(None)
            continue
        m = np.array(matrix, dtype=np.float64)
        rw = m[:3, :3]
        c_gt = m[:3, 3] * 1000.0
        r_gt = np.stack([rw[:, 0], -rw[:, 1], -rw[:, 2]], axis=0)
        c_sol = np.array([result["cx_mm"], result["cy_mm"], result["cz_mm"]])
        pos_errors.append(float(np.linalg.norm(c_sol - c_gt)))
        r_solve = cv2.Rodrigues(np.array(result["rvec"]))[0]
        angle = np.arccos(np.clip((np.trace(r_solve.T @ r_gt) - 1.0) / 2.0,
                                  -1.0, 1.0))
        rot_errors.append(float(np.degrees(angle)))
        offsets.append(c_sol - c_gt)

    # Jitter: second difference of the solve-vs-truth offset. The true
    # camera path is smooth, so curvature in this offset is solver noise,
    # not camera motion.
    jitter = []
    for i in range(1, len(offsets) - 1):
        prev, now, nxt = offsets[i - 1], offsets[i], offsets[i + 1]
        if prev is None or now is None or nxt is None:
            continue
        jitter.append(float(np.linalg.norm(prev - 2.0 * now + nxt)))
    jitter_mean = float(np.mean(jitter)) if jitter else None

    summary["pos_mean_mm"] = round(float(np.mean(pos_errors)), 2) if pos_errors else None
    summary["pos_max_mm"] = round(float(np.max(pos_errors)), 2) if pos_errors else None
    summary["rot_mean_deg"] = round(float(np.mean(rot_errors)), 3) if rot_errors else None
    summary["rot_max_deg"] = round(float(np.max(rot_errors)), 3) if rot_errors else None
    summary["jitter_mean_mm"] = (round(jitter_mean, 2)
                                 if jitter_mean is not None else None)

    print(json.dumps(summary, indent=1))
    export_camera_csv(results, os.path.join(data, "test_camera.csv"))
    export_report(results, summary, os.path.join(data, "test_report.json"))
    print("wrote test_camera.csv and test_report.json")


if __name__ == "__main__":
    main()