"""Write the AprilTag plate PNGs used by the world marker tests.

Each plate is a 512 px white square carrying one AprilTag 36h11 bitmap
at 320 mm of a 400 mm plate, so the quiet zone is printed. The Blender
scripts load these images onto tag planes in the tavern world.

Run: python make_tag_textures.py
"""

import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TAG_DIR = os.path.join(HERE, "markertest", "tags")

TAG_IDS = (11, 12, 13, 14, 15, 16, 21, 22)
PLATE_PX = 512
# 240 mm tag on a 300 mm plate: the bitmap occupies 80 percent.
TAG_PX = int(PLATE_PX * 0.8)


def make_plate(dictionary, tag_id):
    """One white plate with the tag bitmap centred."""
    marker = cv2.aruco.generateImageMarker(dictionary, tag_id, TAG_PX, 1)
    plate = np.full((PLATE_PX, PLATE_PX), 255, dtype=np.uint8)
    pad = (PLATE_PX - TAG_PX) // 2
    plate[pad:pad + TAG_PX, pad:pad + TAG_PX] = marker
    return plate


def main():
    os.makedirs(TAG_DIR, exist_ok=True)
    dictionary = cv2.aruco.getPredefinedDictionary(
        cv2.aruco.DICT_APRILTAG_36H11)
    for tag_id in TAG_IDS:
        plate = make_plate(dictionary, tag_id)
        path = os.path.join(TAG_DIR, f"tag_{tag_id}.png")
        cv2.imwrite(path, plate)
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())