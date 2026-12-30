# Documentation rules

Docs must match reality. A stale doc costs every fresh agent time and
trust. These rules are mandatory for every session and every commit.

## File map

| File | Role | Update when |
| --- | --- | --- |
| README.md | Entry point: what the project is, layout, how to run | layout or commands change |
| HANDOFF.md | Living current state: rules, decisions, environment, state, open items | any state change; keep compressed |
| AGENTS.md | Rules agents must follow | rules change |
| DOCS.md | These rules; the doc file map | rarely |
| BACKLOG.md | Gap record: done items kept as record, open items listed | items complete or open |
| world/README.md | World scene state, QA tooling, style kit | world scene or tooling changes |
| world/VILLAGE_PLAN.md | Village layout plan and zone table | layout decisions change |
| greensolve/README.md | Solver details | solver changes |
| world/ai_assets/ASSET_PLAN.md | Prop production plan: what to paint and make, phases, status | an item lands or a phase changes |
| world/ai_assets/PROP_KIT.md | How to make props from recipes with prop_kit.py | prop_kit.py shapes, keys or commands change |
| world/ai_assets/CREASE_TEX.md | How to texture props with crease_tex.py | crease_tex.py commands or spec keys change |
| world/ai_assets/TRIPIO.md | How to make prop meshes with tripio.py next to Basalt | tripio.py commands, exit codes or limits change |
| world/WORLD_MOVE.md | How to move buildings and props with world_move.py | world_move.py commands or world_things.json format change |
| world/BUILD_KIT.md | How to model and furnish buildings and structures with build_kit.py | build_kit.py commands, parts or keys change |
| world/PROPS.md | How to place finished props with props.py | props.py commands change |
| world/REBUILD_PLAN.md | Work list for replacing the placeholders in the village | an item is done or added |
| world/CHARACTERS.md | How to make, place and animate people, animals and monsters with character.py | character.py commands, presets, items or actions change |
| world/LIGHTING.md | How to switch day and night and place street lamps with lighting.py | lighting.py commands or the hour rules change |
| world/TAVERN_PLAN.md | Work list for the new tavern (kits/tavern.json) | a step is done |
| world/DUNGEON.md | How to make dungeons with dungeon.py | dungeon.py commands, themes or rooms change |
| world/TOOLKIT_PLAN.md | Work items and decisions for the character and dungeon tools | a tool item is added or done |
| world/LANDSCAPE.md | How to make water, roads, forests (landscape.py), ground textures and grass (meadow.py) and fields (fields.py) | landscape.py, meadow.py or fields.py commands change |
| greensolve/STAND_IN_STICK.md | Plan: marked green stick for a virtual sword or staff, fold-up tag block for a cup, test shoot | the stick is built, filmed, or the method changes |
| greensolve/blender_addon/FILMKIT.md | User guide: footage to relit shot with the Film Kit panel | a step, slider or limit of Film Kit changes |
| greensolve/plate_test/README.md | Real plate test without AprilTags: steps, result, traps | the scripts or the approach change |
| greensolve/tag_block_test/README.md | Test on our own footage: tag blocks replaced by gold and ornate cubes, result and lessons | the scripts or the approach change |
| greensolve/shot_batch/README.md | Our clips prepared one by one for placing in the village: steps, clean-up, final render, lessons | the scripts or the list of used clips change |
| greensolve/MARKERS.md | Marker printing and placement | marker conventions change |
| greensolve/data/README.md | Run folder layout | run layout changes |
| post/README.md | Link to DaVinci Resolve, message bubbles | the link, the bubble look or the scripts change |
| PLAN.md, RESEARCH.md | Historical session notes | never; history only |

## Rules

1. Change state, change docs, same commit. If your change invalidates a
   documented fact, fix that fact before you commit.
2. HANDOFF.md carries current state only. When a detail stops being
   current, remove it; git history keeps it. Never append session logs.
3. Everything a doc says must be true now: paths exist, commands run,
   file names match. Check before writing, not after.
4. New docs get a row in the file map above and a link in README.md.
5. Scene work is MCP-only (AGENTS.md). Docs must never instruct a
   headless .blend edit.
6. Commit docs with the changes they describe. Same-commit is the
   default; a doc-only commit is acceptable when docs catch up after
   the fact.

## Check before committing

- HANDOFF.md current state reflects this session.
- No broken paths or commands in the docs you touched.
- New docs are in the file map and linked from README.md.
- Regenerable or large outputs are in .gitignore, not committed.