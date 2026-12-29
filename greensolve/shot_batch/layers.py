"""Take the paper cubes out of the keyed actor and split off the fingers in front of them, from the panel's cubes.json.
layers.py S F CLIP [frames]  ->  body, nearf (first cube), farf (second cube); adds the layers to placed.json"""
import sys,json,os,cv2,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; W=f'{F}/shot_{c}'; D=json.load(open(W+'/placed.json')); n=D['frames']; ONLY=[int(v)-1 for v in sys.argv[4].split(',')] if len(sys.argv)>4 else range(n); f,cc=1066.5,np.array([959.5,539.5]); cv2.setNumThreads(1)
Q=json.load(open(W+'/cubes.json'))['cubes']; J=[[e if e and e.get('R') and e.get('kind')!='hidden' else None for e in q['track']] for q in Q]; green=[q['look']=='COLOUR' for q in Q]; names=('nearf','farf')[:len(Q)]
for d in ('body',)+names: os.makedirs(f'{W}/{d}',exist_ok=True)
def hull(p,g):
    h=32.5*g; Z=np.array([[x,y,q] for x in(-h,h) for y in(-h,h) for q in(-h,h)])@np.array(p['R']).T+p['T']; m=np.zeros((1080,1920),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull((Z[:,:2]/np.maximum(Z[:,2:],150)*f+cc).astype(np.float32)).round().astype(int),1); return m
