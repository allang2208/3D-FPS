"""Readback diagnostic: camera approximation at lid-open / box seat. Does not alter game FOV."""
from skin import *
from numba import njit
from PIL import Image, ImageFont, ImageDraw
from functools import lru_cache
from project_arm import retreat
def frame(g,matched=True,seconds=None):
    # Approximate screen framing from the screenshot box edges, cover and palm.
    m=np.eye(4)
    if matched:
        m[:3,:3]=R.from_rotvec([-5.6,-4.,6.4],degrees=True).as_matrix()
        m[:3,3]=[.1,.15,.18]
    x=m@g
    reflect=np.diag([1.,-1.,1.,1.])
    state=reflect@x;state[...,:3,3]*=.01
    retreat(state,x,np.tile(np.eye(4),(len(g),1,1)),67. if matched else 75.,1812./1009. if matched else 16./9.,seconds)
    state[...,:3,3]*=100
    return reflect@state
@lru_cache(None)
def mesh(who='Jason'):
    raw=np.load(work/'assembly.npz')
    body,bf,deform=follower(who);gl,gf,glove=follower('BlueMage')
    p=raw['points']; n=len(p)
    use=~np.isin(raw['material'],[1,2])
    f=np.vstack((raw['faces'][use],bf+n,gf+n+len(body)))
    mat=np.r_[raw['material'][use],np.full(len(bf),1),np.full(len(gf),19)]
    bones=[idx(b) if b in names else -1 for b in raw['names']]
    a,b,c=raw['weights'].T
    a=a.astype(int);b=np.array(bones)[b.astype(int)]
    c/=np.bincount(a,c)[a]
    m=csr_matrix(((np.c_[p[a],np.ones(len(a))]*c[:,None]).ravel(),
        (a.repeat(4),(4*b[:,None]+np.arange(4)).ravel())),shape=(len(p),len(names)*4))
    def world(g):
        return np.vstack([m@((g@np.linalg.inv(bind))[:,:3].transpose(0,2,1).reshape(-1,3)),deform(g),glove(g)])
    # Weld the split normal fans on the body UV seam for smooth surface lighting.
    _,first,remap=np.unique(body.round(4),axis=0,return_index=True,return_inverse=True)
    f[mat==1]=n+first[remap[f[mat==1]-n]]
    return p,f,mat,world
@njit(cache=False)
def raster(p,f,ma,colors,visible,width,height,focus,x0,y0):
    canvas=np.empty((height,width,3),np.uint8);canvas[:]=np.array([93,112,128],np.uint8)
    depth=np.full((height,width),1.e6)
    x=x0+focus*p[:,0]/(-p[:,1]+1.e-8)
    y=y0+focus*p[:,2]/(p[:,1]+1.e-8)
    norm=np.zeros_like(p);shading=np.ones(len(p))
    for t in range(len(f)):
        if ma[t]!=1 and ma[t]!=19:continue
        a,b,c=f[t]
        u=p[b]-p[a];v=p[c]-p[a]
        n=np.cross(u,v)
        for j in (a,b,c):norm[j]+=n
    for j in range(len(p)):
        nx,ny,nz=norm[j]
        inv=1./np.sqrt(nx*nx+ny*ny+nz*nz+1.e-12)
        if nx*p[j,0]+ny*p[j,1]+nz*p[j,2]>0:inv*=-1.
        shading[j]=.66+.42*max(-.56,(-.56*nx+.35*ny+.75*nz)*inv)
    for t in range(len(f)):
        mat=ma[t]
        if not visible[mat]:continue
        a,b,c=f[t]
        if min(-p[a,1],-p[b,1],-p[c,1])<1.:continue
        x1=max(0,int(np.ceil(min(x[a],x[b],x[c]))));x2=min(width-1,int(max(x[a],x[b],x[c])))
        y1=max(0,int(np.ceil(min(y[a],y[b],y[c]))));y2=min(height-1,int(max(y[a],y[b],y[c])))
        if x1>x2 or y1>y2:continue
        bx=x[b]-x[a];by=y[b]-y[a];cx=x[c]-x[a];cy=y[c]-y[a]
        det=bx*cy-by*cx
        if abs(det)<1.e-8:continue
        u=p[b]-p[a];v=p[c]-p[a]
        nx=u[1]*v[2]-u[2]*v[1];ny=u[2]*v[0]-u[0]*v[2];nz=u[0]*v[1]-u[1]*v[0]
        inv=1./np.sqrt(nx*nx+ny*ny+nz*nz+1.e-12)
        if nx*p[a,0]+ny*p[a,1]+nz*p[a,2]>0:inv*=-1.
        light=.61+.48*max(-.49,(-.45*nx+.4*ny+.8*nz)*inv)
        for j in range(y1,y2+1):
            for i in range(x1,x2+1):
                dx=i-x[a];dy=j-y[a]
                l=(dx*cy-dy*cx)/det; r=(bx*dy-by*dx)/det
                if l<0 or r<0 or l+r>1:continue
                d=-1./((1-l-r)/p[a,1]+l/p[b,1]+r/p[c,1])
                if d>=depth[j,i]:continue
                depth[j,i]=d
                if mat==1 or mat==19:light=(1.-l-r)*shading[a]+l*shading[b]+r*shading[c]
                for k in range(3):canvas[j,i,k]=min(255,colors[mat,k]*light)
    return canvas
def picture(seq,js,role='reload',label='diagnostic',camera=(620,405,523,300,33),bare=False,who='Jason'):
    pts,faces,material,skin=mesh(who)
    colors=np.array([[83,89,92],[230,189,155],[230,189,155],[70,74,82],[52,55,63],[106,68,42],[98,64,39],[49,49,55],[75,78,79],[52,68,52],[46,50,51],[116,78,48],[52,68,52],[173,126,75],[187,108,69],[173,126,75],[75,78,79],[187,108,69],[83,89,92],[35,52,134]],float)
    start=54 if role=='reload_empty' else 0
    panels=[]
    for j in js:
        vis=np.ones(20,bool);vis[19]=not bare
        vis[[0,8,13,14]]=j<252 and not start;vis[9]=j<252
        vis[[12,15,16,17,18]]=j>=273
        row=[]
        for g in seq:row.append(raster(skin(g[j-start]),faces,material,colors,vis,*camera))
        panels.append(np.hstack(row))
    return np.vstack(panels)
