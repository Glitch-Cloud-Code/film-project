import sys,json,cv2,numpy as np
s=sys.argv[1]; C=np.load(s+'/gray/C3.npy',mmap_mode='r'); J={k:json.load(open(f'{s}/r3_{k}.json')) for k in('green','white')}; h=32.5; Z=np.array([[x,y,z] for x in(-h,h) for y in(-h,h) for z in(-h,h)]); E=[(a,b) for a in range(8) for b in range(a) if bin(a^b).count('1')==1]; o=[]
for q in sys.argv[3].split(','):
    i,k=int(q[:-1]),{'g':'green','w':'white'}[q[-1]]; T=np.array(J[k][i]['T']); R=np.array(J[k][i]['R']); X=Z@R.T+T; u=T[:2]/T[2]*1066.5+[959.5,539.5]; x,y=int(np.clip(u[0]-75,0,1770)),int(np.clip(u[1]-60,0,960)); a=cv2.resize(C[i][y:y+120,x:x+150],None,fx=2.4,fy=2.4,interpolation=cv2.INTER_CUBIC); P=((X[:,:2]/X[:,2:]*1066.5+[959.5,539.5]-[x,y]+.5)*2.4)
    vis={v for d in range(3) for sg in(0,1) for v in [(d,sg)] if (R[:,d]*(1 if sg else -1))@(T+R[:,d]*(h if sg else -h))<0}
    for m,l in E:
        F=[(d,(m>>(2-d))&1) for d in range(3) if ((m^l)>>(2-d))&1==0]
        if any(v in vis for v in F): cv2.line(a,tuple(P[m].astype(int)),tuple(P[l].astype(int)),(255,0,255) if k=='green' else (0,0,255),1,cv2.LINE_AA)
    cv2.putText(a,f'{i} {J[k][i]["src"]}',(5,18),0,.5,(255,255,255),1,cv2.LINE_AA); o.append(a)
while len(o)%6: o.append(o[0]*0)
cv2.imwrite(sys.argv[2],np.vstack([np.hstack(o[k:k+6]) for k in range(0,len(o),6)]))
