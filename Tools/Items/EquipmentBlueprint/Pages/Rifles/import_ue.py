"""Save full spreads in a new namespace under the isolated FolioHost."""
import os,json
from pathlib import Path
import unreal as u

host=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).name
series={'RifleFolioHost':'Rifles','MachineGunFolioHost':'MachineGuns','SniperCritFolioHost':'Snipers',
        'ShotgunFolioHost':'Shotguns','PistolFolioHost':'Pistols','BowFolioHost':'Bows',
        'BowCritFolioHost':'Bows','TwoHandedFolioHost':'TwoHanded',
        'OneHandedFolioHost':'OneHanded','ShieldFolioHost':'Shields',
        'StaffFolioHost':'Staffs','TacticalFolioHost':'Tactical','MagicFolioHost':'Magic',
        'HeavyFolioHost':'Heavy','MarksmanFolioHost':'Marksman',
        'WorkFolioHost':'Work','BackpacksFolioHost':'Backpacks'}.get(host.removesuffix('NoWood'))
if not series:
    raise RuntimeError('Use the isolated folio host only')
root=Path(os.environ['FPS_FOLIO_ART_ROOT'])
version='20261215-'+series+('-NoWood' if host.endswith('NoWood') else '')
if host=='SniperCritFolioHost':version='20261215-SniperCrit'
if host=='BowCritFolioHost':version='20261215-BowCrit'
if host=='TacticalFolioHost':version='20261216-Tactical'
if host=='MagicFolioHost':version='20261216-Magic'
if host=='HeavyFolioHost':version='20261216-Heavy'
if host=='MarksmanFolioHost':version='20261216-Marksman'
if host=='WorkFolioHost':version='20261216-Work'
if host=='BackpacksFolioHost':version='20261216-Backpacks'
src=root/'SourceAssets/Items/EquipmentBlueprint'/version/'Spreads'
batch=root/'EquipmentBlueprint'/version
batch.mkdir(parents=True,exist_ok=True)
mount='/Game/Items/EquipmentBlueprint/Pages/'+series
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
if not E.does_directory_exist(mount):E.make_directory(mount)
saved=[]
for plate in json.loads((src.parent/'plates.json').read_text(encoding='utf8')):
    name=plate['name']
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
    tex.set_editor_property('compression_no_alpha',name not in ('T_Workshop_TwoHandedIcons','T_Workshop_OneHandedIcons'))
    tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property('srgb',True)
    tex.set_editor_property('never_stream',True)
    E.set_metadata_tag(tex,'FolioPages',version)
    if not E.save_loaded_asset(tex,False):raise RuntimeError('Could not save '+name)
    saved.append(tex.get_path_name())
    u.log('RIFLE_FOLIO_SAVED '+saved[-1])
(batch/'host.json').write_text(json.dumps(dict(packages=saved,source=str(src),game_tested=False),indent=2),encoding='utf8')
u.log('RIFLE_FOLIO_COMPLETE '+str(batch/'host.json'))
