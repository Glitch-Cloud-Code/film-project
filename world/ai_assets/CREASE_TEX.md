# Texturing props with crease_tex.py

The tool cuts a prop into numbered patches along its sculpted creases. You
decide which patches belong to which part, and you choose the colours. The
tool places the borders, unwraps, bakes, exports and renders.

Run every command from `X:\film-project\world\ai_assets`.

## Steps

1. Run `python crease_tex.py look NAME`. (`bed`, not `gen_bed.glb`.)
2. Open the MAP image and the REFERENCE image that the command prints.
3. Write down what each part is, then find its patch numbers on the map.
   Check all nine views. Small numbers are easier to find in the table.
4. If one patch covers two parts, run `python crease_tex.py split NAME 7`.
   Patch 7 keeps its number, the new pieces get new numbers, and all other
   numbers stay the same. Open the map again.
5. Edit `crease_specs/NAME.json`. Every patch must be in exactly one part.
6. Run `python crease_tex.py paint NAME`. It takes about 20 seconds and
   replaces `textured/gen_NAME.glb`.
7. Open the sheet image that it prints. Answer the checklist below.
8. If an answer is "no", fix the spec and go to step 6.

## Spec

```json
{"parts": {
  "staves": {"patches": [6, 7, 9], "color": "#8a6230", "shade": [0.85, 1.03],
             "bands": [{"from": 0.78, "to": 0.86, "color": "#5d6068", "metal": 0.6}]},
  "inside": {"patches": [1, 2, 3], "color": "#523a1e"}
}}
```

| Key | Meaning | Normal value |
|---|---|---|
| `patches` | patch numbers from the map | required |
| `color` | flat colour, `"#rrggbb"` | from the reference |
| `shade` | brightness at the bottom and top of the part | `[0.9, 1.03]` |
| `ao` | strength of the soft dark contact shading | 0.5 |
| `rough` | 0 shiny, 1 matt | 0.85 |
| `metal` | 0 for wood, cloth, clay; 0.6-0.8 for iron | 0 |
| `glow` | light from glass or flame; above 1 looks washed out | 0 |
| `bands` | straight stripes by model height, 0 bottom to 1 top | none |

Use `bands` only for something that is not sculpted, such as barrel hoops.
If you can see a crease, use patches.

## Checklist for the sheet image

- Does every part have its own colour, with no colour on a neighbour?
- Is the inside of an open object (sack, barrel, pot) darker than the outside?
- Does each material have its real colour? The reference gives the parts, but
  the user's words win. Example: the sack reference is green, the user wants linen.
- Do the colours stay simple and flat? This is OSRS style. Add no noise or grain.

Tell the user what you see, including what is still wrong. Do not write
"clean" or "fixed" before you have opened the sheet image.

## Rules

- Do not write a new texturing script and do not select areas by height or
  coordinates. That is what failed before.
- Work on one prop at a time. Show the user the sheet before the next prop.
- `look NAME --fresh` makes new patch numbers. The old spec is then wrong.
- If the tool prints `ERROR`, do what the message says.
- If Blender is not reachable, ask the user to start it. `look` and `split`
  work without Blender.
- A model that cannot see images must not do this task. Tell the user.
