# greensolve

Marker-based camera solver for the film project.

Scope: solve camera motion in 3D from green-screen footage with printed
fiducials. The Blender add-on and world integration come later (see
../PLAN.md).

Status: Phase 0 — synthetic validation.

Layout:
- solver/intrinsics.py — pinhole model with a known focal length.
- solver/detection.py — AprilTag or ArUco detection with corner refinement.
- solver/solve.py — per-frame solvePnP pose solve with QC numbers.
- solver/pipeline.py — sequence solve, CSV and JSON export.
- solver/synthetic.py — synthetic green-screen scene renderer.
- tests/test_synthetic_solve.py — Phase 0 validation script.

Run the validation:

    python tests/test_synthetic_solve.py

Requirements: Python 3.10+, OpenCV with the aruco module, NumPy.
The solver core is pure Python. Blender is not needed for Phase 0.