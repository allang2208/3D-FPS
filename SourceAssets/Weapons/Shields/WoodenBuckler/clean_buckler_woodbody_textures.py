"""Surgically heal the baked forearm-strap & center-handle scars on T_WoodenBuckler_{BaseColor,ORM,Normal}.png.

Idempotent: backs up original untouched 2K textures once to:
  F:/FPSGAMEData/ArtProduction/WoodenBucklerWoodBodyClean20261206/Before/
and always reads from Before/ so re-running produces deterministic lossless output.
"""
import shutil
from pathlib import Path
import numpy as np
from PIL import Image

TEX_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\Textures")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerWoodBodyClean20261206\Before")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerWoodBodyClean20261206")
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

TEX_NAMES = [
    "T_WoodenBuckler_BaseColor.png",
    "T_WoodenBuckler_ORM.png",
    "T_WoodenBuckler_Normal.png",
]

# Surgical oak-grain clone patches in UV coordinates (u0, u1, v0, v1) with v=0 bottom, v=1 top.
# Every donor comes from the EXACT SAME oak plank island with identical orientation (zero normal flip!).
PATCHES = [
    # 1. Plank 1 top forearm-strap oval cutout + entire baked vertical shadow streak:
    #    donor = symmetric clean lower half of the exact same Plank 1 (same center plank seam at u=0.509, zero black!)
    dict(
        name="strap_top_and_shadow",
        dst=(0.438, 0.576, 0.728, 0.808),
        src=(0.438, 0.576, 0.474, 0.554),
        feather_px=12,
    ),
    # 2. Plank 2 bottom forearm-strap vertical slot:
    #    donor = pure clean oak wood directly below on Plank 2 (strictly inside plank interior!)
    dict(
        name="strap_bottom_slot",
        dst=(0.622, 0.654, 0.734, 0.786),
        src=(0.622, 0.654, 0.674, 0.726),
        feather_px=8,
    ),
    # 3. Plank 2 lower center-handle square cutout (v=[0.584..0.664]):
    #    donor = pure clean oak wood directly below on Plank 2 (v=[0.502..0.582], min>71)
    dict(
        name="center_handle_lower_cutout",
        dst=(0.594, 0.652, 0.584, 0.664),
        src=(0.594, 0.652, 0.502, 0.582),
        feather_px=10,
    ),
    # 4. Plank 3 upper center-handle square cutout (v=[0.584..0.664]):
    #    donor = pure clean oak wood directly below on Plank 3 (v=[0.502..0.582], min>70)
    dict(
        name="center_handle_upper_cutout",
        dst=(0.718, 0.782, 0.584, 0.664),
        src=(0.718, 0.782, 0.502, 0.582),
        feather_px=10,
    ),
]


def make_feather_mask(h: int, w: int, fpx: int) -> np.ndarray:
    yy = np.arange(h, dtype=np.float32)
    xx = np.arange(w, dtype=np.float32)
    dy = np.minimum(yy, (h - 1) - yy)
    dx = np.minimum(xx, (w - 1) - xx)
    wy = 0.5 - 0.5 * np.cos(np.pi * np.clip(dy / max(1, fpx), 0.0, 1.0))
    wx = 0.5 - 0.5 * np.cos(np.pi * np.clip(dx / max(1, fpx), 0.0, 1.0))
    return (wy[:, None] * wx[None, :])[:, :, None]


def uv_to_px(box, w: int, h: int):
    u0, u1, v0, v1 = box
    x0 = int(round(u0 * w))
    x1 = int(round(u1 * w))
    y0 = int(round((1.0 - v1) * h))
    y1 = int(round((1.0 - v0) * h))
    return x0, y0, x1, y1


def heal_texture(src_path: Path, dst_path: Path, is_basecolor: bool):
    img = Image.open(src_path).convert("RGB")
    arr = np.asarray(img, dtype=np.float32).copy()
    h, w, _ = arr.shape

    for p in PATCHES:
        dx0, dy0, dx1, dy1 = uv_to_px(p["dst"], w, h)
        sx0, sy0, sx1, sy1 = uv_to_px(p["src"], w, h)
        ph, pw = dy1 - dy0, dx1 - dx0
        src_crop = arr[sy0:sy0 + ph, sx0:sx0 + pw, :]
        dst_crop = arr[dy0:dy1, dx0:dx1, :]

        # Subtle luminance match along the clean border ring for BaseColor only so plank edge lighting matches 100%
        if is_basecolor:
            b = max(4, p["feather_px"] // 2)
            ring_mask = np.zeros((ph, pw), dtype=bool)
            ring_mask[:b, :] = True
            ring_mask[-b:, :] = True
            ring_mask[:, :b] = True
            ring_mask[:, -b:] = True
            # Exclude very dark scar pixels inside ring from gain estimate
            valid = ring_mask & (dst_crop.mean(axis=2) > 45.0) & (src_crop.mean(axis=2) > 45.0)
            if valid.sum() > 50:
                gain = np.median(dst_crop[valid], axis=0) / np.maximum(1.0, np.median(src_crop[valid], axis=0))
                gain = np.clip(gain, 0.88, 1.12)
                src_crop = np.clip(src_crop * gain[None, None, :], 0.0, 255.0)

        alpha = make_feather_mask(ph, pw, p["feather_px"])
        arr[dy0:dy1, dx0:dx1, :] = dst_crop * (1.0 - alpha) + src_crop * alpha

    out = Image.fromarray(np.clip(np.round(arr), 0, 255).astype(np.uint8), "RGB")
    out.save(dst_path)
    print(f"HEALED_TEX {dst_path.name} ({w}x{h})")
    return img, out


def main():
    for name in TEX_NAMES:
        orig = TEX_DIR / name
        bak = BACKUP_DIR / name
        if not bak.exists():
            shutil.copy2(orig, bak)
            print(f"BACKED_UP {bak}")

    for name in TEX_NAMES:
        before_im, after_im = heal_texture(BACKUP_DIR / name, TEX_DIR / name, is_basecolor=("BaseColor" in name))
        if "BaseColor" in name:
            w, h = before_im.size
            crop_box = (int(0.40 * w), int(0.14 * h), int(0.82 * w), int(0.58 * h))
            cb = before_im.crop(crop_box)
            ca = after_im.crop(crop_box)
            cmp_im = Image.new("RGB", (cb.width * 2 + 24, cb.height + 40), (18, 20, 24))
            cmp_im.paste(cb, (8, 32))
            cmp_im.paste(ca, (cb.width + 16, 32))
            cmp_path = REVIEW_DIR / "texture_scar_heal_before_after.png"
            cmp_im.save(cmp_path)
            print(f"SAVED_TEX_COMPARE {cmp_path}")


if __name__ == "__main__":
    main()
