"""V25 pendulum, inelastic topple and drag. No translation of the resting slab until the take-up frame."""
from rig import *
from scipy.optimize import brentq
def weapon(key):
    short=key=='StoneCheck'
    body,data,X=arms(key)
    B=chain_end(body)
    R=data['stoneR'].copy();P=data['stoneP']-shift
    E=P+R@eyelet
    # The resting stele uses the wide face. On lifting the heavy collar rolls
    # under the chain before joining the old overhead cast.
    A=home.copy()
    for i in range(0,43):
        yaw=yaw0-30*ramp(i,10,31)
        flip=turn([0,0,-180*(1.-ramp(i,22,49))])
        raised=R[i]@flip
        R[i]=mix(rest(yaw)[None],raised[None],np.array([ramp(i,18,35)]))[0]
        if i<14:
            v=A-B[i];r=np.sqrt(max(0,taut**2-v[2]**2))
            if norm(v[:2])>r:A[:2]=B[i,:2]+unit(v[:2])*r
            E[i]=A
        else:
            d=unit(curve(np.array([i]),[(13,*(A-B[13])),(19,-26,161,0),
                (24,-77,137,-33),(29,-119,97,-66),(35,-127,68,-91),
                (42,*(E[42]-B[42]))])[0])
            d=unit(d*(1.-ramp(i,29,42))+unit(E[i]-B[i])*ramp(i,29,42))
            z=max(support(R[i]),B[i,2]+taut*d[2])
            E[i]=np.r_[B[i,:2]+unit(d[:2])*np.sqrt(max(0.,taut**2-(z-B[i,2])**2)),z]
    for i in range(43,50):
        R[i]=R[i]@turn([0,0,-180*(1.-ramp(i,22,49))])
        z=max(support(R[i]),E[i,2])
        E[i]=np.r_[B[i,:2]+unit(E[i,:2]-B[i,:2])*np.sqrt(max(0.,taut**2-(z-B[i,2])**2)),z]
    # Choose the pivot plane from the grip at the instant the pull bites.
    # The target stays fixed while the collar falls. Rebound rotates about
    # the grounded edge and decays before the hand tightens the tether.
    anchor=P[plant]+R[plant]@pin
    def lying(theta):
        r=rest(theta)
        return np.r_[anchor[:2]+(r@(eyelet-pin))[:2],flat]
    pickup=107 if short else 101
    theta=brentq(lambda angle0:norm(lying(angle0)-B[pickup])-taut,
                 *( (87.,96.) if short else (105.,121.) ))
    parked=lying(theta)
    landing=rest(theta)
    rv=np.degrees(Rot.from_matrix(landing@R[plant].T).as_rotvec())
    for i in range(73,pickup+4):
        # Gravitational overturning accelerates into a second floor contact.
        t=min(1.,(i-72)/20.)
        tilt=.17*t+.83*t*t
        if i>92:tilt=1.-.044*np.sin(np.pi*min((i-92)/5.,1.))
        R[i]=turn(rv*tilt)@R[plant]
        E[i]=anchor+R[i]@(eyelet-pin)
        E[i,2]=support(R[i])+.65*np.sin(np.pi*np.clip((i-72)/5.,0,1))
    # A brief isometric effort after take-up. The shoulder starts the pull
    # against a motionless load before it overcomes static friction.
    S=loc(body,'upperarm_r');C=q(body,'clavicle_r')
    for i in range(81,120):
        goal=B[i].copy()
        if i>=pickup:
            u=ramp(i,pickup+3,pickup+10)
            goal=parked+unit(B[i]-parked)*(taut*(1.-u)+u*norm(B[i]-parked))
        ref=X[i].copy()
        def loss(x):
            U=turn(x[:3])@q(R0,'upperarm_r')[0]
            D=U@turn((x[3]-bend)*hinge)@turn(x[4]*unit(G))
            H=D@turn(x[5:])
            E1=S[i]+U@F
            grip1=E1+D@G+H@(gripOffset+40*basis[:,2])
            twist=angle(aim(C[i]@F,U@F)@C[i]@hinge,U@hinge)
            return np.r_[4*(grip1-goal),(x-ref)/[8,8,8,8,9,4,4,4],max(0,twist-31.5),
                         max(0,norm(x[5:])-15.),max(0,abs(x[4])-56.)]
        X[i]=least_squares(loss,ref,max_nfev=14).x
    apply(body,X)
    B=chain_end(body)
    direction=parked-B[pickup+3]
    phi=np.degrees(np.arctan2(direction[1],direction[0]))
    pull=track([(pickup+3,phi),(pickup+6,phi-4),(117,-83),(124,-117),(129,-158),
         (134,-202),(140,-241),(149,-265),(156,-270)])
    for i in range(pickup+4,N):
        # Pull around the outside of the body with the eye leading the
        # stone. A shortest-arc turn here crosses the links through the collar.
        yaw=theta+(360.+yaw0-theta)*ramp(i,pickup+3,148 if short else 151)
        R[i]=rest(yaw)
        a0=np.radians(pull[i]);h=np.sqrt(max(.1,taut**2-(flat-B[i,2])**2))
        dest=B[i,:2]+np.array([np.cos(a0),np.sin(a0)])*h
        u=ramp(i,124,151)
        coast=curve(np.array([i]),[(124,-285,2),(130,-305,132),(139,-233,234),
                     (146,-173,261),(153,*home[:2])])[0]
        E[i]=np.r_[(1.-u)*dest+u*coast,flat]
    P=E-R@eyelet
    return body,data,E,B,P,R,X,pickup
if __name__=='__main__':
    for key in ('StoneCast','StoneCheck'):
        body,data,E,B,P,R,X,pick=weapon(key)
        dist=norm(E-B)
        print(key,'tension',pick,'max',dist.max(),f[dist>taut+.05])
        for i in [8,12,14,18,22,28,34,73,75,77,80,84,88,92,95,101,107,112,116,121,125,130,136,142,150,156]:
            print(i,*np.r_[E[i],P[i]+R[i]@pin,dist[i]].round().astype(int))
