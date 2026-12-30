# Film Project Handoff

Read this file first. It carries the current state forward. Keep it
current-state only: update it in the same commit as any state change and
compress rather than append (rules in DOCS.md). Updated 2026-12-30.

## Project goal

Actors are filmed in front of a green screen, holding props. Camera
movement is captured with printed AprilTag markers, solved into
game-world camera motion, and the world is built in Blender. Keying and
post-production are the user's job with CorridorKey 2.0 inside Blender.
The assistant writes all custom software. Scope: world plus camera
solver, and since 2026-12-30 help with message bubbles in DaVinci Resolve.
The rest of post is the user's job.

## Workflow rules (mandatory)

- Blender scene work happens ONLY through the BlenderMCP bridge (addon,
  socket port 9876) against the live Blender session. The .blend files
  are the source of truth. Never modify a .blend with a headless
  `blender --python` script or a generated fix script.
- The world `build_*.py` scene builders, render scripts and the asset
  generation pipeline were removed 2026-12-27; git history keeps them.
  Scenes change only through the bridge.
- greensolve solver code is pure Python and runs headless as usual
  (solve, validate, encode, report). The Blender-facing test scripts
  (make_test_footage, import_test_footage, key_test_footage) are the
  exception: they build throwaway test scenes, never world scenes.
- New scene objects go into named collections; never loose in root.
- Renders by the assistant: ask the user before a final render, and use
  greensolve/blender_addon/render_shot.py (background) or INVOKE_DEFAULT (live
  session), so that the user sees the Film Kit progress bar.
- Commit often; the repo is the rollback safety net.

## Locked decisions

- Blender-native world; keying via the CorridorKey 2.0 Blender
  extension.
- Camera: DJI Osmo Pocket 3. Fixed lens about 7.33 mm, 13.2 mm sensor.
  Film 4K, deliver 1080p, solve on 4K. Frame rate 60 fps.
- Markers (changed 2026-12-28): tape crosses on the green walls and floor,
  tracked with Blender's tracker; one measured 2 x 2 m floor square gives
  scale and floor. Tested in greensolve/plate_test/README.md. The AprilTag
  solver stays as a backup.
- Set: two floors, green-screen floor, markers on walls and floor,
  props marked and possibly occluding markers.
- Software budget zero: OpenCV (Apache), Blender (GPL), AprilTag (BSD).
- Work and downloads live on X:, never C:.

## Environment facts

- Windows. Workspace X:\film-project. Git repo, branch main, remote
  https://github.com/Glitch-Cloud-Code/film-project.git (auth via
  Windows Credential Manager; no gh CLI installed).
- User Blender: C:\Program Files\Blender Foundation\Blender 5.3\blender.exe,
  5.3.1. The 5.2 program is gone (D:\Blender has no blender.exe). Portable Blender
  4.5.18: X:\tools\blender-4.5.18-windows-x64\blender.exe (lacks
  image_settings.media_type; use 5.2 for MPEG-4 output).
- System Python 3.11, OpenCV 5.1, numpy 2.3. No ffmpeg on PATH; encode
  with mp4v, not HEVC.
- CorridorKey 2.0: OFX bundle plus Blender extension (id corridorkey)
  under Blender 5.2 user extensions. It is not installed in 5.3 and declares
  support below 5.3.0 only; plate_test/07_key_plate.py loads it for one
  background run, which worked; Film Kit does the same. Film Kit 2 is copied to
  %APPDATA%\Blender Foundation\Blender\5.3\scripts\addons\filmkit (source:
  greensolve/blender_addon/filmkit); the user still has to tick it. The 5.2
  folder holds the old version.
- Hardware: Ryzen 5 3600X, 64 GB RAM, RTX 3070. Background EEVEE is
  about 15 s per frame at 720p; plan render times around it. Blender 5.2
  needs the EEVEE engine names tried in order; the old
  BLENDER_EEVEE_NEXT name silently falls back to Cycles CPU.

## Current state

### Solver (greensolve) — done and verified

- solver/: intrinsics, detection, solve, pipeline, synthetic. The solve
  is two-pass chained (pass 2 re-solves each frame from the previous
  accepted pose) with a 4000 mm continuity guard that rejects branch
  flips.
- tests/test_solver_math.py passes. Scenario scripts live in
  greensolve/tests/scenario_*.py (synthetic, chained, occlusion, moving
  occluder, fast pan, two floor, world solve, flythrough solve); run
  them with plain python, not pytest.
