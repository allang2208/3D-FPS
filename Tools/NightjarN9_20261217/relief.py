"""UV-resolved position, edge and local visibility fields for rigid surface groups."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['NUMBA_NUM_THREADS']='8'
from pathlib import Path
import json,sys,math,numpy as np,cv2
from numba import njit,prange
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
geo=job/'Tight'; info=json.loads((geo/'layout.json').read_text())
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
@njit(cache=True,fastmath=True)
def depth(pts,end):
    buf=np.full((end,end),-1.e5,np.float32)
    for k in range(len(pts)):
        a,b,h=pts[k,0];c,d,u=pts[k,1];e,f,v=pts[k,2]
        det=(c-a)*(f-b)-(d-b)*(e-a)
        if abs(det)<.000001:continue
        for y in range(max(0,int(min(b,d,f))),min(end,int(max(b,d,f))+1)):
            for x in range(max(0,int(min(a,c,e))),min(end,int(max(a,c,e))+1)):
                r=((x-a)*(f-b)-(y-b)*(e-a))/det;s=((y-b)*(c-a)-(x-a)*(d-b))/det
                if min(r,s,1-r-s)>=0:
                    buf[y,x]=max(buf[y,x],h+(u-h)*r+(v-h)*s)
    return buf
@njit(cache=True,parallel=True,fastmath=True)
def shadow(g,tag,buf,cam,sums,offset):
    for y in prange(N):
        for x in range(N):
            if tag[y,x,0]==0:continue
            nx,ny,nz=g[y,x,3],g[y,x,4],g[y,x,5]
            w=nx*cam[2,0]+ny*cam[2,1]+nz*cam[2,2]
            if w<.04:continue
            sums[y,x,1]+=w
            a=g[y,x,0]+nx*offset;b=g[y,x,1]+ny*offset;c=g[y,x,2]+nz*offset
            u=int(a*cam[0,0]+b*cam[0,1]+c*cam[0,2]+cam[0,3]+.5)
            v=int(a*cam[1,0]+b*cam[1,1]+c*cam[1,2]+cam[1,3]+.5)
            if u<0 or v<0 or v>=buf.shape[0] or u>=buf.shape[1]:continue
            z=a*cam[2,0]+b*cam[2,1]+c*cam[2,2]
            d=buf[v,u]-z
            if d>offset*.55:sums[y,x,0]+=w*min(1,13/(d+5))
def project(key):
    m=np.load(geo/(key+'.npz'))
    p=m['pos']
    uv=m['uv'].copy();uv[:,:,1]=1-uv[:,:,1]
    tex,tags=raster(p,uv*N-.5,m['normal'],m['part'],m['material'],curvature(p))
    print('UV field',key,flush=True)
    sums=np.zeros((N,N,2),'f');rays=48;end=2048
    for i in range(rays):
        z=2*(i+.5)/rays-1;r=math.sqrt(1-z*z);a=2.3999632*i
        view=np.array([r*math.cos(a),r*math.sin(a),z])
        u=np.array([-math.sin(a),math.cos(a),0.])
        M=np.stack([u,np.cross(view,u),view]).astype('f')
        proj=p@M.T
        box=proj[:,:,:2].reshape(-1,2)
        scale=(end-12)/np.ptp(box,axis=0).max();offset=6-box.min(0)*scale
        proj[:,:,:2]=proj[:,:,:2]*scale+offset
        M[:2]*=scale;cam=np.column_stack([M,np.array([*offset,0.],np.float32)])
        shadow(tex,tags,depth(proj,end),cam,sums,max(.095,1.5/scale))
    occ=sums[:,:,0]/np.maximum(.1,sums[:,:,1])
    ao=cv2.GaussianBlur(occ,(5,5),1.25)
    np.save(job/(key+'_visibility.npy'),ao.astype(np.float16))
    np.save(job/(key+'_fields.npy'),tex);np.save(job/(key+'_mats.npy'),tags)
    print('Visibility',key,flush=True)
if __name__=='__main__':
    for k in (sys.argv[1:] or info['groups']):project(k)
