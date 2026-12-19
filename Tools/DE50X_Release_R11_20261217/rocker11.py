from common11 import *
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
def build():
    obj=np.load(prior/'Display.npz')
    pts=obj['co'];f=obj['vi'][obj['tri']]
    i,j=f.ravel(),np.roll(f,1,axis=1).ravel()
    _,lab=connected_components(coo_matrix((np.ones(len(i)),(i,j)),shape=(len(pts),len(pts))),directed=False)
    ids=np.flatnonzero(np.isin(lab,[52,54]))
    if len(ids)!=358 or np.any(pts[ids,0]>-1):raise ValueError('R9 left control changed')
    sel=np.isin(f[:,0],ids)
    # The sculpt was nearly flush with the outer skin. Bring the pad clear of the side panel.
    old=pts[ids].astype(float)
    pivot=np.array([-1.615,39.791,-8.49])
    base=old.copy()
    w=smooth(39.56,35.84,base[:,1])
    base[:,0]-=w*(.67+.165*smooth(-1.42,-1.66,base[:,0]))
    base[:,0]-=.13*smooth(39.72,38.25,base[:,1])
    base[:,2]+=.015*w
    axis=np.array([-1.,0.,0.])
    lifted=(base-pivot)@Rotation.from_rotvec(axis*.153).as_matrix().T+pivot
    rest=np.zeros_like(pts);rest[ids]=base-old
    travel=np.zeros_like(pts);travel[ids]=lifted-base
    times=np.arange(409)
    track=1.-smooth(PRESS,CLICK,times)
    last=np.load(w9/'last.npz')['m']
    active=(inv(last[:,0])@last[:,1])[:,1,3]
    last_track=smooth(-5.75,-7.43,active)
    r=np.full(len(pts),-1,dtype=int);r[ids]=np.arange(len(ids))
    np.savez(root11/'lever.npz',ids=ids,flat=base,raised=lifted,offset=rest[ids],delta=travel[ids],track=track,last=last_track,faces=r[f[sel]],keep=f[~sel],old=old,pivot=pivot)
    print(len(ids),base.min(0),base.max(0),lifted.min(0),lifted.max(0))
    return base,lifted
if __name__=='__main__':build()
