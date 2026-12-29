"""Follow marks on everything but the actor through a handheld clip."""
import sys,json,os,cv2,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; W=f'{F}/shot_{c}'; n=len(os.listdir(W+'/plate')); cv2.setNumThreads(2); cl=lambda:cv2.createCLAHE(6,(12,8)); cu=None
if os.path.exists(W+'/cubes.json'): cu=[q['track'] for q in json.load(open(W+'/cubes.json'))['cubes']]
def prep(i):
    f=cv2.imread(f'{W}/plate/plate_{i+1:04d}.png'); m=(cv2.imread(f'{W}/hint/hint_{i+1:04d}.png',0)>90).astype(np.uint8); ok=1-cv2.dilate(cv2.resize(m,(480,270),interpolation=cv2.INTER_AREA),np.ones((13,13)))
    ok=cv2.resize(ok,(1920,1080),interpolation=cv2.INTER_NEAREST); ok[:14]=ok[-14:]=0; ok[:,:14]=ok[:,-14:]=0
    for t in cu or []:
        e=t[i] if i<len(t) else None
        if e: p=np.array(e['T']); cv2.circle(ok,tuple(int(v) for v in 1066.5*p[:2]/p[2]+[959.5,539.5]),int(1066.5*80/p[2]),0,-1)
    return cl().apply(cv2.GaussianBlur(f[...,1],(0,0),1.2)),ok
lk=dict(winSize=(31,31),maxLevel=5,criteria=(3,30,.01)); obs=[]; cur=np.zeros((0,2),np.float32); ids=np.zeros(0,int); nxt=0; last=None
def spots(g,ok,cur):
    out=[]; have=np.zeros((8,14),int)
    for x,y in cur: have[min(7,int(y)//135),min(13,int(x)//138)]+=1
    for a in range(8):
        for b in range(14):
            if have[a,b]<2:
                q=cv2.goodFeaturesToTrack(g[a*135:a*135+135,b*138:b*138+138],3-have[a,b],.04,25,mask=ok[a*135:a*135+135,b*138:b*138+138],blockSize=9)
                if q is not None: out+=[(x+b*138,y+a*135) for x,y in q[:,0]]
    return np.float32(out).reshape(-1,2)
with ThreadPoolExecutor(3) as e:
    todo=[e.submit(prep,i) for i in range(min(n,12))]
    for i in range(n):
        g,ok=todo[i].result(); todo[i]=None
        if i+12<n: todo.append(e.submit(prep,i+12))
        if last is not None and len(cur):
            q,a,_=cv2.calcOpticalFlowPyrLK(last,g,cur[:,None],None,**lk); b,d,_=cv2.calcOpticalFlowPyrLK(g,last,q,None,**lk); q=q[:,0]; k=(a[:,0]>0)&(d[:,0]>0)&(np.linalg.norm(b[:,0]-cur,axis=1)<.7)&(q[:,0]>14)&(q[:,0]<1905)&(q[:,1]>14)&(q[:,1]<1065); k[k]=ok[q[k,1].astype(int),q[k,0].astype(int)]>0; cur,ids=q[k],ids[k]
        if i%3==0 or len(cur)<60:
            p=spots(g,ok,cur); cur=np.concatenate([cur,p]); ids=np.r_[ids,np.arange(nxt,nxt+len(p))]; nxt+=len(p)
        obs+=[(k,i,x,y) for k,(x,y) in zip(ids,cur)]; last=g
O=np.array(obs); ln=np.bincount(O[:,0].astype(int)); O=O[ln[O[:,0].astype(int)]>=12]; u,p=np.unique(O[:,0],return_inverse=True); O[:,0]=p; np.save(f'{S}/marks{c}.npy',O); cnt=np.bincount(O[:,1].astype(int),minlength=n); print(c,'marks',len(u),'median life',np.median(np.bincount(p)),'per frame min',cnt.min(),'median',np.median(cnt),'poor',np.nonzero(cnt<15)[0][:10],flush=True)
