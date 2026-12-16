"""Reprint the inventory bills on the existing Vol. II pages, keeping all UE package names."""
import json, os, shutil
from pathlib import Path
import unreal as u

if os.environ.get('FPS_FOLIO_UPDATE_HEADLESS')!='1' and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world():
    raise RuntimeError('Active PIE: no packages written')
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if project.name.lower()!='fpsgame':
    raise RuntimeError('Wrong host, expected FPSGAME')
root=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction'))
batch=root/'EquipmentBlueprint/20261215-MetalOnly'
batch.mkdir(parents=True,exist_ok=True)
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
work=[]
for series in ('Rifles','MachineGuns'):
    base='20261215-'+series
    version=base+'-NoWood'
    folder='Items/EquipmentBlueprint/Pages/'+series
    src=root/'SourceAssets/Items/EquipmentBlueprint'/version
    expected=json.loads((project/'Tools/Items/EquipmentBlueprint/Pages'/series/'pages.json').read_text(encoding='utf-8'))
    for record in expected:
        name='T_Workshop_'+record['id']
        path='/Game/'+folder+'/'+name
        filename=src/'Spreads'/(name+'.png')
        if path in dirty or not filename.is_file() or not E.does_asset_exist(path):
            raise RuntimeError('Missing input or unsaved changes at '+path)
        tex=E.load_asset(path)
        if not tex or E.get_metadata_tag(tex,'FolioPages') not in (base,version):
            raise RuntimeError('Unexpected asset batch at '+path)
        # Keep the first pre-update copy even if an interrupted batch is resumed.
        before=batch/'PreviousContent'/folder
        before.mkdir(exist_ok=True,parents=True)
        for suffix in ('.uasset','.ubulk','.uexp'):
            old=project/'Content'/folder/(name+suffix)
            if old.is_file() and not (before/old.name).exists():
                shutil.copy2(old,before/old.name)
        work.append((path,filename,version))
saved=[]
for path,filename,version in work:
    task=u.AssetImportTask()
    task.destination_path,task.destination_name=path.rsplit('/',1)
    task.filename=str(filename)
    task.automated=True
    task.replace_existing=True
    task.replace_existing_settings=True
    task.save=False
    A.import_asset_tasks([task])
    tex=E.load_asset(path)
    if not tex or not task.imported_object_paths:
        raise RuntimeError('Import failed: '+path)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property('compression_no_alpha',True)
    tex.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property('srgb',True)
    tex.set_editor_property('never_stream',True)
    E.set_metadata_tag(tex,'FolioPages',version)
    if not E.save_loaded_asset(tex,False):
        raise RuntimeError('Could not save '+path)
    saved.append(dict(package=tex.get_path_name(),source=str(filename)))
    (batch/'import.json').write_text(json.dumps(dict(saved=saved,game_tested=False),indent=2),encoding='utf-8')
    u.log('COST_PAGE_SAVED '+path)
u.log('COST_PAGE_COMPLETE '+str(len(saved)))
