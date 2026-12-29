import sys,json,os,cv2,numpy as np
s,c,F=sys.argv[1:4]; C=np.load(f'{s}/gray/C{c}.npy',mmap_mode='r'); n=len(C); J={k:json.load(open(f'{s}/r{c}_{k}.json')) for k in('green','white')}; names=sorted(os.listdir(f'{F}/shot_{c}/plate')); os.makedirs(f'{s}/skin{c}',exist_ok=True); ov=[]
def hull(p,grow=1.):
    h=32.5*grow; Z=np.array([[x,y,z] for x in(-h,h) for y in(-h,h) for z in(-h,h)])@np.array(p['R']).T+p['T']; m=np.zeros((1080,1920),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull((Z[:,:2]/Z[:,2:]*1066.5+[959.5,539.5]).astype(np.float32)).astype(int),1); return m
for i in range(n):
    f=np.asarray(C[i]).astype(np.float32); b,g,r=cv2.split(cv2.GaussianBlur(f,(0,0),1.2)); green=(g-np.maximum(r,b))>.16*g+4; solid=(~green).astype(np.uint8); solid=cv2.morphologyEx(solid,cv2.MORPH_OPEN,np.ones((7,7)))
    skin=((r-g)/(r+g+b+1)>.065)&(r>45)&(r-b>14)
    hs={k:hull(J[k][i],1.06) if J[k][i] else np.zeros((1080,1920),np.uint8) for k in J}; near=cv2.dilate(hs['green']|hs['white'],np.ones((61,61)))
    body=solid.copy(); body[(hs['green']|hs['white'])>0]=1; k,l,st,ce=cv2.connectedComponentsWithStats(body); keep=np.zeros_like(body)
    for a in range(1,k):       # the actor is the big piece that holds the cubes; lamp, stand and wall are others
        if st[a,4]>60000 and (l[near>0]==a).any() or (st[a,4]>400 and ((l==a)&(near>0)).any()): keep[l==a]=1
    k,l,st,_=cv2.connectedComponentsWithStats(1-keep); keep[np.isin(l,[a for a in range(1,k) if st[a,4]<120])]=1
    hint=keep.copy()
    for u in hs: hint[(hs[u]>0)&~skin]=0
    hint=cv2.erode(hint,np.ones((5,5))); out=cv2.GaussianBlur(hint*255,(0,0),2.5); cv2.imwrite(F+f'/shot_{c}/hint/'+names[i].replace('plate','hint'),cv2.merge([out]*3)); cv2.imwrite(f'{s}/skin{c}/{i:04d}.png',skin.astype(np.uint8)*255)
    if i in np.linspace(3,n-4,6).astype(int): v=np.asarray(C[i]).copy(); v[hint==0]=v[hint==0]//4+[90,0,90]; ov.append(cv2.resize(v,(800,450),interpolation=cv2.INTER_AREA))
cv2.imwrite(f'{s}/mask{c}.jpg',np.vstack([np.hstack(ov[:3]),np.hstack(ov[3:])]))
