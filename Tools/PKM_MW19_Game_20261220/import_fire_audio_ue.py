"""Headless UE 5.8 importer for the 8 MW19 PKM firing SoundWaves
(S_PKM_MW19_Fire_01..04 and S_PKM_MW19_Suppressed_01..04) into /Game/Weapons/PKM_MW19_R2/Audio/.

100% non-destructive: leaves legacy /Game/Weapons/PKMLowpoly20260922/Audio/S_PKM_Fire.uasset
and all existing PKM_MW19_R2 mechanical Foley / AnimSequence assets untouched.
"""
from datetime import datetime
from pathlib import Path
import json
import unreal as u

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_MANIFEST = PRJ / 'Work' / TOOL_DIR.name / 'FireAudio' / 'fire_audio_manifest.json'
FORMAL_MANIFEST = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKM_MW19_GMod_20261220\Game_R1\FireAudio_MW19\fire_audio_manifest.json')
RECEIPT_OUT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKM_MW19_GMod_20261220\Game_R1\ue_fire_audio_receipt.json')

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
DEST_FOLDER = '/Game/Weapons/PKM_MW19_R2/Audio'


def main():
    manifest_path = WORK_MANIFEST if WORK_MANIFEST.exists() else FORMAL_MANIFEST
    manifest = json.loads(manifest_path.read_text(encoding='utf8'))
    sounds = manifest['sounds']
    assert len(sounds) == 8, f'Expected 8 fire audio entries, got {len(sounds)}'

    tasks = []
    for s in sounds:
        wav_path = s['wav'] if Path(s['wav']).exists() else s['formal_wav']
        assert Path(wav_path).exists(), f'Missing WAV: {wav_path}'
        t = u.AssetImportTask()
        t.filename = wav_path
        t.destination_path = DEST_FOLDER
        t.destination_name = s['asset_name']
        t.automated = True
        t.replace_existing = True
        t.replace_existing_settings = True
        t.save = False
        tasks.append(t)

    AT.import_asset_tasks(tasks)

    results = []
    for s in sounds:
        ue_path = s['ue_path']
        sw = u.load_asset(ue_path)
        if not sw:
            raise RuntimeError(f'SoundWave failed to import: {ue_path}')
        sw.set_editor_property('looping', False)
        sw.set_editor_property('loading_behavior', u.SoundWaveLoadingBehavior.FORCE_INLINE)
        sw.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
        EAL.set_metadata_tag(
            sw,
            'PKM_MW19_R2',
            f'kind={s["kind"]}; variant={s["variant"]}; sha={s["wav_sha256"][:12]}; src={s["source_stack"]}',
        )
        if not EAL.save_loaded_asset(sw, False):
            raise RuntimeError(f'Failed to save SoundWave: {ue_path}')

        # Post-save readback verification
        sw2 = u.load_asset(ue_path)
        if not sw2:
            raise RuntimeError(f'Post-save readback failed: {ue_path}')
        dur = float(sw2.get_editor_property('duration'))
        ch = int(sw2.get_editor_property('num_channels'))
        sr = int(sw2.get_editor_property('sample_rate'))
        lb = str(sw2.get_editor_property('loading_behavior'))
        comp = str(sw2.get_sound_asset_compression_type())
        if dur < 0.25 or ch != 2 or sr != 48000:
            raise RuntimeError(f'Readback mismatch for {ue_path}: dur={dur}, ch={ch}, sr={sr}')
        row = dict(
            ue_path=ue_path,
            duration=round(dur, 4),
            num_channels=ch,
            sample_rate=sr,
            loading_behavior=lb,
            compression=comp,
        )
        results.append(row)
        print(f'VERIFIED {ue_path}: dur={dur:.4f}s ch={ch} sr={sr} {lb} {comp}', flush=True)

    # Confirm legacy rollback asset still exists untouched
    legacy_path = '/Game/Weapons/PKMLowpoly20260922/Audio/S_PKM_Fire'
    legacy_preserved = bool(EAL.does_asset_exist(legacy_path))
    assert legacy_preserved, f'Legacy rollback asset unexpectedly missing: {legacy_path}'

    receipt = dict(
        timestamp=datetime.now().isoformat(timespec='seconds'),
        dest_folder=DEST_FOLDER,
        legacy_rollback_preserved=legacy_preserved,
        legacy_rollback_path=legacy_path,
        qa_summary=manifest.get('qa_summary', {}),
        assets=results,
    )
    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding='utf8')
    print(f'PKM_UE_FIRE_AUDIO_IMPORT_OK count={len(results)} legacy_preserved={legacy_preserved}', flush=True)


if __name__ == '__main__':
    main()
