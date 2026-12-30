"""Fit the supplied 163e9fb4 take to the existing R5 bear. Y up, Z forward, metres.
Times on the left are 60 Hz keys. On the right are original 24 fps movie frames.
"""
import json, re, sys
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
from scipy.ndimage import median_filter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'VideoCapture'))
from take_io import load_bear,read,correct_heading,resample,angles,rot,axis_rot,PAWS,ROOT,vec
from prepare_gaits import norm,align
from fit_takes import blend,ypr,axes,mix
from polish_reactions import fade,arc,between,gaussian,curve,Support

SYNC=[(0,6),(20,19),(33,27),(43,32),(56,39),(59,41),(61,42),(68,46),
      (80,53),(84,55),(89,58),(101,64),(111,69),(112,70),(125,76),(137,83),
      (140,85),(153,92),(162,96),(178,105),(194,116),(206,122)]
T=np.arange(SYNC[-1][0]+1)
SOURCE=curve(T,*SYNC)
# Camera moves in the source. Fit a floor trajectory in character scale instead
# of treating screen coordinates as world translation. Constant velocity in flight.
TRAVEL=CubicHermiteSpline([0,27,43,56,61,69,84,95,112,137,145,155,167,206],
        [0,0,.138,.473,.673,1.04,1.77,2.168,3.030,5.030,5.464,5.568,5.586,5.586],
        np.array([0,0,1.08,2.4,2.4,2.95,2.52,2.14,4.8,4.8,1.86,.22,0,0])/60.)
D=TRAVEL(T)
HIT=[120,141]

def capture(b,raw):
    m,yaw=correct_heading(b,read(raw,'Pounce',b))
    header=(raw/'Pounce.bvh').read_text().split('MOTION')[0]
    nodes=re.findall(r'(?:ROOT|JOINT)\s+(\S+)',header)
    ids=[nodes.index('Body' if k=='root' else k) for k in b.names]
    joint=np.load(raw/'Pounce_pose_pred.npy')[:,ids].astype(float)
    joint-=joint[:,ROOT:ROOT+1].copy()
    forward=joint[:16,30].mean(0)
    heading=np.degrees(np.arctan2(forward[0],forward[2]))
    joint=(joint@axis_rot(1,-heading).T)*(1.69/norm(joint[:16,30]).mean())
    joint=gaussian(median_filter(joint,(3,1,1)),.96)
    joint-=np.median(joint[:9],axis=0)
    times=np.arange(len(m))/30.
    m=resample(m,times,SOURCE/24.)
    joint=PchipInterpolator(times,joint)(SOURCE/24.)
    xy=np.load(raw/'silhouette.npz')['trace']
    xy=PchipInterpolator(np.arange(len(xy)),gaussian(xy,1.45))(SOURCE)
    # Width alone conflates lens zoom with how far the paws are extended.
    scale=103*np.sqrt(xy[:,4]/xy[0,4])
    nose=(xy[:,7]-xy[:,6])/scale
    return m,joint,nose-nose[0],yaw

