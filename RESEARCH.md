# Film Project Research — Camera Tracking / Matchmove for a Green-Screen Short into a Real-Time 3D World

**Compiled 2026-12-21.** Sources are primary where possible (vendor docs, GitHub source/API, first-party forums, official download listings). Secondary sources are labelled. Items that could not be verified are marked **(unverified)**. Time-sensitive facts carry a version + date.

Project context (given, not researched): short film, actors in front of a green screen holding practical props, composited into a fictional real-time 3D "game world"; live-action camera motion captured via markers on/around the set → camera solve/matchmove → animate assets in that world. Target machine: Windows PC, Ryzen 5 3600X, 64 GB RAM, RTX 3070 8 GB. A custom program will be written.

---

## 1. Blender built-in camera tracking, current versions/LTS, and bpy automation operators

**Current versions (primary: download.blender.org release listings + blender.org/download):**
- **4.5 LTS — released 2025-07-15**, supported until **July 2027**; point releases through 4.5.10 (2026-05-19). Source: https://download.blender.org/release/Blender4.5/ (file dates 15-Jul-2025) and press release.
- **5.0 — 2025-11-18.** **5.1 — 2026-03-17** (VFX Ref Platform; Python 3.13).
- **5.2 LTS — 2026-07-14**, first 5.x LTS, supported until **July 2028**.
- **5.3.0 — 2026-11-10; 5.3.1 — 2026-12-08.** As of 2026-12-21 the **current stable is 5.3.1** (blender.org/download headline: "Blender 5.3.1 … support for DLSS denoising, Gaussian Splatting …"). 5.3 headliner: native 3D Gaussian Splats (PLY/SPZ import, EEVEE/Cycles). Source: https://download.blender.org/release/ and https://www.blender.org/download/.

**Built-in camera tracking (primary: Blender 5.3 manual, docs.blender.org):**
- Blender ships a full camera/object tracking workflow in the **Movie Clip Editor "Tracking" workspace**: https://docs.blender.org/manual/en/latest/movie_clip/tracking/index.html
- **Camera Solver** works in three steps: (1) 2D track features, (2) set intrinsics (focal length / lens distortion), (3) solve camera orientation. Source: https://docs.blender.org/manual/en/latest/movie_clip/tracking/clip/toolbar/solve.html
- **Camera Solver constraint** (used to drive a real camera from a solved clip) requires **≥ 8 tracked markers**; the **"Constraint to F-Curve"** action replaces the constraint with baked keyframes. Source: https://docs.blender.org/manual/en/latest/animation/constraints/motion_tracking/camera_solver.html
- Additional solvers/tools documented: **Tripod solver**, **Plane track** (solve markers on a single plane), **2D Stabilization** (compensate handheld motion). Source: manual tracking section (indices above).
- Lens/distortion calibration in the manual explicitly references the **OpenCV grid calibration tool** and states "OpenCV is using the same distortion model." Source: manual tracking/lens calibration section.
- blender.org marketing confirms: "Blender includes production ready camera and object tracking. Allowing you to import raw footage, track the footage, mask areas …" Source: https://www.blender.org/

**bpy automation operators (primary: Blender Python API, docs.blender.org/api/current/bpy.ops.clip.html):** the `bpy.ops.clip` namespace exposes the tracking pipeline for scripting, including:
`clip.detect_features`, `clip.track_markers`, `clip.track_to_empty`, `clip.solve_camera`, `clip.set_scale`, `clip.apply_solution_scale`, `clip.clear_solution`, `clip.setup_tracking_scene`, `clip.tracking_object_new`, `clip.new_image_from_plane_marker`, `clip.set_plane`, `clip.set_origin`, `clip.add_marker`, `clip.add_marker_at_click`, `clip.refine_markers`, `clip.stabilize_2d_add`, `clip.bundles_to_mesh`, `clip.constraint_to_fcurve`, `clip.set_solver_keyframe`.
This means the entire solve can be driven from Python (custom software can call `bpy.ops.clip.*` to automate tracking + solve + bake).

---

## 2. Blender add-ons / extensions for matchmove, ArUco, and VFX pipeline

**Extensions platform (primary: extensions.blender.org, fetched 2026-12-21):**
- Search **"aruco" → 0 results**; search **"tracking" → 32 results**. Source: https://extensions.blender.org/search/?q=aruco and https://extensions.blender.org/search/?q=tracking

