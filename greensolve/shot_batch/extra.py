# builds shot 8 running forward, the wolf chase and the boar.  blender -b --addons filmkit --python extra.py -- S F run|wolves|boar
import bpy,sys,os,json,math,random,numpy as np
from mathutils import Vector,Quaternion,Matrix
sys.dont_write_bytecode=True; S,F,what=sys.argv[sys.argv.index('--')+1:]; W='X:/film-project/.claude/worktrees/filmkit-cube-correction-b667b3/world'; sys.path.insert(0,W)
import char_anim,char_geo
src={'run':8,'wolves':8,'boar':7}[what]; bpy.ops.wm.open_mainfile(filepath=f'{F}/shot_{src}/render_copy_user.blend' if src==8 else f'{F}/shot_7/render_copy.blend')
sc=bpy.context.scene; V=sc.background_set; cam0=sc.camera; spot=bpy.data.objects['FK_Spot']; sc.frame_set(1); p0=spot.matrix_world.translation.copy()
hidden=[o for o in V.objects if o.type=='MESH' and any(k in o.name for k in('wolf','boar','walker'))]
for o in hidden: o.hide_viewport=True
win=bpy.context.window; win.scene=V; dg=bpy.context.evaluated_depsgraph_get(); isg=lambda n:n.startswith(('terrain','road')) or '_path' in n
def ground(x,y):
    z=20
    for _ in range(40):
        h,l,n,i,o,m=V.ray_cast(dg,Vector((x,y,z)),Vector((0,0,-1)))
        if not h: return None
        if isg(o.name): return l.z
        z=l.z-.05
bob=[]                                                    # hand-held movement of the real camera
win.scene=sc
for f in range(1,sc.frame_end+1): sc.frame_set(f); bob.append(np.array(cam0.matrix_basis) if cam0.parent else np.array(cam0.matrix_world))
loc=np.array([b[:3,3] for b in bob]); eul=np.array([Matrix(b).to_euler('XYZ') for b in bob]); eul=np.unwrap(eul,axis=0); sm=lambda a,w=75: np.stack([np.convolve(np.pad(a[:,k],w,'edge'),np.ones(2*w+1)/(2*w+1),'valid') for k in range(a.shape[1])],1); dl=loc-sm(loc); de=eul-sm(eul)
win.scene=V
A=Vector((p0.x,p0.y)); d=Vector((.555,-.832)).normalized(); s=Vector((d.y,-d.x))
K=np.array([-1,0,3,8,13,19.5,24,28,33,38,46.]); L=np.array([0,0,0,-.4,-1.2,-2.0,-.8,.9,2.2,2.5,2.5])
def lat(k):                                               # smooth curve between the two houses
    x=np.linspace(-1,46,941); y=np.interp(x,K,L); g=np.exp(-np.linspace(-2.5,2.5,61)**2/2); y=np.convolve(np.pad(y,30,'edge'),g/g.sum(),'valid'); return np.interp(k,x,y)
def at(k,off=0): q=A+d*k+s*(lat(k)+off); return q.x,q.y
def way(off,a,b,n=.2):                                    # points on the ground, height smoothed
    ks=np.arange(a,b,n); P=np.array([at(k,off) for k in ks]); z=np.array([ground(*p) for p in P],float); bad=np.isnan(z); z[bad]=np.interp(ks[bad],ks[~bad],z[~bad]); z=np.convolve(np.pad(z,4,'edge'),np.ones(9)/9,'valid'); return np.column_stack([P,z])
def key(o,path,arr,idx=None):
    a=o.animation_data_create()
    if a.action is None or a.action.library: a.action=bpy.data.actions.new(o.name+'_move')
    for i in range(arr.shape[1]):
        j=idx if idx is not None else i; fc=a.action.fcurve_ensure_for_datablock(o,path,index=j); fc.keyframe_points.clear(); fc.keyframe_points.add(len(arr)); fc.keyframe_points.foreach_set('co',np.column_stack([np.arange(1,len(arr)+1),arr[:,i]]).ravel()); fc.keyframe_points.foreach_set('interpolation',[1]*len(arr)); fc.update()
