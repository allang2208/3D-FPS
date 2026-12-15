"""Step 8A: Author AAA-grade 3.5m Radiant Purification Wave ("圣辉净化波") & Weapon Vent Radiance
3D VFX meshes (Blender 5.1 FBX), 2048x2048 Sacred Covenant Sigil & Seamless Caustic Lattice textures,
and 48kHz/24-bit layered sacred audio masters.

Storage compliance (WORKFLOW.md §4.1):
  - Script:      D:/FPS3D/FPSGAME/Tools/M16DawnVerdict_20261214/step8a_author_wave_vfx_and_audio.py
  - Mesh/Tex/WAV: F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16DawnVerdict_20261214/{VFX,Audio}/
  - Review QA:   F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/
"""
from __future__ import annotations

import math
import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BLENDER_EXE = Path(r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214")
VFX_DIR = SRC_ROOT / "VFX"
VFX_MESH_DIR = VFX_DIR / "Meshes"
VFX_TEX_DIR = VFX_DIR / "Textures"
AUDIO_DIR = SRC_ROOT / "Audio" / "Masters"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M16DawnVerdict_20261214")

for d in (VFX_MESH_DIR, VFX_TEX_DIR, AUDIO_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────────────────────────────────────────
# 1. Bespoke 2048x2048 Sacred Covenant Sigil Texture (T_M16Dawn_SacredSigil_2K)
#    R = Razor-sharp Octagonal Dawn Sun Seal + 8 Cathedral Lancet Arches + Astrolabe Runic Rings
#    G = Radial Stained-Glass Sunburst & Volumetric Caustic Fill
#    B = Smooth Multi-Octave Organic Ember-Burn Dissolve Mask
# ─────────────────────────────────────────────────────────────────────────────
def _fbm_2d(h: int, w: int, seed: int = 42, tileable: bool = True) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.55
    norm = 0.0
    for freq in (4, 8, 16, 32, 64):
        grid = rng.random((freq, freq), dtype=np.float32)
        if tileable:
            # Smooth periodic bicubic-like bilinear upsample via FFT-free periodic indexing
            ys = (np.arange(h, dtype=np.float32) * freq / h)
            xs = (np.arange(w, dtype=np.float32) * freq / w)
            y0 = np.floor(ys).astype(np.int32) % freq
            x0 = np.floor(xs).astype(np.int32) % freq
            y1 = (y0 + 1) % freq
            x1 = (x0 + 1) % freq
            fy = ys - np.floor(ys)
            fx = xs - np.floor(xs)
            fy = fy * fy * (3.0 - 2.0 * fy)
            fx = fx * fx * (3.0 - 2.0 * fx)
            c00 = grid[y0[:, None], x0[None, :]]
            c10 = grid[y0[:, None], x1[None, :]]
            c01 = grid[y1[:, None], x0[None, :]]
            c11 = grid[y1[:, None], x1[None, :]]
            layer = (c00 * (1.0 - fx[None, :]) + c10 * fx[None, :]) * (1.0 - fy[:, None]) + \
                    (c01 * (1.0 - fx[None, :]) + c11 * fx[None, :]) * fy[:, None]
        else:
            layer = np.array(Image.fromarray((grid * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), dtype=np.float32) / 255.0
        acc += layer * amp
        norm += amp
        amp *= 0.52
    acc /= max(norm, 1e-6)
    return np.clip(acc, 0.0, 1.0)


def generate_sacred_sigil_2k() -> Path:
    N = 2048
    cx = cy = N * 0.5
    R = N * 0.465  # Exact outer sacred boundary with clean anti-aliased padding

    # Draw R-channel razor-sharp architectural Sacred Covenant Seal via PIL supersampling (high precision)
    img_r = Image.new("L", (N, N), 0)
    dr = ImageDraw.Draw(img_r)

    def circle(rad: float, width: int, val: int = 255):
        box = [cx - rad, cy - rad, cx + rad, cy + rad]
        dr.ellipse(box, outline=val, width=width)

    def poly_pts(rad: float, sides: int, phase_deg: float = 0.0):
        pts = []
        for i in range(sides):
            a = math.radians(phase_deg + i * 360.0 / sides)
            pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
        return pts

    # 1) Outer triple concentric Covenant shock-boundary rings
    circle(R * 1.000, 16, 255)
    circle(R * 0.968, 7, 220)
    circle(R * 0.878, 12, 245)
    circle(R * 0.848, 5, 185)

    # 2) Astrolabe vernier ticks + 32 sacred glyph-beads in outer rune band [0.878..0.968]
    for i in range(96):
        a = i * 2.0 * math.pi / 96.0
        ca, sa = math.cos(a), math.sin(a)
        is_major = (i % 12 == 0)
        is_mid = (i % 6 == 0)
        r0 = R * (0.880 if is_major else (0.892 if is_mid else 0.916))
        r1 = R * (0.966 if is_major else (0.956 if is_mid else 0.946))
        w = 9 if is_major else (5 if is_mid else 3)
        v = 255 if is_major else (225 if is_mid else 165)
        dr.line([(cx + ca * r0, cy + sa * r0), (cx + ca * r1, cy + sa * r1)], fill=v, width=w)
        if is_mid and not is_major:
            # Small diamond pip between major rays
            rm = R * 0.923
            px, py = cx + ca * rm, cy + sa * rm
            tx, ty = -sa, ca
            d_rad, d_tan = 20.0, 11.0
            dr.polygon([
                (px + ca * d_rad, py + sa * d_rad),
                (px + tx * d_tan, py + ty * d_tan),
                (px - ca * d_rad, py - sa * d_rad),
                (px - tx * d_tan, py - ty * d_tan),
            ], fill=235)

    # 3) Stylized geometric Covenant glyphs (16 repeating architectural chevrons & vertical sigil strokes)
    for i in range(16):
        a = (i + 0.5) * 2.0 * math.pi / 16.0
        ca, sa = math.cos(a), math.sin(a)
        tx, ty = -sa, ca
        rm = R * 0.922
        px, py = cx + ca * rm, cy + sa * rm
        # Sacred winged bar chevron
        p_in = (px - ca * 24, py - sa * 24)
        p_out = (px + ca * 24, py + sa * 24)
        p_l = (px + tx * 28 - ca * 4, py + ty * 28 - sa * 4)
        p_r = (px - tx * 28 - ca * 4, py - ty * 28 - sa * 4)
        dr.line([p_l, p_out, p_r], fill=240, width=6)
        dr.line([p_in, p_out], fill=210, width=4)

    # 4) 8 Cathedral Gothic Lancet Arches bridging [0.54..0.85]
    for i in range(8):
        a0 = i * math.pi / 4.0
        a_mid = a0 + math.pi / 8.0
        a1 = a0 + math.pi / 4.0
        # Build pointed gothic arch spline from base inner corners to pointed outer crown
        r_base = R * 0.545
        r_tip = R * 0.848
        pts_l, pts_r = [], []
        for s in range(25):
            t = s / 24.0
            ang_l = a0 + (a_mid - a0) * (t ** 0.78)
            ang_r = a1 - (a1 - a_mid) * (t ** 0.78)
            rad = r_base + (r_tip - r_base) * math.sin(t * math.pi * 0.5) ** 0.85
            pts_l.append((cx + math.cos(ang_l) * rad, cy + math.sin(ang_l) * rad))
            pts_r.append((cx + math.cos(ang_r) * rad, cy + math.sin(ang_r) * rad))
        dr.line(pts_l, fill=240, width=10)
        dr.line(pts_r, fill=240, width=10)
        # Inner parallel gothic foil
        pts_li, pts_ri = [], []
        for s in range(21):
            t = s / 20.0
            ang_l = (a0 + 0.045) + (a_mid - a0 - 0.045) * (t ** 0.80)
            ang_r = (a1 - 0.045) - (a1 - a_mid - 0.045) * (t ** 0.80)
            rad = R * 0.565 + (R * 0.805 - R * 0.565) * math.sin(t * math.pi * 0.5) ** 0.86
            pts_li.append((cx + math.cos(ang_l) * rad, cy + math.sin(ang_l) * rad))
            pts_ri.append((cx + math.cos(ang_r) * rad, cy + math.sin(ang_r) * rad))
        dr.line(pts_li, fill=180, width=5)
        dr.line(pts_ri, fill=180, width=5)
        # Central lancet rose-diamond inside each arch
        ra = R * 0.695
        ca, sa = math.cos(a_mid), math.sin(a_mid)
        tx, ty = -sa, ca
        dr.polygon([
            (cx + ca * (ra + 46), cy + sa * (ra + 46)),
            (cx + ca * ra + tx * 22, cy + sa * ra + ty * 22),
            (cx + ca * (ra - 42), cy + sa * (ra - 42)),
            (cx + ca * ra - tx * 22, cy + sa * ra - ty * 22),
        ], outline=245, width=7)

    # 5) Interlocking Double-Octagram (8-point Dawn Verdict Crystal Core Seal!)
    circle(R * 0.555, 11, 250)
    circle(R * 0.525, 5, 195)
    for phase in (0.0, 45.0):
        sq = poly_pts(R * 0.535, 4, phase)
        dr.polygon(sq, outline=245, width=10)
        sq2 = poly_pts(R * 0.495, 4, phase)
        dr.polygon(sq2, outline=175, width=4)

    # 6) 8 Primary & 8 Secondary Dawn Sunburst Blades radiating from center crystal
    for i in range(16):
        a = i * math.pi / 8.0
        ca, sa = math.cos(a), math.sin(a)
        tx, ty = -sa, ca
        is_main = (i % 2 == 0)
        r_start = R * 0.145
        r_end = R * (0.875 if is_main else 0.530)
        half_w = 18.0 if is_main else 9.0
        mid_r = R * (0.31 if is_main else 0.25)
        dr.polygon([
            (cx + ca * r_start, cy + sa * r_start),
            (cx + ca * mid_r + tx * half_w, cy + sa * mid_r + ty * half_w),
            (cx + ca * r_end, cy + sa * r_end),
            (cx + ca * mid_r - tx * half_w, cy + sa * mid_r - ty * half_w),
        ], fill=255 if is_main else 190)

    # 7) Inner Octagonal Faceted Crystal Core Seal (exact echo of the M16A2 Dawn Verdict 24-facet crystal bezel!)
    circle(R * 0.248, 10, 255)
    circle(R * 0.228, 4, 190)
    oct_pts = poly_pts(R * 0.215, 8, 22.5)
    dr.polygon(oct_pts, outline=255, width=11)
    oct_mid = poly_pts(R * 0.148, 8, 0.0)
    dr.polygon(oct_mid, outline=235, width=7)
    oct_inner = poly_pts(R * 0.072, 8, 22.5)
    dr.polygon(oct_inner, outline=250, width=6)
    # Brilliant-cut jewel facet ribs connecting outer bezel -> mid crown -> central star pinpoint
    for i in range(8):
        dr.line([oct_pts[i], oct_mid[i]], fill=215, width=5)
        dr.line([oct_pts[i], oct_mid[(i + 1) % 8]], fill=215, width=5)
        dr.line([oct_mid[i], oct_inner[i]], fill=235, width=5)
        dr.line([oct_inner[i], (cx, cy)], fill=255, width=5)
    circle(R * 0.028, 14, 255)

    # Slight soft bloom copy blended into R for crisp anti-aliased edge luminescence
    r_sharp = np.asarray(img_r, dtype=np.float32) / 255.0
    r_glow = np.asarray(img_r.filter(ImageFilter.GaussianBlur(radius=6.0)), dtype=np.float32) / 255.0
    chan_r = np.clip(r_sharp * 0.92 + r_glow * 0.48, 0.0, 1.0)

    # G-channel: Continuous volumetric sunburst + concentric stained-glass caustic halo
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    dx = (xx - cx) / R
    dy = (yy - cy) / R
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    rays_8 = (0.5 + 0.5 * np.cos(ang * 8.0)) ** 3.2
    rays_16 = (0.5 + 0.5 * np.cos(ang * 16.0)) ** 2.4
    caustic_rings = 0.5 + 0.5 * np.cos(rad * 22.0 - np.cos(ang * 8.0) * 1.4)
    center_core = np.exp(-((rad / 0.22) ** 2.0)) * 0.95
    outer_rim_glow = np.exp(-(((rad - 0.935) / 0.065) ** 2.0)) * 0.85
    mid_halo = np.exp(-(((rad - 0.54) / 0.12) ** 2.0)) * 0.55
    mask_disc = np.clip(1.0 - np.clip((rad - 0.98) / 0.06, 0.0, 1.0), 0.0, 1.0)
    chan_g = (center_core + outer_rim_glow + mid_halo * (0.45 + 0.55 * rays_8)
              + (rays_8 * 0.36 + rays_16 * 0.18) * (0.35 + 0.65 * caustic_rings) * np.clip(1.0 - rad * 0.82, 0.0, 1.0))
    chan_g = np.clip(chan_g * mask_disc, 0.0, 1.0)

    # B-channel: Smooth multi-octave organic burn-dissolve mask (radial bias + fbm)
    fbm = _fbm_2d(N, N, seed=1214, tileable=True)
    chan_b = np.clip(fbm * 0.72 + (1.0 - np.clip(rad, 0.0, 1.0)) * 0.28, 0.0, 1.0)

    rgba = np.stack([
        (chan_r * 255.0 + 0.5).astype(np.uint8),
        (chan_g * 255.0 + 0.5).astype(np.uint8),
        (chan_b * 255.0 + 0.5).astype(np.uint8),
        (np.clip(np.maximum(chan_r, chan_g * 0.75) * mask_disc, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)

    out_path = VFX_TEX_DIR / "T_M16Dawn_SacredSigil_2K.png"
    Image.fromarray(rgba, mode="RGBA").save(out_path, optimize=True)
    print(f"GENERATED_SIGIL_2K: {out_path} ({out_path.stat().st_size // 1024} KB)")
    return out_path


# ─────────────────────────────────────────────────────────────────────────────
# 2. Seamless 1024x1024 Sacred Plasma / Caustic / Filigree Noise (T_M16Dawn_WaveNoise_1K)
#    R = Seamless cathedral-stained-glass Voronoi/cellular energy veins
#    G = Seamless silky vertical plasma ribbon streaks (for light curtain & shock wake)
#    B = Seamless multi-octave fBm plasma turbulence / dissolve
# ─────────────────────────────────────────────────────────────────────────────
def generate_wave_noise_1k() -> Path:
    N = 1024
    # Tileable multi-octave fBm (B)
    fbm_b = _fbm_2d(N, N, seed=777, tileable=True)

    # Tileable Voronoi/ridge cellular sacred caustic veins (R) via periodic points
    rng = np.random.default_rng(2026)
    cells = 10
    pts_y = (np.arange(cells)[:, None] + rng.uniform(0.15, 0.85, (cells, cells))) / cells
    pts_x = (np.arange(cells)[None, :] + rng.uniform(0.15, 0.85, (cells, cells))) / cells
    py = pts_y.ravel()
    px = pts_x.ravel()

    # Evaluate on 256x256 then bicubic-upsample cleanly for razor-smooth zero-aliasing ridges
    M = 256
    gy, gx = np.mgrid[0:M, 0:M].astype(np.float32) / float(M)
    d1 = np.full((M, M), 1e9, dtype=np.float32)
    d2 = np.full((M, M), 1e9, dtype=np.float32)
    for k in range(len(px)):
        dx = np.abs(gx - px[k])
        dx = np.minimum(dx, 1.0 - dx)
        dy = np.abs(gy - py[k])
        dy = np.minimum(dy, 1.0 - dy)
        dist = np.sqrt(dx * dx + dy * dy)
        closer = dist < d1
        d2 = np.where(closer, d1, np.minimum(d2, dist))
        d1 = np.where(closer, dist, d1)
    edge = np.exp(-((d2 - d1) * cells * 4.8) ** 1.35)
    vor_r = np.array(Image.fromarray((np.clip(edge, 0.0, 1.0) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC), dtype=np.float32) / 255.0
    vor_r = np.clip(vor_r * 0.85 + fbm_b * 0.25, 0.0, 1.0)

    # Tileable vertical silky light-curtain ribbons (G): stretched horizontally-high-freq, vertically-low-freq
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / float(N)
    warp = (fbm_b - 0.5) * 0.065
    ang_u = (xx + warp) * 2.0 * np.pi
    ang_v = yy * 2.0 * np.pi
    ribbon = (
        0.42 * (0.5 + 0.5 * np.cos(ang_u * 12.0 + np.sin(ang_v * 2.0) * 0.8)) ** 2.2
        + 0.34 * (0.5 + 0.5 * np.cos(ang_u * 24.0 - np.cos(ang_v * 3.0) * 0.6 + 1.1)) ** 3.0
        + 0.24 * (0.5 + 0.5 * np.cos(ang_u * 40.0 + ang_v * 1.0 + 2.3)) ** 3.6
    )
    # Modulate gently vertically so shafts breathe like cathedral light beams
    vert_mod = 0.65 + 0.35 * np.sin(ang_v * 2.0 + fbm_b * 4.5)
    streaks_g = np.clip(ribbon * vert_mod * 1.35, 0.0, 1.0)

    rgb = np.stack([
        (vor_r * 255.0 + 0.5).astype(np.uint8),
        (streaks_g * 255.0 + 0.5).astype(np.uint8),
        (fbm_b * 255.0 + 0.5).astype(np.uint8),
    ], axis=-1)
    out_path = VFX_TEX_DIR / "T_M16Dawn_WaveNoise_1K.png"
    Image.fromarray(rgb, mode="RGB").save(out_path, optimize=True)
    print(f"GENERATED_NOISE_1K: {out_path} ({out_path.stat().st_size // 1024} KB)")
    return out_path


# ─────────────────────────────────────────────────────────────────────────────
# 3. Blender 5.1 CAD Authoring of 7 Bespoke VFX StaticMeshes (unit 100cm = 1m)
# ─────────────────────────────────────────────────────────────────────────────
BLENDER_VFX_SCRIPT = r'''
import bpy
import bmesh
import math
from mathutils import Vector, Matrix
from pathlib import Path

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M16DawnVerdict_20261214\VFX\Meshes")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def export_fbx(obj, name: str):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out = OUT_DIR / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Y',
        axis_up='Z',
        mesh_smooth_type='FACE',
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"EXPORTED_VFX_FBX: {out} (verts={len(obj.data.vertices)}, polys={len(obj.data.polygons)})")


def make_mesh_obj(name: str, bm: bmesh.types.BMesh):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


# 1) SM_M16Dawn_WaveDome: Unit R=1.0m hemisphere + flared ground-contact lip (100 cm in UE!)
#    UV: U = azimuth [0..1], V = elevation [0=base skirt .. 1=zenith]
def build_wave_dome():
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs_u = 64
    segs_v = 24
    # Vertical profile (radius_factor, z_height, v_coord) with subtle flared base lip
    profile = []
    # Base skirt (below/on ground contact so uneven terrain never shows hard gap)
    profile.append((1.035, -0.08, 0.00))
    profile.append((1.020,  0.00, 0.04))
    for j in range(1, segs_v + 1):
        t = j / float(segs_v)
        # Slightly oblate cathedral dome (height = 0.72 * radius -> dramatic & never obscures overhead vision)
        elev = t * (math.pi * 0.495)
        r = math.cos(elev)
        z = math.sin(elev) * 0.74
        profile.append((r, z, 0.04 + 0.96 * t))

    rings = []
    for (r, z, v) in profile:
        row = []
        for i in range(segs_u + 1):
            u = i / float(segs_u)
            a = u * 2.0 * math.pi
            row.append((bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)), u, v))
        rings.append(row)

    for j in range(len(rings) - 1):
        for i in range(segs_u):
            v00, u00, w00 = rings[j][i]
            v10, u10, w10 = rings[j][i + 1]
            v11, u11, w11 = rings[j + 1][i + 1]
            v01, u01, w01 = rings[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            uvs = ((u00, w00), (u10, w10), (u11, w11), (u01, w01))
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    obj = make_mesh_obj("SM_M16Dawn_WaveDome", bm)
    export_fbx(obj, "SM_M16Dawn_WaveDome")


# 2) SM_M16Dawn_WaveSigil: Unit R=1.0m Strictly Planar Horizontal Sacred Covenant Ground Mandala Disc (planar UV [0..1])
#    100% pure Z=0 flat plane matching Symbiotic Heart magic circle (hovering cleanly at FloorZ + 14 cm in C++!)
def build_wave_sigil():
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 64
    rad_steps = [0.0, 0.22, 0.54, 0.85, 0.96, 1.00]
    z_steps   = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

    center_v = bm.verts.new((0.0, 0.0, z_steps[0]))
    rings = []
    for r, z in zip(rad_steps[1:], z_steps[1:]):
        ring = []
        for i in range(segs):
            a = i * 2.0 * math.pi / segs
            x, y = math.cos(a) * r, math.sin(a) * r
            ring.append((bm.verts.new((x, y, z)), 0.5 + 0.5 * x, 0.5 + 0.5 * y))
        rings.append(ring)

    # Center fan
    for i in range(segs):
        v1, u1, w1 = rings[0][i]
        v2, u2, w2 = rings[0][(i + 1) % segs]
        f = bm.faces.new((center_v, v1, v2))
        for loop, uv in zip(f.loops, ((0.5, 0.5), (u1, w1), (u2, w2))):
            loop[uv_layer].uv = uv

    # Concentric quads
    for r_idx in range(len(rings) - 1):
        for i in range(segs):
            ni = (i + 1) % segs
            v00, u00, w00 = rings[r_idx][i]
            v10, u10, w10 = rings[r_idx][ni]
            v11, u11, w11 = rings[r_idx + 1][ni]
            v01, u01, w01 = rings[r_idx + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            for loop, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                loop[uv_layer].uv = uv

    obj = make_mesh_obj("SM_M16Dawn_WaveSigil", bm)
    export_fbx(obj, "SM_M16Dawn_WaveSigil")


# 3) SM_M16Dawn_WaveShockRing: Unit R=1.0m Sculpted Swept-Blade Horizontal Shockwave Front + Wake Skirt
#    UV: U = azimuth [0..1], V = radial trail [0=trailing inner wake .. 1=razor shock crest]
def build_wave_shockring():
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 72
    # Razor-sleek horizontal planar shock-ring cross-section (pure planar hover +2 cm above ground sigil!)
    prof = [
        (0.56, 0.000, 0.00),
        (0.72, 0.002, 0.30),
        (0.88, 0.006, 0.65),
        (0.97, 0.012, 0.88),
        (1.00, 0.008, 0.96),
        (0.98, 0.000, 1.00),
    ]
    rings = []
    for r, z, v in prof:
        row = []
        for i in range(segs + 1):
            u = i / float(segs)
            a = u * 2.0 * math.pi
            row.append((bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)), u, v))
        rings.append(row)

    for j in range(len(rings) - 1):
        for i in range(segs):
            v00, u00, w00 = rings[j][i]
            v10, u10, w10 = rings[j][i + 1]
            v11, u11, w11 = rings[j + 1][i + 1]
            v01, u01, w01 = rings[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            for loop, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                loop[uv_layer].uv = uv

    obj = make_mesh_obj("SM_M16Dawn_WaveShockRing", bm)
    export_fbx(obj, "SM_M16Dawn_WaveShockRing")


# 4) SM_M16Dawn_WaveCurtain: Unit R=1.0m Sleek Vertical Cathedral Sun-Shaft Perimeter Veil (strictly aligned to R=0.96m!)
#    UV: U = azimuth [0..1], V = vertical [0=ground .. 1=top feather]
def build_wave_curtain():
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs_u = 64
    segs_v = 12
    rings = []
    for j in range(segs_v + 1):
        v = j / float(segs_v)
        # Strictly aligned to the 3.5m Covenant sigil outer ring (no giant outward flare!)
        base_r = 0.945 + 0.025 * (v ** 1.4)
        z = -0.02 + 0.82 * v
        row = []
        for i in range(segs_u + 1):
            u = i / float(segs_u)
            a = u * 2.0 * math.pi
            flute = 1.0 + 0.012 * math.cos(a * 8.0) * math.sin(v * math.pi)
            r = base_r * flute
            row.append((bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)), u, v))
        rings.append(row)

    for j in range(segs_v):
        for i in range(segs_u):
            v00, u00, w00 = rings[j][i]
            v10, u10, w10 = rings[j][i + 1]
            v11, u11, w11 = rings[j + 1][i + 1]
            v01, u01, w01 = rings[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            for loop, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                loop[uv_layer].uv = uv

    obj = make_mesh_obj("SM_M16Dawn_WaveCurtain", bm)
    export_fbx(obj, "SM_M16Dawn_WaveCurtain")


# 5) SM_M16Dawn_WaveCore: Volumetric Feathered Sacred Sunburst Cross & Sky-Pillar Flash (ZERO low-poly spikes!)
#    Uses smooth soft-UV radial flare quads (UV in [0..1]x[0..1], center (0.5,0.5)) so shader Gaussian falloff
#    produces silky cinema-grade anamorphic lens flare + cathedral light cross + golden core glow!
def build_wave_core():
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    def add_quad_center(right: Vector, up: Vector, hw: float, hh: float):
        p0 = -right * hw - up * hh
        p1 =  right * hw - up * hh
        p2 =  right * hw + up * hh
        p3 = -right * hw + up * hh
        f = bm.faces.new((bm.verts.new(p0), bm.verts.new(p1), bm.verts.new(p2), bm.verts.new(p3)))
        for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            loop[uv_layer].uv = uv

    # 3 orthogonal starburst flare planes (always full volumetric glow from any 3D camera angle!)
    add_quad_center(Vector((1, 0, 0)), Vector((0, 0, 1)), 1.35, 1.55)
    add_quad_center(Vector((0, 1, 0)), Vector((0, 0, 1)), 1.35, 1.55)
    add_quad_center(Vector((0.707, 0.707, 0)), Vector((0, 0, 1)), 1.25, 1.45)
    add_quad_center(Vector((-0.707, 0.707, 0)), Vector((0, 0, 1)), 1.25, 1.45)
    # Horizontal equatorial flare plane
    add_quad_center(Vector((1, 0, 0)), Vector((0, 1, 0)), 1.45, 1.45)

    obj = make_mesh_obj("SM_M16Dawn_WaveCore", bm)
    export_fbx(obj, "SM_M16Dawn_WaveCore")


# 6) SM_M16Dawn_HealHalo: Allied Healing Sanctuary Halo (R=0.72m, H=1.85m ascending cylinder + crisp tilted double halo ring + base seal!)
def build_heal_halo():
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 48
    rings = []
    for j in range(9):
        v = j / 8.0
        r = 0.62 + 0.14 * math.sin(v * math.pi)
        z = v * 1.85
        row = []
        for i in range(segs + 1):
            u = i / float(segs)
            a = u * 2.0 * math.pi
            row.append((bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)), u, v))
        rings.append(row)
    for j in range(8):
        for i in range(segs):
            v00, u00, w00 = rings[j][i]
            v10, u10, w10 = rings[j][i + 1]
            v11, u11, w11 = rings[j + 1][i + 1]
            v01, u01, w01 = rings[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            for loop, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                loop[uv_layer].uv = uv

    # Prominent double sanctuary ring bands at waist & shoulder heights
    for z_mid in (0.45, 1.15):
        band_prof = [(0.54, z_mid - 0.08, 0.35), (0.76, z_mid, 0.50), (0.54, z_mid + 0.08, 0.65)]
        brings = []
        for r, z, v in band_prof:
            row = []
            for i in range(segs + 1):
                u = i / float(segs)
                a = u * 2.0 * math.pi
                row.append((bm.verts.new((math.cos(a) * r, math.sin(a) * r, z)), u, v))
            brings.append(row)
        for j in range(2):
            for i in range(segs):
                v00, u00, w00 = brings[j][i]
                v10, u10, w10 = brings[j][i + 1]
                v11, u11, w11 = brings[j + 1][i + 1]
                v01, u01, w01 = brings[j + 1][i]
                f = bm.faces.new((v00, v10, v11, v01))
                for loop, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                    loop[uv_layer].uv = uv

    obj = make_mesh_obj("SM_M16Dawn_HealHalo", bm)
    export_fbx(obj, "SM_M16Dawn_HealHalo")


# 7) SM_M16Dawn_VentRadiance: Sleek Volumetric Golden Glow Auras Nestled Tightly Inside Handguard Lancet Windows & 3 Magwell Gills!
#    EXACT M16A2 WPN_root coordinates (verified from step1_author_m16_dawn_blender.py):
#      -Y = muzzle, +Y = stock, +Z = up, +X = left, -X = right
#      BARREL_Z = 0.09155 m, CX = -0.00004 m, Handguard R_OUT = 0.0282 m
#      3 Handguard lancet cooling windows: BAYS = [-0.4715, -0.3760, -0.2805], W_HALF_L = 0.0392 m
#      3 Magwell cooling gills: Y = -0.1764 m, X = +/-0.0201 m, Z = [0.0215, 0.0310, 0.0405] m
#    Uses soft conformal outward-facing glow shells (NEVER protruding spiky fins!) + view-angle faded halo cards
#    so Ready state radiates rich golden bloom from every cooling vent with zero cardboard-edge artifacts!
def build_vent_radiance():
    clear_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    CX = -0.00004
    BARREL_Z = 0.09155
    R_OUT = 0.0282
    BAYS = (-0.4715, -0.3760, -0.2805)

    def add_soft_shell_quad(center: Vector, axis_u: Vector, axis_v: Vector, hu: float, hv: float, bulge_dir: Vector, bulge: float = 0.004):
        """3x3 gently domed conformal glow halo patch (UV center=(0.5,0.5) -> pure radial Gaussian golden glow, ZERO flat edge!)."""
        grid = []
        for j in range(3):
            tv = (j - 1)  # -1, 0, +1
            row = []
            for i in range(3):
                tu = (i - 1)  # -1, 0, +1
                b_amt = bulge * (1.0 - 0.45 * (tu * tu + tv * tv))
                pos = center + axis_u * (tu * hu) + axis_v * (tv * hv) + bulge_dir * b_amt
                row.append((bm.verts.new(pos), 0.5 + 0.5 * tu, 0.5 + 0.5 * tv))
            grid.append(row)
        for j in range(2):
            for i in range(2):
                v00, u00, w00 = grid[j][i]
                v10, u10, w10 = grid[j][i + 1]
                v11, u11, w11 = grid[j + 1][i + 1]
                v01, u01, w01 = grid[j + 1][i]
                f = bm.faces.new((v00, v10, v11, v01))
                for loop, uv in zip(f.loops, ((u00, w00), (u10, w10), (u11, w11), (u01, w01))):
                    loop[uv_layer].uv = uv

    # A) Handguard Left (+X) & Right (-X) Cooling Windows: multi-layer stacked conformal golden light halos
    #    (2 nested layers at +3mm and +10mm outside each glowing window -> lush volumetric depth from ALL angles, ZERO fins!)
    for side in (-1.0, 1.0):
        out_x = Vector((side, 0.0, 0.0))
        for bi, bay_y in enumerate(BAYS):
            if bi == 0:
                continue  # Keep Bay 1 barrel clean; Bays 2 & 3 house the blazing molten golden conduit!
            for off_x, hu, hv in ((0.0035, 0.044, 0.017), (0.0110, 0.052, 0.023)):
                add_soft_shell_quad(
                    center=Vector((CX + side * (R_OUT + off_x), bay_y, BARREL_Z)),
                    axis_u=Vector((0.0, 1.0, 0.0)),
                    axis_v=Vector((0.0, 0.0, 1.0)),
                    hu=hu, hv=hv,
                    bulge_dir=out_x, bulge=0.004,
                )

    # B) Handguard TOP Cooling Windows (Bays 2 & 3): sleek low-profile conformal glow halo (max +8mm above handguard, well below sightline!)
    for bay_y in (BAYS[1], BAYS[2]):
        add_soft_shell_quad(
            center=Vector((CX, bay_y, BARREL_Z + R_OUT + 0.004)),
            axis_u=Vector((0.0, 1.0, 0.0)),
            axis_v=Vector((1.0, 0.0, 0.0)),
            hu=0.044, hv=0.016,
            bulge_dir=Vector((0.0, 0.0, 1.0)), bulge=0.003,
        )

    # C) 3 Recessed Magwell Cooling Gills: stacked conformal golden radiance glow hugging left, right & front gills!
    for side in (-1.0, 1.0):
        out_x = Vector((side, 0.0, 0.0))
        for off_x, hu, hv in ((0.003, 0.015, 0.018), (0.009, 0.021, 0.024)):
            add_soft_shell_quad(
                center=Vector((side * (0.0205 + off_x), -0.1764, 0.0310)),
                axis_u=Vector((0.0, 1.0, 0.0)),
                axis_v=Vector((0.0, 0.0, 1.0)),
                hu=hu, hv=hv,
                bulge_dir=out_x, bulge=0.003,
            )
    # Front magwell gill radiance halo
    add_soft_shell_quad(
        center=Vector((CX, -0.1885, 0.0310)),
        axis_u=Vector((1.0, 0.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        hu=0.024, hv=0.019,
        bulge_dir=Vector((0.0, -1.0, 0.0)), bulge=0.003,
    )

    # D) Subtle Golden Crystal Core Left-Side Radiance Aura (centered on the 24-facet golden crystal!)
    add_soft_shell_quad(
        center=Vector((0.0285, -0.140, 0.0985)),
        axis_u=Vector((0.0, 1.0, 0.0)),
        axis_v=Vector((0.0, 0.0, 1.0)),
        hu=0.025, hv=0.025,
        bulge_dir=Vector((1.0, 0.0, 0.0)), bulge=0.004,
    )

    obj = make_mesh_obj("SM_M16Dawn_VentRadiance", bm)
    export_fbx(obj, "SM_M16Dawn_VentRadiance")


if __name__ == "__main__":
    build_wave_dome()
    build_wave_sigil()
    build_wave_shockring()
    build_wave_curtain()
    build_wave_core()
    build_heal_halo()
    build_vent_radiance()
    print("ALL_M16DAWN_VFX_MESHES_EXPORTED_OK")
'''


def run_blender_vfx_meshes():
    tmp_py = Path(r"D:\FPS3D\FPSGAME\Tools\M16DawnVerdict_20261214\_tmp_blender_vfx_meshes.py")
    tmp_py.write_text(BLENDER_VFX_SCRIPT, encoding="utf-8")
    try:
        cmd = [str(BLENDER_EXE), "--background", "--factory-startup", "--python", str(tmp_py)]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        for line in res.stdout.splitlines():
            if "EXPORTED_VFX_FBX" in line or "ALL_M16DAWN_VFX" in line:
                print(line)
    finally:
        if tmp_py.exists():
            tmp_py.unlink()


# ─────────────────────────────────────────────────────────────────────────────
# 4. Bespoke 48 kHz / 24-bit Layered Sacred Audio Masters (zero external deps beyond numpy)
#    - SW_M16Dawn_PurificationWave.wav (Stereo 1P/2D) & _3D.wav (Mono Spatial)
#    - SW_M16Dawn_ReadyChime.wav (Stereo 1P)
#    - SW_M16Dawn_AllyHeal.wav (Stereo) & _3D.wav (Mono Spatial)
# ─────────────────────────────────────────────────────────────────────────────
SR = 48000


def write_wav_24bit(path: Path, samples: np.ndarray, sr: int = SR):
    """Write float32 [-1, 1] array (mono (N,) or stereo (N,2)) to 24-bit PCM WAV."""
    arr = np.asarray(samples, dtype=np.float64)
    if arr.ndim == 1:
        channels = 1
        arr = arr[:, None]
    else:
        channels = arr.shape[1]
    peak = np.max(np.abs(arr))
    if peak > 0.891:  # -1.0 dBTP headroom ceiling
        arr = arr * (0.891 / peak)
    # 12ms fade-out safety + 2ms fade-in to guarantee zero DC click
    fade_in = min(int(0.002 * sr), len(arr) // 8)
    fade_out = min(int(0.025 * sr), len(arr) // 4)
    if fade_in > 1:
        arr[:fade_in] *= np.linspace(0.0, 1.0, fade_in)[:, None]
    if fade_out > 1:
        arr[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)[:, None]

    # Convert to signed 24-bit little-endian packed bytes
    scaled = np.clip(np.round(arr * 8388607.0), -8388608, 8388607).astype(np.int32)
    flat = scaled.reshape(-1)
    raw = np.empty((flat.size, 3), dtype=np.uint8)
    raw[:, 0] = flat & 0xFF
    raw[:, 1] = (flat >> 8) & 0xFF
    raw[:, 2] = (flat >> 16) & 0xFF

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(3)
        wf.setframerate(sr)
        wf.writeframes(raw.tobytes())
    print(f"GENERATED_WAV_24BIT: {path.name} ({channels}ch, {len(arr)/sr:.2f}s, peak={np.max(np.abs(arr)):.3f})")


def _soft_sat(x: np.ndarray, drive: float = 1.25) -> np.ndarray:
    return np.tanh(x * drive) / math.tanh(drive)


def _schroeder_reverb(mono: np.ndarray, sr: int = SR, wet: float = 0.28) -> np.ndarray:
    """Crisp stereo cathedral shimmer reverb via prime-delay feedback comb + stereo decorrelation."""
    n = len(mono)
    out_l = mono.copy()
    out_r = mono.copy()
    delays_l = [int(0.0297 * sr), int(0.0371 * sr), int(0.0411 * sr), int(0.0533 * sr)]
    delays_r = [int(0.0311 * sr), int(0.0389 * sr), int(0.0437 * sr), int(0.0563 * sr)]
    gains = [0.62, 0.58, 0.54, 0.48]
    for dl, dr, g in zip(delays_l, delays_r, gains):
        # Fast multi-tap exponential echo approximation (vectorized, zero Python sample loop!)
        acc_l = np.zeros(n, dtype=np.float64)
        acc_r = np.zeros(n, dtype=np.float64)
        for k in range(1, 9):
            gk = (g ** k) * 0.26
            sl, sr_off = dl * k, dr * k
            if sl < n:
                acc_l[sl:] += mono[: n - sl] * gk
            if sr_off < n:
                acc_r[sr_off:] += mono[: n - sr_off] * gk
        out_l += acc_l * wet
        out_r += acc_r * wet
    return np.stack([out_l, out_r], axis=-1)


def synthesize_audio_masters():
    rng = np.random.default_rng(1616)

    # 1) SW_M16Dawn_PurificationWave (1.60s):
    #    - Frame-0 punchy sub-bass shockwave boom (115 Hz -> 36 Hz)
    #    - Crisp radiant glass-crystal fracture transient
    #    - Majestic Cathedral Bronze-Gold Bell Chord (D4 + A4 + D5 + F#5 + A5 + shimmer overtones)
    #    - Airy upward golden purification sweep + sparkling crystalline chime tail
    dur = 1.60
    t = np.arange(int(dur * SR), dtype=np.float64) / SR
    # Layer A: Deep pressurized golden shockwave punch
    f_sub = 36.0 + 88.0 * np.exp(-t * 18.0)
    ph_sub = 2.0 * np.pi * np.cumsum(f_sub) / SR
    sub_env = (1.0 - np.exp(-t * 260.0)) * np.exp(-t * 4.8)
    layer_sub = np.sin(ph_sub) * sub_env * 0.56

    # Layer B: Resonant Cathedral Sacred Bell + Harmonic Overtones (D-major radiant triad + 9th)
    bell_partials = [
        (293.66, 0.30, 2.2),  # D4 fundamental
        (440.00, 0.24, 2.5),  # A4 fifth
        (587.33, 0.28, 2.9),  # D5 octave
        (739.99, 0.18, 3.4),  # F#5 major third (warm heroic dawn)
        (880.00, 0.16, 3.8),  # A5
        (1174.66, 0.13, 4.4), # D6 crystal crown
        (1318.51, 0.08, 4.9), # E6 shimmering add9
        (1760.00, 0.09, 5.6), # A6 bell overtone
        (2349.32, 0.06, 6.8), # D7 sparkle
        (3520.00, 0.04, 8.2), # A7 cathedral sheen
    ]
    layer_bell = np.zeros_like(t)
    for freq, amp, dec in bell_partials:
        # Subtle FM metallic bell clang on the first 45 ms
        fm = 0.65 * np.exp(-t * 28.0) * np.sin(2.0 * np.pi * (freq * 2.41) * t)
        env = (1.0 - np.exp(-t * 140.0)) * np.exp(-t * dec)
        layer_bell += amp * env * np.sin(2.0 * np.pi * freq * t + fm)

    # Layer C: Golden Air-Whoosh Wave Front (band-shaped filtered noise sweeping across 0.01..0.48s)
    wn = rng.standard_normal(len(t))
    # Simple moving-average bandpass shaping via cumulative sums (zero scipy dependency needed!)
    win1 = np.ones(14) / 14.0
    win2 = np.ones(90) / 90.0
    whoosh_band = np.convolve(wn, win1, mode="same") - np.convolve(wn, win2, mode="same")
    whoosh_env = (1.0 - np.exp(-t * 85.0)) * np.exp(-((t - 0.07) / 0.24) ** 2.0) * np.exp(-t * 2.2)
    layer_whoosh = whoosh_band * whoosh_env * 0.62

    # Layer D: Ascending Angelic Purification Shimmer Tail (0.08..1.45s staggered crystalline droplets)
    layer_shimmer = np.zeros_like(t)
    shimmer_notes = [1174.66, 1479.98, 1760.0, 2349.32, 2959.96, 3520.0]
    for idx, f_s in enumerate(shimmer_notes):
        t0 = 0.05 + idx * 0.065
        dt = np.maximum(0.0, t - t0)
        mask = (t >= t0).astype(np.float64)
        env = mask * (1.0 - np.exp(-dt * 75.0)) * np.exp(-dt * 4.5)
        layer_shimmer += 0.045 * env * np.sin(2.0 * np.pi * f_s * dt)

    wave_mono = _soft_sat(layer_sub + layer_bell * 0.72 + layer_whoosh + layer_shimmer, drive=1.18)
    wave_stereo = _schroeder_reverb(wave_mono, wet=0.32)
    write_wav_24bit(AUDIO_DIR / "SW_M16Dawn_PurificationWave.wav", wave_stereo)
    write_wav_24bit(AUDIO_DIR / "SW_M16Dawn_PurificationWave_3D.wav", np.mean(wave_stereo, axis=1))

    # 2) SW_M16Dawn_ReadyChime (0.62s): Crisp crystalline golden readiness chime (5 stacks & off CD!)
    dur_r = 0.62
    tr = np.arange(int(dur_r * SR), dtype=np.float64) / SR
    ready_mono = np.zeros_like(tr)
    for t0, f0, amp in ((0.00, 880.00, 0.28), (0.045, 1174.66, 0.34), (0.095, 1760.00, 0.30), (0.12, 2349.32, 0.16)):
        dt = np.maximum(0.0, tr - t0)
        mask = (tr >= t0).astype(np.float64)
        env = mask * (1.0 - np.exp(-dt * 240.0)) * np.exp(-dt * 7.8)
        fm = 0.25 * np.exp(-dt * 45.0) * np.sin(2.0 * np.pi * (f0 * 2.75) * dt)
        ready_mono += amp * env * np.sin(2.0 * np.pi * f0 * dt + fm)
    ready_stereo = _schroeder_reverb(ready_mono * 0.85, wet=0.26)
    write_wav_24bit(AUDIO_DIR / "SW_M16Dawn_ReadyChime.wav", ready_stereo)

    # 3) SW_M16Dawn_AllyHeal (0.78s): Warm rising golden harp-chime swell
    dur_h = 0.78
    th = np.arange(int(dur_h * SR), dtype=np.float64) / SR
    heal_mono = np.zeros_like(th)
    for t0, f0, amp in ((0.00, 587.33, 0.26), (0.055, 739.99, 0.24), (0.110, 880.00, 0.26), (0.165, 1174.66, 0.28), (0.22, 1479.98, 0.18)):
        dt = np.maximum(0.0, th - t0)
        mask = (th >= t0).astype(np.float64)
        env = mask * (1.0 - np.exp(-dt * 140.0)) * np.exp(-dt * 5.8)
        heal_mono += amp * env * (np.sin(2.0 * np.pi * f0 * dt) + 0.25 * np.sin(4.0 * np.pi * f0 * dt))
    heal_stereo = _schroeder_reverb(heal_mono * 0.80, wet=0.30)
    write_wav_24bit(AUDIO_DIR / "SW_M16Dawn_AllyHeal.wav", heal_stereo)
    write_wav_24bit(AUDIO_DIR / "SW_M16Dawn_AllyHeal_3D.wav", np.mean(heal_stereo, axis=1))


def make_texture_preview():
    """Save quick visual verification preview of our 2K Sacred Sigil & 1K Noise textures."""
    sig = Image.open(VFX_TEX_DIR / "T_M16Dawn_SacredSigil_2K.png").resize((768, 768), Image.LANCZOS)
    noi = Image.open(VFX_TEX_DIR / "T_M16Dawn_WaveNoise_1K.png").resize((768, 768), Image.LANCZOS)
    # Visualize Sigil tinted in rich ACES molten gold on dark background
    s_arr = np.asarray(sig, dtype=np.float32) / 255.0
    gold_r = np.clip(s_arr[..., 0] * 1.0 + s_arr[..., 1] * 0.85, 0.0, 1.0)
    gold_g = np.clip(s_arr[..., 0] * 0.72 + s_arr[..., 1] * 0.42, 0.0, 1.0)
    gold_b = np.clip(s_arr[..., 0] * 0.20 + s_arr[..., 1] * 0.06, 0.0, 1.0)
    sig_gold = Image.fromarray((np.stack([gold_r, gold_g, gold_b], axis=-1) * 255).astype(np.uint8))

    sheet = Image.new("RGB", (768 * 2 + 30, 820), (14, 15, 20))
    sheet.paste(sig_gold, (10, 40))
    sheet.paste(noi, (788, 40))
    dr = ImageDraw.Draw(sheet)
    dr.text((16, 12), "T_M16Dawn_SacredSigil_2K (Octagonal Dawn Seal + 8 Cathedral Lancet Arches)", fill=(245, 210, 120))
    dr.text((794, 12), "T_M16Dawn_WaveNoise_1K (R=Voronoi Caustics, G=Curtain Shafts, B=fBm Dissolve)", fill=(245, 210, 120))
    out = REV_DIR / "Preview_VFX_Textures_2K.png"
    sheet.save(out)
    print(f"SAVED_TEX_PREVIEW: {out}")


if __name__ == "__main__":
    generate_sacred_sigil_2k()
    generate_wave_noise_1k()
    run_blender_vfx_meshes()
    synthesize_audio_masters()
    make_texture_preview()
    print("STEP8A_COMPLETE")
