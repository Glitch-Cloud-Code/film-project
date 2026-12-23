# Film Project Handoff

Read this file first. It carries the state forward into a fresh chat.
Written 2026-12-22, around 00:45 local time. Updated 2026-12-22, around
12:35 local time (test footage import step added). Updated again 2026-12-22,
around 14:05 local time (git repo, chained solver, two-floor scenario).
Updated again 2026-12-22, around 21:10 local time (tavern decor iteration,
chained-solve continuity guard). Updated again 2026-12-23 (the unload and
reload cycle adapted from Strata to the Unsloth Studio backend API).

## Project goal

Actors are filmed in front of a green screen, holding props. Camera
movement is captured in 3D with printed AprilTag markers, solved into
game-world camera motion, and the world is built in Blender. Keying and
post-production are done by the user with CorridorKey 2.0 inside
Blender. The assistant writes all custom software.
Scope from the user: world plus a camera solver. Post is the user's job.

## Locked decisions

- Blender-native world. Keying via the CorridorKey 2.0 Blender extension.
- Camera is a DJI Osmo Pocket 3. Fixed lens, about 7.33 mm focal, 13.2 mm
  sensor. Film 4K, deliver 1080p. Solve on 4K.
- Markers are AprilTag 36h11 printed on A4 matte paper, placed across the
  room. Known focal length fixes the metric scale.
- Software budget zero. OpenCV (Apache), Blender (GPL), AprilTag (BSD).
- Work and downloads live on X:, never C:.

## Environment facts

- Windows. Session workspace is X:\film-project.
- User Blender: D:\Blender\blender.exe, version 5.2.0 LTS.
- Portable Blender 4.5.18: X:\tools\blender-4.5.18-windows-x64\blender.exe.
- System Python 3.11 with OpenCV 5.1 and numpy 2.3. No ffmpeg on PATH.
  OpenCV writes mp4v but not HEVC. Encode clips with mp4v.
- CorridorKey 2.0: OFX bundle plus Blender extension installed under
  Blender 5.2 user extensions (id corridorkey). The Film Kit panel addon
  lives in %APPDATA%\Blender Foundation\Blender\5.2\scripts\addons\filmkit.
- Hardware: Ryzen 5 3600X, 64 GB RAM, RTX 3070. Background EEVEE renders
  about 15 s per frame at 720p on this machine. Plan render times around it.

## Repository map (X:\film-project)

- PLAN.md v0.6. Pipeline plan. Kept lint-clean with the STE linter.
- greensolve/solver/ contains intrinsics.py, detection.py, solve.py,
  pipeline.py and synthetic.py. The synthetic solve test passes with
  30 of 30 frames and millimetre-level position error.
- greensolve/scripts/ holds the demo chain (demo_footage, demo_solve,
  demo_blender_scene, demo_composite), the marker printing tools
  (make_print_sheet, build_layout) and the test-footage tools
  (make_test_tags, make_test_footage, encode_test_footage,
  validate_test_footage). It also holds enable_filmkit, verify_filmkit,
  smoke tests and probe scripts.
- greensolve/blender_addon/filmkit/ is the Blender panel. Current design:
  one labeled row per input, one built-in folder icon per path field.
- greensolve/data/ is organised in numbered run folders. Under
  data/synthetic: run_001 (baseline), run_002_two_floor, run_003_occlusion,
  run_004_fast_pan. Under data/test_footage: run_001_4tag (archived) and
  run_002_13tag (current: footage, tags, solved blend, corridorkey_out).
  Also data/assets/person.glb and data/layouts/set_layout.json.
  greensolve/paths.py is the single source of truth for this layout:
  latest_run, next_run_number, run_dir, asset, layouts_dir. Every script
  and test resolves runs through it; --run=NAME picks a named run.
- world/ holds the OSRS-style game world: osrs_style.py (style kit) and
  build_tavern.py (the tavern, with four preview cameras). See
  world/README.md.
- MARKERS.md explains printing and placement.

## Test footage work (latest)

