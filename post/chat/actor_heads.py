"""Head paths of the actors in the finished shots, from their mattes.

    python post/chat/actor_heads.py CAND.pkl    -> post/chat/heads/actors.json

The matte has the camera of the finished film, so a head sits at the same pixel
in both. Candidates are the tops of everything as wide as a head (so no raised
arms). MARKS are rough head tops read by eye; they say which candidate is whom.
Shots 25 (lying) and 26 (swimming) and 6 use the marks alone.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
W, P = "White shirt", "Purple hoodie"
S16 = 1920 / 454.25            # marks were read on sheets of small pictures
S6 = 6


def even(n, xy):
    """16 marks spread over n frames; None where nobody is there."""
    return [(int(f), p[0] * S16, p[1] * S16) for f, p in zip(np.linspace(0, n - 1, 16).astype(int), xy) if p]


def steps(step, last, xy):
    return [(min(i * step, last), x * S6, y * S6) for i, (x, y) in enumerate(xy)]


N = None
MARKS = {
    "1": {W: even(199, [(115, 0), (141, 0), (170, 0), (190, 0), (219, 0), (256, 0), (284, 1), (318, 0), (337, 0), (346, 0), (358, 0), (363, 0), (343, 2), (314, 8), (288, 10), (265, 10)])},
    "3": {W: even(557, [(276, 69), (253, 71), (263, 64), (254, 64), (251, 64), (249, 65), (252, 64), (256, 63), (253, 63), (211, 60), (233, 47), (242, 41), (237, 42), (240, 40), (236, 38), (232, 38)])},
    "5": {W: even(192, [(230, 76), (230, 75), (228, 76), (228, 76), (224, 75), (221, 75), (230, 76), (229, 80), (245, 80), (268, 80), (272, 82), (270, 85), (263, 84), (266, 80), (262, 78), (264, 76)])},
    "7": {W: even(461, [(207, 29), (206, 19), (209, 28), (245, 40), (267, 34), (236, 2), (152, 11), (77, 0), (158, 0), (183, 0), (307, 0), (405, 13), (327, 0), (313, 0), (243, 4), (245, 20)])},
    "8": {W: even(505, [(258, 35), (272, 52), (278, 42), (221, 61), (206, 55), (243, 29), (268, 54), (249, 36), (224, 47), (215, 62), (279, 29), (264, 50), (220, 43), (172, 38), (208, 25), (237, 38)])},
    "13": {W: even(451, [(72, 0), (110, 22), (142, 60), (224, 43), (270, 36), (286, 9), (237, 0), (134, 0), (131, 10), (161, 32), (219, 37), (272, 33), (295, 20), (325, 17), (316, 20), (323, 18)]),
           P: even(451, [(225, 46), (213, 31), (155, 7), (110, 27), (131, 42), (194, 53), N, (289, 41), (294, 21), (222, 5), (137, 0), (115, 18), (119, 34), (145, 41), (165, 50), (164, 52)])},
    "14": {P: even(268, [(147, 43), (173, 47), (194, 46), (207, 52), (221, 54), (223, 54), (215, 32), (191, 31), (182, 40), (185, 40), (158, 45), (135, 47), (133, 48), (143, 47), (164, 47), (171, 46)]),
           W: even(268, [(336, 15), (337, 15), (337, 16), (325, 30), (313, 37), (322, 37), (340, 36), (351, 36), (353, 36), (354, 36), (353, 36), (353, 36), (358, 37), (361, 37), (361, 37), (360, 37)])},
    "18": {P: [(63, 0, 40)] + even(239, [N, N, N, N, N, (80, 43), (119, 38), (149, 44), (166, 48), (194, 47), (216, 50), (223, 52), (243, 49), (261, 40), (268, 40), (248, 41)])},
    "20": {P: even(946, [(157, 43), (204, 41), (212, 38), (212, 40), (211, 38), (219, 37), (213, 37), (216, 38), (209, 39), (218, 36), (209, 39), (211, 37), (213, 38), (226, 35), (193, 4), (37, 0)])},
    "22": {P: even(367, [(208, 53), (221, 51), (236, 52), (235, 53), (229, 55), (212, 51), (210, 47), (227, 47), (239, 48), (225, 55), (222, 85), (217, 68), (223, 51), (223, 40), (216, 47), (204, 43)]),
           W: even(367, [(8, 0), (24, 0), (20, 0), (22, 0), (25, 0), (24, 0), (20, 0), (25, 0), (36, 0), (42, 0), (30, 0), (35, 0), (38, 0), (36, 0), (34, 0), (69, 0)])},
    "23": {P: even(488, [(163, 29), (174, 38), (203, 41), (205, 40), (216, 40), (241, 45), (238, 45), (212, 44), (229, 46), (243, 48), (204, 42), (183, 43), (168, 50), (179, 60), (155, 39), (190, 37)])},
    "24": {W: even(270, [(218, 27), (219, 28), (220, 29), (218, 30), (217, 31), (215, 29), (228, 23), (198, 31), (220, 36), (246, 60), (94, 70), N, N, N, N, N])
                + [(170, 730, 286), (188, 72, 264)]},
}
RAW = {
    "6": {W: steps(4, 47, [(163, 39), (164, 36), (164, 23), (164, 9), (164, 0), (165, -4), (165, -5), (166, 5), (166, 19), (166, 34), (167, 36), (167, 33), (167, 36)])},
    "25": {W: steps(22, 1309, [
        (183, 66), (132, 66), (75, 110), (73, 104), (87, 82), (118, 66), (153, 63), (158, 58), (155, 57), (148, 53), (135, 40), (130, 18),
        (125, 10), (135, 12), (145, 28), (140, 35), (132, 43), (112, 50), (85, 68), (92, 72), (95, 77), (100, 100), (103, 118), (103, 120),
        (112, 126), (108, 126), (100, 120), (95, 123), (95, 123), (82, 105), (93, 88), (120, 85), (123, 82), (112, 85), (105, 88), (90, 100),
        (95, 98), (92, 102), (88, 118), (90, 142), (90, 143), (90, 138), (108, 110), (105, 118), (82, 125), (80, 100), (65, 55), (65, 46),
        (65, 52), (63, 50), (67, 47), (62, 48), (65, 48), (68, 52), (72, 56), (75, 54), (75, 57), (80, 57), (83, 52), (83, 48), (88, 53)])},
    "26": {W: steps(14, 823, [
        (103, 76), (100, 78), (98, 92), (96, 88), (95, 86), (90, 104), (93, 123), (97, 129), (97, 130), (93, 126), (89, 100), (85, 93),
        (87, 90), (88, 86), (88, 92), (93, 114), (100, 128), (98, 122), (103, 118), (102, 113), (95, 90), (91, 84), (93, 82), (90, 76),
        (88, 76), (91, 87), (102, 110), (107, 118), (110, 116), (110, 123), (110, 120), (98, 96), (88, 80), (87, 80), (87, 80), (90, 84),
        (95, 116), (100, 125), (102, 124), (101, 126), (100, 124), (86, 94), (81, 87), (82, 83), (82, 83), (82, 90), (87, 114), (95, 132),
        (98, 134), (98, 128), (98, 130), (88, 112), (80, 88), (80, 84), (82, 81), (83, 81), (83, 82), (86, 100), (90, 126), (95, 125)])},
}
HEAD = {"1": 105, "3": 105, "5": 90, "6": 90, "7": 260, "8": 210, "13": 120, "14": 110, "18": 110, "20": 105,
        "22": 110, "23": 110, "24": 270, "25": 230, "26": 170}       # head width in pixels, about
LOOSE = {"7": 2, "8": 4}        # how far the head jumps about between the marks
FREE = {"24": 158}             # from here the thrown cube misleads: marks alone
LAST = {"24": 188}             # the actor leaves the picture here


def smooth(v, sigma):
    r = int(3 * sigma)
    k = np.exp(-np.arange(-r, r + 1) ** 2 / 2 / sigma ** 2)
    return np.convolve(np.pad(v, r, "edge"), k / k.sum(), "valid")


def hits(cands, marks, first, last, loose=1):
    """Cheapest chain of candidates near the marks; frames may be left out."""
    f, x, y = map(np.array, zip(*marks))
    node, best, back = [], [], []
    for i in range(first, last + 1):
        px, py = np.interp(i, f, x), np.interp(i, f, y)
        top = [c for c in cands[i] if c[1] <= 2]
        near = [c for c in cands[i] if c[1] > 2]
        while top:                                  # a head cut off by the edge: its middle
            run = [top.pop(0)]
            while top and top[0][0] - run[-1][0] < 60:
                run.append(top.pop(0))
            near.append(((run[0][0] + run[-1][0]) / 2, 0.0))
        for cx, cy in near:
            off = np.hypot(cx - px, (cy - py) * 1.5)
            if off > 260 * loose:
                continue
            cost, prev = 1.2 * (i - first), -1
            for j in range(len(node) - 1, -1, -1):
                gap = i - node[j][0]
                if gap > 40:
                    break
                if gap:
                    c = best[j] + 1.2 * (gap - 1) + np.hypot(cx - node[j][1], cy - node[j][2]) / (14 + 6 * gap) / loose
                    if c < cost:
                        cost, prev = c, j
            node.append((i, cx, cy))
            best.append(cost + off / 160 / loose)
            back.append(prev)
    if not node:
        return []
    j = min(range(len(node)), key=lambda q: best[q] + 1.2 * (last - node[q][0]))
    chain = []
    while j >= 0:
        chain.append(node[j])
        j = back[j]
    return chain[::-1]


if __name__ == "__main__":
    cands = pickle.load(open(sys.argv[1], "rb"))
    out = {}
    for shot, people in {**MARKS, **RAW}.items():
        out[shot] = {}
        for who, marks in people.items():
            marks = sorted(marks)
            first, last = marks[0][0], LAST.get(shot, marks[-1][0])
            free = FREE.get(shot, last + 1)
            chain = marks if shot in RAW else hits(cands[shot], marks, first, last, LOOSE.get(shot, 1))
            chain = [c for c in chain if c[0] < free] + [m for m in marks if m[0] >= free and shot in FREE]
            t = np.arange(first, last + 1)
            f, x, y = map(np.array, zip(*chain))
            sigma = 4 if shot in RAW else 3
            if shot not in RAW and len(x) > 9:      # single wild frames
                m = lambda v: np.median(np.lib.stride_tricks.sliding_window_view(np.pad(v, 4, "edge"), 9), 1)
                x, y = m(x), m(y)
            out[shot][who] = dict(first=int(first), head=HEAD[shot],
                                  x=[round(float(v), 1) for v in smooth(np.interp(t, f, x), sigma)],
                                  y=[round(float(v), 1) for v in smooth(np.interp(t, f, y), sigma)])
            print(shot, who, first, last, f"{len(chain) / len(t):.0%} of frames read")
    (HERE / "heads").mkdir(exist_ok=True)
    json.dump(out, open(HERE / "heads/actors.json", "w"))
