"""Extract and master ALL authentic COD MW19 SP-R 208 (Workshop GMA 3258297368)
48 kHz / 16-bit Stereo PCM WAV suppressed gunfire + mechanical Foley, bolt/light-bolt,
5-rd & 10-rd standard/empty/fast reloads, inspects, ADS, hybrid sight toggle, bipod,
dryfire, and 3-style melee miss/hit assets for UE 5.8 import into
/Game/Weapons/M24_MW19_20261223/Audio/, and generate Source/FPSGAME/Weapons/M24MW19Assets.h.

Audio policy (user-confirmed 2026-12-23):
  - Factory Unsuppressed Gunfire: KEEP existing project UE M24 fire sound
    (/Game/Weapons/M24/FireAudio20261104/S_M24_Fire) — DO NOT overwrite!
  - Suppressed Gunfire: USE NEW MOD SP-R 208 suppressed fire sound
    (S_M24_MW19_fire_suppressed from weap_romeo700_sup_bang_plr_01.wav).
  - ALL OTHER SOUNDS: 100% NEW MOD SP-R 208 48 kHz 16-bit Stereo PCM FORCE_INLINE cues.
"""
from io import BytesIO
from math import gcd
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import sys
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
import imageio_ffmpeg as ff

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
R2_TOOL = PRJ / 'Tools' / 'M24_MW19_GMod_20261223'
R2_AUDIO_JSON = PRJ / 'Work' / 'M24_MW19_GMod_20261223' / 'Animation' / 'Audio.json'
WORK_OUT = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = WORK_OUT / 'Audio'
FORMAL_OUT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24_MW19_GMod_20261223\Game_R1\Audio')
AUDIO_OUT.mkdir(parents=True, exist_ok=True)
FORMAL_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(R2_TOOL))
import ingest

FF = ff.get_ffmpeg_exe()
SR = 48000
UE_ROOT = '/Game/Weapons/M24_MW19_20261223'

SKIP_UNSUPPRESSED_FIRE = 'sound/weapons/cod2019/spr208/weap_romeo700_fire_bang_plr_01.wav'
MOD_SUPPRESSED_FIRE = 'sound/weapons/cod2019/spr208/weap_romeo700_sup_bang_plr_01.wav'


