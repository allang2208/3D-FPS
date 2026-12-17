"""Generate AAA Explosion VFX Textures (1024x1024) + 48kHz/24-bit Tactical Grenade Audio WAVs
for GRENADE, FRAG, XM-108.

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/XM108Frag/{VFX,Audio}/
so UE 5.8 headless importer (import_xm108_and_vfx_ue5.py) imports everything cleanly into
/Game/Weapons/Throwables/{VFX,Audio}/.
"""
import math
import struct
import wave
from pathlib import Path
import numpy as np
from PIL import Image

BASE_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag")
VFX_DIR = BASE_DIR / "VFX"
AUD_DIR = BASE_DIR / "Audio"
VFX_DIR.mkdir(parents=True, exist_ok=True)
AUD_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================================
# 1. Procedural Tileable Value/Perlin fBm Helpers (Vectorized NumPy, Fast!)
# ============================================================================

def tileable_noise_2d(h: int, w: int, grid_y: int, grid_x: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((grid_y, grid_x), dtype=np.float32)
    ys = np.linspace(0.0, grid_y, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, grid_x, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32) % grid_y
    x0 = np.floor(xs).astype(np.int32) % grid_x
    y1 = (y0 + 1) % grid_y
    x1 = (x0 + 1) % grid_x
    fy = ys - np.floor(ys)
    fx = xs - np.floor(xs)
    sy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)

    c00 = g[np.ix_(y0, x0)]
    c10 = g[np.ix_(y0, x1)]
    c01 = g[np.ix_(y1, x0)]
    c11 = g[np.ix_(y1, x1)]
    top = c00 * (1.0 - sx[None, :]) + c10 * sx[None, :]
    bot = c01 * (1.0 - sx[None, :]) + c11 * sx[None, :]
    return top * (1.0 - sy[:, None]) + bot * sy[:, None]


def fbm_tileable(size: int, base_grid: int, octaves: int, seed: int, persistence: float = 0.52) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    g = base_grid
    for o in range(octaves):
        acc += amp * tileable_noise_2d(size, size, g, g, seed + o * 97)
        norm += amp
        amp *= persistence
        g *= 2
    acc /= max(norm, 1e-6)
    return np.clip(acc, 0.0, 1.0)


def fbm_polar_streaks(size: int, seed: int) -> np.ndarray:
    """High-energy radial blast mist/dust streaks for U=angle (tileable), V=radius."""
    # Elongated along V (radial) and dense angular ribs along U!
    acc = np.zeros((size, size), dtype=np.float32)
    specs = [
        (4, 24, 0.34),
        (8, 48, 0.28),
        (16, 96, 0.20),
        (32, 160, 0.12),
        (64, 256, 0.06),
    ]
    for i, (gv, gu, w) in enumerate(specs):
        acc += w * tileable_noise_2d(size, size, gv, gu, seed + i * 131)
    # Enhance billow/streak contrast
    acc = np.clip((acc - 0.18) / 0.64, 0.0, 1.0)
    return acc


