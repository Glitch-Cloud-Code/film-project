# clip 26: takes the cube's leftovers off the cut-out and lets him lie in the water (soft waterline, dim legs, foam).  swimpaint.py F FIRST LAST
import cv2,sys,os,numpy as np
from concurrent.futures import ProcessPoolExecutor
F,a,b=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); W=F+'/shot_26'; only=[int(v) for v in sys.argv[4].split(',')] if len(sys.argv)>4 else None
rng=np.random.default_rng(3); ax=np.array([.93,-.37])            # from the head to the feet in the picture
def tex(sig,seed):                                              # noise that tiles
    n=np.random.default_rng(seed).standard_normal((1024,1024)).astype(np.float32); t=np.tile(n,(3,3)); t=cv2.GaussianBlur(t,(0,0),sig)[1024:2048,1024:2048]; return (t-t.mean())/t.std()
def one(f):
    cv2.setNumThreads(1); i=f-1; C=cv2.imread(f'{W}/clean/{i:04d}.png',-1); B=cv2.imread(f'{W}/body/{i:04d}.png',-1); N=65535. if B.dtype==np.uint16 else 255.; C=C.astype(np.float32)/N; B=B.astype(np.float32)/N; h,w=B.shape[:2]
    # cube leftovers: painted-in pixels stay only where they close a notch of the arm
    d=(np.abs(C-B).max(2)>.04).astype(np.uint8); d=cv2.dilate(d,np.ones((5,5),np.uint8)); al=B[...,3]*(1-d); k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(31,31)); al2=np.minimum(cv2.morphologyEx(al,cv2.MORPH_CLOSE,k),B[...,3]); n,l,st,_=cv2.connectedComponentsWithStats((al2>.3).astype(np.uint8)); big=l==(1+st[1:,4].argmax()); hands=np.isin(l,[j for j in range(1,n) if st[j,4]>1500]); al2=al2*cv2.dilate((big|hands).astype(np.uint8),np.ones((7,7),np.uint8))
    bgr=B[...,:3]; m=(al2>.5).astype(np.uint8); lum=bgr.max(2); hsv=cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV); dist=cv2.distanceTransform(m,cv2.DIST_L2,5)
    xs=np.arange(w)[None]; ys=np.arange(h)[:,None]; g=lambda x,s: cv2.GaussianBlur(x.astype(np.float32),(0,0),s)
    s=(xs*ax[0]+ys*ax[1]).astype(np.float32); dark=(lum<.22)&(m>0); right=xs>800; leg=np.clip(g((dark&right),14)/np.maximum(g(m,14),.02)*1.4-.2,0,1)   # trousers, not hair
    ripple=lambda T,v,sc: cv2.remap(T,((np.broadcast_to(xs,(h,w))/sc-ax[0]*v*f/sc)%1024).astype(np.float32),((np.broadcast_to(ys,(h,w))/sc-ax[1]*v*f/sc)%1024).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    al_=lambda q: cv2.imread(f'{W}/clean/{min(max(q-1,0),1107):04d}.png',-1)[...,3]>N/2
    skin0=((hsv[...,1]>.2)&(hsv[...,1]<.8)&(lum>.25)).astype(np.uint8); still=cv2.dilate((al_(f-6)&al_(f+6)).astype(np.uint8),np.ones((9,9),np.uint8)); mv=cv2.morphologyEx(m&(1-still)&cv2.dilate(skin0,np.ones((25,25),np.uint8)),cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(19,19))); mv=cv2.dilate(mv,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(61,61)))&m&cv2.dilate(skin0,np.ones((9,9),np.uint8)); dry=np.clip(g(mv,6)*1.6,0,1)      # an arm swinging through the air
    n1=ripple(T1,11,1.0); n2=ripple(T2,11,.6); n3=ripple(T3,7,1.3)
    # above the water: the middle of the body; the rim sinks
    torso=np.clip((dist+n3*7-3)/26,0,1); arm=np.clip((dist+n3*3)/9,0,1); skin=(hsv[...,1]>.25)&(hsv[...,1]<.75)&(lum>.3)&(xs<900); sk=np.clip(g(skin,10)*1.5,0,1); vis=torso*(1-sk)+np.maximum(arm*.95,.55)*sk; vis=vis*(1-leg)+leg*np.clip(.20+.22*torso+.16*n3*torso,.10,.62)
    vis=np.maximum(vis,dry)
    water=np.float32([.62,.47,.20]); a1=al2*(1-leg*(1-np.clip(vis+.25,0,1))); col=bgr*vis[...,None]+(bgr*.35+water*.55)*(1-vis[...,None]); a1=a1*np.clip(.35+vis,0,1)
    # foam: a broken rim outside the body, stronger at hands and feet, and a wake behind the feet
    mf=m&(1-mv); out=cv2.distanceTransform(1-mf,cv2.DIST_L2,5); band=np.exp(-((out-7)/11)**2)*(out>0)+np.exp(-(dist/7)**2)*(mf>0)*.8*(1-dry); mxs=np.nonzero(m.any(0))[0]; x0,x1=mxs[0],mxs[-1]; ends=np.clip(1-(xs-x0)/260.,0,1)+np.clip(1-(x1-xs)/330.,0,1); foam=band*np.clip(.42+.5*n1+.25*n2+ends*.55,0,1)
    spl=np.exp(-(out/60)**2)*ends*np.clip(n2*1.1-1.15+.25*n1,0,1)*1.4; ycol=g(m,40); foot=np.nonzero(m[:,max(x1-120,0):x1].any(1))[0]; fy=foot.mean() if len(foot) else 400; u=(xs-x1+60)*ax[0]+(ys-fy)*ax[1]; v=-(xs-x1+60)*ax[1]+(ys-fy)*ax[0]; wake=(u>0)*np.exp(-np.maximum(u,0)/260)*np.exp(-(np.abs(v)-u*.22)**2/(2*(16+u*.05)**2))*np.clip(.35+.6*n1,0,1)*.8
    foam=np.clip(foam*.85+spl+wake,0,.92); edge=np.minimum.reduce([np.broadcast_to(xs,(h,w)),np.broadcast_to(w-1-xs,(h,w)),np.broadcast_to(ys,(h,w)),np.broadcast_to(h-1-ys,(h,w))]); foam=foam*np.clip(edge/170.,0,1)*(1-np.clip(g(mv,3)*1.5,0,1))
    A=foam+a1*(1-foam); O=(np.float32([.97,.95,.90])*foam[...,None]+col*(a1*(1-foam))[...,None])/np.maximum(A,1e-4)[...,None]
    cv2.imwrite(f'{W}/swim/actor_{f:04d}.png',np.dstack([np.clip(O,0,1),np.clip(A,0,1)]).__mul__(N).round().astype(B.dtype if (B.dtype if hasattr(B,"dtype") else 0) in(np.uint16,np.uint8) else (np.uint16 if N>300 else np.uint8)),[cv2.IMWRITE_PNG_COMPRESSION,1]); return f
T1,T2,T3=tex(9,1),tex(5,2),tex(26,3)
if __name__=='__main__':
    with ProcessPoolExecutor(5) as e: r=list(e.map(one,only or range(a,b+1),chunksize=1 if only else 8))
    print('PAINTED',len(r))
