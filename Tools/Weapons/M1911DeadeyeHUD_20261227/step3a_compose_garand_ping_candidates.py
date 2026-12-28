"""Step 3a (M1911DeadeyeHUD_20261227 — Audio Audition Batch R1):
Compose 4 distinct 48 kHz / 24-bit Stereo M1-Garand-inspired "PING!" Finale shot SFX candidates
for M1911 Deadeye Bounty ("死眼赏金 · 第7发末发决算"), plus:
  - PREVIEW_All4_Solo.wav            (A x2 | B x2 | C x2 | D x2)
  - PREVIEW_All4_With_M1911_Shot.wav (Dry M1911 baseline, then M1911 Gunshot + 28ms Ping for A/B/C/D x2!)
  - DeadeyeFinalePing_4Candidates_QA.png (Waveform + Log-Frequency Spectrogram + Objective Acoustic QC)
  - provenance.json

Candidates:
  01_A_ClassicGarand_SteelPing.wav    — Authentic M1 Garand spring-steel en-bloc clip ping (3180/3204 Hz twin-mode beat, 0.78 s)
  02_B_Deadeye_GoldBrassPing.wav      — Garand clip ping blended with .45 ACP 24K gold/brass fifth shimmer (2860 + 4290 Hz, 0.86 s)
  03_C_SheriffSpur_HighPing.wav       — Piercing high-register Western sheriff steel-star ping (3560/3588 Hz, snappy 0.72 s)
  04_D_BountyVerdict_ResonantPing.wav — Legendary finale verdict ping layered with warm golden bell halo (0.95 s)
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from scipy import signal

SR = 48000

OUT_BASE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeHUD_20261227\Audio")
CAND_DIR = OUT_BASE / "Candidates"
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeHUD_20261227\Audio")
ART_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\c76f6280-bac9-4cf6-b1a2-5d0492531fff")

for d in (CAND_DIR, REV_DIR, ART_DIR):
    d.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "n9_fire":      Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\NightjarN9_20261217\Game_R1\Export\Audio\S_N9_Fire.wav"),
    "n9_fire_last": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\NightjarN9_20261217\Game_R1\Export\Audio\S_N9_FireLast.wav"),
    "n9_slide":     Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\NightjarN9_20261217\Game_R1\Export\Audio\S_N9_ChargeRelease.wav"),
    "spoon_ping":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag\Audio\S_XM108_SpoonPing.wav"),
    "metal_drop":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ASH12_Oden_20261218\Game_R1\Audio\S_Oden_MW_MagazineDrop_AR_Metal.wav"),
    "dawn_chime":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214\Audio\Masters\SW_M16Dawn_ReadyChime.wav"),
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lin_to_db(v: float) -> float:
    return float(20.0 * np.log10(max(float(v), 1e-9)))


def load_mono(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        g = np.gcd(sr, SR)
        x = signal.resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x.astype(np.float64)


def pitch_speed(x: np.ndarray, factor: float) -> np.ndarray:
    n_out = max(16, int(round(len(x) / factor)))
    t_in = np.linspace(0.0, len(x) - 1, n_out, dtype=np.float64)
    return np.interp(t_in, np.arange(len(x), dtype=np.float64), x)


def highpass(x: np.ndarray, hz: float, order: int = 4) -> np.ndarray:
    sos = signal.butter(order, hz / (0.5 * SR), btype="highpass", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def bandpass(x: np.ndarray, lo_hz: float, hi_hz: float, order: int = 3) -> np.ndarray:
    sos = signal.butter(order, [lo_hz / (0.5 * SR), min(hi_hz, SR * 0.48) / (0.5 * SR)], btype="bandpass", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def peaking_eq(x: np.ndarray, f0_hz: float, gain_db: float, q: float = 1.4) -> np.ndarray:
    if abs(gain_db) < 1e-3:
        return x
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0_hz / SR
    alpha = np.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * np.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * np.cos(w0)
    a2 = 1.0 - alpha / A
    return signal.lfilter(np.array([b0 / a0, b1 / a0, b2 / a0]), np.array([1.0, a1 / a0, a2 / a0]), x, axis=0)


def slice_env(x: np.ndarray, start_ms: float, dur_ms: float, fade_in_ms: float = 0.25, fade_out_ms: float = 25.0) -> np.ndarray:
    i0 = max(0, int(round(start_ms * 1e-3 * SR)))
    n = max(16, int(round(dur_ms * 1e-3 * SR)))
    seg = x[i0 : i0 + n].copy()
    if len(seg) < n:
        seg = np.pad(seg, (0, n - len(seg)))
    fi = min(len(seg) // 3, max(1, int(round(fade_in_ms * 1e-3 * SR))))
    fo = min(len(seg) // 2, max(1, int(round(fade_out_ms * 1e-3 * SR))))
    if fi > 1:
        seg[:fi] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi)))
    if fo > 1:
        seg[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo)))
    return seg


def norm_peak(x: np.ndarray, target_db: float = -6.0) -> np.ndarray:
    pk = np.max(np.abs(x)) + 1e-12
    return x * (db_to_lin(target_db) / pk)


def place_layer(buf: np.ndarray, seg: np.ndarray, offset_ms: float, gain_l: float, gain_r: float | None = None) -> None:
    if gain_r is None:
        gain_r = gain_l
    i0 = max(0, int(round(offset_ms * 1e-3 * SR)))
    n = min(len(seg), len(buf) - i0)
    if n <= 0:
        return
    if seg.ndim == 1:
        buf[i0 : i0 + n, 0] += seg[:n] * gain_l
        buf[i0 : i0 + n, 1] += seg[:n] * gain_r
    else:
        buf[i0 : i0 + n, 0] += seg[:n, 0] * gain_l
        buf[i0 : i0 + n, 1] += seg[:n, 1] * gain_r


def synth_garand_clip_modes(
    dur_s: float,
    f0_hz: float,
    beat_hz: float,
    decay_s: float,
    overtone_ratios: list[tuple[float, float, float]],
    spin_hz: float = 17.5,
    spin_depth: float = 0.12,
    pitch_drop_pct: float = 0.0045,
    seed: int = 101,
) -> np.ndarray:
    """Physically-modeled U-shaped spring-steel en-bloc clip modal ping resonator!
    - Twin closely-spaced wall bending modes (f0 and f0 + beat_hz) create the signature alive metallic shimmer.
    - Micro initial impact pitch bend (+0.45% -> 0% over 6 ms) captures real elastic steel strike tension!
    - Subtle spinning-in-air AM & stereo cross-phase gives unmistakable 3D clip ejection realism.
    """
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)

    # Elastic steel impact tension micro-glide (imperceptible as pitch bend, felt as physical steel snap!)
    glide = 1.0 + pitch_drop_pct * np.exp(-t / 0.0055)
    atk = 1.0 - np.exp(-t / 0.00035)
    # Tumbling clip air spin modulation (starts right after 15 ms ejection clear)
    spin_env = np.clip((t - 0.012) / 0.045, 0.0, 1.0)
    spin_l = 1.0 - spin_depth * spin_env * (0.5 + 0.5 * np.sin(2.0 * np.pi * spin_hz * t))
    spin_r = 1.0 - spin_depth * spin_env * (0.5 + 0.5 * np.sin(2.0 * np.pi * spin_hz * t + 0.85))

    sig_l = np.zeros(n, dtype=np.float64)
    sig_r = np.zeros(n, dtype=np.float64)

    # Primary twin Garand bending modes (dominant core + subtle asymmetric wall beat -> pure singing ping, zero wah-wah!)
    for idx, (f_cur, amp, dec_mult) in enumerate([(f0_hz, 0.78, 1.00), (f0_hz + beat_hz, 0.22, 0.84)]):
        ph = 2.0 * np.pi * np.cumsum(f_cur * glide) / SR
        env = atk * np.exp(-t / (decay_s * dec_mult))
        sig_l += amp * np.sin(ph + idx * 0.45) * env
        sig_r += amp * np.sin(ph + idx * 0.45 + (0.22 if idx == 0 else -0.30)) * env

    # Flexural spring-steel & brass overtone bank
    for ratio, amp, dec_ratio in overtone_ratios:
        f_ov = f0_hz * ratio
        if f_ov >= SR * 0.46:
            continue
        ph0 = float(rng.uniform(0.0, 2.0 * np.pi))
        det_r = float(rng.uniform(-4.5, 4.5))
        ph_l = 2.0 * np.pi * np.cumsum(f_ov * glide) / SR + ph0
        ph_r = 2.0 * np.pi * np.cumsum((f_ov + det_r) * glide) / SR + ph0 + 0.35
        env = atk * np.exp(-t / (decay_s * dec_ratio))
        sig_l += amp * np.sin(ph_l) * env
        sig_r += amp * np.sin(ph_r) * env

    # Subtle steel-on-steel micro click impulse at t=0 (1.8 ms crisp metallic transient)
    imp = bandpass(rng.standard_normal(n), 2400.0, 14500.0, order=3) * np.exp(-t / 0.0018) * 0.45
    sig_l = sig_l * spin_l + imp
    sig_r = sig_r * spin_r + imp * 0.96

    return np.stack([sig_l, sig_r], axis=1)


def stereo_early_ref(st: np.ndarray, mix: float = 0.14) -> np.ndarray:
    """Subtle crisp gun-receiver & outdoor metallic early reflections (no muddy reverb!)."""
    out = st.copy()
    taps = [
        (0.0038, 0.36, 0.18),
        (0.0074, 0.16, 0.32),
        (0.0132, 0.18, 0.12),
        (0.0215, 0.09, 0.14),
    ]
    for d_s, gl, gr in taps:
        d = int(round(d_s * SR))
        if d < len(st):
            out[d:, 0] += st[:-d, 1] * gl * mix
            out[d:, 1] += st[:-d, 0] * gr * mix
    return out


def master_ping(st: np.ndarray, target_peak_db: float = -1.3, drive: float = 1.12, tail_fade_ms: float = 120.0) -> np.ndarray:
    st = st - np.mean(st, axis=0, keepdims=True)
    st = highpass(st, 320.0, order=2)
    # Natural smooth cosine tail fade -> zero spectral cliff!
    fo = min(len(st) // 2, int(round(tail_fade_ms * 1e-3 * SR)))
    st[-fo:, :] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo))))[:, None]
    pk = np.max(np.abs(st)) + 1e-12
    st = st / pk
    st = np.tanh(st * drive) / np.tanh(drive)
    pk2 = np.max(np.abs(st)) + 1e-12
    st = st * (db_to_lin(target_peak_db) / pk2)
    return st.astype(np.float32)


def build_candidate_a(raw: dict[str, np.ndarray]) -> np.ndarray:
    """A. 经典加兰德钢夹清鸣 (Classic Garand Steel Ping, 0.74 s):
    Pure iconic M1 Garand en-bloc spring-steel ping: crisp steel-on-steel receiver ejection clink
    + real XM108 spring-steel fly-off transient pitched onto 3180 Hz + smooth singing Garand ring.
    """
    dur_s = 0.74
    buf = np.zeros((int(SR * dur_s), 2), dtype=np.float64)

    # Real metallic fly-off spring ping pitched 4181 -> 3180 Hz + real steel mag-drop clink transient + 1911 latch snap
    s_spoon = highpass(pitch_speed(slice_env(raw["spoon_ping"], 0.0, 320.0, 0.1, 95.0), 0.761), 1500.0)
    s_snap  = highpass(slice_env(raw["n9_slide"], 108.5, 24.0, 0.1, 10.0), 1200.0)
    pk_md = int(np.argmax(np.abs(raw["metal_drop"])))
    s_clink = bandpass(pitch_speed(slice_env(raw["metal_drop"], max(0.0, pk_md / SR * 1000.0 - 2.0), 42.0, 0.1, 20.0), 1.45), 1100.0, 11000.0, order=3)

    place_layer(buf, norm_peak(s_snap,  -2.6), 0.0, 1.0, 0.94)
    place_layer(buf, norm_peak(s_clink, -3.2), 0.2, 0.94, 1.0)
    place_layer(buf, norm_peak(s_spoon, -3.4), 0.0, 0.96, 1.0)

    # Iconic M1 Garand spring-steel en-bloc clip modes (~3180 Hz G7, smooth subtle 8.5 Hz shimmer!)
    modes = synth_garand_clip_modes(
        dur_s=dur_s,
        f0_hz=3180.0,
        beat_hz=8.5,
        decay_s=0.205,
        overtone_ratios=[
            (0.502, 0.11, 0.24),
            (1.485, 0.26, 0.38),
            (1.988, 0.20, 0.34),
            (2.690, 0.24, 0.18),
            (3.480, 0.16, 0.11),
            (4.320, 0.10, 0.07),
        ],
        spin_hz=12.0,
        spin_depth=0.055,
        pitch_drop_pct=0.0055,
        seed=191101,
    )
    place_layer(buf, norm_peak(modes, -1.6), 0.5, 1.0)
    buf = stereo_early_ref(buf, mix=0.14)
    buf = peaking_eq(buf, 3185.0, +1.6, q=2.0)
    buf = peaking_eq(buf, 6400.0, +1.5, q=1.3)
    return master_ping(buf, -1.3, drive=1.12, tail_fade_ms=155.0)


def build_candidate_b(raw: dict[str, np.ndarray]) -> np.ndarray:
    """B. 死眼鎏金黄铜脆叮 (Deadeye Gold-Brass Ping, 0.82 s):
    Legendary Deadeye signature: crisp Garand steel-clip strike fused with a warm 24K golden brass
    shell-casing resonance (2860 Hz fundamental + luminous pure-fifth 4290 Hz + golden octave 5720 Hz).
    """
    dur_s = 0.82
    buf = np.zeros((int(SR * dur_s), 2), dtype=np.float64)

    s_spoon = highpass(pitch_speed(slice_env(raw["spoon_ping"], 0.0, 340.0, 0.1, 100.0), 0.684), 1300.0)
    s_snap  = highpass(slice_env(raw["n9_slide"], 108.5, 26.0, 0.1, 12.0), 1100.0)
    pk_md = int(np.argmax(np.abs(raw["metal_drop"])))
    s_clink = bandpass(pitch_speed(slice_env(raw["metal_drop"], max(0.0, pk_md / SR * 1000.0 - 2.0), 46.0, 0.1, 22.0), 1.28), 950.0, 10500.0, order=3)

    place_layer(buf, norm_peak(s_snap,  -2.8), 0.0, 1.0, 0.95)
    place_layer(buf, norm_peak(s_clink, -3.5), 0.3, 0.95, 1.0)
    place_layer(buf, norm_peak(s_spoon, -3.6), 0.0, 0.95, 1.0)

    modes = synth_garand_clip_modes(
        dur_s=dur_s,
        f0_hz=2860.0,
        beat_hz=6.8,
        decay_s=0.245,
        overtone_ratios=[
            (0.500, 0.16, 0.34),
            (1.499, 0.34, 0.62),
            (2.002, 0.26, 0.46),
            (2.745, 0.22, 0.20),
            (3.005, 0.16, 0.26),
            (3.990, 0.11, 0.12),
        ],
        spin_hz=10.5,
        spin_depth=0.045,
        pitch_drop_pct=0.0045,
        seed=191102,
    )
    place_layer(buf, norm_peak(modes, -1.5), 0.4, 1.0)
    buf = stereo_early_ref(buf, mix=0.16)
    buf = peaking_eq(buf, 2865.0, +1.5, q=2.0)
    buf = peaking_eq(buf, 4290.0, +1.8, q=1.8)
    buf = peaking_eq(buf, 8200.0, +1.6, q=1.2)
    return master_ping(buf, -1.3, drive=1.12, tail_fade_ms=180.0)


def build_candidate_c(raw: dict[str, np.ndarray]) -> np.ndarray:
    """C. 高亢警长钢星锐叮 (Sheriff Spur High Ping, 0.68 s):
    High-register, ultra-piercing Western gunslinger ping (3560 Hz A7) with crisp steel ejection clink
    + tiny 18 ms secondary micro-bounce — razor sharp, instant combat cut-through.
    """
    dur_s = 0.68
    buf = np.zeros((int(SR * dur_s), 2), dtype=np.float64)

    s_spoon  = highpass(pitch_speed(slice_env(raw["spoon_ping"], 0.0, 290.0, 0.1, 80.0), 0.852), 1800.0)
    s_snap   = highpass(slice_env(raw["n9_slide"], 108.5, 20.0, 0.1, 9.0), 1500.0)
    pk_md = int(np.argmax(np.abs(raw["metal_drop"])))
    s_clink  = bandpass(pitch_speed(slice_env(raw["metal_drop"], max(0.0, pk_md / SR * 1000.0 - 2.0), 36.0, 0.1, 16.0), 1.65), 1400.0, 12500.0, order=3)
    s_bounce = highpass(pitch_speed(slice_env(raw["spoon_ping"], 0.0, 58.0, 0.1, 22.0), 1.18), 3200.0)

    place_layer(buf, norm_peak(s_snap,   -2.4), 0.0, 1.0, 0.95)
    place_layer(buf, norm_peak(s_clink,  -3.0), 0.2, 0.94, 1.0)
    place_layer(buf, norm_peak(s_spoon,  -3.2), 0.0, 0.96, 1.0)
    place_layer(buf, norm_peak(s_bounce, -10.5), 18.0, 0.85, 1.0)

    modes = synth_garand_clip_modes(
        dur_s=dur_s,
        f0_hz=3560.0,
        beat_hz=10.5,
        decay_s=0.185,
        overtone_ratios=[
            (1.415, 0.26, 0.38),
            (1.995, 0.22, 0.30),
            (2.580, 0.22, 0.16),
            (3.320, 0.15, 0.10),
        ],
        spin_hz=14.0,
        spin_depth=0.055,
        pitch_drop_pct=0.006,
        seed=191103,
    )
    place_layer(buf, norm_peak(modes, -1.6), 0.3, 1.0)
    buf = stereo_early_ref(buf, mix=0.11)
    buf = peaking_eq(buf, 3565.0, +1.8, q=2.2)
    buf = peaking_eq(buf, 7150.0, +1.5, q=1.4)
    return master_ping(buf, -1.3, drive=1.14, tail_fade_ms=145.0)


def build_candidate_d(raw: dict[str, np.ndarray]) -> np.ndarray:
    """D. 赏金决算共鸣重叮 (Bounty Verdict Resonant Ping, 0.90 s):
    Heroic legendary climax: authentic Garand clip ping (3120 Hz) supported underneath by a subtle
    golden Western high-noon bell chord swell + luminous long shimmering tail.
    """
    dur_s = 0.90
    buf = np.zeros((int(SR * dur_s), 2), dtype=np.float64)

    s_spoon = highpass(pitch_speed(slice_env(raw["spoon_ping"], 0.0, 350.0, 0.1, 100.0), 0.746), 1400.0)
    s_snap  = highpass(slice_env(raw["n9_slide"], 108.5, 24.0, 0.1, 10.0), 1200.0)
    pk_md = int(np.argmax(np.abs(raw["metal_drop"])))
    s_clink = bandpass(pitch_speed(slice_env(raw["metal_drop"], max(0.0, pk_md / SR * 1000.0 - 2.0), 44.0, 0.1, 20.0), 1.38), 1000.0, 11000.0, order=3)
    s_bell  = bandpass(pitch_speed(slice_env(raw["dawn_chime"], 125.0, 480.0, 2.0, 220.0), 1.328), 900.0, 7500.0, order=3)

    place_layer(buf, norm_peak(s_snap,  -2.8), 0.0, 1.0, 0.95)
    place_layer(buf, norm_peak(s_clink, -3.5), 0.2, 0.94, 1.0)
    place_layer(buf, norm_peak(s_spoon, -3.6), 0.0, 0.96, 1.0)
    place_layer(buf, norm_peak(s_bell,  -9.6), 3.0, 0.92, 1.0)

    modes = synth_garand_clip_modes(
        dur_s=dur_s,
        f0_hz=3120.0,
        beat_hz=6.2,
        decay_s=0.285,
        overtone_ratios=[
            (0.500, 0.22, 0.56),
            (0.750, 0.12, 0.44),
            (1.500, 0.32, 0.60),
            (2.003, 0.25, 0.45),
            (2.710, 0.20, 0.20),
            (3.520, 0.13, 0.12),
        ],
        spin_hz=10.0,
        spin_depth=0.04,
        pitch_drop_pct=0.0045,
        seed=191104,
    )
    place_layer(buf, norm_peak(modes, -1.6), 0.4, 1.0)
    buf = stereo_early_ref(buf, mix=0.20)
    buf = peaking_eq(buf, 1560.0, +1.5, q=1.8)
    buf = peaking_eq(buf, 3125.0, +1.6, q=2.0)
    buf = peaking_eq(buf, 6250.0, +1.6, q=1.4)
    return master_ping(buf, -1.3, drive=1.12, tail_fade_ms=210.0)


def analyze_metrics(st: np.ndarray) -> dict:
    mono = st.mean(axis=1).astype(np.float64)
    ab = np.abs(mono)
    pk = float(np.max(np.abs(st)))
    rms_all = float(np.sqrt(np.mean(mono * mono) + 1e-12))
    n150 = min(len(mono), int(0.150 * SR))
    punch150 = float(np.sqrt(np.mean(mono[:n150] ** 2) + 1e-12))

    pk_m = float(np.max(ab)) + 1e-12
    i10 = int(np.argmax(ab >= pk_m * 0.10))
    i90 = int(np.argmax(ab >= pk_m * 0.90))
    lead_ms = i10 / SR * 1000.0
    atk_ms = max(0.0, (i90 - i10) / SR * 1000.0)

    spec = np.abs(np.fft.rfft(mono)) ** 2
    freqs = np.fft.rfftfreq(len(mono), 1.0 / SR)
    tot = float(np.sum(spec) + 1e-12)
    dom_hz = float(freqs[int(np.argmax(spec))])
    b_mid = float(np.sum(spec[(freqs >= 500.0) & (freqs < 2500.0)]) / tot * 100.0)
    b_hi  = float(np.sum(spec[freqs >= 2500.0]) / tot * 100.0)

    l, r = st[:, 0].astype(np.float64), st[:, 1].astype(np.float64)
    corr = float(np.dot(l, r) / (np.linalg.norm(l) * np.linalg.norm(r) + 1e-12))
    return {
        "duration_s": round(len(mono) / SR, 3),
        "peak_dbfs": round(lin_to_db(pk), 2),
        "rms_dbfs": round(lin_to_db(rms_all), 2),
        "punch150_dbfs": round(lin_to_db(punch150), 2),
        "lead_silence_ms": round(lead_ms, 2),
        "attack_10_90_ms": round(atk_ms, 2),
        "dominant_hz": round(dom_hz, 1),
        "mid_500_2500_pct": round(b_mid, 1),
        "hi_gt2500_pct": round(b_hi, 1),
        "stereo_corr": round(corr, 3),
        "clipped_samples": int(np.sum(np.abs(st) >= 0.999)),
    }


def render_qa_sheet(items: list[tuple[str, str, np.ndarray, dict]]) -> None:
    W, H = 1800, 1280
    img = Image.new("RGB", (W, H), (14, 16, 22))
    draw = ImageDraw.Draw(img)
    try:
        f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24)
        f_sub   = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 16)
        f_sm    = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 13)
    except Exception:
        f_title = f_sub = f_sm = ImageFont.load_default()

    draw.text((24, 16), "M1911 Deadeye Bounty 7th Finale Shot SFX (M1 Garand 'PING!' Inspired) — 4 Audition Candidates QC", fill=(248, 212, 118), font=f_title)

    row_h = 285
    for idx, (fname, label, st, m) in enumerate(items):
        y0 = 62 + idx * (row_h + 14)
        draw.rectangle([20, y0, W - 20, y0 + row_h], fill=(20, 23, 32), outline=(88, 72, 42), width=1)
        info = (
            f"{label}  |  dur={m['duration_s']:.2f}s  dom={m['dominant_hz']:.0f}Hz  "
            f"peak={m['peak_dbfs']:.2f}dBFS  rms={m['rms_dbfs']:.2f}dBFS  punch150={m['punch150_dbfs']:.2f}dBFS  "
            f"lead={m['lead_silence_ms']:.2f}ms  atk={m['attack_10_90_ms']:.2f}ms  Hi>2.5k={m['hi_gt2500_pct']:.1f}%"
        )
        draw.text((34, y0 + 8), info, fill=(250, 234, 192), font=f_sub)

        wx0, wy0, ww, wh = 34, y0 + 38, 820, 232
        draw.rectangle([wx0, wy0, wx0 + ww, wy0 + wh], fill=(11, 13, 19), outline=(62, 52, 34), width=1)
        mid_y = wy0 + wh // 2
        draw.line([(wx0, mid_y), (wx0 + ww, mid_y)], fill=(54, 48, 36), width=1)
        mono = st.mean(axis=1)
        step = max(1, len(mono) // ww)
        for px in range(ww):
            s0 = px * step
            s1 = min(len(mono), s0 + step)
            if s0 >= len(mono):
                break
            seg = mono[s0:s1]
            ya = int(mid_y - float(np.max(seg)) * (wh * 0.45))
            yb = int(mid_y - float(np.min(seg)) * (wh * 0.45))
            draw.line([(wx0 + px, ya), (wx0 + px, yb)], fill=(246, 196, 74), width=1)
        draw.text((wx0 + 8, wy0 + 6), f"Waveform ({fname})", fill=(235, 206, 132), font=f_sm)

        sx0, sy0, sw, sh = 880, y0 + 38, 886, 232
        f_ax, _, Sxx = signal.spectrogram(mono, fs=SR, nperseg=1024, noverlap=896, window="hann")
        Sdb = 10.0 * np.log10(Sxx + 1e-12)
        Sdb = np.clip((Sdb - (np.max(Sdb) - 68.0)) / 68.0, 0.0, 1.0)
        log_f = np.geomspace(16000.0, 250.0, sh)
        spec_img = np.zeros((sh, Sdb.shape[1], 3), dtype=np.uint8)
        for r_i, fq in enumerate(log_f):
            fi = int(np.argmin(np.abs(f_ax - fq)))
            v = Sdb[fi]
            # Royal blued-navy -> amber gold -> bright molten white-gold palette
            spec_img[r_i, :, 0] = np.clip((v ** 0.72) * 255.0, 0, 255).astype(np.uint8)
            spec_img[r_i, :, 1] = np.clip((v ** 1.10) * 232.0, 0, 255).astype(np.uint8)
            spec_img[r_i, :, 2] = np.clip((v ** 2.35) * 220.0 + (1.0 - v) * 24.0, 0, 255).astype(np.uint8)
        sp_pil = Image.fromarray(spec_img).resize((sw, sh), Image.BILINEAR)
        img.paste(sp_pil, (sx0, sy0))
        draw.rectangle([sx0, sy0, sx0 + sw, sy0 + sh], outline=(62, 52, 34), width=1)
        for fq_lbl in (12000, 6000, 3200, 1500, 500):
            ri = int(np.argmin(np.abs(log_f - fq_lbl)))
            draw.line([(sx0, sy0 + ri), (sx0 + 10, sy0 + ri)], fill=(255, 240, 160), width=1)
            draw.text((sx0 + 14, sy0 + ri - 7), f"{fq_lbl}Hz", fill=(255, 240, 175), font=f_sm)

    out_rev = REV_DIR / "DeadeyeFinalePing_4Candidates_QA.png"
    out_art = ART_DIR / "DeadeyeFinalePing_4Candidates_QA.png"
    img.save(out_rev)
    img.save(out_art)
    print(f"AUDIO_QA_SHEET_SAVED: {out_rev}", flush=True)


def main() -> None:
    raw = {k: load_mono(p) for k, p in SOURCES.items()}
    defs = [
        ("01_A_ClassicGarand_SteelPing.wav",    "A. 经典加兰德钢夹清鸣 (Classic Garand 3.18kHz)",  build_candidate_a(raw)),
        ("02_B_Deadeye_GoldBrassPing.wav",      "B. 死眼鎏金黄铜脆叮 (Gold-Brass Fifth 2.86kHz)",    build_candidate_b(raw)),
        ("03_C_SheriffSpur_HighPing.wav",       "C. 高亢警长钢星锐叮 (High Sheriff 3.56kHz + Bounce)", build_candidate_c(raw)),
        ("04_D_BountyVerdict_ResonantPing.wav", "D. 赏金决算共鸣重叮 (Garand + Golden Bell Halo)",    build_candidate_d(raw)),
    ]

    qa_items = []
    manifest_cands = []
    for fname, label, st in defs:
        out_p = CAND_DIR / fname
        sf.write(str(out_p), st, SR, subtype="PCM_24")
        m = analyze_metrics(st)
        qa_items.append((fname, label, st, m))
        manifest_cands.append({"file": str(out_p), "name": fname, "label": label, "metrics": m, "sha256": sha256_file(out_p)})
        print(f"CAND {fname:36s} {json.dumps(m, ensure_ascii=False)}", flush=True)

    # 1) Solo Audition Strip: A x2 | B x2 | C x2 | D x2
    gap_rep = np.zeros((int(0.55 * SR), 2), dtype=np.float32)
    gap_grp = np.zeros((int(1.10 * SR), 2), dtype=np.float32)
    solo_chunks = []
    for i, (_, _, st) in enumerate(defs):
        solo_chunks.extend([st, gap_rep, st, gap_grp if i < len(defs) - 1 else np.zeros((int(0.35 * SR), 2), dtype=np.float32)])
    p_solo = CAND_DIR / "PREVIEW_All4_Solo.wav"
    sf.write(str(p_solo), np.concatenate(solo_chunks, axis=0), SR, subtype="PCM_24")

    # 2) Layered With Real M1911 Gunshot Audition Strip:
    #    [Dry M1911 Shot Baseline] -> [M1911 + 28ms Garand Ping for A/B/C/D x2!]
    #    (28 ms post-gunshot crack mirrors authentic M1 Garand slide-rebound clip ejection timing!)
    gun_m = slice_env(raw["n9_fire"], 42.0, 620.0, 0.2, 130.0)
    gun_m = norm_peak(gun_m, -3.5)
    gun_st = np.stack([gun_m, gun_m], axis=1).astype(np.float32)

    def layer_shot_and_ping(ping_st: np.ndarray, delay_ms: float = 28.0, ping_db: float = -1.2) -> np.ndarray:
        i0 = int(round(delay_ms * 1e-3 * SR))
        n_tot = max(len(gun_st), i0 + len(ping_st))
        out = np.zeros((n_tot, 2), dtype=np.float64)
        out[: len(gun_st)] += gun_st
        out[i0 : i0 + len(ping_st)] += ping_st.astype(np.float64) * db_to_lin(ping_db)
        pk = np.max(np.abs(out)) + 1e-12
        if pk > db_to_lin(-1.0):
            out *= db_to_lin(-1.0) / pk
        return out.astype(np.float32)

    gap_shot = np.zeros((int(0.55 * SR), 2), dtype=np.float32)
    gap_sec  = np.zeros((int(1.15 * SR), 2), dtype=np.float32)
    layer_chunks = [gun_st, gap_sec]
    for i, (_, _, st) in enumerate(defs):
        ls = layer_shot_and_ping(st, delay_ms=28.0, ping_db=-1.2)
        layer_chunks.extend([ls, gap_shot, ls, gap_sec if i < len(defs) - 1 else np.zeros((int(0.35 * SR), 2), dtype=np.float32)])
    p_layer = CAND_DIR / "PREVIEW_All4_With_M1911_Shot.wav"
    sf.write(str(p_layer), np.concatenate(layer_chunks, axis=0), SR, subtype="PCM_24")

    render_qa_sheet(qa_items)

    prov = {
        "feature": "M1911DeadeyeBounty_FinaleGarandPingSFX",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline_note": "Colab Ultra Audio Worker offline (tunnel EOF); per ue5-audio-workflow realistic firearm/metallic guideline, authored locally at 48kHz/24-bit Stereo combining real project metallic transients (XM108 spring spoon ping, N9 slide snap, M16Dawn chime) + physical U-shaped spring-steel en-bloc clip modal synthesis.",
        "sample_rate": SR,
        "bit_depth": 24,
        "channels": 2,
        "sources": {k: {"path": str(p), "sha256": sha256_file(p)} for k, p in SOURCES.items()},
        "candidates": manifest_cands,
        "previews": {
            "solo": str(p_solo),
            "with_m1911_shot": str(p_layer),
        },
    }
    (OUT_BASE / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP3A_GARAND_PING_CANDIDATES_OK", flush=True)


if __name__ == "__main__":
    main()
