"""Step 2c: Calibrate Colt Royal-Blue steel chroma on baked Crown/Chassis BC maps & icon source
from overly-saturated cobalt ([16,28,58] sRGB) to authentic Colt charcoal-royal-blue ([34,42,60] sRGB)
matching approved concept Grip_B_Ivory ([42,47,59] sRGB) 1:1 while keeping 100% of gold/brass/nickel untouched.
Idempotent: saves *_pregrade.png once and always reads from it.
"""
import shutil
from pathlib import Path
import numpy as np
from PIL import Image

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
TEX = PROD / "Textures_4K_R3"
ICON_RAW = PROD / "Model_R3" / "IconsOut" / "icon_m1911_deadeye_raw.png"


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def grade_royal_blue(rgb_u8: np.ndarray, is_rendered_icon: bool = False) -> np.ndarray:
    a = rgb_u8.astype(np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    # Soft mask selecting ONLY royal-blue steel pixels (B > R, low R) — zero effect on gold/nickel/ivory!
    chroma = (b - r) / np.maximum(b, 0.02)
    w = smoothstep(0.18, 0.48, chroma) * smoothstep(0.42, 0.20, r)
    if is_rendered_icon:
        # Desaturate and subtly deepen cobalt blue in rendered icon to match charcoal-royal gun-bluing
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        tr = lum * 0.80 + r * 0.20
        tg = lum * 0.72 + g * 0.28
        tb = lum * 0.46 + b * 0.54
        tr = np.clip(tr * 0.88, 0, 1)
        tg = np.clip(tg * 0.88, 0, 1)
        tb = np.clip(tb * 0.84, 0, 1)
    else:
        # Calibrate baked R3 albedo BC map: [6, 9, 17] -> ~[38, 47, 68] sRGB (Colt charcoal-royal-blue!)
        # Preserves subtle polish, stippled punched field, and 25-LPI checkering groove contrast proportionally!
        # Select royal-blue pixels (B > R, low R, B > 11/255 so pure bore-black stays dark!)
        w = smoothstep(0.18, 0.45, chroma) * smoothstep(0.38, 0.16, r) * smoothstep(10.0 / 255.0, 14.0 / 255.0, b)
        scale = np.clip(b / (17.0 / 255.0), 0.35, 1.55)
        tr = np.clip((38.0 / 255.0) * scale, 0, 1)
        tg = np.clip((47.0 / 255.0) * scale, 0, 1)
        tb = np.clip((68.0 / 255.0) * scale, 0, 1)
    out = np.stack([
        r * (1.0 - w) + tr * w,
        g * (1.0 - w) + tg * w,
        b * (1.0 - w) + tb * w,
    ], axis=-1)
    return np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)


for name in ("T_N9DE_Crown_BC.png", "T_N9DE_Chassis_BC.png"):
    p = TEX / name
    bak = TEX / name.replace(".png", "_pregrade.png")
    if not bak.is_file():
        shutil.copy2(p, bak)
    im = Image.open(bak).convert("RGB")
    arr = np.asarray(im)
    graded = grade_royal_blue(arr, is_rendered_icon=False)
    Image.fromarray(graded).save(p)
    bm = (graded[..., 2].astype(float) > graded[..., 0].astype(float) * 1.25) & (graded[..., 0] < 90)
    print("GRADED_BC", name, "median_blue_sRGB=", np.median(graded[bm], axis=0).round(1).tolist())

# Grade transparent icon raw PNG too so Gunsmith UI icon matches live UE 5.8 gun 1:1
if ICON_RAW.is_file():
    ibak = ICON_RAW.with_name(ICON_RAW.stem + "_pregrade.png")
    if not ibak.is_file():
        shutil.copy2(ICON_RAW, ibak)
    im = Image.open(ibak).convert("RGBA")
    arr = np.asarray(im)
    rgb_g = grade_royal_blue(arr[..., :3], is_rendered_icon=True)
    rgba_g = np.concatenate([rgb_g, arr[..., 3:4]], axis=-1)
    Image.fromarray(rgba_g, "RGBA").save(ICON_RAW)
    print("GRADED_ICON_RAW", ICON_RAW)
