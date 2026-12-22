"""Fiducial detection for the camera solver.

AprilTag is the primary family. OpenCV 4.7+ ships it inside the aruco
module. The detector refines corners with the AprilTag-specific
sub-pixel refinement, which keeps pose error low.
"""

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class Detection:
    """One detected fiducial.

    tag_id: decoded tag id.
    corners: (4, 2) float32 corner points in image pixel coordinates.
        Order matches the tag's own orientation: TL, TR, BR, BL.
    """

    tag_id: int
    corners: np.ndarray


class MarkerDetector:
    """Detect AprilTag or ArUco fiducials in one frame."""

    def __init__(self, family="apriltag", refine=True):
        self.family = family
        self.refine = refine
        if family == "apriltag":
            self.dictionary = cv2.aruco.getPredefinedDictionary(
                cv2.aruco.DICT_APRILTAG_36H11
            )
            self.refine_method = cv2.aruco.CORNER_REFINE_APRILTAG
        elif family == "aruco":
            self.dictionary = cv2.aruco.getPredefinedDictionary(
                cv2.aruco.DICT_4X4_50
            )
            self.refine_method = cv2.aruco.CORNER_REFINE_SUBPIX
        else:
            raise ValueError(f"unknown marker family: {family!r}")

        params = cv2.aruco.DetectorParameters()
        if refine:
            params.cornerRefinementMethod = self.refine_method
            params.cornerRefinementWinSize = 5
            params.cornerRefinementMaxIterations = 30
            params.cornerRefinementMinAccuracy = 0.01
        self.params = params
        self.detector = cv2.aruco.ArucoDetector(self.dictionary, self.params)

    def detect(self, frame_bgr):
        """Return a list of Detection objects for one frame.

        Empty list means no fiducial was found. The caller must handle
        that case (interpolate or drop the frame).
        """
        if frame_bgr.ndim == 3:
            gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        else:
            gray = frame_bgr
        corners, ids, _rejected = self.detector.detectMarkers(gray)
        detections = []
        if ids is None:
            return detections
        for i in range(len(ids)):
            # ids may be (N, 1) or (N,) depending on the OpenCV version.
            tag_id = int(np.asarray(ids[i]).reshape(-1)[0])
            detections.append(
                Detection(
                    tag_id=tag_id,
                    corners=np.asarray(corners[i], dtype=np.float32).reshape(4, 2),
                )
            )
        return detections


def detect_crosses(frame_bgr, dark_threshold=80, min_area=30):
    """Detect dark cross registration marks in one frame.

    Returns a list of (cx, cy) float centres in pixel coordinates.
    Crosses are dark plus shapes on the green background. Solid blobs
    (AprilTag squares) and noise are filtered out by shape. Centroids of
    the plus shapes coincide with the cross centres.
    """
    if frame_bgr.ndim == 3:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    else:
        gray = frame_bgr
    dark = (gray < dark_threshold).astype(np.uint8) * 255
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE,
                            np.ones((3, 3), dtype=np.uint8))
    contours, _ = cv2.findContours(dark, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    centres = []
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < min_area:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        aspect = w / max(h, 1)
        if not (0.6 <= aspect <= 1.6):
            continue
        fill = area / max(w * h, 1)
        if fill > 0.35:
            continue  # dense blob (AprilTag outer contour), not a cross
        m = cv2.moments(contour)
        if m["m00"] == 0:
            continue
        centres.append((float(m["m10"] / m["m00"]), float(m["m01"] / m["m00"])))
    return centres