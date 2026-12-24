# film-project

Green-screen footage to game-world camera motion. Actors shoot in front of
a green screen. Printed AprilTag fiducials on set record the camera path.
The solver recovers camera poses in 3D. The Blender world reproduces the
scene, and the keyed footage composites into it.

Post-production (keying, compositing) is the user's job with CorridorKey
2.0. This repo holds the custom software only.

## Layout

- `greensolve/solver/` — camera solver: intrinsics, fiducial detection,
  per-frame pose solve, sequence pipeline, synthetic scene renderer.
- `greensolve/scripts/` — one task per script: encode, validate,
  import, solve, key, export, print, build layout, Blender import.
- `greensolve/blender_addon/filmkit/` — Blender panel for the keying step.
- `greensolve/data/` — numbered run folders. `runs.json` records which
  run is current; scripts read it instead of guessing folder names.
- `world/` — Blender-built game world (scene scripts, style kit, tools).
- `greensolve/tests/` — fast pytest unit tests plus slow scenario demos.
- `BACKLOG.md` — known gaps and next steps.
- `HANDOFF.md`, `PLAN.md`, `RESEARCH.md` — session state and planning
  notes, not user documentation.

## Setup

Python 3.11 with numpy and OpenCV (with the aruco module). Install the
package in editable mode:

    pip install -e .

Blender scripts run under Blender's own Python and keep a sys.path
bootstrap, so they do not need the package installed.

## Run

Unit tests (no Blender, no footage):

    python -m pytest greensolve/tests/test_solver_math.py

Scene scenarios (render, solve, write reports):

    python greensolve/tests/scenario_synthetic_solve.py

Blender world build:

    D:\Blender\blender.exe --background --python world/build_world.py

See `greensolve/README.md` for solver details.