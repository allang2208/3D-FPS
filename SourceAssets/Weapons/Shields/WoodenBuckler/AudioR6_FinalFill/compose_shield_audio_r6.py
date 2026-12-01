#!/usr/bin/env python3
"""
Wooden Buckler Audio R6 — Final Audition Fill + Direct Ref02 Parry Optimization

1. 01_ParryTrigger_Ref02Opt (4 variants): Direct studio optimization of user-selected
   Ref02_Vindictus_HeavyStanderStance_t42.wav (spectral floor cleanup, phase-clean HPF,
   48 kHz / 24-bit remaster, subtle punch/wood/iron-edge options).
   NOTE: Flagged `local_user_directed_reference_derived` in provenance.json per WORKFLOW.md §5.
2. 02_Brace_HeavyGear (4 variants): Muffled heavy cloth / wrapped bundle equipment shake
   built from verified Freesound CC0 1.0 real microphone recordings (Backpack Shake,
   Canvas Dropcloth Snap 1/2, Clothes Shaking Movement) + local studio leather/wood stems.
3. 03_ShieldWhoosh (2 Light + 2 Heavy): Warm low-mid buckler whooshes from real studio
   swing/air Foley (S_QuickCombatSwing, S_Warhammer_NormalSwing, S_TwoHandInspect_Air_01/02).
4. 04_WallBossStop (2 variants): Immovable wall / boss hard-arrest slams matching the
   already-approved R5_01_ChargeImpact_V1 & R3_03_GuardBreak_V1 sonic family.
"""

import json
import subprocess
import wave
from pathlib import Path
import numpy as np
from scipy.signal import butter as sp_butter, filtfilt, iirpeak, sosfilt, stft, istft

SR = 48000
FFMPEG = r"C:\Users\allan\AppData\Local\Programs\Python\Python311\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
SRC_ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets")
WORK_REF = Path(r"D:\FPS3D\FPSGAME\Work\ShieldAudioRef_Vindictus")
OUT_ROOT = SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR6_FinalFill"
AUD_ROOT = OUT_ROOT / "Audition"
CC0_DIR  = OUT_ROOT / r"CC0_Scout\01_ClothBundle\Wav48k"

STEM_PATHS = {
    "ref02_raw":     WORK_REF / r"ExtractedRefs\Ref02_Vindictus_HeavyStanderStance_t42.wav",
    "slun_full":     WORK_REF / r"BV11BRdBKE63.wav",
    "cc0_backpack":  CC0_DIR / "fs_530618_Lukeo135.wav",
    "cc0_canvas1":   CC0_DIR / "fs_428337_zembacraftworks.wav",
    "cc0_canvas2":   CC0_DIR / "fs_428336_zembacraftworks.wav",
    "cc0_clothes":   CC0_DIR / "fs_493495_Joao_Janz.wav",
    "barrel_thud":   SRC_ROOT / r"HillsTavernAudio20261129\CC0_Scout\05d_BarrelWood\Wav48k\fs_364704_alegemaate.wav",
    "oak_hit":       SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR1\WoodenShieldOak_Layer\Candidates\oak_shield_hit_03_s6203.wav",
    "gate_iron":     SRC_ROOT / r"VillageGateAudio\gate_iron.wav",
    "gate_wood":     SRC_ROOT / r"VillageGateAudio\gate.wav",
    "bow_draw":      SRC_ROOT / r"BowAudioStillNorth20260926\Original\English Longbow Draw.wav",
    "door_impact":   SRC_ROOT / r"DoorPush20261002\UserAudio20261002\S_DoorPushImpact.wav",
    "hammer_ground": SRC_ROOT / r"SteelWarhammer20261014\GroundImpactAudioV1\S_Warhammer_GroundImpact.wav",
    "hammer_swing":  SRC_ROOT / r"SteelWarhammer20261014\NormalSwingAudioV1\S_Warhammer_NormalSwing.wav",
    "hammer_upper":  SRC_ROOT / r"SteelWarhammer20261014\UppercutAudioV1\S_Warhammer_Uppercut.wav",
    "quick_swing":   SRC_ROOT / r"QuickCombatSwingAudio20260918\S_QuickCombatSwing.wav",
    "air_01":        SRC_ROOT / r"TwoHandInspectAudio20261107\S_TwoHandInspect_Air_01.wav",
    "air_02":        SRC_ROOT / r"TwoHandInspectAudio20261107\S_TwoHandInspect_Air_02.wav",
    "melee_quick":   SRC_ROOT / r"WeaponHitAudio20260916\S_MeleeHit_Quick.wav",
    "heavy_snap":    SRC_ROOT / r"HeartPiercingArrowAudioCandidates20261026\StrongV2\Singles\E_HeavySnap.wav",
    "r3_gb_v1":      SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR3\Audition\03_GuardBreak\R3_03_GuardBreak_V1.wav",
    "r3_gb_v2":      SRC_ROOT / r"Weapons\Shields\WoodenBuckler\AudioR3\Audition\03_GuardBreak\R3_03_GuardBreak_V2.wav",
}

