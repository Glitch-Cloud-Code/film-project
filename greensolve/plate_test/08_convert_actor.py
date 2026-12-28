import sys,os,json,time,glob,numpy as np,OpenImageIO as oi
d,k,n=sys.argv[sys.argv.index('--')+1:]; k=int(k);n=int(n); os.makedirs(d+'/actor',exist_ok=True)
A=json.load(open(d+'/aligned.json')); W,H=1280,720; f=A['f_px']/1.5
X,Y=np.meshgrid((np.arange(W)+.5-W/2)/f,(np.arange(H)+.5-H/2)/f); r=X*X+Y*Y; g=1+A['k1']*r+A['k2']*r*r+A['k3']*r**3
u=X*g*A['f_px']+960-.5; v=Y*g*A['f_px']+540-.5; ins=(u>=0)&(u<1918)&(v>=0)&(v<1078); u=np.clip(u,0,1918);v=np.clip(v,0,1078); x0=u.astype(int);y0=v.astype(int);fx=(u-x0)[...,None].astype(np.float32);fy=(v-y0)[...,None].astype(np.float32)
def wait_ok(p):
    for _ in range(170):
        if os.path.exists(p) and time.time()-os.path.getmtime(p)>1: return
        time.sleep(1)
    raise SystemExit('missing '+p)
for i in range(1+k,216,n):
    p=glob.glob(d+'/key_full/Render *')[0]+f'/plate_{i:04d}.exr'; wait_ok(p)
    e=np.asarray(oi.ImageBuf(p).get_pixels(oi.FLOAT))
    e=(e[y0,x0]*(1-fx)+e[y0,x0+1]*fx)*(1-fy)+(e[y0+1,x0]*(1-fx)+e[y0+1,x0+1]*fx)*fy; e[~ins]=0
    a=np.clip(e[...,3:4],0,1); c=e[...,:3]/np.maximum(a,1e-3); c[...,1]=np.minimum(c[...,1],(c[...,0]+c[...,2])/2)   # average despill
    o=np.concatenate([np.clip(c,0,1)*(a>.004),a],-1).astype(np.float32)
    s=oi.ImageSpec(W,H,4,oi.UINT8); s.alpha_channel=3; s.attribute('oiio:UnassociatedAlpha',1); b=oi.ImageBuf(oi.ImageSpec(W,H,4,oi.FLOAT)); 
    ou=oi.ImageOutput.create('x.png'); ou.open(f'{d}/actor/actor_{i:04d}.png',s); ou.write_image(o); ou.close()
print('shard',k,'done')
