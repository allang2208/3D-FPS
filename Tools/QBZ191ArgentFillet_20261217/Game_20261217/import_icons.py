"""Import grayscale workbench cards and the colour inventory fallback into the game."""
from pathlib import Path
import unreal as u,shutil,json
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
work=root/'Work/QBZ191ArgentFillet_20261217/Game_20261217'
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
attachment='AttachmentIcons20260913'
icons=json.loads((work/'icons_source.json').read_text(encoding='utf-8-sig'))
rows=[(folder,name) for folder in (attachment,attachment+'/FramedFirearms') for name in icons]+[('Icons','ue_qbz191_qbz191_argent_system')]
record=[]
for folder,name in rows:
 target=root/'Content/ColdSteelData'/folder/(name+'.png')
 source=work/folder/(name+'.png')
 if not source.is_file():raise RuntimeError('Missing rendered art '+str(source))
 if target.is_file() and target.read_bytes()!=source.read_bytes():raise RuntimeError('Icon already exists '+str(target))
 shutil.copyfile(source,target)
 dest='/Game/ColdSteelData/'+folder
 task=u.AssetImportTask();task.automated=True;task.filename=str(target);task.destination_name=name
 task.destination_path=dest;task.replace_existing=True;task.save=False
 A.import_asset_tasks([task])
 tx=u.load_asset(dest+'/'+name)
 if not tx:raise RuntimeError('Failed to import '+name)
 tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
 tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
 tx.set_editor_property('never_stream',True);tx.set_editor_property('srgb',True)
 tx.modify()
 if not E.save_loaded_asset(tx,False):raise RuntimeError('Save failed '+name)
 record.append(tx.get_path_name())
(work/'icons.json').write_text(json.dumps(record,indent=2))
u.log('ARGENT_ICON_PACKAGES_SAVED '+str(len(record)))
