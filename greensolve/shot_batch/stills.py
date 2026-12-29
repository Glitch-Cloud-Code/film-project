"""stills.py S clips...  ->  S/t/b.jpg with the test stills of these clips"""
import cv2,sys,glob,re,numpy as np
S=sys.argv[1]; o=[]
for c in sys.argv[2:]:
    for p in sorted(glob.glob(f'{S}/t/{c}_????.png')):
        x=cv2.resize(cv2.imread(p),(640,360),interpolation=cv2.INTER_AREA); cv2.putText(x,p[-11:-4].strip('\\/'),(10,40),0,1.2,(0,0,255),3); o.append(x)
o+=[o[0]*0]*(-len(o)%4); cv2.imwrite(S+'/t/b.jpg',np.vstack([np.hstack(o[k:k+4]) for k in range(0,len(o),4)]))
