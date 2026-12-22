"""Motion authoring in millimetres, Z up. The live actor and review share one reaction policy."""
from ritual import *
from scipy.interpolate import PchipInterpolator as Pchip
from functools import lru_cache
from scipy.spatial import ConvexHull
import sys
A=W/'Author'; prev=base/'Chalice_R6'/'Author'
idle=np.load(prev/'Idle.npz')
base_rot=dict(zip(idle['names'],idle['transforms'][0,:,:,:3]))
offset=idle['offset'][0];held=idle['cup'][0]
I=np.eye(3)
def ease(a,b,x):
    u=np.clip((x-a)/(b-a),0,1)
    return u*u*(3.-2.*u)
@lru_cache(None)
def spline(keys):
    arr=np.asarray(keys,float)
    return Pchip(arr[:,0],arr[:,1:],axis=0)
def curve(t,*keys):
    return spline(tuple(keys))(min(max(t,keys[0][0]),keys[-1][0]))
def planar(t):
    # Same cubic remainder as the ground sweep. The displacement is for review only.
    return 840.*(1-(1.-np.clip((t-3)/9.,0,1))**3)
def build_profile():
    value={'fps':60,'character':'DrownedNun','rank':'Lord','source':'Chalice_R6','actor_tags':['KnockdownImmune'],
        'blocked_tags':['KnockbackImmune','StunImmune','ControlImmune'],'may_fall_alive':False,'launch_z':0,
        'root_motion':False,'translation':'authoritative grounded sweep only','motion_table':{
        'Hit':{'length':60,'loop':False,'contact':3,'recoil':8,'return':60},
        'Stun':{'length':192,'loop':True,'restart_on_extend':False,'clock':'explicit_stun'},
        'Push':{'length':84,'loop':False,'contact':3,'catch_foot':22,'plant':41,'return':84,'review_cm':84},
        'Death':{'length':216,'loop':False,'release':39,'terminal':True}},
        'routes':{'Hit':'Hit','Stagger':'Hit','Stun':'Stun','Knockback':'Push','Knockdown':'Push','ForcedKnockdown':'Push',
          'Launch':'Push','ForcedLaunch':'Push','Death':'Death'}}
    (A/'Reactions.json').write_text(json.dumps(value,indent=2))
    return value
def states(label,t):
    loss=0.;stumble=0.;rot=0.;free=0.;sway=0.;recover=0.
    # pelvic orientation, chest, neck, skull are absolute deltas from R6's idle keys.
    if label=='Hit':
        h,l,k=curve(t,(0,0,0,0),(3,0,0,0),(6,.84,.32,.21),(8,1,.82,.54),
            (11,.69,1,1),(15,.23,.53,.87),(20,-.245,-.11,.49),(25,-.18,-.32,.18),
            (34,.074,.043,.15),(43,-.032,.01,.046),(57,0,0,0))
        delta=np.array([18*k,38*k,-57*k]);pel=xyz(-2*k,-3*k,-4*k)
        torso=xyz(-11*h,7*h,17*h)
        neck=xyz(-14*l,9*l,20*l)
        headR=xyz(-23*l+4*h,13*l,28*l)
        cupadd=np.array([36*h-29*l,43*l,37*h-58*k])
        cupR=xyz(7*h-11*l,6*l-2.5*h,8*l)
        sway=h
    if label=='Stun':
        phase=t*tau/192
        h=sin(phase-.55)+.21*sin(2*phase-.22)
        l=sin(phase-1.15)+.13*sin(3*phase+.95)
        k=cos(2*phase+.64)+.39*sin(phase-.48)
        delta=np.array([-32*h,11*cos(phase)-4,-40-19*k])
        pel=xyz(-3+1.7*k,-3.8*h,-4.2*l)
        torso=xyz(7.+4.76*k,9.65*h,7.*l)
        neck=xyz(12.+7.3*k,13.*l,11*l)
        headR=xyz(17.+10.*cos(2*phase-.56),20.*sin(phase-1.49),16.*cos(phase-.65))
        cupadd=np.array([26*l,-3+8*cos(phase),-38.-16*sin(phase+.6)])
        cupR=xyz(3.2+2.25*k,5.*l,8.*sin(phase-.96))
        sway=h
    if label=='Push':
        h,l,k=curve(t,(0,0,0,0),(3,0,0,0),(6,.76,.26,.16),(10,1,.90,.49),(13,.83,1,.71),
            (19,.44,.71,.91),(23,.18,.24,1),(31,-.39,-.34,.65),(42,-.53,-.51,.82),
            (51,-.2,-.33,.37),(62,.046,.038,.17),(73,-.012,.016,.04),(83,0,0,0))
        bias=curve(t,(0,0),(6,-10),(15,-45),(26,60),(35,66),(44,-17),(59,-16),(80,0))[0]
        delta=np.array([bias,49*h-29*k,-113*k-13*h]);pel=xyz(-7*h,4*h,-8*h)
        torso=xyz(-19*h,4*h,-11*h);neck=xyz(-22*l,6*l,-15*l)
        headR=xyz(-26*l,3*l,-20*l)
        cupadd=np.array([-32*h+15*l,-24*h,39*h-71*k])
        cupR=xyz(-10*l+4*h,-5.5*h,-8*l)
        sway=h
    if label=='Death':
        # Last breath / buckle / slip / hip contact / delayed shoulder contact / head weight.
        delta=curve(t,(0,0,0,0),(5,0,0,0),(12,-28,57,-33),(21,-11,38,-57),(32,16,26,-145),
            (41,-8,9,-200),(47,-36,16,-261),(55,-73,42,-424),(62,-105,54,-644),(69,-150,61,-771),
            (74,-160,64,-744),(82,-179,64,-767),(106,-185,64,-764),(126,-185,64,-765))
        pel=xyz(*curve(t,(0,0,0,0),(11,-6,-4,4),(29,8,-5,10),(46,5,-14,4),(63,2,-44,-3),
            (70,0,-59,-4),(84,0,-77,-4),(102,1,-81,-4),(130,1,-82,-4)))
        torso=xyz(*curve(t,(0,0,0,0),(10,-14,-7,-11),(19,-5.,3,0),(32,13,6,11),(42,16,0,9),(56,12,-14,1),
            (67,11,-33,-3),(76,5,-56,-2),(86,1,-90,4),(91,1,-84.4,4),(101,.3,-89.4,4),(121,.3,-89.4,4)))
        neck=xyz(*curve(t,(0,0,0,0),(14,-22,-7,-14),(31,19,8,16),(48,20,-3,16),(65,8,-18,7),
            (76,0,-43,3),(89,6,-107,1),(96,2,-95,-1),(110,4,-102,-1)))
        headR=xyz(*curve(t,(0,0,0,0),(15,-29,-9,-16),(25,-1,0,8),(39,25,8,22),(54,20,5,11),(72,8,-20,6),
            (84,-2,-53,-3),(91,4,-99,-14),(97,3,-85,-10),(110,2,-96,-11),(126,3,-94,-11)))
        cupadd=curve(t,(0,0,0,0),(12,-3,-10,16),(22,3,18,-10),(31,10,19,-46),(39,45,5,-58),(46,94,-41,-114),(68,84,-27,-106))
        cupR=xyz(*curve(t,(0,0,0,0),(11,-4,-3,-8),(23,3,4,-3),(31,5,7,3),(39,11,17,4),(52,19,22,6)))
        loss=ease(39,75,t);sway=sin(t*.074)*ease(2,22,t)*(1-ease(49,77,t))
    return delta,pel,torso,neck,headR,cupadd,cupR,loss,sway

