"""Generate 3 shortened metallic-blade-vibrato (颤音) variations of SP_01 for user audition.

Source: SwordParry/Candidates/sword_parry_01_s1128.wav (Colab MMAudio, MIT, 44.1 kHz).
Preserves the exact crisp 0-20 ms cold-steel clash transient while adding physical steel-blade
vibrato + harmonic mode beating (颤音) on the ringing tail and tightening total duration to 0.65-0.78 s.
"""
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "CuratedCandidates"
OUT_DIR.mkdir(parents=True, exist_ok=True)
SR = 44100


def load_sp01_base() -> np.ndarray:
    data, sr = sf.read(str(ROOT / "SwordParry" / "Candidates" / "sword_parry_01_s1128.wav"), always_2d=True)
    x = data.mean(axis=1).astype(np.float64)
    if sr != SR:
        x = signal.resample_poly(x, SR, sr)
    # Trim leading silence
    pk = float(np.max(np.abs(x))) + 1e-12
    above = np.flatnonzero(np.abs(x) >= pk * (10.0 ** (-34.0 / 20.0)))
    onset = int(above[0]) if len(above) else 0
    x = x[max(0, onset - int(0.0015 * SR)):]
    sos = signal.butter(2, 45.0, btype="highpass", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def pitch_vibrato_resample(x: np.ndarray, rate_hz: float, depth_cents: float, ramp_start_s: float = 0.015, ramp_dur_s: float = 0.045) -> np.ndarray:
    """Apply smooth instantaneous pitch vibrato (FM) via cubic/linear fractional time-warping."""
    n = len(x)
    t = np.arange(n, dtype=np.float64) / SR
    env = np.clip((t - ramp_start_s) / max(ramp_dur_s, 1e-4), 0.0, 1.0)
    env = env * env * (3.0 - 2.0 * env)  # smoothstep
    # Instantaneous playback speed ratio = 2^(cents/1200)
    cents = depth_cents * env * np.sin(2.0 * np.pi * rate_hz * t)
    speed = 2.0 ** (cents / 1200.0)
    idx = np.cumsum(speed) - speed[0]
    idx = np.clip(idx, 0.0, n - 1.0001)
    i0 = np.floor(idx).astype(np.int64)
    frac = idx - i0
    # 4-point Hermite interpolation for clean high-frequency metallic shimmer without aliasing
    im1 = np.clip(i0 - 1, 0, n - 1)
    i1 = np.clip(i0 + 1, 0, n - 1)
    i2 = np.clip(i0 + 2, 0, n - 1)
    xm1, x0, x1, x2 = x[im1], x[i0], x[i1], x[i2]
    c0 = x0
    c1 = 0.5 * (x1 - xm1)
    c2 = xm1 - 2.5 * x0 + 2.0 * x1 - 0.5 * x2
    c3 = 0.5 * (x2 - xm1) + 1.5 * (x0 - x1)
    return ((c3 * frac + c2) * frac + c1) * frac + c0


def pitch_shift_fixed(x: np.ndarray, cents: float) -> np.ndarray:
    ratio = 2.0 ** (cents / 1200.0)
    n = len(x)
    idx = np.arange(n, dtype=np.float64) * ratio
    valid = idx < (n - 1.0001)
    out = np.zeros(n, dtype=np.float64)
    iv = idx[valid]
    i0 = np.floor(iv).astype(np.int64)
    frac = iv - i0
    out[valid] = x[i0] * (1.0 - frac) + x[i0 + 1] * frac
    return out


def craft_variant(
    base: np.ndarray,
    dur_s: float,
    vib_rate_hz: float,
    vib_depth_cents: float,
    trem_rate_hz: float,
    trem_depth: float,
    detune_cents: float,
    detune_gain_db: float,
    decay_tau_s: float,
    tail_fade_s: float,
) -> np.ndarray:
    n = min(len(base), int(round(dur_s * SR)))
    x = base[:n].copy()
    t = np.arange(n, dtype=np.float64) / SR

    # Split impact attack (<22ms) vs ringing metallic tail so attack stays razor-sharp
    tail_mask = np.clip((t - 0.014) / 0.032, 0.0, 1.0)
    tail_mask = tail_mask * tail_mask * (3.0 - 2.0 * tail_mask)

    # 1. Pitch vibrato (blade flexing) on high metallic ring
    x_vib = pitch_vibrato_resample(x, rate_hz=vib_rate_hz, depth_cents=vib_depth_cents, ramp_start_s=0.014, ramp_dur_s=0.035)
    # 2. Slight detuned steel overtone mode beating (natural cold-steel shimmer flutter)
    x_det_hi = pitch_shift_fixed(x_vib, +detune_cents)
    x_det_lo = pitch_shift_fixed(x_vib, -detune_cents * 0.85)
    sos_ring = signal.butter(2, 1600.0, btype="highpass", fs=SR, output="sos")
    shimmer = signal.sosfilt(sos_ring, 0.55 * x_det_hi + 0.45 * x_det_lo) * tail_mask

    g_det = 10.0 ** (detune_gain_db / 20.0)
    y = x_vib + g_det * shimmer

    # 3. Amplitude flutter (metallic beating tremolo on tail)
    # Gently accelerates flutter slightly over tail like a vibrating steel blade settling
    phase = 2.0 * np.pi * (trem_rate_hz * t + 2.5 * t * t)
    trem = 1.0 - trem_depth * tail_mask * (0.5 - 0.5 * np.cos(phase))
    y = y * trem

    # 4. Tighten overall envelope to match requested shorter duration smoothly
    # Keep first 70ms at full punch, then gentle exponential tighten + smooth cosine fade-out
    decay_t = np.maximum(0.0, t - 0.065)
    env_decay = np.exp(-decay_t / decay_tau_s)
    y = y * env_decay

    head_n = max(1, int(round(0.001 * SR)))
    y[:head_n] *= np.linspace(0.0, 1.0, head_n)
    fade_n = min(n, max(1, int(round(tail_fade_s * SR))))
    y[-fade_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_n)))

    # Normalize to -1.5 dBFS
    pk = float(np.max(np.abs(y))) + 1e-12
    y = y * (10.0 ** (-1.5 / 20.0) / pk)
    return y


