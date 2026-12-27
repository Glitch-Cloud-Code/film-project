"""Places finished props (prop_kit, tripio) in the open world. Guide: PROPS.md

    python props.py models [text]                       props that can be placed
    python props.py add tool_axe --at 12 -8 [--turn 30] [--lie] [--on-ground]
    python props.py add fruit_apple --at 12 -8 --count 6 --spread 0.25
    python props.py show 12 -8 [--wide 3]               pictures of a place
    python props.py wall prop_furn_broom_1 ...          lean or stand them against the nearest wall
    python props.py list | remove NAME ...
    python props.py resize                              placed props get their real size again
    python props.py snapshot                            a copy of the open file, as a safety net

Things land on the highest surface under 1.5 m, for example a stall table. It never saves the open .blend.
"""
import argparse, json, math, os, random

import build_kit
import world_move as wm

HERE = os.path.dirname(os.path.abspath(__file__)); FILES = ("world_move_bl.py", "build_kit_bl.py", "char_bl.py", "props_bl.py"); die = wm.die

# Heights in metres for models whose file is not in real size.
REAL = dict(barrel=.95, barrel_detail=.95, crate=.65, crate_detail=.65, sack=.7, pot=.4, tankard=.16, tankard_detail=.16, candle_lantern=.35, oil_lantern=.35, oil_lantern_detail=.35, chair=.95, fruit_banana=.18, fruit_cherry=.08,
            furn_bed=.9, furn_bucket=.32, furn_cauldron=.38, furn_chair=.95, furn_stool=.45, furn_table=.78, furn_wardrobe=1.9, furn_shelf=1.2, furn_broom=1.3, furn_rug=.03, furn_bowl=.09,
            cloth_tunic=.3, cloth_robe=.45, cloth_dress=.45, cloth_cloak=.4, cloth_boot=.28, cloth_hat=.13, cloth_glove=.22, cloth_mitten=.2,
            tool_shovel=1.2, tool_handsaw=.5, crop_wildflowers=.35, crop_bush=.6, crop_fern=.4, crop_herb_plant=.25, crop_reeds=1.4, crop_wheat_sheaf=.9, crop_wheat_stalk=.9, veg_pumpkin=.3, veg_cabbage=.17, veg_leek=.35,
            wpn_spear=2.0, wpn_staff=1.6, wpn_battleaxe=.9, wpn_bow=1.3, wpn_mace=.7, wpn_arrows=.75, wpn_helm_med=.28)


def real(k, v):
    """Factor from the file's size to the real size."""
    return REAL[k] / (v["max"][2] - v["min"][2]) if k in REAL else 1.0


def blender(q):
    r = wm.blender(dict(q, reg=json.load(open(wm.REG, encoding="utf-8"))), FILES)
    if not r["ok"]:
        die("Nothing was changed. " + "\n".join(r["lines"]))
    return r