def torso(b,idle,m,joint,nose):
    p=idle[T%120].copy()
    home=b.global_pose(idle[:1])[0]
    def line(*pairs):
        return gaussian(curve(T,*pairs),1.45)
    # The position head of MCA retains the gather, launch, impact and muzzle nod.
    # Resolve its foreshortening with image timing and pelvis-height anchors.
    mca=gaussian(angles(m[:,:,:3,:3]@m[0,:,:3,:3].swapaxes(-2,-1)),1.8)
    body=gaussian(axes(b.global_pose(m)[:,39,:3,:3]),2.2)
    cam_pitch=-np.degrees(np.arcsin(np.clip(joint[:,33,1],-.60,.60)))
    pitch=line((0,2.9),(22,6),(34,2),(45,-10),(52,-12),(57,-6),(61,2),
               (69,13),(75,12),(82,1),(90,-17),(98,-26),(104,-25),
               (112,-15),(124,-2),(137,16),(146,22),(151,20),(162,11),
               (168,9),(177,5),(192,.5),(206,2.9))
    pitch+=.32*10*np.tanh((cam_pitch-pitch)/10)+.13*body[:,1]
    yaw=4.7*np.tanh(body[:,0]/8.)+line((0,-1.4),(42,1.5),(62,-1.6),(80,1.4),(111,0),(150,1.0),(206,-2))
    roll=3.8*np.tanh(body[:,2]/6.)+line((0,2.5),(42,1.1),(61,2.8),(75,-1),(95,.4),(128,0),(138,2.3),(152,-.7),(206,2.9))
    height=line((0,.842),(17,.786),(29,.714),(38,.657),(45,.671),(55,.775),
                (61,.866),(69,.953),(75,.934),(82,.789),(90,.635),(97,.593),
                (102,.616),(107,.675),(112,.787),(137,1.097),(142,1.113),
                (148,1.058),(156,.901),(162,.751),(167,.72),(178,.804),(194,.857),(206,.842))
    # Ballistic centre of mass. Pitch shifts weight forward during the arc.
    u=(T-112)/25.
    cm=.932+.035*u+.5*9.81*(25/60.)**2*u*(1-u)
    airborne=cm+.49*np.sin(np.radians(pitch))
    height=gaussian(mix(height,airborne,between(T,108,112,137,141)),1.35)
    z=line((0,-.729),(26,-.647),(38,-.632),(53,-.658),(63,-.619),(73,-.546),
           (87,-.542),(99,-.662),(112,-.682),(127,-.673),(139,-.633),
           (149,-.574),(163,-.646),(179,-.702),(206,-.729))
    x=line((0,.035),(27,.011),(44,-.017),(61,-.043),(75,.025),(88,-.011),
           (107,.013),(131,0),(139,-.028),(154,.008),(177,.016),(206,.035))
    # Express the hip in world coordinates, without applying camera yaw twice.
    p[:,39,:3,:3]=rot(.43*mca[:,39])@p[:,39,:3,:3]
    p[:,ROOT,:3,:3]=ypr(yaw,pitch,roll)@p[:,39,:3,:3].swapaxes(-2,-1)
    p[:,ROOT,:3,3]=np.c_[x,height,z]-np.einsum('tij,tj->ti',p[:,ROOT,:3,:3],p[:,39,:3,3])
    flex=line((0,0),(30,4),(46,-3),(61,-2),(70,4),(85,8),(96,7),(110,-3),
              (122,-5),(134,0),(149,5),(163,6),(181,-1),(206,0))
    for j,gain in ((36,.36),(35,.37),(34,.27)):
        p[:,j,:3,:3]=axis_rot(0,gain*flex)@rot(mca[:,j]*.48)@p[:,j,:3,:3]
    for j,gain in ((33,.55),(32,.56),(31,.60),(30,.72),(38,.45),(37,.4)):
        p[:,j,:3,:3]=rot(gain*24*np.tanh(mca[:,j]/24))@p[:,j,:3,:3]
    # Aim the neck relative to the moving chest. Muzzle position comes from
    # both tracking streams. This preserves the dip before each acceleration.
    snout=gaussian(.54*nose-.46*(joint[:,30,1]-joint[:,33,1]),1.7)
    neck=34*np.tanh(58*snout/34)
    facing=line((0,-14),(24,3),(42,-9),(56,-7),(68,1),(84,-9),(100,-11),
                (114,-4),(127,4),(139,5),(154,3),(166,-1),(190,-15),(206,-14))
    for j,goal,gain in ((32,neck-4,.55),(31,neck,.77),(30,facing+9*np.tanh(snout/.33),.82)):
        w=b.global_pose(p)
        current=axes(w[:,j,:3,:3])[:,1]
        parent=w[:,b.parent[j],:3,:3]
        p[:,j,:3,:3]=parent.swapaxes(1,2)@axis_rot(0,gain*(goal-current))@w[:,j,:3,:3]
    # Damped inertial follow. Preserve the original face and jaw hierarchy.
    for j,s in ((21,1),(23,-1)):
        p[:,j,:3,:3]=axis_rot(2,s*gaussian(np.gradient(neck+pitch)*1.4,1.7))@p[:,j,:3,:3]
    p[:,38,:3,:3]=axis_rot(0,gaussian(-.4*pitch,3.))@p[:,38,:3,:3]
    return p

