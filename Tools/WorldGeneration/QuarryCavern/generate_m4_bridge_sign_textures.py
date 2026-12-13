"""Generate 2K PBR Textures (BC, DirectX Normal, ORM) for M4 Broken Bridge Warning Signboard:
  SM_CAV_M4_BridgeWarningSign -> 「诡异的桥」 / 「切勿尝试跳跃」

Outputs (2048x2048 PNG):
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign/Textures/
    - T_CAV_M4_BridgeSign_BC.png   (sRGB albedo, calibrated dark-fantasy realistic quarry oak + crimson/chalk warning)
    - T_CAV_M4_BridgeSign_N.png    (DirectX normal map: wood grain, plank seams, carved text bevels, iron rivets)
    - T_CAV_M4_BridgeSign_ORM.png  (Linear: R=AO, G=Roughness, B=Metallic; roughness span >= 0.45)

Atlas layout (2048x2048):
  - Front sign face (3 oak planks + iron corner brackets + carved warning text):
      y in [0..1146]     -> UV u in [0.004..0.996], v in [0.444..0.996]  (aspect 1.787:1)
  - Secondary weathered oak (post, back, battens, eave):
      x in [0..1023],    y in [1152..2047] -> UV u in [0.005..0.495], v in [0.005..0.432]
  - Forged rusted cast iron (straps, brackets, bolt heads, hook):
      x in [1024..1535], y in [1152..2047] -> UV u in [0.505..0.745], v in [0.005..0.432]
  - Cut quarry limestone plinth:
      x in [1536..2047], y in [1152..2047] -> UV u in [0.755..0.995], v in [0.005..0.432]
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern"
    "/TransitionRooms/BridgeSign/Textures"
)
OUT_DIR.mkdir(parents=True, exist_ok=True)

FONT_CANDIDATES = [
    Path("D:/FPS3D/FPSGAME/Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf"),
    Path("D:/FPS3D/FPSGAME/Content/UI/CookingManual/Fonts/LXGWWenKai-Regular.ttf"),
    Path("C:/Windows/Fonts/simkai.ttf"),
    Path("C:/Windows/Fonts/msyhbd.ttc"),
]

W, H = 2048, 2048
FRONT_H = 1146  # v in [0.4404..1.000]


def pick_font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    raise FileNotFoundError(f"No Chinese TTF font found in {FONT_CANDIDATES}")


def fbm2d(h: int, w: int, octaves: list[tuple[int, int, float]], seed: int) -> np.ndarray:
    """Fast multi-octave smooth value noise in [0, 1] via PIL bicubic upsampling."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    w_sum = 0.0
    for gh, gw, amp in octaves:
        grid = rng.random((max(2, gh), max(2, gw)), dtype=np.float32)
        im = Image.fromarray((grid * 255.0).astype(np.uint8), mode="L").resize(
            (w, h), resample=Image.Resampling.BICUBIC
        )
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        w_sum += amp
    return np.clip(acc / max(1e-6, w_sum), 0.0, 1.0)


