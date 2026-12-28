# Runs inside Blender after world_move_bl.py. Sent there by lighting.py; do not run it directly.
import time
CTRL = "day_night"; COL = "Lighting"; WORLD = "day_night_sky"
# What the hour does. t is `time` on the control object, 0 to 24.
RULES = {"day": "smoothstep(5.5,7.5,t)*(1-smoothstep(18,20,t))",
         "gold": "max(0,1-abs(t-6.8)/1.5)+max(0,1-abs(t-18.3)/1.7)",
         "lamps": "1-smoothstep(6,7,t)*(1-smoothstep(17.6,18.6,t))"}


def li_scene(q):
    sc = bpy.data.scenes.get(q["scene"]) if q.get("scene") else bpy.context.scene
    if sc is None:
        raise Stop("There is no scene '%s'. Scenes: %s" % (q["scene"], ", ".join(s.name for s in bpy.data.scenes)))
    if "dungeon" in sc:
        raise Stop("%s is a dungeon. It has its own light and no day. Open the village scene, or use --scene." % sc.name)
    return sc


def li_drive(owner, path, expr, index=-1, **var):
    """owner.path follows expr. var: name = property of the control object."""
    owner.driver_remove(path, index) if index >= 0 else owner.driver_remove(path)
    d = (owner.driver_add(path, index) if index >= 0 else owner.driver_add(path)).driver; d.type = "SCRIPTED"
    for n, p in var.items():
        v = d.variables.new(); v.name = n; v.targets[0].id = bpy.data.objects[CTRL]; v.targets[0].data_path = '["%s"]' % p
    d.expression = expr


def li_ctrl(sc):
    c = bpy.data.objects.get(CTRL)
    if c is None or c.name not in sc.objects:
        raise Stop("The lighting is not set up in this scene. Run: python lighting.py setup")
    return c


