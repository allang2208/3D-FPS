"""CPU texture transfer. Mikk frames, isolated high part cages, then shared detail cage and assembly AO."""
import sys,json,time
from pathlib import Path
import numpy as np,cv2,numba
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
dst,tmp=[Path(p).resolve() for p in sys.argv[1:3]]
N=4096
cv2.setNumThreads(4)
def load(name):return dict(np.load(tmp/(name+'.npz')))
H=load('high');L=load('low');B=load('mikk')
low=json.loads((tmp/'low.json').read_text());high=json.loads((tmp/'high.json').read_text())
idmap={k[0]:i for i,k in enumerate(high)}
def unit(vec):
    return vec/np.maximum(1e-9,np.linalg.norm(vec,axis=-1,keepdims=True))
def vec(v):return np.ascontiguousarray(v,dtype='f')
@numba.njit(cache=True)
def raster(t):
    ids=np.full((N,N),-1,np.int32);ab=np.zeros((N,N,2),np.float32)
    for j in range(len(t)):
        u,v=t[j,0]
        b,c=t[j,1,0]-u,t[j,1,1]-v
        d,e=t[j,2,0]-u,t[j,2,1]-v
        denom=b*e-d*c
        if abs(denom)<1e-10:continue
        for y in range(max(0,int(np.floor(t[j,:,1].min()))),min(N,int(t[j,:,1].max())+1)):
            for x in range(max(0,int(np.floor(t[j,:,0].min()))),min(N,int(t[j,:,0].max())+1)):
                r=((x-u)*e-(y-v)*d)/denom;s=((y-v)*b-(x-u)*c)/denom
                if r>=-1e-6 and s>=-1e-6 and r+s<=1.000001:
                    ids[y,x]=j;ab[y,x,0]=r;ab[y,x,1]=s
    return ids,ab
def scene(tri):
    a=EmbreeScene()
    obj=TriangleMesh(a,vec(H['p']),np.ascontiguousarray(H['f'][tri],dtype='i'))
    return a,obj
def mix(attr,idx,u,v):
    z=attr[idx]
    return z[:,0]+(z[:,1]-z[:,0])*u[:,None]+(z[:,2]-z[:,0])*v[:,None]
def ray(scene,idx,p,n,cage,depth):
    hits=scene.run(vec(p+n*cage),vec(-n),output=1)
    f=hits['primID'];delta=cage-hits['tfar']
    good=(f>=0)&(delta>=-depth)
    j=idx[f[good]];norm=unit(mix(H['n'],j,hits['u'][good],hits['v'][good]))
    return good,j,norm,delta[good]
uv=np.load(tmp/'uv.npy')
ids,ab=raster(uv*N-.5)
np.save(tmp/'mapid.npy',ids)
pixels=np.flatnonzero(ids.ravel()>=0)
fid=ids.ravel()[pixels]
order=np.argsort(fid,kind='stable')
pixels=pixels[order];fid=fid[order];groups=L['i'][fid];ab=ab.reshape(-1,2)[pixels]
buf=np.lib.format.open_memmap(tmp/'surface.npy',mode='w+',dtype='float32',shape=(N*N,12))
decals=np.flatnonzero(np.array([a[2] for a in high])[H['i']])
aux,geom=scene(decals)
start=time.time()
for i,tag in enumerate(low):
    chosen=np.flatnonzero(H['i']==idmap[tag[0]])
    part,tg=scene(chosen)
    lo,hi=np.searchsorted(groups,[i,i+1])
    for a in range(lo,hi,220000):
        q=slice(a,min(a+220000,hi))
        fi=fid[q];u,v=ab[q].T
        pos=mix(L['p'][L['f']],fi,u,v)
        normal=unit(mix(B['n'],fi,u,v))
        t=mix(B['t'],fi,u,v);t=unit(t-normal*np.sum(t*normal,axis=1)[:,None])
        b=np.cross(normal,t)*B['s'][fi,0]
        hn=normal.copy();color=L['m'][fi].copy();h=np.zeros(len(fi),'f')
        hit,j,nn,dh=ray(part,chosen,pos,normal,.112,.22)
        hn[hit]=nn
        h[hit]=dh
        # Lettering, captive screws, minute index marks and rubber treads are solid high-model relief.
        hit,j,nn,dh=ray(aux,decals,pos,normal,.82,.015)
        if len(j) and not (tag[3] and tag[3][0] in (-1,-2)):
            g=np.flatnonzero(hit)
            align=np.sum(normal[g]*nn,axis=1)>-.06
            g=g[align]
            color[g]=H['m'][j[align]];hn[g]=nn[align];h[g]=dh[align]
        local=unit(np.stack([(t*hn).sum(1),(b*hn).sum(1),np.maximum(.20,(normal*hn).sum(1))],axis=1))
        out=pixels[q];buf[out,:3]=pos+h[:,None]*normal
        buf[out,3:6]=hn;buf[out,6:9]=local;buf[out,9]=h;buf[out,10]=color;buf[out,11]=i
    if i%8==0:print('Transfer',i,tag[0],hi,round(time.time()-start,1),flush=True)
buf.flush()
# Stratified cosine hemisphere on a half-rate grid. Rays start at the transferred surface.
whole,allmesh=scene(np.arange(len(H['f'])))
az=np.random.default_rng(191218)
full=ids>=0
base=np.arange(0,N,2)[:,None]*N+np.arange(0,N,2)[None,:]
for d in (1,N,N+1):
    picked=base.copy()
    base=np.where((~full.ravel()[base])&full.ravel()[(np.arange(0,N,2)[:,None]*N+np.arange(0,N,2)[None,:]+d)],np.arange(0,N,2)[:,None]*N+np.arange(0,N,2)[None,:]+d,base)
idx=np.flatnonzero(full.ravel()[base.ravel()])
ao=np.zeros(base.size,'f')
for a in range(0,len(idx),160000):
    group=idx[a:a+160000];values=buf[base.ravel()[group]]
    p=values[:,:3];n=values[:,3:6]
    ori=vec(p+n*.022)
    axis=np.zeros_like(p);axis[:,2]=1;axis[np.abs(n[:,2])>.87]=(0,1,0)
    t=unit(np.cross(n,axis));b=np.cross(n,t)
    theta=az.uniform(0,np.pi*2,len(p)).astype('f')
    hits=np.zeros(len(p),'f')
    samples=20
    for j in range(samples):
        r2=(j+az.random(len(p),dtype=np.float32))/samples
        phi=theta+2.3999632*j
        z=np.sqrt(1-r2);r=np.sqrt(r2)
        direction=t*(r*np.cos(phi))[:,None]+b*(r*np.sin(phi))[:,None]+n*z[:,None]
        d=whole.run(ori,vec(direction),query='DISTANCE')
        hits+=np.maximum(0,1-np.maximum(0,d)/5.8)**1.35*(d>0)
    ao[group]=1-.92*hits/samples
    if a%640000==0:print('Occlusion',a,len(idx),round(time.time()-start,1),flush=True)
ao=ao.reshape(base.shape)
w=(ao>0).astype('f')
ao=cv2.GaussianBlur(ao,(5,5),.72)/np.maximum(.00001,cv2.GaussianBlur(w,(5,5),.72))
np.save(tmp/'ao.npy',cv2.resize(ao,(N,N),interpolation=cv2.INTER_LINEAR))
print('Transfer complete',flush=True)
