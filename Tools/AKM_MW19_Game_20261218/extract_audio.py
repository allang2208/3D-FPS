"""Extract all 47 authentic MW19 AK-47 (v_akilo47 / 2528829149) + MW Base (2459720887)
48 kHz / 16-bit PCM WAV mechanical/action/foley audio cues for UE5 import into
/Game/Weapons/AKM_MW19_R1/Audio/, and generate Source/FPSGAME/Weapons/AKMMW19Assets.h!

Audio policy:
  - PRESERVES existing project AKM/A762 gunfire (`S_AKM_Fire`), 4-variant suppressed banks
    (`RifleSuppressedAudio20261015/{AKM,A762}`), `S_AKM_DryClick`, and `S_AKM_CriticalHit`.
  - FILLS & UPGRADES all mechanical/action foley slots (draw_first, draw, holster, ads_in/out,
    selector on/off, 5-stage inspect, melee miss/hit, tactical/empty 30rd reload + AK metal mag drop,
    tactical/empty heavy drum reload + drum drop) with authentic MW19 v_akilo47 MDL 5004 cues!
"""
from pathlib import Path
from io import BytesIO
from math import gcd
import hashlib, json, re, sys
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
AK_R1_TOOL = PRJ / 'Tools' / 'AKM_MW19_GMod_20261218'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = OUT_WORK / 'Audio'
AUDIO_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(AK_R1_TOOL))
from ingest import reader, script, AR_GMA, BASE_GMA
import library, motion

SR = 48000
get_ar, idx_ar = reader(AR_GMA)
get_base, idx_base = reader(BASE_GMA)

# Parse all sound.Add declarations from BASE & AR GMAs
REG = {}
for tag, get_fn, entries in [('BASE', get_base, idx_base), ('AR', get_ar, idx_ar)]:
    for p in sorted(entries):
        if p.startswith('lua/weapons/mg_base/modules/sounds/') and p.endswith('.lua'):
            src = script(get_fn(p))
            for blk in re.findall(r'sound\.Add\(\s*\{(.*?)\}\s*\)', src, flags=re.S):
                nm = re.search(r'name\s*=\s*"([^"]+)"', blk)
                if not nm:
                    continue
                paths = re.findall(r'"[\^*]?([^"\n]+\.(?:wav|ogg))"', blk, re.I)
                if paths:
                    REG[nm[1].lower()] = (tag, ['sound/' + x.lower().lstrip('/') for x in paths])

def resolve_sound(sound_name):
    info = REG.get(sound_name.lower())
    if not info:
        return None
    _, paths = info
    for p in paths:
        if p in idx_ar:
            return 'AR', p
        if p in idx_base:
            return 'BASE', p
    return None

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
    fade = min(192, len(y))
    if fade > 1:
        y = y.copy()
        y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype='float32')[:, None]
    return y.astype('float32'), hashlib.sha256(raw).hexdigest()

def sanitize_key(name):
    return re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_')

