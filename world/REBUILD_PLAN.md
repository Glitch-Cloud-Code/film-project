# Village rebuild: replace the placeholders

Work list for the open scene `village_layout.blend`. The simple box houses and
ball trees are placeholders. They get replaced with the project's tools. The
style is Old School RuneScape: low-poly, flat shading, plain strong colours,
timber frames, plaster, stone feet, thatch or tiles.

## Rules

1. One item at a time, from top to bottom. Finish it before the next.
2. Use only the tools. Read the guide of the tool first: `BUILD_KIT.md`,
   `LANDSCAPE.md`, `PROPS.md`, `CHARACTERS.md`, `WORLD_MOVE.md`. No own Blender code.
3. Make a draft first (`build_kit.py draft`), open the picture, improve it.
   Build only when the draft is good.
4. Open every image that a tool prints. Answer these: Is it whole? Does it
   stand on the ground? Is the door free and reached by a path? Does it cut
   into something? Does it fit its neighbours? If one answer is bad, `undo`,
   fix, try again. After three bad tries write a line under Problems, go on.
5. NEVER save the open .blend, and never open another file. After each item run
   `python props.py snapshot`. The user saves later.
6. After each item: mark it here with [x], write the date and one short line,
   and commit only the files that you changed (`git commit -- FILES`).
   Do not push. Do not change branches.

## Items

House recipes: copy `kits/house5.json` or `house6.json`, change size, storeys,
roof, materials and furniture, so that no two neighbours look the same. Keep the
name of the house (`kits/house0.json` replaces house0 in its place) and leave
out `--to`, so it stays where it is. One recipe per house, furnished inside
(`draft NAME --inside`).

### 1. Houses at the green
- [x] house8 — 2026-12-27: small thatch-roof cottage with brick chimney
      (`kits/house8.json`); first build touched house6, rebuilt smaller
- [x] house9 — 2026-12-27: stone cottage with shingle roof, porch and
      light-stone chimney (`kits/house9.json`); existing road now ends at
      its front steps
- [x] house10 — 2026-12-27: plank-walled thatch cottage with brick chimney
      and stained-glass front window (`kits/house10.json`); replaced its
      placeholder in place
- [x] house11 — 2026-12-27: whitewashed plaster cottage with a slate roof,
      gables front and back, brick chimney over the right hearth and a bed
      alcove (`kits/house11.json`); replaced its placeholder in place

### 2. Smithy and church
- [x] smithy — 2026-12-27: open-front shed already had the stone forge with
      fire, anvil and water quench; seated it on the ground (it floated
      0.86 m), added a tool rack (`kits/smithy_rack.json`) on the east wall
      and placed tool_hammer and tool_axe on its shelf, sword and shield
      on the floor
- [x] church — 2026-12-27: the example chapel copied to `kits/church.json`
      replaces the floating placeholder box: stone nave with pews and
      altar, tower with spire and pointed door facing the village, rose
      window, stained glass, buttresses, crosses

### 3. Other houses
- [x] house0 — 2026-12-27: stone cottage with a slate roof and a brick
      chimney over the right hearth (`kits/house0.json`); replaced its
      placeholder in place
- [x] house1 — 2026-12-27: plank cottage with a shingle roof and a
      light-stone chimney over the left hearth (`kits/house1.json`);
      replaced its placeholder in place
- [x] house2 — 2026-12-27: plaster cottage with a thatch roof and a brick
      chimney over the right hearth (`kits/house2.json`); replaced its
      placeholder in place
- [x] house3 — 2026-12-27: birch-log cottage with a shingle roof and a
      brick chimney over the left hearth (`kits/house3.json`); replaced
      its placeholder in place
- [x] house4 — 2026-12-27: plank cottage with a slate roof and a brick
      chimney over the left hearth (`kits/house4.json`); replaced its
      placeholder in place
- [x] house12 — 2026-12-27: grey stone cottage with a thatch roof,
      gables front and back, light-stone chimney over the left hearth and
      a storage corner (`kits/house12.json`); replaced its placeholder in
      place
