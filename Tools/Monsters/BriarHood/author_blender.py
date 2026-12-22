"""Blender 5.1 background master. Source data and tool are separate objects sharing one armature."""
import bpy,sys,json
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from pathlib import Path

src=Path(sys.argv[sys.argv.index('--')+1])
master=src/'Master'
out=src/'Export'
d=dict(np.load(master/'BriarHood.npz'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
scene.render.fps=60
scene.render.fps_base=1.
scene.frame_start=1
scene.frame_end=288
scene.name='BriarHood • Shears'
bpy.context.preferences.filepaths.save_version=0
names=list(map(str,d['keys']))
C=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,100),(0,0,0,1)))
CI=C.inverted()
def pt(a):return C@Vector(a)
def vertex(a):return (a[:,[0,2,1]]*[1,-1,1]+[0,0,100]).astype('f')
def get_material(n):
    bpy.ops.import_scene.gltf(filepath=str(src/'Inputs'/(n+'.glb')),import_pack_images=True)
    objs=list(bpy.context.selected_objects)
    m=next(o for o in objs if o.type=='MESH').data.materials[0]
    m.name='M_'+n
    m.use_fake_user=True
    for node in m.node_tree.nodes:
        if node.type=='TEX_IMAGE' and node.image:
            if not node.image.packed_file:node.image.pack()
            node.image.filepath_raw='//'+n+'_'+node.image.name.split('.')[0]+'.png'
    for ob in objs:
        data=ob.data
        bpy.data.objects.remove(ob,do_unlink=True)
        if isinstance(data,bpy.types.Mesh) and not data.users:bpy.data.meshes.remove(data)
    return m

mats=[get_material('BriarHood'),get_material('Shears')]
arm=bpy.data.armatures.new('SKEL_BriarHood')
rig=bpy.data.objects.new('Armature',arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
rig.show_in_front=False
arm.display_type='STICK'
bpy.ops.object.mode_set(mode='EDIT')
for n,p,h,t in zip(names,d['parent'],d['heads'],d['tails']):
    b=arm.edit_bones.new(n)
    b.head=pt(h);b.tail=pt(t)
    if p:b.parent=arm.edit_bones[str(p)]
    b.use_connect=False
bpy.ops.object.mode_set(mode='OBJECT')
sets=[arm.collections.new(k) for k in ('Body','Gloves','Apron • Hood','Shears • Hardware')]
for i,n in enumerate(names):
    b=arm.bones[n];gi=0
    if n.startswith(('thumb','pinky','index','middle','ring_0','hand')):gi=1
    if n.startswith(('apron','hem','coat','belt','bough','cowl')):gi=2
    if i>=names.index('shears'):gi=3
    sets[gi].assign(b)
    b.color.palette=['THEME04','THEME03','THEME06','THEME09'][gi]
rig['authoring']='BriarHood R1 • 60 Hz • centimetres • Idle / Walk / Run'
rig['hinge']='Local handle sockets on opposing lever bones. Both forearms and all digits are baked.'
def make_mesh(name,vs,f,uv,ji,we,mat):
    mesh=bpy.data.meshes.new(name)
    # Rejoin only exact UV split copies, retaining all original faces, UV corners and weights.
    unique,first,ix=np.unique(vs,axis=0,return_index=True,return_inverse=True)
    ix=ix.ravel()
    # At the mechanism coincident vertices may have different rigid drivers.
    if mat==1:
        _,first,ix=np.unique(np.column_stack((vs,ji)),axis=0,return_index=True,return_inverse=True)
        ix=ix.ravel();unique=vs[first]
    mesh.from_pydata(vertex(unique).tolist(),[],ix[f].tolist())
    mesh.update()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    uv_layer=mesh.uv_layers.new(name='UVMap')
    st=uv[f.ravel()].copy()
    st[:,1]=1.-st[:,1]
    uv_layer.data.foreach_set('uv',st.astype('f').ravel())
    obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj)
    mesh.materials.append(mats[mat])
    groups=[obj.vertex_groups.new(name=n) for n in names]
    for i,(js,ws) in enumerate(zip(ji[first],we[first])):
        for j,w in zip(js,ws):
            if w>0:groups[int(j)].add([i],float(w),'REPLACE')
    mod=obj.modifiers.new('Skin','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=False
    obj.parent=rig
    return obj

body=make_mesh('SK_BriarHood',d['body'],d['tri'],d['uv'],d['joint'],d['weight'],0)
tool=make_mesh('SK_Shears',d['shears'],d['tooltri'],d['tooluv'],d['lever'][:,None],np.ones((len(d['lever']),1)),1)
bpy.ops.object.select_all(action='DESELECT')
for o in (rig,body,tool):o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.export_scene.fbx(filepath=str(out/'SK_BriarHood.fbx'),use_selection=True,object_types={'ARMATURE','MESH'},add_leaf_bones=False,
    apply_scale_options='FBX_SCALE_UNITS',bake_anim=False,mesh_smooth_type='FACE',path_mode='STRIP')
for ob in [body,tool]:ob.select_set(False)
rest=[arm.bones[n].matrix_local.copy() for n in names]
parent=[names.index(str(p)) if p else -1 for p in d['parent']]
basis=[(rest[parent[j]].inverted()@m if parent[j]>=0 else m).inverted() for j,m in enumerate(rest)]
rig.animation_data_create()
actions={}
for clip in ['Idle','Walk','Run']:
    action=bpy.data.actions.new('A_BriarHood_'+clip);action.use_fake_user=True
    actions[clip]=action
    rig.animation_data.action=action
    prev=[None]*len(names)
    for fi,mats in enumerate(d[clip]):
        pose=[]
        for j,n in enumerate(names):
            p=rig.pose.bones[n]
            p.rotation_mode='QUATERNION'
            g=C@Matrix(mats[j]).to_4x4()@CI@rest[j]
            pose.append(g)
            local=basis[j]@(pose[parent[j]].inverted()@g if parent[j]>=0 else g)
            q=local.to_quaternion()
            if prev[j] and q.dot(prev[j])<0:q.negate()
            prev[j]=q.copy()
            p.location=local.translation
            if p.location.length<.00015:p.location=(0,0,0)
            p.rotation_quaternion=q
            p.keyframe_insert(data_path='location',frame=fi+1,group=n)
            p.keyframe_insert(data_path='rotation_quaternion',frame=fi+1,group=n)
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:key.interpolation='LINEAR'
    scene.frame_end=len(d[clip]);scene.frame_set(1)
    bpy.ops.export_scene.fbx(filepath=str(out/(action.name+'.fbx')),use_selection=True,object_types={'ARMATURE'},
        add_leaf_bones=False,apply_scale_options='FBX_SCALE_UNITS',bake_anim=True,bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.)
    print('Exported',action.name,flush=True)
rig.animation_data.action=actions['Idle']
scene.frame_end=len(d['Idle'])-1;scene.frame_set(1)
for name,idx in [('Start',1),('Take up',108),('Shut',145),('Reopen',158),('Rest',223)]:
    scene.timeline_markers.new(name,frame=idx)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            a=area.spaces.active
            a.region_3d.view_distance=325
            a.region_3d.view_location=Vector((0,-37,100))
            a.region_3d.view_rotation=Vector((.58,1,-.15)).to_track_quat('-Z','Y')
            a.clip_end=10000.
            a.overlay.show_overlays=False
            a.shading.type='SOLID';a.shading.color_type='TEXTURE'
bpy.ops.wm.save_as_mainfile(filepath=str(master/'BriarHood_R1.blend'),compress=True)
