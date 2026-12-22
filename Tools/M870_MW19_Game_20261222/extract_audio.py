"""Extract authentic MW19 Model 680 (romeo870, GMA 3258297368) + MW Base heavy melee (GMA 2459720887)
48 kHz / 16-bit Stereo PCM WAVs for UE 5.8 import into /Game/Weapons/M870_MW19_20261222/Audio/,
and generate Source/FPSGAME/Weapons/M870MW19Assets.h as single source of truth for all timings, clips, and cues.

Audio policy:
  - Gunfire (Normal & Suppressed): PRESERVE project-approved /Game/Weapons/M870/Tactical20261015/Audio/S_M870_Fire
    and ShotgunSuppressorAssets::SoundPath (no replacement!).
  - Speedloader Hardware Cues (Draw/Dock/Drive/Seat/Detach): REUSE resident Super90LoaderAudioReference WAVs,
    paired seamlessly with MW19 Model 680 twist / turnover / shoulder / rechamber pump cues.
  - All Mechanical Foley (draw_first, draw, holster, ads_in, ads_out, rechamber pull/push, disconnector,
    single-shell reload start/loop/end/end_empty, 5-stage inspect, heavy shotgun melee miss/hit):
    100% authentic MW19 Model 680 & MW Base audio.
"""
from io import BytesIO
from math import gcd
from pathlib import Path
import hashlib, json, struct, subprocess
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
import imageio_ffmpeg as ff

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
AUDIO_OUT = OUT_WORK / 'Audio'
AUDIO_OUT.mkdir(parents=True, exist_ok=True)

GMA_MAIN = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma')
GMA_BASE = Path(r'E:\SteamLibrary\steamapps\workshop\content\4000\2459720887\gmpublisher.gma')
FF = ff.get_ffmpeg_exe()
SR = 48000
P680 = 'sound/weapons/cod2019/model680/'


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


FOLEY_SPECS = {
    # First equip (rack-check)
    'raise_first_lift':      ('MAIN', P680 + 'wfoly_sh_romeo870_raise_first_lift.ogg',         0.80),
    'raise_first_chamber':   ('MAIN', P680 + 'wfoly_sh_romeo870_raise_first_chamber_e.ogg',    0.88),
    'raise_first_shoulder':  ('MAIN', P680 + 'wfoly_sh_romeo870_raise_first_shoulder.ogg',     0.80),
    # Draw / Holster
    'raise':                 ('MAIN', P680 + 'wfoly_sh_romeo870_raise.ogg',                    0.80),
    'drop':                  ('MAIN', P680 + 'wfoly_sh_romeo870_drop.ogg',                     0.80),
    # ADS up / down
    'ads_up':                ('MAIN', P680 + 'wfoly_sh_romeo870_ads_up.ogg',                   0.74),
    'ads_down':              ('MAIN', P680 + 'wfoly_sh_romeo870_ads_down.ogg',                 0.74),
    # Pump rechamber (pull / push variants) + last-shot disconnector
    'rechamber_pull_a':      ('MAIN', P680 + 'wfoly_sh_romeo870_rechamber_v2_01a.ogg',         0.88),
    'rechamber_push_a':      ('MAIN', P680 + 'wfoly_sh_romeo870_rechamber_v2_02a.ogg',         0.88),
    'rechamber_pull_b':      ('MAIN', P680 + 'wfoly_sh_romeo870_rechamber_v2_01b.ogg',         0.88),
    'rechamber_push_b':      ('MAIN', P680 + 'wfoly_sh_romeo870_rechamber_v2_02b.ogg',         0.88),
    'disconnector':          ('MAIN', P680 + 'weap_romeo870_disconnector_plr_01.ogg',          0.74),
    # 5-stage Inspect
    'inspect_01':            ('MAIN', P680 + 'wfoly_sh_romeo870_inspect_01.ogg',               0.82),
    'inspect_02':            ('MAIN', P680 + 'wfoly_sh_romeo870_inspect_02.ogg',               0.82),
    'inspect_03':            ('MAIN', P680 + 'wfoly_sh_romeo870_inspect_03.ogg',               0.82),
    'inspect_04':            ('MAIN', P680 + 'wfoly_sh_romeo870_inspect_04.ogg',               0.82),
    'inspect_05':            ('MAIN', P680 + 'wfoly_sh_romeo870_inspect_05.ogg',               0.82),
    # Single-shell tube reload + shared turnover/shoulder cues for R4 speedloader
    'reload_start_twist':    ('MAIN', P680 + 'wfoly_sh_romeo870_reload_start_twist.ogg',       0.80),
    'reload_start_shellin':  ('MAIN', P680 + 'wfoly_sh_romeo870_reload_start_shellin_01.ogg',  0.86),
    'reload_loop_port_start':('MAIN', P680 + 'wfoly_sh_romeo870_reload_loop_loadportstart.ogg',0.72),
    'reload_loop_port_end':  ('MAIN', P680 + 'wfoly_sh_romeo870_reload_loop_loadportend.ogg',  0.72),
    'reload_loop_shellin_01':('MAIN', P680 + 'wfoly_sh_romeo870_reload_loop_shellin_01.ogg',   0.86),
    'reload_loop_shellin_02':('MAIN', P680 + 'wfoly_sh_romeo870_reload_loop_shellin_02.ogg',   0.86),
    'reload_loop_shellin_03':('MAIN', P680 + 'wfoly_sh_romeo870_reload_loop_shellin_03.ogg',   0.86),
    'reload_loop_shellin_04':('MAIN', P680 + 'wfoly_sh_romeo870_reload_loop_shellin_04.ogg',   0.86),
    'reload_end_turnover':   ('MAIN', P680 + 'wfoly_sh_romeo870_reload_end_turnover.ogg',      0.80),
    'reload_end_shoulder':   ('MAIN', P680 + 'wfoly_sh_romeo870_reload_end_fast_shoulder.ogg', 0.80),
    'reload_empty_twist':    ('MAIN', P680 + 'wfoly_sh_romeo870_reload_empty_start_twist.ogg', 0.80),
    'reload_empty_end':      ('MAIN', P680 + 'wfoly_sh_romeo870_reload_empty_start_end.ogg',   0.78),
    # Heavy shotgun melee miss & flesh impact
    'MW_Melee_Miss_Heavy':   ('BASE', 'sound/viper/shared/melee/melee_attack_gun_lrg_plr_01.wav', 0.82),
    'MW_Melee_Flesh_Heavy':  ('MAIN', 'sound/weapons/cod2019/melee/default/melee_hit_flesh_01.ogg', 0.86),
}


