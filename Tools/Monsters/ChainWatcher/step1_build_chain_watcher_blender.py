"""
Step 1 (V2.0): ChainWatcher (锁链观者 / 眼球提灯巨汉) Blender 5.1 Master Build Pipeline
======================================================================================
V2.0 Major Upgrades (addressing user visual QA):
  1. HERO-SCALE AAA GOTHIC LANTERNS (Much Larger & 10x Higher Craftsmanship):
     - Enlarged from small 21.8cm cages -> imposing 27.6cm wide x 42.5cm tall gothic street lanterns
       proportioned faithfully for a towering 290 cm giant brute!
     - Replaces crude low-poly V1 LanternHusk cage with a freshly forged, multi-tiered AAA gothic
       wrought-iron cage built with crisp chamfers & bevels:
         * Double-tiered concave hexagonal pagoda roof with 6 beveled hip ridges, curled corner
           gargoyle scroll eaves, pierced gothic cornice frieze, stepped iron crown & forged bail eye
         * 6 fluted/chamfered hexagonal corner posts with riveted collar bands & 3D bolt heads
         * Pointed gothic lancet arch tracery framing all 6 cracked smoked glass panes
         * Sculpted S-curve forged outer iron guard ribs with riveted bracket clasps
         * Ornate beveled hexagonal recessed base frame, concave ogive chalice bowl & fluted drop finial
     - Preserves LanternHusk's iconic pale-olive severed corpse hand (higher detail ~2,800 tris)
       clutching a sharp faceted luminous icy-cyan arcane crystal cluster inside every lantern!
     - Generates a dedicated 2K procedural hammered-iron & metallic-edge-wear PBR map set
       (`T_ChainWatcher_LanternIron_{BC,N,ORM}.png`) so ironwork matches the 4K sculpted giant!
  2. TRUE XPBD GRAVITY + RIGID-BODY CONTACT PHYSICS EQUILIBRIUM (Zero Floating!):
     - Instead of manually placing lanterns splayed out in mid-air at artificial 45 deg cones, runs
       a real damped 3D gravity + taut-chain length + lantern-to-lantern rigid-body contact +
       right-leg collision XPBD physics solver (450 iterations):
         * All 8 IDENTICAL equal-sized heavy iron lanterns settle tightly into a natural heavy
           clanking bunch directly under gravity beneath the giant's right fist!
         * Every lantern tilts naturally (pitch/roll) along its real taut chain tension vector!
         * All 8 forged heavy 3D chains (10-sided beveled hammered links) pull DEAD STRAIGHT & TAUT
           from a heavy forged master shackle gripped tightly through his clenched right fist directly
           into each lantern's top bail eye (zero mid-air outward bowing, zero floating)!
  3. FULL 53-BONE UE 5.8 / MOTIONBRICKS RIG + ZERO-WARNING 3-TIER LOD FBX + 8-PANEL CYCLES QA.

Usage:
  blender --background --python D:/FPS3D/FPSGAME/Tools/Monsters/ChainWatcher/step1_build_chain_watcher_blender.py
  python D:/FPS3D/FPSGAME/Tools/Monsters/ChainWatcher/step1_build_chain_watcher_blender.py --stitch
"""

import json
import math
import os
import shutil
import sys
from pathlib import Path

REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/ChainWatcher/V2_2_GrapeCluster6")


