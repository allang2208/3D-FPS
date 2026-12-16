"""Rebind four named UI textures and the existing tactical belt leaf. Never save a map."""
from pathlib import Path
import shutil, json, hashlib
import unreal as u

P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
R=Path("F:/FPSGAMEData/ArtProduction/BeltAtelier20261216")
if not (P/'FPSGAME.uproject').is_file():raise RuntimeError('Only the mounted FPSGAME project can publish prints')
if '-run=' not in u.SystemLibrary.get_command_line().lower():
    editor=u.get_editor_subsystem(u.LevelEditorSubsystem)
    if editor and editor.is_in_play_in_editor():raise RuntimeError('Keep active PIE. Prints pending.')
dirty={x.get_name() for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
E,A=u.EditorAssetLibrary,u.AssetToolsHelpers.get_asset_tools()
policy=json.loads((P/'Tools/BeltIcons/policy.json').read_text(encoding='utf-8-sig'))
paths={key:row['texture'] for key,row in policy['items'].items()}
paths['ue_leather_quiver_belt']='/Game/Characters/ModularOutfit20260924/LeatherQuiverBelt20261025/Icons/T_LeatherQuiverBelt_Icon'
leaf='T_Workshop_ue_tactical_magazine_belt'
paths[leaf]='/Game/Items/EquipmentBlueprint/Pages/Tactical/'+leaf
if dirty.intersection(paths.values()):raise RuntimeError('Keep unsaved content: '+str(dirty.intersection(paths.values())))
out={}
for key,path in paths.items():
    src=R/(key+'.png') if key==leaf else R/'Icons'/key/(key+'.png')
    package=P/'Content'/(path[6:]+'.uasset')
    if not package.exists() or not src.exists():raise RuntimeError('Missing print input: '+str(path))
    if not E.does_asset_exist(path):
        u.AssetRegistryHelpers.get_asset_registry().scan_files_synchronous([str(package)],True)
    target=R/'Before'/key
    target.mkdir(exist_ok=True,parents=True)
    for original in (package,package.with_suffix('.uexp'),package.with_suffix('.ubulk')):
        if original.exists() and not (target/original.name).exists():shutil.copy2(original,target/original.name)
    task=u.AssetImportTask()
    task.destination_path,task.destination_name=path.rsplit('/',1)
    task.filename=str(src);task.automated=True;task.save=False;task.replace_existing=True
    A.import_asset_tasks([task])
    tex=E.load_asset(path)
    if not tex or not task.imported_object_paths:raise RuntimeError('No print imported: '+key)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_BC7 if key==leaf else u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property('compression_no_alpha',key==leaf)
    tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property('srgb',True)
    if key==leaf:
        tex.set_editor_property('never_stream',True)
        E.set_metadata_tag(tex,'FolioPages','20261216-Tactical')
    E.set_metadata_tag(tex,'BeltFinish','BeltAtelier20261216')
    if not E.save_loaded_asset(tex,False):raise RuntimeError('Saving '+key)
    out[key]=dict(path=tex.get_path_name(),png=str(src),sha=hashlib.sha256(src.read_bytes()).hexdigest())
    (R/'prints.json').write_text(json.dumps(out,indent=2),encoding='utf8')
print('ATELIER PRINTS '+str(len(out)))
