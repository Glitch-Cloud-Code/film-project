import cv2,sys,os,numpy as np
from concurrent.futures import ThreadPoolExecutor
d=sys.argv[1]; os.makedirs(d+'/boost',exist_ok=True); cv2.setNumThreads(1)
def one(f):
    g=cv2.imread(f'{d}/frames/plate_{f:04d}.png')[...,1].astype(np.float32)
    g=cv2.GaussianBlur(g,(0,0),1.2); b=cv2.GaussianBlur(g,(0,0),45)
    o=np.clip(150+420*(g-b)/(b+20),0,255).astype(np.uint8)
    cv2.imwrite(f'{d}/boost/boost_{f:04d}.png',cv2.merge([o,o,o]),[cv2.IMWRITE_PNG_COMPRESSION,1])
with ThreadPoolExecutor(6) as p: list(p.map(one,range(1,216)))
cv2.imwrite(sys.argv[2],cv2.resize(cv2.imread(d+'/boost/boost_0108.png'),(960,540)))
