"""
Step 1: Complete Blender 5.1 Production Pipeline for LORD Monster 「魔眼菌丝树精 (RootseerLord)」:
  1. Imports user's quad-remeshed GLB from archived F: source, welds exact glTF UV-split vertices (zero decimation on LOD0!),
     scales 1.45x into native UE centimeters (277.6 cm tall, floating +42 cm off ground -> 320 cm towering Lord presence).
  2. Extracts 4K PBR textures (BC, ORM, DirectX -Y Normal) + bakes strict 3D-spatial 2K EmissiveMask (R=MagicEye, G=Mycelium).
  3. Builds 29-bone custom semantic skeleton (`SK_RootseerLord_Armature`):
       root -> body_hover -> trunk_mid -> {trunk_upper -> {brow_hood, 5x2 crown antlers}, eye_socket -> eye_ball, 6x2 hanging roots}
  4. Computes smooth geodesic/capsule-distance anatomical skinning + spherical eye-dome isolation + 6-pass Laplacian smoothing
     (max 4 influences, strictly normalized, zero unweighted verts, zero UV-seam cracks).
  5. Exports SK_RootseerLord_LOD0..LOD3.fbx (100% / 48% / 22% / 10%) in native UE cm scale.
  6. Authors & exports 7x 60fps non-linear animations (floating idle, gliding walk/chase drift, alert awaken, hit react, stun loop, death collapse).
  7. Renders a 7x4 (28-panel) OptiX/CPU Cycles Animation QA Sheet + saves editable Master `.blend` on F:.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

RAW_GLB      = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\RootseerLord\Raw\Meshy_AI_Rootseer_20261215_texture_remesh_quad.glb")
SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\RootseerLord")
TEX_DIR      = SRC_ROOT / "Textures"
MESH_EXP_DIR = SRC_ROOT / "Exports" / "Mesh"
ANIM_EXP_DIR = SRC_ROOT / "Exports" / "Animations"
MASTER_BLEND = SRC_ROOT / "RootseerLord_Master_CM.blend"
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\RootseerLord\V1_RigAndBaseMotion")
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\RootseerLord\V1_RigAndBaseMotion")

FPS = 60
SIZE_MULT = 1.40            # V2: +40% towering Lord scale (145 -> 203 cm/m => 388.6 cm body height!)
SCALE_CM = 145.0 * SIZE_MULT
HOVER_CLEARANCE_CM = 52.0   # Neutral Idle hover: lowest root tip floats 52 cm above ground Z=0!


def z_v2(z_v1: float) -> float:
    """Maps V1 (145.0 scale, 42 cm hover) Z thresholds cleanly into V2 (+40% scale, 52 cm hover)."""
    return HOVER_CLEARANCE_CM + (z_v1 - 42.0) * SIZE_MULT

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ease_in_quad(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) ** 3


def euler_q(rx_d: float, ry_d: float, rz_d: float) -> Quaternion:
    return Euler((math.radians(rx_d), math.radians(ry_d), math.radians(rz_d)), "XYZ").to_quaternion()


# ==============================================================================
# 1. TEXTURE EXTRACTION + 3D SPATIAL EMISSIVE MASK BAKING (PURE NUMPY + BPY!)
# ==============================================================================
def save_rgba_u8_via_bpy(path: Path, rgba_u8_bottom_up: np.ndarray, colorspace: str = "sRGB") -> None:
    """Saves an (H, W, 4) uint8 bottom-up array cleanly to PNG via bpy.data.images (zero PIL needed in Blender!)."""
    h, w, _ = rgba_u8_bottom_up.shape
    im = bpy.data.images.new(name="_tmp_save_" + path.stem, width=w, height=h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = colorspace
    arr_f = (rgba_u8_bottom_up.astype(np.float32) * (1.0 / 255.0)).ravel()
    im.pixels.foreach_set(arr_f)
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def rasterize_uv_triangles_mask(tri_uvs: np.ndarray, tri_vals: np.ndarray, sz: int) -> np.ndarray:
    """Fast vectorized scanline/bbox barycentric triangle rasterizer in pure NumPy -> (sz, sz) float32 bottom-up."""
    mask = np.zeros((sz, sz), dtype=np.float32)
    if len(tri_uvs) == 0:
        return mask
    uv = (tri_uvs % 1.0) * (sz - 1)
    for idx in range(len(uv)):
        val = float(tri_vals[idx])
        if val <= 0.01:
            continue
        p0, p1, p2 = uv[idx, 0], uv[idx, 1], uv[idx, 2]
        x0 = max(0, int(math.floor(min(p0[0], p1[0], p2[0]))) - 1)
        x1 = min(sz - 1, int(math.ceil(max(p0[0], p1[0], p2[0]))) + 1)
        y0 = max(0, int(math.floor(min(p0[1], p1[1], p2[1]))) - 1)
        y1 = min(sz - 1, int(math.ceil(max(p0[1], p1[1], p2[1]))) + 1)
        if x1 < x0 or y1 < y0:
            continue
        # Guard UV seam wrap triangles (> 0.45 width in UV space)
        if (x1 - x0) > sz * 0.45 or (y1 - y0) > sz * 0.45:
            continue
        xs = np.arange(x0, x1 + 1, dtype=np.float32)[None, :]
        ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
        v0x, v0y = p2[0] - p0[0], p2[1] - p0[1]
        v1x, v1y = p1[0] - p0[0], p1[1] - p0[1]
        denom = v0x * v1y - v1x * v0y
        if abs(denom) < 1e-6:
            mask[y0:y1 + 1, x0:x1 + 1] = np.maximum(mask[y0:y1 + 1, x0:x1 + 1], val)
            continue
        inv_d = 1.0 / denom
        px = xs - p0[0]
        py = ys - p0[1]
        u = (px * v1y - v1x * py) * inv_d
        v = (v0x * py - px * v0y) * inv_d
        inside = (u >= -0.05) & (v >= -0.05) & ((u + v) <= 1.05)
        sub = mask[y0:y1 + 1, x0:x1 + 1]
        sub[inside] = np.maximum(sub[inside], val)
    return mask


def dilate_max_np(img: np.ndarray, radius: int = 2) -> np.ndarray:
    out = img.copy()
    for _ in range(radius):
        p = np.pad(out, 1, mode="edge")
        out = np.maximum.reduce([
            p[1:-1, 1:-1], p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:],
            p[:-2, :-2], p[:-2, 2:], p[2:, :-2], p[2:, 2:],
        ])
    return out


def extract_pbr_and_bake_emissive_mask(mesh_obj: bpy.types.Object, eye_center_cm: Vector) -> dict:
    """Extracts 4K BC/ORM/DX-Normal from GLB images and rasterizes a 2K 3D-spatial EmissiveMask
    (R = Magic Eye crimson/iris glow strictly inside 3D eye dome; G = pale-lavender mycelium glow)."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    img_bc = bpy.data.images["texture_0"]
    img_mr = bpy.data.images["texture_0_metallic_roughness"]
    img_nm = bpy.data.images["normal"]

    def img_to_f32(bimg) -> np.ndarray:
        w, h = bimg.size
        arr = np.empty(w * h * 4, dtype=np.float32)
        bimg.pixels.foreach_get(arr)
        return arr.reshape((h, w, 4))  # Bottom-up!

    bc_f = img_to_f32(img_bc)
    mr_f = img_to_f32(img_mr)
    nm_f = img_to_f32(img_nm)

    # Save 4K BaseColor (sRGB)
    p_bc = TEX_DIR / "T_RootseerLord_BC.png"
    bc_u8 = np.clip(np.round(bc_f * 255.0), 0, 255).astype(np.uint8)
    bc_u8[:, :, 3] = 255
    save_rgba_u8_via_bpy(p_bc, bc_u8, "sRGB")

    # Save 4K ORM (R = micro-cavity AO, G = glTF Roughness, B = glTF Metallic)
    h_tex, w_tex = mr_f.shape[:2]
    orm_u8 = np.full((h_tex, w_tex, 4), 255, dtype=np.uint8)
    bc_luma = 0.299 * bc_f[:, :, 0] + 0.587 * bc_f[:, :, 1] + 0.114 * bc_f[:, :, 2]
    orm_u8[:, :, 0] = np.clip(np.round((0.55 + 0.45 * np.clip(bc_luma * 1.45, 0.0, 1.0)) * 255.0), 0, 255).astype(np.uint8)
    orm_u8[:, :, 1] = np.clip(np.round(mr_f[:, :, 1] * 255.0), 32, 248).astype(np.uint8)
    orm_u8[:, :, 2] = np.clip(np.round(mr_f[:, :, 2] * 255.0), 0, 255).astype(np.uint8)
    p_orm = TEX_DIR / "T_RootseerLord_ORM.png"
    save_rgba_u8_via_bpy(p_orm, orm_u8, "Non-Color")

    # Save 4K Normal (Flip Green channel from glTF OpenGL +Y -> UE5 DirectX -Y!)
    nm_u8 = np.clip(np.round(nm_f * 255.0), 0, 255).astype(np.uint8)
    nm_u8[:, :, 1] = 255 - nm_u8[:, :, 1]
    nm_u8[:, :, 3] = 255
    p_nm = TEX_DIR / "T_RootseerLord_N.png"
    save_rgba_u8_via_bpy(p_nm, nm_u8, "Non-Color")

    # Rasterize strict 3D-spatial EmissiveMask at 2048x2048!
    em_sz = 2048
    me = mesh_obj.data
    me.calc_loop_triangles()
    uv_layer = me.uv_layers.active.data
    verts_co = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
    ec = np.array([eye_center_cm.x, eye_center_cm.y, eye_center_cm.z], dtype=np.float32)

    eye_tris_uv, eye_tris_val = [], []
    myc_tris_uv, myc_tris_val = [], []
    for lt in me.loop_triangles:
        vi0, vi1, vi2 = lt.vertices
        p_tri = (verts_co[vi0] + verts_co[vi1] + verts_co[vi2]) / 3.0
        d_eye = float(np.linalg.norm(p_tri - ec))
        is_eye = (
            d_eye < 23.0 * SIZE_MULT
            and p_tri[1] < ec[1] - 1.5 * SIZE_MULT
            and abs(p_tri[0] - ec[0]) < 21.5 * SIZE_MULT
            and abs(p_tri[2] - ec[2]) < 21.5 * SIZE_MULT
        )
        is_myc = (not is_eye) and (p_tri[2] < z_v2(225.0))
        if not (is_eye or is_myc):
            continue
        uv3 = [uv_layer[li].uv[:] for li in lt.loops]
        if is_eye:
            wv = clamp(1.0 - max(0.0, d_eye - 15.0 * SIZE_MULT) / (8.0 * SIZE_MULT), 0.0, 1.0)
            if wv > 0.02:
                eye_tris_uv.append(uv3); eye_tris_val.append(wv)
        elif is_myc:
            myc_tris_uv.append(uv3); myc_tris_val.append(1.0)

    eye_3d = dilate_max_np(
        rasterize_uv_triangles_mask(np.array(eye_tris_uv, dtype=np.float32), np.array(eye_tris_val, dtype=np.float32), em_sz),
        radius=2,
    )
    myc_3d = dilate_max_np(
        rasterize_uv_triangles_mask(np.array(myc_tris_uv, dtype=np.float32), np.array(myc_tris_val, dtype=np.float32), em_sz),
        radius=2,
    )

    # Downsample 4K BC -> 2K via 2x2 box average (exact alignment with bottom-up UV raster!)
    bc_2k = bc_f.reshape(em_sz, 2, em_sz, 2, 4).mean(axis=(1, 3))[:, :, :3]
    r_c, g_c, b_c = bc_2k[:, :, 0], bc_2k[:, :, 1], bc_2k[:, :, 2]
    luma = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c

    red_chroma = np.clip((r_c - g_c) * 3.8, 0.0, 1.0)
    sclera_rim = np.clip((luma - 0.32) * 2.2, 0.0, 1.0) * np.clip((r_c - b_c + 0.12) * 3.0, 0.0, 1.0)
    pupil_keep_dark = np.clip((luma - 0.08) / 0.14, 0.0, 1.0)
    eye_final = eye_3d * pupil_keep_dark * np.clip(red_chroma * 1.15 + sclera_rim * 0.42, 0.0, 1.0)

    cool_pale = np.clip((luma - 0.34) / 0.24, 0.0, 1.0) * np.clip((b_c - r_c * 0.88 + 0.03) / 0.14, 0.0, 1.0)
    myc_final = myc_3d * cool_pale

    em_u8 = np.zeros((em_sz, em_sz, 4), dtype=np.uint8)
    em_u8[:, :, 0] = np.clip(np.round(eye_final * 255.0), 0, 255).astype(np.uint8)
    em_u8[:, :, 1] = np.clip(np.round(myc_final * 255.0), 0, 255).astype(np.uint8)
    em_u8[:, :, 3] = 255
    p_em = TEX_DIR / "T_RootseerLord_EmissiveMask.png"
    save_rgba_u8_via_bpy(p_em, em_u8, "Non-Color")

    return {
        "bc": str(p_bc),
        "orm": str(p_orm),
        "normal_dx": str(p_nm),
        "emissive_mask": str(p_em),
        "eye_nonzero_pct": round(float(np.mean(eye_final > 0.05) * 100.0), 3),
        "mycelium_nonzero_pct": round(float(np.mean(myc_final > 0.05) * 100.0), 3),
    }


