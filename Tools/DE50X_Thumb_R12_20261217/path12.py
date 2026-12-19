from hand12 import *
from scipy.spatial import ConvexHull
def hull(v):
    equations=ConvexHull(v).equations
    return np.unique(np.round(equations,6),axis=0)
# Real pad vertices and surface samples on the grip-facing edge.
distal=faces[(wts[faces,J3].min(1)>.45)]
pad=TIP[distal]
support=np.vstack([pad.mean(1),pad[:,0],(pad[:,1]+pad[:,2])*.5])
support=support[(support[:,0]<.35)&(support[:,1]>1.32)]
def tune_pose(i,theta):
    d=direction(i)
    f=Rotation.from_rotvec(np.outer([.70,1.,1.12],np.array([1.,0.,.29])*theta)).as_matrix()
    return chain(i,mv(f,d))
def solve_angle(i):
    # A one-dimensional search in joint angles, never a scale or thumb-root translation.
    control=lev['flat']+lev['track'][i]*lev['delta']
    eq=hull(control)
    def contact(rot):
        pts,Q=tune_pose(i,rot)
        tip=support@Q[2].T+pts[2]
        gap=np.min(np.max(tip@eq[:,:3].T+eq[:,3],axis=1))
        return gap
    lo=-.076;hi=.20
    if contact(lo)>.025:return lo
    for j in range(14):
        t=.5*(lo+hi)
        if contact(t)<.024:lo=t
        else:hi=t
    return hi
def offsets():
    x=np.zeros(len(M))
    for i in range(151,246):
        alpha=smooth(168,184,i)*smooth(227,210,i)
        v=solve_angle(i)
        x[i]=max(0.,v) if v>=0 else v*alpha
    # Ease into the solved arc during the approach and withdrawal.
    x=gaussian_filter1d(x,1.45)
    return x
if __name__=='__main__':
    k=offsets();np.save(root12/'angles.npy',k)
    print(np.degrees(k[150:245:3]).round(2))
    for i in [100,135,140,152,163,174,186,196,202,209,216,223,230,241,254,269]:
        pts,Q=tune_pose(i,k[i])
        tip=TIP[wts[:,51]>.64]@Q[2].T+pts[2]
        print(i,pts[2].round(2),tip.mean(0).round(2),np.round([sdf(tip,0).min(),sdf(xform(tip,inv(h[i]@M[i,1])),1).min()],2))
