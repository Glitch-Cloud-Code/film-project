"""Scan the downloaded sample footage and report per-frame AprilTag detections."""
import csv
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solver.detection import MarkerDetector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data", "sample_footage")
VIDEO = os.path.join(DATA, "replica_apriltag.mp4")
OUT_CSV = os.path.join(DATA, "detection_scan.csv")
OUT_DIR = os.path.join(DATA, "annotated")


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    detector = MarkerDetector(family="apriltag", refine=True)
    cap = cv2.VideoCapture(VIDEO)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    rows = []
    annotated = 0
    idx = 0
    while idx < total:
        ok, frame = cap.read()
        if not ok:
            break
        dets = detector.detect(frame)
        ids = sorted(d.tag_id for d in dets)
        rows.append((idx, len(dets), ids))
        if len(dets) >= 3 and annotated < 12:
            vis = frame.copy()
            for d in dets:
                pts = d.corners.astype(np.int32)
                cv2.polylines(vis, [pts], True, (0, 0, 255), 2)
                cv2.putText(vis, str(d.tag_id), (pts[0, 0], pts[0, 1] - 6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
            cv2.imwrite(os.path.join(OUT_DIR, f"annotated_{idx:05d}.png"), vis)
            annotated += 1
        idx += 1
    cap.release()
    with open(OUT_CSV, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["frame", "n_tags", "ids"])
        writer.writerows(rows)
    hits = [r for r in rows if r[1] >= 2]
    print(f"scanned {len(rows)} frames, {len(hits)} frames with >=2 tags")
    if hits:
        first, last = hits[0][0], hits[-1][0]
        print(f"tag segment roughly frames {first}..{last} ({first/30:.0f}s..{last/30:.0f}s)")
        max_ids = max((r[1] for r in hits), default=0)
        print(f"max tags in one frame: {max_ids}")
        print(f"annotated {annotated} frames to {OUT_DIR}")
    ids_seen = sorted({i for r in hits for i in eval(r[2])})
    print(f"tag ids seen: {ids_seen}")


if __name__ == "__main__":
    main()