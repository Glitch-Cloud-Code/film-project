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
| Cloth (10) | belt, boot, cloak, dress, glove, hat, mitten, robe, scarf, tunic | — |
| Tool (10) | awl, axe, chisel, file, handsaw, needle_thread, pliers, scissors, shovel | hammer |
| Lantern (1) | bullseye_lantern | — |

Already painted — use their specs as palette references: barrel, bed,
bookcase, chair, crate, oil_lantern, candle_lantern, candle_lantern_lit,
pot, sack, tankard. Note: bookcase, chair, pot and tankard were painted
before the spec workflow; their specs are not in the repo. Re-run
`look` on them if they ever need retuning.

## Phase 2 — house furnishing (make + paint, 12)

table, stool, shelf (wall-mounted), wardrobe, rug, cauldron, kettle,
frying_pan, plate, bowl, broom, bucket.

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
- Phase 1: in progress. Fruit done (10/10), veg done (10/10). Next: the QA notes at the end of this file, then cloth, starting with belt, with prop_kit.py.
- Phases 2–5: sword, shield_kite, coins_pile are done. The rest is open.

Update the status lines as items land. One item per commit.

## QA notes: redo these before the next phase

A reviewer looks at the finished props and writes here. Fix the recipe, make
the prop again, then delete its line.

- fruit_grape: three balls on sticks look like cherries. Make one hanging
  bunch: rings of touching grapes (6, 5, 4, 2, 1), wide at the top and pointed
  at the bottom, a short stem and one leaf.
- fruit_lemon: it is an egg. Lay it on its side and add a small pointed nub at
  both ends (lathe profile, then turn it).
- fruit_coconut: add three dark round eyes close together near one end.
- fruit_orange: a plain ball. Add a small green star or nub at the top and one
  leaf.
- fruit_watermelon: the stripes are thin and broken. Make 6 wide, light green
  stripes that run from pole to pole, slightly above the skin (tube or a leaf
  shape with "copies": {"ring": 6}). Make it a bit longer than high.
- veg_garlic: same shape as the onion. Build it from 6 cloves in a ring
  (narrow balls that touch), with a thin stalk at the top.
- veg_pumpkin: add ribs: 8 tall, narrow balls in a ring that overlap. The
  stem is a short, thick, bent brown-green tube, not leaves.
- General: a plain ball is never enough. Give each item the one or two features
  that make it recognisable.
