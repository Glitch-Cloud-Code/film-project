# New tavern

The user wants the tavern done again. The old one is a plain box with a white
slab under it and a striped roof. The new one must be the most inviting house in
the village: old, warm, a bit crooked in shape, full of life. OSRS style.

Read `BUILD_KIT.md` first. Work only on `kits/tavern.json`, with
`python build_kit.py draft tavern` and `python build_kit.py draft tavern --inside`.

**Do not run `build`, `remove`, `undo`, `world_move.py`, `props.py` or
`character.py`. Do not change any other file than `kits/tavern.json` and this
plan.** Someone else works in the open Blender file at the same time and puts the
finished tavern in the village.

Do one step, draft it, open the picture, fix what is wrong, tick the box here,
commit `kits/tavern.json` and `TAVERN_PLAN.md`, then go to the next step.

## Outside

- [x] 1. Main house: ground floor `hall` about 9 x 6.5 m, stone (`stone`), 2.8 m
      high. Upper floor `loft` above it, plaster, with a jetty of 0.4 and
      timber on all walls. Steep roof (pitch 48 to 52), `shingles`, ridge x.
- [x] 2. Side wing `kitchen` against `hall.right`, about 3.5 x 4.5 m, one
      floor, planks or stone, its own lower roof. All together at most 13 m wide
      and 7.5 m deep.
- [x] 3. Front: a wide door near the middle with a porch. Two or three big
      windows with diamond pattern, shutters and flowers on the ground floor,
      three smaller ones above. A gable or small window on the left side and the
      back too: no wall may be empty.
- [x] 4. One big brick or stone chimney on the kitchen side and a small one on
      the roof.
- [x] 5. Hanging sign beside the door, seen from the road: iron or wood bar out
      of the wall, two short chains, a board, and on the board a golden beer mug
      with white foam made with `outline`. The mug must be clear on both sides.
- [x] 6. Two lit lanterns on the front wall, one on each side of the door, about
      2.1 m high. Make them from `bar`, `lathe` with `fire`, and add a `light`
      part at each flame. Give the parts ids that start with `outlamp`.
- [x] 7. Life in front: a long bench under a window, two barrels, a crate.
      Keep 1.5 m free in front of the door.

## Inside

- [x] 8. Hall: a long bar counter with a shelf with jars on the wall behind it
      and barrels, big fireplace, 3 tables with stools or benches, tankards and
      candles on the tables, rug, ceiling beams, 2 lanterns. There must be a free
      way from the door to the bar, to the stairs and to the kitchen (use an
      `archway` between hall and kitchen).
- [x] 9. Loft: stairs or ladder (`hatch`), partitions that make 2 guest rooms
      and a corridor, a bed, a chest and a candle in each room.
- [x] 10. Kitchen: fireplace, table, shelf, sacks, pot, a lantern.

## Last check

- [x] 11. Open the last pictures of both drafts again and answer for each: does
      anything float, go through a wall or cover a window? Is the sign easy to
      read? Is a wall empty? Fix it. Then write one line here with what is not
      perfect.

      Not perfect: the right out-lamp bracket stands just in front of the
      hanging sign's left edge, so from front-left angles its glow touches the
      board edge (no 3D intersection), and the kitchen's outer south wall is
      plain planks with no window.

If the tool says STOP three times for the same part, make that part simpler and
go on. Stop when all boxes are ticked.
