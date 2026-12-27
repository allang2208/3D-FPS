"""Blender 5.1, 60 Hz. Repose the existing 36-bone moth on the R4 rest skeleton.
Run against the immutable pre-R5 master, never against a previously polished action.
"""
import bpy
import math, json, os, sys
from pathlib import Path
from math import sin, cos, pi, tau, radians, exp, floor
import numpy as np
from mathutils import Quaternion, Vector


SRC=Path(os.getenv('FPSGAME_MOTH_SRC', 'F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth'))
BATCH=Path(os.getenv('FPSGAME_MOTH_FLIGHT_BATCH','F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227'))
PREFIX='AS_CrimsonAntlerMoth_'
BASE=BATCH/'Before/Master/Moth_RiggedAnim.blend'
STAGE=BATCH/'Author'
STAGE.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.open_mainfile(filepath=str(BASE))
bpy.context.preferences.filepaths.save_version=0
sc=bpy.data.scenes['Scene']
bpy.context.window.scene=sc
sc.render.fps=60
sc.render.fps_base=1.
rig=bpy.data.objects['Armature']
body=bpy.data.objects['SK_CrimsonAntlerMoth']
bones=list(rig.data.bones)
names=[b.name for b in bones]
ix={b:i for i,b in enumerate(names)}
par=[ix[b.parent.name] if b.parent else -1 for b in bones]
rest=[b.matrix_local.copy() for b in bones]
inv=[m.inverted() for m in rest]
rel=[inv[j]@m if j>=0 else m for j,m in zip(par,rest)]
basis=[m.to_quaternion().normalized() for m in rest]
root_basis=basis[0]
FLOOR=-.582
frames=dict(Knockdown=72,DownedLoop=96,KnockdownRecover=84,Death=120)
legs=('fore','mid','hind')
def sat(x):return min(1.,max(0.,x))
def ease(x,a,b):
    k=sat((x-a)/(b-a));return k*k*(3.-2.*k)
def bell(x,c,w):return exp(-((x-c)/w)**2)
def pop(x,a,b,c):return ease(x,a,b)*(1.-ease(x,b,c))
def path(f,*knots):
    """Shape preserving cubic interpolation; optional prescribed tangents in units/frame."""
    def slope(i):
        if len(knots[i])==3:return knots[i][2]
        if i==0 or i==len(knots)-1:return 0.
        a,b,c=knots[i-1:i+2]
        d=(b[1]-a[1])/(b[0]-a[0]);e=(c[1]-b[1])/(c[0]-b[0])
        return 2.*d*e/(d+e) if d*e>0. else 0.
    for j in range(1,len(knots)):
        a,b=knots[j-1:j+1]
        if f<=b[0]:
            span=b[0]-a[0];u=sat((f-a[0])/span)
            return a[1]+(b[1]-a[1])*u*u*(3-2*u)+span*u*(1-u)*((1-u)*slope(j-1)-u*slope(j))
    return knots[-1][1]
def rot(x=0.,y=0.,z=0.):
    return Quaternion((0,0,1),radians(z))@Quaternion((0,1,0),radians(y))@Quaternion((1,0,0),radians(x))

# Capture R4 local poses. All later offsets are rotations about actual pivots,
# preserving inter-bone lengths. Never animate object scale or the physics capsule.
source={}
for name,end in frames.items():
    act=bpy.data.actions[PREFIX+name]
    rig.animation_data.action=act
    rig.animation_data.action_slot=act.slots[0]
    samples=[]
    for i in range(end+1):
        sc.frame_set(i)
        samples.append(([rig.pose.bones[n].matrix_basis.to_quaternion().normalized() for n in names],
                        rig.pose.bones['root'].matrix.translation.copy()))
    source[name]=samples
rig.animation_data.action=None

def sample(key,f):
    f=max(0.,min(f,frames[key]));a=min(int(f),frames[key]-1)
    x,y=source[key][a:a+2];w=f-a
    return [u.slerp(v,w) for u,v in zip(x[0],y[0])], x[1].lerp(y[1],w)

