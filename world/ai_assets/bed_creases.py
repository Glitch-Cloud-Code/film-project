"""Bed colouring that follows the sculpted creases (live Blender via BlenderMCP).

1. Read textured-less gen_bed.glb. Seed faces for each part are placed by hand
   (numbers read off orthographic clay renders).
2. A min-cut finds each part border: cutting along a sharp crease is cheap,
   cutting across smooth cloth is expensive, so borders land in the grooves.
3. Each part gets its own UV islands, so colours cannot bleed across a border.
4. Paint flat colours + soft AO, export, re-import and render qa/bed_*.png.

Run with system Python (numpy, networkx), Blender open with the MCP addon:
    python bed_creases.py
"""
import json, os, socket, struct, tempfile, time
import numpy as np
import networkx as nx
from networkx.algorithms.flow import boykov_kolmogorov

SRC = os.path.dirname(os.path.abspath(__file__))


def read_glb(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    g, data = json.loads(b[20:20 + n]), b[28 + n:]

    def acc(i):
        a = g["accessors"][i]; v = g["bufferViews"][a["bufferView"]]
        t = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
        k = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        return np.frombuffer(data, t, a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, k)
    p = g["meshes"][0]["primitives"][0]
    V = acc(p["attributes"]["POSITION"]).astype(float); F = acc(p["indices"]).reshape(-1, 3)
    return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1), F      # y-up -> z-up


V, F = read_glb(os.path.join(SRC, "gen_bed.glb"))
A,B,C=V[F[:,0]],V[F[:,1]],V[F[:,2]]
N=np.cross(B-A,C-A); ar=np.linalg.norm(N,axis=1); print("degenerate",(ar<1e-12).sum()); N/=np.maximum(ar,1e-12)[:,None]
c=(A+B+C)/3; x,y,z=c.T; nx_,ny,nz=N.T
em={}
for f,t in enumerate(F):
    for i in range(3): em.setdefault(tuple(sorted((t[i],t[(i+1)%3]))),[]).append(f)
print("edge valence",np.bincount([len(v) for v in em.values()]))
E=[(a,b,k) for k,v in em.items() for a in v for b in v if a<b]
ea=np.array([e[0] for e in E]); eb=np.array([e[1] for e in E]); ek=np.array([e[2] for e in E])
L=np.linalg.norm(V[ek[:,0]]-V[ek[:,1]],axis=1)
ang=np.degrees(np.arccos(np.clip((N[ea]*N[eb]).sum(1),-1,1)))
conc=((c[eb]-c[ea])*N[ea]).sum(1)>0
# components
G=nx.Graph(); G.add_nodes_from(range(len(F))); G.add_edges_from(zip(ea.tolist(),eb.tolist()))
cc=sorted(nx.connected_components(G),key=len,reverse=True); print("components",[len(k) for k in cc][:12])
def cut(src,snk,wconv,mask=None):
    """True = source side. creases cheap: concave always, convex scaled by wconv"""
    s=np.where(conc,ang,ang*wconv); cap=L*np.exp(-(s/14.0))+1e-6
    H=nx.DiGraph()
    ok=np.ones(len(F),bool) if mask is None else mask
    for a,b,w in zip(ea.tolist(),eb.tolist(),cap.tolist()):
        if ok[a] and ok[b]: H.add_edge(a,b,capacity=w); H.add_edge(b,a,capacity=w)
    for f in np.flatnonzero(src&ok).tolist(): H.add_edge('s',f)
    for f in np.flatnonzero(snk&ok).tolist(): H.add_edge(f,'t')
    assert not (src&snk&ok).any()
    t=time.time(); v,(P,Q)=nx.minimum_cut(H,'s','t',flow_func=boykov_kolmogorov)
    r=np.zeros(len(F),bool); r[[p for p in P if p!='s']]=True
    print("cut %.3f src=%d %.1fs"%(v,r.sum(),time.time()-t)); return r
# --- hand-placed seeds, read off the clay views (metres, z-up, head=+y)
inner=(abs(x+.013)<.44)
wood=(z<-.185)|((y>.862))|((z<-.155)&(nz>.8)&((abs(x+.013)>.47)|(y<-.89)))
top=(nz>.6)&(y>-.74)&(y<.33)&(z>.03)&inner
sideb=(abs(nx_)>.6)&(y>-.55)&(y<.30)&(z>-.0)&(abs(x)>.40)
blanket=top|sideb
pillow=(z>.075)&(y>.52)&(y<.79)&(abs(x)<.36)
sheet_foot=(ny<-.6)&(y<-.80)&(z>-.145)&(z<.02)&(abs(x+.013)<.40)
sheet_low=(abs(nx_)>.6)&(abs(x)>.38)&(z>-.153)&(z<-.146)&(y>-.85)&(y<.80)
sheet_head=(abs(nx_)>.6)&(z>-.145)&(z<.02)&(y>.40)&(y<.80)
sheet_gap=(nz>.8)&(z<.05)&(y>.385)&(y<.425)&(abs(x+.013)<.40)
sheet_top=(nz>.8)&(z<.05)&(y>.36)&(y<.8)&(abs(x+.013)>.40)&(abs(x+.013)<.43)
sheet=sheet_foot|sheet_low|sheet_head|sheet_gap|sheet_top
bed=blanket|pillow|sheet
isbed=cut(bed,wood,.5)
isbl=cut(blanket,(sheet|pillow)&~blanket,.35,isbed)
ispi=cut(pillow,sheet|blanket,.1,isbed&~isbl)
lab=np.zeros(len(F),int); lab[isbed]=2; lab[isbl]=3; lab[ispi]=1
print("faces wood,pillow,sheet,blanket",np.bincount(lab,minlength=4))
# headboard cap (slightly darker wood), cut on its convex rim
cap_seed = (nz > .6) & (y > .87) & (z > .15)
cap_not = ((abs(ny) > .9) & (y > .8)) | (z < .05)
cap = cut(cap_seed, cap_not & ~cap_seed, 1., lab == 0)

