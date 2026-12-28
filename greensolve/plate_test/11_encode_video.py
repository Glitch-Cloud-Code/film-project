import bpy,sys,os
D=sys.argv[sys.argv.index('--')+1]; sc=bpy.context.scene; se=sc.sequence_editor_create(); st=se.strips.new_image('c',D+'/render/comp_0001.png',1,1)
for i in range(2,216): st.elements.append(f'comp_{i:04d}.png')
sc.frame_start=1; sc.frame_end=215; r=sc.render; r.resolution_x,r.resolution_y=1280,720; r.fps=30; sc.view_settings.view_transform='Standard'
r.image_settings.media_type='VIDEO'; r.image_settings.file_format='FFMPEG'; r.ffmpeg.format='MPEG4'; r.ffmpeg.codec='H264'; r.ffmpeg.constant_rate_factor='HIGH'; r.filepath=D+'/actor_in_village.mp4'; r.use_file_extension=False; bpy.ops.render.render(animation=True)
