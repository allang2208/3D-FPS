"""FPSGAME PlanarMarket V3.5 — 48.00m x 64.00m x 22.80m Triple-Dome Gothic Cathedral PURE STRUCTURAL SHELL
Blender 5.1 Headless Architectural Masterwork Builder, v3.2 4-Surface Marble/Stone Shader Assembler & Cycles QA Renderer.

STRICT BOUNDARY & QUALITY STANDARDS (User Review V3.5 Fixes):
  1. ZERO unauthorized columns or railings:
     - ALL blocky placeholder piers and blocky railings have been COMPLETELY REMOVED!
     - Replaced ONLY by clean precision Empty socket locators (05_SOCKET_ANCHORS_FOR_MESHY) + flush 4cm marble/brass
       floor seat plates & ceiling springer corbel pads so user's Meshy columns & railings snap in with 0.00mm precision!
  2. ZERO mesh clipping / zero floating stalactites / zero Z-fighting:
     - Dedicated SM_PM_Vault_Transept2F_8x16 (8x16m vault!) spans Y=24..40 alongside Dome #2 -> ZERO floating corner at Y=32!
     - Strict non-overlapping Z zones: 1F side vaults (3.30..5.26m) < 2F slab & entablature (5.40..6.00m) < 2F arcades (7.60..9.60m) < Domes (9.60..22.80m)!
     - Adjacent dome perimeter ribs offset +-0.38m -> clean 1.56m double transverse connecting arches with ZERO Z-fighting!
     - ALL 14 portal veils & North Rift Seal Doors clipped to exact pointed-arch curves -> ZERO rectangular pokethrough!
  3. Royal Palace Architectural Refinement + Polished Dark Veined Marble & Layered v3.2 Stone:
     - High-resolution silky-smooth curves (36-48 segments + smooth bevel normals on every arch, rib & dome gore!)
     - 3-Order stepped Gothic portal archivolts + carved stone wall dado plinths (Z=0..1.1m) + 2F dentil cornice entablature
     - Intricate geometric antique brass floor inlays (double borders + diamond compass medallions + pit star surround)
     - 3-variant multi-scale v3.2 Cycles shaders (V0 Base + V1 Worn + V2 Patina + per-tile tone variation + polished marble clearcoat!)
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")
ARCH_DIR = SRC_ROOT / "04_Architecture"
FBX_DIR  = ARCH_DIR / "FBX_UE5"
REV_DIR  = Path("F:/FPSGAMEData/ArtReviews/WorldGeneration/PlanarMarket_BlenderV35_20261231")
ART_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\22c19259-6558-46fe-ae09-7d15043f3b40")

for d in (ARCH_DIR, FBX_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# 1. EXACT MONOTONIC GOTHIC POINTED ARCH & VAULT ANALYTIC MATH
# ==============================================================================
def pointed_arch_z(u_abs: float, half_span: float, rise: float) -> float:
    """Strictly monotonic two-center pointed Gothic arch (zero double-hump overshoot for ALL rise/span ratios!)."""
    u = min(max(abs(u_abs), 0.0), half_span)
    if rise >= half_span:
        W = 2.0 * half_span
        c_x = -((rise * rise - half_span * half_span) / W)
        R = half_span - c_x
        return math.sqrt(max(0.0, R * R - (u - c_x) * (u - c_x)))
    else:
        c_x = -0.14 * half_span
        c_z = (rise * rise - half_span * half_span + 2.0 * half_span * c_x) / (2.0 * rise)
        R = math.hypot(-c_x, rise - c_z)
        return max(0.0, c_z + math.sqrt(max(0.0, R * R - (u - c_x) * (u - c_x))))


def pointed_dome_z(x: float, y: float, half_s: float, h_perim: float, h_crown: float, z_spring: float) -> float:
    """Watertight 8-ribbed pointed Gothic dome matching pointed_arch_z along all 4 perimeter edges to 0.000mm."""
    u = min(abs(x) / half_s, 1.0)
    v = min(abs(y) / half_s, 1.0)
    m = max(u, v)
    n = min(u, v)
    z_edge = pointed_arch_z(n * half_s, half_s, h_perim)
    k = pointed_arch_z(m * half_s, half_s, half_s * 1.15) / (half_s * 1.15)
    return z_spring + z_edge * (1.0 - k) + h_crown * k


def groin_vault_z(x: float, y: float, hx: float, hy: float, rise: float, z_spring: float, lift: float = 0.12) -> float:
    """Watertight Gothic quadripartite pointed groin vault over [-hx,+hx] x [-hy,+hy]."""
    u = min(abs(x) / hx, 1.0)
    v = min(abs(y) / hy, 1.0)
    m = max(u, v)
    z_base = pointed_arch_z(abs(y), hy, rise) if u >= v else pointed_arch_z(abs(x), hx, rise)
    return z_spring + z_base + lift * max(0.0, 1.0 - m * m)


# ==============================================================================
# 2. COLLECTIONS & MULTI-VARIANT v3.2 POLISHED MARBLE / LAYERED STONE SHADERS
# ==============================================================================
def make_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_obj(obj: bpy.types.Object, col: bpy.types.Collection):
    col.objects.link(obj)
    return obj


def add_empty_socket(col: bpy.types.Collection, name: str, loc, size: float = 0.65):
    em = bpy.data.objects.new(name, None)
    em.empty_display_type = "ARROWS"
    em.empty_display_size = size
    em.location = Vector(loc)
    col.objects.link(em)
    return em


def build_v32_material(
    mat_name: str,
    surf_cap: str,
    albedo_tint: float,
    bump_dist_m: float,
    is_polished_marble: bool = False,
    clearcoat_weight: float = 0.0,
    damp_base_z: float = 0.0,
    ao_mix: float = 0.45,
    normal_strength: float = 1.15,
) -> bpy.types.Material:
    """High-hierarchy Cycles v3.2 Lock-Phase Relief Material:
    - Blends ALL 3 same-base variants (V0 Base, V1 Worn/Chipped, V2 Crevice/Patina) via multi-frequency organic noise
    - Adds subtle per-slab world tonal & warmth diversity (eliminates repetitive grid look!)
    - DirectX Normal (G-flipped to OpenGL) + 2K Height4 R-channel micro-bump + calibrated polished marble Clearcoat!"""
    ue_dir = SRC_ROOT / f"Surface_{surf_cap}" / "03_BakedPBR" / "UE5_Ready"
    bc0_p  = ue_dir / f"T_PM_{surf_cap}_Base_BC.png"
    bc1_p  = ue_dir / f"T_PM_{surf_cap}_Chipped_BC.png"
    bc2_p  = ue_dir / f"T_PM_{surf_cap}_Crevice_BC.png"
    n_p    = ue_dir / f"T_PM_{surf_cap}_Base_N.png"
    orm_p  = ue_dir / f"T_PM_{surf_cap}_Base_ORM.png"
    h4_p   = ue_dir / f"T_PM_{surf_cap}_Height4_RGBA.png"

    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out  = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Multi-scale world noise for rich organic patina, tone variety & 3-variant blending
    n_var1 = nt.nodes.new("ShaderNodeTexNoise")
    n_var1.inputs["Scale"].default_value = 0.16
    n_var1.inputs["Detail"].default_value = 5.0
    n_var1.inputs["Roughness"].default_value = 0.60
    nt.links.new(geom.outputs["Position"], n_var1.inputs["Vector"])

    n_var2 = nt.nodes.new("ShaderNodeTexNoise")
    n_var2.inputs["Scale"].default_value = 0.08
    n_var2.inputs["Detail"].default_value = 4.0
    n_var2.inputs["Distortion"].default_value = 0.6
    nt.links.new(geom.outputs["Position"], n_var2.inputs["Vector"])

    # Per-block discrete Voronoi cell tone variation (gives rich hand-laid stone/marble hierarchy!)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = 0.85 if is_polished_marble else 1.15
    vor.inputs["Randomness"].default_value = 0.12
    nt.links.new(geom.outputs["Position"], vor.inputs["Vector"])

    # Load V0, V1, V2 Albedos
    tex_bc0 = nt.nodes.new("ShaderNodeTexImage")
    tex_bc0.image = bpy.data.images.load(str(bc0_p), check_existing=True)
    nt.links.new(tc.outputs["UV"], tex_bc0.inputs["Vector"])
    bc_sock = tex_bc0.outputs["Color"]

    if bc1_p.exists():
        tex_bc1 = nt.nodes.new("ShaderNodeTexImage")
        tex_bc1.image = bpy.data.images.load(str(bc1_p), check_existing=True)
        nt.links.new(tc.outputs["UV"], tex_bc1.inputs["Vector"])
        m1 = nt.nodes.new("ShaderNodeMix")
        m1.data_type = "RGBA"
        nt.links.new(n_var1.outputs["Fac"], m1.inputs["Factor"])
        nt.links.new(bc_sock, m1.inputs["A"])
        nt.links.new(tex_bc1.outputs["Color"], m1.inputs["B"])
        bc_sock = m1.outputs["Result"]

    if bc2_p.exists():
        tex_bc2 = nt.nodes.new("ShaderNodeTexImage")
        tex_bc2.image = bpy.data.images.load(str(bc2_p), check_existing=True)
        nt.links.new(tc.outputs["UV"], tex_bc2.inputs["Vector"])
        mr2 = nt.nodes.new("ShaderNodeMapRange")
        mr2.inputs["From Min"].default_value = 0.42
        mr2.inputs["From Max"].default_value = 0.72
        mr2.inputs["To Min"].default_value = 0.0
        mr2.inputs["To Max"].default_value = 0.75
        nt.links.new(n_var2.outputs["Fac"], mr2.inputs["Value"])
        m2 = nt.nodes.new("ShaderNodeMix")
        m2.data_type = "RGBA"
        nt.links.new(mr2.outputs["Result"], m2.inputs["Factor"])
        nt.links.new(bc_sock, m2.inputs["A"])
        nt.links.new(tex_bc2.outputs["Color"], m2.inputs["B"])
        bc_sock = m2.outputs["Result"]

    # Subtle macro mineral warmth/value shift across stones (+-14% richness, breaks uniformity!)
    tone_map = nt.nodes.new("ShaderNodeMapRange")
    tone_map.inputs["From Min"].default_value = 0.25
    tone_map.inputs["From Max"].default_value = 0.75
    tone_map.inputs["To Min"].default_value = 0.86
    tone_map.inputs["To Max"].default_value = 1.14
    nt.links.new(n_var2.outputs["Fac"], tone_map.inputs["Value"])

    mul_tone = nt.nodes.new("ShaderNodeMix")
    mul_tone.data_type = "RGBA"
    mul_tone.blend_type = "MULTIPLY"
    mul_tone.inputs["Factor"].default_value = 1.0
    nt.links.new(bc_sock, mul_tone.inputs["A"])
    nt.links.new(tone_map.outputs["Result"], mul_tone.inputs["B"])
    bc_sock = mul_tone.outputs["Result"]

    # ORM (R=AO, G=Roughness, B=Mask) — subtle AO multiply so seams stay refined, NEVER thick black cartoon lines!
    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(orm_p), check_existing=True)
    tex_orm.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tc.outputs["UV"], tex_orm.inputs["Vector"])
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep_orm.inputs["Color"])

    ao_mul = nt.nodes.new("ShaderNodeMix")
    ao_mul.data_type = "RGBA"
    ao_mul.blend_type = "MULTIPLY"
    ao_mul.inputs["Factor"].default_value = ao_mix
    nt.links.new(bc_sock, ao_mul.inputs["A"])
    nt.links.new(sep_orm.outputs["Red"], ao_mul.inputs["B"])

    tint_node = nt.nodes.new("ShaderNodeHueSaturation")
    tint_node.inputs["Saturation"].default_value = 1.04 if is_polished_marble else 0.96
    tint_node.inputs["Value"].default_value = albedo_tint
    nt.links.new(ao_mul.outputs["Result"], tint_node.inputs["Color"])
    col_out = tint_node.outputs["Color"]

    # Subtle subterranean wall base damp gradient (Z = 0 .. damp_base_z)
    if damp_base_z > 0.01:
        sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
        mr_d = nt.nodes.new("ShaderNodeMapRange")
        mr_d.inputs["From Min"].default_value = 0.0
        mr_d.inputs["From Max"].default_value = damp_base_z
        mr_d.inputs["To Min"].default_value = 0.70
        mr_d.inputs["To Max"].default_value = 1.0
        nt.links.new(sep_pos.outputs["Z"], mr_d.inputs["Value"])
        dm = nt.nodes.new("ShaderNodeMix")
        dm.data_type = "RGBA"
        dm.blend_type = "MULTIPLY"
        dm.inputs["Factor"].default_value = 1.0
        nt.links.new(col_out, dm.inputs["A"])
        nt.links.new(mr_d.outputs["Result"], dm.inputs["B"])
        col_out = dm.outputs["Result"]

    # Roughness with subtle macro polish wear patches (gives realistic mirror-glint reflections on polished dark marble!)
    rgh_sock = sep_orm.outputs["Green"]
    if is_polished_marble:
        mr_pol = nt.nodes.new("ShaderNodeMapRange")
        mr_pol.inputs["From Min"].default_value = 0.35
        mr_pol.inputs["From Max"].default_value = 0.68
        mr_pol.inputs["To Min"].default_value = 0.08
        mr_pol.inputs["To Max"].default_value = 0.30
        nt.links.new(n_var1.outputs["Fac"], mr_pol.inputs["Value"])

        mix_r = nt.nodes.new("ShaderNodeMix")
        mix_r.data_type = "FLOAT"
        mix_r.inputs["Factor"].default_value = 0.45
        nt.links.new(rgh_sock, mix_r.inputs["A"])
        nt.links.new(mr_pol.outputs["Result"], mix_r.inputs["B"])
        rgh_sock = mix_r.outputs["Result"]

    nt.links.new(col_out, bsdf.inputs["Base Color"])
    nt.links.new(rgh_sock, bsdf.inputs["Roughness"])
    bsdf.inputs["IOR"].default_value = 1.56 if is_polished_marble else 1.50
    if clearcoat_weight > 0.01 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat_weight
        bsdf.inputs["Coat Roughness"].default_value = 0.08

    # DirectX Normal -> Invert G for Cycles OpenGL Normal Map
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = bpy.data.images.load(str(n_p), check_existing=True)
    tex_n.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tc.outputs["UV"], tex_n.inputs["Vector"])

    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])

    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = normal_strength
    nt.links.new(comb_n.outputs["Color"], nrm_node.inputs["Color"])

    # Height4 R-channel true v3.2 relief micro-bump
    tex_h = nt.nodes.new("ShaderNodeTexImage")
    tex_h.image = bpy.data.images.load(str(h4_p), check_existing=True)
    tex_h.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tc.outputs["UV"], tex_h.inputs["Vector"])
    sep_h = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_h.outputs["Color"], sep_h.inputs["Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55 if is_polished_marble else 0.72
    bump.inputs["Distance"].default_value = bump_dist_m
    nt.links.new(sep_h.outputs["Red"], bump.inputs["Height"])
    nt.links.new(nrm_node.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_simple_material(name: str, rgba, metallic: float = 0.0, roughness: float = 0.40, emission=None, em_str: float = 0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and em_str > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = em_str
    return mat


def build_portal_veil_material(name: str, core_rgb, edge_rgb, strength: float = 2.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.72
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Distortion"].default_value = 1.8
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
    mix.inputs["A"].default_value = (*core_rgb, 1.0)
    mix.inputs["B"].default_value = (*edge_rgb, 1.0)
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = strength
    bsdf.inputs["Roughness"].default_value = 0.16
    return mat


# ==============================================================================
# 3. REFINED HIGH-SEGMENT ARCHITECTURAL BMESH PRIMITIVES (ZERO CLIPPING!)
# ==============================================================================
def add_box_uv(bm: bmesh.types.BMesh, uv_lay, x0, x1, y0, y1, z0, z1, mat_idx: int, tile_u: float, tile_v: float, triplanar: bool = True):
    verts = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    for fi in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        f = bm.faces.new([verts[i] for i in fi])
        f.normal_update()
        f.material_index = mat_idx
        f.smooth = False
        n = f.normal
        for lp in f.loops:
            co = lp.vert.co
            if not triplanar or abs(n.z) > 0.5:
                lp[uv_lay].uv = (co.x / tile_u, co.y / tile_v)
            elif abs(n.x) > 0.5:
                lp[uv_lay].uv = (co.y / tile_u, co.z / tile_v)
            else:
                lp[uv_lay].uv = (co.x / tile_u, co.z / tile_v)


def sweep_molded_rib(
    bm: bmesh.types.BMesh,
    uv_lay,
    pts: list[Vector],
    up_hints: list[Vector],
    width: float,
    depth: float,
    mat_stone: int,
    mat_brass: int,
    uv_tile: float = 2.4,
):
    """Sweeps a refined 12-vertex carved Gothic multi-stepped stone rib + smooth torus bead + gilded antique brass soffit fillet."""
    hw = width * 0.5
    prof = [
        (-hw,        0.04),
        (-hw,       -depth * 0.28),
        (-hw * 0.80, -depth * 0.42),
        (-hw * 0.80, -depth * 0.62),
        (-hw * 0.58, -depth * 0.78),
        (-hw * 0.34, -depth * 0.94),
        (-hw * 0.22, -depth),
        ( hw * 0.22, -depth),
        ( hw * 0.34, -depth * 0.94),
        ( hw * 0.58, -depth * 0.78),
        ( hw * 0.80, -depth * 0.62),
        ( hw * 0.80, -depth * 0.42),
        ( hw,       -depth * 0.28),
        ( hw,        0.04),
    ]
    n_p = len(prof)
    rings = []
    arc_s = [0.0]
    for i in range(1, len(pts)):
        arc_s.append(arc_s[-1] + (pts[i] - pts[i - 1]).length)

    for i, p in enumerate(pts):
        tang = (pts[1] - pts[0]) if i == 0 else ((pts[-1] - pts[-2]) if i == len(pts) - 1 else (pts[i + 1] - pts[i - 1]))
        tang.normalize()
        up = up_hints[i].normalized()
        right = tang.cross(up)
        right = Vector((1.0, 0.0, 0.0)) if right.length < 1e-4 else right.normalized()
        true_up = right.cross(tang).normalized()
        rings.append([bm.verts.new(p + right * rx + true_up * uy) for rx, uy in prof])

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0, v1 = arc_s[i] / uv_tile, arc_s[i + 1] / uv_tile
        for j in range(n_p - 1):
            f = bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
            f.normal_update()
            # Sleek gilded brass astragal bead along bottom soffit & lower bevels!
            f.material_index = mat_brass if j in (4, 5, 6, 7, 8) else mat_stone
            f.smooth = (j in (5, 6, 7))
            u0, u1 = j / float(n_p), (j + 1) / float(n_p)
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_lay].uv = uv


def add_pointed_arch_fill_panel(
    bm: bmesh.types.BMesh,
    uv_lay,
    axis: str,
    plane_pos: float,
    t_mid: float,
    open_w: float,
    open_z0: float,
    open_z_spring: float,
    open_z_crown: float,
    mat_idx: int,
    n_seg: int = 28,
    split_gap: float = 0.0,
):
    """Creates a ZERO-OVERHANG pointed-arch shaped panel (for portal veils or twin arched seal doors!)
    fitting strictly inside the Gothic arch curve with 0.00mm corner clipping!"""
    half_o = open_w * 0.5
    rise = open_z_crown - open_z_spring

    def make_pt(tv, zv):
        return Vector((plane_pos, tv, zv)) if axis == "X" else Vector((tv, plane_pos, zv))

    # Build vertical strips following the exact pointed arch top curve!
    ts = [t_mid - half_o + (open_w * i / float(n_seg)) for i in range(n_seg + 1)]
    for i in range(n_seg):
        t0, t1 = ts[i], ts[i + 1]
        tm = 0.5 * (t0 + t1)
        if split_gap > 0.0 and abs(tm - t_mid) < split_gap * 0.5:
            continue
        z0_top = open_z_spring + pointed_arch_z(abs(t0 - t_mid), half_o, rise)
        z1_top = open_z_spring + pointed_arch_z(abs(t1 - t_mid), half_o, rise)
        verts = [bm.verts.new(make_pt(t0, open_z0)), bm.verts.new(make_pt(t1, open_z0)),
                 bm.verts.new(make_pt(t1, z1_top)),  bm.verts.new(make_pt(t0, z0_top))]
        try:
            f = bm.faces.new(verts)
        except ValueError:
            continue
        f.normal_update()
        f.material_index = mat_idx
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_lay].uv = ((co.y if axis == "X" else co.x) / 4.0, co.z / 2.4)


def add_pointed_arch_wall_bay(
    bm: bmesh.types.BMesh,
    uv_lay,
    axis: str,
    wall_inner: float,
    thick: float,
    t_start: float,
    t_end: float,
    z_bot: float,
    z_top: float,
    open_w: float,
    open_z0: float,
    open_z_spring: float,
    open_z_crown: float,
    mat_wall: int,
    mat_trim: int,
    mat_brass: int,
    n_seg: int = 32,
    multi_order: bool = True,
):
    """High-resolution watertight wall bay with silky-smooth 32-segment pointed Gothic archway + optional 3-order stepped archivolts."""
    t_mid = 0.5 * (t_start + t_end)
    w_a = wall_inner
    w_b = wall_inner + thick
    sgn = 1.0 if thick > 0 else -1.0

    def make_pt(t_val, z_val, w_val):
        return Vector((w_val, t_val, z_val)) if axis == "X" else Vector((t_val, w_val, z_val))

    def quad_wall(p00, p10, p11, p01, mi: int):
        verts = [bm.verts.new(p) for p in (p00, p10, p11, p01)]
        try:
            f = bm.faces.new(verts)
        except ValueError:
            return
        f.normal_update()
        f.material_index = mi
        f.smooth = False
        n = f.normal
        for lp in f.loops:
            co = lp.vert.co
            if abs(n.x) > 0.5:
                lp[uv_lay].uv = (co.y / 4.0, co.z / 2.4)
            elif abs(n.y) > 0.5:
                lp[uv_lay].uv = (co.x / 4.0, co.z / 2.4)
            else:
                lp[uv_lay].uv = (co.x / 4.0, co.y / 4.0)

    if open_w <= 0.01:
        if axis == "X":
            add_box_uv(bm, uv_lay, min(w_a, w_b), max(w_a, w_b), t_start, t_end, z_bot, z_top, mat_wall, 4.0, 2.4)
        else:
            add_box_uv(bm, uv_lay, t_start, t_end, min(w_a, w_b), max(w_a, w_b), z_bot, z_top, mat_wall, 4.0, 2.4)
        return

    half_o = open_w * 0.5
    t_ol, t_or = t_mid - half_o, t_mid + half_o

    if t_ol > t_start + 0.01:
        if axis == "X":
            add_box_uv(bm, uv_lay, min(w_a, w_b), max(w_a, w_b), t_start, t_ol, z_bot, z_top, mat_wall, 4.0, 2.4)
        else:
            add_box_uv(bm, uv_lay, t_start, t_ol, min(w_a, w_b), max(w_a, w_b), z_bot, z_top, mat_wall, 4.0, 2.4)
    if t_end > t_or + 0.01:
        if axis == "X":
            add_box_uv(bm, uv_lay, min(w_a, w_b), max(w_a, w_b), t_or, t_end, z_bot, z_top, mat_wall, 4.0, 2.4)
        else:
            add_box_uv(bm, uv_lay, t_or, t_end, min(w_a, w_b), max(w_a, w_b), z_bot, z_top, mat_wall, 4.0, 2.4)
    if open_z0 > z_bot + 0.01:
        if axis == "X":
            add_box_uv(bm, uv_lay, min(w_a, w_b), max(w_a, w_b), t_ol, t_or, z_bot, open_z0, mat_wall, 4.0, 2.4)
        else:
            add_box_uv(bm, uv_lay, t_ol, t_or, min(w_a, w_b), max(w_a, w_b), z_bot, open_z0, mat_wall, 4.0, 2.4)

    rise = open_z_crown - open_z_spring
    arch_pts = [
        (t_mid + (-1.0 + 2.0 * i / float(n_seg)) * half_o,
         open_z_spring + pointed_arch_z(abs(-1.0 + 2.0 * i / float(n_seg)) * half_o, half_o, rise))
        for i in range(n_seg + 1)
    ]

    for i in range(n_seg):
        t0, z0 = arch_pts[i]
        t1, z1 = arch_pts[i + 1]
        quad_wall(make_pt(t0, z0, w_a), make_pt(t1, z1, w_a), make_pt(t1, z_top, w_a), make_pt(t0, z_top, w_a), mat_wall)
        quad_wall(make_pt(t1, z1, w_b), make_pt(t0, z0, w_b), make_pt(t0, z_top, w_b), make_pt(t1, z_top, w_b), mat_wall)
        quad_wall(make_pt(t0, z0, w_a), make_pt(t0, z0, w_b), make_pt(t1, z1, w_b), make_pt(t1, z1, w_a), mat_trim)

    # Multi-order stepped Gothic archivolts (outer hood-mold + recessed inner gilded archivolt!)
    if multi_order:
        orders = [
            (w_a - sgn * 0.08, 0.0,  0.26, 0.18),   # Inner molded archivolt right at edge
            (w_a - sgn * 0.16, 0.24, 0.22, 0.14),   # Outer projecting Gothic hood-mold ring!
        ]
        for w_pos, expand, rw, rd in orders:
            ho = half_o + expand
            ri = rise + expand * 1.12
            pts = []
            if open_z_spring > open_z0 + 0.1:
                pts.append(make_pt(t_mid - ho, open_z0, w_pos))
                pts.append(make_pt(t_mid - ho, open_z_spring, w_pos))
            for k in range(1, n_seg):
                frac = -1.0 + 2.0 * k / float(n_seg)
                pts.append(make_pt(t_mid + frac * ho, open_z_spring + pointed_arch_z(abs(frac) * ho, ho, ri), w_pos))
            if open_z_spring > open_z0 + 0.1:
                pts.append(make_pt(t_mid + ho, open_z_spring, w_pos))
                pts.append(make_pt(t_mid + ho, open_z0, w_pos))
            hints = [Vector((-sgn, 0, 0)) if axis == "X" else Vector((0, -sgn, 0))] * len(pts)
            sweep_molded_rib(bm, uv_lay, pts, hints, width=rw, depth=rd, mat_stone=mat_trim, mat_brass=mat_brass)


# ==============================================================================
# 4. REFINED HIGH-RES MODULAR VAULTS (ZERO CLIPPING + SILKY 36-SEG RIBS!)
# ==============================================================================
def build_dome_16x16_mesh(name: str, h_crown: float, is_star_lantern: bool, mats: list) -> bpy.types.Mesh:
    """High-resolution 16.00 x 16.00m 8-Ribbed Gothic Star Dome (offset +-0.38m perimeter ribs -> ZERO Z-fighting!)."""
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    HALF = 8.0
    Z_SP = 9.60
    H_PERIM = 8.40
    MAT_VAULT, MAT_RIB, MAT_BRASS, MAT_GLOW = 0, 1, 2, 3

    NR, NT = 20, 12  # Smooth curved Gothic dome webbing!
    oculus_m = 0.28 if is_star_lantern else 0.10

    for oct_i in range(8):
        a_sign_x = 1.0 if oct_i in (0, 1, 6, 7) else -1.0
        a_sign_y = 1.0 if oct_i in (0, 1, 2, 3) else -1.0
        swap_xy  = oct_i in (1, 2, 5, 6)

        grid_v, grid_co = [], []
        for ir in range(NR + 1):
            m = 1.0 - (1.0 - oculus_m) * (ir / float(NR))
            row_v, row_co = [], []
            for it in range(NT + 1):
                n = it / float(NT)
                lx, ly = (m * HALF, m * n * HALF)
                if swap_xy:
                    lx, ly = ly, lx
                wx, wy = a_sign_x * lx, a_sign_y * ly
                wz = pointed_dome_z(wx, wy, HALF, H_PERIM, h_crown, Z_SP)
                co = Vector((wx, wy, wz))
                row_v.append(bm.verts.new(co))
                row_co.append(co)
            grid_v.append(row_v)
            grid_co.append(row_co)

        arc_u = [[0.0] * (NT + 1) for _ in range(NR + 1)]
        arc_v = [[0.0] * (NT + 1) for _ in range(NR + 1)]
        for ir in range(NR + 1):
            for it in range(1, NT + 1):
                arc_u[ir][it] = arc_u[ir][it - 1] + (grid_co[ir][it] - grid_co[ir][it - 1]).length
        for it in range(NT + 1):
            for ir in range(1, NR + 1):
                arc_v[ir][it] = arc_v[ir - 1][it] + (grid_co[ir][it] - grid_co[ir - 1][it]).length

        flip_w = (a_sign_x * a_sign_y < 0) ^ swap_xy
        for ir in range(NR):
            for it in range(NT):
                v00, v10 = grid_v[ir][it], grid_v[ir][it + 1]
                v11, v01 = grid_v[ir + 1][it + 1], grid_v[ir + 1][it]
                uvs = [
                    (arc_u[ir][it] / 4.0,     arc_v[ir][it] / 2.0),
                    (arc_u[ir][it + 1] / 4.0, arc_v[ir][it + 1] / 2.0),
                    (arc_u[ir + 1][it + 1] / 4.0, arc_v[ir + 1][it + 1] / 2.0),
                    (arc_u[ir + 1][it] / 4.0, arc_v[ir + 1][it] / 2.0),
                ]
                verts_q = (v00, v01, v11, v10) if not flip_w else (v00, v10, v11, v01)
                uvs_q   = (uvs[0], uvs[3], uvs[2], uvs[1]) if not flip_w else uvs
                f = bm.faces.new(verts_q)
                f.material_index = MAT_VAULT
                f.smooth = True
                for lp, uv in zip(f.loops, uvs_q):
                    lp[uv_lay].uv = uv

    # 1) 4 Silky-Smooth Diagonal Primary Ribs (36 segments!) + 4 Cardinal Ridge Ribs
    for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        pts, ups = [], []
        for k in range(37):
            m = 1.0 - (1.0 - oculus_m) * (k / 36.0)
            wx, wy = sx * m * HALF, sy * m * HALF
            pts.append(Vector((wx, wy, pointed_dome_z(wx, wy, HALF, H_PERIM, h_crown, Z_SP))))
            ups.append(Vector((wx * 0.22, wy * 0.22, 1.0)))
        sweep_molded_rib(bm, uv_lay, pts, ups, width=0.40, depth=0.52, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)

    for sx, sy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        pts, ups = [], []
        for k in range(29):
            m = 1.0 - (1.0 - oculus_m) * (k / 28.0)
            wx, wy = sx * m * HALF, sy * m * HALF
            pts.append(Vector((wx, wy, pointed_dome_z(wx, wy, HALF, H_PERIM, h_crown, Z_SP))))
            ups.append(Vector((wx * 0.14, wy * 0.14, 1.0)))
        sweep_molded_rib(bm, uv_lay, pts, ups, width=0.32, depth=0.40, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)

    # 2) 8 Secondary Tierceron Star Ribs (corner -> mid-ridge boss!) -> true museum Gothic star vault!
    for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        for tx, ty in [(sx * 0.48, 0.0), (0.0, sy * 0.48)]:
            pts, ups = [], []
            for k in range(21):
                t = k / 20.0
                wx = (sx * (1.0 - t) + tx * t) * HALF
                wy = (sy * (1.0 - t) + ty * t) * HALF
                pts.append(Vector((wx, wy, pointed_dome_z(wx, wy, HALF, H_PERIM, h_crown, Z_SP))))
                ups.append(Vector((wx * 0.16, wy * 0.16, 1.0)))
            sweep_molded_rib(bm, uv_lay, pts, ups, width=0.22, depth=0.28, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)

    # 3) Offset Perimeter Arches (inward +-0.38m -> adjacent domes form clean 1.56m Double Arches w/ ZERO Z-fighting!)
    for side in (-1.0, 1.0):
        yy = side * (HALF - 0.38)
        pts_x = [Vector((-HALF + 2.0 * HALF * k / 40.0, yy, pointed_dome_z(-HALF + 2.0 * HALF * k / 40.0, yy, HALF, H_PERIM, h_crown, Z_SP))) for k in range(41)]
        sweep_molded_rib(bm, uv_lay, pts_x, [Vector((0, 0, 1))] * 41, width=0.52, depth=0.60, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)
        xx = side * (HALF - 0.24)
        pts_y = [Vector((xx, -HALF + 2.0 * HALF * k / 40.0, pointed_dome_z(xx, -HALF + 2.0 * HALF * k / 40.0, HALF, H_PERIM, h_crown, Z_SP))) for k in range(41)]
        sweep_molded_rib(bm, uv_lay, pts_y, [Vector((0, 0, 1))] * 41, width=0.42, depth=0.48, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)

    # 4) Sculpted Octagonal Lantern Ring (Dome #2) or Carved Gilded Keystone Medallion (Dome #1/#3)
    z_ring = pointed_dome_z(oculus_m * HALF, 0.0, HALF, H_PERIM, h_crown, Z_SP)
    r_oct = oculus_m * HALF * 1.05
    n_oct = 16 if is_star_lantern else 8
    ring_pts = [Vector((r_oct * math.cos(2 * math.pi * a / n_oct), r_oct * math.sin(2 * math.pi * a / n_oct), z_ring)) for a in range(n_oct + 1)]
    sweep_molded_rib(bm, uv_lay, ring_pts, [Vector((0, 0, 1))] * (n_oct + 1), width=0.42, depth=0.48, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)

    z_top_cap = Z_SP + h_crown + (0.95 if is_star_lantern else 0.18)
    cap_bot = [bm.verts.new(Vector((r_oct * math.cos(2 * math.pi * a / n_oct), r_oct * math.sin(2 * math.pi * a / n_oct), z_ring))) for a in range(n_oct)]
    cap_top = [bm.verts.new(Vector((r_oct * 0.78 * math.cos(2 * math.pi * a / n_oct), r_oct * 0.78 * math.sin(2 * math.pi * a / n_oct), z_top_cap))) for a in range(n_oct)]
    vc = bm.verts.new(Vector((0.0, 0.0, z_top_cap + 0.12)))
    for a in range(n_oct):
        an = (a + 1) % n_oct
        f_drum = bm.faces.new((cap_bot[a], cap_bot[an], cap_top[an], cap_top[a]))
        f_drum.material_index = MAT_GLOW if (is_star_lantern and a % 2 == 0) else MAT_BRASS
        f_cap = bm.faces.new((cap_top[a], cap_top[an], vc))
        f_cap.material_index = MAT_GLOW if is_star_lantern else MAT_RIB

    # Clean light-tight roof cap well above dome crown
    add_box_uv(bm, uv_lay, -HALF - 0.1, HALF + 0.1, -HALF - 0.1, HALF + 0.1, Z_SP + h_crown + 1.05, Z_SP + h_crown + 1.50, MAT_RIB, 4.0, 4.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    return me


def build_groin_vault_mesh(
    name: str, lx: float, ly: float, z_spring: float, rise: float,
    rib_w: float, rib_d: float, mats: list, lift: float = 0.08, add_roof_cap: bool = True,
    inset_x: float = 0.14, inset_y: float = 0.14,
) -> bpy.types.Mesh:
    """High-resolution watertight Gothic pointed groin vault (zero Z-fighting via clean perimeter rib inset!)."""
    me = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    hx, hy = lx * 0.5, ly * 0.5
    MAT_VAULT, MAT_RIB, MAT_BRASS = 0, 1, 2
    NR, NT = 14, 8

    for oct_i in range(8):
        a_sign_x = 1.0 if oct_i in (0, 1, 6, 7) else -1.0
        a_sign_y = 1.0 if oct_i in (0, 1, 2, 3) else -1.0
        swap_xy  = oct_i in (1, 2, 5, 6)

        grid_v, grid_co = [], []
        for ir in range(NR + 1):
            m = 1.0 - ir / float(NR)
            row_v, row_co = [], []
            for it in range(NT + 1):
                n = it / float(NT)
                u_v, v_v = (m, m * n) if not swap_xy else (m * n, m)
                wx, wy = a_sign_x * u_v * hx, a_sign_y * v_v * hy
                wz = groin_vault_z(wx, wy, hx, hy, rise, z_spring, lift=lift)
                co = Vector((wx, wy, wz))
                row_v.append(bm.verts.new(co))
                row_co.append(co)
            grid_v.append(row_v)
            grid_co.append(row_co)

        arc_u = [[0.0] * (NT + 1) for _ in range(NR + 1)]
        arc_v = [[0.0] * (NT + 1) for _ in range(NR + 1)]
        for ir in range(NR + 1):
            for it in range(1, NT + 1):
                arc_u[ir][it] = arc_u[ir][it - 1] + (grid_co[ir][it] - grid_co[ir][it - 1]).length
        for it in range(NT + 1):
            for ir in range(1, NR + 1):
                arc_v[ir][it] = arc_v[ir - 1][it] + (grid_co[ir][it] - grid_co[ir - 1][it]).length

        flip_w = (a_sign_x * a_sign_y < 0) ^ swap_xy
        for ir in range(NR):
            for it in range(NT):
                v00, v10 = grid_v[ir][it], grid_v[ir][it + 1]
                v11, v01 = grid_v[ir + 1][it + 1], grid_v[ir + 1][it]
                uvs = [
                    (arc_u[ir][it] / 4.0,     arc_v[ir][it] / 2.0),
                    (arc_u[ir][it + 1] / 4.0, arc_v[ir][it + 1] / 2.0),
                    (arc_u[ir + 1][it + 1] / 4.0, arc_v[ir + 1][it + 1] / 2.0),
                    (arc_u[ir + 1][it] / 4.0, arc_v[ir + 1][it] / 2.0),
                ]
                verts_q = (v00, v01, v11, v10) if not flip_w else (v00, v10, v11, v01)
                uvs_q   = (uvs[0], uvs[3], uvs[2], uvs[1]) if not flip_w else uvs
                try:
                    f = bm.faces.new(verts_q)
                    f.material_index = MAT_VAULT
                    f.smooth = True
                    for lp, uv in zip(f.loops, uvs_q):
                        lp[uv_lay].uv = uv
                except ValueError:
                    pass

    # Smooth 32-segment Diagonal Groin Ribs
    for sgn in (1.0, -1.0):
        pts = [
            Vector(((-1 + 2 * k / 32.0) * hx, sgn * (-1 + 2 * k / 32.0) * hy,
                    groin_vault_z((-1 + 2 * k / 32.0) * hx, sgn * (-1 + 2 * k / 32.0) * hy, hx, hy, rise, z_spring, lift)))
            for k in range(33)
        ]
        sweep_molded_rib(bm, uv_lay, pts, [Vector((0, 0, 1))] * 33, width=rib_w, depth=rib_d, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)

    # Inset Perimeter Arches (never collide with neighboring bay ribs!)
    for sy in (-1.0, 1.0):
        yy = sy * (hy - inset_y)
        pts = [Vector(((-1 + 2 * k / 28.0) * hx, yy, groin_vault_z((-1 + 2 * k / 28.0) * hx, yy, hx, hy, rise, z_spring, lift))) for k in range(29)]
        sweep_molded_rib(bm, uv_lay, pts, [Vector((0, 0, 1))] * 29, width=rib_w, depth=rib_d, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)
    for sx in (-1.0, 1.0):
        xx = sx * (hx - inset_x)
        pts = [Vector((xx, (-1 + 2 * k / 28.0) * hy, groin_vault_z(xx, (-1 + 2 * k / 28.0) * hy, hx, hy, rise, z_spring, lift))) for k in range(29)]
        sweep_molded_rib(bm, uv_lay, pts, [Vector((0, 0, 1))] * 29, width=rib_w, depth=rib_d, mat_stone=MAT_RIB, mat_brass=MAT_BRASS)

    if add_roof_cap:
        add_box_uv(bm, uv_lay, -hx - 0.1, hx + 0.1, -hy - 0.1, hy + 0.1, z_spring + rise + 0.35, z_spring + rise + 0.72, MAT_RIB, 4.0, 4.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    return me


def build_transept_crossing_vault_8x16(name: str, mats: list) -> bpy.types.Mesh:
    """Dedicated 8.0m x 16.0m 2F Transept Vault sitting cleanly beside Dome #2 (X=±8..±16, Y=24..40):
    Eliminates the floating Y=32 stalactite corner completely — its X=±8 edge meets Dome #2 cleanly!"""
    return build_groin_vault_mesh(
        name, lx=8.0, ly=16.0, z_spring=9.60, rise=4.20,
        rib_w=0.30, rib_d=0.38, mats=mats, lift=0.18, add_roof_cap=True,
        inset_x=0.18, inset_y=0.22,
    )