def solve(b,w,i,c,orient,flight):
    # Stable elbow and stifle planes also when the paw reaches horizontally:
    # steer the pole away from the forward singularity on a raised foreleg.
    a,k,j,d,e=PAWS[i]
    rest=b.bind[:,:3,3]
    r1,r2=rest[k]-rest[a],rest[j]-rest[k]
    l1,l2=norm(r1),norm(r2)
    h=w[:,a,:3,3].copy()
    ray=c-h
    n=vec(ray)
    hi=.996*(l1+l2)
    lo=.42*(l1+l2)
    reach=hi-.017*np.logaddexp(0,(hi-norm(ray))/.017)
    reach=lo+.017*np.logaddexp(0,(reach-lo)/.017)
    bend=np.arccos(np.clip((reach**2-l1*l1-l2*l2)/(2*l1*l2),-1.,1.))
    reach=np.sqrt(l1*l1+l2*l2+2*l1*l2*np.cos(gaussian(bend,1.04)))
    h=c-n*reach
    side=1 if i%2==0 else -1
    if i<2:
        outward=vec(np.stack([side*(.19+.25*flight),-.90*flight,-1.+.62*flight],1))
    else:
        outward=np.broadcast_to([-.095*side,0.,1.],h.shape)
    pole=vec(outward-(outward*n).sum(1,keepdims=True)*n)
    x=(reach**2+l1**2-l2**2)/(2*reach)
    joint=h+n*x+pole*np.sqrt(np.maximum(l1*l1-x*x,0))
    for bone,position,direction,offset in ((a,h,joint-h,r1),(k,joint,c-joint,r2)):
        w[:,bone,:3,:3]=align(np.broadcast_to(offset,direction.shape),direction)
        w[:,bone,:3,3]=position
    for bone in (j,d,e):
        w[:,bone,:3,:3]=orient
        w[:,bone,:3,3]=c+orient@(rest[bone]-rest[j])


# (release, touchdown, destination world Z, keys).
# Keys give frame, forward reach relative to the travelling root, wrist height,
# wrist curl and outward spacing. The landing target stays in world space.
def paths(i,start):
    finish=D[-1]+start
    if i==0: # Far forepaw is the last to leave on the gathering step.
        return [(46,68,1.79,[
            (51,.29,.435,58,.331),(56,.565,.477,28,.36),(60,.792,.366,6,.38),
            (64,.875,.257,-8,.394)]),
            (86,140,finish,[(91,.123,.373,66,.369),(97,.365,.565,79,.353),
            (103,.614,.603,55,.349),(111,.839,.712,14,.339),(117,.973,.79,-9,.327),
            (124,1.019,.75,-15,.307),(131,1.023,.539,-14,.314),
            (136,.981,.316,-9,.30),(139,.909,.185,-3,.288)])]
    if i==1:
        return [(40,61,1.424,[
            (45,.149,.373,67,.304),(50,.332,.455,56,.337),(54,.576,.442,28,.35),
            (58,.776,.278,4,.389)]),
            (79,137,finish,[(84,-.075,.354,65,.382),(90,.026,.432,86,.361),
            (97,.245,.498,94,.342),(103,.445,.587,71,.351),(110,.685,.638,33,.362),
            (117,.911,.722,1,.368),(124,.993,.691,-11,.355),
            (130,1.002,.501,-12,.345),(134,.96,.292,-6,.318),(136,.922,.18,-2,.298)])]
    if i==2:
        return [(57,88,1.655,[
            (61,-1.105,.355,60,.278),(67,-1.139,.486,68,.269),
            (73,-.964,.536,76,.244),(79,-.547,.448,68,.218),
            (84,-.246,.311,32,.186)]),
            (112,163,finish,[(117,-1.248,.408,59,.253),(124,-1.273,.629,65,.282),
            (131,-1.18,.709,75,.286),(138,-1.027,.766,80,.274),
            (145,-.811,.702,74,.256),(152,-.656,.478,50,.259),
            (158,-.718,.254,21,.264)])]
    return [(55,83,1.423,[
            (60,-1.145,.371,64,.275),(67,-1.235,.511,65,.278),
            (73,-1.031,.564,69,.265),(78,-.602,.443,52,.215),
            (81,-.333,.263,19,.188)]),
            (109,160,finish,[(114,-1.274,.395,56,.252),(121,-1.33,.64,57,.269),
            (128,-1.295,.783,52,.295),(136,-1.187,.829,59,.297),
            (143,-1.023,.752,69,.292),(149,-.717,.562,54,.277),
            (155,-.519,.312,21,.27)])]

