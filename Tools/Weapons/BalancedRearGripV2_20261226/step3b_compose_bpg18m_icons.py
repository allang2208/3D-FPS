r"""BPG-18M Model R1 — Compose 1024x1024 Transparent & 1254x1254 Riveted Medallion Gunsmith Icons
matching `reargrip_phantom_reargrip.png` 1:1 (preserving warm tactical bronze index pin & nameplate accent bar!).
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Model_R1")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\BalancedRearGripV2_20261226\Model_R1")
REV_ROOT.mkdir(parents=True, exist_ok=True)

ICON_RAW  = PROD_ROOT / "IconsRaw" / "reargrip_balanced_reargrip_raw.png"
ICON_OUT  = PROD_ROOT / "IconsOut"
(ICON_OUT / "FramedFirearms").mkdir(parents=True, exist_ok=True)

GAME_FRAMED_DIR = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms"


def compose_bpg18m_icons():
    assert ICON_RAW.exists(), f"Missing Cycles raw icon: {ICON_RAW}"
    rgba = Image.open(ICON_RAW).convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a_arr = arr[..., 3]
    mask = a_arr > 25

    # Authentic dark tactical polymer contrast preserving metallic tungsten plate, laser text & anodized bronze pin!
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    if mask.any():
        p1, p995 = np.percentile(lum[mask], [1.0, 99.5])
        l_norm = np.clip((lum - p1) / max(1e-4, p995 - p1), 0.0, 1.0)
        # Preserve rich dark charcoal body (gamma 1.28) while letting specular rim & stainless Torx hit bright 0.90!
        l_out = np.clip(0.05 + (l_norm ** 1.28) * 0.85, 0.0, 1.0)
        scale = l_out / np.maximum(lum, 1e-4)
        warm_mask = np.clip((rgb[..., 0] - rgb[..., 2] - 0.045) * 7.5, 0.0, 1.0)[..., None]
        neutral_rgb = np.stack([l_out * 0.98, l_out * 1.00, l_out * 1.03], axis=2)
        color_rgb   = np.clip(rgb * np.minimum(scale * 1.15, 2.4)[..., None], 0.0, 1.0)
        out_rgb = neutral_rgb * (1.0 - warm_mask) + color_rgb * warm_mask
    else:
        out_rgb = rgb

    out_rgba = np.concatenate([np.clip(out_rgb * 255.0, 0, 255), a_arr[..., None]], axis=2).astype(np.uint8)
    styled = Image.fromarray(out_rgba, "RGBA")

    ys, xs = np.nonzero(a_arr > 20)
    pad = 8
    crop = styled.crop((
        max(0, int(xs.min()) - pad),
        max(0, int(ys.min()) - pad),
        min(styled.width,  int(xs.max()) + pad),
        min(styled.height, int(ys.max()) + pad),
    ))

    # 1) Unframed 1024x1024 transparent RGBA icon
    raw_1024 = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sc_r = min(840.0 / crop.width, 865.0 / crop.height)
    rw, rh = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    fit_raw = crop.resize((rw, rh), Image.Resampling.LANCZOS)
    raw_1024.paste(fit_raw, ((1024 - rw) // 2, (1024 - rh) // 2), fit_raw)
    out_unframed = ICON_OUT / "reargrip_balanced_reargrip.png"
    raw_1024.save(out_unframed)

    # 2) Framed 1254x1254 riveted steel medallion (cloned outer bezel from universal Phantom medallion!)
    tpl = Image.open(GAME_FRAMED_DIR / "reargrip_phantom_reargrip.png").convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.32) * 2.0 + np.sin((xx - yy) * 0.10) * 1.2
    plate = np.zeros((H, W, 4), dtype=np.float32)
    base_lum = 22.0 + (1.0 - t_rad ** 1.45) * 26.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.98, 12, 56)
    plate[..., 1] = np.clip(base_lum * 1.00, 13, 58)
    plate[..., 2] = np.clip(base_lum * 1.03, 14, 62)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")

    sc_m = min((inner_r * 1.56) / crop.width, (inner_r * 1.72) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - mw) // 2 + 4
    py = (H - mh) // 2 + 4

    alpha_m = fit_m.split()[3]
    glow = Image.new("RGBA", fit_m.size, (220, 226, 236, 95))
    glow.putalpha(alpha_m.point(lambda v: int(v * 0.28)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 225))
    shadow.putalpha(alpha_m.point(lambda v: int(v * 0.72)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=16))

    layer.paste(glow, (px, py), glow)
    layer.paste(shadow, (px, py + 14), shadow)
    layer.paste(fit_m, (px, py), fit_m)

    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")

    final_framed = Image.alpha_composite(med_im, layer_clipped)
    out_framed = ICON_OUT / "FramedFirearms" / "reargrip_balanced_reargrip.png"
    final_framed.save(out_framed)
    print("WROTE_BPG18M_ICONS:", out_unframed, "and", out_framed, flush=True)

    # 3) Side-by-side Icon Comparison Proof Sheet
    old_framed = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Backup_BeforeUpgrade_20261226\IconsFramed\reargrip_balanced_reargrip.png")
    if not old_framed.exists():
        old_framed = GAME_FRAMED_DIR / "reargrip_balanced_reargrip.png"
    cards = [
        (Image.open(old_framed).convert("RGBA"),                                               "OLD Balanced (Replacing)"),
        (Image.open(GAME_FRAMED_DIR / "reargrip_phantom_reargrip.png").convert("RGBA"),        "REF PHANTOM-SL"),
        (raw_1024,                                                                              "NEW BPG-18M (Unframed 1024)"),
        (final_framed,                                                                          "NEW BPG-18M (Framed 1254)"),
    ]
    S_card = 480; pad_c = 24
    sheet = Image.new("RGB", (S_card * 4 + pad_c * 5, S_card + 90), (20, 24, 30))
    dr = ImageDraw.Draw(sheet)
    try:
        ft = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 22)
    except Exception:
        ft = ImageFont.load_default()
    for i, (im, lbl) in enumerate(cards):
        x = pad_c + i * (S_card + pad_c); y = 58
        bg = Image.new("RGBA", (S_card, S_card), (28, 32, 40, 255))
        fg = im.resize((S_card, S_card), Image.Resampling.LANCZOS)
        sheet.paste(Image.alpha_composite(bg, fg).convert("RGB"), (x, y))
        dr.text((x + 8, 20), lbl, fill=(230, 236, 245), font=ft)
    comp_out = REV_ROOT / "Sheet_BPG18M_Icon_Comparison.png"
    sheet.save(comp_out)
    print("WROTE_BPG18M_ICON_COMP:", comp_out, flush=True)


if __name__ == "__main__":
    compose_bpg18m_icons()
