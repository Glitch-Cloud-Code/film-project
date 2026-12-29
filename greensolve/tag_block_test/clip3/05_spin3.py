"""Two flights: constant spin fitted to the outline of the white cube, checked against the printed pattern."""
import sys,json,glob,cv2,numpy as np
s=sys.argv[1]; C=np.load(s+'/gray/C3.npy',mmap_mode='r'); f=1066.5; c=np.array([959.5,539.5]); rot=lambda v:cv2.Rodrigues(np.asarray(v,float))[0]; h=32.5; Z=np.array([[x,y,z] for x in(-h,h) for y in(-h,h) for z in(-h,h)]); rng=np.random.default_rng(0)
def mask(i,x,y,r=48):
    a=C[i][y-r:y+r,x-r:x+r].astype(int); m=((a[...,1]-a[...,0]<30)|(a[...,1]-a[...,2]<30)).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5))); k,l,st,ce=cv2.connectedComponentsWithStats(m); q=l[r-12:r+12,r-12:r+12]; q=q[q>0]; return (l==np.bincount(q).argmax()).astype(np.uint8) if len(q) else m*0
out={}
for name,B in(('up',{i:v for i,v in zip(range(293,303),[(1149,240),(1151,239),(1151,237),(1150,235),(1149,234),(1148,234),(1148,235),(1148,239),(1148,245),(1149,252)])}),('down',{326:(1165,702),328:(1171,751),330:(1176,799),332:(1180,854),334:(1188,909),336:(1197,960),338:(1204,1011)})):
    M={}; U={}; W={}
    for i,(x,y) in B.items():
        m=mask(i,x,min(y,1031)); a=int(m.sum())
        if not 1200<a<5500: print(name,i,'area',a); continue
        ys,xs=np.nonzero(m); M[i]=m; U[i]=np.array([xs.mean(),ys.mean()]); W[i]=a
    F=sorted(M); i0=F[len(F)//2]; side=np.sqrt(np.median([W[i] for i in F])/1.5); z=f*65/side; print(name,F,'area',[W[i] for i in F],'side px %.1f depth mm %.0f'%(side,z))
    def score(R0,w,z=z):
        t=0
        for i in F:
            X=Z@(rot(w*(i-i0))@R0).T+[0,0,z]; uv=X[:,:2]/X[:,2:]*f; uv=uv-uv.mean(0)+U[i]; m=np.zeros((96,96),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull(uv.astype(np.float32)).round().astype(int),1); t+=(m&M[i]).sum()/(m|M[i]).sum()
        return t/len(F)
    P=[]
    if name=='up':
        J={}
        for k in range(6): J.update({int(a):b for a,b in json.load(open(f'{s}/fl_{k}.json')).items()})
        starts=[(i,np.array(q['R'])) for i in range(294,303) for q in J.get(i,[])[:3] if q['q']>.55]
    for _ in range(6000):
        w=rng.normal(size=3); w*=np.radians(rng.uniform(3,45))/np.linalg.norm(w)
        if name=='up': i,R=starts[rng.integers(len(starts))]; R0=rot(w*(i0-i))@R
        else: R0=rot(rng.normal(size=3)*1.5)
        P.append((score(R0,w),R0,w))
    P.sort(key=lambda p:-p[0]); P=P[:12]
    for q in range(len(P)):
        b=P[q]
        for k in range(500):
            sg=.25*.99**k; p=(rot(rng.normal(size=3)*sg)@b[1],b[2]+rng.normal(size=3)*sg*.25); v=score(*p)
            if v>b[0]: b=(v,*p)
        P[q]=b
    P.sort(key=lambda p:-p[0]); b=P[0]; print(name,'outline overlap %.3f'%b[0],'spin deg/frame %.1f'%np.degrees(np.linalg.norm(b[2])),'next best',[(round(p[0],3),round(float(np.degrees(np.linalg.norm(p[2]))),1)) for p in P[1:5]])
    if name=='up': print('  pattern agrees (frame, deg)',[(i,round(min(np.degrees(np.linalg.norm(cv2.Rodrigues(rot(b[2]*(i-i0))@b[1]@np.array(q['R']).T)[0])) for q in J[i]))) for i in range(294,303) if i in J])
    out[name]=dict(i0=i0,R=b[1].tolist(),w=b[2].tolist(),z=float(z),uv={i:[float(v) for v in (U[i]-48+np.array([B[i][0],min(B[i][1],1031)]))*2+.5] for i in F})
json.dump(out,open(s+'/spin3.json','w'))
