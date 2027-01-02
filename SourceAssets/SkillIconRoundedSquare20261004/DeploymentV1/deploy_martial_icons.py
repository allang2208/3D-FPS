"""Reimport only the already-approved 256 px files. Never overwrite an image or its first backup."""
import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path as _Path
import sys as _sys
_project = next(p for p in _Path(__file__).resolve().parents if (p/'FPSGAME.uproject').is_file())
_sys.path.insert(0, str(_project/'Tools/Build'))
import ue_python_queue as _queue
_queue.require_ue_ticket(__file__)
import unreal

root = _project
spec = json.loads((root/'SourceAssets/ProductionMasters_20261228/WorldRoutes/WRT-ART-R01/index.json').read_bytes())
runtime = root/'Content/ColdSteelData/Skills'
author = root/'SourceAssets/SkillIconRoundedSquare20261004'
skills = json.loads((runtime.parent/'skills.json').read_bytes())
icons = []
for item in spec['icons']:
    name = item['name']
    target = runtime/name
    source = root/item['author'].split('/',1)[1]
    digest = hashlib.sha256
    if (target.parent != runtime or skills[item['skill']]['icon'] != 'Skills/'+name
        or digest(target.read_bytes()).hexdigest() != item['outputSHA256']
        or digest(source.read_bytes()).hexdigest() != spec['inputs'][item['author']]
        or digest(target.with_suffix('.uasset').read_bytes()).hexdigest() != item['savedSHA256']):
        raise RuntimeError('The approved icon has changed: ' + name)
    icons.append((item['skill'], source.relative_to(author).as_posix(), name))
work = root/'Work/WRT-ART-R01'/datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
work.mkdir(parents=True, exist_ok=False)
tasks = []
for skill, source_name, runtime_name in icons:
    target = runtime / runtime_name
    task = unreal.AssetImportTask()
    task.filename = str(target)
    task.destination_path = "/Game/ColdSteelData/Skills"
    task.destination_name = target.stem
    task.automated = True
    task.replace_existing = True
    task.save = False
    tasks.append(task)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
saved = []
for entry, task in zip(icons, tasks):
    skill, source_name, runtime_name = entry
    if not task.imported_object_paths:
        raise RuntimeError("Icon import failed: " + skill)
    asset_path = "/Game/ColdSteelData/Skills/" + Path(runtime_name).stem
    texture = unreal.load_asset(asset_path)
    if not isinstance(texture, unreal.Texture2D):
        raise RuntimeError("Expected a Texture2D: " + asset_path)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property("never_stream", True)
    texture.set_editor_property("srgb", True)
    texture.set_editor_property("max_texture_size", 256)
    if not unreal.EditorLoadingAndSavingUtils.save_packages([texture.get_outermost()], False):
        raise RuntimeError("Could not save icon: " + asset_path)
    saved.append({
        "skill": skill,
        "source": str((author / source_name).relative_to(root)),
        "runtime_png": str((runtime / runtime_name).relative_to(root)),
        "asset": texture.get_path_name(),
        "saved": True,
    })
    print("MARTIAL_ICON_SAVED " + skill + " " + texture.get_path_name())

receipt = {
    "selected_by_user": True,
    "style": "faceless figure, simplified dark training clothes, silver action trail and rounded square metal frame",
    "icons": saved,
    "game_tested": False,
}
(work / "deployment_result.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("MARTIAL_SILHOUETTE_DEPLOYMENT_COMPLETE " + str(len(saved)))