# Linear skin projection in Z for floor contact. Fit the full wing membranes,
# abdomen, antlers and legs (including multi-weight boundary vertices).
weights=np.zeros((len(body.data.vertices),len(names)),dtype=np.float32)
xyz=np.ones((len(weights),4),dtype=np.float32)
for v in body.data.vertices:
    xyz[v.index,:3]=v.co
    for g in v.groups:weights[v.index,ix[body.vertex_groups[g.group].name]]=g.weight
weights/=np.maximum(1.e-9,weights.sum(axis=1,keepdims=True))
major=weights.argmax(axis=1)
parts={}
for j,n in enumerate(names):
    k='wing_'+n[5] if n.startswith('wing_') else 'core'
    parts.setdefault(k,[]).append(j)
groups={}
for k,indices in parts.items():
    ids=np.flatnonzero(np.isin(major,indices))
    groups[k]=[]
    for j in range(len(names)):
        rows=ids[weights[ids,j]>.000001]
        if len(rows):
            groups[k].append((j,rows,xyz[rows]*weights[rows,j,None]))
    groups[k].append(ids)
def low(q,part):
    """Exact minimum height ignoring the common root offset."""
    mat=[]
    for j,qu in enumerate(q):
        bone=rel[j]@qu.to_matrix().to_4x4()
        mat.append(mat[par[j]]@bone if par[j]>=0 else bone)
    z=np.zeros(len(xyz),dtype=np.float32)
    for j,ids,h in groups[part][:-1]:
        row=tuple((mat[j]@inv[j])[2])
        z[ids]+=h[:,0]*row[0]+h[:,1]*row[1]+h[:,2]*row[2]+h[:,3]*row[3]
    return float(z[groups[part][-1]].min())
def world_delta(q,j,turn):
    parent=basis[0]
    chain=[]
    i=par[j]
    while i>=0:chain.append(i);i=par[i]
    w=Quaternion()
    for i in reversed(chain):w=w@rel[i].to_quaternion()@q[i]
    w=w@rel[j].to_quaternion()
    q[j]=w.inverted()@turn@w@q[j]
def twist(q,n,x=0.,y=0.,z=0.):
    j=ix[n];r=basis[j]
    q[j]=r.inverted()@rot(x,y,z)@r@q[j]
def wing_lift(q,side,degrees,pivot='_01'):
    n='wing_'+side
    # Tangent at the current projected spar, not a fixed roll axis. This
    # stays continuous as a stalled wing crosses the body's longitudinal axis.
    d=bone_pos(q,n+'_04')-bone_pos(q,n+pivot)
    axis=Vector((d.y,-d.x,0.))
    if axis.length>.025:
        world_delta(q,ix[n+pivot],Quaternion(axis.normalized(),radians(degrees)))
# Angles are incremental about the *posed* pivots, in world XYZ. Moving a
# high-inertia tip after its wrist gives each side a different braking action.
def pulse(f,a,b,c):
    return pop(f,a,b,c)
def recoil(f,hit,lag,period,decay):
    x=f-hit-lag
    return 0. if x<0 else sin(tau*x/period)*exp(-x/decay)
def orientation(q,n):
    i=ix[n]
    chain=[]
    while i>=0:
        chain.append(i)
        i=par[i]
    w=Quaternion()
    for i in reversed(chain):w=w@rel[i].to_quaternion()@q[i]
    return w
def bank(q,roll,pitch,yaw):
    q[0]=root_basis.inverted()@rot(roll,pitch,yaw)@root_basis@q[0]
def delta(q,n,x=0.,y=0.,z=0.):
    world_delta(q,ix[n],rot(x,y,z))
def fan(q,side,amount,sweep=0.,twist_angle=0.):
    # The long proximal spar carries the fan. Only the flexible distal
    # segments catch up, avoiding rubbery bending through the membrane.
    sig=1 if side=='l' else -1
    for j,r in enumerate((.76,.44,.19,.06),1):
        delta(q,f'wing_{side}_{j:02}',sig*r*amount,twist_angle*(.52 if j<3 else .25),sig*r*sweep)
def flop(q,side,amount,beat,sign):
    delta(q,'wing_'+side+'_03',sign*amount,beat*.5,sign*beat*.18)
    delta(q,'wing_'+side+'_04',sign*amount*.61,-beat*.4,sign*beat*.24)

