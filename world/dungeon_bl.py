# Runs inside Blender after world_move_bl.py, build_kit_bl.py and char_bl.py. Sent there by dungeon.py; do not run it directly.
def dun_scene(n):
    return bpy.data.scenes.get("dungeon_" + n)


def ccmd_dungeon(q):
    """Builds the whole dungeon as its own scene. The open scene is not touched."""
    n = q["name"]; sn = "dungeon_" + n; old = dun_scene(n)
    if old and not q["replace"]:
        raise Stop("The dungeon '%s' is in this file already. Use --replace to build it again; its characters are lost then." % n)
    if old:
        ccmd_dungeon_remove(dict(name=n))
    act = bpy.context.scene; sc = bpy.data.scenes.new(sn); sc["dungeon"] = json.dumps(q["info"]); r = sc.render; a = act.render; r.engine = a.engine; r.resolution_x, r.resolution_y = a.resolution_x, a.resolution_y; r.fps, r.fps_base = a.fps, a.fps_base; sc.frame_start, sc.frame_end = act.frame_start, act.frame_end; sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new(sn); w.use_nodes = True; b = w.node_tree.nodes.get("Background"); b.inputs[0].default_value = (.10, .13, .20, 1); b.inputs[1].default_value = .35; sc.world = w; C = {}
    for k in ("structure", "furniture", "lights", "markers"):
        C[k] = bpy.data.collections.new("%s_%s" % (sn, k)); sc.collection.children.link(C[k])
    I = Matrix.Identity(4); made = kit_objects(sn, q["meshes"], q["mats"], C["structure"], I); lib = {}
    for k, d in q["lib"].items():
        me = bpy.data.meshes.get("dungeonprop_" + k)
        if me is None:
            t = kit_objects("dungeonprop", [dict(d, name=k)], q["mats"], C["furniture"], I)[0]; me = t.data; bpy.data.objects.remove(t); me.name = "dungeonprop_" + k
        lib[k] = me
    num = {}
    for p in q["place"]:
        i = num[p["kind"]] = num.get(p["kind"], 0) + 1; o = bpy.data.objects.new("%s_%s_%d" % (sn, p["kind"], i), lib[p["mesh"]]); C["furniture"].objects.link(o); o.location = p["at"]; o.rotation_euler = (0, 0, math.radians(p["rot"]))
    for i, d in enumerate(q["lights"]):
        L = bpy.data.lights.new("%s_light_%d" % (sn, i + 1), "POINT"); L.energy = d["power"]; L.color = d["rgb"]; L.shadow_soft_size = .12; L.use_custom_distance = True; L.cutoff_distance = 14; o = bpy.data.objects.new(L.name, L); C["lights"].objects.link(o); o.location = d["at"]
    for k, p in q["marks"].items():
        o = bpy.data.objects.new("wp_%s" % k if "wp_" + k not in bpy.data.objects else "wp_%s.%s" % (k, n), None); o["place"] = k; o.empty_display_type = "SINGLE_ARROW"; o.empty_display_size = 1; o.show_name = True; C["markers"].objects.link(o); o.location = p
    sc.view_layers[0].update(); return dict(lines=[], scene=sn, objects=len(sc.objects))


def ccmd_dungeon_remove(q):
    n = q["name"]; sc = dun_scene(n)
    if sc is None:
        raise Stop("There is no dungeon '%s' in this file." % n)
    if sc == bpy.context.scene:
        o = next((s for s in bpy.data.scenes if s != sc), None)
        if o is None:
            raise Stop("It is the only scene in the file.")
        bpy.context.window.scene = o if bpy.context.window else None
    for c in [o.name for o in sc.objects if "character" in o]:
        char_delete(c)
    cols = [c for c in sc.collection.children if c.name.startswith(sc.name)]; w = sc.world; kit_delete(list(sc.objects)); bpy.data.scenes.remove(sc)
    for c in cols:
        bpy.data.collections.remove(c)
    if w and not w.users:
        bpy.data.worlds.remove(w)
    for m in [m for m in bpy.data.meshes if m.name.startswith("dungeonprop_") and not m.users]:
        bpy.data.meshes.remove(m)
    return dict(lines=["Dungeon %s is gone." % n])


def ccmd_dungeon_open(q):
    sc = dun_scene(q["name"]) if q["name"] else next((s for s in bpy.data.scenes if "dungeon" not in s), None)
    if sc is None:
        raise Stop("There is no such scene. Scenes: " + ", ".join(s.name for s in bpy.data.scenes))
    for w in bpy.context.window_manager.windows:
        w.scene = sc
    return dict(lines=["Blender shows the scene '%s' now." % sc.name])


def ccmd_dungeon_export(q):
    sc = dun_scene(q["name"])
    if sc is None:
        raise Stop("There is no dungeon '%s' in this file. Build it first." % q["name"])
    os.makedirs(os.path.dirname(q["path"]), exist_ok=True); bpy.data.libraries.write(q["path"], {sc}, fake_user=True, compress=True); return dict(lines=["Written: %s (%.1f MB)" % (q["path"], os.path.getsize(q["path"]) / 1e6)])


def ccmd_dungeon_pics(q):
    """One picture from above without ceilings, and one from inside for each room asked for."""
    src = dun_scene(q["name"])
    if src is None:
        raise Stop("There is no dungeon '%s' in this file. Build it first." % q["name"])
    sc, cam, data = tmp_scene("dungeon_pics", (.10, .13, .20, 1), .35, 0, 12); r = sc.render; keep = src.frame_current; still = []
    try:
        for o in src.objects:
            if o.type == "LIGHT" or o.type == "MESH" and not (o.parent and "character" in o.parent):
                sc.collection.objects.link(o)
        still = char_freeze(src, sc, keep, [])
        r.resolution_x, r.resolution_y = 640, 400; cam.data.lens = 19
        for i, s in enumerate(q["shots"]):
            aim(cam, s["eye"], s["at"]); r.filepath = "%s_%d.png" % (q["out"], i); bpy.ops.render.render(write_still=True, scene=sc.name)
        if q["over"]:
            for o in list(sc.collection.objects):
                if o.name.endswith("_ceiling"):
                    sc.collection.objects.unlink(o)
            bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.7, .75, .85, 1); bg.inputs[1].default_value = .9; x0, y0, x1, y1 = q["over"]; r.resolution_x, r.resolution_y = q["res"]; cam.data.type = "ORTHO"; cam.data.ortho_scale = q["scale"]; c = ((x0 + x1) / 2, (y0 + y1) / 2, 0); aim(cam, (c[0], c[1] - 22, 60), c); r.filepath = q["out"] + "_over.png"; bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        for o in still:
            me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
        tmp_end(sc, data)
    return dict(lines=[])