def decode_48k(raw: bytes):
    sha = hashlib.sha256(raw).hexdigest()
    try:
        y, hz = sf.read(BytesIO(raw), dtype='float32', always_2d=True)
        if hz != SR:
            g = gcd(SR, hz)
            y = resample_poly(y, SR // g, hz // g, axis=0)
    except Exception:
        p = subprocess.run(
            [FF, '-loglevel', 'error', '-i', 'pipe:0', '-f', 'f32le', '-ac', '2', '-ar', str(SR), 'pipe:1'],
            input=raw, capture_output=True, check=True,
        )
        y = np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    return y.astype('float32'), sha


def balance_stereo_rms(y: np.ndarray) -> np.ndarray:
    if y.ndim != 2 or y.shape[1] != 2:
        return y
    rms_l = float(np.sqrt(np.mean(y[:, 0] ** 2)))
    rms_r = float(np.sqrt(np.mean(y[:, 1] ** 2)))
    if rms_l < 1e-6 or rms_r < 1e-6:
        mono = 0.5 * (y[:, 0] + y[:, 1])
        return np.stack([mono, mono], axis=1).astype(np.float32)
    avg = 0.5 * (rms_l + rms_r)
    out = y.copy()
    out[:, 0] *= float(np.clip(avg / rms_l, 0.72, 1.38))
    out[:, 1] *= float(np.clip(avg / rms_r, 0.72, 1.38))
    return out


def make_key(src_path: str) -> str:
    lp = src_path.lower()
    if lp == MOD_SUPPRESSED_FIRE:
        return 'fire_suppressed'
    stem = Path(lp).stem
    for pref in ('wfoly_sn_remeo700_', 'wpfoly_', 'iw8_phys_', 'melee_character_gun_med_steel_plr_', 'melee_'):
        if stem.startswith(pref):
            if pref == 'melee_character_gun_med_steel_plr_':
                return 'melee_hit_' + stem[len(pref):]
            if pref == 'melee_':
                return 'melee_' + stem[len(pref):]
            stem = stem[len(pref):]
            break
    return re.sub(r'[^a-z0-9_]+', '_', stem).strip('_')


def mastering_params(key: str):
    if key == 'fire_suppressed':
        return (0.94, 3.0)
    if key.startswith('melee_hit_'):
        return (0.88, 3.0)
    if key.startswith('melee_swing_'):
        return (0.82, 3.0)
    if 'bolt' in key or 'rechamber' in key or 'hammer' in key:
        return (0.86, 4.5)
    if 'magin' in key or 'magout' in key or 'maghit' in key:
        return (0.84, 4.5)
    if 'hybrid' in key or 'switch' in key:
        return (0.80, 4.0)
    if 'ads_' in key or 'drop' in key or 'raise' in key or 'end' in key or 'up' in key or 'rotate' in key or 'grab' in key:
        return (0.76, 5.5)
    return (0.78, 5.0)


def main():
    _, ent_main, base_main = ingest.gma_index(ingest.GMA_MAIN)
    _, ent_sh, base_sh = ingest.gma_index(ingest.GMA_SHARED)
    r2_audio_list = json.loads(R2_AUDIO_JSON.read_text(encoding='utf8'))
    r2_by_name = {row['name']: row['events'] for row in r2_audio_list}

    # Collect all unique MOD audio sources (excluding unsuppressed fire!)
    src_to_spec = {}
    used_keys = set()
    for row in r2_audio_list:
        for ev in row['events']:
            pkg = ev['package']
            fp = ev['source'].lower()
            if pkg == 'PROJECT' or fp == SKIP_UNSUPPRESSED_FIRE:
                continue
            if fp not in src_to_spec:
                k = make_key(fp)
                assert k not in used_keys, f'Key collision: {k} for {fp}'
                used_keys.add(k)
                src_to_spec[fp] = (k, pkg)

    manifest = {
        'sample_rate': SR,
        'channels': 2,
        'subtype': 'PCM_16',
        'gunfire_policy': 'KEEP_PROJECT_M24_FIRE (/Game/Weapons/M24/FireAudio20261104/S_M24_Fire); USE_MOD_SUPPRESSED (S_M24_MW19_fire_suppressed)',
        'source_gma_main': str(ingest.GMA_MAIN),
        'source_gma_shared': str(ingest.GMA_SHARED),
        'suppressed_fire_sound': None,
        'foley_sounds': [],
    }

    for fp in sorted(src_to_spec.keys()):
        key, pkg = src_to_spec[fp]
        raw = ingest.read_member(
            ingest.GMA_MAIN if pkg == 'main' else ingest.GMA_SHARED,
            ent_main if pkg == 'main' else ent_sh,
            base_main if pkg == 'main' else base_sh,
            fp,
        )
        y, sha = decode_48k(raw)
        y = balance_stereo_rms(y)
        fade = min(192, len(y))
        if fade > 1:
            y = y.copy()
            y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        ptgt, max_g = mastering_params(key)
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(max_g, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_M24_MW19_{key}'
        work_wav = AUDIO_OUT / f'{asset_name}.wav'
        formal_wav = FORMAL_OUT / f'{asset_name}.wav'
        sf.write(str(work_wav), y, SR, subtype='PCM_16')
        shutil.copy2(work_wav, formal_wav)
        rec = dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'{UE_ROOT}/Audio/{asset_name}',
            wav=str(work_wav),
            formal_wav=str(formal_wav),
            package=pkg,
            source_file=fp,
            source_sha256=sha,
            wav_sha256=hashlib.sha256(work_wav.read_bytes()).hexdigest(),
            duration=round(len(y) / float(SR), 4),
            peak=round(float(np.abs(y).max()), 4),
        )
        if key == 'fire_suppressed':
            manifest['suppressed_fire_sound'] = rec
        else:
            manifest['foley_sounds'].append(rec)

    manifest['qa_summary'] = dict(
        suppressed_count=1 if manifest['suppressed_fire_sound'] else 0,
        foley_count=len(manifest['foley_sounds']),
        total_sounds=(1 if manifest['suppressed_fire_sound'] else 0) + len(manifest['foley_sounds']),
    )
    mtxt = json.dumps(manifest, indent=2, ensure_ascii=False)
    (WORK_OUT / 'audio_manifest.json').write_text(mtxt, encoding='utf8')
    (FORMAL_OUT / 'audio_manifest.json').write_text(mtxt, encoding='utf8')

    # Build authoritative CueEntries directly from approved R2 Audio.json
    # Exclude gunfire bangs (handled by LongGunAudio fire bank) and floor mag-drop Foley (handled by WeaponMagazineDrop physics!)
    role_events = {}
    for role in (
        'draw_first', 'draw', 'holster', 'ads_in', 'ads_out', 'dryfire',
        'cycle', 'cycle_light', 'fire', 'fire_ads', 'fire_light', 'fire_ads_light', 'fire_last',
        'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
        'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
        'inspect', 'inspect_xmag', 'hybrid_on', 'hybrid_off', 'bipod_in', 'bipod_out',
    ):
        evs = []
        for ev in r2_by_name.get(role, []):
            fp = ev['source'].lower()
            if ev['package'] == 'PROJECT' or fp in (SKIP_UNSUPPRESSED_FIRE, MOD_SUPPRESSED_FIRE):
                continue
            k = src_to_spec[fp][0]
            if 'mag_drop_' in k:
                continue  # WeaponMagazineDrop emits real-world floor bounce audio
            # For fire_*, omit hammer at t=0 so it doesn't compete with the gunshot transient; keep disconnector + rechamber bolt cues!
            if role.startswith('fire') and k == 'hammer_plr_01':
                continue
            evs.append((float(ev['time']), k, float(ev['gain'])))
        role_events[role] = evs

    # 3-style quick melee miss & hit cues
    role_events['melee_miss_01'] = [(0.060000, 'melee_swing_01', 0.900), (0.750000, 'raise', 0.620)]
    role_events['melee_miss_02'] = [(0.060000, 'melee_swing_02', 0.900), (0.750000, 'raise', 0.620)]
    role_events['melee_hit_01']  = [(0.060000, 'melee_swing_01', 0.840), (0.233000, 'melee_hit_01', 0.980), (0.860000, 'raise', 0.620)]
    role_events['melee_hit_02']  = [(0.060000, 'melee_swing_02', 0.840), (0.267000, 'melee_hit_02', 0.980), (0.860000, 'raise', 0.620)]
    role_events['melee_hit_03']  = [(0.060000, 'melee_swing_03', 0.840), (0.300000, 'melee_hit_03', 0.980), (0.860000, 'raise', 0.620)]

    all_keys = sorted(used_keys)
    all_clips = [
        'draw_first', 'draw', 'holster',
        'idle', 'ads_in', 'aim_idle', 'ads_out',
        'fire', 'fire_ads', 'fire_light', 'fire_ads_light', 'fire_last', 'dryfire',
        'cycle', 'cycle_light',
        'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
        'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
        'inspect', 'inspect_xmag',
        'hybrid_on', 'hybrid_off', 'bipod_in', 'bipod_out',
        'walk_loop', 'jog_loop', 'jog_out',
        'jump', 'freefall_loop', 'jump_land',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'melee_miss_01', 'melee_hit_01', 'melee_miss_02', 'melee_hit_02', 'melee_hit_03',
        'melee_modstock_miss_01', 'melee_modstock_hit_01',
        'melee_modstock_miss_02', 'melee_modstock_hit_02',
    ]

    lines = [
        '// Generated by Tools/M24_MW19_Game_20261223/extract_audio.py from approved M24_MW19_GMod_20261223 R2b.',
        '// Unsuppressed gunfire keeps existing project /Game/Weapons/M24/FireAudio20261104/S_M24_Fire;',
        '// suppressed gunfire and all bolt/reload/inspect/ADS/hybrid/bipod/dryfire/melee cues use new COD MW19 SP-R 208 audio.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace M24MW19Assets',
        '{',
        f'    inline constexpr const TCHAR* Root = TEXT("{UE_ROOT}");',
        f'    inline constexpr const TCHAR* SuppressedFireSoundPath = TEXT("{UE_ROOT}/Audio/S_M24_MW19_fire_suppressed");',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        return Definition == TEXT("ue_m24");',
        '    }',
        '',
        '    inline FString AnimationPath(const TCHAR* ClipName)',
        '    {',
        '        return FString::Printf(TEXT("%s/Animations/A_M24_MW19_%s.A_M24_MW19_%s"), Root, ClipName, ClipName);',
        '    }',
        '',
        '    inline FString SoundPath(const TCHAR* Key)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_M24_MW19_%s.S_M24_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    // Single-source 60 Hz bolt-action fire & cycle timings (verified against R2b Poses/*.npz):',
        '    inline constexpr float FireDuration            = 106.f / 60.f;  // 1.766667s (fire)',
        '    inline constexpr float FireAdsDuration         = 104.f / 60.f;  // 1.733333s (fire_ads)',
        '    inline constexpr float FireLightDuration       =  96.f / 60.f;  // 1.600000s (fire_light - Carbon Light Bolt)',
        '    inline constexpr float FireAdsLightDuration    =  94.f / 60.f;  // 1.566667s (fire_ads_light)',
        '    inline constexpr float FireLastDuration        =  56.f / 60.f;  // 0.933333s (fire_last - no bolt cycle)',
        '    inline constexpr float FireBoltLift            =  31.f / 60.f;  // 0.516667s',
        '    inline constexpr float FireBoltPull            =  39.f / 60.f;  // 0.650000s',
        '    inline constexpr float FireBoltEject           =  40.f / 60.f;  // 0.666667s',
        '    inline constexpr float FireBoltPush            =  51.f / 60.f;  // 0.850000s',
        '    inline constexpr float FireBoltClosed          =  66.f / 60.f;  // 1.100000s',
        '    inline constexpr float FireLightBoltLift       =  29.f / 60.f;  // 0.483333s',
        '    inline constexpr float FireLightBoltPull       =  35.f / 60.f;  // 0.583333s',
        '    inline constexpr float FireLightBoltEject      =  36.f / 60.f;  // 0.600000s',
        '    inline constexpr float FireLightBoltPush       =  47.f / 60.f;  // 0.783333s',
        '    inline constexpr float FireLightBoltClosed     =  58.f / 60.f;  // 0.966667s',
        '    inline constexpr float CycleBoltEject          =  24.f / 60.f;  // 0.400000s (standalone cycle)',
        '    inline constexpr float CycleBoltClosed         =  50.f / 60.f;  // 0.833333s',
        '    inline constexpr float CycleLightBoltEject     =  20.f / 60.f;  // 0.333333s (standalone cycle_light)',
        '    inline constexpr float CycleLightBoltClosed    =  42.f / 60.f;  // 0.700000s',
        '    inline constexpr float DrawFirstBoltClosed     =  34.f / 60.f;  // 0.566667s',
        '',
        '    // Single-source 60 Hz reload stage timings (shared by 1P, 3P, WeaponReloadStages, Dedicated Server):',
        '    //   Standard 5-rd  (reload 178f=2.967s / reload_empty 236f=3.933s)',
        '    //   Fast 5-rd      (reload_fast 126f=2.100s / reload_fast_empty 180f=3.000s, dual-mag overlap f22..f42)',
        '    //   Standard 10-rd (reload_xmag 188f=3.133s / reload_xmag_empty 244f=4.067s)',
        '    //   Fast 10-rd     (reload_xmag_fast 136f=2.267s / reload_xmag_fast_empty 194f=3.233s, dual-mag overlap f22..f44)',
        '    inline constexpr float ReloadInsert            = 122.f / 60.f;  // 2.033333s',
        '    inline constexpr float ReloadEmptyInsert       = 148.f / 60.f;  // 2.466667s',
        '    inline constexpr float ReloadEmptyCycleBegin   = 178.f / 60.f;  // 2.966667s (bolt-close resume)',
        '    inline constexpr float ReloadEmptyReady        = 204.f / 60.f;  // 3.400000s (bolt locked)',
        '    inline constexpr float ReloadEmptyOpenEject    =  38.f / 60.f;  // 0.633333s (initial open-bolt eject)',
        '    inline constexpr float ReloadEmptyMagDrop      =  86.f / 60.f;  // 1.433333s (free-drop spent mag)',
        '',
        '    inline constexpr float ReloadFastInsert        =  82.f / 60.f;  // 1.366667s',
        '    inline constexpr float ReloadFastEmptyInsert   =  82.f / 60.f;  // 1.366667s',
        '    inline constexpr float ReloadFastEmptyCycle    = 113.f / 60.f;  // 1.883333s',
        '    inline constexpr float ReloadFastEmptyReady    = 144.f / 60.f;  // 2.400000s',
        '    inline constexpr float ReloadFastEmptyEject    = 130.f / 60.f;  // 2.166667s',
        '    inline constexpr float ReloadFastMagDrop       =  41.f / 60.f;  // 0.683333s (speed-drop old mag)',
        '    inline constexpr float FastDualMagAppear       =  22.f / 60.f;  // 0.366667s (KnockoutDrum on interaction)',
        '    inline constexpr float FastDualMagHandoff      =  42.f / 60.f;  // 0.700000s (0.000mm handoff to WPN_Magazine)',
        '',
        '    inline constexpr float ReloadXMagInsert        = 132.f / 60.f;  // 2.200000s',
        '    inline constexpr float ReloadXMagEmptyInsert   = 158.f / 60.f;  // 2.633333s',
        '    inline constexpr float ReloadXMagEmptyCycle    = 188.f / 60.f;  // 3.133333s',
        '    inline constexpr float ReloadXMagEmptyReady    = 214.f / 60.f;  // 3.566667s',
        '    inline constexpr float ReloadXMagEmptyMagDrop  =  86.f / 60.f;  // 1.433333s',
        '',
        '    inline constexpr float ReloadXMagFastInsert    =  90.f / 60.f;  // 1.500000s',
        '    inline constexpr float ReloadXMagFastEmptyIns  =  90.f / 60.f;  // 1.500000s',
        '    inline constexpr float ReloadXMagFastEmptyCyc  = 125.f / 60.f;  // 2.083333s',
        '    inline constexpr float ReloadXMagFastEmptyRdy  = 156.f / 60.f;  // 2.600000s',
        '    inline constexpr float ReloadXMagFastEmptyEj   = 140.f / 60.f;  // 2.333333s',
        '    inline constexpr float ReloadXMagFastMagDrop   =  43.f / 60.f;  // 0.716667s',
        '    inline constexpr float FastXMagDualHandoff     =  44.f / 60.f;  // 0.733333s',
        '',
        '    inline float BoltClosedTime(bool bExtMag, bool bFastReload)',
        '    {',
        '        if (bExtMag) return bFastReload ? ReloadXMagFastEmptyRdy : ReloadXMagEmptyReady;',
        '        return bFastReload ? ReloadFastEmptyReady : ReloadEmptyReady;',
        '    }',
        '',
        '    struct FCueEntry { float Seconds; const TCHAR* Key; float Gain; };',
        '',
        '    inline TArray<FCueEntry> CueEntries(const FString& Role)',
        '    {',
    ]
    for role, evs in role_events.items():
        items = ', '.join(f'{{{t:.6f}f, TEXT("{k}"), {g:.3f}f}}' for t, k, g in evs)
        lines.append(f'        if (Role == TEXT("{role}")) return {{{items}}};')
    lines += [
        '        return {};',
        '    }',
        '',
        '    inline TArray<const TCHAR*> AllPreloadSoundKeys()',
        '    {',
        '        return {',
    ]
    for i in range(0, len(all_keys), 4):
        chunk = ', '.join(f'TEXT("{k}")' for k in all_keys[i:i + 4])
        lines.append(f'            {chunk},')
    lines += [
        '        };',
        '    }',
        '',
        '    inline TArray<const TCHAR*> AllClipNames()',
        '    {',
        '        return {',
    ]
    for i in range(0, len(all_clips), 5):
        chunk = ', '.join(f'TEXT("{c}")' for c in all_clips[i:i + 5])
        lines.append(f'            {chunk},')
    lines += [
        '        };',
        '    }',
        '}',
        '',
    ]
    hdr = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'M24MW19Assets.h'
    hdr.write_text('\n'.join(lines), encoding='utf8')
    print(f'M24_AUDIO_OK suppressed=1 foley={len(manifest["foley_sounds"])} total={manifest["qa_summary"]["total_sounds"]} (fire=KEEP_PROJECT_S_M24_Fire) -> {FORMAL_OUT}', flush=True)
    print(f'WROTE_HEADER {hdr}', flush=True)


if __name__ == '__main__':
    main()
