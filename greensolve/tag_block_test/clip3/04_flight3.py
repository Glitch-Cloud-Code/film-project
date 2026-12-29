"""Follow one printed cube through a clip: candidates per frame, best path, joint smoothing."""
import sys,json,os,time,cv2,numpy as np
sys.path[:0]=['X:/film-project/greensolve/scripts','X:/film-project/greensolve/solver']
import make_tag_block as t; from detection import MarkerDetector
c,out,name='3',sys.argv[1],'white'; A0,A1=0,557; cv2.setNumThreads(1); t0=time.time(); f=2133.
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

B={292:(2302,488),293:(2299,481),294:(2303,478),295:(2302,474),296:(2300,471),297:(2299,469),298:(2297,468),299:(2297,470),300:(2297,478),301:(2297,490),302:(2298,505),303:(2300,522)}
hide=[None]*557; rng=np.random.default_rng(1); k,m=int(sys.argv[2]),int(sys.argv[3]); res={}
for i in list(B)[k::m]:
    o=[]; u,v=B[i]
    for _ in range(900):
        w=rng.normal(size=4); w/=np.linalg.norm(w); a=2*np.arccos(abs(w[0])); ax=w[1:]*np.sign(w[0])/max(np.linalg.norm(w[1:]),1e-9); R=rot(ax*a); z=1950.; T=np.array([(u-cx)*z/f,(v-cy)*z/f,z]); q=terms(i,R,T,5,None)[2]; o.append((q,R,T))
    o.sort(key=lambda p:-p[0]); p=[align(i,R,T) for _,R,T in o[:140]]; p.sort(key=lambda q:-q[2]); g=[]
    for q in p:
        if all(dist(q,h)[1]>8 for h in g): g.append(q)
    res[i]=[dict(R=q[0].tolist(),T=q[1].tolist(),q=float(q[2])) for q in g[:8]]
json.dump(res,open(f'{out}/fl_{k}.json','w')); print({i:[(round(q['q'],2),[round(x) for x in q['T']]) for q in v[:2]] for i,v in res.items()},round(time.time()-t0))
