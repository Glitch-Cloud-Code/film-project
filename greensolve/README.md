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
- tests/test_solver_math.py — fast pytest unit tests for the solver math.
- tests/scenario_*.py — slow end-to-end demo runners (render, solve,
  write reports); not pytest tests.

Run the unit tests:

    python -m pytest tests/test_solver_math.py

Run a scenario demo, e.g.:

    python tests/scenario_synthetic_solve.py

Requirements: Python 3.10+, OpenCV with the aruco module, NumPy.
The solver core is pure Python. Blender is not needed for Phase 0.