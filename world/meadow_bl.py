# Runs inside Blender after world_move_bl.py. Sent there by meadow.py; do not run it directly.
import random
TILE = 25.0
GREEN = [((.07, .19, .03), (.17, .38, .06)), ((.09, .21, .03), (.24, .42, .06)), ((.05, .17, .04), (.12, .32, .07)), ((.13, .22, .03), (.33, .42, .08))]
PETAL = dict(daisy=((.90, .88, .80), (.85, .55, .06)), buttercup=((.90, .62, .05), (.70, .36, .03)), poppy=((.72, .07, .04), (.06, .03, .03)), cornflower=((.10, .20, .72), (.05, .08, .35)))


def me_blade(T, x, y, a, h, w, lean, low, tip):
    c, s = math.cos(a), math.sin(a); T.append((((x - s * w, y + c * w, -.03), low), ((x + s * w, y - c * w, -.03), low), ((x + c * lean, y + s * lean, h), tip)))


def me_plant(kind, e, rng):
    """Triangles of one plant: three times (place, colour)."""
    T = []; low, tip = rng.choice(GREEN)
    if kind in ("tuft", "tall"):
        for i in range(5 if kind == "tuft" else 7):
            a = rng.uniform(0, 6.283); r = rng.uniform(0, .07); h = rng.uniform(.17, .32) if kind == "tuft" else rng.uniform(.38, .65); me_blade(T, r * math.cos(a), r * math.sin(a), a, h * e, .027, rng.uniform(.04, .15) * e, low, tip)
    elif kind == "pebble":
        k = rng.uniform(.03, .08) * e; g = rng.uniform(.26, .42); A = [(math.cos(i * 1.2566 + .3) * k * rng.uniform(.8, 1.2), math.sin(i * 1.2566 + .3) * k * rng.uniform(.7, 1.1), -.01) for i in range(5)]; top = (0, 0, k * .7)
        for i in range(5):
            c = [g * (.8 + .07 * i)] * 3; T.append(((A[i], c), (A[(i + 1) % 5], c), (top, c)))
    elif kind == "mushroom":
        for _ in range(rng.choice((1, 2, 3))):
            x, y = rng.uniform(-.12, .12), rng.uniform(-.12, .12); h = rng.uniform(.06, .12) * e; r = h * .62; cap = rng.choice(((.55, .06, .04), (.38, .20, .09))); W = (.80, .74, .62)
            for i in range(3):
                a, b = i * 2.094, (i + 1) * 2.094; P = [(x + math.cos(v) * r * .3, y + math.sin(v) * r * .3) for v in (a, b)]; T += [(((*P[0], -.02), W), ((*P[1], -.02), W), ((*P[1], h), W)), (((*P[0], -.02), W), ((*P[1], h), W), ((*P[0], h), W))]
            for i in range(6):
                a, b = i * 1.0472, (i + 1) * 1.0472; T.append((((x + math.cos(a) * r, y + math.sin(a) * r, h * .9), cap), ((x + math.cos(b) * r, y + math.sin(b) * r, h * .9), cap), ((x, y, h * 1.45), cap)))
    else:
        for i in range(3):
            a = rng.uniform(0, 6.283); me_blade(T, 0, 0, a, rng.uniform(.10, .18) * e, .02, .07, low, tip)
        for i in range(rng.choice((2, 3, 4))):
            a = rng.uniform(0, 6.283); r = rng.uniform(.03, .22); x, y = r * math.cos(a), r * math.sin(a); h = rng.uniform(.18, .36) * e; me_blade(T, x, y, a, h, .012, .02, low, low); x += .02 * math.cos(a); y += .02 * math.sin(a)
            if kind == "lavender":
                for k in range(3):
                    z = h * (.6 + .2 * k); w = .042 - .008 * k; c = (.30 + .06 * k, .14 + .04 * k, .55 + .06 * k)
                    for t in (0, 2.094, 4.189):
                        T.append((((x + math.cos(t) * w, y + math.sin(t) * w, z), c), ((x + math.cos(t + 2.094) * w, y + math.sin(t + 2.094) * w, z), c), ((x, y, z + h * .24), c)))
            else:
                p, m = PETAL[kind]; r = {"poppy": .085, "daisy": .072, "buttercup": .06, "cornflower": .065}[kind] * e; n = 5; q = rng.uniform(0, 6.283); tx, ty = rng.uniform(-.3, .3), rng.uniform(-.3, .3); up = .4 if kind in ("poppy", "buttercup") else .12
                for i in range(n):
                    b = q + i * 6.283 / n; W = [(math.cos(b + d) * r * f, math.sin(b + d) * r * f) for d, f in ((-.55, .95), (.55, .95))]; T.append((((x, y, h), p), ((x + W[0][0], y + W[0][1], h + r * up + W[0][0] * tx + W[0][1] * ty), p), ((x + W[1][0], y + W[1][1], h + r * up + W[1][0] * tx + W[1][1] * ty), p)))
                for i in range(3):
                    b, b2 = q + i * 2.094, q + (i + 1) * 2.094; T.append((((x + math.cos(b) * r * .33, y + math.sin(b) * r * .33, h + r * .16), m), ((x + math.cos(b2) * r * .33, y + math.sin(b2) * r * .33, h + r * .16), m), ((x, y, h + r * .32), m)))
    return T


