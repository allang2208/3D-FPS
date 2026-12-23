"""V46 motion-only import into a clean skeletal host."""
import os,json
from pathlib import Path
import unreal as u
root=Path(os.environ['LB_ART'])
dst='/Game/Monsters/Loadbearer/PursuitV46'
lib=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
def props(obj,**kwargs):
    for k,v in kwargs.items():obj.set_editor_property(k,v)
    return obj
def save(obj):
    if not obj or not lib.save_loaded_asset(obj,False):raise RuntimeError(str(obj))
    return obj.get_path_name()
def anim(name):
    if lib.does_asset_exist(dst+'/Animations/'+name):return u.load_asset(dst+'/Animations/'+name)
    options=u.FbxImportUI()
    options.automated_import_should_detect_type=False
    options.import_mesh=False;options.import_as_skeletal=False
    options.import_animations=True;options.create_physics_asset=False
    options.import_textures=False;options.import_materials=False
    options.skeleton=u.load_asset('/Game/Monsters/Loadbearer/SK_Loadbearer').skeleton
    options.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION
    props(options.anim_sequence_import_data,animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        use_default_sample_rate=False,custom_sample_rate=60,import_bone_tracks=True,
        remove_redundant_keys=False,convert_scene=True,convert_scene_unit=False,import_uniform_scale=1.)
    job=u.AssetImportTask()
    job.filename=str(root/'Export'/(name+'.fbx'));job.destination_path=dst+'/Animations'
    job.destination_name=name;job.automated=True;job.save=False;job.replace_existing=False;job.options=options
    tools.import_asset_tasks([job])
    return u.load_asset(dst+'/Animations/'+name)

if not lib.does_directory_exist(dst):lib.make_directory(dst)
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
manifest=json.loads((root/'Receipts/motion.json').read_text())
packages=[save(anim('A_LB_'+name)) for name in manifest]
(root/'Receipts/pursuit.json').write_text(json.dumps(packages,indent=2))
u.log_warning('LOADBEARER_PURSUIT_SAVED')
