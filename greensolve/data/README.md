# Data folder layout

One layout, one naming rule. The `greensolve/paths.py` module resolves
the run folders, assets and layouts. Three sample-footage scripts still
join `sample_footage/` directly; everything else resolves through
`paths.py`.

## Folders

| Folder | Contents | Regenerable |
|---|---|---|
| `assets/` | Shared input assets. `person.glb` is the rigged person model used by the test footage scripts. | No (downloaded once) |
| `layouts/` | `set_layout.json` (measured tag records) and `set_layout_points.json` (solver corners built by `build_layout.py`). | Points file yes |
| `print/` | Printable A4 marker sheets from `make_print_sheet.py`. | Yes |
| `demo/` | Demo pipeline artifacts: footage.mp4, solved csv, report, stills, corridorkey_out. | Yes |
| `external/` | Third-party test clips and everything made from them. Ignored by git: licences forbid hosting. | Download again |
| `sample_footage/` | The real sample clip `replica_apriltag.mp4` plus derived reports. `frames/` and `annotated/` are regenerable and stay out of git. | Parts |
| `synthetic/run_NNN/` | Generated synthetic solver tests. One numbered run per scenario. | Yes |
| `test_footage/run_NNN/` | Generated test-footage generations. One numbered run per generation. | Yes |

## Numbering rule

Generated test data lives in numbered run folders: `run_001`,
`run_002`, and so on. An optional descriptive suffix may follow the
number, for example `run_002_13tag`. The highest number is the current
run. Scripts resolve the newest run by default.

To target a named run, pass `--run=NAME` (scripts that accept it) or
call `paths.run_dir("test_footage", "run_002_13tag")`.
`make_test_footage.py --new-run` creates the next numbered run.

## Current runs

- `test_footage/run_001_4tag` — archived. Outputs of the early four-tag
  test: marker renders and aligned blends. The footage itself was
  replaced by the 13-tag generation.
- `test_footage/run_002_13tag` — current. 13 tags, 90 frames, 30 fps.
  Contains gt.json, frames, tags, test_footage.mp4, test_camera.csv,
  test_report.json, test_footage_scene.blend, check_frames and
  corridorkey_out.
- `synthetic/run_001` — Phase 0 synthetic validation frames, camera csv
  and solve report.
- `synthetic/run_002_two_floor` — one sample frame of the two-floor
  scenario with cross marks.
- `synthetic/run_003_occlusion` — occlusion scenario: a box wall hides
  wall tag 11 on every frame. One sample frame kept.
- `synthetic/run_004_fast_pan` — 60 fps whip pan scenario. One sample
  frame kept.
- `synthetic/run_005_moving_occluder` — a sliding box crosses the wall
  tags across the arc. One sample frame kept.