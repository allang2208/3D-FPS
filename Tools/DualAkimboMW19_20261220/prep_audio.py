"""Prepare normalized 48 kHz 16-bit PCM WAVs from MW2019 dual-1911 mechanical Foley for UE5 SoundWave import."""
from pathlib import Path
import json
import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
SRC_AUDIO = PROJECT / "Work/Dual1911_MW19_20261220/Audio/Source"
OUT_AUDIO = WORK / "Export/Audio"
OUT_AUDIO.mkdir(parents=True, exist_ok=True)

# Selected 14 clean MW19 mechanical/cloth Foley cues for hybrid dual-pistol audio system
# (Approved original firing sounds S_N9_Fire, S_PitViper2011_Fire, S_DE50_Fire, G18X13Audio are kept 100% intact!)
SELECTED = [
    ("S_MW19Akimbo_Raise",                   "wfoly_pi_mike1911_raise.wav",                        0.72),
    ("S_MW19Akimbo_FirstRaiseLift",          "wfoly_pi_mike1911_first_raise_lift.wav",             0.72),
    ("S_MW19Akimbo_FirstRaiseSlidePull",     "wfoly_pi_mike1911_first_raise_slide_pull.wav",       0.86),
    ("S_MW19Akimbo_FirstRaiseSlideRelease",  "wfoly_pi_mike1911_first_raise_slide_release.wav",    0.88),
    ("S_MW19Akimbo_FirstRaiseChamberEnd",    "wfoly_pi_mike1911_first_raise_chamber_end.wav",      0.72),
    ("S_MW19Akimbo_ReloadLiftR",             "wfoly_pi_mike1911_reload_empty_lift.wav",            0.68),
    ("S_MW19Akimbo_ReloadLiftL",      "wfoly_pi_mike1911_fast_reload_empty_lift.wav",       0.68),
    ("S_MW19Akimbo_MagOutR",          "wfoly_pi_mike1911_reload_empty_magout_01.wav",       0.78),
    ("S_MW19Akimbo_MagOutL",          "wfoly_pi_mike1911_fast_reload_empty_magout_01.wav",  0.78),
    ("S_MW19Akimbo_MagInR",           "wfoly_pi_mike1911_reload_empty_magin_v2_01.wav",     0.80),
    ("S_MW19Akimbo_MagSeatR",         "wfoly_pi_mike1911_reload_empty_magin_v2_02.wav",     0.82),
    ("S_MW19Akimbo_MagInL",           "wfoly_pi_mike1911_fast_reload_magin_01.wav",         0.80),
    ("S_MW19Akimbo_Chamber",          "wfoly_pi_mike1911_reload_empty_chamber_01.wav",      0.85),
    ("S_MW19Akimbo_ReloadEnd",        "wfoly_pi_mike1911_reload_end.wav",                   0.66),
    ("S_MW19Akimbo_ReloadEmptyEnd",   "wfoly_pi_mike1911_reload_empty_end.wav",             0.68),
    ("S_MW19Akimbo_Holster",          "wfoly_pi_mike1911_fast_reload_end.wav",              0.62),
    ("S_MW19Akimbo_Inspect01",        "wfoly_pi_mike1911_inspect_01.wav",                   0.70),
    ("S_MW19Akimbo_Inspect02",        "wfoly_pi_mike1911_inspect_02.wav",                   0.72),
    ("S_MW19Akimbo_Inspect03",        "wfoly_pi_mike1911_inspect_03.wav",                   0.72),
    ("S_MW19Akimbo_Inspect04",        "wfoly_pi_mike1911_inspect_04.wav",                   0.70),
]


def main():
    manifest = {}
    for asset_name, src_name, target_peak in SELECTED:
        src_p = SRC_AUDIO / src_name
        if not src_p.exists():
            raise FileNotFoundError(src_p)
        x, sr = sf.read(src_p, dtype="float32", always_2d=True)
        if sr != 48000:
            raise ValueError(f"Expected 48000Hz, got {sr}: {src_p}")
        # Convert to clean mono 48kHz 16-bit PCM (UE SoundWave standard for 2D/3D weapon mechanical replication!)
        mono = x.mean(axis=1)
        peak = float(np.abs(mono).max())
        if peak > 1e-5:
            # Gentle normalize up to target_peak without over-amplifying soft cloth (> 2.2x)
            gain = min(2.2, target_peak / peak) if peak < target_peak else (target_peak / peak)
            mono = np.clip(mono * gain, -0.98, 0.98)
        # 2ms anti-click edge fade
        fade = min(96, len(mono) // 8)
        if fade > 0:
            mono[:fade] *= np.linspace(0.0, 1.0, fade, dtype="float32")
            mono[-fade:] *= np.linspace(1.0, 0.0, fade, dtype="float32")
        dst_p = OUT_AUDIO / f"{asset_name}.wav"
        sf.write(dst_p, mono, 48000, subtype="PCM_16")
        manifest[asset_name] = dict(source=src_name, duration=round(len(mono) / 48000.0, 4), peak=round(float(np.abs(mono).max()), 3))
        print(f"  WAV {asset_name:30s}: {len(mono)/48000.0:.3f}s (peak={manifest[asset_name]['peak']:.3f})")
    (OUT_AUDIO / "audio_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"Prepared {len(manifest)} 48kHz mono PCM16 WAVs -> {OUT_AUDIO}")


if __name__ == "__main__":
    main()
