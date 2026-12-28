import bpy,sys,os,time,re,importlib,glob
a=sys.argv[sys.argv.index('--')+1:]; frames,hints,out,limit=a[0],a[1],a[2],float(a[3])
sys.path.insert(0,os.path.expandvars(r'%APPDATA%/Blender Foundation/Blender/5.2/extensions/user_default')); sys.dont_write_bytecode=True; P='corridorkey'; importlib.import_module(P).register(); nm=importlib.import_module(P+'.node'); om=importlib.import_module(P+'.operators')
n=len(os.listdir(frames)); sc=bpy.context.scene
sc.render.resolution_x,sc.render.resolution_y=1920,1080; sc.render.fps=30; sc.frame_start=1; sc.frame_end=n
tree=bpy.data.node_groups.new('C','CompositorNodeTree'); sc.compositing_node_group=tree
node=nm.add_corridorkey_node(tree)
def src(folder,i):
    c=bpy.data.movieclips.load(sorted(glob.glob(folder+'/*.png'))[0]); s=tree.nodes.new('CompositorNodeMovieClip'); s.clip=c; tree.links.new(s.outputs[0],node.inputs[i])
src(frames,0); print([i.name for i in node.inputs])
st=nm.settings(node)
if hints!='none': src(hints,1); print('hint wired:',nm.wired_hint(node))
os.makedirs(out,exist_ok=True); st.render_folder=out; t=time.time()
print('start',om.start_render(node,sc),flush=True); cnt=lambda:len(glob.glob(out+'/**/*.exr',recursive=True))
last=0
while time.time()-t<limit:
    c=cnt()
    if c and not last: print('first frame at',round(time.time()-t,1),flush=True)
    last=c
    if c>=n: break
    try: om.tick()
    except Exception as e: print('tick',e)
    time.sleep(1)
time.sleep(2); print('keyed',cnt(),'of',n,'in',round(time.time()-t,1),'|',st.render_line,'|',st.runtime_message,'|',st.licence_line)
