# World

The 3D game world for the film project, built in Blender in the Old
School RuneScape manner: low-poly chunky geometry, flat shading, plain
saturated colours, warm daylight.

## Workflow

Scene work happens through the BlenderMCP bridge (addon, socket port
9876) against the live Blender session. The .blend files are the source
of truth; new objects go into named collections. The `build_*.py`
scene builders, render scripts and the asset generation pipeline were
removed 2026-12-27; git history keeps them. Scenes change only through
the bridge.

## Scenes

- `village/village_layout.blend` — the current village scene: the
  expanded layout from `VILLAGE_PLAN.md` (winding lane, house clusters,
  tavern, church and market green, fields, fences, woods).
- `village/village.blend` — the earlier combined scene (tavern, smithy,
  two cottages, shared ground and paths), kept for reference.
- `out/tavern/`, `out/smithy/`, `out/cottage/` — per-building preview
  scenes, renders and check images. `out/flythrough/` holds the tavern
  flythrough render. `out/qa/` holds QA output (gitignored).
- `*_backup.blend` files are manual snapshots; they are gitignored.

## Style kit and current tools

- `osrs_style.py` — palette, material cache, primitive helpers and
  reusable props; every helper forces flat shading. Still the reference
  for the world's look.
- The former scene builders (`build_*.py`), render scripts,
  `tools/` diagnostics and the generation pipeline scripts were
  removed 2026-12-27; git history keeps them.
- `ai_assets/` — the generated prop library: 52 `gen_*.glb` props and
  their reference images in `refs/`, used by the cottages. New meshes
  come from `ai_assets/tripio.py`; see `ai_assets/TRIPIO.md`.
  Intermediate texture output (`textured/`, `textures/`) is gitignored.
  `crease_tex.py` textures props through the live Blender session; see
  `ai_assets/CREASE_TEX.md`.
- `world_move.py` (with `world_move_bl.py` and the parts list
  `world_things.json`) moves whole buildings and props in the live
  session, seats them on the ground and can undo; see `WORLD_MOVE.md`.
- `build_kit.py` (with `kit_geo.py` geometry, `kit_tex.py` textures and
  `build_kit_bl.py` for the Blender side) models buildings and
  structures, with interiors, from the parts lists in `kits/`; see
  `BUILD_KIT.md`.
- `landscape.py` (with `land_geo.py` geometry and `landscape_bl.py` for
  the Blender side) makes creeks, rivers, roads and forests; see
  `LANDSCAPE.md`.
- `props.py` (with `props_bl.py`) places finished props on the ground,
  tables and stalls and writes safety copies; see `PROPS.md`.
- `character.py` (with `char_geo.py` bodies and gear, `char_anim.py`
  animation and `char_bl.py` for the Blender side) makes, places and
  animates people, goblins, boars, wolves and the boss, from the presets
  and actions in `kits/characters/` and `kits/actions/`; see
  `CHARACTERS.md`.
- `dungeon.py` (with `dungeon_geo.py` and `dungeon_bl.py`) makes
  dungeons as their own scenes from the plans in `kits/dungeons/`; see
  `DUNGEON.md`.
- `lighting.py` + `lighting_bl.py` — sun, moon, sky, window glow and street
  lamps, all driven by one hour. Guide: `LIGHTING.md`.
- `meadow.py` (with `ground_tex.py` and `meadow_bl.py`) — blended ground
  textures, grass, flowers, pebbles and mushrooms; see `LANDSCAPE.md`.
- `fields.py` + `fields_bl.py` — fields with crops, fence and gate; see
  `LANDSCAPE.md`.

## QA

`python world/qa/qa.py [--scene village] [--sheet]` is the geometry
and look check: it runs inside Blender, checks for missing meshes and
textures, degenerate and non-manifold geometry, floating and sunken
props, bounding-box clipping between families and coplanar z-fighting,
renders the QA cameras and writes `out/qa/report.json` / `report.md`.
`qa/qa_sheet.py` montages the renders with issue boxes into
`out/qa/sheet.png`. Exit code 1 when new issues are found. Known-good
exceptions live in `qa/ignore.json`, keyed by scene and rule. QA reads
the saved scene; it never edits scenes.

## The tavern (scene content record)

`out/tavern/tavern.blend` is the ground floor plus the first floor —
British usage, the level above ground.

- Ground floor: entrance with an open door, open hearth with a pot and
  firewood, storage shelves, bench, notice board.
- First floor: the tavern hall with an L-shaped bar, back bar with
  shelves and bottles, brass taps, tables with tankards, lanterns under
  ceiling beams, Tudor timber outside.
- Lighting uses the Standard view transform for flat saturated colours;
  window lights sit inside the windows so they light the room, not the
  facade.

## The cottages and smithy (scene content record)

- The cottages are OSRS-style houses built from the `ai_assets` prop
  library (gen house and prop pieces) with 32x32 nearest-neighbour
  textures, packed into the blend.
- The smithy is an open-front shed west of the tavern: forge with a
  recessed fire pit, anvil, quench barrel.

## Marker and flythrough tooling (retired)

The render scripts that produced the marker and flythrough frames were
removed 2026-12-27; git history keeps them. The solver scenarios that
consume those frames stay in `greensolve/tests/`
(`scenario_world_solve.py`, `scenario_flythrough_solve.py`; the world
is Z-up, camera_pose takes an up axis). They need frames re-rendered
from the historic scripts to run. The baked flythrough render
`out/flythrough/tavern_flythrough.mp4` is kept. The scene they test is
edited through MCP.

## Lighting notes

- Use the Standard view transform, not AgX, for flat saturated colour.
- Keep window lights inside the windows so they light the room, not the
  facade.
- Background EEVEE is about 15 s per frame at 720p on this machine;
  plan render times around it.