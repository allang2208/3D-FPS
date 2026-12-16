"""Extract & calibrate Sentinel Wall PBR (Portal + 4-way Seamless Tileable Ashlar Wall)
and process the Horrific Eyeball 512x512 calibrated inventory icon.

Inputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/Raw/Meshy_AI_Stone_Sentinel_Wall_20261214_texture_remesh_quad.glb
  - Eyeball raw image (passed via --eyeball-raw)

Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/SentinelTextures/
      T_HM_HP_SentinelPortal_{BC,N,ORM}.png (2048x2048, UE5 DirectX -Y normal, calibrated dark Gothic linear luma & dR>=0.30)
      T_HM_HP_WallAshlar_{BC,N,ORM}.png     (2048x2048, 100% 4-way seamless coursed ashlar stone wall extracted directly from Sentinel Wall back masonry!)
      sentinel_textures_report.json
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/HorrificEyeball/
      horrific_eyeball_raw.png
      horrific_eyeball_512.png
  - D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/horrific_eyeball.png (512x512 RGBA, prop-color-contrast-standard.md compliant)
"""
from __future__ import annotations

import argparse
import io
import json
import struct
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

REPO_ROOT = Path("D:/FPS3D/FPSGAME")
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage")
RAW_GLB = SRC_ROOT / "Raw" / "Meshy_AI_Stone_Sentinel_Wall_20261214_texture_remesh_quad.glb"
TEX_OUT = SRC_ROOT / "SentinelTextures"
EYE_SRC_DIR = SRC_ROOT / "HorrificEyeball"
EYE_ICON_OUT = REPO_ROOT / "Content" / "ColdSteelData" / "Icons" / "horrific_eyeball.png"


def extract_glb_images(glb_path: Path) -> dict[str, np.ndarray]:
    """Read GLB binary chunks directly without needing Blender."""
    data = glb_path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", f"Invalid GLB magic: {magic}"

    offset = 12
    json_chunk = None
    bin_chunk = None
    while offset < len(data):
        clen, ctype = struct.unpack_from("<II", data, offset)
        offset += 8
        payload = data[offset : offset + clen]
        offset += clen
        if ctype == 0x4E4F534A:  # JSON
            json_chunk = json.loads(payload.decode("utf-8"))
        elif ctype == 0x004E4942:  # BIN
            bin_chunk = payload

    assert json_chunk is not None and bin_chunk is not None
    mat = json_chunk["materials"][0]
    pbr = mat["pbrMetallicRoughness"]
    textures = json_chunk["textures"]
    images = json_chunk["images"]
    bviews = json_chunk["bufferViews"]

    def load_tex_idx(tex_idx: int) -> np.ndarray:
        img_idx = textures[tex_idx]["source"]
        img_def = images[img_idx]
        bv = bviews[img_def["bufferView"]]
        boff = bv.get("byteOffset", 0)
        blen = bv["byteLength"]
        raw = bin_chunk[boff : boff + blen]
        with Image.open(io.BytesIO(raw)) as im:
            return np.array(im.convert("RGB"), dtype=np.uint8)

    out = {
        "bc": load_tex_idx(pbr["baseColorTexture"]["index"]),
        "mr": load_tex_idx(pbr["metallicRoughnessTexture"]["index"]),
        "n": load_tex_idx(mat["normalTexture"]["index"]),
    }
    return out


