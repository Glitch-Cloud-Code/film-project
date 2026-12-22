"""Demo stage 2: solve the demo footage with the marker pipeline.

Reads data/demo/footage.mp4, detects AprilTags, solves each frame, and
exports the camera CSV plus a QC report for the Blender stage.
"""

import os
import sys

import cv2

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solver.intrinsics import Intrinsics
from solver.pipeline import export_camera_csv, export_report, solve_sequence, summarize
from solver import synthetic as S

SIZE = (1280, 720)
FOCAL_MM = 35.0
SENSOR_MM = 36.0

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "demo")


def read_frames(video_path):
    cap = cv2.VideoCapture(video_path)
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    return frames


def main():
    video_path = os.path.join(OUT_DIR, "footage.mp4")
    frames = read_frames(video_path)
    print(f"read {len(frames)} frames from footage")
    intrinsics = Intrinsics(FOCAL_MM, SENSOR_MM, SIZE[0], SIZE[1])
    layout = S.make_layout(120.0)
    results = solve_sequence(frames, layout, intrinsics)
    summary = summarize(results)
    print(summary)
    export_camera_csv(results, os.path.join(OUT_DIR, "demo_camera.csv"))
    export_report(results, summary, os.path.join(OUT_DIR, "demo_report.json"))
    print("wrote demo_camera.csv and demo_report.json")


if __name__ == "__main__":
    main()