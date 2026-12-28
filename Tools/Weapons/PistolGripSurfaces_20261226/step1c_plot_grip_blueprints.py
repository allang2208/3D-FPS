"""Plot exact 2D side-view (Y, Z) and cross-section (X, Y) CAD blueprints of all 7 grip hosts & old surfaces!"""
import struct, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REF = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\RefTruth")
OUT = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PistolGripSurfaces_20261226\CAD_Blueprints_All7_Grips.png")


def load_bin(name: str):
    data = (REF / name).read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    off = 8
    verts = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=off).reshape(nv, 3).copy()
    off += nv * 12
    tris = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=off).reshape(nt, 3).copy()
    return verts, tris


SPECS = [
    ("01. M1911 (host_m1911 + old_m1911_surf)",          "host_m1911.bin",       "old_m1911_surf.bin"),
    ("02. G18 (host_g18 + old_g18_surf)",                "host_g18.bin",         "old_g18_surf.bin"),
    ("03. Pit Viper 2011 (host_pv2011 + old_pv_surf)",   "host_pv2011.bin",      "old_pv2011_surf.bin"),
    ("04. Pit Viper VIP (host_pv2011 + old_pv_vip)",     "host_pv2011.bin",      "old_pv2011_vip.bin"),
    ("05. RSH-12 Factory (host_rsh12 + old_rsh_surf)",   "host_rsh12.bin",       "old_rsh12_surf.bin"),
    ("06. RSH-12 Heavy (host_heavy + old_heavy_surf)",   "host_rsh12_heavy.bin", "old_rsh12_heavy_surf.bin"),
    ("07. RSH-12 QuickDraw (host_qd + old_qd_surf)",     "host_rsh12_qd.bin",    "old_rsh12_qd_surf.bin"),
]

W, H = 2400, 1400
img = Image.new("RGB", (W, H), (18, 22, 28))
draw = ImageDraw.Draw(img)
try:
    ft = ImageFont.truetype("arialbd.ttf", 16)
    fs = ImageFont.truetype("consola.ttf", 13)
except Exception:
    ft = fs = ImageFont.load_default()

