"""Write new family package names in a separate studio. Existing dependency packages are never saved."""
from pathlib import Path
import json,unreal as u,hashlib,re
here=Path(__file__).resolve().parent
proj=here.parents[1];job=proj/'Work'/here.name
src=job/'Export'
target='/Game/Weapons/DesertEagle/TacticalSprint_20261228'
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
def publish(side):
    folder=target+'/'+side;folder_src=src/side
    plan=json.loads((folder_src/'Motion.json').read_text());alias=side
    sk=load('/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny')
    compression=load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    curves={}
    for morph in (sk.get_editor_property('morph_targets') if hasattr(sk,'morph_targets') else []):
        match=re.search(r'DEContact(\d+)$',morph.get_name())
        if match:curves[int(match[1])]=morph.get_name()
    if not curves:curves={i:'DEContact%02d'%i for i in range(64)}
    for key,rows in plan['animations'].items():
        f=folder_src/'Animations'/(key+'.fbx');signature=hashlib.sha256(f.read_bytes()+json.dumps(rows).encode()).hexdigest()
        if existing(folder+'/Animations/'+key,signature):continue
        opt=fbx_options(False);opt.skeleton=sk.skeleton
        imp=opt.anim_sequence_import_data
        imp.set_editor_property('use_default_sample_rate',False);imp.set_editor_property('custom_sample_rate',rows['fps'])
        imp.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip=import_file(f,folder+'/Animations',key,opt)
        clip.set_editor_property('bone_compression_settings',compression)
        clip.set_editor_property('enable_root_motion',False);clip.set_preview_skeletal_mesh(sk)
        lib=u.AnimationLibrary
        controller=clip.get_editor_property('controller')
        controller.open_bracket('DE50 support hand release and return',False)
        try:
            times=[i/rows['fps'] for i in range(rows['frames'])]
            # R13 adds ten inspection shapes to the 64-channel R12 contact
            # basis. Emit the source columns only. Leave the other curves idle.
            written=[]
            for i,values in enumerate(zip(*rows['weights'])):
                curve=curves.get(i)
                if not curve:continue
                values=list(values)
                if max(map(abs,values))<1.e-6:continue
                if lib.does_curve_exist(clip,curve,u.RawCurveTrackTypes.RCT_FLOAT):lib.remove_curve(clip,curve)
                lib.add_curve(clip,curve)
                lib.add_float_curve_keys(clip,curve,times,values)
                written.append(curve)
        finally:controller.close_bracket(False)
        state['curves']=written
        state['clips'][alias+'/'+key]=dict(path=clip.get_path_name(),duration=clip.get_play_length(),skeleton=sk.skeleton.get_path_name())
        save(clip,signature)
    print('DE50_TACTICAL_SAVED',side,len(plan['animations']))
flag='Interchange.FeatureFlags.Import.FBX'
old=u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None,flag+' 0')
    publish('Single')
    state['complete']=True;record();print('DE50_TACTICAL_SAVED',len(state['saved']),flush=True)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
