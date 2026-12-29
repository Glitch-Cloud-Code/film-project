"""Bridge frames whose solved camera is not to be trusted, from the good frames around them.  camfix.py S CLIP [first-last of a jump ...]"""
import sys,numpy as np
S,c=sys.argv[1:3]; z=dict(np.load(f'{S}/hcam{c}_raw.npz')); R,T=z['R'],z['T']; n=len(R); C=-np.einsum('nji,nj->ni',R,T); k=2.9/np.median(np.linalg.norm(z['X']-np.median(C,0),axis=1))
for a in sys.argv[3:]:      # join: the solver took a shifted copy of the room between these frames
    a,b=[int(v)-1 for v in a.split('-')]; C[b:]+=C[a]+(C[a]-C[a-8])/8*(b-a)*.5-C[b]; z['good'][a+1:b]=0
acc=np.zeros(n); acc[1:-1]=np.linalg.norm(np.diff(C,2,axis=0),axis=1)*k*100; bad=(z['good']<7)|(np.nan_to_num(z['err'],nan=99)>4)|(acc>3); bad=np.convolve(bad,np.ones(5),'same')>0; bad[[0,-1]]=False
def q(M): w,v=np.linalg.eigh(np.array([[M[0,0]-M[1,1]-M[2,2],M[0,1]+M[1,0],M[0,2]+M[2,0],M[2,1]-M[1,2]],[M[0,1]+M[1,0],M[1,1]-M[0,0]-M[2,2],M[1,2]+M[2,1],M[0,2]-M[2,0]],[M[0,2]+M[2,0],M[1,2]+M[2,1],M[2,2]-M[0,0]-M[1,1],M[1,0]-M[0,1]],[M[2,1]-M[1,2],M[0,2]-M[2,0],M[1,0]-M[0,1],np.trace(M)]])/3); return v[:,-1]
def m(q): x,y,s,w=q/np.linalg.norm(q); return np.array([[1-2*(y*y+s*s),2*(x*y-s*w),2*(x*s+y*w)],[2*(x*y+s*w),1-2*(x*x+s*s),2*(y*s-x*w)],[2*(x*s-y*w),2*(y*s+x*w),1-2*(x*x+y*y)]])
Q=np.array([q(M) for M in R])
for i in range(1,n): Q[i]*=np.sign(Q[i]@Q[i-1]) or 1
assert max(np.abs(m(Q[i])-R[i]).max() for i in range(0,n,50))<1e-6; V=np.c_[C,Q]; i=0; runs=[]
while i<n:
    if not bad[i]: i+=1; continue
    a=i
    while bad[i]: i+=1
    b=i; a-=1; L=b-a; w=5; va=(V[a]-V[max(0,a-w)])/(a-max(0,a-w)) if a else 0; e=min(n-1,b+w); vb=(V[e]-V[b])/max(1,e-b)      # smooth start and end speed
    for j in range(a+1,b): t=(j-a)/L; V[j]=(2*t**3-3*t*t+1)*V[a]+(t**3-2*t*t+t)*L*va+(3*t*t-2*t**3)*V[b]+(t**3-t*t)*L*vb
    runs.append((a+2,b,round(float(np.linalg.norm(V[b,:3]-V[a,:3])*k*100),1)))
C=V[:,:3]; R=np.array([m(v) for v in V[:,3:]]); z['R'],z['T']=R,-np.einsum('nij,nj->ni',R,C); np.savez(f'{S}/hcam{c}.npz',**z); print(c,'bridged (first, last, way cm):',runs,'| max step now %.1f cm'%(np.linalg.norm(np.diff(C,axis=0),axis=1).max()*k*100))
