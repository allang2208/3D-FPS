"""Run in Blender 5.1 on the supplied grounded bat. No humanoid retargeting."""
import os, json, struct, hashlib, math, bpy
from pathlib import Path
from math import sin, cos, pi, sqrt, radians, exp
from mathutils import Matrix as M, Vector as V

ROOT=Path(os.environ['CHOIR_SOURCE'])
OUT=ROOT/'FBX'
BATCH=Path(os.environ['CHOIR_BATCH'])
glb=next((ROOT/'Raw').glob('*.glb'))
raw=glb.read_bytes()
size=struct.unpack_from('<I',raw,12)[0]
gltf=json.loads(raw[20:20+size])
for entry in gltf['images']:
    view=gltf['bufferViews'][entry['bufferView']]
    start=28+size+view.get('byteOffset',0)
    label={'normal':'N','texture_0':'BC','texture_0_metallic_roughness':'MR'}[entry['name']]
    (ROOT/'Textures'/('T_Choir_'+label+'.png')).write_bytes(raw[start:start+view['byteLength']])

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.fps=60
scene.render.fps_base=1.
bpy.ops.import_scene.gltf(filepath=str(glb),bone_heuristic='BLENDER',merge_vertices=False)
rig=next(o for o in scene.objects if o.type=='ARMATURE')
mesh=next(o for o in scene.objects if o.type=='MESH')
rig.name='Armature'
mesh.name='SK_AbyssalChoirMatriarch'
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
height=450.
unit=height/mesh.dimensions.z
# Bake object and scene units once. Keep bones and mesh in the same cm space.
mx=mesh.matrix_world.copy()
ax=rig.matrix_world.copy()
mesh.parent=None
mesh.matrix_parent_inverse=M.Identity(4)
mesh.matrix_world=M.Identity(4)
rig.matrix_world=M.Identity(4)
rig.data.transform(M.Scale(unit,4)@ax)
mesh.data.transform(M.Scale(unit,4)@mx)
mesh.parent=rig
mesh.matrix_parent_inverse=M.Identity(4)
mesh.matrix_basis=M.Identity(4)
rig.animation_data_clear()
rig.show_in_front=True
rig.data.display_type='STICK'
names={0:'Pelvis',1:'Chest',2:'Spine02',3:'Spine01',20:'Head',21:'Neck02',22:'Neck01',65:'Jaw'}
for side,h,a,e,k,t in [('L',11,15,64,37,30),('R',7,19,61,49,24)]:
    for i,name in enumerate(['Hip','Knee','Hock','Foot']):names[h-i]=name+'_'+side
    for i,name in enumerate(['Shoulder','Elbow','Forewing','Wrist']):names[a-i]=name+'_'+side
    for i in range(3):names[e-i]='Ear%d_'%(i+1)+side
    for i in range(4):
        for j in range(3):names[k+i*3-j]='WingClaw%d_%d_'%(i+1,j+1)+side
    for i in range(3):
        for j in range(2):names[t+i*2-j]='Toe%d_%d_'%(i+1,j+1)+side
for i,s in names.items():
    bn='Bone_%03d'%i
    rig.data.bones[bn].name=s
    if mesh.vertex_groups.get(bn):mesh.vertex_groups[bn].name=s
bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
r=rig.data.edit_bones.new('root')
r.head=(0,0,0)
r.tail=(0,0,18)
rig.data.edit_bones['Pelvis'].parent=r
bpy.ops.object.mode_set(mode='OBJECT')
# Lower LODs retain the identical bind matrices and skin groups.
lods=[mesh]
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
def fbx(name,objs,anim=False):
    select(objs)
    bpy.ops.export_scene.fbx(filepath=str(OUT/(name+'.fbx')),use_selection=True,
        object_types={'ARMATURE','MESH'},global_scale=1.,apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',
        add_leaf_bones=False,armature_nodetype='NULL',bake_anim=anim,use_mesh_modifiers=True,
        use_tspace=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,
        bake_anim_step=1.,bake_anim_simplify_factor=0.,path_mode='STRIP')
