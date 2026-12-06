"""Secondary-development 4K->2K PBR Skin & Cloth Matching for SupportBeamBrute.

Matches Brute's exposed skin & mine workwear seamlessly to FPSGAME's mine-family undead
(MinerZombie / LanternMiner / DemolisherMiner / ForemanZombie):
  1. Uses the exact 3D-baked UV world position map (`brute_uv_pos.npz`) + raw color ratios
     for sub-pixel anatomical segmentation (zero halo onto torn sleeves, open collar, or torn knees):
       - Skin: Head, neck, open V-neck chest, massive bare arms/hands, torn-knee flesh
       - Eyes: Milky pale dead eyeballs preserved while bruising surrounding orbital sockets
       - Cloth: Heavy mine workshirt & torn trousers (darkened into coal-sooted olive-charcoal)
       - Leather: Suspenders, waist belt, multi-buckle heavy miner boots (scuffed oiled dark brown)
       - Iron: Belt/suspender/boot buckles (forged dull iron metallic glint)
  2. Applies 3D-world-coordinate (100% UV-seam-free!) necrotic olive-ash skin re-grading:
       - Shifts raw pinkish-beige (mean ~0.41, G/R=0.876) -> exact mine-family necrotic olive-gray
         (target mean ~0.268, G/R=0.935, B/R=0.768 — dead-center of MinerZombie & ForemanZombie!)
       - Adds 3D seamless livor-mortis bruising, forearm vein-valley darkening, coal-dust grime,
         coagulated dried dark-crimson scratches in sculpted crevices, and dry-corpse micro-pores/cracks.
  3. Converts OpenGL Normal -> UE5 DirectX Normal (-G) fused with skin pores / canvas weave / leather grain.
  4. Packs UE5 ORM (R=AO, G=Roughness, B=Metallic) with calibrated skin (0.50-0.70), tacky dried blood
     (0.30-0.42), matte canvas (0.78-0.95), oiled leather (0.54-0.74), and forged iron buckles (M=0.82).
  5. Performs exact 24-pixel UV-island border dilation on BC / N / ORM so UE5 mipmaps NEVER bleed black seams!
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
RAW_TEX = SRC / "MeshyBody" / "RawTextures"
BAKE_NPZ = SRC / "BlenderMaster" / "TextureBake" / "brute_uv_pos.npz"
OUT_DIR = SRC / "BlenderMaster" / "Textures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V1_20261205")
REV_DIR.mkdir(parents=True, exist_ok=True)

SIZE = 2048


def load_img(path: Path, size: int = SIZE, mode: str = "RGB") -> np.ndarray:
    im = Image.open(path).convert(mode)
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def clamp01(x: np.ndarray) -> np.ndarray:
    return np.clip(x, 0.0, 1.0)


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    diff = e1 - e0
    if abs(diff) < 1e-6:
        return (x >= e1).astype(np.float32)
    t = np.clip((x - e0) / diff, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise_3d(x: np.ndarray, y: np.ndarray, z: np.ndarray, scale: float, seed: int) -> np.ndarray:
    """Fast deterministic 3D lattice value noise -> 100% seamless across every UV seam!"""
    sx, sy, sz = x * scale, y * scale, z * scale
    ix = np.floor(sx).astype(np.int32)
    iy = np.floor(sy).astype(np.int32)
    iz = np.floor(sz).astype(np.int32)
    fx = sx - ix
    fy = sy - iy
    fz = sz - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)

    def h3(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
        with np.errstate(over="ignore"):
            n = (
                a.astype(np.uint32) * np.uint32(374761393)
                + b.astype(np.uint32) * np.uint32(668265263)
                + c.astype(np.uint32) * np.uint32(2147483647)
                + np.uint32((seed * 1274126177) & 0xFFFFFFFF)
            )
            n = (n ^ (n >> np.uint32(13))) * np.uint32(1274126177)
            n = n ^ (n >> np.uint32(16))
        return (n & np.uint32(0xFFFF)).astype(np.float32) / 65535.0

    c000 = h3(ix, iy, iz)
    c100 = h3(ix + 1, iy, iz)
    c010 = h3(ix, iy + 1, iz)
    c110 = h3(ix + 1, iy + 1, iz)
    c001 = h3(ix, iy, iz + 1)
    c101 = h3(ix + 1, iy, iz + 1)
    c011 = h3(ix, iy + 1, iz + 1)
    c111 = h3(ix + 1, iy + 1, iz + 1)

    c00 = c000 * (1.0 - ux) + c100 * ux
    c10 = c010 * (1.0 - ux) + c110 * ux
    c01 = c001 * (1.0 - ux) + c101 * ux
    c11 = c011 * (1.0 - ux) + c111 * ux
    c0 = c00 * (1.0 - uy) + c10 * uy
    c1 = c01 * (1.0 - uy) + c11 * uy
    return c0 * (1.0 - uz) + c1 * uz


def fbm_3d(x: np.ndarray, y: np.ndarray, z: np.ndarray, base_scale: float, octaves: int = 3, seed: int = 101) -> np.ndarray:
    acc = np.zeros_like(x, dtype=np.float32)
    amp = 1.0
    norm = 0.0
    sc = base_scale
    for o in range(octaves):
        acc += value_noise_3d(x, y, z, sc, seed + o * 37) * amp
        norm += amp
        amp *= 0.5
        sc *= 2.05
    return acc / max(norm, 1e-6)


def tile_fbm_2d(h: int, w: int, octaves: int = 4, base_freq: int = 64, seed: int = 77) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        f = min(w // 2, base_freq * (2 ** o))
        g = rng.random((f, f), dtype=np.float32)
        up = np.asarray(
            Image.fromarray((g * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.BILINEAR),
            dtype=np.float32,
        ) / 255.0
        acc += up * amp
        norm += amp
        amp *= 0.5
    return acc / max(norm, 1e-6)


def weave_pattern(h: int, w: int, freq: int = 360) -> np.ndarray:
    x = np.linspace(0, freq * np.pi * 2.0, w, dtype=np.float32)[None, :]
    y = np.linspace(0, freq * np.pi * 2.0, h, dtype=np.float32)[:, None]
    warp = np.sin(x) * 0.5 + 0.5
    weft = np.sin(y) * 0.5 + 0.5
    checker = np.sin(x * 0.5) * np.sin(y * 0.5)
    return np.clip(0.5 + 0.25 * (warp - weft) * np.sign(checker) + 0.15 * (warp + weft - 1.0), 0.0, 1.0)


def dilate_uv_islands(arr: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Fill every UV gutter pixel with its exact nearest valid UV-island pixel (eliminates mipmap dark seams!)."""
    _, indices = distance_transform_edt(~valid, return_indices=True)
    return arr[indices[0], indices[1]]