- make_test_footage.py builds a green room with thirteen AprilTag
  planes at surveyed world positions using emission materials. It imports
  data/assets/person.glb, a free rigged model with Mixamo bones and
  Walk, Run and Idle clips. A parent empty carries the walking path. The
  Walk NLA strip drives the limbs in place after its object-level
  channels are removed. A 35 mm camera arcs around the set. Sun and area
  lights provide key, fill and rim. It renders 90 PNG frames at
  1280x720 and writes gt.json with ground-truth camera matrices.
- encode_test_footage.py turns the frames into test_footage.mp4.
- validate_test_footage.py solves the clip against gt.json and writes
  test_camera.csv and test_report.json with position and rotation errors.
- The current generation is run_002_13tag: 90 of 90 frames solved, mean
  position error 9.48 mm, mean rotation error 0.094 degrees, jitter
  metric 11.0 mm. The archived four-tag generation (run_001_4tag)
  solved 83 of 90 with 66 mm mean position error.
- Blender 5.2 dropped the BLENDER_EEVEE_NEXT engine name, so the old
  script silently fell back to Cycles CPU. That is why Task Manager
  showed CPU near 90 percent and GPU idle. The script now tries the
  EEVEE names in order and enables Cycles GPU otherwise.
- import_test_footage.py imports the solved poses into
  data/test_footage/run_002_13tag/test_footage_scene.blend: it keys a
  camera from the csv, builds thirteen 3D marker quads from the surveyed
  corners, loads the clip into the VSE, and builds a compositor node
  group that overlays the markers on the footage. It renders check
  frames 1, 45 and 75 into run_002_13tag/check_frames.
- render_markers.py renders the markers alone on transparent film into
  run_002_13tag/markers_*.png. blend_alignment.py blends those with
  the footage frames into run_002_13tag/aligned. probe_alignment.py
  measures the corner error in pixels against detected AprilTags.
- Verified conventions, checked against gt.json and the mp4:
  csv row N is the solve of footage frame N+1 (gt index N), so the
  camera is keyed at scene frame N+1. The csv rvec is the OpenCV
  world-to-camera rotation vector. cx/cy/cz mm is the camera centre.
  The blender_matrix conversion in import_test_footage.py matches.
- Alignment result on the check frames: frame 1 mean 1.04 px, frame 75
  mean 1.00 px, frame 45 mean 9.26 px (tag 12 at 0.86 px, tag 13 at
  17.65 px). Frame 45 comes from a one-tag solve (csv row 44), whose
  pose carries about 211 mm of error. The other solved frames sit at
  about 1 px. The scene camera uses the gt.json intrinsics (35 mm lens,
  36 mm sensor) to match the test footage; real Pocket 3 footage needs
  7.33 mm and 13.2 mm instead.
- Scene camera verification: probe_scene_cam.py opens the saved scene
  and compares the camera to the csv at frames 1, 45 and 75. Result
  after the QUATERNION fix: 0.0 mm position error and 0.02 deg forward
  error at every check frame. probe_fcurves.py dumps the camera
  animation channels and showed the identity-quaternion bug. Rendered
  markers now land 0.2 to 0.6 px from the detected footage tags in
  frame 1, so the whole render path is verified end to end.

## Git repo and solver updates (latest)

- The project is a git repo at X:\film-project, branch main, public remote
  https://github.com/Glitch-Cloud-Code/film-project.git. GitHub auth comes
  from Windows Credential Manager (Git Credential Manager); gh CLI is not
  installed. Commit often; the repo is the rollback safety net.
- .gitignore excludes __pycache__, *.pyc, *.blend1, extracted frame folders
  (sample_footage/frames, sample_footage/annotated, test_footage/frames),
  corridorkey_out and *.exr. Everything regenerable stays out of git.
- All scripts now resolve data paths against the repo via __file__. No
  hardcoded drive letters remain.
- solver/pipeline.py solve_sequence is now a two-pass solve. Pass 1 solves
  each frame independently. Pass 2 re-solves each frame from the previous
  accepted pose (initial guess) and keeps the chained result only when its
  reprojection error is not worse. This anchors single-tag frames and stops
  a stale guess from trapping a large camera jump in a local minimum. New
  per-frame fields: guessed (chained result used) and large_step (camera
  centre moved more than max_center_step_mm, QC flag only). Default
  chain=True; pass chain=False to opt out.
