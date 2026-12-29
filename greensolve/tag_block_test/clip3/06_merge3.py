"""One track per cube for clip 3: best run per frame, a real throw, short gaps bridged."""
import sys,json,glob,itertools,cv2,numpy as np
s=sys.argv[1]; n=557; f=2133.; c=np.array([1919.5,1079.5]); rot=lambda v:cv2.Rodrigues(np.asarray(v,float))[0]; log=lambda R:cv2.Rodrigues(R)[0].ravel(); ang=lambda A,B:np.degrees(np.linalg.norm(log(A@B.T)))
# --- throw: two flights, the cube bumps into the back in between
S3=json.load(open(s+'/spin3b.json')); FL={}
Zu=1955.; Zd=2010.
for nm,lo,hi,z in(('up',292,306,Zu),('down',324,347,Zd)):
    q=S3[nm]; uv={int(k):np.array(v) for k,v in q['uv'].items()}; F=sorted(uv); x=np.array(F)-F[0]; py=np.polyfit(x,[uv[i][1] for i in F],2); px=np.polyfit(x,[uv[i][0] for i in F],1 if nm=='up' else 1); print(nm,'pixel error of the curve',np.round(np.std([uv[i][1]-np.polyval(py,i-F[0]) for i in F]),1),'fall mm/s2 %.0f'%(2*py[0]*z/f*2500))
    for i in range(lo,hi+1):
        c2=np.array([np.polyval(px,i-F[0]),np.polyval(py,i-F[0])]); FL[i]=(rot(np.array(q['w'])*(i-q['i0']))@np.array(q['R']),np.array([*((c2-c)/f*z),z]))
V={304:(1148,286),306:(1148,310),308:(1147,337),310:(1147,369),312:(1148,400),313:(1150,418),314:(1151,437),317:(1156,496),318:(1157,520),319:(1157,544),320:(1158,566),321:(1158,588),322:(1159,609),323:(1160,632),324:(1161,656),325:(1162,680),326:(1164,705)}      # read by eye behind the shoulder and arm
kk=sorted(V); up,dn=S3['up'],S3['down']; Rw=lambda q,i:rot(np.array(q['w'])*(i-q['i0']))@np.array(q['R'])
u0={i:FL[i][1][:2]/FL[i][1][2]*f+c for i in FL}; 
for i in range(301,330):
    a=np.array([np.interp(i,kk,[V[k][j] for k in kk])*2+.5 for j in(0,1)]) if 304<=i<=326 else u0[i]; u0[i]=a
u1={i:np.mean([u0[j] for j in range(max(292,i-1),min(347,i+1)+1)],0) if 300<=i<=332 else u0[i] for i in u0}
for i in range(292,348):
    z=np.interp(i,[304,326],[Zu,Zd]); R=Rw(up,i) if i<=310 else Rw(dn,i) if i>=325 else rot(log(Rw(dn,325)@Rw(up,310).T)*(i-310)/15)@Rw(up,310); FL[i]=(R,np.array([*((u1[i]-c)/f*z),z]))
