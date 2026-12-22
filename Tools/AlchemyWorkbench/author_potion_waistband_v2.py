"""Formal Production Authoring Script for FPSGAME Potions V2 (Waist-Band + Progressive 3D Hardware).

Dual-Drive Storage Contract (WORKFLOW.md 4.1):
  - Script:           D:/FPS3D/FPSGAME/Tools/AlchemyWorkbench/author_potion_waistband_v2.py
  - Base V1 Blends:   D:/FPS3D/FPSGAME/SourceAssets/PotionTiersBlender20260926/Potion_*_editable.blend (read-only)
  - Approved V2 Art:  F:/FPSGAMEData/ArtProduction/PotionModelUpgrade20261220/LabelsAI_R2/<id>_raw.jpg
  - Formal V2 Source: F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PotionTiersV2_20261220/
                      ├── Potion_{Common,Medium,High,Special,Purify}_V2_editable.blend
                      ├── Export/SM_Potion_*_LODs.fbx (3 LODs + UCX convex hull)
                      ├── TexturesUE/T_PotionLabel_<Key>_{BC,ORM,N}.png (1024x256 VRAM-friendly)
                      ├── Textures2K/T_WaistV2_<id>_{BC,M,R,B}.png (2048x512 icon masters)
                      └── manifest_v2.json

Modes:
  python author_potion_waistband_v2.py --mode textures
  blender --background --python author_potion_waistband_v2.py -- --mode meshes
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

SRC_V1_DIR = Path(r"D:/FPS3D/FPSGAME/SourceAssets/PotionTiersBlender20260926")
RAW_AI_DIR = Path(r"F:/FPSGAMEData/ArtProduction/PotionModelUpgrade20261220/LabelsAI_R2")
OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PotionTiersV2_20261220")
OUT_EXPORT = OUT_ROOT / "Export"
OUT_TEX_UE = OUT_ROOT / "TexturesUE"
OUT_TEX_2K = OUT_ROOT / "Textures2K"

for d in (OUT_ROOT, OUT_EXPORT, OUT_TEX_UE, OUT_TEX_2K):
    d.mkdir(parents=True, exist_ok=True)

# 11 potions -> (item_id, ue_key, pbr_profile, edge_crop_pct)
LABEL_SPECS = [
    ("hp_potion",         "HpT1",    "kraft_ink",     0.03),
    ("hp_potion_medium",  "HpT2",    "ivory_bronze",  0.08),
    ("hp_potion_high",    "HpT3",    "slate_silver",  0.08),
    ("hp_potion_special", "HpT4",    "black_gold",    0.04),
    ("mp_potion",         "MpT1",    "kraft_ink",     0.04),
    ("mp_potion_medium",  "MpT2",    "ivory_bronze",  0.04),
    ("mp_potion_high",    "MpT3",    "slate_silver",  0.04),
    ("mp_potion_special", "MpT4",    "black_gold",    0.04),
    ("stamina_elixir",    "Stamina", "ivory_copper",  0.04),
    ("purify_elixir",     "Purify",  "white_jade",    0.04),
    ("focus_elixir",      "Focus",   "indigo_silver", 0.04),
]

# 5 formal mesh tiers -> (tier_name, src_blend, hw_style, z_min, z_max, default_label_key, export_all_parts)
MESH_TIERS = [
    ("Common",  "Potion_Common_editable.blend",  "tier1_twine",   0.042, 0.086, "HpT1",   False),
    ("Medium",  "Potion_Medium_editable.blend",  "tier2_bronze",  0.036, 0.086, "HpT2",   False),
    ("High",    "Potion_High_editable.blend",    "tier3_silver",  0.036, 0.094, "HpT3",   False),
    ("Special", "Potion_Special_editable.blend", "tier4_gold",    0.038, 0.096, "HpT4",   False),
    ("Purify",  "Potion_Special_editable.blend", "elixir_silver", 0.040, 0.094, "Purify", True),
]


# ---------------------------------------------------------------------------
# Stage 1: Build Seamless 2048x512 Icon Masters + 1024x256 UE5 BC / ORM / Normal Maps
# ---------------------------------------------------------------------------

def height_to_normal_dx(height_01, strength: float = 2.6):
    """Compute crisp OpenGL/DirectX tangent-space normal map (UE5 DX convention: +Y down -> green inverted)."""
    import numpy as np
    h = height_01.astype(np.float32)
    # Periodic horizontal wrap, clamped vertical
    hx_r = np.roll(h, -1, axis=1)
    hx_l = np.roll(h,  1, axis=1)
    hy_d = np.pad(h[1:, :], ((0, 1), (0, 0)), mode="edge")
    hy_u = np.pad(h[:-1, :], ((1, 0), (0, 0)), mode="edge")

    dx = (hx_r - hx_l) * 0.5 * strength
    dy = (hy_d - hy_u) * 0.5 * strength
    # Tangent +X right, +Y down (DirectX / UE5 standard normal map)
    nx = -dx
    ny = -dy
    nz = np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    out = np.stack([(nx * 0.5 + 0.5), (ny * 0.5 + 0.5), (nz * 0.5 + 0.5)], axis=-1)
    return (np.clip(out, 0.0, 1.0) * 255.0).astype(np.uint8)


def build_all_textures():
    import numpy as np
    from PIL import Image, ImageFilter

    tex_manifest = {}
    for item_id, ue_key, profile, edge_crop in LABEL_SPECS:
        src_path = RAW_AI_DIR / f"{item_id}_raw.jpg"
        if not src_path.exists():
            raise FileNotFoundError(f"Missing approved AI raw art: {src_path}")

        im = Image.open(src_path).convert("RGB")
        sw, sh = im.size
        cx0 = int(sw * edge_crop)
        im_clean = im.crop((cx0, 0, sw - cx0, sh))

        target_h = 512
        core_w = int(round(im_clean.width * (target_h / im_clean.height)))
        core = im_clean.resize((core_w, target_h), Image.Resampling.LANCZOS)

        strip_w = max(64, int(core_w * 0.17))
        left_strip = core.crop((0, 0, strip_w, target_h))
        right_strip = core.crop((core_w - strip_w, 0, core_w, target_h))

        W, H = 2048, 512
        canvas = Image.new("RGB", (W, H))
        x_start = (W - core_w) // 2
        canvas.paste(core, (x_start, 0))

        cur_x, flip = x_start, True
        while cur_x > 0:
            tile = left_strip.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else left_strip
            paste_x = cur_x - strip_w
            if paste_x < 0:
                canvas.paste(tile.crop((-paste_x, 0, strip_w, target_h)), (0, 0))
                break
            canvas.paste(tile, (paste_x, 0))
            cur_x = paste_x
            flip = not flip

        cur_x, flip = x_start + core_w, True
        while cur_x < W:
            tile = right_strip.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else right_strip
            rem = W - cur_x
            if rem < strip_w:
                canvas.paste(tile.crop((0, 0, rem, target_h)), (cur_x, 0))
                break
            canvas.paste(tile, (cur_x, 0))
            cur_x += strip_w
            flip = not flip

        # Periodic 24px cosine seam crossfade at back seam (U=0/1)
        arr = np.asarray(canvas, dtype=np.float32) / 255.0
        seam_w = 24
        for i in range(seam_w):
            t = 0.5 * (1.0 - math.cos(math.pi * i / seam_w)) * 0.5
            a = arr[:, i].copy()
            b = arr[:, W - 1 - i].copy()
            arr[:, i] = a * (0.5 + t) + b * (0.5 - t)
            arr[:, W - 1 - i] = b * (0.5 + t) + a * (0.5 - t)

        # Subtle edge contact AO darkening near top/bottom hoops
        vy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
        edge_mask = np.clip(np.minimum(vy, 1.0 - vy) / 0.04, 0.0, 1.0)
        arr = arr * (0.86 + 0.14 * edge_mask)
        ao = (0.84 + 0.16 * edge_mask[:, :, 0])

        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        mx = np.maximum(np.maximum(r, g), b)
        mn = np.minimum(np.minimum(r, g), b)
        sat = np.where(mx > 1e-4, (mx - mn) / (mx + 1e-4), 0.0)

        # Approved V2 satin metallic foil PBR calibration
        if profile == "kraft_ink":
            met = np.zeros_like(luma)
            ink_mask = np.clip((0.68 - luma) / 0.35, 0.0, 1.0)
            rgh = 0.84 - 0.12 * ink_mask
            bmp = 0.52 - 0.18 * ink_mask
        elif profile in ("ivory_bronze", "ivory_copper"):
            warm = np.clip((r - b - 0.06) / 0.25, 0.0, 1.0)
            dark_detail = np.clip((0.80 - luma) / 0.35, 0.0, 1.0)
            not_crimson = np.clip(1.0 - np.clip((r - g - 0.28) / 0.25, 0.0, 1.0), 0.0, 1.0)
            not_green = np.clip(1.0 - np.clip((g - r - 0.04) / 0.20, 0.0, 1.0), 0.0, 1.0)
            foil = np.clip(dark_detail * warm * not_crimson * not_green * 1.35, 0.0, 1.0)
            gem = np.clip(sat - 0.38, 0.0, 1.0) * dark_detail
            met = foil * (0.64 if profile == "ivory_copper" else 0.58)
            rgh = 0.70 - 0.40 * foil - 0.36 * gem
            bmp = 0.48 + 0.34 * foil + 0.20 * gem
        elif profile in ("slate_silver", "indigo_silver"):
            bright = np.clip((luma - 0.28) / 0.34, 0.0, 1.0)
            silver_neutral = np.clip(1.0 - np.clip((sat - 0.22) / 0.25, 0.0, 1.0), 0.0, 1.0)
            foil = np.clip(bright * silver_neutral * 1.25, 0.0, 1.0)
            gem = np.clip((sat - 0.26) / 0.34, 0.0, 1.0) * np.clip((luma - 0.12) / 0.24, 0.0, 1.0)
            arr[:, :, 0] = np.clip(arr[:, :, 0] + foil * 0.10 + gem * 0.06, 0.0, 1.0)
            arr[:, :, 1] = np.clip(arr[:, :, 1] + foil * 0.11 + gem * 0.06, 0.0, 1.0)
            arr[:, :, 2] = np.clip(arr[:, :, 2] + foil * 0.13 + gem * 0.08, 0.0, 1.0)
            met = foil * 0.48 + gem * 0.10
            rgh = 0.64 - 0.36 * foil - 0.46 * gem
            bmp = 0.42 + 0.44 * foil + 0.32 * gem
        elif profile == "black_gold":
            bright = np.clip((luma - 0.20) / 0.32, 0.0, 1.0)
            gold_hue = np.clip((r - b - 0.07) / 0.22, 0.0, 1.0) * np.clip((g - b - 0.02) / 0.18, 0.0, 1.0)
            foil = np.clip(bright * gold_hue * 1.45, 0.0, 1.0)
            gem = np.clip((sat - 0.34) / 0.34, 0.0, 1.0) * np.clip(1.0 - gold_hue, 0.0, 1.0) * np.clip((luma - 0.10) / 0.24, 0.0, 1.0)
            arr[:, :, 0] = np.clip(arr[:, :, 0] + foil * 0.15 + gem * 0.08, 0.0, 1.0)
            arr[:, :, 1] = np.clip(arr[:, :, 1] + foil * 0.11 + gem * 0.05, 0.0, 1.0)
            arr[:, :, 2] = np.clip(arr[:, :, 2] + foil * 0.02 + gem * 0.08, 0.0, 1.0)
            met = foil * 0.54 + gem * 0.12
            rgh = 0.60 - 0.34 * foil - 0.44 * gem
            bmp = 0.40 + 0.46 * foil + 0.34 * gem
        else:  # white_jade
            ink = np.clip((0.86 - luma) / 0.38, 0.0, 1.0)
            met = ink * 0.48
            rgh = 0.60 - 0.32 * ink
            bmp = 0.46 + 0.36 * ink

        # Save 2K masters for Blender Cycles backpack icons
        bc_2k = Image.fromarray((np.clip(arr, 0.0, 1.0) * 255).astype(np.uint8), mode="RGB")
        met_2k = Image.fromarray((np.clip(met, 0.0, 1.0) * 255).astype(np.uint8), mode="L")
        rgh_2k = Image.fromarray((np.clip(rgh, 0.08, 0.96) * 255).astype(np.uint8), mode="L")
        bmp_2k = Image.fromarray((np.clip(bmp, 0.0, 1.0) * 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=0.7))

        bc_2k.save(OUT_TEX_2K / f"T_WaistV2_{item_id}_BC.png")
        met_2k.save(OUT_TEX_2K / f"T_WaistV2_{item_id}_M.png")
        rgh_2k.save(OUT_TEX_2K / f"T_WaistV2_{item_id}_R.png")
        bmp_2k.save(OUT_TEX_2K / f"T_WaistV2_{item_id}_B.png")

        # Save VRAM-friendly 1024x256 UE5 textures (BC, packed ORM [R=AO, G=Roughness, B=Metallic], DirectX Normal)
        bc_ue = bc_2k.resize((1024, 256), Image.Resampling.LANCZOS)
        ao_ue = Image.fromarray((np.clip(ao, 0.0, 1.0) * 255).astype(np.uint8), mode="L").resize((1024, 256), Image.Resampling.LANCZOS)
        rgh_ue = rgh_2k.resize((1024, 256), Image.Resampling.LANCZOS)
        met_ue = met_2k.resize((1024, 256), Image.Resampling.LANCZOS)
        orm_ue = Image.merge("RGB", (ao_ue, rgh_ue, met_ue))

        bmp_ue = bmp_2k.resize((1024, 256), Image.Resampling.LANCZOS)
        nrm_arr = height_to_normal_dx(np.asarray(bmp_ue, dtype=np.float32) / 255.0, strength=2.4)
        nrm_ue = Image.fromarray(nrm_arr, mode="RGB")

        p_bc = OUT_TEX_UE / f"T_PotionLabel_{ue_key}_BC.png"
        p_orm = OUT_TEX_UE / f"T_PotionLabel_{ue_key}_ORM.png"
        p_nrm = OUT_TEX_UE / f"T_PotionLabel_{ue_key}_N.png"
        bc_ue.save(p_bc)
        orm_ue.save(p_orm)
        nrm_ue.save(p_nrm)

        tex_manifest[ue_key] = {
            "item_id": item_id,
            "profile": profile,
            "bc": str(p_bc),
            "orm": str(p_orm),
            "normal": str(p_nrm),
        }
    (OUT_ROOT / "textures_manifest.json").write_text(json.dumps(tex_manifest, indent=2), encoding="utf-8")
    print(f"TEXTURES_BUILT={len(tex_manifest)}", flush=True)


# ---------------------------------------------------------------------------
# Stage 2: Author Formal LOD0/LOD1/LOD2 + Authoring_High Meshes & Export UE5 FBX LODGroups
# ---------------------------------------------------------------------------

def build_all_meshes():
    import bpy
    import bmesh
    import numpy as np
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree

    def ensure_principled(mat):
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out is None:
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return nt, bsdf

    def get_or_make_mat(name, rgb, rough, metallic=0.0):
        m = bpy.data.materials.get(name)
        if m is None:
            m = bpy.data.materials.new(name)
        _, bsdf = ensure_principled(m)
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        return m

    def make_label_mat(ue_key):
        m = bpy.data.materials.get("Label") or bpy.data.materials.new("Label")
        nt, bsdf = ensure_principled(m)
        bc_path = OUT_TEX_UE / f"T_PotionLabel_{ue_key}_BC.png"
        if bc_path.exists():
            n = nt.nodes.new("ShaderNodeTexImage")
            img = bpy.data.images.load(str(bc_path), check_existing=True)
            img.colorspace_settings.name = "sRGB"
            n.image = img
            nt.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.55
        return m

    def sample_glass(bvh, glass_obj, theta: float, z_world: float, max_r: float = 0.15):
        inv = glass_obj.matrix_world.inverted()
        origin_w = Vector((math.cos(theta) * max_r, math.sin(theta) * max_r, z_world))
        target_w = Vector((0.0, 0.0, z_world))
        origin_l = inv @ origin_w
        dir_l = ((inv @ target_w) - origin_l).normalized()
        loc, _, _, _ = bvh.ray_cast(origin_l, dir_l)
        if loc is not None:
            return glass_obj.matrix_world @ loc
        return Vector((math.cos(theta) * 0.032, math.sin(theta) * 0.032, z_world))

    def assign_box_uvs(bm, scale=12.0):
        uv = bm.loops.layers.uv.verify()
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    loop[uv].uv = (co.x * scale + 0.5, co.y * scale + 0.5)
                elif ax >= ay:
                    loop[uv].uv = (co.y * scale + 0.5, co.z * scale + 0.5)
                else:
                    loop[uv].uv = (co.x * scale + 0.5, co.z * scale + 0.5)

    def create_waistband(col, name, glass_obj, bvh, z_min, z_max, thickness, mat, n_seg, n_rows):
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        outer_rings, inner_rings = [], []
        for r_idx in range(n_rows + 1):
            v_frac = r_idx / n_rows
            z = z_min + (z_max - z_min) * v_frac
            ring_out, ring_in = [], []
            for s_idx in range(n_seg):
                u_frac = s_idx / n_seg
                theta = 0.5 * math.pi + u_frac * 2.0 * math.pi
                hit = sample_glass(bvh, glass_obj, theta, z)
                rad = Vector((hit.x, hit.y, 0.0))
                rad = rad.normalized() if rad.length > 1e-6 else Vector((math.cos(theta), math.sin(theta), 0.0))
                ring_in.append(bm.verts.new(hit + rad * 0.00028))
                ring_out.append(bm.verts.new(hit + rad * (0.00028 + thickness)))
            outer_rings.append(ring_out)
            inner_rings.append(ring_in)

        for r_idx in range(n_rows):
            v0, v1 = r_idx / n_rows, (r_idx + 1) / n_rows
            for s_idx in range(n_seg):
                sn = (s_idx + 1) % n_seg
                u0, u1 = s_idx / n_seg, (s_idx + 1) / n_seg
                f = bm.faces.new((outer_rings[r_idx][s_idx], outer_rings[r_idx][sn], outer_rings[r_idx + 1][sn], outer_rings[r_idx + 1][s_idx]))
                f.smooth = True
                for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    lp[uv_layer].uv = uv
                # Back inner faces (visible through clear glass from opposite side!)
                fi = bm.faces.new((inner_rings[r_idx][sn], inner_rings[r_idx][s_idx], inner_rings[r_idx + 1][s_idx], inner_rings[r_idx + 1][sn]))
                fi.smooth = True
                for lp in fi.loops:
                    lp[uv_layer].uv = (0.02, 0.5)
        for s_idx in range(n_seg):
            sn = (s_idx + 1) % n_seg
            ft = bm.faces.new((outer_rings[n_rows][s_idx], outer_rings[n_rows][sn], inner_rings[n_rows][sn], inner_rings[n_rows][s_idx]))
            fb = bm.faces.new((inner_rings[0][s_idx], inner_rings[0][sn], outer_rings[0][sn], outer_rings[0][s_idx]))
            for f in (ft, fb):
                f.smooth = False
                for lp in f.loops:
                    lp[uv_layer].uv = (0.02, 0.02)

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name + "_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(mat)
        col.objects.link(obj)
        return obj

    def create_ring(col, name, glass_obj, bvh, z_c, height, off_r, bulge, mat, n_seg, z_wave=0.0):
        bm = bmesh.new()
        prof = [(-0.50, 0.0), (-0.36, bulge * 0.72), (-0.16, bulge), (0.16, bulge), (0.36, bulge * 0.72), (0.50, 0.0)]
        rings = []
        for s_idx in range(n_seg):
            u = s_idx / n_seg
            theta = 0.5 * math.pi + u * 2.0 * math.pi
            zc = z_c + math.sin(u * 4.0 * math.pi) * z_wave
            hit = sample_glass(bvh, glass_obj, theta, zc)
            rad = Vector((hit.x, hit.y, 0.0))
            rad = rad.normalized() if rad.length > 1e-6 else Vector((math.cos(theta), math.sin(theta), 0.0))
            rings.append([bm.verts.new(hit + Vector((0, 0, pv * height)) + rad * (off_r + pr)) for pv, pr in prof])
        np_ = len(prof)
        for s_idx in range(n_seg):
            sn = (s_idx + 1) % n_seg
            for p_idx in range(np_):
                pn = (p_idx + 1) % np_
                f = bm.faces.new((rings[s_idx][p_idx], rings[sn][p_idx], rings[sn][pn], rings[s_idx][pn]))
                f.smooth = True
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        assign_box_uvs(bm)
        mesh = bpy.data.meshes.new(name + "_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(mat)
        col.objects.link(obj)
        return obj

    def create_rib(col, name, glass_obj, bvh, theta, z_bot, z_top, half_w_rad, thickness, off_r, mat, n_steps):
        bm = bmesh.new()
        rings = []
        for i in range(n_steps + 1):
            t = i / n_steps
            z = z_bot + (z_top - z_bot) * t
            w_scale = 0.72 + 0.28 * math.sin(t * math.pi)
            hit = sample_glass(bvh, glass_obj, theta, z)
            rad = Vector((hit.x, hit.y, 0.0))
            rad = rad.normalized() if rad.length > 1e-6 else Vector((math.cos(theta), math.sin(theta), 0.0))
            tan = Vector((-rad.y, rad.x, 0.0))
            w_m = max(0.0012, hit.xy.length * half_w_rad * w_scale)
            pts = [
                hit - tan * w_m + rad * off_r,
                hit - tan * (w_m * 0.72) + rad * (off_r + thickness),
                hit + tan * (w_m * 0.72) + rad * (off_r + thickness),
                hit + tan * w_m + rad * off_r,
            ]
            rings.append([bm.verts.new(p) for p in pts])
        for i in range(n_steps):
            for k in range(4):
                kn = (k + 1) % 4
                f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
                f.smooth = True
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        assign_box_uvs(bm)
        mesh = bpy.data.meshes.new(name + "_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        obj.data.materials.append(mat)
        col.objects.link(obj)
        return obj

    def create_rivets(col, prefix, glass_obj, bvh, z_list, angles_deg, mat, radius, off_r, segs):
        bm = bmesh.new()
        for z in z_list:
            for deg in angles_deg:
                theta = 1.5 * math.pi + math.radians(deg)
                hit = sample_glass(bvh, glass_obj, theta, z)
                rad = Vector((hit.x, hit.y, 0.0)).normalized()
                rot = Vector((0, 0, 1)).rotation_difference(rad).to_matrix().to_4x4()
                res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=max(4, segs // 2), radius=radius)
                bmesh.ops.transform(bm, matrix=Matrix.Translation(hit + rad * off_r) @ rot @ Matrix.Diagonal((1.0, 1.0, 0.55, 1.0)), verts=res["verts"])
        for f in bm.faces:
            f.smooth = True
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        assign_box_uvs(bm)
        mesh = bpy.data.meshes.new(prefix + "_Mesh")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(prefix, mesh)
        obj.data.materials.append(mat)
        col.objects.link(obj)
        return obj

    def create_wax_seal(col, prefix, glass_obj, bvh, z_pos, wax_mat, gold_mat, segs):
        theta = 1.5 * math.pi
        hit = sample_glass(bvh, glass_obj, theta, z_pos)
        rad = Vector((hit.x, hit.y, 0.0)).normalized()
        center = hit + rad * 0.0022
        rot = Vector((0, 0, 1)).rotation_difference(rad).to_matrix().to_4x4()

        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=segs, radius1=0.0072, radius2=0.0066, depth=0.0028)
        for v in bm.verts:
            r = math.hypot(v.co.x, v.co.y)
            ang = math.atan2(v.co.y, v.co.x)
            if r > 0.004:
                wob = 1.0 + 0.065 * math.sin(ang * 5.0 + 0.7) + 0.04 * math.cos(ang * 9.0)
                v.co.x *= wob
                v.co.y *= wob
            if v.co.z > 0.0005 and r < 0.0045:
                v.co.z -= 0.0007
        bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot, verts=bm.verts)
        for f in bm.faces:
            f.smooth = True
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        assign_box_uvs(bm)
        m1 = bpy.data.meshes.new(prefix + "_Disc_Mesh")
        bm.to_mesh(m1)
        bm.free()
        o1 = bpy.data.objects.new(prefix + "_Disc", m1)
        o1.data.materials.append(wax_mat)
        col.objects.link(o1)

        bm2 = bmesh.new()
        bmesh.ops.create_icosphere(bm2, subdivisions=2 if segs >= 24 else 1, radius=0.0024)
        bmesh.ops.transform(bm2, matrix=Matrix.Translation(center + rad * 0.0012) @ rot @ Matrix.Diagonal((1.0, 1.0, 0.45, 1.0)), verts=bm2.verts)
        for f in bm2.faces:
            f.smooth = True
        bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
        assign_box_uvs(bm2)
        m2 = bpy.data.meshes.new(prefix + "_Stud_Mesh")
        bm2.to_mesh(m2)
        bm2.free()
        o2 = bpy.data.objects.new(prefix + "_Stud", m2)
        o2.data.materials.append(gold_mat)
        col.objects.link(o2)
        return [o1, o2]

    def add_tier_details_to_collection(col, suffix, hw_style, z_min, z_max, mats, lod_level):
        """lod_level: -1=Authoring_High, 0=LOD0, 1=LOD1, 2=LOD2"""
        # Find Bottle_Glass in this collection
        glass_obj = next((o for o in col.objects if o.type == "MESH" and o.name.startswith("Bottle_Glass")), None)
        if glass_obj is None:
            raise RuntimeError(f"Bottle_Glass not found in {col.name}")

        # Temporarily unhide collection so evaluated depsgraph builds valid BVH!
        prev_hv = col.hide_viewport
        col.hide_viewport = False
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        bvh = BVHTree.FromObject(glass_obj, deps)

        n_seg = {-1: 96, 0: 48, 1: 28, 2: 16}[lod_level]
        n_rows = {-1: 14, 0: 6, 1: 3, 2: 1}[lod_level]
        rib_steps = {-1: 32, 0: 16, 1: 8, 2: 4}[lod_level]
        rivet_seg = {-1: 12, 0: 8, 1: 6, 2: 0}[lod_level]
        wax_seg = {-1: 32, 0: 20, 1: 12, 2: 8}[lod_level]

        added = []
        added.append(create_waistband(col, f"Waist_Label{suffix}", glass_obj, bvh, z_min, z_max, 0.0008, mats["Label"], n_seg, n_rows))

        if hw_style == "tier1_twine":
            added.append(create_ring(col, f"Twine_Top1{suffix}", glass_obj, bvh, z_max + 0.0014, 0.0022, 0.0004, 0.0012, mats["Twine"], n_seg, z_wave=0.0003))
            if lod_level <= 1:
                added.append(create_ring(col, f"Twine_Top2{suffix}", glass_obj, bvh, z_max + 0.0036, 0.0020, 0.0004, 0.0011, mats["Twine"], n_seg, z_wave=-0.0003))
            added.append(create_ring(col, f"Twine_Bot1{suffix}", glass_obj, bvh, z_min - 0.0014, 0.0022, 0.0004, 0.0012, mats["Twine"], n_seg, z_wave=-0.00025))
        elif hw_style == "tier2_bronze":
            added.append(create_ring(col, f"Hoop_Top{suffix}", glass_obj, bvh, z_max + 0.0015, 0.0044, 0.0005, 0.0017, mats["Trim"], n_seg))
            added.append(create_ring(col, f"Hoop_Bot{suffix}", glass_obj, bvh, z_min - 0.0015, 0.0044, 0.0005, 0.0017, mats["Trim"], n_seg))
            if rivet_seg > 0:
                added.append(create_rivets(col, f"Trim_Rivets{suffix}", glass_obj, bvh, [z_min + 0.005, z_max - 0.005], [-38, 38], mats["Trim"], 0.0015, 0.0017, rivet_seg))
        elif hw_style == "tier3_silver":
            added.append(create_ring(col, f"Silver_Hoop_Top{suffix}", glass_obj, bvh, z_max + 0.0016, 0.0052, 0.0006, 0.0020, mats["Silver"], n_seg))
            added.append(create_ring(col, f"Silver_Hoop_Bot{suffix}", glass_obj, bvh, z_min - 0.0016, 0.0052, 0.0006, 0.0020, mats["Silver"], n_seg))
            for k, deg in enumerate([45, 135, 225, 315]):
                added.append(create_rib(col, f"Silver_Rib_{k}{suffix}", glass_obj, bvh, math.radians(deg), 0.007, 0.132, 0.055, 0.0018, 0.0004, mats["Silver"], rib_steps))
            if rivet_seg > 0:
                added.append(create_rivets(col, f"Silver_Rivets{suffix}", glass_obj, bvh, [z_min + 0.004, z_max - 0.004], [-34, 34], mats["Silver"], 0.0016, 0.0019, rivet_seg))
        elif hw_style == "elixir_silver":
            # Remap Special's Brass neck/heel/cap -> Silver on Purify!
            for o in col.objects:
                if o.type == "MESH":
                    for i, m in enumerate(o.data.materials):
                        if m and m.name == "Brass":
                            o.data.materials[i] = mats["Silver"]
            added.append(create_ring(col, f"Purify_Hoop_Top{suffix}", glass_obj, bvh, z_max + 0.0016, 0.0048, 0.0006, 0.0019, mats["Silver"], n_seg))
            added.append(create_ring(col, f"Purify_Hoop_Bot{suffix}", glass_obj, bvh, z_min - 0.0016, 0.0048, 0.0006, 0.0019, mats["Silver"], n_seg))
            for k, deg in enumerate([0, 180]):
                added.append(create_rib(col, f"Purify_Rib_{k}{suffix}", glass_obj, bvh, math.radians(deg), 0.008, 0.145, 0.050, 0.0016, 0.0004, mats["Silver"], rib_steps))
        elif hw_style == "tier4_gold":
            added.append(create_ring(col, f"Gold_Hoop_Top{suffix}", glass_obj, bvh, z_max + 0.0018, 0.0064, 0.0006, 0.0025, mats["Brass"], n_seg))
            added.append(create_ring(col, f"Gold_Hoop_Bot{suffix}", glass_obj, bvh, z_min - 0.0018, 0.0064, 0.0006, 0.0025, mats["Brass"], n_seg))
            added.append(create_ring(col, f"Gold_Shoulder{suffix}", glass_obj, bvh, 0.132, 0.0042, 0.0004, 0.0019, mats["Brass"], n_seg))
            for k, deg in enumerate([0, 180]):
                added.append(create_rib(col, f"Gold_SideRib_{k}{suffix}", glass_obj, bvh, math.radians(deg), 0.006, 0.161, 0.072, 0.0025, 0.0004, mats["Brass"], rib_steps))
            if lod_level <= 1:
                for k, deg in enumerate([52, 128, 232, 308]):
                    added.append(create_rib(col, f"Gold_UpBut_{k}{suffix}", glass_obj, bvh, math.radians(deg), z_max + 0.001, 0.132, 0.044, 0.0016, 0.0004, mats["Brass"], max(6, rib_steps // 2)))
                    added.append(create_rib(col, f"Gold_LoBut_{k}{suffix}", glass_obj, bvh, math.radians(deg), 0.006, z_min - 0.001, 0.044, 0.0016, 0.0004, mats["Brass"], max(6, rib_steps // 2)))
            added.extend(create_wax_seal(col, f"Wax_Seal{suffix}", glass_obj, bvh, z_min - 0.002, mats["Wax"], mats["Brass"], wax_seg))

        for o in added:
            o["part"] = "Shell"
        col.hide_viewport = prev_hv
        return added

    def select_objs(objects):
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]

    def evaluated_copy_join(objects, name):
        copies = []
        deps = bpy.context.evaluated_depsgraph_get()
        for obj in objects:
            mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), depsgraph=deps)
            copy = bpy.data.objects.new(name, mesh)
            bpy.context.scene.collection.objects.link(copy)
            copies.append(copy)
        select_objs(copies)
        if len(copies) > 1:
            bpy.ops.object.join()
        res = bpy.context.object
        res.name = name
        # Eliminate any >4-gon N-gon faces (e.g. V1 bottle caps or wax disc) so FBX exports crisp MikkTSpace tangents!
        bm_fix = bmesh.new()
        bm_fix.from_mesh(res.data)
        ngons = [f for f in bm_fix.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm_fix, faces=ngons)
            bm_fix.to_mesh(res.data)
            res.data.update()
        bm_fix.free()
        return res

    def collision_for(obj):
        mesh = bpy.data.meshes.new("CollisionHull")
        bm = bmesh.new()
        verts = [v.co.copy() for v in obj.data.vertices]
        zlo = min(v.z for v in verts)
        zhi = max(v.z for v in verts)
        for z in np.linspace(zlo, zhi, 8):
            nearby = [v for v in verts if abs(v.z - z) < max((zhi - zlo) / 12.0, 0.002)]
            if not nearby:
                continue
            rx = max(abs(v.x) for v in nearby)
            ry = max(abs(v.y) for v in nearby)
            for i in range(12):
                a = i * math.tau / 12.0
                bm.verts.new((rx * math.cos(a), ry * math.sin(a), z))
        res = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
        unused = [v for v in res.get("geom_interior", []) + res.get("geom_unused", []) if isinstance(v, bmesh.types.BMVert) and v.is_valid]
        if unused:
            bmesh.ops.delete(bm, geom=list(set(unused)), context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        hull = bpy.data.objects.new("UCX_" + obj.name + "_00", mesh)
        bpy.context.scene.collection.objects.link(hull)
        hull.hide_render = True
        return hull

    def classify_part(obj):
        p = obj.get("part")
        if p in ("Shell", "Liquid", "Stopper"):
            return p
        nm = obj.name
        if nm.startswith("Liquid_"):
            return "Liquid"
        if nm.startswith("Natural_Cork") or nm.startswith("Stopper_"):
            return "Stopper"
        return "Shell"

    manifest = {"revision": "V2_WaistBand_20261220", "ue_folder": "/Game/Items/Consumables/PotionTiersV1", "tiers": {}}

    for tier_name, src_blend, hw_style, z_min, z_max, def_label_key, export_all_parts in MESH_TIERS:
        bpy.ops.wm.open_mainfile(filepath=str(SRC_V1_DIR / src_blend))
        bpy.context.preferences.filepaths.save_version = 0

        mats = {
            "Label": make_label_mat(def_label_key),
            "Twine": get_or_make_mat("Twine", (0.38, 0.28, 0.16), 0.88, 0.0),
            "Trim":  get_or_make_mat("Trim",  (0.56, 0.39, 0.21), 0.24, 1.0),
            "Silver": get_or_make_mat("Silver", (0.80, 0.84, 0.90), 0.16, 1.0),
            "Brass": get_or_make_mat("Brass", (0.82, 0.58, 0.18), 0.18, 1.0),
            "Wax":   get_or_make_mat("Wax",   (0.48, 0.04, 0.05), 0.34, 0.0),
        }

        col_specs = [
            ("Authoring_High", "",     -1),
            ("Game_LOD0",      "_L0",   0),
            ("Game_LOD1",      "_L1",   1),
            ("Game_LOD2",      "_L2",   2),
        ]
        for col_name, sfx, lod_lv in col_specs:
            col = bpy.data.collections.get(col_name)
            if col is None:
                raise RuntimeError(f"Missing collection {col_name} in {src_blend}")
            add_tier_details_to_collection(col, sfx, hw_style, z_min, z_max, mats, lod_lv)

        # Save formal editable V2 blend to F-drive SourceAssets
        blend_out = OUT_ROOT / f"Potion_{tier_name}_V2_editable.blend"
        for col in bpy.data.collections:
            col.hide_viewport = col.name not in ("Authoring_High", "Animation_Anchors")
            col.hide_render = col.name != "Authoring_High"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

        # Export FBX LodGroups for UE5
        parts_to_export = ["Shell", "Liquid", "Stopper", "Closed"] if export_all_parts else ["Shell", "Closed"]
        lod_objs = {p: [] for p in parts_to_export}
        lod_tris = {p: [] for p in parts_to_export}
        lod_mats = {}

        for lod_i in (0, 1, 2):
            col = bpy.data.collections[f"Game_LOD{lod_i}"]
            col.hide_viewport = False
            bpy.context.view_layer.update()
            grouped = {"Shell": [], "Liquid": [], "Stopper": []}
            for o in col.objects:
                if o.type == "MESH":
                    grouped[classify_part(o)].append(o)
            grouped["Closed"] = grouped["Shell"] + grouped["Liquid"] + grouped["Stopper"]

            for part in parts_to_export:
                base = f"SM_Potion_{tier_name}_{part}"
                joined = evaluated_copy_join(grouped[part], f"{base}_LOD{lod_i}")
                joined.data.calc_loop_triangles()
                lod_objs[part].append(joined)
                lod_tris[part].append(len(joined.data.loop_triangles))
                if lod_i == 0:
                    lod_mats[part] = [m.name for m in joined.data.materials]
            col.hide_viewport = True

        tier_entry = {"blend": str(blend_out), "parts": {}}
        for part in parts_to_export:
            base = f"SM_Potion_{tier_name}_{part}"
            group = bpy.data.objects.new(base, None)
            bpy.context.scene.collection.objects.link(group)
            group["fbx_type"] = "LodGroup"
            for o in lod_objs[part]:
                o.parent = group
            hull = collision_for(lod_objs[part][0]) if part != "Liquid" else None
            select_objs(lod_objs[part] + [group] + ([hull] if hull else []))
            fbx_path = OUT_EXPORT / f"{base}_LODs.fbx"
            bpy.ops.export_scene.fbx(
                filepath=str(fbx_path),
                use_selection=True,
                object_types={"MESH", "EMPTY"},
                add_leaf_bones=False,
                bake_anim=False,
                mesh_smooth_type="FACE",
                axis_forward="-Y",
                axis_up="Z",
                use_tspace=True,
            )
            tier_entry["parts"][part] = {
                "name": base,
                "file": str(fbx_path),
                "lods_tris": lod_tris[part],
                "materials": lod_mats[part],
                "collision": bool(hull),
            }
            for o in lod_objs[part] + [group] + ([hull] if hull else []):
                bpy.data.objects.remove(o, do_unlink=True)

        manifest["tiers"][tier_name] = tier_entry
        print(f"AUTHORED_TIER {tier_name}: " + ", ".join(f"{p}={tier_entry['parts'][p]['lods_tris']}" for p in parts_to_export), flush=True)

    (OUT_ROOT / "manifest_v2.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("ALL_5_TIERS_AUTHORED=1", flush=True)


def main():
    mode = "all"
    for i, a in enumerate(sys.argv):
        if a == "--mode" and i + 1 < len(sys.argv):
            mode = sys.argv[i + 1]
    if mode in ("all", "textures"):
        build_all_textures()
    if mode in ("all", "meshes"):
        build_all_meshes()


if __name__ == "__main__":
    main()
