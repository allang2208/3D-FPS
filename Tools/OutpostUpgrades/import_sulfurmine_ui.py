"""Import the sulfur camp card and three atlas tracks. Additional refining supplies the fourth without opening a map."""
import json
from pathlib import Path
import sys
import unreal as ue

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=True)
(root/'Work/SulfurUpgrades_20261230').mkdir(parents=True, exist_ok=True)
target = '/Game/ColdSteelUI/OutpostUpgrades'
folder = root/'Content/ColdSteelUI/OutpostUpgrades'
names = ['SulfurMineCamp.jpg'] + ['sulfurmine_'+name+'.png' for name in ('scale','sorting','refining')]
lib = ue.EditorAssetLibrary
tasks = []
for name in names:
    source = folder/name
    if not source.is_file() or lib.does_asset_exist(target+'/'+source.stem):
        raise RuntimeError('Missing input or existing package: '+str(source))
    task = ue.AssetImportTask()
    task.set_editor_property('filename', str(source))
    task.set_editor_property('destination_path', target)
    task.set_editor_property('destination_name', source.stem)
    task.set_editor_property('automated', True)
    task.set_editor_property('replace_existing', False)
    task.set_editor_property('save', False)
    tasks.append(task)
ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
saved = []
for name in names:
    path = target+'/'+Path(name).stem
    tex = lib.load_asset(path)
    if not tex:
        raise RuntimeError(path)
    tex.set_editor_property('lod_group',ue.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property('mip_gen_settings',ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property('compression_settings',ue.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property('srgb',True)
    tex.set_editor_property('never_stream',True)
    if not lib.save_loaded_asset(tex,False):
        raise RuntimeError('Save failed for '+path)
    saved.append(dict(package=path,size=[tex.blueprint_get_size_x(),tex.blueprint_get_size_y()]))
(root/'Work/SulfurUpgrades_20261230/import.json').write_text(json.dumps(saved,indent=2),encoding='utf8')
ue.log('Sulfur camp saved '+str(len(saved))+' UI textures')
