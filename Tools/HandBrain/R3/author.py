"""R3: plant the sweep, transfer the project's articulated hand, bake both at 60 Hz."""
import bpy,json,numpy as np,math
from mathutils import Vector,Matrix,Quaternion
from pathlib import Path
P=Path(__file__).resolve().parents[3]
SRC=P/'SourceAssets/HandBrain20260910'
OUT=SRC/'CombatR3'
OUT.mkdir(parents=True,exist_ok=True)
DONOR=P/'SourceAssets/FleshHand20260926'
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.open_mainfile(filepath=str(SRC/'CombatR2/HandBrain_CombatR2.blend'))
sc=bpy.context.scene
sc.render.fps=60
sc.frame_start=1
rig=bpy.data.objects['SK_HandBrain']
rig.data.pose_position='POSE'
arm=bpy.data.objects['HandBrain_AttackArm']
bones=rig.pose.bones
def play(r,a):
    r.animation_data_create()
    r.animation_data.action=a
    if a and a.slots:r.animation_data.action_slot=a.slots[0]

def vertices(mesh):
    m=mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    xyz=np.empty(len(m.vertices)*3,np.float32)
    m.vertices.foreach_get('co',xyz)
    return xyz.reshape(-1,3).astype(float)

def ramp(t):
    t=max(0.,min(1.,t))
    return t*t*(3-2*t)
def ease(t,a,b):return ramp((t-a)/(b-a))
def hump(t,a,b,c,d):return ease(t,a,b)*(1-ease(t,c,d))
def spin(axis,degrees):return Quaternion(axis,math.radians(degrees))
def turn(b,q):
    r=b.bone.matrix_local.to_quaternion()
    b.rotation_quaternion=r.inverted()@q@r@b.rotation_quaternion
def local(b,m):
    b.matrix_basis=b.bone.convert_local_to_pose(m,b.bone.matrix_local,parent_matrix=b.parent.matrix,
                                               parent_matrix_local=b.parent.bone.matrix_local,invert=True)
def key(r,poses,name):
    act=bpy.data.actions.new(name)
    act.use_fake_user=True
    play(r,act)
    last={}
    for frame,basis in enumerate(poses,1):
        for k,mat in basis.items():
            b=r.pose.bones[k]
            b.rotation_mode='QUATERNION'
            b.matrix_basis=mat
            if k in last and last[k].dot(b.rotation_quaternion)<0:b.rotation_quaternion.negate()
            last[k]=b.rotation_quaternion.copy()
            for ch in ('location','rotation_quaternion','scale'):
                b.keyframe_insert(ch,frame=frame,group=k)
    play(r,None)
    return act
def sample(name):
    act=bpy.data.actions[name]
    play(rig,act)
    result=[]
    for i in range(int(act.frame_range[1])):
        sc.frame_set(i+1)
        result.append(({b.name:b.matrix_basis.copy() for b in bones},bones['arm_mount'].matrix.copy()))
    play(rig,None)
    return result
def select(r,objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in [r]+objects:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active=r
def export(name,animation):
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+'.fbx')),use_selection=True,object_types={'ARMATURE','MESH'},
        path_mode='STRIP',embed_textures=False,add_leaf_bones=False,bake_anim=animation,mesh_smooth_type='FACE',
        bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0,
        bake_anim_use_all_bones=True,axis_forward='-Y',axis_up='Z')
def export_clip(r,act):
    play(r,act)
    sc.frame_end=round(act.frame_range[1])
    sc.frame_set(1)
    export(act.name,True)

