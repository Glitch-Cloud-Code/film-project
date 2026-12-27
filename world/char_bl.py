# Runs inside Blender after world_move_bl.py. Sent there by character.py and dungeon.py; do not run it directly.
import heapq, time


def char_scene(q):
    if q.get("scene"):
        sc = bpy.data.scenes.get(q["scene"])
        if sc is None:
            raise Stop("There is no scene '%s'. Scenes: %s" % (q["scene"], ", ".join(s.name for s in bpy.data.scenes)))
        return sc
    return bpy.context.scene


def char_all():
    return {o.name: json.loads(o["character"]) for o in bpy.data.objects if o.type == "ARMATURE" and "character" in o}


def char_material(glow):
    n = "character_glow" if glow else "character"; m = bpy.data.materials.get(n)
    if m:
        return m
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"); a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = "Col"; nt.links.new(a.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .9
    if glow:
        nt.links.new(a.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 2.0
    return m


def char_mesh(name, V, F, C):
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); lin = {}
    for c in set(C):
        h = c[-6:]; lin[c] = [((int(h[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 if int(h[i:i + 2], 16) > 10 else int(h[i:i + 2], 16) / 255 / 12.92 for i in (0, 2, 4)] + [1.0]
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER"); col.data.foreach_set("color", [x for f, c in zip(F, C) for _ in f for x in lin[c]]); me.materials.append(char_material(False)); me.materials.append(char_material(True)); me.polygons.foreach_set("material_index", [int(c.startswith("glow:")) for c in C]); me.update(); return me


# ---------------------------------------------------------------- the way
class Walker:
    """Finds a way on the real surfaces of the scene: ground, roads, bridges, floors, stairs."""
    def __init__(self, sc, radius, height, roads=(), area=None):
        self.sc = sc; sc.view_layers[0].update(); self.dep = sc.view_layers[0].depsgraph; self.dep.update(); self.r = radius * .9 + .04; self.h = height; self.step = max(.32, .2 * height); self.g = min(.5, max(.25, radius * .8)); self.memo = {}; self.roads = set(roads); self.block = {}; self.water = {}; self.avoid = []
        if area:
            self.load(area)

    def load(self, area):
        """One search tree of everything near the way. Much faster than asking Blender object by object."""
        import numpy as np
        x0, y0, x1, y1 = area; V, F, self.own, n = [], [], [], 0
        for o in self.sc.objects:
            if o.type != "MESH" or "character" in o or "char_part" in o or "detail" in o or o.hide_viewport or not o.visible_get(view_layer=self.sc.view_layers[0]):
                continue
            B = [o.matrix_world @ Vector(c) for c in o.bound_box]
            if max(b.x for b in B) < x0 or min(b.x for b in B) > x1 or max(b.y for b in B) < y0 or min(b.y for b in B) > y1:
                continue
            e = o.evaluated_get(self.dep) if o.modifiers else o; me = e.to_mesh() if o.modifiers else o.data; me.calc_loop_triangles(); k = len(me.vertices); t = len(me.loop_triangles)
            if t:
                c = np.empty(k * 3, "f"); me.vertices.foreach_get("co", c); M = np.array(o.matrix_world); P = c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; T = np.empty(t * 3, "i"); me.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3); q = np.empty(t, "i"); me.loop_triangles.foreach_get("polygon_index", q); keep = (P[T, 0].max(1) > x0) & (P[T, 0].min(1) < x1) & (P[T, 1].max(1) > y0) & (P[T, 1].min(1) < y1); V.append(P); F.append(T[keep] + n); self.own += [(o, a) for a in q[keep].tolist()]; n += k
            if o.modifiers:
                e.to_mesh_clear()
        if not F:
            raise Stop("There is nothing to stand on there.")
        self.tree = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist(), all_triangles=True)

    def ray(self, o, d, dist):
        p, n, i, _ = self.tree.ray_cast(Vector(o), d, dist)
        if p is None:
            return None
        ob, f = self.own[i]; return p, (n if n.dot(d) < 0 or d.z == 0 else n), f, ob

    def wet(self, ob, i):
        k = (ob.name, i)
        if k not in self.water:
            me = ob.data; m = me.materials[me.polygons[i].material_index] if ob.type == "MESH" and i < len(me.polygons) and len(me.materials) else None; n = (m.name if m else "") + " " + ob.name; self.water[k] = any(w in n.lower() for w in ("water", "stream", "pond", "lava", "slime"))
        return self.water[k]

    def floor(self, x, y, z):
        """Surface to stand on near height z: (height, cost), or None."""
        h = self.ray((x, y, z + self.step), Vector((0, 0, -1)), 2 * self.step + .15)
        if not h or h[1].z < .6 or self.wet(h[3], h[2]):
            if h:
                self.block[h[3].name] = self.block.get(h[3].name, 0) + 1
            return None
        n = h[3].name.lower(); return h[0].z, 1.0 if h[3].name in self.roads or n.startswith(("road", "path", "lane", "bridge")) or n.endswith("_floor") else 1.25

    def fits(self, x, y, z):
        k = (round(x / .05), round(y / .05), round(z / .2))
        if k not in self.memo:
            ok = True
            for dz in (self.step + .06, self.h * .5, self.h * .88):
                for i in range(8):
                    a = i * math.pi / 4; h = self.ray((x, y, z + dz), Vector((math.cos(a), math.sin(a), 0)), self.r)
                    if h:
                        ok = False; self.block[h[3].name] = self.block.get(h[3].name, 0) + 1; break
                if not ok:
                    break
            if ok:
                h = self.ray((x, y, z + self.step), Vector((0, 0, 1)), self.h - self.step + .05); ok = h is None
            self.memo[k] = ok
        return self.memo[k]

    def go(self, a, x, y):
        """One small step from a = (x, y, z) to x, y. Gives (height, cost) or None."""
        for ax, ay, az, ar in self.avoid:                         # people who stand there; one may walk away from them
            d = math.dist((x, y), (ax, ay))
            if d < ar + self.r + .1 and abs(az - a[2]) < 1.5 and d < math.dist(a[:2], (ax, ay)):
                return None
        f = self.floor(x, y, a[2])
        if f is None or not self.fits(x, y, f[0]):
            return None
        d = Vector((x - a[0], y - a[1], 0)); L = d.length
        if L > 1e-6:
            d /= L
            for dz in (self.step + .06, self.h * .5):
                h = self.ray((a[0], a[1], max(a[2], f[0]) + dz), d, L + self.r * .6)
                if h:
                    self.block[h[3].name] = self.block.get(h[3].name, 0) + 1; return None
        return f

    def places(self, x, y):
        """All heights where one can stand at x, y, from low to high."""
        out = []; o = Vector((x, y, 1000)); d = Vector((0, 0, -1))
        for _ in range(60):
            h = self.ray(o, d, 2000)
            if not h:
                break
            if h[1].z > .6 and not self.wet(h[3], h[2]) and self.fits(x, y, h[0].z):
                out.append(h[0].z)
            if self.wet(h[3], h[2]):
                break
            o = h[0] - Vector((0, 0, .002))
        return out[::-1]

    def ground(self, x, y):
        te = self.sc.objects.get("terrain")
        if te is None or "dungeon" in self.sc:
            return None
        m = te.matrix_world.inverted(); ok, p, _n, _i = te.ray_cast(m @ Vector((x, y, 200)), (m.to_3x3() @ Vector((0, 0, -1))).normalized()); return (te.matrix_world @ p).z if ok else None

    def stand(self, x, y, z=None, near=1.6, what="there"):
        """The place at x, y or the nearest free one."""
        for r in [0] + [i * .25 for i in range(1, int(near / .25) + 1)]:
            for i in range(max(1, int(r * 20))):
                a = 2 * math.pi * i / max(1, int(r * 20)); X, Y = x + r * math.cos(a), y + r * math.sin(a); P = self.places(X, Y)
                if z is None and P:                               # never a roof: a place without a height is near the ground
                    G = self.ground(X, Y); P = [v for v in P if G is None or v < G + 2.6]
                if P:
                    p = P[0] if z is None else min(P, key=lambda v: abs(v - z))
                    if z is None or abs(p - z) < 4:
                        return X, Y, p
        B = sorted(self.block, key=self.block.get, reverse=True)[:3]; raise Stop("Nobody can stand at %.1f %.1f (%s)%s" % (x, y, what, ". In the way: " + ", ".join(B) if B else ": there is no ground."))

    def line(self, a, b, step=.2):
        """Straight walk: (points, cost) or None."""
        n = max(1, int(math.dist(a[:2], b[:2]) / step + .5)); P = [a]; c = 0
        for i in range(1, n + 1):
            x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n; f = self.go(P[-1], x, y)
            if f is None:
                return None
            c += f[1] * math.dist(a[:2], b[:2]) / n; P.append((x, y, f[0]))
        return (P, c) if abs(P[-1][2] - b[2]) < self.step + .1 else None

    def way(self, a, b, straight=False, limit=45):
        q = self.line(a, b)
        if q and (straight or q[1] < math.dist(a[:2], b[:2]) * 1.02 or math.dist(a[:2], b[:2]) < 3):
            return q[0]
        if straight:
            raise Stop("The straight way from %.1f %.1f to %.1f %.1f is blocked by: %s" % (*a[:2], *b[:2], ", ".join(sorted(self.block, key=self.block.get, reverse=True)[:3]) or "a step that is too high"))
        g = self.g; t0 = time.time(); key = lambda p: (round((p[0] - a[0]) / g), round((p[1] - a[1]) / g), round(p[2] / 1.2)); best = {key(a): 0.0}; back = {}; heap = [(math.dist(a, b), 0, 0.0, a)]; n = 0; close = (math.dist(a, b), a); end = None; done = set()
        while heap:
            _, _, c, p = heapq.heappop(heap); k = key(p)
            if k in done:
                continue
            done.add(k); d = math.dist(p, b)
            if d < close[0]:
                close = (d, p)
            if math.dist(p[:2], b[:2]) < g * 1.5 and abs(p[2] - b[2]) < self.step * 1.5 and self.line(p, b, .1):
                end = p; break
            if time.time() - t0 > limit:
                break
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    if not (i or j):
                        continue
                    x, y = a[0] + (k[0] + i) * g, a[1] + (k[1] + j) * g; f = self.go(p, x, y)
                    if f is None:
                        continue
                    q = (x, y, f[0]); kq = key(q); cq = c + math.hypot(i, j) * g * f[1] + abs(f[0] - p[2]) * .5
                    if cq < best.get(kq, 1e9) - 1e-6:
                        best[kq] = cq; back[q] = p; n += 1; heapq.heappush(heap, (cq + math.dist(q[:2], b[:2]) * 1.02, n, cq, q))
        if end is None:
            B = sorted(self.block, key=self.block.get, reverse=True)[:4]; raise Stop("There is no way from %.1f %.1f to %.1f %.1f%s. The nearest point one can reach is %.1f %.1f%s." % (*a[:2], *b[:2], " (the search took too long, set a waypoint between them)" if heap else "", *close[1][:2], ". In the way: " + ", ".join(B) if B else ""))
        P = [end]
        while P[-1] in back:
            P.append(back[P[-1]])
        P = P[::-1] + [b]; out = [P[0]]; i = 0                    # straighten where that is not longer
        while i < len(P) - 1:
            for j in (min(len(P) - 1, i + k) for k in (60, 30, 16, 8, 4, 2, 1)):
                if j <= i:
                    continue
                q = self.line(P[i], P[j]) if j > i + 1 else ([P[i], P[j]], 0)
                if q and (j == i + 1 or q[1] <= best.get(key(P[j]), 1e9) - best.get(key(P[i]), 0) + .05):
                    out += q[0][1:]; i = j; break
        return out

    def smooth(self, P):
        """Round corners and take the heights again."""
        P = [p for i, p in enumerate(P) if i == 0 or math.dist(p[:2], P[i - 1][:2]) > 1e-3]
        for _ in range(3):
            P = P[:1] + [tuple(P[i][k] * .5 + (P[i - 1][k] + P[i + 1][k]) * .25 for k in range(3)) for i in range(1, len(P) - 1)] + P[-1:]
        S = [0.0]
        for u, v in zip(P, P[1:]):
            S.append(S[-1] + math.dist(u[:2], v[:2]))
        n = max(1, round(S[-1] / .2)); out = []; j = 0
        for i in range(n + 1):
            s = S[-1] * i / n
            while j < len(S) - 2 and S[j + 1] < s:
                j += 1
            k = (s - S[j]) / max(1e-9, S[j + 1] - S[j]); x, y, z = [P[j][m] + (P[j + 1][m] - P[j][m]) * k for m in range(3)]; f = self.floor(x, y, z); out.append([x, y, f[0] if f else z])
        Z = [p[2] for p in out]
        for i in range(1, len(out) - 1):
            out[i][2] = (Z[i - 1] + 2 * Z[i] + Z[i + 1]) / 4
        return [[round(c, 3) for c in p] for p in out]


def char_target(q, sc, t, here, chars):
    """A word or numbers -> (x, y, height or None, name, front point?)."""
    if isinstance(t, list):
        return (t[0], t[1], t[2] if len(t) > 2 else here[2] if here else None)
    o = sc.objects.get(t) or next((x for x in sc.objects if x.get("place") == t), None) or sc.objects.get("wp_" + t)
    if t in chars and o:
        p = chars[t].get("end") or chars[t]["at"]; d = Vector((here[0] - p[0], here[1] - p[1])) if here else Vector((0, -1)); d = d.normalized() if d.length > .01 else Vector((0, -1)); k = .75 + chars[t]["radius"] + q["radius"]; return (p[0] + d.x * k, p[1] + d.y * k, p[2])
    if t in q["reg"]["things"] and q["reg"]["terrain"] in sc.objects:
        W = World(q["reg"]); s = W.shape(t); f = W.front(t, s) or Vector((0, -1)); e = max(f.dot(p - s["c"]) for p in s["full"]); p = s["c"] + f * (e + .5 + q["radius"]); return (p.x, p.y, None)
    if o:
        p = o.matrix_world.translation; return (p.x, p.y, p.z)
    marks = [x.name[3:] for x in sc.objects if x.name.startswith("wp_")]; raise Stop("I do not know the place '%s'. Use X Y, a building or prop from `world_move.py list`, a character (%s) or a marker (%s)." % (t, ", ".join(sorted(chars)[:12]) or "none yet", ", ".join(sorted(marks)[:20]) or "none yet"))


def char_look(q, sc, t, here, chars):
    """Direction in degrees for a character that looks at t. 0 looks at -y."""
    if isinstance(t, (int, float)):
        return t
    if isinstance(t, (list, tuple)):
        return math.degrees(math.atan2(t[0] - here[0], -(t[1] - here[1])))
    if t in COMPASS:
        return COMPASS[t] + 90
    if t in chars:
        p = chars[t].get("end") or chars[t]["at"]
    elif isinstance(t, str) and t in q["reg"]["things"] and q["reg"]["terrain"] in sc.objects:
        W = World(q["reg"]); p = W.shape(t)["c"]
    else:
        p = char_target(q, sc, t, here, chars)
    return math.degrees(math.atan2(p[0] - here[0], -(p[1] - here[1])))


# ---------------------------------------------------------------- commands
def ccmd_info(q):
    sc = char_scene(q); r = sc.render; return dict(lines=[], fps=r.fps / r.fps_base, first=sc.frame_start, last=sc.frame_end, scene=sc.name, file=bpy.data.filepath, chars=char_all(), scenes=[s.name for s in bpy.data.scenes], here=[o.name for o in sc.objects if "character" in o], cursor=list(sc.cursor.location), marks={o.name[3:]: list(o.matrix_world.translation) for o in sc.objects if o.name.startswith("wp_")})


def ccmd_place(q):
    """Free places to stand for new characters."""
    sc = char_scene(q); chars = {k: v for k, v in char_all().items() if v["scene"] == sc.name and k not in q["skip"]}; t = char_target(q, sc, q["at"], None, chars); m = q["spread"] * 1.5 + 5; W = Walker(sc, q["radius"], q["height"], q["reg"]["roads"], (t[0] - m, t[1] - m, t[0] + m, t[1] + m)); taken = [((v.get("end") or v["at"]), v["radius"]) for v in chars.values()]; out = []; rng = q["spread"]
    a = W.stand(t[0], t[1], t[2], what="the start"); n = 0
    for i in range(400):
        if len(out) == q["count"]:
            break
        r = rng * math.sqrt(i / max(1, q["count"] * 6)); w = i * 2.39996; x, y = a[0] + r * math.cos(w), a[1] + r * math.sin(w)
        if any(math.dist((x, y), p[:2]) < k + q["radius"] + .15 and abs(p[2] - a[2]) < 2 for p, k in taken):
            continue
        P = [z for z in W.places(x, y) if abs(z - a[2]) < 1.5]
        if P:
            z = min(P, key=lambda v: abs(v - a[2]))
            if i and not W.line(a, (x, y, z)):
                continue
            out.append([x, y, z]); taken.append(((x, y, z), q["radius"]))
    if len(out) < q["count"]:
        raise Stop("There is only room for %d of %d there. Use a bigger --spread or another place." % (len(out), q["count"]))
    return dict(lines=[], places=out, face=[char_look(q, sc, q["face"], p, chars) if q["face"] is not None else None for p in out])


def ccmd_plan(q):
    """Words -> ways on the ground."""
    sc = char_scene(q); chars = {k: v for k, v in char_all().items() if v["scene"] == sc.name and k != q["name"]}; p = tuple(q["at"]); A = [p] + [char_target(q, sc, s["go"], p, chars) for s in q["steps"] if "go" in s]; W = Walker(sc, q["radius"], q["height"], q["reg"]["roads"], (min(a[0] for a in A) - 25, min(a[1] for a in A) - 25, max(a[0] for a in A) + 25, max(a[1] for a in A) + 25)); W.avoid = [(*v["at"][:3], v["radius"]) for v in chars.values() if not v.get("pts")]; out = []; L = []; h = q["heading"]; f = W.floor(*p) if W.floor(*p) else None
    if f is None:
        p = W.stand(p[0], p[1], p[2], what="the start")
    start = p; steps = list(q["steps"]) + ([dict(go=list(p))] if q["loop"] and any("go" in s for s in q["steps"]) else [])
    for i, s in enumerate(steps):
        try:
            if "go" in s:
                t = char_target(q, sc, s["go"], p, chars); W.block = {}; b = W.stand(t[0], t[1], t[2], what="step %d" % (i + 1)); m = math.dist(b[:2], t[:2])
                if m > .3:
                    L.append("NOTE: step %d: %.1f %.1f is not free, it stops %.1f m beside it." % (i + 1, t[0], t[1], m))
                if math.dist(p[:2], b[:2]) < .06:
                    out.append(None); continue
                w = W.smooth(W.way(p, b, s.get("straight", False))); out.append(dict(move=w, run=s.get("run", 0), speed=s.get("speed", 1.0))); p = tuple(w[-1]); h = math.degrees(math.atan2(w[-1][0] - w[-2][0], -(w[-1][1] - w[-2][1])))
            elif "face" in s:
                h = char_look(q, sc, s["face"], p, chars); out.append(dict(turn=h))
            else:
                out.append(s)
        except Stop as e:
            raise Stop("Step %d does not work: %s" % (i + 1, e))
    if q["loop"]:
        out.append(dict(turn=q["heading"]))
    return dict(lines=L, plan=[s for s in out if s], start=list(start), end=[round(c, 3) for c in p])


def char_delete(name):
    o = bpy.data.objects.get(name)
    if o is None or "character" not in o:
        return False
    for x in list(o.children) + [o]:
        d = x.data; act = x.animation_data.action if x.animation_data else None; bpy.data.objects.remove(x)
        if d and not d.users:
            (bpy.data.meshes if d.id_type == "MESH" else bpy.data.armatures).remove(d)
        if act and not act.users:
            bpy.data.actions.remove(act)
    return True


def char_build(sc, c):
    """One armature, one mesh, one action."""
    n, m, rec, k = c["name"], c["mesh"], c["rec"], c["keys"]; title = "Characters" if "dungeon" not in sc else sc.name + "_characters"; col = bpy.data.collections.get(title)
    if col is None:
        col = bpy.data.collections.new(title)
    if col.name not in sc.collection.children:
        sc.collection.children.link(col)
    ad = bpy.data.armatures.new(n); o = bpy.data.objects.new(n, ad); vl = bpy.context.view_layer; act0 = vl.objects.active; sel = [x for x in vl.objects if x.select_get()]; tmp = bpy.context.scene.collection; tmp.objects.link(o)
    try:
        for x in sel:
            x.select_set(False)
        vl.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
        for b in m["bones"]:
            e = ad.edit_bones.new(b["name"]); e.head = b["head"]; e.tail = b["tail"]
        for b in m["bones"]:
            if b["parent"]:
                ad.edit_bones[b["name"]].parent = ad.edit_bones[b["parent"]]
        bpy.ops.object.mode_set(mode="OBJECT")
    finally:
        tmp.objects.unlink(o)
        for x in sel:
            x.select_set(True)
        vl.objects.active = act0
    col.objects.link(o); ad.display_type = "STICK"; o.show_in_front = False; me = char_mesh(n + "_body", m["verts"], m["faces"], m["cols"]); b = bpy.data.objects.new(n + "_body", me); col.objects.link(b); b.parent = o; b["char_part"] = n; names = [x["name"] for x in m["bones"]]; G = {}
    for i, g in enumerate(m["vb"]):
        G.setdefault(g, []).append(i)
    for g, idx in G.items():
        b.vertex_groups.new(name=names[g]).add(idx, 1.0, "REPLACE")
    md = b.modifiers.new("Skeleton", "ARMATURE"); md.object = o
    for p in o.pose.bones:
        p.rotation_mode = "QUATERNION"
    A = bpy.data.actions.new(n + "_action"); an = o.animation_data_create(); an.action = A; slot = A.slots.new("OBJECT", n); an.action_slot = slot; bag = A.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True); F = k["frames"]; N = len(F)

    def curve(path, i, v, group):
        if max(v) - min(v) < 1e-5:
            v = v[:1]; f = F[:1]
        else:
            f = F
        fc = bag.fcurves.new(path, index=i, group_name=group); fc.keyframe_points.add(len(v)); fc.keyframe_points.foreach_set("co", [x for a, y in zip(f, v) for x in (a, y)]); fc.keyframe_points.foreach_set("interpolation", [1] * len(v)); fc.update()
        if c["cycle"]:
            fc.modifiers.new("CYCLES")
    for i in range(3):
        curve("location", i, [p[i] for p in k["loc"]], "Place")
    curve("rotation_euler", 2, [math.radians(h) for h in k["heading"]], "Place"); o.location = k["loc"][0]; o.rotation_euler = (0, 0, math.radians(k["heading"][0]))
    for j, nm in enumerate(names):
        R = ad.bones[nm].matrix_local.to_quaternion(); Ri = R.inverted(); Q = []; prev = None
        for q in k["quat"]:
            w = Ri @ Quaternion(q[j]) @ R; w.normalize(); w = -w if prev and w.dot(prev) < 0 else w; Q.append(w); prev = w
        for i in range(4):
            curve('pose.bones["%s"].rotation_quaternion' % nm, i, [w[i] for w in Q], nm)
        if nm == "hips":
            H = [Ri @ Vector(h) for h in k["hips"]]
            for i in range(3):
                curve('pose.bones["hips"].location', i, [h[i] for h in H], nm)
        if nm in ("item.L", "item.R") and min(s[nm == "item.R"] for s in k["scale"]) < .5:
            for i in range(3):
                curve('pose.bones["%s"].scale' % nm, i, [max(.001, s[nm == "item.R"]) for s in k["scale"]], nm)
    o["character"] = json.dumps(dict(rec, scene=sc.name)); return o


def ccmd_put(q):
    sc = char_scene(q); C = q["chars"]; old = char_all(); other = [c["name"] for c in C if c["name"] in bpy.data.objects and c["name"] not in old]
    if other:
        raise Stop("This name is used by another object: " + ", ".join(other))
    before = {c["name"]: old.get(c["name"]) for c in C}; hidden = {}
    for n in before:                                              # keep the old one until the new one stands
        if before[n]:
            hidden[n] = [(x, x.name) for x in [bpy.data.objects[n]] + list(bpy.data.objects[n].children)]
            for x, nm in hidden[n]:
                x.name = "~old~" + nm
    made = []
    try:
        for c in C:
            made.append(char_build(sc, c).name)
    except Exception:
        for n in [c["name"] for c in C]:
            char_delete(n)
        for L in hidden.values():
            for x, nm in L:
                x.name = nm
        raise
    for n in hidden:
        char_delete("~old~" + n)
    for n in made:                                                # free the plain data names after the old ones are gone
        o = bpy.data.objects[n]; o.data.name = n; o.animation_data.action.name = n + "_action"; o.children[0].data.name = n + "_body"
    sc.view_layers[0].update(); return dict(lines=[], before=before, made=made, end=sc.frame_end)


def ccmd_remove(q):
    old = char_all(); before = {n: old.get(n) for n in q["names"]}
    for n in q["names"]:
        char_delete(n)
    return dict(lines=[], before=before)


def ccmd_mark(q):
    sc = char_scene(q); n = "wp_" + q["name"]; o = bpy.data.objects.get(n); p = list(sc.cursor.location) if q["at"] is None else q["at"]; z = None
    if len(p) < 3 or q["at"] is None:
        W = Walker(sc, .3, 1.8, (), (p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5)); z = W.stand(p[0], p[1], p[2] if len(p) > 2 else None, what="the marker"); p = z
    if q.get("remove"):
        if o is None:
            raise Stop("there is no marker '%s'" % q["name"])
        bpy.data.objects.remove(o); return dict(lines=["Marker %s is gone." % q["name"]])
    if o is None:
        o = bpy.data.objects.new(n, None); o.empty_display_type = "SINGLE_ARROW"; o.empty_display_size = 1.5; c = bpy.data.collections.get("Waypoints" if "dungeon" not in sc else sc.name + "_markers") or bpy.data.collections.new("Waypoints")
        if c.name not in sc.collection.children and c.name not in {x.name for x in sc.collection.children_recursive}:
            sc.collection.children.link(c)
        c.objects.link(o)
    o.location = p; o.show_name = True; return dict(lines=["Marker %s is at %.1f %.1f, height %.2f. Use it as a place: \"go %s\"" % (q["name"], *p, q["name"])])


def tmp_scene(name, sky=(.7, .8, .95, 1), power=.75, sun=2.5, samples=10):
    data = []; sc = bpy.data.scenes.new(name); r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new(name); w.use_nodes = True; sc.world = w; data.append((bpy.data.worlds, w)); bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = sky; bg.inputs[1].default_value = power
    if sun:
        L = bpy.data.lights.new(name, "SUN"); L.energy = sun; lo = bpy.data.objects.new(name, L); lo.rotation_euler = (.75, .35, .25); sc.collection.objects.link(lo); data += [(bpy.data.lights, L), (bpy.data.objects, lo)]
    cd = bpy.data.cameras.new(name); cam = bpy.data.objects.new(name, cd); sc.collection.objects.link(cam); sc.camera = cam; cd.clip_end = 500; data += [(bpy.data.cameras, cd), (bpy.data.objects, cam)]; return sc, cam, data


def char_freeze(src, sc, f, old):
    """The characters of src as still meshes at frame f in the picture scene sc. A picture of another scene does not animate them."""
    for o in old:
        me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    src.frame_set(f); dep = src.view_layers[0].depsgraph; dep.update(); new = []
    for a in src.objects:
        if "character" in a:
            for b in a.children:
                if b.type == "MESH":
                    e = b.evaluated_get(dep); me = bpy.data.meshes.new_from_object(e, depsgraph=dep); me.transform(e.matrix_world); o = bpy.data.objects.new("char_show", me); sc.collection.objects.link(o); new.append(o)
    return new


def tmp_end(sc, data):
    bpy.data.scenes.remove(sc)
    for col, d in reversed(data):
        col.remove(d)


def aim(cam, eye, at):
    cam.location = eye; cam.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()


def ccmd_draft(q):
    """A row of posed figures in an empty throwaway scene."""
    sc, cam, data = tmp_scene("char_draft", samples=12)
    try:
        for f in q["figures"]:
            me = char_mesh("char_draft", f["verts"], q["looks"][f["look"]]["faces"], q["looks"][f["look"]]["cols"]); o = bpy.data.objects.new("char_draft", me); sc.collection.objects.link(o); data += [(bpy.data.meshes, me), (bpy.data.objects, o)]; o.location = f["at"]; o.rotation_euler = (0, 0, math.radians(f["turn"]))
        me = bpy.data.meshes.new("char_draft"); me.from_pydata([(-90, -90, 0), (90, -90, 0), (90, 90, 0), (-90, 90, 0)], [], [(0, 1, 2, 3)]); gm = bpy.data.materials.new("draft_ground"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.13, .25, .09, 1); me.materials.append(gm); go = bpy.data.objects.new("char_draft", me); sc.collection.objects.link(go); data += [(bpy.data.materials, gm), (bpy.data.meshes, me), (bpy.data.objects, go)]
        sc.render.resolution_x, sc.render.resolution_y = q["res"]; cam.data.type = "ORTHO"; cam.data.ortho_scale = q["width"]; aim(cam, (q["mid"][0], q["mid"][1] - 30, q["mid"][2] + 7), q["mid"]); sc.render.filepath = q["out"]; bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        tmp_end(sc, data)
    return dict(lines=[])


def ccmd_show(q):
    """Pictures of a character along its time line, with the scene around it, and one of the whole way."""
    src = char_scene(q); o = bpy.data.objects[q["name"]]; rec = json.loads(o["character"]); dark = "dungeon" in src; sc, cam, data = tmp_scene("char_show", samples=8, **(dict(sky=(.35, .4, .5, 1), power=.55, sun=0) if dark else {})); keep = src.frame_current; still = []
    try:
        A = o.animation_data.action; P = rec["pts"] or [rec["at"]]; mid = Vector([sum(p[i] for p in P) / len(P) for i in range(3)]); reach = max(math.dist(p[:2], mid.xy) for p in P) + 45
        for x in src.objects:
            if x.type == "MESH" and not x.hide_render and not (x.parent and "character" in x.parent) or x.type == "LIGHT" and dark:
                if not dark and x.type == "MESH" and x.name != q["reg"]["terrain"] and (x.matrix_world.translation.xy - mid.xy).length > reach and max(x.dimensions) < 20:
                    continue
                if x.name not in sc.collection.objects:
                    sc.collection.objects.link(x)
        H = rec["height"]; r = sc.render; r.resolution_x, r.resolution_y = 480, 360; cam.data.lens = 35; X = [p[0] for p in P]; Y = [p[1] for p in P]; W = Walker(src, .1, .2, (), (min(X) - 12, min(Y) - 12, max(X) + 12, max(Y) + 12))
        for i, f in enumerate(q["frames"]):
            still = char_freeze(src, sc, f, still); K = {(x.data_path, x.array_index): x.evaluate(f) for x in A.layers[0].strips[0].channelbags[0].fcurves if x.data_path in ("location", "rotation_euler")}; c = Vector([K[("location", k)] for k in range(3)]); turn = K[("rotation_euler", 2)]; c.z += H * .5; best = None
            for k in (35, -35, 75, -75, 10, 120, -120, 180):      # the side with the free view
                a = turn - math.pi / 2 + math.radians(k); d = Vector((math.cos(a), math.sin(a), .32)).normalized(); L = max(H, rec["radius"] * 2) * 2.1 + .8; h = W.ray(c, d, L); v = L if h is None else (h[0] - c).length - .15
                if best is None or v > best[0] + .3:
                    best = (v, d)
                if h is None:
                    break
            aim(cam, c + best[1] * max(best[0], .8), c); r.filepath = "%s_%d.png" % (q["out"], i); bpy.ops.render.render(write_still=True, scene=sc.name)
        if len(P) > 1:
            cu = bpy.data.curves.new("char_show", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = max(.05, max(math.dist(p, mid) for p in P) * .012); s = cu.splines.new("POLY"); s.points.add(len(P) - 1); m = bpy.data.materials.new("char_show"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = (1, .05, .02, 1); b.inputs["Emission Strength"].default_value = 1.5; cu.materials.append(m)
            for x, p in zip(s.points, P):
                x.co = (p[0], p[1], p[2] + .12, 1)
            co = bpy.data.objects.new("char_show", cu); sc.collection.objects.link(co); data += [(bpy.data.materials, m), (bpy.data.curves, cu), (bpy.data.objects, co)]
            for x in list(sc.collection.objects):
                if x.name.endswith("_ceiling"):
                    sc.collection.objects.unlink(x)
            size = max(max(p[i] for p in P) - min(p[i] for p in P) for i in (0, 1)) + 5; c = [(max(p[i] for p in P) + min(p[i] for p in P)) / 2 for i in (0, 1, 2)]; r.resolution_x, r.resolution_y = 960, 540; cam.data.type = "ORTHO"; cam.data.ortho_scale = size * 1.9; aim(cam, (c[0], c[1] - 25, c[2] + 60), c); r.filepath = q["out"] + "_over.png"; bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        char_freeze(src, sc, keep, still) and None; [bpy.data.objects.remove(x) for x in list(sc.objects) if x.name.startswith("char_show") and x.type == "MESH"]; [bpy.data.meshes.remove(m) for m in list(bpy.data.meshes) if m.name.startswith("char_show") and not m.users]; tmp_end(sc, data)
    return dict(lines=[])


def char_main(q):
    from mathutils import Quaternion as Q_; globals()["Quaternion"] = Q_
    try:
        if bpy.context.mode != "OBJECT" and q["cmd"] not in ("info",):
            raise Stop("Blender is in %s mode. Press Tab in Blender to leave it, then try again." % bpy.context.mode)
        r = dict(ok=True, **globals()["ccmd_" + q["cmd"]](q))
        if q["cmd"] in ("put", "remove", "mark", "dungeon", "dungeon_remove", "prop_add", "prop_remove"):
            try:
                bpy.ops.ed.undo_push(message="character tool: " + q["cmd"])
            except RuntimeError:
                pass
    except Stop as e:
        r = dict(ok=False, lines=[str(e)])
    except Exception:
        r = dict(ok=False, lines=["Internal error:\n" + traceback.format_exc()])
    print("@@WM@@" + json.dumps(r) + "@@END@@")


world_move = char_main                                           # the sender calls world_move(...)