- data/ resolves through greensolve/paths.py: the highest-numbered run
  folder is current; --run=NAME picks a named run. There is no
  runs.json anywhere.
- Test footage: data/test_footage/run_002_13tag is the verified
  generation — 90 of 90 frames solved, 9.48 mm mean position error,
  0.094 deg rotation, 11 mm jitter. import_test_footage.py builds the
  inspectable scene (footage plate, 3D markers, room, person, footage
  card); the scene camera is verified at 0.0 mm against ground truth.
  key_test_footage.py keys the clip headless through CorridorKey.

### Real plate test — done 2026-12-28

- A real green-screen clip went through tracking, CorridorKey and placement on
  the village road: 215 of 215 frames, 0.17 px, foot steady within about 1 cm.
  Steps, results and traps: greensolve/plate_test/README.md.
- Film Kit 2 does the whole way in one Blender panel: prepare, track, floor,
  key, actor, build, relight, render. Guide: greensolve/blender_addon/FILMKIT.md.
  The village sun, sky and lamps light the actor through a surface pass made
  from the matte. Tested headless and in a real window on the same clip, also
  scaled up to 4K; the user ran it on the practice clip and is happy with it.
- Several people and props (2026-12-28): step 1 numbers everyone (class
  Follower in filmkit/imaging.py), each gets a card, light and shadow. Checked
  on a composited clip with known positions: second person within 7 cm, also
  while hidden. Not tested: real footage of several people.
- Next for virtual objects: the user builds and films a marked stick, plan in
  greensolve/STAND_IN_STICK.md. A printable tag block for cups is in
  greensolve/data/print/tag_block_a4.pdf.
- Own Pocket 3 footage (2026-12-29): 27 clips, 1.mov to 27.mov, in
  greensolve/data/real_test_footage/ (gitignored). Clips 9 and 10 went through
  key, cube tracking and gold heaps in the village: works, clip 9 with marks
  by hand. Clip 3: a plain and a glowing ornate cube, one thrown, one put under
  the shirt; final video shot_3/horadric_3.mp4. Those are test
  scripts: greensolve/tag_block_test/README.md.
- Shot batch (greensolve/shot_batch/README.md): every other clip becomes
  shot_N/shot_N.blend, the user places it (FK_Spot) and says so, then it is
  rendered to shot_N/shot_N.mp4. State 2026-12-30:
  - done: 1, 5, 6, 7, 8 (runs forward), 13, 14, 18, 20, 22, 23, 24, 25, 26
    (swims up the creek), and two shots without an actor, shot_boar and
    shot_wolves
  - the user still has to place: 11, 12, 15, 16
  - the user corrects the cube in the panel first, then places: 27
  - dropped by the user: 2, 4, 17, 19, 21
  - people or things in front of the actors are intended; raw clips are not
    cut before they went through the pipeline
- No push to GitHub before the user has tested the cube panel.
- Film Kit 2.2 follows tag cubes and lets the user correct them ("Cubes in the
  hands", guide in FILMKIT.md). cubes.py is the panel, cube_math.py the geometry
  (numpy, used on both sides), cube_follow.py the tracker: Film Kit starts it in
  the system Python, because Blender has no OpenCV. Corrections: cubes.json in
  the shot folder. Clip 10 needs no hand work, clip 9 needed 8 corrected frames
  and one bridge. Not yet used by the user. Removing the cube and fingers in
  front are not in Film Kit (BACKLOG.md).
- progress.py draws a bar for every running render, also of another Blender
  (files in ~/.filmkit/renders). Checks, about 50 s: python -m pytest
  greensolve/tests/test_filmkit_cubes.py greensolve/tests/test_filmkit_progress.py
- Film Kit 2.2 is installed in %APPDATA% (Blender 5.3).
- Trap: one visible side fits two tilts almost equally well. The mean score
  prefers the wrong one; cube_follow.py compares how much print is explained in
  total, and only the user can decide the rest.
- Trap: two cards in the same plane render black in EEVEE; card_depths() in
  filmkit/shot.py keeps them 1 cm apart.
- Night flicker solved: EEVEE's shadow memory ran full (about 2470 of 2048
  tiles, 165 lamps). Film Kit sets shadow_pool_size 1024 on build, on file
  load and on render.
- plates come down to 1920 wide in step 1 (delivery size), so the 4K solve
  decision above holds for the AprilTag backup only.

### Post (post/) — started 2026-12-30

- The user cuts in DaVinci Resolve Studio 18.6.5 and wants a quick way to put
  message bubbles above actors and NPCs. Guide: post/README.md.
