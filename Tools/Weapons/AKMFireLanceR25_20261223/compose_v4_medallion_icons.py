"""Composite V4 Ember Railgun Gunsmith Medallion Icons (512x512 & 1254x1254 FramedFirearms)."""
import math
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJ = Path(r"D:\FPS3D\FPSGAME")
CUTOUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\V4_EmberRailgun_Cutout_RGBA.png")
FRAMED_DST = PROJ / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\ue_akm_receiver_iron_sturgeon_red_ridge.png"
BASE_DST   = PROJ / r"Content\ColdSteelData\AttachmentIcons20260913\ue_akm_receiver_iron_sturgeon_red_ridge.png"
ART_PREVIEW = Path(r"C:\Users\allan\.gemini\antigravity\brain\a4a9cc7d-522b-4e36-b2aa-889f2757e800\V4_EmberRailgun_Gunsmith_Medallion.png")

assert CUTOUT.exists(), f"Missing cutout: {CUTOUT}"
assert FRAMED_DST.exists(), f"Missing existing framed icon: {FRAMED_DST}"

# Load & tight-crop RGBA cutout
cut = Image.open(CUTOUT).convert("RGBA")
bbox = cut.getbbox()
assert bbox is not None
cut = cut.crop(bbox)

# 1. Update 512x512 unframed Gunsmith icon (transparent background, crisp drop shadow)
base_sz = Image.open(BASE_DST).size if BASE_DST.exists() else (512, 512)
W5, H5 = base_sz
scale5 = min((W5 * 0.90) / cut.width, (H5 * 0.72) / cut.height)
nw5, nh5 = max(1, int(round(cut.width * scale5))), max(1, int(round(cut.height * scale5)))
cut5 = cut.resize((nw5, nh5), Image.Resampling.LANCZOS)
canvas5 = Image.new("RGBA", (W5, H5), (0, 0, 0, 0))
sh5 = Image.new("RGBA", (W5, H5), (0, 0, 0, 0))
ox5, oy5 = (W5 - nw5) // 2, (H5 - nh5) // 2
sh5.paste((0, 0, 0, 175), (ox5, oy5 + 6), cut5.getchannel("A"))
sh5 = sh5.filter(ImageFilter.GaussianBlur(radius=6))
canvas5.alpha_composite(sh5)
canvas5.alpha_composite(cut5, (ox5, oy5))
canvas5.save(BASE_DST)
print(f"SAVED_BASE_MEDALLION: {BASE_DST} ({W5}x{H5})")

# 2. Update 1254x1254 FramedFirearms Medallion preserving exact outer steel riveted ring!
orig_framed = Image.open(FRAMED_DST).convert("RGBA")
W, H = orig_framed.size
cx, cy = W * 0.5, H * 0.5
yy, xx = np.mgrid[0:H, 0:W]
rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
inner_r = min(W, H) * 0.392  # cleanly inside steel bevel ring!

# Deep crimson-charcoal diagonal carbon weave medallion disc + subtle warm furnace radial glow
diag = ((xx + yy) % 14) < 6
rad_t = np.clip(1.0 - rr / (inner_r * 1.05), 0.0, 1.0)
disc = np.zeros((H, W, 4), dtype=np.uint8)
base_r = (36.0 + 48.0 * (rad_t ** 1.45)) * np.where(diag, 1.06, 0.92)
base_g = (11.0 + 11.0 * (rad_t ** 1.70)) * np.where(diag, 1.06, 0.92)
base_b = (14.0 + 13.0 * (rad_t ** 1.70)) * np.where(diag, 1.06, 0.92)
# Soft vignette near inner ring rim
vig = np.clip(1.0 - 0.52 * np.clip((rr - inner_r * 0.72) / (inner_r * 0.28), 0.0, 1.0) ** 1.6, 0.40, 1.0)
disc[:, :, 0] = np.clip(base_r * vig, 0, 255).astype(np.uint8)
disc[:, :, 1] = np.clip(base_g * vig, 0, 255).astype(np.uint8)
disc[:, :, 2] = np.clip(base_b * vig, 0, 255).astype(np.uint8)
alpha_disc = np.clip((inner_r - rr) * 0.65 + 0.5, 0.0, 1.0)
disc[:, :, 3] = np.clip(alpha_disc * 255.0, 0, 255).astype(np.uint8)

composed = orig_framed.copy()
composed.alpha_composite(Image.fromarray(disc, mode="RGBA"))

# Scale & center V4 Ember Railgun cutout cleanly inside inner medallion circle with crimson shadow
scale_f = min((inner_r * 1.78) / cut.width, (inner_r * 1.10) / cut.height)
nwf, nhf = max(1, int(round(cut.width * scale_f))), max(1, int(round(cut.height * scale_f)))
cutf = cut.resize((nwf, nhf), Image.Resampling.LANCZOS)
oxf, oyf = int(round(cx - nwf * 0.5)), int(round(cy - nhf * 0.5))

shf = Image.new("RGBA", (W, H), (0, 0, 0, 0))
shf.paste((0, 0, 0, 210), (oxf, oyf + 16), cutf.getchannel("A"))
shf = shf.filter(ImageFilter.GaussianBlur(radius=14))
composed.alpha_composite(shf)
composed.alpha_composite(cutf, (oxf, oyf))

# Restore crisp steel ring bevel cleanly on top for rr >= inner_r - 2
ring_mask = Image.fromarray(np.clip((rr - (inner_r - 2.0)) * 0.5, 0.0, 1.0).astype(np.float32) * 255.0).convert("L")
composed.paste(orig_framed, (0, 0), ring_mask)

composed.save(FRAMED_DST)
shutil.copy2(FRAMED_DST, ART_PREVIEW)
print(f"SAVED_FRAMED_MEDALLION: {FRAMED_DST} ({W}x{H}) -> {ART_PREVIEW}")
