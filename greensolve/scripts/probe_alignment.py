"""Verify the solved camera against the footage at the check frames.

For each check frame the script detects AprilTags in the matching PNG
frame, projects the surveyed tag corners through the solved pose, and
reports the corner error in pixels.

Conventions (verified against gt.json and the mp4):
  - csv row N  <->  scene/footage frame N+1  <->  gt index N
  - csv rvec is the OpenCV world->camera rotation
  - csv cx/cy/cz mm is the camera centre (world metres after /1000)

Run:  python scripts/probe_alignment.py
"""

import csv
import json
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import paths

DATA = paths.run_dir("test_footage")
CHECK_FRAMES = (1, 45, 75)


def load_poses():
    poses = {}
    with open(os.path.join(DATA, "test_camera.csv"), newline="",
              encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["ok"] != "True":
                continue
            rvec = np.array([float(row["rvec_x"]), float(row["rvec_y"]),
                             float(row["rvec_z"])])
            centre = np.array([float(row["cx_mm"]), float(row["cy_mm"]),
                               float(row["cz_mm"])]) / 1000.0
            poses[int(row["frame"])] = (rvec, centre)
    return poses


def main():
    with open(os.path.join(DATA, "gt.json"), encoding="utf-8") as fh:
        gt = json.load(fh)
    intr = gt["intrinsics"]
    f_px = intr["focal_mm"] / intr["sensor_width_mm"] * intr["width"]
    K = np.array([[f_px, 0.0, intr["width"] / 2.0],
                  [0.0, f_px, intr["height"] / 2.0], [0.0, 0.0, 1.0]])
    tags_mm = {int(k): np.array(v, dtype=np.float64) / 1000.0
               for k, v in gt["tags"].items()}
    poses = load_poses()

    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    detector = cv2.aruco.ArucoDetector(dictionary, cv2.aruco.DetectorParameters())

    for frame in CHECK_FRAMES:
        csv_idx = frame - 1
        img = cv2.imread(os.path.join(DATA, "frames", f"frame_{frame:04d}.png"))
        grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = detector.detectMarkers(grey)
        detected = {int(t): cs.reshape(-1, 2).astype(np.float64)
                    for cs, t in zip(corners, ids.ravel())}
        print(f"scene frame {frame} (csv row {csv_idx}): "
              f"detected tags {sorted(detected)}")
        if csv_idx not in poses:
            print("  no solved pose for this frame")
            continue
        rvec, centre = poses[csv_idx]
        R_wc = cv2.Rodrigues(rvec)[0]
        all_err = []
        for tid, cs in sorted(detected.items()):
            cam_pts = (R_wc @ (tags_mm[tid] - centre).T).T
            pix = (K @ cam_pts.T).T
            pix = pix[:, :2] / pix[:, 2:3]
            err = np.linalg.norm(pix - cs, axis=1)
            all_err.extend(err.tolist())
            print(f"  tag {tid}: mean {err.mean():6.2f} px  "
                  f"max {err.max():6.2f} px")
        if all_err:
            print(f"  overall: mean {np.mean(all_err):.2f} px  "
                  f"max {np.max(all_err):.2f} px")


if __name__ == "__main__":
    main()