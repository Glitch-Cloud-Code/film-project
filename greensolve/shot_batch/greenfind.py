"""Second (green) cube: smooth curve through hand marks and the sure tag results.  greenfind.py S F CLIP MARKS.json"""
import sys,json,cv2,numpy as np
S,F,c,js=sys.argv[1:5]; f=1066.5; p=f'{F}/shot_{c}/cubes.json'; d=json.load(open(p)); t=json.load(open(f'{S}/cubes{c}_auto.json'))['cubes'][1]['track']; n=len(t); K={}; no=set()
for k,v in json.load(open(js)).items():
    a,b=(k.split('-')+[k])[:2]
    for i in range(int(a)-1,int(b)): K[i]=v; v is None and no.add(i)
px=lambda T:np.array([T[0]/T[2]*f+959.5,T[1]/T[2]*f+539.5]); M=sorted(i for i in K if K[i]); G=[]; off=[]
for i in range(n):
    if t[i] and t[i].get('R') and t[i]['q']>.55 and i not in no:
        q=px(t[i]['T']); a=max((k for k in M if k<=i),default=None); b=min((k for k in M if k>=i),default=None)
        if a is not None and b is not None and b-a<=12:
            u=(i-a)/max(b-a,1); e=np.hypot(*(np.array(K[a][:2])*(1-u)+np.array(K[b][:2])*u-q)); off.append(e)
            if e>90: continue
        G.append(i)
P={i:np.array(K[i][:2],float) for i in M if i not in G and min((abs(i-g) for g in G),default=99)>1}; P.update({i:px(t[i]['T']) for i in G}); X=sorted(P); new=[None]*n; zg=[t[i]['T'][2] for i in G]; z=1/np.interp(np.arange(n),G,1/np.array(zg)); z=np.array([np.median(z[max(0,i-3):i+4]) for i in range(n)])
def curve(x,X,Y): m=np.gradient(Y,X); j=min(max(np.searchsorted(X,x)-1,0),len(X)-2); h=X[j+1]-X[j]; u=(x-X[j])/h; return (2*u**3-3*u*u+1)*Y[j]+(u**3-2*u*u+u)*h*m[j]+(-2*u**3+3*u*u)*Y[j+1]+(u**3-u*u)*h*m[j+1]
seg=[]
for i in X:
    if seg and not any(k in no for k in range(seg[-1][-1],i)): seg[-1].append(i)
    else: seg.append([i])
for s in seg:
    A=np.array(s,float); Y=np.array([P[i] for i in s]); lo,hi=s[0],s[-1]
    while lo-1>=0 and lo-1 not in no and s[0]-lo<4: lo-=1
    while hi+1<n and hi+1 not in no and hi-s[-1]<4: hi+=1
    for i in range(lo,hi+1):
        if i in G: new[i]=t[i]; continue
        if len(s)>1: x,y=[curve(min(max(i,s[0]),s[-1]),A,Y[:,k])+(np.gradient(Y[:,k],A)[0 if i<s[0] else -1]*(i-min(max(i,s[0]),s[-1]))) for k in(0,1)]
        else: x,y=Y[0]
        a=max((g for g in G if g<i),default=None); b=min((g for g in G if g>i),default=None); R=np.array(t[a if a is not None else b]['R'])
        if a is not None and b is not None: R=cv2.Rodrigues(cv2.Rodrigues(np.array(t[b]['R'])@R.T)[0]*((i-a)/(b-a)))[0]@R
        new[i]=dict(kind='bridge',R=np.round(R,7).tolist(),T=[float((x-959.5)/f*z[i]),float((y-539.5)/f*z[i]),float(z[i])],q=.5,alt=0.)
d['cubes'][1]['track']=new; json.dump(d,open(p,'w')); r=[]
for i in range(n):
    if new[i] is None:
        if r and r[-1][1]==i: r[-1][1]=i+1
        else: r.append([i+1,i+1])
print(c,'green sure',len(G),'marks',len(M),'median off px',np.median(off).round(),'depth m',np.round(np.percentile(zg,[0,50,100])/1000,2),'hidden',r)