def animal(name,rec,keys):
    ns=dict(bpy=bpy,json=json,math=math,Vector=Vector,Quaternion=Quaternion,Matrix=Matrix,Stop=Exception,random=random); exec(open(W+'/char_bl.py',encoding='utf-8').read(),ns); m=char_geo.make(rec['spec']); sc['dungeon']=1
    global dg; win.scene=sc; ob=ns['char_build'](sc,dict(name=name,mesh={k:m[k] for k in('verts','faces','cols','vb','bones')},keys=char_anim.packed(keys),rec=rec,cycle=False)); win.scene=V; dg=bpy.context.evaluated_depsgraph_get(); return ob
acts=char_anim.load_actions(); rec={n:json.loads(bpy.data.objects[n]['character']) for n in('wolf1','wolf2','wolf3','boar2')}; rig=lambda r:char_anim.Rig(char_geo.make(r['spec']))
def noactor():
    for o in list(sc.objects):
        if o.library is None and o.name.startswith('FK_') and o not in(spot,cam0): bpy.data.objects.remove(o)
    c=bpy.data.objects.new('Camera_'+what,bpy.data.cameras.new('Camera_'+what)); col=bpy.data.collections.new('Camera_'+what); sc.collection.children.link(col); col.objects.link(c); c.data.clip_start=.02; c.data.clip_end=cam0.data.clip_end; return c
if what=='run':
    n=sc.frame_end; v=3.1; P=way(0,-1,44); ks=np.arange(-1,44,.2); arc=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(P[:,:2],axis=0),axis=1))]); arc-=np.interp(0,ks,arc); t=np.arange(n)/50; D=v*t; k=np.interp(D,arc,ks); xyz=np.stack([np.interp(k,ks,P[:,i]) for i in range(3)],1)
    x=np.clip(D/6.5,0,1); xyz[:,2]+=(p0.z-xyz[0,2])*(1-x*x*(3-2*x))      # starts at the placed height, comes down the slope
    h=lambda q: math.atan2(at(q+1.2)[1]-at(q-1.2)[1],at(q+1.2)[0]-at(q-1.2)[0]); H=np.unwrap([h(q) for q in k]); print('RUN start',p0[:],'ground',xyz[0],'end',xyz[-1],'turn deg',np.degrees(H-H[0]).min().round(1),np.degrees(H-H[0]).max().round(1))
    rz=spot.rotation_euler.z; key(spot,'location',xyz); key(spot,'rotation_euler',(rz+H-H[0])[:,None],2); out=f'{F}/shot_8/shot_8_run.blend'
elif what=='wolves':
    n=350; c=noactor(); keys={}
    for nm,off,a,b,sp in(('wolf1',-.95,.9,34.0,.95),('wolf2',.1,2.2,36.6,.97),('wolf3',1.0,.4,33.2,.96)):
        r=rec[nm]; g=rig(r); W2=way(off,a,b+1); hd=math.degrees(math.atan2(d.x,-d.y)); want=(b-a)/(7.6*g.speed[1]); o=char_anim.compile(g,acts,[{'move':W2.tolist(),'run':1,'speed':want}],W2[0].tolist(),hd,50,first=-28,every=1); keys[nm]=o; animal('chase_'+nm,dict(r,name=nm),o); print('WOLF',nm,'speed',round(want*g.speed[1],2),'frames',o['frames'][0],o['frames'][-1])
    o=keys['wolf2']; fr=np.array(o['frames']); X=np.array(o['loc']); X=np.stack([np.interp(np.arange(1,n+1),fr,X[:,i]) for i in range(3)],1); lead=(X[:,:2]-np.array(A))@np.array(d); u=np.linspace(0,1,n); gap=5.6-3.5*(u*u*(3-2*u)); ck=np.convolve(np.pad(lead+gap,12,'edge'),np.ones(25)/25,'valid')
    C=way(.25,-1,46); ks=np.arange(-1,46,.2)[:len(C)]; pos=np.stack([np.interp(ck,ks,C[:,i]) for i in range(3)],1); pos[:,2]+=.8; tgt=X+np.array([0,0,.55]); tgt=np.stack([np.convolve(np.pad(tgt[:,i],10,'edge'),np.ones(21)/21,'valid') for i in range(3)],1)
    E=[]
    for i in range(n): q=(Vector(tgt[i])-Vector(pos[i])).to_track_quat('-Z','Y').to_euler('XYZ'); E.append(q)
    E=np.unwrap(np.array(E),axis=0)+de[:n]*1.0; pos[:,2]+=dl[:n,2]*1.3; pos[:,0]+=dl[:n,0]; pos[:,1]+=dl[:n,1]; key(c,'location',pos); key(c,'rotation_euler',E); print('CAMW',pos[[0,100,349]].round(2).tolist(),X[[0,100,349]].round(2).tolist(),np.isnan(pos).sum(),np.isnan(E).sum(),ck[[0,349]],np.isnan(C).sum(),len(C)); c.data.lens=24; out=f'{F}/shot_wolves/shot_wolves.blend'
