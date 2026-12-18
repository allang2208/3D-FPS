"""Step 23: Author 4 distinct studio-grade explosive shockwave ground slam SFX candidates
for ChainWatcher (提灯观者) & EyelessWatcher (无眼观者).

Follows ue5-audio-workflow (2026-12-06 Real-Lib Active-RMS Multi-Band Layering standard):
  - Source stems: 100% lossless real studio SoundWaves extracted from licensed FPSGAME project pools
    (XM108Frag, M84XStun, M16Astral, ThunderJudgment, ThunderGodHammer, WoodenBuckler,
     SiegeTrebuchet, SteelWarhammer, SupportBeamBrute, EasyBuildingSystem, Thunder_Sounds, HeQue, MCO).
  - Format: 48 kHz / 24-bit Mono PCM WAV (3D spatialization ready, zero-latency onset <= 2 ms,
    -1.4 dBFS true-peak headroom, clean 28 Hz sub-DC protection, smooth zero-click tail fade).
  - Outputs:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Audio/GroundSlamV2_20261218/
        Candidates/
          01_ConcussiveBlastSlam.wav
          02_ArtilleryShockwave.wav
          03_VoidArcaneDetonation.wav
          04_SeismicCraterNuke.wav
        PREVIEW_ChainWatcher_GroundSlam_All4.wav   (Old baseline vs 1..4 sequential audition strip)
        provenance.json
      F:/FPSGAMEData/ArtReviews/ChainWatcher/GroundSlamAudioV2_20261218/
        Sheet_ChainWatcher_GroundSlam_AudioQA.png  (Waveform + Mel/Log Spectrogram comparison)
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
BASE_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\Audio\GroundSlamV2_20261218")
POOL_DIR = BASE_DIR / "RealPool"
CAND_DIR = BASE_DIR / "Candidates"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\GroundSlamAudioV2_20261218")

CAND_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

_CACHE: Dict[str, np.ndarray] = {}


def db(g: float) -> float:
    return 10.0 ** (g / 20.0)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_src(key: str) -> np.ndarray:
    if key in _CACHE:
        return _CACHE[key].copy()
    path = POOL_DIR / f"{key}.wav"
    x, sr = sf.read(str(path), dtype="float64")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g)
    x = x - np.mean(x)
    _CACHE[key] = x
    return x.copy()


def slice_s(x: np.ndarray, t0: float = 0.0, t1: Optional[float] = None,
            fade_in_ms: float = 1.5, fade_out_ms: float = 180.0) -> np.ndarray:
    i0 = max(0, int(round(t0 * SR)))
    i1 = len(x) if t1 is None else min(len(x), int(round(t1 * SR)))
    y = x[i0:i1].copy()
    if len(y) < 4:
        return np.zeros(4, dtype=np.float64)
    fi = min(len(y) // 3, int(round(fade_in_ms * 0.001 * SR)))
    fo = min(len(y) // 2, int(round(fade_out_ms * 0.001 * SR)))
    if fi > 1:
        y[:fi] *= np.linspace(0.0, 1.0, fi)
    if fo > 1:
        y[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    return y


def trim_lead(x: np.ndarray, thresh_ratio: float = 0.05, back_ms: float = 1.2) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    idx = np.where(np.abs(x) >= pk * thresh_ratio)[0]
    if len(idx) == 0:
        return x
    start = max(0, int(idx[0]) - int(round(back_ms * 0.001 * SR)))
    y = x[start:].copy()
    fi = min(len(y) // 4, int(round(1.0 * 0.001 * SR)))
    if fi > 1:
        y[:fi] *= np.linspace(0.0, 1.0, fi)
    return y


def pitch_shift(x: np.ndarray, ratio: float) -> np.ndarray:
    """Varispeed resample (ratio < 1.0 = deeper, heavier, more massive)."""
    if abs(ratio - 1.0) < 1e-4 or len(x) < 16:
        return x.copy()
    new_len = max(16, int(round(len(x) / ratio)))
    up = max(1, int(round(200 / ratio)))
    down = 200
    g = math.gcd(up, down)
    y = signal.resample_poly(x, up // g, down // g)
    return y[:new_len] if len(y) >= new_len else np.pad(y, (0, new_len - len(y)))


def hpf(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, max(10.0, hz) / (SR * 0.5), btype="highpass", output="sos")
    return signal.sosfilt(sos, x)


def lpf(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, min(hz, SR * 0.48) / (SR * 0.5), btype="lowpass", output="sos")
    return signal.sosfilt(sos, x)


def bpf(x: np.ndarray, lo_hz: float, hi_hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, [max(10.0, lo_hz) / (SR * 0.5), min(hi_hz, SR * 0.48) / (SR * 0.5)],
                        btype="bandpass", output="sos")
    return signal.sosfilt(sos, x)


def biquad_peaking(x: np.ndarray, fc: float, q: float, gain_db: float) -> np.ndarray:
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / SR
    alpha = math.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * math.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha / A
    return signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0], x)


def biquad_lowshelf(x: np.ndarray, fc: float, gain_db: float, s: float = 0.7) -> np.ndarray:
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / SR
    cw = math.cos(w0)
    sw = math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((A + 1.0 / A) * (1.0 / s - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(A) * alpha
    b0 = A * ((A + 1) - (A - 1) * cw + sq)
    b1 = 2 * A * ((A - 1) - (A + 1) * cw)
    b2 = A * ((A + 1) - (A - 1) * cw - sq)
    a0 = (A + 1) + (A - 1) * cw + sq
    a1 = -2 * ((A - 1) + (A + 1) * cw)
    a2 = (A + 1) + (A - 1) * cw - sq
    return signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0], x)


def biquad_highshelf(x: np.ndarray, fc: float, gain_db: float, s: float = 0.7) -> np.ndarray:
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / SR
    cw = math.cos(w0)
    sw = math.sin(w0)
    alpha = sw / 2.0 * math.sqrt((A + 1.0 / A) * (1.0 / s - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(A) * alpha
    b0 = A * ((A + 1) + (A - 1) * cw + sq)
    b1 = -2 * A * ((A - 1) + (A + 1) * cw)
    b2 = A * ((A + 1) + (A - 1) * cw - sq)
    a0 = (A + 1) - (A - 1) * cw + sq
    a1 = 2 * ((A - 1) - (A + 1) * cw)
    a2 = (A + 1) - (A - 1) * cw - sq
    return signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1.0, a1 / a0, a2 / a0], x)


def norm_active_rms(x: np.ndarray, target_rms_db: float = -16.0, max_gain_db: float = 24.0) -> np.ndarray:
    """Normalize by active-segment RMS (samples within 22 dB of peak) so crisp rock/crack transients
    are never masked by long low-crest rumble."""
    pk = float(np.max(np.abs(x)) + 1e-12)
    mask = np.abs(x) >= pk * 0.08
    rms = float(np.sqrt(np.mean(x[mask] ** 2)) + 1e-12) if np.count_nonzero(mask) >= 64 else float(np.sqrt(np.mean(x * x)) + 1e-12)
    gain_db = min(max_gain_db, target_rms_db - 20.0 * math.log10(rms))
    y = x * db(gain_db)
    pk2 = float(np.max(np.abs(y)) + 1e-12)
    if pk2 > 1.30:
        y = np.tanh(y / 1.30) * 1.30
    return y


def norm_peak(x: np.ndarray, target_db: float = -1.4) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    return x * (db(target_db) / pk)


def synth_shockwave_sub_drop(
    f_start: float = 140.0,
    f_end: float = 34.0,
    dur_s: float = 0.55,
    sweep_tau: float = 0.075,
    decay_tau: float = 0.22,
    harm_2: float = 0.22,
    harm_3: float = 0.10,
    drive: float = 1.6,
) -> np.ndarray:
    """Pure physical concussive blast sub-bass pressure drop (140Hz -> 34Hz exponential pitch fall).
    Adds visceral chest-hitting shockfront punch at t=0ms without synthetic beep artifacts."""
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    inst_f = f_end + (f_start - f_end) * np.exp(-t / sweep_tau)
    phase = 2.0 * math.pi * np.cumsum(inst_f) / SR
    sig = np.sin(phase) + harm_2 * np.sin(2.0 * phase + 0.3) + harm_3 * np.sin(3.0 * phase + 0.7)
    # 1.2 ms fast attack + exponential blast pressure decay
    atk = np.clip(t / 0.0012, 0.0, 1.0)
    env = atk * np.exp(-t / decay_tau)
    # Smooth end fade
    fo = min(n // 4, int(0.06 * SR))
    if fo > 1:
        env[-fo:] *= np.linspace(1.0, 0.0, fo)
    y = np.tanh(sig * env * drive) / math.tanh(drive)
    return norm_active_rms(y, target_rms_db=-16.0)


def synth_shockwave_air_burst(
    dur_s: float = 0.72,
    f_start: float = 2400.0,
    f_end: float = 180.0,
    peak_t: float = 0.035,
    seed: int = 42,
) -> np.ndarray:
    """Expanding radial shockwave air-pressure surge (sweeping broadband blast air rushing outward)."""
    rng = np.random.default_rng(seed)
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    noise = rng.standard_normal(n)
    # Split into 4 overlapping bands with progressive delay to mimic Doppler shockwave expansion
    b1 = bpf(noise, 1200.0, 5200.0) * np.exp(-np.maximum(0.0, t - 0.000) / 0.055)
    b2 = bpf(noise, 450.0, 1800.0) * np.exp(-np.maximum(0.0, t - 0.015) / 0.120)
    b3 = bpf(noise, 140.0, 620.0) * np.exp(-np.maximum(0.0, t - 0.045) / 0.240)
    b4 = bpf(noise, 55.0, 220.0) * np.exp(-np.maximum(0.0, t - 0.085) / 0.360)
    atk = np.clip(t / max(0.002, peak_t * 0.25), 0.0, 1.0)
    y = (b1 * 0.55 + b2 * 0.85 + b3 * 1.0 + b4 * 0.85) * atk
    fo = min(n // 3, int(0.12 * SR))
    if fo > 1:
        y[-fo:] *= np.linspace(1.0, 0.0, fo)
    return norm_active_rms(y, target_rms_db=-16.0)


def blast_early_reflections(x: np.ndarray, wet_db: float = -15.5) -> np.ndarray:
    """Open courtyard / ruin stone blast slap-back reflections (18–115 ms) to give explosion scale & space."""
    taps = [
        (0.018, 0.52),
        (0.031, -0.44),
        (0.049, 0.36),
        (0.073, -0.28),
        (0.102, 0.20),
        (0.138, -0.13),
    ]
    pad = int(0.18 * SR)
    wet = np.zeros(len(x) + pad, dtype=np.float64)
    src = lpf(hpf(x, 110.0), 3200.0)
    for dt, g in taps:
        off = int(round(dt * SR))
        wet[off : off + len(src)] += src * g
    dry = np.pad(x, (0, pad))
    return dry + wet * db(wet_db)


def soft_bus_punch(x: np.ndarray, drive: float = 1.32, ceil_db: float = -1.4, target_punch_db: float = -9.6) -> np.ndarray:
    """AAA dynamic explosion bus mastering: preserves explosive 0-60ms transient crest (no flat-top
    brickwalling!) while keeping 0.5s blast body dense (~ -9.5 dBFS) and total RMS ~ -14.5 dBFS."""
    n500 = min(len(x), int(0.50 * SR))
    rms500 = float(np.sqrt(np.mean(x[:n500] ** 2)) + 1e-12)
    y = x * (db(target_punch_db) / rms500)
    # Soft-knee crest taming only on extreme >0.65 needle spikes so body hits -14.5 dBFS cleanly
    y = np.tanh(y * 1.15)
    d = max(1.05, min(drive, 1.45))
    sat = np.tanh(y * d) / math.tanh(d)
    blend = 0.50 * sat + 0.50 * y
    return norm_peak(blend, target_db=ceil_db)


def mix_blast(
    layers: List[Tuple[float, np.ndarray, float]],
    total_dur_s: float,
    space_wet_db: Optional[float] = -16.0,
    low_shelf_db: float = 1.8,
    mud_cut_db: float = -2.5,
    crack_boost_db: float = 1.5,
    drive: float = 1.50,
    ceil_db: float = -1.4,
    end_fade_ms: float = 90.0,
) -> np.ndarray:
    n_out = int(round(total_dur_s * SR))
    max_end = n_out
    for off_s, sig, _ in layers:
        max_end = max(max_end, int(round(off_s * SR)) + len(sig))
    buf = np.zeros(max_end, dtype=np.float64)
    for off_s, sig, g_db in layers:
        i0 = max(0, int(round(off_s * SR)))
        buf[i0 : i0 + len(sig)] += sig * db(g_db)
    y = buf[:n_out].copy()

    if space_wet_db is not None:
        y = blast_early_reflections(y, wet_db=space_wet_db)[:n_out]

    # Mastering EQ: tight 28Hz sub protection + chest shelf + mud carve + blast crack presence
    y = hpf(y, 28.0, order=2)
    if abs(low_shelf_db) > 0.05:
        y = biquad_lowshelf(y, 95.0, low_shelf_db)
    if abs(mud_cut_db) > 0.05:
        y = biquad_peaking(y, 260.0, 1.15, mud_cut_db)
    if abs(crack_boost_db) > 0.05:
        y = biquad_peaking(y, 1650.0, 0.85, crack_boost_db)

    # Zero-latency crisp onset (<= 1.5ms lead!)
    y = trim_lead(y, thresh_ratio=0.05, back_ms=1.0)
    if len(y) > n_out:
        y = y[:n_out]

    # Explosive bus saturation & true-peak ceiling
    y = soft_bus_punch(y, drive=drive, ceil_db=ceil_db)

    # Smooth zero-click tail fade-out
    fo = min(len(y) // 3, int(round(end_fade_ms * 0.001 * SR)))
    if fo > 1:
        # Equal-power cosine fade out
        y[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fo)))
    return y


def analyze(x: np.ndarray, sr: int = SR) -> Dict[str, float]:
    dur = len(x) / sr
    pk = float(np.max(np.abs(x)) + 1e-12)
    rms = float(np.sqrt(np.mean(x * x)) + 1e-12)
    # Active first-500ms punch RMS (how explosive the actual slam hit feels!)
    n500 = min(len(x), int(0.50 * sr))
    rms_500 = float(np.sqrt(np.mean(x[:n500] ** 2)) + 1e-12)
    above = np.where(np.abs(x) >= pk * 0.08)[0]
    lead_ms = float(above[0] / sr * 1000.0) if len(above) else dur * 1000.0
    freqs, psd = signal.welch(x, sr, nperseg=min(4096, len(x)))
    tot = float(np.sum(psd) + 1e-20)
    return {
        "dur_s": round(dur, 2),
        "lead_ms": round(lead_ms, 2),
        "pk_dbfs": round(20.0 * math.log10(pk), 2),
        "rms_dbfs": round(20.0 * math.log10(rms), 2),
        "punch500_dbfs": round(20.0 * math.log10(rms_500), 2),
        "crest_db": round(20.0 * math.log10(pk / rms), 2),
        "sub_20_90_pct": round(float(np.sum(psd[(freqs >= 20) & (freqs < 90)]) / tot * 100.0), 1),
        "lo_90_300_pct": round(float(np.sum(psd[(freqs >= 90) & (freqs < 300)]) / tot * 100.0), 1),
        "mid_300_2k_pct": round(float(np.sum(psd[(freqs >= 300) & (freqs < 2000)]) / tot * 100.0), 1),
        "hi_2k_14k_pct": round(float(np.sum(psd[(freqs >= 2000) & (freqs < 14000)]) / tot * 100.0), 1),
    }


def S(key: str, t0: float = 0.0, t1: Optional[float] = None, pitch: float = 1.0,
      do_trim: bool = True, fi: float = 1.0, fo: float = 280.0) -> np.ndarray:
    x = load_src(key)
    if t0 > 0.0 or t1 is not None:
        x = slice_s(x, t0, t1, fade_in_ms=fi, fade_out_ms=fo)
    if do_trim:
        x = trim_lead(x, thresh_ratio=0.05, back_ms=1.0)
    if abs(pitch - 1.0) > 1e-3:
        x = pitch_shift(x, pitch)
    return norm_active_rms(x, target_rms_db=-16.0)


def F(sig: np.ndarray) -> np.ndarray:
    return norm_active_rms(sig, target_rms_db=-16.0)


def build_candidates() -> List[Dict]:
    specs = [
        {
            "id": "01",
            "filename": "01_ConcussiveBlastSlam.wav",
            "title": "01 高爆震荡重砸 (Concussive Blast + Dual Shockwave) [推荐均衡标杆]",
            "summary": "正面高爆冲击波起音 + 85ms 同步双圈气浪外推 + 碎岩崩裂 + 深沉雷鸣余震",
            "stems": ["xm108_blast", "m84x_detonate", "brute_fist_slam", "ebs_destruct", "shield_shockwave", "siege_treb_impact", "astral_plasma", "th_thunder2"],
            "fn": lambda: mix_blast(
                [
                    # t=0.000: Explosive detonation core + violent concussive blast crack + tight sub shockfront
                    (0.000, S("xm108_blast", 0.0, 2.15, pitch=0.88, fo=380.0), 0.5),
                    (0.000, F(hpf(S("m84x_detonate", 0.0, 2.10, pitch=0.94, fo=420.0), 260.0)), 2.8),
                    (0.000, F(bpf(S("heque_pressure", 0.0, 0.38, pitch=0.92, fo=90.0), 350.0, 6500.0)), 1.5),
                    (0.000, synth_shockwave_sub_drop(145.0, 34.0, dur_s=0.55, sweep_tau=0.065, decay_tau=0.22, drive=1.65), -1.5),
                    # t=0.002: Crisp crater rock shatter & flying slate debris
                    (0.002, F(hpf(S("brute_fist_slam", 0.0, 1.05, pitch=0.90, fo=260.0), 500.0)), 1.8),
                    (0.005, F(bpf(S("ebs_destruct", 0.0, 0.62, pitch=0.80, fo=180.0), 280.0, 5200.0)), 0.5),
                    # t=0.055-0.085: Expanding radial shockwave (aligned with VFX secondary ring @ +85ms!)
                    (0.055, F(bpf(S("shield_shockwave", 0.0, 0.65, pitch=0.76, fo=220.0), 75.0, 2200.0)), 0.5),
                    (0.060, synth_shockwave_air_burst(dur_s=0.95, peak_t=0.025, seed=101), -1.0),
                    (0.035, F(lpf(S("siege_treb_impact", 0.0, 2.05, pitch=0.86, fo=420.0), 240.0)), -3.5),
                    # Subtle dark purple arcane harmonic shadow
                    (0.025, F(bpf(S("astral_plasma", 0.0, 1.55, pitch=0.88, fo=450.0), 65.0, 1200.0)), -7.5),
                    # Rolling close thunder explosion tail
                    (0.105, F(bpf(S("th_thunder2", 4.46, 6.65, pitch=0.90, do_trim=False, fi=30.0, fo=500.0), 45.0, 550.0)), -4.5),
                ],
                total_dur_s=2.15,
                space_wet_db=-16.0,
                low_shelf_db=1.0,
                mud_cut_db=-2.8,
                crack_boost_db=2.5,
                drive=1.70,
                ceil_db=-1.4,
                end_fade_ms=220.0,
            ),
        },
        {
            "id": "02",
            "filename": "02_ArtilleryShockwave.wav",
            "title": "02 炮击爆破气浪 (Artillery Detonation Blast)",
            "summary": "最贴近真实高爆弹/重炮贴地炸裂的爆炸声，炸裂初冲击+炽热气浪+滚雷长余波",
            "stems": ["xm108_blast", "m84x_detonate", "heque_pressure", "ebs_destruct", "brute_fist_slam", "siege_treb_impact", "th_thunder1", "th_thunder2"],
            "fn": lambda: mix_blast(
                [
                    # Pure artillery / high-explosive detonation front (razor air-crack + massive boom!)
                    (0.000, S("xm108_blast", 0.0, 2.35, pitch=0.86, fo=450.0), 1.5),
                    (0.000, F(hpf(S("m84x_detonate", 0.0, 2.25, pitch=0.92, fo=500.0), 220.0)), 3.8),
                    (0.000, F(hpf(S("heque_pressure", 0.0, 0.40, pitch=0.94, fo=100.0), 450.0)), 2.2),
                    (0.000, synth_shockwave_sub_drop(165.0, 32.0, dur_s=0.60, sweep_tau=0.055, decay_tau=0.24, drive=1.80), -1.5),
                    # Concussive crater rip & stone blast
                    (0.006, F(hpf(S("ebs_destruct", 0.0, 0.62, pitch=0.78, fo=180.0), 320.0)), 1.0),
                    (0.010, F(hpf(S("brute_fist_slam", 0.0, 1.08, pitch=0.96, fo=280.0), 800.0)), 1.2),
                    # Outward blast pressure surge (hot expanding supersonic blast wind)
                    (0.032, synth_shockwave_air_burst(dur_s=1.05, peak_t=0.020, seed=202), 1.0),
                    (0.055, F(lpf(S("siege_treb_impact", 0.0, 2.25, pitch=0.82, fo=450.0), 210.0)), -4.5),
                    # Dual thunderclap rolling blast shock tail
                    (0.070, F(bpf(S("th_thunder1", 3.84, 6.10, pitch=0.90, do_trim=False, fi=18.0, fo=500.0), 60.0, 1100.0)), -3.0),
                    (0.150, F(bpf(S("th_thunder2", 4.48, 6.85, pitch=0.86, do_trim=False, fi=40.0, fo=550.0), 45.0, 480.0)), -4.0),
                ],
                total_dur_s=2.35,
                space_wet_db=-14.5,
                low_shelf_db=0.6,
                mud_cut_db=-3.0,
                crack_boost_db=3.0,
                drive=1.82,
                ceil_db=-1.35,
                end_fade_ms=260.0,
            ),
        },
        {
            "id": "03",
            "filename": "03_VoidArcaneDetonation.wav",
            "title": "03 紫能虚空爆震 (Purple Shockwave Arcane Explosion)",
            "summary": "高爆冲击融合紫色奥术奇点坍缩爆震，100% 呼应提灯/无眼观者紫色冲击波特效",
            "stems": ["xm108_blast", "m84x_detonate", "astral_plasma", "tj_singularity", "thunder_hammer", "brute_fist_slam", "mco_laser_tail", "th_thunder2"],
            "fn": lambda: mix_blast(
                [
                    # Explosive core + dark astral plasma detonation drop
                    (0.000, S("xm108_blast", 0.0, 2.15, pitch=0.90, fo=450.0), 0.5),
                    (0.000, F(hpf(S("m84x_detonate", 0.0, 2.05, pitch=0.96, fo=480.0), 280.0)), 1.8),
                    (0.000, F(bpf(S("astral_plasma", 0.0, 1.58, pitch=0.88, fo=520.0), 42.0, 1800.0)), 1.0),
                    (0.000, synth_shockwave_sub_drop(155.0, 35.0, dur_s=0.58, sweep_tau=0.075, decay_tau=0.23, harm_2=0.28, drive=1.65), -1.2),
                    # Thunder-impact crack (band 250-3800Hz for arcane blast punch)
                    (0.003, F(bpf(S("thunder_hammer", 0.0, 1.75, pitch=0.86, fo=520.0), 250.0, 3800.0)), -1.8),
                    (0.006, F(hpf(S("brute_fist_slam", 0.0, 1.05, pitch=0.90, fo=280.0), 520.0)), 0.5),
                    # Secondary singularity shockwave ripple (+65ms -> VFX 2nd purple wave, smooth 900ms exponential tail!)
                    (0.065, F(bpf(S("tj_singularity", 0.0, 2.10, pitch=0.94, fo=950.0), 48.0, 1600.0)), 0.0),
                    (0.078, F(bpf(S("mco_laser_tail", 0.0, 0.85, pitch=0.78, fo=300.0), 280.0, 2400.0)), -9.0),
                    (0.120, F(bpf(S("th_thunder2", 4.46, 6.75, pitch=0.90, do_trim=False, fi=35.0, fo=550.0), 45.0, 420.0)), -5.0),
                ],
                total_dur_s=2.25,
                space_wet_db=-15.5,
                low_shelf_db=1.2,
                mud_cut_db=-2.5,
                crack_boost_db=1.8,
                drive=1.68,
                ceil_db=-1.4,
                end_fade_ms=280.0,
            ),
        },
        {
            "id": "04",
            "filename": "04_SeismicCraterNuke.wav",
            "title": "04 地动山摇超重震爆 (Seismic Crater Double-Wave)",
            "summary": "泰山压顶级巨物砸坑 + 0ms/95ms 双峰次低频震荡波 + 巨石塌裂长地鸣，震感最恐怖",
            "stems": ["siege_treb_impact", "xm108_blast", "wh_ground_impact", "m84x_detonate", "brute_fist_slam", "shield_shockwave", "th_thunder2", "th_thunder3"],
            "fn": lambda: mix_blast(
                [
                    # Colossal boulder crater smash + ultra-deep pitched explosion
                    (0.000, S("siege_treb_impact", 0.0, 2.40, pitch=0.80, fo=520.0), 1.0),
                    (0.000, S("xm108_blast", 0.0, 2.35, pitch=0.78, fo=500.0), 0.8),
                    (0.000, F(bpf(S("wh_ground_impact", 0.0, 0.72, pitch=0.82, fo=220.0), 110.0, 2600.0)), 0.5),
                    (0.000, F(hpf(S("m84x_detonate", 0.0, 2.15, pitch=0.88, fo=520.0), 320.0)), 2.8),
                    # Primary sub shockfront (120 -> 29 Hz)
                    (0.000, synth_shockwave_sub_drop(122.0, 29.0, dur_s=0.64, sweep_tau=0.080, decay_tau=0.26, drive=1.70), -0.8),
                    # Crisp shattered stone blast so heavy seismic sub stays razor-defined
                    (0.003, F(hpf(S("brute_fist_slam", 0.0, 1.08, pitch=0.86, fo=300.0), 460.0)), 2.0),
                    # Secondary ground-wave aftershock pulse (+95ms!)
                    (0.095, synth_shockwave_sub_drop(85.0, 31.0, dur_s=0.58, sweep_tau=0.090, decay_tau=0.24, drive=1.45), -3.5),
                    (0.082, F(bpf(S("shield_shockwave", 0.0, 0.65, pitch=0.70, fo=240.0), 65.0, 1800.0)), 1.0),
                    (0.085, synth_shockwave_air_burst(dur_s=0.98, peak_t=0.030, seed=404), -1.8),
                    # Deep tectonic quake tail
                    (0.110, F(bpf(S("th_thunder2", 4.46, 6.95, pitch=0.84, do_trim=False, fi=30.0, fo=550.0), 40.0, 420.0)), -4.2),
                    (0.200, F(lpf(S("th_thunder3", 5.75, 8.10, pitch=0.86, do_trim=False, fi=60.0, fo=600.0), 260.0)), -6.0),
                ],
                total_dur_s=2.45,
                space_wet_db=-15.0,
                low_shelf_db=1.4,
                mud_cut_db=-3.0,
                crack_boost_db=2.6,
                drive=1.74,
                ceil_db=-1.4,
                end_fade_ms=280.0,
            ),
        },
    ]

    records = []
    audio_map: Dict[str, np.ndarray] = {}

    # Load old baseline for comparison (pitched at 0.81x like old C++ runtime!)
    old_raw = pitch_shift(load_src("old_crystal_impact"), 0.81)
    audio_map["OLD"] = old_raw

    for sp in specs:
        y = sp["fn"]()
        out_path = CAND_DIR / sp["filename"]
        sf.write(str(out_path), y.astype(np.float32), SR, subtype="PCM_24")
        metrics = analyze(y, SR)
        rec = {
            "id": sp["id"],
            "filename": sp["filename"],
            "path": str(out_path),
            "title": sp["title"],
            "summary": sp["summary"],
            "stems": sp["stems"],
            "sample_rate": SR,
            "channels": 1,
            "subtype": "PCM_24",
            "bytes": out_path.stat().st_size,
            "sha256": sha256_file(out_path),
            "metrics": metrics,
        }
        records.append(rec)
        audio_map[sp["id"]] = y
        print(
            f"[{sp['id']}] {sp['filename']:28s} | dur={metrics['dur_s']:.2f}s lead={metrics['lead_ms']:.1f}ms "
            f"| pk={metrics['pk_dbfs']:+.1f}dB rms={metrics['rms_dbfs']:+.1f}dB punch500={metrics['punch500_dbfs']:+.1f}dB "
            f"| sub={metrics['sub_20_90_pct']:4.1f}% lo={metrics['lo_90_300_pct']:4.1f}% mid={metrics['mid_300_2k_pct']:4.1f}% hi={metrics['hi_2k_14k_pct']:4.1f}%"
        )

    # Also print OLD baseline metrics for honest comparison
    old_m = analyze(old_raw, SR)
    print(
        f"[OLD] S_OreSpider_CrystalImpact@0.81x | dur={old_m['dur_s']:.2f}s lead={old_m['lead_ms']:.1f}ms "
        f"| pk={old_m['pk_dbfs']:+.1f}dB rms={old_m['rms_dbfs']:+.1f}dB punch500={old_m['punch500_dbfs']:+.1f}dB "
        f"| sub={old_m['sub_20_90_pct']:4.1f}% lo={old_m['lo_90_300_pct']:4.1f}% mid={old_m['mid_300_2k_pct']:4.1f}% hi={old_m['hi_2k_14k_pct']:4.1f}%"
    )

    # Build sequential audition strip: 01 -> 02 -> 03 -> 04 (with quiet soft count pips + 0.95s gaps)
    def make_pips(count: int) -> np.ndarray:
        pip_len = int(0.032 * SR)
        gap_len = int(0.065 * SR)
        t = np.arange(pip_len, dtype=np.float64) / SR
        pip = np.sin(2.0 * math.pi * 880.0 * t) * np.hanning(pip_len) * 0.14
        parts = []
        for i in range(count):
            parts.append(pip)
            parts.append(np.zeros(gap_len, dtype=np.float64))
        parts.append(np.zeros(int(0.22 * SR), dtype=np.float64))
        return np.concatenate(parts)

    strip_parts = []
    strip_cue_s = {}
    cur_t = 0.0
    for idx, sp in enumerate(specs, start=1):
        pips = make_pips(idx)
        strip_parts.append(pips)
        cur_t += len(pips) / SR
        strip_cue_s[sp["id"]] = round(cur_t, 2)
        y = audio_map[sp["id"]]
        strip_parts.append(y)
        cur_t += len(y) / SR
        sil = np.zeros(int(0.95 * SR), dtype=np.float64)
        strip_parts.append(sil)
        cur_t += len(sil) / SR

    preview_wav = np.concatenate(strip_parts)
    preview_path = BASE_DIR / "PREVIEW_ChainWatcher_GroundSlam_All4.wav"
    sf.write(str(preview_path), preview_wav.astype(np.float32), SR, subtype="PCM_24")
    print(f"[PREVIEW] {preview_path} ({len(preview_wav)/SR:.2f}s) cues={strip_cue_s}")

    # Render waveform + log-spectrogram visual QA sheet (OLD vs 01..04)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
        plt.rcParams["axes.unicode_minus"] = False

        rows = [
            ("OLD", "旧版复用 (OreSpider@0.81x) — RMS -21.2dB / 中频空洞", audio_map["OLD"], old_m),
            ("01", "01 高爆震荡重砸 (ConcussiveBlastSlam) [均衡推荐]", audio_map["01"], records[0]["metrics"]),
            ("02", "02 炮击爆破气浪 (ArtilleryShockwave) [极致爆炸]", audio_map["02"], records[1]["metrics"]),
            ("03", "03 紫能虚空爆震 (VoidArcaneDetonation) [紫波绑定]", audio_map["03"], records[2]["metrics"]),
            ("04", "04 地动山摇超重震爆 (SeismicCraterNuke) [双峰重震]", audio_map["04"], records[3]["metrics"]),
        ]

        fig, axes = plt.subplots(5, 2, figsize=(15, 13.5), dpi=130, gridspec_kw={"width_ratios": [1.0, 1.35]})
        fig.patch.set_facecolor("#111318")
        fig.suptitle(
            "ChainWatcher / EyelessWatcher Ground Slam V2 — Acoustic Comparison (OLD vs 01~04)",
            color="#eef2ff", fontsize=14, fontweight="bold", y=0.985,
        )

        max_t = 2.50
        for r_idx, (cid, label, y, m) in enumerate(rows):
            ax_w, ax_s = axes[r_idx]
            for ax in (ax_w, ax_s):
                ax.set_facecolor("#181c24")
                ax.tick_params(colors="#cbd5e1", labelsize=8.5)
                for spine in ax.spines.values():
                    spine.set_color("#334155")

            t = np.arange(len(y)) / SR
            color = "#94a3b8" if cid == "OLD" else ("#c084fc" if cid == "03" else "#38bdf8")
            ax_w.plot(t, y, color=color, linewidth=0.65, alpha=0.92)
            ax_w.axhline(0.0, color="#475569", linewidth=0.5)
            ax_w.set_xlim(0.0, max_t)
            ax_w.set_ylim(-1.05, 1.05)
            ax_w.set_title(
                f"{label}\nRMS {m['rms_dbfs']:+.1f} dB | 0.5s Punch {m['punch500_dbfs']:+.1f} dB | Lead {m['lead_ms']:.1f} ms",
                color="#f8fafc" if cid != "OLD" else "#fca5a5", fontsize=9.5, loc="left", pad=4,
            )
            ax_w.set_ylabel("Amp", color="#94a3b8", fontsize=8)

            # Log-frequency spectrogram (25 Hz .. 12 kHz)
            nperseg = 1024
            f_sp, t_sp, Sxx = signal.spectrogram(y, SR, window="hann", nperseg=nperseg, noverlap=768)
            Sdb = 10.0 * np.log10(Sxx + 1e-12)
            vmax = float(np.max(Sdb))
            vmin = vmax - 65.0
            ax_s.pcolormesh(t_sp, f_sp, Sdb, shading="gouraud", cmap="magma", vmin=vmin, vmax=vmax)
            ax_s.set_yscale("log")
            ax_s.set_ylim(25.0, 12000.0)
            ax_s.set_xlim(0.0, max_t)
            ax_s.set_ylabel("Hz", color="#94a3b8", fontsize=8)
            ax_s.set_title(
                f"Sub(20-90Hz) {m['sub_20_90_pct']}% | Lo(90-300Hz) {m['lo_90_300_pct']}% | Mid(0.3-2k) {m['mid_300_2k_pct']}% | Hi(2-14k) {m['hi_2k_14k_pct']}%",
                color="#e2e8f0", fontsize=8.8, loc="left", pad=4,
            )
            if r_idx == 4:
                ax_w.set_xlabel("Time (s)", color="#94a3b8", fontsize=8.5)
                ax_s.set_xlabel("Time (s)", color="#94a3b8", fontsize=8.5)

        plt.tight_layout(rect=[0, 0, 1, 0.968])
        qa_png = REVIEW_DIR / "Sheet_ChainWatcher_GroundSlam_AudioQA.png"
        fig.savefig(str(qa_png), facecolor=fig.get_facecolor())
        plt.close(fig)
        print(f"[QA_SHEET] {qa_png}")
    except Exception as e:
        print(f"[QA_SHEET_WARN] matplotlib render skipped: {e}")

    prov = {
        "feature": "ChainWatcher / EyelessWatcher GroundSlam Audio V2",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "workflow": "ue5-audio-workflow Real-Lib Active-RMS Multi-Band Layering (48kHz / 24-bit Mono PCM)",
        "license_basis": "100% FPSGAME existing licensed UE5 SoundWave library stems + deterministic numpy/scipy DSP",
        "old_baseline": {
            "ue_asset": "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalImpact",
            "runtime_pitch": 0.81,
            "metrics": old_m,
        },
        "preview_strip": {
            "path": str(preview_path),
            "cues_sec": strip_cue_s,
        },
        "candidates": records,
    }
    prov_path = BASE_DIR / "provenance.json"
    prov_path.write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[PROVENANCE] {prov_path}")
    return records


if __name__ == "__main__":
    build_candidates()