report={'fps':60,'contact_frames_zero_based':[75,85],'sweep':{}}
clips={}
for side,label in [(1,'Positive'),(-1,'Negative')]:
    input_frames=sample('Sweep_'+label)
    play(rig,bpy.data.actions['Sweep_'+label])
    sc.frame_set(77)
    plant=input_frames[76][1].copy()
    plant.translation.z+=.001-vertices(arm)[:,2].min()
    play(rig,None)
    poses=[]
    for i,(basis,mount) in enumerate(input_frames):
        t=i/60.
        # No edits to live contact (0.75..1.07). Commit to a fixed fist after the
        # sweep, compress over it, then pull free. Parent motion cannot drag it.
        weight=ease(t,1.075,1.25)*(1-ease(t,85/60,1.73))
        for name,m in basis.items():
            bones[name].matrix_basis=m.lerp(input_frames[76][0][name],weight) if name.startswith('attack_') else m
        if t>1.07:
            drop=hump(t,1.139,1.325,1.34,1.58)
            lift=hump(t,1.34,1.57,1.58,1.81)
            settle=hump(t,1.60,1.81,1.815,2.0)
            recoil=drop-.39*lift+.13*settle
            tip=hump(t,1.183,1.354,1.36,1.625)-.34*hump(t,1.38,1.607,1.62,1.86)+.11*hump(t,1.63,1.825,1.84,2.0)
            n=bones['neck']
            turn(n,spin((0,1,0),-7.6*recoil)@spin((0,0,1),side*5.8*recoil))
            n.location+=n.bone.matrix_local.to_quaternion().inverted()@Vector((-.049*recoil,.012*side*recoil,-.048*recoil))
            turn(bones['cranium'],spin((0,1,0),-5.6*tip)@spin((0,0,1),side*8.1*tip)@spin((1,0,0),side*3.4*tip))
            for j in range(8):
                a=j*math.tau/8
                turn(bones['crown_%02d'%j],spin((-math.sin(a),math.cos(a),0),4.5*(tip-recoil*1.6)))
            bpy.context.view_layer.update()
            desired=mount.lerp(plant,weight)
            joint=bones['arm_mount']
            local(joint,desired)
            if i<75:
                # Cubic fall with non-zero pre-contact velocity. Solve angular
                # elevation around the shoulder, not a translation of the wrist.
                u=(t-1.07)/.18
                goal=.001+(.542828-.001)*(1-u*u*(2-u))
                for _ in range(3):
                    bpy.context.view_layer.update()
                    surface=vertices(arm)
                    p=surface[np.argmin(surface[:,2])]
                    offset=goal-p[2]
                    if abs(offset)<.00002:break
                    q=Quaternion((0,1,0),offset/max(.85,desired.translation.x-p[0]))
                    adjusted=q.to_matrix().to_4x4()@desired
                    adjusted.translation=desired.translation
                    desired=adjusted
                    local(joint,desired)
        poses.append({b.name:b.matrix_basis.copy() for b in bones})
    act=key(rig,poses,'A_HB_Sweep_'+label+'_R3')
    play(rig,act)
    coords=[]
    for i in range(122):
        sc.frame_set(1+i)
        coords.append(vertices(arm))
    coords=np.array(coords)*100
    z=coords[:,:,2].min(1)
    support=coords[75,:,2]<z[75]+3.
    slip=np.linalg.norm(coords[75:86,support]-coords[75,support],axis=2)
    stats=dict(min_cm=float(z.min()),floor_cm=z[75:86].tolist(),max_plant_drift_cm=float(slip.max()),
               sample_count=int(support.sum()),fall_cm=z[64:76].tolist(),lift_cm=z[85:97].tolist())
    print('R3_PLANT',label,stats,flush=True)
    if z.min()<-.08 or z[75:86].max()>.2 or slip.max()>.03:raise RuntimeError('Plant failed')
    report['sweep'][label]=stats
    clips[label]=act

source=sample('Grasp')
poses=[]
for i,(basis,_) in enumerate(source):
    t=i/60.
    for name,m in basis.items():bones[name].matrix_basis=m
    for t0,s in [(1.35,1),(1.95,-1)]:
        press=hump(t,t0-.19,t0+.02,t0+.045,t0+.25)-.36*hump(t,t0+.09,t0+.26,t0+.27,t0+.49)
        turn(bones['neck'],spin((0,0,1),s*3.2*press))
        n=bones['neck']
        n.location+=n.bone.matrix_local.to_quaternion().inverted()@Vector((.022*press,0.,-.039*press))
        turn(bones['cranium'],spin((1,0,0),-s*3.1*press))
    poses.append({b.name:b.matrix_basis.copy() for b in bones})
