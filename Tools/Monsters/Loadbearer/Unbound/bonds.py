"""Two physical link systems. Apply the existing upper-arm chain after the arm motion."""
import numpy as np
from scipy.spatial.transform import Rotation as Rot
def swing(frames,sk):
    M={k:frames[:,i] for i,k in enumerate(sk)}
    a={k:np.array(v[1],float) for k,v in sk.items()}
    offsets=np.zeros((len(frames),3));f=np.arange(len(frames))
    def loc(k):return M[k][:,:3,:3]@a[k]+M[k][:,:3,3]
    def unit(x):return x/max(np.linalg.norm(x),1.e-8)
    def turn(a,b,limit=np.pi):
        v,w=unit(a),unit(b);ax=np.cross(v,w)
        return Rot.from_rotvec(unit(ax)*min(np.arctan2(np.linalg.norm(ax),v@w),limit)).as_matrix()
    def segment(p,a,b):
        d=b-a
        return a+d*np.clip((p-a)@d/max(.0001,d@d),0.,1.)
    def length_floor(origin,p,L,z,backup):
        x=origin+unit(p-origin)*L
        if x[2]<z:
            h=np.clip(z-origin[2],-L,L)
            d=np.r_[x[:2]-origin[:2],0.]
            if np.linalg.norm(d)<.0001:d=np.r_[backup[:2],0.]
            x=origin+unit(d)*np.sqrt(max(0.,L*L-h*h))+[0,0,h]
        return x

    # Arm chain. Two 120 Hz substeps for each 60 Hz source sample.
    names=[f'chain_{i:02d}' for i in range(1,6)]
    spans=np.array([sk[k][2]-a[k] for k in names])
    L=np.linalg.norm(spans,axis=1)
    guide=np.stack([*(loc(k) for k in names),loc(names[-1])+M[names[-1]][:,:3,:3]@spans[-1]],axis=1)
    parts=[(loc(A),loc(B),r) for A,B,r in [('pelvis','chest',58.),('thigh_l','calf_l',32.),
          ('calf_l','foot_l',26.),('thigh_r','calf_r',31.),('lowerarm_l','hand_l',27.)]]
    P=guide[0].copy();vel=np.zeros_like(P);h=1./120
    for i in f:
        anchor=P[0].copy()
        for sub in range(2):
            prev=P.copy()
            P[0]=anchor+(guide[i,0]-anchor)*((sub+1)/2.)
            acc=(guide[i,1:]-P[1:])*np.array([12.,12.,5.,5.,5.])[:,None]+[0.,0.,-980.]
            P[1:]+=vel[1:]*np.exp(-5.4*h)*h+acc*h*h
            for it in range(7):
                for j in range(1,6):
                    d=P[j]-P[j-1];diff=d-unit(d)*L[j-1]
                    weight=0 if j==1 else .6 if j==5 else .5
                    P[j-1]+=weight*diff;P[j]-=(1.-weight)*diff
                if it in (2,5,6):
                    for j in range(1,6):
                        for A,B,r in parts:
                            pivot=segment(P[j],A[i],B[i])
                            d=P[j]-pivot
                            if d@d<r*r:P[j]=pivot+unit(d)*r
                        P[j,2]=max(9.,P[j,2])
            for j in range(1,6):
                P[j]=length_floor(P[j-1],P[j],L[j-1],9.,guide[i,j]-guide[i,j-1])
                v=(P[j]-prev[j])/h
                vel[j]=unit(v)*min(1150.,np.linalg.norm(v))
                if P[j,2]<9.6:vel[j]*=np.array([1.,1.,0.])*np.exp(-18.*h)
        for j,k in enumerate(names):
            R=M[k][i,:3,:3]
            R=turn(R@spans[j],P[j+1]-P[j])@R
            M[k][i,:3,:3]=R
            M[k][i,:3,3]=P[j]-offsets[i]-R@a[k]