triangles=[]
for idx,ratio in enumerate([1.,.46,.18]):
    ob=mesh
    if idx:
        ob=mesh.copy()
        ob.data=mesh.data.copy()
        scene.collection.objects.link(ob)
        select([ob])
        mod=ob.modifiers.new('Distance LOD','DECIMATE')
        mod.ratio=ratio
        mod.use_collapse_triangulate=True
        bpy.ops.object.modifier_move_to_index(modifier=mod.name,index=0)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        ob.name='Choir_LOD'+str(idx)
        lods.append(ob)
    triangles.append(len(ob.data.polygons))
    fbx('SK_AbyssalChoirMatriarch_LOD'+str(idx),[rig,ob])
    if idx:ob.hide_set(True)
    print('CHOIR surface',idx,triangles[-1],flush=True)

# FK deltas in bind space. The analytic two-link solves keep the four
# contact patches fixed while the thorax rolls and the neck reaches out.
bind={i:rig.data.bones[s].matrix_local.copy() for i,s in names.items()}
P={i:b.translation.copy() for i,b in bind.items()}
parent={i:next((k for k,s in names.items() if s==rig.data.bones[n].parent.name),None) for i,n in names.items()}
def tr(v):return M.Translation(V(v))
def rot(x=0,y=0,z=0):
    return M.Rotation(radians(z),4,'Z')@M.Rotation(radians(y),4,'Y')@M.Rotation(radians(x),4,'X')
def around(p,R):return tr(p)@R@tr(-p)
def ease(s):
    s=min(1.,max(0.,s))
    return s*s*s*(10.+s*(6.*s-15.))
def curve(t,*keys):
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if t<=b:return x+(y-x)*ease((t-a)/(b-a))
    return keys[-1][1]
def win(t,a,b,c,d):
    return ease((t-a)/(b-a))*(1.-ease((t-c)/(d-c)))
def align(u,v):return u.rotation_difference(v).to_matrix().to_4x4()
def solve(D,upper,middle,end,base,goal,pole):
    a,b,c=P[upper],P[middle],P[end]
    start=base@a
    finish=goal@c
    l1=(b-a).length;l2=(c-b).length
    axis=(finish-start).normalized()
    dist=min(l1+l2-.02,max(abs(l1-l2)+.02,(finish-start).length))
    d=(l1*l1-l2*l2+dist*dist)/(2*dist)
    v=base@b-start+V(pole)
    v=(v-axis*v.dot(axis)).normalized()
    hinge=start+axis*d+v*sqrt(max(0.,l1*l1-d*d))
    finish=start+axis*dist
    D[upper]=tr(start)@align(b-a,hinge-start)@tr(-a)
    D[middle]=tr(hinge)@align(c-b,finish-hinge)@tr(-b)
    D[end]=tr(finish-c)@around(c,goal.to_3x3().to_4x4())
    if upper-end==3:D[upper-2]=D[middle]
def step(u,stance):
    # Heel strike through toe-off is linear. The recovery starts and ends at
    # the same ground speed, avoiding the velocity jump at either contact.
    p=u%1
    v=max(0.,(p-stance)/(1.-stance))
    return p-stance*.5-ease(v),sin(pi*v)**2, sin(2*pi*v)*sin(pi*v)
durations={'Idle':240,'Walk':84,'Run':48,'PivotL':54,'PivotR':54,'Alert':108,
           'Bite':88,'Rake':108,'Hit':36,'Stagger':72,'Stun':102,'Death':126}
