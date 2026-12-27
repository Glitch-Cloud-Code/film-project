# Runs inside Blender. Sent there by world_move.py; do not run it directly.
import bpy, json, math, os, traceback
from mathutils import Matrix, Vector, geometry
from mathutils.bvhtree import BVHTree

COMPASS = {"east": 0, "north": 90, "west": 180, "south": 270}
FLOOR_ABOVE, SINK, CLEAR, MAX_SLOPE = 0.05, 0.03, 0.3, 1.5      # metres


class Stop(Exception):
    pass


def verts(o):
    return [o.matrix_world @ v.co for v in o.data.vertices] if o.type == "MESH" else [o.matrix_world.translation.copy()]


def hull(points):
    p = [Vector((v[0], v[1])) for v in points]
    if len(p) < 3:
        c = p[0]; return [c + Vector(d) for d in ((-.05, -.05), (.05, -.05), (.05, .05), (-.05, .05))]
    h = [p[i] for i in geometry.convex_hull_2d(p)]
    if len(h) < 3:
        return hull([h[0] if h else p[0]])
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(h, h[1:] + h[:1]))
    return h if area > 0 else h[::-1]                            # counter-clockwise


def gap(A, B):
    """Distance along the best separating axis. Negative = overlap."""
    best = -1e9
    for P, Q in ((A, B), (B, A)):
        for a, b in zip(P, P[1:] + P[:1]):
            d = b - a
            if d.length < 1e-6:
                continue
            n = Vector((d.y, -d.x)) / d.length
            best = max(best, min(n.dot(q) for q in Q) - max(n.dot(p) for p in P))
    return best


def centre(h):
    return Vector(((min(p.x for p in h) + max(p.x for p in h)) / 2, (min(p.y for p in h) + max(p.y for p in h)) / 2))


def compass(v):
    return ("east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east")[round(math.degrees(math.atan2(v.y, v.x)) / 45) % 8]


