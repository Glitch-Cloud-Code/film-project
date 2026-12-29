import bpy,sys,math
for c in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.open_mainfile(filepath=f'X:/film-project/greensolve/data/real_test_footage/shot_{c}/shot_{c}.blend'); sc=bpy.context.scene; o=bpy.data.objects['FK_Spot']; p=sc.filmkit_shot if hasattr(sc,'filmkit_shot') else None
    print('WHERE',c,'spot',[round(v,2) for v in o.location],'turn',round(math.degrees(o.rotation_euler.z),1),'scale',round(o.scale.x,2),'hour',p and round(p.world_time,2),'frames',sc.frame_start,sc.frame_end,'res',sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage,'fps',sc.render.fps,'cam',sc.camera.name,'engine',sc.render.engine)
