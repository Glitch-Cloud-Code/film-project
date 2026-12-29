"""Handheld clips: 1080p plate and rough mask. The actor is one piece that is followed from frame to frame; lamps, wall and window are others."""
import cv2,sys,os,numpy as np
S,F,c=sys.argv[1:4]; step=int(sys.argv[4]) if len(sys.argv)>4 else 1; cv2.setNumThreads(2); W=f'{F}/shot_{c}'; K=lambda k:np.ones((k,k),np.uint8)
for d in('plate','hint'): os.makedirs(f'{W}/{d}',exist_ok=True)
v=cv2.VideoCapture(f'{F}/{c}.mov'); n=int(v.get(7)); show=set((np.linspace(1,n-2,16)//step*step).astype(int)); ov=[]; prev=None; gone=0; log=[]
def solid(f): q=cv2.GaussianBlur(f,(0,0),1.2).astype(np.int16); b,g,r=q[...,0],q[...,1],q[...,2]; return ((g-np.maximum(r,b))<=.16*g+4)
def warm(f): q=cv2.GaussianBlur(f,(0,0),2).astype(np.float32); b,g,r=q[...,0],q[...,1],q[...,2]; t=b+g+r+1; return ((r-g)/t>.036)&((r-b)/t>.05)&(r>60)
for i in range(n):
    if i%step: v.grab(); continue
    ok,f=v.read()
    if not ok: print(c,'short',i); break
    f=cv2.resize(f,(1920,1080),interpolation=cv2.INTER_AREA)
    if step==1: cv2.imwrite(f'{W}/plate/plate_{i+1:04d}.png',f,[cv2.IMWRITE_PNG_COMPRESSION,2])
    m=cv2.morphologyEx(solid(f).astype(np.uint8),cv2.MORPH_OPEN,K(7)); m[:,:4]=m[:,4:5]; k,l,st,ce=cv2.connectedComponentsWithStats(m); out=np.zeros_like(m)
    if prev is not None and prev.sum()==0 and c=='11':      # comes back from under the cloth
        s=np.bincount(l.ravel(),warm(f).ravel().astype(float),k); s[0]=0; j=int(s.argmax())
        if s[j]>6000 and 350<ce[j][0]<1570 and st[j,2]<1500: prev=None
    if prev is None:
        s=np.bincount(l.ravel(),warm(f).ravel().astype(float),k)*(1-np.abs(ce[:,0]-960)/1400); s[0]=0; a=[int(s.argmax())]
    else:
        o=np.bincount(l.ravel(),prev.ravel().astype(float),k); o[0]=0; near=o/np.maximum(st[:,4],1); a=[j for j in range(1,k) if near[j]>(.25 if st[j,4]>3000 else .6) and st[j,4]>500]
    if prev is not None and prev.sum()>0:                 # a hand that is parted from the body by the picture edge or a green fold
        w=np.bincount(l.ravel(),warm(f).ravel().astype(float),k)/np.maximum(st[:,4],1); a+=[j for j in range(1,k) if j not in a and w[j]>.6 and 1500<st[j,4]<60000 and st[j,0]>8 and st[j,0]+st[j,2]<1912 and st[j,1]>8]
    out[np.isin(l,a)]=1
    if prev is not None and gone==0:                     # merged with the room: only what lies close to the last shape
        grow=cv2.dilate(prev,K(61)if step==1 else K(181)); lost=out&(1-grow)
        if lost.sum()>.12*max(prev.sum(),1): out&=grow; log.append(i+1)
        k,l,st,ce=cv2.connectedComponentsWithStats(out); q=st[:,4]>500; q[0]=False; out=q[l].astype(np.uint8)
    prev=out if out.sum()>800 else np.zeros_like(out)
    m=cv2.morphologyEx(out,cv2.MORPH_CLOSE,K(9)); k,l,st,_=cv2.connectedComponentsWithStats(1-m); q=st[:,4]<150; q[0]=False; m[q[l]]=1
    if step==1: h=cv2.GaussianBlur(cv2.erode(m,K(5))*255,(0,0),2.5); cv2.imwrite(f'{W}/hint/hint_{i+1:04d}.png',cv2.merge([h]*3))
    if i in show: o=f.copy(); o[m==0]=o[m==0]//3+np.uint8([80,0,80]); cv2.putText(o,f'{c}:{i+1}',(20,60),0,2,(255,255,255),4); ov.append(cv2.resize(o,(400,225),interpolation=cv2.INTER_AREA))
ov+=[np.zeros((225,400,3),np.uint8)]*(16-len(ov)); cv2.imwrite(f'{S}/rev/m{c}.jpg',np.vstack([np.hstack(ov[:8]),np.hstack(ov[8:16])])); print(c,n,'cut from room',len(log),log[:3],log[-3:],flush=True)