- [x] house13 — 2026-12-27: half-timbered plaster cottage with a
      shingle roof and a brick chimney on the back over the back hearth
      (`kits/house13.json`); replaced its placeholder in place
- [x] house14 — 2026-12-27: plank-walled cottage with a slate roof and a
      brick chimney over the right hearth (`kits/house14.json`); the
      placeholder plot touched the field fence, so it sits 4.5 m north-
      west of it on free ground
- [x] house15 — 2026-12-27: birch-log cottage with a thatch roof and a
      light-stone chimney over the right hearth (`kits/house15.json`);
      replaced its placeholder in place

### 4. Farm buildings
- [x] granary3 and granary6 — 2026-12-27: `kits/granary3.json` (copied to
      granary6) replaces both placeholders: plank body on a short stone
      base, shingle roof, door with steps, ladder at the back, three sacks
      inside; granary3 moved 4.2 m SW off house5, granary6 2.9 m NW off
      gtree3
- [x] coop0, coop2, coop5 — 2026-12-27: `kits/coop0.json` (copied to coop2,
      coop5) replaces the three placeholders: plank hut on a stone skid,
      plank roof, door with plank ramp, three-sided post-and-rail yard;
      coop0 moved 16.5 m W off house6 and the road, coop5 11.6 m E off the
      field fences

### 5. Water, roads, trees (`landscape.py map` first)
- [x] the old blue stream — 2026-12-27: `landscape.py creek west_creek`
      follows the old bed from the north edge through the village to a small
      pond south of house3, with a wooden bridge where the road crosses;
      the `old_stream` placeholder (17 objects) is removed. `spur5`, an old
      road sliver under the road bend at the ford, is left in place for now
- [x] QA 18:15 — 2026-12-27: the old road strips are gone. `spur5`, `spur7`,
      `spur8`, `spur9` were loose placeholder objects, not landscape
      features, so `build_kit.py remove NAME` removed them (map checked
      after each); `spur6` had no object left and its stale entry was
      dropped from `world_things.json`
- [x] paths to doors — 2026-12-27: `landscape.py path` leads 18 paths to the
      doors that had none: house0-6, house8, house11-13, house15, church,
      coop0/2/5 (routed around the yards and the pond) and granary3/6.
      Tavern, smithy, house9, house10 and house14 doors already sit at the
      lane edge, so they need no path. Hay bales and fields untouched
- [x] ball trees — 2026-12-27: eight `forest` features replace tree0-59 and
      gtree0-5: `south_wood` (loose wood along the south edge, x -70 to 30,
      y -34 to -48), `farm_wood` (south-east corner behind the fields, clear
      of the hay bales) and six 1-4 tree groves (`grove0`-`grove5`) at the
      old gtree spots between the houses. The 66 old ball trees were removed
      only after the new trees stood; the ground edges are now clean

### 6. Life
- [x] QA 18:55: section 5 accepted. Two things: the market has no path. Lay one
      (`landscape.py path market_path`) from the end of `church_path` or the
      road to the open side of the stalls. And run `python props.py snapshot`
      after EVERY item: the last one was missing (check the file time)
      — 2026-12-27: `market_path` branches off `church_path` at the church
      porch, runs round the church's east side and ends on the open south
      side of the stall row; snapshot run after every item from here on
- [x] goods on the market stalls (`PROPS.md`): fruit on one, vegetables on one,
      tools on one, cloth on one. Neat groups, one kind next to the other.
      — 2026-12-27: stall_1 apples + oranges, stall_2 carrots + cabbages,
      stall_3 standing hammers + lying axes, stall_4 tunics + robes; two
      groups per counter, checked in the pictures
- [x] props in yards and at doors: barrels, crates, sacks, broom, bucket,
      flowers. Two to four per house, not in the way of the door.
      — 2026-12-27: 2-4 props per house on the side away from the door
      (barrel+buckets / crate+broom / sack+flowers), all checked in the
      add-views; two buckets that landed inside house10's footprint and two
      on house13's lane were moved onto open grass; house12's broom moved
      off the door steps. Snapshot `yard_props_done`
