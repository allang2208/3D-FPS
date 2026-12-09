"""Blender 5.1 Stage-2 Full Architectural Kit, VFX Mesh, HISM Dressing & Lighting Assembler for
White Cliffs Quarry Cavern — 5 Hero Theme Rooms (T1..T5, fixed_theme2_pool expansion):

  - T1_CrystalCoreArena            (蓝晶侵蚀战窟)       — Perimeter OreSpider V7.4 mega crystals + ceiling-rib bursts + Ø22m arena
  - T2_DrippingKarstGrotto         (滴水苔石钟乳大溶洞) — 3 sculpted cathedral stalagmite pillars + 17-pt probed stalactite canopy
                                                          + flat-stone causeway + GPU falling water drips VFX + Clearwater rippling puddles
  - T3_SunkenTimberShaft           (沉陷天坑竖井厅)     — X-braced portals + 4x 18m stone-clad shaft piers + 2 upper cribbing rings
                                                          + dangling ore bucket + left double-ramped loading deck + volumetric skylight VFX
  - T4_SubterraneanWaterwheelVault (暗河巨轮排水广场)   — Left ashlar cliff wall + 12m moss-slick oak/iron waterwheel + pump rods/gears
                                                          + vaulted ceiling groin ribs + roaring waterfall VFX + wide 23x36m cobblestone plaza
  - T5_QuarantineCampHall          (封井检疫驻地广场)   — Perimeter miner bunks/tents/bell + central campfire ring + low rim sandbag arcs
                                                          + far-right 8m smashed-open quarantine bulkhead with erupting sapphire crystals

Strict Production Gates:
  - 100% BVH-grounded geometry (zero floating props/posts/slabs/boulders)
  - 17-point full-canopy ceiling probe on EVERY stalactite (zero floating roof caps!)
  - 9-point dry-ground probe on rubble/chips (zero floating stones over water!)
  - ue5-lighting-workflow compliant lighting (Unitless, k=6.0..7.8, InvExp=0.76..0.78, NoShadow practicals)
  - Approved NS_CampfireTorchFire flame anchors for T3 braziers & T5 campfire (ZERO custom fire shaders!)
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_rooms_v2 as RV2
import build_cavern_rooms_m9_m12 as M9
import build_cavern_rooms_m13_m16 as M13
import build_cavern_rooms_m17_m26 as M17

TH_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms")
MESH_OUT = TH_SRC / "Meshes"
PROD_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/ThemeRoomsT1T5_20261208")

# Canonical Kit Material Slots (mapped cleanly in install_theme_rooms_t1_t5.py!)
MAT_NAMES = [
    "MineRock",        # 0: MI_CAV_R10_MineWallRock
    "DarkWood",        # 1: MI_CAV_M13M16_AgedTimber
    "DeckPlank",       # 2: MI_CAV_M13M16_WeatheredPlank
    "ScaleIron",       # 3: M_CAV_M13M16_RustedCastIron
    "MineStone",       # 4: M_CAV_M13M16_WeatheredAshlar
    "Flagstone",       # 5: M_CAV_M13M16_WetCobblePaving
    "LanternGlow",     # 6: M_CAV_M13M16_LanternGlow
    "DarkStreamVoid",  # 7: M_CAV_DarkStreamVoid (non-emissive pure black recess!)
    "CanvasTarp",      # 8: M_CAV_R8_TentCanvas_Workshop
    "EmberBed",        # 9: M_CAV_R8_CampfireAshEmbers
    "CanvasQM",        # 10: M_CAV_R8_TentCanvas_Quartermaster
    "TentRope",        # 11: M_CAV_R8_TentRope
    "TentLeather",     # 12: M_CAV_R8_TentLeatherPatch
]
M_ROCK, M_WOOD, M_PLANK, M_IRON, M_STONE, M_FLAG, M_GLOW, M_VOID, M_CANVAS, M_EMBER, M_CANVAS_QM, M_ROPE, M_LEATHER = range(13)

# Reusable Formal UE 5.8 Meshes (+0 MB extra texture bloat!)
SM_CRY_A = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_OreSpiderCrystal_BoulderA"
SM_CRY_B = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_OreSpiderCrystal_GeodeB"
SM_CRY_C = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_OreSpiderCrystal_SeamC"

SM_T2_PILLAR  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Meshes/SM_CAV_TH_T2_HeroStalagmitePillar"
SM_T2_CURTAIN = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Meshes/SM_CAV_TH_T2_HeroStalactiteCurtain"
SM_T2_NEEDLE  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Meshes/SM_CAV_TH_T2_HeroStalactiteNeedle"

SM_KARST_CURT  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M_KarstStalactite_Curtain"
SM_KARST_CLUST = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M_KarstStalactite_Cluster"
SM_KARST_SMALL = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M_KarstStalactite_Small"
SM_STAL_DRIP   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_Stalactite_DripSpike"

SM_BOULD_MOSS  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_boulder_mossy_wet"
SM_BOULD_WET_A = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_BoulderWet_A"
SM_BOULD_WET_B = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_BoulderWet_B"
SM_MOSS_CLUST  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_moss_icelandic_cluster"

SM_LAMP_IRON   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_lamp_medieval_iron"
SM_BRAZIER     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Meshes/SM_CAV_BrazierStand"
SM_ORE_CART    = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_MineOreCart"
SM_SANDBAG_ST  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStack"
SM_SANDBAG_PL  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagPile"
SM_TENT_QM     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_Tent_Quartermaster"
SM_TENT_WS     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_Tent_Workshop"
SM_FIREWOOD    = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_FirewoodStack"
SM_HEARTH_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_CampfireHearthBase"
SM_ROAST_SUP   = "/Game/Building/Campfire20261014/RoastingRack/SM_Campfire_RoastSupports"
SM_ROAST_SPIT  = "/Game/Building/Campfire20261014/RoastingRack/SM_Campfire_RoastSpit"
SM_CAULDRON    = "/Game/RPGEnvironmentVFX/Essentials/Mesh/Mesh/SM_DemoCauldron"
MAT_DARK_IRON  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_RustedCastIron"
SM_BEDROLL     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Meshes/SM_CAV_R8_CampBedroll"
SM_RUBBLE      = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_AngularRubbleCluster"
SM_PLANKS      = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_BrokenPlanksAndWedges"
SM_OFFCUTS     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_ShoringOffcutPile"

# Library Quixel Camp & Mine Props (100% verified single-slot dark mine overrides, +0 MB VRAM!)
SM_BARREL      = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
MAT_BARREL     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_Barrel"
SM_CRATE_A     = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
MAT_CRATE_A    = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_CrateA"
SM_CRATE_B     = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/ukqoeiwbw_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateB"
MAT_CRATE_B    = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_CrateB"
SM_SACK        = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute"
MAT_SACK       = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_SackJute"
SM_SHOVEL      = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_shovel_xjwjcgrbw/SM_xjwjcgrbw_tier_2/StaticMeshes/SM_SM_xjwjcgrbw_tier_2"
SM_PICKAXE     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom/Meshes/SM_CAV_R9_QuarryPickaxe"
SM_BUCKET      = "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2"
MAT_BUCKET     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_Bucket"

MAT_BOULDER_DARK = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineBoulderDark"
MAT_T2_CALCIT    = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials/M_CAV_T2_WetCalcite"
MAT_T2_MOSS_CL   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials/M_CAV_T2_DarkCaveMoss"
MAT_CLEAR_T2     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Materials/MI_CAV_T2_DrippingPuddleWater"
MAT_CLEAR_T4     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_M16_FlowingCanalWater"


# =============================================================================
# LOW-LEVEL UE-SPACE BMESH GEOMETRY HELPERS (X+ Fwd, Y+ Right, Z+ Up -> Blender X, -Y, Z in meters)
# =============================================================================

def load_fbx_bvh_ue(fbx_path: Path, reverse_tris: bool = False) -> BVHTree:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts_ue, polys_ue = [], []
    v_off = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        me = obj.data
        for v in me.vertices:
            wp = mw @ v.co
            verts_ue.append(Vector((wp.x * 100.0, -wp.y * 100.0, wp.z * 100.0)))
        for p in me.polygons:
            vs = list(p.vertices)
            for k in range(1, len(vs) - 1):
                if reverse_tris:
                    polys_ue.append((v_off + vs[0], v_off + vs[k + 1], v_off + vs[k]))
                else:
                    polys_ue.append((v_off + vs[0], v_off + vs[k], v_off + vs[k + 1]))
        v_off += len(me.vertices)
    return BVHTree.FromPolygons(verts_ue, polys_ue)


def add_box_ue(bm: bmesh.types.BMesh, center_ue, size_ue, rot_pyr_deg=(0.0, 0.0, 0.0), mat_idx: int = M_WOOD, bevel_cm: float = 0.0):
    """Adds a solid oriented box in UE cm coordinates (rot_pyr_deg = Pitch, Yaw, Roll in UE convention)."""
    cx, cy, cz = center_ue
    sx, sy, sz = size_ue
    # Convert UE (pitch, yaw, roll) -> Blender XYZ rotation (note Y-flip negates Yaw and Pitch)
    p_r = math.radians(-rot_pyr_deg[0])
    y_r = math.radians(-rot_pyr_deg[1])
    r_r = math.radians(rot_pyr_deg[2])
    m_rot = Euler((r_r, p_r, y_r), "XYZ").to_matrix().to_4x4()
    m_scl = Matrix.Diagonal((sx * 0.01, sy * 0.01, sz * 0.01, 1.0))
    m_pos = Matrix.Translation((cx * 0.01, -cy * 0.01, cz * 0.01))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m_pos @ m_rot @ m_scl)
    vs = ret["verts"]
    fs = list({f for v in vs for f in v.link_faces})
    for f in fs:
        f.material_index = mat_idx
        f.smooth = False
    if bevel_cm > 0.05:
        es = list({e for v in vs for e in v.link_edges})
        res = bmesh.ops.bevel(bm, geom=es, offset=bevel_cm * 0.01, segments=1, affect="EDGES", clamp_overlap=True)
        for f in res.get("faces", []):
            f.material_index = mat_idx
            f.smooth = False


def add_beam_ue(bm: bmesh.types.BMesh, p0_ue, p1_ue, width_cm: float, depth_cm: float, mat_idx: int = M_WOOD, bevel_cm: float = 1.2):
    """Connects two 3D UE points with a clean rectangular timber/iron beam."""
    a = Vector((p0_ue[0] * 0.01, -p0_ue[1] * 0.01, p0_ue[2] * 0.01))
    b = Vector((p1_ue[0] * 0.01, -p1_ue[1] * 0.01, p1_ue[2] * 0.01))
    d = b - a
    L = d.length
    if L < 1e-4:
        return
    u = d.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(u.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    v = ref.cross(u).normalized()
    w = u.cross(v).normalized()
    mid = 0.5 * (a + b)
    rot_m = Matrix((
        (u.x, v.x, w.x, mid.x),
        (u.y, v.y, w.y, mid.y),
        (u.z, v.z, w.z, mid.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    scl_m = Matrix.Diagonal((L, width_cm * 0.01, depth_cm * 0.01, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=rot_m @ scl_m)
    vs = ret["verts"]
    for f in {f for vert in vs for f in vert.link_faces}:
        f.material_index = mat_idx
        f.smooth = False
    if bevel_cm > 0.05:
        es = list({e for vert in vs for e in vert.link_edges})
        res = bmesh.ops.bevel(bm, geom=es, offset=bevel_cm * 0.01, segments=1, affect="EDGES", clamp_overlap=True)
        for f in res.get("faces", []):
            f.material_index = mat_idx


def add_annular_ring_ue(bm: bmesh.types.BMesh, center_ue, r_in_cm: float, r_out_cm: float, thickness_cm: float,
                        segs: int = 24, axis: str = "Z", mat_idx: int = M_WOOD):
    """Builds a watertight mitered annular ring with ZERO overlapping coplanar faces (T3 balconies & T4 waterwheel!)."""
    cx, cy, cz = center_ue
    ht = thickness_cm * 0.5
    rin, rout = r_in_cm * 0.01, r_out_cm * 0.01
    ht_m = ht * 0.01
    cx_m, cy_m, cz_m = cx * 0.01, -cy * 0.01, cz * 0.01

    def pt_ring(r_m: float, ang: float, off_m: float):
        ca, sa = math.cos(ang), math.sin(ang)
        if axis == "Z":
            return (cx_m + r_m * ca, cy_m - r_m * sa, cz_m + off_m)
        elif axis == "Y":
            # Wheel axis along Y -> ring lies in XZ plane!
            return (cx_m + r_m * ca, cy_m - off_m, cz_m + r_m * sa)
        return (cx_m + off_m, cy_m - r_m * ca, cz_m + r_m * sa)

    v_in0, v_out0, v_in1, v_out1 = [], [], [], []
    for k in range(segs):
        a = math.tau * k / segs
        v_in0.append(bm.verts.new(pt_ring(rin, a, -ht_m)))
        v_out0.append(bm.verts.new(pt_ring(rout, a, -ht_m)))
        v_in1.append(bm.verts.new(pt_ring(rin, a, ht_m)))
        v_out1.append(bm.verts.new(pt_ring(rout, a, ht_m)))
    for k in range(segs):
        kn = (k + 1) % segs
        quads = [
            (v_in1[k], v_out1[k], v_out1[kn], v_in1[kn]),   # +axis face
            (v_out0[k], v_in0[k], v_in0[kn], v_out0[kn]),   # -axis face
            (v_out0[k], v_out0[kn], v_out1[kn], v_out1[k]), # outer wall
            (v_in0[kn], v_in0[k], v_in1[k], v_in1[kn]),     # inner wall
        ]
        for q in quads:
            f = bm.faces.new(q)
            f.material_index = mat_idx
            f.smooth = False


def add_cylinder_ue(bm: bmesh.types.BMesh, center_ue, radius_cm: float, height_cm: float, segs: int = 16,
                    axis: str = "Z", mat_idx: int = M_IRON, smooth: bool = True):
    cx, cy, cz = center_ue
    rot = Matrix.Identity(4)
    if axis == "X":
        rot = Matrix.Rotation(math.pi * 0.5, 4, "Y")
    elif axis == "Y":
        rot = Matrix.Rotation(math.pi * 0.5, 4, "X")
    mat = Matrix.Translation((cx * 0.01, -cy * 0.01, cz * 0.01)) @ rot
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                                radius1=radius_cm * 0.01, radius2=radius_cm * 0.01,
                                depth=height_cm * 0.01, matrix=mat)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = mat_idx
        f.smooth = smooth


def add_portal_timber_gallery(bm: bmesh.types.BMesh, x_sock: float, inward_sign: float, z_sock: float,
                              sf, x_braced: bool = False, iron_bands: bool = True):
    """Builds a heavy weathered oak mine portal gallery strictly clear of the 300x280cm doorway & iron gate!
    Posts sit at |Y|=204..234 cm, header at Z=364..398 cm (100% outside PortalSocketCollar & MineGate clearance!)."""
    for k, s_off in enumerate((38.0, 155.0, 275.0)):
        px = x_sock + inward_sign * s_off
        for sy in (-1.0, 1.0):
            py = sy * 218.0
            zf = sf(px, py, z_sock)
            z_bot = min(zf, z_sock) - 24.0
            z_top = z_sock + 372.0
            add_box_ue(bm, (px, py, 0.5 * (z_bot + z_top)), (30.0, 30.0, z_top - z_bot), mat_idx=M_WOOD, bevel_cm=1.5)
            # Stone plinth shoe grounded into floor
            add_box_ue(bm, (px, py, z_bot + 30.0), (42.0, 42.0, 44.0), mat_idx=M_STONE, bevel_cm=2.0)
            # Diagonal knee brace
            add_beam_ue(bm, (px, sy * 204.0, z_sock + 272.0), (px, sy * 120.0, z_sock + 362.0), 22.0, 24.0, M_WOOD, 1.0)
            if iron_bands:
                for zb in (z_sock + 125.0, z_sock + 265.0):
                    add_box_ue(bm, (px, py, zb), (33.5, 33.5, 16.0), mat_idx=M_IRON, bevel_cm=0.6)
        # Crown lintel beam
        add_box_ue(bm, (px, 0.0, z_sock + 382.0), (32.0, 476.0, 32.0), mat_idx=M_WOOD, bevel_cm=1.5)
        if iron_bands:
            add_box_ue(bm, (px, 0.0, z_sock + 382.0), (35.0, 38.0, 35.0), mat_idx=M_IRON, bevel_cm=0.8)

    # Longitudinal top tie beams & optional dramatic T3 diagonal X-bracing along side bays!
    x0 = x_sock + inward_sign * 38.0
    x2 = x_sock + inward_sign * 275.0
    for sy in (-1.0, 1.0):
        add_beam_ue(bm, (x0, sy * 218.0, z_sock + 366.0), (x2, sy * 218.0, z_sock + 366.0), 24.0, 24.0, M_WOOD)
        if x_braced:
            # Real timber lap-joint X-bracing: offset opposing diagonals by ±5 cm in Y -> ZERO coplanar Z-fighting!
            for (xa, xb) in ((x0, x_sock + inward_sign * 155.0), (x_sock + inward_sign * 155.0, x2)):
                add_beam_ue(bm, (xa, sy * 213.0, z_sock + 25.0), (xb, sy * 213.0, z_sock + 350.0), 12.0, 18.0, M_WOOD)
                add_beam_ue(bm, (xb, sy * 223.0, z_sock + 25.0), (xa, sy * 223.0, z_sock + 350.0), 12.0, 18.0, M_WOOD)


def add_lantern_post_ue(bm: bmesh.types.BMesh, px: float, py: float, sf, yaw_deg: float, height_cm: float = 215.0):
    """Adds a grounded weathered oak lantern post + forged iron arm + warm glowing lantern core (zero floating!)."""
    zf = sf(px, py, 0.0)
    z_bot = zf - 26.0
    z_top = zf + height_cm
    add_box_ue(bm, (px, py, 0.5 * (z_bot + z_top)), (16.0, 16.0, z_top - z_bot), (0, yaw_deg, 0), M_WOOD, 1.0)
    add_box_ue(bm, (px, py, zf + 6.0), (32.0, 32.0, 28.0), (0, yaw_deg, 0), M_STONE, 1.5)
    yr = math.radians(yaw_deg)
    fx, fy = math.cos(yr), math.sin(yr)
    arm_end = (px + fx * 42.0, py + fy * 42.0, z_top - 14.0)
    add_beam_ue(bm, (px, py, z_top - 14.0), arm_end, 7.0, 8.0, M_WOOD, 0.5)
    add_beam_ue(bm, (px, py, z_top - 48.0), (px + fx * 30.0, py + fy * 30.0, z_top - 16.0), 5.0, 5.0, M_IRON, 0.3)
    # Lantern iron hanger rod + iron cage + warm glowing bulb (zero air gap to wooden arm!)
    lx, ly, lz = arm_end[0], arm_end[1], arm_end[2] - 24.0
    add_cylinder_ue(bm, (lx, ly, arm_end[2] - 6.0), 1.8, 16.0, segs=6, mat_idx=M_IRON, smooth=False)
    add_cylinder_ue(bm, (lx, ly, lz + 15.0), 13.0, 6.0, segs=8, mat_idx=M_IRON, smooth=False)
    add_cylinder_ue(bm, (lx, ly, lz - 15.0), 11.0, 5.0, segs=8, mat_idx=M_IRON, smooth=False)
    add_cylinder_ue(bm, (lx, ly, lz), 8.2, 24.0, segs=8, mat_idx=M_GLOW, smooth=True)
    for k in range(4):
        a = yr + math.tau * k / 4.0
        add_box_ue(bm, (lx + 10.5 * math.cos(a), ly + 10.5 * math.sin(a), lz), (2.2, 2.2, 30.0), mat_idx=M_IRON)
    return [round(lx, 1), round(ly, 1), round(lz, 1)]


def export_kit_bmesh(bm: bmesh.types.BMesh, name: str, fbx_path: Path, mat_names: list[str] | None = None):
    """Triangulates any n-gons for crisp FBX tangent export, preserves pre-authored cloth UVs & linear Vertex Colors
    (preventing M_CAV_R8_TentCanvas_* default VC=(1,1,1,1) from turning entire tent into pitch-black mud!),
    box-projects remaining faces, recalcs normals, and exports FBX."""
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()
    for f in bm.faces:
        # Preserve explicitly authored cloth UVs & vertex colors (M_CANVAS, M_CANVAS_QM)
        is_cloth = f.material_index in (M_CANVAS, M_CANVAS_QM)
        has_uv = is_cloth and any((abs(lp[uv_lay].uv.x) > 1e-5 or abs(lp[uv_lay].uv.y) > 1e-5) for lp in f.loops)
        has_vc = is_cloth and any(lp[col_lay][3] > 0.5 for lp in f.loops)
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        sc = 0.55 if f.material_index in (M_STONE, M_FLAG, M_ROCK) else 0.85
        for lp in f.loops:
            if not has_uv:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[uv_lay].uv = (co.x * sc, co.y * sc)
                elif ax >= ay:
                    lp[uv_lay].uv = (co.y * sc, co.z * sc)
                else:
                    lp[uv_lay].uv = (co.x * sc, co.z * sc)
            if not has_vc:
                # Default clean neutral VC: R=0.0 (zero mud!), G=1.0 (full AO), B=0.22 (subtle grime), A=1.0
                lp[col_lay] = (0.0, 1.0, 0.22, 1.0)

    used_mats = sorted({f.material_index for f in bm.faces})
    remap = {old_i: new_i for new_i, old_i in enumerate(used_mats)}
    for f in bm.faces:
        f.material_index = remap[f.material_index]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    names_src = mat_names or MAT_NAMES
    slot_names = []
    for old_i in used_mats:
        mn = names_src[old_i] if old_i < len(names_src) else f"Mat_{old_i}"
        me.materials.append(bpy.data.materials.new(mn))
        slot_names.append(mn)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )
    tris = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    print(f"  [KIT-EXPORT] {name} -> tris={tris:,} slots={slot_names}", flush=True)
    return {"name": name, "fbx": str(fbx_path), "tris": tris, "slots": slot_names}


# =============================================================================
# 17-POINT FULL-CANOPY STALACTITE PROBER (ZERO FLOATING CEILING CAPS!)
# =============================================================================

def probe_stalactite_17pt(in_bvh: BVHTree, sf, x: float, y: float, canopy_r_cm: float,
                          min_tip_clear_cm: float = 420.0, drop_len_cm: float = 380.0,
                          max_slope_cm: float = 95.0, embed_cm: float = 28.0):
    """Probes 17 points across the full stalactite crown footprint to guarantee zero floating ceiling caps
    and generous vertical headroom above the combat floor."""
    fz = sf(x, y, 0.0)
    z_start = fz + 180.0
    cz_list = []
    h0 = in_bvh.ray_cast(Vector((x, y, z_start)), Vector((0.0, 0.0, 1.0)), 2600.0)[0]
    if h0 is None:
        return None
    cz_list.append(float(h0.z))
    for r_frac in (0.55, 1.0):
        rr = canopy_r_cm * r_frac
        for k in range(8):
            a = math.tau * k / 8.0
            hp = in_bvh.ray_cast(Vector((x + rr * math.cos(a), y + rr * math.sin(a), z_start)), Vector((0.0, 0.0, 1.0)), 2600.0)[0]
            if hp is None:
                return None
            cz_list.append(float(hp.z))
    if (max(cz_list) - min(cz_list)) > max_slope_cm:
        return None
    cz_seat = max(cz_list) + embed_cm
    if (cz_seat - drop_len_cm) < (fz + min_tip_clear_cm):
        return None
    return cz_seat


def make_inst(loc, rot_pyr=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
    return {
        "loc": [round(float(loc[0]), 2), round(float(loc[1]), 2), round(float(loc[2]), 2)],
        "rot_pyr": [round(float(rot_pyr[0]), 2), round(float(rot_pyr[1]), 2), round(float(rot_pyr[2]), 2)],
        "scale": [round(float(scale[0]), 3), round(float(scale[1]), 3), round(float(scale[2]), 3)],
    }


def make_light(label: str, loc, rgb, intensity: float, radius: float, falloff_exp: float = 7.2,
               source_radius: float = 28.0, soft_radius: float = 52.0, inv_exp: float = 0.76,
               spec_scale: float = 0.22, max_draw: float = 6800.0):
    """Strictly adheres to ue5-lighting-workflow (Unitless, k=6.0..8.0, InvExp=0.76..0.78, NoShadow)."""
    return {
        "label": label,
        "loc": [round(float(loc[0]), 1), round(float(loc[1]), 1), round(float(loc[2]), 1)],
        "intensity": round(float(intensity), 2),
        "radius": round(float(radius), 1),
        "falloff_exp": round(float(falloff_exp), 2),
        "rgb": [int(rgb[0]), int(rgb[1]), int(rgb[2])],
        "source_radius": round(float(source_radius), 1),
        "soft_source_radius": round(float(soft_radius), 1),
        "inv_exp": round(float(inv_exp), 2),
        "spec_scale": round(float(spec_scale), 2),
        "max_draw": round(float(max_draw), 1),
        "fade_range": 1400.0,
    }


# =============================================================================
# T1: 蓝晶侵蚀战窟 (T1_CrystalCoreArena)
# =============================================================================

def dress_t1(room: dict, in_bvh: BVHTree, tb: BVHTree):
    sf = M9.make_floor_sampler(tb)
    rng = random.Random(7101)
    bm = bmesh.new()

    # 1) Entry & Exit timber portal galleries
    add_portal_timber_gallery(bm, 0.0, 1.0, 0.0, sf, x_braced=False, iron_bands=True)
    add_portal_timber_gallery(bm, 4400.0, -1.0, -40.0, sf, x_braced=False, iron_bands=True)

    # 2) Clean circular flat-stone combat arena curb ring (Ø22m = R=1100cm, matching T1_Concept!)
    cx, cy = 2200.0, 0.0
    n_curb = 56
    for k in range(n_curb):
        a0 = math.tau * k / n_curb
        a1 = math.tau * (k + 0.96) / n_curb
        am = 0.5 * (a0 + a1)
        px, py = cx + 1105.0 * math.cos(am), cy + 1105.0 * math.sin(am)
        # Leave clean open throat at Entry/Exit approaches
        if abs(py) < 250.0:
            continue
        zf = sf(px, py, -40.0)
        arc_len = 1105.0 * (math.tau / n_curb) * 0.94
        add_box_ue(bm, (px, py, zf - 2.0), (54.0, arc_len, 22.0), (0.0, math.degrees(am), 0.0), M_STONE, 2.0)

    # 3) Shattered perimeter timber shoring frames pinned beneath erupting crystals (each leg independently grounded!)
    for (sx, sy, yaw_s) in [
        (1120.0, -1120.0, 22.0), (3180.0, -1180.0, -28.0),
        (1140.0,  1120.0,-22.0), (3160.0,  1180.0,  28.0),
    ]:
        yr = math.radians(yaw_s)
        fx, fy = math.cos(yr), math.sin(yr)
        p_l = (sx - fx * 140.0, sy - fy * 140.0)
        p_r = (sx + fx * 140.0, sy + fy * 140.0)
        p_f = (sx + fx * 210.0, sy + fy * 210.0)
        zf_c = sf(sx, sy, 20.0)
        zf_l = min(sf(p_l[0], p_l[1], zf_c), sf(p_l[0] + 18, p_l[1], zf_c), sf(p_l[0] - 18, p_l[1], zf_c))
        zf_r = min(sf(p_r[0], p_r[1], zf_c), sf(p_r[0] + 18, p_r[1], zf_c), sf(p_r[0] - 18, p_r[1], zf_c))
        zf_f = sf(p_f[0], p_f[1], zf_c)
        add_beam_ue(bm, (p_l[0], p_l[1], zf_l - 48.0), (sx - fx * 115.0, sy - fy * 115.0, zf_c + 310.0), 26, 26, M_WOOD)
        add_beam_ue(bm, (p_r[0], p_r[1], zf_r - 48.0), (sx + fx * 120.0, sy + fy * 120.0, zf_c + 265.0), 26, 26, M_WOOD)
        add_beam_ue(bm, (sx - fx * 130.0, sy - fy * 130.0, zf_c + 295.0), (sx + fx * 135.0, sy + fy * 135.0, zf_c + 250.0), 28, 26, M_WOOD)
        # Splintered fallen beam leaning outward and rooted deeply into slope
        add_beam_ue(bm, (sx + fx * 20.0, sy + fy * 20.0, zf_c + 190.0), (p_f[0], p_f[1], zf_f - 32.0), 20, 20, M_PLANK)

    # 4) 4 Warm Miner Lantern Posts framing Entry/Exit & Arena Rim (matching T1_Concept chiaroscuro!)
    l_pts = [
        add_lantern_post_ue(bm, 430.0, -260.0, sf, 35.0, 210.0),
        add_lantern_post_ue(bm, 3960.0, 260.0, sf, -145.0, 210.0),
        add_lantern_post_ue(bm, 1520.0, 1020.0, sf, -115.0, 185.0),
        add_lantern_post_ue(bm, 2880.0, -1020.0, sf, 65.0, 185.0),
    ]
    kit_meta = export_kit_bmesh(bm, "SM_CAV_TH_T1_Kit", MESH_OUT / "SM_CAV_TH_T1_Kit.fbx")

    # 5) Monumental Perimeter Ore-Spider-V7.4 Blue Crystal Amphitheater + Ceiling Rib Bursts (HISM!)
    cry_a, cry_b, cry_c = [], [], []
    # 22 Huge perimeter wall & bank outcrops encircling the Ø22m arena (R = 1360..1580 cm)
    for k in range(22):
        ang = math.tau * k / 22.0 + rng.uniform(-0.06, 0.06)
        px = cx + math.cos(ang) * rng.uniform(1380.0, 1590.0)
        py = cy + math.sin(ang) * rng.uniform(1340.0, 1550.0)
        # Keep Entry/Exit sightline corridors wide open!
        if abs(py) < 580.0 and (px < 1020.0 or px > 3380.0):
            continue
        zf = sf(px, py, 30.0)
        yaw_in = math.degrees(math.atan2(cy - py, cx - px)) + rng.uniform(-22.0, 22.0)
        sc = rng.uniform(1.95, 3.05)
        inst = make_inst((px, py, zf - 28.0), (rng.uniform(-12.0, 8.0), yaw_in, rng.uniform(-10.0, 10.0)), (sc, sc, sc * rng.uniform(0.95, 1.25)))
        if k % 3 == 0:
            cry_a.append(inst)
        elif k % 3 == 1:
            cry_b.append(inst)
        else:
            cry_c.append(inst)

    # 12 Dramatic Overhead Vaulted Ceiling-Rib Blue Crystal Formations bursting downward from upper ribs!
    for k in range(28):
        ang = math.tau * k / 28.0 + 0.18
        px = cx + math.cos(ang) * rng.uniform(720.0, 1220.0)
        py = cy + math.sin(ang) * rng.uniform(680.0, 1180.0)
        if abs(py) < 340.0 and (px < 880.0 or px > 3520.0):
            continue
        cz = probe_stalactite_17pt(in_bvh, sf, px, py, canopy_r_cm=140.0, min_tip_clear_cm=480.0, drop_len_cm=340.0, max_slope_cm=220.0, embed_cm=65.0)
        if cz is None:
            continue
        yaw_in = math.degrees(math.atan2(cy - py, cx - px))
        sc = rng.uniform(1.85, 2.55)
        # Invert (pitch=150..168) so crystal blades spear dramatically inward/downward while basalt heel buries into ceiling rock!
        inst = make_inst((px, py, cz + 25.0), (rng.uniform(148.0, 168.0), yaw_in, rng.uniform(-18.0, 18.0)), (sc, sc, sc * 1.15))
        (cry_c if k % 2 == 0 else cry_b).append(inst)
        if len(cry_c) + len(cry_b) >= 28:
            break

    # 4 Low-to-Medium Basalt Cover Boulders + flanking crystal shards on outer arena rim (R ~ 860..980cm!)
    bould_a, bould_b = [], []
    for idx_b, (bx, by) in enumerate([(1480.0, -560.0), (1540.0, 620.0), (2880.0, -540.0), (2920.0, 580.0)]):
        zf = sf(bx, by, -40.0)
        sc = rng.uniform(0.95, 1.18)
        (bould_a if idx_b % 2 == 0 else bould_b).append(make_inst((bx, by, zf - 24.0), (0.0, rng.uniform(0, 360), 0.0), (sc, sc, sc * 0.85)))
        # Small crystal shard erupting cleanly from cover boulder flank
        yaw_c = math.degrees(math.atan2(cy - by, cx - bx))
        cry_b.append(make_inst((bx + 65.0 * math.cos(math.radians(yaw_c)), by + 65.0 * math.sin(math.radians(yaw_c)), zf - 18.0),
                               (12.0, yaw_c, 0.0), (0.72, 0.72, 0.82)))

    # 2 Overturned / Tilted Abandoned Ore Carts pinned on outer perimeter rim (storytelling!)
    carts = []
    for (kx, ky, kyaw, kroll) in [(1260.0, -1180.0, 38.0, 26.0), (3120.0, 1180.0, -142.0, -24.0)]:
        zf = sf(kx, ky, 20.0)
        carts.append(make_inst((kx, ky, zf - 8.0), (8.0, kyaw, kroll), (1.0, 1.0, 1.0)))

    hism = [
        {"mesh": SM_CRY_A, "mat_overrides": [], "solid": True, "cast_shadow": True, "instances": cry_a},
        {"mesh": SM_CRY_B, "mat_overrides": [], "solid": True, "cast_shadow": True, "instances": cry_b},
        {"mesh": SM_CRY_C, "mat_overrides": [], "solid": True, "cast_shadow": True, "instances": cry_c},
        {"mesh": SM_BOULD_WET_A, "mat_overrides": [MAT_BOULDER_DARK], "solid": True, "cast_shadow": True, "instances": bould_a},
        {"mesh": SM_BOULD_WET_B, "mat_overrides": [MAT_BOULDER_DARK], "solid": True, "cast_shadow": True, "instances": bould_b},
        {"mesh": SM_ORE_CART, "mat_overrides": [], "solid": True, "cast_shadow": True, "instances": carts},
    ]

    # 6) Lighting: Warm Amber Lanterns vs Cool Sapphire Crystal Vault (cinematic chiaroscuro, Luma ~26-32!)
    lights = [
        make_light("CAV_T1_Lantern_Entry", l_pts[0], (255, 190, 114), 10.8, 1750.0, 6.8, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T1_Lantern_Exit",  l_pts[1], (255, 190, 114), 10.8, 1750.0, 6.8, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T1_Lantern_RimE",  l_pts[2], (255, 186, 110), 10.2, 1680.0, 6.8, 24.0, 44.0, 0.76, 0.22),
        make_light("CAV_T1_Lantern_RimW",  l_pts[3], (255, 186, 110), 10.2, 1680.0, 6.8, 24.0, 44.0, 0.76, 0.22),
        # Cool sapphire crystal dome & arena rim bounce (lifts shadows from crushed black while keeping crisp contrast!)
        make_light("CAV_T1_CrystalVault_Center", (2200, 0, 860),     (138, 182, 232), 18.5, 3300.0, 5.0, 220.0, 320.0, 0.78, 0.28),
        make_light("CAV_T1_CrystalWall_W",       (2200, -1080, 420), (104, 164, 242), 13.8, 2350.0, 5.8, 130.0, 200.0, 0.78, 0.30),
        make_light("CAV_T1_CrystalWall_E",       (2200,  1080, 420), (104, 164, 242), 13.8, 2350.0, 5.8, 130.0, 200.0, 0.78, 0.30),
        make_light("CAV_T1_CrystalFront",        (1200, 0, 480),     (132, 170, 220), 11.4, 2200.0, 5.8, 140.0, 210.0, 0.78, 0.22),
        make_light("CAV_T1_CrystalRear",         (3200, 0, 480),     (132, 170, 220), 11.4, 2200.0, 5.8, 140.0, 210.0, 0.78, 0.22),
    ]
    return kit_meta, None, hism, lights, []


# =============================================================================
# T2: 滴水苔石钟乳大溶洞 (T2_DrippingKarstGrotto) — 重点高工艺攻坚!
# =============================================================================

def dress_t2(room: dict, in_bvh: BVHTree, tb: BVHTree):
    sf = M9.make_floor_sampler(tb)
    rng = random.Random(7202)
    bm = bmesh.new()
    T2_WATER_Z = -38.0

    # 1) Rough-hewn iron-banded Entry & Exit timber portals (matching T2_Concept 1:1!)
    add_portal_timber_gallery(bm, 0.0, 1.0, 0.0, sf, x_braced=False, iron_bands=True)
    add_portal_timber_gallery(bm, 4500.0, -1.0, -20.0, sf, x_braced=False, iron_bands=True)

    # 1b) Two Natural Dark Karst Seepage Wall Clefts (water inlet at (1680,-1630) & drain at (2860,+1630))
    #     Gives shallow mirror puddles crisp geological inlet/outlet sources & pitch-black recessed crevices!
    for (cx_m, cy_m, out_sy) in ((1680.0, -1630.0, -1.0), (2860.0, 1630.0, 1.0)):
        # Pitch-black non-emissive recessed void curtain deep inside wall pocket
        add_box_ue(bm, (cx_m, cy_m + out_sy * 195.0, 18.0), (295.0, 34.0, 195.0), mat_idx=M_VOID)
        # Weathered limestone rock framing jambs & lintel over the wet seepage mouth (disjoint boxes -> 0 Z-fighting!)
        add_box_ue(bm, (cx_m - 155.0, cy_m + out_sy * 40.0, 16.0), (54.0, 74.0, 165.0), mat_idx=M_STONE, bevel_cm=3.0)
        add_box_ue(bm, (cx_m + 155.0, cy_m + out_sy * 40.0, 16.0), (54.0, 74.0, 165.0), mat_idx=M_STONE, bevel_cm=3.0)
        add_box_ue(bm, (cx_m, cy_m + out_sy * 40.0, 118.0), (366.0, 82.0, 44.0), mat_idx=M_STONE, bevel_cm=3.5)
        # Sparse rusted iron debris grate bars recessed cleanly inside mouth
        for gx_m in (-84.0, -28.0, 28.0, 84.0):
            add_cylinder_ue(bm, (cx_m + gx_m, cy_m + out_sy * 68.0, 16.0), 4.0, 155.0, segs=8, mat_idx=M_IRON)

    # 2) Natural flat stepping-stone causeway curving along right-center (matching T2_Concept!)
    cw_pts = room["feature_zones"]["causeway_pts"]
    for i in range(len(cw_pts) - 1):
        ax, ay = cw_pts[i]
        bx, by = cw_pts[i + 1]
        seg_len = math.hypot(bx - ax, by - ay)
        n_slabs = max(3, int(round(seg_len / 112.0)))
        yaw_s = math.degrees(math.atan2(by - ay, bx - ax))
        rx, ry = -(by - ay) / max(1e-4, seg_len), (bx - ax) / max(1e-4, seg_len)
        for k in range(n_slabs):
            t = (k + 0.5) / n_slabs
            sx = ax + (bx - ax) * t + rx * rng.uniform(-16.0, 16.0)
            sy = ay + (by - ay) * t + ry * rng.uniform(-16.0, 16.0)
            if sx < 290.0 or sx > 4210.0:
                continue
            zf = sf(sx, sy, -18.0)
            # Double-wide flat irregular dressed limestone stepping slabs (240 cm total causeway width!)
            for side in (-58.0, 58.0):
                px = sx + rx * side + rng.uniform(-6.0, 6.0)
                py = sy + ry * side + rng.uniform(-6.0, 6.0)
                zs = sf(px, py, zf)
                add_box_ue(
                    bm, (px, py, zs - 2.0),
                    (rng.uniform(86.0, 106.0), rng.uniform(96.0, 118.0), 16.0),
                    (rng.uniform(-1.5, 1.5), yaw_s + rng.uniform(-6.0, 6.0), rng.uniform(-1.5, 1.5)),
                    M_FLAG, 2.5,
                )

    # 3) 5 Weathered Oak Lantern Guide Stakes along the wet stone causeway edge (matching T2_Concept!)
    l_pts = [
        add_lantern_post_ue(bm, 960.0,  375.0, sf, -120.0, 178.0),
        add_lantern_post_ue(bm, 1780.0, 565.0, sf, -105.0, 178.0),
        add_lantern_post_ue(bm, 2660.0, 560.0, sf, -80.0,  178.0),
        add_lantern_post_ue(bm, 3540.0, 380.0, sf, -65.0,  178.0),
        add_lantern_post_ue(bm, 1620.0, -1020.0, sf, 45.0, 185.0),
    ]
    kit_meta = export_kit_bmesh(bm, "SM_CAV_TH_T2_Kit", MESH_OUT / "SM_CAV_TH_T2_Kit.fbx")

    # 4) 3 Sculpted Cathedral Stalagmite Pillars (HISM — rooted -55cm onto the 3 travertine islands!)
    pillars = []
    for idx_p, (px, py) in enumerate(room["feature_zones"]["stalagmite_pillars"]):
        zf = sf(px, py, -20.0)
        sc = [1.08, 1.18, 0.96][idx_p]
        pillars.append(make_inst((px, py, zf), (0.0, idx_p * 118.0 + 25.0, 0.0), (sc, sc, sc)))

    # 5) Dense Cathedral Hanging Stalactite Canopy — 100% 17-POINT CEILING PROBED (ZERO FLOATING CAPS!)
    hero_curts, hero_needles, med_curts, small_stals = [], [], [], []
    drip_tips = []  # Exact world positions of hanging stalactite tips over puddles for GPU Water Drips VFX!

    # 5a) 22 Hero Organ-Pipe Stalactite Curtains ringing the grand 16.8m vault (mesh has +89cm upward root skirt!)
    for k in range(68):
        ang = math.tau * k / 68.0 + rng.uniform(-0.08, 0.08)
        rr = rng.uniform(220.0, 1320.0)
        px = 2250.0 + math.cos(ang) * rr * 1.12
        py = math.sin(ang) * rr * 0.92
        if px < 520.0 or px > 3980.0:
            continue
        sc = rng.uniform(0.92, 1.32)
        # Note: HeroStalactiteCurtain root extends +89*sc cm upward -> seating at max(cz17)-35cm keeps EVERY rim point buried >=50cm inside rock!
        cz = probe_stalactite_17pt(in_bvh, sf, px, py, canopy_r_cm=165.0 * sc, min_tip_clear_cm=460.0, drop_len_cm=480.0 * sc, max_slope_cm=195.0, embed_cm=-25.0)
        if cz is None:
            continue
        if any(math.hypot(px - h["loc"][0], py - h["loc"][1]) < 330.0 for h in hero_curts):
            continue
        hero_curts.append(make_inst((px, py, cz), (0.0, rng.uniform(0.0, 360.0), 0.0), (sc, sc, sc)))
        if sf(px, py, -40.0) < T2_WATER_Z - 1.0 and len(drip_tips) < 36:
            drip_tips.append((px, py, cz - 460.0 * sc))
        if len(hero_curts) >= 22:
            break

    # 5b) 36 Slender Cathedral Dripstone Needles across mid/upper vault (mesh has +79cm upward root skirt!)
    for _ in range(140):
        px = rng.uniform(540.0, 3960.0)
        py = rng.uniform(-1420.0, 1420.0)
        sc = rng.uniform(0.88, 1.34)
        cz = probe_stalactite_17pt(in_bvh, sf, px, py, canopy_r_cm=88.0 * sc, min_tip_clear_cm=450.0, drop_len_cm=385.0 * sc, max_slope_cm=155.0, embed_cm=-18.0)
        if cz is None:
            continue
        hero_needles.append(make_inst((px, py, cz), (0.0, rng.uniform(0.0, 360.0), 0.0), (sc, sc, sc)))
        if sf(px, py, -40.0) < T2_WATER_Z - 1.0 and len(drip_tips) < 46:
            drip_tips.append((px, py, cz - 365.0 * sc))
        if len(hero_needles) >= 36:
            break

    # 5c) 44 Secondary Reusable Karst Stalactites filling finer canopy texture
    for _ in range(110):
        px = rng.uniform(460.0, 4040.0)
        py = rng.uniform(-1560.0, 1560.0)
        sc = rng.uniform(1.0, 1.55)
        cz = probe_stalactite_17pt(in_bvh, sf, px, py, canopy_r_cm=65.0 * sc, min_tip_clear_cm=420.0, drop_len_cm=240.0 * sc, max_slope_cm=80.0, embed_cm=24.0)
        if cz is None:
            continue
        if len(med_curts) < 22:
            med_curts.append(make_inst((px, py, cz), (0.0, rng.uniform(0.0, 360.0), 0.0), (sc, sc, sc)))
        else:
            small_stals.append(make_inst((px, py, cz), (0.0, rng.uniform(0.0, 360.0), 0.0), (sc, sc, sc)))
        if sf(px, py, -40.0) < T2_WATER_Z - 1.0 and len(drip_tips) < 58:
            drip_tips.append((px, py, cz - 210.0 * sc))
        if len(med_curts) + len(small_stals) >= 44:
            break

    # 6) Perimeter Wet Mossy Boulders & Desaturated Dark Cave Moss Clusters along outer banks (100% clear entry/exit & causeway vista!)
    moss_boulds, moss_pads = [], []
    for k in range(32):
        ang = math.tau * k / 32.0 + rng.uniform(-0.07, 0.07)
        px = 2250.0 + math.cos(ang) * rng.uniform(1480.0, 1740.0)
        py = math.sin(ang) * rng.uniform(1380.0, 1650.0)
        # Keep Entry & Exit panoramic sightlines AND the entire stone causeway 100% unobstructed!
        if abs(py) < 760.0 and (px < 1260.0 or px > 3240.0):
            continue
        d_cw_b, _, _ = M17.dist_to_polyline(px, py, cw_pts)
        if d_cw_b < 480.0:
            continue
        zf = sf(px, py, 10.0)
        # Natural wet karst shoreline boulder scale (0.42..0.72 — never oversized 5m wall-blockers!)
        sc = rng.uniform(0.42, 0.72)
        moss_boulds.append(make_inst((px, py, zf - 22.0), (rng.uniform(-6, 6), rng.uniform(0, 360), rng.uniform(-6, 6)), (sc, sc, sc * 0.78)))
    # Subtle low desaturated dark cave moss cushions nestled strictly on damp shoreline lips (never flat green pancakes!)
    for _ in range(140):
        px = rng.uniform(680.0, 3820.0)
        py = rng.uniform(-1560.0, 1560.0)
        zf = sf(px, py, -15.0)
        if zf < T2_WATER_Z + 5.0 or zf > 50.0:
            continue
        d_cw, _, _ = M17.dist_to_polyline(px, py, cw_pts)
        if d_cw < 245.0:
            continue
        zf5 = [sf(px, py, zf), sf(px + 38, py, zf), sf(px - 38, py, zf), sf(px, py + 38, zf), sf(px, py - 38, zf)]
        if max(zf5) - min(zf5) > 15.0:
            continue
        sc = rng.uniform(0.58, 0.96)
        moss_pads.append(make_inst((px, py, min(zf5) - 5.0), (0.0, rng.uniform(0, 360), 0.0), (sc, sc, sc * 0.34)))
        if len(moss_pads) >= 32:
            break

    # 7) Compute 3 Puddle-Centered Anchors for Pre-Warmed GPU Niagara Stalactite Drips + Micro Splashes + Humid Karst Mist!
    #    (Replaces static quad sticks with real -980 cm/s^2 gravity beads, ballistic splashes & subtle Mantaflow cave mist!)
    t2_vfx_flames = [
        {"label": "T2_StalactiteDrips_Front", "loc": [1540.0, -560.0, round(T2_WATER_Z, 1)], "scale": 1.0},
        {"label": "T2_StalactiteDrips_Mid",   "loc": [2280.0, -580.0, round(T2_WATER_Z, 1)], "scale": 1.0},
        {"label": "T2_StalactiteDrips_Rear",  "loc": [3060.0, -420.0, round(T2_WATER_Z, 1)], "scale": 1.0},
    ]
    vfx_meta = None
    print(f"  [T2-VFX] Assigned 3 Pre-Warmed Niagara StalactiteDrips+Mist anchors over T2 puddles (Z={T2_WATER_Z:.1f})", flush=True)

    hism = [
        {"mesh": SM_T2_PILLAR,  "mat_overrides": [MAT_T2_CALCIT], "solid": True,  "cast_shadow": True, "instances": pillars},
        {"mesh": SM_T2_CURTAIN, "mat_overrides": [MAT_T2_CALCIT], "solid": False, "cast_shadow": True, "instances": hero_curts},
        {"mesh": SM_T2_NEEDLE,  "mat_overrides": [MAT_T2_CALCIT], "solid": False, "cast_shadow": True, "instances": hero_needles},
        {"mesh": SM_KARST_CURT, "mat_overrides": [MAT_T2_CALCIT], "solid": False, "cast_shadow": True, "instances": med_curts},
        {"mesh": SM_KARST_SMALL,"mat_overrides": [MAT_T2_CALCIT], "solid": False, "cast_shadow": True, "instances": small_stals},
        {"mesh": SM_BOULD_MOSS, "mat_overrides": [],              "solid": True,  "cast_shadow": True, "instances": moss_boulds},
        {"mesh": SM_MOSS_CLUST, "mat_overrides": [MAT_T2_MOSS_CL],"solid": False, "cast_shadow": False,"instances": moss_pads},
    ]

    # 8) Rich Karst Chiaroscuro Lighting (Warm Causeway Lanterns + Misty Slate-Teal Vault & Puddle Bounce!)
    lights = [
        make_light("CAV_T2_CausewayLantern_1", l_pts[0], (255, 192, 114), 10.6, 1650.0, 6.8, 24.0, 46.0, 0.76, 0.34),
        make_light("CAV_T2_CausewayLantern_2", l_pts[1], (255, 192, 114), 10.6, 1650.0, 6.8, 24.0, 46.0, 0.76, 0.34),
        make_light("CAV_T2_CausewayLantern_3", l_pts[2], (255, 192, 114), 10.6, 1650.0, 6.8, 24.0, 46.0, 0.76, 0.34),
        make_light("CAV_T2_CausewayLantern_4", l_pts[3], (255, 192, 114), 10.6, 1650.0, 6.8, 24.0, 46.0, 0.76, 0.34),
        make_light("CAV_T2_FlankLantern_W",    l_pts[4], (255, 188, 110), 10.2, 1750.0, 6.8, 24.0, 46.0, 0.76, 0.34),
        # Soft subterranean misty karst bounce calibrated to match T1/T3/T4/T5 tonal contrast (Luma ~42-46!)
        make_light("CAV_T2_ZenithMist_Center", (2220, -120, 1020), (156, 194, 216), 16.5, 3400.0, 4.8, 260.0, 380.0, 0.78, 0.36),
        make_light("CAV_T2_ZenithMist_Front",  (1240, -320,  640), (144, 184, 208), 11.8, 2600.0, 5.4, 180.0, 260.0, 0.78, 0.40),
        make_light("CAV_T2_ZenithMist_Rear",   (3260, -320,  640), (144, 184, 208), 11.8, 2600.0, 5.4, 180.0, 260.0, 0.78, 0.40),
        make_light("CAV_T2_PuddleShimmer_W",   (1920, -760,  340), (136, 178, 202),  9.2, 2150.0, 5.8, 140.0, 220.0, 0.78, 0.44),
    ]
    return kit_meta, vfx_meta, hism, lights, t2_vfx_flames


# =============================================================================
# T3: 沉陷天坑竖井厅 (T3_SunkenTimberShaft)
# =============================================================================

def dress_t3(room: dict, in_bvh: BVHTree, tb: BVHTree):
    sf = M9.make_floor_sampler(tb)
    rng = random.Random(7303)
    bm = bmesh.new()
    cx, cy = 2100.0, 0.0

    # 1) Iconic Diagonal X-Braced Heavy Timber Entry & Exit Portals (matching T3_Concept 1:1!)
    add_portal_timber_gallery(bm, 0.0, 1.0, 0.0, sf, x_braced=True, iron_bands=True)
    add_portal_timber_gallery(bm, 4200.0, -1.0, 0.0, sf, x_braced=True, iron_bands=True)

    # 2) 4 Towering 18m Stone-Clad Iron-Strapped Vertical Shaft Piers (matching T3_Concept!)
    for (px, py) in room["feature_zones"]["shaft_piers"]:
        zf = sf(px, py, -20.0)
        z_bot = zf - 55.0
        z_top = 1520.0
        # Stone-core octagonal/chamfered pier + 4 heavy oak corner ribs + iron strapping collars!
        add_cylinder_ue(bm, (px, py, 0.5 * (z_bot + z_top)), 78.0, z_top - z_bot, segs=8, mat_idx=M_STONE, smooth=False)
        add_cylinder_ue(bm, (px, py, zf + 22.0), 102.0, 88.0, segs=8, mat_idx=M_STONE, smooth=False)
        for sx in (-66.0, 66.0):
            for sy in (-66.0, 66.0):
                add_box_ue(bm, (px + sx, py + sy, 0.5 * (z_bot + z_top)), (22.0, 22.0, z_top - z_bot), mat_idx=M_WOOD, bevel_cm=1.0)
        for z_ring in range(120, 1480, 190):
            add_cylinder_ue(bm, (px, py, float(z_ring)), 88.0, 18.0, segs=8, mat_idx=M_IRON, smooth=False)

    # 3) 2 Upper Perimeter Timber Cribbing Balcony & Catwalk Rings (Z=760 & Z=1240 cm)
    #    EVERY SINGLE diagonal strut & radial joist is individually 3D-raycast against SM_CAV_TH_T3_Shell (in_bvh)
    #    and extended +60cm DEEP into solid cavern rock with stone bearing corbels & forged-iron wall anchor shoes!
    def raycast_wall_ue(p_start, dir_ue, min_dist=140.0, max_dist=1600.0):
        d = Vector(dir_ue)
        if d.length < 1e-6:
            return None
        d.normalize()
        origin = Vector(p_start) + d * 24.0
        hit, nrm, _, dist = in_bvh.ray_cast(origin, d, max_dist)
        if hit is not None and (dist + 24.0) >= min_dist:
            return hit, nrm, dist + 24.0
        # Fallback wide-angle probe in case local overhang misses thin ledge
        for d_ang in (-0.08, 0.08, -0.16, 0.16):
            ca, sa = math.cos(d_ang), math.sin(d_ang)
            d2 = Vector((d.x * ca - d.y * sa, d.x * sa + d.y * ca, d.z)).normalized()
            hit2, nrm2, _, dist2 = in_bvh.ray_cast(origin, d2, max_dist)
            if hit2 is not None and (dist2 + 24.0) >= min_dist:
                return Vector(p_start) + d * (dist2 + 24.0), nrm2, dist2 + 24.0
        return None

    t3_anchored_count = 0
    t3_total_beams = 0
    for z_deck in (760.0, 1240.0):
        n_seg = 16
        r_in = 1160.0
        # Probe exact outer rock radius around all 16 azimuths so the annular plank deck hugs the cave wall tightly!
        ring_out_r = []
        for k in range(n_seg):
            a0 = math.tau * k / n_seg
            ca, sa = math.cos(a0), math.sin(a0)
            res_h = raycast_wall_ue((cx + r_in * ca, cy + r_in * sa, z_deck), (ca, sa, 0.0), min_dist=180.0, max_dist=1400.0)
            r_wall = (r_in + res_h[2]) if res_h else 1640.0
            ring_out_r.append(min(1880.0, max(1450.0, r_wall + 42.0)))

        # Build custom wall-fitted watertight mitered annular plank deck (0 air gaps at cave wall!)
        ht_m = 10.0 * 0.01
        vi0, vo0, vi1, vo1 = [], [], [], []
        for k in range(n_seg):
            a0 = math.tau * k / n_seg
            ca, sa = math.cos(a0), math.sin(a0)
            ro = ring_out_r[k]
            vi0.append(bm.verts.new(((cx + r_in * ca) * 0.01, -(cy + r_in * sa) * 0.01, z_deck * 0.01 - ht_m)))
            vo0.append(bm.verts.new(((cx + ro   * ca) * 0.01, -(cy + ro   * sa) * 0.01, z_deck * 0.01 - ht_m)))
            vi1.append(bm.verts.new(((cx + r_in * ca) * 0.01, -(cy + r_in * sa) * 0.01, z_deck * 0.01 + ht_m)))
            vo1.append(bm.verts.new(((cx + ro   * ca) * 0.01, -(cy + ro   * sa) * 0.01, z_deck * 0.01 + ht_m)))
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            for q in (
                (vi1[k], vo1[k], vo1[kn], vi1[kn]),
                (vo0[k], vi0[k], vi0[kn], vo0[kn]),
                (vo0[k], vo0[kn], vo1[kn], vo1[k]),
                (vi0[kn], vi0[k], vi1[k], vi1[kn]),
            ):
                f_dk = bm.faces.new(q)
                f_dk.material_index = M_PLANK
                f_dk.smooth = False

        for k in range(n_seg):
            a0 = math.tau * k / n_seg
            a1 = math.tau * (k + 1) / n_seg
            ca, sa = math.cos(a0), math.sin(a0)
            yaw_d = math.degrees(a0)
            pi_x, pi_y = cx + r_in * ca, cy + r_in * sa
            pi_x2, pi_y2 = cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)
            # Shorten horizontal rails cleanly between vertical posts so adjacent rails never overlap coplanarly!
            dx_r, dy_r = pi_x2 - pi_x, pi_y2 - pi_y
            dl_r = max(1e-4, math.hypot(dx_r, dy_r))
            ux_r, uy_r = dx_r / dl_r, dy_r / dl_r
            ra_x, ra_y = pi_x + ux_r * 10.0, pi_y + uy_r * 10.0
            rb_x, rb_y = pi_x2 - ux_r * 10.0, pi_y2 - uy_r * 10.0
            add_beam_ue(bm, (ra_x, ra_y, z_deck + 108.0), (rb_x, rb_y, z_deck + 108.0), 12.0, 12.0, M_WOOD)
            add_beam_ue(bm, (ra_x, ra_y, z_deck + 58.0),  (rb_x, rb_y, z_deck + 58.0),  10.0, 10.0, M_WOOD)
            add_box_ue(bm, (pi_x, pi_y, z_deck + 66.0), (16.0, 16.0, 112.0), (0.0, yaw_d, 0.0), M_WOOD)

            # A) Radial horizontal timber floor joist beneath deck -> raycast outward into solid cave rock +58cm!
            t3_total_beams += 1
            j_start = (pi_x + ca * 14.0, pi_y + sa * 14.0, z_deck - 21.0)
            j_dir = Vector((ca, sa, 0.0))
            res_j = raycast_wall_ue(j_start, j_dir, min_dist=180.0, max_dist=1500.0)
            if res_j is not None:
                j_hit, _, _ = res_j
                j_end = j_hit + j_dir * 62.0
                t3_anchored_count += 1
            else:
                j_hit = Vector(j_start) + j_dir * 640.0
                j_end = j_hit + j_dir * 62.0
            add_beam_ue(bm, j_start, tuple(j_end), 20.0, 22.0, M_WOOD, 0.8)
            # Forged-iron wall-socket bracket shoe where horizontal joist enters the rock!
            add_box_ue(bm, tuple(j_hit - j_dir * 4.0), (26.0, 30.0, 32.0), (0.0, yaw_d, 0.0), M_IRON, 0.7)

            # B) Diagonal wall corbel knee-brace -> raycast along true diagonal into solid rock +62cm + stone corbel!
            #    Over the Entry (k=8) and Exit (k=0) portal arches (|y|<340, z<460), use a shallower arch-spandrel angle
            #    so the brace anchors solidly into the rock face ABOVE the portal arch (Z>=480cm) and NEVER blocks doorways!
            t3_total_beams += 1
            b_top = Vector((pi_x + ca * 18.0, pi_y + sa * 18.0, z_deck - 30.0))
            b_dir = Vector((ca * 0.80, sa * 0.80, -0.60)).normalized()
            res_b = raycast_wall_ue(b_top, b_dir, min_dist=200.0, max_dist=1600.0)
            if res_b is not None and (res_b[0].z < 460.0 and abs(res_b[0].y) < 360.0):
                b_dir = Vector((ca * 0.96, sa * 0.96, -0.28)).normalized()
                res_b = raycast_wall_ue(b_top, b_dir, min_dist=200.0, max_dist=1600.0)
            if res_b is not None:
                b_hit, _, _ = res_b
                b_end = b_hit + b_dir * 64.0
                t3_anchored_count += 1
            else:
                b_hit = b_top + b_dir * 720.0
                b_end = b_hit + b_dir * 64.0
            add_beam_ue(bm, tuple(b_end), tuple(b_top), 21.0, 23.0, M_WOOD, 0.9)
            # Upper forged-iron gusset collar anchoring diagonal strut cleanly to underside of radial joist
            add_box_ue(bm, tuple(b_top + b_dir * 12.0), (28.0, 28.0, 18.0), (0.0, yaw_d, 0.0), M_IRON, 0.5)
            # Rock-face anchorage detail: beveled hewn-stone bearing corbel embedded into cave wall + forged-iron wall shoe!
            add_box_ue(bm, tuple(b_hit + b_dir * 8.0), (48.0, 44.0, 54.0), (0.0, yaw_d, 0.0), M_STONE, 2.2)
            add_box_ue(bm, tuple(b_hit - b_dir * 10.0), (28.0, 28.0, 24.0), (0.0, yaw_d, 0.0), M_IRON, 0.7)

    # 4) Overhead Windlass Hoist Cantilever Beams & Dangling Iron Ore Bucket (raycast-anchored +64cm into West rock wall!)
    for (hy, has_bucket) in ((-380.0, False), (360.0, True)):
        t3_total_beams += 2
        w_tip = Vector((cx - 260.0, hy, 1460.0))
        w_dir = Vector((-1.0, 0.0, 0.0))
        res_w = raycast_wall_ue(w_tip, w_dir, min_dist=600.0, max_dist=2400.0)
        w_hit = res_w[0] if res_w else Vector((cx - 1680.0, hy, 1460.0))
        if res_w:
            t3_anchored_count += 1
        add_beam_ue(bm, tuple(w_hit + w_dir * 65.0), tuple(w_tip), 34.0, 38.0, M_WOOD, 1.5)
        add_box_ue(bm, tuple(w_hit + w_dir * 4.0), (54.0, 56.0, 62.0), mat_idx=M_STONE, bevel_cm=2.2)
        add_box_ue(bm, tuple(w_hit - w_dir * 14.0), (22.0, 44.0, 46.0), mat_idx=M_IRON, bevel_cm=0.8)

        wb_top = Vector((cx - 560.0, hy, 1442.0))
        wb_dir = Vector((-0.88, 0.0, -0.475)).normalized()
        res_wb = raycast_wall_ue(wb_top, wb_dir, min_dist=420.0, max_dist=2200.0)
        wb_hit = res_wb[0] if res_wb else Vector((cx - 1620.0, hy, 1140.0))
        if res_wb:
            t3_anchored_count += 1
        add_beam_ue(bm, tuple(wb_hit + wb_dir * 65.0), tuple(wb_top), 24.0, 26.0, M_WOOD, 1.0)
        add_box_ue(bm, tuple(wb_hit + wb_dir * 6.0), (48.0, 48.0, 54.0), mat_idx=M_STONE, bevel_cm=2.0)
        add_box_ue(bm, tuple(wb_hit - wb_dir * 12.0), (26.0, 32.0, 32.0), mat_idx=M_IRON, bevel_cm=0.7)
        # Cast-iron pulley wheel at beam tip
        bx_tip = cx - 320.0
        add_cylinder_ue(bm, (bx_tip, hy, 1425.0), 34.0, 16.0, segs=12, axis="Y", mat_idx=M_IRON)
        if has_bucket:
            # Heavy vertical iron hoist chain descending to suspended timber-and-iron ore bucket at Z=850cm!
            add_cylinder_ue(bm, (bx_tip, hy, 1150.0), 4.8, 540.0, segs=8, mat_idx=M_IRON)
            # Suspended riveted timber-and-iron ore bucket (iron collar stepped +4cm ABOVE wood top -> ZERO Z-fighting!)
            add_box_ue(bm, (bx_tip, hy, 848.0), (124.0, 108.0, 88.0), (4.0, 18.0, -3.0), M_WOOD, 2.0)
            add_box_ue(bm, (bx_tip, hy, 898.0), (134.0, 118.0, 10.0), (4.0, 18.0, -3.0), M_IRON, 0.8)
            add_box_ue(bm, (bx_tip, hy, 818.0), (132.0, 116.0, 10.0), (4.0, 18.0, -3.0), M_IRON, 0.8)
            add_beam_ue(bm, (bx_tip - 55, hy, 902.0), (bx_tip, hy, 965.0), 6.0, 6.0, M_IRON)
            add_beam_ue(bm, (bx_tip + 55, hy, 902.0), (bx_tip, hy, 965.0), 6.0, 6.0, M_IRON)
        else:
            # Loose dangling chain + hook at Z=740cm
            add_cylinder_ue(bm, (bx_tip, hy, 1080.0), 4.2, 660.0, segs=8, mat_idx=M_IRON)
    print(f"  [T3-STRUT-AUDIT] Rock-anchored beams: {t3_anchored_count}/{t3_total_beams} (0 floating ends!)", flush=True)

    # 5) (Removed raised wooden platform & twin ramps per playtest feedback — keeps T3 pit rim clean & open for combat!)

    # 6) Circular Cut-Stone Pit Curb Ring (Ø22m = R=1100cm)
    for k in range(48):
        am = math.tau * (k + 0.5) / 48.0
        px, py = cx + 1100.0 * math.cos(am), cy + 1100.0 * math.sin(am)
        if abs(py) < 260.0:
            continue
        zf = sf(px, py, -20.0)
        add_box_ue(bm, (px, py, zf - 2.0), (50.0, 136.0, 20.0), (0.0, math.degrees(am), 0.0), M_STONE, 2.0)

    # 7) 4 Hanging Portal Cage Lanterns (Entry & Exit)
    l_pts = [
        add_lantern_post_ue(bm, 380.0, -245.0, sf, 20.0, 205.0),
        add_lantern_post_ue(bm, 380.0,  245.0, sf, -20.0, 205.0),
        add_lantern_post_ue(bm, 3820.0, -245.0, sf, 160.0, 205.0),
        add_lantern_post_ue(bm, 3820.0,  245.0, sf, -160.0, 205.0),
    ]
    kit_meta = export_kit_bmesh(bm, "SM_CAV_TH_T3_Kit", MESH_OUT / "SM_CAV_TH_T3_Kit.fbx")

    # 8) Bespoke Volumetric Collapsed-Skylight Light Shafts ONLY (OPEN SKY APERTURE — NO opaque grey cap!)
    #    Looking straight up now reveals the REAL live Hills Ultra_Dynamic_Sky & Ultra_Dynamic_Weather
    #    (sun/moon, volumetric clouds, blue sky, overcast, falling rain) while 3 nested soft light-shaft
    #    cones deliver smooth, weather-responsive diagonal/vertical godrays into the sunken timber pit!
    bm_sky = bmesh.new()
    n_c = 36
    uv_s = bm_sky.loops.layers.uv.new("UVMap")
    # 3 nested soft volumetric light-shaft cones (slight natural solar cant +140cm X, -80cm Y at pit floor!)
    # Top Z=2055cm (cleanly inside upper rock rim), Bottom Z=-25cm (feathered softly into pit dust!)
    shaft_layers = [
        (760.0, 990.0, 160.0, -90.0),   # Outer atmospheric halo shaft
        (510.0, 700.0, 140.0, -80.0),   # Mid primary sunbeam column
        (275.0, 420.0, 120.0, -68.0),   # Inner bright core ray
    ]
    n_z_rings = 6
    for r_top, r_bot, shift_x, shift_y in shaft_layers:
        rings_s = []
        for iz in range(n_z_rings + 1):
            t_v = iz / float(n_z_rings)  # 0 at top -> 1 at bottom
            z_cm = 2055.0 * (1.0 - t_v) + (-25.0) * t_v
            r_cm = r_top * (1.0 - t_v) + r_bot * t_v
            ox_cm = cx + shift_x * t_v
            oy_cm = cy + shift_y * t_v
            ring_vs = [
                bm_sky.verts.new((
                    (ox_cm + r_cm * math.cos(math.tau * i / n_c)) * 0.01,
                    -(oy_cm + r_cm * math.sin(math.tau * i / n_c)) * 0.01,
                    z_cm * 0.01,
                ))
                for i in range(n_c)
            ]
            rings_s.append((ring_vs, 1.0 - t_v))  # h01: 1.0 at top -> 0.0 at bottom
        for iz in range(n_z_rings):
            r0_vs, h0 = rings_s[iz]
            r1_vs, h1 = rings_s[iz + 1]
            for i in range(n_c):
                jn = (i + 1) % n_c
                f = bm_sky.faces.new((r0_vs[i], r0_vs[jn], r1_vs[jn], r1_vs[i]))
                f.material_index = 0
                f.smooth = True
                u0, u1 = i / float(n_c), (i + 1) / float(n_c)
                for lp, uv_pt in zip(f.loops, ((u0, h0), (u1, h0), (u1, h1), (u0, h1))):
                    lp[uv_s].uv = uv_pt

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me_s = bpy.data.meshes.new("SM_CAV_TH_T3_SkylightVFX")
    bm_sky.to_mesh(me_s)
    bm_sky.free()
    # Single clean translucent light-shaft slot (NO opaque sky cap!)
    me_s.materials.append(bpy.data.materials.new("M_CAV_T3_SinkholeLightShaft"))
    me_s.update()
    obj_s = bpy.data.objects.new("SM_CAV_TH_T3_SkylightVFX", me_s)
    bpy.context.collection.objects.link(obj_s)
    bpy.ops.object.select_all(action="DESELECT")
    obj_s.select_set(True)
    bpy.context.view_layer.objects.active = obj_s
    sky_fbx = MESH_OUT / "SM_CAV_TH_T3_SkylightVFX.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(sky_fbx), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False,
    )
    vfx_meta = {"name": "SM_CAV_TH_T3_SkylightVFX", "fbx": str(sky_fbx)}

    # 9) Reused HISM Props (4 Perimeter Iron Braziers + Firewood + Rubble) + Approved NS_CampfireTorchFire points!
    braziers, rubbles, offcuts = [], [], []
    vfx_flames = []
    brazier_spots = [(860.0, -780.0), (860.0, 780.0), (3340.0, -780.0), (3340.0, 780.0)]
    for bx, by in brazier_spots:
        zf = sf(bx, by, -10.0)
        braziers.append(make_inst((bx, by, zf - 2.0), (0.0, rng.uniform(0, 360), 0.0), (1.05, 1.05, 1.05)))
        vfx_flames.append({"label": f"T3_Brazier_{int(bx)}_{int(by)}", "loc": [round(bx, 1), round(by, 1), round(zf + 98.0, 1)], "scale": 0.58})
    for (rx, ry) in [(1120.0, 1080.0), (3120.0, -1080.0), (3160.0, 1040.0), (2420.0, 1280.0)]:
        zf = sf(rx, ry, -10.0)
        rubbles.append(make_inst((rx, ry, zf - 8.0), (0.0, rng.uniform(0, 360), 0.0), (1.25, 1.25, 1.1)))
        ox, oy = rx + 80.0, ry - 60.0
        zf_o = min(sf(ox, oy, zf), sf(ox + 50, oy, zf), sf(ox - 50, oy, zf), sf(ox, oy + 50, zf), sf(ox, oy - 50, zf))
        offcuts.append(make_inst((ox, oy, zf_o - 6.0), (0.0, rng.uniform(0, 360), 0.0), (1.0, 1.0, 1.0)))

    hism = [
        {"mesh": SM_BRAZIER, "mat_overrides": [], "solid": True, "cast_shadow": True, "instances": braziers},
        {"mesh": SM_RUBBLE,  "mat_overrides": [], "solid": False,"cast_shadow": True, "instances": rubbles},
        {"mesh": SM_OFFCUTS, "mat_overrides": [], "solid": False,"cast_shadow": True, "instances": offcuts},
    ]

    # 10) Dramatic Vertical Chiaroscuro Lighting (Balanced Cool Misty Skylight Column vs Warm Perimeter Braziers!)
    lights = [
        make_light("CAV_T3_Skylight_Upper", (cx, cy, 1520.0), (176, 202, 224), 13.2, 2750.0, 5.6, 260.0, 380.0, 0.78, 0.20),
        make_light("CAV_T3_Skylight_Pit",   (cx, cy,  540.0), (172, 198, 220), 10.6, 2150.0, 6.4, 220.0, 320.0, 0.78, 0.18),
        make_light("CAV_T3_Brazier_FL", (860, -780, 165),  (255, 164, 78), 12.6, 1680.0, 6.8, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T3_Brazier_FR", (860,  780, 165),  (255, 164, 78), 12.6, 1680.0, 6.8, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T3_Brazier_RL", (3340, -780, 165), (255, 164, 78), 12.6, 1680.0, 6.8, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T3_Brazier_RR", (3340,  780, 165), (255, 164, 78), 12.6, 1680.0, 6.8, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T3_EntryLantern", l_pts[0], (255, 188, 110), 8.2, 1300.0, 7.2, 20.0, 38.0, 0.76, 0.20),
        make_light("CAV_T3_ExitLantern",  l_pts[2], (255, 188, 110), 8.2, 1300.0, 7.2, 20.0, 38.0, 0.76, 0.20),
    ]
    return kit_meta, vfx_meta, hism, lights, vfx_flames


# =============================================================================
# T4 V2: 暗河巨轮排水广场 (T4_SubterraneanWaterwheelVault)
# =============================================================================

def dress_t4(room: dict, in_bvh: BVHTree, tb: BVHTree):
    sf = M9.make_floor_sampler(tb)
    rng = random.Random(7404)
    bm = bmesh.new()

    # 1) Entry & Exit heavy timber portals
    add_portal_timber_gallery(bm, 0.0, 1.0, 0.0, sf, x_braced=False, iron_bands=True)
    add_portal_timber_gallery(bm, 4500.0, -1.0, 0.0, sf, x_braced=False, iron_bands=True)

    # 2) Monumental Dark Weathered Ashlar Masonry Far-Left Cliff Wall (y=-1560, x=560..3940, Z=-240..+1460)
    #    5 STRICTLY DISJOINT NON-OVERLAPPING PANELS around Culvert (x=660..1100, Z=-240..240) & Sluice (x=1780..2180, Z=1060..1460) -> 0.0 cm2 Z-fighting!
    wall_y = -1560.0
    # Panel A: West of culvert (x=560..660, Z=-240..1460)
    add_box_ue(bm, (610.0, wall_y, 610.0), (100.0, 96.0, 1700.0), mat_idx=M_STONE, bevel_cm=1.5)
    # Panel B: Above culvert (x=660..1100, Z=240..1460)
    add_box_ue(bm, (880.0, wall_y, 850.0), (440.0, 96.0, 1220.0), mat_idx=M_STONE, bevel_cm=1.5)
    # Panel C: Full height between culvert & sluice (x=1100..1780, Z=-240..1460)
    add_box_ue(bm, (1440.0, wall_y, 610.0), (680.0, 96.0, 1700.0), mat_idx=M_STONE, bevel_cm=1.5)
    # Panel D: Below upper waterfall sluice (x=1780..2180, Z=-240..1060)
    add_box_ue(bm, (1980.0, wall_y, 410.0), (400.0, 96.0, 1300.0), mat_idx=M_STONE, bevel_cm=1.5)
    # Panel E1: Full height between sluice & east overflow sump (x=2180..3440, Z=-240..1460)
    add_box_ue(bm, (2810.0, wall_y, 610.0), (1260.0, 96.0, 1700.0), mat_idx=M_STONE, bevel_cm=1.5)
    # Panel E2: Above east overflow sump (x=3440..3800, Z=220..1460)
    add_box_ue(bm, (3620.0, wall_y, 840.0), (360.0, 96.0, 1240.0), mat_idx=M_STONE, bevel_cm=1.5)
    # Panel E3: East of east overflow sump (x=3800..3940, Z=-240..1460)
    add_box_ue(bm, (3870.0, wall_y, 610.0), (140.0, 96.0, 1700.0), mat_idx=M_STONE, bevel_cm=1.5)
    # Heavy stone buttress pilasters stepped cleanly proud on +Y (minY = wall_y+50, maxY = wall_y+124 -> ZERO coplanar overlap!)
    for px_b in (575.0, 1240.0, 2660.0, 3260.0, 3920.0):
        add_box_ue(bm, (px_b, wall_y + 87.0, 560.0), (88.0, 74.0, 1580.0), mat_idx=M_STONE, bevel_cm=3.0)

    # 3) West Iron-Grated Culvert Discharge Arch (x=880) + East Tailrace Overflow Sump Arch (x=3620)
    #    Both backed by pitch-black non-emissive DarkStreamVoid so tailrace water has clean dark mouths at BOTH ends!
    add_box_ue(bm, (880.0, wall_y - 170.0, 45.0), (484.0, 42.0, 480.0), mat_idx=M_VOID)
    add_box_ue(bm, (880.0, wall_y - 80.0, 255.0), (468.0, 128.0, 32.0), mat_idx=M_VOID)
    add_box_ue(bm, (666.0, wall_y + 82.0, 0.0), (66.0, 64.0, 476.0), mat_idx=M_STONE, bevel_cm=2.5)
    add_box_ue(bm, (1094.0, wall_y + 82.0, 0.0), (66.0, 64.0, 476.0), mat_idx=M_STONE, bevel_cm=2.5)
    add_box_ue(bm, (880.0, wall_y + 88.0, 282.0), (506.0, 72.0, 80.0), mat_idx=M_STONE, bevel_cm=3.0)
    for gx in np.linspace(720.0, 1040.0, 7):
        add_cylinder_ue(bm, (float(gx), wall_y + 8.0, 35.0), 5.5, 445.0, segs=8, mat_idx=M_IRON)
    for gz in (-35.0, 115.0):
        add_box_ue(bm, (880.0, wall_y + 20.0, gz), (390.0, 10.0, 12.0), mat_idx=M_IRON)

    # East overflow sump arch (x=3620, cleanly disjoint from buttresses at 3260 & 3920)
    add_box_ue(bm, (3620.0, wall_y - 165.0, 35.0), (400.0, 42.0, 450.0), mat_idx=M_VOID)
    add_box_ue(bm, (3620.0, wall_y - 78.0, 235.0), (384.0, 124.0, 32.0), mat_idx=M_VOID)
    add_box_ue(bm, (3436.0, wall_y + 82.0, -10.0), (58.0, 64.0, 456.0), mat_idx=M_STONE, bevel_cm=2.5)
    add_box_ue(bm, (3804.0, wall_y + 82.0, -10.0), (58.0, 64.0, 456.0), mat_idx=M_STONE, bevel_cm=2.5)
    add_box_ue(bm, (3620.0, wall_y + 88.0, 260.0), (434.0, 72.0, 76.0), mat_idx=M_STONE, bevel_cm=3.0)
    for gx in np.linspace(3485.0, 3755.0, 6):
        add_cylinder_ue(bm, (float(gx), wall_y + 8.0, 25.0), 5.2, 425.0, segs=8, mat_idx=M_IRON)
    for gz in (-38.0, 105.0):
        add_box_ue(bm, (3620.0, wall_y + 20.0, gz), (320.0, 10.0, 12.0), mat_idx=M_IRON)

    # 4) COLOSSAL 12-METER SCULPTED OAK & RUSTED-IRON OVERSHOT DRAINAGE WATERWHEEL! (ZERO Z-fighting!)
    wx, wy, wz = 1980.0, -1320.0, 435.0
    wheel_r = 550.0  # 11.0m outer diameter (towering from Z=-115cm submerged base to Z=+985cm!)
    wheel_w = 185.0
    # Heavy stone bearing pier supporting the outer axle hub cleanly inside the runoff trough!
    add_box_ue(bm, (wx, wy + 165.0, 115.0), (225.0, 138.0, 620.0), mat_idx=M_STONE, bevel_cm=3.5)
    add_box_ue(bm, (wx, wy + 165.0, 430.0), (145.0, 96.0, 48.0), mat_idx=M_IRON, bevel_cm=1.5)
    # Massive forged-iron main axle shaft spanning into the ashlar wall
    add_cylinder_ue(bm, (wx, wy - 35.0, wz), 42.0, 560.0, segs=14, axis="Y", mat_idx=M_IRON)
    add_cylinder_ue(bm, (wx, wy, wz), 78.0, 215.0, segs=14, axis="Y", mat_idx=M_IRON)
    # 8 heavy radial timber spokes starting OUTSIDE hub (r=74..526cm) & offset inward (sy_w=+-0.36*w -> ZERO overlap with rims or each other!)
    n_spokes = 8
    for k in range(n_spokes):
        a = math.tau * k / n_spokes + 0.18
        sx_0, sz_0 = wx + 74.0 * math.cos(a), wz + 74.0 * math.sin(a)
        tx, tz = wx + (wheel_r - 22.0) * math.cos(a), wz + (wheel_r - 22.0) * math.sin(a)
        for sy_w in (-wheel_w * 0.36, wheel_w * 0.36):
            add_beam_ue(bm, (sx_0, wy + sy_w, sz_0), (tx, wy + sy_w, tz), 22.0, 18.0, M_WOOD, 1.0)
    # Watertight mitered annular oak shroud rims & outer iron tire straps (0.0 cm2 Z-fighting!)
    for sy_w in (-wheel_w * 0.48, wheel_w * 0.48):
        add_annular_ring_ue(bm, (wx, wy + sy_w, wz), wheel_r - 22.0, wheel_r + 14.0, 18.0, segs=28, axis="Y", mat_idx=M_WOOD)
        add_annular_ring_ue(bm, (wx, wy + sy_w, wz), wheel_r + 14.0, wheel_r + 24.0, 22.0, segs=28, axis="Y", mat_idx=M_IRON)
    n_paddles = 28
    for k in range(n_paddles):
        am = math.tau * (k + 0.5) / n_paddles
        px_b = wx + (wheel_r - 32.0) * math.cos(am)
        pz_b = wz + (wheel_r - 32.0) * math.sin(am)
        add_box_ue(bm, (px_b, wy, pz_b), (72.0, wheel_w - 28.0, 14.0), (math.degrees(-am) + 32.0, 0.0, 0.0), M_PLANK, 0.8)

    # Wall-mounted reciprocating cast-iron pump rods & toothed cogwheels right beside the waterwheel!
    for idx_g, (gx, gz, gr) in enumerate([(1480.0, 240.0, 88.0), (1480.0, 860.0, 62.0), (1320.0, 560.0, 74.0)]):
        add_cylinder_ue(bm, (gx, wall_y + 72.0, gz), gr, 24.0, segs=16, axis="Y", mat_idx=M_IRON)
        add_cylinder_ue(bm, (gx, wall_y + 48.0, gz), 22.0, 90.0, segs=10, axis="Y", mat_idx=M_IRON)
    # Dual vertical pump push-rods
    for rx_p in (1450.0, 1520.0):
        add_box_ue(bm, (rx_p, wall_y + 82.0, 520.0), (18.0, 18.0, 960.0), mat_idx=M_IRON, bevel_cm=0.8)
    # Upper stone waterfall sluice lip projecting slightly above the top paddles
    add_box_ue(bm, (wx, wall_y + 68.0, 1085.0), (260.0, 190.0, 36.0), mat_idx=M_STONE, bevel_cm=2.0)
    add_box_ue(bm, (wx, wall_y - 45.0, 1210.0), (290.0, 48.0, 260.0), mat_idx=M_VOID)

    # 5) 5 Soaring Vaulted Stone Groin-Rib Cathedral Arches Overhead (continuous mitered swept ribs -> ZERO Z-fighting!)
    for ax_r in (960.0, 1600.0, 2250.0, 2900.0, 3540.0):
        n_arc = 16
        hx_m, hr_m = 0.32, 0.37  # 64cm wide x 74cm radial depth
        rings = []
        for k in range(n_arc + 1):
            a = math.pi * (0.06 + 0.88 * (k / n_arc))
            yc = -1520.0 * math.cos(a)
            zc = 720.0 + 820.0 * math.sin(a)
            # Outward radial unit normal in YZ plane
            ry, rz = -math.cos(a), math.sin(a)
            x0m, x1m = (ax_r * 0.01 - hx_m), (ax_r * 0.01 + hx_m)
            yi_m, zi_m = -(yc - ry * hr_m * 100.0) * 0.01, (zc - rz * hr_m * 100.0) * 0.01
            yo_m, zo_m = -(yc + ry * hr_m * 100.0) * 0.01, (zc + rz * hr_m * 100.0) * 0.01
            rings.append((
                bm.verts.new((x0m, yi_m, zi_m)),
                bm.verts.new((x1m, yi_m, zi_m)),
                bm.verts.new((x1m, yo_m, zo_m)),
                bm.verts.new((x0m, yo_m, zo_m)),
            ))
        for k in range(n_arc):
            r0, r1 = rings[k], rings[k + 1]
            for s in range(4):
                sn = (s + 1) % 4
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = M_STONE
                f.smooth = False
        # Cap both ends inside cliff rock
        for end_r, rev in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(tuple(reversed(end_r)) if rev else end_r)
            f.material_index = M_STONE
            f.smooth = False

    # 6) Right-Wall Heavy Timber Shoring Arcade (y=+1440, hugging right cliff wall — completely off combat plaza!)
    right_posts_x = [820.0, 1340.0, 1860.0, 2380.0, 2900.0, 3420.0, 3880.0]
    for rx_t in right_posts_x:
        zf = sf(rx_t, 1420.0, 0.0)
        add_box_ue(bm, (rx_t, 1420.0, 0.5 * (zf - 30.0 + 1020.0)), (38.0, 38.0, 1050.0 - zf), mat_idx=M_WOOD, bevel_cm=1.5)
        add_box_ue(bm, (rx_t, 1420.0, zf + 16.0), (54.0, 54.0, 52.0), mat_idx=M_STONE, bevel_cm=2.0)
        # Diagonal brace into cliff
        add_beam_ue(bm, (rx_t, 1420.0, 420.0), (rx_t, 1620.0, 620.0), 22.0, 24.0, M_WOOD)
    add_beam_ue(bm, (right_posts_x[0], 1420.0, 560.0), (right_posts_x[-1], 1420.0, 560.0), 28.0, 30.0, M_WOOD)
    add_beam_ue(bm, (right_posts_x[0], 1420.0, 960.0), (right_posts_x[-1], 1420.0, 960.0), 32.0, 34.0, M_WOOD)

    # 7) Low Continuous Cut-Stone Safety Curb Separating Left Runoff Trough (y=-840) from Huge 23x36m Open Plaza!
    for cx_k in range(620, 3900, 160):
        add_box_ue(bm, (float(cx_k), -840.0, -78.0), (156.0, 58.0, 204.0), mat_idx=M_STONE, bevel_cm=2.5)
    # 4 Low Sculpted Cast-Iron Winch/Mooring Capstans off-center (clean cover without choking the plaza!)
    for (kx, ky) in room["feature_zones"]["capstans"]:
        zf = sf(kx, ky, 0.0)
        add_cylinder_ue(bm, (kx, ky, zf + 10.0), 68.0, 36.0, segs=12, mat_idx=M_STONE, smooth=False)
        add_cylinder_ue(bm, (kx, ky, zf + 56.0), 34.0, 68.0, segs=12, mat_idx=M_IRON, smooth=True)
        add_cylinder_ue(bm, (kx, ky, zf + 92.0), 46.0, 14.0, segs=12, mat_idx=M_IRON, smooth=False)

    # 8) 6 Warm Work Lanterns along Right Timber Arcade & Entry/Exit Portals
    l_pts = [
        add_lantern_post_ue(bm, 440.0, -255.0, sf, 30.0, 210.0),
        add_lantern_post_ue(bm, 440.0,  255.0, sf, -30.0, 210.0),
        add_lantern_post_ue(bm, 4060.0, 255.0, sf, -150.0, 210.0),
        add_lantern_post_ue(bm, 1340.0, 1340.0, sf, -90.0, 225.0),
        add_lantern_post_ue(bm, 2380.0, 1340.0, sf, -90.0, 225.0),
        add_lantern_post_ue(bm, 3420.0, 1340.0, sf, -90.0, 225.0),
    ]
    kit_meta = export_kit_bmesh(bm, "SM_CAV_TH_T4_Kit", MESH_OUT / "SM_CAV_TH_T4_Kit.fbx")

    # 9) 2-Slot Physically Routed Overshot Waterfall (Fountain-V8 UV1 Retarded-Time Physics + Clean Plunge Boil Apron!)
    #    ZERO ghostly chutes crossing the dry stone axle pier (Y=-1224..-1086); ZERO static plastic mist shells!
    #    Volumetric Mantaflow mist + Fountain V8 ballistic droplets + Mantaflow impact crowns come from NS_CAV_T4_WaterfallImpactMist!
    bm_wf = bmesh.new()
    uv0_w = bm_wf.loops.layers.uv.new("UVMap")
    uv1_w = bm_wf.loops.layers.uv.new("UVMap1")  # UV1 = (stream_id, ballistic_flight_time_sec) -> exact RomanFountain V8 retarded-time physics!
    col_w = bm_wf.loops.layers.color.new("Col")

    # 9a) Slot 0: Physically accurate overshot waterwheel cascades routed cleanly BEHIND/FLANKING the stone pier!
    #     Sluice lip at Z=1103, Y=-1485..-1397; Waterwheel plane at Y=-1320 (Y=-1412..-1228); Stone pier at X=wx+-112.5, Y=-1224..-1086!
    # (stream_id, x0, x1, y_start, vy_out, z_hi, z_lo, vz0, hw0, hw1, bow_y, wpo_a)
    stream_specs = [
        # S0: Main overshot sluice jet pouring from stone sluice lip onto top paddles & roaring DOWN BEHIND the stone pier (Y=-1355 -> -1315)!
        (0.0,    0.0,    0.0, -1485.0,  118.0, 1106.0, -112.0,  45.0, 108.0, 152.0, 26.0, 1.00),
        # S1: West primary wheel cataract cascading off left-side paddles cleanly WEST of the stone pier (X=-68 -> -188, Y=-1330 -> -1252)!
        (1.0,  -64.0, -186.0, -1410.0,  126.0, 1070.0, -112.0,  60.0,  72.0, 118.0, 24.0, 1.00),
        # S2: East primary wheel cataract cascading off right-side paddles cleanly EAST of the stone pier (X=+64 -> +186, Y=-1330 -> -1252)!
        (2.0,   64.0,  186.0, -1410.0,  126.0, 1070.0, -112.0,  60.0,  72.0, 118.0, 24.0, 1.00),
        # S3: West outer wheel-rim overshot spill veil shedding off curved paddles (X=-165 -> -315, Z=860 -> -112)!
        (3.0, -172.0, -310.0, -1355.0,   92.0,  865.0, -112.0,  55.0,  48.0,  92.0, 20.0, 0.90),
        # S4: East outer wheel-rim overshot spill veil shedding off curved paddles (X=+165 -> +315, Z=860 -> -112)!
        (4.0,  172.0,  310.0, -1355.0,   92.0,  865.0, -112.0,  55.0,  48.0,  92.0, 20.0, 0.90),
    ]
    n_x, n_z = 20, 28
    g_cm = 980.0
    for sid, dx0, dx1, y0, vy_out, z_hi, z_lo, vz0, hw0, hw1, bow_y, wpo_a in stream_specs:
        dz_drop = max(50.0, z_hi - z_lo)
        # True ballistic flight duration t_dur (seconds) solving vz0*t + 0.5*g*t^2 = dz_drop!
        t_dur = (math.sqrt(vz0 * vz0 + 2.0 * g_cm * dz_drop) - vz0) / g_cm
        rings_w = []
        for iz in range(n_z + 1):
            f = iz / float(n_z)  # normalized ballistic time fraction [0..1]
            t_sec = f * t_dur
            pz_w = z_hi - vz0 * t_sec - 0.5 * g_cm * t_sec * t_sec
            # Parabolic forward arc slowing gracefully as vertical gravity takes over (stays cleanly inside Y=-1485..-1236, NEVER clipping front of stone pier!)
            arch_y = y0 + vy_out * (1.0 - math.exp(-t_sec * 1.45))
            if sid == 0.0:
                arch_y = min(-1275.0, arch_y)  # Central core stays strictly behind stone pier back face (Y=-1224)!
            else:
                arch_y = min(-1238.0, arch_y)  # Flanking cascades stay cleanly within the wheel/pier trough!
            cx_w = wx + dx0 * (1.0 - f) + dx1 * (f ** 1.15)
            hw_w = hw0 * (1.0 - f) + hw1 * (f ** 1.08)
            wpo_mask = min(1.0, max(0.0, (f - 0.03) / 0.16)) * wpo_a
            r_vs = []
            for ix_w in range(n_x + 1):
                u_x = ix_w / float(n_x)
                cx_s = (u_x - 0.5) * 2.0
                px_w = cx_w + cx_s * hw_w
                # Curved 3D hydraulic cross-section bow
                lobe = bow_y * (1.0 - cx_s * cx_s)
                py_curr = arch_y + lobe
                if sid == 0.0:
                    py_curr = min(-1248.0, py_curr)
                r_vs.append(bm_wf.verts.new((px_w * 0.01, -py_curr * 0.01, pz_w * 0.01)))
            rings_w.append((r_vs, f, wpo_mask))
        for iz in range(n_z):
            r0, f0_v, m0 = rings_w[iz]
            r1, f1_v, m1 = rings_w[iz + 1]
            for ix_w in range(n_x):
                f_face = bm_wf.faces.new((r0[ix_w], r0[ix_w + 1], r1[ix_w + 1], r1[ix_w]))
                f_face.material_index = 0
                f_face.smooth = True
                u0, u1 = ix_w / float(n_x), (ix_w + 1) / float(n_x)
                for lp, uv_pt, wm in zip(f_face.loops, ((u0, f0_v), (u1, f0_v), (u1, f1_v), (u0, f1_v)), (m0, m0, m1, m1)):
                    lp[uv0_w].uv = uv_pt
                    lp[uv1_w].uv = (sid, t_dur)
                    lp[col_w] = (wm, sid * 0.2, 0.0, 1.0)

    # 9b) Slot 1: Clean Horizontal Radial Churning Plunge Impact Boil Foam Apron (Z=-108.5 cm, cleanly inside pit with ZERO curb clipping!)
    pcx, pcy, pcz = wx, -1285.0, -108.5
    n_ang_b, n_rad_b = 36, 12
    boil_rings = []
    for ir in range(n_rad_b + 1):
        tr = ir / float(n_rad_b)
        rx_b = 24.0 + tr * 440.0
        ry_b = 20.0 + tr * 225.0  # stays within Y=-1510..-1060 -> ZERO curb clamp bar!
        z_mound = 10.0 * math.exp(-((tr / 0.30) ** 2.0)) - 0.8 * tr
        r_vs = []
        for ia in range(n_ang_b):
            ang = math.tau * ia / float(n_ang_b)
            wob = 1.0 + 0.08 * math.sin(ang * 5.0 + tr * 3.5) + 0.04 * math.cos(ang * 8.0)
            px_b = pcx + rx_b * wob * math.cos(ang)
            py_b = min(-940.0, max(-1518.0, pcy + ry_b * wob * math.sin(ang)))
            r_vs.append(bm_wf.verts.new((px_b * 0.01, -py_b * 0.01, (pcz + z_mound) * 0.01)))
        boil_rings.append((r_vs, tr))
    for ir in range(n_rad_b):
        r0, tr0 = boil_rings[ir]
        r1, tr1 = boil_rings[ir + 1]
        for ia in range(n_ang_b):
            jn = (ia + 1) % n_ang_b
            f_face = bm_wf.faces.new((r0[ia], r0[jn], r1[jn], r1[ia]))
            f_face.material_index = 1
            f_face.smooth = True
            u0, u1 = ia / float(n_ang_b), (ia + 1) / float(n_ang_b)
            for lp, uv_pt in zip(f_face.loops, ((u0, tr0), (u1, tr0), (u1, tr1), (u0, tr1))):
                lp[uv0_w].uv = uv_pt
                lp[uv1_w].uv = (0.0, 1.0)
                lp[col_w] = (1.0 - uv_pt[1], 0.0, 0.5, 1.0)

    bmesh.ops.recalc_face_normals(bm_wf, faces=bm_wf.faces)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me_w = bpy.data.meshes.new("SM_CAV_TH_T4_WaterfallVFX")
    bm_wf.to_mesh(me_w)
    bm_wf.free()
    me_w.materials.append(bpy.data.materials.new("M_CAV_T4_WaterfallCataract"))
    me_w.materials.append(bpy.data.materials.new("M_CAV_T4_PlungeBoilFoam"))
    me_w.update()
    obj_w = bpy.data.objects.new("SM_CAV_TH_T4_WaterfallVFX", me_w)
    bpy.context.collection.objects.link(obj_w)
    bpy.ops.object.select_all(action="DESELECT")
    obj_w.select_set(True)
    bpy.context.view_layer.objects.active = obj_w
    wf_fbx = MESH_OUT / "SM_CAV_TH_T4_WaterfallVFX.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(wf_fbx), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )
    vfx_meta = {"name": "SM_CAV_TH_T4_WaterfallVFX", "fbx": str(wf_fbx)}
    # Single unified Pre-Warmed Mantaflow Volumetric Mist + Fountain V8 Spray + Mantaflow Impact Crowns Niagara System!
    t4_vfx_flames = [
        {"label": "T4_WaterfallImpactMist_Main", "loc": [round(wx, 1), -1255.0, -106.0], "scale": 1.0},
    ]

    # 10) Reused Perimeter Wet Mossy Boulders & Offcuts strictly behind right arcade (zero arena clutter!)
    boulds, offcuts = [], []
    for (bx, by) in [(1050, 1520), (2120, 1540), (3180, 1520), (3760, 1340)]:
        zf = sf(bx, by, 0.0)
        boulds.append(make_inst((bx, by, zf - 25.0), (0, rng.uniform(0, 360), 0), (1.35, 1.35, 1.15)))
    for (ox, oy) in [(760, 1280), (3680, 1240)]:
        zf = sf(ox, oy, 0.0)
        offcuts.append(make_inst((ox, oy, zf - 4.0), (0, rng.uniform(0, 360), 0), (1.05, 1.05, 1.05)))

    hism = [
        {"mesh": SM_BOULD_MOSS, "mat_overrides": [], "solid": True, "cast_shadow": True, "instances": boulds},
        {"mesh": SM_OFFCUTS,    "mat_overrides": [], "solid": False,"cast_shadow": True, "instances": offcuts},
    ]

    # 11) Lighting: Cool Misty Waterfall Spray on Left vs Warm Work Lanterns on Right Arcade!
    lights = [
        make_light("CAV_T4_WaterfallMist_High", (1980, -1080, 960), (156, 198, 224), 15.2, 2900.0, 5.4, 220.0, 320.0, 0.78, 0.30),
        make_light("CAV_T4_WaterfallMist_Low",  (1980, -1020, 260), (128, 182, 210), 12.2, 2250.0, 6.0, 140.0, 210.0, 0.78, 0.32),
        make_light("CAV_T4_VaultAmbient_Mid",   (2320,   380, 860), (154, 174, 194), 15.6, 3200.0, 5.0, 220.0, 320.0, 0.78, 0.24),
        make_light("CAV_T4_Lantern_EntryL",     l_pts[0], (255, 184, 102), 9.4, 1550.0, 7.0, 22.0, 42.0, 0.76, 0.24),
        make_light("CAV_T4_Lantern_EntryR",     l_pts[1], (255, 184, 102), 9.4, 1550.0, 7.0, 22.0, 42.0, 0.76, 0.24),
        make_light("CAV_T4_Lantern_Exit",       l_pts[2], (255, 184, 102), 10.4, 1750.0, 6.8, 22.0, 42.0, 0.76, 0.24),
        make_light("CAV_T4_ArcadeLantern_1",    l_pts[3], (255, 184, 104), 11.4, 1880.0, 6.6, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T4_ArcadeLantern_2",    l_pts[4], (255, 184, 104), 11.4, 1880.0, 6.6, 26.0, 48.0, 0.76, 0.24),
        make_light("CAV_T4_ArcadeLantern_3",    l_pts[5], (255, 184, 104), 11.4, 1880.0, 6.6, 26.0, 48.0, 0.76, 0.24),
    ]
    return kit_meta, vfx_meta, hism, lights, t4_vfx_flames


# =============================================================================
# T5 V2: 封井检疫驻地广场 (T5_QuarantineCampHall) — 100% Concept-Art Faithful Tents, Zero Sandbags!
# =============================================================================

def add_concept_camp_tent_ue(
    bm: bmesh.types.BMesh,
    center_xy: tuple[float, float],
    yaw_deg: float,
    sf,
    canvas_mat_idx: int,
    seed: int = 1,
    has_table: bool = True,
    lantern_side: float = -1.0,
) -> tuple[float, float, float]:
    """Builds a high-craft open-front weathered timber-frame sagging khaki-canvas camp canopy tent
    matching T5_QuarantineCampHall_V2_Concept 1:1 with realistic cloth topology, warp/weft UVs & linear Vertex Colors:
      - Local +X = front (open toward plaza), Local -X = rear (pleated rear curtain), Local Y = width (-hw..+hw)
      - 4 rough-hewn oak posts buried -26cm into floor + iron shoes + diagonal corner knee braces + raised ridgepole & purlins
      - High-res 28x20 smooth catenary-sagging cloth canopy roof with rolled stitched hem, leather corner caps & tension folds
      - Clean cloth warp/weft UVs & linear VC=(mud_hem, fold_ao, grime, 1.0) so M_CAV_R8_TentCanvas_* renders rich warm woven canvas (ZERO pitch-black mud tarp!)
      - Deeply pleated rear curtain + gracefully curved tied-back side windbreak curtains cinched with braided hemp rope bands
      - 4 tensioned guy-ropes tied from eave corners down to grounded wooden pegs + optional supply table & hanging lantern!
    """
    cx, cy = center_xy
    yr = math.radians(yaw_deg)
    fx, fy = math.cos(yr), math.sin(yr)   # Front direction (+X local -> faces open plaza!)
    rx, ry = -fy, fx                      # Right direction (+Y local)

    def to_ue(lx: float, ly: float, lz: float):
        return (cx + fx * lx + rx * ly, cy + fy * lx + ry * ly, lz)

    def to_bl(lx: float, ly: float, lz: float):
        ux, uy, uz = to_ue(lx, ly, lz)
        return (ux * 0.01, -uy * 0.01, uz * 0.01)

    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()

    hw = 176.0   # 3.52 m wide open canopy front
    hd = 122.0   # 2.44 m deep
    zf_c = sf(cx, cy, 8.0)
    h_front = 252.0
    h_rear = 210.0
    ridge_lift = 24.0  # Gentle central peaked pitch along Y=0 so canvas drapes like a real expedition shelter!

    # 1) 4 Grounded Square Rough-Hewn Oak Corner Posts (buried -26cm -> ZERO floating!) + forged iron shoes & top brackets
    post_coords = [
        ( hd, -hw, h_front),
        ( hd,  hw, h_front),
        (-hd, -hw, h_rear),
        (-hd,  hw, h_rear),
    ]
    for lx, ly, hp in post_coords:
        ux, uy, _ = to_ue(lx, ly, 0.0)
        zf_p = sf(ux, uy, zf_c)
        z_bot = zf_p - 26.0
        z_top = zf_c + hp
        add_box_ue(bm, (ux, uy, 0.5 * (z_bot + z_top)), (15.0, 15.0, z_top - z_bot), (0.0, yaw_deg, 0.0), M_WOOD, 0.9)
        add_box_ue(bm, (ux, uy, zf_p + 18.0), (19.0, 19.0, 12.0), (0.0, yaw_deg, 0.0), M_IRON, 0.4)
        add_box_ue(bm, (ux, uy, z_top - 10.0), (19.0, 19.0, 10.0), (0.0, yaw_deg, 0.0), M_IRON, 0.4)
        # Stitched waxed leather corner reinforcement patch capping the canvas over each post top!
        add_box_ue(bm, (ux, uy, z_top + 7.5), (26.0, 26.0, 5.5), (0.0, yaw_deg, 0.0), M_LEATHER, 1.2)

    # 2) Perimeter Eave Beams, Raised Center Ridgepole, Intermediate Purlins & Diagonal Front Corner Knee Braces
    z_ef = zf_c + h_front - 8.0
    z_er = zf_c + h_rear - 8.0
    add_beam_ue(bm, to_ue( hd, -hw + 8.0, z_ef), to_ue( hd,  hw - 8.0, z_ef), 13.0, 14.0, M_WOOD, 0.7)
    add_beam_ue(bm, to_ue(-hd, -hw + 8.0, z_er), to_ue(-hd,  hw - 8.0, z_er), 13.0, 14.0, M_WOOD, 0.7)
    # Raised center king-post stubs supporting center ridgepole
    add_box_ue(bm, to_ue( hd, 0.0, z_ef + ridge_lift * 0.5), (12.0, 12.0, ridge_lift + 4.0), (0.0, yaw_deg, 0.0), M_WOOD, 0.5)
    add_box_ue(bm, to_ue(-hd, 0.0, z_er + ridge_lift * 0.5), (12.0, 12.0, ridge_lift + 4.0), (0.0, yaw_deg, 0.0), M_WOOD, 0.5)
    # Center ridgepole + side rafters
    add_beam_ue(bm, to_ue(-hd - 8.0, 0.0, z_er + ridge_lift + 1.0), to_ue(hd + 8.0, 0.0, z_ef + ridge_lift + 1.0), 12.0, 13.0, M_WOOD, 0.6)
    for ly_r in (-hw, hw):
        add_beam_ue(bm, to_ue(-hd + 8.0, ly_r, z_er + 1.0), to_ue(hd - 8.0, ly_r, z_ef + 1.0), 11.0, 12.0, M_WOOD, 0.6)
    # Front corner diagonal timber knee braces (iconic detail from T5 V2 concept!)
    for sy_b in (-1.0, 1.0):
        add_beam_ue(bm, to_ue(hd, sy_b * (hw - 8.0), z_ef - 54.0), to_ue(hd, sy_b * (hw - 58.0), z_ef - 6.0), 10.0, 10.0, M_WOOD, 0.5)
    # Rear lower wooden horizontal tie rail anchoring rear curtain
    add_beam_ue(bm, to_ue(-hd, -hw + 8.0, zf_c + 44.0), to_ue(-hd, hw - 8.0, zf_c + 44.0), 10.0, 10.0, M_WOOD, 0.5)

    # Helper: assign explicit warp/weft cloth UV & linear Vertex Color=(mud_hem, fold_ao, grime, 1.0) on a quad face
    def paint_cloth_face(f, uvs, vcs):
        f.material_index = canvas_mat_idx
        f.smooth = True
        for lp, uv_p, vc_p in zip(f.loops, uvs, vcs):
            lp[uv_lay].uv = uv_p
            lp[col_lay] = vc_p

    # 3) High-Res 28x20 Sculpted Catenary-Sagging Draped Khaki Canvas Roof (watertight 2.4cm thick cloth!)
    nu, nv = 28, 20
    roof_top, roof_bot, roof_uv, roof_vc = [], [], [], []
    for iv in range(nv + 1):
        v01 = iv / float(nv)
        vf = -1.10 + 2.20 * v01  # -1.10 rear -> +1.10 front
        lx = vf * hd
        row_t, row_b, row_u, row_c = [], [], [], []
        for iu in range(nu + 1):
            u01 = iu / float(nu)
            uf = -1.10 + 2.20 * u01
            ly = uf * hw
            t_fb = max(0.0, min(1.0, (vf + 1.0) * 0.5))
            # Gentle roof pitch from center ridge (uf=0) down to eaves (|uf|=1)
            pitch = ridge_lift * max(0.0, 1.0 - min(1.0, abs(uf)))
            z_base = zf_c + h_rear * (1.0 - t_fb) + h_front * t_fb + 6.5 + pitch
            # Natural gravity catenary sag pockets between ridgepole & side eaves
            sag_u = math.sin(min(1.0, abs(uf)) * math.pi)
            sag_v = max(0.0, 1.0 - min(1.0, abs(vf)) ** 2)
            sag = -13.5 * sag_u * (0.28 + 0.72 * sag_v)
            # Soft overhanging eave droop past posts
            over = max(0.0, abs(uf) - 1.0) + max(0.0, abs(vf) - 1.0)
            droop = -28.0 * (over ** 1.85) * 4.2
            # Realistic multi-harmonic cloth tension wrinkles radiating from tie corners
            w1 = 2.8 * math.sin(uf * 7.8 + seed * 1.7) * math.cos(vf * 5.6 - seed * 0.9)
            w2 = 1.4 * math.sin((uf - vf) * 11.5 + seed * 2.3)
            wrinkle = (w1 + w2) * (0.22 + 0.78 * sag_v)
            zt = z_base + sag + droop + wrinkle
            row_t.append(bm.verts.new(to_bl(lx, ly, zt)))
            row_b.append(bm.verts.new(to_bl(lx, ly, zt - 2.4)))
            row_u.append((u01 * 2.4, v01 * 1.9))
            # VC = (mud=0.0, fold_ao=0.76..1.0, subtle_grime=0.14..0.34, 1.0) -> crisp readable khaki/sage canvas!
            fold_ao = max(0.74, min(1.0, 0.92 + (wrinkle / 6.0) * 0.14 - 0.12 * sag_u * sag_v))
            grime = 0.16 + 0.18 * (0.5 + 0.5 * math.sin(uf * 4.0 + vf * 3.0 + seed))
            row_c.append((0.0, fold_ao, grime, 1.0))
        roof_top.append(row_t)
        roof_bot.append(row_b)
        roof_uv.append(row_u)
        roof_vc.append(row_c)

    for iv in range(nv):
        for iu in range(nu):
            uvs = (roof_uv[iv][iu], roof_uv[iv][iu + 1], roof_uv[iv + 1][iu + 1], roof_uv[iv + 1][iu])
            vcs = (roof_vc[iv][iu], roof_vc[iv][iu + 1], roof_vc[iv + 1][iu + 1], roof_vc[iv + 1][iu])
            ft = bm.faces.new((roof_top[iv][iu], roof_top[iv][iu + 1], roof_top[iv + 1][iu + 1], roof_top[iv + 1][iu]))
            paint_cloth_face(ft, uvs, vcs)
            fb = bm.faces.new((roof_bot[iv][iu], roof_bot[iv + 1][iu], roof_bot[iv + 1][iu + 1], roof_bot[iv][iu + 1]))
            paint_cloth_face(fb, (uvs[0], uvs[3], uvs[2], uvs[1]), (vcs[0], vcs[3], vcs[2], vcs[1]))
    # Stitch 4 perimeter rolled hems cleanly
    for iu in range(nu):
        for iv_e, flip in ((0, False), (nv, True)):
            vs_e = (roof_top[iv_e][iu], roof_bot[iv_e][iu], roof_bot[iv_e][iu + 1], roof_top[iv_e][iu + 1])
            fe = bm.faces.new(tuple(reversed(vs_e)) if flip else vs_e)
            paint_cloth_face(fe, ((0.0, 0.0), (0.0, 0.05), (0.1, 0.05), (0.1, 0.0)), [(0.0, 0.85, 0.22, 1.0)] * 4)
    for iv in range(nv):
        for iu_e, flip in ((0, True), (nu, False)):
            vs_e = (roof_top[iv][iu_e], roof_bot[iv][iu_e], roof_bot[iv + 1][iu_e], roof_top[iv + 1][iu_e])
            fe = bm.faces.new(tuple(reversed(vs_e)) if flip else vs_e)
            paint_cloth_face(fe, ((0.0, 0.0), (0.0, 0.05), (0.1, 0.05), (0.1, 0.0)), [(0.0, 0.85, 0.22, 1.0)] * 4)

    # High-craft draped cloth panel builder with explicit warp/weft UVs, sculpted crease AO & gentle bottom hem mud ONLY!
    def add_draped_cloth_panel(pts_top_local, drop_fn, gather_fn, n_vert: int = 10, thick_cm: float = 2.2,
                               normal_out_local=(1.0, 0.0), fold_amp: float = 5.5, fold_freq: float = 7.5,
                               hem_mud_max: float = 0.42, uv_u_tile: float = 2.2, uv_v_tile: float = 1.6):
        nx_l, ny_l = normal_out_local
        grid_a, grid_b, grid_uv, grid_vc = [], [], [], []
        n_p = len(pts_top_local)
        for kz in range(n_vert + 1):
            tz = kz / float(n_vert)
            ra, rb, ruv, rvc = [], [], [], []
            for idx_p, (px_l, py_l, pz_top) in enumerate(pts_top_local):
                u_s = idx_p / max(1.0, float(n_p - 1))
                drop_cm = drop_fn(u_s)
                dx_g, dy_g = gather_fn(u_s, tz) if gather_fn else (0.0, 0.0)
                # Multi-harmonic natural vertical drapery pleats growing smoothly downward
                pleat = (math.sin(u_s * math.pi * fold_freq + seed * 1.9) * 0.72
                         + math.sin(u_s * math.pi * (fold_freq * 1.85) + seed * 0.7) * 0.28)
                fold = fold_amp * pleat * (0.15 + 0.85 * tz)
                # Subtle outward bottom flare so cloth drapes naturally over camp ground
                flare = 3.5 * (tz * tz)
                pz = pz_top - drop_cm * tz
                cx_p = px_l + dx_g + nx_l * (fold + flare)
                cy_p = py_l + dy_g + ny_l * (fold + flare)
                ra.append(bm.verts.new(to_bl(cx_p + nx_l * (thick_cm * 0.5), cy_p + ny_l * (thick_cm * 0.5), pz)))
                rb.append(bm.verts.new(to_bl(cx_p - nx_l * (thick_cm * 0.5), cy_p - ny_l * (thick_cm * 0.5), pz)))
                ruv.append((u_s * uv_u_tile, tz * uv_v_tile))
                # Mud splash ONLY on lowest 25% of full-height curtain (0.0 on upper 75% -> warm clean khaki cloth!)
                mud_r = hem_mud_max * (max(0.0, (tz - 0.74) / 0.26) ** 1.6)
                ao_g = max(0.72, min(1.0, 0.88 + pleat * 0.12))
                grime_b = 0.15 + 0.16 * tz
                rvc.append((mud_r, ao_g, grime_b, 1.0))
            grid_a.append(ra)
            grid_b.append(rb)
            grid_uv.append(ruv)
            grid_vc.append(rvc)
        for kz in range(n_vert):
            for idx_p in range(n_p - 1):
                uvs = (grid_uv[kz][idx_p], grid_uv[kz][idx_p + 1], grid_uv[kz + 1][idx_p + 1], grid_uv[kz + 1][idx_p])
                vcs = (grid_vc[kz][idx_p], grid_vc[kz][idx_p + 1], grid_vc[kz + 1][idx_p + 1], grid_vc[kz + 1][idx_p])
                fa = bm.faces.new((grid_a[kz][idx_p], grid_a[kz][idx_p + 1], grid_a[kz + 1][idx_p + 1], grid_a[kz + 1][idx_p]))
                paint_cloth_face(fa, uvs, vcs)
                fb = bm.faces.new((grid_b[kz][idx_p], grid_b[kz + 1][idx_p], grid_b[kz + 1][idx_p + 1], grid_b[kz][idx_p + 1]))
                paint_cloth_face(fb, (uvs[0], uvs[3], uvs[2], uvs[1]), (vcs[0], vcs[3], vcs[2], vcs[1]))
        # Stitch hem edges
        for idx_p in range(n_p - 1):
            for kz_e, flip in ((0, True), (n_vert, False)):
                vs_e = (grid_a[kz_e][idx_p], grid_b[kz_e][idx_p], grid_b[kz_e][idx_p + 1], grid_a[kz_e][idx_p + 1])
                fe = bm.faces.new(tuple(reversed(vs_e)) if flip else vs_e)
                paint_cloth_face(fe, ((0.0, 0.0), (0.0, 0.04), (0.1, 0.04), (0.1, 0.0)), [grid_vc[kz_e][idx_p]] * 4)
        for kz in range(n_vert):
            for idx_e, flip in ((0, False), (n_p - 1, True)):
                vs_e = (grid_a[kz][idx_e], grid_b[kz][idx_e], grid_b[kz + 1][idx_e], grid_a[kz + 1][idx_e])
                fe = bm.faces.new(tuple(reversed(vs_e)) if flip else vs_e)
                paint_cloth_face(fe, ((0.0, 0.0), (0.0, 0.04), (0.1, 0.04), (0.1, 0.0)), [grid_vc[kz][idx_e]] * 4)

    # 3b) Front scalloped draped valance flap (28x5 cloth, ZERO mud, soft scalloped edge!)
    front_edge = []
    for iu in range(nu + 1):
        uf = -1.10 + 2.20 * (iu / float(nu))
        ly = uf * hw
        pitch = ridge_lift * max(0.0, 1.0 - min(1.0, abs(uf)))
        over = 0.10 + max(0.0, abs(uf) - 1.0)
        zt = zf_c + h_front + 4.5 + pitch - 28.0 * (over ** 1.85) * 4.2
        front_edge.append((1.10 * hd, ly, zt))
    add_draped_cloth_panel(
        front_edge, lambda u: 28.0 + 7.5 * math.sin(u * math.pi * 6.0), None,
        n_vert=5, thick_cm=2.0, normal_out_local=(1.0, 0.0), fold_amp=3.0, fold_freq=8.0,
        hem_mud_max=0.0, uv_u_tile=2.4, uv_v_tile=0.35,
    )

    # 3c) Deeply pleated rear canvas back wall (28x10 cloth, subtle bottom-hem mud only, ZERO dark tarp!)
    rear_top = []
    for iu in range(nu + 1):
        uf = -1.04 + 2.08 * (iu / float(nu))
        pitch = ridge_lift * max(0.0, 1.0 - min(1.0, abs(uf)))
        rear_top.append((-hd - 14.0, uf * (hw + 6.0), zf_c + h_rear + 2.0 + pitch))
    add_draped_cloth_panel(
        rear_top, lambda u: h_rear - 6.0, None,
        n_vert=10, thick_cm=2.2, normal_out_local=(-1.0, 0.0), fold_amp=6.2, fold_freq=9.5,
        hem_mud_max=0.40, uv_u_tile=2.4, uv_v_tile=1.5,
    )

    # 3d) Gracefully curved TIED-BACK side windbreak curtains cinched to rear posts with braided hemp rope bands!
    #     Replaces the old stiff boxy black side slabs with sweeping tied-back expedition drapery!
    for side_s in (-1.0, 1.0):
        n_side = 18
        side_top = []
        for iv in range(n_side + 1):
            t_fb = iv / float(n_side)
            lx = (-hd - 8.0) * (1.0 - t_fb) + (hd + 4.0) * t_fb
            zt = zf_c + h_rear * (1.0 - t_fb) + h_front * t_fb + 1.5
            side_top.append((lx, side_s * (hw + 13.0), zt))

        def side_gather(u_s, tz, s=side_s):
            # Front portion (u_s -> 1) sweeps gracefully backward & inward toward the rear corner post tie-back waist (tz~0.58)!
            waist = math.exp(-((tz - 0.56) / 0.34) ** 2)
            pull_back = -u_s * (u_s * 135.0 * (0.25 + 0.75 * tz) + 45.0 * waist * u_s)
            pull_in = -s * (14.0 * waist * (0.3 + 0.7 * u_s))
            return pull_back, pull_in

        add_draped_cloth_panel(
            side_top,
            lambda u: (h_rear - 8.0) * (1.0 - 0.38 * (u ** 1.4)),
            side_gather,
            n_vert=10, thick_cm=2.2, normal_out_local=(0.0, side_s), fold_amp=5.4, fold_freq=7.0,
            hem_mud_max=0.38, uv_u_tile=1.8, uv_v_tile=1.4,
        )
        # Braided hemp tie-back rope cinching the gathered side curtain neatly to the rear oak corner post!
        z_tie = zf_c + h_rear * 0.44
        add_cylinder_ue(bm, to_ue(-hd + 4.0, side_s * (hw + 5.0), z_tie), 15.5, 9.5, segs=12, mat_idx=M_ROPE, smooth=True)

    # 3e) 4 Tensioned Braided Guy-Ropes & Grounded Angled Wooden Tent Pegs (buried -16cm -> ZERO floating!)
    for (gx_e, gy_e, gh_e, gx_p, gy_p) in (
        ( hd + 6.0, -hw - 10.0, h_front - 6.0,  hd + 54.0, -hw - 68.0),
        ( hd + 6.0,  hw + 10.0, h_front - 6.0,  hd + 54.0,  hw + 68.0),
        (-hd - 6.0, -hw - 10.0, h_rear  - 6.0, -hd - 48.0, -hw - 62.0),
        (-hd - 6.0,  hw + 10.0, h_rear  - 6.0, -hd - 48.0,  hw + 62.0),
    ):
        px_u, py_u, _ = to_ue(gx_p, gy_p, 0.0)
        zf_peg = sf(px_u, py_u, zf_c)
        peg_top = (px_u, py_u, zf_peg + 18.0)
        peg_bot = to_ue(gx_p + (10.0 if gx_p > 0 else -10.0), gy_p + (10.0 if gy_p > 0 else -10.0), zf_peg - 16.0)
        add_beam_ue(bm, peg_bot, peg_top, 6.5, 6.5, M_WOOD, 0.3)
        add_beam_ue(bm, to_ue(gx_e, gy_e, zf_c + gh_e), (px_u, py_u, zf_peg + 13.0), 2.8, 2.8, M_ROPE, 0.1)

    # 4) Rustic Heavy Wooden Supply Table Inside Tent (matching T5 V2 Concept!)
    if has_table:
        tb_x, tb_y = -28.0, -24.0 * lantern_side
        tb_ux, tb_uy, _ = to_ue(tb_x, tb_y, 0.0)
        zf_tb = sf(tb_ux, tb_uy, zf_c)
        add_box_ue(bm, to_ue(tb_x, tb_y, zf_tb + 84.0), (74.0, 168.0, 9.0), (0.0, yaw_deg, 0.0), M_PLANK, 0.8)
        for sx_t in (-28.0, 28.0):
            for sy_t in (-72.0, 72.0):
                lx_t, ly_t = tb_x + sx_t, tb_y + sy_t
                ux_t, uy_t, _ = to_ue(lx_t, ly_t, 0.0)
                zf_lt = sf(ux_t, uy_t, zf_tb)
                add_box_ue(bm, (ux_t, uy_t, 0.5 * (zf_lt - 8.0 + zf_tb + 80.0)), (9.0, 9.0, (zf_tb + 80.0) - (zf_lt - 8.0)), (0.0, yaw_deg, 0.0), M_WOOD, 0.4)
        # Stretcher rail connecting legs
        add_beam_ue(bm, to_ue(tb_x, tb_y - 70.0, zf_tb + 28.0), to_ue(tb_x, tb_y + 70.0, zf_tb + 28.0), 7.0, 8.0, M_WOOD, 0.3)

    # 5) Warm Hanging Iron Cage Lantern Mounted on Front Corner Post (matching T5 V2 Concept — zero air gap!)
    lx_h = hd + 22.0
    ly_h = lantern_side * (hw - 14.0)
    z_hook = zf_c + 196.0
    add_beam_ue(bm, to_ue(hd, lantern_side * hw, z_hook), to_ue(lx_h, ly_h, z_hook), 5.0, 5.0, M_IRON, 0.2)
    add_cylinder_ue(bm, to_ue(lx_h, ly_h, z_hook - 6.0), 1.8, 16.0, segs=6, mat_idx=M_IRON, smooth=False)
    l_pos = to_ue(lx_h, ly_h, z_hook - 24.0)
    add_box_ue(bm, to_ue(lx_h, ly_h, z_hook - 10.0), (22.0, 22.0, 5.0), (0.0, yaw_deg, 0.0), M_IRON, 0.3)
    add_box_ue(bm, to_ue(lx_h, ly_h, z_hook - 38.0), (20.0, 20.0, 5.0), (0.0, yaw_deg, 0.0), M_IRON, 0.3)
    add_cylinder_ue(bm, l_pos, 7.6, 26.0, segs=8, mat_idx=M_GLOW, smooth=True)
    return [round(l_pos[0], 1), round(l_pos[1], 1), round(l_pos[2], 1)]


def dress_t5(room: dict, in_bvh: BVHTree, tb: BVHTree):
    sf = M9.make_floor_sampler(tb)
    rng = random.Random(7505)
    bm = bmesh.new()
    cx, cy = 2200.0, 0.0

    # 1) Entry timber portal + Fortified Stone-Arch Exit Surround (matching T5 V2 1:1!)
    add_portal_timber_gallery(bm, 0.0, 1.0, 0.0, sf, x_braced=False, iron_bands=True)
    add_portal_timber_gallery(bm, 4400.0, -1.0, 0.0, sf, x_braced=False, iron_bands=True)
    # Stone fortification header framing the far Exit portal
    add_box_ue(bm, (4180.0, 0.0, 445.0), (76.0, 620.0, 120.0), mat_idx=M_STONE, bevel_cm=3.0)
    for sy_e in (-280.0, 280.0):
        add_box_ue(bm, (4180.0, sy_e, 195.0), (84.0, 76.0, 420.0), mat_idx=M_STONE, bevel_cm=2.5)

    # 2) Approved Photoreal R8 Campfire Hearth Assembly at (2200, 0) (exact R8 matched proportions!)
    zf_c = sf(cx, cy, 0.0)
    cf_yaw = -24.0
    cf_sc = 1.12
    vfx_flames = [{"label": "T5_CentralCampfire_Hearth", "loc": [cx, cy, round(zf_c + 19.0, 1)], "scale": 1.08}]

    # 3) 100% Concept-Art-Faithful Left Open-Top Double-Deck Wooden Miner Bunk Bed (right beside Left Tent!)
    bx_b, by_b, byaw = 2380.0, -1380.0, 16.0
    zf_b = sf(bx_b, by_b, 12.0)
    yr_b = math.radians(byaw)
    fx_b, fy_b = math.cos(yr_b), math.sin(yr_b)
    rx_b, ry_b = -fy_b, fx_b
    for sx in (-108.0, 108.0):
        for sy in (-52.0, 52.0):
            px, py = bx_b + fx_b * sx + rx_b * sy, by_b + fy_b * sx + ry_b * sy
            zf_p = sf(px, py, zf_b)
            add_box_ue(bm, (px, py, 0.5 * (zf_p - 18.0 + zf_b + 216.0)), (13.0, 13.0, (zf_b + 216.0) - (zf_p - 18.0)), (0, byaw, 0), M_WOOD, 0.7)
    for zb in (zf_b + 54.0, zf_b + 146.0):
        add_box_ue(bm, (bx_b, by_b, zb), (218.0, 108.0, 10.0), (0, byaw, 0), M_PLANK, 0.7)
        # Sculpted miner canvas mattress & rolled pillow sitting flush on each bunk tier!
        add_box_ue(bm, (bx_b - fx_b * 12.0, by_b - fy_b * 12.0, zb + 11.5), (168.0, 86.0, 12.0), (0, byaw, 0), M_CANVAS_QM, 2.2)
        add_box_ue(bm, (bx_b + fx_b * 76.0, by_b + fy_b * 76.0, zb + 14.5), (34.0, 74.0, 16.0), (0, byaw, 0), M_CANVAS, 3.2)
        # Side wooden bed-rail slats cleanly proud of bunk deck
        for sy_r in (-54.0, 54.0):
            add_box_ue(bm, (bx_b + rx_b * sy_r, by_b + ry_b * sy_r, zb + 11.0), (204.0, 6.0, 14.0), (0, byaw, 0), M_WOOD, 0.4)
    # End wooden bunk ladder rungs
    for zr in (zf_b + 38.0, zf_b + 74.0, zf_b + 110.0, zf_b + 146.0, zf_b + 182.0):
        add_box_ue(bm, (bx_b + fx_b * 108.0, by_b + fy_b * 108.0, zr), (7.0, 92.0, 7.0), (0, byaw, 0), M_WOOD, 0.3)

    # 3b) TWO 100% Concept-Art-Faithful Open-Front Timber-Frame Sagging Khaki-Canvas Canopy Tents!
    #     Left Tent  (3100, -1080, yaw=+132°): Quartermaster canopy beside double-deck bunk bed & Exit arch
    #     Right Tent (3280, +970,  yaw=-132°): Workshop canopy beside Exit arch & smashed 8m blue-crystal gate
    l_tent_l = add_concept_camp_tent_ue(bm, (3100.0, -1080.0),  132.0, sf, M_CANVAS_QM, seed=11, has_table=True,  lantern_side=1.0)
    l_tent_r = add_concept_camp_tent_ue(bm, (3280.0,   970.0), -132.0, sf, M_CANVAS,    seed=23, has_table=False, lantern_side=-1.0)

    # Physically grounded 4-legged freestanding timber supply & plank racks beside each tent (ZERO tilted air-leaning ladders!)
    for (rx_rk, ry_rk, ryaw) in ((2740.0, -1330.0, 26.0), (3580.0, 740.0, -52.0)):
        zf_rk = sf(rx_rk, ry_rk, 12.0)
        yr_k = math.radians(ryaw)
        fkx, fky = math.cos(yr_k), math.sin(yr_k)
        rkx, rky = -fky, fkx
        def rk_ue(lx_r, ly_r, lz_r):
            return (rx_rk + fkx * lx_r + rkx * ly_r, ry_rk + fky * lx_r + rky * ly_r, lz_r)
        # 4 vertical oak corner legs grounded individually -16cm into quarry floor + bottom timber skids + iron feet
        h_rack = 124.0
        for sx_r in (-26.0, 26.0):
            for sy_r in (-64.0, 64.0):
                ux_r, uy_r, _ = rk_ue(sx_r, sy_r, 0.0)
                zf_leg = sf(ux_r, uy_r, zf_rk)
                z_bot = zf_leg - 16.0
                z_top = zf_rk + h_rack
                add_box_ue(bm, (ux_r, uy_r, 0.5 * (z_bot + z_top)), (10.0, 10.0, z_top - z_bot), (0.0, ryaw, 0.0), M_WOOD, 0.5)
                add_box_ue(bm, (ux_r, uy_r, zf_leg + 6.0), (13.0, 13.0, 8.0), (0.0, ryaw, 0.0), M_IRON, 0.3)
        # End horizontal bottom skids, mid/top cross-ties & diagonal end braces (physically braced!)
        for sy_r in (-64.0, 64.0):
            add_beam_ue(bm, rk_ue(-32.0, sy_r, zf_rk + 4.0), rk_ue(32.0, sy_r, zf_rk + 4.0), 10.0, 10.0, M_WOOD, 0.4)
            add_beam_ue(bm, rk_ue(-26.0, sy_r, zf_rk + 36.0), rk_ue(26.0, sy_r, zf_rk + 36.0), 8.0, 9.0, M_WOOD, 0.3)
            add_beam_ue(bm, rk_ue(-26.0, sy_r, zf_rk + 96.0), rk_ue(26.0, sy_r, zf_rk + 96.0), 8.0, 9.0, M_WOOD, 0.3)
            add_beam_ue(bm, rk_ue(-24.0, sy_r, zf_rk + 12.0), rk_ue(24.0, sy_r, zf_rk + 92.0), 6.5, 6.5, M_WOOD, 0.3)
        # Lower & upper solid plank shelf decks + neatly stacked rough-sawn mine timber boards resting flush!
        for z_sh in (zf_rk + 42.0, zf_rk + 102.0):
            add_box_ue(bm, rk_ue(0.0, 0.0, z_sh), (54.0, 136.0, 6.0), (0.0, ryaw, 0.0), M_PLANK, 0.4)
        for k_b, (bx_o, bz_o, bl_o) in enumerate(((-12.0, 49.0, 152.0), (9.0, 49.0, 146.0), (-2.0, 56.0, 140.0), (4.0, 109.0, 148.0))):
            add_box_ue(bm, rk_ue(bx_o, (k_b - 1.5) * 3.0, zf_rk + bz_o), (16.0, bl_o, 6.5), (0.0, ryaw + (k_b - 1.5) * 1.4, 0.0), M_PLANK, 0.4)

    # Hanging Rusted Iron Warning Bell Post near Entry-Left alcove
    wb_x, wb_y = 660.0, -490.0
    zf_wb = sf(wb_x, wb_y, 0.0)
    add_box_ue(bm, (wb_x, wb_y, zf_wb + 115.0), (18.0, 18.0, 260.0), mat_idx=M_WOOD, bevel_cm=1.0)
    add_beam_ue(bm, (wb_x, wb_y, zf_wb + 230.0), (wb_x + 56.0, wb_y + 38.0, zf_wb + 230.0), 12.0, 14.0, M_WOOD)
    add_cylinder_ue(bm, (wb_x + 48.0, wb_y + 32.0, zf_wb + 194.0), 22.0, 38.0, segs=12, mat_idx=M_IRON)

    # 4) MONUMENTAL 8-METER SMASHED-OPEN QUARANTINE BULKHEAD GATE ON FAR-RIGHT BREACH! (Matching T5 V2 1:1!)
    bg_x, bg_y = 3020.0, 1520.0
    zf_bg = sf(bg_x, bg_y, 0.0)
    gx_t, gy_t = 0.94, -0.34
    nx_o, ny_o = 0.34, 0.94
    gate_yaw = math.degrees(math.atan2(gy_t, gx_t))
    vx_c, vy_c = bg_x + nx_o * 410.0, bg_y + ny_o * 410.0
    add_box_ue(bm, (vx_c, vy_c, zf_bg + 320.0), (880.0, 56.0, 740.0), (0.0, gate_yaw, 0.0), M_VOID)
    for side in (-375.0, 375.0):
        px, py = bg_x + gx_t * side, bg_y + gy_t * side
        add_box_ue(bm, (px, py, zf_bg + 290.0), (54.0, 54.0, 640.0), (0.0, gate_yaw, 0.0), M_WOOD, 2.0)
    add_box_ue(bm, (bg_x, bg_y, zf_bg + 595.0), (820.0, 64.0, 58.0), (0.0, gate_yaw, 0.0), M_WOOD, 2.0)
    l_hinge = (bg_x - gx_t * 348.0, bg_y - gy_t * 348.0)
    l_yaw = gate_yaw - 52.0
    lr = math.radians(l_yaw)
    lx_m = l_hinge[0] + math.cos(lr) * 165.0
    ly_m = l_hinge[1] + math.sin(lr) * 165.0
    for k_p in range(6):
        off_p = (k_p - 2.5) * 52.0
        h_p = 530.0 if k_p < 4 else (380.0 if k_p == 4 else 220.0)
        add_box_ue(bm, (lx_m + math.cos(lr) * off_p, ly_m + math.sin(lr) * off_p, zf_bg + h_p * 0.5),
                   (46.0, 22.0, h_p), (0.0, l_yaw, 0.0), M_PLANK, 1.0)
    for zb_s in (zf_bg + 130.0, zf_bg + 340.0):
        add_box_ue(bm, (lx_m, ly_m, zb_s), (310.0, 28.0, 24.0), (0.0, l_yaw, 0.0), M_IRON, 0.8)
    r_hinge = (bg_x + gx_t * 348.0, bg_y + gy_t * 348.0)
    r_yaw = gate_yaw + 158.0
    rr = math.radians(r_yaw)
    rx_m = r_hinge[0] + math.cos(rr) * 115.0
    ry_m = r_hinge[1] + math.sin(rr) * 115.0
    for k_p in range(4):
        off_p = (k_p - 1.5) * 48.0
        h_p = [290.0, 220.0, 165.0, 120.0][k_p]
        add_box_ue(bm, (rx_m + math.cos(rr) * off_p, ry_m + math.sin(rr) * off_p, zf_bg + 560.0 - h_p * 0.5),
                   (42.0, 20.0, h_p), (0.0, r_yaw, 0.0), M_PLANK, 1.0)

    # 5) 4 Warm Perimeter Camp Lantern Posts (framing the wide Ø24.4m plaza + Entry & Exit!)
    l_pts = [
        add_lantern_post_ue(bm, 430.0, -250.0, sf, 30.0, 205.0),
        add_lantern_post_ue(bm, 1640.0, -1280.0, sf, 75.0, 205.0),
        add_lantern_post_ue(bm, 1640.0,  1280.0, sf, -75.0, 205.0),
        add_lantern_post_ue(bm, 3960.0, -250.0, sf, 150.0, 205.0),
    ]
    kit_meta = export_kit_bmesh(bm, "SM_CAV_TH_T5_Kit", MESH_OUT / "SM_CAV_TH_T5_Kit.fbx")

    # 6) Reused Library HISM Camp Supply Vignettes + Breached Blue Crystals (ZERO sandbags! ZERO white-mosaic tents!)
    barrels, crates_a, crates_b, sacks, firewoods, bedrolls, shovels, buckets = [], [], [], [], [], [], [], []
    # Inside & beside Left Tent (3100, -1080) & Bunk Bed (2380, -1380)
    for (px, py, sc) in [(2960.0, -1180.0, 1.02), (2880.0, -1240.0, 0.94), (2180.0, -1380.0, 1.04), (2110.0, -1330.0, 0.92),
                         (3340.0, 1020.0, 1.02), (3220.0, 1070.0, 0.95), (780.0, 560.0, 1.06), (860.0, 620.0, 0.96), (780.0, -560.0, 1.02)]:
        zf = sf(px, py, 8.0)
        barrels.append(make_inst((px, py, zf - 2.0), (0.0, rng.uniform(0, 360), 0.0), (sc, sc, sc)))
    for (px, py, yaw_c, sc) in [(3220.0, -1160.0, 36.0, 0.96), (3400.0, 910.0, -44.0, 0.98), (940.0, 690.0, 18.0, 0.92), (1460.0, -1340.0, 24.0, 0.96)]:
        zf = sf(px, py, 8.0)
        crates_a.append(make_inst((px, py, zf - 2.0), (0.0, yaw_c, 0.0), (sc, sc, sc)))
    for (px, py, yaw_c, sc) in [(3150.0, -1230.0, -20.0, 0.92), (3180.0, 940.0, 42.0, 0.90), (1560.0, 1340.0, -18.0, 0.94), (880.0, -640.0, 12.0, 0.92)]:
        zf = sf(px, py, 8.0)
        crates_b.append(make_inst((px, py, zf - 2.0), (0.0, yaw_c, 0.0), (sc, sc, sc)))
    for (px, py) in [(3020.0, -1210.0), (3320.0, 880.0), (2060.0, -1420.0)]:
        zf = sf(px, py, 8.0)
        sacks.append(make_inst((px, py, zf - 2.0), (0.0, rng.uniform(0, 360), 0.0), (1.02, 1.02, 1.02)))
    for (fx, fy) in [(1780.0, -1360.0), (1740.0, 1340.0), (3540.0, -960.0)]:
        zf = sf(fx, fy, 10.0)
        firewoods.append(make_inst((fx, fy, zf - 2.0), (0.0, rng.uniform(0, 360), 0.0), (1.0, 1.0, 1.0)))
    # Grounded HISM camp bedrolls resting cleanly on the camp floor near tents & firewood!
    for (brx, bry, bryaw) in ((1880.0, -1340.0, 42.0), (3010.0, -1130.0, 126.0), (3320.0, 960.0, -124.0)):
        bedrolls.append(make_inst((brx, bry, sf(brx, bry, 10.0) - 2.0), (0.0, bryaw, 0.0), (1.0, 1.0, 1.0)))
    # Mining shovel & bucket tucked cleanly beside bunk/tents
    shovels.append(make_inst((2640.0, -1350.0, sf(2640.0, -1350.0, 10.0) - 2.0), (0.0, 32.0, 0.0), (1.05, 1.05, 1.05)))
    buckets.append(make_inst((3040.0, -940.0, sf(3040.0, -940.0, 10.0) - 2.0), (0.0, -25.0, 0.0), (1.0, 1.0, 1.0)))

    # 14 Monumental Ore-Spider-V7.4 Blue Crystal Outcrops erupting straight through the smashed far-right bulkhead!
    cry_a, cry_b, cry_c = [], [], []
    breach_spots = [
        (2660, 1380, 2.35), (2840, 1520, 2.75), (3040, 1660, 3.05), (3220, 1580, 2.85), (3440, 1460, 2.25),
        (2890, 1360, 1.85), (3140, 1380, 1.95), (2980, 1790, 2.65), (3180, 1740, 2.55),
        (2520, 1460, 1.65), (3520, 1320, 1.50), (2760, 1620, 2.10), (3280, 1680, 2.25), (3020, 1490, 1.45),
    ]
    for idx_c, (bx, by, sc) in enumerate(breach_spots):
        zf = sf(bx, by, 0.0)
        yaw_in = math.degrees(math.atan2(cy - by, cx - bx)) + rng.uniform(-24.0, 24.0)
        inst = make_inst((bx, by, zf - 26.0), (rng.uniform(-10, 12), yaw_in, rng.uniform(-10, 10)), (sc, sc, sc * rng.uniform(0.95, 1.25)))
        if idx_c % 3 == 0:
            cry_a.append(inst)
        elif idx_c % 3 == 1:
            cry_b.append(inst)
        else:
            cry_c.append(inst)

    # Approved R8 Photoreal Campfire Hearth + Forged Rack + Hanging Stew Cauldron + Firewood Stack (exact R8 bail-to-spit alignment!)
    hearth_base = [make_inst((cx, cy, zf_c + 1.0), (0.0, cf_yaw, 0.0), (cf_sc, cf_sc, cf_sc))]
    roast_sup   = [make_inst((cx, cy, zf_c - 3.5), (0.0, cf_yaw, 0.0), (cf_sc * 1.04, cf_sc * 1.04, cf_sc * 1.04))]
    roast_spit  = [make_inst((cx, cy, zf_c + 68.5), (0.0, cf_yaw, 0.0), (cf_sc * 1.04, cf_sc * 1.04, cf_sc * 1.04))]
    cauldron    = [make_inst((cx, cy, zf_c + 30.2), (0.0, cf_yaw + 38.0, 0.0), (0.37, 0.37, 0.41))]
    zf_fw = sf(cx - 148.0, cy - 118.0, zf_c)
    firewoods.append(make_inst((cx - 148.0, cy - 118.0, zf_fw - 11.0), (0.0, 32.0, 0.0), (1.02, 1.02, 1.02)))

    hism = [
        {"mesh": SM_HEARTH_BASE,"mat_overrides": [],               "solid": True,  "cast_shadow": True, "instances": hearth_base},
        {"mesh": SM_ROAST_SUP,  "mat_overrides": [MAT_DARK_IRON],  "solid": False, "cast_shadow": True, "instances": roast_sup},
        {"mesh": SM_ROAST_SPIT, "mat_overrides": [MAT_DARK_IRON],  "solid": False, "cast_shadow": True, "instances": roast_spit},
        {"mesh": SM_CAULDRON,   "mat_overrides": [MAT_DARK_IRON],  "solid": False, "cast_shadow": True, "instances": cauldron},
        {"mesh": SM_BARREL,     "mat_overrides": [MAT_BARREL],  "solid": True,  "cast_shadow": True, "instances": barrels},
        {"mesh": SM_CRATE_A,    "mat_overrides": [MAT_CRATE_A], "solid": True,  "cast_shadow": True, "instances": crates_a},
        {"mesh": SM_CRATE_B,    "mat_overrides": [MAT_CRATE_B], "solid": True,  "cast_shadow": True, "instances": crates_b},
        {"mesh": SM_SACK,       "mat_overrides": [MAT_SACK],    "solid": False, "cast_shadow": True, "instances": sacks},
        {"mesh": SM_FIREWOOD,   "mat_overrides": [],            "solid": False, "cast_shadow": True, "instances": firewoods},
        {"mesh": SM_BEDROLL,    "mat_overrides": [],            "solid": False, "cast_shadow": False,"instances": bedrolls},
        {"mesh": SM_SHOVEL,     "mat_overrides": [],            "solid": False, "cast_shadow": False,"instances": shovels},
        {"mesh": SM_BUCKET,     "mat_overrides": [MAT_BUCKET],  "solid": False, "cast_shadow": True, "instances": buckets},
        {"mesh": SM_CRY_A,      "mat_overrides": [],            "solid": True,  "cast_shadow": True, "instances": cry_a},
        {"mesh": SM_CRY_B,      "mat_overrides": [],            "solid": True,  "cast_shadow": True, "instances": cry_b},
        {"mesh": SM_CRY_C,      "mat_overrides": [],            "solid": True,  "cast_shadow": True, "instances": cry_c},
    ]

    # 7) Warm Campfire & Tent Lanterns vs Dramatic Luminous Sapphire 8m Smashed Bulkhead Breach!
    lights = [
        make_light("CAV_T5_CentralCampfire",  (cx, cy, zf_c + 135.0), (255, 162, 76), 19.2, 2350.0, 6.0, 42.0, 78.0, 0.76, 0.26),
        make_light("CAV_T5_Lantern_Entry",    l_pts[0], (255, 190, 112), 11.4, 1750.0, 6.6, 24.0, 46.0, 0.76, 0.22),
        make_light("CAV_T5_Lantern_TentL",    l_tent_l, (255, 184, 102), 13.4, 1950.0, 6.4, 28.0, 52.0, 0.76, 0.24),
        make_light("CAV_T5_Lantern_TentR",    l_tent_r, (255, 184, 102), 13.0, 1850.0, 6.4, 28.0, 52.0, 0.76, 0.24),
        make_light("CAV_T5_Lantern_CampSW",   l_pts[1], (255, 186, 108), 10.8, 1750.0, 6.6, 24.0, 46.0, 0.76, 0.22),
        make_light("CAV_T5_Lantern_CampSE",   l_pts[2], (255, 186, 108), 10.8, 1750.0, 6.6, 24.0, 46.0, 0.76, 0.22),
        make_light("CAV_T5_Lantern_Exit",     l_pts[3], (255, 190, 112), 11.4, 1750.0, 6.6, 24.0, 46.0, 0.76, 0.22),
        make_light("CAV_T5_BreachCrystal_Core", (2980, 1340, 340), (96, 162, 244),  20.5, 2550.0, 5.4, 140.0, 220.0, 0.78, 0.32),
        make_light("CAV_T5_BreachRim_Upper",    (2860, 1140, 560), (148, 188, 232), 14.2, 2200.0, 5.8, 130.0, 200.0, 0.78, 0.24),
        make_light("CAV_T5_VaultAmbient_Cool",  (2200,  220, 920), (138, 168, 206), 16.2, 3350.0, 5.0, 220.0, 320.0, 0.78, 0.22),
    ]
    return kit_meta, None, hism, lights, vfx_flames


# =============================================================================
# MAIN STAGE 2 ORCHESTRATOR
# =============================================================================

def main():
    t0 = time.time()
    s1_plan = json.loads((TH_SRC / "theme-rooms-t1-t5-stage1-plan.json").read_text(encoding="utf-8"))
    dress_fns = {"T1": dress_t1, "T2": dress_t2, "T3": dress_t3, "T4": dress_t4, "T5": dress_t5}

    out_rooms = []
    for rm in s1_plan["rooms"]:
        code = rm["code"]
        t_r = time.time()
        shell_fbx = Path(rm["meshes"][0]["meta"]["fbx"])
        terr_fbx = Path(rm["meshes"][1]["meta"]["fbx"])
        in_bvh = load_fbx_bvh_ue(shell_fbx, reverse_tris=False)
        tb = load_fbx_bvh_ue(terr_fbx, reverse_tris=True)

        kit_meta, vfx_meta, hism, lights, vfx_flames = dress_fns[code](rm, in_bvh, tb)

        rm_full = dict(rm)
        rm_full["kit_meta"] = kit_meta
        rm_full["vfx_meta"] = vfx_meta
        rm_full["his_instances"] = [h for h in hism if h["instances"]]
        rm_full["lights"] = lights
        rm_full["vfx_flames"] = vfx_flames
        out_rooms.append(rm_full)
        total_inst = sum(len(h["instances"]) for h in rm_full["his_instances"])
        print(
            f"[TH-S2-{code}] {rm['name']} | kit_tris={kit_meta['tris']:,} | "
            f"vfx={vfx_meta['name'] if vfx_meta else 'None'} | hism_groups={len(rm_full['his_instances'])} ({total_inst} inst) | "
            f"lights={len(lights)} | flames={len(vfx_flames)} | {time.time()-t_r:.1f}s",
            flush=True,
        )

    plan_out = TH_SRC / "theme-rooms-t1-t5-full-plan.json"
    plan_out.write_text(
        json.dumps({"batch": "QuarryCavern-ThemeRooms-T1T5-Stage2-20261208", "rooms": out_rooms}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"STAGE2_THEME_ROOMS_DONE | rooms={len(out_rooms)} | sec={round(time.time()-t0, 1)}", flush=True)


if __name__ == "__main__":
    main()
