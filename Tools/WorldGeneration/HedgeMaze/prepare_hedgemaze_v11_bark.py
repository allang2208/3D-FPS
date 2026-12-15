"""V11 Natural Weathered Vine Bark 2K PBR Preparation (Quixel Banyan_Bark_tfhjaeju):
Replaces reddish-brown smooth Yew Bark with genuine intertwined fibrous aerial-vine Banyan Bark:
  - T_HM_V11_VineBark_BC.png  : 2K cool weathered ancient ash-umber fibrous vine bark (zero reddish clay/plastic hue!)
  - T_HM_V11_VineBark_N.png   : 2K mathematically DirectX-verified (+X right, +Y down) crisp fibrous bark normal map
  - T_HM_V11_VineBark_ORM.png : 2K Masks (R = AO*Cavity, G = ultra-matte fibrous Roughness [0.76..0.96], B = Fissure/Moss mask)
Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V11_ConceptVineArch/Textures/.
"""
from __future__ import annotations

import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

SRC_BARK = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/FabV3/bark_banyan")
OUT_TEX  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V11_ConceptVineArch/Textures")
OUT_TEX.mkdir(parents=True, exist_ok=True)


def load_rgb(name: str) -> np.ndarray:
    with Image.open(SRC_BARK / name) as im:
        arr = np.array(im.convert("RGB"), dtype=np.uint8)
    return cv2.resize(arr, (2048, 2048), interpolation=cv2.INTER_AREA)


def load_ch0(name: str) -> np.ndarray:
    """Safe grayscale loader handling both L-mode and Quixel R-channel-only JPG masks."""
    with Image.open(SRC_BARK / name) as im:
        if im.mode == "L":
            ch = np.array(im, dtype=np.uint8)
        else:
            arr = np.array(im.convert("RGB"), dtype=np.uint8)
            ch = arr[:, :, 0]
    return cv2.resize(ch, (2048, 2048), interpolation=cv2.INTER_AREA)


