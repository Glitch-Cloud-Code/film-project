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