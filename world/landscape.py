"""Creeks, rivers, roads, paths and forests for the open village. Guide: LANDSCAPE.md

    python landscape.py map                                          numbered map with heights. Look at it first
    python landscape.py creek mill_creek --from -30 50 --to -40 -30 --pond 6
    python landscape.py river big_river --from 40 35 --to 71 -40 --width 5
    python landscape.py road north_road --from road --to 10 30       a start or end can be a name
    python landscape.py path church_path --from church --to road
    python landscape.py forest west_wood --at -60 20 --radius 12 --trees oak birch
    python landscape.py list
    python landscape.py show mill_creek                              pictures again
    python landscape.py remove mill_creek
    python landscape.py undo                                         take back the last change

Use --dry to test without a change. Use the same name again to replace a feature.
It never saves the .blend. Saving is a separate step after the user agrees.
"""
import argparse, glob, json, math, os, re

import numpy as np

import kit_geo
import kit_tex
import land_geo as lg
import world_move as wm

STATE = wm.STATE; die = wm.die


def blender(q):
    r = wm.blender(q, ("world_move_bl.py", "build_kit_bl.py", "landscape_bl.py"))
    if not r["ok"]:
        die("\n".join(r["lines"]))
    return r


def point(I, land, words, other):
    """A place from the command line: two numbers, or a name."""
    if len(words) == 2:
        try:
            p = [float(w) for w in words]
        except ValueError:
            die("a place is two numbers (X Y) or one name, not: " + " ".join(words))
        b = land.t.box; q = [min(max(p[0], b[0]), b[2]), min(max(p[1], b[1]), b[3])]
        for i, (lo, hi) in enumerate(((b[0], b[2]), (b[1], b[3]))):  # close to the edge means: run off the map
            q[i] = lo if q[i] - lo < 2.5 else hi if hi - q[i] < 2.5 else q[i]
        return tuple(q), None
    n = words[0]
    if len(words) != 1:
        die("a place is two numbers (X Y) or one name, not: " + " ".join(words))
    if n in I["fronts"]:
        return tuple(I["fronts"][n]), n
    if n in I["things"]:
        die("the front of '%s' is not known. Give two numbers. It is at %.1f %.1f" % (n, *I["things"][n]["at"]))
    f = I["features"].get(n); ways = [np.array(f["path"])] if f and "path" in f else [lg.resample(lg.smooth(r["path"])) for r in I["old_roads"].values()] if n == "road" else []
    if n == "road":
        ways += [np.array(f["path"]) for f in I["features"].values() if f["kind"] in ("road", "path")]
    if not ways:
        die("there is no place called '%s'. Use X Y, the name of a building, `road`, or the name of a river or road" % n)
    if other is None:
        die("the other end must be a point or a building when this end is '%s'" % n)
    P = np.concatenate(ways); return tuple(float(v) for v in P[((P - other) ** 2).sum(1).argmin()]), None


