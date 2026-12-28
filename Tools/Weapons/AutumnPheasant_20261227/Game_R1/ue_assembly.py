"""Import the five pieces with the exact same materials as the moving mesh."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import unreal as u
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
AT=u.AssetToolsHelpers.get_asset_tools()
EAL=u.EditorAssetLibrary
directory=ROOT+'/Assembly'
saved={}
for f in sorted((SOURCE/'Assembly').glob('SM_725_*.fbx')):
    dest=directory+'/'+f.stem
    if not EAL.does_asset_exist(dest):
        opt=u.FbxImportUI()
        opt.automated_import_should_detect_type=False
        opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_animations=False
        opt.import_materials=False;opt.import_textures=False
        data=opt.static_mesh_import_data
        data.set_editor_property('auto_generate_collision',False)
        data.set_editor_property('combine_meshes',True)
        data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        t=u.AssetImportTask();t.automated=True;t.replace_existing=False;t.save=False
        t.filename=str(f);t.destination_path=directory;t.destination_name=f.stem
        t.factory=u.FbxFactory();t.options=opt
        AT.import_asset_tasks([t])
    obj=u.load_asset(dest)
    if not obj:raise RuntimeError(dest)
    for j,s in enumerate(obj.get_editor_property('static_materials')):
        slot=re.sub(r'[._]\d{3}$','',str(s.material_slot_name))
        m=u.load_asset(ROOT+'/Materials/M_725_'+slot.split('AP725_')[-1])
        if not m:raise RuntimeError(slot)
        obj.set_material(j,m)
    if not EAL.save_loaded_asset(obj,False):raise RuntimeError(dest)
    saved[f.stem]=obj.get_path_name()
write(SOURCE/'assembly_saved.json',saved)
for f in sorted((SOURCE/'FramedFirearms').glob('*.png')):
    folder='/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms'
    t=u.AssetImportTask();t.automated=True;t.replace_existing=True;t.save=False
    t.filename=str(PROJ/'Content'/folder[6:]/f.name)
    t.destination_path=folder;t.destination_name=f.stem
    AT.import_asset_tasks([t])
    icon=u.load_asset(folder+'/'+f.stem)
    if not icon:raise RuntimeError(f.stem)
    icon.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    icon.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    icon.set_editor_property('srgb',True)
    if not EAL.save_loaded_asset(icon,False):raise RuntimeError(f.stem)
