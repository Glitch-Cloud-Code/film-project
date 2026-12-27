"""Day and night in the open Blender scene. Guide: LIGHTING.md

    python lighting.py setup                      sun, moon, sky, glowing windows (once; again after new buildings)
    python lighting.py day | night | dawn | dusk  switch
    python lighting.py time 16.5                  any hour, 0 to 24
    python lighting.py animate 17 22 --frames 1 250   the hour changes during the film
    python lighting.py rooms [tavern house5]      dark rooms, daylight from the windows (again after a building is new or moved)
    python lighting.py lamp 12 -8 20 -9           street lamps at X Y, X Y, ...
    python lighting.py unlamp lamp_03             remove a street lamp
    python lighting.py show [--at 7 -12] [--hours 12 19 23]   pictures
    python lighting.py info | remove

In Blender: select the object day_night, Object Properties, Custom Properties, `time`.
It never saves the .blend. Saving is a separate step after the user agrees.
"""
import argparse, glob, json, os

import world_move as wm

HOURS = dict(day=12.0, night=23.0, dawn=6.8, dusk=18.4); SAVE = "The .blend is NOT saved. Save only after the user agrees."


def blender(q):
    r = wm.blender(dict(q, reg=json.load(open(wm.REG, encoding="utf-8"))), ("world_move_bl.py", "lighting_bl.py"))
    if not r["ok"]:
        wm.die("\n".join(r["lines"]))
    print("\n".join(r["lines"])) if r["lines"] else None; return r


def show(scene, at, hours, wide):
    import cv2
    import numpy as np
    x, y = at; z = -1.0; out = os.path.join(wm.STATE, "light").replace("\\", "/"); V = [((x - wide * .55, y + wide * .8, z + wide * .55), (x, y, z + 1)), (None, (x, y))]
    blender(dict(cmd="shot", scene=scene, views=V, hours=hours, res=[800, 450], out=out)); R = []
    for i, h in enumerate(hours or [None]):
        I = []
        for j in range(len(V)):
            p = "%s_%d_%d.png" % (out, i, j); I.append(cv2.imread(p)); os.remove(p)
        if h is not None:
            I[0][4:28, 4:84] = 255; cv2.putText(I[0], "%05.2f" % h, (10, 22), 0, .6, (0, 0, 0), 1, cv2.LINE_AA)
        R.append(np.hstack(I))
    cv2.imwrite(out + ".png", np.vstack(R)); print("LOOK AT THIS IMAGE NOW: " + os.path.join(wm.STATE, "light.png"))


def rooms(names):
    """building -> its room objects, from the parts lists of the kit."""
    R = {}
    for f in sorted(glob.glob(os.path.join(wm.HERE, "kits", "*.json"))):
        n = os.path.basename(f)[:-5]; k = json.load(open(f, encoding="utf-8")); r = [n + "_" + p["id"] for p in k.get("parts", []) if p.get("part") == "room" and p.get("id")]
        if r and k.get("kind", "building") == "building":
            R[n] = r
    miss = [n for n in names if n not in R]
    if miss:
        wm.die("%s has no rooms from the kit. Buildings: %s" % (miss[0], ", ".join(R)))
    return {n: R[n] for n in names or R}


def hour(t):
    h = float(HOURS.get(t, t))
    if not 0 <= h <= 24:
        raise argparse.ArgumentTypeError("the hour must be from 0 to 24")
    return h


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True)
    P = {n: sub.add_parser(n) for n in ("setup", *HOURS, "time", "animate", "rooms", "lamp", "unlamp", "show", "info", "remove")}
    for p in P.values():
        p.add_argument("--scene")
    P["time"].add_argument("hour", type=hour); P["animate"].add_argument("start", type=hour); P["animate"].add_argument("end", type=hour); P["animate"].add_argument("--frames", nargs=2, type=int, required=True)
    P["rooms"].add_argument("names", nargs="*"); P["lamp"].add_argument("at", nargs="+", type=float); P["unlamp"].add_argument("names", nargs="+"); P["show"].add_argument("--at", nargs=2, type=float, default=[7, -12]); P["show"].add_argument("--hours", nargs="+", type=hour, default=[12.0, 18.4, 23.0]); P["show"].add_argument("--wide", type=float, default=30)
    a = ap.parse_args(); q = dict(cmd=a.cmd, scene=a.scene)
    if a.cmd == "show":
        show(a.scene, a.at, a.hours, a.wide); return
    if a.cmd in HOURS or a.cmd == "time":
        q.update(cmd="time", time=HOURS.get(a.cmd, getattr(a, "hour", 0)))
    elif a.cmd == "animate":
        if a.frames[0] >= a.frames[1]:
            wm.die("the first frame must be before the last frame")
        q.update(start=a.start, end=a.end, frames=a.frames)
    elif a.cmd == "lamp":
        if len(a.at) % 2:
            wm.die("write pairs of numbers: X Y, X Y")
        q.update(at=[a.at[i:i + 2] for i in range(0, len(a.at), 2)])
    elif a.cmd == "rooms":
        L = list(rooms(a.names).items())
        for i in range(0, len(L), 4):                            # Blender stays usable between the groups
            blender(dict(q, rooms=dict(L[i:i + 4])))
        print(SAVE); return
    elif a.cmd == "unlamp":
        q.update(names=a.names)
    blender(q)
    if a.cmd != "info":
        print(SAVE)


if __name__ == "__main__":
    main()