def make_way(I, a, land, old):
    pre = lg.PRESET[a.cmd]; d = dict(kind=a.cmd, **{k: v for k, v in pre.items()})
    for k in ("width", "depth", "pond", "material"):
        if getattr(a, k, None) is not None:
            d[k] = getattr(a, k)
    wet = "bank" in d; lim = dict(creek=(.8, 3), river=(2.5, 12), road=(2, 6), path=(.7, 2))[a.cmd]
    if not lim[0] <= d["width"] <= lim[1]:
        die("--width of a %s must be %.1f to %.1f m" % (a.cmd, *lim))
    if wet and not .15 <= d["depth"] <= 2:
        die("--depth must be 0.15 to 2 m")
    if d.get("pond") and not d["width"] * .8 <= d["pond"] <= 14:
        die("--pond is the radius: %.1f to 14 m" % (d["width"] * .8))
    if not wet and d["material"] not in ("earth", "dirt", "gravel", "cobble", "stone"):
        die("--material must be earth, dirt, gravel, cobble or stone")
    e = [getattr(a, "from"), a.to]; named = [len(w) == 1 and w[0] not in I["fronts"] for w in e]
    if all(named):
        die("one end must be a point or a building")
    A = point(I, land, e[0], None)[0] if not named[0] else None; B, nb = point(I, land, e[1], A); A, na = point(I, land, e[0], B); via = [tuple(v) for v in a.via or []]; pts = [A] + via + [B]
    for p in via:
        if not land.t.inside(*p, 1):
            die("--via %.0f %.0f is outside the land" % p)
    half = d["width"] / 2 + (d["bank"] + .8 if wet else .4); ends = {na, nb} - {None}; blocks = [(n, h, -half + .05 if n in ends else x) for n, h, x in I["blocks"]]
    if math.dist(A, B) < 4:
        die("it would be shorter than 4 m")
    way = pts if a.straight else lg.route(land, a.cmd, pts, half, blocks, a.seed, I["roads"])
    if not a.straight:
        for p, i in ((A, 0), (B, len(way))):
            if not land.t.inside(*p, .01) and math.dist(p, way[0 if i == 0 else -1]) > .1:
                way.insert(i, p)
    P = lg.curve(way, blocks, half - .3, a.name) if not a.straight else lg.resample(lg.smooth(way) if len(way) > 2 else way); notes = []
    if a.straight:
        lg.check_way(P, half - .3, blocks, a.name)
    if d.get("pond"):
        blocks = blocks + [("the road", h, 0) for h in I["roads"]]
        try:
            lg.check_way(P[-1:], d["pond"] + d["bank"] + 1.2, blocks, "the pond of " + a.name)
        except lg.LandError as e:
            s = lg.pond_site(land, d["pond"] + d["bank"] + 1.2, np.array(B), blocks); raise lg.LandError(str(e).split(". Add")[0] + (". A low, free place for it: --to %.0f %.0f" % s if s else ". There is no free place near it. Use a smaller --pond"))
    if wet:
        P, L, cut, notes = lg.water_level(land, d, P, a.name); d.update(level=np.round(L, 4).tolist(), cut=np.round(cut, 3).tolist())
    d["path"] = np.round(P, 4).tolist(); return d, notes


def make_forest(I, a, land, old):
    if a.area:
        if len(a.area) < 6 or len(a.area) % 2:
            die("--area needs at least 3 corners: X Y X Y X Y")
        A = [a.area[i:i + 2] for i in range(0, len(a.area), 2)]
    elif a.at:
        if a.radius < 2:
            die("--radius must be 2 m or more")
        rng = np.random.default_rng(a.seed); A = [[a.at[0] + math.cos(t) * a.radius * k, a.at[1] + math.sin(t) * a.radius * k] for t, k in zip(np.linspace(0, 2 * math.pi, 14, False), rng.uniform(.85, 1.1, 14))]
    else:
        die("say where: --at X Y --radius R, or --area X Y X Y X Y")
    if not .5 <= a.density <= 25 or not 0 <= a.bushes <= .9:
        die("--density must be 0.5 to 25 trees per 100 square metres, and --bushes 0 to 0.9")
    d = dict(kind="forest", area=A, mix=a.trees, density=a.density, bushes=a.bushes, autumn=a.autumn, seed=a.seed)
    for k in a.trees:
        lg.plant(k, 0)
    bl = I["blocks"] + [(n, h, -1) for n, h in I["loose"]] + [("road", h, -1) for h in I["roads"]]; taken = [(t[0], t[1], 1.6) for n, f in land.f.items() if f["kind"] == "forest" for t in f["trees"] if t[2] not in ("bush", "rock")]
    d["trees"] = lg.scatter(land, d, a.name, bl, taken); big = sum(t[2] not in ("bush", "rock") for t in d["trees"])
    if not d["trees"]:
        die("there is no free ground for trees there")
    return d, ["%d trees and %d bushes and rocks. Roads, water and buildings stay free." % (big, len(d["trees"]) - big)]


