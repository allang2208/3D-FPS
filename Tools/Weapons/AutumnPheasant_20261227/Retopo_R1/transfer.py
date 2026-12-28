"""4K per-corner tangent transfer, signed displacement, cavity and local occlusion."""
import sys,os,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths_r import *
sys.path.insert(0,str(W/'deps'))
os.environ['NUMBA_NUM_THREADS']='5'
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np,cv2
from numba import njit
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
cv2.setNumThreads(3)
N=4096
@njit
def raster(uv):
    ids=np.full((N,N),-1,np.int32)
    bc=np.zeros((N,N,3),np.float32)
    for i in range(len(uv)):
        a,b,c=uv[i]
        u,v=b-a,c-a
        det=u[0]*v[1]-u[1]*v[0]
        if abs(det)<1.e-10:continue
        for y in range(max(0,int(min(a[1],b[1],c[1]))),min(N,int(max(a[1],b[1],c[1]))+1)):
            for x in range(max(0,int(min(a[0],b[0],c[0]))),min(N,int(max(a[0],b[0],c[0]))+1)):
                dx=x+.5-a[0];dy=y+.5-a[1]
                s=(dx*v[1]-dy*v[0])/det
                t=(dy*u[0]-dx*u[1])/det
                if min(1-s-t,s,t)>=-1e-6:
                    ids[N-1-y,x]=i
                    bc[N-1-y,x,0]=1-s-t;bc[N-1-y,x,1]=s;bc[N-1-y,x,2]=t
    return ids.ravel(),bc.reshape((-1,3))
def dot(a,b):return np.einsum('ij,ij->i',a,b)
def unit(v):return v/np.maximum(np.sqrt(dot(v,v))[:,None],1e-15)
def curvature(v,f,n):
    # Signed mean bend in local tangent space with a soft limit on microscopic seams.
    out=np.zeros(f.shape,'f')
    for i in range(3):
        j=(i+1)%3
        e=v[f[:,j]]-v[f[:,i]]
        bend=dot(n[:,j]-n[:,i],e)/np.maximum(dot(e,e),.04)
        out[:,j]+=bend;out[:,i]+=bend
    av=np.bincount(f.ravel(),weights=out.ravel())/np.maximum(np.bincount(f.ravel()),1)
    return np.tanh(.62*av[f]).astype('f')
@njit(fastmath=True)
def rays(n,angle,step,count,d):
    for j in range(len(n)):
        x,y,z=n[j];sg=1. if z>=0 else -1.
        a=-1./(sg+z);b=x*y*a
        t=angle[j]+step*2.399963229728653
        frac=(step+.5)/count
        sx=np.cos(t)*np.sqrt(frac);sy=np.sin(t)*np.sqrt(frac);sz=np.sqrt(1-frac)
        d[j,0]=sx*(1.+sg*x*x*a)+sy*b+x*sz
        d[j,1]=sx*sg*b+sy*(sg+y*y*a)+y*sz
        d[j,2]=-sx*sg*x-sy*y+z*sz
