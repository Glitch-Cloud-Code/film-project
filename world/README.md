# World

The 3D game world for the film project, built in Blender in the Old
School RuneScape manner: low-poly chunky geometry, flat shading, plain
saturated colours, no textures.

## Files

Scene scripts live at the root; diagnostics and solver tests live in
`tools/`; generated scenes and renders live under `out/`.

- `osrs_style.py` — the style kit. One palette, one material cache, and
  the primitive helpers (`box`, `cylinder`, `sphere`, `tri_prism`,
  `cut`) plus
  reusable props (`barrel`, `stool`, `round_table`, `bottle`, `tankard`,
  `lantern`). Every helper forces flat shading, so scenes stay
  consistent. Call `reset_materials()` after a factory reset when
  building twice in one Blender session.
- `build_tavern.py` — builds the tavern, saves `out/tavern/tavern.blend`
  and renders preview stills into `out/tavern/renders/`.
- `build_smithy.py` — builds the smithy shed, saves
  `out/smithy/smithy.blend` and renders previews into
  `out/smithy/renders/`.
- `build_cottage.py` — builds two livable cottages north of the village,
  saves `out/cottage/cottage.blend` and renders previews into
  `out/cottage/renders/`.
- `build_world.py` — one scene with tavern, smithy, both cottages, the
  shared ground and the village paths; saves `village/village.blend`
  (the village stays at the root: an open Blender session holds it)
  and renders `village/renders/`.
- `tools/` — `marker_test_render.py`, `flythrough_solve_render.py`,
  `probe_waypoints.py` (solver tests, frames under
  `out/flythroughtest/` and `out/markertest/`), `audit_scene.py` and
  `coplanar_scan.py` (scene checks).
- `camera_animation.py`, `make_tag_textures.py` — the flythrough path
  and the tag art (see below).

## Run

Headless with Blender 5.2:

    D:\Blender\blender.exe --background --python build_tavern.py

The script rebuilds the scene from nothing every run, so edits to the
source are safe to re-run at any time.

## QA

Headless geometry and look check for any scene:

    python qa/qa.py [--scene village] [--rebuild]

`qa/qa_audit.py` runs inside Blender: it builds the scene, checks for
missing meshes and textures, degenerate and non-manifold geometry,
floating and sunken props, bounding-box clipping between families and
coplanar z-fighting, renders six EEVEE cameras, and writes
`out/qa/report.json` / `report.md`. `qa/qa_sheet.py` montages the
renders with issue boxes into `out/qa/sheet.png`. Exit code 1 when new
issues are found. Known-good exceptions live in `qa/ignore.json`,
keyed by scene and rule; a rule matches object names by prefix.
It supersedes `tools/audit_scene.py` and `tools/coplanar_scan.py`.

## The tavern

A two-floor building, 8 m by 6 m, in the British reading: the ground
floor holds the entrance, the open hearth and storage; a solid step
stair runs up to the first floor, which is the tavern hall with the bar.

First floor contents:

- An L-shaped bar counter: a main run along the front wall and a return
  along the left wall, with light wood tops.
- A back bar against the front wall: back panel, side panels, three
  shelves, bottles in four tints, and three brass taps on the counter.
- Wood wainscot on the lower wall, split clear of the back bar, the bar
  return and the top stair steps.
- Two round tables with stools, a barrel used as a side table, a red rug
  and one tankard on each table.
- A notice board with paper sheets on the back wall.
- Two hanging lanterns, ceiling beams, two windows with daylight fill,
  and flower boxes under the windows outside.

Ground floor contents:

- Double door with trim and a hanging sign outside. Shuttered windows
  with warm interior lights flank the door.
- An open hearth on the right wall with fire glow, logs resting on the
  floor, mantel, a pot hanging from the slab in front of the fire, a
  firewood stack against the wall and a rug in front of the hearth, and
  a chimney that runs through the roof.
- Two tables with stools, two barrels, a bench on the back wall, a
  notice board beside the door, a shelf with pots on the left wall, and
  a barrel and crate beside the stair foot.

The roof is a steep gable with plaster gable ends and a ridge beam. The
first floor carries dark timber boards on the outside, the Tudor look.
A stone plinth skirts the wall bases, split around the door gap. Ivy
patches climb the front corner and the west wall. A hand cart with a
barrel stands east of the door.

## Preview cameras

- `cam_exterior` — the whole building from the front right.
- `cam_ground` — the ground floor hearth.
- `cam_bar` — the bar and back bar from the hall. This is the hero shot.
- `cam_hall` — the first floor hall from above the stair.

