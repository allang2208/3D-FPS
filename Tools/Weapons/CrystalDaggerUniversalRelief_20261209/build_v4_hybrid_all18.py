"""Production Builder V4 (CAD Slim Streamline Shells x v3.2 Baked Micro-Relief PBR).

Combines:
  - Thin CAD 3D outer CNC metal chamfered borders, true 3D white-crystal V-channels,
    and Swift 3-hole Gothic bezels (~0.10-0.14 cm protrusion, ~50% thinner than Legendary).
  - v3.2 ECC-aligned baked 90-deg relief textures (BaseColor, DirectX Normal, Cycles AO,
    Roughness, Metallic, EmissiveMask, Height) mapped seamlessly onto streamline (s, t) infill panels.

Usage:
  blender.exe -b --factory-startup -P build_v4_hybrid_all18.py -- --stage prototypes
  python build_v4_hybrid_all18.py --stage prototypes --compose-only
  blender.exe -b --factory-startup -P build_v4_hybrid_all18.py -- --stage all
  python build_v4_hybrid_all18.py --stage all --compose-only
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:
    bpy = None
    Matrix = None
    Vector = None

THIS_DIR = Path(__file__).resolve().parent
V4_CONT_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\MeleeUniversalRunesV4_20261208")
for d in (THIS_DIR, V4_CONT_DIR):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from streamline_frame import BladeStreamlineFrame  # noqa: E402

SLOT_METAL = 0
SLOT_BED = 1
SLOT_EMISSIVE = 2

if bpy is not None:
    from contour_frames_v4 import BladeSurfaceField  # noqa: E402
    from cad_relief_core import (  # noqa: E402
        SLOT_BED,
        SLOT_EMISSIVE,
        SLOT_METAL,
        UniversalCadReliefBuilder,
        compute_miter_normals_xz,
        create_white_crystal_material,
        lerp_rgb,
    )

V2_CACHE = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\MeshCache")
BASE_DIFFUSE = V2_CACHE / "BaseColor" / "M_CrystalDagger.png"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerUniversalRelief_20261209")
UE5_TEX_DIR = PROD_DIR / "V4_HybridRelief" / "03_BakedPBR" / "UE5_Ready"
FBX_DIR = PROD_DIR / "FBX"
FBX_PROTO_DIR = PROD_DIR / "FBX_V4_Prototypes"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CrystalDaggerUniversalRelief_20261209")
TILES_DIR = REVIEW_DIR / "_v4_tiles"
CONCEPT_DIR = REVIEW_DIR / "Concepts_V4_1to1"
for p in (PROD_DIR, FBX_DIR, FBX_PROTO_DIR, REVIEW_DIR, TILES_DIR):
    p.mkdir(parents=True, exist_ok=True)

VARIANTS = {
    "factory": ("Factory", V2_CACHE / "crystal_dagger__factory.fbx"),
    "swift_blade": ("Swift", V2_CACHE / "crystal_dagger__swift_blade.fbx"),
    "heavy_back_blade": ("HeavyBack", V2_CACHE / "crystal_dagger__heavy_back_blade.fbx"),
    "folded_balanced_blade": ("FoldedBalanced", V2_CACHE / "crystal_dagger__folded_balanced_blade.fbx"),
    "crescent_recurve_blade": ("CrescentRecurve", V2_CACHE / "crystal_dagger__crescent_recurve_blade.fbx"),
    "crystal_strata_blade": ("CrystalStrata", V2_CACHE / "crystal_dagger__crystal_strata_blade.fbx"),
}

RUNES = {
    "knife_mark_wing": "Wing",
    "knife_mark_knot": "Knot",
    "knife_mark_peaks": "Peaks",
}

# Slim V4.2 Palettes for 3D CAD Perimeter Chamfer Frames (UE5 D3D12 calibrated for true champagne gold, sterling silver & brushed steel)
WING_GOLD_HI = (0.98, 0.85, 0.56)
WING_GOLD_LO = (0.72, 0.54, 0.28)
WING_EMBER = (1.00, 0.54, 0.12)

KNOT_SILVER_HI = (0.95, 0.97, 1.00)
KNOT_SILVER_LO = (0.64, 0.70, 0.78)
KNOT_CYAN = (0.28, 0.88, 1.00)

PEAKS_STEEL_HI = (0.90, 0.93, 0.98)
PEAKS_STEEL_LO = (0.50, 0.56, 0.64)
PEAKS_EMBER = (1.00, 0.44, 0.08)


def _load_noncolor(path: Path):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = "Non-Color"
    return img


def create_v4_cycles_materials(rune_tag: str):
    """Cycles OPTIX preview materials matching UE 5.8 V4 Hybrid shaders 1:1 (DX->GL Normal Y-flip)."""
    # Slot 0: Slim 3D CAD Perimeter Metallic Frame (VertexColor driven, UE5 parity)
    m_met = bpy.data.materials.new("M_CrystalRuneRelief_Metal")
    nt = m_met.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vc = nt.nodes.new("ShaderNodeAttribute")
    vc.attribute_name = "Color"
    lum = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(vc.outputs["Color"], lum.inputs["Color"])
    mix_r = nt.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.inputs["A"].default_value = 0.40
    mix_r.inputs["B"].default_value = 0.17
    nt.links.new(lum.outputs["Val"], mix_r.inputs["Factor"])
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Coat Weight"].default_value = 0.06
    bsdf.inputs["Coat Roughness"].default_value = 0.14
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(mix_r.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Slot 1: v3.2 Baked Micro-Relief Bed (BC, DX Normal -> GL, ORM: R=AO, G=Rough, B=Metal, A=EmitMask)
    m_bed = bpy.data.materials.new(f"MI_CrystalRuneV4_{rune_tag}")
    nt_b = m_bed.node_tree
    nt_b.nodes.clear()
    out_b = nt_b.nodes.new("ShaderNodeOutputMaterial")
    bsdf_b = nt_b.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt_b.nodes.new("ShaderNodeTexCoord")

    t_bc = nt_b.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(UE5_TEX_DIR / f"T_Rune{rune_tag}_BC.png"), check_existing=True)
    nt_b.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])

    t_orm = nt_b.nodes.new("ShaderNodeTexImage")
    t_orm.image = _load_noncolor(UE5_TEX_DIR / f"T_Rune{rune_tag}_ORM.png")
    nt_b.links.new(uv.outputs["UV"], t_orm.inputs["Vector"])

    t_n = nt_b.nodes.new("ShaderNodeTexImage")
    t_n.image = _load_noncolor(UE5_TEX_DIR / f"T_Rune{rune_tag}_N.png")
    nt_b.links.new(uv.outputs["UV"], t_n.inputs["Vector"])

    t_h = nt_b.nodes.new("ShaderNodeTexImage")
    t_h.image = _load_noncolor(UE5_TEX_DIR / f"T_Rune{rune_tag}_H.png")
    nt_b.links.new(uv.outputs["UV"], t_h.inputs["Vector"])

    # Multiply BC lightly by Cycles AO + AO VertexColor seam occlusion
    sep_orm = nt_b.nodes.new("ShaderNodeSeparateColor")
    nt_b.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])

    mul_ao = nt_b.nodes.new("ShaderNodeMath")
    mul_ao.operation = "MULTIPLY_ADD"
    mul_ao.inputs[1].default_value = 0.48
    mul_ao.inputs[2].default_value = 0.52
    nt_b.links.new(sep_orm.outputs["Red"], mul_ao.inputs[0])

    mix_col = nt_b.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.inputs["Factor"].default_value = 1.0
    nt_b.links.new(t_bc.outputs["Color"], mix_col.inputs["A"])
    nt_b.links.new(mul_ao.outputs["Value"], mix_col.inputs["B"])

    # Flip DirectX G channel for Cycles Tangent NormalMap + add subtle H bump
    sep_n = nt_b.nodes.new("ShaderNodeSeparateColor")
    nt_b.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt_b.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt_b.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt_b.nodes.new("ShaderNodeCombineColor")
    nt_b.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt_b.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt_b.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])

    nmap = nt_b.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.15
    nt_b.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])

    bump = nt_b.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.001
    nt_b.links.new(t_h.outputs["Color"], bump.inputs["Height"])
    nt_b.links.new(nmap.outputs["Normal"], bump.inputs["Normal"])

    # Emissive from ORM Alpha mask * BC
    mul_em = nt_b.nodes.new("ShaderNodeMath")
    mul_em.operation = "MULTIPLY"
    mul_em.inputs[1].default_value = 2.6
    nt_b.links.new(t_orm.outputs["Alpha"], mul_em.inputs[0])

    nt_b.links.new(mix_col.outputs["Result"], bsdf_b.inputs["Base Color"])
    nt_b.links.new(sep_orm.outputs["Green"], bsdf_b.inputs["Roughness"])
    nt_b.links.new(sep_orm.outputs["Blue"], bsdf_b.inputs["Metallic"])
    nt_b.links.new(bump.outputs["Normal"], bsdf_b.inputs["Normal"])
    nt_b.links.new(t_bc.outputs["Color"], bsdf_b.inputs["Emission Color"])
    nt_b.links.new(mul_em.outputs["Value"], bsdf_b.inputs["Emission Strength"])
    nt_b.links.new(bsdf_b.outputs["BSDF"], out_b.inputs["Surface"])

    # Slot 2: Accent Emissive Clasp Jewels
    m_em = bpy.data.materials.new("M_CrystalRuneRelief_Emissive")
    nt_e = m_em.node_tree
    nt_e.nodes.clear()
    out_e = nt_e.nodes.new("ShaderNodeOutputMaterial")
    bsdf_e = nt_e.nodes.new("ShaderNodeBsdfPrincipled")
    vc_e = nt_e.nodes.new("ShaderNodeAttribute")
    vc_e.attribute_name = "Color"
    mul_e = nt_e.nodes.new("ShaderNodeMath")
    mul_e.operation = "MULTIPLY"
    mul_e.inputs[1].default_value = 2.4
    nt_e.links.new(vc_e.outputs["Alpha"], mul_e.inputs[0])
    bsdf_e.inputs["Metallic"].default_value = 0.0
    bsdf_e.inputs["Roughness"].default_value = 0.10
    nt_e.links.new(vc_e.outputs["Color"], bsdf_e.inputs["Base Color"])
    nt_e.links.new(vc_e.outputs["Color"], bsdf_e.inputs["Emission Color"])
    nt_e.links.new(mul_e.outputs["Value"], bsdf_e.inputs["Emission Strength"])
    nt_e.links.new(bsdf_e.outputs["BSDF"], out_e.inputs["Surface"])

    return [m_met, m_bed, m_em]


# ==============================================================================
# Custom UV-Mapped Inlay Basin + Slim CNC Border Helpers (<= 15k tris/mesh)
# ==============================================================================
def _add_uv_face(b: UniversalCadReliefBuilder, verts_with_uv: list[tuple[float, float, float, float, float]], side: int, slot: int = SLOT_BED, smooth: bool = True):
    """verts_with_uv: list of (x_cm, z_cm, h_cm, u, v)."""
    items = []
    for x, z, h, u, v in verts_with_uv:
        it = b.project_xz(x, z, h, side, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5), 1.0, 1.0)
        # Override UV cleanly to exact v3.2 relief texture coordinates
        items.append((it[0], (float(u), float(v)), it[2], it[3]))
    return b.add_face(items, slot, side, smooth=smooth)


def _build_uv_streamline_panel(
    b: UniversalCadReliefBuilder,
    zs: np.ndarray,
    xL_fn,
    xR_fn,
    side: int,
    bed_h: float,
    u_left: float,
    u_right: float,
    v_bot: float,
    v_top: float,
    t_lat_samples: list[float] | None = None,
    taper_tips: bool = True,
    base_boost_cm: float = 0.022,
):
    """Build smooth streamline-conformal UV-mapped inlay basin with buried outer skirt & flared root ridge clearance."""
    if t_lat_samples is None:
        t_lat_samples = [-0.96, -0.78, -0.58, -0.38, -0.20, -0.07, 0.0, 0.07, 0.20, 0.38, 0.58, 0.78, 0.96]
    z0, z1 = float(zs[0]), float(zs[-1])

    rings = []
    for iz, zv_np in enumerate(zs):
        zv = float(zv_np)
        s = max(0.0, min(1.0, (zv - z0) / max(1e-4, z1 - z0)))
        v_uv = v_bot + (v_top - v_bot) * s
        xl = float(xL_fn(zv))
        xr = float(xR_fn(zv))
        if xl > xr:
            xm = 0.5 * (xl + xr)
            xl, xr = xm - 0.015, xm + 0.015
        xm = 0.5 * (xl + xr)
        hw = max(0.015, 0.5 * (xr - xl))
        h_eff = bed_h + float(base_boost_cm) * max(0.0, min(1.0, (10.6 - zv) / 3.0))

        if taper_tips and (iz == 0 or iz == len(zs) - 1):
            rings.append([
                (xm, zv, h_eff * 0.65, 0.5 * (u_left + u_right), v_uv)
            ])
            continue

        row = []
        for st in [-1.03] + list(t_lat_samples) + [1.03]:
            xv = xm + float(st) * hw
            hv = -0.032 if abs(st) > 0.98 else h_eff
            alpha_u = max(0.0, min(1.0, 0.5 * (float(st) + 1.0)))
            u_uv = u_left + (u_right - u_left) * alpha_u
            row.append((xv, zv, hv, u_uv, v_uv))
        rings.append(row)

    # Stitch triangles/quads across interior rings (handling optional collapsed tip points)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) > 1:
            for j in range(len(r1) - 1):
                _add_uv_face(b, [r0[0], r1[j], r1[j + 1]], side, SLOT_BED, smooth=True)
        elif len(r1) == 1 and len(r0) > 1:
            for j in range(len(r0) - 1):
                _add_uv_face(b, [r0[j], r1[0], r0[j + 1]], side, SLOT_BED, smooth=True)
        elif len(r0) == len(r1):
            for j in range(len(r0) - 1):
                _add_uv_face(b, [r0[j], r1[j], r1[j + 1], r0[j + 1]], side, SLOT_BED, smooth=True)


def _add_slim_obsidian_uv_plate(
    b: UniversalCadReliefBuilder,
    outer_poly_xz: list[tuple[float, float]],
    rim_w_cm: float,
    h_rim: float,
    h_face: float,
    side: int,
    bed_h: float,
    uv_scale_cm: float = 2.8,
    uv_offset: tuple[float, float] = (0.0, 0.0),
):
    """Slim V4 Peaks Plate: 3D CNC brushed gunmetal bevel rim + flat-faceted v3.2 obsidian-lava UV infill."""
    cleaned = []
    for p in outer_poly_xz:
        if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) >= 0.04:
            cleaned.append((float(p[0]), float(p[1])))
    if len(cleaned) >= 2 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) < 0.04:
        cleaned.pop()
    n = len(cleaned)
    if n < 3:
        return

    area2 = sum(cleaned[i][0] * cleaned[(i + 1) % n][1] - cleaned[(i + 1) % n][0] * cleaned[i][1] for i in range(n))
    poly = cleaned if area2 > 0.0 else list(reversed(cleaned))
    miters = compute_miter_normals_xz(poly, closed=True, miter_limit=1.60)
    cx_p = sum(p[0] for p in poly) / float(n)
    cz_p = sum(p[1] for p in poly) / float(n)

    in_corners = []
    sk_corners = []
    lip_corners = []
    top_corners = []
    for i in range(n):
        p = poly[i]
        nx, nz_v, mscale = miters[i]
        d_cen = math.hypot(p[0] - cx_p, p[1] - cz_p)
        eff_rim = min(float(rim_w_cm), max(0.020, 0.42 * d_cen))
        sc = eff_rim * mscale
        ip = (p[0] + nx * sc, p[1] + nz_v * sc)
        in_corners.append(ip)
        sk_corners.append((p[0] - nx * (eff_rim * 0.25), p[1] - nz_v * (eff_rim * 0.25)))
        lip_corners.append((ip[0] * 0.45 + p[0] * 0.55, ip[1] * 0.45 + p[1] * 0.55))
        top_corners.append((ip[0] * 0.85 + p[0] * 0.15, ip[1] * 0.85 + p[1] * 0.15))

    # Subdivide long chevron/facet chords (~0.20 cm) after miter corners so rims & interior plates conform tightly across sharp ridges (e.g. HeavyBack) without corner rounding.
    poly_sub, in_pts, sk_pts, lip_pts, top_pts = [], [], [], [], []
    for i in range(n):
        i2 = (i + 1) % n
        edge_len = math.hypot(poly[i2][0] - poly[i][0], poly[i2][1] - poly[i][1])
        k_seg = max(1, int(math.ceil(edge_len / 0.20)))
        for s in range(k_seg):
            t = float(s) / float(k_seg)
            def _mix(a, b_pt):
                return (a[0] * (1.0 - t) + b_pt[0] * t, a[1] * (1.0 - t) + b_pt[1] * t)
            poly_sub.append(_mix(poly[i], poly[i2]))
            in_pts.append(_mix(in_corners[i], in_corners[i2]))
            sk_pts.append(_mix(sk_corners[i], sk_corners[i2]))
            lip_pts.append(_mix(lip_corners[i], lip_corners[i2]))
            top_pts.append(_mix(top_corners[i], top_corners[i2]))

    m = len(poly_sub)
    steel_top = lerp_rgb(PEAKS_STEEL_LO, PEAKS_STEEL_HI, 0.86)
    ring_sk = [b.project_xz(u, z, -0.028, side, PEAKS_STEEL_LO, PEAKS_STEEL_LO) for u, z in sk_pts]
    ring_bs = [b.project_xz(u, z, max(0.020, bed_h), side, PEAKS_STEEL_LO, PEAKS_STEEL_LO) for u, z in poly_sub]
    ring_lip = [b.project_xz(u, z, h_rim, side, PEAKS_STEEL_HI, PEAKS_STEEL_LO) for u, z in lip_pts]
    ring_top = [b.project_xz(u, z, h_rim * 0.94, side, steel_top, PEAKS_STEEL_LO) for u, z in top_pts]
    ring_in = [b.project_xz(u, z, h_face * 0.94, side, PEAKS_STEEL_LO, PEAKS_STEEL_LO) for u, z in in_pts]

    for i in range(m):
        i2 = (i + 1) % m
        b.add_face([ring_sk[i], ring_bs[i], ring_bs[i2], ring_sk[i2]], SLOT_METAL, side, smooth=False)
        b.add_face([ring_bs[i], ring_lip[i], ring_lip[i2], ring_bs[i2]], SLOT_METAL, side, smooth=False)
        b.add_face([ring_lip[i], ring_top[i], ring_top[i2], ring_lip[i2]], SLOT_METAL, side, smooth=False)
        b.add_face([ring_top[i], ring_in[i], ring_in[i2], ring_top[i2]], SLOT_METAL, side, smooth=False)

    # Interior v3.2 obsidian-lava plate with 2 intermediate concentric sampling rings so faceted blade ridges NEVER poke through!
    cx_in = sum(p[0] for p in in_corners) / float(n)
    cz_in = sum(p[1] for p in in_corners) / float(n)
    u_c = cx_in / uv_scale_cm + uv_offset[0]
    v_c = cz_in / uv_scale_cm + uv_offset[1]

    def _ring_at(frac: float, h_val: float):
        pts = []
        for i in range(m):
            px = in_pts[i][0] * frac + cx_in * (1.0 - frac)
            pz = in_pts[i][1] * frac + cz_in * (1.0 - frac)
            pts.append((px, pz, h_val, px / uv_scale_cm + uv_offset[0], pz / uv_scale_cm + uv_offset[1]))
        return pts

    r_out = _ring_at(1.00, h_face * 0.96)
    r_m1 = _ring_at(0.68, h_face * 0.98)
    r_m2 = _ring_at(0.36, h_face)
    cen_v = (cx_in, cz_in, h_face, u_c, v_c)
    for i in range(m):
        i2 = (i + 1) % m
        _add_uv_face(b, [r_out[i], r_out[i2], r_m1[i2], r_m1[i]], side, SLOT_BED, smooth=True)
        _add_uv_face(b, [r_m1[i], r_m1[i2], r_m2[i2], r_m2[i]], side, SLOT_BED, smooth=True)
        _add_uv_face(b, [cen_v, r_m2[i], r_m2[i2]], side, SLOT_BED, smooth=True)


def _add_slot2_anchor(b: UniversalCadReliefBuilder, x_c: float, z_c: float, rx: float, rz: float, h_base: float, h_peak: float, side: int, rgb: tuple[float, float, float]):
    """Small flush-set jewel accent ensuring Slot 2 (Emissive) has clean non-zero geometry & highlights."""
    apx = b.project_xz(x_c, z_c, h_peak, side, rgb, rgb, alpha_val=1.0, ao_mode=0.0)
    angs = np.linspace(0.0, 2.0 * math.pi, 10, endpoint=False)
    rim = [b.project_xz(x_c + rx * math.cos(float(a)), z_c + rz * math.sin(float(a)), h_base, side, rgb, rgb, alpha_val=0.45, ao_mode=0.0) for a in angs]
    for i in range(10):
        b.add_face([apx, rim[i], rim[(i + 1) % 10]], SLOT_EMISSIVE, side, smooth=False)


def _inset_pair_for_variant(
    st: BladeStreamlineFrame,
    z: float,
    margin_L: float,
    margin_R: float,
    z0: float,
    z1: float,
    pinch_lo_span: float = 0.25,
    base_flare_cm: float = 0.26,
) -> tuple[float, float]:
    """True flared ricasso contour hugging blade's wide base down to z0 without ugly pinching."""
    if z < 10.6 and base_flare_cm > 0.0:
        ft = max(0.0, min(1.0, (10.6 - z) / 2.95))
        eff_mL = max(0.42, margin_L - base_flare_cm * (ft ** 1.15))
        eff_mR = max(0.42, margin_R - base_flare_cm * (ft ** 1.15))
    else:
        eff_mL, eff_mR = margin_L, margin_R
    xl, xr = st.inset_bounds(z, eff_mL, eff_mR)
    if z < z0 + pinch_lo_span:
        t = max(0.0, (z - z0) / max(1e-4, pinch_lo_span))
        frac = 0.88 + 0.12 * math.sin(t * math.pi * 0.5)
        xm = 0.5 * (xl + xr)
        xl = xm + (xl - xm) * frac
        xr = xm + (xr - xm) * frac
    return xl, xr


