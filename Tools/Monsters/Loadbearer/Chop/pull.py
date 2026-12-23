"""V12 ground hook. Branch from the planted long cleave; draw back through the right flank."""
from reach import *
import reach
from scipy.interpolate import PchipInterpolator

LAND=93
f=F-LAND
def keyed(seq,keys):
    keys=np.array([(0,*seq[LAND]),*keys,(99,*seq[-1])],float)
    motion=seq.copy()
    motion[LAND:]=PchipInterpolator(keys[:,0],keys[:,1:],axis=0)(f[LAND:])
    return motion
def gate(i,j,k,l):return smooth((f-i)/(j-i))*smooth((l-f)/(l-k))
def tracks_for_pull():
    trk=reach.author()
    # Take the weight on the rear leg before the forward toe releases. The planted
    # feet can pivot but the root and the gameplay capsule remain stationary.
    trk.hip=keyed(trk.hip,[
        (3,-3,-74,-29,8,1,20),(8,-6,-56,-19,3,-2,12),
        (13,-6,-25,-9,-2,-4,-6),(19,-9,1,-4,-4,-4,-25),
        (26,-13,12,-9,-1,-1,-34),(32,-11,11,-13,3,2,-32),
        (45,-6,7,-9,2,2,-22),(56,0,5,-6,1,0,-11),
        (66,3,3,-4,0,1,-5),(79,1,2,-6,1,1,-3),(89,0,0,-2,0,0,-1)])
    trk.step=keyed(trk.step,[(10,-7,-76,0),(15,-9,-68,15),(18,-11,-57,23),
        (22,-12,-32,21),(27,-8,-7,9),(31,-2,0,0),(48,0,0,0)])
    trk.lead_foot=keyed(trk.lead_foot,[(11,0,0,5),(16,10,-1,3),
        (21,6,0,-2),(28,-4,0,-7),(31,0,0,-7),(53,0,0,0)])
    trk.heel=keyed(trk.heel,[(4,29,2,20),(13,8,0,7),(20,0,0,0),(45,0,0,0)])
    trk.torso=keyed(trk.torso,[
        (4,4,-2,16),(9,-2,-4,12),(14,-10,-5,3),(21,-12,-4,-15),
        (28,-6,-1,-24),(36,0,3,-23),(50,2,3,-15),
        (61,-2,2,-7),(72,-1,0,-4),(87,1,0,-2)])
    trk.shoulder=keyed(trk.shoulder,[
        (4,-2,18,23),(10,-4,16,17),(16,-4,14,0),(22,-1,13,-9),
        (30,4,12,-12),(40,2,8,-6),(53,0,6,-2),(72,0,4,-1),(88,0,1,0)])
    trk.head=keyed(trk.head,[
        (6,-4,3,-21),(13,3,1,-2),(22,7,-1,21),(30,4,-3,32),
        (42,1,0,25),(56,-4,1,13),(76,0,0,5),(91,1,0,0)])
    trk.brace=keyed(trk.brace,[
        (6,40,-76,1),(12,37,-61,13),(21,13,-56,35),(31,-17,-57,41),
        (41,-10,-41,29),(54,4,-15,12),(69,1,4,1),(82,0,0,0)])
    # Positive power grip through every hit sample. Only move the palm after the axe
    # has cleared the lead foot. Reverse the existing staggered finger track on the flank.
    shift=np.clip(f-19,0,18)
    turn=np.clip(f-37,0,34)
    wrist=np.load(out/'long_grip.npz')
    for arr,key in [(offset,'centers'),(tool,'matrices'),(flex,'digits')]:
        arr[LAND:]=wrist[key][18-shift[LAND:]]
        arr[f>=37]=swap[key][34-turn[f>=37]]
    setup(trk)
    return trk

def path():
    original=np.load(out/'forward.npy')
    return keyed(original,[
        (3,-35,-18,-2,-28,32,23,28),
        (7,-47,-8,8,-28,37,26,28),
        (12,-79,4,20,-29,46,26,26),
        (16,-107,12,4,-34,36,27,24),
        (20,-135,15,-29,-38,7,18,21),
        (26,-166,18,-79,-42,-39,19,18),
        (31,-176,19,-108,-44,-61,19,18),
        (37,-170,17,-112,-44,-65,14,19),
        (44,-159,17,-97,-52,-39,9,20),
        (54,-136,13,-76,-62,-10,6,24),
        (63,-126,8,-68,-62,12,10,22),
        (72,-144,5,-75,-54,13,10,19),
        (84,-161,5,-72,-50,9,12,17),(96,*original[-1])])