# straighten part borders: smooth border vertices along the border, max 4 mm
touch = {}
for a, b, (i, j) in zip(ea.tolist(), eb.tolist(), ek.tolist()):
    if lab[a] != lab[b]:
        touch.setdefault(i, set()).add(j); touch.setdefault(j, set()).add(i)
V0 = V.copy()
line = [(i, list(q)) for i, q in touch.items() if len(q) == 2]
for _ in range(12):
    W = V.copy()
    for i, q in line:
        W[i] = .5 * V[i] + .25 * (V[q[0]] + V[q[1]])
    d_ = W - V0; ln = np.linalg.norm(d_, axis=1, keepdims=True)
    V = V0 + d_ * np.minimum(1, .004 / np.maximum(ln, 1e-12))
for _ in range(10):                                      # undo the move wherever it flips a face
    N2 = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    bad = (N * N2).sum(1) <= 0
    if not bad.any():
        break
    V[F[bad].ravel()] = V0[F[bad].ravel()]
print("border verts moved", len(line), "max shift %.4f" % np.linalg.norm(V - V0, axis=1).max(),
      "flipped faces", int(bad.sum()))

for part in range(4):
    H = G.subgraph(np.flatnonzero(lab == part).tolist())
    print("part", part, "pieces", nx.number_connected_components(H))

