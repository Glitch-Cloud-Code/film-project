# Runs inside Blender after world_move_bl.py, build_kit_bl.py and char_bl.py. Sent there by props.py; do not run it directly.
def prop_all(sc): return [o for o in sc.objects if "prop_model" in o]


def prop_rest(sc, x, y, top, skip):
    """The highest surface below `top` above the ground at x, y. So things lie on tables, not on roofs."""
    sc.view_layers[0].update(); dep = sc.view_layers[0].depsgraph; te = sc.objects.get("terrain"); g = None
    if te is not None and "dungeon" not in sc:
        m = te.matrix_world.inverted(); ok, p, _n, _i = te.ray_cast(m @ Vector((x, y, 200)), (m.to_3x3() @ Vector((0, 0, -1))).normalized()); g = (te.matrix_world @ p).z if ok else None
    elif "dungeon" in sc:
        g = 0.0
    if g is None:
        raise Stop("There is no ground at %.1f %.1f." % (x, y))
    z = g + top
    for _ in range(200):
        ok, p, n, _i, o, _m = sc.ray_cast(dep, Vector((x, y, z)), Vector((0, 0, -1)))
        if not ok:
            break
        if o.name not in skip and "detail" not in o and n.z > .5:
            return p.z, o.name
        z = p.z - .01
    return g, "terrain"


def ccmd_prop_add(q):
    sc = char_scene(q); col = bpy.data.collections.get("Props") or bpy.data.collections.new("Props")
    if col.name not in sc.collection.children:
        sc.collection.children.link(col)
    made = []; lines = []; sc.view_layers[0].update(); c = q["items"][0]; base = prop_rest(sc, *q["at"], c["top"], set()); left = q["count"]; spots = []
    for d in q["items"]:                                          # a group stays on the surface of its middle
        z, on = prop_rest(sc, d["x"], d["y"], d["top"], set())
        if left and (on == base[1] or len(q["items"]) == 1) and (on == "terrain" or abs(z - base[0]) < .1):
            spots.append(dict(d, z=z, on=on)); left -= 1
    if left:
        raise Stop("Only %d of %d fit on %s there. Use a smaller --count, another --spread or a place more in the middle." % (len(spots), q["count"], base[1]))
    for k in {d["model"] for d in q["items"]}:                    # a model that was made again is loaded again
        me = bpy.data.meshes.get("kitmodel_" + k)
        if me and not me.users:
            bpy.data.meshes.remove(me)
    for d in spots:
        z, on = d["z"], d["on"]; n = 1
        while "prop_%s_%d" % (d["model"], n) in bpy.data.objects:
            n += 1
        o = bpy.data.objects.new("prop_%s_%d" % (d["model"], n), kit_model(dict(model=d["model"], file=d["file"], id=d["model"]))); col.objects.link(o); M = Matrix.Rotation(math.radians(d["turn"]), 4, "Z") @ Matrix.Rotation(math.radians(d["lie"]), 4, "X") @ Matrix.Scale(d["scale"], 4); lo = min((M @ Vector(c)).z for c in o.bound_box); o.matrix_world = Matrix.Translation((d["x"], d["y"], z - lo)) @ M; o["prop_model"] = d["model"]; made.append(o.name); lines.append("%s at %.2f %.2f, height %.2f, on %s" % (o.name, d["x"], d["y"], z, on))
    sc.view_layers[0].update(); return dict(lines=lines, made=made)



def ccmd_prop_wall(q):
    """Long thin props lean on the nearest wall, the others stand close to it."""
    sc = char_scene(q); sc.view_layers[0].update(); dep = sc.view_layers[0].depsgraph; A = {o.name: o for o in prop_all(sc)}; bad = [n for n in q["names"] if n not in A]; L = []
    if bad:
        raise Stop("There is no placed prop '%s'. Use `list`." % bad[0])
    small = {o.name for o in sc.objects if "prop_model" in o or "character" in o or "char_part" in o or "detail" in o or "landscape" in o}

    def ray(p, d, far):
        s = p.copy(); left = far
        while left > 0:
            ok, h, n, _i, o, _m = sc.ray_cast(dep, s, d, distance=left)
            if not ok:
                return None
            if o.name not in small and abs(n.z) < .4:
                return (h - p).length, n, o.name
            left -= (h - s).length + .01; s = h + d * .01
        return None
    te = sc.objects["terrain"]; inv = te.matrix_world.inverted()

    def ground(x, y):
        ok, p, _n, _i = te.ray_cast(inv @ Vector((x, y, 200)), Vector((0, 0, -1))); return (te.matrix_world @ p).z
    done = []
    for name in q["names"]:
        o = A[name]; c = o.matrix_world.translation.copy(); s = o.matrix_world.to_scale().x; B = [Vector(b) * s for b in o.bound_box]; lo = Vector([min(b[i] for b in B) for i in range(3)]); hi = Vector([max(b[i] for b in B) for i in range(3)]); tall = hi.z - lo.z; thin = max(hi.x - lo.x, hi.y - lo.y) < tall * .4; low = c.copy(); low.z = ground(c.x, c.y) + .3; best = None
        for k in range(48):
            d = Vector((math.cos(k * math.pi / 24), math.sin(k * math.pi / 24), 0)); h = ray(low, d, 5)
            if not h or any(w in h[2] for w in ("door", "step", "porch", "window", "path", "ramp")):
                continue
            n = Vector((h[1].x, h[1].y, 0)).normalized(); n = -n if n.dot(d) > 0 else n; w = low + d * h[0]; r = (hi.x - lo.x if not thin else .25) / 2; half = (.17 if thin else (hi.y - lo.y) / 2 + .03); spot = w + n * half; gapok = all((spot.xy - e.xy).length > r + f + .04 for e, f in done)
            hs = [ray(Vector((spot.x, spot.y, low.z + .0)) + n * .3 + Vector((-n.y, n.x, 0)) * t, -n, 2) for t in (-r, r)]
            if gapok and all(x and abs(x[0] - .3 - half) < .06 and not any(z in x[2] for z in ("door", "step", "porch")) for x in hs) and (best is None or h[0] < best[0]):
                best = (h[0], spot, n, h[2], r)
        if best is None:
            L.append("%s: no free wall within 5 m, not moved" % name); continue
        _, spot, n, wall, r = best; z = ground(spot.x, spot.y)
        if thin:
            up = ray(Vector((spot.x, spot.y, z + tall * .93)), -n, 1.5); reach = up[0] if up else .17; ang = math.asin(min(.6, max(.05, (reach - .02) / tall))); top = [Vector(v.co) * s for v in o.data.vertices if v.co.z * s > hi.z - .03]; m = sum(top, Vector()) / len(top); own = math.atan2(math.hypot(m.x, m.y), tall); turn = math.atan2(-n.y, -n.x) - math.atan2(m.y, m.x); ax = Vector((n.y, -n.x, 0)); M = Matrix.Rotation(ang - own, 4, ax) @ Matrix.Rotation(turn, 4, "Z")
            if (M @ m).dot(-n) < (Matrix.Rotation(own - ang, 4, ax) @ Matrix.Rotation(turn, 4, "Z") @ m).dot(-n) and ang > own:
                M = Matrix.Rotation(own - ang, 4, ax) @ Matrix.Rotation(turn, 4, "Z")
        else:
            M = Matrix.Rotation(math.atan2(n.y, n.x) + math.pi / 2, 4, "Z")
        M = M @ Matrix.Scale(s, 4); down = min((M @ Vector(b)).z for b in o.bound_box); o.matrix_world = Matrix.Translation((spot.x, spot.y, z - down - .01)) @ M; done.append((spot, r)); L.append("%s %s %s, moved %.1f m" % (name, "leans on" if thin else "stands at", wall, (spot.xy - c.xy).length)); sc.view_layers[0].update()
    return dict(lines=L)

