import os
import sys

import cv2

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

try:
    DATA = paths.latest_run("test_footage")
except FileNotFoundError:
    DATA = paths.run_dir("test_footage", create=True)
out = os.path.join(DATA, "tags")
os.makedirs(out, exist_ok=True)
dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
for tag_id in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22):
    image = cv2.aruco.generateImageMarker(dictionary, tag_id, 512, 1)
    cv2.imwrite(os.path.join(out, f"tag_{tag_id}.png"), image)
print("tags written:", sorted(os.listdir(out)))
