"""Import and save the four consumable sounds in a headless UE commandlet."""
from pathlib import Path
import json
from pathlib import Path as _Path
import sys as _sys
_project = next(p for p in _Path(__file__).resolve().parents if (p / 'FPSGAME.uproject').is_file())
_sys.path.insert(0, str(_project / 'Tools/Build'))
import ue_python_queue as _queue
_queue.require_ue_ticket(__file__)

import hashlib
from datetime import datetime, timezone
hub_audio_index = json.loads((_project / 'SourceAssets/ProductionMasters_20261228/HubBuildAudio/HBA-SWALLOW-R01/index.json').read_bytes())
_master = Path(__file__).resolve().parent
for _clip in hub_audio_index['clips']:
    if hashlib.sha256((_master / _clip['wav']).read_bytes()).hexdigest() != _clip['wave']:
        raise RuntimeError('Unexpected audio master ' + _clip['wav'])
_audit = _project / 'Work/HBA-SWALLOW-R01' / datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f')
_audit.mkdir(exist_ok=False, parents=True)
import unreal

editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
if editor and editor.get_game_world():
    raise RuntimeError("Stop the active PIE session before importing consumable sounds; no asset was changed.")

ROOT = Path(unreal.Paths.project_dir()).resolve()
OUT = ROOT / "SourceAssets/ConsumableAudio20261003"
manifest = json.loads((OUT / "audio_manifest.json").read_text(encoding="utf-8"))
destination = manifest["destination"]
if sorted(destination + '/' + row['asset_name'] for row in manifest['recordings']) != sorted(c['asset'] for c in hub_audio_index['clips']):
    raise ValueError('Unexpected consumable audio routing')
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
assets.make_directory(destination)
tools = unreal.AssetToolsHelpers.get_asset_tools()
receipt = {"saved": False, "assets": []}
for entry in manifest["recordings"]:
    task = unreal.AssetImportTask()
    task.filename = str(OUT / "Wav" / (entry["asset_name"] + ".wav"))
    task.destination_path = destination
    task.destination_name = entry["asset_name"]
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Consumable audio import failed: " + entry["asset_name"])
    sound = unreal.load_asset(task.imported_object_paths[0])
    sound.set_editor_property("looping", False)
    sound.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.FORCE_INLINE)
    if not assets.save_loaded_asset(sound, False):
        raise RuntimeError("Consumable audio save failed: " + entry["asset_name"])
    receipt["assets"].append({"path": sound.get_path_name(), "source": entry["source"], "duration_seconds": entry["duration_seconds"]})
    unreal.log("CONSUMABLE_AUDIO_SAVED " + sound.get_path_name())
receipt["saved"] = True
(_audit / "import_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
unreal.log("CONSUMABLE_AUDIO_IMPORT_COMPLETE count=" + str(len(receipt["assets"])))