def main():
    base = load_sp01_base()
    specs = [
        dict(
            id="SP_01_V1",
            desc="紧凑细腻冷钢颤音（0.70 s，自然剑身微颤 + 清脆拍频，最贴近写实冷钢）",
            dur_s=0.70, vib_rate_hz=15.0, vib_depth_cents=16.0,
            trem_rate_hz=16.0, trem_depth=0.34, detune_cents=14.0, detune_gain_db=-9.5,
            decay_tau_s=0.42, tail_fade_s=0.14,
        ),
        dict(
            id="SP_01_V2",
            desc="鲜明高张力弹反颤鸣（0.74 s，颤音更明显、金属泛音震颤辨识度更强）",
            dur_s=0.74, vib_rate_hz=18.5, vib_depth_cents=26.0,
            trem_rate_hz=19.5, trem_depth=0.52, detune_cents=20.0, detune_gain_db=-6.5,
            decay_tau_s=0.46, tail_fade_s=0.15,
        ),
        dict(
            id="SP_01_V3",
            desc="极速干脆短颤弹反（0.60 s，收得最短最利落，带紧促金属高频抖颤）",
            dur_s=0.60, vib_rate_hz=21.0, vib_depth_cents=22.0,
            trem_rate_hz=22.0, trem_depth=0.46, detune_cents=18.0, detune_gain_db=-7.5,
            decay_tau_s=0.32, tail_fade_s=0.12,
        ),
    ]

    waves = []
    out_meta = []
    for sp in specs:
        y = craft_variant(
            base,
            dur_s=sp["dur_s"], vib_rate_hz=sp["vib_rate_hz"], vib_depth_cents=sp["vib_depth_cents"],
            trem_rate_hz=sp["trem_rate_hz"], trem_depth=sp["trem_depth"],
            detune_cents=sp["detune_cents"], detune_gain_db=sp["detune_gain_db"],
            decay_tau_s=sp["decay_tau_s"], tail_fade_s=sp["tail_fade_s"],
        )
        p = OUT_DIR / f"{sp['id']}.wav"
        sf.write(str(p), y, SR, subtype="PCM_24")
        rms = 20.0 * np.log10(float(np.sqrt(np.mean(y * y))) + 1e-12)
        pk = 20.0 * np.log10(float(np.max(np.abs(y))) + 1e-12)
        print(f"  {sp['id']}: dur={len(y)/SR:.2f}s peak={pk:.2f}dB rms={rms:.2f}dB  {sp['desc']}")
        waves.append(y)
        out_meta.append(dict(id=sp["id"], path=str(p), duration_sec=round(len(y)/SR, 3), rms_dbfs=round(rms, 2), desc=sp["desc"]))

    gap = np.zeros(int(round(0.85 * SR)), dtype=np.float64)
    strip = np.concatenate([waves[0], gap, waves[1], gap, waves[2]])
    strip_p = ROOT / "PREVIEW_SP01_Vibrato_3.wav"
    sf.write(str(strip_p), strip, SR, subtype="PCM_24")
    print(f"  -> PREVIEW: {strip_p} ({len(strip)/SR:.2f}s)")
    (ROOT / "sp01_vibrato_manifest.json").write_text(json.dumps(out_meta, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