- post/resolve_link.py reads the open project (Python 3.10 only). Not tested
  against a project yet: external scripting was off in Resolve's preferences,
  the user has to set it to Local.
- The user chose look D, floating chat text with the old-school colours and
  motions. post/chat/ draws the lines and adds a panel to Resolve
  (Workspace > Scripts > Chat Text, installed). Lines have 20 spare seconds to drag
  out. Fusion's tracker was too unreliable for the user, so the panel has a Follow
  choice: text goes over a head by itself, from paths in post/chat/heads/
  (17 shots, actors and villagers).
- Open: the user has added a followed line in the real Resolve; whether it sits
  right is not confirmed, nor the look of the new window layout. A shot that is rendered
  again with another camera or move needs its paths worked out again.

### World (world/) — MCP-built, village layout is current

- Move buildings and props only with world/world_move.py
  (world/WORLD_MOVE.md). It moves all parts listed in
  world/world_things.json, seats them, fits the foundation and can
  undo. The parts list still needs the user's check. All houses except
  house5 still has a gap below its
  lowest side.
- Model and furnish buildings and structures with world/build_kit.py
  (world/BUILD_KIT.md) from parts lists in world/kits/. house5 is the
  first kit building, furnished on both floors. It stands by the lane west
  of the tavern and is saved into village_layout.blend (2026-12-27 save).
  house0, house1, house2, house3, house4, house6, house8, house9, house10, house11, house12, house13,
  house14 and house15 are kit buildings too: house8
  (2026-12-27) is a small thatch-roof cottage with a brick chimney
  (`kits/house8.json`), house9 (2026-12-27) a stone cottage with shingle
  roof, porch and light-stone chimney (`kits/house9.json`), house10
  (2026-12-27) a plank-walled thatch cottage with a brick chimney and a
  stained-glass front window (`kits/house10.json`), house11 (2026-12-27) a
  whitewashed plaster cottage with a slate roof and a bed alcove
  (`kits/house11.json`), house12 (2026-12-27) a grey stone cottage with a
  thatch roof and a storage corner (`kits/house12.json`), house13
  (2026-12-27) a half-timbered plaster cottage with a shingle roof
  (`kits/house13.json`), house14 (2026-12-27) a plank-walled cottage with
  a slate roof (`kits/house14.json`) moved 4.5 m north-west off its
  placeholder plot because that plot touched the field fence, and
  house15 (2026-12-27) a birch-log cottage with a thatch roof
  (`kits/house15.json`) and house0 (2026-12-27) a stone cottage with a
  slate roof (`kits/house0.json`) and house1 (2026-12-27) a plank
  cottage with a shingle roof (`kits/house1.json`) and house2
  (2026-12-27) a plaster cottage with a thatch roof
  (`kits/house2.json`), house3 (2026-12-27) a birch-log cottage with a
  shingle roof (`kits/house3.json`) and house4 (2026-12-27) a plank
  cottage with a slate roof (`kits/house4.json`); all replaced their
  placeholders
  in place. The main road (`road_main`, a
  landscape.py feature since 2026-12-28) ends at house9's front steps;
  the old `road_ribbon` slabs are gone. The old strips (spur5-spur9) were removed
  2026-12-27. On 2026-12-27 `landscape.py path` added 18 paths to the doors
  that had none (five doors already sat at the lane edge) and eight `forest`
  features (`south_wood`, `farm_wood`, `grove0`-`grove5`) replaced the 66
  ball trees, which were removed after the new trees stood. REBUILD_PLAN
  section 6 (life) is done 2026-12-27: market_path, stall goods, door-yard
  props at all 15 houses and 13 characters; all in
  village_layout.blend. All REBUILD_PLAN sections (1-9) are done and checked.
  Extra copy, made just before that save:
  world/village/village_rebuild_backup.blend (`props.py snapshot`).
- Make, place and animate characters with world/character.py
  (world/CHARACTERS.md) and dungeons with world/dungeon.py
  (world/DUNGEON.md). The village has 13 people and 6 animals (3 boars, 3
  wolves), all with loop scripts. The dungeon gate (kits/dungeon_gate.json)
  stands in the west_wood clearing. The crypt under_wood
  (kits/dungeons/under_wood.json, 12 rooms, 1 boss, 13 goblins) is its own
  scene dungeon_under_wood in the same file. Each scene has its own
  characters collection; never link one into two scenes.
- The user saved the village with all of this on 2026-12-27, 22:23
  (village_layout.blend). Last save 23:53, with the new faces.
