import bpy,sys
D,a,b=sys.argv[sys.argv.index('--')+1:]; sc=bpy.context.scene; sc.frame_start=int(a); sc.frame_end=int(b); sc.render.image_settings.file_format='PNG'; sc.render.filepath=D+'/render/comp_####'; bpy.ops.render.render(animation=True)
