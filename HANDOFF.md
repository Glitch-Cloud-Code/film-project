# Film Project Handoff

Read this file first. It carries the state forward into a fresh chat.
Written 2026-12-22, around 00:45 local time. Updated 2026-12-22, around
12:35 local time (test footage import step added). Updated again 2026-12-22,
around 14:05 local time (git repo, chained solver, two-floor scenario).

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
- greensolve/data/ holds demo artifacts, print sheets, set_layout.json,
  sample footage and the test_footage folder.
- MARKERS.md explains printing and placement.

## Test footage work (latest)

- make_test_footage.py builds a green room with four 300 mm AprilTag
  planes at surveyed world positions using emission materials. It imports
  data/test_footage/person.glb, a free rigged model with Mixamo bones and
  Walk, Run and Idle clips. A parent empty carries the walking path. The
  Walk NLA strip drives the limbs in place after its object-level
  channels are removed. A 35 mm camera arcs around the set. Sun and area
  lights provide key, fill and rim. It renders 90 PNG frames at
  1280x720 and writes gt.json with ground-truth camera matrices.
- encode_test_footage.py turns the frames into test_footage.mp4.
- validate_test_footage.py solves the clip against gt.json and writes
  test_camera.csv and test_report.json with position and rotation errors.
- The background job finished. The clip and validation exist:
  data/test_footage/test_footage.mp4 (90 frames, 1.4 MB), plus
  test_camera.csv and test_report.json. Solver results on the clip:
  83 of 90 frames solved, mean reprojection 0.25 px, mean position
  error 66 mm, mean rotation error 0.53 degrees.
- Blender 5.2 dropped the BLENDER_EEVEE_NEXT engine name, so the old
  script silently fell back to Cycles CPU. That is why Task Manager
  showed CPU near 90 percent and GPU idle. The script now tries the
  EEVEE names in order and enables Cycles GPU otherwise.
- import_test_footage.py imports the solved poses into
  data/test_footage/test_footage_scene.blend: it keys a camera from the
  csv, builds four 3D marker quads from the surveyed corners, loads the
  clip into the VSE, and builds a compositor node group that overlays
  the markers on the footage. It renders check frames 1, 45 and 75 into
  data/test_footage/check_frames.
- render_markers.py renders the markers alone on transparent film into
  data/test_footage/markers_*.png. blend_alignment.py blends those with
  the footage frames into data/test_footage/aligned. probe_alignment.py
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
  falls back to the raw clip. CorridorKey writes premultiplied alpha, so
  the card has a slight edge halo on a Principled material.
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

1. Walk the user through opening data/test_footage/test_footage_scene.blend
   in Blender 5.2: scrub the timeline, use Rendered shading to see the
   footage with the solved-camera markers over it, and mute the overlay
   for clean renders. The residual tag offset at frame 45 is solver
   error, not a setup bug.
2. When real footage is ready: print markers with make_print_sheet.py,
   measure the set into data/set_layout.json, run build_layout.py, then
   solve on set. Swap the scene intrinsics to the Pocket 3 values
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

Known symptoms from the user's screenshot, not fixed by request:
- In the solid viewport the person renders as a spiked star with spheres
  at the spike tips. The N-panel object "Person" shows location
  (-2.49, 0.97, 0) and scale about 0.56.
- In the shaded viewport the keyed card figure looks thin and sits near
  the drum, which may be correct card placement or a card size problem.

Hypotheses for a fresh context to test, in order:
1. The add_person scale step multiplies the armature object scale.
   Skinned meshes and bone display may not follow uniformly. Test scaling
   through a parent empty above the armature instead.
2. The star may be armature bone display or stray GLB meshes. The
   Icosphere removal matched an exact name and may have missed objects;
   an earlier probe showed mixamorig empties at odd local positions.
3. The Person location in the N-panel does not match the intended
   (0.2, 0.6). Check which object carries the name Person and what the
   GLB origin was before the offset.
4. The card shows premultiplied CorridorKey alpha on a Principled
   material; verify the blend and the card size and placement.

Investigation pointers:
- Open the saved blend headless and print every object name, parent,
  scale and matrix_world. Identify which object draws the star.
- Render the person alone with and without the scale step.
- Render the card alone with an emission material to confirm placement.
- Do not trust earlier "verified" claims about the person: the headless
  check renders passed, but the interactive solid viewport shows the
  person rig wrong.