import bpy,sys,time
sys.dont_write_bytecode=True; sys.path.insert(0,'X:/film-project/greensolve/blender_addon'); import filmkit; from filmkit import shot; filmkit.register()
a=sys.argv[sys.argv.index('--')+1:]; p=bpy.context.scene.filmkit_shot; p.footage=a[0]; p.work=a[1]
shot.write_hints=lambda *x:None; shot.groups_of=lambda *x:{1:[1]}      # the masks are already in the folder
t=time.time(); print('STEP key',bpy.ops.filmkit.step(step='key'),round(time.time()-t),p.status,p.fps,flush=True)