def main():
    bc_u8   = load_rgb("Banyan_Bark_tfhjaeju_2K_BaseColor.jpg")
    n_u8    = load_rgb("Banyan_Bark_tfhjaeju_2K_Normal.jpg")
    ao_u8   = load_ch0("Banyan_Bark_tfhjaeju_2K_AO.jpg")
    rgh_u8  = load_ch0("Banyan_Bark_tfhjaeju_2K_Roughness.jpg")
    cav_u8  = load_ch0("Banyan_Bark_tfhjaeju_2K_Cavity.jpg")
    disp_u8 = load_ch0("Banyan_Bark_tfhjaeju_2K_Displacement.jpg")

    # 1) Calibrate Banyan Bark BaseColor -> dark cool weathered gothic ash-umber wood
    #    (Matches concept art's natural dark weathered grey-brown forest vine wood, ZERO reddish-mahogany clay tone!)
    srgb = bc_u8.astype(np.float32) / 255.0
    lin = np.power(np.clip(srgb, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]

    # Subtle contrast enhancement along natural fibrous ridges + cool dark-umber/weathered-ash tint
    ao_f  = np.clip(ao_u8.astype(np.float32) / 255.0, 0.15, 1.0)
    cav_f = np.clip(cav_u8.astype(np.float32) / 255.0, 0.0, 1.0)
    disp_f = disp_u8.astype(np.float32) / 255.0

    # Keep natural weathered silver-grey fibers on high bark crests, darken deep bark fissures naturally
    desat = lin * 0.42 + luma[:, :, None] * 0.58
    ridge_w = np.clip((disp_f - 0.35) / 0.55, 0.0, 1.0)
    # Deep cool umber-ash in crevices -> soft weathered charcoal-grey-brown on dry bark crests
    crev_tint  = np.array([0.24, 0.23, 0.20], dtype=np.float32)[None, None, :]
    crest_tint = np.array([0.42, 0.41, 0.37], dtype=np.float32)[None, None, :]
    tint = crev_tint * (1.0 - ridge_w[:, :, None]) + crest_tint * ridge_w[:, :, None]
    lin_cal = np.clip(desat * tint * (0.72 + 0.42 * cav_f[:, :, None]), 0.0, 0.45)
    bc_out = np.clip(np.round(np.power(lin_cal, 1.0 / 2.2) * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(bc_out).save(OUT_TEX / "T_HM_V11_VineBark_BC.png")

    # 2) Verify & normalize DirectX Normal (+X right/+col, +Y down/+row) against Displacement gradient!
    #    For a heightfield H(row, col), the DirectX tangent-space normal has:
    #      Nx ~ -dH/dcol,  Ny ~ -dH/drow  (so corr(Nx, -dH/dcol) > 0 and corr(Ny, -dH/drow) > 0)
    dh_dcol = cv2.Sobel(disp_f, cv2.CV_32F, 1, 0, ksize=5)
    dh_drow = cv2.Sobel(disp_f, cv2.CV_32F, 0, 1, ksize=5)
    nx_raw = (n_u8[:, :, 0].astype(np.float32) / 255.0) * 2.0 - 1.0
    ny_raw = (n_u8[:, :, 1].astype(np.float32) / 255.0) * 2.0 - 1.0
    nz_raw = np.maximum(0.18, (n_u8[:, :, 2].astype(np.float32) / 255.0) * 2.0 - 1.0)

    corr_x = float(np.corrcoef(nx_raw.ravel()[::16], (-dh_dcol).ravel()[::16])[0, 1])
    corr_y_raw = float(np.corrcoef(ny_raw.ravel()[::16], (-dh_drow).ravel()[::16])[0, 1])
    flipped_g = False
    if corr_y_raw < 0.0:
        ny_dx = -ny_raw
        flipped_g = True
    else:
        ny_dx = ny_raw
    corr_y_dx = float(np.corrcoef(ny_dx.ravel()[::16], (-dh_drow).ravel()[::16])[0, 1])

    # Enhance micro-fibrous bark relief slightly (1.22x XY) and re-normalize cleanly
    nx_e = nx_raw * 1.22
    ny_e = ny_dx * 1.22
    nl = np.sqrt(nx_e * nx_e + ny_e * ny_e + nz_raw * nz_raw)
    n_out = np.stack([(nx_e / nl * 0.5 + 0.5), (ny_e / nl * 0.5 + 0.5), (nz_raw / nl * 0.5 + 0.5)], axis=-1)
    Image.fromarray(np.clip(np.round(n_out * 255.0), 0, 255).astype(np.uint8)).save(OUT_TEX / "T_HM_V11_VineBark_N.png")

    # 3) ORM Masks:
    #    R = Rich AO * Cavity (deep woody fiber grooves!)
    #    G = Dry-to-damp matte fibrous Roughness [0.76..0.96] -> ZERO waxy/plastic rubber shine!
    #    B = Bark Fissure / Moss-Retention Mask (strong inside crevices & deep hollows)
    ao_comb = np.clip(ao_f * (0.62 + 0.38 * cav_f), 0.14, 1.0)
    rgh_raw = rgh_u8.astype(np.float32) / 255.0
    rgh_cal = np.clip(0.76 + 0.20 * rgh_raw, 0.76, 0.96)
    moss_m  = np.clip((1.0 - cav_f) * 0.75 + (1.0 - disp_f) * 0.35, 0.0, 1.0)
    orm = np.stack([ao_comb, rgh_cal, moss_m], axis=-1)
    Image.fromarray(np.clip(np.round(orm * 255.0), 0, 255).astype(np.uint8)).save(OUT_TEX / "T_HM_V11_VineBark_ORM.png")

    stats = {
        "source": "Banyan_Bark_tfhjaeju (Quixel Megascans fibrous climbing aerial-root bark)",
        "bc_srgb_mean": [round(float(bc_out[:, :, c].mean()), 1) for c in range(3)],
        "normal_corr_x": round(corr_x, 4),
        "normal_corr_y_raw": round(corr_y_raw, 4),
        "normal_flipped_g_for_dx": flipped_g,
        "normal_corr_y_dx": round(corr_y_dx, 4),
        "ao_mean": round(float(ao_comb.mean()), 3),
        "rgh_range": [round(float(rgh_cal.min()), 3), round(float(rgh_cal.max()), 3)],
    }
    (OUT_TEX / "v11_bark_tex_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"[V11-BARK-TEX-OK] {stats}")


if __name__ == "__main__":
    main()
