r"""PHANTOM-SL Model R1 — Mathematical 12-Weapon YZ/XZ Fit Overlay Verification & Gunsmith Icon Composer.

1. Overlays all 12 newly fitted PHANTOM-SL `.bin` meshes against EVERY probed host receiver (incl. legendary receivers)
   and outputs `Sheet1_PhantomSL_All12_YZ.png` & `Sheet1_PhantomSL_All12_XZ.png` to F: ArtReviews.
2. Composes crisp high-contrast Gunsmith icons (`1024x1024` transparent + `1254x1254` universal riveted steel medallion
   `FramedFirearms/reargrip_phantom_reargrip.png`) preserving subtle hard-anodized crimson inlay glint while harmonizing
   100% with universal firearm attachment medallions!
"""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT      = Path(r"D:\FPS3D\FPSGAME")
PROBE_DIR = ROOT / r"Work\StableRearGripReplace_20261214\probe"
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PhantomRearGripV2_20261224\Model_R1")
REV_ROOT.mkdir(parents=True, exist_ok=True)
MESH_DIR  = PROD_ROOT / "Meshes"
ICON_RAW  = PROD_ROOT / "IconsRaw" / "reargrip_phantom_reargrip_raw.png"
ICON_OUT  = PROD_ROOT / "IconsOut"
(ICON_OUT / "FramedFirearms").mkdir(parents=True, exist_ok=True)

GAME_ICON_DIR   = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"


def read_bin_verts(bin_path: Path):
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        co   = np.fromfile(f, dtype=np.float32, count=head["vertices"] * 3).reshape(-1, 3)
        tris = np.fromfile(f, dtype=np.int32,   count=head["triangles"] * 3).reshape(-1, 3)
        _    = np.fromfile(f, dtype=np.float32, count=head["triangles"] * 9)
        _    = np.fromfile(f, dtype=np.float32, count=head["triangles"] * 6)
        _    = np.fromfile(f, dtype=np.float32, count=head["triangles"] * 6)
        mids = np.fromfile(f, dtype=np.int32,   count=head["triangles"])
    return head, co, tris, mids


