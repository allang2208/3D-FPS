"""Step 7a (M1911 Split-Bolt Audio): Compose 3 distinct, razor-sharp 48 kHz / 24-bit Stereo
departure SFX candidates for the M1911 Split-Bolt 50% electric-blue curved homing bullet,
plus Solo and Layered-Over-M1911 audition strips, objective acoustic QC, provenance.json,
and a Waveform + Log-Spectrogram QA sheet.

Candidates:
  01_A_SplitArc_Needle.wav     — High-tech split-bolt magnetic snap + rapid arcing plasma needle zip (0.34s)
  02_B_HyperWhip_RailCrack.wav — Grounded supersonic whip-crack + cold steel rail slice + tight titanium ping (0.30s)
  03_C_Sapphire_ChimeZing.wav  — Crystalline sapphire blade fracture + crisp harmonic shimmer sting (0.40s)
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

OUT_BASE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Audio")
CAND_DIR = OUT_BASE / "Candidates"
REV_DIR  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\Audio")
ART_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\1f8b08d5-9c97-4e8d-b0c8-864fc282b055\M1911SplitBolt_GameR3")

CAND_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)
ART_DIR.mkdir(parents=True, exist_ok=True)

SOURCES = {
    "n9_fire":      Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\NightjarN9_20261217\Game_R1\Export\Audio\S_N9_Fire.wav"),
    "energy_fire":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4EnergyAccelerator_20261213\Audio\Masters\SW_M4Energy_DischargeFire.wav"),
    "energy_latch": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4EnergyAccelerator_20261213\Audio\Masters\SW_M4Energy_Charge_End.wav"),
    "needle_fire":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\Audio\Master48k\S_CrystalResearcher_NeedleFire.wav"),
    "blade_slice":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHood\Game_R5\Masters\S_BriarHood_Slice.wav"),
    "whip_crack":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie\Audio\Master\S_ForemanZombie_Whip.wav"),
    "crystal_rip":  Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\Audio\Master48k\S_OreSpider_CrystalRip.wav"),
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
    """Crisp varispeed pitch/time shift (preserves razor transient phase!)."""
    n_out = max(16, int(round(len(x) / factor)))
    t_in = np.linspace(0.0, len(x) - 1, n_out, dtype=np.float64)
    return np.interp(t_in, np.arange(len(x), dtype=np.float64), x)


def highpass(x: np.ndarray, hz: float, order: int = 4) -> np.ndarray:
    sos = signal.butter(order, hz / (0.5 * SR), btype="highpass", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def lowpass(x: np.ndarray, hz: float, order: int = 4) -> np.ndarray:
    sos = signal.butter(order, min(hz, SR * 0.48) / (0.5 * SR), btype="lowpass", output="sos")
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
    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return signal.lfilter(b, a, x, axis=0)


def slice_env(x: np.ndarray, start_ms: float, dur_ms: float, fade_in_ms: float = 0.5, fade_out_ms: float = 25.0) -> np.ndarray:
    i0 = max(0, int(round(start_ms * 1e-3 * SR)))
    n  = max(16, int(round(dur_ms * 1e-3 * SR)))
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


def norm_rms(x: np.ndarray, target_db: float = -18.0) -> np.ndarray:
    rms = np.sqrt(np.mean(x * x) + 1e-12)
    return x * (db_to_lin(target_db) / rms)


def norm_peak(x: np.ndarray, target_db: float = -6.0) -> np.ndarray:
    pk = np.max(np.abs(x)) + 1e-12
    return x * (db_to_lin(target_db) / pk)


def place_layer(buf: np.ndarray, seg: np.ndarray, offset_ms: float, gain_l: float, gain_r: float | None = None) -> None:
    if gain_r is None:
        gain_r = gain_l
    i0 = max(0, int(round(offset_ms * 1e-3 * SR)))
    n  = min(len(seg), len(buf) - i0)
    if n <= 0:
        return
    if seg.ndim == 1:
        buf[i0 : i0 + n, 0] += seg[:n] * gain_l
        buf[i0 : i0 + n, 1] += seg[:n] * gain_r
    else:
        buf[i0 : i0 + n, 0] += seg[:n, 0] * gain_l
        buf[i0 : i0 + n, 1] += seg[:n, 1] * gain_r


def stereo_micro_widen(mono: np.ndarray, delay_ms: float = 0.45, hp_side_hz: float = 1800.0, side_gain: float = 0.28) -> np.ndarray:
    """Monocompatible subtle stereo shimmer on HF tail only (keeps core transient dead-center!)."""
    d = max(1, int(round(delay_ms * 1e-3 * SR)))
    hf = highpass(mono, hp_side_hz, order=3)
    delayed = np.zeros_like(hf)
    delayed[d:] = hf[:-d]
    side = (hf - delayed) * side_gain
    return np.stack([mono + side, mono - side], axis=1)


def soft_limit_master(st: np.ndarray, target_peak_db: float = -1.3, drive: float = 1.18) -> np.ndarray:
    # Remove DC offset, apply gentle transparent soft-knee limiter, preserve crisp transient.
    st = st - np.mean(st, axis=0, keepdims=True)
    st = highpass(st, 220.0, order=2)
    pk = np.max(np.abs(st)) + 1e-12
    st = st / pk
    # Transparent soft saturation only on top 1.5 dB
    st = np.tanh(st * drive) / np.tanh(drive)
    # Clean 18 ms tail fade to exact zero
    fo = min(len(st) // 3, int(0.018 * SR))
    st[-fo:, :] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo))))[:, None]
    # Final peak normalize to -1.3 dBFS
    pk2 = np.max(np.abs(st)) + 1e-12
    st = st * (db_to_lin(target_peak_db) / pk2)
    return st.astype(np.float32)


def build_candidate_a(raw: dict[str, np.ndarray]) -> np.ndarray:
    """Candidate A — 'SplitArc Needle' (裂栓电弧针鸣, 0.34 s):
    Ultra-crisp metallic split-bolt latch snap + high-velocity curving plasma arc needle zip
    + delicate electric-blue ionized crackle tail.
    """
    dur_s = 0.34
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    buf = np.zeros((n, 2), dtype=np.float64)

    # Layer 1 (0 ms): Razor metallic split-bolt impulse (BriarHood slice + M4Energy latch peak)
    s_slice = highpass(pitch_speed(slice_env(raw["blade_slice"], 0.0, 95.0, 0.2, 30.0), 1.35), 1400.0)
    s_latch = highpass(slice_env(raw["energy_latch"], 294.0, 46.0, 0.3, 18.0), 900.0)
    place_layer(buf, norm_peak(s_slice, -4.5), 0.0, 1.0, 0.96)
    place_layer(buf, norm_peak(s_latch, -3.5), 0.0, 0.95, 1.0)

    # Layer 2 (2 ms): Accelerated crystalline needle zip (real source sped up 1.32x for tight focus)
    s_needle = highpass(pitch_speed(slice_env(raw["needle_fire"], 96.0, 210.0, 1.0, 80.0), 1.32), 1100.0)
    s_needle = peaking_eq(s_needle, 3600.0, -2.5, q=1.8)
    place_layer(buf, stereo_micro_widen(norm_peak(s_needle, -6.0), 0.55, 2200.0, 0.30), 2.0, 1.0)

    # Layer 3 (0 ms): Physical-modeled curved-arc supersonic plasma chirp (7.8k -> 3.0k -> 4.8k curve!)
    # Mirrors the visual curved blue trajectory leaving the split-bolt seam!
    f_inst = 2950.0 + 4900.0 * np.exp(-t / 0.020) + 1950.0 * (1.0 - np.exp(-t / 0.042)) * np.exp(-t / 0.110)
    phase = 2.0 * np.pi * np.cumsum(f_inst) / SR
    fm_mod = 0.72 * np.sin(2.0 * np.pi * 1.49 * np.cumsum(f_inst) / SR) * np.exp(-t / 0.042)
    arc_env = (1.0 - np.exp(-t / 0.0006)) * np.exp(-t / 0.048)
    arc_sig = (np.sin(phase + fm_mod) + 0.35 * np.sin(2.0 * phase + 0.4)) * arc_env
    # Crisp 0.5 ms broadband spark-impulse at t=0
    rng = np.random.default_rng(20261227)
    spark_noise = bandpass(rng.standard_normal(n), 4200.0, 13500.0, order=3)
    # Sparse micro-arc crackle envelope in the blue ionized wake
    crackle_gate = (rng.random(n) > 0.9960).astype(np.float64)
    crackle_kern = np.exp(-np.arange(int(0.004 * SR)) / (0.0007 * SR))
    crackle = np.convolve(crackle_gate, crackle_kern, mode="same") * spark_noise * np.exp(-t / 0.088) * (t > 0.005)
    snap_burst = spark_noise * np.exp(-t / 0.0050)

    arc_mix = norm_peak(arc_sig, -6.8) + norm_peak(snap_burst, -5.8) + norm_peak(crackle, -12.5)
    place_layer(buf, stereo_micro_widen(arc_mix, 0.72, 2400.0, 0.36), 0.0, 1.0)

    # Gentle polish EQ: open 6.5 kHz air sheen, keep 3.4 kHz controlled
    buf = peaking_eq(buf, 3400.0, -2.0, q=1.6)
    buf = peaking_eq(buf, 6800.0, +2.4, q=1.1)
    # Smooth 55 ms tail taper -> zero spectral cliff at right edge
    fo = int(0.055 * SR)
    buf[-fo:, :] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo))))[:, None]
    return soft_limit_master(buf, -1.3, drive=1.15)


def build_candidate_b(raw: dict[str, np.ndarray]) -> np.ndarray:
    """Candidate B — 'HyperWhip RailCrack' (超音速钢弦裂空, 0.30 s):
    Tactile, grounded hard-surface supersonic whip-crack + cold steel rail edge + tight titanium ping.
    Zero sci-fi pew; maximum ballistic velocity & razor lethality.
    """
    dur_s = 0.30
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    buf = np.zeros((n, 2), dtype=np.float64)

    # Layer 1 (0 ms): Real supersonic whip crack transient aligned right on exact 315.5 ms crack crest (<1.5ms attack!)
    s_whip = highpass(slice_env(raw["whip_crack"], 315.5, 115.0, 0.15, 45.0), 650.0)
    s_whip = peaking_eq(s_whip, 5500.0, +2.8, q=1.2)
    place_layer(buf, norm_peak(s_whip, -2.5), 0.0, 1.0, 0.98)

    # Layer 2 (0 ms): Cold steel razor blade slice + tight high-passed rail shock crest
    s_slice = highpass(pitch_speed(slice_env(raw["blade_slice"], 0.0, 125.0, 0.15, 42.0), 1.15), 1100.0)
    s_rail  = bandpass(slice_env(raw["energy_fire"], 62.0, 90.0, 0.25, 48.0), 1800.0, 12000.0, order=3)
    place_layer(buf, norm_peak(s_slice, -4.0), 0.2, 0.96, 1.0)
    place_layer(buf, stereo_micro_widen(norm_peak(s_rail, -6.2), 0.38, 2000.0, 0.25), 0.0, 1.0)

    # Layer 3 (2 ms): Tight supersonic steel-wire Doppler zing + titanium harmonic ping (clean fast decay, zero beep!)
    f_zing = 2100.0 + 4800.0 * np.exp(-t / 0.014)
    ph_z = 2.0 * np.pi * np.cumsum(f_zing) / SR
    zing_env = (1.0 - np.exp(-t / 0.0005)) * np.exp(-t / 0.028)
    # Inharmonic titanium ring partials (tight 48ms cold metallic shimmer)
    ti_modes = (
        0.55 * np.sin(2.0 * np.pi * 3840.0 * t) * np.exp(-t / 0.046)
        + 0.38 * np.sin(2.0 * np.pi * 5790.0 * t + 0.9) * np.exp(-t / 0.036)
        + 0.25 * np.sin(2.0 * np.pi * 8340.0 * t + 1.7) * np.exp(-t / 0.025)
    ) * (1.0 - np.exp(-t / 0.0009))

    # Crisp air-shear hiss tail (supersonic vortex wake)
    rng = np.random.default_rng(20261228)
    shear = bandpass(rng.standard_normal(n), 3200.0, 11500.0, order=3) * (1.0 - np.exp(-t / 0.0008)) * np.exp(-t / 0.052)
    steel_mix = norm_peak(np.sin(ph_z) * zing_env, -8.2) + norm_peak(ti_modes, -10.0) + norm_peak(shear, -7.5)
    place_layer(buf, stereo_micro_widen(steel_mix, 0.50, 2600.0, 0.30), 1.0, 1.0)

    buf = peaking_eq(buf, 2800.0, -1.8, q=1.5)
    buf = peaking_eq(buf, 7500.0, +2.0, q=1.1)
    fo = int(0.050 * SR)
    buf[-fo:, :] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo))))[:, None]
    return soft_limit_master(buf, -1.3, drive=1.22)


def build_candidate_c(raw: dict[str, np.ndarray]) -> np.ndarray:
    """Candidate C — 'Sapphire ChimeZing' (蓝宝石晶刃鸣弦, 0.38 s):
    High-luxury legendary signature: crisp sapphire crystal fracture transient + pure radiant harmonic
    two-tone crystalline sting (F#7 + C#8 subtle lock-on glint) + fine icy air tail.
    """
    dur_s = 0.38
    n = int(SR * dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    buf = np.zeros((n, 2), dtype=np.float64)

    # Layer 1 (0 ms): Razor sapphire crystal fracture + needle fire transient (tightened to <1.5ms attack!)
    s_rip    = highpass(pitch_speed(slice_env(raw["crystal_rip"], 31.5, 135.0, 0.15, 55.0), 1.48), 1800.0)
    s_needle = highpass(pitch_speed(slice_env(raw["needle_fire"], 108.0, 175.0, 0.25, 70.0), 1.25), 1400.0)
    s_click  = highpass(slice_env(raw["energy_latch"], 302.0, 28.0, 0.15, 12.0), 1600.0)
    place_layer(buf, norm_peak(s_rip, -4.5), 0.0, 1.0, 0.94)
    place_layer(buf, norm_peak(s_click, -4.2), 0.0, 0.94, 1.0)
    place_layer(buf, stereo_micro_widen(norm_peak(s_needle, -6.8), 0.60, 2400.0, 0.34), 1.5, 1.0)

    # Layer 2 (0.5 ms): Radiant sapphire harmonic resonance (crisp lock-on pitch glint + organic crystal decay)
    glide = 1.0 - 0.032 * np.exp(-t / 0.010)
    f0 = 2960.0 * glide  # F#7 crisp crystalline ping
    p0 = 2.0 * np.pi * np.cumsum(f0) / SR
    p1 = 2.0 * np.pi * np.cumsum(f0 * 1.4983) / SR  # Pure fifth C#8
    p2 = 2.0 * np.pi * np.cumsum(f0 * 2.003) / SR   # Radiant octave shimmer
    p3 = 2.0 * np.pi * np.cumsum(f0 * 3.012) / SR   # High glass edge

    atk = 1.0 - np.exp(-t / 0.0005)
    chime_l = atk * (
        0.52 * np.sin(p0) * np.exp(-t / 0.078)
        + 0.36 * np.sin(p1 + 0.3) * np.exp(-t / 0.062)
        + 0.24 * np.sin(p2 + 0.8) * np.exp(-t / 0.048)
        + 0.14 * np.sin(p3 + 1.4) * np.exp(-t / 0.032)
    )
    p1r = 2.0 * np.pi * np.cumsum(f0 * 1.4983 + 5.5) / SR
    p2r = 2.0 * np.pi * np.cumsum(f0 * 2.003 - 7.0) / SR
    chime_r = atk * (
        0.52 * np.sin(p0) * np.exp(-t / 0.078)
        + 0.36 * np.sin(p1r + 0.5) * np.exp(-t / 0.062)
        + 0.24 * np.sin(p2r + 1.1) * np.exp(-t / 0.048)
        + 0.14 * np.sin(p3 + 1.9) * np.exp(-t / 0.032)
    )
    chime_st = np.stack([chime_l, chime_r], axis=1)
    chime_st = norm_peak(chime_st, -5.6)

    # Layer 3 (0 ms): Fine glassy air-blade swoop tail
    rng = np.random.default_rng(20261229)
    air = bandpass(rng.standard_normal(n), 5500.0, 14500.0, order=3) * atk * np.exp(-t / 0.075)
    place_layer(buf, chime_st, 0.5, 1.0)
    place_layer(buf, stereo_micro_widen(norm_peak(air, -10.0), 0.80, 4000.0, 0.40), 0.0, 1.0)

    buf = peaking_eq(buf, 3100.0, -2.2, q=2.0)
    buf = peaking_eq(buf, 8500.0, +2.0, q=1.2)
    fo = int(0.065 * SR)
    buf[-fo:, :] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo))))[:, None]
    return soft_limit_master(buf, -1.3, drive=1.12)


def analyze_metrics(st: np.ndarray) -> dict:
    mono = st.mean(axis=1).astype(np.float64)
    ab = np.abs(mono)
    pk = float(np.max(np.abs(st)))
    rms_all = float(np.sqrt(np.mean(mono * mono) + 1e-12))
    n100 = min(len(mono), int(0.100 * SR))
    punch100 = float(np.sqrt(np.mean(mono[:n100] ** 2) + 1e-12))

    # Attack 10% -> 90% of peak envelope
    pk_m = float(np.max(ab)) + 1e-12
    i10 = int(np.argmax(ab >= pk_m * 0.10))
    i90 = int(np.argmax(ab >= pk_m * 0.90))
    lead_ms = i10 / SR * 1000.0
    atk_ms = max(0.0, (i90 - i10) / SR * 1000.0)

    # 4-band spectral energy split (Sub <120, Lo 120-500, Mid 500-2500, Hi >2500 Hz)
    spec = np.abs(np.fft.rfft(mono)) ** 2
    freqs = np.fft.rfftfreq(len(mono), 1.0 / SR)
    tot = float(np.sum(spec) + 1e-12)
    b_sub = float(np.sum(spec[freqs < 120.0]) / tot * 100.0)
    b_lo  = float(np.sum(spec[(freqs >= 120.0) & (freqs < 500.0)]) / tot * 100.0)
    b_mid = float(np.sum(spec[(freqs >= 500.0) & (freqs < 2500.0)]) / tot * 100.0)
    b_hi  = float(np.sum(spec[freqs >= 2500.0]) / tot * 100.0)

    # Stereo phase correlation
    l, r = st[:, 0].astype(np.float64), st[:, 1].astype(np.float64)
    corr = float(np.dot(l, r) / (np.linalg.norm(l) * np.linalg.norm(r) + 1e-12))
    clipped = int(np.sum(np.abs(st) >= 0.999))
    return {
        "duration_s": round(len(mono) / SR, 3),
        "peak_dbfs": round(lin_to_db(pk), 2),
        "rms_dbfs": round(lin_to_db(rms_all), 2),
        "punch100_dbfs": round(lin_to_db(punch100), 2),
        "lead_silence_ms": round(lead_ms, 2),
        "attack_10_90_ms": round(atk_ms, 2),
        "bands_pct": {
            "sub_lt120": round(b_sub, 1),
            "lo_120_500": round(b_lo, 1),
            "mid_500_2500": round(b_mid, 1),
            "hi_gt2500": round(b_hi, 1),
        },
        "stereo_corr": round(corr, 3),
        "clipped_samples": clipped,
    }


def render_qa_sheet(items: list[tuple[str, str, np.ndarray, dict]]) -> None:
    W, H = 1800, 1080
    img = Image.new("RGB", (W, H), (14, 18, 24))
    draw = ImageDraw.Draw(img)
    try:
        f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24)
        f_sub   = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 16)
        f_sm    = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 13)
    except Exception:
        f_title = f_sub = f_sm = ImageFont.load_default()

    draw.text((24, 16), "M1911 Split-Bolt 50% Homing Bullet Departure SFX — 3 Sharp Candidates Acoustic QC (48 kHz / 24-bit)", fill=(125, 225, 255), font=f_title)

    row_h = 318
    for idx, (fname, label, st, m) in enumerate(items):
        y0 = 64 + idx * (row_h + 16)
        draw.rectangle([20, y0, W - 20, y0 + row_h], fill=(20, 25, 34), outline=(55, 75, 96), width=1)
        b = m["bands_pct"]
        info = (
            f"{label}  |  dur={m['duration_s']:.3f}s  peak={m['peak_dbfs']:.2f} dBFS  "
            f"rms={m['rms_dbfs']:.2f} dBFS  punch100={m['punch100_dbfs']:.2f} dBFS  "
            f"lead={m['lead_silence_ms']:.2f}ms  atk={m['attack_10_90_ms']:.2f}ms  "
            f"corr={m['stereo_corr']:.3f}  Hi>2.5k={b['hi_gt2500']:.1f}%  Mid={b['mid_500_2500']:.1f}%"
        )
        draw.text((34, y0 + 8), info, fill=(232, 244, 255), font=f_sub)

        # Left half: Waveform
        wx0, wy0, ww, wh = 34, y0 + 40, 820, 260
        draw.rectangle([wx0, wy0, wx0 + ww, wy0 + wh], fill=(11, 15, 22), outline=(42, 58, 76), width=1)
        mid_y = wy0 + wh // 2
        draw.line([(wx0, mid_y), (wx0 + ww, mid_y)], fill=(45, 60, 78), width=1)
        mono = st.mean(axis=1)
        bins = ww
        step = max(1, len(mono) // bins)
        for px in range(bins):
            s0 = px * step
            s1 = min(len(mono), s0 + step)
            if s0 >= len(mono):
                break
            seg = mono[s0:s1]
            lo_v, hi_v = float(np.min(seg)), float(np.max(seg))
            ya = int(mid_y - hi_v * (wh * 0.46))
            yb = int(mid_y - lo_v * (wh * 0.46))
            draw.line([(wx0 + px, ya), (wx0 + px, yb)], fill=(70, 210, 255), width=1)
        draw.text((wx0 + 8, wy0 + 6), f"Waveform ({fname})", fill=(150, 200, 225), font=f_sm)

        # Right half: Log-Frequency Spectrogram (100 Hz .. 18 kHz)
        sx0, sy0, sw, sh = 880, y0 + 40, 886, 260
        f_ax, t_ax, Sxx = signal.spectrogram(mono, fs=SR, nperseg=512, noverlap=448, window="hann")
        Sdb = 10.0 * np.log10(Sxx + 1e-12)
        Sdb = np.clip((Sdb - (np.max(Sdb) - 65.0)) / 65.0, 0.0, 1.0)
        # Map log-spaced frequency rows 100 Hz .. 18000 Hz
        log_f = np.geomspace(18000.0, 100.0, sh)
        spec_img = np.zeros((sh, Sdb.shape[1], 3), dtype=np.uint8)
        for r_i, fq in enumerate(log_f):
            fi = int(np.argmin(np.abs(f_ax - fq)))
            v = Sdb[fi]
            # Deep navy -> electric blue -> ice cyan -> bright white palette
            spec_img[r_i, :, 0] = np.clip(v ** 2.2 * 255.0, 0, 255).astype(np.uint8)
            spec_img[r_i, :, 1] = np.clip(v ** 1.15 * 245.0, 0, 255).astype(np.uint8)
            spec_img[r_i, :, 2] = np.clip((v ** 0.65) * 255.0, 0, 255).astype(np.uint8)
        sp_pil = Image.fromarray(spec_img).resize((sw, sh), Image.BILINEAR)
        img.paste(sp_pil, (sx0, sy0))
        draw.rectangle([sx0, sy0, sx0 + sw, sy0 + sh], outline=(42, 58, 76), width=1)
        for fq_lbl in (12000, 6000, 2500, 1000, 300):
            ri = int(np.argmin(np.abs(log_f - fq_lbl)))
            draw.line([(sx0, sy0 + ri), (sx0 + 10, sy0 + ri)], fill=(255, 220, 90), width=1)
            draw.text((sx0 + 14, sy0 + ri - 7), f"{fq_lbl}Hz", fill=(255, 225, 120), font=f_sm)

    out_rev = REV_DIR / "HomingSFX_3Candidates_QA.png"
    out_art = ART_DIR / "HomingSFX_3Candidates_QA.png"
    img.save(out_rev)
    img.save(out_art)
    print(f"QA_SHEET_SAVED: {out_rev}")


def main() -> None:
    raw = {k: load_mono(p) for k, p in SOURCES.items()}

    cand_a = build_candidate_a(raw)
    cand_b = build_candidate_b(raw)
    cand_c = build_candidate_c(raw)

    defs = [
        ("01_A_SplitArc_Needle.wav",     "A. 裂栓电弧针鸣 (SplitArc Needle)",     cand_a),
        ("02_B_HyperWhip_RailCrack.wav", "B. 超音速钢弦裂空 (HyperWhip RailCrack)", cand_b),
        ("03_C_Sapphire_ChimeZing.wav",  "C. 蓝宝石晶刃鸣弦 (Sapphire ChimeZing)",  cand_c),
    ]

    qa_items = []
    manifest_cands = []
    for fname, label, st in defs:
        out_p = CAND_DIR / fname
        sf.write(str(out_p), st, SR, subtype="PCM_24")
        m = analyze_metrics(st)
        qa_items.append((fname, label, st, m))
        manifest_cands.append({"file": str(out_p), "name": fname, "label": label, "metrics": m, "sha256": sha256_file(out_p)})
        print(f"CAND {fname:30s} {json.dumps(m, ensure_ascii=False)}")

    # 1) Solo Audition Strip: A x2 (0.65s gap) | 1.1s gap | B x2 | 1.1s gap | C x2
    gap_rep = np.zeros((int(0.65 * SR), 2), dtype=np.float32)
    gap_grp = np.zeros((int(1.15 * SR), 2), dtype=np.float32)
    solo_strip = np.concatenate([
        cand_a, gap_rep, cand_a, gap_grp,
        cand_b, gap_rep, cand_b, gap_grp,
        cand_c, gap_rep, cand_c, np.zeros((int(0.4 * SR), 2), dtype=np.float32),
    ], axis=0)
    p_solo = CAND_DIR / "PREVIEW_All3_Solo.wav"
    sf.write(str(p_solo), solo_strip, SR, subtype="PCM_24")

    # 2) Layered Over Real M1911 Gunshot Audition Strip:
    #    [Dry M1911 Baseline] -> [A + M1911 x2] -> [B + M1911 x2] -> [C + M1911 x2]
    gun_m = slice_env(raw["n9_fire"], 40.0, 580.0, 0.3, 120.0)
    gun_m = norm_peak(gun_m, -4.0)  # realistic headroom so sharp overlay pops cleanly!
    gun_st = np.stack([gun_m, gun_m], axis=1).astype(np.float32)

    def layer_over_gun(sfx: np.ndarray, sfx_gain_db: float = -1.5) -> np.ndarray:
        out = np.zeros((max(len(gun_st), len(sfx) + int(0.010 * SR)), 2), dtype=np.float64)
        out[: len(gun_st)] += gun_st
        # Align 2.5 ms right on the M1911 firing crack so the split-bolt sharp edge pierces cleanly!
        i0 = int(0.0025 * SR)
        out[i0 : i0 + len(sfx)] += sfx.astype(np.float64) * db_to_lin(sfx_gain_db)
        pk = np.max(np.abs(out)) + 1e-12
        if pk > db_to_lin(-1.0):
            out *= db_to_lin(-1.0) / pk
        return out.astype(np.float32)

    gap_shot = np.zeros((int(0.50 * SR), 2), dtype=np.float32)
    gap_sec  = np.zeros((int(1.05 * SR), 2), dtype=np.float32)
    la, lb, lc = layer_over_gun(cand_a), layer_over_gun(cand_b), layer_over_gun(cand_c)
    layered_strip = np.concatenate([
        gun_st, gap_sec,
        la, gap_shot, la, gap_sec,
        lb, gap_shot, lb, gap_sec,
        lc, gap_shot, lc, np.zeros((int(0.35 * SR), 2), dtype=np.float32),
    ], axis=0)
    p_layer = CAND_DIR / "PREVIEW_All3_On_M1911_Shot.wav"
    sf.write(str(p_layer), layered_strip, SR, subtype="PCM_24")

    render_qa_sheet(qa_items)

    prov = {
        "feature": "M1911SplitBolt_HomingDepartureSFX",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "pipeline_note": "Colab Ultra Audio Worker offline (tunnel EOF / Drive 502); authored locally via deterministic 48kHz/24-bit layered real project audio primitives + physical modal/supersonic DSP.",
        "sample_rate": SR,
        "bit_depth": 24,
        "channels": 2,
        "sources": {k: {"path": str(p), "sha256": sha256_file(p)} for k, p in SOURCES.items()},
        "candidates": manifest_cands,
        "previews": {
            "solo": str(p_solo),
            "layered_on_m1911": str(p_layer),
        },
    }
    (OUT_BASE / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP7A_CANDIDATES_OK")


if __name__ == "__main__":
    main()
