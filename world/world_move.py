"""Move whole things in the open village scene. Guide: WORLD_MOVE.md

    python world_move.py list [text]                  things you can move
    python world_move.py show house5                  parts, ground contact, pictures
    python world_move.py move house5 --to 12 -30 --face road
    python world_move.py move house5 --by 0 3 --turn 15
    python world_move.py seat house5                  fix height and foundation only
    python world_move.py undo                         take back the last move
    python world_move.py add tavern new_lamp          register parts
    python world_move.py drop tavern old_lamp
    python world_move.py new well --kind prop well_ring well_roof
    python world_move.py front house8 south           which side is the front

It never saves the .blend. Saving is a separate step after the user agrees.
"""
import argparse, glob, json, os, socket, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REG = os.environ.get("WORLD_THINGS", os.path.join(HERE, "world_things.json"))
STATE = os.environ.get("WORLD_STATE", os.path.join(HERE, ".world_undo"))
PORT = int(os.environ.get("WORLD_PORT", "9876"))


def die(msg):
    print("STOP: " + msg)
    sys.exit(1)


def blender(q, files=("world_move_bl.py",)):
    code = "\n".join(open(os.path.join(HERE, f), encoding="utf-8").read() for f in files) + "\nimport json as _j\nworld_move(_j.loads(%r))\n" % json.dumps(q)
    try:
        s = socket.create_connection(("127.0.0.1", PORT), timeout=10)
    except OSError:
        die("Blender is not reachable. Ask the user to open the village file and start the MCP server.")
    s.settimeout(300); s.sendall(json.dumps({"type": "execute_code", "params": {"code": code}}).encode()); buf = b""
    while True:
        c = s.recv(1 << 20)
        if not c:
            die("Blender closed the connection")
        buf += c
        try:
            r = json.loads(buf); break
        except ValueError:
            continue
    s.close(); t = str((r.get("result") or {}).get("result", r) if isinstance(r.get("result"), dict) else r)
    if "@@WM@@" not in t:
        die("Blender gave no answer: " + t[-800:])
    return json.loads(t.split("@@WM@@")[1].split("@@END@@")[0])


def save_reg(reg):
    tmp = REG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(reg, f, indent=1)
    os.replace(tmp, REG)