**Most relevant add-on found — CV Auto Track (primary: https://extensions.blender.org/add-ons/cv-autotrack/):**
- Author **K_Naoki**; **"Fast OpenCV auto tracking with solve refinement."**
- **License: GPL-3.0-or-later.** The page explicitly notes *"CV Auto Track is GPL-3.0-or-later. OpenCV is Apache-2.0 licensed."*
- **Version 1.0.5 (2026-10-30)**, first published **2026-08-03**; **1,832 downloads**; requires **Blender 4.2 LTS+**; Windows/macOS/Linux; source **https://github.com/kuru73/CV_Auto_Track**.
- Method: uses **OpenCV** feature detection (**Shi-Tomasi default; experimental SIFT/ORB/FAST**) plus **Lucas-Kanade optical flow**, then feeds Blender's built-in camera solver.
- **Bundles OpenCV** so no external install is needed — Windows zip is **38.3 MB** (the size includes OpenCV). Linux/macOS zips are smaller and expect a system OpenCV.
- This is direct proof that a Blender extension can ship OpenCV via wheels and drive Blender's native solver — the exact pattern your custom tool would use.

**Other tracking/matchmove add-ons listed under "tracking" (primary: extensions.blender.org search):**
- **PCamSolver** (K_Naoki) — "Pseudo 3D camera and object solving from 2D movie clip tracks."
- **Clip Tools** (K_Naoki), **PinSolver** (K_Naoki) — interactive camera alignment.
- **AutoTrack** (Siemen-Lens, ~17K) — "Automatic 3D Tracking and Solving."
- **Auto-tracking** (mcd1992, ~23K) — automates VFX motion-tracking steps.
- **Witness Solver** (K_Naoki) — "Multi-View Point and Rigid Body Tracking."
- **Tracker to Nuke** (K_Naoki) — exports clip tracks to Nuke's Tracker node.
- **Find Bad Tracks**, **Auto Track Weights** (K_Naoki) — QC/weighting helpers.

**No ArUco-specific extension is on the platform** ("aruco" = 0 results). ArUco-in-Blender exists only as small GitHub projects (see §6).

**Licensing + dependency rules (primary: Blender manual, docs.blender.org):**
- **Extensions license policy** (https://docs.blender.org/manual/en/latest/advanced/extensions/licenses.html): add-ons must be **GPL v3.0 or later**; add-on assets must be **CC0**; asset libraries **CC0**; themes recommended GPL but any GPL-compatible license is supported.
- **Python wheels** (https://docs.blender.org/manual/en/latest/advanced/extensions/python_wheels.html): extensions may bundle unmodified wheels **including their dependencies** (example bundles `pillow` for Python 3.13), extracted into the extension's own site-packages; per-platform builds supported via `--split-platforms`. This is the sanctioned way to ship OpenCV/numpy.
- **Whether numpy is bundled with Blender itself: (unverified)** — not confirmed in the manual during this session; CV Auto Track bundles OpenCV rather than relying on a Blender-shipped numeric stack.

---

## 3. Unreal Engine options (FBX camera import, Live Link / Virtual Camera, plugins, green-screen)

**Versions (primary: forums.unrealengine.com search.json post timestamps):**
- **5.6 — 2025-06-03.** **5.7 — 2025-11-12** (hotfixes 5.7.2 2026-01-21, 5.7.3 2026-02-10, 5.7.4 2026-03-10). **5.8 — 2026-06-17** (hotfixes 5.8.1 2026-07-28, 5.8.2 2026-08-25, 5.8.3 2026-09-22, 5.8.4 2026-10-20). **5.9 stable — 2026-12-10** (5.9 Preview 2 was 2026-11-09). **UE6 announced 2026-05-24.** Source: https://forums.unrealengine.com/search.json?q=… (release topics 2673913, 2729274, 2880274).

**FBX camera import (primary: Epic forums, user workflows):**
- Cameras can be imported from FBX **into a Level Sequence via the FBX Import dialog**; **"Import Uniform Scale"** and **"Convert Scene Unit"** options matter for DCC scale interoperability. Source: forum topic 2554548 (2025-04-30).
- Documented Maya→UE5 path: key camera in Maya → bake keys → export FBX with animation → in UE5 Sequencer click "create new camera" → select camera actor → right-click → Import FBX. Source: forum topic 1638560 (2024-01-24).
- Caveat reported: imported FBX camera keyframes can land but not drive the intended CineCamera rig without correct camera binding (forum topic 2608088, 2025-07-17).

**Live Link / Virtual Camera / related plugins (primary: Epic forums):**
- **Virtual Camera plugin** provides a **VCam actor** driven over **Live Link**; an iOS **VCam app** exists; a **Live Link FreeD** plugin drives PTZ/FreeD cameras. Source: forum topics 2057453, 2660566.
- **Camera Calibration plugin** (separate, must be enabled) handles lens files / nodal offset; works with OptiTrack Cinepuck-style calibration. Source: forum topics 2476950, 2222858.
- **Live Link XR** can take **SteamVR devices as a source**; users attach a **Vive tracker to a camera** so the Unreal virtual camera follows it. Source: forum topics 687005, 2222858. Sony **mocopi** also streams via Live Link.
- **Composure was rewritten in 5.7** ("New Composure plugin (5.7.4, not Legacy)"); **5.8** adds a new Composure system with **Composite Actor, Layers, and Passes** for studio chroma-key compositing. Source: forum topics 2705117, 2872732.
- **Pixel Streaming 2** is available. Source: forum topic 2617516.

**Green-screen workflow in Unreal (primary: Epic forums / community tutorials):**
- Standard technique: film against a green screen and **chroma key directly in Unreal via Composure**. A widely-referenced tutorial (Zona Filmmaker) demonstrates UE5 Composure + green screen + chroma key. Source: forum topics 2752837 / 2752826.
- **Composure 5.7 chroma key** is reported better than the old one but with **fewer edge-fix controls** (no obvious alpha erosion/edge fix); users report **ghosting on key edges when motion occurs**. Source: forum topics 2705117, 2723696.
- **Official Epic documentation pages (dev.epicgames.com) are JavaScript-rendered** and returned only a shell ("Table of Contents") to the fetcher, so exact doc-section names for Live Link / Composure / Virtual Camera / FBX import could not be extracted this session — **(unverified via official docs; verified via Epic forums)**.

---

## 4. Dedicated matchmove software

**SynthEyes (primary: https://borisfx.com/products/syntheyes/):**
- Now a **Boris FX** product. Tagline: **"SynthEyes 2027 — Precision Matchmoving. Now AI-Native."**
- Sold as an **annual subscription** (store link `product=syntheyes&host=standalone&purchase-options=new-annual-subscription`); free trial available.
- **Exact price: (unverified)** — the store is JS-rendered. **Export formats: (unverified)** this session (SynthEyes is generally known to export FBX and many DCC camera formats, but not confirmed from a fetched primary source).

**Mocha Pro (primary: https://borisfx.com/products/mocha-pro/):**
- Boris FX. Tagline: **"Mocha Pro 2026.5 — The Best Planar Tracker. Period."** Planar tracking + AI-refined roto.
- Sold as an **annual subscription** (store link `product=mocha-pro&host=adobe&purchase-options=new-annual-subscription`); free trial available.
- **Exact price: (unverified)** (JS store).

**PFTrack (note: the question's "PFoT" is ambiguous — assumed to mean PFTrack):**
- PFTrack is a **The Foundry** product (planar/matchmove). **Vendor status, price, and export formats: (unverified)** — thefoundry.co.uk fetch failed this session.

**Adobe After Effects 3D Camera Tracker:**
- Built into After Effects. **How camera data leaves AE (export path) and any pricing specifics: (unverified)** — Adobe help pages were not fetched this session.

**Nuke CameraTracker:**
- The Foundry Nuke node for camera solving. **Licensing/price and export formats: (unverified)** this session.

**Newer 2024–2026 tools (primary where noted):**
- **SynthEyes 2027** (AI-native, Boris FX) and **Mocha Pro 2026.5** (AI roto) are the current releases (borisfx.com). Other 2024–2026 entrants: **(unverified)** — search engine returned mostly irrelevant results during this session.

---

## 5. ArUco/AprilTag vs natural-feature tracking; green screen; accuracy; shutter/distortion

**OpenCV ArUco (primary: GitHub source at tag 4.12.0 + releases API):**
- OpenCV releases: **4.12.0 — 2025-07-02; 5.0.0 — 2026-06-06; 5.1.0 — 2026-11-06** (api.github.com/repos/opencv/opencv/releases). License **Apache-2.0** (raw.githubusercontent.com/opencv/opencv/4.x/LICENSE).
- **As of OpenCV 4.12, ArUco lives under `modules/objdetect`** (headers `aruco_detector.hpp`, `aruco_dictionary.hpp`, `charuco_detector.hpp`; the **AprilTag detector is built in** under `modules/objdetect/src/aruco/apriltag/`). Source: api.github.com tree for tag 4.12.0.
- API: `ArucoDetector` class; `getPredefinedDictionary(...)` defaults to **DICT_4X4_50**; `detectMarkers(...)` returns corners (Nx4, clockwise) + ids; `estimatePoseSingleMarkers` / `estimatePoseBoard` available. Source: modules/objdetect/include/opencv2/objdetect/aruco_detector.hpp and aruco_dictionary.hpp (raw, tag 4.12.0).
- `cv2.solvePnP` (modules/calib3d/include/opencv2/calib3d.hpp): "Finds an object pose … from 3D-2D point correspondences"; **P3P/AP3P need 4 points**, **IPPE requires coplanar points**, **IPPE_SQUARE is for marker pose (4 points)**, default flag **SOLVEPNP_ITERATIVE**.
- **Sub-pixel accuracy:** `cornerSubPix` (in **imgproc.hpp** as of 4.12) "Refines the corner locations … finds the **sub-pixel accurate** location of corners or radial saddle points … as described in forstner1987." This is the standard refinement step for marker corners.

**AprilTag (primary: api.github.com/repos/AprilRobotics/apriltag + README):**
- Repo **AprilRobotics/apriltag**, language **C**, **2,672 stars / 700 forks**, homepage april.eecs.umich.edu/software/apriltag.
- **License: BSD 2-Clause** (Regents of the University of Michigan, 2013–2016) — permissive.
- **AprilTag 3**: faster (>2×) detector, improved detection on small tags, flexible tag layouts, and **pose estimation**. README recommends the **tagStandard41h12** layout and documents an **OpenCV integration** path.

**Why a uniform green screen breaks feature solves (analysis grounded in the docs above):**
- Feature-based solving (detect corners → match → PnP) needs **texture**. A uniform green wall provides almost no gradient, so `detectFeatures`/corner detectors find few or unreliable points, and PnP becomes ill-conditioned or fails. **Fiducials (ArUco/AprilTag) solve this** by presenting high-contrast, known-geometry markers whose 3D corners are known exactly, so `estimatePose*`/`solvePnP` has well-defined correspondences. (Grounded in detectMarkers/solvePnP/cornerSubPix docs; the "uniform green ⇒ few features" conclusion is the standard inference.)

**Marker placement practice (general guidance; specific numbers partly general knowledge):**
- Place markers on/around the set with a **known physical size**, distributed across the depth range and not all coplanar, so the solve is well-conditioned; keep them in view across the shot; use enough markers (Blender's Camera Solver wants **≥ 8 tracked markers**). ArUco/AprilTag IDs disambiguate markers and allow per-marker pose.

**Rolling shutter / lens distortion:**
- Blender's manual lens-calibration section references the **OpenCV distortion model** ("OpenCV is using the same distortion model"), i.e. radial/tangential coefficients. Source: manual tracking/lens section.
- OpenCV's pinhole/calibration model assumes a **global shutter**; **rolling shutter** (row-by-row readout causing skew on fast motion) is a sensor effect not modelled by standard `solvePnP` — **(rolling-shutter-specific OpenCV citation: unverified this session; general knowledge / Wikipedia)**.

---

## 6. Feasibility of building from scratch (OpenCV Python per-frame PnP; GitHub quality; Blender-Python solve; licensing)

**OpenCV Python per-frame PnP: feasible.**
- Pipeline: `cv2.aruco.detectMarkers` → `cv2.aruco.estimatePoseSingleMarkers` (or `cv2.solvePnP` on refined corners) per frame → accumulate camera poses → export. All functions verified present in OpenCV 4.12 source (§5). Apache-2.0 licence permits proprietary use.

**GitHub projects (primary: api.github.com search):**
- Search **"aruco camera pose opencv" → 43 repos**. Top result: **RaedShabbir/3DPositionalTracking** — "3D positional tracking of aruco markers with camera pose estimation. C++ and OpenCV." Also a multi-camera Python project (MC-AWPF). Quality of most is hobby/research grade; none is a maintained matchmove product.
- Search **"blender aruco" → only 9 repos**, e.g. **BenattiFelipe/ArucoBlender** and **tardigraderesearch/posebridge** (topics: animation, aruco, blender, computer-vision, opencv, pose-estimation, **unreal-engine**; license "Other/NOASSERTION"). This confirms a small but real ecosystem and that ArUco→Blender/Unreal pipelines exist.
- **CV Auto Track (§2)** is the strongest proof-of-feasibility: OpenCV feature/flow tracking + Blender's solver, GPL-3.0, actively released (v1.0.5, 2026-10-30).

**Blender-Python solve: feasible.**
- `bpy.ops.clip.solve_camera`, `clip.track_markers`, `clip.detect_features`, `clip.set_scale`, `clip.apply_solution_scale`, `clip.constraint_to_fcurve` are all scriptable (§1). Custom software can either drive Blender's solver via bpy, or do its own OpenCV PnP and write camera keyframes via bpy.

**Licensing implications (primary sources):**
- **Blender: GPL** (manual "About Free Software and the GPL", https://docs.blender.org/manual/en/latest/getting_started/about/license.html). Blender itself is GPL-2.0+; an **add-on distributed through extensions.blender.org must be GPLv3+** (§2).
- **OpenCV: Apache-2.0** (§5) — permissive; can be used in proprietary code.
- **AprilTag: BSD 2-Clause** (§5) — permissive.
- **Net effect:** a custom solver built on OpenCV + AprilTag can be licensed however you choose. Only code you ship *as a Blender add-on on the extensions platform* must be GPLv3+. Driving Blender as a separate process (subprocess/remote) avoids the add-on GPL obligation for your tooling.

---

## 7. Alternative capture methods (brief)

- **OptiTrack optical mocap:** optical camera system tracking reflective markers. **Pricing/systems: (unverified)** — optitrack.com returned a 429 challenge this session. Needs multiple IR cameras + calibrated volume + markers; typically higher cost and setup than marker-from-footage.
- **IR LED wands / SteamVR trackers:** HTC Vive trackers / Valve Index trackers can be attached to a camera or prop; **SteamVR 2.0 trackers** stream poses. **Price: (unverified)** (search returned mostly irrelevant results). Requires base stations + per-tracker power/charging.
- **Staged / VR-tracker camera:** a documented approach attaches a **Vive tracker to the camera** so the Unreal virtual camera follows it; **Live Link XR** can consume SteamVR devices as a source (Epic forums topics 687005, 2222858). This gives real-time camera motion without a post-hoc solve, but needs the tracker hardware and a live link into the engine.
- **Versus marker-from-footage:** marker-from-footage needs only **printed markers + a camera** (cheapest, post-hoc); optical mocap and VR trackers need dedicated hardware/calibration and give live or higher-fidelity motion at higher cost. (Cost ordering is general knowledge; specific prices unverified.)

---

## 8. Compositing the actor into the game world (brief)

**Blender (primary: manual, docs.blender.org):**
- **Chroma Key node**: https://docs.blender.org/manual/en/latest/compositing/types/keying/chroma_key.html ; the **Keying** category also includes **Color Key, Distance Key, Difference Key, Luminance Key, Keying Screen, Color Spill** (https://docs.blender.org/manual/en/latest/compositing/types/keying/index.html). These are the standard green-screen keying tools.
- **Shadow catcher:** Blender has an object-level **Shadow Catcher** flag (renders only received shadows onto a surface). **Exact manual page not located this session — (unverified)** for the precise URL, but the feature exists for grounding actors.

**Unreal (primary: Epic forums):**
- **Composure** is the in-engine compositing tool for keying live/plate footage over 3D: **5.7** rewrote Composure (new chroma key, fewer edge controls); **5.8** adds **Composite Actor / Layers / Passes** for studio chroma-key workflows (forum topics 2705117, 2723696, 2872732). Known issue: edge **ghosting on motion** (topic 2723696).

---

## Platform fact sheet

Sourced facts only. "(unverified)" = could not confirm from a primary source this session.

| Platform / approach | Capability | Platform | Cost / license | Export / interop formats | Maturity (as of 2026-12-21) |
|---|---|---|---|---|---|
| **Blender (built-in tracking)** | Camera + object tracking, camera solve, tripod/plane solvers, 2D stabilization; scriptable via `bpy.ops.clip` | Win/mac/Linux | Free, GPL-2.0+ | FBX/OBJ/etc. (DCC-native); camera baked to F-curves | Mature; **5.3.1 stable (2026-12-08)**, 5.2 LTS (2026-07-14), 4.5 LTS (2025-07-15) |
| **CV Auto Track (add-on)** | OpenCV auto-tracking + solve refinement feeding Blender solver | Blender 4.2 LTS+ | Free, GPL-3.0-or-later | Drives Blender camera solve | v1.0.5 (2026-10-30), 1,832 downloads |
| **Other Blender tracking add-ons** | PCamSolver, PinSolver, Clip Tools, AutoTrack, Auto-tracking, Witness Solver, Tracker-to-Nuke | Blender | Free (extensions platform requires GPLv3+) | Varies; Tracker-to-Nuke → Nuke | 32 results under "tracking"; no ArUco add-on |
| **OpenCV (ArUco/AprilTag)** | Marker detection + pose (PnP), sub-pixel corner refinement (cornerSubPix) | Cross-platform library | **Apache-2.0** | Python/C++ APIs; camera poses as rvec/tvec | **5.1.0 (2026-11-06)**; ArUco under `objdetect` since 4.12 (2025-07-02) |
| **AprilTag library** | Fiducial detection + pose, AprilTag 3 (>2× faster) | C library (cross-platform) | **BSD 2-Clause** | C; OpenCV integration documented | Active (pushed 2026-12-13); 2,672 stars |
| **Unreal Engine** | Real-time 3D world; FBX camera import; Live Link / Virtual Camera / Composure | Win (target: RTX 3070) | Proprietary (Epic) | FBX import; Live Link; Composure | **5.9 (2026-12-10)**; UE6 announced 2026-05-24 |
| **Unreal Composure** | In-engine chroma key / compositing of plate over 3D | Unreal 5.7+ | Bundled with Unreal | Composite Actor/Layers/Passes (5.8) | Rewritten 5.7; 5.8 new system; edge-ghosting issue reported |
| **SynthEyes (Boris FX)** | Production 3D tracking / camera solving, "AI-Native" | Win/mac | Annual subscription; price **(unverified)** | Export formats **(unverified)** | **SynthEyes 2027** |
| **Mocha Pro (Boris FX)** | Planar tracking + AI roto | Win/mac (host plugins) | Annual subscription; price **(unverified)** | Export formats **(unverified)** | **Mocha Pro 2026.5** |
| **PFTrack (The Foundry)** | Planar/matchmove solving | Win/mac/Linux | **(unverified)** | **(unverified)** | "PFoT" assumed = PFTrack; status **(unverified)** |
| **AE 3D Camera Tracker** | Built-in AE camera solve | Win/mac (After Effects) | Adobe subscription; price **(unverified)** | Camera-data export path **(unverified)** | Built into AE |
| **Nuke CameraTracker** | Camera solving node | Win/mac/Linux | The Foundry licensing; price **(unverified)** | Export formats **(unverified)** | Nuke node |
| **OptiTrack** | Optical mocap (reflective markers) | Dedicated hardware | Price/systems **(unverified)** | Live poses to engine | Mature optical mocap |
| **Vive/SteamVR trackers** | IR tracker poses (attach to camera/prop) | VR hardware + base stations | Price **(unverified)** | Live Link XR / SteamVR source | Used to drive Unreal virtual camera |

---

### Open questions / unverified items
- Exact prices for SynthEyes, Mocha Pro, PFTrack, Nuke, OptiTrack, Vive/Index trackers (vendor stores are JS-rendered or blocked).
- Export-format lists for SynthEyes, Mocha Pro, PFTrack, Nuke CameraTracker, AE 3D Camera Tracker.
- Official Epic documentation section names (dev.epicgames.com is JS-rendered; facts verified via Epic forums instead).
- Whether numpy is bundled with Blender itself.
- Rolling-shutter-specific OpenCV citation (general/Wikipedia only).
- Exact Blender "Shadow Catcher" manual page URL.
- Meaning of "PFoT" in the original question (assumed PFTrack).