def _base_boost(z: float, amt: float = 0.022) -> float:
    return amt * max(0.0, min(1.0, (10.6 - z) / 3.0))


# ==============================================================================
# RUNE 1 V4.2: WING FILIGREE (折翼纹 · Slim Champagne Gold + Full 1:1 Coverage)
# ==============================================================================
def build_wing_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    v = b.variant
    if v == "swift_blade":
        _build_wing_swift_v4(b, st)
    elif v == "crescent_recurve_blade":
        _build_wing_crescent_v4(b, st)
    elif v == "crystal_strata_blade":
        _build_wing_strata_v4(b, st)
    else:
        _build_wing_continuous_v4(b, st, v)


def _build_wing_continuous_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame, v: str):
    if v == "heavy_back_blade":
        # Concept Board 1 Blade 3: hugs wide curved cutting edge (+X), clears straight clip-point dorsal edge (-X)
        z0, z1, mL, mR, bh, h_frm, flare = 7.65, 25.80, 1.00, 0.56, 0.084, 0.148, 0.24
    elif v == "folded_balanced_blade":
        z0, z1, mL, mR, bh, h_frm, flare = 7.65, 26.35, 0.82, 0.82, 0.096, 0.158, 0.22
    else:  # factory
        z0, z1, mL, mR, bh, h_frm, flare = 7.65, 25.80, 0.70, 0.70, 0.076, 0.142, 0.24

    xL = lambda z: _inset_pair_for_variant(st, z, mL, mR, z0, z1, 0.18, flare)[0]
    xR = lambda z: _inset_pair_for_variant(st, z, mL, mR, z0, z1, 0.18, flare)[1]
    zs = np.linspace(z0, z1, 56)
    ss = np.linspace(0.0, 1.0, 44)

    for side in (+1, -1):
        _build_uv_streamline_panel(b, zs, xL, xR, side, bh, 0.02, 0.98, 0.02, 0.98, taper_tips=True, base_boost_cm=0.022)
        for fn_edge in (xL, xR):
            pts = [(fn_edge(z0 + s * (z1 - z0)), z0 + s * (z1 - z0)) for s in ss]
            hws = [0.080 * (1.0 - 0.42 * (s ** 1.35)) for s in ss]
            hs = [(h_frm + _base_boost(z0 + s * (z1 - z0), 0.022)) * (1.0 - 0.16 * s) for s in ss]
            b.add_bevel_rail_xz(pts, hws, hs, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.26)
        # Bottom inverted twin-wing flare border closure
        zs_bot = np.linspace(0.0, 1.0, 14)
        xl0, xr0 = xL(z0), xR(z0)
        xm0 = 0.5 * (xl0 + xr0)
        bot_pts = [(xl0 + (xr0 - xl0) * float(t), z0 + 0.55 * (1.0 - abs(2.0 * float(t) - 1.0))) for t in zs_bot]
        b.add_bevel_rail_xz(bot_pts, 0.074, h_frm + 0.022, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.22)
        _add_slot2_anchor(b, st.centerline(z0 + 1.45), z0 + 1.45, 0.07, 0.18, bh + 0.03, bh + 0.055, side, WING_EMBER)


