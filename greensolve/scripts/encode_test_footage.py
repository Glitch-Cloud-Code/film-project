"""Encode the rendered PNG frames into an mp4 clip with OpenCV."""

import glob
import os

import cv2

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data", "test_footage")


def main():
    frames = sorted(glob.glob(os.path.join(DATA, "frames", "frame_*.png")))
    if not frames:
        raise SystemExit("no frames found; run make_test_footage.py first")
    first = cv2.imread(frames[0])
    height, width = first.shape[:2]
    out_path = os.path.join(DATA, "test_footage.mp4")
    writer = cv2.VideoWriter(out_path, cv2.VideoWriter_fourcc(*"mp4v"),
                             30, (width, height))
    for path in frames:
        writer.write(cv2.imread(path))
    writer.release()
    print(f"encoded {len(frames)} frames -> {out_path} "
          f"({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    main()