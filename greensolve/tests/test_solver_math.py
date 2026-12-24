"""Fast unit tests for the solver math: no rendering, no footage.

Run with:  python -m pytest greensolve/tests/test_solver_math.py
The other scripts in this directory are slow scenario demo runners.
"""

import cv2
import numpy as np

from solver.detection import Detection
from solver.intrinsics import Intrinsics
from solver.pipeline import solve_sequence
from solver.solve import camera_center, solve_frame
from solver.synthetic import (
    camera_pose,
    make_layout,
    make_tag_images,
    render_frame,
)

GREEN_BGR = (34, 165, 64)


def _detections_for(intrinsics, layout, center, target):
    """Project the layout into image space and wrap as detections."""
    R, tvec = camera_pose(center, target)
    dets = []
    for tag_id, corners in layout.items():
        img, _ = cv2.projectPoints(
            np.asarray(corners, dtype=np.float64), R, tvec,
            intrinsics.K, intrinsics.dist)
        dets.append(Detection(tag_id=tag_id,
                              corners=img.astype(np.float32).reshape(4, 2)))
    return R, tvec, dets


def test_intrinsics_focal_and_principal():
    intrinsics = Intrinsics(focal_mm=7.333, sensor_width_mm=13.2,
                            width=3840, height=2160)
    assert abs(intrinsics.focal_px - 7.333 * 3840 / 13.2) < 1e-9
    assert intrinsics.cx == 1920.0
    assert intrinsics.cy == 1080.0
    assert intrinsics.K.shape == (3, 3)
    assert intrinsics.dist.size == 4


def test_camera_center_roundtrip():
    rvec = np.array([0.1, -0.2, 0.3])
    R = cv2.Rodrigues(rvec)[0]
    tvec = np.array([100.0, -200.0, 3000.0])
    center = camera_center(rvec, tvec)
    # the centre must map back to the origin through the pose equations
    assert np.allclose(R @ center + tvec, 0.0, atol=1e-9)


def test_solve_frame_roundtrip():
    layout = make_layout()
    intrinsics = Intrinsics(focal_mm=28.0, sensor_width_mm=13.2,
                            width=1920, height=1080)
    center = np.array([300.0, 1400.0, 2600.0])
    target = np.array([0.0, 900.0, 0.0])
    R_true, tvec_true, dets = _detections_for(intrinsics, layout,
                                              center, target)
    result = solve_frame(dets, layout, intrinsics)
    assert result is not None
    R_rec = cv2.Rodrigues(result["rvec"])[0]
    assert np.allclose(R_rec, R_true, atol=1e-4)
    assert np.allclose(result["tvec"].reshape(3), tvec_true.reshape(3),
                       atol=1e-3)
    assert result["n_points"] == 4 * len(layout)
    assert result["reproj_mean_px"] < 1e-3


def test_solve_frame_rejects_no_detections():
    layout = make_layout()
    intrinsics = Intrinsics(focal_mm=28.0, sensor_width_mm=13.2,
                            width=1920, height=1080)
    assert solve_frame([], layout, intrinsics) is None


def test_sequence_solves_rendered_frames():
    # Larger tags and a closer arc keep all four wall tags well detected.
    layout = {k: v for k, v in make_layout(tag_side_mm=240.0).items()
              if k in (10, 11, 12, 13)}
    intrinsics = Intrinsics(focal_mm=8.0, sensor_width_mm=13.2,
                            width=960, height=540)
    dictionary = cv2.aruco.getPredefinedDictionary(
        cv2.aruco.DICT_APRILTAG_36H11)
    tag_images = make_tag_images(dictionary, list(layout.keys()), side_px=160)
    centers, rotations, _ = camera_path(6)
    frames = [render_frame(R, C, intrinsics, layout, tag_images,
                           size=(960, 540), background=GREEN_BGR)
              for R, C in zip(rotations, centers)]
    results = solve_sequence(frames, layout, intrinsics)
    assert len(results) == 6
    assert all(r["ok"] for r in results)
    for r, C_true in zip(results, centers):
        center = np.array([r["cx_mm"], r["cy_mm"], r["cz_mm"]])
        assert np.linalg.norm(center - C_true) < 6.0  # mm


def camera_path(n):
    """Close arc in front of the wall; all four wall tags stay in frame."""
    centers, rotations, translations = [], [], []
    for i in range(n):
        theta = -0.25 + 0.5 * i / max(n - 1, 1)
        C = np.array([600.0 * np.sin(theta), 1200.0, 1800.0 * np.cos(theta)])
        R, t = camera_pose(C, np.array([0.0, 900.0, 0.0]))
        centers.append(C)
        rotations.append(R)
        translations.append(t)
    return centers, rotations, translations