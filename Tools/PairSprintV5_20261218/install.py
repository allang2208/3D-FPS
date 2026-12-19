"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PairSprintV5_20261218'
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
receipt=job/'ue_import.json'
state=json.loads(receipt.read_text(encoding='utf8')) if receipt.exists() else dict(saved={},profiles={},clips={},curves=[])
def record():
    receipt.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf8')
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError('Missing '+str(path))
    return a
def save(obj,marker='1'):
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()],False):raise RuntimeError(obj.get_path_name())
    state['saved'][obj.get_path_name().split('.')[0]]=marker
    record()
def existing(path,version='1'):
    return state['saved'].get(path)==version and E.does_asset_exist(path)
def import_file(path,folder,name,options=None):
    task=u.AssetImportTask();task.filename=str(path);task.destination_path=folder;task.destination_name=name
    task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
    if options:task.options=options;task.factory=u.FbxFactory()
    A.import_asset_tasks([task])
    obj=load(folder+'/'+name)
    return obj
def fbx_options(skeletal):
    o=u.FbxImportUI();o.automated_import_should_detect_type=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else u.FBXImportType.FBXIT_ANIMATION
    o.import_as_skeletal=True;o.import_mesh=skeletal;o.import_animations=not skeletal
    o.import_materials=False;o.import_textures=False;o.create_physics_asset=False
    return o

right='/Game/Weapons/PitViper2011/PairSprintV5_20261218/SK_Dual_PitViper2011_r'
def viper_right():
    if existing(right):return load(right)
    folder,name=right.rsplit('/',1)
    old=load('/Game/Weapons/PitViper2011/Integrated20261002/Dual/r/'+name)
    opts=fbx_options(True);opts.skeleton=old.skeleton
    desc=opts.skeletal_mesh_import_data
    desc.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    desc.set_editor_property('use_t0_as_ref_pose',False)
    desc.set_editor_property('import_meshes_in_bone_hierarchy',True)
    sk=import_file(src/'PitViper2011/r'/(name+'.fbx'),folder,name,opts)
    bindings={str(x.material_slot_name).casefold():x.material_interface for x in old.materials}
    slots=list(sk.materials)
    for i,x in enumerate(slots):
        x.material_interface=bindings[str(x.material_slot_name).casefold().replace('_h_190','_h-190')]
        slots[i]=x
    sk.set_editor_property('materials',slots);sk.set_editor_property('physics_asset',None)
    ed=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.get_default_object(u.SkeletalMeshEditorSubsystem)
    if hasattr(ed,'get_lod_build_settings'):
        settings=ed.get_lod_build_settings(sk,0)
        settings.set_editor_property('use_full_precision_u_vs',True)
        settings.set_editor_property('use_high_precision_tangent_basis',True)
        settings.set_editor_property('recompute_normals',False)
        ed.set_lod_build_settings(sk,0,settings)
    save(sk)
    print('PAIR_SAVED',right,flush=True)
    return sk
def bake(tag,side):
    source=src/tag/side
    plan=json.loads((source/'Motion.json').read_text())
    folder=target+'/'+tag+'/'+side
    if tag=='PitViper2011':
        sk=viper_right() if side=='r' else load('/Game/Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l')
    else:sk=load('/Game/Weapons/PistolFamily/R3/'+tag+'/'+side+'/'+plan['mesh'])
    compression=load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    for key,row in plan['animations'].items():
        f=source/'Animations'/(key+'.fbx')
        signature=hashlib.sha256(f.read_bytes()).hexdigest()
        if existing(folder+'/'+key,signature):continue
        opt=fbx_options(False);opt.skeleton=sk.skeleton
        imp=opt.anim_sequence_import_data
        imp.set_editor_property('use_default_sample_rate',False)
        imp.set_editor_property('custom_sample_rate',row['fps'])
        imp.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip=import_file(f,folder,key,opt)
        clip.set_editor_property('bone_compression_settings',compression)
        clip.set_editor_property('enable_root_motion',False);clip.set_preview_skeletal_mesh(sk)
        state['clips'][folder+'/'+key]=dict(mesh=sk.get_path_name(),rig=sk.skeleton.get_path_name(),duration=clip.get_play_length(),source=signature)
        save(clip,signature)
        print('PAIR_SAVED',key,clip.get_play_length(),flush=True)
flag='Interchange.FeatureFlags.Import.FBX'
prior=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    for tag in ('M1911','PitViper2011','DesertEagle'):
        for side in ('r','l'):bake(tag,side)
    state['complete']=True;record()
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(prior))
