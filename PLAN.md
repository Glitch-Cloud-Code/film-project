# Film Project Plan — Green Screen to Game World

Status: v0.6 — Phase 0 passed. Sample-footage dry run done. Keying host:
Blender. Camera: DJI Pocket 3.
Post-production is user-owned (Corridor Key 2.0). Assistant scope = game
world + camera solver.
Date: 2026-12-21
Repository: X:\film-project (moved off C on 2026-12-21 per user instruction).

## 1. Project Summary

Shot the film with actors in front of a green screen, holding practical props.
Composite the actors into a fictional "game world" (a real-time 3D world).
Capture the live-action camera motion in 3D space using markers on the green
screen set. Translate that motion into the camera motion inside the game world.
Then build the world and animate assets in it.

Division of work:
- User: script, raw footage, crew, on-set direction, and post-production
  (keying and compositing) with Corridor Key 2.0.
- Assistant: custom software only — the camera solver and the game world
  (Blender), including the world camera drive and matched renders.

Note on CorridorKey 2.0 (checked 2026-12-21, https://corridorkey.com/):
Corridor Digital's neural green and blue screen keyer. Footage goes in, and
keyed footage with alpha comes out. It runs locally as a plugin in DaVinci
Resolve, Nuke, After Effects, Premiere, and Blender, plus a standalone bulk
app. Personal license: $84.69 one time, all hosts included. Hardware:
Windows 10/11 with an NVIDIA RTX 30 series or newer (RTX 20 in beta), or
M-series Mac. 4 GB VRAM up to 1440p, 6 GB for 4K. The RTX 3070 8 GB meets
these requirements. The Blender add-on means post can stay inside Blender.

Target machine: Windows PC, Ryzen 5 3600X, 64 GB RAM, RTX 3070 8 GB.

## 2. Pipeline Stages

### Stage A — Pre-production and set design
1. Shot list and script lock. Identify which shots need the game world.
2. Green screen design: coverage area, lighting plan (even lighting, avoid
   spill on actors, separation from background).
3. Marker plan (critical): place tracking markers OUTSIDE the keyed green
   area — floor, walls, ceiling, edges of the cyc, grip stands. Markers that
   sit ON the green screen get keyed away or must be excluded from the matte.
   Print markers on A4 matte paper, tag side 120 to 150 mm. Glossy paper
   adds glare and hurts detection. Spread markers across the room for depth.
4. Lens log: record focal length, focus distance, sensor size per shot.
   Fixed-lens recommendation: known focal length removes a solve unknown.
5. Scale references: measure real-world distances between markers (or a
   known object size) so the solve recovers true scale, not just shape.
6. Pre-viz: block the game-world camera moves before the shoot day, so the
   on-set camera operator can match them.

### Stage B — On-set capture
1. Film the actors against green with markers visible in frame wherever
   possible. Keep markers in view for as many frames of a shot as possible.
2. Avoid actors/props crossing in front of markers (occlusion kills tracking).
3. Log take, lens data, marker layout photos.
4. Optional belt-and-braces: a second angle (even a phone) showing the set
   can help when the main plate is marker-poor.
5. Pocket 3 capture rules:
   - Record 4K (3840×2160). The solve reads the 4K master for precision.
   - Turn off digital zoom. Zoom crops the sensor and changes the focal
     length mid-solve.
   - Log the stabilization mode per take. Electronic stabilization crops
     the frame, which shifts the effective focal length.
   - Film in H.264 if HEVC files fail to decode in OpenCV.
   - The gimbal smooths moves. The solve recovers the true pose anyway.
6. Shoot a lighting reference once per take: an 18% grey card and a chrome
   ball in frame. Post uses them for white balance and light direction
   match.

### Stage C — Camera solve (the software to build)
Input: footage frames + marker layout.
Output: per-frame camera pose (position, rotation) + lens/focal data, in a
scene coordinate system with true scale.

Method options (to compare in RESEARCH.md):
- Marker-based solve from footage: detect fiducial markers (ArUco/AprilTag)
  or user-placed tracked points, solve PnP per frame, bundle-adjust the
  trajectory. Works on uniform backgrounds. Needs markers visible per frame.
- Natural-feature solve: classical matchmove (SynthEyes, Blender tracker).
  Needs texture in frame. A bare green screen gives almost none.
- Hardware tracking (IR wands, optical mocap, SteamVR-style trackers):
  sidesteps image solving entirely. It needs different gear and workflow.

Key technical facts to honor:
- Monocular solve is scale-ambiguous. Fix it with measured marker
  distances or a known object. Scale matters for placing virtual objects and
  for any physical interaction between real and virtual elements.
- Rolling shutter on mirrorless cameras skews fast moves. Model it or
  minimize it.
- Lens distortion calibration improves solve quality. Wide lenses matter.
- Reprojection error reports give a quality signal per shot.

Pocket 3 intrinsics: the lens is 20 mm full-frame equivalent, f/2.0, on a
1-inch CMOS sensor (13.2 mm wide). The actual focal length is about 7.3 mm.
At 3840 px width that is about 2133 px focal. Solve on the 4K master, then
scale intrinsics by 0.5 for the 1080p deliverable.

### Stage D — Game world
1. Build environments and assets (modeling, texturing, lighting) in the
   chosen world tool.
2. Design scene lighting that the real set lighting can match. Log the
   light rig: direction, color temperature, intensity. The Stage E relight
   copies these values onto the actor.
3. Animate props/characters that must interact with the actors.
4. Drive the world camera with the solved live-action camera.
5. Render or real-time-capture matching frames (camera + lighting + motion
   blur must match the plate).

### Stage E — Keying, relight, and handoff (CorridorKey 2.0 in Blender)
CorridorKey 2.0 runs inside Blender. The user keys the footage in Blender.
Its AlphaHint input can exclude tracking markers and stands without garbage
masking (section 7). Relighting happens in Blender. Layers export from
Blender for finishing in post. My side still owes these handoff requirements:
1. Deliver matched world renders. The virtual camera must match the real
   lens (focal length, sensor, distortion) and the plate (resolution,
   frame rate, motion blur).
2. Deliver camera data the post tool can use: the solved camera as a
   Blender scene and as an FBX export, plus per-frame camera transforms.
3. Grounding: render contact shadows and reflections in-world, or provide
   a shadow-catcher pass. The user integrates them in their tool.
4. Props held by actors: practical props stay with the keyed actor.
   Virtual props render in-world and align to hands. Hand tracking may be
   needed for virtual props.
5. Relight the keyed actor to match the scene. Match color temperature,
   exposure, and light direction from the logged rig and the on-set grey
   and chrome ball reference. Export layers as EXR sequences: keyed actor,
   contact shadows, reflections, and matched world renders. The user
   composites the layers in finishing.

### Stage F — Finishing
Color grade, sound, deliverable renders.

## 3. Platform Decision — Candidate Approaches

(Preliminary pros/cons. RESEARCH.md carries the sourced facts. The
recommendation is in section 6.)

### Option 1 — Blender extension (add-on)
Build an add-on on top of Blender: use/extend Blender's built-in camera
tracker, add marker automation, and keep world-building and compositing in
the same app.

Preliminary pros:
- One app covers solve, world build, animation, compositing, and render.
- Blender already has a camera solver (track points -> solve camera). An
  add-on can automate marker detection and batch it.
- The Python API (bpy) is open. Iteration is fast. It is free.
- EEVEE gives real-time preview of the game world on this hardware.
- Easy delivery to the crew as a Blender add-on.

Preliminary cons:
- Blender's built-in tracker is feature-point based. A uniform green screen
  gives it little to track. Needs marker automation. OpenCV inside the
  add-on is possible but adds packaging weight.
- Blender's solver is not SynthEyes-class for hard shots.
- Add-on packaging of native deps (OpenCV wheels) is workable but fiddly.
- 8 GB VRAM limits very heavy scenes. EEVEE is fine. Heavy Cycles is
  slower.

### Option 2 — Ground-up standalone software
A standalone app (likely Python + OpenCV) that does marker detection, PnP
solve, bundle adjustment, QC reports, and exports camera data for Blender
and/or Unreal.

Preliminary pros:
- Full control of the marker-based method (works on uniform green).
- Can be headless/batch, optimized for this exact workflow.
- Clean QC tooling (reprojection error, per-shot status).
- Export bridge to any 3D tool (FBX/JSON/USD).

Preliminary cons:
- More software to build and maintain. No free visualization layer.
- Must build glue for both Blender and Unreal ingestion.
- Reinvents what mature tools already do well (viewer, scrubbing, QC UI).

### Option 3 — Hybrid: custom solver + Blender as the world hub
A standalone marker solver (OpenCV) handles the capture side. A Blender
add-on imports the solved camera, drives the world camera, and handles
compositing/render. Unreal export path if the world ends up in UE5.

Preliminary pros:
- Best-of-both: a capture method that works on uniform green, plus a
  mature 3D hub.
- Blender stays the single place for world build, animation, comp, render.
- Solver can be upgraded without touching the world workflow.
- Keeps an Unreal exit open (FBX camera export / Live Link).

Preliminary cons:
- Two components to keep in sync (data format between solver and add-on).
- More moving parts than either single option.

### Option 4 — Off-the-shelf matchmove software
SynthEyes / Mocha / PFoT / After Effects 3D Camera Tracker / Nuke
CameraTracker for the solve, then import into Blender or Unreal.

Preliminary pros:
- Mature and accurate on hard shots. Proven matchmove quality.
- Little custom code needed for the solve itself.

Preliminary cons:
- License cost. SynthEyes and Mocha are expensive. Nuke is pricier.
- Not "our software" — less control over the marker-on-green workflow.
- Extra export/import steps between solve tool and world tool.
- User's stated goal is for the assistant to build the software.

### Option 5 — Live/on-set virtual production (alternative paradigm)
Track the camera live (IR wands / optical / SteamVR-style tracker) and
composite in Unreal in real time on set.

Preliminary pros:
- Real-time preview on set. Actors see the world. The system handles lens
  distortion and parallax live.
Preliminary cons:
- Different gear and workflow than "markers on the green screen". Needs
  tracking hardware and an on-set Unreal operator.
- Heavier setup. The post-only workflow does not need it.

## 4. Decision Criteria

1. Fit to the marker-on-green-screen capture method (the core requirement).
2. Total build effort vs. time-to-first-shot.
3. Whether the "game world" lives in Blender or Unreal Engine 5 (drives the
   export/bridge work).
4. Post-only compositing vs. live on-set preview (drives Option 5 relevance).
5. Budget for commercial tools.
6. Hardware reality: RTX 3070 8 GB, 64 GB RAM, Ryzen 5 3600X.
7. Maintainability by one person + AI assistant over the project life.

## 5. Decisions Received (2026-12-21)

1. Game world tool: **Blender-native world.** (Unreal exit stays open via
   FBX export if ever needed.)
2. Compositing model: **post-only.** No live on-set preview required.
3. Budget for commercial tools: **none — build it all custom.** Free tools
   only (OpenCV, Blender, Python).
4. Camera gear: **fixed lens, known focal length.** This removes focal
   length from the solve. The marker solve becomes far more accurate.
5. Keying host: **Blender.** CorridorKey 2.0 keys inside Blender. The solve,
   world, matched renders, and keying stay in one app.
6. Camera and footage: **DJI Osmo Pocket 3.** Film in 4K (3840×2160).
   Deliver 1080p output. Specs checked at dji.com: fixed 20 mm
   full-frame equivalent lens, f/2.0, 1-inch CMOS sensor.

7. Marker medium: printed fiducials on A4 paper, placed across the room.
   AprilTag 36H11 family, tag side 120 to 150 mm.

Still open:
8. Frame rate target and stabilization setting per shot.

Effect on the option list:
- Option 4 (off-the-shelf matchmove) drops out on budget, unless research
  finds a free tier worth using.
- Option 5 (live virtual production) drops out on workflow.
- The real decision is now: Option 1 (Blender extension), Option 2
  (ground-up standalone), or Option 3 (hybrid).

## 6. Recommendation

**Build a Blender extension with a custom OpenCV solve core.** This is the
hybrid (Option 3), delivered as one add-on. It wins because it matches all
four decisions you made.

Fit to your decisions:
1. Blender-native world: the extension lives where the world lives. No
   export bridge needed.
2. Post-only: no live tracking hardware. A post-hoc solve from footage fits.
3. Zero budget: Blender (GPL-2.0+), OpenCV (Apache-2.0), and AprilTag
   (BSD-2-Clause) are all free.
4. Fixed lens, known focal length: feed the known focal length into the
   solve. That removes the biggest unknown. The marker pose solve becomes
   more accurate.

Sourced facts that drive this recommendation (all in RESEARCH.md):
- Blender 5.3.1 is the current stable release (2026-12-08). The camera
  solver is fully scriptable through bpy.ops.clip: detect_features,
  track_markers, solve_camera, set_scale, apply_solution_scale, and
  constraint_to_fcurve. [RESEARCH.md section 1]
- CV Auto Track (GPL-3.0-or-later, v1.0.5, 2026-10-30) proves the pattern:
  a Blender extension bundles OpenCV through wheels and drives Blender's
  native solver. [section 2]
- OpenCV 5.1.0 (2026-11-06) ships ArUco and AprilTag detection, PnP pose
  solving, and sub-pixel corner refinement (cornerSubPix). [sections 5, 6]
- Extensions platform policy: add-ons must be GPL-3.0-or-later, and wheels
  may bundle their dependencies. [section 2]
- No ArUco add-on exists on extensions.blender.org yet. This project fills
  a real gap. [section 2]

Scope update (2026-12-21): post-production moves to the user's tool
(Corridor Key 2.0). The add-on keeps the solve, the camera drive, matched
world renders, and camera-data export. It drops keying and final compositing
from its scope.

Architecture:
- Solver core (Python): detect ArUco or AprilTag fiducials per frame.
  Refine corners with cornerSubPix. Solve camera pose with solvePnP using
  known intrinsics (the fixed focal length) and known marker geometry.
  Combine several markers per frame. Optionally run bundle adjustment.
  Write a QC report with reprojection error. Export camera keyframes.
- Blender add-on: import footage and run the solve. Drive the world
  camera. Bake camera motion to F-curves. Render matched world plates.
  Export the solved camera as a scene and FBX for the user's post tool.
  It can include a shadow catcher and a key preview for review only.
  Bundle OpenCV through wheels.
- License: GPL-3.0-or-later, because that is the platform requirement. The
  solver core can stay permissive if it is split out later.

Why not the pure built-in tracker (Option 1):
Blender's solver is scale-free structure-from-motion. It needs 8 or more
tracked points and real texture. A uniform green screen gives it almost
none. Fiducial pose solving with a known focal length is more direct for
this setup. Keep Blender's solver as an optional cross-check, not as the
primary path.

Why not fully standalone (Option 2):
A standalone tool must rebuild the viewer, scrubbing, keying, and render
workflow that Blender already has. The extension route reuses all of it.
The solver core stays reusable as a headless CLI later through
blender --background if batch processing becomes a need.

## 7. Marker Format Recommendation

Use printed ArUco or AprilTag fiducials on the green screen and on the
floor areas inside the green set.

Reasons:
- Machine-readable. Marker IDs disambiguate tags. Automation tracks them
  without manual point placement.
- Works on uniform green. High-contrast tags with known geometry give
  solvePnP well-defined 3D-2D correspondences. A bare green wall defeats
  natural-feature tracking.
- Cleanup is cheap. Tags are not green, so they survive the key as small
  foreground spots. CorridorKey 2.0's AlphaHint input excludes markers and
  stands without garbage masking. One rough hint frame or video per shot
  is enough.

Placement rules:
- Print tags at a known real-world size. Measure the distances between
  them. The solve then recovers true scale.
- Spread tags across depth and do not put them all on one plane.
- Keep tags in view for most frames of each shot.
- Keep actors and props from crossing in front of tags.

Dictionary choice for the prototype: OpenCV ships both ArUco dictionaries
and the AprilTag detector. AprilTag 3 is over 2x faster. Its own README
recommends the tagStandard41h12 layout. Start with AprilTag. Fall back to
ArUco DICT_4X4_50 only if detection problems appear.

## 8. Prototype Roadmap

1. Scaffold the repository: add-on folder, solver core, tests, sample data.
   Status: the solver core and tests live in `greensolve/`. The Blender
   add-on folder arrives with Phase 2.
2. Phase 0, synthetic validation. Render a test clip with a green plane,
   printed-equivalent fiducials, and a camera on a known path. Run the
   solver. Compare the recovered camera path to the ground truth.
   Status: done. The OpenCV renderer builds the test clip. All 30 frames
   solve. Position error mean 1.49 mm, max 3.88 mm. Rotation error mean
   0.018 deg, max 0.089 deg. Reprojection error mean 0.347 px. Results
   live in `greensolve/data/`.
3. Sample-footage dry run. A public clip with AprilTag 36H11 markers
   exercises the whole pipeline. Source: YouTube "From Video to Blender
   VFX: AprilTag Scaling & Tracking" (Replica 1.4.1 walkthrough). The
   clip shows a handheld shoot of a printed three-tag bar. Detection
   solves 222 of 222 frames where the bar is visible. Mean reprojection
   14 px at 640x360 with an assumed layout and unknown focal length.
   No public clip pairs a green screen with printed AprilTags.
   Phase 1 stays first.
4. Phase 1, on-set test. Print a few tags. Place them on the green set.
   Shoot a 10-second clip with the known focal length. Solve it. Check the
   camera path against the measured marker distances.
5. Phase 2, handoff check. Drive the world camera. Render one matched
   frame with a shadow-catcher pass. Check that the user can composite it
   in their post tool over the keyed plate.
6. Phase 3, polish. QC report, batch runs, and edge-cleanup helpers.

## 9. Risks and Mitigations

- Rolling shutter skews fast camera moves. The Pocket 3 uses an electronic
  rolling shutter. Mitigation: keep moves slow, or model shutter readout
  later. (General knowledge. Readout timing not measured yet.)
- Actors or props occlude tags and break per-frame detection. Mitigation:
  interpolate missing tags and refine with bundle adjustment.
- 8 GB VRAM is fine for EEVEE preview. Heavy Cycles scenes will be slower.
  Mitigation: budget scene complexity and use denoising.
- Lens distortion adds solve error. Mitigation: the fixed prime lens keeps
  it small. Apply the OpenCV distortion model if needed. Blender's own
  calibration references the same OpenCV model.
- Relighting 2D footage has hard limits. Mitigation: match grading from the
  grey card and copy light direction from the rig log. Add contact shadows.
  Test a local AI relight pass later on the RTX 3070.

## 10. Still Open

- CorridorKey 2.0: checked (https://corridorkey.com/). Decision: key in
  Blender. One app holds the solve, world, renders, and keying.
- Camera: DJI Osmo Pocket 3. Specs checked at dji.com. Fixed 20 mm
  full-frame equivalent lens, f/2.0, 1-inch CMOS.
- Footage: film 4K, deliver 1080p. Frame rate target still open.
- Pocket 3 rolling-shutter readout timing. Measure on set in Phase 1.
- Marker medium decided: A4 paper prints, placed across the room.
- Marker final tag size and physical set layout before printing.