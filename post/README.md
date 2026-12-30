# Post: message bubbles and DaVinci Resolve

The cut is made in DaVinci Resolve Studio 18.6.5 (`Z:\Davinchi Resolve 18.6`).

## Link to Resolve

`py -3.10 post/resolve_link.py` lists the open project, its clips and the
timeline. It changes nothing. It needs:

- Python 3.10. The library of this Resolve crashes Python 3.11 and 3.12.
- In Resolve: Preferences > System > General > "External scripting using" = Local.
  It was off on 2026-12-30, so the link is **not tested against a project yet**.

## Message bubbles

`python post/bubbles/concepts.py` draws five looks on frames of our own shots into
`post/bubbles/concepts/` (gitignored, it shows the actors): A parchment,
B classic MMO, C wooden sign, D floating text, E pixel bubble. `overview.png`
shows all five on one shot. Names and lines are placeholders. The user has not
chosen a look yet.

Shots 13 and 14 have heads close to the top edge: there the bubble has to go
beside the head, or may cover an NPC's hat.
