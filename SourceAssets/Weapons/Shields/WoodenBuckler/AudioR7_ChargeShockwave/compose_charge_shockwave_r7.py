#!/usr/bin/env python3
"""
Wooden Buckler Audio R7 — Charge-End Earthshatter Shockwave Redesign
Addresses in-game feedback ("冲撞结束的冲击波声音感觉还应该优化调整"):
  - Eliminates the 260ms reversed-inhale delay & 550ms late peak from S_Shield_Shockwave_01
  - Locks 0ms instant transient + 0.02-0.25s peak expansion directly to EmitShieldChargeEarthshatter (0.24-0.30s dome)
  - Clean 0.72-0.86s total duration (zero 1.26s trailing wind roar)
  - 100% project-owned / CC0 organic Foley & physical stems (ZERO synthetic sine tones, >4kHz strictly tamed)
"""

import json
import subprocess
import wave
from pathlib import Path
import numpy as np
from scipy.signal import butter as sp_butter, filtfilt, iirpeak, sosfilt

SR = 48000
FFMPEG = r"C:\Users\allan\AppData\Local\Programs\Python\Python311\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
SRC_ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets")
OUT_ROOT = SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR7_ChargeShockwave"
AUD_ROOT = OUT_ROOT / "Audition"

STEMS = {
    "old_shock":    SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioV2_Final\FinalMasters\S_Shield_Shockwave_01.wav",
    "wall_stop":    SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioV2_Final\FinalMasters\S_Shield_WallBossStop_01.wav",
    "charge_brake": SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioV2_Final\FinalMasters\S_Shield_ChargeBrake_02.wav",
    "hammer_g":     SRC_ROOT / r"SteelWarhammer20261014\GroundImpactAudioV1\S_Warhammer_GroundImpact.wav",
    "hammer_u":     SRC_ROOT / r"SteelWarhammer20261014\UppercutAudioV1\S_Warhammer_Uppercut.wav",
    "door":         SRC_ROOT / r"DoorPush20261002\UserAudio20261002\S_DoorPushImpact.wav",
    "m66_slam":     SRC_ROOT / r"IncineratorBossM66\NetworkAudioV19\Audio\S_M66_SlamImpact_V19.wav",
    "heque_jump2":  SRC_ROOT / r"HeQueBoss20261014\JumpSlamV02\Audio\S_HeQue_JumpImpactV02.wav",
    "heque_press":  SRC_ROOT / r"HeQueBoss20261014\RiftPressureV02\Audio\S_HeQue_PressureImpactV02.wav",
    "sub_boom3":    SRC_ROOT / r"HeartPiercingArrowAudioCandidates20261026\ColabImpactV2_20261126\P3_ShockwaveSubBoom\Candidates\P3_ShockwaveSubBoom_03_s9303.wav",
    "air_tear":     SRC_ROOT / r"HeartPiercingArrowAudioCandidates20261026\ColabImpactV2_20261126\P2_SupersonicAirTear\Candidates\P2_SupersonicAirTear_01_s9201.wav",
    "m08_air":      SRC_ROOT / r"Monsters\LurkerM08\AirCannonV06_20261004\S_M08_AirRelease.wav",
    "air_02":       SRC_ROOT / r"TwoHandInspectAudio20261107\S_TwoHandInspect_Air_02.wav",
    "debris_01":    SRC_ROOT / r"HillsVillageHighWall20261120\SiegeAudioColab20261126\B4_TrebImpactDebris\Candidates\B4_TrebImpactDebris_01_s7401.wav",
    "stone_0":      SRC_ROOT / r"SurfaceImpacts20260914\Impact_Stone_0.wav",
    "dirt_0":       SRC_ROOT / r"SurfaceImpacts20260914\Impact_Dirt_0.wav",
    "heavy_snap":   SRC_ROOT / r"HeartPiercingArrowAudioCandidates20261026\StrongV2\Singles\E_HeavySnap.wav",
    "gate_wood":    SRC_ROOT / r"VillageGateAudio\gate.wav",
}

_CACHE = {}


