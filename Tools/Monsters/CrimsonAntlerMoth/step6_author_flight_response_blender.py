"""Blender 5.1, 60 Hz. Repose the existing 36-bone moth on the V3 rest skeleton.
Run against the immutable pre-R4 master, never against a previously polished action.
"""
import bpy
import math, json, os, sys
from pathlib import Path
from math import sin, cos, pi, tau, radians, exp, floor
import numpy as np
from mathutils import Quaternion, Vector
from functools import lru_cache

SRC=Path(os.getenv('FPSGAME_MOTH_SRC', 'F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth'))
BATCH=Path(os.getenv('FPSGAME_MOTH_FLIGHT_BATCH','F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227'))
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
frames=dict(Idle=96,FlyForward=72,Hit=36,Stun=96,Death=120,Knockdown=72,DownedLoop=96,KnockdownRecover=84,
            Attack_Dive=78,Attack_WingGust=84,Skill_Lullaby=120,Attack_AntlerRam=72,Attack_MeleeSweep=84)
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

# Capture V3 local poses. All later offsets are rotations about actual pivots,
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
def wing_lift(q,side,degrees):
    sign=1 if side=='l' else -1
    world_delta(q,ix['wing_'+side+'_01'],rot(x=sign*degrees))
def seat_wings(q,pos):
    for side in 'lr':
        part='wing_'+side
        # Rotate only the contacting side up around its wrist pivot. Adjust
        # the inner fold first, preserving distal drag and wrist thickness.
        for _ in range(4):
            gap=low(q,part)+pos.z-FLOOR
            if gap>=.003:break
            test=q.copy();wing_lift(test,side,2.)
            slope=(low(test,part)-low(q,part))*.5
            if slope<.0008:break
            wing_lift(q,side,min(18.,(.003-gap)/slope))
    pos.z=max(pos.z,FLOOR-min(low(q,'wing_l'),low(q,'wing_r')))

def living(key,f):
    n=frames[key]; u=f/n
    loop=key in ('Idle','FlyForward','Stun')
    a=tau*u
    env=1. if loop else sin(pi*u)**2
    flight=key in ('Idle','FlyForward')
    q,pos=sample(key,f)
    if flight:
        # Slight left-right impedance and a travelling wave along the 4 spar bones.
        # Both flight loops contain exactly four beats and the same end sample.
        beat=4*a-.70
        bank=(2.7 if key=='Idle' else 4.0)*sin(a-.1)+1.3*sin(2*a+.2)
        pos.y+=.021*sin(a+.32)
        pos.z+=.013*sin(2*a-1.20)
        twist(q,'thorax',bank,2.6*sin(beat-.7),1.7*sin(a+.8))
        twist(q,'head',-.62*bank,-1.65*sin(beat-.94),1.3*sin(a-1.1))
        for k,side in enumerate('lr'):
            sign=1-2*k
            for j in range(1,5):
                delay=(j-1)*.39
                lift=sign*(1.+j*.8)*sin(beat-delay-1.05)+1.6*sin(2*a+delay)*(.6 if j>1 else 1.)
                twist(q,f'wing_{side}_{j:02}',lift,sign*1.9*cos(beat-delay),sign*(1.4+.42*j)*cos(beat-delay-.4))
    else:
        # Delayed wing tip follow-through only. Keep the strike, chest/eye
        # and gust release transforms on their authored combat frames.
        beat=(7 if key=='Stun' else 3 if key=='Skill_Lullaby' else 2)*a
        for side,sign in [('l',1),('r',-1)]:
            for j in (2,3,4):
                lag=.62*j-.3*sign
                twist(q,f'wing_{side}_{j:02}',sign*env*(2+j)*sin(beat-lag),env*2*cos(beat-lag),env*sign*2.6*sin(beat-lag-.8))
    for j in range(1,4):
        twist(q,f'abdomen_{j:02}',env*3.6*sin(a-.39*j),env*3.5*sin(beat-.6*j-1),env*2*sin(2*a-.65*j))
    for si,side in enumerate('lr'):
        sign=1-si*2
        for j in (1,2):
            lag=.9*j+.23*si
            twist(q,f'antenna_{side}_{j:02}',env*sign*3*sin(beat-lag),env*4.3*cos(beat-lag),env*sign*4*sin(2*a-lag))
        for i,kind in enumerate(legs):
            lag=.53*i+.21*sign
            twist(q,f'leg_{kind}_{side}_02',env*sign*2.*sin(a+lag),env*3.*cos(beat-1.1-lag))
            twist(q,f'leg_{kind}_{side}_03',0,env*4.*cos(beat-1.8-lag),env*sign*3.*sin(2*a-lag))
    return q,pos

