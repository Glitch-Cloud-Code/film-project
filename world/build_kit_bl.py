# Runs inside Blender after world_move_bl.py. Sent there by build_kit.py; do not run it directly.
def kit_material(d):
    m = bpy.data.materials.get(d["name"])
    if m:
        return m
    m = bpy.data.materials.new(d["name"]); m.use_nodes = True; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    im = bpy.data.images.load(d["image"]); im.name = d["name"]; im.pack(); t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; t.interpolation = "Closest"
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = d["rough"]; b.inputs["Metallic"].default_value = d["metal"]
    if d["lit"]:
        nt.links.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.5
    m.diffuse_color = (*[sum(im.pixels[i::4]) / (len(im.pixels) / 4) for i in range(3)], 1); return m


def kit_objects(name, meshes, mats, col, M):
    made = []
    for d in meshes:
        n = name + "_" + d["name"]; me = bpy.data.meshes.new(n); me.from_pydata(d["verts"], [], d["faces"]); me.uv_layers.new(name="UVMap").data.foreach_set("uv", d["uv"])
        for k in d["mats"]:
            me.materials.append(kit_material(mats[k]))
        me.polygons.foreach_set("material_index", d["fm"]); me.update(); o = bpy.data.objects.new(n, me); col.objects.link(o); o.matrix_world = M; made.append(o)
    bpy.context.view_layer.update(); return made


def kit_model(d):
    """A finished model as one shared mesh with its feet as modelled. Loaded once per file."""
    n = "kitmodel_" + d["model"]; me = bpy.data.meshes.get(n)
    if me:
        return me
    had = {c: set(getattr(bpy.data, c)) for c in ("objects", "scenes", "collections")}; act = bpy.context.view_layer.objects.active; sel = [o for o in bpy.context.selected_objects]; bpy.ops.import_scene.gltf(filepath=d["file"])
    new = [o for o in bpy.data.objects if o not in had["objects"]]; bpy.context.view_layer.update(); o = next(o for o in new if o.type == "MESH"); me = o.data; me.transform(o.matrix_world); me.name = n
    for i, m in enumerate(me.materials):
        m.name = "kit_model_%s_%d" % (d["model"], i)
    for x in new:
        bpy.data.objects.remove(x)
    for c in ("scenes", "collections"):
        for x in [x for x in getattr(bpy.data, c) if x not in had[c]]:
            getattr(bpy.data, c).remove(x)
    for x in sel:
        x.select_set(True)
    bpy.context.view_layer.objects.active = act; return me


def kit_extras(name, props, lights, col, M):
    """Finished models and lamps."""
    made = []; count = {}
    for d in props:
        i = count[d["id"]] = count.get(d["id"], 0) + 1; o = bpy.data.objects.new("%s_%s%s" % (name, d["id"], "_%d" % i if i > 1 else ""), kit_model(d)); col.objects.link(o); s = d["scale"]
        o.matrix_world = M @ Matrix([[d["x"][k] * s, d["y"][k] * s, d["z"][k] * s, d["o"][k]] for k in range(3)] + [[0, 0, 0, 1]]); made.append(o)
    for i, d in enumerate(lights):
        n = "%s_light_%d" % (name, i + 1); L = bpy.data.lights.new(n, "POINT"); L.energy = d["power"]; L.color = d["rgb"]; L.shadow_soft_size = .08; o = bpy.data.objects.new(n, L); col.objects.link(o); o.matrix_world = M @ Matrix.Translation(d["pos"]); made.append(o)
    bpy.context.view_layer.update(); return made


def kit_delete(obs):
    mats = {s.material for o in obs for s in o.material_slots if s.material}
    mats |= {m for o in obs if o.type == "MESH" for m in o.data.materials if m}
    for o in obs:
        d = o.data; bpy.data.objects.remove(o)
        if d and not d.users:
            (bpy.data.meshes if d.id_type == "MESH" else bpy.data.lights).remove(d) if d.id_type in ("MESH", "LIGHT") else None
    for m in mats:                                                # only materials the kit made itself
        if m.name.startswith("kit_") and not m.users:
            ims = [n.image for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]; bpy.data.materials.remove(m)
            for i in ims:
                if not i.users:
                    bpy.data.images.remove(i)
    bpy.context.view_layer.update()