def save_rgba(path: Path, r: np.ndarray, g: np.ndarray, b: np.ndarray, a: np.ndarray):
    arr = np.stack([
        np.clip(r * 255.0, 0, 255).astype(np.uint8),
        np.clip(g * 255.0, 0, 255).astype(np.uint8),
        np.clip(b * 255.0, 0, 255).astype(np.uint8),
        np.clip(a * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)
    Image.fromarray(arr, mode="RGBA").save(path)
    print(f"[VFX_TEX] Saved {path.name} ({arr.shape[1]}x{arr.shape[0]})", flush=True)


def build_vfx_textures():
    N = 1024
    # 1) T_XM108_BlastSmokeCloud.png
    #    R = Rich cauliflower smoke billow density (domain-warped fBm)
    #    G = Fine mist/vapor turbulence
    #    B = Billow self-shadow relief ridge (for crisp 3D volumetric cloud shading!)
    #    A = Tileable-safe soft density mask
    warp_x = fbm_tileable(N, 4, 4, seed=101)
    warp_y = fbm_tileable(N, 4, 4, seed=202)
    base_smoke = fbm_tileable(N, 4, 6, seed=303, persistence=0.55)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    sx = (xx + (warp_x - 0.5) * 95.0).astype(np.int32) % N
    sy = (yy + (warp_y - 0.5) * 95.0).astype(np.int32) % N
    warped_smoke = base_smoke[sy, sx]
    # Cauliflower lobes: invert ridged fBm blended with soft cumulus
    ridged = 1.0 - np.abs(fbm_tileable(N, 6, 5, seed=404, persistence=0.52) * 2.0 - 1.0)
    cauliflower = np.clip(0.58 * warped_smoke + 0.42 * (ridged ** 1.35), 0.0, 1.0)
    cauliflower = np.clip((cauliflower - 0.16) / 0.72, 0.0, 1.0)
    fine_mist = fbm_tileable(N, 12, 5, seed=505, persistence=0.58)
    # Soft top-left shaded relief gradient
    dy = np.roll(cauliflower, -4, axis=0) - np.roll(cauliflower, 4, axis=0)
    dx = np.roll(cauliflower, -4, axis=1) - np.roll(cauliflower, 4, axis=1)
    relief = np.clip(0.52 + 1.45 * (dy * 0.75 + dx * 0.45) + 0.25 * (cauliflower - 0.5), 0.0, 1.0)
    alpha_smoke = np.clip(cauliflower * 0.78 + fine_mist * 0.28, 0.0, 1.0)
    save_rgba(VFX_DIR / "T_XM108_BlastSmokeCloud.png", cauliflower, fine_mist, relief, alpha_smoke)

    # 2) T_XM108_ShockwaveMistRing.png (UV: U=azimuth 0..1 tileable, V=radial 0=inner..1=outer)
    #    R = High-velocity outward mist/dust blast streaks
    #    G = Thick turbulent rolling dust/mist lip near outer rim
    #    B = Crisp bright Mach condensation wave crest
    #    A = Radial mask fading cleanly to 0 at V=0 and V=1 (zero hard ring seams!)
    v = np.linspace(0.0, 1.0, N, dtype=np.float32)[:, None]
    streaks = fbm_polar_streaks(N, seed=606)
    roll_cloud = fbm_tileable(N, 6, 5, seed=707, persistence=0.56)
    # Radial profile: sharp leading mist crest around V=0.74, trailing dust streaks behind V=0.20..0.72
    lead_crest = np.exp(-((v - 0.76) / 0.12) ** 2)
    trail_body = np.clip((v - 0.06) / 0.30, 0.0, 1.0) * np.clip((1.0 - v) / 0.22, 0.0, 1.0)
    # Add turbulent edge breakup on inner & outer edge
    edge_break = 0.65 + 0.35 * roll_cloud
    radial_mask = np.clip(trail_body * (0.48 + 0.72 * streaks) + 0.55 * lead_crest * edge_break, 0.0, 1.0)
    # Guarantee exact zero at V=0 and V=1 for zero clipping line
    v_window = np.clip(v / 0.07, 0.0, 1.0) * np.clip((1.0 - v) / 0.09, 0.0, 1.0)
    radial_mask = np.clip(radial_mask * v_window, 0.0, 1.0)
    mach_crest = np.clip(lead_crest * (0.62 + 0.55 * streaks) * v_window, 0.0, 1.0)
    save_rgba(VFX_DIR / "T_XM108_ShockwaveMistRing.png", streaks, roll_cloud, mach_crest, radial_mask)

    # 3) T_XM108_FireballPlasma.png
    #    R = Violent incandescent blast fireball lobes
    #    G = Superheated core fracture veins
    #    B = Blackened smoke/soot lacing
    #    A = Turbulent fireball density
    f1 = fbm_tileable(N, 5, 6, seed=808, persistence=0.58)
    f2 = 1.0 - np.abs(fbm_tileable(N, 8, 5, seed=909, persistence=0.54) * 2.0 - 1.0)
    fire_lobe = np.clip(0.55 * f1 + 0.45 * (f2 ** 1.6), 0.0, 1.0)
    hot_veins = np.clip((f2 - 0.42) / 0.52, 0.0, 1.0) ** 1.4
    soot = np.clip((1.0 - fire_lobe) * 1.25, 0.0, 1.0)
    save_rgba(VFX_DIR / "T_XM108_FireballPlasma.png", fire_lobe, hot_veins, soot, np.clip(fire_lobe * 1.15, 0.0, 1.0))


# ============================================================================
# 2. Physics-Synthesized 48kHz / 24-bit Tactical Grenade Audio WAVs
# ============================================================================

SR = 48000


def write_wav_24bit_mono(path: Path, samples: np.ndarray, peak_db: float = -1.0):
    x = np.asarray(samples, dtype=np.float64)
    mx = float(np.max(np.abs(x))) + 1e-12
    gain = 10.0 ** (peak_db / 20.0) / mx
    x = np.clip(x * gain, -0.9999, 0.9999)
    # 24-bit little-endian PCM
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


def build_tactical_audio():
    rng = np.random.default_rng(20261216)

    # 1) S_XM108_PinPull.wav (0.36s): metallic cotter-pin drag -> sharp snap release -> soft hex-ring jingle
    dur = 0.36
    t = np.arange(int(SR * dur), dtype=np.float64) / SR
    noise = rng.standard_normal(len(t))
    # Cotter-pin friction scrape (0.00 - 0.14s)
    env_scrape = np.exp(-((t - 0.07) / 0.055) ** 2)
    scrape = fft_bandpass(noise, 2600.0, 8800.0) * env_scrape * 0.48
    # Sharp metallic pin release click at t=0.145s
    dt_pop = np.maximum(0.0, t - 0.145)
    pop_mask = (t >= 0.145).astype(np.float64)
    pop = pop_mask * (
        0.85 * np.sin(2 * np.pi * 3420.0 * dt_pop) * np.exp(-dt_pop * 95.0)
        + 0.65 * np.sin(2 * np.pi * 5880.0 * dt_pop) * np.exp(-dt_pop * 120.0)
        + 0.45 * np.sin(2 * np.pi * 8320.0 * dt_pop) * np.exp(-dt_pop * 145.0)
        + 0.70 * fft_bandpass(noise, 1800.0, 11000.0) * np.exp(-dt_pop * 180.0)
    )
    # Subtle steel hex pull-ring shimmer (0.15 - 0.34s)
    ring = pop_mask * (
        0.24 * np.sin(2 * np.pi * 6420.0 * dt_pop) * np.exp(-dt_pop * 26.0)
        + 0.18 * np.sin(2 * np.pi * 9140.0 * dt_pop) * np.exp(-dt_pop * 32.0)
    )
    fade_out = np.clip((dur - t) / 0.025, 0.0, 1.0)
    write_wav_24bit_mono(AUD_DIR / "S_XM108_PinPull.wav", (scrape + pop + ring) * fade_out, peak_db=-1.5)

    # 2) S_XM108_SpoonPing.wav (0.42s): iconic crisp tactical spring-lever "PING!" + striker pop
    dur = 0.42
    t = np.arange(int(SR * dur), dtype=np.float64) / SR
    noise = rng.standard_normal(len(t))
    # Spring release metallic transient
    click = fft_bandpass(noise, 1200.0, 12000.0) * np.exp(-t * 190.0) * 0.85
    # Crisp steel lever ping harmonics (inharmonic stamped steel plate modes)
    ping = (
        0.78 * np.sin(2 * np.pi * 4180.0 * t) * np.exp(-t * 16.5)
        + 0.56 * np.sin(2 * np.pi * 6730.0 * t) * np.exp(-t * 21.0)
        + 0.34 * np.sin(2 * np.pi * 9460.0 * t) * np.exp(-t * 28.0)
        + 0.28 * np.sin(2 * np.pi * 2410.0 * t) * np.exp(-t * 34.0)
    )
    # Tiny secondary striker primer snap at 14ms
    dt2 = np.maximum(0.0, t - 0.014)
    snap2 = (t >= 0.014) * fft_bandpass(noise, 2400.0, 9500.0) * np.exp(-dt2 * 240.0) * 0.55
    fade_out = np.clip((dur - t) / 0.03, 0.0, 1.0)
    write_wav_24bit_mono(AUD_DIR / "S_XM108_SpoonPing.wav", (click + ping + snap2) * fade_out, peak_db=-1.2)

    # 3) S_XM108_Bounce.wav (0.28s): solid heavy cast-steel grenade clank on stone/concrete
    dur = 0.28
    t = np.arange(int(SR * dur), dtype=np.float64) / SR
    noise = rng.standard_normal(len(t))
    thud = np.sin(2 * np.pi * (240.0 * np.exp(-t * 28.0) + 125.0) * t) * np.exp(-t * 58.0) * 0.85
    clank = (
        0.65 * np.sin(2 * np.pi * 1680.0 * t) * np.exp(-t * 42.0)
        + 0.48 * np.sin(2 * np.pi * 2890.0 * t) * np.exp(-t * 54.0)
        + 0.30 * np.sin(2 * np.pi * 4920.0 * t) * np.exp(-t * 72.0)
        + 0.72 * fft_bandpass(noise, 550.0, 6500.0) * np.exp(-t * 95.0)
    )
    fade_out = np.clip((dur - t) / 0.025, 0.0, 1.0)
    write_wav_24bit_mono(AUD_DIR / "S_XM108_Bounce.wav", (thud + clank) * fade_out, peak_db=-1.5)

    # 4) S_XM108_ThrowWhoosh.wav (0.28s): swift tactical arm-whip air whoosh
    dur = 0.28
    t = np.arange(int(SR * dur), dtype=np.float64) / SR
    noise = rng.standard_normal(len(t))
    env = np.sin(np.pi * np.clip(t / 0.22, 0.0, 1.0)) ** 1.6 * np.exp(-t * 4.5)
    lo_air = fft_bandpass(noise, 180.0, 950.0) * env * 0.85
    hi_air = fft_bandpass(noise, 1100.0, 3800.0) * (env ** 1.8) * 0.35
    write_wav_24bit_mono(AUD_DIR / "S_XM108_ThrowWhoosh.wav", lo_air + hi_air, peak_db=-2.0)

    # 5) S_XM108_BlastCrack.wav (2.60s): AAA Military High-Explosive Comp-B Frag Detonation!
    #    - Supersonic N-wave initial shock crack (0-25ms)
    #    - Deep chest-punching sub-bass concussion sweep (10-420ms)
    #    - Mid-body explosive roar + metallic shrapnel whip-hiss (0-750ms)
    #    - Rolling shockwave echo + ballistic dirt/gravel debris scatter tail (0.25-2.55s)
    dur = 2.60
    t = np.arange(int(SR * dur), dtype=np.float64) / SR
    n1 = rng.standard_normal(len(t))
    n2 = rng.standard_normal(len(t))
    n3 = rng.standard_normal(len(t))

    # A. Supersonic blast N-wave crack (blistering attack transient!)
    crack_env = np.exp(-t * 82.0)
    crack = (
        1.45 * fft_bandpass(n1, 450.0, 13500.0) * crack_env
        + 1.15 * np.tanh(3.2 * np.sin(2 * np.pi * 165.0 * t) * np.exp(-t * 65.0))
    )

    # B. Chest-thumping sub-bass pressure drop (115 Hz -> 34 Hz)
    phase_sub = 2.0 * np.pi * (34.0 * t + (82.0 / 11.0) * (1.0 - np.exp(-11.0 * t)))
    sub_punch = 1.65 * np.sin(phase_sub) * (1.0 - np.exp(-t * 280.0)) * np.exp(-t * 4.2)
    low_body = 1.10 * fft_bandpass(n2, 32.0, 185.0) * (1.0 - np.exp(-t * 140.0)) * np.exp(-t * 2.6)

    # C. Mid-range Comp-B blast roar & metallic fragmentation tear
    roar = 0.95 * fft_bandpass(n3, 180.0, 1800.0) * np.exp(-t * 3.8)
    shrapnel_whiz = 0.42 * fft_bandpass(n1, 3200.0, 11500.0) * np.exp(-t * 9.5)

    # D. Rolling atmospheric shockwave echo + pattering dirt/shrapnel debris tail
    rumble_tail = 0.55 * fft_bandpass(n2, 42.0, 290.0) * np.clip((t - 0.08) / 0.18, 0.0, 1.0) * np.exp(-t * 1.25)
    # Discrete gravel/debris impacts falling back to ground between 0.35s and 2.15s
    debris = np.zeros_like(t)
    for _ in range(28):
        t0 = float(rng.uniform(0.28, 2.05))
        idx = int(t0 * SR)
        seg_len = min(int(0.065 * SR), len(t) - idx)
        if seg_len <= 16:
            continue
        dt = np.arange(seg_len, dtype=np.float64) / SR
        amp = float(rng.uniform(0.05, 0.22)) * math.exp(-t0 * 0.65)
        f_clink = float(rng.uniform(900.0, 4800.0))
        grain = (
            0.65 * rng.standard_normal(seg_len) * np.exp(-dt * 120.0)
            + 0.35 * np.sin(2 * np.pi * f_clink * dt) * np.exp(-dt * 90.0)
        )
        debris[idx:idx + seg_len] += amp * grain
    debris = fft_bandpass(debris, 380.0, 7500.0)

    mix = crack + sub_punch + low_body + roar + shrapnel_whiz + rumble_tail + debris
    # Gentle analog-style soft-clip saturation for maximal AAA punch without harsh digital clipping
    mix = np.tanh(mix * 1.15)
    fade_out = np.clip((dur - t) / 0.18, 0.0, 1.0)
    write_wav_24bit_mono(AUD_DIR / "S_XM108_BlastCrack.wav", mix * fade_out, peak_db=-0.4)


if __name__ == "__main__":
    build_vfx_textures()
    build_tactical_audio()
    print("ALL_VFX_TEX_AND_AUDIO_DONE", flush=True)
