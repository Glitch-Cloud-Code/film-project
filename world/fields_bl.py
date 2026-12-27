# Runs inside Blender after build_kit_bl.py and meadow_bl.py. Sent there by fields.py; do not run it directly.
def fl_ball(T, x, y, z, r, h, cols, rng, n=8, rib=0.0):
    R = [(0, 0.0), (.72, .16), (1, .5), (.74, .86), (0, 1.0)]; q = rng.uniform(0, 6.283); P = [[(x + math.cos(q + i * 6.283 / n) * r * a * (1 - rib * (i % 2)), y + math.sin(q + i * 6.283 / n) * r * a * (1 - rib * (i % 2)), z + h * b) for i in range(n)] for a, b in R]
    for k in range(4):
        for i in range(n):
            j = (i + 1) % n; c = cols[(i // 2 + k) % len(cols)]
            if k < 3:
                T.append(((P[k][i], c), (P[k + 1][j], c), (P[k + 1][i], c)))
            if k:
                T.append(((P[k][i], c), (P[k][j], c), (P[k + 1][j], c)))


def fl_leaf(T, x, y, z, a, length, w, up, col, tip):
    c, s = math.cos(a), math.sin(a); m = length * .55; A = (x, y, z); L = (x + c * m - s * w, y + s * m + c * w, z + up); R = (x + c * m + s * w, y + s * m - c * w, z + up); E = (x + c * length, y + s * length, z + up * .75); T += [((A, col), (R, col), (L, tip)), ((L, tip), (R, col), (E, tip))]


def fl_plant(kind, e, rng):
    T = []
    if kind == "wheat":
        for _ in range(5):
            a = rng.uniform(0, 6.283); r = rng.uniform(.02, .13); x, y = r * math.cos(a), r * math.sin(a); h = rng.uniform(.62, .84) * e; l = rng.uniform(.03, .10); me_blade(T, x, y, a, h, .012, l, (.30, .27, .06), (.58, .42, .11)); x += l * math.cos(a); y += l * math.sin(a); g = rng.choice(((.72, .48, .11), (.62, .40, .09), (.80, .57, .17)))
            for t in (0, 2.094, 4.189):
                T.append((((x + math.cos(t) * .026, y + math.sin(t) * .026, h * .86), g), ((x + math.cos(t + 2.094) * .026, y + math.sin(t + 2.094) * .026, h * .86), g), ((x + l * .5 * math.cos(a), y + l * .5 * math.sin(a), h * 1.14), g)))
    elif kind == "cabbage":
        for i in range(6):
            fl_leaf(T, 0, 0, 0, i * 1.047 + rng.uniform(-.2, .2), .27 * e, .10 * e, .09 * e, (.10, .26, .08), (.22, .42, .16))
        fl_ball(T, 0, 0, .0, .125 * e, .2 * e, ((.30, .50, .17), (.36, .56, .22), (.26, .45, .15)), rng, 6)
    elif kind == "pumpkin":
        fl_ball(T, 0, 0, -.02, rng.uniform(.17, .27) * e, rng.uniform(.24, .33) * e, ((.72, .24, .03), (.62, .19, .02), (.78, .30, .04)), rng, 10, .1); me_blade(T, 0, 0, .4, .40 * e, .03, .05, (.16, .20, .05), (.20, .26, .06))
        for i in range(6):
            a = rng.uniform(0, 6.283); r = rng.uniform(.2, .5); fl_leaf(T, r * math.cos(a), r * math.sin(a), .02, a + rng.uniform(-.9, .9), .26 * e, .11 * e, .10, (.07, .20, .05), (.15, .32, .08))
    elif kind == "carrot":
        fl_ball(T, 0, 0, -.03, .035, .06, ((.80, .28, .04),), rng, 5)
        for i in range(7):
            me_blade(T, 0, 0, i * .9, rng.uniform(.18, .30) * e, .02, rng.uniform(.06, .15), (.07, .24, .05), (.20, .46, .10))
    elif kind == "leek":
        for t in (0, 2.094, 4.189):
            w = .025; p, q = [(math.cos(v) * w, math.sin(v) * w) for v in (t, t + 2.094)]; c = (.72, .75, .56); T += [(((*p, -.02), c), ((*q, -.02), c), ((*q, .15), c)), (((*p, -.02), c), ((*q, .15), c), ((*p, .15), c))]
        for i in range(5):
            fl_leaf(T, 0, 0, .13, (i % 2) * 3.14 + rng.uniform(-.35, .35), rng.uniform(.14, .24) * e, .025, rng.uniform(.12, .26) * e, (.08, .24, .12), (.18, .38, .20))
    return T


def fl_box(V, F, U, a, b, w, h):
    """A beam from a to b."""
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); s = d.cross(Vector((0, 0, 1))); s = s.normalized() if s.length > .1 else Vector((1, 0, 0)); t = s.cross(d); n = len(V); V += [tuple(p + s * i * w / 2 + t * j * h / 2) for p in (a, b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; L = (b - a).length
    for f, l, k in (((0, 1, 5, 4), L, w), ((1, 2, 6, 5), L, h), ((2, 3, 7, 6), L, w), ((3, 0, 4, 7), L, h), ((3, 2, 1, 0), w, h), ((4, 5, 6, 7), w, h)):
        F.append(tuple(n + i for i in f)); U += [(0, 0), (0, k / 2), (l / 2, k / 2), (l / 2, 0)]


def cmd_field(W, q):
    f = q["field"]; n = q["name"]; mine = [o for o in bpy.data.objects if o.name in q["old"]]; gone = [o.name for o in mine]; cols = {c for o in mine for c in o.users_collection}; made = []
    if f:
        taken = [x for x in (n, n + "_fence", n + "_crop") if x in bpy.data.objects and x not in gone]
        if taken:
            raise Stop("The name %s is used by another object." % taken[0])
        col = bpy.data.collections.get("Fields") or bpy.data.collections.new("Fields")
        if col.name not in W.sc.collection.children:
            W.sc.collection.children.link(col)
    for o in mine:
        me = o.data; bpy.data.objects.remove(o)
        if me and not me.users:
            bpy.data.meshes.remove(me)
    for c in cols:
        if not c.objects and not c.children and c.name.startswith("Field_"):
            bpy.data.collections.remove(c)
    if f:
        def add(name, V, F, U, mat):
            me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.uv_layers.new(name="UVMap").data.foreach_set("uv", [x for p in U for x in p]); me.materials.append(mat); me.update(); o = bpy.data.objects.new(name, me); col.objects.link(o); made.append(o)
        add(n, f["verts"], f["faces"], f["uv"], kit_material(q["mats"]["earth:#6f4f33"])); V, F, U = [], [], []; rng = random.Random(n); up = lambda p, h: (p[0], p[1], p[2] + h)
        for p in f["posts"]:
            fl_box(V, F, U, up(p, -.3), up(p, 1.0 + rng.uniform(-.05, .08)), .13, .13)
        for a, b in f["rails"]:
            for h in (.42, .80):
                fl_box(V, F, U, up(a, h + rng.uniform(-.03, .03)), up(b, h + rng.uniform(-.03, .03)), .05, .10)
        a, b = [Vector(p) for p in f["gate"]]; d = (b - a); d.z = 0; d.normalize(); o = Vector((d.y, -d.x, 0)); e = a + (d * .45 + o * .9).normalized() * 1.45; e.z = a.z                 # the gate stands open
        for h in (.35, .60, .85):
            fl_box(V, F, U, up(a, h), up(e, h), .04, .09)
        fl_box(V, F, U, up(e, .28), up(e, .95), .06, .06); fl_box(V, F, U, up(a, .35), up(e, .85), .035, .07); add(n + "_fence", V, F, U, kit_material(q["mats"]["wood_mid"]))
        if f["plants"]:
            V, C = [], []
            for i, (k, x, y, z, r, s) in enumerate(f["plants"]):
                c, w = math.cos(r), math.sin(r)
                for t in fl_plant(k, s, random.Random("%s%d" % (n, i))):
                    for p, g in t:
                        V.append((x + p[0] * c - p[1] * w, y + p[0] * w + p[1] * c, z + p[2])); C.append((*g, 1.0))
            me = bpy.data.meshes.new(n + "_crop"); me.from_pydata(V, [], [(i, i + 1, i + 2) for i in range(0, len(V), 3)]); me.color_attributes.new("Col", "BYTE_COLOR", "CORNER").data.foreach_set("color", [x for g in C for x in g]); me.materials.append(me_material()); me.update(); o = bpy.data.objects.new(n + "_crop", me); col.objects.link(o); made.append(o)
    bpy.context.view_layer.update(); return dict(gone=gone, made=[o.name for o in made], lines=["%s: %s, %d plants, %d triangles." % (n, "made" if f else "removed", len(f["plants"]) if f else 0, sum(len(o.data.loop_triangles) or len(o.data.polygons) for o in made))])
