# clip 11: the yellow tape cross that shines through on top of his head.  yellow11.py S F [write]
import cv2,sys,os,glob,numpy as np
S,F=sys.argv[1:3]; w=len(sys.argv)>3; W=F+'/shot_11'; v=cv2.VideoCapture(F+'/11.mov'); v.set(1,1539); hit=[]; o=[]
for f in range(1540,1760):
    p=cv2.resize(v.read()[1],(1920,1080),interpolation=cv2.INTER_AREA); k=cv2.imread(f'{W}/clean/{f-1:04d}.png',-1); B,G,R=[p[...,i].astype(int) for i in(0,1,2)]
    y=((R>120)&(G>110)&(G>R*.78)&(R>G*.72)&(B<np.minimum(R,G)-25)).astype(np.uint8); y=cv2.morphologyEx(y,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); n,l,st,ce=cv2.connectedComponentsWithStats(y)
    A=k[...,3]; ok=[]
    for j in range(1,n):
        x0,y0,ww,hh,a=st[j]
        if not(60<a<2500 and max(ww,hh)<70 and ce[j][1]<330 and (A[l==j]>10).mean()>.1): continue
        ring=cv2.dilate((l==j).astype(np.uint8),np.ones((25,25)))>0; ring&=l!=j; green=(G>np.maximum(R,B)+35)[ring].mean(); dark=(p.max(2)<95)[ring].mean()
        if green>.25 and green+dark>.6: ok.append(j)
    if not ok: continue
    z=cv2.dilate(np.isin(l,ok).astype(np.uint8),np.ones((9,9)))>0; z&=~((p.max(2)<80)); hit.append((f,int(ce[ok[0]][0]),int(ce[ok[0]][1])))
    if w:
        bk=f'{S}/ybk11_{f:04d}.png'; os.path.exists(bk) or cv2.imwrite(bk,k)
        for d,la in(('clean',None),('body','actor'),('nearf','actor2'),('farf','actor3')):
            q=f'{W}/{d}/{f-1:04d}.png'
            if os.path.exists(q):
                m=cv2.imread(q,-1); m[z]=0; os.remove(q); cv2.imwrite(q,m)
                for r in (glob.glob(f'{W}/{la}/*_{f:04d}.png') if la else []): os.remove(r); os.link(q,r)
        k[z]=0
    if len(hit)%9==1: c=(slice(0,300),slice(max(0,hit[-1][1]-150),max(0,hit[-1][1]-150)+300)); a=k[c][...,3:]/255.; t=np.vstack([p[c],(k[c][...,:3]*a+np.array([190,60,190])*(1-a)).astype(np.uint8)]); cv2.putText(t,str(f),(4,24),0,.8,(0,0,255),2); o.append(t if t.shape[1]==300 else cv2.resize(t,(300,600)))
print(len(hit),hit[:3],hit[-3:]); o=(o+[o[0]*0]*16)[:16] if o else o; o and cv2.imwrite(S+'/t/g.jpg',np.vstack([np.hstack(o[:8]),np.hstack(o[8:])]))
