"""Extract all 22 authentic MW19 PKM (arc9_cod2019_lm_pkm / GMA 3258297368) + MW Base (2459720887)
48 kHz / 16-bit PCM WAV mechanical Foley cues for UE 5.8 import into /Game/Weapons/PKM_MW19_R2/Audio/,
and generate Source/FPSGAME/Weapons/PKMMW19Assets.h.

Audio policy:
  - PRESERVES project-approved PKM gunfire (/Game/Weapons/PKMLowpoly20260922/Audio/S_PKM_Fire)
    and suppressed bank.
  - PRESERVES existing PKM reload body cues (/Game/Weapons/PKMLowpoly20260922/ReloadAudio22/:
    CoverOpen, BeltLift, BoxOut, BoxInsert, BeltSeat, CoverClose), shifted by +ReloadPreShift (+1.000s).
  - ADDS authentic MW19 PKM mechanical Foley for draw_first, draw, holster, ads_in, ads_out,
    inspect, melee_miss_01, melee_hit_01, and the spliced reload START & END charging-handle
    push/pull segments (tactical & empty).
"""
from io import BytesIO
from math import gcd
from pathlib import Path
import hashlib, json, struct
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = OUT_WORK / 'Audio'
AUDIO_OUT.mkdir(parents=True, exist_ok=True)

PKM_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma')
MW_BASE_GMA = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\2459720887\gmpublisher.gma')

SR = 48000

# Hybrid reload clock constants (must match convert_tracks.py exactly!)
# Existing reload body is prepended with 1.000s (60f) of MW19 start charging-handle pull+push
# and followed right after existing CoverClose (5.75s tac / 4.85s emp) by MW19 end pull+push!
RELOAD_PRE_SHIFT = 1.000
RELOAD_TAC_EXIT_START = 5.750 + RELOAD_PRE_SHIFT   # 6.750s (f405) -> splice into MW19 rf[280] (4.666667s)
RELOAD_EMP_EXIT_START = 4.850 + RELOAD_PRE_SHIFT   # 5.850s (f351) -> splice into MW19 rf[280] (4.666667s)
MW19_RF_TAIL_SRC_START = 280.0 / 60.0              # 4.666667s

def read_gma_index(path: Path):
    entries = {}
    with open(path, 'rb') as f:
        assert f.read(4) == b'GMAD', f'Not a GMAD file: {path}'
        f.read(1 + 8 + 8)
        while f.read(1) != b'\x00':
            pass
        for _ in range(3):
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
            size, crc = struct.unpack('<QI', f.read(12))
            meta.append((nm.decode('utf-8', 'replace').lower(), size))
        base = f.tell()
        off = base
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
    y, hz = sf.read(BytesIO(raw), dtype='float32', always_2d=True)
    if hz != SR:
        g = gcd(SR, hz)
        y = resample_poly(y, SR // g, hz // g, axis=0)
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    fade = min(192, len(y))
    if fade > 1:
        y = y.copy()
        y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype='float32')[:, None]
    return y.astype('float32'), hashlib.sha256(raw).hexdigest()

