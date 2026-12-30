"""Floating chat text with the old-school colours and motions, as a PNG sequence.

    python post/chat/chat_text.py --text "wave:cyan:Hello there" --seconds 3 --fps 50 --out DIR
    python post/chat/chat_text.py --demo          a film of all effects on shot 14

Effects can be typed in front of the line, as in the game, or given with
--color and --motion. One game step is 20 ms, so 50 fps shows every step.
"""
import argparse
import json
import math
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT, SIZE, SCALE = "C:/Windows/Fonts/tahomabd.ttf", 14, 3
LINE = 17                  # line height in game pixels
SPARE = 20                 # seconds drawn past the end, so the clip can be dragged longer
TURN = 2 * math.pi / 31    # one wave takes 31 steps, a whole number, so pictures repeat
WRAP = 28                  # longer lines are cut in two
PLAIN = dict(yellow=0xFFFF00, red=0xFF0000, green=0x00FF00, cyan=0x00FFFF,
             purple=0xFF00FF, white=0xFFFFFF)
COLORS = [*PLAIN, "flash1", "flash2", "flash3", "glow1", "glow2", "glow3", "rainbow"]
MOTIONS = ["none", "wave", "wave2", "shake", "scroll", "slide"]


def rgb(n):
    return (n >> 16 & 255, n >> 8 & 255, n & 255)


def mix(stops, t):
    """Colour at t (0 to 1) on a row of evenly spaced colours."""
    x = min(max(t, 0), 1) * (len(stops) - 1)
    i = min(int(x), len(stops) - 2)
    a, b = rgb(stops[i]), rgb(stops[i + 1])
    return tuple(round(p + (q - p) * (x - i)) for p, q in zip(a, b))


def color_at(name, step, total, i, count):
    if name in PLAIN:
        return rgb(PLAIN[name])
    if name.startswith("flash"):
        a, b = {"flash1": (0xFF0000, 0xFFFF00), "flash2": (0x0000FF, 0x00FFFF),
                "flash3": (0x00B000, 0x80FF80)}[name]
        return rgb(a if step % 20 < 10 else b)
    if name.startswith("glow"):      # one pass over the life of the line
        return mix({"glow1": (0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF),
                    "glow2": (0xFF0000, 0xFF00FF, 0x0000FF, 0xFF0000),
                    "glow3": (0xFFFFFF, 0x00FF00, 0xFFFFFF, 0x00FFFF)}[name], step / total)
    return mix((0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x4060FF, 0xFF00FF),
               i / max(count - 1, 1))


def parse(text, color="yellow", motion="none"):
    """Take 'wave:red:' off the front of a line, in any order."""
    while ":" in text:
        word, rest = text.split(":", 1)
        word = word.strip().lower()
        if word in COLORS:
            color = word
        elif word in MOTIONS:
            motion = word
        else:
            break
        text = rest.lstrip()
    return text, color, motion


def wrap(text, limit=WRAP):
    words = text.split()
    if len(text) <= limit or len(words) < 2:
        return [text]
    cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    return list(min(cuts, key=lambda c: max(map(len, c))))