class World:
    def __init__(self, reg):
        self.sc = bpy.context.scene; bpy.context.view_layer.update()
        self.O = self.sc.objects; self.reg = reg; self.things = reg["things"]
        t = self.O.get(reg["terrain"])
        if t is None:
            raise Stop("The open file has no object '%s'. Open the village file first. Open now: %s" % (reg["terrain"], bpy.data.filepath or "unsaved scene"))
        ev = t.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
        self.tv = [t.matrix_world @ v.co for v in me.vertices]
        me.calc_loop_triangles()                                  # the triangles Blender draws, not our own split
        self.bvh = BVHTree.FromPolygons(self.tv, [p.vertices[:] for p in me.loop_triangles]); ev.to_mesh_clear()
        self.roads = []; self.road_bvh = []
        for n in reg["roads"]:
            o = self.O.get(n)
            if o:
                v = verts(o); o.data.calc_loop_triangles(); self.road_bvh.append(BVHTree.FromPolygons(v, [p.vertices[:] for p in o.data.loop_triangles]))
                self.roads += [hull([v[i] for i in p.vertices]) for p in o.data.polygons if abs(p.normal.z) > .3]
        self.land = []; tx = bpy.data.texts.get("landscape_data")  # water, roads and trees made by landscape.py
        for n, d in (json.loads(tx.as_string())["features"] if tx else {}).items():
            if d["kind"] == "forest":
                for x, y, k, v, e, r in d["trees"]:
                    r = (.45 if k in ("bush", "rock") else 1.1) * e; self.land.append((n, [Vector(p) for p in ((x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r))]))
                continue
            P = [Vector(p) for p in d["path"][::6] + d["path"][-1:]]; w = d["width"] / 2 + d.get("bank", 0) * .6; road = "bank" not in d
            for a, b in zip(P, P[1:]):
                k = b - a
                if k.length > 1e-6:
                    k = Vector((-k.y, k.x)).normalized() * w; h = hull([a + k, a - k, b - k, b + k]); self.roads.append(h) if road else self.land.append((n, h))
            if d.get("pond"):
                r = d["pond"] + d["bank"] * .6; self.land.append((n, [P[-1] + Vector((math.cos(a * math.pi / 6), math.sin(a * math.pi / 6))) * r for a in range(12)]))
            o = self.O.get(n)
            if road and o:
                o.data.calc_loop_triangles(); self.road_bvh.append(BVHTree.FromPolygons(verts(o), [p.vertices[:] for p in o.data.loop_triangles]))
        self.owner = {n: k for k, t in self.things.items() for n in self.names(t)}

    def names(self, t):
        return t["body"] + [n for c in t.get("yard", {}).values() for n in c] + ([t["foundation"]] if t.get("foundation") else []) + t.get("below", [])

    def objs(self, names):
        return [self.O[n] for n in names if n in self.O]

    def ground(self, x, y, roads=False):
        ray = Vector((x, y, 1000)), Vector((0, 0, -1)); h = self.bvh.ray_cast(*ray)[0]
        if h is None:
            return None
        return max([h.z] + [q.z for q in (b.ray_cast(*ray)[0] for b in self.road_bvh if roads) if q])

    def ground_range(self, h, roads=False):
        """Terrain corners inside the footprint, plus its edges every 10 cm. roads: small items may stand on a road."""
        g = []
        for a, b in zip(h, h[1:] + h[:1]):
            n = max(1, int((b - a).length / .1))
            for i in range(n):
                q = a.lerp(b, i / n); g.append(self.ground(q.x, q.y, roads))
        if None in g:
            return None
        x0, x1 = min(p.x for p in h), max(p.x for p in h); y0, y1 = min(p.y for p in h), max(p.y for p in h)
        for v in self.tv:
            if x0 < v.x < x1 and y0 < v.y < y1 and all((b - a).cross(v.xy - a) > 0 for a, b in zip(h, h[1:] + h[:1])):
                g.append(v.z)
        return min(g), max(g)

    def shape(self, name):
        t = self.things[name]; obs = [o for o in self.objs(t["body"]) if o.type == "MESH"]
        if not obs:
            raise Stop("'%s' has no parts in this scene" % name)
        P = [v for o in obs for v in verts(o)]; base = min(p.z for p in P)
        low = hull([p for p in P if p.z < base + (1.0 if t["kind"] == "building" else .25)])
        return dict(base=base, top=max(p.z for p in P), low=low, full=hull(P), c=centre(low))

    def front(self, name, s):
        """Unit vector the front looks at, square to the walls. None if unknown."""
        t = self.things[name]; f = t.get("front")
        if not f:
            return None
        if isinstance(f, list):                                  # [part, angle from that part's rotation]
            a = self.O[f[0]].matrix_world.to_euler().z + math.radians(f[1]); return Vector((math.cos(a), math.sin(a)))
        if f not in self.O:
            return None
        v = verts(self.O[f]); d = sum((p.xy for p in v), Vector((0, 0))) / len(v) - s["c"]
        e = max(((b - a) for a, b in zip(s["low"], s["low"][1:] + s["low"][:1])), key=lambda q: q.length).normalized()
        return max((e, -e, Vector((-e.y, e.x)), Vector((e.y, -e.x))), key=lambda q: q.dot(d))

    def road_point(self, c):
        best = None
        for q in self.roads:
            for a, b in zip(q, q[1:] + q[:1]):
                p, k = geometry.intersect_point_line(c, a, b); p = a if k < 0 else b if k > 1 else p
                p = Vector(p[:2])
                if best is None or (p - c).length < (best - c).length:
                    best = p
        return best

    def angle_for(self, face, front, at):
        if face == "road":
            p = self.road_point(at); d = p - at
        elif face in COMPASS:
            a = math.radians(COMPASS[face]); d = Vector((math.cos(a), math.sin(a)))
        elif face in self.things:
            d = self.shape(face)["c"] - at
        else:
            raise Stop("--face must be road, north, south, east, west or the name of a thing")
        return math.atan2(front.cross(d), front.dot(d))

    # ---- obstacles
    def obstacles(self, name):
        mine = set(self.names(self.things[name])); out = []
        for k, t in self.things.items():
            if k == name:
                continue
            for obs in [[o] for o in self.objs(t["body"])] if t.get("loose") else [self.objs(t["body"])] + [self.objs(c) for c in t.get("yard", {}).values()]:
                P = [v for o in obs if o.type == "MESH" for v in verts(o)]
                if P:
                    out.append((k, hull(P), min(p.z for p in P), max(p.z for p in P)))
        out += [(n, h, -1e9, 1e9) for n, h in self.land]
        for n in self.reg["along_ground"]:
            if n in self.O and n not in mine:
                P = verts(self.O[n]); out.append((n, hull(P), min(p.z for p in P) - .5, max(p.z for p in P) + .5))
        return out

    def hits(self, obst, low, full, z0, z1):
        r = {}; x0, x1 = min(p.x for p in full) - CLEAR, max(p.x for p in full) + CLEAR; y0, y1 = min(p.y for p in full) - CLEAR, max(p.y for p in full) + CLEAR
        for k, h, a, b in obst:
            if b > z0 and a < z1 and any(p.x > x0 for p in h) and any(p.x < x1 for p in h) and any(p.y > y0 for p in h) and any(p.y < y1 for p in h):
                g = gap(full, h)
                if g < CLEAR:
                    r[k] = min(g, r.get(k, 9))
        if any(gap(low, q) < CLEAR for q in self.roads):
            r["road"] = -1
        return r


