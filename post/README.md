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
is taken), in the middle of the picture. Move it above the head with the
clip's Position in the Inspector. To change a line, delete the clip and add a new one.

- Colours: yellow, white, cyan, red, green, purple, flash1 to flash3, glow1 to
  glow3, rainbow. Motions: wave, wave2, shake, scroll, slide.
- They can also be typed in front of the line, as in the game: `wave:red:Hello`.
- The panel needs no external scripting. **It has not been used in the real
  Resolve yet**; its logic is checked against a stand-in by `chat/test_panel.lua`.
- The letters are Tahoma Bold without smoothing, not the game's own font.

Files in `post/chat/`: `chat_text.py` draws the pictures (`--demo` makes `demo.mp4`
with all effects), `panel.lua` is the window, `Chat Text.lua` the menu entry,
copied to `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility`.
`clips/` holds the pictures of every line; the Resolve project reads them there,
so do not delete lines that are in use.

## Concepts

`python post/bubbles/concepts.py` draws the five looks the user chose from
into `post/bubbles/concepts/` (gitignored, it shows the actors).

Shots 13 and 14 have heads close to the top edge: there the text has to go
beside the head, or may cover an NPC's hat.
