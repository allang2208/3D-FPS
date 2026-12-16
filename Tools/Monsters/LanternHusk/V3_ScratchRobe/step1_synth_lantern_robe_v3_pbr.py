"""
Step 1 (V3.0): Synthesize AAA 2K Gothic Tattered Robe Wool/Linen Atlas,
1K Weathered Leather & Braided Hemp Cord PBR Set, and Seamless BodySkin V3
(inpainting over legacy Witch dark underwear strips while keeping hands/feet/neck exact).

Outputs (F drive per WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V3_ScratchRobe/Textures/
    - T_LanternHusk_GothicWoolV3_BC.png  (2048x2048, Left=Outer patched gothic wool, Right=Inner dark twill lining)
    - T_LanternHusk_GothicWoolV3_N.png   (2048x2048, UE5 DirectX tangent normal, -Y green)
    - T_LanternHusk_GothicWoolV3_ORM.png (2048x2048, R=AO, G=Roughness, B=Metallic)
    - T_LanternHusk_RobeLeatherV3_BC.png  (1024x1024, Top=Cracked aged dark leather+stitch, Bottom=Braided hemp rope)
    - T_LanternHusk_RobeLeatherV3_N.png   (1024x1024)
    - T_LanternHusk_RobeLeatherV3_ORM.png (1024x1024)
    - T_LanternHusk_BodySkinV3_BC.png     (2048x2048, seamless decayed grey-green skin without legacy dark straps)
"""

from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

