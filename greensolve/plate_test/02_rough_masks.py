import sys,os,cv2,numpy as np,shutil
from concurrent.futures import ThreadPoolExecutor
d=sys.argv[1]
for x in('hints','sub/frames','sub/hints'): os.makedirs(f'{d}/{x}',exist_ok=True)
SUB=list(range(1,216,19))
def one(f):
    im=cv2.imread(f'{d}/frames/plate_{f:04d}.png').astype(np.int16)
    b,g,r=im[...,0],im[...,1],im[...,2]
    m=((np.maximum(r,b)>.52*g)|(g<45)).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    n,l,s,c=cv2.connectedComponentsWithStats(m)
    # actor: large blob whose centre is mid-frame and that does not touch the border
    ok=[i for i in range(1,n) if s[i,4]>15000 and 700<c[i,0]<1500 and s[i,0]>5 and s[i,0]+s[i,2]<1915 and s[i,1]>40]
    out=np.zeros_like(m)
    if ok:
        i=max(ok,key=lambda k:s[k,4]); x,y,w,h=s[i,:4]
        roi=np.zeros_like(m); roi[max(0,y-10):y+h+10,max(0,x-10):x+w+10]=1
        for k in range(1,n):
            if s[k,4]>60 and x-10<=s[k,0] and s[k,0]+s[k,2]<=x+w+10 and y-10<=s[k,1] and s[k,1]+s[k,3]<=y+h+10: out[l==k]=1
        out=cv2.morphologyEx(out,cv2.MORPH_CLOSE,np.ones((13,13),np.uint8))
    cv2.imwrite(f'{d}/hints/hint_{f:04d}.png',out*255)
    return f,int(out.sum()),(tuple(int(v) for v in s[i,:4]) if ok else None)
cv2.setNumThreads(1)
with ThreadPoolExecutor(6) as p: R=list(p.map(one,range(1,216)))
print('missing',[r[0] for r in R if not r[2]]); a=[r[1] for r in R]; print('area',min(a),max(a)); print(R[::30])
for j,f in enumerate(SUB,1):
    shutil.copy(f'{d}/frames/plate_{f:04d}.png',f'{d}/sub/frames/plate_{j:04d}.png'); shutil.copy(f'{d}/hints/hint_{f:04d}.png',f'{d}/sub/hints/hint_{j:04d}.png')
print(SUB)
