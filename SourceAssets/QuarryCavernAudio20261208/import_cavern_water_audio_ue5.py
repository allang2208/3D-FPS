"""UE 5.8 Headless (-NullRHI) Importer for QuarryCavern T2 4-Mix Random Stalactite Drips
& T4 Aqueduct Waterfall Audio Assets under /Game/ForestPathStudy/VillageRegion/QuarryCavern/Audio/.

Imports:
  - ATT_CAV_T2_StalactiteDrips    (USoundAttenuation: Inner=340cm, Falloff=1850cm, 3D Spatial)
  - ATT_CAV_T4_AqueductWaterfall  (USoundAttenuation: Inner=480cm, Falloff=2350cm, 3D Spatial)
  - CONC_CAV_WaterAmbience        (USoundConcurrency: MaxCount=6, StopFarthestThenPreventNew)
  - S_CAV_T2_StalactiteDrip_{A,B,C,D}  (48kHz/24-bit Mono PCM, bLooping=False for non-repeating random cycle)
  - SC_CAV_T2_StalactiteDrips_RandomMix (USoundCue: Looping -> Modulator(Pitch 0.94..1.06, Vol 0.92..1.08) -> Random(4 without replacement))
  - S_CAV_T4_AqueductWaterfall    (48kHz/24-bit Mono PCM from user-selected T4_Waterfall_B_HiddenCavernCascade, bLooping=True)
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import unreal as ue

MASTERS_DIR = Path(r"D:/FPS3D/FPSGAME/SourceAssets/QuarryCavernAudio20261208/FinalMasters")
DST_AUDIO   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Audio"
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/QuarryCavern/Audio20261208/cavern_water_audio_import_receipt.json")

LIB   = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require_asset(pkg_dir: str, name: str, cls, factory):
    full = f"{pkg_dir}/{name}"
    if LIB.does_asset_exist(full):
        asset = ue.load_asset(full)
    else:
        asset = TOOLS.create_asset(name, pkg_dir, cls, factory)
    if not isinstance(asset, cls):
        raise RuntimeError(f"Failed creating/loading {cls.__name__} at {full}")
    return asset


def build_attenuation(name: str, inner_cm: float, falloff_cm: float):
    att = require_asset(DST_AUDIO, name, ue.SoundAttenuation, ue.SoundAttenuationFactory())
    s = att.get_editor_property("attenuation")
    s.set_editor_property("attenuate", True)
    s.set_editor_property("spatialize", True)
    s.set_editor_property("attenuation_shape_extents", ue.Vector(inner_cm, 0.0, 0.0))
    s.set_editor_property("falloff_distance", falloff_cm)
    try:
        s.set_editor_property("distance_algorithm", ue.AttenuationDistanceModel.NATURAL_SOUND)
    except Exception:
        pass
    att.set_editor_property("attenuation", s)
    LIB.save_loaded_asset(att, False)
    print(f"[ATT-OK] {att.get_path_name()} | inner={inner_cm} falloff={falloff_cm}", flush=True)
    return att


def build_concurrency(name: str, max_count: int = 6):
    con = require_asset(DST_AUDIO, name, ue.SoundConcurrency, ue.SoundConcurrencyFactory())
    s = con.get_editor_property("concurrency")
    s.set_editor_property("max_count", max_count)
    s.set_editor_property("limit_to_owner", False)
    rule = getattr(ue.MaxConcurrentResolutionRule, "STOP_FARTHEST_THEN_PREVENT_NEW", ue.MaxConcurrentResolutionRule.STOP_OLDEST)
    s.set_editor_property("resolution_rule", rule)
    con.set_editor_property("concurrency", s)
    LIB.save_loaded_asset(con, False)
    print(f"[CONC-OK] {con.get_path_name()} | max={max_count}", flush=True)
    return con


def import_wave(wav_path: Path, asset_name: str, looping: bool, volume: float, att, con, prov: str):
    full = f"{DST_AUDIO}/{asset_name}"
    if LIB.does_asset_exist(full):
        LIB.delete_asset(full)
    task = ue.AssetImportTask()
    task.filename = str(wav_path)
    task.destination_path = DST_AUDIO
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {wav_path}")
    wave = ue.load_asset(task.imported_object_paths[0])
    wave.set_editor_property("looping", looping)
    wave.set_editor_property("volume", float(volume))
    wave.set_editor_property("compression_quality", 90)
    wave.set_editor_property("loading_behavior", ue.SoundWaveLoadingBehavior.RETAIN_ON_LOAD)
    wave.set_editor_property("attenuation_settings", att)
    wave.set_editor_property("override_concurrency", False)
    wave.set_editor_property("concurrency_set", {con})
    sha = sha256_file(wav_path)
    LIB.set_metadata_tag(wave, "FPSGAME_AudioPipeline", "QuarryCavernWaterAudio20261208")
    LIB.set_metadata_tag(wave, "FPSGAME_MasterSha256", sha)
    LIB.set_metadata_tag(wave, "FPSGAME_AudioProvenance", prov)
    LIB.save_loaded_asset(wave, False)
    dur = float(wave.get_editor_property("duration"))
    print(f"[WAVE-OK] {asset_name:30s} | dur={dur:5.2f}s | loop={looping} | vol={volume}", flush=True)
    return wave, {"asset_path": wave.get_path_name(), "wav_path": str(wav_path), "wav_sha256": sha, "duration_sec": round(dur, 3), "looping": looping, "volume": volume}


def build_t2_random_mix_cue(waves: list, att, con):
    cue_name = "SC_CAV_T2_StalactiteDrips_RandomMix"
    full = f"{DST_AUDIO}/{cue_name}"
    if LIB.does_asset_exist(full):
        LIB.delete_asset(full)
    cue = TOOLS.create_asset(cue_name, DST_AUDIO, ue.SoundCue, ue.SoundCueFactoryNew())
    if not isinstance(cue, ue.SoundCue):
        raise RuntimeError(f"Failed creating SoundCue {full}")

    # Build native UE5 SoundCue graph: Looping -> Modulator -> Random(4 non-repeating) -> 4x WavePlayer
    n_loop = ue.new_object(ue.SoundNodeLooping, outer=cue)
    n_loop.set_editor_property("loop_indefinitely", True)

    n_mod = ue.new_object(ue.SoundNodeModulator, outer=cue)
    n_mod.set_editor_property("pitch_min", 0.94)
    n_mod.set_editor_property("pitch_max", 1.06)
    n_mod.set_editor_property("volume_min", 0.90)
    n_mod.set_editor_property("volume_max", 1.08)

    n_rand = ue.new_object(ue.SoundNodeRandom, outer=cue)
    n_rand.set_editor_property("randomize_without_replacement", True)

    players = []
    weights = []
    for w in waves:
        wp = ue.new_object(ue.SoundNodeWavePlayer, outer=cue)
        wp.set_editor_property("sound_wave_asset_ptr", w)
        wp.set_editor_property("looping", False)
        players.append(wp)
        weights.append(1.0)

    n_rand.set_editor_property("child_nodes", players)
    n_rand.set_editor_property("weights", weights)
    n_mod.set_editor_property("child_nodes", [n_rand])
    n_loop.set_editor_property("child_nodes", [n_mod])

    cue.set_editor_property("first_node", n_loop)
    cue.set_editor_property("volume_multiplier", 1.0)
    cue.set_editor_property("attenuation_settings", att)
    cue.set_editor_property("override_concurrency", False)
    cue.set_editor_property("concurrency_set", {con})
    # Populate all_nodes if accessible so Editor SoundCue graph displays cleanly
    try:
        cue.set_editor_property("all_nodes", [n_loop, n_mod, n_rand] + players)
    except Exception:
        pass
    try:
        cue.link_graph_nodes_from_sound_nodes()
    except Exception:
        pass
    LIB.save_loaded_asset(cue, False)
    print(f"[SOUNDCUE-OK] {cue.get_path_name()} | children={len(players)} | randomize_without_replacement=True", flush=True)
    return cue


def main():
    LIB.make_directory(DST_AUDIO)
    att_t2 = build_attenuation("ATT_CAV_T2_StalactiteDrips", 340.0, 1850.0)
    att_t4 = build_attenuation("ATT_CAV_T4_AqueductWaterfall", 480.0, 2350.0)
    con    = build_concurrency("CONC_CAV_WaterAmbience", max_count=6)

    records = []
    t2_waves = []
    for suf, prov in (
        ("A", "CC0-1.0 Freesound 177958 Sclolex (HQ preview)"),
        ("B", "CC0-1.0 Freesound 876690 barryshamir (HQ preview)"),
        ("C", "CC0-1.0 Freesound 177031 iampagan + 162116 editor_adp (HQ preview)"),
        ("D", "CC0-1.0 Freesound 607071 radioscoopfi + 580931 AKkingStudio + 676173 Nox_Sound (HQ preview)"),
    ):
        nm = f"S_CAV_T2_StalactiteDrip_{suf}"
        w, rec = import_wave(MASTERS_DIR / f"{nm}.wav", nm, looping=False, volume=1.35, att=att_t2, con=con, prov=prov)
        t2_waves.append(w)
        records.append(rec)

    cue_t2 = build_t2_random_mix_cue(t2_waves, att_t2, con)

    wf_w, wf_rec = import_wave(
        MASTERS_DIR / "S_CAV_T4_AqueductWaterfall.wav",
        "S_CAV_T4_AqueductWaterfall",
        looping=True, volume=1.25, att=att_t4, con=con,
        prov="CC0-1.0 Freesound 632107 BassmanJourney Hidden waterfall (HQ preview, cavern EQ + early reflections)",
    )
    records.append(wf_rec)

    receipt = {
        "batch": "QuarryCavernAudio20261208",
        "imported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "attenuations": {"t2_drips": att_t2.get_path_name(), "t4_waterfall": att_t4.get_path_name()},
        "concurrency": con.get_path_name(),
        "t2_random_mix_cue": cue_t2.get_path_name(),
        "t4_waterfall_wave": wf_w.get_path_name(),
        "sounds": records,
        "user_auditioned": True,
        "gameplay_tested": False,
    }
    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("CAVERN_WATER_AUDIO_IMPORT_OK", flush=True)


if __name__ == "__main__":
    main()