def build(I, F):
    """Everything Blender needs for a set of features."""
    terrain = lg.Terrain(I["terrain"]); allf = dict(F)
    for n, r in I["old_roads"].items():
        allf["bridge_" + n] = dict(kind="road", old=True, width=r["width"], path=np.round(lg.resample(lg.smooth(r["path"])), 4).tolist(), material="dirt")
    land = lg.Land(terrain, allf); M = []; plants = {}; trees = []; bridges = {}
    for n, d in allf.items():
        if d["kind"] in ("creek", "river"):
            M.append(dict(name=n, feature=n, **lg.water_mesh(land, n)))
        elif d["kind"] == "forest":
            z = land.ground([t[0] for t in d["trees"]], [t[1] for t in d["trees"]])
            for i, (t, h) in enumerate(zip(d["trees"], z)):
                k = "%s_%d%s" % (t[2], t[3], "_autumn" if d["autumn"] else ""); plants.setdefault(k, None); trees.append(["%s_%s_%03d" % (n, t[2], i + 1), k, n, [t[0], t[1], float(h) - .04], t[5], t[4]])
                if plants[k] is None:
                    plants[k] = lg.plant(t[2], t[3], d["autumn"])
        else:
            m, b = lg.road_mesh(land, n); bridges[n] = b
            if m:
                M.append(dict(name=n, feature=n, **m))
    t = land.mesh() if land.water else None; mats = {m for x in M + list(plants.values()) for m in x["mats"]} | ({"gravel"} if t else set())
    return dict(cmd="land_apply", meshes=M, plants=plants, trees=trees, terrain=t, features=F, names=[m["name"] for m in M] + [t[0] for t in trees], mats=kit_tex.make(sorted(mats), {}, os.path.join(STATE, "tex"))), land, bridges


def checks(I, land, F, name, bridges):
    """Measured on the finished land, not on the plan."""
    L = []; d = F[name]; t = land.t
    if "bank" in d:
        for n, h, x in I["blocks"]:
            H = np.array(h); P = np.concatenate([H, (H + np.roll(H, -1, 0)) / 2, H.mean(0)[None]]); P = P[t.inside(P[:, 0], P[:, 1])]
            if len(P):
                only = lg.Land(t, {k: v for k, v in land.f.items() if k != name}); dz = float((only.ground(P[:, 0], P[:, 1]) - land.ground(P[:, 0], P[:, 1])).max())
                if dz > .05 and I["things"].get(n, {}).get("kind") == "building":
                    raise lg.LandError("the bank would take away the ground under '%s' (%.2f m). Use --via X Y to go further away, or a smaller --width or --pond" % (n, dz))
                if dz > .05:
                    L.append("NOTE: the ground at '%s' is now %.2f m lower. It may float." % (n, dz))
        cut = max(d["cut"]); lv = d["level"]; L.insert(0, "Flows from %.0f %.0f to %.0f %.0f and falls %.1f m. Deepest cut into the land: %.1f m." % (*d["path"][0], *d["path"][-1], lv[0] - lv[-1], cut))
    if "path" in d:
        P = np.array(d["path"]); s = sorted({n for n, h in I["loose"] if lg.in_hull(P, h, d["width"] / 2).any()})
        if s:
            L.append("NOTE: it crosses these old pieces: %s. They stay as they are. If the user agrees: python build_kit.py remove NAME" % ", ".join(s))
        if "bank" not in d:
            z = land.ground(P[:, 0], P[:, 1]); g = np.abs(z[8:] - z[:-8]) / (8 * lg.STEP); g = g[8:-8] if len(g) > 40 else g; dry = np.array([w is None for w in land.wet(P, d["width"] / 2 + 1)[0]]); g = g[dry[4:4 + len(g)]] if len(dry) >= len(g) + 4 else g
            if len(g) and g.max() > .35:
                L.append("NOTE: the steepest part climbs %.0f %%. Look at the picture." % (g.max() * 100))
    b = [n.replace("bridge_road_ribbon", "the old lane") for n, k in bridges.items() if k]
    if b:
        L.append("Bridges: " + ", ".join("%s (%d)" % (n.replace("bridge_road_ribbon", "the old lane"), k) for n, k in bridges.items() if k))
    return L