def main():
    get_main, _ = read_gma_index(GMA_MAIN)
    get_base, _ = read_gma_index(GMA_BASE)

    manifest = {'sample_rate': SR, 'sounds': []}
    for key in sorted(FOLEY_SPECS.keys()):
        tag, fpath, ptgt = FOLEY_SPECS[key]
        raw = get_main(fpath) if tag == 'MAIN' else get_base(fpath)
        y, sha = decode_48k(raw)
        fade = min(192, len(y))
        if fade > 1:
            y = y.copy()
            y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(4.5, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f'S_M870_MW19_{key}'
        wav_path = AUDIO_OUT / f'{asset_name}.wav'
        sf.write(str(wav_path), y, SR, subtype='PCM_16')
        manifest['sounds'].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f'/Game/Weapons/M870_MW19_20261222/Audio/{asset_name}',
            wav=str(wav_path),
            package=tag,
            source_file=fpath,
            source_sha256=sha,
            duration=round(len(y) / float(SR), 4),
        ))

    (OUT_WORK / 'audio_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f'M870_EXTRACTED_AUDIO count={len(manifest["sounds"])} -> {AUDIO_OUT}', flush=True)

    # Role cues for SetMW19Cues (equip, holster, ads, inspect, melee)
    role_events = {
        'draw_first': [
            (0.000000, 'raise_first_lift',     0.940),
            (0.250000, 'raise_first_chamber',  1.040),
            (0.633333, 'raise_first_shoulder', 0.920),
        ],
        'draw': [
            (0.000000, 'raise', 0.920),
        ],
        'holster': [
            (0.000000, 'drop', 0.920),
        ],
        'ads_in': [
            (0.000000, 'ads_up', 0.860),
        ],
        'ads_out': [
            (0.000000, 'ads_down', 0.860),
        ],
        'inspect': [
            (0.033333, 'inspect_01', 0.940),
            (1.500000, 'inspect_02', 0.940),
            (2.500000, 'inspect_03', 0.940),
            (3.666667, 'inspect_04', 0.940),
            (4.366667, 'inspect_05', 0.940),
        ],
        'melee_miss_01': [
            (0.000000, 'MW_Melee_Miss_Heavy', 0.960),
        ],
        'melee_hit_01': [
            (0.000000, 'MW_Melee_Flesh_Heavy', 1.000),
        ],
    }

    all_foley_keys = sorted(FOLEY_SPECS.keys())
    all_clips = [
        'draw_first', 'draw', 'holster',
        'idle', 'aim_idle', 'ads_in', 'ads_out',
        'fire', 'fire_ads', 'fire_last', 'pump_cycle',
        'reload', 'reload_empty',
        'loader_normal', 'loader_empty',
        'inspect', 'melee_miss_01', 'melee_hit_01',
        'walk_loop', 'jog_loop', 'jog_out',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
    ]

    lines = [
        '// Generated by Tools/M870_MW19_Game_20261222/extract_audio.py from approved M870_MW19_GMod_20261221 + Speedloader R4.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace M870MW19Assets',
        '{',
        '    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/M870_MW19_20261222");',
        '',
        '    inline bool SupportsDefinition(const FString& Definition)',
        '    {',
        '        return Definition == TEXT("ue_m870");',
        '    }',
        '',
        '    inline FString AnimationPath(const TCHAR* ClipName)',
        '    {',
        '        return FString::Printf(TEXT("%s/Animations/A_M870_MW19_%s.A_M870_MW19_%s"), Root, ClipName, ClipName);',
        '    }',
        '',
        '    inline FString GripRefPath(const TCHAR* GripFamily)',
        '    {',
        '        return FString::Printf(TEXT("%s/Grips/A_M870_MW19_grip_%s.A_M870_MW19_grip_%s"), Root, GripFamily, GripFamily);',
        '    }',
        '',
        '    inline FString SoundPath(const TCHAR* Key)',
        '    {',
        '        return FString::Printf(TEXT("%s/Audio/S_M870_MW19_%s.S_M870_MW19_%s"), Root, Key, Key);',
        '    }',
        '',
        '    // -------------------------------------------------------------------------',
        '    // 1. Firing & Pump-Cycle Timing (60 Hz source seconds, shared by 1P/3P/Server)',
        '    //    fire (1.100s) & fire_ads (1.167s): pull 0.467s, full-rear eject 0.550s,',
        '    //    push 0.667s, bolt closed 0.733s; active cycle fits inside 0.900s interval.',
        '    //    pump_cycle (0.700s): pull 0.067s, eject 0.150s, push 0.267s, closed 0.333s.',
        '    // -------------------------------------------------------------------------',
        '    inline constexpr float FireDuration = 0.900000f;',
        '    inline constexpr float PumpPull     = 28.f / 60.f;  // 0.466667s',
        '    inline constexpr float PumpEject    = 33.f / 60.f;  // 0.550000s',
        '    inline constexpr float PumpPush     = 40.f / 60.f;  // 0.666667s',
        '    inline constexpr float PumpClosed   = 44.f / 60.f;  // 0.733333s',
        '',
        '    inline constexpr float CyclePull    = 4.f / 60.f;   // 0.066667s',
        '    inline constexpr float CycleEject   = 9.f / 60.f;   // 0.150000s',
        '    inline constexpr float CyclePush    = 16.f / 60.f;  // 0.266667s',
        '    inline constexpr float CycleClosed  = 20.f / 60.f;  // 0.333333s',
        '',
        '    // -------------------------------------------------------------------------',
        '    // 2. Single-Shell Continuous Tube Reload (reload_start 54f + 6*reload_loop 44f',
        '    //    + reload_end 38f / reload_end_empty 64f @ 60 Hz).',
        '    //    Shell #k (0-indexed) seats at Insert + k * LoopStep with 0.0000 cm seams.',
        '    // -------------------------------------------------------------------------',
        '    inline constexpr float SingleReload = 92.f / 60.f;   // 1.533333s (1 shell tac)',
        '    inline constexpr float FullReload   = 382.f / 60.f;  // 6.366667s (7 shells empty)',
        '    inline constexpr float Insert       = 32.f / 60.f;   // 0.533333s (shell #1 seats)',
        '    inline constexpr float LoopStep     = 44.f / 60.f;   // 0.733333s (each next shell)',
        '    inline constexpr float StartFrames  = 54.f / 60.f;   // 0.900000s (end of reload_start)',
        '    inline constexpr float TailBegin    = 318.f / 60.f;  // 5.300000s (54 + 6*44)',
        '    inline constexpr float ReloadPull   = TailBegin + 22.f / 60.f;  // 5.666667s',
        '    inline constexpr float ReloadEject  = TailBegin + 28.f / 60.f;  // 5.766667s',
        '    inline constexpr float ReloadPush   = TailBegin + 31.f / 60.f;  // 5.816667s',
        '    inline constexpr float ReloadClosed = TailBegin + 36.f / 60.f;  // 5.900000s',
        '    inline constexpr float ReloadEmptyEndCue = TailBegin + 38.f / 60.f; // 5.933333s',
        '    inline constexpr float ReloadTacShoulderCue = TailBegin + 15.f / 60.f; // 5.550000s',
        '',
        '    inline float TailForCount(int32 Count)',
        '    {',
        '        return Count > 0 ? StartFrames + (Count - 1) * LoopStep : 0.f;',
        '    }',
        '',
        '    inline float FeedClipTime(float Time, float Tail, float Length)',
        '    {',
        '        if (Time >= Tail) return FMath::Min(Length, TailBegin + Time - Tail);',
        '        if (Time >= TailBegin) return TailBegin - LoopStep + FMath::Fmod(Time - TailBegin, LoopStep);',
        '        return FMath::Min(Time, Length);',
        '    }',
        '',
        '    // -------------------------------------------------------------------------',
        '    // 3. Tubular Speedloader R5 (Crisp R27-Fused 60 Hz monotone accelerating drive)',
        '    //    loader_normal (108f = 1.8000s), loader_empty (131f = 2.1833s).',
        '    //    Deliberate 8f coaxial align/preload (0.717->0.850s) -> 15f monotone-accelerating',
        '    //    drive (0.850->1.100s) -> hard steel bottom-out CLUNK -> brisk unseat/toss.',
        '    //    Tube/plunger appear & disappear 100% below camera bottom edge (0.233..1.533s).',
        '    // -------------------------------------------------------------------------',
        '    inline constexpr float LoaderNormalReference   = 108.f / 60.f;  // 1.800000s',
        '    inline constexpr float LoaderEmptyReference    = 131.f / 60.f;  // 2.183333s',
        '    inline constexpr float LoaderPropsVisibleBegin = 14.f / 60.f;   // 0.233333s',
        '    inline constexpr float LoaderPropsVisibleEnd   = 92.f / 60.f;   // 1.533333s',
        '    inline constexpr float LoaderDrawCue           = 16.f / 60.f;   // 0.266667s',
        '    inline constexpr float LoaderDock              = 43.f / 60.f;   // 0.716667s',
        '    inline constexpr float LoaderDockCue           = 41.f / 60.f;   // 0.683333s',
        '    inline constexpr float LoaderDriveCue          = 51.f / 60.f;   // 0.850000s',
        '    inline constexpr float LoaderSeatCue           = 65.f / 60.f;   // 1.083333s',
        '    inline constexpr float LoaderLastContact       = 66.f / 60.f;   // 1.100000s Atomic 7-shell commit at bottom-out CLUNK',
        '    inline constexpr float LoaderDetachCue         = 70.f / 60.f;   // 1.166667s',
        '    inline constexpr float LoaderTurnoverCue       = 76.f / 60.f;   // 1.266667s',
        '    inline constexpr float LoaderTacShoulderCue    = 1.506667f;',
        '    inline constexpr float LoaderEmptyPullCue      = 1.483333f;',
        '    inline constexpr float LoaderEmptyEject        = 1.583333f;',
        '    inline constexpr float LoaderEmptyPushCue      = 1.716667f;',
        '    inline constexpr float LoaderEmptyClosed       = 1.716667f;',
        '    inline constexpr float LoaderEmptyEndCue       = 1.766667f;',
        '    inline constexpr float LoaderContacts[] = {',
        '        0.8635f, 0.9286f, 0.9735f, 1.0091f, 1.0391f, 1.0655f, 1.0989f',
        '    };',
        '',
        '    inline float LoaderFirstContact(int32 Count)',
        '    {',
        '        return LoaderContacts[7 - FMath::Clamp(Count, 1, 7)];',
        '    }',
        '',
        '    inline float LoaderRelease(int32 Count)',
        '    {',
        '        return Count > 0 ? LoaderEmptyClosed : CycleClosed;',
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
    for i in range(0, len(all_foley_keys), 4):
        chunk = ', '.join(f'TEXT("{k}")' for k in all_foley_keys[i:i + 4])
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
    hdr = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'M870MW19Assets.h'
    hdr.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_HEADER {hdr} ({len(all_foley_keys)} foley sounds, {len(all_clips)} clips)', flush=True)


if __name__ == '__main__':
    main()
