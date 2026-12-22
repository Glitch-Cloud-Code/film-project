"""Camera intrinsics with a known focal length.

The solver fixes these values. A known focal length removes the scale
ambiguity of a monocular solve, so recovered positions come out in
real-world units (millimetres here).
"""

import numpy as np


class Intrinsics:
    """Pinhole intrinsics for one fixed lens.

    focal_mm: lens focal length in millimetres.
    sensor_width_mm: sensor width in millimetres.
    width, height: image size in pixels.
    principal: optional (cx, cy) pixel principal point. Defaults to centre.
    """

    def __init__(self, focal_mm, sensor_width_mm, width, height, principal=None):
        self.focal_mm = float(focal_mm)
        self.sensor_width_mm = float(sensor_width_mm)
        self.width = int(width)
        self.height = int(height)
        self.focal_px = self.focal_mm * self.width / self.sensor_width_mm
        if principal is None:
            principal = (self.width / 2.0, self.height / 2.0)
        self.cx, self.cy = float(principal[0]), float(principal[1])

    @property
    def K(self):
        """3x3 camera matrix."""
        return np.array(
            [
                [self.focal_px, 0.0, self.cx],
                [0.0, self.focal_px, self.cy],
                [0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )

    @property
    def dist(self):
        """Zero distortion by default. The fixed prime lens keeps it small.

        Replace with measured coefficients if the solve shows residual
        distortion.
        """
        return np.zeros(4, dtype=np.float64)

    def __repr__(self):
        return (
            f"Intrinsics(focal_px={self.focal_px:.2f}, "
            f"principal=({self.cx:.1f}, {self.cy:.1f}), "
            f"size=({self.width}x{self.height}))"
        )


# DJI Osmo Pocket 3 lens: 20 mm full-frame equivalent, f/2.0, on a
# 1-inch CMOS sensor (13.2 mm wide). Actual focal length is about
# 7.33 mm. This assumes no digital zoom and no electronic
# stabilization crop. Calibration on set replaces these values.
POCKET3_FOCAL_MM = 7.333
POCKET3_SENSOR_WIDTH_MM = 13.2


def pocket3_intrinsics(width, height):
    """Intrinsics for the DJI Osmo Pocket 3 at the given image size.

    Solve on the 4K master (3840x2160), then scale intrinsics by 0.5
    for a 1080p deliverable.
    """
    return Intrinsics(focal_mm=POCKET3_FOCAL_MM,
                      sensor_width_mm=POCKET3_SENSOR_WIDTH_MM,
                      width=width, height=height)