"""Compose authentic Dark Souls 3-style Heavy Plate Armor movement foley from 7 ear-verified,
voice-free CC0 1.0 studio recordings of overlapping steel plates, iron-on-iron friction,
chainmail-on-metal rub, and dampened iron plate impacts.

Every source clip was acoustically & audibly audited to exclude room slates, hollow box knocks,
and ringing pot/bell tones.

Outputs:
  - Candidates/SW_ArmorFoley_{Walk,Run,Crouch,Land,Dodge}_XX.wav
  - master_spec.json -> Masters/*.wav (48 kHz / 24-bit Mono PCM via Tools/AudioPipeline/master_audio.py)
  - PREVIEW_DarkSouls3_ArmorFoley.wav (12.2s continuous cadence audition strip)
  - provenance.json (strict CC0 1.0 provenance + SHA-256)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
BATCH_DIR = Path(__file__).resolve().parent
WAV_DIR = BATCH_DIR / "CC0_Wav48k"
CAND_DIR = BATCH_DIR / "Candidates"
MAST_DIR = BATCH_DIR / "Masters"
CAND_DIR.mkdir(parents=True, exist_ok=True)
MAST_DIR.mkdir(parents=True, exist_ok=True)

_CACHE: Dict[str, np.ndarray] = {}


def load_src(fname: str) -> np.ndarray:
    if fname not in _CACHE:
        x, sr = sf.read(str(WAV_DIR / fname), dtype="float32", always_2d=False)
        if x.ndim > 1:
            x = x.mean(axis=1)
        assert sr == SR, f"Expected {SR}, got {sr} for {fname}"
        _CACHE[fname] = x
    return _CACHE[fname]


def bandpass(x: np.ndarray, lo: float, hi: float, order: int = 3) -> np.ndarray:
    sos = signal.butter(order, [max(30.0, lo), min(hi, SR * 0.48)], btype="bandpass", fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x).astype(np.float32)


def lowpass(x: np.ndarray, hi: float, order: int = 3) -> np.ndarray:
    sos = signal.butter(order, min(hi, SR * 0.48), btype="lowpass", fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x).astype(np.float32)


def highpass(x: np.ndarray, lo: float, order: int = 3) -> np.ndarray:
    sos = signal.butter(order, max(30.0, lo), btype="highpass", fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x).astype(np.float32)


def peaking_eq(x: np.ndarray, freq: float, gain_db: float, q: float = 1.3) -> np.ndarray:
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * freq / SR
    alpha = np.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * np.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * np.cos(w0)
    a2 = 1.0 - alpha / A
    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return signal.lfilter(b, a, x).astype(np.float32)


def pitch_shift(x: np.ndarray, rate: float) -> np.ndarray:
    if abs(rate - 1.0) < 1e-4 or len(x) < 16:
        return x.copy()
    n_out = max(16, int(round(len(x) / rate)))
    t_in = np.linspace(0.0, 1.0, len(x), endpoint=False)
    t_out = np.linspace(0.0, 1.0, n_out, endpoint=False)
    return np.interp(t_out, t_in, x).astype(np.float32)


def extract_slice(
    fname: str,
    t0: float,
    t1: float,
    bp: Tuple[float, float] = (240.0, 7800.0),
    rate: float = 1.0,
    fade_in_ms: float = 6.0,
    fade_out_ms: float = 34.0,
    max_len_s: float | None = None,
) -> np.ndarray:
    raw = load_src(fname)
    i0 = max(0, int(round(t0 * SR)))
    i1 = min(len(raw), int(round(t1 * SR)))
    seg = raw[i0:i1].copy()
    if len(seg) < 64:
        return np.zeros(64, dtype=np.float32)
    seg = seg - float(np.mean(seg))
    if abs(rate - 1.0) > 1e-4:
        seg = pitch_shift(seg, rate)
    if max_len_s is not None and len(seg) > int(max_len_s * SR):
        seg = seg[: int(max_len_s * SR)]
    seg = bandpass(seg, bp[0], bp[1], order=3)
    rms = float(np.sqrt(np.mean(seg * seg))) + 1e-9
    seg = seg * (0.14 / rms)
    fi = min(len(seg) // 3, int(fade_in_ms * 0.001 * SR))
    fo = min(len(seg) // 2, int(fade_out_ms * 0.001 * SR))
    if fi > 1:
        seg[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32) ** 1.3
    if fo > 1:
        seg[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 1.5
    return seg.astype(np.float32)


def mix_layers(total_dur: float, layers: List[Tuple[float, float, np.ndarray]], heavy_low: float = 0.0) -> np.ndarray:
    n_tot = int(round(total_dur * SR))
    buf = np.zeros(n_tot, dtype=np.float32)
    for delay_s, gain_db, seg in layers:
        st = max(0, int(round(delay_s * SR)))
        if st >= n_tot:
            continue
        ed = min(n_tot, st + len(seg))
        g = float(10.0 ** (gain_db / 20.0))
        buf[st:ed] += seg[: ed - st] * g

    # Authentic Dark Souls 3 Heavy Gothic Plate Tone Shaping:
    # - Clean highpass 95 Hz (no low-end boom that fights ground footsteps)
    # - Forged iron-sheet body presence at 650 Hz (+2.0 + heavy_low dB)
    # - Signature overlapping steel-plate rubbing texture at 2.4 - 4.2 kHz (+2.4 dB)
    # - Smooth tame of shrill key/cutlery sheen above 8.5 kHz (-5.0 dB + 10.5 kHz lowpass)
    buf = highpass(buf, 95.0, order=3)
    buf = peaking_eq(buf, 640.0, 2.0 + heavy_low, q=1.1)
    buf = peaking_eq(buf, 3100.0, +2.4, q=1.0)
    buf = peaking_eq(buf, 9000.0, -5.0, q=0.8)
    buf = lowpass(buf, 10800.0, order=2)

    pk = float(np.max(np.abs(buf))) + 1e-9
    if pk > 0.72:
        buf = np.tanh(buf * (0.92 / pk)) * 0.84

    fo = min(len(buf) // 4, int(0.035 * SR))
    if fo > 1:
        buf[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 1.5
    return buf.astype(np.float32)


def build_all() -> Tuple[List[Dict], Dict[str, np.ndarray]]:
    # 7 strictly ear-verified, voice-free, ring-free CC0 1.0 steel plate & chainmail sources
    F_JURY   = "armor_juryduty_fs180231.wav"      # Core overlapping steel plate slide & shift
    F_LIGHT  = "lightmetal_armor_fs506148.wav"    # Crisp articulated plate lame clack & rub
    F_SCRAPE = "metal_scrape_clt_fs830152.wav"    # Dry iron-on-iron friction scrape
    F_CHAIN  = "chainmail_metal_fs740037.wav"     # Chainmail rubbing against steel plate
    F_CHINK  = "armor_chinks_fs707667.wav"        # Fine overlapping plate-edge chink settle
    F_SMSCR  = "small_metal_scr_fs872051.wav"     # Micro dry steel scrape (-95 dB silent floor)
    F_CLANK  = "metal_clanks_rs_fs545547.wav"     # Dry dampened iron impact weight (pitched down)

    recipes = [
        # --- 4x WALK: signature DS3 dry steel-lame rubbing + soft iron settle + delicate chainmail rustle ---
        ("SW_ArmorFoley_Walk_01", 0.29, -16.8, 0.0, [
            (0.000, -0.5, extract_slice(F_JURY,   8.205, 8.470, bp=(340, 6800), rate=0.90, fade_in_ms=7, max_len_s=0.23)),
            (0.010, -2.5, extract_slice(F_SCRAPE, 5.240, 5.490, bp=(420, 6600), rate=0.92, fade_in_ms=8, max_len_s=0.21)),
            (0.022, -5.5, extract_slice(F_LIGHT,  8.240, 8.450, bp=(300, 5400), rate=0.88, fade_in_ms=6, max_len_s=0.19)),
            (0.018, -6.5, extract_slice(F_CHAIN,  6.975, 7.210, bp=(1600, 7400), rate=0.86, fade_in_ms=10, max_len_s=0.20)),
            (0.048, -8.0, extract_slice(F_SMSCR, 205.650, 205.750, bp=(1000, 6800), rate=0.84, fade_in_ms=5)),
        ]),
        ("SW_ArmorFoley_Walk_02", 0.29, -16.8, 0.0, [
            (0.000, -0.5, extract_slice(F_JURY,   9.425, 9.700, bp=(340, 6800), rate=0.93, fade_in_ms=7, max_len_s=0.23)),
            (0.014, -2.5, extract_slice(F_LIGHT,  9.770, 9.990, bp=(340, 6200), rate=0.90, fade_in_ms=7, max_len_s=0.20)),
            (0.024, -6.5, extract_slice(F_CHAIN,  3.410, 3.620, bp=(1600, 7400), rate=0.88, fade_in_ms=10, max_len_s=0.19)),
            (0.032, -7.0, extract_slice(F_CHINK, 71.775, 71.995, bp=(1400, 7200), rate=0.84, fade_in_ms=8, max_len_s=0.18)),
            (0.004, -8.5, extract_slice(F_CLANK, 12.135, 12.220, bp=(160, 2400), rate=0.78, fade_in_ms=4)),
        ]),
        ("SW_ArmorFoley_Walk_03", 0.29, -16.8, 0.0, [
            (0.000, -1.0, extract_slice(F_SCRAPE, 5.240, 5.500, bp=(360, 6800), rate=0.88, fade_in_ms=8, max_len_s=0.23)),
            (0.008, -1.5, extract_slice(F_JURY,  14.965, 15.105, bp=(340, 6600), rate=0.89, fade_in_ms=5)),
            (0.020, -4.5, extract_slice(F_LIGHT, 21.350, 21.580, bp=(260, 5200), rate=0.90, fade_in_ms=6, max_len_s=0.20)),
            (0.028, -6.5, extract_slice(F_CHAIN, 27.365, 27.630, bp=(1600, 7400), rate=0.85, fade_in_ms=10, max_len_s=0.20)),
            (0.052, -7.5, extract_slice(F_SMSCR, 210.865, 210.955, bp=(1100, 6800), rate=0.82, fade_in_ms=5)),
        ]),
        ("SW_ArmorFoley_Walk_04", 0.29, -16.8, 0.0, [
            (0.000, -0.5, extract_slice(F_LIGHT,  8.240, 8.455, bp=(320, 6400), rate=0.92, fade_in_ms=7, max_len_s=0.21)),
            (0.010, -1.5, extract_slice(F_JURY,  15.520, 15.650, bp=(380, 6800), rate=0.88, fade_in_ms=5)),
            (0.016, -4.0, extract_slice(F_SCRAPE, 7.650, 7.765, bp=(400, 6800), rate=0.86, fade_in_ms=5)),
            (0.026, -6.5, extract_slice(F_CHAIN, 33.200, 33.345, bp=(1600, 7400), rate=0.87, fade_in_ms=8)),
            (0.038, -7.5, extract_slice(F_CHINK, 53.685, 53.780, bp=(1400, 7200), rate=0.82, fade_in_ms=6)),
        ]),

        # --- 4x RUN / SPRINT: punchier double-articulation plate rub + weighted iron double-clack + chain rush ---
        ("SW_ArmorFoley_Run_01", 0.33, -15.2, 1.0, [
            (0.000, -3.5, extract_slice(F_CLANK, 12.135, 12.220, bp=(140, 2600), rate=0.80, fade_in_ms=2)),
            (0.002,  0.0, extract_slice(F_JURY,   8.205, 8.470, bp=(340, 7200), rate=0.96, fade_in_ms=4, max_len_s=0.23)),
            (0.014, -2.0, extract_slice(F_SCRAPE, 7.650, 7.765, bp=(420, 7200), rate=0.94, fade_in_ms=3)),
            (0.068, -2.5, extract_slice(F_LIGHT, 12.470, 12.690, bp=(360, 6600), rate=0.90, fade_in_ms=4, max_len_s=0.19)),
            (0.022, -5.5, extract_slice(F_CHAIN, 27.365, 27.640, bp=(1500, 7600), rate=0.90, fade_in_ms=6, max_len_s=0.22)),
            (0.082, -6.5, extract_slice(F_SMSCR, 205.650, 205.750, bp=(1000, 6800), rate=0.86, fade_in_ms=3)),
        ]),
        ("SW_ArmorFoley_Run_02", 0.33, -15.2, 1.0, [
            (0.000, -3.5, extract_slice(F_CLANK,  4.165,  4.240, bp=(140, 2600), rate=0.78, fade_in_ms=2)),
            (0.003,  0.0, extract_slice(F_JURY,   9.425,  9.700, bp=(340, 7200), rate=0.98, fade_in_ms=4, max_len_s=0.23)),
            (0.016, -2.0, extract_slice(F_SCRAPE, 1.745,  1.830, bp=(420, 7200), rate=0.88, fade_in_ms=3)),
            (0.070, -2.5, extract_slice(F_JURY,  19.740, 19.885, bp=(420, 6800), rate=0.90, fade_in_ms=4)),
            (0.024, -5.5, extract_slice(F_CHAIN,  6.975,  7.220, bp=(1500, 7600), rate=0.92, fade_in_ms=6, max_len_s=0.22)),
            (0.078, -6.0, extract_slice(F_CHINK, 123.145, 123.275, bp=(1400, 7400), rate=0.84, fade_in_ms=4)),
        ]),
        ("SW_ArmorFoley_Run_03", 0.33, -15.2, 1.0, [
            (0.000, -3.5, extract_slice(F_CLANK,  2.705,  2.775, bp=(140, 2600), rate=0.82, fade_in_ms=2)),
            (0.002,  0.0, extract_slice(F_LIGHT,  9.770,  9.990, bp=(320, 7000), rate=0.94, fade_in_ms=4, max_len_s=0.21)),
            (0.012, -1.5, extract_slice(F_SCRAPE, 5.240,  5.500, bp=(420, 7200), rate=0.95, fade_in_ms=4, max_len_s=0.22)),
            (0.072, -3.0, extract_slice(F_LIGHT,  7.135,  7.320, bp=(380, 6600), rate=0.88, fade_in_ms=4)),
            (0.020, -5.5, extract_slice(F_CHAIN, 34.330, 34.510, bp=(1500, 7600), rate=0.90, fade_in_ms=6)),
            (0.076, -6.5, extract_slice(F_JURY,  14.965, 15.105, bp=(380, 6600), rate=0.92, fade_in_ms=4)),
        ]),
        ("SW_ArmorFoley_Run_04", 0.33, -15.2, 1.0, [
            (0.000, -3.5, extract_slice(F_CLANK, 11.260, 11.340, bp=(140, 2600), rate=0.79, fade_in_ms=2)),
            (0.003,  0.0, extract_slice(F_LIGHT, 21.350, 21.580, bp=(260, 6200), rate=0.94, fade_in_ms=4, max_len_s=0.21)),
            (0.015, -1.5, extract_slice(F_JURY,  15.520, 15.650, bp=(400, 7000), rate=0.92, fade_in_ms=3)),
            (0.068, -2.5, extract_slice(F_SCRAPE, 7.650,  7.765, bp=(420, 7000), rate=0.88, fade_in_ms=4)),
            (0.025, -5.5, extract_slice(F_CHAIN,  5.010,  5.290, bp=(1500, 7600), rate=0.88, fade_in_ms=6, max_len_s=0.22)),
            (0.080, -6.0, extract_slice(F_SMSCR, 210.235, 210.330, bp=(1100, 6800), rate=0.84, fade_in_ms=3)),
        ]),

        # --- 3x CROUCH / STANCE SHIFT: soft slow dry iron-sheet rub + delicate chainmail whisper ---
        ("SW_ArmorFoley_Crouch_01", 0.26, -19.2, 0.0, [
            (0.000, -1.0, extract_slice(F_SCRAPE, 5.240,  5.490, bp=(340, 5600), rate=0.84, fade_in_ms=18, max_len_s=0.21)),
            (0.018, -3.5, extract_slice(F_JURY,   8.205,  8.450, bp=(320, 5400), rate=0.85, fade_in_ms=16, max_len_s=0.19)),
            (0.025, -6.5, extract_slice(F_CHAIN,  6.975,  7.185, bp=(1400, 6200), rate=0.84, fade_in_ms=16, max_len_s=0.18)),
            (0.040, -7.5, extract_slice(F_SMSCR, 210.865, 210.955, bp=(900, 5800), rate=0.80, fade_in_ms=10)),
        ]),
        ("SW_ArmorFoley_Crouch_02", 0.26, -19.2, 0.0, [
            (0.000, -1.0, extract_slice(F_JURY,   9.425,  9.685, bp=(320, 5400), rate=0.86, fade_in_ms=18, max_len_s=0.21)),
            (0.020, -3.5, extract_slice(F_LIGHT,  9.770,  9.970, bp=(320, 5200), rate=0.84, fade_in_ms=16, max_len_s=0.18)),
            (0.026, -6.5, extract_slice(F_CHAIN,  3.410,  3.600, bp=(1400, 6200), rate=0.86, fade_in_ms=16, max_len_s=0.17)),
            (0.044, -7.5, extract_slice(F_CHINK, 71.775, 71.970, bp=(1300, 6000), rate=0.82, fade_in_ms=14, max_len_s=0.16)),
        ]),
        ("SW_ArmorFoley_Crouch_03", 0.26, -19.2, 0.0, [
            (0.000, -1.5, extract_slice(F_LIGHT,  8.240,  8.450, bp=(320, 5400), rate=0.85, fade_in_ms=18, max_len_s=0.20)),
            (0.015, -2.5, extract_slice(F_SCRAPE, 7.650,  7.765, bp=(360, 5600), rate=0.82, fade_in_ms=14)),
            (0.024, -6.5, extract_slice(F_CHAIN, 33.200, 33.345, bp=(1400, 6200), rate=0.84, fade_in_ms=14)),
            (0.036, -7.5, extract_slice(F_SMSCR, 205.650, 205.750, bp=(900, 5800), rate=0.80, fade_in_ms=10)),
        ]),

        # --- 3x HEAVY LANDING: deep weighted forged-steel compression + multi-plate scrape + secondary settle ---
        ("SW_ArmorFoley_Land_01", 0.44, -14.5, 2.2, [
            (0.000,  0.0, extract_slice(F_CLANK,  0.650,  0.720, bp=(110, 2200), rate=0.74, fade_in_ms=2)),
            (0.002, -1.0, extract_slice(F_CLANK, 12.135, 12.220, bp=(150, 3200), rate=0.78, fade_in_ms=2)),
            (0.008,  0.0, extract_slice(F_JURY,   8.205,  8.470, bp=(300, 6800), rate=0.86, fade_in_ms=3, max_len_s=0.26)),
            (0.022, -1.5, extract_slice(F_SCRAPE, 5.240,  5.500, bp=(360, 6800), rate=0.85, fade_in_ms=4, max_len_s=0.24)),
            (0.110, -3.5, extract_slice(F_LIGHT, 21.350, 21.580, bp=(280, 5600), rate=0.86, fade_in_ms=6, max_len_s=0.21)),
            (0.125, -5.0, extract_slice(F_CHAIN,  6.975,  7.220, bp=(1400, 7400), rate=0.84, fade_in_ms=8, max_len_s=0.24)),
            (0.140, -6.0, extract_slice(F_CHINK, 71.775, 71.995, bp=(1300, 7000), rate=0.82, fade_in_ms=8, max_len_s=0.20)),
        ]),
        ("SW_ArmorFoley_Land_02", 0.44, -14.5, 2.2, [
            (0.000,  0.0, extract_slice(F_CLANK,  4.940,  5.015, bp=(110, 2200), rate=0.72, fade_in_ms=2)),
            (0.002, -1.0, extract_slice(F_CLANK,  4.165,  4.240, bp=(150, 3200), rate=0.78, fade_in_ms=2)),
            (0.008,  0.0, extract_slice(F_JURY,   9.425,  9.700, bp=(300, 6800), rate=0.88, fade_in_ms=3, max_len_s=0.26)),
            (0.020, -1.5, extract_slice(F_LIGHT,  8.240,  8.455, bp=(300, 6400), rate=0.84, fade_in_ms=4)),
            (0.118, -3.5, extract_slice(F_SCRAPE, 7.650,  7.765, bp=(380, 6600), rate=0.84, fade_in_ms=5)),
            (0.128, -5.0, extract_slice(F_CHAIN, 27.365, 27.640, bp=(1400, 7400), rate=0.85, fade_in_ms=8, max_len_s=0.24)),
            (0.145, -6.5, extract_slice(F_JURY,  14.965, 15.105, bp=(360, 6400), rate=0.86, fade_in_ms=6)),
        ]),
        ("SW_ArmorFoley_Land_03", 0.44, -14.5, 2.2, [
            (0.000,  0.0, extract_slice(F_CLANK,  0.650,  0.720, bp=(110, 2200), rate=0.76, fade_in_ms=2)),
            (0.002, -1.0, extract_slice(F_CLANK, 11.260, 11.340, bp=(150, 3200), rate=0.80, fade_in_ms=2)),
            (0.006,  0.0, extract_slice(F_LIGHT,  9.770,  9.990, bp=(300, 6800), rate=0.86, fade_in_ms=3)),
            (0.022, -1.5, extract_slice(F_SCRAPE, 5.240,  5.500, bp=(360, 6800), rate=0.88, fade_in_ms=4, max_len_s=0.24)),
            (0.112, -3.5, extract_slice(F_JURY,  15.520, 15.650, bp=(360, 6600), rate=0.85, fade_in_ms=5)),
            (0.130, -5.0, extract_slice(F_CHAIN,  5.010,  5.290, bp=(1400, 7400), rate=0.84, fade_in_ms=8, max_len_s=0.24)),
            (0.148, -6.0, extract_slice(F_CHINK, 123.145, 123.275, bp=(1400, 7200), rate=0.82, fade_in_ms=6)),
        ]),

        # --- 3x DODGE / JUMP BURST: sharp DS3 armored lunge plate friction + crisp double-clank ---
        ("SW_ArmorFoley_Dodge_01", 0.35, -14.8, 1.2, [
            (0.000,  0.0, extract_slice(F_SCRAPE, 5.240,  5.500, bp=(380, 7400), rate=1.00, fade_in_ms=3, max_len_s=0.22)),
            (0.006, -1.5, extract_slice(F_JURY,   8.205,  8.470, bp=(360, 7000), rate=0.96, fade_in_ms=3, max_len_s=0.22)),
            (0.044, -2.0, extract_slice(F_CLANK,  4.165,  4.240, bp=(160, 3400), rate=0.84, fade_in_ms=2)),
            (0.058, -3.0, extract_slice(F_JURY,  16.075, 16.175, bp=(420, 7000), rate=0.92, fade_in_ms=3)),
            (0.018, -5.5, extract_slice(F_CHAIN,  3.410,  3.620, bp=(1500, 7600), rate=0.92, fade_in_ms=6)),
        ]),
        ("SW_ArmorFoley_Dodge_02", 0.35, -14.8, 1.2, [
            (0.000,  0.0, extract_slice(F_SCRAPE, 7.650,  7.765, bp=(380, 7400), rate=0.95, fade_in_ms=3)),
            (0.005, -1.0, extract_slice(F_LIGHT, 12.470, 12.690, bp=(340, 7000), rate=0.94, fade_in_ms=3, max_len_s=0.21)),
            (0.048, -2.0, extract_slice(F_CLANK,  2.705,  2.775, bp=(160, 3400), rate=0.85, fade_in_ms=2)),
            (0.062, -3.0, extract_slice(F_LIGHT,  0.925,  1.120, bp=(400, 6800), rate=0.90, fade_in_ms=3)),
            (0.020, -5.5, extract_slice(F_CHAIN, 34.330, 34.510, bp=(1500, 7600), rate=0.90, fade_in_ms=6)),
        ]),
        ("SW_ArmorFoley_Dodge_03", 0.35, -14.8, 1.2, [
            (0.000,  0.0, extract_slice(F_SCRAPE, 1.745,  1.830, bp=(380, 7400), rate=0.92, fade_in_ms=3)),
            (0.006, -1.0, extract_slice(F_JURY,   9.425,  9.700, bp=(360, 7000), rate=0.96, fade_in_ms=3, max_len_s=0.22)),
            (0.044, -2.0, extract_slice(F_CLANK, 11.260, 11.340, bp=(160, 3400), rate=0.84, fade_in_ms=2)),
            (0.060, -3.0, extract_slice(F_JURY,  14.965, 15.105, bp=(420, 7000), rate=0.94, fade_in_ms=3)),
            (0.022, -5.5, extract_slice(F_CHINK, 53.685, 53.780, bp=(1500, 7600), rate=0.86, fade_in_ms=4)),
        ]),
    ]

    master_items = []
    audio_map: Dict[str, np.ndarray] = {}
    for name, dur, tgt_rms, heavy_low, layers in recipes:
        y = mix_layers(dur, layers, heavy_low=heavy_low)
        cand_p = CAND_DIR / f"{name}.wav"
        sf.write(str(cand_p), y, SR, subtype="PCM_24")
        audio_map[name] = y
        master_items.append({
            "name": name,
            "preset": "sfx_spatial",
            "input": f"Candidates/{name}.wav",
            "output": f"Masters/{name}.wav",
            "dsp": {
                "highpass_hz": 45.0,
                "trim_head": True,
                "trim_tail": True,
                "trim_threshold_db": -50.0,
                "pre_pad_ms": 1.5,
                "post_pad_ms": 20.0,
                "fade_in_ms": 1.5,
                "fade_out_ms": 18.0,
                "target_rms_dbfs": tgt_rms,
                "peak_ceiling_dbfs": -1.5,
            },
        })
        pk_db = 20.0 * np.log10(float(np.max(np.abs(y))) + 1e-12)
        rms_db = 20.0 * np.log10(float(np.sqrt(np.mean(y * y))) + 1e-12)
        print(f"COMPOSED {name:26s} dur={len(y)/SR:.3f}s pk={pk_db:6.1f}dB rms={rms_db:6.1f}dB", flush=True)

    return master_items, audio_map


def write_preview(audio_map: Dict[str, np.ndarray]):
    def put(buf, t_s, sig, gain=1.0):
        st = int(round(t_s * SR))
        ed = min(len(buf), st + len(sig))
        if st < ed:
            buf[st:ed] += sig[: ed - st] * gain

    total_s = 12.2
    reel = np.zeros(int(total_s * SR), dtype=np.float32)
    for i in range(4):
        put(reel, 0.25 + i * 0.58, audio_map[f"SW_ArmorFoley_Walk_0{i+1}"], 0.90)
    for i in range(4):
        put(reel, 3.10 + i * 0.37, audio_map[f"SW_ArmorFoley_Run_0{i+1}"], 1.00)
    for i in range(3):
        put(reel, 5.40 + i * 0.68, audio_map[f"SW_ArmorFoley_Crouch_0{i+1}"], 0.65)
    for i in range(3):
        put(reel, 7.90 + i * 0.60, audio_map[f"SW_ArmorFoley_Dodge_0{i+1}"], 1.00)
    for i in range(3):
        put(reel, 10.10 + i * 0.68, audio_map[f"SW_ArmorFoley_Land_0{i+1}"], 1.05)

    pk = float(np.max(np.abs(reel))) + 1e-9
    reel = reel * (0.84 / pk)
    out = BATCH_DIR / "PREVIEW_DarkSouls3_ArmorFoley.wav"
    sf.write(str(out), reel, SR, subtype="PCM_24")
    print(f"SAVED_PREVIEW {out} ({total_s:.1f}s)", flush=True)


def main():
    master_items, audio_map = build_all()
    (BATCH_DIR / "master_spec.json").write_text(
        json.dumps({"manifest_out": "master_manifest.json", "items": master_items}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    write_preview(audio_map)

    used_ids = {"180231", "506148", "830152", "740037", "707667", "872051", "545547"}
    raw_prov = json.loads((BATCH_DIR / "CC0_Raw/provenance_raw.json").read_text("utf-8"))
    prov = {
        "batch": "HeavyArmorFoley20261201",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "style_reference": "Dark Souls 3 heavy plate armor movement (dry overlapping steel-plate friction, articulated lame shift, chainmail-on-steel rustle, dampened iron impact weight)",
        "license": "CC0 1.0 Public Domain (100% Freesound CC0 1.0 studio recordings, voice-free & ring-free curated slices)",
        "sources": [
            {
                "role": it["role"],
                "freesound_id": it["freesound_id"],
                "title": it["title"],
                "page_url": it["page_url"],
                "license": it["license"],
                "raw_sha256": it["raw_sha256"],
            }
            for it in raw_prov["items"]
            if it["freesound_id"] in used_ids
        ],
        "composed_assets": [it["name"] for it in master_items],
    }
    (BATCH_DIR / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    # Clean temporary source audit clip
    tmp_audit = BATCH_DIR / "_audit_sources.wav"
    if tmp_audit.exists():
        tmp_audit.unlink()
    print("COMPOSE_V2_DONE", flush=True)


if __name__ == "__main__":
    main()
