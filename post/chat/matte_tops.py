"""Tops of everything as wide as a head, per frame, from the actors' mattes.

    python post/chat/matte_tops.py FOLDER    -> FOLDER/cand.pkl for actor_heads.py, and
                                                a sheet of pictures per shot to check

Takes about a minute.
"""
import cv2,glob,sys,pickle,numpy as np
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
S=sys.argv[1]; F=Path(__file__).resolve().parents[2]/"greensolve/data/real_test_footage"
OFF={'6':254,'14':274,'26':284}; R={'7':26,'24':24,'8':24,'22':15,'13':15,'14':14,'25':22,'26':14,'3':13,'20':12,'18':12,'23':12,'1':13,'5':12,'6':12}   # disc radius in half-size pixels
def frame(a):
    c,i=a; K=cv2.imread(f"{F}/shot_{c}/clean/{i+OFF.get(c,0):04d}.png",-1); m=(K[::2,::2,3]>.5*np.iinfo(K.dtype).max).astype(np.uint8)
    r=R[c]; m=cv2.copyMakeBorder(m,60,0,0,0,cv2.BORDER_REPLICATE)
    o=cv2.morphologyEx(m,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1)))[60:]
    n,l,st,_=cv2.connectedComponentsWithStats(o); out=[]
    for k in range(1,n):
        if st[k,4]<r*r*3: continue
        x,y,w,h=st[k,:4]; sub=l[y:y+h,x:x+w]==k
        top=np.where(sub.any(0),sub.argmax(0),9999)+y          # local peaks of the upper outline
        for u in range(w):
            a0,b0=max(0,u-2*r),min(w,u+2*r+1)
            if top[u]==top[a0:b0].min() and (u==0 or top[u]!=top[u-1] or not out or abs(out[-1][0]/2-x-u)>r):
                e=u
                while e+1<w and top[e+1]==top[u]: e+=1
                out.append(((x+(u+e)/2)*2,float(top[u]*2)))
    return out
if __name__=="__main__":
    n={c:len(glob.glob(f"{F}/shot_{c}/final/*.png")) for c in R}; jobs=[(c,i) for c in R for i in range(n[c])]
    with ProcessPoolExecutor(9) as e: res=list(e.map(frame,jobs,chunksize=24))
    D={}
    for (c,i),r in zip(jobs,res): D.setdefault(c,[]).append(r)
    pickle.dump(D,open(S+"/cand.pkl","wb"))
    for c in R:
        cap=cv2.VideoCapture((glob.glob(f"{F}/shot_{c}/shot_{c}.mp4")+glob.glob(f"{F}/shot_{c}/horadric_{c}.mp4"))[0]); T=[]
        for i in np.linspace(0,n[c]-1,16).astype(int):
            cap.set(1,int(i)); _,v=cap.read()
            for x,y in D[c][i]: cv2.circle(v,(int(x),int(y)),14,(0,0,255),-1)
            v=cv2.resize(v,(480,270)); cv2.putText(v,f"{c}:{i}",(6,262),0,.7,(0,255,255),2); T.append(v)
        cv2.imwrite(f"{S}/c_{c}.jpg",np.vstack([np.hstack(T[k:k+4]) for k in(0,4,8,12)]))
    print({c:(len(v),round(np.mean([len(q) for q in v]),2)) for c,v in D.items()})
