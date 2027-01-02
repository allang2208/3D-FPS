"""Single use mimic reveal, cm. Bake all translations, scales and physical iron motion on the existing rig."""
from pathlib import Path
import sys,math,json,shutil
from math import sin,cos,pi,tau,sqrt,atan2,exp
import bpy
from mathutils import Vector,Matrix,Quaternion
sys.path.insert(0,str(Path(__file__).parent))
import export_chest_serpent_ue5_fbx as e
from attacks_v14 import interp,pulse,angles,BODY,NECK,smooth,mouth
from iron_v14 import Iron,tangent

out=e.SRC_ROOT/'V18_20261219'
animdir=out/'Exports/Animations'
for d in (animdir,out/'BlenderMaster'):d.mkdir(exist_ok=True,parents=True)
shutil.copy2(e.SRC_ROOT/'V17_20261219/links.json',out/'links.json')
bpy.ops.wm.open_mainfile(filepath=str(e.SRC_ROOT/'V17_20261219/BlenderMaster/ChestSerpent_V17_cm.blend'))
a=bpy.data.objects['SK_ChestSerpentMimic_Armature']
pb=a.pose.bones
s=bpy.context.scene
s.render.fps=60
N=78
s.frame_start=0;s.frame_end=N
# Earlier reveal clips key scale/translation on every joint. Idle does not.
# Clear unkeyed values before reading the donor; otherwise the end inherits the folded pose.
a.animation_data.action=None
e.reset_pose(a)
a.animation_data.action=bpy.data.actions['A_ChestSerpent_Idle']
a.animation_data.action_slot=a.animation_data.action.slots[0]
s.frame_set(0)
idle={b.name:b.matrix_basis.copy() for b in pb}
a.animation_data_clear()
obj=bpy.data.objects['SK_ChestSerpentMimic']
e.reset_pose(a)
bpy.data.actions['A_ChestSerpent_Reveal'].name='Reveal_V17_reference'
a.animation_data_create()
name='A_ChestSerpent_Reveal'
action=bpy.data.actions.new(name=name)
a.animation_data.action=action
action.use_fake_user=True
rest={b.name:b.matrix_local.copy() for b in a.data.bones}
head={n:m.translation for n,m in rest.items()}
origin=Vector((0,-69.,88.8152))
solver=Iron(a,out/'links.json')
lower=obj.vertex_groups['chest_lower'].index
bottom=[v.co.copy()-origin for v in obj.data.vertices if v.co.y< -38 and v.co.z<93 and any(g.group==lower and g.weight>.90 for g in v.groups)]
T=Matrix.Translation
def transform(frompt,to,rotation,scale=1.):
    return T(to) @ rotation.to_matrix().to_4x4() @ Matrix.Scale(scale,4) @ T(-frompt)
def place(bone,m):
    parent=pb[bone].parent
    matrices[bone]=m
    relative=matrices[parent.name].inverted()@m if parent else m
    pb[bone].matrix_basis=rest[bone].inverted()@relative@rest[bone]
def key(t,*keys):
    return interp(t,keys)
