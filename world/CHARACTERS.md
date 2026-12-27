# People, animals and monsters

`character.py` makes low-poly characters, dresses them, puts them in the open
Blender scene, sends them along a way and lets them act. It does not save the
.blend. Do not model or animate characters yourself.

Run it in `world/`. Open every image it prints.

## Steps

1. See what there is: `python character.py presets`, `items`, `actions`.
2. Look first, without changing the scene: `python character.py draft knight --count 6`
   shows six different knights with their seed numbers.
3. Place: `python character.py add tom villager --at 12 -8 --face tavern`
   - `--seed 4` takes the person from the draft picture.
   - A group: `python character.py add crowd anyone --count 5 --at 12 -8 --spread 4`
4. Give them something to do:
   `python character.py script tom "go house5" "wave 3" "run tavern" "cry 3" --loop`
5. Wrong? `python character.py undo`. Repeat `undo` for older steps.
6. Show the image to the user. Save only after the user agrees.

## Script steps

| Step | Meaning |
| --- | --- |
| `go PLACE`, `run PLACE` | walk or run there, around walls, props and people who stand still |
| `face PLACE` | turn |
| `wait 2` | stand for 2 seconds |
| `wave`, `clap 4`, `cry 3`, ... | an action, with seconds if you like |

A PLACE is `X Y`, a building or prop (`python world_move.py list`), a character,
or a marker. Make a marker: `python character.py mark gate --at 10 -10`, or
without `--at` to use the 3D cursor that the user has set.

`--dry` checks the way and changes nothing. `--loop` walks back and starts again.
Two-legged characters and animals have different actions; see `actions`.

## Clothes and gear

Every preset picks at random from its lists. `anyone` picks from everything.
Fix a part with `--set`, for `draft`, `add` and `change`:

    python character.py change tom --set hat=straw torso=shirt:green right=sword

`python character.py items` lists all slots, items and colours. New preset: add an
entry to `kits/characters/presets.json`. New action: add an entry to
`kits/actions/human.json` or `four.json`. Copy an old entry and look at the
result with `python character.py draft villager --action NAME`.

Faces are painted flat on the head. The square patterns of goblins and the
boss are `FACES` in `char_geo.py`; people are in `face_`. Under a closed helmet
there is no face and no beard.

## Other commands

`show NAME`, `list`, `remove NAME ...`, `refresh` (builds the characters again
after the ground, the frame rate or the shape code in `char_geo.py` changed).

`undo` builds a character again from its old recipe with the code of now. It does
not bring back a shape from before a change in `char_geo.py`.

## When it says STOP

Nothing was changed. The message says what to do. "There is no way" names the
things in the way: use another place, or a marker between them.
