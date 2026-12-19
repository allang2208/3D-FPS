"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PistolFamily/R3/Melee_20261219'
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
def publish(tag,side):
    folder=target+'/'+tag+'/'+side;folder_src=src/tag/side
    plan=json.loads((folder_src/'Motion.json').read_text());alias=tag+'/'+side
    if tag=='DesertEagle': sk=load('/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny')
    elif tag=='M1911': sk=load('/Game/Weapons/PistolFamily/R3/M1911/'+side+'/SK_N9_Manny')
    else: sk=load('/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny')
    compression=load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    for key,rows in plan['animations'].items():
        f=folder_src/'Animations'/(key+'.fbx');signature=hashlib.sha256(f.read_bytes()).hexdigest()
        if existing(folder+'/Animations/'+key,signature):continue
        opt=fbx_options(False);opt.skeleton=sk.skeleton
        imp=opt.anim_sequence_import_data
        imp.set_editor_property('use_default_sample_rate',False);imp.set_editor_property('custom_sample_rate',rows['fps'])
        imp.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip=import_file(f,folder+'/Animations',key,opt)
        clip.set_editor_property('bone_compression_settings',compression)
        clip.set_editor_property('enable_root_motion',False);clip.set_preview_skeletal_mesh(sk)
        state['clips'][alias+'/'+key]=[clip.get_path_name(),clip.get_play_length()]
        save(clip,signature)
    print('PAIR_SAVED',side,len(plan['animations']))
flag='Interchange.FeatureFlags.Import.FBX'
old=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    publish('DesertEagle','Single')
    for tag in ('M1911','PitViper2011'):
        for side in ('Single','Left'):publish(tag,side)
    state['complete']=True;record();print('PAIR_SAVED',len(state['saved']),flush=True)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