def falling(key,f):
    dead=key=='Death'
    hit=36 if dead else 29
    # Keep the lateral travel in the air. Rotation rather than a free-moving
    # root takes over as soon as the leading edge meets the ground.
    if dead:
        t=path(f,(0,0,1),(9,9),(20,21),(29,28.6),(36,36,1.02),(46,46),(82,82),(120,120,1))
        q,p=sample(key,t)
        roll=path(f,(0,0),(9,-5),(17,5),(24,-3),(31,-18),(34,-22),(38,-11),(44,3.4),(51,-2.2),(60,0))
        pitch=path(f,(0,0),(12,4),(24,-7),(30,-9),(35,3),(39,5),(46,-2.4),(53,.7),(63,0))
        yaw=path(f,(0,0),(14,8),(22,1),(30,13),(33,10),(39,-8),(46,-5),(57,0))
        p.x=path(f,(0,0),(8,-.045),(17,-.135),(25,-.217),(32,-.253),(36,-.213),(43,-.179),(55,-.174))
        p.y=path(f,(0,0),(9,.107),(17,.16),(23,.096),(32,-.072),(36,-.143),(42,-.177),(54,-.191))
    else:
        q,p=sample(key,f)
        roll=path(f,(0,0),(7,-6),(14,5),(19,-4),(24,9),(28,19),(30,14),(35,-8),(42,3.4),(49,-1.2),(57,0))
        pitch=path(f,(0,0),(11,4),(19,-4),(25,8),(30,-5),(34,-3),(41,3),(52,0))
        yaw=path(f,(0,0),(7,-5),(16,4),(23,-10),(27,-9),(32,5),(39,2),(50,0))
        p.x=path(f,(0,0),(7,-.083),(14,-.147),(22,-.169),(29,-.187),(35,-.174),(47,-.155))
        p.y=path(f,(0,0),(9,.046),(14,.069),(21,-.032),(28,-.126),(33,-.158),(44,-.142))
    bank(q,roll,pitch,yaw)
    # Shoulder check and counter-rotation at the neck; delay the abdomen in
    # both pitch and twist. The terminal segment is still swinging at contact.
    near=-1 if dead else 1
    envelope=1.-ease(f,hit+19,hit+34)
    spring=lambda lag,period=15.,damp=11.:recoil(f,hit,lag,period,damp)*envelope
    sweep=pulse(f,hit-14,hit-3,hit+4)
    crush=pulse(f,hit-1,hit+3,hit+10)
    delta(q,'head',-.38*roll,-.54*pitch-7.*crush+5*spring(3.),-.37*yaw)
    for j in range(1,4):
        lag=j*1.45
        whip=pulse(f,hit-14+lag,hit-4+lag,hit+3+lag)
        delta(q,f'abdomen_{j:02}',2*spring(lag),
              -4.3*whip+6.8*spring(lag,18,13)+2.6*crush,
              near*(4.2*whip-7.*spring(lag+1,21,10)))
    for side,sign in [('l',1),('r',-1)]:
        first=(sign==1 if dead else sign==-1)
        if first:
            # Low wing opens and makes a pliant skid, then peels up from
            # the outside. It does not travel down with the falling chest.
            lift=-10*sweep+4.2*spring(1,14,9)
            fold=-2*sweep+2.3*crush
        else:
            # A braking flare of the free wing spans the body impact.
            lift=6.0*pulse(f,hit-10,hit-2,hit+5)-9.5*pulse(f,hit+2,hit+7,hit+17)
            fold=5.4*sweep-4.4*crush
        fan(q,side,lift,fold,1.7*spring(1.5))
        flap_lag=1. if first else 4.
        flop(q,side,6.6*spring(flap_lag,17,13),5.*spring(flap_lag+2),sign)
        for j in (1,2):
            lag=1.65*j+(.45 if first else 1.55)
            delta(q,f'antenna_{side}_{j:02}',-sign*2.7*crush,7*spring(lag,12,11),sign*4.*spring(lag,15,11))
        for j,leg in enumerate(legs):
            lag=1.5*j+(0 if first else 2.)
            fold=pulse(f,hit-17+lag,hit-7+lag,hit+2+lag)
            snap=8*fold-10*spring(lag,15,11)
            delta(q,f'leg_{leg}_{side}_01',sign*.43*snap,-.49*snap,sign*.26*snap)
            delta(q,f'leg_{leg}_{side}_02',-sign*.29*snap,.68*snap)
            delta(q,f'leg_{leg}_{side}_03',sign*.33*snap,-.62*snap)
            if dead:
                # Tarsal flexion dies away at different rates on either side.
                start=49+3.2*j+4*(sign<0)
                drop=ease(f,start,start+24)
                spasm=pulse(f,start+12,start+15,start+22)+.4*pulse(f,start+25,start+28,start+35)
                delta(q,f'leg_{leg}_{side}_01',-sign*2*drop,6*drop-9*spasm,sign*3*drop)
                delta(q,f'leg_{leg}_{side}_02',0,-8*drop+14*spasm)
                delta(q,f'leg_{leg}_{side}_03',0,11*drop-17*spasm)
    return q,p

