"""overview of a clip for marking: over.py S F CLIP step first last -> S/t/oN.jpg (tile 300x169, grid every 200 px)"""
import cv2,sys,numpy as np
S,F,c,st,a,b=sys.argv[1:7]; o=[]
for f in range(int(a),int(b)+1,int(st)):
    x=cv2.imread(f'{F}/shot_{c}/plate/plate_{f:04d}.png')
    for g in range(0,1920,200): cv2.line(x,(g,0),(g,1080),(255,255,255),1); cv2.putText(x,str(g),(g+2,1074),0,1.2,(255,255,255),2)
    for g in range(0,1080,200): cv2.line(x,(0,g),(1920,g),(255,255,255),1); cv2.putText(x,str(g),(2,g+36),0,1.2,(255,255,255),2)
    cv2.putText(x,str(f),(200,100),0,3,(0,0,255),7); o.append(cv2.resize(x,(320,180),interpolation=cv2.INTER_AREA))
o+=[o[0]*0]*(-len(o)%8); cv2.imwrite(f'{S}/t/o{c}.jpg',np.vstack([np.hstack(o[k:k+8]) for k in range(0,len(o),8)]))
