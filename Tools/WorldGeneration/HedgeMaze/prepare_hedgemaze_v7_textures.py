"""Calibrate & pack all V7 2K PBR textures for the Hedge Maze V7 Upgrade:
  - 3D Trimmed Boxwood Hedge Mantle (2K BO + N + ORT, dark gothic nocturnal yew/boxwood palette)
  - 3D Dead Shrubs Interior Twigs (2K BO + N + ORT, dark charred twig bark)
  - 3D English Ivy Scans A & B (2K BO + N + ORT, dark gothic wet ivy with crisp veins)
  - Photogrammetry Woody Vines & Roots (2K BC + N + ORM: Long Liana Stem, Broadleaf Ground Root,
    American Tree Roots 01/02, Dead Tree Root, Dead Branches, Nordic Ledge Root, Yew Bark)

Follows FPSGAME WORKFLOW.md §4.1:
  Output: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PreparedTexturesV7/
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from PIL import Image

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
OUT_ROOT = SRC_ROOT / "PreparedTexturesV7"
OUT_ROOT.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * (a ** (1.0 / 2.4)) - 0.055)


def load_rgb(path: Path, size: int) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray(path: Path | None, size: int, default_val: float = 0.5) -> np.ndarray:
    if path is None or not path.exists():
        return np.full((size, size), default_val, dtype=np.float32)
    im = Image.open(path)
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    return arr if arr.ndim == 2 else arr[..., 0]


def find_tex(folder: Path, key: str) -> Path | None:
    ex = folder / "extracted"
    if not ex.exists():
        ex = folder
    key_l = f"_{key.lower()}."
    for p in sorted(ex.rglob("*")):
        if not p.is_file():
            continue
        low = p.name.lower()
        if "billboard" in low or not low.endswith((".jpg", ".jpeg", ".png")):
            continue
        if key_l in low:
            return p
    return None


def calibrate_dark_gothic(rgb_srgb: np.ndarray, mode: str) -> np.ndarray:
    """Linear-light dark gothic nocturnal calibration (matching V6/v3.1 brooding horror contrast)."""
    lin = srgb_to_lin(rgb_srgb)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    l3 = luma[..., None]

    if mode == "boxwood":
        # Raw Quixel Boxwood is already very dark (~0.015-0.035 linear); preserve rich crisp leaf
        # separation & midrib veins while steering into cold dark nocturnal yew/boxwood!
        lin = l3 + (lin - l3) * 0.76
        lin = lin * np.array([0.96, 1.34, 1.16], dtype=np.float32)
    elif mode == "ivy":
        # Dark wet nocturnal ivy with crisp pale silver-sage veins visible under torchlight
        lin = l3 + (lin - l3) * 0.72
        lin = lin * np.array([1.05, 1.38, 1.24], dtype=np.float32)
    elif mode == "dead_shrub":
        # Dark damp weathered woody twigs
        lin = l3 + (lin - l3) * 0.65
        lin = lin * np.array([0.78, 0.74, 0.68], dtype=np.float32)
    elif mode == "liana_bark":
        # Ancient damp dark charred-umber woody liana & gnarled tree roots (suppress bright white lichen slightly)
        lin = l3 + (lin - l3) * 0.62
        # Soft-compress overly bright pale lichen spots so roots never look chalky at night
        lin = np.where(lin > 0.14, 0.14 + (lin - 0.14) * 0.35, lin)
        lin = lin * np.array([0.62, 0.64, 0.60], dtype=np.float32)
    elif mode == "yew_core":
        # Ultra-dark shadowed inner hedge woody bark core (for backing behind 3D boxwood mantle)
        lin = l3 + (lin - l3) * 0.55
        lin = lin * np.array([0.36, 0.38, 0.34], dtype=np.float32)

    return lin_to_srgb(np.clip(lin, 0.0, 0.65))


def save_png(arr01: np.ndarray, path: Path, mode: str = "RGB"):
    u8 = np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode=mode).save(path, compress_level=6)


def pack_foliage(name: str, folder: Path, mode: str, size: int = 2048):
    bc_p = find_tex(folder, "BaseColor")
    n_p = find_tex(folder, "Normal")
    ao_p = find_tex(folder, "AO")
    r_p = find_tex(folder, "Roughness")
    op_p = find_tex(folder, "Opacity")
    tr_p = find_tex(folder, "Translucency")
    if not bc_p or not n_p or not op_p:
        raise FileNotFoundError(f"Missing foliage maps in {folder}: bc={bc_p} n={n_p} op={op_p}")

    bc = calibrate_dark_gothic(load_rgb(bc_p, size), mode)
    opa = load_gray(op_p, size, 1.0)
    # Sharpen opacity slightly to eliminate fuzzy dark mip halos on Nanite masked foliage
    opa = np.clip((opa - 0.12) / 0.76, 0.0, 1.0)
    bo = np.dstack([bc, opa])

    nrm = load_rgb(n_p, size)
    ao = load_gray(ao_p, size, 1.0)
    rgh = np.clip(load_gray(r_p, size, 0.58), 0.30, 0.92)
    trn = load_gray(tr_p, size, 0.35)
    ort = np.dstack([ao, rgh, trn])

    p_bo = OUT_ROOT / f"{name}_BO.png"
    p_n = OUT_ROOT / f"{name}_N.png"
    p_ort = OUT_ROOT / f"{name}_ORT.png"
    save_png(bo, p_bo, "RGBA")
    save_png(nrm, p_n, "RGB")
    save_png(ort, p_ort, "RGB")
    print(f"[PACK-FOLIAGE] {name:24s} | {size}px | opa_cover={(opa > 0.5).mean()*100:4.1f}% | lin_luma_mean={srgb_to_lin(bc)[opa>0.5].mean():.4f}")
    return {"BO": str(p_bo), "N": str(p_n), "ORT": str(p_ort)}


def pack_bark_mesh(name: str, folder: Path, mode: str, size: int = 2048):
    bc_p = find_tex(folder, "BaseColor")
    n_p = find_tex(folder, "Normal")
    ao_p = find_tex(folder, "AO")
    r_p = find_tex(folder, "Roughness")
    cav_p = find_tex(folder, "Cavity")
    if not bc_p or not n_p:
        raise FileNotFoundError(f"Missing mesh maps in {folder}: bc={bc_p} n={n_p}")

    bc = calibrate_dark_gothic(load_rgb(bc_p, size), mode)
    nrm = load_rgb(n_p, size)
    ao = load_gray(ao_p, size, 1.0)
    if cav_p:
        ao = np.clip(ao * (0.65 + 0.35 * load_gray(cav_p, size, 1.0)), 0.0, 1.0)
    rgh = np.clip(load_gray(r_p, size, 0.82), 0.42, 0.96)
    orm = np.dstack([ao, rgh, np.zeros_like(ao)])

    p_bc = OUT_ROOT / f"{name}_BC.png"
    p_n = OUT_ROOT / f"{name}_N.png"
    p_orm = OUT_ROOT / f"{name}_ORM.png"
    save_png(bc, p_bc, "RGB")
    save_png(nrm, p_n, "RGB")
    save_png(orm, p_orm, "RGB")
    print(f"[PACK-BARK]    {name:24s} | {size}px | ao_mean={ao.mean():.3f} | rgh_mean={rgh.mean():.3f} | lin_luma={srgb_to_lin(bc).mean():.4f}")
    return {"BC": str(p_bc), "N": str(p_n), "ORM": str(p_orm)}


def main():
    fab1 = SRC_ROOT / "Fab"
    fab7 = SRC_ROOT / "FabV7"
    out = {}

    # 1. Crisp 2K 3D Foliage Atlases
    out["boxwood"]     = pack_foliage("T_HMV7_Boxwood",     fab1 / "plant_boxwood",     "boxwood",    2048)
    out["dead_shrub"]  = pack_foliage("T_HMV7_DeadShrub",   fab1 / "plant_dead_shrubs", "dead_shrub", 1024)
    out["ivy_a"]       = pack_foliage("T_HMV7_EnglishIvyA", fab1 / "plant_english_ivy", "ivy",        2048)
    out["ivy_b"]       = pack_foliage("T_HMV7_EnglishIvyB", fab7 / "english_ivy_rkeit", "ivy",        2048)

    # 2. Crisp 2K Photogrammetry Woody Vines, Roots & Yew Hedge Core
    out["liana"]       = pack_bark_mesh("T_HMV7_Liana",         fab7 / "liana_stem_long",       "liana_bark", 2048)
    out["root_broad"]  = pack_bark_mesh("T_HMV7_RootBroadleaf", fab7 / "root_broadleaf_ground", "liana_bark", 2048)
    out["root_am01"]   = pack_bark_mesh("T_HMV7_RootAm01",      fab7 / "root_american_med01",   "liana_bark", 2048)
    out["root_am02"]   = pack_bark_mesh("T_HMV7_RootAm02",      fab7 / "root_american_med02",   "liana_bark", 2048)
    out["root_dead"]   = pack_bark_mesh("T_HMV7_RootDead",      fab7 / "root_dead_tree",        "liana_bark", 2048)
    out["dead_branch"] = pack_bark_mesh("T_HMV7_DeadBranch",    fab7 / "dead_branches",         "liana_bark", 2048)
    out["root_nordic"] = pack_bark_mesh("T_HMV7_RootNordic",    fab1 / "root_nordic_ledge",     "liana_bark", 2048)
    out["yew_core"]    = pack_bark_mesh("T_HMV7_YewCore",       fab7 / "surf_yew_bark",         "yew_core",   2048)

    idx_path = OUT_ROOT / "v7_textures_index.json"
    idx_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"[DONE] Packed {len(out)} V7 2K texture sets -> {idx_path}")


if __name__ == "__main__":
    main()