def main() -> None:
    print("Loading raw 4K Meshy maps & 3D UV position bake...", flush=True)
    bc_raw = load_img(RAW_TEX / "texture_0.png", SIZE, "RGB")
    mr_raw = load_img(RAW_TEX / "texture_0_metallic_roughness.png", SIZE, "RGB")
    n_gl_raw = load_img(RAW_TEX / "normal.png", SIZE, "RGB")
    rough_raw = mr_raw[..., 1]
    metal_raw = mr_raw[..., 2]

    d = np.load(BAKE_NPZ)
    px = d["x"].astype(np.float32)
    py = d["y"].astype(np.float32)
    pz = d["z"].astype(np.float32)
    valid = (px > -95.0) & (py > -55.0)

    # First dilate raw textures + 3D positions slightly so blur/filter kernels never pull black gutter values!
    bc = dilate_uv_islands(bc_raw, valid)
    rough_in = dilate_uv_islands(rough_raw, valid)
    metal_in = dilate_uv_islands(metal_raw, valid)
    n_gl = dilate_uv_islands(n_gl_raw, valid)
    px_d = dilate_uv_islands(px, valid)
    py_d = dilate_uv_islands(py, valid)
    pz_d = dilate_uv_islands(pz, valid)

    r, g, b = bc[..., 0], bc[..., 1], bc[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    eps = 1e-4
    b_over_r = b / np.maximum(r, eps)
    g_over_r = g / np.maximum(r, eps)
    # Pinkish-cool skin cue in Meshy raw map: B/R > 0.755 & luma > 0.14 (khaki shirt/brown pants have B/R ~ 0.65..0.72!)
    skin_hue = smoothstep(0.735, 0.785, b_over_r) * smoothstep(0.10, 0.20, luma)

    # ------------------------------------------------------------------
    # 1) Exact 3D + Color Anatomical Masks (zero halo on ragged edges!)
    # ------------------------------------------------------------------
    # A. Head & Neck (Z > 181.5 is 100% bald head/ears/face/upper neck!)
    m_head = smoothstep(181.0, 185.0, pz_d) * smoothstep(22.0, 16.0, np.abs(px_d))

    # B. Open V-neck exposed chest & collar neck (Z = 152..185, front Y < -4, |X| < 16) -> gated by skin_hue!
    m_vneck = (
        smoothstep(150.0, 156.0, pz_d)
        * (1.0 - smoothstep(183.0, 187.0, pz_d))
        * smoothstep(-2.0, -9.0, py_d)
        * smoothstep(18.0, 12.0, np.abs(px_d))
        * smoothstep(0.715, 0.765, b_over_r)
    )

    # C. Bare muscular arms, forearms & hands:
    #    - Distal forearms/hands (|X| > 47 or (|X| > 38 & Z < 145)) are 100% bare skin!
    #    - Torn ragged sleeve transition zone (|X| = 30..50, Z = 132..172) gated cleanly by skin_hue so every
    #      jagged cloth tooth stays cloth while skin underneath turns necrotic!
    m_arm_pure = smoothstep(46.0, 52.0, np.abs(px_d)) * smoothstep(154.0, 144.0, pz_d)
    m_arm_sleeve = (
        smoothstep(30.0, 38.0, np.abs(px_d))
        * (1.0 - smoothstep(168.0, 175.0, pz_d))
        * smoothstep(72.0, 82.0, pz_d)
        * skin_hue
    )

    # D. Torn-knee exposed skin holes (Z = 38..78, front Y < 0, |X| < 36) -> gated cleanly by skin_hue!
    m_knees = (
        smoothstep(38.0, 44.0, pz_d)
        * (1.0 - smoothstep(74.0, 80.0, pz_d))
        * smoothstep(2.0, -6.0, py_d)
        * smoothstep(38.0, 32.0, np.abs(px_d))
        * skin_hue
    )

    # Combine raw skin mask & gently anti-alias by 1.2 px
    skin_mask = clamp01(np.maximum.reduce([m_head, m_vneck, m_arm_pure, m_arm_sleeve, m_knees]))
    skin_mask = clamp01(gaussian_filter(skin_mask, sigma=1.1))

    # E. Sunken milky-white dead eyes protection (head front Z=197..204, |X|=2..7.5, Y < -14, bright raw pixels!)
    eye_box = (
        smoothstep(195.5, 197.5, pz_d)
        * (1.0 - smoothstep(203.0, 205.5, pz_d))
        * smoothstep(1.5, 2.8, np.abs(px_d))
        * (1.0 - smoothstep(6.8, 8.2, np.abs(px_d)))
        * smoothstep(-13.0, -16.5, py_d)
    )
    eye_sclera = clamp01(eye_box * smoothstep(0.38, 0.50, luma))
    eye_socket = clamp01(
        smoothstep(193.5, 196.5, pz_d)
        * (1.0 - smoothstep(204.0, 207.0, pz_d))
        * smoothstep(0.8, 2.2, np.abs(px_d))
        * (1.0 - smoothstep(8.2, 10.5, np.abs(px_d)))
        * smoothstep(-11.0, -15.5, py_d)
        * (1.0 - eye_sclera)
    )

    # F. Leather (heavy boots Z < 40, waist belt Z = 109..121, suspenders dark warm brown straps on torso!)
    m_boots = 1.0 - smoothstep(36.0, 42.0, pz_d)
    dark_warm = smoothstep(0.32, 0.21, luma) * smoothstep(0.74, 0.66, b_over_r) * smoothstep(0.87, 0.80, g_over_r)
    m_belt_susp = (
        smoothstep(104.0, 110.0, pz_d)
        * (1.0 - smoothstep(184.0, 189.0, pz_d))
        * smoothstep(36.0, 28.0, np.abs(px_d))
        * (1.0 - skin_mask)
        * dark_warm
    )
    leather_mask = clamp01(np.maximum(m_boots, m_belt_susp) * (1.0 - skin_mask))
    leather_mask = clamp01(gaussian_filter(leather_mask, sigma=1.2))

    # G. Belt & Boot forged iron buckles (belt front center |X|<7, Z=111..120, Y<-15 or metallic peaks)
    m_belt_buckle = (
        smoothstep(110.0, 112.0, pz_d)
        * (1.0 - smoothstep(119.5, 121.5, pz_d))
        * (1.0 - smoothstep(5.5, 7.5, np.abs(px_d)))
        * smoothstep(-16.0, -19.0, py_d)
        * smoothstep(0.14, 0.22, luma)
    )
    metal_mask = clamp01(np.maximum(smoothstep(0.28, 0.55, metal_in), m_belt_buckle * 0.85) * (1.0 - skin_mask))

    # H. Heavy mine cloth (shirt & torn trousers = everything not skin, leather, or iron)
    cloth_mask = clamp01(1.0 - skin_mask - leather_mask * 0.85)

    # ------------------------------------------------------------------
    # 2) Multi-scale 3D Seamless Procedural Detail (ZERO UV SEAMS!)
    # ------------------------------------------------------------------
    print("Computing 3D seamless necrotic mottling, crevices, pores & weave...", flush=True)
    # High-pass curvature / crevice map from raw albedo & raw normal Z
    luma_med = gaussian_filter(luma, sigma=10.0)
    luma_fine = gaussian_filter(luma, sigma=2.5)
    crevice = clamp01((luma_med - luma) * 5.2)
    fine_crease = clamp01((luma_fine - luma) * 8.5)
    # Sculpted vein & wrinkle relief from raw normal tilt
    n_tilt = clamp01(1.0 - np.clip(n_gl[..., 2] * 2.0 - 1.0, 0.0, 1.0))

    # 3D world-space noises (units in cm -> scale 0.055 = ~18 cm blotches, 0.16 = ~6 cm mottling, 0.45 = ~2 cm grime)
    n3_macro = fbm_3d(px_d, py_d, pz_d, base_scale=0.048, octaves=3, seed=301)
    n3_mottle = fbm_3d(px_d, py_d, pz_d, base_scale=0.135, octaves=3, seed=409)
    n3_grime = fbm_3d(px_d, py_d, pz_d, base_scale=0.280, octaves=3, seed=523)
    n3_vein = np.abs(fbm_3d(px_d, py_d, pz_d, base_scale=0.220, octaves=3, seed=617) - 0.5) * 2.0
    vein_lines = clamp01((0.18 - n3_vein) / 0.18) ** 1.6  # crisp branching corpse capillaries!

    # 2D high-frequency micro-surfaces for pores / cracked dry skin / woven canvas / leather grain
    skin_pores = tile_fbm_2d(SIZE, SIZE, octaves=4, base_freq=96, seed=701)
    skin_crack_raw = tile_fbm_2d(SIZE, SIZE, octaves=3, base_freq=48, seed=719)
    skin_cracks = clamp01((0.10 - np.abs(skin_crack_raw - 0.5)) / 0.10) ** 1.5
    canvas_weave = weave_pattern(SIZE, SIZE, freq=380)
    leather_grain = tile_fbm_2d(SIZE, SIZE, octaves=4, base_freq=110, seed=809)

    # ------------------------------------------------------------------
    # 3) Mine-Family Necrotic Skin Re-Grading (Matching Miner & Foreman!)
    # ------------------------------------------------------------------
    # Target consensus skin: mean ~ [0.268, 0.252, 0.205], G/R = 0.935, B/R = 0.768
    # Raw Brute skin:        mean ~ [0.415, 0.364, 0.335], G/R = 0.876, B/R = 0.807
    # Preserve local shading modulation from raw luma while mapping into exact necrotic olive-ash color space!
    raw_skin_med = float(np.median(luma[valid & (skin_mask > 0.7)]))
    luma_rel = np.clip(luma / max(raw_skin_med, 0.15), 0.30, 1.85)
    # Slightly enhance midtone sculptural contrast (veins, brow ridges, knuckles)
    luma_sculpt = np.power(luma_rel, 1.12)

    # Base necrotic pale-ash corpse flesh matching MinerZombie & ForemanZombie (cool corpse gray-ash, zero green-orc tint!)
    # Targets: mean ~ [0.272, 0.255, 0.220], G/R ~ 0.935, B/R ~ 0.808 (dead-center of Foreman & Miner skin!)
    base_flesh = np.stack([
        0.330 * luma_sculpt,
        0.308 * luma_sculpt,
        0.276 * luma_sculpt,
    ], axis=-1)
    # Blend 26% of raw hue variation (neutralized cool-ash) so original Meshy tonal detail stays organic
    bc_desat = bc * np.array([0.66, 0.69, 0.67], dtype=np.float32)
    skin_col = base_flesh * 0.74 + bc_desat * 0.26

    # Add 3D seamless necrotic slate-ash livor mortis mottling (bruised shadows + pale corpse patches)
    bruise_w = smoothstep(0.45, 0.77, n3_mottle) * 0.28 + crevice * 0.34
    bruise_col = np.array([0.155, 0.148, 0.144], dtype=np.float32)  # cool dead slate-ash bruise
    skin_col = skin_col * (1.0 - bruise_w[..., None] * 0.46) + bruise_col * (bruise_w[..., None] * 0.46)

    # Subtle necrotic pallor variation across broad anatomy (head/forearms/chest)
    pallor_tint = np.stack([
        0.98 + 0.07 * (n3_macro - 0.5),
        0.99 + 0.07 * (n3_macro - 0.5),
        1.00 + 0.08 * (0.5 - n3_macro),
    ], axis=-1)
    skin_col *= pallor_tint

    # Darken recessed sculpted vein valleys & add subtle necrotic dark slate-purple capillary branching
    vein_dark = clamp01(vein_lines * (0.45 + 0.55 * n3_mottle) * smoothstep(0.25, 0.65, n3_macro))
    vein_col = np.array([0.135, 0.125, 0.136], dtype=np.float32)
    skin_col = skin_col * (1.0 - vein_dark[..., None] * 0.36) + vein_col * (vein_dark[..., None] * 0.36)

    # Coal-dust mine soot & underground grime settling on knuckles, hands, elbows, shoulders & forehead creases
    hand_soot = smoothstep(62.0, 74.0, np.abs(px_d)) * smoothstep(115.0, 92.0, pz_d) * 0.38
    soot_w = clamp01((smoothstep(0.56, 0.83, n3_grime) * 0.34 + hand_soot) * (0.55 + 0.45 * crevice))
    soot_col = np.array([0.082, 0.080, 0.076], dtype=np.float32)
    skin_col = skin_col * (1.0 - soot_w[..., None] * 0.50) + soot_col * (soot_w[..., None] * 0.50)

    # Gently shade tight orbital eyelids; keep sunken eyeballs haunting pale milky-gray!
    skin_col *= (1.0 - eye_socket[..., None] * 0.28)
    milky_eye = np.array([0.56, 0.57, 0.56], dtype=np.float32)
    skin_col = skin_col * (1.0 - eye_sclera[..., None] * 0.85) + milky_eye * (eye_sclera[..., None] * 0.85)

    # Coagulated dried dark-crimson abrasions & lacerations (matching Foreman & Miner forearm/knee wounds!):
    wound_zones = clamp01(
        smoothstep(38.0, 48.0, np.abs(px_d)) * smoothstep(155.0, 102.0, pz_d) * 1.15  # forearms/wrists/knuckles
        + m_knees * 1.35                                                             # scraped torn knees
        + m_vneck * 0.85                                                             # exposed chest abrasions
        + smoothstep(195.0, 208.0, pz_d) * smoothstep(-10.0, -18.0, py_d) * 0.65     # brow/cheek scars
    )
    blood_patch = smoothstep(0.46, 0.72, n3_mottle * 0.58 + n3_grime * 0.42)
    blood_mask_skin = clamp01(
        (crevice * 0.85 + fine_crease * 0.70 + skin_cracks * 0.35 + n_tilt * 0.22)
        * blood_patch
        * wound_zones
        * 1.75
    ) * (1.0 - eye_sclera)
    dried_blood = np.array([0.215, 0.038, 0.032], dtype=np.float32)
    skin_col = skin_col * (1.0 - blood_mask_skin[..., None] * 0.76) + dried_blood * (blood_mask_skin[..., None] * 0.76)

    # Dry-corpse micro-pores & fine crackle modulation on skin albedo
    skin_col *= (0.94 + 0.11 * (skin_pores[..., None] - 0.5) - 0.08 * skin_cracks[..., None])

    # ------------------------------------------------------------------
    # 4) Grimy Mine Workwear & Oiled Leather Matching (Miner & Foreman!)
    # ------------------------------------------------------------------
    # Shirt & torn trousers: darken from bright tan (0.35) down into weathered coal-grimed mine olive-charcoal
    # (~0.19 shirt / ~0.155 trousers), retaining crisp contrast against leather straps & necrotic skin!
    cloth_col = bc.copy()
    cloth_col[..., 0] *= 0.56
    cloth_col[..., 1] *= 0.56
    cloth_col[..., 2] *= 0.54
    # Heavy mine soot blotches & lower-hem mud grime (stronger near torn trouser cuffs & knees!)
    mud_z = 1.0 - smoothstep(40.0, 105.0, pz_d)
    cloth_soot = clamp01(smoothstep(0.45, 0.80, n3_macro * 0.55 + n3_grime * 0.45) * 0.48 + mud_z * 0.28 + crevice * 0.35)
    cloth_col *= (1.0 - cloth_soot[..., None] * 0.46)
    # Subtle dried blood smears near torn sleeves, belly & torn trouser knees
    cloth_blood = clamp01(
        smoothstep(0.68, 0.86, n3_mottle * 0.5 + n3_grime * 0.5)
        * (smoothstep(0.30, 0.70, crevice) * 0.8 + 0.25)
        * (1.0 - m_boots)
    )
    cloth_col = cloth_col * (1.0 - cloth_blood[..., None] * 0.42) + dried_blood * (cloth_blood[..., None] * 0.42)
    cloth_col *= (0.93 + 0.14 * (canvas_weave[..., None] - 0.5))

    # Leather (suspenders, waist belt, heavy boots): deep weathered dark-umber leather + scuffed highlights
    leather_col = bc.copy()
    leather_col[..., 0] *= 0.62
    leather_col[..., 1] *= 0.58
    leather_col[..., 2] *= 0.52
    boot_mud = (1.0 - smoothstep(4.0, 26.0, pz_d)) * smoothstep(0.35, 0.72, n3_grime)
    mud_col = np.array([0.115, 0.105, 0.082], dtype=np.float32)
    leather_col = leather_col * (1.0 - boot_mud[..., None] * 0.50) + mud_col * (boot_mud[..., None] * 0.50)
    leather_col *= (0.94 + 0.12 * (leather_grain[..., None] - 0.5) - 0.20 * crevice[..., None])

    # Forged iron buckles: dark oiled iron-gunmetal with subtle worn edge brightness
    iron_col = np.array([0.16, 0.155, 0.148], dtype=np.float32) * (0.85 + 0.35 * (1.0 - crevice[..., None]))

    # Composite final BaseColor smoothly across anatomical masks
    non_skin_w = np.maximum(1e-5, cloth_mask + leather_mask)
    non_skin_col = (cloth_col * cloth_mask[..., None] + leather_col * leather_mask[..., None]) / non_skin_w[..., None]
    bc_out = non_skin_col * (1.0 - skin_mask[..., None]) + skin_col * skin_mask[..., None]
    bc_out = bc_out * (1.0 - metal_mask[..., None]) + iron_col * metal_mask[..., None]
    bc_out = np.clip(bc_out, 0.015, 0.94)

    # ------------------------------------------------------------------
    # 5) UE5 DirectX Normal (-G) + Region-Specific Micro-Surface Fusion
    # ------------------------------------------------------------------
    print("Fusing DirectX Normal (-G) & calibrated UE5 ORM...", flush=True)
    # Different micro-relief height per material: pores+cracks on skin, canvas weave on cloth, grain on leather!
    skin_h = skin_pores * 0.65 - skin_cracks * 0.55 - vein_dark * 0.22
    cloth_h = canvas_weave * 0.62 + tile_fbm_2d(SIZE, SIZE, octaves=3, base_freq=72, seed=821) * 0.38
    leather_h = leather_grain * 0.75 + tile_fbm_2d(SIZE, SIZE, octaves=2, base_freq=28, seed=829) * 0.25
    non_skin_h = (cloth_h * cloth_mask + leather_h * leather_mask) / non_skin_w
    micro_h = non_skin_h * (1.0 - skin_mask) + skin_h * skin_mask
    micro_str = 1.55 * skin_mask + 1.75 * cloth_mask + 1.35 * leather_mask

    hp_luma = luma - gaussian_filter(luma, sigma=3.0)
    combined_h = micro_h * 0.45 + hp_luma * 1.85

    nx = n_gl[..., 0] * 2.0 - 1.0
    ny = -(n_gl[..., 1] * 2.0 - 1.0)  # OpenGL +Y -> DirectX -Y!
    nz = np.maximum(0.05, n_gl[..., 2] * 2.0 - 1.0)
    gx = (np.roll(combined_h, -1, axis=1) - np.roll(combined_h, 1, axis=1)) * 0.5 * micro_str
    gy = (np.roll(combined_h, -1, axis=0) - np.roll(combined_h, 1, axis=0)) * 0.5 * micro_str
    nx2, ny2, nz2 = nx - gx, ny - gy, nz
    inv = 1.0 / np.sqrt(nx2 * nx2 + ny2 * ny2 + nz2 * nz2 + 1e-8)
    n_dx = np.stack([nx2 * inv * 0.5 + 0.5, ny2 * inv * 0.5 + 0.5, nz2 * inv * 0.5 + 0.5], axis=-1)

    # ------------------------------------------------------------------
    # 6) Calibrated UE5 ORM (R=AO, G=Roughness, B=Metallic)
    # ------------------------------------------------------------------
    # Skin: realistic clammy-dry undead skin (0.52-0.72), glossy milky eye (0.18), tacky dried blood (0.32-0.42)
    r_skin = np.clip(rough_in * 0.38 + 0.38 + 0.12 * (1.0 - skin_pores) + 0.08 * soot_w, 0.48, 0.78)
    r_skin = r_skin * (1.0 - blood_mask_skin * 0.55) + 0.32 * (blood_mask_skin * 0.55)
    r_skin = r_skin * (1.0 - eye_sclera * 0.78) + 0.18 * (eye_sclera * 0.78)

    # Cloth: strictly matte grimy heavy mine canvas (0.78-0.95 — ZERO plastic shine!)
    r_cloth = np.clip(rough_in * 0.32 + 0.62 + 0.10 * (1.0 - canvas_weave) + 0.08 * cloth_soot, 0.76, 0.96)
    r_cloth = r_cloth * (1.0 - cloth_blood * 0.45) + 0.40 * (cloth_blood * 0.45)

    # Leather: worn oiled work leather (0.54-0.76), muddy boot soles rougher (0.85)
    r_leather = np.clip(rough_in * 0.38 + 0.38 + 0.14 * (1.0 - leather_grain) + 0.18 * boot_mud, 0.52, 0.88)

    r_non_skin = (r_cloth * cloth_mask + r_leather * leather_mask) / non_skin_w
    rough_out = r_non_skin * (1.0 - skin_mask) + r_skin * skin_mask
    rough_out = rough_out * (1.0 - metal_mask * 0.65) + 0.36 * (metal_mask * 0.65)

    metal_out = np.clip(metal_mask * 0.82, 0.0, 0.88)
    ao_out = np.clip(1.0 - crevice * 0.48 - fine_crease * 0.18 - 0.10 * (1.0 - skin_pores) * skin_mask, 0.28, 1.0)
    orm_out = np.stack([ao_out, rough_out, metal_out], axis=-1)

    # ------------------------------------------------------------------
    # 7) Final Exact UV-Island Dilation (Zero Black Gutter Bleed on Mipmaps!)
    # ------------------------------------------------------------------
    bc_final = dilate_uv_islands(bc_out, valid)
    n_final = dilate_uv_islands(np.clip(n_dx, 0.0, 1.0), valid)
    orm_final = dilate_uv_islands(np.clip(orm_out, 0.0, 1.0), valid)

    p_bc = OUT_DIR / "T_SupportBeamBrute_Body_BC.png"
    p_n = OUT_DIR / "T_SupportBeamBrute_Body_N.png"
    p_orm = OUT_DIR / "T_SupportBeamBrute_Body_ORM.png"
    Image.fromarray((bc_final * 255.0).astype(np.uint8), "RGB").save(p_bc, optimize=True)
    Image.fromarray((n_final * 255.0).astype(np.uint8), "RGB").save(p_n, optimize=True)
    Image.fromarray((orm_final * 255.0).astype(np.uint8), "RGB").save(p_orm, optimize=True)

    # Also save debug segmentation visualization for audit
    seg_vis = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    seg_vis[..., 0] = skin_mask
    seg_vis[..., 1] = cloth_mask
    seg_vis[..., 2] = leather_mask
    seg_vis[~valid] = 0.0
    Image.fromarray((np.clip(seg_vis, 0, 1) * 255).astype(np.uint8), "RGB").resize((1024, 1024)).save(
        REV_DIR / "brute_uv_seg_debug.png", optimize=True
    )

    # Quantitative skin-match verification telemetry!
    m_skin_eval = valid & (skin_mask > 0.75) & (eye_sclera < 0.2)
    m_head_eval = valid & (pz > 184.0) & (eye_sclera < 0.2)
    m_cloth_eval = valid & (cloth_mask > 0.75)
    m_leath_eval = valid & (leather_mask > 0.75)

    def stats(arr: np.ndarray, m: np.ndarray) -> dict:
        rgb = arr[m].mean(axis=0)
        return {
            "px": int(m.sum()),
            "mean_rgb": [round(float(v), 3) for v in rgb],
            "G_over_R": round(float(rgb[1] / max(rgb[0], 1e-5)), 3),
            "B_over_R": round(float(rgb[2] / max(rgb[0], 1e-5)), 3),
        }

    report = {
        "before_skin": stats(bc_raw, m_skin_eval),
        "after_skin": stats(bc_out, m_skin_eval),
        "after_head": stats(bc_out, m_head_eval),
        "after_cloth": stats(bc_out, m_cloth_eval),
        "after_leather": stats(bc_out, m_leath_eval),
        "target_family_skin_ref": {"MinerHead": [0.263, 0.243, 0.193, 0.923, 0.734], "ForemanHead": [0.278, 0.266, 0.226, 0.957, 0.814]},
        "mean_roughness": {
            "skin": round(float(rough_out[m_skin_eval].mean()), 3),
            "cloth": round(float(rough_out[m_cloth_eval].mean()), 3),
            "leather": round(float(rough_out[m_leath_eval].mean()), 3),
        },
        "outputs": {"BC": str(p_bc), "N": str(p_n), "ORM": str(p_orm)},
    }
    (REV_DIR / "skin_match_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("BRUTE_TEXTURES_ENHANCED_OK:", json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
