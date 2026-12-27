# Placing props

`props.py` puts finished props in the open Blender scene: on the ground, on a
table, on a market stall. It does not save the .blend. Run it in `world/`. Open
every image it prints.

1. What is there: `python props.py models` (or `models tool`). Sizes are printed.
   Something missing? Make it: `ai_assets/PROP_KIT.md`.
2. Where: `python world_move.py list stall` gives the places of things.
   `python props.py show 17.7 18.6` shows a place.
3. Place:
   - `python props.py add tool_axe --at 12 -8 --turn 30`
   - lying on its back: add `--lie` (tools, swords, shields)
   - several: `python props.py add fruit_apple --at 17.7 18.6 --count 6 --spread 0.25`.
     They all stay on the surface that is in the middle.
   - against a wall: `python props.py wall prop_furn_broom_1 prop_crate_2`.
     Brooms, spears and other long things lean on it. A long thing must never
     stand alone in a meadow.
4. Look at the picture. Wrong? `python props.py remove NAME`. The names are
   printed; `python props.py list` shows all.

A prop lands on the highest surface below 1.5 m. `--on-ground` ignores tables.
`--size 0.5` sets the height in metres; normally leave it out, `models`
shows the real sizes. `props.py resize` gives all placed props that size again. `--scene dungeon_NAME` places in a dungeon.

`python props.py snapshot` writes a copy of the open file to
`village/village_rebuild_backup.blend`. Do this before big changes. It does not
save the open file. `snapshot NAME` writes `village/NAME_backup.blend`.

Furniture inside a house belongs to the house recipe: see `BUILD_KIT.md`.