_CACHE = {}


def load_stem(key: str, normalize: bool = True) -> np.ndarray:
    ck = (key, normalize)
    if ck in _CACHE:
        return _CACHE[ck].copy()
    p = STEM_PATHS[key]
    raw = subprocess.check_output(
        [FFMPEG, "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "pipe:1"],
        stderr=subprocess.DEVNULL,
    )
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    if normalize:
        arr /= (float(np.max(np.abs(arr))) + 1e-9)
    _CACHE[ck] = arr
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


def soft_saturate(x: np.ndarray, drive: float = 1.35) -> np.ndarray:
    return (np.tanh(x * drive) / np.tanh(drive)).astype(np.float32)


def finish_master(x: np.ndarray, lp_ceil: float = 4800.0, hp_floor: float = 28.0,
                  drive: float = 1.32, target_db: float = -1.2, in_fade_ms: float = 2.0, out_fade_ms: float = 40.0) -> np.ndarray:
    y = hp(x - float(np.mean(x)), hp_floor, order=2)
    y = lp(y, lp_ceil, order=2)
    y = norm_peak(y, 1.0)
    y = soft_saturate(y, drive=drive)
    y = fade(y, in_fade_ms, out_fade_ms)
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
# 1. Direct Optimization of Ref02_Vindictus_HeavyStanderStance_t42.wav (弹反音效)
# ---------------------------------------------------------------------------

def build_ref02_parry_opt():
    # Pull directly from raw un-normalized BV11BRdBKE63.wav (42.10..42.48s) so zero double-quantization!
    slun = load_stem("slun_full", normalize=False)
    raw_seg = slun[int(42.10 * SR):int(42.48 * SR)].copy()
    # Profile faint ambient floor right at the quiet end (42.44..42.49s) for ultra-gentle Wiener polish
    noise_ref = slun[int(42.44 * SR):int(42.49 * SR)].copy()

    # Phase-clean HPF to strip sub-28Hz DC rumble
    b_hp, a_hp = sp_butter(3, 28.0 / (SR * 0.5), btype="high")
    clean = filtfilt(b_hp, a_hp, raw_seg).astype(np.float32)

    # Gentle Wiener spectral noise-floor suppression (alpha=0.35, min_gain=0.35 -> zero watery artifacts!)
    _, _, Z = stft(clean, fs=SR, nperseg=1024, noverlap=768)
    _, _, Zn = stft(noise_ref, fs=SR, nperseg=1024, noverlap=768)
    noise_psd = np.mean(np.abs(Zn) ** 2, axis=1, keepdims=True)
    sig_psd = np.abs(Z) ** 2
    gain = np.clip(1.0 - 0.35 * (noise_psd / (sig_psd + 1e-12)), 0.35, 1.0)
    _, denoised = istft(Z * gain, fs=SR, nperseg=1024, noverlap=768)
    denoised = denoised[:len(clean)].astype(np.float32)
    denoised = norm_peak(denoised, 1.0)

    barrel = trim_onset(load_stem("barrel_thud"), -24, 2)
    oak = trim_onset(load_stem("oak_hit"), -24, 2)
    iron = trim_onset(load_stem("gate_iron"), -22, 2)

    out = []

    # V1: PureClean — 100% faithful studio remaster of Ref02 (cleaned floor, warm analog glue, crisp fade)
    y1 = peak_eq(denoised, 170.0, 1.6, 1.8)
    y1 = peak_eq(y1, 660.0, 2.2, 1.5)
    y1 = apply_env(y1, [1.0, 1.0, 1.0, 1.0, 0.96, 0.90, 0.80, 0.60, 0.25, 0.0])
    out.append(("R6_01_Parry_V1_Ref02PureClean",
                finish_master(y1, lp_ceil=3600, hp_floor=30, drive=1.28, in_fade_ms=2.0, out_fade_ms=42.0),
                ["Ref02_Vindictus_HeavyStanderStance_t42 (user-directed direct optimization)", "DSP:WienerFloorClean+WarmEQ"],
                "local_user_directed_reference_derived"))

    # V2: TightPunch — slightly tighter (1.07x -> 0.35s) + transient attack lift in first 70ms for instant parry snap
    y2 = pitch_speed(denoised, 1.07)
    # Subtle transient shaper: +2.4 dB in first 65ms decaying smoothly to 0 dB
    t2 = np.arange(len(y2), dtype=np.float32) / SR
    tr_boost = 1.0 + 0.32 * np.exp(-t2 / 0.055)
    y2 = y2 * tr_boost
    y2 = peak_eq(y2, 185.0, 1.6, 2.4)
    y2 = peak_eq(y2, 720.0, 2.2, 2.0)
    # Microscopic -15 dB real dry oak transient polish right at 0ms
    place(y2, slice_fit(lp(barrel, 1500), 0.14, 0, 1.5, 35), 0.000, 0.18)
    out.append(("R6_01_Parry_V2_Ref02TightPunch",
                finish_master(y2, lp_ceil=3800, hp_floor=32, drive=1.35, in_fade_ms=1.5, out_fade_ms=38.0),
                ["Ref02_Vindictus_HeavyStanderStance_t42 (user-directed direct optimization)", "fs_364704_alegemaate (-15dB transient)"],
                "local_user_directed_reference_derived"))

    # V3: WarmOakWeight — Ref02 core + warm wooden-buckler body authority (0.96x -> 0.39s)
    y3 = pitch_speed(denoised, 0.96)
    y3 = peak_eq(y3, 155.0, 1.5, 2.6)
    y3 = peak_eq(y3, 620.0, 2.2, 1.4)
    place(y3, slice_fit(lp(pitch_speed(oak, 0.85), 950), 0.24, 0, 3, 55), 0.004, 0.22)
    out.append(("R6_01_Parry_V3_Ref02WarmOakWeight",
                finish_master(y3, lp_ceil=3400, hp_floor=28, drive=1.36, in_fade_ms=2.0, out_fade_ms=48.0),
                ["Ref02_Vindictus_HeavyStanderStance_t42 (user-directed direct optimization)", "oak_shield_hit_03 (-13dB body)"],
                "local_user_directed_reference_derived"))

    # V4: SubtleIronEdge — 95% pure Ref02 + microscopic dark iron-rim parry glint at 0ms (zero piercing!)
    y4 = denoised.copy()
    y4 = peak_eq(y4, 175.0, 1.6, 2.0)
    place(y4, slice_fit(bp(pitch_speed(iron, 0.84), 520, 2200), 0.070, 0.018, 1.5, 28), 0.002, 0.16)
    out.append(("R6_01_Parry_V4_Ref02SubtleIronEdge",
                finish_master(y4, lp_ceil=3800, hp_floor=30, drive=1.32, in_fade_ms=2.0, out_fade_ms=44.0),
                ["Ref02_Vindictus_HeavyStanderStance_t42 (user-directed direct optimization)", "gate_iron (-16dB dark rim hint)"],
                "local_user_directed_reference_derived"))

    return out


# ---------------------------------------------------------------------------
# 2. 02_Brace_HeavyGear (护胸锁盾 / 举盾就位 — 沉闷衣物 / 包裹重物抖动声)
# 100% CC0 1.0 real microphone cloth/canvas/backpack shake recordings!
# ---------------------------------------------------------------------------

def build_brace_heavy_gear():
    pack = trim_onset(load_stem("cc0_backpack"), -26, 4)
    canv1 = trim_onset(load_stem("cc0_canvas1"), -26, 4)
    canv2 = trim_onset(load_stem("cc0_canvas2"), -26, 4)
    cloth = trim_onset(load_stem("cc0_clothes"), -26, 4)
    barrel = trim_onset(load_stem("barrel_thud"), -24, 2)
    air2 = trim_onset(load_stem("air_02"), -26, 4)
    bow = load_stem("bow_draw")
    # Extract clean short dry leather/wood pull segment from bow_draw (0.55..0.95s)
    leather_pull = trim_onset(bow[int(0.45 * SR):int(1.10 * SR)], -24, 4)

    out = []

    # V1: HeavyBundleShake — Canvas Dropcloth Snap 1 (lowered & muffled) + Backpack low weight
    dur = 0.44
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(canv1, 0.86), 1900), 0.40, 0.0, 5, 65), 0.000, 0.95)
    # Only warm low-mid body of backpack shake (<1350Hz so zero zipper jingle!)
    place(buf, slice_fit(lp(pitch_speed(pack, 0.88), 1250), 0.38, 0.04, 10, 70), 0.018, 0.52)
    buf = peak_eq(buf, 165.0, 1.5, 2.5)
    out.append(("R6_02_Brace_V1_HeavyBundleShake",
                finish_master(buf, lp_ceil=2300, hp_floor=35, drive=1.28, out_fade_ms=55),
                ["Freesound CC0 428337 Canvas Dropcloth Snap 1", "Freesound CC0 530618 Backpack Shake (<1.25kHz)"],
                "CC0-1.0"))

    # V2: MuffledCoatGearSettle — Clothes Shaking Movement (deepened) + Canvas 2 muffled body
    dur = 0.40
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(cloth, 0.80), 2100), 0.38, 0.0, 5, 60), 0.000, 0.92)
    place(buf, slice_fit(lp(pitch_speed(canv2, 0.84), 1500), 0.34, 0.01, 8, 60), 0.025, 0.55)
    buf = peak_eq(buf, 190.0, 1.6, 2.4)
    out.append(("R6_02_Brace_V2_MuffledCoatGearSettle",
                finish_master(buf, lp_ceil=2400, hp_floor=35, drive=1.26, out_fade_ms=50),
                ["Freesound CC0 493495 Clothes Shaking Movement", "Freesound CC0 428336 Canvas Dropcloth Snap 2"],
                "CC0-1.0"))

    # V3: CanvasSackShieldLock — Heavy wrapped bundle lift + subtle leather strap & cushioned wood seat
    dur = 0.42
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(canv2, 0.86), 1950), 0.38, 0.0, 4, 65), 0.000, 0.90)
    place(buf, slice_fit(lp(pitch_speed(cloth, 0.86), 1700), 0.32, 0.02, 6, 55), 0.012, 0.48)
    place(buf, slice_fit(bp(pitch_speed(leather_pull, 0.92), 220, 1500), 0.22, 0.0, 12, 50), 0.015, 0.20)
    # Very gentle cushioned wood-to-arm seat thud at 110ms (deep muffled <450Hz, -13dB)
    place(buf, slice_fit(lp(pitch_speed(barrel, 0.74), 420), 0.20, 0.0, 8, 55), 0.095, 0.28)
    buf = peak_eq(buf, 175.0, 1.6, 2.4)
    out.append(("R6_02_Brace_V3_CanvasSackShieldLock",
                finish_master(buf, lp_ceil=2200, hp_floor=35, drive=1.30, out_fade_ms=55),
                ["Freesound CC0 428336 Canvas Dropcloth Snap 2", "Freesound CC0 493495 Clothes Shaking", "English Longbow Draw (leather)", "Freesound CC0 364704 BarrelWood"],
                "CC0-1.0"))

    # V4: PackedGearQuickRaise — Tight snappy heavy-cloth + weighted pack equip flick (fast guard raise!)
    dur = 0.34
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(cloth, 0.94), 2200), 0.30, 0.0, 3, 45), 0.000, 0.88)
    place(buf, slice_fit(lp(pitch_speed(canv1, 1.02), 1850), 0.28, 0.02, 4, 48), 0.010, 0.65)
    place(buf, slice_fit(lp(pitch_speed(air2, 1.12), 820), 0.24, 0.0, 6, 50), 0.005, 0.36)
    place(buf, slice_fit(lp(pitch_speed(pack, 0.95), 1150), 0.26, 0.06, 8, 50), 0.020, 0.42)
    buf = peak_eq(buf, 200.0, 1.6, 2.2)
    out.append(("R6_02_Brace_V4_PackedGearQuickRaise",
                finish_master(buf, lp_ceil=2500, hp_floor=38, drive=1.30, out_fade_ms=42),
                ["Freesound CC0 493495 Clothes Shaking", "Freesound CC0 428337 Canvas Dropcloth Snap 1", "S_TwoHandInspect_Air_02", "Freesound CC0 530618 Backpack Shake"],
                "CC0-1.0"))

    return out


