"""Produce the isolated second-phase body and reusable rigid pieces. No asset is baked into another."""
import bpy,numpy as np,sys,json
from mathutils import Matrix,Vector
from pathlib import Path
root=Path(sys.argv[-1]);base=root/'Master'
bpy.ops.wm.open_mainfile(filepath=str(base/'RigSource.blend'))
scene=bpy.context.scene
arm=bpy.data.objects['Armature']
body=bpy.data.objects['Loadbearer']
axe=bpy.data.objects['SM_LB_DoubleAxe']
arm.animation_data_clear()
for bone in arm.pose.bones:bone.matrix_basis=Matrix.Identity(4)
for act in list(bpy.data.actions):
    if not act.users or act.use_fake_user:bpy.data.actions.remove(act)
for img in bpy.data.images:
    if img.source=='FILE' and (root/'Maps'/Path(img.filepath).name).is_file():
        img.filepath=str(root/'Maps'/Path(img.filepath).name)
bpy.context.view_layer.update()
mat=body.data.materials[0]
hem=mat.copy();hem.name='M_LB_LooseHem'
def geo(label,source):
    data=bpy.data.meshes.new(label)
    data.from_pydata(source['V'].tolist(),[],source['T'].tolist());data.update()
    data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
    data.uv_layers.new(name='UVMap').data.foreach_set('uv',source['uv'].astype('f').ravel())
    data.normals_split_custom_set(source['norm'].reshape(-1,3).tolist())
    data.materials.append(mat)
    return data
def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs:ob.hide_set(False);ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]
def export(name,obs,skeletal=False):
    select(obs)
    bpy.ops.export_scene.fbx(filepath=str(root/'Export'/(name+'.fbx')),use_selection=True,
        object_types={'ARMATURE','MESH'} if skeletal else {'MESH'},add_leaf_bones=False,
        use_mesh_modifiers=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        primary_bone_axis='Y',secondary_bone_axis='X',armature_nodetype='NULL',bake_anim=False,
        axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',path_mode='STRIP')
skin=np.load(base/'unbound.npz')
body.data=geo('SK_LB_Unbound',skin)
body.data.materials.append(hem)
body.data.polygons.foreach_set('material_index',skin['sections'].astype('i').ravel())
body.vertex_groups.clear()
spec=json.loads((base/'bind.json').read_text())
W=skin['W']
for i,k in enumerate(spec):
    vg=body.vertex_groups.new(name=k)
    for j in np.flatnonzero(W[:,i]):vg.add([int(j)],float(W[j,i]),'REPLACE')
body.name='SK_LB_Unbound'
export(body.name,[arm,body],True)
pieces={}
def hull(name,i,pairs):
    mesh=bpy.data.meshes.new('SimpleHull')
    pts=[]
    for x,y,z,w,d in pairs:
        pts.extend([(x+a*w,y+b*d,z) for a,b in [(-1,-.7),(-.78,-1),(.78,-1),(1,-.7),(1,.7),(.78,1),(-.78,1),(-1,.7)]])
    faces=[list(reversed(range(8))),list(range(8,16))]+[[k,(k+1)%8,8+(k+1)%8,8+k] for k in range(8)]
    mesh.from_pydata(pts,[],faces);mesh.update()
    ob=bpy.data.objects.new('UCX_'+name+'_%02d'%i,mesh);scene.collection.objects.link(ob)
    return ob
for name in ['SM_LB_OathStone','SM_LB_FetterLink','SM_LB_FetterGrip']:
    obj=bpy.data.objects.new(name,geo(name,np.load(base/(name+'.npz'))))
    scene.collection.objects.link(obj);pieces[name]=obj
    shells=[]
    if name=='SM_LB_OathStone':
        levels=[(0,0,-1,54,40),(-3,0,38,43,30),(-5,1,90,34,24),(-10,5,151,23,17),(-15,10,204,6,5)]
        shells=[hull(name,i,levels[i:i+2]) for i in range(len(levels)-1)]
    if name=='SM_LB_FetterGrip':shells=[hull(name,0,[(0,0,-33,8,8),(0,0,32,8,8)])]
    export(name,[obj,*shells])
    for ob in shells:bpy.data.objects.remove(ob,do_unlink=True)
mount=json.loads((base/'mount.json').read_text())
oath=pieces['SM_LB_OathStone'];grip=pieces['SM_LB_FetterGrip'];link=pieces['SM_LB_FetterLink']
def marker(name,parent,p):
    e=bpy.data.objects.new(name,None);scene.collection.objects.link(e)
    e.parent=parent;e.location=p;e.empty_display_size=6;e.empty_display_type='ARROWS'
    return e
marker('Eye',oath,mount['eye']);marker('GripEye',grip,mount['grip_eye'])
marker('RootBreak',oath,[0,0,0])
marker('PowerPalm',grip,[0,0,0])
marker('JointA',link,[0,0,-9.7]);marker('JointB',link,[0,0,9.7])
oath['mass_kg']=89.;oath['linear_damping']=.64;oath['angular_damping']=3.15
link['pitch']=19.4;link['mass_kg']=2.3;grip['mass_kg']=9.
stone_frame=Matrix(mount['axes']).to_4x4();stone_frame.translation=Vector(mount['pivot_cm'])
def bind(obj,frame):
    obj.parent=arm;obj.parent_type='BONE';obj.parent_bone='stele'
    b=arm.data.bones['stele']
    obj.matrix_parent_inverse=Matrix.Translation((0,-b.length,0))@b.matrix_local.inverted()
    obj.matrix_basis=frame
bind(oath,stone_frame)
# The socket side of the chain stays outward of the right pauldron in the bind pose.
p=Vector(mount['eye']);q=Vector((-134,-78,-48))
pose=Matrix.Rotation(1.57079632679,4,'Z');pose.translation=q-Vector(mount['grip_eye'])
bind(grip,stone_frame@pose)
from math import pi
def axisframe(u,ref):
    w=u.normalized();v=w.cross(ref).normalized()
    return Matrix([v.cross(w),v,w]).transposed().to_4x4()
path=[p.lerp(q,i/9)+Vector((-45,32,-21))*np.sin(pi*i/9) for i in range(10)]
lengths=[17.05]+[19.4]*7+[15.7]
for _ in range(80):
    for i,L in enumerate(lengths):
        d=path[i+1]-path[i];delta=d-d.normalized()*L
        weight=0. if i==0 else 1. if i==8 else .5
        path[i]+=delta*weight;path[i+1]-=delta*(1-weight)
ref=Vector((0,1,0))
for i in range(8):
    ob=link if i==0 else link.copy()
    if i:scene.collection.objects.link(ob)
    ob.name='Link_%02d'%(i+1)
    orient=axisframe(path[i+2]-path[i],ref)
    ref=orient.to_3x3()@Vector((1,0,0))
    if i%2:orient=orient@Matrix.Rotation(pi/2,4,'Z')
    orient.translation=path[i+1]
    bind(ob,stone_frame@orient)
mount.update(stowed_local_cm=[list(x) for x in path],pitch_cm=lengths)
(base/'mount.json').write_text(json.dumps(mount,indent=2))
axe.hide_set(False)
body.hide_set(False)
scene.frame_start=0;scene.frame_end=306;scene.frame_set(0)
select([arm])
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(base/'Unbound.blend'),relative_remap=True,compress=True)
