"""Make a fold-up block with an AprilTag on each side, one A4 sheet.

Page 1 has tags in two greens, page 2 in black and white. Also writes the 3D
corners of every tag on the folded block (mm, origin in the middle, x right,
y up, z out of the front side) for a later pose solve.

    python greensolve/scripts/make_tag_block.py
"""

import json
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PRINT = os.path.join(HERE, "..", "data", "print")
LAYOUT = os.path.join(HERE, "..", "data", "layouts", "tag_block.json")

DPI = 600
FACE, TAG, TAB = 65.0, 52.0, 9.0          # mm; tag = 8 of 10 modules
X0, Y0 = (210 - 3 * FACE) / 2, 14.0
H = FACE / 2

# side: tag id, column, row on the sheet, top left corner in 3D, right, down
SIDES = {
    "top": (100, 1, 0, (-H, H, -H), (1, 0, 0), (0, 0, 1)),
    "front": (101, 1, 1, (-H, H, H), (1, 0, 0), (0, -1, 0)),
    "bottom": (102, 1, 2, (-H, -H, H), (1, 0, 0), (0, 0, -1)),
    "back": (103, 1, 3, (-H, -H, -H), (1, 0, 0), (0, 1, 0)),
    "left": (104, 0, 1, (-H, H, -H), (0, 0, 1), (0, -1, 0)),
    "right": (105, 2, 1, (H, H, H), (0, 0, -1), (0, -1, 0)),
}


def px(mm):
    return int(round(mm * DPI / 25.4))


def font(mm, bold=False):
    name = "arialbd.ttf" if bold else "arial.ttf"
    return ImageFont.truetype(name, px(mm))


def tag_corners(side):
    """TL, TR, BR, BL of the tag on the folded block, in mm."""
    _, _, _, start, right, down = SIDES[side]
    q = (FACE - TAG) / 2
    start, right, down = map(np.array, (start, right, down))
    return [(start + right * a + down * b).tolist()
            for a, b in ((q, q), (FACE - q, q), (FACE - q, FACE - q),
                         (q, FACE - q))]


def sheet(light, dark, title):
    page = Image.new("RGB", (px(210), px(297)), "white")
    d = ImageDraw.Draw(page)
    edge, thin = (90, 90, 90), px(0.25)

    def tab(points):
        points = [(px(x), px(y)) for x, y in points]
        d.polygon(points, fill=(238, 238, 238))
        d.line(points, fill=edge, width=thin)

    c1, c2 = X0 + FACE, X0 + 2 * FACE
    for row in (0, 2, 3):
        a, b = Y0 + row * FACE, Y0 + (row + 1) * FACE
        cut = TAB
        tab([(c1, a), (c1 - TAB, a + cut), (c1 - TAB, b - cut), (c1, b)])
        tab([(c2, a), (c2 + TAB, a + cut), (c2 + TAB, b - cut), (c2, b)])
    end = Y0 + 4 * FACE
    tab([(c1, end), (c1 + TAB, end + TAB), (c2 - TAB, end + TAB), (c2, end)])

    book = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
    for tag, col, row, *_ in SIDES.values():
        x, y = X0 + col * FACE, Y0 + row * FACE
        d.rectangle([px(x), px(y), px(x + FACE), px(y + FACE)], fill=light)
        bits = cv2.aruco.generateImageMarker(book, tag, 8, borderBits=1)
        q, m = (FACE - TAG) / 2, TAG / 8
        for j, i in np.argwhere(bits < 128):
            d.rectangle([px(x + q + i * m), px(y + q + j * m),
                         px(x + q + (i + 1) * m) - 1,
                         px(y + q + (j + 1) * m) - 1], fill=dark)
        d.rectangle([px(x), px(y), px(x + FACE), px(y + FACE)], outline=edge,
                    width=thin)

    def text(x, y, lines, size=3.2, bold=False):
        for i, line in enumerate(lines):
            d.text((px(x), px(y + i * size * 1.45)), line, fill=(30, 30, 30),
                   font=font(size, bold))

    text(8, 14, ["Tag block"], 6, True)
    text(8, 23, [title, "", "Print at 100 %, matt", "paper, no fit to page.", "",
                 "Check: this line must", "be exactly 50 mm."])
    y = 62
    d.line([px(8), px(y), px(58), px(y)], fill=(30, 30, 30), width=px(0.4))
    for x in (8, 58):
        d.line([px(x), px(y - 2.5), px(x), px(y + 2.5)], fill=(30, 30, 30),
               width=px(0.4))
    text(8, 154, ["1. Glue the sheet to thin", "    card, or use thick paper.",
                  "2. Cut along the outer line.", "    Keep the grey tabs.",
                  "3. Score and fold every line", "    away from the print.",
                  "4. Glue the tabs inside.", "",
                  "Before the last side: fill", "the block with paper, so",
                  "it stays flat and square."])
    text(150, 154, ["Tags on the block:"] + [
        f"{side}: {v[0]}" for side, v in SIDES.items()] + [
        "", "Side: 65 mm", "Tag: 52 mm"])
    return page


def main():
    pages = [sheet((110, 215, 90), (35, 80, 25), "Green version"),
             sheet((255, 255, 255), (0, 0, 0), "Black and white version")]
    os.makedirs(PRINT, exist_ok=True)
    out = os.path.join(PRINT, "tag_block_a4.pdf")
    pages[0].save(out, save_all=True, append_images=pages[1:],
                  resolution=DPI, quality=95)
    with open(LAYOUT, "w", encoding="utf-8") as fh:
        json.dump(dict(family="apriltag_36h11", side_mm=FACE, tag_mm=TAG,
                       corners_mm={str(v[0]): tag_corners(k)
                                   for k, v in SIDES.items()}), fh, indent=1)
    print(os.path.normpath(out))
    return pages


if __name__ == "__main__":
    main()