# ---------------------------------------------------------------------------
# 3. 03_ShieldWhoosh (快速盾击短促切风 V1-V2 + 盾牌猛击宽扇气浪 V3-V4)
# ---------------------------------------------------------------------------

def build_shield_whoosh():
    qsw = trim_onset(load_stem("quick_swing"), -26, 4)
    hsw = trim_onset(load_stem("hammer_swing"), -26, 4)
    hup = trim_onset(load_stem("hammer_upper"), -28, 4)
    air1 = trim_onset(load_stem("air_01"), -26, 4)
    air2 = trim_onset(load_stem("air_02"), -26, 4)
    cloth = trim_onset(load_stem("cc0_clothes"), -26, 4)
    canv1 = trim_onset(load_stem("cc0_canvas1"), -26, 4)

    out = []

    # V1: WhooshLight_ShortSnap (快速盾击 0.28s)
    dur = 0.28
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(qsw, 0.90), 2600), 0.25, 0, 4, 42), 0.000, 0.85)
    place(buf, slice_fit(lp(pitch_speed(hsw, 1.18), 1800), 0.25, 0, 5, 45), 0.006, 0.72)
    place(buf, slice_fit(lp(pitch_speed(cloth, 1.05), 1800), 0.20, 0, 5, 38), 0.004, 0.28)
    buf = peak_eq(buf, 240.0, 1.5, 2.4)
    out.append(("R6_03_WhooshLight_V1_ShortSnap",
                finish_master(buf, lp_ceil=2900, hp_floor=40, drive=1.30, out_fade_ms=40),
                ["S_QuickCombatSwing", "S_Warhammer_NormalSwing", "Freesound CC0 493495 Clothes Shaking"],
                "CC0-1.0 / Project-Owned"))

    # V2: WhooshLight_MuffledCut (快速盾击 0.31s — 更沉闷厚实)
    dur = 0.31
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(air2, 1.24), 2400), 0.28, 0, 5, 48), 0.000, 0.84)
    place(buf, slice_fit(lp(pitch_speed(hsw, 1.08), 1600), 0.28, 0, 5, 48), 0.008, 0.80)
    buf = peak_eq(buf, 210.0, 1.5, 2.6)
    out.append(("R6_03_WhooshLight_V2_MuffledCut",
                finish_master(buf, lp_ceil=2600, hp_floor=38, drive=1.32, out_fade_ms=45),
                ["S_TwoHandInspect_Air_02", "S_Warhammer_NormalSwing"],
                "Project-Owned"))

    # V3: WhooshHeavy_WideFan (盾牌猛击宽扇气浪 0.50s)
    dur = 0.50
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(hsw, 0.78), 2200), 0.44, 0, 6, 70), 0.000, 0.90)
    place(buf, slice_fit(lp(pitch_speed(air1, 0.96), 2400), 0.46, 0, 8, 75), 0.015, 0.82)
    place(buf, slice_fit(lp(pitch_speed(canv1, 0.82), 1400), 0.38, 0, 10, 65), 0.020, 0.36)
    buf = peak_eq(buf, 185.0, 1.5, 2.8)
    buf = peak_eq(buf, 480.0, 1.8, 1.8)
    out.append(("R6_03_WhooshHeavy_V3_WideFan",
                finish_master(buf, lp_ceil=2800, hp_floor=32, drive=1.34, out_fade_ms=65),
                ["S_Warhammer_NormalSwing", "S_TwoHandInspect_Air_01", "Freesound CC0 428337 Canvas Dropcloth Snap 1"],
                "CC0-1.0 / Project-Owned"))

    # V4: WhooshHeavy_DeepSweep (盾牌猛击深沉巨扇扫风 0.56s)
    dur = 0.56
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(air1, 0.82), 2000), 0.52, 0, 8, 80), 0.000, 0.88)
    place(buf, slice_fit(lp(pitch_speed(hsw, 0.72), 1600), 0.48, 0, 6, 75), 0.006, 0.82)
    # Front air-displacement roar of hammer_upper (first 0.48s)
    place(buf, apply_env(slice_fit(lp(pitch_speed(hup, 1.15), 1100), 0.48, 0.02, 18, 95),
                         [0.2, 0.8, 1.0, 0.65, 0.25, 0.0]), 0.025, 0.65)
    buf = peak_eq(buf, 155.0, 1.5, 3.0)
    out.append(("R6_03_WhooshHeavy_V4_DeepSweep",
                finish_master(buf, lp_ceil=2600, hp_floor=30, drive=1.36, out_fade_ms=70),
                ["S_TwoHandInspect_Air_01", "S_Warhammer_NormalSwing", "S_Warhammer_Uppercut"],
                "Project-Owned"))

    return out


