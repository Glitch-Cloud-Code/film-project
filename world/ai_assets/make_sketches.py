"""Draw simple front-view sketch inputs for TripoSG generation.

One PNG per tavern prop: barrel, crate, lantern, tankard. White
background, dark strokes, centred. Run with system Python:
  python make_sketches.py
Writes the PNGs next to this script.
"""

import math
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = 512
INK = (40, 40, 40)
THICK = 3


def canvas():
    img = np.full((SIZE, SIZE, 3), 255, np.uint8)
    return img


def save(img, name):
    cv2.imwrite(os.path.join(HERE, name), img)
    print("wrote", name)


def barrel():
    img = canvas()
    # Bulging silhouette, mirrored sides, integer coordinates.
    left, right = [], []
    for i in range(41):
        t = i / 40.0
        y = int(90 + 330 * t)
        bulge = int(55 * math.sin(math.pi * t))
        left.append((205 - bulge, y))
        right.append((307 + bulge, y))
    cv2.polylines(img, [np.array(left, np.int32)], False, INK, THICK)
    cv2.polylines(img, [np.array(right, np.int32)], False, INK, THICK)
    cv2.line(img, left[0], right[0], INK, THICK)
    cv2.line(img, left[-1], right[-1], INK, THICK)
    # Two hoops.
    for y in (170, 340):
        t = (y - 90) / 330.0
        bulge = int(55 * math.sin(math.pi * t))
        cv2.line(img, (205 - bulge, y), (307 + bulge, y), INK, THICK)
    # Staves.
    for x in (235, 256, 277):
        cv2.line(img, (x, 95), (x, 415), INK, 2)
    save(img, "sketch_barrel.png")


def crate():
    img = canvas()
    cv2.rectangle(img, (150, 150), (362, 362), INK, THICK)
    cv2.rectangle(img, (170, 170), (342, 342), INK, 2)
    cv2.line(img, (170, 170), (342, 342), INK, 2)
    cv2.line(img, (342, 170), (170, 342), INK, 2)
    save(img, "sketch_crate.png")


def lantern():
    img = canvas()
    # Body.
    cv2.rectangle(img, (200, 200), (312, 380), INK, THICK)
    cv2.rectangle(img, (222, 225), (290, 350), INK, 2)
    # Cap.
    cv2.polylines(img, [np.array([(185, 200), (256, 150), (327, 200)],
                                 np.int32)], False, INK, THICK)
    # Ring.
    cv2.circle(img, (256, 125), 22, INK, THICK)
    cv2.line(img, (256, 147), (256, 152), INK, THICK)
    save(img, "sketch_lantern.png")


def tankard():
    img = canvas()
    # Body.
    cv2.rectangle(img, (185, 190), (320, 390), INK, THICK)
    cv2.ellipse(img, (252, 190), (67, 18), 0, 180, 360, INK, THICK)
    cv2.ellipse(img, (252, 390), (67, 18), 0, 0, 180, INK, THICK)
    # Handle.
    cv2.ellipse(img, (345, 290), (45, 70), 0, -90, 90, INK, THICK)
    cv2.ellipse(img, (345, 290), (28, 48), 0, -90, 90, INK, 2)
    save(img, "sketch_tankard.png")


if __name__ == "__main__":
    barrel()
    crate()
    lantern()
    tankard()