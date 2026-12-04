"""Generate bespoke Armillary Sphere PBR maps & 48kHz/24-bit Cathedral Bronze Bell strike audio.

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/:
  - Textures/Armillary/T_Obs_ArmillaryBrass_{BaseColor,Normal,Metallic,Roughness}.png (1024B / 512N,M,R)
  - Textures/Armillary/T_Obs_ArmillaryWood_{BaseColor,Normal,Roughness}.png           (1024B / 512N,R)
  - Audio/S_Obs_BellToll_01.wav (48 kHz, 24-bit PCM Mono, -1.5 dBFS peak)
  - Audio/S_Obs_BellToll_02.wav (48 kHz, 24-bit PCM Mono, -1.5 dBFS peak, subtle clapper variation)
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image

OUT_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory")
TEX_DIR = OUT_ROOT / "Textures" / "Armillary"
AUD_DIR = OUT_ROOT / "Audio"


def fbm_tileable(n: int, octaves: int = 5, seed: int = 42, scale: float = 4.0) -> np.ndarray:
    """Fast seamless tileable 2D fBm noise via periodic value-noise interpolation."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((n, n), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    freq = int(max(2, round(scale)))
    for _ in range(octaves):
        grid = rng.random((freq, freq), dtype=np.float32)
        u = np.linspace(0.0, freq, n, endpoint=False, dtype=np.float32)
        v = np.linspace(0.0, freq, n, endpoint=False, dtype=np.float32)
        ix = np.floor(u).astype(np.int32)
        iy = np.floor(v).astype(np.int32)
        fx = u - ix
        fy = v - iy
        # Quintic smoothstep
        sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
        sy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
        ix0 = ix % freq
        ix1 = (ix + 1) % freq
        iy0 = iy % freq
        iy1 = (iy + 1) % freq
        g00 = grid[iy0[:, None], ix0[None, :]]
        g10 = grid[iy0[:, None], ix1[None, :]]
        g01 = grid[iy1[:, None], ix0[None, :]]
        g11 = grid[iy1[:, None], ix1[None, :]]
        nx0 = g00 * (1.0 - sx[None, :]) + g10 * sx[None, :]
        nx1 = g01 * (1.0 - sx[None, :]) + g11 * sx[None, :]
        acc += amp * (nx0 * (1.0 - sy[:, None]) + nx1 * sy[:, None])
        tot += amp
        amp *= 0.5
        freq = min(n // 2, freq * 2)
    return acc / max(tot, 1e-6)


def height_to_normal(h: np.ndarray, strength: float = 2.4) -> np.ndarray:
    """Convert seamless heightfield [0..1] to OpenGL/UE tangent-space normal RGB uint8."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def save_gray(arr: np.ndarray, path: Path, size: int):
    img = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="L")
    if img.size[0] != size:
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    img.save(path)


def save_rgb(arr_u8: np.ndarray, path: Path, size: int):
    img = Image.fromarray(arr_u8, mode="RGB")
    if img.size[0] != size:
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    img.save(path)


def generate_armillary_textures():
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    n = 1024

    # 1. ANTIQUE PATINATED ENGRAVED ASTRONOMICAL BRASS (rich dark aged bronze-gold, etched degree scale & fine brushed grain)
    macro = fbm_tileable(n, octaves=5, seed=20261, scale=5.0)
    micro = fbm_tileable(n, octaves=4, seed=20262, scale=28.0)
    # Fine horizontal lathe-brushed metal streaks
    u_lin = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)
    v_lin = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)
    brush = fbm_tileable(n, octaves=3, seed=20263, scale=64.0) * 0.4 + np.sin(v_lin[:, None] * math.tau * 96.0) * 0.08
    # Subtle engraved astronomical degree ticks & double border hairline grooves!
    groove_h = np.zeros((n, n), dtype=np.float32)
    for gv in (0.08, 0.11, 0.89, 0.92):
        groove_h += np.exp(-((v_lin[:, None] - gv) * 260.0) ** 2) * 0.75
    # Fine degree tick marks along upper/lower edges (64 ticks per tile)
    tick_wave = np.exp(-((np.sin(u_lin[None, :] * math.pi * 64.0)) * 12.0) ** 2)
    major_wave = np.exp(-((np.sin(u_lin[None, :] * math.pi * 16.0)) * 18.0) ** 2)
    edge_band = ((v_lin[:, None] > 0.11) & (v_lin[:, None] < 0.24)) | ((v_lin[:, None] > 0.76) & (v_lin[:, None] < 0.89))
    major_band = ((v_lin[:, None] > 0.11) & (v_lin[:, None] < 0.32)) | ((v_lin[:, None] > 0.68) & (v_lin[:, None] < 0.89))
    groove_h += tick_wave * edge_band.astype(np.float32) * 0.45
    groove_h += major_wave * major_band.astype(np.float32) * 0.55
    groove_h = np.clip(groove_h, 0.0, 1.0)

    # Dark aged bronze patina pockets (concentrated in engraved grooves + low macro regions)
    patina = np.clip((1.0 - macro) * 0.75 + micro * 0.25 + groove_h * 0.85 - 0.28, 0.0, 1.0)
    verdigris = np.clip((patina - 0.68) * 2.2, 0.0, 1.0)

    # Warm museum antique brass (NOT neon yellow! Rich aged gold-bronze with deep umber crevices & subtle verdigris!)
    brass_hi = np.array([0.66, 0.50, 0.23], dtype=np.float32)   # burnished antique brass highlight
    brass_mid = np.array([0.46, 0.34, 0.16], dtype=np.float32)  # aged bronze body
    patina_col = np.array([0.16, 0.12, 0.07], dtype=np.float32) # dark oiled bronze crevice
    verd_col = np.array([0.21, 0.27, 0.22], dtype=np.float32)   # subtle oxidized verdigris trace

    base_b = brass_mid[None, None, :] * (1.0 - macro[:, :, None] * 0.45) + brass_hi[None, None, :] * (macro[:, :, None] * 0.45)
    base_b = base_b * (1.0 - patina[:, :, None] * 0.72) + patina_col[None, None, :] * (patina[:, :, None] * 0.72)
    base_b = base_b * (1.0 - verdigris[:, :, None] * 0.28) + verd_col[None, None, :] * (verdigris[:, :, None] * 0.28)
    base_b = np.clip(base_b + (brush[:, :, None] - 0.2) * 0.03, 0.04, 0.82)

    height_b = np.clip(0.55 + macro * 0.15 + micro * 0.08 + brush * 0.06 - groove_h * 0.42, 0.0, 1.0)
    normal_b = height_to_normal(height_b, strength=3.6)
    metallic_b = np.clip(0.92 - patina * 0.38 - verdigris * 0.45, 0.22, 0.96)
    rough_b = np.clip(0.30 + patina * 0.34 + micro * 0.10 + groove_h * 0.22, 0.24, 0.78)

    save_rgb(np.clip(base_b * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_Obs_ArmillaryBrass_BaseColor.png", 1024)
    save_rgb(normal_b, TEX_DIR / "T_Obs_ArmillaryBrass_Normal.png", 512)
    save_gray(metallic_b, TEX_DIR / "T_Obs_ArmillaryBrass_Metallic.png", 512)
    save_gray(rough_b, TEX_DIR / "T_Obs_ArmillaryBrass_Roughness.png", 512)

    # 2. POLISHED DARK ASTRONOMICAL WALNUT (deep figured dark hardwood grain, satin wax luster)
    w_warp = fbm_tileable(n, octaves=4, seed=20271, scale=4.0)
    w_fine = fbm_tileable(n, octaves=4, seed=20272, scale=32.0)
    rings = np.sin((u_lin[None, :] * 14.0 + w_warp * 3.8 + np.sin(v_lin[:, None] * math.tau * 2.0) * 0.35) * math.tau) * 0.5 + 0.5
    rings = np.power(rings, 0.72)
    pores = fbm_tileable(n, octaves=3, seed=20273, scale=80.0)
    walnut_dark = np.array([0.085, 0.052, 0.030], dtype=np.float32)
    walnut_rich = np.array([0.205, 0.125, 0.068], dtype=np.float32)
    base_w = walnut_dark[None, None, :] * (1.0 - rings[:, :, None]) + walnut_rich[None, None, :] * rings[:, :, None]
    base_w = np.clip(base_w * (0.86 + 0.24 * w_fine[:, :, None]), 0.03, 0.38)
    height_w = np.clip(0.5 + rings * 0.16 + pores * 0.12, 0.0, 1.0)
    normal_w = height_to_normal(height_w, strength=2.2)
    rough_w = np.clip(0.36 + (1.0 - rings) * 0.14 + (1.0 - pores) * 0.08, 0.30, 0.62)

    save_rgb(np.clip(base_w * 255.0, 0, 255).astype(np.uint8), TEX_DIR / "T_Obs_ArmillaryWood_BaseColor.png", 1024)
    save_rgb(normal_w, TEX_DIR / "T_Obs_ArmillaryWood_Normal.png", 512)
    save_gray(rough_w, TEX_DIR / "T_Obs_ArmillaryWood_Roughness.png", 512)
    print(f"[TEX-OK] Generated 7 bespoke Armillary PBR maps -> {TEX_DIR}", flush=True)


def write_wav_24bit_mono(path: Path, samples: np.ndarray, sr: int = 48000):
    peak = float(np.max(np.abs(samples))) + 1e-12
    target_peak = 10.0 ** (-1.5 / 20.0)  # -1.5 dBFS headroom per ue5-audio-workflow
    s = np.clip(samples * (target_peak / peak), -0.999, 0.999)
    ints = np.round(s * 8388607.0).astype(np.int32)
    raw = bytearray(len(ints) * 3)
    for i, v in enumerate(ints):
        b0 = v & 0xFF
        b1 = (v >> 8) & 0xFF
        b2 = (v >> 16) & 0xFF
        j = i * 3
        raw[j] = b0
        raw[j + 1] = b1
        raw[j + 2] = b2
    data_sz = len(raw)
    hdr = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + data_sz, b"WAVE",
        b"fmt ", 16, 1, 1, sr, sr * 3, 3, 24,
        b"data", data_sz,
    )
    path.write_bytes(hdr + bytes(raw))


def synth_bronze_cathedral_bell(f0: float = 185.0, duration_s: float = 6.8, seed: int = 101) -> np.ndarray:
    """Authentic cast-bronze medieval tower bell modal synthesis (Carillon minor-third profile!)."""
    sr = 48000
    n = int(sr * duration_s)
    t = np.arange(n, dtype=np.float64) / sr
    rng = np.random.default_rng(seed)

    # Classic European bronze tower bell partial ratios (Hum, Prime, Minor 3rd Tierce, Quint, Nominal, Superquint, Double Oct, High Shimmer)
    # Each mode has subtle split-doublet frequency beating (authentic cast asymmetry = warm throbbing cathedral decay!)
    modes = [
        # (ratio, amp, decay_s, beat_hz)
        (0.500, 0.42, 4.90, 0.35),   # Deep Hum note (F#2 = 92.5 Hz)
        (1.000, 0.92, 3.60, 0.55),   # Prime strike fundamental (F#3 = 185 Hz)
        (1.189, 0.58, 2.75, 0.92),   # Characteristic Minor-Third Tierce
        (1.498, 0.32, 2.05, 1.15),   # Fifth Quint
        (2.000, 0.72, 1.80, 1.45),   # Bright Nominal octave
        (2.515, 0.24, 1.15, 2.10),   # Tenth
        (2.997, 0.26, 0.95, 2.60),   # Twelfth / Superquint
        (3.995, 0.20, 0.62, 3.30),   # Double Octave shimmer
        (5.320, 0.11, 0.34, 4.10),   # Upper bronze ring
        (6.780, 0.07, 0.21, 5.20),   # High metallic sparkle
    ]
    sig = np.zeros(n, dtype=np.float64)
    # Instant zero-latency 2.5 ms bronze clapper impact rise
    attack = 1.0 - np.exp(-t / 0.0022)
    for ratio, amp, tau, beat in modes:
        freq = f0 * ratio * (1.0 + rng.uniform(-0.0018, 0.0018))
        p1 = rng.uniform(0.0, math.tau)
        p2 = rng.uniform(0.0, math.tau)
        env = attack * np.exp(-t / tau)
        # Split doublet produces authentic slow undulating bell throb
        sig += amp * env * (0.62 * np.sin(math.tau * freq * t + p1) + 0.38 * np.sin(math.tau * (freq + beat) * t + p2))

    # Crisp forged-iron clapper strike transient (band-limited metallic thud + bright bronze clink over first 35 ms)
    noise = rng.standard_normal(n)
    # Simple resonant metallic impact bursts at 1150 Hz & 2450 Hz
    clapper = (
        0.55 * np.exp(-t / 0.011) * np.sin(math.tau * (f0 * 6.2) * t)
        + 0.35 * np.exp(-t / 0.006) * np.sin(math.tau * (f0 * 13.1) * t)
        + 0.18 * np.exp(-t / 0.004) * noise
    )
    sig += clapper * (1.0 - np.exp(-t / 0.0005))

    # Smooth tail fade over last 0.45 s -> zero click at end
    fade_n = int(sr * 0.45)
    sig[-fade_n:] *= np.linspace(1.0, 0.0, fade_n) ** 2
    return sig.astype(np.float32)


def generate_bell_audio():
    AUD_DIR.mkdir(parents=True, exist_ok=True)
    for idx, (f0, seed) in enumerate(((185.0, 20261202), (183.2, 20261209)), 1):
        out = AUD_DIR / f"S_Obs_BellToll_0{idx}.wav"
        wav = synth_bronze_cathedral_bell(f0=f0, duration_s=6.8, seed=seed)
        write_wav_24bit_mono(out, wav, sr=48000)
        print(f"[AUD-OK] Wrote 48kHz/24-bit bronze bell -> {out} ({out.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    generate_armillary_textures()
    generate_bell_audio()
