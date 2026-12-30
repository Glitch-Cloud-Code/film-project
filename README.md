# film-project

Green-screen footage to game-world camera motion. Actors shoot in front of
a green screen. Printed AprilTag fiducials on set record the camera path.
The solver recovers camera poses in 3D. The Blender world reproduces the
scene, and the keyed footage composites into it.

Post-production (keying, compositing) is the user's job with CorridorKey
2.0, except the message bubbles for DaVinci Resolve (`post/`). This repo holds
the custom software only.

## Layout

- `greensolve/solver/` — camera solver: intrinsics, fiducial detection,
  per-frame pose solve, sequence pipeline, synthetic scene renderer.
- `greensolve/scripts/` — one task per script: encode, validate,
  import, solve, key, export, print, build layout, Blender import.
- `greensolve/blender_addon/filmkit/` — Blender panel for the whole way from
  footage to relit shot, with tracking of tag cubes in the hands and
  correction by hand. Guide: `greensolve/blender_addon/FILMKIT.md`.
  Plan for a virtual sword or staff: `greensolve/STAND_IN_STICK.md`.
- `greensolve/tag_block_test/` — test on our own footage: tag blocks in the
  hands replaced by gold and by ornate cubes. Result: its `README.md`.
- `greensolve/shot_batch/` — scripts that prepared the other clips of our own
  footage, one Blender file per shot. Steps and lessons: its `README.md`.
- `greensolve/data/` — numbered run folders. `greensolve/paths.py`
  resolves the current run: the highest-numbered folder wins.
- `world/` — Blender-built game world. Scene work happens through the
  BlenderMCP bridge against the live session; the old scene-build
  scripts were removed 2026-12-27 (git history keeps them).
- `post/` — link to DaVinci Resolve and floating chat text for it. Guide:
  `post/README.md`.
- `greensolve/plate_test/` — real green-screen clip into the village with
  tape crosses instead of AprilTags; see its README.md.
- `greensolve/tests/` — fast pytest unit tests plus slow scenario demos.
- `AGENTS.md`, `DOCS.md` — agent rules; documentation upkeep rules.
- `BACKLOG.md` — known gaps and next steps.
- `HANDOFF.md` — current state, kept current. `PLAN.md` and
  `RESEARCH.md` are historical notes, not maintained.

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

Blender world work happens through the BlenderMCP bridge (addon, socket
port 9876) against the live session — see AGENTS.md.

See `greensolve/README.md` for solver details.
See `world/ai_assets/ASSET_PLAN.md` for the prop production plan,
`world/ai_assets/PROP_KIT.md` for making small props from recipes (first choice),
`world/ai_assets/TRIPIO.md` for making new prop meshes,
`world/ai_assets/CREASE_TEX.md` for texturing props,
`world/WORLD_MOVE.md` for moving buildings and props,
`world/PROPS.md` for placing props, `world/REBUILD_PLAN.md` for the village
rebuild work list,
`world/CHARACTERS.md` for people, animals and monsters with animation,
`world/LIGHTING.md` for day, night and street lamps,
`world/DUNGEON.md` for dungeons (design notes in `world/TOOLKIT_PLAN.md`),
`world/BUILD_KIT.md` for modelling and furnishing buildings from a parts
list, and `world/LANDSCAPE.md` for water, roads and forests.