def _build_wing_crescent_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """5. CrescentRecurve: Flared heel pinion beam on +X convex spine + single wing UV fanning to -X concave edge."""
    z0, z1, mL, mR, bh, h_frm = 7.65, 26.20, 0.66, 0.54, 0.058, 0.130
    xL = lambda z: _inset_pair_for_variant(st, z, mL, mR, z0, z1, 0.18, 0.22)[0]
    xR = lambda z: _inset_pair_for_variant(st, z, mL, mR, z0, z1, 0.18, 0.22)[1]
    zs = np.linspace(z0, z1, 46)
    ss = np.linspace(0.0, 1.0, 44)

    for side in (+1, -1):
        _build_uv_streamline_panel(b, zs, xL, xR, side, bh, 0.95, 0.51, 0.18, 0.97, base_boost_cm=0.022)
        pts_spine = [(xR(z0 + s * (z1 - z0)), z0 + s * (z1 - z0)) for s in ss]
        pts_belly = [(xL(z0 + s * (z1 - z0)), z0 + s * (z1 - z0)) for s in ss]
        b.add_bevel_rail_xz(pts_spine, [0.084 * (1.0 - 0.45 * (s ** 1.3)) for s in ss], [(h_frm + _base_boost(z0 + s * (z1 - z0))) * (1.0 - 0.16 * s) for s in ss], side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.26)
        b.add_bevel_rail_xz(pts_belly, [0.068 * (1.0 - 0.42 * (s ** 1.25)) for s in ss], [(h_frm * 0.92 + _base_boost(z0 + s * (z1 - z0))) * (1.0 - 0.14 * s) for s in ss], side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.26)
        xl0, xr0 = xL(z0), xR(z0)
        bot_pts = [(xl0 + (xr0 - xl0) * float(t), z0 + 0.35 * math.sin(float(t) * math.pi)) for t in np.linspace(0.0, 1.0, 12)]
        b.add_bevel_rail_xz(bot_pts, 0.068, h_frm + 0.020, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.22)
        _add_slot2_anchor(b, 0.5 * (xL(9.2) + xR(9.2)), 9.2, 0.06, 0.16, bh + 0.025, bh + 0.050, side, WING_EMBER)


def _build_wing_strata_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """6. CrystalStrata: Split left & right flared wing panels flanking clean white central strata ridge."""
    z0, z1, mL, mR, bh, h_frm = 7.65, 25.60, 0.70, 0.70, 0.074, 0.140
    zs = np.linspace(z0, z1, 44)
    ss = np.linspace(0.0, 1.0, 40)

    def side_bounds(z: float, is_right: bool) -> tuple[float, float]:
        xl, xr = _inset_pair_for_variant(st, z, mL, mR, z0, z1, 0.18, 0.24)
        xm = 0.5 * (xl + xr)
        if z < 9.5:
            gap_half = 0.08 + 0.14 * ((z - z0) / (9.5 - z0))
        elif z < 23.0:
            # Open gently around upper central crystal strata ridge (~0.34 cm max near z=20.0)
            gap_half = 0.22 + 0.12 * math.sin(max(0.0, min(1.0, (z - 14.0) / 8.5)) * math.pi)
        else:
            gap_half = max(0.04, 0.22 * (z1 - z) / (z1 - 23.0))
        if is_right:
            return min(xr - 0.10, xm + gap_half), xr
        return xl, max(xl + 0.10, xm - gap_half)

    for side in (+1, -1):
        for is_r, (u0, u1) in ((False, (0.02, 0.47)), (True, (0.53, 0.98))):
            xL_s = lambda z, ir=is_r: side_bounds(z, ir)[0]
            xR_s = lambda z, ir=is_r: side_bounds(z, ir)[1]
            _build_uv_streamline_panel(b, zs, xL_s, xR_s, side, bh, u0, u1, 0.02, 0.98, [-0.94, -0.58, -0.22, 0.0, 0.22, 0.58, 0.94], taper_tips=True, base_boost_cm=0.024)
            for fn_b in (xL_s, xR_s):
                pts = [(fn_b(z0 + s * (z1 - z0)), z0 + s * (z1 - z0)) for s in ss]
                b.add_bevel_rail_xz(pts, [0.068 * (1.0 - 0.40 * (s ** 1.2)) for s in ss], [(h_frm + _base_boost(z0 + s * (z1 - z0), 0.024)) * (1.0 - 0.15 * s) for s in ss], side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.26)
        _add_slot2_anchor(b, st.centerline(9.1) + 0.55, 9.1, 0.06, 0.14, bh + 0.025, bh + 0.050, side, WING_EMBER)


def _swift_sym_helpers(st: BladeStreamlineFrame):
    """Exact bilateral symmetry axis x_sym(z) anchored through Hole3..Hole1 centers -> 0.000 mm mirror symmetry."""
    holes = st.extract_swift_holes()

    def _mid(z: float) -> float:
        xl, xr = st.inset_bounds(z, 0.55, 0.55)
        return 0.5 * (xl + xr)

    anchors_z = [7.65, 11.15, holes[0]["zc"], holes[1]["zc"], holes[2]["zc"], 27.35]
    anchors_x = [_mid(7.65), holes[0]["xc"], holes[0]["xc"], holes[1]["xc"], holes[2]["xc"], _mid(27.35)]

    def x_sym(z: float) -> float:
        return float(np.interp(z, anchors_z, anchors_x))

    def hw_sym(
        z: float,
        mL: float,
        mR: float,
        z0: float = 7.65,
        z1: float = 25.65,
        fl_l: float = 0.15,
        fl_r: float = 0.24,
        z_ogive: float = 0.0,
    ) -> float:
        xl, xr = _inset_pair_for_variant(st, z, mL, mR, z0, z1, fl_l, fl_r)
        xs = x_sym(z)
        hw = min(xs - xl, xr - xs)
        if z_ogive > 0.0:
            if z > z_ogive:
                t_og = max(0.0, min(1.0, (z - z_ogive) / max(1e-4, z1 - z_ogive)))
                hw *= max(0.0, 1.0 - (t_og ** 1.45))
            return max(0.0, hw)
        return max(0.05, hw)

    def hole_safe_dx(z: float, bezel_offs: list[float], pad: float = 0.132, z_bot_arch: float = 8.55, w_bot_arch: float = 0.42) -> float:
        xs = x_sym(z)
        best_dx = 0.0
        for h, off in zip(holes, bezel_offs):
            if h["z0"] - off <= z <= h["z1"] + off:
                tau = min(1.0, abs(z - h["zc"]) / max(1e-4, h["rz"] + off))
                w = (h["rx"] + off + pad) * max(0.0, 1.0 - tau ** h["power"])
                best_dx = max(best_dx, w + abs(h["xc"] - xs))
        if z < z_bot_arch and w_bot_arch > 0.0:
            t_bot = max(0.0, (z_bot_arch - z) / max(1e-4, z_bot_arch - 7.65))
            best_dx = max(best_dx, w_bot_arch * t_bot)
        return best_dx

    def sym_hole_loop(idx: int, off: float, n_half: int = 22) -> list[tuple[float, float]]:
        h = holes[idx]
        zs = np.linspace(h["z0"] - off, h["z1"] + off, n_half)
        dxs = [
            (h["rx"] + off + abs(h["xc"] - x_sym(float(z))) * 1.15)
            * max(0.0, 1.0 - min(1.0, abs(float(z) - h["zc"]) / max(1e-4, h["rz"] + off)) ** h["power"])
            for z in zs
        ]
        r_pts = [(x_sym(float(z)) + dx, float(z)) for z, dx in zip(zs, dxs)]
        l_pts = [(x_sym(float(z)) - dx, float(z)) for z, dx in zip(zs[::-1], dxs[::-1])]
        return r_pts[:-1] + l_pts[:-1]

    return holes, x_sym, hw_sym, hole_safe_dx, sym_hole_loop


