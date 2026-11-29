"""Reproducible layer-mixing & envelope preparation for FireTornado20261128 audio.

Implements the user-approved candidate selections and layered combinations:
  - Cast: fire_tornado_cast_mm_03_s403.wav (shaped to clean 1.80s punch + smooth handoff)
  - Loop: fire_tornado_loop_mm_01_s501.wav (deep vortex body) + fire_tornado_loop_mm_02_s502.wav (blazing flame crackle)
  - End : fire_tornado_end_01_s301.wav (heavy vortex collapse) + fire_tornado_end_mm_03_s603.wav (aligned ember/exhale tail)

Outputs 48 kHz float32/PCM24 mono intermediates under Mixed/ to be finalized by
Tools/AudioPipeline/master_audio.py (48 kHz / 24-bit PCM + seamless loop fold + RMS/peak norm).
"""

from __future__ import annotations

import hashlib
import json
from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
BASE = Path(__file__).resolve().parent
MIXED_DIR = BASE / "Mixed"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_mono_48k(path: Path) -> np.ndarray:
    data, orig_sr = sf.read(str(path), always_2d=True)
    mono = data.mean(axis=1).astype(np.float64)
    mono -= np.mean(mono)
    if orig_sr != SR:
        d = gcd(orig_sr, SR)
        mono = signal.resample_poly(mono, SR // d, orig_sr // d).astype(np.float64)
    return mono


def filt_sos(x: np.ndarray, cutoff: float, btype: str, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, cutoff, btype=btype, fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x)


def high_shelf_boost(x: np.ndarray, cutoff_hz: float, boost_db: float) -> np.ndarray:
    hi = filt_sos(x, cutoff_hz, "highpass", order=2)
    gain = float(10.0 ** (boost_db / 20.0)) - 1.0
    return x + hi * gain


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x * x))) if len(x) else 0.0


def normalize_rms(x: np.ndarray, target: float = 0.15) -> np.ndarray:
    r = rms(x)
    return x * (target / r) if r > 1e-8 else x


def cos_fade_in(n: int) -> np.ndarray:
    return np.sin(np.linspace(0.0, np.pi * 0.5, n, dtype=np.float64)) ** 2


def cos_fade_out(n: int) -> np.ndarray:
    return np.cos(np.linspace(0.0, np.pi * 0.5, n, dtype=np.float64)) ** 2


def save_mix(x: np.ndarray, name: str) -> dict:
    MIXED_DIR.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak > 0.92:
        x = x * (0.90 / peak)
    out = MIXED_DIR / name
    sf.write(str(out), x.astype(np.float32), SR, subtype="PCM_24")
    f, psd = signal.welch(x, fs=SR, nperseg=2048)
    tot = psd.sum() + 1e-12
    return {
        "file": str(out),
        "sha256": sha256_file(out),
        "duration_sec": round(len(x) / SR, 4),
        "rms_dbfs": round(20.0 * np.log10(max(rms(x), 1e-9)), 2),
        "peak_dbfs": round(20.0 * np.log10(max(float(np.max(np.abs(x))), 1e-9)), 2),
        "bands_pct": {
            "sub_30_150": round(float(100.0 * psd[(f >= 30) & (f < 150)].sum() / tot), 1),
            "low_150_500": round(float(100.0 * psd[(f >= 150) & (f < 500)].sum() / tot), 1),
            "mid_500_2000": round(float(100.0 * psd[(f >= 500) & (f < 2000)].sum() / tot), 1),
            "hi_2000_plus": round(float(100.0 * psd[f >= 2000].sum() / tot), 1),
        },
    }


