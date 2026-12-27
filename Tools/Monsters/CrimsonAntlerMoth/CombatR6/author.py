"""Blender 5.1, 60 Hz. Repose the existing 36-bone moth on the R5 rest skeleton.
Run against the immutable pre-R6 master, never against a previously polished action.
"""
import bpy
import math, json, os, sys
from pathlib import Path
from math import sin, cos, pi, tau, radians, exp, floor
import numpy as np
from mathutils import Quaternion, Vector
from functools import lru_cache

SRC=Path(os.getenv('FPSGAME_MOTH_SRC', 'F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth'))
BATCH=Path(os.getenv('FPSGAME_MOTH_FLIGHT_BATCH','F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR6_20261227'))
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
frames=dict(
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

# Capture approved local poses. All later offsets are rotations about actual pivots,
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

def attack(key,f):
    # Keep exact neutral end poses and the 60 Hz combat clock. Pitch about +Y noses down.
    env=pop(f,0,10,frames[key]) if f<10 else 1.-ease(f,frames[key]-14,frames[key])
    if key=='Attack_Dive':
        t=path(f,(0,0,1),(11,10),(21,19),(26,26),(35,33),(39,38),(44,44),(55,55),(78,78,1))
        q,p=sample(key,t)
        p.x=path(f,(0,0),(7,-.056),(19,-.225),(24,-.184),(32,.04),(39,.42),(43,.48),(52,.20),(60,-.07),(71,.024),(78,0))
        p.y=path(f,(0,0),(16,.079),(26,.054),(37,-.038),(44,-.057),(54,.034),(66,-.016),(78,0))
        p.z=path(f,(0,.07),(5,.012),(12,.49,.095),(20,.882),(23,.848),(29,.532,-.077),(35,.056,-.050),(39,-.073),(43,-.015),(53,.285),(63,.036),(70,.100),(78,.07))
        load=pop(f,1,6,12); climb=pop(f,6,13,22); fold=pop(f,15,27,38); snap=pop(f,29,36,42)
        brake=pop(f,38,46,59); tail=pop(f,43,52,65)
        world_delta(q,ix['thorax'],rot(10*climb-14*fold+11*brake-5*tail,
            9*load-13*climb+25*fold-8*snap-19*brake+9*tail,6*climb-4*snap))
        twist(q,'head',0,8*climb-14*fold+8*brake)
        for side,s in [('l',1),('r',-1)]:
            wing_lift(q,side,12*load-26*climb-12*fold+15*brake-11*tail)
            world_delta(q,ix['wing_'+side+'_01'],rot(0,0,s*(16*fold-11*brake)))
            twist(q,'leg_fore_'+side+'_01',s*(11*fold-16*snap),-54*pop(f,25,35+(1-s)*1.5,46),s*(23*fold-29*snap))
            twist(q,'leg_fore_'+side+'_02',0,-17*snap+17*brake)
        drag=-14*climb+19*fold-15*brake+10*tail
    elif key=='Attack_AntlerRam':
        q,p=sample(key,path(f,(0,0,1),(16,17),(21,23),(28,31),(31,32),(38,39),(51,49),(72,72,1)))
        load=pop(f,0,17,26); hit=pop(f,21,29,35); pull=pop(f,31,38,49)
        p.x+=-.065*load+.109*hit-.098*pull+.056*pop(f,39,47,57)
        p.z+=.058*pop(f,1,9,19)-.032*hit+.068*pull
        world_delta(q,ix['thorax'],rot(6*load-4*hit,6*load-3*hit-8*pull,4*load))
        twist(q,'head',0,6*load-4*hit+9*pull)
        for side,s in [('l',1),('r',-1)]:
            wing_lift(q,side,10*load-19*hit+7*pull)
            twist(q,'wing_'+side+'_01',0,0,s*(15*load-9*pull))
        drag=10*load-12*hit+12*pull
    elif key=='Attack_MeleeSweep':
        q,p=sample(key,path(f,(0,0,1),(12,14),(18,20),(23,27),(29,30),(36,37),(41,44),(47,51),(50,54),(63,63),(84,84,1)))
        a=pop(f,14,23,33); b=pop(f,38,47,59); c=pop(f,48,57,69)
        p.x+=.067*a+.105*b-.093*c
        p.y+=-.11*a+.167*b-.061*c
        p.z+=.074*pop(f,23,34,45)+.083*c
        world_delta(q,ix['thorax'],rot(-12*a+17*b-9*c,5*a+6*b-7*c,-7*a+9*b-5*c))
        twist(q,'head',3*a-5*b,0,12*a-14*b)
        for side,s,k in [('l',1,a),('r',-1,b)]:
            twist(q,'leg_fore_'+side+'_01',s*22*k,-43*k,-s*17*k)
            wing_lift(q,side,-10*k)
        drag=9*a-12*b+8*c
    elif key=='Attack_WingGust':
        q,p=sample(key,path(f,(0,0,1),(23,23),(33,34),(46,47),(58,60),(84,84,1)))
        fan=pop(f,24,33,40)+.74*pop(f,50,58,66)
        load=pop(f,0,21,32)+.73*pop(f,35,48,59)
        push=pop(f,29,38,50)+.64*pop(f,55,64,76)
        p.x+=.063*load-.133*push
        p.z+=.09*load+.088*push
        world_delta(q,ix['thorax'],rot(3*load,10*load-14*fan+6*push))
        twist(q,'head',0,7*fan)
        for side,s in [('l',1),('r',-1)]:
            wing_lift(q,side,-8*fan+9*load)
            world_delta(q,ix['wing_'+side+'_01'],rot(0,0,-s*19*fan))
        drag=11*fan-9*push
    else:
        q,p=sample(key,f)
        bloom=pop(f,0,25,90)
        charge=ease(f,13,40)*(1.-ease(f,72,85))
        draw=pop(f,69,81,87); release=pop(f,81,86,92); recoil=pop(f,86,93,108)
        p.z+=.24*bloom+.058*charge*sin(.21*f)-.074*draw+.096*recoil
        p.x+=-.096*draw+.087*release-.19*recoil
        world_delta(q,ix['thorax'],rot(2*charge*sin(.17*f),-8*draw+10*release-8*recoil))
        for side,s in [('l',1),('r',-1)]:
            wing_lift(q,side,10*charge+9*draw-21*release+8*recoil)
            world_delta(q,ix['wing_'+side+'_01'],rot(0,0,-s*(28*charge-7*draw+16*release)))
        drag=7*draw-14*release+11*recoil
    for j in range(1,4):
        twist(q,f'abdomen_{j:02}',0,env*(drag*-.34+3.6*sin(.42*f-.56*j)),env*3.*sin(.28*f-.64*j))
    for side,s in [('l',1),('r',-1)]:
        for j in range(2,5):
            twist(q,f'wing_{side}_{j:02}',s*env*(1.6*j*sin(.41*f-.62*j)+.22*drag),0,s*env*2.6*sin(.28*f-.54*j))
        for j in (1,2):
            twist(q,f'antenna_{side}_{j:02}',0,env*(.41*drag+3.4*sin(.54*f-j*.5)),s*env*2.9*sin(.45*f-j*.5))
    return q,p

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
    rows=[attack(name,i) for i in range(end+1)]
    # A soft floor envelope, shared by all bones. No per-frame joint clamping.
    deficits=[max(0.,FLOOR+.035-p.z-min(low(q,g) for g in groups)) for q,p in rows]
    for i,(_,p) in enumerate(rows):
        p.z+=max(v*bell(i,j,4.) for j,v in enumerate(deficits))
    act=animate(name,rows)
    book[name]=dict(frames=len(rows),hz=60,motion_cm=[[round(v*100,3) for v in p] for _,p in rows])
    print('R6 ACTION',name,len(rows),flush=True)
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
    print('R6 FBX',name,flush=True)
