# Backlog

Repo hygiene plan (single-PC project; git is a backup, not a shared
repo, so no CI and no Git LFS). Execute top to bottom, one commit each.

1. Packaging and pinned dependencies: pyproject.toml for the
   greensolve package, requirements.txt with the exact versions in
   use (numpy 2.3.2, opencv-python 5.1.0.95), ruff config. Blender
   scripts keep their sys.path bootstrap because Blender runs its own
   Python; system-Python scripts get the package installed.
2. Real unit tests: fast pytest tests with assertions on the solver
   math (intrinsics, pose round-trip, detection, sequence chaining).
   The existing scenario scripts stay as slow demo runners, renamed
   out of the test_ namespace.
3. Delete scratch scripts: peek/probe/smoke-launch one-off inspection
   scripts for the CorridorKey addon and Blender launch probing.
   Git history keeps them if ever needed.
4. Stop tracking generated media: greensolve/data/demo is fully
   regenerable by demo_footage.py and demo_solve.py; untrack it and
   ignore it. Source clips (sample_footage, replica_apriltag) stay.
5. README at the repo root: what this is, layout, how to run each
   part. HANDOFF/PLAN/RESEARCH stay as they are (session state, not
   docs). No LICENSE: private repo, decided.

## Bar staff aisle (done 2026-07-25, kept as record)
Back bar stood ~2 cm behind the main counter, no room to work.
Counter and taps moved 0.9 m into the hall; aisle now ~0.8 m.

## Textures (done 2026-07-25, kept as record)
v1 procedural pass superseded by v2: 32x32 nearest-neighbour tiles per
family (wood planks, plaster speckle, roof shingles, stone cells,
brick courses, metal grain) packed into the blend, triplanar-mapped
from world position at 1 tile/m, multiplied into base colour + bump.
Verified on cottage/tavern renders and night cam.

## Interior light leaks (done 2026-07-25, kept as record)
Night render showed light from nowhere in the shed: the forge point
light sat in front of the forge and flooded the room. Moved into the
fire pit and dropped 120W -> 35W. Cottage/tavern hearth lights moved
into the fireboxes (60/150W -> 12/18W) so the breast no longer reads as
a glowing orb; fire glow restored to amber (was clipping to yellow).

## Lanterns glow like a sun (done 2026-07-25, kept as record)
Emission 2.0 -> 1.0, lantern colour deepened to amber (1.0, 0.60, 0.25);
point-light energies cut 30-80 -> 12-25. Night render: lanterns are small
warm dots, no star-blobs.

## Hand cart wheels (done 2026-07-25, kept as record)
Wheels floated off the bed and shafts dangled detached. Bed raised to
z 0.62 on four legs, axle through both wheels (r 0.35, bottoms on the
ground), shafts tied into the bed underside with grips resting on grass.

## Window glazing (done 2026-07-25, kept as record)
Windows were solid-wall cards: glass sat inside solid plaster, so rooms
showed blanks and light leaked in triangles. Tavern hall + ground floor
and cottage windows now have punched openings (boolean cutters) with
transparent glass panes on the wall centreline; daylight reads through.

## Coplanar wall joints (done 2026-07-25, kept as record)
Tavern chimney band and first-floor wood overlay sat exactly on wall
planes and flickered; chimney now protrudes, overlay is inset. Remaining
scan hits are internal box joints (wall-to-wall, plinth contacts).

## Cart rebuilt from reference (done 2026-07-25, kept as record)
Hand cart redone to the reference photo: spoked wheels on a stub axle,
railed plank bed with corner stakes, shafts sloping to a ground
crossbar rest. Checked in out/checks/chk_cart.png.

## Repo tidy (done 2026-07-25, kept as record)
Deleted old runs (flythroughtest/, markertest/, flat renders/, pycache,
asset archive). Diagnostics moved to tools/; generated scenes and
renders now land in out/ (village/ stays at the root while a Blender
session holds it). README updated.