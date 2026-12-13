"""Headless UE 5.8 import for A762 V2 Suppressed Fire SoundWaves (S_A762_Suppressed_01..04).

Replaces /Game/Weapons/RifleSuppressedAudio20261015/A762/S_A762_Suppressed_01..04 in place,
preserving exact Volume, Pitch, SoundClass, Attenuation, and Concurrency contracts from
S_AKM_Fire / previous S_A762_Suppressed assets, with FORCE_INLINE + PCM for zero trigger latency.
"""
from pathlib import Path
import hashlib
import json
import unreal as u

PROJECT = Path(r"D:\FPS3D\FPSGAME")
SRC_ROOT = PROJECT / "SourceAssets/A762SuppressedAudio20261209"
PROV_PATH = SRC_ROOT / "provenance.json"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\A762SuppressedAudio20261209\import_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()

recipe = json.loads(PROV_PATH.read_text(encoding="utf-8"))
if Path(u.Paths.project_dir()).resolve() != PROJECT.resolve():
    raise RuntimeError(f"Wrong project: {u.Paths.project_dir()}")

report = {
    "revision": recipe["revision"],
    "saved": [],
    "verified": [],
    "complete": False,
}

for entry in recipe["outputs"]:
    ref = u.load_asset(entry["normal_asset"])
    if not ref:
        raise RuntimeError(f"Missing normal reference SoundWave: {entry['normal_asset']}")

    target = entry["asset"]
    old = u.load_asset(target) if E.does_asset_exist(target) else None
    # Capture reference settings from S_AKM_Fire + preserve any attenuation/concurrency on existing asset
    settings = {
        "volume": ref.get_editor_property("volume"),
        "pitch": ref.get_editor_property("pitch"),
        "sound_class_object": ref.get_editor_property("sound_class_object"),
    }
    old_atten = old.get_editor_property("attenuation_settings") if old else None
    old_conc = old.get_editor_property("concurrency_set") if old else None

    src_wav = Path(entry["file"])
    if not src_wav.exists():
        raise FileNotFoundError(f"Missing mastered WAV: {src_wav}")
    if hashlib.sha256(src_wav.read_bytes()).hexdigest() != entry["sha256"]:
        raise RuntimeError(f"Mastered WAV SHA mismatch: {src_wav}")

    dest_path, dest_name = target.rsplit("/", 1)
    task = u.AssetImportTask()
    task.filename = str(src_wav)
    task.destination_path = dest_path
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = old is not None
    task.save = False
    task.factory = u.SoundFactory()
    AT.import_asset_tasks([task])

    sw = u.load_asset(target)
    if not task.imported_object_paths or not isinstance(sw, u.SoundWave):
        raise RuntimeError(f"SoundWave import failed: {target}")

    for k, v in settings.items():
        sw.set_editor_property(k, v)
    if old_atten is not None:
        sw.set_editor_property("attenuation_settings", old_atten)
    if old_conc:
        sw.set_editor_property("concurrency_set", old_conc)
    sw.set_editor_property("looping", False)
    sw.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
    sw.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)

    E.set_metadata_tag(sw, "Rifle.SuppressedRevision", recipe["revision"])
    E.set_metadata_tag(sw, "Rifle.SuppressedRecipe", str(PROV_PATH))
    E.set_metadata_tag(sw, "AudioSourceAttribution", "User-provided suppressed rifle burst clip (single-shot extracted & mastered for A762)")

    sw.modify()
    if not E.save_loaded_asset(sw, False):
        raise RuntimeError(f"Failed to save SoundWave: {target}")

    # Post-save readback verification
    dur = float(sw.get_editor_property("duration"))
    vol = float(sw.get_editor_property("volume"))
    pit = float(sw.get_editor_property("pitch"))
    lb = str(sw.get_editor_property("loading_behavior"))
    sc = sw.get_editor_property("sound_class_object")
    sc_name = sc.get_path_name() if sc else None
    item_rec = {
        "asset": sw.get_path_name(),
        "source": str(src_wav),
        "source_sha256": entry["sha256"],
        "duration_s": round(dur, 4),
        "volume": vol,
        "pitch": pit,
        "sound_class": sc_name,
        "loading_behavior": lb,
        "compression": "PCM",
        "looping": bool(sw.get_editor_property("looping")),
    }
    report["saved"].append(item_rec)
    report["verified"].append(dur > 0.30 and dur < 0.38 and not item_rec["looping"])
    u.log_warning(f"A762_SUP_IMPORTED: {sw.get_path_name()} dur={dur:.3f}s vol={vol} pit={pit} lb={lb} sc={sc_name}")

report["complete"] = all(report["verified"]) and len(report["saved"]) == 4
RECEIPT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log_warning(f"A762_SUP_IMPORT_COMPLETE={report['complete']} count={len(report['saved'])}")
if not report["complete"]:
    raise RuntimeError("A762 suppressed audio verification failed!")
