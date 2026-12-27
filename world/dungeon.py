"""Dungeons: rooms, corridors, furniture, light, monsters. Guide: DUNGEON.md

    python dungeon.py themes                             themes and rooms
    python dungeon.py plan crypt1 --theme crypt --rooms 8 --seed 3
    python dungeon.py build crypt1                       makes the scene dungeon_crypt1 in the open file
    python dungeon.py populate crypt1                    goblins, wolves and the boss
    python dungeon.py show crypt1 boss shrine            pictures from inside
    python dungeon.py open crypt1  |  close              what the Blender window shows
    python dungeon.py export crypt1                      own file: world/dungeon/crypt1.blend
    python dungeon.py remove crypt1  |  list

The village is not touched. It never saves the open .blend.
"""
import argparse, contextlib, glob, io, json, math, os, random, re

import build_kit
import character
import dungeon_geo as geo
import kit_tex
import world_move as wm

HERE = os.path.dirname(os.path.abspath(__file__)); STATE = wm.STATE; die = wm.die; SPECS = os.path.join(HERE, "kits", "dungeons"); FILES = ("world_move_bl.py", "build_kit_bl.py", "char_bl.py", "dungeon_bl.py")
SAVE = "The .blend is NOT saved. Show the picture to the user. Save only after they agree. To take it back: python dungeon.py remove "


def blender(q):
    r = wm.blender(dict(q, reg=json.load(open(wm.REG, encoding="utf-8"))), FILES)
    if not r["ok"]:
        die("Nothing was changed. " + "\n".join(r["lines"]))
    return r


def load(name):
    p = os.path.join(SPECS, name + ".json")
    if not os.path.exists(p):
        die("there is no plan '%s'. Make one: python dungeon.py plan %s --theme crypt --rooms 8. Plans: %s" % (name, name, ", ".join(sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(SPECS, "*.json")))) or "none"))
    s = build_kit.read_json(p); bad = set(s) - {"theme", "rooms", "seed", "size", "monsters"}
    if bad:
        die("%s.json: unknown keys %s. Known: theme, rooms, seed, size, monsters" % (name, ", ".join(sorted(bad))))
    try:
        return s, geo.Dungeon(s)
    except geo.DungeonError as e:
        die("Nothing was changed. %s" % e)


def box(D): X = [c[0] for c in D.L.cell]; Y = [c[1] for c in D.L.cell]; return min(X), min(Y), max(X) + 1, max(Y) + 1


