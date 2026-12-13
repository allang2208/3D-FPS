"""Step 1b: Synthesize a realistic 48kHz / 24-bit crystalline resonance chime WAV
for A762 Amethyst Energy System magazine-seat energy conduction (S_A762Amethyst_ReloadChime.wav).
Combines a subtle precision mechanical crystal-lock transient with pure quartz/amethyst inharmonic
ringing partials (zero cartoon synth beep, clean -2.0 dBTP peak headroom).
"""
import math
import wave
from pathlib import Path
import numpy as np

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\A762Amethyst_20261209\Audio")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_WAV = OUT_DIR / "S_A762Amethyst_ReloadChime.wav"

SR = 48000
DUR = 0.68
t = np.arange(int(SR * DUR), dtype=np.float64) / SR
rng = np.random.default_rng(20261209)

sig = np.zeros_like(t)

# 1) Crisp 14ms mechanical metallic/ceramic seat click + crystal-contact transient
click_env = np.exp(-t / 0.0055) * np.minimum(1.0, t / 0.0006)
noise = rng.standard_normal(len(t))
# High-pass metallic snap
snap = np.diff(noise, prepend=0.0)
sig += 0.22 * click_env * snap
sig += 0.18 * np.exp(-t / 0.012) * np.sin(2.0 * math.pi * 1120.0 * t)

# 2) Pure realistic quartz/amethyst crystalline modal resonance (upward shimmering conduction chord!)
# Slightly staggered onset (0..55ms) mirrors the energy pulse sweeping up from magwell collar -> receiver core!
partials = [
    # (onset_s, freq_hz, amp, decay_s, shimmer_hz)
    (0.004, 1568.0, 0.30, 0.26, 6.2),   # G6 fundamental crystal body
    (0.014, 2349.3, 0.26, 0.24, 7.8),   # D7 fifth harmonic
    (0.026, 3136.0, 0.22, 0.21, 9.5),   # G7 crystalline octave
    (0.036, 4698.6, 0.16, 0.17, 11.4),  # D8 quartz shimmer
    (0.048, 5919.9, 0.10, 0.13, 13.0),  # F#8 delicate crystalline air sparkle
    (0.022, 1864.7, 0.11, 0.22, 5.1),   # Bb6 subtle amethyst mystical minor third overtone
]
for onset, freq, amp, dec, shim in partials:
    dt = np.maximum(0.0, t - onset)
    active = (t >= onset).astype(np.float64)
    atk = np.minimum(1.0, dt / 0.0045)
    env = active * atk * np.exp(-dt / dec) * (1.0 + 0.08 * np.sin(2.0 * math.pi * shim * dt))
    # Subtle upward micro-glide (+0.45%) during first 40ms feels like energy locking into crystal core
    glide = 1.0 + 0.0045 * (1.0 - np.exp(-dt / 0.035))
    phase = 2.0 * math.pi * freq * np.cumsum(glide) / SR
    sig += amp * env * np.sin(phase)

# Smooth tail fade-out last 35ms (zero click)
fade_n = int(0.035 * SR)
sig[-fade_n:] *= np.linspace(1.0, 0.0, fade_n) ** 1.6

# Normalize cleanly to -2.2 dBTP (0.776) -> crisp, audible, never harsh!
peak = np.max(np.abs(sig)) + 1e-12
sig = sig * (0.776 / peak)

# Write 24-bit PCM mono WAV
pcm = np.clip(np.round(sig * 8388607.0), -8388608, 8388607).astype(np.int32)
raw_bytes = np.empty(len(pcm) * 3, dtype=np.uint8)
raw_bytes[0::3] = (pcm & 0xFF).astype(np.uint8)
raw_bytes[1::3] = ((pcm >> 8) & 0xFF).astype(np.uint8)
raw_bytes[2::3] = ((pcm >> 16) & 0xFF).astype(np.uint8)

with wave.open(str(OUT_WAV), "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(3)
    wf.setframerate(SR)
    wf.writeframes(raw_bytes.tobytes())

print(f"SAVED_RELOAD_CHIME_WAV: {OUT_WAV} ({SR}Hz 24-bit mono, {DUR:.2f}s)")
