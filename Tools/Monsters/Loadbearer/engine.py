"""UE5.8 -run=pythonscript. Author only new packages, then inspect via a second process."""
from pathlib import Path
import unreal as u
import os,json
root=Path(os.environ['LB_ART'])
phase=os.environ['LB_PHASE']
dst='/Game/Monsters/Loadbearer'
armed=(phase=='axe')
if armed: dst+='/AxeV2'
if phase=='drag': dst+='/DragV3'
if phase=='sweep': dst+='/SweepV5'
if phase in ('arms','armcheck'): dst+='/ArmsV4'
power = phase in ('power','powercheck','backswing')
if power: dst+='/BackswingV10' if phase=='backswing' else '/SweepV6'
forehand={'chop':'/ChopV7','heavy':'/ChopV8','reach':'/ReachV9','pullback':'/PullbackV12','leap':'/LeapV15','dive':'/LeapV16','guard':'/LeapV17','crash':'/LeapV18'}
chop=phase in forehand
if chop:dst+=forehand[phase]
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
# V47 keeps only the approved runtime exports. Historical review clips
# are never prerequisites for importing today's skeleton or equipment.
clips={} if phase in ('unbound','import','audit','physics','axe','drag','sweep') else json.loads((root/'Receipts/motion.json').read_text())
if phase in ('arms','armcheck'):
    clips={k:v for k,v in clips.items() if k in ('Idle','Death','Hit','Stun','Push')}
def save(obj):
    if not lib.save_loaded_asset(obj,False):raise RuntimeError('Save '+obj.get_name())
def load(name):
    obj=u.load_asset(dst+'/'+name)
    if not obj:raise RuntimeError('Load '+name)
    return obj
def new(name,cls,factory):
    if lib.does_asset_exist(dst+'/'+name):return load(name)
    return tools.create_asset(name,dst,cls,factory)
def set_props(obj,**kw):
    for k,v in kw.items():obj.set_editor_property(k,v)
def prop(obj,k):
    try:return obj.get_editor_property(k)
    except Exception:return None
def take(name,opts=None):
    folder=dst+('/Animations' if name.startswith('A_') else '')
    path=folder+'/'+name
    if lib.does_asset_exist(path):return u.load_asset(path)
    f=(root/'Export'/(name+'.fbx')) if opts else (root/'Maps'/(name+'.png'))
    task=u.AssetImportTask()
    task.filename=str(f);task.destination_path=folder;task.destination_name=name
    task.replace_existing=False;task.automated=True;task.save=False
    if opts:task.options=opts
    tools.import_asset_tasks([task])
    return load(path[len(dst)+1:])
