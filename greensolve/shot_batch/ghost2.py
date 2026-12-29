"""Faint wide patches in the key (an actor's shadow on the cloth), away from anything solid.  ghost.py S F CLIP [FIRST LAST write]"""
import cv2,sys,os,glob,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; w=len(sys.argv)>6; W=f'{F}/shot_{c}'; n=len(os.listdir(W+'/clean')); fr=range(int(sys.argv[4]),int(sys.argv[5])+1) if len(sys.argv)>5 else range(1,n+1); cv2.setNumThreads(1)
def go(f):
    p=f'{W}/clean/{f-1:04d}.png'; k=cv2.imread(p,-1); a=cv2.resize(k[...,3],(480,270),interpolation=cv2.INTER_AREA); far=cv2.dilate((a>150).astype(np.uint8),np.ones((5,5)))==0; m=((a>1)&far).astype(np.uint8); q,l,st,_=cv2.connectedComponentsWithStats(m); hit=[j for j in range(1,q) if st[j,4]*16>=6000 and a[l==j].mean()<60 and min(st[j,2:4])*4>60 and st[j,0]*4>=int(os.environ.get('XMIN','0'))]
    if hit and w:
        b=f'{S}/ghostbk{c}_{f:04d}.png'; os.path.exists(b) or cv2.imwrite(b,k); z=cv2.dilate(np.isin(l,hit).astype(np.uint8),np.ones((3,3))); z=cv2.GaussianBlur(cv2.resize(z,(1920,1080),interpolation=cv2.INTER_NEAREST).astype(np.float32),(0,0),2); al=k[...,3].astype(np.float32); al=np.where(al<110,al*(1-np.clip(z*1.5,0,1)),al); k[...,3]=al.astype(np.uint8); os.remove(p); cv2.imwrite(p,k)
        for d,la in (('body','actor'),('nearf','actor2'),('farf','actor3')):
            q=f'{W}/{d}/{f-1:04d}.png'
            if not os.path.exists(q): continue
            y=cv2.imread(q,-1); y[...,3]=np.minimum(y[...,3],np.where(z>.02,k[...,3],255)); os.remove(q); cv2.imwrite(q,y)
            for x in glob.glob(f'{W}/{la}/*_{f:04d}.png'): os.remove(x); os.link(q,x)
    return [(f,int(st[j,4]*16),int(a[l==j].mean()),int(st[j,0]*4),int(st[j,1]*4)) for j in hit]
with ThreadPoolExecutor(4) as e: R=[x for r in e.map(go,fr) for x in r]
print(c,len({r[0] for r in R}),'frames; strongest',sorted(R,key=lambda r:-r[1]*r[2])[:5],'frames',sorted({r[0] for r in R})[:40],flush=True)
