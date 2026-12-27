from pathlib import Path
import sys,unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'FolioHost').resolve():raise RuntimeError('Use ward folio host')
E=u.EditorAssetLibrary
folder='/Game/Items/EquipmentBlueprint/Pages/Pistols'
refs={}
for key,path,alpha in [('T_Workshop_ue_desert_eagle',folio/'Spreads/T_Workshop_ue_desert_eagle.png',False),('T_Workshop_DE50Icon',DATA/table('items')['ue_desert_eagle']['ue_icon'],True)]:
    task=u.AssetImportTask()
    task.destination_name=key
    task.destination_path=folder
    task.filename=str(path)
    task.automated=True
    task.replace_existing=True
    task.save=False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex=E.load_asset(folder+'/'+key) if task.imported_object_paths else None
    if not tex:raise RuntimeError(key)
    for k,v in dict(srgb=True,compression_settings=u.TextureCompressionSettings.TC_BC7,compression_no_alpha=not alpha,
        lod_group=u.TextureGroup.TEXTUREGROUP_UI,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,never_stream=True).items():
        tex.set_editor_property(k,v)
    E.set_metadata_tag(tex,'FolioPages',name)
    if not E.save_loaded_asset(tex,False):raise RuntimeError(key)
    refs[key]=tex.get_path_name()
save(batch/'folio_saved.json',refs)
u.log('WARDROBE Folio pages saved')
