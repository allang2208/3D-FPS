"""Generate crisp 2K Soviet PKM detail textures (markings, sight scale, 4BO box stencil, AG-4S Bakelite checkering)."""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Textures"
os.makedirs(OUT_DIR, exist_ok=True)


def load_font(candidates, size):
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


FONT_BOLD = [
    r"C:\Windows\Fonts\bahnschrift.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\courbd.ttf",
]
FONT_MONO = [
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\courbd.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]
FONT_STENCIL = [
    r"C:\Windows\Fonts\impact.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\bahnschrift.ttf",
]


def add_wear_noise(alpha_arr, seed=42, scratch_count=60, wear_strength=0.35):
    """Apply subtle realistic scratches and edge breakup to painted/stamped alpha."""
    rng = np.random.default_rng(seed)
    h, w = alpha_arr.shape
    # Multi-scale mottled paint wear
    low = rng.random((max(4, h // 32), max(4, w // 32))).astype(np.float32)
    low_img = Image.fromarray((low * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    low_f = np.asarray(low_img, dtype=np.float32) / 255.0

    mid = rng.random((max(8, h // 8), max(8, w // 8))).astype(np.float32)
    mid_img = Image.fromarray((mid * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    mid_f = np.asarray(mid_img, dtype=np.float32) / 255.0

    fine = rng.random((h, w)).astype(np.float32)
    wear = 0.55 * low_f + 0.30 * mid_f + 0.15 * fine
    mask = np.clip((wear - (wear_strength * 0.65)) / (1.0 - wear_strength * 0.55), 0.15, 1.0)
    out = alpha_arr * mask

    # Add directional scratch lines cutting through paint
    scratch_img = Image.new("L", (w, h), 255)
    sd = ImageDraw.Draw(scratch_img)
    for _ in range(scratch_count):
        x0 = int(rng.integers(0, w))
        y0 = int(rng.integers(0, h))
        ang = rng.uniform(-0.35, 0.35) + (0.0 if rng.random() < 0.7 else math.pi * 0.5)
        length = rng.uniform(w * 0.04, w * 0.25)
        x1 = int(x0 + math.cos(ang) * length)
        y1 = int(y0 + math.sin(ang) * length)
        lw = int(rng.integers(1, max(2, w // 350)))
        val = int(rng.integers(20, 140))
        sd.line([(x0, y0), (x1, y1)], fill=val, width=lw)
    scratch_f = np.asarray(scratch_img, dtype=np.float32) / 255.0
    return np.clip(out * scratch_f, 0.0, 1.0)


def make_receiver_markings():
    """Port-side Soviet cold-stamped arsenal markings: ZiD logo + ПКМ 1974 № АБ-4812 + 7,62x54."""
    W, H = 2048, 1024
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)

    # 1. ZiD (Kovrov Degtyaryov Plant) Arsenal Arrow-in-Oval/Shield Proof Mark (left side)
    cx, cy = 285, 420
    rx, ry = 130, 155
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=245, width=18)
    d.ellipse([cx - rx + 26, cy - ry + 26, cx + rx - 26, cy + ry - 26], outline=190, width=8)
    # Arrow pointing right/upward (classic Kovrov/Izhevsk style stylized arrow-triangle)
    tri = [(cx, cy - 115), (cx - 82, cy + 75), (cx + 82, cy + 75)]
    d.polygon(tri, outline=245, width=14)
    d.line([(cx, cy - 88), (cx, cy + 95)], fill=255, width=16)
    d.polygon([(cx, cy - 95), (cx - 28, cy - 42), (cx + 28, cy - 42)], fill=255)
    # Feather fins
    for dy in (42, 62, 80):
        d.line([(cx - 32, cy + dy + 14), (cx, cy + dy - 2), (cx + 32, cy + dy + 14)], fill=240, width=8)

    # 2. Main Soviet Stamped Designation: ПКМ  1974
    f_big = load_font(FONT_BOLD, 165)
    f_med = load_font(FONT_MONO, 128)
    f_sm = load_font(FONT_MONO, 78)

    d.text((485, 215), "ПКМ", fill=255, font=f_big)
    d.text((925, 240), "1974", fill=245, font=f_med)

    # Small inspection proof stamps (OTK diamond + star/circle)
    d.rectangle([1420, 255, 1530, 355], outline=220, width=10)
    d.text((1438, 272), "К", fill=230, font=load_font(FONT_BOLD, 68))
    d.ellipse([1575, 255, 1675, 355], outline=215, width=10)
    d.text((1598, 270), "П", fill=225, font=load_font(FONT_BOLD, 66))

    # 3. Serial Number & Caliber line
    d.text((490, 425), "№ АБ-4812", fill=250, font=f_med)
    d.text((495, 595), "7,62×54R   ЗИД", fill=220, font=f_sm)

    # Subtle framing stamp bar
    d.line([(485, 575), (1700, 575)], fill=150, width=6)

    # 4. Safety selector markings (for lower-rear cutout area if sampled, kept clean in bottom band)
    d.text((160, 770), "П", fill=255, font=load_font(FONT_BOLD, 140))
    d.text((420, 770), "О", fill=255, font=load_font(FONT_BOLD, 140))

    # Slightly soften edges to mimic cold-die stamping into 1.5mm steel
    arr = np.asarray(img.filter(ImageFilter.GaussianBlur(radius=1.2)), dtype=np.float32) / 255.0
    arr = add_wear_noise(arr, seed=101, scratch_count=45, wear_strength=0.22)

    # Save crisp RGBA (silver-grey worn metallic rim + alpha) and height mask
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[..., 0] = 205
    rgba[..., 1] = 208
    rgba[..., 2] = 214
    rgba[..., 3] = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, mode="RGBA").save(os.path.join(OUT_DIR, "pkm_receiver_markings.png"))
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="L").save(
        os.path.join(OUT_DIR, "pkm_receiver_markings_mask.png")
    )
    print("Saved pkm_receiver_markings.png")


def make_rear_sight_scale():
    """Soviet PKM tangent leaf sight scale: П, 1..15 (100m - 1500m) with fine tick marks."""
    W, H = 1024, 2048
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)

    # Center longitudinal channel slot line
    d.line([(W // 2, 120), (W // 2, H - 120)], fill=90, width=10)

    f_num = load_font(FONT_BOLD, 74)
    f_p = load_font(FONT_BOLD, 88)

    # Bottom (rear) -> Top (front): П at bottom, then 1..15 going upward
    marks = ["П"] + [str(i) for i in range(1, 16)]
    y_bot = H - 175
    y_top = 155
    for idx, label in enumerate(marks):
        t = idx / (len(marks) - 1)
        y = int(y_bot - t * (y_bot - y_top))
        if label == "П":
            d.line([(160, y), (430, y)], fill=250, width=12)
            d.line([(594, y), (864, y)], fill=250, width=12)
            d.text((W // 2 - 34, y - 48), "П", fill=255, font=f_p)
        else:
            num = int(label)
            is_left = (num % 2 == 1)
            if is_left:
                d.line([(330, y), (458, y)], fill=245, width=11)
                tx = 225 if num < 10 else 170
                d.text((tx, y - 40), label, fill=255, font=f_num)
            else:
                d.line([(566, y), (694, y)], fill=245, width=11)
                tx = 725 if num < 10 else 720
                d.text((tx, y - 40), label, fill=255, font=f_num)
            if idx < len(marks) - 1:
                y_mid = int(y - 0.5 * (y_bot - y_top) / (len(marks) - 1))
                d.line([(452, y_mid), (572, y_mid)], fill=190, width=7)

    arr = np.asarray(img.filter(ImageFilter.GaussianBlur(radius=0.8)), dtype=np.float32) / 255.0
    arr = add_wear_noise(arr, seed=202, scratch_count=30, wear_strength=0.18)

    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[..., 0] = 238
    rgba[..., 1] = 234
    rgba[..., 2] = 222
    rgba[..., 3] = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, mode="RGBA").save(os.path.join(OUT_DIR, "pkm_rear_sight_scale.png"))
    print("Saved pkm_rear_sight_scale.png")


def make_box_stencil():
    """Weathered Soviet military white/cream stencil for 100-round 4BO olive ammo box."""
    W, H = 2048, 1024
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)

    f_title = load_font(FONT_STENCIL, 210)
    f_sub = load_font(FONT_BOLD, 132)
    f_small = load_font(FONT_MONO, 84)

    # Top & bottom stencil accent bars
    d.rectangle([160, 135, 1888, 165], fill=235)
    d.rectangle([160, 860, 1888, 888], fill=225)

    # Main Soviet 7.62x54R LPS 100-round ammo box stencil
    d.text((210, 210), "7,62  ЛПС", fill=255, font=f_title)
    # Soviet steel-core silver-tip indicator stripe bar beside caliber
    d.rectangle([1470, 255, 1850, 310], fill=235)
    d.rectangle([1470, 340, 1850, 375], fill=200)

    d.text((215, 480), "100 ПАТР.   ПКМ", fill=248, font=f_sub)
    d.text((220, 680), "ПАРТ. В-04-74   З-Д 188", fill=215, font=f_small)

    # Add stencil bridge cuts (authentic thin gaps like cut brass/cardboard military stencil)
    for bx in (268, 420, 560, 880, 1070, 1240, 330, 690, 990, 1370, 1580):
        d.rectangle([bx, 200, bx + 11, 840], fill=0)

    # Heavy authentic field distress, scratches & chipped stencil paint
    arr = np.asarray(img.filter(ImageFilter.GaussianBlur(radius=1.4)), dtype=np.float32) / 255.0
    arr = add_wear_noise(arr, seed=303, scratch_count=130, wear_strength=0.42)

    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    # Slightly yellowed Soviet off-white ordnance stencil paint
    rgba[..., 0] = 232
    rgba[..., 1] = 224
    rgba[..., 2] = 196
    rgba[..., 3] = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, mode="RGBA").save(os.path.join(OUT_DIR, "pkm_box_stencil.png"))
    print("Saved pkm_box_stencil.png")


def make_box_side_stencil():
    """Compact vertical/square stencil for the +X right belt-feed wall & -X latch flank."""
    W, H = 1024, 1024
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)

    f_big = load_font(FONT_STENCIL, 195)
    f_med = load_font(FONT_BOLD, 125)
    f_sm = load_font(FONT_MONO, 76)

    d.rectangle([110, 160, 914, 188], fill=235)
    d.text((155, 225), "7,62 ЛПС", fill=255, font=f_big)
    d.text((190, 470), "100 ПАТР.", fill=245, font=f_med)
    d.text((240, 650), "ПКМ  74", fill=215, font=f_sm)
    d.rectangle([110, 790, 914, 816], fill=225)

    # Stencil bridge cuts
    for bx in (260, 490, 730):
        d.rectangle([bx, 180, bx + 10, 790], fill=0)

    arr = np.asarray(img.filter(ImageFilter.GaussianBlur(radius=1.3)), dtype=np.float32) / 255.0
    arr = add_wear_noise(arr, seed=404, scratch_count=90, wear_strength=0.40)

    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[..., 0] = 232
    rgba[..., 1] = 224
    rgba[..., 2] = 196
    rgba[..., 3] = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, mode="RGBA").save(os.path.join(OUT_DIR, "pkm_box_side_stencil.png"))
    print("Saved pkm_box_side_stencil.png")


def make_bakelite_checkering():
    """Crisp pyramidal 60-degree diamond checkering panel for Soviet AG-4S Bakelite grip."""
    W, H = 1024, 1024
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / W
    v = yy / H

    # Diamond coordinates tilted +/- 32 degrees (authentic Izhmash/ZiD AKM/PKM pitch)
    freq = 28.0
    a = (u * 0.85 + v * 1.15) * freq
    b = (u * 0.85 - v * 1.15) * freq
    da = np.abs((a % 1.0) - 0.5) * 2.0  # 0 at groove, 1 at ridge
    db = np.abs((b % 1.0) - 0.5) * 2.0
    # Crisp truncated pyramid (slight palm-worn flat crown)
    pyr = np.minimum(da, db)
    pyr = np.clip(pyr * 1.35, 0.0, 1.0)
    pyr = np.power(pyr, 0.72)

    # Smooth rounded-rectangle border panel mask (leaves smooth molded Bakelite border around perimeter)
    # Border margin: u in [0.14, 0.86], v in [0.10, 0.90]
    du = np.maximum(0.0, np.abs(u - 0.5) - 0.31)
    dv = np.maximum(0.0, np.abs(v - 0.5) - 0.36)
    dist = np.sqrt(du * du + dv * dv)
    panel = np.clip(1.0 - (dist - 0.03) / 0.035, 0.0, 1.0)
    # Recessed border groove right around checkering panel
    groove = np.exp(-((dist - 0.048) / 0.012) ** 2) * 0.65

    # Combine: outside panel = smooth 0.85 height, groove dips to 0.25, inside = diamond checkering 0.08..0.95
    height = 0.85 * (1.0 - panel) + (0.08 + 0.87 * pyr) * panel - groove
    height = np.clip(height, 0.0, 1.0)

    Image.fromarray((height * 255.0).astype(np.uint8), mode="L").save(
        os.path.join(OUT_DIR, "pkm_bakelite_checkering.png")
    )
    print("Saved pkm_bakelite_checkering.png")


if __name__ == "__main__":
    make_receiver_markings()
    make_rear_sight_scale()
    make_box_stencil()
    make_box_side_stencil()
    make_bakelite_checkering()
    print("ALL_PKM_DETAIL_MAPS_DONE")