- Faces: char_geo.py now makes the face the user chose (concept E2: flat
  front, square dot eyes, quiet mouth; goblins and the boss in the same
  style). All 27 people, goblins and the boss were made again with it
  (2026-12-27), checked and saved. Copy of the file just before:
  world/village/village_before_faces_backup.blend.
- Open:
  The scene ends at frame 250 but the walker loops run to about frame 2300.
  The gate and the crypt are not linked (separate scenes). wpn_breastplate
  is flat. field1/field2 fences overlap (from the old layout).
  Example plans: crypt1, den1, cave1 in world/kits/dungeons/.
- Place props with world/props.py (world/PROPS.md). The work list for
  replacing the grey-box village is world/REBUILD_PLAN.md.
- Make small props with world/ai_assets/prop_kit.py (PROP_KIT.md) from
  recipes in prop_specs/; tripio and crease_tex are the fallback. The
  wpn_breastplate and furn_wardrobe recipes were fixed 2026-12-27:
  breastplate is a flat chest plate, wardrobe doors sit on the front.
- Make creeks, rivers, roads, paths and forests with world/landscape.py
  (world/LANDSCAPE.md). In the village west_creek runs from the north
  edge to a pond south of house3 with a bridge at the ford (2026-12-27);
  the old stream and the old road strips (spur5-spur9) are removed from
  the scene and from world_things.json. The village now also carries 18
  door paths, eight forests and `west_wood` — a dense oak/pine wood in the
  north-west with `west_wood_path` winding from the lane's west end into a
  clearing notch in it, and `deep_wood`, a dark pine band south of
  `south_wood` with `deep_wood_path` from granary3_path (2026-12-27); the
  old ball trees are gone.
- Current village scene: world/village/village_layout.blend — the
  expanded layout from world/VILLAGE_PLAN.md (winding lane, house
  clusters, tavern, church and market green, fields, fences, woods).
  village.blend is the earlier combined tavern + smithy + cottages
  scene, kept for reference. *_backup.blend files are gitignored
  snapshots.
- Tavern, smithy and two cottages are built; out/tavern, out/smithy and
  out/cottage hold their preview scenes, renders and check images.
  Textures are the v2 32x32 nearest-neighbour pass, packed into the
  blends. out/flythrough holds the tavern flythrough render.
- QA: python world/qa/qa.py [--scene village] runs geometry checks and
  six EEVEE cameras, writes out/qa/report.json and report.md, exits 1
  on new issues; known-good exceptions live in qa/ignore.json. QA reads
  the saved scene; it never edits scenes.
- Asset library: world/ai_assets/ holds the props: 75 recipes in
  prop_specs/, the older generated gen_*.glb and reference images (refs/). Make
  new ones with world/ai_assets/tripio.py (world/ai_assets/TRIPIO.md):
  it borrows the GPU from Basalt and gives it back. Its failure tests
  pass; a real run next to Basalt is still to be done. The PolyStrata
  cycle scripts beside it were removed 2026-12-27 (git history keeps
  them). Intermediate texture output (textured/, textures/) is
  gitignored.
- Prop texturing: use world/ai_assets/crease_tex.py (guide: CREASE_TEX.md
  beside it). It splits a prop into numbered patches along its creases; a
  spec in crease_specs/ assigns patches to parts. The small
  props (fruit, vegetables, cloth, tools, furniture, weapons) come from
  prop_kit recipes instead. What to paint
  and make next, with status: world/ai_assets/ASSET_PLAN.md.
- GLB export must pass use_active_scene=True. Without it every open scene
  is written into the file and re-imports multiply the scenes in Blender.

### Village look (village_layout.blend saved 2026-12-28 02:14)

**Not yet in village_layout.blend:** the redone tavern inside, new smithy and
regraded bridge below. They are in the copy
`village/village_after_smithy_backup.blend` (gitignored). When the user agrees,
open the copy in Blender and save it as `village_layout.blend`.

- `lighting.py` (world/LIGHTING.md): object `day_night`, property `time`
  0-24, drives sun, moon, sky, window glow, 11 street lamps and the light
  in the rooms. Rooms of kit buildings are dark with warm window light
  (`rooms`, collection `Room_Light`); run `rooms NAME` after moving or
  building one.
- `meadow.py` (world/LANDSCAPE.md): grass and flowers in collection
  `Meadow`, marked `detail` so that walkers and props ignore them. Run
  `grow` again after changing roads, water, forests or buildings.
