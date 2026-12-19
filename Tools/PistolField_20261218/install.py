"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PistolFamily/R3'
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

old='/Game/Weapons/PitViper2011/Integrated20261002/Dual/l/SK_Dual_PitViper2011_l'
target='/Game/Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l'
flag='Interchange.FeatureFlags.Import.FBX'
prev=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    donor=load(old);folder,name=target.rsplit('/',1)
    o=fbx_options(True);o.skeleton=donor.skeleton
    data=o.skeletal_mesh_import_data
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    data.set_editor_property('use_t0_as_ref_pose',False)
    data.set_editor_property('import_meshes_in_bone_hierarchy',True)
    sk=import_file(src/(name+'.fbx'),folder,name,o)
    mats={str(x.material_slot_name).casefold():x.material_interface for x in donor.materials}
    slots=list(sk.materials)
    for i,x in enumerate(slots):
        x.material_interface=mats[str(x.material_slot_name).casefold()]
        slots[i]=x
    sk.set_editor_property('materials',slots)
    sk.set_editor_property('physics_asset',None)
    ed=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.get_default_object(u.SkeletalMeshEditorSubsystem)
    if hasattr(ed,'get_lod_build_settings'):
        opt=ed.get_lod_build_settings(sk,0)
        opt.set_editor_property('use_full_precision_u_vs',True);opt.set_editor_property('use_high_precision_tangent_basis',True)
        opt.set_editor_property('recompute_normals',False)
        ed.set_lod_build_settings(sk,0,opt)
    save(sk)
    name='ue_desert_eagle'
    icon=import_file(src/(name+'.png'),'/Game/ColdSteelData/Icons',name)
    icon.srgb=True;icon.lod_group=u.TextureGroup.TEXTUREGROUP_UI
    icon.compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON
    icon.mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS
    save(icon)
    state['complete']=True;record();print('FIT_STAGE saved',len(state['saved']),flush=True)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(prev))
