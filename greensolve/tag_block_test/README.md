# Tag block test: real cubes in the hands become heaps of gold

Record of the test of 2026-12-29 on our own footage: `9.mov` (143 frames) and
`10.mov` (131 frames) in `greensolve/data/real_test_footage/` (gitignored, 4K,
50 fps, Pocket 3). The actor holds a green and a black and white tag block and
turns while the camera goes around. The method works. It is not in Film Kit.

## Result

| Part | Clip 9 | Clip 10 |
| --- | --- | --- |
| Key | clean, both cubes removed | clean, white cube stays in some late frames and is cut out with its outline |
| White cube followed | all frames, two runs merged | all frames, automatic |
| Green cube followed | needed corners marked by hand in 6 frames, frames 0-7 and 63-77 bridged | all frames, automatic |
| Distance to tags that could be read, 4K px (median) | 2.5 white, 3.1 green | 3.4 white, 1.8 green |
| Camera, median error at 1920 | 1.4 px | 1.1 px |

The cubes are 200 px wide or more in 4K.

## What we learned

- Reading tags alone is not enough: motion blur and the thumb leave a tag
  readable in only a part of the frames. Matching the whole printed pattern
  from frame to frame follows the cube through the rest.
- A cube of which only one side is clearly seen can be tilted the wrong way.
  This, and the green cube in yellow light, is where a person has to help.
- Both cubes carry the same tags 100-105. They are told apart by colour, which
  failed in yellow light. Print the second block with other tag numbers.
- Leave the cubes out of the rough mask: then CorridorKey removes them.
- Film Kit alone stops on these clips. The dark tape crosses are nearly as
  dark as the shadows (18 and 4 found, 8 needed at all times), and an actor
  cut off by the picture edge is lost. White or black tape helps.
- Feet are never in the picture, so floor and scale come from the cube size
  (65 mm) and an assumed camera height of 1.30 m.
- The camera solve takes any mark on the cloth, not only crosses, and starts
  from the cubes. The size of the room is a guess (curtain about 2.2 m away).
- Film Kit's spill removal turns teal prints blue. 08 limits it to the edges.

## Steps

Test code: clip 9 marks, frame ranges and names are written into it. WORK is
any folder for intermediate files, F is `greensolve/data/real_test_footage`.

| Script | Runs in | Arguments |
| --- | --- | --- |
| 00_read_movie | Python | WORK clip |
| 01_follow_cube | Python | clip WORK green or white |
| 02_follow_cube_marked | Python | the same, with the marks of clip 9 |
| 03_merge_clip9 | Python | WORK, needs w3, w6 and g6.json (runs of 01 and 02) |
| 04_follow_cloth | Python | WORK clip |
| 05_solve_camera | Python | WORK clip 0 1 _0_1 |
| 06_rough_masks | Python | WORK clip F, after Film Kit step 1 |
| 07_key_clip | Blender | movie, shot folder |
| 08_clean_key | Blender | shot folder |
| 09_split_layers | Python | WORK clip F |
| 10_build_gold | Blender | shot folder, x, y, turn, hour, frames or all, output, size in % |

10 saves `gold_test.blend` in the shot folder. It links the village and does
not change it. Set OMP_NUM_THREADS=1 for 01 and 02, they are far slower
without.
