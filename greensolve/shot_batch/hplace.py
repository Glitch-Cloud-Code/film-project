"""Handheld clips: solved camera to a level shot with the actor on the floor.  hplace.py S F CLIP stand|lie [camera height] [wall distance]"""
import cv2,sys,os,json,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c,mode=sys.argv[1:5]; hc=float(sys.argv[5]) if len(sys.argv)>5 else 1.35; wall=float(sys.argv[6]) if len(sys.argv)>6 else 2.9; W=f'{F}/shot_{c}'; Z=np.load(f'{S}/hcam{c}.npz'); R,T,X=Z['R'],Z['T'],Z['X']; n=len(R); f=1066.5; cv2.setNumThreads(1); H=1.8
g=lambda w,s:(lambda k:k/k.sum())(np.exp(-.5*(np.arange(-w,w+1)/s)**2)); sm=lambda V,s:np.stack([np.convolve(np.pad(v,int(3*s),'edge'),g(int(3*s),s),'valid') for v in V.reshape(n,-1).T],1).reshape(V.shape)
C=-np.einsum('nji,nj->ni',R,T); tr=None
if os.path.exists(W+'/cubes.json'):
    tr=[[e if e and e.get('R') and e['kind']!='hidden' else None for e in q['track']] for q in json.load(open(W+'/cubes.json'))['cubes']]
k=wall/np.median(np.linalg.norm(X-np.median(C,0),axis=1)); up=np.linalg.svd(R[:,0,:]-0)[2][2]; up*=np.sign(-(R[:,1,:]@up).mean()); floor=None
PITCH=os.environ.get('PITCH'); CR=[int(v) for v in os.environ.get('CROUCH','0-0').split('-')]     # PITCH: mean camera tilt in degrees when the clip has too little turning to tell; CROUCH: frames near the floor
if PITCH: a=np.radians(float(PITCH)); up=(-R[:,1,:]*np.cos(a)+R[:,2,:]*np.sin(a)).mean(0); up/=np.linalg.norm(up)
if mode=='lie':           # the cube at rest on the floor gives size, up and floor
    q=tr[0]; ok=[i for i in range(n) if q[i] and q[i]['q']>.7]; P=np.array([q[i]['T'] for i in ok])/1000
    # rest: spells where the cube keeps its place in the solved room for any scale: solve scale from pairs 15 frames apart
    ks=np.linspace(.2,5,481); best=None; idx={i:a for a,i in enumerate(ok)}; pr=[(i,i+15) for i in ok if i+15 in idx]; A=np.array([C[j]-C[i] for i,j in pr]); D=np.array([R[j].T@P[idx[j]]-R[i].T@P[idx[i]] for i,j in pr]); mv=np.linalg.norm(A,axis=1); use=mv>np.percentile(mv,40); score=[(np.linalg.norm(a*A[use]+D[use],axis=1)<.012).mean() for a in ks]; k=float(ks[int(np.argmax(score))]); w=np.array([C[i]*k+R[i].T@P[idx[i]] for i in ok]); st=np.array([np.linalg.norm(w[max(0,a-8):a+9]-w[a],axis=1).max()<.02 for a in range(len(ok))]); print(c,'scale',round(k,3),'agree %.2f'%max(score),'rest frames',int(st.sum()),'of',len(ok))
    v=np.array([(R[i].T@np.array(q[i]['R']))[:,a]*s for i,t in zip(ok,st) if t for a in range(3) for s in(1,-1)]); u0=-R[:,1,:].mean(0)-R[:,2,:].mean(0)*.6; u0/=np.linalg.norm(u0); v=v[v@u0>.8]; up=np.median(v,0); up/=np.linalg.norm(up); hh=w[st]@up; floor=float(np.percentile(hh,20))-.0325; print(c,'resting height spread mm',np.percentile(hh*1000-floor*1000,[10,50,90]).round(),'up agrees within deg',round(float(np.degrees(np.arccos(np.clip(np.median(v@up),-1,1)))),1))
elif tr:                  # size: the cube in a steady hand moves slowly in the room; keep the wall as check only
    pass
