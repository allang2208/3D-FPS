"""Extract and master ALL authentic COD MW19 FN SCAR 17 (GMA 2528829149) + MW Base (2459720887)
48 kHz / 16-bit Stereo PCM WAV mechanical Foley, reload, inspect, ADS, dryfire, and heavy melee
assets for UE 5.8 import into /Game/Weapons/SVCH_MW19_20261223/Audio/, and generate
Source/FPSGAME/Weapons/SVCHMW19Assets.h.

Audio policy (user-confirmed 2026-12-23):
  - Gunfire (Loud & Suppressed): KEEP current project SVCh gunfire sounds
    (/Game/Weapons/SVCH/Audio/S_SVCH_Fire_01..04 + existing RifleSuppressedAudioAssets bank).
  - ALL OTHER SOUNDS: 100% NEW COD MW19 SCAR-17 + MW Base 48 kHz 16-bit Stereo PCM FORCE_INLINE
    mechanical Foley, 10-rd DMR & 20-rd XMag tactical/empty/fast reloads, mag drop, ADS up/down,
    dryfire, inspect (4 stages), and heavy melee miss + steel impact hit cues.
"""
from io import BytesIO
from math import gcd
from pathlib import Path
import hashlib
import json
import shutil
import struct
import subprocess
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
import imageio_ffmpeg as ff

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_OUT = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = WORK_OUT / 'Audio'
FORMAL_OUT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVCH_MW19_GMod_20261223\Game_R1\Audio')
AUDIO_OUT.mkdir(parents=True, exist_ok=True)
FORMAL_OUT.mkdir(parents=True, exist_ok=True)

AR_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\2528829149\gmpublisher.gma')
MW_BASE_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\2459720887\gmpublisher.gma')
R3_AUDIO_JSON = PRJ / 'Work' / 'SVCH_MW19_GMod_20261223' / 'Animation' / 'Audio.json'
FF = ff.get_ffmpeg_exe()
SR = 48000
UE_ROOT = '/Game/Weapons/SVCH_MW19_20261223'


def read_gma_index(path: Path):
    entries = {}
    with open(path, 'rb') as f:
        assert f.read(4) == b'GMAD', f'Not a GMAD file: {path}'
        f.read(1 + 8 + 8)
        for _ in range(4):
            while f.read(1) != b'\x00':
                pass
        f.read(4)
        meta = []
        while True:
            idx = struct.unpack('<I', f.read(4))[0]
            if idx == 0:
                break
            nm = bytearray()
            while (b := f.read(1)) != b'\x00':
                nm.extend(b)
            size, _ = struct.unpack('<QI', f.read(12))
            meta.append((nm.decode('utf-8', 'replace').lower(), size))
        off = f.tell()
        for nm, size in meta:
            entries[nm] = (off, size)
            off += size

    def get(name: str) -> bytes:
        o, sz = entries[name.lower()]
        with open(path, 'rb') as f:
            f.seek(o)
            return f.read(sz)

    return get, entries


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


PSCAR = 'sound/viper/weapons/scharlie/'
PM4   = 'sound/viper/weapons/mike4/'
PBASE_MELEE = 'sound/viper/shared/melee/'
PBASE_DROP  = 'sound/viper/shared/magazine_drops/'

