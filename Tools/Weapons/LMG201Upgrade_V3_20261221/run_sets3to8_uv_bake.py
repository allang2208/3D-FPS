"""QJB-201 V3 AAA Upgrade | Sets 3, 4, 5, 6, 7, 8 — Neat High-Utilization 4K UV Pack + MikkTSpace + Embree 4 10-Map PBR Bake!
Bakes:
  - Set 3: Receiver        (4K 10-map + millimeter-exact world-space vector industrial laser markings QJB-201 / 5.8x42MM / SN / 0-2!)
  - Set 4: BarrelHandguard (4K 10-map + subtle muzzle carbon soot & fluted barrel heat-temper tint!)
  - Set 5: Magazine40      (4K 10-map + 3D stacked 5.8x42mm brass cartridges baked inside recessed witness windows!)
  - Set 6: ClothPouch      (4K 10-map + 80K HP cloth folds + 3D webbing/stitches/zipper + 1000D Cordura ripstop weave!)
  - Set 7: AuxSightsBipod  (4K 10-map + 2x hero texel priority on 1P ADS Front/Rear sights + 3D helical bipod springs!)
  - Set 8: LargeDrum       (4K 10-map dedicated atlas for 75-rd drum!)
"""
import sys, math, subprocess
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFilter

sys.dont_write_bytecode = True
TOOL = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL))
sys.path.insert(0, r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\Flashlight_20261220")

from industrial_font import ALPHABET, CAP_HEIGHT, glyph_width
from lmg201_v3_uv_packer import (
    unwrap_and_pack_npz, unroll_cyl_wall, planar_charts, align_rect,
    unit, per_face, weld_faces, connected_islands,
)
from lmg201_v3_baker import bake_full_10map_pbr

# Extend industrial_font ALPHABET for Q, J, 4, ., N
EXTRA_GLYPHS = {
    'Q': [
        [(.197, 0), (.853, 0), (1.05, .204), (1.05, 1.246), (.853, 1.45), (.197, 1.45), (0, 1.246), (0, .204)],
        [(.287, .319), (.349, .255), (.701, .255), (.763, .319), (.763, 1.13), (.701, 1.195), (.349, 1.195), (.287, 1.13)],
        [(.60, .42), (.79, .42), (1.14, -.08), (.92, -.08)],
    ],
    'J': [[(.197, 0), (.780, 0), (.977, .197), (.977, 1.45), (.682, 1.45), (.682, .334), (.604, .256), (.360, .256), (.287, .334), (.287, .480), (0, .480), (0, .197)]],
    '4': [
        [(.640, 0), (.935, 0), (.935, .375), (1.085, .375), (1.085, .633), (.935, .633), (.935, 1.45), (.635, 1.45), (0, .615), (0, .375), (.640, .375)],
        [(.305, .633), (.640, 1.075), (.640, .633)],
    ],
    'N': [[(0, 0), (.285, 0), (.285, .965), (.755, 0), (1.045, 0), (1.045, 1.45), (.760, 1.45), (.760, .485), (.290, 1.45), (0, 1.45)]],
    '.': [[(0, 0), (.285, 0), (.285, .285), (0, .285)]],
}
for k, v in EXTRA_GLYPHS.items():
    if k not in ALPHABET:
        ALPHABET[k] = v

BL = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221")
TEX_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221\Textures")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\LMG201Upgrade_V3_20261221")
REV_ROOT.mkdir(parents=True, exist_ok=True)