def attempt(q,side,strength,f,begin,peak,stop):
    # One front leg reaches; the middle and hind pairs kick in succession.
    sign=1 if side=='l' else -1
    def effort(lag=0):
        return strength*pulse(f,begin+lag,peak+lag,stop+lag)
    for i,leg in enumerate(legs):
        swing=effort(i*1.7)-.34*effort(6+i*1.7)
        knee=effort(1.35+i*1.8)-.28*effort(7+i*1.8)
        toe=effort(2.8+i*1.9)-.31*effort(9+i*1.9)
        delta(q,f'leg_{leg}_{side}_01',sign*13*swing,-(13+3*i)*swing,sign*(16-3*i)*swing)
        delta(q,f'leg_{leg}_{side}_02',sign*4*knee,(17-3*i)*knee,sign*7*knee)
        delta(q,f'leg_{leg}_{side}_03',sign*11*toe,-27*toe,sign*6*toe)

def grounded(f):
    q,p=sample('Knockdown',72)
    high=pulse(f,12,23,32)
    low=pulse(f,47,62,73)
    rebound=pulse(f,29,34,43)
    back=pulse(f,70,76,85)
    tremble=sin(tau*f/12)*sin(pi*f/96)**2
    bank(q,-8.7*high+3.1*rebound+6.7*low-1.7*back,
         4.5*high-2.5*rebound+3.4*low-1.3*back,3.1*high-3.8*low)
    for side,sign in [('l',1),('r',-1)]:
        a=(high if sign<0 else low)
        opposite=(low if sign<0 else high)
        release=(rebound if sign<0 else back)
        # The anchored wing presses the floor as the opposite side beats.
        fan(q,side,(20. if sign<0 else 17.)*a-5.1*opposite-3.3*release,
            -9.*a+4*opposite,4.1*a)
        drag=pulse(f,14,20,26) if sign<0 else pulse(f,49,59,65)
        tip=pulse(f,25,30,38) if sign<0 else pulse(f,64,68,78)
        flop(q,side,11*tip-9*drag+2*tremble,5*release,sign)
        attempt(q,side,1. if sign<0 else .63,f,10+(sign>0)*4,19+(sign>0)*4,29+(sign>0)*4)
        attempt(q,side,.50 if sign<0 else .93,f,47+(sign<0)*4,56+(sign<0)*5,68+(sign<0)*3)
        for j in (1,2):
            lag=j*1.7
            flick=pulse(f,18+lag,25+lag,34+lag)-pulse(f,54+lag,61+lag,72+lag)
            delta(q,f'antenna_{side}_{j:02}',sign*(4*flick+2*tremble),6*flick,6*flick+2*tremble)
    lift=high+.77*low-.47*rebound-.27*back
    delta(q,'head',4*(high-low),6*lift,-4.4*(high-low))
    for j in range(1,4):
        a=pulse(f,12+1.3*j,20+1.6*j,33+1.3*j)
        b=pulse(f,50+1.1*j,59+1.4*j,69+1.1*j)
        delta(q,f'abdomen_{j:02}',1.8*(b-a),-6.5*(a+.7*b),4.8*(a-b))
    return q,p