def animate(t):
    e.reset_pose(a)
    matrices.clear()
    matrices['root']=Matrix.Identity(4)
    # Anticipation: leave one real rim foot planted as the base extrudes along the floor.
    # Compression peaks before the rapid stroke. The coffer follows the column, not vice versa.
    load=pulse(t,.064,.207,.249,.40)
    punch=pulse(t,.236,.434,.465,.664)
    catch=pulse(t,.463,.636,.665,.874)
    settlewave=pulse(t,.67,.819,.848,1.08)
    tipover=key(t,(0,0),(.05,0),(.125,3.7),(.177,6.0),(.225,2.25),(.271,4.6),
                (.363,-7.8),(.459,-14.2),(.526,-11.1),(.645,11.6),(.702,8.6),
                (.822,-4.7),(.963,1.65),(1.14,0))
    sway=-.82*load+1.14*punch-.78*catch+.24*settlewave
    yaw=key(t,(0,0),(.068,0),(.192,-5.2),(.272,-6.6),(.434,9.4),(.546,6.6),
            (.664,-7.9),(.812,3.1),(.97,-1.2),(1.13,0))
    q=angles(tipover,4.85*sway,yaw)
    z=key(t,(0,0),(.12,0),(.166,2.1),(.212,10.7),(.246,14.6),(.276,15.7),(.316,24.5),
          (.376,60.3),(.433,97),(.489,111),(.527,108),(.62,84),(.675,76.8),(.80,94.7),
          (.947,86.83),(1.068,89.44),(1.20,88.8152))
    foot_clearance=-min((q@corner).z for corner in bottom)
    z=max(z,foot_clearance+.015)
    fore=key(t,(0,0),(.056,0),(.15,1.9),(.228,4.8),(.28,3.5),(.358,-8.6),(.461,-43),
             (.525,-62),(.649,-91),(.686,-88),(.822,-62),(.969,-72),(1.159,-69))
    foot=Vector((8.2*sway,fore,z))
    chest=transform(origin,foot,q)
    # The grounded bend rolls from under the rear edge into a loaded curve. Carry the
    # attachment point with the coffer; vary bend by arc station rather than scaling one tube.
    release=smooth(.154,.432,t)
    width=smooth(.054,.263,t)
    press=pulse(t,.091,.21,.27,.394)
    base=Vector((-11.6*press+4.4*punch-2.6*catch,
                 key(t,(0,3),(.071,3),(.174,13),(.252,25),(.339,29.7),(.437,25.2),(.61,27)),
                 19.8*(.052+.948*width)+10*(1-smooth(.064,.148,t))-1.05*pulse(t,.125,.175,.215,.30)))
    lower_socket=chest@Vector((0,-79,106))
    crown=lower_socket.lerp(chest@head['neck_05'],release)
    guides=[base]
    for j,f in enumerate((.149,.385,.691),1):
        bias=head[NECK[j]]-head['neck_01'].lerp(head['neck_05'],f)
        # Preload on one side; straighten as the mass shoots up, then flex back on the catch.
        phase=t-.046*f
        bow=pulse(phase,.10,.221,.263,.413)
        sling=pulse(phase,.235,.362,.398,.564)
        bend=pulse(phase,.47,.638,.672,.866)
        curve=Vector((-11.1*bow+7*sling-3*bend,-12.9*bow-10.8*sling+7.9*bend,2.45*bow))
        target=base.lerp(crown,f)+bias*release+curve*sin(pi*f)
        guides.append(target)
    guides.append(crown)
    for j in range(4):
        bn=NECK[j]
        vec=guides[j+1]-guides[j]
        restvec=a.data.bones[bn].tail_local-head[bn]
        # Keep muscular volume through the preloaded elbow, then unroll from the base up.
        sc=.102+.898*smooth(.084+.026*j,.295+.046*j,t)
        swing=restvec.rotation_difference(vec) if vec.length>.1 else Quaternion()
        rot=Quaternion().slerp(swing,smooth(.168+.008*j,.314+.018*j,t))
        place(bn,transform(head[bn],guides[j],rot,sc))
    place('neck_05',transform(head['neck_05'],crown,q,.17+.83*release))
    place('chest_lower',chest)
    spread=smooth(.17,.438,t)
    hinge=head['reveal_mantle']
    folded=Vector((0,-50,104)).lerp(hinge,spread)
    place('reveal_mantle',chest@transform(hinge,folded,Quaternion(),.155+.845*spread))
    # Distal stations trail the release. The first visible mass spreads horizontally
    # before the lid rises. The travelling bend and the terminal whip have different phases.
    cursor=base.copy()
    for i,n in enumerate(BODY):
        u=(i+.5)/20
        old=a.data.bones[n].tail_local-head[n]
        birth=.049+.135*u
        sc=.035+.965*smooth(birth,.264+.383*u,t)
        length=.032+.968*smooth(.041+.114*u,.252+.389*u,t)
        phase=t-.185*u
        sweep=pulse(phase,.072,.172,.256,.416)
        spring=pulse(phase,.242,.388,.427,.645)
        recoil=pulse(phase,.45,.59,.65,.885)
        lateral=atan2(old.x,old.y)*(1-.65*sweep)
        lateral+=(-.88*cos(1.82*pi*u+.16)+.05)*sweep
        lateral+=.49*sin(tau*u+.76)*spring+.30*sin(tau*u-1.42)*recoil
        lateral+=.176*sin(tau*u+.29)*pulse(phase,.682,.808,.828,1.034)
        planar=math.hypot(old.x,old.y)*length
        tip=smooth(.43,.99,u)
        nz=max(1.15,a.data.bones[n].tail_local.z*sc)+10*(1-smooth(.062,.153,t))
        nz+=tip*(19*pulse(t,.315,.507,.532,.682)+5.5*pulse(t,.68,.786,.819,1.026))
        nz+=1.05*smooth(.11,.21,t)*(1-sc)-.96*pulse(t,.13,.182,.214,.295)*(1-.46*u)
        end=Vector((cursor.x+sin(lateral)*planar,cursor.y+cos(lateral)*planar,nz))
        # Do not let a nearly packed link flip its dorsal axis inside the base.
        pitch_weight=smooth(.16,.52,length)
        aim=Vector((sin(lateral),cos(lateral),pitch_weight*(end.z-cursor.z)/max(.5,planar))).normalized()
        delta=e.seg_frame_mat(aim,Vector((0,0,1)))@e.seg_frame_mat(old.normalized(),Vector((0,0,1))).inverted()
        place(n,transform(head[n],cursor,delta.to_quaternion(),sc))
        cursor=end
    # Match the extracted arch exactly at takeoff. Attack lid and tongue share their established contact limits.
    cover=1-smooth(.018,.155,t)
    gape=key(t,(0,39),(.021,39),(.048,29),(.099,-29),(.132,-40),(.215,-14),(.297,-19),(.408,-35),(.516,-19),
             (.648,-35),(.731,-19),(.846,-23),(.997,-5),(1.086,-7),(1.22,-2.2))
    mouth(a,gape,1-smooth(.1,.235,t))
    pivot=head['chest_lid']
    lid=chest@T(Vector((0,-2*cover,-11.7*cover)))@transform(pivot,pivot,angles(gape,0,0))
    place('chest_lid',lid)
    flick=pulse(t,.415,.53,.716,.853)
    tongue=pb['tongue_01']
    tongue.scale*=1+.64*flick
    tongue.location+=tongue.bone.matrix_local.to_quaternion().inverted() @ Vector((0,-9,-3.65))*flick
    for j in range(1,5):
        b=pb['tongue_%02d'%j]
        b.rotation_quaternion=b.rotation_quaternion@angles((j*j*.63)*sin(36*t-.39*j)*flick,0,1.95*flick*sin(18*t+.3*j))
    for j,sign in [('L',-1),('R',1)]:
        b=pb['tongue_fork_'+j]
        b.rotation_quaternion=b.rotation_quaternion@angles(7*flick*sin(t*40+.78*sign),3*sign*flick,sign*11*flick)
    # End on the actual first idle pose including jaw, tongue and distal tail.
    settle=smooth(.94,1.3,t)
    for b in pb:
        if not b.name.startswith('iron_') and settle>0:b.matrix_basis=b.matrix_basis.lerp(idle[b.name],settle)
    bpy.context.view_layer.update()
    # Start with scaled attachment frames, then release the hanging chain to the same 120 Hz solver.
    ring_scale=.055+.945*smooth(.19,.424,t)
    mix=smooth(.389,.497,t)
    bind=[]
    for j,m in enumerate(solver.meta):
        b=pb[m['name']]
        x=Vector()
        for driver,w in m['skin'].items():
            delta=pb[driver].matrix@rest[driver].inverted()
            x+=(delta@solver.rest[j])*w
        par=b.parent
        pm=par.matrix@rest[par.name].inverted()
        mlocal=rest[b.name].inverted()@pm.inverted()@transform(solver.rest[j],x,pm.to_quaternion(),ring_scale)@rest[b.name]
        bind.append(mlocal)
    if t>=.38:solver.step(Vector())
    for j,m in enumerate(solver.meta):
        b=pb[m['name']]
        b.matrix_basis=bind[j].lerp(b.matrix_basis,mix) if mix>0 else bind[j]
