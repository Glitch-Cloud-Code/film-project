"""Sequence solve pipeline and export.

solve_sequence runs detection and the pose solve over a list of frames.
Export helpers write a camera CSV and a JSON QC report. The Blender
add-on consumes the same camera data later.
"""

import csv
import json

import cv2
import numpy as np

from .detection import MarkerDetector
from .solve import camera_center, solve_frame


def solve_sequence(frames, layout, intrinsics, family="apriltag"):
    """Solve every frame in the sequence.

    Returns a list of per-frame result dicts. Failed frames carry ok=False.
    """
    detector = MarkerDetector(family)
    results = []
    for i, frame in enumerate(frames):
        detections = detector.detect(frame)
        result = solve_frame(detections, layout, intrinsics)
        if result is None:
            results.append(
                {"frame": i, "ok": False, "n_tags": len(detections), "n_points": 0}
            )
            continue
        center = camera_center(result["rvec"], result["tvec"])
        results.append(
            {
                "frame": i,
                "ok": True,
                "n_tags": len(detections),
                "n_points": result["n_points"],
                "cx_mm": float(center[0]),
                "cy_mm": float(center[1]),
                "cz_mm": float(center[2]),
                "rvec": [float(v) for v in np.asarray(result["rvec"]).reshape(3)],
                "tvec": [float(v) for v in np.asarray(result["tvec"]).reshape(3)],
                "reproj_mean_px": result["reproj_mean_px"],
                "reproj_max_px": result["reproj_max_px"],
            }
        )
    return results


def summarize(results):
    """Aggregate QC numbers over the sequence."""
    ok = [r for r in results if r["ok"]]
    summary = {
        "frames": len(results),
        "solved_frames": len(ok),
        "solved_fraction": round(len(ok) / max(len(results), 1), 4),
        "mean_reproj_mean_px": round(float(np.mean([r["reproj_mean_px"] for r in ok])), 4) if ok else None,
        "max_reproj_px": round(float(np.max([r["reproj_max_px"] for r in ok])), 4) if ok else None,
    }
    return summary


def export_camera_csv(results, path):
    """Write one row per frame with the recovered camera pose."""
    fields = [
        "frame", "ok", "n_tags", "n_points",
        "cx_mm", "cy_mm", "cz_mm",
        "rvec_x", "rvec_y", "rvec_z",
        "tvec_x", "tvec_y", "tvec_z",
        "reproj_mean_px", "reproj_max_px",
    ]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for r in results:
            row = {
                "frame": r["frame"],
                "ok": r["ok"],
                "n_tags": r.get("n_tags", 0),
                "n_points": r.get("n_points", 0),
                "cx_mm": r.get("cx_mm", ""),
                "cy_mm": r.get("cy_mm", ""),
                "cz_mm": r.get("cz_mm", ""),
                "reproj_mean_px": r.get("reproj_mean_px", ""),
                "reproj_max_px": r.get("reproj_max_px", ""),
            }
            rvec = r.get("rvec")
            tvec = r.get("tvec")
            if rvec is not None:
                row["rvec_x"], row["rvec_y"], row["rvec_z"] = rvec
            if tvec is not None:
                row["tvec_x"], row["tvec_y"], row["tvec_z"] = tvec
            writer.writerow(row)


def export_report(results, summary, path):
    """Write the QC report as JSON."""
    report = {"summary": summary, "frames": results}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)