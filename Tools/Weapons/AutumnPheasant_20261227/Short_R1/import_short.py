"""Author SK_725_Manny_Short on the original skeleton, with four mesh-local sockets."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base725 import *
import unreal as u
E=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
def save(obj):
    if not E.save_loaded_asset(obj,False):raise RuntimeError('save failed '+obj.get_path_name())
def create(path,folder,options=None):
    target=folder+'/'+path.stem
    if E.does_asset_exist(target):return u.load_asset(target)
    task=u.AssetImportTask();task.automated=True;task.replace_existing=False;task.save=False
    task.filename=str(path);task.destination_path=folder;task.destination_name=path.stem
    if options:
        task.factory=u.FbxFactory()
        task.options=options
    tools.import_asset_tasks([task])
    asset=u.load_asset(target)
    if not asset:raise RuntimeError('missing '+target)
    return asset

def install():
    variant=read(SOURCE/'variant.json')
    factory=u.load_asset(ROOT+'/'+variant['factory'])
    skeleton=factory.get_editor_property('skeleton')
    if E.does_asset_exist(ROOT+'/'+SK):
        mesh=u.load_asset(ROOT+'/'+SK)
    else:
        fit=u.OverUnderBarrelAuthoring.fit_short_barrel
        u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
        opts=u.FbxImportUI()
        opts.automated_import_should_detect_type=False
        opts.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH
        opts.skeleton=skeleton
        opts.import_as_skeletal=True;opts.import_mesh=True;opts.import_animations=False
        opts.import_materials=False;opts.import_textures=False;opts.create_physics_asset=False
        data=opts.skeletal_mesh_import_data
        data.set_editor_property('import_morph_targets',True)
        data.set_editor_property('update_skeleton_reference_pose',False)
        data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        mesh=create(SOURCE/(SK+'.fbx'),ROOT,opts)
        mesh.set_editor_property('materials',factory.get_editor_property('materials'))
        sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        sub.set_lod_build_settings(mesh,0,sub.get_lod_build_settings(factory,0))
        mesh.set_editor_property('nanite_settings',factory.get_editor_property('nanite_settings'))
        mesh.set_editor_property('lod_settings',factory.get_editor_property('lod_settings'))
        if not sub.regenerate_lod(mesh,4,True,False):raise RuntimeError('LOD generation failed')
        if not fit(mesh,variant['shift_ue_cm']):raise RuntimeError('socket authoring failed')
        save(mesh)
    print('AP725_SHORT saved',mesh.get_path_name(),flush=True)
    assets=[mesh.get_path_name()]
    folder='/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms'
    for path in sorted((SOURCE/'FramedFirearms').glob('ue_725_*.png')):
        if E.does_asset_exist(folder+'/'+path.stem):
            icon=u.load_asset(folder+'/'+path.stem)
        else:
            icon=create(path,folder)
            icon.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
            icon.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
            icon.set_editor_property('srgb',True)
            save(icon)
        assets.append(icon.get_path_name())
    write(SOURCE/'saved_ue.json',dict(assets=assets,base=factory.get_path_name(),skeleton=skeleton.get_path_name(),offset=variant['shift_ue_cm']))
    print('AP725_SHORT assets saved',len(assets),flush=True)

install()
# Release local uobject wrappers before PythonScriptPlugin starts shutdown.
import gc
gc.collect()