cw, ch = 580, 660
for idx, (title, hfn, sfn) in enumerate(SPECS):
    row, col = divmod(idx, 4)
    ox = 16 + col * (cw + 16)
    oy = 20 + row * (ch + 20)
    draw.rectangle([ox, oy, ox + cw, oy + ch], fill=(24, 30, 38), outline=(55, 68, 86))
    draw.text((ox + 10, oy + 8), title, fill=(235, 242, 250), font=ft)

    sv, st = load_bin(sfn)
    hv, ht = load_bin(hfn)
    xc = 0.5 * (sv[:, 0].min() + sv[:, 0].max())
    # Filter host vertices near the grip (+-3.5 cm in Y/Z, +-2.5 cm in X around surface)
    bmin = sv.min(axis=0) - np.array([1.2, 2.8, 2.5])
    bmax = sv.max(axis=0) + np.array([1.2, 2.8, 3.2])
    # Also exclude arms (arms are far in X, already excluded by +-1.2cm X around grip!)
    hmask = np.all((hv >= bmin) & (hv <= bmax), axis=1)
    hp = hv[hmask]

    # Map (Y, Z) -> pixel box inside [ox+20..ox+cw-20, oy+36..oy+ch-60]
    all_y = np.concatenate([hp[:, 1], sv[:, 1]]) if len(hp) else sv[:, 1]
    all_z = np.concatenate([hp[:, 2], sv[:, 2]]) if len(hp) else sv[:, 2]
    yc = 0.5 * (all_y.min() + all_y.max())
    zc = 0.5 * (all_z.min() + all_z.max())
    span = max(all_y.max() - all_y.min(), all_z.max() - all_z.min(), 4.0) * 1.08
    px_box = min(cw - 40, ch - 96)
    scale = px_box / span
    cx_p = ox + cw * 0.5
    cy_p = oy + 36 + (ch - 96) * 0.5

    def to_px(y, z):
        return (int(cx_p + (y - yc) * scale), int(cy_p - (z - zc) * scale))

    # 1 cm grid
    for gy in range(int(math.floor(all_y.min())), int(math.ceil(all_y.max())) + 1):
        p0, p1 = to_px(gy, all_z.min()), to_px(gy, all_z.max())
        draw.line([p0, p1], fill=(34, 42, 54), width=1)
    for gz in range(int(math.floor(all_z.min())), int(math.ceil(all_z.max())) + 1):
        p0, p1 = to_px(all_y.min(), gz), to_px(all_y.max(), gz)
        draw.line([p0, p1], fill=(34, 42, 54), width=1)

    # Plot host vertices (+X side in blue-grey)
    hp_pos = hp[hp[:, 0] >= xc]
    for pt in hp_pos[::max(1, len(hp_pos) // 8000)]:
        px, py = to_px(pt[1], pt[2])
        if ox < px < ox + cw and oy < py < oy + ch:
            img.putpixel((px, py), (90, 120, 155))

    # Plot old surface vertices (+X side in orange/yellow)
    sp_pos = sv[sv[:, 0] >= xc]
    for pt in sp_pos:
        px, py = to_px(pt[1], pt[2])
        if ox < px < ox + cw and oy < py < oy + ch:
            img.putpixel((px, py), (250, 175, 55))

    # Measure true grip axis from +X side of old surface (side faces only: |x - xc| > 0.65 * hw!)
    hw = 0.5 * (sv[:, 0].max() - sv[:, 0].min())
    side_pts = sp_pos[(sp_pos[:, 0] - xc) > hw * 0.55]
    if len(side_pts) < 20:
        side_pts = sp_pos
    # Fit front & rear lines across middle 50% of Z
    z0, z1 = np.percentile(side_pts[:, 2], [22, 78])
    zs, yf, yr = [], [], []
    for k in range(10):
        za = z0 + (z1 - z0) * k / 10.0
        zb = z0 + (z1 - z0) * (k + 1) / 10.0
        m = (side_pts[:, 2] >= za) & (side_pts[:, 2] <= zb)
        if m.sum() >= 5:
            zs.append(0.5 * (za + zb))
            yf.append(float(np.percentile(side_pts[m, 1], 97)))
            yr.append(float(np.percentile(side_pts[m, 1], 3)))
    if len(zs) >= 3:
        mf, bf = np.polyfit(zs, yf, 1)
        mr, br = np.polyfit(zs, yr, 1)
        mm = 0.5 * (mf + mr)
        bm = 0.5 * (bf + br)
        # Draw green front/rear tangent lines & bright cyan centerline!
        za_d, zb_d = float(sv[:, 2].min()), float(sv[:, 2].max())
        draw.line([to_px(mf * za_d + bf, za_d), to_px(mf * zb_d + bf, zb_d)], fill=(60, 235, 130), width=2)
        draw.line([to_px(mr * za_d + br, za_d), to_px(mr * zb_d + br, zb_d)], fill=(60, 235, 130), width=2)
        draw.line([to_px(mm * za_d + bm, za_d), to_px(mm * zb_d + bm, zb_d)], fill=(70, 220, 255), width=2)
        af = math.degrees(math.atan(mf))
        ar = math.degrees(math.atan(mr))
        am = math.degrees(math.atan(mm))
        info_txt = f"Xc={xc:.3f} hw={hw:.3f}cm | F={af:+.1f}deg R={ar:+.1f}deg Mid={am:+.1f}deg"
        info2 = f"Y=[{sv[:,1].min():.2f},{sv[:,1].max():.2f}] Z=[{sv[:,2].min():.2f},{sv[:,2].max():.2f}]"
        print(f"{title:50s} | {info_txt} | {info2}")
        draw.text((ox + 10, oy + ch - 46), info_txt, fill=(130, 235, 180), font=fs)
        draw.text((ox + 10, oy + ch - 26), info2, fill=(180, 195, 215), font=fs)

OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT)
print("BLUEPRINTS_SAVED ->", OUT)