def comps(m,keep): k,l,st,ce=cv2.connectedComponentsWithStats(m.astype(np.uint8)); a=np.array([False]+[keep(st[j]) for j in range(1,k)]); return a[l]
def one(i):
    src=f'{W}/clean/{i:04d}.png'; have=[k for k in range(len(J)) if J[k][i]]
    if not have:
        for d in ('body',): 
            p=f'{W}/{d}/{i:04d}.png'; os.path.exists(p) and os.remove(p); os.link(src,p)
        for d in names: cv2.imwrite(f'{W}/{d}/{i:04d}.png',np.zeros((1080,1920,4),np.uint8))
        return 0
    K=cv2.imread(src,-1); P=cv2.imread(f'{W}/plate/plate_{i+1:04d}.png'); q=cv2.GaussianBlur(P.astype(np.float32),(0,0),1.1); b,g,r=q[...,0],q[...,1],q[...,2]; t=q.sum(2)+1; ra=(r-g)/t; rb=(r-b)/t; gone=np.zeros((1080,1920),np.uint8); front={}
    for k in have:
        h=hull(J[k][i],1.08)>0; h2=hull(J[k][i],1.2)>0; skin=(ra>.030)&(rb>.02) if green[k] else (ra>.036)&(rb>.02)&((r>135)|(ra>.12)); skin=skin|((b-r>50)&(b>g+8)&(b>90)) if c=='16' else skin; a=max(20,int(h.sum()*.006))
        m=(h2&skin&(K[...,3]>90)).astype(np.uint8); m=cv2.morphologyEx(cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3))),cv2.MORPH_CLOSE,np.ones((5,5))); m=comps(m,lambda st:st[4]>=a).astype(np.uint8); m|=(comps(1-m,lambda st:st[4]<a)&h2).astype(np.uint8)
        wide=hull(J[k][i],1.32)>0
        if green[k]: left=wide&(g-r>10)&(g-b>3)&(K[...,3]>8)
        else: left=wide&~h&(K[...,3]>8)&(ra<.02)&(cv2.GaussianBlur((K[...,3]>200).astype(np.float32),(0,0),25)<.55)     # paper that sticks out, only where no shirt is around
        left=cv2.dilate(cv2.morphologyEx(left.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3))),np.ones((5,5))); m[(left>0)&~skin]=0; front[k]=m; core=((h|(left>0))&(m==0)).astype(np.uint8); gone|=cv2.morphologyEx(core,cv2.MORPH_OPEN,np.ones((3,3)))
    B=K.copy(); allf=sum(front.values())>0
    if gone.any():
        ys,xs=np.nonzero(gone); y0,y1,x0,x1=max(0,ys.min()-40),min(1080,ys.max()+40),max(0,xs.min()-40),min(1920,xs.max()+40); sub=K[y0:y1,x0:x1]; g1=gone[y0:y1,x0:x1]; hand=cv2.dilate(allf[y0:y1,x0:x1].astype(np.uint8),np.ones((9,9))); m=((cv2.dilate(g1,np.ones((5,5)))|hand)>0).astype(np.uint8); z=2 if g1.shape[0]*g1.shape[1]>90000 else 1; sm=lambda a:cv2.resize(a,(a.shape[1]//z,a.shape[0]//z),interpolation=cv2.INTER_NEAREST); up=lambda a:cv2.resize(a,(g1.shape[1],g1.shape[0]))
        pm=(sub[...,:3]*(sub[...,3:]/255.)).astype(np.uint8); I=up(cv2.inpaint(sm(pm),sm(m),5,cv2.INPAINT_TELEA)); A=up(cv2.inpaint(sm(sub[...,3]),sm(m),5,cv2.INPAINT_TELEA)).astype(np.float32); A=np.clip((A-110)*3.2,0,255); rgb=np.clip(I/np.maximum(A[...,None]/255.,.35),0,255); o=np.dstack([rgb,A]); soft=cv2.GaussianBlur(cv2.dilate(g1,np.ones((3,3))).astype(np.float32),(0,0),.9)[...,None]; B[y0:y1,x0:x1]=(sub*(1-soft)+o*soft).astype(np.uint8)
        near=cv2.dilate(gone,np.ones((25,25)))>0; bit=comps(B[...,3]>40,lambda st:st[4]<900)&near&~allf; B[cv2.dilate(bit.astype(np.uint8),np.ones((5,5)))>0,3]=0
    p=f'{W}/body/{i:04d}.png'; os.path.exists(p) and os.remove(p); cv2.imwrite(p,B)
    for k,nm in enumerate(names):
        u=K.copy(); u[...,3]=(u[...,3]*np.minimum(1,cv2.GaussianBlur(front[k].astype(np.float32),(0,0),.8))).astype(np.uint8) if k in front else 0; cv2.imwrite(f'{W}/{nm}/{i:04d}.png',u)
    return 1
with ThreadPoolExecutor(4) as e: r=list(e.map(one,ONLY))
cam=[np.array(D['cameras'][str(i+1)]) for i in range(n)]; base=D['subjects'][0]; bf=np.array(base.get('feet0',base['feet'])); base['feet0']=bf.tolist()
def dep(i,p): p=np.array([p[0],p[1],0])-cam[i][:3,3]; v=-cam[i][:3,2]; h=v*[1,1,0]; return float(p@h/max(np.linalg.norm(h),.2))
def at(i,d):      # floor point at this distance in front of the camera, on the line to the actor
    v=bf[i]-cam[i][:3,3]; v[2]=0; return (cam[i][:3,3]*[1,1,0]+v*d/max(np.linalg.norm(v),.01)).tolist()
z=[[J[k][i]['T'][2]/1000 if J[k][i] else None for i in range(n)] for k in range(len(J))]; d0=[max([np.linalg.norm((bf[i]-cam[i][:3,3])[:2])]+[z[k][i]/.95+.1 for k in range(len(J)) if z[k][i]]) for i in range(n)]; g=np.exp(-.5*(np.arange(-40,41)/12)**2); mx=[max(d0[max(0,i-10):i+11]) for i in range(n)]; d0=np.convolve(np.pad(mx,40,'edge'),g/g.sum(),'valid')
L=[dict(base,id=1,name='body',parts=[1],held=list(range(1,n+1)),feet=[at(i,d0[i]) for i in range(n)])]
for k,nm in enumerate(names): L.append(dict(id=k+2,name=nm,parts=[k+2],held=list(range(1,n+1)),feet=[at(i,(z[k][i]-.062)/.97 if z[k][i] else 1.2) for i in range(n)],other=[[None]*3]*n,**({'level':base['level']} if 'level' in base else {})))
if D.get('lying'):       # seen from above: the actor's card stays above the floor; a cube that overlaps him comes forward and shrinks, which looks the same in the picture
    def card(i,dz):      # floor point whose card has this depth along the view axis
        o=cam[i][:3,3]; ax=-cam[i][:3,2]; v=(bf[i]-o)*[1,1,0]; v/=np.linalg.norm(v); return ((o*[1,1,0])+v*(dz+o[2]*ax[2])/max(v@ax,.05)).tolist()
    db=[float((bf[i]-cam[i][:3,3])@-cam[i][:3,2]) for i in range(n)]
    def meets(i):
        if not any(z[k][i] for k in range(len(J))): return [False]*len(J)
        m=cv2.imread(f'{W}/body/{i:04d}.png',-1)[...,3]>12; return [bool(z[k][i] and (m&(hull(J[k][i],1.25)>0)).any()) for k in range(len(J))]
    with ThreadPoolExecutor(4) as e: mt=list(e.map(meets,range(n)))
    sc=[[min(1.,(db[i]-.015)/(z[k][i]+.057)) if mt[i][k] else 1. for i in range(n)] for k in range(len(J))]; L[0]['feet']=bf.tolist(); D['cube_scale']={q['uid']:sc[k] for k,q in enumerate(Q)}
    for k in range(len(J)): L[k+1]['feet']=[card(i,(z[k][i]-.062)*sc[k][i] if z[k][i] else max(.4,db[i]-.2)) for i in range(n)]
    print(c,'lying: card depth m',np.percentile(db,[0,50,100]).round(2),'cube brought forward in',sum(v<1 for r in sc for v in r),'frames, smallest',round(min(min(r) for r in sc),2))
D['subjects']=L; json.dump(D,open(W+'/placed.json','w')); json.dump([dict(uid=q['uid'],name=q['name'],glow=q['look']=='COLOUR') for q in Q],open(W+'/replace.json','w')); print(c,'layers with a cube',sum(r),'of',len(r),flush=True)