def rise(f):
    # Keep the first stroke on the ground. A second, wider stroke rolls the
    # thorax upright before the wing tips drive the animal off the floor.
    t=path(f,(0,0),(9,6),(16,10),(22,16),(30,26),(42,40),(53,51),(72,71),(84,84,1))
    q,p=sample('KnockdownRecover',t)
    load=pulse(f,0,4,9)
    fail=pulse(f,3,10,17)
    press=pulse(f,13,18,26)
    climb=pulse(f,19,27,41)
    glide=pulse(f,33,42,53)
    bank(q,8.5*fail-3.6*press+8.8*climb-6*glide,5*fail-3*press+4*climb,6.*fail-2.8*press-10.*climb+4.*glide)
    p.x+=.012*fail-.021*press
    p.y+=.022*fail-.019*press+.042*climb
    for side,sign in [('l',1),('r',-1)]:
        lag=2.1 if sign<0 else 0.
        stroke=pulse(f,1+lag,7+lag,14+lag)
        effort=pulse(f,14+lag,21+lag,29+lag)
        drive=pulse(f,22+lag,29+lag,38+lag)
        fan(q,side,(22. if sign>0 else 13.)*stroke-7.*press+17.*effort-13.*drive,
            -7.*stroke-6.*effort+6.*drive,5.*effort-3.*drive)
        flop(q,side,9*(pulse(f,8+lag,13+lag,19+lag)-effort)+8*drive,4*stroke,sign)
        attempt(q,side,.74,f,1+lag,7+lag,13+lag)
        attempt(q,side,.90,f,14+lag,21+lag,30+lag)
        for j in (1,2):
            delta(q,f'antenna_{side}_{j:02}',sign*3*fail,-5*fail+4*press+3*climb,sign*2*glide)
    delta(q,'head',-3*fail,6*fail-4*press-7*climb,4*climb)
    for j in range(1,4):
        lag=1.6*j
        a=pulse(f,4+lag,10+lag,17+lag)
        b=pulse(f,22+lag,30+lag,45+lag)
        delta(q,f'abdomen_{j:02}',3.*b,-4.0*a+3.6*b,2.*a-3.6*b)
    return q,p

def articulate(name,f):
    if name=='DownedLoop':return grounded(f)
    if name=='KnockdownRecover':return rise(f)
    return falling(name,f)

def bone_pos(q,n):
    chain=[]
    i=ix[n]
    while i>=0:chain.append(i);i=par[i]
    w=rel[0].copy();w.identity()
    for j in reversed(chain):w=w@rel[j]@q[j].to_matrix().to_4x4()
    return w.translation
def pin_wing(q,p,side,x,weight):
    # Limit fore-aft scrub while the rim is taking the load. Let the outer
    # fan rotate around the contact rather than pushing the body down intact.
    wing='wing_'+side
    wrist=bone_pos(q,wing+'_01')
    tip=bone_pos(q,wing+'_04')
    weight*=ease(abs(tip.y-wrist.y),.18,.52)
    if weight<.001:return
    angle=(tip.x+p.x-x)/(tip.y-wrist.y)
    delta(q,wing+'_01',z=weight*max(-18,min(18,math.degrees(angle))))

def brake_edge(q,f):
    # Bank the loaded wing in a continuous arc around the current wrist.
    # Arrive nearly tangent to the floor, pause its forward slip, and peel
    # the trailing edge off before the wing changes azimuth again.
    weight=ease(f,16,24)*(1.-ease(f,50,59))
    if weight<=0:return
    az=path(f,(16,211),(20,211),(23,195),(27,150),(31,108),
            (34,94),(38,97),(40,94),(45,75),(50,64),(55,67))
    elev=path(f,(16,45),(20,27),(24,8),(28,-5),(31,-16),(35,-10),
              (38,-5),(40,4),(44,16),(49,4),(52,-1),(56,-2))
    tilt,az=radians(elev),radians(az)
    target=Vector((cos(tilt)*cos(az),cos(tilt)*sin(az),sin(tilt)))
    d=bone_pos(q,'wing_l_04')-bone_pos(q,'wing_l_01')
    turn=d.normalized().rotation_difference(target)
    world_delta(q,ix['wing_l_01'],Quaternion().slerp(turn,weight))

