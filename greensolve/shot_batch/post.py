"""Clean the masks of handheld clips: only the actor, plus bare hands parted from him."""
import cv2,sys,os,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; W=f'{F}/shot_{c}'; n=len(os.listdir(W+'/hint')); cv2.setNumThreads(1); K=lambda k:np.ones((k,k),np.uint8); cut=([266,270,274,278,282,286,290,306,318,326,338,346,351],[300,360,415,405,400,420,445,470,500,525,565,540,500])
def one(i):
    p=f'{W}/hint/hint_{i+1:04d}.png'; h=cv2.imread(p,0); m=(h>110).astype(np.uint8); ch=False; f=cv2.imread(f'{W}/plate/plate_{i+1:04d}.png'); q=cv2.GaussianBlur(f,(0,0),1.5).astype(np.float32); b,g,r=q[...,0],q[...,1],q[...,2]; t=b+g+r+1
    if c=='7' and 266<=i+1<=351: x=int(np.interp(i+1,*cut)); m[:,:x]=0; ch=True
    if c=='26' and 605<=i+1<=620: m=cv2.morphologyEx(((g-np.maximum(r,b))<=.16*g+4).astype(np.uint8),cv2.MORPH_OPEN,K(7)); ch=True
    if c=='11':         # the lamp: a burnt-out patch
        k,l,st,ce=cv2.connectedComponentsWithStats((f.min(2)>249).astype(np.uint8)); L=np.isin(l,[j for j in range(1,k) if st[j,4]>900 and st[j,2]<160 and st[j,3]<160]).astype(np.uint8)
        if L.any(): m[cv2.dilate(L,K(45))>0]=0; m=cv2.morphologyEx(m,cv2.MORPH_OPEN,K(13)); ch=True
    k,l,st,ce=cv2.connectedComponentsWithStats(m)
    if k<2: return 0
    warm=((r-g)/t>.036)&((r-b)/t>.05)&(r>60); w=np.bincount(l.ravel(),warm.ravel().astype(float),k)/np.maximum(st[:,4],1); main=1+int(st[1:,4].argmax()); keep=[main]+[j for j in range(1,k) if j!=main and w[j]>.55 and (1200<st[j,4]<70000 and st[j,0]>8 if c!='26' else st[j,4]>1200) and st[j,0]+st[j,2]<1912]
    o=np.isin(l,keep).astype(np.uint8); d=int(m.sum()-o.sum())
    if ch or d>400:
        if ch: o=cv2.morphologyEx(o,cv2.MORPH_CLOSE,K(9)); 
        z=cv2.GaussianBlur((cv2.erode(o,K(5)) if c=='26' and ch else o)*255,(0,0),2.5); cv2.imwrite(p,cv2.merge([z]*3)); return 1
    return 0
with ThreadPoolExecutor(5) as e: r=list(e.map(one,range(n)))
a=np.nonzero(r)[0]+1; print(c,'masks changed',len(a),a[:6],a[-6:],flush=True)
