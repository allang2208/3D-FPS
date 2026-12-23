"""V9 forward cleave. Grounded step, delayed extension, blade-space targets. Units cm at 60 Hz."""
from types import SimpleNamespace
from chop import *
import lower as near
from power import profile
from scipy.sparse import diags,eye,kron,vstack
from scipy.optimize import least_squares
from scipy.ndimage import gaussian_filter1d
from Drag.arms import C

def author():
    # Both grip clips share the same first pose. Hold the oblique grip throughout the cut.
    wrist=np.load(out/'long_grip.npz')
    slide=np.minimum(np.clip(F-40,0,18),np.clip(147-F,0,18))
    use=slide>0
    for arr,key in [(offset,'centers'),(tool,'matrices'),(flex,'digits')]:
        arr[use]=wrist[key][slide[use]]
    tracks=SimpleNamespace()
    # Advance the right foot during the rise, transfer weight only after it lands.
    tracks.step=profile([(0,0,0,0),(59,0,0,0),(66,-4,-6,14),(72,-9,-34,23),
        (78,-8,-69,8),(81,-7,-76,0),(116,-7,-76,0),(121,-8,-70,7),
        (129,-8,-34,17),(135,-3,-6,7),(140,0,0,0),(192,0,0,0)])
    tracks.lead_foot=profile([(0,0,0,0),(58,0,0,0),(64,10,1,0),(73,-4,-2,4),
        (78,-5,-1,5),(81,0,0,5),(116,0,0,5),(123,7,-1,3),(134,3,1,0),(140,0,0,0),(192,0,0,0)])
    tracks.heel=power.heel+profile([(0,0,0,0),(70,0,0,0),(80,4,1,2),(89,13,2,4),
        (100,13,2,4),(113,6,0,2),(125,0,0,0),(192,0,0,0)])
    tracks.hip=power.hip+profile([(0,0,0,0,0,0,0),(47,0,0,0,0,0,0),
        (61,10,2,-8,0,0,-4),(68,11,-6,-5,0,0,-6),(74,1,-22,-7,0,0,-6),
        (80,-8,-38,-9,0,-1,-6),(85,-9,-48,-8,0,-1,-5),
        (92,-9,-58,-6,1,0,-4),(99,-8,-57,-6,1,0,-4),
        (111,-6,-45,-4,0,0,-3),(122,4,-24,-3,0,0,-4),
        (133,4,-4,1,0,0,-3),(144,0,0,0,0,0,0),(192,0,0,0,0,0,0)])
    tracks.torso=power.torso+profile([(0,0,0,0),(48,0,0,0),(64,-2,-3,-6),(75,-2,-2,-8),
        (82,-4,1,-2),(87,-6,3,4),(93,-4,3,5),(101,0,2,5),(112,0,1,2),
        (131,-2,-1,-3),(145,0,0,0),(192,0,0,0)])
    tracks.shoulder=power.shoulder+profile([(0,0,0,0),(49,0,0,0),(70,2,-5,-6),
        (79,0,-2,-2),(85,-3,6,6),(91,-6,12,11),(97,-4,9,10),(109,-3,6,7),
        (125,0,1,3),(141,0,0,0),(192,0,0,0)])
    tracks.brace=power.brace+profile([(0,0,0,0),(57,0,0,0),(72,9,-17,10),
        (83,7,-35,28),(89,3,-51,15),(94,-5,-67,0),(106,-6,-59,0),
        (123,2,-22,4),(141,0,0,0),(192,0,0,0)])
    tracks.head=power.head+profile([(0,0,0,0),(53,0,0,0),(74,2,0,6),
        (88,1,-2,-5),(97,2,-1,-4),(128,0,0,0),(192,0,0,0)])
    setup(tracks)
    return tracks

def guide():
    old=np.load(out/'near.npy')
    target=profile([(0,*old[0]),(49,*old[49]),(60,-68,-5,-14,26,-4,120,15),
        (69,-53,26,18,57,-12,145,13),(76,-49,39,30,61,-13,150,12),
        (80,-40,36,24,60,-12,149,11),(84,-31,24,11,43,-3,135,14),
        (87,-28,9,2,14,13,104,18),(89,-26,-7,1,-10,22,68,18),
        (91,-26,-19,4,-31,24,30,14),(93,-29,-23,3,-35,25,22,13),
        (98,-33,-22,5,-35,26,22,13),(107,-36,-19,6,-38,27,23,15),
        (116,-54,-12,-2,-35,17,35,20),(126,-80,-14,-24,-26,-10,50,18),
        (139,*old[139]),(192,*old[-1])])
    mix=pulse(40,56,128,147)[:,None]
    return old+mix*(target-old)