def li_material(name, rgb, glow=False):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = .9; m.diffuse_color = (*rgb, 1)
        if glow:
            b.inputs["Emission Color"].default_value = (1, .55, .16, 1)
    if glow:
        li_drive(m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"], "default_value", "4*n", n="lamps")
    return m


def li_sky():
    """Sky colours for day, sunrise or sunset, and night, with stars and a moon."""
    w = bpy.data.worlds.get(WORLD) or bpy.data.worlds.new(WORLD); w.use_nodes = True; nt = w.node_tree
    if nt.animation_data:
        for f in list(nt.animation_data.drivers):
            nt.animation_data.drivers.remove(f)
    nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new

    def math_(op, a, b=0.0, c=0.0):
        n = N("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b, c)):
            if hasattr(v, "links"):
                L(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def mix(f, a, b):
        n = N("ShaderNodeMix"); n.data_type = "RGBA"; ins = [i for i in n.inputs if i.type == "RGBA"]
        for s, v in ((n.inputs[0], f), (ins[0], a), (ins[1], b)):
            if hasattr(v, "links"):
                L(v, s)
            else:
                s.default_value = v
        return next(o for o in n.outputs if o.type == "RGBA")

    def value(prop):
        n = N("ShaderNodeValue"); li_drive(n.outputs[0], "default_value", "v", v=prop); return n.outputs[0]
    co = N("ShaderNodeTexCoord").outputs["Generated"]; s = N("ShaderNodeSeparateXYZ"); L(co, s.inputs[0]); z = s.outputs[2]; up = math_("SMOOTH_MIN", math_("MAXIMUM", math_("MULTIPLY", z, 1.9), 0), 1, .2)
    day, gold = value("day"), value("gold"); C = lambda r, g, b: (r, g, b, 1)
    d = mix(up, C(.55, .74, .90), C(.16, .38, .78)); g = mix(up, C(1.0, .42, .15), C(.22, .24, .50)); n = mix(up, C(.022, .040, .095), C(.004, .008, .028))
    v = N("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 70; L(co, v.inputs["Vector"]); star = math_("MULTIPLY", math_("LESS_THAN", v.outputs["Distance"], .045), math_("GREATER_THAN", z, .03)); n = mix(star, n, C(.75, .82, 1))
    dot_ = N("ShaderNodeVectorMath"); dot_.operation = "DOT_PRODUCT"; L(co, dot_.inputs[0]); dot_.inputs[1].default_value = Vector((-.55, .70, .45)).normalized(); n = mix(math_("GREATER_THAN", dot_.outputs["Value"], .9990), n, C(.95, .95, .82))
    sky = mix(math_("MULTIPLY", math_("MINIMUM", gold, 1), .8), mix(day, n, d), g)
    seen = N("ShaderNodeLightPath").outputs["Is Camera Ray"]; fill = N("ShaderNodeValue"); li_drive(fill.outputs[0], "default_value", ".85*d+1.7*(1-d)", d="day")
    for l, (a, b) in enumerate(((sky, 1.0), (mix(math_("MULTIPLY", math_("MINIMUM", gold, 1), .7), mix(day, C(.035, .060, .15), C(.70, .78, .88)), C(.62, .46, .42)), fill.outputs[0]))):
        bg = N("ShaderNodeBackground"); L(a, bg.inputs[0]); bg.name = "bg%d" % l
        if l:
            L(b, bg.inputs[1])
    m = N("ShaderNodeMixShader"); L(seen, m.inputs[0]); L(nt.nodes["bg1"].outputs[0], m.inputs[1]); L(nt.nodes["bg0"].outputs[0], m.inputs[2]); o = N("ShaderNodeOutputWorld"); L(m.outputs[0], o.inputs[0]); return w


def li_glass():
    """Kit windows glow when the lamps are on. About one in four stays dark. Church glass keeps its colours."""
    num = 0
    for m in bpy.data.materials:
        if not m.name.startswith("kit_glass_") or not m.node_tree:
            continue
        nt = m.node_tree; b = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None); t = next((x for x in nt.nodes if x.type == "TEX_IMAGE"), None)
        if b is None or t is None:
            continue
        num += 1; [nt.nodes.remove(x) for x in list(nt.nodes) if x.name.startswith("dn_")]
        church = any(o.name.startswith("church") and o.type == "MESH" and m.name in o.data.materials for o in bpy.data.objects)
        if church:
            nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
        else:
            h = nt.nodes.new("ShaderNodeHueSaturation"); h.name = "dn_grey"; h.inputs["Saturation"].default_value = 0; h.inputs["Value"].default_value = 2.2; x = nt.nodes.new("ShaderNodeMix"); x.name = "dn_warm"; x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1; I = [i for i in x.inputs if i.type == "RGBA"]; I[1].default_value = (1, .34, .05, 1)
            nt.links.new(t.outputs["Color"], h.inputs["Color"]); nt.links.new(h.outputs[0], I[0]); u = nt.nodes.new("ShaderNodeMix"); u.name = "dn_hue"; u.data_type = "RGBA"; J = [i for i in u.inputs if i.type == "RGBA"]; v = nt.nodes.new("ShaderNodeMix"); v.name = "dn_cream"; v.data_type = "RGBA"; v.inputs[0].default_value = .75; Q = [i for i in v.inputs if i.type == "RGBA"]; nt.links.new(t.outputs["Color"], Q[0]); Q[1].default_value = (1, .72, .38, 1); nt.links.new(next(o for o in v.outputs if o.type == "RGBA"), J[0]); nt.links.new(next(o for o in x.outputs if o.type == "RGBA"), J[1]); li_drive(u.inputs[0], "default_value", "n", n="lamps"); nt.links.new(next(o for o in u.outputs if o.type == "RGBA"), b.inputs["Emission Color"])
        out = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"); y = nt.nodes.new("ShaderNodeMixShader"); y.name = "dn_through"; z = nt.nodes.new("ShaderNodeBsdfTransparent"); z.name = "dn_clear"; z.inputs[0].default_value = (.85, .85, .85, 1); s = nt.nodes.new("ShaderNodeLightPath"); s.name = "dn_path"      # light goes through the glass
        nt.links.new(s.outputs["Is Shadow Ray"], y.inputs[0]); nt.links.new(b.outputs[0], y.inputs[1]); nt.links.new(z.outputs[0], y.inputs[2]); nt.links.new(y.outputs[0], out.inputs["Surface"]); m.use_transparent_shadow = True
        r = nt.nodes.new("ShaderNodeObjectInfo"); r.name = "dn_who"; c = nt.nodes.new("ShaderNodeMath"); c.name = "dn_some"; c.operation = "GREATER_THAN"; c.inputs[1].default_value = -1 if church else .25; k = nt.nodes.new("ShaderNodeMath"); k.name = "dn_on"; k.operation = "MULTIPLY"
        nt.links.new(r.outputs["Random"], c.inputs[0]); nt.links.new(c.outputs[0], k.inputs[0]); a = nt.nodes.new("ShaderNodeMath"); a.name = "dn_sky"; a.operation = "ADD"; nt.links.new(k.outputs[0], a.inputs[0]); li_drive(a.inputs[1], "default_value", "0.5*d*(1-n)", d="day", n="lamps"); nt.links.new(a.outputs[0], b.inputs["Emission Strength"]); li_drive(k.inputs[1], "default_value", "%s*n" % (1.0 if church else 1.1), n="lamps")
    return num


def li_outside(sc):
    """Lights beside a part called ...outlamp... burn only when the lamps are on."""
    P = [o.matrix_world @ v.co for o in sc.objects if o.type == "MESH" and "outlamp" in o.name for v in o.data.vertices]; num = 0
    for o in sc.objects:
        if o.type == "MESH" and "outlamp" in o.name:
            o.visible_shadow = False                              # the flame is round the light and would hide it
    for o in sc.objects:
        if o.type == "LIGHT" and o.data.type == "POINT" and COL not in [c.name for c in o.users_collection] and any((o.matrix_world.translation - p).length < .45 for p in P):
            e = o.get("power", o.data.energy); o["power"] = e; o["outside"] = 1; li_drive(o.data, "energy", "%g*n" % e, n="lamps"); num += 1
    return num


def li_apply(sc):
    sc.eevee.gi_irradiance_pool_size = "64"
    g, n = li_glass(), li_outside(sc); li_cozy(sc); li_open_lamps(); return "%d kinds of window glass and %d outside lights follow the hour." % (g, n)


def licmd_setup(q):
    sc = li_scene(q); col = bpy.data.collections.get(COL) or bpy.data.collections.new(COL)
    if col.name not in sc.collection.children:
        sc.collection.children.link(col)
    c = bpy.data.objects.get(CTRL)
    if c is None:
        c = bpy.data.objects.new(CTRL, None); col.objects.link(c); c.empty_display_type = "SPHERE"; c.empty_display_size = 1.5; c.location = (0, 0, 25); c["time"] = 12.0
        c.id_properties_ui("time").update(min=0.0, max=24.0, soft_min=0.0, soft_max=24.0, step=25, precision=2, description="Hour of the day, 0 to 24. 12 = noon, 0 = midnight")
    for k, e in RULES.items():
        c[k] = float(c.get(k, 0.0)); li_drive(c, '["%s"]' % k, e, t="time")
    for n, col_, soft in (("sun_light", (1, .95, .86), .012), ("moon_light", (.42, .58, 1), .02)):
        o = bpy.data.objects.get(n)
        if o is None:
            o = bpy.data.objects.new(n, bpy.data.lights.new(n, "SUN")); col.objects.link(o)
        o.data.color = col_; o.data.angle = soft; o.location = (0 if n[0] == "s" else -6, 0, 30); o.rotation_mode = "ZYX"
        if n[0] == "s":
            o.rotation_euler = (.62, 0, 0); li_drive(o, "rotation_euler", "(12.25-t)*0.2167", 1, t="time"); li_drive(o.data, "energy", "4.2*smoothstep(5.6,8,t)*(1-smoothstep(17,19.3,t))", t="time"); li_drive(o.data, "color", "0.95-0.42*min(1,g)", 1, g="gold"); li_drive(o.data, "color", "0.86-0.64*min(1,g)", 2, g="gold")
        else:
            o.rotation_mode = "QUATERNION"; o.rotation_quaternion = Vector((-.55, .70, .75)).to_track_quat("Z", "Y"); li_drive(o.data, "energy", "0.32*(1-d)", d="day")
    if sc.world and sc.world.name != WORLD:
        c["old_world"] = sc.world.name; sc.world.use_fake_user = True
    sc.world = li_sky(); t = li_apply(sc); bpy.context.view_layer.update(); return dict(lines=["The scene has a sun, a moon and a sky now. " + t], time=c["time"])


def licmd_time(q):
    sc = li_scene(q); c = li_ctrl(sc)
    if c.animation_data and c.animation_data.action:
        c.animation_data.action = None
    c["time"] = float(q["time"]); c.update_tag(); t = li_apply(sc); bpy.context.view_layer.update(); return dict(lines=["It is %05.2f now. " % q["time"] + t])


def licmd_animate(q):
    sc = li_scene(q); c = li_ctrl(sc); li_apply(sc); A, B = q["frames"]
    if c.animation_data and c.animation_data.action:
        c.animation_data.action = None
    for f, v in ((A, q["start"]), (B, q["end"])):
        c["time"] = float(v); c.keyframe_insert('["time"]', frame=f)
    act = c.animation_data.action
    for fc in act.layers[0].strips[0].channelbags[0].fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    sc.frame_set(sc.frame_current); return dict(lines=["The hour goes from %g to %g between frame %d and frame %d." % (q["start"], q["end"], A, B)])


def li_lamp_mesh():
    me = bpy.data.meshes.get("street_lamp")
    if me:
        return me
    V, F, M = [], [], []

    def taper(z0, z1, a, b, m, x=0.0, y=0.0):
        n = len(V); V.extend((x + sx * r, y + sy * r, z) for z, r in ((z0, a), (z1, b)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))); F.extend(tuple(n + i for i in f) for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))); M.extend([m] * 6)
    taper(-.5, .22, .17, .14, 2); taper(.22, 2.25, .065, .05, 0); taper(2.25, 2.30, .13, .13, 1); taper(2.31, 2.60, .070, .095, 3); taper(2.61, 2.65, .16, .16, 1); taper(2.65, 2.82, .15, .02, 1)
    for x in (-1, 1):
        for y in (-1, 1):
            taper(2.30, 2.61, .012, .014, 1, x * .115, y * .115)
    me = bpy.data.meshes.new("street_lamp"); me.from_pydata(V, [], F)
    for m in (li_material("lamp_wood", (.085, .045, .022)), li_material("lamp_iron", (.035, .035, .04)), li_material("lamp_stone", (.22, .22, .23)), li_material("lamp_glow", (.75, .60, .35), True)):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", M); me.update(); return me


