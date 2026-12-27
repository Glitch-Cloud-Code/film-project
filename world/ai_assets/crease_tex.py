"""Texture a generated prop by its sculpted creases. Full guide: CREASE_TEX.md

    python crease_tex.py look  bed         numbered patch map + starter spec
    python crease_tex.py split bed 7       cut patch 7 into smaller patches
    python crease_tex.py paint bed         paint, export, render, check

System Python (numpy, networkx, opencv). Only `paint` needs Blender open with
the BlenderMCP addon; it works in a temporary scene and removes it afterwards.
"""
import argparse, collections, heapq, json, os, socket, struct, sys, tempfile
import cv2
import networkx as nx
import numpy as np
from networkx.algorithms.flow import boykov_kolmogorov

SRC = os.path.dirname(os.path.abspath(__file__))
SPECS = os.path.join(SRC, "crease_specs")
QA = os.path.join(SRC, "qa")
DEFAULTS = {"color": "#808080", "shade": [0.9, 1.03], "ao": 0.5, "rough": 0.85, "metal": 0.0, "glow": 0.0, "bands": []}


def die(msg):
    print("ERROR: " + msg)
    sys.exit(1)


# ---------------------------------------------------------------- mesh
def load_mesh(name):
    path = os.path.join(SRC, "gen_%s.glb" % name)
    if not os.path.exists(path):
        die("no such prop: %s" % path)
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    g, data = json.loads(b[20:20 + n]), b[28 + n:]

    def acc(i):
        a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]
        t = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
        k = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        return np.frombuffer(data, t, a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
    p = g["meshes"][0]["primitives"][0]
    V = acc(p["attributes"]["POSITION"]).astype(float); F = acc(p["indices"]).reshape(-1, 3).astype(int)
    V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)                     # y-up -> z-up
    F = F[np.sort(np.unique(np.sort(F, 1), axis=0, return_index=True)[1])]   # drop duplicate faces
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    # drop floating debris left by the generator (under 0.1 % of the surface)
    G = nx.Graph(); G.add_nodes_from(np.unique(F).tolist())
    G.add_edges_from(F[:, :2].tolist()); G.add_edges_from(F[:, 1:].tolist())
    comp = np.zeros(len(V), int)
    for i, c in enumerate(nx.connected_components(G)):
        comp[list(c)] = i
    ar = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
    share = np.bincount(comp[F[:, 0]], ar) / ar.sum()
    F = F[share[comp[F[:, 0]]] > .001]
    used, inv = np.unique(F, return_inverse=True)
    V, F = V[used], inv.reshape(-1, 3)
    V = V - [(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, V[:, 2].min()]
    return V, F


class Mesh:
    def __init__(self, name):
        V, F = self.V, self.F = load_mesh(name)
        self.N, self.area = self.normals(V)
        self.c = V[F].mean(1); self.diag = float(np.linalg.norm(np.ptp(V, axis=0)))
        e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); f = np.tile(np.arange(len(F)), 3)
        o = np.lexsort((e[:, 1], e[:, 0])); e, f = e[o], f[o]
        m = (e[1:] == e[:-1]).all(1)
        self.a, self.b, self.k = f[:-1][m], f[1:][m], e[:-1][m]
        self.L = np.linalg.norm(V[self.k[:, 0]] - V[self.k[:, 1]], axis=1)
        ang = np.degrees(np.arccos(np.clip((self.N[self.a] * self.N[self.b]).sum(1), -1, 1)))
        groove = ((self.c[self.b] - self.c[self.a]) * self.N[self.a]).sum(1) > 0
        self.crease = np.where(groove, ang, ang * .45)               # grooves count more than ridges

    def normals(self, V):
        F = self.F; n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); l = np.linalg.norm(n, axis=1)
        return n / np.maximum(l, 1e-12)[:, None], l / 2


