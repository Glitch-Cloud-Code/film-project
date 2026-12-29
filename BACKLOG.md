# Backlog

Repo hygiene plan (done 2026-12-24, kept as record). Single-PC project;
git is a backup, not a shared repo, so no CI and no Git LFS.

1. Packaging and pinned dependencies (done): pyproject.toml for the
   greensolve package, requirements.txt with the exact versions in
   use (numpy 2.3.2, opencv-python 5.1.0.95), ruff config. Blender
   scripts keep their sys.path bootstrap because Blender runs its own
   Python; system-Python scripts get the package installed.
2. Real unit tests (done): fast pytest tests with assertions on the
   solver math (intrinsics, pose round-trip, detection, sequence
   chaining). The scenario scripts moved out of the test_ namespace.
3. Scratch scripts (done): peek/probe/smoke-launch one-off inspection
   scripts deleted. Git history keeps them if ever needed.
4. Generated media (done): greensolve/data/demo untracked and ignored;
   regenerable with demo_footage.py + demo_solve.py. Source clips stay.
5. README (done): root README covers layout and how to run each part.
   HANDOFF/PLAN/RESEARCH stay as session state. No LICENSE: private
   repo, decided.

## Bar staff aisle (done 2026-12-25, kept as record)
Back bar stood ~2 cm behind the main counter, no room to work.
Counter and taps moved 0.9 m into the hall; aisle now ~0.8 m.

## Textures (done 2026-12-25, kept as record)
v1 procedural pass superseded by v2: 32x32 nearest-neighbour tiles per
family (wood planks, plaster speckle, roof shingles, stone cells,
brick courses, metal grain) packed into the blend, triplanar-mapped
from world position at 1 tile/m, multiplied into base colour + bump.
Verified on cottage/tavern renders and night cam.

## Interior light leaks (done 2026-12-25, kept as record)
Night render showed light from nowhere in the shed: the forge point
light sat in front of the forge and flooded the room. Moved into the
fire pit and dropped 120W -> 35W. Cottage/tavern hearth lights moved
into the fireboxes (60/150W -> 12/18W) so the breast no longer reads as
a glowing orb; fire glow restored to amber (was clipping to yellow).

## Lanterns glow like a sun (done 2026-12-25, kept as record)
Emission 2.0 -> 1.0, lantern colour deepened to amber (1.0, 0.60, 0.25);
point-light energies cut 30-80 -> 12-25. Night render: lanterns are small
warm dots, no star-blobs.

## Hand cart wheels (done 2026-12-25, kept as record)
Wheels floated off the bed and shafts dangled detached. Bed raised to
z 0.62 on four legs, axle through both wheels (r 0.35, bottoms on the
ground), shafts tied into the bed underside with grips resting on grass.

## Window glazing (done 2026-12-25, kept as record)
Windows were solid-wall cards: glass sat inside solid plaster, so rooms
showed blanks and light leaked in triangles. Tavern hall + ground floor
and cottage windows now have punched openings (boolean cutters) with
transparent glass panes on the wall centreline; daylight reads through.

## Coplanar wall joints (done 2026-12-25, kept as record)
Tavern chimney band and first-floor wood overlay sat exactly on wall
planes and flickered; chimney now protrudes, overlay is inset. Remaining
scan hits are internal box joints (wall-to-wall, plinth contacts).

## Cart rebuilt from reference (done 2026-12-25, kept as record)
Hand cart redone to the reference photo: spoked wheels on a stub axle,
railed plank bed with corner stakes, shafts sloping to a ground
crossbar rest. Checked in out/checks/chk_cart.png.

## Repo tidy (done 2026-12-25, kept as record)
Deleted old runs (flythroughtest/, markertest/, flat renders/, pycache,
asset archive). Diagnostics moved to tools/; generated scenes and
renders now land in out/ (village/ stays at the root while a Blender
session holds it). README updated.

## Legacy cleanup (done 2026-12-27, kept as record)
Deleted the legacy scene builders (build_*.py), render scripts,
tools/ diagnostics, scratch probes and the asset generation pipeline
(pipeline.py, texwork.py, bed_*.py, make_sketches.py, fetch_refs.py,
the PolyStrata cycle scripts and the old tripio.ps1 batch); git history
keeps them. Removed 8 duplicate prop glbs — 5 *_detail copies
byte-identical to their base prop, 2 chair copies, 1 sample — and run
logs/debug artifacts; the prop library is now 52 gen_*.glb. qa.py lost
its --rebuild headless path: scenes change only through the MCP bridge.
osrs_style.py stays as the look reference; tripio.py is the current
mesh tool (TRIPIO.md). The inventory.json item is closed: the builders
that could regenerate it are gone, git history holds both.

## Open items

- Real footage: next is a short Pocket 3 clip with tape crosses and a
  measured floor square, run through Film Kit (greensolve/blender_addon/FILMKIT.md). The
  AprilTag route is the backup and still needs tag size and set layout.
- Prop assets: world/ai_assets/ASSET_PLAN.md — paint the 40 started
  props (fruit, veg, cloth, tool, bullseye_lantern), then make and
  paint 34 new OSRS-style items (furnishings, crops and foliage,
  weapons and armor, gold), one item at a time.

## Tracked stand-ins for virtual objects
The actor holds a real stand-in with marks; Blender puts a virtual object in
its place. The user chose sword or staff first (2026-12-28), cup later. Plan:
greensolve/STAND_IN_STICK.md. Next: the user builds the stick and films the
five test takes. No Film Kit code before that footage has been checked.
The tag block works on real footage (greensolve/tag_block_test/README.md).

### Correct the tracking by hand (done 2026-12-29)
Film Kit, part "Cubes in the hands" (greensolve/blender_addon/FILMKIT.md):
outline over the footage, list of doubtful frames, drag the corners, choose the
tilt, redo around a correction, bridge, not visible, undo, one empty per cube.
Open for virtual objects in the hands:
- take the paper cube out of the picture and put the fingers in front of the
  object; so far only as test scripts (greensolve/tag_block_test, 06 to 10)
- use the outline of the cubes in the rough masks of step 1
- two cubes with the same paper are told apart only by hand

Film Kit also needs: a camera solve from any mark on the cloth when crosses
are few, an actor cut off by the picture edge, and scale without feet.
