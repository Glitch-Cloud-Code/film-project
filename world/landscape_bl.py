# Runs inside Blender after world_move_bl.py and build_kit_bl.py. Sent there by landscape.py; do not run it directly.
import hashlib


def land_text():
    t = bpy.data.texts.get("landscape_data"); return json.loads(t.as_string()) if t else None


def land_hash(me):
    a = [0.0] * (3 * len(me.vertices)); me.vertices.foreach_get("co", a); return hashlib.md5(json.dumps([round(v, 3) + 0.0 for v in a]).encode()).hexdigest()


def land_base(W):
    """The terrain as it was before any water was cut into it."""
    o = W.O[W.reg["terrain"]]; d = land_text()
    if not d or not d["carved"]:
        return o, o.data
    b = bpy.data.meshes.get(d["base"])
    if b is None:
        raise Stop("The saved untouched terrain '%s' is missing in this file. Ask the user." % d["base"])
    if o.data is not b and land_hash(o.data) != d["carved"]:
        raise Stop("Someone changed the terrain by hand after a river was made. The next step would lose that change. Ask the user.")
    return o, b


def cmd_land_info(W, q):
    o, me = land_base(W); M = o.matrix_world
    if o.modifiers or o.data.shape_keys or abs(M.to_euler().x) > 1e-4 or abs(M.to_euler().y) > 1e-4 or abs(M.to_euler().z) > 1e-4:
        raise Stop("The terrain is turned or has modifiers. This tool needs it plain. Ask the user.")
    me.calc_loop_triangles(); F = {}
    for t in me.loop_triangles:
        F.setdefault(t.polygon_index, []).append(tuple(t.vertices))
    faces = []
    for p in me.polygons:                                         # start each face at its cutting line
        v = list(p.vertices); T = F[p.index]
        if len(v) != 4:
            raise Stop("The terrain is not made of squares any more. Ask the user.")
        c = set(T[0]) & set(T[1]); faces.append(v if v[0] in c else v[1:] + v[:1])
    things = {}; blocks = []; fronts = {}; loose = []
    for k, t in W.things.items():
        obs = [x for x in W.objs(W.names(t)) if x.type == "MESH"]
        if not obs:
            continue
        if t.get("loose"):
            loose += [(k, [tuple(p) for p in hull(verts(x))]) for x in obs]; continue
        for g in [t["body"] + ([t["foundation"]] if t.get("foundation") else []) + t.get("below", [])] + list(t.get("yard", {}).values()):
            P = [v for x in W.objs(g) if x.type == "MESH" for v in verts(x)]
            if P:
                blocks.append((k, [tuple(p) for p in hull(P)], .4 if t["kind"] == "building" else -.3))
        h = hull([v for x in obs for v in verts(x)]); c = centre(h); things[k] = dict(kind=t["kind"], at=tuple(c))
        if t["kind"] == "building":
            s = W.shape(k); f = W.front(k, s)
            if f:
                e = max(f.dot(p - s["c"]) for p in h); fronts[k] = tuple(s["c"] + f * (e + .5))
    for n in W.reg["along_ground"]:
        if n in W.O:
            blocks.append((n, [tuple(p) for p in hull(verts(W.O[n]))], 0.0))
    d = land_text() or dict(features={}); names = {x.name: x.get("landscape", "") for x in bpy.data.objects}
    return dict(lines=[], terrain=dict(verts=[tuple(M @ v.co) for v in me.vertices], faces=faces, fm=[p.material_index for p in me.polygons], mats=[m.name if m else "" for m in me.materials], smooth=any(p.use_smooth for p in me.polygons)),
                features=d["features"], things=things, blocks=blocks, fronts=fronts, loose=loose, roads=[[tuple(p) for p in h] for h in W.roads], names=names, file=bpy.data.filepath)