def _build_wing_swift_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """2. Swift (3 Cutouts): Exact 0.000mm bilateral-symmetric twin wing panels converging into closed Gothic apex + 3 bezels + bridge clasps (holes=0)."""
    z0, z1, z_ogive, mL, mR, bh, h_frm = 7.65, 26.25, 22.50, 0.62, 0.62, 0.068, 0.136
    bezel_offs = [0.215, 0.218, 0.200]
    holes, x_sym, hw_sym, hole_safe_dx, sym_hole_loop = _swift_sym_helpers(st)
    bezel_loops = [sym_hole_loop(i, bezel_offs[i], n_half=22) for i in range(3)]

    def hole_safe_x(z: float, sgn: float) -> float:
        return x_sym(z) + sgn * hole_safe_dx(z, bezel_offs, pad=0.148, z_bot_arch=8.55, w_bot_arch=0.42)

    def outer_hw(z: float) -> float:
        return hw_sym(z, mL, mR, z0, z1, 0.15, 0.24, z_ogive=z_ogive)

    def outer_x(z: float, is_r: bool) -> float:
        sgn = 1.0 if is_r else -1.0
        return x_sym(z) + sgn * outer_hw(z)

    zs_full = np.linspace(z0, z1 - 0.06, 62)
    ss_full = np.linspace(0.0, 1.0, 56)

    for side in (+1, -1):
        # 1) Unbroken twin continuous wing cheek panels converging smoothly into closed Gothic apex (holes=0)
        for is_r in (False, True):
            sgn = 1.0 if is_r else -1.0

            def xL_half(z: float, sg=sgn) -> float:
                hw_o = outer_hw(z)
                dx_in = min(hw_o, hole_safe_dx(z, bezel_offs, pad=0.148, z_bot_arch=8.55, w_bot_arch=0.42))
                return x_sym(z) + dx_in if sg > 0 else x_sym(z) - hw_o

            def xR_half(z: float, sg=sgn) -> float:
                hw_o = outer_hw(z)
                dx_in = min(hw_o, hole_safe_dx(z, bezel_offs, pad=0.148, z_bot_arch=8.55, w_bot_arch=0.42))
                return x_sym(z) + hw_o if sg > 0 else x_sym(z) - dx_in

            u0, u1 = (0.51, 0.98) if is_r else (0.02, 0.49)
            _build_uv_streamline_panel(b, zs_full, xL_half, xR_half, side, bh, u0, u1, 0.02, 0.98, taper_tips=True, base_boost_cm=0.024)

            # Inner streamline trim tracing the hole envelope
            pts_in = [(hole_safe_x(float(z), sgn), float(z)) for z in zs_full if 11.15 <= float(z) <= 22.10]
            if len(pts_in) >= 4:
                b.add_bevel_rail_xz(
                    pts_in,
                    [0.054] * len(pts_in),
                    [h_frm * 0.96] * len(pts_in),
                    side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.26,
                )

            # Bottom flared wing border closure
            bot_seg = [(outer_x(z0, is_r) * (1.0 - t) + hole_safe_x(z0, sgn) * t, z0 + 0.18 * math.sin(t * math.pi * 0.5)) for t in np.linspace(0.0, 1.0, 8)]
            b.add_bevel_rail_xz(bot_seg, 0.072, h_frm + 0.022, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.22)

        # Unbroken closed-apex Gothic outer arch border rail (left heel -> pointed apex at z1 -> right heel)
        zs_up = [z0 + float(s) * (z1 - z0) for s in ss_full[:-1]]
        hws_up = [0.078 * (1.0 - 0.43 * (float(s) ** 1.35)) for s in ss_full[:-1]]
        hs_up = [(h_frm + _base_boost(z0 + float(s) * (z1 - z0), 0.024)) * (1.0 - 0.16 * float(s)) for s in ss_full[:-1]]
        pts_arch = [(outer_x(zv, False), zv) for zv in zs_up] + [(x_sym(z1), z1)] + [(outer_x(zv, True), zv) for zv in reversed(zs_up)]
        hws_arch = hws_up + [0.044] + list(reversed(hws_up))
        hs_arch = hs_up + [h_frm * 0.84] + list(reversed(hs_up))
        b.add_bevel_rail_xz(pts_arch, hws_arch, hs_arch, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.22)

        # 2) 3 Gothic Hole Bezels + 2 Bridge Diamond Clasps + Upper Lancet Rib + Inverted Bottom Arch
        for idx_h, lp in enumerate(bezel_loops):
            b.add_bevel_rail_xz(lp, 0.062 - 0.004 * idx_h, h_frm + 0.006 - 0.004 * idx_h, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, closed=True, resample_ds=0.24)
        for zb_l, zt_l, rw_br in [(holes[0]["z1"] + bezel_offs[0] - 0.03, holes[1]["z0"] - bezel_offs[1] + 0.03, 0.24), (holes[1]["z1"] + bezel_offs[1] - 0.03, holes[2]["z0"] - bezel_offs[2] + 0.03, 0.20)]:
            zm = 0.5 * (zb_l + zt_l)
            xm = x_sym(zm)
            clasp = [(xm, zb_l), (xm + rw_br, zm), (xm, zt_l), (xm - rw_br, zm)]
            b.add_bevel_rail_xz(clasp, 0.062, h_frm + 0.010, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, closed=True, resample_ds=0.20)
            _add_slot2_anchor(b, xm, zm, 0.07, 0.11, bh + 0.035, h_frm + 0.016, side, WING_EMBER)

        h1_top = holes[2]["z1"] + bezel_offs[2] - 0.04
        b.add_bevel_rail_xz([(x_sym(float(z)), float(z)) for z in np.linspace(h1_top, z1 - 0.28, 14)], [0.056 * (1.0 - 0.60 * t) for t in np.linspace(0, 1, 14)], [h_frm * (1.0 - 0.20 * t) for t in np.linspace(0, 1, 14)], side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.24)
        b.add_bevel_rail_xz([(x_sym(float(z)), float(z)) for z in np.linspace(8.55, holes[0]["z0"] - bezel_offs[0] + 0.04, 10)], 0.060, h_frm + 0.016, side, WING_GOLD_HI, WING_GOLD_LO, double_step=True, cap_start=True, cap_end=True, resample_ds=0.24)


# ==============================================================================
# RUNE 2 V4: ARCANE KNOTWORK (环结纹 · Slim Platinum + Cloisonne Enamel Braid)
# ==============================================================================
def build_knot_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    v = b.variant
    if v == "swift_blade":
        _build_knot_swift_v4(b, st)
    elif v == "crystal_strata_blade":
        _build_knot_strata_v4(b, st)
    else:
        _build_knot_continuous_v4(b, st, v)


def _add_platinum_framed_uv_plate(
    b: UniversalCadReliefBuilder,
    poly_xz: list[tuple[float, float]],
    rim_w: float,
    h_rim: float,
    h_face: float,
    side: int,
    bed_h: float,
    u_box: tuple[float, float] = (0.34, 0.66),
    v_box: tuple[float, float] = (0.40, 0.60),
    hi_rgb: tuple[float, float, float] = KNOT_SILVER_HI,
    lo_rgb: tuple[float, float, float] = KNOT_SILVER_LO,
):
    """Compact diamond/lancet cloisonné medallion framed in beveled platinum with localized Knot UV eye."""
    xs_p = [p[0] for p in poly_xz]
    zs_p = [p[1] for p in poly_xz]
    x_min, x_max = min(xs_p), max(xs_p)
    z_min, z_max = min(zs_p), max(zs_p)
    dx = max(0.05, x_max - x_min)
    dz = max(0.05, z_max - z_min)
    sub = []
    m0 = len(poly_xz)
    for i in range(m0):
        i2 = (i + 1) % m0
        el = math.hypot(poly_xz[i2][0] - poly_xz[i][0], poly_xz[i2][1] - poly_xz[i][1])
        ks = max(1, int(math.ceil(el / 0.20)))
        for s in range(ks):
            t = float(s) / float(ks)
            sub.append((poly_xz[i][0] * (1.0 - t) + poly_xz[i2][0] * t, poly_xz[i][1] * (1.0 - t) + poly_xz[i2][1] * t))
    m = len(sub)
    cx = sum(p[0] for p in sub) / float(m)
    cz = sum(p[1] for p in sub) / float(m)

    def _uv_of(px: float, pz: float) -> tuple[float, float]:
        au = max(0.0, min(1.0, (px - x_min) / dx))
        av = max(0.0, min(1.0, (pz - z_min) / dz))
        return u_box[0] + (u_box[1] - u_box[0]) * au, v_box[0] + (v_box[1] - v_box[0]) * av

    def _ring(frac: float, h_val: float):
        pts = []
        for px, pz in sub:
            qx = cx + (px - cx) * frac
            qz = cz + (pz - cz) * frac
            u_v, v_v = _uv_of(qx, qz)
            pts.append((qx, qz, h_val, u_v, v_v))
        return pts

    r_out = _ring(0.96, h_face * 0.96)
    r_m1 = _ring(0.62, h_face * 0.99)
    r_m2 = _ring(0.30, h_face)
    uc, vc = _uv_of(cx, cz)
    cen_v = (cx, cz, h_face, uc, vc)
    for i in range(m):
        i2 = (i + 1) % m
        _add_uv_face(b, [r_out[i], r_out[i2], r_m1[i2], r_m1[i]], side, SLOT_BED, smooth=True)
        _add_uv_face(b, [r_m1[i], r_m1[i2], r_m2[i2], r_m2[i]], side, SLOT_BED, smooth=True)
        _add_uv_face(b, [cen_v, r_m2[i], r_m2[i2]], side, SLOT_BED, smooth=True)
    b.add_bevel_rail_xz(poly_xz, rim_w, h_rim, side, hi_rgb, lo_rgb, grooved_celtic=True, closed=True, resample_ds=0.20)


