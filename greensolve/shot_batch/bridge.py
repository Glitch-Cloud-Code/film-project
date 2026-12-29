"""Fill gaps of a cube track from hand-marked picture positions.  bridge.py F CLIP CUBE_NUMBER JSON{frame:[x,y,depth mm or null]} [turns]; frames from 1"""
import sys,json,cv2,numpy as np
F,c,k,js=sys.argv[1:5]; turns=float(sys.argv[5]) if len(sys.argv)>5 else 0.; p=f'{F}/shot_{c}/cubes.json'; d=json.load(open(p)); t=d['cubes'][int(k)]['track']; f=1066.5; K={int(a)-1:v for a,v in json.loads(js).items()}; a0,b0=min(K),max(K)
has=lambda i:0<=i<len(t) and t[i] and t[i].get('R'); A=next((i for i in range(a0,-1,-1) if has(i)),None); B=next((i for i in range(b0,len(t)) if has(i)),None)
for e in(A,B):
    if e is not None: T=t[e]['T']; K[e]=[T[0]/T[2]*f+959.5,T[1]/T[2]*f+539.5,T[2]]
fr=sorted(K); xy=np.array([K[i][:2] for i in fr],float); zf=[i for i in fr if K[i][2]]; iz=np.array([1/K[i][2] for i in zf]); first,last=fr[0],fr[-1]
def curve(x,X,Y):        # smooth curve through the marks
    m=np.gradient(Y,X) if len(X)>2 else np.full(len(X),(Y[-1]-Y[0])/max(X[-1]-X[0],1)); j=min(max(np.searchsorted(X,x)-1,0),len(X)-2); h=X[j+1]-X[j]; u=(x-X[j])/h; return (2*u**3-3*u*u+1)*Y[j]+(u**3-2*u*u+u)*h*m[j]+(-2*u**3+3*u*u)*Y[j+1]+(u**3-u*u)*h*m[j+1]
R0=np.array(t[A]['R'] if A is not None else t[B]['R']); R1=np.array(t[B]['R'] if B is not None else t[A]['R']); w=cv2.Rodrigues(R1@R0.T)[0].ravel(); ax=w/max(np.linalg.norm(w),1e-6) if np.linalg.norm(w)>.05 else np.array([.6,.7,.4]); ang=np.linalg.norm(w)+turns*2*np.pi; n=0
for i in range(first,last+1):
    if has(i) and i in(A,B): continue
    z=1/np.interp(i,zf,iz); x=curve(i,np.array(fr,float),xy[:,0]); y=curve(i,np.array(fr,float),xy[:,1]); u=(i-first)/max(last-first,1); R=cv2.Rodrigues(ax*ang*u)[0]@R0; t[i]=dict(kind='bridge',R=np.round(R,7).tolist(),T=[float((x-959.5)/f*z),float((y-539.5)/f*z),float(z)],q=.5,alt=0.); n+=1
json.dump(d,open(p,'w')); print(c,'bridged',n,'frames',first+1,'-',last+1,'ends',A,B)
