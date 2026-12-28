"""Orthographic drafting from triangle lists. Depth and surface IDs are shared by line and finish passes."""
from collections import defaultdict
import numpy as np
from numba import njit

# Rows map (x, y, z) to paper right, paper down, toward the eye. Third angle.
CAMERAS = dict(side=np.array([[-1,0,0],[0,0,-1],[0,1,0]]),
               top=np.array([[-1,0,0],[0,1,0],[0,0,1]]),
               front=np.array([[0,1,0],[0,0,-1],[1,0,0]]))


@njit
def raster(p, tri, ids, z, base):
    h,w = z.shape
    for i in range(len(tri)):
        a,b,c = tri[i]
        x,y,d = p[a]
        ux,uy,ud = p[b]-p[a]
        vx,vy,vd = p[c]-p[a]
        den = ux*vy-uy*vx
        if abs(den)<1e-9:
            continue
        x0=max(0,int(np.ceil(x+min(0.,ux,vx))))
        x1=min(w-1,int(np.floor(x+max(0.,ux,vx))))
        y0=max(0,int(np.ceil(y+min(0.,uy,vy))))
        y1=min(h-1,int(np.floor(y+max(0.,uy,vy))))
        for j in range(y0,y1+1):
            for k in range(x0,x1+1):
                u=((k-x)*vy-(j-y)*vx)/den
                v=((j-y)*ux-(k-x)*uy)/den
                if u>=-1e-7 and v>=-1e-7 and u+v<=1.0000001:
                    val=d+u*ud+v*vd
                    if val>z[j,k]:
                        z[j,k]=val
                        ids[j,k]=i+base


def edges(part, camera):
    """Weld UV duplicates for adjacency only. Ignore smooth facets inside each curved surface."""
    xyz,tri=part.p,part.tri
    a,b,c = xyz[tri].transpose(1,0,2)
    normals=np.cross(b-a,c-a)
    areas=np.linalg.norm(normals,axis=1)
    normals/=np.maximum(areas[:,None],1e-14)
    flipped=(normals*part.n[tri].mean(1)).sum(1)<0
    normals[flipped]*=-1
    eye=normals@camera[2]
    _,pick,weld=np.unique(np.round(xyz,6),axis=0,return_index=True,return_inverse=True)
    adj=defaultdict(list)
    for k,(a,b,c) in enumerate(weld[tri]):
        if areas[k]<1e-13:continue
        for u,v in ((a,b),(b,c),(c,a)):
            if u!=v:adj[(min(u,v),max(u,v))].append(k)
    out=[]
    for (u,v),links in adj.items():
        faces=eye[links]
        if faces.max()<-1e-6:continue
        if len(links)==1 or faces.min()<-1e-6:
            kind=0
        else:
            ang=min(float(normals[links[0]]@normals[b]) for b in links[1:])
            if ang>0.88295:continue
            kind=1 if ang<0.50 else 2
        out.append((pick[u],pick[v],kind))
    return np.asarray(out,np.int32)


@njit
def visible(z,ids,start,end,pa,pb):
    # Subpixel sampling. A background neighbour exposes the outer silhouette.
    dx,dy,dd=pb-pa
    n=max(1,int(np.ceil(1.55*np.hypot(dx,dy))))
    first=-1
    runs=[]
    for k in range(n+1):
        t=k/n
        x,y,d=pa[0]+dx*t,pa[1]+dy*t,pa[2]+dd*t
        px,py=int(np.floor(x)),int(np.floor(y))
        ok=False
        for row in (py,py+1):
            for col in (px,px+1):
                it=ids[row,col]
                if it<0 or z[row,col]<=d+(0.55 if start<=it<end else 0.20):
                    ok=True
                    break
            if ok:break
        if ok and first<0:first=k
        if first>=0 and (not ok or k==n):
            lo=max(0.,(first-.40)/n)
            hi=min(1.,(k+(.40 if ok else -.60))/n)
            if (hi-lo)*n>=1.28:
                runs.append((lo,hi))
            first=-1
    return runs


