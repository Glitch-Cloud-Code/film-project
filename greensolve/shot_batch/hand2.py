import json,sys,cv2,numpy as np
S,F=sys.argv[1:3]; k=3.788
W="73,174 72,169 70,172 69,184 69,190 66,179 63,140 71,106 74,92 74,93 76,105 76,126 75,146 76,155 78,155 79,166 85,168 88,161 90,157 86,161 77,171 74,186 70,194 65,183 64,149 68,98 73,69 76,56 78,56 79,66 80,85 79,108 77,128 72,138 72,142 67,145 62,152 58,164 57,176 57,184 60,188 62,173 62,132 62,75 58,46 54,34 49,32 45,42 42,59 42,83 42,111 48,139 61,174 74,214 99,216 119,222 136,243 149,272"
G="107,157 115,161 119,173 118,186 113,198 113,186 113,141 112,99 112,81 114,77 114,87 116,103 114,130 118,150 117,151 115,153 117,156 121,158 123,164 126,171 126,180 123,190 119,197 118,190 129,159 113,99 107,68 105,52 101,54 98,62 97,79 94,106 95,130 97,142 102,146 106,157 112,170 117,181 119,187 121,191 121,193 125,178 132,134 130,77 128,49 127,37 127,36 127,45 129,63 128,87 134,103 141,110 147,130 151,157 153,182 151,167 148,158 146,150 137,147 134,158 137,167 142,167 144,170 142,177 133,182 125,185 117,186"
d=json.load(open(S+'/cubes2_auto.json')); n=333; f=1066.5; fr=[]
def curve(x,X,Y): m=np.gradient(Y,X); j=min(max(np.searchsorted(X,x)-1,0),len(X)-2); h=X[j+1]-X[j]; u=(x-X[j])/h; return (2*u**3-3*u*u+1)*Y[j]+(u**3-2*u*u+u)*h*m[j]+(-2*u**3+3*u*u)*Y[j+1]+(u**3-u*u)*h*m[j+1]
im=[None]*n
for q,(t,end) in zip(d['cubes'],((W,288),(G,n))):
    tr=q['track']; M=np.array([[float(v) for v in a.split(',')] for a in t.split()])*k+[600,0]; X=np.arange(len(M))*5; sure=[i for i in range(n) if tr[i] and tr[i]['q']>.6]; P=np.array([[curve(min(i,X[-1]),X,M[:,0]),curve(min(i,X[-1]),X,M[:,1])] for i in range(n)]); off=[]
    good=[]
    for i in sure:
        T=tr[i]['T']; e=np.hypot(T[0]/T[2]*f+959.5-P[i,0],T[1]/T[2]*f+539.5-P[i,1]); off.append(e)
        if e<30: good.append(i)
    z=np.interp(range(n),good,[tr[i]['T'][2] for i in good]); z=np.array([np.median(z[max(0,i-15):i+16]) for i in range(n)]); print(q['name'],'sure',len(sure),'agree with marks',len(good),'median off px',np.median(off).round(1),'depth',z.min().round(),z.max().round())
    for i in range(end):
        if i in good: P[i]=[tr[i]['T'][0]/tr[i]['T'][2]*f+959.5,tr[i]['T'][1]/tr[i]['T'][2]*f+539.5]; continue
        if im[i] is None: im[i]=cv2.imread(f'{F}/shot_2/plate/plate_{i+1:04d}.png')
        x,y=P[i].astype(int); x0,y0=max(0,x-50),max(0,y-50); c=im[i][y0:y+51,x0:x+51].astype(np.float32); g=cv2.GaussianBlur(c.min(2),(0,0),1.); E=np.hypot(cv2.Sobel(g,5,1,0),cv2.Sobel(g,5,0,1)); E=np.minimum(E,160); E=cv2.blur(E,(33,33)); yy,xx=np.mgrid[:E.shape[0],:E.shape[1]]; r=np.hypot(xx+x0-P[i,0],yy+y0-P[i,1]); v=E-(r/18)**2*18; v[r>20]=-1e9; a,b=np.unravel_index(int(v.argmax()),v.shape); P[i]=[b+x0,a+y0]
    w=np.exp(-.5*np.arange(-3,4)**2/1.1**2); w/=w.sum(); Q=np.stack([np.convolve(np.pad(P[:,j],3,'edge'),w,'valid') for j in(0,1)],1); new=[None]*n
    for i in range(end):
        if i in good: new[i]=tr[i]; continue
        a=max([j for j in good if j<i],default=None); b=min([j for j in good if j>i],default=None)
        if a is None or b is None: R=np.array(tr[a if a is not None else b]['R'])
        else: R=cv2.Rodrigues(cv2.Rodrigues(np.array(tr[b]['R'])@np.array(tr[a]['R']).T)[0]*((i-a)/(b-a)))[0]@np.array(tr[a]['R'])
        new[i]=dict(kind='bridge',R=np.round(R,7).tolist(),T=[float((Q[i,0]-959.5)/f*z[i]),float((Q[i,1]-539.5)/f*z[i]),float(z[i])],q=.5,alt=0.)
    q['track']=new
json.dump(d,open(F+'/shot_2/cubes.json','w'))
