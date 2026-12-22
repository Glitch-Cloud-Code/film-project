"""Blend the 3D marker renders over the footage to check camera alignment.

If a marker lands exactly on its tag in the footage, the solved camera is
aligned. A 50/50 blend makes misalignment visible as ghosting.
"""

import os
import sys

import cv2
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

DATA = paths.run_dir("test_footage")
OUT = os.path.join(DATA, "aligned")
os.makedirs(OUT, exist_ok=True)

for frame in (1, 45, 75):
    markers = cv2.imread(os.path.join(DATA, f"markers_{frame:03d}.png"),
                         cv2.IMREAD_UNCHANGED)
    footage = cv2.imread(os.path.join(DATA, "frames", f"frame_{frame:04d}.png"),
                         cv2.IMREAD_COLOR)
    if markers is None or footage is None:
        print(f"frame {frame}: missing markers={markers is not None} "
              f"footage={footage is not None}")
        continue

    # Markers are BGRA. Composite over black using their alpha.
    if markers.shape[2] == 4:
        alpha = markers[:, :, 3:4].astype(np.float32) / 255.0
        markers_rgb = markers[:, :, :3].astype(np.float32) * alpha
    else:
        markers_rgb = np.zeros_like(footage, dtype=np.float32)

    foot = footage.astype(np.float32)
    blend = (0.5 * foot + 0.5 * markers_rgb).astype(np.uint8)
    cv2.imwrite(os.path.join(OUT, f"aligned_{frame:03d}.png"), blend)

    # Report how much of the frame the markers cover.
    cover = float((markers[:, :, 3] > 128).mean()) if markers.shape[2] == 4 else 0.0
    print(f"frame {frame}: marker coverage {cover * 100:.2f}% of frame")

print("done")