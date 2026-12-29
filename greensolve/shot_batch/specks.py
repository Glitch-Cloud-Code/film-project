# small loose bits above the shoulders of a clip: count and show, or remove from every layer.  specks.py S F CLIP FIRST LAST [write]
import cv2,sys,os,glob,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c,a,b=sys.argv[1:6]; w=len(sys.argv)>6; W=f'{F}/shot_{c}'; cv2.setNumThreads(1)
def go(f):
    k=cv2.imread(f'{W}/clean/{f-1:04d}.png',-1); A=k[...,3]; t=A.max()*0+(2500 if k.dtype==np.uint16 else 10); n,l,st,ce=cv2.connectedComponentsWithStats((A>t).astype(np.uint8)); bad=[j for j in range(1,n) if st[j,4]<1500 and st[j,4]>25 and ce[j][1]<560]
    if bad and w:
        z=cv2.dilate(np.isin(l,bad).astype(np.uint8),np.ones((5,5)))>0; cv2.imwrite(f'{S}/spbk{c}_{f:04d}.png',k)
        for d,la in(('clean',None),('body','actor'),('nearf','actor2'),('farf','actor3')):
            q=f'{W}/{d}/{f-1:04d}.png'
            if os.path.exists(q):
                y=cv2.imread(q,-1); y[z]=0; os.remove(q); cv2.imwrite(q,y)
                for r in (glob.glob(f'{W}/{la}/*_{f:04d}.png') if la else []): os.remove(r); os.link(q,r)
    return f,[(int(st[j,0]),int(st[j,1]),int(st[j,4])) for j in bad]
with ThreadPoolExecutor(5) as e: R=[r for r in e.map(go,range(int(a),int(b)+1)) if r[1]]
print(c,len(R),'frames',R[:6],'...',R[-3:],'frames',[r[0] for r in R][::max(1,len(R)//40)])