def main():
    cue_roles = [
        'draw_first', 'draw', 'holster', 'ads_in', 'ads_out',
        'reload', 'reload_empty', 'reload_drum', 'reload_empty_drum',
        'inspect', 'semi_on', 'semi_off', 'melee_miss_01', 'melee_hit_01',
    ]

    role_events = {}
    sound_specs = {}  # key -> (pkg, fpath)
    missing = []

    for role in cue_roles:
        c = motion.make_clip(role)
        seq = motion.seqs[c.label]
        evs = []
        for phase, kind, payload in seq['events']:
            if kind != 5004:
                continue
            sname = payload.split(' ')[0]
            # Fix upstream MW19 v_akilo47 MDL 5004 typo: drum_reload uses 04 (1.433s guide) & 045 (1.667s lock),
            # whereas sound.Add registers them as 035 (magin_v2_01) & 04 (magin_v2_02)!
            if role == 'reload_drum' and sname == 'wfoly_plr_ar_akilo47_drum_reload_04':
                sname = 'wfoly_plr_ar_akilo47_drum_reload_035'
            elif role == 'reload_drum' and sname == 'wfoly_plr_ar_akilo47_drum_reload_045':
                sname = 'wfoly_plr_ar_akilo47_drum_reload_04'
            hit = resolve_sound(sname)
            if not hit:
                missing.append((role, sname))
                continue
            pkg, fpath = hit
            key = sanitize_key(sname)
            sound_specs[key] = (pkg, fpath)
            if sname.startswith('Viewmodel.'):
                g = 0.42
            elif sname.startswith('MW_MagazineDrop'):
                g = 0.84
            elif sname in (
                'wfoly_plr_ar_akilo47_reload_empty_05',
                'wfoly_plr_ar_akilo47_drum_reload_empty_05',
                'wfoly_plr_ar_akilo47_raise_first_01',
            ):
                # Punchy AK steel bolt-rack pull & slam so chambering cuts through cleanly
                g = 1.05
            else:
                g = 0.94
            t_sec = phase * c.duration
            # Realistic gravity drop delay (~0.36s after eject knock) for physical ground clatter
            if sname == 'MW_MagazineDrop.AK.Metal':
                t_sec = min(c.duration - 0.10, t_sec + 0.34)
            elif sname == 'MW_MagazineDrop.Drum':
                # In reload_empty_drum, physical drum is knocked out at f44 (0.733s) -> hits ground at ~1.16s!
                t_sec = 1.160
            evs.append((round(float(t_sec), 6), key, round(float(g), 3)))
        evs.sort(key=lambda x: x[0])
        role_events[role] = evs

    if missing:
        print('WARNING_MISSING_SOUNDS:', missing, flush=True)

    manifest = {'sample_rate': SR, 'sounds': [], 'missing': missing}
    for key in sorted(sound_specs.keys()):
        pkg, fpath = sound_specs[key]
        y, sha = read_wav_48k(pkg, fpath)
        is_vm = key.startswith('Viewmodel_')
        ptgt = 0.44 if is_vm else 0.78
        max_boost = 2.0 if is_vm else (10.0 if 'inspect_04' in key else 4.5)
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(max_boost, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_AKM_MW19_{key}'
        wav_path = AUDIO_OUT / f'{asset_name}.wav'
        sf.write(str(wav_path), y, SR, subtype='PCM_16')
        manifest['sounds'].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/AKM_MW19_R1/Audio/{asset_name}',
            wav=str(wav_path),
            package=pkg,
            source_file=fpath,
            source_sha256=sha,
            duration=round(len(y) / float(SR), 4),
        ))

    (OUT_WORK / 'audio_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f'AKM_EXTRACTED_AUDIO count={len(manifest["sounds"])} missing={len(missing)} -> {AUDIO_OUT}', flush=True)

    # Load exact hand_l -> WPN_SOCKET_Magazine relative transform for reload_empty_drum incoming fresh drum (f24..f45)
    ko_path = OUT_WORK / 'knockout_drum_mount.json'
    ko_data = json.loads(ko_path.read_text(encoding='utf8')) if ko_path.exists() else {}
    def fmt_xform(k):
        d = ko_data.get(k, {'pos': [0, 0, 0], 'quat': [0, 0, 0, 1], 'scl': [0.01, 0.01, 0.01]})
        q = d['quat']; p = d['pos']; s = d['scl']
        return (
            f'FTransform(FQuat({q[0]:.6f}, {q[1]:.6f}, {q[2]:.6f}, {q[3]:.6f}), '
            f'FVector({p[0]:.6f}, {p[1]:.6f}, {p[2]:.6f}), '
            f'FVector({s[0]:.6f}, {s[1]:.6f}, {s[2]:.6f}))'
        )

    # Generate Source/FPSGAME/Weapons/AKMMW19Assets.h!
    h = [
        '// Generated by Tools/AKM_MW19_Game_20261218/extract_audio.py from approved AKM_MW19_20261218 R1.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace AKMMW19Assets',
        '{',
        '    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/AKM_MW19_R1");',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        return Definition == TEXT("ue_akm")',
        '            || Definition == TEXT("ue_a762");',
        '    }',
        '',
        '    inline const TCHAR* FamilyFolder(const FString& Definition)',
        '    {',
        '        if (Definition == TEXT("ue_a762")) return TEXT("A762");',
        '        return TEXT("AKM");',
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
        '        return FString::Printf(TEXT("%s/Audio/S_AKM_MW19_%s.S_AKM_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    // Exact AKM_MW19_20261218 R1 reload stage source seconds (Insert, CycleBegin, Ready)',
        '    // Normal mag (2.571s / 155f): rock-and-lock seat 1.336s (f80)',
        '    // Empty mag (3.267s / 197f): knock-out f44 -> rock-in seat 1.533s (f92) -> cycle 1.850s -> bolt closed 2.300s (f138)',
        '    // Normal drum (3.000s / 181f): retained drum swap -> rock-and-lock seat 1.800s (f108)',
        '    // Empty drum (4.133s / 249f): knock-out drop f44 (0.733s) -> fresh drum seat 1.667s (f100) -> cycle 2.450s -> right-hand bolt closed 3.067s (f184)',
        '    inline constexpr float ReloadInsert = 1.336f;',
        '    inline constexpr float ReloadEmptyInsert = 1.533f;',
        '    inline constexpr float ReloadEmptyCycleBegin = 1.850f;',
        '    inline constexpr float ReloadEmptyReady = 2.300f;',
        '    inline constexpr float DrumReloadInsert = 1.800f;',
        '    inline constexpr float DrumReloadEmptyInsert = 1.667f;',
        '    inline constexpr float DrumReloadEmptyCycleBegin = 2.450f;',
        '    inline constexpr float DrumReloadEmptyReady = 3.067f;',
        '',
        '    // Drum drop release & pickup frames (60 Hz source clock):',
        '    // Tactical drum reload is a retained swap (no physics drop: 9999.f).',
        '    // Empty drum reload knocks out the spent drum at f44 (0.733s) while fresh drum stays visible on WPN_SOCKET_Magazine from f45!',
        '    inline constexpr float DrumReleaseFrame = 9999.0f;',
        '    inline constexpr float DrumPickupFrame = 9999.0f;',
        '    inline constexpr float DrumEmptyKnockoutStartFrame = 24.0f;',
        '    inline constexpr float DrumEmptyReleaseFrame = 44.0f;',
        '    inline constexpr float DrumEmptyPickupFrame = 45.0f;',
        '',
        '    // Exact hand_l-local transform of the incoming fresh drum during reload_empty_drum f24..f45',
        '    // so the fresh drum physically knocks out the old drum at f44 with 0.000 mm handoff at f45.',
        '    inline FTransform KnockoutDrumRelativeTransform(const FString& Definition)',
        '    {',
        f'        if (Definition == TEXT("ue_a762")) return {fmt_xform("A762")};',
        f'        return {fmt_xform("AKM")};',
        '    }',
        '',
        '    // Complementary 6-DOF eye translation offset + subtle FOV punch layered alongside native v_akilo47',
        '    // rotation track in AKMMW19Camera.inl (client-local across ue_akm and ue_a762).',
        '    inline bool EvaluateDrumCamera(float SourceTime, float SourceEnd, bool bEmpty, float AdsAlpha,',
        '        FVector& OutCamLoc, FRotator& OutCamRot, float& OutCamFOV,',
        '        float StateDuration = -1.0f, float SourceBegin = 0.0f)',
        '    {',
        '        OutCamLoc = FVector::ZeroVector;',
        '        OutCamRot = FRotator::ZeroRotator;',
        '        OutCamFOV = 0.0f;',
        '        if (SourceEnd <= 0.25f || SourceTime <= SourceBegin + 1e-4f || SourceTime >= SourceEnd - 0.01f)',
        '            return false;',
        '        auto Quintic = [](float E0, float E1, float X) -> float',
        '        {',
        '            const float T = FMath::Clamp((X - E0) / FMath::Max(1e-4f, E1 - E0), 0.0f, 1.0f);',
        '            return T * T * T * (T * (T * 6.0f - 15.0f) + 10.0f);',
        '        };',
        '        auto Impulse = [&](float Dt, float Attack, float Decay, float EndT) -> float',
        '        {',
        '            if (Dt <= 0.0f || Dt >= EndT) return 0.0f;',
        '            const float PkNorm = FMath::Max(0.15f, FMath::Exp(-Decay * Attack * 0.72f));',
        '            return (FMath::Exp(-Decay * Dt) / PkNorm) * Quintic(0.0f, Attack, Dt) * (1.0f - Quintic(EndT * 0.64f, EndT, Dt));',
        '        };',
        '        const float GlobalEnv = Quintic(SourceBegin, SourceBegin + 0.06f, SourceTime)',
        '            * (1.0f - Quintic(FMath::Max(SourceBegin + 0.06f, SourceEnd - 0.16f), SourceEnd - 0.012f, SourceTime));',
        '        if (GlobalEnv <= 1e-4f) return false;',
        '        const float RealScale = (StateDuration > 0.05f && SourceEnd > 0.05f) ? FMath::Clamp(StateDuration / SourceEnd, 0.55f, 1.65f) : 1.0f;',
        '        auto RealSince = [&](float ContactSrc) -> float { return (SourceTime - ContactSrc) * RealScale; };',
        '',
        '        FVector CamLoc = FVector::ZeroVector;',
        '        FRotator CamRot = FRotator::ZeroRotator;',
        '        float CamFOV = 0.0f;',
        '        if (bEmpty)',
        '        {',
        '            const float K = Impulse(RealSince(0.733f), 0.042f, 7.2f, 0.42f);',
        '            CamLoc += FVector(0.42f * K, 0.55f * K, -0.38f * K);',
        '            CamRot.Roll += 0.65f * K;',
        '            CamFOV += 0.35f * K;',
        '        }',
        '        const float S = Impulse(RealSince(bEmpty ? DrumReloadEmptyInsert : DrumReloadInsert), 0.040f, 6.8f, 0.46f);',
        '        CamLoc += FVector(-0.36f * S, -0.52f * S, 0.96f * S);',
        '        CamRot.Pitch += 0.85f * S;',
        '        CamFOV += -0.80f * S;',
        '        if (bEmpty)',
        '        {',
        '            const float B = Impulse(RealSince(3.000f), 0.036f, 7.5f, 0.44f);',
        '            CamLoc += FVector(-0.68f * B, 0.62f * B, -0.45f * B);',
        '            CamRot.Roll += 0.90f * B;',
        '            CamFOV += -0.75f * B;',
        '        }',
        '        const float Scale = (1.0f - 0.60f * FMath::Clamp(AdsAlpha, 0.0f, 1.0f)) * GlobalEnv;',
        '        OutCamLoc = CamLoc * Scale;',
        '        OutCamRot = CamRot * Scale;',
        '        OutCamFOV = CamFOV * Scale;',
        '        return !OutCamLoc.IsNearlyZero(1e-4f) || !OutCamRot.IsNearlyZero(1e-4f) || FMath::Abs(OutCamFOV) > 1e-4f;',
        '    }',
        '',
        '    struct FCueEntry { float Seconds; const TCHAR* Key; float Gain; };',
        '',
        '    inline TArray<FCueEntry> CueEntries(const FString& Role)',
        '    {',
    ]
    for role in cue_roles:
        items = ', '.join(f'{{{sec:.6f}f, TEXT("{key}"), {g:.3f}f}}' for sec, key, g in role_events[role])
        h.append(f'        if (Role == TEXT("{role}")) return {{{items}}};')
    h += [
        '        return {};',
        '    }',
        '',
        '    inline TArray<const TCHAR*> AllPreloadSoundKeys()',
        '    {',
        '        return {',
    ]
    keys_sorted = sorted(sound_specs.keys())
    for i in range(0, len(keys_sorted), 4):
        chunk = ', '.join(f'TEXT("{k}")' for k in keys_sorted[i:i + 4])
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
        '            TEXT("reload_empty"), TEXT("inspect"), TEXT("draw"), TEXT("holster"),',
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'AKMMW19Assets.h'
    dst.write_text('\n'.join(h), encoding='utf8')
    print(f'WROTE_AKM_ASSETS_H {dst} ({len(keys_sorted)} sounds, {len(cue_roles)} cue roles)', flush=True)

if __name__ == '__main__':
    main()
