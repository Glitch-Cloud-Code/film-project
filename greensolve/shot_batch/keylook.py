"""Film stills over the boosted key, to spot leftovers.  keylook.py S F OUT CLIP COUNT"""
import cv2,sys,os,numpy as np
S,F,out,c,m=sys.argv[1:6]; n=len(os.listdir(f'{F}/shot_{c}/clean')); v=cv2.VideoCapture(f'{F}/{c}.mov'); o=[]
for f in np.linspace(3,n-2,int(m)).astype(int):
    v.set(1,int(f)-1); x=cv2.resize(v.read()[1],(400,225),interpolation=cv2.INTER_AREA); k=cv2.imread(f'{F}/shot_{c}/clean/{f-1:04d}.png',-1); g=np.minimum(k[...,3:].astype(int)*3,255)/255.; z=np.vstack([x,cv2.resize((k[...,:3]*g+np.uint8([150,60,150])*(1-g)).astype(np.uint8),(400,225),interpolation=cv2.INTER_AREA)]); cv2.putText(z,f'{c}:{f}',(5,28),0,.9,(0,0,255),2); o.append(z)
cv2.imwrite(out,np.vstack([np.hstack(o[k:k+6]) for k in range(0,len(o),6)]))