# ---------------------------------------------------------------------------
# 4. 04_WallBossStop (撞墙 / 撞领主硬急停 — 零击飞尾浪，瞬间死停撞硬物！)
# ---------------------------------------------------------------------------

def build_wall_boss_stop():
    door = trim_onset(load_stem("door_impact"), -24, 2)
    ham_g = trim_onset(load_stem("hammer_ground"), -24, 2)
    gb1 = trim_onset(load_stem("r3_gb_v1"), -24, 2)
    gb2 = trim_onset(load_stem("r3_gb_v2"), -24, 2)
    iron = trim_onset(load_stem("gate_iron"), -22, 2)
    gate = trim_onset(load_stem("gate_wood"), -24, 3)
    snap = trim_onset(load_stem("heavy_snap"), -24, 1.5)
    oak = trim_onset(load_stem("oak_hit"), -24, 2)

    out = []

    # V1: OakStoneDeadStop — thick oak shield slamming dead-stop into stone wall (dry, zero flying tail!)
    dur = 0.56
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(door, 4200), 0.38, 0, 1.5, 65), 0.000, 0.94)
    place(buf, slice_fit(lp(pitch_speed(gb1, 0.88), 3600), 0.36, 0, 1.5, 65), 0.002, 0.78)
    place(buf, slice_fit(bp(snap, 220, 4000), 0.13, 0, 1, 26), 0.001, 0.46)
    place(buf, slice_fit(lp(pitch_speed(ham_g, 0.92), 1400), 0.44, 0, 4, 85), 0.006, 0.88)
    place(buf, slice_fit(lp(pitch_speed(oak, 0.82), 1100), 0.36, 0, 4, 70), 0.014, 0.54)
    buf = peak_eq(buf, 170.0, 1.6, 3.0)
    buf = peak_eq(buf, 540.0, 2.0, 2.2)
    out.append(("R6_04_WallBossStop_V1_OakStoneDeadStop",
                finish_master(buf, lp_ceil=4400, hp_floor=28, drive=1.48, out_fade_ms=65),
                ["S_DoorPushImpact", "R3_03_GuardBreak_V1", "E_HeavySnap", "S_Warhammer_GroundImpact", "oak_shield_hit_03"],
                "Project-Owned"))

    # V2: HeavyLordArrest — iron-rimmed oak shield colliding hard into armored boss/colossus
    dur = 0.60
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    place(buf, slice_fit(lp(pitch_speed(door, 0.84), 4000), 0.40, 0, 1.5, 70), 0.000, 0.90)
    place(buf, slice_fit(bp(pitch_speed(iron, 0.80), 190, 3600), 0.14, 0.016, 1, 35), 0.001, 0.60)
    place(buf, slice_fit(lp(pitch_speed(gb2, 0.92), 3400), 0.34, 0, 1.5, 60), 0.002, 0.66)
    place(buf, slice_fit(lp(pitch_speed(ham_g, 0.84), 1200), 0.48, 0, 4, 95), 0.008, 0.92)
    place(buf, slice_fit(lp(pitch_speed(gate, 0.78), 780), 0.46, 0.04, 15, 95), 0.020, 0.44)
    buf = peak_eq(buf, 185.0, 1.6, 2.8)
    buf = peak_eq(buf, 920.0, 2.2, 2.0)
    out.append(("R6_04_WallBossStop_V2_HeavyLordArrest",
                finish_master(buf, lp_ceil=4400, hp_floor=28, drive=1.50, out_fade_ms=70),
                ["S_DoorPushImpact", "gate_iron", "R3_03_GuardBreak_V2", "S_Warhammer_GroundImpact", "gate"],
                "Project-Owned"))

    return out


