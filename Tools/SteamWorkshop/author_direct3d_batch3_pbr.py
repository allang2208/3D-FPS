"""Blender 5.1 Real-Photo Triplanar 4K Supersampled->2K PBR Authoring for SteamWorkshop Direct3D Batch 3 (R3 Standard).

Processes the 4 Colab L4 Direct3D-V3 1024-res sculpted meshes into UE 5.8 Nanite-ready assets
matching the exact R3 quality bar (82-deg cohesive UV + real 2K workshop photo box projection +
4096x4096 OPTIX bake -> Lanczos-supersampled & unit-renormalized 2048x2048 _BC / _N / _ORM):
  1. SM_SW_AnvilOnOakStump      (95 cm H  — horned forged anvil + chained iron-banded oak stump + hammer)
  2. SM_SW_OilBarrelPallet      (108 cm H — riveted oak oil barrel + brass pump + copper funnel + cast-iron canister + wrench on pallet)
  3. SM_SW_SteamPipeValvePile   (88 cm H  — bolted-flange cast-iron steam pipes + brass collar + spoked valve + chain on timber skids)
  4. SM_SW_OpenToolSupplyCrate  (62 cm H  — iron-bound oak crate + hemp rope handles/coil + brass oil cans + steel gears & wrenches)
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

if "--stitch" not in sys.argv:
    import bpy
    from mathutils import Vector

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from author_direct3d_batch1_pbr import srgb_to_lin, transfer_vcols_lp_to_hp, write_vertex_color
    from author_direct3d_batch2_pbr import segment_pieces_by_crease, smoothstep
    from upgrade_direct3d_props_r3 import (
        BLEND_DIR,
        D3D_ROOT,
        EXP_DIR,
        SRC_BASE,
        TEX_DIR,
        add_photo_box_pbr,
        bake_4k_supersampled,
        enable_optix_bake,
        export_clean_fbx,
        import_and_prepare_clean_uv,
        wire_final_pbr,
    )
else:
    SRC_BASE = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")

REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/SteamWorkshop")
QA_TMP  = REV_DIR / "Batch3_PBR_Tmp"
QA_TMP.mkdir(parents=True, exist_ok=True)


def _laplacian_protrusion(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray, iters: int = 3) -> np.ndarray:
    """Compute signed outward surface protrusion along vertex normal (positive = raised hoop/strap/chain/rivet!)."""
    n = len(co)
    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(ne, 2)
    u, v = ev[:, 0], ev[:, 1]
    sm = co.copy()
    cnt = np.zeros(n, dtype=np.float32)
    np.add.at(cnt, u, 1.0); np.add.at(cnt, v, 1.0)
    cnt = np.maximum(cnt, 1.0)[:, None]
    for _ in range(iters):
        acc = np.zeros_like(sm)
        np.add.at(acc, u, sm[v]); np.add.at(acc, v, sm[u])
        sm = 0.5 * sm + 0.5 * (acc / cnt)
    return np.sum((co - sm) * nrm, axis=1)


# =============================================================================
# 1. SM_SW_AnvilOnOakStump Masks & Real-Photo PBR
#    MatMask: R=DarkForgeIron (anvil/bands/chain), G=PolishedSteel (anvil face/horn), B=RustCrevice, A=1
#    (1 - max(R,G) = Weathered Bark/End-Grain Oak Stump!)
# =============================================================================
def compute_masks_anvil(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray) -> np.ndarray:
    n = len(co)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    protr = _laplacian_protrusion(me, co, nrm, iters=4)

    # Oak stump center around (+0.055, +0.055), top at z ~ 0.545m
    r_stump = np.hypot(x - 0.055, y - 0.055)
    # 1) Anvil body above stump top (z > 0.548m, excluding wooden hammer handle on +X side z in 0.54..0.64)
    is_anvil = smoothstep(0.535, 0.562, z)
    # Detect wooden hammer handle lying on stump top (+X side, low z in 0.53..0.63, away from anvil waist)
    hammer_wood = smoothstep(0.14, 0.21, x) * smoothstep(0.52, 0.55, z) * (1.0 - smoothstep(0.60, 0.65, z)) * smoothstep(-0.18, -0.04, y) * (1.0 - smoothstep(0.16, 0.26, y))
    is_anvil = np.clip(is_anvil * (1.0 - hammer_wood * 0.92), 0.0, 1.0)

    # 2) Two horizontal iron bands around oak stump (z ~ 0.135m & z ~ 0.425m) + protruding hanging iron chains!
    band_lo = np.exp(-((z - 0.132) / 0.030) ** 2) * smoothstep(0.28, 0.34, r_stump)
    band_hi = np.exp(-((z - 0.415) / 0.032) ** 2) * smoothstep(0.28, 0.34, r_stump)
    # Chain draped along stump upper rim (z in 0.46..0.555) & hanging vertical chain links (protrusion > 0.004m)
    chain_rim = smoothstep(0.465, 0.515, z) * (1.0 - smoothstep(0.548, 0.580, z)) * smoothstep(0.22, 0.30, r_stump) * smoothstep(0.0012, 0.0055, protr)
    chain_hang = smoothstep(0.16, 0.24, z) * (1.0 - smoothstep(0.48, 0.53, z)) * smoothstep(0.32, 0.37, r_stump) * smoothstep(0.0032, 0.0085, protr)

    iron = np.clip(np.maximum.reduce([is_anvil, band_lo * 0.95, band_hi * 0.95, chain_rim, chain_hang]), 0.0, 1.0)

    # 3) Burnished polished steel on flat anvil striking face (z > 0.895, nrm.z > 0.72) & smooth horn (-Y, z > 0.76)
    top_face = smoothstep(0.885, 0.925, z) * smoothstep(0.65, 0.88, nrm[:, 2])
    horn_tip = smoothstep(-0.14, -0.34, y) * smoothstep(0.75, 0.83, z)
    polished = np.clip(np.maximum(top_face, horn_tip * 0.82) * is_anvil, 0.0, 1.0)

    # 4) Rust crevices in anvil waist (z 0.56..0.76), chain links, and stump bottom bands
    rust_crev = np.clip(
        (smoothstep(0.54, 0.62, z) * (1.0 - smoothstep(0.74, 0.84, z)) * 0.55
         + np.maximum(chain_rim, chain_hang) * 0.55
         + np.maximum(band_lo, band_hi) * 0.38) * iron,
        0.0, 1.0,
    )
    return np.stack([iron, polished, rust_crev, np.ones(n, np.float32)], axis=-1).astype(np.float32)


def build_photo_anvil_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord"); geom = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 24; ao.inputs["Distance"].default_value = 0.22

    # Real 2K photo PBR layers in physical meters
    wd_bc, _, wd_rgh, _, wd_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_V32_Timber",  tile_m=0.65)
    fe_bc, _, fe_rgh, _, fe_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_ForgeIron",   tile_m=0.48)
    ru_bc, _, ru_rgh, _, ru_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_RustCrust",   tile_m=0.40)

    # Rich dark weathered oak stump (warmer end-grain top vs darker aged bark sides)
    wd_dark = nt.nodes.new("ShaderNodeMix"); wd_dark.data_type = "RGBA"; wd_dark.blend_type = "MULTIPLY"; wd_dark.inputs["Factor"].default_value = 0.85
    nt.links.new(wd_bc, wd_dark.inputs["A"]); wd_dark.inputs["B"].default_value = srgb_to_lin(0.68, 0.56, 0.44)

    # Dark hammered forge iron + rust pockets + burnished bright steel face/horn
    fe_tint = nt.nodes.new("ShaderNodeMix"); fe_tint.data_type = "RGBA"; fe_tint.blend_type = "MULTIPLY"; fe_tint.inputs["Factor"].default_value = 0.72
    nt.links.new(fe_bc, fe_tint.inputs["A"]); fe_tint.inputs["B"].default_value = srgb_to_lin(0.50, 0.51, 0.54)

    fe_ru = nt.nodes.new("ShaderNodeMix"); fe_ru.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Blue"], fe_ru.inputs["Factor"])
    nt.links.new(fe_tint.outputs["Result"], fe_ru.inputs["A"]); nt.links.new(ru_bc, fe_ru.inputs["B"])

    # Burnished steel striking face
    steel_bc = nt.nodes.new("ShaderNodeMix"); steel_bc.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Green"], steel_bc.inputs["Factor"])
    nt.links.new(fe_ru.outputs["Result"], steel_bc.inputs["A"]); steel_bc.inputs["B"].default_value = srgb_to_lin(0.56, 0.57, 0.59)

    # Subtle bright metallic edge highlight on anvil edges & chain links
    er = nt.nodes.new("ShaderNodeValToRGB")
    er.color_ramp.elements[0].position = 0.512; er.color_ramp.elements[0].color = (0, 0, 0, 1)
    er.color_ramp.elements[1].position = 0.562; er.color_ramp.elements[1].color = (0.48, 0.48, 0.48, 1)
    nt.links.new(geom.outputs["Pointiness"], er.inputs["Fac"])
    edge_fe = nt.nodes.new("ShaderNodeMix"); edge_fe.data_type = "RGBA"
    nt.links.new(er.outputs["Color"], edge_fe.inputs["Factor"])
    nt.links.new(steel_bc.outputs["Result"], edge_fe.inputs["A"]); edge_fe.inputs["B"].default_value = srgb_to_lin(0.64, 0.65, 0.67)

    # Blend Wood Stump vs Iron/Anvil
    c_main = nt.nodes.new("ShaderNodeMix"); c_main.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], c_main.inputs["Factor"])
    nt.links.new(wd_dark.outputs["Result"], c_main.inputs["A"]); nt.links.new(edge_fe.outputs["Result"], c_main.inputs["B"])

    ao_m = nt.nodes.new("ShaderNodeMix"); ao_m.data_type = "RGBA"; ao_m.blend_type = "MULTIPLY"; ao_m.inputs["Factor"].default_value = 0.58
    nt.links.new(c_main.outputs["Result"], ao_m.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness: Oak 0.78..0.92 | Forge Iron 0.48..0.68 | Rust 0.84 | Burnished face 0.30..0.42
    r_fe = nt.nodes.new("ShaderNodeMix"); r_fe.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], r_fe.inputs["Factor"]); r_fe.inputs["A"].default_value = 0.54; nt.links.new(ru_rgh, r_fe.inputs["B"])
    r_st = nt.nodes.new("ShaderNodeMix"); r_st.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Green"], r_st.inputs["Factor"]); nt.links.new(r_fe.outputs["Result"], r_st.inputs["A"]); r_st.inputs["B"].default_value = 0.34
    r_wd = nt.nodes.new("ShaderNodeMapRange"); r_wd.inputs["To Min"].default_value = 0.76; r_wd.inputs["To Max"].default_value = 0.94
    nt.links.new(wd_rgh, r_wd.inputs["Value"])
    r_all = nt.nodes.new("ShaderNodeMix"); r_all.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], r_all.inputs["Factor"]); nt.links.new(r_wd.outputs["Result"], r_all.inputs["A"]); nt.links.new(r_st.outputs["Result"], r_all.inputs["B"])
    nt.links.new(r_all.outputs["Result"], bsdf.inputs["Roughness"])

    # Metallic: 0 on wood, 0.88 on iron (reduced by rust), 0.95 on polished face
    m_inv_ru = nt.nodes.new("ShaderNodeMath"); m_inv_ru.operation = "SUBTRACT"; m_inv_ru.inputs[0].default_value = 1.0
    nt.links.new(sep_m.outputs["Blue"], m_inv_ru.inputs[1])
    m_fe = nt.nodes.new("ShaderNodeMath"); m_fe.operation = "MULTIPLY"
    nt.links.new(sep_m.outputs["Red"], m_fe.inputs[0]); nt.links.new(m_inv_ru.outputs["Value"], m_fe.inputs[1])
    m_sc = nt.nodes.new("ShaderNodeMath"); m_sc.operation = "MULTIPLY"; m_sc.inputs[1].default_value = 0.90; m_sc.use_clamp = True
    nt.links.new(m_fe.outputs["Value"], m_sc.inputs[0])
    nt.links.new(m_sc.outputs["Value"], bsdf.inputs["Metallic"])

    # Crisp photographic micro-bump (deep oak bark grain vs hammered forge iron pitting!)
    h_fe = nt.nodes.new("ShaderNodeMix"); h_fe.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], h_fe.inputs["Factor"]); nt.links.new(fe_h, h_fe.inputs["A"]); nt.links.new(ru_h, h_fe.inputs["B"])
    h_all = nt.nodes.new("ShaderNodeMix"); h_all.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], h_all.inputs["Factor"]); nt.links.new(wd_h, h_all.inputs["A"]); nt.links.new(h_fe.outputs["Result"], h_all.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.85; bump.inputs["Distance"].default_value = 0.011
    nt.links.new(h_all.outputs["Result"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# =============================================================================
# 2. SM_SW_OilBarrelPallet Masks & Real-Photo PBR (R3.2 Macro-Crisp Overhaul)
#    - Zero wrench bleed onto pallet planks (strictly z > PALLET_TOP_Z + 3.5mm!)
#    - Knife-sharp 4 riveted iron barrel hoops + subtle stave-groove AO (zero black smears!)
#    - Continuous VERTICAL oak barrel staves (T_SW_V32_Timber + per-stave variation + vertical fiber bump!)
#    - Readable gunmetal forged iron (hoops, ribbed canister, wrench) + gleaming brass pump & copper funnel!
#    MatMask: R=ForgedIron (hoops+canister+wrench), G=AgedBrass (pump), B=OxidizedCopper (funnel), A=IsBarrelBody (1=vertical staves, 0=horizontal pallet)
# =============================================================================
def compute_masks_oil_barrel(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray) -> np.ndarray:
    n = len(co)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    protr = _laplacian_protrusion(me, co, nrm, iters=3)

    # 1) Cast-iron ribbed grease canister on +X (cleanly separated from barrel & pallet top z=0.1429m!)
    canister = (
        smoothstep(0.112, 0.128, x)
        * smoothstep(-0.105, -0.075, y)
        * smoothstep(0.1435, 0.1475, z)
        * (1.0 - smoothstep(0.555, 0.585, z))
    )
    # 2) Open-end forged steel wrench STRICTLY above flat pallet top plane (PALLET_TOP_Z max = 0.1429m -> ZERO plank bleed!)
    wrench = (
        smoothstep(0.035, 0.052, x)
        * (1.0 - smoothstep(-0.075, -0.045, y))
        * smoothstep(0.1448, 0.1478, z)
        * (1.0 - smoothstep(0.200, 0.215, z))
    )
    # 3) Barrel 4 knife-sharp riveted iron hoops: exact 4 sculpted hoop Z-bands refined by outward protrusion!
    in_barrel = (1.0 - smoothstep(0.105, 0.125, x)) * smoothstep(0.144, 0.152, z) * (1.0 - smoothstep(0.778, 0.790, z))
    r_bar = np.hypot(x - (-0.1254), y - (-0.0154))
    side_wall = (1.0 - smoothstep(0.52, 0.74, np.abs(nrm[:, 2]))) * smoothstep(0.195, 0.215, r_bar)

    def sharp_band(z0: float, z1: float) -> np.ndarray:
        return smoothstep(z0 - 0.0035, z0 + 0.0035, z) * (1.0 - smoothstep(z1 - 0.0035, z1 + 0.0035, z))

    # Measured radial peaks from exact 90k barrel mesh: 4 riveted hoops around barrel wall
    hoop_bands = np.maximum.reduce([
        sharp_band(0.236, 0.280),
        sharp_band(0.342, 0.388),
        sharp_band(0.542, 0.586),
        sharp_band(0.660, 0.704),
    ])
    # Require slight positive radial/surface convexity on hoop lip so stave recesses stay clean wood!
    hoops = in_barrel * side_wall * hoop_bands * smoothstep(-0.0008, 0.0012, protr)

    iron = np.clip(np.maximum.reduce([canister, wrench, hoops]), 0.0, 1.0)

    # 4) Brass Pump (x < -0.140) vs Oxidized Copper Funnel (x >= -0.140)
    #    Exclude the raised wooden barrel chime rim (r_bar >= 0.175 & z <= 0.824) so the barrel rim stays 100% oak wood!
    above_head = smoothstep(0.790, 0.804, z)
    not_chime_rim = np.maximum(smoothstep(0.818, 0.828, z), 1.0 - smoothstep(0.162, 0.178, r_bar))
    above_bar = above_head * not_chime_rim
    brass  = np.clip(above_bar * (1.0 - smoothstep(-0.150, -0.130, x)), 0.0, 1.0)
    copper = np.clip(above_bar * smoothstep(-0.150, -0.130, x), 0.0, 1.0)

    # Alpha channel: 1.0 on barrel staves (vertical grain), 0.0 on wooden pallet (horizontal grain)
    is_barrel_wood = smoothstep(0.144, 0.152, z) * (1.0 - smoothstep(0.105, 0.130, x))
    return np.stack([iron, brass, copper, is_barrel_wood], axis=-1).astype(np.float32)


def build_photo_oil_barrel_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord"); geom = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.18

    # Continuous weathered oak timber (T_SW_V32_Timber — ZERO short horizontal parquet seams!)
    # Vertical mapping for barrel staves (rot Y=90 deg so plank fibers run cleanly top-to-bottom along Z!)
    mp_v = nt.nodes.new("ShaderNodeMapping")
    mp_v.inputs["Rotation"].default_value = (0.0, math.radians(90.0), 0.0)
    nt.links.new(tex_co.outputs["Object"], mp_v.inputs["Vector"])
    wdv_bc, _, wdv_rgh, _, wdv_h = add_photo_box_pbr(nt, mp_v.outputs["Vector"], "T_SW_V32_Timber", tile_m=0.88, blend=0.18)

    # Horizontal mapping for pallet slats
    wdh_bc, _, wdh_rgh, _, wdh_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_V32_Timber", tile_m=0.82, blend=0.18)

    # Combine horizontal pallet wood & vertical barrel stave wood via MatMask.Alpha
    wd_raw = nt.nodes.new("ShaderNodeMix"); wd_raw.data_type = "RGBA"
    nt.links.new(mask.outputs["Alpha"], wd_raw.inputs["Factor"])
    nt.links.new(wdh_bc, wd_raw.inputs["A"]); nt.links.new(wdv_bc, wd_raw.inputs["B"])

    # High-frequency stretched wood fiber grain (vertical on barrel, horizontal on pallet) for razor-sharp macro detail!
    mp_fv = nt.nodes.new("ShaderNodeMapping"); mp_fv.inputs["Scale"].default_value = (68.0, 68.0, 9.5)
    nt.links.new(tex_co.outputs["Object"], mp_fv.inputs["Vector"])
    n_fv = nt.nodes.new("ShaderNodeTexNoise"); n_fv.inputs["Scale"].default_value = 1.6; n_fv.inputs["Detail"].default_value = 12.0; n_fv.inputs["Roughness"].default_value = 0.72
    nt.links.new(mp_fv.outputs["Vector"], n_fv.inputs["Vector"])

    mp_fh = nt.nodes.new("ShaderNodeMapping"); mp_fh.inputs["Scale"].default_value = (10.0, 62.0, 62.0)
    nt.links.new(tex_co.outputs["Object"], mp_fh.inputs["Vector"])
    n_fh = nt.nodes.new("ShaderNodeTexNoise"); n_fh.inputs["Scale"].default_value = 1.6; n_fh.inputs["Detail"].default_value = 12.0; n_fh.inputs["Roughness"].default_value = 0.72
    nt.links.new(mp_fh.outputs["Vector"], n_fh.inputs["Vector"])

    n_fib = nt.nodes.new("ShaderNodeMix"); n_fib.data_type = "FLOAT"
    nt.links.new(mask.outputs["Alpha"], n_fib.inputs["Factor"])
    nt.links.new(n_fh.outputs["Fac"], n_fib.inputs["A"]); nt.links.new(n_fv.outputs["Fac"], n_fib.inputs["B"])

    # Warm rich oil-seasoned oak tint modulated by crisp wood fiber ridges
    fib_mod = nt.nodes.new("ShaderNodeMapRange"); fib_mod.inputs["To Min"].default_value = 0.76; fib_mod.inputs["To Max"].default_value = 1.18
    nt.links.new(n_fib.outputs["Result"], fib_mod.inputs["Value"])
    wd_t0 = nt.nodes.new("ShaderNodeMix"); wd_t0.data_type = "RGBA"; wd_t0.blend_type = "MULTIPLY"; wd_t0.inputs["Factor"].default_value = 0.88
    nt.links.new(wd_raw.outputs["Result"], wd_t0.inputs["A"]); wd_t0.inputs["B"].default_value = srgb_to_lin(0.76, 0.56, 0.40)
    wd_col = nt.nodes.new("ShaderNodeMix"); wd_col.data_type = "RGBA"; wd_col.blend_type = "MULTIPLY"; wd_col.inputs["Factor"].default_value = 0.75
    nt.links.new(wd_t0.outputs["Result"], wd_col.inputs["A"]); nt.links.new(fib_mod.outputs["Result"], wd_col.inputs["B"])

    # Grounded Victorian forged gunmetal iron (matches Anvil & SteamPipeValvePile dark iron — ZERO bright speckle!)
    fe_bc, _, fe_rgh, _, fe_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_ForgeIron", tile_m=0.44, blend=0.22)
    ru_bc, _, _,      _, ru_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_RustCrust", tile_m=0.36, blend=0.22)

    fe_lift = nt.nodes.new("ShaderNodeMix"); fe_lift.data_type = "RGBA"
    fe_lift.inputs["Factor"].default_value = 0.42
    nt.links.new(fe_bc, fe_lift.inputs["A"]); fe_lift.inputs["B"].default_value = srgb_to_lin(0.28, 0.29, 0.32)

    er = nt.nodes.new("ShaderNodeValToRGB")
    er.color_ramp.elements[0].position = 0.512; er.color_ramp.elements[0].color = (0, 0, 0, 1)
    er.color_ramp.elements[1].position = 0.558; er.color_ramp.elements[1].color = (0.50, 0.50, 0.50, 1)
    nt.links.new(geom.outputs["Pointiness"], er.inputs["Fac"])
    fe_edge = nt.nodes.new("ShaderNodeMix"); fe_edge.data_type = "RGBA"
    nt.links.new(er.outputs["Color"], fe_edge.inputs["Factor"])
    nt.links.new(fe_lift.outputs["Result"], fe_edge.inputs["A"]); fe_edge.inputs["B"].default_value = srgb_to_lin(0.50, 0.51, 0.54)

    # Subtle warm rust strictly inside concave rivet/rib crevices (inv AO * noise)
    n_pat = nt.nodes.new("ShaderNodeTexNoise"); n_pat.inputs["Scale"].default_value = 24.0; n_pat.inputs["Detail"].default_value = 10.0
    nt.links.new(tex_co.outputs["Object"], n_pat.inputs["Vector"])
    inv_ao = nt.nodes.new("ShaderNodeMath"); inv_ao.operation = "SUBTRACT"; inv_ao.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])
    ru_m = nt.nodes.new("ShaderNodeMath"); ru_m.operation = "MULTIPLY"; ru_m.use_clamp = True
    nt.links.new(inv_ao.outputs["Value"], ru_m.inputs[0]); nt.links.new(n_pat.outputs["Fac"], ru_m.inputs[1])
    ru_r = nt.nodes.new("ShaderNodeMapRange"); ru_r.inputs["From Min"].default_value = 0.14; ru_r.inputs["From Max"].default_value = 0.44; ru_r.inputs["To Max"].default_value = 0.46
    nt.links.new(ru_m.outputs["Value"], ru_r.inputs["Value"])
    fe_rust = nt.nodes.new("ShaderNodeMix"); fe_rust.data_type = "RGBA"
    nt.links.new(ru_r.outputs["Result"], fe_rust.inputs["Factor"])
    nt.links.new(fe_edge.outputs["Result"], fe_rust.inputs["A"]); nt.links.new(ru_bc, fe_rust.inputs["B"])

    # Smooth machined Aged Victorian Brass (pump) & Burnished Spun Copper (funnel)
    br_base = nt.nodes.new("ShaderNodeMix"); br_base.data_type = "RGBA"; br_base.inputs["Factor"].default_value = 0.72
    nt.links.new(fe_bc, br_base.inputs["A"]); br_base.inputs["B"].default_value = srgb_to_lin(0.70, 0.52, 0.23)
    cu_base = nt.nodes.new("ShaderNodeMix"); cu_base.data_type = "RGBA"; cu_base.inputs["Factor"].default_value = 0.72
    nt.links.new(fe_bc, cu_base.inputs["A"]); cu_base.inputs["B"].default_value = srgb_to_lin(0.70, 0.36, 0.21)

    c1 = nt.nodes.new("ShaderNodeMix"); c1.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], c1.inputs["Factor"]); nt.links.new(wd_col.outputs["Result"], c1.inputs["A"]); nt.links.new(fe_rust.outputs["Result"], c1.inputs["B"])
    c2 = nt.nodes.new("ShaderNodeMix"); c2.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Green"], c2.inputs["Factor"]); nt.links.new(c1.outputs["Result"], c2.inputs["A"]); nt.links.new(br_base.outputs["Result"], c2.inputs["B"])
    c3 = nt.nodes.new("ShaderNodeMix"); c3.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Blue"], c3.inputs["Factor"]); nt.links.new(c2.outputs["Result"], c3.inputs["A"]); nt.links.new(cu_base.outputs["Result"], c3.inputs["B"])

    # Controlled AO grounding (0.42 instead of 0.56 so metal crevices stay crisp & never crush to mud!)
    ao_m = nt.nodes.new("ShaderNodeMix"); ao_m.data_type = "RGBA"; ao_m.blend_type = "MULTIPLY"; ao_m.inputs["Factor"].default_value = 0.42
    nt.links.new(c3.outputs["Result"], ao_m.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])

    # Metallic
    m_gb = nt.nodes.new("ShaderNodeMath"); m_gb.operation = "MAXIMUM"
    nt.links.new(sep_m.outputs["Green"], m_gb.inputs[0]); nt.links.new(sep_m.outputs["Blue"], m_gb.inputs[1])
    m_all = nt.nodes.new("ShaderNodeMath"); m_all.operation = "MAXIMUM"
    nt.links.new(sep_m.outputs["Red"], m_all.inputs[0]); nt.links.new(m_gb.outputs["Value"], m_all.inputs[1])
    m_sc = nt.nodes.new("ShaderNodeMath"); m_sc.operation = "MULTIPLY"; m_sc.inputs[1].default_value = 0.88; m_sc.use_clamp = True
    nt.links.new(m_all.outputs["Value"], m_sc.inputs[0])
    nt.links.new(m_sc.outputs["Value"], bsdf.inputs["Metallic"])

    # Roughness: Oak 0.68..0.86 | Forged Iron 0.40..0.54 (brighter on edges!) | Brass/Copper 0.30..0.40
    wd_rgh_m = nt.nodes.new("ShaderNodeMix"); wd_rgh_m.data_type = "FLOAT"
    nt.links.new(mask.outputs["Alpha"], wd_rgh_m.inputs["Factor"]); nt.links.new(wdh_rgh, wd_rgh_m.inputs["A"]); nt.links.new(wdv_rgh, wd_rgh_m.inputs["B"])
    r_wd = nt.nodes.new("ShaderNodeMapRange"); r_wd.inputs["To Min"].default_value = 0.68; r_wd.inputs["To Max"].default_value = 0.88
    nt.links.new(wd_rgh_m.outputs["Result"], r_wd.inputs["Value"])
    r_fe = nt.nodes.new("ShaderNodeMix"); r_fe.data_type = "FLOAT"
    nt.links.new(er.outputs["Color"], r_fe.inputs["Factor"]); r_fe.inputs["A"].default_value = 0.48; r_fe.inputs["B"].default_value = 0.30
    r1 = nt.nodes.new("ShaderNodeMix"); r1.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], r1.inputs["Factor"]); nt.links.new(r_wd.outputs["Result"], r1.inputs["A"]); nt.links.new(r_fe.outputs["Result"], r1.inputs["B"])
    r2 = nt.nodes.new("ShaderNodeMix"); r2.data_type = "FLOAT"
    nt.links.new(m_gb.outputs["Value"], r2.inputs["Factor"]); nt.links.new(r1.outputs["Result"], r2.inputs["A"]); r2.inputs["B"].default_value = 0.34
    nt.links.new(r2.outputs["Result"], bsdf.inputs["Roughness"])

    # Crisp layered micro-bump: deep directional oak fibers | forged steel grain | smooth machined brass/copper (ZERO orange-peel!)
    wd_hb = nt.nodes.new("ShaderNodeMix"); wd_hb.data_type = "FLOAT"
    nt.links.new(mask.outputs["Alpha"], wd_hb.inputs["Factor"]); nt.links.new(wdh_h, wd_hb.inputs["A"]); nt.links.new(wdv_h, wd_hb.inputs["B"])
    wd_h_crisp = nt.nodes.new("ShaderNodeMix"); wd_h_crisp.data_type = "FLOAT"; wd_h_crisp.inputs["Factor"].default_value = 0.45
    nt.links.new(wd_hb.outputs["Result"], wd_h_crisp.inputs["A"]); nt.links.new(n_fib.outputs["Result"], wd_h_crisp.inputs["B"])

    fe_h_clean = nt.nodes.new("ShaderNodeMapRange"); fe_h_clean.inputs["To Min"].default_value = 0.24; fe_h_clean.inputs["To Max"].default_value = 0.76
    nt.links.new(fe_h, fe_h_clean.inputs["Value"])
    br_h_smooth = nt.nodes.new("ShaderNodeMapRange"); br_h_smooth.inputs["To Min"].default_value = 0.45; br_h_smooth.inputs["To Max"].default_value = 0.55
    nt.links.new(fe_h, br_h_smooth.inputs["Value"])
    met_h = nt.nodes.new("ShaderNodeMix"); met_h.data_type = "FLOAT"
    nt.links.new(m_gb.outputs["Value"], met_h.inputs["Factor"]); nt.links.new(fe_h_clean.outputs["Result"], met_h.inputs["A"]); nt.links.new(br_h_smooth.outputs["Result"], met_h.inputs["B"])

    h_all = nt.nodes.new("ShaderNodeMix"); h_all.data_type = "FLOAT"
    nt.links.new(m_all.outputs["Value"], h_all.inputs["Factor"]); nt.links.new(wd_h_crisp.outputs["Result"], h_all.inputs["A"]); nt.links.new(met_h.outputs["Result"], h_all.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.72; bump.inputs["Distance"].default_value = 0.007
    nt.links.new(h_all.outputs["Result"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# =============================================================================
# 3. SM_SW_SteamPipeValvePile Masks & Real-Photo PBR
#    MatMask: R=CastIronPipeAndChain, G=AgedBrassFlangeRim, B=HeavyRustCrevice
#    (1 - max(R,G) = Heavy Squared Oil-Stained Timber Skids!)
# =============================================================================
def compute_masks_pipe_pile(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray) -> np.ndarray:
    n = len(co)
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    protr = _laplacian_protrusion(me, co, nrm, iters=3)
    _, _, conc = segment_pieces_by_crease(me, co, nrm, np.ones(n, dtype=bool), crease_pct=62.0)

    # Squared timber skids sit below z = 0.165m; draped iron chain links stand out on skid sides/edges via high protrusion!
    above_skid = smoothstep(0.145, 0.185, z)
    low_chain = (1.0 - above_skid) * smoothstep(0.0045, 0.0110, protr) * smoothstep(0.035, 0.075, z)
    iron = np.clip(np.maximum(above_skid, low_chain), 0.0, 1.0)

    # Aged brass flange rim accent on the upper front pipe flange (matches 3-view art!)
    # Upper front flange sits around y in [-0.36..-0.18], z in [0.34..0.58], x in [-0.28..+0.08]
    brass_rim = smoothstep(0.32, 0.37, z) * (1.0 - smoothstep(0.56, 0.62, z)) * (1.0 - smoothstep(-0.22, -0.14, y)) * (1.0 - smoothstep(0.04, 0.12, x)) * iron

    # Thick reddish steam-oxide rust in concave flange joints, bolt collars, pipe hollows & chain
    rust = np.clip((conc * 0.72 + (1.0 - smoothstep(0.52, 0.72, z)) * 0.25) * iron * (1.0 - brass_rim * 0.75), 0.0, 1.0)
    return np.stack([iron, brass_rim, rust, np.ones(n, np.float32)], axis=-1).astype(np.float32)


def build_photo_pipe_pile_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord"); geom = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 24; ao.inputs["Distance"].default_value = 0.24

    wd_bc, _, wd_rgh, _, wd_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_V32_Timber",  tile_m=0.62)
    fe_bc, _, fe_rgh, _, fe_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_ForgeIron",   tile_m=0.46)
    ru_bc, _, ru_rgh, _, ru_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_RustCrust",   tile_m=0.38)

    wd_col = nt.nodes.new("ShaderNodeMix"); wd_col.data_type = "RGBA"; wd_col.blend_type = "MULTIPLY"; wd_col.inputs["Factor"].default_value = 0.86
    nt.links.new(wd_bc, wd_col.inputs["A"]); wd_col.inputs["B"].default_value = srgb_to_lin(0.62, 0.52, 0.42)

    fe_dark = nt.nodes.new("ShaderNodeMix"); fe_dark.data_type = "RGBA"; fe_dark.blend_type = "MULTIPLY"; fe_dark.inputs["Factor"].default_value = 0.78
    nt.links.new(fe_bc, fe_dark.inputs["A"]); fe_dark.inputs["B"].default_value = srgb_to_lin(0.44, 0.45, 0.48)

    # Layer heavy rust crust in flange crevices + worn metallic edge gleam on valve spokes/bolts
    fe_ru = nt.nodes.new("ShaderNodeMix"); fe_ru.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Blue"], fe_ru.inputs["Factor"]); nt.links.new(fe_dark.outputs["Result"], fe_ru.inputs["A"]); nt.links.new(ru_bc, fe_ru.inputs["B"])

    er = nt.nodes.new("ShaderNodeValToRGB")
    er.color_ramp.elements[0].position = 0.514; er.color_ramp.elements[0].color = (0, 0, 0, 1)
    er.color_ramp.elements[1].position = 0.562; er.color_ramp.elements[1].color = (0.45, 0.45, 0.45, 1)
    nt.links.new(geom.outputs["Pointiness"], er.inputs["Fac"])
    fe_ed = nt.nodes.new("ShaderNodeMix"); fe_ed.data_type = "RGBA"
    nt.links.new(er.outputs["Color"], fe_ed.inputs["Factor"]); nt.links.new(fe_ru.outputs["Result"], fe_ed.inputs["A"]); fe_ed.inputs["B"].default_value = srgb_to_lin(0.58, 0.56, 0.54)

    br_col = nt.nodes.new("ShaderNodeMix"); br_col.data_type = "RGBA"; br_col.blend_type = "MULTIPLY"; br_col.inputs["Factor"].default_value = 0.82
    nt.links.new(fe_bc, br_col.inputs["A"]); br_col.inputs["B"].default_value = srgb_to_lin(1.06, 0.84, 0.42)

    c1 = nt.nodes.new("ShaderNodeMix"); c1.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], c1.inputs["Factor"]); nt.links.new(wd_col.outputs["Result"], c1.inputs["A"]); nt.links.new(fe_ed.outputs["Result"], c1.inputs["B"])
    c2 = nt.nodes.new("ShaderNodeMix"); c2.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Green"], c2.inputs["Factor"]); nt.links.new(c1.outputs["Result"], c2.inputs["A"]); nt.links.new(br_col.outputs["Result"], c2.inputs["B"])

    ao_m = nt.nodes.new("ShaderNodeMix"); ao_m.data_type = "RGBA"; ao_m.blend_type = "MULTIPLY"; ao_m.inputs["Factor"].default_value = 0.62
    nt.links.new(c2.outputs["Result"], ao_m.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness & Metallic
    r_wd = nt.nodes.new("ShaderNodeMapRange"); r_wd.inputs["To Min"].default_value = 0.78; r_wd.inputs["To Max"].default_value = 0.94
    nt.links.new(wd_rgh, r_wd.inputs["Value"])
    r_fe = nt.nodes.new("ShaderNodeMix"); r_fe.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], r_fe.inputs["Factor"]); r_fe.inputs["A"].default_value = 0.52; nt.links.new(ru_rgh, r_fe.inputs["B"])
    r_all = nt.nodes.new("ShaderNodeMix"); r_all.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], r_all.inputs["Factor"]); nt.links.new(r_wd.outputs["Result"], r_all.inputs["A"]); nt.links.new(r_fe.outputs["Result"], r_all.inputs["B"])
    r_fin = nt.nodes.new("ShaderNodeMix"); r_fin.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Green"], r_fin.inputs["Factor"]); nt.links.new(r_all.outputs["Result"], r_fin.inputs["A"]); r_fin.inputs["B"].default_value = 0.42
    nt.links.new(r_fin.outputs["Result"], bsdf.inputs["Roughness"])

    m_inv_r = nt.nodes.new("ShaderNodeMath"); m_inv_r.operation = "SUBTRACT"; m_inv_r.inputs[0].default_value = 1.0
    nt.links.new(sep_m.outputs["Blue"], m_inv_r.inputs[1])
    m_fe = nt.nodes.new("ShaderNodeMath"); m_fe.operation = "MULTIPLY"
    nt.links.new(sep_m.outputs["Red"], m_fe.inputs[0]); nt.links.new(m_inv_r.outputs["Value"], m_fe.inputs[1])
    m_sc = nt.nodes.new("ShaderNodeMath"); m_sc.operation = "MULTIPLY"; m_sc.inputs[1].default_value = 0.86; m_sc.use_clamp = True
    nt.links.new(m_fe.outputs["Value"], m_sc.inputs[0])
    nt.links.new(m_sc.outputs["Value"], bsdf.inputs["Metallic"])

    h_fe = nt.nodes.new("ShaderNodeMix"); h_fe.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], h_fe.inputs["Factor"]); nt.links.new(fe_h, h_fe.inputs["A"]); nt.links.new(ru_h, h_fe.inputs["B"])
    h_all = nt.nodes.new("ShaderNodeMix"); h_all.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], h_all.inputs["Factor"]); nt.links.new(wd_h, h_all.inputs["A"]); nt.links.new(h_fe.outputs["Result"], h_all.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.88; bump.inputs["Distance"].default_value = 0.012
    nt.links.new(h_all.outputs["Result"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# =============================================================================
# 4. SM_SW_OpenToolSupplyCrate Masks & Real-Photo PBR (R3.2 Macro-Crisp Overhaul)
#    - Exact +5.30 deg XY crate de-rotation BEFORE UV & masking so all 4 walls are exact flat planes!
#    - Exact surgical separation of: Horizontal Oak Crate Planks | Iron Straps & Corner Brackets |
#      Circular Iron Escutcheon Plates & Eyelet Rings | Full Symmetrical Twisted Hemp Rope U-Handles |
#      Interior Coiled Hemp Rope | Gleaming Brass Oil Cans | Machined Gunmetal Gears & Wrenches!
#    MatMask: R=ForgedIron (brackets/straps/eyelets/gears/wrenches), G=TwistedHempRope (full handles + coil), B=AgedBrass (oil cans)
# =============================================================================
def compute_masks_tool_crate(me: bpy.types.Mesh, co: np.ndarray, nrm: np.ndarray) -> np.ndarray:
    n = len(co)
    # Aligned crate coordinates (u, v, z) — mesh is ALREADY de-rotated by +5.30 deg before calling!
    u, v, z = co[:, 0], co[:, 1], co[:, 2]

    # Exact millimeter-measured outer wooden wall planes (accounting for -X wall's natural +16mm back taper!):
    #   -X flat wood wall: u_neg(v) = -0.2850 - 0.041 * v
    #   +X flat wood wall: u_pos(v) = +0.2788 + 0.005 * v
    #   +/-Y flat wood walls: |v| = 0.4292 m
    du_neg = (-0.2850 - 0.041 * v) - u   # > +0.004m = real sculpted iron strap/bracket on -X wall!
    du_pos = u - (+0.2788 + 0.005 * v)   # > +0.004m = real sculpted iron strap/bracket on +X wall!
    du = np.where(u < 0.0, du_neg, du_pos)
    dv = np.abs(v) - 0.4298              # > +0.003m = protruding bracket / circular eyelet disc / hanging rope!

    # Interior cavity (strictly inside wooden walls OR rising clearly above wooden top rim z = 0.443m -> ZERO rim bleed!)
    above_rim = smoothstep(0.448, 0.460, z)
    in_cavity = np.maximum(
        above_rim,
        (1.0 - smoothstep(0.244, 0.262, np.abs(u))) * (1.0 - smoothstep(0.388, 0.406, np.abs(v))) * smoothstep(0.25, 0.30, z),
    )

    # 1) Side Handle Assembly on +/-Y ends:
    #    - Two circular iron mounting discs + upper iron eyelet rings ONLY at |u| in [0.048..0.162], z in [0.262..0.380], dv > 3mm
    #      -> flat wooden board between the two discs (|u| < 0.048) stays 100.0% PURE OAK WOOD!
    #    - Hanging braided hemp rope U-loop hangs symmetrically from eyelet bottom (z <= 0.295) down to z=0.18, dv > 15mm!
    in_end_protr = (1.0 - in_cavity) * smoothstep(0.0028, 0.0055, dv) * (1.0 - smoothstep(0.162, 0.178, np.abs(u)))
    on_two_discs = smoothstep(0.046, 0.056, np.abs(u)) * (1.0 - smoothstep(0.156, 0.168, np.abs(u)))

    eyelet_plate = (
        in_end_protr
        * on_two_discs
        * smoothstep(0.258, 0.272, z)
        * (1.0 - smoothstep(0.376, 0.392, z))
        * np.maximum(smoothstep(0.286, 0.298, z), 1.0 - smoothstep(0.018, 0.028, dv))
    )
    side_rope = np.clip(
        in_end_protr
        * (1.0 - eyelet_plate)
        * smoothstep(0.014, 0.022, dv)
        * smoothstep(0.155, 0.175, z)
        * (1.0 - smoothstep(0.292, 0.304, z)),
        0.0, 1.0,
    )

    # Coiled hemp rope sitting inside cavity shifted slightly +X: center (u=+0.075, v=+0.005), full outer rim covered!
    coil_rope = (
        in_cavity
        * (1.0 - smoothstep(0.148, 0.176, np.hypot(u - 0.075, v - 0.005)))
        * smoothstep(-0.045, -0.010, u)
        * smoothstep(-0.155, -0.120, v)
        * (1.0 - smoothstep(0.470, 0.495, z))
    )
    rope = np.clip(np.maximum(side_rope, coil_rope), 0.0, 1.0)

    # 2) Outer crate forged-iron vertical straps (strictly at |v| > 0.205!) & corner L-brackets (ZERO mid-wall bleed!)
    on_wall = (1.0 - in_cavity) * (1.0 - side_rope)
    in_strap_v_zone = smoothstep(0.195, 0.215, np.abs(v))
    strap_u = smoothstep(0.0045, 0.0085, du) * in_strap_v_zone * (1.0 - smoothstep(0.440, 0.454, z))
    strap_v = smoothstep(0.0040, 0.0075, dv) * smoothstep(0.172, 0.192, np.abs(u)) * (1.0 - smoothstep(0.440, 0.454, z))
    outer_iron = np.clip(np.maximum.reduce([on_wall * strap_u, on_wall * strap_v, eyelet_plate]), 0.0, 1.0)

    # 3) Interior brass spouted oil cans: strictly on -X, +Y back-left corner (u < -0.03, v in [+0.02..+0.30], z > 0.35)!
    oil_cans = (
        in_cavity
        * (1.0 - rope)
        * (1.0 - smoothstep(-0.045, -0.015, u))
        * smoothstep(0.015, 0.055, v)
        * (1.0 - smoothstep(0.275, 0.315, v))
        * smoothstep(0.35, 0.38, z)
    )

    # 4) Forged gunmetal steel gears, hammer & open-end wrenches = remaining interior metal tools!
    inner_steel = np.clip(in_cavity * (1.0 - rope) * (1.0 - oil_cans), 0.0, 1.0)
    iron = np.clip(np.maximum(outer_iron, inner_steel), 0.0, 1.0)

    return np.stack([iron, rope, oil_cans, np.ones(n, np.float32)], axis=-1).astype(np.float32)


def build_photo_tool_crate_material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord"); geom = nt.nodes.new("ShaderNodeNewGeometry")
    mask   = nt.nodes.new("ShaderNodeAttribute"); mask.attribute_name = "MatMask"
    sep_m  = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(mask.outputs["Color"], sep_m.inputs["Color"])
    ao     = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.16

    # Continuous HORIZONTAL weathered oak crate planks (T_SW_V32_Timber — ZERO vertical parquet seams!)
    wd_bc, _, wd_rgh, _, wd_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_V32_Timber",  tile_m=0.72, blend=0.14)
    fe_bc, _, fe_rgh, _, fe_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_ForgeIron",   tile_m=0.42, blend=0.22)
    ru_bc, _, _,      _, ru_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_RustCrust",   tile_m=0.36, blend=0.22)
    rp_bc, _, rp_rgh, _, rp_h = add_photo_box_pbr(nt, tex_co.outputs["Object"], "T_SW_MineralGrit", tile_m=0.18, blend=0.25)

    # High-frequency stretched HORIZONTAL wood fiber micro-grain (crisp even at 5cm macro zoom!)
    mp_fh = nt.nodes.new("ShaderNodeMapping"); mp_fh.inputs["Scale"].default_value = (12.0, 12.0, 88.0)
    nt.links.new(tex_co.outputs["Object"], mp_fh.inputs["Vector"])
    n_fh = nt.nodes.new("ShaderNodeTexNoise"); n_fh.inputs["Scale"].default_value = 1.8; n_fh.inputs["Detail"].default_value = 12.0; n_fh.inputs["Roughness"].default_value = 0.74
    nt.links.new(mp_fh.outputs["Vector"], n_fh.inputs["Vector"])
    fib_mod = nt.nodes.new("ShaderNodeMapRange"); fib_mod.inputs["To Min"].default_value = 0.78; fib_mod.inputs["To Max"].default_value = 1.18
    nt.links.new(n_fh.outputs["Fac"], fib_mod.inputs["Value"])

    # Warm rich oil-seasoned walnut-oak crate boards
    wd_t0 = nt.nodes.new("ShaderNodeMix"); wd_t0.data_type = "RGBA"; wd_t0.blend_type = "MULTIPLY"; wd_t0.inputs["Factor"].default_value = 0.88
    nt.links.new(wd_bc, wd_t0.inputs["A"]); wd_t0.inputs["B"].default_value = srgb_to_lin(0.76, 0.55, 0.39)
    wd_col = nt.nodes.new("ShaderNodeMix"); wd_col.data_type = "RGBA"; wd_col.blend_type = "MULTIPLY"; wd_col.inputs["Factor"].default_value = 0.72
    nt.links.new(wd_t0.outputs["Result"], wd_col.inputs["A"]); nt.links.new(fib_mod.outputs["Result"], wd_col.inputs["B"])

    # Grounded Victorian dark forged gunmetal steel (brackets, eyelet discs, gears, hammer & wrenches — ZERO harsh speckle!)
    fe_lift = nt.nodes.new("ShaderNodeMix"); fe_lift.data_type = "RGBA"; fe_lift.inputs["Factor"].default_value = 0.44
    nt.links.new(fe_bc, fe_lift.inputs["A"]); fe_lift.inputs["B"].default_value = srgb_to_lin(0.29, 0.30, 0.33)

    er = nt.nodes.new("ShaderNodeValToRGB")
    er.color_ramp.elements[0].position = 0.512; er.color_ramp.elements[0].color = (0, 0, 0, 1)
    er.color_ramp.elements[1].position = 0.558; er.color_ramp.elements[1].color = (0.52, 0.52, 0.52, 1)
    nt.links.new(geom.outputs["Pointiness"], er.inputs["Fac"])
    fe_ed = nt.nodes.new("ShaderNodeMix"); fe_ed.data_type = "RGBA"
    nt.links.new(er.outputs["Color"], fe_ed.inputs["Factor"])
    nt.links.new(fe_lift.outputs["Result"], fe_ed.inputs["A"]); fe_ed.inputs["B"].default_value = srgb_to_lin(0.52, 0.53, 0.56)

    # Subtle warm rust strictly inside tight concave bracket/gear crevices
    n_pat = nt.nodes.new("ShaderNodeTexNoise"); n_pat.inputs["Scale"].default_value = 24.0; n_pat.inputs["Detail"].default_value = 10.0
    nt.links.new(tex_co.outputs["Object"], n_pat.inputs["Vector"])
    inv_ao = nt.nodes.new("ShaderNodeMath"); inv_ao.operation = "SUBTRACT"; inv_ao.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])
    ru_m = nt.nodes.new("ShaderNodeMath"); ru_m.operation = "MULTIPLY"; ru_m.use_clamp = True
    nt.links.new(inv_ao.outputs["Value"], ru_m.inputs[0]); nt.links.new(n_pat.outputs["Fac"], ru_m.inputs[1])
    ru_r = nt.nodes.new("ShaderNodeMapRange"); ru_r.inputs["From Min"].default_value = 0.16; ru_r.inputs["From Max"].default_value = 0.46; ru_r.inputs["To Max"].default_value = 0.42
    nt.links.new(ru_m.outputs["Value"], ru_r.inputs["Value"])
    fe_col = nt.nodes.new("ShaderNodeMix"); fe_col.data_type = "RGBA"
    nt.links.new(ru_r.outputs["Result"], fe_col.inputs["Factor"])
    nt.links.new(fe_ed.outputs["Result"], fe_col.inputs["A"]); nt.links.new(ru_bc, fe_col.inputs["B"])

    # Twisted braided hemp rope (diagonal high-frequency strand wave + fine jute fiber texture -> razor-sharp macro rope!)
    w_rope = nt.nodes.new("ShaderNodeTexWave")
    w_rope.wave_type = "BANDS"; w_rope.bands_direction = "DIAGONAL"; w_rope.wave_profile = "SIN"
    w_rope.inputs["Scale"].default_value = 34.0; w_rope.inputs["Distortion"].default_value = 2.4; w_rope.inputs["Detail"].default_value = 6.0
    nt.links.new(tex_co.outputs["Object"], w_rope.inputs["Vector"])
    rp_mod = nt.nodes.new("ShaderNodeMapRange"); rp_mod.inputs["To Min"].default_value = 0.72; rp_mod.inputs["To Max"].default_value = 1.15
    nt.links.new(w_rope.outputs["Fac"], rp_mod.inputs["Value"])
    rp_t0 = nt.nodes.new("ShaderNodeMix"); rp_t0.data_type = "RGBA"; rp_t0.blend_type = "MULTIPLY"; rp_t0.inputs["Factor"].default_value = 0.85
    nt.links.new(rp_bc, rp_t0.inputs["A"]); rp_t0.inputs["B"].default_value = srgb_to_lin(1.16, 0.94, 0.62)
    rp_col = nt.nodes.new("ShaderNodeMix"); rp_col.data_type = "RGBA"; rp_col.blend_type = "MULTIPLY"; rp_col.inputs["Factor"].default_value = 0.80
    nt.links.new(rp_t0.outputs["Result"], rp_col.inputs["A"]); nt.links.new(rp_mod.outputs["Result"], rp_col.inputs["B"])

    # Smooth Machined Aged Victorian Brass oil cans
    br_col = nt.nodes.new("ShaderNodeMix"); br_col.data_type = "RGBA"; br_col.inputs["Factor"].default_value = 0.72
    nt.links.new(fe_bc, br_col.inputs["A"]); br_col.inputs["B"].default_value = srgb_to_lin(0.72, 0.54, 0.24)

    c1 = nt.nodes.new("ShaderNodeMix"); c1.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Red"], c1.inputs["Factor"]); nt.links.new(wd_col.outputs["Result"], c1.inputs["A"]); nt.links.new(fe_col.outputs["Result"], c1.inputs["B"])
    c2 = nt.nodes.new("ShaderNodeMix"); c2.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Green"], c2.inputs["Factor"]); nt.links.new(c1.outputs["Result"], c2.inputs["A"]); nt.links.new(rp_col.outputs["Result"], c2.inputs["B"])
    c3 = nt.nodes.new("ShaderNodeMix"); c3.data_type = "RGBA"
    nt.links.new(sep_m.outputs["Blue"], c3.inputs["Factor"]); nt.links.new(c2.outputs["Result"], c3.inputs["A"]); nt.links.new(br_col.outputs["Result"], c3.inputs["B"])

    # Crisp moderate AO (0.46)
    ao_m = nt.nodes.new("ShaderNodeMix"); ao_m.data_type = "RGBA"; ao_m.blend_type = "MULTIPLY"; ao_m.inputs["Factor"].default_value = 0.46
    nt.links.new(c3.outputs["Result"], ao_m.inputs["A"]); nt.links.new(ao.outputs["AO"], ao_m.inputs["B"])
    nt.links.new(ao_m.outputs["Result"], bsdf.inputs["Base Color"])

    # Metallic: iron + brass = 0.88; wood & rope = 0.0
    m_met = nt.nodes.new("ShaderNodeMath"); m_met.operation = "MAXIMUM"
    nt.links.new(sep_m.outputs["Red"], m_met.inputs[0]); nt.links.new(sep_m.outputs["Blue"], m_met.inputs[1])
    m_sc = nt.nodes.new("ShaderNodeMath"); m_sc.operation = "MULTIPLY"; m_sc.inputs[1].default_value = 0.88; m_sc.use_clamp = True
    nt.links.new(m_met.outputs["Value"], m_sc.inputs[0])
    nt.links.new(m_sc.outputs["Value"], bsdf.inputs["Metallic"])

    # Roughness
    r_wd = nt.nodes.new("ShaderNodeMapRange"); r_wd.inputs["To Min"].default_value = 0.68; r_wd.inputs["To Max"].default_value = 0.86
    nt.links.new(wd_rgh, r_wd.inputs["Value"])
    r_fe = nt.nodes.new("ShaderNodeMix"); r_fe.data_type = "FLOAT"
    nt.links.new(er.outputs["Color"], r_fe.inputs["Factor"]); r_fe.inputs["A"].default_value = 0.48; r_fe.inputs["B"].default_value = 0.30
    r1 = nt.nodes.new("ShaderNodeMix"); r1.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Red"], r1.inputs["Factor"]); nt.links.new(r_wd.outputs["Result"], r1.inputs["A"]); nt.links.new(r_fe.outputs["Result"], r1.inputs["B"])
    r2 = nt.nodes.new("ShaderNodeMix"); r2.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Green"], r2.inputs["Factor"]); nt.links.new(r1.outputs["Result"], r2.inputs["A"]); r2.inputs["B"].default_value = 0.92
    r3 = nt.nodes.new("ShaderNodeMix"); r3.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], r3.inputs["Factor"]); nt.links.new(r2.outputs["Result"], r3.inputs["A"]); r3.inputs["B"].default_value = 0.32
    nt.links.new(r3.outputs["Result"], bsdf.inputs["Roughness"])

    # Layered macro-crisp bump: horizontal oak fibers | clean forged steel | smooth brass | diagonal twisted hemp rope!
    wd_h_crisp = nt.nodes.new("ShaderNodeMix"); wd_h_crisp.data_type = "FLOAT"; wd_h_crisp.inputs["Factor"].default_value = 0.46
    nt.links.new(wd_h, wd_h_crisp.inputs["A"]); nt.links.new(n_fh.outputs["Fac"], wd_h_crisp.inputs["B"])
    fe_h_clean = nt.nodes.new("ShaderNodeMapRange"); fe_h_clean.inputs["To Min"].default_value = 0.24; fe_h_clean.inputs["To Max"].default_value = 0.76
    nt.links.new(fe_h, fe_h_clean.inputs["Value"])
    br_h_smooth = nt.nodes.new("ShaderNodeMapRange"); br_h_smooth.inputs["To Min"].default_value = 0.45; br_h_smooth.inputs["To Max"].default_value = 0.55
    nt.links.new(fe_h, br_h_smooth.inputs["Value"])
    met_h = nt.nodes.new("ShaderNodeMix"); met_h.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Blue"], met_h.inputs["Factor"]); nt.links.new(fe_h_clean.outputs["Result"], met_h.inputs["A"]); nt.links.new(br_h_smooth.outputs["Result"], met_h.inputs["B"])
    rp_h_crisp = nt.nodes.new("ShaderNodeMix"); rp_h_crisp.data_type = "FLOAT"; rp_h_crisp.inputs["Factor"].default_value = 0.65
    nt.links.new(rp_h, rp_h_crisp.inputs["A"]); nt.links.new(w_rope.outputs["Fac"], rp_h_crisp.inputs["B"])

    h1 = nt.nodes.new("ShaderNodeMix"); h1.data_type = "FLOAT"
    nt.links.new(m_met.outputs["Value"], h1.inputs["Factor"]); nt.links.new(wd_h_crisp.outputs["Result"], h1.inputs["A"]); nt.links.new(met_h.outputs["Result"], h1.inputs["B"])
    h2 = nt.nodes.new("ShaderNodeMix"); h2.data_type = "FLOAT"
    nt.links.new(sep_m.outputs["Green"], h2.inputs["Factor"]); nt.links.new(h1.outputs["Result"], h2.inputs["A"]); nt.links.new(rp_h_crisp.outputs["Result"], h2.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.74; bump.inputs["Distance"].default_value = 0.007
    nt.links.new(h2.outputs["Result"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def render_pbr_preview(obj: bpy.types.Object, out_png: Path, size_m: np.ndarray):
    enable_optix_bake()
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0, 0, -0.002))
    fl = bpy.context.active_object
    fmat = bpy.data.materials.new("PreviewFloor"); fmat.use_nodes = True
    fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.08, 0.068, 1.0)
    fmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    fl.data.materials.append(fmat)

    world = bpy.data.worlds.new("W"); bpy.context.scene.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.16, 0.17, 0.19, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9

    for nm, loc, eng, sz_l, col in (
        ("Key",  (2.2, -2.5, 2.7), 220.0, 1.4, (1.0, 0.95, 0.88)),
        ("Fill", (-2.6, -1.6, 1.7), 85.0, 2.0, (0.82, 0.90, 1.0)),
        ("Rim",  (-0.5,  2.8, 2.1), 110.0, 1.4, (1.0, 0.94, 0.84)),
    ):
        ld = bpy.data.lights.new(nm, type="AREA"); ld.energy = eng; ld.size = sz_l; ld.color = col
        lo = bpy.data.objects.new(nm, ld); bpy.context.scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, float(size_m[2] * 0.45))) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 54.0
    cam = bpy.data.objects.new("Cam", cam_d); bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    scene.render.resolution_x = 960; scene.render.resolution_y = 680
    scene.cycles.samples = 36; scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"

    rad = float(max(size_m[0], size_m[1], size_m[2]) * 0.60)
    dist = rad * 3.05
    tgt = Vector((0.0, 0.0, float(size_m[2] * 0.46)))
    az, el = math.radians(-34.0), math.radians(24.0)
    cam.location = tgt + Vector((dist * math.cos(el) * math.sin(az), -dist * math.cos(el) * math.cos(az), dist * math.sin(el)))
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def run_bake_all():
    t0 = time.time()
    manifest = json.loads((D3D_ROOT / "manifest.json").read_text(encoding="utf-8"))
    b3 = manifest["batch3_deco_l4"]

    specs = [
        ("SM_SW_AnvilOnOakStump",     "T_SW_AnvilOnOakStump",     "M_SW_AnvilOnOakStump",     0.95, "H", 0.34),
        ("SM_SW_OilBarrelPallet",     "T_SW_OilBarrelPallet",     "M_SW_OilBarrelPallet",     1.08, "H", 0.54),
        ("SM_SW_SteamPipeValvePile",  "T_SW_SteamPipeValvePile",  "M_SW_SteamPipeValvePile",  0.88, "H", 0.34),
        ("SM_SW_OpenToolSupplyCrate", "T_SW_OpenToolSupplyCrate", "M_SW_OpenToolSupplyCrate", 0.62, "H", 0.54),
    ]
    rec_p = SRC_BASE / "direct3d-batch3-pbr-receipt.json"
    report = json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.is_file() else {}
    filt = [s.strip() for s in os.environ.get("BATCH3_FILTER", "").split(",") if s.strip()]
    for sm_name, tex_prefix, mat_name, dim, axis, dr in specs:
        if filt and not any(f in sm_name for f in filt):
            print(f"[BATCH3-SKIP] {sm_name}", flush=True)
            continue
        ts = time.time()
        glb = Path(b3[sm_name]["shape_glb"])
        hp, lp, co_lp, (bmin, bmax) = import_and_prepare_clean_uv(glb, sm_name, dim, axis, decimate_ratio=dr)

        # De-rotate SM_SW_OpenToolSupplyCrate by its exact +5.30 deg XY misalignment so all 4 walls sit on exact flat planes!
        if sm_name == "SM_SW_OpenToolSupplyCrate":
            r_rad = math.radians(5.30)
            c_r, s_r = math.cos(r_rad), math.sin(r_rad)
            for ob_rot in (hp, lp):
                m_rot = ob_rot.data
                nv_r = len(m_rot.vertices)
                cr = np.empty(nv_r * 3, dtype=np.float32)
                m_rot.vertices.foreach_get("co", cr); cr = cr.reshape(nv_r, 3)
                u_r = cr[:, 0] * c_r - cr[:, 1] * s_r
                v_r = cr[:, 0] * s_r + cr[:, 1] * c_r
                cr[:, 0] = u_r; cr[:, 1] = v_r
                cr[:, 0] -= 0.5 * (np.percentile(cr[:, 0], 1) + np.percentile(cr[:, 0], 99))
                cr[:, 1] -= 0.5 * (np.percentile(cr[:, 1], 1) + np.percentile(cr[:, 1], 99))
                m_rot.vertices.foreach_set("co", cr.ravel()); m_rot.update()
            co_lp = np.empty(len(lp.data.vertices) * 3, dtype=np.float32)
            lp.data.vertices.foreach_get("co", co_lp); co_lp = co_lp.reshape(-1, 3)
            bmin, bmax = co_lp.min(axis=0), co_lp.max(axis=0)

        rad = float(np.max(bmax - bmin) * 0.5)
        n_lp = len(lp.data.vertices)
        nrm_lp = np.empty(n_lp * 3, dtype=np.float32); lp.data.vertices.foreach_get("normal", nrm_lp); nrm_lp = nrm_lp.reshape(n_lp, 3)

        if sm_name == "SM_SW_AnvilOnOakStump":
            mm_lp = compute_masks_anvil(lp.data, co_lp, nrm_lp)
            proc_mat = build_photo_anvil_material(f"{mat_name}_Proc")
        elif sm_name == "SM_SW_OilBarrelPallet":
            mm_lp = compute_masks_oil_barrel(lp.data, co_lp, nrm_lp)
            proc_mat = build_photo_oil_barrel_material(f"{mat_name}_Proc")
        elif sm_name == "SM_SW_SteamPipeValvePile":
            mm_lp = compute_masks_pipe_pile(lp.data, co_lp, nrm_lp)
            proc_mat = build_photo_pipe_pile_material(f"{mat_name}_Proc")
        else:
            mm_lp = compute_masks_tool_crate(lp.data, co_lp, nrm_lp)
            proc_mat = build_photo_tool_crate_material(f"{mat_name}_Proc")

        write_vertex_color(lp, "MatMask", mm_lp)
        n_hp = len(hp.data.vertices)
        co_hp = np.empty(n_hp * 3, dtype=np.float32); hp.data.vertices.foreach_get("co", co_hp); co_hp = co_hp.reshape(n_hp, 3)
        (mm_hp,) = transfer_vcols_lp_to_hp(co_lp, co_hp, [mm_lp])
        write_vertex_color(hp, "MatMask", mm_hp)

        tex_paths = bake_4k_supersampled(hp, lp, proc_mat, tex_prefix, rad)
        wire_final_pbr(lp, mat_name, tex_paths)

        bpy.data.objects.remove(hp, do_unlink=True)
        lp.data.calc_loop_triangles(); tris = len(lp.data.loop_triangles)
        export_clean_fbx(lp, EXP_DIR / f"{sm_name}.fbx")
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / f"{sm_name}.blend"))

        # Studio PBR QA render (+ Extreme Macro close-up of user-flagged rope handle/eyelet on OpenToolSupplyCrate!)
        render_pbr_preview(lp, QA_TMP / f"{sm_name}_pbr.png", bmax - bmin)
        if sm_name == "SM_SW_OpenToolSupplyCrate":
            cam = bpy.context.scene.camera
            cam.data.lens = 82.0
            tgt_m = Vector((-0.02, -0.445, 0.270))
            cam.location = Vector((-0.26, -1.04, 0.36))
            cam.rotation_euler = (tgt_m - cam.location).to_track_quat("-Z", "Y").to_euler()
            bpy.context.scene.render.filepath = str(QA_TMP / "SM_SW_OpenToolSupplyCrate_HandleMacro.png")
            bpy.ops.render.render(write_still=True)

        report[sm_name] = {
            "sm_name": sm_name,
            "tris": tris,
            "verts": len(lp.data.vertices),
            "size_cm": [round(float(x) * 100.0, 1) for x in (bmax - bmin)],
            "textures": tex_paths,
            "elapsed_s": round(time.time() - ts, 1),
        }
        print(f"[BATCH3-PBR] {sm_name:26s} | tris={tris:6d} | dev={tex_paths['dev']} | fallback_n={tex_paths['fallback_n_px']} | {report[sm_name]['elapsed_s']}s", flush=True)

    (SRC_BASE / "direct3d-batch3-pbr-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"BATCH3_PBR_ALL_4_BAKED total_s={round(time.time() - t0, 1)}", flush=True)


def stitch_pbr_qa():
    from PIL import Image, ImageDraw, ImageFont

    rec = json.loads((SRC_BASE / "direct3d-batch3-pbr-receipt.json").read_text(encoding="utf-8"))

    def _font(sz: int, bold: bool = False):
        for fp in (("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"), "C:/Windows/Fonts/msyhbd.ttc"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    tw, th, pad, hdr = 960, 680, 14, 52
    board = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (16, 18, 22))
    dr = ImageDraw.Draw(board)
    dr.text((pad, 12), "SteamWorkshop Direct3D Batch 3 · R3 实拍贴图 4K超采→2K PBR 材质烘焙预览", fill=(238, 238, 238), font=_font(22, True))
    titles = [
        ("SM_SW_AnvilOnOakStump",     "1. 重型锻造铁砧与橡木墩（锻铁+抛光砧面+包铁橡木）"),
        ("SM_SW_OilBarrelPallet",     "2. 铆钉工业油桶与铜漏斗组（油浸橡木+黄铜泵+紫铜漏斗+铸铁罐）"),
        ("SM_SW_SteamPipeValvePile",  "3. 法兰蒸汽管与阀门备件堆（铸铁锈蚀+黄铜法兰口+油污木枕）"),
        ("SM_SW_OpenToolSupplyCrate", "4. 敞口加强木工具杂物箱（油胡桃木+麻绳+黄铜油壶+精钢齿轮）"),
    ]
    for i, (sm, lbl) in enumerate(titles):
        r, c = divmod(i, 2)
        x, y = pad + c * (tw + pad), hdr + pad + r * (th + pad)
        im = Image.open(QA_TMP / f"{sm}_pbr.png").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        board.paste(im, (x, y))
        dr.rectangle([x, y, x + tw, y + 32], fill=(16, 18, 22))
        info = rec[sm]
        sz_s = f"{info['size_cm'][0]}×{info['size_cm'][1]}×{info['size_cm'][2]}cm"
        dr.text((x + 10, y + 6), f"{lbl} · {info['tris']:,}面 · {sz_s}", fill=(232, 211, 154), font=_font(15, True))

    out_p = REV_DIR / "STEAM_WORKSHOP_DIRECT3D_BATCH3_PBR_QA.png"
    board.save(out_p, optimize=True)
    print(f"BATCH3_PBR_QA_DONE -> {out_p}", flush=True)


if __name__ == "__main__":
    if "--stitch" in sys.argv:
        stitch_pbr_qa()
    else:
        run_bake_all()
