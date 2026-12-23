"""Blender 5.1 assembly. Original local armature basis and independent, retained 60 Hz actions."""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from halberd import *
from mathutils import Matrix,Quaternion,Vector

def make_material():
    m=bpy.data.materials.new('PG_Halberd')
    m.use_nodes=True
    nt=m.node_tree
    link=nt.links.new
    bs=next(x for x in nt.nodes if x.type=='BSDF_PRINCIPLED')
    for j,key in enumerate(('BaseColor','NormalGL','ORM')):
        node=nt.nodes.new('ShaderNodeTexImage')
        node.location=(-810,390-j*360)
        node.image=bpy.data.images.load(str(WEAPON/('Halberd_'+key+'.png')),check_existing=True)
        if j:node.image.colorspace_settings.name='Non-Color'
        if j==0:link(node.outputs[0],bs.inputs['Base Color'])
        elif j==1:
            nr=nt.nodes.new('ShaderNodeNormalMap')
            nr.location=(-420,-22);link(node.outputs[0],nr.inputs['Color']);link(nr.outputs[0],bs.inputs['Normal'])
        else:
            sep=nt.nodes.new('ShaderNodeSeparateColor')
            sep.location=(-385,-265)
            link(node.outputs[0],sep.inputs[0])
            link(sep.outputs[1],bs.inputs['Roughness']);link(sep.outputs[2],bs.inputs['Metallic'])
    return m

def model(tag,src,col,material,rig=None):
    d=read(WEAPON/(src+'.json.gz'))
    p=np.array(d['positions']);uv=np.array(d['uv'])[:,::-1].copy()
    if rig is None:p[:,2]-=GRIP
    uv[:,:,1]=1.-uv[:,:,1]
    me=bpy.data.meshes.new(tag)
    me.from_pydata((p/CS).tolist(),[],np.array(d['triangles'])[:,::-1].tolist())
    me.materials.append(material)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv',uv.astype('f').ravel())
    for poly in me.polygons:poly.use_smooth=True
    me.update()
    normals=np.array(d['normals'])[:,::-1]*np.sign(CS)
    me.normals_split_custom_set(normals.reshape(-1,3).tolist())
    obj=bpy.data.objects.new(tag,me)
    col.objects.link(obj)
    obj['pieces']=json.dumps(d['regions'])
    if rig is not None:
        obj.parent=rig
        obj.vertex_groups.new(name='hand_r').add(list(range(len(me.vertices))),1.,'REPLACE')
        obj.modifiers.new('Jason','ARMATURE').object=rig
    return obj

def save_scene(path):
    for im in bpy.data.images:
        if im.source=='FILE' and im.filepath and not im.packed_file:
            im.filepath=bpy.path.relpath(bpy.path.abspath(im.filepath),start=str(path.parent))
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)

def build_weapon():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    mat=make_material()
    for k in ('High','LOD0','LOD1','LOD2'):
        c=bpy.data.collections.new('PG_Halberd_'+k);scene.collection.children.link(c)
        ob=model('PG_Halberd_'+k,k,c,mat)
        c.hide_viewport=c.hide_render=k!='LOD0'
        if k=='LOD0':main=ob
    main.select_set(True);bpy.context.view_layer.objects.active=main
    save_scene(WEAPON/'PG_Halberd.blend')
    bpy.ops.export_scene.gltf(filepath=str(WEAPON/'PG_Halberd.glb'),export_format='GLB',use_selection=True,
            export_skins=False,export_animations=False,export_tangents=True)

def curve(bag,b,prop,v,shaped=False):
    for j,values in enumerate(v.T):
        fc=bag.fcurves.new(data_path=b.path_from_id(prop),index=j)
        fc.keyframe_points.add(count=len(values))
        fc.keyframe_points.foreach_set('co',np.column_stack([np.arange(len(values)),values]).astype('f').ravel())
        if shaped:
            for field,label in [('interpolation','BEZIER'),('handle_left_type','AUTO_CLAMPED'),('handle_right_type','AUTO_CLAMPED')]:
                enum=bpy.types.Keyframe.bl_rna.properties[field].enum_items[label].value
                fc.keyframe_points.foreach_set(field,np.full(len(values),enum,'i'))
        else:
            fc.keyframe_points.foreach_set('interpolation',np.ones(len(values),'i'))
        fc.update()

