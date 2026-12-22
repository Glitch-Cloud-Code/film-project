"""Per-frame camera pose solve.

solvePnP with known intrinsics gives a metric pose directly. The caller
supplies the marker layout: tag id to known 3D corner positions in
millimetres.
"""

import cv2
import numpy as np

from .intrinsics import Intrinsics

MIN_POINTS = 4


def solve_frame(detections, layout, intrinsics, guess=None):
    """Solve one frame from its detections.

    detections: list of Detection objects.
    layout: dict tag_id -> (4, 3) float64 world corner positions in mm.
    intrinsics: Intrinsics with the known focal length.
    guess: optional (rvec, tvec) starting estimate, usually the previous
        frame's solved pose. When given, the solver refines from this
        estimate instead of starting from scratch. This anchors frames
        with few tags, where an independent solve can drift or flip.

    Returns a dict with rvec, tvec, point count, and reprojection error,
    or None when the frame has too few usable points.
    """
    obj_parts = []
    img_parts = []
    for det in detections:
        corners = layout.get(det.tag_id)
        if corners is None:
            continue  # detected tag is not in the layout; skip it
        obj_parts.append(np.asarray(corners, dtype=np.float64))
        img_parts.append(det.corners.astype(np.float64))
    if not obj_parts:
        return None
    obj = np.concatenate(obj_parts, axis=0)
    img = np.concatenate(img_parts, axis=0)
    if len(obj) < MIN_POINTS:
        return None

    if guess is None:
        ok, rvec, tvec = cv2.solvePnP(
            obj, img, intrinsics.K, intrinsics.dist,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
    else:
        ok, rvec, tvec = cv2.solvePnP(
            obj, img, intrinsics.K, intrinsics.dist,
            rvec=np.asarray(guess[0], dtype=np.float64).reshape(3, 1),
            tvec=np.asarray(guess[1], dtype=np.float64).reshape(3, 1),
            useExtrinsicGuess=True,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
    if not ok:
        return None

    proj, _ = cv2.projectPoints(obj, rvec, tvec, intrinsics.K, intrinsics.dist)
    errors = np.linalg.norm(proj.reshape(-1, 2) - img, axis=1)
    return {
        "rvec": rvec,
        "tvec": tvec,
        "n_points": int(len(obj)),
        "reproj_mean_px": float(errors.mean()),
        "reproj_max_px": float(errors.max()),
    }


def camera_center(rvec, tvec):
    """Convert an OpenCV pose to the camera centre in world mm."""
    R = cv2.Rodrigues(rvec)[0]
    return -R.T @ np.asarray(tvec, dtype=np.float64).reshape(3)