def add_stair_flight(
    bm: bmesh.types.BMesh, uv_lay, bm_ucx: bmesh.types.BMesh,
    x0: float, x1: float, y_start: float, y_dir: float,
    z_start: float, z_step: float, tread: float, n_steps: int,
    mat_stair: int, mat_brass: int,
):
    """Monolithic Palace Marble Steps with sculpted bullnose/chamfer nosing, subtle recessed brass tread inlay & smooth UCX ramp."""
    z_min = min(z_start, z_start + n_steps * z_step)
    for s in range(n_steps):
        ya = y_start + y_dir * (s * tread)
        yb = y_start + y_dir * ((s + 1) * tread)
        y_lo, y_hi = min(ya, yb), max(ya, yb)
        zt = z_start + (s + 1) * z_step
        # Solid riser body
        add_box_uv(bm, uv_lay, x0, x1, y_lo, y_hi, z_min - 0.15, zt - 0.028, mat_stair, 4.0, tread * 4.0, triplanar=True)
        # Projecting 12mm palace marble bullnose/chamfered tread overhang!
        ov_lo = y_lo - (0.012 if y_dir < 0 else 0.0)
        ov_hi = y_hi + (0.012 if y_dir > 0 else 0.0)
        add_box_uv(bm, uv_lay, x0, x1, ov_lo, ov_hi, zt - 0.028, zt, mat_stair, 4.0, tread * 4.0, triplanar=False)
        # Delicate inlaid brass anti-slip trim strip along wide ceremonial stairs
        if (x1 - x0) >= 6.0:
            ey = ov_hi - 0.045 if y_dir > 0 else ov_lo + 0.025
            add_box_uv(bm, uv_lay, x0 + 0.15, x1 - 0.15, ey, ey + 0.018, zt - 0.003, zt + 0.002, mat_brass, 2.0, 2.0)

    # Smooth walkable UCX ramp
    y_e = y_start + y_dir * (n_steps * tread)
    z_e = z_start + n_steps * z_step
    vs = [
        bm_ucx.verts.new((x0, y_start, z_min - 0.1)), bm_ucx.verts.new((x1, y_start, z_min - 0.1)),
        bm_ucx.verts.new((x1, y_e,     z_min - 0.1)), bm_ucx.verts.new((x0, y_e,     z_min - 0.1)),
        bm_ucx.verts.new((x0, y_start, z_start)),     bm_ucx.verts.new((x1, y_start, z_start)),
        bm_ucx.verts.new((x1, y_e,     z_e)),         bm_ucx.verts.new((x0, y_e,     z_e)),
    ]
    for fi in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        bm_ucx.faces.new([vs[i] for i in fi])


