"""Extract all individual 48 kHz / 16-bit PCM WAV event audio assets for UE5 import from
MW19 Assault Rifles (2528829149) and MW Base (2459720887), and generate
Source/FPSGAME/Weapons/M4A1MW19Assets.h with exact paths & synced cue schedules."""
from pathlib import Path
from io import BytesIO
from math import gcd
import hashlib, json, re, sys
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
R8_TOOL = PRJ / 'Tools' / 'M4A1_MW19_GMod_20261217'
R8_WORK = PRJ / 'Work' / 'M4A1_MW19_GMod_20261217'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = OUT_WORK / 'Audio'
AUDIO_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(R8_TOOL))
from ingest import reader, script, AR_GMA, BASE_GMA

SR = 48000
get_ar, idx_ar = reader(AR_GMA)
get_base, idx_base = reader(BASE_GMA)

def read_wav_48k(pkg, fpath):
    raw = get_ar(fpath) if pkg == 'AR' else get_base(fpath)
    y, hz = sf.read(BytesIO(raw), dtype='float32', always_2d=True)
    if hz != SR:
        g = gcd(SR, hz)
        y = resample_poly(y, SR // g, hz // g, axis=0)
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    # Soft 4 ms tail fade to guarantee zero DC click
    fade = min(192, len(y))
    if fade > 1:
        y = y.copy()
        y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype='float32')[:, None]
    return y.astype('float32'), hashlib.sha256(raw).hexdigest()

def trim_head(y, thr_frac=0.06, pre_ms=1.5):
    env = np.max(np.abs(y), axis=1)
    pk = float(env.max())
    if pk < 1e-6:
        return y
    i0 = int(np.argmax(env > thr_frac * pk))
    s = max(0, i0 - int(pre_ms * 0.001 * SR))
    out = y[s:].copy()
    r = min(int(0.001 * SR), len(out))
    if r > 1 and s > 0:
        out[:r] *= np.linspace(0.0, 1.0, r, dtype='float32')[:, None]
    return out

def master_fire_shot(idx, suppressed=False, last_round=False):
    """Build a single cohesive, stereo-balanced 48 kHz MW19 M4 gunshot WAV from clean .ogg stems
    (avoiding GMod's split-channel .wav files) with zero-phase aligned Atmo_AR2 crack & tight tail."""
    if suppressed:
        close_fp = f'sound/viper/weapons/mike4/weap_mike4_sup_plr_{idx:02d}.ogg'
        atmo_fp = f'sound/viper/shared/atmo/ar/weap_ar2_sup_fire_plr_atmo_ext1_{idx:02d}.ogg'
        L = int(0.46 * SR)
        c_hold, c_tau, c_w = 0.10, 0.09, 0.72
        a_hold, a_tau, a_w = 0.07, 0.10, 0.48
        peak_tgt = 0.84
    else:
        close_fp = f'sound/viper/weapons/mike4/weap_mike4_fire_plr_{idx:02d}.ogg'
        atmo_fp = f'sound/viper/shared/atmo/ar/weap_ar2_fire_plr_atmo_ext1_{idx:02d}.ogg'
        L = int((0.60 if last_round else 0.56) * SR)
        c_hold, c_tau, c_w = 0.12, 0.11, 0.70
        a_hold, a_tau, a_w = 0.09, 0.13, 0.62
        peak_tgt = 0.90

    close, sha_c = read_wav_48k('AR', close_fp)
    close = trim_head(close)
    close /= max(float(np.abs(close).max()), 1.0)
    atmo, sha_a = read_wav_48k('BASE', atmo_fp)
    atmo = trim_head(atmo)
    atmo /= max(float(np.abs(atmo).max()), 1.0)

    y = np.zeros((L, 2), dtype='float32')
    lc = min(L, len(close))
    la = min(L, len(atmo))
    t = np.linspace(0.0, L / SR, L, dtype='float32')
    dec_c = np.where(t[:lc] < c_hold, 1.0, np.exp(-(t[:lc] - c_hold) / c_tau))
    dec_a = np.where(t[:la] < a_hold, 1.0, np.exp(-(t[:la] - a_hold) / a_tau))
    y[:lc] += c_w * close[:lc] * dec_c[:, None]
    y[:la] += a_w * atmo[:la] * dec_a[:, None]

    src_desc = f'{close_fp}+{atmo_fp}'
    sha_mix = hashlib.sha256((sha_c + sha_a).encode('ascii')).hexdigest()
    if last_round:
        mech_fp = f'sound/viper/weapons/mike4/weap_mike4_fire_last_plr_mech_{idx:02d}.ogg'
        mech, sha_m = read_wav_48k('AR', mech_fp)
        mech = trim_head(mech)
        mech /= max(float(np.abs(mech).max()), 1.0)
        off = int(0.020 * SR)
        lm = min(L - off, len(mech))
        tm = np.linspace(0.0, lm / SR, lm, dtype='float32')
        dec_m = np.where(tm < 0.18, 1.0, np.exp(-(tm - 0.18) / 0.12))
        y[off:off + lm] += 0.45 * mech[:lm] * dec_m[:, None]
        src_desc += f'+{mech_fp}'
        sha_mix = hashlib.sha256((sha_mix + sha_m).encode('ascii')).hexdigest()

    fade = int(0.05 * SR)
    y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype='float32')[:, None]
    pk = float(np.abs(y).max())
    if pk > 1e-5:
        y = np.clip(y * (peak_tgt / pk), -0.98, 0.98)
    return y.astype('float32'), sha_mix, src_desc

