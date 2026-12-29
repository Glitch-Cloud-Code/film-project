import cv2,sys,os,numpy as np
S,F=sys.argv[1:3]; L={15:[(180,0),(115,120),(74,215),(0,340)],16:[(180,10),(138,130),(116,238),(96,250),(15,355)],17:[(200,10),(153,140),(130,240),(105,262),(42,350)],18:[(225,0),(173,150),(150,250),(72,350)],19:[(245,0),(197,125),(158,245),(97,355)],20:[(265,0),(213,140),(178,248),(122,355)],21:[(290,0),(238,120),(198,250),(146,355)]}; o=[]; yy,xx=np.mgrid[0:1080,0:1920].astype(np.float32)
for f,pts in L.items():
    p=f'{F}/shot_13/clean/{f-1:04d}.png'; b=f'{S}/lampbk13_{f}.png'
    if not os.path.exists(b): cv2.imwrite(b,cv2.imread(p,-1))
    k=cv2.imread(b,-1); Q=np.array(pts,float)/2.125+[30,230]; Q=np.vstack([Q,Q[-1]+(Q[-1]-Q[-2])*.7]); line=np.interp(yy[:,0],Q[:,1],Q[:,0])[:,None]-3; keep=np.clip((xx-line)/5+.5,0,1); keep[(yy<248)|(yy>Q[-1,1])]=1
    k[...,3]=(k[...,3]*keep).astype(np.uint8); q=f'{F}/shot_13/actor/actor_{f:04d}.png'; os.remove(p); cv2.imwrite(p,k); os.path.exists(q) and os.remove(q); os.link(p,q)
    r=cv2.imread(b,-1); T=[]
    for im in (r,k): g=im[230:450,0:190,3:]/255.; T.append((im[230:450,0:190,:3]*g+np.uint8([150,60,150])*(1-g)).astype(np.uint8))
    z=cv2.resize(np.vstack(T),(340,787),interpolation=cv2.INTER_CUBIC); cv2.putText(z,str(f),(5,30),0,1,(0,0,255),2); o.append(z)
cv2.imwrite(S+'/t/b.jpg',np.hstack(o))
