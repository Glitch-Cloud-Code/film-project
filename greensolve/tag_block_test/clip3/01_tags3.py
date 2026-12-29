import sys,json,cv2,numpy as np
sys.path[:0]=['X:/film-project/greensolve/scripts','X:/film-project/greensolve/solver']
import make_tag_block as t; from detection import MarkerDetector
s,k,m=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); cv2.setNumThreads(1); F=np.load(s+'/gray/F3.npy',mmap_mode='r'); C=np.load(s+'/gray/C3.npy',mmap_mode='r'); L=json.load(open(t.LAYOUT))['corners_mm']; D=MarkerDetector(); out=[]
K=np.array([[2133,0,1919.5],[0,2133,1079.5],[0,0,1.]])
for i in range(k,len(F),m):
    im=np.asarray(F[i][300:2160,1200:3000]); big=cv2.resize(im,None,fx=1.6,fy=1.6,interpolation=cv2.INTER_CUBIC)
    for d in D.detect(big):
        if str(d.tag_id) not in L: continue
        c=(np.array(d.corners).reshape(4,2)+.5)/1.6-.5+[1200,300]; ok,r,T=cv2.solvePnP(np.array(L[str(d.tag_id)],float),c,K,None,flags=cv2.SOLVEPNP_IPPE if False else cv2.SOLVEPNP_ITERATIVE)
        x,y=(c.mean(0)/2).astype(int); p=C[i][max(y-14,0):y+15,max(x-14,0):x+15].reshape(-1,3).astype(float); sat=np.median(p.max(1)-p.min(1)); out.append([i,int(d.tag_id),'green' if sat>50 else 'white',c.tolist(),T.ravel().tolist(),float(sat)])
json.dump(out,open(f'{s}/tags3_{k}.json','w'))
