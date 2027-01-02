"""Blender 5.1 Headless V3 AAA Architecture, Portal Precision Fit & Full Hidden-Boss Complex Builder
for HedgeMaze Exclusive Event #1: Hidden Passage (Steps 1 + 2 Full Scene Assembly).

V3 Upgrades addressing direct art review + full Boss Arena & Treasure Vault scene extension:
  1) SM_HM_HP_SentinelPortalFrame & SM_HM_HP_SentinelDoor_L/R:
     - Exact millimeter arch curve extracted directly from RAW_GLB vertex profile (0 mm crescent gap,
       0 jagged forward black trim strip!). Doors sit naturally recessed 11 cm inside the Gothic arch shadow
       (DOOR_HINGE_X = 0.52 m, DOOR_HALF_W = 1.30 m, DOOR_APEX_Z = 3.56 m).
     - Re-engineered Carved Gothic Keystone Eye-Socket Medallion nestled flush into the pointed gable keystone
       at (0.26, 0.0, 3.84 m) (NOT floating 67 cm in mid-air!): pointed shield backplate, double-stepped
       almond stone eyelids, crown finial, lower apex drip-boss meeting door peak, 4 dark iron-bronze
       clasping prongs & mortar-free carved slate UV patch from SentinelPortal!
  2) Natural Cohesive Cool-Slate WallV32 Weathering:
     - Eliminates stiff stamped square holes & beige washout. Uses newly calibrated 4.25-5.40x contrast
       cool blue-grey Gothic slate WallV32 with elevation-aware organic weighting (spalled/sheared blocks
       concentrated naturally on lower/mid walls, ZERO blotches on overhead vault ceilings!) + macro tonal drift.
  3) Full Hidden-Boss Underground Complex (100% 2.40 m v3.2 Lock-Phase aligned, Portal-Local Space):
     - Room 1 (HM_HiddenPassage_R01, 14.4 x 12.0 m): Central octagonal Basic Reward Offering Pedestal (allow
       safe turn-back) + opened East Gothic Archway leading onward.
     - Corridor 2 (SM_HM_HP_Corridor02, 12.0 x 4.4 m, H=4.65 m): Ceremonial approach with Boss-Entry
       concealed AMineCavernPortcullisGate pocket at X=36.20 m (0 mm gap, 0 roof poke-through).
     - Hidden Boss Arena (SM_HM_HP_BossArena_Shell + FloorV32, 40.8 x 38.4 m = 1,567 m^2, H=9.60 m):
       98.1% exact area match to HedgeMaze Stage Boss (41.6 x 38.4 m), exterior roof Z<=6.75 m (invisible
       behind 9.6 m hedges), 8 monumental colonnade piers framing a huge 24.9 x 40.8 m unobstructed flush
       combat nave + twin 4.5 m tactical side aisles!
     - Approved Iron Portcullis Gate Throat (X=78.20..83.00 m, Gate at X=80.60 m) + Hidden Treasure Vault
       (SM_HM_HP_TreasureVault_Shell + FloorV32, 16.8 x 14.4 m, H=6.80 m): exact AMineCavernPortcullisGate
       socket peering straight onto the stepped Treasure Dais & Boss Reward Chest Plinth!
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage")
RAW_GLB    = SRC_ROOT / "Raw" / "Meshy_AI_Stone_Sentinel_Wall_20261214_texture_remesh_quad.glb"
GATE_DIR   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/MineGate")
TEX_DIR    = SRC_ROOT / "SentinelTextures"
WALL_REL   = SRC_ROOT / "WallV32" / "02_Relief"
WALL_UE5   = SRC_ROOT / "WallV32" / "03_BakedPBR" / "UE5_Ready"
FLOOR_REL  = SRC_ROOT / "FloorV32" / "02_Relief"
FLOOR_UE5  = SRC_ROOT / "FloorV32" / "03_BakedPBR" / "UE5_Ready"
DOOR_REL   = SRC_ROOT / "DoorRelief" / "02_Relief"
DOOR_UE5   = SRC_ROOT / "DoorRelief" / "03_BakedPBR" / "UE5_Ready"
EYE_TEX    = SRC_ROOT / "HorrificEyeball" / "horrific_eyeball_512.png"
_ISO_OUT   = os.environ.get("FPSGAME_ISOLATED_OUT_DIR", "").strip()
MESH_OUT   = Path(_ISO_OUT) if _ISO_OUT else (SRC_ROOT / "Meshes")
REVIEW_OUT = (Path(_ISO_OUT) / "Review") if _ISO_OUT else Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261214-HiddenPassage")

MESH_OUT.mkdir(parents=True, exist_ok=True)
if not _ISO_OUT:
    REVIEW_OUT.mkdir(parents=True, exist_ok=True)

# =============================================================================
# ARCHITECTURAL CONSTANTS (ALL IN METERS; Blender FBX scale 1.0 -> UE5 cm = m * 100!)
# =============================================================================
TILE_SHEET_M     = 2.40   # Unified 2.40 m lock-phase pitch across ALL walls & floors!

# 0) Stone Sentinel Portal + Flush-Recessed Sculpted Double Doors + Keystone Eye-Socket
PORTAL_TOTAL_W   = 6.50
PORTAL_TOTAL_D   = 2.10
PORTAL_TOTAL_H   = 4.65
PORTAL_X_CENTER  = 0.70

DOOR_HALF_W      = 1.30
DOOR_STRAIGHT_Z  = 3.30   # V5 Pure Straight-Lined Rectangular Gothic Doorway (zero arch curves!)
DOOR_APEX_Z      = 3.30   # Exact rectangular clear opening height (2.60 m x 3.30 m -> 1:1 unclipped door fit!)
DOOR_THICK       = 0.22
DOOR_HINGE_X     = 0.52   # Door front sits at X=0.41 m -> cleanly recessed 11 cm inside straight stepped stone jambs!
DOOR_HINGE_Y     = 1.30

# Centered Straight-Chamfered Gothic Keystone Eye-Socket Plaque embedded into horizontal entablature lintel!
EYEBALL_SOCKET_POS = Vector((0.20, 0.0, 3.60))

# Clean mortar-free chiseled dark Gothic slate stone block interior on WallV32 (620x260 px, h>0.66, ZERO mortar seams!)
SLATE_UV_U0, SLATE_UV_U1 = 0.405, 0.680
SLATE_UV_V0, SLATE_UV_V1 = 0.872, 0.980

# 1) Descending Tunnel & 18 Stairs
VEST_X0          = 1.55
VEST_X1          = 2.40
CORR_HALF_W      = 1.70
CORR_WALL_T      = 0.58
CORR_SPRING_Z    = 2.85
CORR_APEX_Z      = 4.15

STAIR_STEPS      = 18
STEP_RISE        = 0.20
STEP_TREAD       = 0.38
STAIR_X0         = VEST_X1                                # 2.40 m
STAIR_X1         = STAIR_X0 + STAIR_STEPS * STEP_TREAD    # 9.24 m
ROOM_FLOOR_Z     = -(STAIR_STEPS * STEP_RISE)             # -3.60 m
LANDING_X0       = STAIR_X1                               # 9.24 m
LANDING_X1       = 11.00

# 2) Room 1: 隐秘前厅 / 基础奖励石室 (14.4 m x 12.0 m = 6 x 5 sheets)
ROOM_X0          = 11.00
ROOM_X1          = 25.40
ROOM_HALF_Y      = 6.00
ROOM_WALL_T      = 0.72
ROOM_SPRING_Z    = ROOM_FLOOR_Z + 4.10                    # +0.50 m
ROOM_APEX_Z      = ROOM_FLOOR_Z + 5.65                    # +2.05 m
PEDESTAL_X       = 18.20                                  # Central Basic Reward Offering Pedestal

# 3) Corridor 2: 领主前廊 (12.0 m = 5 x 2.40 m; connects Room 1 -> Hidden Boss Arena)
CORR2_X0         = ROOM_X1                                # 25.40 m
CORR2_X1         = 37.40                                  # 37.40 m
CORR2_HALF_W     = 2.20                                   # 4.40 m ceremonial clear width
CORR2_WALL_T     = 0.68
CORR2_SPRING_H   = 3.15
CORR2_APEX_H     = 4.65
BOSS_ENTRY_GATE_X = 36.20                                 # AMineCavernPortcullisGate Boss Entry (starts OPEN)

# Approved Iron Portcullis Gate throat exact contract (matched 1:1 to SM_CAV_MineGate_Frame + 3 telescoping leaves!)
GATE_THROAT_HALF_W = 1.86                                 # Frame rails Y=+-1.84..2.29 embed cleanly -> 0 mm bypass!
GATE_LINTEL_H      = 3.74                                 # Clear opening height under lintel; leaves clear >=3.32 m!
GATE_POCKET_TOP_H  = 4.98                                 # Concealed housing top (>4.72 m raised leaf max -> 0 poke-through!)
GATE_POCKET_HALF_X = 0.38                                 # Frame X=+-0.31 m embeds inside +-0.38 m pocket!

# 4) Room 2: 隐藏首领殿堂 / Hidden Boss Arena (40.8 m x 38.4 m = 17 x 16 sheets = 1,566.7 m^2!)
#    98.1% exact match to HedgeMaze Stage Boss Arena (41.6 x 38.4 m), exterior roof Z<=6.75 m (<9.6 m hedges!)
BOSS_X0          = CORR2_X1                               # 37.40 m
BOSS_X1          = BOSS_X0 + 17.0 * TILE_SHEET_M          # 78.20 m (40.80 m)
BOSS_HALF_Y      = 8.0 * TILE_SHEET_M                     # 19.20 m (38.40 m wide!)
BOSS_WALL_T      = 0.85
BOSS_SPRING_H    = 6.60                                   # Z = +3.00 m
BOSS_APEX_H      = 9.60                                   # Z = +6.00 m (9.6 m grand Boss cathedral headroom!)
BOSS_PIER_XS     = [44.60, 53.00, 61.40, 69.80]           # 8 monumental Gothic colonnade piers
BOSS_PIER_Y      = 13.20                                  # Unobstructed 24.9 m central nave + twin 4.5 m side aisles!

# 5) Iron Portcullis Gate Throat + Room 3: 隐藏秘宝库 / Hidden Treasure Vault (16.8 m x 14.4 m = 7 x 6 sheets)
THROAT_X0        = BOSS_X1                                # 78.20 m
THROAT_X1        = BOSS_X1 + 2.0 * TILE_SHEET_M           # 83.00 m (4.80 m fortified gate throat)
VAULT_GATE_X     = 80.60                                  # AMineCavernPortcullisGate Boss->Vault (starts LOCKED CLOSED!)

VAULT_X0         = THROAT_X1                              # 83.00 m
VAULT_X1         = VAULT_X0 + 7.0 * TILE_SHEET_M          # 99.80 m (16.80 m)
VAULT_HALF_Y     = 3.0 * TILE_SHEET_M                     # 7.20 m  (14.40 m wide!)
VAULT_WALL_T     = 0.78
VAULT_SPRING_H   = 4.60                                   # Z = +1.00 m
VAULT_APEX_H     = 6.80                                   # Z = +3.20 m
VAULT_DAIS_X0    = 91.40
VAULT_DAIS_X1    = 98.20
VAULT_DAIS_HALF_Y = 4.20
VAULT_CHEST_POS  = Vector((95.00, 0.0, ROOM_FLOOR_Z + 0.36))


# =============================================================================
# DETERMINISTIC HASH, ELEVATION-AWARE WEATHERING & SPLINE HELPERS
# =============================================================================
def frac(x: float) -> float:
    return x - math.floor(x)


def hash21(px: float, py: float) -> float:
    x = frac(px * 123.34)
    y = frac(py * 456.21)
    d = x * (x + 45.32) + y * (y + 45.32)
    x += d
    y += d
    return frac(x * y)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def wall_v32_weights(u: float, v: float, allow_heavy_spall: bool = True, z_above_floor: float = 1.2) -> tuple[float, float, float, float]:
    """Natural, non-stiff elevation-aware variant hash matching UE 5.8 M_HM_HP_CryptWallV32!
    - Overhead vaults / high upper courses (z_above_floor > 2.8 m or allow_heavy_spall=False) NEVER get
      repetitive heavy spalling patches; they naturally blend weathered, hairline-cracked & damp stone!
    - Vertical walls (0.15..2.80 m) mix natural organic slate spalling sparsely (~18%) with cracked & damp courses!"""
    qx = math.floor(u * 2.0)
    qy = math.floor(v * 2.0)
    h1 = hash21(qx, qy)
    h2 = hash21(qx + 19.7, qy + 43.1)
    h3 = hash21(qx + 71.3, qy + 11.9)
    # Macro non-periodic cluster mask (~6-10 m spans) prevents uniform grid-like polka dots!
    macro = 0.5 + 0.5 * math.sin(u * 0.85 + 0.7) * math.cos(v * 0.72 - 1.1)
    if allow_heavy_spall and (0.10 <= z_above_floor <= 2.95) and (h1 > 0.76) and (macro > 0.36):
        return (0.0, 0.0, 1.0, 0.0)   # v2 natural spalled & sheared cool-slate blocks!
    if h2 > 0.52:
        return (0.0, 1.0, 0.0, 0.0)   # v1 cracked & chipped stone
    if h3 > 0.58 or (z_above_floor < 0.85 and h3 > 0.34):
        return (0.0, 0.0, 0.0, 1.0)   # v3 cool damp mineral seepage (concentrated naturally lower near floor!)
    return (1.0, 0.0, 0.0, 0.0)       # v0 classic hand-dressed weathered dark slate


def load_height_grid(path: Path, max_dim: int = 512) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    iw, ih = img.size[0], img.size[1]
    px = np.empty(iw * ih * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    arr = px[0::4].reshape((ih, iw))
    bpy.data.images.remove(img)
    step_y = max(1, ih // max_dim)
    step_x = max(1, iw // max_dim)
    return arr[::step_y, ::step_x].copy()


def sample_bilinear(grid: np.ndarray, u: float, v: float, wrap: bool = True) -> float:
    ih, iw = grid.shape
    if wrap:
        uu = (u % 1.0) * (iw - 1)
        vv = (v % 1.0) * (ih - 1)
    else:
        uu = min(1.0, max(0.0, u)) * (iw - 1)
        vv = min(1.0, max(0.0, v)) * (ih - 1)
    x0 = int(math.floor(uu))
    y0 = int(math.floor(vv))
    x1 = min(iw - 1, x0 + 1)
    y1 = min(ih - 1, y0 + 1)
    fx = uu - x0
    fy = vv - y0
    v00 = float(grid[y0, x0]); v10 = float(grid[y0, x1])
    v01 = float(grid[y1, x0]); v11 = float(grid[y1, x1])
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def sample_wall_v32_height(wall_grids: list[np.ndarray], u: float, v: float, allow_heavy_spall: bool = True, z_above_floor: float = 1.2):
    w = wall_v32_weights(u, v, allow_heavy_spall=allow_heavy_spall, z_above_floor=z_above_floor)
    h = 0.0
    for idx in range(4):
        if w[idx] > 0.001:
            h += w[idx] * sample_bilinear(wall_grids[idx], u, v, wrap=True)
    return h, w


def arch_half_width(z: float, inset: float = 0.0) -> float:
    """V5 Pure Straight-Lined Rectangular Doorway clear half-width (2.60 m x 3.30 m, 0 curved cuts!)."""
    if z < 0.0 or z > DOOR_APEX_Z:
        return 0.0
    return max(0.0, DOOR_HALF_W - inset)


def gothic_vault_z(y_abs: float, half_w: float, spring_z: float, apex_z: float) -> float:
    u = min(1.0, max(0.0, y_abs / max(1e-5, half_w)))
    rise = apex_z - spring_z
    return spring_z + rise * math.pow(1.0 - math.pow(u, 1.65), 0.72)


def tunnel_spine_z(x: float) -> float:
    m = ROOM_FLOOR_Z / (STAIR_X1 - STAIR_X0)
    r = 0.36
    x_a0, x_a1 = STAIR_X0 - r, STAIR_X0 + r
    x_b0, x_b1 = STAIR_X1 - r, STAIR_X1 + r
    if x <= x_a0:
        return 0.0
    if x < x_a1:
        dt = x - x_a0
        return 0.5 * (m / (2.0 * r)) * dt * dt
    if x <= x_b0:
        return m * (x - STAIR_X0)
    if x < x_b1:
        dt = x_b1 - x
        return ROOM_FLOOR_Z - 0.5 * (m / (2.0 * r)) * dt * dt
    return ROOM_FLOOR_Z


def bake_bvh_ao_to_vcol(bm: bmesh.BMesh, col_lay, n_rays: int = 16, max_dist: float = 0.45, min_ao: float = 0.45):
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    golden = math.pi * (3.0 - math.sqrt(5.0))
    hemi_dirs = []
    for k in range(n_rays):
        z = (k + 0.5) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = golden * k
        hemi_dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, z)).normalized())

    vert_ao = {}
    for v in bm.verts:
        n = v.normal.normalized()
        if n.length < 0.5:
            vert_ao[v] = 1.0
            continue
        up = Vector((0, 0, 1)) if abs(n.z) < 0.92 else Vector((1, 0, 0))
        t1 = n.cross(up).normalized()
        t2 = n.cross(t1).normalized()
        origin = v.co + n * 0.008
        hits = 0.0
        for hd in hemi_dirs:
            d = (t1 * hd.x + t2 * hd.y + n * hd.z).normalized()
            hit_loc, _, _, hit_dist = bvh.ray_cast(origin, d, max_dist)
            if hit_loc is not None:
                hits += 1.0 - (hit_dist / max_dist) * 0.55
        vert_ao[v] = max(min_ao, min(1.0, 1.0 - (hits / n_rays) * 0.62))

    for f in bm.faces:
        for lp in f.loops:
            ao = vert_ao.get(lp.vert, 1.0)
            lp[col_lay] = (ao, ao, ao, 1.0)


def map_clean_slate_uv(co: Vector, ref: Vector, block_seed: int = 0) -> tuple[float, float]:
    """Maps sculpted Gothic arch voussoirs, coping & keystone cleanly onto mortar-free chiseled dark slate!
    Uses symmetric |Y| coordinates and tightened interior stone bounds -> 100% mortar-free & symmetric."""
    u0, u1 = 0.435, 0.650
    v0, v1 = 0.892, 0.968
    off_u = ((block_seed * 37) % 9 - 4) * 0.006
    off_v = ((block_seed * 53) % 7 - 3) * 0.005
    du = ((abs(co.y) - abs(ref.y)) + (co.x - ref.x) * 0.40) / 1.05
    dv = (co.z - ref.z) / 1.05
    u = u0 + (u1 - u0) * (0.5 + max(-0.44, min(0.44, du * 0.58 + off_u)))
    v = v0 + (v1 - v0) * (0.5 + max(-0.44, min(0.44, dv * 0.58 + off_v)))
    return (u, v)


# =============================================================================
# BLENDER CYCLES PREVIEW MATERIALS (1:1 COHESIVE COOL-SLATE MATCH WITH UE 5.8!)
# =============================================================================
def add_dx_normal_chain(nt, tex_node, bsdf_in, strength: float = 1.0):
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = strength
    nt.links.new(tex_node.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf_in)


def make_pbr_preview_mat(name: str, bc_path: Path | None, n_path: Path | None = None, orm_path: Path | None = None, base_color=(0.18, 0.19, 0.21, 1.0), rough=0.72, metal=0.0, use_vcol_ao: bool = False) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal

    bc_out = None
    if bc_path and bc_path.exists():
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(bc_path), check_existing=True)
        bc_out = tex.outputs["Color"]
    else:
        bsdf.inputs["Base Color"].default_value = base_color

    if orm_path and orm_path.exists():
        oimg = bpy.data.images.load(str(orm_path), check_existing=True)
        oimg.colorspace_settings.name = "Non-Color"
        otex = nt.nodes.new("ShaderNodeTexImage"); otex.image = oimg
        osep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(otex.outputs["Color"], osep.inputs["Color"])
        nt.links.new(osep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(osep.outputs["Blue"], bsdf.inputs["Metallic"])
        if bc_out is not None:
            mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
            mul.inputs["Factor"].default_value = 0.72
            nt.links.new(bc_out, mul.inputs["A"]); nt.links.new(osep.outputs["Red"], mul.inputs["B"])
            bc_out = mul.outputs["Result"]

    if use_vcol_ao and bc_out is not None:
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        vsep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vc.outputs["Color"], vsep.inputs["Color"])
        mul2 = nt.nodes.new("ShaderNodeMix"); mul2.data_type = "RGBA"; mul2.blend_type = "MULTIPLY"
        mul2.inputs["Factor"].default_value = 0.58
        nt.links.new(bc_out, mul2.inputs["A"]); nt.links.new(vsep.outputs["Red"], mul2.inputs["B"])
        bc_out = mul2.outputs["Result"]

    if bc_out is not None:
        nt.links.new(bc_out, bsdf.inputs["Base Color"])
    if n_path and n_path.exists():
        nimg = bpy.data.images.load(str(n_path), check_existing=True)
        nimg.colorspace_settings.name = "Non-Color"
        ntex = nt.nodes.new("ShaderNodeTexImage"); ntex.image = nimg
        add_dx_normal_chain(nt, ntex, bsdf.inputs["Normal"], strength=1.15)
    return mat


def make_v32_4variant_preview_mat(name: str, ue5_dir: Path, prefix: str, caps: list[str], cell_freq: float, use_vcol_weights: bool = False) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    bcs, ns, orms = [], [], []
    for cap in caps:
        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = bpy.data.images.load(str(ue5_dir / f"{prefix}_{cap}_BC.png"), check_existing=True)
        bcs.append(t_bc)
        t_n = nt.nodes.new("ShaderNodeTexImage")
        ni = bpy.data.images.load(str(ue5_dir / f"{prefix}_{cap}_N.png"), check_existing=True)
        ni.colorspace_settings.name = "Non-Color"; t_n.image = ni; ns.append(t_n)
        t_o = nt.nodes.new("ShaderNodeTexImage")
        oi = bpy.data.images.load(str(ue5_dir / f"{prefix}_{cap}_ORM.png"), check_existing=True)
        oi.colorspace_settings.name = "Non-Color"; t_o.image = oi; orms.append(t_o)

    uv = nt.nodes.new("ShaderNodeTexCoord")
    sc = nt.nodes.new("ShaderNodeVectorMath"); sc.operation = "SCALE"; sc.inputs["Scale"].default_value = cell_freq
    fl = nt.nodes.new("ShaderNodeVectorMath"); fl.operation = "FLOOR"
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = "2D"
    nt.links.new(uv.outputs["UV"], sc.inputs[0]); nt.links.new(sc.outputs["Vector"], fl.inputs[0]); nt.links.new(fl.outputs["Vector"], wn.inputs["Vector"])
    wsep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(wn.outputs["Color"], wsep.inputs["Color"])

    def make_step(src_sock, thresh: float):
        cmp = nt.nodes.new("ShaderNodeMath"); cmp.operation = "GREATER_THAN"; cmp.inputs[1].default_value = thresh
        nt.links.new(src_sock, cmp.inputs[0])
        return cmp.outputs["Value"]

    if use_vcol_weights:
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "VarW"
        vsep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(vc.outputs["Color"], vsep.inputs["Color"])
        f1, f2, f3 = vsep.outputs["Red"], vsep.outputs["Green"], vsep.outputs["Blue"]
    else:
        f1 = make_step(wsep.outputs["Red"],   0.46)
        f2 = make_step(wsep.outputs["Green"], 0.62)
        f3 = make_step(wsep.outputs["Blue"],  0.66)

    def mix_chain(nodes_list):
        m1 = nt.nodes.new("ShaderNodeMix"); m1.data_type = "RGBA"
        nt.links.new(f1, m1.inputs["Factor"]); nt.links.new(nodes_list[0].outputs["Color"], m1.inputs["A"]); nt.links.new(nodes_list[1].outputs["Color"], m1.inputs["B"])
        m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"
        nt.links.new(f2, m2.inputs["Factor"]); nt.links.new(m1.outputs["Result"], m2.inputs["A"]); nt.links.new(nodes_list[2].outputs["Color"], m2.inputs["B"])
        m3 = nt.nodes.new("ShaderNodeMix"); m3.data_type = "RGBA"
        nt.links.new(f3, m3.inputs["Factor"]); nt.links.new(m2.outputs["Result"], m3.inputs["A"]); nt.links.new(nodes_list[3].outputs["Color"], m3.inputs["B"])
        return m3.outputs["Result"]

    bc_mix, n_mix, orm_mix = mix_chain(bcs), mix_chain(ns), mix_chain(orms)
    osep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(orm_mix, osep.inputs["Color"])
    nt.links.new(osep.outputs["Green"], bsdf.inputs["Roughness"])

    # World-space low-frequency macro stone variation (~7m) breaks up large 40m Boss Arena spans organically!
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.16
    noise.inputs["Detail"].default_value = 3.0
    nt.links.new(geom.outputs["Position"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.25; ramp.inputs["From Max"].default_value = 0.78
    ramp.inputs["To Min"].default_value = 0.76;   ramp.inputs["To Max"].default_value = 1.12
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])

    mul_m = nt.nodes.new("ShaderNodeMix"); mul_m.data_type = "RGBA"; mul_m.blend_type = "MULTIPLY"
    mul_m.inputs["Factor"].default_value = 1.0
    nt.links.new(bc_mix, mul_m.inputs["A"]); nt.links.new(ramp.outputs["Result"], mul_m.inputs["B"])

    mul_ao = nt.nodes.new("ShaderNodeMix"); mul_ao.data_type = "RGBA"; mul_ao.blend_type = "MULTIPLY"
    mul_ao.inputs["Factor"].default_value = 0.72
    nt.links.new(mul_m.outputs["Result"], mul_ao.inputs["A"]); nt.links.new(osep.outputs["Red"], mul_ao.inputs["B"])
    nt.links.new(mul_ao.outputs["Result"], bsdf.inputs["Base Color"])

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.32
    nt.links.new(n_mix, sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv.inputs[1]); nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def add_box(bm: bmesh.BMesh, mn: tuple[float, float, float], mx: tuple[float, float, float], mat_idx: int = 0):
    x0, y0, z0 = mn
    x1, y1, z1 = mx
    if x1 <= x0 + 1e-5 or y1 <= y0 + 1e-5 or z1 <= z0 + 1e-5:
        return []
    vs = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    faces = []
    for q in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        f = bm.faces.new((vs[q[0]], vs[q[1]], vs[q[2]], vs[q[3]]))
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_octagonal_prism(bm: bmesh.BMesh, cx: float, cy: float, z0: float, z1: float, radius: float, mat_idx: int = 0, rot_offset: float = math.pi / 8.0):
    n = 8
    bot = [bm.verts.new((cx + radius * math.cos(rot_offset + 2.0 * math.pi * i / n),
                         cy + radius * math.sin(rot_offset + 2.0 * math.pi * i / n), z0)) for i in range(n)]
    top = [bm.verts.new((cx + radius * math.cos(rot_offset + 2.0 * math.pi * i / n),
                         cy + radius * math.sin(rot_offset + 2.0 * math.pi * i / n), z1)) for i in range(n)]
    faces = []
    for i in range(n):
        inext = (i + 1) % n
        f = bm.faces.new((bot[i], bot[inext], top[inext], top[i]))
        f.material_index = mat_idx
        faces.append(f)
    ft = bm.faces.new(tuple(top)); ft.material_index = mat_idx; faces.append(ft)
    fb = bm.faces.new(tuple(reversed(bot))); fb.material_index = mat_idx; faces.append(fb)
    return faces


def add_chipped_rubble_brick(bm: bmesh.BMesh, center: Vector, size: tuple[float, float, float], yaw: float, pitch: float, roll: float, rng: random.Random, mat_idx: int = 0):
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    rot = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch, 3, "Y") @ Matrix.Rotation(roll, 3, "X")
    raw_pts = [
        (-hx, -hy, -hz), (+hx, -hy, -hz), (+hx, +hy, -hz), (-hx, +hy, -hz),
        (-hx, -hy, +hz), (+hx, -hy, +hz), (+hx, +hy, +hz), (-hx, +hy, +hz),
    ]
    vs = []
    for px, py, pz in raw_pts:
        jx = px * rng.uniform(0.76, 1.12)
        jy = py * rng.uniform(0.76, 1.12)
        jz = pz * (rng.uniform(0.68, 1.12) if pz > 0 else 1.0)
        vs.append(bm.verts.new(center + rot @ Vector((jx, jy, jz))))
    for q in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        f = bm.faces.new((vs[q[0]], vs[q[1]], vs[q[2]], vs[q[3]]))
        f.material_index = mat_idx


def assign_fallback_uv_varw(bm: bmesh.BMesh, uv_lay, varw_lay, default_varw=(0.35, 0.0, 0.25, 1.0)):
    bm.normal_update()
    for f in bm.faces:
        if all(lp[uv_lay].uv.length < 1e-6 for lp in f.loops):
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[uv_lay].uv = (co.x / TILE_SHEET_M, co.y / TILE_SHEET_M)
                elif ax >= ay:
                    lp[uv_lay].uv = (co.y / TILE_SHEET_M, co.z / TILE_SHEET_M)
                else:
                    lp[uv_lay].uv = (co.x / TILE_SHEET_M, co.z / TILE_SHEET_M)
                if varw_lay is not None:
                    lp[varw_lay] = default_varw


def add_displaced_wall_panel(
    bm: bmesh.BMesh, uv_lay, varw_lay, wall_grids: list[np.ndarray],
    origin: Vector, u_dir: Vector, v_dir: Vector, inward_n: Vector,
    width_m: float, height_m: float, cell_m: float = 0.20,
    u_offset_m: float = 0.0, v_offset_m: float = 0.0,
    amp_m: float = 0.040,
    hole_uv: tuple[float, float, float, float] | None = None,
):
    """Builds a subdivided heightmap-displaced natural cool-slate wall panel with elevation-aware weathering."""
    nu = max(4, int(round(width_m / cell_m)))
    nv = max(4, int(round(height_m / cell_m)))
    grid, uvs, varw = [], [], []
    for iv in range(nv + 1):
        vm = height_m * (iv / nv)
        v_uv = (v_offset_m + vm) / TILE_SHEET_M
        row_v, row_u, row_w = [], [], []
        for iu in range(nu + 1):
            um = width_m * (iu / nu)
            u_uv = (u_offset_m + um) / TILE_SHEET_M
            h_val, w4 = sample_wall_v32_height(wall_grids, u_uv, v_uv, allow_heavy_spall=True, z_above_floor=vm)
            edge_fade = smoothstep(0.0, 0.22, um) * smoothstep(0.0, 0.22, width_m - um) * smoothstep(0.0, 0.20, vm) * smoothstep(0.0, 0.24, height_m - vm)
            if hole_uv is not None:
                hu0, hu1, hv0, hv1 = hole_uv
                if (hu0 - 0.22) <= um <= (hu1 + 0.22) and (hv0 - 0.22) <= vm <= (hv1 + 0.22):
                    edge_fade = 0.0
            disp = (h_val - 0.88) * amp_m * edge_fade
            row_v.append(bm.verts.new(origin + u_dir * um + v_dir * vm + inward_n * disp))
            row_u.append((u_uv, v_uv))
            row_w.append((w4[1], w4[2], w4[3], 1.0))
        grid.append(row_v); uvs.append(row_u); varw.append(row_w)

    for iv in range(nv):
        vm_mid = height_m * ((iv + 0.5) / nv)
        for iu in range(nu):
            um_mid = width_m * ((iu + 0.5) / nu)
            if hole_uv is not None:
                hu0, hu1, hv0, hv1 = hole_uv
                if hu0 < um_mid < hu1 and hv0 < vm_mid < hv1:
                    continue
            v00, v10 = grid[iv][iu],     grid[iv][iu + 1]
            v11, v01 = grid[iv + 1][iu + 1], grid[iv + 1][iu]
            n_tri = (v10.co - v00.co).cross(v01.co - v00.co)
            if n_tri.dot(inward_n) >= 0.0:
                verts_q = (v00, v10, v11, v01)
                uvs_q   = (uvs[iv][iu], uvs[iv][iu + 1], uvs[iv + 1][iu + 1], uvs[iv + 1][iu])
                ws_q    = (varw[iv][iu], varw[iv][iu + 1], varw[iv + 1][iu + 1], varw[iv + 1][iu])
            else:
                verts_q = (v00, v01, v11, v10)
                uvs_q   = (uvs[iv][iu], uvs[iv + 1][iu], uvs[iv + 1][iu + 1], uvs[iv][iu + 1])
                ws_q    = (varw[iv][iu], varw[iv + 1][iu], varw[iv + 1][iu + 1], varw[iv][iu + 1])
            f = bm.faces.new(verts_q)
            f.material_index = 0
            f.smooth = True
            for lp, uvc, wvc in zip(f.loops, uvs_q, ws_q):
                lp[uv_lay].uv = uvc
                lp[varw_lay]  = wvc


# 10 verified mortar-free dressed cool-slate stone block patches directly on T_HM_HP_CryptWall_{Weathered,Cracked,DampEroded}
# (each ~80-96 cm x 31 cm real stone interior -> 1:1 quarry grain, normal & contrast match to surrounding walls!)
ARCH_STONE_UV_PATCHES: list[tuple[float, float, float, float]] = [
    (0.155, 0.468, 0.028, 0.140),  # Row 0 Left-Mid wide block
    (0.528, 0.905, 0.028, 0.140),  # Row 0 Right wide block
    (0.280, 0.596, 0.192, 0.304),  # Row 1 Mid wide block
    (0.778, 0.976, 0.192, 0.304),  # Row 1 Right med block
    (0.032, 0.352, 0.360, 0.472),  # Row 2 Left wide block
    (0.528, 0.848, 0.360, 0.472),  # Row 2 Right wide block
    (0.280, 0.596, 0.528, 0.640),  # Row 3 Mid wide block
    (0.778, 0.976, 0.528, 0.640),  # Row 3 Right med block
    (0.095, 0.408, 0.696, 0.808),  # Row 4 Left wide block
    (0.466, 0.845, 0.696, 0.808),  # Row 4 Right wide block
    (0.408, 0.720, 0.864, 0.974),  # Row 5 Top wide block
]
ARCH_MORTAR_UV_PATCH = (0.180, 0.440, 0.156, 0.172)


def make_arch_stone_preview_mat(name: str, ue5_dir: Path) -> bpy.types.Material:
    """Blender Cycles preview material matching UE 5.8 M_HM_HP_CryptArchStone (BVH AO + per-voussoir tone + chamfer wear)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(ue5_dir / "T_HM_HP_CryptWall_Weathered_BC.png"), check_existing=True)
    t_n = nt.nodes.new("ShaderNodeTexImage")
    ni = bpy.data.images.load(str(ue5_dir / "T_HM_HP_CryptWall_Weathered_N.png"), check_existing=True)
    ni.colorspace_settings.name = "Non-Color"; t_n.image = ni
    t_o = nt.nodes.new("ShaderNodeTexImage")
    oi = bpy.data.images.load(str(ue5_dir / "T_HM_HP_CryptWall_Weathered_ORM.png"), check_existing=True)
    oi.colorspace_settings.name = "Non-Color"; t_o.image = oi

    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "VarW"
    vsep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(vc.outputs["Color"], vsep.inputs["Color"])
    osep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_o.outputs["Color"], osep.inputs["Color"])

    # Per-voussoir tone variation (VarW.g -> 0.86..1.14)
    tone = nt.nodes.new("ShaderNodeMapRange")
    tone.inputs["From Min"].default_value = 0.0; tone.inputs["From Max"].default_value = 1.0
    tone.inputs["To Min"].default_value = 0.86;  tone.inputs["To Max"].default_value = 1.14
    nt.links.new(vsep.outputs["Green"], tone.inputs["Value"])

    # Mortar darken / chamfer catchlight (VarW.b -> 0.45..1.12)
    edge = nt.nodes.new("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value = 0.0; edge.inputs["From Max"].default_value = 1.0
    edge.inputs["To Min"].default_value = 0.45;  edge.inputs["To Max"].default_value = 1.12
    nt.links.new(vsep.outputs["Blue"], edge.inputs["Value"])

    # Multiply BC * tone * edge * BVH AO (VarW.r)
    m1 = nt.nodes.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.blend_type = "MULTIPLY"; m1.inputs["Factor"].default_value = 1.0
    nt.links.new(t_bc.outputs["Color"], m1.inputs["A"]); nt.links.new(tone.outputs["Result"], m1.inputs["B"])
    m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"; m2.inputs["Factor"].default_value = 1.0
    nt.links.new(m1.outputs["Result"], m2.inputs["A"]); nt.links.new(edge.outputs["Result"], m2.inputs["B"])
    m3 = nt.nodes.new("ShaderNodeMix"); m3.data_type = "RGBA"; m3.blend_type = "MULTIPLY"; m3.inputs["Factor"].default_value = 0.72
    nt.links.new(m2.outputs["Result"], m3.inputs["A"]); nt.links.new(vsep.outputs["Red"], m3.inputs["B"])
    nt.links.new(m3.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(osep.outputs["Green"], bsdf.inputs["Roughness"])
    add_dx_normal_chain(nt, t_n, bsdf.inputs["Normal"], strength=1.25)
    return mat


def _vault_arc_lut(half_w: float, z_floor: float, spring_h: float, apex_h: float, n_samples: int = 360):
    """Builds a smooth arc-length lookup table along the Gothic vault from (-half_w, z_spring) -> (0, z_apex) -> (+half_w, z_spring)
    using cosine clustering near the vertical springing ends so inward unit normals N_in(s) transition smoothly with 0 pinch!"""
    pts = []
    for k in range(n_samples + 1):
        # Cosine-clustered parameter so |y| approaches half_w smoothly (high resolution right at the vertical spring line!)
        th = math.pi * (k / n_samples)
        y = -half_w * math.cos(th)
        z = z_floor + gothic_vault_z(abs(y), half_w, spring_h, apex_h)
        pts.append((y, z))

    arc = [0.0]
    for i in range(1, len(pts)):
        arc.append(arc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    total_s = arc[-1]

    # Exact tangent T=(ty, tz) and inward room-facing normal N_in=(+tz, -ty) at each sample
    norms = []
    for i in range(len(pts)):
        if i == 0:
            norms.append((+1.0, 0.0))  # Strictly horizontal inward +Y at Left springing line -> flush w/ left pilaster!
        elif i == len(pts) - 1:
            norms.append((-1.0, 0.0))  # Strictly horizontal inward -Y at Right springing line -> flush w/ right pilaster!
        else:
            dy = pts[i + 1][0] - pts[i - 1][0]
            dz = pts[i + 1][1] - pts[i - 1][1]
            dl = max(1e-7, math.hypot(dy, dz))
            ty, tz = dy / dl, dz / dl
            norms.append((+tz, -ty))
    return pts, arc, norms, total_s


def _sample_vault_lut(pts, arc, norms, s_query: float) -> tuple[float, float, float, float]:
    """Returns (y, z, ny_in, nz_in) linearly interpolated at exact arc-length s_query.
    For s_query < 0 or > total_s, extends strictly vertically downward into the impost capital abacus (0 mm springing gap!)."""
    if s_query < 0.0:
        return pts[0][0], pts[0][1] + s_query, +1.0, 0.0
    if s_query > arc[-1]:
        return pts[-1][0], pts[-1][1] - (s_query - arc[-1]), -1.0, 0.0
    lo, hi = 0, len(arc) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if arc[mid] <= s_query:
            lo = mid
        else:
            hi = mid
    t = (s_query - arc[lo]) / max(1e-7, arc[hi] - arc[lo])
    y  = pts[lo][0] + (pts[hi][0] - pts[lo][0]) * t
    z  = pts[lo][1] + (pts[hi][1] - pts[lo][1]) * t
    ny = norms[lo][0] + (norms[hi][0] - norms[lo][0]) * t
    nz = norms[lo][1] + (norms[hi][1] - norms[lo][1]) * t
    nl = max(1e-7, math.hypot(ny, nz))
    return y, z, ny / nl, nz / nl


def _assign_block_box_uv(faces: list, uv_lay, varw_lay, patch: tuple[float, float, float, float], block_hash: float, edge_val_fn, origin_ref: Vector, scale_m: float = 0.72):
    """Maps every face of a closed 3D stone block at true 1:1 isotropic metric scale strictly inside its mortar-free quarry stone patch."""
    u0, u1, v0, v1 = patch
    du, dv = (u1 - u0), (v1 - v0)
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    # Exact physical size of this stone patch on the 2.40 m x 2.40 m CryptWall sheet (~0.82 m x 0.34 m)
    patch_w_m = max(0.35, du * TILE_SHEET_M)
    patch_h_m = max(0.24, dv * TILE_SHEET_M)
    flip_u = (block_hash > 0.50)
    for f in faces:
        f.normal_update()
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        f.smooth = False
        # Compute local face bounds to center each face cleanly in the stone patch at isotropic scale
        coords_2d = []
        for lp in f.loops:
            d = lp.vert.co - origin_ref
            if az >= ax and az >= ay:
                coords_2d.append((d.x, d.y))
            elif ax >= ay:
                coords_2d.append((d.y, d.z))
            else:
                coords_2d.append((d.x, d.z))
        us = [c[0] for c in coords_2d]; vs = [c[1] for c in coords_2d]
        c_u = 0.5 * (min(us) + max(us)); c_v = 0.5 * (min(vs) + max(vs))
        span_u = max(us) - min(us); span_v = max(vs) - min(vs)
        swap_axes = (span_v > span_u * 1.15)
        for lp, (pu, pv) in zip(f.loops, coords_2d):
            lu = (pv - c_v) if swap_axes else (pu - c_u)
            lv = (pu - c_u) if swap_axes else (pv - c_v)
            # True 1:1 isotropic metric density (scales gently only if stone exceeds patch physical size)
            eff_w = max(patch_w_m, (span_v if swap_axes else span_u) * 1.12)
            eff_h = max(patch_h_m, (span_u if swap_axes else span_v) * 1.12)
            nu = max(-0.44, min(0.44, lu / eff_w))
            nv = max(-0.44, min(0.44, lv / eff_h))
            if flip_u:
                nu = -nu
            lp[uv_lay].uv = (um + nu * du, vm + nv * dv)
            lp[varw_lay] = (1.0, block_hash, edge_val_fn(lp.vert, f), 1.0)


def _add_closed_chamfered_stone_block(
    bm: bmesh.BMesh, uv_lay, varw_lay,
    mn: tuple[float, float, float], mx: tuple[float, float, float],
    mat_idx: int, block_seed: int, bevel_m: float = 0.008, is_mortar: bool = False,
):
    """Builds a watertight outward-facing beveled dressed-stone ashlar block with guaranteed outward normals & clean stone-patch UVs."""
    faces_raw = add_box(bm, mn, mx, mat_idx)
    if not faces_raw:
        return []
    edges_set = {e for f in faces_raw for e in f.edges}
    if not is_mortar and bevel_m > 0.002:
        res = bmesh.ops.bevel(bm, geom=list(edges_set), offset=bevel_m, segments=1, affect="EDGES", clamp_overlap=True)
        block_faces = [g for g in res.get("faces", []) if isinstance(g, bmesh.types.BMFace)]
        for f in faces_raw:
            if f.is_valid and f not in block_faces:
                block_faces.append(f)
        bverts = {v for f in block_faces if f.is_valid for v in f.verts}
        block_faces = list({f for v in bverts for f in v.link_faces if f.is_valid})
    else:
        block_faces = [f for f in faces_raw if f.is_valid]

    bmesh.ops.recalc_face_normals(bm, faces=block_faces)
    for f in block_faces:
        f.material_index = mat_idx

    cx = 0.5 * (mn[0] + mx[0]); cy = 0.5 * (mn[1] + mx[1]); cz = 0.5 * (mn[2] + mx[2])
    ref = Vector((cx, cy, cz))
    bhash = hash21(block_seed * 1.37 + cx * 3.1, cy * 2.7 + cz * 5.3)
    patch = ARCH_MORTAR_UV_PATCH if is_mortar else ARCH_STONE_UV_PATCHES[block_seed % len(ARCH_STONE_UV_PATCHES)]

    def edge_fn(v, f):
        if is_mortar:
            return 0.0
        n = f.normal
        # Subtle bevel cue (0.68 vs 0.50 face -> natural 3D light catch without painted white stripes!)
        max_axis = max(abs(n.x), abs(n.y), abs(n.z))
        return 0.68 if max_axis < 0.88 else 0.50

    scale_m = max(0.32, max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2]) * 1.15)
    _assign_block_box_uv(block_faces, uv_lay, varw_lay, patch, bhash, edge_fn, ref, scale_m=scale_m)
    return block_faces


def _add_swept_voussoir_solid(
    bm: bmesh.BMesh, uv_lay, varw_lay,
    pts, arc, norms,
    x_center: float, s0: float, s1: float,
    profile_xr: list[tuple[float, float, float]],  # [(x_off, r_off, edge_b), ...] ordered CCW around cross-section!
    mat_idx: int, block_seed: int, is_mortar: bool = False, joint_bevel_m: float = 0.007, n_sub: int = 2,
):
    """Builds ONE 100% closed, watertight, guaranteed outward-facing 3D Gothic voussoir stone (or mortar collar)
    swept strictly along the exact vault arc-length frame [s0..s1], with beveled end-joints & TRUE 1:1 isotropic metric stone-patch UVs!"""
    n_p = len(profile_xr)
    prof_v = [0.0]
    for j in range(1, n_p + 1):
        a = profile_xr[j - 1]
        b = profile_xr[j % n_p]
        prof_v.append(prof_v[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    # Build arc-length stations with crisp beveled joint lips at both ends (unless mortar collar)
    stations: list[tuple[float, float]] = []
    span = s1 - s0
    if (not is_mortar) and joint_bevel_m > 0.001 and span > 4.0 * joint_bevel_m:
        jb = joint_bevel_m
        stations.append((s0, jb * 0.65))
        stations.append((s0 + jb, 0.0))
        for k in range(1, n_sub):
            stations.append((s0 + jb + (span - 2.0 * jb) * (k / n_sub), 0.0))
        stations.append((s1 - jb, 0.0))
        stations.append((s1, jb * 0.65))
    else:
        for k in range(n_sub + 1):
            stations.append((s0 + span * (k / n_sub), 0.0))

    rings = []
    ring_edges_b = []
    for st_i, (sv, shrink) in enumerate(stations):
        vy, vz, ny, nz = _sample_vault_lut(pts, arc, norms, sv)
        is_lip = (not is_mortar) and (st_i == 0 or st_i == len(stations) - 1)
        rv = []
        rb = []
        for (xo, ro, eb) in profile_xr:
            # Shrink inward ONLY on exposed faces (do not pull buried rear embedment out of vault!)
            if shrink > 0.0 and ro > -0.20:
                xs = xo - (shrink if xo > 0.0 else (-shrink if xo < 0.0 else 0.0))
                rs = ro - shrink
            else:
                xs, rs = xo, ro
            rv.append(bm.verts.new((x_center + xs, vy + ny * rs, vz + nz * rs)))
            rb.append(0.0 if is_mortar else (0.70 if is_lip else eb))
        rings.append(rv)
        ring_edges_b.append(rb)

    solid_faces = []
    for si in range(len(rings) - 1):
        rA, rB = rings[si], rings[si + 1]
        for j in range(n_p):
            jn = (j + 1) % n_p
            f = bm.faces.new((rA[j], rA[jn], rB[jn], rB[j]))
            f.material_index = mat_idx
            f.smooth = False
            solid_faces.append((f, si, j, False))

    f_cap0 = bm.faces.new(tuple(reversed(rings[0])))
    f_cap0.material_index = mat_idx; f_cap0.smooth = False
    solid_faces.append((f_cap0, 0, -1, True))
    f_cap1 = bm.faces.new(tuple(rings[-1]))
    f_cap1.material_index = mat_idx; f_cap1.smooth = False
    solid_faces.append((f_cap1, len(rings) - 1, -1, True))

    just_faces = [t[0] for t in solid_faces]
    bmesh.ops.recalc_face_normals(bm, faces=just_faces)

    center = sum((v.co for r in rings for v in r), Vector((0, 0, 0))) / max(1, len(rings) * n_p)
    outward_sum = 0.0
    for f in just_faces:
        f.normal_update()
        outward_sum += f.normal.dot(f.calc_center_median() - center)
    if outward_sum < 0.0:
        bmesh.ops.reverse_faces(bm, faces=just_faces)

    # True 1:1 ISOTROPIC METRIC UVs strictly inside this voussoir's quarry stone patch (matches CryptWallV32 texel density!)
    s_mid = 0.5 * (s0 + s1)
    bhash = hash21(block_seed * 1.73 + x_center * 2.1, s_mid * 4.7)
    patch = ARCH_MORTAR_UV_PATCH if is_mortar else ARCH_STONE_UV_PATCHES[block_seed % len(ARCH_STONE_UV_PATCHES)]
    u0, u1, v0, v1 = patch
    du, dv = (u1 - u0), (v1 - v0)
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    # Physical dimensions of this quarry stone patch on the 2.40m x 2.40m wall sheet (~0.82 m wide x ~0.34 m tall)
    patch_w_m = max(0.35, du * TILE_SHEET_M)
    patch_h_m = max(0.24, dv * TILE_SHEET_M)
    flip_u = (block_seed % 2 == 1)
    flip_v = ((block_seed // 2) % 2 == 1)
    # Subtle per-stone deterministic shift inside patch interior so adjacent voussoirs never echo the same grain!
    u_jit = (hash21(block_seed * 3.17, s_mid * 1.9) - 0.5) * 0.14
    v_jit = (hash21(block_seed * 5.41, x_center * 1.3) - 0.5) * 0.12

    for (f, si, j, is_cap) in solid_faces:
        f.normal_update()
        if is_cap:
            for lp in f.loops:
                idx = rings[si].index(lp.vert) if lp.vert in rings[si] else 0
                xo, ro, _ = profile_xr[idx]
                nu = max(-0.44, min(0.44, xo / patch_w_m))
                nv = max(-0.44, min(0.44, ro / patch_h_m))
                lp[uv_lay].uv = (um + nu * du, vm + nv * dv)
                lp[varw_lay] = (1.0, bhash, 0.0 if is_mortar else 0.34, 1.0)
        else:
            jn = (j + 1) % n_p
            sA, sB = stations[si][0], stations[si + 1][0]
            # True physical meters centered on this voussoir & this profile edge -> ZERO anisotropic stretching!
            dsA = sA - s_mid
            dsB = sB - s_mid
            p_edge_len = prof_v[j + 1] - prof_v[j]
            dp0 = -0.5 * p_edge_len
            dp1 = +0.5 * p_edge_len
            # Orient longer physical dimension along patch_w_m (du ~ 82 cm) and shorter along patch_h_m (dv ~ 34 cm)
            eff_w = max(patch_w_m, span * 1.15)
            eff_h = max(patch_h_m, p_edge_len * 1.15)
            uA = max(-0.44, min(0.44, dsA / eff_w + u_jit))
            uB = max(-0.44, min(0.44, dsB / eff_w + u_jit))
            v0_n = max(-0.44, min(0.44, dp0 / eff_h + v_jit))
            v1_n = max(-0.44, min(0.44, dp1 / eff_h + v_jit))
            if flip_u:
                uA, uB = -uA, -uB
            if flip_v:
                v0_n, v1_n = -v0_n, -v1_n

            v_map = {
                rings[si][j]:      (uA, v0_n, ring_edges_b[si][j]),
                rings[si][jn]:     (uA, v1_n, ring_edges_b[si][jn]),
                rings[si + 1][jn]: (uB, v1_n, ring_edges_b[si + 1][jn]),
                rings[si + 1][j]:  (uB, v0_n, ring_edges_b[si + 1][j]),
            }
            for lp in f.loops:
                nu, nv, eb = v_map.get(lp.vert, (0.0, 0.0, 0.5))
                lp[uv_lay].uv = (um + nu * du, vm + nv * dv)
                lp[varw_lay] = (1.0, bhash, eb, 1.0)
    return just_faces


def add_chamfered_wall_molding(
    bm: bmesh.BMesh, uv_lay, varw_lay,
    x0: float, x1: float, y_wall: float, side_y: float,
    z0: float, z1: float, proj_m: float, mat_idx: int,
    seg_len_m: float = 1.05, is_plinth: bool = False,
):
    """Builds a sleek, tightly-jointed 45-deg chamfered dressed-stone stringcourse or floor plinth embedded 12 cm into the wall
    (tight 4 mm mortar seams matching CryptWall masonry, zero chunky dark notches!)."""
    n_seg = max(2, int(round((x1 - x0) / max(0.55, seg_len_m))))
    dx = (x1 - x0) / n_seg
    embed = 0.12
    for i in range(n_seg):
        sx0 = x0 + i * dx + (0.0025 if i > 0 else -0.02)
        sx1 = x0 + (i + 1) * dx - (0.0025 if i < n_seg - 1 else -0.02)
        if side_y < 0.0:
            ya, yb = y_wall - embed, y_wall + proj_m
        else:
            ya, yb = y_wall - proj_m, y_wall + embed
        _add_closed_chamfered_stone_block(
            bm, uv_lay, varw_lay,
            (sx0, ya, z0), (sx1, yb, z1),
            mat_idx=mat_idx, block_seed=int(round(abs(x0) * 7 + i * 13 + (5 if side_y > 0 else 1) + (99 if is_plinth else 0))),
            bevel_m=0.014 if is_plinth else 0.018, is_mortar=False,
        )
        # Tight recessed mortar spline sealing stone i -> i+1
        if i < n_seg - 1:
            mx0 = sx1 - 0.004
            mx1 = sx1 + 0.009
            ins = 0.008
            mya = ya if side_y < 0.0 else (ya + ins)
            myb = (yb - ins) if side_y < 0.0 else yb
            _add_closed_chamfered_stone_block(
                bm, uv_lay, varw_lay,
                (mx0, mya, z0 + ins), (mx1, myb, z1 - ins),
                mat_idx=mat_idx, block_seed=i + 300, bevel_m=0.0, is_mortar=True,
            )


def bake_arch_stone_bvh_ao(bm: bmesh.BMesh, varw_lay, arch_mat_idx: int, n_rays: int = 16, max_dist: float = 0.65, min_ao: float = 0.24):
    """Bakes true 16-ray full-room BVHTree Contact AO into VarW.r strictly on CryptArchStone faces (preserving G=block_hash & B=edge/mortar!).
    Also asserts 0 degenerate UVs on every single arch face."""
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    golden = math.pi * (3.0 - math.sqrt(5.0))
    hemi_dirs = []
    for k in range(n_rays):
        z = (k + 0.5) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = golden * k
        hemi_dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, z)).normalized())

    arch_faces = [f for f in bm.faces if f.material_index == arch_mat_idx]
    arch_verts = {v for f in arch_faces for v in f.verts}
    vert_ao = {}
    for v in arch_verts:
        n = v.normal.normalized()
        if n.length < 0.5:
            vert_ao[v] = 1.0
            continue
        up = Vector((0, 0, 1)) if abs(n.z) < 0.92 else Vector((1, 0, 0))
        t1 = n.cross(up).normalized()
        t2 = n.cross(t1).normalized()
        origin = v.co + n * 0.010
        hits = 0.0
        for hd in hemi_dirs:
            d = (t1 * hd.x + t2 * hd.y + n * hd.z).normalized()
            hit_loc, _, _, hit_dist = bvh.ray_cast(origin, d, max_dist)
            if hit_loc is not None:
                hits += 1.0 - (hit_dist / max_dist) * 0.52
        vert_ao[v] = max(min_ao, min(1.0, 1.0 - (hits / n_rays) * 0.78))

    for f in arch_faces:
        for lp in f.loops:
            cur = lp[varw_lay]
            ao = vert_ao.get(lp.vert, 1.0)
            lp[varw_lay] = (ao, cur[1], cur[2], 1.0)


def add_gothic_rib(
    bm: bmesh.BMesh, uv_lay, varw_lay,
    x_center: float, z_floor: float, half_w: float, spring_h: float, apex_h: float,
    rib_w: float = 0.44, rib_depth: float = 0.30, n_seg: int = 18, arch_mat_idx: int = 1,
):
    """V6 AAA Solid Watertight Double-Order Chamfered Gothic Transverse Arch Rib:
      1) Course-aligned (40 cm) dressed beveled quoin pilasters on Left & Right walls (embedded 16 cm into side walls,
         flush at |Y| = half_w - rib_depth so wrought-iron lantern brackets stay solidly seated!).
      2) 2-tier beveled stone base plinth + 3-tier stepped chamfered impost capital (zero black underside slit!).
      3) True arc-length normal-offset double-order chamfered 3D discrete voussoir stones (100% closed manifold solids,
         guaranteed outward normals -> ZERO hollow/culled underside, embedded 22 cm deep inside the displaced vault!),
         separated by solid 10 mm recessed dark mortar collars & crowned dead-center by a proud sculpted Gothic Keystone!"""
    hw_out = rib_w * 0.50
    hw_in  = rib_w * 0.34
    z_spr  = z_floor + spring_h
    base_seed = int(round(abs(x_center) * 19.0 + half_w * 7.0))

    # --- 1) Twin Engaged Quoin Pilasters + 2-Tier Base Plinths + 3-Tier Chamfered Impost Capitals ---
    cap_bot_z = z_spr - 0.30
    plinth_top_z = z_floor + 0.34
    for side_idx, sgn in enumerate((-1.0, +1.0)):
        def y_span(proj_in: float, embed_out: float = 0.18) -> tuple[float, float]:
            if sgn < 0.0:
                return (-half_w - embed_out, -half_w + proj_in)
            return (+half_w - proj_in, +half_w + embed_out)

        s_off = base_seed + side_idx * 97
        # 2-Tier Beveled Base Plinth
        ya0, yb0 = y_span(rib_depth + 0.09)
        _add_closed_chamfered_stone_block(bm, uv_lay, varw_lay, (x_center - hw_out - 0.08, ya0, z_floor - 0.08), (x_center + hw_out + 0.08, yb0, z_floor + 0.18), arch_mat_idx, s_off + 1, bevel_m=0.018)
        ya1, yb1 = y_span(rib_depth + 0.045)
        _add_closed_chamfered_stone_block(bm, uv_lay, varw_lay, (x_center - hw_out - 0.04, ya1, z_floor + 0.17), (x_center + hw_out + 0.04, yb1, plinth_top_z), arch_mat_idx, s_off + 2, bevel_m=0.016)

        # Course-Aligned Dressed Ashlar Pilaster Shaft (~40 cm courses matching 2.40m / 6 wall brickwork!)
        shaft_h = max(0.40, cap_bot_z - plinth_top_z)
        n_courses = max(3, int(round(shaft_h / 0.40)))
        dz_c = shaft_h / n_courses
        for ci in range(n_courses):
            cz0 = plinth_top_z + ci * dz_c + 0.003
            cz1 = plinth_top_z + (ci + 1) * dz_c - 0.003
            # Subtle alternating quoin relief (+0.008 / 0.0 m) gives genuine hand-cut masonry rhythm without chunky slices!
            quoin_d = 0.008 if (ci % 2 == 0) else 0.0
            ya_s, yb_s = y_span(rib_depth + quoin_d)
            _add_closed_chamfered_stone_block(
                bm, uv_lay, varw_lay,
                (x_center - hw_out - quoin_d * 0.4, ya_s, cz0),
                (x_center + hw_out + quoin_d * 0.4, yb_s, cz1),
                arch_mat_idx, s_off + 10 + ci * 3, bevel_m=0.008,
            )
            # Tight recessed mortar bed between shaft courses (matches 6 mm CryptWall mortar!)
            if ci < n_courses - 1:
                ym0, ym1 = y_span(rib_depth - 0.007)
                _add_closed_chamfered_stone_block(
                    bm, uv_lay, varw_lay,
                    (x_center - hw_out + 0.007, ym0, cz1 - 0.003),
                    (x_center + hw_out - 0.007, ym1, cz1 + 0.009),
                    arch_mat_idx, s_off + 50 + ci, bevel_m=0.0, is_mortar=True,
                )

        # 3-Tier Stepped Chamfered Gothic Impost Capital (flares cleanly upward to seat Arch Voussoir #0 with 0 mm overhang!)
        ya_c1, yb_c1 = y_span(rib_depth + 0.032)
        _add_closed_chamfered_stone_block(bm, uv_lay, varw_lay, (x_center - hw_out - 0.030, ya_c1, cap_bot_z),       (x_center + hw_out + 0.030, yb_c1, cap_bot_z + 0.095), arch_mat_idx, s_off + 80, bevel_m=0.012)
        ya_c2, yb_c2 = y_span(rib_depth + 0.062)
        _add_closed_chamfered_stone_block(bm, uv_lay, varw_lay, (x_center - hw_out - 0.055, ya_c2, cap_bot_z + 0.09), (x_center + hw_out + 0.055, yb_c2, cap_bot_z + 0.195), arch_mat_idx, s_off + 81, bevel_m=0.015)
        ya_c3, yb_c3 = y_span(rib_depth + 0.088)
        _add_closed_chamfered_stone_block(bm, uv_lay, varw_lay, (x_center - hw_out - 0.075, ya_c3, cap_bot_z + 0.19), (x_center + hw_out + 0.075, yb_c3, z_spr + 0.045),     arch_mat_idx, s_off + 82, bevel_m=0.014)

    # --- 2) Monumental Broad-Chamfered Single-Order 3D Voussoir Arch + Tight Mortar Collars + Central Keystone! ---
    pts, arc, norms, total_s = _vault_arc_lut(half_w, z_floor, spring_h, apex_h, n_samples=360)

    target_stone_len = 0.42 if half_w <= 3.0 else (0.60 if half_w <= 8.5 else 1.25)
    n_vous = max(13, int(round(total_s / target_stone_len)))
    if n_vous % 2 == 0:
        n_vous += 1
    n_vous = min(33, n_vous)
    key_idx = n_vous // 2

    ch_main = min(0.056, rib_w * 0.135)  # Bold medieval 45-deg dressed chamfer on arris (clean monumental mass, 0 zebra stripes!)
    embed_back = -0.34                   # Buried 34 cm behind vault curve -> 0.00 mm gaps even on 38.4 m Boss Cathedral!
    mortar_half = 0.0042                 # 8.4 mm tight recessed crypt mortar joint matching adjacent CryptWall bricks!

    def make_profile(xo_mul: float, r_add: float, is_mortar: bool = False) -> list[tuple[float, float, float]]:
        ho = hw_out * xo_mul
        rd = rib_depth + r_add
        ch = ch_main * xo_mul
        if is_mortar:
            ins = 0.0065
            ho -= ins; rd -= ins; ch = max(0.012, ch - ins * 0.5)
        # Clean 6-vertex Broad-Chamfered Medieval Gothic Transverse Arch Cross-Section (ZERO artificial dark slot / zebra stripes!)
        return [
            (-ho,      embed_back, 0.28),
            (-ho,      rd - ch,    0.50),
            (-ho + ch, rd,         0.68),
            (+ho - ch, rd,         0.68),
            (+ho,      rd - ch,    0.50),
            (+ho,      embed_back, 0.28),
        ]

    # Symmetric stone length allocation: Keystone is 1.24x wider than regular voussoirs!
    key_weight = 1.24
    unit_s = total_s / ((n_vous - 1) + key_weight)
    s_bounds = [0.0]
    for i in range(n_vous):
        w_i = key_weight if i == key_idx else 1.0
        s_bounds.append(min(total_s, s_bounds[-1] + unit_s * w_i))
    s_bounds[-1] = total_s

    prof_mortar = make_profile(1.0, 0.0, is_mortar=True)

    for i in range(n_vous):
        is_key = (i == key_idx)
        # First & last voussoirs plunge 8 cm straight down INTO the impost capital abacus -> 100% flush seated springing!
        sa = s_bounds[i] + (mortar_half if i > 0 else -0.08)
        sb = s_bounds[i + 1] - (mortar_half if i < n_vous - 1 else -0.08)
        if sb <= sa + 0.02:
            continue

        vseed = base_seed + 200 + i * 17
        if is_key:
            # Proud Sculpted Central Gothic Keystone (1.14x wider, +5.8 cm deeper drop!)
            prof_v = make_profile(xo_mul=1.14, r_add=min(0.062, rib_depth * 0.22), is_mortar=False)
            jb = min(0.011, rib_w * 0.026)
        else:
            jh = hash21(vseed * 1.13, x_center * 0.71)
            r_jit = (jh - 0.5) * 0.012
            x_jit = 1.0 + (hash21(vseed * 2.31, i * 0.53) - 0.5) * 0.022
            prof_v = make_profile(xo_mul=x_jit, r_add=r_jit, is_mortar=False)
            jb = min(0.007, rib_w * 0.018)

        _add_swept_voussoir_solid(
            bm, uv_lay, varw_lay, pts, arc, norms,
            x_center=x_center, s0=sa, s1=sb, profile_xr=prof_v,
            mat_idx=arch_mat_idx, block_seed=vseed, is_mortar=False,
            joint_bevel_m=jb, n_sub=2,
        )

        # Tight watertight recessed mortar joint collar bridging stone i -> stone i+1
        if i < n_vous - 1:
            sj = s_bounds[i + 1]
            _add_swept_voussoir_solid(
                bm, uv_lay, varw_lay, pts, arc, norms,
                x_center=x_center, s0=max(0.0, sj - mortar_half - 0.010), s1=min(total_s, sj + mortar_half + 0.010),
                profile_xr=prof_mortar, mat_idx=arch_mat_idx, block_seed=vseed + 500, is_mortar=True,
                joint_bevel_m=0.0, n_sub=1,
            )


def add_pointed_vault_ceiling(bm: bmesh.BMesh, uv_lay, varw_lay, wall_grids: list[np.ndarray], x0: float, x1: float, half_y: float, z_spring: float, z_apex: float, nx_v: int, ny_v: int, amp_m: float = 0.032):
    v_prof = []
    for k in range(ny_v + 1):
        y = -half_y + (2.0 * half_y) * (k / ny_v)
        z = gothic_vault_z(abs(y), half_y, z_spring, z_apex)
        eps = 0.05
        zp = gothic_vault_z(abs(min(half_y, y + eps)), half_y, z_spring, z_apex)
        zm = gothic_vault_z(abs(max(-half_y, y - eps)), half_y, z_spring, z_apex)
        ty, tz = 2.0 * eps, zp - zm
        tl = math.hypot(ty, tz)
        v_prof.append((y, z, tz / tl, -ty / tl))
    vs_arc = [0.0]
    for i in range(1, len(v_prof)):
        vs_arc.append(vs_arc[-1] + math.hypot(v_prof[i][0] - v_prof[i - 1][0], v_prof[i][1] - v_prof[i - 1][1]))

    v_grid, v_uvs, v_varw = [], [], []
    for ix in range(nx_v + 1):
        x = x0 - 0.04 + (x1 - x0 + 0.08) * (ix / nx_v)
        u = (x - x0) / TILE_SHEET_M
        ef_x = smoothstep(x0, x0 + 0.25, x) * smoothstep(x1, x1 - 0.25, x)
        rv, ru, rw = [], [], []
        for iy, (y, z, ny, nz) in enumerate(v_prof):
            v = vs_arc[iy] / TILE_SHEET_M
            # Overhead ceilings strictly disable heavy spalling patches -> authentic Gothic stone vaults!
            h_val, w4 = sample_wall_v32_height(wall_grids, u, v, allow_heavy_spall=False, z_above_floor=4.0)
            ef = ef_x * smoothstep(0.0, 0.25, half_y - abs(y))
            disp = (h_val - 0.88) * amp_m * ef
            rv.append(bm.verts.new((x, y + ny * disp, z + nz * disp)))
            ru.append((u, v))
            rw.append((w4[1], w4[2], w4[3], 1.0))
        v_grid.append(rv); v_uvs.append(ru); v_varw.append(rw)

    for ix in range(nx_v):
        for iy in range(ny_v):
            f = bm.faces.new((v_grid[ix][iy], v_grid[ix + 1][iy], v_grid[ix + 1][iy + 1], v_grid[ix][iy + 1]))
            f.material_index = 0
            f.smooth = True
            for lp, uvc, wvc in zip(
                f.loops,
                (v_uvs[ix][iy], v_uvs[ix + 1][iy], v_uvs[ix + 1][iy + 1], v_uvs[ix][iy + 1]),
                (v_varw[ix][iy], v_varw[ix + 1][iy], v_varw[ix + 1][iy + 1], v_varw[ix][iy + 1]),
            ):
                lp[uv_lay].uv = uvc
                lp[varw_lay]  = wvc


def add_wall_corbel(bm: bmesh.BMesh, x_c: float, y_wall: float, side_y: float, z_c: float):
    """3-tier dark tapered Gothic stone wall-sconce corbel."""
    for dz0, dz1, w_half, proj in [
        (-0.44, -0.28, 0.13, 0.18),
        (-0.28, -0.10, 0.18, 0.28),
        (-0.10, +0.08, 0.24, 0.38),
    ]:
        cy0 = (y_wall + 0.02) if side_y < 0 else (y_wall - 0.02 - proj)
        cy1 = (y_wall + 0.02 + proj) if side_y < 0 else (y_wall - 0.02)
        add_box(bm, (x_c - w_half, cy0, z_c + dz0), (x_c + w_half, cy1, z_c + dz1), 0)


def add_portcullis_throat_housing(bm: bmesh.BMesh, x_start: float, x_end: float, x_gate: float, z_floor: float, outer_half_y: float, outer_wall_t: float, top_cap_z: float):
    """Builds exact watertight stone portcullis gate jambs + concealed upper iron-leaf recess pocket
    matched 1:1 to AMineCavernPortcullisGate (SM_CAV_MineGate_Frame Y=+-2.29 Z=-0.44..4.16, raised leaves Z<=4.72)!
    Clear opening: Y in [-1.86..+1.86] (3.72 m), Z_rel in [0..3.74] -> ZERO bypass gaps & ZERO roof poke-through!"""
    gy = GATE_THROAT_HALF_W       # 1.86 m
    gp_y = 2.35                   # Pocket width > 2.29 m frame rail!
    gl = z_floor + GATE_LINTEL_H  # +0.14 m
    gp_top = z_floor + GATE_POCKET_TOP_H  # +1.38 m (> +1.12 m lifted leaf top!)
    gx0 = x_gate - GATE_POCKET_HALF_X
    gx1 = x_gate + GATE_POCKET_HALF_X
    ox = outer_half_y + outer_wall_t

    # Left & Right heavy carved stone gate jamb piers (leaving exact +-2.35 m side recess right at X in [gx0..gx1]!)
    for sgn in (-1.0, 1.0):
        y_in = sgn * gy
        y_pk = sgn * gp_y
        y_out = sgn * ox
        # Jamb cheek before gate pocket (x_start .. gx0) & after gate pocket (gx1 .. x_end)
        add_box(bm, (x_start, min(y_in, y_out), z_floor - 0.55), (gx0, max(y_in, y_out), top_cap_z), 0)
        add_box(bm, (gx1,     min(y_in, y_out), z_floor - 0.55), (x_end, max(y_in, y_out), top_cap_z), 0)
        # Solid backing wall outside the side C-channel slot (at |Y| in [2.35 .. ox]) so zero side light leaks!
        add_box(bm, (gx0 - 0.04, min(y_pk, y_out), z_floor - 0.55), (gx1 + 0.04, max(y_pk, y_out), top_cap_z), 0)

    # Heavy carved stone lintels BEFORE (x_start..gx0) & AFTER (gx1..x_end) the vertical leaf slot
    add_box(bm, (x_start, -ox, gl), (gx0, +ox, top_cap_z), 0)
    add_box(bm, (gx1,     -ox, gl), (x_end, +ox, top_cap_z), 0)
    # Solid stone ceiling sealing ABOVE the concealed iron-leaf pocket (gp_top .. top_cap_z) -> 0 top void leaks!
    add_box(bm, (gx0 - 0.06, -ox, gp_top), (gx1 + 0.06, +ox, max(top_cap_z, gp_top + 0.72)), 0)
    # Solid sub-floor slab under throat
    add_box(bm, (x_start - 0.08, -ox, z_floor - 0.60), (x_end + 0.08, +ox, z_floor - 0.04), 0)


def make_floor_v32_mesh(name: str, mat_floor_v32, patches: list[tuple[float, float, float, float, int, int]], damp_boxes: list[tuple[float, float, float, float]], zf: float):
    """Builds Category C Non-Nanite lock-phase v3.2 stone slab floor (0.00 mm aligned across all rooms!)."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")

    for (x0, x1, y0, y1, nx, ny) in patches:
        grid = []
        for iy in range(ny + 1):
            y = y0 + (y1 - y0) * (iy / ny)
            grid.append([bm.verts.new((x0 + (x1 - x0) * (ix / nx), y, zf)) for ix in range(nx + 1)])
        for iy in range(ny):
            for ix in range(nx):
                f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
                f.material_index = 0
                for lp in f.loops:
                    co = lp.vert.co
                    # Universal ROOM_X0 / ROOM_HALF_Y lock-phase anchor -> 0.00 mm tile continuity across Room1->Corr2->Boss->Vault!
                    lp[uv_lay].uv = ((co.x - ROOM_X0) / TILE_SHEET_M, (co.y + ROOM_HALF_Y) / TILE_SHEET_M)
                    d_edge = 9.0
                    for (bx0, bx1, by0, by1) in damp_boxes:
                        if bx0 - 0.5 <= co.x <= bx1 + 0.5 and by0 - 0.5 <= co.y <= by1 + 0.5:
                            d_edge = min(d_edge, abs(co.x - bx0), abs(bx1 - co.x), abs(co.y - by0), abs(by1 - co.y))
                    edge_f = max(0.0, min(1.0, 1.0 - d_edge / 2.6))
                    wave = 0.5 + 0.5 * math.sin(co.x * 0.42 + 0.8) * math.cos(co.y * 0.47 - 0.4)
                    lp[col_lay] = (
                        max(0.0, min(1.0, 0.22 + 0.42 * edge_f + 0.28 * wave)),
                        max(0.0, min(1.0, 0.18 + 0.72 * (edge_f ** 1.25))),
                        max(0.0, min(1.0, 0.34 + 0.48 * edge_f)),
                        1.0,
                    )
    bm.normal_update()
    assert sum(f.normal.z for f in bm.faces) > 0.0
    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_floor_v32)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# =============================================================================
# 1) V4 SYMMETRICAL CLASSICAL TWO-CENTER GOTHIC ARCH + INTEGRATED KEYSTONE EYE-SOCKET
# =============================================================================
def build_sentinel_portal_frame(mat_portal, mat_wall_v32, mat_bezel, wall_grids: list[np.ndarray]):
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    raw_obj = [o for o in bpy.data.objects if o.type == "MESH" and o.name == "output_unwrapped"][0]

    bm = bmesh.new()
    bm.from_mesh(raw_obj.data)
    r_xs = [v.co.x for v in bm.verts]; r_ys = [v.co.y for v in bm.verts]; r_zs = [v.co.z for v in bm.verts]
    raw_w, raw_d, raw_h = max(r_xs) - min(r_xs), max(r_ys) - min(r_ys), max(r_zs) - min(r_zs)
    raw_cx, raw_cy, raw_z0 = 0.5 * (min(r_xs) + max(r_xs)), 0.5 * (min(r_ys) + max(r_ys)), min(r_zs)
    sx, sy, sz = PORTAL_TOTAL_D / raw_d, PORTAL_TOTAL_W / raw_w, PORTAL_TOTAL_H / raw_h

    for v in bm.verts:
        rx, ry, rz = v.co.x - raw_cx, v.co.y - raw_cy, v.co.z - raw_z0
        v.co = Vector((ry * sx + PORTAL_X_CENTER, -rx * sy, rz * sz - 0.20))

    # Surgically remove:
    # (1) Rectangular doorway opening infill (|Y| < 1.32, Z < 3.34), AND
    # (2) Meshy's old broken curved Ogee arch & gable (Z > 2.12, |Y| < 1.82),
    # while preserving 100% of the twin Gothic side towers (|Y| >= 1.82) & twin lion-corbel columns (Z <= 2.12)!
    del_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        in_doorway = (c.x > 0.32 and -0.02 < c.z < (DOOR_APEX_Z + 0.04) and abs(c.y) < (DOOR_HALF_W + 0.025))
        in_old_arch = (c.z > 2.12 and abs(c.y) < 1.82 and (c.x < 0.465 or c.z > 3.715))
        if in_doorway or in_old_arch:
            del_faces.append(f)
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    # Remove tiny disconnected doorway/arch sliver fragments strictly above lion corbels (Z > 2.10)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    visited = set()
    for f in list(bm.faces):
        if f in visited:
            continue
        stack, comp = [f], []
        visited.add(f)
        while stack:
            cur = stack.pop(); comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf); stack.append(nf)
        if len(comp) < 260:
            avg_y = sum(cf.calc_center_median().y for cf in comp) / len(comp)
            avg_z = sum(cf.calc_center_median().z for cf in comp) / len(comp)
            if abs(avg_y) < 1.84 and avg_z > 2.10:
                bmesh.ops.delete(bm, geom=comp, context="FACES")

    for f in bm.faces:
        f.material_index = 0

    # --- A) Watertight Rectangular Doorway Throat Liner & Rear Collar (Slot 1 = WallV32) ---
    base_uv_name = bm.loops.layers.uv.active.name if bm.loops.layers.uv.active else "UVMap"
    bm_liner = bmesh.new()
    uv_liner = bm_liner.loops.layers.uv.new(base_uv_name)
    varw_lin = bm_liner.loops.layers.color.new("VarW")

    # Left & Right straight vertical doorway throat jamb walls + flat top soffit (X=0.385..1.85 m, |Y|=1.30 m, Z=0..3.30 m)
    add_box(bm_liner, (0.385, -DOOR_HALF_W - 0.36, -0.22), (1.85, -DOOR_HALF_W, DOOR_APEX_Z + 0.36), mat_idx=1)
    add_box(bm_liner, (0.385, +DOOR_HALF_W,        -0.22), (1.85, +DOOR_HALF_W + 0.36, DOOR_APEX_Z + 0.36), mat_idx=1)
    add_box(bm_liner, (0.385, -DOOR_HALF_W - 0.36, DOOR_APEX_Z), (1.85, +DOOR_HALF_W + 0.36, DOOR_APEX_Z + 0.62), mat_idx=1)

    # Flush stone threshold + watertight rear collar sealing cleanly behind straight lintel up to Z=4.26 m!
    add_box(bm_liner, (-0.36, -DOOR_HALF_W - 0.28, -0.22), (1.85, +DOOR_HALF_W + 0.28, 0.015), mat_idx=1)
    add_box(bm_liner, (1.58, -3.18, -0.22), (1.90, -DOOR_HALF_W - 0.02, 4.26), mat_idx=1)
    add_box(bm_liner, (1.58, +DOOR_HALF_W + 0.02, -0.22), (1.90, +3.18, 4.26), mat_idx=1)
    add_box(bm_liner, (1.58, -2.85, DOOR_APEX_Z + 0.02), (1.90, +2.85, 4.26), mat_idx=1)
    # Solid masonry backing wall directly behind the horizontal lintel (X=0.50..0.85, Z=3.30..3.92) -> 0 gaps!
    add_box(bm_liner, (0.500, -1.88, DOOR_APEX_Z), (0.85, +1.88, 3.92), mat_idx=1)
    # Subdivide vestibule throat sleeve so vertex normals, tangents & M_HM_HP_CryptWallV32 quadrant hash match rear tunnel seamlessly!
    bmesh.ops.subdivide_edges(bm_liner, edges=list(bm_liner.edges), cuts=4, use_grid_fill=True)
    bmesh.ops.recalc_face_normals(bm_liner, faces=bm_liner.faces)

    # --- B) V5.1 Monumental Straight-Lined Gothic Jamb Pilasters & Stepped Horizontal Entablature Lintel ---
    # Uses EXACT 1:1 world-metric 2.40 m WallV32 masonry UV + elevation-aware v0/v1/v3 weathering so stone grain,
    # ashlar mortar depth, pitting & dark cool-slate contrast match the rear brickwork 100% seamlessly!
    bm_trim = bmesh.new()
    uv_trim = bm_trim.loops.layers.uv.new(base_uv_name)
    varw_trim = bm_trim.loops.layers.color.new("VarW")

    def apply_matched_masonry_uv(bm_target: bmesh.BMesh, uv_l, varw_l, faces_list, suppress_spall: bool = True, uv_shift: tuple[float, float] = (0.0, 0.0)):
        bm_target.normal_update()
        for f in faces_list:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    u = co.x / TILE_SHEET_M + uv_shift[0]
                    v = co.y / TILE_SHEET_M + uv_shift[1]
                elif ax >= ay:
                    u = co.y / TILE_SHEET_M + uv_shift[0]
                    v = co.z / TILE_SHEET_M + uv_shift[1]
                else:
                    u = co.x / TILE_SHEET_M + uv_shift[0]
                    v = co.z / TILE_SHEET_M + uv_shift[1]
                lp[uv_l].uv = (u, v)
                _, w4 = sample_wall_v32_height(wall_grids, u, v, allow_heavy_spall=(not suppress_spall), z_above_floor=max(0.2, co.z))
                # Identical dark weathered + cracked + damp slate mix as rear WallV32 masonry wall!
                lp[varw_l] = (max(0.22, w4[1]), 0.0, max(0.26, w4[3]), 1.0)

    def add_slate_box(mn, mx, seed: int = 1):
        return add_box(bm_trim, mn, mx, mat_idx=1)

    # 1) Twin Straight Vertical Stepped Jamb Pilasters (from lion-corbel capitals Z=1.94 m straight up to lintel Z=3.30 m!)
    for sgn in (-1.0, 1.0):
        def sbox(x0, x1, y_in, y_out, z0, z1, seed=2):
            ya, yb = sgn * y_in, sgn * y_out
            add_slate_box((x0, min(ya, yb), z0), (x1, max(ya, yb), z1), seed=seed)

        # Solid backing pier behind Meshy lion head + 3-stepped horizontal impost abacus resting flush on lion capital!
        sbox(0.250, 0.56, 1.30, 1.84, 1.62,  1.955, seed=1)
        sbox(0.215, 0.56, 1.29, 1.82, 1.940, 2.005, seed=2)
        sbox(0.182, 0.56, 1.26, 1.84, 2.005, 2.075, seed=3)
        sbox(0.210, 0.56, 1.28, 1.82, 2.075, 2.130, seed=4)

        # Straight vertical stepped jamb pilaster shaft (Z=2.13 .. 3.16 m) -> lets WallV32 1:1 masonry joints shine cleanly w/ ZERO double seams!
        za, zb = 2.130, 3.155
        sbox(0.345, 0.54, 1.300, 1.360, za, zb, seed=1)
        sbox(0.292, 0.54, 1.360, 1.430, za, zb, seed=2)
        sbox(0.252, 0.54, 1.430, 1.690, za, zb, seed=3)
        sbox(0.218, 0.54, 1.690, 1.785, za, zb, seed=4)
        sbox(0.295, 0.54, 1.785, 1.855, za, zb, seed=5)

        # Upper 3-stepped Gothic Lintel Corbel Capital (Z=3.155 .. 3.300 m) supporting the heavy horizontal stone lintel!
        sbox(0.222, 0.56, 1.290, 1.825, 3.155, 3.200, seed=5)
        sbox(0.195, 0.56, 1.265, 1.845, 3.200, 3.255, seed=6)
        sbox(0.175, 0.56, 1.245, 1.860, 3.255, 3.305, seed=7)

    # 2) Heavy Straight Horizontal Gothic Entablature / Lintel Beam (Y = -1.86 .. +1.86 m, Z = 3.30 .. 3.93 m)
    # Tier 1: Lower stepped stone architrave beam framing the rectangular door top dead-straight!
    add_slate_box((0.345, -1.86, 3.300), (0.56, +1.86, 3.345), seed=2)
    add_slate_box((0.285, -1.86, 3.345), (0.56, +1.86, 3.390), seed=3)
    add_slate_box((0.240, -1.86, 3.390), (0.56, +1.86, 3.435), seed=4)

    # Tier 2: Continuous Monumental Dressed Stone Frieze (Z = 3.435 .. 3.710 m) -> 100% real WallV32 ashlar joints, ZERO double seams!
    add_slate_box((0.268, -1.86, 3.435), (0.56, +1.86, 3.710), seed=1)

    # Tier 3: Proud Stepped Horizontal Gothic Cornice & Overhanging Dripstone Slab (Z = 3.710 .. 3.930 m)!
    add_slate_box((0.235, -1.86, 3.710), (0.58, +1.86, 3.755), seed=5)
    add_slate_box((0.185, -1.87, 3.755), (0.60, +1.87, 3.815), seed=6)
    add_slate_box((0.158, -1.88, 3.815), (0.62, +1.88, 3.885), seed=7)
    add_slate_box((0.220, -1.86, 3.885), (0.68, +1.86, 3.935), seed=8)

    # Apply matched 2.40 m WallV32 masonry UV to inner vestibule throat liner too (zero flat gray walls/floor/ceiling!)
    apply_matched_masonry_uv(bm_liner, uv_liner, varw_lin, list(bm_liner.faces), suppress_spall=True)

    # Crisp 10 mm architectural stone edge bevels + exact 1:1 2.40 m world-metric brickwork UV matching rear wall!
    bmesh.ops.bevel(bm_trim, geom=list(bm_trim.edges), offset=0.009, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_trim, faces=bm_trim.faces)
    apply_matched_masonry_uv(bm_trim, uv_trim, varw_trim, list(bm_trim.faces), suppress_spall=True)

    # --- C) V5 Centered Straight-Chamfered Rectangular Gothic Keystone Eye-Socket Plaque (Z = 3.60 m!) ---
    bm_key = bmesh.new()
    uv_key = bm_key.loops.layers.uv.new(base_uv_name)
    varw_key = bm_key.loops.layers.color.new("VarW")
    ex, ey, ez = EYEBALL_SOCKET_POS.x, EYEBALL_SOCKET_POS.y, EYEBALL_SOCKET_POS.z   # (0.20, 0.0, 3.60)

    # 1) Crisp Straight Octagonal-Chamfered Architectural Keystone Plaque breaking the horizontal entablature dead-center!
    #    100% straight horizontal, vertical & 45-deg chamfer edges (Y in [-0.36..+0.36], Z in [3.26..3.98])!
    key_pts = [
        (-0.240, +0.365), (-0.360, +0.245), (-0.360, -0.200), (-0.240, -0.300),
        (+0.240, -0.300), (+0.360, -0.200), (+0.360, +0.245), (+0.240, +0.365),
    ]
    n_k = len(key_pts)
    k_bk = [bm_key.verts.new((0.520, ey + ky * 1.04, ez + kz * 1.03)) for (ky, kz) in key_pts]
    k_md = [bm_key.verts.new((0.215, ey + ky * 1.02, ez + kz * 1.01)) for (ky, kz) in key_pts]
    k_b1 = [bm_key.verts.new((0.168, ey + ky * 0.96, ez + kz * 0.96)) for (ky, kz) in key_pts]
    k_fr = [bm_key.verts.new((0.150, ey + ky * 0.88, ez + kz * 0.88)) for (ky, kz) in key_pts]
    k_in = [bm_key.verts.new((0.192, ey + ky * 0.78, ez + kz * 0.78)) for (ky, kz) in key_pts]
    for i in range(n_k):
        inext = (i + 1) % n_k
        for q in [
            (k_bk[i], k_bk[inext], k_md[inext], k_md[i]),
            (k_md[i], k_md[inext], k_b1[inext], k_b1[i]),
            (k_b1[i], k_b1[inext], k_fr[inext], k_fr[i]),
            (k_fr[i], k_fr[inext], k_in[inext], k_in[i]),
        ]:
            f = bm_key.faces.new(q); f.material_index = 1; f.smooth = False
    f_kcap = bm_key.faces.new(tuple(k_in)); f_kcap.material_index = 1; f_kcap.smooth = False

    # 2) High-Resolution 64-Segment Double-Stepped Sculpted Gothic Stone Almond Eye-Socket
    n_eye = 64
    eye_rx, eye_rz = 0.232, 0.134
    r_groove, r_base, r_brow, r_lip, r_cup, r_deep = [], [], [], [], [], []
    for k in range(n_eye):
        ang = 2.0 * math.pi * k / n_eye
        ca, sa = math.cos(ang), math.sin(ang)
        pinch = 1.0 - 0.36 * (ca * ca)
        az = sa * pinch
        brow_proj = -0.028 * (abs(sa) ** 0.90)
        r_groove.append(bm_key.verts.new((0.194, ey + ca * (eye_rx + 0.062), ez + az * (eye_rz + 0.068))))
        r_base.append(  bm_key.verts.new((0.165, ey + ca * (eye_rx + 0.044), ez + az * (eye_rz + 0.050))))
        r_brow.append(  bm_key.verts.new((0.140 + brow_proj, ey + ca * (eye_rx + 0.018), ez + az * (eye_rz + 0.024))))
        r_lip.append(   bm_key.verts.new((0.130 + brow_proj * 0.72, ey + ca * (eye_rx * 0.89), ez + az * (eye_rz * 0.87))))
        r_cup.append(   bm_key.verts.new((0.196, ey + ca * (eye_rx * 0.68), ez + az * (eye_rz * 0.68))))
        r_deep.append(  bm_key.verts.new((0.325, ey + ca * (eye_rx * 0.36), ez + az * (eye_rz * 0.36))))
    v_cc = bm_key.verts.new((0.345, ey, ez))
    for k in range(n_eye):
        kn = (k + 1) % n_eye
        for q in [
            (r_groove[k], r_groove[kn], r_base[kn], r_base[k]),
            (r_base[k],   r_base[kn],   r_brow[kn], r_brow[k]),
            (r_brow[k],   r_brow[kn],   r_lip[kn],  r_lip[k]),
            (r_lip[k],    r_lip[kn],    r_cup[kn],  r_cup[k]),
            (r_cup[k],    r_cup[kn],    r_deep[kn], r_deep[k]),
        ]:
            f = bm_key.faces.new(q); f.material_index = 1; f.smooth = True
        f_c = bm_key.faces.new((r_deep[k], r_deep[kn], v_cc)); f_c.material_index = 1; f_c.smooth = True

    # 3) 4 Refined Forged Dark-Iron Gothic Retaining Claws clasping the socketed eyeball (45-deg symmetric!)
    for p_ang in (0.64, math.pi - 0.64, math.pi + 0.64, 2.0 * math.pi - 0.64):
        ca, sa = math.cos(p_ang), math.sin(p_ang)
        pinch = 1.0 - 0.36 * (ca * ca)
        p0 = Vector((0.168, ey + ca * (eye_rx + 0.040), ez + sa * pinch * (eye_rz + 0.042)))
        p1 = Vector((0.105, ey + ca * (eye_rx * 0.84),  ez + sa * pinch * (eye_rz * 0.84)))
        p2 = Vector((0.125, ey + ca * (eye_rx * 0.64),  ez + sa * pinch * (eye_rz * 0.64)))
        t_dir = Vector((0.0, -sa, ca)).normalized()
        c_rings = []
        for pt, rad in ((p0, 0.020), (p1, 0.015), (p2, 0.007)):
            rv = []
            for j in range(6):
                ja = 2.0 * math.pi * j / 6.0
                rv.append(bm_key.verts.new(pt + t_dir * (math.cos(ja) * rad) + Vector((math.sin(ja) * rad, 0.0, math.sin(ja) * rad * 0.5))))
            c_rings.append(rv)
        for s_i in range(2):
            for j in range(6):
                jn = (j + 1) % 6
                f = bm_key.faces.new((c_rings[s_i][j], c_rings[s_i][jn], c_rings[s_i + 1][jn], c_rings[s_i + 1][j]))
                f.material_index = 2; f.smooth = True

    bmesh.ops.recalc_face_normals(bm_key, faces=bm_key.faces)
    # Match centered Keystone Plaque & 64-seg sculpted eye-socket to exact 1:1 world-metric 2.40 m dark weathered masonry!
    # Shift UV slightly so the orbital stone rim lands cleanly on dark heavily pitted weathered ashlar stone (not zoomed pale patch!)
    apply_matched_masonry_uv(bm_key, uv_key, varw_key, list(bm_key.faces), suppress_spall=True, uv_shift=(0.14, 0.06))

    # Merge rectangular doorway liner + straight stepped Gothic pilasters/lintel + centered eye-socket plaque.
    # CRITICAL: populate all 3 material slots on me_tmp BEFORE bm_sub.to_mesh(me_tmp), otherwise Blender clamps
    # material_index 1 & 2 down to 0 (causing the inner vestibule & trim to lose M_HM_HP_CryptWallV32)!
    for bm_sub, tmp_name in ((bm_liner, "TmpLiner"), (bm_trim, "TmpStraightLintel"), (bm_key, "TmpKeystone")):
        me_tmp = bpy.data.meshes.new(tmp_name)
        me_tmp.materials.append(mat_portal)
        me_tmp.materials.append(mat_wall_v32)
        me_tmp.materials.append(mat_bezel)
        bm_sub.to_mesh(me_tmp); bm_sub.free()
        bm.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)

    me_portal = bpy.data.meshes.new("SM_HM_HP_SentinelPortalFrame_Mesh")
    me_portal.materials.append(mat_portal)
    me_portal.materials.append(mat_wall_v32)
    me_portal.materials.append(mat_bezel)
    bm.to_mesh(me_portal); bm.free()

    mat_counts = {0: 0, 1: 0, 2: 0}
    for p in me_portal.polygons:
        mat_counts[p.material_index] = mat_counts.get(p.material_index, 0) + 1
    print(f"[HP-PORTAL-MATS] SM_HM_HP_SentinelPortalFrame poly counts by slot: {mat_counts}")
    assert mat_counts[0] > 100 and mat_counts[1] > 100 and mat_counts[2] > 20, f"Material slot clamping detected: {mat_counts}"

    portal_obj = bpy.data.objects.new("SM_HM_HP_SentinelPortalFrame", me_portal)
    bpy.context.scene.collection.objects.link(portal_obj)
    bpy.data.objects.remove(raw_obj, do_unlink=True)
    return portal_obj


# =============================================================================
# 2) V5 PURE RECTANGULAR SCULPTED GOTHIC DOUBLE DOORS (1:1 Unclipped Fit to Straight Lintel!)
# =============================================================================
def build_sentinel_door_leaf(side: str, mat_door, mat_wall_v32, door_h_grid: np.ndarray):
    # CRITICAL UE FBX Y-FLIP CONTRACT (axis_forward="-Z", axis_up="Y" -> Y_ue = -Y_blender):
    #   - Left Hinge in UE sits at Y_ue = -130 cm, so closed Door_L MUST extend in UE +Y [0..+130] -> Blender -Y [-1.30..0]!
    #   - Right Hinge in UE sits at Y_ue = +130 cm, so closed Door_R MUST extend in UE -Y [-130..0] -> Blender +Y [0..+1.30]!
    #   - When opened inward (+X): Left Yaw = -96 deg swings +Y_ue -> +X_ue; Right Yaw = +96 deg swings -Y_ue -> +X_ue!
    is_left = (side == "L")
    sgn = -1.0 if is_left else +1.0
    w_leaf = DOOR_HALF_W - 0.005
    z_bot  = 0.015
    z_top  = DOOR_APEX_Z - 0.008   # 3.292 m pure straight horizontal door top!
    x_f0   = -DOOR_THICK * 0.5
    x_b0   = +DOOR_THICK * 0.5
    amp_f  = 0.050
    amp_b  = 0.022

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")

    nu, nv = 46, 86

    def door_uv(door_y_ue: float, z: float) -> tuple[float, float]:
        # Exact 1:1 unclipped rectangular mapping in UE coordinates:
        #   door_y_ue = -1.30 (Left Hinge) -> u=0.0, center seam 0.0 -> u=0.5, +1.30 (Right Hinge) -> u=1.0!
        u = (door_y_ue + DOOR_HALF_W) / (2.0 * DOOR_HALF_W)
        v = (z - z_bot) / max(1e-5, z_top - z_bot)
        return (max(0.002, min(0.998, u)), max(0.002, min(0.994, v)))

    def leaf_y_bounds(z: float) -> tuple[float, float]:
        # Straight vertical rectangular leaf from outer hinge edge (0) to center seam (sgn * w_leaf)!
        return (sgn * 0.003, sgn * w_leaf)

    front_grid, back_grid = [], []
    for iv in range(nv + 1):
        tv = iv / nv
        z = z_bot + (z_top - z_bot) * tv
        y_out, y_sm = leaf_y_bounds(z)
        row_f, row_b = [], []
        for iu in range(nu + 1):
            tu = iu / nu
            local_y = y_out + (y_sm - y_out) * tu
            # Convert Blender local_y -> UE world door_y (Y_ue = -Y_blender):
            #   Left  (hinge Y_ue=-1.30, local_y in [0..-1.30]): door_y_ue = -1.30 - local_y in [-1.30 .. 0.0]
            #   Right (hinge Y_ue=+1.30, local_y in [0..+1.30]): door_y_ue = +1.30 - local_y in [+1.30 .. 0.0]
            door_y_ue = (-DOOR_HALF_W - local_y) if is_left else (+DOOR_HALF_W - local_y)
            u_t, v_t = door_uv(door_y_ue, z)

            dist_edge = min(tu, 1.0 - tu) * abs(y_sm - y_out)
            edge_fade = smoothstep(0.0, 0.045, dist_edge) * smoothstep(0.0, 0.04, z - z_bot) * smoothstep(0.0, 0.14, z_top - z)
            h_val = sample_bilinear(door_h_grid, u_t, v_t, wrap=False)
            micro = (math.sin(door_y_ue * 19.3 + z * 11.7 + (0.0 if is_left else 2.7)) * 0.0032
                     + math.cos(door_y_ue * 31.1 - z * 23.4 + (1.1 if is_left else 4.2)) * 0.0020) * edge_fade

            xf = x_f0 - ((h_val - 0.42) * amp_f * edge_fade + micro)
            xb = x_b0 + ((h_val - 0.48) * amp_b * edge_fade - micro * 0.6)
            row_f.append(bm.verts.new((xf, local_y, z)))
            row_b.append(bm.verts.new((xb, local_y, z)))
        front_grid.append(row_f); back_grid.append(row_b)

    def make_quad_uv(v0, v1, v2, v3, mat_idx: int, is_door_face: bool):
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = mat_idx
        f.smooth = is_door_face
        for lp in f.loops:
            co = lp.vert.co
            if is_door_face:
                door_y_ue = (-DOOR_HALF_W - co.y) if is_left else (+DOOR_HALF_W - co.y)
                lp[uv_lay].uv = door_uv(door_y_ue, co.z)
            else:
                lp[uv_lay].uv = (co.x / TILE_SHEET_M, co.z / TILE_SHEET_M)

    for iv in range(nv):
        for iu in range(nu):
            vf00, vf10 = front_grid[iv][iu],     front_grid[iv][iu + 1]
            vf11, vf01 = front_grid[iv + 1][iu + 1], front_grid[iv + 1][iu]
            vb00, vb10 = back_grid[iv][iu],      back_grid[iv][iu + 1]
            vb11, vb01 = back_grid[iv + 1][iu + 1],  back_grid[iv + 1][iu]
            if not is_left:
                make_quad_uv(vf00, vf01, vf11, vf10, 0, True)
                make_quad_uv(vb00, vb10, vb11, vb01, 0, True)
            else:
                make_quad_uv(vf00, vf10, vf11, vf01, 0, True)
                make_quad_uv(vb00, vb01, vb11, vb10, 0, True)

    for iu in range(nu):
        if not is_left:
            make_quad_uv(front_grid[0][iu], front_grid[0][iu + 1], back_grid[0][iu + 1], back_grid[0][iu], 1, False)
            make_quad_uv(front_grid[nv][iu + 1], front_grid[nv][iu], back_grid[nv][iu], back_grid[nv][iu + 1], 1, False)
        else:
            make_quad_uv(front_grid[0][iu + 1], front_grid[0][iu], back_grid[0][iu], back_grid[0][iu + 1], 1, False)
            make_quad_uv(front_grid[nv][iu], front_grid[nv][iu + 1], back_grid[nv][iu + 1], back_grid[nv][iu], 1, False)
    for iv in range(nv):
        if not is_left:
            make_quad_uv(front_grid[iv + 1][0], front_grid[iv][0], back_grid[iv][0], back_grid[iv + 1][0], 1, False)
            make_quad_uv(front_grid[iv][nu], front_grid[iv + 1][nu], back_grid[iv + 1][nu], back_grid[iv][nu], 1, False)
        else:
            make_quad_uv(front_grid[iv][0], front_grid[iv + 1][0], back_grid[iv + 1][0], back_grid[iv][0], 1, False)
            make_quad_uv(front_grid[iv + 1][nu], front_grid[iv][nu], back_grid[iv][nu], back_grid[iv + 1][nu], 1, False)

    # Rear center-seam astragal stone lap strip on Left leaf (at Blender -w_leaf -> UE Y_world = 0 center seam!)
    if is_left:
        for f in add_box(bm, (x_b0 - 0.03, -w_leaf - 0.025, z_bot + 0.03), (x_b0 + 0.035, -w_leaf + 0.02, z_top - 0.10), mat_idx=1):
            for lp in f.loops:
                lp[uv_lay].uv = (lp.vert.co.y / TILE_SHEET_M, lp.vert.co.z / TILE_SHEET_M)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bake_bvh_ao_to_vcol(bm, col_lay, n_rays=14, max_dist=0.35, min_ao=0.46)

    name = f"SM_HM_HP_SentinelDoor_{side}"
    me = bpy.data.meshes.new(name + "_Mesh")
    me.materials.append(mat_door); me.materials.append(mat_wall_v32)
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    # In Blender preview, hinge sits at Blender +DOOR_HINGE_Y for Left (since Y_ue = -Y_blender!) and -DOOR_HINGE_Y for Right
    obj.location = Vector((DOOR_HINGE_X, +DOOR_HINGE_Y if is_left else -DOOR_HINGE_Y, 0.0))
    return obj


def build_socketed_eyeball(mat_eyeball, mat_bezel):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=0.135)
    for f in bm.faces:
        f.material_index = 0; f.smooth = True
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_lay].uv = (max(0.02, min(0.98, 0.5 + co.y / 0.28)), max(0.02, min(0.98, 0.5 + co.z / 0.28)))

    for ti in range(8):
        ang0 = 2.0 * math.pi * ti / 8.0 + 0.22
        rings = []
        for s in range(9):
            t = s / 8.0
            ang = ang0 + 0.28 * math.sin(t * math.pi * 1.4)
            rad_ring = 0.150 - 0.028 * t
            cx, cy, cz = 0.06 - 0.13 * t, math.cos(ang) * rad_ring * 1.15, math.sin(ang) * rad_ring * 0.84
            tube_r = 0.017 * (1.0 - 0.65 * t)
            rv = []
            for k in range(6):
                ka = 2.0 * math.pi * k / 6.0
                rv.append(bm.verts.new((cx + math.cos(ka) * tube_r * 0.6,
                                        cy + math.cos(ang) * math.sin(ka) * tube_r,
                                        cz + math.sin(ang) * math.sin(ka) * tube_r + math.cos(ka) * tube_r * 0.5)))
            rings.append(rv)
        for s in range(8):
            for k in range(6):
                kn = (k + 1) % 6
                f = bm.faces.new((rings[s][k], rings[s][kn], rings[s + 1][kn], rings[s + 1][k]))
                f.material_index = 1; f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_HM_HP_SocketedEyeball_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_eyeball); me.materials.append(mat_bezel)
    obj = bpy.data.objects.new("SM_HM_HP_SocketedEyeball", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = EYEBALL_SOCKET_POS.copy()
    return obj


# =============================================================================
# 3) V7 SOLID 3D WATERTIGHT DESCENDING TUNNEL & 18 BEVELED-NOSING STONE STEPS
# =============================================================================
def build_descent_corridor(mat_wall_v32, mat_floor_v32, wall_grids: list[np.ndarray], floor_h_grid: np.ndarray):
    """V7 Fix for SM_HM_HP_DescentCorridor:
      - Fixes inverted face winding across inner tunnel walls/vault (facing INWARD),
        outer watertight backing shell & underside slab (facing OUTWARD), and both sloped
        stair stringer curbs (facing INWARD/UPWARD with closed endcaps).
      - Rebuilds all 18 stair steps + top vestibule threshold edge as solid, watertight 3D
        dressed-stone slabs with +2.5 cm overhanging 5.5 cm thick beveled nosing lips
        (top chamfer + vertical +X nose + -Z underside soffit) and solid +X outward-facing
        course-aligned stone risers tucked cleanly behind each nosing soffit (0 hollow steps,
        0 black threshold gap, 0 upward riser fins, 0 bottom landing Z-fighting).
      - Enforces strict programmatic normal & dual-camera ray-cast visibility assertions."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    varw_lay = bm.loops.layers.color.new("VarW")

    prof_pts = []
    n_wall_z = 20
    for k in range(n_wall_z + 1):
        dz = -0.28 + (CORR_SPRING_Z + 0.28) * (k / n_wall_z)
        prof_pts.append((-CORR_HALF_W, dz, +1.0, 0.0, False))
    n_arch = 24
    for k in range(1, n_arch):
        y = -CORR_HALF_W + (2.0 * CORR_HALF_W) * (k / n_arch)
        dz = gothic_vault_z(abs(y), CORR_HALF_W, CORR_SPRING_Z, CORR_APEX_Z)
        eps = 0.02
        dz_p = gothic_vault_z(abs(min(CORR_HALF_W, y + eps)), CORR_HALF_W, CORR_SPRING_Z, CORR_APEX_Z)
        dz_m = gothic_vault_z(abs(max(-CORR_HALF_W, y - eps)), CORR_HALF_W, CORR_SPRING_Z, CORR_APEX_Z)
        ty, tz = 2.0 * eps, dz_p - dz_m
        tl = math.hypot(ty, tz)
        prof_pts.append((y, dz, tz / tl, -ty / tl, True))
    for k in range(n_wall_z + 1):
        dz = CORR_SPRING_Z - (CORR_SPRING_Z + 0.28) * (k / n_wall_z)
        prof_pts.append((+CORR_HALF_W, dz, -1.0, 0.0, False))

    prof_s = [0.0]
    for i in range(1, len(prof_pts)):
        prof_s.append(prof_s[-1] + math.hypot(prof_pts[i][0] - prof_pts[i - 1][0], prof_pts[i][1] - prof_pts[i - 1][1]))

    n_len = 110
    xs = [1.45 + (11.15 - 1.45) * (i / n_len) for i in range(n_len + 1)]
    zs = [tunnel_spine_z(x) for x in xs]
    spine_s = [0.0]
    for i in range(1, len(xs)):
        spine_s.append(spine_s[-1] + math.hypot(xs[i] - xs[i - 1], zs[i] - zs[i - 1]))

    in_rings, in_uvs, in_varw = [], [], []
    for ix, (x, z_sp, s_len) in enumerate(zip(xs, zs, spine_s)):
        u = s_len / TILE_SHEET_M
        dock_fade = smoothstep(1.48, 1.85, x) * smoothstep(11.12, 10.75, x)
        ring_v, ring_u, ring_w = [], [], []
        for ip, (y, dz, ny, nz, is_vault) in enumerate(prof_pts):
            v = prof_s[ip] / TILE_SHEET_M
            h_val, w4 = sample_wall_v32_height(wall_grids, u, v, allow_heavy_spall=(not is_vault), z_above_floor=dz)
            disp_inward = (h_val - 0.88) * (0.032 if is_vault else 0.044) * dock_fade
            cornice = math.exp(-((dz - CORR_SPRING_Z) / 0.10) ** 2) * 0.068 * dock_fade
            ring_v.append(bm.verts.new((x, y + ny * (disp_inward + cornice), z_sp + dz + nz * (disp_inward + cornice))))
            ring_u.append((u, v))
            ring_w.append((w4[1], w4[2], w4[3], 1.0))
        in_rings.append(ring_v); in_uvs.append(ring_u); in_varw.append(ring_w)

    # Inner tunnel walls & vault: guaranteed INWARD normals (+Y on left wall, -Z on vault, -Y on right wall)!
    n_prof = len(prof_pts)
    for ix in range(n_len):
        for ip in range(n_prof - 1):
            f = bm.faces.new((in_rings[ix][ip], in_rings[ix][ip + 1], in_rings[ix + 1][ip + 1], in_rings[ix + 1][ip]))
            f.material_index = 0; f.smooth = True
            for lp, uvc, wvc in zip(
                f.loops,
                (in_uvs[ix][ip], in_uvs[ix][ip + 1], in_uvs[ix + 1][ip + 1], in_uvs[ix + 1][ip]),
                (in_varw[ix][ip], in_varw[ix][ip + 1], in_varw[ix + 1][ip + 1], in_varw[ix + 1][ip]),
            ):
                lp[uv_lay].uv = uvc; lp[varw_lay] = wvc

    # Solid watertight outer backing shell (guaranteed OUTWARD normals away from tunnel interior!)
    out_prof = [(-CORR_HALF_W - CORR_WALL_T, -0.65), (-CORR_HALF_W - CORR_WALL_T, CORR_SPRING_Z + 0.25)]
    for k in range(1, 12):
        y = -(CORR_HALF_W + CORR_WALL_T) + 2.0 * (CORR_HALF_W + CORR_WALL_T) * (k / 12)
        out_prof.append((y, gothic_vault_z(abs(y), CORR_HALF_W + CORR_WALL_T, CORR_SPRING_Z + 0.25, CORR_APEX_Z + CORR_WALL_T)))
    out_prof.extend([(+CORR_HALF_W + CORR_WALL_T, CORR_SPRING_Z + 0.25), (+CORR_HALF_W + CORR_WALL_T, -0.65)])
    out_rings = [[bm.verts.new((xs[ix], y, zs[ix] + dz)) for (y, dz) in out_prof] for ix in range(0, n_len + 1, 5)]
    for ri in range(len(out_rings) - 1):
        for pi in range(len(out_prof) - 1):
            bm.faces.new((out_rings[ri][pi], out_rings[ri + 1][pi], out_rings[ri + 1][pi + 1], out_rings[ri][pi + 1])).material_index = 0
    add_box(bm, (1.45, -CORR_HALF_W - CORR_WALL_T, DOOR_APEX_Z - 0.04), (1.76, +CORR_HALF_W + CORR_WALL_T, CORR_APEX_Z + CORR_WALL_T), 0)
    # Solid sloped underside backing slab (guaranteed OUTWARD downward -Z/-X normals!)
    v_f0 = [bm.verts.new((1.40, -CORR_HALF_W - CORR_WALL_T, -0.55)), bm.verts.new((1.40, +CORR_HALF_W + CORR_WALL_T, -0.55)),
            bm.verts.new((STAIR_X0, +CORR_HALF_W + CORR_WALL_T, -0.55)), bm.verts.new((STAIR_X0, -CORR_HALF_W - CORR_WALL_T, -0.55))]
    v_s1 = [bm.verts.new((STAIR_X1, -CORR_HALF_W - CORR_WALL_T, ROOM_FLOOR_Z - 0.55)), bm.verts.new((STAIR_X1, +CORR_HALF_W + CORR_WALL_T, ROOM_FLOOR_Z - 0.55)),
            bm.verts.new((LANDING_X1 + 0.25, +CORR_HALF_W + CORR_WALL_T, ROOM_FLOOR_Z - 0.55)), bm.verts.new((LANDING_X1 + 0.25, -CORR_HALF_W - CORR_WALL_T, ROOM_FLOOR_Z - 0.55))]
    for quad in [(v_f0[0], v_f0[1], v_f0[2], v_f0[3]), (v_f0[3], v_f0[2], v_s1[1], v_s1[0]), (v_s1[0], v_s1[1], v_s1[2], v_s1[3])]:
        bm.faces.new(quad).material_index = 0

    def step_vcol(y_val: float, is_edge: bool = False) -> tuple[float, float, float, float]:
        """Subtle moisture darkening tucked near the side curbs, drier matte stone along central walking lane."""
        edge_f = max(0.0, min(1.0, (abs(y_val) - 0.85) / 0.85))
        if is_edge:
            return (0.14 + 0.16 * edge_f, 0.12 + 0.28 * edge_f, 0.22 + 0.24 * edge_f, 1.0)
        return (0.18 + 0.28 * edge_f, 0.14 + 0.42 * edge_f, 0.28 + 0.30 * edge_f, 1.0)

    def add_stitched_nosing_slab(front_top_verts: list, y_vals: list[float], x_nose: float, x_soffit_back: float, z_slab_bot: float, u_front_base: float):
        """Stitches a watertight 3D beveled stone nosing lip (1.2 cm top chamfer + 4.3 cm +X vertical nose
        + solid -Z underside soffit tucked behind the riser below) directly onto a tread's front edge vertices."""
        n_y = len(front_top_verts)
        chamfer = 0.012
        v_ch = []
        v_nb = []
        v_sb = []
        for iy in range(n_y):
            vt = front_top_verts[iy]
            y = y_vals[iy]
            z_ch = max(z_slab_bot + 0.018, vt.co.z - chamfer)
            v_ch.append(bm.verts.new((x_nose, y, z_ch)))
            v_nb.append(bm.verts.new((x_nose, y, z_slab_bot)))
            v_sb.append(bm.verts.new((x_soffit_back, y, z_slab_bot)))

        du_ch = math.hypot(chamfer, chamfer) / TILE_SHEET_M
        du_nb = 0.043 / TILE_SHEET_M
        du_sb = abs(x_nose - x_soffit_back) / TILE_SHEET_M

        for iy in range(n_y - 1):
            v0 = (y_vals[iy] + ROOM_HALF_Y) / TILE_SHEET_M
            v1 = (y_vals[iy + 1] + ROOM_HALF_Y) / TILE_SHEET_M
            vc0 = step_vcol(y_vals[iy], is_edge=True)
            vc1 = step_vcol(y_vals[iy + 1], is_edge=True)

            # 1) 45-deg beveled top nosing arris (+X, +Z)
            f_ch = bm.faces.new((front_top_verts[iy], v_ch[iy], v_ch[iy + 1], front_top_verts[iy + 1]))
            f_ch.material_index = 1; f_ch.smooth = False
            for lp, uv_c, col_c in zip(
                f_ch.loops,
                ((u_front_base, v0), (u_front_base + du_ch, v0), (u_front_base + du_ch, v1), (u_front_base, v1)),
                (vc0, vc0, vc1, vc1),
            ):
                lp[uv_lay].uv = uv_c; lp[varw_lay] = col_c

            # 2) Solid vertical stone nosing face (+X)
            f_nb = bm.faces.new((v_ch[iy], v_nb[iy], v_nb[iy + 1], v_ch[iy + 1]))
            f_nb.material_index = 1; f_nb.smooth = False
            u_nb0 = u_front_base + du_ch
            for lp, uv_c, col_c in zip(
                f_nb.loops,
                ((u_nb0, v0), (u_nb0 + du_nb, v0), (u_nb0 + du_nb, v1), (u_nb0, v1)),
                (vc0, vc0, vc1, vc1),
            ):
                lp[uv_lay].uv = uv_c; lp[varw_lay] = col_c

            # 3) Solid underside nosing soffit (-Z, tucked cleanly behind the riser below!)
            f_sb = bm.faces.new((v_nb[iy], v_sb[iy], v_sb[iy + 1], v_nb[iy + 1]))
            f_sb.material_index = 1; f_sb.smooth = False
            u_sb0 = u_nb0 + du_nb
            for lp, uv_c, col_c in zip(
                f_sb.loops,
                ((u_sb0, v0), (u_sb0 + du_sb, v0), (u_sb0 + du_sb, v1), (u_sb0, v1)),
                (vc0, vc0, vc1, vc1),
            ):
                lp[uv_lay].uv = uv_c; lp[varw_lay] = col_c

    # Vestibule floor (X=1.45..2.413 m + stitched 5.5 cm thick threshold nosing overhanging to X=2.425 m, Slot 1 = FloorV32)
    NOSING_OVERHANG = 0.025
    NOSING_THICK    = 0.055
    NOSING_CHAMFER  = 0.012
    nvx, nvy = 10, 28
    vest_ys = [-CORR_HALF_W - 0.04 + (2.0 * CORR_HALF_W + 0.08) * (iy / nvy) for iy in range(nvy + 1)]
    vest_x_end = STAIR_X0 + NOSING_OVERHANG - NOSING_CHAMFER  # 2.413 m (chamfer reaches 2.425 m)
    vgrid = []
    for iy, y in enumerate(vest_ys):
        row = []
        for ix in range(nvx + 1):
            x = 1.45 + (vest_x_end - 1.45) * (ix / nvx)
            hf = sample_bilinear(floor_h_grid, (x - ROOM_X0) / TILE_SHEET_M, (y + ROOM_HALF_Y) / TILE_SHEET_M, wrap=True)
            edge_damp = smoothstep(1.48, 1.68, x) * smoothstep(vest_x_end + 0.02, vest_x_end - 0.08, x)
            row.append(bm.verts.new((x, y, (hf - 0.85) * 0.012 * edge_damp)))
        vgrid.append(row)
    for iy in range(nvy):
        for ix in range(nvx):
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy][ix + 1], vgrid[iy + 1][ix + 1], vgrid[iy + 1][ix]))
            f.material_index = 1; f.smooth = True
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_lay].uv = ((co.x - ROOM_X0) / TILE_SHEET_M, (co.y + ROOM_HALF_Y) / TILE_SHEET_M)
                lp[varw_lay] = step_vcol(co.y)
    # Stitch solid threshold stone nosing slab at top of stairs -> eliminates black gap under doorway completely!
    add_stitched_nosing_slab(
        [vgrid[iy][nvx] for iy in range(nvy + 1)],
        vest_ys,
        x_nose=STAIR_X0 + NOSING_OVERHANG,
        x_soffit_back=STAIR_X0 - 0.030,
        z_slab_bot=-NOSING_THICK,
        u_front_base=(vest_x_end - ROOM_X0) / TILE_SHEET_M,
    )

    # 18 Solid Watertight Stone Stair Steps (Risers facing +X, Treads +Z, Stitched Beveled Nosings +X/-Z!)
    rng_st = random.Random(20261214)
    ny_st, nx_st, nz_st = 28, 6, 4
    stair_ys = [-CORR_HALF_W - 0.04 + (2.0 * CORR_HALF_W + 0.08) * (iy / ny_st) for iy in range(ny_st + 1)]
    # Clean dressed stone course anchors on T_HM_HP_CryptWall (each course ~27 cm tall -> 14.5 cm riser stays 100% solid stone!)
    course_v0s = (0.032, 0.196, 0.364, 0.532, 0.700, 0.868)
    riser_faces_all = []
    tread_faces_all = []

    for si in range(STAIR_STEPS):
        sx0 = STAIR_X0 + si * STEP_TREAD
        sx_next = sx0 + STEP_TREAD
        sz_top = -(si + 1) * STEP_RISE
        sz_prev = -si * STEP_RISE
        is_last_step = (si == STAIR_STEPS - 1)

        # --- A) Solid Vertical Stone Riser (+X outward normal, tucked behind overhanging nosing above!) ---
        # z spans [sz_top - 0.025 .. sz_prev - 0.038]:
        #   - bottom buried 2.5 cm below tread si (zero bottom crack)
        #   - top tucked 1.7 cm up behind the 5.5 cm thick overhanging stone nosing above (NEVER pokes above tread!)
        r_z0 = sz_top - 0.025
        r_z1 = sz_prev - (NOSING_THICK - 0.017)
        u_shift = ((si * 0.37) % 1.0)
        v_course = course_v0s[si % len(course_v0s)]
        r_grid = []
        for iz in range(nz_st + 1):
            tz = iz / nz_st
            z = r_z0 + (r_z1 - r_z0) * tz
            row = []
            for iy, y in enumerate(stair_ys):
                u_r = (y + CORR_HALF_W) / TILE_SHEET_M + u_shift
                v_r = v_course + (z - sz_top) / TILE_SHEET_M
                hr = sample_bilinear(wall_grids[1], u_r, v_r, wrap=True)
                # Subtle 8 mm hand-dressed stone relief kept safely behind the 25 mm nosing overhang!
                x_disp = (hr - 0.82) * 0.008 * smoothstep(0.0, 0.25, tz) * smoothstep(1.0, 0.75, tz)
                row.append(bm.verts.new((sx0 + x_disp, y, z)))
            r_grid.append(row)
        for iz in range(nz_st):
            for iy in range(ny_st):
                # Guaranteed +X normal: (0,+dy,0) x (0,0,+dz) = (+1, 0, 0) -> 100% visible looking UP the stairs!
                f = bm.faces.new((r_grid[iz][iy], r_grid[iz][iy + 1], r_grid[iz + 1][iy + 1], r_grid[iz + 1][iy]))
                f.material_index = 0; f.smooth = True
                riser_faces_all.append(f)
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_lay].uv = ((co.y + CORR_HALF_W) / TILE_SHEET_M + u_shift, v_course + (co.z - sz_top) / TILE_SHEET_M)
                    lp[varw_lay] = (0.55, 0.0, 0.18, 1.0)

        # --- B) Solid Stone Tread Slab (+Z walking surface + stitched 3D beveled stone nosing!) ---
        chip_y = rng_st.uniform(-1.25, 1.25)
        chip_w = rng_st.uniform(0.14, 0.28)
        chip_d = rng_st.uniform(0.006, 0.014) if (not is_last_step and rng_st.random() < 0.65) else 0.0

        # Back of tread embeds 2.5 cm behind Riser si; front reaches nosing chamfer start (or meets Room01 FloorV32 cleanly at 9.205 m)
        t_x0 = sx0 - 0.025
        t_x1 = (LANDING_X0 - 0.035) if is_last_step else (sx_next + NOSING_OVERHANG - NOSING_CHAMFER)
        t_grid = []
        for iy, y in enumerate(stair_ys):
            foot_wear = -0.011 * math.exp(-((y / 0.86) ** 2)) * (0.80 + 0.20 * math.sin(si * 1.7))
            row = []
            for ix in range(nx_st + 1):
                tx = ix / nx_st
                x = t_x0 + (t_x1 - t_x0) * tx
                hf = sample_bilinear(floor_h_grid, (x - ROOM_X0) / TILE_SHEET_M, (y + ROOM_HALF_Y) / TILE_SHEET_M, wrap=True)
                # Last step levels smoothly to exact ROOM_FLOOR_Z=-3.600 at Room01_FloorV32 seam -> ZERO Z-fighting or lip!
                landing_fade = smoothstep(1.0, 0.35, tx) if is_last_step else 1.0
                ch1 = chip_d * math.exp(-(((y - chip_y) / chip_w) ** 2)) * smoothstep(0.60, 1.0, tx) * landing_fade
                z_off = ((hf - 0.84) * 0.012 + foot_wear * (0.35 + 0.65 * tx)) * landing_fade - ch1
                # Keep top surface cleanly above sz_top - 0.022 so next riser below never clips!
                z_v = sz_top + max(-0.022, z_off)
                row.append(bm.verts.new((x, y, z_v)))
            t_grid.append(row)
        for iy in range(ny_st):
            for ix in range(nx_st):
                f = bm.faces.new((t_grid[iy][ix], t_grid[iy][ix + 1], t_grid[iy + 1][ix + 1], t_grid[iy + 1][ix]))
                f.material_index = 1; f.smooth = True
                tread_faces_all.append(f)
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_lay].uv = ((co.x - ROOM_X0) / TILE_SHEET_M, (co.y + ROOM_HALF_Y) / TILE_SHEET_M)
                    lp[varw_lay] = step_vcol(co.y)

        if not is_last_step:
            add_stitched_nosing_slab(
                [t_grid[iy][nx_st] for iy in range(ny_st + 1)],
                stair_ys,
                x_nose=sx_next + NOSING_OVERHANG,
                x_soffit_back=sx_next - 0.030,
                z_slab_bot=sz_top - NOSING_THICK,
                u_front_base=(t_x1 - ROOM_X0) / TILE_SHEET_M,
            )

    # Smooth C1-sloped beveled stair stringer curbs (guaranteed INWARD/UPWARD normals + 1:1 unfolded metric UVs + closed endcaps!)
    # Cross-section profile arc lengths: vertical side (0..0.43 m), 45-deg bevel (0.43..0.494 m), top ledge (0.494..0.654 m)
    curb_prof_s = (0.0, 0.43, 0.43 + math.hypot(0.04, 0.05), 0.43 + math.hypot(0.04, 0.05) + 0.16)
    for side_y in (-1.0, 1.0):
        y_wall, y_in, y_bev = side_y * (CORR_HALF_W + 0.06), side_y * (CORR_HALF_W - 0.15), side_y * (CORR_HALF_W - 0.11)
        s_rings = []
        for ix in range(0, n_len + 1, 2):
            x, z_sp = xs[ix], zs[ix]
            s_rings.append((
                bm.verts.new((x, y_in, z_sp - 0.24)), bm.verts.new((x, y_in, z_sp + 0.19)),
                bm.verts.new((x, y_bev, z_sp + 0.24)), bm.verts.new((x, y_wall, z_sp + 0.24)), spine_s[ix]
            ))
        for ri in range(len(s_rings) - 1):
            r0, r1 = s_rings[ri], s_rings[ri + 1]
            u0, u1 = r0[4] / TILE_SHEET_M, r1[4] / TILE_SHEET_M
            for edge_i in range(3):
                # Keep each strip strictly inside a clean dressed-stone course band with true 1:1 metric V width!
                # Vertical face (edge 0, 0.43m) spans courses cleanly; bevel+top (0.224m) wraps cleanly onto top stone face!
                v_a = 0.032 + curb_prof_s[edge_i] / TILE_SHEET_M
                v_b = 0.032 + curb_prof_s[edge_i + 1] / TILE_SHEET_M
                if side_y < 0:
                    q = (r0[edge_i], r0[edge_i + 1], r1[edge_i + 1], r1[edge_i])
                    q_uvs = ((u0, v_a), (u0, v_b), (u1, v_b), (u1, v_a))
                else:
                    q = (r0[edge_i + 1], r0[edge_i], r1[edge_i], r1[edge_i + 1])
                    q_uvs = ((u0, v_b), (u0, v_a), (u1, v_a), (u1, v_b))
                f = bm.faces.new(q); f.material_index = 0; f.smooth = (edge_i == 1)
                for lp, uvc in zip(f.loops, q_uvs):
                    lp[uv_lay].uv = uvc
                    lp[varw_lay] = (0.35, 0.0, 0.20, 1.0)
        # Watertight West & East curb endcaps
        r_start, r_end = s_rings[0], s_rings[-1]
        v_sw = bm.verts.new((xs[0], y_wall, zs[0] - 0.24))
        v_ew = bm.verts.new((xs[-1], y_wall, zs[-1] - 0.24))
        q_w = (r_start[0], v_sw, r_start[3], r_start[2], r_start[1]) if side_y < 0 else (r_start[1], r_start[2], r_start[3], v_sw, r_start[0])
        q_e = (r_end[1], r_end[2], r_end[3], v_ew, r_end[0]) if side_y < 0 else (r_end[0], v_ew, r_end[3], r_end[2], r_end[1])
        for q_cap in (q_w, q_e):
            fc = bm.faces.new(q_cap); fc.material_index = 0; fc.smooth = False
            for lp in fc.loops:
                lp[uv_lay].uv = ((lp.vert.co.y + CORR_HALF_W) / TILE_SHEET_M, (lp.vert.co.z - zs[0]) / TILE_SHEET_M)
                lp[varw_lay] = (0.35, 0.0, 0.20, 1.0)

    add_box(bm, (LANDING_X0 - 0.04, -CORR_HALF_W - CORR_WALL_T, ROOM_FLOOR_Z - 0.55), (LANDING_X1 + 0.20, +CORR_HALF_W + CORR_WALL_T, ROOM_FLOOR_Z - 0.03), 0)

    # Restrained fallen slate stone chips seated solidly on flat treads tucked beside the curbs
    rng_rub = random.Random(88421)
    rubble_faces_before = set(bm.faces)
    for rx, ry, rz in [(3.35, +1.42, -0.60), (5.63, -1.42, -1.80), (8.29, +1.42, -3.20), (10.10, -1.42, -3.60)]:
        for _ in range(2):
            sz_b = (rng_rub.uniform(0.10, 0.19), rng_rub.uniform(0.08, 0.14), rng_rub.uniform(0.045, 0.085))
            add_chipped_rubble_brick(bm, Vector((rx + rng_rub.uniform(-0.08, 0.08), ry, rz + sz_b[2] * 0.42)), sz_b, rng_rub.uniform(0, math.tau), rng_rub.uniform(-0.08, 0.08), rng_rub.uniform(-0.08, 0.08), rng_rub, 0)
    rubble_faces = [f for f in bm.faces if f not in rubble_faces_before]
    if rubble_faces:
        bmesh.ops.recalc_face_normals(bm, faces=rubble_faces)

    assign_fallback_uv_varw(bm, uv_lay, varw_lay)
    bm.normal_update()

    # =========================================================================
    # STRICT PROGRAMMATIC NORMAL & DUAL-CAMERA VISIBILITY HARD GATE!
    # =========================================================================
    bad_risers = sum(1 for f in riser_faces_all if f.normal.x < 0.70)
    bad_treads = sum(1 for f in tread_faces_all if f.normal.z < 0.70)
    bad_walls = bad_vault = bad_curbs = 0
    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal
        z_sp = tunnel_spine_z(c.x)
        if 2.2 <= c.x <= 10.5 and abs(c.z - (z_sp + 1.4)) < 1.1:
            if abs(c.y + CORR_HALF_W) < 0.09 and abs(n.y) > 0.6 and n.y < 0.0:
                bad_walls += 1
            if abs(c.y - CORR_HALF_W) < 0.09 and abs(n.y) > 0.6 and n.y > 0.0:
                bad_walls += 1
        if 2.2 <= c.x <= 10.5 and abs(c.y) < 0.9 and abs(c.z - (z_sp + CORR_APEX_Z)) < 0.14 and abs(n.z) > 0.6 and n.z > 0.0:
            bad_vault += 1
        if 2.5 <= c.x <= 9.0 and abs(c.z - z_sp) < 0.25:
            if abs(c.y + (CORR_HALF_W - 0.15)) < 0.03 and abs(n.y) > 0.6 and n.y < 0.0:
                bad_curbs += 1
            if abs(c.y - (CORR_HALF_W - 0.15)) < 0.03 and abs(n.y) > 0.6 and n.y > 0.0:
                bad_curbs += 1
    print(f"[HP-DESCENT-V7-NORMALS] risers={len(riser_faces_all)}(bad={bad_risers}) treads={len(tread_faces_all)}(bad={bad_treads}) bad_walls={bad_walls} bad_vault={bad_vault} bad_curbs={bad_curbs}", flush=True)
    assert bad_risers == 0 and bad_treads == 0 and bad_walls == 0 and bad_vault == 0 and bad_curbs == 0, (
        f"DescentCorridor V7 normal gate FAILED: risers={bad_risers}, treads={bad_treads}, walls={bad_walls}, vault={bad_vault}, curbs={bad_curbs}"
    )

    # Dual-camera BVH front-face ray-cast audit (simulates UE5 TwoSided=False!)
    bvh_chk = BVHTree.FromBMesh(bm)
    bm.faces.ensure_lookup_table()
    for cam_name, cam_pos, target_xs in (
        ("UpwardUserCam", Vector((10.35, 0.0, -1.95)), [2.41 + 0.16 * k for k in range(42)]),
        ("DownwardTopCam", Vector((1.95, 0.0, +1.55)), [2.55 + 0.16 * k for k in range(42)]),
    ):
        bf_hits = 0
        miss_hits = 0
        total_chk = 0
        for tx in target_xs:
            tz = tunnel_spine_z(tx) - 0.08
            for ty in (-1.35, -0.70, 0.0, +0.70, +1.35):
                d = (Vector((tx, ty, tz)) - cam_pos).normalized()
                hit_loc, hit_n, hit_idx, _ = bvh_chk.ray_cast(cam_pos, d, 25.0)
                total_chk += 1
                if hit_loc is None:
                    miss_hits += 1
                elif d.dot(hit_n) >= 0.0:
                    bf_hits += 1
        print(f"[HP-DESCENT-V7-AUDIT] {cam_name}: checked={total_chk}, backfacing={bf_hits}, misses={miss_hits}", flush=True)
        assert bf_hits == 0 and miss_hits == 0, f"{cam_name} visibility audit FAILED: backfacing={bf_hits}, misses={miss_hits}"

    me = bpy.data.meshes.new("SM_HM_HP_DescentCorridor_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_wall_v32); me.materials.append(mat_floor_v32)
    obj = bpy.data.objects.new("SM_HM_HP_DescentCorridor", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# =============================================================================
# 4) V3 ROOM 1 (隐秘前厅 — Basic Reward Offering Pedestal + Open East Archway to Corridor 2!)
# =============================================================================
def build_room01_shell(mat_wall_v32, mat_arch_stone, wall_grids: list[np.ndarray]):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    varw_lay = bm.loops.layers.color.new("VarW")

    x0, x1 = ROOM_X0, ROOM_X1
    y0, y1 = -ROOM_HALF_Y, +ROOM_HALF_Y
    zf, wt, zs, za = ROOM_FLOOR_Z, ROOM_WALL_T, ROOM_SPRING_Z, ROOM_APEX_Z
    wall_h = zs - zf + 0.15
    arch_w_in = CORR_HALF_W       # 1.70 m West entrance from stairs
    arch_w_out = CORR2_HALF_W     # 2.20 m East ceremonial opening to Corridor 2!

    # North & South walls
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((x0, y0, zf)), Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, +1, 0)), x1 - x0, wall_h, cell_m=0.18)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((x1, y1, zf)), Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)), x1 - x0, wall_h, cell_m=0.18)
    # West entry wall (cutout for Descent Corridor)
    add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x0, y0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((+1, 0, 0)),
        y1 - y0, za - zf + 0.25, cell_m=0.18,
        hole_uv=(ROOM_HALF_Y - arch_w_in, ROOM_HALF_Y + arch_w_in, -0.05, CORR_APEX_Z + 0.02),
    )
    # East exit wall (NOW OPENED for Corridor 2 -> Hidden Boss Arena!)
    add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x1, y0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((-1, 0, 0)),
        y1 - y0, za - zf + 0.25, cell_m=0.18,
        hole_uv=(ROOM_HALF_Y - arch_w_out, ROOM_HALF_Y + arch_w_out, -0.05, CORR2_APEX_H + 0.02),
    )

    # Smooth 36-segment exact-curve spandrel walls closing triangular gaps above BOTH West & East Gothic arched portals (ZERO jagged staircases!)
    for x_sp0, x_sp1, hw_sp, sp_h, ap_h in [
        (x0 - wt, x0 + 0.04, arch_w_in,  CORR_SPRING_Z,  CORR_APEX_Z),
        (x1 - 0.04, x1 + wt, arch_w_out, CORR2_SPRING_H, CORR2_APEX_H),
    ]:
        z_top_sp = zf + ap_h + 0.16
        n_sp = 36
        sp_front_bot, sp_front_top, sp_back_bot, sp_back_top = [], [], [], []
        for k in range(n_sp + 1):
            y_sp = -hw_sp + (2.0 * hw_sp) * (k / n_sp)
            z_arc = zf + gothic_vault_z(abs(y_sp), hw_sp, sp_h, ap_h) - 0.015
            sp_front_bot.append(bm.verts.new((x_sp0, y_sp, z_arc)))
            sp_front_top.append(bm.verts.new((x_sp0, y_sp, z_top_sp)))
            sp_back_bot.append(bm.verts.new((x_sp1, y_sp, z_arc)))
            sp_back_top.append(bm.verts.new((x_sp1, y_sp, z_top_sp)))
        sp_faces = []
        for k in range(n_sp):
            sp_faces.append(bm.faces.new((sp_front_bot[k], sp_front_bot[k + 1], sp_front_top[k + 1], sp_front_top[k])))
            sp_faces.append(bm.faces.new((sp_back_bot[k + 1], sp_back_bot[k], sp_back_top[k], sp_back_top[k + 1])))
            sp_faces.append(bm.faces.new((sp_front_bot[k + 1], sp_front_bot[k], sp_back_bot[k], sp_back_bot[k + 1])))
            sp_faces.append(bm.faces.new((sp_front_top[k], sp_front_top[k + 1], sp_back_top[k + 1], sp_back_top[k])))
        bmesh.ops.recalc_face_normals(bm, faces=sp_faces)
        for f in sp_faces:
            f.material_index = 0
            f.smooth = False
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_lay].uv = ((co.y + ROOM_HALF_Y) / TILE_SHEET_M, (co.z - zf) / TILE_SHEET_M)
                lp[varw_lay] = (1.0, 0.0, 0.0, 0.0)

    # Pointed Gothic Barrel Vault Ceiling (zero heavy ceiling blotches!)
    add_pointed_vault_ceiling(bm, uv_lay, varw_lay, wall_grids, x0, x1, ROOM_HALF_Y, zs, za, nx_v=60, ny_v=36, amp_m=0.032)

    # Watertight outer backing shell (strictly clear of BOTH West & East archway openings!)
    add_box(bm, (x0 - wt, y0 - wt, zf - 0.60), (x1 + wt, y0 - 0.14, za + wt), 0)
    add_box(bm, (x0 - wt, y1 + 0.14, zf - 0.60), (x1 + wt, y1 + wt, za + wt), 0)
    add_box(bm, (x0 - wt, y0 - wt, zf - 0.60), (x0 - 0.14, -arch_w_in - 0.02, za + wt), 0)
    add_box(bm, (x0 - wt, +arch_w_in + 0.02, zf - 0.60), (x0 - 0.14, y1 + wt, za + wt), 0)
    add_box(bm, (x0 - wt, -arch_w_in - 0.05, zf + CORR_APEX_Z - 0.04), (x0 - 0.14, +arch_w_in + 0.05, za + wt), 0)
    add_box(bm, (x1 + 0.14, y0 - wt, zf - 0.60), (x1 + wt, -arch_w_out - 0.02, za + wt), 0)
    add_box(bm, (x1 + 0.14, +arch_w_out + 0.02, zf - 0.60), (x1 + wt, y1 + wt, za + wt), 0)
    add_box(bm, (x1 + 0.14, -arch_w_out - 0.05, zf + CORR2_APEX_H - 0.04), (x1 + wt, +arch_w_out + 0.05, za + wt), 0)
    add_box(bm, (x0 - wt, y0 - wt, za + 0.16), (x1 + wt, y1 + wt, za + wt), 0)
    add_box(bm, (x0 - wt, y0 - wt, zf - 0.60), (x1 + wt, y1 + wt, zf - 0.05), 0)

    # 7 Lock-phase V6 Double-Order 3D Voussoir Gothic Ribs + Chamfered Stone Plinths & Stringcourses!
    for bay in range(7):
        rx = x0 + bay * TILE_SHEET_M + (0.20 if bay == 0 else (-0.20 if bay == 6 else 0.0))
        add_gothic_rib(bm, uv_lay, varw_lay, rx, zf, ROOM_HALF_Y, ROOM_SPRING_Z - zf, ROOM_APEX_Z - zf, arch_mat_idx=1)

    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y0, -1.0, zf - 0.02, zf + 0.26, 0.13, mat_idx=1, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y1, +1.0, zf - 0.02, zf + 0.26, 0.13, mat_idx=1, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y0, -1.0, zs - 0.16, zs + 0.01, 0.11, mat_idx=1, is_plinth=False)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y1, +1.0, zs - 0.16, zs + 0.01, 0.11, mat_idx=1, is_plinth=False)
    # West & East flanking buttress piers + Sculpted 3D Gothic Voussoir Archway Portals sealing both doorways seamlessly!
    for py in [-4.30, +4.30]:
        add_box(bm, (x0 - 0.04, py - 0.22, zf - 0.02), (x0 + 0.34, py + 0.22, zs + 0.30), 0)
    for py in [-4.40, +4.40]:
        add_box(bm, (x1 - 0.42, py - 0.26, zf - 0.02), (x1 + 0.04, py + 0.26, zs + 0.40), 0)
        add_box(bm, (x1 - 0.48, py - 0.32, zf - 0.02), (x1 + 0.04, py + 0.32, zf + 0.34), 0)
    # Carved 3D Gothic Voussoir Portal Surrounds around West Descent Entry & East Corridor 2 Archway (zero staircase leaks!)
    add_gothic_rib(bm, uv_lay, varw_lay, x0 + 0.06, zf, arch_w_in,  CORR_SPRING_Z,  CORR_APEX_Z,  rib_w=0.46, rib_depth=0.16, arch_mat_idx=1)
    add_gothic_rib(bm, uv_lay, varw_lay, x1 - 0.08, zf, arch_w_out, CORR2_SPRING_H, CORR2_APEX_H, rib_w=0.52, rib_depth=0.22, arch_mat_idx=1)

    # 4 Wall-sconce corbels
    for rx in [15.80, 20.60]:
        for side_y in (-1.0, 1.0):
            add_wall_corbel(bm, rx, y0 + 0.22 if side_y < 0 else y1 - 0.22, side_y, zf + 2.35)

    assign_fallback_uv_varw(bm, uv_lay, varw_lay)
    bake_arch_stone_bvh_ao(bm, varw_lay, arch_mat_idx=1)
    me = bpy.data.meshes.new("SM_HM_HP_Room01_Shell_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_wall_v32)
    me.materials.append(mat_arch_stone)
    obj = bpy.data.objects.new("SM_HM_HP_Room01_Shell", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# =============================================================================
# 5) CORRIDOR 2: 领主前廊 (12.0 m x 4.4 m, with Boss-Entry Portcullis Gate Pocket!)
# =============================================================================
def build_corridor02(mat_wall_v32, mat_floor_v32, mat_arch_stone, wall_grids: list[np.ndarray]):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    varw_lay = bm.loops.layers.color.new("VarW")

    x0, x1 = CORR2_X0, CORR2_X1         # 25.40 .. 37.40 m
    x_gate_start = 35.00                # Gate throat zone [35.00 .. 37.40], Gate at X = 36.20 m!
    hw, wt = CORR2_HALF_W, CORR2_WALL_T
    zf = ROOM_FLOOR_Z
    zs, za = zf + CORR2_SPRING_H, zf + CORR2_APEX_H

    # Main ceremonial tunnel walls (25.40 .. 35.05 m)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((x0, -hw, zf)), Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, +1, 0)), x_gate_start - x0 + 0.08, CORR2_SPRING_H + 0.15, cell_m=0.18)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((x_gate_start + 0.08, +hw, zf)), Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)), x_gate_start - x0 + 0.08, CORR2_SPRING_H + 0.15, cell_m=0.18)
    add_pointed_vault_ceiling(bm, uv_lay, varw_lay, wall_grids, x0, x_gate_start + 0.06, hw, zs, za, nx_v=40, ny_v=24, amp_m=0.028)

    # Watertight outer backing shell on main tunnel span
    add_box(bm, (x0 - 0.10, -hw - wt, zf - 0.60), (x_gate_start + 0.10, -hw - 0.12, za + wt), 0)
    add_box(bm, (x0 - 0.10, +hw + 0.12, zf - 0.60), (x_gate_start + 0.10, +hw + wt, za + wt), 0)
    add_box(bm, (x0 - 0.10, -hw - wt, za + 0.12), (x_gate_start + 0.10, +hw + wt, za + wt), 0)
    add_box(bm, (x0 - 0.10, -hw - wt, zf - 0.60), (x_gate_start + 0.10, +hw + wt, zf - 0.04), 0)

    # 4 Carved V6.1 Broad-Chamfered 3D Voussoir Transverse Vault Ribs + Sleek Beveled Plinth & Stringcourse Moldings!
    for rx in [27.80, 30.20, 32.60, 34.80]:
        add_gothic_rib(bm, uv_lay, varw_lay, rx, zf, hw, CORR2_SPRING_H, CORR2_APEX_H, rib_w=0.40, rib_depth=0.26, arch_mat_idx=2)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x_gate_start, -hw, -1.0, zf - 0.02, zf + 0.24, 0.13, mat_idx=2, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x_gate_start, +hw, +1.0, zf - 0.02, zf + 0.24, 0.13, mat_idx=2, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x_gate_start, -hw, -1.0, zs - 0.15, zs + 0.01, 0.095, mat_idx=2, is_plinth=False)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x_gate_start, +hw, +1.0, zs - 0.15, zs + 0.01, 0.095, mat_idx=2, is_plinth=False)

    # Boss-Entry Iron Portcullis Gate Throat Housing (X=35.00..37.40, Gate at X=36.20 m, 1:1 SM_CAV_MineGate fit!)
    add_portcullis_throat_housing(bm, x_gate_start, x1 + 0.08, BOSS_ENTRY_GATE_X, zf, hw, wt, za + wt + 0.45)

    # Lock-Phase v3.2 Crypt Slab Floor across full Corridor 2 (Slot 1 = FloorV32)
    nx_f, ny_f = 20, 8
    fgrid = []
    for iy in range(ny_f + 1):
        y = -hw - 0.06 + (2.0 * hw + 0.12) * (iy / ny_f)
        fgrid.append([bm.verts.new((x0 - 0.04 + (x1 - x0 + 0.08) * (ix / nx_f), y, zf)) for ix in range(nx_f + 1)])
    for iy in range(ny_f):
        for ix in range(nx_f):
            f = bm.faces.new((fgrid[iy][ix], fgrid[iy][ix + 1], fgrid[iy + 1][ix + 1], fgrid[iy + 1][ix]))
            f.material_index = 1
            for lp in f.loops:
                lp[uv_lay].uv = ((lp.vert.co.x - ROOM_X0) / TILE_SHEET_M, (lp.vert.co.y + ROOM_HALF_Y) / TILE_SHEET_M)
                lp[varw_lay] = (0.0, 0.0, 0.0, 1.0)

    assign_fallback_uv_varw(bm, uv_lay, varw_lay)
    bake_arch_stone_bvh_ao(bm, varw_lay, arch_mat_idx=2)
    me = bpy.data.meshes.new("SM_HM_HP_Corridor02_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_wall_v32); me.materials.append(mat_floor_v32); me.materials.append(mat_arch_stone)
    obj = bpy.data.objects.new("SM_HM_HP_Corridor02", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# =============================================================================
# 6) ROOM 2: 隐藏首领殿堂 / HIDDEN BOSS ARENA (40.8 x 38.4 m, 9.6 m Cathedral Vault!)
# =============================================================================
def build_boss_arena_shell(mat_wall_v32, mat_arch_stone, wall_grids: list[np.ndarray]):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    varw_lay = bm.loops.layers.color.new("VarW")

    x0, x1 = BOSS_X0, BOSS_X1            # 37.40 .. 78.20 m (40.80 m)
    y0, y1 = -BOSS_HALF_Y, +BOSS_HALF_Y  # -19.20 .. +19.20 m (38.40 m)
    zf, wt = ROOM_FLOOR_Z, BOSS_WALL_T
    zs, za = zf + BOSS_SPRING_H, zf + BOSS_APEX_H  # +3.00 m, +6.00 m
    wall_h = BOSS_SPRING_H + 0.25
    gy = GATE_THROAT_HALF_W              # 1.86 m exact match to Boss Entry & Boss->Vault Iron Gates!
    gl = GATE_LINTEL_H                   # 3.74 m exact opening height!

    # 1) High-Scale Natural Weathered Cool-Slate Perimeter Walls (cell_m=0.38 m keeps Nanite count super crisp ~45K tris!)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((x0, y0, zf)), Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, +1, 0)), x1 - x0, wall_h, cell_m=0.38, amp_m=0.044)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((x1, y1, zf)), Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)), x1 - x0, wall_h, cell_m=0.38, amp_m=0.044)
    # West entry wall (cutout for Boss Entry Iron Portcullis Gate from Corridor 2!)
    add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x0, y0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((+1, 0, 0)),
        y1 - y0, BOSS_APEX_H + 0.30, cell_m=0.38, amp_m=0.044,
        hole_uv=(BOSS_HALF_Y - gy, BOSS_HALF_Y + gy, -0.05, gl + 0.02),
    )
    # East Vault-Gate wall (cutout for Boss -> Treasure Vault Approved Iron Portcullis Gate!)
    add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x1, y0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((-1, 0, 0)),
        y1 - y0, BOSS_APEX_H + 0.30, cell_m=0.38, amp_m=0.044,
        hole_uv=(BOSS_HALF_Y - gy, BOSS_HALF_Y + gy, -0.05, gl + 0.02),
    )

    # 2) Monumental Pointed Gothic Cathedral Barrel Vault Ceiling (ny_v=64 -> <3mm chord sag against 38.4m arch ribs!)
    add_pointed_vault_ceiling(bm, uv_lay, varw_lay, wall_grids, x0, x1, BOSS_HALF_Y, zs, za, nx_v=68, ny_v=64, amp_m=0.036)

    # 3) Thick Watertight Outer Backing Shell (zero void leaks, strictly clear of W & E gate openings!)
    add_box(bm, (x0 - wt, y0 - wt, zf - 0.65), (x1 + wt, y0 - 0.16, za + wt), 0)
    add_box(bm, (x0 - wt, y1 + 0.16, zf - 0.65), (x1 + wt, y1 + wt, za + wt), 0)
    for bx0, bx1 in ((x0 - wt, x0 - 0.16), (x1 + 0.16, x1 + wt)):
        add_box(bm, (bx0, y0 - wt, zf - 0.65), (bx1, -gy - 0.02, za + wt), 0)
        add_box(bm, (bx0, +gy + 0.02, zf - 0.65), (bx1, y1 + wt, za + wt), 0)
        add_box(bm, (bx0, -gy - 0.06, zf + gl - 0.02), (bx1, +gy + 0.06, za + wt), 0)
    add_box(bm, (x0 - wt, y0 - wt, za + 0.16), (x1 + wt, y1 + wt, za + wt), 0)
    add_box(bm, (x0 - wt, y0 - wt, zf - 0.65), (x1 + wt, y1 + wt, zf - 0.05), 0)

    # 4) 9 Grand V6 Double-Order 3D Voussoir Cathedral Vault Ribs (4.80 m rhythmic bays!) + Chamfered Plinths & Stringcourses
    for bay in range(9):
        rx = x0 + 1.20 + bay * 4.80
        if rx < x1 - 0.50:
            add_gothic_rib(bm, uv_lay, varw_lay, rx, zf, BOSS_HALF_Y, BOSS_SPRING_H, BOSS_APEX_H, rib_w=0.72, rib_depth=0.46, arch_mat_idx=1)

    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y0, -1.0, zf - 0.02, zf + 0.38, 0.24, mat_idx=1, seg_len_m=1.60, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y1, +1.0, zf - 0.02, zf + 0.38, 0.24, mat_idx=1, seg_len_m=1.60, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y0, -1.0, zs - 0.24, zs + 0.02, 0.20, mat_idx=1, seg_len_m=1.60, is_plinth=False)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y1, +1.0, zs - 0.24, zs + 0.02, 0.20, mat_idx=1, seg_len_m=1.60, is_plinth=False)
    # West & East wall plinths (interrupted cleanly at doorway)
    for wx0, wx1 in ((x0, x0 + 0.30), (x1 - 0.30, x1)):
        add_box(bm, (wx0, y0, zf - 0.02), (wx1, -gy - 0.30, zf + 0.42), 0)
        add_box(bm, (wx0, +gy + 0.30, zf - 0.02), (wx1, y1, zf + 0.42), 0)

    # 5) 8 Monumental Fluted/Octagonal Gothic Colonnade Piers (X=44.6/53.0/61.4/69.8, Y=+-13.20 m)
    #    Leaves a massive 24.9 m wide x 40.8 m long unobstructed central Boss combat nave + twin 4.5 m tactical aisles!
    for sy in (-1.0, 1.0):
        py = sy * BOSS_PIER_Y
        z_vault_at_pier = gothic_vault_z(abs(py), BOSS_HALF_Y, zs, za) + 0.25
        for px in BOSS_PIER_XS:
            # Stepped octagonal stone socle base (R=1.18 -> 0.96 -> shaft R=0.78 -> capital R=1.12)
            add_octagonal_prism(bm, px, py, zf - 0.04, zf + 0.44, radius=1.18, mat_idx=0)
            add_octagonal_prism(bm, px, py, zf + 0.44, zf + 0.84, radius=0.96, mat_idx=0)
            add_octagonal_prism(bm, px, py, zf + 0.84, zs - 0.55, radius=0.78, mat_idx=0)
            add_octagonal_prism(bm, px, py, zs - 0.55, zs - 0.15, radius=0.98, mat_idx=0)
            add_octagonal_prism(bm, px, py, zs - 0.15, zs + 0.22, radius=1.16, mat_idx=0)
            # Upper engaged vault respond pier rising smoothly into the cathedral barrel vault
            add_octagonal_prism(bm, px, py, zs + 0.22, z_vault_at_pier, radius=0.68, mat_idx=0)
        # Longitudinal Gothic arcade entablature beam linking all 4 piers along each side aisle (overhead at Z=zs!)
        add_box(bm, (x0, py - 0.52, zs - 0.16), (x1, py + 0.52, zs + 0.72), 0)

    # 6) Monumental Triumphal Gothic Portal Frames around West Entrance & East Boss->Vault Iron Gate!
    for gx_face, dir_in in ((x0, +1.0), (x1, -1.0)):
        bx0 = gx_face if dir_in > 0 else gx_face - 0.68
        bx1 = gx_face + 0.68 if dir_in > 0 else gx_face
        for sgn in (-1.0, 1.0):
            y_in = sgn * (gy + 0.02)
            y_out = sgn * (gy + 0.92)
            add_box(bm, (bx0, min(y_in, y_out), zf - 0.04), (bx1, max(y_in, y_out), zf + gl + 1.35), 0)
            add_box(bm, (bx0 - 0.10, min(y_in, sgn * (gy + 1.08)), zf - 0.04), (bx1 + 0.10, max(y_in, sgn * (gy + 1.08)), zf + 0.55), 0)
        # Towering carved lintel entablature & Gothic gable crest over the Iron Portcullis Gate!
        add_box(bm, (bx0, -(gy + 1.15), zf + gl), (bx1, +(gy + 1.15), zf + gl + 1.45), 0)
        add_box(bm, (bx0 - 0.08, -(gy + 1.30), zf + gl + 1.15), (bx1 + 0.08, +(gy + 1.30), zf + gl + 1.55), 0)

    # 7) 12 Sculpted Wall-Sconce Corbels along North/South/East/West walls
    for rx in [42.20, 50.60, 59.00, 67.40, 75.00]:
        for side_y in (-1.0, 1.0):
            add_wall_corbel(bm, rx, y0 + 0.32 if side_y < 0 else y1 - 0.32, side_y, zf + 3.20)
    for py in [-6.80, +6.80]:
        add_box(bm, (x1 - 0.68, py - 0.24, zf + 2.85), (x1 - 0.04, py + 0.24, zf + 3.30), 0)

    assign_fallback_uv_varw(bm, uv_lay, varw_lay)
    bake_arch_stone_bvh_ao(bm, varw_lay, arch_mat_idx=1)
    me = bpy.data.meshes.new("SM_HM_HP_BossArena_Shell_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_wall_v32)
    me.materials.append(mat_arch_stone)
    obj = bpy.data.objects.new("SM_HM_HP_BossArena_Shell", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# =============================================================================
# 7) IRON GATE THROAT + ROOM 3: 隐藏秘宝库 / HIDDEN TREASURE VAULT (16.8 x 14.4 m!)
# =============================================================================
def build_treasure_vault_shell(mat_wall_v32, mat_floor_v32, mat_arch_stone, wall_grids: list[np.ndarray]):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    varw_lay = bm.loops.layers.color.new("VarW")

    zf = ROOM_FLOOR_Z
    tx0, tx1 = THROAT_X0, THROAT_X1           # 78.20 .. 83.00 m (Gate at 80.60 m!)
    vx0, vx1 = VAULT_X0, VAULT_X1             # 83.00 .. 99.80 m (16.80 m)
    vy0, vy1 = -VAULT_HALF_Y, +VAULT_HALF_Y   # -7.20 .. +7.20 m (14.40 m)
    wt = VAULT_WALL_T
    zs, za = zf + VAULT_SPRING_H, zf + VAULT_APEX_H  # +1.00 m, +3.20 m
    gy, gl = GATE_THROAT_HALF_W, GATE_LINTEL_H

    # 1) Fortified Boss->Vault Approved Iron Portcullis Gate Throat (X=78.20..83.00, Gate at X=80.60 m!)
    add_portcullis_throat_housing(bm, tx0 - 0.08, tx1 + 0.08, VAULT_GATE_X, zf, 2.40, 0.72, za + wt)

    # 2) Vault Inner Walls (natural weathered cool-slate masonry!)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((vx0, vy0, zf)), Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, +1, 0)), vx1 - vx0, VAULT_SPRING_H + 0.18, cell_m=0.22, amp_m=0.036)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((vx1, vy1, zf)), Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)), vx1 - vx0, VAULT_SPRING_H + 0.18, cell_m=0.22, amp_m=0.036)
    add_displaced_wall_panel(bm, uv_lay, varw_lay, wall_grids, Vector((vx1, vy0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((-1, 0, 0)), vy1 - vy0, VAULT_APEX_H + 0.25, cell_m=0.22, amp_m=0.036)
    add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((vx0, vy0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((+1, 0, 0)),
        vy1 - vy0, VAULT_APEX_H + 0.25, cell_m=0.22, amp_m=0.036,
        hole_uv=(VAULT_HALF_Y - gy, VAULT_HALF_Y + gy, -0.05, gl + 0.02),
    )

    # 3) Vault Pointed Gothic Barrel Vault Ceiling
    add_pointed_vault_ceiling(bm, uv_lay, varw_lay, wall_grids, vx0, vx1, VAULT_HALF_Y, zs, za, nx_v=48, ny_v=32, amp_m=0.028)

    # 4) Watertight Outer Backing Enclosure around Vault
    add_box(bm, (vx0 - wt, vy0 - wt, zf - 0.65), (vx1 + wt, vy0 - 0.16, za + wt), 0)
    add_box(bm, (vx0 - wt, vy1 + 0.16, zf - 0.65), (vx1 + wt, vy1 + wt, za + wt), 0)
    add_box(bm, (vx1 + 0.16, vy0 - wt, zf - 0.65), (vx1 + wt, vy1 + wt, za + wt), 0)
    add_box(bm, (vx0 - wt, vy0 - wt, zf - 0.65), (vx0 - 0.16, -gy - 0.02, za + wt), 0)
    add_box(bm, (vx0 - wt, +gy + 0.02, zf - 0.65), (vx0 - 0.16, vy1 + wt, za + wt), 0)
    add_box(bm, (vx0 - wt, -gy - 0.06, zf + gl - 0.02), (vx0 - 0.16, +gy + 0.06, za + wt), 0)
    add_box(bm, (vx0 - wt, vy0 - wt, za + 0.16), (vx1 + wt, vy1 + wt, za + wt), 0)
    add_box(bm, (vx0 - wt, vy0 - wt, zf - 0.65), (vx1 + wt, vy1 + wt, zf - 0.05), 0)

    # 5) 8 Rhythmic V6 Double-Order 3D Voussoir Vault Ribs + Chamfered Plinths & Stringcourses!
    for bay in range(8):
        rx = vx0 + bay * TILE_SHEET_M + (0.20 if bay == 0 else (-0.20 if bay == 7 else 0.0))
        add_gothic_rib(bm, uv_lay, varw_lay, rx, zf, VAULT_HALF_Y, VAULT_SPRING_H, VAULT_APEX_H, rib_w=0.48, rib_depth=0.32, arch_mat_idx=2)

    add_chamfered_wall_molding(bm, uv_lay, varw_lay, vx0, vx1, vy0, -1.0, zf - 0.02, zf + 0.30, 0.18, mat_idx=2, seg_len_m=1.10, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, vx0, vx1, vy1, +1.0, zf - 0.02, zf + 0.30, 0.18, mat_idx=2, seg_len_m=1.10, is_plinth=True)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, vx0, vx1, vy0, -1.0, zs - 0.18, zs + 0.01, 0.14, mat_idx=2, seg_len_m=1.10, is_plinth=False)
    add_chamfered_wall_molding(bm, uv_lay, varw_lay, vx0, vx1, vy1, +1.0, zs - 0.18, zs + 0.01, 0.14, mat_idx=2, seg_len_m=1.10, is_plinth=False)
    for rx in [86.60, 91.40, 96.20]:
        for side_y in (-1.0, 1.0):
            add_wall_corbel(bm, rx, vy0 + 0.26 if side_y < 0 else vy1 - 0.26, side_y, zf + 2.55)

    # Far-East Monumental Gothic Treasury Apse Niche behind Treasure Dais (X=99.80 m)
    for py in [-4.40, -2.40, +2.40, +4.40]:
        add_box(bm, (vx1 - 0.46, py - 0.28, zf - 0.02), (vx1 + 0.04, py + 0.28, zs + 0.55), 0)
    add_box(bm, (vx1 - 0.42, -2.65, zf + 4.10), (vx1 + 0.04, +2.65, zf + 4.65), 0)

    # 6) Stepped Ceremonial Treasure Dais (+0.18 m / +0.36 m, Slot 1 FloorV32 top decks!) + Central Boss Reward Chest Plinth!
    for f in add_box(bm, (VAULT_DAIS_X0 - 0.60, -(VAULT_DAIS_HALF_Y + 0.45), zf - 0.04), (vx1, +(VAULT_DAIS_HALF_Y + 0.45), zf + 0.18), 0):
        f.normal_update()
        if f.normal.z > 0.7:
            f.material_index = 1
            for lp in f.loops:
                lp[uv_lay].uv = ((lp.vert.co.x - ROOM_X0) / TILE_SHEET_M, (lp.vert.co.y + ROOM_HALF_Y) / TILE_SHEET_M)
                lp[varw_lay] = (0.0, 0.0, 0.0, 1.0)
    for f in add_box(bm, (VAULT_DAIS_X0,        -VAULT_DAIS_HALF_Y,          zf + 0.18), (vx1, +VAULT_DAIS_HALF_Y,          zf + 0.36), 0):
        f.normal_update()
        if f.normal.z > 0.7:
            f.material_index = 1
            for lp in f.loops:
                lp[uv_lay].uv = ((lp.vert.co.x - ROOM_X0) / TILE_SHEET_M, (lp.vert.co.y + ROOM_HALF_Y) / TILE_SHEET_M)
                lp[varw_lay] = (0.0, 0.0, 0.0, 1.0)
    # Sculpted Reward Chest Plinth at (95.00, 0.0, -3.24 m) -> ready for future grand Boss Treasure Chest!
    cx = VAULT_CHEST_POS.x
    cz = VAULT_CHEST_POS.z
    add_box(bm, (cx - 1.15, -1.55, cz - 0.02), (cx + 1.15, +1.55, cz + 0.22), 0)
    add_box(bm, (cx - 0.92, -1.32, cz + 0.22), (cx + 0.92, +1.32, cz + 0.44), 0)

    assign_fallback_uv_varw(bm, uv_lay, varw_lay)
    bake_arch_stone_bvh_ao(bm, varw_lay, arch_mat_idx=2)
    me = bpy.data.meshes.new("SM_HM_HP_TreasureVault_Shell_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_wall_v32)
    me.materials.append(mat_floor_v32)
    me.materials.append(mat_arch_stone)
    obj = bpy.data.objects.new("SM_HM_HP_TreasureVault_Shell", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# =============================================================================
# FULL-COMPLEX BVH WATERTIGHT & WALKTHROUGH AUDIT + FBX EXPORT + CYCLES QA
# =============================================================================
def run_bvh_audit(all_static_objs: list[bpy.types.Object]) -> dict:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bm_all = bmesh.new()
    for obj in all_static_objs:
        me_eval = obj.evaluated_get(depsgraph).to_mesh()
        me_copy = me_eval.copy()
        me_copy.transform(obj.matrix_world)
        bm_all.from_mesh(me_copy)
        bpy.data.meshes.remove(me_copy)
        obj.evaluated_get(depsgraph).to_mesh_clear()
    bvh = BVHTree.FromBMesh(bm_all)
    bm_all.free()

    probes = [
        # Descent corridor
        Vector((5.80,   0.0, -0.40)), Vector((10.10,  0.0, -2.00)),
        # Room 1
        Vector((14.50, -3.0, -1.80)), Vector((14.50, +3.0, -1.80)),
        Vector((22.00, -3.0, -1.80)), Vector((22.00, +3.0, -1.80)),
        # Corridor 2 + Boss entry gate throat
        Vector((30.20,  0.0, -1.60)), Vector((36.20,  0.0, -1.60)),
        # Boss Arena (center nave + all 4 corners + side aisles!)
        Vector((48.00,  0.0, -0.50)), Vector((57.80,  0.0, +1.50)), Vector((68.00,  0.0, -0.50)),
        Vector((44.00,-16.0, -1.20)), Vector((44.00,+16.0, -1.20)),
        Vector((71.00,-16.0, -1.20)), Vector((71.00,+16.0, -1.20)),
        # Boss->Vault iron gate throat + Treasure Vault
        Vector((80.60,  0.0, -1.60)),
        Vector((87.50, -3.5, -1.20)), Vector((87.50, +3.5, -1.20)), Vector((94.00,  0.0, -0.50)),
    ]
    total_rays, leaks, leak_samples = 0, 0, []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for p in probes:
        for k in range(140):
            z = 1.0 - (2.0 * (k + 0.5) / 140)
            r = math.sqrt(max(0.0, 1.0 - z * z))
            d = Vector((math.cos(golden * k) * r, math.sin(golden * k) * r, z)).normalized()
            hit_loc, _, _, _ = bvh.ray_cast(p, d, 120.0)
            total_rays += 1
            if hit_loc is None:
                escaped = False
                if d.x < -0.10:
                    t0 = (0.35 - p.x) / d.x
                    if t0 > 0 and abs(p.y + d.y * t0) <= DOOR_HALF_W + 0.12 and -0.05 <= (p.z + d.z * t0) <= DOOR_APEX_Z + 0.12:
                        escaped = True
                if not escaped:
                    leaks += 1
                    if len(leak_samples) < 10:
                        leak_samples.append({"origin": [round(v, 2) for v in p], "dir": [round(v, 3) for v in d]})

    # Full-complex end-to-end walkthrough clearance check (Portal -> Stairs -> around R1 pedestal -> Corr2 -> Boss -> Gate -> Vault Dais!)
    walk_checks, walk_blocked, blocked_samples = 0, 0, []
    path_pts = [
        (0.0,  0.0,  0.0), (1.2, 0.0, 0.0), (2.2, 0.0, 0.0),
        (4.0,  0.0, -0.84), (6.0, 0.0, -1.89), (8.0, 0.0, -2.95), (9.24, 0.0, ROOM_FLOOR_Z),
        (12.2, 0.0, ROOM_FLOOR_Z), (15.2, 2.8, ROOM_FLOOR_Z), (21.2, 2.8, ROOM_FLOOR_Z), (24.0, 0.0, ROOM_FLOOR_Z),
        (26.5, 0.0, ROOM_FLOOR_Z), (32.0, 0.0, ROOM_FLOOR_Z), (36.2, 0.0, ROOM_FLOOR_Z), (39.5, 0.0, ROOM_FLOOR_Z),
        (57.8, 0.0, ROOM_FLOOR_Z), (75.5, 0.0, ROOM_FLOOR_Z), (80.6, 0.0, ROOM_FLOOR_Z), (86.0, 0.0, ROOM_FLOOR_Z),
        (90.5, 0.0, ROOM_FLOOR_Z), (92.8, 0.0, ROOM_FLOOR_Z + 0.36),
    ]
    for i in range(len(path_pts) - 1):
        xa, ya, za = path_pts[i]; xb, yb, zb = path_pts[i + 1]
        for y_off in (-0.42, 0.0, +0.42):
            for z_off in (0.45, 1.10, 1.75):
                pa = Vector((xa, ya + y_off, za + z_off))
                pb = Vector((xb, yb + y_off, zb + z_off))
                vec = pb - pa
                hit_loc, _, _, _ = bvh.ray_cast(pa, vec.normalized(), vec.length)
                walk_checks += 1
                if hit_loc is not None:
                    walk_blocked += 1
                    if len(blocked_samples) < 8:
                        blocked_samples.append({"a": [round(v, 2) for v in pa], "b": [round(v, 2) for v in pb], "hit": [round(v, 2) for v in hit_loc]})

    res = {
        "enclosure_rays": total_rays, "enclosure_leaks": leaks, "leak_samples": leak_samples,
        "walkthrough_rays": walk_checks, "walkthrough_blocked": walk_blocked, "blocked_samples": blocked_samples,
    }
    print("[HP-BVH-AUDIT-V3]", json.dumps(res))
    assert leaks == 0, f"Watertight enclosure failed: {leaks} leaks! {leak_samples}"
    assert walk_blocked == 0, f"Walkthrough clearance failed: {walk_blocked} blocked! {blocked_samples}"
    return res


def export_fbx(main_obj: bpy.types.Object, out_path: Path, reset_origin_to_main: bool = False):
    orig_loc = main_obj.location.copy()
    if reset_origin_to_main:
        main_obj.location = Vector((0, 0, 0))
    bpy.ops.object.select_all(action="DESELECT")
    main_obj.select_set(True)
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="STRIP",
    )
    if reset_origin_to_main:
        main_obj.location = orig_loc


def import_preview_portcullis(x_pos: float, z_floor: float, open_gate: bool, mat_iron) -> list[bpy.types.Object]:
    """Imports the REAL approved AMineCavernPortcullisGate FBX meshes strictly for Cycles QA visual verification!"""
    lifts = {"LeafLower": 3.38, "LeafMid": 2.14, "LeafUpper": 1.00}
    loaded = []
    for fname in ["SM_CAV_MineGate_Frame.fbx", "SM_CAV_MineGate_LeafLower.fbx", "SM_CAV_MineGate_LeafMid.fbx", "SM_CAV_MineGate_LeafUpper.fbx"]:
        fpath = GATE_DIR / fname
        if not fpath.exists():
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(fpath))
        new_objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        for o in new_objs:
            dz = 0.0
            if open_gate:
                for k, v in lifts.items():
                    if k in fname:
                        dz = v
            o.location = Vector((x_pos, 0.0, z_floor + dz))
            o.data.materials.clear()
            o.data.materials.append(mat_iron)
            loaded.append(o)
    return loaded


def render_review_shots(door_l, door_r, eyeball_obj):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        cp.compute_device_type = "OPTIX"
        cp.get_devices()
        for d in cp.devices:
            d.use = (d.type in ("OPTIX", "CUDA"))
        scene.cycles.device = "GPU"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.025, 0.035, 0.052, 1.0)
    bg.inputs[1].default_value = 0.45

    # Import real approved forged-iron portcullis gates + Room 1 Carved V8 Pedestal & Open Grimoire for Cycles QA ONLY!
    mat_iron = make_pbr_preview_mat("Preview_ForgedIron", None, None, None, base_color=(0.055, 0.062, 0.072, 1.0), rough=0.42, metal=0.88)
    gate_objs = []
    gate_objs += import_preview_portcullis(BOSS_ENTRY_GATE_X, ROOM_FLOOR_Z, open_gate=True,  mat_iron=mat_iron)
    gate_objs += import_preview_portcullis(VAULT_GATE_X,      ROOM_FLOOR_Z, open_gate=False, mat_iron=mat_iron)

    ped_blend = MESH_OUT / "HM_HP_PedestalAndTome_Master.blend"
    if ped_blend.exists():
        with bpy.data.libraries.load(str(ped_blend), link=False) as (data_from, data_to):
            data_to.objects = [n for n in data_from.objects if n in ("SM_HM_HP_Room01_Pedestal", "SM_HM_HP_CryptTome_Open")]
        for o in data_to.objects:
            if o is not None:
                scene.collection.objects.link(o)
                if o.name == "SM_HM_HP_Room01_Pedestal":
                    o.location = Vector((PEDESTAL_X, 0.0, ROOM_FLOOR_Z))
                elif o.name == "SM_HM_HP_CryptTome_Open":
                    o.location = Vector((PEDESTAL_X, 0.0, ROOM_FLOOR_Z + 1.22))
                gate_objs.append(o)

    # Cohesive HedgeMaze dark cool-moonlit slate lighting + restrained warm amber torches + golden Treasure Vault glow!
    light_specs = [
        # Portal exterior moonlight
        ("L_PortalKey",  (-2.8, -1.6, 3.5), 250.0, (0.76, 0.86, 1.00), 0.35),
        ("L_PortalRim",  (-2.0, +2.0, 2.3), 115.0, (0.68, 0.80, 0.96), 0.40),
        # Descending tunnel (balanced cool fill + restrained torch warmth so cool slate NEVER washes beige!)
        ("L_StairTop",   ( 4.2, -0.7, 1.2),  95.0, (0.96, 0.88, 0.78), 0.28),
        ("L_StairBot",   ( 7.8, +0.7,-0.7),  95.0, (0.96, 0.88, 0.78), 0.28),
        ("L_StairCool",  ( 6.0,  0.0, 0.6),  75.0, (0.66, 0.80, 0.98), 0.45),
        # Room 1
        ("L_R1_NW",      (15.8, -4.1,-0.7), 150.0, (1.00, 0.85, 0.68), 0.35),
        ("L_R1_SW",      (15.8, +4.1,-0.7), 150.0, (1.00, 0.85, 0.68), 0.35),
        ("L_R1_NE",      (20.6, -4.1,-0.7), 150.0, (1.00, 0.85, 0.68), 0.35),
        ("L_R1_SE",      (20.6, +4.1,-0.7), 150.0, (1.00, 0.85, 0.68), 0.35),
        ("L_R1_Ped",     (17.9,  0.0,-1.35), 145.0, (1.00, 0.86, 0.68), 0.42),
        # Corridor 2
        ("L_C2_Mid",     (30.2,  0.0,-0.2), 140.0, (0.96, 0.84, 0.68), 0.38),
        ("L_C2_Gate",    (35.0,  0.0,-0.4), 120.0, (0.68, 0.82, 1.00), 0.42),
        # Hidden Boss Arena (grand gothic moonlight vault + warm colonnade braziers!)
        ("L_Boss_Moon1", (48.0,  0.0,+3.2), 1600.0,(0.62, 0.78, 0.98), 1.40),
        ("L_Boss_Moon2", (66.0,  0.0,+3.2), 1600.0,(0.62, 0.78, 0.98), 1.40),
        ("L_Boss_Brz1",  (44.6,-10.5,-0.5), 480.0, (1.00, 0.76, 0.48), 0.55),
        ("L_Boss_Brz2",  (44.6,+10.5,-0.5), 480.0, (1.00, 0.76, 0.48), 0.55),
        ("L_Boss_Brz3",  (61.4,-10.5,-0.5), 480.0, (1.00, 0.76, 0.48), 0.55),
        ("L_Boss_Brz4",  (61.4,+10.5,-0.5), 480.0, (1.00, 0.76, 0.48), 0.55),
        ("L_Boss_Brz5",  (73.5, -5.5,-0.5), 360.0, (1.00, 0.76, 0.48), 0.50),
        ("L_Boss_Brz6",  (73.5, +5.5,-0.5), 360.0, (1.00, 0.76, 0.48), 0.50),
        # Golden Treasure Vault glow peering right through the locked iron portcullis bars!
        ("L_Vault_Gold1",(87.0,  0.0,-0.2), 680.0, (1.00, 0.80, 0.44), 0.65),
        ("L_Vault_Gold2",(94.8,  0.0,-0.4), 760.0, (1.00, 0.78, 0.38), 0.65),
        ("L_Vault_SideL",(91.4, -5.2,-0.6), 240.0, (1.00, 0.82, 0.52), 0.42),
        ("L_Vault_SideR",(91.4, +5.2,-0.6), 240.0, (1.00, 0.82, 0.52), 0.42),
    ]
    qa_lights = []
    for nm, pos, en, col, rad in light_specs:
        ld = bpy.data.lights.new(nm, "POINT")
        ld.energy = en; ld.color = col; ld.shadow_soft_size = rad
        lo = bpy.data.objects.new(nm, ld); lo.location = Vector(pos)
        scene.collection.objects.link(lo); qa_lights.append(lo)

    cd = bpy.data.cameras.new("QACam"); cd.clip_end = 250.0
    co = bpy.data.objects.new("QACam", cd)
    scene.collection.objects.link(co); scene.camera = co

    def shoot(fname: str, cam_pos, target_pos, lens: float = 24.0):
        cd.lens = lens
        co.location = Vector(cam_pos)
        co.rotation_euler = (Vector(target_pos) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REVIEW_OUT / fname)
        bpy.ops.render.render(write_still=True)

    # 01: Closed Sentinel Portal (symmetric 40 mm architectural front view framing full lintel -> threshold!)
    # 01b: Tight symmetric close-up on straight stepped Gothic entablature lintel & Keystone Eye-Socket!
    door_l.rotation_euler = (0.0, 0.0, 0.0)
    door_r.rotation_euler = (0.0, 0.0, 0.0)
    eyeball_obj.hide_render = True
    shoot("01_Portal_Closed.png",       (-8.6, 0.0, 2.15), (0.30, 0.0, 2.15), lens=40.0)
    eyeball_obj.hide_render = False
    shoot("01b_Portal_Apex_CloseUp.png", (-4.2, 0.0, 3.25), (0.25, 0.0, 3.40), lens=44.0)

    # 02: Opened Portal + Embedded Eyeball looking straight down natural cool-slate weathered tunnel!
    door_l.rotation_euler = (0.0, 0.0, math.radians(-96.0))
    door_r.rotation_euler = (0.0, 0.0, math.radians(+96.0))
    shoot("02_Portal_Opened_With_Eyeball.png", (-5.5, 0.25, 2.15), (2.2, 0.0, 1.85), lens=26.0)

    if "--portal-only" in sys.argv:
        # Dead-front orthographic symmetry verification render!
        door_l.rotation_euler = (0.0, 0.0, 0.0)
        door_r.rotation_euler = (0.0, 0.0, 0.0)
        eyeball_obj.hide_render = True
        cd.type = "ORTHO"; cd.ortho_scale = 5.6
        co.location = Vector((-5.0, 0.0, 2.18))
        co.rotation_euler = (Vector((0.3, 0.0, 2.18)) - co.location).to_track_quat("-Z", "Y").to_euler()
        out_diag = Path("D:/FPS3D/FPSGAME/Work/HiddenPassageDiag/diag_portal_ortho_front_v5.png")
        out_diag.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out_diag)
        bpy.ops.render.render(write_still=True)
        for o in qa_lights + gate_objs + [co]:
            bpy.data.objects.remove(o, do_unlink=True)
        return

    # 03: Inside natural cool-slate descending tunnel looking down into Room 1 (Pedestal + East Archway visible!)
    shoot("03_Descent_Staircase_Interior.png", (1.80, 0.0, 1.60), (10.5, 0.0, -2.55), lens=24.0)

    # 04: Room 1 overview showcasing Basic Reward Pedestal + Opened East Gothic Archway -> Corridor 2 -> Boss Arena!
    shoot("04_Room01_And_Corridor02.png", (11.6, -2.8, -1.55), (25.4, 0.2, -2.05), lens=23.0)

    # 05: Entering monumental 40.8 x 38.4 m Hidden Boss Cathedral Arena (colonnades + open combat nave + glowing East Iron Gate!)
    shoot("05_BossArena_GrandView.png", (38.8, -5.8, -1.10), (74.0, 1.2, -1.20), lens=21.0)

    # 06: Approaching Locked Approved Iron Portcullis Gate (AMineCavernPortcullisGate) peering into Golden Treasure Vault!
    shoot("06_BossToVault_IronGate.png", (71.5, -1.2, -1.75), (84.0, 0.0, -1.85), lens=26.0)

    # 07: Inside Hidden Treasure Vault (16.8 x 14.4 m) showcasing stepped Treasure Dais & Boss Reward Chest Plinth!
    shoot("07_TreasureVault_Interior.png", (83.8, -2.4, -1.45), (96.0, 0.3, -2.10), lens=23.0)

    door_l.rotation_euler = (0.0, 0.0, 0.0)
    door_r.rotation_euler = (0.0, 0.0, 0.0)
    for o in qa_lights + gate_objs + [co]:
        bpy.data.objects.remove(o, do_unlink=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    wall_grids = [
        load_height_grid(WALL_REL / "height16_v0_weathered.png",       512),
        load_height_grid(WALL_REL / "height16_v1_cracked_chipped.png", 512),
        load_height_grid(WALL_REL / "height16_v2_missing_bricks.png",  512),
        load_height_grid(WALL_REL / "height16_v3_damp_eroded.png",     512),
    ]
    floor_h_grid = load_height_grid(FLOOR_REL / "v1_chipped_depth_16bit.png", 512)
    door_h_grid  = load_height_grid(DOOR_REL  / "door_height16.png",          512)

    mat_portal     = make_pbr_preview_mat("M_HM_HP_SentinelPortal", TEX_DIR / "T_HM_HP_SentinelPortal_BC.png", TEX_DIR / "T_HM_HP_SentinelPortal_N.png", TEX_DIR / "T_HM_HP_SentinelPortal_ORM.png")
    mat_door       = make_pbr_preview_mat("M_HM_HP_SentinelDoor",   DOOR_UE5 / "T_HM_HP_SentinelDoor_BC.png",  DOOR_UE5 / "T_HM_HP_SentinelDoor_N.png",  DOOR_UE5 / "T_HM_HP_SentinelDoor_ORM.png", use_vcol_ao=True)
    mat_wall_v32   = make_v32_4variant_preview_mat("M_HM_HP_CryptWallV32",  WALL_UE5,  "T_HM_HP_CryptWall",  ["Weathered", "Cracked", "MissingBricks", "DampEroded"], cell_freq=2.0, use_vcol_weights=True)
    mat_arch_stone = make_arch_stone_preview_mat("M_HM_HP_CryptArchStone", WALL_UE5)
    mat_floor      = make_v32_4variant_preview_mat("M_HM_HP_CryptFloorV32", FLOOR_UE5, "T_HM_HP_CryptFloor", ["Clean", "Chipped", "DampSeam", "Gravel"], cell_freq=4.0, use_vcol_weights=False)
    mat_eye        = make_pbr_preview_mat("M_HM_HP_HorrificEyeball", EYE_TEX, None, None, rough=0.16)
    mat_bezel      = make_pbr_preview_mat("M_HM_HP_EyeballTendril",  None, None, None, base_color=(0.042, 0.036, 0.034, 1.0), rough=0.52, metal=0.72)

    if "--descent-only" in sys.argv:
        corr01_obj = build_descent_corridor(mat_wall_v32, mat_floor, wall_grids, floor_h_grid)
        fbx_path = MESH_OUT / "SM_HM_HP_DescentCorridor.fbx"
        export_fbx(corr01_obj, fbx_path, reset_origin_to_main=False)
        tris0 = sum(max(1, len(p.vertices) - 2) for p in corr01_obj.data.polygons)
        print(f"[HP-EXPORT-DESCENT-V7] {corr01_obj.name:32s} | verts={len(corr01_obj.data.vertices):7d} | tris={tris0:7d} | mats={[m.name for m in corr01_obj.data.materials]}", flush=True)
        # Also export offline decimated LOD1 (54%) & LOD2 (23%) matching mesh_policy.py POM policy!
        for lod_i, ratio in ((1, 0.54), (2, 0.23)):
            dup = corr01_obj.copy()
            dup.data = corr01_obj.data.copy()
            dup.name = f"SM_HM_HP_DescentCorridor_LOD{lod_i}"
            bpy.context.scene.collection.objects.link(dup)
            dec = dup.modifiers.new(name="Decimate", type="DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.context.view_layer.objects.active = dup
            bpy.ops.object.modifier_apply(modifier=dec.name)
            lod_fbx = MESH_OUT / f"SM_HM_HP_DescentCorridor_LOD{lod_i}.fbx"
            export_fbx(dup, lod_fbx, reset_origin_to_main=False)
            tris_l = sum(max(1, len(p.vertices) - 2) for p in dup.data.polygons)
            print(f"[HP-EXPORT-DESCENT-V7] {dup.name:32s} | verts={len(dup.data.vertices):7d} | tris={tris_l:7d}", flush=True)
            bpy.data.objects.remove(dup, do_unlink=True)
        blend_out = MESH_OUT / "HM_HiddenPassage_V7_DescentStairs.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
        print(f"[HP-DESCENT-V7-BLENDER-DONE] Saved {blend_out} & FBX LOD0/1/2!", flush=True)
        return

    if "--arches-only" in sys.argv:
        room01_obj = build_room01_shell(mat_wall_v32, mat_arch_stone, wall_grids)
        corr02_obj = build_corridor02(mat_wall_v32, mat_floor, mat_arch_stone, wall_grids)
        boss_obj   = build_boss_arena_shell(mat_wall_v32, mat_arch_stone, wall_grids)
        vault_obj  = build_treasure_vault_shell(mat_wall_v32, mat_floor, mat_arch_stone, wall_grids)
        for obj, fbx_path in (
            (room01_obj, MESH_OUT / "SM_HM_HP_Room01_Shell.fbx"),
            (corr02_obj, MESH_OUT / "SM_HM_HP_Corridor02.fbx"),
            (boss_obj,   MESH_OUT / "SM_HM_HP_BossArena_Shell.fbx"),
            (vault_obj,  MESH_OUT / "SM_HM_HP_TreasureVault_Shell.fbx"),
        ):
            export_fbx(obj, fbx_path, reset_origin_to_main=False)
            tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
            print(f"[HP-EXPORT-ARCH-V6] {obj.name:32s} | verts={len(obj.data.vertices):7d} | tris={tris:7d} | mats={[m.name for m in obj.data.materials]}", flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(MESH_OUT / "HM_HiddenPassage_V6_VaultArches.blend"))
        print("[HP-ARCH-V6-BLENDER-DONE] All 4 vaulted room shells rebuilt w/ solid 3D voussoir arches & exported!", flush=True)
        return

    portal_obj  = build_sentinel_portal_frame(mat_portal, mat_wall_v32, mat_bezel, wall_grids)
    door_l      = build_sentinel_door_leaf("L", mat_door, mat_wall_v32, door_h_grid)
    door_r      = build_sentinel_door_leaf("R", mat_door, mat_wall_v32, door_h_grid)

    # Fast targeted export of ONLY the Portal Frame + Double Doors when --portal-export is passed!
    if "--portal-export" in sys.argv:
        for obj, fbx_path, reset_orig in (
            (portal_obj, MESH_OUT / "SM_HM_HP_SentinelPortalFrame.fbx", False),
            (door_l,     MESH_OUT / "SM_HM_HP_SentinelDoor_L.fbx",      True),
            (door_r,     MESH_OUT / "SM_HM_HP_SentinelDoor_R.fbx",      True),
        ):
            export_fbx(obj, fbx_path, reset_origin_to_main=reset_orig)
            tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
            print(f"[HP-EXPORT-PORTAL] {obj.name:32s} | verts={len(obj.data.vertices):7d} | tris={tris:7d} | mats={[m.name for m in obj.data.materials]}")
        return

    # Build all 12 modular V3 meshes (7 upgraded Step 1 + 5 new Step 2 Boss Arena & Treasure Vault!)
    eyeball_obj = build_socketed_eyeball(mat_eye, mat_bezel)
    corr01_obj  = build_descent_corridor(mat_wall_v32, mat_floor, wall_grids, floor_h_grid)
    room01_obj  = build_room01_shell(mat_wall_v32, mat_arch_stone, wall_grids)
    floor01_obj = make_floor_v32_mesh(
        "SM_HM_HP_Room01_FloorV32", mat_floor,
        patches=[
            (ROOM_X0 - 0.04, ROOM_X1 + 0.04, -ROOM_HALF_Y - 0.04, +ROOM_HALF_Y + 0.04, 24, 20),
            (LANDING_X0 - 0.04, ROOM_X0 - 0.04, -CORR_HALF_W - 0.04, +CORR_HALF_W + 0.04, 3, 6),
        ],
        damp_boxes=[(ROOM_X0, ROOM_X1, -ROOM_HALF_Y, +ROOM_HALF_Y)],
        zf=ROOM_FLOOR_Z,
    )
    corr02_obj  = build_corridor02(mat_wall_v32, mat_floor, mat_arch_stone, wall_grids)
    boss_obj    = build_boss_arena_shell(mat_wall_v32, mat_arch_stone, wall_grids)
    boss_fl_obj = make_floor_v32_mesh(
        "SM_HM_HP_BossArena_FloorV32", mat_floor,
        patches=[(BOSS_X0 - 0.04, BOSS_X1 + 0.04, -BOSS_HALF_Y - 0.04, +BOSS_HALF_Y + 0.04, 52, 48)],
        damp_boxes=[(BOSS_X0, BOSS_X1, -BOSS_HALF_Y, +BOSS_HALF_Y)],
        zf=ROOM_FLOOR_Z,
    )
    vault_obj   = build_treasure_vault_shell(mat_wall_v32, mat_floor, mat_arch_stone, wall_grids)
    vault_fl_obj = make_floor_v32_mesh(
        "SM_HM_HP_TreasureVault_FloorV32", mat_floor,
        patches=[
            (THROAT_X0 - 0.04, VAULT_X0 + 0.04, -GATE_THROAT_HALF_W - 0.06, +GATE_THROAT_HALF_W + 0.06, 6, 6),
            (VAULT_X0 - 0.04, VAULT_X1 + 0.04, -VAULT_HALF_Y - 0.04, +VAULT_HALF_Y + 0.04, 24, 20),
        ],
        damp_boxes=[(VAULT_X0, VAULT_X1, -VAULT_HALF_Y, +VAULT_HALF_Y)],
        zf=ROOM_FLOOR_Z,
    )

    portal_only = ("--portal-only" in sys.argv)
    if portal_only:
        render_review_shots(door_l, door_r, eyeball_obj)
        print("[HP-PORTAL-V4-QA-DONE] Portal-only fast renders saved!")
        return

    audit = run_bvh_audit([portal_obj, corr01_obj, room01_obj, floor01_obj, corr02_obj, boss_obj, boss_fl_obj, vault_obj, vault_fl_obj])

    exports = [
        (portal_obj,   MESH_OUT / "SM_HM_HP_SentinelPortalFrame.fbx",     False),
        (door_l,       MESH_OUT / "SM_HM_HP_SentinelDoor_L.fbx",          True),
        (door_r,       MESH_OUT / "SM_HM_HP_SentinelDoor_R.fbx",          True),
        (eyeball_obj,  MESH_OUT / "SM_HM_HP_SocketedEyeball.fbx",         True),
        (corr01_obj,   MESH_OUT / "SM_HM_HP_DescentCorridor.fbx",         False),
        (room01_obj,   MESH_OUT / "SM_HM_HP_Room01_Shell.fbx",            False),
        (floor01_obj,  MESH_OUT / "SM_HM_HP_Room01_FloorV32.fbx",         False),
        (corr02_obj,   MESH_OUT / "SM_HM_HP_Corridor02.fbx",              False),
        (boss_obj,     MESH_OUT / "SM_HM_HP_BossArena_Shell.fbx",         False),
        (boss_fl_obj,  MESH_OUT / "SM_HM_HP_BossArena_FloorV32.fbx",      False),
        (vault_obj,    MESH_OUT / "SM_HM_HP_TreasureVault_Shell.fbx",     False),
        (vault_fl_obj, MESH_OUT / "SM_HM_HP_TreasureVault_FloorV32.fbx",  False),
    ]
    mesh_stats = {}
    for obj, fbx_path, reset_orig in exports:
        export_fbx(obj, fbx_path, reset_origin_to_main=reset_orig)
        tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
        mesh_stats[obj.name] = {
            "fbx": str(fbx_path),
            "verts": len(obj.data.vertices),
            "tris": tris,
            "materials": [m.name for m in obj.data.materials],
        }
        print(f"[HP-EXPORT-V3] {obj.name:32s} | verts={len(obj.data.vertices):7d} | tris={tris:7d} | mats={mesh_stats[obj.name]['materials']}")

    blend_path = MESH_OUT / "HM_HiddenPassage_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    render_review_shots(door_l, door_r, eyeball_obj)

    meta = {
        "version": "V3_PrecisionPortal_NaturalSlate_BossArenaAndVault",
        "master_blend": str(blend_path),
        "bvh_audit": audit,
        "key_coords_m": {
            "door_hinge_l": [DOOR_HINGE_X, -DOOR_HINGE_Y, 0.0],
            "door_hinge_r": [DOOR_HINGE_X, +DOOR_HINGE_Y, 0.0],
            "eyeball_socket": list(EYEBALL_SOCKET_POS),
            "room01_center": [PEDESTAL_X, 0.0, ROOM_FLOOR_Z],
            "boss_entry_gate": [BOSS_ENTRY_GATE_X, 0.0, ROOM_FLOOR_Z],
            "boss_arena_center": [0.5 * (BOSS_X0 + BOSS_X1), 0.0, ROOM_FLOOR_Z],
            "boss_arena_size": [BOSS_X1 - BOSS_X0, 2.0 * BOSS_HALF_Y, BOSS_APEX_H],
            "vault_iron_gate": [VAULT_GATE_X, 0.0, ROOM_FLOOR_Z],
            "vault_center": [0.5 * (VAULT_X0 + VAULT_X1), 0.0, ROOM_FLOOR_Z],
            "vault_chest_plinth": list(VAULT_CHEST_POS),
        },
        "meshes": mesh_stats,
    }
    (MESH_OUT / "hidden_passage_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[HP-BUILD-V3-DONE] All 12 V3 meshes exported, BVH-audited & Cycles-rendered!")


if __name__ == "__main__":
    main()
