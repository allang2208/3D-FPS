"""Anatomical index correction in an attached frame. Longitudinal stations follow the same skin vertices at all times."""
from base10 import *
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from contacts6 import project, W
from collision import envelope
import shell9
shell9.register()
ref_frame=600
chain=np.array([index['index_%02d_r'%k] for k in range(1,4)])
weight=wts[:,chain].sum(axis=1)
region=np.flatnonzero(weight>.006)
def axis(b):
    long=unit(b[chain[2],:3,3]-b[chain[0],:3,3])
    transverse=unit(np.cross(long,b[chain[0],:3,2]))
    return np.stack([transverse,long,np.cross(transverse,long)],1)
def gauss(t,u,w):return np.exp(-.5*((t-u)/w)**2)
def stations(p,b):
    return (p-b[chain[0],:3,3])@axis(b)
def deform_index(data,ids,strength=1.,bulk=1.,slope=.158):
    poses,points,props=data
    hand=points[ref_frame];neutral=poses[ref_frame]
    refaxis=axis(neutral)
    q=stations(hand[region],neutral);x,u,z=q.T
    # Retain a soft transition to the first web space. Avoid changing the adjacent digit.
    k=smooth(.055,.83,weight[region])*smooth(-.7,1.94,u)
    # Allocate the shortening between the three phalanges without squashing the nail bed.
    ctrl=[-4.,0.,1.9,4.08,5.65,6.67,7.75,8.45,9.28,10.47,12.]
    curve=PchipInterpolator(ctrl,[0.,0.,.128,.296,.49,.698,1.01,1.15,1.224,1.302,1.39])
    shift=curve(u)*strength
    # Thickness and side-to-side width have separate profiles. Emphasize the two knuckles,
    # taper into the middle shaft and retain the fleshy underside of the distal pad.
    xr=PchipInterpolator(ctrl,[0.,.012,.158,.196,.133,.142,.157,.149,.138,.123,.105])(u)*bulk
    zr=PchipInterpolator(ctrl,[0.,.025,.085,.105,.068,.080,.083,.065,.036,.053,.06])(u)*bulk
    centerx=np.interp(u,[0.,1.7,3.65,4.9,6.74,7.8,9.2,10.48],[.13,.175,.01,-.03,.05,-.01,-.18,-.244])
    centerz=np.interp(u,[0.,2.,4.,5.6,6.7,7.76,8.9,10.48],[0.,.025,.01,-.03,-.11,-.08,-.17,-.376])
    dx=(x-centerx)*xr
    dz=(z-centerz)*zr
    dorsal=smooth(-.17,.69,x-centerx)
    dx+=bulk*(.112*gauss(u,4.12,.47)+.057*gauss(u,7.05,.43))*dorsal
    dx-=bulk*(.048*gauss(u,2.17,.7)+.042*gauss(u,5.83,.58)+.097*gauss(u,9.52,.66))*(1.-dorsal)
    # Reduce the exaggerated wave through the distal segment and maintain tangency to the gun flank.
    dx+=-.086*gauss(u,6.69,.83)+.033*gauss(u,9.03,.83)+.050*gauss(u,4.12,.86)-slope*smooth(2.7,9.25,u)
    dz+=.05*gauss(u,6.6,.67)-.048*gauss(u,7.95,.37)+.024*gauss(u,9.45,.57)
    # Preserve nail end curvature. Corrective is transferred via joint rotations, never screen coordinates.
    delta=np.column_stack([dx,-shift,dz])*k[:,None]@refaxis.T
    blend=np.stack([1-smooth(3.3,5.3,u),smooth(3.3,5.3,u)-smooth(6.27,8.04,u),smooth(6.27,8.04,u)],axis=1)
    joints=poses[ids].copy();result=points[ids].copy();m=props[ids]
    activ=smooth(0.,21.,ids)*smooth(773.,743.,ids)
    for j in range(3):
        a=joints[:,chain[j],:3,:3]@neutral[chain[j],:3,:3].T
        vec=(delta*blend[:,j,None])@a.transpose(0,2,1)
        result[:,region]+=vec*activ[:,None,None]
    # Distinct knuckle centres. Match the bone locations to the new crease stations.
    for j,d in [(1,.296),(2,.402)]:
        dr=unit(poses[ids,chain[j],:3,3]-poses[ids,chain[j-1],:3,3])
        joints[:,:,:3,3][:,chain[j:]]-=(d*strength*activ[:,None]*dr)[:,None,:]
    for ii in range(0,len(ids),90):
        block=slice(ii,ii+90)
        src=result[block].copy()
        project(src,m[block],.060,(0,1,2,3,0,1),6)
        envelope(src,m[block],(0,1,3,0),.077)
        base=result[block]
        base[:,region]+=(src[:,region]-base[:,region])*smooth(.06,.56,weight[region])[None,:,None]
    mask=smooth(0.,21.,ids)*smooth(773.,743.,ids)
    for j in np.where(mask<.99999)[0]:
        result[j,region]+=(points[ids[j],region]-result[j,region])*(1.-mask[j])**4
    return result,joints
def source():
    a=np.load(w9/'inspect.npz')
    return a['bones'],a['p'],a['m']
if __name__=='__main__':
    data=source();b,p,m=data
    x,y=deform_index(data,np.arange(len(b)))
    np.savez(out/'inspect.npz',p=x,bones=y,m=m,contact=np.load(w9/'inspect.npz')['contact'])