def licmd_lamp(q):
    """Street lamps at the given places, on the ground, off the roads and out of the way of walkers."""
    sc = li_scene(q); li_ctrl(sc); dep = bpy.context.evaluated_depsgraph_get(); col = bpy.data.collections[COL]; spots = []; bad = []
    ways = [(o.name, json.loads(o["character"])["pts"]) for o in sc.objects if "character" in o]
    for x, y in q["at"]:
        z = None; o0 = Vector((x, y, 60)); why = None
        hit, p, _, _, ob, _ = sc.ray_cast(dep, o0, Vector((0, 0, -1)))
        if not hit:
            why = "there is no ground"
        elif ob.name != q["reg"]["terrain"]:
            why = "%s is there" % ob.name
        else:
            z = p.z
            for a in range(8):                                       # free on all sides at knee height and above
                d = Vector((math.cos(a * math.pi / 4), math.sin(a * math.pi / 4), 0)); h2, _, _, _, o2, _ = sc.ray_cast(dep, Vector((x, y, z + .8)), d, distance=.45)
                if h2:
                    why = "%s is too near" % o2.name
            for n, P in ways:
                if any((Vector(p1[:2]) - Vector((x, y))).length < .8 for p1 in P):
                    why = "%s walks there" % n
        bad.append("%g %g: %s" % (x, y, why)) if why else spots.append((x, y, z))
    if bad:
        raise Stop("No lamp was placed. " + "; ".join(bad))
    me = li_lamp_mesh(); names = []
    for x, y, z in spots:
        k = 1
        while "lamp_%02d" % k in bpy.data.objects:
            k += 1
        n = "lamp_%02d" % k; o = bpy.data.objects.new(n, me); col.objects.link(o); o.location = (x, y, z); o.rotation_euler.z = (k * 37 % 90) * math.pi / 180; L = bpy.data.lights.new(n + "_light", "POINT"); L.color = (1, .58, .22); L.shadow_soft_size = .12; lo = bpy.data.objects.new(n + "_light", L); col.objects.link(lo); lo.parent = o; lo.location = (0, 0, 2.45); lo["power"] = 90.0; li_drive(L, "energy", "90*n", n="lamps"); names.append(n)
    bpy.context.view_layer.update(); return dict(lines=["Placed: " + ", ".join(names)])