- solver/solve.py solve_frame accepts an optional guess=(rvec, tvec) and
  uses it as the solvePnP initial estimate (useExtrinsicGuess=True).
- solver/synthetic.py adds make_two_floor_layout (wall tags at y=2400 and
  y=3000 for the second floor, placeholder until real measurements),
  make_cross_positions (one dark cross beside every tag) and
  draw_cross_segments. render_frame accepts an optional crosses argument.
- solver/detection.py adds detect_crosses(frame_bgr): finds dark plus
  shapes, filters AprilTag blobs by fill ratio, returns centre points.
- tests/test_chained_solve.py validates chaining on a near/far scenario
  with single-tag frames and a large-jump outlier frame. All checks pass.
- tests/test_two_floor_scenario.py renders a 30-frame (0.5 s at 60 fps)
  two-floor scene with crosses. Result: 30/30 frames solved, mean position
  error 5.4 mm, mean rotation 0.09 deg, 8 of 8 crosses detected within
  0.8 px of ground truth. All checks pass.
- Set facts from the user: 60 fps. Two floors, floor covered with green
  screen. Walls and floor get markers that stay consistent. Props will be
  marked and may obstruct existing markers. Real measurements are pending.

## Compositing in plain words (the scene's node graph)

The scene compositor group is named FootagePlateAndMarkers. It has three
labelled steps, top to bottom in the graph:

1. FOOTAGE PLATE: a movie clip node. It is opaque. It is the background
   of every aligned render. The aligned check renders hide the set
   geometry so the plate stays visible behind the markers.
2. 3D LAYER: a render layers node. The film is transparent, so only the
   3D objects (marker quads, and now room, props, person and the footage
   card) carry pixels. All other pixels have alpha 0. The alpha used by
   the over node comes from here, from the 3D render, not from the
   footage and not from CorridorKey.
3. OVER: an alpha over node. It puts the 3D layer on top of the plate,
   using the 3D layer alpha.

Muting the plate shows the 3D scene alone on black. Muting the 3D layer
shows the plate alone. The unconnected sockets of the over node carry
explicit defaults (opaque black background, transparent foreground), so
muting a node always gives a predictable picture.

CorridorKey is not in this graph. The keyed result is placed in the 3D
scene as a billboard card ("footage_card") that faces the active camera,
so the layout panel shows the shot without the overlay. On real footage
the keyed sequence replaces the opaque plate when the keying pass lands.

## Marker density and jitter (latest)

- make_test_footage.py now places 13 tags: four original, three more on
  the backdrop, one on each side wall, two on the floor, and two on a
  prop box that can obstruct markers like real props do.
- validate_test_footage.py reports a jitter metric: second difference of
  the solve-versus-truth centre offset. The true path is smooth, so this
  offset curvature is solver noise, not camera motion.
- Result with 13 tags: 90 of 90 frames solved, mean position error
  9.48 mm (was 66 mm), mean rotation 0.094 deg (was 0.53), max position
  49 mm, jitter 11 mm (the pre-change report predates the jitter field;
  the same measurement on the old 4-tag clip was about 130 mm). The
  solver code needed no change; marker density fixed the jitter.
- import_test_footage.py keeps a presentation smoothing window (default
  7 frames, --smooth 1 disables it). This smooths the rendered camera
  for viewing; it does not change the solver QC numbers.
- import_test_footage.py now builds room geometry (backdrop, floor, two
  side walls, prop box, prop drum), a static person from person.glb with
  its action dropped, lights, and a footage card that faces the camera.
  The card shows the CorridorKey sequence when the newest corridorkey_out
  Render folder holds EXR frames; a fresh clone without those frames
  falls back to the raw clip. CorridorKey writes premultiplied alpha; the
  card material un-premultiplies it in the shader, so no edge halo
  remains.
- scripts/key_test_footage.py keys test_footage.mp4 headless through the
  CorridorKey extension and waits for the full sequence.

## Blender 5.x traps, all verified the hard way

- scene.node_tree is gone. Use scene.compositing_node_group.
- image_settings.file_format has no FFMPEG entry in 5.x. Render PNG
  frames, then encode outside Blender.
