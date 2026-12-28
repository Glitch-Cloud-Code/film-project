# Film Kit: from raw footage to the finished shot

Film Kit is the panel in Blender that takes green-screen footage, finds the
camera move, keys the actor with CorridorKey, puts the actor into the village
and lights them with the light of the village.

![Panel](filmkit_panel.png)

## Set up once

1. Film Kit is installed for Blender 5.3. In Blender: Edit > Preferences >
   Add-ons, search "Film Kit", tick the box.
2. After a change in `greensolve/blender_addon/filmkit/`, copy its .py files to
   `%APPDATA%\Blender Foundation\Blender\5.3\scripts\addons\filmkit\`.
3. CorridorKey: Film Kit uses the enabled add-on. If there is none, it loads
   the files installed for another Blender version, for that session only.
   CorridorKey 2.0.0 says it supports Blender below 5.3.0. It worked in 5.3.1
   in our tests, but its maker has not approved that.

## Film it

- Stick tape crosses on the green wall and floor, at different distances. Aim
  for 12 or more in view at all times; 8 is the least. White or dark tape both
  work. Keep them 30 cm away from the feet.
- Mark two floor crosses exactly 2 m apart. This gives the true size.
- Move the camera sideways, forward or back. Turning on the spot gives no depth.
- Keep the feet in frame for at least part of the shot. Step 3 needs them.
- Soft, even light on the actor relights best. Hard shadows on the face stay.
- Pocket 3: no digital zoom, one fixed setting for the whole shot, 1/200 s
  shutter or faster to keep the crosses sharp.

## Do it

Start with File > New > General, press A then X to delete everything, and save
the file. In the 3D view press N and open the Film Kit tab. Press the buttons
from top to bottom; the box at the top tells you the result of each.

| Button | What you set first | A good result |
| --- | --- | --- |
| 1 Prepare footage | Footage: the movie, or one picture of a sequence. Widen: 1. Largest width: 1920 | 12 or more crosses per frame, no "no actor found" |
| 2 Track camera | Lens: 20 for the Pocket 3 | error below 0.5 px, all frames |
| 3 Find floor | Size from: Actor height, or Two crosses (see below) | floor flat to 20 mm or less |
| 4 Key with CorridorKey | nothing | "keyed N frames" |
| 5 Prepare actor | nothing | "actor ready" |
| 6 Build shot | World: `world/village/village_layout.blend`, World scene: `Village Layout` | the village and the actor appear |

Your village file is only linked. Film Kit never changes it.

**Place the actor.** Put the 3D cursor (Shift + right click) on the spot before
step 6, or select the empty `FK_Spot` afterwards and move it (G) and turn it
(R, Z). Camera and actor follow. Then press **Drop to ground**. Numpad 0 looks
through the camera; Z > Rendered shows the light.

**Two crosses.** After step 2 open a Movie Clip Editor, choose the clip
`FK_Track`, select the two measured crosses (Shift + click), set Size from to
Two crosses, type the distance, and press step 3.

**Floor wrong?** Select 3 or more floor crosses in the same way, set Floor to
Selected, and press step 3 again. This works with Size from: Actor
height only, because both options use the selection.

## Relight

The actor has a computed body shape, so sun, sky, lamps and the shadows of the
houses act on them. Change the slider and look at the rendered view.

| Slider or button | Effect |
| --- | --- |
| World time | Hour in the village, 0-24. -1 is the hour saved in the village |
| Relight | 0 is the studio light as filmed, 1 is only village light |
| Remove studio light | Evens out light and shade from the shoot |
| Roundness | How strongly light wraps around the body |
| Brightness | Makes the actor lighter or darker |
| Foot shadow | Soft shadow under the feet |
| Light has changed | Press after you moved or turned the shot by hand |
| Add lamp for actor | A warm soft lamp beside the actor; move it like any lamp |

Any lamp you add in Blender lights the actor too. If a hard line crosses the
actor, it is most likely the shadow of a house or chimney: move `FK_Spot` a
metre.

## Render

Press **Render movie**. It writes `shot.mp4` into the shot folder. At 1080p
one frame takes about 2 s on the RTX 3070. Save the .blend to change it later.

## Practise

Footage: `greensolve/data/external/hcw_mmtest_wide/raw/hcw_mmtest_wide.0000.png`
with Widen 1.5 (this old camera squeezes the picture). The clip is not in git;
get it from https://www.hollywoodcamerawork.com/green-screen-plates.html.
Times on this PC for 215 frames: step 1 about 90 s, step 2 20 s, step 3 5 s,
step 4 3 min, step 5 1 min, step 6 a few seconds, render about 7 min.

## Limits

- Tested on one real clip, with an actor who stands still. The depth follows
  the feet in every frame, but a walking actor is not tested yet.
- One actor per shot. A jump, or feet hidden behind something, puts the actor
  at the wrong depth for those frames.
- The actor is a flat picture: nothing can go around them, and the shadow
  falls on the ground, less well on walls.
- The body shape is an estimate from the outline. It has no nose or fingers.

## Files in the shot folder

`plate` working pictures, `boost` for tracking, `hint` rough masks, `key`
CorridorKey output, `actor` cut-out actor, `relight` surface pictures,
`crosses.json`, `camera.json`, `placed.json`, `shot.mp4`. Every step can be
repeated; then repeat the steps after it as well.
