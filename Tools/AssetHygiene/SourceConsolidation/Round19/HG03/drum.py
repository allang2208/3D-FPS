# G18Drum50Upgrade Scheme B step 2, explicitly supplied clean bezel only.
import sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter
def compose(source,ICON_OUT):
    ICON_RAW=source/'raw.png'
    ICON_OUT.mkdir(parents=True,exist_ok=False)
    rgba = Image.open(ICON_RAW).convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a_arr = arr[..., 3]
    mask = a_arr > 25

    # Crisp cold-steel gunsmith icon contrast grading (preserving blued-steel hue & warm brass/copper top round!)
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    if mask.any():
        p1, p995 = np.percentile(lum[mask], [1.0, 99.5])
        l_norm = np.clip((lum - p1) / max(1e-4, p995 - p1), 0.0, 1.0)
        l_out = np.clip(0.06 + (l_norm ** 1.15) * 0.88, 0.0, 1.0)
        scale = np.minimum(l_out / np.maximum(lum, 1e-4), 2.8)
        out_rgb = np.clip(rgb * scale[..., None], 0.0, 1.0)
    else:
        out_rgb = rgb

    styled = Image.fromarray(np.concatenate([np.clip(out_rgb * 255.0, 0, 255), a_arr[..., None]], axis=2).astype(np.uint8), "RGBA")
    ys, xs = np.nonzero(a_arr > 20)
    pad = 8
    crop = styled.crop((
        max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
        min(styled.width, int(xs.max()) + pad), min(styled.height, int(ys.max()) + pad),
    ))

    # 1) Clean 1024x1024 Unframed Transparent Icon
    raw_1024 = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sc_r = min(840.0 / crop.width, 880.0 / crop.height)
    rw, rh = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    fit_r = crop.resize((rw, rh), Image.Resampling.LANCZOS)
    raw_1024.paste(fit_r, ((1024 - rw) // 2, (1024 - rh) // 2), fit_r)
    raw_1024.save(ICON_OUT / "ue_g18_magazine_g18_drum_50_unframed.png")

    # 2) Framed Riveted Steel Medallion using 100% CLEAN outer bezel (reargrip_phantom_reargrip.png has ZERO bezel overlap!)
    tpl = Image.open(source/'bezel.png').convert('RGBA')
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    # Clean dark brushed gunmetal backing plate inside medallion ring
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.30) * 2.2 + np.sin((xx - yy) * 0.11) * 1.4
    plate = np.zeros((H, W, 4), dtype=np.float32)
    base_lum = 20.0 + (1.0 - t_rad ** 1.45) * 28.0 + diag
    plate[..., 0] = np.clip(base_lum * 0.96, 10, 56)
    plate[..., 1] = np.clip(base_lum * 1.00, 12, 60)
    plate[..., 2] = np.clip(base_lum * 1.06, 14, 66)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")

    # Fit COMPLETE new blued-steel drum (including full feed tower & exposed top 9mm round!) cleanly inside medallion
    sc_m = min((W * 0.64) / crop.width, (H * 0.72) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    fit_m = crop.resize((mw, mh), Image.Resampling.LANCZOS)
    px = (W - mw) // 2 + int(W * 0.008)
    py = (H - mh) // 2 + int(H * 0.006)

    alpha_m = fit_m.split()[3]
    glow = Image.new("RGBA", fit_m.size, (195, 215, 240, 100))
    glow.putalpha(alpha_m.point(lambda v: int(v * 0.30)))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=22))
    shadow = Image.new("RGBA", fit_m.size, (0, 0, 0, 235))
    shadow.putalpha(alpha_m.point(lambda v: int(v * 0.78)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=18))

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.paste(glow,   (px, py), glow)
    layer.paste(shadow, (px + 6, py + 16), shadow)
    layer.paste(fit_m,  (px, py), fit_m)

    final_framed = Image.alpha_composite(med_im, layer)
    out_prod = ICON_OUT / "ue_g18_magazine_g18_drum_50.png"
    final_framed.save(out_prod)

compose(*map(Path,sys.argv[1:]))