def plot_all12_overlays():
    manifest = json.loads((MESH_DIR / "manifest.json").read_text(encoding="utf-8"))
    items = {it["weapon"]: it for it in manifest["items"]}

    host_map = {
        "m4a1": ["factory", "frost", "energy"],
        "hk416": ["factory", "silenthunter"],
        "m16a2": ["factory"],
        "m24_skeleton": ["receiver_stock"],
        "akm": ["factory", "blackfalcon"],
        "a762": ["factory", "emrail"],
        "saiga12k": ["factory"],
        "qbz191": ["factory"],
        "pkm": ["factory"],
        "lmg201": ["factory"],
        "m249": ["factory"],
        "super90": ["factory"],
    }
    order = [
        "m4a1", "hk416", "m16a2", "m24_skeleton",
        "akm", "a762", "saiga12k", "qbz191",
        "pkm", "lmg201", "m249", "super90",
    ]

    s90_if_pts = []
    s90_obj = PROBE_DIR / "interfaces" / "super90_interface.obj"
    if s90_obj.exists():
        for ln in s90_obj.read_text(encoding="utf-8").splitlines():
            if ln.startswith("v "):
                _, x, y, z = ln.split()
                if float(z) >= -82.31:
                    s90_if_pts.append((float(x), float(y), float(z)))
    s90_if = np.array(s90_if_pts, dtype=np.float32) if s90_if_pts else np.zeros((0, 3), np.float32)

    fig_yz, axes_yz = plt.subplots(3, 4, figsize=(22, 16), facecolor="#10141b")
    fig_xz, axes_xz = plt.subplots(3, 4, figsize=(22, 16), facecolor="#10141b")

    for idx, w in enumerate(order):
        r, c = divmod(idx, 4)
        it = items[w]
        head, co, tris, mids = read_bin_verts(MESH_DIR / it["file"])
        v_hw = np.unique(tris[mids == 1].ravel()) if np.any(mids == 1) else np.array([], dtype=np.int32)
        v_bd = np.unique(tris[mids == 0].ravel())

        xc = 0.5 * (co[:, 0].min() + co[:, 0].max())
        yc = 0.5 * (co[:, 1].min() + co[:, 1].max())
        zmin, zmax = co[:, 2].min(), co[:, 2].max()

        old_f = PROBE_DIR / f"{w}_old.f32"
        old = np.fromfile(old_f, dtype=np.float32).reshape(-1, 3) if old_f.exists() else np.zeros((0, 3), np.float32)

        ax = axes_yz[r, c]
        ax.set_facecolor("#161b24")
        if len(old):
            og = old[::max(1, len(old) // 2500)]
            ax.scatter(og[:, 1], og[:, 2], s=0.8, alpha=0.18, c="#8892a4", label="hand_ref")
        for hname in host_map[w]:
            hf = PROBE_DIR / f"{w}_host_{hname}.f32"
            if not hf.exists():
                continue
            h = np.fromfile(hf, dtype=np.float32).reshape(-1, 3)
            hs = h[(np.abs(h[:, 0] - xc) < 1.9) & (h[:, 2] >= zmin - 1.0) & (h[:, 2] <= zmax + 4.5) & (np.abs(h[:, 1] - yc) < 9.5)]
            if len(hs) > 7000:
                hs = hs[::max(1, len(hs) // 7000)]
            ax.scatter(hs[:, 1], hs[:, 2], s=1.4, alpha=0.55, label=f"host:{hname}")
        if w == "super90" and len(s90_if):
            ax.scatter(s90_if[:, 1], s90_if[:, 2], s=1.6, alpha=0.75, c="#f5c542", label="S90_NativeIF")
        ax.scatter(co[v_bd, 1], co[v_bd, 2], s=1.5, alpha=0.75, c="#38e8ff", label="PHANTOM-SL")
        if len(v_hw):
            ax.scatter(co[v_hw, 1], co[v_hw, 2], s=2.2, alpha=0.90, c="#ff7b38", label="Collar")
        ax.set_aspect("equal")
        ax.set_title(f"{w} YZ | tris={head['triangles']} | Y=[{co[:,1].min():.2f},{co[:,1].max():.2f}] Z=[{zmin:.2f},{zmax:.2f}]", color="white", fontsize=8.8)
        ax.tick_params(colors="#aaa", labelsize=7)
        ax.grid(True, alpha=0.15)
        ax.legend(fontsize=6, loc="lower right")

        ax2 = axes_xz[r, c]
        ax2.set_facecolor("#161b24")
        for hname in host_map[w]:
            hf = PROBE_DIR / f"{w}_host_{hname}.f32"
            if not hf.exists():
                continue
            h = np.fromfile(hf, dtype=np.float32).reshape(-1, 3)
            hs = h[(h[:, 1] >= co[:, 1].min() - 0.5) & (h[:, 1] <= co[:, 1].max() + 0.5) & (h[:, 2] >= zmax - 6.0) & (h[:, 2] <= zmax + 3.5)]
            if len(hs) > 7000:
                hs = hs[::max(1, len(hs) // 7000)]
            ax2.scatter(hs[:, 0], hs[:, 2], s=1.4, alpha=0.50, label=f"host:{hname}")
        if w == "super90" and len(s90_if):
            ax2.scatter(s90_if[:, 0], s90_if[:, 2], s=1.6, alpha=0.75, c="#f5c542", label="S90_NativeIF")
        ax2.scatter(co[v_bd, 0], co[v_bd, 2], s=1.4, alpha=0.75, c="#38e8ff", label="PHANTOM-SL")
        if len(v_hw):
            ax2.scatter(co[v_hw, 0], co[v_hw, 2], s=2.2, alpha=0.90, c="#ff7b38", label="Collar")
        ax2.set_aspect("equal")
        ax2.set_xlim(xc - 3.6, xc + 3.6)
        ax2.set_title(f"{w} XZ | W={co[:,0].max()-co[:,0].min():.2f}cm | X=[{co[:,0].min():.2f},{co[:,0].max():.2f}]", color="white", fontsize=9.0)
        ax2.tick_params(colors="#aaa", labelsize=7)
        ax2.grid(True, alpha=0.15)
        ax2.legend(fontsize=6, loc="lower right")

        if w == "akm":
            print(f"  [AKM_RAKE_CHECK] Y=[{co[:,1].min():.3f}, {co[:,1].max():.3f}] Z=[{zmin:.3f}, {zmax:.3f}] (expected Y_min in [-9.95, -9.20])", flush=True)

    fig_yz.tight_layout()
    out_yz = REV_ROOT / "Sheet1_PhantomSL_All12_YZ.png"
    fig_yz.savefig(out_yz, dpi=150)
    plt.close(fig_yz)

    fig_xz.tight_layout()
    out_xz = REV_ROOT / "Sheet1_PhantomSL_All12_XZ.png"
    fig_xz.savefig(out_xz, dpi=150)
    plt.close(fig_xz)
    print("WROTE_OVERLAYS:", out_yz, "and", out_xz, flush=True)


def compose_phantom_icons():
    """Compose crisp 1024x1024 transparent + 1254x1254 riveted medallion Gunsmith icons for PHANTOM-SL!"""
    if not ICON_RAW.exists():
        raise FileNotFoundError(f"Missing Cycles raw icon: {ICON_RAW}")

    rgba = Image.open(ICON_RAW).convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a_arr = arr[..., 3]
    mask = a_arr > 25

    # Crisp tactical contrast stretch preserving the tiny ruby-red anodized witness pin accent!
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    if mask.any():
        p2, p98 = np.percentile(lum[mask], [2, 98])
        l_norm = np.clip((lum - p2) / max(1e-4, p98 - p2), 0.0, 1.0)
        l_out = np.clip(0.08 + (l_norm ** 1.06) * 0.88, 0.0, 1.0)
        scale = l_out / np.maximum(lum, 1e-4)
        # Keep metallic gunmetal neutral while letting red witness pin shine tastefully
        red_mask = np.clip((rgb[..., 0] - np.maximum(rgb[..., 1], rgb[..., 2]) - 0.08) * 6.0, 0.0, 1.0)[..., None]
        neutral_rgb = np.stack([l_out * 0.99, l_out * 1.00, l_out * 1.02], axis=2)
        color_rgb   = np.clip(rgb * np.minimum(scale, 2.2)[..., None], 0.0, 1.0)
        out_rgb = neutral_rgb * (1.0 - red_mask) + color_rgb * red_mask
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
    out_unframed = ICON_OUT / "reargrip_phantom_reargrip.png"
    raw_1024.save(out_unframed)

    # 2) Framed 1254x1254 riveted steel medallion (matching existing universal attachment medallions 1:1!)
    tpl = Image.open(GAME_FRAMED_DIR / "reargrip_balanced_reargrip.png").convert("RGBA")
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
    px = (W - mw) // 2 + 6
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
    out_framed = ICON_OUT / "FramedFirearms" / "reargrip_phantom_reargrip.png"
    final_framed.save(out_framed)
    print("WROTE_ICONS:", out_unframed, "and", out_framed, flush=True)

    # 3) Side-by-side Icon Comparison Proof Sheet
    cards = [
        (Image.open(GAME_FRAMED_DIR / "reargrip_phantom_reargrip.png").convert("RGBA"),  "OLD Phantom (Replacing)"),
        (Image.open(GAME_FRAMED_DIR / "reargrip_stable_antislip_reargrip.png").convert("RGBA"), "REF Stable V2"),
        (raw_1024,     "NEW PHANTOM-SL (Unframed 1024)"),
        (final_framed, "NEW PHANTOM-SL (Framed 1254)"),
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
    comp_out = REV_ROOT / "Sheet1B_PhantomSL_Icon_Comparison.png"
    sheet.save(comp_out)
    print("WROTE_ICON_COMP:", comp_out, flush=True)


if __name__ == "__main__":
    plot_all12_overlays()
    compose_phantom_icons()
