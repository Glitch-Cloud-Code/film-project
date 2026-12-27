"""People, goblins, animals and the boss: make, dress, place, animate. Guide: CHARACTERS.md

    python character.py presets                          knight, hobo, villager, goblin, wolf, boss, ...
    python character.py items hat                        things for one slot
    python character.py actions                          wave, clap, cry, ...
    python character.py draft villager --count 6         pictures only, nothing changes in the scene
    python character.py draft knight --set hat=crown --action wave
    python character.py add bob villager --at 12 -8 --face tavern
    python character.py add folk villager --count 5 --at 10 -12 --spread 4
    python character.py script bob "go 14 -20" "face tavern" "wave 3" "run 4 -12" "cry 4"
    python character.py change bob --set hat=crown right=axe:steel
    python character.py mark gate                        a named place at the 3D cursor
    python character.py show bob | list | remove bob | refresh | undo

It never saves the .blend. Saving is a separate step after the user agrees.
"""
import argparse, glob, json, math, os, random, re, sys

import char_anim
import char_geo
import world_move as wm

HERE = os.path.dirname(os.path.abspath(__file__)); STATE = wm.STATE; die = wm.die
PRESETS = os.path.join(HERE, "kits", "characters", "*.json")
SAVE = "The .blend is NOT saved. Show the picture to the user. Save only after they agree. To take it back: python character.py undo"


def blender(q, must=True):
    r = wm.blender(dict(q, reg=json.load(open(wm.REG, encoding="utf-8"))), ("world_move_bl.py", "char_bl.py"))
    if must and not r["ok"]:
        die("Nothing was changed. " + "\n".join(r["lines"]))
    return r


def presets():
    P = {}
    for f in sorted(glob.glob(PRESETS)):
        try:
            P.update(json.load(open(f, encoding="utf-8")))
        except json.JSONDecodeError as e:
            die("%s is not correct JSON: line %d, column %d: %s" % (os.path.basename(f), e.lineno, e.colno, e.msg))
    return P


def recipe(name, seed, sets=()):
    P = presets()
    if name not in P:
        die("there is no preset '%s'. Presets: %s" % (name, ", ".join(P)))
    rng = random.Random("%s-%s" % (name, seed)); return char_geo.change(char_geo.pick(P[name], rng, name), sets, rng)


def text(spec): return ", ".join("%s=%s" % (k, v) for k, v in spec.items())


def step(s, actions, rig, n):
    """One quoted step -> a dictionary."""
    w = s.split(); bad = lambda why: die("step %d \"%s\": %s" % (n, s, why)); num = lambda x: re.fullmatch(r"-?\d+(\.\d+)?", x) is not None
    if not w:
        bad("is empty")
    c, a = w[0].lower(), w[1:]
    if c in ("go", "run", "walk"):
        d = dict(run=int(c == "run"))
        if "straight" in a:
            a.remove("straight"); d["straight"] = True
        if "slow" in a:
            a.remove("slow"); d["speed"] = .6
        if len(a) in (2, 3) and all(map(num, a)):
            return dict(d, go=[float(x) for x in a])
        if len(a) == 1 and not num(a[0]):
            return dict(d, go=a[0])
        bad("write \"%s 12 -30\", or the name of a building, character or marker" % c)
    if c in ("face", "turn"):
        if len(a) == 1:
            return dict(face=float(a[0]) if num(a[0]) else a[0])
        if len(a) == 2 and all(map(num, a)):
            return dict(face=[float(x) for x in a])
        bad("write \"face north\", \"face tavern\" or \"face 12 -30\"")
    if c == "wait":
        c = "idle"
    if (rig, c) not in actions:
        import difflib
        have = sorted(k[1] for k in actions if k[0] == rig); near = difflib.get_close_matches(c, have, 3, .5); bad("unknown word '%s'. %sSteps: go, run, face, wait, %s" % (c, "Did you mean %s? " % " or ".join(near) if near else "", ", ".join(have)))
    if len(a) > 1 or a and (not num(a[0]) or not 0 < float(a[0]) <= 600):
        bad("write \"%s\" or \"%s 3\" (seconds)" % (c, c))
    return dict(do=c, sec=float(a[0])) if a else dict(do=c)