def ccmd_prop_resize(q):
    sc = char_scene(q); sc.view_layers[0].update(); L = []
    for o in prop_all(sc):
        f = q["scale"].get(o["prop_model"], 1.0) / o.matrix_world.to_scale().x
        if abs(f - 1) < .02:
            continue
        lo = min((o.matrix_world @ Vector(c)).z for c in o.bound_box); p = o.matrix_world.translation.copy(); p.z = lo; o.matrix_world = Matrix.Translation(p) @ Matrix.Scale(f, 4) @ Matrix.Translation(-p) @ o.matrix_world; L.append("%s x %.2f" % (o.name, f))
    sc.view_layers[0].update(); return dict(lines=L or ["All props have their real size."])


def ccmd_prop_remove(q):
    sc = char_scene(q); A = {o.name: o for o in prop_all(sc)}; bad = [n for n in q["names"] if n not in A]
    if bad:
        raise Stop("There is no placed prop '%s'. Use `list`." % bad[0])
    for n in q["names"]:
        me = A[n].data; bpy.data.objects.remove(A[n])
        if not me.users:
            bpy.data.meshes.remove(me)
    return dict(lines=["Removed: " + ", ".join(q["names"])])


def ccmd_prop_list(q): return dict(lines=["%-26s at %.1f %.1f" % (o.name, *o.matrix_world.translation.xy) for o in sorted(prop_all(char_scene(q)), key=lambda o: o.name)] or ["No placed props."])


def ccmd_prop_picture(q):
    src = char_scene(q); x, y = q["at"]; r = q["wide"]; z = prop_rest(src, x, y, q["top"], set())[0]; sc, cam, data = tmp_scene("props_view", samples=12); still = []
    try:
        for o in src.objects:
            if o.type == "MESH" and not o.hide_render and not (o.parent and "character" in o.parent) and (o.name == "terrain" or (o.matrix_world.translation.xy - Vector((x, y))).length < 60 or max(o.dimensions) > 20):
                sc.collection.objects.link(o)
        still = char_freeze(src, sc, src.frame_current, []); sc.render.resolution_x, sc.render.resolution_y = 640, 440; cam.data.lens = 32; c = Vector((x, y, z + .15)); W = Walker(src, .1, .2, (), (x - 15, y - 15, x + 15, y + 15)); S = []
        for k in range(0, 360, 30):
            d = Vector((math.cos(math.radians(k)), math.sin(math.radians(k)), .55)).normalized(); h = W.ray(c + Vector((0, 0, .3)), d, r * 1.6); S.append((r * 1.6 if h is None else (h[0] - c).length - .2, k, d))
        S.sort(key=lambda s: -s[0]); two = [S[0], max(S, key=lambda s: s[0] + min(abs(s[1] - S[0][1]), 360 - abs(s[1] - S[0][1])) / 90 * r)]
        for i, (L, k, d) in enumerate(two):
            aim(cam, c + d * max(L, .6), c); sc.render.filepath = "%s_%d.png" % (q["out"], i); bpy.ops.render.render(write_still=True, scene=sc.name)
    finally:
        for o in still:
            me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
        tmp_end(sc, data)
    return dict(lines=[])


def ccmd_prop_snapshot(q):
    bpy.ops.wm.save_as_mainfile(filepath=q["path"], copy=True, compress=True); return dict(lines=["Copy written: %s (%.1f MB). The open file is still not saved." % (q["path"], os.path.getsize(q["path"]) / 1e6)])
