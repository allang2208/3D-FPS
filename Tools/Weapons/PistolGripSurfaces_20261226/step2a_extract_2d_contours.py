"""Extract exact symmetry-plane (v_mm, u_mm) footprints, host outlines, and screw/emblem anchors in solved 3D grip frames."""
import json, math, struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REF = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\RefTruth")
OUT = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PistolGripSurfaces_20261226\SolvedFrame_2D_Contours_All7.png")
frames = json.loads((REF / "grip_3d_frames.json").read_text(encoding="utf-8"))


def load_bin(name: str):
    data = (REF / name).read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    v = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=8).reshape(nv, 3).copy()
    t = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=8 + nv * 12).reshape(nt, 3).copy()
    return v, t  # UE-cm


W, H = 2400, 1400
img = Image.new("RGB", (W, H), (16, 20, 26))
draw = ImageDraw.Draw(img)
try:
    ft = ImageFont.truetype("arialbd.ttf", 16)
    fs = ImageFont.truetype("consola.ttf", 12)
except Exception:
    ft = fs = ImageFont.load_default()

cw, ch = 580, 660
contours = {}

for idx, (key, fr) in enumerate(frames.items()):
    row, col = divmod(idx, 4)
    ox = 16 + col * (cw + 16)
    oy = 20 + row * (ch + 20)
    draw.rectangle([ox, oy, ox + cw, oy + ch], fill=(22, 28, 36), outline=(55, 68, 86))
    draw.text((ox + 10, oy + 8), f"{idx+1:02d}. {key} (rake={fr['rake_deg_mid']:+.1f}deg, roll={fr['roll_deg']:+.2f}deg)", fill=(235, 242, 250), font=ft)

    sv, _ = load_bin(fr["surf_bin"])
    hv, _ = load_bin(fr["host_bin"])
    orig = np.array(fr["origin_ue_cm"])
    e_s = np.array(fr["e_side_ue"])
    e_f = np.array(fr["e_fwd_ue"])
    e_u = np.array(fr["e_up_ue"])

    # Project surface & host into exact solved frame (mm)
    def proj(pts):
        d = (pts - orig) * 10.0  # mm
        return d @ e_s, d @ e_f, d @ e_u  # s_mm, v_mm, u_mm

    ss, sv_m, su_m = proj(sv)
    hs, hv_m, hu_m = proj(hv)
    # Crop host tightly around grip
    hmask = (np.abs(hs) < np.abs(ss).max() + 8.0) & (hv_m > sv_m.min() - 25.0) & (hv_m < sv_m.max() + 25.0) & (hu_m > su_m.min() - 25.0) & (hu_m < su_m.max() + 28.0)
    hs, hv_m, hu_m = hs[hmask], hv_m[hmask], hu_m[hmask]

    # Plot (+s side) in (v_mm horizontal, u_mm vertical) -> NOTICE u_mm IS STRICTLY VERTICAL HERE!
    vmin, vmax = min(hv_m.min(), sv_m.min()), max(hv_m.max(), sv_m.max())
    umin, umax = min(hu_m.min(), su_m.min()), max(hu_m.max(), su_m.max())
    vc, uc = 0.5 * (vmin + vmax), 0.5 * (umin + umax)
    span = max(vmax - vmin, umax - umin, 40.0) * 1.08
    scale = min(cw - 50, ch - 100) / span
    cx_p = ox + cw * 0.5
    cy_p = oy + 36 + (ch - 96) * 0.5

    def to_px(v_mm, u_mm):
        return (int(cx_p + (v_mm - vc) * scale), int(cy_p - (u_mm - uc) * scale))

    # 10 mm grid (strictly aligned to grip rake!)
    for gv in range(int(math.floor(vmin / 10)) * 10, int(math.ceil(vmax / 10)) * 10 + 1, 10):
        draw.line([to_px(gv, umin), to_px(gv, umax)], fill=(34, 42, 54), width=1)
        if gv == 0:
            draw.line([to_px(0, umin), to_px(0, umax)], fill=(55, 85, 105), width=1)
    for gu in range(int(math.floor(umin / 10)) * 10, int(math.ceil(umax / 10)) * 10 + 1, 10):
        draw.line([to_px(vmin, gu), to_px(vmax, gu)], fill=(34, 42, 54), width=1)
        if gu == 0:
            draw.line([to_px(vmin, 0), to_px(vmax, 0)], fill=(55, 85, 105), width=1)

    # Host +side in cool blue
    hpos = hs > 4.0
    for vv, uu in zip(hv_m[hpos], hu_m[hpos]):
        px, py = to_px(vv, uu)
        if ox < px < ox + cw and oy < py < oy + ch:
            img.putpixel((px, py), (85, 125, 165))

    # Old surface +side (side panel only: s > 60% max) in bright gold, front/back wrap (|s| <= 60% max) in cyan!
    smax = float(np.percentile(np.abs(ss), 98))
    s_side = ss > smax * 0.55
    s_wrap = np.abs(ss) <= smax * 0.55
    for vv, uu in zip(sv_m[s_wrap], su_m[s_wrap]):
        px, py = to_px(vv, uu)
        if ox < px < ox + cw and oy < py < oy + ch:
            img.putpixel((px, py), (70, 210, 235))
    for vv, uu in zip(sv_m[s_side], su_m[s_side]):
        px, py = to_px(vv, uu)
        if ox < px < ox + cw and oy < py < oy + ch:
            img.putpixel((px, py), (255, 185, 60))

    # Extract smooth (v_min(u), v_max(u)) slice envelope of side panel across 24 bands!
    u_s = su_m[s_side]
    v_s = sv_m[s_side]
    s_s = ss[s_side]
    u0, u1 = float(u_s.min()), float(u_s.max())
    bands = []
    for k in range(24):
        ua = u0 + (u1 - u0) * k / 24.0
        ub = u0 + (u1 - u0) * (k + 1) / 24.0
        m = (u_s >= ua) & (u_s <= ub)
        if m.sum() >= 3:
            bands.append({
                "u": round(0.5 * (ua + ub), 2),
                "v_lo": round(float(np.percentile(v_s[m], 2)), 2),
                "v_hi": round(float(np.percentile(v_s[m], 98)), 2),
                "s_med": round(float(np.median(s_s[m])), 2),
            })
    # Draw extracted envelope in bright green
    if len(bands) >= 3:
        pts_lo = [to_px(b["v_lo"], b["u"]) for b in bands]
        pts_hi = [to_px(b["v_hi"], b["u"]) for b in bands]
        draw.line(pts_lo, fill=(75, 240, 140), width=2)
        draw.line(pts_hi, fill=(75, 240, 140), width=2)
        draw.line([pts_lo[0], pts_hi[0]], fill=(75, 240, 140), width=2)
        draw.line([pts_lo[-1], pts_hi[-1]], fill=(75, 240, 140), width=2)

    contours[key] = {
        "u_side_mm": [round(u0, 2), round(u1, 2)],
        "v_side_mm": [round(float(v_s.min()), 2), round(float(v_s.max()), 2)],
        "s_max_mm": round(smax, 2),
        "bands": bands,
    }
    txt1 = f"Side u=[{u0:+.1f},{u1:+.1f}] v=[{v_s.min():+.1f},{v_s.max():+.1f}] s_max={smax:.1f}mm"
    txt2 = f"Gold=+X Side | Cyan=Wrap(|s|<55%) | Blue=Host | 10mm grip-aligned grid"
    draw.text((ox + 10, oy + ch - 42), txt1, fill=(140, 240, 185), font=fs)
    draw.text((ox + 10, oy + ch - 24), txt2, fill=(175, 195, 215), font=fs)
    print(f"[{key:14s}] {txt1} | bands={len(bands)}")

OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT)
(REF / "grip_2d_contours.json").write_text(json.dumps(contours, indent=2), encoding="utf-8")
print("CONTOURS_SAVED ->", OUT)
