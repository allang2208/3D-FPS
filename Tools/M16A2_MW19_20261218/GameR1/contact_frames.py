"""Use the packaged V9 bind and actual imported left-hand bones to sample the lift."""
from measure import *
import os
dest=U/'Contact';dest.mkdir(exist_ok=True)
skin=np.load(Path(os.environ.get('FPS_WEAPON_ART','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/'M4A1_MW19_20261217/R8/Animation/Bind.npz')
v9=np.load(P/'Work/DE50XReview_R51_20261217/V9.npz')
faces=v9['vi'][v9['tri']]
weights=skin['weights']
verts=skin['vertices']
bind=skin['bind']
select=faces[(weights[:,5:25].sum(1)>.45)[faces].all(1)]
pts,tri=np.unique(select,return_inverse=True)
coeff=(weights[pts,:25,None]*np.column_stack((verts[pts],np.ones(len(pts))))[:,None,:]).reshape(len(pts),-1)
np.savez(dest/'skin.npz',coeff=coeff,tri=tri.reshape(-1,3))
F=np.diag([1.,-1.,1.,1.]);Z=np.diag([-1.,-1.,1.,1.])
indices=[0,1,2,3]+list(range(10,29));bl=[0,1,2,5]+list(range(6,25))
base=load('OT_base')['idle'][2][0]
origin=np.load(W/'Clips/OT/base/idle.npz')['bones'][0]
delta=np.transpose((F@base[indices]@F)[:,:3,:3],(0,2,1))@origin[bl,:3,:3]
def meshframes(v,f):
    group=v+'_'+f
    db=load(group)
    # Two incoming stride weights, two loop phases, authored 120Hz poses
    # plus the midpoints of the opening motion.
    w,phase,t=[x.ravel() for x in np.meshgrid([.36,1.],[0.,.25],np.unique(np.r_[np.arange(73)/120.,np.arange(1,59,2)/240.]),indexing='ij')]
    z=raise_pose(db,t,w,phase)
    gun=F@z[:,8]@F@Z
    h=F@z[:,indices]@F
    h[...,:3,:3]=h[...,:3,:3]@delta
    pose=np.broadcast_to(np.eye(4),(len(z),25,4,4)).copy()
    pose[:,bl]=h
    for j,d in [(3,1/3),(4,2/3)]:
        pose[:,j]=mix(pose[:,2]@m.inv(bind[2])@bind[j],pose[:,5]@m.inv(bind[5])@bind[j],np.full(len(z),d))
    skinmat=m.inv(gun)[:,None]@pose@m.inv(bind[:25])
    np.savez(dest/(group+'.npz'),pose=skinmat,t=t)
for v in variants:
    for f in families:meshframes(v,f)
print('M16 geometry',len(variants)*len(families))