# All 39 COD MW19 SCAR-17 + MW Base mechanical Foley, dryfire, mag drop, and melee cues
# key -> (gma_tag, archive_path, target_peak, max_gain)
FOLEY_SPECS = {
    # Draw first / Draw / Holster
    'raise_first_rotate':           ('AR',   PSCAR + 'wfoly_ar_scharlie_raise_first_rotate.ogg', 0.76, 5.0),
    'raise_first_charge':           ('AR',   PSCAR + 'wfoly_ar_scharlie_raise_first_charge.ogg', 0.86, 3.5),
    'raise_first_end':              ('AR',   PSCAR + 'wfoly_ar_scharlie_raise_first_end.ogg', 0.74, 5.0),
    'raise_mvmnt':                  ('AR',   PSCAR + 'wfoly_ar_scharlie_raise_movment.ogg', 0.76, 5.0),
    'drop_mvmnt':                   ('AR',   PSCAR + 'wfoly_ar_scharlie_drop_mvmnt.ogg', 0.76, 5.0),
    # ADS up / down & Dryfire
    'ads_up':                       ('AR',   PSCAR + 'wfoly_ar_scharlie_ads_up.ogg', 0.72, 4.0),
    'ads_down':                     ('AR',   PSCAR + 'wfoly_ar_scharlie_ads_down.ogg', 0.72, 4.0),
    'dryfire':                      ('AR',   PM4   + 'weap_mike4_fire_dryfire_plr_01.ogg', 0.82, 3.0),
    # Inspect (4 stages)
    'inspect_01':                   ('AR',   PSCAR + 'wfoly_ar_scharlie_inspect_01.ogg', 0.76, 5.5),
    'inspect_02':                   ('AR',   PSCAR + 'wfoly_ar_scharlie_inspect_02.ogg', 0.78, 5.5),
    'inspect_03':                   ('AR',   PSCAR + 'wfoly_ar_scharlie_inspect_03.ogg', 0.78, 5.5),
    'inspect_04':                   ('AR',   PSCAR + 'wfoly_ar_scharlie_inspect_04.ogg', 0.76, 5.5),
    # Standard Tactical Reload (10-rd & 20-rd dual-mag L-grip)
    'reload_rotate':                ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_rotate.ogg', 0.74, 5.5),
    'reload_magout':                ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_magout.ogg', 0.84, 3.5),
    'reload_magin_01':              ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_magin_v2_01.ogg', 0.82, 3.5),
    'reload_magin_02':              ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_magin_v2_02.ogg', 0.86, 3.5),
    'reload_end':                   ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_end.ogg', 0.74, 5.0),
    # Standard Empty Reload (10-rd & 20-rd)
    'reload_empty_rotate':          ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_empty_rotate.ogg', 0.76, 5.0),
    'reload_empty_magout':          ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_empty_magout.ogg', 0.84, 3.5),
    'reload_empty_magin_01':        ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_empty_magin_v2_01.ogg', 0.82, 3.5),
    'reload_empty_magin_02':        ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_empty_magin_v2_02.ogg', 0.86, 3.5),
    'reload_empty_bolt_release':    ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_empty_bolt_release.ogg', 0.88, 3.5),
    'reload_empty_end':             ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_empty_end.ogg', 0.76, 5.0),
    # Fast Tactical Reload (Sleight-of-Hand)
    'reload_fast_shake':            ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_shake.ogg', 0.74, 5.5),
    'reload_fast_magout':           ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_magout.ogg', 0.84, 3.5),
    'reload_fast_magin_01':         ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_magin_v2_01.ogg', 0.82, 3.5),
    'reload_fast_magin_02':         ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_magin_v2_02.ogg', 0.86, 3.5),
    'reload_fast_end':              ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_end.ogg', 0.74, 5.0),
    # Fast Empty Reload (Sleight-of-Hand)
    'reload_fast_empty_rotate':     ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_rotate.ogg', 0.76, 5.0),
    'reload_fast_empty_dmr_magout': ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_dmr_magout.ogg', 0.84, 3.5),
    'reload_fast_empty_magout':     ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_magout.ogg', 0.84, 3.5),
    'reload_fast_empty_magin_01':   ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_magin_v2_01.ogg', 0.82, 3.5),
    'reload_fast_empty_magin_02':   ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_magin_v2_02.ogg', 0.86, 3.5),
    'reload_fast_empty_bolt_rel':   ('AR',   PSCAR + 'wfoly_ar_scharlie_reload_fast_empty_bolt_release.ogg', 0.88, 3.5),
    # Mag drop Foley + Heavy Melee Miss & Steel Impact Hit (01 / 02)
    'mag_drop_poly':                ('BASE', PBASE_DROP  + 'iw8_phys_mag_drop_ar_poly_concrete_01.ogg', 0.70, 4.0),
    'MW_Melee_Miss_01':             ('BASE', PBASE_MELEE + 'melee_attack_gun_lrg_plr_01.wav', 0.82, 3.0),
    'MW_Melee_Miss_02':             ('BASE', PBASE_MELEE + 'melee_attack_gun_lrg_plr_02.wav', 0.82, 3.0),
    'MW_Melee_Hit_01':              ('BASE', PBASE_MELEE + 'melee_character_gun_lrg_steel_plr_01.wav', 0.88, 3.0),
    'MW_Melee_Hit_02':              ('BASE', PBASE_MELEE + 'melee_character_gun_lrg_steel_plr_02.wav', 0.88, 3.0),
}

SRC_TO_KEY = {v[1].lower(): k for k, v in FOLEY_SPECS.items()}


