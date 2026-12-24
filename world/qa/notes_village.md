# QA vision notes — village
Per-area inspection: renders under out/qa/views/<area>_<cam>.png (8 cams per
floor area: 4 top corners inward, 4 center outward). Approve an area, then
delete its cameras and move to the next area.

## village_hall (floor_gf, tavern ground floor)
- floor_gf_c_ne: room reads correctly — tables, stools, hanging lantern on its
  rod, open door with exterior visible, wall shelf on the right. The bar
  counter mass fills the right foreground: this corner is useless for the bar;
  inspect the bar from floor_gf_c_sw / floor_gf_o_s instead.
- Bar joint: script flags bar_main_panel x bar_return_panel gap 0.006 and
  bar_main_top x bar_return_top gap 0.006 — visible seam at the L-joint;
  bar_main_panel x bar_return_top 0.096 means the return top does not meet the
  main panel at all. Fix: close the joint (weld or overlap the boxes).

## cottage_a / cottage_b (ca_*, cb_*)
- Second floors render from 8 cams each; mantel candle sits on the mantel
  (supported), fireplace opening reads, rug/chair/table placement sane.
- Script floats: ai_tankard_a, ai_lantern_bar (z=3.9, nothing beneath) — these
  are the 2F cups/lantern; they hang in mid-air. Fix: attach to shelf/beam or
  drop onto a surface.

## process
1. render area cams, 2. vision pass over the PNGs, 3. user approves area,
4. delete area cams, 5. next area.