def spin(h, M):
    return [Vector((M @ Vector((p.x, p.y, 0)))[:2]) for p in h]


def plan(W, name, at, turn, face, s, front, obst):
    ang = math.radians(turn) if face is None else W.angle_for(face, front, at)
    c = s["c"]; M = Matrix.Translation((at.x, at.y, 0)) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((-c.x, -c.y, 0))
    low, full = spin(s["low"], M), spin(s["full"], M); g = W.ground_range(low)
    if g is None:
        return dict(M=M, bad="outside the terrain")
    building = W.things[name]["kind"] == "building"
    base = g[1] + W.things[name].get("floor_above", FLOOR_ABOVE) if building else g[0] - SINK
    p = dict(M=M, ang=ang, low=low, full=full, g=g, base=base, bad=None, hits={})
    if building and g[1] - g[0] > MAX_SLOPE:
        p["bad"] = "the ground there drops %.1f m under the building (limit %.1f)" % (g[1] - g[0], MAX_SLOPE)
    p["hits"] = W.hits(obst, low, full, base, base + s["top"] - s["base"])
    return p


def pose(o):
    r = {"QUATERNION": o.rotation_quaternion, "AXIS_ANGLE": o.rotation_axis_angle}.get(o.rotation_mode, o.rotation_euler)
    return [list(o.location), o.rotation_mode, list(r), list(o.scale)]


def set_pose(o, p):
    o.location = p[0]; o.rotation_mode = p[1]; o.scale = p[3]
    if p[1] == "QUATERNION":
        o.rotation_quaternion = p[2]
    elif p[1] == "AXIS_ANGLE":
        o.rotation_axis_angle = p[2]
    else:
        o.rotation_euler = p[2]


def same(a, b, tol=1e-4):
    return a[1] == b[1] and all(abs(x - y) <= tol for i in (0, 2, 3) for x, y in zip(a[i], b[i]))


def zspan(o):
    z = [v.z for v in verts(o)]; return min(z), max(z)