- Action.fcurves is gone. Use action.layers, strips and channelbags.
- An imported GLB action can drive object-level location and scale and
  silently override your keyframes. Strip those channels or move a
  parent carrier instead.
- Panel class names must contain _PT_. PointerProperty comes from
  bpy.props, not bpy.
- CompositorNodeComposite is gone in 5.2. Give the compositor node
  group an interface output socket and feed a NodeGroupOutput node.
- A VSE strip renders as opaque footage on top of the 3D overlay. Set
  render.use_sequencer to False and keep the strip for playback only.
- Keyframing rotation_quaternion while the camera rotation_mode is XYZ
  stores the identity quaternion in every key, so the rotation stays
  stuck while the location keys work. Set rotation_mode to QUATERNION
  before keying. import_test_footage.py does this in build_camera.
- cv2.aruco.AprilTagDetector does not exist in OpenCV 5.1. Use
  ArucoDetector(getPredefinedDictionary(DICT_APRILTAG_36h11),
  DetectorParameters()) and call detectMarkers.

## Next steps

1. Walk the user through opening
   data/test_footage/run_002_13tag/test_footage_scene.blend
   in Blender 5.2: scrub the timeline, use Rendered shading to see the
   footage with the solved-camera markers over it, and mute the overlay
   for clean renders. The residual tag offset at frame 45 is solver
   error, not a setup bug.
2. When real footage is ready: print markers with make_print_sheet.py,
   measure the set into data/layouts/set_layout.json, run build_layout.py,
   then solve on set. Swap the scene intrinsics to the Pocket 3 values
   (7.33 mm lens, 13.2 mm sensor) and re-run the import script.
3. Keying pass with CorridorKey 2.0 through the Film Kit panel.
4. Relight pass and EXR layer export for handoff.
5. Fold detect_crosses into the solve as extra correspondences once the
   real tag sizes and set layout are measured. Consider locking the
   camera position when several tags are in shot and applying only small
   corrections afterwards. Known cross-detector margins from review: a
   partially occluded AprilTag can look like an L-shaped cross, and
   crosses with a projected arm shorter than about 11 px fall below the
   fill bound. Retune both when props and real distances are in place.
6. Open user questions: final tag size and physical set measurements
   (pending from the user), Pocket 3 rolling-shutter readout timing.
   Frame rate is settled: 60 fps.

## Session 2026-12-22: reorganisation, new scenarios, tavern world

1. Data folder reorganisation.
   Intent: the data folder had grown into a mess; it was hard to tell
   which test data was current. Every run now lives in a numbered folder:
   data/synthetic/run_NNN[_label] and data/test_footage/run_NNN[_label].
   The highest number is the current run. greensolve/paths.py resolves
   the newest run for every script and test, so no script hardcodes a
   run folder any more. --run=NAME selects a named run.
   Commits: d73482e (reorg), 006b68d (scenarios), f9607bb (tavern).

