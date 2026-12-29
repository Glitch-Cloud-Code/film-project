"""Contact sheet of footage with the followed cubes drawn in.  sheet.py S F CLIP frames(from 1, a-b:step or list) x0 y0 x1 y1 width cols"""
import sys,json,os,cv2,numpy as np
S,F,c,fr,x0,y0,x1,y1,w,cols=sys.argv[1:11]; x0,y0,x1,y1,w,cols=map(int,(x0,y0,x1,y1,w,cols)); L=[]
for a in fr.split(','):
    if '-' in a: r,s=(a.split(':')+['1'])[:2]; p,q=map(int,r.split('-')); L+=range(p,q+1,int(s))
    else: L.append(int(a))
Q=json.load(open(f'{F}/shot_{c}/cubes.json'))['cubes'] if os.path.exists(f'{F}/shot_{c}/cubes.json') else []; o=[]; h=32.5; E=[(a,b) for a in range(8) for b in range(8) if a<b and bin(a^b).count('1')==1]
for f in L:
    x=cv2.imread(f'{F}/shot_{c}/plate/plate_{f:04d}.png')
    for g in range(x0//100*100,x1,100): cv2.line(x,(g,y0),(g,y1),(255,255,255),1); cv2.putText(x,str(g),(g+2,y1-6),0,.7*(x1-x0)/w/2+.2,(255,255,255),2)
    for g in range(y0//100*100,y1,100): cv2.line(x,(x0,g),(x1,g),(255,255,255),1); cv2.putText(x,str(g),(x0+2,g-3),0,.7*(x1-x0)/w/2+.2,(255,255,255),2)
    for k,q in enumerate(Q):
        e=q['track'][f-1]
        if e and e.get('R'):
            Z=np.array([[a,b,d] for a in(-h,h) for b in(-h,h) for d in(-h,h)])@np.array(e['R']).T+e['T']; p=Z[:,:2]/Z[:,2:]*1066.5+[959.5,539.5]
            for a,b in E: cv2.line(x,tuple(p[a].astype(int)),tuple(p[b].astype(int)),[(0,0,255),(255,0,255)][k] if e['kind']=='auto' else (0,255,255),2)
    z=x[y0:y1,x0:x1]; z=cv2.resize(z,(w,round(w*(y1-y0)/(x1-x0))),interpolation=cv2.INTER_AREA); cv2.putText(z,str(f),(4,28),0,.9,(0,0,255),3); o.append(z)
o+=[np.zeros_like(o[0])]*(-len(o)%cols); cv2.imwrite(S+'/t/b.jpg',np.vstack([np.hstack(o[k:k+cols]) for k in range(0,len(o),cols)]))
