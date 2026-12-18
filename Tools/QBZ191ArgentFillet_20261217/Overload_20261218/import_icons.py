from pathlib import Path
import json,unreal as u
host=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
assert (host/'ArgentIcons.uproject').exists()
dest='/Game/ColdSteelData/Icons'
E=u.EditorAssetLibrary
record={}
for name in json.loads((host/'names.json').read_text()):
 task=u.AssetImportTask();task.automated=True
 task.filename=str(host/'Content/ColdSteelData/Icons'/(name+'.png'))
 task.destination_name=name;task.destination_path=dest
 task.replace_existing=True;task.replace_existing_settings=True;task.save=False
 u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
 tx=u.load_asset(dest+'/'+name)
 if not tx or not task.imported_object_paths:raise RuntimeError('Failed to import '+name)
 tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
 tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
 tx.set_editor_property('never_stream',True);tx.set_editor_property('srgb',True)
 tx.modify()
 if not E.save_loaded_asset(tx,False):raise RuntimeError('Failed to save '+name)
 record[name]=tx.get_path_name()
(host/'saved.json').write_text(json.dumps(record,indent=2))
u.log('ARGENT_CATALOG_SAVED '+str(record))