## Marker test

`marker_test_render.py` rebuilds the tavern, places six AprilTag plates
on the first-floor walls (the back bar and the wainscot block the lower
front wall, so tags sit on the clear side walls and on the clear west
corner of the front wall above the wainscot), and renders twelve frames
from an orbit inside the hall while the look-at sweeps the left wall
tags and then the right wall tags.
`make_tag_textures.py` writes the tag plate PNGs first.

The frames carry emission materials, so the tags read clearly regardless
of room lighting. The script writes `markertest/gt.json` (camera centres
and targets, millimetres) and `markertest/layout.json` (tag corners in
millimetres, order TL TR BR BL as seen from the room).

`greensolve/tests/test_world_solve.py` solves those frames against the
ground truth and checks the pose chain end to end. Current result: 10 of
12 frames solved, 33.7 mm mean position error, 0.58 deg mean rotation
error. Note: the tavern world is Z-up, so the test passes
`up=(0, 0, 1)` to `camera_pose`.

## Flythrough

`camera_animation.py` walks a camera from the village path, through the
open door, past the ground-floor hearth, up the back-wall stair to the
bar on the first floor and closes with a look at the hall window.
Positions and look-at targets are waypoints sampled along a Catmull-Rom
spline, baked as keyframes, and the scene renders straight to MPEG-4 at
960x540, 24 fps, 14 seconds:
`world/flythrough/tavern_flythrough.mp4`. Set the FLY_SECONDS
environment variable to shorten a test render.

The right door leaf stands open (built by `build_tavern.build_door`) so
the walking camera passes through the gap without clipping a panel.

`probe_waypoints.py` renders one still per waypoint for composition
checks before a full render.

`flythrough_solve_render.py` renders twenty frames along that same walk
with tag plates on the ground and first-floor walls (ids 21 and 22 are
extra ground tags), and `greensolve/tests/test_flythrough_solve.py`
solves them: 70% of frames solved, 89.6 mm and 0.81 deg on the frames
whose nearest tag is within 5 m; farther tags are too small on screen
for a stable PnP and are reported but skipped.

## Smithy

`build_smithy.py` builds the second building, an OSRS-style smithy west
of the tavern (footprint x -10.8..-7.2, y 0.6..3.4, metres, Z up): an
open-front shed on a stone pad with a forge and bellows, an anvil on a
stump and a quench barrel. It renders as its own preview scene with two
cameras (`cam_smithy`, `cam_forge`) into `world/smithy/renders/`. The
ground plane is local to the preview; place both buildings together by
importing both builders in one scene. `build_world.py` does exactly that
and adds a dirt path from the tavern door to the smithy pad; its
`cam_village` wide shot shows both buildings.

## Cottages

`build_cottage.py` builds two livable single-floor cottages north of the
tavern, in the same idiom: plaster walls, dark Tudor posts and bands,
steep gable roofs, stone plinths, shuttered windows and an open hearth
with a chimney.

Cottage A (footprint x 6.5..11.5, y 3.5..7.5) is the larger one and
carries the five generated house props, each restyled by
`ai_props.import_prop` to the low-poly look: a bed at the back wall, a
bookcase on the east wall, a chair by the hearth, a pot beside the
hearth, a sack in the door corner, plus a side table with a generated
oil lantern. Cottage B (footprint x -11.0..-7.0, y 4.5..8.0) is smaller:
a plank bed frame with a pillow, a round table with two stools, a wall
shelf with one generated pot, and no window light so the hearth carries
it. Both have a firewood stack and a barrel outside.

`build_world.py` places both cottages in the village scene and adds a
dirt stub from the village to each door. `cam_cottages` renders a high
overview of the whole village; the cottage module also renders its own
previews (`cam_cottage_a`, `cam_cottage_a_in`, `cam_cottage_b`).

## Night render

`render_night.py` rebuilds the tavern with night lighting: a dim blue
sun, window fills off, stronger hearth and lantern glow, and a dark
world. It renders three stills with a `night_` prefix into
`world/tavern/renders/`. The two hall lanterns hang at y -1.5 and 1.5
under beams, off the hero-shot axis, so their glass stays small.
`render_night_village.py` applies the same night lighting to the
combined village scene and renders `night_cam_village.png`.

## Lighting notes

The view transform is Standard, not AgX: flat, saturated colours in the
OSRS manner. Interior warmth comes from the hearth, the lanterns and
the window fills. The window area lights sit just inside the windows so
they light the room, not the facade.