def describe(q,trk):
    u,v,s,e,w,h,g,R,axis,N=model(q)
    cl=direction(m,'clavicle_r')
    roll=np.degrees(twist(u,mv(aim(mv(cl,u0),u)@cl,N0),N))
    pf=np.degrees(twist(v,N,mv(aim(mv(h,v0),v)@h,N0)))
    edge=g+axis*108+(R@near.rest[:,0])*61
    bottom=g[:,2]-extent(R)
    print('frame / hand / hub / cutting edge / flexion, wrist, roll, pronation, floor')
    for j in (0,3,6,8,10,12,14,16,18,20,23,26,30,33,37,40,45,49,54,59,65,71,78,85,94,99):
        i=LAND+j
        print(j,*np.r_[g[i],g[i]+axis[i]*108,edge[i],angle(u,v)[i],angle(v,mv(h,palm))[i],roll[i],pf[i],bottom[i]].round().astype(int))
    for side in ['r','l']:
        leg=trk.lead_foot if side=='r' else trk.heel
        toe='ball_'+side;foot='foot_'+side
        ankle=p0(toe)+mv(rot(leg),p0(foot)-p0(toe))
        ankle[:,2]+=leg[:,0]*.078
        if side=='r':ankle+=trk.step
        d=norm(position(m,foot)-ankle)[LAND:]
        print('ankle target',side,d.max(),d.argmax())

def solve():
    q0=path()
    shoulder=position(m,'upperarm_r')
    clav=direction(m,'clavicle_r')
    head=position(m,'head')
    knee=position(m,'calf_r');hip=position(m,'thigh_r')
    shin=position(m,'foot_r')
    chest=position(m,'chest');pelvis=position(m,'pelvis')
    active=gate(0,2,73,83)
    pull=gate(0,3,14,20)
    whip=gate(14,21,35,45)
    exchange=gate(35,44,58,69)
    # The inside hook moves toward the victim first, then outside the leading knee.
    goal=keyed(np.zeros((n,3)),[(1,-3,-415,1),(4,-6,-405,6),(8,-12,-357,25),
        (12,-21,-276,47),(15,-49,-206,57),(18,-117,-130,61),
        (21,-209,-59,68),(26,-285,54,76),(32,-293,163,72),
        (38,-274,180,57),(48,-246,126,34),(56,-230,141,22),
        (66,-201,169,15),(74,-175,156,1),(85,-149,145,0)])
    goal[LAND]=[-2,-417,1]
    weights=gate(0,2,19,24)
    clip=lambda x:np.maximum(x,0.)
    def gap(p,a,b):
        ab=b-a
        t=(dot(p-a,ab)/dot(ab,ab)).clip(0,1)
        return norm(p-a-t[:,None]*ab)
    def penalty(q):
        u,v,s,e,w,h,g,R,axis,N=model(q)
        neutral=aim(mv(clav,u0),u)@clav
        roll=np.degrees(twist(u,mv(neutral,N0),N))
        pf=np.degrees(twist(v,N,mv(aim(mv(h,v0),v)@h,N0)))
        elbow=angle(u,v)
        bend=angle(v,mv(h,palm))
        dev=angle(s,v)-90
        bevel=R@near.rest[:,0]
        hub=g+axis*108
        edge=hub+bevel*61
        inner=g+axis*68+bevel*42
        low=near.minimum(near.cut,R)+g[:,2]
        tail=near.minimum(near.butt,R)+g[:,2]
        return np.column_stack([
            (q-q0)/[12.,10.,14.,10.,12.,9.,9.],
            roll/52.,clip(abs(roll)-42.)/1.6,
            pf/105.,clip(abs(pf)-101.)/2.,
            clip(23.-elbow)/2.,clip(elbow-107.)/2.,
            bend/35.,clip(bend-26.)/1.4,clip(np.abs(dev)-29.)/1.5,
            clip(2.*active-low)*1.25,clip(3.*active-tail)*1.1,
            (edge-goal)*weights[:,None]/[5.,10.,8.],
            clip(27.-low)*whip/5.,(low-7.)*exchange/5.,
            (hub[:,1]-goal[:,1])*whip/17.,
            clip(96.-hub[:,1])*exchange/8.,
            clip(123.-g[:,1])*whip/9.,
            clip(g[:,0]+175.)*(whip+exchange)/5.,
            clip(55.-norm(e-head))/2.,clip(64.-gap(head,e,w))/1.7,
            clip(68.-gap(head,g-axis*60.,hub))/1.5,
            clip(67.-gap(g-axis*57.,pelvis,chest))/2.,
            clip(58.-gap(g,pelvis,chest))/1.2,clip(92.-gap(hub,pelvis,chest))/2.,
            clip(49.-gap(knee,g-axis*57.,hub))/1.5,
            clip(47.-gap(hip,g-axis*57.,hub))/1.5,
            clip(38.-gap(shin,g-axis*57.,hub))/1.4,
            clip(44.-gap(inner,hip,knee))/1.4,clip(44.-gap(inner,knee,shin))/1.4,
            clip(34.-gap(position(m,'hand_l'),g-axis*58.,hub))/2.])
    # Fit only the new piece, locking the exact V9 touchdown and the idle boundary.
    size=q0.size
    D=[diags(coef,np.arange(len(coef))*7,shape=(size-7*(len(coef)-1),size))
       for coef in ((-1.,1.),(1.,-2.,1.),(-1.,3.,-3.,1.))]
    use=slice((LAND+1)*7,(n-1)*7)
    jac=vstack([kron(eye(n),np.ones((penalty(q0).shape[1],7))),*(abs(x) for x in D)],format='csr')[:,use]
    def residual(z):
        q=q0.copy().ravel()
        q[use]+=z
        return np.r_[penalty(q.reshape(n,7)).ravel(),.26*(D[0]@(q-q0.ravel())),1.5*(D[1]@q),2.85*(D[2]@q)]
    solution=least_squares(residual,np.zeros(q0.ravel()[use].size),jac_sparsity=jac,max_nfev=56,ftol=1.e-6,diff_step=1.e-5)
    q=q0.copy()
    q.ravel()[use]+=solution.x
    u,_,_,_,_,_,g,R,_,_=model(q)
    low=g[:,2]-extent(R)
    lift=(np.maximum(.16-low,0.)-np.maximum(low-.16,0.)*smooth((f-71.)/9.))*gate(0,1,92,99)
    q[:,1]=np.degrees(np.arcsin((u[:,2]+lift/norm(L-U)).clip(-1.,1.)))
    return q

