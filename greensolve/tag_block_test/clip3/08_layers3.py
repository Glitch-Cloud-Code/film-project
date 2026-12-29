"""Clip 3: split the keyed actor into body, front of the white cube, front of the green cube; write the poses."""
import sys,json,os,cv2,numpy as np
from concurrent.futures import ThreadPoolExecutor
s,F=sys.argv[1:3]; W=F+'/shot_3'; n=557; ONLY=[int(v) for v in sys.argv[3].split(',')] if len(sys.argv)>3 else range(n); f,c=1066.5,np.array([959.5,539.5])
J={k:json.load(open(f'{s}/r3_{k}.json')) for k in('green','white')}; CC=np.load(s+'/gray/C3.npy',mmap_mode='r'); FL=292; UNDER=476; GONE=489; cv2.setNumThreads(1)
for d in('body','nearf','farf'): os.makedirs(f'{W}/{d}',exist_ok=True)
def hull(p,g):
    h=32.5*g; Z=np.array([[x,y,q] for x in(-h,h) for y in(-h,h) for q in(-h,h)])@np.array(p['R']).T+p['T']; m=np.zeros((1080,1920),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull((Z[:,:2]/Z[:,2:]*f+c).astype(np.float32)).round().astype(int),1); return m
def comps(m,keep):
    k,l,st,ce=cv2.connectedComponentsWithStats(m); return np.isin(l,[a for a in range(1,k) if keep(st[a],ce[a])])
def REF(i):       # where the body is, without the cube that peeks out behind it
    h=lambda j:(cv2.imread(f'{W}/hint/hint_{j+1:04d}.png',0)>110).astype(np.uint8)
    if not 309<=i<=326: return cv2.dilate(h(i),np.ones((5,5)))
    d=lambda m:cv2.distanceTransform(m,cv2.DIST_L2,3)-cv2.distanceTransform(1-m,cv2.DIST_L2,3)
    return ((d(h(i-6))+d(h(i+6)))/2>-3.).astype(np.uint8)        # the outline half way between
def one(i):
    K=cv2.imread(f'{W}/clean/{i:04d}.png',-1); H=cv2.imread(f'{W}/hint/hint_{i+1:04d}.png',0); q=cv2.GaussianBlur(np.asarray(CC[i]).astype(np.float32),(0,0),1.1); b,g,r=q[...,0],q[...,1],q[...,2]; t=q.sum(2)+1; ra=(r-g)/t; rb=(r-b)/t
    zero=np.zeros((1080,1920),np.uint8); held={'white':J['white'][i] is not None and i<FL,'green':J['green'][i] is not None and i<=GONE}; front={'white':zero,'green':zero}; gone=zero.copy()
    K=K.copy(); far=cv2.dilate((H>40).astype(np.uint8),np.ones((41,41)))==0; K[far,3]=0
    dark=((q.max(2)<62)&(K[...,3]<200)&(cv2.dilate((K[...,3]>220).astype(np.uint8),np.ones((13,13)))>0)&(np.asarray(H)<250)).astype(np.uint8); dark=cv2.morphologyEx(dark,cv2.MORPH_CLOSE,np.ones((3,3))); dark=comps(dark,lambda st,ce:20<=st[4]<900)       # the watch reflects green
    dark&=cv2.dilate(((ra>.06)&(K[...,3]>200)).astype(np.uint8),np.ones((41,41)))>0
    for k in J:
        if J[k][i] is not None: dark&=hull(J[k][i],1.35)==0
    K[...,3]=np.where(dark,255,K[...,3])
    if J['white'][i] is not None and i>=FL: m=(hull(J['white'][i],1.7)>0)&(REF(i)==0); K[m,3]=0       # the real cube behind the actor
    for k in front:
        if not held[k]: continue
        h=hull(J[k][i],1.10)>0; h2=hull(J[k][i],1.22)>0
        if k=='white': skin=(ra>.036)&(rb>.02)&((r>135)|(ra>.12))
        elif i<UNDER: skin=(ra>.030)&(rb>.02)
        else: skin=~((g-r>5)&(g-b>-6)&(g>45))          # sliding under the shirt: all that is not green lies in front
        m=(h2&skin&(K[...,3]>90)).astype(np.uint8); m=cv2.morphologyEx(cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3))),cv2.MORPH_CLOSE,np.ones((5,5)))
        m=comps(m,lambda st,ce:st[4]>=90).astype(np.uint8); m|=(comps(1-m,lambda st,ce:st[4]<60)).astype(np.uint8)&h2.astype(np.uint8); front[k]=m
        br=J[k][i]['src']!='seen'; wide=hull(J[k][i],(1.7 if br else 1.3) if k=='green' else 1.18 if i<287 else 1.5)>0
        if k=='green': left=wide&(g-r>(5 if br else 14))&(g-b>(2 if br else 4))&(K[...,3]>8)          # what the key kept of the real cube
        else: left=wide&(b-r>-14)&(q.min(2)>95)&(i>=280)&(ra<.02)
        left=cv2.morphologyEx(left.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3))); left=cv2.dilate(left,np.ones((5,5))); m[left>0]=0; front[k]=m
        if k=='green' and i>=UNDER: m[q.max(2)<75]=0          # the trousers are behind the cube
        core=((h|(left>0))&(m==0)).astype(np.uint8); core=cv2.morphologyEx(core,cv2.MORPH_OPEN,np.ones((3,3))); gone|=core
    if GONE<i<GONE+45:       # what still shows through under the hem
        m=(hull(J['green'][GONE],2.6)>0)&(g-r>10)&(g-b>2); m=cv2.GaussianBlur(cv2.dilate(m.astype(np.uint8),np.ones((5,5))).astype(np.float32),(0,0),1.5)[...,None]; gy=K[...,:3].min(2,keepdims=True)*.9; K[...,:3]=(K[...,:3]*(1-m)+gy*m).astype(np.uint8)
    B=K.copy()
    if gone.any():
        ys,xs=np.nonzero(gone); y0,y1,x0,x1=max(0,ys.min()-40),min(1080,ys.max()+40),max(0,xs.min()-40),min(1920,xs.max()+40); sub=K[y0:y1,x0:x1]; g1=gone[y0:y1,x0:x1]; hand=cv2.dilate((front['white']|front['green'])[y0:y1,x0:x1],np.ones((9,9))); m=((cv2.dilate(g1,np.ones((5,5)))|hand)>0).astype(np.uint8)
        pm=(sub[...,:3]*(sub[...,3:]/255.)).astype(np.uint8); P=cv2.inpaint(pm,m,5,cv2.INPAINT_TELEA); A=cv2.inpaint(sub[...,3],m,5,cv2.INPAINT_TELEA).astype(np.float32); A=np.clip((A-110)*3.2,0,255); rgb=np.clip(P/np.maximum(A[...,None]/255.,.35),0,255); o=np.dstack([rgb,A]); soft=cv2.GaussianBlur(cv2.dilate(g1,np.ones((3,3))).astype(np.float32),(0,0),.9)[...,None]; B[y0:y1,x0:x1]=(sub*(1-soft)+o*soft).astype(np.uint8)
    cv2.imwrite(f'{W}/body/{i:04d}.png',B)
    for nm,k in(('nearf','white'),('farf','green')): q=K.copy(); q[...,3]=(q[...,3]*np.minimum(1,cv2.GaussianBlur(front[k].astype(np.float32),(0,0),.8))).astype(np.uint8); cv2.imwrite(f'{W}/{nm}/{i:04d}.png',q)
    return i