def merge_patches(M, faces, target):
    """Join faces into `target` patches, weakest crease first."""
    idx = -np.ones(len(M.F), int); idx[faces] = np.arange(len(faces)); n = len(faces)
    ok = (idx[M.a] >= 0) & (idx[M.b] >= 0)
    s = 1 - np.exp(-M.crease / 20)
    par = list(range(n)); A = (M.area[faces] / M.area.sum()).tolist(); nb = [{} for _ in range(n)]; ver = [0] * n
    for i, j, l, w in zip(idx[M.a[ok]].tolist(), idx[M.b[ok]].tolist(), M.L[ok].tolist(), (M.L * s)[ok].tolist()):
        if i != j:
            p = nb[i].get(j, (0, 0)); nb[i][j] = nb[j][i] = (p[0] + l, p[1] + w)

    def cost(i, j):
        l, w = nb[i][j]
        return (w / max(l, 1e-12) + .01) * min(A[i], A[j]) ** .5
    h = [(cost(i, j), i, j, 0, 0) for i in range(n) for j in nb[i] if i < j]; heapq.heapify(h); live = n
    while h and live > target:
        _, i, j, vi, vj = heapq.heappop(h)
        if par[i] != i or par[j] != j or ver[i] != vi or ver[j] != vj:
            continue
        if len(nb[i]) < len(nb[j]):
            i, j = j, i
        par[j] = i; A[i] += A[j]; ver[i] += 1; live -= 1
        for k, v in nb[j].items():
            del nb[k][j]
            if k != i:
                p = nb[i].get(k, (0, 0)); nb[i][k] = nb[k][i] = (p[0] + v[0], p[1] + v[1])
        nb[j] = {}
        for k in nb[i]:
            x, y = (i, k) if i < k else (k, i); heapq.heappush(h, (cost(x, y), x, y, ver[x], ver[y]))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    u, lab = np.unique([find(i) for i in range(n)], return_inverse=True)
    order = np.argsort(-np.bincount(lab, M.area[faces]), kind="stable"); rank = np.empty(len(u), int); rank[order] = np.arange(len(u))
    return rank[lab]                                                  # 0 = largest


# ---------------------------------------------------------------- drawing (no Blender)
VIEWS = [("front-right", (.8, -1, .8)), ("front-left", (-.8, -1, .8)), ("back-right", (.8, 1, .6)),
         ("top", (0, -.001, 1)), ("front", (0, -1, 0)), ("right", (1, 0, 0)),
         ("left", (-1, 0, 0)), ("back", (0, 1, 0)), ("bottom", (.3, -.5, -1))]


def draw_map(M, patch, out, size=560):
    rng = np.random.RandomState(4); K = patch.max() + 1
    hsv = np.stack([(np.arange(K) * 0.618 % 1) * 179, rng.randint(90, 200, K), rng.randint(190, 256, K)], 1).astype("u1")
    col = cv2.cvtColor(hsv[None], cv2.COLOR_HSV2BGR)[0].astype(float)
    ctr = (M.V.min(0) + M.V.max(0)) / 2; tiles = []; P = M.V[M.F] - ctr
    for nm, d in VIEWS:
        z = np.array(d, float); z /= np.linalg.norm(z); x = np.cross([0, 0, 1.], z); x /= np.linalg.norm(x); y = np.cross(z, x)
        u, v = P @ x, P @ y; sc = (size - 50) / max(np.ptp(u), np.ptp(v)); w = P @ z
        u = (u - (u.min() + u.max()) / 2) * sc + size / 2; v = size / 2 + 8 - (v - (v.min() + v.max()) / 2) * sc
        vis = np.flatnonzero(M.N @ z > 0.001)
        reach = np.maximum(np.ptp(u[vis], axis=1), np.ptp(v[vis], axis=1)); steps = np.ceil(reach * 1.6).astype(int) + 1
        buf = []
        for n in np.unique(steps):                                   # sample every visible triangle densely
            f = vis[steps == n]; i, j = np.mgrid[0:n + 1, 0:n + 1]; q = i + j <= n; i, j = i[q] / n, j[q] / n
            B = np.stack([1 - i - j, i, j], 1)
            buf.append(np.stack([(u[f] @ B.T).ravel(), (v[f] @ B.T).ravel(), (w[f] @ B.T).ravel(), np.repeat(f, len(B))], 1))
        buf = np.concatenate(buf); buf = buf[np.argsort(buf[:, 2], kind="stable")]
        px = np.clip(buf[:, 0].round().astype(int), 0, size - 1); py = np.clip(buf[:, 1].round().astype(int), 0, size - 1)
        ids = -np.ones((size, size), int); ids[py, px] = buf[:, 3].astype(int)      # nearest written last
        pid = np.where(ids >= 0, patch[ids], -1)
        light = np.array([.35, -.5, .8]) + .5 * z; light /= np.linalg.norm(light)
        lum = .45 + .55 * np.clip(M.N[ids] @ light, 0, 1)
        im = np.where(ids[..., None] >= 0, col[pid] * lum[..., None], 40)
        edge = np.zeros((size, size), bool); edge[:, 1:] |= pid[:, 1:] != pid[:, :-1]; edge[1:] |= pid[1:] != pid[:-1]
        im[edge] = 15; im = np.ascontiguousarray(im.astype("u1"))
        for p in np.unique(pid[pid >= 0]):
            m = np.pad((pid == p).astype("u1"), 1); dist = cv2.distanceTransform(m, cv2.DIST_L2, 3)[1:-1, 1:-1]
            if dist.max() < 4:
                continue
            yy, xx = np.unravel_index(dist.argmax(), dist.shape); t = str(p + 1); fs = .6 if dist.max() > 11 else .45
            (tw, th), _ = cv2.getTextSize(t, 0, fs, 1); o = (int(xx - tw / 2), int(yy + th / 2))
            cv2.putText(im, t, o, 0, fs, (255, 255, 255), 4, cv2.LINE_AA); cv2.putText(im, t, o, 0, fs, (0, 0, 0), 1, cv2.LINE_AA)
        cv2.putText(im, nm, (8, 20), 0, .55, (255, 255, 255), 1, cv2.LINE_AA); tiles.append(im)
    cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 3]) for i in (0, 3, 6)]))


