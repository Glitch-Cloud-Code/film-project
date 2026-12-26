# Village Layout Plan

Coordinate system: metres, Z up. Undulating ground mesh (2 m grid) with
a shallow valley along the stream; every object is lifted to the terrain
height at its position. Believable medieval village: irregular clusters
along a winding lane, not a grid. Buildings turn toward the lane; plots
and yards follow the lane angle with jitter.

## Lane

Winding polyline from west to east, then on to the fields:

```
(-58,-8) (-40,-14) (-22,-6) (-4,-13) (14,-5) (32,-12) (50,-6) (62,-10)
```

Rendered as 40 rotated dirt segments, 3.2 m wide, each tilted to the
local ground slope. Every house sits 6-10 m off the lane on alternating
sides, rotated to the local lane angle plus jitter, so doors face the
lane; any house closer than 5.8 m to the lane is pushed outward.

## Zones

| Zone | Placement | Notes |
|---|---|---|
| House clusters | t = 0.12, 0.38, 0.62, 0.85 along lane | 4/5/4/3 cottages, irregular offsets |
| Yards | around each cottage | closed fence rect, gate gap on lane side |
| Outbuildings | 14 m off lane near clusters | coops, pens, granaries |
| Tavern + market | green at lane t=0.5, north side | tavern door toward green |
| Church | green, behind tavern | nave 8x14, tower, market square in front |
| Smithy | lane end, by stream and fields | open front toward yard |
| Fields | beyond last house, 6 strips | furrows run with lane angle |
| Stream | crosses lane at t=0.3 | ford stones where lane meets it |
| Woods | bands y 34..46 and -46..-34 | denser north and east |

## Believability rules

- No straight streets: the lane bends, houses follow it.
- Houses cluster in groups of 3-5, not isolated on a grid.
- Resources placed by need: water (stream/ford) at the smithy, fields
  beyond the last house, woods at the edges, market and church at the
  centre green.
- Yards are closed rectangles with a single gate on the lane side.
- Cottages get a door, two windows and a chimney; yards get fence
  posts; the green gets trees; fields get furrows; the stream gets
  rocks; the lane end gets hay stacks by the fields.
