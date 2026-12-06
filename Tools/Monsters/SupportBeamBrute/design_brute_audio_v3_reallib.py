import json
import math
import os
import shutil
import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
POOL_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\RealLibPool_V3"
V2_ROAR_LOCKED = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\Audition_V2\06_charge_roar\06_charge_roar_A_TF.wav"
OUT_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Audio\Audition_V3"

os.makedirs(OUT_DIR, exist_ok=True)

_CACHE = {}


def load_src(key: str) -> np.ndarray:
    if key in _CACHE:
        return _CACHE[key].copy()
    path = os.path.join(POOL_DIR, f"{key}.wav")
    x, sr = sf.read(path, dtype="float64")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g)
    # Remove DC offset cleanly
    x = x - np.mean(x)
    _CACHE[key] = x
    return x.copy()


def slice_s(x: np.ndarray, t0: float = 0.0, t1: float = None, fade_in_ms: float = 2.0, fade_out_ms: float = 15.0) -> np.ndarray:
    i0 = max(0, int(round(t0 * SR)))
    i1 = len(x) if t1 is None else min(len(x), int(round(t1 * SR)))
    y = x[i0:i1].copy()
    if len(y) == 0:
        return np.zeros(1, dtype=np.float64)
    fi = min(len(y) // 2, int(round(fade_in_ms * 0.001 * SR)))
    fo = min(len(y) // 2, int(round(fade_out_ms * 0.001 * SR)))
    if fi > 1:
        y[:fi] *= np.linspace(0.0, 1.0, fi)
    if fo > 1:
        y[-fo:] *= np.linspace(1.0, 0.0, fo)
    return y


def trim_lead(x: np.ndarray, thresh_ratio: float = 0.05, back_ms: float = 2.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    idx = np.where(np.abs(x) >= pk * thresh_ratio)[0]
    if len(idx) == 0:
        return x
    start = max(0, int(idx[0]) - int(round(back_ms * 0.001 * SR)))
    y = x[start:].copy()
    fi = min(len(y) // 4, int(round(1.5 * 0.001 * SR)))
    if fi > 1:
        y[:fi] *= np.linspace(0.0, 1.0, fi)
    return y


def pitch_shift(x: np.ndarray, ratio: float) -> np.ndarray:
    """Natural Foley varispeed pitch/time shift (ratio < 1 = deeper & heavier)."""
    if abs(ratio - 1.0) < 1e-4 or len(x) < 16:
        return x.copy()
    new_len = max(16, int(round(len(x) / ratio)))
    # Smooth polyphase resampling with rational approximation (precision 0.5%)
    up = max(1, int(round(200 / ratio)))
    down = 200
    g = math.gcd(up, down)
    y = signal.resample_poly(x, up // g, down // g)
    return y[:new_len] if len(y) >= new_len else np.pad(y, (0, new_len - len(y)))


def hpf(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, hz / (SR * 0.5), btype="highpass", output="sos")
    return signal.sosfilt(sos, x)


def lpf(x: np.ndarray, hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, min(hz, SR * 0.48) / (SR * 0.5), btype="lowpass", output="sos")
    return signal.sosfilt(sos, x)


def bpf(x: np.ndarray, lo_hz: float, hi_hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, [lo_hz / (SR * 0.5), min(hi_hz, SR * 0.48) / (SR * 0.5)], btype="bandpass", output="sos")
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


def norm_peak(x: np.ndarray, target_db: float = -3.0) -> np.ndarray:
    pk = float(np.max(np.abs(x)) + 1e-12)
    return x * ((10.0 ** (target_db / 20.0)) / pk)


def norm_active_rms(x: np.ndarray, target_rms_db: float = -18.0, max_gain_db: float = 24.0) -> np.ndarray:
    """Normalize by active-segment RMS (samples within 22 dB of peak) so high-crest wood/rock transients
    are NEVER drowned out by low-crest sub-bass booms!"""
    pk = float(np.max(np.abs(x)) + 1e-12)
    mask = np.abs(x) >= pk * 0.08
    if np.count_nonzero(mask) < 64:
        rms = float(np.sqrt(np.mean(x * x)) + 1e-12)
    else:
        rms = float(np.sqrt(np.mean(x[mask] ** 2)) + 1e-12)
    cur_db = 20.0 * math.log10(rms)
    gain_db = min(max_gain_db, target_rms_db - cur_db)
    y = x * (10.0 ** (gain_db / 20.0))
    # Prevent extreme transient spikes (> +3 dB) before bus summing via gentle soft knee
    pk2 = float(np.max(np.abs(y)) + 1e-12)
    if pk2 > 1.25:
        y = np.tanh(y / 1.25) * 1.25
    return y


def db(g: float) -> float:
    return 10.0 ** (g / 20.0)


def apply_bell_env(x: np.ndarray, peak_pos: float = 0.45, attack_pow: float = 1.6, decay_pow: float = 2.0) -> np.ndarray:
    n = len(x)
    t = np.linspace(0.0, 1.0, n)
    env = np.where(
        t <= peak_pos,
        np.power(np.clip(t / max(peak_pos, 1e-4), 0.0, 1.0), attack_pow),
        np.power(np.clip((1.0 - t) / max(1.0 - peak_pos, 1e-4), 0.0, 1.0), decay_pow),
    )
    return x * env


def mine_early_reflections(x: np.ndarray, wet_db: float = -18.0) -> np.ndarray:
    """Short underground mine stone-wall early reflections (14–68 ms) to glue Foley layers naturally."""
    taps = [(0.014, 0.55), (0.023, -0.42), (0.037, 0.32), (0.051, -0.22), (0.068, 0.14)]
    pad = int(0.09 * SR)
    wet = np.zeros(len(x) + pad, dtype=np.float64)
    src = lpf(hpf(x, 120.0), 3800.0)
    for dt, g in taps:
        off = int(round(dt * SR))
        wet[off : off + len(src)] += src * g
    dry = np.pad(x, (0, pad))
    return dry + wet * db(wet_db)


def mix_layers(layers, total_dur_s: float = None, cave_wet_db: float = None,
               mud_cut_db: float = -2.0, drive: float = 1.18, ceil_db: float = -1.5,
               trim_start: bool = True, end_fade_ms: float = 25.0) -> np.ndarray:
    """Mix (offset_s, signal, gain_db) tuples with studio mastering chain."""
    max_end = 0
    for off_s, sig, _ in layers:
        end = int(round(off_s * SR)) + len(sig)
        if end > max_end:
            max_end = end
    if total_dur_s is not None:
        n_out = max(1, int(round(total_dur_s * SR)))
    else:
        n_out = max_end
    buf = np.zeros(max(n_out, max_end), dtype=np.float64)
    for off_s, sig, g_db in layers:
        i0 = max(0, int(round(off_s * SR)))
        buf[i0 : i0 + len(sig)] += sig * db(g_db)
    y = buf[:n_out].copy()

    # Optional subtle mine tunnel early reflections
    if cave_wet_db is not None:
        y = mine_early_reflections(y, wet_db=cave_wet_db)
        if total_dur_s is not None and len(y) > n_out:
            y = y[:n_out]

    # Clean sub-rumble DC protection (28 Hz HPF) + subtle mud carve around 280 Hz
    y = hpf(y, 28.0, order=2)
    if abs(mud_cut_db) > 0.05:
        y = biquad_peaking(y, 270.0, 1.1, mud_cut_db)

    # Trim dead leading silence to crisp onset if requested
    if trim_start:
        y = trim_lead(y, thresh_ratio=0.04, back_ms=2.0)

    # Gentle analog soft-clipping for tactile transient glue + normalize to ceil_db
    y = norm_peak(y, target_db=-1.0)
    if drive > 1.0:
        y = np.tanh(y * drive) / math.tanh(drive)
    y = norm_peak(y, target_db=ceil_db)

    # Smooth tail fade-out
    fo = min(len(y) // 3, int(round(end_fade_ms * 0.001 * SR)))
    if fo > 1:
        y[-fo:] *= np.linspace(1.0, 0.0, fo)
    return y.astype(np.float32)


def analyze(x: np.ndarray, sr: int = SR):
    dur = len(x) / sr
    pk = float(np.max(np.abs(x)) + 1e-9)
    rms = float(np.sqrt(np.mean(x * x)) + 1e-9)
    above = np.where(np.abs(x) >= pk * 0.08)[0]
    lead_ms = float(above[0] / sr * 1000.0) if len(above) else dur * 1000.0
    nfft = 1 << int(np.ceil(np.log2(max(2048, min(len(x), 131072)))))
    spec = np.abs(np.fft.rfft(x[:nfft] * np.hanning(min(len(x), nfft)), n=nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    tot = float(spec.sum() + 1e-12)
    return {
        "dur_s": round(dur, 2),
        "lead_ms": round(lead_ms, 1),
        "pk_db": round(20 * math.log10(pk), 1),
        "rms_db": round(20 * math.log10(rms), 1),
        "crest_db": round(20 * math.log10(pk / rms), 1),
        "cent_hz": int((freqs * spec).sum() / tot),
        "sub": round(float(spec[(freqs >= 20) & (freqs < 100)].sum() / tot * 100.0), 1),
        "lo": round(float(spec[(freqs >= 100) & (freqs < 400)].sum() / tot * 100.0), 1),
        "mid": round(float(spec[(freqs >= 400) & (freqs < 2000)].sum() / tot * 100.0), 1),
        "hi": round(float(spec[(freqs >= 2000) & (freqs < 16000)].sum() / tot * 100.0), 1),
    }


def build_all():
    # Helper shorthand to grab trimmed ACTIVE-RMS normalized source (balanced perceptual loudness!)
    def S(key, t0=0.0, t1=None, pitch=1.0, do_trim=True, fi=1.5, fo=18.0):
        x = load_src(key)
        if t0 > 0.0 or t1 is not None:
            x = slice_s(x, t0, t1, fade_in_ms=fi, fade_out_ms=fo)
        if do_trim:
            x = trim_lead(x, thresh_ratio=0.05, back_ms=1.5)
        if abs(pitch - 1.0) > 1e-3:
            x = pitch_shift(x, pitch)
        return norm_active_rms(x, target_rms_db=-18.0)

    def F(sig):
        """Re-normalize a filtered layer by active RMS so HPF/LPF layers enter the mix at honest loudness."""
        return norm_active_rms(sig, target_rms_db=-18.0)

    recipes = {}

    # =========================================================================
    # 01_guard_hit: Heavy weapon striking thick solid oak mine support beam
    #   Target balance: crisp unmistakable oak crack (mid+hi 45-65%) + dense log body (lo 20-35%) + tight punch (sub 10-22%)
    # =========================================================================
    recipes["01_guard_hit"] = [
        (
            "A",
            "实心巨橡木硬顶 (Crisp Solid Oak Knock)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("ebs_tree_chop_1", 0.0, 0.36, pitch=0.86), 240.0)), 4.5),
                    (0.000, F(bpf(S("fgs_axe_chop_tree", 0.27, 0.68, pitch=0.88), 200.0, 4800.0)), 1.5),
                    (0.002, F(bpf(S("ebs_building_destruct", 0.0, 0.28, pitch=1.08), 320.0, 4500.0)), -3.5),
                    (0.001, F(bpf(S("buckler_oak_hit_raw", 0.02, 0.36, pitch=0.92), 140.0, 1200.0)), -4.5),
                    (0.000, F(lpf(S("buckler_bash_hit", 0.0, 0.24, pitch=0.96), 180.0)), -12.5),
                ],
                total_dur_s=0.40, cave_wet_db=None, mud_cut_db=-2.0, drive=1.22,
            ),
        ),
        (
            "B",
            "厚木+铁刃咬木 (Oak + Subtle Steel Bite)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("ebs_tree_chop_2", 0.0, 0.38, pitch=0.90), 240.0)), 1.5),
                    (0.000, S("buckler_wood_parry", 0.0, 0.42, pitch=0.86), 0.0),
                    (0.001, F(bpf(S("fgs_axe_chop_tree", 1.15, 1.54, pitch=0.84), 160.0, 3200.0)), -1.5),
                    (0.000, F(lpf(S("ff_wood01", 0.0, 0.22, pitch=0.85), 210.0)), -7.5),
                    (0.000, F(hpf(S("melee_block2", 0.0, 0.20, pitch=0.95), 2800.0)), -12.5),
                ],
                total_dur_s=0.42, cave_wet_db=None, mud_cut_db=-2.0, drive=1.24,
            ),
        ),
        (
            "C",
            "沉重厚梁硬吃 (Heavy Dense Timber Block)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("ebs_tree_chop_3", 0.0, 0.38, pitch=0.78), 220.0)), 4.5),
                    (0.000, F(bpf(S("fgs_axe_chop_tree", 0.27, 0.68, pitch=0.78), 160.0, 3400.0)), 0.5),
                    (0.001, F(bpf(S("buckler_brace", 0.0, 0.34, pitch=0.88), 120.0, 1200.0)), -4.0),
                    (0.000, F(lpf(S("ff_wood03", 0.0, 0.24, pitch=0.86), 190.0)), -9.5),
                ],
                total_dur_s=0.40, cave_wet_db=None, mud_cut_db=-2.5, drive=1.22,
            ),
        ),
        (
            "D",
            "干脆劈木硬撞 (Dry Crisp Timber Hit)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("ebs_tree_chop_4", 0.0, 0.36, pitch=0.90), 240.0)), 3.0),
                    (0.000, F(bpf(S("ebs_building_build", 0.0, 0.32, pitch=0.86), 160.0, 3200.0)), -1.5),
                    (0.001, F(bpf(S("ebs_building_destruct", 0.0, 0.26, pitch=1.05), 350.0, 4800.0)), -3.0),
                    (0.000, F(lpf(S("buckler_bash_hit", 0.0, 0.24, pitch=0.98), 180.0)), -11.0),
                ],
                total_dur_s=0.38, cave_wet_db=None, mud_cut_db=-1.5, drive=1.20,
            ),
        ),
    ]

    # =========================================================================
    # 02_beam_break: Brute snapping a 2.4m thick oak support beam in half
    #   Zero dead wait (<12 ms creak start) -> explosive oak splinter + fiber rip -> halves drop
    # =========================================================================
    recipes["02_beam_break"] = [
        (
            "A",
            "三段式完整掰断 (Creak -> Explosive Oak Snap -> Halves Drop)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("siege_ballista_tension", 0.06, 0.45, pitch=0.82), 280.0)), -5.5),
                    (0.025, F(hpf(S("fgs_bow_tension", 0.04, 0.44, pitch=0.78), 340.0)), -6.5),
                    # Pre-crack stress split
                    (0.240, F(hpf(S("fgs_bone_crack", 0.01, 0.30, pitch=0.84), 600.0)), -2.5),
                    (0.265, F(hpf(S("ebs_tree_chop_1", 0.0, 0.38, pitch=0.82), 260.0)), -2.0),
                    # MAIN EXPLOSIVE TIMBER SNAP + FIBER TEAR
                    (0.365, S("ebs_building_destruct", 0.0, 0.63, pitch=0.80), 1.5),
                    (0.365, F(hpf(S("ebs_tree_chop_3", 0.0, 0.48, pitch=0.74), 240.0)), 1.0),
                    (0.370, F(bpf(S("buckler_guard_break1", 0.0, 0.68, pitch=0.86), 160.0, 3600.0)), -2.0),
                    (0.380, F(hpf(S("fgs_strip_bark", 0.24, 0.92, pitch=0.82), 500.0)), 0.0),
                    (0.365, F(lpf(S("siege_treb_impact", 0.0, 0.50, pitch=0.92), 160.0)), -7.5),
                    # Two broken halves clattering onto cave stone
                    (0.860, S("ff_wood01", 0.0, 0.23, pitch=0.84), -4.5),
                    (0.880, F(hpf(S("ff_gravel", 0.04, 0.42, pitch=0.92), 750.0)), -7.5),
                    (1.020, S("ff_wood03", 0.0, 0.28, pitch=0.78), -6.5),
                ],
                total_dur_s=1.58, cave_wet_db=-17.5, mud_cut_db=-2.5, drive=1.24, trim_start=True,
            ),
        ),
        (
            "B",
            "短蓄力雷霆崩断 (Fast Snappy Violent Oak Crack)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("fgs_bow_tension", 0.14, 0.36, pitch=0.84), 320.0)), -5.5),
                    (0.115, S("ebs_building_destruct", 0.0, 0.63, pitch=0.76), 1.5),
                    (0.115, F(hpf(S("ebs_tree_chop_2", 0.0, 0.45, pitch=0.76), 240.0)), 1.5),
                    (0.120, F(hpf(S("fgs_bone_crack", 0.20, 0.66, pitch=0.88), 550.0)), 0.0),
                    (0.125, F(bpf(S("buckler_guard_break2", 0.0, 0.52, pitch=0.86), 150.0, 3200.0)), -3.0),
                    (0.140, F(hpf(S("fgs_strip_bark", 0.42, 1.05, pitch=0.80), 480.0)), 0.0),
                    (0.115, F(lpf(S("wh_ground_impact", 0.0, 0.42, pitch=0.95), 160.0)), -8.0),
                    (0.640, S("ff_wood02", 0.0, 0.23, pitch=0.82), -5.0),
                    (0.670, F(hpf(S("ff_gravel", 0.04, 0.40, pitch=0.90), 800.0)), -8.0),
                ],
                total_dur_s=1.26, cave_wet_db=-18.0, mud_cut_db=-2.5, drive=1.26, trim_start=True,
            ),
        ),
        (
            "C",
            "粗壮老木慢撕炸裂 (Heavy Groan + Deep Fiber Rip)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("siege_treb_windup", 0.48, 0.90, pitch=0.78), 220.0, 3200.0)), -4.5),
                    (0.040, F(hpf(S("siege_ballista_tension", 0.05, 0.48, pitch=0.74), 300.0)), -5.5),
                    (0.280, F(hpf(S("fgs_axe_chop_tree", 0.27, 0.72, pitch=0.74), 200.0)), 0.0),
                    (0.365, S("ebs_building_destruct", 0.0, 0.63, pitch=0.72), 1.5),
                    (0.365, F(hpf(S("ebs_tree_chop_4", 0.0, 0.44, pitch=0.72), 260.0)), 1.0),
                    (0.375, F(hpf(S("fgs_strip_bark", 0.24, 1.12, pitch=0.76), 440.0)), 0.5),
                    (0.390, F(hpf(S("fgs_bone_crack", 0.01, 0.55, pitch=0.80), 550.0)), -1.5),
                    (0.365, F(lpf(S("siege_treb_impact", 0.0, 0.50, pitch=0.85), 160.0)), -7.5),
                    (0.960, F(lpf(S("ebs_door_close", 0.50, 0.95, pitch=0.84), 420.0)), -5.5),
                    (0.980, S("ff_wood01", 0.0, 0.23, pitch=0.80), -4.5),
                    (1.000, F(hpf(S("ff_gravel", 0.04, 0.44, pitch=0.88), 750.0)), -7.5),
                ],
                total_dur_s=1.68, cave_wet_db=-17.0, mud_cut_db=-2.5, drive=1.24, trim_start=True,
            ),
        ),
    ]

    # =========================================================================
    # 03_beam_thrust: Short punchy forward heavy timber thrust whoosh
    # =========================================================================
    recipes["03_beam_thrust"] = [
        (
            "A",
            "重木猛推破风 (Punchy Heavy Ram Whoosh)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("fgs_bow_tension", 0.04, 0.20, pitch=0.80), 340.0)), -11.0),
                    (0.010, S("wh_normal_swing", 0.0, 0.36, pitch=0.84, do_trim=False), 0.5),
                    (0.025, S("buckler_whoosh", 0.0, 0.29, pitch=0.86, do_trim=False), -1.5),
                    (0.015, F(hpf(S("fgs_sword_heavy", 0.04, 0.54, pitch=0.86, do_trim=False), 260.0)), -2.5),
                    (0.045, F(hpf(S("sword_attack", 0.04, 0.36, pitch=0.80, do_trim=False), 750.0)), -4.0),
                ],
                total_dur_s=0.55, cave_wet_db=-21.0, mud_cut_db=-2.0, drive=1.20,
            ),
        ),
        (
            "B",
            "利落疾推切风 (Snappy Aggressive Thrust)",
            lambda: mix_layers(
                [
                    (0.000, S("air_inspect2", 0.0, 0.46, pitch=0.86, do_trim=False), 0.0),
                    (0.010, F(lpf(S("quick_swing", 0.0, 0.36, pitch=0.86, do_trim=False), 480.0)), -4.5),
                    (0.020, S("buckler_whoosh", 0.0, 0.29, pitch=0.92, do_trim=False), -1.5),
                    (0.030, F(hpf(S("sword_attack", 0.04, 0.36, pitch=0.84, do_trim=False), 650.0)), -2.5),
                ],
                total_dur_s=0.48, cave_wet_db=-22.0, mud_cut_db=-1.5, drive=1.22,
            ),
        ),
        (
            "C",
            "攻城木桩惯性前顶 (Massive Timber Launch)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("siege_treb_release", 0.04, 0.62, pitch=1.04, do_trim=False), 70.0, 1800.0)), -1.5),
                    (0.035, S("wh_normal_swing", 0.0, 0.36, pitch=0.78, do_trim=False), 0.0),
                    (0.050, F(hpf(S("sword_attack", 0.04, 0.38, pitch=0.74, do_trim=False), 650.0)), -4.5),
                    (0.015, F(bpf(S("buckler_charge_launch", 0.04, 0.45, pitch=0.95, do_trim=False), 200.0, 1800.0)), -7.5),
                ],
                total_dur_s=0.64, cave_wet_db=-20.0, mud_cut_db=-2.5, drive=1.18,
            ),
        ),
    ]

    # =========================================================================
    # 04_beam_sweep: Wide, long, terrifying 180-deg massive timber arc sweep
    # =========================================================================
    def shaped_wind(t0: float, dur: float, peak_pos: float, lo: float, hi: float):
        w = slice_s(load_src("fgs_wind_storm"), t0, t0 + dur, fade_in_ms=30.0, fade_out_ms=80.0)
        w = bpf(w, lo, hi, order=2)
        w = apply_bell_env(w, peak_pos=peak_pos, attack_pow=1.7, decay_pow=2.0)
        return norm_active_rms(w, target_rms_db=-18.0)

    recipes["04_beam_sweep"] = [
        (
            "A",
            "巨木宽弧呼啸 (Wide Heavy Timber Sweep)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("siege_treb_windup", 0.48, 0.85, pitch=0.88), 260.0, 2800.0)), -8.0),
                    (0.040, F(bpf(S("air_inspect1", 0.02, 0.58, pitch=0.76, do_trim=False), 120.0, 1800.0)), -3.5),
                    (0.110, F(bpf(S("m66_sweep_swing", 0.24, 0.57, pitch=0.72, do_trim=False), 150.0, 2600.0)), 0.0),
                    (0.090, F(lpf(S("fgs_sword_overhead", 0.03, 0.94, pitch=0.80, do_trim=False), 400.0)), -4.0),
                    (0.130, shaped_wind(4.0, 0.90, peak_pos=0.40, lo=320.0, hi=2600.0), -1.0),
                    (0.240, F(hpf(S("sword_attack", 0.04, 0.52, pitch=0.68, do_trim=False), 700.0)), -5.5),
                ],
                total_dur_s=1.10, cave_wet_db=-19.0, mud_cut_db=-2.5, drive=1.18, trim_start=True,
            ),
        ),
        (
            "B",
            "重压低沉大横扫 (Colossal Low-End Arc)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("siege_treb_release", 0.03, 1.10, pitch=0.82, do_trim=False), 65.0, 1600.0)), -2.0),
                    (0.070, F(bpf(S("fgs_sword_heavy", 0.02, 0.82, pitch=0.68, do_trim=False), 110.0, 1800.0)), -1.5),
                    (0.130, S("wh_normal_swing", 0.0, 0.36, pitch=0.66, do_trim=False), -1.0),
                    (0.080, shaped_wind(11.5, 1.02, peak_pos=0.38, lo=280.0, hi=2400.0), -1.5),
                ],
                total_dur_s=1.20, cave_wet_db=-18.5, mud_cut_db=-3.0, drive=1.20, trim_start=True,
            ),
        ),
        (
            "C",
            "疾风撕裂长弧扫 (Fast Whip-Arc Sweep)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("m66_sweep_swing", 0.20, 0.57, pitch=0.82, do_trim=False), 160.0, 2800.0)), 0.0),
                    (0.030, F(hpf(S("sword_attack", 0.04, 0.62, pitch=0.68, do_trim=False), 520.0)), -1.5),
                    (0.000, F(lpf(S("wh_uppercut", 0.12, 0.80, pitch=1.02, do_trim=False), 240.0)), -5.5),
                    (0.050, shaped_wind(7.2, 0.78, peak_pos=0.35, lo=380.0, hi=3200.0), -2.5),
                ],
                total_dur_s=0.90, cave_wet_db=-20.0, mud_cut_db=-2.0, drive=1.22, trim_start=True,
            ),
        ),
    ]

    # =========================================================================
    # 05_fist_slam: Phase-2 enraged bare-fist ground smash
    #   Target balance: razor-sharp rock shatter & flying gravel (mid+hi 30-45%) + massive tight quake (sub+lo 55-70%)
    # =========================================================================
    recipes["05_fist_slam"] = [
        (
            "A",
            "爆岩地震拳 (Crisp Rock Shatter + Tight Sub Quake)",
            lambda: mix_layers(
                [
                    (0.000, F(hpf(S("fgs_pickaxe_hard_stone", 0.0, 0.42, pitch=0.84), 260.0)), 4.5),
                    (0.000, F(hpf(S("ebs_pickaxe_1", 0.0, 0.30, pitch=0.78), 1000.0)), 2.5),
                    (0.006, F(hpf(S("ebs_building_destruct", 0.0, 0.50, pitch=0.78), 260.0)), -1.0),
                    (0.000, F(lpf(S("wh_ground_impact", 0.0, 0.60, pitch=0.88), 200.0)), -6.5),
                    (0.002, F(bpf(S("m66_slam_impact", 0.0, 0.78, pitch=0.92), 65.0, 500.0)), -5.5),
                    (0.020, F(hpf(S("fgs_pickaxe_rock", 0.0, 0.74, pitch=0.86), 600.0)), 2.0),
                    (0.055, F(lpf(S("th_thunder1", 3.86, 4.95, pitch=0.92, do_trim=False), 200.0)), -10.0),
                ],
                total_dur_s=1.12, cave_wet_db=-16.5, mud_cut_db=-3.0, drive=1.26,
            ),
        ),
        (
            "B",
            "巨坑塌陷重砸 (Seismic Crater Boulder Smash)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("siege_treb_impact", 0.0, 1.00, pitch=0.88), 45.0, 1600.0)), -4.5),
                    (0.000, F(hpf(S("fgs_pickaxe_hard_stone", 0.0, 0.42, pitch=0.76), 280.0)), 4.5),
                    (0.000, F(hpf(S("ebs_pickaxe_3", 0.0, 0.30, pitch=0.74), 1100.0)), 2.5),
                    (0.008, F(hpf(S("ebs_building_destruct", 0.0, 0.55, pitch=0.72), 240.0)), -0.5),
                    (0.004, F(lpf(S("m14_trunk_slam", 0.52, 1.24, pitch=0.92, do_trim=False), 200.0)), -7.5),
                    (0.025, F(hpf(S("fgs_pickaxe_rock", 0.0, 0.76, pitch=0.80), 550.0)), 2.5),
                    (0.050, F(hpf(S("ff_gravel", 0.04, 0.45, pitch=0.90), 850.0)), -3.0),
                    (0.060, F(lpf(S("th_thunder2", 3.94, 5.15, pitch=0.90, do_trim=False), 190.0)), -9.5),
                ],
                total_dur_s=1.24, cave_wet_db=-16.0, mud_cut_db=-3.0, drive=1.26,
            ),
        ),
        (
            "C",
            "干脆狂暴重拳砸地 (Tight Punchy Combat Slam)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("heque_jump_impact", 0.0, 0.78, pitch=0.92), 65.0, 1600.0)), -3.5),
                    (0.000, F(lpf(S("wh_ground_impact", 0.0, 0.58, pitch=0.94), 190.0)), -6.5),
                    (0.000, F(hpf(S("fgs_pickaxe_hard_stone", 0.0, 0.42, pitch=0.90), 260.0)), 4.5),
                    (0.000, F(hpf(S("ebs_pickaxe_4", 0.0, 0.34, pitch=0.82), 1100.0)), 2.5),
                    (0.018, F(hpf(S("fgs_pickaxe_rock", 0.0, 0.62, pitch=0.92), 650.0)), 1.5),
                    (0.010, F(hpf(S("ebs_building_destruct", 0.0, 0.45, pitch=0.84), 300.0)), -1.5),
                ],
                total_dur_s=0.90, cave_wet_db=-17.5, mud_cut_db=-2.5, drive=1.28,
            ),
        ),
    ]

    # =========================================================================
    # 07_charge_aoe_impact: Parryable 5m Battering-Ram Charge AOE Shockwave
    #   Distinct from 05: timber battering-ram crunch + expanding 5m shockwave boom + flying mine gravel
    # =========================================================================
    recipes["07_charge_aoe_impact"] = [
        (
            "A",
            "攻城槌重撞+5m震荡波 (Battering Ram + 5m Shockwave)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("buckler_charge_imp1", 0.0, 0.84, pitch=0.86), 50.0, 1200.0)), -3.5),
                    (0.000, F(hpf(S("ebs_tree_chop_2", 0.0, 0.40, pitch=0.76), 280.0)), 4.5),
                    (0.006, F(hpf(S("ebs_building_destruct", 0.0, 0.60, pitch=0.82), 220.0)), 1.5),
                    (0.015, F(bpf(S("buckler_shockwave", 0.0, 0.64, pitch=0.80), 65.0, 1800.0)), -1.5),
                    (0.015, F(lpf(S("siege_treb_impact", 0.0, 0.96, pitch=0.86), 170.0)), -6.5),
                    (0.025, F(hpf(S("fgs_pickaxe_rock", 0.0, 0.68, pitch=0.86), 800.0)), 0.5),
                    (0.055, F(lpf(S("th_thunder3", 5.76, 7.00, pitch=0.90, do_trim=False), 190.0)), -9.0),
                ],
                total_dur_s=1.28, cave_wet_db=-16.0, mud_cut_db=-3.0, drive=1.28,
            ),
        ),
        (
            "B",
            "震撼气浪爆裂冲击 (Concussive Blast Wave)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("buckler_shockwave", 0.0, 0.64, pitch=0.76), 60.0, 2000.0)), 0.0),
                    (0.000, F(bpf(S("m66_sweep_impact", 0.0, 0.24, pitch=0.84), 80.0, 1800.0)), -2.0),
                    (0.000, F(hpf(S("fgs_pickaxe_hard_stone", 0.0, 0.42, pitch=0.82), 650.0)), 3.5),
                    (0.008, F(hpf(S("ebs_building_destruct", 0.0, 0.60, pitch=0.78), 260.0)), 1.0),
                    (0.010, F(lpf(S("wh_ground_impact", 0.0, 0.65, pitch=0.84), 170.0)), -6.0),
                    (0.022, F(hpf(S("fgs_pickaxe_rock", 0.0, 0.64, pitch=0.84), 750.0)), 0.5),
                    (0.050, F(lpf(S("th_thunder1", 3.86, 5.15, pitch=0.88, do_trim=False), 200.0)), -8.5),
                ],
                total_dur_s=1.35, cave_wet_db=-15.5, mud_cut_db=-3.0, drive=1.26,
            ),
        ),
        (
            "C",
            "干脆巨木顶撞爆碎 (Tight Heavy Timber Ram)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("buckler_charge_imp1", 0.0, 0.80, pitch=0.90), 55.0, 1200.0)), -3.5),
                    (0.000, F(hpf(S("buckler_guard_break1", 0.0, 0.70, pitch=0.84), 240.0)), 1.5),
                    (0.000, F(hpf(S("ebs_tree_chop_4", 0.0, 0.38, pitch=0.80), 280.0)), 4.0),
                    (0.015, F(bpf(S("buckler_shockwave", 0.0, 0.64, pitch=0.88), 70.0, 1800.0)), -2.5),
                    (0.022, F(hpf(S("ff_gravel", 0.04, 0.45, pitch=0.90), 800.0)), -2.0),
                ],
                total_dur_s=1.06, cave_wet_db=-17.0, mud_cut_db=-2.5, drive=1.26,
            ),
        ),
    ]

    # =========================================================================
    # 08_heavy_step: 350kg giant miner boot stomping mine stone/gravel (4 clean variants!)
    # =========================================================================
    recipes["08_heavy_step"] = [
        (
            "A",
            "重靴踏碎石 #1 (Heavy Boot + Gravel L)",
            lambda: mix_layers(
                [
                    (0.000, S("sc_step_dirt1", 0.0, 0.30, pitch=0.82), 0.5),
                    (0.000, F(lpf(S("m66_foot_l", 0.0, 0.27, pitch=0.92), 200.0)), -4.0),
                    (0.006, F(hpf(S("ff_gravel", 0.04, 0.28, pitch=0.90), 1200.0)), -6.5),
                    (0.010, F(hpf(S("arm_walk1", 0.0, 0.22, pitch=0.92), 1700.0)), -16.5),
                ],
                total_dur_s=0.30, cave_wet_db=None, mud_cut_db=-1.5, drive=1.18, end_fade_ms=25.0,
            ),
        ),
        (
            "B",
            "重靴踏岩石 #2 (Heavy Boot + Stone R)",
            lambda: mix_layers(
                [
                    (0.000, S("sc_step_dirt2", 0.0, 0.29, pitch=0.80), 0.5),
                    (0.000, F(lpf(S("m66_foot_r", 0.0, 0.28, pitch=0.90), 200.0)), -4.5),
                    (0.002, F(hpf(S("ff_stone01", 0.0, 0.18, pitch=0.84), 800.0)), -5.5),
                    (0.012, F(hpf(S("arm_walk2", 0.0, 0.22, pitch=0.90), 1700.0)), -16.5),
                ],
                total_dur_s=0.29, cave_wet_db=None, mud_cut_db=-1.5, drive=1.18, end_fade_ms=25.0,
            ),
        ),
        (
            "C",
            "沉闷重踏 #3 (Deep Weighted Stomp)",
            lambda: mix_layers(
                [
                    (0.000, S("sc_step_dirt3", 0.0, 0.28, pitch=0.78), 0.5),
                    (0.000, F(lpf(S("ff_wood01", 0.0, 0.23, pitch=0.84), 190.0)), -4.5),
                    (0.006, F(hpf(S("ff_gravel", 0.16, 0.40, pitch=0.88), 1300.0)), -6.5),
                ],
                total_dur_s=0.28, cave_wet_db=None, mud_cut_db=-2.0, drive=1.18, end_fade_ms=25.0,
            ),
        ),
        (
            "D",
            "冲刺猛踏 #4 (Heavy Charge Boot + Grit)",
            lambda: mix_layers(
                [
                    (0.000, S("sc_step_dirt5", 0.0, 0.30, pitch=0.84), 0.5),
                    (0.000, F(lpf(S("m66_foot_l", 0.0, 0.27, pitch=0.86), 210.0)), -3.5),
                    (0.002, F(hpf(S("ff_stone01", 0.0, 0.18, pitch=0.88), 900.0)), -5.5),
                    (0.010, F(hpf(S("arm_run1", 0.0, 0.24, pitch=0.92), 1600.0)), -15.5),
                ],
                total_dur_s=0.31, cave_wet_db=None, mud_cut_db=-1.5, drive=1.20, end_fade_ms=25.0,
            ),
        ),
    ]

    # =========================================================================
    # 09_death: Giant miner dying groan/rattle -> stagger -> massive 350kg collapse + beam clatter
    # =========================================================================
    recipes["09_death"] = [
        (
            "A",
            "喉鸣断气 + 踉跄跪倒 + 躯体横梁重摔 (Full Collapse Narrative)",
            lambda: mix_layers(
                [
                    (0.000, F(biquad_lowshelf(S("fgs_groan_low", 0.0, 0.88, pitch=0.74), 200.0, 2.5)), 0.5),
                    (0.060, F(bpf(S("fgs_death_rattle", 0.0, 0.86, pitch=0.76), 280.0, 4000.0)), -3.0),
                    (0.020, F(lpf(S("m66_death", 0.04, 1.30, pitch=0.92, do_trim=False), 520.0)), -7.5),
                    # Stagger knee-drop onto cave gravel
                    (0.620, S("sc_step_dirt4", 0.0, 0.34, pitch=0.78), -3.5),
                    (0.630, F(hpf(S("arm_land1", 0.0, 0.32, pitch=0.88), 900.0)), -10.5),
                    # Massive 350kg torso hitting mine floor
                    (0.980, S("m66_land", 0.0, 0.65, pitch=0.84), 0.5),
                    (0.985, F(bpf(S("door_push", 0.08, 0.60, pitch=0.82), 80.0, 600.0)), -3.0),
                    (0.980, F(lpf(S("siege_treb_impact", 0.0, 0.60, pitch=0.90), 160.0)), -6.5),
                    (1.000, F(hpf(S("ff_gravel", 0.04, 0.48, pitch=0.88), 750.0)), -4.5),
                    # Heavy wooden beam & miner gear clattering down right after body
                    (1.160, S("ff_wood03", 0.0, 0.28, pitch=0.82), -4.0),
                    (1.175, F(hpf(S("ebs_building_destruct", 0.0, 0.42, pitch=0.88), 350.0)), -6.5),
                    (1.190, F(hpf(S("arm_land2", 0.0, 0.32, pitch=0.84), 1000.0)), -12.0),
                ],
                total_dur_s=2.05, cave_wet_db=-17.0, mud_cut_db=-2.5, drive=1.20, trim_start=True,
            ),
        ),
        (
            "B",
            "粗哑断气闷吼 + 干脆轰然扑倒 (Brutal Direct Collapse)",
            lambda: mix_layers(
                [
                    (0.000, S("fgs_orc_grunt", 0.0, 0.27, pitch=0.68), 0.0),
                    (0.160, S("fgs_groan_med", 0.0, 0.90, pitch=0.70), 0.0),
                    (0.240, F(bpf(S("fgs_death_rattle", 0.0, 0.85, pitch=0.72), 280.0, 3800.0)), -4.0),
                    (0.120, F(lpf(S("foreman_death", 0.24, 1.35, pitch=0.92, do_trim=False), 420.0)), -8.5),
                    (0.840, S("m66_land", 0.0, 0.65, pitch=0.80), 0.5),
                    (0.840, F(lpf(S("wh_ground_impact", 0.0, 0.62, pitch=0.86), 170.0)), -5.5),
                    (0.845, S("sc_step_dirt6", 0.0, 0.45, pitch=0.76), -2.5),
                    (0.865, F(hpf(S("ff_gravel", 0.04, 0.46, pitch=0.86), 750.0)), -4.0),
                    (1.030, S("ff_wood01", 0.0, 0.23, pitch=0.80), -4.5),
                    (1.190, S("ff_wood02", 0.0, 0.23, pitch=0.84), -8.0),
                ],
                total_dur_s=1.88, cave_wet_db=-17.5, mud_cut_db=-2.5, drive=1.22, trim_start=True,
            ),
        ),
        (
            "C",
            "深沉长吼衰竭倒塌 (Deep Hollow Giant Fall)",
            lambda: mix_layers(
                [
                    (0.000, F(bpf(S("m66_death", 0.04, 1.55, pitch=0.86, do_trim=False), 90.0, 1400.0)), -2.5),
                    (0.040, F(biquad_lowshelf(S("fgs_groan_low", 0.0, 0.88, pitch=0.70), 200.0, 2.5)), 0.0),
                    (0.200, F(bpf(S("fgs_death_rattle", 0.10, 0.86, pitch=0.74, do_trim=False), 300.0, 3600.0)), -5.0),
                    (0.760, S("sc_step_dirt1", 0.0, 0.34, pitch=0.74), -4.5),
                    (1.140, S("m66_land", 0.0, 0.65, pitch=0.78), 0.5),
                    (1.140, F(lpf(S("ebs_door_close", 0.50, 0.96, pitch=0.82, do_trim=False), 320.0)), -5.5),
                    (1.155, F(hpf(S("ff_gravel", 0.04, 0.48, pitch=0.86), 750.0)), -4.5),
                    (1.310, S("ff_wood03", 0.0, 0.28, pitch=0.78), -4.5),
                ],
                total_dur_s=2.24, cave_wet_db=-16.5, mud_cut_db=-2.5, drive=1.20, trim_start=True,
            ),
        ),
    ]

    manifest = {"version": "V3_RealLibLayered", "categories": {}, "showcase_order": []}
    gap_strip = np.zeros(int(0.65 * SR), dtype=np.float32)
    gap_show = np.zeros(int(0.75 * SR), dtype=np.float32)

    all_cats = [
        "01_guard_hit",
        "02_beam_break",
        "03_beam_thrust",
        "04_beam_sweep",
        "05_fist_slam",
        "06_charge_roar",
        "07_charge_aoe_impact",
        "08_heavy_step",
        "09_death",
    ]

    showcase_chunks = []
    show_t = 0.0

    for cat in all_cats:
        cdir = os.path.join(OUT_DIR, cat)
        os.makedirs(cdir, exist_ok=True)
        cat_info = {"preview_strip": "", "recommended": "A", "candidates": []}

        if cat == "06_charge_roar":
            # User-approved locked V2 candidate!
            out_wav = os.path.join(cdir, "06_charge_roar_A_LOCKED_V2.wav")
            shutil.copy2(V2_ROAR_LOCKED, out_wav)
            y, sr0 = sf.read(out_wav, dtype="float32")
            if y.ndim > 1:
                y = y.mean(axis=1)
            m = analyze(y, sr0)
            cat_info["preview_strip"] = out_wav
            cat_info["candidates"].append({
                "code": "A",
                "label": "已锁定 V2 冲撞怒吼 (User Approved)",
                "file": out_wav,
                "strip_start_s": 0.0,
                **m,
            })
            manifest["categories"][cat] = cat_info
            manifest["showcase_order"].append({
                "category": cat, "code": "A", "start_s": round(show_t, 2), "dur_s": m["dur_s"], "file": out_wav
            })
            showcase_chunks.append(y)
            showcase_chunks.append(gap_show)
            show_t += len(y) / SR + 0.75
            continue

        strip_chunks = []
        strip_t = 0.0
        first_y = None
        first_file = None
        first_m = None

        for code, label, fn in recipes[cat]:
            y = fn()
            out_wav = os.path.join(cdir, f"{cat}_{code}_RealV3.wav")
            sf.write(out_wav, y, SR, subtype="PCM_24")
            m = analyze(y, SR)
            cat_info["candidates"].append({
                "code": code,
                "label": label,
                "file": out_wav,
                "strip_start_s": round(strip_t, 2),
                **m,
            })
            strip_chunks.append(y)
            strip_chunks.append(gap_strip)
            strip_t += len(y) / SR + 0.65
            if first_y is None:
                first_y = y
                first_file = out_wav
                first_m = m

        strip_path = os.path.join(OUT_DIR, f"PREVIEW_{cat}.wav")
        strip_audio = np.concatenate(strip_chunks[:-1])
        sf.write(strip_path, strip_audio, SR, subtype="PCM_24")
        cat_info["preview_strip"] = strip_path
        manifest["categories"][cat] = cat_info

        manifest["showcase_order"].append({
            "category": cat, "code": "A", "start_s": round(show_t, 2), "dur_s": first_m["dur_s"], "file": first_file
        })
        showcase_chunks.append(first_y)
        showcase_chunks.append(gap_show)
        show_t += len(first_y) / SR + 0.75

    # Also build a dedicated 4-step walking rhythm cadence demo for 08_heavy_step!
    step_files = [c["file"] for c in manifest["categories"]["08_heavy_step"]["candidates"]]
    cadence_buf = np.zeros(int(2.6 * SR), dtype=np.float32)
    step_times = [0.00, 0.56, 1.12, 1.68]
    for st, sf_path in zip(step_times, step_files):
        sy, _ = sf.read(sf_path, dtype="float32")
        i0 = int(round(st * SR))
        cadence_buf[i0 : i0 + len(sy)] += sy
    cadence_path = os.path.join(OUT_DIR, "PREVIEW_08_heavy_step_WALK_CADENCE.wav")
    sf.write(cadence_path, np.clip(cadence_buf, -0.95, 0.95), SR, subtype="PCM_24")
    manifest["step_cadence_wav"] = cadence_path

    showcase_path = os.path.join(OUT_DIR, "PREVIEW_ALL_9_V3_REALLIB.wav")
    sf.write(showcase_path, np.concatenate(showcase_chunks[:-1]), SR, subtype="PCM_24")
    manifest["showcase_wav"] = showcase_path

    mpath = os.path.join(OUT_DIR, "v3_audition_manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"V3_REAL_LIB_DONE! Showcase={showcase_path} ({len(np.concatenate(showcase_chunks[:-1]))/SR:.1f}s)")
    print(f"{'CAT':22s} {'C':2s} {'START':>5s} {'DUR':>5s} {'LEAD':>5s} {'CREST':>5s} {'CENT':>5s} {'SUB':>5s} {'LO':>5s} {'MID':>5s} {'HI':>5s}  LABEL")
    for cat in all_cats:
        for c in manifest["categories"][cat]["candidates"]:
            print(
                f"{cat:22s} {c['code']:2s} {c['strip_start_s']:5.2f} {c['dur_s']:5.2f} {c['lead_ms']:5.1f} "
                f"{c['crest_db']:5.1f} {c['cent_hz']:5d} {c['sub']:5.1f} {c['lo']:5.1f} {c['mid']:5.1f} {c['hi']:5.1f}  {c['label']}"
            )


if __name__ == "__main__":
    build_all()