# ---------------------------------------------------------------- patches on disk
def patch_file(name):
    return os.path.join(SPECS, name + ".patches.npz")


def load_patches(name, M):
    if not os.path.exists(patch_file(name)):
        die("run `look %s` first" % name)
    with np.load(patch_file(name)) as d:
        p = d["patch"]
    if len(p) != len(M.F):
        die("the model changed since `look`; run `look %s --fresh`" % name)
    return p


def report(name, M, patch):
    lo, hi = M.V.min(0), M.V.max(0); print("patch  area%   x    y    z   (0-1 inside the model box)  faces")
    for p in range(patch.max() + 1):
        q = patch == p; w = M.area[q]; c = ((M.c[q] * w[:, None]).sum(0) / w.sum() - lo) / (hi - lo)
        n = (M.N[q] * w[:, None]).sum(0) / w.sum(); ax = np.abs(n).argmax()
        side = "mixed" if np.linalg.norm(n) < .5 else [("left", "right"), ("front", "back"), ("down", "up")][ax][int(n[ax] > 0)]
        print("%4d  %5.1f  %.2f %.2f %.2f   %s" % (p + 1, 100 * w.sum() / M.area.sum(), *c, side))
    out = os.path.join(QA, name + "_map.png"); draw_map(M, patch, out); print("MAP: " + out)
    for r in ("osrs_%s.png" % name, "%s.png" % name):
        if os.path.exists(os.path.join(SRC, "refs", r)):
            print("REFERENCE: " + os.path.join(SRC, "refs", r))


def cmd_look(a):
    os.makedirs(SPECS, exist_ok=True); M = Mesh(a.name); spec = os.path.join(SPECS, a.name + ".json")
    if a.fresh or not os.path.exists(patch_file(a.name)):
        patch = merge_patches(M, np.arange(len(M.F)), a.patches); np.savez_compressed(patch_file(a.name), patch=patch)
        if a.fresh and os.path.exists(spec):
            print("NOTE: patch numbers changed. Update the numbers in " + spec)
    patch = load_patches(a.name, M); report(a.name, M, patch)
    if not os.path.exists(spec):
        with open(spec, "w") as f:
            json.dump({"parts": {"main": {"patches": list(range(1, int(patch.max()) + 2)), **DEFAULTS}}}, f, indent=1)
    print("SPEC: " + spec)


def cmd_split(a):
    M = Mesh(a.name); patch = load_patches(a.name, M); f = np.flatnonzero(patch == a.patch - 1)
    if not len(f):
        die("patch %d does not exist" % a.patch)
    sub = merge_patches(M, f, a.into); top = patch.max()
    patch[f[sub > 0]] = top + sub[sub > 0]; np.savez_compressed(patch_file(a.name), patch=patch)
    print("patch %d was cut. New numbers: %s. Other numbers did not change." % (a.patch, list(range(top + 2, int(patch.max()) + 2))))
    report(a.name, M, patch)