def material():
    m=new('M_LB_DoubleAxe' if armed else 'M_Loadbearer',u.Material,u.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    set_props(m,blend_mode=u.BlendMode.BLEND_OPAQUE,two_sided=True)
    if not armed:
        mel.set_base_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH,True)
        set_props(m,used_with_nanite=True,used_with_instanced_static_meshes=True)
    for i,(key,comp,kind) in enumerate([('BC','DEFAULT','COLOR'),('N','NORMALMAP','NORMAL'),('ORM','MASKS','MASKS')]):
        tex=take('T_Axe_'+('MR' if key=='ORM' else key) if armed else 'T_LB_'+key)
        set_props(tex,compression_settings=getattr(u.TextureCompressionSettings,'TC_'+comp),srgb=i==0,
                  never_stream=False,max_texture_size=2048 if i==2 or armed else 4096,
                  lod_group=getattr(u.TextureGroup,['TEXTUREGROUP_CHARACTER','TEXTUREGROUP_CHARACTER_NORMAL_MAP','TEXTUREGROUP_CHARACTER_SPECULAR'][i]))
        if i==1:set_props(tex,flip_green_channel=True)
        save(tex)
        node=mel.create_material_expression(m,u.MaterialExpressionTextureSample,-560,i*290-280)
        set_props(node,texture=tex,sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
        for pin,slot in [[('RGB','BASE_COLOR')],[('RGB','NORMAL')],[('G','ROUGHNESS'),('B','METALLIC')]][i]:
            if not mel.connect_material_property(node,pin,getattr(u.MaterialProperty,'MP_'+slot)):raise RuntimeError(slot)
    mel.recompile_material(m)
    save(m)
    return m
def fbx(sk=None):
    o=u.FbxImportUI()
    o.automated_import_should_detect_type=False
    o.import_mesh=not sk;o.import_as_skeletal=not sk;o.create_physics_asset=not sk
    o.import_animations=bool(sk);o.import_textures=False;o.import_materials=False
    if sk:
        o.skeleton=sk.skeleton;o.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION
        set_props(o.anim_sequence_import_data,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
                  use_default_sample_rate=False,custom_sample_rate=60,import_bone_tracks=True,remove_redundant_keys=False,
                  convert_scene=True,convert_scene_unit=False,import_uniform_scale=1.)
    else:
        o.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH
        set_props(o.skeletal_mesh_import_data,import_mesh_lods=False,use_t0_as_ref_pose=False,
                  convert_scene=True,convert_scene_unit=False,import_uniform_scale=1.,
                  normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return o
def lods(sk,persist=True):
    factory=u.DataAssetFactory();factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
    policy=load('LOD_Loadbearer') if lib.does_asset_exist(dst+'/LOD_Loadbearer') else new('LOD_Loadbearer',u.SkeletalMeshLODSettings,factory)
    groups=[]
    for ratio,screen in [(1.,1.),(.52,.36),(.24,.17),(.10,.075)]:
        g=u.SkeletalMeshLODGroupSettings();r=prop(g,'reduction_settings')
        set_props(r,base_lod=0,num_of_triangles_percentage=ratio,num_of_vert_percentage=ratio,
            max_bones_per_vertex=4,enforce_bone_boundaries=True,merge_coincident_vert_bones=False,
            welding_threshold=0.,recalc_normals=False,lock_edges=True)
        set_props(g,reduction_settings=r,screen_size=u.PerPlatformFloat(default=screen));groups.append(g)
    set_props(policy,lod_groups=groups);save(policy)
    set_props(sk,lod_settings=policy)
    if sub.get_lod_count(sk)<4 and not sub.regenerate_lod(sk,4,False,False):raise RuntimeError('LOD allocation')
    models=list(prop(sk,'source_models'))
    for i,model in enumerate(models):
        if i:set_props(model,reduction_settings=prop(groups[i],'reduction_settings'))
    set_props(sk,source_models=models)
    if not sub.regenerate_lod(sk,4,True,False):raise RuntimeError('LOD build')
    if persist:save(sk)
if phase in ('relief','overarm','stonecast','stonetension','stonedrag','lowcast','flail','stride','chainsweep','march','reversal','reclaim','snap','forehand'):
    dst+={'overarm':'/OverarmV22','relief':'/ReliefV21','stonecast':'/StoneCastV23','stonetension':'/StoneTensionV24',
          'stonedrag':'/StoneDragV25','lowcast':'/LowCastV27','flail':'/FlailV29','stride':'/StrideV32','chainsweep':'/ChainSweepV33','march':'/MarchV34','reversal':'/ReversalV35','reclaim':'/ReclaimV36','snap':'/SnapV37','forehand':'/ForehandV38'}[phase]
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    sk=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer')
    packages=[]
    if phase=='flail':
        master=u.load_asset('/Game/Monsters/Loadbearer/M_Loadbearer')
        sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
        key='SM_LB_BridledStone'
        anchors={'LB_Release':(0,0,0),'LB_EyeA':(-69,0,14),'LB_EyeB':(69,0,14),'LB_StrikeTip':(-14.33,-11.30,204.62)}
        o=u.FbxImportUI()
        o.automated_import_should_detect_type=False
        o.import_mesh=True;o.import_as_skeletal=False;o.create_physics_asset=False
        o.import_animations=False;o.import_textures=False;o.import_materials=False
        o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        set_props(o.static_mesh_import_data,import_mesh_lods=False,combine_meshes=True,auto_generate_collision=False,
            one_convex_hull_per_ucx=True,convert_scene=True,convert_scene_unit=False,import_uniform_scale=1.,
            generate_lightmap_u_vs=False,normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        mesh=take(key,o)
        mesh.modify()
        slots=list(prop(mesh,'static_materials'))
        for slot in slots:set_props(slot,material_interface=master)
        ns=prop(mesh,'nanite_settings');ns.enabled=True
        set_props(ns,explicit_tangents=True,fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES,
                  fallback_percent_triangles=1.,fallback_relative_error=0.)
        set_props(mesh,static_materials=slots,nanite_settings=ns,support_ray_tracing=False)
        screens=[1.,.23,.08]
        lod=u.StaticMeshReductionOptions()
        lod.auto_compute_lod_screen_size=False
        lod.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=r,screen_size=s)
            for r,s in zip((1.,.48,.21),screens)]
        if sm.set_lods(mesh,lod)<3 or not sm.set_lod_screen_sizes(mesh,screens):raise RuntimeError('Stone fallback LODs')
        for name,p in anchors.items():
            skt=mesh.find_socket(name)
            if not skt:
                skt=u.StaticMeshSocket(outer=mesh,name=name)
                skt.set_editor_property('socket_name',u.Name(name))
                mesh.add_socket(skt)
            set_props(skt,relative_location=u.Vector(*p),relative_scale=u.Vector(1.,1.,1.))
        height=mesh.get_bounds().box_extent.z*2.
        if not 195.<height<225.:raise ValueError('Stone height must be centimetres '+str(height))
        if not master or sm.get_convex_collision_count(mesh)!=4:raise RuntimeError('Expected master and four UCX hulls')
        save(mesh)
        packages.append(mesh.get_path_name())
        (root/'Receipts/bridle.json').write_text(json.dumps(dict(eyes=anchors,height_cm=height,nanite=ns.enabled,hulls=sm.get_convex_collision_count(mesh)),indent=2))
    clip_names={'forehand':tuple('Left'+k for k in clips),'snap':tuple('Left'+k for k in clips),'reclaim':tuple('Left'+k for k in clips),'reversal':('StoneSweep','StoneReturn'),'march':('Stride',),'chainsweep':('StoneSweep',),'stride':('Stride',),'flail':('StoneCast','StoneCheck'),'overarm':('Cast','CastNear'),'relief':('Cast','Hold','Stride','Sling'),
                'stonecast':('StoneCast','StoneCheck'),'stonetension':('StoneCast','StoneCheck'),
                'stonedrag':('StoneCast','StoneCheck','Hold','Stride'),'lowcast':('StoneCast','StoneCheck')}[phase]
    if phase=='relief':clip_names=('Hold','Sling')
    if phase=='stonedrag':clip_names=('Hold',)
    if phase=='forehand':clip_names=tuple(k for k in clip_names if k!='LeftStride')
    for key in clip_names:
        seq=take('A_LB_'+key,fbx(sk))
        save(seq)
        packages.append(seq.get_path_name())
    (root/'Receipts'/(phase+'.json')).write_text(json.dumps(packages,indent=2))
elif phase=='clothcatch':
    dst+='/ClothCatchV26'
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    source='/Game/Monsters/Loadbearer/'
    rig=u.load_asset(source+'SK_Loadbearer')
    pa=u.load_asset(source+'Phase2V19/PA_LB_Unbound')
    base_mat=u.load_asset(source+'M_Loadbearer')
    cloth=u.load_asset(source+'SweepV5/M_LB_LooseHem')
    if not all((rig,pa,base_mat,cloth)):raise RuntimeError('V26 dependencies missing')
    def skin26(key):
        opts=fbx();opts.skeleton=rig.skeleton;opts.physics_asset=pa
        opts.create_physics_asset=False
        return take(key,opts)
    sk=skin26('SK_LB_Unbound')
    slots=list(prop(sk,'materials'))
    if len(slots)!=2 or sk.skeleton!=rig.skeleton:raise RuntimeError('V26 mesh layout')
    for slot in slots:
        set_props(slot,material_interface=cloth if 'LooseHem' in str(prop(slot,'imported_material_slot_name')) else base_mat)
    set_props(sk,materials=slots,physics_asset=pa)
    donor=skin26('SK_LB_HemSource')
    lods(sk,False)
    if not u.LoadbearerLord.bind_loadbearer_drape(sk,donor):raise RuntimeError('V26 apron bind')
    save(sk)
    packages=[sk.get_path_name(),prop(sk,'lod_settings').get_path_name()]
    for tag in ('Cast','CastNear'):
        seq=take('A_LB_'+tag,fbx(sk))
        save(seq);packages.append(seq.get_path_name())
    (root/'Receipts/clothcatch.json').write_text(json.dumps(packages,indent=2))
elif phase=='cast':
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent/'RightCast'))
    from author_cast import install
    dst+='/RightCastV20'
    install(root,dst,fbx,take,save,prop,set_props)