def me_material():
    m = bpy.data.materials.get("meadow_plants")
    if m is None:
        m = bpy.data.materials.new("meadow_plants"); m.use_nodes = True; nt = m.node_tree; b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"); a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = "Col"; nt.links.new(a.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 1; b.inputs["Specular IOR Level"].default_value = .1
    return m


def cmd_meadow(W, q):
    import numpy as np
    old = [o for o in bpy.data.objects if "detail" in o and o.name.startswith("meadow_")]; tiles = {}; made = []; count = {}
    for i, (k, x, y, z, r, e) in enumerate(q["plants"]):
        rng = random.Random(q["seed"] * 100003 + i); c, s = math.cos(r), math.sin(r); t = tiles.setdefault((int(x // TILE), int(y // TILE)), ([], [], [])); count[k] = count.get(k, 0) + 1; flat = k not in ("pebble", "mushroom")
        for tri in me_plant(k, e, rng):
            for p, col in tri:
                t[0].append((x + p[0] * c - p[1] * s, y + p[0] * s + p[1] * c, z + p[2])); t[1].append((*col, 1.0)); t[2].append(flat)
    col = bpy.data.collections.get("Meadow")
    if tiles and col is None:
        col = bpy.data.collections.new("Meadow"); W.sc.collection.children.link(col)
    for o in old:
        me = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    mat = me_material() if tiles else None
    for (i, j), (V, C, U) in sorted(tiles.items()):
        n = len(V); me = bpy.data.meshes.new("meadow_%d_%d" % (i, j)); me.from_pydata(V, [], [(a, a + 1, a + 2) for a in range(0, n, 3)]); me.color_attributes.new("Col", "BYTE_COLOR", "CORNER").data.foreach_set("color", np.array(C, "f").ravel()); me.materials.append(mat); me.update()
        N = np.empty(n, dtype=object); F = np.empty(n, "f"); FN = np.empty(n // 3 * 3, "f"); me.polygons.foreach_get("normal", FN); FN = np.repeat(FN.reshape(-1, 3), 3, 0); U = np.array(U); FN[U] = (0, 0, 1); me.normals_split_custom_set(FN.tolist())   # grass takes the light of the ground
        o = bpy.data.objects.new(me.name, me); o["detail"] = 1; o.hide_select = True; o.visible_shadow = False; col.objects.link(o); made.append(o)
    if col and not col.objects:
        bpy.data.collections.remove(col)
    bpy.context.view_layer.update(); return dict(lines=["Grown: " + ", ".join("%d %s" % (v, k) for k, v in sorted(count.items(), key=lambda x: -x[1])) + ". %d triangles in %d pieces (collection Meadow)." % (sum(len(o.data.polygons) for o in made), len(made)) if made else "All grass and flowers are gone."])