- `meadow.py ground`: material `village_ground` on the terrain, six blended
  textures by two painted maps; run it again after changes to roads, water,
  forests, buildings or fields.
- `fields.py`: field0 cabbage, field1 wheat, field2 pumpkin, field3 leek
  (collection `Fields`), with `field_lane` between them.
- `props.py wall` leans brooms on walls and stands crates close to them.
- Smithy: kit building `kits/smithy.json` (collection `Smithy`) at
  (35.8, -16.1): open forge plus weapon shop. `smith_bran` works at the anvil.
- Bridge on `road_main`: the ground was graded on both sides (base mesh and
  carved terrain), and the road has `span: bank`, so the bridge covers the whole
  bank. Backup before it: `village_before_bridge_backup.blend`.
- Tavern: ground floor has an L bar with standing room and stairs; upstairs are
  five guest rooms on a corridor. The hearth stack goes through the loft
  (`chimney` with `stack`).
- Tavern: kit building `kits/tavern.json` (drafted by Qwen from
  world/TAVERN_PLAN.md, kitchen moved to the back to fit the plot) at
  (8.5, -17), roof about 15 cm from house10. The old one is gone; its cart,
  crates and barrels are props `tavern_cart`, `tavern_crate_stack`,
  `tavern_front_crate`, `tavern_barrel`, `tavern_big_barrel`.
- Spawn shrine: `kits/shrine.json`, collection `Shrine`, at the west end of
  `road_main` on a levelled terrace (both terrain meshes, `terrain` and
  `terrain_carved`, were changed the same way). `hobo_pat` lives in the camp
  beside it; `shrine_path` leads to the steps. Parts called `outlamp_...`
  make its fires light up only in the evening.

## Open items

0. Village: save the copy above as village_layout.blend; four single fence posts of old
   yards (`yard11_p3_3`, `yard14_*`) and the timeline end (250) wait for the user's decision.

1. Next: film a short Pocket 3 clip with tape crosses and the measured floor
   square, and run it through Film Kit. CorridorKey needs a Blender 5.2 or a
   version that supports 5.3 for normal use. Only for the AprilTag backup:
   user measurements of tag size, set layout
   (data/layouts/set_layout.json), Pocket 3 rolling-shutter readout.
   When ready: make_print_sheet.py, build_layout.py, solve on set, swap
   intrinsics to 7.33 mm / 13.2 mm, re-run the import scripts.
2. Keying and relighting are ready in Film Kit. EXR layer export for handoff
   is not part of it.
3. Fold detect_crosses into the solve as extra correspondences once
   real tag sizes and distances are measured. Known margins: a
   partially occluded tag can look like an L-shaped cross, and crosses
   with projected arms shorter than about 11 px fall below the fill
   bound.
4. `build_kit.py draft <kit> --inside` can show a phantom tall panel
   near a wall that exists in no mesh and no prop (vertex dumps over
   every emitted mesh on house10/11/12 found nothing in that region)
   and never appears in the exterior build renders. Judge builds from
   the exterior draft and the build report; treat the inside render as
   a hint only.

## Blender 5.x traps (all verified)

- scene.node_tree is gone: use scene.compositing_node_group.
- No FFMPEG entry in image_settings.file_format; render PNG frames and
  encode outside Blender, or set media_type = VIDEO under 5.2.
- Action.fcurves is gone: use action.layers, strips and channelbags.
- An imported GLB action can drive object-level location and scale and
  silently override keyframes; strip those channels or use a parent
  carrier.
- Keyframing rotation_quaternion while rotation_mode is XYZ stores the
  identity quaternion in every key; set rotation_mode to QUATERNION
  before keying.
- CompositorNodeComposite is gone in 5.2: give the compositor node group
  an interface output socket and feed a NodeGroupOutput node.
- A VSE strip renders opaque over the 3D overlay; set
  render.use_sequencer to False and keep the strip for playback only.
- bpy.data.worlds.new() leaves use_nodes False on Blender 4.5; set it
  before touching the Background node.
- cv2.aruco: use ArucoDetector(getPredefinedDictionary(
  DICT_APRILTAG_36h11), DetectorParameters()) and detectMarkers;
  AprilTagDetector does not exist in OpenCV 5.1.
- The world is Z-up; camera_pose takes an up axis.

## Documentation rules

Mandatory; see DOCS.md and AGENTS.md. Short version: any state change
updates this file and any doc it invalidates, in the same commit. Keep
this file current-state only; resolved details belong in git history.