def sanitize_key(name):
    # Deterministic readable Unreal asset suffix
    s = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_')
    return s

def main():
    write_header = '--write-header' in sys.argv
    se = json.loads((R8_WORK / 'Animation' / 'SoundEvents.json').read_text(encoding='utf8'))

    # 1. Collect all unique sound names from R8 SoundEvents.json
    sound_specs = {}  # key -> (pkg, fpath, target_peak)
    name_to_key = {}

    for clip_name, info in se['clips'].items():
        for ev in info['events']:
            sname = ev['name']
            if sname not in name_to_key:
                key = sanitize_key(sname)
                name_to_key[sname] = key
                peak_tgt = 0.88 if sname.startswith('mw19.mike4.fire') else 0.72
                sound_specs[key] = (ev['package'], ev['file'], peak_tgt)

    # 2. Structured mastered gunshot banks (ALL from clean .ogg + aligned Atmo_AR2; zero split-channel .wav!)
    mastered_fire = {}
    for i in range(1, 7):
        mastered_fire[f'Fire_{i:02d}'] = ('fire', i)
        mastered_fire[f'FireSup_{i:02d}'] = ('sup', i)
    for i in range(1, 4):
        mastered_fire[f'FireLast_{i:02d}'] = ('last', i)
    mastered_fire['mw19_mike4_fire'] = ('fire', 1)

    all_keys_sorted = sorted(set(sound_specs.keys()) | set(mastered_fire.keys()))
    manifest = {'sample_rate': SR, 'sounds': []}
    for key in all_keys_sorted:
        if key in mastered_fire:
            kind, idx = mastered_fire[key]
            y, sha, fpath = master_fire_shot(idx, suppressed=(kind == 'sup'), last_round=(kind == 'last'))
            pkg = 'AR+BASE'
        else:
            pkg, fpath, ptgt = sound_specs[key]
            y, sha = read_wav_48k(pkg, fpath)
            pk = float(np.max(np.abs(y)))
            if pk > 1e-5:
                gain = min(1.40, ptgt / pk) if pk < ptgt else (ptgt / pk)
                y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_MW19_{key}'
        wav_path = AUDIO_OUT / f'{asset_name}.wav'
        sf.write(str(wav_path), y, SR, subtype='PCM_16')
        manifest['sounds'].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/M4A1_MW19_R8/Audio/{asset_name}',
            wav=str(wav_path),
            package=pkg,
            source_file=fpath,
            source_sha256=sha,
            duration=round(len(y) / float(SR), 4),
        ))

    (OUT_WORK / 'audio_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f'EXTRACTED_AUDIO count={len(manifest["sounds"])} -> {AUDIO_OUT}', flush=True)
    if not write_header:
        print('SKIP_HEADER_OVERWRITE (pass --write-header to regenerate M4A1MW19Assets.h)', flush=True)
        return

    # 3. Generate Source/FPSGAME/Weapons/M4A1MW19Assets.h!
    cue_roles = [
        'draw_first', 'draw', 'holster', 'ads_in', 'ads_out',
        'reload', 'reload_empty', 'reload_drum', 'reload_empty_drum',
        'inspect', 'semi_on', 'semi_off', 'melee_miss_01', 'melee_hit_01',
    ]

    h = [
        '// Generated by Tools/M4A1_MW19_Game_20261218/extract_audio.py from approved M4A1_MW19_20261217 R8.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace M4A1MW19Assets',
        '{',
        '    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/M4A1_MW19_R8");',
        '    inline constexpr int32 FireVariantCount = 6;',
        '    inline constexpr int32 SuppressedVariantCount = 6;',
        '    inline constexpr int32 FireLastVariantCount = 3;',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        return Definition == TEXT("ue_m4a1")',
        '            || Definition == TEXT("ue_hk416")',
        '            || Definition == TEXT("ue_qbz191");',
        '    }',
        '',
        '    inline const TCHAR* FamilyFolder(const FString& Definition)',
        '    {',
        '        if (Definition == TEXT("ue_hk416")) return TEXT("HK416");',
        '        if (Definition == TEXT("ue_qbz191")) return TEXT("QBZ191");',
        '        return TEXT("M4A1");',
        '    }',
        '',
        '    inline FString AnimationPath(const FString& Definition, const TCHAR* ClipName)',
        '    {',
        '        const TCHAR* Fam = FamilyFolder(Definition);',
        '        return FString::Printf(TEXT("%s/%s/Animations/A_%s_MW19_%s.A_%s_MW19_%s"), Root, Fam, Fam, ClipName, Fam, ClipName);',
        '    }',
        '',
        '    inline FString GripRefPath(const FString& Definition, const TCHAR* GripFamily)',
        '    {',
        '        const TCHAR* Fam = FamilyFolder(Definition);',
        '        return FString::Printf(TEXT("%s/%s/Grips/A_%s_MW19_grip_%s.A_%s_MW19_grip_%s"), Root, Fam, Fam, GripFamily, Fam, GripFamily);',
        '    }',
        '',
        '    inline FString SoundPath(const TCHAR* Key)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_MW19_%s.S_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    inline FString FireSoundPath(int32 Index1Based)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_MW19_Fire_%02d.S_MW19_Fire_%02d"), Root, Index1Based, Index1Based);',
        '    }',
        '',
        '    inline FString SuppressedFireSoundPath(int32 Index1Based)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_MW19_FireSup_%02d.S_MW19_FireSup_%02d"), Root, Index1Based, Index1Based);',
        '    }',
        '',
        '    inline FString FireLastSoundPath(int32 Index1Based)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_MW19_FireLast_%02d.S_MW19_FireLast_%02d"), Root, Index1Based, Index1Based);',
        '    }',
        '',
        '    // Exact R8 reload stage source seconds (Insert, CycleBegin, Ready)',
        '    // Normal mag (1.817s): seat 1.200s; Empty mag (2.400s): seat 1.067s, cycle 1.300s, bolt-slap ready 1.560s',
        '    // Normal drum (2.650s): seat 1.667s; Empty drum (3.050s): seat 1.600s, cycle 1.750s, bolt-slap ready 2.040s',
        '    inline constexpr float ReloadInsert = 1.200f;',
        '    inline constexpr float ReloadEmptyInsert = 1.067f;',
        '    inline constexpr float ReloadEmptyCycleBegin = 1.300f;',
        '    inline constexpr float ReloadEmptyReady = 1.560f;',
        '    inline constexpr float DrumReloadInsert = 1.667f;',
        '    inline constexpr float DrumReloadEmptyInsert = 1.600f;',
        '    inline constexpr float DrumReloadEmptyCycleBegin = 1.750f;',
        '    inline constexpr float DrumReloadEmptyReady = 2.040f;',
        '',
        '    // Exact R8 drum drop physics release & fresh pickup frames (at 60 Hz source clock)',
        '    inline constexpr float DrumReleaseFrame = 19.0f;',
        '    inline constexpr float DrumPickupFrame = 37.0f;',
        '    inline constexpr float DrumEmptyReleaseFrame = 16.0f;',
        '    inline constexpr float DrumEmptyPickupFrame = 33.0f;',
        '',
        '    // Bolt-catch release timing for idle_empty -> bolt closed presentation during reload',
        '    inline float BoltClosedTime(bool bDrum) { return bDrum ? DrumReloadEmptyReady : ReloadEmptyReady; }',
        '',
        '    struct FCueEntry { float Seconds; const TCHAR* Key; float Gain; };',
        '',
        '    inline TArray<FCueEntry> CueEntries(const FString& Role)',
        '    {',
    ]

    for role in cue_roles:
        evs = sorted(se['clips'][role]['events'], key=lambda x: x['seconds'])
        items = ', '.join(
            f'{{{e["seconds"]:.6f}f, TEXT("{name_to_key[e["name"]]}"), {e["gain"]:.3f}f}}'
            for e in evs
        )
        h.append(f'        if (Role == TEXT("{role}")) return {{{items}}};')

    h += [
        '        return {};',
        '    }',
        '',
        '    inline TArray<const TCHAR*> AllPreloadSoundKeys()',
        '    {',
        '        return {',
    ]
    all_keys = [s['key'] for s in manifest['sounds']]
    for i in range(0, len(all_keys), 4):
        chunk = ', '.join(f'TEXT("{k}")' for k in all_keys[i:i + 4])
        h.append(f'            {chunk},')
    h += [
        '        };',
        '    }',
        '',
        '    inline TArray<const TCHAR*> AllClipNames()',
        '    {',
        '        return {',
        '            TEXT("draw_first"), TEXT("idle"), TEXT("ads_in"), TEXT("aim_idle"),',
        '            TEXT("fire_ads"), TEXT("ads_out"), TEXT("fire"), TEXT("reload"),',
        '            TEXT("fire_last"), TEXT("idle_empty"), TEXT("reload_empty"), TEXT("inspect"),',
        '            TEXT("draw"), TEXT("holster"),',
        '            TEXT("walk_loop"), TEXT("jog_loop"), TEXT("jog_out"),',
        '            TEXT("sprint_in"), TEXT("sprint_loop"), TEXT("sprint_out"),',
        '            TEXT("super_sprint_in"), TEXT("super_sprint_loop"), TEXT("super_sprint_out"),',
        '            TEXT("jump"), TEXT("freefall_loop"), TEXT("jump_land"),',
        '            TEXT("semi_on"), TEXT("semi_off"), TEXT("melee_miss_01"), TEXT("melee_hit_01"),',
        '            TEXT("reload_drum"), TEXT("reload_empty_drum"),',
        '        };',
        '    }',
        '}',
        '',
    ]

    hdr_path = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'M4A1MW19Assets.h'
    hdr_path.write_text('\n'.join(h), encoding='utf8')
    print(f'WROTE_HEADER {hdr_path} ({len(all_keys)} sound keys, {len(cue_roles)} cue roles)', flush=True)

if __name__ == '__main__':
    main()
