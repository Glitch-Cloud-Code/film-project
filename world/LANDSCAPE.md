# Creeks, rivers, roads and forests

`landscape.py` makes water, roads, paths and forests in the open village.
You choose the start, the end and the size. The tool finds the way around
buildings, cuts the river bed into the terrain, builds bridges, plants trees on
the ground, and can undo. It does not save the .blend.

Do not write your own code for terrain, water, roads or trees.

## Steps

1. `python landscape.py map`. Open the image. It shows the names of all
   buildings, a 10 m grid and the height of the ground in red.
2. Choose the places. X is at the bottom, Y at the left. North is up.
3. Make one feature. Open the image it prints.
4. Show it to the user. Save only after they agree.
5. Wrong? `python landscape.py undo`. Or use the same name again with other
   values: the new one replaces the old one.

Add `--dry` to test a command without a change.

## Water

```
python landscape.py creek mill_creek --from -20 34 --to -62 -18 --pond 3
python landscape.py river big_river --from -22 34 --to -79 -10 --width 4
```

- Water flows from high to low. Look at the red numbers on the map.
- It must end at the edge of the map, in other water, or in a pond
  (`--pond` is the radius in metres).
- A place less than 2.5 m from the edge counts as the edge.
- Creek: 0.8 to 3 m wide. River: 2.5 to 12 m. `--depth` 0.15 to 2 m.
- Add `--via X Y` to lead it through a place. You can use it several times.

## Roads and paths

```
python landscape.py road south_road --from tavern --to 10 -65
python landscape.py path church_path --from church --to road
```

- A start or end can be two numbers, the name of a building (its front),
  `road` (the nearest road), or the name of a river or road.
- Road: 2 to 6 m wide. Path: 0.7 to 2 m. `--material earth`, `gravel`,
  `cobble` or `stone`.
- Where a road meets water, the tool builds a bridge. If you make the water
  later, the bridge comes by itself.
- A bridge is only as good as its banks. On steep banks the road jumps up behind
  the bridge: ask for the ground to be graded first (`road_main` was). A road with
  `"span": "bank"` in its feature data gets a bridge over the whole bank, not
  only over the water.
- `--straight` makes a straight line. It does not go around things.

## Forests

```
python landscape.py forest west_wood --at -64 20 --radius 11 --trees oak birch
python landscape.py forest south_wood --area 0 -34 34 -34 36 -62 -4 -60 --density 5
```

- `--trees`: `oak`, `pine`, `birch`. `--autumn` for red and yellow leaves.
- `--density`: trees per 100 square metres. 3 is open, 6 is normal, 12 is thick.
- `--bushes 0.3`: part of the plants that are bushes and rocks.
- Trees stay away from buildings, roads and water. A new road or river removes
  the trees in its way.
- `--seed 2` gives another arrangement.

Good order: water first, then roads, then forests.

## Ground textures

`python meadow.py ground` paints the land with six blended textures: meadow,
lush and dry grass, forest floor, worn earth at roads and houses, damp earth at
water. Run it again after a new road, river, forest, building or field.
`--plain` gives the old plain green back. The textures are made in
`ground_tex.py`.

## Fields

```
python fields.py make field1 --at 52 -29.6 --size 8.6 5.4 --crop wheat --gate north
python fields.py remove field1
python fields.py list
```

Crops: `wheat`, `cabbage`, `pumpkin`, `carrot`, `leek`, `bare`. The name starts
with `field`. The gate stands open and needs 1.5 m of free ground outside. Then
run `python meadow.py ground` and `python meadow.py grow`.

## Grass and flowers

```
python meadow.py grow
python meadow.py grow --grass 1.5 --flowers 0.5 --seed 2
python meadow.py remove
```

It fills the free ground: more grass at walls, paths, water and trees, flowers
in patches, mushrooms in the forest. Roads, water, buildings and fields stay
free. Run `grow` again after you change one of these. Characters and props
ignore the plants.

## Other commands

`list`, `show NAME` (pictures again), `remove NAME`, `undo`.

## If it prints STOP

Nothing was changed. Read the message. It names the problem and often a better
place, for example `A low, free place for it: --to -62 -18`.

## Check the picture

- Does the water lie in its bed, with banks on both sides?
- Does the way look natural, without strange loops? If not, add `--via`.
- Did it print a NOTE about old pieces (`old_stream`, `spur5`)? Ask the user
  before you remove them.

## Limits

- Do not change the terrain, water, roads or trees by hand in Blender. The tool
  builds them again from its own data. If the terrain was changed by hand after
  a river was made, the tool stops.
- Buildings do not move. If the ground next to a thing became lower, the tool
  says so. Then use `python world_move.py seat NAME`.
- The data is stored inside the .blend (text `landscape_data`). Do not delete it.