class Line:
    """Draws a line in game pixels, blown up without smoothing."""

    def __init__(self, text, color="yellow", motion="none", seconds=3.0):
        self.text, self.color, self.motion = parse(text.strip(), color, motion)
        if not self.text:
            raise ValueError("the line is empty")
        self.total = max(seconds * 50, 1)
        self.font = ImageFont.truetype(FONT, SIZE)
        self.rows = [self.text] if self.motion == "scroll" else wrap(self.text)
        self.wide = math.ceil(max(self.font.getlength(r) for r in self.rows))
        self.count = sum(map(len, self.rows))
        self.pad = 12
        self.w = self.wide + 2 * self.pad
        self.h = LINE * len(self.rows) + 2 * self.pad

    def shift(self, i, step):
        if self.motion == "wave":
            return 0, math.sin(i / 2 + step * TURN) * 5
        if self.motion == "wave2":
            return math.sin(i / 5 + step * TURN) * 5, math.sin(i / 3 + step * TURN) * 5
        if self.motion == "shake":
            return 0, math.sin(i / 1.5 + step) * max(7 - step / 8, 0)
        return 0, 0

    def draw(self, step):
        """RGBA picture at a game step, SCALE times as large."""
        if self.motion in ("scroll", "slide") or self.color.startswith("glow"):
            again = step % self.total        # past the end these start over
        else:
            again = step
        img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.fontmode = "1"
        ox = oy = 0
        if self.motion == "scroll":
            ox = self.wide - 2 * self.wide * again / self.total
        if self.motion == "slide":
            edge = LINE * len(self.rows)
            oy = min(again - 25, 0) * edge / 25 + max(again - (self.total - 25), 0) * edge / 25
        glyphs, n = [], 0
        for r, row in enumerate(self.rows):
            left = self.pad + (self.wide - self.font.getlength(row)) / 2
            for k, ch in enumerate(row):
                dx, dy = self.shift(n, step)
                glyphs.append((round(left + self.font.getlength(row[:k]) + dx + ox),
                               round(self.pad + r * LINE + dy + oy), ch,
                               color_at(self.color, again, self.total, n, self.count)))
                n += 1
        for x, y, ch, _ in glyphs:
            d.text((x + 1, y + 1), ch, font=self.font, fill=(0, 0, 0, 255))
        for x, y, ch, c in glyphs:
            d.text((x, y), ch, font=self.font, fill=(*c, 255))
        a = np.array(img)
        p = self.pad
        if self.motion == "scroll":
            a[:, :p] = a[:, self.w - p:] = 0
        if self.motion == "slide":
            a[:p] = a[self.h - p:] = 0
        return a.repeat(SCALE, 0).repeat(SCALE, 1)


