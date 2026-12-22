"""Blender 5.1 Complete Redridge Steam Mechanical Workshop Master Builder (V3 — Hero Craftsmanship, Walkable Boiler House & Zero-Clipping Verified Edition).

Resolves ALL 8 close-up inspection items & upgrades every single architectural/prop surface to Meshy 4K Hero fidelity:
  1. Physically cradled wrought-iron & oak firewood rack with valley-nested varied oak-bark logs & pale annual growth-ring cut ends
     (relocated out of the boiler alley to open left yard).
  2. SM_SW_ScrapIronBin_Yard moved completely clear of barn door swing arcs (+2.8m clearance); automated door-arc collision audit!
  3. All wooden barrels upgraded to bulging curved-stave bilge barrels with 4 riveted hoops and moved 90cm clear of porch stairs.
  4. CRITICAL FIX: Sets `obj.rotation_mode = 'XYZ'` before applying `rotation_euler` on glTF-imported Meshy/Direct3D assets,
     eliminating the quaternion-override bug that caused SM_SW_SteamDropHammer to clip into the -X brick wall!
  5. Hero Gunsmith & Component Assembly Workbench: fine oiled walnut butcher-block, multi-part swivel bench vise, open steel
     component box with 3D gears/springs/receiver, 12-drawer machinist chest, spun-brass swan-neck oilers, hanging 3D tools, and
     2 real 2K Victorian technical engineering blueprints pinned with 3D brass pushpins.
  6. Ceiling-anchored industrial spun-enamel pendant lamps bolted via cast-iron junction boxes directly to actual timber truss tie beams
     with continuous surface-mounted iron electrical conduit pipes & brass rotary wall switch (ZERO floating rods/wires!).
  7. Hero Forging Hearth: axis-aligned thin-walled riveted weathered sheet-iron pyramidal hood (48 3D rivets, weathered heat-blued 2K
     PBR forge-iron texture, ceiling clevis anchors, bolted wall-thimble flue into exterior 11.5m brick chimney), 135 sculpted coal
     chunks over incandescent firepot, hand-cranked cast-iron forge blower, coal shovel, tongs & detailed billet stand.
  8. Walkable Boiler House (+X doorway opened at user's red circle with hinged door & 3-step granite/timber alley stairs, paved alley,
     bolted flush overhead steam pipe wall-thimbles, and full furnished Boiler House interior: vertical riveted steam accumulator drum,
     dual brass pressure gauges, valve manifold, Engineer's desk + caged brass lantern + schematic, spare flanged pipe rack & 2 lamps!).
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from workshop_hero_props import (
    add_copper_gauge_siphon,
    add_forged_broadsword_blank_on_anvil,
    add_framed_crate,
    add_hero_barrel,
    add_hero_firewood_rack,
    add_hero_stool,
    add_pipe_elbow_90,
    add_pipe_saddle_flange,
    add_valve_body_and_wheel,
    build_detailed_cargo_cart,
    build_detailed_loading_porch_ramp,
    build_detailed_workshop_gable,
    build_hero_engineer_drafting_desk_mainhall,
    build_hero_forge_hearth,
    build_hero_gunsmith_bench,
    build_hero_lighting_and_conduits,
    build_hero_maintenance_room,
)

SRC_BASE   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
PBR_DIR    = SRC_BASE / "PBR"
MASTER_DIR = SRC_BASE / "Master"
EXP_DIR    = SRC_BASE / "Export"
TEX_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")
REV_DIR    = Path(r"F:/FPSGAMEData/ArtReviews/SteamWorkshop")

for d in (MASTER_DIR, EXP_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(r: float, g: float, b: float, a: float = 1.0) -> tuple[float, float, float, float]:
    def c(v: float) -> float:
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (c(r), c(g), c(b), a)


def get_collection(name: str) -> bpy.types.Collection:
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


# ---------------------------------------------------------------------------
# v3.2 Lock-Phase Relief & v3.1 Hard-Surface PBR Material Library (V3 Complete)
# ---------------------------------------------------------------------------
def _load_tex(nt, path: Path, cs: str):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = cs
    nd = nt.nodes.new("ShaderNodeTexImage")
    nd.image = im
    return nd


def _dx_normal_to_bsdf(nt, img_n_node, strength: float):
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(img_n_node.outputs["Color"], sep.inputs["Color"])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = strength
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    return nmap


def make_v32_lockphase_floor_mat() -> bpy.types.Material:
    mat = bpy.data.materials.new("M_SW_V32_WorkshopFloor")
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    geom   = nt.nodes.new("ShaderNodeNewGeometry")
    mp_sheet = nt.nodes.new("ShaderNodeMapping"); mp_sheet.inputs["Scale"].default_value = (1.0 / 2.40, 1.0 / 2.40, 1.0)
    nt.links.new(tex_co.outputs["UV"], mp_sheet.inputs["Vector"])

    v_div = nt.nodes.new("ShaderNodeVectorMath"); v_div.operation = "SCALE"; v_div.inputs["Scale"].default_value = 1.0 / 0.60
    nt.links.new(tex_co.outputs["UV"], v_div.inputs[0])
    v_flr = nt.nodes.new("ShaderNodeVectorMath"); v_flr.operation = "FLOOR"
    nt.links.new(v_div.outputs["Vector"], v_flr.inputs[0])
    wn1 = nt.nodes.new("ShaderNodeTexWhiteNoise"); wn1.noise_dimensions = "2D"
    nt.links.new(v_flr.outputs["Vector"], wn1.inputs["Vector"])
    sep_h = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(wn1.outputs["Color"], sep_h.inputs["Color"])

    var_sel = nt.nodes.new("ShaderNodeMapRange"); var_sel.inputs["From Min"].default_value = 0.56; var_sel.inputs["From Max"].default_value = 0.60
    nt.links.new(sep_h.outputs["Red"], var_sel.inputs["Value"])

    v0_bc  = _load_tex(nt, TEX_DIR / "T_SW_V32_FloorV0_BC.png", "sRGB")
    v0_orm = _load_tex(nt, TEX_DIR / "T_SW_V32_FloorV0_ORM.png", "Non-Color")
    v0_n   = _load_tex(nt, TEX_DIR / "T_SW_V32_FloorV0_N.png", "Non-Color")
    v1_bc  = _load_tex(nt, TEX_DIR / "T_SW_V32_FloorV1_BC.png", "sRGB")
    v1_orm = _load_tex(nt, TEX_DIR / "T_SW_V32_FloorV1_ORM.png", "Non-Color")
    v1_n   = _load_tex(nt, TEX_DIR / "T_SW_V32_FloorV1_N.png", "Non-Color")
    for nd in (v0_bc, v0_orm, v0_n, v1_bc, v1_orm, v1_n):
        nt.links.new(mp_sheet.outputs["Vector"], nd.inputs["Vector"])

    bc_mix = nt.nodes.new("ShaderNodeMix"); bc_mix.data_type = "RGBA"
    nt.links.new(var_sel.outputs["Result"], bc_mix.inputs["Factor"])
    nt.links.new(v0_bc.outputs["Color"], bc_mix.inputs["A"]); nt.links.new(v1_bc.outputs["Color"], bc_mix.inputs["B"])

    orm_mix = nt.nodes.new("ShaderNodeMix"); orm_mix.data_type = "RGBA"
    nt.links.new(var_sel.outputs["Result"], orm_mix.inputs["Factor"])
    nt.links.new(v0_orm.outputs["Color"], orm_mix.inputs["A"]); nt.links.new(v1_orm.outputs["Color"], orm_mix.inputs["B"])
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(orm_mix.outputs["Result"], sep_orm.inputs["Color"])

    n_mix = nt.nodes.new("ShaderNodeMix"); n_mix.data_type = "RGBA"
    nt.links.new(var_sel.outputs["Result"], n_mix.inputs["Factor"])
    nt.links.new(v0_n.outputs["Color"], n_mix.inputs["A"]); nt.links.new(v1_n.outputs["Color"], n_mix.inputs["B"])

    tile_tone = nt.nodes.new("ShaderNodeMapRange"); tile_tone.inputs["To Min"].default_value = 0.80; tile_tone.inputs["To Max"].default_value = 1.15
    nt.links.new(sep_h.outputs["Green"], tile_tone.inputs["Value"])
    n_det = nt.nodes.new("ShaderNodeTexNoise"); n_det.inputs["Scale"].default_value = 2.63; n_det.inputs["Detail"].default_value = 12.0; n_det.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_det.inputs["Vector"])
    det_r = nt.nodes.new("ShaderNodeMapRange"); det_r.inputs["To Min"].default_value = 0.86; det_r.inputs["To Max"].default_value = 1.12
    nt.links.new(n_det.outputs["Fac"], det_r.inputs["Value"])

    n_pud = nt.nodes.new("ShaderNodeTexNoise"); n_pud.inputs["Scale"].default_value = 0.55; n_pud.inputs["Detail"].default_value = 6.0; n_pud.inputs["Roughness"].default_value = 0.55
    nt.links.new(geom.outputs["Position"], n_pud.inputs["Vector"])
    pud_m = nt.nodes.new("ShaderNodeValToRGB")
    pud_m.color_ramp.elements[0].position = 0.56; pud_m.color_ramp.elements[0].color = (0, 0, 0, 1)
    pud_m.color_ramp.elements[1].position = 0.76; pud_m.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(n_pud.outputs["Fac"], pud_m.inputs["Fac"])

    c1 = nt.nodes.new("ShaderNodeMix"); c1.data_type = "RGBA"; c1.blend_type = "MULTIPLY"; c1.inputs["Factor"].default_value = 1.0
    nt.links.new(bc_mix.outputs["Result"], c1.inputs["A"]); nt.links.new(tile_tone.outputs["Result"], c1.inputs["B"])
    c2 = nt.nodes.new("ShaderNodeMix"); c2.data_type = "RGBA"; c2.blend_type = "MULTIPLY"; c2.inputs["Factor"].default_value = 1.0
    nt.links.new(c1.outputs["Result"], c2.inputs["A"]); nt.links.new(det_r.outputs["Result"], c2.inputs["B"])
    c_wet = nt.nodes.new("ShaderNodeMix"); c_wet.data_type = "RGBA"; c_wet.blend_type = "MULTIPLY"
    nt.links.new(pud_m.outputs["Color"], c_wet.inputs["Factor"])
    nt.links.new(c2.outputs["Result"], c_wet.inputs["A"]); c_wet.inputs["B"].default_value = (0.56, 0.55, 0.54, 1.0)
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.blend_type = "MULTIPLY"; c_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(c_wet.outputs["Result"], c_ao.inputs["A"]); nt.links.new(sep_orm.outputs["Red"], c_ao.inputs["B"])
    c_tint = nt.nodes.new("ShaderNodeMix"); c_tint.data_type = "RGBA"; c_tint.blend_type = "MULTIPLY"; c_tint.inputs["Factor"].default_value = 1.0
    nt.links.new(c_ao.outputs["Result"], c_tint.inputs["A"]); c_tint.inputs["B"].default_value = (0.78, 0.76, 0.74, 1.0)
    nt.links.new(c_tint.outputs["Result"], bsdf.inputs["Base Color"])

    r_fin = nt.nodes.new("ShaderNodeMix"); r_fin.data_type = "FLOAT"
    nt.links.new(pud_m.outputs["Color"], r_fin.inputs["Factor"])
    nt.links.new(sep_orm.outputs["Green"], r_fin.inputs["A"]); r_fin.inputs["B"].default_value = 0.16
    nt.links.new(r_fin.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0

    sep_n = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(n_mix.outputs["Result"], sep_n.inputs["Color"])
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"]); nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"]); nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    n_str = nt.nodes.new("ShaderNodeMapRange"); n_str.inputs["To Min"].default_value = 1.55; n_str.inputs["To Max"].default_value = 0.35
    nt.links.new(pud_m.outputs["Color"], n_str.inputs["Value"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n_str.outputs["Result"], nmap.inputs["Strength"])
    nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_pbr_tex_mat(
    mat_name: str, prefix: str, tile_m: float, n_str: float,
    tint: tuple[float, float, float] = (0.86, 0.84, 0.82),
    damp_plinth_z: float = 0.0, leak_str: float = 0.0,
    use_metallic_ch: bool = False, edge_wear: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_co = nt.nodes.new("ShaderNodeTexCoord")
    geom   = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    sc = 1.0 / max(tile_m, 1e-4)
    mp.inputs["Scale"].default_value = (sc, sc, sc)
    nt.links.new(tex_co.outputs["UV"], mp.inputs["Vector"])

    t_bc  = _load_tex(nt, TEX_DIR / f"{prefix}_BC.png", "sRGB")
    t_orm = _load_tex(nt, TEX_DIR / f"{prefix}_ORM.png", "Non-Color")
    crisp_n = TEX_DIR / f"{prefix}_Crisp_N.png"
    t_n   = _load_tex(nt, crisp_n if crisp_n.is_file() else (TEX_DIR / f"{prefix}_N.png"), "Non-Color")
    for nd in (t_bc, t_orm, t_n):
        nt.links.new(mp.outputs["Vector"], nd.inputs["Vector"])
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])

    n_mac = nt.nodes.new("ShaderNodeTexNoise"); n_mac.inputs["Scale"].default_value = 0.45; n_mac.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], n_mac.inputs["Vector"])
    mac_r = nt.nodes.new("ShaderNodeMapRange"); mac_r.inputs["To Min"].default_value = 0.80; mac_r.inputs["To Max"].default_value = 1.12
    nt.links.new(n_mac.outputs["Fac"], mac_r.inputs["Value"])

    c0 = nt.nodes.new("ShaderNodeMix"); c0.data_type = "RGBA"; c0.blend_type = "MULTIPLY"; c0.inputs["Factor"].default_value = 1.0
    nt.links.new(t_bc.outputs["Color"], c0.inputs["A"]); c0.inputs["B"].default_value = (tint[0], tint[1], tint[2], 1.0)
    c1 = nt.nodes.new("ShaderNodeMix"); c1.data_type = "RGBA"; c1.blend_type = "MULTIPLY"; c1.inputs["Factor"].default_value = 1.0
    nt.links.new(c0.outputs["Result"], c1.inputs["A"]); nt.links.new(mac_r.outputs["Result"], c1.inputs["B"])

    bc_cur = c1.outputs["Result"]
    rgh_cur = sep_orm.outputs["Green"]

    if edge_wear:
        # Blend subtle worn metallic edge highlights + Cycles cavity grime on weathered sheet-iron hoods/drums!
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.18
        er = nt.nodes.new("ShaderNodeValToRGB")
        er.color_ramp.elements[0].position = 0.506; er.color_ramp.elements[0].color = (0, 0, 0, 1)
        er.color_ramp.elements[1].position = 0.550; er.color_ramp.elements[1].color = (0.55, 0.55, 0.55, 1)
        nt.links.new(geom.outputs["Pointiness"], er.inputs["Fac"])
        ce = nt.nodes.new("ShaderNodeMix"); ce.data_type = "RGBA"
        nt.links.new(er.outputs["Color"], ce.inputs["Factor"])
        nt.links.new(bc_cur, ce.inputs["A"]); ce.inputs["B"].default_value = srgb_to_lin(0.38, 0.36, 0.34)
        ca = nt.nodes.new("ShaderNodeMix"); ca.data_type = "RGBA"; ca.blend_type = "MULTIPLY"; ca.inputs["Factor"].default_value = 0.58
        nt.links.new(ce.outputs["Result"], ca.inputs["A"]); nt.links.new(ao.outputs["AO"], ca.inputs["B"])
        bc_cur = ca.outputs["Result"]

    if damp_plinth_z > 0.0 or leak_str > 0.0:
        sep_p = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geom.outputs["Position"], sep_p.inputs["Vector"])
        mp_lk = nt.nodes.new("ShaderNodeMapping"); mp_lk.inputs["Scale"].default_value = (1.35, 1.35, 0.24)
        nt.links.new(geom.outputs["Position"], mp_lk.inputs["Vector"])
        n_lk = nt.nodes.new("ShaderNodeTexNoise"); n_lk.inputs["Scale"].default_value = 1.6; n_lk.inputs["Detail"].default_value = 8.0
        nt.links.new(mp_lk.outputs["Vector"], n_lk.inputs["Vector"])
        lk_r = nt.nodes.new("ShaderNodeValToRGB")
        lk_r.color_ramp.elements[0].position = 0.48; lk_r.color_ramp.elements[0].color = (0, 0, 0, 1)
        lk_r.color_ramp.elements[1].position = 0.78; lk_r.color_ramp.elements[1].color = (leak_str, leak_str, leak_str, 1)
        nt.links.new(n_lk.outputs["Fac"], lk_r.inputs["Fac"])

        damp_m = nt.nodes.new("ShaderNodeMapRange")
        damp_m.inputs["From Min"].default_value = 0.0; damp_m.inputs["From Max"].default_value = max(damp_plinth_z, 0.05)
        damp_m.inputs["To Min"].default_value = 0.36 if damp_plinth_z > 0.0 else 0.0; damp_m.inputs["To Max"].default_value = 0.0
        nt.links.new(sep_p.outputs["Z"], damp_m.inputs["Value"])

        w_tot = nt.nodes.new("ShaderNodeMath"); w_tot.operation = "MAXIMUM"; w_tot.use_clamp = True
        nt.links.new(lk_r.outputs["Color"], w_tot.inputs[0]); nt.links.new(damp_m.outputs["Result"], w_tot.inputs[1])

        c_dp = nt.nodes.new("ShaderNodeMix"); c_dp.data_type = "RGBA"; c_dp.blend_type = "MULTIPLY"
        nt.links.new(w_tot.outputs["Value"], c_dp.inputs["Factor"])
        nt.links.new(bc_cur, c_dp.inputs["A"]); c_dp.inputs["B"].default_value = (0.48, 0.46, 0.44, 1.0)
        bc_cur = c_dp.outputs["Result"]

        r_dp = nt.nodes.new("ShaderNodeMix"); r_dp.data_type = "FLOAT"
        nt.links.new(w_tot.outputs["Value"], r_dp.inputs["Factor"])
        nt.links.new(rgh_cur, r_dp.inputs["A"]); r_dp.inputs["B"].default_value = 0.44
        rgh_cur = r_dp.outputs["Result"]

    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.blend_type = "MULTIPLY"; c_ao.inputs["Factor"].default_value = 0.58
    nt.links.new(bc_cur, c_ao.inputs["A"]); nt.links.new(sep_orm.outputs["Red"], c_ao.inputs["B"])
    nt.links.new(c_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(rgh_cur, bsdf.inputs["Roughness"])
    if use_metallic_ch:
        nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Metallic"].default_value = 0.0

    nmap = _dx_normal_to_bsdf(nt, t_n, n_str)
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_blueprint_mat(mat_name: str, img_path: Path) -> bpy.types.Material:
    """1:1 UV vintage technical blueprint material with subtle paper fiber bump."""
    mat = bpy.data.materials.new(mat_name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    t_bc = _load_tex(nt, img_path, "sRGB")
    c_t = nt.nodes.new("ShaderNodeMix"); c_t.data_type = "RGBA"; c_t.blend_type = "MULTIPLY"; c_t.inputs["Factor"].default_value = 1.0
    nt.links.new(t_bc.outputs["Color"], c_t.inputs["A"]); c_t.inputs["B"].default_value = (0.76, 0.75, 0.73, 1.0)
    nt.links.new(c_t.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.86
    bsdf.inputs["Metallic"].default_value = 0.0
    n_p = nt.nodes.new("ShaderNodeTexNoise"); n_p.inputs["Scale"].default_value = 120.0; n_p.inputs["Detail"].default_value = 8.0
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.06; bp.inputs["Distance"].default_value = 0.002
    nt.links.new(n_p.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_hardsurface_metal_mat(
    mat_name: str, base_srgb, edge_srgb, rust_srgb,
    rgh_clean=0.36, rgh_rust=0.86, met_clean=0.88, rust_amount=0.52, bump_str=0.38,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    ao   = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 16; ao.inputs["Distance"].default_value = 0.16
    n_mac = nt.nodes.new("ShaderNodeTexNoise"); n_mac.inputs["Scale"].default_value = 4.2; n_mac.inputs["Detail"].default_value = 12.0; n_mac.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_mac.inputs["Vector"])
    n_pit = nt.nodes.new("ShaderNodeTexNoise"); n_pit.inputs["Scale"].default_value = 52.0; n_pit.inputs["Detail"].default_value = 14.0; n_pit.inputs["Roughness"].default_value = 0.78
    nt.links.new(geom.outputs["Position"], n_pit.inputs["Vector"])

    edge_r = nt.nodes.new("ShaderNodeValToRGB")
    edge_r.color_ramp.elements[0].position = 0.506; edge_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    edge_r.color_ramp.elements[1].position = 0.555; edge_r.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1)
    nt.links.new(geom.outputs["Pointiness"], edge_r.inputs["Fac"])

    inv_ao = nt.nodes.new("ShaderNodeMath"); inv_ao.operation = "SUBTRACT"; inv_ao.inputs[0].default_value = 1.0
    nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])
    rm0 = nt.nodes.new("ShaderNodeMath"); rm0.operation = "MULTIPLY"; rm0.inputs[1].default_value = 0.65
    nt.links.new(n_mac.outputs["Fac"], rm0.inputs[0])
    rm1 = nt.nodes.new("ShaderNodeMath"); rm1.operation = "ADD"; rm1.use_clamp = True
    nt.links.new(inv_ao.outputs["Value"], rm1.inputs[0]); nt.links.new(rm0.outputs["Value"], rm1.inputs[1])
    rust_r = nt.nodes.new("ShaderNodeValToRGB")
    rust_r.color_ramp.elements[0].position = 0.44; rust_r.color_ramp.elements[0].color = (0, 0, 0, 1)
    rust_r.color_ramp.elements[1].position = 0.78; rust_r.color_ramp.elements[1].color = (rust_amount, rust_amount, rust_amount, 1)
    nt.links.new(rm1.outputs["Value"], rust_r.inputs["Fac"])

    c_edge = nt.nodes.new("ShaderNodeMix"); c_edge.data_type = "RGBA"
    nt.links.new(edge_r.outputs["Color"], c_edge.inputs["Factor"])
    c_edge.inputs["A"].default_value = srgb_to_lin(*base_srgb); c_edge.inputs["B"].default_value = srgb_to_lin(*edge_srgb)
    c_rust = nt.nodes.new("ShaderNodeMix"); c_rust.data_type = "RGBA"
    nt.links.new(rust_r.outputs["Color"], c_rust.inputs["Factor"])
    nt.links.new(c_edge.outputs["Result"], c_rust.inputs["A"]); c_rust.inputs["B"].default_value = srgb_to_lin(*rust_srgb)
    c_ao = nt.nodes.new("ShaderNodeMix"); c_ao.data_type = "RGBA"; c_ao.blend_type = "MULTIPLY"; c_ao.inputs["Factor"].default_value = 0.50
    nt.links.new(c_rust.outputs["Result"], c_ao.inputs["A"]); nt.links.new(ao.outputs["AO"], c_ao.inputs["B"])
    nt.links.new(c_ao.outputs["Result"], bsdf.inputs["Base Color"])

    r_base = nt.nodes.new("ShaderNodeMapRange"); r_base.inputs["To Min"].default_value = rgh_clean; r_base.inputs["To Max"].default_value = rgh_clean + 0.18
    nt.links.new(n_pit.outputs["Fac"], r_base.inputs["Value"])
    r_fin = nt.nodes.new("ShaderNodeMix"); r_fin.data_type = "FLOAT"
    nt.links.new(rust_r.outputs["Color"], r_fin.inputs["Factor"])
    nt.links.new(r_base.outputs["Result"], r_fin.inputs["A"]); r_fin.inputs["B"].default_value = rgh_rust
    nt.links.new(r_fin.outputs["Result"], bsdf.inputs["Roughness"])

    met_fin = nt.nodes.new("ShaderNodeMapRange"); met_fin.inputs["To Min"].default_value = met_clean; met_fin.inputs["To Max"].default_value = 0.08
    nt.links.new(rust_r.outputs["Color"], met_fin.inputs["Value"])
    nt.links.new(met_fin.outputs["Result"], bsdf.inputs["Metallic"])

    b_m = nt.nodes.new("ShaderNodeMix"); b_m.data_type = "FLOAT"; b_m.inputs["Factor"].default_value = 0.55
    nt.links.new(n_mac.outputs["Fac"], b_m.inputs["A"]); nt.links.new(n_pit.outputs["Fac"], b_m.inputs["B"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = bump_str; bump.inputs["Distance"].default_value = 0.004
    nt.links.new(b_m.outputs["Result"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_glowing_coal_mat(name: str, is_hot: bool) -> bpy.types.Material:
    """Realistic charred/incandescent anthracite forge coal: bottom crevices glow fiery 2000K amber-red, top crusts stay dark black-ash!"""
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 26.0; n1.inputs["Detail"].default_value = 12.0; n1.inputs["Roughness"].default_value = 0.80
    nt.links.new(geom.outputs["Position"], n1.inputs["Vector"])
    bsdf.inputs["Base Color"].default_value = srgb_to_lin(0.026, 0.024, 0.023) if is_hot else srgb_to_lin(0.016, 0.015, 0.015)
    bsdf.inputs["Roughness"].default_value = 0.88 if is_hot else 0.93
    bsdf.inputs["Metallic"].default_value = 0.0

    # Incandescent orange-red emission stronger on downward/crevice faces & glowing veins; top crusts stay dark anthracite!
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    under = nt.nodes.new("ShaderNodeMapRange"); under.inputs["From Min"].default_value = -0.35; under.inputs["From Max"].default_value = 0.55; under.inputs["To Min"].default_value = 1.0; under.inputs["To Max"].default_value = 0.05 if is_hot else 0.0
    nt.links.new(sep_n.outputs["Z"], under.inputs["Value"])
    em_m = nt.nodes.new("ShaderNodeMath"); em_m.operation = "MULTIPLY"
    nt.links.new(under.outputs["Result"], em_m.inputs[0]); nt.links.new(n1.outputs["Fac"], em_m.inputs[1])
    em_s = nt.nodes.new("ShaderNodeMath"); em_s.operation = "MULTIPLY"; em_s.inputs[1].default_value = 14.0 if is_hot else 0.45
    nt.links.new(em_m.outputs["Value"], em_s.inputs[0])
    bsdf.inputs["Emission Color"].default_value = srgb_to_lin(1.0, 0.25, 0.02)
    nt.links.new(em_s.outputs["Value"], bsdf.inputs["Emission Strength"])

    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.80; bp.inputs["Distance"].default_value = 0.008
    nt.links.new(n1.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_forged_hot_steel_mat(name: str) -> bpy.types.Material:
    """Realistic temperature-gradient forged steel shader on Drop-Hammer anvil (hx=-2.02):
    Blazing incandescent 1100C orange-gold forging core fading organically into dark cherry-red & hammered mill-scale!"""
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
    n_sc = nt.nodes.new("ShaderNodeTexNoise"); n_sc.inputs["Scale"].default_value = 38.0; n_sc.inputs["Detail"].default_value = 10.0; n_sc.inputs["Roughness"].default_value = 0.72
    nt.links.new(geom.outputs["Position"], n_sc.inputs["Vector"])

    # Heat factor peaks along blade center/tip (X in [-2.40 .. -1.96]) and cools down sharply toward ricasso (X > -1.86)!
    grad = nt.nodes.new("ShaderNodeMapRange")
    grad.inputs["From Min"].default_value = -2.36; grad.inputs["From Max"].default_value = -1.86
    grad.inputs["To Min"].default_value = 1.0; grad.inputs["To Max"].default_value = 0.08
    nt.links.new(sep.outputs["X"], grad.inputs["Value"])
    # Modulate with hammered mill-scale mottling so dark forged oxide flecks sit over glowing steel!
    sc_mod = nt.nodes.new("ShaderNodeMapRange"); sc_mod.inputs["To Min"].default_value = 0.42; sc_mod.inputs["To Max"].default_value = 1.15
    nt.links.new(n_sc.outputs["Fac"], sc_mod.inputs["Value"])
    heat = nt.nodes.new("ShaderNodeMath"); heat.operation = "MULTIPLY"; heat.use_clamp = True
    nt.links.new(grad.outputs["Result"], heat.inputs[0]); nt.links.new(sc_mod.outputs["Result"], heat.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.05; ramp.color_ramp.elements[0].color = srgb_to_lin(0.10, 0.09, 0.09)
    e1 = ramp.color_ramp.elements.new(0.35);     e1.color = srgb_to_lin(0.62, 0.07, 0.01)
    e2 = ramp.color_ramp.elements.new(0.72);     e2.color = srgb_to_lin(0.98, 0.28, 0.02)
    ramp.color_ramp.elements[-1].position = 0.98; ramp.color_ramp.elements[-1].color = srgb_to_lin(1.00, 0.66, 0.14)
    nt.links.new(heat.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    em_str = nt.nodes.new("ShaderNodeMapRange"); em_str.inputs["To Min"].default_value = 0.2; em_str.inputs["To Max"].default_value = 7.5
    nt.links.new(heat.outputs["Value"], em_str.inputs["Value"])
    nt.links.new(em_str.outputs["Result"], bsdf.inputs["Emission Strength"])
    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Metallic"].default_value = 0.68
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.45; bp.inputs["Distance"].default_value = 0.003
    nt.links.new(n_sc.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_parchment_mat(name: str) -> bpy.types.Material:
    """Aged warm woven parchment paper w/ subtle fiber texture & tea-stained variation for scrolls & open ledgers."""
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    n_age = nt.nodes.new("ShaderNodeTexNoise"); n_age.inputs["Scale"].default_value = 9.0; n_age.inputs["Detail"].default_value = 8.0
    nt.links.new(geom.outputs["Position"], n_age.inputs["Vector"])
    n_fib = nt.nodes.new("ShaderNodeTexNoise"); n_fib.inputs["Scale"].default_value = 140.0; n_fib.inputs["Detail"].default_value = 6.0
    nt.links.new(geom.outputs["Position"], n_fib.inputs["Vector"])
    cm = nt.nodes.new("ShaderNodeMix"); cm.data_type = "RGBA"
    nt.links.new(n_age.outputs["Fac"], cm.inputs["Factor"])
    cm.inputs["A"].default_value = srgb_to_lin(0.68, 0.60, 0.47)
    cm.inputs["B"].default_value = srgb_to_lin(0.80, 0.74, 0.61)
    nt.links.new(cm.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Metallic"].default_value = 0.0
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12; bp.inputs["Distance"].default_value = 0.002
    nt.links.new(n_fib.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_simple_mat(name: str, rgba_srgb, rough=0.6, metal=0.0, emit_srgb=None, emit_str=0.0, transmission=0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = srgb_to_lin(*rgba_srgb)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission; bsdf.inputs["IOR"].default_value = 1.48
    if emit_srgb is not None and emit_str > 0.0:
        bsdf.inputs["Emission Color"].default_value = srgb_to_lin(*emit_srgb); bsdf.inputs["Emission Strength"].default_value = emit_str
    return mat


def build_material_library() -> dict[str, bpy.types.Material]:
    mats = {}
    # v3.2 Lock-Phase AI-Relief Architectural Suite
    mats["floor"]        = make_v32_lockphase_floor_mat()
    mats["brick"]        = make_pbr_tex_mat("M_SW_V32_VictorianBrick",    "T_SW_V32_Brick",  tile_m=2.0, n_str=1.40, tint=(0.86, 0.84, 0.82), damp_plinth_z=1.35, leak_str=0.34)
    mats["brick_dark"]   = make_pbr_tex_mat("M_SW_V32_VictorianBrick_Dk", "T_SW_V32_Brick",  tile_m=1.8, n_str=1.45, tint=(0.60, 0.58, 0.56), damp_plinth_z=1.45, leak_str=0.40)
    mats["stone"]        = make_pbr_tex_mat("M_SW_V32_AshlarPlinth",      "T_SW_V32_Plinth", tile_m=2.0, n_str=1.55, tint=(0.84, 0.83, 0.81), damp_plinth_z=0.95, leak_str=0.28)
    mats["slate"]        = make_pbr_tex_mat("M_SW_V32_SlateRoof",         "T_SW_V32_Slate",  tile_m=2.1, n_str=1.50, tint=(0.82, 0.84, 0.88), damp_plinth_z=0.0,  leak_str=0.18)
    mats["timber"]       = make_pbr_tex_mat("M_SW_V32_WorkshopTimber",    "T_SW_V32_Timber", tile_m=1.8, n_str=0.92, tint=(0.86, 0.78, 0.70), damp_plinth_z=0.0,  leak_str=0.06)
    mats["timber_light"] = make_pbr_tex_mat("M_SW_V32_OakCargoWood",      "T_SW_V32_Timber", tile_m=1.8, n_str=0.88, tint=(1.22, 1.12, 0.96), damp_plinth_z=0.0,  leak_str=0.04)
    mats["yard"]         = make_pbr_tex_mat("M_SW_YardDirt",              "T_SW_YardDirt",   tile_m=3.8, n_str=1.15, tint=(0.38, 0.34, 0.28))

    # V4 Hero Prop Textures (tighter 0.58m ForgeIron tiling so close-up pipes & drums show crisp hammered patina!)
    mats["fine_wood"]       = make_pbr_tex_mat("M_SW_FineHardwood",   "T_SW_FineHardwood", tile_m=0.85, n_str=0.85, tint=(0.88, 0.84, 0.80))
    mats["forge_iron"]      = make_pbr_tex_mat("M_SW_WeatheredForgeIron", "T_SW_ForgeIron", tile_m=0.58, n_str=1.45, tint=(0.90, 0.88, 0.86), use_metallic_ch=True, edge_wear=True)
    mats["log_bark"]        = make_pbr_tex_mat("M_SW_LogBark",        "T_SW_LogBark",      tile_m=0.65, n_str=1.40, tint=(0.86, 0.82, 0.78))
    mats["log_endgrain"]    = make_pbr_tex_mat("M_SW_LogEndGrain",    "T_SW_LogEndGrain",  tile_m=1.00, n_str=1.05, tint=(0.92, 0.88, 0.82))
    mats["blueprint_steam"] = make_blueprint_mat("M_SW_Blueprint_SteamHammer", TEX_DIR / "T_SW_Blueprint_SteamHammer_BC.png")
    mats["blueprint_gun"]   = make_blueprint_mat("M_SW_Blueprint_Gunsmith",    TEX_DIR / "T_SW_Blueprint_Gunsmith_BC.png")

    # v3.1 Hard-Surface PBR Metals & Coal Embers (rich patina/tarnish & brushed micro-wear on close-up pipes!)
    mats["iron"]      = make_hardsurface_metal_mat("M_SW_HS_BlackenedIron", (0.13, 0.128, 0.125), (0.34, 0.33, 0.31), (0.28, 0.13, 0.065), rgh_clean=0.40, rgh_rust=0.86, met_clean=0.88, rust_amount=0.64, bump_str=0.46)
    mats["steel"]     = make_hardsurface_metal_mat("M_SW_HS_MachinedSteel", (0.36, 0.37, 0.39),   (0.56, 0.57, 0.58), (0.26, 0.14, 0.08),  rgh_clean=0.26, rgh_rust=0.78, met_clean=0.92, rust_amount=0.28, bump_str=0.28)
    mats["copper"]    = make_hardsurface_metal_mat("M_SW_HS_AgedCopper",    (0.42, 0.21, 0.12),   (0.64, 0.39, 0.24), (0.18, 0.28, 0.21),  rgh_clean=0.30, rgh_rust=0.76, met_clean=0.90, rust_amount=0.46, bump_str=0.36)
    mats["brass"]     = make_hardsurface_metal_mat("M_SW_HS_AgedBrass",     (0.52, 0.39, 0.16),   (0.74, 0.60, 0.28), (0.22, 0.18, 0.10),  rgh_clean=0.28, rgh_rust=0.74, met_clean=0.88, rust_amount=0.42, bump_str=0.32)
    mats["enamel"]    = make_hardsurface_metal_mat("M_SW_HS_GreenEnamel",   (0.08, 0.17, 0.12),   (0.24, 0.24, 0.23), (0.24, 0.11, 0.06),  rgh_clean=0.26, rgh_rust=0.82, met_clean=0.20, rust_amount=0.22, bump_str=0.16)
    mats["leather"]   = make_hardsurface_metal_mat("M_SW_HS_DriveBeltLeather", (0.20, 0.115, 0.065), (0.34, 0.21, 0.12), (0.10, 0.06, 0.04), rgh_clean=0.58, rgh_rust=0.85, met_clean=0.0, rust_amount=0.35, bump_str=0.34)
    mats["ember"]     = make_simple_mat("M_SW_ForgeEmberCore", (0.88, 0.20, 0.02), rough=0.88, metal=0.0, emit_srgb=(1.0, 0.28, 0.02), emit_str=9.0)
    mats["ember_coal"]= make_glowing_coal_mat("M_SW_HotForgeCoal", is_hot=True)
    mats["coal_char"] = make_glowing_coal_mat("M_SW_CharForgeCoal", is_hot=False)
    mats["hot_steel"] = make_forged_hot_steel_mat("M_SW_GlowingBlank")
    mats["parchment"] = make_parchment_mat("M_SW_AgedParchment")
    mats["lamp_bulb"] = make_simple_mat("M_SW_TungstenBulb", (1.0, 0.84, 0.56), rough=0.18, metal=0.0, emit_srgb=(1.0, 0.80, 0.44), emit_str=24.0)
    mats["glass"]     = make_simple_mat("M_SW_FactoryGlass", (0.86, 0.90, 0.92), rough=0.08, metal=0.0, transmission=0.88)
    mats["paper"]     = make_simple_mat("M_SW_DialFacePaper", (0.82, 0.78, 0.68), rough=0.82, metal=0.0)
    mats["water"]     = make_simple_mat("M_SW_QuenchWater", (0.05, 0.07, 0.06), rough=0.06, metal=0.0)
    return mats


# ---------------------------------------------------------------------------
# High-Detail MeshBuilder (Bevels, Bolted Flanges, Clean World UVs, Zero >4-gons)
# ---------------------------------------------------------------------------
class MeshBuilder:
    def __init__(self, name: str, mats_map: dict[str, bpy.types.Material]):
        self.name = name
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mats_map = mats_map
        self.mat_list: list[str] = []

    def _mat_idx(self, mat_key: str) -> int:
        if mat_key not in self.mat_list:
            self.mat_list.append(mat_key)
        return self.mat_list.index(mat_key)

    def _assign_world_uvs(self, faces: list[bmesh.types.BMFace], mat_idx: int) -> None:
        for f in faces:
            f.material_index = mat_idx
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x, co.y
                elif ax >= ay:
                    u, v = co.y, co.z
                else:
                    u, v = co.x, co.z
                lp[self.uv_layer].uv = (u, v)

    def add_box(self, center: tuple[float, float, float], size: tuple[float, float, float],
                mat_key: str, rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0), bevel: float = 0.0,
                uv_rot90: bool = False, plank_uv_idx: int | None = None) -> None:
        mi = self._mat_idx(mat_key)
        sx, sy, sz = size
        m_rot = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix().to_4x4()
        m_trn = Matrix.Translation(Vector(center))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m_trn @ m_rot @ Matrix.Diagonal((sx, sy, sz, 1.0)))
        verts = res["verts"]
        if bevel > 0.0 and min(sx, sy, sz) > bevel * 2.5:
            edges = list({e for v in verts for e in v.link_edges})
            bev = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
            faces = list({f for v in bev["verts"] for f in v.link_faces})
        else:
            faces = list({f for v in verts for f in v.link_faces})
        is_rot = any(abs(a) > 1e-4 for a in rot_deg)
        if is_rot or uv_rot90 or (plank_uv_idx is not None):
            # Local box-aligned UVs -> zero diagonal shearing/mosaic on rotated carts, tilted planks & angled boards!
            c_vec = Vector(center)
            inv_rot = m_rot.to_3x3().inverted()
            # Center V on 1 of the 6 clean planks in T_SW_V32_Timber (1.80m / 6 = 0.30m per plank) when plank_uv_idx is set
            if plank_uv_idx is not None:
                u_off = (plank_uv_idx * 0.67 + 0.19) % 1.80
                v_off = ((plank_uv_idx % 6) + 0.50) * 0.30
            else:
                u_off = (center[0] * 0.41 + center[1] * 0.73 + center[2] * 0.29) % 1.20
                v_off = (center[0] * 0.23 - center[1] * 0.59 + center[2] * 0.37) % 1.20
            for f in faces:
                f.material_index = mi
                ln = inv_rot @ f.normal
                ax, ay, az = abs(ln.x), abs(ln.y), abs(ln.z)
                for lp in f.loops:
                    lc = inv_rot @ (lp.vert.co - c_vec)
                    if az >= ax and az >= ay:
                        u, v = lc.x + u_off, lc.y + v_off
                    elif ax >= ay:
                        u, v = lc.y + u_off, lc.z + v_off
                    else:
                        u, v = lc.x + u_off, lc.z + v_off
                    if uv_rot90:
                        u, v = v, u
                    lp[self.uv_layer].uv = (u, v)
        else:
            self._assign_world_uvs(faces, mi)

    def add_beam(self, p0: tuple[float, float, float], p1: tuple[float, float, float],
                 w: float, h: float, mat_key: str, bevel: float = 0.008) -> None:
        v0, v1 = Vector(p0), Vector(p1)
        d = v1 - v0; ln = d.length
        if ln < 1e-4:
            return
        mid = 0.5 * (v0 + v1)
        q = d.normalized().to_track_quat("X", "Z")
        m = Matrix.Translation(mid) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((ln, w, h, 1.0))
        res = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)
        verts = res["verts"]
        if bevel > 0.0 and min(w, h) > bevel * 3.0:
            edges = list({e for v in verts for e in v.link_edges})
            bev = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
            faces = list({f for v in bev["verts"] for f in v.link_faces})
        else:
            faces = list({f for v in verts for f in v.link_faces})
        mi = self._mat_idx(mat_key)
        inv_q = q.inverted()
        for f in faces:
            f.material_index = mi
            lnrm = inv_q @ f.normal
            for lp in f.loops:
                lc = inv_q @ (lp.vert.co - mid)
                lp[self.uv_layer].uv = (lc.x, lc.z if abs(lnrm.y) > abs(lnrm.z) else lc.y)

    def add_cylinder(self, p0: tuple[float, float, float], p1: tuple[float, float, float],
                     r0: float, r1: float, segs: int, mat_key: str, cap_ends: bool = True) -> None:
        v0, v1 = Vector(p0), Vector(p1)
        d = v1 - v0; ln = d.length
        if ln < 1e-4:
            return
        mid = 0.5 * (v0 + v1)
        q = d.normalized().to_track_quat("Z", "X")
        m = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(
            self.bm, cap_ends=cap_ends, cap_tris=True, segments=segs,
            radius1=r0, radius2=r1, depth=ln, matrix=m,
        )
        verts = res["verts"]
        faces = list({f for v in verts for f in v.link_faces})
        mi = self._mat_idx(mat_key)
        inv_q = q.inverted()
        avg_r = max(0.5 * (r0 + r1), 0.05)
        for f in faces:
            f.material_index = mi
            lnrm = inv_q @ f.normal
            is_cap = abs(lnrm.z) > 0.85
            f.smooth = (segs >= 12) and (not is_cap)
            for lp in f.loops:
                lc = inv_q @ (lp.vert.co - mid)
                if is_cap:
                    lp[self.uv_layer].uv = (lc.x, lc.y)
                else:
                    lp[self.uv_layer].uv = (math.atan2(lc.y, lc.x) * avg_r, lc.z + 0.5 * ln)

    def add_bolted_pipe_flange(self, center: tuple[float, float, float], axis: str, pipe_r: float,
                               flange_r: float, thickness: float = 0.075, n_bolts: int = 8) -> None:
        cx, cy, cz = center; half = thickness * 0.5; br = 0.5 * (pipe_r + flange_r)
        if axis == "X":
            self.add_cylinder((cx - half, cy, cz), (cx + half, cy, cz), flange_r, flange_r, 20, "forge_iron")
            for i in range(n_bolts):
                a = 2.0 * math.pi * i / n_bolts
                self.add_cylinder((cx - half - 0.025, cy + br * math.cos(a), cz + br * math.sin(a)),
                                  (cx + half + 0.025, cy + br * math.cos(a), cz + br * math.sin(a)), 0.018, 0.018, 6, "steel")
        elif axis == "Y":
            self.add_cylinder((cx, cy - half, cz), (cx, cy + half, cz), flange_r, flange_r, 20, "forge_iron")
            for i in range(n_bolts):
                a = 2.0 * math.pi * i / n_bolts
                self.add_cylinder((cx + br * math.cos(a), cy - half - 0.025, cz + br * math.sin(a)),
                                  (cx + br * math.cos(a), cy + half + 0.025, cz + br * math.sin(a)), 0.018, 0.018, 6, "steel")
        else:
            self.add_cylinder((cx, cy, cz - half), (cx, cy, cz + half), flange_r, flange_r, 20, "forge_iron")
            for i in range(n_bolts):
                a = 2.0 * math.pi * i / n_bolts
                self.add_cylinder((cx + br * math.cos(a), cy + br * math.sin(a), cz - half - 0.025),
                                  (cx + br * math.cos(a), cy + br * math.sin(a), cz + half + 0.025), 0.018, 0.018, 6, "steel")

    def add_torus_ring(self, center: tuple[float, float, float], axis: str, major_r: float, minor_r: float,
                       segs_maj: int, segs_min: int, mat_key: str) -> None:
        mi = self._mat_idx(mat_key); c = Vector(center)
        rot = Matrix.Rotation(math.radians(90.0), 4, "Y") if axis == "X" else (Matrix.Rotation(math.radians(90.0), 4, "X") if axis == "Y" else Matrix.Identity(4))
        rings = []
        for i in range(segs_maj):
            a = 2.0 * math.pi * i / segs_maj; ca, sa = math.cos(a), math.sin(a); ring = []
            for j in range(segs_min):
                b = 2.0 * math.pi * j / segs_min; r = major_r + minor_r * math.cos(b)
                ring.append(self.bm.verts.new(c + (rot @ Vector((r * ca, r * sa, minor_r * math.sin(b))))))
            rings.append(ring)
        faces = []
        for i in range(segs_maj):
            ra, rb = rings[i], rings[(i + 1) % segs_maj]
            for j in range(segs_min):
                jn = (j + 1) % segs_min
                f = self.bm.faces.new((ra[j], rb[j], rb[jn], ra[jn])); f.smooth = True; faces.append(f)
        self._assign_world_uvs(faces, mi)

    def add_gable_prism(self, cx: float, cy: float, z0: float, width: float, depth: float, peak_h: float, ridge_axis: str, mat_key: str, uv_rot90: bool = False) -> None:
        mi = self._mat_idx(mat_key); hw, hd = 0.5 * width, 0.5 * depth
        if ridge_axis == "Y":
            pts = [(cx - hw, cy - hd, z0), (cx + hw, cy - hd, z0), (cx, cy - hd, z0 + peak_h),
                   (cx - hw, cy + hd, z0), (cx + hw, cy + hd, z0), (cx, cy + hd, z0 + peak_h)]
        else:
            pts = [(cx - hw, cy - hd, z0), (cx - hw, cy + hd, z0), (cx - hw, cy, z0 + peak_h),
                   (cx + hw, cy - hd, z0), (cx + hw, cy + hd, z0), (cx + hw, cy, z0 + peak_h)]
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        faces = [self.bm.faces.new((vs[0], vs[1], vs[2])), self.bm.faces.new((vs[5], vs[4], vs[3])),
                 self.bm.faces.new((vs[0], vs[3], vs[4], vs[1])), self.bm.faces.new((vs[1], vs[4], vs[5], vs[2])),
                 self.bm.faces.new((vs[2], vs[5], vs[3], vs[0]))]
        bmesh.ops.recalc_face_normals(self.bm, faces=faces); self._assign_world_uvs(faces, mi)
        if uv_rot90:
            for f in faces:
                for lp in f.loops:
                    u, v = lp[self.uv_layer].uv
                    lp[self.uv_layer].uv = (v, u)

    def add_wedge_ramp(self, x0: float, x1: float, y_low: float, y_high: float, z_low: float, z_high: float, mat_key: str) -> None:
        mi = self._mat_idx(mat_key)
        pts = [(x0, y_low, z_low), (x1, y_low, z_low), (x1, y_high, z_low), (x0, y_high, z_low), (x0, y_high, z_high), (x1, y_high, z_high)]
        vs = [self.bm.verts.new(Vector(p)) for p in pts]
        faces = [self.bm.faces.new((vs[0], vs[3], vs[2], vs[1])), self.bm.faces.new((vs[0], vs[1], vs[5], vs[4])),
                 self.bm.faces.new((vs[3], vs[4], vs[5], vs[2])), self.bm.faces.new((vs[0], vs[4], vs[3])), self.bm.faces.new((vs[1], vs[2], vs[5]))]
        bmesh.ops.recalc_face_normals(self.bm, faces=faces); self._assign_world_uvs(faces, mi)

    def add_sloped_roof_plane(self, p_eave0, p_eave1, p_ridge1, p_ridge0, thickness: float, mat_top: str, mat_bot: str) -> None:
        v = [Vector(p) for p in (p_eave0, p_eave1, p_ridge1, p_ridge0)]
        nrm = (v[1] - v[0]).cross(v[3] - v[0]).normalized()
        if nrm.z < 0: nrm = -nrm
        t = nrm * thickness
        vb = [self.bm.verts.new(p) for p in v]; vt = [self.bm.verts.new(p + t) for p in v]
        f_top = self.bm.faces.new((vt[0], vt[1], vt[2], vt[3]))
        f_bot = self.bm.faces.new((vb[3], vb[2], vb[1], vb[0]))
        f_sides = [self.bm.faces.new((vb[i], vb[(i + 1) % 4], vt[(i + 1) % 4], vt[i])) for i in range(4)]
        bmesh.ops.recalc_face_normals(self.bm, faces=[f_top, f_bot] + f_sides)
        u_dir = (v[1] - v[0]).normalized(); v_dir = (v[3] - v[0]).normalized()
        mi_top = self._mat_idx(mat_top); mi_bot = self._mat_idx(mat_bot)
        for f, mi in [(f_top, mi_top), (f_bot, mi_bot)] + [(fs, mi_bot) for fs in f_sides]:
            f.material_index = mi
            for lp in f.loops:
                d = lp.vert.co - v[0]; lp[self.uv_layer].uv = (d.dot(u_dir), d.dot(v_dir))

    def add_factory_window(self, center, open_w: float, open_h: float, depth: float, face_axis: str, cols: int = 3, rows: int = 4) -> None:
        """Zero-Z-Fighting Industrial Steel-Mullion Window fitted strictly into cut masonry opening (open_w x open_h).
        Every single sill, lintel, keystone, jamb, rail, vertical mullion, horizontal transom & glass pane occupies
        a strictly disjoint 3D depth/span -> ZERO coplanar overlapping faces anywhere!"""
        cx, cy, cz = center; is_x = (face_axis == "X")
        def pos(du, dv, dw): return (cx + dw, cy + du, cz + dv) if is_x else (cx + du, cy + dw, cz + dv)
        def sz(su, sv, sw):  return (sw, su, sv) if is_x else (su, sw, sv)

        sill_h = 0.14
        lintel_h = 0.18
        # 1. Stone sill seated STRICTLY inside the cut masonry bottom [z_bot .. z_bot+sill_h], proud +-7cm of brick face!
        sill_dv = -open_h * 0.5 + sill_h * 0.5
        self.add_box(pos(0, sill_dv, 0), sz(open_w - 0.004, sill_h - 0.004, depth + 0.14), "stone", bevel=0.016)
        # 2. Dark brick lintel seated STRICTLY inside cut masonry top [z_top-lintel_h .. z_top], proud +-4cm!
        lint_dv = +open_h * 0.5 - lintel_h * 0.5
        self.add_box(pos(0, lint_dv, 0), sz(open_w - 0.004, lintel_h - 0.004, depth + 0.08), "brick_dark", bevel=0.012)
        # Central granite keystone proud +-6.5cm of brick face (+2.5cm proud of lintel -> ZERO coplanar overlap!)
        self.add_box(pos(0, lint_dv + 0.01, 0), sz(0.18, lintel_h + 0.04, depth + 0.13), "stone", bevel=0.014)

        # 3. Steel sash perimeter frame strictly between sill top and lintel bottom!
        sash_h = open_h - sill_h - lintel_h - 0.004
        sash_w = open_w - 0.004
        sash_dv = 0.5 * ((-open_h * 0.5 + sill_h) + (+open_h * 0.5 - lintel_h))
        fw = 0.068
        f_dep = depth * 0.56
        # Left & Right vertical jambs span full sash_h
        self.add_box(pos(-sash_w * 0.5 + fw * 0.5, sash_dv, 0), sz(fw, sash_h, f_dep), "forge_iron", bevel=0.005)
        self.add_box(pos(+sash_w * 0.5 - fw * 0.5, sash_dv, 0), sz(fw, sash_h, f_dep), "forge_iron", bevel=0.005)
        # Top & Bottom horizontal rails trimmed STRICTLY BETWEEN vertical jambs -> ZERO corner coplanar overlap!
        inner_w = sash_w - 2.0 * fw - 0.002
        inner_h = sash_h - 2.0 * fw - 0.002
        self.add_box(pos(0, sash_dv + sash_h * 0.5 - fw * 0.5, 0), sz(inner_w, fw, f_dep), "forge_iron", bevel=0.005)
        self.add_box(pos(0, sash_dv - sash_h * 0.5 + fw * 0.5, 0), sz(inner_w, fw, f_dep), "forge_iron", bevel=0.005)

        # 4. Vertical mullions (depth 0.056) vs Horizontal transoms (depth 0.034 -> 22mm thinner -> ZERO crossing Z-fight!)
        for i in range(1, cols):
            self.add_box(pos(-inner_w * 0.5 + inner_w * (i / cols), sash_dv, 0), sz(0.032, inner_h - 0.002, 0.056), "forge_iron")
        for j in range(1, rows):
            self.add_box(pos(0, sash_dv - inner_h * 0.5 + inner_h * (j / rows), 0), sz(inner_w - 0.002, 0.030, 0.034), "forge_iron")

        # 5. Single glass pane (thickness 0.010, strictly thinner than transoms & inset inside iron frame!)
        self.add_box(pos(0, sash_dv, 0), sz(inner_w + 0.012, inner_h + 0.012, 0.010), "glass")

    def finalize(self, col: bpy.types.Collection) -> bpy.types.Object:
        ngons = [f for f in self.bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(self.bm, faces=ngons)
        bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me); self.bm.free()
        for mk in self.mat_list:
            me.materials.append(self.mats_map[mk])
        obj = bpy.data.objects.new(self.name, me)
        col.objects.link(obj)
        return obj


# ---------------------------------------------------------------------------
# 1. Left Wing: WALKABLE Boiler House (+X Doorway & Stairs!) + Clear-Span Boiler Shelter + Sealed Chimney
# ---------------------------------------------------------------------------
def build_boiler_house_and_chimney(mats: dict) -> tuple[bpy.types.Object, list[dict]]:
    col = get_collection("03_Arch_BoilerHouse")
    mb = MeshBuilder("SM_SW_BoilerHouse", mats)

    x0, x1 = -10.0, -5.4
    y0, y1 = 0.0, 4.8
    xc, yc = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    w, d = x1 - x0, y1 - y0
    wt = 0.36
    flz = 0.54
    eave_bh = 4.25

    # --- HOLLOW PERIMETER ASHLAR STONE PLINTH + WALKABLE v3.2 FLAGSTONE INTERIOR FLOOR (ZERO CORNER Z-FIGHTING!) ---
    # Walkable interior floor strictly INSIDE plinth walls & stopping flush behind doorway stone sill (ZERO Z-fight!)
    mb.add_box((xc - 0.03, yc, flz * 0.5), (w - 2.0 * wt - 0.12, d - 2.0 * wt - 0.08, flz), "floor")
    # Front (-Y) & Back (+Y) plinth walls span full exterior width (w+0.08); Left & Right trimmed strictly BETWEEN them!
    pt = wt + 0.08
    mb.add_box((xc, y0 + wt * 0.5, 0.525), (w + 0.08, pt, 1.05), "stone", bevel=0.018)
    mb.add_box((xc, y1 - wt * 0.5, 0.525), (w + 0.08, pt, 1.05), "stone", bevel=0.018)
    y_in0 = y0 + wt + 0.042; y_in1 = y1 - wt - 0.042
    mb.add_box((x0 + wt * 0.5, 0.5 * (y_in0 + y_in1), 0.525), (pt, y_in1 - y_in0, 1.05), "stone", bevel=0.018)
    # Right +X plinth wall split cleanly around new Boiler House doorway (Y in [+0.65, +1.95], threshold flush at Z=0.54!)
    rx_b = x1 - wt * 0.5
    mb.add_box((rx_b, 0.5 * (y_in0 + 0.65), 0.525), (pt, 0.65 - y_in0, 1.05), "stone", bevel=0.016)
    mb.add_box((rx_b, 0.5 * (1.95 + y_in1), 0.525), (pt, y_in1 - 1.95, 1.05), "stone", bevel=0.016)
    mb.add_box((rx_b, 1.30, flz * 0.5), (wt + 0.10, 1.294, flz), "stone", bevel=0.014)  # doorway stone sill Z=0.54!
    # Exterior granite water-table ledge cleanly trimmed at corners (ZERO corner overlap!)
    mb.add_box((xc, y0 + wt * 0.5, 1.095), (w + 0.18, wt + 0.16, 0.095), "stone", bevel=0.014)
    mb.add_box((xc, y1 - wt * 0.5, 1.095), (w + 0.18, wt + 0.16, 0.095), "stone", bevel=0.014)
    yw0 = y0 + wt + 0.082; yw1 = y1 - wt - 0.082
    mb.add_box((x0 + wt * 0.5, 0.5 * (yw0 + yw1), 1.095), (wt + 0.16, yw1 - yw0, 0.095), "stone", bevel=0.014)
    mb.add_box((rx_b, 0.5 * (1.95 + yw1), 1.095), (wt + 0.16, yw1 - 1.95, 0.095), "stone", bevel=0.014)

    # --- RED BRICK WALLS (Z = 1.14..4.25, ZERO CORNER COPLANAR OVERLAP!) ---
    bh_h = eave_bh - 1.14; bh_cz = 0.5 * (1.14 + eave_bh)
    mb.add_box((xc, y0 + wt * 0.5, bh_cz), (w, wt, bh_h), "brick")
    mb.add_box((xc, y1 - wt * 0.5, bh_cz), (w, wt, bh_h), "brick")
    yb0 = y0 + wt + 0.002; yb1 = y1 - wt - 0.002
    # Right +X brick wall trimmed strictly between front/back walls & split around doorway (Y in [+0.65, +1.95], Z in [0.54, 2.84])
    mb.add_box((rx_b, 0.5 * (yb0 + 0.65), bh_cz), (wt, 0.65 - yb0, bh_h), "brick")
    mb.add_box((rx_b, 0.5 * (1.95 + yb1), bh_cz), (wt, yb1 - 1.95, bh_h), "brick")
    mb.add_box((rx_b, 1.30, 0.5 * (3.03 + eave_bh)), (wt, 1.296, eave_bh - 3.03), "brick")
    # Beveled granite doorway header lintel seated cleanly in Z=[2.85, 3.03] & heavy timber door frame jambs!
    mb.add_box((rx_b, 1.30, 2.94), (wt + 0.10, 1.296, 0.176), "stone", bevel=0.016)
    mb.add_box((rx_b, 0.69, 1.69), (0.42, 0.08, 2.29), "timber", bevel=0.008)
    mb.add_box((rx_b, 1.91, 1.69), (0.42, 0.08, 2.29), "timber", bevel=0.008)
    mb.add_box((rx_b, 1.30, 2.80), (0.42, 1.136, 0.10), "timber", bevel=0.008)
    # Heavy Open Plank-and-Iron Boiler House Door (hinged at X=-5.34, Y=+1.93, swung outward +74 deg against +Y wall, clear of stone water-table & stairs!)
    dw_b = 1.20; dh_b = 2.22
    ang_b = math.radians(74.0)
    dx_b = -5.34 + (dw_b * 0.5) * math.cos(ang_b); dy_b = 1.93 + (dw_b * 0.5) * math.sin(ang_b)
    mb.add_box((dx_b, dy_b, flz + dh_b * 0.5), (dw_b, 0.08, dh_b), "timber", rot_deg=(0, 0, 74.0), bevel=0.008)
    for hz_b in (flz + 0.42, flz + 1.82):
        mb.add_box((-5.34 + 0.36 * math.cos(ang_b), 1.93 + 0.36 * math.sin(ang_b), hz_b), (0.72, 0.10, 0.085), "forge_iron", rot_deg=(0, 0, 74.0))
        mb.add_cylinder((-5.34, 1.93, hz_b - 0.07), (-5.34, 1.93, hz_b + 0.07), 0.024, 0.024, 10, "forge_iron")

    # Clean 3-Step Granite & Heavy Oak Exterior Alley Staircase stepping cleanly down from Boiler House Doorway (Z=0.54 -> 0.00)!
    # Extends X in [-5.40, -4.52], Y in [+0.62, +1.98] -> leaves 1.32m clear paved walkway to Main Hall (-3.20)!
    for st_i, (st_x, st_z) in enumerate([(-5.26, 0.52), (-4.96, 0.35), (-4.66, 0.18)]):
        mb.add_box((st_x, 1.30, st_z * 0.5), (0.30, 1.36, st_z), "stone", bevel=0.014)
        mb.add_box((st_x, 1.30, st_z + 0.015), (0.32, 1.40, 0.045), "timber_light", bevel=0.006)
        mb.add_box((st_x + 0.145, 1.30, st_z + 0.036), (0.03, 1.40, 0.012), "forge_iron")  # iron anti-slip nosing!
    # Forged iron pipe handrail along the -Y side of the Boiler House exterior stairs
    mb.add_cylinder((-5.32, 0.64, 0.54), (-5.32, 0.64, 1.36), 0.022, 0.022, 10, "forge_iron")
    mb.add_cylinder((-4.60, 0.64, 0.00), (-4.60, 0.64, 0.92), 0.022, 0.022, 10, "forge_iron")
    mb.add_beam((-5.34, 0.64, 1.36), (-4.58, 0.64, 0.92), 0.042, 0.042, "forge_iron", bevel=0.004)
    # Paved flagstone alley breezeway pad between Boiler House & Main Hall (Z = 0.00..0.04)
    mb.add_box((-4.30, 0.45, 0.02), (2.25, 6.20, 0.04), "floor")

    # Left (-X) gable wall strictly between front/back brick walls (yb0..yb1) with 2 zero-Z-fight recessed mullion windows
    lx = x0 + wt * 0.5
    mb.add_box((lx, 0.5 * (yb0 + 0.85), bh_cz), (wt, 0.85 - yb0, bh_h), "brick")
    mb.add_box((lx, 2.40,  bh_cz), (wt, 0.90, bh_h), "brick")
    mb.add_box((lx, 0.5 * (3.95 + yb1), bh_cz), (wt, yb1 - 3.95, bh_h), "brick")
    for wy in (1.40, 3.40):
        mb.add_box((lx, wy, 1.31), (wt, 1.096, 0.34), "brick")   # Z = 1.14..1.48
        mb.add_box((lx, wy, 3.785), (wt, 1.096, 0.93), "brick")  # Z = 3.32..4.25
        mb.add_factory_window((lx, wy, 2.40), 1.096, 1.84, wt, "X", cols=3, rows=4)

    # Stepped brick gables + stone coping caps + oculus + v3.2 Slate Roof
    mb.add_gable_prism(x0 + 0.19, yc, eave_bh, 0.38, d + 0.08, 1.56, "X", "brick")
    mb.add_gable_prism(x1 - 0.19, yc, eave_bh, 0.38, d + 0.08, 1.56, "X", "brick")
    for gx in (x0 + 0.19, x1 - 0.19):
        mb.add_beam((gx, y0 - 0.06, eave_bh - 0.02), (gx, yc, eave_bh + 1.60), 0.46, 0.12, "stone", bevel=0.015)
        mb.add_beam((gx, y1 + 0.06, eave_bh - 0.02), (gx, yc, eave_bh + 1.60), 0.46, 0.12, "stone", bevel=0.015)
        mb.add_box((gx, yc, eave_bh + 1.64), (0.48, 0.38, 0.14), "stone", bevel=0.016)
    for py in (y0 + 0.12, y1 - 0.12):
        mb.add_box((x0 + 0.16, py, 2.68), (0.44, 0.32, 3.25), "brick_dark")
        mb.add_box((x0 + 0.16, py, eave_bh + 0.06), (0.52, 0.40, 0.14), "stone", bevel=0.015)
    mb.add_torus_ring((x0 - 0.02, yc, eave_bh + 0.62), "X", 0.34, 0.075, 20, 8, "brick_dark")
    mb.add_cylinder((x0 - 0.02, yc, eave_bh + 0.62), (x0 + 0.16, yc, eave_bh + 0.62), 0.28, 0.28, 18, "forge_iron")
    for lz in (-0.16, -0.05, 0.06, 0.17):
        mb.add_box((x0 - 0.04, yc, eave_bh + 0.62 + lz), (0.05, 0.48, 0.045), "timber", rot_deg=(0, 22, 0))

    mb.add_sloped_roof_plane((x0 + 0.32, y0 - 0.28, eave_bh - 0.12), (x1 - 0.32, y0 - 0.28, eave_bh - 0.12),
                             (x1 - 0.32, yc, eave_bh + 1.40), (x0 + 0.32, yc, eave_bh + 1.40), 0.14, "slate", "timber")
    mb.add_sloped_roof_plane((x1 - 0.32, y1 + 0.28, eave_bh - 0.12), (x0 + 0.32, y1 + 0.28, eave_bh - 0.12),
                             (x0 + 0.32, yc, eave_bh + 1.40), (x1 - 0.32, yc, eave_bh + 1.40), 0.14, "slate", "timber")
    mb.add_box((xc, yc, eave_bh + 1.50), (w - 0.45, 0.24, 0.16), "forge_iron", bevel=0.015)
    mb.add_cylinder((x0 + 1.45, yc, eave_bh + 1.32), (x0 + 1.45, yc, eave_bh + 2.22), 0.13, 0.13, 16, "forge_iron")
    mb.add_cylinder((x0 + 1.45, yc, eave_bh + 2.22), (x0 + 1.45, yc, eave_bh + 2.38), 0.23, 0.04, 16, "forge_iron")

    # --- RAISED CLEAR-SPAN BOILER LEAN-TO SHELTER ---
    mb.add_box((xc, -1.60, 0.05), (4.45, 3.15, 0.10), "stone", bevel=0.018)
    for px in (-9.70, -5.70):
        mb.add_box((px, -3.05, 0.16), (0.38, 0.38, 0.32), "stone", bevel=0.018)
        mb.add_box((px, -3.05, 0.38), (0.27, 0.27, 0.16), "forge_iron", bevel=0.01)
        mb.add_box((px, -3.05, 1.82), (0.22, 0.22, 3.00), "timber", bevel=0.012)
        if px < -7.0:
            mb.add_beam((px, -3.05, 2.60), (px + 0.78, -3.05, 3.30), 0.14, 0.16, "timber")
        else:
            mb.add_beam((px, -3.05, 2.60), (px - 0.78, -3.05, 3.30), 0.14, 0.16, "timber")
        mb.add_beam((px, -3.05, 2.66), (px, -2.30, 3.45), 0.12, 0.14, "timber")
        mb.add_box((px, -3.05, 3.34), (0.28, 0.28, 0.14), "forge_iron")
    mb.add_box((xc, -3.05, 3.38), (4.50, 0.24, 0.26), "timber", bevel=0.012)
    mb.add_box((xc, -0.08, 4.18), (4.50, 0.18, 0.22), "timber", bevel=0.01)
    for i in range(9):
        rx = -9.80 + i * (4.20 / 8.0)
        mb.add_beam((rx, 0.0, 4.22), (rx, -3.38, 3.28), 0.11, 0.16, "timber")
    mb.add_sloped_roof_plane((-10.05, -3.45, 3.36), (-5.35, -3.45, 3.36),
                             (-5.35, 0.02, 4.30), (-10.05, 0.02, 4.30), 0.11, "slate", "timber")
    mb.add_cylinder((-7.70, -1.65, 2.84), (-7.70, -1.65, 5.15), 0.11, 0.11, 18, "forge_iron")
    mb.add_bolted_pipe_flange((-7.70, -1.65, 2.92), "Z", 0.11, 0.17, 0.05, 6)
    mb.add_cylinder((-7.70, -1.65, 3.78), (-7.70, -1.65, 3.96), 0.22, 0.14, 18, "forge_iron")
    mb.add_cylinder((-7.70, -1.65, 5.15), (-7.70, -1.65, 5.32), 0.21, 0.04, 18, "forge_iron")

    # Vintage Brass Caged Bulkhead Wall Sconce beside new Boiler House doorway (X=-5.38, Y=+0.36, Z=2.36) illuminating stairs & alley!
    mb.add_box((-5.39, 0.36, 2.36), (0.04, 0.22, 0.30), "forge_iron", bevel=0.008)  # cast-iron wall backplate
    mb.add_cylinder((-5.38, 0.36, 2.36), (-5.26, 0.36, 2.36), 0.085, 0.072, 16, "lamp_bulb")  # glowing frosted glass dome
    mb.add_torus_ring((-5.34, 0.36, 2.36), "X", 0.095, 0.014, 16, 8, "brass")  # brass bulkhead bezel
    mb.add_torus_ring((-5.27, 0.36, 2.36), "X", 0.082, 0.008, 16, 6, "brass")  # brass wire guard ring

    # --- FLUSH-ANCHORED OVERHEAD STEAM PIPING WITH TRUE SWEPT 90-DEG ELBOWS (ZERO BLUNT JOINTS!) ---
    # 1. Boiler rear steam intake: TRUE SWEPT 90-deg cast-iron elbow + beaded union flanges plunging STRAIGHT into boiler drum (Z=1.82)!
    bp_s, bp_e = add_pipe_elbow_90(mb, (-6.80, -1.65, 2.48), (0, -1, 0), (0, 0, -1), 0.11, 0.22, "forge_iron", bend_segs=10, ring_segs=18)
    mb.add_cylinder((-6.80, 0.38, 2.48), bp_s, 0.11, 0.11, 18, "forge_iron")
    mb.add_cylinder((-6.80, -1.65, 1.82), bp_e, 0.11, 0.11, 18, "forge_iron")
    add_pipe_saddle_flange(mb, (-6.80, -1.65, 2.02), "Z", 0.11, mat_key="forge_iron", n_bolts=8)  # bolted boiler-shell saddle flange!
    add_pipe_saddle_flange(mb, (-6.80, -0.02, 2.48), "Y", 0.11, mat_key="forge_iron", n_bolts=8)  # flush exterior brick wall thimble!
    mb.add_bolted_pipe_flange((-6.80, -0.82, 2.48), "Y", 0.11, 0.17, 0.06, 6)
    # 2. Main Alley Overhead Steam Delivery Pipe (Z=3.38m cleanly above 3.03m doorway lintel top — ZERO flange/bracket overlap!)
    # Runs CONTINUOUSLY from inside Boiler House (-5.78) through BOTH walls into Main Hall (-2.80) with flush masonry wall-thimbles!
    mb.add_cylinder((-5.78, 1.15, 3.38), (-2.80, 1.15, 3.38), 0.19, 0.19, 22, "forge_iron")
    mb.add_bolted_pipe_flange((-5.38, 1.15, 3.38), "X", 0.19, 0.28, 0.07, 8)  # flush on Boiler House +X exterior brick (Z>=3.10 > lintel 3.03)!
    mb.add_bolted_pipe_flange((-4.30, 1.15, 3.38), "X", 0.19, 0.26, 0.07, 8)  # mid-span coupling flange!
    mb.add_bolted_pipe_flange((-3.22, 1.15, 3.38), "X", 0.19, 0.28, 0.07, 8)  # flush on Main Hall -X exterior brick!
    # Clean forged-iron wall support knee brackets firmly bolted into brick faces at X=-5.40 & X=-3.20 (strictly above stone lintel!)
    mb.add_beam((-5.42, 1.15, 3.08), (-4.95, 1.15, 3.32), 0.08, 0.08, "forge_iron")
    mb.add_beam((-3.18, 1.15, 2.86), (-3.72, 1.15, 3.32), 0.08, 0.08, "forge_iron")

    # --- SEALED 11.5m IRON-BANDED BRICK CHIMNEY + FULL MASONRY FLUE BRIDGE ---
    chx, chy = -4.10, 4.00
    mb.add_box((chx, chy, 0.56), (2.16, 2.12, 1.12), "stone", bevel=0.024)
    mb.add_box((chx, chy, 1.18), (2.26, 2.22, 0.12), "stone", bevel=0.018)
    mb.add_box((-4.28, chy, 2.15), (2.36, 1.52, 1.88), "brick", bevel=0.015)
    mb.add_box((-4.28, chy, 3.14), (2.42, 1.64, 0.12), "stone", bevel=0.015)
    mb.add_box((chx, chy, 2.38), (1.76, 1.76, 2.28), "brick", bevel=0.02)
    mb.add_box((chx, chy, 3.58), (1.88, 1.88, 0.14), "brick_dark", bevel=0.016)
    mb.add_cylinder((chx, chy, 3.60), (chx, chy, 11.50), 0.76, 0.50, 28, "brick", cap_ends=True)
    for bz in (4.55, 5.85, 7.15, 8.45, 9.75, 10.75):
        t = (bz - 3.60) / (11.50 - 3.60)
        br = 0.76 + (0.50 - 0.76) * t + 0.032
        mb.add_cylinder((chx, chy, bz - 0.065), (chx, chy, bz + 0.065), br, br, 28, "forge_iron")
        for sy in (-1, +1):
            mb.add_box((chx, chy + sy * (br + 0.04), bz), (0.16, 0.09, 0.14), "forge_iron", bevel=0.008)
            mb.add_cylinder((chx - 0.11, chy + sy * (br + 0.05), bz), (chx + 0.11, chy + sy * (br + 0.05), bz), 0.020, 0.020, 6, "steel")
    mb.add_cylinder((chx, chy, 10.98), (chx, chy, 11.20), 0.54, 0.62, 28, "brick_dark")
    mb.add_cylinder((chx, chy, 11.20), (chx, chy, 11.48), 0.64, 0.64, 28, "brick")
    mb.add_cylinder((chx, chy, 11.48), (chx, chy, 11.60), 0.66, 0.60, 28, "stone")

    # Populate walkable Boiler House Maintenance & Utility Storage Room + collect 4K Meshy Pressure Gauge mount coords!
    gauge_mounts = build_hero_maintenance_room(mb)
    return mb.finalize(col), gauge_mounts


# ---------------------------------------------------------------------------
# 2. Center: Walkable Main Mechanical Workshop Hall (Zero Window/Pilaster Clipping!)
# ---------------------------------------------------------------------------
def build_main_workshop_hall(mats: dict) -> bpy.types.Object:
    col = get_collection("04_Arch_MainHall")
    mb = MeshBuilder("SM_SW_MainWorkshopHall", mats)

    x0, x1 = -3.20, +6.60
    y0, y1 = -2.60, +5.40
    xc, yc = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    w, d = x1 - x0, y1 - y0
    wt = 0.38
    eave_z = 4.35
    peak_h = 2.55

    mb.add_box((xc, yc, 0.06), (w + 0.24, d + 0.24, 0.12), "floor")
    mb.add_box((0.10, y0 - 0.24, 0.055), (3.92, 0.52, 0.11), "stone", bevel=0.02)

    # Front (-Y) Wall (ZERO Z-fighting window opening X=[3.55..5.25], Z=[1.32..3.38])
    fy = y0 + wt * 0.5
    mb.add_box((-2.425, fy, 0.54), (1.55, wt + 0.08, 1.08), "stone", bevel=0.015)
    mb.add_box((-2.425, fy, 1.12), (1.59, wt + 0.14, 0.08), "stone", bevel=0.012)
    mb.add_box((-2.425, fy, 2.755), (1.55, wt, 3.19), "brick")

    mb.add_box((4.225, fy, 0.54), (4.75, wt + 0.08, 1.08), "stone", bevel=0.015)
    mb.add_box((4.225, fy, 1.12), (4.79, wt + 0.14, 0.08), "stone", bevel=0.012)
    mb.add_box((2.70, fy, 2.755), (1.70, wt, 3.19), "brick")
    mb.add_box((5.925, fy, 2.755), (1.35, wt, 3.19), "brick")
    mb.add_box((4.40, fy, 1.24), (1.696, wt, 0.16), "brick")    # Z=1.16..1.32
    mb.add_box((4.40, fy, 3.865), (1.696, wt, 0.97), "brick")   # Z=3.38..4.35
    mb.add_factory_window((4.40, fy, 2.35), 1.696, 2.06, wt, "Y", cols=4, rows=4)

    mb.add_box((-1.65, fy, 1.98), (0.24, 0.42, 3.72), "timber", bevel=0.012)
    mb.add_box((+1.85, fy, 1.98), (0.24, 0.42, 3.72), "timber", bevel=0.012)
    mb.add_box((+0.10, fy, 3.66), (3.76, 0.44, 0.26), "timber", bevel=0.012)
    mb.add_box((xc, fy, eave_z - 0.12), (w + 0.18, 0.44, 0.26), "timber", bevel=0.012)
    for tx in (-0.80, +0.10, +1.00):
        mb.add_box((tx, fy, 4.02), (0.10, 0.16, 0.52), "timber")

    # Wide-Open Barn Double Timber Doors (ZERO prop clipping in swing arc!)
    for side, hinge_x, swing_deg in [(-1, -1.62, -130.0), (+1, +1.82, +126.0)]:
        dw = 1.68; dh = 3.44; dt = 0.09
        ang = math.radians(swing_deg); dir_x = -side
        cx_d = hinge_x + dir_x * (dw * 0.5) * math.cos(ang)
        cy_d = (y0 - 0.04) + dir_x * (dw * 0.5) * math.sin(ang)
        mb.add_box((cx_d, cy_d, 0.14 + dh * 0.5), (dw, dt, dh), "timber", rot_deg=(0, 0, swing_deg), bevel=0.008)
        ux, uy = dir_x * math.cos(ang), dir_x * math.sin(ang)
        nx, ny = -uy * side, ux * side
        for rz in (0.42, 1.84, 3.30):
            mb.add_box((cx_d + nx * 0.055, cy_d + ny * 0.055, rz), (dw - 0.06, 0.05, 0.18), "timber_light", rot_deg=(0, 0, swing_deg))
        for hz in (0.68, 2.98):
            mb.add_box((hinge_x + ux * 0.52 + nx * 0.065, (y0 - 0.04) + uy * 0.52 + ny * 0.065, hz), (1.02, 0.032, 0.11), "forge_iron", rot_deg=(0, 0, swing_deg), bevel=0.005)
            mb.add_cylinder((hinge_x, y0 - 0.04, hz - 0.10), (hinge_x, y0 - 0.04, hz + 0.10), 0.032, 0.032, 10, "forge_iron")

    # Back (+Y) Wall — 3 Tall Sunlit Factory Windows (ZERO Z-fighting openings Z=[1.32..3.98])
    by = y1 - wt * 0.5
    mb.add_box((xc, by, 0.54), (w + 0.08, wt + 0.08, 1.08), "stone", bevel=0.015)
    mb.add_box((xc, by, 1.12), (w + 0.14, wt + 0.14, 0.08), "stone", bevel=0.012)
    win_xs = [-0.80, +1.85, +4.45]; ww = 1.66
    edges_x = [x0]
    for wx in win_xs: edges_x.extend([wx - ww * 0.5, wx + ww * 0.5])
    edges_x.append(x1)
    for i in range(0, len(edges_x), 2):
        xa, xb = edges_x[i], edges_x[i + 1]
        mb.add_box((0.5 * (xa + xb), by, 2.755), (xb - xa, wt, 3.19), "brick")
    for wx in win_xs:
        mb.add_box((wx, by, 1.24), (ww - 0.004, wt, 0.16), "brick")    # Z=1.16..1.32
        mb.add_box((wx, by, 4.165), (ww - 0.004, wt, 0.37), "brick")   # Z=3.98..4.35
        mb.add_factory_window((wx, by, 2.65), ww - 0.004, 2.66, wt, "Y", cols=4, rows=5)

    # Left (-X) Wall — trimmed strictly BETWEEN front/back plinths & brick walls (ZERO corner Z-fighting!)
    lx = x0 + wt * 0.5
    yp0 = y0 + wt + 0.042; yp1 = y1 - wt - 0.042
    yw0 = y0 + wt + 0.072; yw1 = y1 - wt - 0.072
    yb0 = y0 + wt + 0.002; yb1 = y1 - wt - 0.002
    mb.add_box((lx, 0.5 * (yp0 + yp1), 0.54), (wt + 0.08, yp1 - yp0, 1.08), "stone", bevel=0.015)
    mb.add_box((lx, 0.5 * (yw0 + yw1), 1.12), (wt + 0.14, yw1 - yw0, 0.08), "stone", bevel=0.012)
    mb.add_box((lx, 0.5 * (yb0 + yb1), 2.755), (wt, yb1 - yb0, 3.19), "brick")
    for py in (y0 + 0.16, -0.28, 2.72, y1 - 0.16):
        mb.add_box((x0 - 0.02, py, 2.20), (0.24, 0.24, 4.30), "timber", bevel=0.01)
        mb.add_box((x0 + wt + 0.08, py, 2.24), (0.22, 0.22, 4.24), "timber", bevel=0.01)

    # Right (+X) Wall — trimmed cleanly between front/back walls + ZERO Z-fighting Clerestory Window (Y=[1.70..4.50], Z=[2.28..3.86])!
    rx = x1 - wt * 0.5
    mb.add_box((rx, 0.5 * (yp0 + -1.50), 0.54), (wt + 0.08, -1.50 - yp0, 1.08), "stone", bevel=0.015)
    mb.add_box((rx, 0.5 * (0.10 + yp1), 0.54), (wt + 0.08, yp1 - 0.10, 1.08), "stone", bevel=0.015)
    mb.add_box((rx, 0.5 * (0.10 + yw1), 1.12), (wt + 0.14, yw1 - 0.10, 0.08), "stone", bevel=0.012)
    mb.add_box((rx, -0.70, 0.36), (wt + 0.08, 1.596, 0.72), "stone", bevel=0.012)
    mb.add_box((rx, 0.5 * (yb0 + -1.50), 2.755), (wt, -1.50 - yb0, 3.19), "brick")
    mb.add_box((rx, -0.70, 3.635), (wt, 1.596, 1.43), "brick")
    mb.add_box((rx, +0.90, 2.755), (wt, 1.60, 3.19), "brick")
    mb.add_box((rx, 0.5 * (4.50 + yb1), 2.755), (wt, yb1 - 4.50, 3.19), "brick")
    mb.add_box((rx, +3.10, 1.72), (wt, 2.796, 1.12), "brick")     # Z=1.16..2.28
    mb.add_box((rx, +3.10, 4.105), (wt, 2.796, 0.49), "brick")    # Z=3.86..4.35
    mb.add_factory_window((rx, +3.10, 3.07), 2.796, 1.58, wt, "X", cols=6, rows=3)

    mb.add_box((rx, -1.50, 1.80), (0.44, 0.16, 2.18), "timber", bevel=0.01)
    mb.add_box((rx, +0.10, 1.80), (0.44, 0.16, 2.18), "timber", bevel=0.01)
    mb.add_box((rx, -0.70, 2.94), (0.44, 1.80, 0.18), "timber", bevel=0.01)
    for sx, top_z in [(6.07, 0.57), (5.77, 0.42), (5.47, 0.27)]:
        mb.add_box((sx, -0.70, top_z - 0.03), (0.30, 1.56, 0.06), "timber_light", bevel=0.006)
        mb.add_box((sx - 0.135, -0.70, top_z - 0.002), (0.035, 1.56, 0.012), "forge_iron")
        mb.add_box((sx + 0.12, -0.70, 0.5 * (0.12 + top_z - 0.06)), (0.04, 1.52, top_z - 0.18), "timber")
    for sy_str in (-1.48, +0.08):
        mb.add_beam((5.32, sy_str, 0.16), (6.22, sy_str, 0.66), 0.08, 0.22, "timber")
    for py in (y0 + 0.16, 0.28, 1.48, 4.72, y1 - 0.16):
        mb.add_box((x1 - wt - 0.08, py, 2.24), (0.22, 0.22, 4.24), "timber", bevel=0.01)

    # Gables (AAA Monumental Exposed Victorian Truss + Louver Vent + Purlin Tails + Knee Braces + Front Hoist Beam!)
    build_detailed_workshop_gable(mb, x0, x1, y0, -1.0, eave_z, peak_h, ruined=False, has_hoist=True)
    build_detailed_workshop_gable(mb, x0, x1, y1, +1.0, eave_z, peak_h, ruined=False, has_hoist=False)

    for ty in (y0 + 0.45, 0.05, 2.75, y1 - 0.45):
        mb.add_box((xc, ty, eave_z), (w - 0.25, 0.24, 0.28), "timber", bevel=0.012)
        mb.add_box((xc, ty, eave_z + peak_h * 0.5), (0.22, 0.22, peak_h - 0.10), "timber", bevel=0.01)
        mb.add_beam((x0 + 0.15, ty, eave_z + 0.08), (xc, ty, eave_z + peak_h - 0.08), 0.20, 0.24, "timber")
        mb.add_beam((x1 - 0.15, ty, eave_z + 0.08), (xc, ty, eave_z + peak_h - 0.08), 0.20, 0.24, "timber")
        mb.add_beam((xc, ty, eave_z + 0.20), (xc - 2.35, ty, eave_z + 1.28), 0.15, 0.18, "timber")
        mb.add_beam((xc, ty, eave_z + 0.20), (xc + 2.35, ty, eave_z + 1.28), 0.15, 0.18, "timber")
        mb.add_beam((x0 + 0.35, ty, eave_z - 0.95), (x0 + 1.35, ty, eave_z - 0.05), 0.16, 0.18, "timber")
        mb.add_beam((x1 - 0.35, ty, eave_z - 0.95), (x1 - 1.35, ty, eave_z - 0.05), 0.16, 0.18, "timber")
        mb.add_box((xc, ty, eave_z + 0.10), (0.38, 0.29, 0.42), "forge_iron", bevel=0.008)
        for bz in (-0.10, +0.10):
            mb.add_cylinder((xc - 0.11, ty - 0.17, eave_z + 0.10 + bz), (xc - 0.11, ty + 0.17, eave_z + 0.10 + bz), 0.018, 0.018, 6, "steel")
            mb.add_cylinder((xc + 0.11, ty - 0.17, eave_z + 0.10 + bz), (xc + 0.11, ty + 0.17, eave_z + 0.10 + bz), 0.018, 0.018, 6, "steel")

    for px, pz in [(xc, eave_z + peak_h - 0.06), (xc - 2.35, eave_z + 1.28), (xc + 2.35, eave_z + 1.28), (x0 + 0.13, eave_z + 0.09), (x1 - 0.13, eave_z + 0.09)]:
        mb.add_box((px, yc, pz), (0.18, d + 0.95, 0.20), "timber", bevel=0.01)

    ov_y = 0.52; ov_x = 0.48; eave_drop = ov_x * (peak_h / (w * 0.5))
    mb.add_sloped_roof_plane((x0 - ov_x, y0 - ov_y, eave_z - eave_drop), (x0 - ov_x, y1 + ov_y, eave_z - eave_drop),
                             (xc, y1 + ov_y, eave_z + peak_h), (xc, y0 - ov_y, eave_z + peak_h), 0.16, "slate", "timber")
    mb.add_sloped_roof_plane((x1 + ov_x, y1 + ov_y, eave_z - eave_drop), (x1 + ov_x, y0 - ov_y, eave_z - eave_drop),
                             (xc, y0 - ov_y, eave_z + peak_h), (xc, y1 + ov_y, eave_z + peak_h), 0.16, "slate", "timber")
    mb.add_box((xc, yc, eave_z + peak_h + 0.16), (0.28, d + 2 * ov_y + 0.04, 0.16), "forge_iron", bevel=0.015)

    mw = 2.40; md = 4.90; mz0 = eave_z + peak_h - 0.55; mz1 = eave_z + peak_h + 0.72
    mb.add_box((xc, yc - md * 0.5 + 0.12, 0.5 * (mz0 + mz1)), (mw, 0.22, mz1 - mz0), "timber")
    mb.add_box((xc, yc + md * 0.5 - 0.12, 0.5 * (mz0 + mz1)), (mw, 0.22, mz1 - mz0), "timber")
    for side in (-1, +1):
        lx_m = xc + side * (mw * 0.5 - 0.10)
        for py in (yc - md * 0.5 + 0.15, yc - 0.85, yc + 0.85, yc + md * 0.5 - 0.15):
            mb.add_box((lx_m, py, 0.5 * (mz0 + mz1)), (0.16, 0.16, mz1 - mz0), "timber")
        for lz in (mz0 + 0.28, mz0 + 0.52, mz0 + 0.76, mz0 + 1.00):
            mb.add_box((lx_m, yc, lz), (0.10, md - 0.30, 0.08), "timber_light", rot_deg=(0, side * 28.0, 0))
    mb.add_gable_prism(xc, yc - md * 0.5 + 0.12, mz1, mw, 0.22, 0.56, "Y", "timber_light")
    mb.add_gable_prism(xc, yc + md * 0.5 - 0.12, mz1, mw, 0.22, 0.56, "Y", "timber_light")
    # Crisp exposed king-post trim + bargeboards + ridge purlin tails on Clerestory Roof Monitor!
    for my_g, msgn in [(yc - md * 0.5, -1.0), (yc + md * 0.5, +1.0)]:
        mb.add_box((xc, my_g + msgn * 0.02, mz1), (mw + 0.16, 0.14, 0.12), "timber", bevel=0.008)
        mb.add_box((xc, my_g + msgn * 0.02, mz1 + 0.28), (0.14, 0.14, 0.52), "timber", bevel=0.006, uv_rot90=True)
        mb.add_beam((xc - mw * 0.5 - 0.22, my_g + msgn * 0.22, mz1 - 0.10), (xc, my_g + msgn * 0.22, mz1 + 0.54), 0.08, 0.14, "timber")
        mb.add_beam((xc + mw * 0.5 + 0.22, my_g + msgn * 0.22, mz1 - 0.10), (xc, my_g + msgn * 0.22, mz1 + 0.54), 0.08, 0.14, "timber")
    mb.add_box((xc, yc, mz1 + 0.44), (0.14, md + 0.72, 0.16), "timber", bevel=0.008)
    mb.add_sloped_roof_plane((xc - mw * 0.5 - 0.28, yc - md * 0.5 - 0.28, mz1 - 0.12), (xc - mw * 0.5 - 0.28, yc + md * 0.5 + 0.28, mz1 - 0.12),
                             (xc, yc + md * 0.5 + 0.28, mz1 + 0.56), (xc, yc - md * 0.5 - 0.28, mz1 + 0.56), 0.12, "slate", "timber")
    mb.add_sloped_roof_plane((xc + mw * 0.5 + 0.28, yc + md * 0.5 + 0.28, mz1 - 0.12), (xc + mw * 0.5 + 0.28, yc - md * 0.5 - 0.28, mz1 - 0.12),
                             (xc, yc - md * 0.5 - 0.28, mz1 + 0.56), (xc, yc + md * 0.5 + 0.28, mz1 + 0.56), 0.12, "slate", "timber")
    for sy in (-0.35, +3.05):
        sx = xc + 1.25
        mb.add_cylinder((sx, sy, eave_z + 1.65), (sx, sy, eave_z + 3.45), 0.19, 0.17, 20, "forge_iron")
        mb.add_cylinder((sx, sy, eave_z + 3.45), (sx, sy, eave_z + 3.68), 0.30, 0.06, 20, "forge_iron")
        mb.add_bolted_pipe_flange((sx, sy, eave_z + 2.55), "Z", 0.18, 0.24, 0.06, 6)

    return mb.finalize(col)


# ---------------------------------------------------------------------------
# 3. Right Wing: Loading Porch + Wedge Ramp
# ---------------------------------------------------------------------------
def build_loading_porch(mats: dict) -> bpy.types.Object:
    col = get_collection("05_Arch_LoadingPorch")
    mb = MeshBuilder("SM_SW_LoadingPorch", mats)
    x0, x1 = +6.60, +10.20; y0, y1 = -2.50, +4.90
    xc, yc = 0.5 * (x0 + x1), 0.5 * (y0 + y1); deck_z = 0.72

    for px in (6.80, 8.40, 10.02):
        for py in (-2.32, +0.05, +2.45, +4.72):
            mb.add_box((px, py, 0.31), (0.40, 0.40, 0.62), "stone", bevel=0.018)
    mb.add_box((xc, y0 + 0.12, deck_z - 0.16), (x1 - x0, 0.22, 0.22), "timber", bevel=0.01)
    mb.add_box((xc, y1 - 0.12, deck_z - 0.16), (x1 - x0, 0.22, 0.22), "timber", bevel=0.01)
    mb.add_box((x1 - 0.12, yc, deck_z - 0.16), (0.22, y1 - y0, 0.22), "timber", bevel=0.01)
    n_planks = 28; pw = (y1 - y0) / n_planks
    for i in range(n_planks):
        p_mat = "fine_wood" if i in (4, 13, 21) else "timber_light"
        mb.add_box((xc, y0 + (i + 0.5) * pw, deck_z - 0.03), (x1 - x0 + 0.06, pw - 0.018, 0.06),
                   p_mat, bevel=0.006, uv_rot90=(p_mat == "fine_wood"), plank_uv_idx=i)
    # Forged-iron rim corner straps on exposed porch deck corners
    for cy_c in (y0 + 0.06, y1 - 0.06):
        mb.add_box((x1 + 0.01, cy_c, deck_z - 0.16), (0.04, 0.24, 0.24), "forge_iron", bevel=0.004)

    post_ys = [-2.32, +0.05, +2.45, +4.72]
    for idx, py in enumerate(post_ys):
        mb.add_box((10.02, py, deck_z + 0.08), (0.25, 0.25, 0.14), "forge_iron", bevel=0.008)
        mb.add_box((10.02, py, deck_z + 1.36), (0.20, 0.20, 2.72), "timber", bevel=0.01)
        if idx < len(post_ys) - 1: mb.add_beam((10.02, py, deck_z + 2.12), (10.02, py + 0.58, deck_z + 2.68), 0.12, 0.14, "timber")
        if idx > 0:                mb.add_beam((10.02, py, deck_z + 2.12), (10.02, py - 0.58, deck_z + 2.68), 0.12, 0.14, "timber")
        mb.add_beam((10.02, py, deck_z + 2.15), (9.42, py, deck_z + 2.76), 0.12, 0.14, "timber")
    mb.add_box((10.02, yc, deck_z + 2.76), (0.22, y1 - y0 + 0.40, 0.24), "timber", bevel=0.01)

    mb.add_box((xc, y1 - 0.10, deck_z + 0.92), (x1 - x0, 0.10, 0.10), "timber", bevel=0.006)
    mb.add_box((xc, y1 - 0.10, deck_z + 0.48), (x1 - x0, 0.08, 0.08), "timber")
    for py_mid in (1.25, 3.60):
        mb.add_box((10.02, py_mid, deck_z + 0.92), (0.10, 2.25, 0.10), "timber", bevel=0.006)
        mb.add_box((10.02, py_mid, deck_z + 0.48), (0.08, 2.25, 0.08), "timber")
        for sub in (-0.75, 0.0, +0.75): mb.add_box((10.02, py_mid + sub, deck_z + 0.46), (0.07, 0.07, 0.88), "timber")

    for i in range(11):
        ry = y0 - 0.35 + i * ((y1 - y0 + 0.70) / 10.0)
        mb.add_beam((6.55, ry, 4.30), (10.65, ry, 3.24), 0.11, 0.15, "timber")
    mb.add_sloped_roof_plane((10.72, y1 + 0.42, 3.30), (10.72, y0 - 0.42, 3.30),
                             (6.55, y0 - 0.42, 4.38), (6.55, y1 + 0.42, 4.38), 0.13, "slate", "timber")

    for s in range(4):
        sh = 0.18 * (s + 1); sy = -3.60 + s * 0.30
        mb.add_box((7.52, sy, sh - 0.04), (1.56, 0.32, 0.08), "timber_light", bevel=0.006, plank_uv_idx=s)
        mb.add_box((7.52, sy - 0.15, sh - 0.002), (1.56, 0.032, 0.014), "forge_iron")
        mb.add_box((7.52, sy + 0.12, sh * 0.5), (1.52, 0.06, sh), "timber")
    mb.add_beam((6.76, -3.72, 0.08), (6.76, -2.50, 0.70), 0.10, 0.20, "timber")
    mb.add_beam((8.28, -3.72, 0.08), (8.28, -2.50, 0.70), 0.10, 0.20, "timber")

    build_detailed_loading_porch_ramp(mb, 8.42, 10.16, -5.45, -2.50, 0.0, deck_z, ruined=False)
    return mb.finalize(col)


# ---------------------------------------------------------------------------
# 4. Hero Interior Forge, Drop-Hammer Piping, Back-Bay Line-Shaft, Gunsmith Bench & Ceiling-Anchored Lamps
# ---------------------------------------------------------------------------
def build_interior_forge_and_machinery_kit(mats: dict) -> tuple[bpy.types.Object, list[dict], tuple[float, float, float]]:
    col = get_collection("06_Interior_MachineryAndForge")
    mb = MeshBuilder("SM_SW_InteriorForgeAndDriveKit", mats)
    flz = 0.12

    # A. Hero Forging Hearth + Axis-Aligned Riveted Sheet-Iron Hood + 195 Sculpted Coals + Spiral-Volute Blower + Zero-Clip Billet Stand
    build_hero_forge_hearth(mb, flz=flz)

    # B. Left-Wall Steam Drop-Hammer Shock Pad + FLUSH Forged Broadsword Blank + Tongs + Swept Steam Elbow + 4K Meshy Gauge Mount!
    hx, hy = -2.02, +1.15
    mb.add_box((hx, hy, flz + 0.06), (1.24, 2.54, 0.12), "timber", bevel=0.012)
    mb.add_box((hx, hy, flz + 0.125), (1.14, 2.44, 0.03), "forge_iron", bevel=0.006)
    # Image 2 FIX: Hand-forged broadsword blank + blacksmith tongs seated 0.00mm FLUSH on exact measured anvil face Z=1.055m!
    add_forged_broadsword_blank_on_anvil(mb, hx, hy, z_anvil=1.055)
    # Swept 90-deg cast-iron elbow entering Drop-Hammer top steam dome from -X wall thimble (Z=3.38 -> vertical drop to Z=3.06!)
    add_pipe_saddle_flange(mb, (-2.80, hy, 3.38), "X", 0.14, mat_key="forge_iron", n_bolts=8)
    dh_s, dh_e = add_pipe_elbow_90(mb, (hx, hy, 3.38), (1, 0, 0), (0, 0, -1), 0.125, 0.22, "forge_iron", bend_segs=10, ring_segs=18)
    mb.add_cylinder((-2.86, hy, 3.38), dh_s, 0.135, 0.125, 18, "forge_iron")
    mb.add_cylinder(dh_e, (hx, hy, 3.06), 0.115, 0.115, 16, "forge_iron")
    add_pipe_saddle_flange(mb, (hx, hy, 3.16), "Z", 0.115, mat_key="forge_iron", n_bolts=6)
    add_valve_body_and_wheel(mb, (-2.48, hy, 3.38), (-2.48, hy - 0.24, 3.38), "X", "Y", 0.13, 0.14, "forge_iron", "copper")
    add_copper_gauge_siphon(mb, (-2.44, hy - 0.10, 3.38), (-2.44, hy - 0.24, 3.66))
    extra_gauges = [{
        "name": "SM_SW_MeshyPressureGauge_Hammer",
        "loc": (-2.44, hy - 0.24, 3.66),
        "rot_z_deg": +38.0,
        "scale": 0.92,
    }]

    # C. CENTER-HALL Overhead Line-Shaft, Truss-Bridging Timber Stringers, 4 Spoked Pulleys & Wrapped Twin Leather Drive Belts!
    # Aligned dead-center over newly centered SM_SW_BeltMetalLathe at (+1.95, +1.45, 0.12) -> headstock cone pulley at (+2.67, +1.44, 1.36, r=0.195)!
    sh_y = +1.44; sh_z = 4.02
    mb.add_cylinder((-0.65, sh_y, sh_z), (+5.65, sh_y, sh_z), 0.045, 0.045, 18, "steel")
    # Primary horizontal stringer carrying shaft hangers + 3 longitudinal timber cross-beams anchored between real Y=+0.05 & Y=+2.75 trusses!
    mb.add_box((2.50, sh_y, 4.30), (6.50, 0.22, 0.16), "timber", bevel=0.01)
    for bx_s in (-0.35, +2.50, +5.35):
        mb.add_box((bx_s, 1.40, 4.36), (0.18, 2.72, 0.18), "timber", bevel=0.008)  # bridges Y=+0.05 truss to Y=+2.75 truss cleanly!
    for hang_x in (-0.35, +1.25, +3.35, +5.35):
        mb.add_box((hang_x, sh_y, 4.16), (0.14, 0.24, 0.34), "forge_iron", bevel=0.008)
        mb.add_cylinder((hang_x - 0.09, sh_y, sh_z), (hang_x + 0.09, sh_y, sh_z), 0.078, 0.078, 14, "brass")
    for pul_x, pul_r in [(+0.25, 0.30), (+2.67, 0.34), (+3.95, 0.28), (+4.90, 0.26)]:
        mb.add_torus_ring((pul_x, sh_y, sh_z), "X", pul_r, 0.052, 24, 8, "forge_iron")
        mb.add_cylinder((pul_x - 0.085, sh_y, sh_z), (pul_x + 0.085, sh_y, sh_z), 0.092, 0.092, 14, "forge_iron")
        for sp in range(6):
            a = math.radians(sp * 60.0)
            mb.add_beam((pul_x, sh_y, sh_z), (pul_x, sh_y + math.cos(a) * pul_r, sh_z + math.sin(a) * pul_r), 0.034, 0.034, "forge_iron", bevel=0.0)
    # Twin taut stitched leather drive belts hugging the exact outer edges of upper spoked pulley (r=0.34) & lower cone pulley (r=0.195)!
    lp_x, lp_y, lp_z, lp_r = +2.67, +1.44, 1.36, 0.195
    mb.add_beam((lp_x, sh_y - 0.34, sh_z), (lp_x, lp_y - lp_r, lp_z), 0.082, 0.018, "leather", bevel=0.0)
    mb.add_beam((lp_x, sh_y + 0.34, sh_z), (lp_x, lp_y + lp_r, lp_z), 0.082, 0.018, "leather", bevel=0.0)
    # Curved stitched leather wrap arc hugging the underside of the Lathe cone pulley (zero flat slicing!)
    for bi in range(8):
        a0 = math.pi + (math.pi * bi / 8.0); a1 = math.pi + (math.pi * (bi + 1) / 8.0)
        p0 = (lp_x, lp_y + math.cos(a0) * (lp_r + 0.008), lp_z + math.sin(a0) * (lp_r + 0.008))
        p1 = (lp_x, lp_y + math.cos(a1) * (lp_r + 0.008), lp_z + math.sin(a1) * (lp_r + 0.008))
        mb.add_beam(p0, p1, 0.082, 0.018, "leather", bevel=0.0)
    # Turned wooden operator stool beside centered Metal Lathe headstock (+3.52, +1.30)
    add_hero_stool(mb, +3.52, +1.30, flz)

    # D. RELOCATED Chief Engineer's Drafting & Inspection Desk along Back +Y Wall (where Lathe used to stand in Image 3!)
    lantern_pos = build_hero_engineer_drafting_desk_mainhall(mb, flz=flz)

    # E. Hero Gunsmith & Component Assembly Workbench along Right +X Wall
    build_hero_gunsmith_bench(mb, flz=flz)

    # F. Front-Right Wall Supply Chest cleanly tucked under front-right window (+4.40, -1.78)
    mb.add_box((+4.40, -1.78, flz + 0.34), (1.30, 0.68, 0.68), "fine_wood", bevel=0.012)
    mb.add_box((+4.40, -1.78, flz + 0.70), (1.36, 0.74, 0.07), "fine_wood", bevel=0.01)
    for sx_b in (+3.86, +4.94):
        mb.add_box((sx_b, -1.78, flz + 0.36), (0.06, 0.72, 0.72), "forge_iron", bevel=0.006)
    mb.add_box((+4.40, -1.43, flz + 0.64), (0.14, 0.04, 0.12), "brass", bevel=0.005)

    # G. Ceiling-Anchored Enamel Pendant Lamps + Surface Iron Conduit Pipes + Rotary Wall Switch
    build_hero_lighting_and_conduits(mb)

    return mb.finalize(col), extra_gauges, lantern_pos


# ---------------------------------------------------------------------------
# 5. Forecourt Yard: Coal Bunker, Fences, Cargo Cart, Hero Barrels, Framed Crates & Physically Cradled Firewood Rack!
# ---------------------------------------------------------------------------
def build_yard_kit(mats: dict) -> bpy.types.Object:
    col = get_collection("07_Yard_FenceCartAndCargo")
    mb = MeshBuilder("SM_SW_YardStructuresAndCargo", mats)

    # Covered Coal Bunker
    cx, cy = -0.85, -6.95; bw, bd = 3.20, 2.52
    mb.add_box((cx, cy - bd * 0.5, 0.32), (bw, 0.12, 0.64), "timber", bevel=0.008)
    mb.add_box((cx, cy + bd * 0.5, 0.32), (bw, 0.12, 0.64), "timber", bevel=0.008)
    mb.add_box((cx - bw * 0.5, cy, 0.32), (0.12, bd, 0.64), "timber", bevel=0.008)
    mb.add_box((cx + bw * 0.5, cy, 0.32), (0.12, bd, 0.64), "timber", bevel=0.008)
    for dx in (-bw * 0.5 + 0.10, +bw * 0.5 - 0.10):
        for dy, ph in [(-bd * 0.5 + 0.10, 1.92), (+bd * 0.5 - 0.10, 2.28)]:
            mb.add_box((cx + dx, cy + dy, ph * 0.5), (0.16, 0.16, ph), "timber", bevel=0.008)
    mb.add_beam((cx - bw * 0.5 - 0.15, cy - bd * 0.5 + 0.10, 1.94), (cx + bw * 0.5 + 0.15, cy - bd * 0.5 + 0.10, 1.94), 0.14, 0.16, "timber")
    mb.add_beam((cx - bw * 0.5 - 0.15, cy + bd * 0.5 - 0.10, 2.30), (cx + bw * 0.5 + 0.15, cy + bd * 0.5 - 0.10, 2.30), 0.14, 0.16, "timber")
    mb.add_sloped_roof_plane((cx - bw * 0.5 - 0.35, cy - bd * 0.5 - 0.30, 1.96), (cx + bw * 0.5 + 0.35, cy - bd * 0.5 - 0.30, 1.96),
                             (cx + bw * 0.5 + 0.35, cy + bd * 0.5 + 0.30, 2.38), (cx - bw * 0.5 - 0.35, cy + bd * 0.5 + 0.30, 2.38),
                             0.09, "timber", "timber")

    def add_fence_run(pts):
        for i, (px, py) in enumerate(pts):
            mb.add_box((px, py, 0.62), (0.14, 0.14, 1.24), "timber", bevel=0.008)
            if i < len(pts) - 1:
                nx, ny = pts[i + 1]
                for rz in (0.48, 0.96): mb.add_beam((px, py, rz), (nx, ny, rz), 0.08, 0.12, "timber_light")

    add_fence_run([(-4.5, -8.45), (-2.3, -8.45), (-0.1, -8.45), (+2.1, -8.45), (+4.3, -8.45), (+6.3, -8.45), (+6.3, -6.20), (+6.3, -4.50)])
    add_fence_run([(+11.8, -4.40), (+12.4, -2.00), (+12.4, +0.80), (+12.4, +3.60)])

    # High-Detail Victorian Hand-Built 4-Wheel Slatted-Hardwood Cargo Cart (Crisp wood/iron separation, clear of milestone!)
    build_detailed_cargo_cart(mb, 9.35, -7.15, -34.0, ruined=False)

    # Framed Industrial Crates & Bulging Curved-Stave Hero Barrels (ALL strictly clear of stairs, doors & alleys!)
    for px, py, pz in [(+2.60, -6.55, 0.0), (+2.60, -6.55, 0.16), (+4.15, -6.45, 0.0)]:
        mb.add_box((px, py, pz + 0.07), (1.30, 1.10, 0.12), "timber", bevel=0.008)
    add_framed_crate(mb, +2.55, -6.55, 0.28, 0.82, 0.72, 0.64, yaw=8.0)
    add_framed_crate(mb, +4.15, -6.45, 0.13, 0.88, 0.78, 0.72, yaw=-12.0)
    add_framed_crate(mb, +4.95, -5.55, 0.0,  0.76, 0.68, 0.62, yaw=18.0)
    add_hero_barrel(mb, +3.45, -5.60, 0.0)
    add_hero_barrel(mb, +3.95, -5.15, 0.0)
    # Loading Porch cargo (clear of side door!)
    add_framed_crate(mb, +8.45, +2.65, 0.72, 0.85, 0.76, 0.68, yaw=5.0)
    add_framed_crate(mb, +8.50, +3.60, 0.72, 0.72, 0.68, 0.58, yaw=-14.0)
    add_framed_crate(mb, +8.48, +2.70, 1.40, 0.62, 0.56, 0.50, yaw=22.0)
    add_hero_barrel(mb, +7.35, +3.80, 0.72)
    add_hero_barrel(mb, +7.45, +4.40, 0.72)
    # Point 3 FIX: Relocated barrel from (+6.95, -3.20) INSIDE porch stairs -> (+5.80, -3.20) 95cm CLEANLY CLEAR of stairs!
    add_hero_barrel(mb, +5.80, -3.20, 0.0)
    # Boiler front-side barrel (clear of post & coal pile)
    add_hero_barrel(mb, -5.55, -3.65, 0.0)
    # Point 1 & 8 FIX: Physically cradled firewood rack relocated OUT of the Boiler House doorway alley to open left yard beside Boiler Shelter (-10.78, -1.60)!
    add_hero_firewood_rack(mb, -10.78, -1.60, 0.0, yaw_deg=0.0)

    return mb.finalize(col)


def append_asset_object(blend_path: Path, obj_name: str, col: bpy.types.Collection,
                        loc: tuple[float, float, float], rot_z_deg: float = 0.0, scale: float = 1.0,
                        instance_name: str | None = None) -> bpy.types.Object:
    with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
        target = obj_name if obj_name in data_from.objects else data_from.objects[0]
        data_to.objects = [target]
    obj = data_to.objects[0]
    if instance_name:
        obj.name = instance_name
    col.objects.link(obj)
    # CRITICAL V3 FIX: glTF imports default to rotation_mode='QUATERNION', which silently ignores rotation_euler!
    obj.rotation_mode = "XYZ"
    obj.location = Vector(loc)
    obj.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")
    obj.scale = Vector((scale, scale, scale))
    return obj


def build_preview_ground_and_lighting(mats: dict, lantern_pos: tuple[float, float, float]) -> None:
    col = get_collection("08_Preview_SiteGroundAndLighting")
    bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap")
    nx, ny = 64, 56; x_min, x_max = -22.0, +22.0; y_min, y_max = -18.0, +18.0
    verts = []
    for j in range(ny + 1):
        row = []; y = y_min + (y_max - y_min) * (j / ny)
        for i in range(nx + 1):
            x = x_min + (x_max - x_min) * (i / nx)
            dx_pad = max(0.0, -12.5 - x, x - 13.0)
            dy_back = max(0.0, y - 6.8); dy_front = max(0.0, -10.5 - y)
            z = 0.0
            if dy_back > 0.0:  z += (dy_back ** 1.35) * 0.14 + 0.25 * math.sin(x * 0.28) * min(dy_back / 4.0, 1.0)
            if dx_pad > 0.0:   z += (dx_pad ** 1.25) * 0.06 * (1.0 if x < 0 else 0.4)
            if dy_front > 0.0: z -= min(dy_front * 0.05, 0.35)
            rut = math.exp(-((y + 9.4) / 0.35) ** 2) + math.exp(-((y + 10.6) / 0.35) ** 2)
            if -6.0 < x < 16.0: z -= 0.045 * rut
            row.append(bm.verts.new(Vector((x, y, z))))
        verts.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i])); f.smooth = True
            for lp in f.loops: lp[uv].uv = (lp.vert.co.x, lp.vert.co.y)
    me = bpy.data.meshes.new("PreviewSiteGround"); bm.to_mesh(me); bm.free(); me.materials.append(mats["yard"])
    col.objects.link(bpy.data.objects.new("PreviewSiteGround", me))

    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("RedridgeHillsSky"); scene.world.use_nodes = True
    wnt = scene.world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground"); wbg.inputs["Strength"].default_value = 0.24
    sky = wnt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"; sky.sun_disc = True
    sky.sun_elevation = math.radians(22.0); sky.sun_rotation = math.radians(136.0); sky.air_density = 1.45
    if hasattr(sky, "aerosol_density"): sky.aerosol_density = 1.80
    wnt.links.new(sky.outputs["Color"], wbg.inputs["Color"]); wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Practical Lights aligned EXACTLY inside each ceiling-anchored lamp shade + Forge Fire + Boiler House Lamps!
    def add_pt(nm, loc, energy, color, radius):
        ld = bpy.data.lights.new(nm, type="POINT"); ld.energy = energy; ld.color = color; ld.shadow_soft_size = radius
        lo = bpy.data.objects.new(nm, ld); lo.location = Vector(loc); col.objects.link(lo)

    add_pt("L_ForgeHearthGlow", (-1.88, +4.12, 1.24),  420.0, (1.0, 0.22, 0.02), 0.24)
    add_pt("L_PendantHammer",   (-0.85, +0.05, 3.38),  520.0, (1.0, 0.78, 0.46), 0.20)
    add_pt("L_PendantLatheCtr", (+2.10, +0.05, 3.33),  540.0, (1.0, 0.80, 0.50), 0.20)
    add_pt("L_PendantDeskBack", (+2.10, +2.75, 3.28),  480.0, (1.0, 0.80, 0.50), 0.20)
    add_pt("L_PendantBench",    (+5.25, +2.75, 2.48),  380.0, (1.0, 0.76, 0.44), 0.16)
    add_pt("L_DraftDeskLantern", lantern_pos,           65.0, (1.0, 0.62, 0.22), 0.08)
    add_pt("L_BoilerHouseA",    (-8.50, +2.40, 3.12),  440.0, (1.0, 0.76, 0.44), 0.18)
    add_pt("L_BoilerHouseB",    (-6.90, +2.00, 3.12),  440.0, (1.0, 0.78, 0.46), 0.18)
    add_pt("L_MaintShelfLantern",(-7.70, +0.78, 2.06),  55.0, (1.0, 0.62, 0.22), 0.08)
    add_pt("L_BoilerAlleySconce",(-5.12, +0.36, 2.34), 240.0, (1.0, 0.72, 0.36), 0.16)
    add_pt("L_BoilerFireGlow",  (-7.70, -1.65, 0.95),  300.0, (1.0, 0.46, 0.14), 0.28)


def setup_optix_render() -> None:
    scene = bpy.context.scene; scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                cp.compute_device_type = dt; cp.get_devices()
                gpus = [d for d in cp.devices if d.type == dt]
                if gpus:
                    for d in cp.devices: d.use = (d.type == dt)
                    scene.cycles.device = "GPU"
                    print(f"[MASTER-RENDER] Using Cycles {dt}: {gpus[0].name}", flush=True)
                    return
            except Exception:
                pass
    scene.cycles.device = "CPU"


def export_collection_fbx(col_name: str, fbx_path: Path) -> None:
    col = bpy.data.collections.get(col_name)
    if not col or not col.objects: return
    bpy.ops.object.select_all(action="DESELECT")
    for o in col.objects:
        if o.type == "MESH": o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE", use_tspace=True, bake_anim=False, path_mode="STRIP",
    )


def run_full_v3_audit() -> dict:
    """Comprehensive 3D geometric verification:
      1. Zero pairwise hero/prop overlaps
      2. Zero hero machine penetrations into Main Hall inner walls (X in [-2.82, +6.22], Y in [-2.22, +5.02])
      3. Zero prop collisions with Barn Door / Boiler House Door swing arcs & Porch / Boiler Stairs
      4. Zero below-ground mesh dips (Z_min >= -0.01m)
    """
    bpy.context.view_layer.update()
    items = []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name != "PreviewSiteGround":
            pts = [o.matrix_world @ Vector(b) for b in o.bound_box]
            xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
            items.append({
                "name": o.name, "col": o.users_collection[0].name,
                "x": [round(min(xs), 3), round(max(xs), 3)],
                "y": [round(min(ys), 3), round(max(ys), 3)],
                "z": [round(min(zs), 3), round(max(zs), 3)],
            })
    by_name = {x["name"]: x for x in items}
    overlaps = []
    hp = [x for x in items if x["col"] in ("01_Heroes_Meshy", "02_Props_Direct3D")]
    for i in range(len(hp)):
        for j in range(i + 1, len(hp)):
            a, b = hp[i], hp[j]
            ox = min(a["x"][1], b["x"][1]) - max(a["x"][0], b["x"][0])
            oy = min(a["y"][1], b["y"][1]) - max(a["y"][0], b["y"][0])
            oz = min(a["z"][1], b["z"][1]) - max(a["z"][0], b["z"][0])
            if ox > 0.005 and oy > 0.005 and oz > 0.005:
                overlaps.append({"a": a["name"], "b": b["name"], "overlap_m": [round(ox, 3), round(oy, 3), round(oz, 3)]})

    # Verify Drop-Hammer & Metal Lathe inner-wall clearances inside Main Hall (inner faces: X=-2.82..+6.22, Y=-2.22..+5.02)
    wall_issues = []
    for nm in ("SM_SW_SteamDropHammer", "SM_SW_BeltMetalLathe"):
        bb = by_name[nm]
        if bb["x"][0] < -2.80 or bb["x"][1] > +6.20 or bb["y"][0] < -2.20 or bb["y"][1] > +5.00:
            wall_issues.append({"name": nm, "bounds": bb})

    # Verify Door Swing Arcs & Porch Stair Clearance against ALL Direct3D props!
    # Left Barn Door hinge (-1.62, -2.64) R=1.74; Right Barn Door hinge (+1.82, -2.64) R=1.74; Porch Stairs X=[6.70,8.35], Y=[-3.80,-2.45]
    door_stair_issues = []
    for p in hp:
        cx_p = 0.5 * (p["x"][0] + p["x"][1]); cy_p = 0.5 * (p["y"][0] + p["y"][1])
        rad_p = 0.5 * math.hypot(p["x"][1] - p["x"][0], p["y"][1] - p["y"][0])
        for dnm, hx, hy, dr in [("LeftBarnDoor", -1.62, -2.64, 1.72), ("RightBarnDoor", +1.82, -2.64, 1.72)]:
            if p["y"][0] < -2.60 and math.hypot(cx_p - hx, cy_p - hy) < (dr + rad_p - 0.15):
                door_stair_issues.append({"prop": p["name"], "conflict": dnm})
        if (min(p["x"][1], 8.35) - max(p["x"][0], 6.70) > 0) and (min(p["y"][1], -2.45) - max(p["y"][0], -3.80) > 0):
            door_stair_issues.append({"prop": p["name"], "conflict": "PorchStairs"})

    below_zero = [x["name"] for x in items if x["z"][0] < -0.015]
    return {
        "bounds": items,
        "hero_prop_overlaps": overlaps,
        "hero_wall_penetrations": wall_issues,
        "door_stair_conflicts": door_stair_issues,
        "below_ground_meshes": below_zero,
    }


def audit_coplanar_zfight(obj_names: list[str]) -> dict:
    """Mathematically scan architectural meshes for coplanar overlapping faces (the root cause of window/wall flicker!)."""
    res = {}
    for nm in obj_names:
        o = bpy.data.objects.get(nm)
        if not o or o.type != "MESH": continue
        bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
        # Group axis-aligned planar faces by quantized normal & plane offset d = dot(n, v0)
        buckets: dict[tuple, list] = {}
        for f in bm.faces:
            n = f.normal
            if n.length < 0.5: continue
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            if max(ax, ay, az) < 0.995: continue
            axis = 0 if ax > 0.995 else (1 if ay > 0.995 else 2)
            sgn = 1 if (n[axis] > 0) else -1
            pts = [v.co for v in f.verts]
            d = round(pts[0][axis] * 1000.0)  # millimeter plane bin
            u_ax = (axis + 1) % 3; v_ax = (axis + 2) % 3
            u0, u1 = min(p[u_ax] for p in pts), max(p[u_ax] for p in pts)
            v0, v1 = min(p[v_ax] for p in pts), max(p[v_ax] for p in pts)
            if (u1 - u0) < 0.005 or (v1 - v0) < 0.005: continue
            buckets.setdefault((axis, sgn, d), []).append((u0, u1, v0, v1, f.material_index))
        conflicts = 0
        for _, flist in buckets.items():
            if len(flist) < 2: continue
            for i in range(len(flist)):
                a = flist[i]
                for j in range(i + 1, len(flist)):
                    b = flist[j]
                    ou = min(a[1], b[1]) - max(a[0], b[0])
                    ov = min(a[3], b[3]) - max(a[2], b[2])
                    if ou > 0.004 and ov > 0.004:
                        conflicts += 1
        bm.free()
        res[nm] = conflicts
    return res


def render_9_v5_closeup_qa() -> None:
    """9 targeted OptiX Cycles macro close-up & room-overview cameras verifying ALL V5 red-circle fixes & new room layout!"""
    scene = bpy.context.scene
    col = get_collection("08_Preview_SiteGroundAndLighting")
    cam_d = bpy.data.cameras.new("QACam"); cam_o = bpy.data.objects.new("QACam", cam_d)
    col.objects.link(cam_o); scene.camera = cam_o

    setup_optix_render()
    scene.cycles.samples = 64; scene.cycles.use_denoising = True; scene.cycles.max_bounces = 6
    scene.render.resolution_x = 960; scene.render.resolution_y = 540
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try: scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception: pass

    views = [
        # 1. MACRO Image 1 Red Circles Fix: Relocated Engineer's Desk (Hex Brass Weight, Compass, Tray Inkwell+Dip-Pen, Hollow Scrolls & Clear-Glass Lantern)!
        ("01_desk_macro",    Vector((+2.45, +3.18, 1.68)), Vector((+2.18, +4.48, 1.22)), 38.0, +0.48),
        # 2. MACRO Image 1 Wall Hooked Valve Tags & Keys + Glazed Blueprint Notice Board (0mm air gap — physically looped over wall pegs!)
        ("02_wall_tags",     Vector((+2.75, +3.65, 1.68)), Vector((+3.10, +4.96, 1.62)), 45.0, +0.45),
        # 3. MACRO Image 2 Red Circle Fix: Hand-Forged Glowing Broadsword Blank + Tongs 0.00mm FLUSH on Meshy Drop-Hammer Anvil (Z=1.055m)!
        ("03_anvil_blank",   Vector((-0.45, +1.05, 1.38)), Vector((-2.02, +1.15, 1.12)), 44.0, +0.58),
        # 4. NEW MAIN HALL LAYOUT: Metal Lathe Centered in Hall w/ Wrapped Overhead Drive Belts + Relocated Engineer's Desk under Back Windows!
        ("04_hall_center",   Vector((-0.35, -1.65, 2.25)), Vector((+2.25, +2.65, 1.45)), 24.0, +0.58),
        # 5. MAIN HALL WIDE COUNTER-SHOT: Centered Metal Lathe + Gunsmith Workbench + Drop-Hammer + Forge + Ceiling-Anchored Lamps!
        ("05_hall_wide",     Vector((+4.35, -1.55, 2.35)), Vector((+0.45, +2.55, 1.65)), 22.0, +0.58),
        # 6. NEW BOILER HOUSE MAINTENANCE & UTILITY ROOM (Angle A: Heavy 4-Tier Shelving w/ Reused Spare Meshy Gauge, Gears, Flanges, Oilers, Crates!)
        ("06_maint_shelf",   Vector((-6.55, +2.85, 1.98)), Vector((-8.55, +0.95, 1.48)), 24.0, +0.45),
        # 7. NEW BOILER HOUSE MAINTENANCE & UTILITY ROOM (Angle B: Reused Direct3D Scrap Bin, Hero Barrels, Stacked Crates, Wall Tool Rack & Pipe Rack!)
        ("07_maint_storage", Vector((-6.05, +1.15, 2.10)), Vector((-8.75, +2.85, 1.50)), 22.0, +0.45),
        # 8. BOILER HOUSE ACCUMULATOR + DUAL MESHY GAUGES + SWEPT COPPER ELBOW + OPEN PIPE RACK (Verify Zero Regressions!)
        ("08_accum_pipes",   Vector((-7.45, +1.25, 2.02)), Vector((-7.12, +3.45, 1.98)), 34.0, +0.42),
        # 9. Full V5 Exterior Hero 3/4 Overview
        ("09_ext_hero",      Vector((+16.2, -20.8, 8.20)), Vector((-0.80, +0.20, 3.40)), 28.0, -0.22),
    ]
    import os
    if os.environ.get("SW_FAST_R2_QA") == "1":
        views = [
            ("r2_gable", Vector((+4.20, -11.2, 5.20)), Vector((+1.70, -2.50, 5.35)), 34.0, -0.18),
            ("r2_porch_cart", Vector((+13.4, -12.6, 3.60)), Vector((+9.10, -4.90, 0.85)), 34.0, -0.16),
        ]
    for vtag, cloc, ctgt, lens, exp in views:
        cam_d.lens = lens; cam_o.location = cloc
        cam_o.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        scene.view_settings.exposure = exp
        scene.render.filepath = str(REV_DIR / f"_master_v5_{vtag}.png")
        bpy.ops.render.render(write_still=True)


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_material_library()

    # 1. Build V5 Architecture, Hero Props, Maintenance & Utility Room, Relocated Drafting Desk & Centered Lathe Drive!
    _, bh_gauges = build_boiler_house_and_chimney(mats)
    build_main_workshop_hall(mats)
    build_loading_porch(mats)
    _, hall_gauges, lantern_pos = build_interior_forge_and_machinery_kit(mats)
    build_yard_kit(mats)

    # 2. Append 3 Normalized 4K PBR Meshy Heroes (Lathe CENTERED in Main Hall at +1.95, +1.45!) + 4 Reused 4K Meshy Pressure Gauges!
    col_heroes = get_collection("01_Heroes_Meshy")
    append_asset_object(PBR_DIR / "SM_SW_SteamBoiler.blend",     "SM_SW_SteamBoiler",     col_heroes, (-7.70, -1.65, 0.10), rot_z_deg=0.0,   scale=1.0)
    append_asset_object(PBR_DIR / "SM_SW_SteamDropHammer.blend", "SM_SW_SteamDropHammer", col_heroes, (-2.02, +1.15, 0.24), rot_z_deg=+90.0, scale=1.0)
    append_asset_object(PBR_DIR / "SM_SW_BeltMetalLathe.blend",  "SM_SW_BeltMetalLathe",  col_heroes, (+1.95, +1.45, 0.12), rot_z_deg=0.0,   scale=1.0)
    gauge_blend = PBR_DIR / "SM_SW_MeshyPressureGauge.blend"
    for gm in bh_gauges + hall_gauges:
        append_asset_object(gauge_blend, "SM_SW_MeshyPressureGauge", col_heroes, gm["loc"], rot_z_deg=gm["rot_z_deg"], scale=gm["scale"], instance_name=gm["name"])

    # 3. Append ALL 5 Direct3D Props (INCLUDING Reused SM_SW_ScrapIronBin_Maint inside the Maintenance & Utility Room!)
    col_props = get_collection("02_Props_Direct3D")
    append_asset_object(PBR_DIR / "SM_SW_ScrapMachineryPile.blend",   "SM_SW_ScrapMachineryPile",   col_props, (-10.85, -4.45, 0.00), rot_z_deg=+28.0, scale=1.0,  instance_name="SM_SW_ScrapMachineryPile_01")
    append_asset_object(PBR_DIR / "SM_SW_CoalSlagMound.blend",        "SM_SW_CoalSlagMound",        col_props, (-0.85,  -6.95, 0.00), rot_z_deg=+12.0, scale=0.90, instance_name="SM_SW_CoalSlagMound_Bunker")
    append_asset_object(PBR_DIR / "SM_SW_CoalSlagMound.blend",        "SM_SW_CoalSlagMound",        col_props, (-6.40,  -3.90, 0.00), rot_z_deg=-65.0, scale=0.50, instance_name="SM_SW_CoalSlagMound_BoilerSide")
    append_asset_object(PBR_DIR / "SM_SW_CollapsedBrickRubble.blend", "SM_SW_CollapsedBrickRubble", col_props, (-11.75, +3.10, 0.00), rot_z_deg=-35.0, scale=1.0,  instance_name="SM_SW_CollapsedBrickRubble_01")
    append_asset_object(PBR_DIR / "SM_SW_ScrapIronBin.blend",         "SM_SW_ScrapIronBin",         col_props, (+4.55,  -3.45, 0.00), rot_z_deg=-8.0,  scale=1.0,  instance_name="SM_SW_ScrapIronBin_Yard")
    append_asset_object(PBR_DIR / "SM_SW_ScrapIronBin.blend",         "SM_SW_ScrapIronBin",         col_props, (+7.38,  +1.35, 0.72), rot_z_deg=-12.0, scale=1.0,  instance_name="SM_SW_ScrapIronBin_Porch")
    append_asset_object(PBR_DIR / "SM_SW_ScrapIronBin.blend",         "SM_SW_ScrapIronBin",         col_props, (-9.14,  +2.42, 0.54), rot_z_deg=+90.0, scale=0.95, instance_name="SM_SW_ScrapIronBin_Maint")
    append_asset_object(PBR_DIR / "SM_SW_StoneMilestone.blend",       "SM_SW_StoneMilestone",       col_props, (+11.85, -8.35, 0.00), rot_z_deg=-35.0, scale=1.0,  instance_name="SM_SW_StoneMilestone_Road")

    # 4. Site Ground & Practical Lights
    build_preview_ground_and_lighting(mats, lantern_pos)

    # 5. Run Full Automated 3D Clearance / Wall / Door-Swing / Stair Audit!
    audit = run_full_v3_audit()
    print(f"[V5-AUDIT] overlaps={len(audit['hero_prop_overlaps'])} wall_clips={len(audit['hero_wall_penetrations'])} door_stair={len(audit['door_stair_conflicts'])} below_ground={audit['below_ground_meshes']}", flush=True)
    for b in audit["bounds"]:
        if b["col"] in ("01_Heroes_Meshy", "02_Props_Direct3D"):
            print(f"  BOUNDS {b['name']:32s} X={b['x']} Y={b['y']} Z={b['z']}", flush=True)

    # 6. Export Zero-Warning Modular Architecture FBXs + Standalone Reusable Meshy Pressure Gauge FBX!
    export_collection_fbx("03_Arch_BoilerHouse",           EXP_DIR / "SM_SW_BoilerHouse.fbx")
    export_collection_fbx("04_Arch_MainHall",              EXP_DIR / "SM_SW_MainWorkshopHall.fbx")
    export_collection_fbx("05_Arch_LoadingPorch",          EXP_DIR / "SM_SW_LoadingPorch.fbx")
    export_collection_fbx("06_Interior_MachineryAndForge", EXP_DIR / "SM_SW_InteriorForgeKit.fbx")
    export_collection_fbx("07_Yard_FenceCartAndCargo",     EXP_DIR / "SM_SW_YardStructuresKit.fbx")
    g0 = bpy.data.objects.get("SM_SW_MeshyPressureGauge_Accum1")
    if g0:
        old_loc, old_rot, old_sc = g0.location.copy(), g0.rotation_euler.copy(), g0.scale.copy()
        g0.location = Vector((0, 0, 0)); g0.rotation_euler = Euler((0, 0, 0), "XYZ"); g0.scale = Vector((1, 1, 1))
        bpy.ops.object.select_all(action="DESELECT"); g0.select_set(True); bpy.context.view_layer.objects.active = g0
        bpy.ops.export_scene.fbx(
            filepath=str(EXP_DIR / "SM_SW_MeshyPressureGauge.fbx"), use_selection=True, object_types={"MESH"},
            axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
            mesh_smooth_type="FACE", use_tspace=True, bake_anim=False, path_mode="STRIP",
        )
        g0.location, g0.rotation_euler, g0.scale = old_loc, old_rot, old_sc

    # 7. Save Editable V5 Master Blend
    master_blend = MASTER_DIR / "SM_SW_WorkshopMaster.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    # 8. Render OptiX Verification Board (skippable via SW_SKIP_OPTIX=1 when immediately running UE5 D3D12 QA)
    import os
    if os.environ.get("SW_SKIP_OPTIX") != "1":
        render_9_v5_closeup_qa()

    stats = {"master_blend": str(master_blend), "version": "V5_MacroDetail_CenteredLathe_BackDesk_MaintRoom", "collections": {}, "audit": audit, "total_s": round(time.time() - t0, 1)}
    for c in bpy.data.collections:
        tris = 0; objs = []
        for o in c.objects:
            if o.type == "MESH": o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles); objs.append(o.name)
        stats["collections"][c.name] = {"mesh_count": len(objs), "tris": tris, "objects": objs}
    (SRC_BASE / "workshop-master-receipt.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"STEAM_WORKSHOP_MASTER_V5_DONE total_s={stats['total_s']}", flush=True)


if __name__ == "__main__":
    main()
