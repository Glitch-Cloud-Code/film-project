import sys,json,cv2,numpy as np
s=sys.argv[1]; J=lambda k:json.load(open(f'{s}/{k}.json')); w3,w6,g6=J('w3'),J('w6'),J('g6'); n=143; f=1066.5
fill=lambda P:[P[min((j for j in range(n) if P[j]),key=lambda j:abs(j-i))] for i in range(n)]
w3,w6,g6=map(fill,(w3,w6,g6)); rot=lambda v:cv2.Rodrigues(np.asarray(v,float))[0]; log=lambda R:cv2.Rodrigues(R)[0].ravel()
W=[]
for i in range(n):       # white: run 3 in the middle, run 6 elsewhere, 6 frames of blending
    k=float(np.clip(min((i-36)/6,(84-i)/6),0,1)); a,b=w6[i],w3[i]; Ra,Rb=np.array(a['R']),np.array(b['R']); W.append(dict(R=(rot(log(Rb@Ra.T)*k)@Ra).tolist(),T=((1-k)*np.array(a['T'])+k*np.array(b['T'])).tolist(),q=max(a['q'],b['q'])))
print('white: runs differ mm',[(i,round(float(np.linalg.norm(np.array(w3[i]['T'])-w6[i]['T'])))) for i in range(0,n,9)])
SE={3:[(619.3,518.3),(705.3,537.7),(680.3,627.7),(594.3,608.3)],12:[(593.3,536),(676,548.3),(661,635.6),(578.3,623.3)],24:[(603.3,532.7),(679.7,548.3),(663,620),(588.3,611)],40:[(650.7,605),(725,621),(713.3,685),(634.3,686.7)],54:[(664.3,669.3),(745,681.7),(733,753),(652.3,740.6)],68:[(700,680.7),(772.3,688.3),(759,762.6),(686.7,755)]}
h=32.5; q3=np.array([[-h,h,h],[h,h,h],[h,-h,h],[-h,-h,h]]); K=np.array([[f,0,959.5],[0,f,539.5],[0,0,1.]]); nrm={}; cen={}
for i,qd in SE.items():      # front side marked by hand; its left neighbour is seen, so it faces a little to the right
    ok,rv,tv,e=cv2.solvePnPGeneric(q3-[0,0,h],np.array(qd),K,None,flags=cv2.SOLVEPNP_IPPE); c=[]
    for r,t in zip(rv,tv): R=rot(r); t=t.ravel(); d=R[:,2]; left=R[:,0]@(t/np.linalg.norm(t)); c.append((left,d,t))
    left,d,t=max(c,key=lambda p:p[0]); d=-d if d@t>0 else d; nrm[i]=d; cen[i]=t-d*h
ks=sorted(nrm); g=np.array([p['T'] for p in g6]); wT=np.array([p['T'] for p in W]); off=np.full((n,3),np.nan)
FN=np.array([0,-1,0.])      # outward direction of side 102 on the cube
for i in range(n):
    if i>=78: off[i]=g[i]-wT[i]
    elif 8<=i<=62:
        fc=np.array(g6[i]['R'])@(FN*h)+g[i]; d=np.array([np.interp(i,ks,[nrm[k][j] for k in ks]) for j in range(3)]); d/=np.linalg.norm(d); off[i]=fc-d*h-wT[i]
for i in(3,68): off[i]=cen[i]-wT[i]
good=np.nonzero(np.isfinite(off[:,0]))[0]; print('marks against track mm',{i:round(float(np.linalg.norm(cen[i]-wT[i]-off[i]))) for i in(12,24,40,54)})
off=np.stack([np.interp(np.arange(n),good,off[good,j]) for j in range(3)],1); ker=np.exp(-np.arange(-6,7)**2/2/2.**2); ker/=ker.sum(); off=np.stack([np.convolve(np.pad(off[:,j],6,'edge'),ker,'valid') for j in range(3)],1)
G=[dict(R=g6[i]['R'] if 8<=i<=62 or i>=78 else g6[8 if i<8 else (62 if i<70 else 78)]['R'],T=(wT[i]+off[i]).tolist(),q=.8) for i in range(n)]
json.dump(W,open(s+'/r9_white.json','w')); json.dump(G,open(s+'/r9_green.json','w'))