matrices={}
last={}
for fr in range(N+1):
    s.frame_set(fr)
    animate(fr/60.)
    for b in pb:
        if b.name in last and b.rotation_quaternion.dot(last[b.name])<0:b.rotation_quaternion.negate()
        last[b.name]=b.rotation_quaternion.copy()
        for key_name in ('location','rotation_quaternion','scale'):
            b.keyframe_insert(data_path=key_name,frame=fr)
for label,fr in [('Latch',1),('Snap',8),('Breakout',9),('Load',16),('Rise',21),('Crest',30),('Threat',40),('Settle',64),('Idle',78)]:
    action.pose_markers.new(label).frame=fr
s.frame_set(0)
bpy.ops.object.select_all(action='DESELECT')
a.select_set(True)
bpy.context.view_layer.objects.active=a
bpy.ops.export_scene.fbx(filepath=str(animdir/(name+'.fbx')),use_selection=True,object_types={'ARMATURE'},global_scale=1.,
    apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',add_leaf_bones=False,primary_bone_axis='Y',secondary_bone_axis='X',
    armature_nodetype='NULL',bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
    bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.,axis_forward='-Y',axis_up='Z')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_V18_cm.blend'),relative_remap=True)
(out/'reveal.json').write_text(json.dumps(dict(name=name,seconds=N/60,source_fps=60,frames=N+1,markers={m.name:m.frame for m in action.pose_markers}),indent=2))
