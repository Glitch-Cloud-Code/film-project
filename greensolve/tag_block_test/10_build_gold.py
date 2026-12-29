# in Blender: village, camera, actor layers and two heaps of gold, through Film Kit's own build step
import bpy,sys,math,json,random,numpy as np
from mathutils import Matrix,Vector
sys.dont_write_bytecode=True; sys.path.insert(0,'X:/film-project/greensolve/blender_addon'); import filmkit; from filmkit import shot,imaging as im; filmkit.register()
W,x,y,turn,hour,fr,out,pct=sys.argv[sys.argv.index('--')+1:]; sc=bpy.context.scene
for o in list(sc.objects): bpy.data.objects.remove(o)
p=sc.filmkit_shot; p.work=W; p.fps=50; p.world='X:/film-project/world/village/village_layout.blend'; p.world_scene='Village Layout'; sc.cursor.location=(float(x),float(y),3)
import os
from concurrent.futures import ThreadPoolExecutor
D=json.load(open(W+'/placed.json')); n=D['frames']
if not os.path.exists(f'{W}/relight3/relight3_{n:04d}.png'):
    def one(i):
        K=shot.read(f'{W}/clean/{i:04d}.png'); lg=im.relight_pass(K[...,:3],K[...,3])
        for j,k in enumerate(('body','nearf','farf')):
            t='' if j==0 else str(j+1); shot.write(shot.frame_file(p,'actor'+t,i+1),shot.read(f'{W}/{k}/{i:04d}.png')); shot.write(shot.frame_file(p,'relight'+t,i+1),lg,16)
        return float(np.median(lg[...,2][K[...,3]>.9]))
    shot.folder(p,'actor')
    with ThreadPoolExecutor(5) as e: lv=float(np.median(list(e.map(one,range(n)))))**2
    for s in D['subjects']: s['level']=lv
    json.dump(D,open(W+'/placed.json','w'))
print('BUILD',bpy.ops.filmkit.step(step='build'),p.status)
spot=bpy.data.objects['FK_Spot']; spot.rotation_euler.z=math.radians(float(turn)); bpy.ops.filmkit.drop(); p.world_time=float(hour)
print([o.name for o in bpy.data.objects if o.name.startswith('FK_')])
for o in bpy.data.objects:
    if o.name.startswith(shot.CASTER+'_'): o.hide_render=True
col=bpy.data.collections.new('Gold_Piles'); sc.collection.children.link(col)
mat=bpy.data.materials.new('gold_heap'); mat.use_nodes=True; b=mat.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(1,.50,.055,1); b.inputs['Metallic'].default_value=.85; b.inputs['Roughness'].default_value=.30
import bmesh
def heap(name,seed):
    rnd=random.Random(seed); bm=bmesh.new(); Rr,H=.060,.064
    prof=lambda r:H*(1-(r/Rr)**1.7)
    def coin(m):
        g=bmesh.ops.create_cone(bm,cap_ends=True,segments=18,radius1=.0115,radius2=.0115,depth=.0024,matrix=m)
        ed={e for v in g['verts'] for e in v.link_edges if len(e.link_faces)==2 and abs(e.calc_face_angle(0))>1}; bmesh.ops.bevel(bm,geom=list(ed),offset=.0005,segments=1,affect='EDGES')
    for ring in range(9):       # filling, so no gaps show
        r=Rr*.93*(1-ring/9); z=prof(r)-.005; bmesh.ops.create_cone(bm,cap_ends=True,segments=24,radius1=r+.004,radius2=r,depth=.008,matrix=Matrix.Translation((0,0,max(z,.002))))
    for k in range(210):
        r=Rr*math.sqrt(rnd.random()); a=rnd.random()*math.tau; z=prof(r)+rnd.uniform(-.0005,.003)+.0015*(k/210); sl=math.atan(1.7*H/Rr*(r/Rr)**.7)*.75+rnd.gauss(0,.2)
        coin(Matrix.Translation((r*math.cos(a),r*math.sin(a),z))@Matrix.Rotation(a,4,'Z')@Matrix.Rotation(sl,4,'Y')@Matrix.Rotation(rnd.gauss(0,.1),4,'X'))
    for ring in range(6):       # round underside, as if it lay in the hollow of the palm
        r=Rr*(.93-.13*ring); bmesh.ops.create_cone(bm,cap_ends=True,segments=24,radius1=r*.86,radius2=r,depth=.005,matrix=Matrix.Translation((0,0,-.0035*ring)))
    for k in range(80):
        r=Rr*math.sqrt(rnd.uniform(.12,1)); a=rnd.random()*math.tau; z=-.021*(1-(r/Rr)**2)
        coin(Matrix.Translation((r*math.cos(a),r*math.sin(a),z))@Matrix.Rotation(a,4,'Z')@Matrix.Rotation(-.55*r/Rr+rnd.gauss(0,.15),4,'Y'))
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat); o=bpy.data.objects.new(name,me); col.objects.link(o); o.parent=spot; return o
for j,k in enumerate((D['near'],D['far'])):
    o=heap('Gold_'+k,j+3)
    for i in range(n):
        q=D['cubes'][k]; o.location=Vector(q['pos'][i])+Vector((0,0,-.034)); o.rotation_euler=(0,0,q['yaw'][i]); o.keyframe_insert('location',frame=i+1); o.keyframe_insert('rotation_euler',frame=i+1)
bpy.ops.filmkit.refresh(); sc.render.resolution_percentage=int(pct); sc.render.image_settings.file_format='PNG'
if fr=='all':
    bpy.ops.wm.save_as_mainfile(filepath=W+'/gold_test.blend'); sc.render.filepath=out+'/f_'; bpy.ops.render.render(animation=True)
else:
    for f in fr.split(','): sc.frame_set(int(f)); sc.render.filepath=f'{out}/{f}.png'; bpy.ops.render.render(write_still=True)
print('DONE')