clips['Grasp']=key(rig,poses,'A_HB_Grasp_R3')
play(rig,clips['Grasp'])
skull=[]
for i in range(172):
    sc.frame_set(i+1)
    skull.append(bones['cranium'].matrix@bones['cranium'].bone.matrix_local.inverted())
play(rig,None)

# Take the anatomically fitted charge grip, independent of wrist orientation.
with bpy.data.libraries.load(str(DONOR/'Charge/FleshHand_Charge.blend')) as (f,to):
    to.objects=[name for name in f.objects if name.startswith('RIG_FleshHand')]
    to.actions=['A_FleshHand_ChargeRush']
donor=to.objects[0]
sc.collection.objects.link(donor)
donor.hide_set(False)
donor.hide_viewport=False
donor.data.pose_position='POSE'
play(donor,to.actions[0])
sc.frame_set(5)
closed={}
for b in donor.pose.bones:
    r=b.bone.matrix_local.to_3x3()
    closed[b.name]=r@b.matrix_basis.to_3x3()@r.inverted()
print('R3_BIND',donor.name,math.degrees(closed['index_02'].to_quaternion().angle),flush=True)
if closed['index_02'].to_quaternion().angle<.8:raise RuntimeError('No grip')
with bpy.data.libraries.load(str(DONOR/'LocalRig/FleshHand_Green_WithLODs.blend')) as (f,to):
    to.objects=['SK_FleshHand_Green_LOD1','SK_FleshHand_Green_LOD2']
src=to.objects
skeleton=bpy.data.armatures.new('HB_GraspCarpus')
crow=bpy.data.objects.new('SK_HB_Articulated',skeleton)
sc.collection.objects.link(crow)
select(crow,[])
bpy.ops.object.mode_set(mode='EDIT')
root=skeleton.edit_bones.new('root')
root.head=(0,0,0);root.tail=(0,0,.15)
transforms=[]
for i in range(8):
    a=math.radians(22.5+45*i)
    prefix='h%d_'%i
    size=[.696,.638,.606,.625,.625,.606,.638,.696][i]
    lean=math.radians([26,32,28,30,30,28,32,26][i])
    height=[1.68,1.655,1.68,1.672,1.672,1.68,1.655,1.68][i]
    facing=Matrix.Rotation(a-math.pi*.5,3,'Z')
    mir=Matrix.Diagonal(Vector((-1 if i%2 else 1,1,1)))
    A=facing@Matrix.Rotation(-lean,3,'X')@mir
    radius=[.407,.355,.37,.365,.365,.37,.355,.407][i]
    start=Vector((radius*math.cos(a),radius*math.sin(a),height))
    T=Matrix.Translation(start)@A.to_4x4()@Matrix.Scale(size,4)@Matrix.Translation(Vector((-.025,0,0)))
    transforms.append((A,T,a,facing))
    for bone in donor.data.bones:
        if bone.name=='root':continue
        b=skeleton.edit_bones.new(prefix+bone.name)
        b.head=T@bone.head_local
        b.tail=T@bone.tail_local
        b.parent=root if bone.parent.name=='root' else skeleton.edit_bones[prefix+bone.parent.name]
bpy.ops.object.mode_set(mode='OBJECT')
hands=[]
for i,(A,T,a,_) in enumerate(transforms):
    original=src[0 if i in (0,7) else 1]
    ob=original.copy()
    ob.data=original.data.copy()
    ob.parent=None
    ob.modifiers.clear()
    ob.matrix_world=Matrix.Identity(4)
    ob.hide_viewport=ob.hide_render=False
    sc.collection.objects.link(ob)
    ob.hide_set(False)
    ob.data.transform(T)
    if A.determinant()<0:ob.data.flip_normals()
    bpy.context.view_layer.objects.active=ob
    if ob.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in ob.data.polygons:p.use_smooth=True
    for g in ob.vertex_groups:g.name='h%d_'%i+g.name
    hands.append(ob)