def load_stem(key: str) -> np.ndarray:
    if key in _CACHE:
        return _CACHE[key].copy()
    p = STEMS[key]
    raw = subprocess.check_output(
        [FFMPEG, "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
        stderr=subprocess.DEVNULL,
    )
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    arr /= (np.max(np.abs(arr)) + 1e-9)
    _CACHE[key] = arr
    return arr.copy()


def trim_onset(x: np.ndarray, thresh_db: float = -22.0, pre_ms: float = 2.0) -> np.ndarray:
    win = int(0.004 * SR)
    env = np.sqrt(np.convolve(x ** 2, np.ones(win) / win, mode="same") + 1e-12)
    pk = np.max(env)
    idx = np.where(env >= pk * (10 ** (thresh_db / 20.0)))[0]
    if len(idx) == 0:
        return x
    start = max(0, int(idx[0]) - int(pre_ms * SR / 1000.0))
    return x[start:]


def pitch_speed(x: np.ndarray, ratio: float) -> np.ndarray:
    if abs(ratio - 1.0) < 1e-4:
        return x.copy()
    n_out = max(16, int(round(len(x) / ratio)))
    pos = np.linspace(0, len(x) - 1, n_out, dtype=np.float64)
    return np.interp(pos, np.arange(len(x), dtype=np.float64), x).astype(np.float32)


def lp(x: np.ndarray, fc: float, order: int = 3) -> np.ndarray:
    fc = min(fc, SR * 0.45)
    sos = sp_butter(order, fc / (SR * 0.5), btype="low", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def hp(x: np.ndarray, fc: float, order: int = 2) -> np.ndarray:
    fc = max(18.0, min(fc, SR * 0.45))
    sos = sp_butter(order, fc / (SR * 0.5), btype="high", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def bp(x: np.ndarray, f0: float, f1: float, order: int = 3) -> np.ndarray:
    f0 = max(20.0, f0)
    f1 = min(f1, SR * 0.45)
    sos = sp_butter(order, [f0 / (SR * 0.5), f1 / (SR * 0.5)], btype="band", output="sos")
    return sosfilt(sos, x).astype(np.float32)


def peak_eq(x: np.ndarray, f0: float, q: float, gain_db: float) -> np.ndarray:
    b, a = iirpeak(f0 / (SR * 0.5), q)
    res = filtfilt(b, a, x).astype(np.float32)
    g = 10 ** (gain_db / 20.0) - 1.0
    return (x + g * res).astype(np.float32)


def norm_peak(x: np.ndarray, target: float = 1.0) -> np.ndarray:
    return (x * (target / (float(np.max(np.abs(x))) + 1e-9))).astype(np.float32)


def fade(x: np.ndarray, in_ms: float = 2.0, out_ms: float = 40.0) -> np.ndarray:
    y = x.copy()
    ni = min(int(in_ms * SR / 1000.0), len(y) // 3)
    no = min(int(out_ms * SR / 1000.0), len(y) // 2)
    if ni > 1:
        y[:ni] *= np.linspace(0.0, 1.0, ni, dtype=np.float32)
    if no > 1:
        y[-no:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, no)))).astype(np.float32)
    return y


def slice_fit(x: np.ndarray, dur_s: float, offset_s: float = 0.0, fade_in_ms: float = 2.0, fade_out_ms: float = 40.0) -> np.ndarray:
    s0 = int(offset_s * SR)
    n = int(dur_s * SR)
    seg = x[s0:s0 + n].copy()
    if len(seg) < n:
        seg = np.pad(seg, (0, n - len(seg)))
    return fade(seg, fade_in_ms, fade_out_ms)


def apply_env(x: np.ndarray, points) -> np.ndarray:
    env = np.interp(np.linspace(0.0, 1.0, len(x)), np.linspace(0.0, 1.0, len(points)), points).astype(np.float32)
    return (x * env).astype(np.float32)


def place(buf: np.ndarray, layer: np.ndarray, start_s: float, gain: float = 1.0):
    i0 = int(round(start_s * SR))
    if i0 < 0:
        layer = layer[-i0:]
        i0 = 0
    end = min(len(buf), i0 + len(layer))
    if end > i0:
        buf[i0:end] += layer[:end - i0] * gain


def organic_air_wave(dur_s: float, f_curve, env_curve, q: float = 1.7, seed: int = 701) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur_s * SR)
    w = rng.standard_normal(n).astype(np.float32)
    pink = lp(w, 2200, order=1) * 0.65 + lp(w, 520, order=1) * 0.60 + lp(w, 150, order=1) * 0.50
    t_norm = np.linspace(0.0, 1.0, n)
    fc_t = np.interp(t_norm, np.linspace(0, 1, len(f_curve)), f_curve)
    env_t = np.interp(t_norm, np.linspace(0, 1, len(env_curve)), env_curve).astype(np.float32)
    anchors = np.geomspace(max(65.0, float(np.min(f_curve)) * 0.8), min(3200.0, float(np.max(f_curve)) * 1.2), 7)
    out = np.zeros(n, dtype=np.float32)
    log_fc = np.log(fc_t)
    log_a = np.log(anchors)
    sigma = (log_a[-1] - log_a[0]) / 3.8
    for fc_a in anchors:
        f_lo = max(32.0, fc_a / (1.0 + 0.85 / (q * 0.5)))
        f_hi = min(SR * 0.44, fc_a * (1.0 + 0.85 / (q * 0.5)))
        band = bp(pink, f_lo, f_hi, order=2)
        band /= (np.sqrt(np.mean(band ** 2)) + 1e-9)
        wt = np.exp(-0.5 * ((log_fc - np.log(fc_a)) / sigma) ** 2).astype(np.float32)
        out += band * wt
    out *= env_t
    return fade(norm_peak(out, 1.0), 4.0, 60.0)


def finish_master(x: np.ndarray, lp_ceil: float = 4200.0, hp_floor: float = 28.0,
                  drive: float = 1.42, target_db: float = -1.3, out_fade_ms: float = 75.0) -> np.ndarray:
    y = hp(x, hp_floor, order=2)
    y = lp(y, lp_ceil, order=2)
    y = norm_peak(y, 1.0)
    y = (np.tanh(y * drive) / np.tanh(drive)).astype(np.float32)
    y = fade(y, 1.5, out_fade_ms)
    y = norm_peak(y, 10 ** (target_db / 20.0))
    return y.astype(np.float32)


def write_wav_24bit(path: Path, x: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(x, -0.999, 0.999)
    ints = np.round(clipped * 8388607.0).astype(np.int32)
    b = ints.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(SR)
        wf.writeframes(b)


def analyze(x: np.ndarray) -> dict:
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    tot = float(np.sum(spec)) + 1e-12
    sub = float(np.sum(spec[(f >= 20) & (f < 120)])) / tot * 100.0
    low = float(np.sum(spec[(f >= 120) & (f < 400)])) / tot * 100.0
    mid = float(np.sum(spec[(f >= 400) & (f < 1500)])) / tot * 100.0
    hi  = float(np.sum(spec[(f >= 1500) & (f < 4000)])) / tot * 100.0
    air = float(np.sum(spec[f >= 4000])) / tot * 100.0
    cent = float(np.sum(f * np.sqrt(spec)) / (np.sum(np.sqrt(spec)) + 1e-9))
    rms = 20.0 * np.log10(float(np.sqrt(np.mean(x ** 2))) + 1e-9)
    # 50ms profile peak window
    step = int(0.05 * SR)
    rms_win = []
    for i in range(0, len(x), step):
        seg = x[i:i + step]
        if len(seg) < 10:
            break
        rms_win.append((round(i / SR, 2), round(20.0 * np.log10(float(np.sqrt(np.mean(seg ** 2))) + 1e-9), 1)))
    pk_win = max(rms_win, key=lambda kv: kv[1])
    return {
        "dur": round(len(x) / SR, 3),
        "cent_hz": int(round(cent)),
        "rms_db": round(rms, 1),
        "peak_win_s": pk_win[0],
        "peak_win_db": pk_win[1],
        "sub": round(sub, 1),
        "low": round(low, 1),
        "mid": round(mid, 1),
        "hi": round(hi, 1),
        "gt4k": round(air, 1),
        "env_50ms": rms_win,
    }


def build_candidates():
    old_shock   = load_stem("old_shock")
    ham_g       = trim_onset(load_stem("hammer_g"), -24, 2)
    ham_u       = trim_onset(load_stem("hammer_u"), -26, 3)
    door        = trim_onset(load_stem("door"), -24, 2)
    m66         = trim_onset(load_stem("m66_slam"), -24, 2)
    heque_j     = trim_onset(load_stem("heque_jump2"), -24, 2)
    heque_p     = trim_onset(load_stem("heque_press"), -24, 2)
    sub_b       = trim_onset(load_stem("sub_boom3"), -22, 2)
    air_tear    = trim_onset(load_stem("air_tear"), -26, 3)
    m08_air     = trim_onset(load_stem("m08_air"), -24, 2)
    air2        = trim_onset(load_stem("air_02"), -26, 3)
    debris      = trim_onset(load_stem("debris_01"), -24, 2)
    stone0      = trim_onset(load_stem("stone_0"), -24, 1)
    dirt0       = trim_onset(load_stem("dirt_0"), -24, 1)
    snap        = trim_onset(load_stem("heavy_snap"), -24, 1.5)
    gate        = trim_onset(load_stem("gate_wood"), -24, 3)

    out = []

    # -----------------------------------------------------------------------
    # V1: InstantRef03Trim (零延迟精简冲击波 — 延续原 Shockwave 基因但 0ms 瞬爆、收尾利落)
    # -----------------------------------------------------------------------
    dur = 0.72
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(ham_g, 3200), 0.42, 0.0, 1.5, 95), 0.000, 0.94)
    place(buf, slice_fit(bp(door, 150, 3200), 0.22, 0.0, 1.0, 48), 0.000, 0.76)
    place(buf, slice_fit(bp(snap, 240, 3000), 0.10, 0.0, 1.0, 22), 0.001, 0.36)
    # Trimmed explosion core of S_Shield_Shockwave_01 starting cleanly at peak surge (t=0.31s -> 0.008s), smooth decay
    core_wave = apply_env(
        slice_fit(lp(pitch_speed(old_shock, 1.12), 3600), 0.68, 0.31, 8, 130),
        [0.82, 1.00, 0.90, 0.72, 0.50, 0.30, 0.14, 0.0],
    )
    place(buf, core_wave, 0.008, 0.96)
    place(buf, organic_air_wave(0.56, [920, 680, 440, 260, 150, 95],
                                [0.55, 1.0, 0.78, 0.46, 0.22, 0.0], q=1.7, seed=711), 0.008, 0.48)
    buf = peak_eq(buf, 118.0, 1.5, 2.0)
    buf = peak_eq(buf, 420.0, 1.8, 2.2)
    out.append(("R7_ChargeShockwave_V1_InstantRef03Trim",
                finish_master(buf, lp_ceil=3900, drive=1.40, out_fade_ms=80),
                ["S_Warhammer_GroundImpact", "S_DoorPushImpact", "E_HeavySnap", "S_Shield_Shockwave_01(trimmed_no_inhale)"]))

    # -----------------------------------------------------------------------
    # V2: HeavyGroundQuake (沉闷重型撼地波 — 厚重低频顿地 + 实心低中频地鸣震荡，绝不刺耳)
    # -----------------------------------------------------------------------
    dur = 0.74
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, apply_env(slice_fit(lp(m66, 1200), 0.70, 0.0, 1.5, 130),
                         [0.95, 1.0, 0.84, 0.64, 0.42, 0.22, 0.08, 0.0]), 0.000, 0.82)
    place(buf, apply_env(slice_fit(lp(pitch_speed(heque_j, 1.06), 1800), 0.66, 0.0, 2.0, 130),
                         [0.88, 1.0, 0.88, 0.64, 0.38, 0.18, 0.0]), 0.002, 0.96)
    place(buf, slice_fit(hp(lp(ham_g, 2600), 75), 0.36, 0.0, 1.0, 80), 0.000, 0.84)
    place(buf, slice_fit(bp(door, 160, 2400), 0.20, 0.0, 1.0, 45), 0.000, 0.68)
    place(buf, apply_env(slice_fit(lp(pitch_speed(gate, 0.76), 950), 0.64, 0.02, 16, 135),
                         [0.35, 0.95, 1.0, 0.74, 0.45, 0.20, 0.0]), 0.020, 0.62)
    place(buf, organic_air_wave(0.60, [560, 400, 260, 160, 100],
                                [0.40, 1.0, 0.76, 0.44, 0.16, 0.0], q=1.5, seed=712), 0.012, 0.38)
    buf = peak_eq(buf, 96.0, 1.4, 1.8)
    buf = peak_eq(buf, 280.0, 1.6, 2.8)
    buf = peak_eq(buf, 620.0, 2.0, 2.2)
    out.append(("R7_ChargeShockwave_V2_HeavyGroundQuake",
                finish_master(buf, lp_ceil=2900, drive=1.44, out_fade_ms=85),
                ["S_M66_SlamImpact_V19", "S_HeQue_JumpImpactV02", "S_Warhammer_GroundImpact", "S_DoorPushImpact", "gate"]))

    # -----------------------------------------------------------------------
    # V3: AirShockBurst (高压气环瞬爆 — 0ms 夯地起爆 + 360° 压缩空气环轰然炸开，辨识度拉满)
    # -----------------------------------------------------------------------
    dur = 0.70
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(door, 3200), 0.26, 0.0, 1.0, 55), 0.000, 0.88)
    place(buf, apply_env(slice_fit(lp(sub_b, 480), 0.64, 0.0, 2.0, 130),
                         [0.95, 1.0, 0.82, 0.58, 0.34, 0.14, 0.0]), 0.000, 0.86)
    place(buf, slice_fit(hp(lp(ham_g, 2800), 70), 0.32, 0.0, 1.5, 70), 0.002, 0.74)
    place(buf, apply_env(slice_fit(bp(pitch_speed(heque_p, 0.80), 180, 2600), 0.44, 0.0, 3.0, 95),
                         [0.75, 1.0, 0.86, 0.52, 0.20, 0.0]), 0.006, 0.86)
    place(buf, apply_env(slice_fit(lp(pitch_speed(m08_air, 0.84), 2400), 0.58, 0.0, 4.0, 120),
                         [0.65, 1.0, 0.86, 0.58, 0.28, 0.08, 0.0]), 0.010, 0.68)
    place(buf, apply_env(slice_fit(bp(pitch_speed(air_tear, 0.78), 220, 2800), 0.58, 0.02, 14, 130),
                         [0.45, 1.0, 0.88, 0.58, 0.28, 0.0]), 0.016, 0.46)
    place(buf, organic_air_wave(0.60, [1020, 740, 460, 250, 140, 90],
                                [0.50, 1.0, 0.82, 0.50, 0.22, 0.0], q=1.6, seed=713), 0.012, 0.48)
    buf = peak_eq(buf, 115.0, 1.5, 1.8)
    buf = peak_eq(buf, 480.0, 1.8, 2.6)
    out.append(("R7_ChargeShockwave_V3_AirShockBurst",
                finish_master(buf, lp_ceil=3800, drive=1.40, out_fade_ms=80),
                ["S_DoorPushImpact", "P3_ShockwaveSubBoom_03", "S_Warhammer_GroundImpact", "S_HeQue_PressureImpactV02", "S_M08_AirRelease", "P2_SupersonicAirTear_01"]))

    # -----------------------------------------------------------------------
    # V4: GravelCrackWave (顿地裂石尘浪 — 重盾砸地 + 360° 气浪横推 + 贴合碎石飞溅尘土尾韵)
    # -----------------------------------------------------------------------
    dur = 0.74
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, apply_env(slice_fit(lp(m66, 1400), 0.66, 0.0, 1.5, 130),
                         [0.95, 1.0, 0.80, 0.56, 0.34, 0.14, 0.0]), 0.000, 0.72)
    place(buf, slice_fit(hp(lp(ham_g, 3000), 75), 0.38, 0.0, 1.5, 80), 0.000, 0.88)
    place(buf, slice_fit(bp(door, 160, 2800), 0.22, 0.0, 1.0, 48), 0.000, 0.74)
    place(buf, apply_env(slice_fit(bp(pitch_speed(heque_p, 0.76), 170, 2400), 0.46, 0.0, 3.0, 100),
                         [0.70, 1.0, 0.84, 0.48, 0.18, 0.0]), 0.008, 0.80)
    place(buf, apply_env(slice_fit(hp(lp(pitch_speed(ham_u, 1.04), 1600), 85), 0.64, 0.08, 14, 140),
                         [0.55, 1.0, 0.84, 0.56, 0.30, 0.12, 0.0]), 0.012, 0.68)
    place(buf, organic_air_wave(0.60, [820, 560, 340, 190, 110],
                                [0.45, 1.0, 0.76, 0.44, 0.16, 0.0], q=1.6, seed=714), 0.012, 0.46)
    # Warm tactile stone/earth crack & dust scatter (LP <2.8kHz, zero harsh fizz)
    place(buf, slice_fit(bp(pitch_speed(stone0, 0.72), 260, 2800), 0.16, 0.0, 1.5, 45), 0.004, 0.48)
    place(buf, slice_fit(bp(pitch_speed(dirt0, 0.76), 240, 2600), 0.14, 0.0, 2.0, 40), 0.020, 0.36)
    place(buf, apply_env(slice_fit(bp(pitch_speed(debris, 0.82), 220, 2500), 0.58, 0.12, 20, 130),
                         [0.30, 0.92, 1.0, 0.70, 0.38, 0.14, 0.0]), 0.035, 0.42)
    buf = peak_eq(buf, 105.0, 1.5, 1.6)
    buf = peak_eq(buf, 340.0, 1.7, 2.6)
    buf = peak_eq(buf, 780.0, 2.1, 2.0)
    out.append(("R7_ChargeShockwave_V4_GravelCrackWave",
                finish_master(buf, lp_ceil=3500, drive=1.42, out_fade_ms=85),
                ["S_M66_SlamImpact_V19", "S_Warhammer_GroundImpact", "S_DoorPushImpact", "S_HeQue_PressureImpactV02",
                 "S_Warhammer_Uppercut", "Impact_Stone_0", "Impact_Dirt_0", "B4_TrebImpactDebris_01"]))

    return out


