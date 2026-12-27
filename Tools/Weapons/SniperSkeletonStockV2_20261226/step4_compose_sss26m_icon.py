r"""SSS-26M Model R1 — Step 4:
1. Compose the Baked 4K LowPoly Pre-Import Proof Sheet (`SSS26M_ModelR1_Baked4K_Proof.png`)
2. Compose the 1254x1254 Riveted Steel Medallion Gunsmith Icon (`stock_sniper_skeleton_stock.png`) matching
   FPSGAME's exact riveted medallion frame + Before/After Icon Proof Sheet!
"""
import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT      = Path(r"D:\FPS3D\FPSGAME")
WORK_ROOT = ROOT / r"Work\SniperSkeletonStockV2_20261226\Model_R1"
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
ART_DIR   = Path(r"C:\Users\allan\.gemini\antigravity\brain\1474c8ab-abb3-46fa-98b3-332c270c02df\review_plates")
BK_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperSkeletonStockV2_20261226\Backup_BeforeUpgrade_20261226")
ICON_RAW  = PROD_ROOT / "IconsRaw" / "stock_sniper_skeleton_stock_raw.png"
ICON_OUT  = PROD_ROOT / "IconsOut" / "FramedFirearms"
for d in (REV_ROOT, ART_DIR, ICON_OUT):
    d.mkdir(parents=True, exist_ok=True)


def font(sz, b=False):
    for fp in (
        r"C:\Windows\Fonts\msyhbd.ttc" if b else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\arialbd.ttf" if b else r"C:\Windows\Fonts\arial.ttf",
    ):
        if Path(fp).exists(): return ImageFont.truetype(fp, sz)
    return ImageFont.load_default()


def compose_baked_proof():
    rdir = WORK_ROOT / "PreImportRenders"
    cw, ch, pad, cap, hdr = 900, 600, 18, 48, 80
    bg = Image.new("RGB", (2*cw+3*pad, hdr+2*(ch+cap)+3*pad), (242, 244, 247))
    dr = ImageDraw.Draw(bg)
    dr.text((pad, 14), "【Model R1 入库前 4K PBR 低模实烘验证】SSS-26M（15.5k 三角面 · 单套 4K BC/ORM/NormalDX）", fill=(20,24,30), font=font(25, True))
    dr.text((pad, 48), "验证实际烘焙低模 + 真实 4K 贴图：阳极磨白、0.15 mm 发丝划痕、9 阶钻石滚花法线、螺旋丝杆、透明激光刻字与颗粒橡胶", fill=(80,92,108), font=font(15, False))
    for i, (fn, lab) in enumerate([
        ("P01_Baked4K_Front34.png",        "烘焙低模 · 前左 3/4（4K 战损阳极 + 发丝划痕 + QD 扣环碰磨 + 低姿弧面托腮）"),
        ("P02_Baked4K_Rear34.png",         "烘焙低模 · 后右 3/4（6 孔斜纹减震托底 + 9 条外凸防滑筋 + 偏角刻度滑槽）"),
        ("P03_Baked4K_MacroCheekKnurl.png","烘焙低模高倍微距 1：9 阶钻石滚花法线 + 3D 螺旋丝杆 + 激光直刻 SSS-26M 铭牌"),
        ("P04_Baked4K_MacroLOPButtpad.png","烘焙低模高倍微距 2：LOP 滚花轮 + 青铜导杆刻度环 + 激光直刻 +15/0/-15 刻度"),
    ]):
        r, c = divmod(i, 2); px = pad + c*(cw+pad); py = hdr + pad + r*(ch+cap+pad)
        bg.paste(Image.open(rdir/fn).convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS), (px, py))
        dr.rectangle([px, py+ch, px+cw, py+ch+cap], fill=(255,255,255), outline=(210,216,224))
        dr.text((px+14, py+ch+12), lab, fill=(20,24,30), font=font(16, True))
    p1 = REV_ROOT / "SSS26M_ModelR1_Baked4K_Proof.png"
    bg.save(p1); shutil.copy2(p1, ART_DIR / p1.name)
    print("SAVED_BAKED_PROOF:", p1)


