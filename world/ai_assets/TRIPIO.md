# Make prop meshes with tripio.py

`tripio.py` turns a reference picture `refs/NAME.png` into a mesh
`gen_NAME.glb` with TripoSG. The assistant model (Basalt) and TripoSG do
not fit on the GPU together, so the tool pauses Basalt, makes the meshes
and loads the assistant model again.

Run from `world/ai_assets`:

```
python tripio.py check                     is everything ready? changes nothing
python tripio.py list                      references, and which have a mesh
python tripio.py run veg_potato tool_axe   make meshes
python tripio.py status                    result of the current or last run
python tripio.py recover                   give the GPU back to Basalt
```

## Rules for agents

1. Run `run` as a normal command and wait. Do NOT set a timeout and do NOT
   put it in the background. It prints `RESULT:` when the meshes are saved
   and the assistant model is loaded again. Expect 1 to 5 minutes per
   image, sometimes 20.
2. If the command is stopped early, generation stops too and the model
   comes back. Finished meshes stay. Run the same command again: it skips
   what is done.
3. Existing meshes are skipped. `--force` replaces them; use it only when a
   new shape is wanted.
4. Do not unload, pause or restart Basalt yourself.
5. A new prop needs `refs/NAME.png` first: one object, whole, on a plain
   background.

Options for `run`: `--faces N` (default 20000; the small market props use
3000), `--seed N` (another seed gives another shape), `--force`.

## Exit codes

| Code | Meaning | Do this |
| --- | --- | --- |
| 0 | all meshes ready | continue |
| 1 | some failed, or the run was stopped | run the printed retry command once; then try another `--seed` or a better picture |
| 2 | wrong name or option, nothing done | fix the command |
| 3 | machine not ready | read the PROBLEM line; do not loop |
| 4 | meshes may be ready, Basalt is not back | `python tripio.py recover` |

## Limits

- Works with Basalt on port 8090 (`TRIPIO_PORT` changes it). It cannot
  unload Strata. With no Basalt running it uses the GPU directly.
- While meshes are made, Basalt refuses requests from every other session.
- Logs: `.tripio/run.log` and `.tripio/batch.log`.
- After changing the tool run `python test_tripio.py` (about 40 s, no GPU).
