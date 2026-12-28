# Stand-in stick for a virtual sword or staff: build and test shoot

Status: plan of 2026-12-28. The stick is not built and Film Kit has no code
for it yet. The test shoot decides whether the method is good enough.

## Idea

The actor holds a green stick with four coloured marks. CorridorKey removes
the green, so the fingers stay and the virtual grip shows between them. The
marks tell Blender where the stick is and where it points.

![The stick to scale, on set, and as a virtual sword](stand_in_stick.png)

## Build the stick

- A light, stiff round stick, 90 cm long, about 2.5 cm thick (plastic pipe or
  wood). It must not bend when swung.
- Paint it matt, in the same green as the screen. No gloss.
- Four marks. Measure from the grip end to the middle of each mark and write
  the real numbers down to the millimetre:

| Mark | Place | Colour |
| --- | --- | --- |
| Ball, 4 cm | 0 cm, grip end | blue |
| Band, 4 cm wide | 35 cm | magenta |
| Band, 4 cm wide | 60 cm | magenta |
| Ball, 4 cm | 90 cm, tip | magenta |

- The hand holds between 5 and 30 cm, so it covers no mark.
- Foam balls and matt tape or paint. Nobody wears blue or magenta in the test.
- The tip ball must be soft and fixed well. Nobody stands within reach of a
  swing, and nothing is hit with the stick.

A staff works the same way: a longer stick, the same four colours, the hand
between two marks.

Why four marks: in a simulation (3 m away, 1920 wide, 0.7 px noise, distance
of the hand known to 10 cm) the typical direction error is 4 to 5 degrees with
only the two balls, and about 1 degree with the bands. If the tip is hidden it
is up to 3 degrees.

## Film the test

The green screen and tape crosses as in blender_addon/FILMKIT.md. Actor about
3 m from the camera, whole body and stick in frame. 60 fps, normal colour, as
much light as possible.

Fast shutter times keep the marks sharp. Smear of the tip at 3 m, in pixels:

| Speed of the tip | 1/200 s | 1/500 s | 1/1000 s |
| --- | --- | --- | --- |
| slow, 2 m/s | 4 | 1 | 1 |
| brisk, 5 m/s | 9 | 4 | 2 |
| full swing, 10 m/s | 18 | 7 | 4 |

The tip ball is about 14 px wide, so at 1/200 s a full swing smears it beyond
its own size. 1/1000 s needs five times the light of 1/200 s.

Five takes of about 10 seconds:

1. Camera still, 1/500 s. Stick held upright, then level, then pointed at the
   camera. Two seconds each, without moving.
2. Camera still, 1/500 s. Slow movement in all directions, change of hands.
3. Camera still, 1/500 s. Stick in front of the body, then behind the back,
   then in front again.
4. Camera still, 1/1000 s or the fastest the light allows. Three swings: slow,
   brisk, full.
5. Camera moving, 1/500 s. Walk with the stick, one brisk swing.

Note for each take: shutter time, and the height of the actor once.

## What counts as good

| Check | Take | Goal |
| --- | --- | --- |
| Virtual stick covers the real one | 1, 2 | within 3 px |
| No shaking when held still | 1 | under 1 px |
| Fingers in front of the grip, no green rim | 2 | clean by eye |
| Blade in front of or behind the body correctly | 3 | at most 5 frames corrected by hand |
| Marks found in a brisk swing | 4, 5 | 9 of 10 frames |

If only the full swing fails, the method stands and full swings get hand
corrections. If take 2 fails, a real prop is the better way.

## Known limits

- The marks do not show the twist of the stick. For a flat blade the edge is
  set by hand at a few frames.
- The marks are not green, so the key keeps them. They must be painted out or
  covered by the virtual sword.
- Where the green stick crosses the body there is a hole in the actor. The
  blade covers it only if it is at least as wide as the stick.
- A blade that lights up its surroundings needs a lamp fixed to it in Blender.

## Block with tags for a cup or lantern

Print `data/print/tag_block_a4.pdf` (two versions, one A4 page each) at 100 %.
It folds to a block of 65 mm with a 52 mm AprilTag 36h11 on each side, ids 100
to 105. `python greensolve/scripts/make_tag_block.py` makes it again and writes
the tag corners to `data/layouts/tag_block.json`.

- Page 1, two greens, should key out like the screen. This is not tested with
  CorridorKey or a real print. Page 2, black and white, is the fallback.
- Film in 4K and read the tags from the original file. In a simulation nearly
  all tags are read up to 3 m, at 4 m about half with 4 px smear. In footage
  reduced to 1920 wide only up to 2 m.
- Hold it by two opposite sides, so that the others stay visible.
- To cover the block from every side, the virtual cup must be about 9 cm wide
  or more.
- If the printed side is not 65 mm, write down the measured size.

## If the test passes

Film Kit gets one more step: find the four marks, work out the stick in every
frame, and offer an empty that any sword or staff can be attached to. Then a
frame number from which an object that lies in the village follows the stick.
