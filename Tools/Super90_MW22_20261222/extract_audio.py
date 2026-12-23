"""Extract authentic MW22 Expedite 12 (mg_iw9_mike1014, GMA 3582884045) + MW heavy melee (GMA 2459720887 / 3258297368)
48 kHz / 16-bit Stereo PCM WAVs for UE 5.8 import into /Game/Weapons/Super90_MW22_20261222/Audio/,
and generate Source/FPSGAME/Weapons/Super90MW22Assets.h as single source of truth for all timings, clips, and cues.

Audio policy (user-approved):
  - Gunfire (Normal & Suppressed): PRESERVE project-approved S_Super90_Fire_01~03 and ShotgunSuppressorAssets::SoundPath!
  - Speedloader Hardware Cues (Draw/Dock/Drive/Seat/Detach): REUSE resident Super90LoaderAudioReference WAVs,
    paired with MW22 Expedite 12 crisp bolt-release slap & turnover cues.
  - All Mechanical Foley (draw_first, draw, holster, ads_in, ads_out, last-shot bolt lock mech, disconnector,
    MatchSaverZ empty chamber load + bolt-release slap, weak-hand fast violin shell-in 01~05,
    8-stage inspect, 3-stage inspect_empty, heavy shotgun melee): 100% authentic 48 kHz modern metallic IW9 audio.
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
OUT_WORK = PRJ / "Work" / TOOL_DIR.name
AUDIO_OUT = OUT_WORK / "Audio"
AUDIO_OUT.mkdir(parents=True, exist_ok=True)

GMA_MW22 = Path(r"E:\SteamLibrary\steamapps\workshop\content\4000\3582884045\gmpublisher.gma")
GMA_M870 = Path(r"E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma")
GMA_BASE = Path(r"E:\SteamLibrary\steamapps\workshop\content\4000\2459720887\gmpublisher.gma")
FF = ff.get_ffmpeg_exe()
SR = 48000
P_REL = "sound/iw9/wpn/reloads/iw9_mike1014/"
P_WPN = "sound/iw9/wpn/sh_mike1014/"


def read_gma_index(path: Path):
    entries = {}
    with open(path, "rb") as f:
        assert f.read(4) == b"GMAD", f"Not a GMAD file: {path}"
        f.read(1 + 8 + 8)
        for _ in range(4):
            while f.read(1) != b"\x00":
                pass
        f.read(4)
        meta = []
        while True:
            idx = struct.unpack("<I", f.read(4))[0]
            if idx == 0:
                break
            nm = bytearray()
            while (b := f.read(1)) != b"\x00":
                nm.extend(b)
            size, _ = struct.unpack("<QI", f.read(12))
            meta.append((nm.decode("utf-8", "replace").lower(), size))
        off = f.tell()
        for nm, size in meta:
            entries[nm] = (off, size)
            off += size

    def get(name: str) -> bytes:
        o, sz = entries[name.lower()]
        with open(path, "rb") as f:
            f.seek(o)
            return f.read(sz)

    return get, entries


def decode_48k(raw: bytes):
    sha = hashlib.sha256(raw).hexdigest()
    try:
        y, hz = sf.read(BytesIO(raw), dtype="float32", always_2d=True)
        if hz != SR:
            g = gcd(SR, hz)
            y = resample_poly(y, SR // g, hz // g, axis=0)
    except Exception:
        p = subprocess.run(
            [FF, "-loglevel", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"],
            input=raw, capture_output=True, check=True,
        )
        y = np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    return y.astype("float32"), sha


FOLEY_SPECS = {
    # First equip (rack-check)
    "raise_first_raise":   ("MW22", P_REL + "p12_sh_mike1014_raise_first_raise.ogg",   0.82),
    "raise_first_charge":  ("MW22", P_REL + "p12_sh_mike1014_raise_first_charge.ogg",  0.88),
    "raise_first_grab":    ("MW22", P_REL + "p12_sh_mike1014_raise_first_grab.ogg",    0.82),
    "raise_first_end":     ("MW22", P_REL + "p12_sh_mike1014_raise_first_end.ogg",     0.80),
    # Draw / Holster
    "raise":               ("MW22", P_REL + "p12_sh_mike1014_raise.ogg",               0.82),
    "drop":                ("MW22", P_REL + "p12_sh_mike1014_drop.ogg",                0.82),
    # ADS up / down
    "ads_up":              ("MW22", "sound/reloads/iw8_oscar12/weap_sh_oscar12_ads_up.ogg",   0.74),
    "ads_down":            ("MW22", "sound/reloads/iw8_oscar12/weap_sh_oscar12_ads_down.ogg", 0.74),
    # Semi-auto mechanical accents (last-round bolt lock open + crisp FCG disconnector)
    "last_fire_mech":      ("MW22", P_WPN + "weap_mike1014_fire_plr_last_mech_01.ogg",       0.88),
    "disconnector":        ("MW22", P_WPN + "weap_mike1014_fcg_disconnector_plr_01.ogg",     0.76),
    # MatchSaverZ chamber-first empty reload + crisp bolt-release slap
    "empty_rotate":        ("MW22", P_REL + "p12_sh_mike1014_reload_fast_empty_chamber_start_rotate.ogg",      0.82),
    "empty_loadshell":     ("MW22", P_REL + "p12_sh_mike1014_reload_fast_empty_chamber_start_loadshell.ogg",   0.88),
    "bolt_release":        ("MW22", P_REL + "p12_sh_mike1014_reload_fast_empty_chamber_start_boltrelease.ogg", 0.92),
    "empty_start_rotate":  ("MW22", P_REL + "p12_sh_mike1014_reload_fast_empty_start_rotate.ogg",              0.80),
    "empty_start_load":    ("MW22", P_REL + "p12_sh_mike1014_reload_fast_empty_start_loadshell.ogg",           0.88),
    # Tactical weak-hand violin reload + 5 loop variations + crisp end
    "reload_start_rotate": ("MW22", P_REL + "p12_sh_mike1014_reload_fast_start_rotate.ogg",    0.82),
    "reload_start_load":   ("MW22", P_REL + "p12_sh_mike1014_reload_fast_start_loadshell.ogg", 0.88),
    "reload_loop_01":      ("MW22", P_REL + "p12_sh_mike1014_fast_loop_loadshell01.ogg",       0.88),
    "reload_loop_02":      ("MW22", P_REL + "p12_sh_mike1014_fast_loop_loadshell02.ogg",       0.88),
    "reload_loop_03":      ("MW22", P_REL + "p12_sh_mike1014_fast_loop_loadshell03.ogg",       0.88),
    "reload_loop_04":      ("MW22", P_REL + "p12_sh_mike1014_fast_loop_loadshell04.ogg",       0.88),
    "reload_loop_05":      ("MW22", P_REL + "p12_sh_mike1014_fast_loop_loadshell05.ogg",       0.88),
    "reload_end":          ("MW22", P_REL + "p12_sh_mike1014_reload_fast_end.ogg",             0.82),
    # 8-stage Inspect (brass-check + shell catch!)
    "inspect_01":          ("MW22", P_REL + "p12_sh_mike1014_inspect_raise.ogg",       0.82),
    "inspect_02":          ("MW22", P_REL + "p12_sh_mike1014_inspect_adjust.ogg",      0.82),
    "inspect_03":          ("MW22", P_REL + "p12_sh_mike1014_inspect_drop.ogg",        0.82),
    "inspect_04":          ("MW22", P_REL + "p12_sh_mike1014_inspect_shelleject.ogg",  0.88),
    "inspect_05":          ("MW22", P_REL + "p12_sh_mike1014_inspect_turn.ogg",        0.82),
    "inspect_06":          ("MW22", P_REL + "p12_sh_mike1014_inspect_boltpull.ogg",    0.88),
    "inspect_07":          ("MW22", P_REL + "p12_sh_mike1014_inspect_charge.ogg",      0.88),
    "inspect_08":          ("MW22", P_REL + "p12_sh_mike1014_inspect_end.ogg",         0.82),
    # 3-stage Inspect Empty (open bolt)
    "inspect_empty_01":    ("MW22", P_REL + "p12_sh_mike1014_inspect_empty_raise.ogg",  0.82),
    "inspect_empty_02":    ("MW22", P_REL + "p12_sh_mike1014_inspect_empty_adjust.ogg", 0.82),
    "inspect_empty_03":    ("MW22", P_REL + "p12_sh_mike1014_inspect_empty_end.ogg",    0.82),
    # Heavy shotgun melee miss & flesh impact
    "MW_Melee_Miss_Heavy":  ("BASE", "sound/viper/shared/melee/melee_attack_gun_lrg_plr_01.wav",     0.82),
    "MW_Melee_Flesh_Heavy": ("M870", "sound/weapons/cod2019/melee/default/melee_hit_flesh_01.ogg",   0.86),
}


def main():
    getters = {
        "MW22": read_gma_index(GMA_MW22)[0],
        "M870": read_gma_index(GMA_M870)[0],
        "BASE": read_gma_index(GMA_BASE)[0],
    }

    manifest = {"sample_rate": SR, "sounds": []}
    for key in sorted(FOLEY_SPECS.keys()):
        tag, fpath, ptgt = FOLEY_SPECS[key]
        raw = getters[tag](fpath)
        y, sha = decode_48k(raw)
        fade = min(192, len(y))
        if fade > 1:
            y = y.copy()
            y[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
        pk = float(np.max(np.abs(y)))
        if pk > 1e-5:
            gain = min(4.5, ptgt / pk) if pk < ptgt else (ptgt / pk)
            y = np.clip(y * gain, -0.98, 0.98)
        asset_name = f"S_Super90_MW22_{key}"
        wav_path = AUDIO_OUT / f"{asset_name}.wav"
        sf.write(str(wav_path), y, SR, subtype="PCM_16")
        manifest["sounds"].append(dict(
            key=key,
            asset_name=asset_name,
            ue_path=f"/Game/Weapons/Super90_MW22_20261222/Audio/{asset_name}",
            wav=str(wav_path),
            package=tag,
            source_file=fpath,
            source_sha256=sha,
            duration=round(len(y) / float(SR), 4),
        ))

    (OUT_WORK / "audio_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"SUPER90_EXTRACTED_AUDIO count={len(manifest['sounds'])} -> {AUDIO_OUT}", flush=True)

    # Exact IW9 embedded event timings (cycle * duration) for role cues
    # draw_first (58f = 1.900s), draw (41f = 1.333s), holster (22f = 0.700s),
    # ads_in (11f = 0.333s), ads_out (21f = 0.667s), inspect (236f = 7.833s), inspect_empty (120f = 3.967s)
    role_events = {
        "draw_first": [
            (0.000000, "raise_first_raise",  0.940),
            (0.266667, "raise_first_charge", 1.040),
            (0.333333, "raise_first_grab",   0.920),
            (0.700000, "raise_first_end",    0.920),
        ],
        "draw": [
            (0.000000, "raise", 0.920),
        ],
        "holster": [
            (0.000000, "drop", 0.920),
        ],
        "ads_in": [
            (0.066667, "ads_up", 0.860),
        ],
        "ads_out": [
            (0.066667, "ads_down", 0.860),
        ],
        "inspect": [
            (0.033333, "inspect_01", 0.940),
            (0.833333, "inspect_02", 0.940),
            (2.500000, "inspect_03", 0.940),
            (3.333333, "inspect_04", 1.000),
            (5.500000, "inspect_05", 0.940),
            (5.733333, "inspect_06", 1.000),
            (6.066667, "inspect_07", 1.000),
            (6.566667, "inspect_08", 0.940),
        ],
        "inspect_empty": [
            (0.000000, "inspect_empty_01", 0.940),
            (0.766667, "inspect_empty_02", 0.940),
            (2.500000, "inspect_empty_03", 0.940),
        ],
        "melee_miss_01": [
            (0.000000, "MW_Melee_Miss_Heavy", 0.960),
        ],
        "melee_hit_01": [
            (0.000000, "MW_Melee_Flesh_Heavy", 1.000),
        ],
    }

    all_foley_keys = sorted(FOLEY_SPECS.keys())
    all_clips = [
        "draw_first", "draw", "holster",
        "idle", "aim_idle", "ads_in", "ads_out",
        "fire", "fire_ads", "fire_last", "bolt_cycle",
        "reload", "reload_empty",
        "loader_normal", "loader_empty",
        "inspect", "inspect_empty",
        "melee_miss_01", "melee_hit_01",
        "walk_loop", "jog_loop", "jog_out",
        "sprint_in", "sprint_loop", "sprint_out",
        "super_sprint_in", "super_sprint_loop", "super_sprint_out",
    ]

    lines = [
        "// Generated by Tools/Super90_MW22_20261222/extract_audio.py from MW22 Expedite 12 (mg_iw9_mike1014) + MatchSaverZ + COD R6 Speedloader.",
        "#pragma once",
        "#include \"CoreMinimal.h\"",
        "",
        "namespace Super90MW22Assets",
        "{",
        "    inline constexpr const TCHAR* Root = TEXT(\"/Game/Weapons/Super90_MW22_20261222\");",
        "    inline constexpr const TCHAR* MeshPath = TEXT(\"/Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny.SK_Super90_MW19_Manny\");",
        "    inline constexpr const TCHAR* SpeedloaderPropsPath    = TEXT(\"/Game/Weapons/Super90_MW22_20261222/Speedloader/SK_Super90_Speedloader_Hero.SK_Super90_Speedloader_Hero\");",
        "    inline constexpr const TCHAR* SpeedloaderGuidePath    = TEXT(\"/Game/Weapons/Super90_MW22_20261222/Speedloader/SM_Super90_LoaderGuide_Hero.SM_Super90_LoaderGuide_Hero\");",
        "    inline constexpr const TCHAR* SpeedloaderDropMeshPath = TEXT(\"/Game/Weapons/M870_MW19_20261222/Speedloader/SM_M870_Speedloader_Dropped.SM_M870_Speedloader_Dropped\");",
        "    inline constexpr const TCHAR* MatchSaverShellMaterial = TEXT(\"12gauge_mounted\");",
        "",
        "    inline bool SupportsDefinition(const FString& Definition)",
        "    {",
        "        return Definition == TEXT(\"ue_super90\");",
        "    }",
        "",
        "    inline FString AnimationPath(const TCHAR* ClipName)",
        "    {",
        "        return FString::Printf(TEXT(\"%s/Animations/A_Super90_MW22_%s.A_Super90_MW22_%s\"), Root, ClipName, ClipName);",
        "    }",
        "",
        "    inline FString GripRefPath(const TCHAR* GripFamily)",
        "    {",
        "        return FString::Printf(TEXT(\"%s/Grips/A_Super90_MW22_grip_%s.A_Super90_MW22_grip_%s\"), Root, GripFamily, GripFamily);",
        "    }",
        "",
        "    inline FString SoundPath(const TCHAR* Key)",
        "    {",
        "        return FString::Printf(TEXT(\"%s/Audio/S_Super90_MW22_%s.S_Super90_MW22_%s\"), Root, Key, Key);",
        "    }",
        "",
        "    // -------------------------------------------------------------------------",
        "    // 1. Semi-Auto Firing & Standalone Bolt-Release Slap (60 Hz source seconds)",
        "    // -------------------------------------------------------------------------",
        "    inline constexpr float CycleBoltReleaseCue = 18.f / 60.f;  // 0.300000s (left hand slaps WPN_BoltCatch)",
        "    inline constexpr float CycleClosed         = 20.f / 60.f;  // 0.333333s (WPN_bolt slams closed into battery)",
        "",
        "    // -------------------------------------------------------------------------",
        "    // 2. Weak-Hand Violin Single-Shell Reload (60 Hz source seconds, shared by 1P/3P/Server)",
        "    //    Tactical (`reload`): reload_start_fast (42f) + 6*reload_loop_fast (38f) + reload_end_fast (72f) = 342f (5.700s).",
        "    //    Empty (`reload_empty`, John Wick MatchSaverZ): reload_empty_chamber_fast (72f, flicks 12gauge_mounted",
        "    //      into open port @ 44f & slaps WPN_BoltCatch closed @ 66f!) -> reload_empty_start_fast (46f, shell #2 @ 108f)",
        "    //      -> 5*reload_loop_fast (38f each) -> reload_end_fast (72f) = 380f (6.333s).",
        "    // -------------------------------------------------------------------------",
        "    inline constexpr float LoopStep           = 38.f / 60.f;   // 0.633333s per tube shell",
        "",
        "    // Tactical (bolt closed)",
        "    inline constexpr float TacStartFrames     = 42.f / 60.f;   // 0.700000s",
        "    inline constexpr float TacInsert          = 30.f / 60.f;   // 0.500000s (shell #1 seats)",
        "    inline constexpr float TacTailBegin       = 270.f / 60.f;  // 4.500000s (42 + 6*38)",
        "    inline constexpr float SingleReload       = 114.f / 60.f;  // 1.900000s (1-shell tac reference)",
        "",
        "    // Empty (John Wick MatchSaverZ chamber-first -> bolt slap -> bottom violin tube)",
        "    inline constexpr float EmptyMatchSaverHideBegin = 24.f / 60.f;  // 0.400000s (fingers flick red shell off MatchSaverZ)",
        "    inline constexpr float EmptyInsert        = 44.f / 60.f;   // 0.733333s (shell #1 chambers via ejection port)",
        "    inline constexpr float EmptyBoltCue       = 60.f / 60.f;   // 1.000000s (left hand slaps WPN_BoltCatch)",
        "    inline constexpr float EmptyBoltClosed    = 66.f / 60.f;   // 1.100000s (WPN_bolt slams closed! NeedsCycle -> 0)",
        "    inline constexpr float EmptyChamberFrames = 72.f / 60.f;   // 1.200000s (end of MatchSaverZ chamber segment)",
        "    inline constexpr float EmptySecondInsert  = 108.f / 60.f;  // 1.800000s (shell #2 into bottom tube)",
        "    inline constexpr float EmptyStartFrames   = 118.f / 60.f;  // 1.966667s (72 + 46)",
        "    inline constexpr float EmptyTailBegin     = 308.f / 60.f;  // 5.133333s (72 + 46 + 5*38)",
        "    inline constexpr float FullReload         = 380.f / 60.f;  // 6.333333s (7-shell empty reference)",
        "",
        "    inline float TailBeginFor(bool bEmpty) { return bEmpty ? EmptyTailBegin : TacTailBegin; }",
        "",
        "    inline float ShellContact(int32 Index, bool bEmpty)",
        "    {",
        "        if (!bEmpty) return TacInsert + Index * LoopStep;",
        "        return Index <= 0 ? EmptyInsert : (EmptySecondInsert + (Index - 1) * LoopStep);",
        "    }",
        "",
        "    inline float TailForCount(int32 Count, bool bEmpty)",
        "    {",
        "        if (Count <= 0) return 0.f;",
        "        if (!bEmpty) return TacStartFrames + (Count - 1) * LoopStep;",
        "        return Count == 1 ? EmptyChamberFrames : (EmptyStartFrames + (Count - 2) * LoopStep);",
        "    }",
        "",
        "    inline float FeedClipTime(float Time, float Tail, float Length, bool bEmpty)",
        "    {",
        "        const float TailStart = TailBeginFor(bEmpty);",
        "        if (Time >= Tail) return FMath::Min(Length, TailStart + Time - Tail);",
        "        if (Time >= TailStart) return TailStart - LoopStep + FMath::Fmod(Time - TailStart, LoopStep);",
        "        return FMath::Min(Time, Length);",
        "    }",
        "",
        "    // -------------------------------------------------------------------------",
        "    // 3. Tubular Speedloader R6 (COD Kinetic Punch + Hero 4K PBR Physical Drop + Bolt Slap)",
        "    //    loader_normal (108f = 1.8000s), loader_empty (126f = 2.1000s).",
        "    //    Physical spent tube handover at exact f=74 (1.2333s) -> SM_M870_Speedloader_Dropped (+0 MB VRAM).",
        "    //    loader_empty finishes with a crisp left-hand WPN_BoltCatch slap @ f=96 -> bolt closed @ f=98 (NO pump!).",
        "    // -------------------------------------------------------------------------",
        "    inline constexpr float LoaderNormalReference   = 108.f / 60.f;  // 1.800000s",
        "    inline constexpr float LoaderEmptyReference    = 126.f / 60.f;  // 2.100000s",
        "    inline constexpr float LoaderPropsVisibleBegin = 14.f / 60.f;   // 0.233333s",
        "    inline constexpr float LoaderDropRelease       = 74.f / 60.f;   // 1.233333s Handover to SM_M870_Speedloader_Dropped",
        "    inline constexpr float LoaderPropsVisibleEnd   = LoaderDropRelease;",
        "    inline constexpr float LoaderDrawCue           = 16.f / 60.f;   // 0.266667s",
        "    inline constexpr float LoaderDock              = 43.f / 60.f;   // 0.716667s",
        "    inline constexpr float LoaderDockCue           = 42.f / 60.f;   // 0.700000s",
        "    inline constexpr float LoaderDriveCue          = 48.f / 60.f;   // 0.800000s",
        "    inline constexpr float LoaderSeatCue           = 62.f / 60.f;   // 1.033333s",
        "    inline constexpr float LoaderLastContact       = 63.f / 60.f;   // 1.050000s Atomic 7-shell commit at 3f CLUNK",
        "    inline constexpr float LoaderDetachCue         = 66.f / 60.f;   // 1.100000s",
        "    inline constexpr float LoaderTurnoverCue       = 76.f / 60.f;   // 1.266667s",
        "    inline constexpr float LoaderEmptyBoltCue      = 96.f / 60.f;   // 1.600000s Left palm slaps WPN_BoltCatch",
        "    inline constexpr float LoaderEmptyClosed       = 98.f / 60.f;   // 1.633333s WPN_bolt slams closed!",
        "    inline constexpr float LoaderContacts[] = {",
        "        0.8569f, 0.9069f, 0.9436f, 0.9746f, 1.0020f, 1.0269f, 1.0500f",
        "    };",
        "",
        "    inline float LoaderFirstContact(int32 Count)",
        "    {",
        "        return LoaderContacts[7 - FMath::Clamp(Count, 1, 7)];",
        "    }",
        "",
        "    inline float LoaderRelease(int32 Count)",
        "    {",
        "        return Count > 0 ? LoaderEmptyClosed : CycleClosed;",
        "    }",
        "",
        "    struct FCueEntry { float Seconds; const TCHAR* Key; float Gain; };",
        "",
        "    inline TArray<FCueEntry> CueEntries(const FString& Role)",
        "    {",
    ]
    for role, evs in role_events.items():
        items = ", ".join(f'{{{t:.6f}f, TEXT("{k}"), {g:.3f}f}}' for t, k, g in evs)
        lines.append(f'        if (Role == TEXT("{role}")) return {{{items}}};')
    lines += [
        "        return {};",
        "    }",
        "",
        "    inline TArray<const TCHAR*> AllPreloadSoundKeys()",
        "    {",
        "        return {",
    ]
    for i in range(0, len(all_foley_keys), 4):
        chunk = ", ".join(f'TEXT("{k}")' for k in all_foley_keys[i:i+4])
        lines.append(f"            {chunk},")
    lines += [
        "        };",
        "    }",
        "",
        "    inline TArray<const TCHAR*> AllClipNames()",
        "    {",
        "        return {",
    ]
    for i in range(0, len(all_clips), 5):
        chunk = ", ".join(f'TEXT("{c}")' for c in all_clips[i:i+5])
        lines.append(f"            {chunk},")
    lines += [
        "        };",
        "    }",
        "}",
        "",
    ]

    hdr = PRJ / "Source/FPSGAME/Weapons/Super90MW22Assets.h"
    hdr.write_text("\n".join(lines), encoding="utf8")
    print(f"GENERATED {hdr} ({len(all_foley_keys)} foley keys, {len(all_clips)} clips)", flush=True)


if __name__ == "__main__":
    main()
