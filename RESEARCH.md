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

---

# World-Building with AI — Local 3D Models, Blender Add-ons, and Cloud Generators

**Compiled 2026-12-22.** Sources are primary where possible (GitHub READMEs/LICENSE files, Hugging Face model cards, official product/docs pages). Items that could not be verified are marked **(unverified)**. Target hardware: Windows, RTX 3070 8 GB VRAM, Ryzen 5 3600X, 64 GB RAM. Pipeline: code-generated low-poly OSRS-style world in Blender (`world/osrs_style.py`, `world/build_tavern.py` — flat-shaded plain-colour primitives, no textures).

---

## 0. Summary and recommendation

**What to try first on this hardware:**

- **(a) Prop and building generation:** two viable routes.
  1. *Local:* **TripoSG** (MIT, image→3D shape mesh, needs ≥8 GB VRAM, `--faces` flag caps polygon count) — generate shape-only meshes from sketches/renders, then decimate and re-colour with the `osrs_style.py` palette. **TripoSR** / **Stable Fast 3D** (~6 GB, MIT / Stability community licence) also fit and are faster, but output is shape-only (TripoSR) or photo-textured (SF3D).
  2. *Cloud free/paid:* **Meshy** free plan (100 credits/month, exports GLB/FBX/OBJ/**BLEND**, plus a "Smart low-poly"/T2.5 ≤30k-face game-asset mode) and **Tripo API** ("Smart Low-poly" and "Quad Mesh" add-ons, retopology endpoints). These are the only verified services with an explicit low-poly/quad output option.
- **(b) Textures for the flat-colour style:** mostly *not needed* — the OSRS look is plain saturated colours, so generated PBR textures are usually discarded and replaced by palette materials. If a stylised texture is ever wanted, **Dream Textures** (Stable Diffusion inside Blender, GPL-3.0, active) is the local option; **extensions.blender.org "Mat2Palette Lite"** (paint low-poly models with one material + palette texture) matches the workflow directly.
- **(c) LLM-driven scene scripting:** **MCP for Blender** (ahujasid/mcp-for-blender, formerly `blender-mcp`; GPL-3.0, ~40.7k stars, actively maintained as of 2026-12-21). It exposes `execute_blender_code`, scene inspection, viewport "look", plus cloud 3D generation and CC0 asset search (Poly Haven/Poly Pizza). It works with any MCP client, so a local **Qwen3** model (Apache 2.0, tool-calling + MCP support per Qwen's own blog; Qwen3-8B fits 8 GB at 4-bit, 14B needs partial CPU offload — estimate) can drive it. Since the world is already rebuilt from Python scripts every run, the highest-value LLM use is *writing/editing the build scripts*, which needs no GPU at all.

**Bottom line:** full local pipelines (TRELLIS, TRELLIS.2, Hunyuan3D-2.1 shape+texture) exceed 8 GB (16 GB / 24 GB / 10+21+29 GB respectively), so on this machine: use TripoSG/TripoSR/SF3D locally for shapes, Meshy/Tripo free tiers for textured game-ready props, and MCP for Blender + a local Qwen3 (or cloud frontier model) for scripting. All generated meshes are far denser than OSRS style, so every asset needs decimation + flat-shading + palette re-materialing regardless of source.

---

## 1. Direction 1 — local small AI models for 3D

### TRELLIS (Microsoft) — https://github.com/microsoft/TRELLIS
- Text- or image-to-3D; outputs 3D Gaussians, radiance fields, and meshes from a unified structured-latent model (up to 2B params).
- Hardware: "An NVIDIA GPU with at least 16GB of memory is necessary"; tested on A100/A6000; **Linux only** (Windows setup via issue #3, not fully tested).
- Output/Blender path: `postprocessing_utils.to_glb()` exports a textured-mesh GLB with `simplify` (triangle-ratio) and `texture_size` options; Gaussians export as PLY.
- Licence: MIT for models and majority of code (submodules diffoctreerast, modified Flexicubes under other licences).
- **Verdict:** does not fit 8 GB (needs ≥16 GB) and is Linux-first — skip locally; strong candidate on a cloud GPU later. MIT makes fine-tuning cheap.

### TRELLIS.2 (Microsoft, Dec 2025) — https://github.com/microsoft/TRELLIS.2
- 4B-parameter image-to-3D with "O-Voxel" sparse-voxel representation; full PBR materials (base colour, roughness, metallic, opacity); handles open surfaces/non-manifold geometry.
- Hardware: "An NVIDIA GPU with at least 24GB of memory is necessary"; Linux only. Speeds on **H100**: ~3 s (512³), ~17 s (1024³), ~60 s (1536³).
- Output: textured GLB via `o_voxel.postprocess.to_glb` with `decimation_target`, `remesh`, `texture_size` — i.e. decimation is a first-class export option. Separate PBR-texturing example for existing shapes (`example_texturing.py`).
- Licence: MIT (model + code).
- **Verdict:** same story as TRELLIS — great pipeline (decimation + PBR baking built in) but 24 GB requirement rules out the 3070.

### Hunyuan3D 2.1 (Tencent, Jun 2025) — https://github.com/tencent-hunyuan/Hunyuan3D-2.1
- Fully open framework: shape model (Hunyuan3D-Shape-v2-1, 3.3B, image→shape) + texture model (Hunyuan3D-Paint-v2-1, 2B, PBR textures); weights **and training code** released.
- VRAM (stated in README): **10 GB shape, 21 GB texture, 29 GB shape+texture total**; Gradio app has a `--low_vram_mode` flag (how far it gets on 8 GB: **(unverified)**).
- Windows/macOS/Linux supported; Python 3.10 + PyTorch 2.5.1+cu124; ComfyUI node by visualbruno (https://github.com/visualbruno/ComfyUI-Hunyuan3d-2-1).
- Licence: **Tencent Hunyuan 3D 2.1 Community License** (https://github.com/tencent-hunyuan/Hunyuan3D-2.1/blob/main/LICENSE): free use while ≤1M monthly active users; **territory excludes the EU, UK and South Korea** (we are in the EU — legal review advised); outputs may not be used to improve other AI models.
- Related: Hunyuan3D-1.0 (text+image→3D), Hunyuan3D-2.0 (arXiv 2501.12202).
- **Verdict:** best open *textured* pipeline, but 10 GB shape-only already exceeds 8 GB and the licence has an EU gap. Use via cloud API (also integrated in MCP for Blender) rather than locally.

### TripoSR (Tripo AI + Stability AI, 2024) — https://github.com/VAST-AI-Research/TripoSR
- Single image → mesh in **<0.5 s on an A100**; default options take about **6 GB VRAM** per image.
- Output: mesh with vertex colours; `--bake-texture` and `--texture-resolution` for a baked texture instead.
- Licence: **MIT including pretrained models** ("source code, pretrained models, and an interactive online demo").
- **Verdict:** fits the 3070 comfortably; shape-only output suits our pipeline (decimate, flat-shade, palette-colour). Fast iteration on prop ideas.

### Stable Fast 3D (SF3D, Stability AI) — https://huggingface.co/stabilityai/stable-fast-3d
- Single image → **UV-unwrapped, textured mesh with relatively low polygon count**; <1 s; predicts roughness/metallic; includes a delighting step for game-engine use; 512×512 input.
- Licence: **Stability AI Community License** — free for research/non-commercial and commercial use under US $1M annual revenue; enterprise licence above that (https://stability.ai/license).
- VRAM: not stated on the model card; a comparison blog reports ~6 GB (https://triposr.org/blog/triposr-vs-sf3d — **secondary source**).
- **Verdict:** fits budget-wise and the "low polygon count + delighting" output is the closest open-model match to game-ready assets; but photo-style textures are still discarded for the flat-colour look.

### TripoSG (VAST/TRIPO, 2025) — https://github.com/VAST-AI-Research/TripoSG
- 1.5B rectified-flow image→3D **shape** model (SDF-based VAE, trained on 2M image-SDF pairs); scribble+prompt variant for fast prototyping.
- Hardware: "CUDA-enabled GPU with at least **8GB VRAM**" (README) — fits the 3070.
- Output: GLB mesh; `--faces 5000` caps face count directly in the CLI — useful for low-poly targets. Shape only (no texture stage in the repo).
- Licence: **MIT** (repo LICENSE file; weights on HF at VAST-AI/TripoSG — weights licence not separately verified, **(unverified)**).
- **Verdict:** the best local fit for our pipeline: MIT, 8 GB, shape-only, explicit face-count control. Primary local candidate for prop/building shapes.

### LGM (3DTopia, ECCV 2024 oral) — https://github.com/3DTopia/LGM
- "Large Multi-View Gaussian Model": multi-view images → high-resolution **3D Gaussian splats** (with mesh export in the repo). MIT licence (GitHub API licence field). 2,128 stars; last push 2024-08-20 (repo stale since 2024). VRAM requirement **(unverified)**.
- **Verdict:** splat-first output is a poor match for flat-shaded meshes; superseded by 2025 entrants. Skip.

### Zero123-style view synthesis (2023 lineage)
- Zero123/Zero123++/One-2-3-45-era single-view novel-view synthesis fed multi-view reconstructions (LRM family). Superseded by direct image-to-3D models above; I could not verify the original repo URL this session (suirzz/Zero123 returned 404) — **(unverified)**.
- **Verdict:** no action needed; the feed-forward models (TripoSR/SF3D) replaced this approach.

### Local LLMs to drive Blender
- **MCP for Blender** (ahujasid/mcp-for-blender, formerly `blender-mcp`; nearceil/BlenderMCP now 404s — renamed/moved) — https://github.com/ahujasid/mcp-for-blender:
  - Community plugin controlling Blender with **any LLM**; Blender addon runs a socket server; MCP server bridges to the client. Requirements: Blender 3.0+, Python 3.10+, `uv`; Windows supported (installer script; Smart App Control workaround documented).
  - Tools: `execute_blender_code`, `look` (viewport/camera/wireframe views), `get_scene_info`, `generate_3d` (Tripo, Hunyuan3D, Hyper3D Rodin, Meshy APIs), `generate_gaussian_world` (World Labs Atlas splats, Blender 5.3+), `search_assets`/`import_asset` (Poly Haven CC0, **Poly Pizza low-poly GLBs**, Sketchfab), plus safe-mode script validation.
  - Licence: **GPL-3.0-or-later from v2.4.0** (earlier MIT). ~40,700 stars; actively pushed (2026-12-21).
  - **Verdict:** the standard way to let an LLM script Blender; works headlessly-ish (addon socket; Blender must run). Pairs with any MCP client.
- **Qwen3** (Alibaba, Apr 2025) — https://qwenlm.github.io/blog/qwen3/: Apache 2.0; dense 0.6B–32B plus MoE 30B-A3B/235B; "strengthened the support of MCP" and tool-calling; official local-run recommendations: Ollama, LM Studio, llama.cpp.
  - On 8 GB: Qwen3-8B at 4-bit (~5–6 GB) fits; Qwen3-14B at 4-bit (~9 GB) needs partial CPU offload into the 64 GB RAM (estimate from model size, **(unverified)** measurement). Whether 8–14B tool-calling is reliable enough for multi-step Blender scripting is only backed by community reports — **(partially unverified)**.
  - **Verdict:** try `ollama run qwen3:8b` (or 14b with offload) as the MCP client model; if tool-call reliability frustrates, fall back to a cloud frontier model through the same MCP server. Llama-3.x-8B is a comparable alternative (Meta community licence — well-known, not re-verified here).

---

## 2. Direction 2 — AI-assisted modelling software exporting to Blender

### Blender add-ons
- **Dream Textures** — https://github.com/carson-katri/dream-textures: "Stable Diffusion built-in to Blender"; text-to-texture, inpainting, SD-based generation inside Blender. **GPL-3.0**, 8,310 stars, last push 2026-09-17 (active). VRAM requirement for SDXL-class models **(unverified)**; typical SDXL use implies ~8 GB+ with offloading. Not listed on extensions.blender.org (search "ai" → 29 results, no Dream Textures).
  - **Verdict:** local option if we ever want AI-painted textures; our flat-colour style makes it optional.
- **MCP for Blender** — see §1; it is also the umbrella that exposes Meshy/Tripo/Rodin/Hunyuan3D generation *inside* Blender.
- **Scenario Blender plugin** — https://github.com/scenario-labs/blender-plugin: Blender 5.0+ extension, GPL-3.0, "AI images, video, 3D and PBR materials in the viewport, plus a local MCP server for agents" (repo metadata). Cloud-service backed (Scenario subscription) — pricing **(unverified)**.
- **Mat2Palette Lite** — https://extensions.blender.org/add-ons/mat2palette-lite/ (PlayBear, 134 downloads): "Paint low-poly models with one material and a palette texture" — directly matches the OSRS palette workflow.
- **Humboldt** — could **not verify** a current repo this session (GitHub search inconclusive) — **(unverified)**. Known as a node/geometry-based procedural modelling helper; not AI-core.
- Search note: extensions.blender.org "ai" returns 29 mostly-unrelated results; the platform has **no** text-to-3D or AI-texture-generation add-on of note — the AI tooling lives on GitHub (Dream Textures, MCP for Blender) or in cloud services. Source: https://extensions.blender.org/search/?q=ai

### Cloud services with export into Blender
- **Meshy** — https://docs.meshy.ai/ (fetched 2026-12-22):
  - **Free plan: 100 credits/month, no credit card** (docs FAQ). Exports **GLB, FBX, OBJ, BLEND** (embedded textures), STL, 3MF, USDZ, DXF. Models: Meshy 7.5/7.1 (2026), 6, 6 Lite, and game-asset models **T2.5 (up to 30,000 faces)** and T2; Meshy 7.5 "can also make a low-poly version of the model in the same generation". Blender plugin documented (docs.meshy.ai webapp/plugins/blender); MCP server + CLI for agents; REST API.
  - **Verdict:** best cloud free-tier for our use — T2.5/low-poly modes + BLEND export; generate shape, decimate/flat-shade in Blender.
- **Tripo (Tripo3D)** — https://developers.tripo3d.ai/en/pricing:
  - Pay-as-you-go API: H3.1 image→3D $0.20 (no texture) / $0.30 (standard); H3.5 $0.30 / $0.40; add-ons incl. **Smart Low-poly +$0.10** and **Quad Mesh +$0.05** (H3.1), retopology $0.10–$0.40, format conversion; **P2.0** model line = "native quad topology built for games and real-time pipelines". Output formats GLB, FBX, OBJ, USDZ. MCP server + CLI; Blender logo among integrations. Consumer web-app free tier: **(unverified)**.
  - **Verdict:** the Smart Low-poly/quad-mesh/retopo endpoints are the most explicit "game-asset" API options; cheap per-asset costs.
- **Rodin / Hyper3D (Deemos)** — https://hyper3d.ai/:
  - Active (fetched 2026-12-22). Products: Rodin (image/text→3D, WorldGen), ChatAvatar; **7-Day free trial** + subscription (pricing details **(unverified)**). Official **Blender add-on** (https://docs.hyper3d.ai/en/addons/blender-addon), also Unity/Unreal/Godot/Maya/3dsMax, ComfyUI, MCP support. Style presets include **Low Poly, Flat, Voxel, Pixel Art** — stylistically the closest match to OSRS. OmniCraft includes an AI texture generator.
  - **Verdict:** worth a trial specifically for its Low-Poly/Flat style presets; no verified free tier beyond the 7-day trial.
- **CSM.ai** — csm.ai and 3d.csm.ai both failed DNS resolution on 2026-12-22; site unreachable, status/ownership change **(unverified)**. Treat as effectively gone unless a new domain is found.
- **Kaedim** — https://www.kaedim3d.com/ (fetched 2026-12-22): alive but repositioned as a **studio/enterprise 3D-production platform** ("Talk to us", ISO27001, IP isolation, revision loops). No self-serve free tier or published consumer pricing visible on the homepage — **(unverified)**; export formats not stated on the page fetched.
  - **Verdict:** skip for a small indie pipeline; it is now a B2B service.

### Scene-level generators with usable code
- **Holodeck** (AI2) — https://github.com/allenai/Holodeck (CVPR 2024): language-guided generation of 3D **indoor embodied-AI environments** on AI2-THOR. Requires macOS/Ubuntu, an **OpenAI API key** (pins gpt-4o-2024-05-13), conda env; scenes are JSON loaded into **Unity via AI2-THOR**, not directly into Blender; assets via the objathor downloader. Licence **(unverified)**.
  - **Verdict:** excellent for indoor room layouts; for an outdoor OSRS village it is mostly an idea source (its LLM→layout solver pattern is reusable), not a Blender asset pipeline.
- **ProcTHOR** (AI2, NeurIPS 2022 Outstanding Paper) — https://github.com/allenai/procTHOR: `pip install procthor`; procedurally generates interactive houses compatible with AI2-THOR. No Blender export; same Unity/AI2-THOR constraint.
  - **Verdict:** same as Holodeck — layout inspiration, not direct pipeline.
- **HunyuanWorld-1.0** (Tencent, Jul 2025) — https://github.com/Tencent-Hunyuan/HunyuanWorld-1.0: open-source text/image→**explorable 3D world**: panoramic world proxy → semantically layered mesh decomposition with **mesh export** (Draco) and disentangled foreground objects. **1.0-lite quantised version runs on consumer GPUs "such as 4090"** (Aug 2025 news item); fp8 quantisation/cache flags documented. Successors: WorldMirror (video/multi-view→world), WorldPlay (real-time), **HY-World-2.0** (Apr 2026). Licence **(unverified)**; 8 GB feasibility of the lite version **(unverified)**.
  - **Verdict:** the most promising open *scene-scale* generator; outputs are photoreal-ish layered meshes, so treat as blockout/reference for village composition, then rebuild in `osrs_style.py` primitives.

---

## 3. Claims that could NOT be verified

1. Tripo consumer web-app free-tier credits/limits (only API pricing verified).
2. Hyper3D/Rodin subscription prices and free-tier specifics beyond the "7-Day Trial" link.
3. Meshy: how many credits each generation costs (free 100 credits/month verified; per-generation credit cost not verified — pricing page is Cloudflare-blocked).
4. Dream Textures VRAM requirement (SDXL-class inference on an 8 GB card).
5. LGM VRAM requirement and current maintenance status beyond "last push 2024-08".
6. Zero123 original repo URL/status (suirzz/Zero123 404 this session).
7. CSM.ai current status/owner (DNS dead for csm.ai and 3d.csm.ai).
8. Kaedim export formats and any remaining self-serve pricing.
9. Humboldt — no current repo/add-on page confirmed this session.
10. Holodeck and ProcTHOR licences; HunyuanWorld-1.0 licence and its VRAM on 8 GB.
11. Hunyuan3D-2.1 `--low_vram_mode` actual behaviour on 8 GB; whether the EU-territory gap of its Community License also affects the separately-licensed code (code-vs-weights split not fully parsed).
12. Reliability of local Qwen3-8B/14B (or Llama-8B) tool-calling for multi-step Blender scripting — community reports only.
13. SF3D VRAM (only a secondary comparison blog states ~6 GB; model card silent).
14. TripoSG weights licence on Hugging Face (repo code is MIT; weights card not checked).
15. Actual polygon counts/quality of generated meshes vs OSRS chunkiness (no headless generation run was performed this session).