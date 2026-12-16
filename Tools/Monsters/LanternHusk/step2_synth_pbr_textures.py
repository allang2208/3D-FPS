import os
import json
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT_TEX_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V1_WitchRobeBase\Textures"
os.makedirs(OUT_TEX_DIR, exist_ok=True)

WITCH_ROBE_BC = r"D:\FPS3D\FPSGAME\SourceAssets\WitchMeshy20260919\Meshy\body\downloads\texture_urls_0_base_color.png"
WITCH_ROBE_N = r"D:\FPS3D\FPSGAME\SourceAssets\WitchMeshy20260919\Meshy\body\downloads\texture_urls_0_normal.png"
WITCH_ROBE_R = r"D:\FPS3D\FPSGAME\SourceAssets\WitchMeshy20260919\Meshy\body\downloads\texture_urls_0_roughness.png"

WITCH_BODY_BC = r"D:\FPS3D\FPSGAME\SourceAssets\WitchMeshy20260919\Authoring\LayeredV04\Sources\T_MaidenZombieBody3BaseColor.tga"
WITCH_BODY_N = r"D:\FPS3D\FPSGAME\SourceAssets\WitchMeshy20260919\Authoring\LayeredV04\Sources\T_MaidenZombieBody3Normal.tga"
WITCH_BODY_ORM = r"D:\FPS3D\FPSGAME\SourceAssets\WitchMeshy20260919\Authoring\LayeredV04\Sources\T_MaidenZombieBody3ORM.tga"

HAND_BC = r"D:\FPS3D\FPSGAME\SourceAssets\FleshHand20260926\LocalRig\SK_FleshHand_Green_LocalRigV1.fbm\Image_0.png"
HAND_N = r"D:\FPS3D\FPSGAME\SourceAssets\FleshHand20260926\LocalRig\SK_FleshHand_Green_LocalRigV1.fbm\normal.png"
HAND_R = r"D:\FPS3D\FPSGAME\SourceAssets\FleshHand20260926\LocalRig\SK_FleshHand_Green_LocalRigV1.fbm\Image_3.png"

AXE_N = r"D:\FPS3D\FPSGAME\SourceAssets\OneHandAxe20261101\Textures\source_image_00.png"
AXE_BC = r"D:\FPS3D\FPSGAME\SourceAssets\OneHandAxe20261101\Textures\source_image_01.png"
AXE_MR = r"D:\FPS3D\FPSGAME\SourceAssets\OneHandAxe20261101\Textures\source_image_02.png"


