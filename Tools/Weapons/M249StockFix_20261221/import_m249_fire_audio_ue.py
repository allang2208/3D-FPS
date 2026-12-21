"""Re-import the 8 fixed de-split COD MW19 Bruen Mk9 firing & suppressed SoundWaves
into /Game/Weapons/M249_MW19_R2/Audio/ as 48 kHz PCM FORCE_INLINE assets."""
import json
from pathlib import Path
import unreal as u

WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249_MW19_Game_20261221")
OUT_JSON = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\StockFix\m249_audio_reimport_report.json")
FOLDER = "/Game/Weapons/M249_MW19_R2/Audio"

manifest = json.loads((WORK_DIR / "audio_manifest.json").read_text(encoding="utf-8"))
targets = [s for s in manifest["sounds"] if s["key"].startswith("Fire_") or s["key"].startswith("Suppressed_")]
assert len(targets) == 8, f"Expected 8 fire/suppressed entries, got {len(targets)}"

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary

tasks = []
for s in targets:
    t = u.AssetImportTask()
    t.filename = s["wav"]
    t.destination_path = FOLDER
    t.destination_name = s["asset_name"]
    t.automated = True
    t.replace_existing = True
    t.replace_existing_settings = True
    t.save = False
    tasks.append(t)
AT.import_asset_tasks(tasks)

results = []
for s in targets:
    ue_path = s["ue_path"]
    sw = u.load_asset(ue_path)
    if not sw:
        raise RuntimeError(f"Failed to load re-imported SoundWave: {ue_path}")
    sw.set_editor_property("looping", False)
    sw.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
    sw.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
    EAL.set_metadata_tag(sw, "M249_MW19_R2", f'pkg={s["package"]}; src={s["source_file"][:160]}')
    if not EAL.save_loaded_asset(sw, False):
        raise RuntimeError(f"Failed saving SoundWave: {ue_path}")
    dur = float(sw.get_editor_property("duration"))
    results.append({
        "ue_path": ue_path,
        "key": s["key"],
        "package": s["package"],
        "duration_s": round(dur, 4),
    })

OUT_JSON.write_text(json.dumps({"imported": results}, indent=2, ensure_ascii=False), encoding="utf-8")
print("M249_FIRE_AUDIO_REIMPORT_OK", json.dumps(results))
