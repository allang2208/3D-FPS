"""UV-resolved position, edge and local visibility fields for rigid surface groups."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['NUMBA_NUM_THREADS']='8'
from pathlib import Path
import json,sys,math,numpy as np,cv2
from numba import njit,prange
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
geo=job; info=json.loads((geo/'layout.json').read_text())
N=4096
def curvature(P):
    n=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0])
    n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1.e-9)
    idx=np.unique(np.round(P.reshape(-1,3),4),axis=0,return_inverse=True)[1].reshape(-1,3)
    pairs={};curv=np.zeros((len(P),3),np.float32)
    for f,t in enumerate(idx):
        for j in range(3):
            v=(t[(j+1)%3],t[(j+2)%3])
            if v[::-1] in pairs:
                u,k=pairs[v[::-1]]
                size=min(1,math.sqrt(max(0,1-float(n[u]@n[f])))*1.29)
                if size<.086:continue
                if n[u]@(P[f,j]-P[u,(k+1)%3])>0:size=-size
                curv[f,j]=curv[u,k]=size
            else:pairs[v]=f,j
    return curv
@njit(cache=True,fastmath=True)
def raster(p,uv,norm,part,mat,edges):
    target=np.zeros((N,N,8),np.float32)
    tags=np.zeros((N,N,2),np.uint8)
    for k in range(len(p)):
        a,b=uv[k,0];c,d=uv[k,1];e,f=uv[k,2]
        det=(c-a)*(f-b)-(d-b)*(e-a)
        if abs(det)<1.e-7:continue
        heights=np.zeros(3)
        for j in range(3):
            edge=p[k,(j+1)%3]-p[k,(j+2)%3]
            base=p[k,j]-p[k,(j+2)%3]
            height=base-(base@edge)*edge/max(1.e-9,edge@edge)
            heights[j]=math.sqrt(height@height)
        for y in range(max(0,int(math.ceil(min(b,d,f)))),min(N,int(max(b,d,f))+1)):
            for x in range(max(0,int(math.ceil(min(a,c,e)))),min(N,int(max(a,c,e))+1)):
                j1=((x-a)*(f-b)-(y-b)*(e-a))/det;j2=((y-b)*(c-a)-(x-a)*(d-b))/det
                j0=1-j1-j2
                if min(j0,j1,j2)<-.0000003:continue
                tags[y,x,0]=part[k]+1;tags[y,x,1]=mat[k]
                for u in range(3):
                    target[y,x,u]=p[k,0,u]*j0+p[k,1,u]*j1+p[k,2,u]*j2
                    target[y,x,3+u]=norm[k,0,u]*j0+norm[k,1,u]*j1+norm[k,2,u]*j2
                for j,h in enumerate((j0,j1,j2)):
                    dist=h*heights[j]
                    if dist<1 and edges[k,j]!=0:
                        idx=6 if edges[k,j]>0 else 7
                        target[y,x,idx]=max(target[y,x,idx],abs(edges[k,j])*math.exp(-dist*6.7))
    return target,tags
sys.path.insert(0,str(tool.parents[1]/'SourceAssets/Super90ContactR9_20261008/pydeps'))
from igl import embree
def project(key):
    src=np.load(job/(key+'.npz'))
    p=src['pos']
    uv=src['uv'].copy();uv[:,:,1]=1-uv[:,:,1]
    tex,tags=raster(p,uv*N-.5,src['normal'],src['part'],src['material'],curvature(p))
    print('UV field',key,flush=True)
    # Integrate over the dry hemisphere in bind space. Ignore the removable top round as an occluder.
    all_parts=[]
    for label in info['groups']:
        d=np.load(job/(label+'.npz'))
        all_parts.append(d['pos'][d['material']!=12].reshape(-1,3))
    verts=np.asarray(np.vstack(all_parts),'d')
    tri=np.arange(len(verts),dtype=np.int64).reshape(-1,3)
    # Occlusion is low frequency. Interpolate visibility only between covered texels.
    mini=tex[1::3,1::3];mask=tags[1::3,1::3,0]>0
    hit=np.zeros(mask.shape,'f')
    v=mini[mask];n=np.array(v[:,3:6],'d');n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
    q=v[:,:3]+n*.50
    hit[mask]=embree.ambient_occlusion(verts,tri,np.ascontiguousarray(q),np.ascontiguousarray(n),72)
    blurred=cv2.GaussianBlur(hit,(3,3),.75)/np.maximum(.01,cv2.GaussianBlur(mask.astype('f'),(3,3),.75))
    result=cv2.resize(blurred,(N,N),interpolation=cv2.INTER_LINEAR)
    np.save(job/(key+'_visibility.npy'),result.astype('e'))
    np.save(job/(key+'_fields.npy'),tex);np.save(job/(key+'_mats.npy'),tags)
    print('Visibility',key,flush=True)
if __name__=='__main__':
    for k in (sys.argv[1:] or info['groups']):project(k)
