"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PistolFamily/R3'
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
A=u.AssetToolsHelpers.get_asset_tools()
receipt=job/'seat_save.json'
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
flag='Interchange.FeatureFlags.Import.FBX'
old=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    sk=rig(baseV);lib=u.AnimationLibrary
    for key in ('idle','idle_empty','sprint','sprint_empty','aim','aim_empty'):
        path=target+'/PitViper2011/Single/Animations/A_PitViper2011_'+key
        clip=load(path)
        for k in (['PVGripSeat','PVSprintPad'] if key.startswith('sprint') else ['PVGripSeat']):
            if lib.does_curve_exist(clip,k,u.RawCurveTrackTypes.RCT_FLOAT):lib.remove_curve(clip,k)
            lib.add_curve(clip,k)
            lib.add_float_curve_keys(clip,k,[0.,clip.get_play_length()],[1.,1.])
            if hasattr(sk.skeleton,'set_curve_meta_data_morph_target'):sk.skeleton.set_curve_meta_data_morph_target(k,True)
        clip.set_preview_skeletal_mesh(sk);save(clip)
    save(sk.skeleton);state['complete']=True;record()
    print('FIT_STAGE saved pads',len(state['saved']),flush=True)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
