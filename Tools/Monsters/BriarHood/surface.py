"""Orthographic mesh sheets and playback, in the same Y-up cm frame as the authoring solver."""
import numpy as np, cv2
from numba import njit
import trimesh as tm
from pathlib import Path

def load(path):
    m=tm.load(path,force='mesh',process=False)
    mat=m.visual.material
    uv=m.visual.uv.copy()
    uv[:,1]=1-uv[:,1]
    return [m.vertices.view(np.ndarray)*100,m.faces.view(np.ndarray).astype('i'),uv,np.asarray(mat.baseColorTexture)[:,:,:3].copy(), np.asarray(mat.normalTexture)[:,:,:3].copy(),np.asarray(mat.metallicRoughnessTexture)[:,:,:3].copy()]

def unit(a):
    return a/np.linalg.norm(a,axis=-1,keepdims=True)

def basis(direction,up=(0,1,0)):
    z=unit(np.array(direction,float));x=unit(np.cross(up,z))
    return np.column_stack((x,np.cross(z,x),z))

@njit(cache=True)
def draw(p,f,uv,d,tex,nmap,metal,dep,rgb,normal,mask,idx):
    h,w=dep.shape
    for i in range(len(f)):
        a,b,c=f[i]
        ax,ay,az=p[a];bx,by,bz=p[b];cx,cy,cz=p[c]
        x0=max(0,int(min(ax,bx,cx)));x1=min(w,int(max(ax,bx,cx))+1)
        y0=max(0,int(min(ay,by,cy)));y1=min(h,int(max(ay,by,cy))+1)
        if x0>=x1 or y0>=y1:continue
        bx-=ax;by-=ay;cx-=ax;cy-=ay;bz-=az;cz-=az
        det=bx*cy-by*cx
        if abs(det)<1.e-8:continue
        u,v=uv[a];bu=uv[b,0]-u;bv=uv[b,1]-v;cu=uv[c,0]-u;cv=uv[c,1]-v
        nx=by*cz-bz*cy;ny=bz*cx-bx*cz;nz=det
        norm=(1 if det>0 else -1)/np.sqrt(nx**2+ny**2+nz**2)
        nx*=norm;ny*=norm;nz*=norm
        tx=bx*cv-cx*bv;ty=by*cv-cy*bv;tz=bz*cv-cz*bv
        norm=(1 if bu*cv>cu*bv else -1)/np.sqrt(tx**2+ty**2+tz**2+1.e-16)
        tx*=norm;ty*=norm;tz*=norm
        sg=1 if (bu*cv-cu*bv)*det<0 else -1
        for y in range(y0,y1):
            for x in range(x0,x1):
                t=((x-ax)*cy-(y-ay)*cx)/det
                q=((y-ay)*bx-(x-ax)*by)/det
                if t< -0.00001 or q< -0.00001 or t+q>1.00001:continue
                z=az+t*bz+q*cz
                if z<=dep[y,x]:continue
                dep[y,x]=z
                if d:continue
                uu=(u+t*bu+q*cu)%1;vv=(v+t*bv+q*cv)%1
                mask[y,x]=idx
                for k in range(3):rgb[y,x,k]=tex[int(vv*tex.shape[0]),int(uu*tex.shape[1]),k]
                nm=nmap[int(vv*nmap.shape[0]),int(uu*nmap.shape[1])]
                a1=(float(nm[0])-128)*.006;b1=(float(nm[1])-128)*.006*sg
                fac=1/np.sqrt(1+a1*a1+b1*b1)
                normal[y,x,0]=(nx+tx*a1+(ny*tz-nz*ty)*b1)*fac
                normal[y,x,1]=(ny+ty*a1+(nz*tx-nx*tz)*b1)*fac
                normal[y,x,2]=(nz+tz*a1+(nx*ty-ny*tx)*b1)*fac
                normal[y,x,3]=metal[int(vv*metal.shape[0]),int(uu*metal.shape[1]),1]/255.
                normal[y,x,4]=metal[int(vv*metal.shape[0]),int(uu*metal.shape[1]),2]/255.

def render(models,center,direction,w,h,scale,up=(0,1,0)):
    cam=basis(direction,up);cam[:,1]*=-1
    dep=np.full((h,w),-1e6,'f')
    rgb=np.zeros((h,w,3),'f');norm=np.empty((h,w,5),'f');mask=np.zeros((h,w),'B')
    for j,(v,f,uv,tex,n,met) in enumerate(models):
        p=(v-center)@cam*scale+[w*.5,h*.5,0.]
        draw(p,f,uv,False,tex,n,met,dep,rgb,norm,mask,j+1)
    return dep,rgb,norm,mask,cam

def sheet(m,center,dirs,w,h,scale,grid=0):
    ims=[]
    for dr in dirs:
        z,rgb,n,mask,cam=render([m],center,dr,w,h,scale)
        n[mask==0]=0
        col=np.clip(rgb*(1.15+.65*np.maximum(0,n[:,:,:3]@unit(np.array([-.65,-.5,.7]))))[:,:,None]+np.maximum(0,n[:,:,2:3])**20*11,0,255).astype('B')
        col[mask==0]=[140,150,158]
        if grid:
            for i in range(-15,16):
                a=int(h/2+i*scale*grid);b=int(w/2+i*scale*grid)
                if 0<=a<h:col[a,:]=col[a,:]*.6+90
                if 0<=b<w:col[:,b]=col[:,b]*.6+90
        ims.append(col)
    return np.hstack(ims)[:,:,::-1]