def draw(D, name):
    """Map without Blender."""
    import cv2
    import numpy as np
    x0, y0, x1, y1 = box(D); k = max(8, min(20, 1300 // max(x1 - x0 + 4, y1 - y0 + 4))); W, H = (x1 - x0 + 4) * k, (y1 - y0 + 4) * k; im = np.full((H, W, 3), 38, np.uint8); P = lambda x, y: (int((x - x0 + 2) * k), int(H - (y - y0 + 2) * k)); col = dict(entrance=(120, 200, 120), boss=(90, 90, 220), treasure=(70, 200, 230))
    for (x, y), o in D.L.cell.items():
        c = (150, 150, 150) if o == "c" else (170, 100, 40) if (x, y) in D.pools else col.get(D.L.rooms[o]["type"], (190, 185, 170)); a, b = P(x, y + 1), P(x + 1, y); cv2.rectangle(im, a, b, c, -1); cv2.rectangle(im, a, b, tuple(int(v * .88) for v in c), 1)
    for p in D.place:
        q = geo.PROPS[p["kind"]]; c = (0, 140, 255) if q["light"] else (60, 60, 60); cv2.circle(im, P(*p["at"][:2]), max(2, int(q["r"] * k * (.6 if q["flat"] else .9))), c, -1 if q["light"] else 2)
    for n, m in D.marks.items():
        cv2.drawMarker(im, P(*m[:2]), (0, 0, 200), cv2.MARKER_TILTED_CROSS, 10, 2)
    for r in D.L.rooms.values():
        a = P(r["x"], r["y"] + r["d"]); cv2.putText(im, r["name"], (a[0] + 3, a[1] - 5), 0, .5, (255, 255, 255), 1, cv2.LINE_AA)
    p = os.path.join(STATE, name + "_plan.png"); cv2.imwrite(p, im); return p


def pictures(D, name, rooms, over=True):
    import cv2
    import numpy as np
    S = []; x0, y0, x1, y1 = box(D)
    for n in rooms:
        r = D.L.rooms[n]; d = r["doors"][0]; o = d["out"]; k = .6; eye = (d["at"][0] - o[0] * k, d["at"][1] - o[1] * k, 1.9 if r["type"] != "boss" else 2.4); far = (r["x"] + r["w"] / 2 - o[0] * r["w"] * .3, r["y"] + r["d"] / 2 - o[1] * r["d"] * .3, r["h"] * .28); far = (*D.marks["throne"][:2], 1.6) if r["type"] == "boss" else far; S.append(dict(eye=eye, at=far))
    w, h = x1 - x0 + 3, y1 - y0 + 8; X = 1280; Y = int(min(1500, max(500, X * h / w))); sc = max(w, h * X / Y) if X >= Y else max(h, w * Y / X); out = os.path.join(STATE, "dunshot").replace("\\", "/"); blender(dict(cmd="dungeon_pics", name=name, shots=S, over=[x0, y0, x1, y1] if over else None, res=[X, Y], scale=sc, out=out)); R = []; I = []
    for i, n in enumerate(rooms):
        p = "%s_%d.png" % (out, i); im = cv2.imread(p); os.remove(p); character.label(im, n); I.append(im)
    if len(I) % 2 and len(I) > 1:
        I.append(np.zeros_like(I[0]))
    c = min(2, len(I)); R = [np.hstack(I[i:i + c]) for i in range(0, len(I), c)] if I else []
    if over:
        im = cv2.imread(out + "_over.png"); os.remove(out + "_over.png"); character.label(im, "%s from above, ceilings hidden, extra light (north is up)" % name); R = [im if not R else cv2.resize(im, (R[0].shape[1], round(im.shape[0] * R[0].shape[1] / im.shape[1])), interpolation=cv2.INTER_AREA)] + R
    p = os.path.join(STATE, name + "_dungeon.png"); cv2.imwrite(p, np.vstack(R)); print("LOOK AT THIS IMAGE NOW: " + p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True); sub.add_parser("themes"); sub.add_parser("list"); sub.add_parser("close")
    p = sub.add_parser("plan"); p.add_argument("name"); p.add_argument("--theme"); p.add_argument("--rooms", nargs="+", help="a number, or a list of rooms"); p.add_argument("--seed", type=int); p.add_argument("--size", type=float)
    for c in ("build", "populate", "show", "open", "export", "remove"):
        p = sub.add_parser(c); p.add_argument("name")
        if c == "build":
            p.add_argument("--replace", action="store_true")
        if c == "show":
            p.add_argument("rooms", nargs="*")
        if c in ("build", "populate"):
            p.add_argument("--no-pictures", action="store_true")
    a = ap.parse_args(); os.makedirs(STATE, exist_ok=True); os.makedirs(SPECS, exist_ok=True)
    if a.cmd == "themes":
        print("Themes:\n" + "\n".join("  %-11s %s" % (k, v["about"]) for k, v in geo.THEMES.items()) + "\nRooms:\n" + "\n".join("  %-11s %s" % (k, v[2]) for k, v in geo.ROOMS.items())); return
    if a.cmd == "list":
        i = blender(dict(cmd="info")); print("Plans: %s\nIn the open file: %s\nBlender shows: %s" % (", ".join(sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(SPECS, "*.json")))) or "none", ", ".join(s[8:] for s in i["scenes"] if s.startswith("dungeon_")) or "none", i["scene"])); return
    if a.cmd == "close":
        print("\n".join(blender(dict(cmd="dungeon_open", name=None))["lines"])); return
    if not re.fullmatch(r"[a-z][a-z0-9_]*", a.name):
        die("a name has small letters, numbers and _ only, for example crypt1")
    if a.cmd == "plan":
        p = os.path.join(SPECS, a.name + ".json"); s = build_kit.read_json(p) if os.path.exists(p) else dict(theme="crypt", rooms=8, seed=1)
        if a.theme:
            s["theme"] = a.theme
        if a.rooms:
            s["rooms"] = int(a.rooms[0]) if len(a.rooms) == 1 and a.rooms[0].isdigit() else a.rooms
        if a.seed is not None:
            s["seed"] = a.seed
        if a.size:
            s["size"] = a.size
        try:
            D = geo.Dungeon(s)
        except geo.DungeonError as e:
            die("Nothing was changed. %s" % e)
        if not a.name or not s.get("monsters"):
            s["monsters"] = D.monsters
        elif {m["room"] for m in s["monsters"]} - set(D.L.rooms):
            s["monsters"] = D.monsters; print("NOTE: the rooms changed, so the list of monsters was made again.")
        json.dump(s, open(p, "w", encoding="utf-8"), indent=1); x0, y0, x1, y1 = box(D); print("%s: %s, %d rooms, %d x %d m. %s\nRooms: %s\nMonsters: %s" % (a.name, s["theme"], len(D.L.rooms), x1 - x0, y1 - y0, p, ", ".join(D.L.rooms), ", ".join("%d %s in %s" % (m["count"], m["preset"], m["room"]) for m in s["monsters"]) or "none")); print("LOOK AT THIS IMAGE NOW: " + draw(D, a.name)); print("Not good? Another --seed gives another plan. Good? python dungeon.py build " + a.name); return
    if a.cmd in ("open", "remove", "export"):
        q = dict(cmd="dungeon_" + a.cmd, name=a.name, path=os.path.join(HERE, "dungeon", a.name + ".blend").replace("\\", "/")); print("\n".join(blender(q)["lines"])); return
    s, D = load(a.name); known = list(D.L.rooms); rng = random.Random(a.name)
    if a.cmd == "build":
        mats = sorted({m for d in D.meshes + list(D.lib.values()) for m in d["mats"]}); c = lambda h: [(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)]
        r = blender(dict(cmd="dungeon", name=a.name, replace=a.replace, info=s, meshes=D.meshes, lib=D.lib, place=D.place, lights=[dict(d, rgb=c(d["color"])) for d in D.lights], marks=D.marks, mats=kit_tex.make(mats, {}, os.path.join(STATE, "tex")))); print("Scene %s: %d objects, %d lights, %d faces in walls and floors." % (r["scene"], r["objects"], len(D.lights), sum(len(m["faces"]) for m in D.meshes)))
        if not a.no_pictures:
            pictures(D, a.name, ["entrance", "boss"])
        print("Next: python dungeon.py populate %s" % a.name); print(SAVE + a.name)
    elif a.cmd == "show":
        bad = [r for r in a.rooms if r not in known]
        if bad:
            die("there is no room '%s'. Rooms: %s" % (bad[0], ", ".join(known)))
        pictures(D, a.name, a.rooms or known[:6], not a.rooms)
    elif a.cmd == "populate":
        sc = "dungeon_" + a.name; i = blender(dict(cmd="info", scene=sc)); P = character.presets(); M = s.get("monsters") or []
        if i["here"]:
            die("this dungeon has characters already: %s. Remove them first: python character.py remove NAMES" % ", ".join(i["here"][:20]))
        for m in M:
            if m.get("room") not in known or m.get("preset") not in P or not 1 <= m.get("count", 1) <= 12:
                die("monsters in %s.json: %s is wrong. Rooms: %s. Presets: %s. count: 1 to 12" % (a.name, json.dumps(m), ", ".join(known), ", ".join(P)))
        acts = __import__("char_anim").load_actions(); total = 0
        for m in M:
            n, pr, k = m["room"], m["preset"], m.get("count", 1); r = D.L.rooms[n]; spot = "throne" if pr == "boss" and "throne" in D.marks else n; names = ["%s_%s" % (a.name, pr if pr == "boss" else "%s_%s" % (n, pr))] if k == 1 else ["%s_%s_%s%d" % (a.name, n, pr, j + 1) for j in range(k)]
            d = r["doors"][0]["at"]; seed = rng.randrange(1000); got = None
            while names and got is None:                          # fewer when the room is full
                try:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        got = character.add_people(names, pr, seed, [], list(D.marks[spot]), [d[0], d[1], 0] if pr == "boss" else None, max(2.5, min(r["w"], r["d"]) * .55), sc)
                except SystemExit:
                    names = names[:-1]
            if len(names) < k:
                print("NOTE: %s has room for %d of %d %s." % (n, len(names), k, pr))
            if got is None:
                continue
            info, q, C, _ = got; total += len(names)
            for j, c in enumerate(C):
                rec = c["rec"]; four = pr in ("wolf", "boar"); W = m.get("script"); T = []
                if W is None:
                    if pr == "boss":
                        W = ["wait 3", "roar", "wait 2", "look 4", "wait 3", "slam"]
                    elif j == 0:                                  # one of them walks around
                        near = sorted((x for x in known if x not in (n, "boss", "treasure", "entrance")), key=lambda x: math.dist(D.marks[x], D.marks[n])); T = [["wait 1", "go " + x, "look 3"] for x in near[:3]]; W = None
                    if W is None:
                        W = [rng.choice(["sit 6", "sleep 8", "eat 6", "growl 3", "look 5"] if four else ["sit_ground 8", "talk 6", "look 5", "laugh 3", "eat 5", "angry 3"])] + ["wait %d" % rng.randint(1, 4)]
                rig = "four" if four else "human"
                for W in T + [W]:                                 # a walk to a near room, else something in place
                    st = [character.step(w, acts, rig, z + 1) for z, w in enumerate(W)]; r2 = wm.blender(dict(q, cmd="plan", name=c["name"], steps=st, at=rec["at"], heading=rec["heading"], loop=True, radius=rec["radius"], height=rec["height"], reg=json.load(open(wm.REG, encoding="utf-8"))), FILES[:1] + ("char_bl.py",))
                    if r2["ok"]:
                        break
                else:
                    print("NOTE: %s stands still. %s" % (c["name"], r2["lines"][0])); continue
                character.put(q, [character.build(c["name"], pr, rec["seed"], rec["spec"], r2["start"], rec["heading"], st, r2["plan"], r2["start"], True, i, acts, W)]); print("%s: %s" % (c["name"], " | ".join(W)))
        print("%d monsters in %s. Change one: python character.py script NAME ..." % (total, sc))
        if not a.no_pictures and M:
            pictures(D, a.name, list(dict.fromkeys(m["room"] for m in M))[:6], False)
        print("The .blend is NOT saved.")


if __name__ == "__main__":
    main()
