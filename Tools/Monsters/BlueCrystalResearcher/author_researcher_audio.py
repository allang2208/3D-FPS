"""Synthesize 5x 48kHz / 24-bit mono mastered SFX WAVs for BlueCrystalResearcher (V1_20261208).

Output directory (F drive per WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalResearcher/Audio/Master48k/

Clips:
  1. S_CrystalResearcher_NeedleCharge.wav  (1.05 s) — Harmonic sapphire choir hum + delicate crystalline chimes
  2. S_CrystalResearcher_NeedleFire.wav    (0.55 s) — Crisp crystalline lash + supersonic quartz zip
  3. S_CrystalResearcher_VeinErupt.wav     (1.20 s) — Subterranean basalt crack + cascading crystal spike eruption
  4. S_CrystalResearcher_ResonancePulse.wav(1.35 s) — Deep uncanny crystal-head mind-control drone + harmonic ring wave
  5. S_CrystalResearcher_DeathShatter.wav  (1.50 s) — Head monolith catastrophic shatter + cascading shards & slump
"""
from __future__ import annotations

from pathlib import Path
import struct
import numpy as np

SR = 48000
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\Audio\Master48k")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def write_wav_24bit_mono(path: Path, sig: np.ndarray, sr: int = SR):
    sig = np.asarray(sig, dtype=np.float64)
    # Soft-clip + -1.5 dBFS peak mastering
    sig = np.tanh(sig * 1.15)
    pk = np.max(np.abs(sig)) + 1e-12
    sig = sig * (0.84 / pk)
    # Short anti-click fade in/out
    fade = min(240, len(sig) // 10)
    sig[:fade] *= np.linspace(0.0, 1.0, fade)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)

    ints = np.clip(np.round(sig * 8388607.0), -8388608, 8388607).astype(np.int32)
    b = bytearray()
    for v in ints:
        if v < 0:
            v += 1 << 24
        b.append(v & 0xFF)
        b.append((v >> 8) & 0xFF)
        b.append((v >> 16) & 0xFF)
    data = bytes(b)
    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + len(data)))
        f.write(b"WAVE")
        f.write(b"fmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 1, sr, sr * 3, 3, 24))
        f.write(b"data")
        f.write(struct.pack("<I", len(data)))
        f.write(data)
    print(f"[AUDIO] Wrote {path.name} ({len(sig)/sr:.2f}s, 48kHz/24-bit)")


def bandpass_fft(x: np.ndarray, f_lo: float, f_hi: float, sr: int = SR) -> np.ndarray:
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    spec = np.fft.rfft(x)
    mask = (freqs >= f_lo) & (freqs <= f_hi)
    # Smooth skirt
    spec *= mask.astype(np.float64)
    return np.fft.irfft(spec, n=n)


def chime_burst(t: np.ndarray, t0: float, freqs, decay: float, amp: float) -> np.ndarray:
    dt = t - t0
    m = dt >= 0.0
    out = np.zeros_like(t)
    dt_m = dt[m]
    env = np.exp(-dt_m / decay) * (1.0 - np.exp(-dt_m / 0.0025))
    s = np.zeros_like(dt_m)
    for i, f in enumerate(freqs):
        s += np.sin(2.0 * np.pi * f * dt_m) * (0.68 ** i)
    out[m] = s * env * amp
    return out


def make_needle_charge():
    dur = 1.05
    t = np.linspace(0.0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(101)
    # Rising glass-harp harmonic chord (cold sapphire resonance)
    swell = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.4
    pitch_rise = 1.0 + 0.14 * (t / dur) ** 1.8
    phase = lambda f: 2.0 * np.pi * np.cumsum(f * pitch_rise) / SR
    sig = (
        0.35 * np.sin(phase(293.66))
        + 0.28 * np.sin(phase(440.0))
        + 0.22 * np.sin(phase(659.25))
        + 0.18 * np.sin(phase(1318.5))
        + 0.12 * np.sin(phase(2217.5))
    ) * swell
    # 3 staggered crystalline alignment pings as the 3 needles materialize!
    sig += chime_burst(t, 0.14, [1760, 2637, 4186], 0.16, 0.34)
    sig += chime_burst(t, 0.34, [2093, 3136, 4698], 0.16, 0.38)
    sig += chime_burst(t, 0.56, [2489, 3729, 5274], 0.22, 0.44)
    shimmer = bandpass_fft(rng.standard_normal(len(t)), 2800, 7200) * swell * 0.14
    write_wav_24bit_mono(OUT_DIR / "S_CrystalResearcher_NeedleCharge.wav", sig + shimmer)


def make_needle_fire():
    dur = 0.55
    t = np.linspace(0.0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(202)
    # Razor crystal snap + downward whistling sapphire dart
    f_sweep = 3600.0 * np.exp(-t * 6.5) + 520.0
    ph = 2.0 * np.pi * np.cumsum(f_sweep) / SR
    zip_s = np.sin(ph) * np.exp(-t / 0.13) * 0.55
    snap = bandpass_fft(rng.standard_normal(len(t)), 1400, 9500) * np.exp(-t / 0.032) * 1.15
    ring = chime_burst(t, 0.002, [1975, 3136, 5120], 0.14, 0.45)
    thump = np.sin(2.0 * np.pi * (160.0 * np.exp(-t * 14.0) + 55.0) * t) * np.exp(-t / 0.065) * 0.50
    write_wav_24bit_mono(OUT_DIR / "S_CrystalResearcher_NeedleFire.wav", zip_s + snap + ring + thump)


def make_vein_erupt():
    dur = 1.20
    t = np.linspace(0.0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(303)
    noise = rng.standard_normal(len(t))
    # Deep subterranean rock crack rumble
    rumble = bandpass_fft(noise, 38, 190) * np.exp(-t / 0.55) * (1.0 - np.exp(-t / 0.015)) * 1.35
    grit   = bandpass_fft(noise, 320, 2600) * np.exp(-t / 0.32) * 0.65
    # Cascading sharp sapphire spike eruptions (5 overlapping crystal bursts!)
    sig = rumble + grit
    for idx, t0 in enumerate((0.02, 0.09, 0.17, 0.26, 0.38)):
        f0 = 1380 + idx * 290
        sig += chime_burst(t, t0, [f0, f0 * 1.49, f0 * 2.31, f0 * 3.12], 0.18, 0.46)
        # Sharp basalt fracture transient
        dt = np.maximum(0.0, t - t0)
        sig += bandpass_fft(rng.standard_normal(len(t)), 1800, 8200) * (t >= t0) * np.exp(-dt / 0.028) * 0.48
    write_wav_24bit_mono(OUT_DIR / "S_CrystalResearcher_VeinErupt.wav", sig)


def make_resonance_pulse():
    dur = 1.35
    t = np.linspace(0.0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(404)
    # Eerie crystal-head low-frequency psychic pulse + crystalline bell shockwave
    sub_f = 92.0 * np.exp(-t * 1.4) + 46.0
    sub = np.sin(2.0 * np.pi * np.cumsum(sub_f) / SR) * np.exp(-t / 0.62) * (1.0 - np.exp(-t / 0.02)) * 0.85
    # Beating harmonic choir dissonance (mind-control tinnitus tone!)
    env = np.exp(-t / 0.72) * (1.0 - np.exp(-t / 0.04))
    wobble = 1.0 + 0.018 * np.sin(2.0 * np.pi * 6.5 * t)
    choir = (
        0.32 * np.sin(2.0 * np.pi * 311.13 * t * wobble)
        + 0.30 * np.sin(2.0 * np.pi * 315.80 * t)
        + 0.24 * np.sin(2.0 * np.pi * 622.25 * t)
        + 0.22 * np.sin(2.0 * np.pi * 1244.5 * t)
        + 0.18 * np.sin(2.0 * np.pi * 2489.0 * t * (1.0 - 0.04 * t))
    ) * env
    whoosh = bandpass_fft(rng.standard_normal(len(t)), 500, 3200) * np.exp(-((t - 0.18) / 0.16) ** 2) * 0.55
    write_wav_24bit_mono(OUT_DIR / "S_CrystalResearcher_ResonancePulse.wav", sub + choir + whoosh)


def make_death_shatter():
    dur = 1.50
    t = np.linspace(0.0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(505)
    # Catastrophic crystal monolith head detonation at t=0.05s + cascading shard clatter + body thud at t=0.78s
    n1 = rng.standard_normal(len(t))
    blast = bandpass_fft(n1, 55, 280) * np.exp(-np.maximum(0, t - 0.04) / 0.22) * (t >= 0.04) * 1.15
    shatter = bandpass_fft(n1, 2200, 12000) * np.exp(-np.maximum(0, t - 0.04) / 0.14) * (t >= 0.04) * 1.05
    sig = blast + shatter
    # 18 twinkling crystal debris shards hitting stone floor across 0.12s .. 1.25s
    for k in range(18):
        t0 = 0.06 + rng.uniform(0.0, 1.12)
        bf = rng.uniform(1600.0, 4800.0)
        sig += chime_burst(t, t0, [bf, bf * 1.62, bf * 2.47], rng.uniform(0.04, 0.13), rng.uniform(0.12, 0.34))
    # Heavy limp body collapse thud on cavern stone at t=0.76s
    dt_b = np.maximum(0.0, t - 0.76)
    thud = (
        np.sin(2.0 * np.pi * (88.0 * np.exp(-dt_b * 18.0) + 36.0) * dt_b) * np.exp(-dt_b / 0.11) * (t >= 0.76) * 0.85
        + bandpass_fft(rng.standard_normal(len(t)), 90, 420) * np.exp(-dt_b / 0.09) * (t >= 0.76) * 0.45
    )
    write_wav_24bit_mono(OUT_DIR / "S_CrystalResearcher_DeathShatter.wav", sig + thud)


def main():
    make_needle_charge()
    make_needle_fire()
    make_vein_erupt()
    make_resonance_pulse()
    make_death_shatter()
    print(f"[AUDIO] All 5x 48kHz/24-bit WAVs written to {OUT_DIR}")


if __name__ == "__main__":
    main()
