"""Follow one printed cube through a clip: candidates per frame, best path, joint smoothing."""
import sys,json,os,time,cv2,numpy as np
sys.path[:0]=['X:/film-project/greensolve/scripts','X:/film-project/greensolve/solver']
import make_tag_block as t; from detection import MarkerDetector
c,out,name=sys.argv[1:4]; A0,A1=int(sys.argv[4]),int(sys.argv[5]); cv2.setNumThreads(1); t0=time.time(); f=2133.
F=np.load(f'{out}/gray/F{c}.npy',mmap_mode='r'); C=np.load(f'{out}/gray/C{c}.npy',mmap_mode='r')[A0:A1]; F=F[A0:A1]; n,H,W=F.shape; cx,cy=W/2-.5,H/2-.5
L=json.load(open(t.LAYOUT))['corners_mm']; book=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
N=26; g=(np.arange(N)+.5)/N*t.FACE; A,B=np.meshgrid(g,g); FP,FN,FT=[],[],[]
for tag,_,_,o,a,b in t.SIDES.values():
    o,a,b=(np.array(x,float) for x in(o,a,b)); FP.append(o+A.reshape(-1,1)*a+B.reshape(-1,1)*b); FN.append(np.cross(b,a).astype(float))
    m=np.ones((10,10)); m[1:9,1:9]=cv2.aruco.generateImageMarker(book,tag,8,borderBits=1)>128; k=cv2.GaussianBlur(np.kron(m,np.ones((26,26))),(0,0),7); FT.append(cv2.resize(k,(N,N),interpolation=cv2.INTER_AREA).ravel()*2-1)
FP,FN,FT=map(np.array,(FP,FN,FT)); rot=lambda v:cv2.Rodrigues(np.asarray(v,float))[0]; log=lambda R:cv2.Rodrigues(R)[0].ravel()
cache={}
def pyr(i,s,x,y,R=448):
    x0=int(np.clip(round(x/128)*128-R,0,W-2*R)); y0=int(np.clip(round(y/128)*128-R,0,H-2*R)); k=(i,s,x0,y0)
    if k not in cache:
        im=cv2.GaussianBlur(np.asarray(F[i,y0:y0+2*R,x0:x0+2*R]),(0,0),s).astype(np.float32); cache[k]=(im,cv2.Sobel(im,cv2.CV_32F,1,0,ksize=3)/8,cv2.Sobel(im,cv2.CV_32F,0,1,ksize=3)/8,x0,y0)
        if len(cache)>40: cache.pop(next(iter(cache)))
    return cache[k]
def smp(im,u,v): return cv2.remap(im,u[None],v[None],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)[0].astype(float)
def terms(i,R,T,s,hide):
    """Normal equations and score at one pose."""
    JJ=np.zeros((6,6)); Jr=np.zeros(6); num=area=0.
    if not 150<T[2]<3000: return JJ,Jr,0.
    im,gx,gy,x0,y0=pyr(i,s,f*T[0]/T[2]+cx,f*T[1]/T[2]+cy)
    for P,nn,tt in zip(FP,FN,FT):
        X=P@R.T+T; m=X.mean(0); q=-(R@nn)@m/np.linalg.norm(m)
        if q<.15: continue
        u=(f*X[:,0]/X[:,2]+cx); v=(f*X[:,1]/X[:,2]+cy); ok=(u>2)&(u<W-3)&(v>2)&(v<H-3)
        if hide is not None: ok&=~hide(u,v,m[2])
        fr=ok.mean()
        if fr<.2: continue
        area+=q*fr; X=X[ok]; tm=tt[ok]; u=(u[ok]-x0).astype(np.float32); v=(v[ok]-y0).astype(np.float32); I=smp(im,u,v); w=np.ones(len(I))
        for _ in range(4):
            W2=w*w; sw=W2.sum(); mt=(W2@tm)/sw; mi=(W2@I)/sw; ga=(W2@((tm-mt)*(I-mi)))/max(W2@(tm-mt)**2,1e-9); r=I-mi-ga*(tm-mt); sg=max(3,1.48*np.median(np.abs(r))); w=1/(1+(r/(1.5*sg))**2)
        if ga<2.5: continue
        W2=w*w; Gx,Gy=smp(gx,u,v),smp(gy,u,v); z=X[:,2]; d=np.stack([Gx*f/z,Gy*f/z,-(Gx*X[:,0]+Gy*X[:,1])*f/z**2],1); J=np.concatenate([np.cross(X-T,d),d],1); J-=(W2@J)/W2.sum()
        k=W2/(sg*sg)/12; JJ+=(J*k[:,None]).T@J; Jr+=(J*k[:,None]).T@r        # neighbouring samples are not independent
        sw=w.sum(); a,b=I-(w@I)/sw,tm-(w@tm)/sw; num+=q*fr*(w@(a*b))/np.sqrt((w@a**2)*(w@b**2)+1e-9)*min(1,w.mean()/.5)
    return JJ,Jr,num/area if area>.1 else 0.
