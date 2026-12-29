# shot 26 as a swim along the creek.  blender -b --addons filmkit --python swim26.py -- F
import bpy,sys,math,numpy as np
from mathutils import Vector
F=sys.argv[-1]; W=F+'/shot_26'; bpy.ops.wm.open_mainfile(filepath=W+'/render_copy_user.blend'); sc=bpy.context.scene; V=sc.background_set; cam=sc.camera; spot=bpy.data.objects['FK_Spot']; A,Z=285,1108; n=Z-A+1
for o in list(sc.objects):
    if o.library is None and (o.name.startswith(('FK_Shadow','FK_Contact','FK_Cube','Horadric')) or o.name=='FK_Actor_2'): bpy.data.objects.remove(o)
for im in bpy.data.images:
    q=im.filepath.replace('\\','/')
    if im.library is None and '/actor/actor_' in q: print('IMG',im.name,im.source,q); im.filepath=W+'/swim/actor_0285.png'; print('IMG now',im.filepath)
c=bpy.data.objects['west_creek']; mi=[m.name for m in c.data.materials].index('kit_water'); fw={i for p in c.data.polygons if p.material_index==mi for i in p.vertices}; P=np.array([c.matrix_world@c.data.vertices[i].co for i in fw])
# points of the water surface: middle and height per step from south to north
ys=np.arange(-27,2,.5); mid=[]
for y in ys:
    q=P[abs(P[:,1]-y)<.45]; mid.append(((q[:,0].min()+q[:,0].max())/2,q[:,2].max(),q[:,0].max()-q[:,0].min()) if len(q) else (np.nan,)*3)
mid=np.array(mid); ok=~np.isnan(mid[:,0]); C=np.stack([np.interp(ys,ys[ok],mid[ok,0]),ys,np.interp(ys,ys[ok],mid[ok,1])],1); print('CREEK',[(float(y),*[round(float(v),2) for v in m]) for y,m in zip(ys[::4],mid[::4])])
fine=np.arange(-27,1.5,.05); sm=lambda v,s: np.convolve(np.pad(v,200,'edge'),(lambda g:g/g.sum())(np.exp(-np.linspace(-3,3,2*int(3*s/.05)+1)**2/2)),'same')[200:-200]; X=sm(np.interp(fine,ys,C[:,0]),.9); H=sm(np.interp(fine,ys,C[:,2]),.5); arc=np.concatenate([[0],np.cumsum(np.hypot(np.diff(X),.05))])
sc.frame_set(600); r=sc.render; m=cam.matrix_world.copy(); fr=[v for v in cam.data.view_frame(scene=sc)]; tr,br,bl,tl=fr
def on(px,py,z):
    u,v=px/1920,py/1080; d=(m@(tl+(tr-tl)*u+(bl-tl)*v))-m.translation; k=(z-m.translation.z)/d.z; return m.translation+d*k
z0=spot.matrix_world.translation.z; feet,hand,mitte=on(1560,360,z0),on(80,960,z0),on(850,640,z0); ax=hand-feet; axis=math.atan2(ax.y,ax.x); off=mitte-spot.matrix_world.translation; rz=spot.rotation_euler.z; print('BODY',mitte[:],'length',ax.length,'axis',math.degrees(axis))
s0=np.interp(mitte.y,fine,arc); v=.62; t=np.arange(n)/50; s=s0+v*t+.035*np.sin(t*2*math.pi/1.12)*np.clip(t,0,1); K=np.array([]); y=np.interp(s,arc,fine); x=np.interp(y,fine,X); z=np.interp(y,fine,H); tang=np.unwrap(np.arctan2(np.interp(y+.8,fine,X)*0+1.6,np.interp(y+.8,fine,X)-np.interp(y-.8,fine,X))); g=np.exp(-np.linspace(-3,3,121)**2/2); tang=np.convolve(np.pad(tang,60,'edge'),g/g.sum(),'valid'); dr=tang-axis
loc=[]
for i in range(n): a=dr[i]; loc.append((x[i]-(math.cos(a)*off.x-math.sin(a)*off.y),y[i]-(math.sin(a)*off.x+math.cos(a)*off.y),z[i]+.03+.015*math.sin(t[i]*5.6)))
print('SWIM from',round(x[0],2),round(y[0],2),'to',round(x[-1],2),round(y[-1],2),'water',z[0].round(2),z[-1].round(2),'turn',np.degrees(dr[[0,n//2,-1]]).round(1))
def key(o,path,arr,idx=None):
    a=o.animation_data_create()
    if a.action is None: a.action=bpy.data.actions.new(o.name+'_move')
    for i in range(arr.shape[1]):
        j=idx if idx is not None else i; fc=a.action.fcurve_ensure_for_datablock(o,path,index=j); fc.keyframe_points.clear(); fc.keyframe_points.add(len(arr)); fc.keyframe_points.foreach_set('co',np.column_stack([np.arange(A,Z+1),arr[:,i]]).ravel()); fc.keyframe_points.foreach_set('interpolation',[1]*len(arr)); fc.update()
key(spot,'location',np.array(loc)); key(spot,'rotation_euler',(rz+dr)[:,None],2)
sc.frame_start,sc.frame_end=A,Z; sc.frame_set(A); bpy.ops.wm.save_as_mainfile(filepath=W+'/shot_26_swim.blend',compress=True); print('BUILT')
