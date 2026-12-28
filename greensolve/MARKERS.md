# Markers: print and placement

Since 2026-12-28 the main method is tape crosses on the green walls and floor
(12 or more visible, some depth between them) plus one measured 2 x 2 m floor
square. See `plate_test/README.md`. The AprilTag steps below are the backup.

## What to print

- Sheets live in `data\print\`: `marker_sheet_00.png` and `marker_sheet_01.png`.
- Each sheet is A4 at 300 DPI. Tags are AprilTag 36h11, ids 10 to 13, side 120 mm.
- Regenerate with other sizes or ids:
  `python scripts\make_print_sheet.py --side-mm 150 --ids 10,11,12,13,14,15`
- Print on matte paper at 100 percent, or actual size. Turn off fit to page.
- Glossy paper adds glare and hurts detection. Matte only.
- Check the scale before the shoot. Measure the printed 100 mm square and one
  tag side with a ruler. Record the true tag side in `data\layouts\set_layout.json`.
  Printers shrink pages. The solver uses the measured size, so a shrunken print
  still solves if you record it honestly.

## Placement on set

The goal is simple: every frame of every take must show at least three tags,
spread across depth and height.

- Spread markers across the room. Do not cluster them on one wall.
- Put one tag on a stand at head height near the green screen.
- Put one tag on a stand at mid room, at a different height.
- Put one tag high on a side wall or on a tall stand.
- Put one tag low, on a floor board at the room edge.
- Face tags toward the camera positions. Keep the tilt under about 60 degrees.
- Keep tags off the green screen surface. Mount them on stands, foam board, or
  walls outside the keyed green area.
- Keep tags out of the actor path. The actor may cross in front of one tag, but
  must never block all tags at once.
- Avoid glare and shadows crossing a tag face. Check on the monitor before each
  take, and move a stand if any tag reads blurred or washed out.
- Back each sheet with foam board or cardboard. Tape the corners flat.

## Record the geometry

1. Pick one fixed origin: a floor corner behind the camera. X points right,
   Y points up, Z points toward the green screen. All values in millimetres.
2. Measure each tag centre with a tape measure. Measure the tag side too.
3. Edit `data\layouts\set_layout.json`. Fill centre_mm, facing, and side_mm for every
   tag id on the set. Facing is the direction the tag front points: +x, -x,
   +y, -y, +z, or -z.
4. Run `python scripts\build_layout.py`. It writes `data\layouts\set_layout_points.json`
   with four corner points per tag, which the solve scripts load instead of the
   synthetic layout.
5. Re-run the solve on the recorded footage and check the reprojection error in
   the report. Under 5 pixels at 1080p means the geometry is usable.

The example values in `set_layout.json` are placeholders. Replace them with the
real measurements before the on-set solve.