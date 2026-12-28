import sys,os,zipfile,cv2,numpy as np
d=sys.argv[1]; s=sys.argv[2]
z=zipfile.ZipFile(os.path.join(d,'hcw_mmtest_wide.zip'))
os.makedirs(d+'/frames',exist_ok=True)
print(z.read([n for n in z.namelist() if n.endswith('.txt')][0]).decode('latin1'))
names=sorted(n for n in z.namelist() if n.endswith('.png'))
vw=cv2.VideoWriter(d+'/plate.mp4',cv2.VideoWriter_fourcc(*'mp4v'),30,(1920,1080))
tiles=[]
for i,n in enumerate(names):
    im=cv2.imdecode(np.frombuffer(z.read(n),np.uint8),cv2.IMREAD_COLOR)
    if i==0: print(im.shape)
    im=cv2.resize(im,(1920,1080),interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(f'{d}/frames/plate_{i+1:04d}.png',im,[cv2.IMWRITE_PNG_COMPRESSION,3]); vw.write(im)
    if i in(0,43,86,129,172,214): tiles.append(cv2.resize(im,(960,540)))
vw.release()
cv2.imwrite(s+'/sheet.jpg',np.vstack([np.hstack(tiles[k:k+2]) for k in(0,2,4)]))