def export(tracks,q):
    near.apply(q)
    lag=profile([(0,0,0,0),(93,0,0,0),(101,7,-3,6),(113,10,4,19),
                 (122,-5,6,14),(137,-4,-1,-9),(151,1,-2,4),(164,0,0,0),(192,0,0,0)])
    near.follow(tracks.hip,.7*lag,lag)
    original=np.load(out/'Reach.npy')
    seq=near.finish()[LAND:].copy()
    seq[0]=original[LAND]
    seq[-1]=original[-1]
    np.save(out/'Pullback.npy',seq)
    # On the way out the shaft can touch a victim. On the pull only the solid head
    # and cutting lip can catch them. Slots 0/1 are the inner hook and its base.
    anchors=[]
    for y in [66.,78.,108.,143.]:
        band=near.raw[np.abs(near.raw[:,1]-y)<3.]
        anchors.append(band[np.argmax(band[:,0])])
    points=np.array([anchors[0],[0.,73.,0.],[0.,108.,0.],*anchors[1:]])@near.rest.T
    poses=seq[:,names.index('grip_r')]
    data=[]
    first,last=3,21
    for j in range(first,last+1):
        r=poses[j,:3,:3]
        world=(points+a['grip_r'])@r.T+poses[j,:3,3]
        data.append(world[:,[1,0,2]]*[-1,-1,1]-[0,0,124.15])
    lines=['// Generated by Chop/pull.py. Actor space, cm. Hook and blade only, 60 Hz.',
        f'constexpr int32 FirstSample={first};','static const FVector Path[][6]={']
    for row in data:
        lines.append('    {'+', '.join('FVector(%.3f,%.3f,%.3f)'%tuple(v) for v in row)+'},')
    (out/'LoadbearerPullbackArc.inl').write_text('\n'.join(lines+['};','']))
    (out/'arc.json').write_text(json.dumps(np.round(data,3).tolist()))
    (out.parent/'Receipts/motion.json').write_text(json.dumps(dict(Pullback=dict(
        frames=len(seq),seconds=(len(seq)-1)/60,first=first,last=last,branch_frame=LAND,hold=.15)),indent=2))

if __name__=='__main__':
    tracks=tracks_for_pull()
    q=solve()
    np.save(out/'q.npy',q)
    export(tracks,q)
    print('Baked Pullback from Reach frame',LAND)
