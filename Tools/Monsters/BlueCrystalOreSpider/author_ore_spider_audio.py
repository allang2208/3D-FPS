"""Procedural 48kHz / 24-bit Mono Crystal-Rock SFX Synthesizer for Blue Crystal Ore Spider.

Generates 3 original copyright-free game audio masters (no third-party samples) in:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalOreSpider/Audio/Master48k/
    - S_OreSpider_CrystalRip.wav     (0.65s: stony fracture snap + high quartz crystalline chime)
    - S_OreSpider_CrystalImpact.wav  (1.25s: heavy rock slam thud + crisp shattering sapphire shards)
    - S_OreSpider_DeathShatter.wav   (2.10s: deep boulder collapse + cascading crystal rubble bounce)
"""
from __future__ import annotations

import json
import math
import struct
import wave
from pathlib import Path

import numpy as np

SR = 48000
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\Audio\Master48k")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def write_wav24_mono(path: Path, samples: np.ndarray, target_peak_db: float = -1.5):
    x = samples.astype(np.float64)
    x -= np.mean(x)
    peak = np.max(np.abs(x)) + 1e-12
    gain = (10.0 ** (target_peak_db / 20.0)) / peak
    x = np.clip(x * gain, -0.999, 0.999)
    # 24-bit signed little-endian PCM
    ints = np.round(x * 8388607.0).astype(np.int32)
    raw = bytearray(len(ints) * 3)
    b = ints.tobytes()
    # Copy lowest 3 bytes of each int32
    raw[0::3] = b[0::4]
    raw[1::3] = b[1::4]
    raw[2::3] = b[2::4]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(SR)
        wf.writeframes(bytes(raw))


def modal_chime(n: int, rng: np.random.Generator, freqs, decay_s, delay_s: float = 0.0, amp: float = 1.0):
    out = np.zeros(n, dtype=np.float64)
    i0 = int(delay_s * SR)
    if i0 >= n:
        return out
    t = np.arange(n - i0, dtype=np.float64) / SR
    sig = np.zeros_like(t)
    for f, d in zip(freqs, decay_s):
        ph = rng.uniform(0.0, math.tau)
        env = np.exp(-t / max(0.004, d)) * (1.0 - np.exp(-t / 0.0012))
        sig += np.sin(math.tau * f * t + ph) * env
    out[i0:] = sig * amp / max(1, len(freqs))
    return out


def bandpass_noise(n: int, rng: np.random.Generator, f_lo: float, f_hi: float):
    wn = rng.standard_normal(n)
    spec = np.fft.rfft(wn)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    mask = ((freqs >= f_lo) & (freqs <= f_hi)).astype(np.float64)
    # Soft rolloff
    return np.fft.irfft(spec * mask, n=n)


def build_all_sfx():
    rng = np.random.default_rng(20261207)

    # 1. Crystal Rip (0.65s)
    n1 = int(0.65 * SR)
    t1 = np.arange(n1) / SR
    crack_env = np.exp(-t1 / 0.045) * (1.0 - np.exp(-t1 / 0.0015))
    grit = bandpass_noise(n1, rng, 400, 4800) * crack_env * 0.75
    snap = bandpass_noise(n1, rng, 2200, 9500) * np.exp(-np.maximum(0.0, t1 - 0.035) / 0.025) * (t1 >= 0.035) * 0.90
    chime = modal_chime(n1, rng, [1840, 2670, 3920, 5410, 7180], [0.22, 0.18, 0.14, 0.10, 0.07], 0.03, 0.72)
    chime += modal_chime(n1, rng, [2290, 3410, 4890], [0.16, 0.12, 0.08], 0.14, 0.35)
    s1 = grit + snap + chime
    s1 *= np.minimum(1.0, (0.65 - t1) / 0.06)
    write_wav24_mono(OUT_DIR / "S_OreSpider_CrystalRip.wav", s1)

    # 2. Crystal Impact / Slam Shatter (1.25s)
    n2 = int(1.25 * SR)
    t2 = np.arange(n2) / SR
    sub_freq = 92.0 * np.exp(-t2 * 7.5) + 34.0
    sub_ph = np.cumsum(math.tau * sub_freq / SR)
    thud = np.sin(sub_ph) * np.exp(-t2 / 0.18) * (1.0 - np.exp(-t2 / 0.003)) * 1.15
    rock_crunch = bandpass_noise(n2, rng, 140, 2800) * np.exp(-t2 / 0.14) * 0.85
    shatter_hi = bandpass_noise(n2, rng, 3200, 12500) * np.exp(-t2 / 0.09) * 0.70
    shards = np.zeros(n2, dtype=np.float64)
    for k in range(14):
        dly = rng.uniform(0.01, 0.58)
        f0 = rng.uniform(1600, 5200)
        shards += modal_chime(n2, rng, [f0, f0 * 1.49, f0 * 2.13], [0.14, 0.10, 0.06], dly, rng.uniform(0.18, 0.45))
    s2 = thud + rock_crunch + shatter_hi + shards * 0.55
    s2 *= np.minimum(1.0, (1.25 - t2) / 0.12)
    write_wav24_mono(OUT_DIR / "S_OreSpider_CrystalImpact.wav", s2)

    # 3. Death Shatter Collapse (2.10s)
    n3 = int(2.10 * SR)
    t3 = np.arange(n3) / SR
    rumble = bandpass_noise(n3, rng, 45, 420) * np.exp(-t3 / 0.62) * (1.0 - np.exp(-t3 / 0.02)) * 1.05
    heavy_drop = np.sin(np.cumsum(math.tau * (75.0 * np.exp(-t3 * 4.2) + 28.0) / SR)) * np.exp(-t3 / 0.30) * 0.95
    cascade = np.zeros(n3, dtype=np.float64)
    for k in range(36):
        dly = rng.uniform(0.04, 1.45)
        atten = math.exp(-dly * 1.1)
        f0 = rng.uniform(1100, 5800)
        cascade += modal_chime(n3, rng, [f0, f0 * 1.38, f0 * 1.94], [0.18, 0.12, 0.07], dly, atten * rng.uniform(0.15, 0.42))
        # Stone clack accompanying crystal chunk bounce
        i0 = int(dly * SR)
        clen = min(n3 - i0, int(0.05 * SR))
        if clen > 10:
            tc = np.arange(clen) / SR
            cascade[i0:i0+clen] += bandpass_noise(clen, rng, 350, 2400) * np.exp(-tc / 0.015) * atten * 0.25
    s3 = rumble + heavy_drop + cascade * 0.52
    s3 *= np.minimum(1.0, (2.10 - t3) / 0.20)
    write_wav24_mono(OUT_DIR / "S_OreSpider_DeathShatter.wav", s3)

    prov = {
        "feature": "BlueCrystalOreSpider_Audio_V1",
        "method": "Original procedural modal synthesis (48kHz / 24-bit Mono PCM, zero third-party samples)",
        "files": [
            "S_OreSpider_CrystalRip.wav",
            "S_OreSpider_CrystalImpact.wav",
            "S_OreSpider_DeathShatter.wav",
        ],
    }
    (OUT_DIR.parent / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[AUDIO] Synthesized 3x 48kHz/24-bit Mono crystal SFX in", OUT_DIR)


if __name__ == "__main__":
    build_all_sfx()