def drape(q,p,side,force,pivot='_01'):
    wing='wing_'+side
    gap=low(q,wing)+p.z-FLOOR
    target=.002+max(0.,(gap-.002)*(1.-force))
    for i in range(5):
        if abs(target-gap)<.00025:return
        test=q.copy();wing_lift(test,side,1.,pivot)
        derivative=low(test,wing)+p.z-FLOOR-gap
        if derivative<.001:break
        degrees=max(-8.,min(12.,(target-gap)/derivative))
        wing_lift(q,side,degrees,pivot)
        gap=low(q,wing)+p.z-FLOOR
        if degrees<0 and gap<.002:target=.002

def smooth(rows):
    # Symmetric filter avoids shifting the chest impact or the neutral seams.
    result=[]
    for f,(base,pos) in enumerate(rows):
        q=base.copy()
        for j,n in enumerate(names):
            width=(1.78 if n.startswith('wing') else 1.18 if n=='root' else .82)*min(1.,f/5.,(len(rows)-1-f)/5.)
            if width<.15:continue
            total=np.zeros(4)
            for t in range(max(0,f-4),min(f+5,len(rows))):
                a=rows[t][0][j]
                total+=np.array(a)*math.copysign(exp(-.5*((t-f)/width)**2),base[j].dot(a))
            q[j]=Quaternion(total).normalized()
        result.append((q,pos.copy()))
    return result

def settle(key,rows):
    rows=smooth(rows)
    dead=key=='Death'
    kd=key=='Knockdown'
    riseup=key=='KnockdownRecover'
    prone=key=='DownedLoop'
    hit=36 if dead else 29
    peak=18 if dead else 8
    if dead or kd:
        end=FLOOR-low(rows[hit][0],'core')
        high=rows[peak][1].z
    for f,(q,p) in enumerate(rows):
        l=r=0.
        ground=FLOOR-low(q,'core')
        if kd or dead:
            # Ballistic acceleration to the support plane. Exchange vertical
            # velocity for roll, not a second rigid upward translation.
            if peak<=f<hit:
                t=(f-peak)/(hit-peak)
                p.z=high+(end-high)*t*t
            if f>=hit:
                spring=(.019 if kd else .003)*pulse(f,hit,hit+3,hit+8)
                p.z=ground+spring
            if kd:
                r=pulse(f,17,24,35)
                l=.68*pulse(f,30,37,45)
                pin_wing(q,p,'r',.035,r)
            else:
                brake_edge(q,f)
                l=ease(f,28,32)*(1-ease(f,37,41))
                r=ease(f,36,46)*(1-ease(f,52,64))
                pin_wing(q,p,'l',-.438,l*.82)
        if prone:
            p.z=ground
            l=pulse(f,11,23,37)
            r=pulse(f,46,62,77)
        if riseup:
            liftoff=path(f,(19,-.42),(22,-.415),(25,-.356),(30,-.135,.043),(35,.001),(41,.11,.021))
            if f<=20:p.z=ground+.014*pulse(f,6,10,15)
            elif f<=41:p.z=liftoff+(p.z-liftoff)*ease(f,35,41)
            l=pulse(f,11,16,21)+pulse(f,18,22,31)
            r=pulse(f,4,10,17)+pulse(f,16,19,24)
            pin_wing(q,p,'r',.14,r*.55)
        p.z=max(ground,p.z)
        drape(q,p,'l',l)
        drape(q,p,'r',r)
        # Final safety against vertices shared between the thorax and wings.
        p.z=max(p.z,FLOOR-min(low(q,k) for k in groups))
    return rows

