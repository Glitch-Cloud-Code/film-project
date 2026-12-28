# Building with the kit

`build_kit.py` makes houses, churches, stalls and props from a parts list.
You choose the parts. The tool makes the geometry, finds the ground, adds the
foundation and steps, and can undo. It does not save the .blend.

Do not write your own modelling code. If a part is missing, use a shape tool.

## Steps

1. Look at the reference picture, if there is one.
2. See the parts: `python build_kit.py parts`. Keys of one part:
   `python build_kit.py parts window`.
3. Write `kits/NAME.json`. Copy a finished example first:
   - `kits/house5.json`: two-storey cottage, furnished, with a ladder
     between the floors
   - `kits/example_chapel.json`: tower, arches, rose window, benches, gallery
   - `kits/example_stall.json`: market stall with a sign
4. `python build_kit.py draft NAME`. This makes pictures in an empty scene.
   The village does not change. Open the image. Fix the list. Repeat.
   For the rooms: `python build_kit.py draft NAME --inside`. This shows every
   room from above and from two corners.
5. Put it in the village:
   - `python build_kit.py build NAME --near 20 18`: the tool finds flat, free
     ground near that place, turned to the road
   - `python build_kit.py build NAME --to 20 18 --face south`: exactly there
   - If NAME exists already, the new version replaces it.
     Without `--near` or `--to` it stays in the same place.
6. Open the image it prints. Show it to the user. Save only after they agree.
7. Wrong? `python build_kit.py undo`. This also brings back a replaced building.

Remove a building: `python build_kit.py remove house8`.
Move it later: `world_move.py` (see `WORLD_MOVE.md`), then build it again in
the same place to refit the steps: `python build_kit.py build NAME`.

## Rules of the list

- Metres. x is right, y is back, z is up. The front looks at you.
- List a room before the things on it.
- Walls: `hall.front`, `hall.right`, `hall.back`, `hall.left`.
  Left and right are the sides you see when you stand in front.
- `at` on a wall counts from the left end, seen from outside: `"25%"` or `1.5`.
  A list makes several: `["20%", "50%", "80%"]`. `"repeat": 4` spaces 4 evenly.
- `at` in a room: `"on": "nave.floor", "at": [x, y]` from the middle of the room.
- On a roof: `"on": "tower.apex"`, `"nave.apex_front"`, `"nave.apex_back"`.
- Second room: `"attach": "nave.front"` against a wall, `"above": "hall"` on top.
- `"kind": "prop"` for stalls and small things: no foundation.
- Give each part an `id`. It becomes the object name.

```json
{
 "kind": "building",
 "parts": [
  {"part": "room", "id": "hall", "size": [6, 5], "height": 2.6, "base": "stone"},
  {"part": "gable_roof", "id": "roof", "on": "hall", "pitch": 45},
  {"part": "door", "id": "door", "on": "hall.front", "at": "30%"},
  {"part": "window", "id": "window", "on": "hall.front", "at": "72%"}
 ]
}
```

If the tool prints STOP, nothing was changed. The message names the part and
says what is wrong, for example the free `at` values on that wall.

## Interiors

First make the building. Then furnish one room at a time and look at
`draft NAME --inside` after each room.

**Where things stand**

| Write | Meaning |
|---|---|
| `"against": "hall.left", "at": "50%"` | Back to this wall, front into the room. Best for beds, cupboards, shelves, fireplaces, bookcases. `at` counts like for windows. |
| `"on": "hall.floor", "at": [1.4, -0.3]` | Free in the room, from its middle. `rot` turns it: at 0 the front looks to the front wall, 180 to the back wall. |
| `"on": "table.top", "at": [0.4, 0.1]` | On other furniture. List that furniture first. |
| `"on": "hall.ceiling"` | Hangs down: lanterns. |

**Parts**: `prop` (finished models: bed, bookcase, chair, crate, barrel, sack,
pot, tankard, lanterns), `fireplace`, `cupboard`, `chest`, `shelf`, `table`,
`bench`, `stool`, `rug`, `candle`, `lantern`, `beams`, `partition` (wall with a
doorway), `hatch`. Example: `{"part": "prop", "model": "bed", "against": "loft.left"}`.

**Ladder or stairs between two floors**: one part does all of it: the hole in
the floor, the ladder and the railing.

```json
{"part": "hatch", "id": "hatch", "on": "loft", "at": [0, 1.3], "access": "ladder", "rot": 90}
```

`on` is the upper room. Stairs need about 3.5 m of length, a ladder needs 0.6 m.
Under a roof, put the hatch near the middle, where it is high.

A `partition` can be only a part of a wall: `"span": [0, 2.9]` (metres), for example to
make a corridor between guest rooms. `door` then counts from the start of that part.

A fireplace on the ground floor needs its stack upstairs too: put a `chimney` on the
upper room, right above the fireplace, with `"stack": true`. Without it the chimney
starts at the ceiling and hangs in the air.

**Light**: rooms are dark without it. Give each room one `lantern`, `candle` or
lit `fireplace`.

**The tool stops you** when furniture goes through a wall, a roof or other
furniture, covers a window, blocks a door or the ladder, or looks at a wall.
Move the part it names. Use `"touch": true` only if things must touch.

**You must check**: does the room make sense? Chairs at the table, a free way
from the door to the ladder, not too full.

## Shape tools

For things the kit does not know:

| Part | Use it for |
|---|---|
| `bar` | beams, poles, simple crosses |
| `outline` | flat shapes with thickness: signs, ornaments |
| `lathe` | round things: columns, bells, candle stands, pots |
| `sweep` | a beam along many points: handrails, arches |

Repeat a free part: `"repeat": {"count": 5, "step": [0, 1.2, 0]}` or
`{"count": 8, "circle": 1.5}`.

Save a new part: put its list in `kits/parts/pulpit.json` (positions are
measured from its own middle, no `on`). Then use `{"part": "pulpit", "at": [2, 3]}`.
Example: `kits/parts/candle_stand.json`.

## Check the picture

- Is every door and window visible and the right size? A door is about 2.1 m.
- Does the shape match the reference: roof angle, tower height, colours?
- Does something float, or go through a wall? The kit checks doors and windows,
  and furniture inside rooms, not free parts outside.

## Limits

- Changes made by hand in Blender are lost when you build again. Change the list.
- Statues, animals and other soft shapes: use a generated model, not the kit.
