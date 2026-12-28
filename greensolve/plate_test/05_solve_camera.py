import bpy,sys,json,time,numpy as np
D,mode=sys.argv[sys.argv.index('--')+1:]; t0=time.time(); N=215
clip=bpy.data.movieclips.load(D+('/boost/boost_0001.png' if mode=='blender' else '/frames/plate_0001.png')); sc=bpy.context.scene; sc.frame_end=N
win=bpy.context.window_manager.windows[0]; area=win.screen.areas[0]; area.type='CLIP_EDITOR'; sp=area.spaces.active; sp.clip=clip; sp.mode='TRACKING'
ctx=dict(window=win,area=area,region=[r for r in area.regions if r.type=='WINDOW'][0],space_data=sp)
trk=clip.tracking; st=trk.settings; T=trk.tracks; B=json.load(open(D+'/blobs.json'))
if mode=='blobs':
    for i,b in enumerate(B):
        t=T.new(name=f'c{i:02d}',frame=b[0][0]); have={p[0] for p in b}
        for f,x,y,a in b: t.markers.insert_frame(f,co=(x/1920,1-y/1080))
        last=b[-1][0]
        for f in range(b[0][0],last+2):
            if f not in have and f<=N: t.markers.insert_frame(f,co=t.markers.find_frame(f-1).co).mute=True
else:
    st.default_search_size=71; st.default_motion_model='Affine'; st.default_correlation_min=.8
    with bpy.context.temp_override(**ctx):
        for i,b in enumerate(B):
            m=b[len(b)//2]; w=min(75,max(21,int(1.7*m[3]**.5)+12)); st.default_pattern_size=w; st.default_search_size=w+40
            t=T.new(name=f'c{i:02d}',frame=m[0]); t.markers[0].co=(m[1]/1920,1-m[2]/1080)
        for f0 in sorted({b[len(b)//2][0] for b in B}):
            for i,b in enumerate(B): T[f'c{i:02d}'].select=b[len(b)//2][0]==f0
            for back in(False,True):
                sc.frame_set(f0); sp.clip_user.frame_current=f0; bpy.ops.clip.track_markers(backwards=back,sequence=True)
        for i,b in enumerate(B):   # keep only frames where the cross was really visible
            ok={p[0]:p for p in b}
            for m in T[f'c{i:02d}'].markers:
                p=ok.get(m.frame)
                if p is None or np.hypot(m.co[0]*1920-p[1],(1-m.co[1])*1080-p[2])>4: m.mute=True
print('tracked',round(time.time()-t0,1),flush=True)
cam=trk.camera; cam.sensor_width=36; cam.focal_length=28; cam.distortion_model='POLYNOMIAL'
st.use_keyframe_selection=True; st.refine_intrinsics_focal_length=True
with bpy.context.temp_override(**ctx):
    for it in range(8):
        st.refine_intrinsics_radial_distortion=it>0
        try: r=str(bpy.ops.clip.solve_camera())
        except RuntimeError as e: r=str(e)[:80]
        rec=trk.reconstruction; E=sorted(((t.average_error,t.name) for t in T if t.has_bundle),reverse=True)
        print('solve',it,r,rec.is_valid,'err',round(rec.average_error,3),'f35',round(cam.focal_length,2),'k1',round(cam.k1,4),'k2',round(cam.k2,4),'cams',len(rec.cameras),'tracks',len(E),'worst',[(n,round(e,2)) for e,n in E[:4]],round(time.time()-t0,1),flush=True)
        if it>1 and (not E or E[0][0]<1.0 or len(E)<14): break
        if it>=1:
            for t in T: t.select=t.has_bundle and t.average_error>=max(1.0,E[min(1,len(E)-1)][0])
            if any(t.select for t in T): bpy.ops.clip.delete_track()
rec=trk.reconstruction
json.dump(dict(f_px=cam.focal_length/36*1920,k1=cam.k1,k2=cam.k2,k3=cam.k3,cams={c.frame:[list(r) for r in c.matrix] for c in rec.cameras},pts={t.name:list(t.bundle) for t in T if t.has_bundle}),open(f'{D}/solve_{mode}.json','w'))
bpy.ops.wm.save_as_mainfile(filepath=f'{D}/track_{mode}.blend')