loops={'Idle','Walk','Run','PivotL','PivotR','Stun'}
def profile(name,t,u):
    idle=name=='Idle'
    walk=name=='Walk'
    run=name=='Run'
    turn=name in ('PivotL','PivotR')
    stunned=name=='Stun'
    loop=name in loops
    env=1. if loop else win(u,0,.20,.72,1.)
    f=2*pi*u
    retreat=win(t,.02,.39,.40,.735) if name=='Bite' else 0.
    bite=win(t,.405,.735,.785,1.42) if name=='Bite' else 0.
    gape=win(t,.05,.52,.613,.73) if name=='Bite' else 0.
    recoil=win(t,.71,.84,.85,1.18) if name=='Bite' else 0.
    wind=win(t,.01,.58,.62,.97) if name=='Rake' else 0.
    cut=win(t,.57,.95,1.045,1.69) if name=='Rake' else 0.
    lift=win(t,.12,.66,.69,1.30) if name=='Rake' else 0.
    call=win(t,.11,.59,1.08,1.73) if name=='Alert' else 0.
    hurt=win(t,0,.112,.12,.55) if name=='Hit' else 0.
    stagger=win(t,0,.19,.41,1.16) if name=='Stagger' else 0.
    fall=curve(t,(0,0),(.26,.11),(.76,.84),(.94,.74),(1.38,1)) if name=='Death' else 0.
    limp=ease((t-.17)/.98) if name=='Death' else 0.
    collapse=1. if stunned else 0.
    gait=1. if walk else 1.5 if run else .58 if turn else .0
    stride=180 if walk else 272 if run else 0
    yaw=(1 if name=='PivotL' else -1)*48. if turn else 0.
    breath=sin(f)*env
    body=sin(f-.52)*gait
    bounce=-cos(2*f+.4)*gait
    lean=wind-cut
    dz=1.9*breath+4.*bounce-11.*retreat-10.*bite-13.*wind-11.*cut+7.*call-3.*hurt-26.*stagger-29.*collapse-111.*fall
    drift=7.4*body-11.*wind+14.*cut+12.*hurt-14.*stagger-26.*limp
    forward=4.*sin(f*2.)*gait-15.*retreat+24.*bite+8.*cut-8.*hurt-11.*stagger
    pitch=1.5*breath-1.5*bounce-7.*retreat+9.*bite-7.*call-6.*hurt+12.*stagger+11.*collapse+13.*fall
    roll=-1.8*body-6.*wind+5.*cut+3.*hurt+5.*stagger+11.*limp
    twist=2.2*body+14.*wind-13.*cut+8.*hurt-6.*stagger+7.*limp
    D={0:tr((drift,-forward,dz))@around(P[0],rot(.19*pitch,.25*roll,-body))}
    for i,p,s in [(3,0,.23),(2,3,.29),(1,2,.48)]:
        D[i]=D[p]@around(P[i],rot(pitch*s,roll*s,twist*s))
    scan=(9.*sin(f)+4.*sin(2*f-.3)) if idle else 0.
    turnlook=13.*yaw/48.*sin(pi*u)**2
    neck=2.3*breath+2.*cos(2*f)*gait+10.*retreat+12.*bite-7.*recoil-22.*call-16.*hurt+17.*stagger+14.*collapse+26.*fall
    glance=scan+turnlook-2.4*body-8.*wind+3.*cut+11.*hurt+7.*sin(f)*collapse+10.*limp
    for i,p,s in [(22,1,.22),(21,22,.34),(20,21,.44)]:
        D[i]=D[p]@around(P[i],rot(neck*s,-roll*s*.6+2.*breath*s,glance*s))
    # The authored bind already has an open maw.
    jaw=-12.+1.55*breath+1.6*gait*sin(2*f+.8)+18.*gape-5.*bite+21.*call+8.*hurt+6.*stagger+10.*fall
    D[65]=D[20]@around(P[65],rot(jaw))
    for sign,h,a in [(1,11,15),(-1,7,19)]:
        for front,index in [(True,a-3),(False,h-3)]:
            phase=(0. if sign==1 else .5)+(0. if front else (.48 if run else .59))
            travel,high,peel=step(u+phase,.54 if run else .65)
            contact=P[index]
            goal=tr((sign*high*4.*gait,travel*stride,high*(24. if run else 17.)*float(walk or run or turn)))
            goal=goal@around(contact,rot(peel*6.*gait))
            if turn: goal=rot(0,0,-yaw*travel)@goal
            if front:
                paw=V((sign*58*fall,19*fall,0))
                if sign==1:paw+=V((17*wind-129*cut,62*wind-74*cut,104*lift+12*cut))
                else:paw+=V((-8*wind,-3*wind,0))
                goal=tr(paw)@goal@around(contact,rot(-15.*lift if sign==1 else 0,sign*19.*fall,-35.*cut if sign==1 else 0))
                solve(D,a,a-1,index,D[1],goal,(sign*5,2,0))
            else:
                goal=tr((sign*37.*fall,36.*fall,0))@goal
                solve(D,h,h-1,h-2,D[0],goal,(0,-4,0))
                D[index]=D[h-2]
    return D,(neck+pitch,glance+twist,roll),jaw

