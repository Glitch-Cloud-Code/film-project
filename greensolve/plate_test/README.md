# Plate test: actor from green screen into the village, without AprilTags

Record of the first test. For new shots use the Film Kit panel, which does all
of this: `greensolve/blender_addon/FILMKIT.md`.

Tested 2026-12-28 on "Matchmove Test Wide" from
https://www.hollywoodcamerawork.com/green-screen-plates.html (215 frames,
1080p, 30 fps). The clip and all outputs live in
`greensolve/data/external/hcw_mmtest_wide/`, which git ignores: the licence
forbids hosting the clip. Credit Hollywood Camera Work when showing it.

## Result

- Blender's tracker, seeded on the tape crosses, solved 215 of 215 frames at
  0.17 px average error with 39 crosses.
- The front foot stays within about 1 cm on the solved floor.
- CorridorKey removes crosses on open green even without a hint. Without one,
  faint traces stay next to the actor, and lamps and stands stay. A rough
  Alpha Hint for every frame removes all of it.

## Steps

The scripts are test code: frame count (215), size (1920x1080), floor cross
names and the village spot are written into them. Set these for another clip.

| Script | Runs in | Arguments |
| --- | --- | --- |
| 01_prepare_plate | Python | clip folder, folder for the preview sheet |
| 02_rough_masks | Python | clip folder |
| 03_boost_contrast | Python | clip folder, preview image |
| 04_find_crosses | Python | clip folder, preview image |
| 05_solve_camera | Blender | clip folder, `blender` (`blobs` is a cross-check only: its first two passes are valid, its clean-up is not) |
| 06_align_floor | Python | clip folder |
| 07_key_plate | Blender | frames folder, hint folder or `none`, output folder, time limit in s |
| 08_convert_actor | Blender | clip folder, shard, shard count |
| 09_build_scene | Blender | clip folder |
| 10_render_scene | Blender, on `actor_test_scene.blend` | clip folder, first frame, last frame |
| 11_encode_video | Blender | clip folder |

Blender scripts run with `--background --python SCRIPT -- ARGUMENTS`. The scene
links the village read-only as a background set and never saves it.

## Traps

- Export k1, k2 and k3 of the lens. Without k3 the frame edges are off by up to
  tens of pixels.
- Blender's own feature detection fails on low-contrast crosses. Boost the
  contrast and place the trackers on the crosses.
- Scale here assumes an actor height of 1.75 m, because the clip has no measured
  length. On our set, measure the floor square.
