"""Offline counterpart of the mesh-space apron rest correction. No Chaos state is read."""
import numpy as np
from scipy.spatial.transform import Rotation

def support(frames,bind):
    names=list(bind)
    a=names.index('apron_01');b=names.index('apron_02')
    points=np.array([[-20.,21.,9.,1.],[-5.,27.,7.5,1.],[17.,40.,10.,1.],[-28.,14.,20.,1.]])
    corrected=frames.copy()
    bend=0.
    for i,frame in enumerate(frames):
        A=frame[a,:3]@np.r_[bind['apron_01'][1],1.]
        B=frame[b,:3]@np.r_[bind['apron_02'][1],1.]
        hem=points@frame[b,:3].T-B
        def turns(t):
            hi,lo=Rotation.from_euler('x',[[-.35*t],[-t]]).as_matrix()
            return hi,lo,A+hi@(B-A)
        def clearance(t):
            _,lo,p=turns(t)
            return p[2]+min(0.,(hem@lo[2]).min())
        required=0.
        if clearance(0.)<4.:
            small=0.;required=1.42
            for _ in range(8):
                mid=(small+required)*.5
                if clearance(mid)<4.:small=mid
                else:required=mid
        bend=max(required,bend-4.5/60.)
        if bend<=0:continue
        hi,lo,end=turns(bend)
        for j,r,p,prev in [(a,hi,A,A),(b,lo,end,B)]:
            corrected[i,j,:3,:3]=r@frame[j,:3,:3]
            corrected[i,j,:3,3]=p+r@(frame[j,:3,3]-prev)
    return corrected

def front_depth(points):
    side=np.clip((np.abs(points[:,0]+5.)-22.)/12.,0.,1.)
    return 105.-36.*side*side*(3.-2.*side)-points[:,2]
