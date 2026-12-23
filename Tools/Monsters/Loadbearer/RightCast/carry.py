"""Compact, damped chain and three-point rigid stone solver for the editable timing study."""
import numpy as np
def normal(v):
    return v/max(1.e-9,np.linalg.norm(v))
def frame(a,b):
    x=normal(a);z=normal(np.cross(x,b))
    return np.column_stack([x,np.cross(z,x),z])

def tether(pivot,rotation,grip,gripR,mount,tear,grab):
    n=len(grip)
    local=np.asarray(mount['stowed_local_cm'])
    eye=local[0]
    tip=np.array([-14.,10.,199.])
    root=np.array([35.,0.,28.])
    source=frame(tip-eye,root-eye)
    stoneP=pivot.copy();stoneR=rotation.copy()
    stowed=local@rotation.swapaxes(1,2)+pivot[:,None,:]
    live=grip+gripR@np.array(mount['grip_eye'])
    dists=mount['pitch_cm']
    heads=np.empty((n,8,4,4))
    heads[:]=np.eye(4)
    nodes=np.vstack([stowed[0],pivot[0]+rotation[0]@tip,pivot[0]+rotation[0]@root])
    vel=nodes*0.
    hand=live[0];oldEye=nodes[0].copy()
    spans=[(0,10,np.linalg.norm(tip-eye)),(0,11,np.linalg.norm(root-eye)),(10,11,np.linalg.norm(tip-root))]
    inv=np.array([1/36.]+[1/2.3]*8+[0.,1/20.,1/33.])
    dt=1/180.
    prior=None
    for f in range(n):
        if f==0:
            nodes[:10]=stowed[f]
            nodes[10]=pivot[f]+rotation[f]@tip;nodes[11]=pivot[f]+rotation[f]@root
        else:
            attached=f<=tear
            inv[0]=0 if attached else 1./36
            if f==tear+1:
                # Stored tension and the character's pull supply the initial impulse.
                vel[0]=[-665.,-183.,392.]
                vel[10]=[-409.,98.,162.]
                vel[11]=[-550.,-84.,305.]
            for sub in range(3):
                f0=(sub+1)/3
                prev=nodes.copy()
                nodes+=vel*dt+[0,0,-980.*dt*dt]
                if f<grab:
                    # A loose chain hung between a fixed eye and the keeper.
                    # The middle links must lag shoulder rotation even before release.
                    nodes[1:9]+=(stowed[f,1:9]-nodes[1:9])*26.*dt*dt
                nodes[9]=hand+(live[f]-hand)*f0
                if attached:
                    nodes[0]=oldEye+(stowed[f,0]-oldEye)*f0
                    nodes[10]=pivot[f]+rotation[f]@tip;nodes[11]=pivot[f]+rotation[f]@root
                for it in range(24 if f>=grab else 12):
                    for i in (range(8,-1,-1) if it%2 else range(9)):
                        d=nodes[i+1]-nodes[i]
                        step=d*(1-dists[i]/max(1.e-6,np.sqrt(d@d)))/(inv[i]+inv[i+1])
                        nodes[i]+=step*inv[i];nodes[i+1]-=step*inv[i+1]
                    if attached and f<grab and it%3==0:
                        localpos=(nodes[1:9]-pivot[f])@rotation[f]
                        localpos[:,0]=np.minimum(-61.,localpos[:,0])
                        nodes[1:9]=localpos@rotation[f].T+pivot[f]
                    if not attached:
                        # Keep the stone rigid, clear of the right hip and above the floor.
                        for i,j,L in spans:
                            d=nodes[j]-nodes[i]
                            step=d*(1-L/max(1.e-6,np.sqrt(d@d)))/(inv[i]+inv[j])
                            nodes[i]+=step*inv[i];nodes[j]-=step*inv[j]
                        for i,r in [(0,27.),(10,12.),(11,43.)]:
                            nodes[i,2]=max(r,nodes[i,2])
                            if nodes[i,2]<266.:
                                nodes[i,0]=min(-96.-r,nodes[i,0])
                        nodes[1:9,2]=np.maximum(nodes[1:9,2],8.)
                vel=(nodes-prev)/dt
                vel*=np.minimum(1.,1350./np.maximum(1.,np.linalg.norm(vel,axis=1)))[:,None]
                vel[1:9]*=np.exp(-4.1*dt)
                if not attached:
                    v=vel[[0,10,11]]
                    com=np.average(v,axis=0,weights=[36,20,33])
                    vel[[0,10,11]]=com*np.exp(-.64*dt)+(v-com)*np.exp(-3.15*dt)
                    for i,r in [(0,27.),(10,12.),(11,43.)]:
                        if nodes[i,2]<=r+.5:vel[i,:2]*=.83
            if not attached:
                A=frame(nodes[10]-nodes[0],nodes[11]-nodes[0])@source.T
                stoneR[f]=A;stoneP[f]=nodes[0]-A@eye
        oldEye=nodes[0].copy();hand=live[f]
        # Parallel transport prevents an axial flip at vertical crossover.
        span=normal(nodes[2]-nodes[0])
        ref=rotation[f,:,1] if prior is None else prior
        for i in range(8):
            z=normal(nodes[i+2]-nodes[i])
            y=normal(np.cross(z,ref));x=np.cross(y,z)
            ref=x
            if i==0:prior=x
            heads[f,i,:3,:3]=np.column_stack([x,y,z] if not i%2 else [y,-x,z])
            heads[f,i,:3,3]=nodes[i+1]
    return stoneP,stoneR,heads