def build(name, preset, seed, spec, at, heading, steps, plan, start, loop, info, actions, words):
    """Mesh + keys + the record that is stored on the character."""
    m = char_geo.make(spec); rig = char_anim.Rig(m); alive = loop or not steps; o = char_anim.compile(rig, actions, plan, start, heading, info["fps"], info["first"], None if alive else (info["last"] - info["first"]) / info["fps"], alive, name)
    pts = [p for s in plan if "move" in s for p in s["move"]]; rec = dict(preset=preset, seed=seed, spec=spec, at=[round(c, 3) for c in at], heading=round(heading, 2), steps=steps, words=words, plan=plan, start=start, loop=loop, end=[round(c, 3) for c in o["pos"]], end_heading=o["last_heading"], pts=pts[::max(1, len(pts) // 300)] + pts[-1:] if pts else [], height=m["height"], radius=m["radius"], fps=info["fps"], first=info["first"], last=info["last"], done=o["end"], times=o["times"])
    return dict(name=name, mesh={k: m[k] for k in ("verts", "faces", "cols", "vb", "bones")}, keys=char_anim.packed(o), rec=rec, cycle=alive)


def rebuild(name, r, info, actions): return build(name, r["preset"], r["seed"], r["spec"], r["at"], r["heading"], r["steps"], r["plan"], r["start"], r["loop"], info, actions, r["words"])


def put(q, chars, note=True):
    r = blender(dict(q, cmd="put", chars=chars)); log = sorted(glob.glob(os.path.join(STATE, "char_*.json"))); k = int(os.path.basename(log[-1])[5:-5]) + 1 if log else 1
    if note:
        json.dump(dict(file=q["file"], before=r["before"]), open(os.path.join(STATE, "char_%05d.json" % k), "w", encoding="utf-8"))
    return r


def picture(q, name, rec):
    """Six moments and the whole way in one image."""
    import cv2
    import numpy as np
    T = [t for t in rec["times"] if t[0] is not None]; f = lambda s: int(round(rec["first"] + s * rec["fps"])); M = []
    for n, a, b in T:
        w = rec["words"][n] if n < len(rec["words"]) else "back to the start"; M.append((f((a + b) / 2 if not w.startswith(("die", "bow", "attack", "slam", "roar", "pick")) else a + (b - a) * .55), "%d. %s" % (n + 1, w)))
    M = [m for i, m in enumerate(M) if i == len(M) - 1 or M[i + 1][1] != m[1]]
    if len(M) > 6:
        M = [M[round(i * (len(M) - 1) / 5)] for i in range(6)]
    M = M or [(rec["first"], "standing")]; out = os.path.join(STATE, "charshot").replace("\\", "/"); r = blender(dict(q, cmd="show", name=name, frames=[m[0] for m in M], out=out), False)
    if not r["ok"]:
        print("No picture: " + r["lines"][0]); return
    I = []
    for i, (fr, t) in enumerate(M):
        p = "%s_%d.png" % (out, i); im = cv2.imread(p); os.remove(p); label(im, "%s   (frame %d)" % (t, fr)); I.append(im)
    n = min(3, len(I)) if len(I) != 4 else 2
    while len(I) % n:
        I.append(np.full_like(I[0], 255))
    rows = [np.hstack(I[i:i + n]) for i in range(0, len(I), n)]; p = out + "_over.png"
    if os.path.exists(p):
        im = cv2.imread(p); os.remove(p); label(im, "the way, from above (north is up)"); W = rows[0].shape[1]; rows.append(cv2.resize(im, (W, round(im.shape[0] * W / im.shape[1])), interpolation=cv2.INTER_AREA))
    p = os.path.join(STATE, name + "_char.png"); cv2.imwrite(p, np.vstack(rows)); print("LOOK AT THIS IMAGE NOW: " + p)


def label(im, t):
    import cv2
    w = cv2.getTextSize(t, 0, .5, 1)[0][0]; im[4:26, 4:w + 14] = 255; cv2.putText(im, t, (9, 20), 0, .5, (0, 0, 0), 1, cv2.LINE_AA)


def draft(a, actions):
    looks, figs, names = [], [], []; act = None
    for i in range(a.count):
        s = recipe(a.preset, a.seed + i, a.set); m = char_geo.make(s); looks.append(m); names.append("seed %d" % (a.seed + i)); print("seed %d: %s" % (a.seed + i, text(s)))
    rig = [char_anim.Rig(m) for m in looks]; kind = "human" if rig[0].human else "four"; w = max(max(math.hypot(v[0], v[1]) for v in m["verts"]) for m in looks) * 2.05
    w = max(w, max(m["height"] for m in looks) * .72); H = max(max(v[2] for v in m["verts"]) for m in looks)
    if a.action in ("walk", "run"):
        r = rig[0]; S = r.stride[a.action == "run"]; F = [(0, r.points(*r.gait(i / 8, a.action == "run", S)), 90, "%d/8" % i) for i in range(8)]; w = max(w, S * .75)
    elif a.action:
        if (kind, a.action) not in actions:
            die("there is no action '%s' for it. Actions: walk, run, %s" % (a.action, ", ".join(sorted(k[1] for k in actions if k[0] == kind))))
        act = actions[(kind, a.action)]; r = rig[0]; n = 6; w = max(w, H * (1.15 if act.get("hold") else .85)); F = [(0, r.points(*r.act(act, act["length"] * i / (n if act.get("loop") else n - 1))), 32, "%.1f s" % (act["length"] * i / (n if act.get("loop") else n - 1))) for i in range(n)]
    elif a.count == 1:
        r = rig[0]; V = r.points(*r.act(actions[(kind, "idle")], 0)); F = [(0, V, t, n) for t, n in ((0, "front"), (40, "front left"), (90, "left side"), (180, "back"))]
    else:
        F = [(i, r.points(*r.act(actions[(kind, "idle")], i * .7)), 18, names[i]) for i, r in enumerate(rig)]
    n = len(F); per = n if n <= 6 else math.ceil(n / 2); rows = math.ceil(n / per); high = max(float(f[1][:, 2].max()) for f in F); el = math.atan2(7, 30); gap = (high * 1.08 + .12) / math.sin(el); back = (rows - 1) * gap; q = []
    for i, (k, V, t, _) in enumerate(F):
        q.append(dict(look=k, verts=[[round(float(c), 4) for c in v] for v in V], at=[(i % per - (per - 1) / 2) * w, (i // per) * gap, 0], turn=t))
    width = per * w + .1; tall = high * 1.1 + w * .3; X = min(1560, max(640, per * 260));  span = tall + back * math.sin(el); Y = int(min(1200, max(300, X * span / width * 1.04))); width = max(width, span * 1.04 * X / Y); out = os.path.join(STATE, "draft_%s.png" % a.preset)
    if X >= Y:
        sc = width
    else:
        sc = width * Y / X
    blender(dict(cmd="draft", figures=q, looks=[dict(faces=m["faces"], cols=m["cols"]) for m in looks], res=[X, Y], width=sc, mid=[0, back / 2, high * .5], out=out.replace("\\", "/"))); import cv2; im = cv2.imread(out)
    for i, f in enumerate(F):
        x = int(X / 2 + (i % per - (per - 1) / 2) * w * X / width - 34); y = int(Y / 2 + (.5 * high * math.cos(el) + (back / 2 - (i // per) * gap) * math.sin(el)) * X / width + 14); cv2.putText(im, f[3], (max(4, x), min(Y - 8, max(14, y))), 0, .5, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(im, f[3], (max(4, x), min(Y - 8, max(14, y))), 0, .5, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(out, im); print("LOOK AT THIS IMAGE NOW: " + out)


def numbers(v, what):
    if v is None:
        return None
    try:
        r = [float(x) for x in v]
        if len(r) in (2, 3):
            return r
    except ValueError:
        if len(v) == 1:
            return v[0]
    die("%s needs X Y, or one name" % what)


def add_people(names, preset, seed, sets, at, face, spread, scene, script=None, loop=False, pictures=True, skip=()):
    """Used by `add` and by dungeon.py. Gives the records."""
    actions = char_anim.load_actions(); info = blender(dict(cmd="info", scene=scene)); clash = [n for n in names if n in info["chars"]]
    if clash:
        die("there is a character %s already. Choose another name, or use `change` or `script`." % ", ".join(clash))
    specs = [recipe(preset, seed + i, sets) for i in range(len(names))]; M = [char_geo.make(s) for s in specs]; q = dict(scene=info["scene"], file=info["file"]); R = max(m["radius"] for m in M); H = max(m["height"] for m in M)
    pl = blender(dict(q, cmd="place", at=at, count=len(names), radius=R, height=H, spread=spread, face=face, skip=[])); C = []; rng = random.Random(seed)
    for n, s, p, f in zip(names, specs, pl["places"], pl["face"]):
        C.append(build(n, preset, seed, s, p, f if f is not None else rng.uniform(-60, 60) if len(names) > 1 else 0.0, [], [], p, False, info, actions, []))
    put(q, C); return info, q, C, actions


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True); S = lambda p: p.add_argument("--scene", help="another scene in the open file, e.g. dungeon_crypt1")
    sub.add_parser("presets"); p = sub.add_parser("items"); p.add_argument("slot", nargs="?"); sub.add_parser("actions")
    p = sub.add_parser("draft"); p.add_argument("preset"); p.add_argument("--seed", type=int, default=1); p.add_argument("--count", type=int, default=1); p.add_argument("--set", nargs="+", default=[]); p.add_argument("--action")
    p = sub.add_parser("add"); p.add_argument("name"); p.add_argument("preset"); p.add_argument("--at", nargs="+", required=True); p.add_argument("--face"); p.add_argument("--seed", type=int); p.add_argument("--set", nargs="+", default=[]); p.add_argument("--count", type=int, default=1); p.add_argument("--spread", type=float, default=3.0); p.add_argument("--no-pictures", action="store_true"); S(p)
    p = sub.add_parser("script"); p.add_argument("name"); p.add_argument("steps", nargs="*"); p.add_argument("--from", dest="start", nargs="+"); p.add_argument("--loop", action="store_true"); p.add_argument("--dry", action="store_true"); p.add_argument("--no-pictures", action="store_true")
    p = sub.add_parser("change"); p.add_argument("name"); p.add_argument("--set", nargs="+", default=[]); p.add_argument("--seed", type=int); p.add_argument("--preset"); p.add_argument("--no-pictures", action="store_true")
    p = sub.add_parser("mark"); p.add_argument("name"); p.add_argument("--at", nargs="+", type=float); p.add_argument("--remove", action="store_true"); S(p)
    p = sub.add_parser("show"); p.add_argument("name"); p = sub.add_parser("remove"); p.add_argument("names", nargs="+"); sub.add_parser("list"); p = sub.add_parser("refresh"); p.add_argument("names", nargs="*"); sub.add_parser("undo")
    a = ap.parse_args(); os.makedirs(STATE, exist_ok=True)
    try:
        run(a)
    except (char_geo.CharError, char_anim.AnimError) as e:
        die("Nothing was changed. %s" % e)


def run(a):
    if a.cmd == "presets":
        print("\n".join("%-13s %s" % (k, v.get("about", "")) for k, v in presets().items())); return
    if a.cmd == "items":
        if a.slot and a.slot not in char_geo.SLOTS:
            die("there is no slot '%s'. Slots: %s" % (a.slot, ", ".join(char_geo.SLOT_ORDER)))
        for s in [a.slot] if a.slot else char_geo.SLOT_ORDER:
            print("%s: %s" % (s, ", ".join(char_geo.SLOTS[s])))
        print("\nWith a colour: hat=cap:red, torso=plate:#7788aa. Colours: " + ", ".join(char_geo.COLOURS)); return
    actions = char_anim.load_actions()
    if a.cmd == "actions":
        for r, t in (("human", "people, goblins, boss"), ("four", "boar, wolf")):
            print(t + ":\n" + "\n".join("  %-11s %s%s" % (k[1], v.get("about", ""), ", %.1f s" % v["length"] if not v.get("loop") else "") for k, v in actions.items() if k[0] == r))
        return
    if a.cmd == "draft":
        if not 1 <= a.count <= 12:
            die("--count must be 1 to 12")
        if a.count > 1 and a.action:
            die("use --action with one figure, not with --count")
        draft(a, actions); return
    if a.cmd == "undo":
        log = sorted(glob.glob(os.path.join(STATE, "char_*.json")))
        if not log:
            die("there is nothing to undo")
        u = json.load(open(log[-1], encoding="utf-8")); info = blender(dict(cmd="info")); q = dict(file=info["file"])
        if u["file"] != info["file"]:
            die("the last change was made in another file: %s" % u["file"])
        gone = [n for n, r in u["before"].items() if r is None]; back = {}
        for n, r in u["before"].items():
            if r:
                back.setdefault(r["scene"], []).append((n, r))
        for s, L in back.items():
            if s not in info["scenes"]:
                die("the scene '%s' does not exist any more" % s)
            i = blender(dict(cmd="info", scene=s)); put(dict(q, scene=s), [rebuild(n, r, i, actions) for n, r in L], False)
        if gone:
            blender(dict(cmd="remove", names=gone))
        os.remove(log[-1]); print("Undone: " + ", ".join(["%s is back as it was" % n for L in back.values() for n, _ in L] + ["%s is gone" % n for n in gone])); return
    if a.cmd == "mark":
        if not re.fullmatch(r"[a-z][a-z0-9_]*", a.name):
            die("a name has small letters, numbers and _ only")
        print("\n".join(blender(dict(cmd="mark", name=a.name, at=a.at, scene=a.scene, remove=a.remove))["lines"])); return
    if a.cmd == "add":
        if not re.fullmatch(r"[a-z][a-z0-9_]*", a.name):
            die("a name has small letters, numbers and _ only, for example guard_1")
        if not 1 <= a.count <= 40:
            die("--count must be 1 to 40")
        seed = a.seed if a.seed is not None else sum((i + 1) * ord(c) for i, c in enumerate(a.name)); names = [a.name] if a.count == 1 else ["%s%d" % (a.name, i + 1) for i in range(a.count)]; face = a.face
        try:
            face = float(face) if face is not None else None
        except ValueError:
            pass
        info, q, C, _ = add_people(names, a.preset, seed, a.set, numbers(a.at, "--at"), face, a.spread, a.scene)
        for c in C:
            print("%s: %s at %.1f %.1f, height %.2f. %s" % (c["name"], a.preset, *c["rec"]["at"], text(c["rec"]["spec"])))
        if not a.no_pictures:
            picture(q, names[0], C[0]["rec"])
        print("They stand and breathe. Give them something to do: python character.py script %s \"go X Y\" \"wave 3\"" % names[0]); print(SAVE); return
    info = blender(dict(cmd="info")); T = info["chars"]
    if a.cmd == "list":
        for n, r in sorted(T.items()):
            print("%-14s %-12s %-16s at %.1f %.1f  %s" % (n, r["preset"], r["scene"], *r["at"][:2], " | ".join(r["words"]) + (" | loop" if r["loop"] else "") if r["words"] else "stands"))
        print("%d characters. Markers in %s: %s" % (len(T), info["scene"], ", ".join(sorted(info["marks"])) or "none")); return
    names = a.names if a.cmd in ("remove", "refresh") else [a.name]; miss = [n for n in names if n not in T]
    if miss:
        die("there is no character '%s'. Characters: %s" % (miss[0], ", ".join(sorted(T)) or "none"))
    if a.cmd == "remove":
        r = blender(dict(cmd="remove", names=names)); log = sorted(glob.glob(os.path.join(STATE, "char_*.json"))); k = int(os.path.basename(log[-1])[5:-5]) + 1 if log else 1; json.dump(dict(file=info["file"], before=r["before"]), open(os.path.join(STATE, "char_%05d.json" % k), "w", encoding="utf-8")); print("Removed: %s. `undo` brings them back." % ", ".join(names)); print("The .blend is NOT saved."); return
    if a.cmd == "refresh":
        todo = names or sorted(T); by = {}
        for n in todo:
            by.setdefault(T[n]["scene"], []).append(n)
        for s, L in by.items():
            i = blender(dict(cmd="info", scene=s)); C = []; q = dict(scene=s, file=info["file"])
            for n in L:
                r = T[n]; k = blender(dict(q, cmd="plan", name=n, steps=r["steps"], at=r["at"], heading=r["heading"], loop=r["loop"], radius=r["radius"], height=r["height"])); r = dict(r, plan=k["plan"] if r["steps"] else [], start=k["start"], at=k["start"]); C.append(rebuild(n, r, i, actions)); [print(n + ": " + x) for x in k["lines"]]
            put(q, C)
        print("Made again for %d characters, for the ground and the frame rate of now." % len(todo)); return
    r = T[a.name]; q = dict(scene=r["scene"], file=info["file"]); i = blender(dict(cmd="info", scene=r["scene"]))
    if a.cmd == "show":
        picture(q, a.name, r); return
    if a.cmd == "change":
        if not (a.set or a.preset or a.seed is not None):
            die("say what: --set hat=crown, --preset knight or --seed 5")
        seed = a.seed if a.seed is not None else r["seed"]; spec = recipe(a.preset or r["preset"], seed, a.set) if a.preset or a.seed is not None else char_geo.change(r["spec"], a.set, random.Random(seed))
        if char_geo.BODIES[spec["body"]]["rig"] != char_geo.BODIES[r["spec"]["body"]]["rig"] and r["steps"]:
            die("a %s cannot do the script of a %s. Remove it and add a new one." % (spec["body"], r["spec"]["body"]))
        c = rebuild(a.name, dict(r, spec=spec, seed=seed, preset=a.preset or r["preset"]), i, actions); put(q, [c]); print("%s: %s" % (a.name, text(spec)))
    elif a.cmd == "script":
        rig = char_geo.BODIES[r["spec"]["body"]]["rig"]; steps = [step(s, actions, rig, k + 1) for k, s in enumerate(a.steps)]; at = r["at"]
        if a.start:
            pl = blender(dict(q, cmd="place", at=numbers(a.start, "--from"), count=1, radius=r["radius"], height=r["height"], spread=2.0, face=None, skip=[a.name])); at = pl["places"][0]
        if any(actions[(rig, s["do"])].get("hold") and not actions[(rig, s["do"])].get("loop") for s in steps[:-1] if "do" in s):
            print("NOTE: after `die` there are more steps. The character will stand up again.")
        k = blender(dict(q, cmd="plan", name=a.name, steps=steps, at=at, heading=r["heading"], loop=a.loop, radius=r["radius"], height=r["height"])); c = build(a.name, r["preset"], r["seed"], r["spec"], k["start"], r["heading"], steps, k["plan"] if steps else [], k["start"], a.loop and bool(steps), i, actions, a.steps); R = c["rec"]; print("\n".join(k["lines"]), end="\n" if k["lines"] else "")
        for n, t0, t1 in R["times"]:
            if n is not None:
                print("  %6.1f s to %6.1f s  frame %5d  %s" % (t0, t1, round(i["first"] + t0 * i["fps"]), a.steps[n] if n < len(a.steps) else "back to the start"))
        L = sum(math.dist(p[:2], w[:2]) for s in k["plan"] if "move" in s for p, w in zip(s["move"], s["move"][1:])); print("%s: %d steps, %.1f m of way, done at frame %d (%.4g frames per second)%s." % (a.name, len(steps), L, R["done"], i["fps"], ", then again from the start" if R["loop"] else ""))
        if R["done"] > i["last"]:
            print("NOTE: the scene ends at frame %d, before the script does. Ask the user to set the end to %d or more." % (i["last"], R["done"]))
        if a.dry:
            print("DRY RUN: nothing was changed."); return
        put(q, [c])
    if not a.no_pictures:
        picture(q, a.name, c["rec"])
    print(SAVE)


if __name__ == "__main__":
    main()