def build_character(prepare_mesh=None,glb_name='PriestessGuard_Halberd_8Actions.glb',display_basis=False):
    bpy.ops.wm.open_mainfile(filepath=str(R9/'PriestessGuard_Jason_R9_LP.blend'),load_ui=False)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene;scene.render.fps=60;scene.render.fps_base=1.
    rig=bpy.data.objects['SK_Jason_Base']
    rig.hide_set(False);rig.data.pose_position='POSE';rig.animation_data_clear();rig.animation_data_create()
    for pb in rig.pose.bones:
        pb.rotation_mode='QUATERNION';pb.matrix_basis=Matrix.Identity(4)
    mat=make_material()
    levels=[bpy.data.collections['Jason_LOD'+str(i)] for i in range(3)]
    for lod,c in enumerate(levels):
        if prepare_mesh:prepare_mesh(lod,c)
        model('PG_Halberd_Wear_LOD'+str(lod),'Wear'+('_LOD'+str(lod) if lod else ''),c,mat,rig)
    hierarchy=read(R9/'Authored/Gauntlets.json.gz')['bones']
    byname={b['name']:b for b in hierarchy}
    H=np.diag(np.sign(CS))
    actions={}
    for name,N in FRAMES.items():
        d=read(ANIM/(name+'.json.gz'))
        shaped=OUT.name in ('Stage4AttacksR3','Stage4AttacksR4','Stage4AttacksR5','Stage4AttacksR6','Stage4AttacksR7','Stage4AttacksR8','Stage4AttacksR9') and name in ('Thrust','Sweep','Chop','ChargeThrust','Whirlwind')
        action=bpy.data.actions.new('PG_'+name)
        action.use_fake_user=True
        action.use_frame_range=True
        action.frame_start=0;action.frame_end=N
        action.use_cyclic=name in LOOPS
        action['speed_cm_s']=d['speed_cm_s']
        if d.get('root_motion'):action['root_motion']=True
        slot=action.slots.new('OBJECT',rig.name)
        bag=action.layers.new('Jason').strips.new(type='KEYFRAME').channelbags.new(slot)
        for joint,tracks in d['tracks'].items():
            bone=byname[joint]
            rest=np.array(bone['axes']).T
            parent=hierarchy[bone['parent']] if bone['parent']>=0 else None
            pre=np.array(parent['axes']).T if parent else np.eye(3)
            local=pre.T@rest
            p=rig.pose.bones[joint]
            b=np.asarray(p.bone.matrix_local.to_3x3())
            # Coordinate changes on the two sides of each native joint.
            K=rest.T@H.T@b
            L=np.array([np.array(Quaternion((w,x,y,z)).to_matrix()) for _,_,_,x,y,z,w,*_s in tracks])
            delta=K.T@local.T@L@K
            rotation=np.array([Matrix(q.tolist()).to_quaternion()[:] for q in delta])
            rotation[1:]*=np.cumprod(np.where((rotation[:-1]*rotation[1:]).sum(1)<0.,-1.,1.))[:,None]
            curve(bag,p,'rotation_quaternion',rotation,shaped)
            if joint=='pelvis' or parent is None:
                t0=pre.T@(np.array(bone['position'])-(np.array(parent['position']) if parent else 0.))
                loc=(np.array(tracks)[:,:3]-t0)@local@K*.01
                curve(bag,p,'location',loc,shaped)
        if OUT.name in ('Stage4AttacksR3','Stage4AttacksR4','Stage4AttacksR5','Stage4AttacksR6','Stage4AttacksR7','Stage4AttacksR8','Stage4AttacksR9'):
            # Unkeyed channels in Blender retain the pose of the previously
            # displayed action. Explicitly reset the moving root and sleeve pivots.
            for joint in ('root','upperarm_twist_01_l','upperarm_twist_01_r','upperarm_twist_02_l','upperarm_twist_02_r'):
                if joint in d['tracks']:continue
                pb=rig.pose.bones[joint]
                curve(bag,pb,'rotation_quaternion',np.tile([1.,0.,0.,0.],(N+1,1)),shaped)
                if joint=='root':curve(bag,pb,'location',np.zeros((N+1,3)),shaped)
        for key,value in d['events'].items():action.pose_markers.new(key).frame=round(value*60)
        if name=='Death':action.pose_markers.new('RagdollHandoff').frame=86
        actions[name]=action
        print('Action',name,N,flush=True)
    first=next(iter(FRAMES))
    rig.animation_data.action=actions[first];rig.animation_data.action_slot=actions[first].slots[0]
    scene.frame_start=0;scene.frame_end=FRAMES[first];scene.frame_set(0)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in [rig,*levels[0].objects]:ob.select_set(True)
    bpy.context.view_layer.objects.active=rig
    rig.show_in_front=False
    rig['animation_manifest']=json.dumps(FRAMES)
    rig['native_attachment']='hand_r'
    if display_basis:
        # R9 stores positive UE X toward the left hand. With a -Y facing character,
        # Blender needs +X at the lead hand. Keep the conversion above the skeleton.
        basis=bpy.data.objects.new('PG_UE_to_Blender',None)
        scene.collection.objects.link(basis)
        basis.scale.x=-1.
        basis.empty_display_size=.08
        rig.parent=basis
        basis.select_set(True)
        bpy.context.view_layer.update()
    if glb_name is None:return
    save_scene(ARMED)
    # All clips remain independent actions. Export the high-detail display set, not hidden distance levels.
    bpy.ops.export_scene.gltf(filepath=str(OUT/glb_name),export_format='GLB',
        use_selection=True,export_animations=True,export_animation_mode='ACTIONS',export_anim_single_armature=True,
        export_frame_range=False,export_force_sampling=True,export_optimize_animation_size=True,export_all_influences=True,
        export_skins=True,export_tangents=True,export_rest_position_armature=True)
    print('Saved guard with halberd',flush=True)
if __name__=='__main__':
    build_weapon()
    build_character()
