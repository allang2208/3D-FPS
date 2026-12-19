"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,os
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/PistolTactical20261218'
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

def install(tag,side):
    path=src/tag/side;folder=target+'/'+tag+'/'+side
    data=json.loads((path/'Motion.json').read_text())
    viper=tag=='PitViper2011';left=side=='Left'
    mesh=load('/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny' if viper else
              '/Game/Weapons/PistolFamily/R3/M1911/'+side+'/SK_N9_Manny')
    prefix=('PVLeft' if left else 'PVRight') if viper else ('N9Left' if left else 'N9Contact')
    for name,info in data['animations'].items():
        f=path/'Animations'/(name+'.fbx')
        stamp=hashlib.sha256(f.read_bytes()+json.dumps(info).encode()).hexdigest()
        if existing(folder+'/'+name,stamp):continue
        opt=fbx_options(False);opt.skeleton=mesh.skeleton
        imp=opt.anim_sequence_import_data
        imp.set_editor_property('use_default_sample_rate',False)
        imp.set_editor_property('custom_sample_rate',info['fps'])
        imp.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip=import_file(f,folder,name,opt)
        clip.set_editor_property('bone_compression_settings',load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel'))
        clip.set_editor_property('enable_root_motion',False)
        clip.set_preview_skeletal_mesh(mesh)
        times=[i/info['fps'] for i in range(info['frames'])]
        keys={prefix+'%02d'%i:[float(x[i]) for x in info['weights']] for i in range(23)}
        if viper:
            if left:keys['PVLeftBind']=[1.]*len(times)
            else:
                keys['PVGripSeat']=[1.]*len(times)
                keys['PVSprintPad']=[1.-float(t) for t in info['support']]
        lib=u.AnimationLibrary
        controller=clip.get_editor_property('controller')
        controller.open_bracket('Attach approved V9 contact corrections',False)
        try:
            for key,values in keys.items():
                if lib.does_curve_exist(clip,key,u.RawCurveTrackTypes.RCT_FLOAT):lib.remove_curve(clip,key)
                lib.add_curve(clip,key)
                lib.add_float_curve_keys(clip,key,times,values)
        finally:controller.close_bracket(False)
        state['clips'][folder+'/'+name]=dict(mesh=mesh.get_path_name(),skeleton=mesh.skeleton.get_path_name(),duration=clip.get_play_length(),keys=list(keys))
        save(clip,stamp)
        print('TACTICAL_SAVED',folder,name,clip.get_play_length(),flush=True)
flag='Interchange.FeatureFlags.Import.FBX'
prior=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    for tag in ['M1911','PitViper2011']:
        for side in ['Single','Left']:install(tag,side)
    state['complete']=True;record()
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(prior))
