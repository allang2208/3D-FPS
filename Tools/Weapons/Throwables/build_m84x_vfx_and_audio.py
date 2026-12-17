"""Generate AAA Flash-Bang / Concussion Stun VFX Texture + 48kHz/24-bit Tactical Audio WAVs
for M-84X 震撼弹 (Stun Grenade).

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M84XStun/{VFX,Audio}/:
  - VFX/T_M84X_FlashStar.png        (1024x1024 RGBA: blinding 8,000,000 CD magnesium starburst & concentric shock corona)
  - Audio/S_M84X_StunDetonate.wav   (2.40s 48kHz/24-bit mono: razor-sharp 180dB overpressure BANG + metallic canister pop + crisp cavern tail)
  - Audio/S_M84X_TinnitusRing.wav   (2.80s 48kHz/24-bit mono: tactical flashbang concussion ear-ringing with smooth musical fade-out)
"""
import math
import wave
from pathlib import Path
import numpy as np
from PIL import Image

BASE_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M84XStun")
VFX_DIR = BASE_DIR / "VFX"
AUD_DIR = BASE_DIR / "Audio"
VFX_DIR.mkdir(parents=True, exist_ok=True)
AUD_DIR.mkdir(parents=True, exist_ok=True)

SR = 48000


def write_wav_24bit_mono(path: Path, samples: np.ndarray, peak_db: float = -1.0):
    x = np.asarray(samples, dtype=np.float64)
    mx = float(np.max(np.abs(x))) + 1e-12
    gain = 10.0 ** (peak_db / 20.0) / mx
    x = np.clip(x * gain, -0.9999, 0.9999)
    ints = np.round(x * 8388607.0).astype(np.int32)
    b = bytearray(len(ints) * 3)
    b[0::3] = (ints & 0xFF).astype(np.uint8).tobytes()
    b[1::3] = ((ints >> 8) & 0xFF).astype(np.uint8).tobytes()
    b[2::3] = ((ints >> 16) & 0xFF).astype(np.uint8).tobytes()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(3)
        wf.setframerate(SR)
        wf.writeframes(bytes(b))
    print(f"[AUDIO] Saved {path.name} ({len(x)/SR:.3f}s, 48kHz/24-bit)", flush=True)


def fft_bandpass(x: np.ndarray, lo_hz: float, hi_hz: float) -> np.ndarray:
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SR)
    spec = np.fft.rfft(x)
    mask = np.ones_like(freqs)
    if lo_hz > 0.0:
        mask *= 1.0 / np.sqrt(1.0 + (lo_hz / np.maximum(freqs, 1e-3)) ** 6)
    if hi_hz > 0.0:
        mask *= 1.0 / np.sqrt(1.0 + (freqs / hi_hz) ** 6)
    return np.fft.irfft(spec * mask, n=len(x))


