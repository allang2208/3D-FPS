"""201 only. Derive smooth display surfaces from the V5 charts and retain the approved rigid gold artwork."""
from pathlib import Path
import sys,json,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import art as a

batch='Arc201_20261217'
work=a.cache/batch
work.mkdir(exist_ok=True,parents=True)
# Retarget the illustration in the assembly's side-view frame. The top
# socket and image depth come from A40; its separate wide header is not
# a guide for either long edge of the visible transparent body.
from scipy.interpolate import UnivariateSpline
from scipy.ndimage import gaussian_filter1d
H=a.frame['idle']
Inv=np.linalg.inv(H)
Radius=396.
HalfSpan=50.7
Offset=68.
Sweep=1.035
Centre=-191.5-np.sqrt(Radius**2-Offset**2)
Top=float(a.v201[:,2].max()*1502.)
def rails(idx):
    q=a.pts[(a.comp==idx)&(a.pts[:,2]>18.8)]
    q=q[np.argsort(a.theta(q))].reshape(-1,2,3).mean(1)
    ang=a.theta(q)
    rr=a.rad(q)
    return UnivariateSpline(ang,gaussian_filter1d(rr,.7),s=.11,ext=3)
inner,outer=rails(101),rails(100)

def side_coords(v,long):
    r=a.rad(v); phi=a.theta(v)
    station=phi
    if long:
        base=np.linspace(0.,1.,1500)
        station=np.interp(phi,base+a.pitch*ramp(base),base)
    near=inner(station);far=outer(station)
    rho=Radius+HalfSpan*(2.*(r-near)/(far-near)-1.)
    # Start every art strip on the same horizontal datum and follow
    # concentric guide curves. Neither rail can reverse into a neck.
    advance=phi-np.arcsin((384.-a.cy)/r)
    th=np.arcsin(Offset/rho)+Sweep*advance
    return np.stack((Centre+rho*np.cos(th),Top+Offset-rho*np.sin(th)),axis=-1)

def shell(v,long):
    existing=a.transform_201(v)@H[:3,:3].T+H[:3,3]
    fitted=side_coords(v,long)
    existing[:,1:]=fitted/1502.
    return existing@Inv[:3,:3].T+Inv[:3,3]

def display_pair(q,long):
    p=q.reshape(-1,3)
    xy=p[:,:2]
    e=np.linalg.svd(xy-xy.mean(0),full_matrices=False)[2][0]
    e*=np.sign(e[0])
    basis=np.stack([e,[-e[1],e[0]]])
    local=xy@basis.T
    mid=(local.min(0)+local.max(0))*.5
    anchor=mid@basis
    anchor+=e*(448.6-a.rad(anchor))
    marks=np.stack((anchor,anchor+e*34.,anchor-e*34.))
    endpoints=side_coords(marks,long)
    tangent=endpoints[1]-endpoints[2]
    tangent/=np.linalg.norm(tangent)
    normal=np.array([tangent[1],-tangent[0]])
    ss=.897
    plane=endpoints[0]+ss*((local-mid)@np.stack((tangent,normal)))
    depth=(a.v201[:,0].min()+a.v201[:,0].max())*.5+p[:,2]*ss/1502.
    return np.column_stack((depth,plane/1502.))@Inv[:3,:3].T+Inv[:3,3]

def assemble(long,ps,gold,indices,cutoffs):
    parts=[];faces=[];offset=0
    for layer in [shell(np.round(ps.reshape(-1,3),5),long)]+[display_pair(gold[indices==k],long) for k in cutoffs]:
        xyz,idx=np.unique(layer.astype('f'),axis=0,return_inverse=True)
        parts.append(xyz);faces.append(idx.reshape(-1,3)[:,::-1]+offset)
        offset+=len(xyz)
    return np.concatenate(parts),np.concatenate(faces)

def ramp(angle):
    t=np.clip(((angle-a.seam)/a.pitch+3.36)/4.12,0,1)
    pad=.135
    return np.where(t<pad,t*t/(2*pad),np.where(t>1-pad,1-pad-(1.-t)**2/(2*pad),t-pad/2))/(1.-pad)

