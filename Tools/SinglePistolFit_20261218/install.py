"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PistolFamily/R3'
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
receipt=job/'fit_save.json'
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

baseV='/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny'
baseN=target+'/M1911/Left/SK_N9_Manny'
mapV=json.loads((job.parent/'PitViperV2_20261218/ue_import.json').read_text())['bindings'][baseV]
curves=json.loads((src/'curves.json').read_text())
def rig(path):
    if existing(path):return load(path)
    folder,name=path.rsplit('/',1)
    if path==baseN:
        donor=load(target+'/M1911/Single/SK_N9_Manny')
        default={str(m.material_slot_name).casefold():m.material_interface for m in donor.materials}
    else:default={k.casefold():load(v) for k,v in mapV.items()}
    o=fbx_options(True);o.skeleton=load(path+'_Skeleton')
    imp=o.skeletal_mesh_import_data
    imp.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    imp.set_editor_property('use_t0_as_ref_pose',False);imp.set_editor_property('import_morph_targets',True)
    imp.set_editor_property('import_meshes_in_bone_hierarchy',True)
    sk=import_file(src/(name+'.fbx'),folder,name,o)
    slots=list(sk.materials)
    for i,m in enumerate(slots):
        m.material_interface=default[str(m.material_slot_name).casefold().replace('_h_190','_h-190')]
        slots[i]=m
    sk.set_editor_property('materials',slots);sk.set_editor_property('physics_asset',None)
    ed=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.get_default_object(u.SkeletalMeshEditorSubsystem)
    if hasattr(ed,'get_lod_build_settings'):
        bs=ed.get_lod_build_settings(sk,0)
        bs.set_editor_property('use_full_precision_u_vs',True);bs.set_editor_property('use_high_precision_tangent_basis',True)
        bs.set_editor_property('recompute_normals',False);ed.set_lod_build_settings(sk,0,bs)
    save(sk)
    print('FIT_STAGE saved',path,flush=True)
    return sk
def layer(sk,side):
    v=sk.get_name().startswith('SK_Pit')
    prefix=('PV'+('Right' if side=='Single' else 'Left')) if v else 'N9Left'
    lib=u.AnimationLibrary
    keylist=[prefix+'%02d'%j for j in range(24)]+(['PVLeftBind'] if v and side=='Left' else [])
    folder=target+('/PitViper2011/' if v else '/M1911/')+side+'/Animations/A_'+('PitViper2011_' if v else 'N9_')
    for role,c in curves.items():
        if side=='Left' and role.startswith(('aim','inspect')):continue
        path=folder+role
        if existing(path):continue
        clip=load(path)
        weights=c['weights'];times=[i/c['fps'] for i in range(len(weights))]
        for j,key in enumerate(keylist):
            vs=[float(w[j]) if j<24 else 1. for w in weights]
            if all(abs(x)<1.e-6 for x in vs):continue
            if lib.does_curve_exist(clip,key,u.RawCurveTrackTypes.RCT_FLOAT):lib.remove_curve(clip,key)
            lib.add_curve(clip,key)
            lib.add_float_curve_keys(clip,key,times,vs)
            if hasattr(sk.skeleton,'set_curve_meta_data_morph_target'):sk.skeleton.set_curve_meta_data_morph_target(key,True)
        clip.set_preview_skeletal_mesh(sk);save(clip)
    save(sk.skeleton);print('FIT_STAGE hand curves',sk.get_name(),side,flush=True)
def extras():
    for name in ('ue_nightjar_n9','ue_m1911','ue_pit_viper2011'):
        if existing('/Game/ColdSteelData/Icons/'+name):continue
        icon=import_file(src/(name+'.png'),'/Game/ColdSteelData/Icons',name)
        icon.srgb=True;icon.lod_group=u.TextureGroup.TEXTUREGROUP_UI;icon.compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON
        icon.mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS;save(icon)
    folder='/Game/Weapons/PistolGripSurface20260927/M1911'
    name='SM_M1911_GripSurface'
    if existing(folder+'/'+name):return
    opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
    opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_animations=False
    opt.import_materials=False;opt.import_textures=False
    opt.static_mesh_import_data.combine_meshes=True;opt.static_mesh_import_data.auto_generate_collision=False
    m=import_file(src/(name+'.fbx'),folder,name,opt)
    m.set_material(0,load('/Game/Weapons/PistolGripSurface20260927/Materials/M_pistol_grip_granular'));save(m)
flag='Interchange.FeatureFlags.Import.FBX'
old=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    extras()
    pv=rig(baseV);layer(pv,'Single');layer(pv,'Left')
    n9=rig(baseN);layer(n9,'Left')
    state['complete']=True;record();(job/'changed.json').write_text(json.dumps(list(state['saved'])))
    print('FIT_STAGE saved',len(state['saved']),flush=True)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