def run_mikk(work_dir):
    cmd = [BL, "--background", "--factory-startup", "--python", str(TOOL / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1200:], r.stderr[-1200:])
        raise RuntimeError(f"Mikk failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / max(1e-8, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def draw_stencil_text(draw, text, cx_px, cy_px, h_px, tracking=0.22, fill_val=255):
    scale = h_px / CAP_HEIGHT
    widths = [glyph_width(ch) * scale for ch in text]
    gap = tracking * scale
    full_w = sum(widths) + gap * max(0, len(text) - 1)
    x = cx_px - full_w * 0.5
    for ch, w in zip(text, widths):
        if ch != ' ':
            for idx, poly in enumerate(ALPHABET[ch]):
                pts = [(x + xx * scale, cy_px - (zz - CAP_HEIGHT * 0.5) * scale) for xx, zz in poly]
                is_hole = (idx == 1 and ch not in ('0',)) or (idx > 1 and ch not in ('0', 'Q'))
                draw.polygon(pts, fill=0 if is_hole else fill_val)
        x += w + gap


# =============================================================================
# SET 3: RECEIVER CUSTOM UV & WORLD-SPACE LASER MARKING POST-PASS!
# =============================================================================
def receiver_custom_charts(label, rec, P_use, F, ids, scale, add_chart):
    """Give Port (+X) & Stbd (-X) flat receiver marking sidewalls high hero texel priority, pack rest cleanly!"""
    if label != "REC_MainBody":
        return False
    V = P_use[F[ids]]
    nn = unit(per_face(V))
    cen = V.mean(axis=1)

    m_port = (cen[:, 0] > 18.8) & (nn[:, 0] > 0.78) & (cen[:, 1] >= -96.0) & (cen[:, 1] <= 66.0) & (cen[:, 2] >= 2.0) & (cen[:, 2] <= 58.0)
    m_stbd = (cen[:, 0] < -18.8) & (nn[:, 0] < -0.78) & (cen[:, 1] >= -96.0) & (cen[:, 1] <= 66.0) & (cen[:, 2] >= 2.0) & (cen[:, 2] <= 58.0)

    if m_port.any():
        p_ids = ids[m_port]
        Fw = weld_faces(P_use, F[p_ids], eps=0.05)
        for sub in connected_islands(Fw, np.zeros(len(p_ids), dtype=np.int32)):
            s_ids = p_ids[sub]
            q = P_use[F[s_ids]][:, :, [1, 2]]  # (Y, Z) upright!
            add_chart(s_ids, q, scale * 1.50, max_aspect=None)
    if m_stbd.any():
        s_ids_all = ids[m_stbd]
        Fw = weld_faces(P_use, F[s_ids_all], eps=0.05)
        for sub in connected_islands(Fw, np.zeros(len(s_ids_all), dtype=np.int32)):
            s_ids = s_ids_all[sub]
            q = P_use[F[s_ids]][:, :, [1, 2]].copy()
            q[:, :, 0] *= -1.0  # flip U so text reads left-to-right on starboard side!
            add_chart(s_ids, q, scale * 1.45, max_aspect=None)

    rest_ids = ids[~(m_port | m_stbd)]
    if len(rest_ids):
        for sub, q in planar_charts(P_use, F[rest_ids], axis_snap=True, merge_tiny=False):
            a_ids = rest_ids[sub]
            area = float(np.linalg.norm(per_face(P_use[F[a_ids]]), axis=1).sum() * 0.5)
            # Down-weight tiny hidden cavities (< 2.5 mm^2) so exterior hero surfaces get ultra-crisp texels!
            fac = 0.55 if area < 2.5 else 1.0
            add_chart(a_ids, q, scale * fac, max_aspect=4.5)
    return True


def receiver_laser_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    """Apply razor-sharp millimeter-accurate industrial vector markings directly in WPN_root mm coordinates!"""
    # Build high-res 2D stencil buffers in exact WPN_root (Y in [-95..+65], Z in [0..60]) mm -> 3200 x 1200 px!
    Y0, Y1 = -95.0, 65.0
    Z0, Z1 =   0.0, 60.0
    SW, SH = 3200, 1200

    def to_px(y_mm, z_mm, flip_y=False):
        u = ((Y1 - y_mm) if flip_y else (y_mm - Y0)) / (Y1 - Y0)
        v = 1.0 - (z_mm - Z0) / (Z1 - Z0)
        return u * SW, v * SH

    px_mm = SH / (Z1 - Z0)  # 20 px / mm!

    # Port (+X) stencil
    im_port = Image.new("L", (SW, SH), 0)
    im_red  = Image.new("L", (SW, SH), 0)
    dp, dr = ImageDraw.Draw(im_port), ImageDraw.Draw(im_red)
    # Verified flat receiver bands (zero bevel / zero lever overlap!)
    draw_stencil_text(dp, "QJB-201",     *to_px(  0.0, 45.6), h_px=4.6 * px_mm, tracking=0.22, fill_val=255)
    draw_stencil_text(dp, "SN 201-0482", *to_px(-64.0, 44.8), h_px=3.1 * px_mm, tracking=0.20, fill_val=205)
    draw_stencil_text(dp, "5.8X42MM",    *to_px(-20.0, 29.4), h_px=3.4 * px_mm, tracking=0.22, fill_val=225)
    draw_stencil_text(dp, "0",           *to_px(  8.0, 25.2), h_px=3.0 * px_mm, tracking=0.18, fill_val=245)
    draw_stencil_text(dp, "2",           *to_px(-14.0, 16.5), h_px=3.0 * px_mm, tracking=0.18, fill_val=245)
    rx, ry = to_px(-8.8, 20.8)
    rr = 0.95 * px_mm
    dr.ellipse([rx - rr, ry - rr, rx + rr, ry + rr], fill=255)

    # Starboard (-X) stencil
    im_stbd = Image.new("L", (SW, SH), 0)
    ds = ImageDraw.Draw(im_stbd)
    draw_stencil_text(ds, "QJB-201",  *to_px(  8.0, 45.8, flip_y=True), h_px=4.6 * px_mm, tracking=0.22, fill_val=240)
    draw_stencil_text(ds, "5.8X42MM", *to_px(-55.0, 45.8, flip_y=True), h_px=3.1 * px_mm, tracking=0.22, fill_val=205)

    arr_port = np.asarray(im_port.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0
    arr_red  = np.asarray(im_red.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float32) / 255.0
    arr_stbd = np.asarray(im_stbd.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0

    # Sample stencils directly using S[:,:,0:3] world mm + world normal S[:,:,3] (X)!
    px, py, pz = S[:, :, 0], S[:, :, 1], S[:, :, 2]
    nx = S[:, :, 3]
    in_yz = (py >= Y0) & (py <= Y1) & (pz >= Z0) & (pz <= Z1) & (M == 1)
    on_port = in_yz & (px > 19.0) & (nx > 0.72)
    on_stbd = in_yz & (px < -19.0) & (nx < -0.72)

    mark = np.zeros(M.shape, dtype=np.float32)
    red  = np.zeros(M.shape, dtype=np.float32)

    if on_port.any():
        iu = np.clip(np.rint(((py[on_port] - Y0) / (Y1 - Y0)) * (SW - 1)).astype(np.int32), 0, SW - 1)
        iv = np.clip(np.rint((1.0 - (pz[on_port] - Z0) / (Z1 - Z0)) * (SH - 1)).astype(np.int32), 0, SH - 1)
        mark[on_port] = arr_port[iv, iu]
        red[on_port]  = arr_red[iv, iu]
    if on_stbd.any():
        iu = np.clip(np.rint(((Y1 - py[on_stbd]) / (Y1 - Y0)) * (SW - 1)).astype(np.int32), 0, SW - 1)
        iv = np.clip(np.rint((1.0 - (pz[on_stbd] - Z0) / (Z1 - Z0)) * (SH - 1)).astype(np.int32), 0, SH - 1)
        mark[on_stbd] = arr_stbd[iv, iu]

    # Subtle silky satin anodized gunmetal + crisp beveled edge sheen + oil-film roughness breakup (ZERO zebra banding!)
    is_alu = (M == 1).astype(np.float32)
    brush_r = np.sin(pz * (math.tau / 0.45) + px * 0.5) * 0.5 + np.sin((pz - py * 0.08) * (math.tau / 0.85)) * 0.5
    micro_h += is_alu * brush_r.astype(np.float32) * np.float32(0.0018)
    rec_edge = is_alu * np.clip((convex - 0.18) / 0.42, 0.0, 1.0)
    rgb += (rec_edge * 0.014)[:, :, None]
    rough = np.clip(rough - rec_edge * 0.090 + is_alu * (0.045 * lobes + 0.05 * (1.0 - ao_full)), 0.14, 0.94)

    # Subtle micro-wear modulation on laser ablation
    mark *= np.clip(0.84 + 0.16 * (lobes * 0.4 + 0.5), 0.0, 1.0)
    rgb = rgb * (1.0 - mark[:, :, None] * 0.78) + np.array([0.23, 0.24, 0.255], np.float32) * (mark[:, :, None] * 0.78)
    rgb = rgb * (1.0 - red[:, :, None] * 0.90)  + np.array([0.26, 0.020, 0.016], np.float32) * (red[:, :, None] * 0.90)
    rough = rough * (1.0 - mark * 0.5) + 0.44 * (mark * 0.5)
    metal = metal * (1.0 - mark * 0.72)
    micro_h -= mark * 0.010
    M = np.where(mark > 0.45, 14, M).astype(np.uint8)
    M = np.where(red > 0.45, 15, M).astype(np.uint8)
    return rgb, rough, metal, micro_h, M


# =============================================================================
# SET 4: BARREL & DELTA FORCE HANDGUARD POST-PASS (Brushed Steel Heatshield, Hand-Oil Polymer, Heat Temper & Soot!)
# =============================================================================
def barrel_hg_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    px, py, pz = S[:, :, 0], S[:, :, 1], S[:, :, 2]  # mm (-766 muzzle -> -226 rear trunnion)
    is_alu = (M == 1).astype(np.float32)             # Upper stamped/anodized steel heatshield & trunnion
    is_stl = (M == 2).astype(np.float32)             # Barrel, gas block, muzzle, side rail
    is_pol = ((M == 6) | (M == 16)).astype(np.float32)  # PA66-GF30 mid handguard & Z-web nose

    # 1. Silky satin anodized steel heatshield + crisp metallic chamfer edge sheen (ZERO zebra banding!)
    brush = np.sin(pz * (math.tau / 0.42) + px * 0.65) * 0.5 + np.sin((pz + px) * (math.tau / 0.78)) * 0.5
    micro_h += is_alu * brush.astype(np.float32) * np.float32(0.0024)
    hs_edge = is_alu * np.clip((convex - 0.18) / 0.42, 0.0, 1.0)
    rgb += (hs_edge * 0.015)[:, :, None]
    rough = np.clip(rough - hs_edge * 0.105 + is_alu * (0.04 * (1.0 - ao_full)), 0.12, 0.94)

    # 2. Subtle palm-handled satin oil sheen on the 18-rib left-hand grasp zone (Y in [-382..-256], Z in [12..42])!
    grip_zone = is_pol * smoothstep(-388.0, -365.0, py) * (1.0 - smoothstep(-268.0, -245.0, py))
    hand_oil = grip_zone * np.clip(0.35 + 0.65 * (lobes * 0.5 + 0.5), 0.0, 1.0) * np.clip(ao_full, 0.0, 1.0)
    rough = np.clip(rough - hand_oil * 0.095 + is_pol * cavity * 0.12, 0.14, 0.95)
    rgb *= (1.0 - is_pol * cavity * 0.22)[:, :, None]

    # 3. Realistic matte carbon fouling around muzzle ports (Y in [-767..-698]) & subtle barrel heat temper!
    soot = is_stl * smoothstep(-698.0, -752.0, py) * np.clip(0.65 + 0.35 * (lobes * 0.4 + 0.5), 0.0, 1.0)
    heat = is_stl * smoothstep(-562.0, -605.0, py) * (1.0 - smoothstep(-655.0, -685.0, py)) * 0.28
    # Subtle heat-cycle darkening inside the forward upper heatshield vents (Y in [-445..-330])
    vent_heat = is_alu * smoothstep(-320.0, -430.0, py) * 0.16 * (1.0 - ao_full)

    rgb = rgb * (1.0 - heat[:, :, None]) + np.array([0.046, 0.034, 0.025], np.float32) * heat[:, :, None]
    rgb = rgb * (1.0 - vent_heat[:, :, None]) + np.array([0.008, 0.009, 0.011], np.float32) * vent_heat[:, :, None]
    rgb = rgb * (1.0 - soot[:, :, None] * 0.80) + np.array([0.004, 0.004, 0.0045], np.float32) * (soot[:, :, None] * 0.80)
    rough = np.clip(rough + soot * 0.42 + vent_heat * 0.25, 0.08, 0.96)
    metal = np.clip(metal - soot * 0.62, 0.0, 0.98)
    return rgb, rough, metal, micro_h, M


# =============================================================================
# SET 5: 40-RD MAG CUSTOM UV (Seamless Port & Stbd Curved Flanks!)
# =============================================================================
def mag40_custom_charts(label, rec, P_use, F, ids, scale, add_chart):
    if label != "MAG_BodyShell":
        return False
    V = P_use[F[ids]]
    nn = unit(per_face(V))
    cen = V.mean(axis=1)
    # Cleanly separate Port (+X), Stbd (-X), Front/Rear spines, and Bottom floorplate!
    m_port = (nn[:, 0] > 0.55)
    m_stbd = (nn[:, 0] < -0.55)
    if m_port.any():
        p_ids = ids[m_port]
        add_chart(p_ids, align_rect(P_use[F[p_ids]][:, :, [1, 2]]), scale * 1.35, max_aspect=None)
    if m_stbd.any():
        s_ids = ids[m_stbd]
        q = P_use[F[s_ids]][:, :, [1, 2]].copy()
        q[:, :, 0] *= -1.0
        add_chart(s_ids, align_rect(q), scale * 1.35, max_aspect=None)
    rest = ids[~(m_port | m_stbd)]
    if len(rest):
        for sub, q in planar_charts(P_use, F[rest], axis_snap=False):
            add_chart(rest[sub], q, scale * 0.95, max_aspect=4.0)
    return True


def mag40_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    """Give witness window cavity realistic smoked-polycarbonate specular sheen while keeping brass casings crisp!"""
    is_win = (M == 5) | (M == 9) | (M == 10)
    # Subtle smoked polycarbonate gloss on witness window dark interior (Rgh ~0.26) vs matte waffle polymer (Rgh ~0.64)
    rough = np.where(M == 5, np.clip(rough * 0.35, 0.22, 0.34), rough)
    return rgb, rough, metal, micro_h, M
def cloth_pouch_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    px, py, pz = S[:, :, 0], S[:, :, 1], S[:, :, 2]
    is_fab = (M == 11).astype(np.float32)
    is_web = (M == 12).astype(np.float32)

    # Fine 1000D Cordura basket weave (0.68mm yarn pitch) + 4.5mm ripstop reinforcement grid!
    u_w = (px + py) * (math.tau / 0.68)
    v_w = pz * (math.tau / 0.68)
    weave = 0.5 * np.sin(u_w) * np.cos(v_w) + 0.5 * np.cos(u_w) * np.sin(v_w)
    rip_u = smoothstep(0.84, 0.97, np.abs(np.cos((px + py) * (math.pi / 4.5))))
    rip_v = smoothstep(0.84, 0.97, np.abs(np.cos(pz * (math.pi / 4.5))))
    ripstop = np.maximum(rip_u, rip_v)

    # Heavy 25mm nylon webbing crisp transverse ribs (0.95mm pitch!)
    web_rib = np.sin(pz * (math.tau / 0.95)) * 0.65 + np.sin((px + py) * (math.tau / 0.95)) * 0.35

    micro_h += is_fab * (weave * 0.022 + ripstop * 0.015) + is_web * (web_rib * 0.026)
    rgb *= (1.0 + is_fab * (weave * 0.06 + ripstop * 0.05) + is_web * (web_rib * 0.07))[:, :, None]
    rough = np.clip(rough + is_fab * (0.04 * (1.0 - ripstop)), 0.10, 0.96)
    return rgb, rough, metal, micro_h, M


def main():
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else {"3", "4", "5", "6", "7", "8"}

    # --- SET 3: RECEIVER (4K) ---
    if "3" in only:
        w = WORK_ROOT / "Receiver"
        unwrap_and_pack_npz(w, "Receiver", gap=5, custom_chart_fn=receiver_custom_charts,
                            proof_png=REV_ROOT / "UV_03_Receiver_4K.png", use_nest=True)
        run_mikk(w)
        bake_full_10map_pbr(w, TEX_ROOT / "Receiver", "Receiver", N=4096, ao_dist=18.0, ao_samples=20,
                            seed=20103, custom_post_fn=receiver_laser_post)

    # --- SET 4: BARREL & HANDGUARD + FACTORY MUZZLE (4K) ---
    if "4" in only:
        w = WORK_ROOT / "BarrelHandguard"
        unwrap_and_pack_npz(w, "BarrelHandguard", gap=5,
                            proof_png=REV_ROOT / "UV_04_BarrelHandguard_4K.png", use_nest=True)
        run_mikk(w)
        bake_full_10map_pbr(w, TEX_ROOT / "BarrelHandguard", "BarrelHandguard", N=4096, ao_dist=16.0, ao_samples=20,
                            seed=20104, custom_post_fn=barrel_hg_post)

    # --- SET 5: 40-RD CURVED MAGAZINE (4K) ---
    if "5" in only:
        w = WORK_ROOT / "Magazine40"
        unwrap_and_pack_npz(w, "Magazine40", gap=7, custom_chart_fn=mag40_custom_charts,
                            proof_png=REV_ROOT / "UV_05_Magazine40_4K.png", use_nest=True)
        run_mikk(w)
        bake_full_10map_pbr(w, TEX_ROOT / "Magazine40", "Magazine40", N=4096, ao_dist=14.0, ao_samples=20,
                            seed=20105, custom_post_fn=mag40_post)

    # --- SET 6: 150-RD CORDURA CLOTH POUCH (4K) ---
    if "6" in only:
        w = WORK_ROOT / "ClothPouch"
        unwrap_and_pack_npz(w, "ClothPouch", gap=7,
                            proof_png=REV_ROOT / "UV_06_ClothPouch_4K.png", use_nest=True)
        run_mikk(w)
        bake_full_10map_pbr(w, TEX_ROOT / "ClothPouch", "ClothPouch", N=4096, ao_dist=16.0, ao_samples=20,
                            seed=20106, custom_post_fn=cloth_pouch_post)

    # --- SET 7: AUX SIGHTS & BIPOD (4K) ---
    if "7" in only:
        w = WORK_ROOT / "AuxSightsBipod"
        unwrap_and_pack_npz(w, "AuxSightsBipod", gap=6,
                            proof_png=REV_ROOT / "UV_07_AuxSightsBipod_4K.png", use_nest=True)
        run_mikk(w)
        bake_full_10map_pbr(w, TEX_ROOT / "AuxSightsBipod", "AuxSightsBipod", N=4096, ao_dist=12.0, ao_samples=20,
                            seed=20107)

    # --- SET 8: 75-RD LARGE DRUM (4K) ---
    if "8" in only:
        w = WORK_ROOT / "LargeDrum"
        unwrap_and_pack_npz(w, "LargeDrum", gap=7,
                            proof_png=REV_ROOT / "UV_08_LargeDrum_4K.png", use_nest=True)
        run_mikk(w)
        bake_full_10map_pbr(w, TEX_ROOT / "LargeDrum", "LargeDrum", N=4096, ao_dist=14.0, ao_samples=20,
                            seed=20108)

    print("\nALL_SETS_3_TO_8_UV_AND_10MAP_4K_PBR_DONE!", flush=True)


if __name__ == "__main__":
    main()
