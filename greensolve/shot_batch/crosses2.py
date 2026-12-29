"""Remove tape crosses that shine through beside the actor (tripod clips: the crosses stay put).  crosses.py S F CLIP [write]"""
import cv2,sys,os,glob,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; w=len(sys.argv)>4; W=f'{F}/shot_{c}'; cv2.setNumThreads(1); v=cv2.VideoCapture(f'{F}/{c}.mov',cv2.CAP_ANY); P=[]
while True:
    ok,x=v.read()
    if not ok: break
    P.append(cv2.resize(x,(1920,1080),interpolation=cv2.INTER_AREA))
n=min(len(P),len(glob.glob(W+'/clean/*.png'))); al=lambda i:cv2.imread(f'{W}/clean/{i:04d}.png',-1)
idx=np.linspace(0,n-1,25).astype(int); A=np.stack([P[i] for i in idx]).astype(np.float32); M=np.stack([cv2.dilate(al(i)[...,3],np.ones((25,25)))>5 for i in idx]); A[M]=np.nan
with np.errstate(all='ignore'):
    import warnings; warnings.simplefilter('ignore'); bg=np.nanmedian(A,0)
bg=np.nan_to_num(bg); med=cv2.medianBlur(bg.astype(np.uint8),51).astype(np.float32); ex=bg[...,1]-np.maximum(bg[...,0],bg[...,2]); em=med[...,1]-np.maximum(med[...,0],med[...,2]); odd=((em-ex>30)&(em>40)&(bg.max(2)>0)).astype(np.uint8); nn,l,st,ce=cv2.connectedComponentsWithStats(cv2.morphologyEx(odd,cv2.MORPH_CLOSE,np.ones((5,5)))); C=[j for j in range(1,nn) if 60<st[j,4]<1800 and max(st[j,2:4])<60 and 40<ce[j][0]<1880 and 100<ce[j][1]<700 and med[int(ce[j][1]),int(ce[j][0])].max()>110]; print(c,n,'frames; crosses at',[tuple(int(q) for q in ce[j]) for j in C])
Z=cv2.dilate(np.isin(l,C).astype(np.uint8),np.ones((7,7)))>0; Zb=[(slice(max(0,st[j,1]-6),st[j,1]+st[j,3]+6),slice(max(0,st[j,0]-6),st[j,0]+st[j,2]+6)) for j in C]
def go(i):
    k=al(i); a=k[...,3]; hit=[]; f=None; gone=0
    for b in Zb:
        z=Z[b]; 
        if not (a[b][z]>12).any(): continue
        if f is None: f=P[i].astype(np.float32)
        d=np.abs(cv2.blur(f[b],(3,3))-cv2.blur(bg[b].astype(np.float32),(3,3))).max(2); same=(d<34)&z; core=odd[b]>0
        if same[core].mean()<.35 if core.any() else True: continue
        m=cv2.dilate((same&(a[b]>4)).astype(np.uint8),np.ones((3,3)))>0; m&=z&(d<60); s=int(a[b][m].astype(int).sum()/255)
        if s<4: continue
        q=a[b].copy(); q[m]=0; a[b]=q; hit.append((int(b[1].start),int(b[0].start),s)); gone+=s
    if hit and w:
        p=f'{W}/clean/{i:04d}.png'; bk=f'{S}/bk{c}_{i:04d}.png'; os.path.exists(bk) or cv2.imwrite(bk,al(i)); os.remove(p); cv2.imwrite(p,k); z=(cv2.imread(bk,-1)[...,3]>0)&(k[...,3]==0)
        for d,l in (('body','actor'),('nearf','actor2'),('farf','actor3')):          # the same pixels in every layer; new files, so hard links stay clean
            q=f'{W}/{d}/{i:04d}.png'
            if not os.path.exists(q): continue
            y=cv2.imread(q,-1); y[z]=0; os.remove(q); cv2.imwrite(q,y); ac=glob.glob(f'{W}/{l}/*_{i+1:04d}.png')
            for r in ac: os.remove(r); os.link(q,r)
    return i+1,hit
with ThreadPoolExecutor(3) as e: R=[r for r in e.map(go,range(n)) if r[1]]
print(c,'frames with a cross showing:',len(R),'biggest',sorted(((h[2],f,h[0],h[1]) for f,q in R for h in q),reverse=True)[:12])
o=[]; seen=set()
for s,fr,x,y in sorted(((h[2],f,h[0],h[1]) for f,q in R for h in q),reverse=True):
    if (x,y,fr//12) in seen or len(o)>=9: continue
    seen.add((x,y,fr//12)); x0=int(np.clip(x-90,0,1700)); y0=int(np.clip(y-90,0,860)); sl=(slice(y0,y0+220),slice(x0,x0+220)); bk=f'{S}/bk{c}_{fr-1:04d}.png'; T=[P[fr-1][sl]]
    for k in ([cv2.imread(bk,-1),al(fr-1)] if os.path.exists(bk) else [al(fr-1)]): a=k[sl][...,3:]/255.; T.append((k[sl][...,:3]*a+np.uint8([150,60,150])*(1-a)).astype(np.uint8))
    z=np.vstack(T); cv2.putText(z,f'{c}:{fr}',(3,20),0,.6,(0,0,255),2); o.append(z)
if o: cv2.imwrite(f'{S}/t/x{c}.png',np.hstack(o+[np.zeros_like(o[0])]*(9-len(o))))