# ==============================================================================
# 2. BUILD 29-BONE SEMANTIC SKELETON & SMOOTH ANATOMICAL SKINNING (NATIVE CM!)
# ==============================================================================
def point_to_segment_dist_np(pts: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized Euclidean distance and normalized projection t in [0,1] from (N,3) pts to segment a->b."""
    ab = b - a
    ab_len2 = float(np.dot(ab, ab))
    if ab_len2 < 1e-8:
        d = np.linalg.norm(pts - a, axis=1)
        return d, np.zeros(len(pts), dtype=np.float32)
    t = np.clip(np.sum((pts - a) * ab, axis=1) / ab_len2, 0.0, 1.0)
    proj = a + t[:, None] * ab[None, :]
    d = np.linalg.norm(pts - proj, axis=1)
    return d, t


def build_rootseer_mesh_and_rig() -> tuple[bpy.types.Object, bpy.types.Object, Vector, dict]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    # IMPORTANT: Keep scale_length = 1.0 during glTF import so raw GLB stays in meters (1.914m),
    # then switch to UE cm (scale_length = 0.01) AFTER import and apply exact SCALE_CM = 145.0!
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS

    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    scene.unit_settings.scale_length = 0.01
    raw_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    raw_obj.name = "SK_RootseerLord"
    raw_obj.data.name = "SK_RootseerLord_Mesh"

    # Bake object transform directly into vertices, weld exact glTF UV-split vertices (preserving 100% loop UVs!),
    # then scale 1.45x into UE cm and center horizontally with lowest root tip floating at Z = +42.0 cm!
    bm = bmesh.new()
    bm.from_mesh(raw_obj.data)
    mw = raw_obj.matrix_world.copy()
    for v in bm.verts:
        v.co = mw @ v.co
    raw_obj.matrix_world = Matrix.Identity(4)

    v_raw_count = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    v_welded_count = len(bm.verts)

    # Measure raw bbox to compute exact cm lift
    pts_raw = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    min_raw = pts_raw.min(axis=0)
    max_raw = pts_raw.max(axis=0)
    cx_raw = 0.5 * (min_raw[0] + max_raw[0])
    cy_raw = 0.5 * (min_raw[1] + max_raw[1])
    z_lift_cm = HOVER_CLEARANCE_CM - min_raw[2] * SCALE_CM

    for v in bm.verts:
        v.co.x = (v.co.x - cx_raw) * SCALE_CM
        v.co.y = (v.co.y - cy_raw) * SCALE_CM
        v.co.z = v.co.z * SCALE_CM + z_lift_cm

    bm.normal_update()
    bm.to_mesh(raw_obj.data)
    bm.free()
    raw_obj.data.update()

    # Rename single material slot cleanly for UE5 binding
    if len(raw_obj.data.materials) > 0:
        raw_obj.data.materials[0].name = "M_RootseerLord_PBR"

    # Measure exact eye center in cm coordinates directly from BC texture + vertex geometry
    pts_cm = np.array([v.co[:] for v in raw_obj.data.vertices], dtype=np.float32)
    min_cm = pts_cm.min(axis=0)
    max_cm = pts_cm.max(axis=0)

    img_bc = bpy.data.images["texture_0"]
    bw, bh = img_bc.size
    bc_px = np.empty(bw * bh * 4, dtype=np.float32)
    img_bc.pixels.foreach_get(bc_px)
    bc_px = bc_px.reshape((bh, bw, 4))

    # Find exact crimson/sclera eyeball dome vertices
    uv_lay = raw_obj.data.uv_layers.active.data
    v_uv = np.zeros((len(raw_obj.data.vertices), 2), dtype=np.float32)
    for poly in raw_obj.data.polygons:
        for li in poly.loop_indices:
            vi = raw_obj.data.loops[li].vertex_index
            v_uv[vi] = uv_lay[li].uv[:]

    iu = np.clip((v_uv[:, 0] % 1.0 * (bw - 1)).astype(np.int32), 0, bw - 1)
    iv = np.clip((v_uv[:, 1] % 1.0 * (bh - 1)).astype(np.int32), 0, bh - 1)
    vc_rgb = bc_px[iv, iu, :3]

    # Tight front central eye region in cm (scaled cleanly by SIZE_MULT & z_v2)
    eye_cand = (
        (pts_cm[:, 1] < -18.0 * SIZE_MULT)
        & (np.abs(pts_cm[:, 0]) < 24.0 * SIZE_MULT)
        & (pts_cm[:, 2] > z_v2(152.0))
        & (pts_cm[:, 2] < z_v2(212.0))
        & (
            ((vc_rgb[:, 0] > 0.35) & ((vc_rgb[:, 0] - vc_rgb[:, 1]) > 0.08))
            | ((vc_rgb[:, 0] > 0.55) & (vc_rgb[:, 1] > 0.45))
        )
    )
    eye_pts = pts_cm[eye_cand]
    if len(eye_pts) > 30:
        eye_apex_y = float(np.percentile(eye_pts[:, 1], 5))
        eye_cx = float(np.median(eye_pts[:, 0]))
        eye_cz = float(np.median(eye_pts[:, 2]))
        # Place eyeball rotational pivot ~14.5*S cm behind front cornea apex so rotation sweeps cornea cleanly in socket!
        eye_center_cm = Vector((eye_cx, eye_apex_y + 14.5 * SIZE_MULT, eye_cz))
    else:
        eye_center_cm = Vector((0.8 * SIZE_MULT, -22.5 * SIZE_MULT, z_v2(182.5)))
    print(f"[Rootseer] Welded {v_raw_count}->{v_welded_count} verts, cm bbox=({min_cm.round(1).tolist()}..{max_cm.round(1).tolist()}), eye_pivot={eye_center_cm[:]}", flush=True)

    # Extract 4K PBR textures & bake 3D-spatial 2K EmissiveMask
    tex_report = extract_pbr_and_bake_emissive_mask(raw_obj, eye_center_cm)
    print(f"[Rootseer] Textures extracted: {json.dumps(tex_report)}", flush=True)

    # Helper to convert raw GLB meters -> world UE cm
    def r2c(rx: float, ry: float, rz: float) -> Vector:
        return Vector(((rx - cx_raw) * SCALE_CM, (ry - cy_raw) * SCALE_CM, rz * SCALE_CM + z_lift_cm))

    # Define exact 29-bone custom semantic skeleton in cm (Blender -Y forward, +X Left, -X Right, +Z Up)!
    # Format: (name, parent, head_cm, tail_cm)
    ey_c = eye_center_cm
    bone_defs = [
        # Ground root & master floating levitation controller
        ("root",              None,          Vector((0.0, 0.0, 0.0)),           Vector((0.0, 0.0, 28.0 * SIZE_MULT))),
        ("body_hover",        "root",        Vector((0.0, 0.0, ey_c.z)),        Vector((0.0, 0.0, ey_c.z + 28.0 * SIZE_MULT))),

        # Central gnarled bark trunk & brow hood
        ("trunk_mid",         "body_hover",  r2c(0.00,  0.01, -0.14),           r2c(0.00,  0.00, +0.20)),
        ("trunk_upper",       "trunk_mid",   r2c(0.00,  0.00, +0.20),           r2c(0.00,  0.02, +0.48)),
        ("brow_hood",         "trunk_upper", r2c(0.00, -0.06, +0.22),           r2c(0.00, -0.22, +0.16)),

        # Central Magic Eye assembly (Weakpoint socket + rotating living eyeball)
        ("eye_socket",        "trunk_mid",   Vector((ey_c.x, ey_c.y + 4.0 * SIZE_MULT, ey_c.z)), Vector((ey_c.x, ey_c.y - 8.0 * SIZE_MULT, ey_c.z))),
        ("eye_ball",          "eye_socket",  ey_c.copy(),                                         Vector((ey_c.x, ey_c.y - 18.0 * SIZE_MULT, ey_c.z))),

        # 5 Crown Antler Branch Chains (2 bones each = 10 bones; +X = Left, -X = Right)
        ("branch_l_outer_01", "trunk_upper", r2c(+0.22, +0.05, +0.30),          r2c(+0.42, +0.04, +0.52)),
        ("branch_l_outer_02", "branch_l_outer_01", r2c(+0.42, +0.04, +0.52),    r2c(+0.62, -0.06, +0.80)),

        ("branch_l_upper_01", "trunk_upper", r2c(+0.13, -0.01, +0.30),          r2c(+0.20, -0.04, +0.60)),
        ("branch_l_upper_02", "branch_l_upper_01", r2c(+0.20, -0.04, +0.60),    r2c(+0.24, -0.10, +0.92)),

        ("branch_center_01",  "trunk_upper", r2c(0.00,  +0.01, +0.30),          r2c(0.00,  +0.04, +0.62)),
        ("branch_center_02",  "branch_center_01",  r2c(0.00,  +0.04, +0.62),    r2c(+0.01, +0.08, +0.94)),

        ("branch_r_upper_01", "trunk_upper", r2c(-0.14,  0.00, +0.30),          r2c(-0.20, +0.03, +0.60)),
        ("branch_r_upper_02", "branch_r_upper_01", r2c(-0.20, +0.03, +0.60),    r2c(-0.24, +0.09, +0.92)),

        ("branch_r_outer_01", "trunk_upper", r2c(-0.22, +0.05, +0.30),          r2c(-0.42, +0.04, +0.52)),
        ("branch_r_outer_02", "branch_r_outer_01", r2c(-0.42, +0.04, +0.52),    r2c(-0.62, -0.08, +0.80)),

        # 6 Hanging Floating Root & Mycelium Curtains (2 bones each = 12 bones)
        ("root_front_l_01",   "trunk_mid",   r2c(+0.09, -0.13, -0.22),          r2c(+0.07, -0.10, -0.55)),
        ("root_front_l_02",   "root_front_l_01",   r2c(+0.07, -0.10, -0.55),    r2c(+0.03, -0.08, -0.94)),

        ("root_side_l_01",    "trunk_mid",   r2c(+0.16, -0.01, -0.22),          r2c(+0.16,  0.00, -0.52)),
        ("root_side_l_02",    "root_side_l_01",    r2c(+0.16,  0.00, -0.52),    r2c(+0.14, -0.01, -0.82)),

        ("root_back_l_01",    "trunk_mid",   r2c(+0.07, +0.12, -0.22),          r2c(+0.06, +0.11, -0.52)),
        ("root_back_l_02",    "root_back_l_01",    r2c(+0.06, +0.11, -0.52),    r2c(+0.03, +0.08, -0.82)),

        ("root_front_r_01",   "trunk_mid",   r2c(-0.09, -0.13, -0.22),          r2c(-0.07, -0.10, -0.55)),
        ("root_front_r_02",   "root_front_r_01",   r2c(-0.07, -0.10, -0.55),    r2c(-0.04, -0.09, -0.94)),

        ("root_side_r_01",    "trunk_mid",   r2c(-0.16, -0.01, -0.22),          r2c(-0.16,  0.00, -0.52)),
        ("root_side_r_02",    "root_side_r_01",    r2c(-0.16,  0.00, -0.52),    r2c(-0.13, +0.02, -0.84)),

        ("root_back_r_01",    "trunk_mid",   r2c(-0.07, +0.12, -0.22),          r2c(-0.06, +0.10, -0.52)),
        ("root_back_r_02",    "root_back_r_01",    r2c(-0.06, +0.10, -0.52),    r2c(-0.05, +0.08, -0.82)),
    ]
    assert len(bone_defs) == 29

    arm_data = bpy.data.armatures.new("SK_RootseerLord_Armature")
    arm_obj = bpy.data.objects.new("SK_RootseerLord_Armature", arm_data)
    scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb_map = {}
    for bname, pname, h_v, t_v in bone_defs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = h_v
        eb.tail = t_v
        eb.roll = 0.0
        if pname is not None:
            eb.parent = eb_map[pname]
            eb.use_connect = False
        eb_map[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")

    # Parent mesh to armature + Armature modifier
    raw_obj.parent = arm_obj
    mod_arm = raw_obj.modifiers.new("Armature", "ARMATURE")
    mod_arm.object = arm_obj

    # ------------------------------------------------------------------
    # ANATOMICAL WEIGHT COMPUTATION (Vectorized NumPy -> 6-Pass Laplacian Smoothing!)
    # ------------------------------------------------------------------
    deform_bones = [b[0] for b in bone_defs if b[0] not in ("root", "body_hover")]
    b_idx = {bn: i for i, bn in enumerate(deform_bones)}
    seg_a = {b[0]: np.array(b[2][:], dtype=np.float32) for b in bone_defs}
    seg_b = {b[0]: np.array(b[3][:], dtype=np.float32) for b in bone_defs}

    N = len(pts_cm)
    M = len(deform_bones)
    W = np.zeros((N, M), dtype=np.float32)

    X = pts_cm[:, 0]
    Y = pts_cm[:, 1]
    Z = pts_cm[:, 2]

    crown_bones = [
        "branch_l_outer_01", "branch_l_outer_02",
        "branch_l_upper_01", "branch_l_upper_02",
        "branch_center_01",  "branch_center_02",
        "branch_r_upper_01", "branch_r_upper_02",
        "branch_r_outer_01", "branch_r_outer_02",
    ]
    root_bones = [
        "root_front_l_01", "root_front_l_02",
        "root_side_l_01",  "root_side_l_02",
        "root_back_l_01",  "root_back_l_02",
        "root_front_r_01", "root_front_r_02",
        "root_side_r_01",  "root_side_r_02",
        "root_back_r_01",  "root_back_r_02",
    ]

    # Smooth vertical zone masks
    def sstep_np(arr):
        a = np.clip(arr, 0.0, 1.0)
        return a * a * (3.0 - 2.0 * a)

    z_crown_w = sstep_np((Z - z_v2(216.0)) / (34.0 * SIZE_MULT))      # Crown antlers engage cleanly
    z_root_w  = sstep_np((z_v2(162.0) - Z) / (34.0 * SIZE_MULT))      # Hanging roots engage cleanly
    z_upper_w = sstep_np((Z - z_v2(196.0)) / (30.0 * SIZE_MULT))      # Mid->upper trunk blend

    # 1) Core trunk spine (trunk_mid + trunk_upper)
    W[:, b_idx["trunk_mid"]]   = (1.0 - z_upper_w) * (1.0 - 0.96 * z_root_w) + 0.04 * (1.0 - z_root_w)
    W[:, b_idx["trunk_upper"]] = z_upper_w * (1.0 - 0.94 * z_crown_w)

    # 2) Brow hood arch right above giant Magic Eye
    d_brow, _ = point_to_segment_dist_np(pts_cm, seg_a["brow_hood"], seg_b["brow_hood"])
    brow_w = (
        np.exp(-((d_brow / (16.0 * SIZE_MULT)) ** 2))
        * sstep_np((-Y - 12.0 * SIZE_MULT) / (14.0 * SIZE_MULT))
        * sstep_np((Z - z_v2(196.0)) / (10.0 * SIZE_MULT))
        * (1.0 - sstep_np((Z - z_v2(228.0)) / (14.0 * SIZE_MULT)))
    )
    W[:, b_idx["brow_hood"]] = brow_w * 1.15

    # 3) Crown antlers (5 chains x 2 segments) via crisp inverse-power distance kernel
    crown_accum = np.zeros((N, len(crown_bones)), dtype=np.float32)
    for ci, bn in enumerate(crown_bones):
        d, _ = point_to_segment_dist_np(pts_cm, seg_a[bn], seg_b[bn])
        crown_accum[:, ci] = 1.0 / ((d + 7.5 * SIZE_MULT) ** 3.8)
    crown_sum = np.maximum(1e-12, crown_accum.sum(axis=1, keepdims=True))
    crown_norm = crown_accum / crown_sum
    for ci, bn in enumerate(crown_bones):
        W[:, b_idx[bn]] = crown_norm[:, ci] * z_crown_w * 2.2

    # 4) Hanging root & mycelium tendrils (6 chains x 2 segments) via inverse-power distance kernel
    root_accum = np.zeros((N, len(root_bones)), dtype=np.float32)
    for ri, bn in enumerate(root_bones):
        d, _ = point_to_segment_dist_np(pts_cm, seg_a[bn], seg_b[bn])
        root_accum[:, ri] = 1.0 / ((d + 6.0 * SIZE_MULT) ** 3.6)
    root_sum = np.maximum(1e-12, root_accum.sum(axis=1, keepdims=True))
    root_norm = root_accum / root_sum
    for ri, bn in enumerate(root_bones):
        W[:, b_idx[bn]] = root_norm[:, ri] * z_root_w * 2.2

    # Normalize base wood weights first
    W = W / np.maximum(1e-12, W.sum(axis=1, keepdims=True))

    # 5) Isolate Giant Central Magic Eye dome (`eye_ball` + `eye_socket` soft rim)
    ec_np = np.array([ey_c.x, ey_c.y, ey_c.z], dtype=np.float32)
    d_eye_c = np.linalg.norm(pts_cm - ec_np[None, :], axis=1)
    front_mask = sstep_np(((ey_c.y - 2.0 * SIZE_MULT) - Y) / (6.0 * SIZE_MULT))
    # Rigid-clean eyeball cornea dome -> smooth feathering into socket rim
    eye_ball_w = (1.0 - sstep_np((d_eye_c - 14.2 * SIZE_MULT) / (5.5 * SIZE_MULT))) * front_mask
    eye_sock_w = (1.0 - sstep_np((d_eye_c - 18.0 * SIZE_MULT) / (7.0 * SIZE_MULT))) * front_mask * (1.0 - eye_ball_w)

    eye_total = np.clip(eye_ball_w + eye_sock_w, 0.0, 1.0)
    W *= (1.0 - eye_total)[:, None]
    W[:, b_idx["eye_ball"]] += eye_ball_w
    W[:, b_idx["eye_socket"]] += eye_sock_w

    # 6) 6-Pass Graph Laplacian Weight Smoothing across welded mesh edges (protects crisp eyeball core!)
    adj = [[] for _ in range(N)]
    for e in raw_obj.data.edges:
        a_i, b_i = e.vertices[0], e.vertices[1]
        adj[a_i].append(b_i)
        adj[b_i].append(a_i)
    eye_lock = eye_ball_w > 0.72
    for _ in range(6):
        W_next = W.copy()
        for vi in range(N):
            if eye_lock[vi] or not adj[vi]:
                continue
            nbrs = adj[vi]
            W_next[vi] = 0.56 * W[vi] + 0.44 * W[nbrs].mean(axis=0)
        W = W_next

    # Prune strictly to top-4 influences per vertex & normalize to sum == 1.0
    vg_list = [raw_obj.vertex_groups.new(name=bn) for bn in deform_bones]
    unweighted = 0
    for vi in range(N):
        row = W[vi]
        top4 = np.argpartition(row, -4)[-4:]
        vals = row[top4]
        mask = vals > 1e-4
        top4 = top4[mask]
        vals = vals[mask]
        s = float(vals.sum())
        if s < 1e-6:
            vg_list[b_idx["trunk_mid"]].add([vi], 1.0, "REPLACE")
            unweighted += 1
        else:
            vals = vals / s
            for bi_k, wv in zip(top4, vals):
                vg_list[int(bi_k)].add([vi], float(wv), "REPLACE")

    # Wire clean PBR preview material with EmissiveMask inside Blender for accurate Cycles QA renders!
    mat = raw_obj.data.materials[0]
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    n_bc = nt.nodes.new("ShaderNodeTexImage"); n_bc.image = bpy.data.images.load(tex_report["bc"])
    n_orm = nt.nodes.new("ShaderNodeTexImage"); n_orm.image = bpy.data.images.load(tex_report["orm"]); n_orm.image.colorspace_settings.name = "Non-Color"
    n_nm = nt.nodes.new("ShaderNodeTexImage"); n_nm.image = bpy.data.images.load(tex_report["normal_dx"]); n_nm.image.colorspace_settings.name = "Non-Color"
    n_em = nt.nodes.new("ShaderNodeTexImage"); n_em.image = bpy.data.images.load(tex_report["emissive_mask"]); n_em.image.colorspace_settings.name = "Non-Color"

    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_orm.outputs["Color"], sep_orm.inputs["Color"])
    nt.links.new(n_bc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(sep_orm.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])

    # Flip DX normal G back to GL just for Blender Cycles QA preview (UE5 uses DX file directly!)
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nmap  = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n_nm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
    nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    # Eye crimson glow + pale violet mycelium bioluminescence for QA preview
    sep_e = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_em.outputs["Color"], sep_e.inputs["Color"])
    mul_eye = nt.nodes.new("ShaderNodeVectorMath"); mul_eye.operation = "SCALE"
    mul_eye.inputs[0].default_value = (1.6, 0.14, 0.22)
    nt.links.new(sep_e.outputs["Red"], mul_eye.inputs["Scale"])
    mul_myc = nt.nodes.new("ShaderNodeVectorMath"); mul_myc.operation = "SCALE"
    mul_myc.inputs[0].default_value = (0.45, 0.28, 0.85)
    nt.links.new(sep_e.outputs["Green"], mul_myc.inputs["Scale"])
    add_em = nt.nodes.new("ShaderNodeVectorMath"); add_em.operation = "ADD"
    nt.links.new(mul_eye.outputs["Vector"], add_em.inputs[0])
    nt.links.new(mul_myc.outputs["Vector"], add_em.inputs[1])
    nt.links.new(add_em.outputs["Vector"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.65

    rig_meta = {
        "verts_raw": v_raw_count,
        "verts_welded": v_welded_count,
        "bones": len(bone_defs),
        "unweighted_fallback": unweighted,
        "bbox_min_cm": [round(float(x), 2) for x in min_cm],
        "bbox_max_cm": [round(float(x), 2) for x in max_cm],
        "height_cm": round(float(max_cm[2] - min_cm[2]), 2),
        "hover_clearance_cm": round(float(min_cm[2]), 2),
        "eye_pivot_cm": [round(float(x), 2) for x in eye_center_cm],
        "textures": tex_report,
    }
    return arm_obj, raw_obj, eye_center_cm, rig_meta


# ==============================================================================
# 3. EXPORT 4 SKELETAL LODs (100% / 48% / 22% / 10%) IN NATIVE UE CM SCALE
# ==============================================================================
def export_4_skeletal_lods(arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object) -> list[dict]:
    MESH_EXP_DIR.mkdir(parents=True, exist_ok=True)
    ratios = [(0, 1.00), (1, 0.48), (2, 0.22), (3, 0.10)]
    results = []
    for lod_idx, ratio in ratios:
        out_fbx = MESH_EXP_DIR / f"SK_RootseerLord_LOD{lod_idx}.fbx"
        if lod_idx == 0:
            target = mesh_obj
        else:
            dup_data = mesh_obj.data.copy()
            target = bpy.data.objects.new(f"SK_RootseerLord_LOD{lod_idx}", dup_data)
            bpy.context.scene.collection.objects.link(target)
            target.parent = arm_obj
            for vg in mesh_obj.vertex_groups:
                target.vertex_groups.new(name=vg.name)
            for v in mesh_obj.data.vertices:
                for g in v.groups:
                    target.vertex_groups[g.group].add([v.index], g.weight, "REPLACE")
            mod_arm = target.modifiers.new("Armature", "ARMATURE")
            mod_arm.object = arm_obj
            bpy.ops.object.select_all(action="DESELECT")
            target.select_set(True)
            bpy.context.view_layer.objects.active = target
            dec = target.modifiers.new("LodDec", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier="LodDec")

        target.data.calc_loop_triangles()
        tris = len(target.data.loop_triangles)

        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        target.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
            armature_nodetype="NULL",
            colors_type="LINEAR",
        )
        results.append({"lod": lod_idx, "ratio": ratio, "tris": tris, "fbx": str(out_fbx)})
        print(f"[LOD{lod_idx}] tris={tris} -> {out_fbx.name}", flush=True)
        if lod_idx > 0:
            me_tmp = target.data
            bpy.data.objects.remove(target, do_unlink=True)
            bpy.data.meshes.remove(me_tmp)
    return results


# ==============================================================================
# 4. WORLD-SPACE POSE HELPER & 7x 60FPS NON-LINEAR ANIMATIONS
# ==============================================================================
class SkeletonCache:
    def __init__(self, arm_obj: bpy.types.Object):
        self.head = {b.name: b.head_local.copy() for b in arm_obj.data.bones}
        self.tail = {b.name: b.tail_local.copy() for b in arm_obj.data.bones}
        self.rot  = {b.name: b.matrix_local.to_3x3() for b in arm_obj.data.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm_obj.data.bones}


def set_bone_world(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    bname: str,
    world_rot: Quaternion,
    world_pos_delta: Vector = Vector((0.0, 0.0, 0.0)),
    scale_vec: Vector = Vector((1.0, 1.0, 1.0)),
    solved: dict[str, Quaternion] | None = None,
) -> None:
    pb = arm_obj.pose.bones[bname]
    pname = sk.parent[bname]
    q_parent = solved[pname] if (solved and pname in solved) else Quaternion((1.0, 0.0, 0.0, 0.0))
    q_rel = q_parent.conjugated() @ world_rot
    R_rest = sk.rot[bname]
    R_loc = R_rest.transposed() @ q_rel.to_matrix() @ R_rest
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = R_loc.to_quaternion()
    if world_pos_delta.length > 1e-6:
        dp_unp = q_parent.conjugated() @ world_pos_delta
        pb.location = R_rest.transposed() @ dp_unp
    else:
        pb.location = Vector((0.0, 0.0, 0.0))
    pb.scale = scale_vec
    if solved is not None:
        solved[bname] = world_rot


CROWN_CHAINS = [
    ("branch_l_outer_01", "branch_l_outer_02", +1.0, 0.0),
    ("branch_l_upper_01", "branch_l_upper_02", +0.55, 0.7),
    ("branch_center_01",  "branch_center_02",   0.0, 1.4),
    ("branch_r_upper_01", "branch_r_upper_02", -0.55, 2.1),
    ("branch_r_outer_01", "branch_r_outer_02", -1.0, 2.8),
]

ROOT_CHAINS = [
    ("root_front_l_01", "root_front_l_02", +0.7, -0.9, 0.0),
    ("root_side_l_01",  "root_side_l_02",  +1.0,  0.0, 1.05),
    ("root_back_l_01",  "root_back_l_02",  +0.6, +0.9, 2.10),
    ("root_front_r_01", "root_front_r_02", -0.7, -0.9, 3.15),
    ("root_side_r_01",  "root_side_r_02",  -1.0,  0.0, 4.20),
    ("root_back_r_01",  "root_back_r_02",  -0.6, +0.9, 5.25),
]


def apply_standard_pose(
    arm_obj: bpy.types.Object,
    sk: SkeletonCache,
    hover_dp: Vector,
    hover_rot_deg: tuple[float, float, float],
    trunk_mid_deg: tuple[float, float, float],
    trunk_up_deg: tuple[float, float, float],
    brow_pitch_deg: float,
    eye_yaw_deg: float,
    eye_pitch_deg: float,
    eye_scale: float,
    antler_flare_deg: float,
    antler_sweep_pitch: float,
    antler_sway_fn,
    root_trail_pitch: float,
    root_splay_deg: float,
    root_wave_fn,
    antler_tip_scale: float = 1.0,
    scale_hover_dp: bool = True,
) -> None:
    """Applies cohesive hierarchical world-space transforms across all 29 bones."""
    solved: dict[str, Quaternion] = {}
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))
    set_bone_world(arm_obj, sk, "root", q_id, solved=solved)

    q_hov = euler_q(*hover_rot_deg)
    dp_use = hover_dp * SIZE_MULT if scale_hover_dp else hover_dp
    set_bone_world(arm_obj, sk, "body_hover", q_hov, world_pos_delta=dp_use, solved=solved)

    q_mid = q_hov @ euler_q(*trunk_mid_deg)
    set_bone_world(arm_obj, sk, "trunk_mid", q_mid, solved=solved)

    q_up = q_mid @ euler_q(*trunk_up_deg)
    set_bone_world(arm_obj, sk, "trunk_upper", q_up, solved=solved)

    set_bone_world(arm_obj, sk, "brow_hood", q_up @ euler_q(brow_pitch_deg, 0.0, 0.0), solved=solved)

    # Central Magic Eye (Note: Blender -Y forward -> +X pitch tilts up/down, +Z yaw turns left/right!)
    q_sock = q_mid
    set_bone_world(arm_obj, sk, "eye_socket", q_sock, solved=solved)
    set_bone_world(
        arm_obj, sk, "eye_ball",
        q_sock @ euler_q(eye_pitch_deg, 0.0, eye_yaw_deg),
        scale_vec=Vector((eye_scale, eye_scale, eye_scale)),
        solved=solved,
    )

    # 5 Crown Antler Branch Chains (with tip phase lag & optional Death fracture snap-off!)
    tip_sv = Vector((antler_tip_scale, antler_tip_scale, antler_tip_scale))
    for b1, b2, side_x, ph in CROWN_CHAINS:
        sw1_p, sw1_r, sw2_p, sw2_r = antler_sway_fn(side_x, ph)
        q_b1 = q_up @ euler_q(antler_sweep_pitch * 0.55 + sw1_p, -side_x * antler_flare_deg * 0.55 + sw1_r, 0.0)
        set_bone_world(arm_obj, sk, b1, q_b1, solved=solved)
        q_b2 = q_b1 @ euler_q(antler_sweep_pitch * 0.45 + sw2_p, -side_x * antler_flare_deg * 0.45 + sw2_r, 0.0)
        set_bone_world(arm_obj, sk, b2, q_b2, scale_vec=tip_sv, solved=solved)

    # 6 Hanging Floating Root Curtains (base sweeps first, tips lag organically!)
    # Note: In Blender -Y forward, +X Left, +Z Up:
    #   Rotating around +X by POSITIVE angle swings a downward (-Z) root toward +Y (BACKWARD slipstream)!
    for b1, b2, sx, sy, ph in ROOT_CHAINS:
        w1_p, w1_r, w2_p, w2_r = root_wave_fn(sx, sy, ph)
        # Positive pitch sweeps lower roots backward (+Y); radial splay pushes outer roots outward
        q_r1 = q_mid @ euler_q(root_trail_pitch * 0.55 + sy * root_splay_deg * 0.5 + w1_p, sx * root_splay_deg * 0.55 + w1_r, 0.0)
        set_bone_world(arm_obj, sk, b1, q_r1, solved=solved)
        q_r2 = q_r1 @ euler_q(root_trail_pitch * 0.45 + sy * root_splay_deg * 0.4 + w2_p, sx * root_splay_deg * 0.45 + w2_r, 0.0)
        set_bone_world(arm_obj, sk, b2, q_r2, solved=solved)


# ── Clip 1: Idle (3.20s / 192f, Seamless Loop — Eerie Levitation Hover + Saccadic Gaze) ──
def eval_idle(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float) -> None:
    tau = 2.0 * math.pi * u
    # Multi-harmonic slow weightless levitation bob (+-7.8 cm) + subtle figure-8 hover drift
    dz = 7.8 * math.sin(tau) + 1.6 * math.sin(2.0 * tau - 0.55)
    dx = 4.2 * math.sin(tau + 0.4)
    dy = 2.6 * math.sin(2.0 * tau + 0.9)
    pitch = 2.2 * math.sin(tau - 0.35)
    roll  = 2.8 * math.cos(tau + 0.25)
    yaw   = 3.4 * math.sin(tau - 0.6)

    # Living ocular saccades (predatory glances with crisp hold pauses — non-linear!)
    def saccade_step(t_now, t0, t1, a, b):
        return a + (b - a) * smoothstep((t_now - t0) / max(1e-4, t1 - t0))
    if u < 0.22:
        ey_y, ey_p = 0.0, 0.0
    elif u < 0.26:
        ey_y = saccade_step(u, 0.22, 0.26, 0.0, +13.5); ey_p = saccade_step(u, 0.22, 0.26, 0.0, +4.0)
    elif u < 0.48:
        ey_y, ey_p = +13.5, +4.0
    elif u < 0.53:
        ey_y = saccade_step(u, 0.48, 0.53, +13.5, -12.0); ey_p = saccade_step(u, 0.48, 0.53, +4.0, -3.0)
    elif u < 0.74:
        ey_y, ey_p = -12.0, -3.0
    elif u < 0.79:
        ey_y = saccade_step(u, 0.74, 0.79, -12.0, 0.0); ey_p = saccade_step(u, 0.74, 0.79, -3.0, 0.0)
    else:
        ey_y, ey_p = 0.0, 0.0
    ey_scale = 1.0 + 0.032 * math.sin(2.0 * tau)

    breath = math.sin(tau - 0.4)
    apply_standard_pose(
        arm_obj, sk,
        hover_dp=Vector((dx, dy, dz)),
        hover_rot_deg=(pitch, roll, yaw),
        trunk_mid_deg=(1.5 * math.sin(tau - 0.5), 1.4 * math.sin(tau + 0.6), 1.8 * math.cos(tau)),
        trunk_up_deg=(2.2 * breath, 1.2 * math.sin(tau - 0.8), 0.0),
        brow_pitch_deg=3.5 * math.sin(2.0 * tau - 0.4),
        eye_yaw_deg=ey_y,
        eye_pitch_deg=ey_p,
        eye_scale=ey_scale,
        antler_flare_deg=3.8 * breath,
        antler_sweep_pitch=2.0 * math.sin(tau - 0.7),
        antler_sway_fn=lambda sx, ph: (
            2.4 * math.sin(tau - 0.6 + ph),
            2.2 * math.cos(tau - 0.5 + ph),
            3.6 * math.sin(tau - 1.15 + ph),
            3.2 * math.cos(tau - 1.05 + ph),
        ),
        root_trail_pitch=4.0 + 3.5 * math.sin(tau - 0.55),
        root_splay_deg=4.5 * math.sin(tau - 0.45),
        root_wave_fn=lambda sx, sy, ph: (
            5.8 * math.sin(tau - 0.45 + ph),
            4.8 * math.cos(tau - 0.35 + ph),
            9.5 * math.sin(tau - 1.20 + ph) + 2.4 * math.sin(2.0 * tau + ph),
            7.5 * math.cos(tau - 1.10 + ph),
        ),
    )


# ── Clip 2: DriftWalk (2.00s / 120f, Seamless Loop, RefSpeed 200 cm/s — Serene Spectral Glide) ──
def eval_drift_walk(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float) -> None:
    tau = 2.0 * math.pi * u
    # Smooth elevated hover (+7 cm above Idle) with gentle hypnotic serpentine glide
    dz = 6.5 + 5.2 * math.sin(tau)
    dx = 7.5 * math.sin(tau)
    dy = -2.2 * math.cos(2.0 * tau)
    # Forward glide pitch: in Blender (-Y forward, +Z up), POSITIVE +X rotation tilts upper crown FORWARD toward -Y!
    pitch = +10.0 + 1.8 * math.sin(2.0 * tau - 0.3)
    roll  = -4.8 * math.cos(tau)   # Banks smoothly into serpentine drift!
    yaw   = 4.5 * math.sin(tau - 0.35)

    apply_standard_pose(
        arm_obj, sk,
        hover_dp=Vector((dx, dy, dz)),
        hover_rot_deg=(pitch, roll, yaw),
        trunk_mid_deg=(+2.2, -1.6 * math.cos(tau - 0.2), 1.8 * math.sin(tau - 0.5)),
        trunk_up_deg=(+1.8 + 1.4 * math.sin(tau - 0.4), -1.4 * math.cos(tau - 0.4), 0.0),
        brow_pitch_deg=+4.5 + 1.8 * math.sin(tau),
        eye_yaw_deg=-3.2 * math.sin(tau - 0.2),  # Counter-stabilizes eye straight ahead while drifting!
        eye_pitch_deg=-10.0,                      # Counter-pitches Magic Eye level on horizon despite +10 deg forward lean!
        eye_scale=1.02 + 0.025 * math.sin(2.0 * tau),
        antler_flare_deg=3.5 + 2.2 * math.sin(tau - 0.5),
        antler_sweep_pitch=-14.0 + 2.5 * math.sin(2.0 * tau - 0.6),  # Negative X sweeps upper antlers BACKWARD (+Y) in wind!
        antler_sway_fn=lambda sx, ph: (
            2.4 * math.sin(tau - 0.5 + ph),
            2.5 * math.cos(tau - 0.4 + ph),
            4.2 * math.sin(tau - 1.1 + ph),
            3.8 * math.cos(tau - 1.0 + ph),
        ),
        root_trail_pitch=+18.0 + 4.5 * math.sin(2.0 * tau - 0.5),    # Positive X (on top of +12 deg trunk) sweeps lower roots +30 deg BACKWARD!
        root_splay_deg=3.5 + 2.5 * math.sin(tau - 0.4),
        root_wave_fn=lambda sx, sy, ph: (
            6.5 * math.sin(tau - 0.4 + ph),
            5.2 * math.cos(tau - 0.5 + ph),
            11.0 * math.sin(tau - 1.15 + ph) + 3.2 * math.sin(2.0 * tau + ph),
            8.2 * math.cos(tau - 1.05 + ph),
        ),
    )


# ── Clip 3: DriftChase (1.40s / 84f, Seamless Loop, RefSpeed 420 cm/s — Predatory Surge Glide) ──
def eval_drift_chase(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float) -> None:
    tau = 2.0 * math.pi * u
    # Non-linear pulsing forward surge (predatory phantom rush — faster pulse than Walk!)
    surge = 0.5 + 0.5 * math.sin(tau - 0.3)
    dz = -4.0 + 7.2 * math.sin(tau) + 2.0 * math.sin(2.0 * tau - 0.4)
    dx = 5.5 * math.sin(tau)
    dy = -5.5 * math.sin(2.0 * tau - 0.2)
    # Predatory forward swoop (+X leans crown aggressively forward toward -Y, -X sweeps antlers back, +X trails roots far behind!)
    pitch = +19.0 + 3.2 * surge
    roll  = -6.8 * math.cos(tau)
    yaw   = 4.2 * math.sin(tau - 0.25)

    apply_standard_pose(
        arm_obj, sk,
        hover_dp=Vector((dx, dy, dz)),
        hover_rot_deg=(pitch, roll, yaw),
        trunk_mid_deg=(+3.5 + 1.5 * surge, -2.2 * math.cos(tau - 0.2), 2.0 * math.sin(tau - 0.4)),
        trunk_up_deg=(+2.2, -1.8 * math.cos(tau - 0.35), 0.0),
        brow_pitch_deg=+11.0 + 3.0 * surge,  # Fierce scowling woody brow locked over Magic Eye!
        eye_yaw_deg=-3.5 * math.sin(tau - 0.15),
        eye_pitch_deg=-18.0,                 # Counter-pitches Magic Eye straight forward at prey!
        eye_scale=1.06 + 0.04 * math.sin(2.0 * tau),
        antler_flare_deg=9.5 + 4.0 * surge,
        antler_sweep_pitch=-26.0 - 5.0 * surge,
        antler_sway_fn=lambda sx, ph: (
            3.5 * math.sin(tau - 0.45 + ph),
            3.2 * math.cos(tau - 0.35 + ph),
            6.5 * math.sin(tau - 1.05 + ph),
            5.5 * math.cos(tau - 0.95 + ph),
        ),
        root_trail_pitch=+28.0 + 8.0 * surge,  # Combines with +22.5 deg forward trunk -> +50 deg dramatic trailing slipstream!
        root_splay_deg=6.5 + 3.5 * surge,
        root_wave_fn=lambda sx, sy, ph: (
            7.5 * math.sin(tau - 0.35 + ph),
            5.8 * math.cos(tau - 0.35 + ph),
            14.5 * math.sin(tau - 1.0 + ph) + 4.5 * math.sin(2.0 * tau + ph),
            10.0 * math.cos(tau - 0.95 + ph),
        ),
    )


# ── Clip 4: AlertAwaken (1.25s / 75f, One-Shot — Coiled Crouch -> Explosive Levitation Flare -> Settle) ──
def eval_alert_awaken(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float) -> None:
    # Non-linear timing:
    #   [0.00..0.32] Slow eerie crouch coil down (-18 cm, antlers drawn tight inward, brow closed)
    #   [0.32..0.48] EXPLOSIVE levitation flare surge (+24 cm high, antlers burst wide open +22 deg, brow flings up!)
    #   [0.48..0.72] Ominous high apex hover hold with rapid eye throb & root flare
    #   [0.72..1.00] Smooth heavy damped settle back into neutral Idle hover (0)
    if u < 0.32:
        t = smoothstep(u / 0.32)
        dz = -18.0 * t
        pitch = +11.0 * t   # Coils forward & downward
        flare = -12.0 * t
        sweep = +8.0 * t
        brow  = +12.0 * t
        r_splay = -8.0 * t
        r_trail = +6.0 * t
        ey_s = 0.94 + 0.06 * (1.0 - t)
    elif u < 0.48:
        t = ease_out_cubic((u - 0.32) / 0.16)  # Explosive blazing 0.20s surge!
        dz = -18.0 + 42.0 * t
        pitch = +11.0 - 25.0 * t   # Throws crown proudly back (-14 deg) exposing blazing eye!
        flare = -12.0 + 34.0 * t
        sweep = +8.0 - 22.0 * t
        brow  = +12.0 - 26.0 * t
        r_splay = -8.0 + 28.0 * t
        r_trail = +6.0 - 16.0 * t
        ey_s = 0.94 + 0.18 * t
    elif u < 0.72:
        t = (u - 0.48) / 0.24
        vib = math.sin(6.0 * math.pi * t) * (1.0 - 0.5 * t)
        dz = 24.0 - 3.0 * t + 1.8 * vib
        pitch = -14.0 + 2.5 * t - 1.5 * vib
        flare = 22.0 + 2.5 * vib
        sweep = -14.0 - 2.0 * vib
        brow  = -14.0
        r_splay = 20.0 - 4.0 * t + 3.0 * vib
        r_trail = -10.0 + 4.0 * t
        ey_s = 1.12 - 0.03 * t + 0.03 * vib
    else:
        t = smoothstep((u - 0.72) / 0.28)
        dz = 21.0 * (1.0 - t)
        pitch = -11.5 * (1.0 - t)
        flare = 22.0 * (1.0 - t)
        sweep = -14.0 * (1.0 - t)
        brow  = -14.0 * (1.0 - t)
        r_splay = 16.0 * (1.0 - t)
        r_trail = -6.0 * (1.0 - t)
        ey_s = 1.09 * (1.0 - t) + 1.0 * t

    apply_standard_pose(
        arm_obj, sk,
        hover_dp=Vector((0.0, -4.0 * smoothstep(u / 0.48) * (1.0 - smoothstep((u - 0.55) / 0.45)), dz)),
        hover_rot_deg=(pitch, 0.0, 0.0),
        trunk_mid_deg=(pitch * 0.28, 0.0, 0.0),
        trunk_up_deg=(pitch * 0.35, 0.0, 0.0),
        brow_pitch_deg=brow,
        eye_yaw_deg=0.0,
        eye_pitch_deg=-pitch * 0.55,
        eye_scale=ey_s,
        antler_flare_deg=flare,
        antler_sweep_pitch=sweep,
        antler_sway_fn=lambda sx, ph: (
            3.5 * math.sin(4.0 * math.pi * u + ph) * math.sin(math.pi * u),
            2.5 * math.cos(4.0 * math.pi * u + ph) * math.sin(math.pi * u),
            6.0 * math.sin(4.0 * math.pi * u - 0.6 + ph) * math.sin(math.pi * u),
            4.5 * math.cos(4.0 * math.pi * u - 0.6 + ph) * math.sin(math.pi * u),
        ),
        root_trail_pitch=r_trail,
        root_splay_deg=r_splay,
        root_wave_fn=lambda sx, sy, ph: (
            5.0 * math.sin(3.0 * math.pi * u + ph) * math.sin(math.pi * u),
            4.0 * math.cos(3.0 * math.pi * u + ph) * math.sin(math.pi * u),
            10.0 * math.sin(3.0 * math.pi * u - 0.8 + ph) * math.sin(math.pi * u),
            7.0 * math.cos(3.0 * math.pi * u - 0.8 + ph) * math.sin(math.pi * u),
        ),
    )


# ── Clip 5: HitReact (0.60s / 36f, One-Shot — Snappy 0.09s Recoil -> Hang -> Damped Whip Settle) ──
def eval_hit_react(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float) -> None:
    if u < 0.16:
        t = ease_out_cubic(u / 0.16)
        impulse = t
        whip = 0.25 * t
    elif u < 0.34:
        t = (u - 0.16) / 0.18
        impulse = 1.0 - 0.08 * t
        whip = 0.25 + 0.75 * smoothstep(t)
    else:
        t = (u - 0.34) / 0.66
        # Damped recovery with subtle overshoot
        impulse = (0.92 * (1.0 - smoothstep(t))) - 0.12 * math.sin(math.pi * t) * (1.0 - t)
        whip = (1.0 - smoothstep(t)) * math.cos(1.5 * math.pi * t)

    apply_standard_pose(
        arm_obj, sk,
        hover_dp=Vector((-4.5 * impulse, +15.0 * impulse, +8.5 * impulse)),
        hover_rot_deg=(-17.5 * impulse, +7.5 * impulse, +9.0 * impulse),   # Negative X throws crown BACKWARD on frontal hit!
        trunk_mid_deg=(-6.5 * impulse, +4.0 * impulse, +5.0 * impulse),
        trunk_up_deg=(-8.0 * impulse, +3.0 * impulse, 0.0),
        brow_pitch_deg=-12.0 * impulse,
        eye_yaw_deg=-10.0 * impulse,
        eye_pitch_deg=-10.0 * impulse,
        eye_scale=1.0 - 0.10 * impulse,
        antler_flare_deg=+14.0 * whip,
        antler_sweep_pitch=-16.0 * whip,
        antler_sway_fn=lambda sx, ph: (
            5.0 * whip * math.sin(ph + 0.5),
            4.0 * whip * sx,
            10.0 * whip * math.sin(ph + 1.2),
            8.0 * whip * sx,
        ),
        root_trail_pitch=-16.0 * whip,   # Roots whip forward (-Y) when upper body snaps backward!
        root_splay_deg=14.0 * abs(whip),
        root_wave_fn=lambda sx, sy, ph: (
            8.0 * whip,
            6.0 * whip * sx,
            15.0 * whip,
            11.0 * whip * sx,
        ),
    )


# ── Clip 6: StunLoop (1.60s / 96f, Seamless Loop — Low Struggling Disoriented Hover) ──
def eval_stun_loop(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float) -> None:
    tau = 2.0 * math.pi * u
    dz = -21.0 + 4.8 * math.sin(tau) + 1.8 * math.sin(2.0 * tau + 0.7)
    dx = 10.5 * math.sin(tau)
    dy = 5.5 * math.cos(tau)
    pitch = -9.0 + 7.5 * math.sin(tau + 0.4)
    roll  = 14.0 * math.cos(tau) + 3.5 * math.sin(2.0 * tau)
    yaw   = 11.0 * math.sin(tau - 0.5)

    apply_standard_pose(
        arm_obj, sk,
        hover_dp=Vector((dx, dy, dz)),
        hover_rot_deg=(pitch, roll, yaw),
        trunk_mid_deg=(4.0 * math.sin(tau + 0.8), 6.5 * math.cos(tau - 0.3), 5.0 * math.sin(tau)),
        trunk_up_deg=(5.0 * math.sin(tau + 1.1), 7.5 * math.cos(tau - 0.5), 0.0),
        brow_pitch_deg=-10.0 + 4.5 * math.sin(2.0 * tau),
        eye_yaw_deg=15.0 * math.sin(tau + 0.6),
        eye_pitch_deg=+11.0 + 4.0 * math.cos(2.0 * tau),
        eye_scale=0.92 + 0.05 * math.sin(3.0 * tau),
        antler_flare_deg=-10.0 + 3.0 * math.sin(tau),  # Antlers droop inward weakly
        antler_sweep_pitch=-11.0 + 4.0 * math.cos(tau),
        antler_sway_fn=lambda sx, ph: (
            4.5 * math.sin(tau + ph),
            4.0 * math.cos(tau + ph),
            7.5 * math.sin(tau - 0.7 + ph),
            6.5 * math.cos(tau - 0.7 + ph),
        ),
        root_trail_pitch=-4.0 + 6.0 * math.sin(tau - 0.5),
        root_splay_deg=-6.0 + 4.0 * math.sin(2.0 * tau),
        root_wave_fn=lambda sx, sy, ph: (
            5.0 * math.sin(tau + ph),
            5.0 * math.cos(tau + ph),
            9.0 * math.sin(tau - 0.8 + ph),
            8.0 * math.cos(tau - 0.8 + ph),
        ),
    )


# ── Clip 7: Death V2 (2.25s / 135f, One-Shot — Arcane Rupture Spasm -> Gravity Drop -> Heavy Ground Slam & Crown Fracture -> Settled Sprawl) ──
def eval_death(arm_obj: bpy.types.Object, sk: SkeletonCache, u: float) -> None:
    # Phase 1 [0.00..0.24] (0.00–0.54s): Violent mid-air arcane rupture spasm (eye dilates, body arches & shudders, antlers clench then snap wide!)
    # Phase 2 [0.24..0.54] (0.54–1.215s): True gravity free-fall (t^2 acceleration!) plummeting heavy trunk down onto Z=0 while roots drag upward!
    # Phase 3 [0.54..0.72] (1.215–1.62s): Heavy wood-cracking ground slam + damped impact settle; at u=0.54..0.57 outer antler tips snap off cleanly
    #                                      as C++ spawns 5 real Chaos 3D fractured antlers + bark/fungi slabs + severed mycelium root clumps!
    # Phase 4 [0.72..1.00] (1.62–2.25s): Dead heavy inert sprawl flush on Z=0 (zero floating, zero rubber bounce, eye dim & still)
    tip_scale = 1.0
    if u < 0.24:
        t = smoothstep(u / 0.24)
        vib = math.sin(10.0 * math.pi * t) * (1.0 - 0.25 * t)
        dz = (+20.0 * t + 3.8 * vib) * SIZE_MULT
        dy = (+12.0 * t) * SIZE_MULT
        pitch = +24.0 * t + 5.0 * vib
        roll  = -14.0 * t + 6.5 * vib
        yaw   = +18.0 * t
        # Antlers clench inward first [0..0.5], then burst violently wide on eye rupture [0.5..1.0]!
        flare = -16.0 * math.sin(math.pi * min(1.0, t * 2.0)) + 24.0 * smoothstep((t - 0.45) / 0.55)
        r_splay = +28.0 * t
        r_trail = -14.0 * t
        ey_s = 1.0 + 0.22 * math.sin(math.pi * t) - 0.14 * t
    elif u < 0.54:
        t = (u - 0.24) / 0.30
        g = ease_in_quad(t)  # True gravity acceleration!
        dz = (+20.0 * (1.0 - g) - 138.0 * g) * SIZE_MULT
        dy = (+12.0 - 44.0 * g) * SIZE_MULT
        pitch = +24.0 * (1.0 - g) - 84.0 * g
        roll  = -14.0 + 34.0 * g
        yaw   = +18.0 + 12.0 * g
        flare = +24.0 * (1.0 - g) + 6.0 * g
        # Air drag lifts lighter roots slightly upward behind the falling trunk before impact!
        r_splay = +28.0 + 12.0 * g
        r_trail = -14.0 - 16.0 * math.sin(math.pi * t) + 32.0 * g
        ey_s = 0.86 - 0.12 * g
    elif u < 0.72:
        t = (u - 0.54) / 0.18
        bounce = math.sin(math.pi * t) * ((1.0 - t) ** 1.4)
        dz = (-138.0 + 8.5 * bounce) * SIZE_MULT
        dy = (-32.0 - 5.0 * smoothstep(t)) * SIZE_MULT
        pitch = -84.0 + 5.0 * bounce - 3.5 * smoothstep(t)
        roll  = +20.0 + 4.5 * smoothstep(t)
        yaw   = +30.0
        flare = +6.0 - 16.0 * smoothstep(t)
        r_splay = +40.0 + 8.0 * smoothstep(t)
        r_trail = +18.0 + 10.0 * smoothstep(t)
        ey_s = 0.74
        # Snap outer antler tips smoothly into fractured stubs right at ground impact (u=0.54..0.57 -> 4 frames)!
        tip_scale = 1.0 - 0.96 * smoothstep((u - 0.54) / 0.03)
    else:
        dz = -138.0 * SIZE_MULT
        dy = -37.0 * SIZE_MULT
        pitch = -87.5
        roll  = +24.5
        yaw   = +30.0
        flare = -10.0
        r_splay = +48.0
        r_trail = +28.0
        ey_s = 0.74
        tip_scale = 0.04

    apply_standard_pose(
        arm_obj, sk,
        hover_dp=Vector((0.0, dy, dz)),
        hover_rot_deg=(pitch, roll, yaw),
        trunk_mid_deg=(0.0, 0.0, 0.0),
        trunk_up_deg=(-8.0 * smoothstep((u - 0.24) / 0.36), 0.0, 0.0),
        brow_pitch_deg=-16.0 * smoothstep(u / 0.50),
        eye_yaw_deg=14.0 * smoothstep(u / 0.30),
        eye_pitch_deg=20.0 * smoothstep(u / 0.30),
        eye_scale=ey_s,
        antler_flare_deg=flare,
        antler_sweep_pitch=16.0 * smoothstep((u - 0.25) / 0.35),
        antler_sway_fn=lambda sx, ph: (0.0, 0.0, 0.0, 0.0),
        root_trail_pitch=r_trail,
        root_splay_deg=r_splay,
        root_wave_fn=lambda sx, sy, ph: (
            3.5 * math.sin(ph) * smoothstep((u - 0.45) / 0.30),
            5.0 * sx * smoothstep((u - 0.45) / 0.30),
            7.0 * math.cos(ph) * smoothstep((u - 0.45) / 0.30),
            7.0 * sx * smoothstep((u - 0.45) / 0.30),
        ),
        antler_tip_scale=tip_scale,
        scale_hover_dp=False,
    )


def bake_and_export_clip(
    arm_obj: bpy.types.Object,
    mesh_obj: bpy.types.Object,
    sk: SkeletonCache,
    clip_name: str,
    num_frames: int,
    eval_fn,
    b_clamp_floor: bool = False,
) -> dict:
    ANIM_EXP_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = num_frames

    if not arm_obj.animation_data:
        arm_obj.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm_obj.animation_data.action = act
    if hasattr(act, "slots") and len(act.slots) == 0:
        slot = act.slots.new(id_type="OBJECT", name=arm_obj.name)
        arm_obj.animation_data.action_slot = slot
    elif hasattr(arm_obj.animation_data, "action_slot") and len(act.slots) > 0:
        arm_obj.animation_data.action_slot = act.slots[0]

    min_mesh_z = 1e9
    max_mesh_z = -1e9
    deps = bpy.context.evaluated_depsgraph_get()

    for f in range(num_frames + 1):
        u_val = f / float(num_frames)
        scene.frame_set(f)
        eval_fn(arm_obj, sk, u_val)
        bpy.context.view_layer.update()

        # Verify actual deformed mesh floor clearance (clamp Death collapse strictly >= +1.5 cm above floor!)
        if b_clamp_floor or (f % 8 == 0) or f == num_frames:
            eo = mesh_obj.evaluated_get(deps)
            me_ev = eo.to_mesh()
            if len(me_ev.vertices) > 0:
                zs = np.empty(len(me_ev.vertices) * 3, dtype=np.float32)
                me_ev.vertices.foreach_get("co", zs)
                zs = zs.reshape((-1, 3))[:, 2]
                z_lo = float(zs.min())
                z_hi = float(zs.max())
                if b_clamp_floor and z_lo < 1.2:
                    lift = 1.2 - z_lo
                    pb_h = arm_obj.pose.bones["body_hover"]
                    # body_hover rest bone points +Z -> local Y is world +Z!
                    R_rest = sk.rot["body_hover"]
                    pb_h.location = pb_h.location + (R_rest.transposed() @ Vector((0.0, 0.0, lift)))
                    z_lo += lift
                    z_hi += lift
                min_mesh_z = min(min_mesh_z, z_lo)
                max_mesh_z = max(max_mesh_z, z_hi)
            eo.to_mesh_clear()

        for pb in arm_obj.pose.bones:
            pb.keyframe_insert(data_path="location", frame=f)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            pb.keyframe_insert(data_path="scale", frame=f)

    out_fbx = ANIM_EXP_DIR / f"{clip_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        add_leaf_bones=False,
        armature_nodetype="NULL",
    )
    return {
        "clip": clip_name,
        "frames": num_frames,
        "duration_sec": round(num_frames / float(FPS), 4),
        "min_mesh_z_cm": round(min_mesh_z, 2),
        "max_mesh_z_cm": round(max_mesh_z, 2),
        "fbx": str(out_fbx),
    }


# ==============================================================================
# 5. 7x4 (28-PANEL) CYCLES ANIMATION QA SHEET (PURE NUMPY + BPY INSIDE BLENDER!)
# ==============================================================================
def render_7x4_anim_sheet(arm_obj: bpy.types.Object, clips_spec: list) -> Path:
    REV_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    tw, th = 420, 420
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QA_World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs[0].default_value = (0.055, 0.060, 0.075, 1.0)
    wbg.inputs[1].default_value = 0.78
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Ground disc at Z=0 cm (verifies clear floating gap in Idle/Drift + floor collapse in Death!)
    bm_fl = bmesh.new()
    bmesh.ops.create_circle(bm_fl, cap_ends=True, cap_tris=False, segments=48, radius=320.0)
    me_fl = bpy.data.meshes.new("_QA_Floor")
    bm_fl.to_mesh(me_fl); bm_fl.free()
    mat_fl = bpy.data.materials.new("_QA_FloorMat")
    mat_fl.use_nodes = True
    mat_fl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.07, 0.075, 0.088, 1.0)
    mat_fl.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.82
    me_fl.materials.append(mat_fl)
    scene.collection.objects.link(bpy.data.objects.new("_QA_Floor", me_fl))

    def add_area(name, loc, tgt, energy, color, size):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = color; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    tgt = Vector((0.0, 0.0, 240.0))
    add_area("_QA_Key",  (-320.0, -580.0, 440.0), tgt, 12000000.0, (1.00, 0.95, 0.90), 320.0)
    add_area("_QA_Fill", ( 380.0, -440.0, 260.0), tgt,  4800000.0, (0.76, 0.84, 1.00), 280.0)
    add_area("_QA_Rim",  ( 280.0,  520.0, 460.0), tgt,  7600000.0, (0.68, 0.56, 1.00), 280.0)

    cd = bpy.data.cameras.new("_QA_Cam")
    cd.lens = 40.0; cd.clip_end = 6000.0
    cam = bpy.data.objects.new("_QA_Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam

    pad = 8
    rows, cols = len(clips_spec), 4
    sw = pad + cols * (tw + pad)
    sh = pad + rows * (th + pad)
    canvas = np.full((sh, sw, 4), [0.06, 0.068, 0.082, 1.0], dtype=np.float32)

    tmp_png = REV_DIR / "_tmp_tile.png"
    for r_idx, (cname, nf, _, u_list, eye, aim, tag) in enumerate(clips_spec):
        act = bpy.data.actions[cname]
        arm_obj.animation_data.action = act
        if hasattr(arm_obj.animation_data, "action_slot") and len(act.slots) > 0:
            arm_obj.animation_data.action_slot = act.slots[0]
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(aim) - cam.location).to_track_quat("-Z", "Y").to_euler()
        for c_idx, u_val in enumerate(u_list):
            fi = int(round(u_val * nf))
            scene.frame_set(fi)
            bpy.context.view_layer.update()
            scene.render.filepath = str(tmp_png)
            bpy.ops.render.render(write_still=True)

            im = bpy.data.images.load(str(tmp_png))
            im.colorspace_settings.name = "Non-Color"
            arr = np.empty(tw * th * 4, dtype=np.float32)
            im.pixels.foreach_get(arr)
            bpy.data.images.remove(im)
            arr = arr.reshape((th, tw, 4))
            y0 = sh - pad - (r_idx + 1) * th - r_idx * pad
            x0 = pad + c_idx * (tw + pad)
            canvas[y0:y0 + th, x0:x0 + tw, :] = arr

    tmp_png.unlink(missing_ok=True)
    out_sheet = REV_DIR / "Sheet_01_RootseerLord_RigAndAnims_BlenderQA.png"
    sh_im = bpy.data.images.new("_QA_Sheet", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(out_sheet)
    sh_im.file_format = "PNG"
    sh_im.save()
    bpy.data.images.remove(sh_im)

    for o in list(bpy.data.objects):
        if o.name.startswith("_QA_"):
            bpy.data.objects.remove(o, do_unlink=True)
    print(f"[QA_SHEET] {out_sheet}", flush=True)
    return out_sheet


def main() -> None:
    t0 = time.time()
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)

    arm_obj, mesh_obj, eye_center_cm, rig_meta = build_rootseer_mesh_and_rig()
    lods = export_4_skeletal_lods(arm_obj, mesh_obj)
    sk = SkeletonCache(arm_obj)

    clips_spec = [
        ("A_RootseerLord_Idle",        192, eval_idle,         [0.00, 0.25, 0.50, 0.75], ( 165.0, -720.0, 250.0), (0.0, 0.0, 230.0), "1. Idle Hover (3.20s, +40% Scale)"),
        ("A_RootseerLord_DriftWalk",   120, eval_drift_walk,   [0.00, 0.25, 0.50, 0.75], ( 660.0, -330.0, 240.0), (0.0, 0.0, 230.0), "2. DriftWalk (2.00s, 200cm/s)"),
        ("A_RootseerLord_DriftChase",   84, eval_drift_chase,  [0.00, 0.25, 0.50, 0.75], ( 690.0, -290.0, 235.0), (0.0, 0.0, 225.0), "3. DriftChase (1.40s, 420cm/s)"),
        ("A_RootseerLord_AlertAwaken",  75, eval_alert_awaken, [0.00, 0.32, 0.48, 0.92], ( 185.0, -750.0, 260.0), (0.0, 0.0, 235.0), "4. AlertAwaken (1.25s)"),
        ("A_RootseerLord_HitReact",     36, eval_hit_react,    [0.00, 0.16, 0.42, 0.92], ( 530.0, -540.0, 250.0), (0.0, 0.0, 230.0), "5. HitReact (0.60s)"),
        ("A_RootseerLord_StunLoop",     96, eval_stun_loop,    [0.00, 0.25, 0.50, 0.75], ( 180.0, -720.0, 240.0), (0.0, 0.0, 215.0), "6. StunLoop (1.60s)"),
        ("A_RootseerLord_Death",       135, eval_death,        [0.18, 0.44, 0.56, 0.96], ( 670.0, -380.0, 230.0), (0.0, -20.0, 155.0), "7. Death Collapse & Crown Snap (2.25s)"),
    ]

    anim_receipts = []
    for cname, nf, fn, *_ in clips_spec:
        b_floor = (cname == "A_RootseerLord_Death")
        rec = bake_and_export_clip(arm_obj, mesh_obj, sk, cname, nf, fn, b_clamp_floor=b_floor)
        anim_receipts.append(rec)
        print(f"[ANIM_OK] {json.dumps(rec)}", flush=True)

    sheet_path = render_7x4_anim_sheet(arm_obj, clips_spec)

    # Restore Idle action on master .blend & save clean editable CM master on F:
    arm_obj.animation_data.action = bpy.data.actions["A_RootseerLord_Idle"]
    bpy.context.scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
    print(f"[SAVE] {MASTER_BLEND}", flush=True)

    summary = {
        "version": "RootseerLord_V1_RigAndBaseMotion",
        "elapsed_sec": round(time.time() - t0, 2),
        "raw_glb": str(RAW_GLB),
        "master_blend": str(MASTER_BLEND),
        "rig": rig_meta,
        "lods": lods,
        "animations": anim_receipts,
        "qa_sheet": str(sheet_path),
    }
    receipt_p = PROD_DIR / "blender_rig_and_anims_receipt.json"
    receipt_p.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ROOTSEER_BLENDER_DONE=PASS " + str(receipt_p), flush=True)


if __name__ == "__main__":
    main()
