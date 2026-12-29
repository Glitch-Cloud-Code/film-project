"""Follow marks and folds of the green cloth, away from the actor."""
import sys,json,cv2,numpy as np
s,c=sys.argv[1:3]; cv2.setNumThreads(3); C=np.load(f'{s}/gray/C{c}.npy',mmap_mode='r'); n,h,w=C.shape[:3]; clahe=cv2.createCLAHE(6,(12,8))
J=[json.load(open(f'{s}/r{c}_{k}.json')) for k in('green','white')]
def prep(i):
    f=np.asarray(C[i]).astype(np.int16); b,g,r=f[...,0],f[...,1],f[...,2]; green=((g-np.maximum(r,b))>18).astype(np.uint8); solid=cv2.morphologyEx(1-green,cv2.MORPH_OPEN,np.ones((9,9)))
    k,l,st,_=cv2.connectedComponentsWithStats(solid); big=np.isin(l,[a for a in range(1,k) if st[a,4]>2500]).astype(np.uint8); ok=1-cv2.dilate(big,np.ones((41,41))); 
    for q in J:
        p=q[i] or q[min((j for j in range(n) if q[j]),key=lambda j:abs(j-i))]; cv2.circle(ok,(int(1066.5*p['T'][0]/p['T'][2]+959.5),int(1066.5*p['T'][1]/p['T'][2]+539.5)),int(1066.5*85/p['T'][2]),0,-1)
    ok[:12]=ok[-12:]=0; ok[:,:12]=ok[:,-12:]=0
    return clahe.apply(cv2.GaussianBlur(f[...,1].astype(np.uint8),(0,0),1.2)),ok
lk=dict(winSize=(31,31),maxLevel=4,criteria=(3,40,.01)); P=[prep(i) for i in range(n)]
def go(i,j,p):
    q,a,_=cv2.calcOpticalFlowPyrLK(P[i][0],P[j][0],p[:,None],None,**lk); b,d,_=cv2.calcOpticalFlowPyrLK(P[j][0],P[i][0],q,None,**lk); q=q[:,0]; ok=(a[:,0]>0)&(d[:,0]>0)&(np.linalg.norm(b[:,0]-p,axis=1)<.7)&(q[:,0]>12)&(q[:,0]<w-12)&(q[:,1]>12)&(q[:,1]<h-12)
    ok[ok]=P[j][1][q[ok,1].astype(int),q[ok,0].astype(int)]>0; return q,ok
L=[]
for i in range(0,n,6):        # start points in every sixth frame, follow both ways
    p=[]
    for y in range(0,h,180):
        for x in range(0,w,192):
            q=cv2.goodFeaturesToTrack(P[i][0][y:y+180,x:x+192],3,.05,25,mask=P[i][1][y:y+180,x:x+192],blockSize=9)
            if q is not None: p+=[(a+x,b+y) for a,b in q[:,0]]
    if not p: continue
    base=len(L); L+=[[(i,*map(float,a))] for a in p]
    for d in(1,-1):
        cur=np.float32(p); ids=np.arange(len(p)); j=i
        while 0<=j+d<n and len(ids):
            q,ok=go(j,j+d,cur); cur,ids=q[ok],ids[ok]; j+=d
            for k,a in zip(ids,cur): L[base+k].append((j,*map(float,a)))
L=[sorted(a) for a in L if len(a)>=10]; L.sort(key=len,reverse=True); keep=[]; used=[np.zeros((h//12+1,w//12+1),bool) for _ in range(n)]
for a in L:           # the same mark found twice counts once
    hit=np.mean([used[i][int(y)//12,int(x)//12] for i,x,y in a])
    if hit>.3: continue
    keep.append(a)
    for i,x,y in a: used[i][int(y)//12,int(x)//12]=True
L=keep; cnt=np.bincount([o[0] for t in L for o in t],minlength=n); np.save(f'{s}/feat{c}.npy',np.array([(k,*o) for k,t in enumerate(L) for o in t])); print(c,'tracks',len(L),'median length',np.median([len(t) for t in L]),'per frame min',cnt.min(),'median',np.median(cnt),'low',np.nonzero(cnt<40)[0][:30])
