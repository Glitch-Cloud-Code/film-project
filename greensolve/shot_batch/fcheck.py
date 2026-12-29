import cv2,sys,glob,numpy as np
from concurrent.futures import ThreadPoolExecutor
S,F,c,k=sys.argv[1:5]; cv2.setNumThreads(1); P=sorted(glob.glob(f'{F}/shot_{c}/final/f_*.png')); f0=int(P[0][-8:-4])
print(c,'difference to separate render:',[(int(f),round(float(np.abs(cv2.imread(f'{S}/ck{c}/f_{int(f):04d}.png').astype(int)-cv2.imread(f'{F}/shot_{c}/final/f_{int(f):04d}.png').astype(int)).mean()),2)) for f in k.split(',')])
with ThreadPoolExecutor(6) as e: A=np.stack(list(e.map(lambda p:cv2.resize(cv2.imread(p),(96,54),interpolation=cv2.INTER_AREA),P))).astype(float)
j=np.abs(np.diff(A,axis=0)).max(3); v=(j>18).mean((1,2)); med=np.array([np.median(v[max(0,i-5):i+6]) for i in range(len(v))]); print(c,len(P),'frames, sudden changes',[(f0+i+1,round(float(v[i]),2)) for i in range(len(v)) if v[i]>.06 and v[i]>3*med[i]+.03])
i=np.linspace(0,len(P)-1,12).astype(int); cv2.imwrite(f'{S}/t/m{c}.jpg',np.vstack([np.hstack([cv2.resize(cv2.imread(P[q]),(480,270),interpolation=cv2.INTER_AREA) for q in i[r:r+4]]) for r in (0,4,8)]))
