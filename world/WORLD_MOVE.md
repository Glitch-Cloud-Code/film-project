# Moving things in the village

`world_move.py` moves whole buildings and props in the open Blender scene.
It moves every part, puts the thing on the ground, fits the foundation, checks
the result and can undo. It does not save the .blend.

Do not write your own move code. Do not select objects by distance or by
collection. The parts of each thing are listed in `world_things.json`.

## Steps

1. Find the name: `python world_move.py list` (or `list house`).
2. Look first: `python world_move.py show house10`. Open the image.
3. Move:
   - to a place: `python world_move.py move house10 --to 12 -30`
   - by a distance: `python world_move.py move house10 --by 0 -3`
   - turn the front: add `--face road`, or `north`, `south`, `east`, `west`,
     or the name of another thing. `--turn 30` turns 30 degrees to the left.
4. Open the image it prints. Look at all four sides. Read every NOTE.
5. Show the image to the user. Save only after the user agrees.
6. If it is wrong: `python world_move.py undo`. Repeat `undo` for older moves.

X is east, Y is north, units are metres.

If a building floats or is buried but stands in the right place, use
`python world_move.py seat house5`. This changes the height and foundation only.

## When it says STOP

Nothing was changed. Read the message. It says what to do.

| Message | Do this |
|---|---|
| would overlap or touch | Use the free place it gives, or ask the user. `--allow NAME` only if the user wants the overlap. |
| ground drops too much | Choose a flatter place. |
| objects are not registered | Decide if they belong to it. `add tavern new_lamp`, or `--leave new_lamp`. |
| which side is the front | `front church south`, then move again. |
| Someone changed these after the move | Ask the user before `undo --force`. |
| follows the ground | Fields, roads and water cannot be moved with this tool. |

## Parts

- New object in a building: `python world_move.py add tavern new_lamp`
- Loose item outside it (gets its own ground height):
  `python world_move.py add tavern bench_top bench_leg --yard bench`
- Remove from the list: `python world_move.py drop tavern old_lamp`
- New thing: `python world_move.py new well --kind prop well_ring well_roof`

These commands change the list only, not the scene.

## What it does not do

- Roads, paths to doors, yard fences and fields stay where they are. The
  output names the ones next to the old place.
- It does not build steps. It tells you when the front floor is high.
