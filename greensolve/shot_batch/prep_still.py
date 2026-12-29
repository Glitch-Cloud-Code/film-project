"""Tripod clips: 1080p plate and rough mask. The studio (stand, lamp, ceiling) comes from an empty picture of the set."""
import cv2,sys,os,numpy as np
S,F,c=sys.argv[1:4]; cv2.setNumThreads(2); sys.path.insert(0,S); W=f'{F}/shot_{c}'
for d in('plate','hint'): os.makedirs(f'{W}/{d}',exist_ok=True)
v=cv2.VideoCapture(f'{F}/{c}.mov'); n=int(v.get(7)); small=lambda f:cv2.resize(f,(1920,1080),interpolation=cv2.INTER_AREA)
def at(m,i): m.set(1,int(i)); return small(m.read()[1])
own=int(c)<12
if own:
    E=np.median([at(v,i) for i in np.linspace(1,n-3,25)],0).astype(np.uint8)
else:
    e=cv2.VideoCapture(f'{F}/18.mov'); E=np.median([at(e,i) for i in(2,10,18,26,34)],0).astype(np.uint8)
    if c=='12': E=cv2.warpAffine(E,np.float32([[1,0,-9.4],[0,1,3.7]]),(1920,1080),borderMode=cv2.BORDER_REPLICATE)
def solid(f): q=cv2.GaussianBlur(f,(0,0),1.2).astype(np.int16); b,g,r=q[...,0],q[...,1],q[...,2]; return ((g-np.maximum(r,b))<=.16*g+4)
# where the studio may be: the rims of the picture
R=np.zeros((1080,1920),bool); R[:,:300]=1; R[:,1640:]=1; R[:130]=1
if c=='1': R[:]=0; R[:,1640:]=1; R[640:,:260]=1; R[:60,:250]=1; R[:60,1500:]=1
Eq=cv2.dilate((solid(E)&R).astype(np.uint8),np.ones((9,9)))>0; Eb=cv2.GaussianBlur(E,(0,0),2).astype(np.int16)
v.set(1,0); keepf=set(np.linspace(1,n-2,8).astype(int)); ov=[]; area=[]; prev=None
for i in range(n):
    ok,f=v.read()
    if not ok: print(c,'short',i); break
    f=small(f); cv2.imwrite(f'{W}/plate/plate_{i+1:04d}.png',f,[cv2.IMWRITE_PNG_COMPRESSION,2])
    s=solid(f); same=np.abs(cv2.GaussianBlur(f,(0,0),2).astype(np.int16)-Eb).max(2)<38; m=(s&~(Eq&same)).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((7,7))); k,l,st,_=cv2.connectedComponentsWithStats(m); keep=[a for a in range(1,k) if st[a,4]>(700 if not Eq[l==a].mean()>.5 else 9000)]; m=np.isin(l,keep).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9))); k,l,st,_=cv2.connectedComponentsWithStats(1-m); m[np.isin(l,[a for a in range(1,k) if st[a,4]<150])]=1
    area.append(int(m.sum())); h=cv2.GaussianBlur(cv2.erode(m,np.ones((5,5)))*255,(0,0),2.5); cv2.imwrite(f'{W}/hint/hint_{i+1:04d}.png',cv2.merge([h]*3))
    if i in keepf: o=f.copy(); o[m==0]=o[m==0]//4+np.uint8([90,0,90]); cv2.putText(o,f'{c}:{i+1}',(20,60),0,2,(255,255,255),4); ov.append(cv2.resize(o,(480,270),interpolation=cv2.INTER_AREA))
cv2.imwrite(f'{S}/rev/m{c}.jpg',np.vstack([np.hstack(ov[:4]),np.hstack(ov[4:8])])); print(c,n,'mask px',min(area),max(area),flush=True)
