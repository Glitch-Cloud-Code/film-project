"""Split the keyed actor: body without cubes, fingers in front of the near pile, fingers in front of the far pile."""
import sys,json,os,cv2,numpy as np
s,c,F=sys.argv[1:4]; W=f'{F}/shot_{c}'; J={k:json.load(open(f'{s}/r{c}_{k}.json')) for k in('green','white')}; n=len(J['white']); cam=np.load(f'{s}/cam{c}_0_1.npz'); R,T,up=cam['R'],cam['T']/1000,cam['up']; C=-np.einsum('nji,nj->ni',R,T)
for k in J:
    ok=[i for i in range(n) if J[k][i]]; J[k]=[J[k][min(ok,key=lambda j:abs(j-i))] for i in range(n)]
z={k:np.array([p['T'][2] for p in J[k]])/1000 for k in J}; near=min(J,key=lambda k:np.median(z[k])); far=[k for k in J if k!=near][0]
print(c,'near cube',near,'depth m',z[near].min().round(2),z[near].max().round(2),'far',z[far].min().round(2),z[far].max().round(2),'least gap',(z[far]-z[near]).min().round(3))
def hull(p,g):
    h=32.5*g; Z=np.array([[x,y,q] for x in(-h,h) for y in(-h,h) for q in(-h,h)])@np.array(p['R']).T+p['T']; m=np.zeros((1080,1920),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull((Z[:,:2]/Z[:,2:]*1066.5+[959.5,539.5]).astype(np.float32)).astype(int),255); return m,Z.mean(0)[:2]/Z.mean(0)[2]*1066.5+[959.5,539.5]
from concurrent.futures import ThreadPoolExecutor
for d in('body','nearf','farf'): os.makedirs(f'{W}/{d}',exist_ok=True)
Y=np.mgrid[:1080,:1920][0]; CC=np.load(f'{s}/gray/C{c}.npy',mmap_mode='r'); TH=float(sys.argv[4]) if len(sys.argv)>4 else 140.; ups=np.array([R[i]@up for i in range(n)])
def mound(i,k):      # outline of the heap in the picture
    a=np.cross(ups[i],[0,0,1.]); a/=np.linalg.norm(a); b=np.cross(ups[i],a); p=np.array(J[k][i]['T'])/1000-ups[i]*.034; w=np.linspace(0,2*np.pi,24); Q=np.concatenate([p+1.12*rr*(np.cos(w)[:,None]*a+np.sin(w)[:,None]*b)+1.12*ups[i]*h for rr,h in((.066,0),(.06,.02),(.045,.04),(.02,.062),(.045,-.012),(.02,-.022))]); m=np.zeros((1080,1920),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull((Q[:,:2]/Q[:,2:]*1066.5+[959.5,539.5]).astype(np.float32)).astype(int),255); return cv2.dilate(m,np.ones((7,7)))
