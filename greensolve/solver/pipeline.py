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

# Continuity budget in millimetres. A chained solve refines the previous
# accepted pose; if it lands further than this from the previous camera
# centre it flipped to the other branch of the pose ambiguity (coplanar
# tags admit two poses with equal reprojection), and the independent
# result is kept instead.
CHAIN_MAX_JUMP_MM = 4000.0


def solve_sequence(frames, layout, intrinsics, family="apriltag",
                   chain=True, max_center_step_mm=None):
    """Solve every frame in the sequence.

    Pass 1 solves each frame independently. Pass 2 re-solves each frame
    from the previous frame's accepted pose as an initial guess and keeps
    the chained result only when its reprojection error is not worse than
    the independent solve and its camera centre stays within
    CHAIN_MAX_JUMP_MM of the previous centre. Coplanar tags admit two
    poses with equal reprojection, so a chained solve that lands far from
    the previous centre may have flipped to the other branch; a genuine
    camera jump larger than the budget lands far too. The independent
    result is kept in both cases. The independent pass anchors the
    sequence so a stale guess cannot trap a frame with a large camera
    jump in a local minimum; the chained pass refines frames with few
    tags.

    max_center_step_mm: when set, a solved frame whose camera centre is
    further from the previous accepted centre than this budget gets
    large_step=True. The result is still reported; the flag is for QC.

    Returns a list of per-frame result dicts. Failed frames carry ok=False.
    """
    detector = MarkerDetector(family)
    all_detections = [detector.detect(frame) for frame in frames]

    # Pass 1: independent solves.
    pass1 = [solve_frame(dets, layout, intrinsics) for dets in all_detections]

    # Pass 2: chained refinement over the pass-1 results.
    prev_pose = None    # (rvec, tvec) of the last accepted pose
    prev_center = None  # camera centre of the last accepted pose, mm
    results = []
    for i, dets in enumerate(all_detections):
        base = pass1[i]
        use = base
        guessed = False
        if chain and prev_pose is not None:
            chained = solve_frame(dets, layout, intrinsics, guess=prev_pose)
            if chained is not None:
                # When there is no independent result, the chained solve
                # is the only candidate and is accepted without a jump
                # check. Otherwise a chained result must not be worse on
                # reprojection and must stay within CHAIN_MAX_JUMP_MM of
                # the previous centre: a far landing is a branch flip or
                # a genuine large jump, and the independent result is the
                # safer anchor in both cases.
                c_chain = camera_center(chained["rvec"], chained["tvec"])
                if base is None or (
                    chained["reproj_mean_px"] <= base["reproj_mean_px"]
                    and float(np.linalg.norm(c_chain - prev_center))
                    <= CHAIN_MAX_JUMP_MM
                ):
                    use = chained
                    guessed = True

        if use is None:
            results.append(
                {"frame": i, "ok": False, "n_tags": len(dets),
                 "n_points": 0, "guessed": False, "large_step": False}
            )
            continue

        center = camera_center(use["rvec"], use["tvec"])
        large_step = False
        if max_center_step_mm is not None and prev_center is not None:
            large_step = float(np.linalg.norm(center - prev_center)) > max_center_step_mm
        results.append(
            {
                "frame": i,
                "ok": True,
                "n_tags": len(dets),
                "n_points": use["n_points"],
                "cx_mm": float(center[0]),
                "cy_mm": float(center[1]),
                "cz_mm": float(center[2]),
                "rvec": [float(v) for v in np.asarray(use["rvec"]).reshape(3)],
                "tvec": [float(v) for v in np.asarray(use["tvec"]).reshape(3)],
                "reproj_mean_px": use["reproj_mean_px"],
                "reproj_max_px": use["reproj_max_px"],
                "guessed": guessed,
                "large_step": large_step,
            }
        )
        prev_pose = (np.asarray(use["rvec"], dtype=np.float64),
                     np.asarray(use["tvec"], dtype=np.float64))
        prev_center = center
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