def fall_sim(frame0,launch,nframes):
    """Free rigid body around its raised centre of mass, convex support and friction impulses."""
    v=np.load(prev/'Carving.npz')['v']*.001
    cm=np.array([0.,0.,.204]);v=v[ConvexHull(v).vertices]-cm
    R=launch[:,:3].copy();pos=launch[:,3]*.001+R@cm
    # Unit mass tensor for a thick octagonal bowl, flared stem and weighted foot.
    inv=np.diag(1./np.array([.0204,.0204,.0153]))
    velocity=np.array([.79,-.415,-.64]);spin=np.array([.68,2.04,-.295])
    sample=[];events=[];dt=1./480.
    for f in range(nframes-frame0):
        sample.append(np.column_stack([R,(pos-R@cm)*1.e3]))
        if f>=116:continue
        for sub in range(8):
            velocity[2]-=9.81*dt;pos+=dt*velocity
            R=Rotation.from_rotvec(spin*dt).as_matrix()@R
            tensor=R@inv@R.T;h=v@R[2]+pos[2]
            # Several widely separated contacts stop a rim resting on its side from vibrating.
            j=np.argmin(h)
            if h[j]>.0007:continue
            pos[2]+=max(0.,-h[j])*.94
            candidates=np.where(h<h[j]+.0013)[0]
            candidates=candidates[np.argsort(h[candidates])]
            used=[]
            for k in candidates:
                r=R@v[k]
                if any(np.linalg.norm(r-q)<.037 for q in used):continue
                used.append(r)
                dv=velocity+np.cross(spin,r)
                if dv[2]>=0:continue
                if dv[2]<-.7 and (not events or events[-1][0]<frame0+f-2):
                    events.append([frame0+f+sub/8.,*(pos+r).tolist(),-float(dv[2])])
                impulse=-(1.+(.19 if dv[2]<-.6 else .015))*dv[2]/(1+np.cross(tensor@np.cross(r,[0,0,1]),r)[2])
                friction=dv.copy();friction[2]=0
                J=np.array([0.,0.,impulse])-unit(friction)*min(.65*impulse,.37*np.linalg.norm(friction))
                velocity+=J;spin+=tensor@np.cross(r,J)
                if len(used)>=4:break
            spin*=.989;velocity[:2]*=.993
    return np.array(sample),events

def ankle_pose(label,t,s,k):
    origin=np.array([s*110.,40.-45.*s,96.])
    if label=='Push':
        if s==1:
            x,y,z,r=curve(t,(0,0,0,0,0),(5,-4,-14,0,3),(11,8,-64,32,10),(16,31,68,121,10),
                (22,46,172,0,-7),(27,43,154,0,0),(42,26,127,0,0),(49,5,51,38,14),(58,0,0,0,0))
        else:
            x,y,z,r=curve(t,(0,0,0,0,0),(8,-6,-76,0,0),(16,-12,-123,0,-6),(22,-14,-116,6,-9),
                (32,-48,28,116,11),(41,-43,74,0,3),(46,-41,62,0,0),(55,-24,32,19,-2),(68,0,0,0,0))
        return origin+[x,y,z+max(0,2.96*r)],xyz(r,0,s*7.2+5*k)
    if label=='Death':
        if s==1:
            p=curve(t,(0,110,-5,96),(39,110,-5,96),(51,157,39,124),(61,241,138,166),(74,389,41,184),(88,545,2,191),(110,571,-42,142),(129,593,-58,86),(147,593,-58,77))
        else:
            p=curve(t,(0,-110,85,96),(43,-110,85,96),(57,-57,214,103),(69,101,381,93),(85,334,290,69),(101,459,194,66),(122,493,185,66))
        return p,xyz(24*ease(43,58,t)-36*ease(58,96,t),-83*ease(56,101,t),s*7.2-5*ease(65,99,t))
    return origin,xyz(0,0,s*7.2)