# Use one stable weight-bearing pose at all three knockdown seams.
flat=sample('Knockdown',72)
def fall(key,f):
    down=key=='DownedLoop';recover=key=='KnockdownRecover'
    dead=key=='Death'; knock=key=='Knockdown'
    u=f/frames[key]
    if knock:
        # Sharp hit, failed compensating flap, then accelerate to an offset contact.
        t=path(f,(0,0,1.1),(5,6),(11,11),(20,21),(29,36,1.8),(35,43),(45,53),(72,72))
        q,pos=sample(key,t)
        roll=path(f,(0,0),(6,-16),(14,9),(22,26),(29,-3),(34,7),(43,-2),(53,0))
        yaw=path(f,(0,0),(6,-12),(18,-32),(26,-4),(34,14),(47,7),(72,7))
        pitch=path(f,(0,0),(6,8),(15,-5),(29,0),(34,-5),(45,0))
        pos.x=path(f,(0,0,0),(6,-.104),(14,-.14),(25,-.158),(31,-.174),(38,-.175),(52,-.155))
        pos.y=path(f,(0,0),(8,.065),(15,.092),(25,-.057),(29,-.113,-.013),(36,-.159),(50,-.142))
        pos.z=path(f,(0,.07),(8,.181),(14,.15),(21,.012),(26,-.212),(29,-.46,-.075),(34,-.361),(42,-.446),(49,-.428),(56,-.45))
        impact=29
        contact=ease(f,28,29)
        settle=ease(f,37,64)
        height=path(f,(29,0),(34,.052),(40,0),(44,.013),(49,0))
        settle_load=contact
        strain=pop(f,1,9,24)
        thrash=0.
    elif dead:
        # A failed lift on the right turns the flight path into a banked hook.
        # The low wing brakes first. The abdomen follows the thorax into the skid.
        t=path(f,(0,0),(4,5),(13,14),(19,21),(27,33),(36,49,1.4),(44,57),(58,73),(76,90),(100,111),(120,120))
        q,pos=sample(key,t)
        roll=path(f,(0,0),(6,21),(14,38),(21,18),(28,-26),(34,-12),(36,-7),(42,6),(51,0),(70,0))
        yaw=path(f,(0,0),(9,24),(17,48),(25,37),(32,6),(37,-14),(46,-19),(58,-10),(80,-11))
        pitch=path(f,(0,0),(7,15),(15,19),(23,4),(31,-9),(36,1),(42,-4),(53,0))
        pos.x=path(f,(0,0),(7,-.052),(15,-.155),(24,-.225),(36,-.20,.002),(46,-.176),(60,-.174))
        pos.y=path(f,(0,0),(9,.113),(16,.165),(25,.082),(36,-.111,-.018),(43,-.176),(53,-.191))
        pos.z=path(f,(0,.07),(6,.137),(13,.098),(18,.104),(23,.073),(30,-.112),(36,-.463,-.068),(44,-.421),(55,-.458))
        impact=36
        contact=ease(f,35,36)
        height=path(f,(36,0),(40,.028),(46,0),(51,.006),(55,0))
        settle=ease(f,41,68)
        settle_load=contact
        strain=pop(f,0,8,22)
        thrash=0.
    elif down:
        q=[v.copy() for v in flat[0]];pos=Vector((-.155,-.142,-.45))
        phase=tau*u
        # Two staggered attempts to right the body, not a repeated whole-body bounce.
        thrash=pop(f,7,14,29)+.48*pop(f,54,61,79)
        yaw=7+1.8*thrash
        roll=.86*thrash
        pitch=-1.4*thrash
        impact=-80
        settle=settle_load=contact=1.
        height=strain=0.
    else:
        t=path(f,(0,0),(9,6),(15,14),(22,21),(32,35),(42,47),(57,62),(84,84))
        q,pos=sample(key,t)
        settle=1-ease(f,2,23)
        roll=path(f,(0,0),(8,3),(17,-10),(25,-19),(33,10),(43,-7),(54,4),(70,0))
        pitch=path(f,(0,0),(10,-4),(24,5),(32,8),(46,-4),(56,0))
        yaw=path(f,(0,7),(10,4),(24,21),(36,7),(47,-6),(67,0))
        pos.x=path(f,(0,-.155),(11,-.164),(25,-.121),(41,.046),(56,.018),(84,0))
        pos.y=path(f,(0,-.142),(13,-.145),(23,-.126),(39,.031),(53,.05),(67,-.014),(84,0))
        pos.z=path(f,(0,-.45),(13,-.452),(21,-.402),(31,-.10),(41,.118),(51,.236),(64,.047),(77,.094),(84,.07))
        impact=-80
        contact=1-ease(f,14,24)
        settle_load=1-ease(f,11,29)
        strain=pop(f,6,16,36)
        height=0.
        thrash=0.
    q=[r.slerp(flat[0][j],settle) for j,r in enumerate(q)]
    root_turn=rot(x=roll,y=pitch,z=yaw)
    q[0]=root_basis.inverted()@root_turn@root_basis@q[0]
    def ring(delay,period=14.,decay=11.):
        if down or recover:return 0.
        g=f-impact-delay
        return sin(tau*g/period)*exp(-g/decay)*(1-ease(f,60 if knock else 87,71 if knock else 111)) if g>0 else 0.
    if dead:
        settle_load*=ease(f,33,41)
    # Hinged wing lag. Lower leading edge is caught by the floor while
    # the opposite distal fan continues its stroke and then loses tension.
    for si,side in enumerate('lr'):
        sg=1-2*si
        for j in range(1,5):
            lead=(j-1)*1.18
            if knock:
                drive=(.48 if j==1 else .25)*(19*pop(f-lead,0,5,12)-25*pop(f-lead,6,13,22)+20*pop(f-lead,14,22,29))
                drive*=1.0 if not si else .36
            elif dead:
                drive=(.49 if j==1 else .20)*((24*pop(f-lead,0,9,20)-33*pop(f-lead,11,17,29)) if si else (-18*pop(f-lead,0,11,23)+31*pop(f-lead,11,22,34)))
            elif down:
                drive=-(3.6 if j==1 else 2.5)*(.42 if si else 1)*thrash
            else:
                drive=(.4 if j==1 else .26)*(22*pop(f-lead,1,11,22)-24*pop(f-lead,13,21,34)+19*pop(f-lead,23,32,42))
            delayed=ring(1.0+lead+4*si,16+si*3,12)
            drive+=(-6.8 if j==1 else -4.0)*delayed
            # Rest silhouette: one open fan vs a broken, slack trailing fan.
            fold=((-6 if si else 11) if dead else (-2 if si else 3.6))*settle_load
            twist(q,f'wing_{side}_{j:02}',sg*drive, .32*drive,sg*(fold+.45*drive))
        for j in (1,2):
            d=ring(2.5+j*1.6+si,10,13)
            twist(q,f'antenna_{side}_{j:02}',sg*(3*strain+9*d+3*thrash),8*d-7*strain,sg*(4*thrash+2.8*settle_load))
        for i,kind in enumerate(legs):
            g=f-(impact+7+i*3+si*2)
            last=(pop(g,14,19,27)+.4*pop(g,34,37,43)) if dead else 0.
            recoil=ring(1.4*i+si,11+i,13)
            k=8*strain+9*recoil+thrash*(6+1.2*i)+last*(10-i)
            twist(q,f'leg_{kind}_{side}_01',sg*k*.37,-k*.46)
            twist(q,f'leg_{kind}_{side}_02',sg*k*.39,k*.75+(6. if dead else 0.)*settle_load)
            twist(q,f'leg_{kind}_{side}_03',sg*k*.55,-k*1.05-(9. if dead else 0.)*settle_load)
    for j in (1,2,3):
        twist(q,f'abdomen_{j:02}',.20*roll+4.6*ring(2.2*j)+2.8*thrash,
              5.2*strain-6.1*ring(j*2.,17,13)+2.*thrash-1.6*dead*settle_load,
              .07*(yaw-7*settle_load) if not dead else .07*yaw)
    twist(q,'head',-.17*roll,6*ring(1.7)-3.8*thrash,-.22*roll)
    if dead:
        wing_lift(q,'r',-21.0*ease(f,43,81)-2.2*pop(f,64,70,77))
    return q,pos,contact,height

