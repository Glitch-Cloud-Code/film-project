# in Blender: village, camera, actor layers and two Horadric cubes, through Film Kit's own build step
import bpy,sys,math,json,os,shutil,numpy as np
from mathutils import Matrix,Vector
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode=True; S=sys.argv[sys.argv.index('--')+1]; sys.path[:0]=['X:/film-project/greensolve/blender_addon',os.path.dirname(os.path.abspath(__file__)),S]; import filmkit,horadric; from filmkit import shot,imaging as im; filmkit.register()
W,x,y,turn,hour,fr,out,pct=sys.argv[sys.argv.index('--')+2:]; sc=bpy.context.scene
for o in list(sc.objects): bpy.data.objects.remove(o)
p=sc.filmkit_shot; p.work=W; p.fps=50; p.world='X:/film-project/world/village/village_layout.blend'; p.world_scene='Village Layout'; sc.cursor.location=(float(x),float(y),3)
D=json.load(open(W+'/placed.json')); n=D['frames']; fs=range(n) if fr=='all' else sorted({0,n-1}|{int(v)-1 for v in fr.split(',')}); src=lambda i,k:f'{W}/{k}/{i:04d}.png'
shot.folder(p,'actor')
def one(i):
    lv=None
    if not os.path.exists(shot.frame_file(p,'relight3',i+1)) or os.path.getmtime(shot.frame_file(p,'actor3',i+1))<os.path.getmtime(src(i,'farf')):
        K=shot.read(f'{W}/clean/{i:04d}.png'); lg=im.relight_pass(K[...,:3],K[...,3]); lv=float(np.median(lg[...,2][K[...,3]>.9]))
        for j,k in enumerate(('body','nearf','farf')):
            t='' if j==0 else str(j+1); shot.write(shot.frame_file(p,'relight'+t,i+1),lg,16); shutil.copy(src(i,k),shot.frame_file(p,'actor'+t,i+1))
    return lv
with ThreadPoolExecutor(5) as e: lv=[v for v in e.map(one,fs) if v]
if 'level' not in D['subjects'][0]:
    for s in D['subjects']: s['level']=float(np.median(lv))**2
    json.dump(D,open(W+'/placed.json','w'))
print('BUILD',bpy.ops.filmkit.step(step='build'),p.status)
spot=bpy.data.objects['FK_Spot']; spot.rotation_euler.z=math.radians(float(turn)); bpy.ops.filmkit.drop(); p.world_time=float(hour)
for o in bpy.data.objects:
    if o.name.startswith(shot.CASTER+'_'): o.hide_render=True
col=bpy.data.collections.new('Horadric_Cubes'); sc.collection.children.link(col)
for k,glow in(('white',False),('green',True)):
    o=horadric.cube('Horadric_'+('glowing' if glow else 'plain'),glow,col); o.parent=spot; o.rotation_mode='QUATERNION'; q=D['cubes'][k]; prev=None
    for i in range(n):
        R=Matrix(q['rot'][i]).to_quaternion()
        if prev and R.dot(prev)<0: R.negate()
        prev=R; o.location=q['pos'][i]; o.rotation_quaternion=R; o.scale=[q['scale'][i]]*3
        for d in('location','rotation_quaternion','scale'): o.keyframe_insert(d,frame=i+1)
        for h in [o]+list(o.children):
            if i==0 or q['show'][i]!=q['show'][i-1]: h.hide_render=h.hide_viewport=not q['show'][i]; h.keyframe_insert('hide_render',frame=i+1); h.keyframe_insert('hide_viewport',frame=i+1)
# the glow: one light for the world and the body, one for the fingers in front, each equally far from its layer
g=bpy.data.objects['Horadric_glowing']; q=D['cubes']['green']; cam0=Vector([r[3] for r in D['cameras']['1'][:3]]); fc=[o for o in bpy.data.objects if o.name.startswith('FK_Actor')]; front=[o for o in fc if o.name!='FK_Actor']
for nm,off,rec in(('Glow_world',.15,'EXCLUDE'),('Glow_fingers',.287,'INCLUDE')):
    l=bpy.data.lights.new(nm,'POINT'); l.color,l.energy,l.shadow_soft_size,l.use_shadow=(1.,.42,.12),4.,.035,False; o=bpy.data.objects.new(nm,l); col.objects.link(o); o.parent=spot
    rc=bpy.data.collections.new(nm+'_receivers'); o.light_linking.receiver_collection=rc
    for h in front+([g] if rec=='EXCLUDE' else []): rc.objects.link(h)      # the cube does not light itself
    for ch in rc.collection_objects: ch.light_linking.link_state=rec
    for i in range(n):
        v=Vector(q['pos'][i]); o.location=v+(cam0-v).normalized()*off; o.keyframe_insert('location',frame=i+1)
        e=4. if i<484 else 4.*max(0,(492-i)/8)
        if i in(0,484,492): l.energy=e; l.keyframe_insert('energy',frame=i+1)
for o in col.objects:
    if o.type=='MESH': o.visible_shadow=False
sc.frame_start,sc.frame_end=1,n; bpy.ops.filmkit.refresh(); sc.render.resolution_percentage=int(pct); sc.render.image_settings.file_format='PNG'
if fr=='all': bpy.ops.wm.save_as_mainfile(filepath=out)
else:
    for f in fr.split(','): sc.frame_set(int(f)); sc.render.filepath=f'{out}/{f}.png'; bpy.ops.render.render(write_still=True)
    p.world_time=20.5; bpy.ops.filmkit.refresh()
    for f in ('120','362'): sc.frame_set(int(f)); sc.render.filepath=f'{out}/e{f}.png'; bpy.ops.render.render(write_still=True)
print('DONE')
