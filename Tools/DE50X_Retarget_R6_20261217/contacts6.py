"""Attachment-space contact pass over the retargeted poses. The animation clock and all actor matrices stay unchanged."""
from transfer import *
sys.path.append(str(here.parent/'DE50XReview_R51_20261217'))
from solve import correct,G,W,spread
from contact import report
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix,diags
from scipy.spatial import cKDTree
from numba import njit,prange
import time
grids=[]
for label in ['Display','Crown','Accent','Shell','Shell']:
    g=np.load((prior if label!='Shell' else old)/(label+'_grid.npz'))
    grids.append((g['sdf'],g['origin'],float(g['step'])))
def weights(*prefix):
    return wts[:,[k for k,s in enumerate(bones) if s.startswith(prefix)]].sum(1)
def weight(names):
    return wts[:,[index[k] for k in names]].sum(1)
def rigid(p,a):return np.einsum('fij,fvj->fvi',a,p)
def project(p,m,gap=.113,loops=(0,3,4,0),steps=8):
    for j in loops:
        h=inv(m[:,j]).astype('f')
        correct(p,right,h,*grids[j],G.indptr,G.indices,gap,steps)
def relax(p,fac,n):
    mask=fac.astype('f')[:,None]
    for i in range(len(p)):
        a=p[i]
        for _ in range(n):a+=mask*(W@a-a)
def prep(b,m):
    # Thumb/palm position correction from the current view-prop surface.
    # No phase-dependent control. Use a dilated contact envelope only where needed.
    p=deform(b)
    J=[index[n] for n in ['thumb_01_r','thumb_02_r','thumb_03_r']]
    idx=np.where(wts[:,J].sum(1)>.45)[0]
    loc=xform(p[:,idx],inv(m[:,0]))
    tx,ty,tz=loc.transpose(2,0,1)
    # A thumb does not slip to the opposite side of the grip.
    from scipy.ndimage import map_coordinates
    sdf,o,h=grids[0]
    d=map_coordinates(sdf,((loc-o)/h).transpose(2,0,1),order=1,mode='constant',cval=10.)
    offset=gaussian_filter1d(np.clip(.048-d.min(1),0.,1.48),1.4)
    for j,fac in zip(J,[.32,.65,1.]):
        b[:,j,:3,3]-=m[:,0,:3,0]*offset[:,None]*fac
    # Soft-tissue thickness differs between the project mesh and the supplied reference.
    # Separate the overlapping finger pads in each prop's local space, without editing their FK rotations.
    for j in [4,3]:
        for digit in ('index','middle','ring','thumb'):
            ix=np.array([index[digit+'_0'+str(k)+'_l'] for k in [1,2,3]])
            pos=xform(b[:,:,:3,3][:,ix],inv(m[:,j]))
            anchor=pos[:,1,0]
            act=smooth(4.2,2.65,np.abs(pos[:,1,1]))*smooth(-1.,.8,pos[:,1,2])*smooth(10.7,8.9,pos[:,1,2])
            extra=np.clip(2.25-abs(anchor),0,.71)*np.sign(anchor)*act
            extra=gaussian_filter1d(extra,1.55)
            b[:,:,:3,3][:,ix]+=m[:,j,:3,0][:,None]*extra[:,None,None]*np.array([.56,1.,.76])[None,:,None]
    # Clearance of the palm webbing on the rim is measured on both moving instances.
    return b
def padding(p,m):
    # Correction is defined only on palm webbing contacting a rim, in that rim's own coordinates.
    pad=spread(weight(['hand_l','index_metacarpal_l','middle_metacarpal_l','thumb_01_l','thumb_02_l','ring_metacarpal_l']),5)
    area=np.where(pad>.005)[0]
    for j in [3,4]:
        U=xform(p[:,area],inv(m[:,j]))
        X,Y,Z=U.transpose(2,0,1)
        h=Z-.239*Y
        influence=smooth(2.35,1.11,abs(X))*smooth(3.55,2.03,abs(Y))*smooth(2.00,.32,h)
        delta=-np.clip(h+.796,0,1.11)*influence*pad[None,area]
        p[:,area]+=m[:,j,:3,2][:,None,:]*delta[:,:,None]
def filter_surface(p,m):
    leftelbow=weight(['lowerarm_l','upperarm_twist_02_l','lowerarm_twist_02_l'])
    digits=weights('thumb','index','middle','ring','pinky')
    relax(p,spread(.47*leftelbow+.4*digits+.24*weight(['hand_r','hand_l','lowerarm_r'])),5)
    # Soften strong changes of the skinning frame where the original elbow folds.
    relax(p,spread(.49*leftelbow),18)
    padding(p,m)
    project(p,m,.082,(0,1,2,3,4,0,3,4),8)
    return p
def save(name,p,m,b):
    np.savez(work/(name+'.npz'),p=p.astype('f'),m=m,bones=b)
if __name__=='__main__':
    d=np.load(work/'FK.npz');m=d['m'];b=d['bones']
    b=prep(b,m);p=deform(b)
    print('skin',p.shape,flush=True)
    filter_surface(p,m)
    save('fit',p,m,b)