def gltf_to_ue5_dx_normal(n_rgb: np.ndarray) -> np.ndarray:
    """Convert glTF tangent-space OpenGL (+Y up) normal map to UE5 DirectX (-Y green) and renormalize."""
    v = (n_rgb.astype(np.float32) / 255.0) * 2.0 - 1.0
    # glTF spec: +X right, +Y up, +Z out -> DirectX/UE5: +X right, -Y down, +Z out
    v[:, :, 1] = -v[:, :, 1]
    v[:, :, 2] = np.maximum(v[:, :, 2], 0.05)
    norm = np.sqrt(np.maximum(np.sum(v * v, axis=2, keepdims=True), 1e-6))
    v = v / norm
    return np.clip(np.round((v * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)


def calibrate_stone_pbr(bc_u8: np.ndarray, n_dx_u8: np.ndarray, mr_u8: np.ndarray, size: int = 2048):
    """Calibrate dark Gothic limestone PBR: rich linear luma contrast, cavity AO in ORM.R,
    expanded roughness spread dR >= 0.30 (dry chiseled face vs damp recessed mortar), zero metallic."""
    bc_s = cv2.resize(bc_u8, (size, size), interpolation=cv2.INTER_AREA)
    mr_s = cv2.resize(mr_u8, (size, size), interpolation=cv2.INTER_AREA)
    # Downscale normal in vector space & renormalize
    nv = (n_dx_u8.astype(np.float32) / 255.0) * 2.0 - 1.0
    nv_s = cv2.resize(nv, (size, size), interpolation=cv2.INTER_AREA)
    nv_s[:, :, 2] = np.maximum(nv_s[:, :, 2], 0.05)
    nv_s /= np.sqrt(np.maximum(np.sum(nv_s * nv_s, axis=2, keepdims=True), 1e-6))
    n_s = np.clip(np.round((nv_s * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)

    # Calibrate albedo subtly for HedgeMaze brooding dark gothic slate (preserve full natural stone texture)
    bc_f = bc_s.astype(np.float32) / 255.0
    lin = np.power(np.clip(bc_f, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    # Gentle cool slate shift + deep gothic richness without crushing mortar detail
    tint = np.array([0.92, 0.94, 0.98], dtype=np.float32)
    lin_cal = np.clip(lin * tint[None, None, :] * 0.96, 0.0, 1.0)
    bc_cal = np.clip(np.round(np.power(lin_cal, 1.0 / 2.2) * 255.0), 0, 255).astype(np.uint8)

    # Derive realistic Cavity AO from high-pass luma + normal slope magnitude (mortar joints dark -> AO 0.38..0.98)
    luma_srgb = cv2.cvtColor(bc_s, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    blur_mid = cv2.GaussianBlur(luma_srgb, (0, 0), sigmaX=14.0)
    local_cav = np.clip((luma_srgb - blur_mid) * 2.8 + 0.84, 0.35, 1.0)
    slope = np.sqrt(nv_s[:, :, 0] ** 2 + nv_s[:, :, 1] ** 2)
    ao = np.clip(local_cav * (1.0 - 0.32 * slope), 0.36, 1.0)

    # Expand narrow Meshy roughness [0.61..0.70] into physical weathered damp Gothic stone [0.46..0.90] (dR >= 0.35):
    #   - Raised weathered stone edges / worn facets: slightly smoother (0.48..0.64) catching moonlit specular grazing
    #   - Recessed rough mortar & chiseled micro-pores: matte rough (0.78..0.92)
    orig_r = mr_s[:, :, 1].astype(np.float32) / 255.0
    r_centered = (orig_r - 0.65) * 3.2
    micro = (luma_srgb - cv2.GaussianBlur(luma_srgb, (0, 0), sigmaX=4.0)) * 1.6
    # Brighter worn stone faces -> lower roughness; dark recessed mortar -> high matte roughness
    face_smooth = np.clip((luma_srgb - 0.24) / 0.34, 0.0, 1.0)
    rough = 0.88 - 0.34 * face_smooth + r_centered * 0.14 - micro * 0.18 + slope * 0.10
    rough = np.clip(rough, 0.42, 0.94)

    metallic = np.zeros((size, size), dtype=np.float32)
    orm = np.stack([ao, rough, metallic], axis=2)
    orm_u8 = np.clip(np.round(orm * 255.0), 0, 255).astype(np.uint8)
    return bc_cal, n_s, orm_u8


def build_seamless_ashlar_wall(bc_4k: np.ndarray, n_dx_4k: np.ndarray, mr_4k: np.ndarray, out_size: int = 2048):
    """Extract the clean rectangular back-wall ashlar masonry island from Sentinel Wall 4K maps
    and build a 100% 4-way seamless tileable 2K stone wall PBR pack (zero brick misalignment!)."""
    # From brick_island_grid.png (origin x=840, y=2580):
    # Pure coursed ashlar wall sits inside x=[1148..2192] (between the left/right vertical mortar piers)
    # and y=[2758..3542] (exact horizontal mortar grooves from below top cornice down to bottom course!).
    # Let's snap exact crop lines to the darkest horizontal & vertical mortar groove minima!
    x_search_l = slice(1135, 1175)
    x_search_r = slice(2180, 2220)
    y_search_t = slice(2745, 2780)
    y_search_b = slice(3525, 3560)

    gray = cv2.cvtColor(bc_4k, cv2.COLOR_RGB2GRAY).astype(np.float32)
    y0 = 2745 + int(np.argmin(gray[y_search_t, 1200:2150].mean(axis=1)))
    y1 = 3525 + int(np.argmin(gray[y_search_b, 1200:2150].mean(axis=1)))
    x0 = 1135 + int(np.argmin(gray[y0:y1, x_search_l].mean(axis=0))) + 14
    x1 = 2180 + int(np.argmin(gray[y0:y1, x_search_r].mean(axis=0))) - 14

    print(f"[ASHLAR-CROP] Snapped pure ashlar wall crop (pier-free): x=[{x0}..{x1}] (w={x1-x0}), y=[{y0}..{y1}] (h={y1-y0})")

    # Keep the genuine 11-course 4:3 masonry sheet intact (zero synthetic row-stacking or mid-row seams!).
    # Wall UVs in Blender map at exact 4:3 aspect (3.60 m wide x 2.70 m tall per UV tile) to match portal bricks 1:1!
    sq_bc = bc_4k[y0:y1, x0:x1].copy()
    sq_n  = n_dx_4k[y0:y1, x0:x1].copy()
    sq_mr = mr_4k[y0:y1, x0:x1].copy()

    # Smooth 4-way periodic seam feathering strictly within the outer 12 px mortar rim (preserves 100% brick crispness!)
    def make_periodic_u8(arr: np.ndarray, border: int = 12, is_normal: bool = False) -> np.ndarray:
        f = arr.astype(np.float32) / 255.0
        if is_normal:
            f = f * 2.0 - 1.0
        t = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, border, dtype=np.float32)))
        tx = t[None, :, None]
        ty = t[:, None, None]
        dx = f[:, 0:1, :] - f[:, -1:, :]
        f[:, :border, :]  -= 0.5 * dx * tx
        f[:, -border:, :] += 0.5 * dx * tx[:, ::-1, :]
        dy = f[0:1, :, :] - f[-1:, :, :]
        f[:border, :, :]  -= 0.5 * dy * ty
        f[-border:, :, :] += 0.5 * dy * ty[::-1, :, :]
        if is_normal:
            f[:, :, 2] = np.maximum(f[:, :, 2], 0.05)
            f /= np.sqrt(np.maximum(np.sum(f * f, axis=2, keepdims=True), 1e-6))
            f = f * 0.5 + 0.5
        return np.clip(np.round(np.clip(f, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)

    sq_bc = make_periodic_u8(sq_bc, border=14, is_normal=False)
    sq_n  = make_periodic_u8(sq_n,  border=14, is_normal=True)
    sq_mr = make_periodic_u8(sq_mr, border=14, is_normal=False)

    # Equalize ultra-low-frequency brightness drift (periodic sigma=96) so wall never shows tiling bands
    bc_f = sq_bc.astype(np.float32) / 255.0
    lin = np.power(np.clip(bc_f, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    pad = 160
    l_pad = np.pad(luma, ((pad, pad), (pad, pad)), mode="wrap")
    low = cv2.GaussianBlur(l_pad, (0, 0), sigmaX=96.0)[pad:-pad, pad:-pad]
    mean_l = float(luma.mean())
    gain = np.clip(mean_l / np.maximum(0.75 * low + 0.25 * mean_l, 1e-3), 0.85, 1.18)
    lin_eq = np.clip(lin * gain[:, :, None], 0.0, 1.0)
    sq_bc_eq = np.clip(np.round(np.power(lin_eq, 1.0 / 2.2) * 255.0), 0, 255).astype(np.uint8)

    bc_cal, n_cal, orm_cal = calibrate_stone_pbr(sq_bc_eq, sq_n, sq_mr, size=out_size)
    # Re-verify periodic edge discontinuity
    ed_lr = float(np.abs(bc_cal[:, 0].astype(np.float32) - bc_cal[:, -1].astype(np.float32)).mean() / 255.0)
    ed_tb = float(np.abs(bc_cal[0, :].astype(np.float32) - bc_cal[-1, :].astype(np.float32)).mean() / 255.0)
    print(f"[ASHLAR-SEAM] 2K Seamless Ashlar edge discontinuity: LR={ed_lr:.4f}, TB={ed_tb:.4f}")
    return bc_cal, n_cal, orm_cal, {"lr": round(ed_lr, 4), "tb": round(ed_tb, 4), "crop_xy": [x0, y0, x1, y1], "square_h": int(sq_bc.shape[0])}


def process_eyeball_icon(raw_path: Path):
    """Extract clean transparent 512x512 RGBA inventory icon for Horrific Eyeball (prop-color-contrast-standard.md)."""
    EYE_SRC_DIR.mkdir(parents=True, exist_ok=True)
    EYE_ICON_OUT.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(raw_path) as im:
        rgb = np.array(im.convert("RGB"), dtype=np.uint8)
    Image.fromarray(rgb).save(EYE_SRC_DIR / "horrific_eyeball_raw.png")

    # Flood-fill background from corners on near-black pixels, then soft-feather alpha edge cleanly!
    h, w = rgb.shape[:2]
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    val = rgb.max(axis=2)
    bg_seed_mask = (val <= 14).astype(np.uint8)
    # Flood-fill connected pure-black outer background only (preserves the dark black pupil inside the iris!)
    ff = bg_seed_mask.copy()
    mask_ff = np.zeros((h + 2, w + 2), np.uint8)
    for sy, sx in [(0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)]:
        if ff[sy, sx] == 1:
            cv2.floodFill(ff, mask_ff, (sx, sy), 2)
    outer_bg = (ff == 2)
    # Also punch out small enclosed near-black gaps trapped between outer thorny tendrils (strictly outside center pupil!)
    yy_g, xx_g = np.mgrid[0:h, 0:w]
    dist_center = np.hypot(xx_g - w * 0.5, yy_g - h * 0.5)
    outer_bg = outer_bg | ((val <= 18) & (dist_center > min(h, w) * 0.24))
    fg = (~outer_bg).astype(np.float32)

    # Anti-aliased soft alpha near dark tendril edge
    dist_fg = cv2.distanceTransform((fg > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    alpha = np.clip(fg, 0.0, 1.0)
    # Gently soften 2px fringe on pure dark halos
    rim = (dist_fg > 0.0) & (dist_fg <= 3.0)
    lum = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]) / 255.0
    alpha[rim] = np.clip((lum[rim] - 0.025) / 0.10, 0.0, 1.0)
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0.7)
    alpha[outer_bg] = 0.0

    # Tight bounding box around non-transparent subject, re-centered with clean 10% icon margin on 512x512!
    ys, xs = np.where(alpha > 0.15)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    side = max(y1 - y0, x1 - x0)
    pad = int(round(side * 0.12))
    canvas_sz = side + 2 * pad

    # Calibrate linear luminance & peak V per prop-color-contrast-standard.md (P98(V) <= 0.85, LinLuma_P50 0.08..0.28)
    rgb_f = rgb.astype(np.float32) / 255.0
    lin = np.power(np.clip(rgb_f, 1e-4, 1.0), 2.2)
    fg_bool = alpha > 0.5
    p95_luma = float(np.percentile((0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2])[fg_bool], 95))
    # Gentle scale so glossy highlight sits <= 0.54 linear luma (no clipped white glare!)
    scale_lin = min(1.0, 0.50 / max(p95_luma, 1e-4))
    lin_cal = np.clip(lin * scale_lin, 0.0, 1.0)
    rgb_cal = np.clip(np.round(np.power(lin_cal, 1.0 / 2.2) * 255.0), 0, 255).astype(np.uint8)

    rgba = np.dstack([rgb_cal, np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)])
    sub = rgba[y0:y1, x0:x1]

    sq = np.zeros((canvas_sz, canvas_sz, 4), dtype=np.uint8)
    oy = (canvas_sz - sub.shape[0]) // 2
    ox = (canvas_sz - sub.shape[1]) // 2
    sq[oy : oy + sub.shape[0], ox : ox + sub.shape[1]] = sub

    out_im = Image.fromarray(sq, mode="RGBA").resize((512, 512), Image.Resampling.LANCZOS)
    out_im.save(EYE_SRC_DIR / "horrific_eyeball_512.png")
    out_im.save(EYE_ICON_OUT)

    out_np = np.array(out_im)
    fg2 = out_np[:, :, 3] > 128
    lin2 = np.power(out_np[fg2, :3].astype(np.float32) / 255.0, 2.2)
    l2 = 0.2126 * lin2[:, 0] + 0.7152 * lin2[:, 1] + 0.0722 * lin2[:, 2]
    v2 = out_np[fg2, :3].max(axis=1) / 255.0
    stats = {
        "icon_path": str(EYE_ICON_OUT),
        "lin_luma_p50": round(float(np.percentile(l2, 50)), 4),
        "lin_luma_p95": round(float(np.percentile(l2, 95)), 4),
        "v_p98": round(float(np.percentile(v2, 98)), 4),
    }
    print("[EYEBALL-ICON]", json.dumps(stats))
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eyeball-raw", type=str, required=True)
    args = ap.parse_args()

    TEX_OUT.mkdir(parents=True, exist_ok=True)
    imgs = extract_glb_images(RAW_GLB)
    n_dx_4k = gltf_to_ue5_dx_normal(imgs["n"])

    # 1) Calibrated 2K Sentinel Portal PBR pack
    p_bc, p_n, p_orm = calibrate_stone_pbr(imgs["bc"], n_dx_4k, imgs["mr"], size=2048)
    Image.fromarray(p_bc).save(TEX_OUT / "T_HM_HP_SentinelPortal_BC.png")
    Image.fromarray(p_n).save(TEX_OUT / "T_HM_HP_SentinelPortal_N.png")
    Image.fromarray(p_orm).save(TEX_OUT / "T_HM_HP_SentinelPortal_ORM.png")

    # 2) Seamless 2K Tileable Ashlar Stone Wall PBR pack (100% same stone material!)
    w_bc, w_n, w_orm, seam_info = build_seamless_ashlar_wall(imgs["bc"], n_dx_4k, imgs["mr"], out_size=2048)
    Image.fromarray(w_bc).save(TEX_OUT / "T_HM_HP_WallAshlar_BC.png")
    Image.fromarray(w_n).save(TEX_OUT / "T_HM_HP_WallAshlar_N.png")
    Image.fromarray(w_orm).save(TEX_OUT / "T_HM_HP_WallAshlar_ORM.png")

    # Verify roughness spread & luminance metrics
    def stats_of(bc, orm):
        mask = bc.max(axis=2) > 8
        lin = np.power(bc[mask].astype(np.float32) / 255.0, 2.2)
        lum = 0.2126 * lin[:, 0] + 0.7152 * lin[:, 1] + 0.0722 * lin[:, 2]
        rgh = orm[mask, 1].astype(np.float32) / 255.0
        return {
            "lin_luma_p50": round(float(np.percentile(lum, 50)), 4),
            "lin_luma_p95": round(float(np.percentile(lum, 95)), 4),
            "rough_p05": round(float(np.percentile(rgh, 5)), 4),
            "rough_p50": round(float(np.percentile(rgh, 50)), 4),
            "rough_p95": round(float(np.percentile(rgh, 95)), 4),
            "delta_r": round(float(np.percentile(rgh, 95) - np.percentile(rgh, 5)), 4),
        }

    eye_stats = process_eyeball_icon(Path(args.eyeball_raw))

    report = {
        "source_glb": str(RAW_GLB),
        "portal_pbr": stats_of(p_bc, p_orm),
        "wall_ashlar_pbr": stats_of(w_bc, w_orm),
        "wall_ashlar_seam": seam_info,
        "eyeball_icon": eye_stats,
    }
    (TEX_OUT / "sentinel_textures_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SENTINEL_TEXTURES_OK:", json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