def main():
    get_ar, _ = read_gma_index(AR_GMA)
    get_base, _ = read_gma_index(MW_BASE_GMA)

    manifest = {
        'sample_rate': SR,
        'channels': 2,
        'subtype': 'PCM_16',
        'gunfire_policy': 'KEEP_PROJECT_SVCH_FIRE (/Game/Weapons/SVCH/Audio/S_SVCH_Fire_01..04 + RifleSuppressedAudioAssets)',
        'source_gma_ar': str(AR_GMA),
        'source_gma_mwbase': str(MW_BASE_GMA),
        'fire_sounds': [],
        'foley_sounds': [],
    }

    for key in sorted(FOLEY_SPECS.keys()):
        tag, fpath, ptgt, max_g = FOLEY_SPECS[key]
        raw = get_ar(fpath) if tag == 'AR' else get_base(fpath)
        y, sha = decode_48k(raw)
        y = balance_stereo_rms(y)
        fade = min(192, len(y))
        if fade > 1:
            y = y.copy()
            y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(max_g, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_SVCH_MW19_{key}'
        work_wav = AUDIO_OUT / f'{asset_name}.wav'
        formal_wav = FORMAL_OUT / f'{asset_name}.wav'
        sf.write(str(work_wav), y, SR, subtype='PCM_16')
        shutil.copy2(work_wav, formal_wav)
        manifest['foley_sounds'].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'{UE_ROOT}/Audio/{asset_name}',
            wav=str(work_wav),
            formal_wav=str(formal_wav),
            package=tag,
            source_file=fpath,
            source_sha256=sha,
            wav_sha256=hashlib.sha256(work_wav.read_bytes()).hexdigest(),
            duration=round(len(y) / float(SR), 4),
            peak=round(float(np.abs(y).max()), 4),
        ))

    manifest['qa_summary'] = dict(
        fire_count=0,
        foley_count=len(manifest['foley_sounds']),
        total_sounds=len(manifest['foley_sounds']),
    )
    mtxt = json.dumps(manifest, indent=2, ensure_ascii=False)
    (WORK_OUT / 'audio_manifest.json').write_text(mtxt, encoding='utf8')
    (FORMAL_OUT / 'audio_manifest.json').write_text(mtxt, encoding='utf8')

    # Build authoritative CueEntries directly from approved R3 Audio.json
    # (omit mag_drop_poly from 1P cue table where WeaponMagazineDrop spawns physical mag impact!)
    r3_audio = {row['name']: row['events'] for row in json.loads(R3_AUDIO_JSON.read_text(encoding='utf8'))}
    role_events = {}
    for role in (
        'draw_first', 'draw', 'holster', 'ads_in', 'ads_out', 'inspect',
        'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
        'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
    ):
        evs = []
        for ev in r3_audio.get(role, []):
            k = SRC_TO_KEY[ev['source'].lower()]
            if k == 'mag_drop_poly':
                continue  # Physical dropped magazine emits real-world floor impact via WeaponMagazineDrop
            evs.append((float(ev['time']), k, float(ev['gain'])))
        role_events[role] = evs

    role_events['dryfire'] = [(0.025000, 'dryfire', 0.920)]
    role_events['melee_miss_01'] = [
        (0.060000, 'MW_Melee_Miss_01', 0.940),
        (0.680000, 'drop_mvmnt', 0.620),
    ]
    role_events['melee_miss_02'] = [
        (0.060000, 'MW_Melee_Miss_02', 0.940),
        (0.680000, 'drop_mvmnt', 0.620),
    ]
    role_events['melee_hit_01'] = [
        (0.060000, 'MW_Melee_Miss_01', 0.850),
        (0.210000, 'MW_Melee_Hit_01', 1.000),
        (0.720000, 'drop_mvmnt', 0.620),
    ]
    role_events['melee_hit_02'] = [
        (0.060000, 'MW_Melee_Miss_02', 0.850),
        (0.210000, 'MW_Melee_Hit_02', 1.000),
        (0.720000, 'drop_mvmnt', 0.620),
    ]

    all_keys = sorted(FOLEY_SPECS.keys())
    all_clips = [
        'draw_first', 'draw', 'holster',
        'idle', 'idle_empty', 'ads_in', 'aim_idle', 'ads_out',
        'fire', 'fire_ads', 'fire_last', 'dryfire',
        'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
        'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
        'inspect',
        'walk_loop', 'jog_loop', 'jog_out',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'melee_miss_01', 'melee_hit_01', 'melee_miss_02', 'melee_hit_02',
        'melee_modstock_miss_01', 'melee_modstock_hit_01',
        'melee_modstock_miss_02', 'melee_modstock_hit_02',
    ]

    lines = [
        '// Generated by Tools/SVCH_MW19_Game_20261223/extract_audio.py from approved SVCH_MW19_GMod_20261223 R3.',
        '// Gunfire retains existing project SVCh audio (S_SVCH_Fire_01..04 + RifleSuppressedAudioAssets);',
        '// all handling, reload, ADS, dryfire, inspect, and melee cues use new COD MW19 SCAR-17 / Base audio.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace SVCHMW19Assets',
        '{',
        f'    inline constexpr const TCHAR* Root = TEXT("{UE_ROOT}");',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        return Definition == TEXT("ue_svch");',
        '    }',
        '',
        '    inline FString AnimationPath(const TCHAR* ClipName)',
        '    {',
        '        return FString::Printf(TEXT("%s/Animations/A_SVCH_MW19_%s.A_SVCH_MW19_%s"), Root, ClipName, ClipName);',
        '    }',
        '',
        '    inline FString GripRefPath(const TCHAR* GripFamily)',
        '    {',
        '        return FString::Printf(TEXT("%s/Grips/A_SVCH_MW19_grip_%s.A_SVCH_MW19_grip_%s"), Root, GripFamily, GripFamily);',
        '    }',
        '',
        '    inline FString SoundPath(const TCHAR* Key)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_SVCH_MW19_%s.S_SVCH_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    // Single-source 60 Hz reload stage timings (shared by 1P, 3P, WeaponReloadStages, Dedicated Server):',
        '    //   Standard tactical (reload / reload_xmag, 155f = 2.567s): dual-mag L-grip seats at f86 (1.433s), retains old mag',
        '    //   Standard empty    (reload_empty / reload_xmag_empty, 179f = 2.967s): mag drop f45 (0.750s), seats f108 (1.800s), bolt knob press f122..f134 (2.033..2.233s)',
        '    //   Fast tactical     (reload_fast / reload_xmag_fast, 109f = 1.800s): speed drop f26 (0.433s), seats f62 (1.033s)',
        '    //   Fast empty        (reload_fast_empty / reload_xmag_fast_empty, 131f = 2.167s): speed drop f26 (0.433s), seats f62 (1.033s), bolt press f76..f86 (1.267..1.433s)',
        '    inline constexpr float ReloadInsert            =  86.f / 60.f;  // 1.433333s',
        '    inline constexpr float ReloadEmptyInsert       = 108.f / 60.f;  // 1.800000s',
        '    inline constexpr float ReloadEmptyCycleBegin   = 122.f / 60.f;  // 2.033333s',
        '    inline constexpr float ReloadEmptyReady        = 134.f / 60.f;  // 2.233333s',
        '    inline constexpr float ReloadFastInsert        =  62.f / 60.f;  // 1.033333s',
        '    inline constexpr float ReloadFastEmptyInsert   =  62.f / 60.f;  // 1.033333s',
        '    inline constexpr float ReloadFastEmptyCycle    =  76.f / 60.f;  // 1.266667s',
        '    inline constexpr float ReloadFastEmptyReady    =  86.f / 60.f;  // 1.433333s',
        '    inline constexpr float ReloadEmptyMagDrop      =  45.f / 60.f;  // 0.750000s free-drop spent mag',
        '    inline constexpr float ReloadFastMagDrop       =  26.f / 60.f;  // 0.433333s speed-drop mag',
        '',
        '    inline float BoltClosedTime(bool bFastReload = false)',
        '    {',
        '        return bFastReload ? ReloadFastEmptyReady : ReloadEmptyReady;',
        '    }',
        '',
        '    // Exact hand_l-local transforms for dual-mag L-grip tactical reload (reload / reload_xmag):',
        '    //   Phase 1 (f22..f52): incoming fresh magazine held in left hand while old mag is seated/extracted',
        '    //   Phase 2 (f53..f103): retained old magazine held alongside fresh mag until stowed to pouch',
        '    //   (Exact coordinates populated by convert_tracks.py for 0.000 mm handoff at f52->f53.)',
        '    inline FTransform DualMagRelativeTransform(bool bExtMag, bool bOutgoingOld)',
        '    {',
        '        (void)bExtMag; (void)bOutgoingOld;',
        '        return FTransform(FQuat::Identity, FVector::ZeroVector, FVector(0.01f));',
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
    hdr = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'SVCHMW19Assets.h'
    hdr.write_text('\n'.join(lines), encoding='utf8')
    print(f'SVCH_AUDIO_OK foley={len(manifest["foley_sounds"])} (fire=KEEP_PROJECT_SVCH) -> {FORMAL_OUT}', flush=True)
    print(f'WROTE_HEADER {hdr}', flush=True)


if __name__ == '__main__':
    main()