def sheet(name):
    import cv2
    import numpy as np
    im = {}
    for k in ("front", "right", "back", "left", "over"):
        p = os.path.join(STATE, "shot_%s.png" % k); im[k] = cv2.imread(p); os.remove(p)
        t = "overview" if k == "over" else k + " side"; w = cv2.getTextSize(t, 0, .55, 1)[0][0]; im[k][4:28, 4:w + 14] = 255; cv2.putText(im[k], t, (9, 21), 0, .55, (0, 0, 0), 1, cv2.LINE_AA)
    out = os.path.join(STATE, name + ".png")
    cv2.imwrite(out, np.vstack([im["over"], np.hstack([im["front"], im["right"]]), np.hstack([im["back"], im["left"]])]))
    print("LOOK AT THIS IMAGE NOW: " + out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("filter", nargs="?")
    p = sub.add_parser("show"); p.add_argument("name"); p.add_argument("--no-pictures", action="store_true")
    for c in ("move", "seat"):
        p = sub.add_parser(c); p.add_argument("name"); p.add_argument("--dry", action="store_true"); p.add_argument("--no-pictures", action="store_true"); p.add_argument("--leave", nargs="+", default=[])
        if c == "move":
            g = p.add_mutually_exclusive_group(); g.add_argument("--to", nargs=2, type=float); g.add_argument("--by", nargs=2, type=float)
            g = p.add_mutually_exclusive_group(); g.add_argument("--face"); g.add_argument("--turn", type=float, default=0.0); p.add_argument("--allow", nargs="+", default=[])
    p = sub.add_parser("undo"); p.add_argument("--force", action="store_true")
    for c in ("add", "drop"):
        p = sub.add_parser(c); p.add_argument("name"); p.add_argument("objects", nargs="+"); p.add_argument("--yard", help="loose item in the yard, e.g. cart")
    p = sub.add_parser("new"); p.add_argument("name"); p.add_argument("--kind", choices=["building", "prop"], required=True); p.add_argument("objects", nargs="+")
    p = sub.add_parser("front"); p.add_argument("name"); p.add_argument("side")

    a = ap.parse_args(); reg = json.load(open(REG, encoding="utf-8")); T = reg["things"]; os.makedirs(STATE, exist_ok=True)
    if a.cmd not in ("list", "undo", "new") and a.name not in T:
        near = [k for k in T if a.name.lower().replace("_", "").rstrip("0123456789") in k]
        die("there is no thing called '%s'. %s" % (a.name, "Similar: " + ", ".join(near[:20]) if near else "Run `list`."))
    q = dict(cmd=a.cmd, reg=reg, out=os.path.join(STATE, "shot").replace("\\", "/"), pictures=not getattr(a, "no_pictures", False))
    log = sorted(glob.glob(os.path.join(STATE, "undo_*.json")))
    if a.cmd == "list":
        q["filter"] = a.filter
    elif a.cmd == "show":
        q["name"] = a.name
    elif a.cmd in ("move", "seat"):
        if a.cmd == "move" and not (a.to or a.by or a.face or a.turn):
            die("say where: --to X Y, --by DX DY, --face road or --turn DEGREES")
        q.update(cmd="move", mode=a.cmd, name=a.name, dry=a.dry, leave=a.leave, to=getattr(a, "to", None), by=getattr(a, "by", None),
                 face=getattr(a, "face", None), turn=getattr(a, "turn", 0.0), allow=getattr(a, "allow", []))
    elif a.cmd == "undo":
        if not log:
            die("there is nothing to undo")
        q.update(undo=json.load(open(log[-1], encoding="utf-8")), force=a.force)
    elif a.cmd == "front":
        q.update(name=a.name, side=a.side)
    else:
        own = {n: k for k, t in T.items() for n in t["body"] + [x for c in t.get("yard", {}).values() for x in c]}
        if a.cmd == "drop":
            t = T[a.name]; bad = [n for n in a.objects if own.get(n) != a.name]
            if bad:
                die("not part of %s: %s" % (a.name, ", ".join(bad)))
            t["body"] = [n for n in t["body"] if n not in a.objects]
            t["yard"] = {k: v for k, v in ((k, [n for n in c if n not in a.objects]) for k, c in t.get("yard", {}).items()) if v}
        else:
            bad = ["%s (in %s)" % (n, own[n]) for n in a.objects if n in own]
            if bad:
                die("already registered: %s. Use `drop` first." % ", ".join(bad))
            r = blender(dict(q, cmd="check", objects=a.objects))
            if not r["ok"]:
                die(r["lines"][0])
            if a.cmd == "new":
                if a.name in T:
                    die("'%s' already exists" % a.name)
                T[a.name] = dict(kind=a.kind, body=a.objects)
            elif a.yard:
                T[a.name].setdefault("yard", {}).setdefault(a.yard, []).extend(a.objects)
            else:
                T[a.name]["body"] += a.objects
        for k in ("along_ground", "ignore"):
            reg[k] = [n for n in reg[k] if a.cmd == "drop" or n not in a.objects]
        save_reg(reg); print("Registered. %s now has %d parts." % (a.name, len(T[a.name]["body"]) + sum(map(len, T[a.name].get("yard", {}).values())))); return
    r = blender(q)
    if not r["ok"]:
        die("\n".join(r["lines"]))
    print("\n".join(r["lines"]))
    if r.get("undo"):
        k = int(os.path.basename(log[-1])[5:-5]) + 1 if log else 1
        with open(os.path.join(STATE, "undo_%05d.json" % k), "w", encoding="utf-8") as f:
            json.dump(r["undo"], f)
        for old in log[:-49]:
            os.remove(old)
        if r["new"]:
            T[a.name]["foundation"] = r["new"]; save_reg(reg)
    if r.get("front"):
        T[a.name]["front"] = r["front"]; save_reg(reg)
    if r.get("done"):
        u = q["undo"]
        if u["new"] and T.get(u["name"], {}).get("foundation") == u["new"]:
            del T[u["name"]]["foundation"]; save_reg(reg)
        os.remove(log[-1])
    if q["pictures"] and (a.cmd == "show" or r.get("undo")):       # after the undo record is safe
        p = blender(dict(q, cmd="pics", name=a.name))
        sheet(a.name) if p["ok"] else print("No picture: " + p["lines"][0])
    if r.get("undo"):
        print("The .blend is NOT saved. Show the picture to the user. Save only after they agree. To take it back: undo")


if __name__ == "__main__":
    main()
