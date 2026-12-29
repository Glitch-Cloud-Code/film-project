import bpy,sys
sys.dont_write_bytecode=True; sys.path.insert(0,'X:/film-project/greensolve/blender_addon'); import filmkit; filmkit.register()
S,blend,day,night=sys.argv[sys.argv.index('--')+1:]; bpy.ops.wm.open_mainfile(filepath=blend); sc=bpy.context.scene; p=sc.filmkit_shot
def go(fr,t):
    for f in fr.split(','): sc.frame_set(int(f)); sc.render.filepath=f'{S}/t3/{t}{f}.png'; bpy.ops.render.render(write_still=True)
go(day,''); p.world_time=20.5; bpy.ops.filmkit.refresh(); go(night,'e'); print('STILLS')
