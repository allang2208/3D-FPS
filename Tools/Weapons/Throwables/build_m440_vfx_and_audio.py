"""Generate AAA Thermite Fire-Zone VFX Textures (1024x1024) + 48kHz/24-bit Thermite Audio WAVs
for M-440 INCENDIARY / THERMITE GRENADE.

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M440Incendiary/{VFX,Audio}/:
  - VFX/T_M440_MoltenPool.png      (1024x1024 RGBA: R=molten slag veins, G=charred crust, B=boil noise, A=irregular radial mask)
  - VFX/T_M440_ThermiteFlame.png   (1024x1024 RGBA: R=flame tongues, G=white-hot core streaks, B=turbulence, A=soft vertical mask)
  - Audio/S_M440_ThermiteIgnite.wav (2.20s 48kHz/24-bit mono: canister pop + violent thermal FWOOSH + magnesium hiss/crackle)
  - Audio/S_M440_FireZoneLoop.wav   (4.00s 48kHz/24-bit mono seamless loop: roaring fire sea + molten thermite sizzle + ember pops)
"""
import math
import wave
from pathlib import Path
import numpy as np
from PIL import Image

BASE_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M440Incendiary")
VFX_DIR = BASE_DIR / "VFX"
AUD_DIR = BASE_DIR / "Audio"
VFX_DIR.mkdir(parents=True, exist_ok=True)
AUD_DIR.mkdir(parents=True, exist_ok=True)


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


def fbm_tileable(size: int, base_grid: int, octaves: int, seed: int, persistence: float = 0.54) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    g = base_grid
    for o in range(octaves):
        acc += amp * tileable_noise_2d(size, size, g, g, seed + o * 101)
        norm += amp
        amp *= persistence
        g *= 2
    return np.clip(acc / max(norm, 1e-6), 0.0, 1.0)


def fbm_aniso(size: int, gy: int, gx: int, octaves: int, seed: int, persistence: float = 0.55) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    cy, cx = gy, gx
    for o in range(octaves):
        acc += amp * tileable_noise_2d(size, size, cy, cx, seed + o * 137)
        norm += amp
        amp *= persistence
        cy *= 2
        cx *= 2
    return np.clip(acc / max(norm, 1e-6), 0.0, 1.0)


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
    # 1) T_M440_MoltenPool.png — Organic spilled molten thermite & charred ground crust
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    ux = (xx / N - 0.5) * 2.0
    uy = (yy / N - 0.5) * 2.0
    rad = np.sqrt(ux * ux + uy * uy)
    ang = np.arctan2(uy, ux)

    # Organic splatter outline (irregular splashed thermite lobes, zero hard circular border!)
    lobe_n = fbm_tileable(N, 5, 5, seed=4401, persistence=0.55)
    fine_n = fbm_tileable(N, 12, 5, seed=4402, persistence=0.56)
    ang_mod = 0.07 * np.sin(ang * 5.0 + 0.6) + 0.05 * np.cos(ang * 9.0 - 1.1) + 0.03 * np.sin(ang * 13.0 + 2.3)
    warped_rad = rad + (lobe_n - 0.5) * 0.28 + (fine_n - 0.5) * 0.09 + ang_mod

    # Radial smooth fade (exact zero beyond 0.96 so disc edge is 100% invisible)
    outer_guard = np.clip((0.97 - rad) / 0.14, 0.0, 1.0)
    pool_mask = np.clip((0.92 - warped_rad) / 0.34, 0.0, 1.0) ** 1.25 * outer_guard

    # Ridged magma/thermite crack veins + incandescent core slag puddle
    n_cr1 = fbm_tileable(N, 6, 5, seed=4403, persistence=0.54)
    n_cr2 = fbm_tileable(N, 14, 4, seed=4404, persistence=0.56)
    ridged1 = (1.0 - np.abs(n_cr1 * 2.0 - 1.0)) ** 2.4
    ridged2 = (1.0 - np.abs(n_cr2 * 2.0 - 1.0)) ** 2.8
    veins = np.clip(ridged1 * 0.72 + ridged2 * 0.52, 0.0, 1.0)

    # Hot incandescent thermite heart + scattered glowing molten pools across the splash zone
    core_heat = np.exp(-((warped_rad / 0.36) ** 2.0))
    mid_pools = np.clip((lobe_n - 0.44) / 0.42, 0.0, 1.0) * np.clip((0.88 - warped_rad) / 0.35, 0.0, 1.0)
    molten = np.clip((core_heat * 0.95 + veins * 0.78 + mid_pools * 0.62) * pool_mask, 0.0, 1.0)

    # Dark scorched/charred ash crust underneath & around the veins
    char_crust = np.clip(pool_mask * (0.58 + 0.55 * fine_n), 0.0, 1.0)
    boil_noise = np.clip(0.55 * fine_n + 0.45 * ridged2, 0.0, 1.0)
    save_rgba(VFX_DIR / "T_M440_MoltenPool.png", molten, char_crust, boil_noise, pool_mask)

    # 2) T_M440_ThermiteFlame.png — Roaring upward chemical flame tongues (tileable in U, feathered in V)
    v = np.linspace(0.0, 1.0, N, dtype=np.float32)[:, None]  # 0=top tip, 1=hot base
    wx = fbm_aniso(N, 4, 8, 4, seed=4411)
    wy = fbm_aniso(N, 6, 6, 4, seed=4412)
    base_f = fbm_aniso(N, 4, 12, 6, seed=4413, persistence=0.56)
    sx = (xx + (wx - 0.5) * 90.0).astype(np.int32) % N
    sy = (yy + (wy - 0.5) * 65.0).astype(np.int32) % N
    flame_n = base_f[sy, sx]
    sharp_licks = (1.0 - np.abs(fbm_aniso(N, 5, 16, 5, seed=4414) * 2.0 - 1.0)) ** 1.65

    # Bottom-heavy flame envelope tapering to wispy dancing tips near top (V=0)
    v_rise = np.clip(v / 0.85, 0.0, 1.0) ** 0.72
    v_guard = np.clip(v / 0.08, 0.0, 1.0) * np.clip((1.0 - v) / 0.10, 0.0, 1.0)
    tongues = np.clip(((flame_n * 0.62 + sharp_licks * 0.55) * (0.35 + 0.90 * v_rise) - 0.22) / 0.68, 0.0, 1.0) * v_guard
    core_streaks = np.clip((sharp_licks * v_rise - 0.32) / 0.55, 0.0, 1.0) ** 1.5 * v_guard
    turb = fbm_tileable(N, 10, 5, seed=4415)
    alpha_flame = np.clip((tongues * 0.90 + core_streaks * 0.35) * v_guard, 0.0, 1.0)
    save_rgba(VFX_DIR / "T_M440_ThermiteFlame.png", tongues, core_streaks, turb, alpha_flame)