def fit_foundation(W, name, base, old_base, g):
    """Make the foundation reach from the floor to below the lowest ground."""
    t = W.things[name]; bottom = g[0] - .4; o = W.O.get(t.get("foundation") or "")
    if o:                                                        # already moved with the building
        z0, z1 = zspan(o); want = z1; k = (want - bottom) / (z1 - z0)
        o.scale.z *= k; bpy.context.view_layer.update(); o.location.z += want - zspan(o)[1]
        bpy.context.view_layer.update(); return None
    h = W.shape(name)["low"]; c = centre(h); n = len(h)
    out = [p + (p - c).normalized() * .12 for p in h]
    me = bpy.data.meshes.new(name + "_foundation")
    me.from_pydata([(p.x - c.x, p.y - c.y, z) for z in (bottom - base, 0) for p in out], [],
                   [list(range(n))[::-1], list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)])
    o = bpy.data.objects.new(name + "_foundation", me); o.location = (c.x, c.y, base)
    m = bpy.data.materials.get(W.reg.get("foundation_material", ""))
    if m:
        me.materials.append(m)
    W.objs(t["body"])[0].users_collection[0].objects.link(o); bpy.context.view_layer.update()
    return o.name


def float_check(W, name):
    """Biggest gap below, and deepest burial of the floor, for the body and every yard item."""
    t = W.things[name]; s = W.shape(name); f = W.O.get(t.get("foundation") or ""); r = []
    g = W.ground_range(s["low"])
    if g is None:
        return ["%s: OUTSIDE THE TERRAIN" % name]
    bottom = zspan(f)[0] if f else s["base"]; air = bottom - g[0]; mud = g[1] - s["base"]
    limit = .02 if t["kind"] == "building" else .06
    r.append("%s: %s, %s" % (name, "FLOATS %.2f m at the lowest side" % air if air > limit else "no gap under it",
                             "ground is %.2f m above the floor" % mud if mud > (.02 if t["kind"] == "building" else .5) else "floor is clear of the ground"))
    for k, names in t.get("yard", {}).items():
        P = [v for o in W.objs(names) for v in verts(o)]
        if P:
            z = min(p.z for p in P); g = W.ground_range(hull([p for p in P if p.z < z + .25]), True)
            if g is None or z - g[0] > .06:
                r.append("  %s: %s" % (k, "OUTSIDE THE TERRAIN" if g is None else "FLOATS %.2f m" % (z - g[0])))
    return r


def pictures(W, name, out):
    """Four ground-level sides (only this thing and the ground) and one overview, in a throwaway scene."""
    win = bpy.context.window; s = W.shape(name); t = W.things[name]; made = []; made_data = []
    try:
        for tag in ("side", "over"):
            sc = bpy.data.scenes.new("wm_tmp"); made.append(sc); r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"
            sc.cycles.samples = 8; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 2; sc.view_settings.view_transform = "Standard"
            w = bpy.data.worlds.new("wm_tmp"); w.use_nodes = True; made_data.append((bpy.data.worlds, w)); sc.world = w
            bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (.7, .8, .95, 1); bg.inputs[1].default_value = .7
            L = bpy.data.lights.new("wm_tmp", "SUN"); L.energy = 2.5; made_data.append((bpy.data.lights, L))
            lo = bpy.data.objects.new("wm_tmp", L); lo.rotation_euler = (.7, -.5, .3); sc.collection.objects.link(lo); made_data.append((bpy.data.objects, lo))
            cd = bpy.data.cameras.new("wm_tmp"); made_data.append((bpy.data.cameras, cd)); cam = bpy.data.objects.new("wm_tmp", cd)
            made_data.append((bpy.data.objects, cam)); sc.collection.objects.link(cam); sc.camera = cam; cd.clip_end = 500
            for o in (W.objs(W.names(t) + [W.reg["terrain"]] + W.reg["roads"]) if tag == "side" else
                      [o for o in W.O if o.type == "MESH"]):
                sc.collection.objects.link(o)
            size = max((a - b).length for a in s["full"] for b in s["full"]); tall = s["top"] - s["base"]; c = s["c"]
            f = W.front(name, s) or Vector((0, -1)); d0 = math.atan2(f.y, f.x)
            shots = [("front", 0), ("right", 90), ("back", 180), ("left", 270)] if tag == "side" else [("over", 35)]
            for nm, deg in shots:
                a = d0 + math.radians(deg); d = Vector((math.cos(a), math.sin(a)))
                if tag == "side":
                    r.resolution_x, r.resolution_y = 480, 330; cd.lens = 32; p = c + d * (size * .5 + max(size, tall, 1.5) * 1.05)
                    z = max(W.ground(p.x, p.y) or s["base"], s["base"] - .5) + .35 + .12 * tall; cam.location = (p.x, p.y, z); aim = Vector((c.x, c.y, s["base"] + tall * .3))
                else:
                    r.resolution_x, r.resolution_y = 960, 540; cd.lens = 35; p = c + d * (size * 1.6 + 10); cam.location = (p.x, p.y, s["base"] + size * .9 + 8); aim = Vector((c.x, c.y, s["base"]))
                cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
                r.filepath = out + "_" + nm + ".png"; bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        for sc in made:
            bpy.data.scenes.remove(sc)
        for col, d in reversed(made_data):                        # objects before their data
            col.remove(d)


