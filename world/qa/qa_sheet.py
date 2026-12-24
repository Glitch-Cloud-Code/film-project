"""QA contact sheet: annotate audit renders and montage them.

Runs on system Python (needs cv2):

    python qa_sheet.py [--scene village]

Reads out/qa/report.json and out/qa/views/*.png written by
qa_audit.py. Draws boxes for new issues only (red; clipping pairs
use the overlap region), labels every tile, and writes
out/qa/sheet.png. Whitelisted issues are listed in report.md but
left unmarked so the sheet stays clean.
"""

import argparse
import json
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out", "qa")

COLS = 4
PAD = 6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="village")
    args = ap.parse_args()

    with open(os.path.join(OUT, "report.json"), "r", encoding="utf-8") as fh:
        report = json.load(fh)

    tiles = []
    for view in report["views"]:
        img = cv2.imread(view["path"])
        if img is None:
            print(f"missing render {view['path']}")
            continue
        new = 0
        for it in report["issues"]:
            if it["whitelisted"]:
                continue
            rects = view.get("rects", {})
            rect = rects.get(it["keys"][0]) if len(it["keys"]) == 1 \
                else rects.get("|".join(it["keys"]))
            if rect is None:
                continue
            x0, y0, x1, y1 = [int(v) for v in rect]
            cv2.rectangle(img, (x0, y0), (x1, y1), (0, 0, 255), 2)
            new += 1
        label = f"{view['name']}  {new} new"
        cv2.rectangle(img, (0, 0), (img.shape[1], 22), (0, 0, 0), -1)
        cv2.putText(img, label, (6, 16), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(img)

    if not tiles:
        print("no renders found")
        return 1

    h = max(t.shape[0] for t in tiles)
    w = max(t.shape[1] for t in tiles)
    rows = (len(tiles) + COLS - 1) // COLS
    sheet = np.full((rows * (h + PAD) + PAD, COLS * (w + PAD) + PAD, 3),
                    30, np.uint8)
    for i, t in enumerate(tiles):
        r, c = divmod(i, COLS)
        y = PAD + r * (h + PAD)
        x = PAD + c * (w + PAD)
        sheet[y:y + t.shape[0], x:x + t.shape[1]] = t
    out = os.path.join(OUT, "sheet.png")
    cv2.imwrite(out, sheet)
    print(f"wrote {out} ({sheet.shape[1]}x{sheet.shape[0]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())