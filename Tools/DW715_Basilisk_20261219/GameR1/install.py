"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[2];job=proj/'Work'/here.parent.name/here.name
art=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'SourceAssets/Weapons'/here.parent.name
src=art/'R2'/'FBX'/'Animations'
target='/Game/Weapons/DanWesson715/BasiliskR2'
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

def install():
    sk=load('/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny')
    compression=load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    meta=json.loads((job/'curves.json').read_text())
    for key,values in meta['weights'].items():
        f=src/(key+'.fbx')
        sig=hashlib.sha256(f.read_bytes()).hexdigest()
        if existing(target+'/Animations/'+key,sig):continue
        opt=fbx_options(False);opt.skeleton=sk.skeleton
        imp=opt.anim_sequence_import_data
        imp.set_editor_property('use_default_sample_rate',False)
        imp.set_editor_property('custom_sample_rate',meta['fps'])
        imp.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip=import_file(f,target+'/Animations',key,opt)
        clip.set_editor_property('bone_compression_settings',compression)
        clip.set_editor_property('enable_root_motion',False)
        clip.set_preview_skeletal_mesh(sk)
        times=[i/meta['fps'] for i in range(len(values))]
        for k,name in enumerate(meta['names']):
            u.AnimationLibrary.add_curve(clip,name)
            u.AnimationLibrary.add_float_curve_keys(clip,name,times,[row[k] for row in values])
        state['clips'][key]=[clip.get_path_name(),clip.get_play_length()]
        save(clip,sig)
        print('DW715_SAVED',key,clip.get_play_length(),flush=True)
    for f in sorted((art/here.name/'Audio').glob('S_DW715_*.wav')):
        sig=hashlib.sha256(f.read_bytes()).hexdigest()
        if existing(target+'/Audio/'+f.stem,sig):continue
        wav=import_file(f,target+'/Audio',f.stem)
        wav.set_editor_property('looping',False)
        wav.set_editor_property('compression_quality',95)
        save(wav,sig)
        print('DW715_SAVED',wav.get_name(),flush=True)
    state['complete']=True;record()
flag='Interchange.FeatureFlags.Import.FBX'
old=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    install()
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