# ---------------------------------------------------------------- paint
def hex_rgb(h, where):
    h = str(h).lstrip("#")
    try:
        assert len(h) == 6
        return [int(h[k:k + 2], 16) / 255 for k in (0, 2, 4)]
    except (ValueError, AssertionError):
        die("%s: color must look like \"#a08050\"" % where)


def read_spec(name, count):
    path = os.path.join(SPECS, name + ".json")
    if not os.path.exists(path):
        die("run `look %s` first" % name)
    try:
        parts = json.load(open(path))["parts"]
    except (ValueError, KeyError) as e:
        die("%s is not valid: %r" % (path, e))
    owner = {}; out = []
    for i, (pn, p) in enumerate(parts.items()):
        bad = set(p) - set(DEFAULTS) - {"patches"}
        if bad:
            die("part '%s' has unknown keys %s. Allowed: patches, %s" % (pn, sorted(bad), ", ".join(DEFAULTS)))
        q = {**DEFAULTS, **p}; q["rgb"] = hex_rgb(q["color"], "part '%s'" % pn); bands = []
        for t in q["bands"]:
            if not {"from", "to", "color"} <= set(t) <= {"from", "to", "color", "metal", "rough"} or not 0 <= t["from"] < t["to"] <= 1:
                die("part '%s': a band needs from < to (0-1 of the model height) and color; metal and rough are optional" % pn)
            bands.append([t["from"], t["to"], hex_rgb(t["color"], "band in '%s'" % pn), t.get("rough", q["rough"]), t.get("metal", q["metal"])])
        q["bands"] = bands
        for n in p.get("patches", []):
            if n in owner:
                die("patch %s is in both '%s' and '%s'" % (n, owner[n], pn))
            if not (isinstance(n, int) and 1 <= n <= count):
                die("part '%s': patch %s does not exist (1-%d)" % (pn, n, count))
            owner[n] = pn
        if not p.get("patches"):
            die("part '%s' has no patches" % pn)
        q["name"] = pn; out.append(q)
    miss = [n for n in range(1, count + 1) if n not in owner]
    if miss:
        die("patches %s are in no part. Add them to a part." % miss)
    return out


def refine(M, lab):
    """Re-cut each border along the best crease within a few faces of it."""
    G = nx.Graph(); G.add_nodes_from(range(len(lab))); G.add_edges_from(zip(M.a.tolist(), M.b.tolist()))
    # whole numbers: the solver tests flow == capacity, which float rounding breaks
    cap = np.maximum(1, np.round(M.L / M.L.mean() * np.exp(-M.crease / 14) * 1e8)).astype(np.int64)
    pairs = {tuple(sorted(t)) for t in zip(lab[M.a].tolist(), lab[M.b].tolist()) if t[0] != t[1]}
    for i, j in sorted(pairs):
        on = (lab[M.a] != lab[M.b]) & np.isin(lab[M.a], (i, j)) & np.isin(lab[M.b], (i, j))
        near = np.zeros(len(lab), bool); near[M.a[on]] = near[M.b[on]] = True
        for _ in range(3 if len(lab) > 8000 else 1):               # small meshes have big faces
            t = near[M.a] | near[M.b]; near[M.a[t]] = near[M.b[t]] = True
        near &= np.isin(lab, (i, j)); H = nx.DiGraph()
        q = np.isin(lab[M.a], (i, j)) & np.isin(lab[M.b], (i, j)) & (near[M.a] | near[M.b])
        node = lambda f: f if near[f] else ("s" if lab[f] == i else "t")
        for a, b, w in zip(M.a[q].tolist(), M.b[q].tolist(), cap[q].tolist()):
            a, b = node(a), node(b)
            if a != b:
                for x, y in ((a, b), (b, a)):
                    H.add_edge(x, y, capacity=w + (H[x][y]["capacity"] if H.has_edge(x, y) else 0))
        if "s" in H and "t" in H:
            S, T = nx.minimum_cut(H, "s", "t", flow_func=boykov_kolmogorov)[1]
            lab[np.array([f for f in S if f != "s"], int)] = i; lab[np.array([f for f in T if f != "t"], int)] = j
    return lab, G