def licmd_unlamp(q):
    sc = li_scene(q); miss = [n for n in q["names"] if n not in sc.objects or not n.startswith("lamp_") or n.endswith("_light")]
    if miss:
        raise Stop("There is no street lamp '%s'. Lamps: %s" % (miss[0], ", ".join(sorted(o.name for o in sc.objects if o.name.startswith("lamp_") and not o.name.endswith("_light"))) or "none"))
    for n in q["names"]:
        l = bpy.data.objects.get(n + "_light"); d = l.data if l else None; bpy.data.objects.remove(bpy.data.objects[n])
        if l:
            bpy.data.objects.remove(l); bpy.data.lights.remove(d)
    return dict(lines=["Removed: " + ", ".join(q["names"])])


def licmd_info(q):
    sc = li_scene(q); c = li_ctrl(sc); a = c.animation_data and c.animation_data.action
    return dict(lines=["%s: %05.2f o'clock%s. Day %.2f, lamps %.2f. Street lamps: %s" % (sc.name, c["time"], " (moves with the frames)" if a else "", c["day"], c["lamps"], ", ".join(sorted("%s (%.0f %.0f)" % (o.name, o.location.x, o.location.y) for o in sc.objects if o.name.startswith("lamp_") and not o.name.endswith("_light"))) or "none")])


