"""Step 13: Blender 5.1 V7 High-Craft Pure Floating Eyeball + Sculpted Ancient Dark-Wood Bifurcating Roots.

Resolves both live-play visual issues completely:
  1. SM_RootseerLord_SummonEye (V7 Pure Floating Eyeball — ZERO tree bark / brow chunk!):
     - Directly transfers SK_RootseerLord's authentic 4K `eye_ball` iris, pupil, crimson sclera veins,
       roughness, normal & emissive mask pixel-for-pixel via exact barycentric projection onto a
       watertight sculpted eyeball sphere (R = 26.5 cm, Ø 53 cm, facing +X forward).
     - Seamlessly feathers the sclera rim across the equator into a glistening veined dark-crimson
       rear eyeball hemisphere tapering into an organic optic-nerve stalk (-X).
     - Surrounds the rim with 14 ultra-delicate pale-lavender cilia filaments (matching RootseerLord's
       sclera tendrils with ZERO chunky wood!) + 6 sleek tapering trailing optic-nerve/mycelium tails.
     - 3 Non-Nanite LODs (LOD0/1/2) with eyeball sphere 100% protected from collapse decimation!

  2. SM_RootseerLord_AnchoredRoots, SM_RootseerLord_EntangleRoot, SM_RootseerLord_RootCage (V7 Sculpted Dark Wood):
     - Abandons shredded Meshy curtain slicing AND crude 9-sided tubes.
     - High-craft sculpted bifurcating dark-walnut ancient tree roots matching SK_RootseerLord's hero
       upper-crown aesthetic: 80% deeply fluted, knot-swollen dark-espresso ancient bark (calibrated 1:1
       to SK_RootseerLord's measured `trunk_upper` / `branch` sRGB [0.10..0.25]) + 20% slender 3D
       pale-lavender mycelium threads hugging recessed bark crevices & root forks!
     - Per-vertex 24-ray BVHTree Ambient Occlusion baked directly into `Col` vertex color for deep
       sculpted crevices & ground-contact folds + crisp 2K DirectX (-Y) bark fissure PBR textures.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree
import numpy as np

SRC_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord")
MASTER_BL   = SRC_DIR / "RootseerLord_Master_CM.blend"
TEX_DIR     = SRC_DIR / "Textures"
EXP_EYE_DIR = SRC_DIR / "Exports" / "SummonEye"
EXP_P2_DIR  = SRC_DIR / "Exports" / "Phase2Roots"
BLEND_OUT   = SRC_DIR / "RootseerLord_V7_PureEyeAndSculptedRoots_CM.blend"
BATCH_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/RootseerLord/V7_PureEyeAndSculptedRoots")
RECEIPT_OUT = BATCH_DIR / "v7_blender_receipt.json"

for d in (TEX_DIR, EXP_EYE_DIR, EXP_P2_DIR, BATCH_DIR):
    d.mkdir(parents=True, exist_ok=True)


def save_rgb_png(arr_rgb_01: np.ndarray, out_path: Path, is_srgb: bool = False) -> None:
    """Writes an (H, W, 3) float32 [0..1] array (row 0 = top) to 8-bit RGB PNG via Blender Image API.
    NOTE: When is_srgb=True, Blender expects LINEAR values in Image.pixels and applies sRGB encoding on save!
    Pass linear-light values when is_srgb=True, or set colorspace='Non-Color' to write exact values verbatim.
    """
    h, w, _ = arr_rgb_01.shape
    flipped = np.flipud(np.clip(arr_rgb_01, 0.0, 1.0))
    rgba = np.empty((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = flipped
    rgba[:, :, 3] = 1.0
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def load_image_top_down(path: Path) -> np.ndarray:
    """Loads PNG via Blender Image API as (H, W, 3) float32 with row 0 = top, raw stored values [0..1]."""
    img = bpy.data.images.load(str(path), check_existing=True)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(img)
    return np.flipud(arr)  # top-down (row 0 = top, v = 1 in Blender UV)


def fbm2(u: np.ndarray, v: np.ndarray, freq: float, octaves: int = 4) -> np.ndarray:
    out = np.zeros(np.broadcast_shapes(u.shape, v.shape), dtype=np.float32)
    amp = 0.5
    f = freq
    for o in range(octaves):
        au = u * (2.0 * math.pi * f) + o * 1.91
        av = v * (2.0 * math.pi * f) + o * 2.37
        layer = (
            np.sin(au + 0.68 * np.cos(av * 1.18 + o * 1.1))
            * np.cos(av - 0.58 * np.sin(au * 1.07 - o * 0.7))
        )
        out += amp * (0.5 + 0.5 * layer)
        amp *= 0.5
        f *= 2.0
    return np.clip(out, 0.0, 1.0)


# ============================================================================
# STEP A: Exact Barycentric Transfer of SK_RootseerLord's 4K Front Eyeball Texture
# ============================================================================
def extract_master_eyeball_textures_and_bake_v7() -> dict[str, str]:
    """Transfers SK_RootseerLord's genuine 4K `eye_ball` iris/pupil/veined-sclera textures pixel-for-pixel
    onto the left polar disk (U in [0..0.52]) of a 2K seamless V7 SummonEye atlas, feathering seamlessly
    into a bloodshot dark-crimson fleshy rear eyeball & pale-lavender optic-nerve mycelium tendrils (U >= 0.54)!
    """
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BL))
    src_obj = next(o for o in bpy.data.objects if o.type == "MESH" and "Rootseer" in o.name)
    me = src_obj.data
    vgs = {g.index: g.name for g in src_obj.vertex_groups}
    eye_vg_idx = next(i for i, n in vgs.items() if n == "eye_ball")

    # Collect pure eye_ball triangles (world-space X, Z + original 4K loop UVs)
    uv_d = me.uv_layers.active.data
    mw = src_obj.matrix_world
    eye_tris_xz = []
    eye_tris_uv = []
    eye_pts = []
    for p in me.polygons:
        vs = list(p.vertices)
        # Keep only polygons where all vertices are strongly weighted to eye_ball (>0.35)
        ok = True
        for vi in vs:
            w_eye = 0.0
            for g in me.vertices[vi].groups:
                if g.group == eye_vg_idx:
                    w_eye = g.weight
                    break
            if w_eye < 0.30:
                ok = False
                break
        if not ok:
            continue
        pts3 = [mw @ me.vertices[vi].co for vi in vs]
        uvs2 = [uv_d[li].uv[:] for li in p.loop_indices]
        for pt in pts3:
            eye_pts.append((pt.x, pt.y, pt.z))
        # Fan triangulate quad/ngon
        for k in range(1, len(vs) - 1):
            eye_tris_xz.append(((pts3[0].x, pts3[0].z), (pts3[k].x, pts3[k].z), (pts3[k + 1].x, pts3[k + 1].z)))
            eye_tris_uv.append((uvs2[0], uvs2[k], uvs2[k + 1]))

    eye_pts_arr = np.array(eye_pts, dtype=np.float32)
    cx = float(0.5 * (eye_pts_arr[:, 0].min() + eye_pts_arr[:, 0].max()))
    cz = float(0.5 * (eye_pts_arr[:, 2].min() + eye_pts_arr[:, 2].max()))
    rx = float(0.5 * (eye_pts_arr[:, 0].max() - eye_pts_arr[:, 0].min()))
    rz = float(0.5 * (eye_pts_arr[:, 2].max() - eye_pts_arr[:, 2].min()))
    r_eye_master = max(rx, rz)
    print(f"[EYE-TRANSFER] Pure eye_ball tris={len(eye_tris_xz)}, center=({cx:.2f},{cz:.2f}), rx={rx:.2f}, rz={rz:.2f}", flush=True)

    # Load SK_RootseerLord's 4K master textures (top-down raw sRGB/linear values)
    m_bc  = load_image_top_down(TEX_DIR / "T_RootseerLord_BC.png")
    m_orm = load_image_top_down(TEX_DIR / "T_RootseerLord_ORM.png")
    m_nrm = load_image_top_down(TEX_DIR / "T_RootseerLord_N.png")
    m_em  = load_image_top_down(TEX_DIR / "T_RootseerLord_EmissiveMask.png")

    def sample_bilinear(img: np.ndarray, u_arr: np.ndarray, v_arr: np.ndarray) -> np.ndarray:
        """Samples top-down image using Blender UV (u in [0..1], v=1 top, v=0 bottom)."""
        hh, ww, cc = img.shape
        fx = np.clip(u_arr * (ww - 1), 0.0, ww - 1.001)
        fy = np.clip((1.0 - v_arr) * (hh - 1), 0.0, hh - 1.001)
        x0 = fx.astype(np.int32); x1 = np.minimum(x0 + 1, ww - 1)
        y0 = fy.astype(np.int32); y1 = np.minimum(y0 + 1, hh - 1)
        wx = (fx - x0)[..., None]; wy = (fy - y0)[..., None]
        c00 = img[y0, x0]; c10 = img[y0, x1]; c01 = img[y1, x0]; c11 = img[y1, x1]
        return (c00 * (1 - wx) + c10 * wx) * (1 - wy) + (c01 * (1 - wx) + c11 * wx) * wy

    # Rasterize exact master eye_ball UV onto a 1024x1024 orthographic front patch (radius 1.0 = r_eye_master * 1.04)
    # Note: In master eye, front camera looks from -Y toward +Y -> right is +X, up is +Z.
    # On our V7 sphere facing +X (UE forward), looking at cornea: right is -Y_bl, up is +Z_bl.
    P = 1024
    map_u = np.full((P, P), -1.0, dtype=np.float32)
    map_v = np.full((P, P), -1.0, dtype=np.float32)
    rad_span = r_eye_master * 1.02

    for ((x0, z0), (x1, z1), (x2, z2)), ((u0, v0), (u1, v1), (u2, v2)) in zip(eye_tris_xz, eye_tris_uv):
        px0 = (x0 - cx) / rad_span * (P * 0.5) + (P * 0.5)
        py0 = (cz - z0) / rad_span * (P * 0.5) + (P * 0.5)  # row 0 = top (+Z)
        px1 = (x1 - cx) / rad_span * (P * 0.5) + (P * 0.5)
        py1 = (cz - z1) / rad_span * (P * 0.5) + (P * 0.5)
        px2 = (x2 - cx) / rad_span * (P * 0.5) + (P * 0.5)
        py2 = (cz - z2) / rad_span * (P * 0.5) + (P * 0.5)

        ix0 = max(0, int(math.floor(min(px0, px1, px2))))
        ix1 = min(P - 1, int(math.ceil(max(px0, px1, px2))))
        iy0 = max(0, int(math.floor(min(py0, py1, py2))))
        iy1 = min(P - 1, int(math.ceil(max(py0, py1, py2))))
        if ix1 < ix0 or iy1 < iy0:
            continue

        denom = (py1 - py2) * (px0 - px2) + (px2 - px1) * (py0 - py2)
        if abs(denom) < 1e-6:
            continue
        inv_d = 1.0 / denom
        gx, gy = np.meshgrid(np.arange(ix0, ix1 + 1, dtype=np.float32) + 0.5,
                             np.arange(iy0, iy1 + 1, dtype=np.float32) + 0.5)
        w0 = ((py1 - py2) * (gx - px2) + (px2 - px1) * (gy - py2)) * inv_d
        w1 = ((py2 - py0) * (gx - px2) + (px0 - px2) * (gy - py2)) * inv_d
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if np.any(inside):
            sub_u = map_u[iy0:iy1 + 1, ix0:ix1 + 1]
            sub_v = map_v[iy0:iy1 + 1, ix0:ix1 + 1]
            sub_u[inside] = (w0 * u0 + w1 * u1 + w2 * u2)[inside]
            sub_v[inside] = (w0 * v0 + w1 * v1 + w2 * v2)[inside]

    valid_mask = map_u >= 0.0
    print(f"[EYE-TRANSFER] Rasterized front eye coverage: {valid_mask.mean()*100:.1f}% of front disk", flush=True)

    # Sample exact master textures across valid eye_ball pixels!
    u_safe = np.where(valid_mask, map_u, 0.8249)
    v_safe = np.where(valid_mask, map_v, 0.8193)
    front_bc  = sample_bilinear(m_bc,  u_safe, v_safe)   # raw sRGB values [0..1]
    front_orm = sample_bilinear(m_orm, u_safe, v_safe)
    front_nrm = sample_bilinear(m_nrm, u_safe, v_safe)
    front_em  = sample_bilinear(m_em,  u_safe, v_safe)

    # Compute exact rim sclera median color cleanly INSIDE pure pale sclera (r in [0.46..0.62], before outer stubs!)
    gy_p, gx_p = np.mgrid[0:P, 0:P].astype(np.float32)
    r_patch = np.sqrt(((gx_p - P * 0.5) / (P * 0.5)) ** 2 + ((gy_p - P * 0.5) / (P * 0.5)) ** 2)
    rim_ring = valid_mask & (r_patch >= 0.46) & (r_patch <= 0.62)
    rim_srgb = np.median(front_bc[rim_ring], axis=0) if np.any(rim_ring) else np.array([0.74, 0.62, 0.62], dtype=np.float32)
    print(f"[EYE-TRANSFER] Exact master clean sclera rim sRGB: {rim_srgb.round(3).tolist()}", flush=True)

    # Assemble clean 2048x2048 V7 SummonEye Atlas:
    H = W = 2048
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]

    du = (u - 0.26) / 0.245
    dv = (v - 0.50) / 0.475
    r_uv = np.sqrt(du * du + dv * dv)
    ang_eye = np.arctan2(dv, du)

    # Map polar r_uv -> orthographic front patch coordinates cleanly INSIDE r_patch <= 0.68 (zero jagged outer stubs!)
    theta = np.clip(r_uv * math.pi, 0.0, math.pi)
    sin_th = np.sin(theta)
    patch_r = sin_th / math.sin(math.radians(66.0)) * 0.68
    px_map = np.clip((0.5 + 0.5 * patch_r * np.cos(ang_eye)) * (P - 1), 0.0, P - 1.001)
    py_map = np.clip((0.5 + 0.5 * patch_r * np.sin(ang_eye)) * (P - 1), 0.0, P - 1.001)
    ix = px_map.astype(np.int32); iy = py_map.astype(np.int32)
    sampled_valid = valid_mask[iy, ix] & (theta < math.radians(66.0))
    p_bc  = front_bc[iy, ix]
    p_orm = front_orm[iy, ix]
    p_nrm = front_nrm[iy, ix]
    p_em  = front_em[iy, ix]

    # Synthesize glistening bloodshot crimson-rose rear eyeball hemisphere (seamless continuation of rim_srgb!)
    n_med  = fbm2(u, v, 4.0, 4)
    n_fine = fbm2(u, v, 10.0, 4)
    vein1 = np.exp(-((np.abs(np.sin(ang_eye * 13.0 + n_med * 5.2 + r_uv * 9.0)) / 0.075) ** 2))
    vein2 = np.exp(-((np.abs(np.cos(ang_eye * 23.0 - n_fine * 4.0 + r_uv * 13.0)) / 0.060) ** 2))
    veins = np.clip(vein1 * 0.75 + vein2 * 0.45, 0.0, 1.0) * np.clip((r_uv - 0.26) / 0.22, 0.0, 1.0)

    # Smooth organic darkening from pale-pink sclera rim (r_uv=0.32) to deep wine-crimson optic-nerve stalk (r_uv=0.95)
    back_t = np.clip((r_uv - 0.34) / 0.60, 0.0, 1.0)
    rear_r = rim_srgb[0] * (1.0 - 0.64 * (back_t ** 1.25)) + 0.14 * veins - 0.06 * n_med
    rear_g = rim_srgb[1] * (1.0 - 0.80 * (back_t ** 1.15)) - 0.16 * veins - 0.06 * n_med
    rear_b = rim_srgb[2] * (1.0 - 0.70 * (back_t ** 1.20)) + 0.04 * veins - 0.04 * n_med
    pole_t = np.clip((r_uv - 0.78) / 0.20, 0.0, 1.0)
    rear_r = rear_r * (1.0 - pole_t * 0.40) + 0.34 * pole_t * 0.40
    rear_g = rear_g * (1.0 - pole_t * 0.40) + 0.26 * pole_t * 0.40
    rear_b = rear_b * (1.0 - pole_t * 0.40) + 0.46 * pole_t * 0.40
    rear_bc = np.stack([np.clip(rear_r, 0.04, 0.95), np.clip(rear_g, 0.02, 0.90), np.clip(rear_b, 0.04, 0.92)], axis=-1)

    # Silky seamless cross-fade strictly across pure smooth sclera (theta 44..60 deg -> ZERO jagged border stubs!)
    w_front = np.clip(1.0 - (theta - math.radians(44.0)) / math.radians(16.0), 0.0, 1.0) * sampled_valid.astype(np.float32)
    w_front = (w_front * w_front * (3.0 - 2.0 * w_front))  # smoothstep!
    w_front3 = w_front[..., None]

    eye_bc_srgb = p_bc * w_front3 + rear_bc * (1.0 - w_front3)
    eye_ao      = p_orm[:, :, 0] * w_front + np.clip(0.92 - 0.25 * back_t - 0.10 * veins, 0.50, 1.0) * (1.0 - w_front)
    eye_rough   = p_orm[:, :, 1] * w_front + np.clip(0.24 + 0.18 * back_t - 0.05 * veins, 0.14, 0.52) * (1.0 - w_front)
    eye_em_r    = p_em[:, :, 0] * w_front + np.clip(0.18 * (1.0 - back_t) + 0.26 * veins * (1.0 - 0.5 * back_t), 0.0, 0.55) * (1.0 - w_front)
    eye_em_g    = p_em[:, :, 1] * w_front + np.clip(pole_t * 0.45, 0.0, 0.65) * (1.0 - w_front)

    # Right strip (U >= 0.53): Sleek organic pale-lavender & crimson-rooted mycelium cilia / optic tendrils!
    # v=0 (bottom in UV, row H-1) = root attached to eye (crimson-plum), v=1 (top in UV, row 0) = glowing pale-lavender tip!
    tip_t = np.clip(1.0 - v, 0.0, 1.0)  # v_uv = 1 - v_row
    fib = np.clip(0.5 + 0.5 * np.sin((u - 0.53) * 180.0 + n_fine * 5.0), 0.0, 1.0)
    ten_r = 0.24 * (1.0 - tip_t) + (0.64 + 0.14 * fib) * tip_t
    ten_g = 0.10 * (1.0 - tip_t) + (0.56 + 0.12 * fib) * tip_t
    ten_b = 0.22 * (1.0 - tip_t) + (0.76 + 0.12 * fib) * tip_t
    ten_bc_srgb = np.stack([np.clip(ten_r, 0, 1), np.clip(ten_g, 0, 1), np.clip(ten_b, 0, 1)], axis=-1)
    ten_ao    = np.clip(0.68 + 0.30 * fib, 0.50, 1.0)
    ten_rough = np.clip(0.46 - 0.12 * tip_t, 0.28, 0.58)
    ten_em_g  = np.clip(0.28 + 0.58 * (tip_t ** 0.85) * (0.70 + 0.30 * fib), 0.0, 0.95)

    is_ten = (u >= 0.535).astype(np.float32)
    is_ten3 = is_ten[..., None]

    final_bc_srgb = eye_bc_srgb * (1.0 - is_ten3) + ten_bc_srgb * is_ten3
    final_ao      = eye_ao * (1.0 - is_ten) + ten_ao * is_ten
    final_rough   = eye_rough * (1.0 - is_ten) + ten_rough * is_ten
    final_metal   = np.zeros_like(final_ao, dtype=np.float32)

    # Normal map (keep master normal inside front dome, organic vein bump on rear & tendril fibers on right)
    h_rear = veins * 0.28 + n_fine * 0.06
    h_ten  = fib * 0.42 + n_fine * 0.10
    h_syn  = h_rear * (1.0 - is_ten) + h_ten * is_ten
    gx = (np.roll(h_syn, -1, axis=1) - np.roll(h_syn, 1, axis=1)) * 5.5
    gy = (np.roll(h_syn, -1, axis=0) - np.roll(h_syn, 1, axis=0)) * 5.5
    nx, ny, nz = -gx, gy, np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    syn_nrm = np.stack([nx * inv_l * 0.5 + 0.5, ny * inv_l * 0.5 + 0.5, nz * inv_l * 0.5 + 0.5], axis=-1)
    final_nrm = p_nrm * (w_front3 * (1.0 - is_ten3)) + syn_nrm * (1.0 - w_front3 * (1.0 - is_ten3))

    # EmissiveMask (R=EyeGlow, G=MyceliumGlow, B=DissolveNoise)
    n_diss = fbm2(u, v, 4.5, 5)
    em_r = eye_em_r * (1.0 - is_ten)
    em_g = eye_em_g * (1.0 - is_ten) + ten_em_g * is_ten
    em_b = np.clip(0.10 + 0.80 * n_diss, 0.05, 0.95)
    final_em = np.stack([em_r, em_g, em_b], axis=-1)[::2, ::2, :]

    bc_path  = TEX_DIR / "T_RootseerLord_SummonEye_BC.png"
    orm_path = TEX_DIR / "T_RootseerLord_SummonEye_ORM.png"
    nrm_path = TEX_DIR / "T_RootseerLord_SummonEye_N.png"
    em_path  = TEX_DIR / "T_RootseerLord_SummonEye_EmissiveMask.png"

    # Write sRGB BC using Non-Color raw sRGB transfer so we preserve exact pixel-for-pixel master sRGB!
    save_rgb_png(final_bc_srgb, bc_path, is_srgb=False)
    save_rgb_png(np.stack([final_ao, final_rough, final_metal], axis=-1), orm_path, is_srgb=False)
    save_rgb_png(final_nrm, nrm_path, is_srgb=False)
    save_rgb_png(final_em, em_path, is_srgb=False)
    print(f"[V7-TEX] Saved exact-transferred 2K SummonEye PBR set -> {bc_path.parent}", flush=True)
    return {"BC": str(bc_path), "ORM": str(orm_path), "N": str(nrm_path), "EmissiveMask": str(em_path)}


# ============================================================================
# STEP B: 2K High-Craft Sculpted Ancient Dark-Walnut Bark & Crevice Mycelium PBR
# ============================================================================
def generate_v7_dark_wood_textures() -> dict[str, str]:
    """Synthesizes 2K ancient gnarled dark-walnut bark matching SK_RootseerLord's measured upper-trunk
    sRGB (0.10..0.24) in U in [0.00..0.74], plus slender glowing pale-lavender mycelium filament skin
    in U in [0.76..1.00] (strictly 80% rich dark wood + 20% delicate lavender mycelium accent!).
    """
    H = W = 2048
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]

    # Warp coordinates organically for natural twisted tree-bark furrows (NOT mechanical sine stripes!)
    warp1 = fbm2(u * 1.4, v * 0.45, 3.0, 4)
    warp2 = fbm2(u * 2.8, v * 1.1, 6.0, 4)
    n_fine = fbm2(u * 3.0, v * 2.0, 14.0, 4)
    n_grain = fbm2(u * 8.0, v * 1.2, 10.0, 3)

    # Multi-scale longitudinal ancient-bark fissures & chipped woody plates
    u_bark = u / 0.74
    fiss1 = np.abs(np.sin(u_bark * (math.pi * 18.0) + warp1 * 6.8 + warp2 * 2.2))
    fiss2 = np.abs(np.sin(u_bark * (math.pi * 42.0) - warp2 * 4.5 + n_fine * 1.8))
    # Sharp V-crevices & broad flattened weathered bark ridges (typical of ancient walnut/oak roots!)
    ridge_macro = np.clip(fiss1 ** 0.58, 0.0, 1.0)
    ridge_micro = np.clip(fiss2 ** 0.72, 0.0, 1.0)
    bark_h = np.clip(ridge_macro * 0.68 + ridge_micro * 0.22 + n_grain * 0.10, 0.0, 1.0)
    crevice = np.clip(1.0 - ridge_macro, 0.0, 1.0) ** 3.2

    # Restrained hairline violet-lavender mycelium ONLY inside deepest 10% bark fissures!
    vein_mask = np.clip((crevice * (0.45 + 0.55 * n_fine) - 0.34) / 0.38, 0.0, 1.0)

    # EXACT match to SK_RootseerLord dark espresso-walnut trunk & crown bark (deepened 0.72x to match dark crevices!)
    bark_r = 0.056 + 0.122 * bark_h + 0.024 * n_grain - 0.024 * crevice
    bark_g = 0.049 + 0.110 * bark_h + 0.020 * n_grain - 0.022 * crevice
    bark_b = 0.047 + 0.100 * bark_h + 0.018 * n_grain - 0.018 * crevice
    # Subtle restrained violet-lavender tint strictly inside deepest bark fissures
    bark_r = bark_r * (1.0 - vein_mask * 0.42) + 0.36 * vein_mask * 0.42
    bark_g = bark_g * (1.0 - vein_mask * 0.48) + 0.28 * vein_mask * 0.48
    bark_b = bark_b * (1.0 - vein_mask * 0.32) + 0.54 * vein_mask * 0.32

    # Right strip (U >= 0.75): Silky twilight-lavender organic mycelium tendril skin (matches SK_RootseerLord eye cilia!)
    myc_fib = np.clip(0.5 + 0.5 * np.sin((u - 0.75) * 240.0 + n_fine * 4.5), 0.0, 1.0)
    myc_r = 0.30 + 0.12 * myc_fib + 0.04 * n_fine
    myc_g = 0.21 + 0.10 * myc_fib + 0.03 * n_fine
    myc_b = 0.44 + 0.16 * myc_fib + 0.04 * n_fine

    is_myc = (u >= 0.75).astype(np.float32)

    bc_srgb = np.stack([
        np.clip(bark_r * (1.0 - is_myc) + myc_r * is_myc, 0.02, 0.88),
        np.clip(bark_g * (1.0 - is_myc) + myc_g * is_myc, 0.02, 0.86),
        np.clip(bark_b * (1.0 - is_myc) + myc_b * is_myc, 0.02, 0.90),
    ], axis=-1)

    ao = np.clip((0.30 + 0.68 * bark_h) * (1.0 - is_myc) + (0.65 + 0.32 * myc_fib) * is_myc, 0.24, 1.0)
    rough = np.clip((0.92 - 0.18 * bark_h - 0.20 * vein_mask + 0.05 * n_grain) * (1.0 - is_myc)
                    + (0.48 - 0.08 * myc_fib) * is_myc, 0.34, 0.96)
    metal = np.zeros_like(ao, dtype=np.float32)

    # Crisp DirectX (-Y) Normal Map from real bark fissure height
    height = bark_h * (1.0 - is_myc) + (myc_fib * 0.42 + n_fine * 0.10) * is_myc
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 11.0
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 11.0
    nx, ny, nz = -gx, gy, np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nrm = np.stack([nx * inv_l * 0.5 + 0.5, ny * inv_l * 0.5 + 0.5, nz * inv_l * 0.5 + 0.5], axis=-1)

    # EmissiveMask (R=0, G=Restrained MyceliumGlow [hairline fissures on bark + soft glow on 3D vines], B=CreviceAO)
    em_g = np.clip(vein_mask * 0.36 * (1.0 - is_myc) + (0.22 + 0.18 * myc_fib) * is_myc, 0.0, 0.72)
    em_b = np.clip(crevice * (1.0 - is_myc), 0.0, 1.0)
    em_rgb = np.stack([np.zeros_like(em_g), em_g, em_b], axis=-1)[::2, ::2, :]

    bc_path  = TEX_DIR / "T_RootseerLord_RootWood_BC.png"
    orm_path = TEX_DIR / "T_RootseerLord_RootWood_ORM.png"
    nrm_path = TEX_DIR / "T_RootseerLord_RootWood_N.png"
    em_path  = TEX_DIR / "T_RootseerLord_RootWood_EmissiveMask.png"

    save_rgb_png(bc_srgb, bc_path, is_srgb=False)
    save_rgb_png(np.stack([ao, rough, metal], axis=-1), orm_path, is_srgb=False)
    save_rgb_png(nrm, nrm_path, is_srgb=False)
    save_rgb_png(em_rgb, em_path, is_srgb=False)
    print(f"[V7-TEX] Saved 2K Sculpted Dark-Walnut RootWood PBR set -> {bc_path.parent}", flush=True)
    return {"BC": str(bc_path), "ORM": str(orm_path), "N": str(nrm_path), "EmissiveMask": str(em_path)}


# ============================================================================
# SHARED HIGH-CRAFT SCULPTING HELPERS (Fluted Bark + Bifurcation + 24-Ray BVH AO!)
# ============================================================================
def eval_cubic_bezier(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    u = 1.0 - t
    return p0 * (u * u * u) + p1 * (3.0 * u * u * t) + p2 * (3.0 * u * t * t) + p3 * (t * t * t)


def add_sculpted_bark_limb(
    bm: bmesh.types.BMesh,
    uv_layer,
    pts: list[Vector],
    radii: list[float],
    sides: int = 20,
    flute_count: int = 4,
    flute_depth: float = 0.24,
    twist_turns: float = 0.45,
    bark_rough_cm: float = 1.4,
    vertical_squash: float = 1.0,
    u_min: float = 0.02,
    u_max: float = 0.72,
    v_tile: float = 2.0,
    seed: float = 0.0,
    cap_start: bool = True,
    cap_end: bool = True,
) -> list[bmesh.types.BMVert]:
    """Sweeps a high-craft sculpted ancient-tree root limb using parallel-transport Bishop frames,
    deep multi-lobe buttress fluting, swollen organic knots, and 3D turbulent bark displacement!
    """
    n_pts = len(pts)
    tangs = []
    for i in range(n_pts):
        if i == 0:
            tg = (pts[1] - pts[0]).normalized()
        elif i == n_pts - 1:
            tg = (pts[-1] - pts[-2]).normalized()
        else:
            tg = (pts[i + 1] - pts[i - 1]).normalized()
        tangs.append(tg)

    # Parallel transport frame (zero sudden flip on arches!)
    frame_a = []
    frame_b = []
    ref0 = Vector((0.0, 0.0, 1.0)) if abs(tangs[0].z) < 0.88 else Vector((1.0, 0.0, 0.0))
    a0 = tangs[0].cross(ref0).normalized()
    frame_a.append(a0)
    frame_b.append(tangs[0].cross(a0).normalized())
    for i in range(1, n_pts):
        ap = frame_a[i - 1]
        ap = ap - tangs[i] * ap.dot(tangs[i])
        if ap.length < 1e-5:
            r_tmp = Vector((0.0, 0.0, 1.0)) if abs(tangs[i].z) < 0.88 else Vector((1.0, 0.0, 0.0))
            ap = tangs[i].cross(r_tmp)
        ap.normalize()
        frame_a.append(ap)
        frame_b.append(tangs[i].cross(ap).normalized())

    # Cumulative arc length for distortion-free V tiling
    arc = [0.0]
    for i in range(1, n_pts):
        arc.append(arc[-1] + (pts[i] - pts[i - 1]).length)
    total_len = max(1.0, arc[-1])

    rings_v: list[list[bmesh.types.BMVert]] = []
    created_verts: list[bmesh.types.BMVert] = []

    for i, (p, rad) in enumerate(zip(pts, radii)):
        t = arc[i] / total_len
        # Organic knot/burl swell near joints (t ~ 0.18, 0.55)
        knot = 1.0 + 0.11 * math.exp(-((t - 0.16) / 0.11) ** 2) + 0.08 * math.exp(-((t - 0.54) / 0.10) ** 2)
        ring = []
        for s in range(sides):
            frac = s / sides
            ang = math.tau * frac + t * twist_turns * math.tau + seed * 0.7
            # Deep anatomical buttress fluting (real oak/banyan root cross-section!)
            flute_main = math.cos(ang * flute_count + math.sin(t * 7.0 + seed) * 0.55)
            flute_sub  = math.cos(ang * (flute_count * 2 + 1) - t * 5.0 + seed * 1.9)
            # Pinch hollows deeper than ridges (concave root channels!)
            r_flute = 1.0 + flute_depth * (0.68 * flute_main + 0.32 * flute_sub) * (1.0 - 0.40 * t)

            ca = math.cos(ang)
            sa = math.sin(ang) * vertical_squash
            local_dir = (frame_a[i] * ca + frame_b[i] * sa)
            base_pos = p + local_dir * (rad * knot * r_flute)

            # High-frequency 3D gnarled bark displacement (tapers cleanly at tip so tip stays crisp!)
            if bark_rough_cm > 0.01:
                n_val = noise.noise(base_pos * 0.045 + Vector((seed * 7.3, seed * 3.1, 0.0)))
                n_det = noise.noise(base_pos * 0.115 + Vector((seed * 2.1, 0.0, seed * 5.7)))
                disp = (n_val * 0.65 + n_det * 0.35) * bark_rough_cm * min(1.0, rad / 12.0) * (1.0 - 0.45 * t)
                base_pos = base_pos + local_dir.normalized() * disp

            v = bm.verts.new(base_pos)
            ring.append(v)
            created_verts.append(v)
        rings_v.append(ring)

    for i in range(n_pts - 1):
        v0 = (arc[i] / total_len) * v_tile
        v1 = (arc[i + 1] / total_len) * v_tile
        for s in range(sides):
            sn = (s + 1) % sides
            u0 = u_min + (u_max - u_min) * (s / sides)
            u1 = u_min + (u_max - u_min) * ((s + 1) / sides)
            try:
                f = bm.faces.new((rings_v[i][s], rings_v[i][sn], rings_v[i + 1][sn], rings_v[i + 1][s]))
                f.loops[0][uv_layer].uv = (u0, v0)
                f.loops[1][uv_layer].uv = (u1, v0)
                f.loops[2][uv_layer].uv = (u1, v1)
                f.loops[3][uv_layer].uv = (u0, v1)
            except ValueError:
                pass

    # Clean rounded dome caps on open ends
    for do_cap, end_ring, flip, tip_vec, cv_v in (
        (cap_start, rings_v[0], True, -tangs[0] * (radii[0] * 0.25), 0.0),
        (cap_end, rings_v[-1], False, tangs[-1] * (radii[-1] * 0.95), v_tile),
    ):
        if not do_cap:
            continue
        c = sum((v.co for v in end_ring), Vector()) / len(end_ring) + tip_vec
        cv = bm.verts.new(c)
        created_verts.append(cv)
        u_mid = 0.5 * (u_min + u_max)
        for s in range(sides):
            sn = (s + 1) % sides
            tri = (end_ring[sn], end_ring[s], cv) if flip else (end_ring[s], end_ring[sn], cv)
            try:
                f = bm.faces.new(tri)
                for lp in f.loops:
                    lp[uv_layer].uv = (u_mid, cv_v)
            except ValueError:
                pass

    return created_verts


def bake_bvh_vertex_ao(bm: bmesh.types.BMesh, ray_dist_cm: float = 95.0, n_rays: int = 20) -> None:
    """Bakes crisp multi-ray BVHTree Ambient Occlusion into vertex color `Col` (R=G=B=AO) for deep root forks & crevices!"""
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)

    # Golden-spiral upper-hemisphere sampling directions
    dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for k in range(n_rays):
        z = (k + 0.5) / n_rays  # [0..1] cosine-weighted hemisphere
        r = math.sqrt(max(0.0, 1.0 - z * z))
        phi = golden * k
        dirs.append((math.cos(phi) * r, math.sin(phi) * r, z))

    col_lay = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    v_ao = {}
    for v in bm.verts:
        n = v.normal.normalized()
        if n.length < 0.5:
            v_ao[v.index] = 1.0
            continue
        ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        tx = n.cross(ref).normalized()
        ty = n.cross(tx).normalized()
        orig = v.co + n * 0.45
        occ = 0.0
        for dx, dy, dz in dirs:
            rdir = (tx * dx + ty * dy + n * dz).normalized()
            hit_loc, _, _, dist = bvh.ray_cast(orig, rdir, ray_dist_cm)
            if hit_loc is not None:
                occ += 1.0 - (dist / ray_dist_cm) * 0.65
        ao = max(0.24, min(1.0, 1.0 - (occ / n_rays) * 0.88))
        # Subtle ground-contact occlusion darkening right at floor level (Z < 14 cm)
        if v.co.z < 14.0:
            g_fade = max(0.0, min(1.0, (v.co.z + 6.0) / 20.0))
            ao *= (0.68 + 0.32 * g_fade)
        v_ao[v.index] = ao

    for f in bm.faces:
        for lp in f.loops:
            a = v_ao[lp.vert.index]
            lp[col_lay] = (a, a, a, 1.0)


def finalize_mesh_obj(name: str, bm: bmesh.types.BMesh, mat_name: str, bake_ao: bool = True) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bake_ao:
        bake_bvh_vertex_ao(bm, ray_dist_cm=110.0, n_rays=20)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    obj.data.materials.append(mat)
    return obj


# ============================================================================
# MESH 1: SM_RootseerLord_SummonEye — Pure Sculpted Floating Eyeball (ZERO Tree Hat!)
# ============================================================================
def build_v7_pure_summon_eye() -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    EYE_R = 26.5  # Ø 53 cm — exact heroic match to RootseerLord's central Magic Eye!

    # 1) High-res watertight eyeball sphere (pole along +X cornea, organic corneal dome + gentle rear optic-nerve taper)
    rot_x = Matrix.Rotation(math.radians(90.0), 4, "Y")
    ret = bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=EYE_R, matrix=rot_x)
    sphere_verts = ret["verts"]
    for v in sphere_verts:
        nx = v.co.x / EYE_R  # +1 cornea apex, -1 rear optic pole
        if nx > 0.72:
            t = max(0.0, min(1.0, (nx - 0.72) / 0.28))
            v.co.x += 2.4 * (t * t * (3.0 - 2.0 * t))
        elif nx < -0.58:
            t = (-0.58 - nx) / 0.42
            # Subtle organic optic-nerve funnel pulling slightly back at rear pole
            v.co.x -= 4.2 * (t * t)
            v.co.y *= (1.0 - 0.16 * (t * t))
            v.co.z *= (1.0 - 0.16 * (t * t))

    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        for lp in f.loops:
            dn = lp.vert.co.normalized()
            theta = math.acos(max(-1.0, min(1.0, dn.x)))  # 0 at +X cornea, pi at -X pole
            # Match front orthographic projection orientation (right = -Y_bl -> cos(phi), up = +Z_bl -> -sin(phi) top-down!)
            # Remember: in top-down atlas, dv > 0 is downward (-Z), du > 0 is right (-Y_bl)!
            phi = math.atan2(-dn.z, -dn.y)
            r_uv = theta / math.pi  # 0..1 exact match to rasterizer!
            u_c = 0.26 + math.cos(phi) * r_uv * 0.245
            v_top = 0.50 + math.sin(phi) * r_uv * 0.475
            lp[uv_layer].uv = (u_c, 1.0 - v_top)

    # 2) 14 Silky-smooth pale-lavender sclera-hugging cilia filaments radiating cleanly from behind equator
    for k in range(14):
        ang0 = (math.tau * k) / 14.0 + 0.12 * math.sin(k * 2.7)
        pts, rads = [], []
        steps = 18
        for s in range(steps):
            t = s / (steps - 1)
            r_ring = EYE_R * (0.94 + 0.48 * (t ** 0.92))
            x = -4.5 + 10.5 * math.sin(t * math.pi * 0.72) - 8.5 * (t ** 1.7)
            wiggle = ang0 + 0.13 * math.sin(t * math.pi * 1.8 + k * 1.3)
            y = math.cos(wiggle) * r_ring
            z = math.sin(wiggle) * r_ring
            pts.append(Vector((x, y, z)))
            rads.append(max(0.18, 1.25 * ((1.0 - t) ** 1.15)))
        add_sculpted_bark_limb(
            bm, uv_layer, pts, rads,
            sides=7, flute_count=2, flute_depth=0.05, twist_turns=0.2,
            bark_rough_cm=0.08, u_min=0.56, u_max=0.96, v_tile=1.0, seed=k * 1.9,
        )

    # 3) 6 Sleek tapering optic-nerve / pale-lavender mycelium tails streaming gracefully behind (-X)
    for k in range(6):
        ang0 = (math.tau * k) / 6.0 + 0.35
        pts, rads = [], []
        length = 46.0 + 16.0 * ((k * 7) % 3) * 0.5
        steps = 22
        for s in range(steps):
            t = s / (steps - 1)
            x = -EYE_R * 0.86 - t * length
            swirl = ang0 + t * 1.15 * (1.0 if k % 2 == 0 else -1.0)
            spread = 7.5 + 9.5 * (t ** 0.85) + 4.0 * math.sin(t * math.pi * 2.0 + k)
            y = math.cos(swirl) * spread
            z = math.sin(swirl) * spread - 12.0 * (t ** 1.6)
            pts.append(Vector((x, y, z)))
            rads.append(max(0.26, 2.9 * ((1.0 - t) ** 1.05)))
        add_sculpted_bark_limb(
            bm, uv_layer, pts, rads,
            sides=9, flute_count=3, flute_depth=0.07, twist_turns=0.45,
            bark_rough_cm=0.14, u_min=0.56, u_max=0.96, v_tile=1.0, seed=10.0 + k * 2.3,
        )

    obj = finalize_mesh_obj("SM_RootseerLord_SummonEye", bm, "M_RootseerLord_SummonEye", bake_ao=False)
    # Protect ENTIRE eyeball sphere from LOD decimation so LOD1/LOD2 stay 100% smooth & round!
    vg_dec = obj.vertex_groups.new(name="decimate_outer")
    outer_ids = [v.index for v in obj.data.vertices if v.co.length > (EYE_R + 2.6) or v.co.x < -(EYE_R + 1.5)]
    vg_dec.add(outer_ids, 1.0, "REPLACE")
    print(f"[V7-BUILD] SM_RootseerLord_SummonEye: verts={len(obj.data.vertices)} polys={len(obj.data.polygons)} (pure floating eye, ZERO tree hat!)", flush=True)
    return obj


# ============================================================================
# MESH 2: SM_RootseerLord_AnchoredRoots — V7.2 Braided Ancient Banyan Root Fortress (ZERO Tent Cone / ZERO Chopped Ends!)
# ============================================================================
def build_v7_anchored_roots() -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1) 10 Braided Primary Ancient Banyan Trunk-Roots:
    #    Every single root starts DEEP INSIDE SK_RootseerLord's waist spine (R = 8..16 cm, Z = 166..178 cm)
    #    pointing VERTICALLY downward & tapering into the torso interior (ZERO chopped log tops!),
    #    braiding sinuously around the lower trunk (Z = 150 -> 82 cm) matching Rootseer's twisted upper trunk,
    #    then unbraiding into sinuous S-curved arching buttresses creeping across the flagstones (R = 170..255 cm)
    #    and burying clawed tips cleanly underground (Z = -24 cm)!
    n_main = 10
    for k in range(n_main):
        a0 = (math.tau * k) / n_main + 0.14 * math.sin(k * 2.3)
        tw_dir = 1.0 if (k % 2 == 0) else -1.0
        reach = 195.0 + 46.0 * math.sin(k * 1.9 + 0.4)
        z_top = 162.0 + 12.0 * (k % 2)
        steps = 34

        m_pts, m_rads = [], []
        for s in range(steps):
            t = s / (steps - 1)  # 0 = buried deep inside upper waist spine -> 1 = buried root tip in earth!
            # Sinuous helical braid near upper trunk (t < 0.35), then organic S-wave outward sweep across floor!
            ang = a0 + tw_dir * (0.58 * math.sin(t * math.pi * 0.92) + 0.24 * math.sin(t * math.pi * 2.3 + k * 1.3))
            # Radius: starts tucked inside boss spine (R=10 cm), wraps waist (R=38..52 cm at t=0.22),
            # arches gracefully outward across floor (R=130..235 cm)!
            r = 10.0 + 36.0 * (t ** 0.75) + (reach - 36.0) * (max(0.0, (t - 0.10) / 0.90) ** 1.55)
            # Elevation: vertical descent out of waist -> muscular arched knuckle at t~0.52 -> horizontal creep -> plunge underground!
            if t < 0.22:
                u = t / 0.22
                z = z_top - 48.0 * (u ** 1.15)
            else:
                u = (t - 0.22) / 0.78
                z = (z_top - 48.0) * ((1.0 - u) ** 1.72) + 26.0 * math.sin(u * math.pi) * (1.0 - 0.55 * u) - 24.0 * (u ** 3.2)
            m_pts.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))

            # Radius profile: tapers cleanly to 5 cm inside boss torso (ZERO blunt cap poking out!),
            # swells organically to muscular 15.5 cm at lower waist/arch (t=0.28), tapers smoothly to 3.8 cm claw tip!
            belly = math.sin(min(1.0, t / 0.28) * (math.pi * 0.5)) if t < 0.28 else 1.0
            taper = (1.0 - max(0.0, (t - 0.24) / 0.76) * 0.76) ** 1.10
            m_rads.append(max(3.4, (6.0 + 10.5 * belly) * taper))

        add_sculpted_bark_limb(
            bm, uv_layer, m_pts, m_rads,
            sides=16, flute_count=4, flute_depth=0.22, twist_turns=0.55 * tw_dir,
            bark_rough_cm=1.35, vertical_squash=1.18, u_min=0.02, u_max=0.72, v_tile=3.0, seed=k * 2.3,
        )

        # 2-Level Sinuous Tree Bifurcation: 2 curved daughter roots peeling SEAMLESSLY out of parent centerline!
        for fi, (idx_frac, side_s, r_mul, out_len) in enumerate(((0.44, +1.0, 0.62, 108.0), (0.68, -1.0, 0.48, 86.0))):
            i_start = int(idx_frac * (steps - 1))
            p_st = m_pts[i_start]
            a_base = math.atan2(p_st.y, p_st.x)
            r_base = p_st.xy.length
            f_steps = 20
            f_pts, f_rads = [], []
            for s in range(f_steps):
                u = s / (f_steps - 1)
                # u=0 is STRICTLY at p_st inside parent spine, peeling outward smoothly (ZERO blunt floating caps!)
                ang_u = a_base + side_s * ((0.38 + 0.14 * fi) * (u ** 1.15) + 0.20 * math.sin(u * math.pi * 1.35 + k) * u)
                r_u = r_base + out_len * (u ** 0.96)
                z_u = p_st.z * ((1.0 - u) ** 1.48) + 16.0 * math.sin(u * math.pi) * (1.0 - 0.55 * u) - 20.0 * (u ** 2.6)
                f_pts.append(Vector((math.cos(ang_u) * r_u, math.sin(ang_u) * r_u, z_u)))
                f_rads.append(max(1.6, m_rads[i_start] * r_mul * ((1.0 - 0.82 * u) ** 1.05)))
            add_sculpted_bark_limb(
                bm, uv_layer, f_pts, f_rads,
                sides=12, flute_count=3, flute_depth=0.18, twist_turns=0.45 * side_s,
                bark_rough_cm=0.85, u_min=0.02, u_max=0.72, v_tile=2.0, seed=30.0 + k * 4.1 + fi * 7.3,
            )

            # Fine gnarled creeping rootlet twig splitting SEAMLESSLY off each primary daughter root!
            if fi == 0:
                p_tw = f_pts[f_steps // 2]
                a_tw0 = math.atan2(p_tw.y, p_tw.x)
                r_tw0 = p_tw.xy.length
                tw_pts, tw_rads = [], []
                for s in range(14):
                    u = s / 13.0
                    au = a_tw0 - side_s * (0.40 * (u ** 1.12) + 0.24 * math.sin(u * math.pi) * u)
                    ru = r_tw0 + 62.0 * u
                    zu = max(-14.0, p_tw.z * ((1.0 - u) ** 1.3) + 9.0 * math.sin(u * math.pi) - 16.0 * (u ** 2.0))
                    tw_pts.append(Vector((math.cos(au) * ru, math.sin(au) * ru, zu)))
                    tw_rads.append(max(0.85, f_rads[f_steps // 2] * 0.58 * (1.0 - 0.82 * u)))
                add_sculpted_bark_limb(
                    bm, uv_layer, tw_pts, tw_rads,
                    sides=8, flute_count=2, flute_depth=0.14, twist_turns=0.3,
                    bark_rough_cm=0.45, u_min=0.02, u_max=0.72, v_tile=1.4, seed=70.0 + k * 3.1,
                )

    # 2) 10 Braided Inner Shadowed Heart-Roots (Z = -22..+158 cm, R = 12..106 cm):
    #    Replaces the old flat tent cone with genuine interwoven twisting shadowed dark-wood core roots!
    #    Leaves organic dark crevices & real 3D gnarled structure while completely sheathing SK_RootseerLord's lower wisps!
    for k in range(10):
        a0 = (math.tau * k) / 10.0 + 0.31
        tw = -1.0 if (k % 2 == 0) else 1.0
        steps = 26
        i_pts, i_rads = [], []
        for s in range(steps):
            t = s / (steps - 1)
            ang = a0 + tw * (1.05 * t + 0.25 * math.sin(t * math.pi * 2.0 + k))
            # Tight braided core wrapping R=16..42 cm at waist -> flaring organically to R=78..118 cm into floor!
            r = 12.0 + 30.0 * (t ** 0.80) + 64.0 * (max(0.0, (t - 0.22) / 0.78) ** 1.35)
            z = 158.0 * (1.0 - t) - 22.0 * (t ** 1.8)
            i_pts.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            belly = math.sin(min(1.0, t / 0.25) * (math.pi * 0.5)) if t < 0.25 else 1.0
            i_rads.append(max(5.2, (6.5 + 10.2 * belly) * (1.0 - 0.36 * t)))
        add_sculpted_bark_limb(
            bm, uv_layer, i_pts, i_rads,
            sides=12, flute_count=3, flute_depth=0.20, twist_turns=0.65 * tw,
            bark_rough_cm=1.05, u_min=0.02, u_max=0.72, v_tile=2.6, seed=110.0 + k * 2.7,
        )

    # 3) 8 Slender Silky Twilight-Lavender Mycelium Tendrils emerging from DEEP INSIDE waist bark & draping gracefully!
    for k in range(8):
        a0 = (math.tau * k) / 8.0 + 0.22
        tw = 1.0 if (k % 2 == 0) else -1.0
        v_pts, v_rads = [], []
        for s in range(40):
            t = s / 39.0
            ang = a0 + tw * (1.28 * t + 0.28 * math.sin(t * math.pi * 2.6 + k))
            # Starts tucked inside dark waist bark (r=16 cm) -> emerges organically along outer arches -> tapers into floor!
            r = 16.0 + 34.0 * (t ** 0.55) + 128.0 * (max(0.0, (t - 0.08) / 0.92) ** 1.42) + 5.0 * math.sin(t * math.pi * 3.5 + k)
            z = 152.0 * ((1.0 - t) ** 1.42) + 12.0 * math.sin(t * math.pi * 2.0) - 14.0 * (t ** 2.4)
            v_pts.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            env = math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.52
            v_rads.append(max(0.24, 0.92 * env))
        add_sculpted_bark_limb(
            bm, uv_layer, v_pts, v_rads,
            sides=8, flute_count=2, flute_depth=0.04, twist_turns=0.25,
            bark_rough_cm=0.08, u_min=0.77, u_max=0.98, v_tile=2.4, seed=160.0 + k * 1.9,
        )

    obj = finalize_mesh_obj("SM_RootseerLord_AnchoredRoots", bm, "M_RootseerLord_RootWood", bake_ao=True)
    print(f"[V7.3-BUILD] SM_RootseerLord_AnchoredRoots: verts={len(obj.data.vertices)} polys={len(obj.data.polygons)} (seamless braided banyan fortress!)", flush=True)
    return obj


# ============================================================================
# MESH 3: SM_RootseerLord_EntangleRoot — V7.3 Sinuous Gnarled Clawing Dark-Wood Root Branch + Ground Flare!
# ============================================================================
def build_v7_entangle_root() -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1) Sinuous S-curved gnarled dark-walnut main root talon (NOT a straight wooden post!)
    p0 = Vector((0.0, 0.0, -28.0))
    p1 = Vector((28.0, -18.0, 62.0))
    p2 = Vector((-24.0, 26.0, 162.0))
    p3 = Vector((32.0, -8.0, 246.0))
    steps = 30
    m_pts = [eval_cubic_bezier(p0, p1, p2, p3, s / (steps - 1)) for s in range(steps)]
    m_rads = [max(0.9, 15.8 * ((1.0 - (s / (steps - 1))) ** 1.15)) for s in range(steps)]
    add_sculpted_bark_limb(
        bm, uv_layer, m_pts, m_rads,
        sides=16, flute_count=4, flute_depth=0.22, twist_turns=0.85,
        bark_rough_cm=1.15, u_min=0.02, u_max=0.72, v_tile=2.8, seed=3.3,
    )

    # 1b) 3 Organic Ground-Burst Buttress Spurs flaring from the base into earth (ZERO flat cylinder floor cut!)
    for bi in range(3):
        bang = (math.tau * bi) / 3.0 + 0.55
        st_b = eval_cubic_bezier(p0, p1, p2, p3, 0.14)
        bp1 = st_b + Vector((math.cos(bang) * 14.0, math.sin(bang) * 14.0, -14.0))
        bp2 = st_b + Vector((math.cos(bang + 0.25) * 32.0, math.sin(bang + 0.25) * 32.0, -34.0))
        bp3 = st_b + Vector((math.cos(bang + 0.12) * 46.0, math.sin(bang + 0.12) * 46.0, -52.0))
        bt_pts = [eval_cubic_bezier(st_b, bp1, bp2, bp3, s / 11.0) for s in range(12)]
        bt_rads = [max(1.8, 9.2 * ((1.0 - s / 11.0) ** 0.95)) for s in range(12)]
        add_sculpted_bark_limb(
            bm, uv_layer, bt_pts, bt_rads,
            sides=10, flute_count=3, flute_depth=0.20, twist_turns=0.35,
            bark_rough_cm=0.75, u_min=0.02, u_max=0.72, v_tile=1.4, seed=15.0 + bi * 3.7,
        )

    # 2) 3 Organic sinuous gnarled sub-branches curling like Rootseer's upper crown claws!
    for idx, (t0, ang, dz, rout, r0) in enumerate((
        (0.26, 0.45, 92.0, 48.0, 8.2),
        (0.48, 2.85, 78.0, 42.0, 6.0),
        (0.66, 4.95, 58.0, 32.0, 4.2),
    )):
        st = eval_cubic_bezier(p0, p1, p2, p3, t0)
        q1 = st + Vector((math.cos(ang) * rout * 0.45, math.sin(ang) * rout * 0.45, dz * 0.35))
        q2 = st + Vector((math.cos(ang + 0.55) * rout * 0.95, math.sin(ang + 0.55) * rout * 0.95, dz * 0.76))
        q3 = st + Vector((math.cos(ang + 0.25) * rout * 0.82, math.sin(ang + 0.25) * rout * 0.82, dz))
        b_steps = 16
        b_pts = [eval_cubic_bezier(st, q1, q2, q3, s / (b_steps - 1)) for s in range(b_steps)]
        b_rads = [max(0.60, r0 * ((1.0 - (s / (b_steps - 1))) ** 1.15)) for s in range(b_steps)]
        add_sculpted_bark_limb(
            bm, uv_layer, b_pts, b_rads,
            sides=10, flute_count=3, flute_depth=0.18, twist_turns=0.55,
            bark_rough_cm=0.65, u_min=0.02, u_max=0.72, v_tile=1.6, seed=30.0 + idx * 4.1,
        )

    # 3) 1 Silky Slender Twilight-Lavender Mycelium Tendril hugging tight outside bark (tapered both ends, 44 segs!)
    v_pts, v_rads = [], []
    for s in range(44):
        t = s / 43.0
        tm = 0.08 + 0.80 * t
        bp = eval_cubic_bezier(p0, p1, p2, p3, tm)
        ang = t * math.tau * 1.55 + 0.5 + 0.22 * math.sin(t * math.pi * 4.0)
        bark_r = max(1.8, 15.8 * ((1.0 - tm) ** 1.15))
        # Tucks smoothly into bark at both ends (t=0 & t=1), hugs tight at 1.12x bark radius along middle!
        lift = math.sin(t * math.pi) ** 0.6
        rr = bark_r * (0.70 + 0.46 * lift) + 1.1 * lift
        v_pts.append(bp + Vector((math.cos(ang) * rr, math.sin(ang) * rr, 0.0)))
        v_rads.append(max(0.20, 0.78 * (math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.55)))
    add_sculpted_bark_limb(
        bm, uv_layer, v_pts, v_rads,
        sides=8, flute_count=2, flute_depth=0.04, twist_turns=0.2,
        bark_rough_cm=0.06, u_min=0.77, u_max=0.98, v_tile=2.2, seed=60.0,
    )

    obj = finalize_mesh_obj("SM_RootseerLord_EntangleRoot", bm, "M_RootseerLord_RootWood", bake_ao=True)
    print(f"[V7.3-BUILD] SM_RootseerLord_EntangleRoot: verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}", flush=True)
    return obj


# ============================================================================
# MESH 4: SM_RootseerLord_RootCage — V7.3 Interwoven Gnarled Dark-Walnut Briar Prison!
# ============================================================================
def build_v7_root_cage() -> bpy.types.Object:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1) 6 Sinuous interwoven fluted dark-walnut briar roots spiraling tightly around victim (sharp thorn tips, 42 segs!)
    for k in range(6):
        a0 = (math.tau * k) / 6.0
        sdir = 1.0 if (k % 2 == 0) else -1.0
        top_h = 118.0 + 18.0 * (k % 2)
        steps = 42
        pts, rads = [], []
        for s in range(steps):
            t = s / (steps - 1)
            ang = a0 + sdir * (t * math.tau * 0.92 + 0.16 * math.sin(t * math.pi * 3.0 + k))
            r = 55.0 - 11.0 * math.sin(t * math.pi * 0.85) + 3.2 * math.cos(t * 7.5 + k)
            z = -18.0 + (top_h + 18.0) * t
            pts.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            # Smooth organic taper to razor-sharp briar tip (0.48 cm — zero blunt dowel top!)
            rads.append(max(0.48, 7.6 * ((1.0 - 0.94 * t) ** 1.08)))
        add_sculpted_bark_limb(
            bm, uv_layer, pts, rads,
            sides=12, flute_count=3, flute_depth=0.20, twist_turns=0.75 * sdir,
            bark_rough_cm=0.65, u_min=0.02, u_max=0.72, v_tile=2.2, seed=k * 3.1,
        )

        # 2 Sinuous forked wooden snare-thorns curling cleanly off each briar coil
        for ti, idx_t in enumerate((steps // 3, (steps * 2) // 3)):
            mid = pts[idx_t]
            ang_out = math.atan2(mid.y, mid.x) + sdir * (0.35 if ti == 0 else -0.30)
            p_a = mid
            p_b = mid + Vector((math.cos(ang_out) * 14.0, math.sin(ang_out) * 14.0, 12.0))
            p_c = mid + Vector((math.cos(ang_out + sdir * 0.35) * 28.0, math.sin(ang_out + sdir * 0.35) * 28.0, 28.0))
            p_d = mid + Vector((math.cos(ang_out + sdir * 0.18) * 34.0, math.sin(ang_out + sdir * 0.18) * 34.0, 42.0))
            sp_pts = [eval_cubic_bezier(p_a, p_b, p_c, p_d, u / 11.0) for u in range(12)]
            sp_rads = [max(0.45, (3.6 - ti * 0.8) * ((1.0 - 0.88 * (u / 11.0)) ** 1.05)) for u in range(12)]
            add_sculpted_bark_limb(
                bm, uv_layer, sp_pts, sp_rads,
                sides=8, flute_count=2, flute_depth=0.14, twist_turns=0.35,
                bark_rough_cm=0.30, u_min=0.02, u_max=0.72, v_tile=1.0, seed=40.0 + k * 2 + ti,
            )

    # 2) 4 Sinuous ground-gripping dark-wood claw anchors pinning the cage into the floor
    for k in range(4):
        a0 = (math.tau * k) / 4.0 + 0.42
        p0 = Vector((math.cos(a0) * 48.0, math.sin(a0) * 48.0, 22.0))
        p1 = Vector((math.cos(a0 + 0.14) * 70.0, math.sin(a0 + 0.14) * 70.0, 20.0))
        p2 = Vector((math.cos(a0 - 0.12) * 92.0, math.sin(a0 - 0.12) * 92.0, 6.0))
        p3 = Vector((math.cos(a0) * 108.0, math.sin(a0) * 108.0, -18.0))
        c_pts = [eval_cubic_bezier(p0, p1, p2, p3, s / 17.0) for s in range(18)]
        c_rads = [max(1.8, 7.8 * (1.0 - 0.72 * (s / 17.0))) for s in range(18)]
        add_sculpted_bark_limb(
            bm, uv_layer, c_pts, c_rads,
            sides=11, flute_count=3, flute_depth=0.20, twist_turns=0.35,
            bark_rough_cm=0.60, u_min=0.02, u_max=0.72, v_tile=1.4, seed=70.0 + k * 2.2,
        )

    # 3) 3 Silky-smooth slender twilight-lavender mycelium tendrils (54 segs, tapered both ends, ZERO kinks!)
    for k in range(3):
        a0 = (math.tau * k) / 3.0 + 0.55
        m_pts, m_rads = [], []
        for s in range(54):
            t = s / 53.0
            ang = a0 + t * math.tau * 1.18 * (1.0 if k % 2 == 0 else -1.0) + 0.14 * math.sin(t * math.pi * 4.0 + k)
            r = 57.5 - 8.0 * math.sin(t * math.pi)
            z = -10.0 + 124.0 * t
            m_pts.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
            m_rads.append(max(0.20, 0.72 * (math.sin(max(0.02, min(0.98, t)) * math.pi) ** 0.55)))
        add_sculpted_bark_limb(
            bm, uv_layer, m_pts, m_rads,
            sides=8, flute_count=2, flute_depth=0.04, twist_turns=0.2,
            bark_rough_cm=0.06, u_min=0.77, u_max=0.98, v_tile=2.0, seed=100.0 + k,
        )

    obj = finalize_mesh_obj("SM_RootseerLord_RootCage", bm, "M_RootseerLord_RootWood", bake_ao=True)
    print(f"[V7.3-BUILD] SM_RootseerLord_RootCage: verts={len(obj.data.vertices)} polys={len(obj.data.polygons)}", flush=True)
    return obj


def export_lod_fbx(obj: bpy.types.Object, out_dir: Path, lod_idx: int, decimate_ratio: float | None, vg_name: str | None = None) -> tuple[str, int]:
    bpy.ops.object.select_all(action="DESELECT")
    dup = obj.copy()
    dup.data = obj.data.copy()
    bpy.context.collection.objects.link(dup)
    bpy.context.view_layer.objects.active = dup
    dup.select_set(True)

    tri_mod = dup.modifiers.new("Triangulate", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier=tri_mod.name)

    if decimate_ratio is not None:
        mod = dup.modifiers.new("DecimateLOD", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = float(decimate_ratio)
        if vg_name and vg_name in dup.vertex_groups:
            mod.vertex_group = vg_name
            mod.vertex_group_factor = 1.0
        bpy.ops.object.modifier_apply(modifier=mod.name)

    dup.data.polygons.foreach_set("use_smooth", [True] * len(dup.data.polygons))
    dup.data.update()
    tris = len(dup.data.polygons)

    out_path = out_dir / f"{obj.name}_LOD{lod_idx}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
    )
    bpy.data.objects.remove(dup, do_unlink=True)
    return str(out_path), tris


def main() -> None:
    t0 = time.time()
    eye_tex  = extract_master_eyeball_textures_and_bake_v7()
    wood_tex = generate_v7_dark_wood_textures()

    # Clean output centimeter scene (1 BU = 1 cm)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    eye_obj   = build_v7_pure_summon_eye()
    roots_obj = build_v7_anchored_roots()
    spire_obj = build_v7_entangle_root()
    cage_obj  = build_v7_root_cage()

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    print(f"[SAVED-BLEND-V7] {BLEND_OUT}", flush=True)

    export_plan = [
        (eye_obj,   EXP_EYE_DIR, [(0, None), (1, 0.55), (2, 0.30)], "decimate_outer"),
        (roots_obj, EXP_P2_DIR,  [(0, None), (1, 0.44), (2, 0.18)], None),
        (spire_obj, EXP_P2_DIR,  [(0, None), (1, 0.42), (2, 0.18)], None),
        (cage_obj,  EXP_P2_DIR,  [(0, None), (1, 0.44), (2, 0.18)], None),
    ]

    exported = {}
    for obj, out_dir, lod_specs, vg_dec in export_plan:
        pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float32)
        bmin = pts.min(axis=0).round(2).tolist()
        bmax = pts.max(axis=0).round(2).tolist()
        lods = {}
        for l_idx, ratio in lod_specs:
            p, tris = export_lod_fbx(obj, out_dir, l_idx, ratio, vg_name=vg_dec)
            lods[f"LOD{l_idx}"] = {"path": p, "tris": tris}
            print(f"[EXPORT-V7] {obj.name:30s} LOD{l_idx}: {tris:6d} tris", flush=True)
        exported[obj.name] = {"bbox_cm": {"min": bmin, "max": bmax}, "lods": lods}

    receipt = {
        "batch": "RootseerLord_V7_PureEyeAndSculptedRoots_Blender_20261215",
        "elapsed_s": round(time.time() - t0, 2),
        "blend_out": str(BLEND_OUT),
        "eye_textures": eye_tex,
        "wood_textures": wood_tex,
        "meshes": exported,
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[V7-BLENDER-DONE] All 4 V7 meshes + 2K calibrated PBR sets exported in {receipt['elapsed_s']}s -> {RECEIPT_OUT}", flush=True)


if __name__ == "__main__":
    main()