def smooth_borders(M, lab):
    touch = collections.defaultdict(set); d = lab[M.a] != lab[M.b]
    for i, j in M.k[d].tolist():
        touch[i].add(j); touch[j].add(i)
    line = [(i, *q) for i, q in touch.items() if len(q) == 2]
    if not line:
        return M.V
    i, p, q = np.array(line).T; V = M.V.copy(); lim = .0018 * M.diag
    for _ in range(12):
        W = V.copy(); W[i] = .5 * V[i] + .25 * (V[p] + V[q]); s = W - M.V
        V = M.V + s * np.minimum(1, lim / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-12))
    for _ in range(10):
        bad = (M.normals(V)[0] * M.N).sum(1) <= 0
        if not bad.any():
            break
        V[M.F[bad].ravel()] = M.V[M.F[bad].ravel()]
    return V


BLENDER = r'''
import bpy, json, math, os, traceback, numpy as np
from mathutils import Vector
SRC, TMP, NAME, PARTS, RES = %r, %r, %r, json.loads(%r), %d
KINDS = ("objects","meshes","materials","images","cameras","lights","worlds")
before = {k: set(getattr(bpy.data, k)[:]) for k in KINDS}
scenes_before = set(bpy.data.scenes[:]); orig = bpy.context.window.scene
sc = bpy.data.scenes.new("crease_tex"); bpy.context.window.scene = sc; sc.view_settings.view_transform = "Standard"
def lin(c): return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
def srgb(c): return np.where(c <= .0031308, c*12.92, 1.055*np.power(np.maximum(c,1e-9),1/2.4)-.055)
try:
    with np.load(TMP) as q: V, F, lab = q["V"], q["F"], q["lab"]
    me = bpy.data.meshes.new(NAME); me.from_pydata(V.tolist(), [], F.tolist()); n = len(me.polygons); assert n == len(lab)
    o = bpy.data.objects.new(NAME, me); sc.collection.objects.link(o); o.select_set(True); bpy.context.view_layer.objects.active = o
    me.polygons.foreach_set("use_smooth", np.ones(n, bool)); me.set_sharp_from_angle(angle=math.radians(32))
    z = V[F][:,:,2]; paint = np.ones((n,3,4)); info = np.ones((n,3,4)); pos = np.ones((n,3,4)); glow = np.zeros((n,3,4)); strength = max(p["glow"] for p in PARTS)
    pos[:,:,0] = z/z.max(); pos[:,:,1] = lab[:,None]
    for i, p in enumerate(PARTS):
        m = lab == i
        if not m.any(): continue
        lo, hi = z[m].min(), z[m].max(); t = np.interp(z[m], [lo, max(hi, lo+1e-6)], p["shade"])
        paint[m,:,:3] = lin(np.clip(np.array(p["rgb"])[None,None,:]*t[:,:,None], 0, 1))
        info[m,:,:3] = [0 if p["glow"] else p["ao"], p["rough"], p["metal"]]
        if p["glow"]: glow[m,:,:3] = lin(np.array(p["rgb"]))*p["glow"]/strength
    for nm, a in (("paint",paint),("info",info),("glow",glow),("pos",pos)):
        me.color_attributes.new(nm, "FLOAT_COLOR", "CORNER").data.foreach_set("color", a.ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    for i in range(len(PARTS)):                          # separate UV islands per part: colours cannot bleed
        bpy.ops.object.mode_set(mode="OBJECT"); me.polygons.foreach_set("select", lab == i); me.update()
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE")
        if (lab == i).any(): bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.01)
    bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=.008); bpy.ops.object.mode_set(mode="OBJECT")
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.world = bpy.data.worlds.new("w")
    size = max(o.dimensions); sc.world.light_settings.distance = .13*size
    m = bpy.data.materials.new("M_"+NAME); m.use_nodes = True; me.materials.append(m); nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    vc = nt.nodes.new("ShaderNodeVertexColor"); em = nt.nodes.new("ShaderNodeEmission"); outn = nt.nodes["Material Output"]
    nt.links.new(vc.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], outn.inputs[0])
    tx = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = tx
    def bake(kind, layer=None, samples=1):
        im = bpy.data.images.new("bk", RES, RES, float_buffer=True); im.colorspace_settings.name = "Non-Color"; tx.image = im
        sc.cycles.samples = samples
        if layer: vc.layer_name = layer
        bpy.ops.object.bake(type=kind, margin=8, use_clear=True)
        px = np.zeros(RES*RES*4, "f4"); im.pixels.foreach_get(px); return px.reshape(-1,4)[:,:3]
    def save(tag, px, color):
        im = bpy.data.images.new("%%s_%%s" %% (NAME, tag), RES, RES)
        if not color: im.colorspace_settings.name = "Non-Color"
        a = np.ones((RES*RES,4),"f4"); a[:,:3] = np.clip(px,0,1); im.pixels.foreach_set(a.ravel())
        im.filepath_raw = os.path.join(SRC,"textures","%%s_%%s.png" %% (NAME, tag)); im.file_format = "PNG"; im.save()
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; return t
    col = bake("EMIT","paint"); inf = bake("EMIT","info"); A = bake("AO", samples=64)[:,0].reshape(RES,RES)
    A = np.median(np.stack([np.roll(A,(i,j),(0,1)) for i in (-2,0,2) for j in (-2,0,2)]), 0).reshape(-1,1)
    if any(p["bands"] for p in PARTS):                   # straight bands, decided per pixel
        P = bake("EMIT","pos")
        for i, p in enumerate(PARTS):
            for lo, hi, rgb, ro, mt in p["bands"]:
                q = (np.abs(P[:,1]-i) < .01) & (P[:,0] >= lo) & (P[:,0] <= hi)
                col[q] = lin(np.array(rgb)); inf[q,1] = ro; inf[q,2] = mt
    glo = bake("EMIT","glow") if strength else None
    base = save("basecolor", srgb(col*(1-inf[:,:1]*(1-np.clip(A,0,1)))), True); orm = inf.copy(); orm[:,0] = 1
    nt.links.new(base.outputs[0], bsdf.inputs["Base Color"])
    rm = save("rough", orm, False); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(rm.outputs[0], sp.inputs[0])
    nt.links.new(sp.outputs[1], bsdf.inputs["Roughness"]); nt.links.new(sp.outputs[2], bsdf.inputs["Metallic"])
    if strength:
        e = save("emit", srgb(glo), True); nt.links.new(e.outputs[0], bsdf.inputs["Emission Color"]); bsdf.inputs["Emission Strength"].default_value = strength
    for nd in (vc, em, tx): nt.nodes.remove(nd)
    nt.links.new(bsdf.outputs[0], outn.inputs[0])
    while me.color_attributes: me.color_attributes.remove(me.color_attributes[0])
    glb = os.path.join(SRC,"textured","gen_%%s.glb" %% NAME)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, use_active_scene=True)
    # render the exported file, not the working mesh
    bpy.data.objects.remove(o); bpy.ops.import_scene.gltf(filepath=glb); obs = [q for q in sc.objects if q.type == "MESH"]
    cs = [q.matrix_world @ Vector(c) for q in obs for c in q.bound_box]; lo = Vector(map(min, zip(*cs))); hi = Vector(map(max, zip(*cs)))
    C = (lo+hi)/2; r = (hi-lo).length/2
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.angle = math.radians(32)
    sc.world.use_nodes = True; bg = sc.world.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (.8,.85,.9,1); bg.inputs[1].default_value = .7
    L = bpy.data.objects.new("sun", bpy.data.lights.new("sun","SUN")); L.data.energy = 2.2; L.data.angle = .2
    L.rotation_euler = (math.radians(40), math.radians(-25), 0); sc.collection.objects.link(L)
    sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.render.resolution_x = sc.render.resolution_y = 640
    for i,(az,el) in enumerate([(-55,28),(-130,28),(0,8),(60,45)]):
        az, el = math.radians(az), math.radians(el); cam.location = C + r*3.4*Vector((math.cos(el)*math.cos(az), math.cos(el)*math.sin(az), math.sin(el)))
        cam.rotation_euler = (C-cam.location).to_track_quat("-Z","Y").to_euler()
        sc.render.filepath = os.path.join(SRC,"qa","%%s_%%d.png" %% (NAME,i)); bpy.ops.render.render(write_still=True)
    print("PAINT_OK")
except Exception:
    print(traceback.format_exc())
finally:
    if bpy.context.object and bpy.context.object.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.window.scene = orig
    for s in list(bpy.data.scenes):
        if s not in scenes_before: bpy.data.scenes.remove(s)
    for k in KINDS:
        for q in list(getattr(bpy.data, k)):
            if q not in before[k]: getattr(bpy.data, k).remove(q)
'''


