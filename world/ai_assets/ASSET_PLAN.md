# Asset plan

Low-poly OSRS-style props for the village: furnish the houses, grow
crops, dress the world with foliage, weapons and armor, and add gold.
One item at a time. Every item ends with a checked paint sheet and a
commit; never batch several items into one change.

Style: chunky flat-shaded geometry, plain saturated colours, no noise
or grain. Existing budget: small props about 500 tris
(`--faces 3000`), furniture-scale props about 3300 tris (tripio
default). Match those, do not go higher.

## START HERE: use prop_kit.py (new, 2026-12-27)

`prop_kit.py` makes a finished, coloured prop from a short recipe in
2 seconds, without tripio, GPU or painting. **Read `PROP_KIT.md` first and
use it for every remaining item in all phases**, also for the Phase 1 items
that have a mesh already: most of their reference photos show heaps, halves
or several objects, so their meshes are bad. Do not paint those meshes.

Per item: write `prop_specs/NAME.json`, `python prop_kit.py make NAME`, open
the picture, improve the recipe until the checklist is all yes, commit the
recipe with the status line below. Use the names in the tables of this plan.
Commit after each family of up to 5 items; one commit per item is not needed.

Made this way already, as examples: fruit_apple, veg_potato, tool_hammer,
sword, shield_kite, coins_pile. Do not make these again.

The pipeline below is only for a shape that prop_kit cannot do after three
tries.

## Old pipeline per item (tripio and paint)

1. Reference: one object, whole, on a plain background, saved as
   `refs/NAME.png`. Started work already has refs; new items get refs
   fetched from the web (OSRS wiki item art is the style source). If a
   mesh comes out with detached islands or the wrong object count, the
   reference is usually the cause — a photo of several fruits made the
   banana bunch fragment; a single-object OSRS wiki `NAME_detail.png`
   render fixed it.
2. Mesh: `python tripio.py run NAME` (see TRIPIO.md). Small props
   `--faces 3000`; furniture, weapons and armor use the default.
   Expect 1 to 5 minutes per image.
3. Paint: `python crease_tex.py look NAME`, write
   `crease_specs/NAME.json`, `python crease_tex.py paint NAME`
   (see CREASE_TEX.md). Open the sheet image and run its checklist
   before calling the item done.
4. Commit the spec plus the status lines below in the same commit.

## Phase 1 — finish the started work (paint only, 40 props)

Meshes and refs exist; only the OSRS paint is missing. Work family by
family so colours stay consistent.

| Family | Props to paint | Done |
| --- | --- | --- |
| Fruit (10) | — | apple, banana, cherry, coconut, grape, lemon, orange, pineapple, strawberry, watermelon |
| Veg (10) | — | potato, cabbage, carrot, cucumber, garlic, leek, onion, pumpkin, radish, turnip |
| Cloth (10) | — | belt, boot, cloak, dress, glove, hat, mitten, robe, scarf, tunic — ALL DONE |
| Tool (10) | — | awl, axe, chisel, file, handsaw, hammer, needle_thread, pliers, scissors, shovel — ALL DONE |
| Lantern (1) | — | bullseye_lantern — DONE |

Already painted — use their specs as palette references: barrel, bed,
bookcase, chair, crate, oil_lantern, candle_lantern, candle_lantern_lit,
pot, sack, tankard. Note: bookcase, chair, pot and tankard were painted
before the spec workflow; their specs are not in the repo. Re-run
`look` on them if they ever need retuning.

## Phase 2 — house furnishing (make + paint, 12)

table, stool, shelf (wall-mounted), wardrobe, rug, cauldron, kettle,
frying_pan, plate, bowl, broom, bucket. Chair added 2026-12-27 (furn_chair).

Optional later: candlestick, mirror, clock, oven.

## Phase 3 — crops and foliage (make + paint, 8)

wheat_stalk, wheat_sheaf, herb_plant, bush, fern, wildflowers, reeds,
herb_bundle. Crops sit in the village fields; foliage dresses edges and
gardens. Full trees and forest scatter stay with landscape.py.

## Phase 4 — weapons and armor (make + paint, 10)

sword, battleaxe, mace, spear, shield_kite, helm_med, breastplate,
bow, arrows, staff. For the smithy, guard posts and the church.
Optional: shield_round, full_helm, platelegs.

## Phase 5 — gold (make + paint, 4)

coin, coins_pile, coin_pouch, chest.

## Status

- Read "START HERE" at the top of this file before the next item: there is a new, faster tool.
- Phase 1: DONE — fruit (10), veg (10), cloth (10), tool (10), bullseye_lantern, all with prop_kit.py.
- Phase 2: DONE — stool, table, shelf, wardrobe, chair, rug, cauldron, kettle, frying_pan, plate, bowl, broom, bucket (13), all with prop_kit.py.
- Phase 3: DONE — wheat_stalk, wheat_sheaf, herb_plant, bush, fern, wildflowers, reeds, herb_bundle (8), all with prop_kit.py.
- Phase 4: DONE — sword, shield_kite (earlier) plus battleaxe, mace, spear, helm_med, breastplate, bow, arrows, staff (8), all with prop_kit.py.
- Phase 5: DONE — coins_pile (earlier) plus gold_coin, gold_coin_pouch, gold_chest (3), all with prop_kit.py.

**FULL PLAN COMPLETE.** 92 textured GLBs in textured/. Update the status lines as items land. One item per commit.

Update the status lines as items land. One item per commit.

**After Phase 3 do the QA notes below, all of them, before Phase 4.**
When Phase 5 and the QA notes are done, stop. The map rebuild starts in a new session.

## QA notes: redo these before the next phase

A reviewer looks at the finished props and writes here. Fix the recipe, make
the prop again, then delete its line.

- tool_axe: the head looks like a broken shovel. Handle upright, head near the
  TOP, on one side: an "outline" with a narrow neck at the handle and a wide,
  curved cutting edge (about [0,.0],[.05,.02],[.13,.07],[.15,-.02],[.13,-.10],
  [.05,-.04] around the neck). Lighter thin strip along the edge.
- cloth_glove, cloth_mitten: lying boxes. Make them stand on the cuff, fingers
  up: a wide cuff (lathe with "scale": [1, .6]), a flat palm (box with "top"),
  for the glove four short bars as fingers, for the mitten one flat ball, and a
  thumb as a bar that leans to the side.
- cloth_scarf: not recognisable. Fold it: a flat ring (lathe, wide and low, two
  layers) and two long flat ends (outline) that hang down in front, with 3
  darker stripes and small fringe boxes at the ends.
- cloth_tunic: the sleeves are cubes. Use short bars that point down and out
  from the shoulders ("mirror": "x"), add a dark neck opening and a belt.
- tool_pliers: two crossed planks. Short curved jaws at the top (outline,
  mirrored), a round pivot, two long handles (tube, bent outwards) with a
  darker grip colour.
- furn_cauldron: it looks solid. Make it hollow (lathe profile up outside, down
  inside), dark grey instead of black, two ring handles, some green soup inside.
- crop_bush: one ball. Use 4 or 5 overlapping balls of different size and two
  greens, wider than high, with a few red berries.
- furn_bed: add a pillow and a coloured blanket.
- General: a plain ball is never enough. Give each item the one or two features
  that make it recognisable.