def bake(key):
    begin=time.time()
    hi=dict(np.load(W/(key+'-hi.npz')));lo=dict(np.load(W/(key+'-lo.npz')))
    fr=dict(np.load(W/(key+'-frame.npz')))
    uv=np.load(W/(key+'-atlas.npy'))
    tri,weights=raster(uv*N)
    hits=np.nonzero(tri>=0)[0]
    print('projection',key,len(hits),flush=True)
    for a in (lo,hi):a['v']*=1000.
    mesh=EmbreeScene();data=TriangleMesh(mesh,hi['v'],hi['f'])
    curve=curvature(hi['v'],hi['f'],hi['n'])
    coords=lo['v'][lo['f']]
    # Heights span +/- 0.8 Blender millimetres on the existing game mesh.
    normal=np.full((N*N,3),128,'uint8');normal[:,2]=255
    ao=np.full(N*N,255,'uint8')
    cv=np.full(N*N,128,'uint8')
    height=np.full(N*N,32768,'uint16')
    valid=0;hist=np.zeros(802,'int64')
    count=24
    for start in range(0,len(hits),210000):
        px=hits[start:start+210000]
        i=tri[px];w=weights[px]
        def interp(q):return np.einsum('ij,ijk->ik',w,q[i])
        pt=interp(coords);n=unit(interp(fr['normal']))
        tang=interp(fr['tangent']);tang=unit(tang-dot(tang,n)[:,None]*n)
        by=np.cross(n,tang)*fr['bitangent_sign'][i,0]
        hn=n.copy();delta=np.full(len(i),1.01,'f');cvx=np.zeros(len(i),'f')
        # Pick the closest surface along both directions and reject a hit on
        # a neighbouring trim layer, rubber tread or another material.
        for flip in (1.,-1.):
            hit=mesh.run(pt,flip*n,output=1)
            j=hit['primID'];depth=hit['tfar']
            use=(j>=0)&(depth<np.abs(delta))&(depth<.8)&(hi['g'][j]==lo['g'][i])&(hi['mat'][j]==lo['mat'][i])
            u=hit['u'][use];v=hit['v'][use];jj=j[use]
            basis=np.column_stack([1-u-v,u,v])
            nn=unit(np.einsum('ij,ijk->ik',basis,hi['n'][jj]))
            take=dot(nn,n[use])>.62
            ids=np.flatnonzero(use)[take]
            hn[ids]=nn[take];delta[ids]=depth[ids]*flip
            cvx[ids]=dot(curve[jj],basis)[take]
        ok=delta<1.
        valid+=np.count_nonzero(ok);delta[~ok]=0
        hist+=np.bincount((np.abs(delta[ok])*1000).astype('i'),minlength=len(hist))
        projected=np.column_stack([dot(hn,tang),-dot(hn,by),dot(hn,n)])
        normal[px]=np.clip(np.rint(127.5+127.5*projected),0,255)
        cv[px]=np.clip(128+127*cvx,0,255)
        height[px]=np.clip(np.rint(32768+40959*delta),0,65535)
        startp=pt+delta[:,None]*n+hn*.045
        phi=(((px%N)*.754877666+(px//N)*.56984029)%1.*6.28318531).astype('f')
        d=np.empty_like(startp);dark=np.zeros(len(i),'f')
        reach=3.8 if key=='BL01' else 6.0
        for step in range(count):
            rays(hn,phi,step,count,d)
            dist=mesh.run(startp,d,dists=np.full(len(i),reach,'f'),query='DISTANCE')
            dark+=np.maximum(0.,1.-dist/reach)
        ao[px]=np.clip(np.rint(255.-255./count*dark),0,255)
        if start%2100000==0:print(key,round(100*start/len(hits)),round(time.time()-begin,1),flush=True)
    mask=(tri<0).reshape(N,N).astype('uint8')
    _,labels=cv2.distanceTransformWithLabels(mask,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    prefix=OUT/'Maps'/('T_725_'+key+'_')
    for name,image in [('DetailDX',normal),('Height16',height),('Curvature',cv),('AO',ao)]:
        # Dilation by closest occupied pixel, including outside seams and tiny caps.
        tex=image[hits][labels-1]
        if tex.ndim==3:tex=tex[:,:,::-1]
        if name=='AO':tex=cv2.bilateralFilter(tex,5,16,1.2)
        if not cv2.imwrite(str(prefix)+name+'.png',tex,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise IOError(name)
    rec=dict(size=N,covered=int(len(hits)),occupied=len(hits)/N**2,matched=int(valid),detail_coverage=valid/len(hits),
        displacement_p95_microns=int(np.searchsorted(hist.cumsum(),.95*valid)),rays=count,seconds=round(time.time()-begin,1))
    print(key,rec,flush=True);write(W/(key+'-bake.json'),rec)
for name in sys.argv[1:]:bake(name)
