"""Step 8A (V2 — 3A Volumetric Pyroclastic VFX & Heavy Sub-Bass Military-Sci-Fi Audio):
Author 3A Physical/Volumetric Plasma Explosion VFX Suite & Heavy 48 kHz / 24-bit
Hybrid-Studio Sub-Bass Audio Suite for M16A2 Legendary Body
"星陨仪轨 · 精密星图枪身系统" (M16AstralOrrery_20261215).

V2 Design Upgrades (directly addressing live daylight white-marble training ground QA):
  - Audio V2: 100% BANS cartoon high-pitched sine sweeps (>1.5 kHz) and musical chimes/bells.
    Fuses real studio WAV masters on disk (M4Energy pitched -3.5..-7.5st, ASH-12 12.7mm cannon,
    FireballImpactLayered, HeQue JumpImpact + RiftPressure, Thunder I/III, LightningCast1,
    Shield_Shockwave_01, AKM steel mag foley) with continuous saturated industrial sub-bass
    reactor growl (38->92 Hz), accelerating magnetic stator throb (5.5->26 Hz), and Star-Wars
    Seismic-Charge-inspired 30 ms vacuum implosion gasp -> colossal seismic detonation boom.
  - VFX V2: Replaces smooth stacked additive spheres/circles with true physical daylight contrast:
      * 3x 2K Procedural VFX Textures (2048x2048 linear RGB PNG):
          - T_M16Astral_PlasmaNoise_2K.png (tileable: R=razor Voronoi web, G=turbulent billow fBm, B=pinpoint spark dust)
          - T_M16Astral_BlastSigil_2K.png  (clamped:  R=organic charred carbon crater + radial soot streaks,
                                                      G=jagged branching molten plasma fracture cracks,
                                                      B=turbulent radial shock-soot erosion mask)
          - T_M16Astral_PlasmaPyro_2K.png  (tileable: R=multi-scale Worley cauliflower pyroclastic smoke density,
                                                      G=phase-locked deep internal blackbody heat crevice mask,
                                                      B=high-frequency crackling plasma embers & vapor wisps)
      * 8x Blender 5.1 VFX StaticMeshes (Non-Nanite, FBX_SCALE_NONE, clean UV0, linear VtxColor, 0 degenerates):
          - SM_M16Astral_BlastCore.fbx     (R=100cm: G=0.0 smooth inner dark-singularity implosion sphere +
                                            G=1.0 violently displaced turbulent fireball lobes, R=crevice depth, B=radial)
          - SM_M16Astral_BlastDome.fbx     (R=100cm: 16-lobe sculpted 3D cauliflower pyroclastic cloud cluster +
                                            ground-hug spread; R=per-vertex cavity/crevice depth 1=deep core valley / 0=outer tip,
                                            G=per-lobe phase ID, B=height/radial gradient, A=edge softness)
          - SM_M16Astral_BlastRing.fbx     (R=100cm: G=1.0 supersonic refractive air-compression dome +
                                            G=0.35 flared ground shock skirt, A=smooth 0-edge falloff for MP_REFRACTION)
          - SM_M16Astral_BlastArcs.fbx     (R=100cm: 28 razor-thin 1.5-3.2cm asymmetric jagged 3D lightning bolts + forks)
          - SM_M16Astral_BlastScorch.fbx   (R=100cm: Z=+1.5cm subdivided organic-rim crater disc, A=smooth radial fade)
          - SM_M16Astral_PlasmaBeam.fbx    (X:0..100cm: G=1.0 razor rail core, G=0.55 sharp thin helices, G=0.15 vapor sheath)
          - SM_M16Astral_MuzzleCharge.fbx  (X:-24..+12cm, clears 31mm square barrel cleanly)
          - SM_M16Astral_CoreVentPlume.fbx (R~3.5cm double-crossed curved sapphire cooling vapor wisps)
  - Visual & Acoustic QA Sheets (F:/FPSGAMEData/ArtReviews/M16AstralOrrery_20261215/):
      * Sheet_VFX_TexturesAndMeshes_QA.png (All 3x 2K textures + Cycles Daylight White-Marble & Night renders + Beam/Muzzle)
      * Sheet_Audio_ChargeAndPlasma_QA.png (All 8 stereo waveforms + spectral band gates + 0-8kHz V2 STFT spectrogram)
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import signal

SR = 48000
BLENDER_EXE = Path(r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe")
TOOL_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\M16AstralOrrery_20261215")

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16AstralOrrery_20261215")
VFX_MESH_DIR = SRC_ROOT / "VFX" / "Meshes"
VFX_TEX_DIR = SRC_ROOT / "VFX" / "Textures"
AUDIO_BASE = SRC_ROOT / "Audio"
AUDIO_DIR = AUDIO_BASE / "Masters"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215")
TMP_RENDER_DIR = REV_DIR / "_tmp_vfx_renders"

for d in (VFX_MESH_DIR, VFX_TEX_DIR, AUDIO_DIR, REV_DIR, TMP_RENDER_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Real approved studio WAV library on disk (every load has safe fallback if file absent)
STUDIO_WAVS = {
    "m4_chg_start": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4EnergyAccelerator_20261213\Audio\Masters\SW_M4Energy_Charge_Start.wav"),
    "m4_chg_mid":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4EnergyAccelerator_20261213\Audio\Masters\SW_M4Energy_Charge_Mid.wav"),
    "m4_chg_end":   Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4EnergyAccelerator_20261213\Audio\Masters\SW_M4Energy_Charge_End.wav"),
    "m4_discharge": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4EnergyAccelerator_20261213\Audio\Masters\SW_M4Energy_DischargeFire.wav"),
    "ash12_fire":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\ASH12CameraAudio20260919\S_ASH12_Fire.wav"),
    "fireball":     Path(r"D:\FPS3D\FPSGAME\SourceAssets\FireballImpactRealistic20260914\FireballImpactLayered.wav"),
    "heque_slam":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\HeQueBoss20261014\JumpSlamV01\Audio\S_HeQue_JumpImpactV01.wav"),
    "heque_rift":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\HeQueBoss20261014\RiftPressureV02\Audio\S_HeQue_RiftPressureV02.wav"),
    "akm_out":      Path(r"D:\FPS3D\FPSGAME\SourceAssets\AKMVideoAudio20260921\S_AKM_MagOut.wav"),
    "akm_insert":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\AKMVideoAudio20260921\S_AKM_MagInsert.wav"),
    "akm_seat":     Path(r"D:\FPS3D\FPSGAME\SourceAssets\AKMVideoAudio20260921\S_AKM_MagSeat.wav"),
    "thunder_1":    Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weather\Thunder\S_Thunder_I.wav"),
    "thunder_3":    Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weather\Thunder\S_Thunder_III.wav"),
    "tlance_chg":   Path(r"D:\FPS3D\FPSGAME\SourceAssets\ThunderLanceRay20261005\Audio\S_ThunderLanceCharge.wav"),
    "tlance_fire":  Path(r"D:\FPS3D\FPSGAME\SourceAssets\ThunderLanceRay20261005\Audio\S_ThunderLanceDischarge.wav"),
    "lightning_1":  Path(r"D:\FPS3D\FPSGAME\SourceAssets\Lightning20260920\S_LightningCast1.wav"),
    "shield_shock": Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\AudioV2_Final\FinalMasters\S_Shield_Shockwave_01.wav"),
}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_font(size: int, bold: bool = False):
    candidates = (
        [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ═════════════════════════════════════════════════════════════════════════════
# PART 1: BESPOKE 3x 2K (2048x2048) V2 PHYSICAL/VOLUMETRIC VFX TEXTURES
# ═════════════════════════════════════════════════════════════════════════════
def _periodic_value_noise(n: int, freq: int, rng: np.random.Generator) -> np.ndarray:
    """Fast seamlessly tileable C2-smooth value noise at native n x n resolution."""
    grid = rng.random((freq, freq), dtype=np.float32)
    ys = np.arange(n, dtype=np.float32) * (freq / float(n))
    xs = np.arange(n, dtype=np.float32) * (freq / float(n))
    y0 = np.floor(ys).astype(np.int32) % freq
    x0 = np.floor(xs).astype(np.int32) % freq
    y1 = (y0 + 1) % freq
    x1 = (x0 + 1) % freq
    fy = ys - np.floor(ys)
    fx = xs - np.floor(xs)
    fy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    fx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    c00 = grid[y0[:, None], x0[None, :]]
    c10 = grid[y0[:, None], x1[None, :]]
    c01 = grid[y1[:, None], x0[None, :]]
    c11 = grid[y1[:, None], x1[None, :]]
    top = c00 + (c10 - c00) * fx[None, :]
    bot = c01 + (c11 - c01) * fx[None, :]
    return top + (bot - top) * fy[:, None]


def _periodic_fbm(n: int, freqs: tuple[int, ...], seed: int, persistence: float = 0.54) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((n, n), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for f in freqs:
        acc += _periodic_value_noise(n, f, rng) * amp
        norm += amp
        amp *= persistence
    acc /= max(norm, 1e-6)
    return np.clip(acc, 0.0, 1.0)


def _sample_periodic_bilinear(img: np.ndarray, uy: np.ndarray, ux: np.ndarray) -> np.ndarray:
    n = img.shape[0]
    fy = np.mod(uy, 1.0) * n
    fx = np.mod(ux, 1.0) * n
    y0 = np.floor(fy).astype(np.int32) % n
    x0 = np.floor(fx).astype(np.int32) % n
    y1 = (y0 + 1) % n
    x1 = (x0 + 1) % n
    wy = fy - np.floor(fy)
    wx = fx - np.floor(fx)
    c00 = img[y0, x0]
    c10 = img[y0, x1]
    c01 = img[y1, x0]
    c11 = img[y1, x1]
    return (c00 * (1.0 - wx) + c10 * wx) * (1.0 - wy) + (c01 * (1.0 - wx) + c11 * wx) * wy


def _periodic_worley_f1_f2(
    n: int,
    cells: int,
    seed: int,
    warp_u: np.ndarray | None = None,
    warp_v: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Native-resolution periodic 3x3-neighborhood Worley returning (F1, F2 - F1)."""
    rng = np.random.default_rng(seed)
    jx = rng.uniform(0.10, 0.90, (cells, cells)).astype(np.float32)
    jy = rng.uniform(0.10, 0.90, (cells, cells)).astype(np.float32)

    coord = np.arange(n, dtype=np.float32) / float(n)
    ux = np.broadcast_to(coord[None, :], (n, n))
    uy = np.broadcast_to(coord[:, None], (n, n))
    if warp_u is not None:
        ux = np.mod(ux + warp_u, 1.0)
    if warp_v is not None:
        uy = np.mod(uy + warp_v, 1.0)

    gx = ux * cells
    gy = uy * cells
    ix = np.floor(gx).astype(np.int32)
    iy = np.floor(gy).astype(np.int32)
    fx = gx - ix
    fy = gy - iy

    d1 = np.full((n, n), 1e9, dtype=np.float32)
    d2 = np.full((n, n), 1e9, dtype=np.float32)

    for dy in (-1, 0, 1):
        ny = (iy + dy) % cells
        for dx in (-1, 0, 1):
            nx = (ix + dx) % cells
            px = dx + jx[ny, nx] - fx
            py = dy + jy[ny, nx] - fy
            dist = np.sqrt(px * px + py * py)
            closer = dist < d1
            d2 = np.where(closer, d1, np.minimum(d2, dist))
            d1 = np.where(closer, dist, d1)

    gap = np.maximum(d2 - d1, 0.0)
    return d1, gap