def main():
    AUD_ROOT.mkdir(parents=True, exist_ok=True)
    for old in AUD_ROOT.glob("*.wav"):
        old.unlink()

    cands = build_candidates()
    prov = {
        "pipeline": "AudioR7_ChargeShockwave",
        "format": "48kHz 24-bit PCM Mono",
        "entries": [],
    }
    for name, wav_data, sources in cands:
        p = AUD_ROOT / f"{name}.wav"
        write_wav_24bit(p, wav_data)
        m = analyze(wav_data)
        print(f"\n=== {name} ({m['dur']:.2f}s, c={m['cent_hz']}Hz, pkWin@{m['peak_win_s']:.2f}s {m['peak_win_db']}dB, rms={m['rms_db']}dB | s={m['sub']} l={m['low']} m={m['mid']} h={m['hi']} >4k={m['gt4k']}) ===")
        for t, r in m["env_50ms"]:
            bar = "#" * max(0, int((r + 45) / 2))
            print(f"  t={t:4.2f}s | rms={r:5.1f}dB | {bar}")
        prov["entries"].append({"name": name, "file": str(p), "sources": sources, "metrics": {k: v for k, v in m.items() if k != "env_50ms"}})

    with open(OUT_ROOT / "provenance.json", "w", encoding="utf-8") as f:
        json.dump(prov, f, indent=2, ensure_ascii=False)
    print(f"\nWrote {len(cands)} candidates to {AUD_ROOT}")


if __name__ == "__main__":
    main()
