"""Fill the gaps of a white cube's track: find the small white patch of the right size in every frame, take the most plausible path through all frames, hidden where nothing fits.
whitefind.py S F CLIP [JSON fixes {frame:[x,y] or null}] ; starts from cubesN_auto.json"""
import sys,json,os,cv2,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; fix={}
for k,v in (json.load(open(sys.argv[4])) if len(sys.argv)>4 else {}).items():
    a,b=(k.split('-')+[k])[:2]
    for i in range(int(a)-1,int(b)): fix[i]=v; W=f'{F}/shot_{c}'; d=json.load(open(f'{S}/cubes{c}_auto.json')); tr=d['cubes'][0]['track']; n=len(tr); f=1066.5; cv2.setNumThreads(1)
sure=lambda e:e and e.get('R') and e['q']>.55
for i in range(n):          # lone weak results are more often wrong than right
    if tr[i] and not sure(tr[i]): tr[i]=None
A=[i for i in range(n) if tr[i]]; zk={i:tr[i]['T'][2] for i in A if i not in fix}; zk.update({i:v[2] for i,v in fix.items() if v and len(v)>2}); zs=sorted(zk); zz=np.interp(np.arange(n),zs,[zk[i] for i in zs]); px=lambda T:(T[0]/T[2]*f+959.5,T[1]/T[2]*f+539.5)
def cand(i):
    P=cv2.imread(f'{W}/plate/plate_{i+1:04d}.png').astype(np.float32); s=65*f/zz[i]*1.2; P=cv2.resize(P,(960,540),interpolation=cv2.INTER_AREA); s/=2; mx,mn=P.max(2),P.min(2); q=mx-mn; own=cv2.dilate(cv2.resize(cv2.imread(f'{W}/hint/hint_{i+1:04d}.png',0),(960,540)),np.ones((9,9)))>60; white=((mx>105)&(q<.27*mx)&own).astype(np.uint8); black=((mx<70)&(q<30)).astype(np.uint8); m=cv2.morphologyEx(white,cv2.MORPH_CLOSE,np.ones((5,5))); k=int(s*1.75)|1; el=cv2.getStructuringElement(2,(k,k)); small=m&(1-cv2.dilate(cv2.morphologyEx(m,cv2.MORPH_OPEN,el),np.ones((3,3))))
    a=max(3,int(s*.92)); inn=cv2.blur(small.astype(np.float32),(a,a)); ring=cv2.blur(small.astype(np.float32),(2*a,2*a))*4-inn; sc=inn-.35*ring; out=[]
    for _ in range(8):
        y,x=np.unravel_index(int(sc.argmax()),sc.shape); v=float(sc[y,x])
        if v<.33: break
        w=small[max(0,y-a):y+a,max(0,x-a):x+a]; ys,xs=np.nonzero(w); out.append((x*2.+.5,y*2.+.5,v)); sc[max(0,y-a//2-2):y+a//2+3,max(0,x-a//2-2):x+a//2+3]=0
    return out
with ThreadPoolExecutor(8) as e: G=list(e.map(cand,range(n)))
for i in range(n):
    if i in fix: G[i]=[(*fix[i],9.)] if fix[i] else []
    elif tr[i]: G[i]=[(*px(tr[i]['T']),9.)]
AN={i:px(tr[i]['T']) for i in A if i not in fix}; AN.update({i:v[:2] for i,v in fix.items() if v}); ak=sorted(AN); no={i for i,v in fix.items() if not v}
def line(i):          # straight line between the neighbouring anchors, None beside a hidden spell
    b=next((k for k in ak if k>=i),None); a=next((k for k in reversed(ak) if k<=i),None)
    if a is None or b is None or any(k in no for k in range(a,b+1)): return None,99,(AN[a] if a is not None and (b is None or i-a<b-i) else AN[b])
    u=(i-a)/max(b-a,1); return (AN[a][0]*(1-u)+AN[b][0]*u,AN[a][1]*(1-u)+AN[b][1]*u),b-a,None
for i in range(n):
    if i in fix or tr[i]: continue
    q,gap,side=line(i); q0=q or side; lim=60+6*gap if q else 260; G[i]=[g for g in G[i] if np.hypot(g[0]-q0[0],g[1]-q0[1])<min(lim,260)]
HID=1.05; V=[]; back=[]
for i in range(n):          # states: candidates + hidden (remembers the last seen place through the back link)
    g=G[i]; must=i in fix or tr[i]; cost=[(1-min(p[2],1))*1.6 for p in g]+[HID if not (must and g) else 1e6]
    if i==0: V.append([(cost[j],(g[j][:2] if j<len(g) else None,0)) for j in range(len(g)+1)]); back.append([-1]*(len(g)+1)); continue
    row=[];bk=[]
    for j in range(len(g)+1):
        best=(1e18,-1,None)
        for a,(v,(pos,age)) in enumerate(V[-1]):
            if j==len(g): t=.8 if age==0 else 0.; np_=(pos,age+1)
            elif pos is None: t=.5; np_=(g[j][:2],0)
            else:
                D=np.hypot(g[j][0]-pos[0],g[j][1]-pos[1]); free=14*(1+age); t=min(max(0,D-free)/45.,6 if age<3 else 3.)+min(D/200,.5)*.3+(0.6 if age else 0); np_=(g[j][:2],0)
            if v+t<best[0]: best=(v+t,a,np_)
        row.append((best[0]+cost[j],best[2])); bk.append(best[1])
    V.append(row); back.append(bk)
j=int(np.argmin([v for v,_ in V[-1]])); path=[None]*n
for i in range(n-1,-1,-1): path[i]=G[i][j] if j<len(G[i]) else None; j=back[i][j]
XY=[p[:2] if p else None for p in path]
for i in range(n):
    if XY[i] is None and i not in no:
        q,gap,_=line(i)
        if q and gap<=16: XY[i]=q
rot=lambda i,a,b:cv2.Rodrigues(cv2.Rodrigues(np.array(tr[b]['R'])@np.array(tr[a]['R']).T)[0]*((i-a)/(b-a)))[0]@np.array(tr[a]['R']); new=[None]*n; runs=[]
for i in range(n):
    if tr[i] and i not in fix: new[i]=tr[i]; continue
    if XY[i] is None: new[i]=None; continue
    a=max([k for k in A if k<i],default=None); b=min([k for k in A if k>i],default=None); R=rot(i,a,b) if a is not None and b is not None else np.array(tr[a if a is not None else b]['R']); near=[(XY[k],np.exp(-(k-i)**2/3.)) for k in range(max(0,i-2),min(n,i+3)) if XY[k] and np.hypot(XY[k][0]-XY[i][0],XY[k][1]-XY[i][1])<45]; w=sum(v for _,v in near); x=sum(p[0]*v for p,v in near)/w; y=sum(p[1]*v for p,v in near)/w; z=float(zz[i]); new[i]=dict(kind='bridge',R=np.round(R,7).tolist(),T=[(x-959.5)/f*z,(y-539.5)/f*z,z],q=.5,alt=0.)
d['cubes'][0]['track']=new; json.dump(d,open(W+'/cubes.json','w')); h=[i+1 for i in range(n) if new[i] is None]; r=[]
for i in h:
    if r and i==r[-1][1]+1: r[-1][1]=i
    else: r.append([i,i])
print(c,'sure',len(A),'found',sum(1 for e in new if e and e['kind']=='bridge'),'hidden',len(h),r)
