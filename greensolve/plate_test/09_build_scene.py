import bpy,sys,json,math,time
from mathutils import Matrix,Vector
D=sys.argv[sys.argv.index('--')+1]; A=json.load(open(D+'/aligned.json')); SPOT=Vector((11,-7,1.22)); HEAD=math.radians(180)
sc=bpy.context.scene; sc.name='Actor Test'
for o in list(sc.objects): bpy.data.objects.remove(o)
with bpy.data.libraries.load('X:/film-project/world/village/village_layout.blend',link=True) as (s,t): t.scenes=['Village Layout']
v=t.scenes[0]; sc.background_set=v; sc.world=v.world
sc.render.engine=v.render.engine; vs=sc.view_settings; vs.view_transform=v.view_settings.view_transform; vs.exposure=v.view_settings.exposure; print('view',vs.view_transform,vs.look)
sc.render.resolution_x,sc.render.resolution_y=1280,720; sc.render.fps=30; sc.frame_start=1; sc.frame_end=215; sc.eevee.taa_render_samples=16
col=bpy.data.collections.new('Actor_Test'); sc.collection.children.link(col)
cd=bpy.data.cameras.new('SolvedCam'); cam=bpy.data.objects.new('SolvedCam',cd); col.objects.link(cam); sc.camera=cam; cd.sensor_width=36; cd.lens=A['f_px']/1920*36; cam.rotation_mode='QUATERNION'
root=Matrix.Translation(SPOT)@Matrix.Rotation(HEAD,4,'Z')
me=bpy.data.meshes.new('ActorCard'); hw=960/A['f_px']; hh=hw*9/16; me.from_pydata([(-hw,-hh,-1),(hw,-hh,-1),(hw,hh,-1),(-hw,hh,-1)],[],[(0,1,2,3)]); uv=me.uv_layers.new()
for l,c in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]): l.uv=c
card=bpy.data.objects.new('ActorCard',me); col.objects.link(card); card.rotation_mode='QUATERNION'
q0=None
for k in range(1,216):
    M=root@Matrix(A['cams'][str(k)]); l,q,_=M.decompose()
    if q0 and q0.dot(q)<0: q=-q
    q0=q; dep=-(M.inverted()@SPOT).z*.97
    for o in(cam,card): o.location=l; o.rotation_quaternion=q; o.keyframe_insert('location',frame=k); o.keyframe_insert('rotation_quaternion',frame=k)
    card.scale=(dep,)*3; card.keyframe_insert('scale',frame=k)
m=bpy.data.materials.new('Actor'); m.use_nodes=True; N=m.node_tree.nodes; L=m.node_tree.links; N.clear()
im=bpy.data.images.load(D+'/actor/actor_0001.png'); im.source='SEQUENCE'; tx=N.new('ShaderNodeTexImage'); tx.image=im; iu=tx.image_user; iu.frame_duration=215; iu.frame_start=1; iu.use_auto_refresh=True; tx.extension='CLIP'
em=N.new('ShaderNodeEmission'); em.inputs[1].default_value=.9; tr=N.new('ShaderNodeBsdfTransparent'); mx=N.new('ShaderNodeMixShader'); ou=N.new('ShaderNodeOutputMaterial')
L.new(tx.outputs[0],em.inputs[0]); L.new(tx.outputs[1],mx.inputs[0]); L.new(tr.outputs[0],mx.inputs[1]); L.new(em.outputs[0],mx.inputs[2]); L.new(mx.outputs[0],ou.inputs[0]); m.surface_render_method='DITHERED'; me.materials.append(m)
bpy.ops.wm.save_as_mainfile(filepath=D+'/actor_test_scene.blend',relative_remap=False)
for f in(1,108,215):
    t=time.time(); sc.frame_set(f); sc.render.filepath=f'{D}/check_{f:03d}.png'; bpy.ops.render.render(write_still=True); print('RENDER',f,round(time.time()-t,1),flush=True)
