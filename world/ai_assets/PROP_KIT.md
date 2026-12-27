# Make props from a recipe with prop_kit.py

Use this tool first for every small prop: fruit, vegetables, tools, weapons,
armour, crockery, coins, plants, simple furniture. You write a short recipe. The
tool makes the finished, coloured model in 2 seconds, without the GPU. It needs
no tripio, no painting and no reference picture (but look one up for the shape).

Run it in `world/ai_assets`.

## Steps

1. Write `prop_specs/NAME.json`. Copy a recipe that is like it: `fruit_apple`,
   `veg_potato`, `tool_hammer`, `sword`, `shield_kite`, `coins_pile`.
2. `python prop_kit.py make NAME`
3. Open the picture it prints. Fix every CHECK line. Answer the checklist.
4. Wrong? Change the recipe and make it again. This costs nothing: do it until
   the prop looks right.
5. Commit the recipe. The model `textured/gen_NAME.glb` is not committed.

`python prop_kit.py sheet A B C` shows several props together. Use it to compare
colours and shapes of one family.

## Recipe

Units are metres, real size. x is right, y is away from you, z is up. The front
looks at -y. The tool puts the prop on the ground and centres it.

```json
{"about": "smith's hammer",
 "parts": [
  {"id": "handle", "shape": "tube", "path": [[0,0,0],[0,0,0.3]], "r": [0.017,0.014], "color": "#8a5c2e"},
  {"id": "head", "shape": "box", "size": [0.11,0.042,0.042], "at": [0,0,0.262], "color": "#6d7078", "metal": 0.5}
 ]}
```

| Shape | Needs | May have |
| --- | --- | --- |
| `ball` | `size` [x,y,z], centre at `at` | `sides`, `rings`, `bumps` 0.07 for potatoes and rocks, `seed` |
| `lathe` | `profile` [[radius, z], ...] from bottom to top, for round things | `sides`, `scale` [x,y] to make it oval |
| `box` | `size`, bottom centre at `at` | `top` [0.8,0.8]: the top is smaller |
| `bar` | `from`, `to`, `w` | `h`, `w2` width at the end, `sides` |
| `outline` | `points` [[x,z], ...] round the shape, `thick` | `bevel` 0.45 for blades, 0.1 for boards |
| `tube` | `path` [[x,y,z], ...], `r` one number or one per point | `sides` |
| `leaf` | `path`, `w` | `fold` |

Every part needs `color` and may have:

- `at` [x,y,z], `turn` [x,y,z] in degrees
- `mirror` "x" or "y": the same part on the other side as well
- `copies` {"ring": 6, "r": 0.1} in a circle, also `start` and `sweep` in degrees,
  or {"list": [[x,y,z,turn], ...]}
- `metal` 0.5 for metal, `glow` 1 for flames, `rough`

A hollow thing (bowl, bucket, mug): the `lathe` profile goes up outside and down
again inside: `[[0.08,0],[0.12,0.09],[0.11,0.09],[0.07,0.015]]`.

## Style

- 6 to 10 sides. Small props 50 to 400 triangles, furniture up to 1200.
- Big, simple, slightly thick shapes. Details under 5 mm are too small.
- 2 to 4 plain, strong colours. A lighter and a darker one of the same colour
  for parts next to each other.
- One thing per prop, whole. A pile only when the name says pile.

## Checklist for the picture

- Would a player know what it is without the name?
- Is it one whole object, standing on the ground, with nothing floating?
- Does every part have its own colour, and do they fit the family?
- Is the printed size right for the real thing?

## When not to use it

Use `tripio.py` and `crease_tex.py` only for a shape that you cannot describe
with these parts after three tries.
