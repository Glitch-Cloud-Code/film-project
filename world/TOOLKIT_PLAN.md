# World toolkit plan: characters, creatures, animation, dungeon

Work items for the second half of the world toolkit, and the decisions
behind them. Status is kept current here; the how-to guides are
`CHARACTERS.md` and `DUNGEON.md`.

Shared rules, taken from the tools that exist: one command line tool per
job, geometry in pure Python, a small `_bl.py` part sent through the
bridge, `STOP` messages that change nothing, `undo`, a picture after each
step, never saves the .blend.

| # | Item | Status |
|---|---|---|
| 1 | Character body and skeleton | done |
| 2 | Equipment, presets, random outfits | done |
| 3 | Creatures: boar, wolf, goblin, boss | done |
| 4 | Actions: wave, clap, cry and others | done |
| 5 | Waypoints and pathing | done |
| 6 | Dungeon generator | done |
| 7 | Monsters in the dungeon | done |

## 1. Body and skeleton

- Low-poly parts, flat shaded, plain face colours: the OSRS look needs no
  painted textures. Each part follows exactly one bone, as in the game, so
  joints are crisp and nothing needs weight painting.
- One table of proportions per body. Man, woman, goblin and boss share the
  same 18 joints, so every action works on all of them.
- Not generated with TripoSG: its meshes have no joints and no clean parts,
  so they cannot change clothes or bend well.

## 2. Equipment and presets

- Slots: hair, beard, hat, body, legs, feet, hands, back, right, left.
- A preset lists allowed values per slot. One value is fixed, several are a
  random choice. A seed makes the choice repeatable.
- Presets are JSON, so new ones need no code.
- The full recipe is stored on the character in the .blend. `change` can
  swap a hat later without losing the animation.

## 3. Creatures

- Boar and wolf share one four-legged skeleton with their own proportions.
- Goblin and boss use the human skeleton, so they can also wear equipment.
- The boss must read as big: about twice a man, wide, horned, with a crown
  and a spiked club. The dungeon needs doors and a hall that fit it.

## 4. Actions

- Actions are lists of key poses in plain body terms (swing, out, bend,
  lean), not bone matrices. New ones are JSON files.
- Feet are solved from where they stand. A bow or a sit keeps them planted
  on every body size.
- Things in the hands are hidden during clap, cry and the like, as in OSRS.

## 5. Waypoints

- A script is a list of steps: `"go 12 -30"`, `"wave 2"`, `"face tavern"`.
- A target is a position, a building, another character, or a marker the
  user puts down at the 3D cursor in Blender.
- The route is found on the real scene geometry with rays, not on the
  terrain data. So one method covers village, bridges, rooms, stairs and
  the dungeon.
- The step length drives the walk cycle, so feet do not slide.
- Everything is baked to one ordinary Blender action per character.

## 6. Dungeon: what was missing

The building kit makes single buildings with rectangular rooms around one
axis. It has no layout generator, no corridors, no caves, no underground
walls (its walls have an outside), no dungeon furniture and no dark scene.
Bolting that on the kit would not help either tool.

- New generator on a 1 m grid: rooms, 2 m corridors, one closed solid
  around them. No gaps are possible by construction.
- Seeded, always connected, the boss hall is farthest from the entrance.
- Themes: crypt, cave, sewer, goblin den. Shares the kit's textures.
- Each dungeon is its own scene in the open file, so the village is not
  touched. `export` writes it to its own .blend.

## 7. Monsters in the dungeon

- Rooms carry markers. `populate` puts goblins, wolves and the boss on them
  with the character tool, with idle or patrol scripts.
