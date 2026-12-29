# in Blender: CorridorKey result to clean straight pictures
import bpy,sys,os,glob
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.dont_write_bytecode=True; sys.path.insert(0,'X:/film-project/greensolve/blender_addon'); from filmkit import shot,imaging as im
w=sys.argv[-1]; runs=sorted(glob.glob(w+'/key/Render *'),key=lambda p:int(p.rsplit(' ',1)[1])); fs=sorted(glob.glob(runs[-1]+'/*.exr')); os.makedirs(w+'/clean',exist_ok=True)
def one(a):
    i,p=a; x=shot.read(p); al=np.clip(x[...,3],0,1); rgb=x[...,:3]/np.maximum(al,1e-3)[...,None]; e=np.clip((im.blur((al>.97).astype(np.float32),5)-.6)/.4,0,1)[...,None]; rgb=im.despill(rgb)*(1-e)+rgb*e; rgb=np.clip(rgb,0,1)*(al>.004)[...,None]; shot.write(f'{w}/clean/{i:04d}.png',np.concatenate([rgb,al[...,None]],-1).astype(np.float32)); return al.mean()
with ThreadPoolExecutor(5) as e: r=list(e.map(one,enumerate(fs)))
print('CLEAN',w,len(fs),'coverage',round(min(r),3),round(max(r),3))
