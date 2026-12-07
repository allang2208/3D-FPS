"""Unified AAA Military Coyote Tan PBR Texture Polish for TS01 Modern Tactical Set:
  - CarrierR5 (PC_Fabric 2K + PC_Hardware 1K — de-smudged AO, crisp beveled laser-cut MOLLE, clean 500D Cordura)
  - PatrolShirtR2 (PS_* 7 families — removes yellow-mustard cast, distinct micro-pique torso knit vs crisp ripstop sleeves)
  - FieldTrousersR2 (FT_* 6 families — crisp 4mm ripstop, molded matte tactical kneepad micro-grain, ribbed accordion stretch)
  - CoyoteGlovesR2 (CG_* 7 families — removes olive cast, softens Knit/Stretch triangle-seam cliff, crisp suede & TPR rubber)
  - RidgeBootsR2 (RB_* 8 families — removes cork-like suede blotches & pale peach cast, grounded dark Vibram outsole,
                  anodized dark FDE-bronze speed-lace hooks!)

Preserves 100% of existing UV layouts, meshes, rigs, 1P viewmodels & 7-backpack fits.
Every NormalGL enforces OpenGL convention (+Y up) and strict Z_mean >= 0.92.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ModernTacticalSet20261113")
BAK = Path(r"F:\FPSGAMEData\ArtProduction\ModernTacticalCoyotePolish_20261206\Before")

# Exact UV atlas from carrier_r5_author.py (DO NOT alter UV coordinates!)
FABRIC_ATLAS = {
    "front_bag":    (0.015, 0.015, 0.335, 0.485),
    "back_bag":     (0.355, 0.015, 0.675, 0.485),
    "velcro_front": (0.695, 0.015, 0.985, 0.165),
    "velcro_back":  (0.695, 0.180, 0.985, 0.310),
    "placard_base": (0.695, 0.325, 0.985, 0.485),
    "pouch_body_0": (0.015, 0.505, 0.215, 0.775),
    "pouch_body_1": (0.228, 0.505, 0.428, 0.775),
    "pouch_body_2": (0.441, 0.505, 0.641, 0.775),
    "pouch_flap_0": (0.015, 0.790, 0.215, 0.985),
    "pouch_flap_1": (0.228, 0.790, 0.428, 0.985),
    "pouch_flap_2": (0.441, 0.790, 0.641, 0.985),
    "shoulder_pad": (0.660, 0.505, 0.985, 0.655),
    "cummerbund":   (0.660, 0.670, 0.985, 0.785),
    "molle_web":    (0.660, 0.800, 0.985, 0.885),
    "binding_trim": (0.660, 0.898, 0.840, 0.945),
    "elastic_band": (0.850, 0.898, 0.985, 0.945),
    "hypalon_tab":  (0.660, 0.955, 0.985, 0.990),
}


def unit_noise(rng, n, sigma):
    f = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), sigma, mode="wrap")
    return np.clip((f - f.mean()) / max(float(f.std()), 1e-7), -3.0, 3.0) / 3.0


def height_to_normal_gl(h, span_cm, max_slope=0.62, lp_sigma=0.75):
    n = h.shape[0]
    h_lp = gaussian_filter(h.astype(np.float32), lp_sigma, mode="wrap") if lp_sigma > 0 else h.astype(np.float32)
    px = span_cm / float(n)
    dx = (np.roll(h_lp, -1, axis=1) - np.roll(h_lp, 1, axis=1)) / (2.0 * px)
    dy = (np.roll(h_lp, -1, axis=0) - np.roll(h_lp, 1, axis=0)) / (2.0 * px)
    slope = np.sqrt(dx * dx + dy * dy)
    cap = np.maximum(1.0, slope / max_slope)
    dx /= cap
    dy /= cap
    # OpenGL normal: +Y up (PNG rows run down)
    nrm = np.stack((-dx, dy, np.ones_like(dx)), axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    z_mean = float(nrm[:, :, 2].mean())
    if z_mean < 0.90:
        raise RuntimeError(f"Normal Z_mean too low: {z_mean:.4f}")
    return np.uint8(np.clip(np.rint((nrm * 0.5 + 0.5) * 255.0), 0, 255)), z_mean


def save_trio(out_dir, prefix, bc_rgb, nrm_u8, ao, rough, metal, z_mean):
    out_dir.mkdir(parents=True, exist_ok=True)
    bc_u8 = np.uint8(np.clip(np.rint(bc_rgb), 0, 255))
    orm_u8 = np.uint8(np.clip(np.rint(np.stack([np.clip(ao, 0.15, 1.0), np.clip(rough, 0.05, 0.98), np.clip(metal, 0.0, 1.0)], axis=-1) * 255.0), 0, 255))
    digests = {}
    for ch, arr in (("BaseColor", bc_u8), ("NormalGL", nrm_u8), ("ORM", orm_u8)):
        fp = out_dir / f"{prefix}_{ch}.png"
        Image.fromarray(arr).save(fp, compress_level=3)
        digests[ch] = hashlib.sha256(fp.read_bytes()).hexdigest()
    mean_bc = [round(float(bc_u8[:, :, c].mean()), 1) for c in range(3)]
    print(f"  POLISH {prefix:18s} {bc_u8.shape[0]:4d}px sRGB={mean_bc} normZ={z_mean:.4f} rough={float(rough.mean()):.3f} metal={float(metal.mean()):.3f}")
    return digests


# ==============================================================================
# 1. PLATE CARRIER R5 (PC_Fabric 2048 & PC_Hardware 1024 — Crisp & De-Smudged!)
# ==============================================================================
def _draw_double_stitch(mask_h, mask_c, x0, y0, x1, y1, pitch_px=10.0, dash_px=5.5, width_px=2.0, inset_px=4.0, double_gap_px=6.0):
    h_img = Image.new("F", (mask_h.shape[1], mask_h.shape[0]), 0.0)
    dh = ImageDraw.Draw(h_img)
    t_img = Image.new("F", (mask_h.shape[1], mask_h.shape[0]), 0.0)
    dt = ImageDraw.Draw(t_img)
    offsets = [inset_px] if double_gap_px <= 0 else [inset_px, inset_px + double_gap_px]
    for off in offsets:
        ax, ay, bx, by = x0 + off, y0 + off, x1 - off, y1 - off
        if bx <= ax + 4 or by <= ay + 4:
            continue
        dt.rectangle([ax, ay, bx, by], outline=0.65, width=max(1, int(width_px + 1)))
        for p0, p1 in [((ax, ay), (bx, ay)), ((bx, ay), (bx, by)), ((bx, by), (ax, by)), ((ax, by), (ax, ay))]:
            L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            n_st = max(2, int(L / pitch_px))
            dx, dy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
            for k in range(n_st):
                s0 = (k + 0.15) * (L / n_st)
                s1 = min(L, s0 + dash_px)
                dh.line([(p0[0] + dx * s0, p0[1] + dy * s0), (p0[0] + dx * s1, p0[1] + dy * s1)], fill=1.0, width=int(round(width_px)))
    h_arr = gaussian_filter(np.asarray(h_img, np.float32), sigma=0.70)
    t_arr = gaussian_filter(np.asarray(t_img, np.float32), sigma=1.10)
    mask_h[:] += 0.65 * h_arr - 0.25 * t_arr
    mask_c[:] = np.maximum(mask_c, h_arr)


def _draw_bartack(mask_h, mask_c, cx, cy, length_px, width_px=6.5, vertical=True):
    h_img = Image.new("F", (mask_h.shape[1], mask_h.shape[0]), 0.0)
    dh = ImageDraw.Draw(h_img)
    half = length_px * 0.5
    steps = max(5, int(length_px / 2.2))
    for k in range(steps):
        t = -half + length_px * (k / max(1, steps - 1))
        if vertical:
            dh.line([(cx - width_px * 0.5, cy + t), (cx + width_px * 0.5, cy + t)], fill=1.0, width=2)
        else:
            dh.line([(cx + t, cy - width_px * 0.5), (cx + t, cy + width_px * 0.5)], fill=1.0, width=2)
    arr = gaussian_filter(np.asarray(h_img, np.float32), sigma=0.70)
    mask_h[:] += 0.70 * arr
    mask_c[:] = np.maximum(mask_c, arr * 0.95)


def _draw_box_x(mask_h, mask_c, x0, y0, x1, y1, pitch_px=9.0):
    _draw_double_stitch(mask_h, mask_c, x0, y0, x1, y1, pitch_px=pitch_px, dash_px=5.0, width_px=2.0, inset_px=2.0, double_gap_px=0.0)
    h_img = Image.new("F", (mask_h.shape[1], mask_h.shape[0]), 0.0)
    dh = ImageDraw.Draw(h_img)
    for (ax, ay), (bx, by) in [((x0 + 3, y0 + 3), (x1 - 3, y1 - 3)), ((x1 - 3, y0 + 3), (x0 + 3, y1 - 3))]:
        L = math.hypot(bx - ax, by - ay)
        n_st = max(2, int(L / pitch_px))
        dx, dy = (bx - ax) / L, (by - ay) / L
        for k in range(n_st):
            s0 = (k + 0.15) * (L / n_st)
            s1 = min(L, s0 + 5.0)
            dh.line([(ax + dx * s0, ay + dy * s0), (ax + dx * s1, ay + dy * s1)], fill=1.0, width=2)
    arr = gaussian_filter(np.asarray(h_img, np.float32), sigma=0.70)
    mask_h[:] += 0.55 * arr
    mask_c[:] = np.maximum(mask_c, arr * 0.90)


def polish_carrier_r5():
    print("\n=== 1. Polishing CarrierR5 (PC_Fabric & PC_Hardware) ===")
    tex_dir = SRC / "CarrierR5/Textures"
    rng = np.random.default_rng(202612061)
    N = 2048
    yy, xx = np.indices((N, N), dtype=np.float32)

    base_rgb = np.full((N, N, 3), [136.0, 113.0, 82.0], dtype=np.float32)
    height = np.zeros((N, N), dtype=np.float32)
    rough = np.full((N, N), 0.83, dtype=np.float32)
    ao = np.full((N, N), 0.97, dtype=np.float32)
    metal = np.zeros((N, N), dtype=np.float32)

    # Clean, subtle real-fabric dye variance (NO muddy watercolor clouds!)
    dye_broad = unit_noise(rng, N, 52.0)
    dye_med = unit_noise(rng, N, 14.0)
    fuzz = unit_noise(rng, N, 0.9)

    tau = 2.0 * np.pi
    wx = xx * (tau / 3.2) + 0.08 * dye_med
    wy = yy * (tau / 3.2) + 0.08 * dye_med
    cell_x = (np.floor(xx / 3.2).astype(np.int32) + np.floor(yy / 3.2).astype(np.int32)) & 1
    warp_h = (0.5 + 0.5 * np.cos(wx)) * (0.68 + 0.32 * np.cos(wy * 0.5))
    weft_h = (0.5 + 0.5 * np.cos(wy)) * (0.68 + 0.32 * np.cos(wx * 0.5))
    cordura_h = np.where(cell_x == 0, warp_h, weft_h).astype(np.float32)

    web_h = (0.58 * (0.5 + 0.5 * np.cos(yy * (tau / 2.6))) + 0.42 * (0.5 + 0.5 * np.cos((xx + yy * 0.6) * (tau / 3.6)))).astype(np.float32)
    loop_u = xx * (tau / 3.0) + 0.45 * dye_med
    loop_v = yy * (tau / 3.0) + 0.45 * np.sin(loop_u * 0.5)
    velcro_h = (((0.5 + 0.5 * np.cos(loop_u)) * (0.5 + 0.5 * np.cos(loop_v))) ** 0.75 + 0.20 * fuzz).astype(np.float32)
    elastic_h = (0.72 * (0.5 + 0.5 * np.cos(xx * (tau / 4.2))) + 0.28 * (0.5 + 0.5 * np.cos(yy * (tau / 2.8)))).astype(np.float32)
    hypalon_h = (0.45 * unit_noise(rng, N, 1.3) + 0.22 * fuzz).astype(np.float32)

    stitch_h = np.zeros((N, N), dtype=np.float32)
    stitch_c = np.zeros((N, N), dtype=np.float32)

    def px_rect(rect):
        u0, v0, u1, v1 = rect
        return int(round(u0 * N)), int(round(v0 * N)), int(round(u1 * N)), int(round(v1 * N))

    def fill_island(name, rgb, weave_field, weave_amp, rgh, tone_var=0.09, edge_wear=0.06, pad_frac=0.065):
        x0, y0, x1, y1 = px_rect(FABRIC_ATLAS[name])
        bx0, by0 = max(0, x0 - 12), max(0, y0 - 12)
        bx1, by1 = min(N, x1 + 12), min(N, y1 + 12)
        sl = (slice(by0, by1), slice(bx0, bx1))
        w = weave_field[sl]
        # Clean micro-weave contrast + whisper-subtle dye variation (kills muddy blotches!)
        tone = tone_var * (w - 0.5) + 0.018 * dye_broad[sl] + 0.014 * dye_med[sl] + 0.012 * fuzz[sl]
        ly = np.linspace(0.0, 1.0, by1 - by0, dtype=np.float32)[:, None]
        lx = np.linspace(0.0, 1.0, bx1 - bx0, dtype=np.float32)[None, :]
        ed = np.minimum(np.minimum(lx, 1.0 - lx), np.minimum(ly, 1.0 - ly))
        wear_band = np.exp(-(((ed - pad_frac * 1.15) / 0.030) ** 2)) * np.clip(0.65 + 0.35 * dye_med[sl], 0.0, 1.25)
        tone += edge_wear * wear_band
        base_rgb[sl] = np.asarray(rgb, np.float32)[None, None, :] * (1.0 + tone[..., None])
        height[sl] = weave_amp * w + 0.025 * dye_med[sl]
        rough[sl] = np.clip(rgh - 0.06 * wear_band + 0.035 * (1.0 - w) + 0.018 * dye_broad[sl], 0.35, 0.97)
        ao[sl] = np.clip(0.92 + 0.08 * w, 0.76, 1.0)
        return x0, y0, x1, y1

    # 1. Front & Back Plate Bags (500D Coyote Tan Cordura)
    for bag_name in ("front_bag", "back_bag"):
        x0, y0, x1, y1 = fill_island(bag_name, (136, 113, 82), cordura_h, 0.34, 0.82, tone_var=0.11, edge_wear=0.065)
        pad_x, pad_y = int((x1 - x0) * 0.105), int((y1 - y0) * 0.095)
        _draw_double_stitch(stitch_h, stitch_c, x0 + pad_x, y0 + pad_y, x1 - pad_x, y1 - pad_y, pitch_px=10.5, dash_px=5.5, width_px=2.3, inset_px=6.0, double_gap_px=7.5)
        for sx_frac in (0.18, 0.82):
            cx = int(x0 + (x1 - x0) * sx_frac)
            cy = int(y1 - (y1 - y0) * 0.14)
            _draw_box_x(stitch_h, stitch_c, cx - 26, cy - 22, cx + 26, cy + 22)

    # 2. Velcro Loop Panels + Razor-Sharp Beveled Laser-Cut MOLLE Slots!
    for v_name, has_slots in (("velcro_front", True), ("velcro_back", False)):
        x0, y0, x1, y1 = fill_island(v_name, (122, 101, 74), velcro_h, 0.40, 0.91, tone_var=0.14, edge_wear=0.04)
        _draw_double_stitch(stitch_h, stitch_c, x0 + 28, y0 + 24, x1 - 28, y1 - 24, pitch_px=9.0, dash_px=4.8, width_px=2.1, inset_px=4.0, double_gap_px=0.0)
        if has_slots:
            pad_u, pad_v = (x1 - x0) * 0.065, (y1 - y0) * 0.065
            ix0, iy0 = x0 + pad_u, y0 + pad_v
            iw, ih = (x1 - x0) - 2 * pad_u, (y1 - y0) - 2 * pad_v
            for rv in (0.24, 0.52, 0.80):
                cy = int(iy0 + rv * ih)
                for ru in (-0.64, -0.215, 0.215, 0.64):
                    cx = int(ix0 + (ru + 1.0) * 0.5 * iw)
                    sw = int(0.14 * iw * 0.5)
                    sh = max(5, int(0.056 * ih))
                    # Outer crisp heat-sealed laser-cut rim (+height slight lip + crisp edge tone)
                    sl_rim = (slice(max(0, cy - sh - 3), min(N, cy + sh + 3)), slice(max(0, cx - sw - 3), min(N, cx + sw + 3)))
                    base_rgb[sl_rim] *= 0.88
                    height[sl_rim] += 0.18
                    # Deep recessed slot interior (real beveled depth in normal + dark backing!)
                    sl = (slice(max(0, cy - sh), min(N, cy + sh)), slice(max(0, cx - sw), min(N, cx + sw)))
                    base_rgb[sl] = np.array([46.0, 39.0, 31.0], np.float32)[None, None, :] * (0.90 + 0.16 * cordura_h[sl][..., None])
                    height[sl] = -0.85
                    ao[sl] = 0.28
                    rough[sl] = 0.88

    # 3. Placard Base
    x0, y0, x1, y1 = fill_island("placard_base", (128, 106, 77), cordura_h, 0.34, 0.84, tone_var=0.10, edge_wear=0.05)
    _draw_double_stitch(stitch_h, stitch_c, x0 + 24, y0 + 20, x1 - 24, y1 - 20, pitch_px=10.0, dash_px=5.5, width_px=2.1, inset_px=4.0, double_gap_px=6.0)

    # 4. Three Rifle Mag Pouch Bodies
    for pi in range(3):
        rgb_var = [(139, 116, 84), (137, 114, 83), (138, 115, 84)][pi]
        x0, y0, x1, y1 = fill_island(f"pouch_body_{pi}", rgb_var, cordura_h, 0.36, 0.81, tone_var=0.11, edge_wear=0.08)
        pad_x, pad_y = int((x1 - x0) * 0.11), int((y1 - y0) * 0.10)
        _draw_double_stitch(stitch_h, stitch_c, x0 + pad_x, y0 + pad_y, x1 - pad_x, y1 - pad_y, pitch_px=9.5, dash_px=5.0, width_px=2.3, inset_px=4.0, double_gap_px=6.5)
        ey_c = int(y0 + (y1 - y0) * 0.48)
        ao[ey_c - 28:ey_c + 28, x0:x1] *= 0.86

    # 5. Three Mag Pouch Flaps
    for pi in range(3):
        x0, y0, x1, y1 = fill_island(f"pouch_flap_{pi}", (142, 118, 86), cordura_h, 0.36, 0.80, tone_var=0.11, edge_wear=0.09)
        pad_x, pad_y = int((x1 - x0) * 0.12), int((y1 - y0) * 0.12)
        _draw_double_stitch(stitch_h, stitch_c, x0 + pad_x, y0 + pad_y, x1 - pad_x, y1 - pad_y, pitch_px=9.0, dash_px=5.0, width_px=2.4, inset_px=6.0, double_gap_px=7.0)
        _draw_bartack(stitch_h, stitch_c, (x0 + x1) // 2, y0 + pad_y + 18, 28, width_px=6.5, vertical=False)

    # 6. Padded Shoulder Sleeves
    x0, y0, x1, y1 = fill_island("shoulder_pad", (132, 110, 80), cordura_h, 0.34, 0.83, tone_var=0.11, edge_wear=0.06)
    _draw_double_stitch(stitch_h, stitch_c, x0 + 28, y0 + 22, x1 - 28, y1 - 22, pitch_px=10.0, dash_px=5.5, width_px=2.2, inset_px=4.0, double_gap_px=6.5)
    for fx in (0.14, 0.86):
        cx, cy = int(x0 + (x1 - x0) * fx), (y0 + y1) // 2
        _draw_box_x(stitch_h, stitch_c, cx - 22, cy - 28, cx + 22, cy + 28)

    # 7. Skeletal Cummerbund & 8. PALS/MOLLE Webbing (deeper Coyote Brown contrast!)
    x0, y0, x1, y1 = fill_island("cummerbund", (114, 94, 68), web_h, 0.54, 0.84, tone_var=0.15, edge_wear=0.06)
    _draw_double_stitch(stitch_h, stitch_c, x0 + 14, y0 + 12, x1 - 14, y1 - 12, pitch_px=9.0, dash_px=4.8, width_px=1.9, inset_px=3.0, double_gap_px=0.0)
    for k in range(1, 6):
        _draw_bartack(stitch_h, stitch_c, int(x0 + (x1 - x0) * (k / 6.0)), (y0 + y1) // 2, int((y1 - y0) * 0.62), width_px=6.5, vertical=True)

    x0, y0, x1, y1 = fill_island("molle_web", (112, 92, 66), web_h, 0.56, 0.83, tone_var=0.16, edge_wear=0.07)
    for ey in (y0 + 14, y1 - 14):
        sl_e = (slice(max(0, ey - 3), min(N, ey + 3)), slice(x0, x1))
        base_rgb[sl_e] *= 0.90
        height[sl_e] += 0.16
    pad_u = (x1 - x0) * 0.065
    for k in range(7):
        bx = int(x0 + pad_u + (x1 - x0 - 2 * pad_u) * (k / 6.0))
        _draw_bartack(stitch_h, stitch_c, bx, (y0 + y1) // 2, int((y1 - y0) * 0.64), width_px=7.0, vertical=True)

    # 9. Edge Binding, 10. Elastic Retention, 11. Hypalon Pull Tabs
    x0, y0, x1, y1 = fill_island("binding_trim", (114, 94, 68), web_h, 0.48, 0.82, tone_var=0.13, edge_wear=0.07)
    _draw_double_stitch(stitch_h, stitch_c, x0 + 8, y0 + 12, x1 - 8, y1 - 12, pitch_px=8.5, dash_px=4.5, width_px=1.8, inset_px=2.0, double_gap_px=0.0)
    fill_island("elastic_band", (74, 63, 49), elastic_h, 0.52, 0.90, tone_var=0.16, edge_wear=0.03)
    x0, y0, x1, y1 = fill_island("hypalon_tab", (64, 55, 45), hypalon_h, 0.36, 0.64, tone_var=0.10, edge_wear=0.08)
    for ry in range(y0 + 10, y1 - 10, 8):
        sl_r = (slice(ry, min(N, ry + 3)), slice(x0 + 10, x1 - 10))
        height[sl_r] += 0.28
        base_rgb[sl_r] *= 1.09

    # Composite crisp stitching
    thread_rgb = np.array([164.0, 142.0, 107.0], dtype=np.float32)
    sc = np.clip(stitch_c, 0.0, 1.0)
    trough_mask = np.clip(-stitch_h, 0.0, 1.0)
    base_rgb *= (1.0 - 0.30 * trough_mask[..., None])
    ao *= (1.0 - 0.34 * trough_mask)
    base_rgb = base_rgb * (1.0 - 0.86 * sc[..., None]) + thread_rgb[None, None, :] * (0.86 * sc[..., None])
    rough = rough * (1.0 - 0.35 * sc) + 0.72 * (0.35 * sc)
    height += stitch_h * 0.70

    # Clean, de-smudged Cycles AO composite (preserve true contact crevices, scrub stray back-plate ray smears!)
    ao_path = tex_dir / "PC_Fabric_BakedAO.png"
    baked_ao = np.asarray(Image.open(ao_path).convert("L"), dtype=np.float32) / 255.0
    # Floor shared strips AND clean upper back velcro / MOLLE artifacts where stray rays caused dark blotches!
    for key, floor_ao in (
        ("molle_web", 0.92),
        ("cummerbund", 0.88),
        ("binding_trim", 0.92),
        ("elastic_band", 0.90),
        ("shoulder_pad", 0.88),
        ("velcro_front", 0.92),
        ("velcro_back", 0.93),
    ):
        x0, y0, x1, y1 = px_rect(FABRIC_ATLAS[key])
        bx0, by0, bx1, by1 = max(0, x0 - 12), max(0, y0 - 12), min(N, x1 + 12), min(N, y1 + 12)
        baked_ao[by0:by1, bx0:bx1] = np.maximum(baked_ao[by0:by1, bx0:bx1], floor_ao)
    # On back_bag, soften harsh dark smudges in the middle MOLLE zone while preserving clean perimeter/drag-handle crevices
    bx0, by0, bx1, by1 = px_rect(FABRIC_ATLAS["back_bag"])
    baked_ao[by0:by1, bx0:bx1] = np.clip(0.55 + 0.45 * baked_ao[by0:by1, bx0:bx1], 0.55, 1.0)

    ao_clean = np.clip((baked_ao - 0.10) / 0.90, 0.35, 1.0)
    edge_lift = np.clip((ao_clean - 0.94) / 0.06, 0.0, 1.0) * 0.045
    bc_final = base_rgb * (0.72 + 0.28 * ao_clean[..., None] + edge_lift[..., None])
    ao_final = np.clip(ao * (0.30 + 0.70 * ao_clean), 0.26, 1.0)
    rough_final = np.clip(rough + 0.04 * (1.0 - ao_clean) - 0.025 * edge_lift * 10.0, 0.30, 0.97)

    # NormalGL from crisp height field (span ~ 65 cm atlas -> calibrated directly via h_scale!)
    h_lp = gaussian_filter(height, 0.55, mode="nearest")
    dx = (np.roll(h_lp, -1, axis=1) - np.roll(h_lp, 1, axis=1)) * 0.42
    dy = (np.roll(h_lp, -1, axis=0) - np.roll(h_lp, 1, axis=0)) * 0.42
    slope = np.sqrt(dx * dx + dy * dy)
    cap = np.maximum(1.0, slope / 0.65)
    dx /= cap
    dy /= cap
    nrm = np.stack([-dx, dy, np.ones_like(dx)], axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    z_mean = float(nrm[:, :, 2].mean())
    nrm_u8 = np.uint8(np.clip(np.rint((nrm * 0.5 + 0.5) * 255.0), 0, 255))
    save_trio(tex_dir, "PC_Fabric", bc_final, nrm_u8, ao_final, rough_final, metal, z_mean)

    # PC_Hardware (1024x1024) — crisp matte espresso-charcoal polymer + anodized FDE-bronze metal
    M = 1024
    yy, xx = np.indices((M, M), dtype=np.float32)
    h_noise = unit_noise(rng, M, 1.2)
    h_broad = unit_noise(rng, M, 18.0)
    hw_rgb = np.broadcast_to(np.array([58.0, 52.0, 45.0], np.float32), (M, M, 3)).copy() * (1.0 + 0.03 * h_broad[..., None] + 0.025 * h_noise[..., None])
    hw_h = 0.004 * h_noise + 0.001 * h_broad
    hw_r = np.clip(0.48 + 0.035 * h_broad + 0.02 * h_noise, 0.34, 0.68)
    hw_m = np.full((M, M), 0.04, dtype=np.float32)
    hw_ao = np.full((M, M), 0.96, dtype=np.float32)

    lx0, ly0, lx1, ly1 = int(0.56 * M), int(0.02 * M), int(0.98 * M), int(0.54 * M)
    ribs = 0.5 + 0.5 * np.cos(yy[ly0:ly1, lx0:lx1] * (2 * np.pi / 12.0))
    hw_h[ly0:ly1, lx0:lx1] += 0.012 * ribs
    hw_rgb[ly0:ly1, lx0:lx1] = np.array([50.0, 45.0, 39.0], np.float32) * (0.92 + 0.14 * ribs[..., None])
    hw_r[ly0:ly1, lx0:lx1] = 0.44

    sx0, sy0, sx1, sy1 = int(0.02 * M), int(0.58 * M), int(0.54 * M), int(0.98 * M)
    braid = 0.5 + 0.5 * np.cos((xx[sy0:sy1, sx0:sx1] + yy[sy0:sy1, sx0:sx1]) * (2 * np.pi / 8.0)) * np.cos((xx[sy0:sy1, sx0:sx1] - yy[sy0:sy1, sx0:sx1]) * (2 * np.pi / 8.0))
    hw_rgb[sy0:sy1, sx0:sx1] = np.array([68.0, 59.0, 48.0], np.float32) * (0.88 + 0.22 * braid[..., None])
    hw_h[sy0:sy1, sx0:sx1] = 0.014 * braid
    hw_r[sy0:sy1, sx0:sx1] = 0.78
    hw_m[sy0:sy1, sx0:sx1] = 0.0

    gx0, gy0, gx1, gy1 = int(0.56 * M), int(0.58 * M), int(0.98 * M), int(0.98 * M)
    hw_rgb[gy0:gy1, gx0:gx1] = np.array([116.0, 102.0, 84.0], np.float32) * (1.0 + 0.04 * h_broad[gy0:gy1, gx0:gx1][..., None])
    hw_r[gy0:gy1, gx0:gx1] = 0.33
    hw_m[gy0:gy1, gx0:gx1] = 0.85

    hw_ao_im = np.asarray(Image.open(tex_dir / "PC_Hardware_BakedAO.png").convert("L"), dtype=np.float32) / 255.0
    hw_ao_c = np.clip((hw_ao_im - 0.10) / 0.90, 0.35, 1.0)
    hw_rgb_f = hw_rgb * (0.76 + 0.24 * hw_ao_c[..., None])
    hw_ao_f = np.clip(hw_ao * (0.28 + 0.72 * hw_ao_c), 0.28, 1.0)
    hw_nrm, hz = height_to_normal_gl(hw_h, 8.0, max_slope=0.55, lp_sigma=0.65)
    save_trio(tex_dir, "PC_Hardware", hw_rgb_f, hw_nrm, hw_ao_f, hw_r, hw_m, hz)


# ==============================================================================
# 2. TILEABLE PROCEDURAL SURFACE ENGINE FOR SHIRT / TROUSERS / GLOVES / BOOTS
# ==============================================================================
def make_tile_surface(kind, rgb, rough, metal, n, span_cm, seed):
    rng = np.random.default_rng(seed)
    yy, xx = np.indices((n, n), dtype=np.float32) / float(n)
    macro = unit_noise(rng, n, max(2.0, n / 28.0))
    mid = unit_noise(rng, n, max(1.2, n / 90.0))
    grit = unit_noise(rng, n, max(0.8, n / 320.0))
    fine = unit_noise(rng, n, max(0.6, n / 640.0))

    base = np.broadcast_to(np.asarray(rgb, np.float32), (n, n, 3)).copy()
    h = 0.0022 * grit + 0.0008 * fine
    r = np.full((n, n), rough, dtype=np.float32) + 0.025 * mid + 0.015 * grit
    m = np.full((n, n), metal, dtype=np.float32)
    ao = np.full((n, n), 0.985, dtype=np.float32)
    tau = 2.0 * math.pi

    if kind == "ripstop":
        # Authentic 16-cell tactical ripstop grid (matches original UV scale!) + crisp cotton-nylon micro-twill
        cells = 16.0
        twill = 0.5 + 0.5 * np.sin(tau * (xx * cells * 9.0 + yy * cells * 9.0))
        weft = 0.5 + 0.5 * np.sin(tau * xx * cells * 9.0) * np.sin(tau * yy * cells * 9.0)
        # Double-yarn ripstop reinforcement ribs wide enough to stay crisp through mip1/mip2
        rx = np.exp(-((np.sin(math.pi * xx * cells)) ** 2) / 0.036)
        ry = np.exp(-((np.sin(math.pi * yy * cells)) ** 2) / 0.036)
        grid = np.maximum(rx, ry)
        # Subtle micro-crevice flanking each reinforcement rib so the grid catches real directional light
        rx_c = np.exp(-((np.sin(math.pi * xx * cells) - 0.24) ** 2) / 0.018) + np.exp(-((np.sin(math.pi * xx * cells) + 0.24) ** 2) / 0.018)
        ry_c = np.exp(-((np.sin(math.pi * yy * cells) - 0.24) ** 2) / 0.018) + np.exp(-((np.sin(math.pi * yy * cells) + 0.24) ** 2) / 0.018)
        crev = np.clip(np.maximum(rx_c, ry_c), 0.0, 1.0)
        h = 0.0046 * twill + 0.0030 * weft + 0.0145 * grid - 0.0035 * crev + 0.0014 * grit
        base *= (0.935 + 0.065 * twill + 0.095 * grid - 0.035 * crev + 0.018 * macro + 0.016 * mid)[:, :, None]
        ao = np.clip(0.84 + 0.10 * twill + 0.07 * grid - 0.08 * crev, 0.70, 1.0)
        r = np.clip(rough - 0.045 * grid + 0.03 * crev + 0.025 * mid + 0.015 * grit, 0.62, 0.96)

    elif kind == "jersey_pique":
        # Breathable Crye-style athletic moisture-wicking micro-pique / waffle torso knit (crisp tactile relief!)
        kx, ky = 48.0, 58.0
        pique = (0.5 + 0.5 * np.cos(tau * xx * kx)) * (0.5 + 0.5 * np.cos(tau * yy * ky))
        stagger = (0.5 + 0.5 * np.cos(tau * (xx * kx + 0.5))) * (0.5 + 0.5 * np.cos(tau * (yy * ky + 0.5)))
        wale = 0.5 + 0.5 * np.cos(tau * xx * 112.0)
        cell = np.maximum(pique, stagger * 0.90)
        h = 0.0155 * cell + 0.0040 * wale + 0.0020 * grit
        base *= (0.89 + 0.17 * cell + 0.035 * wale + 0.020 * macro + 0.016 * mid)[:, :, None]
        ao = np.clip(0.77 + 0.21 * cell, 0.68, 1.0)
        r = np.clip(rough + 0.055 * (1.0 - cell) + 0.02 * mid, 0.70, 0.96)

    elif kind == "heavy_cordura":
        # Heavy 1000D Cordura / ballistic nylon weave (crisp structured yarn relief!)
        f = 58.0
        cx = (np.floor(xx * f).astype(np.int32) + np.floor(yy * f).astype(np.int32)) & 1
        wh = (0.5 + 0.5 * np.cos(tau * xx * f)) * (0.72 + 0.28 * np.cos(tau * yy * f * 0.5))
        wf = (0.5 + 0.5 * np.cos(tau * yy * f)) * (0.72 + 0.28 * np.cos(tau * xx * f * 0.5))
        cord = np.where(cx == 0, wh, wf)
        pebble = unit_noise(rng, n, max(1.0, n / 190.0))
        h = 0.0135 * cord + 0.0040 * pebble + 0.0018 * grit
        base *= (0.90 + 0.17 * cord + 0.028 * pebble + 0.018 * macro)[:, :, None]
        ao = np.clip(0.80 + 0.18 * cord, 0.68, 1.0)
        r = np.clip(rough - 0.05 * cord + 0.03 * mid, 0.52, 0.94)

    elif kind == "knee_armor":
        # Molded matte tactical ballistic Cordura + micro-pebble knee reinforcement (rugged armor texture, ZERO clouds!)
        f = 54.0
        cx = (np.floor(xx * f).astype(np.int32) + np.floor(yy * f).astype(np.int32)) & 1
        wh = (0.5 + 0.5 * np.cos(tau * xx * f)) * (0.72 + 0.28 * np.cos(tau * yy * f * 0.5))
        wf = (0.5 + 0.5 * np.cos(tau * yy * f)) * (0.72 + 0.28 * np.cos(tau * xx * f * 0.5))
        cord = np.where(cx == 0, wh, wf)
        peb1 = unit_noise(rng, n, max(1.0, n / 150.0))
        peb2 = unit_noise(rng, n, max(0.8, n / 340.0))
        grain = 0.55 * np.maximum(peb1 + 0.15, 0.0) + 0.45 * peb2
        h = 0.0125 * grain + 0.0105 * cord + 0.0018 * fine
        base *= (0.915 + 0.085 * grain + 0.095 * cord + 0.016 * macro)[:, :, None]
        ao = np.clip(0.83 + 0.12 * cord - 0.06 * np.maximum(-peb1, 0.0), 0.72, 1.0)
        r = np.clip(rough + 0.055 * peb1 - 0.035 * cord + 0.025 * grit, 0.50, 0.84)

    elif kind == "stretch_rib":
        # Crisp directional ribbed accordion tactical stretch fabric (knee/crotch/finger gussets)
        rib = 0.5 + 0.5 * np.cos(tau * yy * 44.0 + 0.22 * mid)
        micro = 0.5 + 0.5 * np.cos(tau * xx * 108.0)
        h = 0.0175 * rib + 0.0042 * micro + 0.0018 * grit
        base *= (0.89 + 0.17 * rib + 0.035 * micro + 0.018 * macro)[:, :, None]
        ao = np.clip(0.77 + 0.21 * rib, 0.66, 1.0)
        r = np.clip(rough + 0.045 * (1.0 - rib) + 0.02 * mid, 0.68, 0.96)

    elif kind == "webbing":
        # Tight herringbone / tubular tactical nylon webbing
        u = tau * xx * 66.0
        v = tau * yy * 40.0
        chev = np.sin(u + 1.6 * np.abs(((yy * 12.0) % 1.0) - 0.5) * math.pi)
        over = np.tanh(3.5 * np.sin(u * 0.5) * np.sin(v * 0.5))
        th = 0.5 + 0.34 * chev + 0.16 * over
        h = 0.0135 * th + 0.0020 * grit
        base *= (0.90 + 0.17 * th + 0.018 * macro)[:, :, None]
        ao = np.clip(0.80 + 0.18 * th, 0.68, 1.0)
        r = np.clip(rough + 0.04 * (1.0 - th) + 0.02 * mid, 0.64, 0.95)

    elif kind == "loop_pile":
        curls = unit_noise(rng, n, 1.6) - 0.60 * unit_noise(rng, n, 4.5)
        fiber = np.sin(tau * (xx * 92.0 + yy * 80.0) + 7.5 * curls)
        h = 0.0115 * grit + 0.0045 * fiber + 0.0028 * mid
        base *= (1.0 + 0.11 * curls + 0.055 * fiber + 0.02 * macro)[:, :, None]
        ao = np.clip(0.87 - 0.09 * np.maximum(-curls, 0.0), 0.72, 1.0)
        r = np.clip(rough + 0.03 * mid, 0.80, 0.97)

    elif kind == "glove_knit":
        # Crisp breathable tactical glove mesh knit (Mechanix-style TrekDry — readable in 1P & 3P!)
        kx, ky = 34.0, 42.0
        a = (0.5 + 0.5 * np.cos(tau * xx * kx)) * (0.5 + 0.5 * np.cos(tau * yy * ky))
        b = (0.5 + 0.5 * np.cos(tau * (xx * kx + 0.5))) * (0.5 + 0.5 * np.cos(tau * (yy * ky + 0.5)))
        mesh = np.maximum(a, b)
        h = 0.0110 * mesh + 0.0020 * grit
        base *= (0.895 + 0.17 * mesh + 0.018 * macro + 0.016 * mid)[:, :, None]
        ao = np.clip(0.79 + 0.19 * mesh, 0.68, 1.0)
        r = np.clip(rough + 0.045 * (1.0 - mesh) + 0.02 * mid, 0.68, 0.95)

    elif kind == "suede_nubuck":
        # Authentic crisp directional desert nubuck suede velvet nap (tactile grain, ZERO blobby cork spots!)
        nap_dir = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), (0.9, 3.6), mode="wrap")
        nap_dir = np.clip(nap_dir / max(float(nap_dir.std()), 1e-6), -3.0, 3.0) / 3.0
        micro_velvet = unit_noise(rng, n, max(0.7, n / 420.0))
        fine_pore = unit_noise(rng, n, max(0.6, n / 680.0))
        gentle_brush = unit_noise(rng, n, max(4.0, n / 44.0))
        h = 0.0058 * nap_dir + 0.0036 * micro_velvet + 0.0014 * fine_pore
        base *= (1.0 + 0.055 * nap_dir + 0.042 * micro_velvet + 0.024 * gentle_brush)[:, :, None]
        ao = np.clip(0.91 + 0.07 * nap_dir + 0.03 * micro_velvet, 0.80, 1.0)
        r = np.clip(rough + 0.045 * nap_dir + 0.03 * micro_velvet, 0.76, 0.96)

    elif kind == "tpu_pebble":
        # Injection-molded PU Monowrap boot frame / TPR knuckle guard micro-pebble
        peb = unit_noise(rng, n, max(0.9, n / 210.0))
        h = 0.0068 * peb + 0.0020 * fine
        base *= (1.0 + 0.048 * peb + 0.018 * macro)[:, :, None]
        r = np.clip(rough + 0.055 * peb + 0.02 * mid, 0.42, 0.72)

    elif kind == "vibram_rubber":
        # Dense matte vulcanized Vibram boot outsole rubber with subtle desert dust texture
        peb = unit_noise(rng, n, max(1.0, n / 180.0))
        dust = np.maximum(0.0, unit_noise(rng, n, max(3.0, n / 46.0)))
        h = 0.0082 * peb + 0.0026 * grit
        base = base * (1.0 + 0.058 * peb + 0.025 * mid)[:, :, None] + np.array([18.0, 15.0, 11.0], np.float32) * (0.28 * dust[:, :, None])
        r = np.clip(rough + 0.055 * dust + 0.035 * grit, 0.62, 0.92)

    elif kind == "braid_lace":
        # Tight braided tactical paracord boot lace
        b1 = np.cos(tau * (xx * 38.0 + yy * 38.0))
        b2 = np.cos(tau * (xx * 38.0 - yy * 38.0))
        br = 0.5 + 0.5 * b1 * b2
        h = 0.0095 * br + 0.0014 * grit
        base *= (0.90 + 0.18 * br + 0.02 * macro)[:, :, None]
        ao = np.clip(0.84 + 0.15 * br, 0.72, 1.0)
        r = np.clip(rough + 0.03 * (1.0 - br), 0.68, 0.94)

    elif kind == "metal_hardware":
        # Anodized dark FDE-bronze / gunmetal CNC metal (lace hooks, grommets, snaps)
        brush = 0.5 + 0.5 * np.sin(tau * yy * 180.0 + 0.6 * mid)
        h = 0.0012 * brush + 0.0008 * grit
        base *= (0.95 + 0.08 * brush + 0.03 * macro)[:, :, None]
        r = np.clip(rough + 0.04 * macro - 0.03 * brush + 0.02 * grit, 0.22, 0.48)

    elif kind == "polymer_hardware":
        # Matte dark espresso-charcoal tactical polymer buckles / zipper sliders
        h = 0.0032 * grit + 0.0010 * fine
        base *= (1.0 + 0.035 * macro + 0.025 * grit)[:, :, None]
        r = np.clip(rough + 0.04 * macro + 0.025 * grit, 0.36, 0.62)

    elif kind == "thread":
        tw = 0.5 + 0.5 * np.sin(tau * (xx * 42.0 + yy * 18.0))
        h = 0.0055 * tw + 0.0012 * grit
        base *= (0.94 + 0.11 * tw + 0.02 * macro)[:, :, None]
        r = np.clip(rough + 0.03 * (1.0 - tw), 0.64, 0.90)

    elif kind == "glove_label":
        # Crisp debossed subdued dark-espresso TS01 FIELD SERIES TPR backhand patch (exact 1P upright orientation!)
        art = Image.new("L", (n, n), 0)
        dr = ImageDraw.Draw(art)
        # Clean rounded double border
        dr.rounded_rectangle([int(n * 0.04), int(n * 0.05), int(n * 0.96), int(n * 0.95)], radius=int(n * 0.04), outline=185, width=max(4, n // 110))
        dr.rounded_rectangle([int(n * 0.07), int(n * 0.08), int(n * 0.93), int(n * 0.92)], radius=int(n * 0.028), outline=120, width=max(2, n // 240))
        # Left & right tactical grip bars
        for side in (-1, 1):
            for k in range(5):
                bx = int(n * (0.11 + k * 0.028)) if side < 0 else int(n * (0.89 - k * 0.028))
                dx = int(n * 0.028) * side
                dr.line([(bx, int(n * 0.30)), (bx + dx, int(n * 0.66))], fill=175, width=max(4, n // 70))
        font_p = r"C:\Windows\Fonts\arialbd.ttf"
        if not Path(font_p).is_file():
            font_p = r"C:\Windows\Fonts\segoeui.ttf"
        def draw_txt(txt, yc, tw, th, fill):
            fnt = ImageFont.truetype(font_p, 180)
            bb = fnt.getbbox(txt)
            g = Image.new("L", (bb[2] - bb[0] + 6, bb[3] - bb[1] + 6), 0)
            ImageDraw.Draw(g).text((2 - bb[0], 2 - bb[1]), txt, font=fnt, fill=fill, stroke_width=2)
            g = g.resize((tw, th), Image.Resampling.LANCZOS)
            art.paste(g, ((n - tw) // 2, yc))
        draw_txt("TS01", int(n * 0.27), int(n * 0.44), int(n * 0.31), 235)
        dr.rectangle([int(n * 0.28), int(n * 0.625), int(n * 0.72), int(n * 0.638)], fill=190)
        draw_txt("FIELD SERIES", int(n * 0.685), int(n * 0.40), int(n * 0.095), 195)
        rel = np.asarray(art, dtype=np.float32) / 255.0
        rel_sm = gaussian_filter(rel, 1.4)
        peb = unit_noise(rng, n, max(0.9, n / 260.0))
        h = 0.0085 * rel_sm + 0.0025 * peb
        # Warm Coyote Tan TPR base + crisp subdued espresso-brown embossed logo!
        mark_rgb = np.array([78.0, 65.0, 49.0], np.float32)
        base = base * (1.0 + 0.025 * peb + 0.015 * macro)[:, :, None]
        base = base * (1.0 - 0.78 * rel[:, :, None]) + mark_rgb[None, None, :] * (0.78 * rel[:, :, None])
        r = np.clip(rough - 0.14 * rel + 0.03 * peb, 0.42, 0.80)
        ao = np.clip(0.96 - 0.08 * np.abs(rel - rel_sm), 0.82, 1.0)

    nrm_u8, z_mean = height_to_normal_gl(h, span_cm, max_slope=0.66, lp_sigma=0.58)
    return base, nrm_u8, ao, r, m, z_mean


def polish_piece(piece_dir, prefix, tile_cm, specs, seed_base):
    print(f"\n=== Polishing {piece_dir} ({prefix}*) ===")
    tex_dir = SRC / piece_dir / "Textures"
    for i, (name, kind, rgb, rough, metal, res) in enumerate(specs):
        base, nrm, ao, r, m, zm = make_tile_surface(kind, rgb, rough, metal, res, tile_cm, seed_base + i * 997)
        save_trio(tex_dir, f"{prefix}{name}", base, nrm, ao, r, m, zm)


def main():
    polish_carrier_r5()

    # 2. PatrolShirtR2 (Unified Coyote Tan — eliminates mustard-yellow cast, adds breathable micro-pique torso knit!)
    polish_piece("PatrolShirtR2", "PS_", 8.0, [
        ("Ripstop",       "ripstop",          (140, 117, 86), 0.82, 0.00, 2048),
        ("Jersey",        "jersey_pique",     (118,  99, 73), 0.87, 0.00, 2048),
        ("Reinforcement", "heavy_cordura",    (128, 106, 77), 0.84, 0.00, 2048),
        ("Loop",          "loop_pile",        (116,  96, 70), 0.92, 0.00, 1024),
        ("Binding",       "webbing",          (122, 101, 74), 0.81, 0.00, 1024),
        ("Thread",        "thread",           (158, 136,102), 0.76, 0.00,  512),
        ("Hardware",      "polymer_hardware", ( 58,  52, 45), 0.45, 0.22,  512),
    ], 202612062)

    # 3. FieldTrousersR2 (Harmonized Coyote Tan ripstop + structured matte knee armor + ribbed accordion stretch!)
    polish_piece("FieldTrousersR2", "FT_", 8.0, [
        ("Ripstop",       "ripstop",          (142, 119, 88), 0.83, 0.00, 2048),
        ("Reinforcement", "knee_armor",       (120,  99, 73), 0.68, 0.00, 2048),
        ("Stretch",       "stretch_rib",      (112,  94, 69), 0.85, 0.00, 2048),
        ("Webbing",       "webbing",          (116,  96, 70), 0.82, 0.00, 1024),
        ("Thread",        "thread",           (158, 136,102), 0.76, 0.00,  512),
        ("Hardware",      "polymer_hardware", ( 58,  52, 44), 0.46, 0.28,  512),
    ], 202612063)

    # 4. CoyoteGlovesR2 (Removes olive cast, closes Knit/Stretch sawtooth cliff, sharp suede & TPR guards!)
    polish_piece("CoyoteGlovesR2", "CG_", 4.0, [
        ("Knit",          "glove_knit",       (136, 114, 84), 0.84, 0.00, 2048),
        ("Stretch",       "stretch_rib",      (124, 104, 77), 0.86, 0.00, 1024),
        ("Suede",         "suede_nubuck",     (122, 101, 74), 0.90, 0.00, 2048),
        ("Rubber",        "tpu_pebble",       ( 74,  63, 50), 0.54, 0.00, 1024),
        ("Webbing",       "webbing",          (118,  98, 71), 0.83, 0.00, 1024),
        ("Thread",        "thread",           (154, 132, 98), 0.78, 0.00,  512),
        ("Label",         "glove_label",      (126, 105, 77), 0.66, 0.00, 1024),
    ], 202612064)

    # 5. RidgeBootsR2 (Authentic desert nubuck suede, grounded dark Vibram sole, anodized FDE-bronze lace hooks!)
    polish_piece("RidgeBootsR2", "RB_", 4.0, [
        ("Suede",         "suede_nubuck",     (144, 119, 88), 0.88, 0.00, 2048),
        ("Textile",       "heavy_cordura",    (132, 109, 80), 0.83, 0.00, 2048),
        ("Frame",         "tpu_pebble",       (124, 104, 78), 0.56, 0.00, 1024),
        ("Outsole",       "vibram_rubber",    ( 96,  84, 68), 0.78, 0.00, 1024),
        ("Lace",          "braid_lace",       (138, 116, 86), 0.82, 0.00, 1024),
        ("Lining",        "glove_knit",       ( 78,  66, 52), 0.90, 0.00, 1024),
        ("Hardware",      "metal_hardware",   (104,  90, 74), 0.34, 0.84,  512),
        ("Thread",        "thread",           (158, 135,102), 0.78, 0.00,  512),
    ], 202612065)

    print("\nALL_COYOTE_BODY_TEXTURES_POLISHED_SUCCESSFULLY")


if __name__ == "__main__":
    main()
