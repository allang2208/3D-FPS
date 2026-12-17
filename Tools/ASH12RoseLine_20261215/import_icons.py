"""Publish only the new R3 icon family; the generated stock catalog capture is not installed."""
from pathlib import Path
import unreal as u, shutil,json
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
run=root/'Work/ASH12RoseLine_UE_20261215'
receiver='ue_ash12_receiver_ash12_roseline_system'
catalog='ue_ash12_ash12_roseline_system'
attachment='AttachmentIcons20260913'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
record=[]
for source,folder,name in [(run/'Icons','Icons',catalog),(run/'Receiver',attachment,receiver),
                            (run/'Receiver/FramedFirearms',attachment+'/FramedFirearms',receiver)]:
    target=root/'Content/ColdSteelData'/folder/(name+'.png')
    origin=source/target.name
    if not origin.is_file():raise FileNotFoundError(origin)
    if target.is_file() and target.read_bytes()!=origin.read_bytes():
        archive=run/'Previous'/folder
        archive.mkdir(exist_ok=True,parents=True)
        shutil.copy2(target,archive/target.name)
    target.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(origin,target)
    dest='/Game/ColdSteelData/'+folder
    task=u.AssetImportTask()
    task.automated=True; task.save=False;task.replace_existing=True
    task.filename=str(target);task.destination_name=name;task.destination_path=dest
    A.import_asset_tasks([task])
    tx=u.load_asset(dest+'/'+name)
    if not tx:raise RuntimeError('Missing imported art '+str(target))
    tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    tx.set_editor_property('never_stream',True);tx.set_editor_property('srgb',True)
    tx.modify()
    if not E.save_loaded_asset(tx,False):raise RuntimeError('Save failed '+name)
    record.append(tx.get_path_name())
(run/'icons.json').write_text(json.dumps(record,indent=2))
u.log('ROSELINE_ICON_PACKAGES_SAVED')
