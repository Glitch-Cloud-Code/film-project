"""Camera path of a handheld clip from marks.npy: key frames by bundle adjustment, all others by resection. Units: metres, scale by wall distance or a resting cube.
cam.py S F CLIP WALL_DISTANCE [first last]"""
import sys,json,os,cv2,numpy as np
S,F,c,z0=sys.argv[1:5]; z0=float(z0); O=np.load(f'{S}/marks{c}.npy'); f=1066.5; cxy=np.array([959.5,539.5]); W=f'{F}/shot_{c}'; n=len(os.listdir(W+'/hint')); lo,hi=(int(sys.argv[5]),int(sys.argv[6])) if len(sys.argv)>6 else (0,n-1)
O=O[(O[:,1]>=lo)&(O[:,1]<=hi)]; st=max(5,int(np.ceil((hi-lo)/150))); KF=np.arange(lo,hi+1,st); KF=np.unique(np.r_[KF,hi]); N=len(KF); km=np.full(n,-1); km[KF]=np.arange(N)
B=O[km[O[:,1].astype(int)]>=0]; cn=np.bincount(B[:,0].astype(int)); B=B[cn[B[:,0].astype(int)]>=3]; tid,pi=np.unique(B[:,0].astype(int),return_inverse=True); fi=km[B[:,1].astype(int)]; uv=(B[:,2:4]-cxy)/f; m=len(tid)
hat=lambda v:np.stack([np.stack([0*v[...,0],-v[...,2],v[...,1]],-1),np.stack([v[...,2],0*v[...,0],-v[...,0]],-1),np.stack([-v[...,1],v[...,0],0*v[...,0]],-1)],-2)
rot=lambda v:cv2.Rodrigues(np.asarray(v,float))[0]; log=lambda R:cv2.Rodrigues(R)[0].ravel()
def pose(R,T,X,u,it=12,sg=.004,Rp=None,Tp=None,wp=0.):       # one camera from known points, robust
    for k in range(it):
        Y=X@R.T+T; z=np.maximum(Y[:,2],.05); r=Y[:,:2]/z[:,None]-u; s=max(sg,.03*.6**k); w=1/(1+(r**2).sum(1)/s**2)**2; A=np.zeros((len(X),2,3)); A[:,0,0]=A[:,1,1]=1/z; A[:,:,2]=-Y[:,:2]/z[:,None]**2; J=np.concatenate([-A@hat(Y-T),A],2)
        H=np.einsum('n,nki,nkj->ij',w,J,J)+np.eye(6)*1e-6; g=np.einsum('n,nki,nk->i',w,J,r)
        if Rp is not None: H+=np.diag([wp]*3+[wp]*3); g+=wp*np.r_[log(R@Rp.T),T-Tp]
        d=-np.linalg.solve(H,g); R=rot(d[:3])@R; T=T+d[3:]
    return R,T
# start: everything on a wall at z0, camera by camera
R=np.zeros((N,3,3)); T=np.zeros((N,3)); X=np.full((m,3),np.nan); pt=[np.nonzero(fi==k)[0] for k in range(N)]; r0,t0=np.eye(3),np.zeros(3)
for k in range(N):
    o=pt[k]; hv=o[~np.isnan(X[pi[o],0])]
    if k and len(hv)>=6: r0,t0=pose(r0,t0,X[pi[hv]],uv[hv],Rp=r0,Tp=t0,wp=.05)
    R[k],T[k]=r0,t0; C=-r0.T@t0; nw=o[np.isnan(X[pi[o],0])]; d=np.c_[uv[nw],np.ones(len(nw))]@r0; X[pi[nw]]=C+d*np.clip((z0-C[2])/np.where(d[:,2]>.15,d[:,2],.15),.3,8)[:,None]
def res(R,T,X): Y=np.einsum('nij,nj->ni',R[fi],X[pi])+T[fi]; z=np.maximum(Y[:,2],.05); return Y[:,:2]/z[:,None]-uv,Y,z
dt=np.diff(KF)/st
def smooth(R,T,a,b):         # slow camera: second difference of place, first difference of turn change
    out=[]; C=-np.einsum('nji,nj->ni',R,T); I=np.eye(3)
    for k in range(1,N-1):
        out.append(((C[k+1]-2*C[k]+C[k-1])/a,[(k+j,cf/a*np.concatenate([-R[k+j].T@hat(T[k+j]),-R[k+j].T],1)*1.) for j,cf in((-1,1),(0,-2),(1,1))]))
        out.append(((log(R[k+1]@R[k].T)-log(R[k]@R[k-1].T))/b,[(k+j,cf/b*np.concatenate([I,0*I],1)) for j,cf in((-1,1),(0,-2),(1,1))]))
    return out
def cost(R,T,X,sg):
    r,_,z=res(R,T,X); return np.log1p((r**2).sum(1)/sg**2).sum()*sg**2+sum(np.log1p(e@e) for e,_ in smooth(R,T,sa,sb))*ws+(np.log(z/z0)**2).sum()*zp