# The 510 most strained edge pairs from the first bake, shared across
# states. Keep vertex weights, original bone lengths and exact contact times.
pairs=np.asarray(json.loads((Path(__file__).with_name('flight_r5_edges.json')).read_text()),dtype=np.int32)
points,lookup=np.unique(pairs,return_inverse=True)
i0,i1=lookup.reshape(-1,2).T
p0=xyz[points].astype(float)
L0=np.linalg.norm(p0[i0,:3]-p0[i1,:3],axis=1)
skin_w=weights[points].astype(float)
n_b=len(names)
tree=np.eye(n_b)
for j in range(n_b-1,0,-1):tree[:,par[j]]+=tree[:,j]
valid=skin_w.nonzero()
sel,joints=valid
masks=skin_w[valid]
def gradient(q,limit):
    mat=[]
    for j,x in enumerate(q):
        m=rel[j]@x.to_matrix().to_4x4()
        mat.append(mat[par[j]]@m if j else m)
    warp=np.asarray([list(map(tuple,m@inv[j])) for j,m in enumerate(mat)])[:,:3,:]
    contrib=np.zeros((len(points),n_b,3))
    contrib[valid]=np.einsum('ajk,ak->aj',warp[joints],p0[sel])*masks[:,None]
    v=contrib.sum(axis=1)
    diff=v[i0]-v[i1]
    length=np.linalg.norm(diff,axis=1)
    ratio=length/L0
    ids=np.flatnonzero(ratio>limit)
    correction=np.zeros((n_b,3))
    if not len(ids):return correction
    # Spatial Jacobian of a skinned edge, accumulated over each joint's
    # descendants. Project small corrections into the allowed length region.
    origins=np.array([tuple(m.translation) for m in mat])
    dx=np.einsum('abc,bd->adc',contrib[i0[ids]]-contrib[i1[ids]],tree)
    dx-=((skin_w[i0[ids]]-skin_w[i1[ids]])@tree)[:,:,None]*origins[None,:,:]
    J=np.cross(dx,(diff[ids]/length[ids,None])[:,None,:])
    J[:,:2]=0.
    # Keep the wrist arc while using its distal joints for small relief.
    for j,name in enumerate(names):
        if name.startswith('wing') and name.endswith('01'):J[:,j]*=.76
    for _ in range(3):
        for a,k in enumerate(ids):
            jac=J[a]
            over=(length[k]-limit*L0[k])+(jac*correction).sum()
            if over>0.:correction-=jac*(over/(np.sum(jac*jac)+.000002))
    return correction

def relieve(key,rows):
    for step in range(11):
        pressure=np.array([gradient(q,1.885) for q,p in rows])
        if np.abs(pressure).max()<.00008:break
        # Spread the effort in time, then project again. This avoids a
        # one-sample corrective twitch at the peak of a kick.
        if step<8:
            pad=np.pad(pressure,((2,2),(0,0),(0,0)),mode='edge')
            pressure=sum(pad[j:j+len(rows)]*a for j,a in enumerate((.10,.23,.34,.23,.10)))
        for i,(q,p) in enumerate(rows):
            if i in (0,len(rows)-1):continue
            for j in range(2,n_b):
                axis=Vector(pressure[i,j])
                if axis.length<1.e-5:continue
                world_delta(q,j,Quaternion(axis.normalized(),min(.03,axis.length*.86)))
            if np.abs(pressure[i]).max()>.00001:
                ground=FLOOR-low(q,'core')
                if (key=='DownedLoop' or (key=='Knockdown' and i>=40)
                    or (key=='Death' and i>=46) or (key=='KnockdownRecover' and i<=20)):
                    p.z=max(ground,p.z-.002)
                p.z=max(ground,p.z)
                # The loaded left spar is already braced. Let its outer
                # joint absorb the residual bend without undoing wrist relief.
                if key=='Death' and 28<=i<=37:drape(q,p,'l',0.,'_03')
                for side in 'lr':drape(q,p,side,0.)
                p.z=max(p.z,FLOOR-min(low(q,k) for k in groups))
    return rows