elif phase=='unbound':
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent/'Unbound'))
    from author_unbound import install
    dst+='/Phase2V19'
    install(root,dst,fbx,take,save,prop,set_props,lods)
elif phase=='sweep':
    # All writes are under a fresh, feature-owned subtree. Reuse the production skeleton,
    # PA and material references, without saving any of the original body assets.
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    body=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer')
    original=u.load_asset('/Game/Monsters/Loadbearer/M_Loadbearer')
    if not body or not original:raise RuntimeError('Missing V1 sources')
    def garment(name):
        opts=fbx()
        opts.skeleton=body.skeleton
        opts.create_physics_asset=False
        opts.physics_asset=prop(body,'physics_asset')
        return take(name,opts)
    if lib.does_asset_exist(dst+'/SK_LB_Draped'):raise RuntimeError('Keep existing draped body')
    sk=garment('SK_LB_Draped')
    proxy=garment('SK_LB_HemSource')
    if sk.skeleton!=body.skeleton or proxy.skeleton!=body.skeleton:raise RuntimeError('V1 skeleton required')
    cloth=load('M_LB_LooseHem') if lib.does_asset_exist(dst+'/M_LB_LooseHem') else tools.duplicate_asset('M_LB_LooseHem',dst,original)
    mel.set_base_material_usage(cloth,u.MaterialUsage.MATUSAGE_CLOTHING,True)
    mel.set_base_material_usage(cloth,u.MaterialUsage.MATUSAGE_SKELETAL_MESH,True)
    mel.recompile_material(cloth)
    save(cloth)
    slots=list(prop(sk,'materials'))
    if len(slots)!=2: raise RuntimeError('Expected body + hem')
    for slot in slots:
        key=str(prop(slot,'imported_material_slot_name'))
        set_props(slot,material_interface=cloth if 'LooseHem' in key else original)
    set_props(sk,materials=slots,physics_asset=prop(body,'physics_asset'))
    # The V5 garment shares its skeleton with the V6 final sweep.
    lods(sk,False)
    if not u.LoadbearerLord.bind_loadbearer_drape(sk,proxy):raise RuntimeError('Hem binding failed')
    save(sk)
    (root/'Receipts/sweep.json').write_text(json.dumps(dict(mesh=sk.get_path_name(),
        skeleton=sk.skeleton.get_path_name(),physics=prop(sk,'physics_asset').get_path_name(),
        slots=[prop(slot,'material_interface').get_path_name() for slot in slots],lods=sub.get_lod_count(sk)),indent=2))