def _build_knot_continuous_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame, v: str):
    if v == "heavy_back_blade":
        # Concept Board 2 Blade 3: asymmetric braid clearing straight clip-point dorsal spine (-X) & right bevel ridge (+X)
        z0, z1, mL, mR, bh, h_frm, flare = 7.65, 25.90, 1.08, 0.72, 0.104, 0.166, 0.22
    elif v == "folded_balanced_blade":
        z0, z1, mL, mR, bh, h_frm, flare = 7.70, 26.40, 1.00, 1.00, 0.094, 0.156, 0.20
    elif v == "crescent_recurve_blade":
        z0, z1, mL, mR, bh, h_frm, flare = 7.65, 26.15, 0.78, 0.70, 0.066, 0.136, 0.20
    else:  # factory
        z0, z1, mL, mR, bh, h_frm, flare = 7.70, 25.85, 0.94, 0.94, 0.082, 0.146, 0.22

    xL = lambda z: _inset_pair_for_variant(st, z, mL, mR, z0, z1, 0.20, flare)[0]
    xR = lambda z: _inset_pair_for_variant(st, z, mL, mR, z0, z1, 0.20, flare)[1]
    zs = np.linspace(z0, z1, 56)
    ss = np.linspace(0.0, 1.0, 44)

    for side in (+1, -1):
        _build_uv_streamline_panel(b, zs, xL, xR, side, bh, 0.27, 0.73, 0.02, 0.98, base_boost_cm=0.022)
        for fn_edge in (xL, xR):
            pts = [(fn_edge(z0 + s * (z1 - z0)), z0 + s * (z1 - z0)) for s in ss]
            b.add_bevel_rail_xz(pts, [0.078 * (1.0 - 0.42 * (s ** 1.3)) for s in ss], [(h_frm + _base_boost(z0 + s * (z1 - z0))) * (1.0 - 0.16 * s) for s in ss], side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.26)
        xl0, xr0 = xL(z0), xR(z0)
        b.add_bevel_rail_xz([(xl0 + (xr0 - xl0) * t, z0 + 0.25 * math.sin(t * math.pi)) for t in np.linspace(0, 1, 10)], 0.072, h_frm + 0.020, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.22)
        _add_slot2_anchor(b, st.centerline(z0 + 1.25), z0 + 1.25, 0.07, 0.16, bh + 0.03, bh + 0.055, side, KNOT_CYAN)


def _build_knot_strata_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """6. CrystalStrata: Concept Board 2 Blade 6 — 5 stacked faceted sapphire cloisonne diamond medallions along strata spine."""
    bh, h_rm, h_fc = 0.122, 0.178, 0.126
    medallions = [
        (8.10, 11.45, 0.56),
        (11.65, 15.10, 0.54),
        (15.30, 18.75, 0.52),
        (18.95, 22.15, 0.46),
        (22.35, 25.45, 0.34),
    ]
    v_ranges = [(0.05, 0.24), (0.24, 0.45), (0.45, 0.66), (0.66, 0.84), (0.82, 0.96)]

    for side in (+1, -1):
        for (zb, zt, hw), v_box in zip(medallions, v_ranges):
            zm = 0.5 * (zb + zt)
            xm = st.centerline(zm)
            xb = st.centerline(zb)
            xt = st.centerline(zt)
            poly = [
                (xb, zb),
                (xm + hw * 0.58, zb + 0.26 * (zt - zb)),
                (xm + hw, zm),
                (xm + hw * 0.58, zt - 0.26 * (zt - zb)),
                (xt, zt),
                (xm - hw * 0.58, zt - 0.26 * (zt - zb)),
                (xm - hw, zm),
                (xm - hw * 0.58, zb + 0.26 * (zt - zb)),
            ]
            _add_platinum_framed_uv_plate(b, poly, 0.068, h_rm, h_fc + _base_boost(zm, 0.014), side, bh, u_box=(0.35, 0.65), v_box=v_box)
            _add_slot2_anchor(b, xm, zm, hw * 0.26, 0.24, h_fc + 0.010, h_rm + 0.012, side, KNOT_CYAN)


def _build_knot_swift_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """2. Swift (3 Cutouts): V4.3 Redesign '双枢星链 · 哥特蓝宝圣匣' — Seamless bilateral gothic filigree ribbons converging to closed apex + S-scrollwork + braided ∞ clasps + 4 bezel-set ice cabochons (holes=0)."""
    z0, z1, z_ogive, mL, mR, bh, h_frm = 7.65, 26.20, 22.45, 0.64, 0.64, 0.068, 0.136
    bezel_offs = [0.215, 0.218, 0.200]
    holes, x_sym, hw_sym, hole_safe_dx, sym_hole_loop = _swift_sym_helpers(st)
    bezel_loops = [sym_hole_loop(i, bezel_offs[i], n_half=22) for i in range(3)]

    def hole_safe_x(z: float, sgn: float) -> float:
        return x_sym(z) + sgn * hole_safe_dx(z, bezel_offs, pad=0.148, z_bot_arch=9.05, w_bot_arch=0.46)

    def outer_hw(z: float) -> float:
        hw = hw_sym(z, mL, mR, z0, z1, 0.15, 0.24, z_ogive=z_ogive)
        for zm_b, pinch in ((15.19, 0.20), (19.15, 0.16)):
            hw -= pinch * math.exp(-((z - zm_b) / 0.74) ** 2)
        if z < z_ogive:
            return max(0.24, hw)
        return max(0.0, hw)

    def outer_x(z: float, is_r: bool) -> float:
        sgn = 1.0 if is_r else -1.0
        return x_sym(z) + sgn * outer_hw(z)

    zs_full = np.linspace(z0, z1 - 0.06, 66)
    ss_full = np.linspace(0.0, 1.0, 60)

    for side in (+1, -1):
        # 1) Unbroken twin continuous filigree-sapphire gothic wing ribbons converging into closed Gothic apex (holes=0)
        for is_r in (False, True):
            sgn = 1.0 if is_r else -1.0

            def xL_half(z: float, sg=sgn) -> float:
                hw_o = outer_hw(z)
                dx_in = min(hw_o, hole_safe_dx(z, bezel_offs, pad=0.148, z_bot_arch=9.05, w_bot_arch=0.46))
                return x_sym(z) + dx_in if sg > 0 else x_sym(z) - hw_o

            def xR_half(z: float, sg=sgn) -> float:
                hw_o = outer_hw(z)
                dx_in = min(hw_o, hole_safe_dx(z, bezel_offs, pad=0.148, z_bot_arch=9.05, w_bot_arch=0.46))
                return x_sym(z) + hw_o if sg > 0 else x_sym(z) - dx_in

            # Sample the dense engraved silver-sapphire Celtic filigree center band (0.32..0.68) across each wing
            u0, u1 = (0.34, 0.66) if is_r else (0.66, 0.34)
            _build_uv_streamline_panel(b, zs_full, xL_half, xR_half, side, bh, u0, u1, 0.04, 0.96, taper_tips=True, base_boost_cm=0.024)

            # Inner grooved platinum gothic cusp rail tracing all 3 holes cleanly
            pts_in = [(hole_safe_x(float(z), sgn), float(z)) for z in zs_full if 11.15 <= float(z) <= 22.10]
            if len(pts_in) >= 4:
                b.add_bevel_rail_xz(
                    pts_in,
                    [0.052] * len(pts_in),
                    [h_frm * 0.98] * len(pts_in),
                    side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.25,
                )

            # Sculpted flowing 3D platinum knotwork S-scrollwork along the wide lower & mid flanking sapphire wings
            for za_s, zb_s, amp_s in ((11.55, 14.45, 0.44), (15.95, 18.45, 0.36)):
                zs_sc = np.linspace(za_s, zb_s, 14)
                pts_sc = []
                for idx_s, z_val in enumerate(zs_sc):
                    t_s = idx_s / max(1, len(zs_sc) - 1)
                    xi_v = hole_safe_dx(float(z_val), bezel_offs, pad=0.148, z_bot_arch=9.05, w_bot_arch=0.46)
                    xo_v = outer_hw(float(z_val))
                    dx_m = xi_v + (xo_v - xi_v) * (0.48 + amp_s * 0.35 * math.sin(t_s * math.pi * 2.0))
                    pts_sc.append((x_sym(float(z_val)) + sgn * dx_m, float(z_val)))
                b.add_bevel_rail_xz(pts_sc, [0.042 * (0.45 + 0.55 * math.sin(t * math.pi)) for t in np.linspace(0, 1, 14)], h_frm * 0.94, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.20)

            # Bottom inverted cathedral V-arch closure + sweeping gothic calyx arch on lower sapphire apron
            bot_seg = [(outer_x(z0, is_r) * (1.0 - t) + hole_safe_x(z0, sgn) * t, z0 + 0.22 * math.sin(t * math.pi * 0.5)) for t in np.linspace(0.0, 1.0, 9)]
            b.add_bevel_rail_xz(bot_seg, 0.070, h_frm + 0.020, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.22)
            zs_cal = np.linspace(8.05, 10.90, 12)
            cal_pts = [
                (
                    x_sym(float(z)) + sgn * (0.28 + 0.72 * math.sin(t * math.pi) * (hw_sym(float(z), mL, mR, z0, z1, 0.15, 0.24) * 0.56)),
                    float(z),
                )
                for z, t in zip(zs_cal, np.linspace(0.0, 1.0, 12))
            ]
            b.add_bevel_rail_xz(cal_pts, [0.048 * (0.45 + 0.55 * math.sin(t * math.pi)) for t in np.linspace(0, 1, 12)], h_frm + 0.012, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.20)

        # Unbroken closed-apex Gothic outer grooved platinum frame rail (left heel -> pointed apex at z1 -> right heel)
        zs_up = [z0 + float(s) * (z1 - z0) for s in ss_full[:-1]]
        hws_up = [0.072 * (1.0 - 0.42 * (float(s) ** 1.35)) for s in ss_full[:-1]]
        hs_up = [(h_frm + _base_boost(z0 + float(s) * (z1 - z0), 0.024)) * (1.0 - 0.18 * float(s)) for s in ss_full[:-1]]
        pts_arch = [(outer_x(zv, False), zv) for zv in zs_up] + [(x_sym(z1), z1)] + [(outer_x(zv, True), zv) for zv in reversed(zs_up)]
        hws_arch = hws_up + [0.042] + list(reversed(hws_up))
        hs_arch = hs_up + [h_frm * 0.82] + list(reversed(hs_up))
        b.add_bevel_rail_xz(pts_arch, hws_arch, hs_arch, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.22)

        # 2) Braided Infinity Figure-8 Bezels + 2 Gothic Bridge Diamond Clasps + Lower Calyx & Upper Spire Cabochons
        for idx_h, lp in enumerate(bezel_loops):
            b.add_bevel_rail_xz(lp, 0.060 - 0.004 * idx_h, h_frm + 0.008 - 0.004 * idx_h, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, closed=True, resample_ds=0.22)

        for zb_l, zt_l, rw_br in [(holes[0]["z1"] + bezel_offs[0] - 0.01, holes[1]["z0"] - bezel_offs[1] + 0.00, 0.26), (holes[1]["z1"] + bezel_offs[1] - 0.01, holes[2]["z0"] - bezel_offs[2] + 0.00, 0.22)]:
            zm = 0.5 * (zb_l + zt_l)
            xm = x_sym(zm)
            clasp = [(xm, zb_l), (xm + rw_br, zm), (xm, zt_l), (xm - rw_br, zm)]
            b.add_bevel_rail_xz(clasp, 0.062, h_frm + 0.012, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, closed=True, resample_ds=0.20)
            _add_slot2_anchor(b, xm, zm, 0.095, 0.155, bh + 0.042, h_frm + 0.022, side, KNOT_CYAN)

        # Lower Cathedral Calyx Oval Bezel + Focal Hero Sapphire Cabochon (z=9.85)
        z_calyx_top = holes[0]["z0"] - bezel_offs[0] + 0.04
        b.add_bevel_rail_xz([(x_sym(float(z)), float(z)) for z in np.linspace(9.05, z_calyx_top, 10)], 0.056, h_frm + 0.016, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.22)
        xm_c = x_sym(9.85)
        b.add_bevel_rail_xz([(xm_c + 0.22 * math.cos(a), 9.85 + 0.42 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 18, endpoint=False)], 0.054, h_frm + 0.018, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, closed=True, resample_ds=0.18)
        _add_slot2_anchor(b, xm_c, 9.85, 0.145, 0.295, bh + 0.044, h_frm + 0.026, side, KNOT_CYAN)

        # Upper Lancet Spire Spine & Bezel-Set Sapphire Cabochon (z=23.25) stopping cleanly inside closed apex
        h1_top = holes[2]["z1"] + bezel_offs[2] - 0.04
        b.add_bevel_rail_xz([(x_sym(float(z)), float(z)) for z in np.linspace(h1_top, z1 - 0.28, 14)], [0.054 * (1.0 - 0.60 * t) for t in np.linspace(0, 1, 14)], [h_frm * (1.0 - 0.22 * t) for t in np.linspace(0, 1, 14)], side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, cap_start=True, cap_end=True, resample_ds=0.24)
        xm_s = x_sym(23.25)
        b.add_bevel_rail_xz([(xm_s, 22.90), (xm_s + 0.16, 23.25), (xm_s, 23.63), (xm_s - 0.16, 23.25)], 0.048, h_frm + 0.010, side, KNOT_SILVER_HI, KNOT_SILVER_LO, grooved_celtic=True, closed=True, resample_ds=0.18)
        _add_slot2_anchor(b, xm_s, 23.25, 0.082, 0.195, bh + 0.038, h_frm + 0.020, side, KNOT_CYAN)