def picture(x, y, wide, scene, top=1.5):
    import cv2
    import numpy as np
    out = os.path.join(wm.STATE, "propshot").replace("\\", "/"); blender(dict(cmd="prop_picture", at=[x, y], wide=wide, top=top, out=out, scene=scene)); I = [cv2.imread("%s_%d.png" % (out, i)) for i in (0, 1)]; [os.remove("%s_%d.png" % (out, i)) for i in (0, 1)]; p = os.path.join(wm.STATE, "props_view.png"); cv2.imwrite(p, np.hstack(I)); print("LOOK AT THIS IMAGE NOW: " + p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("models"); p.add_argument("text", nargs="?", default="")
    p = sub.add_parser("add"); p.add_argument("model"); p.add_argument("--at", nargs=2, type=float, required=True, metavar=("X", "Y")); p.add_argument("--turn", type=float); p.add_argument("--count", type=int, default=1); p.add_argument("--spread", type=float, default=.3); p.add_argument("--lie", action="store_true", help="on its back, for tools and weapons"); p.add_argument("--size", type=float, help="height in metres"); p.add_argument("--on-ground", action="store_true"); p.add_argument("--scene"); p.add_argument("--no-pictures", action="store_true")
    p = sub.add_parser("show"); p.add_argument("x", type=float); p.add_argument("y", type=float); p.add_argument("--wide", type=float, default=3); p.add_argument("--scene")
    p = sub.add_parser("list"); p.add_argument("--scene"); p = sub.add_parser("wall", help="lean or stand placed props against the nearest wall"); p.add_argument("names", nargs="+"); p.add_argument("--scene"); p = sub.add_parser("remove"); p.add_argument("names", nargs="+"); p.add_argument("--scene"); p = sub.add_parser("resize", help="give all placed props their real size again"); p.add_argument("--scene"); p = sub.add_parser("snapshot"); p.add_argument("name", nargs="?", default="village_rebuild")
    a = ap.parse_args(); os.makedirs(wm.STATE, exist_ok=True); sc = getattr(a, "scene", None)
    if a.cmd in ("models", "add", "resize"):
        M = build_kit.models()
    if a.cmd == "models":
        for k, v in sorted(M.items()):
            if a.text in k:
                print("%-24s %.2f x %.2f x %.2f m" % (k, *((v["max"][i] - v["min"][i]) * real(k, v) for i in range(3))))
    elif a.cmd == "add":
        if a.model not in M:
            near = [k for k in M if a.model.split("_")[-1] in k or k.split("_")[-1] in a.model]; die("there is no finished model '%s'. %s Make it with ai_assets/prop_kit.py, see ai_assets/PROP_KIT.md" % (a.model, "Similar: %s." % ", ".join(near) if near else ""))
        if not 1 <= a.count <= 60:
            die("--count goes from 1 to 60")
        v = M[a.model]; D = [v["max"][i] - v["min"][i] for i in range(3)]; s = a.size / D[2] if a.size else real(a.model, v)
        if max(D) * s > 6:
            die("that would be %.1f m big. Give a --size in metres." % (max(D) * s))
        rng = random.Random("%s %s" % (a.model, a.at)); r = max(D[0], D[2] if a.lie else D[1]) * s * .5; P = []; k = 0
        want = 1 if a.count == 1 else a.count * 3
        while len(P) < want and k < 4000:
            q = (a.at[0], a.at[1]) if a.count == 1 else (a.at[0] + math.sqrt(rng.random()) * a.spread * math.cos(t := rng.uniform(0, 6.283)), a.at[1] + math.sqrt(rng.random()) * a.spread * math.sin(t)); k += 1
            if all(math.dist(q, o) > r * 1.7 for o in P):
                P.append(q)
        if len(P) < a.count:
            die("only %d of %d fit in there. Use a bigger --spread or a smaller --count." % (len(P), a.count))
        R = blender(dict(cmd="prop_add", scene=sc, at=a.at, count=a.count, items=[dict(model=a.model, file=v["file"], x=x, y=y, turn=a.turn if a.turn is not None and a.count == 1 else (a.turn or 0) + (rng.uniform(0, 360) if a.count > 1 else 0), lie=90 if a.lie else 0, scale=s, top=.05 if a.on_ground else 1.5) for x, y in P])); print("\n".join(R["lines"]))
        if not a.no_pictures:
            picture(a.at[0], a.at[1], max(1.5, a.spread * 3, max(D) * s * 3), sc)
        print("The .blend is NOT saved. To take it back: python props.py remove " + " ".join(R["made"]))
    elif a.cmd == "resize":
        print("\n".join(blender(dict(cmd="prop_resize", scene=sc, scale={k: real(k, v) for k, v in M.items()}))["lines"]))
    elif a.cmd == "wall":
        print("\n".join(blender(dict(cmd="prop_wall", names=a.names, scene=sc))["lines"])); print("Look at them with: python props.py show X Y")
    elif a.cmd == "show":
        picture(a.x, a.y, a.wide, sc)
    elif a.cmd == "list":
        print("\n".join(blender(dict(cmd="prop_list", scene=sc))["lines"]))
    elif a.cmd == "remove":
        print("\n".join(blender(dict(cmd="prop_remove", names=a.names, scene=sc))["lines"]))
    elif a.cmd == "snapshot":
        print("\n".join(blender(dict(cmd="prop_snapshot", path=os.path.join(HERE, "village", os.path.basename(a.name) + "_backup.blend").replace("\\", "/")))["lines"]))


if __name__ == "__main__":
    main()