def align(i,R,T,steps=((5,5),(2.5,5),(1.3,6))):
    for s,it in steps:
        for _ in range(it):
            JJ,Jr,q=terms(i,R,T,s,hide[i])
            if q==0: return R,T,0.
            dx=-np.linalg.solve(JJ+np.diag(np.diag(JJ)*1e-3+1e-6),Jr); a,b=np.linalg.norm(dx[:3]),np.linalg.norm(dx[3:]); dx*=min(1,.15/max(a,1e-9),25/max(b,1e-9)); R=rot(dx[:3])@R; T=T+dx[3:]
            if a<3e-4 and b<.05: break
    return R,T,terms(i,R,T,1.3,hide[i])[2]
def hider(p):
    if p is None or p['q']<.6: return None
    h=t.H; T=np.array(p['T']); Z=np.array([[x,y,z] for x in(-h,h) for y in(-h,h) for z in(-h,h)])@np.array(p['R']).T+T; uv=Z[:,:2]/Z[:,2:]*f+[cx,cy]; m=np.zeros((H//4,W//4),np.uint8); cv2.fillConvexPoly(m,(cv2.convexHull(uv.astype(np.float32))/4).astype(int),1); m=cv2.dilate(m,np.ones((5,5)))
    return lambda u,v,z:(m[np.clip(v/4,0,H//4-1).astype(int),np.clip(u/4,0,W//4-1).astype(int)]>0)&(z>T[2])
hide=[None]*n; fo=f"{out}/r{c}_{'white' if name=='green' else 'green'}.json"
if os.path.exists(fo): hide=[hider(p) for p in json.load(open(fo))[A0:A1]]
def dist(a,b): return np.linalg.norm(a[1]-b[1]),np.degrees(np.linalg.norm(log(a[0]@b[0].T)))
cand=[[] for _ in range(n)]
def color(i,q):       # the cube of the other colour carries the same tags
    r=[]
    for P,nn in zip(FP,FN):
        X=P[::9]@q[0].T+q[1]; m=X.mean(0)
        if -(q[0]@nn)@m/np.linalg.norm(m)<.25: continue
        uv=(X[:,:2]/X[:,2:]*f+[cx,cy])/2; uv=uv[(uv[:,0]>1)&(uv[:,0]<1918)&(uv[:,1]>1)&(uv[:,1]<1078)].astype(int); r.append(C[i][uv[:,1],uv[:,0]].astype(float))
    if not r: return True
    r=np.concatenate(r); k=np.median((r[:,1]-r[:,0])/(r[:,1]+8)); return k>.09 if name=='green' else k<.09
def add(i,q):
    if q[2]<.38 or not color(i,q): return False
    for k,o in enumerate(cand[i]):
        d,a=dist(o,q)
        if d<3 and a<2:
            if q[2]>o[2]+.002: cand[i][k]=q
            return False
    cand[i].append(q); cand[i].sort(key=lambda p:-p[2]); del cand[i][6:]; return True
seen=[]
for i0,tag,kind,co,_,_ in json.load(open(out+'/tags3.json')):
    i=i0-A0
    if not 0<=i<n: continue
    if kind!=name: continue
    co=np.array(co)
    ok,rv,tv,_=cv2.solvePnPGeneric(np.array(L[str(tag)]),co,np.array([[f,0,cx],[0,f,cy],[0,0,1.]]),None,flags=cv2.SOLVEPNP_IPPE)
    for r_,tt in zip(rv,tv): add(i,align(i,rot(r_),tt.ravel(),((2.5,6),(1.3,5))))
    seen.append(i)
SE={int(k)-A0:v for k,v in json.load(open(out+'/marks3.json'))[name].items() if A0<=int(k)<A1}
for i,qd in SE.items():       # corners of one side marked by hand (half size pixels): try every side and turn
    qd=np.array(qd,float); bs=[]
    for tag,_,_,o,a,b in t.SIDES.values():
        o,a,b=(np.array(x,float) for x in(o,a,b)); q3=np.array([o,o+a*t.FACE,o+(a+b)*t.FACE,o+b*t.FACE])
        for k in range(4):
            ok,rv,tv,_=cv2.solvePnPGeneric(q3,np.roll(qd,k,0),np.array([[f,0,cx],[0,f,cy],[0,0,1.]]),None,flags=cv2.SOLVEPNP_IPPE)
            for r,tt in zip(rv,tv): q=align(i,rot(r),tt.ravel()); bs.append((q[2],tag,k,q))
    bs.sort(key=lambda p:-p[0]); print('seed',i+A0,[(round(p[0],2),p[1],p[2]) for p in bs[:4]])
    for p in bs[:2]: add(i,p[3])
if not seen and not SE: print(name,A0,A1,'no tags'); sys.exit()
cv2.setNumThreads(1); t1=time.time()
def path(gap=6.):
    """Viterbi: high score, smooth motion; a frame may stay empty."""
    cost=[];back=[]
    for i in range(n):
        ci=[(8*(1-q[2])**1 if True else 0) for q in cand[i]]+[gap]; row=[];bk=[]
        for k,cc in enumerate(ci):
            best=(1e9,-1)
            if i==0: best=(0,-1)
            else:
                for j,pc in enumerate(cost[-1]):
                    if k<len(cand[i]) and j<len(cand[i-1]): d,a=dist(cand[i-1][j],cand[i][k]); tr=min((d/9)**2+(a/5)**2,14)
                    else: tr=1.5
                    if pc+tr<best[0]: best=(pc+tr,j)
            row.append(best[0]+cc); bk.append(best[1])
        cost.append(row); back.append(bk)
    k=int(np.argmin(cost[-1])); P=[None]*n
    for i in range(n-1,-1,-1):
        P[i]=cand[i][k] if k<len(cand[i]) else None; k=back[i][k]
    return P
def between(a,b,k): return rot(log(b[0]@a[0].T)*k)@a[0],a[1]+(b[1]-a[1])*k
for rnd in range(3):
    P=path(); new=0
    for o in(1,-1):
        run=None; prev=None
        for i in (range(n) if o==1 else range(n-1,-1,-1)):
            if P[i] is not None and P[i][2]>.72: prev,run=run,P[i]; continue
            if run is None: continue
            st=[run[:2]]+([between(prev,run,2.)] if prev is not None and dist(prev,run)[0]<40 and dist(prev,run)[1]<20 else [])
            q=max((align(i,*s) for s in st),key=lambda q:q[2])
            if q[2]<.8 and rnd<2:          # look around: shifts, then turns
                b0=st[-1]; z=b0[1][2]; tr=[]
                for dx in range(-32,33,8):
                    for dy in range(-32,33,8): T=b0[1]+np.array([dx*z/f,dy*z/f,0]); tr.append((terms(i,b0[0],T,4,hide[i])[2],b0[0],T))
                tr.sort(key=lambda p:-p[0])
                for _,R1,T1 in tr[:2]:
                    for ax in((0,0,0),(0,.25,0),(0,-.25,0),(.25,0,0),(-.25,0,0)):
                        q1=align(i,rot(ax)@R1,T1,((5,4),(2.5,4),(1.3,5)))
                        if q1[2]>q[2]+.01: new+=add(i,q1); q=q1
            new+=add(i,q); prev,run=(run,q) if q[2]>.4 else (None,None)
    if not new: break
P=path(); have=[i for i in range(n) if P[i] is not None]; t2=time.time()
# all frames together: brightness terms plus smooth motion (acceleration 2 mm, 1.5 degrees)
lo,hi=have[0],have[-1]; m=hi-lo+1; R=[];T=[]
for i in range(lo,hi+1):
    a=max(j for j in have if j<=i); b=min(j for j in have if j>=i); r,tt=between(P[a],P[b],0 if a==b else(i-a)/(b-a)); R.append(r);T.append(tt)
wa=np.r_[np.full(3,1/np.radians(1.5)),np.full(3,1/2.)]**2; q=np.zeros(m)
for it in range(14):
    M=np.zeros((6*m,6*m)); y=np.zeros(6*m); s=2 if it<5 else 1.3
    for k in range(m):
        JJ,Jr,q[k]=terms(lo+k,R[k],T[k],s,hide[lo+k])
        if q[k]>.4: M[6*k:6*k+6,6*k:6*k+6]+=JJ; y[6*k:6*k+6]+=Jr
    for k in range(1,m-1):
        e=np.r_[log(R[k+1]@R[k].T)-log(R[k]@R[k-1].T),T[k+1]-2*T[k]+T[k-1]]; rw=1/(1+(e@(wa*e))/25)      # a real jerk is allowed
        for a,ca in((-1,1),(0,-2),(1,1)):
            y[6*(k+a):6*(k+a)+6]+=ca*wa*rw*e
            for b,cb in((-1,1),(0,-2),(1,1)): M[range(6*(k+a),6*(k+a)+6),range(6*(k+b),6*(k+b)+6)]+=ca*cb*wa*rw
    dx=-np.linalg.solve(M+np.eye(6*m)*1e-3,y).reshape(m,6)
    dx*=np.minimum(1,np.minimum(.1/np.maximum(np.linalg.norm(dx[:,:3],axis=1),1e-9),15/np.maximum(np.linalg.norm(dx[:,3:],axis=1),1e-9)))[:,None]
    R=[rot(d[:3])@r for d,r in zip(dx,R)]; T=[tt+d[3:] for d,tt in zip(dx,T)]
res=[None]*n
for k in range(m): res[lo+k]=dict(R=R[k].tolist(),T=T[k].tolist(),q=float(q[k]))
json.dump(res,open(f'{out}/p3_{name}_{A0}.json','w'))
ac=[(lo+k,round(float(np.linalg.norm(T[k+1]-2*T[k]+T[k-1])),1),round(float(np.degrees(np.linalg.norm(log(R[k+1]@R[k].T)-log(R[k]@R[k-1].T)))),1)) for k in range(1,m-1)]
print(c,name,'offset',A0,'tags seen in',len(set(seen)),'frames',(min(seen),max(seen)) if seen else '','| followed',lo,'to',hi,'of',n,'score median %.2f'%np.median(q),'weak(<.7)',[lo+k for k in range(m) if q[k]<.7],'jerks',[a for a in ac if a[1]>8 or a[2]>6],'time',[round(x) for x in(t1-t0,t2-t1,time.time()-t2)])