SRC_V1_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V1_WitchRobeBase\Textures")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V3_ScratchRobe\Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def value_noise_2d(h, w, gh, gw, seed):
    rng = np.random.default_rng(seed)
    grid = rng.random((gh, gw), dtype=np.float32)
    # Periodic bilinear/bicubic upsampling via PIL for smooth seamless-friendly octaves
    g_pad = np.pad(grid, ((1, 2), (1, 2)), mode="wrap")
    img = Image.fromarray((g_pad * 65535.0).astype(np.uint16), mode="I;16")
    # Crop exact periodic span
    up = img.resize((int(round(w * (gw + 3) / gw)), int(round(h * (gh + 3) / gh))), Image.Resampling.BICUBIC)
    arr = np.asarray(up, dtype=np.float32) / 65535.0
    x0 = int(round(w / gw))
    y0 = int(round(h / gh))
    out = arr[y0 : y0 + h, x0 : x0 + w]
    if out.shape != (h, w):
        out = np.asarray(Image.fromarray(out).resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    return np.clip(out, 0.0, 1.0)


def fbm(h, w, octaves, seed_base):
    acc = np.zeros((h, w), dtype=np.float32)
    amp_sum = 0.0
    for idx, (gh, gw, amp) in enumerate(octaves):
        acc += value_noise_2d(h, w, gh, gw, seed_base + idx * 97) * amp
        amp_sum += amp
    return acc / max(1e-6, amp_sum)


def height_to_normal_dx(height, strength=4.0):
    """Convert scalar heightfield [0..1] to UE5 DirectX tangent normal map (R=+X, G=-Y, B=+Z)."""
    hx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    hy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    nx = -hx * strength
    ny = hy * strength  # DirectX green-down convention for UE5
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        (nx * inv_len) * 0.5 + 0.5,
        (ny * inv_len) * 0.5 + 0.5,
        (nz * inv_len) * 0.5 + 0.5,
    ], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def build_gothic_wool_v3():
    """
    2048x2048 dual-half atlas:
      Left half  [0..1024]:  Outer heavy hand-woven dark charcoal gothic wool/burlap with:
        - tactile warp/weft basketweave & irregular slub yarns
        - weathered patchwork fabric panels with thick hand-sewn cross-stitches
        - organic dark fold staining, mildew/moss specks, ash-gray frayed edge distressing near bottom V->1
        - damp peat-mud grime gradient in bottom 30%
      Right half [1024..2048]: Inner dark shadow-dyed coarse twill lining (darker, quieter matte)
    """
    H, W = 2048, 2048
    half = W // 2
    y_norm = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    x_half = np.linspace(0.0, 1.0, half, dtype=np.float32)[None, :]

    # ---- OUTER HALF (Left 1024x2048) ----
    n_macro = fbm(H, half, [(6, 4, 0.45), (14, 8, 0.30), (32, 18, 0.16), (64, 36, 0.09)], seed_base=1101)
    n_med = fbm(H, half, [(24, 14, 0.40), (56, 32, 0.35), (128, 64, 0.25)], seed_base=1203)
    n_fine = fbm(H, half, [(128, 64, 0.50), (256, 128, 0.35), (512, 256, 0.15)], seed_base=1307)

    # Coarse gothic hand-loomed basketweave with subtle organic yarn slub distortion
    yy, xx = np.mgrid[0:H, 0:half].astype(np.float32)
    slub_x = value_noise_2d(H, half, 12, 128, 1401)
    slub_y = value_noise_2d(H, half, 128, 12, 1409)
    warp_phase = (xx + (n_med - 0.5) * 4.0) * (2.0 * np.pi / 7.0)
    weft_phase = (yy + (n_med - 0.5) * 4.0) * (2.0 * np.pi / 7.5)
    warp_str = (0.5 + 0.5 * np.sin(warp_phase)) * (0.72 + 0.56 * slub_x)
    weft_str = (0.5 + 0.5 * np.sin(weft_phase)) * (0.72 + 0.56 * slub_y)
    # Over-under plain/basket weave alternation
    cell_x = np.floor((xx + (n_med - 0.5) * 4.0) / 7.0).astype(np.int32)
    cell_y = np.floor((yy + (n_med - 0.5) * 4.0) / 7.5).astype(np.int32)
    checker = ((cell_x + cell_y) & 1).astype(np.float32)
    weave_h = checker * warp_str + (1.0 - checker) * weft_str
    # Subtle vertical cloth-grain micro-striations
    vert_grain = value_noise_2d(H, half, 18, 256, 1511)

    # Irregular organic hand-mended patches (tilted/asymmetric polygons, subtler integrated tone, weathered stitching!)
    patch_tone = np.zeros((H, half), dtype=np.float32)
    stitch_mask = np.zeros((H, half), dtype=np.float32)
    seam_groove = np.zeros((H, half), dtype=np.float32)

    patches = [
        (0.12, 0.39, 0.34, 0.56, +0.016, +0.07),
        (0.58, 0.87, 0.48, 0.72, -0.014, -0.06),
        (0.24, 0.50, 0.68, 0.85, +0.014, +0.05),
    ]
    for u0, u1, v0, v1, delta_v, skew in patches:
        uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        uu_rot = x_half + skew * (y_norm - vc) + (n_macro - 0.5) * 0.042
        vv_rot = y_norm - skew * (x_half - uc) + (n_med - 0.5) * 0.024
        du_l = uu_rot - u0
        du_r = u1 - uu_rot
        dv_t = vv_rot - v0
        dv_b = v1 - vv_rot
        sd_in = np.minimum(np.minimum(du_l, du_r), np.minimum(dv_t, dv_b))
        inside = np.clip(sd_in * 150.0, 0.0, 1.0)
        patch_tone += inside * delta_v

        border_dist = np.abs(sd_in)
        groove = np.exp(-((border_dist / 0.0032) ** 2))
        seam_groove = np.maximum(seam_groove, groove)

        near_lr = (np.abs(du_l) < 0.009) | (np.abs(du_r) < 0.009)
        in_v_span = (vv_rot >= v0 - 0.004) & (vv_rot <= v1 + 0.004)
        st_v = np.exp(-((((vv_rot * 118.0) % 1.0) - 0.5) / 0.14) ** 2)
        st_lr = np.where(near_lr & in_v_span, st_v * np.exp(-((border_dist / 0.0060) ** 2)), 0.0)

        near_tb = (np.abs(dv_t) < 0.0065) | (np.abs(dv_b) < 0.0065)
        in_u_span = (uu_rot >= u0 - 0.004) & (uu_rot <= u1 + 0.004)
        st_u = np.exp(-((((uu_rot * 58.0) % 1.0) - 0.5) / 0.14) ** 2)
        st_tb = np.where(near_tb & in_u_span, st_u * np.exp(-((border_dist / 0.0045) ** 2)), 0.0)
        # Weather/wear breakups so stitches aren't mechanically uniform
        wear_st = np.clip(0.55 + 0.85 * n_med, 0.25, 1.0)
        stitch_mask = np.maximum(stitch_mask, np.maximum(st_lr, st_tb) * wear_st)

    # Subtle gothic reinforced border stitching along split edges
    edge_band = np.exp(-(((x_half - 0.026) / 0.004) ** 2)) + np.exp(-(((x_half - 0.974) / 0.004) ** 2))
    edge_stitch = edge_band * np.exp(-((((y_norm * 140.0) % 1.0) - 0.5) / 0.16) ** 2) * 0.65
    stitch_mask = np.maximum(stitch_mask, np.clip(edge_stitch, 0.0, 1.0))

    # Rich Bloodborne-style dark charcoal/soot distress blotches & damp mildew weathering
    soot_blotch = np.clip((n_macro - 0.52) * 2.4, 0.0, 1.0) * (0.4 + 0.6 * n_med)
    mud_grad = np.clip((y_norm - (0.62 + (n_macro - 0.5) * 0.18)) / 0.30, 0.0, 1.0)
    mud_mask = np.clip(mud_grad * (0.58 + 0.72 * n_med), 0.0, 1.0)
    moss_mask = np.clip((n_med - 0.62) * 4.0, 0.0, 1.0) * np.clip((y_norm - 0.48) / 0.35, 0.0, 1.0) * (0.5 + 0.5 * n_fine)
    fray_zone = np.clip((y_norm - (0.85 + (n_macro - 0.5) * 0.07)) / 0.13, 0.0, 1.0)
    fray_strands = fray_zone * np.clip((vert_grain - 0.36) * 2.3, 0.0, 1.0)

    # Outer BaseColor: UE5 ACES Filmic calibrated dark weathered gothic charcoal wool
    # (sRGB 0.16..0.28 -> linear 0.022..0.064 so weave, stitches & folds read crisp instead of crushed black!)
    base_r = 0.155 + 0.068 * n_macro + 0.042 * weave_h + 0.026 * vert_grain + patch_tone * 1.4 - 0.032 * soot_blotch
    base_g = 0.162 + 0.070 * n_macro + 0.044 * weave_h + 0.026 * vert_grain + patch_tone * 1.4 - 0.032 * soot_blotch
    base_b = 0.172 + 0.074 * n_macro + 0.046 * weave_h + 0.028 * vert_grain + patch_tone * 1.3 - 0.030 * soot_blotch

    mud_col = np.array([0.115, 0.102, 0.078], dtype=np.float32)
    moss_col = np.array([0.155, 0.195, 0.115], dtype=np.float32)
    fray_col = np.array([0.385, 0.368, 0.328], dtype=np.float32)
    stitch_col = np.array([0.395, 0.362, 0.305], dtype=np.float32)

    out_rgb = np.stack([base_r, base_g, base_b], axis=-1)
    out_rgb *= (1.0 - 0.40 * seam_groove[..., None])
    out_rgb = out_rgb * (1.0 - 0.65 * mud_mask[..., None]) + mud_col * (0.65 * mud_mask[..., None])
    out_rgb = out_rgb * (1.0 - 0.46 * moss_mask[..., None]) + moss_col * (0.46 * moss_mask[..., None])
    out_rgb = out_rgb * (1.0 - 0.48 * fray_strands[..., None]) + fray_col * (0.48 * fray_strands[..., None])
    out_rgb = out_rgb * (1.0 - 0.66 * stitch_mask[..., None]) + stitch_col * (0.66 * stitch_mask[..., None])

    # Outer Heightfield for crisp UE5 Tangent Normal
    out_height = (
        0.38 * weave_h
        + 0.24 * n_macro
        + 0.16 * n_med
        + 0.10 * vert_grain
        - 0.28 * seam_groove
        + 0.34 * stitch_mask
        + 0.14 * fray_strands
        - 0.08 * mud_mask * n_fine
    )
    out_ao = np.clip(0.84 + 0.16 * weave_h - 0.30 * seam_groove - 0.12 * mud_mask + 0.08 * stitch_mask, 0.25, 1.0)
    out_rough = np.clip(0.87 + 0.07 * (1.0 - weave_h) - 0.16 * mud_mask + 0.05 * fray_strands - 0.06 * stitch_mask, 0.62, 0.98)
    out_metal = np.zeros((H, half), dtype=np.float32)

    # ---- INNER LINING HALF (Right 1024x2048) ----
    in_macro = fbm(H, half, [(8, 4, 0.50), (20, 12, 0.32), (48, 28, 0.18)], seed_base=2101)
    twill = 0.5 + 0.5 * np.sin((xx * 0.9 + yy * 0.6) * (2.0 * np.pi / 6.0))
    in_r = 0.072 + 0.028 * in_macro + 0.014 * twill
    in_g = 0.075 + 0.029 * in_macro + 0.014 * twill
    in_b = 0.082 + 0.031 * in_macro + 0.015 * twill
    in_rgb = np.stack([in_r, in_g, in_b], axis=-1)
    in_height = 0.28 * twill + 0.30 * in_macro + 0.12 * n_fine
    in_ao = np.clip(0.74 + 0.16 * twill - 0.10 * (1.0 - in_macro), 0.35, 0.95)
    in_rough = np.clip(0.91 + 0.05 * (1.0 - twill), 0.82, 0.98)
    in_metal = np.zeros((H, half), dtype=np.float32)

    # Combine Left + Right halves
    full_rgb = np.concatenate([out_rgb, in_rgb], axis=1)
    full_height = np.concatenate([out_height, in_height], axis=1)
    full_ao = np.concatenate([out_ao, in_ao], axis=1)
    full_rough = np.concatenate([out_rough, in_rough], axis=1)
    full_metal = np.concatenate([out_metal, in_metal], axis=1)

    bc_img = Image.fromarray(np.clip(full_rgb * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB")
    n_img = Image.fromarray(height_to_normal_dx(full_height, strength=5.2), mode="RGB")
    orm_img = Image.fromarray(
        np.clip(np.stack([full_ao, full_rough, full_metal], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8),
        mode="RGB",
    )

    bc_img.save(OUT_DIR / "T_LanternHusk_GothicWoolV3_BC.png")
    n_img = Image.fromarray(height_to_normal_dx(full_height, strength=6.8), mode="RGB")
    n_img.save(OUT_DIR / "T_LanternHusk_GothicWoolV3_N.png")
    orm_img.save(OUT_DIR / "T_LanternHusk_GothicWoolV3_ORM.png")

    # 512x512 100% periodic seamless tileable organic hand-loomed coarse wool/burlap micro-weave normal
    # (Periodic domain-warped slubby homespun yarns + soft wool nap — ZERO mechanical checkerboard grid!)
    S = 512
    yy_d, xx_d = np.mgrid[0:S, 0:S].astype(np.float32)
    warp_dx = (fbm(S, S, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], seed_base=6011) - 0.5) * 6.5
    warp_dy = (fbm(S, S, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], seed_base=6023) - 0.5) * 6.5
    sl_x = value_noise_2d(S, S, 6, 48, 6101)
    sl_y = value_noise_2d(S, S, 48, 6, 6109)
    n_fib = fbm(S, S, [(12, 12, 0.32), (32, 32, 0.36), (96, 96, 0.22), (192, 192, 0.10)], seed_base=6203)
    n_slub = fbm(S, S, [(16, 4, 0.55), (4, 16, 0.45)], seed_base=6257)
    # 28 organic undulating threads per tile (strictly periodic across 512px!)
    xu = xx_d + warp_dx
    yu = yy_d + warp_dy
    ph_x = xu * (2.0 * np.pi * 28.0 / float(S))
    ph_y = yu * (2.0 * np.pi * 28.0 / float(S))
    wx = (0.5 + 0.5 * np.sin(ph_x)) * (0.48 + 0.88 * sl_x)
    wy = (0.5 + 0.5 * np.sin(ph_y)) * (0.48 + 0.88 * sl_y)
    # Soft 2x1 rustic twill over-under modulation (not harsh binary checkerboard!)
    twill_m = 0.5 + 0.5 * np.sin((xu + yu * 0.5) * (2.0 * np.pi * 14.0 / float(S)))
    micro_h = (twill_m * wx + (1.0 - twill_m) * wy) * 0.62 + 0.44 * n_fib + 0.24 * n_slub
    Image.fromarray(height_to_normal_dx(micro_h, strength=4.6), mode="RGB").save(OUT_DIR / "T_LanternHusk_WoolMicroWeave_N.png")
    print("[OK] GothicWoolV3 2048x2048 BC/N/ORM + seamless organic 512x512 WoolMicroWeave_N saved.", flush=True)


def build_leather_and_hemp_v3():
    """
    1024x1024 split material atlas for belt & braided twine cords:
      Top half    (V in [0.0..0.5], image rows 0..512):    Aged dark cracked charcoal-brown leather + embossed border & saddle stitch
      Bottom half (V in [0.5..1.0], image rows 512..1024): Coarse twisted braided hemp twine rope
    """
    H, W = 1024, 1024
    half = H // 2
    yy, xx = np.mgrid[0:half, 0:W].astype(np.float32)
    v_loc = yy / float(half - 1)
    u_loc = xx / float(W - 1)

    # --- TOP HALF: Weathered Cracked Dark Belt Leather ---
    n_grain = fbm(half, W, [(16, 32, 0.35), (48, 96, 0.35), (128, 256, 0.30)], seed_base=3101)
    n_crack = fbm(half, W, [(8, 16, 0.50), (24, 48, 0.35), (64, 128, 0.15)], seed_base=3203)
    cracks = np.exp(-((np.abs(n_crack - 0.5) / 0.045) ** 2))
    # Border groove + saddle stitches along belt top/bottom edges (v_loc ~ 0.12 and 0.88)
    edge_groove = np.exp(-(((v_loc - 0.10) / 0.018) ** 2)) + np.exp(-(((v_loc - 0.90) / 0.018) ** 2))
    stitch_band = np.exp(-(((v_loc - 0.15) / 0.012) ** 2)) + np.exp(-(((v_loc - 0.85) / 0.012) ** 2))
    stitch_dash = np.clip(np.sin(u_loc * np.pi * 64.0), 0.0, 1.0) ** 2
    l_stitch = stitch_band * stitch_dash

    # Edge wear highlights along belt border
    edge_wear = np.clip((np.abs(v_loc - 0.5) - 0.38) / 0.12, 0.0, 1.0) * (0.4 + 0.6 * n_grain)

    lr = 0.145 + 0.055 * n_grain + 0.055 * edge_wear - 0.045 * cracks - 0.038 * edge_groove
    lg = 0.112 + 0.042 * n_grain + 0.045 * edge_wear - 0.036 * cracks - 0.030 * edge_groove
    lb = 0.092 + 0.034 * n_grain + 0.035 * edge_wear - 0.028 * cracks - 0.024 * edge_groove
    l_rgb = np.stack([lr, lg, lb], axis=-1)
    l_rgb = l_rgb * (1.0 - 0.72 * l_stitch[..., None]) + np.array([0.42, 0.36, 0.28], dtype=np.float32) * (0.72 * l_stitch[..., None])

    l_h = 0.35 * n_grain - 0.26 * cracks - 0.28 * edge_groove + 0.30 * l_stitch
    l_ao = np.clip(0.86 - 0.25 * cracks - 0.26 * edge_groove + 0.08 * l_stitch, 0.30, 1.0)
    l_rough = np.clip(0.56 + 0.18 * (1.0 - n_grain) + 0.15 * cracks - 0.14 * edge_wear, 0.38, 0.88)
    l_metal = np.zeros((half, W), dtype=np.float32)

    # --- BOTTOM HALF: Aged Soot-Stained Twisted Braided Hemp Twine Rope (authentic dark-fantasy weathered twine, NOT bright pasta!) ---
    twist = np.sin((u_loc * 34.0 + v_loc * 3.0) * 2.0 * np.pi)
    strand = np.clip(0.5 + 0.5 * twist, 0.0, 1.0) ** 0.72
    fiber = fbm(half, W, [(32, 128, 0.45), (64, 256, 0.35), (128, 512, 0.20)], seed_base=4109)
    grime = fbm(half, W, [(8, 24, 0.55), (20, 64, 0.45)], seed_base=4211)
    hr = (0.175 + 0.085 * strand + 0.055 * fiber) * (0.72 + 0.42 * grime)
    hg = (0.152 + 0.072 * strand + 0.048 * fiber) * (0.72 + 0.42 * grime)
    hb = (0.118 + 0.056 * strand + 0.038 * fiber) * (0.72 + 0.42 * grime)
    h_rgb = np.stack([hr, hg, hb], axis=-1)
    h_h = 0.68 * strand + 0.28 * fiber
    h_ao = np.clip(0.50 + 0.48 * strand, 0.28, 1.0)
    h_rough = np.clip(0.90 + 0.08 * (1.0 - strand), 0.84, 0.98)
    h_metal = np.zeros((half, W), dtype=np.float32)

    # Note: In Blender/UE UV, V=0 is image bottom, V=1 is image top!
    # So Top image rows [0..512] = V in [0.5..1.0] (Leather); Bottom image rows [512..1024] = V in [0.0..0.5] (Hemp Rope)!
    full_rgb = np.concatenate([l_rgb, h_rgb], axis=0)
    full_h = np.concatenate([l_h, h_h], axis=0)
    full_ao = np.concatenate([l_ao, h_ao], axis=0)
    full_rough = np.concatenate([l_rough, h_rough], axis=0)
    full_metal = np.concatenate([l_metal, h_metal], axis=0)

    Image.fromarray(np.clip(full_rgb * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_LanternHusk_RobeLeatherV3_BC.png")
    Image.fromarray(height_to_normal_dx(full_h, strength=4.8), mode="RGB").save(OUT_DIR / "T_LanternHusk_RobeLeatherV3_N.png")
    Image.fromarray(
        np.clip(np.stack([full_ao, full_rough, full_metal], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8),
        mode="RGB",
    ).save(OUT_DIR / "T_LanternHusk_RobeLeatherV3_ORM.png")
    print("[OK] RobeLeatherV3 1024x1024 BC/N/ORM saved.", flush=True)


def build_seamless_body_skin_v3():
    """
    Create T_LanternHusk_BodySkinV3_BC.png directly from V1 T_LanternHusk_BodySkin_BC.png:
      - Keeps ALL hands, feet, calves, thighs, arms, and neck pixels 100% untouched!
      - Replaces the legacy dark painted Witch underwear/bra strips with seamless decayed grey-green
        cadaver construct flesh (matched exactly to local pale-olive skin tone + subtle necrotic mottling),
        so our continuous welded V3 torso/hip/pelvis/thighs have ZERO dark horizontal band artifact!
    """
    src_path = SRC_V1_TEX / "T_LanternHusk_BodySkin_BC.png"
    img = Image.open(src_path).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    H, W, _ = arr.shape

    # Sample reference clean decayed pale-olive skin from clean thigh area (y=0.52..0.60, x=0.22..0.34)
    ref_patch = arr[int(H * 0.48):int(H * 0.58), int(W * 0.22):int(W * 0.34), :]
    skin_mean = ref_patch.mean(axis=(0, 1))  # approx [0.56, 0.57, 0.44]
    skin_std = ref_patch.std(axis=(0, 1))

    # Build procedural matching cadaver skin texture (veins + mottled pallor)
    n1 = fbm(H, W, [(10, 10, 0.45), (28, 28, 0.32), (72, 72, 0.23)], seed_base=5101)
    n2 = fbm(H, W, [(32, 32, 0.50), (96, 96, 0.35), (256, 256, 0.15)], seed_base=5209)
    vein = np.exp(-((np.abs(n2 - 0.5) / 0.032) ** 2)) * np.clip(n1 * 1.4 - 0.3, 0.0, 1.0)
    synth_skin = np.zeros_like(arr)
    for c in range(3):
        synth_skin[:, :, c] = skin_mean[c] + (n1 - 0.5) * 2.2 * skin_std[c] + (n2 - 0.5) * 0.8 * skin_std[c]
    # Subtle dark greenish-purple necrotic veins
    vein_col = np.array([0.24, 0.27, 0.20], dtype=np.float32)
    synth_skin = synth_skin * (1.0 - 0.32 * vein[..., None]) + vein_col * (0.32 * vein[..., None])

    # Identify the legacy painted dark underwear/bra bands ONLY in the torso/hip central region
    # (never touching hands at x<0.14 / x>0.86 or feet at y>0.82!)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    yn = yy / float(H)
    xn = xx / float(W)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    # Legacy dark straps live in:
    #   1) Front bra band: yn in [0.15..0.24], xn in [0.33..0.68]
    #   2) Front underwear band: yn in [0.31..0.51], xn in [0.13..0.85]
    #   3) Back bra band: yn in [0.67..0.74], xn in [0.37..0.61]
    #   4) Back underwear triangle: yn in [0.80..0.99], xn in [0.36..0.64]
    in_strap_zones = (
        ((yn >= 0.145) & (yn <= 0.245) & (xn >= 0.32) & (xn <= 0.69))
        | ((yn >= 0.310) & (yn <= 0.515) & (xn >= 0.125) & (xn <= 0.855))
        | ((yn >= 0.665) & (yn <= 0.745) & (xn >= 0.365) & (xn <= 0.625))
        | ((yn >= 0.795) & (yn <= 0.995) & (xn >= 0.355) & (xn <= 0.650))
    )
    # Dark flat paint pixels have lum < 0.34 (catches faint border halo too)
    strap_mask = np.where(in_strap_zones & (lum < 0.34), 1.0, 0.0).astype(np.float32)
    m_img = Image.fromarray((strap_mask * 255.0).astype(np.uint8), mode="L")
    m_img = m_img.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(radius=14.0))
    blend = np.clip(np.asarray(m_img, dtype=np.float32) / 255.0, 0.0, 1.0)

    out = arr * (1.0 - blend[..., None]) + synth_skin * blend[..., None]
    out_img = Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB")
    out_img.save(OUT_DIR / "T_LanternHusk_BodySkinV3_BC.png")
    print(f"[OK] BodySkinV3_BC saved (replaced {blend.mean()*100:.2f}% dark-strap area, skin_mean={np.round(skin_mean,3)}).", flush=True)


if __name__ == "__main__":
    build_gothic_wool_v3()
    build_leather_and_hemp_v3()
    build_seamless_body_skin_v3()