with ThreadPoolExecutor(6) as e: done=list(e.map(one,ONLY))
# poses: camera level, 1.33 m high; metres, z up, y away from the camera, origin on the floor under the actor
CAM=np.array([0,0,1.33]); M=np.array([[1,0,0],[0,0,1],[0,-1,0.]]); held=lambda k,i:J[k][i] is not None and (i<FL if k=='white' else i<=GONE)
z=[max(J[k][i]['T'][2] for k in J if held(k,i))/1000 if any(held(k,i) for k in J) else None for i in range(n)]
for i in range(1,n): z[i]=z[i] or z[i-1]
z=np.array([max(z[max(0,i-12):i+13]) for i in range(n)]); ker=np.exp(-.5*(np.arange(-40,41)/14)**2); ker/=ker.sum(); BD=np.convolve(np.pad(z,40,'edge'),ker,'valid')+.075; body=float(BD.mean()); o=np.array([0.,body,0]); out={}
for k in J:
    pos,rt,sc=[],[],[]; last=None
    for i in range(n):
        p=J[k][i] or last or next(q for q in J[k] if q); last=p; T=np.array(p['T'])/1000; g=1.
        if k=='white' and i>=FL: g=(BD[i]+.22)/1.955       # thrown over the shoulder: same picture, but behind the body
        pos.append((M@(T*g)+CAM-o).tolist()); rt.append((M@np.array(p['R'])).tolist()); sc.append(g)
    out[k]=dict(pos=pos,rot=rt,scale=sc,show=[J[k][i] is not None and (k=='white' or i<=GONE) for i in range(n)])
cam=np.eye(4); cam[:3,:3]=M@np.diag([1,-1,-1.]); cam[:3,3]=CAM-o; foot=lambda d:[float(-o[0]),float(d/.97-o[1]),0.]
depth={k:[ (J[k][i]['T'][2]/1000-.062) if held(k,i) else 1.2 for i in range(n)] for k in J}
D=dict(width=1920,height=1080,frames=n,f_px=f,k=[0,0,0],cameras={str(i+1):cam.tolist() for i in range(n)},cubes=out,subjects=[dict(id=j+1,name=k,parts=[j+1],held=list(range(1,n+1)),feet=[foot(BD[i] if j==0 else depth['white' if j==1 else 'green'][i]) for i in range(n)],other=[[None]*3]*n) for j,k in enumerate(('body','nearf','farf'))])
if os.path.exists(W+'/placed.json'):
    lv=json.load(open(W+'/placed.json'))['subjects'][0].get('level')
    if lv:
        for q in D['subjects']: q['level']=lv
json.dump(D,open(W+'/placed.json','w')); print('layers',len(done),'body depth',BD.min().round(2),BD.max().round(2),'cube depth',{k:(round(min(p['T'][2] for p in J[k] if p)),round(max(p['T'][2] for p in J[k] if p))) for k in J},'hands above floor',{k:round(float(np.median([p[2] for p in out[k]['pos'][:290]])),2) for k in out})
