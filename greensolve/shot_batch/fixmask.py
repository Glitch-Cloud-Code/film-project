"""Second pass on the masks of tripod clips, from the saved plates."""
import cv2,sys,os,numpy as np
S,F,c=sys.argv[1:4]; only=[int(v) for v in sys.argv[4].split(',')] if len(sys.argv)>4 else None; cv2.setNumThreads(2); W=f'{F}/shot_{c}'; n=len(os.listdir(W+'/plate')); K=lambda k:np.ones((k,k),np.uint8)
small=lambda f:cv2.resize(f,(1920,1080),interpolation=cv2.INTER_AREA); rd=lambda i:cv2.imread(f'{W}/plate/plate_{i+1:04d}.png')
if int(c)<12: E=np.median([rd(int(i)) for i in np.linspace(1,n-3,25)],0).astype(np.uint8)
else: E=np.median([cv2.imread(f'{F}/shot_18/plate/plate_{i:04d}.png') for i in(3,11,19,27,35)],0).astype(np.uint8)
def solid(f): q=cv2.GaussianBlur(f,(0,0),1.2).astype(np.int16); b,g,r=q[...,0],q[...,1],q[...,2]; return (g-np.maximum(r,b))<=.16*g+4
R=np.zeros((1080,1920),bool); R[:,:300]=1; R[:,1640:]=1; R[:130]=1; Eq=cv2.dilate((solid(E)&R).astype(np.uint8),K(9))>0; Eb=cv2.GaussianBlur(E,(0,0),2).astype(np.int16); Eg=cv2.GaussianBlur(E,(0,0),6)[...,1].astype(np.float32); camo=c in('21','22','23')
def big(m,least): k,l,st,ce=cv2.connectedComponentsWithStats(m.astype(np.uint8)); ok=st[:,4]>=least; ok[0]=False; return ok[l],l,st,ce
ov=[]; show=only or list(np.linspace(1,n-2,8).astype(int)); area=[]
for i in (only or range(n)):
    f=rd(i); fb=cv2.GaussianBlur(f,(0,0),2).astype(np.int16); s=solid(f)
    if c=='5': s&=~((fb[...,1]>fb[...,2]+2)&(fb[...,1]>fb[...,0]+22)&(fb[...,1]>110))
    pure=np.maximum(fb[...,0],fb[...,2])/np.maximum(fb[...,1],1)
    if camo: s|=(fb[...,1]<.46*Eg)&~Eq&(pure>.5)
    same=Eq&(np.abs(fb-Eb).max(2)<38); m=cv2.morphologyEx((s&~same).astype(np.uint8),cv2.MORPH_OPEN,K(7)); ok,l,st,ce=big(m,1500 if camo else 700); q=np.bincount(l.ravel(),Eq.ravel().astype(float))/np.maximum(np.bincount(l.ravel()),1); m=(ok&~((q>.5)&(st[:,4]<9000))[l]).astype(np.uint8)
    wide=cv2.copyMakeBorder(m,80,80,80,80,cv2.BORDER_REPLICATE); wide=cv2.morphologyEx(cv2.resize(wide,None,fx=.25,fy=.25,interpolation=cv2.INTER_NEAREST),cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(27,27))); wide=cv2.resize(wide,(2080,1240),interpolation=cv2.INTER_NEAREST)[80:-80,80:-80]; m|=(same&(wide>0)).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,K(9)); k,l,st,_=cv2.connectedComponentsWithStats(1-m); cnt=np.maximum(np.bincount(l.ravel(),minlength=k),1); ratio=np.bincount(l.ravel(),(fb[...,1]/Eg).ravel(),k)/cnt; pu=np.bincount(l.ravel(),pure.ravel(),k)/cnt; eq=np.bincount(l.ravel(),same.ravel().astype(float),k)/cnt
    fill=(cnt<150)|((cnt<9000)&(((ratio<.62)&(pu>.5))|(eq>.3))); fill[0]=False; m[fill[l]]=1
    if c=='6': k,l,st,ce=cv2.connectedComponentsWithStats(m); q=(ce[:,1]<480)&(st[:,4]>2500); q[0]=False; m=q[l].astype(np.uint8)
    area.append(int(m.sum())); h=cv2.GaussianBlur(cv2.erode(m,K(5))*255,(0,0),2.5); cv2.imwrite(f'{W}/hint/hint_{i+1:04d}.png',cv2.merge([h]*3))
    if i in show: o=f.copy(); o[m==0]=o[m==0]//4+np.uint8([90,0,90]); cv2.putText(o,f'{c}:{i+1}',(20,60),0,2,(255,255,255),4); ov.append(cv2.resize(o,(480,270),interpolation=cv2.INTER_AREA))
cv2.imwrite(f'{S}/rev/m{c}.jpg',np.vstack([np.hstack(ov[:4]),np.hstack(ov[4:8])])); print(c,n,min(area),max(area),flush=True)
