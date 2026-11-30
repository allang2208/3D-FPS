"""Generate grounded, desaturated Normandy realistic 1K PBR textures (BC + N + ORM) for the Female Field Researcher
strictly matched to Researcher_Female_Outfit_3View.jpg (V2 muted wool & matte-satin leather calibration):
  - FR_CoatWool       : Grounded muted Normandy sage-moss felted wool weave (matte 0.84-0.96, zero neon lime!)
  - FR_CoatTrim       : Exact matched sage-moss wool with delicate fine antique-gold botanical leaf-and-vine embroidery
  - FR_BodiceLeather  : Oiled matte-satin dark-walnut laced inner waistcoat leather (rough 0.58-0.82, zero plastic glare!)
  - FR_BlouseLinen    : Warm weathered oatmeal-cream inner linen blouse (matte 0.82-0.96)
  - FR_Trousers       : Deep charcoal-bark riding wool-twill breeches (matte 0.80-0.95)
  - FR_Boots          : Aged matte-satin dark-chestnut riding boot leather (rough 0.50-0.76)
  - FR_SatchelLeather : Warm oiled saddle-walnut stitched leather for strap, belt, satchel & herb pouch (rough 0.56-0.80)
  - FR_Brass          : Brushed antique-bronze / weathered brass (buckle, clasps, buttons, magnifying loupe)
  - FR_Parchment      : Aged botanical parchment scrolls
  - FR_AmberGlass     : Rich translucent-look amber apothecary glass (twin corked reagent vials)
  - FR_Cork           : Natural matte cork stoppers

Outputs -> F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/Textures/
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

PROJECT = Path("D:/FPS3D/FPSGAME")
SMITH_TEX = PROJECT / "SourceAssets/VillageBlacksmithNPC20261118/FinishR2/BodyOutfit/Textures"
TEX_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\WitchHutOutpost\FemaleResearcher\Textures"
)


def _save_rgb(arr: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB").save(path, optimize=True)


def _grade_from_donor(
    src_base: str,
    dst_slot: str,
    target_rgb: tuple[float, float, float],
    contrast: float = 1.15,
    sat_keep: float = 0.14,
    clean_soot: bool = False,
    rough_bias: float = 0.0,
    rough_clamp: tuple[float, float] = (0.50, 0.95),
    metal_val: float | None = None,
    size: int = 1024,
) -> None:
    bc_img = Image.open(SMITH_TEX / f"{src_base}_BC.png").convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    arr = np.asarray(bc_img, dtype=np.float32) / 255.0
    lum = arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114
    if clean_soot:
        med = float(np.median(lum))
        lum = np.where(lum < med * 0.76, med * 0.88 + (lum - med * 0.76) * 0.25, lum)
    mean_l = max(1e-4, float(lum.mean()))
    detail = np.clip(1.0 + (lum / mean_l - 1.0) * contrast, 0.45 if clean_soot else 0.38, 1.58)[..., None]
    orig_norm = arr / np.maximum(lum[..., None], 1e-4)
    tint = np.array(target_rgb, dtype=np.float32)[None, None, :]
    col = tint * detail * ((1.0 - sat_keep) + sat_keep * np.clip(orig_norm, 0.82, 1.20))
    _save_rgb(col, TEX_DIR / f"T_FR_{dst_slot}_BC.png")

    n_src = SMITH_TEX / f"{src_base}_N.png"
    if n_src.exists():
        Image.open(n_src).convert("RGB").resize((size // 2, size // 2), Image.Resampling.LANCZOS).save(
            TEX_DIR / f"T_FR_{dst_slot}_N.png", optimize=True
        )

    orm_src = SMITH_TEX / f"{src_base}_ORM.png"
    if orm_src.exists():
        o_arr = np.asarray(
            Image.open(orm_src).convert("RGB").resize((size // 2, size // 2), Image.Resampling.LANCZOS),
            dtype=np.float32,
        ) / 255.0
        o_arr[..., 1] = np.clip(o_arr[..., 1] + rough_bias, rough_clamp[0], rough_clamp[1])
        if metal_val is not None:
            o_arr[..., 2] = metal_val
        _save_rgb(o_arr, TEX_DIR / f"T_FR_{dst_slot}_ORM.png")


def _make_embroidered_trim(size: int = 512) -> None:
    """Create refined muted sage-moss felted wool accented with delicate antique-gold botanical leaf-and-vine embroidery
    (exact hue match to FR_CoatWool for seamless standing collar & embroidered wrist cuffs!)."""
    rng = np.random.default_rng(7711)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # Fine woven felted wool twill matching FR_CoatWool (0.158, 0.192, 0.132)
    weave = 0.022 * np.sin((x + y) * 320.0) + 0.015 * np.sin((x - y) * 220.0) + rng.normal(0, 0.010, (size, size))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[..., 0] = 0.156 + weave
    base[..., 1] = 0.190 + weave
    base[..., 2] = 0.130 + weave

    # Fine double-stitched antique-gold trim piping + delicate Normandy botanical vine & tiny tapered leaves
    border = (np.abs(y - 0.11) < 0.018) | (np.abs(y - 0.89) < 0.018)
    sub_border = (np.abs(y - 0.17) < 0.008) | (np.abs(y - 0.83) < 0.008)
    vine_y = 0.50 + 0.12 * np.sin(x * np.pi * 16.0)
    vine = np.abs(y - vine_y) < 0.014
    phase = (x * 16.0) % 1.0
    leaf_u = (phase - 0.5) * 2.0
    leaf_side = np.where(((x * 16.0).astype(int) % 2) == 0, 1.0, -1.0)
    leaf_cy = vine_y + leaf_side * 0.105
    # Tapered pointed leaf silhouette
    leaf_dx = leaf_u * 1.15
    leaf_dy = (y - leaf_cy) / 0.068
    leaf = (leaf_dx * leaf_dx + leaf_dy * leaf_dy) < (0.34 * np.clip(1.0 - 0.45 * np.abs(leaf_dx), 0.2, 1.0))
    # Subtle berry dot between alternating leaves
    dot_cy = vine_y - leaf_side * 0.075
    dot = ((leaf_u * 2.4) ** 2 + ((y - dot_cy) / 0.032) ** 2) < 0.28

    emb = np.clip((border | sub_border | vine | leaf | dot).astype(np.float32), 0.0, 1.0)
    # Softly muted antique olive-gold thread (grounded, realistic, never cartoony bright yellow!)
    gold = np.array([0.46, 0.39, 0.21], dtype=np.float32)[None, None, :]
    thread_sheen = 0.90 + 0.14 * np.sin(x * 520.0 + y * 140.0)[..., None]
    col = base * (1.0 - emb[..., None]) + gold * emb[..., None] * thread_sheen
    _save_rgb(col, TEX_DIR / "T_FR_CoatTrim_BC.png")

    h = emb * 0.48 + weave * 0.22
    gx = np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)
    gy = np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)
    nx, ny, nz = -gx * 2.2, -gy * 2.2, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nmap = np.stack([nx / ln * 0.5 + 0.5, ny / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5], axis=-1)
    _save_rgb(nmap, TEX_DIR / "T_FR_CoatTrim_N.png")

    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = 0.94 - emb * 0.08
    orm[..., 1] = 0.89 - emb * 0.32  # matte wool (0.89), subtle satin thread (0.57)
    orm[..., 2] = emb * 0.30
    _save_rgb(orm, TEX_DIR / "T_FR_CoatTrim_ORM.png")


def _make_procedural_material(slot: str, rgb: tuple[float, float, float], rough: float, metal: float, noise_amp: float = 0.03, size: int = 256):
    rng = np.random.default_rng(abs(hash(slot)) % (2**32))
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    grain = noise_amp * (np.sin(x * 95.0) * 0.4 + np.cos(y * 75.0) * 0.3 + rng.normal(0, 0.6, (size, size)))
    col = np.clip(np.array(rgb, dtype=np.float32)[None, None, :] + grain[..., None], 0.0, 1.0)
    _save_rgb(col, TEX_DIR / f"T_FR_{slot}_BC.png")
    nmap = np.full((size, size, 3), [0.5, 0.5, 1.0], dtype=np.float32)
    _save_rgb(nmap, TEX_DIR / f"T_FR_{slot}_N.png")
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[..., 0] = 0.95
    orm[..., 1] = np.clip(rough + grain * 0.6, 0.08, 0.96)
    orm[..., 2] = metal
    _save_rgb(orm, TEX_DIR / f"T_FR_{slot}_ORM.png")


def main() -> None:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Grounded muted Normandy sage-moss felted wool coat (matches Researcher_Female_Outfit_3View.jpg!)
    _grade_from_donor("T_Smith_Linen", "CoatWool", (0.158, 0.192, 0.132), contrast=1.10, sat_keep=0.05, clean_soot=True, rough_bias=0.10, rough_clamp=(0.84, 0.96), metal_val=0.0)
    # 2. Delicate antique-gold botanical embroidered sage-moss wool trim for standing collar & sleeve cuffs
    _make_embroidered_trim(512)
    # 3. Supple oiled matte-satin dark-walnut inner waistcoat bodice leather (NO wet plastic glare!)
    _grade_from_donor("T_Smith_Apron", "BodiceLeather", (0.175, 0.115, 0.075), contrast=1.12, sat_keep=0.14, rough_bias=0.08, rough_clamp=(0.58, 0.84), metal_val=0.0)
    # 4. Weathered oatmeal-cream inner linen blouse
    _grade_from_donor("T_Smith_Linen", "BlouseLinen", (0.615, 0.575, 0.495), contrast=1.06, sat_keep=0.04, clean_soot=True, rough_bias=0.08, rough_clamp=(0.82, 0.96), metal_val=0.0)
    # 5. Deep charcoal-bark riding trousers
    _grade_from_donor("T_Smith_Twill", "Trousers", (0.122, 0.116, 0.106), contrast=1.14, sat_keep=0.10, rough_bias=0.08, rough_clamp=(0.80, 0.95), metal_val=0.0)
    # 6. Weathered matte-satin dark-chestnut laced riding boots
    _grade_from_donor("T_Smith_Boot", "Boots", (0.155, 0.102, 0.066), contrast=1.16, sat_keep=0.18, rough_bias=0.04, rough_clamp=(0.50, 0.78), metal_val=0.0)
    # 7. Warm oiled saddle-walnut stitched satchel, crossbody strap, belt & herb pouch
    _grade_from_donor("T_Smith_Saddle", "SatchelLeather", (0.215, 0.135, 0.080), contrast=1.14, sat_keep=0.18, rough_bias=0.08, rough_clamp=(0.56, 0.82), metal_val=0.0)
    # 8. Antique brass, aged parchment, amber apothecary glass & natural cork
    _make_procedural_material("Brass", (0.50, 0.39, 0.20), rough=0.38, metal=0.84, noise_amp=0.025)
    _make_procedural_material("Parchment", (0.68, 0.62, 0.50), rough=0.86, metal=0.0, noise_amp=0.03)
    _make_procedural_material("AmberGlass", (0.56, 0.25, 0.05), rough=0.16, metal=0.05, noise_amp=0.02)
    _make_procedural_material("Cork", (0.45, 0.34, 0.21), rough=0.92, metal=0.0, noise_amp=0.05)
    print(f"FR_TEXTURES_V2_OK -> {TEX_DIR} count={len(list(TEX_DIR.glob('T_FR_*.png')))}", flush=True)


if __name__ == "__main__":
    main()