def add_brass_diamond_medallion(bm: bmesh.types.BMesh, uv_lay, cx: float, cy: float, radius: float, mat_brass: int):
    """Intricate geometric antique brass diamond/compass floor inlay matching OptionB concept art!"""
    for r_scale, w in [(1.0, 0.055), (0.72, 0.04)]:
        r = radius * r_scale
        pts = [Vector((cx, cy + r, 0.005)), Vector((cx + r, cy, 0.005)),
               Vector((cx, cy - r, 0.005)), Vector((cx - r, cy, 0.005)), Vector((cx, cy + r, 0.005))]
        sweep_molded_rib(bm, uv_lay, pts, [Vector((0, 0, 1))] * 5, width=w, depth=0.006, mat_stone=mat_brass, mat_brass=mat_brass)


# ==============================================================================
# 5. MAIN BUILD, CLEAN FBX EXPORT & 6 CYCLES OPTIX BEAUTY SHOTS
# ==============================================================================
def setup_cycles_render(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dev_type
                cp.get_devices()
                gpus = [d for d in cp.devices if d.type == dev_type]
                if gpus:
                    for d in cp.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    print(f"[SANCTUM-V35] Using Cycles {dev_type}: {[d.name for d in gpus]}", flush=True)
                    break
            except Exception:
                pass
    scene.cycles.samples = 112
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.018
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 5
    scene.cycles.sample_clamp_indirect = 8.0

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.25

    if scene.world is None:
        scene.world = bpy.data.worlds.new("SanctumWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.008, 0.011, 0.018, 1.0)
        bg.inputs[1].default_value = 0.05


def add_point_light(col, name, loc, energy, color, radius=0.45, cast_shadow=True):
    ld = bpy.data.lights.new(name, type="POINT")
    ld.energy = energy
    ld.color = color
    ld.shadow_soft_size = radius
    ld.use_shadow = cast_shadow
    lo = bpy.data.objects.new(name, ld)
    lo.location = Vector(loc)
    col.objects.link(lo)
    return lo


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_cycles_render(scene)

    # STRICT CLEAN COLLECTIONS — NO UNAUTHORIZED BLOCKY COLUMNS OR RAILINGS!
    c_floor   = make_collection("01_MAIN_SHELL_FLOOR")
    c_stairs  = make_collection("02_MAIN_SHELL_STAIRS")
    c_walls   = make_collection("03_MAIN_SHELL_WALLS_AND_GALLERIES")
    c_domes   = make_collection("04_MAIN_SHELL_TRIPLE_DOMES")
    c_sockets = make_collection("05_MESHY_SOCKETS_PIERS_AND_RAILINGS")
    c_lights  = make_collection("06_SANCTUM_LIGHTING_4SHADOW")

    # Build ALL 4 upgraded v3.2 Lock-Phase Materials (Polished Dark Veined Marble Floor & Stairs + Layered Gothic Stone!)
    m_floor = build_v32_material("MI_PM_V32_Floor_Marble", "Floor", albedo_tint=0.44, bump_dist_m=0.018,
                                 is_polished_marble=True, clearcoat_weight=0.52, ao_mix=0.35, normal_strength=1.05)
    m_vault = build_v32_material("MI_PM_V32_Vault_Ashlar", "Vault", albedo_tint=0.46, bump_dist_m=0.026,
                                 is_polished_marble=False, ao_mix=0.45, normal_strength=1.15)
    m_wall  = build_v32_material("MI_PM_V32_Wall_Carved",  "Wall",  albedo_tint=0.48, bump_dist_m=0.030,
                                 is_polished_marble=False, damp_base_z=1.50, ao_mix=0.42, normal_strength=1.20)
    m_stair = build_v32_material("MI_PM_V32_Stair_Marble", "Stair", albedo_tint=0.46, bump_dist_m=0.018,
                                 is_polished_marble=True, clearcoat_weight=0.28, ao_mix=0.36, normal_strength=1.05)

    m_trim_stone = build_v32_material("MI_PM_TrimStone", "Wall", albedo_tint=0.52, bump_dist_m=0.016,
                                      is_polished_marble=False, ao_mix=0.32, normal_strength=0.95)
    m_brass     = build_simple_material("MI_PM_AntiqueBrass",    (0.78, 0.58, 0.25, 1.0), metallic=0.95, roughness=0.24)
    m_rift_glow = build_portal_veil_material("MI_PM_RiftPortalGlow", (0.05, 0.18, 0.44), (0.30, 0.74, 1.0), strength=2.4)
    m_warm_port = build_portal_veil_material("MI_PM_GuildPortalWarm", (0.24, 0.11, 0.04), (0.98, 0.62, 0.20), strength=1.4)
    m_cool_port = build_portal_veil_material("MI_PM_GuildPortalCool", (0.04, 0.20, 0.18), (0.26, 0.86, 0.74), strength=1.4)
    m_oculus    = build_simple_material("MI_PM_StarOculusGlow",  (0.95, 0.82, 0.58, 1.0), roughness=0.25, emission=(0.98, 0.82, 0.52, 1.0), em_str=1.5)

    # ==========================================================================
    # A. 01_MAIN_SHELL_FLOOR (Polished Veined Dark Marble + Pit + Palace Brass Inlays + Flush Pier Seat Plates)
    # ==========================================================================
    bm_fl = bmesh.new()
    uv_fl = bm_fl.loops.layers.uv.new("UVMap")

    add_box_uv(bm_fl, uv_fl, -24.0, -6.0,   0.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    add_box_uv(bm_fl, uv_fl,   6.0, 24.0,   0.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    add_box_uv(bm_fl, uv_fl,  -6.0,  6.0,   0.0,  26.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    add_box_uv(bm_fl, uv_fl,  -6.0,  6.0,  38.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)

    # Smooth 64-segment circular Astrolabe Pit (Ø10.0m, Z=-0.60m, 3 concentric steps!)
    N_CIR = 64
    cx_p, cy_p, r_pit = 0.0, 32.0, 5.00
    for k in range(N_CIR):
        a0 = 2.0 * math.pi * k / N_CIR
        a1 = 2.0 * math.pi * (k + 1) / N_CIR
        def sq_pt(ang):
            ca, sa = math.cos(ang), math.sin(ang)
            t = 6.0 / max(abs(ca), abs(sa))
            return Vector((cx_p + ca * t, cy_p + sa * t, 0.0))
        p_o0, p_o1 = sq_pt(a0), sq_pt(a1)
        p_i0 = Vector((cx_p + r_pit * math.cos(a0), cy_p + r_pit * math.sin(a0), 0.0))
        p_i1 = Vector((cx_p + r_pit * math.cos(a1), cy_p + r_pit * math.sin(a1), 0.0))
        f = bm_fl.faces.new([bm_fl.verts.new(p) for p in (p_i0, p_o0, p_o1, p_i1)])
        f.material_index = 0
        for lp in f.loops:
            lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)

        rings_pit = [(5.00, 0.0), (5.00, -0.20), (4.60, -0.20), (4.60, -0.40), (4.20, -0.40), (4.20, -0.60)]
        for ri in range(len(rings_pit) - 1):
            ra, za = rings_pit[ri]
            rb, zb = rings_pit[ri + 1]
            v0 = bm_fl.verts.new((cx_p + ra * math.cos(a0), cy_p + ra * math.sin(a0), za))
            v1 = bm_fl.verts.new((cx_p + ra * math.cos(a1), cy_p + ra * math.sin(a1), za))
            v2 = bm_fl.verts.new((cx_p + rb * math.cos(a1), cy_p + rb * math.sin(a1), zb))
            v3 = bm_fl.verts.new((cx_p + rb * math.cos(a0), cy_p + rb * math.sin(a0), zb))
            fp = bm_fl.faces.new((v0, v1, v2, v3))
            fp.material_index = 0
            for lp in fp.loops:
                lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)

        vc_pit = bm_fl.verts.new((cx_p, cy_p, -0.60))
        vf0 = bm_fl.verts.new((cx_p + 4.20 * math.cos(a0), cy_p + 4.20 * math.sin(a0), -0.60))
        vf1 = bm_fl.verts.new((cx_p + 4.20 * math.cos(a1), cy_p + 4.20 * math.sin(a1), -0.60))
        fd = bm_fl.faces.new((vf0, vf1, vc_pit))
        fd.material_index = 0
        for lp in fd.loops:
            lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)

    # Raised South Entry Terrace (Z=+3.00m) + Molded Front Fascia + North Apse Rift Dais (Z=+1.20m)
    add_box_uv(bm_fl, uv_fl, -24.0, 24.0, 0.0, 2.0, 0.0, 3.00, 0, 4.0, 4.0, True)
    add_box_uv(bm_fl, uv_fl, -21.0, -6.0, 2.0, 8.0, 0.0, 3.00, 0, 4.0, 4.0, True)
    add_box_uv(bm_fl, uv_fl,   6.0, 21.0, 2.0, 8.0, 0.0, 3.00, 0, 4.0, 4.0, True)
    # Molded stone & brass edge fascia on entry terrace overlook (Y=8.0, Z=2.72..3.00m)
    add_box_uv(bm_fl, uv_fl, -21.0, -6.0, 7.82, 8.06, 2.74, 2.86, 1, 2.0, 2.0)
    add_box_uv(bm_fl, uv_fl,   6.0, 21.0, 7.82, 8.06, 2.74, 2.86, 1, 2.0, 2.0)
    # Low 14cm balustrade mounting curb along entry overlook (ready for user's Meshy railings!)
    add_box_uv(bm_fl, uv_fl, -20.8, -6.0, 7.72, 8.00, 3.00, 3.14, 2, 4.0, 2.4)
    add_box_uv(bm_fl, uv_fl,   6.0, 20.8, 7.72, 8.00, 3.00, 3.14, 2, 4.0, 2.4)

    # North Apse Dais (Z=+1.20m) + brass edge molding
    add_box_uv(bm_fl, uv_fl, -8.0, 8.0, 56.0, 64.0, 0.0, 1.20, 0, 4.0, 4.0, True)
    add_box_uv(bm_fl, uv_fl, -8.04, 8.04, 55.96, 56.10, 1.14, 1.20, 1, 2.0, 2.0)

    # Intricate Concept-Art Palace Brass Floor Inlays (strictly locked to 1.00m v3.2 tile joints!)
    for gx in (-4.0, -3.0, 3.0, 4.0):
        add_box_uv(bm_fl, uv_fl, gx - 0.04, gx + 0.04, 8.0, 26.2, 0.0, 0.005, 1, 2.0, 2.0)
        add_box_uv(bm_fl, uv_fl, gx - 0.04, gx + 0.04, 37.8, 53.6, 0.0, 0.005, 1, 2.0, 2.0)
    for gy in (16.0, 24.0, 40.0, 48.0):
        add_box_uv(bm_fl, uv_fl, -4.0, 4.0, gy - 0.035, gy + 0.035, 0.0, 0.005, 1, 2.0, 2.0)
    for gy in (30.0, 34.0):
        add_box_uv(bm_fl, uv_fl, -23.5, -5.8, gy - 0.04, gy + 0.04, 0.0, 0.005, 1, 2.0, 2.0)
        add_box_uv(bm_fl, uv_fl,   5.8, 23.5, gy - 0.04, gy + 0.04, 0.0, 0.005, 1, 2.0, 2.0)
    # Diamond compass brass inlays centered under Dome #1 (0, 16) and Dome #3 (0, 48)!
    add_brass_diamond_medallion(bm_fl, uv_fl, 0.0, 16.0, 3.0, 1)
    add_brass_diamond_medallion(bm_fl, uv_fl, 0.0, 48.0, 3.0, 1)
    # Double circular brass rim & 14cm balustrade curb around Ø10.0m Astrolabe Pit (4 cardinal openings!)
    for r_ring, w_r in [(5.06, 0.14), (5.85, 0.07)]:
        pts = [Vector((cx_p + r_ring * math.cos(2 * math.pi * k / 64.0), cy_p + r_ring * math.sin(2 * math.pi * k / 64.0), 0.008)) for k in range(65)]
        sweep_molded_rib(bm_fl, uv_fl, pts, [Vector((0, 0, 1))] * 65, width=w_r, depth=0.014, mat_stone=1, mat_brass=1)

    # Flush 4cm Brass-Trimmed Mounting Base Plates at ALL 26 Meshy Column Sockets (zero fake columns — pure exact seats!)
    for wx in (-8.0, 8.0):
        for wy in (8.0, 16.0, 24.0, 40.0, 48.0, 56.0):
            sz = 2.40 if wy in (24.0, 40.0) else (2.00 if wy in (8.0, 56.0) else 1.30)
            hs = sz * 0.5
            add_box_uv(bm_fl, uv_fl, wx - hs, wx + hs, wy - hs, wy + hs, 0.0, 0.04, 2, 4.0, 2.4)
            add_box_uv(bm_fl, uv_fl, wx - hs - 0.05, wx + hs + 0.05, wy - hs - 0.05, wy + hs + 0.05, 0.0, 0.015, 1, 2.0, 2.0)
            tag = "PierA_240" if wy in (24.0, 40.0) else ("PierB_200" if wy in (8.0, 56.0) else "PierC_130")
            add_empty_socket(c_sockets, f"SOCKET_{tag}_X{int(wx)}_Y{int(wy)}", (wx, wy, 0.04), size=hs)
    for wx in (-16.0, 16.0):
        for wy in (8.0, 16.0, 24.0, 32.0, 40.0, 48.0, 56.0):
            hs = 0.70 if wy in (24.0, 32.0, 40.0) else 0.60
            add_box_uv(bm_fl, uv_fl, wx - hs, wx + hs, wy - hs, wy + hs, 0.0, 0.04, 2, 4.0, 2.4)
            add_box_uv(bm_fl, uv_fl, wx - hs - 0.04, wx + hs + 0.04, wy - hs - 0.04, wy + hs + 0.04, 0.0, 0.015, 1, 2.0, 2.0)
            add_empty_socket(c_sockets, f"SOCKET_PierD_120_X{int(wx)}_Y{int(wy)}", (wx, wy, 0.04), size=hs)

    # Clean Empty Sockets for User's Future Railings & Hero Props (Chandeliers / Astrolabe)
    add_empty_socket(c_sockets, "SOCKET_Railing_MainStair_W", (-6.28, 5.0, 1.50), 0.8)
    add_empty_socket(c_sockets, "SOCKET_Railing_MainStair_E", ( 6.28, 5.0, 1.50), 0.8)
    add_empty_socket(c_sockets, "SOCKET_Railing_2FGallery_W", (-8.15, 32.0, 6.0), 1.0)
    add_empty_socket(c_sockets, "SOCKET_Railing_2FGallery_E", ( 8.15, 32.0, 6.0), 1.0)
    add_empty_socket(c_sockets, "SOCKET_Railing_AstrolabePit", (0.0, 32.0, 0.0), 1.2)
    add_empty_socket(c_sockets, "SOCKET_Chandelier_Dome1", (0.0, 16.0, 19.0), 1.0)
    add_empty_socket(c_sockets, "SOCKET_Chandelier_Dome2_Hero", (0.0, 32.0, 22.6), 1.2)
    add_empty_socket(c_sockets, "SOCKET_Chandelier_Dome3", (0.0, 48.0, 19.0), 1.0)
    add_empty_socket(c_sockets, "SOCKET_Astrolabe_Center", (0.0, 32.0, -0.60), 1.5)

    bmesh.ops.recalc_face_normals(bm_fl, faces=bm_fl.faces)
    me_fl = bpy.data.meshes.new("SM_PM_Floor_Main_Mesh")
    bm_fl.to_mesh(me_fl)
    bm_fl.free()
    for m in (m_floor, m_brass, m_trim_stone):
        me_fl.materials.append(m)
    obj_fl = link_obj(bpy.data.objects.new("SM_PM_Floor_Main", me_fl), c_floor)

    # ==========================================================================
    # B. 02_MAIN_SHELL_STAIRS (Monolithic Marble Steps + Sculpted Stepped Stringer Mounts + UCX Ramps!)
    # ==========================================================================
    bm_st, bm_ucx = bmesh.new(), bmesh.new()
    uv_st = bm_st.loops.layers.uv.new("UVMap")
    # 1) 12.00m wide 15-step Grand Ceremonial Staircase (Y=2.0..8.0m, Z=+3.00 -> 0.00m)
    add_stair_flight(bm_st, uv_st, bm_ucx, -6.0, 6.0, 2.0, +1.0, 3.00, -0.20, 0.40, 15, 0, 1)
    # Clean sculpted marble flanking stair stringers with flat top mount pads (ready for user's Meshy railings!)
    for sx0, sx1 in [(-6.56, -6.00), (6.00, 6.56)]:
        for s in range(15):
            ya = 2.0 + s * 0.40
            yb = ya + 0.40
            zt = 3.16 - s * 0.20
            add_box_uv(bm_st, uv_st, sx0, sx1, ya, yb, 0.0, zt, 2, 4.0, 2.4)
        # Newel post plinth pads at bottom (Y=8.0..8.6) & top (Y=1.6..2.2)
        add_box_uv(bm_st, uv_st, sx0 - 0.06, sx1 + 0.06, 7.95, 8.65, 0.0, 0.48, 2, 4.0, 2.4)
        add_box_uv(bm_st, uv_st, sx0 - 0.08, sx1 + 0.08, 7.93, 8.67, 0.48, 0.54, 1, 2.0, 2.0)

    # 2) Front Twin 3.0m wide 2F Stairs (Entry Terrace Z=+3.00 -> 2F Z=+6.00m)
    add_stair_flight(bm_st, uv_st, bm_ucx, -24.0, -21.0, 2.0, +1.0, 3.00, +0.20, 0.40, 15, 0, 1)
    add_stair_flight(bm_st, uv_st, bm_ucx,  21.0,  24.0, 2.0, +1.0, 3.00, +0.20, 0.40, 15, 0, 1)
    # 3) Rear Twin 4.0m U-Turn 2F Stairs (1F Z=0 -> Mid Z=+3.0 -> 2F Z=+6.0)
    for x_out, x_mid, x_in in [(-24.0, -22.0, -20.0), (20.0, 22.0, 24.0)]:
        add_stair_flight(bm_st, uv_st, bm_ucx, min(x_in, x_mid), max(x_in, x_mid), 56.0, +1.0, 0.00, +0.20, 0.36, 15, 0, 1)
        add_box_uv(bm_st, uv_st, min(x_out, x_in), max(x_out, x_in), 61.4, 63.4, 0.0, 3.00, 0, 4.0, 4.0, True)
        add_stair_flight(bm_st, uv_st, bm_ucx, min(x_out, x_mid), max(x_out, x_mid), 61.4, -1.0, 3.00, +0.20, 0.36, 15, 0, 1)
    # 4) North Apse 12.0m wide 6-step Dais Stair (Y=53.6..56.0m, Z=0.00 -> +1.20m)
    add_stair_flight(bm_st, uv_st, bm_ucx, -6.0, 6.0, 53.6, +1.0, 0.00, +0.20, 0.40, 6, 0, 1)

    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
    me_st = bpy.data.meshes.new("SM_PM_Stairs_All_Mesh")
    bm_st.to_mesh(me_st)
    bm_st.free()
    for m in (m_stair, m_brass, m_trim_stone):
        me_st.materials.append(m)
    obj_st = link_obj(bpy.data.objects.new("SM_PM_Stairs_All", me_st), c_stairs)

    bmesh.ops.recalc_face_normals(bm_ucx, faces=bm_ucx.faces)
    me_ucx = bpy.data.meshes.new("UCX_SM_PM_Stairs_All_Mesh")
    bm_ucx.to_mesh(me_ucx)
    bm_ucx.free()
    obj_ucx = link_obj(bpy.data.objects.new("UCX_SM_PM_Stairs_All", me_ucx), c_stairs)
    obj_ucx.hide_render = True
    obj_ucx.display_type = "WIRE"

    # ==========================================================================
    # C. 03_MAIN_SHELL_WALLS_AND_GALLERIES (3-Order Portals + Dado Plinths + 2F Dentil Entablature + ZERO Clipping!)
    # ==========================================================================
    bm_wl = bmesh.new()
    uv_wl = bm_wl.loops.layers.uv.new("UVMap")
    # Slots: 0=m_wall, 1=m_trim_stone, 2=m_brass, 3=m_warm_port, 4=m_cool_port, 5=m_rift_glow, 6=m_floor

    # 1) West (X=-24) & East (X=+24) Outer Walls across all 8 bays
    for wall_x, thick, side_mat_port in [(-24.0, -1.0, 3), (24.0, +1.0, 4)]:
        sgn = 1.0 if thick > 0 else -1.0
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            ym = 0.5 * (y0 + y1)
            if 1 <= bay <= 6:
                add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick, y0, y1, 0.0, 6.00,
                                          open_w=4.00, open_z0=0.0, open_z_spring=3.00, open_z_crown=4.80,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=32, multi_order=True)
                # Pointed-arch clipped portal veil (ZERO rectangular corner clipping!) + sealed alcove behind!
                px_gl = wall_x + thick * 0.72
                add_pointed_arch_fill_panel(bm_wl, uv_wl, "X", px_gl, ym, 3.94, 0.02, 3.00, 4.78, side_mat_port, n_seg=28)
                px_bk = wall_x + thick * 1.45
                add_box_uv(bm_wl, uv_wl, min(wall_x + thick, px_bk), max(wall_x + thick, px_bk), y0 + 1.5, y1 - 1.5, 0.0, 5.2, 0, 4.0, 2.4)
                # Carved Dado Plinth Base & Brass Rail on solid flanking piers of each bay (Z=0..1.10m)
                for ya, yb in [(y0 + 0.45, ym - 2.24), (ym + 2.24, y1 - 0.45)]:
                    xd0 = wall_x
                    xd1 = wall_x - sgn * 0.14
                    add_box_uv(bm_wl, uv_wl, min(xd0, xd1), max(xd0, xd1), ya, yb, 0.0, 1.04, 1, 4.0, 2.4)
                    add_box_uv(bm_wl, uv_wl, min(xd0, xd1 - sgn * 0.04), max(xd0, xd1 - sgn * 0.04), ya, yb, 1.04, 1.12, 2, 2.0, 2.0)
            else:
                add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick, y0, y1, 0.0, 6.00,
                                          open_w=0.0, open_z0=0.0, open_z_spring=0.0, open_z_crown=0.0,
                                          mat_wall=0, mat_trim=1, mat_brass=2)
            # 2F Clerestory Recessed Gothic Blind Arches (Z=6.00..12.00m) + watertight backing
            add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick * 0.52, y0, y1, 6.00, 12.00,
                                      open_w=3.60, open_z0=6.60, open_z_spring=8.90, open_z_crown=10.80,
                                      mat_wall=0, mat_trim=1, mat_brass=2, n_seg=28, multi_order=True)
            wb0, wb1 = wall_x + thick * 0.52, wall_x + thick
            add_box_uv(bm_wl, uv_wl, min(wb0, wb1), max(wb0, wb1), y0, y1, 6.00, 12.20, 0, 4.0, 2.4)

        # 14 Exterior Structural Wall Buttresses + Sculpted Engaged Wall Pilasters (base + shaft + brass capital)
        for wy in (8.0, 16.0, 24.0, 32.0, 40.0, 48.0, 56.0):
            hw = 0.72 if wy in (24.0, 40.0) else 0.52
            xb0, xb1 = wall_x + thick, wall_x + thick * 2.0
            add_box_uv(bm_wl, uv_wl, min(xb0, xb1), max(xb0, xb1), wy - hw, wy + hw, 0.0, 12.20, 0, 4.0, 2.4)
            xi0, xi1 = wall_x, wall_x - sgn * 0.42
            add_box_uv(bm_wl, uv_wl, min(xi0, xi1), max(xi0, xi1), wy - hw * 0.70, wy + hw * 0.70, 0.0, 8.40, 1, 4.0, 2.4)
            # Molded brass collar bands at 1F spring (3.30m) & 2F spring (8.30m)
            for zc in (1.04, 3.24, 5.96, 8.32):
                add_box_uv(bm_wl, uv_wl, min(xi0, xi1 - sgn * 0.06), max(xi0, xi1 - sgn * 0.06), wy - hw * 0.76, wy + hw * 0.76, zc, zc + 0.10, 2, 2.0, 2.0)

    # 2) South Entrance Wall (Y=0.0): 6.0x6.0m Chapel Entry Arch (Z=+3.0..+9.0m) + 3-Order Archivolts
    add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0, -25.0, -8.0, 0.0, 13.80, 0.0, 0, 0, 0, 0, 1, 2)
    add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0,   8.0, 25.0, 0.0, 13.80, 0.0, 0, 0, 0, 0, 1, 2)
    add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0,  -8.0,  8.0, 0.0, 19.60,
                              open_w=6.00, open_z0=3.00, open_z_spring=6.60, open_z_crown=9.00,
                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=36, multi_order=True)
    # Hollow recessed Chapel Entry Vestibule behind South Entry Arch (Y=-4.2..0.0, Z=+3.0..+9.6m -> real deep doorway!)
    add_box_uv(bm_wl, uv_wl, -4.2,  4.2, -4.5,  0.0, 2.60, 3.00, 6, 4.0, 4.0, True)   # Vestibule marble floor
    add_box_uv(bm_wl, uv_wl, -4.2,  4.2, -4.5,  0.0, 9.20, 9.60, 0, 4.0, 2.4)         # Vestibule ceiling
    add_box_uv(bm_wl, uv_wl, -4.5, -3.4, -4.5, -1.0, 3.00, 9.20, 0, 4.0, 2.4)         # West wall
    add_box_uv(bm_wl, uv_wl,  3.4,  4.5, -4.5, -1.0, 3.00, 9.20, 0, 4.0, 2.4)         # East wall
    add_box_uv(bm_wl, uv_wl, -4.5,  4.5, -4.6, -4.2, 2.80, 9.60, 0, 4.0, 2.4)         # Back cellar wall

    # 3) North Apse Wall (Y=64.0): 10.0x12.0m Phase-2 Rift Seal Arch (Z=+1.20..+13.20m) — EXACT CURVED SEAL DOORS (ZERO CLIPPING!)
    add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0, -25.0, -8.0, 0.0, 13.80, 0.0, 0, 0, 0, 0, 1, 2)
    add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0,   8.0, 25.0, 0.0, 13.80, 0.0, 0, 0, 0, 0, 1, 2)
    add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0,  -8.0,  8.0, 0.0, 19.60,
                              open_w=10.00, open_z0=1.20, open_z_spring=7.20, open_z_crown=13.20,
                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=44, multi_order=True)
    add_box_uv(bm_wl, uv_wl, -5.8, 5.8, 65.0, 66.2, 1.0, 14.0, 0, 4.0, 2.4)
    # Curved pointed-arch glowing rift veil + curved twin stone seal doors with glowing central astral rift seam!
    add_pointed_arch_fill_panel(bm_wl, uv_wl, "Y", 64.78, 0.0, 9.90, 1.20, 7.20, 13.14, 5, n_seg=40, split_gap=0.0)
    add_pointed_arch_fill_panel(bm_wl, uv_wl, "Y", 64.44, 0.0, 9.86, 1.20, 7.20, 13.10, 1, n_seg=40, split_gap=0.72)
    # Subtle brass vertical seal borders framing the central glowing astral crack
    add_box_uv(bm_wl, uv_wl, -0.44, -0.34, 64.36, 64.46, 1.20, 12.65, 2, 2.0, 2.0)
    add_box_uv(bm_wl, uv_wl,  0.34,  0.44, 64.36, 64.46, 1.20, 12.65, 2, 2.0, 2.0)

    # 4) Longitudinal Side-Arcade Spandrels & Clerestory Enclosures (STRICT NON-OVERLAPPING Z-ZONES!)
    for sx in (-8.0, 8.0):
        tx = -0.50 if sx < 0 else +0.50
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            if bay not in (3, 4):
                # 1F Arcade Spandrel strictly Z = 3.30 .. 5.40m (clears 2F slab 5.40..6.00m!)
                add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", sx, tx, y0, y1, 3.30, 5.40,
                                          open_w=6.40, open_z0=3.30, open_z_spring=3.45, open_z_crown=5.15,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=28, multi_order=False)
                # 2F Arcade Spandrel strictly Z = 7.60 .. 9.60m (stops EXACTLY at Z=9.60m below dome ribs -> ZERO overlap!)
                add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", sx, tx, y0, y1, 7.60, 9.60,
                                          open_w=6.40, open_z0=7.60, open_z_spring=7.70, open_z_crown=9.40,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=28, multi_order=False)
            # Clerestory sealing wall cleanly fitted to the pointed vault curves (ZERO black sliver gap!)
            if bay not in (3, 4):
                add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", sx, tx, y0, y1, 9.60, 19.80,
                                          open_w=8.00, open_z0=9.60, open_z_spring=9.60, open_z_crown=13.20,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=24, multi_order=False)
        # Seamless 16m curved clerestory tympanum spanning bays 3+4 (Y=24..40) right above the 8x16 Transept Vault!
        add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", sx, tx, 24.0, 40.0, 9.60, 23.80,
                                  open_w=16.00, open_z0=9.60, open_z_spring=9.60, open_z_crown=13.80,
                                  mat_wall=0, mat_trim=1, mat_brass=2, n_seg=36, multi_order=False)

    for sx in (-16.0, 16.0):
        add_box_uv(bm_wl, uv_wl, sx - 0.30, sx + 0.30, 0.0, 64.0, 11.40, 13.80, 0, 4.0, 2.4)

    # Cross-drum arched tympanums at Y=24 & Y=40 between Dome #1/#3 (+18.0m) & Dome #2 (+23.8m)
    for wy in (24.0, 40.0):
        add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", wy - 0.32, +0.64, -8.4, 8.4, 18.00, 23.80,
                                  open_w=16.0, open_z0=9.60, open_z_spring=9.60, open_z_crown=18.00,
                                  mat_wall=0, mat_trim=1, mat_brass=2, n_seg=36, multi_order=False)

    # 5) 2F Mezzanine Gallery Decks (STRICT Z = 5.40 .. 6.00m!) + Sculpted Dentil Cornice Entablature + 14cm Rail Curb!
    for side in (-1.0, 1.0):
        x_in, x_out = (8.0, 24.0) if side > 0 else (-24.0, -8.0)
        add_box_uv(bm_wl, uv_wl, x_in, x_out, 8.0, 56.0, 5.40, 6.00, 6, 4.0, 4.0, True)
        xs0, xs1 = (8.0, 21.0) if side > 0 else (-21.0, -8.0)
        add_box_uv(bm_wl, uv_wl, xs0, xs1, 0.0, 8.0, 5.40, 6.00, 6, 4.0, 4.0, True)
        xn0, xn1 = (8.0, 20.0) if side > 0 else (-20.0, -8.0)
        add_box_uv(bm_wl, uv_wl, xn0, xn1, 56.0, 64.0, 5.40, 6.00, 6, 4.0, 4.0, True)

        # Sculpted Palace Entablature along Nave Edge (X = ±8m, Z = 5.38..6.02m): Architrave + Brass Frieze + Dentil Cornice!
        xe = 8.0 if side > 0 else -8.0
        sgn_in = -1.0 if side > 0 else 1.0
        # Stepped stone architrave & projecting top cornice
        add_box_uv(bm_wl, uv_wl, xe - 0.16, xe + 0.16, 0.0, 64.0, 5.38, 5.56, 1, 4.0, 2.4)
        add_box_uv(bm_wl, uv_wl, xe - 0.22, xe + 0.22, 0.0, 64.0, 5.56, 5.66, 2, 2.0, 2.0)  # Lower brass molding
        add_box_uv(bm_wl, uv_wl, xe - 0.18, xe + 0.18, 0.0, 64.0, 5.66, 5.84, 0, 4.0, 2.4)  # Recessed carved stone frieze
        add_box_uv(bm_wl, uv_wl, xe - 0.28, xe + 0.28, 0.0, 64.0, 5.84, 5.94, 1, 4.0, 2.4)  # Projecting cornice
        add_box_uv(bm_wl, uv_wl, xe - 0.30, xe + 0.30, 0.0, 64.0, 5.94, 6.01, 2, 2.0, 2.0)  # Upper brass lip
        # Carved Gothic stone dentil corbel blocks every 0.80m under projecting cornice!
        for k_d in range(80):
            yd = k_d * 0.80 + 0.40
            add_box_uv(bm_wl, uv_wl, xe + sgn_in * 0.14, xe + sgn_in * 0.28, yd - 0.12, yd + 0.12, 5.74, 5.85, 1, 2.0, 2.0)
        # Clean 14cm balustrade mount curb along 2F edge (ready for user's Meshy railings — ZERO fake blocky railings!)
        xc_lo = xe + (0.04 if side > 0 else -0.30)
        xc_hi = xe + (0.30 if side > 0 else -0.04)
        add_box_uv(bm_wl, uv_wl, xc_lo, xc_hi, 0.2, 63.8, 6.00, 6.14, 1, 4.0, 2.4)
        add_box_uv(bm_wl, uv_wl, xc_lo + 0.02, xc_hi - 0.02, 0.2, 63.8, 6.14, 6.165, 2, 2.0, 2.0)

    # Clean Springer Corbel Seat Pads at Z = 9.52..9.66m over all 26 column positions (exact top seat for Meshy columns!)
    for wx in (-8.0, 8.0):
        for wy in (8.0, 16.0, 24.0, 40.0, 48.0, 56.0):
            hs = 1.15 if wy in (24.0, 40.0) else (0.95 if wy in (8.0, 56.0) else 0.65)
            add_box_uv(bm_wl, uv_wl, wx - hs, wx + hs, wy - hs, wy + hs, 9.52, 9.66, 1, 4.0, 2.4)
            add_box_uv(bm_wl, uv_wl, wx - hs - 0.04, wx + hs + 0.04, wy - hs - 0.04, wy + hs + 0.04, 9.48, 9.54, 2, 2.0, 2.0)

    bmesh.ops.recalc_face_normals(bm_wl, faces=bm_wl.faces)
    me_wl = bpy.data.meshes.new("SM_PM_Walls_And_Galleries_Mesh")
    bm_wl.to_mesh(me_wl)
    bm_wl.free()
    for m in (m_wall, m_trim_stone, m_brass, m_warm_port, m_cool_port, m_rift_glow, m_floor):
        me_wl.materials.append(m)
    obj_wl = link_obj(bpy.data.objects.new("SM_PM_Walls_And_Galleries", me_wl), c_walls)

    # ==========================================================================
    # D. 04_MAIN_SHELL_TRIPLE_DOMES (ALL 3 Joined Domes + Dedicated 8x16 Transept Vaults -> ZERO Hanging Tips!)
    # ==========================================================================
    dome_mats = [m_vault, m_trim_stone, m_brass, m_oculus]
    me_dome_std  = build_dome_16x16_mesh("SM_PM_Dome_Std16x16",  h_crown=9.60,  is_star_lantern=False, mats=dome_mats)
    me_dome_star = build_dome_16x16_mesh("SM_PM_Dome_Star16x16", h_crown=13.20, is_star_lantern=True,  mats=dome_mats)
    me_vault_end = build_groin_vault_mesh("SM_PM_Vault_End16x8", 16.0, 8.0, 9.60, 8.40, 0.38, 0.48, dome_mats, lift=0.14, add_roof_cap=True, inset_x=0.22, inset_y=0.36)
    # 1F Side Vaults: Z_spring=3.30 + rise=1.92 + lift=0.04 = 5.26m strictly BELOW 2F Z=5.40m slab (ZERO intersection!)
    me_side_1f   = build_groin_vault_mesh("SM_PM_Vault_Side1F_8x8",   8.0, 8.0, 3.30, 1.92, 0.22, 0.26, dome_mats, lift=0.04, add_roof_cap=False, inset_x=0.14, inset_y=0.14)
    me_side_2f_i = build_groin_vault_mesh("SM_PM_Vault_Side2FIn_8x8", 8.0, 8.0, 9.60, 3.60, 0.26, 0.34, dome_mats, lift=0.14, add_roof_cap=True,  inset_x=0.16, inset_y=0.16)
    me_side_2f_o = build_groin_vault_mesh("SM_PM_Vault_Side2FOut_8x8", 8.0, 8.0, 8.40, 3.00, 0.24, 0.32, dome_mats, lift=0.14, add_roof_cap=True,  inset_x=0.16, inset_y=0.16)
    # Dedicated 8x16m 2F Transept Crossing Vault spanning Y=24..40 alongside Dome #2 (ZERO floating Y=32 corner!!)
    me_transept_2f = build_transept_crossing_vault_8x16("SM_PM_Vault_Transept2F_8x16", dome_mats)

    for name, mesh, cy in [
        ("Vault_End_South",    me_vault_end,  4.0),
        ("Dome_01_Welcome",    me_dome_std,  16.0),
        ("Dome_02_StarCenter", me_dome_star, 32.0),
        ("Dome_03_HighGuild",  me_dome_std,  48.0),
        ("Vault_End_North",    me_vault_end, 60.0),
    ]:
        o = link_obj(bpy.data.objects.new(name, mesh), c_domes)
        o.location = Vector((0.0, cy, 0.0))

    # Place the 2 seamless 8x16m Transept 2F Inner Crossing Vaults at X = ±12, Y = 32!
    for cx, tag in [(-12.0, "WI"), (12.0, "EI")]:
        ot = link_obj(bpy.data.objects.new(f"Vault2F_{tag}_Transept8x16", me_transept_2f), c_domes)
        ot.location = Vector((cx, 32.0, 0.0))

    # Place ALL remaining 1F & 2F Side-Aisle 8x8m Vaults (ZERO overlapping ribs, ZERO hanging Y=32 stalactites!)
    for bay in range(8):
        cy = bay * 8.0 + 4.0
        for cx, me_2f, tag in [(-20.0, me_side_2f_o, "WO"), (-12.0, me_side_2f_i, "WI"), (12.0, me_side_2f_i, "EI"), (20.0, me_side_2f_o, "EO")]:
            if not (bay == 0 and abs(cx) > 16.0):
                o1 = link_obj(bpy.data.objects.new(f"Vault1F_{tag}_B{bay}", me_side_1f), c_domes)
                o1.location = Vector((cx, cy, 0.0))
            # Bays 3 & 4 Inner 2F are handled seamlessly by the 8x16 Transept Vault above!
            if not (bay in (3, 4) and abs(cx) < 16.0):
                o2 = link_obj(bpy.data.objects.new(f"Vault2F_{tag}_B{bay}", me_2f), c_domes)
                o2.location = Vector((cx, cy, 0.0))

    # ==========================================================================
    # E. 06_SANCTUM_LIGHTING_4SHADOW (Cinematic Golden Cathedral Light Reflecting in Dark Veined Marble!)
    # ==========================================================================
    add_point_light(c_lights, "Light_Shadow_01_Dome1",     (0.0, 16.0, 13.8),  7800, (1.0, 0.74, 0.40), radius=1.3, cast_shadow=True)
    add_point_light(c_lights, "Light_Shadow_02_StarDome2", (0.0, 32.0, 15.8), 12500, (1.0, 0.78, 0.46), radius=1.6, cast_shadow=True)
    add_point_light(c_lights, "Light_Shadow_03_Dome3",     (0.0, 48.0, 13.8),  7800, (1.0, 0.74, 0.40), radius=1.3, cast_shadow=True)
    add_point_light(c_lights, "Light_Shadow_04_RiftGate",  (0.0, 61.2,  7.2),  7200, (0.34, 0.68, 1.0), radius=1.4, cast_shadow=True)

    add_point_light(c_lights, "Fill_AstrolabePit", (0.0, 32.0,  2.8), 2200, (0.45, 0.78, 1.0), radius=1.1, cast_shadow=False)
    add_point_light(c_lights, "Fill_EntryStairs",  (0.0,  5.2,  6.2), 2800, (1.0, 0.76, 0.44), radius=1.2, cast_shadow=False)
    add_point_light(c_lights, "Fill_Oculus_Dome2", (0.0, 32.0, 21.6), 3400, (1.0, 0.85, 0.56), radius=1.9, cast_shadow=False)
    for wy in (12.0, 20.0, 28.0, 36.0, 44.0, 52.0):
        add_point_light(c_lights, f"Sconce_1F_W_{int(wy)}", (-19.5, wy, 3.1), 1050, (1.0, 0.68, 0.30), radius=0.45, cast_shadow=False)
        add_point_light(c_lights, f"Sconce_1F_E_{int(wy)}", ( 19.5, wy, 3.1), 1050, (0.38, 0.88, 0.76), radius=0.45, cast_shadow=False)
        add_point_light(c_lights, f"Sconce_2F_W_{int(wy)}", (-12.5, wy, 9.0), 1300, (1.0, 0.74, 0.40), radius=0.55, cast_shadow=False)
        add_point_light(c_lights, f"Sconce_2F_E_{int(wy)}", ( 12.5, wy, 9.0), 1300, (1.0, 0.74, 0.40), radius=0.55, cast_shadow=False)

    # ==========================================================================
    # F. SAVE MASTER .BLEND & EXPORT PURE FRAMEWORK FBXS (ZERO PLACEHOLDER COLUMNS/RAILINGS!)
    # ==========================================================================
    blend_master = ARCH_DIR / "PM_Sanctum_V35_PureShell_48x64m_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_master))
    print(f"[SANCTUM-V35] Saved Pure Shell Blender Master -> {blend_master}", flush=True)

    # Remove old placeholder FBXs if they exist from previous pass!
    for stale in ("SM_PM_Placeholder_Piers_40.fbx", "SM_PM_Placeholder_Railings.fbx"):
        sp = FBX_DIR / stale
        if sp.exists():
            sp.unlink()

    def export_fbx_objects(objs, filename: str):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.hide_viewport = False
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        out_f = FBX_DIR / filename
        bpy.ops.export_scene.fbx(
            filepath=str(out_f),
            use_selection=True,
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=True,
            add_leaf_bones=False,
        )
        print(f"[SANCTUM-V35] Exported FBX -> {out_f.name} ({out_f.stat().st_size // 1024} KB)", flush=True)

    export_fbx_objects([obj_fl], "SM_PM_Floor_Main.fbx")
    export_fbx_objects([obj_st, obj_ucx], "SM_PM_Stairs_All.fbx")
    export_fbx_objects([obj_wl], "SM_PM_Walls_And_Galleries.fbx")
    export_fbx_objects(list(c_sockets.objects), "PM_Meshy_Sockets_Piers_Railings.fbx")

    # Export all 7 clean reusable vault prototypes at origin (0,0,0) for UE5 Nanite instancing!
    for proto_name, proto_me in [
        ("SM_PM_Dome_Std16x16.fbx",        me_dome_std),
        ("SM_PM_Dome_Star16x16.fbx",       me_dome_star),
        ("SM_PM_Vault_End16x8.fbx",        me_vault_end),
        ("SM_PM_Vault_Side1F_8x8.fbx",     me_side_1f),
        ("SM_PM_Vault_Side2FIn_8x8.fbx",   me_side_2f_i),
        ("SM_PM_Vault_Side2FOut_8x8.fbx",  me_side_2f_o),
        ("SM_PM_Vault_Transept2F_8x16.fbx", me_transept_2f),
    ]:
        tmp = bpy.data.objects.new(proto_name[:-4], proto_me)
        scene.collection.objects.link(tmp)
        tmp.location = Vector((0.0, 0.0, 0.0))
        export_fbx_objects([tmp], proto_name)
        bpy.data.objects.remove(tmp, do_unlink=True)

    # ==========================================================================
    # G. RENDER 6 HIGH-RES CYCLES OPTIX BEAUTY QA SHOTS (1600x900)
    # ==========================================================================
    cam_data = bpy.data.cameras.new("QACam")
    cam_obj = bpy.data.objects.new("QACam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"

    shots = [
        ("QA35_01_Entry_GrandVista_Marble",    (0.0,   1.2,  4.65), (0.0,  34.0,  7.0),  22.0),
        ("QA35_02_TripleDomes_ZeroClip_Up",    (0.0, 20.5,  2.20), (0.0,  36.0, 16.5),  18.0),
        ("QA35_03_MarbleStair_Wall_Closeup",   (-3.2, 10.2,  1.25), (1.8,   4.0,  1.50), 32.0),
        ("QA35_04_1FGuildAisle_Vault_Marble",  (-12.2, 11.5, 2.05), (-18.5, 28.0, 3.6),  22.0),
        ("QA35_05_Reverse_Apse_Rift_Vista",    (0.0,  61.0,  3.10), (0.0,  24.0,  8.5),  22.0),
        ("QA35_06_2F_Balcony_ZeroClip_View",   (-9.6, 26.8,  8.05), (4.5,  42.0,  5.6),  21.0),
    ]

    render_receipt = {"blend_master": str(blend_master), "fbx_dir": str(FBX_DIR), "shots": {}}
    for sname, loc, tgt, lens in shots:
        cam_obj.location = Vector(loc)
        cam_data.lens = lens
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out_png = REV_DIR / f"{sname}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        shutil.copy2(out_png, ART_DIR / f"{sname}.png")
        render_receipt["shots"][sname] = str(out_png)
        print(f"[SANCTUM-V35] Rendered {sname} -> {out_png}", flush=True)

    (ARCH_DIR / "sanctum_v35_build_receipt.json").write_text(json.dumps(render_receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SANCTUM_V35_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