# Authoritative 22-sound cue bank: key -> (gma_tag, archive_path, target_peak)
SOUND_SPECS = {
    # First equip (carry-handle flip + bolt rack)
    'raise_first_lift':          ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_raise_first_lift.ogg', 0.78),
    'raise_first_handle':        ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_raise_first_handle.ogg', 0.80),
    'raise_first_charge':        ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_raise_first_charge.ogg', 0.82),
    'raise_first_rattle':        ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_raise_first_rattle.ogg', 0.74),
    'raise_first_end':           ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_raise_first_end.ogg', 0.78),
    # Draw / Holster
    'raise':                     ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_raise.ogg', 0.78),
    'drop':                      ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_drop.ogg', 0.78),
    # ADS up / down
    'ads_up':                    ('PKM',  'sound/weapons/cod2019/pkm/wfoly_lm_pkilo_ads_up.ogg', 0.74),
    'ads_down':                  ('PKM',  'sound/weapons/cod2019/pkm/wfoly_lm_pkilo_ads_down.ogg', 0.74),
    # Inspect (3 stages)
    'inspect_01':                ('PKM',  'sound/weapons/cod2019/pkm/wfoly_lm_pkilo_inspect_01.ogg', 0.78),
    'inspect_02':                ('PKM',  'sound/weapons/cod2019/pkm/wfoly_lm_pkilo_inspect_02.ogg', 0.78),
    'inspect_03':                ('PKM',  'sound/weapons/cod2019/pkm/wfoly_lm_pkilo_inspect_03.ogg', 0.78),
    # Spliced Tactical Reload START & END charging-handle Foley
    'reload_fast_raise':         ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_fast_raise.ogg', 0.76),
    'reload_fast_charge':        ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_fast_charge.ogg', 0.82),
    'reload_fast_load_charge':   ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_fast_load_charge.ogg', 0.82),
    'reload_fast_end':           ('PKM',  'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_fast_end.ogg', 0.78),
    # Spliced Empty Reload START & END charging-handle Foley
    'reload_empty_fast_raise':       ('PKM', 'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_empty_fast_raise.ogg', 0.76),
    'reload_empty_fast_charge':      ('PKM', 'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_empty_fast_charge.ogg', 0.82),
    'reload_empty_fast_load_charge': ('PKM', 'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_empty_fast_load_charge.ogg', 0.82),
    'reload_empty_fast_end':         ('PKM', 'sound/weapons/cod2019/pkm/wfoly_plr_lm_pkilo_reload_empty_fast_end.ogg', 0.78),
    # Heavy LMG Melee miss & flesh impact
    'MW_Melee_Miss_Heavy':       ('BASE', 'sound/viper/shared/melee/melee_attack_gun_lrg_plr_01.wav', 0.80),
    'MW_Melee_Flesh_Heavy':      ('PKM',  'sound/weapons/cod2019/melee/default/melee_hit_flesh_01.ogg', 0.84),
}