@njit
def shade(ids,z,points,normals,uv,tri,base,img,output,scale):
    """Interpolated vertex normals, BC3 albedo, studio reflection bands and contact shading."""
    h,w=ids.shape
    th,tw=img.shape[:2]
    for r in range(h):
        for c in range(w):
            k=ids[r,c]-base
            if k<0 or k>=len(tri):continue
            a,b,e=tri[k]
            ax,ay,_=points[a]
            bx,by,_=points[b]-points[a]
            ex,ey,_=points[e]-points[a]
            inv=1./(bx*ey-by*ex)
            u=((c-ax)*ey-(r-ay)*ex)*inv
            v=((r-ay)*bx-(c-ax)*by)*inv
            nx,ny,nz=normals[a]*(1.-u-v)+normals[b]*u+normals[e]*v
            norm=1./max(.00001,np.sqrt(nx*nx+ny*ny+nz*nz))
            nx*=norm
            ny*=norm
            nz=abs(nz*norm)
            x,y=uv[a]*(1.-u-v)+uv[b]*u+uv[e]*v
            x=x*tw-.5
            y=y*th-.5
            j,h0=int(np.floor(x)),int(np.floor(y))
            fx,fy=x-j,y-h0
            m=img[h0%th,j%tw]*(1-fx)*(1-fy)+img[h0%th,(j+1)%tw]*fx*(1-fy)
            m+=img[(h0+1)%th,j%tw]*(1-fx)*fy+img[(h0+1)%th,(j+1)%tw]*fx*fy
            wood=(m[0]-m[2])>10 and m[1]<121
            bright=m[1]>106
            light=.72+.47*max(0.,-.30*nx-.76*ny+.58*nz)+.16*max(0.,ny)
            aoi=0.
            for step in (0.00048,.0015,.0044):
                radius=max(1,int(scale*step))
                for i0,j0 in ((0,1),(0,-1),(-1,0),(1,0)):
                    rr,cc=r+i0*radius,c+j0*radius
                    if rr<0 or cc<0 or rr>=h or cc>=w:continue
                    diff=(z[rr,cc]-z[r,c])/radius
                    aoi+=max(0.,min(1.,diff*nz+(i0*ny+j0*nx)-.16))
            ao=1.-.045*aoi
            reflect=ny*nz*2
            band=np.exp(-((reflect+.69)/.21)**2)+.39*np.exp(-((reflect-.91)/.19)**2)
            rim=(1.-min(1.,nz))**3
            for channel in range(3):
                al=m[channel]
                tone=al*light
                if wood:
                    tone=al*1.26*light+7.+9*band+12*rim
                elif bright:
                    tone=al*(1.01-.13*ny)*(.97+.025*channel)+band*34+20*rim-16*max(0.,ny)
                else:
                    tone=al*light*1.40+(12+channel*4)*(light+.24)+(51+7*channel)*band+35*rim
                output[r,c,channel]=int(min(255.,tone*ao))
            output[r,c,3]=255


def project(parts,key,scale):
    cam=CAMERAS[key]
    dims=np.max(np.abs(np.vstack([p.p for p in parts])@cam.T),0)[:2]
    w,h=(np.ceil(dims*scale).astype(int)+9)*2
    center=np.array([w//2,h//2,0])
    ids=np.full((h,w),-1,np.int32)
    z=np.full((h,w),-1e9,np.float32)
    mapped=[]
    base=0
    for part in parts:
        vertices=part.p@cam.T*scale+center
        raster(vertices,part.tri,ids,z,base)
        mapped.append((part,base,vertices))
        base+=len(part.tri)
    contours=[]
    rgba=np.zeros((h,w,4),np.uint8)
    for part,base,vertices in mapped:
        shade(ids,z,vertices,part.n@cam.T,part.uv,part.tri,base,part.image,rgba,scale)
        for a,b,kind in edges(part,cam):
            pa,pb=vertices[a],vertices[b]
            for f,g in visible(z,ids,base,base+len(part.tri),pa,pb):
                xy=(pa[None,:2]+np.array([[f],[g]])*(pb-pa)[None,:2]-center[None,:2])/scale
                contours.append((part.key,int(kind),*xy.flatten().tolist()))
    return rgba,contours