2. Two new synthetic scenarios, both committed and passing.
   - tests/test_occlusion_scenario.py: a box wall hides wall tag 11 on
     all 30 frames; a box above hides floor tag 20. Checks: solve rate at
     least 0.9, position error at most 20 mm, rotation at most 1 deg, the
     hidden tag is never detected, and visible crosses still match within
     10 px. Result: 30/30 solved, 4.10 mm, 0.092 deg.
   - tests/test_fast_pan_60fps.py: a whip pan, 4800 mm lateral over 40
     frames at 60 fps, 24 mm lens. Checks: solve rate, position and
     rotation error, and that large-step QC flags only appear across
     frames that did not solve. Result: 38/40 solved, 8.27 mm, 0.173 deg,
     zero unexpected flags.
   synthetic.py gained make_box, draw_box (painter's algorithm) and an
   occluders argument on render_frame.

3. OSRS-style world, world/ folder.
   Intent: the user asked for a 3D world in the Old School RuneScape
   style, starting with a tavern with the bar on the first floor.
   "First floor" is read as the British usage: the level above the
   ground floor. Ground floor: entrance, open hearth, storage. First
   floor: the tavern hall with an L-shaped bar, back bar with shelves
   and bottles, brass taps, tables, lanterns, Tudor timber outside.
   osrs_style.py is the style kit (palette, flat shading, primitives,
   props). build_tavern.py rebuilds everything headless and renders four
   preview cameras into world/tavern/renders. Verified renders: exterior,
   ground floor, bar hero shot, hall. Lighting uses the Standard view
   transform for flat saturated colours; window lights sit inside the
   windows so they light the room, not the facade.
   Outdoor village props around the building: dirt path to the door,
   a fence with a gate gap, a stone well, stacked crates, a market
   stall and a barrel by the wall.
   Open: the world is static. No markers in the world yet, no camera
   path through it, no animation.

4. Fresh-agent code review of the three commits above, done at the end
   of the session. Result: no high-severity issues. Eleven findings,
   all addressed in the follow-up commit:
   - paths.latest_run is now deterministic: folders sharing the highest
     number are ordered by name.
   - First-floor lanterns hang under ceiling beams; rods reach them.
   - The hanging sign post sits on the ground plane; the board meets
     the arm.
   - The two ground-floor barrels no longer intersect.
   - The emission material cache key includes the strength.
   - stool returns the object, like the other helpers.
   - draw_box skips boxes with any corner behind the camera plane,
     matching the tag path.
   - rotation_error_deg moved to solver.synthetic; all five tests
     import it and pass.
   - Stale paths fixed in MARKERS.md, HANDOFF.md and data/README.md;
     the README no longer overstates the no-hardcoding claim.
   - .gitignore now ignores synthetic run frames as well.

5. A fifth synthetic scenario, tests/test_moving_occluder.py, passes.
   A sliding box crosses wall tag 11 across the arc: fully hidden on
   8 frames, partially on 10. Checks: 30 of 30 solved, 3.67 mm mean
   position error, hidden tag never detected, visible tag always
   detected when the whole tag is inside the frame, and crosses match
   within 1 px. Sample frame in data/synthetic/run_005_moving_occluder.

6. World marker test: world/marker_test_render.py renders the tavern
   with six AprilTag plates and an orbiting camera; the solver test
   greensolve/tests/test_world_solve.py solves the frames against the
   ground truth. First pass failed two ways: camera_pose assumed the
   synthetic Y-up world, and tags behind the back bar went undetected.
   Both fixed: camera_pose takes an up axis, and tags moved to the
   clear side walls. Current result: 10 of 12 frames solved, 34.6 mm
   position, 0.58 deg rotation. This is the bridge between the solver
   pipeline and the 3D world; the world is Z-up.

7. Flythrough: world/camera_animation.py bakes a Catmull-Rom camera
   path (village path, open door, hearth, stair, bar) and renders
   world/flythrough/tavern_flythrough.mp4, 640x360, 24 fps, 14 s.
   The right door leaf now stands open so the walk passes through the
   gap. Blender 5.2 notes: image_settings.media_type must be VIDEO
   before file_format FFMPEG, and action fcurves live in layer strips.

8. Second building: world/build_smithy.py builds an OSRS-style smithy
   west of the tavern (open-front shed, forge with recessed fire pit,
   anvil, quench barrel) and renders two preview stills. Review fixes:
   roof seated on the frame, fire recessed into a stone rim, and the
   deprecated World.use_nodes line removed from both builders.

9. Flythrough solver test: world/flythrough_solve_render.py renders
   twenty frames along the walk with ground tags 21 and 22 added;
   greensolve/tests/test_flythrough_solve.py solves 70% of frames at
   89.6 mm and 0.81 deg, skipping frames whose nearest tag is beyond
   5 m (too small on screen for a stable PnP). Review fixes: smithy
   roof and walls seated on the frame, forge and props grounded,
   hearth logs on the floor, back-bar panel moved into view, and
   osrs_style.reset_materials() so two builds in one Blender session
   do not reuse purged material datablocks.

10. Village scene: world/build_world.py combines tavern and smithy on
    one ground plane with a dirt path between them and renders the
    cam_village wide shot into world/village/renders/, saving
    village/village.blend. The village camera sits southwest so both
    buildings read together.

11. Night render and lantern fix: world/render_night.py renders the
    tavern at night (dim blue sun, warm interior) into three stills.
    The hall lanterns moved to y -1.5 and 1.5 under beams: at (1.9, 0)
    their glass filled the hero shot, and at (0.2, 0) it would sit on
    the marker orbit camera. The flythrough re-rendered at 960x540.

12. Third review pass: fixes on world and bar geometry. Well bucket
    raised to its crossbar; village path ends at the tavern wall and
    its docstring matches; the two bar tops butt at the L corner
    without interpenetrating; the return panel sits on the wall face;
    camera aiming reuses bt.aim; the build orchestration moves into
    build_tavern.build_all() so six scripts stop duplicating it.
    All renders regenerated; both world solve tests pass again.

13. Night village: world/render_night_village.py applies the night
    lighting to the combined village scene and renders
    village/renders/night_cam_village.png; the forge and door glows
    carry the shot against a dark sky.

14. Fourth review pass: back-bar shelves centred and bottles refitted,
    side panels shortened clear of the counter top, the buried west
    window moved east, the stair head meets the first floor, the well
    bucket hangs from a rope, north stall posts reach the awning, and
    tag 16 sits low on the clear front wall so orbit frames keep a
    second tag plane in view. All seven tests green; all renders
    regenerated.

## Saved memories

Cross-session memories already hold the X-drive preference, the Blender
5.2 and CorridorKey install facts, the Phase 0 solve pass, the relight
pipeline decision and the sample-footage dry run. Use memory recall in
the new chat instead of rediscovering them.

## Handoff for a fresh context: intent of every recent change

Goal of the whole effort: connect the camera solver to Blender so that a
solved camera, its markers, the footage plate and the keyed clip can be
inspected inside the scene, and so that alignment can be checked both
visually and numerically.

1. Marker density (make_test_footage.py, make_test_tags.py).
   Intent: cut per-frame pose noise. Four tags left only 2-3 visible per
   frame, so the PnP solution jittered. Thirteen tags (backdrop, side
   walls, floor, and a prop box carrying tags 21 and 22) raise the
   correspondence count; the prop box also exercises occlusion, as real
   props will. Measured effect: 90 of 90 frames solved, mean position
   error 9.48 mm (was 66.18), rotation 0.094 deg (was 0.532), jitter
   metric 11.0 mm. The solver code did not change.

2. Jitter metric (validate_test_footage.py).
   Intent: measure solver noise independently of the smooth true path:
   the second difference of the offset between solved camera centre and
   true camera centre. A smooth true path means that curvature is noise.
   None-safe through explicit is None checks.

3. import_test_footage.py (scene builder). Six independent changes:
   a. Presentation smoothing (smooth_poses, jitter_score, --smooth
      default 7). Intent: remove visible camera jitter in the GUI and in
      playback. It does not touch the solver QC numbers. Symmetric moving
      average over solved neighbours; --smooth 1 disables it.
   b. Compositor labels and socket defaults. Intent: make the three-node
      graph self-explanatory (plate into over, 3D layer into over) and
      make muting a node predictable.
   c. Mute-variant check renders (check_045_no_plate, check_045_no_
      overlay). Intent: show what each node contributes on its own.
   d. Aligned check renders hide the set geometry
      (_hide_set_geometry). Intent: the room occludes the footage plate,
      so hiding it keeps the plate visible behind the markers in the
      aligned checks.
   e. Scene content (build_room, add_lights, add_person,
      add_footage_card). Intent: give the 3D scene content to inspect and
      place the keyed clip as a world object. Room planes sit at the same
      coordinates as the footage render. Three-point lights plus a dark
      world. The person is static: the imported action is dropped, the
      armature is scaled to 1.75 m through a world-space bounding box,
      re-grounded, and offset to (0.2, 0.6). The footage card is a plane
      tracked to the scene camera (TRACK_TO, TRACK_Z) that shows the
      CorridorKey EXR sequence when the newest Render folder holds EXR
      frames, else the raw clip.
   f. Scene fps taken from the clip. Intent: match playback timing.

4. key_test_footage.py.
   Intent: key test_footage.mp4 headless through CorridorKey and wait for
   the full sequence. The wait loop counts .exr files in the newest
   Render folder only, so a re-run cannot be satisfied by an older render.

5. Repo hygiene.
   .gitignore excludes corridorkey_out directories (EXR frames and the
   local GPU settings.json). HANDOFF.md carries the living state.

Resolved symptom from the user's screenshot (fixed in add_person):
- The spiked star in the solid viewport was the person rig, not the
  meshes: 16 empty end-bone nodes at the source file's internal unit
  scale (up to 20 m from the origin), plus the armature bone display,
  which keeps those units. Probe measurements before the fix:
  vanguard_Mesh world size (0.77, 0.86, 1.75) m was already correct,
  person_rig scale 0.0101, empties scattered out to 20 m.
- Fix: add_person removes every empty under the rig recursively and
  hides the armature in the viewport. The armature modifier keeps
  deforming the meshes, and the meshes stay at 1.75 m.

Resolved since the last handoff (footage card quality):
- The card material un-premultiplies the CorridorKey alpha in the
  shader: SeparateColor, a guarded divide by alpha (MAXIMUM against
  0.001), CombineColor into Base Color, texture alpha still into the
  Principled alpha. The raw-clip fallback path is unchanged. Review
  confirmed the blend math equals the premultiplied over operator.
- prop_drum moved from (-2.2, 1.6, 0.25) to (-1.2, 2.6, 0.25). Review
  measured every solved camera at y around -3.3 to -3.7, so the drum at
  y=2.6 now sits behind the card plane and cannot occlude it; the keyed
  figure reads clear of the drum in check_045_no_plate.png.

Still open:
- The world now has the tavern, the smithy, a village scene, night
  lighting and two solver-tested camera paths. Next world work: more
  buildings and props, or real-footage measurements when available.
- The tavern flythrough was re-rendered after the decor iteration with
  Blender 5.2 (the portable 4.5 blender has no image_settings.media_type,
  so camera_animation.py must run under 5.2).
- Real footage work is still blocked on user measurements (tag size,
  set layout, rolling shutter).
- The review is done; its findings are addressed in the follow-up commit and recorded in the session section above.

## Session 2026-12-22 (evening): tavern decor iteration, solver tie fix

1. Tavern interior decor (build_tavern.py: build_ground_decor,
   build_hall_decor).
   First floor: wood wainscot on the lower wall, split clear of the
   back bar, the bar return and the top stair steps; a red rug under
   the first table; a notice board with paper sheets on the back wall;
   one tankard on each table. Ground floor: a bench on the back wall
   short of the steps; a notice board beside the door; a pot hanging
   from the slab in front of the hearth, clear of the mantel; a
   firewood stack against the right wall; a shelf with three pots on
   the left wall; a barrel and a crate beside the stair foot; a rug in
   front of the hearth. The hearth logs now rest on the floor in front
   of the fire panel.

2. Tavern exterior decor (build_tavern.py: build_exterior_decor).
   A stone plinth skirts the wall bases, split into five runs so the
   front run leaves the door gap clear. Two shuttered ground-floor
   windows with warm interior lights flank the door. Door trim jambs
   and a header. Flower boxes with green tufts under the hall windows,
   set proud of the timber studs. A hand cart with a barrel east of
   the door. Ivy patches on the front corner and the west wall. The
   ground-floor window glass sits proud of the exterior face so it
   reads from outside.

3. Style kit (osrs_style.py).
   New palette colours: paper and rug_red. New tankard helper: a
   chunky cylinder body with a side handle, wood_dark by default so it
   reads against the wood_light table tops.

4. Blender 4.5 trap, found by a failed build.
   bpy.data.worlds.new() leaves use_nodes False and node_tree None on
   Blender 4.5, so add_lights crashed on world.node_tree.nodes. The
   fix sets world.use_nodes = True before reading the Background node.
   Building with the portable 4.5.18 blender is now verified.

5. Solver fix: chained-solve continuity guard (solver/pipeline.py).
   The world solve test regressed to 750 mm mean position error: frame
   6, where tags 14 and 15 are coplanar on the right wall, admitted two
   poses with equal reprojection (0.813031 vs 0.812997 px) and the
   chained solve flipped to the far branch, 7.5 m from the previous
   accepted centre. The old acceptance rule ("not worse") kept the
   flip. The fix adds CHAIN_MAX_JUMP_MM = 4000.0: a chained result is
   accepted only when its camera centre is within that budget of the
   previous accepted centre, so a branch flip is rejected and the
   independent pose is kept. 4000 mm is deliberate: the legitimate
   near/far jumps in test_chained_solve are about 2 m per frame and its
   outlier frame chains at 3.5 m, while the observed flip was 7.5 m.
   All eight greensolve tests pass again. World solve: 10 of 12
   solved, 33.7 mm position, 0.58 deg rotation.

6. Marker test tag move (marker_test_render.py).
   The wainscot covers the low front wall, so tag 16 moved from
   (3.4, -2.78, 3.2) to (-3.55, -2.78, 4.2), the clear west corner of
   the front wall above the wainscot, facing +Y.

7. Review passes.
   A fresh agent reviewed the decor diff: nine findings (floating
   hearth logs, bench into the steps, plinth filling the doorway,
   wainscot through the bar return, flower boxes into the studs, pot
   chain through the mantel, buried window glass, floating cart wheels,
   wainscot clipping the steps and window frames). All nine are
   addressed in the code above. The pipeline guard was reviewed
   separately by the same fresh agent.

8. Renders regenerated.
   Tavern day previews, night stills, the village wide shot and the
   night village shot were all rebuilt and re-rendered after the decor
   changes. The flythrough was re-rendered as well, under Blender 5.2:
   the portable 4.5 blender fails on image_settings.media_type, which
   camera_animation.py needs for MPEG-4 output. Check frames at 30%,
   55% and 80% of the clip show no clipping against the new props.

## Session 2026-12-23: the unload and reload cycle moved to Unsloth Studio

The assistant now runs on Unsloth Studio (X:\Unsloth), which serves the
Qwen4-35B GGUF through its own llama-server and owns the model lifecycle.
The Strata cycle scripts (runtime bridge plus app host API on port 47831)
no longer apply. world/ai_assets was adapted in place:

- unsloth_engine.ps1 (new): shared helpers. Find-StudioPort reads the
  backend port from X:\Unsloth\studio\studio-<port>-<pid>.pid (the port
  auto-increments when busy, so the pid files are the source of truth;
  8888 is the fallback hint). The helpers call the studio backend API:
  GET /api/inference/loaded-models, POST /api/inference/unload, POST
  /api/inference/load (with use_saved_settings, so the reload restores the
  saved launch settings), GET /api/inference/load-progress. There is one
  control surface here, the same view the app and the agent read, so the
  stale-second-layer failure that broke the Strata cycle cannot happen.
- run_triposg_cycle.ps1: same log contract as before (cycle_log.txt,
  FATAL lines, unload/load/gen result lines), but the unload and load go
  through the studio API. The 409 retry keeps: the backend refuses an
  unload while the turn that launched the cycle is still generating, so
  the script waits that turn out. All appends pass -Encoding utf8; a bare
  Out-File -Append on PowerShell 5.1 writes UTF-16 and corrupts the log.
- wait_for_generation.ps1: the engine-ready wait now reads the studio
  backend (model listed, no load phase running, twice in a row) instead
  of the Strata native layer and bridge.
- engine_cycle_test.ps1: two modes. check is read-only (backend found,
  credential, model resolved, GPU baseline). cycle does the full
  unload and reload without generation.

Authentication: the studio backend answers 401 to keyless callers, and
the keyless setting is off on this install. A full-access key (Studio
Settings > API) now lives in X:\tools\studio_api_key.txt, machine-local
and outside the git repo, and the helper reads it from there (or from
UNSLOTH_STUDIO_API_KEY / UNSLOTH_STUDIO_KEY_FILE). The key never sits
inside X:\film-project; the .gitignore entry stays only as a safety net.
An inference-only key cannot load or unload models; the scripts print the
setup instructions on a 401. Verified: check mode passes end to end and
resolves the assistant model (unsloth/Qwen4-35B-A3B-GGUF). Not yet run
live: the unload and reload round trip (cycle mode), and a full cycle
with TripoSG generation.