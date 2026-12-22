"""Extract evenly spaced frames from the downloaded sample footage."""
import os

import cv2

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data", "sample_footage")
VIDEO = os.path.join(DATA, "replica_apriltag.mp4")
OUT_DIR = os.path.join(DATA, "frames")
N_FRAMES = 12


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    cap = cv2.VideoCapture(VIDEO)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"{total} frames, {width}x{height}")
    wanted = {int(total * i / (N_FRAMES - 1)) for i in range(N_FRAMES)}
    saved = 0
    idx = 0
    while idx < total:
        ok, frame = cap.read()
        if not ok:
            break
        if idx in wanted:
            path = os.path.join(OUT_DIR, f"frame_{idx:05d}.png")
            cv2.imwrite(path, frame)
            saved += 1
        idx += 1
    cap.release()
    print(f"saved {saved} frames to {OUT_DIR}")


if __name__ == "__main__":
    main()