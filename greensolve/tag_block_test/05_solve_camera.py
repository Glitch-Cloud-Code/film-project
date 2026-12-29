"""Camera path from the cloth, started from the cubes as if they stood still."""
import sys,json,cv2,numpy as np
s,c=sys.argv[1:3]; f0=1066.5; cx,cy=959.5,539.5; O=np.load(f'{s}/feat{c}.npy'); n=np.load(f'{s}/gray/F{c}.npy',mmap_mode='r').shape[0]
rot=lambda v:cv2.Rodrigues(np.asarray(v,float))[0]; log=lambda R:cv2.Rodrigues(R)[0].ravel()
J={k:json.load(open(f'{s}/r{c}_{k}.json')) for k in('green','white')}
def hat(v):
    z=np.zeros(v.shape[:-1]+(3,3)); z[...,0,1]=-v[...,2]; z[...,0,2]=v[...,1]; z[...,1,0]=v[...,2]; z[...,1,2]=-v[...,0]; z[...,2,0]=-v[...,1]; z[...,2,1]=v[...,0]; return z
# start: world = frame of the white cube (steady hand); x_cam = R x + T
R=np.zeros((n,3,3));T=np.zeros((n,3)); ok=[i for i in range(n) if J['white'][i] and J['white'][i]['q']>.6]
for i in range(n): p=J['white'][min(ok,key=lambda j:abs(j-i))]; R[i]=np.array(p['R']); T[i]=p['T']
def sm(R,T,r):
    R2=R.copy();T2=T.copy(); C=-np.einsum('nji,nj->ni',R,T)
    for i in range(n):
        a,b=max(0,i-r),min(n,i+r+1); U,_,V=np.linalg.svd(R[a:b].mean(0)); R2[i]=U@V; T2[i]=-R2[i]@C[a:b].mean(0)
    return R2,T2
R,T=sm(R,T,4)
fi=O[:,1].astype(int); pi=O[:,0].astype(int); uv=O[:,2:4].copy(); m=pi.max()+1; ro=float(sys.argv[3]); f=f0*float(sys.argv[4]); tagn=sys.argv[5]
vel=np.zeros_like(uv)       # rolling shutter: move every mark to where it was at the middle row's time
for k in range(m):
    o=np.nonzero(pi==k)[0]; vel[o]=np.gradient(cv2.GaussianBlur(uv[o],(1,5),0).reshape(-1,2),axis=0)
uv-=vel*ro*((uv[:,1:]/1080)-.5)
def tri(R,T):
    X=np.zeros((m,3)); d=np.c_[(uv-[cx,cy])/f,np.ones(len(uv))]; d=np.einsum('nji,nj->ni',R[fi],d); d/=np.linalg.norm(d,axis=1)[:,None]; C=-np.einsum('nji,nj->ni',R,T)[fi]; P=np.eye(3)-d[:,:,None]*d[:,None]
    A=np.zeros((m,3,3)); b=np.zeros((m,3)); np.add.at(A,pi,P); np.add.at(b,pi,np.einsum('nij,nj->ni',P,C)); mid=np.zeros((m,3)); k=np.bincount(pi,minlength=m)[:,None]; np.add.at(mid,pi,C+d*2000); mid/=k
    e=1e-4*k[:,:,None]; return np.linalg.solve(A+e*np.eye(3),(b+e[:,:,0]*mid)[...,None])[...,0]