def one(i):
    K=cv2.imread(f'{W}/clean/{i:04d}.png',-1); skin=cv2.imread(f'{s}/skin{c}/{i:04d}.png',0); q=cv2.GaussianBlur(np.asarray(CC[i]).astype(np.float32),(0,0),1.8); ra=(q[...,2]-q[...,1])/(q.sum(2)+1); hw=hull(J['white'][i],1.10)[0]>0; hg=(hull(J['green'][i],1.10)[0]>0)&~hw if near=='white' else hull(J['green'][i],1.10)[0]>0; hw&=~hg
    skin[hw]=np.where((K[...,3]>110)&(ra>.036)&((q[...,2]>TH)|(ra>.13)),255,0)[hw]; skin[hg]=np.where((K[...,3]>110)&(ra>.03),255,0)[hg] 
    skin=cv2.morphologyEx(cv2.morphologyEx(skin,cv2.MORPH_OPEN,np.ones((5,5))),cv2.MORPH_CLOSE,np.ones((9,9)))
    k,l,st,_=cv2.connectedComponentsWithStats(skin); skin[np.isin(l,[a for a in range(1,k) if st[a,4]<700])]=0
    k,l,st,_=cv2.connectedComponentsWithStats(255-skin); skin[np.isin(l,[a for a in range(1,k) if st[a,4]<500])]=255
    hn,cn=hull(J[near][i],1.05); hf,cf=hull(J[far][i],1.05); gn,gf=mound(i,near),mound(i,far); reach=lambda h:cv2.dilate(h,cv2.getStructuringElement(2,(91,91)))
    wide=cv2.dilate(skin,np.ones((3,3))); fn=np.where((gn>0)&((hn>0)|(Y>cn[1])),wide,0); ff=np.where((gf>0)&((hf>0)|(Y>cf[1]))&(cv2.dilate(hn,np.ones((9,9)))==0),wide,0)
    core=((hn|hf)>0)&(cv2.dilate(skin,np.ones((5,5)))==0); core=cv2.morphologyEx(core.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3))); gone=core|(cv2.dilate(core,np.ones((23,23)))&(K[...,3]<248)&(cv2.erode(skin,np.ones((3,3)))==0)).astype(np.uint8)
    out=skin.copy(); out[(hn|hf)>0]=0; k,l,st,_=cv2.connectedComponentsWithStats(out); low=(reach(hn)>0)&(Y>cn[1]+15); no=np.zeros_like(skin)     # pieces of the hands must not be spread over the hole, a forearm or the shirt may
    for q in range(1,k):
        w=l==q
        if (w&low).sum()>150 or st[q,4]<9000: no[w]=1
    plain=((K[...,3]>20)&(ra<.03)&(core==0)).astype(np.uint8); ring=cv2.dilate(hn|hf,np.ones((61,61)))>0; k,l,st,_=cv2.connectedComponentsWithStats(plain); w=np.unique(l[ring]); rest=np.isin(l,[a for a in w if a and st[a,4]<2500])&ring; K=K.copy(); K[rest,3]=0     # scraps of the cubes
    B=K.copy(); src=K.copy(); k,l,st,_=cv2.connectedComponentsWithStats(((K[...,3]>40)&(core==0)&(no==0)).astype(np.uint8)); src[~np.isin(l,[a for a in range(1,k) if st[a,4]>9000])]=0     # what was behind the cubes: continue shirt, arm or nothing from around them
    if gone.any():
        ys,xs=np.nonzero(gone); a,b,e,g=max(0,ys.min()-20),ys.max()+20,max(0,xs.min()-20),xs.max()+20; sub=src[a:b,e:g]; g1=gone[a:b,e:g]; g2=g1|(cv2.dilate(((no>0)|(((hn|hf)>0)&(skin>0))).astype(np.uint8)[a:b,e:g],np.ones((13,13)))>0).astype(np.uint8); small=(max(1,sub.shape[1]//2),max(1,sub.shape[0]//2)); pm=(sub[...,:3]*(sub[...,3:]/255.)).astype(np.uint8); m2=cv2.resize(g2,small,interpolation=cv2.INTER_NEAREST); m2=cv2.dilate(m2,np.ones((3,3)))
        r=cv2.resize(cv2.inpaint(cv2.resize(pm,small),m2,5,cv2.INPAINT_TELEA),(sub.shape[1],sub.shape[0])); al=cv2.resize(cv2.inpaint(cv2.resize(sub[...,3],small),m2,5,cv2.INPAINT_TELEA),(sub.shape[1],sub.shape[0]))
        al=np.clip((al.astype(np.float32)-110)*3.2,0,255); rgb=np.clip(r/np.maximum(al[...,None]/255.,.35),0,255); o=np.dstack([rgb,al]).astype(np.uint8); soft=cv2.GaussianBlur(g1.astype(np.float32),(0,0),1.2)[...,None]; B[a:b,e:g]=(K[a:b,e:g]*(1-soft)+o*soft).astype(np.uint8)
    k,l,st,ce=cv2.connectedComponentsWithStats((B[...,3]>40).astype(np.uint8))       # finger tips cut off by a cube would float: drop them
    for q in range(1,k):
        if st[q,4]<7000 and min(np.hypot(*(ce[q]-cn))/1.,np.hypot(*(ce[q]-cf)))<170 and ce[q][1]<max(cn[1],cf[1]) and ce[q][1]<(cn if np.hypot(*(ce[q]-cn))<np.hypot(*(ce[q]-cf)) else cf)[1]-8:
            m=cv2.dilate((l==q).astype(np.uint8),np.ones((9,9)))>0; B[m,3]=0; ff[m]=0; fn[m]=0
    cv2.imwrite(f'{W}/body/{i:04d}.png',B)
    for nm,m in(('nearf',fn),('farf',ff)): q=K.copy(); q[...,3]=(q[...,3]*(cv2.GaussianBlur(m,(0,0),1.3)/255.)).astype(np.uint8); cv2.imwrite(f'{W}/{nm}/{i:04d}.png',q)
cv2.setNumThreads(1)
with ThreadPoolExecutor(5) as e: list(e.map(one,range(n)))
# poses in the shot: metres, z up, floor 0, origin under the actor
fwd=R[0][2]-(R[0][2]@up)*up; fwd/=np.linalg.norm(fwd); M=np.stack([np.cross(fwd,up),fwd,up]); P={k:np.array([R[i].T@(np.array(J[k][i]['T'])/1000)+C[i] for i in range(n)]) for k in J}
ker=lambda A,sg:np.stack([np.convolve(np.pad(A[:,j],12,'edge'),(lambda q:q/q.sum())(np.exp(-np.arange(-12,13)**2/2/sg**2)),'valid') for j in range(A.shape[1])],1)
camh=1.30; o=(P[near].mean(0)+P[far].mean(0))/2; o=o-(o@up)*up+(np.median(C@up)-camh)*up
flip=np.diag([1,-1,-1.]); cams={}; out={}
for i in range(n): t=np.eye(4); t[:3,:3]=M@R[i].T@flip; t[:3,3]=M@(C[i]-o); cams[str(i+1)]=t.tolist()
for k in J:
    yaw=np.unwrap([np.arctan2(*( (M@R[i].T@np.array(J[k][i]['R']))[:2,:][::-1].sum(1))) for i in range(n)]); out[k]=dict(pos=[(M@(p-o)).tolist() for p in P[k]],yaw=ker(yaw[:,None],6)[:,0].tolist())
def foot(i,depth):     # floor point that puts a card at this distance from the camera
    cc=M@(C[i]-o); f=M@R[i][2]; h=f*[1,1,0]; h/=np.linalg.norm(h); return (np.array([cc[0],cc[1],0])+h*((depth/.97+cc[2]*f[2])/(h@f))).tolist()
D=dict(body=z[far]+.10,farf=np.maximum(z[far]-.075,z[near]+.075),nearf=z[near]-.075)
json.dump(dict(width=1920,height=1080,frames=n,f_px=1066.5,k=[0,0,0],cameras=cams,near=near,far=far,cubes=out,subjects=[dict(id=j+1,name=k,parts=[j+1],held=list(range(1,n+1)),feet=[foot(i,D[k][i]) for i in range(n)],other=[[None]*3]*n) for j,k in enumerate(('body','nearf','farf'))]),open(f'{W}/placed.json','w'))
print(c,'layers done; hands above floor m',{k:round(float(np.median([p[2] for p in out[k]['pos']])),2) for k in out},'camera pitch deg',np.degrees(np.arcsin(R[:,2]@up)).round(1)[[0,n//2,-1]])
