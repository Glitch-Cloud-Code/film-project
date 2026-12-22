"""Demo stage 4: key the green and composite the actor over the world render.

Reads footage stills and world renders from data/demo and writes the final
composited frames. A simple chroma key stands in for CorridorKey 2.0 here.
"""

import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solver.detection import MarkerDetector

GREEN_BGR = np.array([34.0, 165.0, 64.0])
SELECTED = (0, 15, 29)

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "demo")


def tag_mask(frame, detector):
    """Mask of the printed markers, excluded from the matte like AlphaHint."""
    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    for det in detector.detect(frame):
        cv2.fillConvexPoly(mask, det.corners.astype(np.int32), 255)
    return mask


def key_alpha(frame_bgr):
    """Alpha mask of the foreground subject against the green screen."""
    img = frame_bgr.astype(np.float32)
    dist = np.sqrt(((img - GREEN_BGR) ** 2).sum(axis=2))
    alpha = np.clip((dist - 30.0) / 40.0, 0.0, 1.0)
    return alpha.astype(np.float32)


def despill(frame_bgr, alpha):
    """Remove green spill from the keyed subject edges."""
    img = frame_bgr.astype(np.float32)
    other = np.maximum(img[..., 0], img[..., 2])
    excess = np.clip(img[..., 1] - other, 0.0, None)
    img[..., 1] -= excess * 0.8 * (alpha > 0.9)
    return np.clip(img, 0.0, 255.0).astype(np.uint8)


def main():
    detector = MarkerDetector("apriltag")
    for frame in SELECTED:
        footage = cv2.imread(os.path.join(OUT_DIR, f"footage_{frame:03d}.png"))
        world = cv2.imread(os.path.join(OUT_DIR, f"world_{frame:03d}.png"))
        if footage is None or world is None:
            print(f"frame {frame}: missing input, skipped")
            continue
        alpha = key_alpha(footage)
        alpha[tag_mask(footage, detector) > 0] = 0.0
        keyed = despill(footage, alpha)
        a = alpha[..., None]
        final = (world.astype(np.float32) * (1.0 - a)
                 + keyed.astype(np.float32) * a).astype(np.uint8)
        cv2.imwrite(os.path.join(OUT_DIR, f"final_{frame:03d}.png"), final)
        print(f"frame {frame}: foreground coverage {alpha.mean():.3f}")
    print("wrote final composited frames")


if __name__ == "__main__":
    main()