# ==============================================================================
# RUNE 3 V4.2: SHATTER PEAKS (三峰纹 · Bright Brushed Gunmetal Chamfer + Full 5-Tier Obsidian)
# ==============================================================================
def build_peaks_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    v = b.variant
    if v == "swift_blade":
        _build_peaks_swift_v4(b, st)
    elif v == "crescent_recurve_blade":
        _build_peaks_crescent_v4(b, st)
    else:
        _build_peaks_clipped_streamline_v4(b, st, v)


def _build_peaks_clipped_streamline_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame, v: str):
    """5-tier tightly nested V-chevron obsidian armor with flared 3-prong base (HeavyBack, Factory, FoldedBalanced, CrystalStrata)."""
    z0, z1 = 7.65, 25.95
    if v == "heavy_back_blade":
        mL, mR, bh, h_rm, h_fc, flare = 0.86, 0.62, 0.086, 0.152, 0.162, 0.22
    elif v == "folded_balanced_blade":
        mL, mR, bh, h_rm, h_fc, flare = 0.82, 0.82, 0.090, 0.156, 0.166, 0.22
    elif v == "crystal_strata_blade":
        # Concept Board 3 Blade 6: full-length 5-tier parallel nested V-chevrons + 3-prong flared base clearing crystal strata ridge
        mL, mR, bh, h_rm, h_fc, flare = 0.70, 0.70, 0.118, 0.178, 0.188, 0.24
    else:  # factory
        mL, mR, bh, h_rm, h_fc, flare = 0.72, 0.72, 0.076, 0.144, 0.154, 0.24

    zs_lut = np.linspace(7.50, 26.80, 320)
    xL_lut = np.array([_inset_pair_for_variant(st, float(z), mL, mR, z0, z1, 0.10, flare)[0] for z in zs_lut])
    xR_lut = np.array([_inset_pair_for_variant(st, float(z), mL, mR, z0, z1, 0.10, flare)[1] for z in zs_lut])
    env_xL = lambda z: float(np.interp(z, zs_lut, xL_lut))
    env_xR = lambda z: float(np.interp(z, zs_lut, xR_lut))

    m_v = 1.04
    gap = 0.19
    dz_g = gap * math.sqrt(1.0 + m_v * m_v)
    v_cur = lambda x, xa, za: za - m_v * abs(x - xa)

    def inter_env(xa: float, za: float, is_l: bool) -> tuple[float, float]:
        bx, bz, bd = xa, za, 999.0
        for zv in np.linspace(7.65, 26.2, 340):
            xe = env_xL(float(zv)) if is_l else env_xR(float(zv))
            d = abs(v_cur(xe, xa, za) - float(zv))
            if d < bd:
                bd, bx, bz = d, xe, float(zv)
        return bx, bz

    xc1, xc2, xc3, xc4, xc5 = st.centerline(10.5), st.centerline(14.8), st.centerline(18.6), st.centerline(22.0), st.centerline(24.7)
    za1_t, za2_t, za3_t, za4_t, za5_t = 12.60, 16.55, 20.15, 23.35, 25.95
    za2_b, za3_b, za4_b, za5_b = za1_t + dz_g, za2_t + dz_g, za3_t + dz_g, za4_t + dz_g

    plates = []
    # Tier 1 Flared 3-Prong Guard Bastion down to z0=7.65
    gap_cl, k_diag = 0.18, 0.24
    dx_d = gap_cl * math.sqrt(1.0 + k_diag * k_diag)
    x_cl_L, x_cl_R = xc1 - 0.90, xc1 + 0.90
    zt1_l, zt1_r = v_cur(x_cl_L, xc1, za1_t), v_cur(x_cl_R, xc1, za1_t)
    x1c_lb = max(env_xL(z0) + 0.56, x_cl_L - k_diag * max(0.45, zt1_l - 8.2))
    x1c_rb = min(env_xR(z0) - 0.56, x_cl_R + k_diag * max(0.45, zt1_r - 8.2))
    poly_1c = [(xc1, 9.15), (x1c_rb, max(z0, v_cur(x1c_rb, xc1, 9.15))), (x_cl_R, zt1_r), (xc1, za1_t), (x_cl_L, zt1_l), (x1c_lb, max(z0, v_cur(x1c_lb, xc1, 9.15)))]
    plates.append((poly_1c, 0.088, h_rm + 0.010, h_fc + 0.010))
    for is_l, x_ref, x_ref_b in ((True, x_cl_L, x1c_lb), (False, x_cl_R, x1c_rb)):
        xe_t, ze_t = inter_env(xc1, za1_t, is_l)
        xin_t = max(xe_t + 0.26, x_ref - dx_d) if is_l else min(xe_t - 0.26, x_ref + dx_d)
        xe_b = env_xL(z0) if is_l else env_xR(z0)
        xin_b = max(xe_b + 0.24, x_ref_b - dx_d) if is_l else min(xe_b - 0.24, x_ref_b + dx_d)
        if abs(xin_t - xe_t) > 0.26 and abs(xin_b - xe_b) > 0.22:
            pfl = [(xe_b, z0), (xin_b, z0 + 0.05), (xin_t, v_cur(xin_t, xc1, za1_t)), (xe_t, ze_t)]
            plates.append((pfl if is_l else list(reversed(pfl)), 0.076, h_rm + 0.008, h_fc + 0.008))

    # Tier 2
    xe2_lt, ze2_lt = inter_env(xc2, za2_t, True)
    xe2_rt, ze2_rt = inter_env(xc2, za2_t, False)
    xe2_lb, ze2_lb = inter_env(xc1, za2_b, True)
    xe2_rb, ze2_rb = inter_env(xc1, za2_b, False)
    plates.append(([(xc1, za2_b), (xe2_rb, ze2_rb), (xe2_rt, ze2_rt), (xc2, za2_t), (xe2_lt, ze2_lt), (xe2_lb, ze2_lb)], 0.088, h_rm, h_fc))

    # Tier 3 (with HeavyBack z=20.55 clip-point vertex lock)
    xe3_lb, ze3_lb = inter_env(xc2, za3_b, True)
    xe3_rb, ze3_rb = inter_env(xc2, za3_b, False)
    xe3_lt, ze3_lt = inter_env(xc3, za3_t, True)
    xe3_rt, ze3_rt = inter_env(xc3, za3_t, False)
    clip3 = [(env_xL(20.55), 20.55)] if (v == "heavy_back_blade" and ze3_lb + 0.14 < 20.55 < ze3_lt - 0.14) else []
    plates.append(([(xc2, za3_b), (xe3_rb, ze3_rb), (xe3_rt, ze3_rt), (xc3, za3_t), (xe3_lt, ze3_lt)] + clip3 + [(xe3_lb, ze3_lb)], 0.088, h_rm, h_fc))

    # Tier 4
    xe4_lb, ze4_lb = inter_env(xc3, za4_b, True)
    xe4_rb, ze4_rb = inter_env(xc3, za4_b, False)
    xe4_lt, ze4_lt = inter_env(xc4, za4_t, True)
    xe4_rt, ze4_rt = inter_env(xc4, za4_t, False)
    clip4 = [(env_xL(20.55), 20.55)] if (v == "heavy_back_blade" and ze4_lb + 0.14 < 20.55 < ze4_lt - 0.14) else []
    plates.append(([(xc3, za4_b), (xe4_rb, ze4_rb), (xe4_rt, ze4_rt), (xc4, za4_t), (xe4_lt, ze4_lt)] + clip4 + [(xe4_lb, ze4_lb)], 0.084, h_rm * 0.96, h_fc * 0.96))

    # Tier 5 Tall Crown Spearhead
    xe5_lb, ze5_lb = inter_env(xc4, za5_b, True)
    xe5_rb, ze5_rb = inter_env(xc4, za5_b, False)
    plates.append(([(xc4, za5_b), (xe5_rb, ze5_rb), (env_xR(24.70), 24.70), (xc5, za5_t), (env_xL(24.70), 24.70), (xe5_lb, ze5_lb)], 0.076, h_rm * 0.90, h_fc * 0.90))

    for side in (+1, -1):
        for poly_xz, rw, hrm, hfc in plates:
            _add_slim_obsidian_uv_plate(b, poly_xz, rw, hrm, hfc, side, bh, uv_scale_cm=3.2)
        _add_slot2_anchor(b, xc1, 11.75, 0.05, 0.10, bh + 0.025, h_fc + 0.010, side, PEAKS_EMBER)


