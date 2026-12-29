# Shot batch: our own footage prepared for placing in the village

Scripts that turned the clips of 2026-12-29 (`greensolve/data/real_test_footage/N.mov`,
4K, 50 fps, Pocket 3) into one Blender file each, `shot_N/shot_N.blend`. The
user then places the shot (empty `FK_Spot`), and only then it is rendered.
Clips 3, 9 and 10 were made earlier: greensolve/tag_block_test/README.md.
Clips 2, 4, 17, 19 and 21 are not used (dropped by the user). Clips 17 and 21 were tracked, keyed and built, but are not rendered.

Test code, not a product: heights, frame ranges and hand marks belong to these
clips. S is a folder for intermediate files, F the footage folder; every script
takes them first. Nothing here changes the village file, shots link it.

## Steps

| Step | Tripod clips (1, 2, 4-6, 12-23) | Handheld clips (7, 8, 11, 24-27) |
| --- | --- | --- |
| 1 Frames and rough mask | `prep_still.py`, second pass `fixmask.py` | `prep_hand.py`, clean-up `post.py` |
| 2 Key (CorridorKey, 0.8 s a frame) | `keyq.sh` runs `key.py` in Blender for every clip named in S/q | the same |
| 3 Camera | level camera, assumed height | `marks.py`, then `cam.py` |
| 4 Cubes | `fk_cubes.py` (Film Kit's tracker), gaps: `whitefind.py`, `bridge.py`, `hand2.py` | the same |
| 5 Placing | `place.py` | `hplace.py` (stand or lie) |
| 6 Paper cube out, fingers in front | `layers.py` | the same |
| 7 Blender file | `build.py`, with `cubeswap.py` and `horadric.py` for the ornate cubes | the same |

`sheet.py` and `over.py` draw overviews with the followed cubes. `buildq.sh` and
`cubeq.sh` run steps 5 to 7 as clips get keyed. `marks/` holds the hand marks.

`camfix.py` smooths single jolts out of a camera path. `keylook.py` and
`stills.py` show the film, the key and the test pictures side by side.

## Leftovers in the key

Run on `clean/` and look at the preview before adding `write`; the originals go
to S. `crosses2.py` (tape crosses, tripod clips), `ghost2.py` (shadow on the
cloth), `specks.py` (small loose bits) and `yellow11.py` change every layer of a
cube clip; `crosses.py` and `ghost.py` are for clips with one layer. `lost.py`
finds hands that the key dropped, `greenfind.py` the green cube. `lamp7.py`,
`lamp13.py`, `lamp21.py` and `leg25.py` take the lamp out of those clips.

## Final render

After the user has placed and saved the shot, copy it to `render_copy.blend`
and run `finalq.sh S F "SHOT FIRST LAST" ...`. It renders in the background
with a Film Kit bar, renders four frames a second time, compares them and looks
for sudden changes of light (`fcheck.py`): other programs that take graphics
memory make EEVEE drop shadows. `shot_N/setup.py`, if there, hides animals of the
linked village for that render. Check with
`gcut.py` before a final render whether ground or furniture covers the actor by
mistake; `setup_7.py` and `setup_25.py` cure it by bringing the picture closer to
the camera, which does not change how it looks. `where.py` prints where a shot stands,
`cuts.py` finds cuts in the film.

## Shots made from placed shots

- `extra.py run`: shot 8 runs forward along a way between two houses, at 3.1 m/s,
  with the real camera bob on top.
- `extra.py wolves` and `extra.py boar`: shots without an actor, with new
  animals made by world/char_geo.py and world/char_anim.py. The village ones
  are hidden for the render.
- `swimpaint.py`, then `swim26.py`: shot 26 (frames 285-1108) without the cube,
  as a swim up the creek. The waterline and the foam are painted into the actor's
  pictures, folder `shot_26/swim`.

## After correcting cubes in the panel

The ornate cube hangs on the panel's cube, so it moves at once. The paper cube
is cut out of the actor by step 6, so run `layers.py` and `build.py` again after
a correction. `build.py` puts the shot back to its starting spot: correct the
cubes first, place the shot afterwards. Step 6 needs `shot_N/plate`.

## What we learned

- Reading tags finds a cube in only 5 to 35 % of the frames when it is small,
  thrown or held. `whitefind.py` looks for the bright block near a few hand
  marks and closes nearly all gaps, but guesses the turn of the cube there.
- An empty picture of the set makes a good rough mask for a camera on a tripod.
- Lamps, the bare wall and the door beside the cloth have to be cut from the
  rough mask, or CorridorKey keeps them.
- A handheld clip in which the camera hardly turns does not show what is level:
  give the tilt (`PITCH`). For an actor near the floor use `CROUCH` or `lie`.
- Green cloth in front of the actor keys out as well: clip 11 is an
  invisibility cloak without extra work.
