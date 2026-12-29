import sys,json,numpy as np
s=sys.argv[1]; C=np.load(s+'/gray/C3.npy',mmap_mode='r'); T=sorted(sum([json.load(open(f'{s}/tb3_{k}.json')) for k in range(8)],[])+sum([json.load(open(f'{s}/tags3_{k}.json')) for k in range(6)],[]),key=lambda t:t[0]); v=[]
for q in T:
    co=np.array(q[3])/2; m=co.mean(0); p=[C[q[0]][int(y)-1:int(y)+2,int(x)-1:int(x)+2].reshape(-1,3).mean(0) for x,y in np.concatenate([m+(co-m)*k for k in(1.1,1.12)]) if 2<x<1917 and 2<y<1077]; b,g,r=np.median(p,0); q[5]=float((g-b)/g); q[2]='green' if q[5]>.16 else 'white'; v.append(q[5])
print('ratio histogram',np.histogram(v,np.arange(-.2,1.01,.08))); json.dump(T,open(s+'/tags3.json','w'))
for n in('white','green'):
    f=sorted({t[0] for t in T if t[2]==n}); print(n,len(f),'per 25',[sum(a<=x<a+25 for x in f) for a in range(0,557,25)],'x range',[int(z) for z in np.percentile([np.mean(t[3],0)[0] for t in T if t[2]==n],[1,50,99])])
t=open(s+'/follow3.py').read()
def r(a,b):
    global t; assert t.count(a)==1,(t.count(a),a); t=t.replace(a,b)
r("for i0,tag,_,co,_,_ in","for i0,tag,kind,co,_,_ in"); i=t.index("    co=np.array(co); m=co.mean(0)"); j=t.index("    ok,rv,tv",i); t=t[:i]+"    if kind!=name: continue\n    co=np.array(co)\n"+t[j:]
r("def add(i,q):","""def color(i,q):       # the cube of the other colour carries the same tags
    r=[]
    for P,nn in zip(FP,FN):
        X=P[::9]@q[0].T+q[1]; m=X.mean(0)
        if -(q[0]@nn)@m/np.linalg.norm(m)<.25: continue
        uv=(X[:,:2]/X[:,2:]*f+[cx,cy])/2; uv=uv[(uv[:,0]>1)&(uv[:,0]<1918)&(uv[:,1]>1)&(uv[:,1]<1078)].astype(int); r.append(C[i][uv[:,1],uv[:,0]].astype(float))
    if not r: return True
    r=np.concatenate(r); k=np.median((r[:,1]-r[:,0])/(r[:,1]+8)); return k>.12 if name=='green' else k<.16
def add(i,q):""")
r("if q[2]<.38: return False","if q[2]<.38 or not color(i,q): return False"); open(s+'/follow3.py','w').write(t)