def build_wood_panel(h: int, w: int, seed: int, horizontal: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Generate realistic dark weathered quarry oak (albedo RGB float [0..1], height [0..1], roughness [0..1])."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    if horizontal:
        u = xx / float(w)
        v = yy / float(h)
    else:
        u = yy / float(h)
        v = xx / float(w)

    # Elongated realistic sawn-oak cathedral grain (long straight fibers, gentle oval arch rings — NOT wiggly!)
    if horizontal:
        warp_lo  = fbm2d(h, w, [(5, 2, 0.70), (12, 4, 0.30)], seed=seed + 1)
        warp_hi  = fbm2d(h, w, [(18, 6, 0.65), (42, 14, 0.35)], seed=seed + 2)
        fine_fib = fbm2d(h, w, [(140, 14, 0.50), (360, 28, 0.32), (640, 48, 0.18)], seed=seed + 3)
        streak   = fbm2d(h, w, [(48, 3, 0.60), (120, 6, 0.40)], seed=seed + 5)
    else:
        warp_lo  = fbm2d(h, w, [(2, 5, 0.70), (4, 12, 0.30)], seed=seed + 1)
        warp_hi  = fbm2d(h, w, [(6, 18, 0.65), (14, 42, 0.35)], seed=seed + 2)
        fine_fib = fbm2d(h, w, [(14, 140, 0.50), (28, 360, 0.32), (48, 640, 0.18)], seed=seed + 3)
        streak   = fbm2d(h, w, [(3, 48, 0.60), (6, 120, 0.40)], seed=seed + 5)
    grime = fbm2d(h, w, [(8, 8, 0.5), (24, 24, 0.35), (64, 64, 0.15)], seed=seed + 4)

    # Wood rings & pores (subtle elongated growth rings + crisp linear fiber striations)
    phase = v * 11.5 + (warp_lo - 0.5) * 2.2 + (warp_hi - 0.5) * 0.45
    rings = 0.5 + 0.5 * np.sin(phase * math.tau)
    rings = np.power(rings, 0.85)
    grain = np.clip(0.28 * rings + 0.44 * fine_fib + 0.28 * streak, 0.0, 1.0)

    # Calibrated dark quarry oak (sRGB ~52..108, desaturated warm-grey-brown)
    c_dark = np.array([0.19, 0.145, 0.11], dtype=np.float32)
    c_mid  = np.array([0.33, 0.255, 0.19], dtype=np.float32)
    c_hi   = np.array([0.42, 0.34,  0.26], dtype=np.float32)

    t1 = np.clip(grain * 1.35, 0.0, 1.0)[..., None]
    t2 = np.clip((grain - 0.55) * 2.2, 0.0, 1.0)[..., None]
    rgb = c_dark * (1.0 - t1) + c_mid * t1
    rgb = rgb * (1.0 - t2 * 0.45) + c_hi * (t2 * 0.45)

    # Subtle moisture / cavern mineral weathering
    damp_mask = np.clip((grime - 0.42) * 1.8, 0.0, 1.0)[..., None]
    rgb = rgb * (1.0 - 0.30 * damp_mask) + np.array([0.14, 0.13, 0.12], dtype=np.float32) * (0.22 * damp_mask)

    height = np.clip(0.38 + 0.42 * grain - 0.12 * damp_mask[..., 0], 0.0, 1.0)
    rough = np.clip(0.72 + 0.18 * (1.0 - grain) - 0.10 * damp_mask[..., 0], 0.58, 0.94)
    return rgb, height, rough


def build_iron_patch(h: int, w: int, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Weathered forged cast iron with realistic oxidized rust patches & metallic contrast."""
    n_mac = fbm2d(h, w, [(8, 8, 0.55), (24, 24, 0.30), (64, 64, 0.15)], seed=seed)
    n_pit = fbm2d(h, w, [(48, 48, 0.55), (128, 128, 0.45)], seed=seed + 7)
    rust = np.clip((n_mac - 0.56) * 2.8, 0.0, 1.0)

    c_iron = np.array([0.23, 0.235, 0.245], dtype=np.float32)
    c_rust = np.array([0.34, 0.175, 0.105], dtype=np.float32)
    rgb = c_iron * (1.0 - rust[..., None]) + c_rust * rust[..., None]
    rgb *= (0.86 + 0.28 * n_pit[..., None])

    height = np.clip(0.55 + 0.24 * (n_pit - 0.5) - 0.10 * rust, 0.0, 1.0)
    rough = np.clip(0.34 + 0.16 * (1.0 - n_pit) + 0.34 * rust, 0.30, 0.86)
    metal = np.clip(0.90 - 0.72 * rust, 0.12, 0.94)
    return np.clip(rgb, 0.0, 1.0), height, rough, metal


def build_limestone_patch(h: int, w: int, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cut quarry karst limestone plinth matching White Cliffs Quarry palette."""
    n_mac = fbm2d(h, w, [(6, 6, 0.50), (18, 18, 0.32), (56, 56, 0.18)], seed=seed)
    n_mic = fbm2d(h, w, [(48, 48, 0.55), (140, 140, 0.45)], seed=seed + 11)
    c_lo = np.array([0.27, 0.265, 0.255], dtype=np.float32)
    c_hi = np.array([0.46, 0.445, 0.420], dtype=np.float32)
    t = np.clip(0.62 * n_mac + 0.38 * n_mic, 0.0, 1.0)[..., None]
    rgb = c_lo * (1.0 - t) + c_hi * t
    height = np.clip(0.35 + 0.50 * (0.55 * n_mac + 0.45 * n_mic), 0.0, 1.0)
    rough = np.clip(0.76 + 0.16 * (1.0 - n_mic), 0.70, 0.95)
    return np.clip(rgb, 0.0, 1.0), height, rough


def height_to_dx_normal(h_map: np.ndarray, strength: float = 3.2) -> np.ndarray:
    """Convert [0..1] float heightmap to DirectX (UE5) tangent-space normal map RGB uint8."""
    # Sobel derivatives (y increases downward in image space)
    hp = np.pad(h_map, 1, mode="edge")
    gx = (
        (hp[0:-2, 2:] + 2.0 * hp[1:-1, 2:] + hp[2:, 2:])
        - (hp[0:-2, 0:-2] + 2.0 * hp[1:-1, 0:-2] + hp[2:, 0:-2])
    ) * 0.25
    gy = (
        (hp[2:, 0:-2] + 2.0 * hp[2:, 1:-1] + hp[2:, 2:])
        - (hp[0:-2, 0:-2] + 2.0 * hp[0:-2, 1:-1] + hp[0:-2, 2:])
    ) * 0.25

    # UE5 DirectX normal convention:
    #   +X right -> nx = -gx * s
    #   +Y down  -> ny = -gy * s  (bump top has gy > 0 -> ny < 0 -> dark green on top, bright green on bottom!)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def main():
    bc = np.zeros((H, W, 3), dtype=np.float32)
    h_map = np.full((H, W), 0.5, dtype=np.float32)
    ao = np.ones((H, W), dtype=np.float32)
    rough = np.full((H, W), 0.80, dtype=np.float32)
    metal = np.zeros((H, W), dtype=np.float32)

    # =========================================================================
    # 1) FRONT SIGN FACE (y in [0..FRONT_H], full 2048 x 1146 px)
    # =========================================================================
    fw, fh = W, FRONT_H
    # Three distinct horizontal weathered oak planks (independent seeds -> ZERO vertical wrap seam!)
    plank_splits = [0, 382, 764, fh]
    plank_tints = [
        np.array([1.03, 1.00, 0.97], dtype=np.float32),
        np.array([0.94, 0.95, 0.96], dtype=np.float32),
        np.array([0.99, 0.96, 0.92], dtype=np.float32),
    ]
    yy_f, xx_f = np.mgrid[0:fh, 0:fw].astype(np.float32)
    w_rgb = np.zeros((fh, fw, 3), dtype=np.float32)
    w_h   = np.zeros((fh, fw), dtype=np.float32)
    w_r   = np.zeros((fh, fw), dtype=np.float32)
    for pi in range(3):
        y0, y1 = plank_splits[pi], plank_splits[pi + 1]
        prgb, ph, pr = build_wood_panel(y1 - y0, fw, seed=401 + pi * 17, horizontal=True)
        w_rgb[y0:y1] = prgb * plank_tints[pi][None, None, :]
        w_h[y0:y1]   = ph
        w_r[y0:y1]   = pr

    f_ao = np.ones((fh, fw), dtype=np.float32)
    f_met = np.zeros((fh, fw), dtype=np.float32)

    # Deep V-grooves between planks + subtle rain-drip darkness at top & bottom board borders
    for sy in plank_splits[1:-1]:
        dist = np.abs(yy_f - float(sy))
        groove = np.clip(1.0 - dist / 14.0, 0.0, 1.0) ** 1.6
        w_h -= 0.42 * groove
        f_ao *= (1.0 - 0.58 * groove)
        w_rgb *= (1.0 - 0.52 * groove[..., None])
        w_r = np.clip(w_r + 0.14 * groove, 0.0, 0.97)

    # Dark weathered border vignette & damp rain streak along top/bottom edges (frames the lettering!)
    edge_x = np.minimum(xx_f, fw - 1.0 - xx_f) / 145.0
    edge_y = np.minimum(yy_f, fh - 1.0 - yy_f) / 120.0
    edge_m = 1.0 - np.clip(np.minimum(edge_x, edge_y), 0.0, 1.0)
    f_ao *= (1.0 - 0.36 * (edge_m ** 1.7))
    w_rgb *= (1.0 - 0.34 * (edge_m ** 1.6)[..., None])

    # Recessed framed inner border line (aged carved perimeter groove at 66 px inset)
    in_x = np.minimum(np.abs(xx_f - 66.0), np.abs(xx_f - (fw - 66.0)))
    in_y = np.minimum(np.abs(yy_f - 62.0), np.abs(yy_f - (fh - 62.0)))
    on_box_x = (in_x < 10.0) & (yy_f >= 62.0) & (yy_f <= fh - 62.0)
    on_box_y = (in_y < 10.0) & (xx_f >= 66.0) & (xx_f <= fw - 66.0)
    border_groove = np.where(on_box_x | on_box_y, 1.0 - np.minimum(in_x, in_y) / 10.0, 0.0)
    border_groove = np.clip(border_groove, 0.0, 1.0)
    w_h -= 0.24 * border_groove
    f_ao *= (1.0 - 0.35 * border_groove)
    w_rgb *= (1.0 - 0.32 * border_groove[..., None])

    # Subtle weathered crimson-rust drip smears near lower-left / lower-right corners for eerie mood
    stain_n = fbm2d(fh, fw, [(10, 10, 0.55), (28, 28, 0.30), (72, 72, 0.15)], seed=409)
    stain_m = np.clip((stain_n - 0.58) * 2.4, 0.0, 1.0) * np.clip((yy_f / fh - 0.35) * 1.4, 0.0, 1.0)
    w_rgb = w_rgb * (1.0 - 0.34 * stain_m[..., None]) + np.array([0.24, 0.075, 0.06], dtype=np.float32) * (0.34 * stain_m[..., None])

    # Painted iron corner brackets + dome rivet bosses baked onto front face corners
    iron_f_rgb, iron_f_h, iron_f_r, iron_f_m = build_iron_patch(fh, fw, seed=415)
    bracket_mask = np.zeros((fh, fw), dtype=np.float32)
    rivet_h = np.zeros((fh, fw), dtype=np.float32)
    corners = [
        (0, 0, 1, 1),
        (fw - 1, 0, -1, 1),
        (0, fh - 1, 1, -1),
        (fw - 1, fh - 1, -1, -1),
    ]
    for cx0, cy0, sx, sy in corners:
        dx = (xx_f - cx0) * sx
        dy = (yy_f - cy0) * sy
        in_h_arm = (dx >= 0) & (dx <= 235) & (dy >= 0) & (dy <= 68)
        in_v_arm = (dy >= 0) & (dy <= 215) & (dx >= 0) & (dx <= 68)
        bm_c = np.where(in_h_arm | in_v_arm, 1.0, 0.0)
        bracket_mask = np.maximum(bracket_mask, bm_c)
        # 3 rivets per corner L-bracket
        for rx_off, ry_off in [(34, 34), (175, 34), (34, 158)]:
            rx = cx0 + sx * rx_off
            ry = cy0 + sy * ry_off
            dr = np.sqrt((xx_f - rx) ** 2 + (yy_f - ry) ** 2)
            dome = np.clip(1.0 - (dr / 18.0) ** 2, 0.0, 1.0)
            rivet_h = np.maximum(rivet_h, dome)

    # Soften bracket edge 3px for clean normal bevel
    bm_blur = np.asarray(
        Image.fromarray((bracket_mask * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=2.2)),
        dtype=np.float32,
    ) / 255.0
    bm_ao_halo = np.asarray(
        Image.fromarray((bracket_mask * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=9.0)),
        dtype=np.float32,
    ) / 255.0
    f_ao *= (1.0 - 0.34 * np.clip(bm_ao_halo - bm_blur, 0.0, 1.0))

    w_rgb = w_rgb * (1.0 - bm_blur[..., None]) + iron_f_rgb * bm_blur[..., None]
    w_h   = w_h * (1.0 - bm_blur) + (0.68 + 0.16 * (iron_f_h - 0.5) + 0.28 * rivet_h) * bm_blur
    w_r   = w_r * (1.0 - bm_blur) + iron_f_r * bm_blur
    f_met = f_met * (1.0 - bm_blur) + iron_f_m * bm_blur
    # Highlight rivet dome tops slightly
    w_rgb = np.clip(w_rgb + 0.07 * rivet_h[..., None], 0.0, 1.0)
    w_r   = np.clip(w_r - 0.10 * rivet_h, 0.26, 0.96)

    # =========================================================================
    # 2) CARVED & HAND-PAINTED WARNING CALLIGRAPHY:
    #      Line 1: 「诡异的桥」     (deep weathered crimson-vermilion + crisp bone edge)
    #      Divider: weathered hazard bar + exclamation diamond
    #      Line 2: 「切勿尝试跳跃」 (weathered chalk-bone paint with recessed chisel shadow)
    # =========================================================================
    font_l1 = pick_font(238)
    font_l2 = pick_font(176)

    line1_text = "诡异的桥"
    line2_text = "切勿尝试跳跃"

    def render_text_mask(text: str, font: ImageFont.FreeTypeFont, cy: int, tracking: int = 16, stroke_w: int = 4) -> np.ndarray:
        im = Image.new("L", (fw, fh), 0)
        dr = ImageDraw.Draw(im)
        glyph_ws = []
        max_h = 0
        bboxes = []
        for ch in text:
            bb = dr.textbbox((0, 0), ch, font=font, stroke_width=stroke_w)
            bboxes.append(bb)
            glyph_ws.append(bb[2] - bb[0])
            max_h = max(max_h, bb[3] - bb[1])
        total_w = sum(glyph_ws) + tracking * max(0, len(text) - 1)
        cur_x = (fw - total_w) // 2
        for ch, bb, gw in zip(text, bboxes, glyph_ws):
            y_top = cy - (bb[3] - bb[1]) // 2 - bb[1]
            x_left = cur_x - bb[0]
            dr.text((x_left, y_top), ch, fill=255, font=font, stroke_width=stroke_w, stroke_fill=255)
            cur_x += gw + tracking
        return np.asarray(im, dtype=np.float32) / 255.0

    m_l1 = render_text_mask(line1_text, font_l1, cy=325, tracking=34, stroke_w=5)
    m_l2 = render_text_mask(line2_text, font_l2, cy=820, tracking=20, stroke_w=4)

    # Divider line + subtle hazard diamond emblem centered at y = 576
    div_im = Image.new("L", (fw, fh), 0)
    div_dr = ImageDraw.Draw(div_im)
    div_y = 576
    div_dr.rounded_rectangle((245, div_y - 7, 945, div_y + 7), radius=5, fill=255)
    div_dr.rounded_rectangle((1103, div_y - 7, fw - 245, div_y + 7), radius=5, fill=255)
    # Diamond warning emblem at center (1024, 576)
    cx_d = fw // 2
    r_d = 46
    div_dr.polygon([(cx_d, div_y - r_d), (cx_d + r_d, div_y), (cx_d, div_y + r_d), (cx_d - r_d, div_y)], outline=255, width=10)
    div_dr.rounded_rectangle((cx_d - 6, div_y - 24, cx_d + 6, div_y + 6), radius=3, fill=255)
    div_dr.ellipse((cx_d - 7, div_y + 13, cx_d + 7, div_y + 27), fill=255)
    m_div = np.asarray(div_im, dtype=np.float32) / 255.0

    # Organic paint chip / wood-grain abrasion mask (keeps text 92% solid & super legible, while looking authentically painted on timber!)
    chip_n = fbm2d(fh, fw, [(22, 120, 0.55), (64, 256, 0.45)], seed=433)
    paint_keep = np.clip(0.84 + 0.30 * chip_n - 0.16 * (1.0 - w_h), 0.72, 1.0)

    # Recessed chisel-carved depth & crisp dark halo outline for high readability in dim cave lighting!
    def apply_carved_painted_layer(mask: np.ndarray, paint_rgb: np.ndarray, rim_rgb: np.ndarray | None,
                                   paint_rough: float, carve_depth: float):
        nonlocal w_rgb, w_h, w_r, f_ao
        im_m = Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8), mode="L")
        halo_dark = np.asarray(im_m.filter(ImageFilter.GaussianBlur(radius=9.5)), dtype=np.float32) / 255.0
        halo_tight = np.asarray(im_m.filter(ImageFilter.GaussianBlur(radius=2.8)), dtype=np.float32) / 255.0

        # Dark recessed shadow outline around strokes (massive contrast boost in dim caves!)
        outline = np.clip(halo_dark * 1.15 - mask * 0.9, 0.0, 1.0)
        w_rgb *= (1.0 - 0.58 * outline[..., None])
        f_ao  *= (1.0 - 0.42 * outline)

        # Optional subtle light-caught chisel rim for crimson title
        if rim_rgb is not None:
            rim = np.clip(halo_tight - mask, 0.0, 1.0) * 0.65
            w_rgb = w_rgb * (1.0 - rim[..., None]) + rim_rgb[None, None, :] * rim[..., None]

        # Paint fill modulated gently by wood grain + subtle chalk wear
        eff = np.clip(mask * paint_keep, 0.0, 1.0)
        var_tone = 0.92 + 0.14 * chip_n
        p_col = np.clip(paint_rgb[None, None, :] * var_tone[..., None], 0.0, 1.0)
        w_rgb = w_rgb * (1.0 - eff[..., None]) + p_col * eff[..., None]

        # Carve strokes into wood heightmap (smooth beveled recess -> catches dramatic normal-map edge light!)
        carve_prof = np.asarray(im_m.filter(ImageFilter.GaussianBlur(radius=3.5)), dtype=np.float32) / 255.0
        w_h = np.clip(w_h - carve_depth * carve_prof, 0.0, 1.0)
        w_r = w_r * (1.0 - eff) + (paint_rough + 0.08 * (1.0 - chip_n)) * eff

    # Line 1: 「诡异的桥」 — weathered dried cinnabar crimson (high luminance-balanced red-ochre, readable in cool cave light)
    apply_carved_painted_layer(
        m_l1,
        paint_rgb=np.array([0.74, 0.165, 0.125], dtype=np.float32),
        rim_rgb=np.array([0.52, 0.34, 0.28], dtype=np.float32),
        paint_rough=0.56,
        carve_depth=0.28,
    )
    # Divider & warning diamond: weathered crimson-ochre
    apply_carved_painted_layer(
        m_div,
        paint_rgb=np.array([0.62, 0.17, 0.13], dtype=np.float32),
        rim_rgb=None,
        paint_rough=0.60,
        carve_depth=0.20,
    )
    # Line 2: 「切勿尝试跳跃」 — weathered chalk-bone off-white (instant legibility at 4–6m!)
    apply_carved_painted_layer(
        m_l2,
        paint_rgb=np.array([0.82, 0.785, 0.715], dtype=np.float32),
        rim_rgb=None,
        paint_rough=0.62,
        carve_depth=0.24,
    )

    bc[0:fh, 0:fw] = np.clip(w_rgb, 0.0, 1.0)
    h_map[0:fh, 0:fw] = np.clip(w_h, 0.0, 1.0)
    ao[0:fh, 0:fw] = np.clip(f_ao, 0.25, 1.0)
    rough[0:fh, 0:fw] = np.clip(w_r, 0.25, 0.96)
    metal[0:fh, 0:fw] = np.clip(f_met, 0.0, 1.0)

    # =========================================================================
    # 3) BOTTOM ATLAS REGIONS (y in [1152..2048])
    # =========================================================================
    bh = H - 1152  # 896 px
    # 3a) Oak timber trim/post/back/eave: x in [0..1024]
    tw_rgb, tw_h, tw_r = build_wood_panel(bh, 1024, seed=501, horizontal=False)
    bc[1152:H, 0:1024] = tw_rgb * 0.90
    h_map[1152:H, 0:1024] = tw_h
    ao[1152:H, 0:1024] = 0.88 + 0.12 * tw_h
    rough[1152:H, 0:1024] = np.clip(tw_r + 0.04, 0.62, 0.95)
    metal[1152:H, 0:1024] = 0.0

    # 3b) Forged rusted iron straps/bolts: x in [1024..1536]
    ir_rgb, ir_h, ir_r, ir_m = build_iron_patch(bh, 512, seed=509)
    bc[1152:H, 1024:1536] = ir_rgb
    h_map[1152:H, 1024:1536] = ir_h
    ao[1152:H, 1024:1536] = 0.82 + 0.18 * ir_h
    rough[1152:H, 1024:1536] = ir_r
    metal[1152:H, 1024:1536] = ir_m

    # 3c) Cut quarry limestone plinth: x in [1536..2048]
    st_rgb, st_h, st_r = build_limestone_patch(bh, 512, seed=517)
    bc[1152:H, 1536:2048] = st_rgb
    h_map[1152:H, 1536:2048] = st_h
    ao[1152:H, 1536:2048] = 0.80 + 0.20 * st_h
    rough[1152:H, 1536:2048] = st_r
    metal[1152:H, 1536:2048] = 0.0

    # Pad 6px gutter between y=1146 and y=1152 cleanly
    bc[1146:1152, :] = bc[1145:1146, :]
    h_map[1146:1152, :] = h_map[1145:1146, :]
    ao[1146:1152, :] = ao[1145:1146, :]
    rough[1146:1152, :] = rough[1145:1146, :]
    metal[1146:1152, :] = metal[1145:1146, :]

    # Convert to final PNGs
    bc_u8 = np.clip(bc * 255.0 + 0.5, 0, 255).astype(np.uint8)
    n_u8 = height_to_dx_normal(h_map, strength=3.4)
    orm_u8 = np.stack(
        [
            np.clip(ao * 255.0 + 0.5, 0, 255).astype(np.uint8),
            np.clip(rough * 255.0 + 0.5, 0, 255).astype(np.uint8),
            np.clip(metal * 255.0 + 0.5, 0, 255).astype(np.uint8),
        ],
        axis=-1,
    )

    p_bc = OUT_DIR / "T_CAV_M4_BridgeSign_BC.png"
    p_n  = OUT_DIR / "T_CAV_M4_BridgeSign_N.png"
    p_orm = OUT_DIR / "T_CAV_M4_BridgeSign_ORM.png"
    Image.fromarray(bc_u8, mode="RGB").save(p_bc, compress_level=6)
    Image.fromarray(n_u8, mode="RGB").save(p_n, compress_level=6)
    Image.fromarray(orm_u8, mode="RGB").save(p_orm, compress_level=6)

    # Audit against prop-color-contrast-standard.md (linear luminance & roughness contrast)
    lin = np.power(np.clip(bc, 0.0, 1.0), 2.2)
    lum = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    r_p05, r_p95 = float(np.percentile(rough, 5)), float(np.percentile(rough, 95))
    stats = {
        "bc": str(p_bc),
        "n": str(p_n),
        "orm": str(p_orm),
        "res": [W, H],
        "linear_lum_mean": round(float(lum.mean()), 4),
        "linear_lum_p95": round(float(np.percentile(lum, 95)), 4),
        "roughness_p05": round(r_p05, 4),
        "roughness_p95": round(r_p95, 4),
        "roughness_span": round(r_p95 - r_p05, 4),
        "metallic_max": round(float(metal.max()), 4),
    }
    print("SIGN_TEX_OK", json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