elif phase in ('arms','armcheck') or power or chop:
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    sk=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer')
    packages=[];poses={}
    options=u.AnimPoseEvaluationOptions()
    options.optional_skeletal_mesh=sk
    options.evaluation_type=u.AnimDataEvalType.COMPRESSED
    options.incorporate_root_motion_into_pose=False
    api=u.AnimPoseExtensions
    for k,row in clips.items():
        name=('A_LBC_' if chop else ('A_LBP_' if power else 'A_LBR_'))+k
        if phase in ('arms','power','backswing') or chop:
            seq=take(name,fbx(sk))
            save(seq)
            packages.append(seq.get_path_name())
        else:
            seq=load('Animations/'+name)
            keys=['upperarm_r','lowerarm_r','hand_r','middle_01_r','grip_r','upperarm_l','lowerarm_l','hand_l','middle_01_l']
            if power:keys.extend(['pelvis','spine','chest','neck','head','clavicle_r','clavicle_l','foot_l','foot_r'])
            if not poses:
                ref=api.get_reference_pose(sk.skeleton)
                poses['reference']={}
                for bone in keys:
                    pose0=api.get_bone_pose(ref,bone,u.AnimPoseSpaces.WORLD)
                    p=pose0.translation;q=pose0.rotation
                    poses['reference'][bone]=[p.x,p.y,p.z,q.x,q.y,q.z,q.w]
            frames=[]
            for tick in range(row['frames']):
                pose=api.get_anim_pose_at_time(seq,min(tick/60.,seq.get_play_length()),options)
                frame={}
                for bone in keys:
                    transform=api.get_bone_pose(pose,bone,u.AnimPoseSpaces.WORLD)
                    p=transform.translation
                    q=transform.rotation
                    frame[bone]=[p.x,p.y,p.z,q.x,q.y,q.z,q.w]
                frames.append(frame)
            poses[k]=frames
    (root/'Receipts'/(phase+'.json')).write_text(json.dumps(packages if phase in ('arms','power','backswing') or chop else poses))