def main():
    get_pkm, idx_pkm = read_gma_index(PKM_GMA)
    get_base, idx_base = read_gma_index(MW_BASE_GMA)

    manifest = {'sample_rate': SR, 'sounds': []}
    for key in sorted(SOUND_SPECS.keys()):
        tag, fpath, ptgt = SOUND_SPECS[key]
        raw = get_pkm(fpath) if tag == 'PKM' else get_base(fpath)
        y, sha = decode_48k(raw)
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(4.5, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_PKM_MW19_{key}'
        wav_path = AUDIO_OUT / f'{asset_name}.wav'
        sf.write(str(wav_path), y, SR, subtype='PCM_16')
        manifest['sounds'].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/PKM_MW19_R2/Audio/{asset_name}',
            wav=str(wav_path),
            package=tag,
            source_file=fpath,
            source_sha256=sha,
            duration=round(len(y) / float(SR), 4),
        ))

    (OUT_WORK / 'audio_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f'PKM_EXTRACTED_AUDIO count={len(manifest["sounds"])} -> {AUDIO_OUT}', flush=True)

    # Exact hybrid reload cue timestamps (source seconds)
    tac_end_charge = round(RELOAD_TAC_EXIT_START + (5.033333 - MW19_RF_TAIL_SRC_START), 6)  # 7.116667s
    tac_end_settle = round(RELOAD_TAC_EXIT_START + (5.900000 - MW19_RF_TAIL_SRC_START), 6)  # 7.983333s
    emp_end_charge = round(RELOAD_EMP_EXIT_START + (5.033333 - MW19_RF_TAIL_SRC_START), 6)  # 6.216667s
    emp_end_settle = round(RELOAD_EMP_EXIT_START + (5.766667 - MW19_RF_TAIL_SRC_START), 6)  # 6.950000s

    # Exact hybrid reload stage timestamps (Insert, CycleBegin, Ready)
    # Existing tactical: BoxInsert=4.35, BeltSeat=5.10, CoverClose=5.72; +1.00s shift -> Insert=5.35, CycleBegin=6.10;
    #   end charging-handle bolt push closes at MW19 f330 (5.500s) -> Ready = 6.750 + (5.500 - 4.666667) = 7.583333s!
    # Existing empty: BoxInsert=3.45, BeltSeat=4.20, CoverClose=4.82; +1.00s shift -> Insert=4.45, CycleBegin=5.20;
    #   end charging-handle bolt push closes at MW19 f330 (5.500s) -> Ready = 5.850 + (5.500 - 4.666667) = 6.683333s!
    tac_ready = round(RELOAD_TAC_EXIT_START + (5.500000 - MW19_RF_TAIL_SRC_START), 6)  # 7.583333s
    emp_ready = round(RELOAD_EMP_EXIT_START + (5.500000 - MW19_RF_TAIL_SRC_START), 6)  # 6.683333s

    role_events = {
        'draw_first': [
            (0.000000, 'raise_first_lift',   0.940),
            (0.733333, 'raise_first_handle', 0.960),
            (1.100000, 'raise_first_charge', 1.050),
            (1.100000, 'raise_first_rattle', 0.850),
            (1.866667, 'raise_first_end',    0.940),
        ],
        'draw': [
            (0.000000, 'raise', 0.940),
        ],
        'holster': [
            (0.000000, 'drop', 0.940),
        ],
        'ads_in': [
            (0.000000, 'ads_up', 0.900),
        ],
        'ads_out': [
            (0.000000, 'ads_down', 0.900),
        ],
        'inspect': [
            (0.000000, 'inspect_01', 0.940),
            (1.833333, 'inspect_02', 0.940),
            (3.766667, 'inspect_03', 0.940),
        ],
        'melee_miss_01': [
            (0.000000, 'MW_Melee_Miss_Heavy', 0.960),
        ],
        'melee_hit_01': [
            (0.000000, 'MW_Melee_Flesh_Heavy', 1.000),
        ],
    }

    all_keys = sorted(SOUND_SPECS.keys())
    all_clips = [
        'draw_first', 'idle', 'ads_in', 'aim_idle', 'fire_ads', 'ads_out', 'fire',
        'reload', 'reload_empty', 'inspect', 'draw', 'holster',
        'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'melee_miss_01', 'melee_hit_01',
    ]

    lines = [
        '// Generated by Tools/PKM_MW19_Game_20261220/extract_audio.py from approved PKM_MW19_GMod_20261220 R2.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '#include "PKMLowpolyWeaponAssets.h"',
        '',
        'namespace PKMMW19Assets',
        '{',
        '    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/PKM_MW19_R2");',
        '    inline constexpr int32 FireVariantCount = 4;',
        '    inline constexpr int32 SuppressedVariantCount = 4;',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        return Definition == TEXT("ue_pkm_lowpoly");',
        '    }',
        '',
        '    inline FString AnimationPath(const TCHAR* ClipName)',
        '    {',
        '        return FString::Printf(TEXT("%s/Animations/A_PKM_MW19_%s.A_PKM_MW19_%s"), Root, ClipName, ClipName);',
        '    }',
        '',
        '    inline FString GripRefPath(const TCHAR* GripFamily)',
        '    {',
        '        return FString::Printf(TEXT("%s/Grips/A_PKM_MW19_grip_%s.A_PKM_MW19_grip_%s"), Root, GripFamily, GripFamily);',
        '    }',
        '',
        '    inline FString SoundPath(const TCHAR* Key)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_PKM_MW19_%s.S_PKM_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    inline FString FireSoundPath(int32 Index)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_PKM_MW19_Fire_%02d.S_PKM_MW19_Fire_%02d"), Root, Index, Index);',
        '    }',
        '',
        '    inline FString SuppressedSoundPath(int32 Index)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_PKM_MW19_Suppressed_%02d.S_PKM_MW19_Suppressed_%02d"), Root, Index, Index);',
        '    }',
        '',
        '    // Hybrid PKM reload timeline (source seconds @ 60 Hz):',
        '    //   [0.000 .. 1.000s] MW19 start charging-handle pull+push (-13.5 cm stroke)',
        '    //   [1.000 .. 1.300s] C2 quintic crossfade into existing A_PKM_reload / A_PKM_reload_empty',
        '    //   [1.300 .. 6.750s tac / 5.850s emp] 100% preserved existing cover/belt/box swap (shifted +1.000s)',
        '    //   [6.750 .. 8.450s tac / 5.850 .. 7.550s emp] C2 crossfade + MW19 end charging-handle pull+push (-11.8 cm) -> idle[0]',
        f'    inline constexpr float ReloadPreShift = {RELOAD_PRE_SHIFT:.6f}f;',
        '    inline constexpr float ReloadInsert = 5.350000f;',
        '    inline constexpr float ReloadCycleBegin = 6.100000f;',
        f'    inline constexpr float ReloadReady = {tac_ready:.6f}f;',
        '    inline constexpr float ReloadEmptyInsert = 4.450000f;',
        '    inline constexpr float ReloadEmptyCycleBegin = 5.200000f;',
        f'    inline constexpr float ReloadEmptyReady = {emp_ready:.6f}f;',
        f'    inline constexpr float ReloadEndChargeCue = {tac_end_charge:.6f}f;',
        f'    inline constexpr float ReloadEndSettleCue = {tac_end_settle:.6f}f;',
        f'    inline constexpr float ReloadEmptyEndChargeCue = {emp_end_charge:.6f}f;',
        f'    inline constexpr float ReloadEmptyEndSettleCue = {emp_end_settle:.6f}f;',
        '',
        '    // Shift an original legacy PKM reload timestamp into the hybrid reload source clock.',
        '    inline float HybridReloadEventTime(float OriginalSeconds, bool Empty)',
        '    {',
        '        return ReloadPreShift + PKMLowpolyWeaponAssets::ReloadEventTime(OriginalSeconds, Empty);',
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
        '    // Unified hybrid reload sound timeline (shared by 1P SetMW19Cues and 3P LongGunReloadAudio):',
        '    //   MW19 start charge Foley + shifted existing ReloadAudio22 body + MW19 end charge Foley.',
        '    template <typename TAddFn>',
        '    inline void AppendHybridReloadCues(bool bEmpty, TAddFn&& Add)',
        '    {',
        '        if (bEmpty)',
        '        {',
        '            Add(SoundPath(TEXT("reload_empty_fast_raise")), 0.066667f, 0.920f);',
        '            Add(SoundPath(TEXT("reload_empty_fast_charge")), 0.433333f, 1.050f);',
        '        }',
        '        else',
        '        {',
        '            Add(SoundPath(TEXT("reload_fast_raise")), 0.033333f, 0.920f);',
        '            Add(SoundPath(TEXT("reload_fast_charge")), 0.466667f, 1.050f);',
        '        }',
        '        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("CoverOpen")), HybridReloadEventTime(0.65f, bEmpty), 1.000f);',
        '        if (!bEmpty)',
        '            Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BeltLift")), HybridReloadEventTime(1.65f, false), 1.000f);',
        '        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BoxOut")), HybridReloadEventTime(2.60f, bEmpty), 1.000f);',
        '        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BoxInsert")), HybridReloadEventTime(4.35f, bEmpty), 1.000f);',
        '        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BeltSeat")), HybridReloadEventTime(5.10f, bEmpty), 1.000f);',
        '        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("CoverClose")), HybridReloadEventTime(5.72f, bEmpty), 1.000f);',
        '        if (bEmpty)',
        '        {',
        '            Add(SoundPath(TEXT("reload_empty_fast_load_charge")), ReloadEmptyEndChargeCue, 1.050f);',
        '            Add(SoundPath(TEXT("reload_empty_fast_end")), ReloadEmptyEndSettleCue, 0.940f);',
        '        }',
        '        else',
        '        {',
        '            Add(SoundPath(TEXT("reload_fast_load_charge")), ReloadEndChargeCue, 1.050f);',
        '            Add(SoundPath(TEXT("reload_fast_end")), ReloadEndSettleCue, 0.940f);',
        '        }',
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

    hdr = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'PKMMW19Assets.h'
    hdr.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_HEADER {hdr} ({len(all_keys)} sounds, {len(all_clips)} clips)', flush=True)

if __name__ == '__main__':
    main()
