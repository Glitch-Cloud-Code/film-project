"""Clip 7, frames 264-320: cuts the studio lamp, its stand and the bare floor off along his bright arm and shirt.  lamp7.py S F [write]"""
import cv2,sys,os,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F=sys.argv[1:3]; w=len(sys.argv)>3; cv2.setNumThreads(1); W=F+'/shot_7'; xx=np.arange(1920)[None]
def go(f):
    p=f'{W}/clean/{f-1:04d}.png'; b=f'{S}/lampbk7_{f:04d}.png'
    if w and not os.path.exists(b): cv2.imwrite(b,cv2.imread(p,-1))
    old=cv2.imread(b if os.path.exists(b) else p,-1); k=old.copy(); a=k[...,3]
    m=((k[...,2]>112)&(a>150)).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((9,9))); n,l,st,_=cv2.connectedComponentsWithStats(m); j=1+int(st[1:,4].argmax()); m=l==j
    left=np.where(m.any(1),m.argmax(1),9999).astype(float); body=np.flatnonzero(left<9999); sh=left[330:700].min(); top=next(y for y in range(150,900) if left[y]<sh+130)
    e=left.copy(); e[:top]=np.maximum(sh+35,0); r=np.arange(1080); ok=(r>=top)&(left<9999); e[top:]=np.interp(r[top:],r[ok],left[ok]); e=np.array([np.median(e[max(0,y-3):y+4]) for y in r]); low=r>=top; e[low]-=3
    keep=np.clip((xx-e[:,None])/4+.5,0,1); a[:]=(a*keep).astype(np.uint8)
    n,l,st,_=cv2.connectedComponentsWithStats((a>12).astype(np.uint8)); g=1+int(st[1:,4].argmax())
    for q in range(1,n):
        if q!=g and st[q,0]<e.min()+260: a[l==q]=0
    if w: q=f'{W}/actor/actor_{f:04d}.png'; os.remove(p); cv2.imwrite(p,k); os.path.exists(q) and os.remove(q); os.link(p,q)
    v=lambda k:(lambda k,g:(k[...,:3]*g+np.uint8([150,60,150])*(1-g)).astype(np.uint8)[:,40:260])(*(lambda q:(q,np.minimum(q[...,3:].astype(int)*3,255)/255.))(cv2.resize(k,(480,270),interpolation=cv2.INTER_AREA)))
    z=np.vstack([v(old),v(k)]); cv2.putText(z,str(f),(5,28),0,.8,(0,0,255),2); return z
with ThreadPoolExecutor(6) as e: o=list(e.map(go,range(264,321)))[::3]
while len(o)%10: o.append(o[0]*0)
cv2.imwrite(S+'/t/b.jpg',np.vstack([np.hstack(o[k:k+10]) for k in range(0,len(o),10)]))
