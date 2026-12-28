import json,sys,cv2,numpy as np
d=sys.argv[1]; s=json.load(open(d+'/solve_blender.json')); f=s['f_px']; K=np.array([[f,0,960],[0,f,540],[0,0,1.]]); dist=np.array([s['k1'],s['k2'],0,0,s['k3']])
P={k:np.array(v) for k,v in s['pts'].items()}; C={int(k):np.array(v) for k,v in s['cams'].items()}
blobs=json.load(open(d+'/blobs.json')); F=np.diag([1,-1,-1.])
def proj(M,X): x=(X-M[:3,3])@M[:3,:3]@F; return cv2.projectPoints(x[None],np.zeros(3),np.zeros(3),K,dist)[0][0,0]
e=[np.hypot(*(proj(C[p[0]],P[f'c{i:02d}'])-p[1:3])) for i,b in enumerate(blobs) if f'c{i:02d}' in P for p in b]
print('independent reprojection vs cross centres px: median %.2f p95 %.2f'%(np.median(e),np.percentile(e,95)))
fl=np.array([P[k] for k in('c15','c17','c18','c20','c21','c22','c26','c28','c36')]); m=fl.mean(0); n=np.linalg.svd(fl-m)[2][2]; n*=np.sign(n[1]); 
def ray(M,u): x=cv2.undistortPoints(np.float64([[u]]),K,dist)[0,0]; r=M[:3,:3]@np.array([x[0],-x[1],-1.]); return M[:3,3],r
def hit(M,u): o,r=ray(M,u); return o+r*((m-o)@n)/(r@n)
G=[];H=[]
for k in range(1,216):
    h=cv2.imread(f'{d}/hints/hint_{k:04d}.png',0)>0; ys,xs=np.nonzero(h); b=ys.max(); foot=(np.median(xs[ys>=b-2]),b); top=(np.median(xs[ys<=ys.min()+2]),ys.min())
    g=hit(C[k],foot); G.append(g); o,r=ray(C[k],top)
    q=r-(r@n)*n; t=((g-o)@q)/(q@q); H.append((o+r*t-m)@n)
G=np.array(G); g0=np.median(G[60:],0); height=np.median(H); S=1.75/height
y=C[108][:3,:3]@np.array([0,0,-1.]); y-=(y@n)*n; y/=np.linalg.norm(y); R=np.stack([np.cross(y,n),y,n])
print('actor height units',round(height,3),'scale',round(S,3)); 
W=(G-g0)@R.T*S*100
print('front foot on floor, cm: std',W.std(0).round(1),'p5-p95 range',(np.percentile(W,95,0)-np.percentile(W,5,0)).round(1)); print(W[::24].round(1).tolist())
print('floor crosses off plane mm',np.abs((fl-m)@n*S*1000).max().round(1))
cams={}
for k,M in C.items():
    A=np.eye(4); A[:3,:3]=R@M[:3,:3]; A[:3,3]=R@(M[:3,3]-g0)*S; cams[k]=A.tolist()
c=np.array([np.array(v)[:3,3] for v in cams.values()]); print('camera pos m start/mid/end',c[0].round(2),c[107].round(2),c[-1].round(2)); j=np.linalg.norm(np.diff(c,2,axis=0),axis=1)*1000; print('camera jitter (2nd diff) mm median %.2f max %.2f'%(np.median(j),j.max()))
json.dump(dict(f_px=f,k1=s['k1'],k2=s['k2'],k3=s['k3'],cams=cams,marks={k:(R@(v-g0)*S).tolist() for k,v in P.items()}),open(d+'/aligned.json','w'))
print('--- per cross: frames, median px, share>3px, max'); 
for i,b in enumerate(blobs):
    n_=f'c{i:02d}'
    if n_ in P:
        q=np.array([np.hypot(*(proj(C[p[0]],P[n_])-p[1:3])) for p in b]); bad=[p[0] for p,v in zip(b,q) if v>3]
        if bad: print(n_,len(b),round(np.median(q),2),'%.0f%%'%(100*len(bad)/len(b)),round(q.max(),1),'frames',bad[0],'-',bad[-1])
