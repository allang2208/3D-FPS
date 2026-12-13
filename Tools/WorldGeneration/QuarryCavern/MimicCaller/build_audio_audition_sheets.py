"""Build continuous 4-variant A/B audition strips (`PREVIEW_*.wav`) and a unified objective metrics
report for all `mimicCaller` audio candidate batches under F:/FPSGAMEData/ArtProduction/SourceAssets/...
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

DEFAULT_OUT_ROOT = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller/Audio/V2_Emotion_20261213"
)
TARGET_SR = 48000


def resample_to_48k_mono(y: np.ndarray, sr: int) -> np.ndarray:
    if y.ndim > 1:
        y = np.mean(y, axis=1)
    y = y.astype(np.float32)
    if sr != TARGET_SR and y.size > 0:
        g = math.gcd(int(sr), TARGET_SR)
        y = signal.resample_poly(y, TARGET_SR // g, int(sr) // g).astype(np.float32)
    return y


def metrics(y: np.ndarray, sr: int) -> dict:
    dur = round(y.size / float(sr), 2)
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    rms = float(np.sqrt(np.mean(y * y))) if y.size else 0.0
    peak_db = round(20.0 * math.log10(max(peak, 1e-7)), 1)
    rms_db = round(20.0 * math.log10(max(rms, 1e-7)), 1)
    thresh = peak * (10.0 ** (-40.0 / 20.0)) if peak > 1e-6 else 1.0
    idx = np.flatnonzero(np.abs(y) >= thresh)
    lead_ms = round(1000.0 * int(idx[0]) / sr, 1) if idx.size else 0.0
    freqs, psd = signal.welch(y, fs=sr, nperseg=min(2048, max(256, y.size)))
    hf = round(float(np.sum(psd[freqs >= 3000.0])) / (float(np.sum(psd)) + 1e-12), 2)
    return {
        "dur_s": dur,
        "peak_db": peak_db,
        "rms_db": rms_db,
        "lead_ms": lead_ms,
        "hf3k": hf,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-root", default=str(DEFAULT_OUT_ROOT))
    args = ap.parse_args()
    out_root = Path(args.out_root)
    report = {}
    gap = np.zeros(int(TARGET_SR * 0.70), dtype=np.float32)
    # Soft 880 Hz 40 ms marker beep at -24 dBFS between takes in preview strip
    t_beep = np.arange(int(TARGET_SR * 0.04), dtype=np.float32) / float(TARGET_SR)
    beep = (0.04 * np.sin(2.0 * math.pi * 880.0 * t_beep) * np.hanning(t_beep.size)).astype(np.float32)

    for sub in sorted(out_root.iterdir()):
        if not sub.is_dir():
            continue
        cand_dir = sub / "Candidates"
        if not cand_dir.is_dir():
            continue
        wavs = sorted(cand_dir.glob("*.wav"))
        if not wavs:
            continue
        rows = []
        parts = []
        hashes = []
        for idx, w in enumerate(wavs, start=1):
            y, sr = sf.read(str(w), dtype="float32")
            m = metrics(y if y.ndim == 1 else np.mean(y, axis=1), sr)
            mono = resample_to_48k_mono(y, sr)
            # Fingerprint first 1s RMS vector to detect duplicate-seed collapse
            hashes.append(round(float(np.mean(np.abs(mono[: min(mono.size, TARGET_SR)]))), 5))
            rows.append({"idx": idx, "file": w.name, "sr": sr, "ch": 1 if y.ndim == 1 else y.shape[1], **m})
            parts.append(beep)
            parts.append(np.zeros(int(TARGET_SR * 0.12), dtype=np.float32))
            parts.append(mono)
            parts.append(gap)

        for old in sub.glob("PREVIEW_*.wav"):
            old.unlink()
        prefix = re.sub(r"(_v\d+|_\d+_s\d+)$", "", wavs[0].stem)
        preview_path = sub / f"PREVIEW_{prefix}_4Variants.wav"
        sf.write(str(preview_path), np.concatenate(parts), TARGET_SR, subtype="PCM_24")

        distinct = len(set(hashes))
        report[sub.name] = {
            "count": len(rows),
            "distinct_variants": distinct,
            "preview": str(preview_path),
            "variants": rows,
        }

    out_json = out_root / "audition_metrics_summary.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in report.items():
        print(f"=== {k} ({v['count']} takes, distinct={v['distinct_variants']}) -> {Path(v['preview']).name} ===")
        for r in v["variants"]:
            print(
                f"  #{r['idx']} {r['file']} | {r['dur_s']}s | {r['sr']}Hz {r['ch']}ch | "
                f"Peak {r['peak_db']}dB | RMS {r['rms_db']}dB | Lead {r['lead_ms']}ms | HF>3k {r['hf3k']}"
            )


if __name__ == "__main__":
    main()