def licmd_remove(q):
    """Everything back to how it was before setup."""
    sc = li_scene(q); c = li_ctrl(sc); old = bpy.data.worlds.get(c.get("old_world", ""))
    for m in bpy.data.materials:
        if m.name.startswith("kit_glass_") and m.node_tree and any(x.name.startswith("dn_") for x in m.node_tree.nodes):
            [f and m.node_tree.animation_data.drivers.remove(f) for f in list(m.node_tree.animation_data.drivers if m.node_tree.animation_data else ())]; [m.node_tree.nodes.remove(x) for x in list(m.node_tree.nodes) if x.name.startswith("dn_")]; b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"); b.inputs["Emission Strength"].default_value = 0; m.node_tree.links.new(b.outputs[0], next(x for x in m.node_tree.nodes if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
    for o in sc.objects:
        if o.type == "LIGHT" and "power" in o and COL not in [x.name for x in o.users_collection]:
            o.data.driver_remove("energy"); o.data.energy = o["power"]; del o["power"]
    sc.world = old; col = bpy.data.collections[COL]
    for o in list(col.objects):
        d = o.data if o.type == "LIGHT" else None; bpy.data.objects.remove(o); d and bpy.data.lights.remove(d)
    bpy.data.collections.remove(col); w = bpy.data.worlds.get(WORLD); w and bpy.data.worlds.remove(w); col = bpy.data.collections.get("Room_Light")
    for o in list(col.objects) if col else ():
        d, k = o.data, o.type; bpy.data.objects.remove(o); (bpy.data.lights if k == "LIGHT" else bpy.data.lightprobes).remove(d)
    col and bpy.data.collections.remove(col); return dict(lines=["The day and night lighting is gone. Street lamps too."])