def long_skin():
    # A continuous longitudinal island across the longer body. The original
    # split-and-repeat added short inverted and very stretched UV triangles.
    keep=(a.fc<123)&(a.fc!=111)
    cont=np.isin(a.fc,[0,*range(4,12),50,*range(54,62),100,101,110])
    below=keep&~cont&(((a.pts[:,:2]-a.c)@a.normal)[a.fi].min(1)>0)
    ribbon=np.isin(a.fc,[20,21,22,23,70,71,72,73,106,107])
    shell,uv,ids=a.skin(False)
    shell=shell.copy()
    main=shell[:keep.sum()]
    main[below[keep]]=a.turn(main[below[keep]],a.pitch)
    select=cont[keep]
    old=main[select]
    alpha=ramp(a.theta(old))
    main[select]=a.turn(old,a.pitch*alpha)
    shell[keep.sum():]=a.turn(shell[keep.sum():],a.pitch)
    bands=ribbon[keep]
    return (np.concatenate([main,a.turn(a.order[ribbon],a.pitch),shell[len(main):]]),
            np.concatenate([uv[:len(main)],uv[:len(main)][bands],uv[len(main):]]),
            np.concatenate([ids[:len(main)],ids[:len(main)][bands],ids[len(main):]]))

def adaptive_shoulder(ps,uv,mats):
    # Subdivide longitudinal edges in the transition only, before its
    # non-linear mapping. Opposite loops share positions but retain their own UVs.
    base=a.fc[(a.fc<123)&(a.fc!=111)]
    select=np.zeros(len(ps),bool)
    select[:len(base)]=np.isin(base,[0,4,5,6,7,8,9,10,11,50,54,55,56,57,58,59,60,61,100,101])
    corners=np.concatenate([ps,uv],axis=2).astype(float)
    for _ in range(4):
        h=corners[:,:,1]; hn=np.roll(h,-1,axis=1)
        split=(select[:,None]&(np.maximum(h,hn)>395.)&(np.minimum(h,hn)<447.)&(np.abs(h-hn)>4.8))
        count=split.sum(axis=1)
        if not np.any(count):break
        added=[];slots=[]
        for idx in np.flatnonzero(count):
            p=corners[idx]; how=count[idx]
            if how==3:
                A,B,C=p;D=(A+B)*.5;E=(B+C)*.5;F=(C+A)*.5
                pieces=[(A,D,F),(B,E,D),(C,F,E),(D,E,F)]
            elif how==2:
                offset=int((np.argmin(split[idx])+1)%3)
                A,B,C=np.roll(p,-offset,axis=0);D=(A+B)*.5;E=(B+C)*.5
                if np.linalg.norm(A[:3]-E[:3])<=np.linalg.norm(C[:3]-D[:3]):
                    pieces=[(D,B,E),(A,D,E),(A,E,C)]
                else:pieces=[(D,B,E),(A,D,C),(D,E,C)]
            else:
                A,B,C=np.roll(p,-int(np.argmax(split[idx])),axis=0);D=(A+B)*.5
                pieces=[(A,D,C),(D,B,C)]
            added.extend(pieces);slots.extend([mats[idx]]*len(pieces))
        corners=np.concatenate([corners[count==0],np.array(added)])
        select=np.r_[select[count==0],np.ones(len(added),bool)]
        mats=np.r_[mats[count==0],np.asarray(slots,dtype=mats.dtype)]
    return corners[:,:,:3],corners[:,:,3:],mats

def export(long):
    ps,uv,mats=long_skin() if long else a.skin(False)
    ps,uv,mats=adaptive_shoulder(ps,uv,mats)
    cap=50 if long else 40
    gold,detail,indices,cutoffs=a.relief(cap,long)
    verts,faces=assemble(long,ps,gold,indices,cutoffs)
    coords=np.concatenate([uv,detail])[:,::-1,:]
    surface=np.concatenate([mats,np.full(len(indices),2,dtype='i')])
    levels=np.r_[np.zeros(len(ps)),indices]/64.
    key='SM_Polymer_201_'+('Long' if long else 'Standard')
    np.savez_compressed(work/(key+'.npz'),p=np.float32(verts),f=np.int32(faces),uv=np.float32(coords),m=np.int32(surface),level=np.float32(levels),capacity=np.int32(cap),thresholds=np.int32(cutoffs))
    print(key,'faces',len(faces),'charts',len(cutoffs))
if __name__=='__main__':
    for long in (False,True):export(long)
