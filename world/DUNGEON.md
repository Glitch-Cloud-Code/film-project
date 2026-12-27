# Dungeons

`dungeon.py` makes a closed dungeon with rooms, corridors, furniture, torches and
monsters. Every dungeon is its own scene `dungeon_NAME` in the open file. The
village is not touched. It does not save the .blend. Do not model dungeons yourself.

Run it in `world/`. Open every image it prints.

## Steps

1. See the themes and rooms: `python dungeon.py themes`.
2. Plan: `python dungeon.py plan crypt1 --theme crypt --rooms 8 --seed 3`
   This needs no Blender. It draws a map. Try other seeds until the map is good.
   For chosen rooms, list them: `--rooms entrance hall crypt shrine boss`.
3. Build: `python dungeon.py build crypt1`
4. Monsters: `python dungeon.py populate crypt1`
5. Look inside: `python dungeon.py show crypt1 boss hall`. Without rooms you
   get the first six and a picture from above.
6. Show it to the user. Save only after the user agrees.

Again after a new plan: `build crypt1 --replace`. Take it away: `remove crypt1`.
`open crypt1` shows the dungeon in the Blender window, `close` shows the village.
`export crypt1` writes it to its own file `world/dungeon/crypt1.blend`.

## Monsters

The plan file `kits/dungeons/NAME.json` has a list `monsters`. Change room,
preset (`python character.py presets`) and count there, then remove the old ones
and `populate` again. An entry can have its own `"script": ["go hall", "roar"]`.
Room names are places for `character.py`:

    python character.py script crypt1_boss "go entrance" "roar" "slam"

## Rules it keeps

- The entrance is in the south. The boss hall is far away, with one way in.
- Every room can be reached. There are no gaps to the outside.
- Doors, corridors and halls fit the 3.6 m boss only in his hall; corridors are 3 m high.
