# Film Kit: from raw footage to the finished shot

Film Kit is the panel in Blender that takes green-screen footage, finds the
camera move, keys the people and props with CorridorKey, puts them into the
village and lights them with the light of the village.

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
- Several people: leave a gap of green between them at the first frame. People
  who touch from the first to the last frame count as one.
- Soft, even light on the actor relights best. Hard shadows on the face stay.
- Pocket 3: no digital zoom, one fixed setting for the whole shot, 1/200 s
  shutter or faster to keep the crosses sharp.

## Do it

Start with File > New > General, press A then X to delete everything, and save
the file. In the 3D view press N and open the Film Kit tab. Press the buttons
from top to bottom; the box at the top tells you the result of each.

| Button | What you set first | A good result |
| --- | --- | --- |
| 1 Prepare footage | Footage: the movie, or one picture of a sequence. Widen: 1. Largest width: 1920 | 12 or more crosses per frame, no "nobody found"; the list shows everyone |
| 2 Track camera | Lens: 20 for the Pocket 3 | error below 0.5 px, all frames |
| 3 Find floor | Size from: A height (whose, and how tall), or Two crosses (see below) | floor flat to 20 mm or less |
| 4 Key with CorridorKey | nothing | "keyed N frames" |
| 5 Prepare people and props | nothing | "N cut out and ready" |
| 6 Build shot | World: `world/village/village_layout.blend`, World scene: `Village Layout` | the village and the actor appear |

Your village file is only linked. Film Kit never changes it.

**People and props.** Step 1 lists everything it found in front of the green,
with a small picture. Each entry gets its own distance, light and shadow.

- Untick what does not belong in the shot, such as a light stand.
- *Part of*: for a thing that somebody holds or throws the whole time. It then
  stays at the distance of that person. A thing that is held from the start
  is already part of the person and has no entry.
- A prop that is picked up during the shot needs nothing: it stands on the
  floor until it is lifted, then it follows the person who touches it.
- One person listed twice: set *Part of* on the second entry to the first.

After a change here, repeat steps 3 to 6.

**Place the actor.** Put the 3D cursor (Shift + right click) on the spot before
step 6, or select the empty `FK_Spot` afterwards and move it (G) and turn it
(R, Z). Camera and actor follow. Then press **Drop to ground**. Numpad 0 looks
through the camera; Z > Rendered shows the light.

**Two crosses.** After step 2 open a Movie Clip Editor, choose the clip
`FK_Track`, select the two measured crosses (Shift + click), set Size from to
Two crosses, type the distance, and press step 3.

**Floor wrong?** Select 3 or more floor crosses in the same way, set Floor to
Selected, and press step 3 again. This works with Size from: A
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

- Tested on one real clip with one person, and on a test clip made from it: a
  second person walks past behind the first, and a box is picked up. The
  second person stayed within 7 cm of the true place. Real footage of several
  people is not tested yet.
- Feet that are hidden for up to 2 seconds are filled in from before and after.
  A jump, or a thing in the air that nobody touches, gets the wrong distance;
  for the thing, use *Part of*.
- Everyone stands on one flat floor. On a slope in the village only the person
  under Height of meets the ground exactly.
- Two people in clothes of the same colour who hug or wrestle can swap small
  parts. The picture stays right, only light and shadow of that part are off.
- Night shots need a graphics card with about 1.5 GB to spare: Film Kit gives
  Blender its largest shadow memory, because the village has 165 lamps. With
  less, shadows flicker.
- The actor is a flat picture: nothing can go around them, and the shadow
  falls on the ground, less well on walls.
- The body shape is an estimate from the outline. It has no nose or fingers.

## Files in the shot folder

`plate` working pictures, `boost` for tracking, `hint` rough masks, `key`
CorridorKey output, `actor` cut-out actor, `relight` surface pictures,
`subjects` who is where, `thumbs` the small pictures (`actor2`, `relight2`
and so on for further people), `crosses.json`, `camera.json`, `placed.json`, `shot.mp4`. Every step can be
repeated; then repeat the steps after it as well.
