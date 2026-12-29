# in Blender: relight pictures, village, camera and actor through Film Kit's own build step; saves shot_N.blend and test stills
import bpy,sys,math,json,os,shutil,numpy as np
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode=True; S,F,c,x,y,turn,hour,fr=sys.argv[sys.argv.index('--')+1:]; sys.path[:0]=['X:/film-project/greensolve/blender_addon',S]; import filmkit; from filmkit import shot,imaging as im; filmkit.register()
W=f'{F}/shot_{c}'; sc=bpy.context.scene
for o in list(sc.objects): bpy.data.objects.remove(o)
p=sc.filmkit_shot; p.footage=f'{F}/{c}.mov'; p.work=W; p.fps=50; p.lens=20; p.world='X:/film-project/world/village/village_layout.blend'; p.world_scene='Village Layout'; sc.cursor.location=(float(x),float(y),3)
D=json.load(open(W+'/placed.json')); n=D['frames']; ids=[s['id'] for s in D['subjects']]; name={1:'body',2:'nearf',3:'farf'}; layered=len(ids)>1
def one(i):
    out=shot.frame_file(p,'relight',i+1); lv=None
    if not os.path.exists(out) or 'level' not in D['subjects'][0]:
        K=shot.read(f'{W}/clean/{i:04d}.png'); lg=np.zeros_like(K); lg[...]=(.5,.5,.5,1); ys,xs=np.nonzero(K[...,3]>.004); b=(slice(max(0,ys.min()-12),ys.max()+13),slice(max(0,xs.min()-12),xs.max()+13)) if len(ys) else (slice(0,1),slice(0,1)); lg[b]=im.relight_pass(K[b][...,:3],K[b][...,3]); hit=K[...,3]>.9; lv=float(np.median(lg[...,2][hit])) if hit.sum()>500 else None; shot.write(out,lg,16)
    for j in ids:
        src=f'{W}/{name[j] if layered else "clean"}/{i:04d}.png'; dst=shot.frame_file(p,'actor'+('' if j==1 else str(j)),i+1)
        if not os.path.exists(dst) or os.path.getmtime(dst)<os.path.getmtime(src): (os.path.exists(dst) and os.remove(dst)); os.link(src,dst)
    return lv
for k in ['actor','relight']+[a+str(j) for j in ids if j>1 for a in('actor','relight')]: shot.folder(p,k)
with ThreadPoolExecutor(4) as e: lv=[v for v in e.map(one,range(n)) if v]
if lv:
    for s in D['subjects']: s['level']=float(np.median(lv))**2
    json.dump(D,open(W+'/placed.json','w'))
for j in ids:
    if j>1: shutil.copy(shot.frame_file(p,'relight',1),shot.frame_file(p,f'relight{j}',1))
print('BUILD',bpy.ops.filmkit.step(step='build'),p.status,flush=True)
first=next(i for i in bpy.data.images if i.library is None and i.filepath.replace('\\','/').endswith('/relight/relight_0001.png'))
for m in bpy.data.materials:             # all layers of a clip share one set of relight pictures
    if m.library is None and m.node_tree:
        for q in m.node_tree.nodes:
            if q.type=='TEX_IMAGE' and q.image and '/relight' in q.image.filepath.replace('\\','/') and q.image!=first: q.image=first
spot=bpy.data.objects['FK_Spot']; spot.rotation_euler.z=math.radians(float(turn)); bpy.ops.filmkit.drop(); p.world_time=float(hour)
if layered:
    for o in bpy.data.objects:
        if o.name.startswith(shot.CASTER+'_'): o.hide_render=True
if os.path.exists(W+'/replace.json'): import cubeswap; cubeswap.add(sc,spot,W,D)
sc.frame_start,sc.frame_end=1,n; bpy.ops.filmkit.refresh(); sc.render.image_settings.file_format='PNG'; sc.frame_set(max(1,n//2)); bpy.ops.wm.save_as_mainfile(filepath=f'{W}/shot_{c}.blend',compress=True); print('SAVED',flush=True)
sc.render.resolution_percentage=50
for f in fr.split(','): sc.frame_set(int(f)); sc.render.filepath=f'{S}/t/{c}_{int(f):04d}.png'; bpy.ops.render.render(write_still=True)
print('DONE')
