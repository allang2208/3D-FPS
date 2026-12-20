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

out=e.SRC_ROOT/'V17_20261219'
animdir=out/'Exports/Animations'
for d in (animdir,out/'BlenderMaster'):d.mkdir(exist_ok=True,parents=True)
shutil.copy2(e.SRC_ROOT/'V15_20261219/links.json',out/'links.json')
import mantle_v17 as mantle
collar,links=mantle.support_geometry()
bpy.ops.wm.open_mainfile(filepath=str(e.SRC_ROOT/'V15_20261219/BlenderMaster/ChestSerpent_V15_cm.blend'))
a=bpy.data.objects['SK_ChestSerpentMimic_Armature']
pb=a.pose.bones
s=bpy.context.scene
s.render.fps=60
N=78
s.frame_start=0;s.frame_end=N
a.animation_data.action=bpy.data.actions['A_ChestSerpent_Idle']
a.animation_data.action_slot=a.animation_data.action.slots[0]
s.frame_set(0)
idle={b.name:b.matrix_basis.copy() for b in pb}
a.animation_data_clear()
obj=bpy.data.objects['SK_ChestSerpentMimic']
mantle.attach(a,obj)
idle['reveal_mantle']=Matrix.Identity(4)
e.reset_pose(a)
lods=mantle.export(a,obj,out,collar,links)
a.animation_data_create()
name='A_ChestSerpent_Reveal'
action=bpy.data.actions.new(name=name)
a.animation_data.action=action
action.use_fake_user=True
rest={b.name:b.matrix_local.copy() for b in a.data.bones}
head={n:m.translation for n,m in rest.items()}
origin=Vector((0,-69.,88.8152))
solver=Iron(a,out/'links.json')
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
    # Rotate about the actual contact foot rather than the coffer centre.
    z=key(t,(0,0),(.044,0),(.1,2.6),(.154,1.8),(.21,12),(.28,44),(.403,89),
          (.492,106),(.541,104),(.696,78.8),(.835,93.1),(1.02,87.2),(1.19,88.8152))
    fore=key(t,(0,0),(.068,0),(.15,1.65),(.26,-4),(.46,-47),(.583,-76),(.67,-87),(.84,-63),(1.04,-71),(1.18,-69))
    sway=pulse(t,.112,.375,.41,.749)-.57*pulse(t,.49,.70,.74,1.04)
    bow=key(t,(0,0),(.055,0),(.127,-2),(.20,1),(.378,-14),(.455,-17),(.60,3),
            (.682,11.25),(.824,-4),(.997,2),(1.18,0))
    q=angles(bow,4.3*sway,7.1*sway-2*pulse(t,.5,.676,.7,.92))
    foot=Vector((6*sway,fore,z))
    chest=transform(origin,foot,q)
    # The spine exits through a small seed volume inside the shell, then takes the weight.
    release=smooth(.108,.439,t)
    width=smooth(.104,.385,t)
    base=Vector((2.1*sway,3+24*release,10*(1-width)+19.8*width))
    # Use the transformed fitting at full extension; the anchored collar carries the box recoil.
    crown=(chest@Vector((0,-81,105))).lerp(chest@head['neck_05'],release)
    guides=[base]
    for j in range(1,4):
        f=[0,.14,.38,.69][j]
        ref=head[NECK[j]]
        bias=ref-head['neck_01'].lerp(head['neck_05'],f)
        target=base.lerp(crown,f)+bias*release
        target+=Vector((5*sway*sin(f*pi),-9*(pulse(t,.195,.38,.456,.59)-.61*pulse(t,.47,.634,.71,.88))*sin(f*pi),0))
        guides.append(target)
    guides.append(crown)
    for j in range(4):
        bn=NECK[j]
        delta=guides[j+1]-guides[j]
        b=a.data.bones[bn]
        old=(b.tail_local-b.head_local)
        sc=.103+.897*smooth(.11+.016*j,.356+.022*j,t)
        rot=old.rotation_difference(delta) if delta.length>.1 else Quaternion()
        rot=Quaternion().slerp(rot,smooth(.165,.30,t))
        place(bn,transform(head[bn],guides[j],rot,sc))
    place('neck_05',transform(head['neck_05'],crown,q,.17+.83*release))
    place('chest_lower',chest)
    spread=smooth(.115,.43,t)
    hinge=head['reveal_mantle']
    folded=Vector((0,-50,104)).lerp(hinge,spread)
    place('reveal_mantle',chest@transform(hinge,folded,Quaternion(),.155+.845*spread))
    # Each successive segment is released later. The caudal third flicks out behind the planted base.
    cursor=base.copy()
    for i,n in enumerate(BODY):
        u=(i+.5)/20
        old=a.data.bones[n].tail_local-head[n]
        birth=.114+.157*u
        sc=.032+.968*smooth(birth,.36+.255*u,t)
        length=.031+.969*smooth(.105+.138*u,.35+.245*u,t)
        lateral=atan2(old.x,old.y)+sin(1.24*pi*u+.52)*pulse(t,.14+.15*u,.286+.13*u,.346+.135*u,.61+.09*u)*.76
        lateral+=sin(2*pi*u-1.2)*pulse(t,.292+.165*u,.47+.135*u,.55+.14*u,.84+.165*u)*.48
        lateral+=.156*sin(2*pi*u+.3)*pulse(t,.535+.15*u,.82+.18*u,.85+.16*u,1.18)
        planar=math.hypot(old.x,old.y)*length
        tip=smooth(.39,.99,u)
        nz=(1-width)*10+width*max(.7,a.data.bones[n].tail_local.z*sc)
        nz+=tip*(24*pulse(t,.32,.51,.54,.72)+6*pulse(t,.70,.78,.80,.98))
        nz+=2.25*width*(1-sc)
        end=Vector((cursor.x+sin(lateral)*planar,cursor.y+cos(lateral)*planar,nz))
        # Do not let a nearly packed link flip its dorsal axis inside the base.
        pitch_weight=smooth(.16,.52,length)
        aim=Vector((sin(lateral),cos(lateral),pitch_weight*(end.z-cursor.z)/max(.5,planar))).normalized()
        delta=e.seg_frame_mat(aim,Vector((0,0,1)))@e.seg_frame_mat(old.normalized(),Vector((0,0,1))).inverted()
        place(n,transform(head[n],cursor,delta.to_quaternion(),sc))
        cursor=end
    # Match the extracted arch exactly at takeoff. Attack lid and tongue share their established contact limits.
    cover=1-smooth(.018,.155,t)
    gape=key(t,(0,39),(.021,39),(.051,26),(.103,-23),(.147,-38.5),(.227,-18),(.362,-28),(.49,-21),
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
    ring_scale=.055+.945*smooth(.16,.414,t)
    mix=smooth(.36,.47,t)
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
    if t>=.35:solver.step(Vector())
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
for label,fr in [('Latch',1),('Snap',8),('Breakout',12),('Rise',19),('Crest',30),('Threat',40),('Settle',64),('Idle',78)]:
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
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BlenderMaster/ChestSerpent_V17_cm.blend'),relative_remap=True)
(out/'reveal.json').write_text(json.dumps(dict(lods=lods,name=name,seconds=N/60,source_fps=60,frames=N+1,markers={m.name:m.frame for m in action.pose_markers}),indent=2))
