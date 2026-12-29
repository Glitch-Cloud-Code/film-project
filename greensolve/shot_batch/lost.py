"""Bright skin in the film that the key left out (a hand dropped by the mask).  lost.py S F CLIP"""
import cv2,sys,os,json,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; W=f'{F}/shot_{c}'; n=len(os.listdir(W+'/clean')); cv2.setNumThreads(2); v=cv2.VideoCapture(f'{F}/{c}.mov')
def go(q):
    f,x=q; k=cv2.imread(f'{W}/clean/{f-1:04d}.png',cv2.IMREAD_REDUCED_COLOR_4 if False else -1)[...,3]; a=cv2.dilate(cv2.resize(k,(480,270),interpolation=cv2.INTER_AREA),np.ones((5,5))); b,g,r=[x[...,j].astype(int) for j in range(3)]
    m=((r>120)&(r>g+12)&(g>b-5)&(r>b+18)&(a<40)).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3))); t,l,st,_=cv2.connectedComponentsWithStats(m); h=[(int(st[j,4])*16,int(st[j,0])*4,int(st[j,1])*4) for j in range(1,t) if st[j,4]>60]; return f,h
def frames():
    for f in range(1,n+1):
        ok,x=v.read()
        if not ok: return
        yield f,cv2.resize(x,(480,270),interpolation=cv2.INTER_AREA)
R=[]
with ThreadPoolExecutor(3) as e:
    B=[]
    for q in frames():
        B.append(q)
        if len(B)==60: R+=e.map(go,B); B=[]
    R+=e.map(go,B)
R=[r for r in R if r[1]]; json.dump(R,open(f'{S}/lost{c}.json','w')); L=[r[0] for r in R]; sp=np.split(np.array(L),np.flatnonzero(np.diff(L)>1)+1) if L else []
print(c,'frames',len(L),[(int(s[0]),int(s[-1])) for s in sp][:40],'biggest',sorted(((h[0],f,h[1],h[2]) for f,q in R for h in q),reverse=True)[:4],flush=True)