- [x] people (`CHARACTERS.md`): innkeeper at the tavern, smith at the smithy,
      three sellers behind stalls, two guards at the road, a hobo, a farmer in the
      field, four villagers who walk between houses with `--loop`.
      — 2026-12-27: 13 characters; hobo first landed on the church roof and was
      moved to the church-door grass; sellers turned to face the customers; the
      four walkers loop west/middle/east house groups, routes checked from above.
      Snapshot `people_done`

### 7. Last touches in the village
QA 19:40: section 6 accepted, with two faults that came from the tools and are
fixed: barrels, sacks and crates were as tall as a person (`props.py` now uses
real sizes, all placed props are corrected), and the innkeeper stood on the
tavern ROOF (`character.py` no longer picks a roof).
- [x] innkeeper_tom — 2026-12-27: re-added with the same seed one step
      outside the tavern door, on the wall side by the front crate, facing
      down the lane; the lane stays open for walker2
- [x] everyone who only stands gets something to do, with `script ... --loop`:
      the smith faces the anvil and hammers, sellers talk, wave and beckon,
      guards look and salute, the hobo sits on the ground or drinks, the farmer
      picks things up, the innkeeper waves. Mix in `idle` or `look` pauses
      — 2026-12-27: all nine standing characters scripted with idle/look
      pauses; pictures checked, nobody on a roof, wall or tree
- [x] the yard props are smaller now. Look at each house once
      (`props.py show X Y --wide 5`): a barrel, sack or crate that stands alone in the
      grass moves to the wall. Nothing on a path — 2026-12-27: all 15 houses
      checked and their pictures opened; house1's sack, house6's barrel (it sat
      stuck in the chimney corner), house13's barrel and house14's sack moved to
      the wall; nothing sits on a path

### 8. Woods (`LANDSCAPE.md`)
- [x] `west_wood`: a dense wood in the free north-west (x -76 to -30, y 12 to 32),
      oak and pine mixed, bushes, rocks. Keep 3 m from the creek and the houses.
      A winding path from the west end of the road to a clearing in it —
      2026-12-27: oak+pine at density 12 with bushes and rocks; the south edge
      carries a 10x6 m notch as the clearing; `west_wood_path` winds from the
      lane's west end past house0 into the notch
- [x] `deep_wood`: a dark pine wood in the south (x -60 to 30, y -50 to -62),
      joined to `south_wood`, with a path from the coop2 or granary3 path —
      2026-12-27: pine band at density 10 touching south_wood's south edge;
      `deep_wood_path` runs from granary3_path's south end into it
- [x] a dungeon entrance in the clearing of `west_wood`: `kits/dungeon_gate.json`,
      a mossy stone arch with a dark doorway, steps, two torches or lanterns
      and broken walls beside it. Draft first — 2026-12-27: drafted, then built
      at -61 20 facing south; the notch was widened to hold it and
      `west_wood_path` re-routed to its steps
- [x] animals (`CHARACTERS.md`): three boars in `deep_wood`, a pack of three
      wolves in `west_wood`, on slow `--loop` walks that stay in the woods
      — 2026-12-27: boars walk the deep_wood_path corridor and its west end,
      wolves patrol the gate clearing and the two cluster edges; every loop
      picture checked, all stay inside their woods

### 9. Dungeon (`DUNGEON.md`)
- [x] dungeon `under_wood` — 2026-12-27: crypt theme, 12 rooms, seed 1 map
      picked after comparing seeds 1-4: a straight spine from the south
      entrance up barracks/shrine/crypt to the boss hall (one way in),
      treasure room behind the boss, side branches jail/hall/den on the west
      and storage/library/kitchen on the east. Built, populated with 1 boss
      and 13 goblins on loop scripts, every room picture and the boss hall
      opened; scene `dungeon_under_wood`, unsaved; closed back to the village

## Problems

(none yet)