bpy.ops.object.select_all(action='DESELECT')
for ob in hands:ob.select_set(True)
bpy.context.view_layer.objects.active=hands[0]
bpy.ops.object.join()
skin=bpy.context.object
skin.name='GraspDigits'
skin.parent=crow
skin.modifiers.new('Finger deformation','ARMATURE').object=crow
donor.hide_render=True
donor.hide_set(True)
donor.hide_viewport=True
# Each joint flexes in its own original anatomical plane. Transform through
# the mirrored bind frames rather than treating euler channels as interchangeable.
bind={}
for b in crow.pose.bones:
    if b.name=='root':continue
    j=int(b.name[1])
    A=transforms[j][0];rest=b.bone.matrix_local.to_3x3()
    bind[b.name]=(rest.inverted()@A@closed[b.name[3:]]@A.transposed()@rest).to_quaternion()
    if bind[b.name].w<0:bind[b.name].negate()
def curl(t,j,bone):
    f,segment=bone.split('_')
    order={'little':0,'ring':1,'middle':2,'index':3,'thumb':4}[f]
    n={'metacarpal':0,'01':1,'02':2,'03':3}[segment]
    phase=[0,.016,.027,.04,.078,.060,.049,.031][j]
    power=0.
    for hit,polarity in [(1.35,1),(1.95,-1)]:
        # Alternate the leading side and allow the thumb to oppose last.
        lead=phase if polarity>0 else .078-phase
        lag=lead*.54+.012*order+.037*(n-1)
        if f=='thumb':lag=lead*.5+.117+.016*(n-1)
        start=hit-.32+lag
        end=hit-.144+lag
        finish=hit+.105+(.01 if f=='thumb' else .042+.012*(3-n))
        grip=ease(t,start,end)*(1-ease(t,finish,finish+.23))
        power=max(power,grip)
    # Small preparatory closing beats for the two lock-ons.
    preload=.19*hump(t,.10+phase,.3+phase,.31+phase,.55+phase)+.19*hump(t,.64+phase,.87+phase,.9+phase,1.08+phase)
    return min(1.,.042+preload+.958*power)

cposes=[]
for i in range(172):
    t=i/60.
    ext=hump(t,0,.44,2.27,2.81)
    spread=.055+.945*ext
    frame={'root':Matrix.Identity(4)}
    for j,(A,T,a,facing) in enumerate(transforms):
        name='h%d_wrist'%j
        b=crow.data.bones[name]
        rest=b.matrix_local
        delay=.022*math.cos(a)
        squeeze=sum(hump(t,x-.18+delay,x+.015+delay,x+.07,x+.36) for x in (1.35,1.95))
        sway=3*math.sin(a*1.9+4.4*t)*ext
        flex=(4*ext-10*squeeze+sway*.67)*ext
        q=spin(facing@Vector((1,0,0)),flex)@rest.to_quaternion()
        c=Vector((0,0,1.60))
        loc=c+(rest.translation-c)*spread+Vector((0,0,.042*ext-.052*squeeze))
        desired=skull[i]@Matrix.LocRotScale(loc,q,Vector((spread,)*3))
        frame[name]=rest.inverted()@desired
        for k,goal in bind.items():
            if not k.startswith('h%d_'%j) or k.endswith('wrist'):continue
            amount=1. if k.endswith('_palm') else curl(t,j,k[3:])
            frame[k]=Quaternion().slerp(goal,amount).to_matrix().to_4x4()
    cposes.append(frame)
action=key(crow,cposes,'A_HB_FingerCurl_R3')
play(crow,action);play(rig,clips['Grasp'])
sc.frame_end=172;sc.frame_set(82)
bpy.data.objects['HandBrain_CrownHands'].hide_set(True)
bpy.data.objects['HandBrain_CrownHands'].hide_render=True
select(crow,[skin])
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'HandBrain_CombatR3.blend'))
crow.data.pose_position='REST'
export('SK_HB_Crown_R3',False)
crow.data.pose_position='POSE'
export_clip(crow,action)
select(rig,[])
for clip in clips.values():export_clip(rig,clip)
report['crown']={'bones':len(crow.data.bones),'skin_tris':len(skin.data.loop_triangles),'digit_joints':120}
(OUT/'rig.json').write_text(json.dumps(report,indent=2))
print('R3_EXPORTED',report['crown'],flush=True)
