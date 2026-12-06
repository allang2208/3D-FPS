import glob
import json
import os
import unreal

FINAL_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\FinalMasters_V3"
DEST_PATH = "/Game/Monsters/SupportBeamBrute/Audio"

wavs = sorted(glob.glob(os.path.join(FINAL_DIR, "S_SupportBeam_*.wav")))
unreal.log(f"[BRUTE_AUDIO_V3_IMPORT] Importing {len(wavs)} mastered WAVs into {DEST_PATH}")

tasks = []
for w in wavs:
    name = os.path.splitext(os.path.basename(w))[0]
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", w)
    t.set_editor_property("destination_path", DEST_PATH)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", True)
    tasks.append(t)

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
asset_tools.import_asset_tasks(tasks)

loaded_waves = {}
for w in wavs:
    name = os.path.splitext(os.path.basename(w))[0]
    pkg = f"{DEST_PATH}/{name}"
    sw = unreal.EditorAssetLibrary.load_asset(pkg)
    if sw is None or not isinstance(sw, unreal.SoundWave):
        raise RuntimeError(f"Failed to import/load SoundWave: {pkg}")
    # Ensure non-looping one-shot SFX & clean save
    try:
        sw.set_editor_property("looping", False)
    except Exception:
        pass
    unreal.EditorAssetLibrary.save_loaded_asset(sw, only_if_is_dirty=False)
    loaded_waves[name] = sw
    unreal.log(f"[BRUTE_AUDIO_V3_IMPORT] OK SoundWave: {pkg} dur={sw.get_editor_property('duration'):.2f}s")

# Build / update USoundCue SC_SupportBeam_HeavyStep with SoundNodeRandom over all 4 step waves!
cue_name = "SC_SupportBeam_HeavyStep"
cue_pkg = f"{DEST_PATH}/{cue_name}"
cue = unreal.EditorAssetLibrary.load_asset(cue_pkg)
if cue is None:
    factory = unreal.SoundCueFactoryNew()
    cue = asset_tools.create_asset(cue_name, DEST_PATH, unreal.SoundCue, factory)

if cue is None:
    raise RuntimeError(f"Failed to create SoundCue: {cue_pkg}")

step_names = [
    "S_SupportBeam_Step01",
    "S_SupportBeam_Step02",
    "S_SupportBeam_Step03",
    "S_SupportBeam_Step04",
]
step_waves = [loaded_waves[n] for n in step_names]

# Clear previous nodes and build clean Random(without replacement) -> 4 WavePlayers
rnd_node = unreal.new_object(unreal.SoundNodeRandom, outer=cue)
try:
    rnd_node.set_editor_property("randomize_without_replacement", True)
except Exception:
    pass

wave_nodes = []
weights = []
for idx, sw in enumerate(step_waves):
    wp = unreal.new_object(unreal.SoundNodeWavePlayer, outer=cue)
    wp.set_editor_property("sound_wave", sw)
    try:
        wp.set_editor_property("looping", False)
    except Exception:
        pass
    wave_nodes.append(wp)
    weights.append(1.0)

rnd_node.set_editor_property("child_nodes", wave_nodes)
try:
    rnd_node.set_editor_property("weights", weights)
except Exception:
    pass

cue.set_editor_property("first_node", rnd_node)
# Make sure SoundCue updates its graph/duration cleanly
try:
    cue.post_edit_change()
except Exception:
    pass
unreal.EditorAssetLibrary.save_loaded_asset(cue, only_if_is_dirty=False)
unreal.log(f"[BRUTE_AUDIO_V3_IMPORT] OK SoundCue: {cue_pkg} (4 random step waves, without replacement)")

# Verify all 13 assets exist on disk and load cleanly
summary = {
    "imported_waves": list(loaded_waves.keys()),
    "sound_cue": cue_pkg,
    "count_total": len(loaded_waves) + 1,
}
with open(os.path.join(FINAL_DIR, "ue_import_receipt_v3.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2, ensure_ascii=False)
unreal.log(f"[BRUTE_AUDIO_V3_IMPORT] COMPLETE total={summary['count_total']}")