def optimize():
    # Near and far share poses up to the regrip and from the return to idle.
    seed=guide()
    start,stop=40,148
    shoulder=position(m,'upperarm_r')
    cl=direction(m,'clavicle_r')
    head=position(m,'head')
    mask=head+mv(direction(m,'head'),[0,-17,-7])
    stone=position(m,'stele');crown=position(m,'crown')
    full=pulse(83,89,95,111)
    unload=pulse(90,92,104,110)
    tall=pulse(61,72,80,87)
    descend=pulse(82,88,98,113)
    clip=lambda x:np.maximum(x,0.)
    def gap(p,a,b):
        ab=b-a
        t=(dot(p-a,ab)/dot(ab,ab)).clip(0,1)
        return norm(p-a-t[:,None]*ab)
    def penalty(q):
        u,v,s,e,w,h,g,R,axis,N=model(q)
        neutral=aim(mv(cl,u0),u)@cl
        roll=np.degrees(twist(u,mv(neutral,N0),N))
        pf=np.degrees(twist(v,N,mv(aim(mv(h,v0),v)@h,N0)))
        elbow=angle(u,v)
        bend=angle(v,mv(h,palm))
        dev=angle(s,v)-90
        bevel=R@near.rest[:,0]
        hub=g+axis*108
        edge=hub+bevel*61
        low=near.minimum(near.cut,R)+g[:,2]
        tail=near.minimum(near.butt,R)+g[:,2]
        reach=shoulder[:,1]-w[:,1]
        return np.column_stack([
            (q-seed)/[11.,8.,13.,9.,11.,8.,7.],
            roll/50.,clip(abs(roll)-41.)/1.6,
            pf/100.,clip(abs(pf)-100.)/1.5,
            clip(21.-elbow)/1.5,clip(elbow-108.)/2.,
            bend/32.,clip(bend-26.)/1.15,clip(np.abs(dev)-28.)/1.4,
            clip(5.-low)*.55*(1-unload),clip(4.-tail)*.80,
            (low-.25)*unload*1.4,
            (low-27.)*(F==91)/3.,(low-98.)*(F==90)/10.,
            (edge[:,0]+1.)*descend/4.,(edge[:,1]+403.)*unload/5.,
            (hub[:,0]+4.)*descend/16.,
            clip(abs(bevel[:,0])-.2)*descend*16.,
            clip(165.-reach)*full/3.,
            (elbow-28.)*full/4.,clip(280.+g[:,1])*full/5.,
            (e[:,1]-shoulder[:,1]+65.)*full/7.,
            clip(405.-g[:,2])*tall/8.,clip(490.-hub[:,2])*tall/8.,
            clip(68.-norm(head-e))/1.9,clip(68.-gap(mask,e,w))/1.6,
            clip(67.-gap(mask,g-axis*70.,g+axis*125.))/1.5,
            clip(82.-gap(hub,stone,crown))/2.,clip(70.-gap(edge,stone,crown))/2.,
            clip(105.-norm(g[:,:2]))/4.,
            clip(71.-gap(g-axis*57.,position(m,'pelvis'),position(m,'chest')))/2.,
            clip(82.-gap(hub,position(m,'pelvis'),position(m,'chest')))/3.,
            clip(48.-gap(position(m,'calf_r'),g-axis*58.,hub))/1.5,
            clip(40.-gap(position(m,'hand_l'),g-axis*58.,hub))/2.])
    size=seed.size
    D=[diags(coef,np.arange(len(coef))*7,shape=(size-7*(len(coef)-1),size))
       for coef in ((-1.,1.),(1.,-2.,1.),(-1.,3.,-3.,1.))]
    active=slice(start*7,stop*7)
    mask_j=vstack([kron(eye(n),np.ones((penalty(seed).shape[1],7))),*(abs(x) for x in D)],format='csr')[:,active]
    def residual(z):
        q=seed.copy().ravel()
        q[active]+=z
        return np.r_[penalty(q.reshape(n,7)).ravel(),.24*(D[0]@(q-seed.ravel())),1.15*(D[1]@q),2.05*(D[2]@q)]
    result=least_squares(residual,np.zeros((stop-start)*7),jac_sparsity=mask_j,max_nfev=64,ftol=1.e-6,diff_step=1.e-5)
    q=seed.copy()
    q[start:stop]+=result.x.reshape(-1,7)
    q+=pulse(39,43,144,148)[:,None]*(gaussian_filter1d(q,.45,axis=0)-q)
    u,_,_,_,_,_,g,R,_,_=model(q)
    height=g[:,2]-extent(R)
    dy=np.maximum(0.,.16-height)*pulse(40,43,145,147)
    dy+=np.minimum(0.,.16-height)*pulse(91,92,104,108)
    q[:,1]=np.degrees(np.arcsin((u[:,2]+dy/norm(L-U)).clip(-1.,1.)))
    return q

if __name__=='__main__':
    tracks=author()
    q=optimize()
    np.save(out/'q.npy',q)
    near.apply(q)
    near.follow(tracks.hip)
    np.save(out/'Reach.npy',near.finish())
    first,last=near.strike_path((87,93),'LoadbearerReachArc.inl')
    (out.parent/'Receipts/motion.json').write_text(json.dumps({'Reach':dict(frames=n,seconds=(n-1)/60,first=first,last=last)},indent=2))
    print('Baked Reach',first,last,flush=True)
