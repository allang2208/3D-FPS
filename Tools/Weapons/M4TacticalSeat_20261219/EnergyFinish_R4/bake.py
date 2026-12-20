"""4K UV raster, smooth positions/normals and cross-part short-range AO in R3 art coordinates."""
import sys,time,numpy as np,cv2,numba
from pathlib import Path
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
dest,tmp=map(lambda p:Path(p).resolve(),sys.argv[1:3])
N=4096
sets=['Guard','Receiver','Emitter']
cv2.setNumThreads(4)
def vec(a):return np.ascontiguousarray(a,dtype='f')
def unit(a):return a/np.maximum(1.e-8,np.linalg.norm(a,axis=-1,keepdims=True))
@numba.njit(cache=True)
def surface(t,p,n,m,indices):
    out=np.zeros((N,N,8),np.float32)
    for i in range(len(t)):
        u,v=t[i,0];a,b=t[i,1,0]-u,t[i,1,1]-v
        c,d=t[i,2,0]-u,t[i,2,1]-v
        det=a*d-b*c
        if abs(det)<1e-9:continue
        for y in range(max(0,int(t[i,:,1].min())),min(N,int(t[i,:,1].max())+1)):
            for x in range(max(0,int(t[i,:,0].min())),min(N,int(t[i,:,0].max())+1)):
                q=((x-u)*d-(y-v)*c)/det;r=((y-v)*a-(x-u)*b)/det
                if q>=-1e-5 and r>=-1e-5 and q+r<=1.00001:
                    for k in range(3):
                        out[y,x,k]=p[i,0,k]*(1-q-r)+p[i,1,k]*q+p[i,2,k]*r
                        out[y,x,k+3]=n[i,0,k]*(1-q-r)+n[i,1,k]*q+n[i,2,k]*r
                    out[y,x,6]=m[i];out[y,x,7]=indices[i]
    return out
def bake(key,scene):
    raw=np.load(tmp/(key+'.npz'))
    s=surface(raw['uv']*N-.5,raw['p'],raw['n'],raw['m'],raw['part'])
    full=s[:,:,6]>0
    print(key,'covered',round(100*full.mean(),2),'%',flush=True)
    np.save(tmp/(key+'_surf.npy'),s)
    # Each 2x2 block has one valid sample if occupied, with cosine-weighted golden-angle rays.
    orig=np.arange(0,N,2)[:,None]*N+np.arange(0,N,2)[None,:];base=orig.copy()
    for jump in (1,N,N+1):
        mask=(~full.ravel()[base])&full.ravel()[orig+jump];base[mask]=orig[mask]+jump
    occupied=np.flatnonzero(full.ravel()[base.ravel()])
    ao=np.zeros(base.size,'f')
    rng=np.random.default_rng(31219)
    for a in range(0,len(occupied),180000):
        idx=occupied[a:a+180000]
        values=s.reshape(-1,8)[base.ravel()[idx]]
        p=values[:,:3];n=unit(values[:,3:6]);start=vec(p+n*.038)
        axis=np.zeros_like(p);axis[:,2]=1;axis[np.abs(n[:,2])>.88]=(0,1,0)
        t=unit(np.cross(n,axis));b=np.cross(n,t)
        theta=rng.uniform(0,2*np.pi,len(p)).astype('f')
        occ=np.zeros(len(p),'f');samples=24
        for j in range(samples):
            rho=(j+rng.random(len(p),dtype=np.float32))/samples
            phi=theta+2.3999632*j
            r=np.sqrt(rho)
            D=t*(r*np.cos(phi))[:,None]+b*(r*np.sin(phi))[:,None]+n*np.sqrt(1-rho)[:,None]
            z=scene.run(start,vec(D),query='DISTANCE')
            occ+=np.maximum(0,1-np.maximum(0,z)/11.3)**1.28*(z>0)
        ao[idx]=1-.92*occ/samples
    ao=ao.reshape(base.shape);weight=(ao>0).astype('f')
    ao=cv2.GaussianBlur(ao,(5,5),.78)/np.maximum(.00001,cv2.GaussianBlur(weight,(5,5),.78))
    np.save(tmp/(key+'_ao.npy'),cv2.resize(ao,(N,N),interpolation=cv2.INTER_LINEAR))
    print(key,'AO saved',flush=True)
P=vec(np.vstack([np.load(tmp/(k+'.npz'))['p'] for k in sets]).reshape(-1,3))
scene=EmbreeScene()
mesh=TriangleMesh(scene,P,np.arange(len(P),dtype='i').reshape(-1,3))
for k in sys.argv[3:] or sets:bake(k,scene)
