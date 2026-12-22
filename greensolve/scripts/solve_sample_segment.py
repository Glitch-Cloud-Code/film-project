"""Dry-run the camera solver on the downloaded sample footage.

The sample video shows a printed L-shaped bar carrying three AprilTags
(ids 0, 1, 2). The video's own UI discloses 100 mm arm centres and
32 mm tags. The bar plane is the world Z=0 plane. Tag id to bar slot
mapping is unknown, so this script tries all six permutations on early
frames and keeps the one with the lowest reprojection error.
"""

import itertools
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from solver.detection import MarkerDetector
from solver.intrinsics import Intrinsics
from solver.pipeline import export_camera_csv, export_report, solve_sequence, summarize

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data", "sample_footage")
VIDEO = os.path.join(DATA, "replica_apriltag.mp4")
OUT_DIR = DATA
FRAME_START = 0      # 0 s, start of the handheld shoot
FRAME_END = 1500     # 50 s, end of the handheld shoot
ARM_MM = 150.0
TAG_SIDE_MM = 32.0
FOCAL_MM = 24.0      # nominal guess, the sample camera is unknown
SENSOR_MM = 36.0
WIDTH, HEIGHT = 640, 360

SLOTS = {"corner": (0.0, 0.0), "h_end": (ARM_MM, 0.0), "v_end": (0.0, ARM_MM)}


def tag_corners(center_xy, half):
    """Canonical OpenCV corner order TL, TR, BR, BL in the bar plane."""
    x, y = center_xy
    return np.array(
        [[x - half, y + half, 0.0],
         [x + half, y + half, 0.0],
         [x + half, y - half, 0.0],
         [x - half, y - half, 0.0]],
        dtype=np.float64,
    )


def build_layout(id_to_slot):
    half = TAG_SIDE_MM / 2.0
    return {tag_id: tag_corners(SLOTS[slot], half) for tag_id, slot in id_to_slot.items()}


def read_frames():
    cap = cv2.VideoCapture(VIDEO)
    cap.set(cv2.CAP_PROP_POS_FRAMES, FRAME_START)
    frames = []
    idx = FRAME_START
    while idx < FRAME_END:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
        idx += 1
    cap.release()
    return frames


def pick_mapping(frames, intrinsics):
    detector = MarkerDetector("apriltag", refine=True)
    detections = []
    for frame in frames:
        det = detector.detect(frame)
        ids = {d.tag_id for d in det}
        if len(ids) == 3:
            detections.append(det)
        if len(detections) >= 80:
            break
    ids = sorted({d.tag_id for det in detections for d in det})
    if len(ids) != 3:
        print(f"expected 3 tag ids, saw {ids}")
        return None, detections
    print(f"collected {len(detections)} three-tag frames for mapping search")
    best = None
    best_err = None
    for perm in itertools.permutations(ids):
        layout = build_layout(dict(zip(perm, ("corner", "h_end", "v_end"))))
        errs = []
        for det in detections:
            from solver.solve import solve_frame
            res = solve_frame(det, layout, intrinsics)
            if res is not None:
                errs.append(res["reproj_mean_px"])
        if not errs:
            continue
        mean = float(np.mean(errs))
        print(f"mapping {perm}: mean reproj {mean:.2f} px over {len(errs)} frames")
        if best_err is None or mean < best_err:
            best, best_err = dict(zip(perm, ("corner", "h_end", "v_end"))), mean
    return best, detections


def calibrate_focal(frames, layout, mapping):
    """Sweep focal length on three-tag frames and keep the best mean error."""
    from solver.solve import solve_frame
    detector = MarkerDetector("apriltag", refine=True)
    probe = []
    for frame in frames:
        det = detector.detect(frame)
        if len(det) == 3 and {d.tag_id for d in det} == set(mapping):
            probe.append(det)
        if len(probe) >= 60:
            break
    best = None
    best_err = None
    for f_px in np.arange(320, 761, 40):
        intr = Intrinsics(focal_mm=f_px * SENSOR_MM / WIDTH,
                          sensor_width_mm=SENSOR_MM,
                          width=WIDTH, height=HEIGHT)
        errs = []
        for det in probe:
            res = solve_frame(det, layout, intr)
            if res is not None:
                errs.append(res["reproj_mean_px"])
        if not errs:
            continue
        mean = float(np.mean(errs))
        print(f"  focal {f_px:.0f} px: mean reproj {mean:.2f} px over {len(errs)} frames")
        if best_err is None or mean < best_err:
            best, best_err = intr, mean
    return best


def main():
    intrinsics = Intrinsics(focal_mm=FOCAL_MM, sensor_width_mm=SENSOR_MM,
                            width=WIDTH, height=HEIGHT)
    frames = read_frames()
    print(f"read {len(frames)} frames")
    mapping, _ = pick_mapping(frames, intrinsics)
    if mapping is None:
        print("no usable mapping found")
        return
    print(f"chosen mapping: {mapping}")
    layout = build_layout(mapping)
    intrinsics = calibrate_focal(frames, layout, mapping)
    print(f"chosen focal: {intrinsics.focal_mm * WIDTH / SENSOR_MM:.0f} px")
    results = solve_sequence(frames, layout, intrinsics)
    summary = summarize(results)
    print(summary)
    with_det = [r for r in results if r.get("n_tags", 0) >= 1]
    solved_with_det = [r for r in with_det if r["ok"]]
    print(f"among frames with >=1 layout tag: {len(solved_with_det)}/{len(with_det)} solved")
    centers = np.array([[r["cx_mm"], r["cy_mm"], r["cz_mm"]]
                        for r in results if r["ok"]])
    if len(centers) > 1:
        step = np.linalg.norm(np.diff(centers, axis=0), axis=1)
        print(f"camera travel: {centers.min(axis=0).round(1)} .. {centers.max(axis=0).round(1)} mm")
        print(f"per-frame step: mean {step.mean():.2f} mm, max {step.max():.2f} mm")
    export_camera_csv(results, os.path.join(OUT_DIR, "sample_camera.csv"))
    export_report(results, summary, os.path.join(OUT_DIR, "sample_report.json"))
    vis_dir = os.path.join(OUT_DIR, "annotated")
    os.makedirs(vis_dir, exist_ok=True)
    detector = MarkerDetector("apriltag", refine=True)
    shown = 0
    for i, frame in enumerate(frames):
        if shown >= 6:
            break
        dets = detector.detect(frame)
        if len(dets) >= 2:
            vis = frame.copy()
            for d in dets:
                pts = d.corners.astype(np.int32)
                cv2.polylines(vis, [pts], True, (0, 0, 255), 2)
                cv2.putText(vis, str(d.tag_id), (int(pts[0, 0]), int(pts[0, 1]) - 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
            cv2.imwrite(os.path.join(vis_dir, f"sample_{FRAME_START + i:05d}.png"), vis)
            shown += 1
    print(f"wrote {OUT_DIR}\\sample_camera.csv and sample_report.json")


if __name__ == "__main__":
    main()