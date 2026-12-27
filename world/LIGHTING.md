# Day and night

`lighting.py` gives the open village a sun, a moon, a sky with stars, windows
that glow in the evening and street lamps. One number controls it all: the hour,
0 to 24. It does not save the .blend. Do not add lights by hand.

Run it in `world/`. Open every image it prints.

| Command | Does |
| --- | --- |
| `python lighting.py day` (`dawn`, `dusk`, `night`) | switch |
| `python lighting.py time 16.5` | any hour |
| `python lighting.py animate 17 22 --frames 1 250` | the hour changes during the film |
| `python lighting.py show --at 7 -12 --hours 12 23` | pictures; the hour of the scene stays |
| `python lighting.py rooms tavern` | dark rooms with daylight from the windows; without a name: all buildings |
| `python lighting.py lamp 12 -8 20 -9` | street lamps at X Y, X Y |
| `python lighting.py unlamp lamp_03` | remove a lamp |
| `python lighting.py setup` | first time, and again after a new building |
| `python lighting.py info`, `remove` | what is set; take everything away |

A negative X first? Write `--`: `python lighting.py lamp -- -3 -10`.

By hand in Blender: select the object `day_night` (collection `Lighting`), open
Object Properties, Custom Properties, and drag `time`. Use Rendered view to see it.
The hour can have keyframes like any other value. `day`, `dusk`, ... and `time`
take keyframes away.

- Lamps burn from about 18:00 to 6:30. About one house window in four stays dark.
- In a kit building, a `light` beside a part with an id that starts with
  `outlamp` burns only in the evening. All other house lights always burn.
- Rooms: a light probe per room keeps the sky light out, and a soft light behind
  every window brings the day in (collection `Room_Light`). The sun shines through
  the glass. Run `rooms NAME` again after you build or move that building.
  Only kit buildings have it.
- A lamp is refused on a road, too near to a thing, or where a character walks.
- Dungeons have their own light and no day.
- Pictures use the graphics card. While Qwen works on the same card, a picture
  can stop it with "the KV pool had no room". Wait until it is done.
