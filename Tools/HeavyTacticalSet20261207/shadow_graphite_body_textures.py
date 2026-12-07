"""Unified Shadow Graphite 2K/4K PBR Texture Suite for TS01-H Heavy Tactical Set:
  1. Meshy Heavy Armor 4K Calibration (`H1_HeavyArmor_{BaseColor,NormalGL,ORM}.png`):
     Deepens neutral mid-grey albedo to cohesive Shadow Graphite while preserving muted
     burnt-orange radio dial & dark-red shoulder strobe accents; packs clean UE5 ORM.
  2. Combat Undershirt (`H1_PS_*`, 7 families)
  3. Heavy Tactical Trousers (`H1_FT_*`, 6 families — molded dark hard-shell ballistic knee pads!)
  4. Heavy Tactical Gloves (`H1_CG_*`, 7 families — 2x2 woven CARBON-FIBER knuckle guard + TS01-H patch!)
  5. Heavy Tactical Boots (`H1_RB_*`, 8 families — dark nubuck, obsidian TPU, gunmetal speed-lace hooks!)
  6. Bicep Tactical Display Unit (`H1_BicepSensor_*` — matte obsidian polymer + recessed glass + burnt-orange anodized frame!)
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

P = Path(r"D:\FPS3D\FPSGAME")
OUT = P / "SourceAssets/HeavyTacticalSet20261207"
MESHY_GLB = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\HeavyTacticalSet20261207\MeshySource\Meshy_AI_tactical_vest_quad_100k_20261207_texture_remesh_quad.glb")
MESHY_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\HeavyTacticalSet20261207\MeshySource\ExtractedTextures")


def ensure_meshy_extracted_textures():
    if (MESHY_TEX / "texture_0.png").exists() and (MESHY_TEX / "texture_0_metallic_roughness.png").exists() and (MESHY_TEX / "normal.png").exists():
        return
    import struct
    MESHY_TEX.mkdir(parents=True, exist_ok=True)
    raw = MESHY_GLB.read_bytes()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + jlen].decode("utf-8"))
    boff = 20 + jlen + 8
    bviews = gltf.get("bufferViews", [])
    imgs = gltf.get("images", [])
    texs = gltf.get("textures", [])
    m0 = gltf["materials"][0]
    pbr = m0.get("pbrMetallicRoughness", {})
    role_map = {}
    if "baseColorTexture" in pbr:
        role_map[texs[pbr["baseColorTexture"]["index"]]["source"]] = "texture_0.png"
    if "metallicRoughnessTexture" in pbr:
        role_map[texs[pbr["metallicRoughnessTexture"]["index"]]["source"]] = "texture_0_metallic_roughness.png"
    if "normalTexture" in m0:
        role_map[texs[m0["normalTexture"]["index"]]["source"]] = "normal.png"
    for idx, im in enumerate(imgs):
        bv = bviews[im["bufferView"]]
        start = boff + bv.get("byteOffset", 0)
        blob = raw[start : start + bv["byteLength"]]
        fn = role_map.get(idx, f"img_{idx}.png")
        (MESHY_TEX / fn).write_bytes(blob)
    print(f"  Extracted {len(imgs)} permanent Meshy 4K source textures -> {MESHY_TEX} ({role_map})", flush=True)


def unit_noise(rng, n, sigma):
    f = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), sigma, mode="wrap")
    return np.clip((f - f.mean()) / max(float(f.std()), 1e-7), -3.0, 3.0) / 3.0


def height_to_normal_gl(h, span_cm, max_slope=0.64, lp_sigma=0.60):
    n = h.shape[0]
    h_lp = gaussian_filter(h.astype(np.float32), lp_sigma, mode="wrap") if lp_sigma > 0 else h.astype(np.float32)
    px = span_cm / float(n)
    dx = (np.roll(h_lp, -1, axis=1) - np.roll(h_lp, 1, axis=1)) / (2.0 * px)
    dy = (np.roll(h_lp, -1, axis=0) - np.roll(h_lp, 1, axis=0)) / (2.0 * px)
    slope = np.sqrt(dx * dx + dy * dy)
    cap = np.maximum(1.0, slope / max_slope)
    dx /= cap
    dy /= cap
    nrm = np.stack((-dx, dy, np.ones_like(dx)), axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    z_mean = float(nrm[:, :, 2].mean())
    if z_mean < 0.88:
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
    print(f"  SHADOW {prefix:18s} {bc_u8.shape[0]:4d}px sRGB={mean_bc} normZ={z_mean:.4f} rough={float(rough.mean()):.3f} metal={float(metal.mean()):.3f}", flush=True)
    return digests


def calibrate_meshy_heavy_armor():
    ensure_meshy_extracted_textures()
    print("\n=== 1. Calibrating Meshy 4K Heavy Armor PBR -> Shadow Graphite ===", flush=True)
    tex_out = OUT / "HeavyVest/Textures"
    tex_out.mkdir(parents=True, exist_ok=True)

    bc = np.asarray(Image.open(MESHY_TEX / "texture_0.png").convert("RGB"), dtype=np.float32) / 255.0
    mr = np.asarray(Image.open(MESHY_TEX / "texture_0_metallic_roughness.png").convert("RGB"), dtype=np.float32) / 255.0
    nrm_raw = np.asarray(Image.open(MESHY_TEX / "normal.png").convert("RGB"), dtype=np.float32)

    # Detect warm tactical accents (burnt-orange left-hip radio dial & muted dark-red right-shoulder strobe)
    cmax = bc.max(axis=2)
    cmin = bc.min(axis=2)
    sat = (cmax - cmin) / np.maximum(cmax, 1e-4)
    warm_accent = np.clip((sat - 0.12) / 0.18, 0.0, 1.0) * np.clip((bc[:, :, 0] - bc[:, :, 2] - 0.03) / 0.06, 0.0, 1.0)
    warm_accent = warm_accent[:, :, None]

    # Calibrate Meshy 4K albedo to deep unified neutral Shadow Graphite (matches Helmet/Trousers/Boots under outdoor sun,
    # compresses bright-white Meshy cable/side-pouch highlight cleanly, lifts deep MOLLE crevices to prevent black crush!)
    lum = 0.299 * bc[:, :, 0] + 0.587 * bc[:, :, 1] + 0.114 * bc[:, :, 2]
    sg_lum = np.power(np.clip(lum, 0.0, 1.0), 0.86) * 0.96
    valid_px = lum > 0.006
    sg_lum = np.where(valid_px, np.clip(sg_lum, 0.115 + 0.08 * lum, 0.44), sg_lum)
    sg_rgb = np.stack([sg_lum * 0.99, sg_lum * 0.995, sg_lum * 1.01], axis=-1)
    # Keep warm burnt-orange radio dial & muted dark-red shoulder strobe crisp and natural
    accent_rgb = np.clip(bc * 1.15, 0.0, 1.0)
    bc_cal = np.clip(sg_rgb * (1.0 - warm_accent) + accent_rgb * warm_accent, 0.0, 1.0)

    # Subtle cavity AO derived from local high-pass luminance (never crushes back assault pack, crispens MOLLE slits!)
    blur_lum = gaussian_filter(lum, sigma=9.0)
    cavity = np.clip(1.0 + (lum - blur_lum) * 1.15, 0.56, 1.0)
    mr_r = mr[:, :, 0]
    has_ao = float(mr_r.std()) > 0.02
    ao = np.clip((0.46 * mr_r + 0.54 * cavity) if has_ao else (0.78 + 0.22 * cavity), 0.48, 1.0)

    # Sharpen roughness separation across ballistic plate / Cordura webbing / buckles & zippers
    rough_raw = mr[:, :, 1]
    metal_raw = mr[:, :, 2]
    rough = np.clip(rough_raw * 0.84 + 0.10 * (1.0 - metal_raw) - 0.08 * np.clip((lum - 0.26) * 2.0, 0.0, 1.0), 0.24, 0.90)
    metal = np.clip(metal_raw, 0.0, 0.90)

    # Verify & normalize Meshy normal map (glTF standard = OpenGL +Y up -> UE flip_green_channel=True)
    n_vec = (nrm_raw / 255.0) * 2.0 - 1.0
    n_vec[:, :, 2] = np.maximum(n_vec[:, :, 2], 0.05)
    n_vec /= np.maximum(np.linalg.norm(n_vec, axis=2, keepdims=True), 1e-6)
    z_mean = float(n_vec[:, :, 2].mean())
    nrm_u8 = np.uint8(np.clip(np.rint((n_vec * 0.5 + 0.5) * 255.0), 0, 255))

    save_trio(tex_out, "H1_HeavyArmor", bc_cal * 255.0, nrm_u8, ao, rough, metal, z_mean)


def make_tile_surface(kind, rgb, rough, metal, n, span_cm, seed):
    rng = np.random.default_rng(seed)
    yy, xx = np.indices((n, n), dtype=np.float32) / float(n)
    macro = unit_noise(rng, n, max(2.0, n / 28.0))
    mid = unit_noise(rng, n, max(1.2, n / 90.0))
    grit = unit_noise(rng, n, max(0.8, n / 320.0))
    fine = unit_noise(rng, n, max(0.6, n / 640.0))

    base = np.broadcast_to(np.asarray(rgb, np.float32), (n, n, 3)).copy()
    h = 0.0022 * grit + 0.0008 * fine
    r = np.full((n, n), rough, dtype=np.float32) + 0.024 * mid + 0.014 * grit
    m = np.full((n, n), metal, dtype=np.float32)
    ao = np.full((n, n), 0.985, dtype=np.float32)
    tau = 2.0 * math.pi

    if kind == "ripstop":
        cells = 16.0
        twill = 0.5 + 0.5 * np.sin(tau * (xx * cells * 9.0 + yy * cells * 9.0))
        weft = 0.5 + 0.5 * np.sin(tau * xx * cells * 9.0) * np.sin(tau * yy * cells * 9.0)
        rx = np.exp(-((np.sin(math.pi * xx * cells)) ** 2) / 0.036)
        ry = np.exp(-((np.sin(math.pi * yy * cells)) ** 2) / 0.036)
        grid = np.maximum(rx, ry)
        rx_c = np.exp(-((np.sin(math.pi * xx * cells) - 0.24) ** 2) / 0.018) + np.exp(-((np.sin(math.pi * xx * cells) + 0.24) ** 2) / 0.018)
        ry_c = np.exp(-((np.sin(math.pi * yy * cells) - 0.24) ** 2) / 0.018) + np.exp(-((np.sin(math.pi * yy * cells) + 0.24) ** 2) / 0.018)
        crev = np.clip(np.maximum(rx_c, ry_c), 0.0, 1.0)
        h = 0.0046 * twill + 0.0030 * weft + 0.0145 * grid - 0.0035 * crev + 0.0014 * grit
        base *= (0.935 + 0.065 * twill + 0.105 * grid - 0.038 * crev + 0.018 * macro + 0.016 * mid)[:, :, None]
        ao = np.clip(0.84 + 0.10 * twill + 0.07 * grid - 0.08 * crev, 0.70, 1.0)
        r = np.clip(rough - 0.05 * grid + 0.03 * crev + 0.025 * mid + 0.015 * grit, 0.60, 0.96)

    elif kind == "jersey_pique":
        kx, ky = 48.0, 58.0
        pique = (0.5 + 0.5 * np.cos(tau * xx * kx)) * (0.5 + 0.5 * np.cos(tau * yy * ky))
        stagger = (0.5 + 0.5 * np.cos(tau * (xx * kx + 0.5))) * (0.5 + 0.5 * np.cos(tau * (yy * ky + 0.5)))
        wale = 0.5 + 0.5 * np.cos(tau * xx * 112.0)
        cell = np.maximum(pique, stagger * 0.90)
        h = 0.0155 * cell + 0.0040 * wale + 0.0020 * grit
        base *= (0.88 + 0.18 * cell + 0.035 * wale + 0.020 * macro + 0.016 * mid)[:, :, None]
        ao = np.clip(0.77 + 0.21 * cell, 0.68, 1.0)
        r = np.clip(rough + 0.055 * (1.0 - cell) + 0.02 * mid, 0.70, 0.96)

    elif kind == "heavy_cordura":
        f = 58.0
        cx = (np.floor(xx * f).astype(np.int32) + np.floor(yy * f).astype(np.int32)) & 1
        wh = (0.5 + 0.5 * np.cos(tau * xx * f)) * (0.72 + 0.28 * np.cos(tau * yy * f * 0.5))
        wf = (0.5 + 0.5 * np.cos(tau * yy * f)) * (0.72 + 0.28 * np.cos(tau * xx * f * 0.5))
        cord = np.where(cx == 0, wh, wf)
        pebble = unit_noise(rng, n, max(1.0, n / 190.0))
        h = 0.0135 * cord + 0.0040 * pebble + 0.0018 * grit
        base *= (0.90 + 0.17 * cord + 0.028 * pebble + 0.018 * macro)[:, :, None]
        ao = np.clip(0.80 + 0.18 * cord, 0.68, 1.0)
        r = np.clip(rough - 0.05 * cord + 0.03 * mid, 0.50, 0.94)

    elif kind == "knee_armor_shell":
        # Molded semi-matte hard ballistic polymer knee armor shell (matches Turnaround Box 04!)
        peb1 = unit_noise(rng, n, max(1.0, n / 160.0))
        peb2 = unit_noise(rng, n, max(0.7, n / 360.0))
        grain = 0.55 * np.maximum(peb1 + 0.12, 0.0) + 0.45 * peb2
        h = 0.0075 * grain + 0.0018 * fine
        base *= (0.94 + 0.09 * grain + 0.022 * macro)[:, :, None]
        ao = np.clip(0.90 + 0.08 * grain, 0.78, 1.0)
        r = np.clip(rough + 0.06 * peb1 + 0.025 * grit, 0.40, 0.68)

    elif kind == "carbon_fiber":
        # Bold readable 2x2 twill woven CARBON-FIBER knuckle guard (crisp clear-coat weave at 1P & 3P distances!)
        cells = 18.0
        ix = np.floor(xx * cells).astype(np.int32)
        iy = np.floor(yy * cells).astype(np.int32)
        is_warp = (((ix + iy) % 4) < 2)
        fx = (xx * cells) % 1.0
        fy = (yy * cells) % 1.0
        warp_h = np.sin(math.pi * fx) * (0.72 + 0.28 * np.cos(tau * fy * 0.5)) + 0.12 * np.sin(tau * fx * 7.0)
        weft_h = np.sin(math.pi * fy) * (0.72 + 0.28 * np.cos(tau * fx * 0.5)) + 0.12 * np.sin(tau * fy * 7.0)
        cf_h = np.where(is_warp, warp_h, weft_h).astype(np.float32)
        aniso = np.where(is_warp, 1.34, 0.66).astype(np.float32)
        h = 0.0110 * cf_h + 0.0008 * fine
        base = base * (aniso * (0.84 + 0.28 * cf_h) + 0.02 * macro)[:, :, None]
        ao = np.clip(0.80 + 0.19 * cf_h, 0.68, 1.0)
        r = np.clip(rough + np.where(is_warp, -0.06, 0.08) + 0.015 * grit, 0.18, 0.42)
        m = np.full((n, n), 0.18, dtype=np.float32)

    elif kind == "tactical_oled_screen":
        # Realistic dark tactical OLED display face (subtle recessed glass grid + telemetry bars + signal reticle)
        img = Image.new("RGB", (n, n), (24, 34, 42))
        dr = ImageDraw.Draw(img)
        # Subtle micro-grid lines
        step = max(16, n // 12)
        for p_xy in range(step, n, step):
            dr.line([(p_xy, int(n * 0.12)), (p_xy, int(n * 0.88))], fill=(32, 46, 56), width=1)
            dr.line([(int(n * 0.10), p_xy), (int(n * 0.90), p_xy)], fill=(32, 46, 56), width=1)
        # Crisp thin bezel border & corner ticks
        b0, b1 = int(n * 0.08), int(n * 0.92)
        dr.rectangle([b0, b0, b1, b1], outline=(56, 86, 102), width=max(2, n // 180))
        # Signal bars top-right + subtle tactical waveform & horizon ticks
        for k in range(4):
            bx = int(n * (0.68 + k * 0.045))
            bh = int(n * (0.04 + k * 0.025))
            dr.rectangle([bx, int(n * 0.24) - bh, bx + int(n * 0.028), int(n * 0.24)], fill=(96, 152, 174))
        # Subtle amber/orange status indicator dot matching the CNC frame
        dr.ellipse([int(n * 0.14), int(n * 0.15), int(n * 0.21), int(n * 0.22)], fill=(210, 118, 54))
        # Horizon crosshair & telemetry trace
        pts_w = []
        for ix_w in range(24):
            tx = int(n * (0.14 + 0.72 * ix_w / 23.0))
            ty = int(n * (0.60 - 0.12 * math.sin(ix_w * 0.65) - 0.05 * math.cos(ix_w * 1.4)))
            pts_w.append((tx, ty))
        dr.line(pts_w, fill=(84, 140, 162), width=max(2, n // 140))
        dr.rectangle([int(n * 0.14), int(n * 0.76), int(n * 0.56), int(n * 0.82)], fill=(54, 86, 102))
        base = np.asarray(img, dtype=np.float32) * (0.94 + 0.06 * macro)[:, :, None]
        h = 0.0006 * fine
        ao = np.full((n, n), 0.96, dtype=np.float32)
        r = np.clip(np.full((n, n), 0.14, dtype=np.float32) + 0.03 * grit, 0.08, 0.24)
        m = np.full((n, n), 0.08, dtype=np.float32)

    elif kind == "stretch_rib":
        rib = 0.5 + 0.5 * np.cos(tau * yy * 44.0 + 0.22 * mid)
        micro = 0.5 + 0.5 * np.cos(tau * xx * 108.0)
        h = 0.0175 * rib + 0.0042 * micro + 0.0018 * grit
        base *= (0.89 + 0.17 * rib + 0.035 * micro + 0.018 * macro)[:, :, None]
        ao = np.clip(0.77 + 0.21 * rib, 0.66, 1.0)
        r = np.clip(rough + 0.045 * (1.0 - rib) + 0.02 * mid, 0.68, 0.96)

    elif kind == "webbing":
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
        kx, ky = 34.0, 42.0
        a = (0.5 + 0.5 * np.cos(tau * xx * kx)) * (0.5 + 0.5 * np.cos(tau * yy * ky))
        b = (0.5 + 0.5 * np.cos(tau * (xx * kx + 0.5))) * (0.5 + 0.5 * np.cos(tau * (yy * ky + 0.5)))
        mesh = np.maximum(a, b)
        h = 0.0110 * mesh + 0.0020 * grit
        base *= (0.895 + 0.17 * mesh + 0.018 * macro + 0.016 * mid)[:, :, None]
        ao = np.clip(0.79 + 0.19 * mesh, 0.68, 1.0)
        r = np.clip(rough + 0.045 * (1.0 - mesh) + 0.02 * mid, 0.68, 0.95)

    elif kind == "suede_nubuck":
        nap_dir = gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), (0.9, 3.6), mode="wrap")
        nap_dir = np.clip(nap_dir / max(float(nap_dir.std()), 1e-6), -3.0, 3.0) / 3.0
        micro_velvet = unit_noise(rng, n, max(0.7, n / 420.0))
        fine_pore = unit_noise(rng, n, max(0.6, n / 680.0))
        gentle_brush = unit_noise(rng, n, max(4.0, n / 44.0))
        h = 0.0058 * nap_dir + 0.0036 * micro_velvet + 0.0014 * fine_pore
        base *= (1.0 + 0.055 * nap_dir + 0.042 * micro_velvet + 0.024 * gentle_brush)[:, :, None]
        ao = np.clip(0.91 + 0.07 * nap_dir + 0.03 * micro_velvet, 0.80, 1.0)
        r = np.clip(rough + 0.045 * nap_dir + 0.03 * micro_velvet, 0.74, 0.95)

    elif kind == "tpu_pebble":
        peb = unit_noise(rng, n, max(0.9, n / 210.0))
        h = 0.0068 * peb + 0.0020 * fine
        base *= (1.0 + 0.048 * peb + 0.018 * macro)[:, :, None]
        r = np.clip(rough + 0.055 * peb + 0.02 * mid, 0.42, 0.72)

    elif kind == "vibram_rubber":
        peb = unit_noise(rng, n, max(1.0, n / 180.0))
        dust = np.maximum(0.0, unit_noise(rng, n, max(3.0, n / 46.0)))
        h = 0.0082 * peb + 0.0026 * grit
        base = base * (1.0 + 0.058 * peb + 0.025 * mid)[:, :, None] + np.array([14.0, 15.0, 17.0], np.float32) * (0.24 * dust[:, :, None])
        r = np.clip(rough + 0.055 * dust + 0.035 * grit, 0.62, 0.92)

    elif kind == "braid_lace":
        b1 = np.cos(tau * (xx * 38.0 + yy * 38.0))
        b2 = np.cos(tau * (xx * 38.0 - yy * 38.0))
        br = 0.5 + 0.5 * b1 * b2
        h = 0.0095 * br + 0.0014 * grit
        base *= (0.90 + 0.18 * br + 0.02 * macro)[:, :, None]
        ao = np.clip(0.84 + 0.15 * br, 0.72, 1.0)
        r = np.clip(rough + 0.03 * (1.0 - br), 0.68, 0.94)

    elif kind == "metal_hardware":
        brush = 0.5 + 0.5 * np.sin(tau * yy * 180.0 + 0.6 * mid)
        h = 0.0012 * brush + 0.0008 * grit
        base *= (0.95 + 0.08 * brush + 0.03 * macro)[:, :, None]
        r = np.clip(rough + 0.04 * macro - 0.03 * brush + 0.02 * grit, 0.22, 0.46)

    elif kind == "thread":
        tw = 0.5 + 0.5 * np.sin(tau * (xx * 42.0 + yy * 18.0))
        h = 0.0055 * tw + 0.0012 * grit
        base *= (0.94 + 0.11 * tw + 0.02 * macro)[:, :, None]
        r = np.clip(rough + 0.03 * (1.0 - tw), 0.64, 0.90)

    elif kind == "glove_label":
        art = Image.new("L", (n, n), 0)
        dr = ImageDraw.Draw(art)
        dr.rounded_rectangle([int(n * 0.04), int(n * 0.05), int(n * 0.96), int(n * 0.95)], radius=int(n * 0.04), outline=185, width=max(4, n // 110))
        dr.rounded_rectangle([int(n * 0.07), int(n * 0.08), int(n * 0.93), int(n * 0.92)], radius=int(n * 0.028), outline=120, width=max(2, n // 240))
        for side in (-1, 1):
            for k in range(5):
                bx = int(n * (0.11 + k * 0.028)) if side < 0 else int(n * (0.89 - k * 0.028))
                dx = int(n * 0.028) * side
                dr.line([(bx, int(n * 0.30)), (bx + dx, int(n * 0.66))], fill=175, width=max(4, n // 70))
        font_p = r"C:\Windows\Fonts\bahnschrift.ttf"
        if not Path(font_p).is_file():
            font_p = r"C:\Windows\Fonts\arialbd.ttf"
        def draw_txt(txt, yc, tw, th, fill):
            fnt = ImageFont.truetype(font_p, 180)
            bb = fnt.getbbox(txt)
            g = Image.new("L", (bb[2] - bb[0] + 6, bb[3] - bb[1] + 6), 0)
            ImageDraw.Draw(g).text((2 - bb[0], 2 - bb[1]), txt, font=fnt, fill=fill, stroke_width=2)
            g = g.resize((tw, th), Image.Resampling.LANCZOS)
            art.paste(g, ((n - tw) // 2, yc))
        draw_txt("TS01-H", int(n * 0.27), int(n * 0.46), int(n * 0.30), 235)
        dr.rectangle([int(n * 0.26), int(n * 0.625), int(n * 0.74), int(n * 0.638)], fill=190)
        draw_txt("HEAVY SPEC", int(n * 0.685), int(n * 0.42), int(n * 0.095), 195)
        rel = np.asarray(art, dtype=np.float32) / 255.0
        rel_sm = gaussian_filter(rel, 1.4)
        peb = unit_noise(rng, n, max(0.9, n / 260.0))
        h = 0.0085 * rel_sm + 0.0025 * peb
        mark_rgb = np.array([128.0, 134.0, 142.0], np.float32)
        base = base * (1.0 + 0.025 * peb + 0.015 * macro)[:, :, None]
        base = base * (1.0 - 0.80 * rel[:, :, None]) + mark_rgb[None, None, :] * (0.80 * rel[:, :, None])
        r = np.clip(rough - 0.14 * rel + 0.03 * peb, 0.42, 0.80)
        ao = np.clip(0.96 - 0.08 * np.abs(rel - rel_sm), 0.82, 1.0)

    nrm_u8, z_mean = height_to_normal_gl(h, span_cm, max_slope=0.66, lp_sigma=0.58)
    return base, nrm_u8, ao, r, m, z_mean


def build_piece(subdir, prefix, tile_cm, specs, seed_base):
    print(f"\n=== Authoring {subdir} ({prefix}*) ===", flush=True)
    tex_dir = OUT / subdir / "Textures"
    for i, (name, kind, rgb, rough, metal, res) in enumerate(specs):
        base, nrm, ao, r, m, zm = make_tile_surface(kind, rgb, rough, metal, res, tile_cm, seed_base + i * 997)
        save_trio(tex_dir, f"{prefix}{name}", base, nrm, ao, r, m, zm)


def main():
    calibrate_meshy_heavy_armor()

    # 2. Shadow Graphite Combat Undershirt (H1_PS_* — optimized for hero 1P arms/forearms + 3P harmony!)
    build_piece("Undershirt", "H1_PS_", 8.0, [
        ("Ripstop",       "ripstop",          (70, 71, 74), 0.80, 0.00, 2048),
        ("Jersey",        "jersey_pique",     (44, 45, 47), 0.88, 0.00, 2048),
        ("Reinforcement", "heavy_cordura",    (46, 47, 50), 0.74, 0.00, 2048),
        ("Loop",          "loop_pile",        (56, 57, 59), 0.90, 0.00, 1024),
        ("Binding",       "webbing",          (45, 46, 49), 0.80, 0.00, 1024),
        ("Thread",        "thread",           (76, 77, 79), 0.78, 0.00,  512),
        ("Hardware",      "metal_hardware",   (142,146,152),0.26, 0.88,  512),
    ], 202612072)

    # 3. Shadow Graphite Heavy Tactical Trousers (H1_FT_* — matte Cordura knee liner + dedicated 3D Hard Knee Shell!)
    build_piece("Trousers", "H1_FT_", 8.0, [
        ("Ripstop",       "ripstop",          (68, 69, 71), 0.83, 0.00, 2048),
        ("Reinforcement", "heavy_cordura",    (48, 49, 51), 0.84, 0.00, 2048),
        ("Stretch",       "stretch_rib",      (38, 39, 41), 0.86, 0.00, 2048),
        ("Webbing",       "webbing",          (42, 43, 45), 0.80, 0.00, 1024),
        ("KneeShell",     "knee_armor_shell", (34, 35, 38), 0.40, 0.06, 1024),
        ("Thread",        "thread",           (74, 75, 77), 0.78, 0.00,  512),
        ("Hardware",      "metal_hardware",   (142,145,150),0.28, 0.88,  512),
    ], 202612073)

    # 4. Shadow Graphite Heavy Tactical Gloves (H1_CG_* — hero 1P close-up crispness + bold 2x2 CARBON-FIBER knuckle guard!)
    build_piece("Gloves", "H1_CG_", 4.0, [
        ("Knit",          "glove_knit",       (63, 64, 67), 0.81, 0.00, 2048),
        ("Stretch",       "stretch_rib",      (42, 43, 46), 0.84, 0.00, 1024),
        ("Suede",         "suede_nubuck",     (46, 47, 50), 0.86, 0.00, 2048),
        ("Rubber",        "carbon_fiber",     (58, 60, 65), 0.25, 0.20, 1024),
        ("Webbing",       "webbing",          (46, 47, 49), 0.82, 0.00, 1024),
        ("Thread",        "thread",           (70, 71, 73), 0.78, 0.00,  512),
        ("Label",         "glove_label",      (48, 50, 54), 0.56, 0.00, 1024),
    ], 202612074)

    # 5. Shadow Graphite Heavy Tactical Boots (H1_RB_* — 5-tier crisp material contrast matching Concept Box 05!)
    build_piece("Boots", "H1_RB_", 4.0, [
        ("Suede",         "suede_nubuck",     (74, 75, 77), 0.86, 0.00, 2048),
        ("Textile",       "heavy_cordura",    (52, 53, 56), 0.80, 0.00, 2048),
        ("Frame",         "tpu_pebble",       (32, 33, 36), 0.42, 0.04, 1024),
        ("Outsole",       "vibram_rubber",    (28, 29, 31), 0.76, 0.00, 1024),
        ("Lace",          "braid_lace",       (84, 86, 89), 0.78, 0.00, 1024),
        ("Lining",        "glove_knit",       (38, 39, 42), 0.88, 0.00, 1024),
        ("Hardware",      "metal_hardware",   (150,154,160),0.25, 0.90,  512),
        ("Thread",        "thread",           (68, 69, 71), 0.78, 0.00,  512),
    ], 202612075)

    # 6. Bicep Tactical Display Unit accent textures (vibrant anodized burnt-orange CNC frame + matte housing + dark OLED display)
    build_piece("HeavyVest", "H1_BS_", 4.0, [
        ("Body",          "tpu_pebble",         (40, 41, 44), 0.46, 0.08,  512),
        ("OrangeFrame",   "metal_hardware",     (228,112, 38),0.34, 0.52,  512),
        ("Screen",        "tactical_oled_screen",(30, 44, 54),0.14, 0.08,  512),
    ], 202612076)

    print("\nALL_SHADOW_GRAPHITE_TEXTURES_READY!", flush=True)


if __name__ == "__main__":
    main()
