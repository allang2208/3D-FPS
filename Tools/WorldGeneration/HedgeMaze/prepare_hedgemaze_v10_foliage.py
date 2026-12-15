"""V10 Secondary Development of Quixel Megascans European Castle English Ivy (English_Ivy_xfcnebhqx):
Replaces variegated cream-patched plastic rkEit with deep, matte-velvety dark-emerald Hedera Helix 2K maps:
  - T_HM_V10_HangingIvy_BO.png  : 2K RGBA (RGB = deep weathered gothic forest-emerald albedo + rich vein readability,
                                           A   = crisp morphological-cleaned Opacity mask)
  - T_HM_V10_HangingIvy_N.png   : 2K DirectX tangent-space Normal (+X, -Y, +Z) with enhanced botanical leaf vein relief
  - T_HM_V10_HangingIvy_ORT.png : 2K Masks (R = AO, G = matte non-plastic Roughness [0.62..0.90], B = warm-emerald Translucency)
Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V10_DenseVineAndCampWood/Textures/.
"""
from __future__ import annotations

import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

SRC_IVY = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/Fab/plant_english_ivy/extracted")
OUT_TEX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V10_DenseVineAndCampWood/Textures")
OUT_TEX.mkdir(parents=True, exist_ok=True)


def load_rgb(name: str) -> np.ndarray:
    with Image.open(SRC_IVY / name) as im:
        arr = np.array(im.convert("RGB"), dtype=np.uint8)
    return cv2.resize(arr, (2048, 2048), interpolation=cv2.INTER_AREA)


def load_gray(name: str) -> np.ndarray:
    with Image.open(SRC_IVY / name) as im:
        arr = np.array(im.convert("RGB"), dtype=np.uint8)
    # Quixel Mid_2K single-channel JPGs (Opacity/AO/Roughness/Translucency) store data in R channel!
    ch = arr[:, :, 0]
    return cv2.resize(ch, (2048, 2048), interpolation=cv2.INTER_AREA)


def main():
    bc_u8 = load_rgb("English_Ivy_xfcnebhqx_Mid_2K_BaseColor.jpg")
    op_u8 = load_gray("English_Ivy_xfcnebhqx_Mid_2K_Opacity.jpg")
    n_u8  = load_rgb("English_Ivy_xfcnebhqx_Mid_2K_Normal.jpg")
    ao_u8 = load_gray("English_Ivy_xfcnebhqx_Mid_2K_AO.jpg")
    rg_u8 = load_gray("English_Ivy_xfcnebhqx_Mid_2K_Roughness.jpg")
    tr_u8 = load_gray("English_Ivy_xfcnebhqx_Mid_2K_Translucency.jpg")

    # 1) Secondary dark Gothic botanical Albedo calibration:
    #    xfcnebhqx raw leaves are very dark (sRGB ~15..35) with pale botanical veins.
    #    Lift leaf midtones gently in linear space so veins & lobed silhouettes read richly under dark moonlight/1P torch
    #    WITHOUT ever turning bright plastic lime-green!
    srgb = bc_u8.astype(np.float32) / 255.0
    lin = np.power(np.clip(srgb, 1e-4, 1.0), 2.2)
    # Mild organic lift + cool deep English forest-emerald balance (matches V7.5 boxwood walls!)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    # Keep woody stem strips on left side dark charcoal-brown, deepen/enrich green leaves
    is_green = np.clip((lin[:, :, 1] - np.maximum(lin[:, :, 0], lin[:, :, 2])) / np.maximum(luma, 0.008), 0.0, 1.0)
    # Gentle S-lift in linear space (brings very dark raw xfcnebhqx leaves into readable deep Gothic forest-emerald sRGB ~[25,45,22]!)
    lifted = np.power(np.clip(lin * 3.9, 0.0, 1.0), 0.84)
    # Natural forest-olive balance on green leaves (rich deep botanical emerald, zero neon, zero grey dust!)
    leaf_tint = np.array([0.80, 1.12, 0.74], dtype=np.float32)[None, None, :]
    stem_tint = np.array([0.58, 0.56, 0.50], dtype=np.float32)[None, None, :]
    mix_tint = leaf_tint * is_green[:, :, None] + stem_tint * (1.0 - is_green[:, :, None])
    lin_cal = np.clip(lifted * mix_tint, 0.0, 0.34)
    bc_cal = np.clip(np.round(np.power(lin_cal, 1.0 / 2.2) * 255.0), 0, 255).astype(np.uint8)

    # Clean opacity mask (preserve crisp leaf tips without dark edge bleed)
    op_f = op_u8.astype(np.float32) / 255.0
    op_clean = np.clip((op_f - 0.12) / 0.76, 0.0, 1.0)
    op_out = np.clip(np.round(op_clean * 255.0), 0, 255).astype(np.uint8)

    bo = np.dstack([bc_cal, op_out])
    Image.fromarray(bo, mode="RGBA").save(OUT_TEX / "T_HM_V10_HangingIvy_BO.png")

    # 2) DirectX Normal (+X, -Y, +Z) with boosted botanical vein micro-relief (1.28x XY)
    nx = (n_u8[:, :, 0].astype(np.float32) / 255.0) * 2.0 - 1.0
    ny = -((n_u8[:, :, 1].astype(np.float32) / 255.0) * 2.0 - 1.0)  # OpenGL -> UE5 DirectX
    nz = np.maximum(0.22, (n_u8[:, :, 2].astype(np.float32) / 255.0) * 2.0 - 1.0)
    nx *= 1.28
    ny *= 1.28
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    n_out = np.stack([(nx / nl * 0.5 + 0.5), (ny / nl * 0.5 + 0.5), (nz / nl * 0.5 + 0.5)], axis=-1)
    Image.fromarray(np.clip(np.round(n_out * 255.0), 0, 255).astype(np.uint8)).save(OUT_TEX / "T_HM_V10_HangingIvy_N.png")

    # 3) ORT Masks: R = AO, G = Matte non-plastic Roughness [0.62..0.90], B = Botanical Subsurface Translucency
    ao_f = np.clip(ao_u8.astype(np.float32) / 255.0, 0.25, 1.0)
    rg_raw = rg_u8.astype(np.float32) / 255.0
    # Push raw glossy leaf roughness up into velvety organic matte [0.62..0.90] -> ZERO plastic glare!
    rg_mat = np.clip(0.62 + 0.28 * rg_raw, 0.62, 0.90)
    tr_f = np.clip((tr_u8.astype(np.float32) / 255.0) * 0.85, 0.0, 0.85)
    ort = np.stack([ao_f, rg_mat, tr_f], axis=-1)
    Image.fromarray(np.clip(np.round(ort * 255.0), 0, 255).astype(np.uint8)).save(OUT_TEX / "T_HM_V10_HangingIvy_ORT.png")

    leaf_mask = op_out > 128
    stats = {
        "source": "English_Ivy_xfcnebhqx (Quixel Megascans dark European castle Hedera Helix)",
        "leaf_bc_srgb_mean": [round(float(bc_cal[:, :, c][leaf_mask].mean()), 1) for c in range(3)],
        "rgh_range": [round(float(rg_mat[leaf_mask].min()), 3), round(float(rg_mat[leaf_mask].max()), 3)],
        "opacity_cov_pct": round(float(leaf_mask.mean() * 100.0), 2),
    }
    (OUT_TEX / "v10_ivy_tex_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"[V10-IVY-TEX-OK] {stats}")


if __name__ == "__main__":
    main()