def li_street(sc, terrain, at, far=15):
    """A free place at eye height from where the thing at `at` is seen best."""
    dep = bpy.context.evaluated_depsgraph_get(); te = sc.objects[terrain]; best = None

    def ground(x, y):
        hit, p, _, _ = te.ray_cast(te.matrix_world.inverted() @ Vector((x, y, 90)), te.matrix_world.inverted().to_3x3() @ Vector((0, 0, -1))); return (te.matrix_world @ p).z if hit else 0.0
    a = Vector((at[0], at[1], ground(*at) + 3.2))
    for k in range(24):
        for r in (far, far * .75):
            w = k * math.pi / 12; e = Vector((at[0] + math.cos(w) * r, at[1] + math.sin(w) * r, 0)); e.z = ground(e.x, e.y) + 2.0
            if sc.ray_cast(dep, e, Vector((0, 0, 1)))[0]:
                continue
            seen = [sc.ray_cast(dep, e, (a + s - e).normalized()) for s in (Vector((0, 0, 0)), Vector((0, 0, -1.5)), Vector((-math.sin(w), math.cos(w), 0)) * 3, Vector((math.sin(w), -math.cos(w), 0)) * 3)]; d = min((h[1] - e).length if h[0] else 40 for h in seen); front = any(h[0] and h[4].name.split("_")[-1].startswith(("door", "porch")) for h in seen); v = min(d, r * .75) + 3 * front + r * .05
            if best is None or v > best[0]:
                best = (v, e, a)
    return (tuple(best[1]), tuple(best[2])) if best else ((at[0] - far, at[1] + far, 12), tuple(a))


def licmd_shot(q):
    """Pictures with the real light of the scene. All settings are put back."""
    sc = li_scene(q); c = li_ctrl(sc); r = sc.render; keep = (sc.camera, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.image_settings.file_format, sc.eevee.taa_render_samples, c["time"]); act = c.animation_data.action if c.animation_data else None
    cd = bpy.data.cameras.new("li_shot"); cam = bpy.data.objects.new("li_shot", cd); sc.collection.objects.link(cam); cd.clip_end = 600; cd.lens = 30
    V = [v if v[0] else li_street(sc, q["reg"]["terrain"], v[1]) for v in q["views"]]
    try:
        if act and q["hours"]:
            c.animation_data.action = None
        sc.camera = cam; r.resolution_x, r.resolution_y = q["res"]; r.resolution_percentage = 100; r.image_settings.file_format = "PNG"; sc.eevee.taa_render_samples = 24
        for i, h in enumerate(q["hours"] or [None]):
            if h is not None:
                c["time"] = float(h); c.update_tag(); bpy.context.view_layer.update()
            for j, (e, a) in enumerate(V):
                cam.location = e; cam.rotation_euler = (Vector(a) - Vector(e)).to_track_quat("-Z", "Y").to_euler(); r.filepath = "%s_%d_%d.png" % (q["out"], i, j); bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        bpy.data.objects.remove(cam); bpy.data.cameras.remove(cd); sc.camera, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.image_settings.file_format, sc.eevee.taa_render_samples = keep[:7]; c["time"] = keep[7]
        if act:
            c.animation_data.action = act
        c.update_tag(); bpy.context.view_layer.update()
    return dict(lines=[])