def smooth_landing(key,raw):
    # Filter in local quaternion space with antipodal alignment. Leave contact
    # times, strike timings, and shared end poses exact. Solve support last.
    for f,(original,start,contact,height) in enumerate(raw):
        q=original.copy()
        pos=start.copy()
        pen=min(1.,f/4.,(len(raw)-1-f)/4.)
        for j,n in enumerate(names):
            wing=n.startswith('wing')
            width=(1.7 if wing else 1.22 if n=='root' else .84)*pen
            if width<=.12:continue
            val=np.zeros(4)
            for k in range(max(f-5,0),min(f+6,len(raw))):
                cand=raw[k][0][j]
                val+=np.array(cand)*math.copysign(exp(-.5*((k-f)/width)**2),cand.dot(original[j]))
            q[j]=Quaternion(val).normalized()
        ground=FLOOR-low(q,'core')
        if key in ('Knockdown','Death'):
            first,hit,peak=(8,29,.181) if key=='Knockdown' else (18,36,.104)
            if first<=f<hit:
                g=(f-first)/(hit-first)
                bottom=-.422+(ground+.422)*ease(f,hit-5,hit)
                pos.z=peak+(bottom-peak)*g*g
        pos.z=max(ground,pos.z*(1.-contact)+(ground+height)*contact)
        seat_wings(q,pos)
        yield q,pos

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
for name,end in frames.items():
    impacted=name in ('Death','Knockdown','KnockdownRecover','DownedLoop')
    rows=[(fall if impacted else living)(name,i) for i in range(end+1)]
    if impacted:rows=list(smooth_landing(name,rows))
    if name in ('Idle','FlyForward','DownedLoop','Stun'):rows[-1]=rows[0]
    act=animate(name,rows)
    book[name]=dict(frames=len(rows),hz=60)
    if impacted:
        book[name]['motion_cm']=[[round(a*100,2) for a in p] for q,p in rows]
    print('R4 ACTION',name,len(rows),flush=True)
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
sc.frame_end=frames['Idle']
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
    print('R4 FBX',name,flush=True)
