"""Ornate cubes on the panel's cube empties: they follow every correction made in the panel."""
import bpy,json,horadric,numpy as np
from filmkit import cubes,shot
def add(sc,spot,W,D):
    cubes.place(sc,only_existing=False); R=json.load(open(W+'/replace.json')); T={q['uid']:q['track'] for q in json.load(open(W+'/cubes.json'))['cubes']}; col=bpy.data.collections.new('Horadric_Cubes'); sc.collection.children.link(col); em={o['filmkit_cube']:o for o in sc.objects if o.library is None and o.get('filmkit_cube')}; made=[]
    for q in R:
        if q['uid'] not in em: continue
        o=horadric.cube('Horadric_'+('glowing' if q['glow'] else 'plain'),q['glow'],col); o.parent=em[q['uid']]; o.visible_shadow=False
        for h in o.children_recursive: h.visible_shadow=False
        made.append((q,o))
        s=D.get('cube_scale',{}).get(q['uid'])
        if s:             # same place and size in the picture, nearer to the camera
            fl=np.diag([1.,-1.,-1.]); tk=T[q['uid']]; ok=[i for i,v in enumerate(tk) if v and v.get('R') and v.get('kind')!='hidden']; i0=ok[len(ok)//2]; sc.frame_set(i0+1); bpy.context.view_layer.update(); ml=np.array(em[q['uid']].matrix_local); r0=fl@np.array(tk[i0]['R']); tr=fl@np.array(tk[i0]['T'])/1000; print('EMPTY offset mm',np.round((ml[:3,3]-tr)*1000,2)); turn=r0.T@(ml[:3,:3]/np.linalg.norm(ml[:3,:3],axis=0)); size=float(np.linalg.norm(ml[:3,0])); base=o.scale.copy(); home=o.location.copy(); last=None
            for i in ok:
                now=round(s[i],5)
                r=fl@np.array(tk[i]['R'])@turn; v=r.T@((now-1)*(fl@np.array(tk[i]['T'])/1000))/size; o.location=[home[a]*now+v[a] for a in range(3)]; o.scale=base*now; o.keyframe_insert('location',frame=i+1); o.keyframe_insert('scale',frame=i+1)
        if not q['glow']: continue
        fc=[c for c in bpy.data.objects if c.library is None and c.name.startswith('FK_Actor')]; front=[c for c in fc if c.name!='FK_Actor']
        for nm,off,rec,ob in (('Glow_world',.15,'EXCLUDE',front+[o]),('Glow_fingers',.287,'INCLUDE',front)):
            l=bpy.data.lights.new(nm,'POINT'); l.color,l.energy,l.shadow_soft_size,l.use_shadow=(1.,.42,.12),4.,.035,False; g=bpy.data.objects.new(nm,l); col.objects.link(g); g.parent=bpy.data.objects[shot.CAMERA]; rc=bpy.data.collections.new(nm+'_receivers'); g.light_linking.receiver_collection=rc
            for h in ob: rc.objects.link(h)
            for ch in rc.collection_objects: ch.light_linking.link_state=rec
            was=None
            for i,e in enumerate(T[q['uid']]):
                on=bool(e and e.get('R') and e.get('kind')!='hidden')
                if on: v=[e['T'][0]/1000,-e['T'][1]/1000,-e['T'][2]/1000]; m=sum(a*a for a in v)**.5; g.location=[a*(1-off/m) for a in v]; g.keyframe_insert('location',frame=i+1)
                if on!=was: l.energy=4. if on else 0.; l.keyframe_insert('energy',frame=i+1); was=on
    print('CUBES',[(q['name'],o.name) for q,o in made],flush=True)
