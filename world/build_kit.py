"""Build houses, churches, stalls and props from a parts list. Guide: BUILD_KIT.md

    python build_kit.py parts [window]                 all parts, or the keys of one part
    python build_kit.py check church                   is kits/church.json correct?
    python build_kit.py draft church                   pictures in an empty scene
    python build_kit.py draft house5 --inside          pictures of every room
    python build_kit.py build church --near 7 13       put it on flat free ground near there
    python build_kit.py build church --to 7 13 --face road
    python build_kit.py build church                   build again in the same place
    python build_kit.py remove house8
    python build_kit.py undo                           take back the last build or remove

It never saves the .blend. Saving is a separate step after the user agrees.
"""
import argparse, glob, json, os, re, sys

import kit_geo
import kit_tex
import world_move as wm

HERE = os.path.dirname(os.path.abspath(__file__)); KITS = os.environ.get("KIT_DIR", os.path.join(HERE, "kits")); STATE = wm.STATE; die = wm.die


def blender(q):
    return wm.blender(q, ("world_move_bl.py", "build_kit_bl.py"))


def read_json(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except json.JSONDecodeError as e:
        die("%s is not correct JSON: line %d, column %d: %s" % (os.path.basename(p), e.lineno, e.colno, e.msg))


def load(name):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        die("a name has small letters, numbers and _ only, for example stall_red")
    p = os.path.join(KITS, name + ".json")
    if not os.path.exists(p):
        die("there is no file %s. Write it first. Example: kits/example_chapel.json" % p)
    lib = {}
    for f in glob.glob(os.path.join(KITS, "parts", "*.json")):
        k = os.path.basename(f)[:-5]
        if k in kit_geo.PARTS:
            die("the saved part '%s' has the name of a kit part. Rename the file." % k)
        lib[k] = read_json(f)
    try:
        spec = read_json(p); return spec, kit_geo.Kit(spec, lib, models())
    except kit_geo.KitError as e:
        die("%s.json has mistakes. Nothing was built.\n%s" % (name, e))


def models():
    """Finished models with their size, read from the files."""
    r = {}
    for f in glob.glob(os.path.join(HERE, "ai_assets", "textured", "gen_*.glb")):
        with open(f, "rb") as h:
            b = h.read(20); g = json.loads(h.read(int.from_bytes(b[12:16], "little")))
        if len(g["nodes"]) != 1 or set(g["nodes"][0]) - {"mesh", "name"}:
            continue
        a = [g["accessors"][p["attributes"]["POSITION"]] for m in g["meshes"] for p in m["primitives"]]; lo = [min(x["min"][i] for x in a) for i in range(3)]; hi = [max(x["max"][i] for x in a) for i in range(3)]
        r[os.path.basename(f)[4:-4]] = dict(min=[lo[0], -hi[2], lo[1]], max=[hi[0], -lo[2], hi[1]], file=f.replace("\\", "/"))      # Blender axes
    return r


def extras(kit):
    c = lambda h: [(int(h[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)]
    return dict(props=[dict(d, file=kit.models[d["model"]]["file"]) for d in kit.props], lights=[dict(d, rgb=c(d["color"])) for d in kit.lights])


def inside(kit):
    """Camera places for each room: the two corners with the most free space in front."""
    out = []
    for r in kit.rooms.values():
        mid = ((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2); B = [b for _, k, bs in kit.solid if k == r.id for b in bs if b[5] > r.z0 + 1.1]; best = []
        for x, sx in ((r.x0 + r.t, 1), (r.x1 - r.t, -1)):
            for y, sy in ((r.y0 + r.t, 1), (r.y1 - r.t, -1)):
                for e in (.3, .7):
                    c = (x + sx * e, y + sy * e); d = min([9] + [max(b[0] - c[0], c[0] - b[3], b[1] - c[1], c[1] - b[4]) for b in B]); best.append((min(d, .5) - e * .1, c))
        best.sort(reverse=True); a = best[0][1]; b = next((c for _, c in best if (c[0] - mid[0]) * (a[0] - mid[0]) < 0 and (c[1] - mid[1]) * (a[1] - mid[1]) < 0), best[1][1])
        out.append(dict(id=r.id, z=r.z0, h=r.H, mid=mid, size=(r.x1 - r.x0, r.y1 - r.y0), corners=[a, b], hide=[p["id"] for p in kit.parts if p["part"] in ("gable_roof", "spire", "battlement", "porch", "beams")]))
    return out


def label(im, t):
    import cv2
    w = cv2.getTextSize(t, 0, .55, 1)[0][0]; im[4:28, 4:w + 14] = 255; cv2.putText(im, t, (9, 21), 0, .55, (0, 0, 0), 1, cv2.LINE_AA)


def materials(meshes, kit):
    return kit_tex.make(sorted({m for d in meshes for m in d["mats"]}), kit.glass, os.path.join(STATE, "tex"))


def undo_file(rec):
    log = sorted(glob.glob(os.path.join(STATE, "kit_*.json"))); k = int(os.path.basename(log[-1])[4:-5]) if log else 0
    return os.path.join(STATE, "kit_%05d" % (k + (0 if rec is None else 1))) if log or rec is not None else None


def pictures(q, name):
    p = blender(dict(q, cmd="pics", name=name)); wm.sheet(name) if p["ok"] else print("No picture: " + p["lines"][0])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parts"); p.add_argument("name", nargs="?")
    for c in ("check", "draft", "build", "remove"):
        p = sub.add_parser(c); p.add_argument("name")
        if c == "draft":
            p.add_argument("--inside", action="store_true")
        if c == "build":
            g = p.add_mutually_exclusive_group(); g.add_argument("--to", nargs=2, type=float); g.add_argument("--near", nargs=2, type=float); p.add_argument("--radius", type=float, default=20)
            g = p.add_mutually_exclusive_group(); g.add_argument("--face"); g.add_argument("--turn", type=float, default=0.0); p.add_argument("--allow", nargs="+", default=[]); p.add_argument("--no-pictures", action="store_true")
    sub.add_parser("undo"); a = ap.parse_args(); os.makedirs(STATE, exist_ok=True)
    if a.cmd == "parts":
        if a.name:
            if a.name not in kit_geo.PARTS:
                die("there is no part '%s'" % a.name)
            d, t = kit_geo.PARTS[a.name]; print("%s: %s" % (a.name, t)); print("\n".join("  %-12s %s" % (k, "REQUIRED" if v is None else "default " + json.dumps(v)) for k, v in d.items()))
        else:
            print("\n".join("%-12s %s" % (k, t) for k, (d, t) in kit_geo.PARTS.items())); print("\nMaterials: " + ", ".join(kit_geo.MATERIALS) + "\nWith a colour: cloth:#a02020, plaster:#c8b890, stripes:#a02020,#e0d8c0")
            s = [os.path.basename(f)[:-5] for f in glob.glob(os.path.join(KITS, "parts", "*.json"))]; print("Saved parts: " + (", ".join(sorted(s)) or "none"))
        return
    reg = json.load(open(wm.REG, encoding="utf-8")); T = reg["things"]; q = dict(reg=reg, name=getattr(a, "name", None), out=os.path.join(STATE, "shot").replace("\\", "/"))
    if a.cmd in ("check", "draft", "build"):
        spec, kit = load(a.name); n = sum(len(m["faces"]) for m in kit.out)
        if a.cmd != "build":
            print("%s.json is correct: %d parts, %d faces." % (a.name, len(kit.out), n))
    if a.cmd == "draft":
        drop = -.15 if kit.kind == "prop" else -.4; extra, _ = kit_geo.ground_parts(kit, drop, [[drop] * 80] * len(kit.doors)) if kit.kind == "building" else ([], 0)
        if kit.kind == "prop":
            drop = 0
        M = kit.out + extra; r = blender(dict(q, cmd="kit_draft", meshes=M, mats=materials(M, kit), **extras(kit), rooms=inside(kit) if a.inside else [], ground=drop, roofs=[p["id"] for p in kit.parts if p["part"] in ("gable_roof", "spire", "battlement")]))
        if not r["ok"]:
            die(r["lines"][0])
        import cv2
        import numpy as np
        if a.inside:
            R = []
            for i, d in enumerate(inside(kit)):
                V = []
                for k in ("top", 0, 1):
                    f = os.path.join(STATE, "shot_%d_%s.png" % (i, k)); v = cv2.imread(f); os.remove(f)
                    label(v, "%s, %s" % (d["id"], "from above" if k == "top" else "from a corner"))
                    V.append(v)
                R.append(np.hstack(V))
            out = os.path.join(STATE, a.name + "_inside.png"); cv2.imwrite(out, np.vstack(R)); print("LOOK AT THIS IMAGE NOW: " + out); return
        im = {k: cv2.imread(os.path.join(STATE, "shot_%s.png" % k)) for k in ("main", "front", "right", "back", "inside")}
        for k, v in im.items():
            t = "without roof" if k == "inside" else k
            label(v, t)
            os.remove(os.path.join(STATE, "shot_%s.png" % k))
        out = os.path.join(STATE, a.name + "_draft.png"); cv2.imwrite(out, np.vstack([im["main"], np.hstack([im["front"], im["right"]]), np.hstack([im["back"], im["inside"]])])); print("LOOK AT THIS IMAGE NOW: " + out)
    elif a.cmd == "build":
        base = undo_file(1); doors = [dict(o=d["F"].at((0, -d["out"], 0)).o, x=d["F"].x, y=d["F"].y, u=d["u"], w=d["w"]) for d in kit.doors]
        r = blender(dict(q, cmd="kit", kind=kit.kind, meshes=kit.out, mats=materials(kit.out, kit), **extras(kit), doors=doors, floor_above=spec.get("floor_above", .15 if kit.kind == "building" else .05), backup=(base + ".blend").replace("\\", "/"),
                         to=a.to, near=a.near, radius=a.radius, face=a.face, turn=a.turn, allow=a.allow))
        if not r["ok"]:
            die("\n".join(r["lines"]))
        u = r["undo"]; u["thing"] = T.get(a.name); save = lambda: json.dump(u, open(base + ".json", "w", encoding="utf-8")); save()
        t = dict(kind=kit.kind, body=u["new"][:], front=[u["new"][0], -90], floor_above=spec.get("floor_above", .15 if kit.kind == "building" else .05), kit=True); lost = []
        if kit.kind == "building":
            G, lost = kit_geo.ground_parts(kit, r["bottom"], r["profiles"]); g = blender(dict(q, cmd="kit_add", meshes=G, mats=materials(G, kit), root=u["new"][0], collection=r["collection"]))
            if not g["ok"]:
                die("The building stands, but foundation and steps failed. Run `undo`.\n" + g["lines"][0])
            u["new"] += g["made"]; save()
            for m in g["made"]:
                if m.endswith("_foundation"):
                    t["foundation"] = m
                else:
                    t["below"] = [m]
        T[a.name] = t; wm.save_reg(reg); print("\n".join(r["lines"])); c = blender(dict(q, cmd="kit_check")); print("\n".join(c["lines"]))
        if lost:
            print("NOTE: the steps at %s do not reach the ground. Choose a flatter place." % ", ".join(lost))
        print("%d objects, %d faces." % (len(u["new"]), n))
        if not a.no_pictures:
            pictures(q, a.name)
        print("The .blend is NOT saved. Show the picture to the user. Save only after they agree. To take it back: python build_kit.py undo")
    elif a.cmd == "remove":
        if a.name not in T:
            die("there is no thing called '%s'. Run `python world_move.py list`." % a.name)
        if T[a.name]["kind"] == "fixed" and not T[a.name].get("loose"):
            die("'%s' follows the ground and cannot be removed with this tool." % a.name)
        base = undo_file(1); r = blender(dict(q, cmd="kit_remove", backup=(base + ".blend").replace("\\", "/")))
        if not r["ok"]:
            die("\n".join(r["lines"]))
        u = r["undo"]; u["thing"] = T.pop(a.name); json.dump(u, open(base + ".json", "w", encoding="utf-8")); wm.save_reg(reg); print("\n".join(r["lines"])); print("The .blend is NOT saved.")
    elif a.cmd == "undo":
        base = undo_file(None)
        if not base:
            die("there is nothing to undo")
        u = read_json(base + ".json"); r = blender(dict(q, cmd="kit_undo", undo=u, backup=(base + ".blend").replace("\\", "/")))
        if not r["ok"]:
            die("\n".join(r["lines"]))
        T.pop(u["name"], None)
        if u["thing"]:
            T[u["name"]] = u["thing"]
        wm.save_reg(reg); print("\n".join(r["lines"])); os.remove(base + ".json"); os.path.exists(base + ".blend") and os.remove(base + ".blend")


if __name__ == "__main__":
    main()