sa,sb,ws,zp=.02*st/5,np.radians(1.)*st/5,2e-7*len(uv)/N,3e-9; lam=1e-2
def refine(R,T,X,its,lam):
    for it in range(its):
        sg=max(1.,25*.88**it)/f; r,Y,z=res(R,T,X); w=1/(1+(r**2).sum(1)/sg**2); A=np.zeros((len(uv),2,3)); A[:,0,0]=A[:,1,1]=1/z; A[:,:,2]=-Y[:,:2]/z[:,None]**2; Jc=np.concatenate([-A@hat(Y-T[fi]),A],2); Jx=A@R[fi]; lz=np.log(z/z0)*zp/z; Zc=np.concatenate([-hat(Y-T[fi])[:,2],np.tile([0,0,1.],(len(uv),1))],1); Zx=R[fi][:,2]
        H=np.zeros((N,6,6)); np.add.at(H,fi,np.einsum('n,nki,nkj->nij',w,Jc,Jc)); g=np.zeros((N,6)); np.add.at(g,fi,np.einsum('n,nki,nk->ni',w,Jc,r)+lz[:,None]*Zc); Hx=np.zeros((m,3,3)); np.add.at(Hx,pi,np.einsum('n,nki,nkj->nij',w,Jx,Jx)+(zp/z**2)[:,None,None]*Zx[:,:,None]*Zx[:,None]); gx=np.zeros((m,3)); np.add.at(gx,pi,np.einsum('n,nki,nk->ni',w,Jx,r)+lz[:,None]*Zx); Wm=np.einsum('n,nki,nkj->nij',w,Jc,Jx)
        Hx+=np.eye(3)*1e-9+np.einsum('nii->ni',Hx)[:,:,None]*np.eye(3)*lam; Hi=np.linalg.inv(Hx); WH=Wm@Hi[pi]; y=g.copy(); np.add.at(y,fi,-np.einsum('nij,nj->ni',WH,gx[pi])); M=np.zeros((N,N,6,6)); od=np.argsort(pi,kind='stable'); s0=np.searchsorted(pi[od],np.arange(m+1))
        for k in range(m): o=od[s0[k]:s0[k+1]]; M[np.ix_(fi[o],fi[o])]-=np.einsum('aij,bkj->abik',WH[o],Wm[o])
        M=M.transpose(0,2,1,3).reshape(6*N,6*N); y=y.ravel()
        for k in range(N): M[6*k:6*k+6,6*k:6*k+6]+=H[k]+np.diag(np.diag(H[k])*lam+1e-9)
        for e,Bk in smooth(R,T,sa,sb):
            rw=ws/(1+e@e)
            for a,Ba in Bk:
                y[6*a:6*a+6]+=rw*(Ba.T@e)
                for b,Bb in Bk: M[6*a:6*a+6,6*b:6*b+6]+=rw*(Ba.T@Bb)
        dc=-np.linalg.solve(M,y).reshape(N,6); bx=gx.copy(); np.add.at(bx,pi,np.einsum('nji,nj->ni',Wm,dc[fi])); dx=-np.einsum('nij,nj->ni',Hi,bx); R1=np.array([rot(d[:3])@q for d,q in zip(dc,R)]); T1=T+dc[:,3:]; X1=X+dx; c0,c1=cost(R,T,X,sg),cost(R1,T1,X1,sg)
        if c1<c0: R,T,X=R1,T1,X1; lam=max(lam/3,1e-7)
        else: lam=min(lam*5,1e3)
        if sg*f<=1.01 and (lam>=1e3 or 0<c0-c1<1e-4*c0): break
    return R,T,X,it
R,T,X,it=refine(R,T,X,60,lam); r=np.linalg.norm(res(R,T,X)[0],axis=1)*f
# every other frame
full=dict(zip(tid,X)); RA=np.tile(np.eye(3),(n,1,1)); TA=np.zeros((n,3)); er=np.full(n,np.nan); good=np.zeros(n,int); by=[[] for _ in range(n)]
for a,i,x,y in O:
    if int(a) in full: by[int(i)].append((full[int(a)],((x,y)-cxy)/f))
for i in range(lo,hi+1):
    k=min(N-1,np.searchsorted(KF,i)); k0=max(0,k-1) if KF[k]>i else k; q=0 if k==k0 else (i-KF[k0])/(KF[k]-KF[k0]); Ra=rot(log(R[k]@R[k0].T)*q)@R[k0]; Ca=-(1-q)*R[k0].T@T[k0]-q*R[k].T@T[k]; Ta=-Ra@Ca
    if len(by[i])>=8: P=np.array([p for p,_ in by[i]]); U=np.array([u for _,u in by[i]]); Ra,Ta=pose(Ra,Ta,P,U,10,1.5/f,Ra,Ta,.02); Y=P@Ra.T+Ta; e=np.linalg.norm(Y[:,:2]/Y[:,2:]-U,axis=1)*f; er[i]=np.median(e); good[i]=(e<3).sum()
    RA[i],TA[i]=Ra,Ta
RA[:lo],TA[:lo]=RA[lo],TA[lo]; RA[hi+1:],TA[hi+1:]=RA[hi],TA[hi]; C=-np.einsum('nji,nj->ni',RA,TA); J=np.linalg.norm(np.diff(C,2,axis=0),axis=1)*1000
np.savez(f'{S}/hcam{c}.npz',R=RA,T=TA,X=X,err=er,good=good)
print(c,'keys',N,'marks',m,'steps',it,'key error %.2f px'%np.median(r),'good %.2f'%(r<3).mean(),'| frames: median %.2f worst %.2f'%(np.nanmedian(er),np.nanmax(er)),'fewest good marks',good[lo:hi+1].min(),'at',int(good[lo:hi+1].argmin()+lo),'| way %.2f m'%np.linalg.norm(np.diff(C,axis=0),axis=1).sum(),'span',np.ptp(C,axis=0).round(2),'shake mm/frame2 median %.2f p99 %.1f'%(np.median(J),np.percentile(J,99)),'mark distance m',np.percentile(np.linalg.norm(X-C.mean(0),axis=1),[5,50,95]).round(2),flush=True)
