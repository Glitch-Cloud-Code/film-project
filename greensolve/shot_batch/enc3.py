import bpy,sys,glob,os
d,o=sys.argv[sys.argv.index('--')+1:]; L=[os.path.basename(p) for p in sorted(glob.glob(d+'/f_*.png'))]; n=len(L); sc=bpy.context.scene; r=sc.render; st=sc.sequence_editor_create().strips.new_image('a',d+'/'+L[0],1,1); [st.elements.append(x) for x in L[1:]]
r.resolution_x,r.resolution_y,r.resolution_percentage=1920,1080,100; r.fps=50; sc.frame_start,sc.frame_end=1,n; sc.view_settings.view_transform='Standard'
r.image_settings.media_type='VIDEO'; r.image_settings.file_format='FFMPEG'; r.ffmpeg.format,r.ffmpeg.codec='MPEG4','H264'; r.ffmpeg.constant_rate_factor='HIGH'; r.use_file_extension=False; r.filepath=o; bpy.ops.render.render(animation=True); print('ENCODED',n)