V = V - [(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, V[:, 2].min()]
tmp = os.path.join(tempfile.gettempdir(), "bed_parts_%d.npz" % os.getpid())
np.savez(tmp, V=V, F=F, lab=lab, cap=cap)

BLENDER = r'''
import bpy, math, os, traceback, numpy as np
from mathutils import Vector
SRC, TMP = %r, %r
RES = 1024
#            wood              pillow            sheet             blanket   (sRGB)
BASE = np.array([(.42,.29,.17), (.88,.83,.68), (.93,.92,.89), (.46,.47,.16)])
AO_STRENGTH = np.array([.55, .45, .45, .50])
KINDS = ("objects","meshes","materials","images","cameras","lights","worlds")
before = {k: set(getattr(bpy.data, k)[:]) for k in KINDS}
orig = bpy.context.window.scene
sc = bpy.data.scenes.new("bed_creases"); bpy.context.window.scene = sc
sc.view_settings.view_transform = "Standard"
def lin(c): return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
try:
    with np.load(TMP) as q: D = {k: q[k] for k in q.files}
    lab = D["lab"]
    me = bpy.data.meshes.new("bed"); me.from_pydata(D["V"].tolist(), [], D["F"].tolist())
    o = bpy.data.objects.new("bed", me); sc.collection.objects.link(o)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    n = len(me.polygons); assert n == len(lab)
    me.polygons.foreach_set("use_smooth", np.ones(n, bool)); me.set_sharp_from_angle(angle=math.radians(32))
    nor = np.zeros(n*3); me.polygons.foreach_get("normal", nor); nor = nor.reshape(-1,3)
    co = D["V"][D["F"]]                                  # face, corner, xyz
    # --- paint: broad, soft tone changes only
    tone = np.ones((n,3))
    z = co[:,:,2]
    w = lab == 0; tone[D["cap"]] = .80      # headboard cap
    tone[w] *= np.interp(z[w], [0,.15,.35,.97], [.72,.92,1.0,1.06])
    b = lab == 3; tone[b] *= np.interp(z[b], [.36,.54,.62], [.80,.97,1.05])           # hem darker
    s = lab == 2; tone[s] *= np.interp(z[s], [.34,.54], [.93,1.0])
    p = lab == 1; tone[p] *= np.interp(z[p], [.54,.68], [.93,1.04])
    srgb = np.clip(BASE[lab][:,None,:]*tone[:,:,None], 0, 1)
    rgba = np.ones((n,3,4)); rgba[:,:,:3] = lin(srgb)
    ca = me.color_attributes.new("paint", "FLOAT_COLOR", "CORNER"); ca.data.foreach_set("color", rgba.ravel())
    pa = me.color_attributes.new("part", "FLOAT_COLOR", "CORNER")
    a = np.ones((n,3,4)); a[:,:,:3] = AO_STRENGTH[lab][:,None,None]; pa.data.foreach_set("color", a.ravel())
    # --- UVs: unwrap each part separately, then pack together
    bpy.ops.object.mode_set(mode="EDIT")
    for part in range(4):
        bpy.ops.object.mode_set(mode="OBJECT"); me.polygons.foreach_set("select", lab == part); me.update()
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.01)
    bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=.008)
    bpy.ops.object.mode_set(mode="OBJECT")
    # --- bake paint, AO strength and AO
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
    sc.world = bpy.data.worlds.new("bw"); sc.world.light_settings.distance = .25
    m = bpy.data.materials.new("M_bed"); m.use_nodes = True; me.materials.append(m); nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]; bsdf.inputs["Roughness"].default_value = .85
    vc = nt.nodes.new("ShaderNodeVertexColor"); em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(vc.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs[0])
    tx = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = tx
    def bake(kind, layer=None, samples=1):
        im = bpy.data.images.new("bk", RES, RES, float_buffer=True); im.colorspace_settings.name = "Non-Color"
        tx.image = im; sc.cycles.samples = samples
        if layer: vc.layer_name = layer
        bpy.ops.object.bake(type=kind, margin=8, use_clear=True)
        px = np.zeros(RES*RES*4, "f4"); im.pixels.foreach_get(px); return px.reshape(-1,4)[:,:3]
    col = bake("EMIT","paint"); st = bake("EMIT","part"); ao = bake("AO", samples=64)
    A = ao[:,0].reshape(RES,RES)                         # 5x5 median removes sliver-face specks
    ao = np.median(np.stack([np.roll(A,(i,j),(0,1)) for i in range(-2,3) for j in range(-2,3)]), 0).reshape(-1,1)
    print("ao min/mean/max", ao.min(), ao.mean(), ao.max())
    out = col*(1 - st*(1-np.clip(ao,0,1)))
    out = np.where(out <= .0031308, out*12.92, 1.055*np.power(np.maximum(out,1e-9),1/2.4)-.055)
    img = bpy.data.images.new("bed_basecolor", RES, RES); full = np.ones((RES*RES,4),"f4"); full[:,:3] = np.clip(out,0,1)
    img.pixels.foreach_set(full.ravel()); img.filepath_raw = os.path.join(SRC,"textures","bed_basecolor.png"); img.file_format = "PNG"; img.save()
    # --- final material + export
    for nd in (vc, em): nt.nodes.remove(nd)
    nt.links.new(bsdf.outputs[0], nt.nodes["Material Output"].inputs[0])
    tx.image = img; nt.links.new(tx.outputs[0], bsdf.inputs["Base Color"])
    while me.color_attributes: me.color_attributes.remove(me.color_attributes[0])
    glb = os.path.join(SRC,"textured","gen_bed.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True,
                              use_active_scene=True)   # else every scene in the file is exported
    # --- check the exported file, not the working mesh
    bpy.data.objects.remove(o); bpy.ops.import_scene.gltf(filepath=glb)
    ob = [q for q in sc.objects if q.type == "MESH"][0]; print("reimport faces", len(ob.data.polygons), "size KB", os.path.getsize(glb)//1024)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.lens = 60
    sc.world.use_nodes = True; bg = sc.world.node_tree.nodes.get("Background")
    if bg: bg.inputs[0].default_value = (.8,.85,.9,1); bg.inputs[1].default_value = .7
    L = bpy.data.objects.new("sun", bpy.data.lights.new("sun","SUN")); L.data.energy = 2.2; L.data.angle = .2
    L.rotation_euler = (math.radians(40), math.radians(-25), 0); sc.collection.objects.link(L)
    sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.render.resolution_x = sc.render.resolution_y = 720
    for i,(az,el,r,t) in enumerate([(-55,28,4.6,(0,0,.4)), (-130,28,4.6,(0,0,.4)), (0,12,4.6,(0,0,.4)), (-30,42,2.3,(0,.45,.55))]):
        az, el, t = math.radians(az), math.radians(el), Vector(t)
        cam.location = t + r*Vector((math.cos(el)*math.cos(az), math.cos(el)*math.sin(az), math.sin(el)))
        cam.rotation_euler = (t-cam.location).to_track_quat("-Z","Y").to_euler()
        sc.render.filepath = os.path.join(SRC,"qa","bed_%%d.png" %% i); bpy.ops.render.render(write_still=True)
    print("DONE")
except Exception:
    print(traceback.format_exc())
finally:
    bpy.context.window.scene = orig; bpy.data.scenes.remove(sc)
    for k in KINDS:                                      # leave no junk behind
        for q in list(getattr(bpy.data, k)):
            if q not in before[k]: getattr(bpy.data, k).remove(q)
''' % (SRC, tmp)

s = socket.create_connection(("127.0.0.1", 9876), timeout=600)
s.sendall(json.dumps({"type": "execute_code", "params": {"code": BLENDER}}).encode())
buf = b""
while True:
    chunk = s.recv(1 << 20)
    if not chunk:
        break
    buf += chunk
    try:
        reply = json.loads(buf); break
    except ValueError:
        continue
s.close(); os.remove(tmp)
print(reply.get("result", {}).get("result", reply) if isinstance(reply.get("result"), dict) else reply)
