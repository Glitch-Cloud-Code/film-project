"""Clip 21: takes the standing studio lamp out of the key where it shows beside the actor.  lamp21.py S F [write]"""
import cv2,sys,os,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F=sys.argv[1:3]; w=len(sys.argv)>3; cv2.setNumThreads(1); X=360; W=F+'/shot_21'
def rd(r):
    v=cv2.VideoCapture(F+'/21.mov'); v.set(1,r[0]-1); return {f:cv2.resize(v.read()[1],(1920,1080),interpolation=cv2.INTER_AREA)[:,:X] for f in r}
with ThreadPoolExecutor(4) as e: P={}; [P.update(d) for d in e.map(rd,(range(480,488),range(505,537),range(766,816),range(1120,1136)))]
bg=np.median([P[f] for f in range(480,488)],0).astype(np.float32); isg=lambda x:(x[...,1]>x[...,2]+18)&(x[...,1]>x[...,0]+18)
lamp=~isg(bg); lamp[:200]=0; lamp[930:]=0; lamp=cv2.dilate(lamp.astype(np.uint8),np.ones((9,9)))>0; yy=np.arange(1080)[:,None]; head=(yy<375)
def go(f):
    p=f'{W}/clean/{f-1:04d}.png'; b=f'{S}/lampbk21_{f:04d}.png'
    if w and not os.path.exists(b): cv2.imwrite(b,cv2.imread(p,-1))
    k=cv2.imread(b if os.path.exists(b) else p,-1); old=k.copy(); x=P[f].astype(np.float32); d=np.abs(cv2.blur(x,(3,3))-cv2.blur(bg,(3,3))).max(2); same=d<42
    g=(isg(cv2.GaussianBlur(x,(0,0),1))&~lamp).astype(np.float32); o=(~lamp).astype(np.float32); s=lambda n:cv2.blur(g,(n,n))/np.maximum(cv2.blur(o,(n,n)),1e-3); side=lambda q:cv2.filter2D(g,-1,q)/np.maximum(cv2.filter2D(o,-1,q),1e-3)      # cloth must show on both sides of the thin stand
    K=np.zeros((15,49),np.float32); K[:,:24]=1/360; both=np.minimum(side(K),side(K[:,::-1].copy())); hf=f<=510 or 528<=f<=534 or 766<=f<=780 or 809<=f<=813 or 1120<=f<=1127
    m=np.where(head,lamp&same&(s(91)>.3)&hf&((x.max(2)<100)|~((777<=f<=781)|(f>=1127))),lamp&same&((both>.2)|(s(41)>.5)))
    if 528<=f<=534 or 809<=f<=813: m|=head&lamp&(x.min(2)>205)
    m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3))); m=cv2.dilate(m,np.ones((5,5)))&lamp.astype(np.uint8)&((d<75)|(head&(x.min(2)>190))); a=k[:,:X,3]; a[m>0]=0
    n,l,st,_=cv2.connectedComponentsWithStats((a>12).astype(np.uint8))      # loose crumbs left on the lamp
    for j in range(1,n):
        c=l==j
        if (st[j,4]<700 and (c&lamp).sum()>.5*st[j,4]) or (st[j,4]<4000 and (c&lamp).sum()>.75*st[j,4]): a[c]=0
    if w and (k!=old).any(): q=f'{W}/actor/actor_{f:04d}.png'; os.remove(p); cv2.imwrite(p,k); os.path.exists(q) and os.remove(q); os.link(p,q)
    return f,old,k
R=[]
with ThreadPoolExecutor(6) as e: R=list(e.map(go,[f for f in P if f>500]))
R=[r for r in R if (r[1][...,3]!=r[2][...,3]).any()]; print('changed',[r[0] for r in R]); o=[]
for f,a,b in R[::max(1,-(-len(R)//30))]:
    T=[(k[250:950,0:330,:3]*(k[250:950,0:330,3:]/255.)+np.uint8([150,60,150])*(1-k[250:950,0:330,3:]/255.)).astype(np.uint8) for k in (a,b)]; z=cv2.resize(np.hstack(T),(248,263),interpolation=cv2.INTER_AREA); cv2.putText(z,str(f),(60,18),0,.6,(0,0,255),2); o.append(z)
while len(o)%10: o.append(o[0]*0)
cv2.imwrite(S+'/t/b.jpg',np.vstack([np.hstack(o[k:k+10]) for k in range(0,len(o),10)]))