def stitch_8panel_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont

    panels = [
        ("p1_front_scale290.png", "1. Front Hero (290 cm vs 180 cm) — 3-2-1 Grape Silhouette"),
        ("p2_front34_hero.png",   "2. Front 3/4 Hero — 6x Large Equal AAA Gothic Lanterns"),
        ("p3_back_hero.png",      "3. Back View — Clean Tapered Cluster & Leg Separation"),
        ("p4_side_right.png",     "4. Right Side — Steep Taut Chains & Zero Bulging"),
        ("p5_macro_fist_shin.png","5. Macro: Fist Shackle, Longer Chains & 3-2-1 Harmony"),
        ("p6_macro_8lanterns.png","6. Macro: 6x AAA Gothic Lanterns — Non-Stacked Spacing"),
        ("p7_macro_eyeball.png",  "7. Macro: Wet Glossy Eyeball, Surgical Clamps & Cowl"),
        ("p8_pose_chain_swing.png","8. Live Rig Test: Heavy Stride + 6-Chain Pendulum Swing"),
    ]
    pw, ph = 900, 900
    cols, rows = 4, 2
    hdr = 56
    sheet = Image.new("RGB", (cols * pw, rows * ph + hdr), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    try:
        ft = ImageFont.truetype("arialbd.ttf", 27)
        fl_font = ImageFont.truetype("arialbd.ttf", 19)
    except Exception:
        ft = fl_font = ImageFont.load_default()
    draw.text(
        (24, 13),
        "ChainWatcher V2.2 — 290 cm Giant + 6x Large AAA Gothic Lanterns (3-2-1 Harmonious Grape Cluster) + Longer Taut Chains + 47-Bone Rig",
        fill=(235, 240, 248), font=ft,
    )
    for idx, (fn, lbl) in enumerate(panels):
        p = REV_DIR / fn
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        cx = (idx % cols) * pw
        cy = hdr + (idx // cols) * ph
        sheet.paste(im, (cx, cy))
        draw.rectangle([cx, cy, cx + pw, cy + 38], fill=(12, 14, 18))
        draw.text((cx + 14, cy + 8), lbl, fill=(225, 234, 244), font=fl_font)
        draw.rectangle([cx, cy, cx + pw - 1, cy + ph - 1], outline=(50, 58, 68), width=2)

    out_sheet = REV_DIR / "Sheet_ChainWatcher_V2_2_BlenderQA.png"
    sheet.save(out_sheet)
    print(f"[QA] Stitched 8-panel V2.2 Cycles sheet -> {out_sheet}", flush=True)


if "--stitch" in sys.argv:
    stitch_8panel_qa_sheet()
    sys.exit(0)

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.kdtree import KDTree

# ==============================================================================
# PATHS & CONSTANTS
# ==============================================================================
RAW_GLB = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Raw/Meshy_AI_The_Watcher_of_Chains_20261216_texture_remesh_quad.glb")
RAW_TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/Raw/ExtractedTextures")
LANTERN_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V3_ScratchRobe/LanternHusk_Master_V3.blend")
LH_V1_TEX = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/LanternHusk/V1_WitchRobeBase/Textures")

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher")
TEX_OUT = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Exports"
PROD_DIR = Path(r"F:/FPSGAMEData/ArtProduction/ChainWatcher/V2_2_GrapeCluster6")

TARGET_HEIGHT_M = 2.900         # Exact 290.0 cm towering colossal brute
LANTERN_COUNT = 6               # 6 strictly 100% EQUAL-SIZED large AAA lanterns in 3-2-1 grape cluster!
BODY_LOD0_TRIS_TARGET = 62000   # Crisp hero body LOD0 budget


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smoothstep(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ==============================================================================
# TEXTURE PREP (BODY 4K + DEDICATED 2K HAMMERED GOTHIC IRON PBR)
# ==============================================================================
def prepare_textures():
    """Prepare 4K Body BC/N/ORM + crisp 2K hammered dark wrought-iron PBR maps for AAA lanterns."""
    TEX_OUT.mkdir(parents=True, exist_ok=True)
    src_bc = RAW_TEX_DIR / "texture_0.png"
    src_n = RAW_TEX_DIR / "normal.png"
    src_mr = RAW_TEX_DIR / "texture_0_metallic_roughness.png"

    out_bc = TEX_OUT / "T_ChainWatcher_Body_BC.png"
    out_n = TEX_OUT / "T_ChainWatcher_Body_N.png"
    out_orm = TEX_OUT / "T_ChainWatcher_Body_ORM.png"

    if src_bc.exists() and not out_bc.exists():
        shutil.copy2(src_bc, out_bc)
    if src_n.exists() and not out_n.exists():
        shutil.copy2(src_n, out_n)
    if src_mr.exists() and not out_orm.exists():
        img_mr = bpy.data.images.load(str(src_mr), check_existing=False)
        w, h = img_mr.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img_mr.pixels.foreach_get(px)
        px = px.reshape((h, w, 4))
        px[:, :, 0] = 1.0
        px[:, :, 3] = 1.0
        img_orm = bpy.data.images.new("TMP_ORM", width=w, height=h, alpha=False)
        img_orm.colorspace_settings.name = "Non-Color"
        img_orm.pixels.foreach_set(px.ravel())
        img_orm.filepath_raw = str(out_orm)
        img_orm.file_format = "PNG"
        img_orm.save()
        bpy.data.images.remove(img_orm)
        bpy.data.images.remove(img_mr)

    # Synthesize crisp tileable 1024x1024 hammered blackened gothic wrought-iron PBR (BC/N/ORM)
    # with fine forged hammer-dimples, aged iron patina, subtle dark rust pits, and cold specular variation!
    iron_bc = TEX_OUT / "T_ChainWatcher_LanternIron_BC.png"
    iron_n = TEX_OUT / "T_ChainWatcher_LanternIron_N.png"
    iron_orm = TEX_OUT / "T_ChainWatcher_LanternIron_ORM.png"
    if not (iron_bc.exists() and iron_n.exists() and iron_orm.exists()):
        S = 1024
        rng = np.random.default_rng(20261216)

        def tileable_fbm(size, octaves):
            acc = np.zeros((size, size), dtype=np.float32)
            amp = 1.0
            norm = 0.0
            for freq in octaves:
                g = rng.random((freq, freq), dtype=np.float32)
                # Periodic bilinear upsample
                ys = (np.arange(size, dtype=np.float32) / size) * freq
                xs = (np.arange(size, dtype=np.float32) / size) * freq
                y0 = np.floor(ys).astype(np.int32) % freq
                x0 = np.floor(xs).astype(np.int32) % freq
                y1 = (y0 + 1) % freq
                x1 = (x0 + 1) % freq
                fy = (ys - np.floor(ys))
                fx = (xs - np.floor(xs))
                fy = fy * fy * (3.0 - 2.0 * fy)
                fx = fx * fx * (3.0 - 2.0 * fx)
                v00 = g[y0[:, None], x0[None, :]]
                v10 = g[y0[:, None], x1[None, :]]
                v01 = g[y1[:, None], x0[None, :]]
                v11 = g[y1[:, None], x1[None, :]]
                interp = (v00 * (1 - fx[None, :]) + v10 * fx[None, :]) * (1 - fy[:, None]) + \
                         (v01 * (1 - fx[None, :]) + v11 * fx[None, :]) * fy[:, None]
                acc += interp * amp
                norm += amp
                amp *= 0.52
            return acc / norm

        # Hammered pits (sharp cellular-like dimples via squared high-freq fbm) + fine forge grain
        macro = tileable_fbm(S, [4, 8, 16])
        hammer = tileable_fbm(S, [16, 32, 64])
        micro = tileable_fbm(S, [64, 128, 256])
        pits = np.clip((hammer - 0.38) / 0.45, 0.0, 1.0)
        height = 0.45 * macro + 0.35 * (pits ** 1.6) + 0.20 * micro

        # Dark aged forged wrought-iron BaseColor: deep charcoal iron + subtle burnt-umber rust in pits + silvered high spots
        rust_mask = np.clip((0.46 - macro) * 3.2, 0.0, 1.0) * np.clip((0.52 - pits) * 2.5, 0.0, 1.0)
        wear_mask = np.clip((height - 0.62) * 3.0, 0.0, 1.0)

        r = 0.105 + 0.095 * wear_mask + 0.065 * rust_mask - 0.035 * (1.0 - pits)
        g = 0.112 + 0.102 * wear_mask + 0.028 * rust_mask - 0.035 * (1.0 - pits)
        b = 0.125 + 0.115 * wear_mask - 0.015 * rust_mask - 0.032 * (1.0 - pits)
        bc_rgb = np.stack([np.clip(r, 0.03, 0.38), np.clip(g, 0.03, 0.40), np.clip(b, 0.03, 0.44)], axis=-1)

        # Crisp tangent-space normal from height via periodic central difference
        dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 6.5
        dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 6.5
        nz = np.ones_like(dx)
        nlen = np.sqrt(dx * dx + dy * dy + nz * nz)
        n_rgb = np.stack([(-dx / nlen) * 0.5 + 0.5, (-dy / nlen) * 0.5 + 0.5, (nz / nlen) * 0.5 + 0.5], axis=-1)

        # ORM: R=AO (pit occlusion), G=Roughness (0.34 worn metal -> 0.78 rusted pits), B=Metallic (0.90 iron -> 0.45 rust)
        ao = np.clip(0.58 + 0.42 * pits, 0.35, 1.0)
        rough = np.clip(0.50 - 0.18 * wear_mask + 0.32 * rust_mask + 0.10 * (1.0 - micro), 0.24, 0.86)
        metal = np.clip(0.92 - 0.52 * rust_mask - 0.08 * (1.0 - pits), 0.25, 0.96)
        orm_rgb = np.stack([ao, rough, metal], axis=-1)

        def save_np_img(arr_rgb, path, cs):
            im = bpy.data.images.new("TMP_SYN", width=S, height=S, alpha=False)
            im.colorspace_settings.name = cs
            rgba = np.concatenate([arr_rgb, np.ones((S, S, 1), dtype=np.float32)], axis=-1)
            im.pixels.foreach_set(rgba.ravel())
            im.filepath_raw = str(path)
            im.file_format = "PNG"
            im.save()
            bpy.data.images.remove(im)

        save_np_img(bc_rgb, iron_bc, "sRGB")
        save_np_img(n_rgb, iron_n, "Non-Color")
        save_np_img(orm_rgb, iron_orm, "Non-Color")
        print(f"[Tex] Synthesized crisp 1K hammered forged-iron PBR -> {TEX_OUT}", flush=True)

    return out_bc, out_n, out_orm, iron_bc, iron_n, iron_orm


def build_pbr_mat(name, bc_path, n_path, orm_path, emissive_path=None, emissive_strength=0.0,
                  roughness_mult=1.0, normal_strength=1.0, coat_weight=0.0, coat_roughness=0.1,
                  emissive_tint=None, alpha_blend=False, use_edge_wear_vcol=False):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_img(p, colorspace="sRGB"):
        p_str = str(p)
        for im in bpy.data.images:
            if os.path.normcase(im.filepath) == os.path.normcase(p_str):
                im.colorspace_settings.name = colorspace
                return im
        im = bpy.data.images.load(p_str, check_existing=True)
        im.colorspace_settings.name = colorspace
        return im

    tex_bc = None
    if bc_path and Path(bc_path).exists():
        tex_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_bc.image = load_img(bc_path, "sRGB")
        if use_edge_wear_vcol:
            # Blend subtle cold gunmetal edge wear from baked vertex color R (AO/curvature)
            vcol = nt.nodes.new("ShaderNodeVertexColor")
            vcol.layer_name = "EdgeWear"
            sep_vc = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(vcol.outputs["Color"], sep_vc.inputs["Color"])
            mix_bc = nt.nodes.new("ShaderNodeMix")
            mix_bc.data_type = "RGBA"
            mix_bc.inputs["B"].default_value = (0.34, 0.39, 0.44, 1.0)  # cold forged steel edge highlight
            nt.links.new(sep_vc.outputs["Red"], mix_bc.inputs["Factor"])
            nt.links.new(tex_bc.outputs["Color"], mix_bc.inputs["A"])
            # Multiply crevice AO (Green channel)
            mix_ao = nt.nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 0.72
            nt.links.new(mix_bc.outputs["Result"], mix_ao.inputs["A"])
            nt.links.new(sep_vc.outputs["Green"], mix_ao.inputs["B"])
            nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])

    if n_path and Path(n_path).exists():
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = load_img(n_path, "Non-Color")
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if orm_path and Path(orm_path).exists():
        tex_orm = nt.nodes.new("ShaderNodeTexImage")
        tex_orm.image = load_img(orm_path, "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
        if abs(roughness_mult - 1.0) > 1e-3:
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.use_clamp = True
            mul.inputs[1].default_value = roughness_mult
            nt.links.new(sep.outputs["Green"], mul.inputs[0])
            nt.links.new(mul.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if alpha_blend:
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix_sh = nt.nodes.new("ShaderNodeMixShader")
        math_op = nt.nodes.new("ShaderNodeMath")
        math_op.operation = "MULTIPLY"
        math_op.use_clamp = True
        math_op.inputs[1].default_value = 0.24
        if tex_bc is not None:
            nt.links.new(tex_bc.outputs["Alpha"], math_op.inputs[0])
        else:
            math_op.inputs[0].default_value = 0.28
        bsdf.inputs["Alpha"].default_value = 1.0
        bsdf.inputs["Roughness"].default_value = 0.12
        bsdf.inputs["IOR"].default_value = 1.48
        bsdf.inputs["Specular IOR Level"].default_value = 0.72
        for lnk in list(out.inputs["Surface"].links):
            nt.links.remove(lnk)
        nt.links.new(math_op.outputs["Value"], mix_sh.inputs["Fac"])
        nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
        nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[2])
        nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness

    if emissive_path and Path(emissive_path).exists():
        tex_em = nt.nodes.new("ShaderNodeTexImage")
        tex_em.image = load_img(emissive_path, "sRGB")
        nt.links.new(tex_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emissive_strength
    elif emissive_tint is not None and emissive_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emissive_tint, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emissive_strength

    return mat


# ==============================================================================
# STAGE 1 & 2: IMPORT MESHY GLB, SCALE TO 2.90m, SURGICAL CUT & SHIN HEAL
# ==============================================================================
def import_and_surgically_clean_body(body_mat, eye_mat):
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(mesh_objs) >= 1, "No mesh found in raw GLB!"
    obj = mesh_objs[0]
    obj.name = "Mesh_ChainWatcher_Body"
    bpy.context.view_layer.update()

    for o in list(bpy.data.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world.copy()
    for v in bm.verts:
        v.co = mw @ v.co
    obj.matrix_world = Matrix.Identity(4)

    pre_verts = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    print(f"[Body] Welded UV-seam verts: {pre_verts} -> {len(bm.verts)}", flush=True)

    zmin = min(v.co.z for v in bm.verts)
    zmax = max(v.co.z for v in bm.verts)
    raw_h = zmax - zmin
    scale_f = TARGET_HEIGHT_M / raw_h
    for v in bm.verts:
        v.co = Vector((v.co.x * scale_f, v.co.y * scale_f, (v.co.z - zmin) * scale_f))

    head_pts = [v.co for v in bm.verts if v.co.z > 2.55]
    feet_pts = [v.co for v in bm.verts if v.co.z < 0.12]
    cx = (min(p.x for p in head_pts) + max(p.x for p in head_pts)) * 0.5
    cy = (min(p.y for p in feet_pts) + max(p.y for p in feet_pts)) * 0.5
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy

    # Measure clean leg cross-sections for collision envelope during XPBD physics
    leg_slices = {}
    for z_cm in range(10, 130, 2):
        z = z_cm / 100.0
        lpts = [v.co for v in bm.verts if 0.04 < v.co.x < 0.46 and abs(v.co.z - z) < 0.025]
        rpts_clean = [v.co for v in bm.verts if -0.28 < v.co.x < -0.05 and abs(v.co.z - z) < 0.025]
        if lpts:
            lx0, lx1 = min(p.x for p in lpts), max(p.x for p in lpts)
            ly0, ly1 = min(p.y for p in lpts), max(p.y for p in lpts)
            rx = max(0.055, (lx1 - lx0) * 0.5)
            ry = max(0.060, (ly1 - ly0) * 0.5)
            rcx = -(lx0 + lx1) * 0.5
            rcy = (ly0 + ly1) * 0.5
            if rpts_clean:
                r_inner_x = max(p.x for p in rpts_clean)
                r_back_y = max(p.y for p in rpts_clean)
                rcx = 0.5 * rcx + 0.5 * (r_inner_x - rx)
                rcy = 0.5 * rcy + 0.5 * (r_back_y - ry)
            leg_slices[z_cm] = (rcx, rcy, rx, ry)

    # Surgical cut of fused Meshy lantern blob (foot Z < 0.205 100% untouched!)
    cut_faces = set()
    for f in bm.faces:
        c = f.calc_center_median()
        if c.x < -0.43 and 1.080 <= c.z <= 1.168:
            cut_faces.add(f)
            continue
        if 0.205 <= c.z <= 0.940:
            x_wall = -0.348 if c.z < 0.45 else (-0.358 if c.z < 0.70 else -0.370)
            y_front_shin = 0.025 - 0.16 * (c.z - 0.30)
            is_front_lantern_ridge = (0.22 <= c.z <= 0.68 and c.x < -0.275 and c.y < y_front_shin)
            if c.x < x_wall or is_front_lantern_ridge:
                cut_faces.add(f)

    bmesh.ops.delete(bm, geom=list(cut_faces), context="FACES")
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()

    # Connected component pruning -> keep ONLY giant body
    def keep_largest_island(bm_in):
        vis = set(); isls = []
        for v in bm_in.verts:
            if v.index in vis or not v.link_faces: continue
            st = [v]; vis.add(v.index); cp = []
            while st:
                cu = st.pop(); cp.append(cu)
                for e in cu.link_edges:
                    ov = e.other_vert(cu)
                    if ov.index not in vis:
                        vis.add(ov.index); st.append(ov)
            isls.append(cp)
        isls.sort(key=len, reverse=True)
        kill = [v for cp in isls[1:] for v in cp] + [v for v in bm_in.verts if not v.link_faces]
        if kill:
            bmesh.ops.delete(bm_in, geom=list(set(kill)), context="VERTS")
        bm_in.verts.ensure_lookup_table(); bm_in.edges.ensure_lookup_table(); bm_in.faces.ensure_lookup_table()

    keep_largest_island(bm)
    stray = [v for v in bm.verts if v.co.x < -0.40 and 0.205 <= v.co.z < 1.08]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context="VERTS")
        bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        keep_largest_island(bm)

    for _ in range(3):
        spiky = [f for f in bm.faces if sum(1 for e in f.edges if e.is_boundary) >= 2 and f.calc_center_median().x < -0.33 and 0.20 <= f.calc_center_median().z <= 1.20]
        if not spiky: break
        bmesh.ops.delete(bm, geom=spiky, context="FACES")
    orph = [v for v in bm.verts if not v.link_faces]
    if orph: bmesh.ops.delete(bm, geom=orph, context="VERTS")
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()

    # Watertight hole capping + clean inner-shin skin UV projection + smooth contour
    uv_layer = bm.loops.layers.uv.verify()
    clean_skin_uvs = []
    for v in bm.verts:
        if v.is_boundary: continue
        if (-0.25 <= v.co.x <= -0.17 and 0.18 <= v.co.z <= 0.96 and v.co.y < 0.08) or (-0.66 <= v.co.x <= -0.48 and 1.20 <= v.co.z <= 1.32):
            uvs = [lp[uv_layer].uv.copy() for lp in v.link_loops]
            if uvs:
                clean_skin_uvs.append((v.co.copy(), Vector((sum(u.x for u in uvs)/len(uvs), sum(u.y for u in uvs)/len(uvs)))))

    boundary_edges = [e for e in bm.edges if e.is_boundary]
    cap_faces = []
    if boundary_edges:
        res = bmesh.ops.holes_fill(bm, edges=boundary_edges, sides=0)
        cap_faces.extend([f for f in res.get("faces", []) if f.is_valid])
        rem_b = [e for e in bm.edges if e.is_boundary]
        if rem_b:
            res2 = bmesh.ops.contextual_create(bm, geom=rem_b)
            cap_faces.extend([f for f in res2.get("faces", []) if f.is_valid])
        cap_faces = [f for f in set(cap_faces) if f.is_valid]
        if cap_faces:
            tri = bmesh.ops.triangulate(bm, faces=cap_faces, quad_method="BEAUTY", ngon_method="BEAUTY")
            cap_faces = list(set([f for f in cap_faces if f.is_valid] + [f for f in tri.get("faces", []) if f.is_valid]))
            big = [f for f in cap_faces if f.is_valid and f.calc_area() > 0.00015]
            if big:
                pk = bmesh.ops.poke(bm, faces=big)
                cap_faces = list(set([f for f in cap_faces if f.is_valid] + [f for f in pk.get("faces", []) if f.is_valid]))
            shin_cap_verts = set()
            for f in cap_faces:
                if f.is_valid:
                    for v in f.verts:
                        if 0.21 <= v.co.z <= 0.72 and v.co.x < -0.25:
                            shin_cap_verts.add(v)
                            for e in v.link_edges:
                                ov = e.other_vert(v)
                                if 0.21 <= ov.co.z <= 0.72 and ov.co.x < -0.25:
                                    shin_cap_verts.add(ov)
            if shin_cap_verts:
                for _ in range(8):
                    bmesh.ops.smooth_vert(bm, verts=list(shin_cap_verts), factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            if clean_skin_uvs:
                kd = KDTree(len(clean_skin_uvs))
                for idx_k, (p_k, _) in enumerate(clean_skin_uvs):
                    kd.insert(p_k, idx_k)
                kd.balance()
                heal_faces = set(f for f in cap_faces if f.is_valid)
                for sv in shin_cap_verts:
                    for lf in sv.link_faces:
                        if lf.is_valid: heal_faces.add(lf)
                for f in heal_faces:
                    for lp in f.loops:
                        _, ni, _ = kd.find(lp.vert.co)
                        lp[uv_layer].uv = clean_skin_uvs[ni][1].copy()

    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    # Decimate body cleanly to ~62k hero tris
    cur_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur_tris > BODY_LOD0_TRIS_TARGET:
        mod = obj.modifiers.new("Decimate_LOD0", "DECIMATE")
        mod.ratio = clamp(BODY_LOD0_TRIS_TARGET / float(cur_tris), 0.25, 0.95)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)

    obj.data.materials.clear()
    obj.data.materials.append(body_mat)
    obj.data.materials.append(eye_mat)

    head_verts = [v.co for v in obj.data.vertices if v.co.z > 2.48]
    eye_min_y = min(p.y for p in head_verts)
    eye_front_pts = [p for p in head_verts if p.y < eye_min_y + 0.08]
    eye_center = Vector((
        sum(p.x for p in eye_front_pts) / max(1, len(eye_front_pts)),
        eye_min_y + 0.165,
        sum(p.z for p in eye_front_pts) / max(1, len(eye_front_pts)),
    ))
    for poly in obj.data.polygons:
        c = poly.center
        r_ap = math.hypot(c.x - eye_center.x, c.z - eye_center.z)
        poly.material_index = 1 if (c.y < eye_min_y + 0.105 and r_ap < 0.132 and poly.normal.y < -0.35) else 0
        poly.use_smooth = True

    # Measure exact clenched right fist palm center for master grip ring
    fist_pts = [v.co for v in obj.data.vertices if v.co.x < -0.46 and 1.16 <= v.co.z <= 1.34]
    grip_center = Vector((
        sum(p.x for p in fist_pts) / len(fist_pts),
        sum(p.y for p in fist_pts) / len(fist_pts),
        min(p.z for p in fist_pts) + 0.025,
    ))
    print(f"[Body] Clean 290cm body ready (tris={sum(len(p.vertices)-2 for p in obj.data.polygons)}), grip={tuple(round(c,3) for c in grip_center)}", flush=True)
    return obj, grip_center, eye_center, leg_slices


# ==============================================================================
# STAGE 3A: FORGE HERO-SCALE AAA GOTHIC STREET LANTERN TEMPLATE (~27.6 x 42.5 cm!)
# ==============================================================================
def add_swept_tube(bm, uv_layer, pts, radii, n_seg=8, closed_ends=True, flat_shade=False, uv_scale=4.0):
    """Sweep a smooth beveled polygonal tube along 3D polyline `pts` with per-point `radii`."""
    if len(pts) < 2:
        return []
    rings = []
    cum_len = 0.0
    prev_n1 = None
    for idx, p in enumerate(pts):
        if idx == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif idx == len(pts) - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[idx + 1] - pts[idx - 1]).normalized()
            if tang.length < 1e-6:
                tang = (pts[idx] - pts[idx - 1]).normalized()
        if idx > 0:
            cum_len += (pts[idx] - pts[idx - 1]).length

        if prev_n1 is None:
            up = Vector((0, 0, 1)) if abs(tang.z) < 0.85 else Vector((1, 0, 0))
            n1 = tang.cross(up).normalized()
        else:
            # Parallel transport frame (zero twist kink!)
            n1 = prev_n1 - tang * prev_n1.dot(tang)
            if n1.length < 1e-5:
                up = Vector((0, 0, 1)) if abs(tang.z) < 0.85 else Vector((1, 0, 0))
                n1 = tang.cross(up).normalized()
            else:
                n1.normalize()
        n2 = tang.cross(n1).normalized()
        prev_n1 = n1

        r = radii[idx]
        ring = []
        for s in range(n_seg):
            ang = (s / float(n_seg)) * math.tau + math.pi / n_seg
            v = bm.verts.new(p + (n1 * math.cos(ang) + n2 * math.sin(ang)) * r)
            ring.append(v)
        rings.append((ring, cum_len))

    created = []
    for i in range(len(rings) - 1):
        r0, l0 = rings[i]
        r1, l1 = rings[i + 1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.smooth = not flat_shade
                u0, u1 = s / float(n_seg), (s + 1) / float(n_seg)
                f.loops[0][uv_layer].uv = (u0, l0 * uv_scale)
                f.loops[1][uv_layer].uv = (u1, l0 * uv_scale)
                f.loops[2][uv_layer].uv = (u1, l1 * uv_scale)
                f.loops[3][uv_layer].uv = (u0, l1 * uv_scale)
                created.append(f)
            except ValueError:
                pass

    if closed_ends:
        # Triangulated end caps (strictly <= 4 verts so zero FBX warnings!)
        c0 = bm.verts.new(pts[0])
        c1 = bm.verts.new(pts[-1])
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            try:
                f0 = bm.faces.new((rings[0][0][sn], rings[0][0][s], c0))
                f0.smooth = False
                for lp in f0.loops: lp[uv_layer].uv = (0.5, 0.5)
                f1 = bm.faces.new((rings[-1][0][s], rings[-1][0][sn], c1))
                f1.smooth = False
                for lp in f1.loops: lp[uv_layer].uv = (0.5, 0.5)
                created.extend([f0, f1])
            except ValueError:
                pass
    return created


def add_lathe_hex(bm, uv_layer, profile_z_r, sides=6, phase=0.0, close_top=True, close_bot=True, smooth=False, uv_scale=4.0):
    """Build a crisp architectural hexagonal/polygonal revolved profile (pagoda roof, cornice, finial)."""
    rings = []
    v_acc = 0.0
    prev_zr = None
    for rz, rr in profile_z_r:
        if prev_zr is not None:
            v_acc += math.hypot(rz - prev_zr[0], rr - prev_zr[1])
        prev_zr = (rz, rr)
        ring = []
        for s in range(sides):
            ang = (s / float(sides)) * math.tau + phase
            ring.append(bm.verts.new((math.cos(ang) * rr, math.sin(ang) * rr, rz)))
        rings.append((ring, v_acc))

    for i in range(len(rings) - 1):
        r0, v0 = rings[i]
        r1, v1 = rings[i + 1]
        for s in range(sides):
            sn = (s + 1) % sides
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.smooth = smooth
                u0, u1 = s / float(sides), (s + 1) / float(sides)
                f.loops[0][uv_layer].uv = (u0, v0 * uv_scale)
                f.loops[1][uv_layer].uv = (u1, v0 * uv_scale)
                f.loops[2][uv_layer].uv = (u1, v1 * uv_scale)
                f.loops[3][uv_layer].uv = (u0, v1 * uv_scale)
            except ValueError:
                pass

    if close_top:
        tc = bm.verts.new((0.0, 0.0, profile_z_r[0][0]))
        for s in range(sides):
            sn = (s + 1) % sides
            f = bm.faces.new((rings[0][0][sn], rings[0][0][s], tc))
            f.smooth = False
            for lp in f.loops: lp[uv_layer].uv = (0.5, 0.5)
    if close_bot:
        bc = bm.verts.new((0.0, 0.0, profile_z_r[-1][0]))
        for s in range(sides):
            sn = (s + 1) % sides
            f = bm.faces.new((rings[-1][0][s], rings[-1][0][sn], bc))
            f.smooth = False
            for lp in f.loops: lp[uv_layer].uv = (0.5, 0.5)


def add_rivet_stud(bm, uv_layer, pos, normal_dir, radius=0.0055, height=0.0045):
    """Add a crisp forged dome/hex rivet head at `pos` pointing along `normal_dir`."""
    nd = normal_dir.normalized()
    up = Vector((0, 0, 1)) if abs(nd.z) < 0.85 else Vector((1, 0, 0))
    t1 = nd.cross(up).normalized()
    t2 = nd.cross(t1).normalized()
    sides = 6
    r0 = [bm.verts.new(pos + (t1 * math.cos(s*math.tau/sides) + t2 * math.sin(s*math.tau/sides)) * radius) for s in range(sides)]
    r1 = [bm.verts.new(pos + nd * (height * 0.65) + (t1 * math.cos(s*math.tau/sides) + t2 * math.sin(s*math.tau/sides)) * (radius * 0.65)) for s in range(sides)]
    tip = bm.verts.new(pos + nd * height)
    for s in range(sides):
        sn = (s + 1) % sides
        f1 = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
        f2 = bm.faces.new((r1[s], r1[sn], tip))
        f1.smooth = False; f2.smooth = False
        for f in (f1, f2):
            for lp in f.loops: lp[uv_layer].uv = (0.5, 0.5)


def build_aaa_gothic_lantern_template(iron_bc, iron_n, iron_orm):
    """
    Forges a brand-new HERO-SCALE AAA Gothic Wrought-Iron Street Lantern (origin (0,0,0) = top
    bail suspension eye, hanging downward along -Z to Z = -0.425m, outer span ~27.6 cm!):
      - Forged top bail ring & clevis pin
      - Double-tiered concave hexagonal pagoda roof with beveled corner hip-ribs, curled eave horns & cornice moulding
      - 6 chamfered vertical corner columns with riveted collar bands & 3D bolt heads
      - Pointed gothic lancet arches + trefoil upper tracery on all 6 window bays
      - 6 curved forged S-scroll outer iron guard ribs with riveted mounting brackets
      - Ornate beveled hexagonal base housing, concave gothic chalice & fluted drop-spike finial
      - 6 beveled cracked smoked glass panes (exact LanternHusk CrackedGlass material)
      - Active LanternHusk Mesh_SeveredHand (~2,800 crisp faces!) clutching a freshly faceted glowing
        icy-cyan arcane crystal cluster inside the glass chamber!
    """
    mat_iron = build_pbr_mat(
        "M_ChainWatcher_ForgedIron", iron_bc, iron_n, iron_orm,
        roughness_mult=0.92, normal_strength=1.25, use_edge_wear_vcol=True,
    )
    mat_glass = build_pbr_mat(
        "M_ChainWatcher_CrackedGlass",
        LH_V1_TEX / "T_LanternHusk_CrackedGlass_RGBA.png",
        None, None, alpha_blend=True,
    )
    mat_core = build_pbr_mat(
        "M_ChainWatcher_ArcaneCore",
        LH_V1_TEX / "T_LanternHusk_ArcaneCore_BC.png",
        LH_V1_TEX / "T_LanternHusk_ArcaneCore_N.png",
        LH_V1_TEX / "T_LanternHusk_ArcaneCore_ORM.png",
        emissive_path=LH_V1_TEX / "T_LanternHusk_ArcaneCore_Emissive.png",
        emissive_strength=16.0,
    )
    mat_hand = build_pbr_mat(
        "M_ChainWatcher_SeveredHand",
        LH_V1_TEX / "T_LanternHusk_SeveredHand_BC.png",
        LH_V1_TEX / "T_LanternHusk_SeveredHand_N.png",
        LH_V1_TEX / "T_LanternHusk_SeveredHand_ORM.png",
        roughness_mult=0.95, normal_strength=1.15,
    )

    # --------------------------------------------------------------------------
    # 1. FORGED AAA GOTHIC IRON CAGE (local Z: 0.000 top bail eye -> -0.425 bottom drop tip!)
    # --------------------------------------------------------------------------
    bm_cage = bmesh.new()
    uv_cage = bm_cage.loops.layers.uv.verify()

    # Exact architectural vertical stations (meters: big imposing 29.8cm wide x 37.6cm tall street lantern!)
    # Compacted just 2cm vertically vs V2.1 while preserving 100% big wide gothic chamber -> lets 3-2-1 tiers
    # cascade cleanly without stacking on top of each other AND keeps the lowest apex lantern safely off floor!
    Z_BAIL     =  0.000   # Top suspension eye center (exact pivot!)
    Z_CROWN    = -0.026   # Pagoda spire base
    Z_ROOF_MID = -0.056   # Upper pagoda tier shelf
    Z_EAVE     = -0.092   # Main hexagonal upturned cornice rim
    Z_WIN_TOP  = -0.102   # Top of glass chamber
    Z_WIN_BOT  = -0.278   # Bottom of glass chamber (17.6 cm tall crisp glass bays!)
    Z_BASE_RIM = -0.294   # Heavy beveled hexagonal lower cornice
    Z_BOWL_BOT = -0.328   # Concave lower chalice collar
    Z_SPIKE    = -0.374   # Sharp fluted drop finial tip

    R_TOP_COL  = 0.108    # Top of tapered gothic cage columns
    R_BOT_COL  = 0.085    # Bottom of tapered gothic cage columns
    R_EAVE_OUT = 0.132    # Upturned eave overhang (with curled horns ~29.8 cm total span!)

    # (A) Top forged iron suspension bail ring (exact torus centered at Z=0.000) + forged neck collar
    bail_pts = []
    n_bail = 20
    r_bail = 0.022
    for i in range(n_bail + 1):
        a = (i / float(n_bail)) * math.tau
        bail_pts.append(Vector((math.cos(a) * r_bail, 0.0, math.sin(a) * r_bail)))
    add_swept_tube(bm_cage, uv_cage, bail_pts, [0.0062] * len(bail_pts), n_seg=8, closed_ends=False)

    # (B) Stepped Gothic Crown Finial + Double-Tiered Concave Hexagonal Pagoda Roof
    roof_profile = [
        (Z_CROWN + 0.012, 0.015),   # Bail socket post
        (Z_CROWN + 0.006, 0.024),   # Forged collar bead
        (Z_CROWN - 0.002, 0.018),   # Neck groove
        (Z_CROWN - 0.014, 0.042),   # Upper turret cap
        (Z_ROOF_MID + 0.008, 0.056),# Upper turret eave
        (Z_ROOF_MID + 0.002, 0.048),# Recessed vent band
        (Z_ROOF_MID - 0.006, 0.072),# Concave main roof flare 1
        (Z_ROOF_MID - 0.018, 0.098),# Concave main roof flare 2
        (Z_EAVE + 0.012, 0.126),    # Sweeping gothic eave
        (Z_EAVE + 0.004, R_EAVE_OUT),# Sharp upturned outer eave drip edge
        (Z_EAVE - 0.004, R_EAVE_OUT - 0.005),
        (Z_WIN_TOP + 0.002, R_TOP_COL + 0.010),  # Upper cornice frieze
        (Z_WIN_TOP - 0.008, R_TOP_COL + 0.006),  # Inner window frame collar
        (Z_WIN_TOP - 0.008, R_TOP_COL - 0.016),  # Inner soffit lip
    ]
    add_lathe_hex(bm_cage, uv_cage, roof_profile, sides=6, phase=0.0, close_top=True, close_bot=True, smooth=False)

    # (C) 6 Raised Beveled Roof Corner Hip-Ridges + Curled Upturned Gothic Eave Scroll Horns
    for s in range(6):
        ang = (s / 6.0) * math.tau
        d_rad = Vector((math.cos(ang), math.sin(ang), 0.0))
        hip_pts = [
            d_rad * 0.022 + Vector((0, 0, Z_CROWN - 0.004)),
            d_rad * 0.054 + Vector((0, 0, Z_ROOF_MID + 0.006)),
            d_rad * 0.094 + Vector((0, 0, Z_ROOF_MID - 0.016)),
            d_rad * (R_EAVE_OUT + 0.004) + Vector((0, 0, Z_EAVE + 0.005)),
            d_rad * (R_EAVE_OUT + 0.016) + Vector((0, 0, Z_EAVE + 0.016)),  # Curled upturned gothic horn!
            d_rad * (R_EAVE_OUT + 0.010) + Vector((0, 0, Z_EAVE + 0.024)),  # Hook tip
        ]
        hip_r = [0.0065, 0.0065, 0.0070, 0.0075, 0.0052, 0.0024]
        add_swept_tube(bm_cage, uv_cage, hip_pts, hip_r, n_seg=6, closed_ends=True, flat_shade=False)

    # (D) 6 Chamfered Tapered Corner Columns + Riveted Collar Bands + 3D Rivet Studs
    for s in range(6):
        ang = (s / 6.0) * math.tau
        d_rad = Vector((math.cos(ang), math.sin(ang), 0.0))
        p_top = d_rad * R_TOP_COL + Vector((0, 0, Z_WIN_TOP + 0.004))
        p_mid1 = d_rad * (R_TOP_COL * 0.67 + R_BOT_COL * 0.33) + Vector((0, 0, Z_WIN_TOP * 0.67 + Z_WIN_BOT * 0.33))
        p_mid2 = d_rad * (R_TOP_COL * 0.33 + R_BOT_COL * 0.67) + Vector((0, 0, Z_WIN_TOP * 0.33 + Z_WIN_BOT * 0.67))
        p_bot = d_rad * R_BOT_COL + Vector((0, 0, Z_WIN_BOT - 0.008))
        add_swept_tube(bm_cage, uv_cage, [p_top, p_mid1, p_mid2, p_bot], [0.0085, 0.0078, 0.0078, 0.0085], n_seg=6, closed_ends=True)

        # Two riveted iron collar sleeves per corner post + exterior bolt heads!
        for frac in (0.12, 0.52, 0.88):
            pc = p_top.lerp(p_bot, frac)
            add_swept_tube(
                bm_cage, uv_cage,
                [pc + Vector((0, 0, 0.007)), pc - Vector((0, 0, 0.007))],
                [0.0112, 0.0112], n_seg=6, closed_ends=True, flat_shade=True,
            )
            add_rivet_stud(bm_cage, uv_cage, pc + d_rad * 0.010, d_rad, radius=0.0046, height=0.0042)

        # Sculpted S-curve outer forged iron guard rib on each corner (iconic LanternHusk motif, refined!)
        rib_pts = [
            d_rad * (R_TOP_COL + 0.005) + Vector((0, 0, Z_WIN_TOP - 0.012)),
            d_rad * (R_TOP_COL + 0.022) + Vector((0, 0, Z_WIN_TOP - 0.036)),
            d_rad * (R_TOP_COL + 0.026) + Vector((0, 0, Z_WIN_TOP - 0.088)),
            d_rad * (R_BOT_COL + 0.028) + Vector((0, 0, Z_WIN_BOT + 0.056)),
            d_rad * (R_BOT_COL + 0.020) + Vector((0, 0, Z_WIN_BOT + 0.022)),
            d_rad * (R_BOT_COL + 0.004) + Vector((0, 0, Z_WIN_BOT - 0.002)),
        ]
        add_swept_tube(bm_cage, uv_cage, rib_pts, [0.0045, 0.0054, 0.0056, 0.0056, 0.0052, 0.0045], n_seg=6, closed_ends=True)

    # (E) Pointed Gothic Lancet Arch Tracery + Upper Cross-Brace Bars on All 6 Window Bays!
    for s in range(6):
        a0 = (s / 6.0) * math.tau
        a1 = ((s + 1) / 6.0) * math.tau
        d0 = Vector((math.cos(a0), math.sin(a0), 0.0))
        d1 = Vector((math.cos(a1), math.sin(a1), 0.0))
        dmid = (d0 + d1).normalized()

        # Left & right gothic pointed arch curves rising to apex beneath top cornice
        apex = dmid * (R_TOP_COL * 0.875) + Vector((0, 0, Z_WIN_TOP - 0.008))
        for dc in (d0, d1):
            spring_pt = dc * (R_TOP_COL * 0.96 + R_BOT_COL * 0.04) + Vector((0, 0, Z_WIN_TOP - 0.072))
            arch_pts = []
            for k in range(7):
                t = k / 6.0
                # Gothic ogive arch curve: lifts steeper near spring, meets crisply at pointed apex
                xy = spring_pt.lerp(apex, t)
                lift = math.sin(t * math.pi) * 0.015
                arch_pts.append(Vector((xy.x, xy.y, xy.z + lift)))
            add_swept_tube(bm_cage, uv_cage, arch_pts, [0.0044] * len(arch_pts), n_seg=6, closed_ends=True)

        # Delicate lower gothic cusped sill rail
        sill_l = d0 * (R_BOT_COL + 0.002) + Vector((0, 0, Z_WIN_BOT + 0.024))
        sill_m = dmid * ((R_BOT_COL + 0.002) * 0.875) + Vector((0, 0, Z_WIN_BOT + 0.036))
        sill_r = d1 * (R_BOT_COL + 0.002) + Vector((0, 0, Z_WIN_BOT + 0.024))
        add_swept_tube(bm_cage, uv_cage, [sill_l, sill_m, sill_r], [0.0038, 0.0042, 0.0038], n_seg=6, closed_ends=True)

    # (F) Ornate Beveled Hexagonal Base Housing + Concave Ogive Chalice + Fluted Drop Finial
    base_profile = [
        (Z_WIN_BOT + 0.004, R_BOT_COL - 0.010),  # Inner glass ledge
        (Z_WIN_BOT + 0.004, R_BOT_COL + 0.010),  # Outer base collar top
        (Z_WIN_BOT - 0.008, R_BOT_COL + 0.014),  # Beveled lower cornice lip
        (Z_BASE_RIM,        R_BOT_COL + 0.004),  # Stepped bevel down
        (Z_BASE_RIM - 0.012, R_BOT_COL - 0.016), # Concave gothic chalice curve 1
        (Z_BASE_RIM - 0.026, 0.048),             # Concave gothic chalice curve 2
        (Z_BOWL_BOT,        0.022),              # Finial neck
        (Z_BOWL_BOT - 0.008, 0.030),             # Forged knurled collar bead
        (Z_BOWL_BOT - 0.016, 0.018),             # Under-bead groove
        (Z_BOWL_BOT - 0.030, 0.014),             # Fluted drop body
        (Z_SPIKE,           0.0018),             # Sharp drop finial tip
    ]
    add_lathe_hex(bm_cage, uv_cage, base_profile, sides=6, phase=0.0, close_top=True, close_bot=True, smooth=False)

    # Inner wrist-collar socket inside lantern bottom holding the severed corpse hand!
    socket_profile = [
        (Z_WIN_BOT + 0.026, 0.032),
        (Z_WIN_BOT + 0.026, 0.044),
        (Z_WIN_BOT + 0.004, 0.048),
        (Z_WIN_BOT + 0.002, 0.032),
    ]
    add_lathe_hex(bm_cage, uv_cage, socket_profile, sides=12, phase=0.0, close_top=False, close_bot=True, smooth=False)

    # Bake procedural EdgeWear (R = edge sharpness/height highlight, G = cavity AO) into vertex color!
    bm_cage.normal_update()
    bmesh.ops.recalc_face_normals(bm_cage, faces=bm_cage.faces)
    vcol_lay = bm_cage.loops.layers.color.new("EdgeWear")
    for v in bm_cage.verts:
        # Sharp convex edge detection via max normal dihedral among linked faces
        fns = [f.normal for f in v.link_faces]
        sharp = 0.0
        if len(fns) >= 2:
            min_dot = min(fns[0].dot(fn) for fn in fns[1:])
            sharp = clamp((0.88 - min_dot) * 1.4, 0.0, 1.0)
        # Mild vertical/radial AO (crevices inside arches & under eaves darker, outer ridges brighter)
        r_xy = math.hypot(v.co.x, v.co.y)
        ao = clamp(0.62 + 0.38 * smoothstep((r_xy - 0.03) / 0.10), 0.45, 1.0)
        for lp in v.link_loops:
            lp[vcol_lay] = (sharp * 0.42, ao, 1.0, 1.0)

    # Triangulate any >4-gon faces cleanly so zero FBX tangent warnings!
    ng = [f for f in bm_cage.faces if len(f.verts) > 4]
    if ng: bmesh.ops.triangulate(bm_cage, faces=ng)
    cage_me = bpy.data.meshes.new("Tpl_AAA_IronCage")
    bm_cage.to_mesh(cage_me)
    bm_cage.free()
    cage_me.materials.append(mat_iron)

    # --------------------------------------------------------------------------
    # 2. 6 BEVELED CRACKED SMOKED GLASS PANES
    # --------------------------------------------------------------------------
    bm_gl = bmesh.new()
    uv_gl = bm_gl.loops.layers.uv.verify()
    r_gl_top = R_TOP_COL - 0.008
    r_gl_bot = R_BOT_COL - 0.006
    for s in range(6):
        a0 = (s / 6.0) * math.tau
        a1 = ((s + 1) / 6.0) * math.tau
        v0 = bm_gl.verts.new((math.cos(a0)*r_gl_top, math.sin(a0)*r_gl_top, Z_WIN_TOP - 0.004))
        v1 = bm_gl.verts.new((math.cos(a1)*r_gl_top, math.sin(a1)*r_gl_top, Z_WIN_TOP - 0.004))
        v2 = bm_gl.verts.new((math.cos(a1)*r_gl_bot, math.sin(a1)*r_gl_bot, Z_WIN_BOT + 0.004))
        v3 = bm_gl.verts.new((math.cos(a0)*r_gl_bot, math.sin(a0)*r_gl_bot, Z_WIN_BOT + 0.004))
        f = bm_gl.faces.new((v0, v1, v2, v3))
        f.smooth = False
        f.loops[0][uv_gl].uv = (0.05, 0.95)
        f.loops[1][uv_gl].uv = (0.95, 0.95)
        f.loops[2][uv_gl].uv = (0.95, 0.05)
        f.loops[3][uv_gl].uv = (0.05, 0.05)
    bm_gl.normal_update()
    bmesh.ops.recalc_face_normals(bm_gl, faces=bm_gl.faces)
    glass_me = bpy.data.meshes.new("Tpl_AAA_CrackedGlass")
    bm_gl.to_mesh(glass_me)
    bm_gl.free()
    glass_me.materials.append(mat_glass)

    # --------------------------------------------------------------------------
    # 3. APPEND ICONIC LANTERNHUSK SEVERED HAND (~2,800 crisp faces!) + ARCANE CRYSTAL CLUSTER
    # --------------------------------------------------------------------------
    with bpy.data.libraries.load(str(LANTERN_BLEND), link=False) as (df, dt):
        dt.objects = [n for n in ("Mesh_SeveredHand", "Mesh_ArcaneCore") if n in df.objects]
    app_objs = []
    for o in dt.objects:
        if o is None: continue
        bpy.context.collection.objects.link(o)
        o.parent = None
        for m in list(o.modifiers): o.modifiers.remove(m)
        o.vertex_groups.clear()
        app_objs.append(o)
    bpy.context.view_layer.update()

    hand_src = next(o for o in app_objs if o.name.startswith("Mesh_SeveredHand"))
    core_src = next(o for o in app_objs if o.name.startswith("Mesh_ArcaneCore"))

    # Keep high detail on SeveredHand (~2,800 tris instead of overly coarse 1,483!)
    bpy.context.view_layer.objects.active = hand_src
    md_h = hand_src.modifiers.new("DecHand", "DECIMATE")
    md_h.ratio = 0.30
    bpy.ops.object.modifier_apply(modifier=md_h.name)

    # Fit SeveredHand + ArcaneCore cleanly inside our tall 19.4cm glass chamber (Z_WIN_BOT+0.008 -> Z_WIN_TOP-0.015)
    h_bb = [hand_src.matrix_world @ Vector(c) for c in hand_src.bound_box]
    c_bb = [core_src.matrix_world @ Vector(c) for c in core_src.bound_box]
    hc_all = h_bb + c_bb
    hc_cx = (min(p.x for p in hc_all) + max(p.x for p in hc_all)) * 0.5
    hc_cy = (min(p.y for p in hc_all) + max(p.y for p in hc_all)) * 0.5
    hc_zmin = min(p.z for p in h_bb)
    hc_h = max(p.z for p in hc_all) - hc_zmin
    # Scale to fill 84% of our spacious 19.4 cm glass chamber (big, crystal-clear silhouette!)
    hc_scale = 0.165 / max(0.05, hc_h)

    def normalize_inner(src_obj, new_name, mat):
        bm_i = bmesh.new()
        bm_i.from_mesh(src_obj.data)
        mw = src_obj.matrix_world.copy()
        for v in bm_i.verts:
            p = mw @ v.co
            v.co = Vector(((p.x - hc_cx) * hc_scale, (p.y - hc_cy) * hc_scale, (p.z - hc_zmin) * hc_scale + Z_WIN_BOT + 0.008))
        ng_i = [f for f in bm_i.faces if len(f.verts) > 4]
        if ng_i: bmesh.ops.triangulate(bm_i, faces=ng_i)
        bm_i.normal_update()
        me = bpy.data.meshes.new(new_name)
        bm_i.to_mesh(me)
        bm_i.free()
        for p in me.polygons: p.use_smooth = True
        me.materials.append(mat)
        bpy.data.objects.remove(src_obj, do_unlink=True)
        return me

    hand_me = normalize_inner(hand_src, "Tpl_AAA_SeveredHand", mat_hand)
    core_me = normalize_inner(core_src, "Tpl_AAA_ArcaneCore", mat_core)

    tpl_parts = [
        ("IronCage", cage_me, mat_iron),
        ("CrackedGlass", glass_me, mat_glass),
        ("ArcaneCore", core_me, mat_core),
        ("SeveredHand", hand_me, mat_hand),
    ]
    all_pts = [v.co for _, m, _ in tpl_parts for v in m.vertices]
    tpl_w = max(p.x for p in all_pts) - min(p.x for p in all_pts)
    tpl_d = max(p.y for p in all_pts) - min(p.y for p in all_pts)
    tpl_h = max(p.z for p in all_pts) - min(p.z for p in all_pts)
    tpl_z_bot = min(p.z for p in all_pts)
    cage_tris = sum(len(p.vertices) - 2 for p in cage_me.polygons)
    hand_tris = sum(len(p.vertices) - 2 for p in hand_me.polygons)
    print(f"[AAA Lantern] Built Hero Lantern: W={tpl_w*100:.1f}cm D={tpl_d*100:.1f}cm H={tpl_h*100:.1f}cm | cage={cage_tris} tris, hand={hand_tris} tris", flush=True)
    return tpl_parts, (tpl_w, tpl_d, tpl_h, tpl_z_bot), mat_iron


# ==============================================================================
# STAGE 3B: TRUE 3D XPBD GRAVITY + TAUT-CHAIN + RIGID-BODY CONTACT PHYSICS SOLVER!
# ==============================================================================
def solve_8_lanterns_real_gravity_physics(grip_center, tpl_dims, leg_slices):
    """
    Runs a REAL damped 3D XPBD gravity + inextensible taut-chain + rigid-body lantern contact
    + right-leg collision simulation so all 8 IDENTICAL BIG lanterns hang & rest under real gravity:
      - ZERO mid-air floating!
      - Every chain pulls DEAD STRAIGHT & TAUT from the right-fist shackle ring to each lantern bail eye!
      - Every lantern body tilts NATURALLY along its true tension/gravity axis while physically resting
        against neighboring heavy lanterns in a tight, authentic, heavy iron cluster!
    """
    tpl_w, tpl_d, tpl_h, tpl_z_bot = tpl_dims
    # Real collision envelope of each lantern along its local -Z axis:
    #   Top bail = 0.00, Eave sphere = -0.105 (R=0.140), Mid-cage = -0.215 (R=0.128), Base = -0.320 (R=0.106)
    H_COM = 0.190  # distance from top bail eye (0,0,0) to lantern center-of-mass along lantern local -Z
    COLL_SPHERES = [
        (0.092, 0.132),   # Pagoda eave rim
        (0.190, 0.118),   # Mid cage + S-ribs
        (0.285, 0.098),   # Lower base cornice
    ]

    # Exact attachment ring tucked cleanly right underneath his clenched right fingers
    anchor_base = grip_center + Vector((-0.024, 0.00, -0.028))

    # HARMONIOUS 3 -> 2 -> 1 GRAPE-CLUSTER ("葡萄串") CASCADE (6 IDENTICAL LARGE AAA LANTERNS!):
    #   - Tier 0 (3 lanterns, top broad crown): staggered upper chains (0.20 / 0.24 / 0.27 m)
    #   - Tier 1 (2 lanterns, tapered middle waist): LONGER taut chains (0.49 / 0.54 m), hanging cleanly
    #     below Tier 0 valleys (zero overlapping pile-up!)
    #   - Tier 2 (1 lone apex lantern, pointed grape tip!): LONGEST taut chain (0.69 m), centered gracefully
    #     at the lowest tip of the bunch with clean floor clearance!
    chain_specs = [
        # (tier, init_ang_deg, chain_len, yaw_deg)
        # Tier 0: 3-lantern broad upper crown (equilateral 120 deg triangle -> leaves clean central vertical chimney!)
        (0, -118.0, 0.215,  22.0),   # L01 top front-outer
        (0,  122.0, 0.235, 145.0),   # L02 top back-outer
        (0,    2.0, 0.255, 268.0),   # L03 top inner-mid (cleanly outside thigh)
        # Tier 1: 2-lantern narrower tapered mid-waist on LONGER chains (interleaved front/back below Tier 0!)
        (1, -165.0, 0.485,  84.0),   # L04 mid outer-front
        (1,   65.0, 0.515, 205.0),   # L05 mid back-inner
        # Tier 2: 1-lantern pointed bottom grape tip hanging DEAD PLUMB down the central chimney on LONGEST chain!
        (2,  -55.0, 0.655, 322.0),   # L06 lowest center-plumb apex of the grape bunch!
    ]

    anchors = []
    lengths = []
    yaws = []
    tops = []
    coms = []
    prev_tops = []
    prev_coms = []

    for tier, ang_deg, clen, yaw_deg in chain_specs:
        ang = math.radians(ang_deg)
        a_rad = 0.036 if tier == 0 else (0.020 if tier == 1 else 0.002)
        a_off = Vector((math.cos(ang) * a_rad, math.sin(ang) * a_rad, 0.0))
        anc = anchor_base + a_off
        anchors.append(anc)
        lengths.append(clen)
        yaws.append(math.radians(yaw_deg))

        seed_r = 0.120 if tier == 0 else (0.100 if tier == 1 else 0.008)
        seed_r = min(seed_r, clen * 0.55)
        t0 = anc + Vector((math.cos(ang) * seed_r, math.sin(ang) * seed_r, -math.sqrt(max(0.01, clen*clen - seed_r*seed_r))))
        c0 = t0 + Vector((0.0, 0.0, -H_COM))
        tops.append(t0.copy()); coms.append(c0.copy())
        prev_tops.append(t0.copy()); prev_coms.append(c0.copy())

    def right_leg_center_radius(z):
        z_cm = int(clamp(round(z * 100.0 / 2.0) * 2, 10, 128))
        if z_cm not in leg_slices:
            z_cm = min(leg_slices.keys(), key=lambda k: abs(k - z_cm))
        rcx, rcy, rx, ry = leg_slices[z_cm]
        return rcx, rcy, max(rx, ry)

    # Run 500 damped XPBD gravity + contact physics steps!
    dt = 0.012
    g_acc = Vector((0.0, 0.0, -9.81))
    damping = 0.84

    for step in range(500):
        # 1) Gravity integration (strong heavy-bottom gravity torque keeps lanterns hanging authentically plumb!)
        for i in range(LANTERN_COUNT):
            vt = (tops[i] - prev_tops[i]) * damping
            vc = (coms[i] - prev_coms[i]) * damping
            prev_tops[i] = tops[i].copy()
            prev_coms[i] = coms[i].copy()
            tops[i] += vt + g_acc * (dt * dt * 0.45)
            coms[i] += vc + g_acc * (dt * dt * 1.65)

        # 2) Sub-iterations for rock-solid inextensible chains + rigid-body contacts + leg & floor bounds
        for _ in range(10):
            # (a) Taut chain length constraint: |top_i - anchor_i| == length_i (chain under tension!)
            for i in range(LANTERN_COUNT):
                d = tops[i] - anchors[i]
                dist = d.length
                if dist > 1e-6:
                    # Strictly inextensible taut chain (since heavy iron hangs straight down, dist == L)
                    tops[i] = anchors[i] + d * (lengths[i] / dist)

            # (b) Rigid lantern body length constraint: |com_i - top_i| == H_COM
            for i in range(LANTERN_COUNT):
                d = coms[i] - tops[i]
                dist = d.length
                if dist > 1e-6:
                    corr = (dist - H_COM) / dist
                    tops[i] += d * (corr * 0.25)
                    coms[i] -= d * (corr * 0.75)

            # (c) Gentle natural gravity plumb torque (heavy forged iron base always seeks downward vertical unless leaning on neighbor!)
            for i in range(LANTERN_COUNT):
                axis = (coms[i] - tops[i]).normalized()
                chain_dir = (tops[i] - anchors[i]).normalized()
                target_axis = (chain_dir * 0.25 + Vector((0, 0, -1)) * 0.75).normalized()
                blended = (axis * 0.85 + target_axis * 0.15).normalized()
                coms[i] = tops[i] + blended * H_COM

            # (d) Rigid-body lantern-to-lantern contact (3 collision spheres along each lantern's true tilted axis!)
            for i in range(LANTERN_COUNT):
                ai = (coms[i] - tops[i]).normalized()
                for j in range(i + 1, LANTERN_COUNT):
                    aj = (coms[j] - tops[j]).normalized()
                    for di, ri in COLL_SPHERES:
                        pi = tops[i] + ai * di
                        ti_w = di / H_COM  # leverage split between top & com
                        for dj, rj in COLL_SPHERES:
                            pj = tops[j] + aj * dj
                            min_d = ri + rj + 0.016  # crisp 1.6cm breathing room so lanterns read cleanly without stacking!
                            diff = pj - pi
                            dist = diff.length
                            if dist < min_d:
                                nrm = diff / dist if dist > 1e-6 else Vector((1, 0, 0))
                                pen = (min_d - dist) * 0.48
                                # Push both lanterns apart at their actual contact heights -> induces REAL physical tilt!
                                tops[i] -= nrm * (pen * max(0.15, 1.0 - ti_w * 0.65))
                                coms[i] -= nrm * (pen * min(0.85, 0.35 + ti_w * 0.65))
                                tj_w = dj / H_COM
                                tops[j] += nrm * (pen * max(0.15, 1.0 - tj_w * 0.65))
                                coms[j] += nrm * (pen * min(0.85, 0.35 + tj_w * 0.65))

            # (e) Right-leg & hip physical collision (lanterns rest cleanly outside leg, zero clipping!)
            for i in range(LANTERN_COUNT):
                ai = (coms[i] - tops[i]).normalized()
                for di, ri in COLL_SPHERES:
                    pi = tops[i] + ai * di
                    rcx, rcy, r_leg = right_leg_center_radius(pi.z)
                    # Horizontal radial distance from right leg centerline
                    dv = Vector((pi.x - rcx, pi.y - rcy, 0.0))
                    dist = dv.length
                    min_leg_d = r_leg + ri + 0.048  # clean 4.8 cm gap so ZERO lanterns protrude over the right shin!
                    if dist < min_leg_d:
                        # Strictly push outward (-X) away from the right leg (never wrap in front of shin!)
                        nrm = Vector((-0.96, clamp((pi.y - rcy) * 0.8, -0.28, 0.28), 0.0)).normalized()
                        pen = (min_leg_d - dist)
                        ti_w = di / H_COM
                        tops[i] += nrm * (pen * max(0.30, 1.0 - ti_w * 0.55))
                        coms[i] += nrm * (pen * min(0.70, 0.45 + ti_w * 0.55))

            # (f) Keep lower chains from slicing right through upper lantern cages (use inner cage radius 0.118m
            #     so the lowest center-plumb chain threads cleanly down the central chimney without sideways deflection!)
            for i in range(LANTERN_COUNT):
                for frac in (0.35, 0.55, 0.75):
                    cp = anchors[i].lerp(tops[i], frac)
                    for j in range(LANTERN_COUNT):
                        if i == j: continue
                        aj = (coms[j] - tops[j]).normalized()
                        eave_c = tops[j] + aj * 0.135
                        diff = cp - eave_c
                        dist = diff.length
                        if dist < 0.118:
                            nrm = diff / dist if dist > 1e-5 else Vector((-1, 0, 0))
                            push = (0.118 - dist) * 0.30
                            tops[i] += nrm * push
                            coms[i] += nrm * push * 0.7

            # (g) Floor clearance guard: lowest apex lantern tip (0.374m along axis) stays >= 12 cm above Z=0!
            for i in range(LANTERN_COUNT):
                ai = (coms[i] - tops[i]).normalized()
                tip = tops[i] + ai * 0.374
                if tip.z < 0.12:
                    lift = 0.12 - tip.z
                    tops[i].z += lift
                    coms[i].z += lift

    # Build final 3D poses (position of top bail + exact physics tilt quaternion + yaw)
    poses = []
    max_chain_angle = 0.0
    max_tilt_angle = 0.0
    min_pair_gap = 999.0
    min_leg_gap = 999.0
    min_ground = 999.0

    for i in range(LANTERN_COUNT):
        axis = (coms[i] - tops[i]).normalized()  # exact downward (-Z) axis of this lantern!
        chain_vec = tops[i] - anchors[i]
        ch_ang = math.degrees(chain_vec.normalized().angle(Vector((0, 0, -1))))
        tilt_ang = math.degrees(axis.angle(Vector((0, 0, -1))))
        max_chain_angle = max(max_chain_angle, ch_ang)
        max_tilt_angle = max(max_tilt_angle, tilt_ang)

        # Quaternion rotating local -Z (0,0,-1) -> `axis`, then applying natural yaw around `axis`
        q_tilt = Vector((0, 0, -1)).rotation_difference(axis)
        q_yaw = Quaternion(axis, yaws[i])
        rot_q = q_yaw @ q_tilt

        tip_z = (tops[i] + axis * 0.374).z
        min_ground = min(min_ground, tip_z)
        poses.append({
            "idx": i + 1,
            "anchor": anchors[i],
            "top": tops[i],
            "axis": axis,
            "rot_q": rot_q,
            "chain_len": chain_vec.length,
            "chain_ang_deg": round(ch_ang, 1),
            "tilt_deg": round(tilt_ang, 1),
        })

    # Measure final exact rigid-body clearances
    for i in range(LANTERN_COUNT):
        ai = poses[i]["axis"]
        for j in range(i + 1, LANTERN_COUNT):
            aj = poses[j]["axis"]
            for di, ri in COLL_SPHERES:
                pi = poses[i]["top"] + ai * di
                for dj, rj in COLL_SPHERES:
                    pj = poses[j]["top"] + aj * dj
                    min_pair_gap = min(min_pair_gap, (pj - pi).length - (ri + rj))
        for di, ri in COLL_SPHERES:
            pi = poses[i]["top"] + ai * di
            rcx, rcy, r_leg = right_leg_center_radius(pi.z)
            min_leg_gap = min(min_leg_gap, math.hypot(pi.x - rcx, pi.y - rcy) - (r_leg + ri))

    print(f"[XPBD Physics] {LANTERN_COUNT}x Large Lanterns settled under gravity! max_chain_ang={max_chain_angle:.1f}deg, max_tilt={max_tilt_angle:.1f}deg, min_pair_gap={min_pair_gap*100:+.2f}cm, min_leg_gap={min_leg_gap*100:+.2f}cm, min_ground={min_ground*100:+.1f}cm", flush=True)
    return poses, {
        "max_chain_angle_deg": round(max_chain_angle, 1),
        "max_lantern_tilt_deg": round(max_tilt_angle, 1),
        "min_pair_gap_cm": round(min_pair_gap * 100.0, 2),
        "min_leg_gap_cm": round(min_leg_gap * 100.0, 2),
        "min_ground_cm": round(min_ground * 100.0, 1),
    }


def add_chain_link_to_bmesh(bm, uv_layer, vcol_layer, center, tangent, twist_90, link_len=0.048, link_w=0.028, wire_r=0.0060, n_u=16, n_v=10):
    """Build a hefty, high-detail 10-sided forged wrought-iron oval chain link oriented along `tangent`."""
    t_dir = tangent.normalized()
    up_ref = Vector((1, 0, 0)) if abs(t_dir.x) < 0.8 else Vector((0, 1, 0))
    n1 = t_dir.cross(up_ref).normalized()
    n2 = t_dir.cross(n1).normalized()
    if twist_90:
        n1, n2 = n2, -n1

    sr = max(0.005, (link_w - 2.0 * wire_r) * 0.5)
    hs = max(0.003, (link_len - 2.0 * sr - 2.0 * wire_r) * 0.5)

    path = []
    for i in range(n_u):
        ang = (i / float(n_u)) * math.tau
        ca, sa = math.cos(ang), math.sin(ang)
        a_axis = hs + sr
        b_axis = sr
        px = (abs(ca) ** 0.76) * (1.0 if ca >= 0 else -1.0) * a_axis
        py = (abs(sa) ** 0.76) * (1.0 if sa >= 0 else -1.0) * b_axis
        path.append(Vector((px, py)))

    rings = []
    for i in range(n_u):
        p_prev = path[(i - 1) % n_u]
        p_cur = path[i]
        p_next = path[(i + 1) % n_u]
        d2 = (p_next - p_prev).normalized()
        out2 = Vector((d2.y, -d2.x)).normalized()
        pos3 = center + t_dir * p_cur.x + n1 * p_cur.y
        rad3 = t_dir * out2.x + n1 * out2.y
        ring = []
        for j in range(n_v):
            phi = (j / float(n_v)) * math.tau
            pt = pos3 + (rad3 * math.cos(phi) + n2 * math.sin(phi)) * wire_r
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for i in range(n_u):
        r0 = rings[i]
        r1 = rings[(i + 1) % n_u]
        u0, u1 = i / float(n_u), (i + 1) / float(n_u)
        for j in range(n_v):
            jn = (j + 1) % n_v
            v0, v1 = j / float(n_v), (j + 1) / float(n_v)
            f = bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)
            for lp in f.loops:
                lp[vcol_layer] = (0.28, 0.85, 1.0, 1.0)


def build_heavy_fist_shackle(grip_center, mat_iron):
    """Heavy forged iron master shackle ring + horizontal collector bar gripped firmly inside the right fist."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    vc_l = bm.loops.layers.color.new("EdgeWear")
    # Primary forged shackle ring passing right through the clenched fist & extending just beneath fingers
    add_chain_link_to_bmesh(
        bm, uv_l, vc_l,
        center=grip_center + Vector((-0.010, 0.0, -0.010)),
        tangent=Vector((0.08, 0.03, 0.99)),
        twist_90=False,
        link_len=0.145, link_w=0.115, wire_r=0.0145, n_u=26, n_v=12,
    )
    # Secondary perpendicular forged collector ring right below fist fingers so all 8 chains lock physically into iron!
    add_chain_link_to_bmesh(
        bm, uv_l, vc_l,
        center=grip_center + Vector((-0.025, 0.0, -0.036)),
        tangent=Vector((0.0, 1.0, 0.0)),
        twist_90=False,
        link_len=0.105, link_w=0.105, wire_r=0.0120, n_u=24, n_v=10,
    )
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Mesh_LanternGripShackle")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_iron)
    obj = bpy.data.objects.new("Mesh_LanternGripShackle", me)
    bpy.context.collection.objects.link(obj)
    return obj


def instantiate_8_physics_lanterns_and_taut_chains(tpl_parts, poses, mat_iron):
    """
    Instantiates all 8 100%-EQUAL-SIZED AAA Gothic Lanterns at their exact XPBD gravity equilibrium
    positions & natural tilt rotations, connected by DEAD-STRAIGHT TAUT heavy forged iron chains!
    """
    mat_buckets = {}
    chain_bm = bmesh.new()
    chain_uv = chain_bm.loops.layers.uv.verify()
    chain_vc = chain_bm.loops.layers.color.new("EdgeWear")
    chain_meta = []

    for ps in poses:
        lnum = ps["idx"]
        lpos = ps["top"]
        rot_m = ps["rot_q"].to_matrix().to_4x4()
        xform = Matrix.Translation(lpos) @ rot_m
        bone_l = f"lantern_{lnum:02d}"
        bone_a = f"lantern_chain_{lnum:02d}_a"
        bone_b = f"lantern_chain_{lnum:02d}_b"

        # 1) Place all 4 AAA lantern layers (100% identical scale, exact natural physical tilt!)
        for sub_name, tpl_me, mat in tpl_parts:
            key = mat.name
            if key not in mat_buckets:
                mat_buckets[key] = {"mat": mat, "bm": bmesh.new(), "vgroups": []}
            dst_bm = mat_buckets[key]["bm"]
            src_bm = bmesh.new()
            src_bm.from_mesh(tpl_me)
            src_uv = src_bm.loops.layers.uv.active
            src_vc = src_bm.loops.layers.color.active
            dst_uv = dst_bm.loops.layers.uv.verify()
            dst_vc = dst_bm.loops.layers.color.get("EdgeWear") or dst_bm.loops.layers.color.new("EdgeWear")

            vmap = {}
            for sv in src_bm.verts:
                nv = dst_bm.verts.new(xform @ sv.co)
                vmap[sv.index] = nv
                mat_buckets[key]["vgroups"].append(bone_l)
            for sf in src_bm.faces:
                try:
                    nf = dst_bm.faces.new([vmap[sv.index] for sv in sf.verts])
                    nf.smooth = sf.smooth
                    for dlp, slp in zip(nf.loops, sf.loops):
                        if src_uv:
                            dlp[dst_uv].uv = slp[src_uv].uv.copy()
                        if src_vc:
                            dlp[dst_vc] = slp[src_vc]
                except ValueError:
                    pass
            src_bm.free()

        # 2) Forge DEAD-STRAIGHT TAUT heavy interlocking iron chain from shackle anchor -> lantern top bail!
        anchor_top = ps["anchor"]
        lantern_top = lpos - ps["axis"] * 0.004  # exact center of the forged top bail ring!
        span = lantern_top - anchor_top
        clen = span.length
        tang = span.normalized()
        link_step = 0.031  # interlocking step for hefty link_len=0.048m
        n_links = max(4, int(round(clen / link_step)))
        actual_step = clen / float(n_links)

        v_start = len(chain_bm.verts)
        for li in range(n_links):
            pt = anchor_top + tang * ((li + 0.5) * actual_step)
            add_chain_link_to_bmesh(
                chain_bm, chain_uv, chain_vc, pt, tang,
                twist_90=(li % 2 == 1),
                link_len=0.048, link_w=0.028, wire_r=0.0060, n_u=14, n_v=10,
            )
        chain_bm.verts.ensure_lookup_table()
        v_end = len(chain_bm.verts)
        chain_meta.append({
            "idx": lnum,
            "anchor_top": anchor_top,
            "mid_pt": anchor_top.lerp(lantern_top, 0.50),
            "lantern_top": lantern_top,
            "lpos": lpos,
            "axis": ps["axis"],
            "bone_a": bone_a,
            "bone_b": bone_b,
            "bone_l": bone_l,
            "v_range": (v_start, v_end),
            "n_links": n_links,
        })

    lantern_objs = []
    name_lookup = {
        "M_ChainWatcher_ForgedIron": "Mesh_Lanterns8_IronCages",
        "M_ChainWatcher_CrackedGlass": "Mesh_Lanterns8_CrackedGlass",
        "M_ChainWatcher_ArcaneCore": "Mesh_Lanterns8_ArcaneCores",
        "M_ChainWatcher_SeveredHand": "Mesh_Lanterns8_SeveredHands",
    }
    for mat_name, bucket in mat_buckets.items():
        bm = bucket["bm"]
        ng = [f for f in bm.faces if len(f.verts) > 4]
        if ng: bmesh.ops.triangulate(bm, faces=ng)
        bm.normal_update()
        me = bpy.data.meshes.new(name_lookup[mat_name])
        bm.to_mesh(me)
        bm.free()
        me.materials.append(bucket["mat"])
        obj = bpy.data.objects.new(name_lookup[mat_name], me)
        bpy.context.collection.objects.link(obj)
        vg_map = {}
        for vi, bname in enumerate(bucket["vgroups"]):
            if bname not in vg_map:
                vg_map[bname] = obj.vertex_groups.new(name=bname)
            vg_map[bname].add([vi], 1.0, "REPLACE")
        lantern_objs.append(obj)
        print(f"[Lantern8] {obj.name}: verts={len(me.vertices)} tris={sum(len(p.vertices)-2 for p in me.polygons)}", flush=True)

    chain_bm.normal_update()
    bmesh.ops.recalc_face_normals(chain_bm, faces=chain_bm.faces)
    ch_me = bpy.data.meshes.new("Mesh_Lanterns8_Chains")
    chain_bm.to_mesh(ch_me)
    chain_bm.free()
    ch_me.materials.append(mat_iron)
    chain_obj = bpy.data.objects.new("Mesh_Lanterns8_Chains", ch_me)
    bpy.context.collection.objects.link(chain_obj)

    vg_cache = {}
    def get_vg(bn):
        if bn not in vg_cache:
            vg_cache[bn] = chain_obj.vertex_groups.new(name=bn)
        return vg_cache[bn]

    for cm in chain_meta:
        v0, v1 = cm["v_range"]
        a_pt = cm["anchor_top"]
        b_pt = cm["lantern_top"]
        ab = b_pt - a_pt
        l2 = max(1e-6, ab.length_squared)
        for vi in range(v0, v1):
            p = ch_me.vertices[vi].co
            t = clamp((p - a_pt).dot(ab) / l2, 0.0, 1.0)
            if t < 0.14:
                wg = smoothstep(1.0 - t / 0.14)
                get_vg("lantern_grip_r").add([vi], wg, "REPLACE")
                get_vg(cm["bone_a"]).add([vi], 1.0 - wg, "REPLACE")
            elif t < 0.50:
                wb = smoothstep((t - 0.30) / 0.20) if t > 0.30 else 0.0
                get_vg(cm["bone_a"]).add([vi], 1.0 - wb, "REPLACE")
                if wb > 1e-4: get_vg(cm["bone_b"]).add([vi], wb, "REPLACE")
            elif t < 0.88:
                get_vg(cm["bone_b"]).add([vi], 1.0, "REPLACE")
            else:
                wl = smoothstep((t - 0.88) / 0.12) * 0.85
                get_vg(cm["bone_b"]).add([vi], 1.0 - wl, "REPLACE")
                get_vg(cm["bone_l"]).add([vi], wl, "REPLACE")

    print(f"[Chains] {chain_obj.name}: links={sum(c['n_links'] for c in chain_meta)} tris={sum(len(p.vertices)-2 for p in ch_me.polygons)}", flush=True)
    return lantern_objs, chain_obj, chain_meta


# ==============================================================================
# STAGE 4: 53-BONE HUMANOID + ARTICULATED PHYSICS CHAIN SKELETON & SKINNING
# ==============================================================================
def build_armature_and_bind(body_obj, grip_ring_obj, lantern_objs, chain_obj, grip_center, eye_center, chain_meta):
    arm_data = bpy.data.armatures.new("SK_ChainWatcher_Skeleton")
    arm_obj = bpy.data.objects.new("root", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    verts = [v.co for v in body_obj.data.vertices]
    def slice_center(z_lo, z_hi, x_lo=-2.0, x_hi=2.0):
        pts = [p for p in verts if z_lo <= p.z <= z_hi and x_lo <= p.x <= x_hi]
        if not pts:
            return Vector(((x_lo+x_hi)*0.5, 0.0, (z_lo+z_hi)*0.5))
        return Vector(((min(p.x for p in pts)+max(p.x for p in pts))*0.5, (min(p.y for p in pts)+max(p.y for p in pts))*0.5, (z_lo+z_hi)*0.5))

    p_pelvis = Vector((0.0, slice_center(1.38, 1.50, -0.30, 0.30).y, 1.44))
    p_sp1    = Vector((0.0, slice_center(1.56, 1.66, -0.28, 0.28).y, 1.61))
    p_sp2    = Vector((0.0, slice_center(1.74, 1.84, -0.28, 0.28).y, 1.79))
    p_sp3    = Vector((0.0, slice_center(1.94, 2.04, -0.32, 0.32).y, 1.99))
    p_sp4    = Vector((0.0, slice_center(2.12, 2.22, -0.36, 0.36).y, 2.17))
    p_sp5    = Vector((0.0, slice_center(2.26, 2.34, -0.30, 0.30).y, 2.30))
    p_neck1  = Vector((0.0, slice_center(2.38, 2.46, -0.20, 0.20).y - 0.02, 2.42))
    p_neck2  = Vector((0.0, eye_center.y + 0.14, 2.54))
    p_head   = Vector((0.0, eye_center.y + 0.10, 2.66))
    p_head_t = Vector((0.0, eye_center.y + 0.10, 2.90))

    def leg_pts(sign):
        xl, xh = (0.05, 0.45) if sign > 0 else (-0.45, -0.05)
        hip   = Vector((sign * 0.21, p_pelvis.y + 0.01, 1.38))
        knee  = slice_center(0.76, 0.86, xl, xh); knee.z = 0.81; knee.x = sign * abs(knee.x)
        ankle = slice_center(0.14, 0.22, xl, xh); ankle.z = 0.17; ankle.x = sign * abs(ankle.x)
        ball  = Vector((ankle.x, ankle.y - 0.20, 0.035))
        toe   = Vector((ankle.x, ankle.y - 0.31, 0.035))
        return hip, knee, ankle, ball, toe

    hip_l, knee_l, ankle_l, ball_l, toe_l = leg_pts(+1.0)
    hip_r, knee_r, ankle_r, ball_r, toe_r = leg_pts(-1.0)

    def arm_pts(sign):
        xl, xh = (0.36, 0.82) if sign > 0 else (-0.82, -0.36)
        clav  = Vector((sign * 0.14, p_sp5.y - 0.01, 2.24))
        shld  = Vector((sign * 0.43, slice_center(2.08, 2.22, xl, xh).y, 2.15))
        elbow = slice_center(1.66, 1.76, xl, xh); elbow.z = 1.71
        wrist = slice_center(1.34, 1.44, xl, xh); wrist.z = 1.38
        hand_end = Vector((grip_center.x, grip_center.y, 1.18)) if sign < 0 else Vector((slice_center(1.14, 1.28, 0.44, 0.65).x, slice_center(1.14, 1.28, 0.44, 0.65).y, 1.14))
        return clav, shld, elbow, wrist, hand_end

    clav_l, shld_l, elbow_l, wrist_l, hand_end_l = arm_pts(+1.0)
    clav_r, shld_r, elbow_r, wrist_r, hand_end_r = arm_pts(-1.0)

    lchain_pts = [p for p in verts if p.x > 0.640 and 0.94 <= p.z <= 1.35]
    if lchain_pts:
        lc_top = Vector((sum(p.x for p in lchain_pts)/len(lchain_pts), sum(p.y for p in lchain_pts)/len(lchain_pts), max(p.z for p in lchain_pts) - 0.02))
        lc_mid = Vector((lc_top.x, lc_top.y, (lc_top.z + min(p.z for p in lchain_pts)) * 0.5))
        lc_bot = Vector((lc_top.x, lc_top.y, min(p.z for p in lchain_pts)))
    else:
        lc_top = wrist_l + Vector((0.08, 0.0, -0.02))
        lc_mid = lc_top + Vector((0.0, 0.0, -0.18))
        lc_bot = lc_top + Vector((0.0, 0.0, -0.36))

    def add_bone(name, head, tail, parent_name=None, connected=False):
        b = eb.new(name)
        b.head = Vector(head)
        tv = Vector(tail)
        if (tv - b.head).length < 0.01:
            tv = b.head + Vector((0.0, 0.0, -0.05))
        b.tail = tv
        if parent_name:
            b.parent = eb[parent_name]
            b.use_connect = connected
        return b

    add_bone("pelvis", p_pelvis, p_sp1)
    add_bone("spine_01", p_sp1, p_sp2, "pelvis", True)
    add_bone("spine_02", p_sp2, p_sp3, "spine_01", True)
    add_bone("spine_03", p_sp3, p_sp4, "spine_02", True)
    add_bone("spine_04", p_sp4, p_sp5, "spine_03", True)
    add_bone("spine_05", p_sp5, p_neck1, "spine_04", True)
    add_bone("neck_01", p_neck1, p_neck2, "spine_05", True)
    add_bone("neck_02", p_neck2, p_head, "neck_01", True)
    add_bone("head", p_head, p_head_t, "neck_02", True)
    add_bone("eyeball_core", eye_center, eye_center + Vector((0.0, -0.18, 0.0)), "head", False)

    add_bone("thigh_l", hip_l, knee_l, "pelvis", False)
    add_bone("calf_l", knee_l, ankle_l, "thigh_l", True)
    add_bone("foot_l", ankle_l, ball_l, "calf_l", True)
    add_bone("ball_l", ball_l, toe_l, "foot_l", True)

    add_bone("thigh_r", hip_r, knee_r, "pelvis", False)
    add_bone("calf_r", knee_r, ankle_r, "thigh_r", True)
    add_bone("foot_r", ankle_r, ball_r, "calf_r", True)
    add_bone("ball_r", ball_r, toe_r, "foot_r", True)

    add_bone("clavicle_l", clav_l, shld_l, "spine_05", False)
    add_bone("upperarm_l", shld_l, elbow_l, "clavicle_l", True)
    add_bone("lowerarm_l", elbow_l, wrist_l, "upperarm_l", True)
    add_bone("hand_l", wrist_l, hand_end_l, "lowerarm_l", True)
    add_bone("wrist_chain_l_01", lc_top, lc_mid, "hand_l", False)
    add_bone("wrist_chain_l_02", lc_mid, lc_bot, "wrist_chain_l_01", True)

    add_bone("clavicle_r", clav_r, shld_r, "spine_05", False)
    add_bone("upperarm_r", shld_r, elbow_r, "clavicle_r", True)
    add_bone("lowerarm_r", elbow_r, wrist_r, "upperarm_r", True)
    add_bone("hand_r", wrist_r, hand_end_r, "lowerarm_r", True)

    add_bone("lantern_grip_r", grip_center + Vector((0.0, 0.0, 0.04)), grip_center + Vector((0.0, 0.0, -0.06)), "hand_r", False)
    for cm in chain_meta:
        add_bone(cm["bone_a"], cm["anchor_top"], cm["mid_pt"], "lantern_grip_r", False)
        add_bone(cm["bone_b"], cm["mid_pt"], cm["lantern_top"], cm["bone_a"], True)
        add_bone(cm["bone_l"], cm["lpos"], cm["lpos"] + cm["axis"] * 0.36, cm["bone_b"], False)

    bone_count = len(eb)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Anatomical skinning for body_obj
    body_obj.vertex_groups.clear()
    vg_map = {}
    def get_bvg(bn):
        if bn not in vg_map: vg_map[bn] = body_obj.vertex_groups.new(name=bn)
        return vg_map[bn]

    def pt_seg_dist_t(p, a, b):
        ab = b - a; l2 = ab.length_squared
        if l2 < 1e-8: return (p - a).length, 0.0
        t = clamp((p - a).dot(ab) / l2, 0.0, 1.0)
        return (p - (a + ab * t)).length, t

    arm_l_segs = [("clavicle_l", clav_l, shld_l), ("upperarm_l", shld_l, elbow_l), ("lowerarm_l", elbow_l, wrist_l), ("hand_l", wrist_l, hand_end_l)]
    arm_r_segs = [("clavicle_r", clav_r, shld_r), ("upperarm_r", shld_r, elbow_r), ("lowerarm_r", elbow_r, wrist_r), ("hand_r", wrist_r, hand_end_r)]
    leg_l_segs = [("thigh_l", hip_l, knee_l), ("calf_l", knee_l, ankle_l), ("foot_l", ankle_l, ball_l), ("ball_l", ball_l, toe_l)]
    leg_r_segs = [("thigh_r", hip_r, knee_r), ("calf_r", knee_r, ankle_r), ("foot_r", ankle_r, ball_r), ("ball_r", ball_r, toe_r)]
    spine_segs = [
        ("pelvis", p_pelvis - Vector((0,0,0.08)), p_sp1), ("spine_01", p_sp1, p_sp2),
        ("spine_02", p_sp2, p_sp3), ("spine_03", p_sp3, p_sp4), ("spine_04", p_sp4, p_sp5),
        ("spine_05", p_sp5, p_neck1), ("neck_01", p_neck1, p_neck2), ("neck_02", p_neck2, p_head), ("head", p_head, p_head_t),
    ]

    def soft_weights(p, segs, sharpness=26.0, max_k=4):
        sc = sorted(((bn, math.exp(-sharpness * pt_seg_dist_t(p, a, b)[0])) for bn, a, b in segs), key=lambda x: x[1], reverse=True)[:max_k]
        s = sum(w for _, w in sc)
        return [(bn, w / s) for bn, w in sc] if s > 1e-12 else [(sc[0][0], 1.0)]

    raw_weights = {}
    for v in body_obj.data.vertices:
        p = v.co; vi = v.index
        if p.x > 0.642 and p.z < 1.35:
            t_lc = clamp((lc_top.z - p.z) / max(0.05, lc_top.z - lc_bot.z), 0.0, 1.0)
            if t_lc < 0.18:
                w0 = 1.0 - t_lc / 0.18
                raw_weights[vi] = [("hand_l", w0), ("wrist_chain_l_01", 1.0 - w0)]
            elif t_lc < 0.55:
                w2 = smoothstep((t_lc - 0.35) / 0.20) if t_lc > 0.35 else 0.0
                raw_weights[vi] = [("wrist_chain_l_01", 1.0 - w2), ("wrist_chain_l_02", w2)]
            else:
                raw_weights[vi] = [("wrist_chain_l_02", 1.0)]
            continue
        if p.z > 2.52:
            r_ap = math.hypot(p.x - eye_center.x, p.z - eye_center.z)
            raw_weights[vi] = [("head", 0.85), ("eyeball_core", 0.15)] if (p.y < eye_center.y - 0.04 and r_ap < 0.13) else soft_weights(p, spine_segs[-3:], 30.0, 3)
            continue
        arm_x_thresh = 0.422 if p.z < 1.66 else (0.422 - 0.062 * smoothstep((p.z - 1.66) / 0.38))
        if p.x > arm_x_thresh and 1.06 < p.z < 2.24:
            raw_weights[vi] = soft_weights(p, arm_l_segs + ([("spine_05", p_sp5, p_neck1)] if p.z > 1.94 and p.x < 0.48 else []), 25.0, 4)
            continue
        if p.x < -arm_x_thresh and 1.06 < p.z < 2.24:
            raw_weights[vi] = soft_weights(p, arm_r_segs + ([("spine_05", p_sp5, p_neck1)] if p.z > 1.94 and p.x > -0.48 else []), 25.0, 4)
            continue
        if p.z < 1.38:
            if p.z < 0.85:
                raw_weights[vi] = soft_weights(p, leg_l_segs if p.x >= 0.0 else leg_r_segs, 28.0, 3)
            else:
                if p.x > 0.08: segs = leg_l_segs[:2] + [("pelvis", p_pelvis - Vector((0,0,0.08)), p_sp1)]
                elif p.x < -0.08: segs = leg_r_segs[:2] + [("pelvis", p_pelvis - Vector((0,0,0.08)), p_sp1)]
                else: segs = [("pelvis", p_pelvis - Vector((0,0,0.08)), p_sp1), leg_l_segs[0], leg_r_segs[0]]
                raw_weights[vi] = soft_weights(p, segs, 16.0, 4)
            continue
        segs = list(spine_segs)
        if p.z > 1.92:
            if p.x > 0.14: segs.extend(arm_l_segs[:2])
            elif p.x < -0.14: segs.extend(arm_r_segs[:2])
        raw_weights[vi] = soft_weights(p, segs, 19.0, 4)

    adj = {v.index: [] for v in body_obj.data.vertices}
    for e in body_obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        pa, pb = body_obj.data.vertices[a].co, body_obj.data.vertices[b].co
        if pa.z < 1.05 and pb.z < 1.05 and pa.x * pb.x < -0.002: continue
        if (pa.x > 0.642) != (pb.x > 0.642) and pa.z < 1.35: continue
        if pa.z < 1.66 and pb.z < 1.66 and ((abs(pa.x) > 0.422) != (abs(pb.x) > 0.422)): continue
        adj[a].append(b); adj[b].append(a)

    w_dicts = {vi: dict(wl) for vi, wl in raw_weights.items()}
    for _ in range(6):
        nxt = {}
        for vi, wd in w_dicts.items():
            nbs = adj[vi]
            if not nbs: nxt[vi] = wd; continue
            acc = {bn: w * 0.55 for bn, w in wd.items()}
            inv_n = 0.45 / len(nbs)
            for nb in nbs:
                for bn, w in w_dicts[nb].items():
                    acc[bn] = acc.get(bn, 0.0) + w * inv_n
            top = sorted(acc.items(), key=lambda x: x[1], reverse=True)[:4]
            s = sum(w for _, w in top)
            nxt[vi] = {bn: w / s for bn, w in top} if s > 1e-9 else wd
        w_dicts = nxt

    for vi, wd in w_dicts.items():
        for bn, w in wd.items():
            if w > 1e-4: get_bvg(bn).add([vi], w, "REPLACE")

    grip_ring_obj.vertex_groups.clear()
    grip_ring_obj.vertex_groups.new(name="lantern_grip_r").add(list(range(len(grip_ring_obj.data.vertices))), 1.0, "REPLACE")

    all_char_meshes = [body_obj, grip_ring_obj, chain_obj] + lantern_objs
    for mo in all_char_meshes:
        mo.parent = arm_obj
        for mod in list(mo.modifiers):
            if mod.type == "ARMATURE": mo.modifiers.remove(mod)
        amod = mo.modifiers.new("Armature", "ARMATURE")
        amod.object = arm_obj
        amod.use_vertex_groups = True

    print(f"[Rig] Built {bone_count}-bone skeleton & bound {len(all_char_meshes)} meshes", flush=True)
    return arm_obj, all_char_meshes


# ==============================================================================
# STAGE 5: EXPORT LOD0/1/2 + 8-PANEL CYCLES QA
# ==============================================================================
def export_fbx(arm_obj, meshes, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    for o in meshes:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, add_leaf_bones=False, armature_nodetype="NULL",
        mesh_smooth_type="FACE", bake_anim=False, path_mode="COPY",
        embed_textures=False, use_tspace=True, colors_type="SRGB",
    )
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    print(f"[Export] {out_path.name}: {tris:,} tris ({out_path.stat().st_size/1024:.1f} KB)", flush=True)
    return tris


def export_decimated_lod(arm_obj, base_meshes, ratio_body, ratio_prop, out_path: Path):
    clones = []
    for o in base_meshes:
        c = o.copy(); c.data = o.data.copy()
        bpy.context.collection.objects.link(c); c.parent = arm_obj
        if "CrackedGlass" not in o.name and "ArcaneCores" not in o.name:
            r = ratio_body if "Body" in o.name else ratio_prop
            for mod in list(c.modifiers): c.modifiers.remove(mod)
            md = c.modifiers.new("LODDec", "DECIMATE"); md.ratio = r
            bpy.context.view_layer.objects.active = c
            bpy.ops.object.modifier_apply(modifier=md.name)
            c.modifiers.new("Armature", "ARMATURE").object = arm_obj
        clones.append(c)
    tris = export_fbx(arm_obj, clones, out_path)
    for c in clones:
        me = c.data
        bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)
    return tris


def render_8panel_cycles_qa(arm_obj, chain_meta):
    REV_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QA_World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.04, 0.05, 0.068, 1.0)
    wbg.inputs["Strength"].default_value = 0.62
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0.0, 0.0, 0.0))
    fl = bpy.context.active_object; fl.name = "QA_Floor"
    fl_mat = bpy.data.materials.new("QA_FloorMat"); fl_mat.use_nodes = True
    fbsdf = fl_mat.node_tree.nodes["Principled BSDF"]
    fbsdf.inputs["Base Color"].default_value = (0.065, 0.075, 0.09, 1.0)
    fbsdf.inputs["Roughness"].default_value = 0.56
    fl.data.materials.append(fl_mat)

    def add_light(name, ltype, loc, tgt, energy, size, color):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy; ld.color = color
        if ltype == "AREA": ld.size = size
        elif ltype == "POINT": ld.shadow_soft_size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo); lo.location = Vector(loc)
        if ltype == "AREA":
            lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    add_light("QA_Key", "AREA", (2.5, -3.7, 3.6), (0.0, 0.0, 1.45), 420.0, 2.2, (0.98, 0.96, 0.92))
    add_light("QA_Fill", "AREA", (-3.0, -2.2, 2.1), (0.0, 0.0, 1.30), 180.0, 2.5, (0.78, 0.88, 1.00))
    add_light("QA_Rim", "AREA", (-0.4, +3.8, 3.3), (0.0, 0.0, 1.60), 360.0, 1.8, (0.76, 0.90, 1.00))
    add_light("QA_BackFill", "AREA", (1.6, +3.4, 2.0), (0.0, 0.0, 1.40), 210.0, 2.2, (0.95, 0.94, 0.92))
    l_center = sum((c["lpos"] + c["axis"] * 0.20 for c in chain_meta), Vector((0,0,0))) / len(chain_meta)
    add_light("QA_LanternGlow", "POINT", l_center, l_center, 48.0, 0.32, (0.40, 0.88, 1.00))

    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.18, depth=1.55, location=(1.15, 0.0, 0.775))
    ref_body = bpy.context.active_object; ref_body.name = "QA_Human180_Body"
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.125, location=(1.15, 0.0, 1.675))
    ref_head = bpy.context.active_object; ref_head.name = "QA_Human180_Head"
    ref_mat = bpy.data.materials.new("QA_RefMat"); ref_mat.use_nodes = True
    ref_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.50, 0.36, 1.0)
    ref_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.70
    ref_body.data.materials.append(ref_mat); ref_head.data.materials.append(ref_mat)

    cam_d = bpy.data.cameras.new("QA_Cam")
    cam_o = bpy.data.objects.new("QA_Cam", cam_d)
    scene.collection.objects.link(cam_o); scene.camera = cam_o

    def shoot(fname, loc, tgt, lens=48.0):
        cam_d.lens = lens; cam_o.location = Vector(loc)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)

    shoot("p1_front_scale290.png", (0.28, -5.05, 1.52), (0.22, 0.0, 1.44), lens=48.0)
    ref_body.hide_render = True; ref_head.hide_render = True
    shoot("p2_front34_hero.png",   (-2.75, -3.85, 1.56), (-0.15, 0.0, 1.44), lens=48.0)
    shoot("p3_back_hero.png",      (-0.40, +4.75, 1.56), (-0.10, 0.0, 1.44), lens=48.0)
    shoot("p4_side_right.png",     (-4.80, -0.35, 1.46), (-0.15, 0.0, 1.42), lens=48.0)
    shoot("p5_macro_fist_shin.png",(-1.55, -1.85, 0.88), (-0.52, 0.00, 0.72), lens=50.0)
    shoot("p6_macro_8lanterns.png",(l_center.x - 1.15, l_center.y - 1.25, l_center.z + 0.05), l_center, lens=54.0)
    shoot("p7_macro_eyeball.png",  (-0.52, -1.32, 2.58), (0.0, -0.05, 2.48), lens=54.0)

    # Panel 8: Live Articulated Swing Pose Test
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    def rot_pb(name, rx_deg, ry_deg, rz_deg):
        if name in pb:
            pb[name].rotation_mode = "XYZ"
            pb[name].rotation_euler = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ")

    rot_pb("spine_02",  8,  0, -10)
    rot_pb("spine_04",  6,  0,  -8)
    rot_pb("head",     -6,  0,  14)
    rot_pb("thigh_l",  24,  0,   0)
    rot_pb("calf_l",  -28,  0,   0)
    rot_pb("thigh_r", -18,  0,   0)
    rot_pb("calf_r",  -10,  0,   0)
    rot_pb("upperarm_r", 28, -16, -12)
    rot_pb("lowerarm_r", 18,   0,   0)
    rot_pb("upperarm_l",-18,  14,  10)
    rot_pb("lowerarm_l", 24,   0,   0)
    rot_pb("wrist_chain_l_01", -24, 15, 0)
    rot_pb("wrist_chain_l_02", -18, 12, 0)

    for i in range(1, LANTERN_COUNT + 1):
        sw_x = -20.0 - (i % 4) * 3.5
        sw_y = -10.0 + ((i - 1) % 3 - 1) * 5.0
        rot_pb(f"lantern_chain_{i:02d}_a", sw_x * 0.55, sw_y * 0.55, 0.0)
        rot_pb(f"lantern_chain_{i:02d}_b", sw_x * 0.45, sw_y * 0.45, 0.0)
        rot_pb(f"lantern_{i:02d}",         sw_x * 0.25, sw_y * 0.20, 0.0)

    bpy.context.view_layer.update()
    shoot("p8_pose_chain_swing.png", (-2.60, -4.05, 1.56), (-0.18, 0.0, 1.40), lens=46.0)

    for b in pb:
        b.rotation_euler = (0.0, 0.0, 0.0); b.location = (0.0, 0.0, 0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    for o in list(bpy.data.objects):
        if o.name.startswith("QA_"):
            bpy.data.objects.remove(o, do_unlink=True)
    print(f"[QA] Rendered all 8 V2 Cycles panels -> {REV_DIR}", flush=True)


def main():
    SRC_ROOT.mkdir(parents=True, exist_ok=True)
    TEX_OUT.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    out_bc, out_n, out_orm, iron_bc, iron_n, iron_orm = prepare_textures()
    body_mat = build_pbr_mat("M_ChainWatcher_Body", out_bc, out_n, out_orm, roughness_mult=1.0, normal_strength=1.15)
    eye_mat = build_pbr_mat(
        "M_ChainWatcher_Eyeball", out_bc, out_n, out_orm,
        roughness_mult=0.22, normal_strength=0.65, coat_weight=1.0, coat_roughness=0.12,
        emissive_tint=(0.42, 0.04, 0.12), emissive_strength=0.22,
    )

    body_obj, grip_center, eye_center, leg_slices = import_and_surgically_clean_body(body_mat, eye_mat)
    tpl_parts, tpl_dims, mat_iron = build_aaa_gothic_lantern_template(iron_bc, iron_n, iron_orm)
    grip_ring_obj = build_heavy_fist_shackle(grip_center, mat_iron)
    poses, phys_stats = solve_8_lanterns_real_gravity_physics(grip_center, tpl_dims, leg_slices)
    lantern_objs, chain_obj, chain_meta = instantiate_8_physics_lanterns_and_taut_chains(tpl_parts, poses, mat_iron)
    arm_obj, all_meshes = build_armature_and_bind(body_obj, grip_ring_obj, lantern_objs, chain_obj, grip_center, eye_center, chain_meta)

    lod0_tris = export_fbx(arm_obj, all_meshes, EXPORT_DIR / "SK_ChainWatcher_LOD0.fbx")
    lod1_tris = export_decimated_lod(arm_obj, all_meshes, 0.48, 0.50, EXPORT_DIR / "SK_ChainWatcher_LOD1.fbx")
    lod2_tris = export_decimated_lod(arm_obj, all_meshes, 0.22, 0.26, EXPORT_DIR / "SK_ChainWatcher_LOD2.fbx")

    render_8panel_cycles_qa(arm_obj, chain_meta)

    master_blend = SRC_ROOT / "ChainWatcher_Master_V2_2.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"[Save] {master_blend}", flush=True)

    receipt = {
        "monster": "ChainWatcher",
        "version": "V2_2_GrapeCluster6",
        "target_height_cm": 290.0,
        "lantern_count": LANTERN_COUNT,
        "lantern_dims_cm": [round(tpl_dims[0]*100, 1), round(tpl_dims[1]*100, 1), round(tpl_dims[2]*100, 1)],
        "xpbd_physics_stats": phys_stats,
        "bone_count": len(arm_obj.data.bones),
        "lod_tris": {"LOD0": lod0_tris, "LOD1": lod1_tris, "LOD2": lod2_tris},
        "exports": {
            "master_blend": str(master_blend),
            "LOD0": str(EXPORT_DIR / "SK_ChainWatcher_LOD0.fbx"),
            "LOD1": str(EXPORT_DIR / "SK_ChainWatcher_LOD1.fbx"),
            "LOD2": str(EXPORT_DIR / "SK_ChainWatcher_LOD2.fbx"),
            "qa_sheet": str(REV_DIR / "Sheet_ChainWatcher_V2_2_BlenderQA.png"),
        },
    }
    with open(PROD_DIR / "chain_watcher_v2_2_blender_receipt.json", "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2, ensure_ascii=False)
    print("STEP1_CHAINWATCHER_V2_2_PASS", flush=True)


if __name__ == "__main__":
    main()