C=C*k; C=sm(C,2.); 
fwd=R[:,2,:].mean(0); fwd=fwd-(fwd@up)*up; fwd/=np.linalg.norm(fwd); M=np.stack([np.cross(fwd,up),fwd,up]); h0=float(np.median(C@up))-hc if floor is None else floor
Cw=(C-h0*up)@M.T; Rw=np.einsum('ij,nkj->nik',M,R)      # camera axes in the shot (columns: right, down, ahead)
def ray(i,x,y): v=Rw[i]@np.array([(x-959.5)/f,(y-539.5)/f,1.]); return v
def look(i):
    m=(cv2.imread(f'{W}/hint/hint_{i+1:04d}.png',0)>127).astype(np.uint8); kk,l,st,ce=cv2.connectedComponentsWithStats(m)
    if kk<2 or st[1:,4].max()<3000: return [np.nan,np.nan]
    a=1+int(st[1:,4].argmax()); ys,xs=np.nonzero(l==a); x=float(np.median(xs))
    if mode=='lie':        # nearest floor point under the outline, so the card stays above the floor everywhere
        o=np.linspace(0,len(xs)-1,400).astype(int); d=[]
        for px,py in zip(xs[o],ys[o]):
            v=ray(i,px,py)
            if v[2]<-.05: d.append(-Cw[i][2]/v[2])      # depth along the view axis, since the ray has depth 1
        return [float(np.percentile(d,2)) if d else np.nan,x]
    if CR[0]<=i+1<=CR[1]:
        o=np.linspace(0,len(xs)-1,500).astype(int); d=[]
        for px,py in zip(xs[o],ys[o]):
            v=ray(i,px,py)
            if v[2]<-.05: d.append(-Cw[i][2]/v[2]*np.hypot(v[0],v[1]))
        return [float(np.percentile(d,2)) if d else np.nan,x]
    top=ys.min(); v=ray(i,float(xs[ys<top+12].mean()),top); s=v[2]/np.hypot(v[0],v[1]); return [(H-Cw[i][2])/s if top>6 and s>.07 else np.nan,x]
with ThreadPoolExecutor(6) as e: A=np.array(list(e.map(look,range(n))),float)
def fill(v,w,dflt):
    q=np.flatnonzero(~np.isnan(v))
    if len(q)<5: return np.full(n,dflt)
    v=np.interp(np.arange(n),q,v[q]); v=np.array([np.median(v[max(0,i-w):i+w+1]) for i in range(n)]); return sm(v,w/2)
raw=A[:,0].copy(); d=np.clip(fill(A[:,0],30 if mode!='lie' else 8,1.6),.7,5); x=fill(A[:,1],8,960.); feet=[]
if tr and mode!='lie':
    z=np.array([max([t[i]['T'][2]/1000 for t in tr if t[i]] or [np.nan]) for i in range(n)]); zz=fill(z,25,1.3)+.12; print(c,'actor distance by head',np.nanpercentile(raw,[10,50,90]).round(2) if (~np.isnan(raw)).any() else '-','by cube',np.percentile(zz,[10,50,90]).round(2)); hd=fill(raw,30,1.6); d=np.clip(np.maximum(np.minimum(zz,np.nanmedian(hd)*1.25),hd),.7,5)
for i in range(n):
    v=ray(i,x[i],540); v=v*[1,1,0]; v/=np.linalg.norm(v); a=Rw[i][:,2]
    if mode=='lie': s=(d[i]*.97+Cw[i][2]*a[2])/max(v@a,.05); feet.append(np.array([Cw[i][0],Cw[i][1],0])+v*s)     # floor point whose card lies at this depth
    else: feet.append(np.array([Cw[i][0],Cw[i][1],0])+v*d[i])
feet=np.array(feet); o=np.median(feet,0); o[2]=0; cams={}
for i in range(n): t=np.eye(4); t[:3,:3]=Rw[i]@np.diag([1,-1,-1.]); t[:3,3]=Cw[i]-o; cams[str(i+1)]=t.tolist()
json.dump(dict(width=1920,height=1080,frames=n,f_px=f,k=[0,0,0],cameras=cams,lying=mode=='lie',subjects=[dict(id=1,name='Actor',parts=[1],held=list(range(1,n+1)),feet=(feet-o).tolist(),other=[[None]*3]*n)]),open(W+'/placed.json','w'))
print(c,mode,'scale %.2f'%k,'camera height',Cw[:,2].min().round(2),np.median(Cw[:,2]).round(2),Cw[:,2].max().round(2),'pitch deg',np.degrees(np.arcsin(np.clip(Rw[:,2,2],-1,1))).round(0)[[0,n//4,n//2,3*n//4,-1]],'roll max %.1f'%np.degrees(np.abs(np.arcsin(Rw[:,2,0]))).max(),'actor distance',d.min().round(2),np.median(d).round(2),d.max().round(2),'camera way %.1f m'%np.linalg.norm(np.diff(Cw,axis=0),axis=1).sum(),flush=True)