def _build_peaks_crescent_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """5. CrescentRecurve: 5 tightly stacked S-curved obsidian V-chevron armor plates from z=7.65..26.05."""
    z0, z1, mL, mR, bh, h_rm, h_fc = 7.65, 26.05, 0.68, 0.58, 0.060, 0.132, 0.142
    s_tiers = [(0.00, 0.25), (0.17, 0.42), (0.34, 0.59), (0.51, 0.77), (0.69, 1.00)]
    for side in (+1, -1):
        for idx_t, (sa, sb) in enumerate(s_tiers):
            sm = sa + (sb - sa) * 0.38
            zb = z0 + sa * (z1 - z0)
            zt = z0 + sb * (z1 - z0)
            zm = z0 + sm * (z1 - z0)
            xl_b, xr_b = _inset_pair_for_variant(st, zb, mL, mR, z0, z1, 0.10, 0.20)
            xl_m, xr_m = _inset_pair_for_variant(st, zm, mL, mR, z0, z1, 0.10, 0.20)
            xl_t, xr_t = _inset_pair_for_variant(st, zt, mL, mR, z0, z1, 0.10, 0.20)
            xm_b = 0.5 * (xl_b + xr_b)
            xm_t = 0.5 * (xl_t + xr_t)
            z_notch = zb + (0.32 if idx_t == 4 else 0.36) * (zt - zb)
            poly = [(xm_b, z_notch), (xr_b, zb), (xr_m, zm), (xm_t, zt), (xl_m, zm), (xl_b, zb)]
            _add_slim_obsidian_uv_plate(b, poly, 0.086, h_rm, h_fc + _base_boost(zm, 0.012), side, bh + _base_boost(zm, 0.012), uv_scale_cm=3.0)
        _add_slot2_anchor(b, st.centerline(11.6), 11.6, 0.05, 0.10, bh + 0.025, h_fc + 0.010, side, PEAKS_EMBER)


def _build_peaks_strata_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """6. CrystalStrata: Concept Board 3 Blade 6 — Full-length 5-tier tightly nested obsidian chevron armor (z=7.65..25.60) with bright brushed steel rims."""
    z0, z1, mL, mR, bh, h_rm, h_fc = 7.65, 25.60, 0.70, 0.70, 0.118, 0.178, 0.188
    # Tier 1 flared 3-prong base (z=7.65..12.60) + 3 tight stacked chevrons + tall spearhead crown (z=21.85..25.60)
    tiers = [(7.65, 12.60), (12.40, 16.05), (15.85, 19.35), (19.15, 22.40), (22.15, 25.60)]
    for side in (+1, -1):
        for idx_t, (zb, zt) in enumerate(tiers):
            zm = zb + 0.42 * (zt - zb)
            xl_b, xr_b = _inset_pair_for_variant(st, zb, mL, mR, z0, z1, 0.10, 0.24)
            xl_m, xr_m = _inset_pair_for_variant(st, zm, mL, mR, z0, z1, 0.10, 0.24)
            xl_t, xr_t = _inset_pair_for_variant(st, zt, mL, mR, z0, z1, 0.10, 0.24)
            xm_b = 0.5 * (xl_b + xr_b)
            xm_t = 0.5 * (xl_t + xr_t)
            z_notch = zb + (0.28 if idx_t == 0 else 0.34) * (zt - zb)
            if idx_t == 4:  # Tall crown spearhead
                poly = [(xm_b, z_notch), (xr_b, zb), (xr_m, zm), (xm_t, zt), (xl_m, zm), (xl_b, zb)]
            else:
                poly = [(xm_b, z_notch), (xr_b, zb), (xr_m, zm), (xm_t, zt), (xl_m, zm), (xl_b, zb)]
            _add_slim_obsidian_uv_plate(b, poly, 0.092, h_rm, h_fc, side, bh, uv_scale_cm=3.0)
        _add_slot2_anchor(b, st.centerline(11.6), 11.6, 0.05, 0.10, bh + 0.025, h_fc + 0.010, side, PEAKS_EMBER)


def _build_peaks_swift_v4(b: UniversalCadReliefBuilder, st: BladeStreamlineFrame):
    """2. Swift (3 Cutouts): V4.3 Redesign '裂锋双翼 · 叠棱玄甲' — 5-tier 48-deg swept split-chevron obsidian armor + exact 0.000mm bilateral symmetry (holes=0)."""
    z0, z1, mL, mR, bh, h_rm, h_fc = 7.65, 25.75, 0.66, 0.66, 0.068, 0.136, 0.146
    bezel_offs = [0.22, 0.22, 0.22]
    holes, x_sym, hw_sym, hole_safe_dx, _ = _swift_sym_helpers(st)

    def _hw(z: float) -> float:
        return hw_sym(z, mL, mR, z0, z1, 0.15, 0.24)

    def _xi(z: float) -> float:
        # Strict concentric clearance outside all 3 holes (holes=0)
        return max(0.24, hole_safe_dx(z, bezel_offs, pad=0.140, z_bot_arch=0.0, w_bot_arch=0.0))

    plates = []
    # Tier 1: Flared 3-prong chevron guard bastion (z=7.65..11.12)
    xs0, xs_m, xs_t = x_sym(7.65), x_sym(9.45), x_sym(11.12)
    hw0, hwm = _hw(7.65), _hw(9.45)
    plates.append([(xs0, 8.62), (xs0 + hw0, 7.65), (xs_m + hwm, 9.45), (xs_t, 11.12), (xs_m - hwm, 9.45), (xs0 - hw0, 7.65)])

    # Tiers 2, 3, 4: Swept 48-deg split-chevron flank wings (< >) hugging Hole 3, Hole 2, and Hole 1 (holes=0)
    for zb, zt, slope_dz in ((11.24, 14.80, 0.64), (15.62, 18.80, 0.54), (19.52, 22.00, 0.44)):
        zm_o = zb + 0.40 * (zt - zb)
        zm_i = zb + 0.50 * (zt - zb)
        z_in_b = zb + slope_dz
        z_out_t = zt - slope_dz
        for sgn in (-1.0, +1.0):
            d_in_b = _xi(z_in_b)
            d_in_m = _xi(zm_i)
            d_in_t = _xi(zt)
            d_out_b = _hw(zb)
            d_out_m = _hw(zm_o)
            d_out_t = _hw(z_out_t)
            if min(d_out_b - d_in_b, d_out_m - d_in_m, d_out_t - d_in_t) < 0.22:
                continue
            pts = [
                (x_sym(z_in_b) + sgn * d_in_b, z_in_b),
                (x_sym(zb) + sgn * d_out_b, zb),
                (x_sym(zm_o) + sgn * d_out_m, zm_o),
                (x_sym(z_out_t) + sgn * d_out_t, z_out_t),
                (x_sym(zt) + sgn * d_in_t, zt),
                (x_sym(zm_i) + sgn * d_in_m, zm_i),
            ]
            plates.append(pts)

    # Twin compact diamond-chevron clasps strictly inside the solid crystal bridges between holes (holes=0)
    for zb_l, zt_l, w_br in (
        (holes[0]["z1"] + 0.20, holes[1]["z0"] - 0.20, 0.28),
        (holes[1]["z1"] + 0.20, holes[2]["z0"] - 0.20, 0.24),
    ):
        zm = 0.5 * (zb_l + zt_l)
        xm = x_sym(zm)
        plates.append([(xm, zb_l + 0.04), (xm + w_br, zm), (xm, zt_l - 0.04), (xm - w_br, zm)])

    # Tier 5: Tall swept obsidian spearhead crown (z=22.08..25.75) matching sister blades
    xt_b, xt_s, xt_a = x_sym(22.08), x_sym(23.38), x_sym(25.75)
    hwt_b, hwt_s = _hw(22.08), _hw(23.38)
    plates.append([(xt_b, 22.88), (xt_b + hwt_b, 22.08), (xt_s + hwt_s, 23.38), (xt_a, 25.75), (xt_s - hwt_s, 23.38), (xt_b - hwt_b, 22.08)])

    for side in (+1, -1):
        for p_xz in plates:
            _add_slim_obsidian_uv_plate(b, p_xz, 0.084, h_rm, h_fc + _base_boost(p_xz[0][1], 0.012), side, bh + _base_boost(p_xz[0][1], 0.012), uv_scale_cm=2.8)
        _add_slot2_anchor(b, x_sym(10.05), 10.05, 0.05, 0.11, bh + 0.025, h_fc + 0.012, side, PEAKS_EMBER)
        _add_slot2_anchor(b, x_sym(15.19), 15.19, 0.04, 0.08, bh + 0.025, h_fc + 0.010, side, PEAKS_EMBER)
        _add_slot2_anchor(b, x_sym(19.15), 19.15, 0.04, 0.07, bh + 0.025, h_fc + 0.010, side, PEAKS_EMBER)


RUNE_BUILDERS_V4 = {
    "knife_mark_wing": build_wing_v4,
    "knife_mark_knot": build_knot_v4,
    "knife_mark_peaks": build_peaks_v4,
}


# ==============================================================================
# Studio Render & Export Pipeline
# ==============================================================================
def setup_cycles_optix(rx: int, ry: int, samples: int):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type in ("OPTIX", "CUDA")
    sc.cycles.device = "GPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = rx
    sc.render.resolution_y = ry
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"


def setup_studio_lights():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("V4Studio")
    sc.world = w
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.036, 0.042, 0.052, 1.0)
    bg_cam.inputs["Strength"].default_value = 0.65
    bg_env = nt.nodes.new("ShaderNodeBackground")
    bg_env.inputs["Color"].default_value = (0.68, 0.74, 0.86, 1.0)
    bg_env.inputs["Strength"].default_value = 0.30
    mix_s = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix_s.inputs["Fac"])
    nt.links.new(bg_env.outputs["Background"], mix_s.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_s.inputs[2])
    nt.links.new(mix_s.outputs["Shader"], out.inputs["Surface"])

    def area(name, loc, target, energy, size, col):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)

    t = (0.0, 0.0, 0.165)
    area("KeyTopLeft", (-0.36, 0.34, 0.42), t, 4.2, 0.26, (1.0, 0.97, 0.92))
    area("RimRight", (0.42, 0.22, 0.14), t, 2.8, 0.20, (0.76, 0.88, 1.0))
    area("SoftFill", (0.04, 0.58, 0.12), t, 0.80, 0.45, (0.88, 0.92, 1.0))