def fit_foot(b,skin,w,home,i,joint):
    a,k,j,_,_=PAWS[i]
    sign=1 if i%2==0 else -1
    lateral,flat,start=home[j,:3,3]
    fore=i<2
    spacing=.398 if fore else .178
    path=paths(i,start)
    anchor=start
    z=start-D
    width=np.full(len(T),abs(lateral))
    curl=np.zeros_like(z)
    h=np.full(len(T),flat)
    free=np.zeros_like(z)
    # Integrating the height of the planted joint over rotation rolls the
    # toes forward without skidding or rotating the paw about its centre.
    degrees=np.arange(0.,81.)
    bottom=skin.pad_heights(i,axis_rot(0,degrees))
    rolls=np.r_[0,np.cumsum(np.radians((bottom[1:]+bottom[:-1])*.5))]
    for count,(off,on,dest,keys) in enumerate(path):
        width0=width[off]
        width1=spacing if count==0 else abs(lateral)
        heel=28 if fore else 51
        heel_start=off-(6 if fore else 9)
        stance=(T>=heel_start)&(T<=off)
        curl[stance]=heel*fade(T[stance],heel_start,off+2)
        z[stance]+=np.interp(curl[stance],degrees,rolls)
        h0=np.interp(curl[off],degrees,bottom)
        values=[(off,z[off],h0,curl[off],width0),*keys,(on,dest-D[on],flat,0.,width1)]
        frame,reach,lift,theta,wide=np.array(values).T
        nodes=np.stack((reach,lift,theta,wide),1)
        slopes=PchipInterpolator(frame,nodes).derivative()(frame)
        slopes[0,0]=z[off]-z[off-1]
        slopes[-1,0]=-TRAVEL(on,1)
        slopes[-1,1]=max(slopes[-1,1],-.031)
        slopes[-1,3]=0.
        part=(T>=off)&(T<=on)
        z[part],h[part],curl[part],width[part]=CubicHermiteSpline(frame,nodes,slopes)(T[part]).T
        free+=between(T,off,off+5,on-5,on)
        z[T>=on]=dest-D[T>=on]
        width[T>=on]=width1
    # Keep the captured reach, asymmetric foot timing and flexion inside
    # the small corridor allowed by the measured lift and plant landmarks.
    delta=joint[:,j]-joint[:,a]
    z+=free*.083*np.tanh((start+delta[:,2]-z)/.32)
    h+=free*.066*np.tanh((flat+delta[:,1]-h)/.30)
    width+=free*.021*np.tanh(sign*delta[:,0]/.15)
    orient=ypr(sign*free*(5 if fore else 3),curl,sign*free*(3.5 if fore else 2.5))
    ground=skin.pad_heights(i,orient)
    h=ground+np.maximum(0,h-ground)*np.maximum(free, np.minimum(1, np.abs(curl)*.25))
    # Fully extended raised arms and ankles are bounded in floating frames.
    c=np.c_[width*sign,h,z]
    origin=w[:,a,:3,3]
    v=c-origin
    limit=.781 if fore else .735
    reach=limit-.017*np.logaddexp(0,(limit-norm(v))/.017)
    c=mix(c,origin+vec(v)*reach,free)
    c[:,1]=np.maximum(c[:,1],ground)
    # The elbow plane rotates down only as an arm reaches forwards.
    raised=free*fade(c[:,2]-origin[:,2],.04,.49)
    solve(b,w,i,c,orient,raised)