def frames(name,n):
    base=[profile(name,i/60.,i/n) for i in range(n+1)]
    # Damped second order lag at three ear joints. Warm loops before sampling.
    cycle=name in loops
    out=[]
    for sign,e in [(1,64),(-1,61)]:
        x=V(base[0][1]);v=V((0,0,0));row=[]
        for j in range(-3*n if cycle else 0,n+1):
            i=j%n if cycle else j
            target=V(base[i][1])
            acc=(target-x)*264-v*23.
            v+=acc/60.
            x+=v/60.
            if j<0:continue
            lag=x-target
            flutter=5.*win(j/n,.18,.22,.235,.3) if name=='Idle' and sign==1 else 0.
            row.append((max(-14.,min(14.,-lag.x))+.9*sin(2*pi*j/n)*float(cycle),flutter+max(-10.,min(10.,lag.y*.61))))
        out.append(row)
    for i in range(n+1):
        D=base[i if not cycle else i%n][0].copy()
        for idx,(sign,e) in enumerate([(1,64),(-1,61)]):
            a,b=out[idx][i%n if cycle else i]
            for level in range(3):
                k=e-level
                D[k]=D[20 if level==0 else k+1]@around(P[k],rot(.55*a,sign*b*.5,.22*b))
        yield D
def bake(name,n):
    action=bpy.data.actions.new('A_Choir_'+name)
    action.use_fake_user=True
    rig.animation_data_create()
    rig.animation_data.action=action
    scene.frame_start=0
    scene.frame_end=n
    last={}
    for frame,D in enumerate(frames(name,n)):
        for i,motion in D.items():
            # Pose bones are driven in parent-relative rest space, never by
            # exported world transforms or per-bone scale keys.
            m=bind[i]
            local=m.inverted()@D.get(parent[i],M.Identity(4)).inverted()@motion@m
            q=local.to_quaternion().normalized()
            if i in last and q.dot(last[i])<0:q.negate()
            last[i]=q.copy()
            b=rig.pose.bones[names[i]]
            b.rotation_mode='QUATERNION'
            b.rotation_quaternion=q
            b.location=local.translation
            b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name)
            b.keyframe_insert(data_path='location',frame=frame,group=b.name)
    scene.frame_set(0)
    fbx(action.name,[rig],True)
    print('CHOIR clip',name,n,flush=True)
    return action
actions={n:bake(n,d) for n,d in durations.items()}
rig.animation_data.action=actions['Idle']
scene.frame_end=durations['Idle']
scene.frame_set(0)
select([rig,mesh])
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Blender'/'AbyssalChoirMatriarch.blend'))
data=dict(source=glb.name,sha256=hashlib.sha256(raw).hexdigest(),skin=names,triangles=triangles,
          height_cm=height,fps=60,frames=durations,stride_cm={'Walk':180,'Run':272},contact={'Bite':44,'Rake':57},
          pivot_degrees=48,backend=bpy.app.version_string)
(BATCH/'author.json').write_text(json.dumps(data,indent=2),encoding='utf8')
print('CHOIR_AUTHOR_SAVED',flush=True)