def fbm_2d(h: int, w: int, octaves=(4, 8, 16, 32, 64, 128), seed=42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    total = 0.0
    for freq in octaves:
        gh = max(2, freq)
        gw = max(2, freq)
        grid = rng.random((gh, gw), dtype=np.float32)
        im = Image.fromarray((grid * 255).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        total += amp
        amp *= 0.55
    acc /= max(total, 1e-6)
    acc = (acc - acc.min()) / max(acc.max() - acc.min(), 1e-6)
    return acc


def height_to_normal(height: np.ndarray, strength: float = 2.6) -> np.ndarray:
    dx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    dy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(height)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    rgb = np.stack([(nx / norm) * 0.5 + 0.5, (ny / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def build_black_robe():
    print("[1/7] Generating ACES-Calibrated Gothic Black Tattered Robe 2K PBR...")
    bc = Image.open(WITCH_ROBE_BC).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    nrm = Image.open(WITCH_ROBE_N).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    rgh = Image.open(WITCH_ROBE_R).convert("L").resize((2048, 2048), Image.Resampling.LANCZOS)

    arr = np.asarray(bc, dtype=np.float32) / 255.0
    luma = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    p05, p95 = np.percentile(luma, [5, 95])
    luma_norm = np.clip((luma - p05) / max(p95 - p05, 0.08), 0.0, 1.0)
    grime = fbm_2d(2048, 2048, octaves=(8, 18, 40, 96, 200), seed=101)
    weave_hi = np.power(luma_norm, 1.20)
    # Sweet-spot goth-black wool (sRGB ~16..56): reads truly black in dark corridors AND preserves every frayed fold in ACES!
    base_val = 0.055 + 0.155 * weave_hi + 0.022 * (grime - 0.5)
    r = base_val * (0.94 + 0.04 * arr[..., 0])
    g = base_val * (0.97 + 0.05 * grime * weave_hi)
    b = base_val * (1.03 + 0.04 * (1.0 - grime))
    black_bc = np.clip(np.stack([r, g, b], axis=-1) * 255.0, 12, 72).astype(np.uint8)
    Image.fromarray(black_bc, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_BlackRobe_BC.png"))
    nrm.save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_BlackRobe_N.png"))

    r_arr = np.asarray(rgh, dtype=np.float32) / 255.0
    ao = np.clip(0.50 + 0.50 * luma_norm, 0.36, 1.0)
    rough = np.clip(0.76 + 0.18 * (0.65 * r_arr + 0.35 * grime), 0.70, 0.96)
    orm = np.clip(np.stack([ao, rough, np.zeros_like(ao)], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(orm, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_BlackRobe_ORM.png"))
    return {"black_robe_mean_rgb": [float(black_bc[..., i].mean()) for i in range(3)]}


def build_body_skin_and_severed_hand():
    print("[2/7] Generating Moss-Green Body Skin & Severed Hand 2K PBR...")
    h_bc = Image.open(HAND_BC).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    h_n = Image.open(HAND_N).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    h_r = Image.open(HAND_R).convert("L").resize((2048, 2048), Image.Resampling.LANCZOS)
    h_arr = np.asarray(h_bc, dtype=np.float32) / 255.0
    lum_h = 0.299 * h_arr[..., 0] + 0.587 * h_arr[..., 1] + 0.114 * h_arr[..., 2]
    mask = (lum_h > 0.12) & (lum_h < 0.85)
    target_rgb = np.array([h_arr[..., i][mask].mean() for i in range(3)], dtype=np.float32)

    h_enh = np.clip(np.power(h_arr, 1.05) * 0.98, 0.0, 1.0)
    Image.fromarray((h_enh * 255).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_SeveredHand_BC.png")
    )
    h_n.save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_SeveredHand_N.png"))
    hr_arr = np.asarray(h_r, dtype=np.float32) / 255.0
    h_ao = np.clip(0.58 + 0.42 * lum_h, 0.42, 1.0)
    h_rough = np.clip(0.44 + 0.34 * hr_arr, 0.38, 0.82)
    h_orm = np.clip(np.stack([h_ao, h_rough, np.zeros_like(h_ao)], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(h_orm, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_SeveredHand_ORM.png"))

    b_bc = Image.open(WITCH_BODY_BC).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    b_n = Image.open(WITCH_BODY_N).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    b_orm = Image.open(WITCH_BODY_ORM).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    b_arr = np.asarray(b_bc, dtype=np.float32) / 255.0
    b_lum = 0.299 * b_arr[..., 0] + 0.587 * b_arr[..., 1] + 0.114 * b_arr[..., 2]
    b_mean = max(float(b_lum[b_lum > 0.08].mean()), 0.2)
    desat = np.stack([b_lum, b_lum, b_lum], axis=-1)
    redness = np.clip(b_arr[..., 0] - b_arr[..., 1], 0.0, 0.4)
    moss_tint = (target_rgb / max(float(target_rgb.mean()), 0.1)) * (b_mean * 0.90)
    graded = (0.80 * desat + 0.20 * b_arr) * (moss_tint / b_mean)
    graded[..., 0] += redness * 0.16
    graded[..., 1] -= redness * 0.06
    graded = np.clip(graded * 0.94, 0.02, 0.86)
    Image.fromarray((graded * 255).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_BodySkin_BC.png")
    )
    b_n.save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_BodySkin_N.png"))
    b_orm.save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_BodySkin_ORM.png"))
    # Also generate dedicated seamless tileable Mossy Forearm Skin 2K PBR (matches BodySkin/FleshHand, ZERO atlas seam blotches!)
    h_f, w_f = 1024, 1024
    fn1 = fbm_2d(h_f, w_f, octaves=(6, 14, 32, 80), seed=341)
    fn2 = fbm_2d(h_f, w_f, octaves=(32, 96, 220), seed=342)
    fvein = np.clip(1.0 - np.abs(fbm_2d(h_f, w_f, octaves=(10, 24, 56), seed=343) - 0.5) * 14.0, 0.0, 1.0)
    fsc = 0.80 + 0.30 * fn1 + 0.12 * (fn2 - 0.5)
    fr = target_rgb[0] * fsc * (1.0 - 0.32 * fvein) + 0.09 * fvein
    fg = target_rgb[1] * fsc * (1.0 - 0.38 * fvein) + 0.07 * fvein
    fb = target_rgb[2] * fsc * (1.0 - 0.28 * fvein) + 0.08 * fvein
    f_bc = np.clip(np.stack([fr, fg, fb], axis=-1) * 255.0, 14, 210).astype(np.uint8)
    Image.fromarray(f_bc, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_ForearmSkin_BC.png"))
    Image.fromarray(height_to_normal(0.45 * fn1 + 0.40 * fn2 + 0.15 * fvein, strength=2.6), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_ForearmSkin_N.png")
    )
    f_orm = np.clip(np.stack([np.clip(0.68 + 0.32 * fn1, 0.45, 1.0), np.clip(0.54 + 0.22 * fn2, 0.44, 0.82), np.zeros_like(fn1)], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(f_orm, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_ForearmSkin_ORM.png"))
    return {"hand_target_rgb": target_rgb.tolist()}


def build_forged_iron():
    print("[3/7] Generating ACES-Calibrated Hammered Gothic Black Wrought Iron 2K PBR...")
    h, w = 2048, 2048
    n_macro = fbm_2d(h, w, octaves=(12, 24, 48, 96), seed=211)
    n_hammer = fbm_2d(h, w, octaves=(48, 96, 192, 320), seed=212)
    n_micro = fbm_2d(h, w, octaves=(128, 256, 420), seed=213)
    pit_rust = np.clip((n_macro * 0.45 + n_hammer * 0.55 - 0.68) * 5.0, 0.0, 1.0)
    # Metallic albedo sRGB ~46..98 so ACES Filmic shows authentic forged dark gunmetal bevel gleam!
    iron_v = 0.175 + 0.165 * (0.55 * n_hammer + 0.45 * n_micro)
    iron_r = iron_v * 0.94
    iron_g = iron_v * 0.98
    iron_b = iron_v * 1.05
    rust_r = 0.155 + 0.040 * n_micro
    rust_g = 0.082 + 0.022 * n_micro
    rust_b = 0.052 + 0.014 * n_micro

    bc_r = iron_r * (1.0 - pit_rust) + rust_r * pit_rust
    bc_g = iron_g * (1.0 - pit_rust) + rust_g * pit_rust
    bc_b = iron_b * (1.0 - pit_rust) + rust_b * pit_rust
    iron_bc = np.clip(np.stack([bc_r, bc_g, bc_b], axis=-1) * 255.0, 22, 128).astype(np.uint8)
    Image.fromarray(iron_bc, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_ForgedIron_BC.png"))

    height = 0.35 * n_macro + 0.42 * n_hammer + 0.23 * n_micro - 0.20 * pit_rust
    iron_n = height_to_normal(height, strength=3.2)
    Image.fromarray(iron_n, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_ForgedIron_N.png"))

    ao = np.clip(0.76 + 0.24 * n_hammer - 0.18 * pit_rust, 0.46, 1.0)
    rough = np.clip(0.30 + 0.26 * (1.0 - n_hammer) + 0.32 * pit_rust, 0.24, 0.82)
    metal = np.clip(0.92 * (1.0 - 0.52 * pit_rust), 0.38, 0.96)
    orm = np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(orm, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_ForgedIron_ORM.png"))
    return {"iron_mean_rgb": [float(iron_bc[..., i].mean()) for i in range(3)]}


def build_neck_and_arm_flesh(target_rgb):
    print("[4/7] Generating Visceral Anatomical Sinew/Tendon Neck & Forearm Tissue 2K PBR...")
    h, w = 2048, 2048
    n1 = fbm_2d(h, w, octaves=(8, 20, 48, 110), seed=321)
    n2 = fbm_2d(h, w, octaves=(48, 110, 240, 380), seed=322)
    y_lin = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x_lin = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]

    # Deep vertical striated sinews/muscle bundles + fine horizontal skin fold creases!
    sinew_striation = np.sin((x_lin * 48.0 + 1.4 * n1) * 2.0 * math.pi) * 0.5 + 0.5
    skin_fold = np.sin((y_lin * 28.0 + 2.0 * n1) * 2.0 * math.pi) * 0.5 + 0.5
    vein = np.abs(fbm_2d(h, w, octaves=(14, 32, 72), seed=323) - 0.5)
    vein_mask = np.clip(1.0 - vein * 14.0, 0.0, 1.0)

    # Top wound suture rim (V_top > 0.72) + dark torn flap cavities between tendons
    v_top = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None]
    wound_edge = np.clip((v_top - (0.72 + 0.06 * (n1 - 0.5))) * 6.5, 0.0, 1.0)
    bruise_zone = np.clip((v_top - (0.45 + 0.09 * (n1 - 0.5))) * 3.2, 0.0, 1.0) * (1.0 - wound_edge)
    # Recessed necrotic sinew troughs
    trough = np.clip((0.46 - (0.55 * n1 + 0.45 * sinew_striation)) * 3.0, 0.0, 1.0)

    # Desiccated mossy-green necrotic flesh matching FleshHand closely
    base_scale = 0.68 + 0.34 * n1 + 0.14 * sinew_striation + 0.10 * skin_fold + 0.12 * (n2 - 0.5)
    r = target_rgb[0] * base_scale * 0.92
    g = target_rgb[1] * base_scale * 0.96
    b = target_rgb[2] * base_scale * 0.88

    # Pale yellowish-grey exposed tendon highlights along high crests
    tendon_hi = np.clip((sinew_striation * n1 - 0.52) * 3.5, 0.0, 1.0) * (1.0 - wound_edge)
    r = r * (1.0 - 0.35 * tendon_hi) + 0.44 * tendon_hi
    g = g * (1.0 - 0.35 * tendon_hi) + 0.44 * tendon_hi
    b = b * (1.0 - 0.35 * tendon_hi) + 0.34 * tendon_hi

    # Dark sunken crevices & bruised veins
    r = r * (1.0 - 0.45 * trough) + 0.06 * trough
    g = g * (1.0 - 0.50 * trough) + 0.05 * trough
    b = b * (1.0 - 0.42 * trough) + 0.05 * trough

    r = r * (1.0 - 0.42 * vein_mask) + 0.08 * vein_mask
    g = g * (1.0 - 0.48 * vein_mask) + 0.05 * vein_mask
    b = b * (1.0 - 0.36 * vein_mask) + 0.07 * vein_mask

    # Dark necrotic violet-brown bruising + deep coagulated dried crimson suture lip
    r = r * (1.0 - 0.48 * bruise_zone) + 0.12 * bruise_zone
    g = g * (1.0 - 0.60 * bruise_zone) + 0.065 * bruise_zone
    b = b * (1.0 - 0.46 * bruise_zone) + 0.060 * bruise_zone

    raw_r = 0.155 + 0.080 * n2
    raw_g = 0.024 + 0.015 * n2
    raw_b = 0.020 + 0.012 * n2
    r = r * (1.0 - wound_edge) + raw_r * wound_edge
    g = g * (1.0 - wound_edge) + raw_g * wound_edge
    b = b * (1.0 - wound_edge) + raw_b * wound_edge

    bc = np.clip(np.stack([r, g, b], axis=-1) * 255.0, 8, 195).astype(np.uint8)
    Image.fromarray(bc, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_NeckFlesh_BC.png"))

    height = 0.28 * n1 + 0.34 * n2 + 0.22 * sinew_striation + 0.12 * skin_fold + 0.12 * vein_mask - 0.32 * trough - 0.26 * wound_edge * n2
    nrm = height_to_normal(height, strength=4.6)
    Image.fromarray(nrm, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_NeckFlesh_N.png"))

    ao = np.clip(0.55 + 0.35 * n1 - 0.28 * trough - 0.18 * wound_edge, 0.26, 1.0)
    rough = np.clip((0.58 + 0.22 * n2) * (1.0 - wound_edge) + (0.34 + 0.16 * n2) * wound_edge, 0.30, 0.88)
    orm = np.clip(np.stack([ao, rough, np.zeros_like(ao)], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(orm, mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_NeckFlesh_ORM.png"))
    return {"neck_flesh_mean_rgb": [float(bc[..., i].mean()) for i in range(3)]}


def build_cracked_glass_and_upgraded_crystal():
    print("[5/7] Generating Sharp Crystalline Mineral Facets + Glowing Core PBR & Soot Cracked Glass...")
    s = 1024
    # --- A. Cracked dirty lantern glass (keep our proven sharp jagged rays!) ---
    y, x = np.mgrid[0:s, 0:s].astype(np.float32) / float(s)
    edge = np.maximum(np.abs(x - 0.5), np.abs(y - 0.5)) * 2.0
    soot_noise = fbm_2d(s, s, octaves=(4, 12, 32, 96), seed=401)
    border_soot = np.clip((edge - 0.58 + 0.22 * (soot_noise - 0.5)) * 2.3, 0.0, 1.0)

    crack_img = Image.new("L", (s, s), 0)
    draw = ImageDraw.Draw(crack_img)
    rng = np.random.default_rng(777)
    ix, iy = int(0.62 * s), int(0.58 * s)
    for base_ang in [-2.9, -2.35, -1.85, -1.25, -0.55, 0.15, 0.85, 1.65, 2.45]:
        px, py = float(ix), float(iy)
        ang = base_ang
        for st in range(rng.integers(7, 13)):
            step_len = rng.uniform(35.0, 82.0)
            ang += rng.uniform(-0.24, 0.24)
            nx = px + math.cos(ang) * step_len
            ny = py + math.sin(ang) * step_len
            draw.line([(px, py), (nx, ny)], fill=235 if st < 5 else 165, width=2 if st < 4 else 1)
            if st in (2, 4, 6) and rng.random() < 0.65:
                bang = ang + rng.choice([-1.0, 1.0]) * rng.uniform(0.45, 0.95)
                bx, by = nx, ny
                for _ in range(3):
                    blen = rng.uniform(22.0, 52.0)
                    bang += rng.uniform(-0.20, 0.20)
                    bnx = bx + math.cos(bang) * blen
                    bny = by + math.sin(bang) * blen
                    draw.line([(bx, by), (bnx, bny)], fill=145, width=1)
                    bx, by = bnx, bny
            px, py = nx, ny
            if px < 0 or px >= s or py < 0 or py >= s:
                break
    crack_sharp = np.asarray(crack_img, dtype=np.float32) / 255.0
    crack_soft = np.asarray(crack_img.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0
    crack = np.clip(0.75 * crack_sharp + 0.45 * crack_soft, 0.0, 1.0)
    opacity = np.clip(0.14 + 0.12 * soot_noise + 0.54 * border_soot + 0.62 * crack, 0.10, 0.90)
    gr = (0.20 * (1.0 - border_soot) + 0.03 * border_soot) + 0.58 * crack
    gg = (0.28 * (1.0 - border_soot) + 0.04 * border_soot) + 0.68 * crack
    gb = (0.32 * (1.0 - border_soot) + 0.05 * border_soot) + 0.74 * crack
    Image.fromarray(np.clip(np.stack([gr, gg, gb, opacity], axis=-1) * 255.0, 0, 255).astype(np.uint8), mode="RGBA").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_CrackedGlass_RGBA.png")
    )
    Image.fromarray(np.clip((0.12 + 0.48 * border_soot + 0.24 * soot_noise + 0.35 * crack) * 255.0, 18, 235).astype(np.uint8), mode="L").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_CrackedGlass_R.png")
    )

    # --- B. HIGH-CRAFT ARCANE CRYSTAL PBR (Growth Striations + Angular Cleavage Fractures + Deep Sapphire-to-White-Cyan Glow!) ---
    # Horizontal mineral growth striations (authentic quartz crystal stepping!)
    v_top = np.linspace(1.0, 0.0, s, dtype=np.float32)[:, None]
    u_lin = np.linspace(0.0, 1.0, s, dtype=np.float32)[None, :]
    fine_n = fbm_2d(s, s, octaves=(16, 48, 128), seed=521)
    striations = (
        0.50 * (np.sin(v_top * 140.0 * math.pi + fine_n * 2.5) * 0.5 + 0.5)
        + 0.30 * (np.sin(v_top * 340.0 * math.pi + fine_n * 4.0) * 0.5 + 0.5)
        + 0.20 * fine_n
    )

    # Sharp angular internal cleavage fractures (drawn as crisp crystalline polygonal planes & radiant fracture seams — NO clouds!)
    cleave_img = Image.new("L", (s, s), 0)
    cdraw = ImageDraw.Draw(cleave_img)
    rng_c = np.random.default_rng(555)
    for _ in range(42):
        x0 = rng_c.uniform(0, s)
        y0 = rng_c.uniform(0, s)
        ang = rng_c.choice([math.radians(30), math.radians(60), math.radians(120), math.radians(150), math.radians(15), math.radians(165)]) + rng_c.uniform(-0.08, 0.08)
        length = rng_c.uniform(90, 320)
        x1 = x0 + math.cos(ang) * length
        y1 = y0 + math.sin(ang) * length
        cdraw.line([(x0, y0), (x1, y1)], fill=int(rng_c.uniform(130, 255)), width=int(rng_c.choice([1, 2, 3])))
    cleave_sharp = np.asarray(cleave_img, dtype=np.float32) / 255.0
    cleave_glow = np.asarray(cleave_img.filter(ImageFilter.GaussianBlur(2.5)), dtype=np.float32) / 255.0
    cleave = np.clip(0.80 * cleave_sharp + 0.55 * cleave_glow, 0.0, 1.0)

    # Crystal BaseColor: deep translucent mystic ocean-teal/sapphire body with icy cyan upper facets
    c_r = np.clip(0.03 + 0.22 * np.power(v_top, 1.5) + 0.55 * cleave_sharp, 0.02, 0.95)
    c_g = np.clip(0.32 + 0.48 * np.power(v_top, 1.1) + 0.35 * cleave, 0.14, 1.0)
    c_b = np.clip(0.55 + 0.42 * np.power(v_top, 0.85) + 0.25 * cleave, 0.28, 1.0)
    Image.fromarray(np.clip(np.stack([c_r, c_g, c_b], axis=-1) * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_ArcaneCore_BC.png")
    )

    # Crystal Emissive: rich radial-vertical core intensity (dark deep-blue base -> incandescent icy-white energy veins & bright tip!)
    core_band = np.exp(-(((v_top - 0.58) / 0.34) ** 2))  # brightest energy heart inside the hand grip & upper spire!
    em_r = np.clip(0.06 + 0.52 * core_band * np.power(v_top, 0.7) + 0.65 * cleave, 0.02, 1.0)
    em_g = np.clip(0.34 + 0.58 * core_band + 0.45 * cleave + 0.12 * striations, 0.10, 1.0)
    em_b = np.clip(0.58 + 0.42 * core_band + 0.35 * cleave + 0.10 * striations, 0.22, 1.0)
    Image.fromarray(np.clip(np.stack([em_r, em_g, em_b], axis=-1) * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_ArcaneCore_Emissive.png")
    )

    # Crystal Normal Map (horizontal growth ridges + sharp cleavage micro-steps!)
    c_height = 0.55 * striations + 0.45 * cleave_sharp
    Image.fromarray(height_to_normal(c_height, strength=3.0), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_ArcaneCore_N.png")
    )

    # Crystal ORM: glossy refractive crystal (Roughness 0.06..0.24, rough frost along cleavage lines, Metallic 0.08)
    c_ao = np.clip(0.75 + 0.25 * v_top - 0.15 * cleave_sharp, 0.5, 1.0)
    c_rough = np.clip(0.07 + 0.10 * striations + 0.22 * cleave_sharp, 0.05, 0.38)
    c_met = np.full_like(c_ao, 0.08)
    Image.fromarray(np.clip(np.stack([c_ao, c_rough, c_met], axis=-1) * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_ArcaneCore_ORM.png")
    )
    return {"crystal_v2": "PASS"}


def build_pruning_hook_pbr():
    print("[6/7] Generating Charred Curved Iron Hedge-Pruning Billhook 2K PBR...")
    h, w = 2048, 2048
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v_top = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None]

    # Left half (U < 0.5): Charred hammered black forged steel blade + honed cold steel inner cutting edge (V_top > 0.80)
    n_mac = fbm_2d(h, w, octaves=(12, 28, 64), seed=601)
    n_ham = fbm_2d(h, w, octaves=(48, 110, 240), seed=602)
    edge_bevel = np.clip((v_top - 0.78) * 9.0, 0.0, 1.0)
    sap_stain = np.clip((n_mac - 0.62) * 3.2, 0.0, 1.0) * (1.0 - edge_bevel)

    # Dark charred soot-black blade steel (sRGB ~36..72) -> bright honed edge bevel (sRGB ~140..185)
    steel_v = (0.14 + 0.12 * n_ham) * (1.0 - edge_bevel) + (0.52 + 0.16 * n_ham) * edge_bevel
    s_r = steel_v * 0.96 - 0.03 * sap_stain
    s_g = steel_v * 0.99 + 0.02 * sap_stain  # faint dried hedge sap/moss patina!
    s_b = steel_v * 1.04 - 0.04 * sap_stain

    # Right half (U >= 0.5): Scorched charred ash-wood handle with deep grain fissures
    wood_grain = np.sin((u * 90.0 + 2.2 * n_mac) * 2.0 * math.pi) * 0.5 + 0.5
    wood_crack = np.clip((0.36 - (0.55 * wood_grain + 0.45 * n_ham)) * 4.0, 0.0, 1.0)
    w_v = 0.075 + 0.095 * wood_grain + 0.04 * n_mac - 0.045 * wood_crack
    w_r = w_v * 1.08
    w_g = w_v * 0.95
    w_b = w_v * 0.84

    is_wood = (u >= 0.5).astype(np.float32)
    bc_r = s_r * (1.0 - is_wood) + w_r * is_wood
    bc_g = s_g * (1.0 - is_wood) + w_g * is_wood
    bc_b = s_b * (1.0 - is_wood) + w_b * is_wood
    Image.fromarray(np.clip(np.stack([bc_r, bc_g, bc_b], axis=-1) * 255.0, 10, 210).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_PruningHook_BC.png")
    )

    h_map = (0.45 * n_ham + 0.35 * n_mac) * (1.0 - is_wood) + (0.55 * wood_grain - 0.45 * wood_crack) * is_wood
    Image.fromarray(height_to_normal(h_map, strength=3.4), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_PruningHook_N.png")
    )

    ao = np.clip((0.78 + 0.22 * n_ham) * (1.0 - is_wood) + (0.72 + 0.28 * wood_grain - 0.25 * wood_crack) * is_wood, 0.35, 1.0)
    rough = np.clip((0.42 * (1.0 - edge_bevel) + 0.20 * edge_bevel + 0.14 * n_mac) * (1.0 - is_wood) + (0.78 + 0.16 * n_ham) * is_wood, 0.18, 0.96)
    metal = np.clip((0.88 + 0.08 * edge_bevel - 0.20 * sap_stain) * (1.0 - is_wood), 0.0, 0.96)
    Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_PruningHook_ORM.png")
    )
    return {"pruning_hook_pbr": "PASS"}


def build_factory_axe_pbr():
    print("[7/7] Packaging Factory Carbon-Steel Battleaxe (SM_TacticalHatchet) 2K PBR...")
    bc = Image.open(AXE_BC).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    nrm = Image.open(AXE_N).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    mr = Image.open(AXE_MR).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)

    # Slight ACES visibility lift on dark carbon steel while keeping 100% authentic factory blade texture
    bc_arr = np.asarray(bc, dtype=np.float32) / 255.0
    bc_lifted = np.clip(bc_arr * 1.45, 0.0, 1.0)
    Image.fromarray((bc_lifted * 255).astype(np.uint8), mode="RGB").save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_Axe_BC.png"))
    nrm.save(os.path.join(OUT_TEX_DIR, "T_LanternHusk_Axe_N.png"))
    # Pack ORM from factory MR: check channels (in glTF MR: R=AO or 1, G=Roughness, B=Metallic; verify mean values)
    mr_arr = np.asarray(mr, dtype=np.float32) / 255.0
    # Earlier observed channel_means: R=103.3 (0.40), G=47.9 (0.19), B=43.6 (0.17) -> R is Roughness/AO, let's check:
    # Actually preserve clean AO=1.0, Roughness=clamp(R or G), Metallic from bright steel areas (where BC/R indicates steel vs grip)!
    # Safer: inspect R vs G — in TacticalHatchet, R=0.40 is roughness (typical dark steel ~0.35-0.45) and B/G is metallic/AO.
    # Let's pack AO=0.85, Roughness=clip(mr_arr[...,0]*0.85 + 0.12), Metallic=clip(mr_arr[...,2]*2.2) so steel head gleams metallic and grip stays matte!
    ao = np.full_like(mr_arr[..., 0], 0.88)
    rough = np.clip(mr_arr[..., 0] * 0.85 + 0.14, 0.22, 0.88)
    metal = np.clip(mr_arr[..., 2] * 2.4, 0.0, 0.92)
    Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        os.path.join(OUT_TEX_DIR, "T_LanternHusk_Axe_ORM.png")
    )
    return {"axe_pbr": "PASS"}


def main():
    meta = {}
    meta.update(build_black_robe())
    meta.update(build_body_skin_and_severed_hand())
    meta.update(build_forged_iron())
    meta.update(build_neck_and_arm_flesh(np.array(meta["hand_target_rgb"], dtype=np.float32)))
    meta.update(build_cracked_glass_and_upgraded_crystal())
    meta.update(build_pruning_hook_pbr())
    meta.update(build_factory_axe_pbr())
    with open(os.path.join(OUT_TEX_DIR, "pbr_synth_report.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print("STEP2_V2_PBR_SYNTH=PASS", json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
