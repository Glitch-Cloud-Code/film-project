"""An ornate puzzle cube in the spirit of the Horadric cube, 68 mm, plain or glowing."""
import bpy, bmesh, math
from mathutils import Matrix, Vector

MM = .001


def material(name, color, metal, rough, glow=0., noise=0.):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if glow:
        b.inputs['Emission Color'].default_value = (*color, 1)
        b.inputs['Emission Strength'].default_value = glow
    if noise:
        c = t.nodes.new('ShaderNodeTexCoord')
        s = t.nodes.new('ShaderNodeMapping')
        s.inputs['Scale'].default_value = (60, 60, 420)
        n = t.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = 1.
        n.inputs['Detail'].default_value = 4
        r = t.nodes.new('ShaderNodeValToRGB')
        r.color_ramp.elements[0].position = .3
        r.color_ramp.elements[1].position = .75
        r.color_ramp.elements[0].color = (*[v * (1 - noise) for v in color], 1)
        r.color_ramp.elements[1].color = (*[min(1, v * (1 + noise)) for v in color], 1)
        t.links.new(c.outputs['Object'], s.inputs['Vector'])
        t.links.new(s.outputs['Vector'], n.inputs['Vector'])
        t.links.new(n.outputs['Fac'], r.inputs['Fac'])
        t.links.new(r.outputs['Color'], b.inputs['Base Color'])
    return m


def cube(name, glowing, collection, light=True):
    wood = material('hc_wood', (.105, .030, .013), 0, .5, noise=.55)
    gold = material('hc_gold', (.62, .36, .10), 1, .34, noise=.25)
    dark = material('hc_dark', (.018, .009, .006), .2, .6)
    fire = material('hc_fire', (1., .20, .02), 0, .5, 4.5)
    gem = material('hc_gem', (.33, .012, .010), .1, .12)
    mats = [wood, gold, dark, fire if glowing else dark, fire if glowing else gem]
    bm = bmesh.new()

    def paint(g, i, smooth=False):
        for f in {f for v in g['verts'] for f in v.link_faces}:
            f.material_index = i
            f.smooth = smooth

    def box(M, x, y, z0, z1, w, h, i, bevel=.5, turn=0.):
        m = M @ Matrix.Translation(Vector((x, y, (z0 + z1) / 2)) * MM) @ Matrix.Rotation(turn, 4, 'Z') @ Matrix.Diagonal((w * MM, h * MM, (z1 - z0) * MM, 1))
        g = bmesh.ops.create_cube(bm, size=1, matrix=m)
        paint(g, i)
        if bevel:
            e = {e for v in g['verts'] for e in v.link_edges}
            r = bmesh.ops.bevel(bm, geom=list(e), offset=bevel * MM, segments=2, profile=.6, affect='EDGES')
            for f in r['faces']:
                f.material_index = i

    def ring(M, R, r, z, i, n=40, k=10):
        V = [[bm.verts.new(M @ (Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), z + r * math.sin(b))) * MM)) for b in [math.tau * q / k for q in range(k)]] for a in [math.tau * p / n for p in range(n)]]
        for p in range(n):
            for q in range(k):
                f = bm.faces.new((V[p][q], V[(p + 1) % n][q], V[(p + 1) % n][(q + 1) % k], V[p][(q + 1) % k]))
                f.material_index, f.smooth = i, True

    def disc(M, R, z0, z1, i, n=40):
        paint(bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=R * MM, radius2=R * MM, depth=(z1 - z0) * MM, matrix=M @ Matrix.Translation((0, 0, (z0 + z1) / 2 * MM))), i)

    box(Matrix(), 0, 0, -30.5, 30.5, 61, 61, 0, 0)
    sides = [Matrix(), Matrix.Rotation(math.pi, 4, 'X')] + [Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y') for a in (0, math.pi / 2, math.pi, 3 * math.pi / 2)]
    for s, M in enumerate(sides):
        for q in range(4):
            T = M @ Matrix.Rotation(q * math.pi / 2, 4, 'Z')
            box(T, 0, 29.6, 29, 33.4, 50, 8, 0, .8)               # wooden frame
            box(T, 0, 24.6, 29, 32.6, 46, 1.5, 1, .4)             # gold inlay
            box(T, 0, 23.1, 29, 31.0, 44, 1.2, 3, 0)              # seam, glows
            box(T, 28.2, 28.2, 28, 34, 11.6, 11.6, 1, 1.4)        # gold corner
            box(T, 28.2, 28.2, 33, 34.5, 5, 5, 2, .4, math.pi / 4)
            box(T, 0, 30.2, 32, 34, 9, 5.4, 1, .7)                # clasp on the edge
            box(T, 16.6, 16.6, 29, 32.2, 9.5, 2, 1, .4, math.pi / 4)      # strut to the ring
            box(T, 18.9, 0, 30, 31.4, 1.3, 5.6, 3, 0)             # runes
            box(T, 18.9 + (1.4 if (s + q) % 2 else -1.4), (1.6 if q % 2 else -1.4), 30, 31.4, 2.6, 1.2, 3, 0, .5 * (s % 3 - 1))
            box(T, 18.9, 3.6 if s % 2 else -3.6, 30, 31.4, 3.2, 1.2, 3, 0)
        disc(M, 13.6, 29, 31.6, 2)
        ring(M, 14.2, 1.7, 31.8, 1)
        ring(M, 11.3, .75, 31.8, 3)
        ring(M, 7.6, 1.1, 32.0, 1)
        for q in range(8):
            box(M @ Matrix.Rotation(q * math.pi / 4, 4, 'Z'), 9.6, 0, 31, 32.6, 2.6, 1, 1, .2)
        g = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1, matrix=M @ Matrix.Translation((0, 0, 31 * MM)) @ Matrix.Diagonal((6.4 * MM, 6.4 * MM, 3.2 * MM, 1)))
        paint(g, 4, True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    collection.objects.link(o)
    return o
