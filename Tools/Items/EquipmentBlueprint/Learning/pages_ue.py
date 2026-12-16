"""Install only the learning-state directory plates and shared equipment icon atlas."""
import os,json
from pathlib import Path
import unreal as u

if os.environ.get('CRAFT_PLAN_HEADLESS')!='1' and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('Active PIE: no changes')
root=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction'))
version='20261212-Learning'
src=root/'SourceAssets/Items/EquipmentBlueprint'/version/'Spreads'
batch=root/'EquipmentBlueprint'/version
batch.mkdir(parents=True,exist_ok=True)
mount='/Game/Items/EquipmentBlueprint/Pages/Learning'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
if not E.does_directory_exist(mount):E.make_directory(mount)
saved=[]
for name in ('T_Workshop_Start','T_Workshop_SteelKnown','T_Workshop_CrystalKnown','T_Workshop_BothKnown','T_Workshop_Equipment'):
    path=mount+'/'+name
    if path in dirty or (E.does_asset_exist(path) and E.get_metadata_tag(E.load_asset(path),'FolioPages')!=version):
        raise RuntimeError('Existing package outside this batch '+path)
    t=u.AssetImportTask()
    t.destination_name=name
    t.filename=str(src/(name+'.png'))
    t.destination_path=mount
    t.automated=True
    t.replace_existing=E.does_asset_exist(path)
    t.save=False
    A.import_asset_tasks([t])
    tex=E.load_asset(path)
    if not tex or not t.imported_object_paths:raise RuntimeError('Could not import '+name)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property('compression_no_alpha',name!='T_Workshop_Equipment')
    tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property('srgb',True)
    tex.set_editor_property('never_stream',True)
    E.set_metadata_tag(tex,'FolioPages',version)
    if not E.save_loaded_asset(tex,False):raise RuntimeError('Could not save '+name)
    saved.append(tex.get_path_name())
    u.log('CRAFT_PLAN_SAVED '+saved[-1])
(batch/'import.json').write_text(json.dumps(dict(packages=saved,source=str(src),game_tested=False),indent=2),encoding='utf8')
u.log('CRAFT_PLAN_COMPLETE '+str(batch/'import.json'))