def kit_backup(obs, path):
    """Exact copy of the objects in a small .blend, so the old version can come back."""
    if obs:
        bpy.data.libraries.write(path, set(obs), fake_user=False)
    return {o.name: dict(pose=pose(o), cols=[c.name for c in o.users_collection], mats=[s.material.name if s.material else None for s in o.material_slots], data=o.data.name if o.data else None) for o in obs}


def kit_score(W, p, low):
    r = W.road_point(centre(p["low"])); d = min(max(0, gap(p["low"], q)) for q in W.roads) if W.roads else 6
    return (p["g"][1] - p["g"][0]) * 10 + max(0, 2.5 - d) * 3 + max(0, d - 7)


def kit_sites(W, name, s, f, face, near, radius, obst, top=1):
    """Flattest free places, close to a road. Coarse grid first, then finer around the best ones."""
    def look(c):
        if (c - near).length > radius:
            return None
        g = [W.ground(c.x + x, c.y + y) for x in (-3, 0, 3) for y in (-3, 0, 3)]
        if None in g or max(g) - min(g) > 2.0:
            return None
        p = plan(W, name, c, 0, face, s, f, obst); return None if p["bad"] or p["hits"] else (kit_score(W, p, s), c, p)
    n = int(radius // 2); R = [r for r in (look(near + Vector((i * 2.0, j * 2.0))) for i in range(-n, n + 1) for j in range(-n, n + 1)) if r]; R.sort(key=lambda r: r[0]); out = []
    for r in R:
        if len(out) >= top:
            break
        if all((r[1] - q[1]).length > 6 for q in out):
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    q = look(r[1] + Vector((i * .7, j * .7))); r = q if q and q[0] < r[0] else r
            out.append(r)
    return out


def kit_place(W, q, name, s, f, old):
    obst = W.obstacles(name); L = []; face = q["face"]
    if q["near"] is not None:
        near = Vector(q["near"]); found = kit_sites(W, name, s, f, face or "road", near, q["radius"], obst)
        if not found:
            raise Stop("There is no free, flat place for it within %.0f m of %.1f %.1f. Use a bigger --radius or another place." % (q["radius"], *near))
        return found[0][2], found[0][1]
    if q["to"]:
        at = Vector(q["to"]); turn = q["turn"]; face = face or (None if turn else "road")
    elif old:
        at = old["at"]; turn = q["turn"] or old["turn"]
    else:
        raise Stop("Say where: --to X Y, or --near X Y to let the tool find a flat free place there.")
    p = plan(W, name, at, turn, face, s, f, obst); allow = set(q["allow"]); bad = p["bad"] or [k for k in p["hits"] if k not in allow]
    if old and not q["to"] and not (p["bad"] and "outside" in p["bad"]):   # same place as before: the user chose it
        if bad:
            L.append("WARNING: " + (p["bad"] or "it touches: " + ", ".join(bad)))
        bad = None; p["bad"] = None
    if bad:
        found = kit_sites(W, name, s, f, face or "road", at, 15, obst)
        raise Stop("Nothing was changed. At %.1f %.1f %s.\n%s" % (*at, p["bad"] or "it would overlap or touch: " + ", ".join(bad), "Nearest good place: --to %.1f %.1f" % tuple(found[0][1]) if found else "No good place within 15 m. Try --near X Y --radius 30."))
    p["notes"] = L; return p, at


def cmd_kit(W, q):
    n = q["name"]; t0 = W.things.get(n); obs = W.objs(W.names(t0)) if t0 else []; old = None; col = None
    if t0 and t0["kind"] == "fixed":
        raise Stop("'%s' follows the ground. The kit cannot replace it." % n)
    mine = {o.name for o in obs}; clash = [n + "_" + d["name"] for d in q["meshes"] + [dict(name=d["id"]) for d in q["props"]] if n + "_" + d["name"] in bpy.data.objects and n + "_" + d["name"] not in mine]
    if clash:
        raise Stop("These objects exist already and belong to something else: " + ", ".join(clash))
    if obs:
        s = W.shape(n); f = W.front(n, s); root = W.objs(t0["body"])[0]; col = root.users_collection[0]
        if t0.get("kit"):                                         # keep place and direction of an earlier version
            M = root.matrix_world; old = dict(kit=True, M=M.copy())
        else:
            old = dict(at=s["c"].copy(), turn=math.degrees(math.atan2(f.y, f.x)) + 90 if f else 0)
    rec = kit_backup(obs, q["backup"]); names = {o: (o.name, o.data, o.data.name if o.data else "") for o in obs}; made = []; newcol = None
    for o in obs:
        o.name = "~old~" + o.name
        if o.data and not o.data.name.startswith(("~old~", "kitmodel_")):
            o.data.name = "~old~" + o.data.name
    try:
        if col is None:
            title = "".join(w.capitalize() for w in n.split("_")); col = bpy.data.collections.get(title)
            if col is None:
                col = newcol = bpy.data.collections.new(title); W.sc.collection.children.link(col)
        made = kit_objects(n, q["meshes"], q["mats"], col, Matrix.Identity(4)); base = [(o, Matrix.Identity(4)) for o in made]
        extra = kit_extras(n, q["props"], q["lights"], col, Matrix.Identity(4)); base += [(o, o.matrix_world.copy()) for o in extra]; made += extra
        W.things[n] = dict(kind=q["kind"], body=[o.name for o in made], front=[made[0].name, -90], floor_above=q["floor_above"]); s = W.shape(n); f = W.front(n, s)
        if old and old.get("kit"):
            a = old["M"].to_euler().z; c = old["M"] @ Vector((s["c"].x, s["c"].y, 0)); old = dict(at=c.xy, turn=math.degrees(a))
        p, at = kit_place(W, q, n, s, f, old); M = Matrix.Translation((0, 0, p["base"])) @ p["M"]
        for o, m in base:
            o.matrix_world = M @ m
        bpy.context.view_layer.update(); prof = []
        for d in q["doors"]:                                      # ground in front of each door, relative to the floor
            r = []
            for i in range(80):
                g = [W.ground(*(M @ Vector((d["o"][0] + d["x"][0] * (d["u"] + k) - d["y"][0] * i / 10, d["o"][1] + d["x"][1] * (d["u"] + k) - d["y"][1] * i / 10, 0))).xy, True) for k in (-d["w"] / 2, 0, d["w"] / 2)]
                r.append(None if None in g else min(g) - p["base"])
            prof.append(r)
        kit_delete(obs)
    except Exception:
        kit_delete(made)
        for o, k in names.items():
            o.name = k[0]
            if k[1] and not k[2].startswith("kitmodel_"):
                k[1].name = k[2]
        if newcol:
            bpy.data.collections.remove(newcol)
        bpy.context.view_layer.update(); raise
    bpy.context.view_layer.update(); f2 = W.front(n, W.shape(n)); L = ["%s: built at %.1f %.1f, front to the %s, ground under it %.2f to %.2f m (drop %.2f m)" % (n, *at, compass(f2), *p["g"], p["g"][1] - p["g"][0])] + p.get("notes", [])
    if rec:
        L.append("Replaced the old version (%d objects)." % len(rec))
    return dict(lines=L, profiles=prof, bottom=p["g"][0] - p["base"], collection=col.name, undo=dict(file=bpy.data.filepath, name=n, old=rec, new=[o.name for o in made], newcol=newcol.name if newcol else None))


def cmd_kit_add(W, q):
    root = W.O[q["root"]]; made = kit_objects(q["name"], q["meshes"], q["mats"], bpy.data.collections[q["collection"]], root.matrix_world.copy()); return dict(lines=[], made=[o.name for o in made])


def cmd_kit_check(W, q):
    n = q["name"]; s = W.shape(n); L = float_check(W, n); h = W.hits(W.obstacles(n), s["low"], s["full"], s["base"], s["top"]); t = [k for k, g in h.items() if g < 0]
    st = W.objs(W.things[n].get("below", []))
    if st:
        H = hull([v for o in st for v in verts(o)]); t += ["road (steps)"] if any(gap(H, r) < 0 for r in W.roads) else []; t += ["%s (steps)" % k for k, h, a, b in W.obstacles(n) if k not in W.reg["along_ground"] and gap(H, h) < 0 and a < s["base"]]
    return dict(lines=L + (["NOTE: overlaps with: " + ", ".join(t)] if t else []))


def cmd_kit_remove(W, q):
    n = q["name"]; obs = W.objs(W.names(W.things[n]))
    if not obs:
        raise Stop("'%s' has no objects in this scene" % n)
    rec = kit_backup(obs, q["backup"]); kit_delete(obs); near = []
    return dict(lines=["Removed %s (%d objects). `undo` brings it back." % (n, len(rec))], undo=dict(file=bpy.data.filepath, name=n, old=rec, new=[], newcol=None))


def cmd_kit_undo(W, q):
    u = q["undo"]; O = bpy.data.objects
    if u["file"] != bpy.data.filepath:
        raise Stop("The last build was made in another file: %s" % u["file"])
    if u["old"] and not os.path.exists(q["backup"]):
        raise Stop("The backup file is missing: " + q["backup"])
    if set(u["old"]) <= set(k.name for k in O) and not (set(u["new"]) - set(u["old"])) & {k.name for k in O} and all(same(pose(O[k]), v["pose"]) and [s.material.name if s.material else None for s in O[k].material_slots] == v["mats"] for k, v in u["old"].items()) and u["old"]:
        return dict(lines=["The old version is already there (the file was probably reloaded)."], done=True)
    kit_delete([O[k] for k in u["new"] if k in O]); taken = [k for k in u["old"] if k in O]
    if taken:
        raise Stop("Cannot bring back: these names are in use: " + ", ".join(taken[:8]))
    if u["old"]:
        had = {m.name for m in bpy.data.materials}; hm = {m.name for m in bpy.data.meshes}; ims = {i.name for i in bpy.data.images}
        with bpy.data.libraries.load(q["backup"]) as (a, b):
            b.objects = list(u["old"])
        for o in b.objects:
            r = u["old"][o.name]
            for c in r["cols"]:
                C = bpy.data.collections.get(c)
                if C is None:
                    C = bpy.data.collections.new(c); W.sc.collection.children.link(C)
                C.objects.link(o)
            if (r["data"] or "").startswith("kitmodel_") and r["data"] in hm:
                o.data = bpy.data.meshes[r["data"]]
            for s, m in zip(o.material_slots, r["mats"]):         # use the scene's own materials again, not copies
                if m in had:
                    s.material = bpy.data.materials[m]
            set_pose(o, r["pose"])
        for col, old in ((bpy.data.meshes, hm), (bpy.data.materials, had), (bpy.data.images, ims)):
            for d in [d for d in col if d.name not in old and not d.users]:
                col.remove(d)
        for lib in [l for l in bpy.data.libraries if os.path.basename(l.filepath) == os.path.basename(q["backup"])]:
            bpy.data.libraries.remove(lib)
    c = bpy.data.collections.get(u["newcol"] or "")
    if c and not c.objects:
        bpy.data.collections.remove(c)
    bpy.context.view_layer.update(); return dict(lines=["Undone: %s, %d objects are back." % (u["name"], len(u["old"]))], done=True)


def cmd_kit_draft(W, q):
    """Pictures of a design in an empty throwaway scene. The village is not touched."""
    sc = bpy.data.scenes.new("kit_draft"); obs = []; data = []
    try:
        r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 10; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.view_settings.view_transform = "Standard"
        w = bpy.data.worlds.new("kit_draft"); w.use_nodes = True; sc.world = w; data.append((bpy.data.worlds, w)); bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (.7, .8, .95, 1); bg.inputs[1].default_value = .8
        obs = kit_objects("kitdraft", q["meshes"], q["mats"], sc.collection, Matrix.Identity(4)) + kit_extras("kitdraft", q["props"], q["lights"], sc.collection, Matrix.Identity(4)); g = q["ground"]; P = [Vector(v) for d in q["meshes"] for v in d["verts"]]
        lo = Vector([min(p[i] for p in P) for i in range(3)]); hi = Vector([max(p[i] for p in P) for i in range(3)]); c = (lo + hi) / 2; size = max(hi.x - lo.x, hi.y - lo.y); tall = hi.z
        me = bpy.data.meshes.new("kit_draft"); me.from_pydata([(-90, -90, g), (90, -90, g), (90, 90, g), (-90, 90, g)], [], [(0, 1, 2, 3)]); gm = bpy.data.materials.new("draft_ground"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.13, .25, .09, 1); me.materials.append(gm); go = bpy.data.objects.new("kit_draft", me); sc.collection.objects.link(go); obs.append(go); data.append((bpy.data.materials, gm))
        L = bpy.data.lights.new("kit_draft", "SUN"); L.energy = 2.6; lob = bpy.data.objects.new("kit_draft", L); lob.rotation_euler = (.75, .35, .25); sc.collection.objects.link(lob); obs.append(lob)
        cd = bpy.data.cameras.new("kit_draft"); cam = bpy.data.objects.new("kit_draft", cd); sc.collection.objects.link(cam); sc.camera = cam; data += [(bpy.data.objects, cam), (bpy.data.cameras, cd)]; R = Vector((hi.x - lo.x, hi.y - lo.y, tall)).length / 2; aim = Vector((c.x, c.y, tall * .42))
        if q["rooms"]:                                            # inside: each room from above and from two corners
            r.resolution_x, r.resolution_y = 480, 360; sc.cycles.samples = 16; F = bpy.data.lights.new("kit_draft", "POINT"); F.shadow_soft_size = .4; fo = bpy.data.objects.new("kit_draft", F); sc.collection.objects.link(fo); obs.append(fo); low = {o: min((o.matrix_world @ v.co).z for v in o.data.vertices) for o in obs if o.type == "MESH"}
            for i, d in enumerate(q["rooms"]):
                top = d["z"] + d["h"]; mid = Vector((d["mid"][0], d["mid"][1], d["z"] + .3)); gone = [o for o in low if low[o] > top - .3 or o.name[9:] in d["hide"]]
                for o in gone:
                    o.hide_render = True
                F.energy = 0; cd.lens = 32; span = max(d["size"][0], d["size"][1] * 1.25, 3); cam.location = mid + Vector((0, -.62 if d["h"] < 3.3 else -.2, 1)).normalized() * (span * 1.75 + max(0, d["h"] - 2.5)); cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler(); r.filepath = "%s_%d_top.png" % (q["out"], i); bpy.ops.render.render(write_still=True, scene=sc.name)
                for o in gone:
                    o.hide_render = False
                F.energy = 60 * max(1, d["size"][0] * d["size"][1] * d["h"] / 70); fo.location = mid + Vector((0, 0, d["h"] - .7)); cd.lens = 17
                for j, c in enumerate(d["corners"]):
                    cam.location = (c[0], c[1], d["z"] + 1.6); cam.rotation_euler = (mid + Vector((0, 0, .55)) - cam.location).to_track_quat("-Z", "Y").to_euler(); r.filepath = "%s_%d_%d.png" % (q["out"], i, j); bpy.ops.render.render(write_still=True, scene=sc.name)
        for nm, az, el, k, res in () if q["rooms"] else (("main", 32, 14, 1.0, (960, 640)), ("front", 0, 4, 1, (480, 360)), ("right", 90, 4, 1, (480, 360)), ("back", 205, 16, 1, (480, 360)), ("inside", 20, 52, 1, (480, 360))):
            cd.lens = 40; r.resolution_x, r.resolution_y = res; d = R / math.sin(math.atan(18 / 40 * res[1] / res[0])) * 1.02; a, e = math.radians(az), math.radians(el)
            cam.location = aim + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; cam.location.z = max(cam.location.z, g + .6); cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
            for o in obs:
                o.hide_render = nm == "inside" and o.name[9:] in q["roofs"]
            r.filepath = q["out"] + "_" + nm + ".png"; bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        cams = [d for c, d in data if c is bpy.data.objects]
        for d in cams:
            bpy.data.objects.remove(d)
        kit_delete([o for o in obs]); bpy.data.scenes.remove(sc)
        for col, d in data:
            if col is not bpy.data.objects:
                col.remove(d)
    return dict(lines=[])