def loose_inside(W, name, s):
    """Objects that nobody registered but that sit inside this thing."""
    known = set(W.owner) | set(W.reg["along_ground"]) | set(W.reg["roads"]) | set(W.reg["ignore"]) | {W.reg["terrain"]}; r = []
    for o in W.O:
        if o.name in known or o.type == "CAMERA" or "detail" in o:
            continue
        v = verts(o); c = sum(v, Vector((0, 0, 0))) / len(v)
        if s["base"] - .5 < c.z < s["top"] + .5 and gap(hull([c]), s["full"]) < 0:
            r.append(o.name)
    return r


def cmd_list(W, q):
    r = []
    for k, t in W.things.items():
        if q.get("filter") and q["filter"] not in k:
            continue
        try:
            s = W.shape(k); f = W.front(k, s)
            r.append("%-14s %-8s at %6.1f %6.1f  faces %-10s %d parts%s" % (k, t["kind"], *s["c"], compass(f) if f else "?", len(W.objs(W.names(t))),
                     "  + yard: " + ", ".join(t["yard"]) if t.get("yard") else ""))
        except Stop as e:
            r.append("%-14s %s" % (k, e))
    return dict(lines=r)


def cmd_show(W, q):
    n = q["name"]; s = W.shape(n); t = W.things[n]; f = W.front(n, s); gone = [x for x in W.names(t) if x not in W.O]
    L = ["%s: centre %.1f %.1f, footprint %.1f x %.1f m, faces %s, %d parts" % (n, *s["c"], max(p.x for p in s["low"]) - min(p.x for p in s["low"]),
         max(p.y for p in s["low"]) - min(p.y for p in s["low"]), compass(f) if f else "? (set it with `front`)", len(W.objs(W.names(t))))] + float_check(W, n)
    if gone:
        L.append("Registered but not in the scene: " + ", ".join(gone))
    lo = loose_inside(W, n, s)
    if lo:
        L.append("Inside it but NOT registered (would stay behind): " + ", ".join(lo))
    h = W.hits(W.obstacles(n), s["low"], s["full"], s["base"], s["top"]); touch = [k for k, g in h.items() if g < 0]
    if touch:
        L.append("Overlaps now with: " + ", ".join(touch))
    return dict(lines=L)


def cmd_pics(W, q):
    pictures(W, q["name"], q["out"]); return dict(lines=[])


