"""Make only the eleven new UI textures. No edits to existing atlas packages."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if project!=(BATCH/'GuardFolioHost').resolve():raise RuntimeError('Use GuardFolioHost')
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
version=KEY+'_PlayerR1'
files={}
def texture(root,name,src,alpha):
    path=root+'/'+name
    if E.does_asset_exist(path) and E.get_metadata_tag(E.load_asset(path),'GuardUI')!=version:
        raise RuntimeError('Foreign asset '+path)
    task=u.AssetImportTask()
    task.automated=True
    task.save=False
    task.replace_existing=True
    task.filename=str(src)
    task.destination_path=root
    task.destination_name=name
    A.import_asset_tasks([task])
    tex=E.load_asset(path) if task.imported_object_paths else None
    if not tex:raise RuntimeError('Import failed '+path)
    for k,v in dict(compression_settings=u.TextureCompressionSettings.TC_BC7,compression_no_alpha=not alpha,
        srgb=True,lod_group=u.TextureGroup.TEXTUREGROUP_UI,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
        never_stream=True).items():
        tex.set_editor_property(k,v)
    E.set_metadata_tag(tex,'GuardUI',version)
    if not E.save_loaded_asset(tex,False):raise RuntimeError('Could not save '+path)
    files[path]=dict(source=str(src),source_sha256=digest(src))
    u.log('PG_PLAYER '+path)
for part,item in zip(PARTS,PIECES):
    texture(BASE+'/Icons','T_PG_'+part,OUT/'Icons'/(item+'.png'),True)
for item in ['set_'+SET,*PIECES]:
    name='T_Workshop_'+item
    texture('/Game/Items/EquipmentBlueprint/Pages/Heavy',name,PAGES/'Spreads'/(name+'.png'),False)
write(BATCH/'art_host.json',files)
