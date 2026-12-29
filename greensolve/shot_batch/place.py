"""Tripod clips: level camera, place of the actor from feet or head -> placed.json.   place.py S F CLIP [camera height, person height]"""
import cv2,sys,os,json,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c=sys.argv[1:4]; h=float(sys.argv[4]) if len(sys.argv)>4 else 1.15; H=float(sys.argv[5]) if len(sys.argv)>5 else 1.8; W=f'{F}/shot_{c}'; n=len(os.listdir(W+'/hint')); f=1066.5; cv2.setNumThreads(1)
def look(i):
    m=(cv2.imread(f'{W}/hint/hint_{i+1:04d}.png',0)>127).astype(np.uint8); k,l,st,ce=cv2.connectedComponentsWithStats(m)
    if k<2: return [np.nan]*3
    a=1+int(st[1:,4].argmax())
    if st[a,4]<3000: return [np.nan]*3
    ys,xs=np.nonzero(l==a); top=ys.min(); bot=np.percentile(ys,99.9); core=xs[ys>ys.min()+.6*(ys.max()-ys.min())]; x=np.median(core)
    d=f*h/(bot-539.5) if bot<1068 and bot>700 else f*(H-h)/max(539.5-top,60) if top>6 else np.nan
    return [d,x,bot]
with ThreadPoolExecutor(6) as e: A=np.array(list(e.map(look,range(n))),float)
d,x=A[:,0],A[:,1]
if np.isnan(d).all(): d[:]=2.4
def fill(v,w):
    g=np.flatnonzero(~np.isnan(v)); v=np.interp(np.arange(n),g,v[g]); v=np.array([np.median(v[max(0,i-w):i+w+1]) for i in range(n)]); k=np.exp(-.5*(np.arange(-60,61)/(w/2))**2); return np.convolve(np.pad(v,60,'edge'),k/k.sum(),'valid')
d=np.clip(fill(d,30),1.3,4.5) if len(sys.argv)<7 else np.full(n,float(sys.argv[6])); x=fill(x if not np.isnan(x).all() else np.full(n,960.),8); mid=float(np.median(d)); M=np.array([[1,0,0],[0,0,1],[0,-1,0.]]); cam=np.eye(4); cam[:3,:3]=M@np.diag([1,-1,-1.]); cam[:3,3]=[0,-mid,h]
feet=[[float((x[i]-959.5)/f*d[i]),float(d[i]-mid),0.] for i in range(n)]
json.dump(dict(width=1920,height=1080,frames=n,f_px=f,k=[0,0,0],cameras={str(i+1):cam.tolist() for i in range(n)},subjects=[dict(id=1,name='Actors' if c in('12','13','14','15','16','17','21','22') else 'Actor',parts=[1],held=list(range(1,n+1)),feet=feet,other=[[None]*3]*n)]),open(W+'/placed.json','w'))
print(c,n,'distance',d.min().round(2),mid,d.max().round(2),'feet seen in',int((A[:,2]<1068).sum()))