def compose_icon():
    assert ICON_RAW.exists(), f"Missing {ICON_RAW}"
    rgba = Image.open(ICON_RAW).convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a_arr = arr[..., 3]
    mask = a_arr > 25

    # Authentic crisp gunsmith metallic contrast matching existing riveted medallion icons (preserving warm bronze rings!)
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    if mask.any():
        p1, p995 = np.percentile(lum[mask], [1.0, 99.5])
        l_norm = np.clip((lum - p1) / max(1e-4, p995 - p1), 0.0, 1.0)
        l_out = np.clip(0.05 + (l_norm ** 1.24) * 0.88, 0.0, 1.0)
        scale = l_out / np.maximum(lum, 1e-4)
        warm_mask = np.clip((rgb[..., 0] - rgb[..., 2] - 0.040) * 7.5, 0.0, 1.0)[..., None]
        neutral_rgb = np.stack([l_out * 0.98, l_out * 1.00, l_out * 1.03], axis=2)
        color_rgb   = np.clip(rgb * np.minimum(scale * 1.18, 2.5)[..., None], 0.0, 1.0)
        out_rgb = neutral_rgb * (1.0 - warm_mask) + color_rgb * warm_mask
    else:
        out_rgb = rgb

    styled = Image.fromarray(np.concatenate([np.clip(out_rgb * 255.0, 0, 255), a_arr[..., None]], axis=2).astype(np.uint8), "RGBA")
    ys, xs = np.nonzero(a_arr > 20)
    pad = 8
    crop = styled.crop((max(0, int(xs.min())-pad), max(0, int(ys.min())-pad), min(styled.width, int(xs.max())+pad), min(styled.height, int(ys.max())+pad)))

    # Clone 100% clean un-overlapped riveted steel medallion frame from `reargrip_phantom_reargrip.png`!
    tpl_path = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\reargrip_phantom_reargrip.png"
    old_icon = Image.open(BK_DIR / "stock_sniper_skeleton_stock.png").convert("RGBA")
    tpl = Image.open(tpl_path).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx)**2 + (yy - cy)**2)
    inner_r = W * 0.378

    # Clean dark brushed-steel circular medallion backing matching original tone
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.30) * 2.2 + np.sin((xx - yy) * 0.11) * 1.3
    plate = np.zeros((H, W, 4), dtype=np.float32)
    base_lum = 21.0 + (1.0 - t_rad ** 1.45) * 24.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.98, 12, 54)
    plate[..., 1] = np.clip(base_lum * 1.00, 13, 56)
    plate[..., 2] = np.clip(base_lum * 1.03, 14, 60)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    med_im = Image.fromarray(np.clip(tpl_arr * (1.0 - inside_mask) + plate * inside_mask, 0, 255).astype(np.uint8), "RGBA")

    # Fit SSS-26M cleanly 100% inside circular medallion (zero rim clipping at buttpad toe!)
    sc_m = min((inner_r * 1.72) / crop.width, (inner_r * 1.42) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - mw) // 2 - 4
    py = (H - mh) // 2 + 2
    alpha_m = fit_m.split()[3]
    glow = Image.new("RGBA", fit_m.size, (220, 226, 236, 90))
    glow.putalpha(alpha_m.point(lambda v: int(v * 0.25)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=20))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 230))
    shadow.putalpha(alpha_m.point(lambda v: int(v * 0.78)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))

    layer.paste(glow,   (px, py), glow)
    layer.paste(shadow, (px, py + 16), shadow)
    layer.paste(fit_m,  (px, py), fit_m)
    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    final_framed = Image.alpha_composite(med_im, Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA"))

    out_framed = ICON_OUT / "stock_sniper_skeleton_stock.png"
    final_framed.save(out_framed)
    print("SAVED_ICON:", out_framed)

    # Before vs After Icon Comparison Proof
    cmp = Image.new("RGB", (1340, 740), (242, 244, 247))
    dr = ImageDraw.Draw(cmp)
    dr.text((20, 14), "骨架狙击枪托（stock_sniper_skeleton_stock）改造件图标更新对比", fill=(20,24,30), font=font(24, True))
    for i, (im_src, lab) in enumerate([(old_icon, "旧图标（粗糙 Meshy 骨架托）"), (final_framed, "新图标（SSS-26M 4K 战损全弧边实烘）")]):
        bx = 24 + i * 656; by = 68
        tile = Image.new("RGBA", (630, 630), (26, 30, 36, 255))
        rs = im_src.resize((600, 600), Image.Resampling.LANCZOS)
        tile.paste(rs, (15, 15), rs)
        cmp.paste(tile.convert("RGB"), (bx, by))
        dr.text((bx + 12, by + 638), lab, fill=(20,24,30), font=font(18, True))
    pc = REV_ROOT / "SSS26M_Icon_BeforeAfter.png"
    cmp.save(pc); shutil.copy2(pc, ART_DIR / pc.name)
    print("SAVED_ICON_COMPARE:", pc)


if __name__ == "__main__":
    compose_baked_proof()
    compose_icon()