elif phase=='drag':
    import sys
    sys.path.insert(0,str(Path(__file__).parent))
    from Drag.material import author
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    sk=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer')
    packages=[author(u,new,save).get_path_name()]
    for k in clips:
        seq=take('A_LBD_'+k,fbx(sk))
        save(seq)
        packages.append(seq.get_path_name())
    (root/'Receipts/drag.json').write_text(json.dumps(packages,indent=2))
elif armed:
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    sk=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer')
    m=material()
    o=u.FbxImportUI()
    o.automated_import_should_detect_type=False
    o.import_mesh=True;o.import_as_skeletal=False;o.create_physics_asset=False
    o.import_animations=False;o.import_textures=False;o.import_materials=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    set_props(o.static_mesh_import_data,import_mesh_lods=False,combine_meshes=True,auto_generate_collision=False,
              convert_scene=True,convert_scene_unit=False,import_uniform_scale=1.,generate_lightmap_u_vs=False,
              normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    mesh=take('SM_LB_DoubleAxe',o)
    sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    slots=list(prop(mesh,'static_materials'))
    set_props(slots[0],material_interface=m)
    ns=prop(mesh,'nanite_settings');ns.enabled=False
    set_props(mesh,static_materials=slots,nanite_settings=ns,support_ray_tracing=False)
    lod=u.StaticMeshReductionOptions()
    lod.auto_compute_lod_screen_size=False
    lod.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=v,screen_size=h)
                            for v,h in [(1.,1.),(.50,.24),(.22,.09)]]
    sm.set_lods(mesh,lod)
    sm.remove_collisions(mesh)
    save(mesh)
    packages=[mesh.get_path_name(),m.get_path_name()]
    for k in clips:
        seq=take('A_LBA_'+k,fbx(sk))
        save(seq)
        packages.append(seq.get_path_name())
    (root/'Receipts/axe.json').write_text(json.dumps(packages,indent=2))
elif phase=='import':
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    if not lib.does_directory_exist(dst):lib.make_directory(dst)
    mat=material()
    sk=take('SK_Loadbearer',fbx())
    slots=list(prop(sk,'materials'))
    assert len(slots)==1
    set_props(slots[0],material_interface=mat)
    set_props(sk,materials=slots)
    save(sk.skeleton);save(prop(sk,'physics_asset'));save(sk)
    for clip in clips:
        seq=take('A_LB_'+clip,fbx(sk))
        save(seq)
    lods(sk)
elif phase=='physics':
    sk=load('SK_Loadbearer')
    assert u.LoadbearerLord.prepare_loadbearer_physics(sk)
    save(prop(sk,'physics_asset'));save(sk)
elif phase=='audit':
    sk=load('SK_Loadbearer')
    info=json.loads(u.LoadbearerLord.inspect_loadbearer(sk))
    cdo=u.get_default_object(u.LoadbearerLord)
    tags=[str(tag) for tag in prop(cdo,'tags')]
    info['class_defaults']=dict(tags=tags,replicates=prop(cdo,'replicates'),replicate_movement=prop(cdo,'replicate_movement'),
                                pawn_class=cdo.get_class().get_path_name(),mesh_rotation=str(prop(prop(cdo,'mesh'),'relative_rotation')))
    assert all(k in tags for k in ['Enemy','Lord','KnockdownImmune','Loadbearer']) and 'KnockbackImmune' not in tags
    mat=load('M_Loadbearer')
    info['material']={k:str(prop(mat,k)) for k in ['blend_mode','used_with_skeletal_mesh','two_sided','used_with_nanite']}
    info['textures']={}
    info['clips']={}
    for key in ['BC','N','ORM']:
        tex=load('T_LB_'+key)
        info['textures'][key]=dict(width=tex.blueprint_get_size_x(),height=tex.blueprint_get_size_y(),max_size=prop(tex,'max_texture_size'),
              never_stream=prop(tex,'never_stream'),srgb=prop(tex,'srgb'),compression=str(prop(tex,'compression_settings')),group=str(prop(tex,'lod_group')),flip_green=prop(tex,'flip_green_channel'))
    for key,rec in clips.items():
        seq=load('Animations/A_LB_'+key)
        info['clips'][key]=dict(seconds=seq.get_play_length(),skeleton=seq.get_editor_property('skeleton').get_path_name())
        assert seq.get_editor_property('skeleton')==sk.skeleton and abs(seq.get_play_length()-rec['seconds'])<.002
    (root/'Receipts/ue.json').write_text(json.dumps(info,indent=2))
else:raise ValueError(phase)
u.log_warning('LOADBEARER_COMPLETE_'+phase)
