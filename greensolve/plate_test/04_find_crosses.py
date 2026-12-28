import cv2,sys,json,numpy as np
from concurrent.futures import ThreadPoolExecutor
d=sys.argv[1]; cv2.setNumThreads(1); N=215
def one(f):
    o=cv2.imread(f'{d}/boost/boost_{f:04d}.png',0); im=cv2.imread(f'{d}/frames/plate_{f:04d}.png').astype(np.float32)
    h=cv2.dilate(cv2.imread(f'{d}/hints/hint_{f:04d}.png',0),np.ones((31,31),np.uint8))
    green=(np.maximum(im[...,0],im[...,2])<.62*im[...,1])&(im[...,1]>60)
    n,l,s,c=cv2.connectedComponentsWithStats((o<112).astype(np.uint8)); R=[]
    for i in range(1,n):
        x,y,w,ht,a=s[i]
        if not(35<a<4500 and x>3 and y>3 and x+w<1917 and y+ht<1077 and w<130 and ht<90 and a>.25*w*ht): continue
        p=12; sl=(slice(max(0,y-p),y+ht+p),slice(max(0,x-p),x+w+p))
        if green[sl].mean()<.97 or h[sl].any(): continue
        ys,xs=np.nonzero(l[y:y+ht,x:x+w]==i); wt=np.clip(130.-o[y:y+ht,x:x+w][ys,xs],1,None)
        R.append((x+(xs*wt).sum()/wt.sum()+.5,y+(ys*wt).sum()/wt.sum()+.5,int(a)))
    return R
with ThreadPoolExecutor(6) as p: P=list(p.map(one,range(1,N+1)))
print('blobs/frame',[len(p) for p in P][::20])
tr=[]; live=[]
for k,pts in enumerate(P):
    f=k+1; used=set(); nl=[]
    for t in live:
        g=f-t[-1][0]; px,py=t[-1][1:3]
        if len(t)>4: px+=(t[-1][1]-t[-5][1])/max(1,t[-1][0]-t[-5][0])*g; py+=(t[-1][2]-t[-5][2])/max(1,t[-1][0]-t[-5][0])*g
        b=min(((np.hypot(q[0]-px,q[1]-py),j) for j,q in enumerate(pts) if j not in used),default=(99,0))
        if b[0]<9 and .5<pts[b[1]][2]/t[-1][3]<2: used.add(b[1]); t.append((f,*pts[b[1]])); nl.append(t)
        elif g<4: nl.append(t)
    for j,q in enumerate(pts):
        if j not in used: t=[(f,*q)]; tr.append(t); nl.append(t)
    live=nl
tr=[t for t in tr if len(t)>=20]
json.dump(tr,open(d+'/blobs.json','w')); print('chains',len(tr),'len',sorted(len(t) for t in tr)); print('per frame',[sum(any(p[0]==f for p in t) for t in tr) for f in range(1,N+1,15)])
im=cv2.imread(d+'/frames/plate_0108.png')
for i,t in enumerate(tr):
    cv2.polylines(im,[np.int32([p[1:3] for p in t])],False,(0,0,255),2)
    for p in t:
        if p[0]==108: cv2.putText(im,str(i),(int(p[1])+12,int(p[2])),0,.8,(255,255,255),2)
cv2.imwrite(sys.argv[2],cv2.resize(im,(1280,720)))