def blender(code):
    try:
        s = socket.create_connection(("127.0.0.1", 9876), timeout=10)
    except OSError:
        die("Blender is not reachable on port 9876. Ask the user to open Blender and start the MCP server.")
    s.settimeout(600); s.sendall(json.dumps({"type": "execute_code", "params": {"code": code}}).encode()); buf = b""
    while True:
        chunk = s.recv(1 << 20)
        if not chunk:
            die("Blender closed the connection")
        buf += chunk
        try:
            r = json.loads(buf); break
        except ValueError:
            continue
    s.close(); return r["result"]["result"] if r.get("status") == "success" else str(r)


def cmd_paint(a):
    M = Mesh(a.name); patch = load_patches(a.name, M); parts = read_spec(a.name, int(patch.max()) + 1)
    lut = np.zeros(patch.max() + 1, int)
    for i, p in enumerate(parts):
        lut[np.array(p["patches"]) - 1] = i
    lab, G = refine(M, lut[patch]); V = smooth_borders(M, lab)
    tmp = os.path.join(tempfile.gettempdir(), "crease_%s_%d.npz" % (a.name, os.getpid())); np.savez(tmp, V=V, F=M.F, lab=lab)
    for d in ("textured", "textures", "qa"):
        os.makedirs(os.path.join(SRC, d), exist_ok=True)
    try:
        log = blender(BLENDER % (SRC, tmp, a.name, json.dumps(parts), 1024))
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    if "PAINT_OK" not in log:
        die("Blender failed:\n" + log[-1800:])
    glb = os.path.join(SRC, "textured", "gen_%s.glb" % a.name); b = open(glb, "rb").read()
    n = len(json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])["scenes"])
    for i, p in enumerate(parts):
        print("part %-12s %5.1f%% of surface, %d piece(s)" % (p["name"], 100 * M.area[lab == i].sum() / M.area.sum(),
              nx.number_connected_components(G.subgraph(np.flatnonzero(lab == i).tolist()))))
    v = [cv2.imread(os.path.join(QA, "%s_%d.png" % (a.name, i))) for i in range(4)]
    sheet = np.vstack([np.hstack(v[:2]), np.hstack(v[2:])])
    ref = next((r for r in ("osrs_%s.png" % a.name, "%s.png" % a.name) if os.path.exists(os.path.join(SRC, "refs", r))), None)
    if ref:
        im = cv2.imread(os.path.join(SRC, "refs", ref), cv2.IMREAD_UNCHANGED)
        if im.ndim == 2:
            im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
        if im.shape[2] == 4:
            al = im[..., 3:] / 255.; im = (im[..., :3] * al + 200 * (1 - al)).astype("u1")
        k = 640 / max(im.shape[:2]); im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_NEAREST)
        side = np.full((1280, 640, 3), 200, "u1"); y, x = (640 - im.shape[0]) // 2, (640 - im.shape[1]) // 2
        side[y:y + im.shape[0], x:x + im.shape[1]] = im; cv2.putText(side, "REFERENCE", (10, 28), 0, .8, (0, 0, 0), 2, cv2.LINE_AA)
        sheet = np.hstack([sheet, side])
    out = os.path.join(QA, a.name + "_sheet.png"); cv2.imwrite(out, sheet)
    print("GLB: %s (%d KB, %d scene)" % (glb, len(b) // 1024, n)); print("LOOK AT THIS IMAGE NOW: " + out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("look"); p.add_argument("name"); p.add_argument("--patches", type=int, default=28); p.add_argument("--fresh", action="store_true"); p.set_defaults(f=cmd_look)
    p = sub.add_parser("split"); p.add_argument("name"); p.add_argument("patch", type=int); p.add_argument("--into", type=int, default=4); p.set_defaults(f=cmd_split)
    p = sub.add_parser("paint"); p.add_argument("name"); p.set_defaults(f=cmd_paint)
    a = ap.parse_args(); a.f(a)