def li_panes(sc):
    """Every window pane of the kit buildings: object, middle, size, direction out of the glass."""
    out = []
    for o in sc.objects:
        if o.type != "MESH" or not any(m and m.name.startswith("kit_glass_") for m in o.data.materials):
            continue
        me = o.data; G = {i for i, m in enumerate(me.materials) if m and m.name.startswith("kit_glass_")}; up = list(range(len(me.vertices)))

        def root(i):
            while up[i] != i:
                up[i] = up[up[i]]; i = up[i]
            return i
        F = [p for p in me.polygons if p.material_index in G]
        for p in F:
            for v in p.vertices[1:]:
                up[root(v)] = root(p.vertices[0])
        B = {}
        for p in F:
            B.setdefault(root(p.vertices[0]), []).append(p)
        for ps in B.values():
            big = max(ps, key=lambda p: p.area); n = (o.matrix_world.to_3x3() @ big.normal).normalized(); V = [o.matrix_world @ me.vertices[v].co for p in ps for v in p.vertices]; side = Vector((0, 0, 1)).cross(n)
            if side.length < .5:
                continue
            side.normalize(); S = [v.dot(side) for v in V]; Z = [v.z for v in V]; c = sum(V, Vector()) / len(V); c += side * ((max(S) + min(S)) / 2 - c.dot(side)); c.z = (max(Z) + min(Z)) / 2; out.append((o, c, max(S) - min(S), max(Z) - min(Z), n))
    return out




def li_open_lamps():
    """The head of a street lamp must not hold back its own light."""
    for n in ("lamp_glow", "lamp_iron"):
        m = bpy.data.materials.get(n)
        if m is None or "dn_through" in m.node_tree.nodes:
            continue
        nt = m.node_tree; out = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"); src = out.inputs["Surface"].links[0].from_socket; y = nt.nodes.new("ShaderNodeMixShader"); y.name = "dn_through"; z = nt.nodes.new("ShaderNodeBsdfTransparent"); s = nt.nodes.new("ShaderNodeLightPath"); nt.links.new(s.outputs["Is Shadow Ray"], y.inputs[0]); nt.links.new(src, y.inputs[1]); nt.links.new(z.outputs[0], y.inputs[2]); nt.links.new(y.outputs[0], out.inputs["Surface"]); m.use_transparent_shadow = True

def li_cozy(sc):
    """Colour and strength of the light in the rooms: golden daylight, lamps that also help by day."""
    col = bpy.data.collections.get("Room_Light"); H = set()
    for o in col.objects if col else ():
        H.add(o["house"])
        if o.type == "LIGHT":
            L = o.data; L.driver_remove("color"); L.color = (1, .7, .4); li_drive(L, "energy", "%.1f*(d+0.02)" % (36 * L.size * L.size_y), d="day")
            for i, e in ((1, "0.72-0.18*min(1,g)"), (2, "0.38-0.20*min(1,g)")):
                li_drive(L, "color", e, i, g="gold")
    for o in sc.objects:
        if o.type == "LIGHT" and o.data.type == "POINT" and "_light_" in o.name and o.name.split("_light_")[0] in H and not o.get("outside"):
            e = o.get("power", o.data.energy); o["power"] = e; li_drive(o.data, "energy", "%g*(0.45+0.45*n)" % e, n="lamps")


