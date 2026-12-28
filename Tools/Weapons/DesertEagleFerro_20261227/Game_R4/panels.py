"""Conformal side shells with crowned edges. Local authoring units are mm."""
from finish import *
from scipy.spatial import Delaunay, cKDTree
import shapely as sh
from math import pi,sin,cos
from collections import Counter
shape=Polygon([(-21.52,-14.65),(21.12,-14.65),(21.12,-87.95),(-21.52,-87.95)]).buffer(-4.15).buffer(4.15,quad_segs=14)
height=np.load(info/'relief.npy')
def board(q,z):
    return map_coordinates(height,[(z+95)*N/88-.5,(q+22)*W/44-.5],order=1,mode='nearest')
def boundary(distance,pitch):
    ring=shape.buffer(-distance).exterior
    return np.array([p.coords[0] for p in sh.line_interpolate_point(ring,np.arange(0.,ring.length,pitch))])
# Densify rows transversely to the two slow, curved bevels and six grip flutes.
outer=boundary(0.,.71)
pts=[outer]+[boundary(t,.81) for t in (.115,.25,.48,.89,1.33,1.7,1.98,2.29,2.74)]
x,y=np.meshgrid(np.arange(-19.,19.,1.46),np.arange(-84.6,-17.,1.39))
pp=np.stack((x.ravel(),y.ravel()),axis=1)
pts.append(pp[sh.contains_xy(shape.buffer(-3.12),*pp.T)])
# Trace a subset of the iso-contours for a modulated silhouette under a grazing light.
for cut in [.125,.21,.33,.43,.51]:
    contours,_=cv2.findContours((height>cut).astype('uint8'),cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)
    for contour in contours:
        p=contour.reshape(-1,2)[::31]*44/W-([22.,95.])
        sel=sh.contains_xy(shape.buffer(-3.05),*p.T)
        if len(p[sel]):pts.append(p[sel])
P=np.vstack(pts)
edges=cKDTree(P).query_pairs(.071,output_type='ndarray')
valid=np.ones(len(P),bool)
if len(edges):valid[np.maximum(edges[:,0],edges[:,1])]=False
P=P[valid]
tri=Delaunay(P).simplices
def body(kind,sg):
    raw=np.load(info/(kind+str(sg)+'.npy'))
    smooth=gaussian_filter(maximum_filter(raw,11),5.1)
    def locate(q,z):
        high=map_coordinates(smooth,[(z+91)*4,(q+26)*4],order=1,mode='nearest')
        if kind=='Stock':
            return np.maximum(17.53-.000079*(z+52)**2+.16*np.cos(q*.074),high+.158)
        return np.maximum(17.17-.000157*(z+49)**2-.00036*q*q,high+.142)
    q,z=P.T; field=locate(q,z)+board(q,z)
    # The skirt meets the frame of the host. There is no second floating backing plate.
    field[:len(outer)]=np.clip(map_coordinates(raw,[(z[:len(outer)]+91)*4,(q[:len(outer)]+26)*4],order=1,mode='nearest')-.18,14.8,16.17)
    zs=z.copy()
    qs=q.copy()
    if kind=='Stock':
        # Follow the longer factory thumb rest. The rear break drops away from the beavertail.
        mixz=np.clip((z+22.48)/7.83,0.,1.)
        mixz=mixz*mixz*(3-2*mixz)
        x=np.clip((q-6.25)/14.6,0.,1.)
        rise=16.4*(1.-x*x*(3.-2.*x))
        zs+=mixz*rise
        qs+=2.27*mixz*np.exp(-((q+20.)/5.)**2)
        field[0:len(outer)]=np.minimum(field[0:len(outer)],15.27)
    xyz=np.stack((sg*field,back(qs,zs),zs),axis=1)
    uv=np.stack(((q+22.)/44*.5+(0 if sg==1 else .5),1.-(z+95)/88),axis=1)
    verts=xyz.tolist();uvs=uv.tolist()
    faces=tri.tolist() if sg==1 else tri[:,::-1].tolist()
    # Two continuous radial wells. The driver recess is a real six-lobed cavity.
    def boss(q,z,k,big):
        base=locate(np.array([q]),np.array([z]))[0]
        scale=1. if big else .56
        detail=[(.02,.11,0),(.71,.12,0),(1.09,.16,.185),(1.10,.49,.185),(1.22,.66,.185),(1.58,.70,0),
                (2.69,.70,0),(2.93,.64,0),(3.05,.48,0),(3.16,.42,0),(3.25,.31,0),(3.34,.68,0),
                (3.52,.79,0),(3.83,.75,0),(3.99,.57,0),(4.07,.22,0),(4.11,-.22,0)]
        count=72;start=len(verts)
        for j,(r,h,wave) in enumerate(detail):
            for i in range(count):
                ang=2*pi*i/count
                radius=scale*(r+wave*cos(6*ang))
                verts.append((sg*(base+h),back(q,z)+radius*cos(ang),z+radius*sin(ang)))
                tu=(k+116*cos(ang)*j/16)/4096
                tv=1.-(143+116*sin(ang)*j/16)/4096
                uvs.append((tu+(.5 if sg<0 else 0),tv))
                if j:
                    l=start+(j-1)*count
                    ix=l+i;nx=l+(i+1)%count
                    a=[ix,ix+count,nx+count];b=[ix,nx+count,nx]
                    faces.extend([a,b] if sg>0 else [a[::-1],b[::-1]])
        for i in range(1,count-1):
            f=[start,start+i,start+i+1];faces.append(f if sg>0 else f[::-1])
    boss(9.,-68.,368,True);boss(-10.8,-26.,848,False)
    return np.array(verts),np.array(uvs),np.array(faces)