# ============================================================================
# 2. Physics-Synthesized 48kHz / 24-bit Military Thermite Audio WAVs
# ============================================================================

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


def build_thermite_audio():
    rng = np.random.default_rng(20261217)

    # 1) S_M440_ThermiteIgnite.wav (2.20s):
    #    Canister burst pop -> explosive superheated thermal FWOOSH -> blinding magnesium/thermite hiss & violent crackle!
    dur = 2.20
    N = int(SR * dur)
    t = np.arange(N, dtype=np.float64) / SR
    n1 = rng.standard_normal(N)
    n2 = rng.standard_normal(N)
    n3 = rng.standard_normal(N)

    # A. Pressurized aluminum-steel canister rupture pop + metallic ring (0 - 65ms)
    pop_thump = 1.25 * np.sin(2.0 * np.pi * (210.0 * np.exp(-t * 36.0) + 68.0) * t) * np.exp(-t * 24.0)
    pop_crack = 1.15 * fft_bandpass(n1, 900.0, 12500.0) * np.exp(-t * 72.0)
    canister_ping = 0.28 * np.sin(2.0 * np.pi * 2480.0 * t) * np.exp(-t * 32.0)

    # B. Violent expanding flame-front FWOOSH (10ms - 650ms)
    fwoosh_env = (1.0 - np.exp(-t * 95.0)) * np.exp(-t * 3.1)
    fwoosh_lo = 1.35 * fft_bandpass(n2, 55.0, 320.0) * fwoosh_env
    fwoosh_mid = 1.15 * fft_bandpass(n3, 280.0, 1450.0) * (1.0 - np.exp(-t * 60.0)) * np.exp(-t * 3.8)

    # C. Intense chemical thermite/magnesium reaction jet-hiss (0.02s - 2.15s)
    mod_lfo = 0.78 + 0.22 * np.sin(2.0 * np.pi * 7.5 * t) + 0.14 * np.sin(2.0 * np.pi * 13.2 * t + 1.1)
    hiss_env = (1.0 - np.exp(-t * 45.0)) * np.exp(-t * 0.95) * mod_lfo
    thermite_hiss = 0.95 * fft_bandpass(n1, 1800.0, 11500.0) * hiss_env

    # D. Spraying white-hot molten slag crackle/sputter pops (95 discrete bursts)
    crackle = np.zeros(N, dtype=np.float64)
    for _ in range(95):
        t0 = float(rng.uniform(0.03, 1.95))
        idx = int(t0 * SR)
        seg = min(int(0.028 * SR), N - idx)
        if seg <= 12:
            continue
        dt = np.arange(seg, dtype=np.float64) / SR
        amp = float(rng.uniform(0.14, 0.58)) * math.exp(-t0 * 0.72)
        crackle[idx:idx + seg] += amp * rng.standard_normal(seg) * np.exp(-dt * float(rng.uniform(180.0, 420.0)))
    crackle = fft_bandpass(crackle, 1400.0, 13000.0)

    mix = pop_thump + pop_crack + canister_ping + fwoosh_lo + fwoosh_mid + thermite_hiss + crackle
    mix = np.tanh(mix * 1.08)
    fade_out = np.clip((dur - t) / 0.22, 0.0, 1.0)
    write_wav_24bit_mono(AUD_DIR / "S_M440_ThermiteIgnite.wav", mix * fade_out, peak_db=-0.6)

    # 2) S_M440_FireZoneLoop.wav (4.00s seamless loop):
    #    Deep roaring fire draft + flickering thermite chemical sizzle + cyclic spark crackle!
    ldur = 4.00
    LN = int(SR * ldur)
    lt = np.arange(LN, dtype=np.float64) / SR
    # Generate periodic noise via circular FFT (guarantees 100% seamless loop with ZERO boundary click!)
    ln1 = rng.standard_normal(LN)
    ln2 = rng.standard_normal(LN)
    ln3 = rng.standard_normal(LN)

    # Cyclic LFO modulation (integer cycles per 4.0s -> exact wrap!)
    roar_mod = (
        0.74
        + 0.14 * np.sin(2.0 * np.pi * (3.0 / ldur) * lt + 0.4)
        + 0.10 * np.sin(2.0 * np.pi * (7.0 / ldur) * lt + 1.9)
        + 0.07 * np.sin(2.0 * np.pi * (11.0 / ldur) * lt + 3.2)
    )
    hiss_mod = (
        0.72
        + 0.16 * np.sin(2.0 * np.pi * (5.0 / ldur) * lt + 1.1)
        + 0.12 * np.sin(2.0 * np.pi * (13.0 / ldur) * lt + 2.5)
    )

    fire_roar = 1.05 * fft_bandpass(ln1, 55.0, 310.0) * roar_mod
    fire_mid = 0.72 * fft_bandpass(ln2, 320.0, 1350.0) * roar_mod
    chem_sizzle = 0.68 * fft_bandpass(ln3, 2100.0, 9800.0) * hiss_mod

    # Cyclic molten thermite pops & crackles (wrapped modulo LN)
    lcrackle = np.zeros(LN, dtype=np.float64)
    for _ in range(180):
        idx = int(rng.integers(0, LN))
        seg = int(rng.uniform(0.008, 0.026) * SR)
        dt = np.arange(seg, dtype=np.float64) / SR
        amp = float(rng.uniform(0.12, 0.55))
        grain = amp * rng.standard_normal(seg) * np.exp(-dt * float(rng.uniform(220.0, 520.0)))
        end = idx + seg
        if end <= LN:
            lcrackle[idx:end] += grain
        else:
            first = LN - idx
            lcrackle[idx:LN] += grain[:first]
            lcrackle[0:end - LN] += grain[first:]
    lcrackle = fft_bandpass(lcrackle, 1600.0, 12800.0)

    lmix = np.tanh((fire_roar + fire_mid + chem_sizzle + lcrackle) * 1.05)
    write_wav_24bit_mono(AUD_DIR / "S_M440_FireZoneLoop.wav", lmix, peak_db=-1.5)


if __name__ == "__main__":
    build_vfx_textures()
    build_thermite_audio()
    print("M440_VFX_AND_AUDIO_DONE", flush=True)