# --- runs
out={}
old=json.load(open(s+'/r3_old.json')); at=lambda i,x,y:tuple(np.array(old[i]['T'][:2])/old[i]['T'][2]*f+c+[x/1.2,y/1.2])
H={'green':{94:(1915,1212),97:(1902,1168),100:(1890,1125),318:at(318,-20,2),324:at(324,-28,22),432:at(432,-19,-47),438:at(438,-53,-102),443:at(443,-5,-25),448:at(448,5,15),452:at(452,8,50),479:(2277,1561),483:at(483,-28,0),486:(2225,1412),488:(2216,1398),490:(2212,1385),494:(2205,1370)},'white':{282:(2198,1022),284:(2205,905),286:(2214,774),288:(2245,638),289:(2252,574),290:(2262,526)}}
for name in('green','white'):
    P=[None]*n
    for fn in glob.glob(f'{s}/p3_{name}_*.json'):
        o=int(fn.split('_')[-1][:-5])
        for i,q in enumerate(json.load(open(fn))):
            if q and i+o<n and (P[i+o] is None or q['q']>P[i+o]['q']): P[i+o]=q
    ok=lambda i:P[i] is not None and P[i]['q']>=(.42 if name=='green' and i>450 else .5)
    K={i:(np.array(P[i]['R']),np.array(P[i]['T'])) for i in range(n) if ok(i)}
    if name=='white': K={i:v for i,v in K.items() if i<281}
    else: K={i:v for i,v in K.items() if not(90<i<103 or 316<i<330 and P[i]['q']<.72 or 430<i<453)}
    for i in sorted(K):       # a pose that jumps away from both neighbours is wrong
        L=[j for j in K if 0<abs(j-i)<=4]
        if len(L)>=3:
            md=np.median([K[j][1][:2]/K[j][1][2]*f for j in L],0); 
            if np.linalg.norm(K[i][1][:2]/K[i][1][2]*f-md)>70: print(name,'dropped',i); del K[i]
    if name=='white':
        for i in range(292,348): 
            if i in FL: K[i]=FL[i]
    ks=sorted(K); end=494 if name=='green' else 347; tr=[None]*n; src=['']*n
    for i in range(end+1):
        if i in K: R,T=K[i]; src[i]='seen'
        else:
            lo=max((k for k in ks if k<i),default=None); hi=min((k for k in ks if k>i),default=None)
            if lo is None: R,T=K[hi]
            elif hi is None: R,T=K[lo]
            else: t=(i-lo)/(hi-lo); R=rot(log(K[hi][0]@K[lo][0].T)*t)@K[lo][0]; T=K[lo][1]*(1-t)+K[hi][1]*t
            h={k:v for k,v in H[name].items() if v and (lo is None or k>lo) and (hi is None or k<hi)}
            if h:      # centre read from the picture
                kk=sorted(h); X=[*([lo] if lo is not None else []),*kk,*([hi] if hi is not None else [])]; U=np.array([*([K[lo][1][:2]/K[lo][1][2]*f+c] if lo is not None else []),*[h[k] for k in kk],*([K[hi][1][:2]/K[hi][1][2]*f+c] if hi is not None else [])]); uv=np.array([np.interp(i,X,U[:,0]),np.interp(i,X,U[:,1])]); T=np.array([*((uv-c)/f*T[2]),T[2]])
            src[i]='bridged'
        tr[i]=[R,T]
    for i in range(2,end-1):        # calm the depth, which is the weakest reading
        if name=='white' and i>288: break
        z=np.mean([tr[j][1][2] for j in range(max(0,i-2),i+3)]); 
    Z=np.array([tr[i][1][2] for i in range(end+1)]); g=np.exp(-.5*(np.arange(-6,7)/2.5)**2); g/=g.sum(); Zs=np.convolve(np.pad(Z,6,'edge'),g,'valid')
    for i in range(end+1):
        if name=='white' and i>285: continue
        tr[i][1]=tr[i][1]*Zs[i]/Z[i]
    out[name]=tr; json.dump([None if v is None else dict(R=v[0].tolist(),T=v[1].tolist(),q=1. if src[i]=='seen' else .5,src=src[i]) for i,v in enumerate(tr)],open(f'{s}/r3_{name}.json','w'))
    br=[i for i in range(n) if src[i]=='bridged']; gr=[]; [gr.append([i,i]) if not gr or i!=gr[-1][1]+1 else gr[-1].__setitem__(1,i) for i in br]; print(name,'seen',src.count('seen'),'bridged',gr,'last',end)
    ac=[(i,round(float(np.linalg.norm(tr[i+1][1]-2*tr[i][1]+tr[i-1][1])))) for i in range(1,end)]; print('  sudden moves mm',[a for a in ac if a[1]>25], 'turns',[(i,round(ang(tr[i+1][0],tr[i][0]))) for i in range(end) if ang(tr[i+1][0],tr[i][0])>25])