def cmd_land_apply(W, q):
    """Replaces all landscape objects at once. If anything fails, the old ones stay."""
    old = [o for o in bpy.data.objects if o.get("landscape")]; to, base = land_base(W); d = land_text(); before = to.data; had_fake = d["fake"] if d else base.use_fake_user; made = []; carved = None; root = bpy.data.collections.get("Landscape"); newroot = root is None; names = {o: (o.name, o.data.name) for o in old}
    foreign = [n for n in q["names"] if n in bpy.data.objects and not bpy.data.objects[n].get("landscape")]
    if foreign:
        raise Stop("These names are used by other objects: " + ", ".join(foreign[:6]))
    try:
        for o in old:
            o.name = "~old~" + o.name
        if newroot:
            root = bpy.data.collections.new("Landscape"); W.sc.collection.children.link(root)
        for f in q["meshes"]:
            me = bpy.data.meshes.new(f["name"]); me.from_pydata(f["verts"], [], f["faces"]); me.uv_layers.new(name="UVMap").data.foreach_set("uv", f["uv"])
            for k in f["mats"]:
                me.materials.append(kit_material(q["mats"][k]))
            me.polygons.foreach_set("material_index", f["fm"]); me.update(); o = bpy.data.objects.new(f["name"], me); o["landscape"] = f["feature"]; root.objects.link(o); made.append(o)
        plants = {}
        for k, f in q["plants"].items():
            me = bpy.data.meshes.get("landtree_" + k)
            if me is None:
                me = bpy.data.meshes.new("landtree_" + k); me.from_pydata(f["verts"], [], f["faces"]); me.uv_layers.new(name="UVMap").data.foreach_set("uv", f["uv"])
                for m in f["mats"]:
                    me.materials.append(kit_material(q["mats"][m]))
                me.polygons.foreach_set("material_index", f["fm"]); me.update()
            plants[k] = me
        for n, k, f, p, r, s in q["trees"]:
            o = bpy.data.objects.new(n, plants[k]); o["landscape"] = f; o.location = p; o.rotation_euler = (0, 0, r); o.scale = (s, s, s); root.objects.link(o); made.append(o)
        if q["terrain"]:
            t = q["terrain"]; I = to.matrix_world.inverted(); carved = bpy.data.meshes.new("terrain_carved"); carved.from_pydata([I @ Vector(v) for v in t["verts"]], [], t["faces"]); carved.uv_layers.new(name="UVMap").data.foreach_set("uv", t["uv"])
            for m in t["mats"]:
                carved.materials.append(kit_material(q["mats"][m[4:]]) if m.startswith("kit:") else bpy.data.materials.get(m))
            carved.polygons.foreach_set("material_index", t["fm"]); carved.polygons.foreach_set("use_smooth", [t["smooth"]] * len(t["faces"])); carved.update()
            base.use_fake_user = True; to.data = carved
        else:
            to.data = base; base.use_fake_user = had_fake
        bad = [n for n in q["names"] if n not in bpy.data.objects]
        if bad:
            raise Stop("could not make: " + ", ".join(bad[:5]))
        body = json.dumps(dict(features=q["features"], base=base.name, fake=had_fake, carved=land_hash(carved) if carved else None))
    except Exception:
        to.data = before; base.use_fake_user = True if before is not base else had_fake; kit_delete(made)
        if carved:
            bpy.data.meshes.remove(carved)
        for o, n in names.items():
            o.name = n[0]
        if newroot and root:
            bpy.data.collections.remove(root)
        bpy.context.view_layer.update(); raise
    kit_delete(old)
    if before not in (base, to.data) and not before.users:
        bpy.data.meshes.remove(before)
    for o in made:
        if o.data.name.split(".")[0] == o.name:
            o.data.name = o.name
    if not q["terrain"]:                                          # the gravel is only used by the carved terrain
        m = bpy.data.materials.get("kit_gravel")
        if m and not m.users:
            im = [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]; bpy.data.materials.remove(m); [bpy.data.images.remove(i) for i in im if i and not i.users]
    tx = bpy.data.texts.get("landscape_data")
    if q["features"]:
        tx = tx or bpy.data.texts.new("landscape_data"); tx.clear(); tx.write(body); tx.use_fake_user = True
    elif tx:
        bpy.data.texts.remove(tx)
    if not root.objects:
        bpy.data.collections.remove(root)
    bpy.context.view_layer.update(); return dict(lines=[], count=len(made))


def cmd_land_pics(W, q):
    """Pictures from given places, in a throwaway scene that borrows the real objects."""
    sc = bpy.data.scenes.new("land_tmp"); data = []
    try:
        r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 2; sc.view_settings.view_transform = "Standard"
        w = bpy.data.worlds.new("land_tmp"); w.use_nodes = True; sc.world = w; data.append((bpy.data.worlds, w)); bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (.7, .8, .95, 1); bg.inputs[1].default_value = .75
        L = bpy.data.lights.new("land_tmp", "SUN"); L.energy = 2.6; lo = bpy.data.objects.new("land_tmp", L); lo.rotation_euler = (.7, -.5, .3); cd = bpy.data.cameras.new("land_tmp"); cam = bpy.data.objects.new("land_tmp", cd); data += [(bpy.data.lights, L), (bpy.data.cameras, cd), (bpy.data.objects, lo), (bpy.data.objects, cam)]
        for o in [lo, cam] + [o for o in W.O if o.type == "MESH"]:
            sc.collection.objects.link(o)
        sc.camera = cam; cd.clip_end = 600
        for s in q["shots"]:
            r.resolution_x, r.resolution_y = s["res"]; sc.cycles.samples = s.get("samples", 8); cam.location = s["cam"]
            if s.get("ortho"):
                cd.type = "ORTHO"; cd.ortho_scale = s["ortho"]; cam.rotation_euler = (0, 0, 0)
            else:
                cd.type = "PERSP"; cd.lens = s.get("lens", 28); cam.rotation_euler = (Vector(s["aim"]) - cam.location).to_track_quat("-Z", "Y").to_euler()
            r.filepath = "%s_%s.png" % (q["out"], s["name"]); bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        bpy.data.scenes.remove(sc)
        for c, d in reversed(data):
            c.remove(d)
    return dict(lines=[])
