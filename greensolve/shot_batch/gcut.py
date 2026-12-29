# where the world stands in front of the actor's picture.  blender -b --addons filmkit --python gcut.py -- SHOT.blend STEP
import bpy,sys,math,numpy as np
from mathutils import Vector
p,step=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.open_mainfile(filepath=p); sc=bpy.context.scene; V=sc.background_set; cam=sc.camera; win=bpy.context.window; a=bpy.data.objects['FK_Actor']; t=p.split('/')[-2]
print('CUT',t,'scale',a.scale[:],'delta',a.delta_scale[:],'verts',[[round(x,2) for x in v.co] for v in a.data.vertices][:4],'par',a.parent.name)
q=[]
for f in range(sc.frame_start,sc.frame_end+1,int(step)):
    sc.frame_set(f); m=cam.matrix_world.copy(); am=a.matrix_world.copy(); vs=[m.inverted()@(am@v.co) for v in a.data.vertices]; d=-np.mean([v.z for v in vs]); fr=cam.data.view_frame(scene=sc); q.append((f,m,d,fr))
img=next(n.image for mt in a.data.materials for n in mt.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and '/actor' in n.image.filepath.replace('\\','/')); folder=bpy.path.abspath(img.filepath).replace('\\','/').rsplit('_',1)[0]
win.scene=V; out=[]
for f,m,d,(tr,br,bl,tl) in q:
    V.frame_set(f); g=bpy.context.evaluated_depsgraph_get(); im=bpy.data.images.load(f'{folder}_{f:04d}.png'); w,h=im.size; al=np.empty(w*h*4,np.float32); im.pixels.foreach_get(al); al=al.reshape(h,w,4)[...,3]; bpy.data.images.remove(im); worst=9; n=0
    for y in range(4,h,60):
        for x in range(20,w,60):
            if al[y,x]<.6: continue
            c=bl+(br-bl)*(x/w)+(tl-bl)*(y/h); wd=(m.to_3x3()@Vector(c)).normalized(); ok,l,_n,_i,o,_m=V.ray_cast(g,m.translation+wd*.03,wd)
            if ok:
                z=-(m.inverted()@l).z
                if z<d: n+=1; worst=min(worst,z/d); nm=o.name
    if n: out.append((f,n,round(worst,2),nm))
print('CUT',t,'card distance',[round(x[2],2) for x in q[::max(1,len(q)//5)]],'frames cut',len(out),'of',len(q),out[:60])