def render_cam(cam_obj, sc, loc, tgt, ortho_scale, lens, out_path: Path, rx: int, ry: int, samples: int, track_up):
    cam_obj.data.clip_start = 0.002
    cam_obj.data.clip_end = 10.0
    cam_obj.data.type = "ORTHO" if ortho_scale is not None else "PERSP"
    if ortho_scale is not None:
        cam_obj.data.ortho_scale = ortho_scale
    else:
        cam_obj.data.lens = lens
    cam_obj.location = loc
    fwd = (Vector(tgt) - Vector(loc)).normalized()
    up_proj = (track_up - fwd * track_up.dot(fwd)).normalized()
    right = fwd.cross(up_proj).normalized()
    real_up = right.cross(fwd).normalized()
    cam_obj.rotation_euler = Matrix((right, real_up, -fwd)).transposed().to_euler()
    sc.render.resolution_x = rx
    sc.render.resolution_y = ry
    sc.cycles.samples = samples
    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def build_one(rune_id: str, variant: str, render_macro: bool, out_dir: Path) -> dict:
    t0 = time.time()
    rune_tag = RUNES[rune_id]
    suffix, base_fbx = VARIANTS[variant]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_cycles_optix(420, 680, 56)
    setup_studio_lights()
    sc = bpy.context.scene

    bpy.ops.import_scene.fbx(filepath=str(base_fbx))
    lp_blade_obj = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))
    lp_blade_obj.data.materials.clear()
    lp_blade_obj.data.materials.append(create_white_crystal_material(BASE_DIFFUSE))

    sf = BladeSurfaceField("crystal_dagger", variant, lp_blade_obj, 0)
    st = BladeStreamlineFrame(variant)
    builder = UniversalCadReliefBuilder(sf, variant)
    RUNE_BUILDERS_V4[rune_id](builder, st)

    mats = create_v4_cycles_materials(rune_tag)
    mesh_name = f"SM_CrystalDagger_Rune{rune_tag}_{suffix}"
    relief_obj, geo_stats = builder.finalize_and_bake_ao(mesh_name, mats, lp_blade_obj, sc.collection)

    fbx_out = out_dir / f"{mesh_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    relief_obj.select_set(True)
    bpy.context.view_layer.objects.active = relief_obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        bake_space_transform=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        path_mode="STRIP",
        add_leaf_bones=False,
        colors_type="SRGB",
    )

    cam_d = bpy.data.cameras.new("RenderCam")
    cam_o = bpy.data.objects.new("RenderCam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o

    hero_img = TILES_DIR / f"v4_{rune_tag.lower()}__{variant}_hero.png"
    render_cam(cam_o, sc, (0.0, 0.45, 0.172), (0.0, 0.0, 0.172), 0.242, 50.0, hero_img, 420, 680, 56, Vector((0.0, 0.0, 1.0)))

    macro_img = None
    if render_macro:
        macro_img = TILES_DIR / f"v4_{rune_tag.lower()}__{variant}_macro4x.png"
        z_tgt = 0.156 if variant != "heavy_back_blade" else 0.185
        cx_m = float(np.interp(z_tgt * 100.0, sf.curve_z, sf.curve_x)) * 0.01
        render_cam(cam_o, sc, (cx_m + 0.044, 0.145, z_tgt - 0.036), (cx_m, 0.004, z_tgt), None, 64.0, macro_img, 960, 540, 64, Vector((0.82, 0.0, 0.57)))

    return {
        "rune": rune_id,
        "rune_tag": rune_tag,
        "variant": variant,
        "mesh_name": mesh_name,
        "fbx": str(fbx_out),
        "hero_img": str(hero_img),
        "macro_img": str(macro_img) if macro_img else None,
        **geo_stats,
        "seconds": round(time.time() - t0, 2),
    }


def compose_boards(results: list[dict], stage: str):
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default()
    by_key = {(r["rune"], r["variant"]): r for r in results}

    if stage == "prototypes":
        # 1. Prototypes vs Concept Hero Comparison
        cw, ch = 460, 440
        comp = Image.new("RGB", (cw * 3, ch * 2 + 54), (18, 21, 26))
        cd = ImageDraw.Draw(comp)
        cd.text((18, 16), "V4 HYBRID CAD x v3.2 MICRO-POM — 6 PROTOTYPE BLADES (~0.11cm SLIM PROFILE)", fill=(235, 228, 210), font=font)
        for i, r in enumerate(results):
            col, row = i % 3, i // 3
            x0, y0 = col * cw, 54 + row * ch
            t = Image.open(r["hero_img"]).convert("RGB")
            t.thumbnail((cw - 16, ch - 36), Image.Resampling.LANCZOS)
            comp.paste(t, (x0 + (cw - t.width) // 2, y0 + (ch - 32 - t.height) // 2))
            cd.text((x0 + 16, y0 + ch - 26), f"{r['mesh_name']} | {r['triangles']}t | clr>={r['visible_clearance_min_cm']}cm | holes={r['hole_intrusion_verts']}", fill=(215, 215, 225), font=font)
        comp.save(REVIEW_DIR / "qa_v4_hybrid_prototypes.png")

    macros = [r for r in results if r.get("macro_img")]
    if macros:
        mw, mh = 640, 360
        cols = min(3, len(macros))
        rows = math.ceil(len(macros) / cols)
        mb = Image.new("RGB", (cols * mw, rows * (mh + 30) + 46), (18, 21, 26))
        md = ImageDraw.Draw(mb)
        md.text((16, 14), f"V4 HYBRID 4x OBLIQUE MACRO INSPECTION ({stage.upper()})", fill=(235, 228, 210), font=font)
        for i, r in enumerate(macros):
            cx, cy = i % cols, i // cols
            t = Image.open(r["macro_img"]).convert("RGB").resize((mw - 8, mh - 8), Image.Resampling.LANCZOS)
            mb.paste(t, (cx * mw + 4, 46 + cy * (mh + 30) + 4))
            md.text((cx * mw + 10, 46 + cy * (mh + 30) + mh + 4), f"{r['mesh_name']} | tris={r['triangles']} | clr>={r['visible_clearance_min_cm']}cm | holes={r['hole_intrusion_verts']}", fill=(205, 212, 224), font=font)
        mb.save(REVIEW_DIR / ("qa_v4_hybrid_macro4x.png" if stage == "prototypes" else "qa_v4_all18_macro4x.png"))

    if len(results) == 18:
        tw, th = 310, 460
        board = Image.new("RGB", (6 * tw, 3 * (th + 26) + 52), (18, 20, 25))
        bd = ImageDraw.Draw(board)
        bd.text((16, 16), "CRYSTAL DAGGER ALL 18 UNIVERSAL RUNES V4 HYBRID (SLIM CAD x v3.2 MICRO-POM)", fill=(235, 228, 210), font=font)
        v_order = ["factory", "swift_blade", "heavy_back_blade", "folded_balanced_blade", "crescent_recurve_blade", "crystal_strata_blade"]
        r_order = ["knife_mark_wing", "knife_mark_knot", "knife_mark_peaks"]
        for ri, rune in enumerate(r_order):
            for ci, var in enumerate(v_order):
                r = by_key[(rune, var)]
                t = Image.open(r["hero_img"]).convert("RGB")
                t.thumbnail((tw - 10, th - 8), Image.Resampling.LANCZOS)
                px = ci * tw + (tw - t.width) // 2
                py = 52 + ri * (th + 26)
                board.paste(t, (px, py))
                bd.text((ci * tw + 8, py + th - 2), f"{r['rune_tag']}|{var[:14]} {r['triangles']}t", fill=(200, 208, 220), font=font)
        board.save(REVIEW_DIR / "qa_v4_all18_board.png")

        # Dedicated V4.3 Swift Blade Bilateral Symmetry & Redesign Showcase (Hero + 4x Macro per rune)
        sw_w_h, sw_w_m, sw_h = 380, 660, 440
        sw_board = Image.new("RGB", (sw_w_h + sw_w_m, 3 * (sw_h + 28) + 52), (18, 20, 25))
        sw_d = ImageDraw.Draw(sw_board)
        sw_d.text((16, 16), "V4.3 SWIFT BLADE REDESIGN -- 0.000mm BILATERAL SYMMETRY & INTEGRATED COHESION (HERO + 4x MACRO)", fill=(235, 228, 210), font=font)
        for ri, rune in enumerate(r_order):
            r = by_key[(rune, "swift_blade")]
            py = 52 + ri * (sw_h + 28)
            th_img = Image.open(r["hero_img"]).convert("RGB")
            th_img.thumbnail((sw_w_h - 14, sw_h - 10), Image.Resampling.LANCZOS)
            sw_board.paste(th_img, ((sw_w_h - th_img.width) // 2, py + (sw_h - th_img.height) // 2))
            if r.get("macro_img"):
                tm_img = Image.open(r["macro_img"]).convert("RGB").resize((sw_w_m - 14, sw_h - 10), Image.Resampling.LANCZOS)
                sw_board.paste(tm_img, (sw_w_h + 7, py + 5))
            sw_d.text((14, py + sw_h + 4), f"{r['mesh_name']} | tris={r['triangles']} | clr>={r['visible_clearance_min_cm']}cm | holes={r['hole_intrusion_verts']}", fill=(210, 216, 228), font=font)
        sw_board.save(REVIEW_DIR / "qa_v43_swift_redesign.png")
    print(f"[COMPOSE_V4_OK] stage={stage}")


def main():
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1 :]
    elif bpy is not None:
        argv = []
    else:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["prototypes", "all"], default="prototypes")
    ap.add_argument("--compose-only", action="store_true")
    args = ap.parse_args(argv)

    audit_name = "v4_hybrid_prototypes_audit.json" if args.stage == "prototypes" else "v4_hybrid_all18_audit.json"
    if args.compose_only:
        audit = json.loads((PROD_DIR / audit_name).read_text(encoding="utf-8"))
        compose_boards(audit["items"], args.stage)
        return

    out_dir = FBX_PROTO_DIR if args.stage == "prototypes" else FBX_DIR
    if args.stage == "prototypes":
        targets = [
            ("knife_mark_wing", "swift_blade", True),
            ("knife_mark_wing", "crescent_recurve_blade", True),
            ("knife_mark_wing", "crystal_strata_blade", True),
            ("knife_mark_knot", "folded_balanced_blade", True),
            ("knife_mark_peaks", "heavy_back_blade", True),
            ("knife_mark_peaks", "factory", True),
        ]
    else:
        targets = [(r_id, v_id, v_id in ("factory", "swift_blade", "crescent_recurve_blade", "folded_balanced_blade", "heavy_back_blade", "crystal_strata_blade")) for r_id in ("knife_mark_wing", "knife_mark_knot", "knife_mark_peaks") for v_id in VARIANTS]

    results = []
    for rune_id, variant, macro in targets:
        res = build_one(rune_id, variant, macro, out_dir)
        results.append(res)
        print(
            f"[V4_HYBRID] {res['mesh_name']}: tris={res['triangles']}, clr_min={res['visible_clearance_min_cm']}, "
            f"skirt_min={res['skirt_min_cm']}, holes={res['hole_intrusion_verts']}, ao_min={res['ao_min']}, slots={res['slot_tris']}, {res['seconds']}s"
        )

    audit = {
        "stage": args.stage,
        "count": len(results),
        "all_passed": all(
            r["triangles"] <= 30000
            and (r["visible_clearance_min_cm"] or 0.0) >= 0.010
            and (r["skirt_min_cm"] or 0.0) <= -0.020
            and r["hole_intrusion_verts"] == 0
            and r["ao_min"] >= 0.12
            and r["slot_tris"]["metal"] > 0
            and r["slot_tris"]["bed"] > 0
            and r["slot_tris"]["emissive"] > 0
            for r in results
        ),
        "max_triangles": max(r["triangles"] for r in results),
        "min_triangles": min(r["triangles"] for r in results),
        "items": results,
    }
    (PROD_DIR / audit_name).write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"V4_HYBRID_{args.stage.upper()}_COMPLETE count={len(results)} passed={audit['all_passed']} max_tris={audit['max_triangles']}")


if __name__ == "__main__":
    main()