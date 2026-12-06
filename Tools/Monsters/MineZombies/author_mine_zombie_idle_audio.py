"""Author down-pitched, de-honked, lower-cadence idle loop variants for the 4 MineZombies.

Derives cleanly from the existing S_Humanoid_Idle.wav and its retained OpenGameArt CC0
source recordings (Ogrebane monster-6.wav + StarNinjas monster.8.ogg) without modifying
the shared HumanoidAudioV1 assets used by Nurse/Staff/Fat/Mutant3 zombies.

Outputs 48 kHz / 24-bit Mono PCM seamless loops + A/B preview + provenance.json into:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/Audio/OptimizedIdle_V1/
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from typing import Dict, Any, List, Tuple

import imageio_ffmpeg
import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
SHARED_ROOT = PROJECT_ROOT / "SourceAssets/SharedHumanoidAudio20261016"
SOURCES_DIR = SHARED_ROOT / "Sources"
ORIG_IDLE_WAV = SHARED_ROOT / "Audio/S_Humanoid_Idle.wav"

OUT_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/Audio/OptimizedIdle_V1")
MASTERS_DIR = OUT_ROOT / "Masters"
VARIANTS_DIR = OUT_ROOT / "Variants"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_mono_48k(path: Path) -> np.ndarray:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    res = subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"],
        check=True,
        capture_output=True,
    )
    return np.frombuffer(res.stdout, dtype="<f4").astype(np.float64)


def varispeed_pitch_down(x: np.ndarray, rate: float) -> np.ndarray:
    """Band-limited polyphase varispeed (rate < 1.0 lowers pitch & stretches duration)."""
    ratio = Fraction(1.0 / rate).limit_denominator(180)
    return signal.resample_poly(x, ratio.numerator, ratio.denominator).astype(np.float64)


def peaking_biquad_sos(f0: float, gain_db: float, q: float, fs: int = SR) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / fs
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b0 = 1.0 + alpha * a
    b1 = -2.0 * cw
    b2 = 1.0 - alpha * a
    a0 = 1.0 + alpha / a
    a1 = -2.0 * cw
    a2 = 1.0 - alpha / a
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def lowshelf_biquad_sos(f0: float, gain_db: float, slope: float = 0.85, fs: int = SR) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / fs
    cw = math.cos(w0)
    sw = math.sin(w0)
    alpha = (sw / 2.0) * math.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    two_sqrt_a_alpha = 2.0 * math.sqrt(a) * alpha
    b0 = a * ((a + 1.0) - (a - 1.0) * cw + two_sqrt_a_alpha)
    b1 = 2.0 * a * ((a - 1.0) - (a + 1.0) * cw)
    b2 = a * ((a + 1.0) - (a - 1.0) * cw - two_sqrt_a_alpha)
    a0 = (a + 1.0) + (a - 1.0) * cw + two_sqrt_a_alpha
    a1 = -2.0 * ((a - 1.0) + (a + 1.0) * cw)
    a2 = (a + 1.0) + (a - 1.0) * cw - two_sqrt_a_alpha
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def apply_zero_phase_sos(x: np.ndarray, sos: np.ndarray) -> np.ndarray:
    if len(x) < 32:
        return x
    return signal.sosfiltfilt(sos, x).astype(np.float64)


def gentle_rms_compressor(x: np.ndarray, thresh_db: float = -12.0, ratio: float = 2.2) -> np.ndarray:
    """Transparent slow RMS compressor (tames isolated vocal spikes without harmonic distortion)."""
    win = int(0.06 * SR)
    env = np.sqrt(np.convolve(x * x, np.ones(win) / win, mode="same") + 1e-12)
    env = apply_zero_phase_sos(env, signal.butter(2, 12.0, btype="lowpass", fs=SR, output="sos"))
    env = np.maximum(env, 1e-9)
    env_db = 20.0 * np.log10(env)
    over = np.maximum(0.0, env_db - thresh_db)
    gr_db = -over * (1.0 - 1.0 / ratio)
    return x * (10.0 ** (gr_db / 20.0))


def smooth_envelope(n: int, attack_s: float, release_s: float) -> np.ndarray:
    env = np.ones(n, dtype=np.float64)
    na = min(n // 2, int(round(attack_s * SR)))
    nr = min(n // 2, int(round(release_s * SR)))
    if na > 1:
        env[:na] = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, na))
    if nr > 1:
        env[-nr:] = 0.5 + 0.5 * np.cos(np.linspace(0.0, math.pi, nr))
    return env


def place_add(buf: np.ndarray, clip: np.ndarray, start_s: float, gain: float) -> None:
    i0 = int(round(start_s * SR))
    if i0 >= len(buf):
        return
    n = min(len(clip), len(buf) - i0)
    if n > 0:
        buf[i0 : i0 + n] += clip[:n] * gain


def seamless_fold_equal_power(x: np.ndarray, xfade_s: float) -> np.ndarray:
    xf = int(round(xfade_s * SR))
    if xf <= 0 or len(x) <= xf * 2 + 32:
        return x
    body = x[:-xf].copy()
    tail = x[-xf:]
    t = np.linspace(0.0, math.pi * 0.5, xf, dtype=np.float64)
    body[:xf] = body[:xf] * np.sin(t) + tail * np.cos(t)
    return body


def unit(x: np.ndarray) -> np.ndarray:
    return x / max(1e-9, float(np.max(np.abs(x))))


def eq_and_fold_and_level(
    unfolded: np.ndarray,
    *,
    xfade_s: float,
    hp_hz: float,
    lp_hz: float,
    dehonk_hz: float,
    dehonk_db: float,
    chest_hz: float,
    chest_db: float,
    target_rms_dbfs: float,
    peak_ceiling_dbfs: float,
) -> np.ndarray:
    """Apply zero-phase EQ BEFORE seamless loop fold so loop boundary stays exact zero-click."""
    x = unfolded - np.mean(unfolded)
    x = apply_zero_phase_sos(x, signal.butter(3, hp_hz, btype="highpass", fs=SR, output="sos"))
    x = apply_zero_phase_sos(x, signal.butter(3, lp_hz, btype="lowpass", fs=SR, output="sos"))
    x = apply_zero_phase_sos(x, peaking_biquad_sos(dehonk_hz, dehonk_db * 0.5, q=1.25))
    x = apply_zero_phase_sos(x, lowshelf_biquad_sos(chest_hz, chest_db * 0.5, slope=0.85))
    x = x * smooth_envelope(len(x), 0.04, 0.04)

    looped = seamless_fold_equal_power(x, xfade_s)
    looped -= np.mean(looped)

    # Smooth transparent RMS leveling + ceiling
    cur_rms = float(np.sqrt(np.mean(looped * looped)) + 1e-12)
    target_rms = 10.0 ** (target_rms_dbfs / 20.0)
    peak_ceil = 10.0 ** (peak_ceiling_dbfs / 20.0)
    gain = target_rms / cur_rms
    cur_peak = float(np.max(np.abs(looped)) + 1e-12)
    if cur_peak * gain > peak_ceil:
        gain = peak_ceil / cur_peak
    looped = np.clip(looped * gain, -peak_ceil, peak_ceil)
    return looped


def analyze_wav(x: np.ndarray) -> Dict[str, Any]:
    peak_db = 20.0 * math.log10(float(np.max(np.abs(x))) + 1e-12)
    rms_db = 20.0 * math.log10(float(np.sqrt(np.mean(x * x))) + 1e-12)
    step = int(SR * 0.20)
    frame_rms = [float(np.sqrt(np.mean(x[i : i + step] ** 2)) + 1e-12) for i in range(0, len(x) - step + 1, step)]
    frame_rms_sorted = sorted(frame_rms, reverse=True)
    top_n = max(1, len(frame_rms_sorted) // 4)
    active_rms_db = 20.0 * math.log10(float(np.mean(frame_rms_sorted[:top_n])))
    quiet_rms_db = 20.0 * math.log10(float(np.percentile(frame_rms, 25)))

    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    tot = float(spec.sum()) + 1e-18
    med_hz = float(freqs[np.searchsorted(np.cumsum(spec), 0.5 * tot)])
    bands = {}
    for lo, hi in [(0, 80), (80, 180), (180, 350), (350, 700), (700, 1500), (1500, 6000)]:
        bands[f"{lo}-{hi}Hz"] = round(100.0 * float(spec[(freqs >= lo) & (freqs < hi)].sum()) / tot, 1)

    seam_delta = float(abs(x[0] - x[-1]))
    return {
        "duration_s": round(len(x) / SR, 3),
        "peak_dbfs": round(peak_db, 2),
        "rms_dbfs": round(rms_db, 2),
        "active_phrase_rms_dbfs": round(active_rms_db, 2),
        "quiet_gap_rms_dbfs": round(quiet_rms_db, 2),
        "median_freq_hz": round(med_hz, 1),
        "seam_sample_delta": round(seam_delta, 6),
        "bands_pct": bands,
    }


def build_raw_source_variant(
    raw_m6: np.ndarray,
    raw_m8: np.ndarray,
    *,
    rate_p1: float,
    rate_p2: float,
    total_dur_s: float,
    xfade_s: float,
    p1_at_s: float,
    p2_at_s: float,
    p2_gain: float,
    hp_hz: float,
    lp_hz: float,
    dehonk_hz: float,
    dehonk_db: float,
    chest_hz: float,
    chest_db: float,
    target_rms_dbfs: float,
    peak_ceiling_dbfs: float,
    seed: int,
) -> np.ndarray:
    seg1 = raw_m6[int(0.04 * SR) : int(0.94 * SR)]
    seg2 = raw_m8[int(0.18 * SR) : int(1.36 * SR)]

    p1 = varispeed_pitch_down(seg1, rate_p1)
    p1 = gentle_rms_compressor(unit(p1), thresh_db=-14.0, ratio=2.4)
    p1 = unit(p1) * smooth_envelope(len(p1), 0.30, 0.65)

    p2 = varispeed_pitch_down(seg2, rate_p2)
    p2 = gentle_rms_compressor(unit(p2), thresh_db=-14.0, ratio=2.4)
    p2 = unit(p2) * smooth_envelope(len(p2), 0.36, 0.72)

    buf = np.zeros(int(round((total_dur_s + xfade_s) * SR)), dtype=np.float64)
    place_add(buf, p1, p1_at_s, 1.00)
    place_add(buf, p2, p2_at_s, p2_gain)

    # Whisper-soft low organic chest-breath floor (~ -54 dBFS) — zero static hiss
    rng = np.random.default_rng(seed)
    t = np.arange(len(buf)) / SR
    breath = rng.normal(0.0, 1.0, len(buf))
    breath = unit(apply_zero_phase_sos(breath, signal.butter(2, [70.0, 240.0], btype="bandpass", fs=SR, output="sos")))
    breath_mod = 0.55 + 0.45 * np.sin(2.0 * math.pi * t / (total_dur_s * 0.5)) ** 2
    buf += breath * breath_mod * 0.008

    return eq_and_fold_and_level(
        buf,
        xfade_s=xfade_s,
        hp_hz=hp_hz,
        lp_hz=lp_hz,
        dehonk_hz=dehonk_hz,
        dehonk_db=dehonk_db,
        chest_hz=chest_hz,
        chest_db=chest_db,
        target_rms_dbfs=target_rms_dbfs,
        peak_ceiling_dbfs=peak_ceiling_dbfs,
    )


def build_direct_downpitch_variant(orig_idle: np.ndarray) -> np.ndarray:
    """Closest to existing S_Humanoid_Idle: polyphase 0.70x down-pitch (-6.2 semitones) + cleanup."""
    pitched = varispeed_pitch_down(orig_idle, 0.70)  # 3.80s -> ~5.43s, 407 Hz -> ~285 Hz
    pitched = pitched * smooth_envelope(len(pitched), 0.25, 0.48)

    # Gently attenuate old synthetic static bed in quiet regions
    win = int(0.08 * SR)
    rms_env = np.sqrt(np.convolve(pitched * pitched, np.ones(win) / win, mode="same") + 1e-12)
    thresh = 10.0 ** (-30.0 / 20.0)
    gate = np.clip((rms_env / thresh) ** 1.15, 0.14, 1.0)
    gate = apply_zero_phase_sos(gate, signal.butter(2, 6.0, btype="lowpass", fs=SR, output="sos"))
    pitched = pitched * np.clip(gate, 0.14, 1.0)

    total_dur_s = 7.40
    xfade_s = 0.80
    buf = np.zeros(int(round((total_dur_s + xfade_s) * SR)), dtype=np.float64)
    place_add(buf, pitched, 0.45, 1.0)

    return eq_and_fold_and_level(
        buf,
        xfade_s=xfade_s,
        hp_hz=42.0,
        lp_hz=600.0,
        dehonk_hz=480.0,
        dehonk_db=-5.0,
        chest_hz=155.0,
        chest_db=3.4,
        target_rms_dbfs=-24.0,
        peak_ceiling_dbfs=-7.0,
    )


def main() -> None:
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    VARIANTS_DIR.mkdir(parents=True, exist_ok=True)

    m6_path = SOURCES_DIR / "monster_sfx_pack/monster-6.wav"
    m8_path = SOURCES_DIR / "monster.8.ogg"
    for p in (m6_path, m8_path, ORIG_IDLE_WAV):
        if not p.exists():
            raise FileNotFoundError(f"Missing required source audio: {p}")

    raw_m6 = decode_mono_48k(m6_path)
    raw_m8 = decode_mono_48k(m8_path)
    orig_idle = decode_mono_48k(ORIG_IDLE_WAV)
    orig_metrics = analyze_wav(orig_idle)

    # V1 (Primary Master): Balanced deep chest groan (med ~225-245Hz vs orig 407Hz), 7.8s calm cadence
    v1 = build_raw_source_variant(
        raw_m6,
        raw_m8,
        rate_p1=0.45,
        rate_p2=0.46,
        total_dur_s=7.80,
        xfade_s=0.80,
        p1_at_s=0.40,
        p2_at_s=4.35,
        p2_gain=0.62,
        hp_hz=42.0,
        lp_hz=620.0,
        dehonk_hz=440.0,
        dehonk_db=-5.5,
        chest_hz=150.0,
        chest_db=3.6,
        target_rms_dbfs=-24.5,
        peak_ceiling_dbfs=-6.5,
        seed=202612051,
    )

    # V2 (Alternate): Ultra-low heavy subterranean breath (med ~195-215Hz), 9.2s sparse cadence, quieter
    v2 = build_raw_source_variant(
        raw_m6,
        raw_m8,
        rate_p1=0.39,
        rate_p2=0.41,
        total_dur_s=9.20,
        xfade_s=0.80,
        p1_at_s=0.45,
        p2_at_s=5.15,
        p2_gain=0.56,
        hp_hz=40.0,
        lp_hz=520.0,
        dehonk_hz=390.0,
        dehonk_db=-6.0,
        chest_hz=135.0,
        chest_db=4.0,
        target_rms_dbfs=-26.5,
        peak_ceiling_dbfs=-8.0,
        seed=202612052,
    )

    # V3 (Alternate): Direct 0.70x down-pitch + static cleanup of current S_Humanoid_Idle.wav
    v3 = build_direct_downpitch_variant(orig_idle)

    outputs: List[Tuple[str, Path, np.ndarray, str]] = [
        (
            "V1_BalancedDeep_Primary",
            MASTERS_DIR / "S_MineZombie_Idle.wav",
            v1,
            "Primary master: CC0 raw vocal sources down-pitched (~-5.5/-7.7 st), zero tanh clipping, 440Hz de-honk + 620Hz warm LP, 7.8s calm cadence, -24.5 dBFS RMS",
        ),
        (
            "V2_UltraLowSparse",
            VARIANTS_DIR / "S_MineZombie_Idle_V2_UltraLowSparse.wav",
            v2,
            "Alternate deeper/sparser: ~-8/-9.5 st, 520Hz warm LP, 9.2s sparse cadence, -26.5 dBFS RMS",
        ),
        (
            "V3_DirectDownpitch",
            VARIANTS_DIR / "S_MineZombie_Idle_V3_DirectDownpitch.wav",
            v3,
            "Alternate closest to original: direct 0.70x (-6.2 st) polyphase down-pitch of S_Humanoid_Idle.wav + static-floor cleanup + 7.4s cadence, -24.0 dBFS RMS",
        ),
    ]

    records = []
    for key, out_path, audio, desc in outputs:
        sf.write(str(out_path), audio, SR, subtype="PCM_24")
        m = analyze_wav(audio)
        rec = {
            "id": key,
            "file": str(out_path),
            "description": desc,
            "sample_rate": SR,
            "channels": 1,
            "subtype": "PCM_24",
            "bytes": out_path.stat().st_size,
            "sha256": sha256_file(out_path),
            "metrics": m,
        }
        records.append(rec)
        print(
            f"[OK] {key:24s} dur={m['duration_s']:4.2f}s pk={m['peak_dbfs']:6.2f} rms={m['rms_dbfs']:6.2f} "
            f"active={m['active_phrase_rms_dbfs']:6.2f} medHz={m['median_freq_hz']:5.1f} seam={m['seam_sample_delta']:.5f} "
            f"80-180={m['bands_pct']['80-180Hz']:4.1f}% 180-350={m['bands_pct']['180-350Hz']:4.1f}% 350-700={m['bands_pct']['350-700Hz']:4.1f}%"
        )

    gap = np.zeros(int(round(0.8 * SR)), dtype=np.float64)
    preview = np.concatenate([orig_idle, gap, v1, gap, v2, gap, v3])
    preview_path = OUT_ROOT / "PREVIEW_AB_Orig_V1_V2_V3.wav"
    sf.write(str(preview_path), preview, SR, subtype="PCM_24")

    print(
        f"[ORIG] S_Humanoid_Idle.wav    dur={orig_metrics['duration_s']:4.2f}s pk={orig_metrics['peak_dbfs']:6.2f} "
        f"rms={orig_metrics['rms_dbfs']:6.2f} active={orig_metrics['active_phrase_rms_dbfs']:6.2f} "
        f"medHz={orig_metrics['median_freq_hz']:5.1f} 80-180={orig_metrics['bands_pct']['80-180Hz']:4.1f}% "
        f"180-350={orig_metrics['bands_pct']['180-350Hz']:4.1f}% 350-700={orig_metrics['bands_pct']['350-700Hz']:4.1f}%"
    )
    print(f"[PREVIEW] {preview_path} ({len(preview)/SR:.2f}s)")

    prov = {
        "schema_version": 1,
        "feature": "MineZombies_OptimizedIdle_V1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Mine-family 4 zombies (MinerZombie, LanternMinerZombie, DemolisherMinerZombie, ForemanZombie)",
        "derived_from": [
            {
                "file": str(ORIG_IDLE_WAV),
                "license": "CC0-1.0",
                "sha256": sha256_file(ORIG_IDLE_WAV),
                "metrics": orig_metrics,
            },
            {
                "file": str(m6_path),
                "author": "Ogrebane (OpenGameArt Monster Sound Effects Pack)",
                "license": "CC0-1.0",
                "sha256": sha256_file(m6_path),
            },
            {
                "file": str(m8_path),
                "author": "StarNinjas (OpenGameArt 16 Monster Growls)",
                "license": "CC0-1.0",
                "sha256": sha256_file(m8_path),
            },
        ],
        "preview_ab_file": str(preview_path),
        "outputs": records,
        "user_auditioned": False,
        "runtime_tested": False,
    }
    prov_path = OUT_ROOT / "provenance.json"
    prov_path.write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[PROVENANCE] {prov_path}")


if __name__ == "__main__":
    main()