X=np.zeros((m,3))
for k in range(m):       # start on a wall behind the actor
    o=np.nonzero(pi==k)[0]; o=o[len(o)//2]; d=np.r_[(uv[o]-[cx,cy])/f,1]*2200; X[k]=R[fi[o]].T@(d-T[fi[o]])
def res(R,T,X,f):
    Y=np.einsum('nij,nj->ni',R[fi],X[pi])+T[fi]; z=np.maximum(Y[:,2],50); return f*Y[:,:2]/z[:,None]+[cx,cy]-uv,Y,z
PC=[np.zeros((n,3))]+[np.array([J[u][i]['T'] if J[u][i] and J[u][i]['q']>.55 else [np.nan]*3 for i in range(n)]) for u in J]
def links(R,T):
    """Slow things: second difference of the camera and its turn, first difference of the cubes in the room."""
    L=[]; Wd=[np.einsum('nji,nj->ni',R,p-T) for p in PC]; Bm=[np.einsum('nji,njk->nik',R,np.concatenate([hat(p-T),-np.broadcast_to(np.eye(3),(n,3,3))],2)) for p in PC]
    for k in range(1,n-1):
        L.append((Wd[0][k+1]-2*Wd[0][k]+Wd[0][k-1],[(k+j,cf*Bm[0][k+j]) for j,cf in((-1,1),(0,-2),(1,1))],4.))
        I=np.concatenate([np.eye(3),np.zeros((3,3))],1); L.append((log(R[k+1]@R[k].T)-log(R[k]@R[k-1].T),[(k+j,cf*I) for j,cf in((-1,1),(0,-2),(1,1))],np.radians(.35)))
    for q in(1,2):
        for k in range(1,n-1):
            e=Wd[q][k+1]-2*Wd[q][k]+Wd[q][k-1]
            if np.isfinite(e).all(): L.append((e,[(k+j,cf*Bm[q][k+j]) for j,cf in((-1,1),(0,-2),(1,1))],2.5))
    return L
wp=.6; z0=2200.
def cost(R,T,X,f,sg):
    r,_,z=res(R,T,X,f); return np.log1p((r**2).sum(1)/sg**2).sum()*sg**2+sum(4*np.log1p(e@e/sd**2/4) for e,_,sd in links(R,T))*wp+(np.log1p(((X@PL[0]-PL[1])/sq)**2)).sum()*zq
zp=.03;zq=.5;sq=150.;PL=[np.array([0,0,1.]),0.]
lam=1e-2
for it in range(70):
    w=np.ones(m)
    for _ in range(8): ce=(w[:,None]*X).sum(0)/w.sum(); nn=np.linalg.eigh(((X-ce)*w[:,None]).T@(X-ce))[1][:,0]; w=1/(1+((X-ce)@nn/sq)**2)
    PL[0],PL[1]=nn,ce@nn
    sg=max(1.,30*.92**it); r,Y,z=res(R,T,X,f); w=1/(1+(r**2).sum(1)/sg**2)
    A=np.zeros((len(uv),2,3)); A[:,0,0]=A[:,1,1]=f/z; A[:,0,2]=-f*Y[:,0]/z**2; A[:,1,2]=-f*Y[:,1]/z**2
    Jc=np.concatenate([-A@hat(Y-T[fi]),A],2); Jx=A@R[fi]
    lz=np.log(z/z0)*zp/z; Zc=np.concatenate([-hat(Y-T[fi])[:,2],np.tile([0,0,1.],(len(uv),1))],1); Zx=R[fi][:,2]
    H=np.zeros((n,6,6)); np.add.at(H,fi,np.einsum('n,nki,nkj->nij',w,Jc,Jc)); g=np.zeros((n,6)); np.add.at(g,fi,np.einsum('n,nki,nk->ni',w,Jc,r)); Hx=np.zeros((m,3,3)); np.add.at(Hx,pi,np.einsum('n,nki,nkj->nij',w,Jx,Jx)); gx=np.zeros((m,3)); np.add.at(gx,pi,np.einsum('n,nki,nk->ni',w,Jx,r)); Wm=np.einsum('n,nki,nkj->nij',w,Jc,Jx)
    np.add.at(gx,pi,lz[:,None]*Zx); np.add.at(Hx,pi,(zp/z**2)[:,None,None]*Zx[:,:,None]*Zx[:,None]); np.add.at(g,fi,lz[:,None]*Zc)
    e=X@PL[0]-PL[1]; pw=zq/sq**2/(1+(e/sq)**2); gx+=(pw*e)[:,None]*PL[0]; Hx+=pw[:,None,None]*np.outer(PL[0],PL[0])
    Hx+=np.eye(3)*1e-7+np.einsum('nii->ni',Hx)[:,:,None]*np.eye(3)*lam; Hi=np.linalg.inv(Hx); M=np.zeros((6*n,6*n)); y=g.copy()
    order=np.argsort(pi,kind='stable'); st=np.searchsorted(pi[order],np.arange(m+1)); WH=np.einsum('nij,njk->nik',Wm,Hi[pi]); np.add.at(y,fi,-np.einsum('nij,nj->ni',WH,gx[pi])); M4=np.zeros((n,n,6,6))
    for k in range(m):
        o=order[st[k]:st[k+1]]; M4[np.ix_(fi[o],fi[o])]-=np.einsum('aij,bkj->abik',WH[o],Wm[o])
    M=M4.transpose(0,2,1,3).reshape(6*n,6*n)
    for i in range(n): M[6*i:6*i+6,6*i:6*i+6]+=H[i]+np.diag(np.diag(H[i])*lam+1e-6)
    y=y.ravel()
    for e,B,sd in links(R,T):
        rw=wp/sd**2/(1+e@e/sd**2/4)
        for a,Ba in B:
            y[6*a:6*a+6]+=rw*(Ba.T@e)
            for b,Bb in B: M[6*a:6*a+6,6*b:6*b+6]+=rw*(Ba.T@Bb)
    dc=-np.linalg.solve(M,y).reshape(n,6); bx=gx.copy(); np.add.at(bx,pi,np.einsum('nji,nj->ni',Wm,dc[fi])); dx=-np.einsum('nij,nj->ni',Hi,bx)
    R1=np.array([rot(d[:3])@q for d,q in zip(dc,R)]); T1=T+dc[:,3:]; X1=X+dx; c0,c1=cost(R,T,X,f,sg),cost(R1,T1,X1,f,sg)
    if c1<c0: R,T,X=R1,T1,X1; lam=max(lam/3,1e-6)
    else: lam=min(lam*5,1e3)
    if it>45 and (lam>=1e3 or 0<c0-c1<1e-4*c0): break
r=np.linalg.norm(res(R,T,X,f)[0],axis=1); inl=r<2.5; C=-np.einsum('nji,nj->ni',R,T)
print(c,'shutter',ro,'lens',round(f/f0,2),'steps',it,'median error %.2f px'%np.median(r),'good',round(inl.mean(),2),'good per frame min',np.bincount(fi[inl],minlength=n).min(),'low frames',np.nonzero(np.bincount(fi[inl],minlength=n)<15)[0].tolist())
k=1.
T*=k; C*=k; X*=k; up=np.linalg.svd(R[:,0,:])[2][2]; up*=np.sign(-(R[:,1,:]@up).mean()); print(c,'horizon: camera roll max %.2f deg'%np.degrees(np.abs(np.arcsin(R[:,0,:]@up))).max(),'camera way m',round(float(np.linalg.norm(np.diff(C,axis=0),axis=1).sum()/1000),2),'turn deg',round(float(np.degrees(np.linalg.norm(log(R[-1]@R[0].T)))),1),'cloth flat to mm (median)',round(float(np.median(np.abs(X@PL[0]-PL[1])))) if k else 0,'cloth distance m',round(float(np.median(np.linalg.norm(X-C.mean(0),axis=1))/1000),2))
for u in J: Q=np.array([R[i].T@np.array(p['T'])+C[i] for i,p in enumerate(J[u]) if p]); print(c,u,'spread in room mm',Q.std(0).round(0),'height above camera',round(float(np.median((Q-C.mean(0))@up))))
np.savez(f'{s}/cam{c}{tagn}.npz',R=R,T=T,X=X,up=up,f=f*2)