def build_vfx_texture():
    """1024x1024 RGBA blinding magnesium-perchlorate starburst & plasma corona texture."""
    N = 1024
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    ux = (xx / N - 0.5) * 2.0
    uy = (yy / N - 0.5) * 2.0
    rad = np.sqrt(ux * ux + uy * uy)
    ang = np.arctan2(uy, ux)

    outer_guard = np.clip((0.97 - rad) / 0.18, 0.0, 1.0)
    core = np.exp(-((rad / 0.24) ** 2.0))
    halo = np.exp(-((rad / 0.52) ** 1.7)) * 0.65

    # Multi-frequency sharp optical diffraction starburst rays (characteristic of 8M candela flashbangs!)
    rays_primary = (np.abs(np.cos(ang * 4.0)) ** 10.0) * np.exp(-rad * 2.2)
    rays_secondary = (np.abs(np.cos(ang * 8.0 + 0.39)) ** 14.0) * np.exp(-rad * 2.9) * 0.65
    rays_fine = (np.abs(np.sin(ang * 14.0 + 0.15)) ** 16.0) * np.exp(-rad * 3.4) * 0.38
    ring = np.exp(-(((rad - 0.42) / 0.085) ** 2.0)) * 0.42

    intensity = np.clip((core * 1.15 + halo * 0.65 + rays_primary * 0.85 + rays_secondary + rays_fine + ring) * outer_guard, 0.0, 1.0)
    r = np.clip(intensity * 0.94 + core * 0.15, 0.0, 1.0)
    g = np.clip(intensity * 0.98 + core * 0.10, 0.0, 1.0)
    b = np.clip(intensity * 1.00 + halo * 0.18, 0.0, 1.0)
    a = np.clip(intensity ** 0.88, 0.0, 1.0)

    arr = np.stack([
        np.clip(r * 255.0, 0, 255).astype(np.uint8),
        np.clip(g * 255.0, 0, 255).astype(np.uint8),
        np.clip(b * 255.0, 0, 255).astype(np.uint8),
        np.clip(a * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)
    out = VFX_DIR / "T_M84X_FlashStar.png"
    Image.fromarray(arr, mode="RGBA").save(out)
    print(f"[VFX_TEX] Saved {out.name} ({N}x{N})", flush=True)


def build_stun_audio():
    rng = np.random.default_rng(20261284)

    # 1) S_M84X_StunDetonate.wav (2.40s):
    #    Ultra-crisp, sharp, high-SPL 180dB magnesium-perchlorate concussion BANG!
    #    Distinct from XM-108 frag (tighter, sharper supersonic SNAP + hollow perforated-canister metallic ring + snappy air slap!)
    dur = 2.40
    N = int(SR * dur)
    t = np.arange(N, dtype=np.float64) / SR
    n1 = rng.standard_normal(N)
    n2 = rng.standard_normal(N)
    n3 = rng.standard_normal(N)

    # A. Instantaneous supersonic shock-front CRACK (< 12 ms transient!)
    snap_hi = 1.95 * fft_bandpass(n1, 1600.0, 16500.0) * np.exp(-t * 95.0)
    snap_mid = 1.65 * fft_bandpass(n2, 420.0, 2800.0) * np.exp(-t * 36.0)

    # B. Tight chest-slapping overpressure punch (fast pitch drop 260 Hz -> 48 Hz, tighter than frag boom!)
    punch_phase = 2.0 * np.pi * (48.0 * t + (212.0 / 32.0) * (1.0 - np.exp(-t * 32.0)))
    punch_sub = 1.55 * np.sin(punch_phase) * (1.0 - np.exp(-t * 900.0)) * np.exp(-t * 14.5)

    # C. Characteristic perforated steel canister metallic acoustic ping (3.4 kHz + 5.1 kHz harmonics!)
    metal_ring = (
        0.26 * np.sin(2.0 * np.pi * 3420.0 * t) * np.exp(-t * 28.0)
        + 0.16 * np.sin(2.0 * np.pi * 5180.0 * t + 0.7) * np.exp(-t * 42.0)
    )

    # D. Crisp room/cavern acoustic reflection slap & decaying pressure tail (0.04s - 2.35s)
    tail_env = (1.0 - np.exp(-t * 42.0)) * np.exp(-t * 2.15)
    tail_mid = 0.62 * fft_bandpass(n3, 180.0, 2600.0) * tail_env
    tail_lo = 0.45 * fft_bandpass(n2, 42.0, 190.0) * (1.0 - np.exp(-t * 28.0)) * np.exp(-t * 2.6)

    # Early slapback reflections (concussive hard-wall bounce at 48ms & 112ms)
    slap = np.zeros(N, dtype=np.float64)
    for delay_s, amp in ((0.048, 0.34), (0.112, 0.20), (0.195, 0.11)):
        shift = int(delay_s * SR)
        slap[shift:] += amp * fft_bandpass(n1[:N - shift], 500.0, 4800.0) * np.exp(-t[:N - shift] * 14.0)

    mix = snap_hi + snap_mid + punch_sub + metal_ring + tail_mid + tail_lo + slap
    # Soft analog limiter for maximal crisp loudness without harsh digital clipping
    mix = np.tanh(mix * 1.12)
    # Clean fade-out on final 120ms
    fade = int(0.12 * SR)
    mix[-fade:] *= np.linspace(1.0, 0.0, fade) ** 2.0
    write_wav_24bit_mono(AUD_DIR / "S_M84X_StunDetonate.wav", mix, peak_db=-0.6)

    # 2) S_M84X_TinnitusRing.wav (2.80s):
    #    Tactical concussion ear-ringing for nearby exposed local player (clean, non-piercing 3.25 kHz + soft 6.5 kHz shimmer)
    dur_r = 2.80
    Nr = int(SR * dur_r)
    tr = np.arange(Nr, dtype=np.float64) / SR
    # Smooth 45ms attack -> steady 0.65s -> silky exponential decay to zero
    env_r = (1.0 - np.exp(-tr * 60.0)) * np.exp(-np.maximum(0.0, tr - 0.35) * 1.45)
    # Subtle micro-beating so it sounds physiological rather than a flat test-tone beep
    tone = (
        0.72 * np.sin(2.0 * np.pi * 3180.0 * tr)
        + 0.24 * np.sin(2.0 * np.pi * 3184.5 * tr + 0.4)
        + 0.14 * np.sin(2.0 * np.pi * 6360.0 * tr + 1.1)
    )
    muffle_air = 0.08 * fft_bandpass(rng.standard_normal(Nr), 2200.0, 4600.0)
    ring_mix = (tone + muffle_air) * env_r
    fade_r = int(0.30 * SR)
    ring_mix[-fade_r:] *= np.linspace(1.0, 0.0, fade_r) ** 2.0
    write_wav_24bit_mono(AUD_DIR / "S_M84X_TinnitusRing.wav", ring_mix, peak_db=-9.0)


if __name__ == "__main__":
    build_vfx_texture()
    build_stun_audio()
    print("M84X_VFX_AND_AUDIO_DONE", flush=True)