def lock_landing(b,skin,p,home,shift):
    """Anchor the last stance AFTER body clearance and the return-to-idle blend."""
    # Keep the launch, main flight and staggered initial contacts exact.
    # Use the clearance envelope for the trunk, never as a final paw offset.
    base=b.global_pose(p)
    gate=between(T,143,145,175,182)
    rise=mix(shift,gaussian(shift,2.2),gate)
    p[:,ROOT,1,3]+=rise
    # Ease out the captured left roll as weight transfers to both shoulders.
    # Allow the scapulae to glide forward instead of folding the left elbow
    # under its own paw. Preserve the heel, claw angle and wrist contacts.
    load=between(T,141,152,166,180)
    roll=axes(base[:,33,:3,:3])[:,2]
    parent=base[:,b.parent[33],:3,:3]
    adjusted=parent.swapaxes(1,2)@axis_rot(2,-.86*roll*load)@base[:,33,:3,:3]
    p[load>0,33,:3,:3]=adjusted[load>0]
    w=b.global_pose(p)
    for i,chain in enumerate(PAWS):
        a,k,j,foot,toe=chain
        on=paths(i,home[j,2,3])[-1][1]
        grounded=T>=on
        c=base[:,j,:3,3].copy()
        ori=base[:,j,:3,:3].copy()
        c[grounded]=home[j,:3,3]
        c[grounded,2]+=D[-1]-D[grounded]
        ori[grounded]=home[j,:3,:3]
        # Same skin-specific sole clearance as the idle pose at the join.
        h=skin.pad_heights(i,ori)
        c[grounded,1]=mix(h, np.full_like(h,home[j,1,3]),fade(T,179,200))[grounded]
        if i<2:
            w[:,a,1,3]+=.022*load
            w[:,a,2,3]+=.032*load
        solve(b,w,i,c,ori,np.zeros_like(D))
    # Blend in world space so contact targets survive interpolation between
    # different shoulder poses. Do not disturb pre-contact or the idle seam.
    active=between(T,140,143,199,206)
    w[:,:20]=blend(b.global_pose(p)[:,:20],w[:,:20],active)
    sel=active>0
    for j in range(20):
        p[sel,j]=np.linalg.inv(w[sel,b.parent[j]])@w[sel,j]
    return p


def produce(src,r5,out,ingredients=None):
    ingredients=ingredients or out
    b=load_bear(src)
    data=dict(np.load(r5/'Rig/BearMotion.npz'))
    idle=data['idle']
    home=b.global_pose(idle[:1])[0]
    m,joint,nose,heading=capture(b,ingredients/'Raw')
    p=torso(b,idle,m,joint,nose)
    w=b.global_pose(p)
    skin=Support(b,r5/'Exports/GrizzlyBear_R5.glb')
    for i in range(4):
        fit_foot(b,skin,w,home,i,joint)
    for j in range(20):
        p[:,j]=np.linalg.inv(w[:,b.parent[j]])@w[:,j]
    # Join the stable idle on both sides with matching breathing phases.
    p=blend(p,idle[T%120],fade(T,14,0))
    p=blend(p,idle[(T-T[-1])%120],fade(T,182,T[-1]))
    floor=skin.floors(b.global_pose(p)).min(1)
    support=1.-between(T,57,58,60,61)-between(T,112,113,136,137)
    shift=-np.minimum(0,floor+.00065)-support*np.maximum(0,floor+.00065)
    p=lock_landing(b,skin,p,home,shift)
    p[0]=p[-1]=idle[0]
    data['AttackPounce']=p
    data['travel_m']=D
    rig=out/'Rig'
    np.savez_compressed(rig/'BearMotion.npz',**data)
    meta=dict(version='R6-Pounce',revision='LandingLock',take=next((ingredients/'Original').glob('*.mp4')).name,
              process='MoCapAnything V2, silhouette, 24 fps to 60 fps, contact IK, ballistic arc',
              heading_correction_degrees=-heading,fps=60,intervals=int(T[-1]),seconds=T[-1]/60.,
              source_fps=24,source_mapping=SYNC,source_s=[SOURCE[0]/24.,SOURCE[-1]/24.],
              forward_m=float(D[-1]),flight_m=float(D[137]-D[112]),distance_estimated=True,
              contact_frames=HIT,contact_seconds=[f/60. for f in HIT],
              events=dict(gather=33,short_bound=57,first_catch=61,hind_support=83,
                   launch=112,reach=124,front_contact_R=137,front_contact_L=140,
                   absorb=148,rear_contact_R=160,rear_contact_L=163,settled=206),
              in_place='AttackPounce',root_motion='AttackPounce_RM',runtime_tested=False)
    (out/'authoring.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    track=dict(fps=60,unit='cm',space='linear distance along facing, ground root',
               forward_cm=np.round(100*D,4).tolist())
    (rig/'root_motion.json').write_text(json.dumps(track,indent=2),encoding='utf-8')
    print(json.dumps(meta))

if __name__=='__main__':
    produce(*map(Path,sys.argv[1:5]))
