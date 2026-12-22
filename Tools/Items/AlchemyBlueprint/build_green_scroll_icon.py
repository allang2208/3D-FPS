"""Generate pixel-exact 512x1024 green-cord alchemy blueprint icon matching WovenScroll family."""
import os
import numpy as np
from PIL import Image

P_GOLD = r'd:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\WovenScroll\mod_blueprint_special.png'
P_RED  = r'd:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\WovenScroll\mod_blueprint_legendary.png'
P_IVO  = r'd:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\equipment_craft_plan.png'
P_BLU  = r'd:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\WovenScroll\magic_scroll_realistic_v1.png'

# Linear CordColor matching UE5 /Game/Items/MagicScroll/Woven/MI_AlchemyGreen
# Antique botanical apothecary green matching the dyed-hemp value/saturation of MI_DesignGold & MI_DesignRed
CORD_COLOR_GREEN = np.array([0.042, 0.255, 0.068], dtype=np.float32)


def load_lin(path):
    arr = np.array(Image.open(path).convert('RGBA'), dtype=np.float32) / 255.0
    rgb = arr[..., :3]
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return lin, arr[..., 3]


def lin2srgb(lin):
    lin = np.clip(lin, 0.0, 1.0)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * (lin ** (1.0 / 2.4)) - 0.055)


def main():
    lg, ag = load_lin(P_GOLD)
    lr, ar = load_lin(P_RED)
    li, ai = load_lin(P_IVO)
    lb, ab = load_lin(P_BLU)

    c_ivo = np.array([0.730, 0.759, 0.780], dtype=np.float32)
    c_gol = np.array([0.756, 0.412, 0.042], dtype=np.float32)
    c_red = np.array([0.565, 0.023, 0.019], dtype=np.float32)
    c_blu = np.array([0.019, 0.134, 0.530], dtype=np.float32)

    h, w_img = li.shape[:2]
    yy = np.arange(h)[:, None]
    cord_band = (yy >= 420) & (yy <= 700)

    # Validate held-out accuracy on Gold predicted purely from Ivory + Red + EnchantBlue
    b_test = np.zeros_like(li)
    d_test = np.zeros_like(li)
    for ch in range(3):
        xs = np.array([c_ivo[ch], c_red[ch], c_blu[ch]], dtype=np.float32)
        ys = np.stack([li[..., ch], lr[..., ch], lb[..., ch]], axis=0)
        xm = xs.mean()
        ym = ys.mean(axis=0)
        denom = ((xs - xm) ** 2).sum()
        d_test[..., ch] = ((xs[:, None, None] - xm) * (ys - ym[None])).sum(axis=0) / denom
        b_test[..., ch] = ym - d_test[..., ch] * xm

    pred_gold = b_test + d_test * c_gol[None, None, :]
    mask_core = cord_band & (np.max(np.abs(li - lr), axis=-1) > 0.03)
    err_srgb = np.abs(lin2srgb(pred_gold) - lin2srgb(lg))[mask_core]
    print(
        f'Held-out Gold prediction error on {int(mask_core.sum())} cord pixels: '
        f'median={np.median(err_srgb)*255:.2f}/255, p95={np.percentile(err_srgb,95)*255:.2f}/255'
    )

    # Full 4-point linear least-squares fit inside cord_band (Ivory, Gold, Red, Blue)
    b_fit = np.zeros_like(li)
    d_fit = np.zeros_like(li)
    for ch in range(3):
        xs = np.array([c_ivo[ch], c_gol[ch], c_red[ch], c_blu[ch]], dtype=np.float32)
        ys = np.stack([li[..., ch], lg[..., ch], lr[..., ch], lb[..., ch]], axis=0)
        xm = xs.mean()
        ym = ys.mean(axis=0)
        denom = ((xs - xm) ** 2).sum()
        d_fit[..., ch] = np.clip(((xs[:, None, None] - xm) * (ys - ym[None])).sum(axis=0) / denom, 0.0, 2.5)
        b_fit[..., ch] = ym - d_fit[..., ch] * xm

    diff_any = np.maximum(np.max(np.abs(li - lr), axis=-1), np.max(np.abs(li - lg), axis=-1))
    blend_w = np.clip((diff_any - 0.006) / 0.018, 0.0, 1.0) * cord_band.astype(np.float32)

    lin_grn = b_fit + d_fit * CORD_COLOR_GREEN[None, None, :]
    out_lin = li * (1.0 - blend_w[..., None]) + np.clip(lin_grn, 0.0, 1.0) * blend_w[..., None]
    out_srgb = np.round(lin2srgb(out_lin) * 255.0).astype(np.uint8)
    out_alpha = np.round(ai * 255.0).astype(np.uint8)
    out_rgba = np.dstack([out_srgb, out_alpha])

    out_dir = r'F:\FPSGAMEData\ArtProduction\SourceAssets\Items\MagicScroll\20261221-AlchemyGreen\Icons'
    os.makedirs(out_dir, exist_ok=True)
    src_icon = os.path.join(out_dir, 'alchemy_blueprint_green.png')
    live_icon = r'd:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\WovenScroll\alchemy_blueprint_green.png'
    Image.fromarray(out_rgba, 'RGBA').save(src_icon, optimize=True)
    Image.fromarray(out_rgba, 'RGBA').save(live_icon, optimize=True)
    print('Saved:', src_icon)
    print('Saved:', live_icon)

    qa_dir = r'F:\FPSGAMEData\ArtReviews\Items\AlchemyBlueprint_20261221'
    os.makedirs(qa_dir, exist_ok=True)
    imgs = [
        Image.open(P_IVO).convert('RGBA'),
        Image.open(P_GOLD).convert('RGBA'),
        Image.open(P_RED).convert('RGBA'),
        Image.fromarray(out_rgba, 'RGBA'),
    ]
    sheet = Image.new('RGBA', (512 * 4, 1024), (24, 26, 30, 255))
    for idx, im in enumerate(imgs):
        sheet.alpha_composite(im, (idx * 512, 0))
    qa_path = os.path.join(qa_dir, 'ScrollIcons_4Way_Compare.png')
    sheet.convert('RGB').save(qa_path, optimize=True)
    print('Saved QA sheet:', qa_path)


if __name__ == '__main__':
    main()
