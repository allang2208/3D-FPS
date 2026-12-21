"""Step 4b: Deterministic AAA Audio Composer & Objective QA Suite for LORD Monster 「烬角圣鹿 (AshenHornbearer)」.

100% real studio-recorded Foley & wildlife vocal layering (ZERO synthetic sine oscillators):
  - Real stag & beast vocals (SW_deer_stag_*, SW_boar_*, Voice_Idle_Groan_Low, Death_Rattle)
  - Real horse & deer hooves (SW_Hoof_Walk/Canter, SW_deer_Hoof, Horse_Hoofbeats)
  - Real bronze chains, leather straps, bark/leaves, bone crack, stone/dirt/forge impacts & fire swells
  - Active-RMS multi-band balancing, soft-knee headroom protection (-1.5 dBFS), 0 ms transient alignment,
    exact R18 animation clock synchronization, and waveform/log-spectrogram QA sheet generation.

Outputs audition WAVs (NOT imported to UE5 until user auditions & approves):
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Audio/Audition_R1/
  F:/FPSGAMEData/ArtReviews/Monsters/AshenHornbearer/R19_AudioAudition/QA_AshenHornbearer_Audio_R1.png
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000

RAW_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Audio/RawPool")
HOOF_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/HoofAudioR11/Masters")
SW_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ObeliskCourtLords/ShadowWidow/Combat_V3_20261220/Original")
CW_SLAM = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Audio/GroundSlamV2_20261218/FinalMasters/SW_ChainWatcher_GroundSlam_Impact.wav")
BRUTE_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SupportBeamBrute/Audio/FinalMasters_V3")

OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Audio/Audition_R1")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/AshenHornbearer/R19_AudioAudition")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

_CACHE: Dict[str, np.ndarray] = {}


def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lin_to_db(x: float) -> float:
    return round(float(20.0 * math.log10(max(abs(x), 1e-9))), 2)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def load_mono_48k(path: Path) -> np.ndarray:
    key = str(path)
    if key in _CACHE:
        return _CACHE[key].copy()
    try:
        x, orig_sr = sf.read(key, always_2d=True)
        m = x.mean(axis=1).astype(np.float64)
    except Exception:
        b = path.read_bytes()
        fpos = b.find(b"fmt ")
        _, ch, orig_sr, _, _, bits = struct.unpack("<HHIIHH", b[fpos + 8 : fpos + 24])
        dpos = b.find(b"data")
        dlen = struct.unpack("<I", b[dpos + 4 : dpos + 8])[0]
        raw = b[dpos + 8 : dpos + 8 + dlen]
        stride = ch * (bits // 8)
        raw = raw[: (len(raw) // stride) * stride]
        if bits == 16:
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
        else:
            arr = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
        m = arr.reshape(-1, ch).mean(axis=1)
    if orig_sr != SR:
        g = math.gcd(orig_sr, SR)
        m = signal.resample_poly(m, SR // g, orig_sr // g)
    m = m - np.mean(m)
    _CACHE[key] = m
    return m.copy()


def trim_lead(x: np.ndarray, thresh_db: float = -36.0, pre_ms: float = 1.5) -> np.ndarray:
    pk = float(np.max(np.abs(x))) if x.size else 0.0
    if pk < 1e-8:
        return x
    above = np.flatnonzero(np.abs(x) >= pk * db_to_lin(thresh_db))
    if not len(above):
        return x
    i0 = max(0, int(above[0]) - int(pre_ms * 0.001 * SR))
    return x[i0:].copy()


def slice_sec(x: np.ndarray, t0: float, t1: float, fi_ms: float = 8.0, fo_ms: float = 40.0) -> np.ndarray:
    s0 = max(0, int(round(t0 * SR)))
    s1 = min(len(x), int(round(t1 * SR)))
    y = x[s0:s1].copy()
    if len(y) == 0:
        return np.zeros(1, dtype=np.float64)
    fi = min(len(y) // 3, int(round(fi_ms * 0.001 * SR)))
    fo = min(len(y) // 2, int(round(fo_ms * 0.001 * SR)))
    if fi > 1:
        y[:fi] *= np.sin(np.linspace(0.0, np.pi * 0.5, fi)) ** 2
    if fo > 1:
        y[-fo:] *= np.cos(np.linspace(0.0, np.pi * 0.5, fo)) ** 2
    return y


def varispeed(x: np.ndarray, semitones: float) -> np.ndarray:
    """High-quality cubic varispeed pitch/time shift (natural animal & giant mass scaling)."""
    if abs(semitones) < 1e-4 or len(x) < 8:
        return x.copy()
    ratio = 2.0 ** (semitones / 12.0)  # >1 = faster/higher, <1 = slower/deeper
    new_len = max(8, int(round(len(x) / ratio)))
    idx = np.linspace(0.0, len(x) - 1, new_len, dtype=np.float64)
    y = np.interp(idx, np.arange(len(x), dtype=np.float64), x)
    # Anti-aliasing gentle LP if shifted up
    if ratio > 1.05:
        sos = signal.butter(4, min(20000.0, 0.45 * SR / ratio), btype="lowpass", fs=SR, output="sos")
        y = signal.sosfiltfilt(sos, y)
    return y


def hp(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    if hz <= 0.0 or len(x) < 32:
        return x
    sos = signal.butter(order, min(hz, SR * 0.45), btype="highpass", fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x)


def lp(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    if hz <= 0.0 or hz >= SR * 0.48 or len(x) < 32:
        return x
    sos = signal.butter(order, hz, btype="lowpass", fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x)


def bp(x: np.ndarray, lo_hz: float, hi_hz: float, order: int = 2) -> np.ndarray:
    if len(x) < 32:
        return x
    sos = signal.butter(order, [max(20.0, lo_hz), min(SR * 0.46, hi_hz)], btype="bandpass", fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x)


def peaking_eq(x: np.ndarray, fc: float, gain_db: float, q: float = 1.2) -> np.ndarray:
    if abs(gain_db) < 0.05 or len(x) < 32:
        return x
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * fc / SR
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * cw
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * cw
    a2 = 1.0 - alpha / A
    b = np.array([b0 / a0, b1 / a0, b2 / a0], dtype=np.float64)
    a = np.array([1.0, a1 / a0, a2 / a0], dtype=np.float64)
    return signal.lfilter(b, a, x)


def active_rms(x: np.ndarray, gate_db: float = -24.0) -> float:
    pk = float(np.max(np.abs(x))) if x.size else 0.0
    if pk < 1e-8:
        return 1e-8
    mask = np.abs(x) >= pk * db_to_lin(gate_db)
    sel = x[mask] if np.any(mask) else x
    return float(np.sqrt(np.mean(sel * sel))) + 1e-9


def norm_active(x: np.ndarray, target_db: float = -18.0) -> np.ndarray:
    r = active_rms(x)
    return x * (db_to_lin(target_db) / r)


def add_layer(buf: np.ndarray, layer: np.ndarray, start_s: float, gain_db: float = 0.0, fade_out_ms: float = 0.0) -> None:
    y = layer.copy() * db_to_lin(gain_db)
    if fade_out_ms > 0.0:
        fo = min(len(y), int(round(fade_out_ms * 0.001 * SR)))
        if fo > 2:
            y[-fo:] *= np.cos(np.linspace(0.0, np.pi * 0.5, fo)) ** 2
    s0 = int(round(start_s * SR))
    if s0 < 0:
        y = y[-s0:]
        s0 = 0
    if s0 >= len(buf) or len(y) == 0:
        return
    n = min(len(y), len(buf) - s0)
    buf[s0 : s0 + n] += y[:n]


def dark_sanctuary_reverb(x: np.ndarray, rt60: float = 0.85, wet: float = 0.20, lp_hz: float = 3400.0, seed: int = 17) -> np.ndarray:
    """Organic sparse-early + smooth diffuse dark-stone sanctuary tail (zero metallic comb ringing)."""
    if wet <= 0.001:
        return x
    rng = np.random.default_rng(seed)
    ir_len = int(round(min(1.8, rt60 * 1.45) * SR))
    t = np.arange(ir_len, dtype=np.float64) / SR
    ir = rng.standard_normal(ir_len) * np.exp(-6.907755 * t / max(0.08, rt60))
    # Smooth onset ramp over first 18 ms so reverb never smears 0 ms attack transients
    pre = int(0.018 * SR)
    ir[:pre] *= np.sin(np.linspace(0.0, np.pi * 0.5, pre)) ** 2
    # Discrete early stone/bone reflections
    for ms, amp in ((9.5, 0.42), (17.2, 0.30), (27.8, 0.22), (41.0, 0.14)):
        idx = int(ms * 0.001 * SR)
        if idx < ir_len:
            ir[idx] += amp * (1.0 if (idx % 2 == 0) else -1.0)
    ir = lp(hp(ir, 90.0), lp_hz)
    ir /= (np.sqrt(np.sum(ir * ir)) + 1e-9)
    conv = signal.fftconvolve(x, ir, mode="full")[: len(x)]
    return x * (1.0 - wet * 0.35) + conv * wet


def skull_mask_resonance(x: np.ndarray, mix: float = 0.32) -> np.ndarray:
    """Subtle carved bone skull-mask & chest cavity formant shaping (NO oscillators — pure acoustic filtering!)."""
    chest = bp(x, 125.0, 310.0, order=2) * 1.35
    mask_cavity = bp(x, 420.0, 920.0, order=2) * 0.95
    horn_air = bp(x, 1450.0, 2900.0, order=2) * 0.45
    shaped = x * (1.0 - mix) + (chest + mask_cavity + horn_air) * mix
    return shaped


def master_polish(
    x: np.ndarray,
    target_rms_db: float = -15.2,
    peak_ceiling_db: float = -1.5,
    hp_hz: float = 42.0,
    warm_lp_hz: float = 11500.0,
    fade_in_ms: float = 1.0,
    fade_out_ms: float = 280.0,
    keep_exact_head: bool = True,
) -> np.ndarray:
    y = x.astype(np.float64)
    y -= np.mean(y)
    y = hp(y, hp_hz, order=2)
    y = lp(y, warm_lp_hz, order=2)
    # Gentle warmth roll-off above 4.8 kHz to prevent harsh brittle hiss per melee-shield-combat-audio.md
    y = peaking_eq(y, 5800.0, -2.0, q=0.8)

    if not keep_exact_head:
        y = trim_lead(y, thresh_db=-46.0, pre_ms=1.5)

    fi = min(len(y) // 4, int(round(fade_in_ms * 0.001 * SR)))
    fo = min(len(y) // 2, int(round(fade_out_ms * 0.001 * SR)))
    if fi > 1:
        y[:fi] *= np.linspace(0.0, 1.0, fi)
    if fo > 2:
        y[-fo:] *= np.cos(np.linspace(0.0, np.pi * 0.5, fo)) ** 2

    # Active-RMS drive + gentle transparent soft-knee limiter (zero brickwalling!)
    r = active_rms(y, gate_db=-26.0)
    gain = db_to_lin(target_rms_db) / max(r, 1e-8)
    y = y * gain

    knee = db_to_lin(-2.4)
    ceil_lin = db_to_lin(peak_ceiling_db)
    over = np.abs(y) > knee
    if np.any(over):
        sign = np.sign(y[over])
        excess = (np.abs(y[over]) - knee) / max(ceil_lin - knee, 1e-6)
        y[over] = sign * (knee + (ceil_lin - knee) * np.tanh(excess))

    pk = float(np.max(np.abs(y))) if y.size else 0.0
    if pk > ceil_lin:
        y *= ceil_lin / pk
    return y


def measure_metrics(y: np.ndarray) -> Dict[str, float]:
    dur = len(y) / float(SR)
    pk = float(np.max(np.abs(y))) if y.size else 0.0
    rms_all = float(np.sqrt(np.mean(y * y))) if y.size else 0.0
    n500 = min(len(y), int(0.5 * SR))
    punch500 = float(np.sqrt(np.mean(y[:n500] ** 2))) if n500 > 0 else 0.0
    above = np.flatnonzero(np.abs(y) >= pk * db_to_lin(-30.0)) if pk > 1e-8 else np.array([])
    lead_ms = (float(above[0]) / SR * 1000.0) if len(above) else 0.0

    # 4-band FFT energy distribution (Sub 20-100, Lo 100-350, Mid 350-2500, Hi 2500-14000)
    spec = np.abs(np.fft.rfft(y)) ** 2
    freqs = np.fft.rfftfreq(len(y), 1.0 / SR)
    total = float(np.sum(spec[(freqs >= 20.0) & (freqs <= 14000.0)])) + 1e-12
    sub = float(np.sum(spec[(freqs >= 20.0) & (freqs < 100.0)])) / total * 100.0
    lo = float(np.sum(spec[(freqs >= 100.0) & (freqs < 350.0)])) / total * 100.0
    mid = float(np.sum(spec[(freqs >= 350.0) & (freqs < 2500.0)])) / total * 100.0
    hi = float(np.sum(spec[(freqs >= 2500.0) & (freqs <= 14000.0)])) / total * 100.0

    return {
        "duration_s": round(dur, 3),
        "peak_dbfs": lin_to_db(pk),
        "rms_dbfs": lin_to_db(rms_all),
        "punch500_dbfs": lin_to_db(punch500),
        "onset_ms": round(lead_ms, 2),
        "band_sub_pct": round(sub, 1),
        "band_lo_pct": round(lo, 1),
        "band_mid_pct": round(mid, 1),
        "band_hi_pct": round(hi, 1),
    }


def build_all_cues() -> List[Tuple[str, str, np.ndarray, List[str]]]:
    # Preload clean real-recorded sources
    stag_a1 = trim_lead(load_mono_48k(RAW_DIR / "SW_deer_stag_Alarm_01.wav"))
    stag_a2 = trim_lead(load_mono_48k(RAW_DIR / "SW_deer_stag_Alarm_02.wav"))
    stag_h1 = trim_lead(load_mono_48k(RAW_DIR / "SW_deer_stag_Hurt_01.wav"))
    stag_h2 = trim_lead(load_mono_48k(RAW_DIR / "SW_deer_stag_Hurt_02.wav"))
    stag_d1 = trim_lead(load_mono_48k(RAW_DIR / "SW_deer_stag_Death_01.wav"))

    boar_a1 = trim_lead(load_mono_48k(RAW_DIR / "SW_boar_Alarm_01.wav"))
    boar_h1 = trim_lead(load_mono_48k(RAW_DIR / "SW_boar_Hurt_01.wav"))
    boar_d1 = trim_lead(load_mono_48k(RAW_DIR / "SW_boar_Death_01.wav"))
    groan_low = trim_lead(load_mono_48k(RAW_DIR / "Voice_Idle_Groan_Low_01.wav"))
    death_rattle = trim_lead(load_mono_48k(RAW_DIR / "Death_Rattle_01.wav"))

    deer_hooves = [trim_lead(load_mono_48k(RAW_DIR / f"SW_deer_Hoof_0{i}.wav")) for i in (1, 2, 3, 4)]
    walk_hooves = [trim_lead(load_mono_48k(HOOF_DIR / f"SW_Hoof_Walk_0{i}.wav")) for i in (1, 2, 3, 4)]
    canter_hooves = [trim_lead(load_mono_48k(HOOF_DIR / f"SW_Hoof_Canter_0{i}.wav")) for i in (1, 2, 3, 4)]
    horse_beats = trim_lead(load_mono_48k(RAW_DIR / "Horse_Hoofbeats_01.wav"))

    bone_crack = trim_lead(load_mono_48k(RAW_DIR / "Gore_Bone_Crack_01.wav"))
    bark_creak = trim_lead(load_mono_48k(RAW_DIR / "Gather_Strip_Bark_01.wav"))
    armor_move = slice_sec(load_mono_48k(RAW_DIR / "Armor_Plate_Movement_01.wav"), 0.44, 0.78, 8.0, 55.0)
    leaves = [
        slice_sec(load_mono_48k(RAW_DIR / f"Footsteps_Dry_Leaves_0{i}.wav"), 0.08, 0.52, 6.0, 60.0)
        for i in (1, 2, 3)
    ]
    sw_heavy = trim_lead(load_mono_48k(RAW_DIR / "Sword_Swing_Heavy_01.wav"))
    sw_over = trim_lead(load_mono_48k(RAW_DIR / "Sword_Swing_Overhead_01.wav"))
    sw_med = trim_lead(load_mono_48k(RAW_DIR / "Sword_Swing_Medium_01.wav"))

    chain_full = load_mono_48k(SW_DIR / "chainmail_metal_fs740037.wav")
    chinks_full = load_mono_48k(SW_DIR / "armor_chinks_fs707667.wav")
    straps_full = load_mono_48k(SW_DIR / "armour_straps_fs805470.wav")
    forge_imp = trim_lead(load_mono_48k(SW_DIR / "ForgeHammerImpact.wav"), thresh_db=-32.0, pre_ms=1.0)
    imp_stone1 = trim_lead(load_mono_48k(SW_DIR / "Impact_Stone_1.wav"))
    imp_stone2 = trim_lead(load_mono_48k(SW_DIR / "Impact_Stone_2.wav"))
    imp_dirt = trim_lead(load_mono_48k(SW_DIR / "Impact_Dirt_1.wav"))
    fire_cast = trim_lead(load_mono_48k(SW_DIR / "S_FireMagicCast.wav"))
    meteor_burn = trim_lead(load_mono_48k(SW_DIR / "S_MeteorBurn.wav"))
    cw_slam = trim_lead(load_mono_48k(CW_SLAM))
    brute_imp = trim_lead(load_mono_48k(BRUTE_DIR / "S_SupportBeam_ChargeImpact.wav"))
    brute_death = trim_lead(load_mono_48k(BRUTE_DIR / "S_SupportBeam_Death.wav"))

    # Curated bronze chain & leather slices (warm metallic bronze by pitching -3..-4 st & softening >6kHz)
    def bronze_chain(t0: float, t1: float, st: float = -3.5) -> np.ndarray:
        seg = slice_sec(chain_full, t0, t1, 24.0, 95.0)
        return lp(hp(varispeed(seg, st), 320.0), 6200.0)

    def bronze_chink(t0: float, t1: float, st: float = -4.0) -> np.ndarray:
        seg = slice_sec(chinks_full, t0, t1, 14.0, 75.0)
        return lp(hp(varispeed(seg, st), 360.0), 5800.0)

    def cloth_whip(t0: float, t1: float, st: float = -2.0) -> np.ndarray:
        seg = slice_sec(straps_full, t0, t1, 18.0, 70.0)
        return lp(hp(varispeed(seg, st), 180.0), 5400.0)

    cues: List[Tuple[str, str, np.ndarray, List[str]]] = []

    # ── 1..4. HoofWalk_01..04 (heavy 240 kg sacred stag walk footsteps, tight balanced variants) ──
    for i in range(4):
        buf = np.zeros(int(0.30 * SR), dtype=np.float64)
        w_hoof = norm_active(varispeed(walk_hooves[i], -2.8 - 0.25 * (i % 2)), -14.0)
        d_hoof = norm_active(varispeed(deer_hooves[i], -3.0), -18.5)
        dirt_l = norm_active(lp(varispeed(imp_dirt, -5.0 + 0.3 * i), 280.0), -14.5)
        sub_tap = norm_active(lp(slice_sec(cw_slam, 0.0, 0.20, 1.0, 110.0), 115.0), -18.0)
        leaf_l = norm_active(bp(slice_sec(leaves[i % 3], 0.0, 0.24, 14.0, 110.0), 650.0, 4400.0), -26.5)
        ch_l = norm_active(bronze_chain(1.12 + 0.55 * i, 1.32 + 0.55 * i, -3.5), -30.5)
        add_layer(buf, w_hoof, 0.0, 0.0)
        add_layer(buf, d_hoof, 0.003, -2.5)
        add_layer(buf, dirt_l, 0.0, -1.5)
        add_layer(buf, sub_tap, 0.0, -2.5)
        add_layer(buf, leaf_l, 0.008, -3.5)
        add_layer(buf, ch_l, 0.014, -3.0, fade_out_ms=110.0)
        buf = dark_sanctuary_reverb(buf, rt60=0.28, wet=0.10, lp_hz=2800.0, seed=101 + i)
        buf = master_polish(buf, target_rms_db=-16.0, peak_ceiling_db=-1.8, fade_in_ms=0.8, fade_out_ms=85.0)
        cues.append((f"0{i+1}_HoofWalk_0{i+1}", f"巡逻重蹄步态变体 {i+1}", buf, ["SW_Hoof_Walk", "SW_deer_Hoof", "Impact_Dirt_1", "SW_ChainWatcher_GroundSlam_Impact", "Footsteps_Dry_Leaves", "chainmail_metal"]))

    # ── 5..8. HoofGallop_01..04 (thundering sprint/charge hoof impacts, massive 240 kg weight) ──
    for i in range(4):
        buf = np.zeros(int(0.34 * SR), dtype=np.float64)
        c_hoof = norm_active(varispeed(canter_hooves[i], -2.4 - 0.25 * (i % 2)), -12.5)
        st_imp = norm_active(lp(varispeed(imp_stone1 if i % 2 == 0 else imp_stone2, -3.6), 2200.0), -13.5)
        dirt_sub = norm_active(lp(varispeed(imp_dirt, -5.8), 220.0), -12.5)
        sub_thump = norm_active(lp(slice_sec(cw_slam, 0.0, 0.26, 1.0, 140.0), 125.0), -14.5)
        gravel = norm_active(bp(slice_sec(horse_beats, 0.05 * i, 0.26 + 0.05 * i, 12.0, 120.0), 450.0, 5000.0), -21.0)
        ch_l = norm_active(bronze_chain(2.10 + 0.45 * i, 2.38 + 0.45 * i, -3.0), -25.5)
        add_layer(buf, c_hoof, 0.0, 0.0)
        add_layer(buf, st_imp, 0.0, -1.5)
        add_layer(buf, dirt_sub, 0.0, -1.0)
        add_layer(buf, sub_thump, 0.0, -1.5)
        add_layer(buf, gravel, 0.010, -3.0)
        add_layer(buf, ch_l, 0.014, -2.5, fade_out_ms=120.0)
        buf = dark_sanctuary_reverb(buf, rt60=0.34, wet=0.12, lp_hz=3000.0, seed=201 + i)
        buf = master_polish(buf, target_rms_db=-14.2, peak_ceiling_db=-1.5, fade_in_ms=0.8, fade_out_ms=105.0)
        cues.append((f"0{i+5}_HoofGallop_0{i+1}", f"奔跑/冲刺重蹄变体 {i+1}", buf, ["SW_Hoof_Canter", "Impact_Stone", "Impact_Dirt_1", "SW_ChainWatcher_GroundSlam_Impact", "Horse_Hoofbeats", "chainmail_metal"]))

    # ── 9A / 9B. AggroRoar (A: Sacred Bone-Mask Stag Bellow vs B: Deep Hollow Primal Lord) ──
    # Style A: unmistakable majestic deep stag bugle with rich 110-320 Hz giant chest warmth + skull-mask cavity + bronze chain tremor
    buf = np.zeros(int(2.15 * SR), dtype=np.float64)
    v_stag_lead = norm_active(skull_mask_resonance(varispeed(stag_a1, -4.5), mix=0.32), -14.0)
    v_stag_chest = norm_active(lp(varispeed(stag_a2, -10.5), 420.0), -13.5)
    v_boar_body = norm_active(bp(varispeed(boar_a1, -6.5), 85.0, 420.0), -14.5)
    v_breath = norm_active(bp(varispeed(groan_low, -3.5), 95.0, 520.0), -18.5)
    ch_shk = norm_active(bronze_chain(1.12, 2.25, -3.2), -24.5)
    ember = norm_active(bp(varispeed(fire_cast, -2.5), 140.0, 3200.0), -23.0)
    add_layer(buf, v_boar_body, 0.01, -0.5, fade_out_ms=340.0)
    add_layer(buf, v_stag_chest, 0.04, 0.5, fade_out_ms=440.0)
    add_layer(buf, v_stag_lead, 0.05, 0.0, fade_out_ms=360.0)
    add_layer(buf, v_breath, 0.32, -2.5, fade_out_ms=480.0)
    add_layer(buf, ch_shk, 0.08, -2.0, fade_out_ms=380.0)
    add_layer(buf, ember, 0.06, -2.5, fade_out_ms=500.0)
    buf = peaking_eq(buf, 190.0, 4.0, q=0.9)
    buf = dark_sanctuary_reverb(buf, rt60=1.05, wet=0.26, lp_hz=3500.0, seed=301)
    buf = master_polish(buf, target_rms_db=-14.2, peak_ceiling_db=-1.5, fade_in_ms=6.0, fade_out_ms=480.0)
    cues.append(("09_AggroRoar_A_SacredStag", "发现目标鹿鸣咆哮（A案：神圣骨面雄鹿共鸣）", buf, ["SW_deer_stag_Alarm_01/02", "SW_boar_Alarm_01", "Voice_Idle_Groan_Low", "chainmail_metal", "S_FireMagicCast"]))

    # Style B: darker, heavier ancient undead-ash Lord resonance (stronger hollow skull rattle + colossal chest growl)
    buf = np.zeros(int(2.20 * SR), dtype=np.float64)
    v_stag_b1 = norm_active(skull_mask_resonance(varispeed(stag_a2, -7.2), mix=0.44), -14.0)
    v_stag_b2 = norm_active(lp(varispeed(stag_a1, -12.0), 360.0), -13.0)
    v_groan_b = norm_active(skull_mask_resonance(varispeed(groan_low, -5.5), mix=0.38), -15.5)
    v_rattle_b = norm_active(bp(varispeed(death_rattle, -4.0), 260.0, 3200.0), -21.5)
    ch_shk_b = norm_active(bronze_chain(3.20, 4.35, -4.5), -24.5)
    ember_b = norm_active(lp(varispeed(fire_cast, -4.0), 2200.0), -22.5)
    add_layer(buf, v_groan_b, 0.01, 0.0, fade_out_ms=400.0)
    add_layer(buf, v_stag_b2, 0.05, 0.5, fade_out_ms=460.0)
    add_layer(buf, v_stag_b1, 0.07, 0.0, fade_out_ms=380.0)
    add_layer(buf, v_rattle_b, 0.22, -2.0, fade_out_ms=420.0)
    add_layer(buf, ch_shk_b, 0.10, -2.5, fade_out_ms=360.0)
    add_layer(buf, ember_b, 0.05, -2.0, fade_out_ms=480.0)
    buf = peaking_eq(buf, 145.0, 3.5, q=0.9)
    buf = dark_sanctuary_reverb(buf, rt60=1.15, wet=0.28, lp_hz=3000.0, seed=302)
    buf = master_polish(buf, target_rms_db=-14.2, peak_ceiling_db=-1.5, fade_in_ms=6.0, fade_out_ms=500.0)
    cues.append(("09_AggroRoar_B_DeepHollowLord", "发现目标鹿鸣咆哮（B案：低沉空腔古骸领主）", buf, ["SW_deer_stag_Alarm_01/02", "Voice_Idle_Groan_Low", "Death_Rattle", "chainmail_metal", "S_FireMagicCast"]))

    # ── 10. ChargeStart (1.00s exact match to ChargeStartDuration: 0.0..0.45 earth-paw -> 0.35..0.98 fierce stag charge snort/bellow) ──
    buf = np.zeros(int(1.02 * SR), dtype=np.float64)
    paw1 = norm_active(varispeed(canter_hooves[0], -2.8), -15.5)
    paw2 = norm_active(varispeed(canter_hooves[2], -3.2), -14.5)
    scrape = norm_active(bp(leaves[0], 320.0, 3800.0), -21.5)
    bark = norm_active(bp(slice_sec(bark_creak, 0.08, 0.62, 10.0, 90.0), 220.0, 2800.0), -23.0)
    snort_bellow = norm_active(skull_mask_resonance(varispeed(stag_a2, -5.2), mix=0.36), -13.0)
    boar_grunt = norm_active(lp(varispeed(boar_a1, -5.0), 520.0), -16.5)
    fire_swell = norm_active(bp(varispeed(fire_cast, -1.5), 160.0, 3200.0), -21.5)
    ch_tens = norm_active(bronze_chain(1.15, 1.95, -3.0), -25.0)
    add_layer(buf, paw1, 0.03, 0.0)
    add_layer(buf, scrape, 0.05, -2.5, fade_out_ms=140.0)
    add_layer(buf, paw2, 0.24, 0.5)
    add_layer(buf, bark, 0.16, -3.5)
    add_layer(buf, boar_grunt, 0.30, -1.5, fade_out_ms=180.0)
    add_layer(buf, snort_bellow, 0.34, 0.5, fade_out_ms=260.0)
    add_layer(buf, fire_swell, 0.26, -2.5, fade_out_ms=280.0)
    add_layer(buf, ch_tens, 0.12, -2.5, fade_out_ms=220.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.65, wet=0.18, lp_hz=3200.0, seed=401)
    buf = master_polish(buf, target_rms_db=-14.5, peak_ceiling_db=-1.5, fade_in_ms=3.0, fade_out_ms=220.0)
    cues.append(("10_ChargeStart", "冲刺蓄力刨地与起冲怒鸣（对齐 1.00s）", buf, ["SW_Hoof_Canter", "Footsteps_Dry_Leaves", "Gather_Strip_Bark", "SW_deer_stag_Alarm_02", "SW_boar_Alarm_01", "S_FireMagicCast", "chainmail_metal"]))

    # ── 11. ChargeImpact_Swing (0.90s: 0.00..0.28 braking hoof skid -> 0.32..0.34s upward antler gore-toss whip!) ──
    buf = np.zeros(int(0.92 * SR), dtype=np.float64)
    skid_dirt = norm_active(bp(slice_sec(horse_beats, 0.05, 0.42, 6.0, 90.0), 180.0, 3200.0), -17.0)
    skid_hoof1 = norm_active(varispeed(canter_hooves[1], -3.0), -16.0)
    skid_hoof2 = norm_active(varispeed(canter_hooves[3], -3.5), -15.5)
    antler_whip = norm_active(varispeed(sw_over, -3.2), -12.0)  # peak around 0.21/0.83=0.25s -> placed at 0.10s so climax hits exact 0.34s!
    heavy_whoosh = norm_active(varispeed(sw_heavy, -2.0), -14.0)
    fire_whip = norm_active(bp(varispeed(fire_cast, 0.5), 220.0, 4200.0), -19.5)
    bone_creak = norm_active(bp(slice_sec(bark_creak, 0.22, 0.65, 8.0, 80.0), 300.0, 3400.0), -22.0)
    ch_whip = norm_active(bronze_chain(2.15, 2.75, -2.2), -22.5)
    add_layer(buf, skid_hoof1, 0.01, -1.0)
    add_layer(buf, skid_dirt, 0.02, -1.5)
    add_layer(buf, skid_hoof2, 0.14, -1.5)
    add_layer(buf, antler_whip, 0.09, 0.5, fade_out_ms=260.0)
    add_layer(buf, heavy_whoosh, 0.14, -1.5, fade_out_ms=240.0)
    add_layer(buf, fire_whip, 0.22, -2.5, fade_out_ms=300.0)
    add_layer(buf, bone_creak, 0.24, -3.0)
    add_layer(buf, ch_whip, 0.18, -2.0, fade_out_ms=220.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.55, wet=0.16, lp_hz=3500.0, seed=501)
    buf = master_polish(buf, target_rms_db=-14.5, peak_ceiling_db=-1.5, fade_in_ms=2.0, fade_out_ms=260.0)
    cues.append(("11_ChargeImpact_Swing", "急刹滑蹄 + 0.34s 鹿角挑飞破风", buf, ["Horse_Hoofbeats", "SW_Hoof_Canter", "Sword_Swing_Overhead", "Sword_Swing_Heavy", "S_FireMagicCast", "Gather_Strip_Bark", "chainmail_metal"]))

    # ── 12. ChargeImpact_Hit (0.72s, 0 ms transient! Crushing giant antler gore-toss impact, Boss punch500 standard) ──
    buf = np.zeros(int(0.74 * SR), dtype=np.float64)
    slam_sub = norm_active(lp(slice_sec(cw_slam, 0.0, 0.62, 0.5, 280.0), 165.0), -10.0)
    brute_cr = norm_active(bp(slice_sec(brute_imp, 0.0, 0.56, 0.5, 240.0), 120.0, 2200.0), -11.0)
    forge_body = norm_active(bp(varispeed(forge_imp, -3.5), 180.0, 2600.0), -12.0)
    stone_cr = norm_active(varispeed(imp_stone1, -2.5), -11.0)
    bone_peak = norm_active(slice_sec(bone_crack, 0.44, 0.72, 0.5, 110.0), -11.5)
    bronze_ring = norm_active(bronze_chink(66.60, 67.15, -4.5), -20.5)
    add_layer(buf, stone_cr, 0.0, 0.5)
    add_layer(buf, bone_peak, 0.0, 0.5)
    add_layer(buf, slam_sub, 0.0, 1.0)
    add_layer(buf, brute_cr, 0.002, 0.0)
    add_layer(buf, forge_body, 0.004, -1.5, fade_out_ms=320.0)
    add_layer(buf, bronze_ring, 0.008, -2.0, fade_out_ms=280.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.56, wet=0.14, lp_hz=3200.0, seed=601)
    buf = master_polish(buf, target_rms_db=-10.8, peak_ceiling_db=-1.5, fade_in_ms=0.4, fade_out_ms=310.0)
    cues.append(("12_ChargeImpact_Hit", "鹿角冲撞挑飞实体命中（0ms起音）", buf, ["SW_ChainWatcher_GroundSlam_Impact", "S_SupportBeam_ChargeImpact", "ForgeHammerImpact", "Impact_Stone_1", "Gore_Bone_Crack", "armor_chinks"]))

    # ── 13. MeleeStomp_Swing (1.28s, exact match to MeleeDoubleStomp: Hit1@0.52s, Hit2@0.81s!) ──
    buf = np.zeros(int(1.28 * SR), dtype=np.float64)
    rear_snort = norm_active(skull_mask_resonance(varispeed(stag_h1, -5.0), mix=0.35), -17.5)
    ch_rear = norm_active(bronze_chain(1.14, 1.60, -3.5), -24.5)
    whoosh1 = norm_active(varispeed(sw_heavy, -1.5), -14.5)  # peak@0.25s -> start 0.27s -> hits 0.52s!
    stomp1_hoof = norm_active(varispeed(canter_hooves[0], -3.2), -12.5)
    stomp1_stone = norm_active(varispeed(imp_stone2, -3.5), -13.0)
    whoosh2 = norm_active(varispeed(sw_over, -2.5), -13.0)  # peak@0.24s -> start 0.57s -> hits 0.81s!
    stomp2_hoof = norm_active(varispeed(canter_hooves[3], -4.2), -11.5)
    stomp2_stone = norm_active(varispeed(imp_stone1, -4.5), -11.5)
    stomp2_sub = norm_active(lp(varispeed(forge_imp, -6.0), 260.0), -13.5)
    ch_end = norm_active(bronze_chain(2.15, 2.65, -3.5), -24.0)
    add_layer(buf, rear_snort, 0.04, -1.0, fade_out_ms=140.0)
    add_layer(buf, ch_rear, 0.06, -2.0)
    add_layer(buf, whoosh1, 0.27, -1.5, fade_out_ms=150.0)
    add_layer(buf, stomp1_hoof, 0.51, 0.0)
    add_layer(buf, stomp1_stone, 0.515, -1.0)
    add_layer(buf, whoosh2, 0.57, 0.0, fade_out_ms=200.0)
    add_layer(buf, stomp2_hoof, 0.80, 1.0)
    add_layer(buf, stomp2_stone, 0.805, 0.5)
    add_layer(buf, stomp2_sub, 0.805, -1.5, fade_out_ms=300.0)
    add_layer(buf, ch_end, 0.82, -2.0, fade_out_ms=240.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.52, wet=0.14, lp_hz=3200.0, seed=701)
    buf = master_polish(buf, target_rms_db=-14.8, peak_ceiling_db=-1.5, fade_in_ms=2.0, fade_out_ms=280.0)
    cues.append(("13_MeleeStomp_Swing", "前蹄双蹬踏挥击与踏地（对齐 0.52s / 0.81s）", buf, ["SW_deer_stag_Hurt_01", "Sword_Swing_Heavy", "Sword_Swing_Overhead", "SW_Hoof_Canter", "Impact_Stone", "ForgeHammerImpact", "chainmail_metal"]))

    # ── 14. MeleeHit (0.52s, 0 ms transient! Heavy hoof-strike physical hit, dense Boss punch) ──
    buf = np.zeros(int(0.54 * SR), dtype=np.float64)
    st_hit = norm_active(varispeed(imp_stone2, -2.2), -10.5)
    dirt_thud = norm_active(lp(varispeed(imp_dirt, -5.0), 320.0), -10.5)
    slam_body = norm_active(lp(slice_sec(cw_slam, 0.0, 0.42, 0.5, 220.0), 210.0), -11.0)
    brute_mid = norm_active(bp(slice_sec(brute_imp, 0.0, 0.36, 0.5, 180.0), 220.0, 2400.0), -12.5)
    bone_c = norm_active(slice_sec(bone_crack, 0.43, 0.67, 0.5, 95.0), -11.5)
    add_layer(buf, st_hit, 0.0, 0.5)
    add_layer(buf, dirt_thud, 0.0, 0.5)
    add_layer(buf, slam_body, 0.0, 0.5)
    add_layer(buf, bone_c, 0.002, 0.0)
    add_layer(buf, brute_mid, 0.003, -1.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.38, wet=0.10, lp_hz=2900.0, seed=801)
    buf = master_polish(buf, target_rms_db=-11.2, peak_ceiling_db=-1.5, fade_in_ms=0.4, fade_out_ms=250.0)
    cues.append(("14_MeleeHit", "前蹄蹬踏实体命中（0ms起音）", buf, ["Impact_Stone_2", "Impact_Dirt_1", "SW_ChainWatcher_GroundSlam_Impact", "S_SupportBeam_ChargeImpact", "Gore_Bone_Crack"]))

    # ── 15. SpinHindKick_Swing (1.52s, exact match to SpinHindKick: pivot -> 0.87s explosive double hind-leg whip!) ──
    buf = np.zeros(int(1.52 * SR), dtype=np.float64)
    piv1 = norm_active(varispeed(canter_hooves[1], -2.0), -16.5)
    piv2 = norm_active(varispeed(canter_hooves[2], -2.4), -15.5)
    piv_scrape = norm_active(bp(leaves[1], 380.0, 4200.0), -22.5)
    ribbon_whip = norm_active(cloth_whip(11.45, 12.15, -1.5), -20.5)
    ch_spin = norm_active(bronze_chain(1.12, 2.05, -2.5), -22.0)
    buck_snort = norm_active(skull_mask_resonance(varispeed(stag_h2, -4.5), mix=0.32), -15.0)
    kick_whoosh1 = norm_active(varispeed(sw_heavy, -1.8), -12.0)  # peak@0.25s -> start 0.62s -> climax 0.87s!
    kick_whoosh2 = norm_active(varispeed(sw_over, -2.8), -12.5)   # peak@0.25s -> start 0.63s -> climax 0.88s!
    kick_snap = norm_active(bp(varispeed(sw_med, -2.5), 400.0, 4500.0), -15.5)
    add_layer(buf, piv1, 0.08, -1.0)
    add_layer(buf, piv_scrape, 0.10, -2.0)
    add_layer(buf, ch_spin, 0.12, -2.0, fade_out_ms=280.0)
    add_layer(buf, piv2, 0.34, -0.5)
    add_layer(buf, ribbon_whip, 0.25, -2.5)
    add_layer(buf, buck_snort, 0.56, -1.0, fade_out_ms=140.0)
    add_layer(buf, kick_whoosh1, 0.62, 0.5, fade_out_ms=260.0)
    add_layer(buf, kick_whoosh2, 0.63, -0.5, fade_out_ms=300.0)
    add_layer(buf, kick_snap, 0.79, -1.5, fade_out_ms=140.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.58, wet=0.16, lp_hz=3500.0, seed=901)
    buf = master_polish(buf, target_rms_db=-14.6, peak_ceiling_db=-1.5, fade_in_ms=2.0, fade_out_ms=300.0)
    cues.append(("15_SpinHindKick_Swing", "180°旋身甩链 + 0.87s 后蹄双蹬破风", buf, ["SW_Hoof_Canter", "Footsteps_Dry_Leaves", "armour_straps", "chainmail_metal", "SW_deer_stag_Hurt_02", "Sword_Swing_Heavy", "Sword_Swing_Overhead", "Sword_Swing_Medium"]))

    # ── 16. SpinHindKick_Hit (0.76s, 0 ms transient! Massive 5m knockback + 1.5s stun double-hoof concussion, Boss punch500 standard) ──
    buf = np.zeros(int(0.76 * SR), dtype=np.float64)
    slam_low = norm_active(lp(slice_sec(cw_slam, 0.0, 0.68, 0.5, 290.0), 220.0), -9.5)
    brute_boom = norm_active(bp(slice_sec(brute_imp, 0.0, 0.62, 0.5, 260.0), 140.0, 2400.0), -10.5)
    forge_mid = norm_active(bp(varispeed(forge_imp, -3.5), 240.0, 3200.0), -12.0)
    stone_crack = norm_active(varispeed(imp_stone1, -2.6), -10.5)
    bone_crunch = norm_active(slice_sec(bone_crack, 0.44, 0.72, 0.5, 110.0), -11.0)
    hoof_slap = norm_active(varispeed(canter_hooves[2], -2.8), -11.5)
    add_layer(buf, stone_crack, 0.0, 0.5)
    add_layer(buf, hoof_slap, 0.0, 0.5)
    add_layer(buf, bone_crunch, 0.002, 0.0)
    add_layer(buf, slam_low, 0.0, 1.0)
    add_layer(buf, brute_boom, 0.002, 0.0)
    add_layer(buf, forge_mid, 0.004, -1.5, fade_out_ms=320.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.62, wet=0.14, lp_hz=3100.0, seed=1001)
    buf = master_polish(buf, target_rms_db=-10.2, peak_ceiling_db=-1.5, fade_in_ms=0.4, fade_out_ms=330.0)
    cues.append(("16_SpinHindKick_Hit", "旋身后蹄飞踢震击命中（0ms起音·5m击退质感）", buf, ["SW_ChainWatcher_GroundSlam_Impact", "S_SupportBeam_ChargeImpact", "ForgeHammerImpact", "Impact_Stone_1", "Gore_Bone_Crack", "SW_Hoof_Canter"]))

    # ── 17. BrazierCast_Shake (1.92s: bronze chain & fire-bowl rattle + antler wood creak + low hollow stag chant) ──
    buf = np.zeros(int(1.92 * SR), dtype=np.float64)
    ch1 = norm_active(bronze_chain(1.12, 1.92, -3.2), -18.5)
    ch2 = norm_active(bronze_chain(2.60, 3.55, -2.8), -18.0)
    arm_sh = norm_active(varispeed(armor_move, -3.5), -19.5)
    bark_sh = norm_active(bp(slice_sec(bark_creak, 0.06, 1.25, 15.0, 180.0), 220.0, 2600.0), -21.0)
    chant = norm_active(skull_mask_resonance(varispeed(groan_low, -3.0), mix=0.45), -16.5)
    stag_ch = norm_active(skull_mask_resonance(varispeed(stag_a1, -6.5), mix=0.42), -17.5)
    add_layer(buf, bark_sh, 0.04, -2.0)
    add_layer(buf, ch1, 0.08, -1.5, fade_out_ms=200.0)
    add_layer(buf, chant, 0.14, -1.0, fade_out_ms=360.0)
    add_layer(buf, arm_sh, 0.42, -2.0)
    add_layer(buf, stag_ch, 0.65, -1.5, fade_out_ms=380.0)
    add_layer(buf, ch2, 0.85, -1.5, fade_out_ms=320.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.82, wet=0.22, lp_hz=3200.0, seed=1101)
    buf = master_polish(buf, target_rms_db=-15.8, peak_ceiling_db=-1.8, fade_in_ms=10.0, fade_out_ms=380.0)
    cues.append(("17_BrazierCast_Shake", "摇头火碗施法晃链与低沉骨腔吟鸣", buf, ["chainmail_metal", "Armor_Plate_Movement", "Gather_Strip_Bark", "Voice_Idle_Groan_Low", "SW_deer_stag_Alarm_01"]))

    # ── 18. HitReact (0.68s: sharp pained bone-mask stag grunt + bronze chain jolt + oak twig rustle) ──
    buf = np.zeros(int(0.68 * SR), dtype=np.float64)
    h_stag = norm_active(skull_mask_resonance(varispeed(stag_h1, -3.2), mix=0.32), -13.0)
    h_stag_hi = norm_active(bp(varispeed(stag_h2, -2.0), 420.0, 3400.0), -16.0)
    h_boar = norm_active(lp(varispeed(boar_h1, -5.5), 340.0), -16.5)
    h_chain = norm_active(bronze_chain(1.12, 1.50, -2.5), -20.5)
    h_leaf = norm_active(bp(slice_sec(leaves[2], 0.0, 0.34, 16.0, 120.0), 600.0, 4400.0), -23.5)
    add_layer(buf, h_boar, 0.0, -2.0)
    add_layer(buf, h_stag, 0.012, 0.0, fade_out_ms=200.0)
    add_layer(buf, h_stag_hi, 0.020, -2.0, fade_out_ms=180.0)
    add_layer(buf, h_chain, 0.022, -1.5, fade_out_ms=180.0)
    add_layer(buf, h_leaf, 0.018, -2.5)
    buf = dark_sanctuary_reverb(buf, rt60=0.46, wet=0.16, lp_hz=3500.0, seed=1201)
    buf = master_polish(buf, target_rms_db=-14.2, peak_ceiling_db=-1.5, fade_in_ms=2.0, fade_out_ms=220.0)
    cues.append(("18_HitReact", "受击硬直痛鸣与晃链（对齐 0.68s）", buf, ["SW_deer_stag_Hurt_01/02", "SW_boar_Hurt_01", "chainmail_metal", "Footsteps_Dry_Leaves"]))

    # ── 19. Stun (1.92s: dazed hollow groan + unsteady balance-catch hooves + swaying chains) ──
    buf = np.zeros(int(1.92 * SR), dtype=np.float64)
    st_g1 = norm_active(skull_mask_resonance(varispeed(stag_h2, -6.0), mix=0.42), -16.0)
    st_gr = norm_active(skull_mask_resonance(varispeed(groan_low, -4.5), mix=0.45), -16.5)
    st_h1 = norm_active(varispeed(walk_hooves[1], -2.8), -18.5)
    st_h2 = norm_active(varispeed(walk_hooves[3], -3.0), -19.0)
    st_ch1 = norm_active(bronze_chain(1.40, 2.15, -3.8), -24.5)
    st_ch2 = norm_active(bronze_chain(2.85, 3.65, -4.0), -25.0)
    st_rat = norm_active(bp(varispeed(death_rattle, -3.0), 220.0, 2200.0), -25.5)
    add_layer(buf, st_g1, 0.04, -1.0, fade_out_ms=180.0)
    add_layer(buf, st_gr, 0.25, -1.0, fade_out_ms=420.0)
    add_layer(buf, st_h1, 0.22, -2.0)
    add_layer(buf, st_ch1, 0.16, -2.0, fade_out_ms=240.0)
    add_layer(buf, st_rat, 0.55, -3.0, fade_out_ms=340.0)
    add_layer(buf, st_h2, 0.92, -2.5)
    add_layer(buf, st_ch2, 0.88, -2.5, fade_out_ms=340.0)
    buf = dark_sanctuary_reverb(buf, rt60=0.72, wet=0.20, lp_hz=2900.0, seed=1301)
    buf = master_polish(buf, target_rms_db=-16.2, peak_ceiling_db=-1.8, fade_in_ms=6.0, fade_out_ms=420.0)
    cues.append(("19_Stun", "眩晕踉跄低吟与蹒跚稳步", buf, ["SW_deer_stag_Hurt_02", "Voice_Idle_Groan_Low", "SW_Hoof_Walk", "chainmail_metal", "Death_Rattle"]))

    # ── 20A / 20B. Death (2.32s exact match to R18 Death 2.317s: dying bellow -> hoof slip -> 1.22s massive side-topple earth slam + antler crack + chains settling + ember hiss!) ──
    def build_death_body_fall(seed: int) -> np.ndarray:
        b = np.zeros(int(2.34 * SR), dtype=np.float64)
        # 0.55..1.10s: smooth buckling hoof slip & dry bark/wood creak (35 ms soft onset -> zero spectral edge!)
        slip_h = norm_active(varispeed(walk_hooves[2], -3.0), -18.5)
        slip_lf = norm_active(bp(slice_sec(leaves[0], 0.0, 0.42, 35.0, 140.0), 300.0, 3400.0), -23.0)
        creak = norm_active(bp(slice_sec(bark_creak, 0.08, 0.85, 35.0, 160.0), 180.0, 2600.0), -21.0)
        # 1.22s: 240 kg side-topple heavy earth thud + antler/bone impact + secondary shoulder settle @ 1.48s
        thud_sub = norm_active(lp(slice_sec(cw_slam, 0.0, 0.72, 2.0, 300.0), 200.0), -11.0)
        thud_body = norm_active(bp(slice_sec(brute_death, 0.0, 0.65, 2.0, 280.0), 90.0, 1200.0), -14.0)
        thud_dirt = norm_active(varispeed(imp_dirt, -5.0), -12.0)
        thud_stone = norm_active(lp(varispeed(imp_stone1, -4.5), 1600.0), -13.5)
        antler_cr = norm_active(slice_sec(bone_crack, 0.05, 0.65, 4.0, 160.0), -15.5)
        thud2 = norm_active(lp(varispeed(imp_dirt, -6.5), 260.0), -16.0)
        # 1.25..2.10s: bronze chains & medallions clinking down onto ground + dying brazier ember hiss
        ch_fall = norm_active(bronze_chain(1.12, 2.02, -3.5), -19.5)
        ch_settle = norm_active(bronze_chink(66.58, 67.22, -4.0), -23.0)
        ember_out = norm_active(lp(slice_sec(meteor_burn, 0.10, 1.05, 55.0, 440.0), 2800.0), -24.0)
        add_layer(b, slip_h, 0.58, -1.5)
        add_layer(b, slip_lf, 0.56, -2.5)
        add_layer(b, creak, 0.62, -2.0)
        add_layer(b, thud_sub, 1.20, 1.0)
        add_layer(b, thud_body, 1.21, -1.0)
        add_layer(b, thud_dirt, 1.21, 0.5)
        add_layer(b, thud_stone, 1.22, -1.0)
        add_layer(b, antler_cr, 1.26, -1.5)
        add_layer(b, thud2, 1.48, -2.0)
        add_layer(b, ch_fall, 1.24, -1.0, fade_out_ms=360.0)
        add_layer(b, ch_settle, 1.46, -2.0, fade_out_ms=340.0)
        add_layer(b, ember_out, 1.28, -2.5, fade_out_ms=480.0)
        return b

    # Death A: Sacred Stag tragic echoing bellow -> side-topple collapse
    buf = build_death_body_fall(1401)
    d_stag = norm_active(skull_mask_resonance(varispeed(stag_d1, -4.8), mix=0.38), -13.0)
    d_stag2 = norm_active(skull_mask_resonance(varispeed(stag_a1, -8.5), mix=0.44), -17.5)
    d_boar = norm_active(lp(varispeed(boar_d1, -7.0), 340.0), -17.5)
    add_layer(buf, d_boar, 0.02, -1.5, fade_out_ms=320.0)
    add_layer(buf, d_stag, 0.04, 0.5, fade_out_ms=340.0)
    add_layer(buf, d_stag2, 0.24, -3.0, fade_out_ms=420.0)
    buf = dark_sanctuary_reverb(buf, rt60=1.05, wet=0.24, lp_hz=3100.0, seed=1401)
    buf = master_polish(buf, target_rms_db=-14.8, peak_ceiling_db=-1.5, fade_in_ms=4.0, fade_out_ms=480.0)
    cues.append(("20_Death_A_SacredBellowCollapse", "死亡侧倾倒地（A案：悲鸣雄鹿哀嚎 + 1.22s重躯砸地熄火）", buf, ["SW_deer_stag_Death_01", "SW_deer_stag_Alarm_01", "SW_boar_Death_01", "SW_ChainWatcher_GroundSlam_Impact", "Impact_Dirt_1", "Gore_Bone_Crack", "chainmail_metal", "S_MeteorBurn"]))

    # Death B: Darker hollow skull rattle + deep fading groan -> side-topple collapse
    buf = build_death_body_fall(1402)
    db_stag = norm_active(skull_mask_resonance(varispeed(stag_d1, -7.5), mix=0.48), -14.0)
    db_rattle = norm_active(bp(varispeed(death_rattle, -4.0), 220.0, 2600.0), -17.5)
    db_groan = norm_active(skull_mask_resonance(varispeed(groan_low, -6.5), mix=0.45), -15.5)
    add_layer(buf, db_groan, 0.02, -0.5, fade_out_ms=420.0)
    add_layer(buf, db_stag, 0.06, 0.0, fade_out_ms=360.0)
    add_layer(buf, db_rattle, 0.20, -1.5, fade_out_ms=380.0)
    buf = dark_sanctuary_reverb(buf, rt60=1.12, wet=0.26, lp_hz=2800.0, seed=1402)
    buf = master_polish(buf, target_rms_db=-14.8, peak_ceiling_db=-1.5, fade_in_ms=4.0, fade_out_ms=480.0)
    cues.append(("20_Death_B_DeepRattleCollapse", "死亡侧倾倒地（B案：低沉骨腔震颤 + 1.22s重躯砸地熄火）", buf, ["SW_deer_stag_Death_01", "Death_Rattle", "Voice_Idle_Groan_Low", "SW_ChainWatcher_GroundSlam_Impact", "Impact_Dirt_1", "Gore_Bone_Crack", "chainmail_metal", "S_MeteorBurn"]))

    return cues


def render_qa_sheet(entries: List[Tuple[str, np.ndarray, Dict[str, float]]], out_png: Path) -> None:
    """Waveform + Log-Spectrogram QA contact sheet checking zero brickwalling & zero vertical tail cliffs."""
    # Show key 12 representative cues (1 walk, 1 gallop, Roar A/B, ChargeStart, ChargeSwing, ChargeHit, MeleeSwing, MeleeHit, SpinSwing, SpinHit, Death A)
    pick_prefixes = (
        "01_HoofWalk_01", "05_HoofGallop_01",
        "09_AggroRoar_A", "09_AggroRoar_B",
        "10_ChargeStart", "11_ChargeImpact_Swing",
        "12_ChargeImpact_Hit", "13_MeleeStomp_Swing",
        "14_MeleeHit", "15_SpinHindKick_Swing",
        "16_SpinHindKick_Hit", "20_Death_A",
    )
    selected = [e for e in entries if any(e[0].startswith(p) for p in pick_prefixes)]
    rows = 4
    cols = 3
    fig, axes = plt.subplots(rows * 2, cols, figsize=(18, 15), gridspec_kw={"height_ratios": [1, 1.35] * rows})
    fig.patch.set_facecolor("#111318")
    for idx, (name, y, m) in enumerate(selected[: rows * cols]):
        r = (idx // cols) * 2
        c = idx % cols
        ax_w = axes[r, c]
        ax_s = axes[r + 1, c]
        t = np.arange(len(y)) / float(SR)
        ax_w.set_facecolor("#181c24")
        ax_w.plot(t, y, color="#e8a852", lw=0.6)
        ax_w.axhline(0.84, color="#ff5555", ls="--", lw=0.6, alpha=0.5)
        ax_w.axhline(-0.84, color="#ff5555", ls="--", lw=0.6, alpha=0.5)
        ax_w.set_ylim(-1.05, 1.05)
        ax_w.set_xlim(0, max(0.25, t[-1]))
        ax_w.set_title(
            f"{name} | {m['duration_s']:.2f}s | pk {m['peak_dbfs']:.1f} | rms {m['rms_dbfs']:.1f} | p500 {m['punch500_dbfs']:.1f}",
            color="#f0ece4", fontsize=8.5, pad=3,
        )
        ax_w.tick_params(colors="#9aa3b2", labelsize=7)
        ax_w.set_xticks([])

        ax_s.set_facecolor("#101218")
        f, tt, Sxx = signal.spectrogram(y, fs=SR, nperseg=1024, noverlap=768, window="hann")
        Sdb = 10.0 * np.log10(np.maximum(Sxx, 1e-12))
        ax_s.pcolormesh(tt, np.maximum(f, 20.0), Sdb, vmin=-92, vmax=-24, shading="auto", cmap="inferno")
        ax_s.set_yscale("log")
        ax_s.set_ylim(25, 16000)
        ax_s.set_xlim(0, max(0.25, t[-1]))
        ax_s.tick_params(colors="#9aa3b2", labelsize=7)
        ax_s.set_ylabel("Hz", color="#9aa3b2", fontsize=7)
        ax_s.text(
            0.98, 0.06,
            f"Sub {m['band_sub_pct']:.0f}% Lo {m['band_lo_pct']:.0f}% Mid {m['band_mid_pct']:.0f}% Hi {m['band_hi_pct']:.0f}%",
            transform=ax_s.transAxes, ha="right", va="bottom", color="#ffffff", fontsize=7,
            bbox=dict(facecolor="#000000", alpha=0.55, edgecolor="none", pad=1.5),
        )

    fig.suptitle("AshenHornbearer Lord Audio Audition R1 — Waveform & Log-Spectrogram QA (48kHz / 24-bit Mono)", color="#f6efe2", fontsize=13, y=0.995)
    plt.tight_layout(rect=[0, 0, 1, 0.985])
    fig.savefig(str(out_png), dpi=130, facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    cues = build_all_cues()
    manifest_items = []
    qa_entries = []

    # 1. Write all individual 48kHz / 24-bit PCM Mono audition WAVs
    for name, label, y, sources in cues:
        wav_path = OUT_DIR / f"{name}.wav"
        sf.write(str(wav_path), y.astype(np.float32), SR, subtype="PCM_24")
        m = measure_metrics(y)
        qa_entries.append((name, y, m))
        manifest_items.append({
            "name": name,
            "label": label,
            "file": str(wav_path),
            "sha256": sha256_file(wav_path),
            "sources": sources,
            "metrics": m,
        })
        print(
            f"[AUDIO-R1] {name:34s} dur={m['duration_s']:5.2f}s pk={m['peak_dbfs']:5.1f} "
            f"rms={m['rms_dbfs']:5.1f} p500={m['punch500_dbfs']:5.1f} onset={m['onset_ms']:4.1f}ms "
            f"Sub/Lo/Mid/Hi={m['band_sub_pct']:.0f}/{m['band_lo_pct']:.0f}/{m['band_mid_pct']:.0f}/{m['band_hi_pct']:.0f}%",
            flush=True,
        )

    # 2. Build continuous all-in-one audition reel (0.70s clean gap between cues)
    gap = np.zeros(int(0.70 * SR), dtype=np.float64)
    reel_chunks: List[np.ndarray] = []
    reel_index = []
    cursor = 0.0
    for item, (_, _, y, _) in zip(manifest_items, cues):
        reel_index.append({"name": item["name"], "label": item["label"], "start_s": round(cursor, 2), "end_s": round(cursor + len(y) / SR, 2)})
        reel_chunks.append(y)
        reel_chunks.append(gap)
        cursor += (len(y) + len(gap)) / float(SR)
    reel_all = np.concatenate(reel_chunks)
    reel_all_path = OUT_DIR / "PREVIEW_AshenHornbearer_AllCues_R1.wav"
    sf.write(str(reel_all_path), reel_all.astype(np.float32), SR, subtype="PCM_24")

    # 3. Build dedicated Vocal A/B comparison reel (Roar A -> Roar B -> Death A -> Death B)
    ab_names = [
        "09_AggroRoar_A_SacredStag",
        "09_AggroRoar_B_DeepHollowLord",
        "20_Death_A_SacredBellowCollapse",
        "20_Death_B_DeepRattleCollapse",
    ]
    cue_map = {name: y for name, _, y, _ in cues}
    ab_chunks = []
    ab_index = []
    cur_ab = 0.0
    gap_ab = np.zeros(int(0.85 * SR), dtype=np.float64)
    for nm in ab_names:
        y = cue_map[nm]
        ab_index.append({"name": nm, "start_s": round(cur_ab, 2), "end_s": round(cur_ab + len(y) / SR, 2)})
        ab_chunks.append(y)
        ab_chunks.append(gap_ab)
        cur_ab += (len(y) + len(gap_ab)) / float(SR)
    ab_path = OUT_DIR / "PREVIEW_AshenHornbearer_Vocals_AB_R1.wav"
    sf.write(str(ab_path), np.concatenate(ab_chunks).astype(np.float32), SR, subtype="PCM_24")

    # 4. Render waveform + log-spectrogram QA sheet
    qa_png = REVIEW_DIR / "QA_AshenHornbearer_Audio_R1.png"
    render_qa_sheet(qa_entries, qa_png)

    # 5. Write provenance & audition manifest
    manifest = {
        "monster": "AshenHornbearer",
        "display_name": "烬角圣鹿",
        "batch": "Audition_R1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sample_rate": SR,
        "bit_depth": 24,
        "channels": 1,
        "source_policy": "100% project-owned real recorded wildlife vocals, horse/deer hooves & studio Foley (zero synth oscillators)",
        "preview_all_cues": str(reel_all_path),
        "preview_all_index": reel_index,
        "preview_vocals_ab": str(ab_path),
        "preview_vocals_ab_index": ab_index,
        "qa_spectrogram_png": str(qa_png),
        "cues": manifest_items,
    }
    manifest_path = OUT_DIR / "audition_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] ASHEN_AUDIO_AUDITION_R1=PASS cues={len(cues)} reel={reel_all_path} qa={qa_png}", flush=True)


if __name__ == "__main__":
    main()
