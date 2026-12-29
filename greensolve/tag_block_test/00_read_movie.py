"""Movie to two arrays: grey 4K for the cubes, colour 1920 for everything else.

    python 00_read_movie.py WORK CLIP
"""
import os
import sys

import cv2
import numpy as np

work, clip = sys.argv[1:3]
movie = cv2.VideoCapture(os.path.join(os.path.dirname(os.path.abspath(
    __file__)), "..", "data", "real_test_footage", clip + ".mov"))
grey, colour = [], []
while True:
    ok, frame = movie.read()
    if not ok:
        break
    grey.append(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    colour.append(cv2.resize(frame, (1920, 1080), interpolation=cv2.INTER_AREA))
os.makedirs(work + "/gray", exist_ok=True)
np.save(f"{work}/gray/F{clip}.npy", np.array(grey))
np.save(f"{work}/gray/C{clip}.npy", np.array(colour))
print(clip, len(grey), "frames")
