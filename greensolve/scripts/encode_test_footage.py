"""Encode the rendered PNG frames into an mp4 clip with OpenCV.

Writes into the newest run folder under data/test_footage.
Pass --run=NAME to target a named run folder.
"""

import argparse
import glob
import os
import sys

import cv2

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths


def main():
    parser = argparse.ArgumentParser(description="Encode test footage frames.")
    parser.add_argument("--run", default=None,
                        help="run folder name, default the newest run")
    args = parser.parse_args()
    data = paths.run_dir("test_footage", args.run)
    frames = sorted(glob.glob(os.path.join(data, "frames", "frame_*.png")))
    if not frames:
        raise SystemExit("no frames found; run make_test_footage.py first")
    first = cv2.imread(frames[0])
    height, width = first.shape[:2]
    out_path = os.path.join(data, "test_footage.mp4")
    writer = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*"mp4v"),
                             30, (width, height))
    for path in frames:
        writer.write(cv2.imread(path))
    writer.release()
    print(f"encoded {len(frames)} frames -> {out_path} "
          f"({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    main()