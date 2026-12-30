# Post: message bubbles and DaVinci Resolve

The cut is made in DaVinci Resolve Studio 18.6.5 (`Z:\Davinchi Resolve 18.6`).

## Link to Resolve

`py -3.10 post/resolve_link.py` lists the open project, its clips and the
timeline. It changes nothing. It needs:

- Python 3.10. The library of this Resolve crashes Python 3.11 and 3.12.
- In Resolve: Preferences > System > General > "External scripting using" = Local.
  It was off on 2026-12-30, so the link is **not tested against a project yet**.

## Chat text (the chosen look: D, floating text)

In Resolve, on the Edit page: Workspace > Scripts > **Chat Text**. Put the
playhead where the line starts, type it, choose colour, motion and seconds, press
Add. The line lands on a video track called "Chat" ("Chat 2" and so on if that
is taken), in the middle of the picture, or over a head if you choose somebody at Follow.
To change a line, delete the clip and add a new one.

- Length: Seconds 0 picks the time from the length of the text (2 s plus 1 s
  for 14 letters, at least 3 s). Every line has 20 spare seconds: drag the
  end of its clip out. In the spare time waves and flashes go on, glow, scroll and
  slide start over, shake stays still.
- Colours: yellow, white, cyan, red, green, purple, flash1 to flash3, glow1 to
  glow3, rainbow. Motions: wave, wave2, shake, scroll, slide.
- They can also be typed in front of the line, as in the game: `wave:red:Hello`.
- The panel needs no external scripting. It has drawn a line in the real
  Resolve (2026-12-30); adding a second line failed on a number that Resolve
  puts into its lists (`__flags`), fixed, not confirmed yet. Its logic is checked against a stand-in by `chat/test_panel.lua`.
- The letters are Tahoma Bold without smoothing, not the game's own font.

### Text that follows a head

No tracker needed: the head positions of all 17 finished shots are worked out
beforehand and lie in `chat/heads/`.

1. Playhead on the shot, where the line should start. Press **Who is here?**
2. Choose the person at **Follow**, type the line, press Add. Leave the clip's
   Position at 0: the movement is already in the pictures.

- The panel knows a shot by its file name (`shot_13.mp4`, `horadric_3.mp4`). It
  takes trims and the clip's Zoom and Position into account as they are at
  that moment, but not keyframed zooms, speed changes, rotation or crops.
- After you trim, move or zoom the shot, delete the line and add it again.
- A Fusion clip or compound clip hides the shot: put the plain shot there.
- With no room above the head the text goes beside it. The text can be dragged
  out up to 20 s, but not past the point where the person or the shot ends.
- White shirt and Purple hoodie are the actors. Villagers and animals too small
  or hidden are left out. In shot 20 the villagers are followed behind the
  actor and out of the picture as well.
- Following is checked against the stand-in timeline and on the footage, not
  yet in the real Resolve.

By hand, for other footage: put text and shot in a New Fusion Clip, add a Tracker as
a side branch of MediaIn1, track, then connect the Merge's Center to Tracker1 >
Offset Position. It slips easily when the head is covered.

To work the paths out again (after a new render of a shot): `chat/matte_tops.py`
reads the mattes, `chat/actor_heads.py` picks the actors (with marks read by
eye), `chat/npc_heads.py` reads the villagers from the shot's .blend in Blender
without saving it, `chat/merge_heads.py` writes `heads/`. Each file says how to
call it.

Files in `post/chat/`: `chat_text.py` draws the pictures (`--demo` makes `demo.mp4`
with all effects), `panel.lua` is the window, `Chat Text.lua` the menu entry,
copied to `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility`.
`clips/` holds the pictures of every line; the Resolve project reads them there,
so do not delete lines that are in use.

## Concepts

`python post/bubbles/concepts.py` draws the five looks the user chose from
into `post/bubbles/concepts/` (gitignored, it shows the actors).
