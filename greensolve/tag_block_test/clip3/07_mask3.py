import sys,json,os,cv2,numpy as np
s,c,F=sys.argv[1:4]; part=[int(v) for v in sys.argv[4:6]]; C=np.load(f'{s}/gray/C{c}.npy',mmap_mode='r'); n=len(C); J={k:json.load(open(f'{s}/r{c}_{k}.json')) for k in('green','white')}; names=[f'plate_{i+1:04d}.png' for i in range(n)]; os.makedirs(f'{s}/skin{c}',exist_ok=True); SHOW=[0,40,100,170,230,284,288,291,304,312,324,336,345,400,438,452,470,479,483,486,489,494,505,540]; os.makedirs(f'{F}/shot_{c}/hint',exist_ok=True)
def hull(p,grow=1.):
    h=32.5*grow; Z=np.array([[x,y,z] for x in(-h,h) for y in(-h,h) for z in(-h,h)])@np.array(p['R']).T+p['T']; m=np.zeros((1080,1920),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull((Z[:,:2]/Z[:,2:]*1066.5+[959.5,539.5]).astype(np.float32)).astype(int),1); return m
for i in range(part[0],n,part[1]):
    f=np.asarray(C[i]).astype(np.float32); b,g,r=cv2.split(cv2.GaussianBlur(f,(0,0),1.2)); green=(g-np.maximum(r,b))>.16*g+4; solid=(~green).astype(np.uint8); solid=cv2.morphologyEx(solid,cv2.MORPH_OPEN,np.ones((7,7)))
    skin=((r-g)/(r+g+b+1)>.065)&(r>45)&(r-b>14)
    hs={k:hull(J[k][i],1.06) if J[k][i] else np.zeros((1080,1920),np.uint8) for k in J}; behind=292<=i<=347; ha=hs['green'] if behind else hs['green']|hs['white']
    body=solid.copy(); body[ha>0]=1; k,l,st,ce=cv2.connectedComponentsWithStats(body); keep=np.zeros_like(body)
    q=[a for a in range(1,k) if 950<ce[a][0]<1500 and st[a,4]>60000]; keep[l==max(q,key=lambda a:st[a,4])]=1
    k,l,st,_=cv2.connectedComponentsWithStats(1-keep); keep[np.isin(l,[a for a in range(1,k) if st[a,4]<120])]=1
    hint=keep.copy()
    if not behind: hint[(hs['white']>0)&~skin]=0
    gc=(g-r>6)&(g-b>-4)&(g>50)                # late: only what is green, the shirt and the hands lie in front
    hint[(hs['green']>0)&(~skin if i<476 else cv2.dilate(gc.astype(np.uint8),np.ones((5,5)))>0)&~(skin&(i>=476))]=0
    hint=cv2.erode(hint,np.ones((5,5))); out=cv2.GaussianBlur(hint*255,(0,0),2.5); cv2.imwrite(F+f'/shot_{c}/hint/hint_{i+1:04d}.png',cv2.merge([out]*3)); cv2.imwrite(f'{s}/skin{c}/{i:04d}.png',skin.astype(np.uint8)*255)
    if i in SHOW:
        v=np.asarray(C[i]).copy(); v[hint==0]=v[hint==0]//4+[90,0,90]; cv2.putText(v,str(i),(910,330),0,1.5,(255,255,255),3); cv2.imwrite(f'{s}/mo_{i:04d}.jpg',v[230:1080,880:1480])