def label(im, t, x=4, y=4):
    import cv2
    (w, h), _ = cv2.getTextSize(t, 0, .45, 1); x = int(min(max(x, 0), im.shape[1] - w - 8)); y = int(min(max(y, 0), im.shape[0] - h - 8)); im[y:y + h + 8, x:x + w + 8] = 255; cv2.putText(im, t, (x + 4, y + h + 3), 0, .45, (0, 0, 0), 1, cv2.LINE_AA)


def shot(k):
    import cv2
    p = os.path.join(STATE, "shot_%s.png" % k); im = cv2.imread(p); os.remove(p); return im


def pictures(I, land, F, name):
    """Map view, one from above at an angle, and two from eye height."""
    d = F[name]; P = np.array(d["path"] if "path" in d else [t[:2] for t in d["trees"]]); lo, hi = P.min(0) - 6, P.max(0) + 6; c = (lo + hi) / 2; span = max(hi[0] - lo[0], (hi[1] - lo[1]) * 1.6, 24); z = lambda p: float(land.ground([p[0]], [p[1]])[0]); zc = max(z(p) for p in P[::max(1, len(P) // 30)])
    S = [dict(name="top", res=(960, 600), ortho=float(span), cam=(*map(float, c), 150)), dict(name="over", res=(960, 520), lens=32, cam=(float(c[0] - span * .25), float(c[1] - span * .75), zc + span * .5), aim=(*map(float, c), z(c)))]
    if "path" in d:
        wet = "bank" in d; allr = [np.array(f["path"]) for n, f in land.f.items() if ("bank" in f) != wet and "path" in f]; near = np.min([lg.near(P, Q)[0] for Q in allr], 0) if allr else np.full(len(P), 99); i = int(near.argmin()) if near.min() < 2 else len(P) // 3; j = len(P) * 3 // 4 if abs(len(P) * 3 // 4 - i) > 20 else len(P) // 4
        for n, k in (("near1", i), ("near2", j)):
            a = max(0, k - int((7 + d["width"]) / lg.STEP)); a = min(len(P) - 1, k + int((7 + d["width"]) / lg.STEP)) if k - a < 16 else a; N = lg.normals(P)[0][a]; e = P[a] + N * (d["width"] / 2 + 1.6); e = np.clip(e, land.t.box[:2], land.t.box[2:]); S.append(dict(name=n, res=(480, 340), lens=22, cam=(*map(float, e), max(z(e), z(P[a]), d["level"][a] if wet else -99) + 2.2), aim=(*map(float, P[k]), z(P[k]) + .3)))
    else:
        for n, a in (("near1", -.9), ("near2", 2.2)):
            e = np.clip(c + np.array([math.cos(a), math.sin(a)]) * (np.ptp(P, 0).max() / 2 + 6), land.t.box[:2], land.t.box[2:]); S.append(dict(name=n, res=(480, 340), lens=22, cam=(*map(float, e), z(e) + 1.8), aim=(*map(float, c), z(c) + 2)))
    blender(dict(reg=I["reg"], cmd="land_pics", shots=S, out=os.path.join(STATE, "shot").replace("\\", "/")))
    import cv2
    im = {s["name"]: shot(s["name"]) for s in S}; px = lambda p: (480 + (p[0] - c[0]) * 960 / span, 300 - (p[1] - c[1]) * 960 / span)
    for n, t in I["things"].items():
        x, y = px(t["at"])
        if t["kind"] == "building" and 0 < x < 960 and 0 < y < 600:
            label(im["top"], n, x - 20, y - 8)
    for n, t in (("top", "from above, north is up"), ("over", "from the south"), ("near1", "eye height 1"), ("near2", "eye height 2")):
        label(im[n], t)
    out = os.path.join(STATE, name + ".png"); cv2.imwrite(out, np.vstack([im["top"], im["over"], np.hstack([im["near1"], im["near2"]])])); print("LOOK AT THIS IMAGE NOW: " + out)


def draw_map(I, land, F):
    import cv2
    b = land.t.box; W = b[2] - b[0] + 8; c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2); w, h = 1400, int(1400 * (b[3] - b[1] + 8) / W); blender(dict(reg=I["reg"], cmd="land_pics", shots=[dict(name="map", res=(w, h), ortho=float(W), cam=(*map(float, c), 150))], out=os.path.join(STATE, "shot").replace("\\", "/"))); im = shot("map"); k = w / W
    px = lambda x, y: (int(w / 2 + (x - c[0]) * k), int(h / 2 - (y - c[1]) * k)); gx, gy = np.arange(b[0], b[2], .5), np.arange(b[1], b[3], .5); Z = land.ground(*np.meshgrid(gx, gy, indexing="ij")); q = np.floor(Z); e = np.argwhere((q[1:, 1:] != q[:-1, 1:]) | (q[1:, 1:] != q[1:, :-1]))
    for i, j in e:                                                # height lines, 1 m apart
        im[px(gx[i], gy[j])[1], px(gx[i], gy[j])[0]] = (60, 60, 60)
    for v in range(int(math.ceil(b[0] / 10)) * 10, int(b[2]) + 1, 10):
        x = px(v, 0)[0]; im[:, x] = im[:, x] // 2 + 100; label(im, str(v), x - 12, h - 20)
    for v in range(int(math.ceil(b[1] / 10)) * 10, int(b[3]) + 1, 10):
        y = px(0, v)[1]; im[y] = im[y] // 2 + 100; label(im, str(v), 0, y - 9)
    for x in range(int(b[0]) + 10, int(b[2]) - 5, 20):
        for y in range(int(b[1]) + 5, int(b[3]) - 5, 20):
            cv2.putText(im, "%.0fm" % land.ground([x], [y])[0], px(x, y), 0, .4, (0, 0, 160), 1, cv2.LINE_AA)
    for n, t in I["things"].items():
        if t["kind"] == "building" or n.startswith("field"):
            x, y = px(*t["at"]); label(im, n, x - 20, y - 8)
    for n, d in F.items():
        p = d["path"][len(d["path"]) // 2] if "path" in d else np.mean([t[:2] for t in d["trees"]], 0); x, y = px(*p); label(im, n + " (" + d["kind"] + ")", x - 20, y - 8)
    out = os.path.join(STATE, "map.png"); cv2.imwrite(out, im); print("Grid lines are 10 m apart: X at the bottom, Y at the left. North is up. Red = height in metres; water flows from high to low."); print("LOOK AT THIS IMAGE NOW: " + out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True); sub.add_parser("map"); sub.add_parser("list"); sub.add_parser("undo")
    for c in ("show", "remove"):
        sub.add_parser(c).add_argument("name")
    for c in ("creek", "river", "road", "path", "forest"):
        p = sub.add_parser(c); p.add_argument("name"); p.add_argument("--dry", action="store_true"); p.add_argument("--no-pictures", action="store_true"); p.add_argument("--seed", type=int, default=1)
        if c == "forest":
            p.add_argument("--at", nargs=2, type=float); p.add_argument("--radius", type=float, default=10); p.add_argument("--area", nargs="+", type=float); p.add_argument("--trees", nargs="+", default=["oak", "pine"]); p.add_argument("--density", type=float, default=6); p.add_argument("--bushes", type=float, default=.3); p.add_argument("--autumn", action="store_true")
        else:
            p.add_argument("--from", nargs="+", required=True); p.add_argument("--to", nargs="+", required=True); p.add_argument("--via", nargs=2, type=float, action="append"); p.add_argument("--width", type=float); p.add_argument("--straight", action="store_true")
            [p.add_argument(x, type=float) for x in ("--depth", "--pond")] if c in ("creek", "river") else p.add_argument("--material")
    a = ap.parse_args(); os.makedirs(STATE, exist_ok=True); reg = json.load(open(wm.REG, encoding="utf-8")); I = blender(dict(cmd="land_info", reg=reg)); I["reg"] = reg; I["old_roads"] = {n: r for n, r in reg.get("old_roads", {}).items() if n in I["names"]}; F = I["features"]; log = sorted(glob.glob(os.path.join(STATE, "land_*.json"))); name = getattr(a, "name", None)
    if a.cmd == "list":
        for n, d in F.items():
            print("%-16s %-7s %s" % (n, d["kind"], "%d trees and bushes" % len(d["trees"]) if "trees" in d else "%.1f m wide, %.0f m long, from %.0f %.0f to %.0f %.0f" % (d["width"], len(d["path"]) * lg.STEP, *d["path"][0], *d["path"][-1])))
        print("%d features." % len(F)); return
    if a.cmd in ("show", "remove") and name not in F:
        die("there is no landscape feature '%s'. There are: %s. Other things: build_kit.py remove" % (name, ", ".join(F) or "none"))
    try:
        if a.cmd == "map":
            return draw_map(I, lg.Land(lg.Terrain(I["terrain"]), F), F)
        if a.cmd == "show":
            return pictures(I, build(I, F)[1], F, name)
        G = dict(F); notes = []
        if a.cmd == "undo":
            if not log:
                die("there is nothing to undo")
            u = json.load(open(log[-1], encoding="utf-8"))
            if u["file"] != I["file"]:
                die("the last landscape change was made in another file: %s" % u["file"])
            if F == u["before"]:
                os.remove(log[-1]); print("The old version is already there (the file was probably reloaded)."); return
            if F != u["after"]:
                die("the landscape in the open file is not the one from the last change (the file was probably reloaded). Nothing was undone. Ask the user.")
            G = u["before"]
        elif a.cmd == "remove":
            del G[name]
        else:
            if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name == "road":
                die("a name has small letters, numbers and _ only, for example mill_creek. `road` is reserved.")
            if name in reg["things"] or name in I["fronts"] or (name in I["names"] and not I["names"][name]) or name.startswith("bridge_"):
                die("the name '%s' is used already. Choose another name." % name)
            G.pop(name, None); land = lg.Land(lg.Terrain(I["terrain"]), G); d, notes = (make_forest if a.cmd == "forest" else make_way)(I, a, land, F.get(name)); G[name] = d
            for n, f in list(G.items()) if "path" in d else ():       # trees make room
                if f["kind"] == "forest":
                    Q = np.array(d["path"]); w = lg.half_width(d, Q) + (1.0 if "bank" in d else .9); keep = [t for t in f["trees"] if (np.hypot(*(Q - t[:2]).T) > w * (1 if t[2] not in ("bush", "rock") else .8)).all()]
                    if len(keep) < len(f["trees"]):
                        notes = notes + ["Removed %d trees and bushes of '%s' that stood in the way. `undo` brings them back." % (len(f["trees"]) - len(keep), n)]; G[n] = dict(f, trees=keep)
                    if not keep:
                        del G[n]
        G = json.loads(json.dumps(G)); q, land, bridges = build(I, G)
        if name in G:
            notes = checks(I, land, G, name, bridges) + notes
    except (lg.LandError, kit_geo.KitError) as e:
        die("Nothing was changed. %s" % e)
    if getattr(a, "dry", False):
        print("\n".join(notes)); print("DRY RUN: nothing was changed."); return
    r = blender(dict(q, reg=reg))
    if a.cmd == "undo":
        os.remove(log[-1]); print("Undone. %d landscape features are left." % len(G)); return
    k = int(os.path.basename(log[-1])[5:-5]) + 1 if log else 1
    with open(os.path.join(STATE, "land_%05d.json" % k), "w", encoding="utf-8") as f:
        json.dump(dict(file=I["file"], before=F, after=G), f)
    for old in log[:-29]:
        os.remove(old)
    print("Removed %s." % name if a.cmd == "remove" else "%s: %s %s." % (name, a.cmd, "replaced" if name in F else "made") + (" %.0f m long, %.1f m wide." % (len(G[name]["path"]) * lg.STEP, G[name]["width"]) if "path" in G[name] else "")); notes and print("\n".join(notes))
    if name in G and not a.no_pictures:
        pictures(I, land, G, name)
    print("The .blend is NOT saved. Show the picture to the user. Save only after they agree. To take it back: python landscape.py undo")


if __name__ == "__main__":
    main()