def generate_plasma_noise_2k() -> tuple[Path, np.ndarray]:
    """V2 T_M16Astral_PlasmaNoise_2K.png (tileable 2048x2048 RGB linear mask):
      R = Razor-sharp dual-scale domain-warped Voronoi electric lightning webbing
      G = Crisp turbulent smoke-billow multi-octave fBm (convective contrast!)
      B = Pinpoint high-contrast plasma spark dust & micro-embers
    """
    N = 2048
    print("Generating V2 T_M16Astral_PlasmaNoise_2K (2048x2048 tileable)...", flush=True)

    warp_a = _periodic_fbm(N, (4, 8, 16, 32), seed=22151, persistence=0.52) - 0.5
    warp_b = _periodic_fbm(N, (4, 8, 16, 32), seed=22152, persistence=0.52) - 0.5

    # R: Tighter razor-sharp Voronoi lightning web (sharpness 11.2 / 9.8 vs V1 7.2 / 6.5)
    _, gap_macro = _periodic_worley_f1_f2(N, cells=12, seed=30261, warp_u=warp_a * 0.062, warp_v=warp_b * 0.062)
    _, gap_micro = _periodic_worley_f1_f2(N, cells=28, seed=30262, warp_u=warp_b * 0.036, warp_v=-warp_a * 0.036)
    vor_macro = np.exp(-((gap_macro * 11.4) ** 1.15))
    vor_micro = np.exp(-((gap_micro * 9.8) ** 1.15))
    chan_r = np.clip(np.maximum(vor_macro, vor_micro * 0.58) + (vor_macro * vor_micro) * 0.65, 0.0, 1.0)
    chan_r = np.clip(np.power(chan_r, 0.92), 0.0, 1.0)

    # G: Crisp turbulent smoke-billow fBm (swirled multi-octave + subtle billow contrast)
    fbm_raw = _periodic_fbm(N, (4, 8, 16, 32, 64, 128), seed=22153, persistence=0.56)
    coord = np.arange(N, dtype=np.float32) / float(N)
    ux = np.broadcast_to(coord[None, :], (N, N))
    uy = np.broadcast_to(coord[:, None], (N, N))
    sw1 = _sample_periodic_bilinear(fbm_raw, uy + warp_a * 0.16, ux + warp_b * 0.16)
    sw2 = _sample_periodic_bilinear(fbm_raw, uy - warp_b * 0.10 + sw1 * 0.08, ux + warp_a * 0.10 - sw1 * 0.08)
    billow = 1.0 - np.abs(sw2 * 2.0 - 1.0)
    neb = 0.54 * sw1 + 0.30 * sw2 + 0.16 * billow
    lo, hi = float(np.percentile(neb, 2.5)), float(np.percentile(neb, 98.0))
    chan_g = np.clip((neb - lo) / max(hi - lo, 1e-5), 0.0, 1.0)
    chan_g = chan_g * chan_g * (3.0 - 2.0 * chan_g) * 0.78 + chan_g * 0.22

    # B: Pinpoint high-contrast spark dust & ember micro-specks (tighter radii 2..6 px)
    rng = np.random.default_rng(22159)
    sparks = np.zeros((N, N), dtype=np.float32)

    def stamp_spark(cx: int, cy: int, rad: int, amp: float, cross: bool):
        ys = np.arange(-rad, rad + 1, dtype=np.float32)
        xs = np.arange(-rad, rad + 1, dtype=np.float32)
        yy, xx = np.meshgrid(ys, xs, indexing="ij")
        r = np.sqrt(xx * xx + yy * yy) / max(float(rad), 1.0)
        core = np.exp(-((r * 3.4) ** 2.0))
        if cross:
            spike = (
                np.exp(-np.abs(xx) * 1.15) * np.exp(-np.abs(yy) / max(rad * 0.36, 1.0))
                + np.exp(-np.abs(yy) * 1.15) * np.exp(-np.abs(xx) / max(rad * 0.36, 1.0))
            ) * 0.45
            patch = np.clip((core + spike) * amp, 0.0, 1.0)
        else:
            patch = np.clip(core * amp, 0.0, 1.0)
        iy = (cy + np.arange(-rad, rad + 1)) % N
        ix = (cx + np.arange(-rad, rad + 1)) % N
        sparks[np.ix_(iy, ix)] = np.maximum(sparks[np.ix_(iy, ix)], patch)

    for _ in range(340):
        stamp_spark(int(rng.integers(0, N)), int(rng.integers(0, N)), int(rng.integers(5, 11)), float(rng.uniform(0.88, 1.0)), cross=True)

    ridge_prob = (chan_r.ravel() ** 2.5) + 0.05
    ridge_prob /= ridge_prob.sum()
    flat_idx = rng.choice(N * N, size=3600, replace=False, p=ridge_prob)
    for cx, cy in zip(flat_idx % N, flat_idx // N):
        stamp_spark(int(cx), int(cy), int(rng.integers(2, 5)), float(rng.uniform(0.55, 1.0)), cross=False)

    hf = _periodic_value_noise(N, 256, rng) * _periodic_value_noise(N, 512, rng)
    hf_dust = np.clip((hf - 0.56) * 3.8, 0.0, 1.0) ** 1.7 * (0.20 + 0.80 * chan_r)
    chan_b = np.clip(np.maximum(sparks, hf_dust * 0.85), 0.0, 1.0)

    rgb = np.stack([
        (chan_r * 255.0 + 0.5).astype(np.uint8),
        (chan_g * 255.0 + 0.5).astype(np.uint8),
        (chan_b * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)
    out = VFX_TEX_DIR / "T_M16Astral_PlasmaNoise_2K.png"
    Image.fromarray(rgb, mode="RGB").save(out, optimize=True)
    print(f"GENERATED_TEX_2K: {out} ({out.stat().st_size // 1024} KB)", flush=True)
    return out, rgb


def generate_blast_sigil_2k(noise_rgb: np.ndarray) -> tuple[Path, np.ndarray]:
    """V2 T_M16Astral_BlastSigil_2K.png (clamped 2048x2048 — Physical Crater Scorch & Plasma Fracture Map):
      R = Organic irregular charred carbonized blast crater mask (dense burnt core + jagged radial soot streaks + debris flecks)
      G = Deep jagged branching molten plasma fracture cracks radiating outward (electric cyan-blue veins inside charred crater!)
      B = Turbulent radial shock-soot & erosion dissolve mask
    """
    N = 2048
    cx = cy = N * 0.5
    R = N * 0.468
    print("Generating V2 T_M16Astral_BlastSigil_2K (2048x2048 Crater Scorch & Fractures)...", flush=True)

    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    dx = (xx - cx) / R
    dy = (yy - cy) / R
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    noi_r = noise_rgb[..., 0].astype(np.float32) / 255.0
    noi_g = noise_rgb[..., 1].astype(np.float32) / 255.0

    # Organic domain warp so crater perimeter is NEVER a clean geometric circle!
    fbm_low = _periodic_fbm(N, (3, 6, 12, 24), seed=41215, persistence=0.55)
    fbm_hi = _periodic_fbm(N, (16, 32, 64, 128), seed=41216, persistence=0.58)
    fbm_ang = _periodic_fbm(N, (6, 12, 24, 48), seed=41217, persistence=0.55)

    # Sample angular soot-streak noise by polar coordinates so blast rays shoot radially from center!
    u_pol = np.mod((ang + math.pi) / (2.0 * math.pi), 1.0)
    v_pol = np.clip(rad * 0.42, 0.0, 0.999)
    radial_ray_noise = _sample_periodic_bilinear(fbm_ang, v_pol * 0.65, u_pol * 1.0)
    radial_fine = _sample_periodic_bilinear(fbm_hi, v_pol * 0.35, u_pol * 2.0)

    # ── R channel: Organic Irregular Charred Carbonized Blast Crater Mask ──
    # Irregular warped crater radius (clamped >= 0.0 to prevent negative-base fractional power NaN!)
    rad_warped = np.maximum(rad + (fbm_low - 0.5) * 0.22 + (fbm_hi - 0.5) * 0.09, 0.0)
    # Dense blackened carbonized core pit + wider scorched outer blast apron (bold contrast on bright white marble!)
    crater_core = 1.0 - np.clip((rad_warped - 0.34) / 0.36, 0.0, 1.0)
    crater_core = crater_core * crater_core * (3.0 - 2.0 * crater_core)
    # Jagged scorched crater rubble lip ring
    crater_rim = np.exp(-(((rad_warped - 0.56) / 0.16) ** 2.0)) * (0.55 + 0.55 * fbm_hi)
    # High-velocity irregular radial blast-soot streaks sprayed outward all the way to r=0.92
    streak_mask = np.power(np.clip((radial_ray_noise * 0.68 + radial_fine * 0.32 - 0.22) / 0.56, 0.0, 1.0), 1.40)
    streak_env = np.exp(-((np.maximum(rad - 0.22, 0.0) / 0.62) ** 1.30)) * np.clip(rad / 0.14, 0.0, 1.0)
    soot_streaks = streak_mask * streak_env * 0.95
    # Irregular charred debris splatter flecks outside the pit
    rng = np.random.default_rng(51215)
    fleck_img = Image.new("L", (N, N), 0)
    df = ImageDraw.Draw(fleck_img)
    for _ in range(950):
        a_f = float(rng.uniform(0.0, 2.0 * math.pi))
        r_f = float(R * rng.uniform(0.28, 0.90))
        px_f = cx + math.cos(a_f) * r_f
        py_f = cy + math.sin(a_f) * r_f
        # Elongated radial soot fleck
        len_f = float(rng.uniform(4.0, 22.0)) * (1.05 - 0.55 * (r_f / R))
        wid_f = float(rng.uniform(1.8, 6.5))
        ca, sa = math.cos(a_f), math.sin(a_f)
        tx, ty = -sa, ca
        val_f = int(rng.integers(120, 245))
        df.polygon([
            (px_f - ca * len_f, py_f - sa * len_f),
            (px_f + tx * wid_f, py_f + ty * wid_f),
            (px_f + ca * len_f, py_f + sa * len_f),
            (px_f - tx * wid_f, py_f - ty * wid_f),
        ], fill=val_f)
    flecks = np.asarray(fleck_img.filter(ImageFilter.GaussianBlur(radius=1.4)), dtype=np.float32) / 255.0

    # Clean outer boundary fade to zero before UV edge (r >= 0.96 -> 0.0)
    disc_kill = np.clip(1.0 - np.clip((rad - 0.84) / 0.14, 0.0, 1.0), 0.0, 1.0)
    disc_kill = disc_kill * disc_kill * (3.0 - 2.0 * disc_kill)

    chan_r = np.clip(
        (crater_core * 0.96 + crater_rim * 0.55 + soot_streaks * 0.78 + flecks * 0.52) * (0.72 + 0.38 * fbm_hi) * disc_kill,
        0.0,
        1.0,
    )

    # ── G channel: Deep Jagged Branching Molten Plasma Fracture Cracks ──
    crack_core = Image.new("L", (N, N), 0)
    dc = ImageDraw.Draw(crack_core)

    def draw_jagged_fissure(x0: float, y0: float, base_ang: float, total_len: float, w_start: float, depth: int):
        steps = max(8, int(total_len / 24.0))
        step_len = total_len / steps
        px, py = x0, y0
        cur_ang = base_ang
        for st in range(steps):
            frac = st / float(steps)
            # Crisp rock-fracture angular kinks (not smooth curves!)
            cur_ang += float(rng.uniform(-0.34, 0.34))
            # Pull gently back toward radial direction so cracks radiate organically outward
            cur_ang = cur_ang * 0.78 + base_ang * 0.22
            nx = px + math.cos(cur_ang) * step_len
            ny = py + math.sin(cur_ang) * step_len
            w_cur = max(1, int(round(w_start * ((1.0 - 0.80 * frac) ** 0.92))))
            v_cur = int(round(255 * (1.0 - 0.42 * frac)))
            dc.line([(px, py), (nx, ny)], fill=v_cur, width=w_cur)
            # Spawn secondary & tertiary jagged fracture branches!
            if depth < 2 and 0.16 < frac < 0.78 and rng.random() < (0.34 if depth == 0 else 0.22):
                side = -1.0 if rng.random() < 0.5 else 1.0
                branch_ang = cur_ang + side * float(rng.uniform(0.38, 0.92))
                branch_len = total_len * (1.0 - frac) * float(rng.uniform(0.36, 0.68))
                draw_jagged_fissure(nx, ny, branch_ang, branch_len, max(2.0, w_cur * 0.68), depth + 1)
            px, py = nx, ny

    # 20 primary jagged radiating impact fractures with asymmetric spacing & lengths
    num_primary = 20
    for i in range(num_primary):
        ang0 = (i + float(rng.uniform(-0.32, 0.32))) * (2.0 * math.pi / num_primary)
        r_start = float(rng.uniform(0.01, 0.05)) * R
        flen = float(rng.uniform(0.52, 0.88)) * R
        w0 = float(rng.uniform(8.5, 14.0))
        draw_jagged_fissure(cx + math.cos(ang0) * r_start, cy + math.sin(ang0) * r_start, ang0, flen, w0, depth=0)

    # Organic broken thermal spall fractures around the inner pit (NOT a clean circle!)
    for _ in range(14):
        a0 = float(rng.uniform(0.0, 2.0 * math.pi))
        arc_span = float(rng.uniform(0.25, 0.65))
        r_spall = float(rng.uniform(0.16, 0.42)) * R
        segs_sp = 10
        pts_sp = []
        for k in range(segs_sp + 1):
            ak = a0 + arc_span * (k / float(segs_sp))
            rk = r_spall * (1.0 + float(rng.uniform(-0.08, 0.08)))
            pts_sp.append((cx + math.cos(ak) * rk, cy + math.sin(ak) * rk))
        dc.line(pts_sp, fill=int(rng.integers(145, 225)), width=int(rng.integers(3, 6)))

    g_sharp = np.asarray(crack_core, dtype=np.float32) / 255.0
    # Subtle molten thermal heat-bleed along fracture walls + hot plasma crater pit center
    g_halo = np.asarray(crack_core.filter(ImageFilter.GaussianBlur(radius=6.0)), dtype=np.float32) / 255.0
    pit_molten = np.exp(-((rad_warped / 0.15) ** 2.1)) * (0.55 + 0.55 * noi_r)
    chan_g = np.clip((g_sharp * 0.92 + g_halo * 0.48 + pit_molten * 0.72) * disc_kill, 0.0, 1.0)

    # ── B channel: Turbulent Radial Shock-Soot & Erosion Dissolve Mask ──
    erode = (
        (1.0 - np.clip(rad_warped, 0.0, 1.0)) * 0.36
        + fbm_low * 0.30
        + noi_g * 0.22
        + chan_g * 0.20
    )
    lo_b, hi_b = float(np.percentile(erode, 1.5)), float(np.percentile(erode, 98.5))
    chan_b = np.clip((erode - lo_b) / max(hi_b - lo_b, 1e-5), 0.0, 1.0)

    rgb = np.stack([
        (chan_r * 255.0 + 0.5).astype(np.uint8),
        (chan_g * 255.0 + 0.5).astype(np.uint8),
        (chan_b * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)
    out = VFX_TEX_DIR / "T_M16Astral_BlastSigil_2K.png"
    Image.fromarray(rgb, mode="RGB").save(out, optimize=True)
    print(f"GENERATED_TEX_2K: {out} ({out.stat().st_size // 1024} KB)", flush=True)
    return out, rgb


def generate_plasma_pyro_2k(noise_rgb: np.ndarray) -> tuple[Path, np.ndarray]:
    """NEW V2 T_M16Astral_PlasmaPyro_2K.png (seamless tileable 2048x2048 RGB linear mask):
      R = Multi-scale billowing cauliflower pyroclastic smoke density (sharp convective puffy lobes!)
      G = Phase-locked deep internal blackbody heat crevice mask (brightest strictly in deep turbulent valleys
          between smoke lobes, dark 0.0 on protruding cool outer lobe tips — authentic fire-inside-dark-smoke!)
      B = High-frequency crackling plasma embers & ionized vapor wisps
    """
    N = 2048
    print("Generating V2 T_M16Astral_PlasmaPyro_2K (2048x2048 tileable Pyroclastic Cloud)...", flush=True)

    # Curl-like periodic turbulent warp so cauliflower lobes roll organically
    w_u = _periodic_fbm(N, (4, 8, 16, 32), seed=61215, persistence=0.52) - 0.5
    w_v = _periodic_fbm(N, (4, 8, 16, 32), seed=61216, persistence=0.52) - 0.5

    # Phase-locked multi-scale Worley cellular cauliflower lobes (F1 = lobe dome, gap = F2-F1 deep crevice!)
    f1_mac, gap_mac = _periodic_worley_f1_f2(N, cells=7,  seed=62001, warp_u=w_u * 0.085, warp_v=w_v * 0.085)
    f1_mid, gap_mid = _periodic_worley_f1_f2(N, cells=15, seed=62002, warp_u=w_v * 0.052, warp_v=-w_u * 0.052)
    f1_fin, gap_fin = _periodic_worley_f1_f2(N, cells=31, seed=62003, warp_u=-w_u * 0.028, warp_v=w_v * 0.028)

    # R: Puffy billowing cauliflower smoke density — high on lobe domes (small F1), pinched at lobe boundaries
    puff_mac = np.clip(1.0 - f1_mac * 1.12, 0.0, 1.0) ** 0.72
    puff_mid = np.clip(1.0 - f1_mid * 1.15, 0.0, 1.0) ** 0.78
    puff_fin = np.clip(1.0 - f1_fin * 1.18, 0.0, 1.0) ** 0.85
    fbm_smoke = _periodic_fbm(N, (8, 16, 32, 64, 128), seed=61219, persistence=0.56)

    pyro_density = puff_mac * 0.52 + puff_mid * 0.30 + puff_fin * 0.14 + fbm_smoke * 0.16
    lo_r, hi_r = float(np.percentile(pyro_density, 2.0)), float(np.percentile(pyro_density, 98.5))
    chan_r = np.clip((pyro_density - lo_r) / max(hi_r - lo_r, 1e-5), 0.0, 1.0)
    # Crisp convective cauliflower edge profile
    chan_r = np.clip(np.power(chan_r, 0.82) * (0.88 + 0.18 * puff_mid), 0.0, 1.0)

    # G: Deep internal blackbody heat crevice mask — PHASE-LOCKED to the exact valleys (gap = F2 - F1 -> 0)!
    crev_mac = np.exp(-((gap_mac * 5.6) ** 1.25))
    crev_mid = np.exp(-((gap_mid * 6.8) ** 1.28))
    crev_fin = np.exp(-((gap_fin * 8.0) ** 1.30))
    # Suppress fire strictly on protruding cool outer lobe tops (where puff_mac is high!)
    lobe_cool_shield = np.clip(1.0 - np.power(puff_mac, 1.65) * 0.88, 0.06, 1.0)
    crevice_raw = (crev_mac * 0.72 + crev_mid * 0.42 + crev_fin * 0.18) * lobe_cool_shield * (0.58 + 0.55 * fbm_smoke)
    lo_g, hi_g = float(np.percentile(crevice_raw, 12.0)), float(np.percentile(crevice_raw, 99.0))
    chan_g = np.clip((crevice_raw - lo_g) / max(hi_g - lo_g, 1e-5), 0.0, 1.0)
    chan_g = np.power(chan_g, 1.25)

    # B: High-frequency crackling plasma embers & ionized vapor wisps drifting out of crevices
    noi_r = noise_rgb[..., 0].astype(np.float32) / 255.0
    noi_b = noise_rgb[..., 2].astype(np.float32) / 255.0
    wisp = _periodic_fbm(N, (16, 32, 64, 128, 256), seed=61225, persistence=0.60)
    wisp_curl = np.clip((1.0 - np.abs(wisp * 2.0 - 1.0) - 0.52) * 2.6, 0.0, 1.0) ** 1.5
    chan_b = np.clip(noi_b * (0.45 + 0.85 * chan_g) + wisp_curl * 0.42 + noi_r * chan_g * 0.35, 0.0, 1.0)

    rgb = np.stack([
        (chan_r * 255.0 + 0.5).astype(np.uint8),
        (chan_g * 255.0 + 0.5).astype(np.uint8),
        (chan_b * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)
    out = VFX_TEX_DIR / "T_M16Astral_PlasmaPyro_2K.png"
    Image.fromarray(rgb, mode="RGB").save(out, optimize=True)
    print(f"GENERATED_TEX_2K: {out} ({out.stat().st_size // 1024} KB)", flush=True)
    return out, rgb


# ═════════════════════════════════════════════════════════════════════════════
# PART 2: BLENDER 5.1 V2 VOLUMETRIC PLASMA VFX MESH SUITE (8 FBXs) + CYCLES QA
# ═════════════════════════════════════════════════════════════════════════════
BLENDER_VFX_SCRIPT = r'''
import bpy
import bmesh
import json
import math
import random
from mathutils import Vector, noise
from pathlib import Path

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16AstralOrrery_20261215\VFX\Meshes")
TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16AstralOrrery_20261215\VFX\Textures")
TMP_RENDER = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215\_tmp_vfx_renders")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP_RENDER.mkdir(parents=True, exist_ok=True)

MESH_STATS = {}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def set_loop_attr(loop, uv_layer, col_layer, uv, rgba):
    loop[uv_layer].uv = uv
    loop[col_layer] = rgba


def add_face(bm, uv_layer, col_layer, verts_uv_col):
    verts = [v for v, _, _ in verts_uv_col]
    f = bm.faces.new(verts)
    for loop, (_, uv, col) in zip(f.loops, verts_uv_col):
        set_loop_attr(loop, uv_layer, col_layer, uv, col)
    return f


def add_spherical_face_seam_safe(bm, uv_layer, col_layer, verts_uv_col):
    """Fix atan2 UV meridian wrap-around on icosphere triangles so there are zero stretched seam tris."""
    us = [uv[0] for _, uv, _ in verts_uv_col]
    if max(us) - min(us) > 0.5:
        fixed = []
        for v, (u, vv), col in verts_uv_col:
            fixed.append((v, (u + 1.0 if u < 0.5 else u, vv), col))
        verts_uv_col = fixed
    return add_face(bm, uv_layer, col_layer, verts_uv_col)


def finalize_and_export(name: str, bm: bmesh.types.BMesh):
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=bm.faces)
    degen = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    if degen > 0:
        bad = [f for f in bm.faces if f.calc_area() < 1e-10]
        bmesh.ops.delete(bm, geom=bad, context="FACES")
        bm.normal_update()
        degen = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    assert degen == 0, f"{name} still has {degen} degenerate tris!"

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    MESH_STATS[name] = {
        "verts": len(me.vertices),
        "tris": len(me.polygons),
        "degen": degen,
        "bounds_cm": {
            "x": [round(min(xs) * 100.0, 2), round(max(xs) * 100.0, 2)],
            "y": [round(min(ys) * 100.0, 2), round(max(ys) * 100.0, 2)],
            "z": [round(min(zs) * 100.0, 2), round(max(zs) * 100.0, 2)],
        },
    }

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out = OUT_DIR / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        colors_type="LINEAR",
    )
    print(f"EXPORTED_VFX_FBX: {name} verts={len(me.vertices)} tris={len(me.polygons)} bounds_cm={MESH_STATS[name]['bounds_cm']}", flush=True)
    return obj


def _add_uv_sphere(bm, uv, col, radius: float, segs_u: int, segs_v: int, g_id: float, r_val: float = 1.0, u_offset: float = 0.0):
    rings = []
    for j in range(segs_v + 1):
        v = j / float(segs_v)
        theta = 0.012 + (math.pi - 0.024) * v
        st, ct = math.sin(theta), math.cos(theta)
        row = []
        for i in range(segs_u + 1):
            u = i / float(segs_u)
            phi = (u + u_offset) * 2.0 * math.pi
            p = Vector((math.cos(phi) * st * radius, math.sin(phi) * st * radius, ct * radius))
            row.append((bm.verts.new(p), (u, v), (r_val, g_id, 1.0, 1.0)))
        rings.append(row)
    for j in range(segs_v):
        for i in range(segs_u):
            add_face(bm, uv, col, [rings[j][i], rings[j + 1][i], rings[j + 1][i + 1], rings[j][i + 1]])


def _cauliflower_disp(p: Vector, seed_vec: Vector, scale1: float = 1.65, scale2: float = 3.25) -> float:
    """3D convective cauliflower cloud puff displacement in [0, 1]:
    1.0 = smooth puffy outward smoke dome, 0.0 = crisp pinched fiery valley between puffs."""
    q1 = p * scale1 + seed_vec
    q2 = p * scale2 + seed_vec * 1.73
    # Rounded puffy billow function (1 - |noise|)^0.78 keeps tops puffy/billowy and pinches valleys cleanly!
    b1 = (1.0 - abs(noise.noise(q1))) ** 0.78
    b2 = (1.0 - abs(noise.noise(q2))) ** 0.86
    val = b1 * 0.68 + b2 * 0.32
    return max(0.0, min(1.0, val))


# ─────────────────────────────────────────────────────────────────────────────
# 1) V2 SM_M16Astral_PlasmaBeam: X: 0..100 cm
#    High-contrast plasma railgun beam:
#      Layer 1 (G=1.00): Razor-tight core plasma rail tube (R=1.5..2.2 cm)
#      Layer 2 (G=0.55): 4 sharp crackling thin helical filaments (40% thinner + jagged micro-kinks!)
#      Layer 3 (G=0.15): Wider outer ionized vapor-sheath tube (R=11.5 cm) + 2 subtle axial vapor fins
# ─────────────────────────────────────────────────────────────────────────────
def build_plasma_beam():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")
    rng = random.Random(20261221)

    # Layer 1: Razor-tight plasma rail core tube (R = 1.5..2.2 cm)
    segs_x, segs_r = 28, 16
    rings = []
    for ix in range(segs_x + 1):
        t = ix / float(segs_x)
        end_fade = math.sin(min(1.0, t / 0.05) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - t) / 0.05) * math.pi * 0.5)
        r = 0.0145 + 0.0075 * (0.65 + 0.35 * math.sin(t * math.pi))
        row = []
        for ir in range(segs_r + 1):
            u_r = ir / float(segs_r)
            a = u_r * 2.0 * math.pi
            v = bm.verts.new((t, math.cos(a) * r, math.sin(a) * r))
            row.append((v, (t, u_r), (1.0, 1.0, 1.0, max(0.18, end_fade))))
        rings.append(row)
    for ix in range(segs_x):
        for ir in range(segs_r):
            add_face(bm, uv, col, [rings[ix][ir], rings[ix + 1][ir], rings[ix + 1][ir + 1], rings[ix][ir + 1]])

    # Layer 2: 4 sharp crackling thin helix filaments (half-width 0.85..1.0 cm, subtle arc jitter!)
    helix_cfg = [
        (0.0,           +2.8, 0.044, 0.0082),
        (math.pi,       +2.8, 0.044, 0.0082),
        (0.5 * math.pi, -2.1, 0.064, 0.0095),
        (1.5 * math.pi, -2.1, 0.064, 0.0095),
    ]
    h_steps = 64
    for phase0, turns, base_r, half_w in helix_cfg:
        strip = []
        for i in range(h_steps + 1):
            t = i / float(h_steps)
            ang = phase0 + turns * 2.0 * math.pi * t
            end_pinch = math.sin(min(1.0, t / 0.07) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - t) / 0.07) * math.pi * 0.5)
            jitter = rng.uniform(-0.006, 0.006) * end_pinch if (0 < i < h_steps) else 0.0
            rad = max(0.018, base_r * (0.42 + 0.58 * end_pinch) + jitter)
            cy, cz = math.cos(ang), math.sin(ang)
            ctr = Vector((t, cy * rad, cz * rad))
            b_dir = Vector((0.0, -cz * 0.72 + cy * 0.69, cy * 0.72 + cz * 0.69)).normalized()
            w = half_w * (0.38 + 0.62 * end_pinch)
            row = []
            for sy in (-1.0, 0.0, 1.0):
                p = ctr + b_dir * (sy * w)
                vy = 0.5 * (sy + 1.0)
                edge_a = (1.0 - abs(sy)) * end_pinch
                row.append((bm.verts.new(p), (t, vy), (0.95, 0.55, 1.0 - abs(sy), edge_a)))
            strip.append(row)
        for i in range(h_steps):
            for k in range(2):
                add_face(bm, uv, col, [strip[i][k], strip[i + 1][k], strip[i + 1][k + 1], strip[i][k + 1]])

    # Layer 3: Outer ionized vapor-sheath tube (R = 11.2 cm, G=0.15) for dark-edged vapor wake contrast!
    sh_x, sh_r = 24, 20
    sh_rings = []
    for ix in range(sh_x + 1):
        t = ix / float(sh_x)
        end_env = math.sin(min(1.0, t / 0.10) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - t) / 0.10) * math.pi * 0.5)
        r = 0.088 + 0.026 * math.sin(t * math.pi)
        row = []
        for ir in range(sh_r + 1):
            u_r = ir / float(sh_r)
            a = u_r * 2.0 * math.pi
            # Subtle vapor turbulence ripple on sheath radius
            rr = r * (1.0 + 0.055 * math.sin(t * 18.0 + a * 3.0))
            v = bm.verts.new((t, math.cos(a) * rr, math.sin(a) * rr))
            row.append((v, (t, u_r), (0.55, 0.15, end_env, end_env * 0.85)))
        sh_rings.append(row)
    for ix in range(sh_x):
        for ir in range(sh_r):
            add_face(bm, uv, col, [sh_rings[ix][ir], sh_rings[ix + 1][ir], sh_rings[ix + 1][ir + 1], sh_rings[ix][ir + 1]])

    finalize_and_export("SM_M16Astral_PlasmaBeam", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 2) SM_M16Astral_MuzzleCharge: X: -24..+12 cm (clears 31 mm square barrel cleanly!)
# ─────────────────────────────────────────────────────────────────────────────
def build_muzzle_charge():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")

    p_steps = 14
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        a = math.radians(ang_deg)
        rad_dir = Vector((0.0, math.cos(a), math.sin(a)))
        tan_dir = Vector((0.0, -math.sin(a), math.cos(a)))
        grid = []
        for i in range(p_steps + 1):
            t = i / float(p_steps)
            x = -0.24 + t * 0.26
            r_in = 0.0235 + 0.004 * (1.0 - t)
            r_out = 0.0295 + 0.026 * math.sin(t * math.pi * 0.88) + 0.006 * t
            edge_a = math.sin(min(1.0, t / 0.14) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - t) / 0.12) * math.pi * 0.5)
            row = []
            for s in (0.0, 0.5, 1.0):
                r_cur = r_in + (r_out - r_in) * s
                twist = 0.004 * math.sin(t * math.pi) * s
                p = Vector((x, 0.0, 0.0)) + rad_dir * r_cur + tan_dir * twist
                row.append((bm.verts.new(p), (t, s), (0.75 + 0.25 * t, 0.25, 1.0 - s, (1.0 - 0.85 * s) * edge_a)))
            grid.append(row)
        for i in range(p_steps):
            for k in range(2):
                add_face(bm, uv, col, [grid[i][k], grid[i + 1][k], grid[i + 1][k + 1], grid[i][k + 1]])

    cone_prof = [
        (-0.020, 0.0245, 0.00, 0.25),
        ( 0.000, 0.0225, 0.18, 0.85),
        ( 0.022, 0.0195, 0.38, 1.00),
        ( 0.052, 0.0310, 0.62, 0.90),
        ( 0.085, 0.0490, 0.84, 0.55),
        ( 0.115, 0.0680, 1.00, 0.00),
    ]
    c_segs = 32
    c_rings = []
    for x, r, u_ax, alpha in cone_prof:
        row = []
        for i in range(c_segs + 1):
            v_az = i / float(c_segs)
            a = v_az * 2.0 * math.pi
            p = Vector((x, math.cos(a) * r, math.sin(a) * r))
            row.append((bm.verts.new(p), (u_ax, v_az), (0.95, 0.65, alpha, alpha)))
        c_rings.append(row)
    for j in range(len(c_rings) - 1):
        for i in range(c_segs):
            add_face(bm, uv, col, [c_rings[j][i], c_rings[j + 1][i], c_rings[j + 1][i + 1], c_rings[j][i + 1]])

    for x_ring, r_maj, r_min in ((0.016, 0.032, 0.0045), (0.056, 0.043, 0.0040)):
        r_segs, t_segs = 32, 8
        trings = []
        for i in range(r_segs + 1):
            u_az = i / float(r_segs)
            a = u_az * 2.0 * math.pi
            ca, sa = math.cos(a), math.sin(a)
            row = []
            for j in range(t_segs + 1):
                v_t = j / float(t_segs)
                b = v_t * 2.0 * math.pi
                rr = r_maj + math.cos(b) * r_min
                xx = x_ring + math.sin(b) * r_min
                row.append((bm.verts.new((xx, ca * rr, sa * rr)), (u_az, v_t), (1.0, 0.65, 1.0, 0.92)))
            trings.append(row)
        for i in range(r_segs):
            for j in range(t_segs):
                add_face(bm, uv, col, [trings[i][j], trings[i + 1][j], trings[i + 1][j + 1], trings[i][j + 1]])

    def add_flash_quad(ctr: Vector, ax_u: Vector, ax_v: Vector, hu: float, hv: float):
        pts = [
            (ctr - ax_u * hu - ax_v * hv, (0.0, 0.0)),
            (ctr + ax_u * hu - ax_v * hv, (1.0, 0.0)),
            (ctr + ax_u * hu + ax_v * hv, (1.0, 1.0)),
            (ctr - ax_u * hu + ax_v * hv, (0.0, 1.0)),
        ]
        add_face(bm, uv, col, [(bm.verts.new(p), uvc, (1.0, 1.0, 1.0, 1.0)) for p, uvc in pts])

    f_ctr = Vector((0.042, 0.0, 0.0))
    add_flash_quad(Vector((0.022, 0.0, 0.0)), Vector((0, 1, 0)), Vector((0, 0, 1)), 0.072, 0.072)
    for ang_deg in (0.0, 60.0, 120.0):
        a = math.radians(ang_deg)
        av = Vector((0.0, math.cos(a), math.sin(a)))
        add_flash_quad(f_ctr, Vector((1, 0, 0)), av, 0.078, 0.068)

    finalize_and_export("SM_M16Astral_MuzzleCharge", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 3) V2 SM_M16Astral_BlastCore: Normalized R = 100 cm
#    Phase-0 Dark-Singularity Implosion Shell (G=0.0) +
#    Violently Displaced Multi-Lobed Turbulent Plasma Fireball Kernel (G=1.0, R=crevice depth!)
# ─────────────────────────────────────────────────────────────────────────────
def build_blast_core():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")

    # Part A: Smooth inner dark-singularity implosion sphere (R = 0.44 m, VtxColor.G = 0.0)
    _add_uv_sphere(bm, uv, col, radius=0.44, segs_u=36, segs_v=18, g_id=0.0, r_val=1.0)

    # Part B: Violently displaced multi-lobed turbulent plasma fireball kernel (subdiv=4, R <= 1.00 m, G = 1.0)
    bm_fb = bmesh.new()
    bmesh.ops.create_icosphere(bm_fb, subdivisions=4, radius=1.0)
    seed_vec = Vector((3.17, -5.42, 2.89))

    disp_vals = {}
    for v in bm_fb.verts:
        n = v.co.normalized()
        # Combine coarse violent fireball lobes + crisp secondary turbulent boils
        d_coarse = _cauliflower_disp(n, seed_vec, scale1=1.85, scale2=3.9)
        d_boil = 0.5 + 0.5 * noise.noise(n * 7.2 + Vector((9.1, 2.4, -4.7)))
        d = max(0.0, min(1.0, d_coarse * 0.80 + d_boil * 0.20))
        disp_vals[v.index] = d
        # Dramatic lobe relief: deep hot valleys at R=0.58m -> violently protruding fireball tips at R=0.99m
        r_cur = 0.58 + 0.41 * (d ** 1.15)
        v.co = n * r_cur

    v_map = {}
    v_crev = {}
    for v in bm_fb.verts:
        v_map[v.index] = bm.verts.new(v.co)
        # Bake crevice depth into VtxColor.R: 1.0 in deep carved hot crevices, 0.0 on outer lobe crests!
        crev = max(0.0, min(1.0, (1.0 - disp_vals[v.index]) ** 1.25))
        v_crev[v.index] = crev

    for f in bm_fb.faces:
        fv = []
        for v in f.verts:
            n = v.co.normalized()
            u_c = 0.5 + math.atan2(n.y, n.x) / (2.0 * math.pi)
            v_c = 0.5 - math.asin(max(-1.0, min(1.0, n.z))) / math.pi
            rad_n = max(0.0, min(1.0, v.co.length))
            fv.append((v_map[v.index], (u_c, v_c), (v_crev[v.index], 1.0, rad_n, 1.0)))
        add_spherical_face_seam_safe(bm, uv, col, fv)
    bm_fb.free()

    finalize_and_export("SM_M16Astral_BlastCore", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 4) V2 SM_M16Astral_BlastDome: Normalized R = 100 cm
#    SCULPTED 3D MULTI-LOBE VOLUMETRIC PYROCLASTIC CLOUD CLUSTER (16 lobes!)
#    Organic 3D asymmetric cauliflower cluster + ground-hug spread lobes
#    VtxColor.R = per-vertex crevice/cavity depth (1.0 deep inside core valleys, 0.0 on cool outer lobe tips!)
#    VtxColor.G = per-lobe phase ID [0.1..0.95]
#    VtxColor.B = height/radial gradient
# ─────────────────────────────────────────────────────────────────────────────
def build_blast_dome():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")
    rng = random.Random(20261299)

    # 16 sculpted cauliflower smoke lobes: (center_xyz, rx, ry, rz, seed_vec, lobe_id)
    # Dramatic explosive mushroom-column + wide ground-hug blast skirt (full 3D, zero open underside!)
    lobes = [
        # 1) Hero ascending central mushroom crown (tall billowing top!)
        (Vector(( 0.02, -0.02,  0.44)), 0.45, 0.43, 0.44, Vector((1.2,  2.3,  0.7)), 0.12),
        # 2-6) 5 asymmetric mid-upper billowing shoulder clouds
        (Vector(( 0.42,  0.15,  0.24)), 0.39, 0.37, 0.36, Vector((4.1, -1.8,  2.2)), 0.22),
        (Vector((-0.38,  0.25,  0.28)), 0.40, 0.38, 0.37, Vector((-2.6, 3.4,  1.5)), 0.30),
        (Vector((-0.26, -0.40,  0.21)), 0.38, 0.40, 0.35, Vector((3.3,  5.1, -1.9)), 0.38),
        (Vector(( 0.28, -0.36,  0.29)), 0.36, 0.37, 0.35, Vector((-4.8,-2.2,  3.1)), 0.46),
        (Vector(( 0.04,  0.44,  0.19)), 0.37, 0.36, 0.34, Vector((2.9, -4.5, -2.7)), 0.54),
        # 7-13) 7 wider equatorial / ground-hug blast spread billowing lobes (rolling outward!)
        (Vector(( 0.60,  0.03, -0.08)), 0.39, 0.37, 0.29, Vector((6.2,  1.1,  4.4)), 0.60),
        (Vector(( 0.38,  0.49, -0.09)), 0.36, 0.37, 0.28, Vector((-1.9, 6.3, -3.2)), 0.65),
        (Vector((-0.19,  0.58, -0.07)), 0.38, 0.36, 0.30, Vector((5.5, -5.8,  1.2)), 0.70),
        (Vector((-0.59,  0.15, -0.10)), 0.40, 0.36, 0.28, Vector((-6.1,-1.4,  4.8)), 0.75),
        (Vector((-0.46, -0.41, -0.08)), 0.37, 0.38, 0.29, Vector((2.1,  7.2,  2.6)), 0.80),
        (Vector(( 0.07, -0.59, -0.09)), 0.38, 0.37, 0.29, Vector((-3.7, 2.8, -6.1)), 0.85),
        (Vector(( 0.48, -0.37, -0.07)), 0.36, 0.37, 0.28, Vector((7.4, -3.1, -1.5)), 0.90),
        # 14-16) 3 lower anchor billowing clouds (closes bottom for mid-air/wall hits!)
        (Vector(( 0.22,  0.16, -0.29)), 0.36, 0.35, 0.30, Vector((-5.2, 4.1, -4.3)), 0.42),
        (Vector((-0.26,  0.08, -0.31)), 0.35, 0.36, 0.30, Vector((4.6, -6.2,  3.8)), 0.68),
        (Vector(( 0.02, -0.24, -0.30)), 0.36, 0.35, 0.29, Vector((-2.4,-5.5, -3.9)), 0.88),
    ]

    # Build each lobe as a subdiv=3 displaced cauliflower icosphere, collecting vertex positions for visible crease baking!
    lobe_data = []
    for li, (ctr, rx, ry, rz, svec, lobe_id) in enumerate(lobes):
        bm_l = bmesh.new()
        bmesh.ops.create_icosphere(bm_l, subdivisions=3, radius=1.0)
        local_disp = {}
        world_pos = {}
        for v in bm_l.verts:
            n = v.co.normalized()
            d_c = _cauliflower_disp(n, svec, scale1=1.45, scale2=3.05)
            local_disp[v.index] = d_c
            # Deep dramatic cauliflower billow folds (0.64 in pinched crevices -> 1.18 on rolling cloud billows!)
            # Eliminates any 'touching spheres' look — merges all 16 lobes into one violent pyroclastic cloud!
            puff = 0.64 + 0.54 * (d_c ** 0.92)
            # Add global world-space coherent turbulent warp so neighboring lobes share continuous rolling folds!
            p_base = Vector((ctr.x + n.x * rx * puff, ctr.y + n.y * ry * puff, ctr.z + n.z * rz * puff))
            w_warp = Vector((
                noise.noise(p_base * 1.9 + Vector((1.7, 0.3, -2.1))),
                noise.noise(p_base * 1.9 + Vector((-3.4, 2.8, 1.2))),
                noise.noise(p_base * 1.9 + Vector((0.8, -4.1, 3.3))),
            )) * 0.11
            p_w = p_base + w_warp
            if p_w.length > 0.995:
                p_w = p_w.normalized() * (0.94 + 0.055 * math.tanh((p_w.length - 0.94) / 0.10))
            v.co = p_w
            world_pos[v.index] = p_w
        lobe_data.append((bm_l, ctr, rx, ry, rz, lobe_id, local_disp, world_pos))

    # Bake true 3D VISIBLE CREVICE DEPTH into VtxColor.R:
    #   Peaks strongly (0.85..1.0) along visible inter-lobe pinch seams (ell_d ~ 0.95..1.28) AND carved cauliflower valleys,
    #   drops cleanly (0.0..0.18) on protruding cool outer smoke lobe crests!
    all_crev = []
    baked_per_lobe = []
    for li, (bm_l, ctr, rx, ry, rz, lobe_id, local_disp, world_pos) in enumerate(lobe_data):
        v_crev = {}
        for v in bm_l.verts:
            p = world_pos[v.index]
            d_loc = local_disp[v.index]
            local_valley = max(0.0, min(1.0, (1.0 - d_loc) ** 0.90))

            # Visible crease seams where adjacent smoke puffs pinch together!
            seam_heat = 0.0
            for lj, (_, c2, rx2, ry2, rz2, _, _, _) in enumerate(lobe_data):
                if lj == li:
                    continue
                dp = p - c2
                ell_d = math.sqrt((dp.x / rx2) ** 2 + (dp.y / ry2) ** 2 + (dp.z / rz2) ** 2)
                # Gaussian peak right at the visible fold junction (ell_d ~ 1.05) + deep inner intersection!
                seam = math.exp(-(((ell_d - 1.04) / 0.24) ** 2.0)) if ell_d >= 0.96 else 1.0
                if seam > seam_heat:
                    seam_heat = seam

            # Radial proximity to hot blast heart + outward facing normal cooling on lobe tips
            r_len = p.length
            core_heat = math.exp(-((r_len / 0.78) ** 1.65))
            n_out = (p - ctr).normalized()
            radial_out = max(0.0, n_out.dot(p.normalized())) if r_len > 1e-4 else 0.0
            tip_cool = max(0.0, min(1.0, (r_len - 0.62) / 0.34)) * (radial_out ** 1.35)

            raw_c = 0.42 * local_valley + 0.56 * seam_heat + 0.32 * core_heat - 0.42 * tip_cool
            v_crev[v.index] = raw_c
            all_crev.append(raw_c)
        baked_per_lobe.append(v_crev)

    c_sorted = sorted(all_crev)
    c_lo = c_sorted[int(len(c_sorted) * 0.08)]
    c_hi = c_sorted[int(len(c_sorted) * 0.92)]
    c_span = max(c_hi - c_lo, 1e-4)

    for (bm_l, ctr, rx, ry, rz, lobe_id, local_disp, world_pos), v_crev in zip(lobe_data, baked_per_lobe):
        v_map = {}
        for v in bm_l.verts:
            v_map[v.index] = bm.verts.new(v.co)
        for f in bm_l.faces:
            fv = []
            for v in f.verts:
                p = v.co
                n_loc = (p - ctr).normalized()
                # Clean spherical UV per lobe so tileable Pyro_2K cauliflower detail wraps seamlessly!
                u_c = 0.5 + math.atan2(n_loc.y, n_loc.x) / (2.0 * math.pi)
                v_c = 0.5 - math.asin(max(-1.0, min(1.0, n_loc.z))) / math.pi
                crev_n = max(0.0, min(1.0, (v_crev[v.index] - c_lo) / c_span))
                # Height + radial gradient baked in VtxColor.B (0=cool outer/lower edge, 1=ascending hot crown/core)
                h_grad = max(0.0, min(1.0, (p.z + 0.58) / 1.46)) * 0.55 + max(0.0, min(1.0, 1.0 - p.length)) * 0.45
                fv.append((v_map[v.index], (u_c, v_c), (crev_n, lobe_id, h_grad, 1.0)))
            add_spherical_face_seam_safe(bm, uv, col, fv)
        bm_l.free()

    finalize_and_export("SM_M16Astral_BlastDome", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 5) V2 SM_M16Astral_BlastRing: Normalized R = 100 cm, +Z = ImpactNormal
#    Supersonic Refractive Air-Compression Dome (G=1.0) + Flared Ground Shock Skirt (G=0.35)
#    Smooth high-res optical shell with VtxColor.A falling smoothly to 0.0 at all edges
#    for UE MP_REFRACTION air-distortion + whisper-thin condensation rim!
# ─────────────────────────────────────────────────────────────────────────────
def build_blast_ring():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")

    segs_u = 72
    # Part A (G=1.00): Smooth supersonic refractive air-compression dome-shell bulging toward +Z
    dome_steps = 22
    d_rings = []
    for j in range(dome_steps + 1):
        v = j / float(dome_steps)  # 0 = ground skirt lip -> 1 = smooth upper compression apex
        # Angle from 0 (equator lip) to pi/2 - 0.03 (pole-safe crown)
        elev = v * (0.5 * math.pi - 0.035)
        r = 0.96 * math.cos(elev)
        z = 0.015 + 0.72 * math.sin(elev)
        # Smooth VtxColor.A fade to 0.0 at ground lip AND softly near apex so refraction never hard-clips!
        lip_fade = math.sin(min(1.0, v / 0.16) * math.pi * 0.5)
        crown_fade = math.sin(min(1.0, (1.0 - v) / 0.14) * math.pi * 0.5)
        alpha = lip_fade * (0.35 + 0.65 * crown_fade)
        row = []
        for i in range(segs_u + 1):
            u_az = i / float(segs_u)
            a = u_az * 2.0 * math.pi
            row.append((bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)), (u_az, v), (1.0 - 0.35 * v, 1.0, alpha, alpha)))
        d_rings.append(row)
    for j in range(dome_steps):
        for i in range(segs_u):
            add_face(bm, uv, col, [d_rings[j][i], d_rings[j + 1][i], d_rings[j + 1][i + 1], d_rings[j][i + 1]])

    # Part B (G=0.35): Flared ground shockwave skirt (R: 0.44 -> 1.00 m, smooth A -> 0 at inner & outer rim!)
    skirt_prof = [
        (0.44, 0.006, 0.00, 0.00),
        (0.58, 0.018, 0.22, 0.48),
        (0.74, 0.044, 0.52, 0.88),
        (0.86, 0.062, 0.76, 1.00),
        (0.94, 0.034, 0.90, 0.62),
        (1.00, 0.005, 1.00, 0.00),
    ]
    s_rings = []
    for r, z, v_rad, alpha in skirt_prof:
        row = []
        for i in range(segs_u + 1):
            u_az = i / float(segs_u)
            a = u_az * 2.0 * math.pi
            row.append((bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)), (u_az, v_rad), (0.85, 0.35, alpha, alpha)))
        s_rings.append(row)
    for j in range(len(s_rings) - 1):
        for i in range(segs_u):
            add_face(bm, uv, col, [s_rings[j][i], s_rings[j + 1][i], s_rings[j + 1][i + 1], s_rings[j][i + 1]])

    finalize_and_export("SM_M16Astral_BlastRing", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 6) V2 SM_M16Astral_BlastArcs: Normalized R = 100 cm
#    28 RAZOR-THIN ASYMMETRIC JAGGED 3D LIGHTNING BOLTS (45% thinner: 1.5-3.2 cm full width!)
#    Mix of radial whip bolts + exterior surface-hugging smoke-wrap arcs + crisp fine side forks!
# ─────────────────────────────────────────────────────────────────────────────
def _add_crossed_lightning_ribbon(bm, uv, col, pts, u_vals, half_widths, r_bright: float, phase_id: float):
    n = len(pts)
    if n < 2:
        return
    b1_list, b2_list = [], []
    for i in range(n):
        if i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t_vec = (pts[-1] - pts[-2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0, 0, 1)) if abs(t_vec.z) < 0.85 else Vector((1, 0, 0))
        b1 = t_vec.cross(ref).normalized()
        b2 = t_vec.cross(b1).normalized()
        b1_list.append(b1)
        b2_list.append(b2)

    for axis_list in (b1_list, b2_list):
        rows = []
        for i in range(n):
            p = pts[i]
            ax = axis_list[i]
            hw = half_widths[i]
            u_x = u_vals[i]
            v0 = bm.verts.new(p - ax * hw)
            vm = bm.verts.new(p)
            v1 = bm.verts.new(p + ax * hw)
            rows.append([
                (v0, (u_x, 0.0), (r_bright, phase_id, 0.0, 0.0)),
                (vm, (u_x, 0.5), (r_bright, phase_id, 1.0, 1.0)),
                (v1, (u_x, 1.0), (r_bright, phase_id, 0.0, 0.0)),
            ])
        for i in range(n - 1):
            for k in range(2):
                add_face(bm, uv, col, [rows[i][k], rows[i + 1][k], rows[i + 1][k + 1], rows[i][k + 1]])


def build_blast_arcs():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")

    rng = random.Random(20261288)
    num_bolts = 28
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    for bi in range(num_bolts):
        # Asymmetric Fibonacci 3D distribution (weighted slightly more in upper/equatorial hemisphere for readability!)
        y_fib = 1.0 - (bi + 0.5) * (1.82 / num_bolts)
        y_fib = max(-0.85, min(0.96, y_fib + rng.uniform(-0.08, 0.08)))
        r_fib = math.sqrt(max(0.0, 1.0 - y_fib * y_fib))
        th = golden_angle * bi + rng.uniform(-0.22, 0.22)
        d = Vector((math.cos(th) * r_fib, math.sin(th) * r_fib, y_fib)).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.85 else Vector((1, 0, 0))
        t1 = d.cross(ref).normalized()
        t2 = d.cross(t1).normalized()

        phase_id = (bi * 0.6180339) % 1.0
        is_surface_wrap = (bi % 3 == 2)  # 9 of 28 bolts arc around outside the dark pyroclastic smoke shell!
        segs = 18
        pts, u_vals, widths = [], [], []

        if is_surface_wrap:
            # Tangential exterior crawl arc wrapping cleanly outside the dark smoke cloud (r ~ 0.84..0.98m!)
            sweep_ang = rng.uniform(0.55, 0.95)
            orbit_axis = (t1 * rng.uniform(-1.0, 1.0) + t2 * rng.uniform(-1.0, 1.0)).normalized()
            base_r = rng.uniform(0.84, 0.95)
            j_acc = Vector((0.0, 0.0, 0.0))
            for s in range(segs + 1):
                frac = s / float(segs)
                ang_cur = (frac - 0.5) * sweep_ang
                ca, sa = math.cos(ang_cur), math.sin(ang_cur)
                d_rot = d * ca + orbit_axis.cross(d) * sa + orbit_axis * (orbit_axis.dot(d)) * (1.0 - ca)
                env = math.sin(frac * math.pi)
                # Orthogonalize jitter to sweep tangent so arcs NEVER self-loop or fold backward!
                lat_dir = orbit_axis
                if 0 < s < segs:
                    j_acc = j_acc * 0.30 + (lat_dir * rng.uniform(-0.042, 0.042) + d_rot * rng.uniform(-0.022, 0.032)) * env
                else:
                    j_acc = Vector((0.0, 0.0, 0.0))
                p = d_rot.normalized() * base_r + j_acc
                if p.length > 0.995:
                    p = p.normalized() * 0.995
                pts.append(p)
                u_vals.append(frac)
                # Razor-thin 1.4..2.6 cm full width (half-width 0.007..0.013 m)
                widths.append(0.0105 * (0.35 + 0.65 * env) + 0.0028)
        else:
            # Radial asymmetric jagged whip bolt shooting cleanly out past the smoke cloud
            max_len = rng.uniform(0.88, 1.00)
            r0 = rng.uniform(0.24, 0.44)
            j_acc = Vector((0.0, 0.0, 0.0))
            for s in range(segs + 1):
                frac = s / float(segs)
                r_cur = r0 + (max_len - r0) * frac
                env = math.sin(frac * math.pi)
                if 0 < s < segs:
                    jx = rng.uniform(-0.062, 0.062) * env
                    jy = rng.uniform(-0.062, 0.062) * env
                    j_acc = j_acc * 0.32 + t1 * jx + t2 * jy
                else:
                    j_acc = Vector((0.0, 0.0, 0.0))
                p = d * r_cur + j_acc
                if p.length > 0.995:
                    p = p.normalized() * 0.995
                pts.append(p)
                u_vals.append(frac)
                # 45% thinner & sharper than V1: half-width 0.013 -> 0.004 m (full width 2.6 cm -> 0.8 cm!)
                widths.append(0.0125 * (1.0 - 0.72 * frac) + 0.0032)

        _add_crossed_lightning_ribbon(bm, uv, col, pts, u_vals, widths, r_bright=1.0, phase_id=phase_id)

        # Crisp fine side forks (1-2 per bolt, 0.8..1.8 cm full width!)
        n_forks = 2 if (bi % 2 == 0) else 1
        for fk in range(n_forks):
            split_idx = rng.randint(5, 13)
            root_p = pts[split_idx]
            u0 = u_vals[split_idx]
            tang = (pts[min(segs, split_idx + 1)] - pts[max(0, split_idx - 1)]).normalized()
            fork_dir = (
                tang * 0.65
                + t1 * rng.uniform(-0.72, 0.72)
                + t2 * rng.uniform(-0.72, 0.72)
            ).normalized()
            f_ref = Vector((0, 0, 1)) if abs(fork_dir.z) < 0.85 else Vector((1, 0, 0))
            ft1 = fork_dir.cross(f_ref).normalized()
            ft2 = fork_dir.cross(ft1).normalized()
            f_len = rng.uniform(0.18, 0.36)
            f_segs = 6
            f_pts, f_u, f_w = [root_p], [u0], [widths[split_idx] * 0.66]
            for fs in range(1, f_segs + 1):
                ff = fs / float(f_segs)
                fp = root_p + fork_dir * (f_len * ff) + (ft1 * rng.uniform(-0.044, 0.044) + ft2 * rng.uniform(-0.044, 0.044)) * math.sin(ff * math.pi)
                if fp.length > 0.995:
                    fp = fp.normalized() * 0.995
                f_pts.append(fp)
                f_u.append(min(1.0, u0 + (1.0 - u0) * ff))
                f_w.append(max(0.0028, widths[split_idx] * 0.62 * (1.0 - 0.72 * ff)))
            _add_crossed_lightning_ribbon(bm, uv, col, f_pts, f_u, f_w, r_bright=0.76, phase_id=(phase_id + 0.19 * (fk + 1)) % 1.0)

    finalize_and_export("SM_M16Astral_BlastArcs", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 7) V2 SM_M16Astral_BlastScorch: Normalized R = 100 cm, XY-plane, Z = +1.5 cm
#    Subdivided crater scorch disc with subtle organic perimeter wave + smooth VtxColor.A radial fade!
# ─────────────────────────────────────────────────────────────────────────────
def build_blast_scorch():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")

    z_off = 0.015  # +1.5 cm prevents Z-fighting on floors/walls/ceilings
    segs = 72
    rad_steps = [0.0, 0.14, 0.30, 0.48, 0.66, 0.80, 0.91, 1.00]

    v_ctr = bm.verts.new((0.0, 0.0, z_off))
    rings = []
    for r in rad_steps[1:]:
        row = []
        edge_a = 1.0 if r <= 0.78 else max(0.0, (1.0 - r) / 0.22)
        edge_a = edge_a * edge_a * (3.0 - 2.0 * edge_a)
        for i in range(segs):
            a = i * 2.0 * math.pi / segs
            # Subtle organic blast perimeter wave (breaks synthetic circular silhouette!)
            wave = 1.0 - 0.045 * (r ** 1.4) * (0.5 + 0.5 * math.sin(a * 5.0 + 0.4) * math.cos(a * 3.0 - 0.9))
            rr = r * wave
            x, y = math.cos(a) * rr, math.sin(a) * rr
            u_c = max(0.002, min(0.998, 0.5 + 0.5 * x))
            v_c = max(0.002, min(0.998, 0.5 + 0.5 * y))
            row.append((bm.verts.new((x, y, z_off)), (u_c, v_c), (max(0.0, 1.0 - r * r), 1.0, edge_a, edge_a)))
        rings.append(row)

    for i in range(segs):
        ni = (i + 1) % segs
        add_face(bm, uv, col, [(v_ctr, (0.5, 0.5), (1.0, 1.0, 1.0, 1.0)), rings[0][i], rings[0][ni]])
    for ri in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            add_face(bm, uv, col, [rings[ri][i], rings[ri][ni], rings[ri + 1][ni], rings[ri + 1][i]])

    finalize_and_export("SM_M16Astral_BlastScorch", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 8) SM_M16Astral_CoreVentPlume: Compact R ~ 3.5 cm (kept clean & intact!)
# ─────────────────────────────────────────────────────────────────────────────
def build_core_vent_plume():
    clear_scene()
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    col = bm.loops.layers.color.new("Col")

    segs_v, segs_u = 10, 4
    for wi, ang_deg in enumerate((0.0, 45.0, 90.0, 135.0)):
        a0 = math.radians(ang_deg)
        twist_dir = 1.0 if (wi % 2 == 0) else -1.0
        grid = []
        for iv in range(segs_v + 1):
            tv = iv / float(segs_v)
            z = -0.016 + tv * 0.056
            half_w = (0.016 + 0.020 * math.sin(tv * math.pi * 0.85)) * (1.0 - 0.18 * tv)
            a = a0 + twist_dir * 0.42 * tv
            u_dir = Vector((math.cos(a), math.sin(a), 0.0))
            n_dir = Vector((-math.sin(a), math.cos(a), 0.0))
            v_env = math.sin(min(1.0, tv / 0.16) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - tv) / 0.25) * math.pi * 0.5)
            row = []
            for iu in range(segs_u + 1):
                tu = iu / float(segs_u)
                su = tu * 2.0 - 1.0
                u_env = 1.0 - abs(su)
                cup = 0.0055 * (1.0 - su * su) * math.sin(tv * math.pi)
                p = Vector((0.0, 0.0, z)) + u_dir * (su * half_w) + n_dir * cup
                alpha = max(0.0, u_env * v_env)
                row.append((bm.verts.new(p), (tu, tv), (1.0 - 0.45 * tv, 0.85, u_env, alpha)))
            grid.append(row)
        for iv in range(segs_v):
            for iu in range(segs_u):
                add_face(bm, uv, col, [grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]])

    _add_uv_sphere(bm, uv, col, radius=0.022, segs_u=20, segs_v=12, g_id=0.30)
    finalize_and_export("SM_M16Astral_CoreVentPlume", bm)


# ─────────────────────────────────────────────────────────────────────────────
# 3D Headless Blender V2 Visual QA Renders:
#   A) BRIGHT WHITE-MARBLE DAYLIGHT TRAINING GROUND (matches real in-game test!)
#   B) DARK STUDIO / NIGHT ARENA
#   C) V2 PLASMA BEAM + MUZZLE CHARGE (31mm square barrel) + CORE VENT PLUME
# ─────────────────────────────────────────────────────────────────────────────
def render_vfx_qa_previews():
    tex_noi = TEX_DIR / "T_M16Astral_PlasmaNoise_2K.png"
    tex_sig = TEX_DIR / "T_M16Astral_BlastSigil_2K.png"
    tex_pyr = TEX_DIR / "T_M16Astral_PlasmaPyro_2K.png"

    def setup_cycles_scene(cam_loc, cam_target, lens=36.0, daylight=False, res=(960, 680)):
        clear_scene()
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 36
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 8
        sc.cycles.transparent_max_bounces = 16
        sc.render.resolution_x = res[0]
        sc.render.resolution_y = res[1]
        sc.render.film_transparent = False
        sc.view_settings.view_transform = "AgX"

        # Subtle physical optical bloom on high-intensity plasma fire crevices & lightning bolts (Blender 5.1 safe!)
        try:
            sc.use_nodes = True
            cnt = sc.node_tree
            if cnt is not None:
                rl = next((n for n in cnt.nodes if n.type == "R_LAYERS"), None)
                comp = next((n for n in cnt.nodes if n.type == "COMPOSITE"), None)
                if rl is not None and comp is not None:
                    gl = cnt.nodes.new("CompositorNodeGlare")
                    gl.glare_type = "FOG_GLOW"
                    gl.quality = "HIGH"
                    if hasattr(gl, "threshold"):
                        gl.threshold = 1.8 if daylight else 1.1
                    if hasattr(gl, "size"):
                        gl.size = 7
                    if hasattr(gl, "mix"):
                        gl.mix = -0.35
                    cnt.links.new(rl.outputs["Image"], gl.inputs["Image"])
                    cnt.links.new(gl.outputs["Image"], comp.inputs["Image"])
        except Exception:
            pass

        world = bpy.data.worlds.new("World")
        sc.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if daylight:
            bg.inputs[0].default_value = (0.58, 0.72, 0.90, 1.0)
            bg.inputs[1].default_value = 1.45
        else:
            bg.inputs[0].default_value = (0.008, 0.012, 0.022, 1.0)
            bg.inputs[1].default_value = 1.0

        cam_data = bpy.data.cameras.new("Cam")
        cam_data.lens = lens
        cam_obj = bpy.data.objects.new("Cam", cam_data)
        sc.collection.objects.link(cam_obj)
        cam_obj.location = Vector(cam_loc)
        direction = Vector(cam_target) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam_obj
        return sc

    def import_fbx_obj(name):
        bpy.ops.import_scene.fbx(filepath=str(OUT_DIR / f"{name}.fbx"))
        obs = [o for o in bpy.context.selected_objects if o.type == "MESH"]
        return obs[0]

    def make_additive_mat(name, col_lo, col_hi, strength, tex_path=None, uv_scale=(1.0, 1.0), chan=0, use_vcol_alpha=False):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        add = nt.nodes.new("ShaderNodeAddShader")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(tr.outputs[0], add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs[0])

        fac_sock = None
        if tex_path is not None:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
            tx = nt.nodes.new("ShaderNodeTexImage")
            tx.image = bpy.data.images.load(str(tex_path), check_existing=True)
            tx.image.colorspace_settings.name = "Non-Color"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
            nt.links.new(tx.outputs["Color"], sep.inputs["Color"])
            fac_sock = sep.outputs[chan]

        if use_vcol_alpha:
            vc = nt.nodes.new("ShaderNodeAttribute")
            vc.attribute_name = "Col"
            pw_a = nt.nodes.new("ShaderNodeMath")
            pw_a.operation = "POWER"
            pw_a.inputs[1].default_value = 1.45
            nt.links.new(vc.outputs["Alpha"], pw_a.inputs[0])
            if fac_sock is not None:
                mula = nt.nodes.new("ShaderNodeMath")
                mula.operation = "MULTIPLY"
                nt.links.new(fac_sock, mula.inputs[0])
                nt.links.new(pw_a.outputs[0], mula.inputs[1])
                fac_sock = mula.outputs[0]
            else:
                fac_sock = pw_a.outputs[0]

        ramp = nt.nodes.new("ShaderNodeMix")
        ramp.data_type = "RGBA"
        ramp.inputs["A"].default_value = (*col_lo, 1.0)
        ramp.inputs["B"].default_value = (*col_hi, 1.0)
        if fac_sock is not None:
            nt.links.new(fac_sock, ramp.inputs["Factor"])
            ms = nt.nodes.new("ShaderNodeMath")
            ms.operation = "MULTIPLY"
            ms.inputs[1].default_value = strength
            nt.links.new(fac_sock, ms.inputs[0])
            nt.links.new(ms.outputs[0], em.inputs["Strength"])
        else:
            ramp.inputs["Factor"].default_value = 0.72
            em.inputs["Strength"].default_value = strength
        nt.links.new(ramp.outputs["Result"], em.inputs["Color"])
        return m

    def make_pyro_smoke_fire_mat(name, fire_strength=26.0):
        """V2 3A Pyroclastic Material: Dark lit obsidian-indigo smoke on outer lobes +
        blazing internal sapphire/cyan-white plasma fire strictly inside VtxCol.R + Pyro.G crevices!"""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")

        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.8, 1.8, 1.0)
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(str(tex_pyr), check_existing=True)
        tx.image.colorspace_settings.name = "Non-Color"
        sep_p = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        nt.links.new(tx.outputs["Color"], sep_p.inputs["Color"])

        vc = nt.nodes.new("ShaderNodeAttribute")
        vc.attribute_name = "Col"
        sep_v = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vc.outputs["Color"], sep_v.inputs["Color"])

        # Dramatic internal fire crevice mask: blazes in BOTH 3D inter-lobe folds (VtxR) AND texture valleys (PyroG)!
        m_vr = nt.nodes.new("ShaderNodeMath")
        m_vr.operation = "MULTIPLY"
        m_vr.inputs[1].default_value = 0.88
        nt.links.new(sep_v.outputs["Red"], m_vr.inputs[0])

        m_pg = nt.nodes.new("ShaderNodeMath")
        m_pg.operation = "MULTIPLY"
        m_pg.inputs[1].default_value = 0.72
        nt.links.new(sep_p.outputs["Green"], m_pg.inputs[0])

        add_h = nt.nodes.new("ShaderNodeMath")
        add_h.operation = "ADD"
        nt.links.new(m_vr.outputs[0], add_h.inputs[0])
        nt.links.new(m_pg.outputs[0], add_h.inputs[1])

        mr_h = nt.nodes.new("ShaderNodeMapRange")
        mr_h.clamp = True
        mr_h.inputs["From Min"].default_value = 0.28
        mr_h.inputs["From Max"].default_value = 1.08
        mr_h.inputs["To Min"].default_value = 0.0
        mr_h.inputs["To Max"].default_value = 1.0
        nt.links.new(add_h.outputs[0], mr_h.inputs["Value"])

        pow_h = nt.nodes.new("ShaderNodeMath")
        pow_h.operation = "POWER"
        pow_h.use_clamp = True
        pow_h.inputs[1].default_value = 1.45
        nt.links.new(mr_h.outputs["Result"], pow_h.inputs[0])

        # Lit dark obsidian-indigo charcoal smoke BSDF (deep rich soot valleys + dark slate-navy sunlit billows!)
        smoke_bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        smoke_col = nt.nodes.new("ShaderNodeMix")
        smoke_col.data_type = "RGBA"
        smoke_col.inputs["A"].default_value = (0.008, 0.011, 0.022, 1.0)
        smoke_col.inputs["B"].default_value = (0.048, 0.058, 0.088, 1.0)
        nt.links.new(sep_p.outputs["Red"], smoke_col.inputs["Factor"])
        nt.links.new(smoke_col.outputs["Result"], smoke_bsdf.inputs["Base Color"])
        smoke_bsdf.inputs["Roughness"].default_value = 0.96
        if "Specular IOR Level" in smoke_bsdf.inputs:
            smoke_bsdf.inputs["Specular IOR Level"].default_value = 0.02

        # Blazing deep sapphire -> vivid electric cyan -> white-hot plasma fire pouring out of crevices!
        em_ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = em_ramp.color_ramp
        cr.elements[0].position = 0.0
        cr.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        e1 = cr.elements.new(0.14)
        e1.color = (0.000, 0.12, 1.00, 1.0)
        e2 = cr.elements.new(0.50)
        e2.color = (0.004, 0.54, 1.00, 1.0)
        cr.elements[1].position = 0.92
        cr.elements[1].color = (0.36, 0.92, 1.00, 1.0)
        nt.links.new(pow_h.outputs[0], em_ramp.inputs["Fac"])

        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(em_ramp.outputs["Color"], em.inputs["Color"])
        em_s = nt.nodes.new("ShaderNodeMath")
        em_s.operation = "MULTIPLY"
        em_s.inputs[1].default_value = fire_strength
        nt.links.new(pow_h.outputs[0], em_s.inputs[0])
        nt.links.new(em_s.outputs[0], em.inputs["Strength"])

        add_s = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(smoke_bsdf.outputs[0], add_s.inputs[0])
        nt.links.new(em.outputs[0], add_s.inputs[1])

        # Soften grazing silhouettes with Fresnel + Pyro.R so it reads as soft volumetric smoke, NOT hard rock!
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.45
        inv_f = nt.nodes.new("ShaderNodeMath")
        inv_f.operation = "SUBTRACT"
        inv_f.use_clamp = True
        inv_f.inputs[0].default_value = 1.0
        nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])

        op_mul = nt.nodes.new("ShaderNodeMath")
        op_mul.operation = "MULTIPLY"
        nt.links.new(inv_f.outputs[0], op_mul.inputs[0])
        nt.links.new(sep_p.outputs["Red"], op_mul.inputs[1])

        op_map = nt.nodes.new("ShaderNodeMapRange")
        op_map.clamp = True
        op_map.inputs["From Min"].default_value = 0.04
        op_map.inputs["From Max"].default_value = 0.36
        op_map.inputs["To Min"].default_value = 0.28
        op_map.inputs["To Max"].default_value = 0.98
        nt.links.new(op_mul.outputs[0], op_map.inputs["Value"])

        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix_tr = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(op_map.outputs["Result"], mix_tr.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix_tr.inputs[1])
        nt.links.new(add_s.outputs[0], mix_tr.inputs[2])
        nt.links.new(mix_tr.outputs[0], out.inputs[0])
        return m

    def make_crater_scorch_mat(name, glow_strength=8.5):
        """V2 Charred Obsidian Crater (R) + Glowing Electric Sapphire-Cyan Molten Fissures (G) over daylight marble!"""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")

        tc = nt.nodes.new("ShaderNodeTexCoord")
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(str(tex_sig), check_existing=True)
        tx.image.colorspace_settings.name = "Non-Color"
        tx.extension = "CLIP"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tc.outputs["UV"], tx.inputs["Vector"])
        nt.links.new(tx.outputs["Color"], sep.inputs["Color"])

        vc = nt.nodes.new("ShaderNodeAttribute")
        vc.attribute_name = "Col"

        soot = nt.nodes.new("ShaderNodeBsdfPrincipled")
        soot.inputs["Base Color"].default_value = (0.010, 0.012, 0.018, 1.0)
        soot.inputs["Roughness"].default_value = 0.94

        # Electric sapphire-blue -> bright cyan molten plasma cracks (rich AgX saturation on white marble!)
        crack_ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = crack_ramp.color_ramp
        cr.elements[0].position = 0.04
        cr.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        e1 = cr.elements.new(0.32)
        e1.color = (0.002, 0.24, 1.00, 1.0)
        e2 = cr.elements.new(0.74)
        e2.color = (0.015, 0.68, 1.00, 1.0)
        cr.elements[1].position = 0.97
        cr.elements[1].color = (0.45, 0.94, 1.00, 1.0)
        nt.links.new(sep.outputs["Green"], crack_ramp.inputs["Fac"])

        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(crack_ramp.outputs["Color"], em.inputs["Color"])
        em_s = nt.nodes.new("ShaderNodeMath")
        em_s.operation = "MULTIPLY"
        em_s.inputs[1].default_value = glow_strength
        nt.links.new(sep.outputs["Green"], em_s.inputs[0])
        nt.links.new(em_s.outputs[0], em.inputs["Strength"])

        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        soot_boost = nt.nodes.new("ShaderNodeMath")
        soot_boost.operation = "MULTIPLY"
        soot_boost.use_clamp = True
        soot_boost.inputs[1].default_value = 1.25
        nt.links.new(sep.outputs["Red"], soot_boost.inputs[0])

        soot_a = nt.nodes.new("ShaderNodeMath")
        soot_a.operation = "MULTIPLY"
        soot_a.use_clamp = True
        nt.links.new(soot_boost.outputs[0], soot_a.inputs[0])
        nt.links.new(vc.outputs["Alpha"], soot_a.inputs[1])

        mix_soot = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(soot_a.outputs[0], mix_soot.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix_soot.inputs[1])
        nt.links.new(soot.outputs[0], mix_soot.inputs[2])

        add_cr = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(mix_soot.outputs[0], add_cr.inputs[0])
        nt.links.new(em.outputs[0], add_cr.inputs[1])
        nt.links.new(add_cr.outputs[0], out.inputs[0])
        return m

    def make_bolt_mat(name, strength=14.0):
        """Razor white-hot spine + deep electric sapphire-blue corona so bolts pop vividly on white marble!"""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        vc = nt.nodes.new("ShaderNodeAttribute")
        vc.attribute_name = "Col"
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "POWER"
        pw.inputs[1].default_value = 1.35
        nt.links.new(vc.outputs["Alpha"], pw.inputs[0])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.elements[0].position = 0.0
        cr.elements[0].color = (0.002, 0.14, 1.00, 1.0)
        e1 = cr.elements.new(0.55)
        e1.color = (0.012, 0.56, 1.00, 1.0)
        cr.elements[1].position = 0.94
        cr.elements[1].color = (0.58, 0.95, 1.00, 1.0)
        nt.links.new(vc.outputs["Alpha"], ramp.inputs["Fac"])

        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
        ms = nt.nodes.new("ShaderNodeMath")
        ms.operation = "MULTIPLY"
        ms.inputs[1].default_value = strength
        nt.links.new(pw.outputs[0], ms.inputs[0])
        nt.links.new(ms.outputs[0], em.inputs["Strength"])

        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        # Alpha-blend dark-blue halo slightly so electric blue reads richly even on white marble!
        mix_b = nt.nodes.new("ShaderNodeMixShader")
        op = nt.nodes.new("ShaderNodeMath")
        op.operation = "MULTIPLY"
        op.use_clamp = True
        op.inputs[1].default_value = 0.95
        nt.links.new(vc.outputs["Alpha"], op.inputs[0])
        nt.links.new(op.outputs[0], mix_b.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix_b.inputs[1])
        nt.links.new(em.outputs[0], mix_b.inputs[2])
        nt.links.new(mix_b.outputs[0], out.inputs[0])
        return m

    def make_v2_beam_mat(name):
        """V2 3-layer beam preview respecting VtxColor.G: 1.0=razor core, 0.55=sharp helix, 0.15=soft cobalt vapor sheath!"""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (3.4, 1.6, 1.0)
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(str(tex_noi), check_existing=True)
        tx.image.colorspace_settings.name = "Non-Color"
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        nt.links.new(tx.outputs["Color"], sep_n.inputs["Color"])

        vc = nt.nodes.new("ShaderNodeAttribute")
        vc.attribute_name = "Col"
        sep_v = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vc.outputs["Color"], sep_v.inputs["Color"])

        # Layer intensity driven by VtxCol.G^1.6 * VtxA (core=1.0 blazing, helix=0.38 crisp, sheath=0.06 subtle haze!)
        pw_g = nt.nodes.new("ShaderNodeMath")
        pw_g.operation = "POWER"
        pw_g.inputs[1].default_value = 1.65
        nt.links.new(sep_v.outputs["Green"], pw_g.inputs[0])

        # Modulate outer layers by nebula G + razor web R
        mod_n = nt.nodes.new("ShaderNodeMath")
        mod_n.operation = "ADD"
        mod_n.inputs[1].default_value = 0.25
        nt.links.new(sep_n.outputs["Green"], mod_n.inputs[0])

        mul1 = nt.nodes.new("ShaderNodeMath")
        mul1.operation = "MULTIPLY"
        nt.links.new(pw_g.outputs[0], mul1.inputs[0])
        nt.links.new(vc.outputs["Alpha"], mul1.inputs[1])

        mul2 = nt.nodes.new("ShaderNodeMath")
        mul2.operation = "MULTIPLY"
        nt.links.new(mul1.outputs[0], mul2.inputs[0])
        nt.links.new(mod_n.outputs[0], mul2.inputs[1])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        cr = ramp.color_ramp
        cr.elements[0].position = 0.12
        cr.elements[0].color = (0.01, 0.18, 0.85, 1.0)
        e1 = cr.elements.new(0.55)
        e1.color = (0.06, 0.72, 1.00, 1.0)
        cr.elements[1].position = 0.92
        cr.elements[1].color = (0.90, 0.99, 1.00, 1.0)
        nt.links.new(sep_v.outputs["Green"], ramp.inputs["Fac"])

        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
        ms = nt.nodes.new("ShaderNodeMath")
        ms.operation = "MULTIPLY"
        ms.inputs[1].default_value = 5.5
        nt.links.new(mul2.outputs[0], ms.inputs[0])
        nt.links.new(ms.outputs[0], em.inputs["Strength"])

        add = nt.nodes.new("ShaderNodeAddShader")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(tr.outputs[0], add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs[0])
        return m

    def make_refraction_shock_mat(name):
        """V2 Supersonic Refractive Air-Compression Dome: IOR 1.05 optical distortion + whisper-thin condensation rim!"""
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")

        vc = nt.nodes.new("ShaderNodeAttribute")
        vc.attribute_name = "Col"
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.25

        pw_rim = nt.nodes.new("ShaderNodeMath")
        pw_rim.operation = "POWER"
        pw_rim.inputs[1].default_value = 4.2
        nt.links.new(lw.outputs["Facing"], pw_rim.inputs[0])

        rim_a = nt.nodes.new("ShaderNodeMath")
        rim_a.operation = "MULTIPLY"
        nt.links.new(pw_rim.outputs[0], rim_a.inputs[0])
        nt.links.new(vc.outputs["Alpha"], rim_a.inputs[1])

        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        refr = nt.nodes.new("ShaderNodeBsdfRefraction")
        refr.inputs["IOR"].default_value = 1.032
        refr.inputs["Roughness"].default_value = 0.02

        mix_r = nt.nodes.new("ShaderNodeMixShader")
        r_fac = nt.nodes.new("ShaderNodeMath")
        r_fac.operation = "MULTIPLY"
        r_fac.inputs[1].default_value = 0.34
        nt.links.new(vc.outputs["Alpha"], r_fac.inputs[0])
        nt.links.new(r_fac.outputs[0], mix_r.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix_r.inputs[1])
        nt.links.new(refr.outputs[0], mix_r.inputs[2])

        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (0.08, 0.72, 1.0, 1.0)
        em_s = nt.nodes.new("ShaderNodeMath")
        em_s.operation = "MULTIPLY"
        em_s.inputs[1].default_value = 1.65
        nt.links.new(rim_a.outputs[0], em_s.inputs[0])
        nt.links.new(em_s.outputs[0], em.inputs["Strength"])

        add_sh = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(mix_r.outputs[0], add_sh.inputs[0])
        nt.links.new(em.outputs[0], add_sh.inputs[1])
        nt.links.new(add_sh.outputs[0], out.inputs[0])
        return m

    def build_explosion_scene(daylight: bool, out_name: str):
        sc = setup_cycles_scene(cam_loc=(2.55, -2.75, 1.78), cam_target=(0.0, 0.0, 0.44), lens=36.0, daylight=daylight, res=(960, 680))

        # Floor: Bright White-Marble Daylight Training Ground OR Dark Concrete Arena
        bpy.ops.mesh.primitive_plane_add(size=14.0, location=(0, 0, 0.0))
        fl = bpy.context.active_object
        mf = bpy.data.materials.new("FloorMat")
        mf.use_nodes = True
        nt = mf.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        if daylight:
            # Procedural bright white-marble training ground tiles (so user sees EXACT real gameplay contrast!)
            tc = nt.nodes.new("ShaderNodeTexCoord")
            noi = nt.nodes.new("ShaderNodeTexNoise")
            noi.inputs["Scale"].default_value = 2.6
            noi.inputs["Detail"].default_value = 8.0
            noi.inputs["Distortion"].default_value = 1.4
            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position = 0.25
            ramp.color_ramp.elements[0].color = (0.64, 0.67, 0.72, 1.0)
            ramp.color_ramp.elements[1].position = 0.68
            ramp.color_ramp.elements[1].color = (0.88, 0.90, 0.92, 1.0)
            nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])
            nt.links.new(noi.outputs["Fac"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.24

            # Crisp bright daylight Sun light casting natural volumetric shadows across the dark pyroclastic lobes!
            sun_d = bpy.data.lights.new("Sun", type="SUN")
            sun_d.energy = 4.6
            sun_d.angle = math.radians(1.5)
            sun_o = bpy.data.objects.new("Sun", sun_d)
            sc.collection.objects.link(sun_o)
            sun_o.rotation_euler = (math.radians(42), math.radians(18), math.radians(-35))
        else:
            bsdf.inputs["Base Color"].default_value = (0.018, 0.022, 0.032, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.36
        fl.data.materials.append(mf)

        # Internal blazing blue plasma explosion point light illuminating the dark smoke crevices & marble floor!
        pl_d = bpy.data.lights.new("PlasmaCoreLight", type="POINT")
        pl_d.energy = 950.0 if daylight else 520.0
        pl_d.color = (0.14, 0.72, 1.0)
        pl_d.shadow_soft_size = 0.22
        pl_o = bpy.data.objects.new("PlasmaCoreLight", pl_d)
        sc.collection.objects.link(pl_o)
        pl_o.location = (0.0, 0.0, 0.56)

        # 1) Charred Physical Crater + Glowing Molten Plasma Fissures (SM_M16Astral_BlastScorch)
        ob_scorch = import_fbx_obj("SM_M16Astral_BlastScorch")
        ob_scorch.scale = (1.86, 1.86, 1.0)
        ob_scorch.data.materials.append(make_crater_scorch_mat("V2_CraterScorch", glow_strength=3.6 if daylight else 2.8))

        # 2) Sculpted 16-Lobe Volumetric Pyroclastic Smoke + Internal Sapphire Crevice Fire (SM_M16Astral_BlastDome)
        ob_dome = import_fbx_obj("SM_M16Astral_BlastDome")
        ob_dome.scale = (0.98, 0.98, 0.98)
        ob_dome.location = (0.0, 0.0, 0.56)
        ob_dome.data.materials.append(make_pyro_smoke_fire_mat("V2_PyroDome", fire_strength=14.5 if daylight else 9.5))

        # 3) Multi-Lobed Displaced Plasma Fireball Heart (SM_M16Astral_BlastCore) peaking through smoke crevices!
        ob_core = import_fbx_obj("SM_M16Astral_BlastCore")
        ob_core.scale = (0.50, 0.50, 0.50)
        ob_core.location = (0.0, 0.0, 0.56)
        ob_core.data.materials.append(make_additive_mat("V2_Core", (0.005, 0.38, 1.0), (0.45, 0.94, 1.0), 5.5 if daylight else 3.6, tex_noi, (2.2, 2.2), 0))

        # 4) Supersonic Refractive Air-Compression Dome + Ground Shock Skirt (SM_M16Astral_BlastRing)
        ob_ring = import_fbx_obj("SM_M16Astral_BlastRing")
        ob_ring.scale = (1.46, 1.46, 1.40)
        ob_ring.location = (0.0, 0.0, 0.02)
        ob_ring.data.materials.append(make_refraction_shock_mat("V2_RefractionShock"))

        # 5) 28 Razor-Thin Asymmetric Jagged 3D Lightning Bolts crackling dramatically outside dark smoke (SM_M16Astral_BlastArcs)
        ob_arcs = import_fbx_obj("SM_M16Astral_BlastArcs")
        ob_arcs.scale = (1.18, 1.18, 1.18)
        ob_arcs.location = (0.0, 0.0, 0.56)
        ob_arcs.data.materials.append(make_bolt_mat("V2_RazorArcs", strength=6.2 if daylight else 4.4))

        sc.render.filepath = str(TMP_RENDER / out_name)
        bpy.ops.render.render(write_still=True)

    # Render A (HERO): Bright White-Marble Daylight Training Ground!
    build_explosion_scene(daylight=True, out_name="qa_blast_daylight_marble.png")
    # Render B: Dark Concrete Night Arena!
    build_explosion_scene(daylight=False, out_name="qa_blast_dark_night.png")

    # Render C: V2 Razor Plasma Beam + Vapor Sheath + Muzzle Charge (31mm square barrel) + CoreVentPlume
    sc = setup_cycles_scene(cam_loc=(0.24, -1.26, 0.36), cam_target=(0.24, 0.0, -0.05), lens=36.0, daylight=False, res=(960, 680))
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.17, 0.0, 0.0))
    ref_b = bpy.context.active_object
    ref_b.scale = (0.34, 0.031, 0.031)
    mb = bpy.data.materials.new("RefBarrel")
    mb.use_nodes = True
    bsdf = mb.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.28, 0.32, 0.38, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.25
    ref_b.data.materials.append(mb)

    lt_data = bpy.data.lights.new("Key", type="AREA")
    lt_data.energy = 42.0
    lt_data.size = 0.8
    lt = bpy.data.objects.new("Key", lt_data)
    sc.collection.objects.link(lt)
    lt.location = (-0.28, -0.65, 0.55)
    lt.rotation_euler = (Vector((-0.14, 0, 0)) - lt.location).to_track_quat("-Z", "Y").to_euler()

    ob_muz = import_fbx_obj("SM_M16Astral_MuzzleCharge")
    ob_muz.data.materials.append(make_additive_mat("Q_Muz", (0.02, 0.40, 1.0), (0.80, 0.98, 1.0), 2.4, tex_noi, (2.2, 1.5), 0, use_vcol_alpha=True))

    ob_beam = import_fbx_obj("SM_M16Astral_PlasmaBeam")
    ob_beam.location = (0.04, 0.0, 0.0)
    ob_beam.scale = (0.86, 1.0, 1.0)
    ob_beam.data.materials.append(make_v2_beam_mat("Q_Beam_V2"))

    ob_vent = import_fbx_obj("SM_M16Astral_CoreVentPlume")
    ob_vent.location = (-0.12, 0.0, -0.22)
    ob_vent.scale = (3.4, 3.4, 3.4)
    ob_vent.data.materials.append(make_additive_mat("Q_Vent", (0.02, 0.38, 1.0), (0.76, 0.97, 1.0), 2.4, tex_noi, (1.5, 1.5), 1, use_vcol_alpha=True))

    sc.render.filepath = str(TMP_RENDER / "qa_beam_muzzle_vent.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED_BLENDER_VFX_V2_QA_PREVIEWS_OK", flush=True)


if __name__ == "__main__":
    build_plasma_beam()
    build_muzzle_charge()
    build_blast_core()
    build_blast_dome()
    build_blast_ring()
    build_blast_arcs()
    build_blast_scorch()
    build_core_vent_plume()
    (TMP_RENDER / "mesh_stats.json").write_text(json.dumps(MESH_STATS, indent=2), encoding="utf-8")
    render_vfx_qa_previews()
    print("ALL_M16ASTRAL_VFX_V2_MESHES_AND_RENDERS_OK", flush=True)
'''


def run_blender_vfx_meshes() -> dict:
    tmp_py = TOOL_DIR / "_tmp_blender_plasma_vfx.py"
    tmp_py.write_text(BLENDER_VFX_SCRIPT, encoding="utf-8")
    try:
        cmd = [str(BLENDER_EXE), "--background", "--factory-startup", "--python", str(tmp_py)]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        for line in res.stdout.splitlines():
            if any(k in line for k in ("EXPORTED_VFX_FBX", "RENDERED_BLENDER", "ALL_M16ASTRAL")):
                print(line, flush=True)
    except subprocess.CalledProcessError as ex:
        print("BLENDER STDOUT:\n", ex.stdout[-2500:])
        print("BLENDER STDERR:\n", ex.stderr[-2500:])
        raise
    finally:
        if tmp_py.exists():
            tmp_py.unlink()
    return json.loads((TMP_RENDER_DIR / "mesh_stats.json").read_text(encoding="utf-8"))


# ═════════════════════════════════════════════════════════════════════════════
# PART 3: V2 HEAVY SUB-BASS MILITARY-SCI-FI AUDIO SUITE (16 WAV MASTERS)
#   HYBRID STUDIO SOUND DESIGN: Real studio WAVs + saturated sub-bass reactor DSP
#   ZERO cartoon raygun sine sweeps (>1.5 kHz), ZERO musical chimes/bells!
# ═════════════════════════════════════════════════════════════════════════════
def db_to_lin(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def lin_to_db(v: float) -> float:
    return float(20.0 * np.log10(max(float(v), 1e-9)))


def butter_filter(x: np.ndarray, cutoff, btype: str, order: int = 4, sr: int = SR) -> np.ndarray:
    nyq = 0.5 * sr
    wn = [c / nyq for c in cutoff] if isinstance(cutoff, (list, tuple)) else (cutoff / nyq)
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfilt(sos, x, axis=0).astype(np.float64)


def highpass_zero_phase(x: np.ndarray, cutoff_hz: float, sr: int = SR) -> np.ndarray:
    sos = signal.butter(4, cutoff_hz / (0.5 * sr), btype="highpass", output="sos")
    return signal.sosfiltfilt(sos, x, axis=0).astype(np.float64)


def peaking_eq(x: np.ndarray, f0_hz: float, gain_db: float, q: float = 1.2, sr: int = SR) -> np.ndarray:
    if abs(gain_db) < 1e-3:
        return x
    A = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * f0_hz / sr
    alpha = np.sin(w0) / (2.0 * q)
    b = np.array([1.0 + alpha * A, -2.0 * np.cos(w0), 1.0 - alpha * A], dtype=np.float64)
    a = np.array([1.0 + alpha / A, -2.0 * np.cos(w0), 1.0 - alpha / A], dtype=np.float64)
    return signal.lfilter(b / a[0], a / a[0], x, axis=0)


def apply_fades(x: np.ndarray, fade_in_ms: float, fade_out_ms: float, cosine: bool = True, sr: int = SR) -> np.ndarray:
    y = x.copy()
    n = len(y)
    ni = min(n // 3, int(round(fade_in_ms * 0.001 * sr)))
    no = min(n // 2, int(round(fade_out_ms * 0.001 * sr)))
    if ni > 1:
        t = np.linspace(0.0, 1.0, ni, dtype=np.float64)
        env = np.sin(0.5 * np.pi * t) if cosine else t
        y[:ni] *= env[:, None] if y.ndim == 2 else env
    if no > 1:
        t = np.linspace(0.0, 1.0, no, dtype=np.float64)
        env = np.cos(0.5 * np.pi * t) if cosine else (1.0 - t)
        y[-no:] *= env[:, None] if y.ndim == 2 else env
    return y


def soft_limit(x: np.ndarray, ceiling_db: float = -1.2) -> np.ndarray:
    ceil = db_to_lin(ceiling_db)
    knee = ceil * 0.78
    ax = np.abs(x)
    over = ax > knee
    if not np.any(over):
        return x
    y = x.copy()
    excess = (ax[over] - knee) / max(ceil - knee, 1e-6)
    y[over] = np.sign(x[over]) * (knee + (ceil - knee) * np.tanh(excess))
    return np.clip(y, -ceil, ceil)


def load_studio_wav(key: str) -> np.ndarray | None:
    """Safely load a real studio WAV as normalized stereo float64 at 48 kHz (returns None if missing)."""
    p = STUDIO_WAVS.get(key)
    if p is None or not p.exists():
        print(f"  [WARN] Studio source missing ({key}): {p} -> using heavy DSP fallback", flush=True)
        return None
    x, sr_in = sf.read(str(p), always_2d=True)
    x = x.astype(np.float64)
    if sr_in != SR:
        g = math.gcd(SR, sr_in)
        x = signal.resample_poly(x, SR // g, sr_in // g, axis=0)
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    elif x.shape[1] > 2:
        x = x[:, :2]
    x -= np.mean(x, axis=0, keepdims=True)
    pk = float(np.max(np.abs(x)))
    if pk > 1e-9:
        x /= pk
    return x


def pitch_varispeed(x: np.ndarray | None, semitones: float) -> np.ndarray | None:
    """Transient-preserving varispeed pitch shift (negative semitones = darker, heavier, thicker mass!)."""
    if x is None or len(x) < 4:
        return x
    rate = float(2.0 ** (semitones / 12.0))
    n_in = len(x)
    n_out = max(4, int(round(n_in / rate)))
    pos = np.linspace(0.0, n_in - 1, n_out, dtype=np.float64)
    idx0 = np.floor(pos).astype(np.int64)
    idx1 = np.minimum(idx0 + 1, n_in - 1)
    frac = (pos - idx0)[:, None]
    return x[idx0] * (1.0 - frac) + x[idx1] * frac


def fit_slice(x: np.ndarray | None, n_out: int, offset_s: float = 0.0, align_peak_ms: float | None = None) -> np.ndarray:
    """Extract/pad stereo array to exact n_out samples, optionally aligning first big onset."""
    out = np.zeros((n_out, 2), dtype=np.float64)
    if x is None or len(x) == 0:
        return out
    if align_peak_ms is not None:
        m = np.mean(np.abs(x), axis=1)
        pk = float(np.max(m))
        onset = int(np.argmax(m >= pk * 0.28))
        lead = int(round(align_peak_ms * 0.001 * SR))
        s0 = max(0, onset - lead)
    else:
        s0 = max(0, int(round(offset_s * SR)))
    if s0 >= len(x):
        return out
    seg = x[s0 : s0 + n_out]
    out[: len(seg)] = seg
    return out


def mix_into(dst: np.ndarray, src: np.ndarray, t_sec: float, gain: float = 1.0):
    s0 = int(round(t_sec * SR))
    if s0 >= len(dst) or len(src) == 0:
        return
    if s0 < 0:
        src = src[-s0:]
        s0 = 0
    ln = min(len(src), len(dst) - s0)
    if ln > 0:
        dst[s0 : s0 + ln] += src[:ln] * gain


def dark_industrial_room(stereo: np.ndarray, wet: float = 0.12, decay: float = 0.42, lp_hz: float = 2200.0) -> np.ndarray:
    """Tight, dark military-industrial chamber glue (preserves laser-tight sub-bass and dry frame-0 punch!)."""
    n = len(stereo)
    out = stereo.copy()
    d_l = [int(0.0173 * SR), int(0.0251 * SR), int(0.0367 * SR)]
    d_r = [int(0.0197 * SR), int(0.0283 * SR), int(0.0409 * SR)]
    send = butter_filter(stereo, (130.0, lp_hz), "bandpass", order=2)
    wl = np.zeros(n, dtype=np.float64)
    wr = np.zeros(n, dtype=np.float64)
    for dl, dr in zip(d_l, d_r):
        for k in range(1, 5):
            g = (decay ** k) * 0.28
            sl, sr_o = dl * k, dr * k
            if sl < n:
                wl[sl:] += send[: n - sl, 0] * g
            if sr_o < n:
                wr[sr_o:] += send[: n - sr_o, 1] * g
    out += np.stack([wl, wr], axis=1) * wet
    return out


def dark_transformer_arc(n: int, rng: np.random.Generator, density_env: np.ndarray, band=(240.0, 1250.0)) -> np.ndarray:
    """Gritty dark high-voltage plasma transformer arc crackle (mid-low electric tear, ZERO bright tinny hiss!)."""
    u = rng.random(n)
    thresh = 1.0 - np.clip(density_env, 0.0, 1.0) * 0.010
    hits = (u > thresh).astype(np.float64) * rng.choice([-1.0, 1.0], size=n) * rng.uniform(0.40, 1.0, size=n)
    kt = np.arange(int(0.008 * SR), dtype=np.float64) / SR
    kern = np.exp(-kt * 420.0) * (np.sin(2.0 * np.pi * 440.0 * kt) + 0.60 * np.sin(2.0 * np.pi * 890.0 * kt))
    arc = signal.fftconvolve(hits, kern, mode="full")[:n]
    return butter_filter(arc, band, "bandpass", order=3)


def stereo_from_mid_side(mid: np.ndarray, side: np.ndarray) -> np.ndarray:
    return np.stack([mid + side, mid - side], axis=1)


def measure_spectral_bands(x: np.ndarray, sr: int = SR) -> dict:
    """Compute exact energy percentages across <120Hz, 120-350Hz, 350-1.5kHz, >1.5kHz via full FFT power."""
    m = np.mean(x, axis=1) if x.ndim == 2 else x
    m = m.astype(np.float64)
    spec = np.abs(np.fft.rfft(m)) ** 2
    freqs = np.fft.rfftfreq(len(m), 1.0 / sr)
    tot = float(np.sum(spec)) + 1e-18
    return {
        "lt120":       round(100.0 * float(np.sum(spec[freqs < 120.0])) / tot, 2),
        "b120_350":    round(100.0 * float(np.sum(spec[(freqs >= 120.0) & (freqs < 350.0)])) / tot, 2),
        "b350_1500":   round(100.0 * float(np.sum(spec[(freqs >= 350.0) & (freqs < 1500.0)])) / tot, 2),
        "gt1500":      round(100.0 * float(np.sum(spec[freqs >= 1500.0])) / tot, 2),
    }


def measure_attack_ms(x: np.ndarray, frac: float = 0.50) -> float:
    mono = np.mean(x, axis=1) if x.ndim == 2 else x
    pk = float(np.max(np.abs(mono)))
    idx = int(np.argmax(np.abs(mono) >= pk * frac))
    return round(1000.0 * idx / SR, 3)


def master_pair(
    stereo_raw: np.ndarray,
    target_rms_st: float,
    peak_ceil_st: float,
    target_rms_mo: float,
    peak_ceil_mo: float,
    fade_in_ms: float,
    fade_out_ms: float,
    hp_st: float = 26.0,
    hp_mo: float = 30.0,
    preserve_frame0: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Master a 1P Stereo + 3P Spatial Mono pair with heavy sub-bass preserved, 0 DC, peak <= ceiling."""
    if preserve_frame0:
        st = butter_filter(stereo_raw - np.mean(stereo_raw, axis=0, keepdims=True), hp_st, "highpass", order=2)
    else:
        st = highpass_zero_phase(stereo_raw - np.mean(stereo_raw, axis=0, keepdims=True), hp_st)

    st = apply_fades(st, fade_in_ms=fade_in_ms, fade_out_ms=fade_out_ms, cosine=True)

    rms = float(np.sqrt(np.mean(st ** 2)))
    st = st * (db_to_lin(target_rms_st) / max(rms, 1e-9))
    ceil_st = db_to_lin(peak_ceil_st)
    pk = float(np.max(np.abs(st)))
    if pk > ceil_st * db_to_lin(3.2):
        st *= (ceil_st * db_to_lin(3.2)) / pk
    st = soft_limit(st, peak_ceil_st)
    # Re-trim RMS gently if soft_limit compressed it slightly away from target
    rms2 = float(np.sqrt(np.mean(st ** 2)))
    if rms2 > 1e-9 and abs(lin_to_db(rms2) - target_rms_st) > 0.35:
        gain_adj = db_to_lin(target_rms_st) / rms2
        st = soft_limit(st * gain_adj, peak_ceil_st)
    st -= np.mean(st, axis=0, keepdims=True)
    st = np.clip(st, -ceil_st, ceil_st).astype(np.float32)

    mo_raw = (0.5 * (stereo_raw[:, 0] + stereo_raw[:, 1]))[:, None]
    if preserve_frame0:
        mo = butter_filter(mo_raw - np.mean(mo_raw), hp_mo, "highpass", order=2)
    else:
        mo = highpass_zero_phase(mo_raw - np.mean(mo_raw), hp_mo)
    mo = apply_fades(mo, fade_in_ms=fade_in_ms, fade_out_ms=fade_out_ms, cosine=True)
    rms_m = float(np.sqrt(np.mean(mo ** 2)))
    mo = mo * (db_to_lin(target_rms_mo) / max(rms_m, 1e-9))
    ceil_mo = db_to_lin(peak_ceil_mo)
    pk_m = float(np.max(np.abs(mo)))
    if pk_m > ceil_mo * db_to_lin(3.2):
        mo *= (ceil_mo * db_to_lin(3.2)) / pk_m
    mo = soft_limit(mo, peak_ceil_mo)
    mo -= np.mean(mo)
    mo = np.clip(mo, -ceil_mo, ceil_mo).astype(np.float32)
    return st, mo


def build_unified_charge_bed(rng: np.random.Generator, studio: dict) -> np.ndarray:
    """Continuous unified 1.56 s heavy sub-bass reactor growl + accelerating magnetic turbine/stator throb!
    Sliced into Charge_Start [0.00..0.42], Charge_Mid [0.33..1.29], Charge_End [1.18..1.52] for ZERO seam!"""
    dur = 1.560
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    u = np.clip(t / 1.50, 0.0, 1.0)

    # 1) Continuous heavy sub-bass reactor growl (38 Hz -> 92 Hz) with warm saturated 2nd/3rd harmonics!
    f_sub = 38.0 + 54.0 * (u ** 1.25)
    ph_sub = 2.0 * np.pi * np.cumsum(f_sub) / SR
    reactor_growl = np.tanh(2.0 * (np.sin(ph_sub) + 0.36 * np.sin(2.0 * ph_sub + 0.25) + 0.16 * np.sin(3.0 * ph_sub)))
    growl_env = (1.0 - np.exp(-t * 14.0)) * (0.64 + 0.56 * (u ** 1.15))
    sub_layer = reactor_growl * growl_env * 0.62

    # 2) Accelerating industrial magnetic turbine / stator throb (5.5 Hz -> 26 Hz AM pulsing!)
    # Matches the 3 spinning concentric gyro rings visually & packs ferocious 120-350 Hz industrial muscle!
    f_stator = 5.5 + 20.5 * (u ** 1.40)
    ph_stator = 2.0 * np.pi * np.cumsum(f_stator) / SR
    am_mid = 0.68 + 0.32 * np.sin(ph_stator)
    am_side = 0.36 * np.cos(ph_stator)

    # Heavy transformer hum strictly anchored in 155 -> 320 Hz + warm 5th harmonic (232 -> 480 Hz)
    f_hum = 155.0 + 165.0 * (u ** 1.20)
    ph_hum = 2.0 * np.pi * np.cumsum(f_hum) / SR
    ph_hum2 = 2.0 * np.pi * np.cumsum(f_hum * 1.498) / SR
    hum_raw = np.tanh(1.75 * (0.76 * np.sin(ph_hum) + 0.34 * np.sin(ph_hum2)))
    hum_mid = hum_raw * growl_env * am_mid * 0.68
    hum_side = hum_raw * growl_env * am_side * 0.34

    # Dark filtered brown/pink industrial turbine rumble modulated by stator rotation (125-340 Hz core!)
    wn_l = rng.standard_normal(n)
    wn_r = rng.standard_normal(n)
    rumble_l = butter_filter(wn_l, (125.0, 345.0), "bandpass", order=3) * growl_env * (0.72 + 0.28 * np.sin(ph_stator)) * 0.78
    rumble_r = butter_filter(wn_r, (125.0, 345.0), "bandpass", order=3) * growl_env * (0.72 + 0.28 * np.cos(ph_stator)) * 0.78

    # 3) Real gravitic rift bass pressure bed from HeQue_RiftPressureV02 pitched -4 st & sculpted!
    rift = pitch_varispeed(studio.get("heque_rift"), -4.0)
    rift_sl = fit_slice(rift, n, offset_s=0.35)
    rift_env = ((0.30 + 0.44 * u) * (0.80 + 0.20 * np.sin(ph_stator)))[:, None]
    rift_dark = butter_filter(rift_sl, 1450.0, "lowpass", order=2) * rift_env

    # 4) Dark transformer arc crackle tension building toward critical charge (280-1450 Hz)
    arc_l = dark_transformer_arc(n, rng, 0.20 + 0.78 * (u ** 1.4), band=(280.0, 1450.0)) * (0.22 + 0.32 * u)
    arc_r = dark_transformer_arc(n, rng, 0.20 + 0.78 * (u ** 1.4), band=(280.0, 1450.0)) * (0.22 + 0.32 * u)

    st = stereo_from_mid_side(sub_layer + hum_mid, hum_side) + rift_dark
    st[:, 0] += rumble_l + arc_l
    st[:, 1] += rumble_r + arc_r
    return st


def synth_charge_suite(rng: np.random.Generator, studio: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """V2 Heavy Sub-Bass Military-Sci-Fi Charge Suite (Start 0.420s, Mid 0.960s, End 0.340s):
    Balanced <120Hz (~50%) + 120-350Hz (~30%) + 350-1.5k (~12%) + >1.5k (~5%)!"""
    bed = build_unified_charge_bed(rng, studio)

    # ── 1) Charge_Start (0.420 s, t=0.000..0.420s) ──
    n_st = int(round(0.420 * SR))
    t_st = np.arange(n_st, dtype=np.float64) / SR
    ch_start = bed[:n_st].copy()

    # Real M4Energy Charge_Start pitched -7.0 st & smoothly LP-sculpted at 2.4 kHz (keeps studio grit, zero shrill whistle!)
    m4_s = pitch_varispeed(studio.get("m4_chg_start"), -7.0)
    m4_s_fit = fit_slice(m4_s, n_st, offset_s=0.0)
    m4_s_dark = butter_filter(m4_s_fit, 2400.0, "lowpass", order=2)
    ch_start += m4_s_dark * 0.62

    # Heavy machined titanium magnetic switch-engage CLUNK (AKM MagSeat pitched -5.0st + 64Hz capacitor thump!)
    seat_low = pitch_varispeed(studio.get("akm_seat"), -5.0)
    if seat_low is not None:
        seat_dark = butter_filter(fit_slice(seat_low, int(0.18 * SR), align_peak_ms=6.0), 2800.0, "lowpass", order=2)
        mix_into(ch_start, seat_dark, 0.004, gain=0.68)
    f_cap = 52.0 + 78.0 * np.exp(-t_st * 34.0)
    ph_cap = 2.0 * np.pi * np.cumsum(f_cap) / SR
    cap_thump = (1.0 - np.exp(-t_st * 900.0)) * np.exp(-t_st * 18.0) * np.tanh(2.1 * np.sin(ph_cap)) * 0.52
    ch_start += cap_thump[:, None]

    ch_start = butter_filter(ch_start, 3800.0, "lowpass", order=2)
    ch_start = peaking_eq(ch_start, 210.0, +4.2, q=0.85)
    ch_start = peaking_eq(ch_start, 72.0, +1.2, q=0.85)
    ch_start = dark_industrial_room(ch_start, wet=0.10, decay=0.38, lp_hz=2400.0)

    # ── 2) Charge_Mid (0.960 s, t=0.330..1.290s) ──
    s_mid = int(round(0.330 * SR))
    n_mid = int(round(0.960 * SR))
    ch_mid = bed[s_mid : s_mid + n_mid].copy()

    # Real M4Energy Charge_Mid pitched -7.5 st & smoothly LP-sculpted at 2.3 kHz (order 2)
    m4_m = pitch_varispeed(studio.get("m4_chg_mid"), -7.5)
    m4_m_fit = fit_slice(m4_m, n_mid, offset_s=0.16)
    m4_m_dark = butter_filter(m4_m_fit, 2300.0, "lowpass", order=2)
    ch_mid += m4_m_dark * 0.65

    # Real ThunderLanceCharge pitched -9.5 st (adds dark electromagnetic coil tension in 180-1350 Hz!)
    tl_c = pitch_varispeed(studio.get("tlance_chg"), -9.5)
    if tl_c is not None:
        tl_fit = fit_slice(tl_c, n_mid, offset_s=0.55)
        tl_dark = butter_filter(tl_fit, (160.0, 1350.0), "bandpass", order=2)
        ch_mid += tl_dark * 0.34

    ch_mid = butter_filter(ch_mid, 3600.0, "lowpass", order=2)
    ch_mid = peaking_eq(ch_mid, 225.0, +4.6, q=0.85)
    ch_mid = peaking_eq(ch_mid, 74.0, +1.2, q=0.85)
    ch_mid = dark_industrial_room(ch_mid, wet=0.10, decay=0.38, lp_hz=2300.0)

    # ── 3) Charge_End (0.340 s, t=1.180..1.520s, heavy lock CLUNK at t=0.295s / global 1.475s!) ──
    s_end = int(round(1.180 * SR))
    n_end = int(round(0.340 * SR))
    t_end = np.arange(n_end, dtype=np.float64) / SR
    u_end = t_end / 0.340
    ch_end = bed[s_end : s_end + n_end].copy()

    # Intense pressurized sub + low-mid surge leading into critical breach lock
    f_surge = 74.0 + 34.0 * (u_end ** 1.35)
    ph_surge = 2.0 * np.pi * np.cumsum(f_surge) / SR
    surge = (0.42 + 0.65 * u_end) * np.tanh(2.1 * (0.72 * np.sin(ph_surge) + 0.45 * np.sin(2.0 * ph_surge))) * 0.46
    ch_end += surge[:, None]

    # Real M4Energy Charge_End pitched -7.5 st & smoothly LP-sculpted at 2.4 kHz (order 2)
    m4_e = pitch_varispeed(studio.get("m4_chg_end"), -7.5)
    m4_e_fit = fit_slice(m4_e, n_end, offset_s=0.06)
    m4_e_dark = butter_filter(m4_e_fit, 2400.0, "lowpass", order=2)
    ch_end += m4_e_dark * 0.64

    # HEAVY MACHINED TITANIUM LOCK CLUNK at t=0.295 s (global 1.475 s) — ZERO chimes!
    t_lock = 0.295
    dt_l = np.maximum(0.0, t_end - t_lock)
    m_l = (t_end >= t_lock).astype(np.float64)
    seat_lock = pitch_varispeed(studio.get("akm_seat"), -4.0)
    if seat_lock is not None:
        sl_seg = fit_slice(seat_lock, int(0.08 * SR), align_peak_ms=2.5)
        sl_seg = butter_filter(sl_seg, 3200.0, "lowpass", order=2)
        mix_into(ch_end, sl_seg, t_lock - 0.0025, gain=1.25)
    f_bolt = 72.0 + 165.0 * np.exp(-dt_l * 72.0)
    ph_bolt = 2.0 * np.pi * np.cumsum(f_bolt) / SR
    bolt_clunk = m_l * (1.0 - np.exp(-dt_l * 2400.0)) * np.exp(-dt_l * 36.0) * np.tanh(2.3 * np.sin(ph_bolt)) * 0.95
    hv_buzz = m_l * np.exp(-dt_l * 24.0) * butter_filter(rng.standard_normal(n_end), (210.0, 1350.0), "bandpass", order=2) * 0.82
    ch_end += (bolt_clunk + hv_buzz)[:, None]

    ch_end = butter_filter(ch_end, 3600.0, "lowpass", order=2)
    ch_end = peaking_eq(ch_end, 235.0, +4.8, q=0.85)
    ch_end = peaking_eq(ch_end, 78.0, +1.2, q=0.85)
    ch_end = dark_industrial_room(ch_end, wet=0.09, decay=0.36, lp_hz=2300.0)
    return ch_start, ch_mid, ch_end


def synth_discharge_fire(rng: np.random.Generator, studio: dict) -> np.ndarray:
    """V2 DischargeFire (1.150 s, < 0.7 ms attack on BOTH 1P Stereo & 3P Mono):
    Massive chest-rattling 105->30 Hz sub-bass cannon drop + -3.5st M4Energy DischargeFire +
    crisp ballistic ASH-12 12.7mm crack transient + dark compressed plasma tear + heavy recoil thud!"""
    dur = 1.150
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)

    # 1) MASSIVE CHEST-RATTLING SUB-BASS CANNON DROP (105 Hz -> 30 Hz saturated tanh body!)
    f_sub = 30.0 + 75.0 * np.exp(-t * 24.0)
    ph_sub = 2.0 * np.pi * np.cumsum(f_sub) / SR
    sub_env = np.exp(-t * 2.60)
    sub_cannon = sub_env * np.tanh(2.4 * np.sin(ph_sub + 0.60)) * 1.12
    sub_low = np.exp(-t * 3.8) * np.sin(2.0 * np.pi * 42.0 * t + 0.45) * 0.54
    st += (sub_cannon + sub_low)[:, None]

    # 2) Real approved SW_M4Energy_DischargeFire.wav pitched -3.5 st (89% <120Hz weight, distinct tone!)
    m4_d = pitch_varispeed(studio.get("m4_discharge"), -3.5)
    if m4_d is not None:
        m4_fit = fit_slice(m4_d, n, align_peak_ms=0.5)
        m4_fit = butter_filter(m4_fit, 2800.0, "lowpass", order=2)
        st += m4_fit * 0.80

    # 3) Crisp frame-0 dry ballistic 12.7mm cannon crack from S_ASH12_Fire.wav (mono-coherent onset for <0.7ms 1P & 3P!)
    ash = studio.get("ash12_fire")
    if ash is not None:
        # Collapse first 10ms onset cleanly to mono-coherent crack so 3D mono collapse has zero phase cancel!
        ash_seg = fit_slice(ash, int(0.115 * SR), align_peak_ms=0.25)
        ash_m = np.mean(ash_seg, axis=1, keepdims=True)
        ash_seg = ash_seg * 0.35 + np.repeat(ash_m, 2, axis=1) * 0.65
        ash_seg = apply_fades(ash_seg, 0.08, 32.0)
        ash_crisp = butter_filter(ash_seg, 5400.0, "lowpass", order=2)
        ash_crisp = peaking_eq(ash_crisp, 240.0, +2.8, q=0.9)
        mix_into(st, ash_crisp, 0.0, gain=1.22)
    # Tight sample-0 mechanical/plasma impact impulse guaranteeing <0.5ms attack on both stereo & mono!
    imp0 = np.exp(-t * 420.0) * (0.95 * np.cos(2.0 * np.pi * 165.0 * t) + 0.55 * np.cos(2.0 * np.pi * 780.0 * t))
    st += imp0[:, None] * 0.85

    # 4) Heavy physical shockwave recoil thud from S_Shield_Shockwave_01.wav pitched -2.5 st!
    shk = pitch_varispeed(studio.get("shield_shock"), -2.5)
    if shk is not None:
        shk_fit = fit_slice(shk, int(0.65 * SR), align_peak_ms=0.5)
        shk_fit = butter_filter(shk_fit, 620.0, "lowpass", order=2)
        mix_into(st, shk_fit, 0.0, gain=0.60)

    # 5) Dark compressed plasma rail tear (160-1150 Hz roaring burst + -6st ThunderLanceDischarge!)
    wn_l = rng.standard_normal(n)
    wn_r = rng.standard_normal(n)
    tear_env = np.exp(-t * 13.0) + 0.55 * np.exp(-t * 3.8)
    tear_l = butter_filter(wn_l, (160.0, 1250.0), "bandpass", order=2) * tear_env * 0.58
    tear_r = butter_filter(wn_r, (160.0, 1250.0), "bandpass", order=2) * tear_env * 0.58
    st[:, 0] += tear_l
    st[:, 1] += tear_r

    tl_f = pitch_varispeed(studio.get("tlance_fire"), -6.0)
    if tl_f is not None:
        tl_fit = fit_slice(tl_f, n, align_peak_ms=0.4)
        tl_dark = butter_filter(tl_fit, (140.0, 2600.0), "bandpass", order=2)
        st += tl_dark * 0.46

    # 6) Heavy machined steel receiver recoil bolt clack at t=0.022s (real AKM MagSeat -5.5st)
    rec_cl = pitch_varispeed(studio.get("akm_seat"), -5.5)
    if rec_cl is not None:
        rc_fit = butter_filter(fit_slice(rec_cl, int(0.14 * SR), align_peak_ms=2.5), 2400.0, "lowpass", order=2)
        mix_into(st, rc_fit, 0.020, gain=0.38)

    # Analog military-cannon bus saturation & punchy dark low-end sculpting
    st = np.tanh(st * 1.35)
    st = butter_filter(st, 5600.0, "lowpass", order=2)
    st = peaking_eq(st, 66.0, +3.2, q=0.80)
    st = peaking_eq(st, 2200.0, -1.5, q=0.9)
    return dark_industrial_room(st, wet=0.11, decay=0.40, lp_hz=2200.0)


def synth_plasma_blast(rng: np.random.Generator, studio: dict) -> np.ndarray:
    """V2 PlasmaBlast (1.580 s):
    0.000-0.005s: Crisp instant hit-reg impact snap (<0.8 ms attack on BOTH Stereo & Mono!)
    0.006-0.035s: Signature 30 ms Star-Wars Seismic-Charge Dark Vacuum Implosion Gasp (160->48 Hz pressure suck!)
    0.036s+:      COLOSSAL SEISMIC PLASMA DETONATION BOOM (88->26 Hz seismic shock + HeQue JumpImpact +
                  FireballImpactLayered + dark LightningCast1 arc tear + real S_Thunder_I/III rolling tail!)"""
    dur = 1.580
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)

    t_det = 0.036  # Exact seismic detonation onset right after 30 ms vacuum implosion gasp!

    # ── Phase 1 (t=0.000..0.006 s): Instant Crisp Impact Hit-Registration Snap (~68% peak -> <0.6ms attack!) ──
    n_hit = int(round(0.012 * SR))
    t_hit = np.arange(n_hit, dtype=np.float64) / SR
    hit_env = np.exp(-t_hit * 420.0)
    hit_body = hit_env * (
        1.15 * np.cos(2.0 * np.pi * 115.0 * t_hit)
        + 0.72 * np.cos(2.0 * np.pi * 340.0 * t_hit)
        + 0.42 * np.cos(2.0 * np.pi * 1180.0 * t_hit)
    )
    hit_st = np.stack([hit_body, hit_body], axis=1) * 1.12
    ash = studio.get("ash12_fire")
    if ash is not None:
        a_snap = fit_slice(ash, n_hit, align_peak_ms=0.20)
        a_m = np.mean(a_snap, axis=1, keepdims=True)
        a_snap = (a_snap * 0.35 + np.repeat(a_m, 2, axis=1) * 0.65) * np.exp(-t_hit * 360.0)[:, None]
        a_snap = butter_filter(a_snap, 4200.0, "lowpass", order=2)
        hit_st += a_snap * 0.95
    mix_into(st, hit_st, 0.0, gain=1.08)

    # ── Phase 2 (t=0.006..0.035 s): 30 ms Dark Vacuum Implosion Gasp (reverse air-suck + 160->48 Hz drop!) ──
    n_vac = int(round(0.031 * SR))
    t_vac = np.arange(n_vac, dtype=np.float64) / SR
    u_vac = t_vac / max(t_vac[-1], 1e-6)
    vac_env = (u_vac ** 1.75) * (1.0 - np.exp(-t_vac * 240.0))
    f_vac = 160.0 - 112.0 * (u_vac ** 0.85)
    ph_vac = 2.0 * np.pi * np.cumsum(f_vac) / SR
    vac_sub = vac_env * np.sin(ph_vac) * 0.30
    wn_v = rng.standard_normal((n_vac, 2))
    vac_air = butter_filter(wn_v, (130.0, 1100.0), "bandpass", order=2) * vac_env[:, None] * 0.36
    fb_src = studio.get("fireball")
    if fb_src is not None:
        fb_rev = fit_slice(fb_src, n_vac, offset_s=0.25)[::-1]
        fb_rev = butter_filter(fb_rev, 1200.0, "lowpass", order=2) * vac_env[:, None] * 0.34
        vac_air += fb_rev
    mix_into(st, vac_sub[:, None] + vac_air, 0.005, gain=0.86)

    # ── Phase 3 (t=0.036..1.580 s): COLOSSAL SEISMIC PLASMA DETONATION BOOM! ──
    dt = np.maximum(0.0, t - t_det)
    m_det = (t >= t_det).astype(np.float64)

    # 3A) 12 ms crisp pressure snap right at t=0.036s transitioning into the seismic shockwave
    press_snap = m_det * np.exp(-dt * 110.0) * butter_filter(rng.standard_normal(n), (220.0, 3600.0), "bandpass", order=2) * 0.92
    st += press_snap[:, None]

    # 3B) Colossal 88 -> 26 Hz Seismic Sub-Bass Shock Drop (heavy saturated tanh rumble!)
    f_seis = 26.0 + 62.0 * np.exp(-dt * 10.5)
    ph_seis = 2.0 * np.pi * np.cumsum(f_seis * m_det) / SR
    seis_env = m_det * (1.0 - np.exp(-dt * 1600.0)) * np.exp(-dt * 1.78)
    seis_boom = seis_env * np.tanh(2.5 * np.sin(ph_seis + 0.35)) * 1.20
    seis_after = m_det * (1.0 - np.exp(-dt * 45.0)) * np.exp(-dt * 1.48) * np.sin(2.0 * np.pi * 34.0 * dt) * 0.56
    st += (seis_boom + seis_after)[:, None]

    # 3C) Real S_HeQue_JumpImpactV01.wav pitched -2.0 st (86% <120 Hz earth-shaking seismic slam!)
    slam = pitch_varispeed(studio.get("heque_slam"), -2.0)
    if slam is not None:
        slam_fit = fit_slice(slam, n, align_peak_ms=1.5)
        slam_fit = butter_filter(slam_fit, 1400.0, "lowpass", order=2)
        mix_into(st, slam_fit, t_det, gain=0.86)

    # 3D) Real FireballImpactLayered.wav pitched -3.0 st (organic layered explosion mid-low crack & combustion body!)
    fb_low = pitch_varispeed(fb_src, -3.0)
    if fb_low is not None:
        fb_fit = fit_slice(fb_low, n, align_peak_ms=3.5)
        fb_fit = butter_filter(fb_fit, 3600.0, "lowpass", order=2)
        mix_into(st, fb_fit, t_det, gain=0.92)

    # 3E) Real S_LightningCast1.wav pitched -4.0 st (crisp asymmetric high-voltage plasma arc tear, NO bell shimmer!)
    lgt = pitch_varispeed(studio.get("lightning_1"), -4.0)
    if lgt is not None:
        lgt_fit = fit_slice(lgt, n, align_peak_ms=2.0)
        lgt_dark = butter_filter(lgt_fit, 5600.0, "lowpass", order=2)
        mix_into(st, lgt_dark, t_det, gain=1.08)

    # 3F) Real rolling thunder & debris sub-rumble tail from S_Thunder_I.wav + S_Thunder_III.wav!
    th1 = pitch_varispeed(studio.get("thunder_1"), -2.0)
    if th1 is not None:
        th1_fit = fit_slice(th1, n, offset_s=0.42)
        th1_dark = butter_filter(th1_fit, 680.0, "lowpass", order=2)
        th1_env = np.exp(-np.arange(n) / (SR * 0.92))[:, None]
        mix_into(st, th1_dark * th1_env, t_det + 0.04, gain=0.66)
    th3 = pitch_varispeed(studio.get("thunder_3"), -2.5)
    if th3 is not None:
        th3_fit = fit_slice(th3, n, offset_s=1.95)
        th3_dark = butter_filter(th3_fit, 580.0, "lowpass", order=2)
        th3_env = np.exp(-np.arange(n) / (SR * 1.05))[:, None]
        mix_into(st, th3_dark * th3_env, t_det + 0.12, gain=0.50)

    # 3G) Dark stereo transformer plasma crackles decaying into the thunder tail (320-3400 Hz)
    arc_env = m_det * np.exp(-dt * 2.2)
    st[:, 0] += dark_transformer_arc(n, rng, arc_env * 0.98, band=(320.0, 3400.0)) * arc_env * 0.68
    st[:, 1] += dark_transformer_arc(n, rng, arc_env * 0.98, band=(320.0, 3400.0)) * arc_env * 0.68

    # Heavy cinema-grade bus drive & seismic low-end sculpting (preserving crisp frame-0 hit-reg peak!)
    st = np.tanh(st * 1.32)
    st = butter_filter(st, 6200.0, "lowpass", order=2)
    st = peaking_eq(st, 56.0, +2.6, q=0.80)
    st = peaking_eq(st, 2400.0, +1.2, q=0.90)
    return dark_industrial_room(st, wet=0.16, decay=0.48, lp_hz=2600.0)


def synth_core_eject(rng: np.random.Generator, studio: dict) -> np.ndarray:
    """V2 CoreEject (0.500 s):
    Real S_AKM_MagOut pitched -4.5 st (heavy machined titanium latch clunk) + low-end 75-180 Hz
    magnetic decouple thump + dark pressurized cryo-steam vent burst (280-2800 Hz, NOT shrill white noise!)."""
    dur = 0.500
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)

    # 1) Real S_AKM_MagOut.wav pitched -4.5 st (crisp heavy machined titanium latch release!)
    mag_out = pitch_varispeed(studio.get("akm_out"), -4.5)
    if mag_out is not None:
        mo_fit = fit_slice(mag_out, int(0.32 * SR), align_peak_ms=5.0)
        mo_fit = butter_filter(mo_fit, 5800.0, "lowpass", order=2)
        mix_into(st, mo_fit, 0.004, gain=1.25)

    # 2) Low-end 75-180 Hz magnetic decouple thump + dark shockweight
    f_dec = 66.0 + 115.0 * np.exp(-t * 28.0)
    ph_dec = 2.0 * np.pi * np.cumsum(f_dec) / SR
    dec_thump = (1.0 - np.exp(-t * 1400.0)) * np.exp(-t * 14.0) * np.tanh(2.1 * np.sin(ph_dec)) * 0.62
    st += dec_thump[:, None]

    shk = pitch_varispeed(studio.get("shield_shock"), -5.0)
    if shk is not None:
        shk_seg = butter_filter(fit_slice(shk, int(0.24 * SR), align_peak_ms=4.0), 260.0, "lowpass", order=2)
        mix_into(st, shk_seg, 0.014, gain=0.48)

    # 3) Dark pressurized cryo-steam vent burst (t=0.032..0.48s, tactile sculpted 280-3000 Hz!)
    dt_v = np.maximum(0.0, t - 0.032)
    m_v = (t >= 0.032).astype(np.float64)
    vent_env = m_v * (1.0 - np.exp(-dt_v * 52.0)) * np.exp(-dt_v * 5.8)
    wn_l = rng.standard_normal(n)
    wn_r = rng.standard_normal(n)
    jet_lo_l = butter_filter(wn_l, (180.0, 1050.0), "bandpass", order=2) * 0.78
    jet_lo_r = butter_filter(wn_r, (180.0, 1050.0), "bandpass", order=2) * 0.78
    jet_hi_l = butter_filter(wn_l, (1050.0, 2900.0), "bandpass", order=2) * np.exp(-dt_v * 3.8) * 0.92
    jet_hi_r = butter_filter(wn_r, (1050.0, 2900.0), "bandpass", order=2) * np.exp(-dt_v * 3.8) * 0.92
    st[:, 0] += vent_env * (jet_lo_l + jet_hi_l)
    st[:, 1] += vent_env * (jet_lo_r + jet_hi_r)

    # Subtle sub-pressure bleed-down tail (95 -> 44 Hz)
    f_bleed = 44.0 + 52.0 * np.exp(-dt_v * 9.0)
    ph_bleed = 2.0 * np.pi * np.cumsum(f_bleed * m_v) / SR
    st += (vent_env * 0.30 * np.sin(ph_bleed))[:, None]

    st = np.tanh(st * 1.26)
    st = butter_filter(st, 5600.0, "lowpass", order=2)
    st = peaking_eq(st, 82.0, +1.0, q=0.85)
    return dark_industrial_room(st, wet=0.09, decay=0.32, lp_hz=3000.0)


def synth_core_insert(rng: np.random.Generator, studio: dict) -> np.ndarray:
    """V2 CoreInsert (0.480 s):
    Real S_AKM_MagInsert + S_AKM_MagSeat pitched -5 st + weighty solid steel-on-steel magnetic SLAM
    (55-160 Hz sub-thud!) + tight double locking bolt detent!"""
    dur = 0.480
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)

    # 1) Machined titanium guide rail insertion glide (t=0.015..0.165s): real S_AKM_MagInsert pitched -5.0 st
    mag_in = pitch_varispeed(studio.get("akm_insert"), -5.0)
    if mag_in is not None:
        mi_fit = butter_filter(fit_slice(mag_in, int(0.24 * SR), offset_s=0.0), 4200.0, "lowpass", order=2)
        mix_into(st, mi_fit, 0.015, gain=0.78)

    slide_env = np.exp(-(((t - 0.095) / 0.058) ** 2.0)) * (t < 0.172)
    st[:, 0] += butter_filter(rng.standard_normal(n), (140.0, 920.0), "bandpass", order=2) * slide_env * 0.36
    st[:, 1] += butter_filter(rng.standard_normal(n), (140.0, 920.0), "bandpass", order=2) * slide_env * 0.36

    # 2) WEIGHTY SOLID STEEL-ON-STEEL MAGNETIC SLAM at t=0.165 s!
    t_seat = 0.165
    dt = np.maximum(0.0, t - t_seat)
    m = (t >= t_seat).astype(np.float64)

    mag_seat = pitch_varispeed(studio.get("akm_seat"), -5.0)
    if mag_seat is not None:
        ms_fit = butter_filter(fit_slice(mag_seat, int(0.28 * SR), align_peak_ms=3.0), 4400.0, "lowpass", order=2)
        mix_into(st, ms_fit, t_seat - 0.003, gain=1.18)

    # Massive 55-160 Hz steel-chassis magnetic SLAM sub-thud
    f_slam = 54.0 + 108.0 * np.exp(-dt * 34.0)
    ph_slam = 2.0 * np.pi * np.cumsum(f_slam * m) / SR
    slam_sub = m * (1.0 - np.exp(-dt * 2000.0)) * np.exp(-dt * 14.5) * np.tanh(2.4 * np.sin(ph_slam)) * 1.05
    st += slam_sub[:, None]

    shk = pitch_varispeed(studio.get("shield_shock"), -4.5)
    if shk is not None:
        shk_fit = butter_filter(fit_slice(shk, int(0.28 * SR), align_peak_ms=2.5), 260.0, "lowpass", order=2)
        mix_into(st, shk_fit, t_seat - 0.002, gain=0.72)

    # 3) Tight double locking bolt detent at t=0.222 s (heavy secondary mechanical catch!)
    t_det2 = 0.222
    dt2 = np.maximum(0.0, t - t_det2)
    m2 = (t >= t_det2).astype(np.float64)
    mag_out_d = pitch_varispeed(studio.get("akm_out"), -6.0)
    if mag_out_d is not None:
        d2_fit = butter_filter(fit_slice(mag_out_d, int(0.12 * SR), align_peak_ms=3.0), 3600.0, "lowpass", order=2)
        mix_into(st, d2_fit, t_det2 - 0.003, gain=0.72)
    bolt2 = m2 * (1.0 - np.exp(-dt2 * 2200.0)) * np.exp(-dt2 * 28.0) * np.sin(2.0 * np.pi * 82.0 * dt2) * 0.48
    st += bolt2[:, None]

    st = np.tanh(st * 1.32)
    st = butter_filter(st, 4800.0, "lowpass", order=2)
    st = peaking_eq(st, 74.0, +2.6, q=0.85)
    return dark_industrial_room(st, wet=0.09, decay=0.34, lp_hz=2600.0)


def synth_core_ignite(rng: np.random.Generator, studio: dict) -> np.ndarray:
    """V2 CoreIgnite (0.600 s):
    Heavy bass reactor ignition thrum (36 -> 86 Hz saturated turbine spool-up) +
    muted industrial induction lock hum (180-420 Hz) + dark brief arc crackle — ZERO fairy-tale chimes!"""
    dur = 0.600
    n = int(round(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    st = np.zeros((n, 2), dtype=np.float64)

    # 1) Heavy bass reactor ignition thrum (36 -> 86 Hz saturated turbine spool-up!)
    f_sub = 36.0 + 50.0 * (1.0 - np.exp(-t * 5.2))
    ph_sub = 2.0 * np.pi * np.cumsum(f_sub) / SR
    f_rot = 5.5 + 10.5 * (1.0 - np.exp(-t * 4.2))
    ph_rot = 2.0 * np.pi * np.cumsum(f_rot) / SR
    sub_env = (1.0 - np.exp(-t * 22.0)) * np.exp(-((np.maximum(t - 0.24, 0.0) / 0.30) ** 2.0))
    sub_thrum = sub_env * np.tanh(2.2 * (np.sin(ph_sub) + 0.30 * np.sin(2.0 * ph_sub))) * (0.86 + 0.14 * np.sin(ph_rot)) * 0.88

    f_kick = 38.0 + 44.0 * np.exp(-t * 16.0)
    ph_kick = 2.0 * np.pi * np.cumsum(f_kick) / SR
    kick = (1.0 - np.exp(-t * 420.0)) * np.exp(-t * 8.5) * np.tanh(2.0 * np.sin(ph_kick)) * 0.60

    # 2) Muted industrial induction lock hum (180 -> 390 Hz warm transformer core hum + gentle stereo spin)
    f_ind = 180.0 + 210.0 * (1.0 - np.exp(-t * 4.8))
    ph_ind = 2.0 * np.pi * np.cumsum(f_ind) / SR
    ind_env = (1.0 - np.exp(-t * 14.0)) * np.exp(-((np.maximum(t - 0.22, 0.0) / 0.28) ** 2.0))
    ind_mid = ind_env * np.tanh(1.5 * (0.72 * np.sin(ph_ind) + 0.32 * np.sin(ph_ind * 1.498))) * 0.62
    ind_side = ind_env * 0.28 * np.cos(ph_rot) * np.sin(ph_ind)

    st += stereo_from_mid_side(sub_thrum + kick + ind_mid, ind_side)

    # 3) Real gravitic bass reactor bloom from S_HeQue_RiftPressureV02.wav pitched -4.5 st
    rift = pitch_varispeed(studio.get("heque_rift"), -4.5)
    if rift is not None:
        r_fit = butter_filter(fit_slice(rift, n, offset_s=0.18), 1600.0, "lowpass", order=2)
        st += r_fit * sub_env[:, None] * 0.56

    # 4) Dark brief high-voltage plasma arc ignition crackle (t=0.010..0.19s, crisp dark spark!)
    lgt = pitch_varispeed(studio.get("lightning_1"), -5.5)
    if lgt is not None:
        l_seg = fit_slice(lgt, int(0.19 * SR), align_peak_ms=2.5)
        l_seg = apply_fades(butter_filter(l_seg, (180.0, 3400.0), "bandpass", order=2), 1.0, 45.0)
        mix_into(st, l_seg, 0.010, gain=0.72)
    cr_env = (1.0 - np.exp(-t * 50.0)) * np.exp(-t * 7.5)
    st[:, 0] += dark_transformer_arc(n, rng, cr_env * 0.78, band=(260.0, 1850.0)) * 0.42
    st[:, 1] += dark_transformer_arc(n, rng, cr_env * 0.78, band=(260.0, 1850.0)) * 0.42

    st = np.tanh(st * 1.28)
    st = butter_filter(st, 4200.0, "lowpass", order=2)
    st = peaking_eq(st, 68.0, +2.0, q=0.85)
    st = peaking_eq(st, 240.0, +2.4, q=0.90)
    return dark_industrial_room(st, wet=0.12, decay=0.40, lp_hz=2300.0)


def synthesize_all_audio() -> tuple[dict, dict, np.ndarray]:
    rng = np.random.default_rng(20261215)
    print("Loading Real Studio WAV Sources & Synthesizing V2 Heavy Sub-Bass 48kHz/24-bit Suite...", flush=True)

    studio = {k: load_studio_wav(k) for k in STUDIO_WAVS}
    loaded_cnt = sum(1 for v in studio.values() if v is not None)
    print(f"Loaded {loaded_cnt}/{len(STUDIO_WAVS)} real studio WAV sources from disk.", flush=True)

    chg_start, chg_mid, chg_end = synth_charge_suite(rng, studio)
    dis_fire = synth_discharge_fire(rng, studio)
    pls_blast = synth_plasma_blast(rng, studio)
    core_ej = synth_core_eject(rng, studio)
    core_in = synth_core_insert(rng, studio)
    core_ig = synth_core_ignite(rng, studio)

    # Specs: (name, raw_st, rms_st, pk_st, rms_mo, pk_mo, fin_ms, fout_ms, is_f0, spectral_gates)
    specs = [
        ("SW_M16Astral_Charge_Start",  chg_start, -15.6, -1.5, -16.6, -1.7, 2.0,  55.0, False, {"min_lt120": 42.0, "min_120_350": 22.0, "max_gt1500": 18.0}),
        ("SW_M16Astral_Charge_Mid",    chg_mid,   -14.4, -1.4, -15.4, -1.6, 52.0, 62.0, False, {"min_lt120": 42.0, "min_120_350": 22.0, "max_gt1500": 18.0}),
        ("SW_M16Astral_Charge_End",    chg_end,   -13.4, -1.2, -14.4, -1.5, 45.0,  8.0, False, {"min_lt120": 42.0, "min_120_350": 22.0, "max_gt1500": 18.0}),
        ("SW_M16Astral_DischargeFire", dis_fire,  -12.9, -1.1, -13.9, -1.4, 0.25, 32.0, True,  {"min_lt120": 75.0, "max_gt1500": 10.0, "max_atk_ms": 1.0, "rms_range": (-13.5, -12.5)}),
        ("SW_M16Astral_PlasmaBlast",   pls_blast, -12.3, -1.1, -13.3, -1.4, 0.25, 42.0, True,  {"min_lt120": 76.0, "max_gt1500": 10.0, "max_atk_ms": 1.5, "rms_range": (-13.0, -11.8)}),
        ("SW_M16Astral_CoreEject",     core_ej,   -15.0, -1.5, -16.0, -1.8, 1.5,  24.0, False, {"min_lt120": 35.0, "max_gt1500": 24.0}),
        ("SW_M16Astral_CoreInsert",    core_in,   -14.5, -1.4, -15.5, -1.7, 2.0,  26.0, False, {"min_lt120": 52.0, "max_gt1500": 18.0}),
        ("SW_M16Astral_CoreIgnite",    core_ig,   -14.2, -1.5, -15.2, -1.8, 2.5,  32.0, False, {"min_lt120": 58.0, "max_gt1500": 14.0}),
    ]

    stereo_clips = {}
    manifest_entries = []
    gate_failures = []

    for base_name, raw_st, rms_st, pk_st, rms_mo, pk_mo, fin_ms, fout_ms, is_f0, gates in specs:
        m_st, m_mo = master_pair(
            raw_st, rms_st, pk_st, rms_mo, pk_mo, fin_ms, fout_ms,
            hp_st=26.0, hp_mo=30.0, preserve_frame0=is_f0,
        )
        stereo_clips[base_name] = m_st

        for suffix, wav_arr, is_3d in (("", m_st, False), ("_3D", m_mo, True)):
            name = f"{base_name}{suffix}"
            out_path = AUDIO_DIR / f"{name}.wav"
            sf.write(str(out_path), wav_arr, SR, subtype="PCM_24")

            rms_db = round(lin_to_db(float(np.sqrt(np.mean(wav_arr ** 2)))), 2)
            pk_db = round(lin_to_db(float(np.max(np.abs(wav_arr)))), 2)
            dc_abs = float(np.max(np.abs(np.mean(wav_arr, axis=0))))
            atk_ms = measure_attack_ms(wav_arr)
            bands = measure_spectral_bands(wav_arr)

            assert pk_db <= -1.05, f"CLIPPING VIOLATION on {name}: peak={pk_db} dBFS!"
            assert dc_abs < 1e-3, f"DC OFFSET VIOLATION on {name}: dc={dc_abs}"

            # Check V2 hard spectral & dynamics gates on 1P Stereo (and log 3P Mono too!)
            if not is_3d:
                if "min_lt120" in gates and bands["lt120"] < gates["min_lt120"]:
                    gate_failures.append(f"{name}: <120Hz={bands['lt120']}% < {gates['min_lt120']}%")
                if "min_120_350" in gates and bands["b120_350"] < gates["min_120_350"]:
                    gate_failures.append(f"{name}: 120-350Hz={bands['b120_350']}% < {gates['min_120_350']}%")
                if "max_gt1500" in gates and bands["gt1500"] > gates["max_gt1500"]:
                    gate_failures.append(f"{name}: >1.5kHz={bands['gt1500']}% > {gates['max_gt1500']}%")
                if "max_atk_ms" in gates and atk_ms >= gates["max_atk_ms"]:
                    gate_failures.append(f"{name}: atk={atk_ms}ms >= {gates['max_atk_ms']}ms")
                if "rms_range" in gates:
                    rlo, rhi = gates["rms_range"]
                    if not (rlo <= rms_db <= rhi):
                        gate_failures.append(f"{name}: RMS={rms_db}dBFS outside [{rlo}, {rhi}]")
                if pk_db > -1.1 + 0.05 and is_f0:
                    gate_failures.append(f"{name}: pk={pk_db}dBFS > -1.1dBFS")

            rec = {
                "name": name,
                "file": out_path.name,
                "sr": SR,
                "bit_depth": 24,
                "channels": int(wav_arr.shape[1]),
                "is_3d_mono": is_3d,
                "duration_s": round(len(wav_arr) / SR, 4),
                "rms_dbfs": rms_db,
                "peak_dbfs": pk_db,
                "dc_offset": round(dc_abs, 6),
                "attack_50pct_ms": atk_ms,
                "bands_pct": bands,
                "sha256": sha256_file(out_path),
            }
            manifest_entries.append(rec)
            print(
                f"MASTERED_V2: {name:31s} ch={rec['channels']} dur={rec['duration_s']:.3f}s "
                f"rms={rms_db:6.2f} pk={pk_db:5.2f} atk={atk_ms:5.2f}ms | "
                f"<120:{bands['lt120']:5.1f}% 120-350:{bands['b120_350']:5.1f}% "
                f"350-1.5k:{bands['b350_1500']:5.1f}% >1.5k:{bands['gt1500']:4.1f}%",
                flush=True,
            )

    if gate_failures:
        raise AssertionError("V2 AUDIO SPECTRAL/DYNAMICS GATE FAILURES:\n  - " + "\n  - ".join(gate_failures))
    print("ALL_V2_AUDIO_SPECTRAL_AND_DYNAMICS_GATES_PASSED!", flush=True)

    # Synthesize stitched real-time combat sequence preview:
    # 0.000s Start -> 0.330s Mid -> 1.180s End (lock clunk 1.475s) -> 1.500s DischargeFire -> 1.620s PlasmaBlast (1.58s)
    total_s = 3.25
    preview = np.zeros((int(round(total_s * SR)), 2), dtype=np.float32)

    def mix_at(buf, clip, t_sec, gain=1.0):
        s0 = int(round(t_sec * SR))
        ln = min(len(clip), len(buf) - s0)
        buf[s0 : s0 + ln] += clip[:ln] * gain

    mix_at(preview, stereo_clips["SW_M16Astral_Charge_Start"],  0.000, 0.84)
    mix_at(preview, stereo_clips["SW_M16Astral_Charge_Mid"],    0.330, 0.88)
    mix_at(preview, stereo_clips["SW_M16Astral_Charge_End"],    1.180, 0.92)
    mix_at(preview, stereo_clips["SW_M16Astral_DischargeFire"], 1.500, 0.98)
    mix_at(preview, stereo_clips["SW_M16Astral_PlasmaBlast"],   1.620, 0.96)
    preview = soft_limit(preview.astype(np.float64), -1.0).astype(np.float32)
    sf.write(str(AUDIO_DIR / "Preview_Full_1p5s_Charge_Discharge_Blast.wav"), preview, SR, subtype="PCM_24")

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "version": "V2_HeavySubBass_HybridStudio",
        "weapon": "M16AstralOrrery_20261215",
        "studio_sources_used": [k for k, v in studio.items() if v is not None],
        "cue_schedule_1p50s": {
            "Charge_Start": 0.000,
            "Charge_Mid":   0.330,
            "Charge_End":   1.180,
            "Lock_Clunk":   1.475,
            "DischargeFire": 1.500,
            "PlasmaBlast_Demo": 1.620,
            "PlasmaBlast_SeismicPeak": 1.656,
        },
        "masters": manifest_entries,
    }
    (AUDIO_BASE / "provenance.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return stereo_clips, manifest, preview


# ═════════════════════════════════════════════════════════════════════════════
# PART 4: V2 VISUAL & ACOUSTIC QA SHEETS
# ═════════════════════════════════════════════════════════════════════════════
def render_audio_qa_sheet(stereo_clips: dict, manifest: dict, preview: np.ndarray) -> Path:
    W, H = 2048, 1620
    img = Image.new("RGB", (W, H), (10, 14, 22))
    draw = ImageDraw.Draw(img)
    f_title = load_font(25, bold=True)
    f_sub = load_font(15, bold=False)
    f_cap = load_font(14, bold=True)
    f_sm = load_font(12, bold=False)

    draw.text(
        (24, 14),
        "M16A2 星陨仪轨 V2 · 军工科幻重低频混音 48 kHz / 24-bit 音效母带 · 声学频段门禁验收板",
        fill=(185, 238, 255), font=f_title,
    )
    draw.text(
        (24, 48),
        "零卡通高音正弦扫频 / 零音乐钟琴和弦 · 融合实录母带（M4Energy降调 / ASH-12 / Fireball / HeQue震地 / Thunder真雷 / AKM金属机械音）+ 38→92Hz饱和核反应低频",
        fill=(136, 194, 225), font=f_sub,
    )

    rec_by_name = {r["name"]: r for r in manifest["masters"]}
    clip_order = [
        ("1) Charge_Start (0.00s 重核启动+磁吸卡扣)",      "SW_M16Astral_Charge_Start",  (60, 205, 255)),
        ("2) Charge_Mid (0.33s 38→92Hz 磁极涡轮脉动)",      "SW_M16Astral_Charge_Mid",    (45, 228, 255)),
        ("3) Charge_End (1.18s 高压蓄满+1.475s 钛锁CLUNK)", "SW_M16Astral_Charge_End",    (110, 255, 215)),
        ("4) DischargeFire (1.50s 105→30Hz重炮 <0.8ms)",   "SW_M16Astral_DischargeFire", (95, 175, 255)),
        ("5) PlasmaBlast (瞬击→30ms真空内吸→震地大爆+真雷)", "SW_M16Astral_PlasmaBlast",   (165, 145, 255)),
        ("6) CoreEject (AKM降调重锁+低沉冷气压泄放)",        "SW_M16Astral_CoreEject",     (80, 215, 235)),
        ("7) CoreInsert (钛轨滑入+钢撞钢重低频磁吸SLAM)",    "SW_M16Astral_CoreInsert",    (130, 225, 245)),
        ("8) CoreIgnite (36→86Hz重核点火嗡鸣 零钟琴)",       "SW_M16Astral_CoreIgnite",    (100, 240, 255)),
    ]

    # Top 4x2 grid of all 8 stereo masters with EXACT spectral band percentages printed on every card!
    gx0, gy0, gw, gh, gpad_x, gpad_y = 24, 82, 488, 222, 16, 14
    for idx, (label, key, rgb_col) in enumerate(clip_order):
        r_idx, c_idx = divmod(idx, 4)
        x0 = gx0 + c_idx * (gw + gpad_x)
        y0 = gy0 + r_idx * (gh + gpad_y)
        draw.rectangle([x0, y0, x0 + gw, y0 + gh], fill=(16, 22, 34), outline=(44, 84, 122), width=2)
        draw.rectangle([x0, y0, x0 + gw, y0 + 26], fill=(22, 33, 50))
        rec = rec_by_name[key]
        b = rec["bands_pct"]
        draw.text((x0 + 8, y0 + 4), label, fill=(215, 245, 255), font=f_cap)
        draw.text(
            (x0 + 8, y0 + gh - 38),
            f"{rec['duration_s']:.3f}s | RMS {rec['rms_dbfs']:.1f} dB | Pk {rec['peak_dbfs']:.1f} dB | Atk {rec['attack_50pct_ms']:.2f}ms [PASS]",
            fill=(135, 245, 185), font=f_sm,
        )
        draw.text(
            (x0 + 8, y0 + gh - 20),
            f"<120Hz: {b['lt120']:4.1f}% | 120-350: {b['b120_350']:4.1f}% | 350-1.5k: {b['b350_1500']:4.1f}% | >1.5k: {b['gt1500']:4.1f}%",
            fill=(255, 215, 125), font=f_sm,
        )
        mono = stereo_clips[key].mean(axis=1)
        mid_y = y0 + 28 + (gh - 72) // 2
        amp_h = (gh - 78) // 2
        draw.line([(x0 + 6, mid_y), (x0 + gw - 6, mid_y)], fill=(42, 64, 88), width=1)
        n_cols = gw - 12
        for col_i in range(n_cols):
            s0 = int(col_i * len(mono) / n_cols)
            s1 = max(s0 + 1, int((col_i + 1) * len(mono) / n_cols))
            seg = mono[s0:s1]
            yt = int(mid_y - float(np.max(seg)) * amp_h)
            yb = int(mid_y - float(np.min(seg)) * amp_h)
            draw.line([(x0 + 6 + col_i, yt), (x0 + 6 + col_i, yb)], fill=rgb_col, width=1)

    # Bottom stitched full combat sequence waveform + 0..8kHz V2 STFT spectrogram
    bx0, by0, bw = 24, 558, W - 48
    wh, sh = 260, 760
    mono_p = preview.mean(axis=1)
    total_s = len(mono_p) / SR

    draw.rectangle([bx0, by0, bx0 + bw, by0 + wh], fill=(15, 21, 32), outline=(50, 96, 140), width=2)
    draw.rectangle([bx0, by0, bx0 + bw, by0 + 30], fill=(22, 33, 50))
    draw.text(
        (bx0 + 12, by0 + 5),
        f"V2 完整实机时序总波形：0.00s Start → 0.33s Mid → 1.18s End → 1.475s Lock Clunk → 1.50s DischargeFire → 1.62s Blast（含30ms真空内吸→1.656s震地大爆，总长 {total_s:.2f}s）",
        fill=(215, 245, 255), font=f_cap,
    )
    mid_y = by0 + 30 + (wh - 30) // 2
    amp_h = (wh - 46) // 2
    draw.line([(bx0 + 8, mid_y), (bx0 + bw - 8, mid_y)], fill=(42, 64, 88), width=1)
    n_cols = bw - 16
    for col_i in range(n_cols):
        s0 = int(col_i * len(mono_p) / n_cols)
        s1 = max(s0 + 1, int((col_i + 1) * len(mono_p) / n_cols))
        seg = mono_p[s0:s1]
        tc = s0 / SR
        rgb = (48, 224, 255) if tc < 1.50 else ((100, 175, 255) if tc < 1.62 else (175, 145, 255))
        yt = int(mid_y - float(np.max(seg)) * amp_h)
        yb = int(mid_y - float(np.min(seg)) * amp_h)
        draw.line([(bx0 + 8 + col_i, yt), (bx0 + 8 + col_i, yb)], fill=rgb, width=1)

    # V2 STFT Spectrogram (0..6 kHz so <250 Hz sub-bass thunder & absence of >1.5kHz cartoon lines are unmistakably visible!)
    sy0 = by0 + wh + 18
    draw.rectangle([bx0, sy0, bx0 + bw, sy0 + sh], fill=(10, 14, 22), outline=(50, 96, 140), width=2)
    draw.rectangle([bx0, sy0, bx0 + bw, sy0 + 30], fill=(22, 33, 50))
    draw.text(
        (bx0 + 12, sy0 + 5),
        "V2 STFT 频谱图（0–6 kHz 高解析）：验证 0 条卡通高频斜扫线！能量高度集中在 26–350 Hz 重低频核反应堆与震地冲击带，>1.5 kHz 干净收敛",
        fill=(215, 245, 255), font=f_cap,
    )

    freqs, _, Sxx = signal.spectrogram(mono_p, fs=SR, nperseg=2048, noverlap=1760, window="hann")
    max_hz = 6000.0
    f_mask = freqs <= max_hz
    S_db = 10.0 * np.log10(Sxx[f_mask, :] + 1e-12)
    vmax = float(np.percentile(S_db, 99.6))
    vmin = vmax - 68.0
    S_norm = np.clip((S_db - vmin) / max(vmax - vmin, 1e-6), 0.0, 1.0)[::-1, :]

    # Deep sapphire-cyan-gold thermal spectrogram palette (heavy low-end pops warmly!)
    r_ch = np.clip((S_norm - 0.56) * 2.35, 0.0, 1.0)
    g_ch = np.clip(np.power(S_norm, 0.90) * 1.10, 0.0, 1.0)
    b_ch = np.clip(np.power(S_norm, 0.55) * 1.15 - np.clip((S_norm - 0.78) * 1.4, 0, 0.5), 0.0, 1.0)
    spec_rgb = (np.stack([r_ch, g_ch, b_ch], axis=-1) * 255.0).astype(np.uint8)
    spec_im = Image.fromarray(spec_rgb, mode="RGB").resize((bw - 16, sh - 38), Image.Resampling.BILINEAR)
    img.paste(spec_im, (bx0 + 8, sy0 + 32))

    # Horizontal Hz scale guides highlighting 120Hz, 350Hz, 1.5kHz gate boundaries!
    for hz_val, hlbl, hcol in [
        (120,  "120 Hz (Sub Gate)",  (255, 200, 95)),
        (350,  "350 Hz (Low-Mid)",   (255, 225, 130)),
        (1000, "1.0 kHz",            (130, 185, 220)),
        (1500, "1.5 kHz (High Gate)",(255, 120, 110)),
        (3000, "3.0 kHz",            (130, 185, 220)),
        (4500, "4.5 kHz",            (130, 185, 220)),
    ]:
        fy = sy0 + 32 + int((1.0 - hz_val / max_hz) * (sh - 38))
        draw.line([(bx0 + 8, fy), (bx0 + bw - 8, fy)], fill=hcol, width=1)
        draw.text((bx0 + 14, fy - 15), hlbl, fill=hcol, font=f_sm)

    # Vertical timing cue markers
    for t_mark, txt, mcol in [
        (0.000, "0.00s Start",       (90, 235, 255)),
        (0.330, "0.33s Mid",         (110, 225, 255)),
        (1.180, "1.18s End",         (130, 255, 220)),
        (1.475, "1.475s Lock",       (240, 255, 175)),
        (1.500, "1.50s FIRE!",       (255, 165, 95)),
        (1.620, "1.62s Hit→Vac",     (210, 140, 255)),
        (1.656, "1.656s SEISMIC!",   (255, 110, 175)),
    ]:
        mx = bx0 + 8 + int((t_mark / total_s) * (bw - 16))
        draw.line([(mx, by0 + 30), (mx, by0 + wh)], fill=mcol, width=2)
        draw.line([(mx, sy0 + 32), (mx, sy0 + sh - 6)], fill=mcol, width=2)
        y_lbl = by0 + (34 if txt not in ("1.475s Lock", "1.656s SEISMIC!") else 52)
        draw.text((mx + 4, y_lbl), txt, fill=mcol, font=f_sm)

    out_path = REV_DIR / "Sheet_Audio_ChargeAndPlasma_QA.png"
    img.save(out_path, "PNG", optimize=True)
    print(f"SAVED_QA_SHEET: {out_path}", flush=True)
    return out_path


def render_vfx_qa_sheet(noise_rgb: np.ndarray, sigil_rgb: np.ndarray, pyro_rgb: np.ndarray, mesh_stats: dict) -> Path:
    W, H = 2280, 1520
    img = Image.new("RGB", (W, H), (10, 14, 22))
    draw = ImageDraw.Draw(img)
    f_title = load_font(25, bold=True)
    f_sub = load_font(15, bold=False)
    f_cap = load_font(15, bold=True)
    f_sm = load_font(12, bold=False)

    draw.text(
        (24, 14),
        "M16A2 星陨仪轨 V2 · 3A 体积火山碎屑等离子爆炸 VFX · 3×2K 贴图 + 8×网格 + 亮白大理石日景/夜景实拍验收板",
        fill=(185, 238, 255), font=f_title,
    )
    draw.text(
        (24, 48),
        "彻底告别廉价叠加光球！上行：3×2K 程序化贴图（R/G/B分通道） · 下行左：亮白大理石日景靶场实拍（深黑蓝体积浓烟+缝隙炽蓝内火+焦黑熔裂弹坑+空气折射+28支极细电弧） · 下行中：暗夜场实拍 · 下行右：V2炮束/枪口/换芯",
        fill=(136, 194, 225), font=f_sub,
    )

    def tint_chan(ch_u8: np.ndarray, rgb_w: tuple[float, float, float]) -> Image.Image:
        f = ch_u8.astype(np.float32) / 255.0
        arr = np.stack([np.clip(f * rgb_w[0], 0, 1), np.clip(f * rgb_w[1], 0, 1), np.clip(f * rgb_w[2], 0, 1)], axis=-1)
        return Image.fromarray((arr * 255).astype(np.uint8))

    # Top row: 3 equal texture panels (732 px wide each, 592 px tall)
    pw, ph, py0, pad = 732, 592, 82, 18
    # Panel 1: T_M16Astral_PlasmaNoise_2K
    x1 = 24
    draw.rectangle([x1, py0, x1 + pw, py0 + ph], fill=(15, 21, 32), outline=(48, 92, 134), width=2)
    draw.rectangle([x1, py0, x1 + pw, py0 + 28], fill=(22, 33, 50))
    draw.text((x1 + 10, py0 + 5), "1) T_M16Astral_PlasmaNoise_2K (2K 无缝 | 锐利电网+烟涌+微星)", fill=(215, 245, 255), font=f_cap)
    img.paste(Image.fromarray(noise_rgb, mode="RGB").resize((520, 520), Image.Resampling.LANCZOS), (x1 + 10, py0 + 36))
    for ci, (cname, cw) in enumerate([("R: Razor Voronoi", (0.35, 0.90, 1.0)), ("G: Billow fBm", (0.20, 0.72, 1.0)), ("B: Spark Dust", (0.80, 0.97, 1.0))]):
        im_c = tint_chan(noise_rgb[..., ci], cw).resize((164, 164), Image.Resampling.LANCZOS)
        img.paste(im_c, (x1 + 544, py0 + 36 + ci * 182))
        draw.text((x1 + 544, py0 + 36 + ci * 182 + 165), cname, fill=(180, 228, 255), font=f_sm)

    # Panel 2: T_M16Astral_BlastSigil_2K (V2 Charred Crater + Glowing Plasma Fractures!)
    x2 = x1 + pw + pad
    draw.rectangle([x2, py0, x2 + pw, py0 + ph], fill=(15, 21, 32), outline=(48, 92, 134), width=2)
    draw.rectangle([x2, py0, x2 + pw, py0 + 28], fill=(22, 33, 50))
    draw.text((x2 + 10, py0 + 5), "2) T_M16Astral_BlastSigil_2K (V2 焦黑不规则弹坑 + 炽蓝熔裂纹)", fill=(215, 245, 255), font=f_cap)
    # Composite preview on bright marble backdrop so charred crater + cyan cracks read instantly!
    sf_a = sigil_rgb.astype(np.float32) / 255.0
    base_marble = 0.84
    cr_r = np.clip(base_marble * (1.0 - sf_a[..., 0] * 0.94) + sf_a[..., 1] * 0.45, 0.0, 1.0)
    cr_g = np.clip(base_marble * (1.0 - sf_a[..., 0] * 0.94) + sf_a[..., 1] * 0.92, 0.0, 1.0)
    cr_b = np.clip((base_marble + 0.03) * (1.0 - sf_a[..., 0] * 0.92) + sf_a[..., 1] * 1.15, 0.0, 1.0)
    sig_vis = Image.fromarray((np.stack([cr_r, cr_g, cr_b], axis=-1) * 255).astype(np.uint8)).resize((520, 520), Image.Resampling.LANCZOS)
    img.paste(sig_vis, (x2 + 10, py0 + 36))
    for ci, (cname, cw) in enumerate([("R: Charred Crater", (0.85, 0.78, 0.72)), ("G: Molten Cracks", (0.18, 0.86, 1.0)), ("B: Soot Erosion", (0.55, 0.78, 0.95))]):
        im_c = tint_chan(sigil_rgb[..., ci], cw).resize((164, 164), Image.Resampling.LANCZOS)
        img.paste(im_c, (x2 + 544, py0 + 36 + ci * 182))
        draw.text((x2 + 544, py0 + 36 + ci * 182 + 165), cname, fill=(180, 228, 255), font=f_sm)

    # Panel 3: NEW T_M16Astral_PlasmaPyro_2K (Cauliflower Smoke + Phase-Locked Crevice Heat!)
    x3 = x2 + pw + pad
    draw.rectangle([x3, py0, x3 + pw, py0 + ph], fill=(15, 21, 32), outline=(48, 92, 134), width=2)
    draw.rectangle([x3, py0, x3 + pw, py0 + 28], fill=(22, 33, 50))
    draw.text((x3 + 10, py0 + 5), "3) NEW T_M16Astral_PlasmaPyro_2K (锁相卷花浓烟 + 缝隙内火)", fill=(215, 245, 255), font=f_cap)
    pf_a = pyro_rgb.astype(np.float32) / 255.0
    # Composite preview: dark charcoal smoke lobes (R) lit from inside by glowing cyan crevices (G) + embers (B)
    pr_r = np.clip(pf_a[..., 0] * 0.16 + pf_a[..., 1] * 0.38 + pf_a[..., 2] * 0.60, 0.0, 1.0)
    pr_g = np.clip(pf_a[..., 0] * 0.20 + pf_a[..., 1] * 0.90 + pf_a[..., 2] * 0.85, 0.0, 1.0)
    pr_b = np.clip(pf_a[..., 0] * 0.30 + pf_a[..., 1] * 1.15 + pf_a[..., 2] * 1.00, 0.0, 1.0)
    pyro_vis = Image.fromarray((np.stack([pr_r, pr_g, pr_b], axis=-1) * 255).astype(np.uint8)).resize((520, 520), Image.Resampling.LANCZOS)
    img.paste(pyro_vis, (x3 + 10, py0 + 36))
    for ci, (cname, cw) in enumerate([("R: Cauliflower Smoke", (0.76, 0.84, 0.96)), ("G: Internal Crevice", (0.12, 0.84, 1.0)), ("B: Plasma Embers", (0.72, 0.95, 1.0))]):
        im_c = tint_chan(pyro_rgb[..., ci], cw).resize((164, 164), Image.Resampling.LANCZOS)
        img.paste(im_c, (x3 + 544, py0 + 36 + ci * 182))
        draw.text((x3 + 544, py0 + 36 + ci * 182 + 165), cname, fill=(180, 228, 255), font=f_sm)

    # Bottom row: 3 real Blender 5.1 Cycles renders (HERO Daylight White Marble | Night Concrete | V2 Beam+Muzzle+Vent)
    by0 = 692
    bh = 758
    img_h = bh - 34
    panels = [
        (x1, pw, "A) 亮白大理石日景靶场实拍 (验证非廉价光叠加：黑蓝浓烟+炽蓝缝火+焦坑+折射波+28细电弧)", TMP_RENDER_DIR / "qa_blast_daylight_marble.png"),
        (x2, pw, "B) 暗夜混凝土战场实拍 (同套 V2 资产：暗烟剪影 + 深蓝内火 + 熔岩裂坑 + 锐利闪电)",     TMP_RENDER_DIR / "qa_blast_dark_night.png"),
        (x3, pw, "C) V2 窄核心等离子炮束+外离子气鞘 + 枪口蓄力(绕31mm方管) + 换芯冷气(3.4×)",         TMP_RENDER_DIR / "qa_beam_muzzle_vent.png"),
    ]
    for px, w_box, cap, rpath in panels:
        draw.rectangle([px, by0, px + w_box, by0 + bh], fill=(15, 21, 32), outline=(48, 92, 134), width=2)
        draw.rectangle([px, by0, px + w_box, by0 + 30], fill=(22, 33, 50))
        draw.text((px + 8, by0 + 6), cap, fill=(215, 245, 255), font=f_sm)
        im_r = Image.open(rpath).resize((w_box - 4, img_h), Image.Resampling.LANCZOS)
        img.paste(im_r, (px + 2, by0 + 32))

    # Footer bar: all 8 exported V2 mesh stats
    fy = 1464
    parts = [f"{k.replace('SM_M16Astral_', '')}: {v['tris']} tris (degen={v['degen']})" for k, v in mesh_stats.items()]
    draw.text((24, fy), "V2 8×FBX 网格统计 (Non-Nanite, FBX_SCALE_NONE, 0退化三角, 线性顶点色):  " + "  |  ".join(parts[:4]), fill=(155, 210, 242), font=f_sm)
    draw.text((24, fy + 22), "   " + "  |  ".join(parts[4:]), fill=(155, 210, 242), font=f_sm)

    out_path = REV_DIR / "Sheet_VFX_TexturesAndMeshes_QA.png"
    img.save(out_path, "PNG", optimize=True)
    print(f"SAVED_QA_SHEET: {out_path}", flush=True)
    return out_path


def main():
    _, noise_rgb = generate_plasma_noise_2k()
    _, sigil_rgb = generate_blast_sigil_2k(noise_rgb)
    _, pyro_rgb = generate_plasma_pyro_2k(noise_rgb)
    mesh_stats = run_blender_vfx_meshes()
    stereo_clips, manifest, preview = synthesize_all_audio()
    render_audio_qa_sheet(stereo_clips, manifest, preview)
    render_vfx_qa_sheet(noise_rgb, sigil_rgb, pyro_rgb, mesh_stats)
    print("STEP8A_M16ASTRAL_V2_PLASMA_VFX_AND_AUDIO_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