def cmd_move(W, q):
    n = q["name"]; t = W.things[n]; L = []
    if t["kind"] == "fixed":
        raise Stop("'%s' follows the ground (field, path or water). This tool cannot move it. Ask the user." % n)
    s = W.shape(n); f = W.front(n, s)
    if q["face"] and f is None:
        raise Stop("I do not know which side of '%s' is the front. Set it first: front %s south" % (n, n))
    lo = [x for x in loose_inside(W, n, s) if x not in q["leave"]]
    if lo:
        raise Stop("These objects are inside '%s' but are not registered, so they would stay behind: %s\nAdd them: add %s %s\nOr leave them on purpose: --leave %s" % (n, ", ".join(lo), n, " ".join(lo), " ".join(lo)))
    at = Vector(q["to"]) if q["to"] else s["c"] + Vector(q["by"] or (0, 0)); moving = q["mode"] == "move"; obst = W.obstacles(n)
    now = W.hits(obst, s["low"], s["full"], s["base"], s["top"]); own = {k for k in now if k in W.reg["along_ground"] or W.things.get(k, {}).get("loose")}
    obst = [o for o in obst if o[0] not in own]
    p = plan(W, n, at, q["turn"], q["face"], s, f, obst); allow = set(q["allow"])
    wrong = lambda p: p["bad"] or (moving and [k for k in p["hits"] if k not in allow])
    if p["bad"] and not moving and "drops" in p["bad"]:
        L.append("WARNING: " + p["bad"] + ". The foundation is tall. A flatter place is better."); p["bad"] = None
    if wrong(p):
        why = p["bad"] or "it would overlap or touch: " + ", ".join(k for k in p["hits"] if k not in allow); free = None
        for r in range(1, 21):                                    # nearest free place
            for i in range(r * 6):
                a = 2 * math.pi * i / (r * 6); c = at + Vector((math.cos(a), math.sin(a))) * r
                if free is None and not wrong(plan(W, n, c, q["turn"], q["face"], s, f, obst)):
                    free = c
            if free:
                break
        raise Stop("Nothing was moved. At %.1f %.1f %s.\n%s" % (*at, why, "Nearest free place: --to %.1f %.1f" % tuple(free) if free else "No free place within 20 m."))
    dz = p["base"] - s["base"]; M = Matrix.Translation((0, 0, dz)) @ p["M"]
    L.append("%s: from %.1f %.1f to %.1f %.1f, turned %.0f deg, height changed %+.2f m" % (n, *s["c"], *at, math.degrees(p["ang"]), dz))
    jobs = [(W.objs(t["body"] + ([t["foundation"]] if t.get("foundation") else []) + t.get("below", [])), M)]
    for k, names in t.get("yard", {}).items():                    # loose items follow, each on its own ground
        obs = W.objs(names); P = [v for o in obs for v in verts(o)]
        if P:
            z = min(v.z for v in P); g = W.ground_range(spin(hull([v for v in P if v.z < z + .25]), p["M"]), True)
            if g is None:
                raise Stop("Nothing was moved. '%s' in the yard would be outside the terrain." % k)
            jobs.append((obs, Matrix.Translation((0, 0, g[0] - .02 - z)) @ p["M"]))
    if q["dry"]:
        return dict(lines=L + ["DRY RUN: nothing was changed. Ground under it: %.2f to %.2f m." % p["g"]])
    before = {o.name: pose(o) for o in bpy.data.objects}; want = {}; new = None
    try:
        for obs, m in jobs:
            inside = set(obs)
            for o in obs:
                want[o.name] = m @ o.matrix_world
            for o in obs:
                if o.parent not in inside:
                    o.matrix_world = want[o.name]
        bpy.context.view_layer.update()
        for k, w in want.items():
            if max(abs(a - b) for x, y in zip(W.O[k].matrix_world, w) for a, b in zip(x, y)) > 2e-3:
                raise Stop("part '%s' did not land where it should" % k)
        if t["kind"] == "building":
            new = fit_foundation(W, n, p["base"], s["base"], p["g"])
            if new:
                t["foundation"] = new; W.owner[new] = n
        stray = [k for k, v in before.items() if k not in want and not same(v, pose(bpy.data.objects[k]), 0)]
        if stray:
            raise Stop("other objects moved too: " + ", ".join(stray[:8]))
    except Exception as e:                                        # put everything back
        for k, v in before.items():
            set_pose(bpy.data.objects[k], v)
        if new:
            o = bpy.data.objects[new]; me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
        bpy.context.view_layer.update(); raise Stop("Nothing was moved: %s" % e)
    L += float_check(W, n)
    f2 = W.front(n, W.shape(n)); s2 = W.shape(n)
    if t.get("below"):
        L.append("NOTE: the steps moved too, but keep their old height. Refit them: python build_kit.py build %s" % n)
    elif f2 and t["kind"] == "building":
        e = s2["c"] + f2 * (max(f2.dot(v - s2["c"]) for v in s2["low"]) + .4); g = W.ground(*e)
        if g is not None and p["base"] - g > .35:
            L.append("NOTE: the front floor is %.2f m above the ground. Steps are needed there." % (p["base"] - g))
    if moving:
        near = [x for x in W.reg["along_ground"] if x in W.O and gap(hull(verts(W.O[x])), s["full"]) < 1.0]
        if near:
            L.append("NOTE: these were next to the old place and did NOT move: " + ", ".join(near[:12]) + (" and %d more" % (len(near) - 12) if len(near) > 12 else ""))
    still = [k for k, g in p["hits"].items() if g < 0]
    if still:
        L.append("NOTE: overlaps with: " + ", ".join(still))
    L.append("Changed %d objects%s. All %d other objects are unchanged." % (len(want), " and made " + new if new else "", len(before) - len(want)))
    ch = list(want)
    return dict(lines=L, new=new, undo=dict(file=bpy.data.filepath, name=n, new=new,
                before={k: before[k] for k in ch}, after={k: pose(bpy.data.objects[k]) for k in ch}))


