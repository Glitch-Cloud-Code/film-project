"""Clip 25, frames 953-1008: takes the lamp-stand leg and a strip of bare floor from behind his raised hand.  leg25.py S F [write]"""
import cv2,sys,os,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F=sys.argv[1:3]; w=len(sys.argv)>3; cv2.setNumThreads(1); W=F+'/shot_25'; el=lambda n:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(n,n))
v=cv2.VideoCapture(F+'/25.mov'); FILM={}; NEAR={956:955,957:958,961:960,965:964}
for f in (956,957,961,965): v.set(1,f-1); FILM[f]=cv2.resize(v.read()[1],(1920,1080),interpolation=cv2.INTER_AREA)
def hand(k,x,f):         # the keyer lost the raised hand in these frames: plain green key left of his head
    hx=np.flatnonzero((k[600:1000,:,3]>60).any(0))[0]-6; hx=min(hx,520); q=x[:,:hx].astype(np.float32); b,g,r=q[...,0],q[...,1],q[...,2]; m=np.maximum(r,b); a=np.clip(1-(g-m-6)/42,0,1); a[:560]=0
    n,l,st,_=cv2.connectedComponentsWithStats((a>.3).astype(np.uint8)); j=1+int(st[1:,4].argmax()); a*=cv2.dilate((l==j).astype(np.uint8),np.ones((7,7))); q[...,1]=np.minimum(g,(r+b)/2+4)
    tone=lambda c,a:np.median(c[(a>.95)&(c[...,2]>130)&(c[...,0]>.45*c[...,2])],0); u=cv2.imread(f'{W}/clean/{NEAR[f]-1:04d}.png',-1)[560:,:hx]; q*=tone(u[...,:3],u[...,3]/255.)/tone(q[560:],a[560:])      # same skin tone as the neighbouring frame
    k[:,:hx]=np.dstack([q,a*255]).clip(0,255).astype(np.uint8); return k
def go(f):
    p=f'{W}/clean/{f-1:04d}.png'; b=f'{S}/legbk25_{f:04d}.png'
    if w and not os.path.exists(b): cv2.imwrite(b,cv2.imread(p,-1))
    old=cv2.imread(b if os.path.exists(b) else p,-1); k=old.copy(); k=hand(k,FILM[f],f) if f in FILM else k; q=k[200:1080,0:640]; a=q[...,3]; c=q[...,:3].max(2)
    skin=((q[...,2]>125)&(a>150)&(q[...,0]>.45*q[...,2])).astype(np.uint8); skin=cv2.morphologyEx(skin,cv2.MORPH_OPEN,el(9)); n,l,st,_=cv2.connectedComponentsWithStats(skin); skin=np.isin(l,[j for j in range(1,n) if st[j,4]>2500]); skin=cv2.morphologyEx(skin.astype(np.uint8),cv2.MORPH_CLOSE,el(29))>0
    dark=((c<105)&(a>4)&~skin).astype(np.uint8); hair=cv2.morphologyEx(dark,cv2.MORPH_OPEN,el(31)); n,l,st,_=cv2.connectedComponentsWithStats(hair); j=[j for j in range(1,n) if st[j,0]+st[j,2]>330]; hair=(l==max(j,key=lambda j:st[j,4])).astype(np.uint8) if j else hair*0; hair=cv2.dilate(hair,el(11))
    solid=cv2.dilate(skin.astype(np.uint8),el(7)); kill=(a>0)&(solid==0)&(hair==0); hx=np.flatnonzero(hair.any(0)); lim=hx[0]+60 if len(hx) else 420
    kill[:,int(lim):]=0; ys=np.flatnonzero(skin[:,:int(lim)].any(1)); 
    fade=1.
    if len(ys): kill[min(ys[0]+330,879):]=0; fade=np.clip((ys[0]+320-np.arange(880))/110,0,1)[:,None]        # only around the hand and wrist
    m=cv2.GaussianBlur(kill.astype(np.float32),(0,0),1); a[:]=(a*(1-np.clip(m*1.6,0,1)*fade*(f<1003))).astype(np.uint8)
    if w:
        os.remove(p); cv2.imwrite(p,k)
        for x in (f'{W}/body/{f-1:04d}.png',f'{W}/actor/actor_{f:04d}.png'): os.path.exists(x) and os.remove(x); os.link(p,x)
    v=lambda k:(lambda k,g:(k[...,:3]*g+np.uint8([150,60,150])*(1-g)).astype(np.uint8))(*(lambda q:(q,np.minimum(q[...,3:].astype(int)*3,255)/255.))(cv2.resize(k[300:950,0:560],(224,260),interpolation=cv2.INTER_AREA)))
    z=np.vstack([v(old),v(k)]); cv2.putText(z,str(f),(5,28),0,.8,(0,0,255),2); return z
with ThreadPoolExecutor(4) as e: o=list(e.map(go,range(953,1009)))
o=o[:14]+o[24:54:2]+o[-1:]
while len(o)%10: o.append(o[0]*0)
cv2.imwrite(S+'/t/c.jpg',np.vstack([np.hstack(o[k:k+10]) for k in range(0,len(o),10)]))