def main() -> None:
    cast_src = BASE / "Cast_MM" / "Candidates" / "fire_tornado_cast_mm_03_s403.wav"
    loop_low_src = BASE / "Loop_MM" / "Candidates" / "fire_tornado_loop_mm_01_s501.wav"
    loop_hi_src = BASE / "Loop_MM" / "Candidates" / "fire_tornado_loop_mm_02_s502.wav"
    end_body_src = BASE / "End" / "Candidates" / "fire_tornado_end_01_s301.wav"
    end_tail_src = BASE / "End_MM" / "Candidates" / "fire_tornado_end_mm_03_s603.wav"

    # 1. CAST: keep punchy 0.0..1.85s launch burst with natural 0.50s tail fade so it hands off cleanly into Loop.
    cast = load_mono_48k(cast_src)
    cast = filt_sos(cast, 40.0, "highpass", order=2)
    cast = high_shelf_boost(cast, 2000.0, 1.5)
    cast_len = min(len(cast), int(round(1.85 * SR)))
    cast = cast[:cast_len].copy()
    fo = int(round(0.50 * SR))
    cast[-fo:] *= cos_fade_out(fo)
    cast_meta = save_mix(cast, "fire_tornado_cast_prepared.wav")

    # 2. LOOP: trim steady bodies (exclude s501 end dip >6.95s & s502 softer start <0.90s),
    #    frequency-split complementary blend: s501 deep vortex body + s502 blazing crackle/flames.
    s501 = load_mono_48k(loop_low_src)[int(round(0.15 * SR)) : int(round(6.95 * SR))]
    s502 = load_mono_48k(loop_hi_src)[int(round(0.90 * SR)) : int(round(7.70 * SR))]
    n_loop = min(len(s501), len(s502))
    s501 = s501[:n_loop]
    s502 = s502[:n_loop]

    body = filt_sos(filt_sos(s501, 45.0, "highpass", 2), 1400.0, "lowpass", 2)
    flame = filt_sos(s502, 280.0, "highpass", 2)
    flame = high_shelf_boost(flame, 2200.0, 2.2)

    body = normalize_rms(body, 0.14)
    flame = normalize_rms(flame, 0.125)  # ~-1.0 dB relative to vortex body for clear flame crackle + roar
    loop_mix = body + flame
    loop_meta = save_mix(loop_mix, "fire_tornado_loop_prepared.wav")

    # 3. END: align s301 heavy collapse (0.0..1.95s) + s603 ember exhale (0.55..2.50s),
    #    apply progressive dissipation curve so wind collapses early while hot embers hiss out naturally.
    s301 = load_mono_48k(end_body_src)
    s603 = load_mono_48k(end_tail_src)[int(round(0.55 * SR)) :]
    n_end = min(len(s301), len(s603), int(round(1.95 * SR)))
    s301 = s301[:n_end]
    s603 = s603[:n_end]

    collapse = filt_sos(filt_sos(s301, 45.0, "highpass", 2), 1000.0, "lowpass", 2)
    collapse = normalize_rms(collapse, 0.14)
    # Collapse wind holds brief momentum (0..0.30s) then smoothly drops to 0 by 1.55s
    env_c = np.ones(n_end, dtype=np.float64)
    c_start = int(round(0.30 * SR))
    c_end = min(n_end, int(round(1.55 * SR)))
    env_c[c_start:c_end] = cos_fade_out(c_end - c_start)
    env_c[c_end:] = 0.0
    collapse *= env_c

    ember = filt_sos(s603, 220.0, "highpass", 2)
    ember = high_shelf_boost(ember, 1800.0, 2.5)
    ember = normalize_rms(ember, 0.125)
    # Ember/exhale swells quickly (0..0.06s) then fades gently all the way to 1.95s
    env_e = np.ones(n_end, dtype=np.float64)
    e_in = int(round(0.06 * SR))
    e_drop = int(round(0.55 * SR))
    env_e[:e_in] = cos_fade_in(e_in)
    env_e[e_drop:] = cos_fade_out(n_end - e_drop)
    ember *= env_e

    end_mix = collapse + ember
    end_meta = save_mix(end_mix, "fire_tornado_end_prepared.wav")

    manifest = {
        "schema_version": 1,
        "recipe": "FireTornado20261128 AudioR1 user-approved layered mix",
        "sources": {
            "cast": [str(cast_src)],
            "loop": [str(loop_low_src), str(loop_hi_src)],
            "end": [str(end_body_src), str(end_tail_src)],
        },
        "outputs": {
            "cast": cast_meta,
            "loop": loop_meta,
            "end": end_meta,
        },
    }
    (BASE / "mix_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest["outputs"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
