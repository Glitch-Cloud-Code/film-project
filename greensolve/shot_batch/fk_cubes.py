# the panel's own cube tracking, run without a window; leaves cubes.json in the shot folder
import bpy,sys,json,time
sys.dont_write_bytecode=True; sys.path.insert(0,'X:/film-project/greensolve/blender_addon'); import filmkit; from filmkit import cubes; filmkit.register()
F,c,looks=sys.argv[sys.argv.index('--')+1:]; sc=bpy.context.scene; p=sc.filmkit_shot; p.footage=f'{F}/{c}.mov'; p.work=f'{F}/shot_{c}'; p.fps=50; p.lens=20; t=time.time()
for k in looks.split(','): bpy.ops.filmkit.cube_add(name=k,look={'white':'WHITE','green':'COLOUR','any':'ANY'}[k])
print('FOLLOW',c,bpy.ops.filmkit.cube_step(step='follow_all'),p.status,round(time.time()-t),'s')
d=cubes.load(sc)
for q in d['cubes']:
    k={}; 
    for e in q['track']: a=e['kind'] if e else 'none'; k[a]=k.get(a,0)+1
    print('RESULT',c,q['name'],k)
P=sc.filmkit_cubes
for a in range(len(P.items)): P.active=a; print('DOUBTS',c,P.items[a].name,[(r.first,r.last,r.why) for r in P.doubts][:25])
