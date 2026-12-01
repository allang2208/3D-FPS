#!/usr/bin/env python3
"""
Wooden Buckler Audio R5 (V2 Organic Foley Overhaul) — Reference-Driven Secondary Development

Strictly follows measured acoustic blueprints from Vindictus Fiona references (Ref01-Ref04)
using 100% project-owned clean CC0 / studio Foley recordings + precision multiband sculpting
(ZERO audible sine oscillators, ZERO raw Vindictus samples):
  - 01_ChargeImpact (Blueprint Ref01): Seamless heavy wood/torso ram -> rolling knockback pressure surge
  - 02_ParryTrigger (Blueprint Ref02): Single cohesive ultra-muffled heavy shield/gear stance lock (<1% >4kHz)
  - 03_Shockwave    (Blueprint Ref03): Wide 3-act organic pressure-wave shockwave (Gale/Earthshatter/Aftershock/Counter)
  - 04_ShieldBash   (Blueprint Ref04): Crisp 2-stage solid oak+iron-rim front-edge crack -> delayed heavy body thump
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
OUT_ROOT = SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR5_RefDev"
AUD_ROOT = OUT_ROOT / "Audition"

STEM_PATHS = {
    "door_impact":   SRC_ROOT / r"DoorPush20261002\UserAudio20261002\S_DoorPushImpact.wav",
    "hammer_ground": SRC_ROOT / r"SteelWarhammer20261014\GroundImpactAudioV1\S_Warhammer_GroundImpact.wav",
    "hammer_swing":  SRC_ROOT / r"SteelWarhammer20261014\NormalSwingAudioV1\S_Warhammer_NormalSwing.wav",
    "hammer_upper":  SRC_ROOT / r"SteelWarhammer20261014\UppercutAudioV1\S_Warhammer_Uppercut.wav",
    "barrel_thud":   SRC_ROOT / r"HillsTavernAudio20261129\CC0_Scout\05d_BarrelWood\Wav48k\fs_364704_alegemaate.wav",
    "mug_wood":      SRC_ROOT / r"HillsTavernAudio20261129\CC0_Scout\05a_MugWood\Wav48k\fs_513775_lartti.wav",
    "air_01":        SRC_ROOT / r"TwoHandInspectAudio20261107\S_TwoHandInspect_Air_01.wav",
    "air_02":        SRC_ROOT / r"TwoHandInspectAudio20261107\S_TwoHandInspect_Air_02.wav",
    "melee_quick":   SRC_ROOT / r"WeaponHitAudio20260916\S_MeleeHit_Quick.wav",
    "gate_wood":     SRC_ROOT / r"VillageGateAudio\gate.wav",
    "gate_iron":     SRC_ROOT / r"VillageGateAudio\gate_iron.wav",
    "oak_hit":       SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR1\WoodenShieldOak_Layer\Candidates\oak_shield_hit_03_s6203.wav",
    "shield_parry":  SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR1\Masters\S_WoodenShield_Parry.wav",
    "r3_gb_v1":      SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR3\Audition\03_GuardBreak\R3_03_GuardBreak_V1.wav",
    "r3_gb_v2":      SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR3\Audition\03_GuardBreak\R3_03_GuardBreak_V2.wav",
    "r3_body_v4":    SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR3\Audition\08_ImpactBody\R3_08_ImpactBody_V4.wav",
    "r3_launch_v4":  SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR3\Audition\06_ChargeLaunch\R3_06_ChargeLaunch_V4.wav",
    "air_tear":      SRC_ROOT / r"HeartPiercingArrowAudioCandidates20261026\ColabImpactV2_20261126\P2_SupersonicAirTear\Candidates\P2_SupersonicAirTear_01_s9201.wav",
    "heavy_snap":    SRC_ROOT / r"HeartPiercingArrowAudioCandidates20261026\StrongV2\Singles\E_HeavySnap.wav",
    "staff_drop":    SRC_ROOT / r"WitchRebuiltAudio20261129\FinalMasters\S_Witch_StaffDrop.wav",
}

_STEM_CACHE = {}


def load_stem(key: str) -> np.ndarray:
    if key in _STEM_CACHE:
        return _STEM_CACHE[key].copy()
    p = STEM_PATHS[key]
    raw = subprocess.check_output(
        [FFMPEG, "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
        stderr=subprocess.DEVNULL,
    )
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    arr /= (np.max(np.abs(arr)) + 1e-9)
    _STEM_CACHE[key] = arr
    return arr.copy()


def trim_onset(x: np.ndarray, thresh_db: float = -24.0, pre_ms: float = 3.0) -> np.ndarray:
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


def norm_rms(x: np.ndarray, target_rms: float = 0.22) -> np.ndarray:
    r = float(np.sqrt(np.mean(x ** 2))) + 1e-9
    return (x * (target_rms / r)).astype(np.float32)


def norm_peak(x: np.ndarray, target: float = 1.0) -> np.ndarray:
    return (x * (target / (float(np.max(np.abs(x))) + 1e-9))).astype(np.float32)


def fade(x: np.ndarray, in_ms: float = 3.0, out_ms: float = 25.0) -> np.ndarray:
    y = x.copy()
    ni = min(int(in_ms * SR / 1000.0), len(y) // 3)
    no = min(int(out_ms * SR / 1000.0), len(y) // 2)
    if ni > 1:
        y[:ni] *= np.linspace(0.0, 1.0, ni, dtype=np.float32)
    if no > 1:
        y[-no:] *= (0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, no)))).astype(np.float32)
    return y


def slice_fit(x: np.ndarray, dur_s: float, offset_s: float = 0.0, fade_in_ms: float = 3.0, fade_out_ms: float = 30.0) -> np.ndarray:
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


def organic_air_swell(dur_s: float, f_curve, env_curve, q: float = 1.8, seed: int = 42) -> np.ndarray:
    """Filtered turbulent wind/pressure wave (pure broadband noise, zero synth tones)."""
    rng = np.random.default_rng(seed)
    n = int(dur_s * SR)
    # Pink-ish natural wind noise (more organic than flat white noise)
    w = rng.standard_normal(n).astype(np.float32)
    pink = lp(w, 2600, order=1) * 0.7 + lp(w, 600, order=1) * 0.55 + lp(w, 160, order=1) * 0.45
    t_norm = np.linspace(0.0, 1.0, n)
    fc_t = np.interp(t_norm, np.linspace(0, 1, len(f_curve)), f_curve)
    env_t = np.interp(t_norm, np.linspace(0, 1, len(env_curve)), env_curve).astype(np.float32)
    anchors = np.geomspace(max(65.0, float(np.min(f_curve)) * 0.8), min(3800.0, float(np.max(f_curve)) * 1.2), 7)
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
    return fade(norm_peak(out, 1.0), 6.0, 50.0)


def soft_saturate(x: np.ndarray, drive: float = 1.4) -> np.ndarray:
    return (np.tanh(x * drive) / np.tanh(drive)).astype(np.float32)


def finish_master(x: np.ndarray, lp_ceil: float = 5400.0, hp_floor: float = 28.0,
                  drive: float = 1.38, target_db: float = -1.2, out_fade_ms: float = 40.0) -> np.ndarray:
    y = hp(x, hp_floor, order=2)
    y = lp(y, lp_ceil, order=2)  # Gentle 12dB/oct slope keeps natural high-mid presence while taming >5k fizz!
    y = norm_peak(y, 1.0)
    y = soft_saturate(y, drive=drive)
    y = fade(y, 2.0, out_fade_ms)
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
    return {
        "dur": round(len(x) / SR, 3),
        "cent_hz": int(round(cent)),
        "rms_db": round(rms, 1),
        "sub": round(sub, 1),
        "low": round(low, 1),
        "mid": round(mid, 1),
        "hi": round(hi, 1),
        "gt4k": round(air, 1),
    }


# ---------------------------------------------------------------------------
# Family 1: 01_ChargeImpact (Blueprint Ref01 — 冲撞撞到目标后)
# Seamless heavy oak/body collision (0-180ms) flowing continuously into
# deep knockback pressure swell (80-660ms), preserving natural 1.5-3.8kHz physical texture!
# ---------------------------------------------------------------------------

def build_charge_impact():
    door = trim_onset(load_stem("door_impact"), -24, 3)
    ham_g = trim_onset(load_stem("hammer_ground"), -24, 3)
    ham_u = trim_onset(load_stem("hammer_upper"), -26, 4)
    oak = trim_onset(load_stem("oak_hit"), -24, 3)
    melee = trim_onset(load_stem("melee_quick"), -24, 2)
    snap = trim_onset(load_stem("heavy_snap"), -24, 2)
    air1 = trim_onset(load_stem("air_01"), -26, 4)
    gate = trim_onset(load_stem("gate_wood"), -24, 4)
    iron = trim_onset(load_stem("gate_iron"), -22, 2)
    gb1 = trim_onset(load_stem("r3_gb_v1"), -24, 3)
    body4 = trim_onset(load_stem("r3_body_v4"), -24, 3)

    out = []

    # V1: OakChestRam — crisp solid oak+flesh ram flowing seamlessly into warm knockback pressure tail
    dur = 0.72
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(door, 4400), 0.42, 0, 2, 65), 0.000, 0.92)
    place(buf, slice_fit(bp(melee, 220, 4200), 0.14, 0, 1, 25), 0.002, 0.56)
    place(buf, slice_fit(bp(snap, 280, 3800), 0.14, 0, 1, 28), 0.004, 0.36)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.88), 2200), 0.44, 0, 3, 75), 0.010, 0.60)
    # Continuous overlapping knockback pressure tail starting right at 0.05s (no gap!)
    tail_u = apply_env(slice_fit(lp(pitch_speed(ham_u, 0.92), 620), 0.62, 0.14, 30, 120),
                       [0.15, 0.55, 0.85, 1.0, 0.92, 0.65, 0.30, 0.0])
    place(buf, tail_u, 0.06, 0.84)
    place(buf, slice_fit(lp(pitch_speed(air1, 0.76), 1600), 0.52, 0.02, 30, 110), 0.09, 0.44)
    place(buf, organic_air_swell(0.56, [480, 340, 240, 160, 105], [0.0, 0.55, 1.0, 0.55, 0.0], q=1.7, seed=111), 0.08, 0.34)
    buf = peak_eq(buf, 225.0, 1.7, 2.5)
    out.append(("R5_01_ChargeImpact_V1_OakChestRam", finish_master(buf, lp_ceil=4800, drive=1.42, out_fade_ms=55),
                ["S_DoorPushImpact", "S_MeleeHit_Quick", "E_HeavySnap", "oak_shield_hit_03", "S_Warhammer_Uppercut", "S_TwoHandInspect_Air_01"]))

    # V2: HeavyArmorCrush — oak + iron-rim + heavy leather-armor crunch + thick resonant knockback weight
    dur = 0.70
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(door, 0.90), 4200), 0.42, 0, 2, 65), 0.000, 0.86)
    place(buf, slice_fit(bp(pitch_speed(iron, 0.82), 200, 3400), 0.16, 0.015, 1.5, 35), 0.003, 0.48)
    place(buf, slice_fit(lp(pitch_speed(body4, 0.95), 2600), 0.52, 0, 3, 85), 0.010, 0.72)
    place(buf, slice_fit(bp(snap, 320, 4000), 0.12, 0, 1, 25), 0.002, 0.32)
    # Seamless heavy low-pressure tail
    place(buf, apply_env(slice_fit(lp(pitch_speed(ham_g, 0.82), 450), 0.56, 0.02, 22, 110),
                         [0.25, 0.75, 1.0, 0.88, 0.55, 0.22, 0.0]), 0.07, 0.78)
    place(buf, slice_fit(lp(pitch_speed(gate, 0.85), 1100), 0.55, 0.05, 35, 110), 0.09, 0.36)
    buf = peak_eq(buf, 195.0, 1.7, 2.8)
    buf = peak_eq(buf, 780.0, 2.2, 2.0)
    out.append(("R5_01_ChargeImpact_V2_HeavyArmorCrush", finish_master(buf, lp_ceil=4500, drive=1.46, out_fade_ms=55),
                ["S_DoorPushImpact", "gate_iron", "R3_08_ImpactBody_V4", "E_HeavySnap", "S_Warhammer_GroundImpact", "gate"]))

    # V3: DeepKnockbackSurge — maximal Ref01 visceral knockback air-pressure roar seamlessly welded to chest slam
    dur = 0.76
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(door, 0.86), 3800), 0.38, 0, 2, 60), 0.000, 0.84)
    place(buf, slice_fit(bp(melee, 260, 4200), 0.13, 0, 1, 24), 0.002, 0.54)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.80), 2000), 0.42, 0, 3, 70), 0.008, 0.64)
    # Continuous Ref01 pressure wave surging cleanly through 0.15-0.48s
    place(buf, apply_env(slice_fit(lp(pitch_speed(ham_u, 0.86), 720), 0.68, 0.10, 25, 140),
                         [0.20, 0.62, 0.92, 1.0, 0.94, 0.72, 0.36, 0.0]), 0.05, 0.95)
    place(buf, slice_fit(lp(pitch_speed(air1, 0.72), 1900), 0.58, 0.0, 25, 120), 0.06, 0.50)
    place(buf, organic_air_swell(0.60, [620, 420, 280, 180, 100], [0.0, 0.65, 1.0, 0.60, 0.0], q=1.6, seed=113), 0.07, 0.40)
    buf = peak_eq(buf, 110.0, 1.5, 2.2)
    buf = peak_eq(buf, 320.0, 1.8, 2.2)
    out.append(("R5_01_ChargeImpact_V3_DeepKnockbackSurge", finish_master(buf, lp_ceil=4400, drive=1.44, out_fade_ms=65),
                ["S_DoorPushImpact", "S_MeleeHit_Quick", "oak_shield_hit_03", "S_Warhammer_Uppercut", "S_TwoHandInspect_Air_01"]))

    # V4: WallBossHardStop — massive solid timber/stone hard-stop slam (covers heavy target & 09_ImpactWallBoss!)
    dur = 0.68
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(ham_g, 4600), 0.55, 0, 2, 85), 0.000, 1.00)
    place(buf, slice_fit(lp(pitch_speed(gb1, 0.88), 3800), 0.38, 0, 2, 65), 0.002, 0.70)
    place(buf, slice_fit(bp(snap, 220, 4200), 0.15, 0, 1, 30), 0.002, 0.44)
    place(buf, slice_fit(lp(pitch_speed(door, 0.84), 2800), 0.38, 0, 2, 60), 0.008, 0.64)
    place(buf, apply_env(slice_fit(lp(pitch_speed(gate, 0.78), 750), 0.52, 0.04, 25, 110),
                         [0.2, 0.8, 1.0, 0.7, 0.3, 0.0]), 0.06, 0.46)
    buf = peak_eq(buf, 180.0, 1.7, 3.0)
    buf = peak_eq(buf, 620.0, 2.0, 2.2)
    out.append(("R5_01_ChargeImpact_V4_WallBossHardStop", finish_master(buf, lp_ceil=4600, drive=1.50, out_fade_ms=60),
                ["S_Warhammer_GroundImpact", "R3_03_GuardBreak_V1", "E_HeavySnap", "S_DoorPushImpact", "gate"]))

    return out


# ---------------------------------------------------------------------------
# Family 2: 02_ParryTrigger (Blueprint Ref02 — 触发弹反音效)
# Single cohesive ultra-muffled heavy shield/gear stance lock (ZERO double-kick sine drums!):
# Real heavy oak/leather/iron-clasp grip lock (0-80ms) -> smooth organic deep sub-pressure settle (80-360ms),
# keeping >4kHz <1% with unmistakable tactile parry-trigger identity!
# ---------------------------------------------------------------------------

def build_parry_trigger():
    barrel = trim_onset(load_stem("barrel_thud"), -24, 2)
    door = trim_onset(load_stem("door_impact"), -24, 2)
    oak = trim_onset(load_stem("oak_hit"), -24, 2)
    melee = trim_onset(load_stem("melee_quick"), -24, 2)
    iron = trim_onset(load_stem("gate_iron"), -22, 2)
    gate = trim_onset(load_stem("gate_wood"), -24, 3)
    ham_g = trim_onset(load_stem("hammer_ground"), -24, 3)
    ham_sw = trim_onset(load_stem("hammer_swing"), -24, 3)
    air1 = trim_onset(load_stem("air_01"), -26, 4)
    parry_old = trim_onset(load_stem("shield_parry"), -24, 2)
    staff = trim_onset(load_stem("staff_drop"), -24, 1.5)

    out = []

    # V1: MuffledHeavyBrace — ultra-faithful organic Ref02 muffled armor/wood stance lock
    dur = 0.39
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    # 0ms: real muffled heavy wood/leather lock-settle (NO sine!)
    place(buf, slice_fit(lp(pitch_speed(door, 0.82), 1400), 0.32, 0, 2, 70), 0.000, 0.85)
    place(buf, slice_fit(lp(pitch_speed(barrel, 0.86), 1200), 0.24, 0, 2, 50), 0.000, 0.65)
    place(buf, slice_fit(bp(pitch_speed(melee, 0.78), 180, 2200), 0.10, 0, 1.5, 25), 0.002, 0.42)
    # Dark heavy iron-clasp/buckle mechanical lock texture (40ms, low-passed <1800Hz -> zero tinny ring!)
    place(buf, slice_fit(bp(pitch_speed(iron, 0.72), 180, 1750), 0.09, 0.018, 2, 32), 0.004, 0.34)
    # Smooth organic deep low-end pressure settle (50..360ms, matching Ref02's 92% sub tail!)
    place(buf, apply_env(slice_fit(lp(pitch_speed(ham_g, 0.76), 210), 0.34, 0.02, 18, 95),
                         [0.2, 0.75, 1.0, 0.85, 0.55, 0.20, 0.0]), 0.025, 0.88)
    place(buf, slice_fit(lp(pitch_speed(air1, 0.90), 520), 0.30, 0.03, 12, 85), 0.020, 0.36)
    buf = peak_eq(buf, 170.0, 1.7, 2.5)
    buf = peak_eq(buf, 660.0, 2.5, 2.0)
    out.append(("R5_02_ParryTrigger_V1_MuffledHeavyBrace", finish_master(buf, lp_ceil=2400, drive=1.40, out_fade_ms=55),
                ["S_DoorPushImpact", "fs_364704_alegemaate", "S_MeleeHit_Quick", "gate_iron", "S_Warhammer_GroundImpact", "S_TwoHandInspect_Air_01"]))

    # V2: DarkIronRimLock — Ref02 muffled weight + ultra-clean damped dark-iron parry confirmation click
    dur = 0.40
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(door, 0.86), 1700), 0.32, 0, 2, 70), 0.000, 0.82)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.82), 1400), 0.30, 0, 2, 65), 0.003, 0.62)
    # Crisp, dark, tightly-damped iron-rim parry lock (only 65ms long, 450-2400Hz -> super recognizable!)
    place(buf, slice_fit(bp(pitch_speed(iron, 0.80), 420, 2400), 0.085, 0.018, 1.5, 30), 0.002, 0.50)
    place(buf, slice_fit(bp(pitch_speed(parry_old, 0.72), 680, 2300), 0.095, 0.0, 1.5, 38), 0.004, 0.24)
    # Smooth warm deep pressure body
    place(buf, apply_env(slice_fit(lp(pitch_speed(ham_g, 0.78), 220), 0.34, 0.02, 16, 95),
                         [0.25, 0.85, 1.0, 0.78, 0.45, 0.16, 0.0]), 0.020, 0.84)
    buf = peak_eq(buf, 175.0, 1.7, 2.4)
    out.append(("R5_02_ParryTrigger_V2_DarkIronRimLock", finish_master(buf, lp_ceil=2700, drive=1.42, out_fade_ms=55),
                ["S_DoorPushImpact", "oak_shield_hit_03", "gate_iron", "S_WoodenShield_Parry", "S_Warhammer_GroundImpact"]))

    # V3: DeepAirVacuumLock — tight heavy stance-whoosh snapping straight into muffled timber/sub lock
    dur = 0.42
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    # 18ms ultra-fast heavy stance air-shift right into solid oak/leather lock!
    place(buf, slice_fit(lp(pitch_speed(ham_sw, 1.30), 1100), 0.14, 0.02, 3, 45), 0.000, 0.56)
    place(buf, slice_fit(lp(pitch_speed(door, 0.78), 1500), 0.30, 0, 3, 65), 0.014, 0.82)
    place(buf, slice_fit(bp(pitch_speed(melee, 0.74), 160, 2100), 0.11, 0, 2, 28), 0.014, 0.46)
    place(buf, apply_env(slice_fit(lp(pitch_speed(gate, 0.80), 420), 0.34, 0.03, 18, 95),
                         [0.1, 0.7, 1.0, 0.72, 0.35, 0.0]), 0.028, 0.62)
    place(buf, apply_env(slice_fit(lp(pitch_speed(ham_g, 0.72), 185), 0.35, 0.02, 20, 100),
                         [0.15, 0.75, 1.0, 0.82, 0.48, 0.16, 0.0]), 0.028, 0.88)
    buf = peak_eq(buf, 135.0, 1.6, 2.8)
    out.append(("R5_02_ParryTrigger_V3_DeepAirVacuumLock", finish_master(buf, lp_ceil=2300, drive=1.42, out_fade_ms=60),
                ["S_Warhammer_NormalSwing", "S_DoorPushImpact", "S_MeleeHit_Quick", "gate", "S_Warhammer_GroundImpact"]))

    # V4: CrispOakCounterSnap — tighter, woodier parry-trigger snap (fast oak clack + deep cushioned body)
    dur = 0.36
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    # First 75ms dry solid oak hardwood snap from staff_drop + barrel_thud
    place(buf, slice_fit(bp(pitch_speed(staff, 0.68), 180, 2400), 0.075, 0.0, 1, 22), 0.000, 0.66)
    place(buf, slice_fit(lp(pitch_speed(barrel, 0.94), 1600), 0.22, 0, 1.5, 45), 0.001, 0.80)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.86), 1500), 0.28, 0, 2, 60), 0.005, 0.70)
    place(buf, apply_env(slice_fit(lp(pitch_speed(ham_g, 0.82), 240), 0.30, 0.02, 12, 85),
                         [0.3, 0.9, 1.0, 0.72, 0.35, 0.0]), 0.015, 0.78)
    buf = peak_eq(buf, 210.0, 1.7, 2.5)
    buf = peak_eq(buf, 740.0, 2.4, 2.2)
    out.append(("R5_02_ParryTrigger_V4_CrispOakCounterSnap", finish_master(buf, lp_ceil=2600, drive=1.42, out_fade_ms=50),
                ["S_Witch_StaffDrop", "fs_364704_alegemaate", "oak_shield_hit_03", "S_Warhammer_GroundImpact"]))

    return out


# ---------------------------------------------------------------------------
# Family 3: 03_Shockwave (Blueprint Ref03 — 专精冲击波)
# 100% organic wind/hammer/gate/air-tear 3-act shockwaves (ZERO synthetic tones!),
# open 4.8-5.4kHz ceiling so the wide roaring air-wave expanse matches Ref03's majesty
# while keeping >4kHz warm (1.5-3.5%)!
# ---------------------------------------------------------------------------

def build_shockwave():
    ham_u = trim_onset(load_stem("hammer_upper"), -28, 4)
    ham_g = trim_onset(load_stem("hammer_ground"), -24, 3)
    ham_sw = trim_onset(load_stem("hammer_swing"), -24, 3)
    air1 = trim_onset(load_stem("air_01"), -26, 4)
    air2 = trim_onset(load_stem("air_02"), -26, 4)
    air_tear = trim_onset(load_stem("air_tear"), -26, 4)
    door = trim_onset(load_stem("door_impact"), -24, 3)
    gate = trim_onset(load_stem("gate_wood"), -24, 4)
    gb1 = trim_onset(load_stem("r3_gb_v1"), -24, 3)
    launch4 = trim_onset(load_stem("r3_launch_v4"), -24, 4)
    snap = trim_onset(load_stem("heavy_snap"), -24, 2)

    out = []

    # V1: GaleBlastWave (气浪重锤) — instant punch -> fast surging wide air-wave crest -> billowing wind tail
    dur = 1.12
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(door, 3600), 0.30, 0, 2, 50), 0.000, 0.78)
    place(buf, slice_fit(bp(snap, 260, 3800), 0.14, 0, 1, 25), 0.002, 0.34)
    place(buf, slice_fit(lp(ham_sw, 2600), 0.32, 0, 4, 45), 0.012, 0.68)
    # Rising & billowing mid-high organic wind shockwave (Ref03 wide air signature!)
    place(buf, organic_air_swell(0.98, [220, 460, 880, 1380, 860, 480, 260, 140],
                                 [0.0, 0.42, 0.82, 1.0, 0.88, 0.64, 0.34, 0.0], q=1.7, seed=311), 0.06, 0.72)
    place(buf, slice_fit(lp(pitch_speed(air2, 0.78), 4400), 0.60, 0, 18, 100), 0.11, 0.66)
    place(buf, slice_fit(bp(pitch_speed(air_tear, 0.84), 320, 4200), 0.70, 0.02, 30, 150), 0.15, 0.50)
    place(buf, slice_fit(lp(pitch_speed(ham_u, 1.04), 2200), 0.90, 0.10, 30, 170), 0.14, 0.84)
    buf = peak_eq(buf, 210.0, 1.6, 2.2)
    buf = peak_eq(buf, 620.0, 1.8, 2.6)
    out.append(("R5_03_Shockwave_V1_GaleBlastWave", finish_master(buf, lp_ceil=5200, drive=1.38, out_fade_ms=75),
                ["S_DoorPushImpact", "E_HeavySnap", "S_Warhammer_NormalSwing", "S_TwoHandInspect_Air_02", "P2_SupersonicAirTear_01", "S_Warhammer_Uppercut"]))

    # V2: EarthshatterBoom (撼地终结) — massive seismic ground slam -> expanding roaring earth+air wave
    dur = 1.22
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(ham_g, 4200), 0.58, 0, 2, 95), 0.000, 0.96)
    place(buf, slice_fit(lp(pitch_speed(gb1, 0.84), 3200), 0.40, 0, 2, 65), 0.006, 0.58)
    place(buf, organic_air_swell(1.04, [160, 340, 680, 920, 520, 280, 160, 100],
                                 [0.0, 0.50, 0.95, 1.0, 0.78, 0.48, 0.22, 0.0], q=1.7, seed=312), 0.10, 0.64)
    place(buf, slice_fit(lp(pitch_speed(ham_u, 0.88), 1800), 1.00, 0.06, 28, 190), 0.12, 0.92)
    place(buf, slice_fit(lp(pitch_speed(gate, 0.80), 1400), 0.90, 0.06, 35, 170), 0.14, 0.48)
    place(buf, slice_fit(lp(pitch_speed(air1, 0.68), 3200), 0.76, 0.0, 28, 160), 0.20, 0.44)
    buf = peak_eq(buf, 190.0, 1.6, 2.8)
    buf = peak_eq(buf, 540.0, 1.9, 2.2)
    out.append(("R5_03_Shockwave_V2_EarthshatterBoom", finish_master(buf, lp_ceil=4800, drive=1.44, out_fade_ms=85),
                ["S_Warhammer_GroundImpact", "R3_03_GuardBreak_V1", "S_Warhammer_Uppercut", "gate", "S_TwoHandInspect_Air_01"]))

    # V3: BastionAftershock (铁壁余震) — inward compression -> thunderous wide mid-low shockwave bloom
    dur = 1.10
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    inward = slice_fit(lp(pitch_speed(air1, 1.15), 2400), 0.22, 0.0, 12, 10)[::-1].copy()
    place(buf, inward, 0.000, 0.52)
    place(buf, slice_fit(lp(pitch_speed(launch4, 1.06), 2400), 0.48, 0.0, 8, 80), 0.04, 0.58)
    place(buf, slice_fit(lp(door, 3400), 0.34, 0, 4, 60), 0.155, 0.74)
    place(buf, organic_air_swell(0.90, [260, 580, 1080, 1240, 720, 380, 200, 110],
                                 [0.0, 0.52, 1.0, 0.96, 0.72, 0.44, 0.18, 0.0], q=1.8, seed=313), 0.13, 0.72)
    place(buf, slice_fit(bp(pitch_speed(air_tear, 0.88), 350, 4200), 0.68, 0.02, 28, 150), 0.16, 0.46)
    place(buf, slice_fit(lp(pitch_speed(ham_u, 1.10), 2200), 0.86, 0.12, 25, 160), 0.15, 0.82)
    buf = peak_eq(buf, 560.0, 1.8, 2.8)
    out.append(("R5_03_Shockwave_V3_BastionAftershock", finish_master(buf, lp_ceil=5000, drive=1.40, out_fade_ms=75),
                ["S_TwoHandInspect_Air_01", "R3_06_ChargeLaunch_V4", "S_DoorPushImpact", "P2_SupersonicAirTear_01", "S_Warhammer_Uppercut"]))

    # V4: CounterShockSurge (逆势蓄震) — 100% organic Ref03 3-act rising wind-gather -> huge wide eruption!
    dur = 1.28
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    # Act 1 (0..290ms): pure organic wind+air kinetic swell (ZERO sine!)
    place(buf, organic_air_swell(0.36, [180, 320, 560, 860, 1100], [0.0, 0.25, 0.55, 0.88, 1.0], q=2.0, seed=314), 0.000, 0.56)
    rev_sw = slice_fit(lp(pitch_speed(air2, 0.96), 2800), 0.30, 0.02, 15, 8)[::-1].copy()
    place(buf, rev_sw, 0.01, 0.52)
    # Act 2 & 3 (260..1260ms): massive wide eruption & rolling air-shock tail
    place(buf, slice_fit(lp(ham_g, 3800), 0.56, 0, 5, 95), 0.26, 0.78)
    place(buf, slice_fit(lp(pitch_speed(ham_u, 0.92), 2400), 0.98, 0.04, 22, 190), 0.26, 0.94)
    place(buf, slice_fit(bp(pitch_speed(air_tear, 0.78), 320, 4400), 0.76, 0.04, 30, 165), 0.28, 0.56)
    place(buf, organic_air_swell(0.96, [640, 1180, 1340, 820, 480, 260, 150, 95],
                                 [0.25, 0.95, 1.0, 0.88, 0.66, 0.40, 0.18, 0.0], q=1.7, seed=315), 0.26, 0.70)
    buf = peak_eq(buf, 210.0, 1.6, 2.4)
    buf = peak_eq(buf, 640.0, 1.8, 2.8)
    out.append(("R5_03_Shockwave_V4_CounterShockSurge", finish_master(buf, lp_ceil=5400, drive=1.38, out_fade_ms=90),
                ["S_TwoHandInspect_Air_02", "S_Warhammer_GroundImpact", "S_Warhammer_Uppercut", "P2_SupersonicAirTear_01"]))

    return out


# ---------------------------------------------------------------------------
# Family 4: 04_ShieldBash (Blueprint Ref04 — 盾击音效)
# 100% REAL ORGANIC 2-STAGE SOLID SHIELD SMACK (ZERO synthetic hollow drum tone!):
# Stage 1 (0..45ms): high-passed >120Hz solid oak+iron-rim front-edge crack-slap (low 35% + mid 30% + hi 9%)
# Stage 2 (+18..25ms): delayed solid chest/oak-cavity heavy thump blooming cleanly underneath!
# ---------------------------------------------------------------------------

def build_shield_bash():
    mug = trim_onset(load_stem("mug_wood"), -24, 1.5)
    barrel = trim_onset(load_stem("barrel_thud"), -24, 2)
    oak = trim_onset(load_stem("oak_hit"), -24, 2)
    door = trim_onset(load_stem("door_impact"), -24, 2)
    melee = trim_onset(load_stem("melee_quick"), -24, 1.5)
    snap = trim_onset(load_stem("heavy_snap"), -24, 1.5)
    iron = trim_onset(load_stem("gate_iron"), -22, 2)
    ham_g = trim_onset(load_stem("hammer_ground"), -24, 2)
    gb1 = trim_onset(load_stem("r3_gb_v1"), -24, 2)
    gb2 = trim_onset(load_stem("r3_gb_v2"), -24, 2)
    staff = trim_onset(load_stem("staff_drop"), -24, 1.5)
    parry_old = trim_onset(load_stem("shield_parry"), -24, 2)

    out = []

    # V1: OakRimBash_Crisp — solid iron-bound oak shield front-edge crack + heavy body weight (faithful Ref04!)
    dur = 0.42
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    # Stage 1 (0ms): crisp dry >125Hz front-edge oak+rim crack-slap (zero sub mud at t=0!)
    place(buf, slice_fit(hp(lp(pitch_speed(gb2, 1.04), 4800), 125), 0.18, 0, 1, 40), 0.000, 0.90)
    place(buf, slice_fit(hp(lp(door, 5200), 140), 0.16, 0, 1, 35), 0.000, 0.85)
    place(buf, slice_fit(bp(snap, 260, 4400), 0.11, 0, 1, 24), 0.001, 0.58)
    place(buf, slice_fit(bp(melee, 240, 4600), 0.11, 0, 1, 22), 0.002, 0.56)
    # Tight 65ms solid iron-rim bite (gives Ref04's unmistakable "哐" shield authority without hollow chime!)
    place(buf, slice_fit(bp(pitch_speed(iron, 0.88), 260, 3600), 0.085, 0.018, 1, 28), 0.002, 0.46)
    # Stage 2 (+22ms): heavy delayed oak/torso weight bloom
    place(buf, slice_fit(lp(pitch_speed(door, 0.92), 680), 0.34, 0, 8, 65), 0.022, 0.82)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.90), 950), 0.32, 0, 6, 65), 0.020, 0.62)
    buf = peak_eq(buf, 215.0, 1.6, 2.8)
    buf = peak_eq(buf, 1020.0, 2.2, 2.2)
    out.append(("R5_04_ShieldBash_V1_OakRimBash", finish_master(buf, lp_ceil=5000, drive=1.46, out_fade_ms=48),
                ["R3_03_GuardBreak_V2", "S_DoorPushImpact", "E_HeavySnap", "S_MeleeHit_Quick", "gate_iron", "oak_shield_hit_03"]))

    # V2: IronBossBash_Punchy — punchier iron-boss & oak-rim smash (closest punch & presence to Ref04!)
    dur = 0.43
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(bp(pitch_speed(iron, 0.86), 190, 4000), 0.14, 0.016, 1, 35), 0.000, 0.72)
    place(buf, slice_fit(hp(lp(pitch_speed(oak, 1.06), 4400), 130), 0.20, 0, 1, 40), 0.000, 0.86)
    place(buf, slice_fit(bp(snap, 280, 4600), 0.12, 0, 1, 25), 0.001, 0.60)
    place(buf, slice_fit(bp(melee, 260, 4800), 0.10, 0, 1, 22), 0.002, 0.56)
    # Tiny 55ms dark metallic boss glint (800-2800Hz at 0.24) for 10/10 Ref04 shield identity!
    place(buf, slice_fit(bp(pitch_speed(parry_old, 0.74), 780, 2800), 0.075, 0.0, 1, 30), 0.003, 0.24)
    # Stage 2 (+22ms): heavy chest-thump recoil
    place(buf, slice_fit(lp(pitch_speed(door, 0.88), 720), 0.35, 0, 7, 65), 0.022, 0.86)
    place(buf, slice_fit(lp(pitch_speed(ham_g, 0.94), 320), 0.32, 0, 10, 70), 0.024, 0.58)
    buf = peak_eq(buf, 195.0, 1.6, 2.8)
    buf = peak_eq(buf, 1060.0, 2.4, 2.6)
    out.append(("R5_04_ShieldBash_V2_IronBossBash", finish_master(buf, lp_ceil=5000, drive=1.48, out_fade_ms=50),
                ["gate_iron", "oak_shield_hit_03", "E_HeavySnap", "S_MeleeHit_Quick", "S_WoodenShield_Parry", "S_DoorPushImpact", "S_Warhammer_GroundImpact"]))

    # V3: HeavySlamBash_Deep — brutal heavy Shield Slam bash (thicker oak slab + deeper sternum punch!)
    dur = 0.46
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(hp(lp(pitch_speed(gb1, 0.94), 4500), 115), 0.24, 0, 1, 50), 0.000, 0.92)
    place(buf, slice_fit(hp(lp(door, 4600), 120), 0.22, 0, 1, 45), 0.001, 0.88)
    place(buf, slice_fit(bp(snap, 220, 4200), 0.13, 0, 1, 28), 0.002, 0.56)
    place(buf, slice_fit(bp(pitch_speed(iron, 0.78), 200, 3200), 0.10, 0.018, 1, 32), 0.003, 0.42)
    # Stage 2 (+24ms): devastating heavy blunt slam weight
    place(buf, slice_fit(lp(pitch_speed(ham_g, 0.88), 520), 0.38, 0, 8, 75), 0.024, 0.84)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.84), 850), 0.36, 0, 6, 70), 0.022, 0.62)
    buf = peak_eq(buf, 175.0, 1.6, 3.0)
    buf = peak_eq(buf, 860.0, 2.2, 2.0)
    out.append(("R5_04_ShieldBash_V3_HeavySlamBash", finish_master(buf, lp_ceil=4600, drive=1.50, out_fade_ms=55),
                ["R3_03_GuardBreak_V1", "S_DoorPushImpact", "E_HeavySnap", "gate_iron", "S_Warhammer_GroundImpact", "oak_shield_hit_03"]))

    # V4: QuickSnapBash_Tight — rapid-combo quick wood-shield bash (ultra-snappy oak crack + tight punch!)
    dur = 0.37
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(hp(lp(pitch_speed(staff, 0.76), 4400), 150), 0.085, 0, 1, 22), 0.000, 0.72)
    place(buf, slice_fit(hp(lp(pitch_speed(mug, 0.74), 4600), 160), 0.10, 0, 1, 24), 0.000, 0.74)
    place(buf, slice_fit(hp(lp(pitch_speed(barrel, 1.08), 4200), 130), 0.16, 0, 1, 32), 0.001, 0.78)
    place(buf, slice_fit(bp(melee, 260, 4600), 0.095, 0, 1, 20), 0.002, 0.64)
    place(buf, slice_fit(bp(snap, 320, 4400), 0.095, 0, 1, 22), 0.002, 0.50)
    # Stage 2 (+16ms): tight punchy oak+chest body
    place(buf, slice_fit(lp(pitch_speed(door, 0.96), 880), 0.28, 0, 6, 55), 0.016, 0.80)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.96), 1050), 0.26, 0, 5, 50), 0.016, 0.62)
    buf = peak_eq(buf, 235.0, 1.7, 2.6)
    buf = peak_eq(buf, 1120.0, 2.3, 2.2)
    out.append(("R5_04_ShieldBash_V4_QuickSnapBash", finish_master(buf, lp_ceil=5000, drive=1.46, out_fade_ms=42),
                ["S_Witch_StaffDrop", "fs_513775_lartti", "fs_364704_alegemaate", "S_MeleeHit_Quick", "E_HeavySnap", "S_DoorPushImpact", "oak_shield_hit_03"]))

    return out


def main():
    families = [
        ("01_ChargeImpact", "Ref01_Vindictus_ActiveGuardTrigger_Solo_t215.wav", build_charge_impact),
        ("02_ParryTrigger", "Ref02_Vindictus_HeavyStanderStance_t42.wav", build_parry_trigger),
        ("03_Shockwave",    "Ref03_Vindictus_ActiveShieldEnhance_SilentRoom.wav", build_shockwave),
        ("04_ShieldBash",   "Ref04_Vindictus_PerfectGuardBlock_ClassicSFX.wav", build_shield_bash),
    ]

    # Clean stale V1 filenames from Audition/ before writing V2
    for fam_dir, _, _ in families:
        p = AUD_ROOT / fam_dir
        if p.exists():
            for old in p.glob("*.wav"):
                old.unlink()

    provenance = {
        "pipeline": "AudioR5_RefDev_V2_OrganicFoley",
        "format": "48kHz 24-bit PCM Mono",
        "copyright_attestation": "100% original resynthesis from project-owned CC0/studio Foley stems + organic multiband sculpting. ZERO Vindictus audio samples copied or filtered; ZERO audible sine oscillators.",
        "entries": [],
    }

    for fam_dir, ref_name, builder in families:
        print(f"\n=== {fam_dir} (Blueprint: {ref_name}) ===")
        items = builder()
        for name, wav_data, sources in items:
            out_path = AUD_ROOT / fam_dir / f"{name}.wav"
            write_wav_24bit(out_path, wav_data)
            m = analyze(wav_data)
            print(f"  {name:42s} | {m['dur']:4.2f}s | c={m['cent_hz']:4d}Hz | rms={m['rms_db']:5.1f}dB | s={m['sub']:4.1f} l={m['low']:4.1f} m={m['mid']:4.1f} h={m['hi']:4.1f} >4k={m['gt4k']:3.1f}")
            provenance["entries"].append({
                "family": fam_dir,
                "name": name,
                "file": str(out_path),
                "blueprint_reference": ref_name,
                "clean_sources": sources,
                "metrics": m,
            })

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    with open(OUT_ROOT / "provenance.json", "w", encoding="utf-8") as f:
        json.dump(provenance, f, indent=2, ensure_ascii=False)
    print(f"\nWrote 16 R5 V2 organic Foley candidates + provenance.json to {OUT_ROOT}")


if __name__ == "__main__":
    main()