def paste(frame, pic, cx, cy):
    """Copy an RGBA picture onto a frame (BGR or BGRA), centred, cut at the edge."""
    h, w = pic.shape[:2]
    x, y = round(cx - w / 2), round(cy - h / 2)
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, frame.shape[1]), min(y + h, frame.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    part = pic[y0 - y:y1 - y, x0 - x:x1 - x]
    on = part[..., 3] > 0
    src = part[..., [2, 1, 0, 3]][..., :frame.shape[2]]
    frame[y0:y1, x0:x1][on] = src[on]


class Follow:
    """Where the middle of the text goes so that it stays over a head.

    path: a person of heads/shot_N.json. start: frame of the film at which the
    line begins. zoom, pan, tilt: the clip's own Transform in Resolve.
    """

    GAP, EDGE = 12, 14

    def __init__(self, data, who, start, line, fps, shown, size=(1920, 1080), zoom=1, pan=0, tilt=0):
        p = data["people"][who]
        self.p, self.start, self.rate, self.size = p, start, data["fps"] / fps, size
        fit = min(size[0] / data["size"][0], size[1] / data["size"][1]) * zoom
        self.map = lambda x, y: ((x - data["size"][0] / 2) * fit + size[0] / 2 + pan,
                                 (y - data["size"][1] / 2) * fit + size[1] / 2 - tilt)
        self.head = p["head"] * fit
        self.w = line.wide * SCALE
        self.h = LINE * len(line.rows) * SCALE
        # no room above the head for most of the line: put the text beside it
        spots = [self.top(f) for f in range(0, max(shown, 1), 5)]
        room = self.h + self.GAP + self.EDGE
        self.beside = sum(y < room - 10 for _, y in spots) > len(spots) / 2
        x = sum(q[0] for q in spots) / len(spots)
        self.side = 1 if x < size[0] / 2 else -1

    def top(self, f):
        i = round(self.start + f * self.rate) - self.p["first"]
        i = min(max(i, 0), len(self.p["x"]) - 1)
        return self.map(self.p["x"][i], self.p["y"][i])

    def at(self, f):
        x, y = self.top(f)
        if self.beside:
            x += self.side * (self.head * .65 + self.GAP + self.w / 2)
            y += self.h / 2 + self.head * .2
        else:
            y -= self.GAP + self.h / 2
        w, h = self.w / 2 + self.EDGE, self.h / 2 + self.EDGE
        return min(max(x, w), self.size[0] - w), min(max(y, h), self.size[1] - h)

    def frames_left(self):
        return int((self.p["first"] + len(self.p["x"]) - self.start) / self.rate)


def write(line, seconds, fps, out, size=(1920, 1080), follow=None):
    """PNG sequence with alpha, the line in the middle of the picture.

    SPARE seconds longer than asked. Equal pictures are saved once and linked.
    """
    out.mkdir(parents=True, exist_ok=True)
    count = max(round((seconds + SPARE) * fps), 1)
    if follow:                 # nothing to follow after the end of the shot
        count = max(min(count, follow.frames_left()), round(seconds * fps), 1)
    first, same, spot = {}, [], {}      # picture -> its first frame; (frame, first frame)
    for f in range(count):
        pic = line.draw(int(f / fps * 50 + 1e-6))
        spot[f] = tuple(map(round, follow.at(f))) if follow else (size[0] / 2, size[1] / 2)
        k = first.setdefault((pic.tobytes(), spot[f]), f)
        if k != f:
            same.append((f, k))
    name = lambda f: out / f"chat_{f:04d}.png"

    def save(f):
        canvas = np.zeros((size[1], size[0], 4), np.uint8)
        paste(canvas, line.draw(int(f / fps * 50 + 1e-6)), *spot[f])
        ok, data = cv2.imencode(".png", canvas, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        name(f).write_bytes(data.tobytes())

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(save, first.values()))
    for f, k in same:
        try:
            os.link(name(k), name(f))
        except OSError:              # drive without links
            shutil.copyfile(name(k), name(f))
    (out / "count.txt").write_text(str(count))      # last: says the clip is whole
    return count


def demo():
    shot = HERE.parents[1] / "greensolve/data/real_test_footage/shot_14/shot_14.mp4"
    cells = ["white:Do you have a quest?", "wave:Hello there!", "wave2:cyan:So drunk", "shake:red:MY CABBAGES!",
             "scroll:green:Selling barrels 5gp", "slide:purple:It was the boars", "flash1:Free armour!", "flash2:Trust me",
             "flash3:Buying cabbage", "glow1:Quest complete", "glow2:wave:Dungeon run", "rainbow:wave:Level up!"]
    lines = [Line(c) for c in cells]
    cap = cv2.VideoCapture(str(shot))
    cw, ch = 520, 330
    out = HERE / "demo.mp4"
    vid = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"avc1"), 50, (cw * 4, ch * 3))
    if not vid.isOpened():
        raise SystemExit("cannot write H.264")
    for f in range(150):
        ok, img = cap.read()
        part = img[0:ch, 520:520 + cw]
        rows = []
        for r in range(3):
            row = []
            for c in range(4):
                cell = part.copy()
                paste(cell, lines[r * 4 + c].draw(f), 260, 105)
                cv2.putText(cell, cells[r * 4 + c].rsplit(":", 1)[0], (10, ch - 14), 0, .7, (0, 0, 0), 5)
                cv2.putText(cell, cells[r * 4 + c].rsplit(":", 1)[0], (10, ch - 14), 0, .7, (255, 255, 255), 2)
                row.append(cell)
            rows.append(np.hstack(row))
        sheet = np.vstack(rows)
        vid.write(sheet)
        if f in (12, 75, 140):
            cv2.imwrite(str(HERE / f"demo_{f}.jpg"), sheet)
    vid.release()
    print(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--textfile", type=Path, help="UTF-8 file with the line; the panel uses this")
    ap.add_argument("--color", default="yellow", choices=COLORS)
    ap.add_argument("--motion", default="none", choices=MOTIONS)
    ap.add_argument("--seconds", type=float, default=3)
    ap.add_argument("--fps", type=float, default=50)
    ap.add_argument("--size", type=int, nargs=2, default=(1920, 1080))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--heads", type=Path, help="heads/shot_N.json: the text follows --person")
    ap.add_argument("--person")
    ap.add_argument("--start", type=float, default=0, help="frame of the film where the line begins")
    ap.add_argument("--view", type=float, nargs=3, default=(1, 0, 0), help="zoom, pan, tilt of the clip")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    if a.demo:
        demo()
    else:
        text = a.textfile.read_text(encoding="utf-8") if a.textfile else a.text
        if not text or not a.out:
            ap.error("give --text or --textfile, and --out")
        if not 0 < a.seconds <= 60:
            ap.error("--seconds must be more than 0 and at most 60")
        line, follow = Line(text, a.color, a.motion, a.seconds), None
        if a.heads:
            follow = Follow(json.loads(a.heads.read_text(encoding="utf-8")), a.person, a.start, line,
                            a.fps, round(a.seconds * a.fps), a.size, *a.view)
        print(write(line, a.seconds, a.fps, a.out, a.size, follow))
