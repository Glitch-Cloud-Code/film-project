"""Generate printable A4 marker sheets for camera tracking.

Each sheet carries AprilTag 36h11 markers at a chosen physical side length,
plus a 100 mm check square on the first sheet to verify print scale.
Print the PNGs at 100 percent on matte paper.
"""

import argparse
import os

import cv2
import numpy as np

DPI = 300
A4_PX = (2480, 3508)
CHECK_MM = 100.0
TAGS_PER_SHEET = 1


def mm_to_px(mm):
    return int(round(mm / 25.4 * DPI))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", default="10,11,12,13")
    parser.add_argument("--side-mm", type=float, default=120.0)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    ids = [int(v) for v in args.ids.split(",")]
    out_dir = args.out or os.path.join(
        os.path.dirname(__file__), "..", "data", "print"
    )
    os.makedirs(out_dir, exist_ok=True)

    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
    side_px = mm_to_px(args.side_mm)
    check_px = mm_to_px(CHECK_MM)

    for sheet, chunk_start in enumerate(range(0, len(ids), TAGS_PER_SHEET)):
        chunk = ids[chunk_start:chunk_start + TAGS_PER_SHEET]
        sheet_img = np.full((A4_PX[1], A4_PX[0], 3), 255, dtype=np.uint8)
        top = mm_to_px(20)
        for tag_id in chunk:
            marker = cv2.aruco.generateImageMarker(
                dictionary, tag_id, side_px, 1
            )
            if marker.ndim == 2:
                marker = cv2.cvtColor(marker, cv2.COLOR_GRAY2BGR)
            left = (A4_PX[0] - side_px) // 2
            sheet_img[top:top + side_px, left:left + side_px] = marker
            label = f"id {tag_id}  side {args.side_mm:.0f} mm  print at 100%"
            cv2.putText(sheet_img, label, (left, top + side_px + 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 3)
            top += side_px + mm_to_px(25)
        check_left = (A4_PX[0] - check_px) // 2
        check_top = A4_PX[1] - check_px - mm_to_px(25)
        cv2.rectangle(sheet_img, (check_left, check_top),
                      (check_left + check_px, check_top + check_px),
                      (0, 0, 0), 4)
        cv2.putText(sheet_img, "measure this square: 100 mm",
                    (check_left, check_top - 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 0), 3)
        path = os.path.join(out_dir, f"marker_sheet_{sheet:02d}.png")
        cv2.imwrite(path, sheet_img)
        print(f"wrote {path} with tags {chunk}")


if __name__ == "__main__":
    main()