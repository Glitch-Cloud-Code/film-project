# World

The 3D game world for the film project, built in Blender in the Old
School RuneScape manner: low-poly chunky geometry, flat shading, plain
saturated colours, no textures.

## Files

- `osrs_style.py` — the style kit. One palette, one material cache, and
  the primitive helpers (`box`, `cylinder`, `sphere`, `tri_prism`) plus
  reusable props (`barrel`, `stool`, `round_table`, `bottle`, `lantern`).
  Every helper forces flat shading, so scenes stay consistent.
- `build_tavern.py` — builds the tavern, saves `tavern/tavern.blend`
  and renders four preview stills into `tavern/renders/`.

## Run

Headless with Blender 5.2:

    D:\Blender\blender.exe --background --python build_tavern.py

The script rebuilds the scene from nothing every run, so edits to the
source are safe to re-run at any time.

## The tavern

A two-floor building, 8 m by 6 m, in the British reading: the ground
floor holds the entrance, the open hearth and storage; a solid step
stair runs up to the first floor, which is the tavern hall with the bar.

First floor contents:

- An L-shaped bar counter: a main run along the front wall and a return
  along the left wall, with light wood tops.
- A back bar against the front wall: back panel, side panels, three
  shelves, bottles in four tints, and three brass taps on the counter.
- Two round tables with stools, a barrel used as a side table.
- Two hanging lanterns, ceiling beams, two windows with daylight fill.

Ground floor contents:

- Double door with a hanging sign outside.
- An open hearth on the right wall with fire glow, logs and mantel, and
  a chimney that runs through the roof.
- Two tables with stools and two barrels.

The roof is a steep gable with plaster gable ends and a ridge beam. The
first floor carries dark timber boards on the outside, the Tudor look.

## Preview cameras

- `cam_exterior` — the whole building from the front right.
- `cam_ground` — the ground floor hearth.
- `cam_bar` — the bar and back bar from the hall. This is the hero shot.
- `cam_hall` — the first floor hall from above the stair.

## Lighting notes

The view transform is Standard, not AgX: flat, saturated colours in the
OSRS manner. Interior warmth comes from the hearth, the lanterns and
the window fills. The window area lights sit just inside the windows so
they light the room, not the facade.