def cmd_undo(W, q):
    u = q["undo"]; O = bpy.data.objects
    if u["file"] != bpy.data.filepath:
        raise Stop("The last move was made in another file: %s" % u["file"])
    gone = [k for k in u["before"] if k not in O]
    if all(k in O and same(pose(O[k]), v) for k, v in u["before"].items()) and not (u["new"] and u["new"] in O):
        return dict(lines=["'%s' is already at its old place (the file was probably reloaded)." % u["name"]], done=True)
    edited = [k for k, v in u["after"].items() if k in O and not same(pose(O[k]), v)]
    if (gone or edited) and not q["force"]:
        raise Stop("Someone changed these after the move: %s. Ask the user. `undo --force` puts them back anyway." % ", ".join((gone + edited)[:10]))
    for k, v in u["before"].items():
        if k in O:
            set_pose(O[k], v)
    if u["new"] and u["new"] in O:
        me = O[u["new"]].data; O.remove(O[u["new"]])
        if not me.users:
            bpy.data.meshes.remove(me)
    bpy.context.view_layer.update()
    return dict(lines=["Undone: %s is back, %d objects restored." % (u["name"], len(u["before"]))], done=True)


def cmd_front(W, q):
    n = q["name"]; a = COMPASS.get(q["side"])
    if a is None:
        raise Stop("side must be north, south, east or west")
    s = W.shape(n); d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a))))
    e = max(((b - a) for a, b in zip(s["low"], s["low"][1:] + s["low"][:1])), key=lambda v: v.length).normalized()
    v = max((e, -e, Vector((-e.y, e.x)), Vector((e.y, -e.x))), key=lambda x: x.dot(d)); o = W.objs(W.things[n]["body"])[0]
    return dict(lines=["The front of %s is now its %s side." % (n, compass(v))], front=[o.name, round(math.degrees(math.atan2(v.y, v.x) - o.matrix_world.to_euler().z), 3)])


def cmd_check(W, q):
    miss = [x for x in q["objects"] if x not in W.O]
    if miss:
        raise Stop("not in the scene: " + ", ".join(miss))
    return dict(lines=[])


def world_move(q):
    try:
        r = dict(ok=True, **globals()["cmd_" + q["cmd"]](World(q["reg"]), q))
        if not q.get("dry") and q["cmd"] in ("move", "undo", "kit", "kit_add", "kit_remove", "kit_undo", "land_apply"):
            try:                                                  # marks the file as changed, so Blender asks before closing
                bpy.ops.ed.undo_push(message="world tool: " + q["cmd"])
            except RuntimeError:
                pass
    except Stop as e:
        r = dict(ok=False, lines=[str(e)])
    except Exception:
        r = dict(ok=False, lines=["Internal error:\n" + traceback.format_exc()])
    print("@@WM@@" + json.dumps(r) + "@@END@@")