def animate(name,rows):
    old=bpy.data.actions[PREFIX+name]
    old.name='Prior_'+name
    action=bpy.data.actions.new(PREFIX+name)
    action.use_fake_user=True
    slot=action.slots.new('OBJECT','Armature')
    layer=action.layers.new('Moth Flight')
    strip=layer.strips.new(type='KEYFRAME')
    bag=strip.channelbag(slot,ensure=True)
    def keys(b,prop,values):
        for j,col in enumerate(zip(*values)):
            fc=bag.fcurves.new(data_path='pose.bones["'+b+'"].'+prop,index=j,group_name=b)
            kp=fc.keyframe_points
            kp.add(len(rows))
            kp.foreach_set('co',[a for v in enumerate(col) for a in v])
            for k in kp:k.interpolation='LINEAR'
            fc.update()
    for j,n in enumerate(names):
        qs=[]
        for q,_ in rows:
            quat=q[j].normalized()
            if qs and quat.dot(qs[-1])<0:quat.negate()
            qs.append(quat)
        keys(n,'rotation_quaternion',qs)
    keys('root','location',[root_basis.inverted()@p for _,p in rows])
    for obj in bpy.data.objects:
        ad=obj.animation_data
        if obj.type=='ARMATURE' and ad and ad.action==old:
            ad.action=action
            ad.action_slot=slot
    old.user_remap(action)
    bpy.data.actions.remove(old)
    return action

for arm in (x for x in bpy.data.objects if x.type=='ARMATURE'):
    for j in arm.pose.bones:
        j.rotation_mode='QUATERNION'
        j.location=(0,0,0)
        j.scale=(1,1,1)
        j.rotation_quaternion=(1.,0.,0.,0.)

book={}
takes={}
for name,end in frames.items():
    take=[articulate(name,f) for f in range(end+1)]
    take=relieve(name,settle(name,take))
    # Between 60 Hz keys the skinned rim follows a chord. Leave a small
    # dynamic allowance at the two high-speed floor grazes (240 Hz readback).
    # Apply it at the distal spar only; never lift the entire contact pose.
    for i,(q,p) in enumerate(take):
        if name=='Knockdown' and 16<=i<=26:
            wing_lift(q,'r',.92*bell(i,21.,1.92),'_03')
        if name=='Death' and 26<=i<=35:
            wing_lift(q,'l',1.12*bell(i,30.5,1.53),'_03')
    if name=='Knockdown':
        base=take[-1]
    if name in ('DownedLoop','KnockdownRecover'):
        take[0]=base
    if name=='DownedLoop':take[-1]=base
    if name=='KnockdownRecover':take[-1]=source[name][-1]
    animate(name,take)
    takes[name]=take
    book[name]=dict(frames=len(take),hz=60,motion_cm=[[round(float(x)*100,3) for x in p] for q,p in take])
    print('R5 ACTION',name,len(take),flush=True)
(BATCH/'authored.json').write_text(json.dumps(book,indent=1))
for scene in bpy.data.scenes:
    for ob in scene.objects:
        if ob.type=='ARMATURE' and ob.animation_data and ob.animation_data.action:
            scene.frame_end=int(ob.animation_data.action.frame_range[1])
            break
    scene.render.fps=60
    scene.render.fps_base=1.
rig.animation_data.action=bpy.data.actions[PREFIX+'Idle']
rig.animation_data.action_slot=rig.animation_data.action.slots[0]
sc.frame_start=0
sc.frame_end=96
sc.frame_set(0)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(STAGE/'Moth_RiggedAnim.blend'),relative_remap=False)

# Animation-only centimetre export. Do not regenerate the mesh, materials, LOD or skeleton.
rig.animation_data.action=None
for pb in rig.pose.bones:
    pb.location=(0.,0.,0.)
    pb.rotation_quaternion=(1.,0.,0.,0.)
    pb.scale=(1.,1.,1.)
rig.data=rig.data.copy()
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
rig.scale=(100.,100.,100.)
bpy.context.view_layer.objects.active=rig
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
out=STAGE/'FBX_UE5_CM'
out.mkdir(exist_ok=True)
for name,end in frames.items():
    action=bpy.data.actions[PREFIX+name]
    for layer in action.layers:
        for strip in layer.strips:
            for channel in strip.channelbags:
                for fc in channel.fcurves:
                    if fc.data_path.endswith('.location'):
                        for k in fc.keyframe_points:k.co.y*=100.
                        fc.update()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    sc.frame_end=end
    sc.frame_set(0);bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(out/(action.name+'.fbx')),use_selection=True,
        object_types={'ARMATURE'},global_scale=1.,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        axis_forward='-Y',axis_up='Z',add_leaf_bones=False,primary_bone_axis='Y',secondary_bone_axis='X',
        bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.)
    print('R5 FBX',name,flush=True)
