"""Blender 5.1 Abandoned / Ruined Redridge Steam Mechanical Workshop Master Builder (V1).

Built directly on the approved V5 Repaired Workshop footprint, doorways, walkways, and modular
asset architecture so UE 5.8 can cleanly swap Ruined (Unclaimed) <-> Repaired (Captured) states
at runtime with ZERO navmesh, collision, or layout drift!

Outputs (F drive formal art storage per AGENTS.md / WORKFLOW.md 4.1):
  - Master Blend : F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/Master/SM_SW_WorkshopRuined.blend
  - Modular FBXs : F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/Export/Ruined/
      SM_SW_BoilerHouse_Ruined.fbx
      SM_SW_MainWorkshopHall_Ruined.fbx
      SM_SW_LoadingPorch_Ruined.fbx
      SM_SW_InteriorForgeKit_Ruined.fbx
      SM_SW_YardStructuresKit_Ruined.fbx
      SM_SW_RuinedFoliageAndDebris.fbx
  - Receipt JSON : F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/workshop-ruined-receipt.json
  - 9-View QA    : F:/FPSGAMEData/ArtReviews/SteamWorkshop/STEAM_WORKSHOP_RUINED_V1_QA.png
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_steam_workshop_master import (
    EXP_DIR,
    MASTER_DIR,
    MeshBuilder,
    PBR_DIR,
    REV_DIR,
    SRC_BASE,
    TEX_DIR,
    _dx_normal_to_bsdf,
    _load_tex,
    append_asset_object,
    build_material_library,
    export_collection_fbx,
    get_collection,
    make_hardsurface_metal_mat,
    make_pbr_tex_mat,
    make_simple_mat,
    run_full_v3_audit,
    setup_optix_render,
    srgb_to_lin,
)
from workshop_hero_props import (
    add_framed_crate,
    add_hero_barrel,
    add_pipe_elbow_90,
    add_pipe_saddle_flange,
    add_spur_gear,
    add_valve_body_and_wheel,
    build_detailed_cargo_cart,
    build_detailed_loading_porch_ramp,
    build_detailed_workshop_gable,
)
from workshop_ruined_props import (
    add_breached_roof_slope,
    add_climbing_ivy_cluster,
    add_ruined_factory_window,
    add_scattered_rubble_and_slates,
    add_tipped_barrel,
    add_tipped_stool,
    add_weed_fern_tuft,
    build_ruined_dead_lighting,
    build_ruined_engineer_drafting_desk_mainhall,
    build_ruined_forge_hearth,
    build_ruined_gunsmith_bench,
    build_ruined_maintenance_room,
)

RUINED_EXP_DIR = EXP_DIR / "Ruined"
RUINED_EXP_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Ruined Material Suite (Damp Moss/Lichen Crevices, Flaky Heavy Rust, Rotten Timber, Dead Ash, Ivy & Mud)
# ---------------------------------------------------------------------------
def _inject_moss_and_damp_weathering(mat: bpy.types.Material, moss_z: float = 1.45, moss_str: float = 0.55, darken: float = 0.78) -> None:
    """Layer world-space ground-rising damp moss, rain streaks & age darkening onto an architectural PBR material."""
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf or not bsdf.inputs["Base Color"].is_linked:
        return
    src_bc = bsdf.inputs["Base Color"].links[0].from_socket
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
    n_moss = nt.nodes.new("ShaderNodeTexNoise"); n_moss.inputs["Scale"].default_value = 1.85; n_moss.inputs["Detail"].default_value = 10.0; n_moss.inputs["Roughness"].default_value = 0.75
    nt.links.new(geom.outputs["Position"], n_moss.inputs["Vector"])

    # Height falloff: strong moss near ground & plinths, patchy higher up
    z_fall = nt.nodes.new("ShaderNodeMapRange")
    z_fall.inputs["From Min"].default_value = 0.0; z_fall.inputs["From Max"].default_value = moss_z
    z_fall.inputs["To Min"].default_value = 1.0; z_fall.inputs["To Max"].default_value = 0.14
    nt.links.new(sep.outputs["Z"], z_fall.inputs["Value"])
    m_mul = nt.nodes.new("ShaderNodeMath"); m_mul.operation = "MULTIPLY"
    nt.links.new(z_fall.outputs["Result"], m_mul.inputs[0]); nt.links.new(n_moss.outputs["Fac"], m_mul.inputs[1])
    m_ramp = nt.nodes.new("ShaderNodeValToRGB")
    m_ramp.color_ramp.elements[0].position = 0.34; m_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    m_ramp.color_ramp.elements[1].position = 0.66; m_ramp.color_ramp.elements[1].color = (moss_str, moss_str, moss_str, 1)
    nt.links.new(m_mul.outputs["Value"], m_ramp.inputs["Fac"])

    c_dk = nt.nodes.new("ShaderNodeMix"); c_dk.data_type = "RGBA"; c_dk.blend_type = "MULTIPLY"; c_dk.inputs["Factor"].default_value = 1.0
    nt.links.new(src_bc, c_dk.inputs["A"]); c_dk.inputs["B"].default_value = (darken, darken * 0.99, darken * 0.96, 1.0)
    c_ms = nt.nodes.new("ShaderNodeMix"); c_ms.data_type = "RGBA"
    nt.links.new(m_ramp.outputs["Color"], c_ms.inputs["Factor"])
    nt.links.new(c_dk.outputs["Result"], c_ms.inputs["A"])
    c_ms.inputs["B"].default_value = srgb_to_lin(0.11, 0.16, 0.07)  # deep forest moss green!
    nt.links.new(c_ms.outputs["Result"], bsdf.inputs["Base Color"])


def make_foliage_mat(name: str, col_a, col_b, rough: float = 0.56) -> bpy.types.Material:
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 3.8; n1.inputs["Detail"].default_value = 8.0
    nt.links.new(geom.outputs["Position"], n1.inputs["Vector"])
    cm = nt.nodes.new("ShaderNodeMix"); cm.data_type = "RGBA"
    nt.links.new(n1.outputs["Fac"], cm.inputs["Factor"])
    cm.inputs["A"].default_value = srgb_to_lin(*col_a); cm.inputs["B"].default_value = srgb_to_lin(*col_b)
    nt.links.new(cm.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.25
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.004
    nt.links.new(n1.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_ruined_material_library() -> dict[str, bpy.types.Material]:
    mats = build_material_library()

    # Weather & moss-age existing v3.2 architectural surfaces!
    _inject_moss_and_damp_weathering(mats["brick"],      moss_z=2.10, moss_str=0.52, darken=0.76)
    _inject_moss_and_damp_weathering(mats["brick_dark"], moss_z=2.40, moss_str=0.58, darken=0.68)
    _inject_moss_and_damp_weathering(mats["stone"],      moss_z=1.35, moss_str=0.65, darken=0.76)
    _inject_moss_and_damp_weathering(mats["slate"],      moss_z=8.00, moss_str=0.38, darken=0.74)
    _inject_moss_and_damp_weathering(mats["timber"],     moss_z=1.60, moss_str=0.45, darken=0.72)
    _inject_moss_and_damp_weathering(mats["floor"],      moss_z=0.45, moss_str=0.32, darken=0.78)
    _inject_moss_and_damp_weathering(mats["fine_wood"],  moss_z=0.50, moss_str=0.18, darken=0.72)

    # New Ruined 2K PBR Materials! Deep burnt-sienna corrugated rust + rotated UV so flutes run DOWN the roof slope!
    mats["corrugated_rust"] = make_pbr_tex_mat("M_SW_Ruined_CorrugatedRust", "T_SW_CorrugatedRust", tile_m=1.15, n_str=1.75, tint=(0.68, 0.48, 0.36), use_metallic_ch=True, edge_wear=True)
    for nd in mats["corrugated_rust"].node_tree.nodes:
        if nd.type == "MAPPING":
            nd.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(90.0))
    mats["yard_ruined"]     = make_pbr_tex_mat("M_SW_Ruined_MossyYard",      "T_SW_RuinedMossyYard", tile_m=3.40, n_str=1.35, tint=(0.74, 0.78, 0.70))
    mats["timber_rotten"]   = make_pbr_tex_mat("M_SW_Ruined_RottenTimber",   "T_SW_V32_Timber", tile_m=1.80, n_str=0.92, tint=(0.76, 0.71, 0.64), damp_plinth_z=0.0, leak_str=0.08)
    _inject_moss_and_damp_weathering(mats["timber_rotten"], moss_z=1.20, moss_str=0.22, darken=0.94)

    # Heavy flaky oxidized rust iron (replaces clean iron on abandoned pipes, frames & broken hardware!)
    mats["rust_heavy"] = make_hardsurface_metal_mat(
        "M_SW_Ruined_HeavyRustIron", (0.20, 0.11, 0.065), (0.34, 0.18, 0.10), (0.32, 0.13, 0.055),
        rgh_clean=0.68, rgh_rust=0.94, met_clean=0.42, rust_amount=0.88, bump_str=0.68,
    )
    mats["dead_ash"]    = make_simple_mat("M_SW_Ruined_DeadAsh",    (0.18, 0.175, 0.17), rough=0.96, metal=0.0)
    mats["coal_dead"]   = make_simple_mat("M_SW_Ruined_DeadCoal",   (0.035, 0.033, 0.032), rough=0.92, metal=0.0)
    mats["dead_bulb"]   = make_simple_mat("M_SW_Ruined_DeadBulb",   (0.32, 0.30, 0.28), rough=0.48, metal=0.0, transmission=0.35)
    mats["glass_dirty"] = make_simple_mat("M_SW_Ruined_DirtyGlass", (0.56, 0.60, 0.58), rough=0.34, metal=0.0, transmission=0.62)
    mats["ivy_leaf"]    = make_foliage_mat("M_SW_Ruined_IvyLeaf",   (0.075, 0.155, 0.052), (0.17, 0.24, 0.085), rough=0.52)
    mats["ivy_stem"]    = make_foliage_mat("M_SW_Ruined_IvyStem",   (0.12, 0.10, 0.068),   (0.18, 0.15, 0.09),  rough=0.88)
    mats["weed_blade"]  = make_foliage_mat("M_SW_Ruined_ForestFern",(0.10, 0.17, 0.06),    (0.22, 0.22, 0.085), rough=0.64)
    return mats


def apply_ruined_patina_to_object(obj: bpy.types.Object, rust_amt: float = 0.65, dust_amt: float = 0.42) -> None:
    """Non-destructively overlay heavy iron-oxide rust, upward dust & matte roughness onto appended Meshy/Direct3D heroes!"""
    for slot in obj.material_slots:
        if not slot.material or not slot.material.use_nodes:
            continue
        mat = slot.material.copy()
        mat.name = f"{slot.material.name}_Ruined"
        slot.material = mat
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        n_rust = nt.nodes.new("ShaderNodeTexNoise"); n_rust.inputs["Scale"].default_value = 3.6; n_rust.inputs["Detail"].default_value = 12.0; n_rust.inputs["Roughness"].default_value = 0.74
        nt.links.new(geom.outputs["Position"], n_rust.inputs["Vector"])
        r_ramp = nt.nodes.new("ShaderNodeValToRGB")
        r_ramp.color_ramp.elements[0].position = 0.36; r_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        r_ramp.color_ramp.elements[1].position = 0.70; r_ramp.color_ramp.elements[1].color = (rust_amt, rust_amt, rust_amt, 1)
        nt.links.new(n_rust.outputs["Fac"], r_ramp.inputs["Fac"])

        sep_n = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
        up_m = nt.nodes.new("ShaderNodeMapRange"); up_m.inputs["From Min"].default_value = 0.35; up_m.inputs["From Max"].default_value = 0.85; up_m.inputs["To Min"].default_value = 0.0; up_m.inputs["To Max"].default_value = dust_amt
        nt.links.new(sep_n.outputs["Z"], up_m.inputs["Value"])

        if bsdf.inputs["Base Color"].is_linked:
            orig_bc = bsdf.inputs["Base Color"].links[0].from_socket
            c_r = nt.nodes.new("ShaderNodeMix"); c_r.data_type = "RGBA"
            nt.links.new(r_ramp.outputs["Color"], c_r.inputs["Factor"])
            nt.links.new(orig_bc, c_r.inputs["A"]); c_r.inputs["B"].default_value = srgb_to_lin(0.28, 0.125, 0.058)
            c_d = nt.nodes.new("ShaderNodeMix"); c_d.data_type = "RGBA"
            nt.links.new(up_m.outputs["Result"], c_d.inputs["Factor"])
            nt.links.new(c_r.outputs["Result"], c_d.inputs["A"]); c_d.inputs["B"].default_value = srgb_to_lin(0.22, 0.21, 0.19)
            nt.links.new(c_d.outputs["Result"], bsdf.inputs["Base Color"])

        if bsdf.inputs["Roughness"].is_linked:
            orig_r = bsdf.inputs["Roughness"].links[0].from_socket
            r_add = nt.nodes.new("ShaderNodeMath"); r_add.operation = "ADD"; r_add.use_clamp = True; r_add.inputs[1].default_value = 0.26
            nt.links.new(orig_r, r_add.inputs[0]); nt.links.new(r_add.outputs["Value"], bsdf.inputs["Roughness"])
        else:
            bsdf.inputs["Roughness"].default_value = min(0.95, bsdf.inputs["Roughness"].default_value + 0.28)


# ---------------------------------------------------------------------------
# 1. RUINED Left Wing: Boiler House + Stripped Shelter Roof + Fractured Toppled Chimney Crown!
# ---------------------------------------------------------------------------
def build_ruined_boiler_house_and_chimney(mats: dict) -> tuple[bpy.types.Object, list[dict]]:
    col = get_collection("03_Arch_BoilerHouse")
    mb = MeshBuilder("SM_SW_BoilerHouse_Ruined", mats)

    x0, x1 = -10.0, -5.4; y0, y1 = 0.0, 4.8
    xc, yc = 0.5 * (x0 + x1), 0.5 * (y0 + y1); w, d = x1 - x0, y1 - y0
    wt = 0.36; flz = 0.54; eave_bh = 4.25; rx_b = x1 - wt * 0.5

    # Walkable Interior Floor & Hollow Perimeter Stone Plinth (EXACT V5 coordinates!)
    mb.add_box((xc - 0.03, yc, flz * 0.5), (w - 2.0 * wt - 0.12, d - 2.0 * wt - 0.08, flz), "floor")
    pt = wt + 0.08; y_in0 = y0 + wt + 0.042; y_in1 = y1 - wt - 0.042
    mb.add_box((xc, y0 + wt * 0.5, 0.525), (w + 0.08, pt, 1.05), "stone", bevel=0.018)
    mb.add_box((xc, y1 - wt * 0.5, 0.525), (w + 0.08, pt, 1.05), "stone", bevel=0.018)
    mb.add_box((x0 + wt * 0.5, 0.5 * (y_in0 + y_in1), 0.525), (pt, y_in1 - y_in0, 1.05), "stone", bevel=0.018)
    mb.add_box((rx_b, 0.5 * (y_in0 + 0.65), 0.525), (pt, 0.65 - y_in0, 1.05), "stone", bevel=0.016)
    mb.add_box((rx_b, 0.5 * (1.95 + y_in1), 0.525), (pt, y_in1 - 1.95, 1.05), "stone", bevel=0.016)
    mb.add_box((rx_b, 1.30, flz * 0.5), (wt + 0.10, 1.294, flz), "stone", bevel=0.014)
    yw0 = y0 + wt + 0.082; yw1 = y1 - wt - 0.082
    mb.add_box((xc, y0 + wt * 0.5, 1.095), (w + 0.18, wt + 0.16, 0.095), "stone", bevel=0.014)
    mb.add_box((xc, y1 - wt * 0.5, 1.095), (w + 0.18, wt + 0.16, 0.095), "stone", bevel=0.014)
    mb.add_box((x0 + wt * 0.5, 0.5 * (yw0 + yw1), 1.095), (wt + 0.16, yw1 - yw0, 0.095), "stone", bevel=0.014)
    mb.add_box((rx_b, 0.5 * (1.95 + yw1), 1.095), (wt + 0.16, yw1 - 1.95, 0.095), "stone", bevel=0.014)

    # Red Brick Walls + Walkable +X Doorway w/ Crooked Half-Unhinged Door & Dark Smashed Bulkhead Sconce!
    bh_h = eave_bh - 1.14; bh_cz = 0.5 * (1.14 + eave_bh); yb0 = y0 + wt + 0.002; yb1 = y1 - wt - 0.002
    mb.add_box((xc, y0 + wt * 0.5, bh_cz), (w, wt, bh_h), "brick")
    mb.add_box((xc, y1 - wt * 0.5, bh_cz), (w, wt, bh_h), "brick")
    mb.add_box((rx_b, 0.5 * (yb0 + 0.65), bh_cz), (wt, 0.65 - yb0, bh_h), "brick")
    mb.add_box((rx_b, 0.5 * (1.95 + yb1), bh_cz), (wt, yb1 - 1.95, bh_h), "brick")
    mb.add_box((rx_b, 1.30, 0.5 * (3.03 + eave_bh)), (wt, 1.296, eave_bh - 3.03), "brick")
    mb.add_box((rx_b, 1.30, 2.94), (wt + 0.10, 1.296, 0.176), "stone", bevel=0.016)
    mb.add_box((rx_b, 0.69, 1.69), (0.42, 0.08, 2.29), "timber_rotten", bevel=0.008)
    mb.add_box((rx_b, 1.91, 1.69), (0.42, 0.08, 2.29), "timber_rotten", bevel=0.008)
    mb.add_box((rx_b, 1.30, 2.80), (0.42, 1.136, 0.10), "timber_rotten", bevel=0.008)
    # Crooked sagging Boiler House wooden door (leaning slightly inward on one rusted hinge!)
    ang_b = math.radians(66.0); dw_b = 1.20; dh_b = 2.20
    mb.add_box((-5.34 + (dw_b * 0.5) * math.cos(ang_b), 1.93 + (dw_b * 0.5) * math.sin(ang_b), flz + dh_b * 0.5 - 0.03),
               (dw_b, 0.08, dh_b), "timber_rotten", rot_deg=(0, 4.5, 66.0), bevel=0.008)
    # Dark Smashed Bulkhead Sconce beside doorway (ZERO glow!)
    mb.add_box((-5.39, 0.36, 2.36), (0.04, 0.22, 0.30), "rust_heavy", rot_deg=(8, 0, 0), bevel=0.008)
    mb.add_cylinder((-5.38, 0.36, 2.36), (-5.28, 0.36, 2.36), 0.078, 0.065, 14, "dead_bulb")

    # 3-Step Granite & Rotting Oak Exterior Alley Stairs (walkable, rusted handrail slightly bent!)
    for st_i, (st_x, st_z) in enumerate([(-5.26, 0.52), (-4.96, 0.35), (-4.66, 0.18)]):
        mb.add_box((st_x, 1.30, st_z * 0.5), (0.30, 1.36, st_z), "stone", bevel=0.014)
        mb.add_box((st_x, 1.30, st_z + 0.015), (0.32, 1.40, 0.045), "timber_rotten", rot_deg=(0, 2.0 if st_i == 1 else 0.0, 0), bevel=0.006)
    mb.add_cylinder((-5.32, 0.64, 0.54), (-5.32, 0.64, 1.36), 0.022, 0.022, 10, "rust_heavy")
    mb.add_cylinder((-4.60, 0.64, 0.00), (-4.64, 0.60, 0.90), 0.022, 0.022, 10, "rust_heavy")
    mb.add_beam((-5.34, 0.64, 1.36), (-4.62, 0.60, 0.90), 0.042, 0.042, "rust_heavy", bevel=0.004)
    mb.add_box((-4.30, 0.45, 0.02), (2.25, 6.20, 0.04), "floor")

    # Left (-X) Wall w/ 2 Shattered Windows (front window boarded w/ crooked planks!)
    lx = x0 + wt * 0.5
    mb.add_box((lx, 0.5 * (yb0 + 0.85), bh_cz), (wt, 0.85 - yb0, bh_h), "brick")
    mb.add_box((lx, 2.40, bh_cz), (wt, 0.90, bh_h), "brick")
    mb.add_box((lx, 0.5 * (3.95 + yb1), bh_cz), (wt, yb1 - 3.95, bh_h), "brick")
    for wi, wy in enumerate((1.40, 3.40)):
        mb.add_box((lx, wy, 1.31), (wt, 1.096, 0.34), "brick")
        mb.add_box((lx, wy, 3.785), (wt, 1.096, 0.93), "brick")
        add_ruined_factory_window(mb, (lx, wy, 2.40), 1.096, 1.84, wt, "X", cols=3, rows=4, boarded=(wi == 0), seed=600 + wi)

    # Brick Gables + Breached Boiler House Slate Roof (exposing weathered rafters & 1 corrugated rust patch!)
    mb.add_gable_prism(x0 + 0.19, yc, eave_bh, 0.38, d + 0.08, 1.56, "X", "brick")
    mb.add_gable_prism(x1 - 0.19, yc, eave_bh, 0.38, d + 0.08, 1.56, "X", "brick")
    for gx in (x0 + 0.19, x1 - 0.19):
        mb.add_beam((gx, y0 - 0.06, eave_bh - 0.02), (gx, yc, eave_bh + 1.60), 0.46, 0.12, "stone", bevel=0.015)
        mb.add_beam((gx, y1 + 0.06, eave_bh - 0.02), (gx, yc, eave_bh + 1.60), 0.46, 0.12, "stone", bevel=0.015)
    add_breached_roof_slope(
        mb, (x0 + 0.32, y0 - 0.28, eave_bh - 0.12), (x1 - 0.32, y0 - 0.28, eave_bh - 0.12),
        (x1 - 0.32, yc, eave_bh + 1.40), (x0 + 0.32, yc, eave_bh + 1.40), 0.14,
        holes_uv=[(0.08, 0.68, 0.14, 0.90)], rust_patches_uv=[(0.56, 0.84, 0.28, 0.80)],
        n_u=6, n_v=4, rafter_count=8, seed=201,
    )
    add_breached_roof_slope(
        mb, (x1 - 0.32, y1 + 0.28, eave_bh - 0.12), (x0 + 0.32, y1 + 0.28, eave_bh - 0.12),
        (x0 + 0.32, yc, eave_bh + 1.40), (x1 - 0.32, yc, eave_bh + 1.40), 0.14,
        holes_uv=[(0.18, 0.72, 0.10, 0.86)], rust_patches_uv=[],
        n_u=6, n_v=4, rafter_count=8, seed=202,
    )
    # Tilted rusted ridge vent cap
    mb.add_cylinder((x0 + 1.45, yc, eave_bh + 1.32), (x0 + 1.58, yc - 0.14, eave_bh + 2.18), 0.13, 0.13, 14, "rust_heavy")

    # --- HEAVILY STRIPPED BOILER LEAN-TO SHELTER ROOF (Matches Concept Art — 65% Slate Missing, Exposed Rafters!) ---
    mb.add_box((xc, -1.60, 0.05), (4.45, 3.15, 0.10), "stone", bevel=0.018)
    for px in (-9.70, -5.70):
        mb.add_box((px, -3.05, 0.16), (0.38, 0.38, 0.32), "stone", bevel=0.018)
        mb.add_box((px, -3.05, 0.38), (0.27, 0.27, 0.16), "rust_heavy", bevel=0.01)
        mb.add_box((px, -3.05, 1.82), (0.22, 0.22, 3.00), "timber_rotten", bevel=0.012)
        if px < -7.0: mb.add_beam((px, -3.05, 2.60), (px + 0.78, -3.05, 3.30), 0.14, 0.16, "timber_rotten")
        else:         mb.add_beam((px, -3.05, 2.60), (px - 0.78, -3.05, 3.30), 0.14, 0.16, "timber_rotten")
        mb.add_beam((px, -3.05, 2.66), (px, -2.30, 3.45), 0.12, 0.14, "timber_rotten")
    mb.add_box((xc, -3.05, 3.38), (4.50, 0.24, 0.26), "timber_rotten", bevel=0.012)
    mb.add_box((xc, -0.08, 4.18), (4.50, 0.18, 0.22), "timber_rotten", bevel=0.01)
    add_breached_roof_slope(
        mb, (-10.05, -3.45, 3.36), (-5.35, -3.45, 3.36), (-5.35, 0.02, 4.30), (-10.05, 0.02, 4.30), 0.11,
        holes_uv=[(0.06, 0.86, 0.12, 0.88)], rust_patches_uv=[(0.62, 0.92, 0.45, 0.92)],
        n_u=6, n_v=4, rafter_count=9, seed=203,
    )
    # Crooked tilted boiler stovepipe stack (bent +11 deg!)
    mb.add_cylinder((-7.70, -1.65, 2.84), (-7.92, -1.88, 4.88), 0.11, 0.11, 16, "rust_heavy")
    mb.add_bolted_pipe_flange((-7.70, -1.65, 2.92), "Z", 0.11, 0.17, 0.05, 6)

    # Rusted Boiler Swept Elbow & Alley Overhead Steam Pipe (weathered/sagging!)
    bp_s, bp_e = add_pipe_elbow_90(mb, (-6.80, -1.65, 2.48), (0, -1, 0), (0, 0, -1), 0.11, 0.22, "rust_heavy", bend_segs=10, ring_segs=16)
    mb.add_cylinder((-6.80, 0.38, 2.48), bp_s, 0.11, 0.11, 16, "rust_heavy")
    mb.add_cylinder((-6.80, -1.65, 1.82), bp_e, 0.11, 0.11, 16, "rust_heavy")
    add_pipe_saddle_flange(mb, (-6.80, -1.65, 2.02), "Z", 0.11, mat_key="rust_heavy", n_bolts=8)
    add_pipe_saddle_flange(mb, (-6.80, -0.02, 2.48), "Y", 0.11, mat_key="rust_heavy", n_bolts=8)
    mb.add_cylinder((-5.78, 1.15, 3.38), (-2.80, 1.15, 3.38), 0.19, 0.19, 20, "rust_heavy")
    mb.add_bolted_pipe_flange((-5.38, 1.15, 3.38), "X", 0.19, 0.28, 0.07, 8)
    mb.add_bolted_pipe_flange((-4.30, 1.15, 3.38), "X", 0.19, 0.26, 0.07, 8)
    mb.add_bolted_pipe_flange((-3.22, 1.15, 3.38), "X", 0.19, 0.28, 0.07, 8)
    mb.add_beam((-5.42, 1.15, 3.08), (-4.95, 1.15, 3.32), 0.08, 0.08, "rust_heavy")
    mb.add_beam((-3.18, 1.15, 2.86), (-3.72, 1.15, 3.32), 0.08, 0.08, "rust_heavy")

    # --- FRACTURED TOPPLED-CROWN BRICK CHIMNEY (Top 2.3m Sheared Off w/ Jagged Brick Teeth + Dangling Iron Band!) ---
    chx, chy = -4.10, 4.00
    mb.add_box((chx, chy, 0.56), (2.16, 2.12, 1.12), "stone", bevel=0.024)
    mb.add_box((chx, chy, 1.18), (2.26, 2.22, 0.12), "stone", bevel=0.018)
    mb.add_box((-4.28, chy, 2.15), (2.36, 1.52, 1.88), "brick", bevel=0.015)
    mb.add_box((-4.28, chy, 3.14), (2.42, 1.64, 0.12), "stone", bevel=0.015)
    mb.add_box((chx, chy, 2.38), (1.76, 1.76, 2.28), "brick", bevel=0.02)
    mb.add_box((chx, chy, 3.58), (1.88, 1.88, 0.14), "brick_dark", bevel=0.016)
    # Truncated shaft rising to Z = 8.95m (instead of intact 11.50m!)
    z_brk = 8.95
    mb.add_cylinder((chx, chy, 3.60), (chx, chy, z_brk), 0.76, 0.58, 28, "brick", cap_ends=True)
    # Jagged stepped fractured brick crown crenellations around top rim (Z=8.95..9.62m!)
    rng_ch = random.Random(884)
    for k in range(14):
        a = 2.0 * math.pi * k / 14.0
        tooth_h = rng_ch.choice([0.12, 0.24, 0.38, 0.56, 0.18, 0.44, 0.64])
        if rng_ch.random() < 0.25:
            continue  # deep jagged notch!
        mb.add_box((chx + math.cos(a) * 0.48, chy + math.sin(a) * 0.48, z_brk + tooth_h * 0.45),
                   (0.24, 0.22, tooth_h), "brick" if k % 2 == 0 else "brick_dark", rot_deg=(0, 0, math.degrees(a)), bevel=0.012)
    # Rusted iron tension bands — top band snapped & hanging crooked!
    for idx_b, bz in enumerate((4.55, 5.85, 7.15, 8.35)):
        t = (bz - 3.60) / (z_brk - 3.60)
        br = 0.76 + (0.58 - 0.76) * t + 0.032
        if idx_b == 3:
            # Tilted loose iron band sagging around fractured upper shaft!
            mb.add_torus_ring((chx + 0.04, chy - 0.03, bz - 0.08), "Z", br + 0.02, 0.045, 24, 6, "rust_heavy")
        else:
            mb.add_cylinder((chx, chy, bz - 0.065), (chx, chy, bz + 0.065), br, br, 28, "rust_heavy")

    gauge_mounts = build_ruined_maintenance_room(mb)
    return mb.finalize(col), gauge_mounts


# ---------------------------------------------------------------------------
# 2. RUINED Center: Main Mechanical Workshop Hall (Breached Slate Roof, Rust Patches, Shattered Windows, Sagging Door!)
# ---------------------------------------------------------------------------
def build_ruined_main_workshop_hall(mats: dict) -> bpy.types.Object:
    col = get_collection("04_Arch_MainHall")
    mb = MeshBuilder("SM_SW_MainWorkshopHall_Ruined", mats)

    x0, x1 = -3.20, +6.60; y0, y1 = -2.60, +5.40
    xc, yc = 0.5 * (x0 + x1), 0.5 * (y0 + y1); w, d = x1 - x0, y1 - y0
    wt = 0.38; eave_z = 4.35; peak_h = 2.55

    mb.add_box((xc, yc, 0.06), (w + 0.24, d + 0.24, 0.12), "floor")
    mb.add_box((0.10, y0 - 0.24, 0.055), (3.92, 0.52, 0.11), "stone", bevel=0.02)

    # Front (-Y) Wall + Boarded Shattered Front Window + Sagging Crooked Barn Doors!
    fy = y0 + wt * 0.5
    mb.add_box((-2.425, fy, 0.54), (1.55, wt + 0.08, 1.08), "stone", bevel=0.015)
    mb.add_box((-2.425, fy, 1.12), (1.59, wt + 0.14, 0.08), "stone", bevel=0.012)
    mb.add_box((-2.425, fy, 2.755), (1.55, wt, 3.19), "brick")
    mb.add_box((4.225, fy, 0.54), (4.75, wt + 0.08, 1.08), "stone", bevel=0.015)
    mb.add_box((4.225, fy, 1.12), (4.79, wt + 0.14, 0.08), "stone", bevel=0.012)
    mb.add_box((2.70, fy, 2.755), (1.70, wt, 3.19), "brick")
    mb.add_box((5.925, fy, 2.755), (1.35, wt, 3.19), "brick")
    mb.add_box((4.40, fy, 1.24), (1.696, wt, 0.16), "brick")
    mb.add_box((4.40, fy, 3.865), (1.696, wt, 0.97), "brick")
    add_ruined_factory_window(mb, (4.40, fy, 2.35), 1.696, 2.06, wt, "Y", cols=4, rows=4, boarded=True, seed=701)

    mb.add_box((-1.65, fy, 1.98), (0.24, 0.42, 3.72), "timber_rotten", bevel=0.012)
    mb.add_box((+1.85, fy, 1.98), (0.24, 0.42, 3.72), "timber_rotten", bevel=0.012)
    mb.add_box((+0.10, fy, 3.66), (3.76, 0.44, 0.26), "timber_rotten", bevel=0.012)
    mb.add_box((xc, fy, eave_z - 0.12), (w + 0.18, 0.44, 0.26), "timber_rotten", bevel=0.012)
    for tx in (-0.80, +1.00):  # middle transom post missing/rotted out!
        mb.add_box((tx, fy, 4.02), (0.10, 0.16, 0.52), "timber_rotten")

    # Sagging Crooked Left Barn Door (hanging askew -5 deg!) & Jarred Right Barn Door
    for side, hinge_x, swing_deg, sag_deg in [(-1, -1.62, -118.0, -5.0), (+1, +1.82, +124.0, +1.5)]:
        dw = 1.68; dh = 3.44; dt = 0.09
        ang = math.radians(swing_deg); dir_x = -side
        cx_d = hinge_x + dir_x * (dw * 0.5) * math.cos(ang)
        cy_d = (y0 - 0.04) + dir_x * (dw * 0.5) * math.sin(ang)
        mb.add_box((cx_d, cy_d, 0.14 + dh * 0.5), (dw, dt, dh), "timber_rotten", rot_deg=(0, sag_deg, swing_deg), bevel=0.008)
        ux, uy = dir_x * math.cos(ang), dir_x * math.sin(ang); nx, ny = -uy * side, ux * side
        for rz in (0.42, 1.84, 3.30):
            mb.add_box((cx_d + nx * 0.055, cy_d + ny * 0.055, rz), (dw - 0.06, 0.05, 0.18), "timber", rot_deg=(0, sag_deg, swing_deg))
        for hz in (0.68, 2.98):
            mb.add_box((hinge_x + ux * 0.52 + nx * 0.065, (y0 - 0.04) + uy * 0.52 + ny * 0.065, hz), (1.02, 0.032, 0.11), "rust_heavy", rot_deg=(0, sag_deg, swing_deg))

    # Back (+Y) Wall — 3 Tall Shattered Factory Windows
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
    for wi, wx in enumerate(win_xs):
        mb.add_box((wx, by, 1.24), (ww - 0.004, wt, 0.16), "brick")
        mb.add_box((wx, by, 4.165), (ww - 0.004, wt, 0.37), "brick")
        add_ruined_factory_window(mb, (wx, by, 2.65), ww - 0.004, 2.66, wt, "Y", cols=4, rows=5, boarded=False, seed=710 + wi)

    # Left (-X) Wall & Right (+X) Wall (trimmed strictly between front/back walls — ZERO corner Z-fight!)
    lx = x0 + wt * 0.5; rx = x1 - wt * 0.5
    yp0 = y0 + wt + 0.042; yp1 = y1 - wt - 0.042; yw0 = y0 + wt + 0.072; yw1 = y1 - wt - 0.072; yb0 = y0 + wt + 0.002; yb1 = y1 - wt - 0.002
    mb.add_box((lx, 0.5 * (yp0 + yp1), 0.54), (wt + 0.08, yp1 - yp0, 1.08), "stone", bevel=0.015)
    mb.add_box((lx, 0.5 * (yw0 + yw1), 1.12), (wt + 0.14, yw1 - yw0, 0.08), "stone", bevel=0.012)
    mb.add_box((lx, 0.5 * (yb0 + yb1), 2.755), (wt, yb1 - yb0, 3.19), "brick")
    for py in (y0 + 0.16, -0.28, 2.72, y1 - 0.16):
        mb.add_box((x0 - 0.02, py, 2.20), (0.24, 0.24, 4.30), "timber_rotten", bevel=0.01)
        mb.add_box((x0 + wt + 0.08, py, 2.24), (0.22, 0.22, 4.24), "timber_rotten", bevel=0.01)

    mb.add_box((rx, 0.5 * (yp0 + -1.50), 0.54), (wt + 0.08, -1.50 - yp0, 1.08), "stone", bevel=0.015)
    mb.add_box((rx, 0.5 * (0.10 + yp1), 0.54), (wt + 0.08, yp1 - 0.10, 1.08), "stone", bevel=0.015)
    mb.add_box((rx, 0.5 * (0.10 + yw1), 1.12), (wt + 0.14, yw1 - 0.10, 0.08), "stone", bevel=0.012)
    mb.add_box((rx, -0.70, 0.36), (wt + 0.08, 1.596, 0.72), "stone", bevel=0.012)
    mb.add_box((rx, 0.5 * (yb0 + -1.50), 2.755), (wt, -1.50 - yb0, 3.19), "brick")
    mb.add_box((rx, -0.70, 3.635), (wt, 1.596, 1.43), "brick")
    mb.add_box((rx, +0.90, 2.755), (wt, 1.60, 3.19), "brick")
    mb.add_box((rx, 0.5 * (4.50 + yb1), 2.755), (wt, yb1 - 4.50, 3.19), "brick")
    mb.add_box((rx, +3.10, 1.72), (wt, 2.796, 1.12), "brick")
    mb.add_box((rx, +3.10, 4.105), (wt, 2.796, 0.49), "brick")
    add_ruined_factory_window(mb, (rx, +3.10, 3.07), 2.796, 1.58, wt, "X", cols=6, rows=3, boarded=False, seed=720)
    mb.add_box((rx, -1.50, 1.80), (0.44, 0.16, 2.18), "timber_rotten", bevel=0.01)
    mb.add_box((rx, +0.10, 1.80), (0.44, 0.16, 2.18), "timber_rotten", bevel=0.01)
    mb.add_box((rx, -0.70, 2.94), (0.44, 1.80, 0.18), "timber_rotten", bevel=0.01)
    for sx, top_z in [(6.07, 0.57), (5.77, 0.42), (5.47, 0.27)]:
        mb.add_box((sx, -0.70, top_z - 0.03), (0.30, 1.56, 0.06), "timber_rotten", bevel=0.006)
    for py in (y0 + 0.16, 0.28, 1.48, 4.72, y1 - 0.16):
        mb.add_box((x1 - wt - 0.08, py, 2.24), (0.22, 0.22, 4.24), "timber_rotten", bevel=0.01)

    # Gables (AAA Monumental Exposed Victorian Truss w/ Weathered Battens, Broken Louver Slats, Rusted Hoist Beam!)
    build_detailed_workshop_gable(mb, x0, x1, y0, -1.0, eave_z, peak_h, ruined=True, has_hoist=True)
    build_detailed_workshop_gable(mb, x0, x1, y1, +1.0, eave_z, peak_h, ruined=True, has_hoist=False)
    for ty in (y0 + 0.45, 0.05, 2.75, y1 - 0.45):
        mb.add_box((xc, ty, eave_z), (w - 0.25, 0.24, 0.28), "timber_rotten", bevel=0.012)
        mb.add_box((xc, ty, eave_z + peak_h * 0.5), (0.22, 0.22, peak_h - 0.10), "timber_rotten", bevel=0.01)
        mb.add_beam((x0 + 0.15, ty, eave_z + 0.08), (xc, ty, eave_z + peak_h - 0.08), 0.20, 0.24, "timber_rotten")
        mb.add_beam((x1 - 0.15, ty, eave_z + 0.08), (xc, ty, eave_z + peak_h - 0.08), 0.20, 0.24, "timber_rotten")
        mb.add_beam((xc, ty, eave_z + 0.20), (xc - 2.35, ty, eave_z + 1.28), 0.15, 0.18, "timber_rotten")
        mb.add_beam((xc, ty, eave_z + 0.20), (xc + 2.35, ty, eave_z + 1.28), 0.15, 0.18, "timber_rotten")
        mb.add_beam((x0 + 0.35, ty, eave_z - 0.95), (x0 + 1.35, ty, eave_z - 0.05), 0.16, 0.18, "timber_rotten")
        mb.add_beam((x1 - 0.35, ty, eave_z - 0.95), (x1 - 1.35, ty, eave_z - 0.05), 0.16, 0.18, "timber_rotten")
        mb.add_box((xc, ty, eave_z + 0.10), (0.38, 0.29, 0.42), "rust_heavy", bevel=0.008)
    for px, pz in [(xc, eave_z + peak_h - 0.06), (xc - 2.35, eave_z + 1.28), (xc + 2.35, eave_z + 1.28), (x0 + 0.13, eave_z + 0.09), (x1 - 0.13, eave_z + 0.09)]:
        mb.add_box((px, yc, pz), (0.18, d + 0.95, 0.20), "timber_rotten", bevel=0.01)

    ov_y = 0.52; ov_x = 0.48; eave_drop = ov_x * (peak_h / (w * 0.5))
    # Left (-X) Main Roof Slope: dramatic breach over Drop-Hammer/Forge + corrugated rust iron patch!
    add_breached_roof_slope(
        mb, (x0 - ov_x, y0 - ov_y, eave_z - eave_drop), (x0 - ov_x, y1 + ov_y, eave_z - eave_drop),
        (xc, y1 + ov_y, eave_z + peak_h), (xc, y0 - ov_y, eave_z + peak_h), 0.16,
        holes_uv=[(0.16, 0.48, 0.20, 0.85), (0.68, 0.88, 0.30, 0.78)],
        rust_patches_uv=[(0.42, 0.66, 0.22, 0.76)],
        n_u=8, n_v=4, rafter_count=12, seed=301,
    )
    # Right (+X) Main Roof Slope (prominently visible in front 3/4 hero view!): 2 huge daylight breaches + 2 corrugated rust sheets!
    add_breached_roof_slope(
        mb, (x1 + ov_x, y1 + ov_y, eave_z - eave_drop), (x1 + ov_x, y0 - ov_y, eave_z - eave_drop),
        (xc, y0 - ov_y, eave_z + peak_h), (xc, y1 + ov_y, eave_z + peak_h), 0.16,
        holes_uv=[(0.18, 0.46, 0.16, 0.84), (0.58, 0.86, 0.24, 0.86)],
        rust_patches_uv=[(0.38, 0.62, 0.18, 0.72), (0.48, 0.68, 0.52, 0.94)],
        n_u=8, n_v=4, rafter_count=12, seed=302,
    )
    mb.add_box((xc, yc, eave_z + peak_h + 0.16), (0.28, d + 2 * ov_y + 0.04, 0.16), "rust_heavy", bevel=0.015)

    # Damaged Clerestory Roof Monitor (missing louver slats, breached right roof slope, crooked rusted vent stack!)
    mw = 2.40; md = 4.90; mz0 = eave_z + peak_h - 0.55; mz1 = eave_z + peak_h + 0.72
    mb.add_box((xc, yc - md * 0.5 + 0.12, 0.5 * (mz0 + mz1)), (mw, 0.22, mz1 - mz0), "timber_rotten")
    mb.add_box((xc, yc + md * 0.5 - 0.12, 0.5 * (mz0 + mz1)), (mw, 0.22, mz1 - mz0), "timber_rotten")
    for side in (-1, +1):
        lx_m = xc + side * (mw * 0.5 - 0.10)
        for py in (yc - md * 0.5 + 0.15, yc - 0.85, yc + 0.85, yc + md * 0.5 - 0.15):
            mb.add_box((lx_m, py, 0.5 * (mz0 + mz1)), (0.16, 0.16, mz1 - mz0), "timber_rotten")
        for lz in (mz0 + 0.28, mz0 + 0.76):  # half of louver slats rotted/missing!
            mb.add_box((lx_m, yc, lz), (0.10, md - 0.30, 0.08), "timber_rotten", rot_deg=(0, side * 28.0, 0))
    mb.add_gable_prism(xc, yc - md * 0.5 + 0.12, mz1, mw, 0.22, 0.56, "Y", "timber_light")
    mb.add_gable_prism(xc, yc + md * 0.5 - 0.12, mz1, mw, 0.22, 0.56, "Y", "timber_light")
    for my_g, msgn in [(yc - md * 0.5, -1.0), (yc + md * 0.5, +1.0)]:
        mb.add_box((xc, my_g + msgn * 0.02, mz1), (mw + 0.16, 0.14, 0.12), "timber_rotten", bevel=0.008)
        mb.add_box((xc, my_g + msgn * 0.02, mz1 + 0.28), (0.14, 0.14, 0.52), "timber_rotten", bevel=0.006, uv_rot90=True)
        mb.add_beam((xc - mw * 0.5 - 0.22, my_g + msgn * 0.22, mz1 - 0.10), (xc, my_g + msgn * 0.22, mz1 + 0.54), 0.08, 0.14, "timber_rotten")
        mb.add_beam((xc + mw * 0.5 + 0.22, my_g + msgn * 0.22, mz1 - 0.10), (xc, my_g + msgn * 0.22, mz1 + 0.54), 0.08, 0.14, "timber_rotten")
    mb.add_box((xc, yc, mz1 + 0.44), (0.14, md + 0.72, 0.16), "timber_rotten", bevel=0.008)
    add_breached_roof_slope(
        mb, (xc - mw * 0.5 - 0.28, yc - md * 0.5 - 0.28, mz1 - 0.12), (xc - mw * 0.5 - 0.28, yc + md * 0.5 + 0.28, mz1 - 0.12),
        (xc, yc + md * 0.5 + 0.28, mz1 + 0.56), (xc, yc - md * 0.5 - 0.28, mz1 + 0.56), 0.12,
        holes_uv=[(0.30, 0.72, 0.15, 0.85)], rust_patches_uv=[], n_u=5, n_v=2, rafter_count=6, seed=303,
    )
    add_breached_roof_slope(
        mb, (xc + mw * 0.5 + 0.28, yc + md * 0.5 + 0.28, mz1 - 0.12), (xc + mw * 0.5 + 0.28, yc - md * 0.5 - 0.28, mz1 - 0.12),
        (xc, yc - md * 0.5 - 0.28, mz1 + 0.56), (xc, yc + md * 0.5 + 0.28, mz1 + 0.56), 0.12,
        holes_uv=[(0.12, 0.55, 0.15, 0.85)], rust_patches_uv=[(0.48, 0.82, 0.20, 0.85)], n_u=5, n_v=2, rafter_count=6, seed=304,
    )
    # One rusted vent pipe tilted crooked, other stub broken!
    mb.add_cylinder((xc + 1.25, -0.35, eave_z + 1.65), (xc + 1.52, -0.58, eave_z + 3.25), 0.19, 0.17, 16, "rust_heavy")
    mb.add_cylinder((xc + 1.25, +3.05, eave_z + 1.65), (xc + 1.25, +3.05, eave_z + 2.45), 0.19, 0.18, 16, "rust_heavy")

    return mb.finalize(col)


# ---------------------------------------------------------------------------
# 3. RUINED Right Wing: Weathered Loading Porch (Breached Roof, Broken Handrails, Cracked Deck & Stairs!)
# ---------------------------------------------------------------------------
def build_ruined_loading_porch(mats: dict) -> bpy.types.Object:
    col = get_collection("05_Arch_LoadingPorch")
    mb = MeshBuilder("SM_SW_LoadingPorch_Ruined", mats)
    x0, x1 = +6.60, +10.20; y0, y1 = -2.50, +4.90
    xc, yc = 0.5 * (x0 + x1), 0.5 * (y0 + y1); deck_z = 0.72

    for px in (6.80, 8.40, 10.02):
        for py in (-2.32, +0.05, +2.45, +4.72):
            mb.add_box((px, py, 0.31), (0.40, 0.40, 0.62), "stone", bevel=0.018)
    mb.add_box((xc, y0 + 0.12, deck_z - 0.16), (x1 - x0, 0.22, 0.22), "timber_rotten", bevel=0.01)
    mb.add_box((xc, y1 - 0.12, deck_z - 0.16), (x1 - x0, 0.22, 0.22), "timber_rotten", bevel=0.01)
    mb.add_box((x1 - 0.12, yc, deck_z - 0.16), (0.22, y1 - y0, 0.22), "timber_rotten", bevel=0.01)
    # Deck planks (crisp bleached weathered oak `timber_light` + 2 patched hardwood planks -> bold contrast vs dark beams!)
    n_planks = 28; pw = (y1 - y0) / n_planks
    for i in range(n_planks):
        if i == 23:
            continue  # rotted missing rear plank!
        tilt = 2.5 if i in (7, 16) else 0.0
        p_mat = "fine_wood" if i in (5, 14) else "timber_light"
        mb.add_box((xc, y0 + (i + 0.5) * pw, deck_z - 0.03), (x1 - x0 + 0.06, pw - 0.018, 0.06),
                   p_mat, rot_deg=(0, tilt, 0), bevel=0.006, uv_rot90=(p_mat == "fine_wood"), plank_uv_idx=i)
    for cy_c in (y0 + 0.06, y1 - 0.06):
        mb.add_box((x1 + 0.01, cy_c, deck_z - 0.16), (0.04, 0.24, 0.24), "rust_heavy", bevel=0.004)

    post_ys = [-2.32, +0.05, +2.45, +4.72]
    for idx, py in enumerate(post_ys):
        mb.add_box((10.02, py, deck_z + 0.08), (0.25, 0.25, 0.14), "rust_heavy", bevel=0.008)
        mb.add_box((10.02, py, deck_z + 1.36), (0.20, 0.20, 2.72), "timber_rotten", bevel=0.01)
        if idx < len(post_ys) - 1: mb.add_beam((10.02, py, deck_z + 2.12), (10.02, py + 0.58, deck_z + 2.68), 0.12, 0.14, "timber_rotten")
        if idx > 0 and idx != 2:   mb.add_beam((10.02, py, deck_z + 2.12), (10.02, py - 0.58, deck_z + 2.68), 0.12, 0.14, "timber_rotten")
    mb.add_box((10.02, yc, deck_z + 2.76), (0.22, y1 - y0 + 0.40, 0.24), "timber_rotten", bevel=0.01)

    # Broken/snapped Porch Handrails (middle bay rail snapped hanging diagonally!)
    mb.add_box((xc, y1 - 0.10, deck_z + 0.92), (x1 - x0, 0.10, 0.10), "timber_rotten", bevel=0.006)
    mb.add_beam((10.02, 0.12, deck_z + 0.92), (10.02, 1.35, deck_z + 0.18), 0.10, 0.10, "timber_rotten")  # snapped sagging rail!
    mb.add_box((10.02, 3.60, deck_z + 0.92), (0.10, 2.25, 0.10), "timber_rotten", bevel=0.006)
    for sub in (-0.75, +0.75): mb.add_box((10.02, 3.60 + sub, deck_z + 0.46), (0.07, 0.07, 0.88), "timber_rotten")

    # Breached Porch Slate Roof w/ Exposed Rafters & Corrugated Rust Patch!
    add_breached_roof_slope(
        mb, (10.72, y1 + 0.42, 3.30), (10.72, y0 - 0.42, 3.30),
        (6.55, y0 - 0.42, 4.38), (6.55, y1 + 0.42, 4.38), 0.13,
        holes_uv=[(0.22, 0.58, 0.14, 0.86)], rust_patches_uv=[(0.52, 0.78, 0.22, 0.82)],
        n_u=7, n_v=3, rafter_count=10, seed=305,
    )
    # Weathered Porch Stairs & High-Detail Beveled-Plank Loading Ramp!
    for s in range(4):
        sh = 0.18 * (s + 1); sy = -3.60 + s * 0.30
        mb.add_box((7.52, sy, sh - 0.04), (1.56, 0.32, 0.08), "timber_light", rot_deg=(0, -3.0 if s == 1 else 0.0, 0), bevel=0.006, plank_uv_idx=s)
        mb.add_box((7.52, sy - 0.15, sh - 0.002), (1.56, 0.032, 0.014), "rust_heavy")
        mb.add_box((7.52, sy + 0.12, sh * 0.5), (1.52, 0.06, sh), "timber_rotten")
    mb.add_beam((6.76, -3.72, 0.08), (6.76, -2.50, 0.70), 0.10, 0.20, "timber_rotten")
    mb.add_beam((8.28, -3.72, 0.08), (8.28, -2.50, 0.70), 0.10, 0.20, "timber_rotten")
    build_detailed_loading_porch_ramp(mb, 8.42, 10.16, -5.45, -2.50, 0.0, deck_z, ruined=True)
    return mb.finalize(col)


# ---------------------------------------------------------------------------
# 4. RUINED Interior Kit (Dead Forge, Cold Anvil, Sheared Pipe, Snapped Belts, Ransacked Desks & Dead Lamps!)
# ---------------------------------------------------------------------------
def build_ruined_interior_kit(mats: dict) -> tuple[bpy.types.Object, list[dict]]:
    col = get_collection("06_Interior_MachineryAndForge")
    mb = MeshBuilder("SM_SW_InteriorForgeAndDriveKit_Ruined", mats)
    flz = 0.12

    build_ruined_forge_hearth(mb, flz=flz)

    # Abandoned Drop-Hammer: cold dark corroded blank FLUSH on anvil (Z=1.055m!), fallen tongs on floor, SHEARED steam pipe!
    hx, hy = -2.02, +1.15
    mb.add_box((hx, hy, flz + 0.06), (1.24, 2.54, 0.12), "timber_rotten", bevel=0.012)
    mb.add_box((hx, hy, flz + 0.125), (1.14, 2.44, 0.03), "rust_heavy", bevel=0.006)
    # Cold rusted abandoned sword blank lying flush on anvil face Z=1.055m (ZERO glow!) + fallen tongs on floor!
    mb.add_box((hx - 0.04, hy + 0.02, 1.066), (0.44, 0.074, 0.022), "rust_heavy", rot_deg=(0, 0, -11), bevel=0.006)
    mb.add_beam((hx + 0.72, hy - 0.25, flz + 0.014), (hx + 1.25, hy - 0.05, flz + 0.014), 0.018, 0.014, "rust_heavy")
    mb.add_beam((hx + 0.72, hy - 0.22, flz + 0.014), (hx + 1.22, hy + 0.04, flz + 0.014), 0.018, 0.014, "rust_heavy")
    # SHEARED Overhead Steam Pipe: wall stub + broken pipe segment dangling crooked at 28 deg!
    add_pipe_saddle_flange(mb, (-2.80, hy, 3.38), "X", 0.14, mat_key="rust_heavy", n_bolts=8)
    mb.add_cylinder((-2.86, hy, 3.38), (-2.38, hy, 3.38), 0.135, 0.130, 16, "rust_heavy")
    add_valve_body_and_wheel(mb, (-2.50, hy, 3.38), (-2.50, hy - 0.24, 3.38), "X", "Y", 0.13, 0.14, "rust_heavy", "copper")
    # Bent copper siphon tube connecting valve body cleanly into tilted Meshy gauge neck (ZERO floating!)
    mb.add_cylinder((-2.48, hy - 0.08, 3.38), (-2.46, hy - 0.22, 3.46), 0.016, 0.016, 10, "copper")
    mb.add_cylinder((-2.46, hy - 0.22, 3.46), (-2.44, hy - 0.24, 3.55), 0.016, 0.016, 10, "copper")
    mb.add_cylinder((-2.44, hy - 0.24, 3.51), (-2.44, hy - 0.24, 3.56), 0.026, 0.026, 6, "brass")
    mb.add_cylinder((hx, hy, 3.06), (hx + 0.16, hy - 0.14, 3.44), 0.115, 0.115, 16, "rust_heavy")  # snapped crooked top stub!
    extra_gauges = [{"name": "SM_SW_MeshyPressureGauge_RuinedHammer", "loc": (-2.44, hy - 0.24, 3.64), "rot_deg": (10.0, -14.0, +42.0), "scale": 0.92}]

    # Centered Metal Lathe Overhead Line-Shaft w/ SNAPPED HANGING LEATHER DRIVE BELT & TIPPED STOOL!
    sh_y = +1.44; sh_z = 4.02
    mb.add_cylinder((-0.65, sh_y, sh_z), (+5.65, sh_y, sh_z), 0.045, 0.045, 16, "rust_heavy")
    mb.add_box((2.50, sh_y, 4.30), (6.50, 0.22, 0.16), "timber_rotten", bevel=0.01)
    for bx_s in (-0.35, +2.50, +5.35):
        mb.add_box((bx_s, 1.40, 4.36), (0.18, 2.72, 0.18), "timber_rotten", bevel=0.008)
    for hang_x in (-0.35, +1.25, +3.35, +5.35):
        mb.add_box((hang_x, sh_y, 4.16), (0.14, 0.24, 0.34), "rust_heavy", bevel=0.008)
    for pul_x, pul_r in [(+0.25, 0.30), (+2.67, 0.34), (+3.95, 0.28), (+4.90, 0.26)]:
        mb.add_torus_ring((pul_x, sh_y, sh_z), "X", pul_r, 0.052, 22, 8, "rust_heavy")
        mb.add_cylinder((pul_x - 0.085, sh_y, sh_z), (pul_x + 0.085, sh_y, sh_z), 0.092, 0.092, 14, "rust_heavy")
        for sp in range(6):
            a = math.radians(sp * 60.0)
            mb.add_beam((pul_x, sh_y, sh_z), (pul_x, sh_y + math.cos(a) * pul_r, sh_z + math.sin(a) * pul_r), 0.034, 0.034, "rust_heavy", bevel=0.0)
    # SNAPPED Leather Drive Belt: upper torn half hanging limp from overhead pulley + lower dead coiled strap on flagstones!
    mb.add_beam((+2.67, sh_y - 0.33, sh_z), (+2.67, sh_y - 0.44, 2.55), 0.082, 0.018, "leather", bevel=0.0)  # torn dangling upper strap!
    mb.add_beam((+2.67, sh_y + 0.33, sh_z), (+2.67, sh_y + 0.42, 2.95), 0.082, 0.018, "leather", bevel=0.0)
    mb.add_torus_ring((+2.82, +0.76, flz + 0.025), "Z", 0.16, 0.022, 18, 8, "leather")  # snapped belt coiled on floor!
    add_tipped_stool(mb, +3.62, +1.18, flz, yaw_deg=-42.0)

    # Ransacked Back-Wall Drafting Desk, Gunsmith Bench, Supply Chest & Dead Extinguished Lamps!
    build_ruined_engineer_drafting_desk_mainhall(mb, flz=flz)
    build_ruined_gunsmith_bench(mb, flz=flz)
    mb.add_box((+4.40, -1.78, flz + 0.34), (1.30, 0.68, 0.68), "timber_rotten", bevel=0.012)
    mb.add_box((+4.40, -1.94, flz + 0.78), (1.36, 0.74, 0.07), "timber_rotten", rot_deg=(+24, 0, 0), bevel=0.01)  # pried-open chest lid!
    build_ruined_dead_lighting(mb)

    return mb.finalize(col), extra_gauges


# ---------------------------------------------------------------------------
# 5. RUINED Yard Kit (Collapsed Cart w/ Popped Wheel, Broken Fences, Tipped Barrels & Tumbled Firewood!)
# ---------------------------------------------------------------------------
def build_ruined_yard_kit(mats: dict) -> bpy.types.Object:
    col = get_collection("07_Yard_FenceCartAndCargo")
    mb = MeshBuilder("SM_SW_YardStructuresAndCargo_Ruined", mats)

    # Half-Collapsed Coal Bunker (roof collapsed crooked onto rear posts!)
    cx, cy = -0.85, -6.95; bw, bd = 3.20, 2.52
    mb.add_box((cx, cy - bd * 0.5, 0.32), (bw, 0.12, 0.64), "timber_rotten", bevel=0.008)
    mb.add_box((cx, cy + bd * 0.5, 0.32), (bw, 0.12, 0.64), "timber_rotten", bevel=0.008)
    mb.add_box((cx - bw * 0.5, cy, 0.32), (0.12, bd, 0.64), "timber_rotten", bevel=0.008)
    mb.add_box((cx + bw * 0.5, cy, 0.32), (0.12, bd, 0.64), "timber_rotten", bevel=0.008)
    for dx, dh_col in [(-bw * 0.5 + 0.10, 1.55), (+bw * 0.5 - 0.10, 1.92)]:
        mb.add_box((cx + dx, cy - bd * 0.5 + 0.10, dh_col * 0.5), (0.16, 0.16, dh_col), "timber_rotten", rot_deg=(6 if dx < 0 else 0, 0, 0))
        mb.add_box((cx + dx, cy + bd * 0.5 - 0.10, 1.12), (0.16, 0.16, 2.24), "timber_rotten")
    mb.add_sloped_roof_plane((cx - bw * 0.5 - 0.35, cy - bd * 0.5 - 0.30, 1.48), (cx + bw * 0.5 + 0.35, cy - bd * 0.5 - 0.30, 1.96),
                             (cx + bw * 0.5 + 0.35, cy + bd * 0.5 + 0.30, 2.34), (cx - bw * 0.5 - 0.35, cy + bd * 0.5 + 0.30, 1.88),
                             0.09, "timber_rotten", "timber_rotten")

    # Broken Perimeter Timber Fences (leaning posts + snapped fallen rails lying on yard!)
    def add_broken_fence(pts, broken_idxs: set[int]):
        rng = random.Random(len(pts) * 31)
        for i, (px, py) in enumerate(pts):
            lean = rng.uniform(-11, 11) if i in broken_idxs else rng.uniform(-3, 3)
            mb.add_box((px, py, 0.58), (0.14, 0.14, 1.20), "timber_rotten", rot_deg=(lean, rng.uniform(-5, 5), 0), bevel=0.008)
            if i < len(pts) - 1:
                nx, ny = pts[i + 1]
                if i in broken_idxs:
                    # Fallen snapped rail resting on ground!
                    mb.add_beam((px, py, 0.42), (0.5 * (px + nx), 0.5 * (py + ny) - 0.25, 0.06), 0.08, 0.12, "timber_rotten")
                else:
                    for rz in (0.48, 0.96): mb.add_beam((px, py, rz), (nx, ny, rz), 0.08, 0.12, "timber_rotten")

    add_broken_fence([(-4.5, -8.45), (-2.3, -8.45), (-0.1, -8.45), (+2.1, -8.45), (+4.3, -8.45), (+6.3, -8.45), (+6.3, -6.20), (+6.3, -4.50)], {1, 4, 6})
    add_broken_fence([(+11.8, -4.40), (+12.4, -2.00), (+12.4, +0.80), (+12.4, +3.60)], {1})

    # COLLAPSED High-Detail Victorian Slatted-Hardwood Cargo Cart (shifted 0.55m SE cleanly clear of ramp silhouette!)
    build_detailed_cargo_cart(mb, 9.30, -7.45, -34.0, ruined=True)
    # Popped-off spoked wooden wheel w/ weathered forged-iron tire lying flat cleanly beside collapsed axle (ZERO shaft/milestone clip!)
    pw_x, pw_y = 10.95, -7.25
    mb.add_torus_ring((pw_x, pw_y, 0.055), "Z", 0.41, 0.032, 20, 8, "forge_iron")
    mb.add_torus_ring((pw_x, pw_y, 0.055), "Z", 0.365, 0.032, 20, 8, "timber_light")
    for sp in range(8):
        a = math.radians(sp * 45.0)
        mb.add_beam((pw_x, pw_y, 0.055), (pw_x + math.cos(a) * 0.36, pw_y + math.sin(a) * 0.36, 0.055), 0.040, 0.040, "fine_wood", bevel=0.0)
    mb.add_cylinder((pw_x, pw_y, 0.0), (pw_x, pw_y, 0.14), 0.088, 0.088, 14, "forge_iron")
    # Spilled rusted gears & crate cleanly spaced beside collapsed cart (zero clipping!)
    add_framed_crate(mb, 7.45, -7.75, 0.0, 0.74, 0.68, 0.56, yaw=32.0)
    add_spur_gear(mb, (7.05, -6.85, 0.032), 0.24, 0.055, 16, "rust_heavy", "Z")
    add_spur_gear(mb, (7.45, -6.58, 0.028), 0.18, 0.048, 12, "rust_heavy", "Z")

    # Tipped Barrels, Scattered Crates & Half-Collapsed Firewood Rack w/ Spilled Oak Logs!
    add_framed_crate(mb, +2.55, -6.55, 0.0, 0.82, 0.72, 0.64, yaw=22.0)
    add_framed_crate(mb, +4.15, -6.45, 0.0, 0.88, 0.78, 0.72, yaw=-36.0)
    add_tipped_barrel(mb, +3.55, -5.55, 0.0, yaw_deg=48.0)
    add_hero_barrel(mb, +5.80, -3.20, 0.0)
    add_tipped_barrel(mb, -5.45, -3.75, 0.0, yaw_deg=-25.0)
    # Loading Porch abandoned crates & tipped barrel
    add_framed_crate(mb, +8.45, +2.65, 0.72, 0.85, 0.76, 0.68, yaw=18.0)
    add_tipped_barrel(mb, +7.55, +4.10, 0.72, yaw_deg=62.0)

    # Half-Collapsed Firewood Rack on left yard (-10.78, -1.60) w/ 12 tumbled logs scattered cleanly on ground!
    fx_w, fy_w = -10.78, -1.60
    mb.add_box((fx_w - 0.30, fy_w, 0.055), (0.10, 1.80, 0.11), "timber_rotten")
    mb.add_box((fx_w + 0.30, fy_w, 0.055), (0.10, 1.80, 0.11), "timber_rotten")
    mb.add_box((fx_w - 0.32, fy_w - 0.87, 0.50), (0.09, 0.09, 1.00), "timber_rotten", rot_deg=(12, 0, 0))
    mb.add_box((fx_w + 0.32, fy_w + 0.87, 0.42), (0.09, 0.09, 0.84), "timber_rotten", rot_deg=(-22, 8, 0))
    rng_fw = random.Random(4421)
    for k in range(10):
        lx_o = fx_w + rng_fw.uniform(-0.85, 0.45); ly_o = fy_w + rng_fw.uniform(-0.95, 0.95)
        ya = math.radians(rng_fw.uniform(-35, 35)); hl = 0.44
        mb.add_cylinder((lx_o - math.cos(ya) * hl, ly_o - math.sin(ya) * hl, 0.105),
                        (lx_o + math.cos(ya) * hl, ly_o + math.sin(ya) * hl, 0.105), 0.102, 0.096, 10, "log_bark")

    return mb.finalize(col)


# ---------------------------------------------------------------------------
# 6. DEDICATED RUINED FOLIAGE, IVY VINES & ROOF-BREACH DEBRIS (Separate FBX for UE5 Toggle!)
# ---------------------------------------------------------------------------
def build_ruined_foliage_and_debris(mats: dict) -> bpy.types.Object:
    col = get_collection("08_Ruined_FoliageAndDebris")
    mb = MeshBuilder("SM_SW_RuinedFoliageAndDebris", mats)

    # 1. 14 Rich 3D Climbing Ivy Vine Clusters creeping up Boiler House, Chimney, Main Hall & Porch!
    ivy_spots = [
        # Boiler House left (-X) brick wall & plinth (just like the ruined concept art!)
        ((-10.04, +0.65, 0.0), (-1, 0, 0), 1.35, 3.65, 11, 5),
        ((-10.04, +2.45, 0.0), (-1, 0, 0), 1.40, 3.85, 12, 5),
        ((-10.04, +4.15, 0.0), (-1, 0, 0), 1.20, 3.20, 13, 4),
        # Boiler House front (-Y) brick wall behind boiler
        ((-8.85, -0.04, 0.10), (0, -1, 0), 1.45, 2.85, 14, 4),
        ((-6.15, -0.04, 0.10), (0, -1, 0), 1.15, 3.10, 15, 4),
        # Fractured Brick Chimney base & lower shaft
        ((-4.10, +5.10, 0.0),  (0, +1, 0), 1.50, 4.20, 16, 5),
        ((-5.18, +4.00, 0.0),  (-1, 0, 0), 1.25, 3.60, 17, 4),
        # Main Hall front (-Y) brick corners & porch posts (lush creeping vines!)
        ((-2.45, -2.64, 0.0),  (0, -1, 0), 1.35, 3.45, 18, 5),
        ((+2.85, -2.64, 0.0),  (0, -1, 0), 1.35, 3.30, 25, 5),
        ((+5.95, -2.64, 0.0),  (0, -1, 0), 1.25, 3.15, 19, 4),
        ((+10.04, -2.32, 0.72),(+1, 0, 0), 0.55, 2.75, 20, 4),
        ((+10.04, +0.05, 0.72),(+1, 0, 0), 0.50, 2.65, 26, 3),
        ((+10.04, +4.72, 0.72),(+1, 0, 0), 0.55, 2.65, 21, 3),
        # Main Hall back (+Y) brick piers
        ((+0.55, +5.44, 0.0),  (0, +1, 0), 1.25, 3.25, 22, 4),
        ((+3.15, +5.44, 0.0),  (0, +1, 0), 1.25, 2.90, 23, 4),
        # Creeping IN through the broken Boiler House -X rear window!
        ((-9.62, +3.35, 1.55), (+1, 0, 0), 0.85, 1.35, 24, 3),
    ]
    for bp, nrm, sw, ch, sd, nst in ivy_spots:
        add_climbing_ivy_cluster(mb, bp, nrm, sw, ch, seed=sd, n_stems=nst)

    # 2. (2026-12-22 User Rule) Removed all 40 unapproved low-poly procedural `add_weed_fern_tuft` clumps!
    #    Only verified high-fidelity assets (Meshy / Colab Direct3D / approved formal library) & user-approved props allowed.

    # 3. Grounded Fallen Rafters, Broken Roof Slate Shingles & Scattered Red Bricks beneath Roof Breaches & Chimney!
    # Inside Main Hall under the 3 roof holes (keeping clear walkable paths around centered Lathe!)
    add_scattered_rubble_and_slates(mb, (+0.15, +3.10, 0.12), 0.75, 0.65, n_bricks=10, n_slates=14, include_beams=1, seed=801)
    add_scattered_rubble_and_slates(mb, (+4.15, +0.65, 0.12), 0.75, 0.75, n_bricks=8,  n_slates=14, include_beams=1, seed=802)
    add_scattered_rubble_and_slates(mb, (+0.55, -0.75, 0.12), 0.85, 0.65, n_bricks=8,  n_slates=12, include_beams=0, seed=803)
    # Inside Boiler House under broken roof & window
    add_scattered_rubble_and_slates(mb, (-7.85, +2.35, 0.54), 0.65, 0.65, n_bricks=8,  n_slates=10, include_beams=0, seed=804)
    # Exterior fallen chimney bricks & shelter roof slates
    add_scattered_rubble_and_slates(mb, (-4.10, +5.85, 0.00), 1.35, 1.05, n_bricks=24, n_slates=10, include_beams=0, seed=805)
    add_scattered_rubble_and_slates(mb, (-7.80, -3.85, 0.00), 1.45, 0.75, n_bricks=8,  n_slates=16, include_beams=1, seed=806)
    add_scattered_rubble_and_slates(mb, (+8.50, -0.80, 0.72), 0.95, 0.85, n_bricks=4,  n_slates=12, include_beams=0, seed=807)

    return mb.finalize(col)


# ---------------------------------------------------------------------------
# 7. Moody Overcast Forest Daylight Preview Ground (ZERO Artificial Lights!) + 9-View OptiX QA
# ---------------------------------------------------------------------------
def build_ruined_ground_and_sky(mats: dict) -> None:
    col = get_collection("09_Preview_SiteGroundAndSky")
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
            if -6.0 < x < 16.0: z -= 0.055 * rut
            row.append(bm.verts.new(Vector((x, y, z))))
        verts.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i])); f.smooth = True
            for lp in f.loops: lp[uv].uv = (lp.vert.co.x, lp.vert.co.y)
    me = bpy.data.meshes.new("PreviewSiteGround"); bm.to_mesh(me); bm.free(); me.materials.append(mats["yard_ruined"])
    col.objects.link(bpy.data.objects.new("PreviewSiteGround", me))

    # Moody Cool-Golden Overcast Misty Forest Daylight (ZERO artificial interior lights -> pure dramatic sunbeams through roof breaches!)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("RedridgeRuinedMistSky"); scene.world.use_nodes = True
    wnt = scene.world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground"); wbg.inputs["Strength"].default_value = 0.22
    sky = wnt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"; sky.sun_disc = True
    sky.sun_elevation = math.radians(26.0); sky.sun_rotation = math.radians(142.0); sky.air_density = 1.95
    if hasattr(sky, "aerosol_density"): sky.aerosol_density = 2.60
    wnt.links.new(sky.outputs["Color"], wbg.inputs["Color"]); wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])


def render_9_ruined_qa() -> None:
    scene = bpy.context.scene
    col = get_collection("09_Preview_SiteGroundAndSky")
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
        ("01_ext_hero",     Vector((+14.8, -18.2, 6.80)), Vector((-0.60, +0.40, 2.85)), 28.0, -0.18),
        ("02_ext_boiler",   Vector((-15.2, -9.8, 3.60)),  Vector((-7.80, +0.60, 2.25)), 28.0, -0.15),
        ("03_ext_rear",     Vector((-12.8, +14.8, 5.80)), Vector((-1.50, +2.80, 3.40)), 26.0, -0.18),
        ("04_hall_center",  Vector((-0.35, -1.65, 2.25)), Vector((+2.15, +2.55, 1.45)), 24.0, +1.15),
        ("05_hall_forge",   Vector((+1.55, -0.55, 2.05)), Vector((-2.05, +2.25, 1.65)), 26.0, +1.15),
        ("06_hall_desk",    Vector((+0.65, +1.85, 2.05)), Vector((+3.95, +3.75, 1.45)), 24.0, +1.25),
        ("07_maint_room",   Vector((-6.15, +1.25, 2.05)), Vector((-8.55, +2.30, 1.45)), 22.0, +1.85),
        ("08_yard_porch",   Vector((+5.20, -11.8, 3.85)), Vector((+7.80, -3.50, 1.15)), 28.0, -0.18),
        ("09_top_overview", Vector((+0.50, -21.5, 18.5)), Vector((+0.00, +0.20, 1.20)), 26.0, -0.22),
    ]
    import os
    if os.environ.get("SW_FAST_R2_QA") == "1":
        views = [
            ("r2_gable", Vector((+4.20, -11.2, 5.20)), Vector((+1.70, -2.50, 5.35)), 34.0, -0.15),
            ("r2_porch_cart", Vector((+13.4, -12.6, 3.60)), Vector((+9.10, -5.05, 0.85)), 34.0, -0.14),
        ]
    for vtag, cloc, ctgt, lens, exp in views:
        cam_d.lens = lens; cam_o.location = cloc
        cam_o.rotation_euler = (ctgt - cloc).to_track_quat("-Z", "Y").to_euler()
        scene.view_settings.exposure = exp
        scene.render.filepath = str(REV_DIR / f"_ruined_v1_{vtag}.png")
        bpy.ops.render.render(write_still=True)


def main() -> None:
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = build_ruined_material_library()

    # 1. Build Ruined Architecture, Ransacked Interiors, Collapsed Yard & 3D Ivy/Debris!
    _, bh_gauges = build_ruined_boiler_house_and_chimney(mats)
    build_ruined_main_workshop_hall(mats)
    build_ruined_loading_porch(mats)
    _, hall_gauges = build_ruined_interior_kit(mats)
    build_ruined_yard_kit(mats)
    build_ruined_foliage_and_debris(mats)

    # 2. Append 3 Meshy Heroes + 4 Reused Meshy Pressure Gauges & Apply Heavy Oxidized Rust/Dust Patina Override!
    col_heroes = get_collection("01_Heroes_Meshy")
    h1 = append_asset_object(PBR_DIR / "SM_SW_SteamBoiler.blend",     "SM_SW_SteamBoiler",     col_heroes, (-7.70, -1.65, 0.10), rot_z_deg=0.0,   scale=1.0)
    h2 = append_asset_object(PBR_DIR / "SM_SW_SteamDropHammer.blend", "SM_SW_SteamDropHammer", col_heroes, (-2.02, +1.15, 0.24), rot_z_deg=+90.0, scale=1.0)
    h3 = append_asset_object(PBR_DIR / "SM_SW_BeltMetalLathe.blend",  "SM_SW_BeltMetalLathe",  col_heroes, (+1.95, +1.45, 0.12), rot_z_deg=0.0,   scale=1.0)
    for h_obj in (h1, h2, h3):
        apply_ruined_patina_to_object(h_obj, rust_amt=0.68, dust_amt=0.45)

    gauge_blend = PBR_DIR / "SM_SW_MeshyPressureGauge.blend"
    for gm in bh_gauges + hall_gauges:
        go = append_asset_object(gauge_blend, "SM_SW_MeshyPressureGauge", col_heroes, gm["loc"], rot_z_deg=0.0, scale=gm["scale"], instance_name=gm["name"])
        rx, ry, rz = gm["rot_deg"]
        go.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")
        apply_ruined_patina_to_object(go, rust_amt=0.42, dust_amt=0.35)

    # 3. Append ALL 5 Direct3D Props (+ Extra Collapsed Brick Rubble beside broken chimney!)
    col_props = get_collection("02_Props_Direct3D")
    props_cfg = [
        ("SM_SW_ScrapMachineryPile.blend",   "SM_SW_ScrapMachineryPile",   (-10.85, -4.45, 0.00), +28.0, 1.00, "SM_SW_ScrapMachineryPile_01"),
        ("SM_SW_CoalSlagMound.blend",        "SM_SW_CoalSlagMound",        (-0.85,  -6.95, 0.00), +12.0, 0.90, "SM_SW_CoalSlagMound_Bunker"),
        ("SM_SW_CoalSlagMound.blend",        "SM_SW_CoalSlagMound",        (-6.40,  -3.90, 0.00), -65.0, 0.50, "SM_SW_CoalSlagMound_BoilerSide"),
        ("SM_SW_CollapsedBrickRubble.blend", "SM_SW_CollapsedBrickRubble", (-11.75, +3.10, 0.00), -35.0, 1.00, "SM_SW_CollapsedBrickRubble_West"),
        ("SM_SW_CollapsedBrickRubble.blend", "SM_SW_CollapsedBrickRubble", (-4.10,  +6.35, 0.00), +42.0, 0.85, "SM_SW_CollapsedBrickRubble_Chimney"),
        ("SM_SW_ScrapIronBin.blend",         "SM_SW_ScrapIronBin",         (+4.55,  -3.45, 0.00), -24.0, 1.00, "SM_SW_ScrapIronBin_Yard"),
        ("SM_SW_ScrapIronBin.blend",         "SM_SW_ScrapIronBin",         (+7.38,  +1.35, 0.72), -18.0, 1.00, "SM_SW_ScrapIronBin_Porch"),
        ("SM_SW_ScrapIronBin.blend",         "SM_SW_ScrapIronBin",         (-9.14,  +2.42, 0.54), +82.0, 0.95, "SM_SW_ScrapIronBin_Maint"),
        ("SM_SW_StoneMilestone.blend",       "SM_SW_StoneMilestone",       (+11.85, -8.35, 0.00), -35.0, 1.00, "SM_SW_StoneMilestone_Road"),
    ]
    for fn, onm, loc, rz, sc, inm in props_cfg:
        po = append_asset_object(PBR_DIR / fn, onm, col_props, loc, rot_z_deg=rz, scale=sc, instance_name=inm)
        if "StoneMilestone" in inm:
            po.location.z = 0.06
            po.rotation_euler = Euler((math.radians(7.0), math.radians(-5.0), math.radians(rz)), "XYZ")  # tilted weathered road milestone!

    # 4. Damp Mossy Ground & Moody Overcast Sky (ZERO warm interior lights!)
    build_ruined_ground_and_sky(mats)

    # 5. Automated 3D Clearance / Wall / Door-Swing / Stair Audit
    audit = run_full_v3_audit()
    print(f"[RUINED-AUDIT] overlaps={len(audit['hero_prop_overlaps'])} wall_clips={len(audit['hero_wall_penetrations'])} door_stair={len(audit['door_stair_conflicts'])} below_ground={audit['below_ground_meshes']}", flush=True)

    # 6. Export Modular Ruined Architecture & Foliage FBXs (into Export/Ruined/ — NEVER overwrites Repaired V5!)
    export_collection_fbx("03_Arch_BoilerHouse",           RUINED_EXP_DIR / "SM_SW_BoilerHouse_Ruined.fbx")
    export_collection_fbx("04_Arch_MainHall",              RUINED_EXP_DIR / "SM_SW_MainWorkshopHall_Ruined.fbx")
    export_collection_fbx("05_Arch_LoadingPorch",          RUINED_EXP_DIR / "SM_SW_LoadingPorch_Ruined.fbx")
    export_collection_fbx("06_Interior_MachineryAndForge", RUINED_EXP_DIR / "SM_SW_InteriorForgeKit_Ruined.fbx")
    export_collection_fbx("07_Yard_FenceCartAndCargo",     RUINED_EXP_DIR / "SM_SW_YardStructuresKit_Ruined.fbx")
    export_collection_fbx("08_Ruined_FoliageAndDebris",    RUINED_EXP_DIR / "SM_SW_RuinedFoliageAndDebris.fbx")

    # 7. Save Editable Ruined Master Blend
    ruined_blend = MASTER_DIR / "SM_SW_WorkshopRuined.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(ruined_blend))

    # 8. Render Ruined OptiX QA Board (skippable via SW_SKIP_OPTIX=1 when immediately running UE5 D3D12 QA)
    import os
    if os.environ.get("SW_SKIP_OPTIX") != "1":
        render_9_ruined_qa()

    stats = {"master_blend": str(ruined_blend), "version": "V1_RuinedAbandoned_SameFootprintAsV5", "collections": {}, "audit": audit, "total_s": round(time.time() - t0, 1)}
    for c in bpy.data.collections:
        tris = 0; objs = []
        for o in c.objects:
            if o.type == "MESH": o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles); objs.append(o.name)
        stats["collections"][c.name] = {"mesh_count": len(objs), "tris": tris, "objects": objs}
    (SRC_BASE / "workshop-ruined-receipt.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"STEAM_WORKSHOP_RUINED_DONE total_s={stats['total_s']}", flush=True)


if __name__ == "__main__":
    main()
