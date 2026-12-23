"""Blender 5.1 background authoring. Use a single unit-scale armature for mesh and motion."""
import bpy,sys,json,numpy as np
from pathlib import Path
from mathutils import Matrix
root=Path(sys.argv[-1]);base=root/'Master'
reach='--reach' in sys.argv
pullback='--pullback' in sys.argv
leap='--leap' in sys.argv
chop='--chop' in sys.argv or reach or pullback or leap
backswing='--backswing' in sys.argv
power='--power' in sys.argv or chop or backswing
sweep='--sweep' in sys.argv or power
arms='--arms' in sys.argv or sweep
drag='--drag' in sys.argv or arms
armed='--axe' in sys.argv or drag
prefix='A_LBS_' if sweep else ('A_LBR_' if arms else ('A_LBD_' if drag else ('A_LBA_' if armed else 'A_LB_')))
if power:prefix='A_LBP_'
if chop:prefix='A_LBC_'
spec=json.loads((base/'bind.json').read_text())
skin=np.load(base/'skin.npz')
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
scene.render.fps=60
scene.frame_start=0
rig=bpy.data.objects.new('Armature',bpy.data.armatures.new('Loadbearer'))
scene.collection.objects.link(rig)
view=bpy.context.view_layer
view.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb=rig.data.edit_bones
for n,(p,a,b) in spec.items():
    j=eb.new(n);j.head=a;j.tail=b
    # Set a stable, transverse flexion axis on each digit.
    if n.split('_')[0] in ('index','middle','ring','pinky'):j.align_roll((0,-1,0))
    if n.startswith('grip_'):j.align_roll((0,0,1))
for n,(p,a,b) in spec.items():
    if p:eb[n].parent=eb[p]
bpy.ops.object.mode_set(mode='OBJECT')
mesh=bpy.data.meshes.new('Loadbearer')
mesh.from_pydata(skin['V'].tolist(),[],skin['T'].tolist())
mesh.update()
mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
mesh.uv_layers.new(name='UVMap').data.foreach_set('uv',skin['uv'].ravel())
mesh.normals_split_custom_set(skin['norm'].reshape(-1,3).tolist())
body=bpy.data.objects.new('Loadbearer',mesh)
scene.collection.objects.link(body);body.parent=rig
body.modifiers.new('Skin','ARMATURE').object=rig
W=skin['W']
for col,name in enumerate(spec):
    group=body.vertex_groups.new(name=name)
    for i in np.flatnonzero(W[:,col]):group.add([int(i)],float(W[i,col]),'REPLACE')
mat=bpy.data.materials.new('M_LB')
mat.use_nodes=True;mesh.materials.append(mat)
tree=mat.node_tree;bs=tree.nodes.get('Principled BSDF')
def node(name,x,y):
    q=tree.nodes.new('ShaderNode'+name);q.location=(x,y);return q
for i,k in enumerate(['BC','N','ORM']):
    tex=node('TexImage',-820,380-370*i)
    img=tex.image=bpy.data.images.load(str(root/'Maps'/('T_LB_'+k+'.png')))
    if i:img.colorspace_settings.name='Non-Color'
    if i==0:tree.links.new(tex.outputs[0],bs.inputs['Base Color'])
    if i==1:
        n=node('NormalMap',-450,20);tree.links.new(tex.outputs[0],n.inputs['Color']);tree.links.new(n.outputs[0],bs.inputs['Normal'])
    if i==2:
        n=node('SeparateColor',-450,-320);tree.links.new(tex.outputs[0],n.inputs[0])
        for j,p in [(1,'Roughness'),(2,'Metallic')]:tree.links.new(n.outputs[j],bs.inputs[p])
def export(name,model,proxy=False):
    body.select_set(model)
    model=model or proxy
    bpy.ops.export_scene.fbx(filepath=str(root/'Export'/(name+'.fbx')),use_selection=True,
        object_types={'ARMATURE','MESH'} if model else {'ARMATURE'},add_leaf_bones=False,
        use_mesh_modifiers=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
        primary_bone_axis='Y',secondary_bone_axis='X',armature_nodetype='NULL',bake_anim=not model,
        bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_use_all_bones=True,
        bake_anim_simplify_factor=0.,bake_anim_force_startend_keying=True,axis_forward='-Y',axis_up='Z',
        mesh_smooth_type='FACE',path_mode='STRIP')
if sweep and not power:
    sys.path.insert(0,str(Path(__file__).parent))
    from Sweep.garment import export as export_drape
    export_drape(root,rig,body,export)
if not armed:export('SK_Loadbearer',True)
body.hide_set(True)
rest={k:rig.data.bones[k].matrix_local.copy() for k in spec}
rig.animation_data_create();ad=rig.animation_data
clips=json.loads((root/'Receipts/motion.json').read_text())
for clip in clips:
    key=prefix+clip
    action=bpy.data.actions.new(key);action.use_fake_user=True
    ad.action=action
    samples=np.load(base/(clip+'.npy'))
    scene.frame_end=len(samples)-1
    prev={}
    for f,sample in enumerate(samples):
        transforms={k:Matrix(x) for k,x in zip(spec,sample)}
        for name,(parent,_,_) in spec.items():
            b=rig.pose.bones[name]
            bind=rest[name]
            local=bind.inverted()@(transforms[parent].inverted() if parent else Matrix.Identity(4))@transforms[name]@bind
            q=local.to_quaternion()
            if name in prev and prev[name].dot(q)<0:q.negate()
            prev[name]=q
            b.rotation_quaternion=q
            b.location=local.translation if name=='pelvis' or name=='chain_05' or (armed and name=='grip_r') else (0,0,0)
            for prop in ('location','rotation_quaternion'):b.keyframe_insert(data_path=prop,frame=f,group=name)
    scene.frame_set(0);view.update();export(key,False)
    print('BAKED',key,scene.frame_end,flush=True)
active_clip='Reach' if reach else ('Chop' if chop else ('Slash' if sweep else 'Idle'))
if backswing:active_clip='Backswing'
if pullback:active_clip='Pullback'
if leap:active_clip='Leap'
ad.action=bpy.data.actions[prefix+active_clip];ad.action_slot=ad.action.slots[0]
body.hide_set(False);scene.frame_end=clips[active_clip]['frames']-1;scene.frame_set(0)
if armed:
    sys.path.insert(0,str(Path(__file__).parent))
    from Axe.model import attach
    attach(root,rig,body)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(base/'Loadbearer.blend'),relative_remap=True,compress=True)
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=str(base/'Loadbearer.blend'),compress=True)
