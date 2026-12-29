import cv2,sys,numpy as np
F,c=sys.argv[1:3]; cv2.setNumThreads(2); v=cv2.VideoCapture(f'{F}/{c}.mov'); p=None; D=[]
while v.grab():
    _,x=v.retrieve(); g=cv2.resize(x,(64,36),interpolation=cv2.INTER_AREA).astype(np.float32); D.append(0 if p is None else float(np.abs(g-p).mean())); p=g
D=np.array(D); m=np.array([np.median(np.r_[D[max(0,i-6):i],D[i+1:i+7]]) for i in range(len(D))]); print(c,len(D),'cuts at',[(i+1,round(float(D[i]),1),round(float(m[i]),1)) for i in range(1,len(D)) if D[i]>3 and D[i]>4*m[i]+1])
