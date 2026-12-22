"""Turn measured tag records into solver-ready corner points.

Reads data/layouts/set_layout.json and writes data/layouts/
set_layout_points.json, which the solve scripts load in place of the
synthetic layout.
"""

import json
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import paths

DATA = paths.layouts_dir()

FACINGS = {
    "+x": (1.0, 0.0, 0.0),
    "-x": (-1.0, 0.0, 0.0),
    "+y": (0.0, 1.0, 0.0),
    "-y": (0.0, -1.0, 0.0),
    "+z": (0.0, 0.0, 1.0),
    "-z": (0.0, 0.0, -1.0),
}


def corner_points(center, facing, side_mm):
    """Return TL, TR, BR, BL world corners in mm for one tag."""
    normal = np.array(FACINGS[facing], dtype=np.float64)
    if abs(normal[1]) >= 0.9:
        up = np.array([0.0, 0.0, -1.0 if normal[1] > 0 else 1.0])
    else:
        up = np.array([0.0, 1.0, 0.0])
    right = np.cross(up, normal)
    right /= np.linalg.norm(right)
    up = np.cross(normal, right)
    up /= np.linalg.norm(up)
    h = side_mm / 2.0
    c = np.asarray(center, dtype=np.float64)
    return [
        (c + h * up - h * right).tolist(),
        (c + h * up + h * right).tolist(),
        (c - h * up + h * right).tolist(),
        (c - h * up - h * right).tolist(),
    ]


def main():
    with open(os.path.join(DATA, "set_layout.json"), encoding="utf-8") as fh:
        record = json.load(fh)
    layout = {}
    for tag in record["tags"]:
        layout[str(tag["id"])] = corner_points(
            tag["center_mm"], tag["facing"], float(tag["side_mm"])
        )
    out = os.path.join(DATA, "set_layout_points.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(layout, fh, indent=2)
    print(f"wrote {out} with {len(layout)} tags")
    for tag_id, corners in layout.items():
        print(f"tag {tag_id}: center {corners[0]} .. corners ready")


if __name__ == "__main__":
    main()