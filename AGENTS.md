# Agent rules for film-project

These rules are mandatory for every agent session in this repo.

## Workflow

- Blender scene work (any .blend, especially world/village/*.blend) goes
  through the BlenderMCP bridge (addon, socket port 9876) against the
  live Blender session only. Never edit a .blend with a headless
  `blender --python` script or a generated fix script.
- The .blend files are the source of truth. The world `build_*.py`
  scripts are legacy records of how scenes were first assembled; do not
  run them to change scenes.
- greensolve solver code runs headless as pure Python (solve, validate,
  encode, report). Blender-facing test scripts build throwaway test
  scenes only, never world scenes.
- Group new scene objects into named collections; never leave them
  loose in the root collection. Move whole collections or parent groups
  when moving or scaling an assembly.
- Make targeted edits and check only what you changed. No full-scene
  scans.
- Commit often; the repo is the rollback safety net.

## Documentation is mandatory

Every session that changes project state MUST, in the same commit:

1. Update HANDOFF.md with the new current state and open items. Keep it
   current-state only — compress, do not append session logs.
2. Update any doc your change invalidates (README.md, world/README.md,
   BACKLOG.md, DOCS.md file map).
3. Link any new doc from README.md and the DOCS.md file map.

Verify that paths and commands exist before writing them into a doc.
Full rules and the file map: DOCS.md.