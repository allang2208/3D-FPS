"""Author SupportBeamBrute V10 AAA Hit & Ground-Slam VFX Assets.

Upgrades from V6:
  - Exports/VFX/SM_SupportBeam_RockChunk.fbx     (sculpted angular dark mine-slate chunk, clean triplanar UVs)
  - Exports/VFX/SM_SupportBeam_WoodSplinter.fbx  (NEW! sculpted jagged torn-oak timber splinter replacing BasicShapes/Cube!)
  - VFX/Textures/T_SupportBeam_MineRock_{BC,N,ORM}.png (1024x1024 high-contrast fractured dark mine slate + quartz veins)
  - VFX/Textures/T_SupportBeam_SlamCrack_{BC,N,Mask}.png (1024x1024 high-relief shattered impact crater decal + bevelled ridges)
  - VFX/Textures/T_SupportBeam_SlamWave.png      (1024x1024 razor-detailed radial dust shockwave w/ blast filaments)
  - VFX/Textures/T_SupportBeam_SlamDust.png      (1024x1024 RGBA multi-octave turbulent billowing mine-dust cloud w/ wispy edges)
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute")
TEX_DIR = SRC / "VFX" / "Textures"
EXP_DIR = SRC / "Exports" / "VFX"
TEX_DIR.mkdir(parents=True, exist_ok=True)
EXP_DIR.mkdir(parents=True, exist_ok=True)


def fbm2d(h: int, w: int, octaves: int = 6, base_freq: int = 4, persistence: float = 0.54, seed: int = 42) -> np.ndarray:
    from PIL import Image
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        fh = max(2, min(h, base_freq * (2 ** o)))
        fw = max(2, min(w, base_freq * (2 ** o)))
        grid = rng.random((fh, fw), dtype=np.float32)
        im = Image.fromarray((grid * 255.0).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        norm += amp
        amp *= persistence
    return np.clip(acc / max(1e-6, norm), 0.0, 1.0)


def domain_warp_fbm(n: int, base_freq: int, octaves: int, warp_px: float, seed: int) -> np.ndarray:
    wx = (fbm2d(n, n, octaves=4, base_freq=max(2, base_freq), seed=seed + 11) - 0.5) * 2.0 * warp_px
    wy = (fbm2d(n, n, octaves=4, base_freq=max(2, base_freq), seed=seed + 29) - 0.5) * 2.0 * warp_px
    raw = fbm2d(n, n, octaves=octaves, base_freq=base_freq, seed=seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    sx = np.clip(xx + wx, 0, n - 1).astype(np.int32)
    sy = np.clip(yy + wy, 0, n - 1).astype(np.int32)
    return raw[sy, sx]


def height_to_normal(hmap: np.ndarray, strength: float = 6.0) -> np.ndarray:
    gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, -gy, np.ones_like(hmap)
    l = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    rgb = np.stack([(nx / l) * 0.5 + 0.5, (ny / l) * 0.5 + 0.5, (nz / l) * 0.5 + 0.5], axis=-1)
    return (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)


def generate_textures() -> None:
    from PIL import Image, ImageDraw, ImageFilter

    # =========================================================================
    # 1) High-Contrast Fractured Mine Slate / Basalt Rock PBR (1024x1024)
    # =========================================================================
    N = 1024
    base_n = domain_warp_fbm(N, base_freq=5, octaves=6, warp_px=42.0, seed=101)
    detail_n = fbm2d(N, N, octaves=6, base_freq=18, persistence=0.58, seed=202)
    micro_n = fbm2d(N, N, octaves=4, base_freq=64, persistence=0.55, seed=211)
    # Sharp fracture seams (ridged multifractal)
    ridge1 = 1.0 - np.abs(base_n * 2.0 - 1.0)
    ridge2 = 1.0 - np.abs(detail_n * 2.0 - 1.0)
    faults = np.clip((ridge1 ** 5.5) * 0.9 + (ridge2 ** 6.0) * 0.45, 0.0, 1.0)
    # Quartz / chipped pale mineral edge highlights
    vein_src = domain_warp_fbm(N, base_freq=7, octaves=5, warp_px=55.0, seed=223)
    quartz = np.clip((1.0 - np.abs(vein_src * 2.0 - 1.0)) ** 10.0, 0.0, 1.0)

    hmap = np.clip(0.54 * base_n + 0.30 * detail_n + 0.16 * micro_n - 0.36 * faults + 0.08 * quartz, 0.0, 1.0)
    # Authentic PBR weathered dark mine-slate / granite [0.28..0.68 sRGB] + dusty mineral edges + matte roughness!
    chip_hi = np.clip((hmap - 0.50) / 0.38, 0.0, 1.0)
    ochre_pocket = np.clip((0.46 - base_n) * 2.0, 0.0, 1.0) * (1.0 - faults * 0.55)
    cr_dark = np.clip(1.0 - faults * 0.72, 0.24, 1.0)

    r = np.clip((0.38 + 0.30 * hmap + 0.16 * chip_hi + 0.08 * ochre_pocket + 0.22 * quartz) * cr_dark, 0.16, 0.90)
    g = np.clip((0.37 + 0.29 * hmap + 0.15 * chip_hi + 0.07 * ochre_pocket + 0.21 * quartz) * cr_dark, 0.15, 0.88)
    b = np.clip((0.35 + 0.27 * hmap + 0.14 * chip_hi + 0.05 * ochre_pocket + 0.20 * quartz) * cr_dark, 0.14, 0.86)
    Image.fromarray((np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)).save(TEX_DIR / "T_SupportBeam_MineRock_BC.png")
    Image.fromarray(height_to_normal(hmap, strength=10.5)).save(TEX_DIR / "T_SupportBeam_MineRock_N.png")
    ao = np.clip(0.40 + 0.60 * hmap - 0.26 * faults, 0.22, 1.0)
    rough = np.clip(0.78 + 0.18 * (1.0 - chip_hi) - 0.08 * quartz + 0.05 * faults, 0.70, 0.98)
    metal = np.zeros_like(hmap)
    Image.fromarray((np.stack([ao, rough, metal], axis=-1) * 255.0).astype(np.uint8)).save(TEX_DIR / "T_SupportBeam_MineRock_ORM.png")

    # =========================================================================
    # 2) Shattered Stone Impact Crater Decal (1024x1024 BC + Normal + Mask)
    # =========================================================================
    C = 1024
    yy, xx = np.mgrid[0:C, 0:C].astype(np.float32)
    nx = (xx - C * 0.5) / (C * 0.5)
    ny = (yy - C * 0.5) / (C * 0.5)
    rad = np.sqrt(nx * nx + ny * ny)
    noise_c = domain_warp_fbm(C, base_freq=6, octaves=5, warp_px=28.0, seed=303)
    grit = fbm2d(C, C, octaves=6, base_freq=24, persistence=0.56, seed=319)

    crack_im = Image.new("L", (C, C), 0)
    rim_im = Image.new("L", (C, C), 0)
    dr = ImageDraw.Draw(crack_im)
    dr_rim = ImageDraw.Draw(rim_im)
    rng = np.random.default_rng(77)
    cx, cy = C * 0.5, C * 0.5

    # Draw 15 jagged radiating cracks + chipped lip edges + concentric slab breaks
    ray_pts = []
    for i in range(15):
        a_cur = (2.0 * math.pi * i / 15.0) + rng.uniform(-0.11, 0.11)
        max_r = rng.uniform(0.58, 0.86) * (C * 0.5)
        px, py = cx, cy
        steps = 22
        step_len = max_r / float(steps)
        pts = [(px, py)]
        for s in range(1, steps + 1):
            frac = s / float(steps)
            a_cur += rng.uniform(-0.16, 0.16)
            qx = px + math.cos(a_cur) * step_len
            qy = py + math.sin(a_cur) * step_len
            w_line = max(2, int(round(15 * ((1.0 - frac * 0.84) ** 1.15))))
            dr_rim.line([(px, py), (qx, qy)], fill=210, width=w_line + 12)
            dr.line([(px, py), (qx, qy)], fill=255, width=w_line)
            if s in (6, 11, 15) and rng.random() < 0.78:
                fa = a_cur + rng.choice([-1.0, 1.0]) * rng.uniform(0.32, 0.62)
                fx, fy = qx, qy
                for bs in range(1, 6):
                    fa += rng.uniform(-0.15, 0.15)
                    nx_b = fx + math.cos(fa) * (step_len * 0.68)
                    ny_b = fy + math.sin(fa) * (step_len * 0.68)
                    bw = max(1, int(w_line * (0.62 - bs * 0.08)))
                    dr_rim.line([(fx, fy), (nx_b, ny_b)], fill=170, width=bw + 7)
                    dr.line([(fx, fy), (nx_b, ny_b)], fill=int(240 - bs * 24), width=bw)
                    fx, fy = nx_b, ny_b
            px, py = qx, qy
            pts.append((px, py))
        ray_pts.append(pts)

    for ring_s, ring_w, prob in ((4, 8, 0.92), (8, 5, 0.78), (12, 3, 0.55)):
        for i in range(len(ray_pts)):
            if rng.random() > prob:
                continue
            p0 = ray_pts[i][ring_s]
            nxt = ray_pts[(i + 1) % len(ray_pts)]
            p1 = nxt[min(len(nxt) - 1, ring_s + int(rng.choice([-1, 0, 1])))]
            mx = 0.5 * (p0[0] + p1[0]) + rng.uniform(-16.0, 16.0)
            my = 0.5 * (p0[1] + p1[1]) + rng.uniform(-16.0, 16.0)
            dr_rim.line([p0, (mx, my), p1], fill=185, width=ring_w + 8)
            dr.line([p0, (mx, my), p1], fill=240, width=ring_w)

    # Scatter chipped pebble specks around crater rim for crisp ground detail
    pebble_im = Image.new("L", (C, C), 0)
    dr_p = ImageDraw.Draw(pebble_im)
    for _ in range(160):
        pa = rng.uniform(0.0, 2.0 * math.pi)
        pr = rng.uniform(0.14, 0.76) * (C * 0.5)
        px = cx + math.cos(pa) * pr
        py = cy + math.sin(pa) * pr
        rad_p = rng.uniform(2.5, 8.5)
        dr_p.polygon([
            (px + math.cos(pa + k * 1.25) * rad_p * rng.uniform(0.6, 1.3),
             py + math.sin(pa + k * 1.25) * rad_p * rng.uniform(0.6, 1.3))
            for k in range(5)
        ], fill=int(rng.uniform(150, 245)))

    crack_arr = np.asarray(crack_im.filter(ImageFilter.GaussianBlur(radius=1.5)), dtype=np.float32) / 255.0
    rim_arr = np.asarray(rim_im.filter(ImageFilter.GaussianBlur(radius=5.0)), dtype=np.float32) / 255.0
    peb_arr = np.asarray(pebble_im.filter(ImageFilter.GaussianBlur(radius=0.8)), dtype=np.float32) / 255.0

    core = np.clip(1.0 - ((rad + (noise_c - 0.5) * 0.16) / 0.28), 0.0, 1.0) ** 1.55
    outer_fade = np.clip(1.0 - (rad - 0.58) / 0.36, 0.0, 1.0)
    outer_fade = outer_fade * outer_fade * (3.0 - 2.0 * outer_fade)
    rim_lip = np.clip(rim_arr - crack_arr * 1.15, 0.0, 1.0)
    dust_ring = np.clip(1.0 - np.abs(rad - 0.38) / 0.34, 0.0, 1.0) * (0.40 * noise_c + 0.60 * grit)
    alpha = np.clip((crack_arr * 0.98 + core * 0.90 + rim_lip * 0.55 + peb_arr * 0.65 + dust_ring * 0.48) * outer_fade, 0.0, 1.0)

    # Deep obsidian-black shattered fissures + bright pale-slate chipped fracture rims (reads clearly on dark mine stone!)
    cr_dark = np.clip(1.0 - crack_arr * 0.98 - core * 0.82, 0.01, 1.0)
    bc_r = np.clip(((0.30 + 0.18 * grit + 0.34 * rim_lip + 0.22 * peb_arr) * cr_dark), 0.01, 0.92)
    bc_g = np.clip(((0.29 + 0.17 * grit + 0.33 * rim_lip + 0.21 * peb_arr) * cr_dark), 0.01, 0.90)
    bc_b = np.clip(((0.27 + 0.15 * grit + 0.30 * rim_lip + 0.19 * peb_arr) * cr_dark), 0.01, 0.86)
    Image.fromarray((np.stack([bc_r, bc_g, bc_b], axis=-1) * 255.0).astype(np.uint8)).save(TEX_DIR / "T_SupportBeam_SlamCrack_BC.png")
    Image.fromarray((alpha * 255.0).astype(np.uint8), mode="L").save(TEX_DIR / "T_SupportBeam_SlamCrack_Mask.png")
    h_crater = np.clip(0.52 + 0.18 * grit + 0.28 * rim_lip + 0.18 * peb_arr - 0.62 * crack_arr - 0.32 * core, 0.0, 1.0)
    Image.fromarray(height_to_normal(h_crater, strength=14.0)).save(TEX_DIR / "T_SupportBeam_SlamCrack_N.png")

    # =========================================================================
    # 3) High-Detail Kinetic Ground-Dust Shockwave Ring (1024x1024)
    #    Sharp compressed leading dust wall + fine radial wind blast filaments + turbulent breaks
    # =========================================================================
    W = 1024
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - W * 0.5) / (W * 0.5)
    rad = np.sqrt(nx * nx + ny * ny)
    ang_w = np.arctan2(ny, nx)

    # 100% seamless 360-deg multi-frequency radial dust streaks via (cos, sin) lookup in 2D FBM (zero +-pi seam!)
    streak_lo = fbm2d(W, W, octaves=5, base_freq=10, persistence=0.58, seed=412)
    streak_hi = fbm2d(W, W, octaves=4, base_freq=34, persistence=0.60, seed=433)
    sx1 = np.clip((0.5 + 0.42 * np.cos(ang_w) * (0.72 + 0.28 * rad)) * (W - 1), 0, W - 1).astype(np.int32)
    sy1 = np.clip((0.5 + 0.42 * np.sin(ang_w) * (0.72 + 0.28 * rad)) * (W - 1), 0, W - 1).astype(np.int32)
    sx2 = np.clip((0.5 + 0.45 * np.cos(ang_w) * (0.86 + 0.14 * rad)) * (W - 1), 0, W - 1).astype(np.int32)
    sy2 = np.clip((0.5 + 0.45 * np.sin(ang_w) * (0.86 + 0.14 * rad)) * (W - 1), 0, W - 1).astype(np.int32)
    radial_streaks = np.clip(0.55 * streak_lo[sy1, sx1] + 0.45 * streak_hi[sy2, sx2], 0.0, 1.0)
    streak_sharp = np.clip((radial_streaks - 0.22) / 0.65, 0.0, 1.0) ** 1.35

    turb = domain_warp_fbm(W, base_freq=9, octaves=6, warp_px=38.0, seed=404)
    fine_grit = fbm2d(W, W, octaves=5, base_freq=36, persistence=0.60, seed=419)
    rad_w = rad + (turb - 0.5) * 0.14 + (radial_streaks - 0.5) * 0.07

    # Sharp compressed shock lip at r=0.79 + secondary dust ridge at r=0.66 + wispy radial filament wake
    ring_front = np.exp(-((rad_w - 0.79) / 0.044) ** 2) * (0.28 + 0.72 * fine_grit) * (0.30 + 0.70 * streak_sharp)
    ring_mid = np.exp(-((rad_w - 0.66) / 0.075) ** 2) * (0.20 + 0.80 * turb) * (0.22 + 0.78 * streak_sharp)
    ring_wake = np.exp(-((rad_w - 0.52) / 0.16) ** 2) * (0.18 + 0.82 * turb) * streak_sharp
    # Guarantee STRICT zero at outer edge r >= 0.94 (NEVER hits quad border!)
    edge_clip = np.clip(1.0 - (rad - 0.84) / 0.10, 0.0, 1.0)
    edge_clip = edge_clip * edge_clip * (3.0 - 2.0 * edge_clip)
    center_hole = np.clip((rad - 0.22) / 0.24, 0.0, 1.0)
    wave_v = np.clip((ring_front * 1.15 + ring_mid * 0.68 + ring_wake * 0.48) * edge_clip * center_hole, 0.0, 1.0)
    Image.fromarray((wave_v * 255.0).astype(np.uint8), mode="L").save(TEX_DIR / "T_SupportBeam_SlamWave.png")

    # =========================================================================
    # 4) High-Detail Billowing Volumetric Mine-Dust Cloud Puff (1024x1024 RGBA)
    #    Organic asymmetric turbulent smoke puff (smooth Gaussian cloud + multi-octave swirl, zero flower seams!)
    # =========================================================================
    D = 1024
    yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
    nx = (xx - D * 0.5) / (D * 0.5)
    ny = (yy - D * 0.5) / (D * 0.5)
    rad = np.sqrt(nx * nx + ny * ny)

    curl_lo = domain_warp_fbm(D, base_freq=4, octaves=5, warp_px=68.0, seed=505)
    curl_hi = domain_warp_fbm(D, base_freq=10, octaves=6, warp_px=36.0, seed=606)
    wisp = fbm2d(D, D, octaves=6, base_freq=20, persistence=0.60, seed=707)

    # Smooth organic asymmetric base density (sum of soft Gaussians -> NO harsh lobe creases!)
    density = np.zeros((D, D), dtype=np.float32)
    for lx, ly, sig, wt in [
        (0.00, 0.02, 0.42, 0.90),
        (-0.20, -0.14, 0.30, 0.50),
        (0.22, -0.10, 0.28, 0.48),
        (-0.14, 0.18, 0.32, 0.45),
        (0.18, 0.16, 0.28, 0.42),
    ]:
        r2 = (nx - lx + (curl_lo - 0.5) * 0.26) ** 2 + (ny - ly + (curl_hi - 0.5) * 0.24) ** 2
        density += wt * np.exp(-r2 / (2.0 * sig * sig))
    density = np.clip(density / 1.35, 0.0, 1.0)

    # Strict smooth radial boundary clamp -> GUARANTEES alpha == 0 on all 4 quad edges!
    border_guard = np.clip(1.0 - (rad - 0.72) / 0.22, 0.0, 1.0)
    border_guard = border_guard * border_guard * (3.0 - 2.0 * border_guard)
    turbulent_erode = np.clip(0.32 + 0.56 * curl_hi + 0.32 * wisp, 0.0, 1.15)
    puff_alpha = np.clip(density * turbulent_erode * border_guard, 0.0, 0.94)

    # Authentic stone-ash volumetric dust lighting: crisp pale limestone-grey lit folds + cool charcoal shadow pockets!
    # Keep texture neutral-warm (NOT heavily saturated brown) so material DustTint controls exact hue without muddy darkening.
    vol_light = np.clip(0.56 - 0.28 * ny + 0.44 * (curl_hi - 0.48) + 0.26 * (wisp - 0.50) - 0.15 * (density ** 1.8), 0.24, 0.98)
    dr_c = np.clip(0.46 + vol_light * 0.50, 0.0, 1.0)
    dg_c = np.clip(0.44 + vol_light * 0.48, 0.0, 1.0)
    db_c = np.clip(0.41 + vol_light * 0.45, 0.0, 1.0)
    rgba = np.stack([dr_c, dg_c, db_c, puff_alpha], axis=-1)
    Image.fromarray((rgba * 255.0).astype(np.uint8), mode="RGBA").save(TEX_DIR / "T_SupportBeam_SlamDust.png")

    print("[VFX_V10_TEX_OK] Generated upgraded 1024px MineRock, SlamCrack, SlamWave, SlamDust textures.", flush=True)


def author_debris_meshes_fbx() -> None:
    import bmesh
    import bpy
    from mathutils import Vector

    def export_single(bm, mesh_name: str, mat_name: str, out_fbx: Path) -> None:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = "METRIC"
        bpy.context.scene.unit_settings.scale_length = 0.01
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv_layer = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * 0.045 + 0.5, co.y * 0.045 + 0.5
                elif ax >= ay:
                    u, v = co.y * 0.045 + 0.5, co.z * 0.045 + 0.5
                else:
                    u, v = co.x * 0.045 + 0.5, co.z * 0.045 + 0.5
                loop[uv_layer].uv = (u, v)
        me = bpy.data.meshes.new(mesh_name)
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(mesh_name, me)
        bpy.context.scene.collection.objects.link(obj)
        mat = bpy.data.materials.new(mat_name)
        me.materials.append(mat)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
        )
        print(f"[VFX_MESH_OK] {out_fbx.name} tris={len(me.polygons)} bytes={out_fbx.stat().st_size}", flush=True)

    # 1) Sculpted chiseled angular dark mine-slate rock chunk (~10 cm base radius)
    bm_r = bmesh.new()
    bmesh.ops.create_icosphere(bm_r, subdivisions=2, radius=10.0)
    rng = np.random.default_rng(2026)
    planes = [
        (Vector((1.0, 0.3, 0.2)).normalized(), 7.6),
        (Vector((-0.9, 0.4, -0.2)).normalized(), 7.0),
        (Vector((0.2, 1.0, -0.3)).normalized(), 6.6),
        (Vector((-0.3, -1.0, 0.2)).normalized(), 7.2),
        (Vector((0.1, -0.2, 1.0)).normalized(), 5.6),
        (Vector((-0.2, 0.3, -1.0)).normalized(), 6.0),
        (Vector((0.7, -0.6, 0.5)).normalized(), 6.8),
        (Vector((-0.6, -0.5, -0.6)).normalized(), 6.4),
    ]
    for v in bm_r.verts:
        p = v.co.copy()
        p.x *= 1.32
        p.y *= 0.92
        p.z *= 0.74
        for n, d in planes:
            over = p.dot(n) - d
            if over > 0.0:
                p -= n * (over * 0.85)
        p += p.normalized() * float(rng.uniform(-0.75, 0.75))
        v.co = p
    export_single(bm_r, "SM_SupportBeam_RockChunk", "M_SupportBeam_MineRock", EXP_DIR / "SM_SupportBeam_RockChunk.fbx")

    # 2) NEW! Sculpted jagged torn-oak wood splinter shard (~26 cm long tapered split wedge — ZERO BasicShapes Cube!)
    bm_w = bmesh.new()
    rng_w = np.random.default_rng(3031)
    # Build 6-ring jagged tapered irregular splinter prism along X (-14 .. +14 cm)
    x_rings = [-14.0, -8.5, -2.5, 3.5, 9.0, 14.5]
    scales = [(0.16, 0.14), (0.85, 0.62), (1.15, 0.85), (0.96, 0.78), (0.58, 0.44), (0.12, 0.10)]
    base_prof = [
        (0.0, 2.2), (1.8, 1.1), (2.4, -0.6), (1.1, -1.9), (-1.4, -1.6), (-2.1, 0.4), (-1.2, 1.8)
    ]
    ring_verts = []
    for ri, (xv, (sy, sz)) in enumerate(zip(x_rings, scales)):
        # Subtle longitudinal bend + irregular split jag along grain
        bend_y = 0.9 * math.sin(ri * 0.75)
        bend_z = 0.6 * math.cos(ri * 0.9)
        rv = []
        for py, pz in base_prof:
            jx = float(rng_w.uniform(-1.3, 1.3)) if ri in (0, len(x_rings) - 1) else float(rng_w.uniform(-0.4, 0.4))
            jy = py * sy * float(rng_w.uniform(0.75, 1.25)) + bend_y
            jz = pz * sz * float(rng_w.uniform(0.70, 1.25)) + bend_z
            rv.append(bm_w.verts.new(Vector((xv + jx, jy, jz))))
        ring_verts.append(rv)
    n_seg = len(base_prof)
    for ri in range(len(ring_verts) - 1):
        r0, r1 = ring_verts[ri], ring_verts[ri + 1]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm_w.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    # Cap jagged ends cleanly
    bm_w.faces.new(list(reversed(ring_verts[0])))
    bm_w.faces.new(ring_verts[-1])
    bmesh.ops.triangulate(bm_w, faces=bm_w.faces)
    export_single(bm_w, "SM_SupportBeam_WoodSplinter", "M_SupportBeam_FreshWood", EXP_DIR / "SM_SupportBeam_WoodSplinter.fbx")


if __name__ == "__main__":
    args = set(sys.argv[1:])
    if "--mesh" in args:
        author_debris_meshes_fbx()
    elif "--textures" in args:
        generate_textures()
    else:
        generate_textures()
        author_debris_meshes_fbx()