else:
    n=400; c=noactor(); r=rec['boar2']; g=rig(r); b=Vector((-19.0,-52.0)); a2=Vector((p0.x,p0.y)); e=(a2-b).normalized(); z=ground(*b); face=math.degrees(math.atan2(e.x,-e.y)); q=dict(frames=[],loc=[],heading=[],quat=[],hips=[],scale=[]); prev=None; turn=0; w=0
    for f in range(1,n+1):
        t=(f-1)/50; w=3.0*min(1,max(0,(t-3.2)/1.7))**2; turn+=w*360/50; m=min(1,w/2)
        tr=char_anim.track; nod=[(0,[0,0,0]),(.9,[0,0,0]),(1.25,[-4,13,4]),(2.1,[-4,13,4]),(2.4,[-6,-9,-6]),(3.0,[-6,-9,-6]),(3.3,[0,0,0]),(9,[0,0,0])]; hv=tr(nod,t,9,False); br=math.sin(t*2.6); T=dict(neck=[-20-3*br*.4,0,hv[2]],head=[-7+hv[0],hv[1],hv[2]],tail=[8+30*m,0,10*math.sin(t*5)*(1-m)],jaw=[12*m,0,0])
        if t>3.0 and t<3.6: T['head'][0]-=10*math.sin((t-3)/.6*math.pi)
        qq,lo,scl=g.solve(T,(0,0,-.012*(1+br)*(1-m)),{i:(0,.16*m,0,0) for i in range(4)}); qq=qq if prev is None else np.where((qq*prev).sum(1)[:,None]<0,-qq,qq); prev=qq
        q['frames'].append(f); q['loc'].append([b.x,b.y,z]); q['heading'].append(face+turn); q['quat'].append(qq); q['hips'].append(lo); q['scale'].append(scl)
    animal('spin_boar',r,q); cp=b+e*2.7; pz=ground(*cp); base=Vector((cp.x,cp.y,pz+.42)); aim=(Vector((b.x,b.y,z+.52))-base).to_track_quat('-Z','Y').to_euler('XYZ'); key(c,'location',np.array(base)+dl[:n]*.35); key(c,'rotation_euler',np.array(aim)+de[:n]*.35); c.data.lens=36; print('BOAR',b[:],z,'cam',base[:],'ground there',pz)
    sc.render.use_motion_blur=True; sc.render.motion_blur_shutter=.45; sc.eevee.motion_blur_steps=6; out=f'{F}/shot_boar/shot_boar.blend'
if what!='run': sc.camera=c
for o in hidden: o.hide_viewport=False
win.scene=sc; sc.frame_start,sc.frame_end=1,n; sc.frame_set(1); bpy.ops.wm.save_as_mainfile(filepath=out,compress=True); print('BUILT',what,out,n)
