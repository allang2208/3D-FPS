"""FishingCabin-R82: Deterministic 48 kHz / 24-bit Realistic Fishing Foley Mastering & Spectrogram QA.

Builds 13 realistic fishing SFX masters strictly from verified CC0-1.0 real studio/field recordings
(+ local lossless S_DW715_water droplets):
  - SW_Fishing_CastWhoosh_01..03  : Real bamboo rod & fishing cast air-cut whips (with whisper-thin line zip)
  - SW_Fishing_BaitPlop_01..04    : Real small-sinker / fishing lure cavity plop + delicate lake droplets
  - SW_Fishing_FishSplash_01..02  : Real Zoom H2 heavy fish breach / hook-set splashes
  - SW_Fishing_ReelSpin_Loop      : Seamless 3.4s real brass fly-reel metal winding ratchet loop (~32 clicks/s)
  - SW_Fishing_ReelDrag_Loop      : Seamless 3.0s real metal fly-reel high-tension drag zizz loop (~54 clicks/s)
  - SW_Fishing_ReelClick_01..03   : Crisp isolated studio steel ratchet pawl clicks (reel stop / bail engage)

Also generates audition strips (`PREVIEW_*.wav`), a full waveform + log-spectrogram QA image
(including stitched 2x loop-boundary inspection), `master_manifest.json`, `provenance.json`,
and `import_spec.json` for `Tools/AudioPipeline/run_ue_import.ps1`.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy.signal import butter, sosfiltfilt, sosfilt

SR = 48000
ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R82_RealisticAudio_20261220")
SRC_DIR = ROOT / "Sources"
MASTERS = ROOT / "FinalMasters"
PREVIEWS = ROOT / "Previews"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsForestPath\FishingCabin-R82")
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\28fe8c03-20eb-4f09-83fd-6d3856470114")
DW_WATER = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RevolverCaseDrop_20261219\Audio")

for d in (MASTERS, PREVIEWS, REV_DIR, ART_DIR):
    d.mkdir(parents=True, exist_ok=True)


def load_mono(path: Path) -> np.ndarray:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    res = subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"],
        check=True, capture_output=True,
    )
    x = np.frombuffer(res.stdout, dtype="<f4").astype(np.float64)
    return x - np.mean(x)


def hp(x: np.ndarray, hz: float, order: int = 4) -> np.ndarray:
    return sosfiltfilt(butter(order, hz, btype="highpass", fs=SR, output="sos"), x)


def lp(x: np.ndarray, hz: float, order: int = 4) -> np.ndarray:
    return sosfiltfilt(butter(order, hz, btype="lowpass", fs=SR, output="sos"), x)


def bp(x: np.ndarray, lo: float, hi: float, order: int = 3) -> np.ndarray:
    return sosfiltfilt(butter(order, [lo, hi], btype="bandpass", fs=SR, output="sos"), x)


def peak_eq(x: np.ndarray, f0: float, gain_db: float, q: float = 1.2) -> np.ndarray:
    # Simple clean biquad peaking filter
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / SR
    alpha = math.sin(w0) / (2.0 * q)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * math.cos(w0)
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * math.cos(w0)
    a2 = 1.0 - alpha / A
    sos = np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)
    return sosfilt(sos, x)


def resample_rate(x: np.ndarray, rate: float) -> np.ndarray:
    n_out = max(16, int(round(len(x) / rate)))
    pos = np.linspace(0.0, len(x) - 1, n_out)
    return np.interp(pos, np.arange(len(x)), x)


def slice_s(x: np.ndarray, t0: float, t1: float) -> np.ndarray:
    i0 = max(0, int(round(t0 * SR)))
    i1 = min(len(x), int(round(t1 * SR)))
    return x[i0:i1].copy()


def trim_lead(x: np.ndarray, rel_db: float = -34.0, pre_ms: float = 2.0) -> tuple[np.ndarray, float]:
    pk = float(np.max(np.abs(x))) + 1e-12
    thr = pk * (10.0 ** (rel_db / 20.0))
    idx = np.flatnonzero(np.abs(x) >= thr)
    if len(idx) == 0:
        return x, 0.0
    start = max(0, int(idx[0]) - int(pre_ms * SR / 1000.0))
    return x[start:].copy(), round(start / SR * 1000.0, 2)


def cos_fade(x: np.ndarray, in_ms: float = 3.0, out_ms: float = 80.0) -> np.ndarray:
    y = x.copy()
    ni = min(len(y) // 2, int(round(in_ms * SR / 1000.0)))
    no = min(len(y) // 2, int(round(out_ms * SR / 1000.0)))
    if ni > 1:
        y[:ni] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, ni)))
    if no > 1:
        y[-no:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, no)))
    return y


def active_rms(x: np.ndarray) -> float:
    pk = float(np.max(np.abs(x))) + 1e-12
    mask = np.abs(x) > pk * 0.05
    if np.sum(mask) < 64:
        return float(np.sqrt(np.mean(x * x))) + 1e-12
    return float(np.sqrt(np.mean(x[mask] ** 2))) + 1e-12


def norm_rms(x: np.ndarray, target_rms_db: float) -> np.ndarray:
    cur = active_rms(x)
    tgt = 10.0 ** (target_rms_db / 20.0)
    return x * (tgt / cur)


def mix_at(layers: list[tuple[np.ndarray, float, float]], total_s: float) -> np.ndarray:
    out = np.zeros(int(round(total_s * SR)), dtype=np.float64)
    for arr, start_s, gain_db in layers:
        g = 10.0 ** (gain_db / 20.0)
        i0 = int(round(start_s * SR))
        n = min(len(arr), len(out) - i0)
        if n > 0 and i0 >= 0:
            out[i0:i0 + n] += arr[:n] * g
    return out


def soft_limit_master(x: np.ndarray, target_rms_db: float, ceil_db: float = -1.5) -> np.ndarray:
    y = x - np.mean(x)
    y = norm_rms(y, target_rms_db)
    ceil = 10.0 ** (ceil_db / 20.0)
    pk = float(np.max(np.abs(y)))
    if pk > ceil:
        # Gentle transparent knee limiter (never brickwalls!)
        ratio = ceil / pk
        if ratio > 0.72:
            y = np.tanh(y / (ceil * 1.15)) * (ceil * 1.15)
            pk2 = float(np.max(np.abs(y)))
            if pk2 > ceil:
                y *= ceil / pk2
        else:
            y *= ceil / pk
    return y


def make_seamless_loop(seg: np.ndarray, xfade_s: float = 0.55) -> np.ndarray:
    """Fold tail onto head with equal-power sin/cos crossfade and snap seam to nearest zero-crossing."""
    xf = min(len(seg) // 3, int(round(xfade_s * SR)))
    core = seg[:-xf].copy()
    tail = seg[-xf:].copy()
    t = np.linspace(0.0, math.pi * 0.5, xf)
    w_in = np.sin(t)
    w_out = np.cos(t)
    core[:xf] = core[:xf] * w_in + tail * w_out
    # Find quietest zero-crossing near start to roll cleanly so boundary jump is < -60 dBFS!
    search = min(int(0.04 * SR), len(core) // 4)
    best_i = 0
    best_val = 1e9
    for i in range(1, search):
        if core[i - 1] * core[i] <= 0.0:
            v = abs(core[i]) + abs(core[i - 1])
            if v < best_val:
                best_val, best_i = v, i
    return np.roll(core, -best_i)


def write_wav24(path: Path, x: np.ndarray):
    clipped = np.clip(x, -0.99999, 0.99999)
    # 24-bit signed little-endian PCM
    ints = np.round(clipped * 8388607.0).astype("<i4")
    b = ints.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(SR)
        wf.writeframes(b)


def analyze_master(x: np.ndarray) -> dict:
    dur = len(x) / SR
    pk = float(np.max(np.abs(x))) + 1e-12
    rms = float(np.sqrt(np.mean(x * x))) + 1e-12
    arms = active_rms(x)
    # Lead onset ms (first sample > -28 dB of peak)
    idx = np.flatnonzero(np.abs(x) >= pk * 0.04)
    onset_ms = (int(idx[0]) / SR * 1000.0) if len(idx) else 0.0
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    fr = np.fft.rfftfreq(len(x), 1.0 / SR)
    tot = float(np.sum(spec)) + 1e-18
    sub = float(np.sum(spec[fr < 120.0])) / tot * 100.0
    lo  = float(np.sum(spec[(fr >= 120.0) & (fr < 500.0)])) / tot * 100.0
    mid = float(np.sum(spec[(fr >= 500.0) & (fr < 3000.0)])) / tot * 100.0
    hi  = float(np.sum(spec[fr >= 3000.0])) / tot * 100.0
    return {
        "duration_s": round(dur, 3),
        "peak_dbfs": round(20.0 * np.log10(pk), 2),
        "rms_dbfs": round(20.0 * np.log10(rms), 2),
        "active_rms_dbfs": round(20.0 * np.log10(arms), 2),
        "onset_ms": round(onset_ms, 2),
        "bands_pct": {"sub": round(sub, 1), "lo": round(lo, 1), "mid": round(mid, 1), "hi": round(hi, 1)},
    }


def main():
    # Load verified CC0-1.0 real recordings
    w_throw = load_mono(SRC_DIR / "464697_whoosh_throw_464697_hq.mp3")
    w_bamb1 = load_mono(SRC_DIR / "855844_whoosh_bamboo_855844_hq.mp3")
    w_bamb2 = load_mono(SRC_DIR / "60013_whoosh_bamboo_60013_hq.mp3")
    w_bamb3 = load_mono(SRC_DIR / "60030_whoosh_bamboo_60030_hq.mp3")
    w_cast_zip = load_mono(SRC_DIR / "853287_plop_cast_853287_hq.mp3")

    p_lure  = load_mono(SRC_DIR / "853279_plop_lure_853279_hq.mp3")
    p_stone = load_mono(SRC_DIR / "420227_plop_stone_420227_hq.mp3")
    p_calm  = load_mono(SRC_DIR / "164596_plop_splash_164596_hq.mp3")
    p_heavy = load_mono(SRC_DIR / "212143_plop_zoomh2_212143_hq.mp3")
    dw1     = load_mono(DW_WATER / "S_DW715_water_01.wav")
    dw3     = load_mono(DW_WATER / "S_DW715_water_03.wav")
    dw4     = load_mono(DW_WATER / "S_DW715_water_04.wav")

    r_wind  = load_mono(SRC_DIR / "507078_reel_flywind_507078_hq.mp3")
    r_drag  = load_mono(SRC_DIR / "507099_reel_flyrun_507099_hq.mp3")
    r_zoom  = load_mono(SRC_DIR / "408252_reel_zoomh6_408252_hq.mp3")
    r_ratch = load_mono(SRC_DIR / "181634_ratchet_metal_181634_hq.mp3")

    # =========================================================================
    # 1. CAST WHOOSH (3 distinct real bamboo fishing rod whips + subtle line zip)
    # =========================================================================
    # Clean real throw core (464697: peak whistle around 0.14..0.52s)
    c_throw, _ = trim_lead(hp(slice_s(w_throw, 0.08, 0.72), 115.0), rel_db=-32.0, pre_ms=10.0)
    c_throw = cos_fade(peak_eq(c_throw, 1750.0, +2.5, 1.0), in_ms=8.0, out_ms=110.0)

    # Clean real long bamboo whip (855844: crisp bamboo air-cut)
    c_b1, _ = trim_lead(hp(slice_s(w_bamb1, 0.02, 0.56), 125.0), rel_db=-32.0, pre_ms=10.0)
    c_b1 = cos_fade(peak_eq(peak_eq(c_b1, 1400.0, +4.5, 0.9), 2800.0, +3.0, 1.1), in_ms=8.0, out_ms=110.0)

    # Clean real short bamboo cuts (60013 + 60030)
    c_b2, _ = trim_lead(hp(slice_s(w_bamb2, 0.0, 0.42), 130.0), rel_db=-32.0, pre_ms=8.0)
    c_b2 = cos_fade(peak_eq(peak_eq(c_b2, 1600.0, +5.5, 0.9), 3100.0, +3.5, 1.0), in_ms=8.0, out_ms=100.0)

    c_b3, _ = trim_lead(hp(slice_s(w_bamb3, 0.0, 0.42), 130.0), rel_db=-32.0, pre_ms=8.0)
    c_b3 = cos_fade(peak_eq(peak_eq(c_b3, 1500.0, +5.0, 0.9), 2900.0, +3.5, 1.0), in_ms=8.0, out_ms=100.0)

    # Whisper-thin monofilament line-through-guides zip (> 2.6 kHz tail from 853287)
    c_zip = cos_fade(bp(slice_s(w_cast_zip, 0.08, 0.48), 2600.0, 11000.0), in_ms=25.0, out_ms=130.0)

    whoosh_01 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(c_throw, -16.0), 0.00, 0.0),
            (norm_rms(c_b1, -16.0),    0.015, -5.5),
            (norm_rms(c_zip, -16.0),   0.055, -14.5),
        ], 0.56), in_ms=5.0, out_ms=120.0),
        target_rms_db=-15.5, ceil_db=-1.5,
    )
    whoosh_02 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(c_b1, -16.0),    0.00, 0.0),
            (norm_rms(resample_rate(c_throw, 1.05), -16.0), 0.010, -3.5),
            (norm_rms(resample_rate(c_zip, 1.06), -16.0),   0.050, -14.0),
        ], 0.54), in_ms=5.0, out_ms=120.0),
        target_rms_db=-15.5, ceil_db=-1.5,
    )
    whoosh_03 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(c_b3, -16.0),    0.00, -1.0),
            (norm_rms(c_b2, -16.0),    0.020, -4.5),
            (norm_rms(resample_rate(c_throw, 0.95), -16.0), 0.012, -3.0),
            (norm_rms(resample_rate(c_zip, 0.94), -16.0),   0.055, -15.0),
        ], 0.52), in_ms=5.0, out_ms=115.0),
        target_rms_db=-15.5, ceil_db=-1.5,
    )

    # =========================================================================
    # 2. BAIT / LURE WATER PLOP (4 distinct crisp lakeside sinker+bobber plops!)
    # =========================================================================
    # 420227 (60.6dB SNR): single crisp sinker plop + droplet splash (trim off 2nd stone take at 0.55s!)
    pl_420, _ = trim_lead(hp(slice_s(p_stone, 0.0, 0.52), 75.0), rel_db=-30.0, pre_ms=2.0)
    pl_420 = cos_fade(pl_420, in_ms=1.5, out_ms=130.0)
    # 2nd crisp stone take in 420227 (0.55..1.18s) kept separately for extra variety!
    pl_420_b, _ = trim_lead(hp(slice_s(p_stone, 0.54, 1.18), 75.0), rel_db=-30.0, pre_ms=2.0)
    pl_420_b = cos_fade(pl_420_b, in_ms=1.5, out_ms=140.0)

    # 164596 (60.7dB SNR): calm lake hollow upward-sweeping Minnaert bubble "ploop" (0.42..1.02s)
    pl_164, _ = trim_lead(hp(slice_s(p_calm, 0.42, 1.05), 85.0), rel_db=-30.0, pre_ms=2.0)
    pl_164 = cos_fade(pl_164, in_ms=1.5, out_ms=150.0)

    # 853279 (41.9dB SNR): bright fishing lure entry plop
    pl_853, _ = trim_lead(hp(p_lure, 90.0), rel_db=-30.0, pre_ms=1.5)
    pl_853 = cos_fade(pl_853, in_ms=1.0, out_ms=70.0)

    # Lossless 48kHz project water-entry droplets (54-58dB SNR!)
    pl_dw1, _ = trim_lead(hp(dw1, 110.0), rel_db=-32.0, pre_ms=1.5)
    pl_dw3, _ = trim_lead(hp(dw3, 110.0), rel_db=-32.0, pre_ms=1.5)
    pl_dw4, _ = trim_lead(hp(dw4, 110.0), rel_db=-32.0, pre_ms=1.5)

    plop_01 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(pl_420, -16.0), 0.000, 0.0),
            (norm_rms(pl_853, -16.0), 0.004, -7.0),
            (norm_rms(pl_dw1, -16.0), 0.012, -9.5),
        ], 0.58), in_ms=1.5, out_ms=130.0),
        target_rms_db=-16.0, ceil_db=-1.5,
    )
    plop_02 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(pl_164, -16.0), 0.000, -0.5),
            (norm_rms(pl_dw1, -16.0), 0.004, -3.5),
            (norm_rms(pl_853, -16.0), 0.008, -8.5),
        ], 0.62), in_ms=1.5, out_ms=145.0),
        target_rms_db=-16.0, ceil_db=-1.5,
    )
    plop_03 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(pl_420_b, -16.0), 0.000, -0.5),
            (norm_rms(pl_dw3, -16.0),   0.004, -4.0),
            (norm_rms(pl_853, -16.0),   0.002, -7.5),
        ], 0.64), in_ms=1.5, out_ms=140.0),
        target_rms_db=-16.0, ceil_db=-1.5,
    )
    plop_04 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(pl_dw4, -16.0), 0.000, -1.5),
            (norm_rms(resample_rate(pl_164, 1.07), -16.0), 0.003, -2.5),
            (norm_rms(resample_rate(pl_420, 1.09), -16.0), 0.008, -6.5),
        ], 0.60), in_ms=1.5, out_ms=140.0),
        target_rms_db=-16.0, ceil_db=-1.5,
    )

    # =========================================================================
    # 3. HEAVY FISH SPLASH (2 distinct real Zoom H2 splashes for bite / air leap!)
    # =========================================================================
    sh_1, _ = trim_lead(hp(slice_s(p_heavy, 0.0, 1.45), 60.0), rel_db=-32.0, pre_ms=2.0)
    sh_1 = cos_fade(sh_1, in_ms=2.0, out_ms=240.0)
    fish_splash_01 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(sh_1, -15.0), 0.0, 0.0),
            (norm_rms(pl_164, -15.0), 0.015, -8.0),
        ], 1.32), in_ms=2.0, out_ms=250.0),
        target_rms_db=-15.0, ceil_db=-1.5,
    )
    fish_splash_02 = soft_limit_master(
        cos_fade(mix_at([
            (norm_rms(resample_rate(sh_1, 1.08), -15.0), 0.0, -0.5),
            (norm_rms(pl_dw3, -15.0), 0.010, -7.5),
            (norm_rms(resample_rate(pl_420, 0.92), -15.0), 0.06, -9.0),
        ], 1.24), in_ms=2.0, out_ms=240.0),
        target_rms_db=-15.0, ceil_db=-1.5,
    )

    # =========================================================================
    # 4. METAL REEL WINDING LOOP + WARM OILED-BRASS DRAG LOOP + SOFT PAWL CLICKS (R82b softened!)
    # =========================================================================
    # 4A. Steady Hand-Crank Brass/Steel Reel Loop (`507078` 1.55..5.55s -> 3.45s seamless loop)
    #     Gentle 8.8kHz roll-off & subtle 6.5kHz de-harsh so the whole reel family shares a warm oiled-brass timbre!
    rw_core = hp(slice_s(r_wind, 1.55, 5.55), 300.0)
    rw_core = lp(peak_eq(peak_eq(rw_core, 2200.0, +2.0, 1.0), 6500.0, -2.5, 1.0), 8800.0, order=3)
    rz_body = bp(slice_s(r_zoom, 71.8, 75.8), 900.0, 4600.0)
    rw_mix = norm_rms(rw_core, -17.5) + norm_rms(rz_body, -17.5) * (10.0 ** (-7.5 / 20.0))
    reel_spin_loop = soft_limit_master(make_seamless_loop(rw_mix, xfade_s=0.55), target_rms_db=-17.5, ceil_db=-2.5)

    # 4B. High-Tension Fish Drag / Free-Spool Oiled-Brass Loop (`507099` 4.20..7.75s -> 3.00s seamless loop)
    #     User feedback: soften harsh high-frequency sharpness! Roll off gently at 5.8kHz, scoop 4.6kHz sibilance (-5dB),
    #     add warm machined brass body at 1.35kHz (+3dB) + blended Zoom H6 brass housing (`408252`), lower RMS to -20.5dB!
    rd_core = hp(slice_s(r_drag, 4.20, 7.75), 260.0)
    rd_core = peak_eq(rd_core, 4600.0, -5.0, 0.9)
    rd_core = peak_eq(rd_core, 1350.0, +3.0, 1.0)
    rd_core = lp(rd_core, 5800.0, order=3)
    rd_brass = bp(slice_s(r_zoom, 71.8, 75.35), 750.0, 2900.0)
    rd_mix = norm_rms(rd_core, -20.5) + norm_rms(rd_brass, -20.5) * (10.0 ** (-7.0 / 20.0))
    reel_drag_loop = soft_limit_master(make_seamless_loop(rd_mix, xfade_s=0.55), target_rms_db=-20.5, ceil_db=-3.5)

    # 4C. Soft Tactile Oiled-Brass Ratchet Pawl Clicks (`181634` softened + warm brass body from `408252`)
    #     User feedback: make pawl clicks noticeably softer & less needle-sharp!
    #     Low-pass at 4.4kHz (3rd order), scoop 5.5kHz (-5.5dB), boost warm 1.5kHz brass click (+3.5dB), 3.0ms smooth attack!
    rc_src = hp(r_ratch, 240.0)
    rc_body_src = bp(slice_s(r_zoom, 6.60, 8.20), 800.0, 3200.0)

    def extract_click(arr: np.ndarray, t0: float, t1: float, body_t0: float) -> np.ndarray:
        seg = slice_s(arr, t0, t1)
        pk_i = int(np.argmax(np.abs(seg)))
        i0 = max(0, pk_i - int(0.005 * SR))
        i1 = min(len(seg), pk_i + int(0.095 * SR))
        c = seg[i0:i1].copy()
        c = peak_eq(c, 5500.0, -5.5, 0.9)
        c = peak_eq(c, 1500.0, +3.5, 1.0)
        c = lp(c, 4400.0, order=3)
        c = cos_fade(c, in_ms=3.2, out_ms=34.0)
        # Layer gentle warm brass housing click under the steel pawl for mellow realism
        bseg = slice_s(rc_body_src, body_t0, body_t0 + len(c) / SR + 0.01)[:len(c)]
        if len(bseg) == len(c):
            bseg = cos_fade(bseg, in_ms=3.0, out_ms=34.0)
            c = norm_rms(c, -20.0) + norm_rms(bseg, -20.0) * (10.0 ** (-8.0 / 20.0))
        return soft_limit_master(c, target_rms_db=-20.5, ceil_db=-4.5)

    reel_click_01 = extract_click(rc_src, 0.20, 1.20, 0.05)
    reel_click_02 = extract_click(rc_src, 2.20, 2.75, 0.45)
    reel_click_03 = extract_click(rc_src, 4.85, 5.20, 0.90)

    # =========================================================================
    # WRITE ALL 13 48kHz / 24-bit MONO MASTERS + MANIFEST + AUDITION STRIPS
    # =========================================================================
    masters_map = [
        ("SW_Fishing_CastWhoosh_01", whoosh_01, False, "att_rod",   "Real fishing-rod throw (464697) + long bamboo whip (855844) + line zip (853287)"),
        ("SW_Fishing_CastWhoosh_02", whoosh_02, False, "att_rod",   "Real long bamboo whip (855844) + fishing-rod throw (464697) + line zip (853287)"),
        ("SW_Fishing_CastWhoosh_03", whoosh_03, False, "att_rod",   "Real bamboo air cuts (60030, 60013) + fishing-rod throw (464697)"),
        ("SW_Fishing_BaitPlop_01",   plop_01,   False, "att_water", "Real small stone water drop + droplets (420227) + fishing lure plop (853279)"),
        ("SW_Fishing_BaitPlop_02",   plop_02,   False, "att_water", "Real calm water cavity plop (164596) + lossless S_DW715_water_01 droplets"),
        ("SW_Fishing_BaitPlop_03",   plop_03,   False, "att_water", "Real fishing lure plop (853279) + lossless S_DW715_water_03 + 420227 cavity"),
        ("SW_Fishing_BaitPlop_04",   plop_04,   False, "att_water", "Lossless S_DW715_water_04 + calm cavity plop (164596) + secondary droplets (420227)"),
        ("SW_Fishing_FishSplash_01", fish_splash_01, False, "att_water", "Real Zoom H2 splash (212143) + calm water body (164596)"),
        ("SW_Fishing_FishSplash_02", fish_splash_02, False, "att_water", "Real Zoom H2 splash var (212143) + lossless S_DW715_water_03 + droplets (420227)"),
        ("SW_Fishing_ReelSpin_Loop", reel_spin_loop, True,  "att_rod",   "Seamless 3.45s real brass fly-reel slow wind (507078) + Zoom H6 brass body (408252)"),
        ("SW_Fishing_ReelDrag_Loop", reel_drag_loop, True,  "att_rod",   "Seamless 3.00s real metal fly-reel running drag zizz (507099)"),
        ("SW_Fishing_ReelClick_01",  reel_click_01,  False, "att_rod",   "Isolated dry steel ratchet pawl click 1 (181634)"),
        ("SW_Fishing_ReelClick_02",  reel_click_02,  False, "att_rod",   "Isolated dry steel ratchet pawl click 2 (181634)"),
        ("SW_Fishing_ReelClick_03",  reel_click_03,  False, "att_rod",   "Isolated dry steel ratchet pawl click 3 (181634)"),
    ]

    manifest = []
    import_sounds = []
    for name, audio, is_loop, att_key, desc in masters_map:
        out_wav = MASTERS / f"{name}.wav"
        write_wav24(out_wav, audio)
        stats = analyze_master(audio)
        # For loops, also verify 2x stitched loop seam jump (max diff across boundary vs RMS)
        seam_note = None
        if is_loop:
            seam_jump = abs(float(audio[0] - audio[-1]))
            seam_db = round(20.0 * np.log10(seam_jump + 1e-12), 1)
            stats["loop_seam_jump_dbfs"] = seam_db
            seam_note = f" | seam={seam_db}dBFS"
        else:
            seam_note = ""
        sha = hashlib.sha256(out_wav.read_bytes()).hexdigest()
        rec = {"name": name, "wav": str(out_wav), "looping": is_loop, "desc": desc, "sha256": sha, **stats}
        manifest.append(rec)
        print(f"[MASTER] {name:26s} | dur={stats['duration_s']:5.2f}s | pk={stats['peak_dbfs']:5.1f}dB | rms={stats['rms_dbfs']:5.1f}dB | onset={stats['onset_ms']:4.1f}ms | bands={stats['bands_pct']}{seam_note}", flush=True)

        import_sounds.append({
            "wav_path": str(out_wav),
            "destination_path": "/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio",
            "asset_name": name,
            "looping": is_loop,
            "volume": 1.0,
            "compression_quality": 90,
            "loading_behavior": "FORCE_INLINE",
            "attenuation": att_key,
            "concurrency": "con_fishing",
            "force_reimport": True,
            "source_provenance": str(ROOT / "sources_manifest.json"),
        })

    # Audition strips (separated by 0.45s clean silence)
    gap = np.zeros(int(0.45 * SR))
    write_wav24(PREVIEWS / "PREVIEW_01_CastWhoosh_3x.wav", np.concatenate([whoosh_01, gap, whoosh_02, gap, whoosh_03]))
    write_wav24(PREVIEWS / "PREVIEW_02_BaitPlop_4x_FishSplash_2x.wav", np.concatenate([plop_01, gap, plop_02, gap, plop_03, gap, plop_04, gap, fish_splash_01, gap, fish_splash_02]))
    write_wav24(PREVIEWS / "PREVIEW_03_ReelSpin_Drag_Clicks.wav", np.concatenate([
        cos_fade(reel_spin_loop, 40, 120), gap,
        cos_fade(reel_drag_loop, 40, 120), gap,
        reel_click_01, np.zeros(int(0.25 * SR)), reel_click_02, np.zeros(int(0.25 * SR)), reel_click_03,
    ]))
    # Full realistic 9.5s live fishing acoustic demo (Cast -> Free-spool -> Bait Plop -> Steady Reel -> Fish Drag -> Stop Click!)
    demo = mix_at([
        (whoosh_01, 0.20, 0.0),
        (cos_fade(slice_s(reel_drag_loop, 0.0, 0.60), 30, 140), 0.36, -9.5),  # brief free-spool release!
        (plop_01,   0.98, 0.0),
        (cos_fade(slice_s(reel_spin_loop, 0.0, 2.40), 50, 120), 2.50, -1.5),  # steady reeling in!
        (reel_click_01, 4.92, -3.0),
        (fish_splash_01, 5.30, -1.0),
        (cos_fade(slice_s(reel_drag_loop, 0.0, 1.80), 40, 140), 5.45, -1.0),  # fish surge metal drag!
        (cos_fade(slice_s(reel_spin_loop, 0.0, 1.60), 40, 140), 7.35, -1.0),  # recover reel!
        (reel_click_02, 8.98, -3.0),
    ], 9.40)
    write_wav24(PREVIEWS / "PREVIEW_FULL_FishingAcousticDemo.wav", np.clip(demo, -0.95, 0.95))

    (ROOT / "master_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write UE5 import_spec.json
    import_spec = {
        "attenuations": {
            "att_rod": {
                "destination_path": "/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio",
                "name": "ATT_Fishing_Rod_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 180.0,
                "falloff_distance": 2200.0,
            },
            "att_water": {
                "destination_path": "/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio",
                "name": "ATT_Fishing_Water_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 380.0,
                "falloff_distance": 3600.0,
            },
        },
        "concurrencies": {
            "con_fishing": {
                "destination_path": "/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio",
                "name": "CON_Fishing_Action",
                "max_count": 8,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            },
        },
        "sounds": import_sounds,
    }
    (ROOT / "import_spec.json").write_text(json.dumps(import_spec, indent=2, ensure_ascii=False), encoding="utf-8")

    # =========================================================================
    # RENDER WAVEFORM + LOG-SPECTROGRAM QA SHEET (6 representative heroes + 2x loop seam check!)
    # =========================================================================
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, axes = plt.subplots(3, 2, figsize=(16, 11), facecolor="#0e1116")
    fig.suptitle("FishingCabin-R82 · 写实钓鱼三核心音效（真实 CC0-1.0 棚录/外录母带 48kHz/24-bit）波形与对数频谱验收", color="#ebdcb9", fontsize=15, fontweight="bold", y=0.98)

    qa_items = [
        ("1. 甩竿竹竿划空声 (SW_Fishing_CastWhoosh_01)", whoosh_01, None),
        ("2. 甩竿竹竿划空声变体 (SW_Fishing_CastWhoosh_02)", whoosh_02, None),
        ("3. 饵料掉入水中声 (SW_Fishing_BaitPlop_01)", plop_01, None),
        ("4. 饵料掉入水中声变体 (SW_Fishing_BaitPlop_02)", plop_02, None),
        ("5. 金属轮滑收线无缝循环 2x 接缝校核 (SW_Fishing_ReelSpin_Loop)", np.concatenate([reel_spin_loop, reel_spin_loop]), len(reel_spin_loop) / SR),
        ("6. 高张力鱼拉泄力金属声 2x 接缝校核 (SW_Fishing_ReelDrag_Loop)", np.concatenate([reel_drag_loop, reel_drag_loop]), len(reel_drag_loop) / SR),
    ]
    for ax, (title, sig, seam_t) in zip(axes.flat, qa_items):
        ax.set_facecolor("#151a22")
        st = analyze_master(sig if seam_t is None else sig[:len(sig) // 2])
        Pxx, freqs, bins, im = ax.specgram(sig, NFFT=1024, Fs=SR, noverlap=768, cmap="inferno", vmin=-95, vmax=-20)
        ax.set_yscale("symlog", linthresh=200)
        ax.set_ylim(50, 16000)
        ax.set_title(f"{title}\nPk={st['peak_dbfs']}dB | RMS={st['rms_dbfs']}dB | Dur={st['duration_s']}s | Sub/Lo/Mid/Hi={st['bands_pct']['sub']}/{st['bands_pct']['lo']}/{st['bands_pct']['mid']}/{st['bands_pct']['hi']}%", color="#e0e4e8", fontsize=10)
        ax.set_ylabel("Hz", color="#9aa6b2", fontsize=9)
        ax.set_xlabel("Time (s)", color="#9aa6b2", fontsize=9)
        ax.tick_params(colors="#9aa6b2", labelsize=8)
        if seam_t is not None:
            ax.axvline(seam_t, color="#4ce0b3", linestyle="--", linewidth=1.4, label="Loop Seam")
            ax.legend(loc="upper right", fontsize=8, facecolor="#151a22", edgecolor="#4ce0b3", labelcolor="#4ce0b3")
        # Overlay subtle normalized waveform in lower strip
        t_ax = np.linspace(0.0, len(sig) / SR, len(sig))[::max(1, len(sig) // 1600)]
        w_ax = sig[::max(1, len(sig) // 1600)]
        ax2 = ax.twinx()
        ax2.plot(t_ax, w_ax, color="#8cd0ff", alpha=0.42, linewidth=0.6)
        ax2.set_ylim(-1.15, 3.2)
        ax2.set_yticks([])

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    qa_rev = REV_DIR / "FishingAudio_R82_WaveformSpectrogram_QA.png"
    qa_art = ART_DIR / "FishingAudio_R82_WaveformSpectrogram_QA.png"
    fig.savefig(qa_rev, dpi=130, facecolor=fig.get_facecolor())
    plt.close(fig)
    shutil.copy2(qa_rev, qa_art)
    print(f"\nSAVED_QA_SHEET {qa_rev}", flush=True)
    print(f"SAVED_IMPORT_SPEC {ROOT / 'import_spec.json'} ({len(import_sounds)} sounds)", flush=True)


if __name__ == "__main__":
    main()
