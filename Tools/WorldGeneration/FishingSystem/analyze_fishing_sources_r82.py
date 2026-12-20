"""Analyze SNR, frequency bands, active segments, and click cadence across all R82 CC0 real fishing recordings."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy.signal import butter, sosfilt

SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R82_RealisticAudio_20261220\Sources")
DW_WATER = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RevolverCaseDrop_20261219\Audio")
SR = 48000


def load_mono(path: Path) -> np.ndarray:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    res = subprocess.run(
        [ff, "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "pipe:1"],
        check=True, capture_output=True,
    )
    return np.frombuffer(res.stdout, dtype="<f4").astype(np.float64)


def band_energy_pct(x: np.ndarray) -> tuple[float, float, float, float]:
    n = len(x)
    if n < 64:
        return (0.0, 0.0, 0.0, 0.0)
    spec = np.abs(np.fft.rfft(x * np.hanning(n))) ** 2
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    tot = float(np.sum(spec)) + 1e-18
    sub = float(np.sum(spec[freqs < 120.0])) / tot * 100.0
    lo  = float(np.sum(spec[(freqs >= 120.0) & (freqs < 500.0)])) / tot * 100.0
    mid = float(np.sum(spec[(freqs >= 500.0) & (freqs < 3000.0)])) / tot * 100.0
    hi  = float(np.sum(spec[freqs >= 3000.0])) / tot * 100.0
    return (round(sub, 1), round(lo, 1), round(mid, 1), round(hi, 1))


def find_bursts(x: np.ndarray, hop_s: float = 0.05, thresh_rel_db: float = -22.0, min_dur: float = 0.15):
    hop = int(hop_s * SR)
    n_f = max(1, len(x) // hop)
    rms_f = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(n_f)])
    pk = float(np.max(rms_f)) + 1e-9
    nf = float(np.percentile(rms_f, 15)) + 1e-9
    snr_db = 20.0 * np.log10(pk / nf)
    thr = max(pk * (10.0 ** (thresh_rel_db / 20.0)), nf * 2.5)
    active = rms_f > thr
    segs = []
    i = 0
    while i < n_f:
        if active[i]:
            j = i
            while j < n_f and (active[j] or (j + 2 < n_f and np.any(active[j:j + 3]))):
                j += 1
            t0, t1 = i * hop_s, j * hop_s
            if t1 - t0 >= min_dur:
                seg_x = x[int(t0 * SR):int(t1 * SR)]
                segs.append((round(t0, 2), round(t1, 2), round(20.0 * np.log10(np.sqrt(np.mean(seg_x ** 2)) + 1e-9), 1), band_energy_pct(seg_x)))
            i = j
        else:
            i += 1
    return round(snr_db, 1), segs


def main():
    files = sorted(SRC_DIR.glob("*_hq.mp3"))
    for p in files:
        if "164742" in p.name:
            continue
        x = load_mono(p)
        snr, segs = find_bursts(x)
        top_segs = sorted(segs, key=lambda s: (s[2] + 3.0 * min(s[1] - s[0], 3.0)), reverse=True)[:5]
        print(f"\n[{p.name}] dur={len(x)/SR:.2f}s | SNR={snr:4.1f}dB | bands(Sub/Lo/Mid/Hi)={band_energy_pct(x)} | bursts={len(segs)}")
        for t0, t1, rdb, b in top_segs:
            print(f"   seg {t0:5.2f}s..{t1:5.2f}s (len={t1-t0:4.2f}s) | rms={rdb:5.1f}dB | Sub/Lo/Mid/Hi={b}")

    print("\n--- LOCAL LOSSLESS WATER DROPS ---")
    for p in sorted(DW_WATER.glob("*water*.wav"))[:4]:
        x = load_mono(p)
        snr, segs = find_bursts(x, hop_s=0.02, min_dur=0.06)
        print(f"[{p.name}] dur={len(x)/SR:.2f}s | SNR={snr:4.1f}dB | bands={band_energy_pct(x)}")


if __name__ == "__main__":
    main()
