"""Actors and villagers together, one file per finished shot, for the panel.

    python post/chat/merge_heads.py FOLDER     FOLDER holds npc_N.json of npc_heads.py

Writes heads/shot_N.json and heads/index.txt (film, person, first and last frame).
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent / "heads"
FILMS = {"3": "horadric_3.mp4"}
NAMES = {"walker1": "Straw hat villager", "walker2": "Green dress villager",
         "walker3": "Red hair villager", "guard_w": "Guard", "guard_e": "Guard", "spin_boar": "Boar", "chase_wolf1": "Wolf right",
         "chase_wolf2": "Wolf front", "chase_wolf3": "Wolf left"}

# listed by Blender, but not to be seen in the film
SKIP = {("8", "wolf1"), ("8", "wolf2"), ("8", "wolf3"), ("8", "hobo_pat"), ("24", "wolf1"), ("24", "walker3")}


def smooth(v, r=4):
    k = np.hanning(2 * r + 3)[1:-1]
    return np.convolve(np.pad(v, r, "edge"), k / k.sum(), "valid")


actors = json.load(open(HERE / "actors.json"))
index = []
shots = list(actors) + ["boar", "wolves"]
for shot in shots:
    people = dict(actors.get(shot, {}))
    npc = Path(sys.argv[1]) / f"npc_{shot}.json"
    if npc.exists():
        for rig, path in json.load(open(npc)).items():
            seen = [int(f) for f, v in path.items() if v[3]]
            if len(seen) < 5 or (shot, rig) in SKIP:
                continue
            f = np.array(sorted(map(int, path)))
            f = f[(f >= min(seen)) & (f <= max(seen))]
            x, y, size = (np.array([path[str(i)][k] for i in f]) for k in range(3))
            t = np.arange(f[0], f[-1] + 1)
            line = lambda v, n: [round(float(q), 1) for q in smooth(np.interp(t, f, v), n)]
            people[NAMES.get(rig, rig.replace("_", " ").title())] = dict(
                first=int(f[0]), head=int(np.median(size)), x=line(x, 4), y=line(y, 4))
    film = FILMS.get(shot, f"shot_{shot}.mp4")
    json.dump(dict(film=film, size=[1920, 1080], fps=50, people=people), open(HERE / f"shot_{shot}.json", "w"))
    for who, p in people.items():
        index.append(f"{film}\tshot_{shot}.json\t{who}\t{p['first']}\t{p['first'] + len(p['x']) - 1}")
(HERE / "index.txt").write_text("\n".join(index) + "\n")
print(len(index), "people in", len(shots), "shots")
