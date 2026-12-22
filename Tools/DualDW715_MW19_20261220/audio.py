"""Build synced 48 kHz stereo PCM audio tracks for Dual DW715 1.0x FullSet & 0.5x SlowMo review videos.

Uses authentic MW2019 c_akimbo_357 Foley (.ogg) + project-approved DW715 mechanical WAVs
(S_DW715_SingleSeat, S_DW715_Hammer, S_DW715_Holster, S_DW715_cement_01..02, S_Revolver_Swing/Hit).
"""
from pathlib import Path
import subprocess
import wave
import numpy as np
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
AUDIO_SRC = WORK / "Audio" / "Source"
AUDIO_OUT = WORK / "Audio" / "Mixed"
AUDIO_OUT.mkdir(parents=True, exist_ok=True)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR = 48000

DW715_GAME_AUDIO = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DW715_Basilisk_20261219\GameR1\Audio")
CASE_DROP_AUDIO = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RevolverCaseDrop_20261219\Audio")
MOTION_AUDIO = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RevolverMotionAudio_20261219\Audio")

CUE_FILES = {
    "fire_357": AUDIO_SRC / "weap_cpapa_fire_plr_01.wav",
    "hammer": DW715_GAME_AUDIO / "S_DW715_Hammer.wav",
    "single_seat": DW715_GAME_AUDIO / "S_DW715_SingleSeat.wav",
    "holster": DW715_GAME_AUDIO / "S_DW715_Holster.wav",
    "draw_raise": AUDIO_SRC / "wfoly_pi_cpapa_charge_raise.ogg",
    "first_raise_start": AUDIO_SRC / "wfoly_pi_cpapa_first_raise_start.ogg",
    "first_raise_open": AUDIO_SRC / "wfoly_pi_cpapa_first_raise_cylinderopen_01.ogg",
    "first_raise_close": AUDIO_SRC / "wfoly_pi_cpapa_first_raise_cylinderclose_01.ogg",
    "first_raise_end": AUDIO_SRC / "wfoly_pi_cpapa_first_raise_end.ogg",
    "rel_start": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_start.ogg",
    "rel_open_r": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_cylinderopen_01.ogg",
    "rel_open_l": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_cylinderopen_01.ogg",
    "rel_shake": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_shake.ogg",
    "rel_ejector_r": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_ejectorrod_01.ogg",
    "rel_ejector_l": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_ejectorrod_01.ogg",
    "rel_shell_1": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_shelleject_01.ogg",
    "rel_shell_2": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_shelleject_02.ogg",
    "case_drop_1": CASE_DROP_AUDIO / "S_DW715_cement_01.wav",
    "case_drop_2": CASE_DROP_AUDIO / "S_DW715_cement_02.wav",
    "rel_speedloader": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_speedloader_01.ogg",
    "rel_arm_raise": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_arm.ogg",
    "rel_close": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_cylinderclose_01.ogg",
    "rel_end": AUDIO_SRC / "wfoly_pi_cpapa_charge_reload_fast_end.ogg",
    "inspect_1": AUDIO_SRC / "wfoly_pi_cpapa_inspect_01.ogg",
    "inspect_2": AUDIO_SRC / "wfoly_pi_cpapa_inspect_02.ogg",
    "inspect_3": AUDIO_SRC / "wfoly_pi_cpapa_inspect_03.ogg",
    "inspect_4": AUDIO_SRC / "wfoly_pi_cpapa_inspect_04.ogg",
    "melee_swing_1": MOTION_AUDIO / "S_Revolver_Swing1.wav",
    "melee_swing_2": MOTION_AUDIO / "S_Revolver_Swing2.wav",
    "melee_hit_1": MOTION_AUDIO / "S_Revolver_Hit1.wav",
    "melee_hit_2": MOTION_AUDIO / "S_Revolver_Hit2.wav",
}

_WAV_CACHE = {}


def load_mono_f32(path: Path) -> np.ndarray:
    """Decode any WAV/OGG cleanly into 48 kHz mono float32 normalized within [-1, 1]."""
    key = str(path)
    if key in _WAV_CACHE:
        return _WAV_CACHE[key]
    assert path.exists(), f"Missing audio source: {path}"
    cmd = [FFMPEG, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    arr = np.frombuffer(proc.stdout, dtype=np.float32).copy()
    pk = float(np.max(np.abs(arr))) if len(arr) else 1.0
    if pk > 1e-4:
        arr = arr * min(1.0, 0.90 / pk)
    _WAV_CACHE[key] = arr
    return arr


def mix_stereo(duration_s: float, cue_list, out_wav: Path):
    """Mix (time_s, cue_name, pan[-1..+1], gain) into a crisp soft-limited 48 kHz stereo 16-bit WAV."""
    n_samp = int(round(duration_s * SR)) + SR // 4
    buf = np.zeros((n_samp, 2), dtype=np.float64)
    for t_s, cname, pan, gain in cue_list:
        sig = load_mono_f32(CUE_FILES[cname])
        i0 = int(round(t_s * SR))
        if i0 < 0 or i0 >= n_samp:
            continue
        i1 = min(n_samp, i0 + len(sig))
        seg = sig[: i1 - i0].astype(np.float64) * gain
        # Constant-power stereo pan (-1 = left, +1 = right)
        ang = (np.clip(pan, -1.0, 1.0) + 1.0) * (np.pi * 0.25)
        buf[i0:i1, 0] += seg * np.cos(ang)
        buf[i0:i1, 1] += seg * np.sin(ang)

    # Gentle soft-clip mastering limiter (zero harsh digital clipping!)
    pk = float(np.max(np.abs(buf)))
    if pk > 0.92:
        buf = np.tanh(buf * (0.95 / max(pk, 1.0)) * 1.18) * 0.92
    pcm = np.clip(buf * 32767.0, -32767.0, 32767.0).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Mixed 48kHz stereo WAV ({duration_s:.2f}s, {len(cue_list)} cues) -> {out_wav}")


def build_all_audio():
    import sys
    sys.path.insert(0, str(HERE))
    import timeline as TL
    _, tl = TL.build_timeline()

    # 1. FullSet 1.0x stereo audio
    wav_1x = AUDIO_OUT / "DualDW715_FullSet_1x.wav"
    mix_stereo(tl["duration_s"], tl["cues"], wav_1x)

    # 2. SlowMo 0.5x stereo audio (remap each source cue inside SlowMo windows at 2x elapsed time, unpitched!)
    slow_cues = []
    tot_slow = 0.0
    for sm in tl["slow_marks"]:
        t_lo = sm["lo"] / TL.FPS
        t_hi = sm["hi"] / TL.FPS
        for t_s, cname, pan, gain in tl["cues"]:
            if t_lo <= t_s < t_hi:
                slow_t = sm["slow_t"] + (t_s - t_lo) * 2.0
                slow_cues.append((slow_t, cname, pan, gain * 0.92))
        tot_slow = sm["slow_t"] + sm["dur"]
    wav_05x = AUDIO_OUT / "DualDW715_SlowMo_05x.wav"
    mix_stereo(tot_slow, slow_cues, wav_05x)
    return wav_1x, wav_05x


if __name__ == "__main__":
    build_all_audio()
