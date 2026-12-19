"""Solve the smallest additional pitch needed for continuous mesh contact.
The solver rotates the FK chain; it never adds a tip translation or a length correction.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from pairs6 import *
from mathutils import Matrix
d=np.load(out/'test.npz');p=d['p'];b=d['bones'];m=d['m']
lever=np.load(out/'lever.npz')
sel=weights[:,np.where(skin['names']=='thumb_03_r')[0][0]]
use=right[sel[right].max(1)>.28];ids,tri=np.unique(use,return_inverse=True);tri=tri.reshape(-1,3)
solve=np.zeros(len(p))
for i in range(158,247):
    mech=lever['flat']+lever['track'][i]*lever['delta']
    test=mk(mech,lever['faces'])
    co=transform(p[i,ids],np.linalg.inv(m[i,0]))
    pivot=np.linalg.inv(m[i,0])@b[i,49]
    def check(a):
        A=np.array(Matrix.Rotation(a,3,(1.,0.,.29)))
        new=(co-pivot[:3,3])@A.T+pivot[:3,3]
        return bool(mk(new,tri).overlap(test))
    lo=-.035;hi=.095
    if not check(lo) or check(hi):continue
    for j in range(12):
        mid=(hi+lo)*.5
        if check(mid):lo=mid
        else:hi=mid
    solve[i]=hi
np.save(out/'delta.npy',solve)
print('target adjustment',np.degrees(solve[166:231]).round(2))