def li_rooms(sc, rooms):
    """Rooms without sky light. rooms: building -> names of its room objects. Daylight comes in at the panes."""
    col = bpy.data.collections.get("Room_Light") or bpy.data.collections.new("Room_Light")
    if col.name not in sc.collection.children:
        sc.collection.children.link(col)
    for o in [o for o in col.objects if o.get("house") in rooms]:
        d, t = o.data, o.type; bpy.data.objects.remove(o); (bpy.data.lights if t == "LIGHT" else bpy.data.lightprobes).remove(d)
    boxes = []; probes = []
    for h, R in rooms.items():
        for n in R:
            o = sc.objects.get(n)
            if o is None:
                continue
            B = [Vector(v) for v in o.bound_box]; lo = Vector([min(v[i] for v in B) for i in range(3)]); hi = Vector([max(v[i] for v in B) for i in range(3)]); boxes.append((h, o, lo, hi)); e = Vector((.45, .45, .3)); lo, hi = lo - e, hi + e; p = bpy.data.lightprobes.new("room_" + n, "VOLUME"); x = bpy.data.objects.new("room_" + n, p); col.objects.link(x); x["house"] = h; s = (hi - lo) / 2; x.matrix_world = o.matrix_world @ Matrix.Translation((hi + lo) / 2) @ Matrix.Diagonal((*s, 1)); p.resolution_x, p.resolution_y, p.resolution_z = [max(4, min(24, int(round(2 * v / .45)))) for v in s]
            p.capture_world = False; p.capture_indirect = False; p.capture_emission = False; p.bake_samples = 256; p.influence_distance = .05; x.hide_select = True; probes.append(x)
    k = 0; had = []
    for o, c, w, hh, n in li_panes(sc):
        for h, r, lo, hi in boxes:
            if not o.name.startswith(h + "_"):
                continue
            inv = r.matrix_world.inverted(); a = [inv @ (c + n * d) for d in (.35, -.35)]; ins = [all(lo[i] + .05 < q[i] < hi[i] - .05 for i in range(3)) for q in a]
            if ins[0] == ins[1] or any((c - x).length < .3 for x in had):
                continue
            had.append(c)
            d = n if ins[0] else -n; k += 1; L = bpy.data.lights.new("daylight_%s_%d" % (h, k), "AREA"); L.shape = "RECTANGLE"; L.size, L.size_y = w, hh; x = bpy.data.objects.new(L.name, L); col.objects.link(x); x["house"] = h; x.hide_select = True; x.location = c + d * .10; x.rotation_mode = "QUATERNION"; x.rotation_quaternion = d.to_track_quat("-Z", "Y"); L.use_shadow = True; L.spread = 2.5
            break
    li_cozy(sc)
    return probes, k


def li_bake(sc, probes):
    for x in probes:
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0], object=x, active_object=x, selected_objects=[x]):
            bpy.ops.object.lightprobe_cache_bake(subset="ACTIVE")


def licmd_rooms(q):
    sc = li_scene(q); li_ctrl(sc); t = time.time(); P, k = li_rooms(sc, q["rooms"]); bpy.context.view_layer.update(); keep = [(x, x.hide_select) for x in P]; act = bpy.context.view_layer.objects.active
    for x in P:
        x.hide_select = False; bpy.context.view_layer.objects.active = x; li_bake(sc, [x]); x.hide_select = True
    bpy.context.view_layer.objects.active = act; return dict(lines=["%d rooms are dark now, %d windows let the day in (%.0f s)." % (len(P), k, time.time() - t)])


def li_main(q):
    try:
        if bpy.context.mode != "OBJECT":
            raise Stop("Blender is in %s mode. Press Tab in Blender to leave it, then try again." % bpy.context.mode)
        r = dict(ok=True, **globals()["licmd_" + q["cmd"]](q))
        if q["cmd"] not in ("info", "shot"):
            try:
                bpy.ops.ed.undo_push(message="lighting: " + q["cmd"])
            except RuntimeError:
                pass
    except Stop as e:
        r = dict(ok=False, lines=[str(e)])
    except Exception:
        r = dict(ok=False, lines=["Internal error:\n" + traceback.format_exc()])
    print("@@WM@@" + json.dumps(r) + "@@END@@")


world_move = li_main                                             # the sender calls world_move(...)
