"""Screen post-pose arm offsets against captured third-person samples.

Only a rigid-link estimate: does not replace the UE reskin or run game code.
Use the optional gun_fit capture in ShotgunAttachmentAudit, then pass OutDir.
"""
import argparse
import struct
from pathlib import Path
import numpy as np
from numba import njit
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

@njit
def project(tri, precision):
    # xyz bounds of a player torso; store the same 3 projection ranges as UE.
    m = int(128 * precision)
    border = np.array([-64., -64., 50.])
    maps = np.empty((3, m, m, 2), np.float32)
    maps[:, :, :, 0] = 999
    maps[:, :, :, 1] = -999
    for i in range(3):
        u, v = (i + 1) % 3, (i + 2) % 3
        for j in range(len(tri)):
            a, b, c = tri[j]
            x, y = b[u] - a[u], b[v] - a[v]
            z, w = c[u] - a[u], c[v] - a[v]
            d = x * w - y * z
            if abs(d) < 1e-8:
                continue
            for h in range(max(0,int((min(a[u], b[u], c[u]) - border[u])*precision)), min(m,int((max(a[u], b[u], c[u])-border[u])*precision)+1)):
                for k in range(max(0,int((min(a[v], b[v], c[v])-border[v])*precision)),min(m,int((max(a[v], b[v], c[v])-border[v])*precision)+1)):
                    p = (h+.5)/precision + border[u]-a[u]
                    q = (k+.5)/precision + border[v]-a[v]
                    s = (p*w-q*z)/d
                    t = (x*q-y*p)/d
                    if s>=0 and t>=0 and s+t<=1.:
                        value = a[i]+s*(b[i]-a[i])+t*(c[i]-a[i])
                        maps[i,h,k,0]=min(maps[i,h,k,0],value)
                        maps[i,h,k,1]=max(maps[i,h,k,1],value)
    return border,maps

@njit
def depths(verts, border, maps, precision):
    result=np.zeros(len(verts))
    for j, vertex in enumerate(verts):
        value=999.
        for i in range(3):
            u, v = (i + 1) % 3, (i + 2) % 3
            h,k=int((vertex[u]-border[u])*precision),int((vertex[v]-border[v])*precision)
            if h<0 or k<0 or h>=maps.shape[1] or k>=maps.shape[2]:
                value=0
                break
            value=min(value,vertex[i]-maps[i,h,k,0],maps[i,h,k,1]-vertex[i])
            if value<=0:break
        result[j]=max(0.,value)
    return result

def read(file):
    with open(file,'rb') as f:
        nb,nt,nv,ir,il,t=struct.unpack('5if',f.read(24))
        bones=np.fromfile(f,'f4',17*12).reshape(17,4,3).astype(float)
        tri=np.fromfile(f,'f4',nt*9).reshape(nt,3,3)
        vertices=np.fromfile(f,'f4',nv*3).reshape(nv,3)
        groups=np.fromfile(f,'u1',nv)
    return t,bones,tri,vertices,groups

def step(a,b,v):
    u=np.clip((v-a)/(b-a),0,1)
    return u*u*(3-2*u)

def length(x):
    return np.linalg.norm(x,axis=-1)

def unit(x):
    return x/np.maximum(1e-9,length(x)[...,None])

def rotate(x, origin, new, a, b):
    u=unit(a)
    v=unit(b)
    r=unit(np.cross(u,v))*np.arccos(np.clip(u@v,-1,1))
    return Rotation.from_rotvec(r).apply(x-origin) + new

def inside(p,pad):
    x,y,z=np.moveaxis(p,-1,0)
    q=(x/(17.4+pad))**4+((y+1)/(np.where(y<0,20,15.5+4*step(0,20,-z))+pad))**4
    return np.maximum(0,np.minimum(np.minimum(z+41+pad,12+pad-z),(1-q**.25)*(16+pad)))

def solve(b,verts,groups,amount,advance):
    center=b[5,0]
    axes=b[5,[3,2,1]].copy()
    axes[0]*=-1
    joints=(b[[8,9,10,11,13,14,15,16],0]-center)@axes.T
    h,j,w,m=np.moveaxis(joints.reshape(2,4,3),1,0)
    old=h.copy()
    sign=np.array([-1,1])
    h[:,0]+=sign*np.clip(18.4-h[:,0]*sign,0,amount)
    h[:,1]+=np.clip(3.8-h[:,1],0,advance)
    d1=length(old-j)
    d2=length(w-j)
    pad=np.array([w,w+unit(m-w)*7])
    x,y,z=np.moveaxis(pad,-1,0)
    shift=max(0,np.max((1-step(14,25,abs(x)))*step(-49,-33,z)*(1-step(10,20,z))*step(-13,-1,y)*np.minimum(22+4*step(3,21,-z)-y,20)))
    fit=minimize(lambda d:d@d+16*max(0,shift-d[1])**2,np.zeros(3),constraints={'type':'ineq','fun':lambda d: .965*(d1+d2)-length(w+d-h)})
    goal=w+(fit.x if fit.success else 0.)
    out=[]
    def convert(k):
        A,B=d1[k],d2[k]
        axis=unit(goal[k]-h[k])
        dist=np.clip(length(goal[k]-h[k]),abs(A-B)+.05,(A+B)*.997)
        along=(A*A-B*B+dist*dist)/(2*dist)
        radius=np.sqrt(max(0,A*A-along*along))
        base=h[k]+axis*along
        wrist=h[k]+axis*dist
        u=j[k]-old[k]
        bend=unit(u-axis*(axis@u))
        pole=Rotation.from_rotvec(np.deg2rad(np.arange(-120,121,2))[:,None]*axis).apply(bend)
        P=base+pole*radius
        cost=15*np.maximum(0,12-P[:,0]*sign[k])**2+5*np.maximum(0,P[:,2]-h[k,2]+5)**2
        cost+=350*np.maximum(0,.53-(wrist-P)@unit(m[k]-w[k])/B)**2+92*(1-pole@bend)
        for t in np.arange(5)*.2:
            cost+=110*inside(P+(wrist-P)*t,5.3)**2+145*inside(h[k]+(P-h[k])*(.36+t*.72),5.8)**2
        elbow=P[cost.argmin()]
        upper=(verts[groups==2+k*2]-center)@axes.T
        lower=(verts[groups==3+k*2]-center)@axes.T
        hi=rotate(upper,old[k],h[k],u,elbow-h[k])
        lo=rotate(lower,j[k],elbow,w[k]-j[k],wrist-elbow)
        hand=((lower-w[k])@unit(w[k]-j[k]))>-1.
        lo[hand]=lower[hand]+wrist-w[k]
        out.extend([hi@axes+center,lo@axes+center])
    convert(0)
    convert(1)
    return out

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('folder',type=Path)
    cli.add_argument('--pattern',default='*')
    cli.add_argument('--precision',type=int,default=5)
    p=cli.parse_args()
    for file in sorted(p.folder.glob(p.pattern+'.bin')):
        t,b,tri,v,g=read(file)
        grid=project(tri,p.precision)
        variants=[[v[g==k] for k in range(2,6)]]+[solve(b,v,g,a,f) for a,f in [(4.8,5.),(6.,7.),(3.,3.)]]
        scores=[[round(float(depths(a,*grid,p.precision).max()),2) for a in group] for group in variants]
        print(file.stem,t,*scores,flush=True)

if __name__=='__main__':
    main()