for k in ['Stock','Pyre']:
    a,b=[body(k,sign) for sign in [1,-1]]
    v=np.vstack((a[0],b[0]));uv=np.vstack((a[1],b[1]));f=np.vstack((a[2],b[2]+len(a[0])))
    np.savez(info/(k+'.npz'),v=v,f=f,uv=uv)
    print(k,len(v),len(f))
    # Reserved fastener swatches outside the main shells. Rolled lip, oxide well, brushed head.
    prefix='T_DE50_RedSpine_'+k+'_'
    for mode in ['BC','ORM','N_GL','N_DX','AO','Roughness','Metallic','Height']:
        path=tex/(prefix+mode+'.png')
        img=cv2.imread(str(path),cv2.IMREAD_UNCHANGED)
        for center in (368,848,2416,2896):
            y,x=np.mgrid[:280,:280]-140
            m=np.hypot(x,y)/116*16
            angle=np.arctan2(y,x)
            pat=[0.,2.4,3.,4.3,5.5,6.6,7.9,9.3,10.6,11.7,14.1,15.]
            metals=[19,21,28,69,88,70,66,20,34,159,125,53]
            rgb=np.array([np.interp(m,pat,metals)]*3).transpose(1,2,0)
            if k=='Pyre':
                rgb*=np.where(((m>11)&(m<14.8))[:,:,None],np.array([.41,1.05,1.48]),np.array([.85,.92,1.]))
            orm=np.stack((np.interp(m,pat,[95,95,166,220,230,247,245,120,148,244,235,156]),
                        np.where(m<3,124.,79.)+np.cos(128*angle)*4,np.where(m<3,105.,245.)),axis=2)
            region=img[3:283,center-140:center+140]
            if mode=='BC':region[:]=np.clip(rgb+np.sin(166*angle[:,:,None])*2.,0,255)
            elif mode=='ORM':region[:]=orm[:,:,::-1]
            elif mode in ('N_GL','N_DX'):region[:]=[255,128,128]
            elif mode=='Height':region[:]=np.interp(m,pat,metals)*126+30500
            else:region[:]=orm[:,:,['AO','Roughness','Metallic'].index(mode)]
        cv2.imwrite(str(path),img,[cv2.IMWRITE_PNG_COMPRESSION,2])