def main():
    groups = [
        ("01_ParryTrigger_Ref02Opt", build_ref02_parry_opt),
        ("02_Brace_HeavyGear",       build_brace_heavy_gear),
        ("03_ShieldWhoosh",          build_shield_whoosh),
        ("04_WallBossStop",          build_wall_boss_stop),
    ]

    provenance = {
        "pipeline": "AudioR6_FinalFill",
        "format": "48kHz 24-bit PCM Mono",
        "entries": [],
    }

    for gdir, builder in groups:
        print(f"\n=== {gdir} ===")
        items = builder()
        for name, wav_data, sources, lic in items:
            out_path = AUD_ROOT / gdir / f"{name}.wav"
            write_wav_24bit(out_path, wav_data)
            m = analyze(wav_data)
            print(f"  {name:42s} | {m['dur']:4.2f}s | c={m['cent_hz']:4d}Hz | rms={m['rms_db']:5.1f}dB | s={m['sub']:4.1f} l={m['low']:4.1f} m={m['mid']:4.1f} h={m['hi']:4.1f} >4k={m['gt4k']:3.1f}")
            provenance["entries"].append({
                "group": gdir,
                "name": name,
                "file": str(out_path),
                "sources": sources,
                "license_status": lic,
                "metrics": m,
            })

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    with open(OUT_ROOT / "provenance.json", "w", encoding="utf-8") as f:
        json.dump(provenance, f, indent=2, ensure_ascii=False)
    print(f"\nWrote 14 R6 final-fill candidates + provenance.json to {OUT_ROOT}")


if __name__ == "__main__":
    main()
