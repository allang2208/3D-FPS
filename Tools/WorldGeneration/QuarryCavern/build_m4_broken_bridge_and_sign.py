"""Blender 5.1 Builder for M4_ChasmTimberBridge Broken Middle Span + Bridgehead Warning Signboard.

Outputs:
  1. F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2/SM_CAV_T_M4_Kit.fbx
     - Replaces middle bridge section (X in ~830..1190 cm) with jagged splintered cantilevers,
       drooping snapped stringers/rails, and fallen chasm wreckage while keeping all 14 craggy cliff
       buttresses, abutments, diagonal trusses, East cliff bypass handrail, overhead beam, and chains.
     - Backup of intact bridge: F:/FPSGAMEData/ArtProduction/QuarryCavern/Backups/M4BrokenBridge_20261209/SM_CAV_T_M4_Kit.intact.fbx
  2. F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign/SM_CAV_M4_BridgeWarningSign.fbx
     - Grounded cut-limestone plinth (Z=-24..+24cm skirt) + weathered oak post/braces/eave + forged iron straps
       + 108x60.5cm front warning face mapped non-mirrored to T_CAV_M4_BridgeSign_{BC,N,ORM}.png.
  3. F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign/m4_broken_bridge_build_meta.json
  4. D:/FPS3D/FPSGAME/Work/M4BrokenBridge/preview_m4_broken_bridge.png & preview_m4_sign_closeup.png
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import sculpt_cavern_r12_kits as K12

TR_SRC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms")
V2_SRC   = TR_SRC / "RoomsV2"
SIGN_DIR = TR_SRC / "BridgeSign"
TEX_DIR  = SIGN_DIR / "Textures"
WORK_DIR = Path("D:/FPS3D/FPSGAME/Work/M4BrokenBridge")
SIGN_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR.mkdir(parents=True, exist_ok=True)

TERRAIN_FBX = V2_SRC / "SM_CAV_T_M4_Terrain.fbx"
SHELL_FBX   = V2_SRC / "SM_CAV_T_M4_Shell.fbx"
KIT_FBX     = V2_SRC / "SM_CAV_T_M4_Kit.fbx"
SIGN_FBX    = SIGN_DIR / "SM_CAV_M4_BridgeWarningSign.fbx"
META_JSON   = SIGN_DIR / "m4_broken_bridge_build_meta.json"

SIGN_LOC_XY = (430.0, 185.0)
SIGN_YAW_DEG = -152.0  # Front +X aims smoothly toward player approaching from (0..260, 0)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def load_fbx_as_ue_bvh(fbx_path: Path) -> tuple[BVHTree, list[float], list[float]]:
    """Import an FBX exported with axis_forward='-Y', axis_up='Z' and build a BVHTree in UE cm."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    ue_verts: list[Vector] = []
    ue_tris: list[tuple[int, int, int]] = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        me = obj.data
        me.calc_loop_triangles()
        mw = obj.matrix_world
        v_off = len(ue_verts)
        for v in me.vertices:
            wp = mw @ v.co
            ue_verts.append(Vector((wp.x * 100.0, -wp.y * 100.0, wp.z * 100.0)))
        for t in me.loop_triangles:
            ue_tris.append((v_off + t.vertices[0], v_off + t.vertices[2], v_off + t.vertices[1]))
    if not ue_verts:
        raise RuntimeError(f"Empty mesh in {fbx_path}")
    mn = [round(min(v[i] for v in ue_verts), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_verts), 2) for i in range(3)]
    return BVHTree.FromPolygons(ue_verts, ue_tris), mn, mx


def add_craggy_chasm_cliff_buttress_ue(bm_dst, center_ue, radii_ue, yaw_deg, seed_val, mat_idx=0):
    """Exact match to build_cavern_rooms_v2.py M4 craggy fractured cliff buttresses."""
    rng_r = random.Random(seed_val)
    res = bmesh.ops.create_icosphere(bm_dst, subdivisions=4, radius=1.0)
    verts_r = res["verts"]
    cuts = []
    for _ in range(14):
        a_c = rng_r.uniform(0.0, math.tau)
        el_c = rng_r.uniform(-0.62, 0.72)
        nx = math.cos(a_c) * math.cos(el_c)
        ny = math.sin(a_c) * math.cos(el_c)
        nz = math.sin(el_c)
        d_c = rng_r.uniform(0.56, 0.86)
        cuts.append((nx, ny, nz, d_c))
    yr = math.radians(yaw_deg)
    cy_r, sy_r = math.cos(yr), math.sin(yr)
    rx_u, ry_u, rz_u = radii_ue
    p1, p2, p3 = rng_r.uniform(0, 6.28), rng_r.uniform(0, 6.28), rng_r.uniform(0, 6.28)
    for v in verts_r:
        p = v.co.copy()
        for nx, ny, nz, d_c in cuts:
            dot_c = p.x * nx + p.y * ny + p.z * nz
            if dot_c > d_c:
                p.x -= (dot_c - d_c) * nx * 0.84
                p.y -= (dot_c - d_c) * ny * 0.84
                p.z -= (dot_c - d_c) * nz * 0.84
        strata = 0.14 * math.sin(p.z * 9.5 + p1) + 0.08 * math.cos(p.z * 19.0 + p.x * 4.5 + p2)
        ridge1 = 1.0 - abs(math.sin(p.x * 5.2 + p.y * 4.1 + p.z * 2.8 + p1))
        ridge2 = 1.0 - abs(math.cos(p.x * 9.8 - p.y * 8.4 + p.z * 5.6 + p3))
        crag = 0.78 + 0.24 * (ridge1 ** 1.6) + 0.13 * (ridge2 ** 1.8) + strata
        base_flare = 1.0 + 0.24 * max(0.0, -p.z)
        lx = p.x * crag * base_flare * rx_u
        ly = p.y * crag * base_flare * ry_u
        lz = p.z * (0.88 + 0.18 * ridge1) * rz_u
        wx_v = center_ue[0] + lx * cy_r - ly * sy_r
        wy_v = center_ue[1] + lx * sy_r + ly * cy_r
        wz_v = center_ue[2] + lz
        v.co = Vector((wx_v * 0.01, -wy_v * 0.01, wz_v * 0.01))
    for f in set(f for v in verts_r for f in v.link_faces):
        f.material_index = mat_idx
        f.smooth = False


def add_splinter_tongue_ue(bm, x_root: float, y_center: float, z_center: float,
                           dir_x: float, len_cm: float, w_y: float, h_z: float,
                           droop_deg: float, yaw_deg: float, mat_idx: int):
    """Sculpt a tapered jagged splintered wooden shard protruding from a snapped timber beam or plank."""
    # 8-vert tapered prism: thick square root at x_root -> razor-chiseled broken tip at x_root + dir_x * len_cm
    yr = math.radians(yaw_deg)
    pr = math.radians(droop_deg)
    # Build local verts in UE cm then transform
    hy0, hz0 = w_y * 0.5, h_z * 0.5
    hy1, hz1 = w_y * 0.14, h_z * 0.22
    pts_local = [
        # Root cap (x = -4 cm embedded cleanly inside host timber)
        (-4.0, -hy0, -hz0),
        (-4.0,  hy0, -hz0),
        (-4.0,  hy0,  hz0),
        (-4.0, -hy0,  hz0),
        # Jagged snapped tip (uneven X per corner for authentic wood tear!)
        (len_cm * 0.92, -hy1, -hz1 * 1.1),
        (len_cm * 1.06,  hy1, -hz1 * 0.8),
        (len_cm * 0.78,  hy1 * 0.7, hz1),
        (len_cm * 0.86, -hy1 * 0.8, hz1 * 0.9),
    ]
    cy, sy = math.cos(yr), math.sin(yr)
    cp, sp = math.cos(pr), math.sin(pr)
    vs = []
    for lx, ly, lz in pts_local:
        # Pitch downward along +local_x
        px = lx * cp + lz * sp
        pz = -lx * sp + lz * cp
        py = ly
        # Yaw
        rx = px * cy - py * sy
        ry = px * sy + py * cy
        wx = x_root + dir_x * rx
        wy = y_center + ry
        wz = z_center + pz
        vs.append(bm.verts.new((wx * 0.01, -wy * 0.01, wz * 0.01)))

    # Ensure positive winding for both dir_x=+1 and dir_x=-1
    quads = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]
    faces = []
    for q in quads:
        if dir_x < 0:
            q = tuple(reversed(q))
        f = bm.faces.new(tuple(vs[i] for i in q))
        f.material_index = mat_idx
        f.smooth = False
        faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def build_broken_m4_kit(sf4, sc4) -> dict:
    """Build middle-broken SM_CAV_T_M4_Kit.fbx with jagged cantilevered ends, drooping timber & abyss wreckage."""
    rng4 = random.Random(1044)
    bm = bmesh.new()

    # 1) All 14 craggy fractured chasm cliff buttresses (100% preserved from intact M4)
    chasm_buttresses = [
        ( 710.0, -645.0, -240.0, (195.0, 145.0, 265.0),  14.0, 4201),
        ( 985.0, -695.0, -210.0, (240.0, 165.0, 290.0), -18.0, 4202),
        (1275.0, -650.0, -250.0, (205.0, 150.0, 260.0),  22.0, 4203),
        ( 845.0, -590.0, -370.0, (175.0, 130.0, 195.0), -34.0, 4204),
        (1155.0, -595.0, -385.0, (180.0, 135.0, 190.0),  28.0, 4205),
        ( 765.0,  505.0, -295.0, (185.0, 115.0, 185.0),  -8.0, 4206),
        (1015.0,  520.0, -310.0, (215.0, 125.0, 195.0),  11.0, 4207),
        (1265.0,  505.0, -295.0, (185.0, 115.0, 185.0), -15.0, 4208),
        ( 560.0, -395.0, -255.0, (150.0, 155.0, 255.0),  32.0, 4209),
        ( 575.0,  375.0, -275.0, (135.0, 115.0, 210.0), -26.0, 4210),
        (1460.0, -395.0, -255.0, (150.0, 155.0, 255.0), -30.0, 4211),
        (1445.0,  375.0, -275.0, (135.0, 115.0, 210.0),  24.0, 4212),
        ( 790.0, -320.0, -455.0, (145.0, 120.0, 125.0),  41.0, 4213),
        (1230.0, -340.0, -465.0, (155.0, 125.0, 120.0), -47.0, 4214),
    ]
    for bc_x, bc_y, bc_z, b_rad, b_yaw, b_seed in chasm_buttresses:
        add_craggy_chasm_cliff_buttress_ue(bm, (bc_x, bc_y, bc_z), b_rad, b_yaw, b_seed, mat_idx=0)

    # 2) Masonry abutments, buried approach aprons & intact diagonal oak truss struts (reaching X=805 & X=1215)
    for ax in (535.0, 1485.0):
        K12.add_box_ue(bm, (ax, 0.0, -185.0), (120.0, 535.0, 350.0), mat_idx=0, bevel_cm=2.2)
        ap_x = ax - 42.0 if ax < 1000 else ax + 42.0
        K12.add_box_ue(
            bm, (ap_x, 0.0, -3.5), (65.0, 490.0, 12.0),
            rot_pyr=(3.5 if ax < 1000 else -3.5, 0.0, 0.0), mat_idx=1, bevel_cm=0.6
        )
        for sy in (-215.0, 215.0):
            dx_s = 270.0 if ax < 1000 else -270.0
            K12.add_beam_ue(bm, (ax, sy, -265.0), (ax + dx_s, sy, -24.0), 26.0, 26.0, mat_idx=1, bevel_cm=0.6)
            K12.add_box_ue(bm, (ax + dx_s * 0.92, sy, -22.0), (34.0, 34.0, 22.0), mat_idx=3, bevel_cm=0.3)

    # 3) BROKEN Longitudinal Stringers (staggered fracture X per beam + jagged splinter tongues!)
    #    Clear severed void: Entry tips max ~886, Exit tips min ~1134 -> Air Wall [962..1058] has >=76cm clearance!
    entry_str_breaks = {-215.0: 842.0, -105.0: 816.0, 105.0: 854.0, 215.0: 832.0}
    exit_str_breaks  = {-215.0: 1176.0, -105.0: 1206.0, 105.0: 1164.0, 215.0: 1188.0}
    for sy in (-215.0, -105.0, 105.0, 215.0):
        ex_b = entry_str_breaks[sy]
        ox_b = exit_str_breaks[sy]
        # Entry cantilever stringer
        K12.add_beam_ue(bm, (490.0, sy, -18.0), (ex_b, sy, -18.5), 22.0, 28.0, mat_idx=1, bevel_cm=0.5)
        # 3 jagged splinter tongues protruding from entry break end
        add_splinter_tongue_ue(bm, ex_b, sy - 5.0, -13.0, +1.0, 28.0, 11.0, 13.0, droop_deg=7.0,  yaw_deg=-4.0, mat_idx=1)
        add_splinter_tongue_ue(bm, ex_b, sy + 5.5, -24.0, +1.0, 34.0, 12.0, 14.0, droop_deg=13.0, yaw_deg=+3.5, mat_idx=1)
        add_splinter_tongue_ue(bm, ex_b, sy,       -18.0, +1.0, 19.0, 16.0, 11.0, droop_deg=4.0,  yaw_deg=0.0,  mat_idx=1)

        # Exit cantilever stringer
        K12.add_beam_ue(bm, (ox_b, sy, -18.5), (1530.0, sy, -18.0), 22.0, 28.0, mat_idx=1, bevel_cm=0.5)
        # 3 jagged splinter tongues protruding from exit break end
        add_splinter_tongue_ue(bm, ox_b, sy + 5.0, -13.0, -1.0, 27.0, 11.0, 13.0, droop_deg=8.0,  yaw_deg=+4.5, mat_idx=1)
        add_splinter_tongue_ue(bm, ox_b, sy - 5.5, -24.0, -1.0, 33.0, 12.0, 14.0, droop_deg=14.0, yaw_deg=-3.0, mat_idx=1)
        add_splinter_tongue_ue(bm, ox_b, sy,       -18.0, -1.0, 18.0, 16.0, 11.0, droop_deg=5.0,  yaw_deg=0.0,  mat_idx=1)

    # 3b) Two Dramatic Drooping Snapped Inner Stringers plunging steeply into the chasm (held by twisted iron!)
    # Entry side (sy=-105, from X=816 down to X=896, Z=-158)
    K12.add_box_ue(bm, (814.0, -105.0, -20.0), (26.0, 28.0, 20.0), rot_pyr=(12.0, 4.0, 0.0), mat_idx=3, bevel_cm=0.3)
    K12.add_beam_ue(bm, (814.0, -105.0, -22.0), (892.0, -112.0, -155.0), 20.0, 24.0, mat_idx=1, bevel_cm=0.45)
    add_splinter_tongue_ue(bm, 890.0, -112.0, -153.0, +1.0, 28.0, 14.0, 14.0, droop_deg=58.0, yaw_deg=-6.0, mat_idx=1)
    # Two torn planks still clinging askew to the drooping entry beam
    K12.add_box_ue(bm, (845.0, -118.0, -68.0), (26.0, 148.0, 6.5), rot_pyr=(-56.0, 12.0, 8.0), mat_idx=2, bevel_cm=0.3)
    K12.add_box_ue(bm, (872.0, -92.0, -114.0), (24.0, 118.0, 6.5), rot_pyr=(-62.0, -16.0, -9.0), mat_idx=2, bevel_cm=0.3)

    # Exit side (sy=+105, from X=1164 down to X=1092, Z=-148)
    K12.add_box_ue(bm, (1166.0, 105.0, -20.0), (26.0, 28.0, 20.0), rot_pyr=(-14.0, -5.0, 0.0), mat_idx=3, bevel_cm=0.3)
    K12.add_beam_ue(bm, (1166.0, 105.0, -22.0), (1094.0, 114.0, -148.0), 20.0, 24.0, mat_idx=1, bevel_cm=0.45)
    add_splinter_tongue_ue(bm, 1096.0, 114.0, -146.0, -1.0, 26.0, 14.0, 14.0, droop_deg=56.0, yaw_deg=+5.0, mat_idx=1)
    K12.add_box_ue(bm, (1134.0, 118.0, -72.0), (25.0, 136.0, 6.5), rot_pyr=(58.0, -11.0, -7.0), mat_idx=2, bevel_cm=0.3)

    # 4) Split Under-Deck Sheathing (solid walkable backing on intact spans ONLY, zero gap bleed!)
    K12.add_box_ue(bm, (660.25, 0.0, -5.2), (295.5, 468.0, 4.2), mat_idx=1, bevel_cm=0.3)   # X in [512.5 .. 808.0]
    K12.add_box_ue(bm, (1359.75, 0.0, -5.2), (295.5, 468.0, 4.2), mat_idx=1, bevel_cm=0.3)  # X in [1212.0 .. 1507.5]

    # 5) Deck Planks: Intact Walkable Approaches + Shattered Split Edge Planks!
    n_bp = 32
    for pi in range(n_bp):
        px = lerp(515.0, 1505.0, (pi + 0.5) / n_bp)
        # Preserve exact RNG draws on intact planks
        uy_j = rng4.uniform(-4.0, 4.0)
        uz_j = rng4.uniform(-0.5, 0.5)
        uw_j = rng4.uniform(474.0, 492.0)
        rp_j = rng4.uniform(-0.6, 0.6)
        ry_j = rng4.uniform(-0.8, 0.8)

        if pi <= 9 or pi >= 22:
            # Fully intact solid bridge planks (Entry X <= 809, Exit X >= 1211)
            K12.add_box_ue(
                bm, (px, uy_j, -0.8 + uz_j), (28.0, uw_j, 7.0),
                rot_pyr=(rp_j, ry_j, 0.0), mat_idx=2, bevel_cm=0.35
            )
        elif pi == 10:
            # Entry fracture lip #1 (px ~ 839.8): torn open in middle, jagged split left & right halves drooping!
            K12.add_box_ue(bm, (px - 2.0, -142.0, -2.6), (27.5, 206.0, 7.0), rot_pyr=(-4.5, -2.8, 3.2), mat_idx=2, bevel_cm=0.35)
            K12.add_box_ue(bm, (px + 1.5,  136.0, -3.2), (27.5, 214.0, 7.0), rot_pyr=(-6.2,  3.4, -2.8), mat_idx=2, bevel_cm=0.35)
            add_splinter_tongue_ue(bm, px + 11.0, -185.0, -3.0, +1.0, 22.0, 22.0, 6.5, droop_deg=11.0, yaw_deg=-5.0, mat_idx=2)
            add_splinter_tongue_ue(bm, px + 13.0,  165.0, -3.5, +1.0, 24.0, 24.0, 6.5, droop_deg=14.0, yaw_deg=+4.0, mat_idx=2)
        elif pi == 11:
            # Entry outer jagged plank stubs clinging to outer stringers (px ~ 868)
            K12.add_box_ue(bm, (px - 6.0, -182.0, -7.2), (25.0, 122.0, 6.8), rot_pyr=(-11.5, -6.0, 5.5), mat_idx=2, bevel_cm=0.3)
            K12.add_box_ue(bm, (px - 4.0,  176.0, -8.0), (25.0, 134.0, 6.8), rot_pyr=(-13.0,  5.5, -6.0), mat_idx=2, bevel_cm=0.3)
        elif pi == 21:
            # Exit fracture lip #1 (px ~ 1180.2): jagged split halves drooping into chasm!
            K12.add_box_ue(bm, (px + 1.5, -138.0, -3.0), (27.5, 210.0, 7.0), rot_pyr=(5.8,  3.2, -2.5), mat_idx=2, bevel_cm=0.35)
            K12.add_box_ue(bm, (px - 2.0,  144.0, -2.5), (27.5, 202.0, 7.0), rot_pyr=(4.2, -2.6,  3.0), mat_idx=2, bevel_cm=0.35)
            add_splinter_tongue_ue(bm, px - 12.0, -170.0, -3.2, -1.0, 23.0, 22.0, 6.5, droop_deg=12.0, yaw_deg=+4.0, mat_idx=2)
            add_splinter_tongue_ue(bm, px - 11.0,  188.0, -2.8, -1.0, 21.0, 23.0, 6.5, droop_deg=10.0, yaw_deg=-5.0, mat_idx=2)
        elif pi == 20:
            # Exit outer jagged plank stubs clinging to outer stringers (px ~ 1152)
            K12.add_box_ue(bm, (px + 5.0, -174.0, -7.8), (25.0, 128.0, 6.8), rot_pyr=(12.5, 5.0, -5.5), mat_idx=2, bevel_cm=0.3)
            K12.add_box_ue(bm, (px + 6.0,  184.0, -6.8), (25.0, 116.0, 6.8), rot_pyr=(10.5, -5.5, 4.8), mat_idx=2, bevel_cm=0.3)
        # pi = 12..19 -> COMPLETELY GONE (dramatic ~310..360 cm chasm void!)

    # 6) Shattered Bridge Guardrails (sy = +-232): center posts gone, snapped sagging rail ends!
    for sy in (-232.0, 232.0):
        # Entry side top & mid rails with staggered break lengths
        ex_top = 816.0 if sy < 0 else 838.0
        ex_mid = 834.0 if sy < 0 else 804.0
        K12.add_beam_ue(bm, (520.0, sy, 98.0), (ex_top, sy, 94.0), 13.0, 14.0, mat_idx=1, bevel_cm=0.35)
        K12.add_beam_ue(bm, (520.0, sy, 52.0), (ex_mid, sy, 49.0),  9.5, 10.5, mat_idx=1, bevel_cm=0.25)
        # Drooping snapped rail stubs hanging from entry break ends
        K12.add_beam_ue(bm, (ex_top - 4.0, sy, 94.0), (ex_top + 48.0, sy + (6.0 if sy < 0 else -6.0), 48.0), 11.5, 12.5, mat_idx=1, bevel_cm=0.3)
        add_splinter_tongue_ue(bm, ex_mid, sy, 49.0, +1.0, 24.0, 9.0, 9.5, droop_deg=18.0, yaw_deg=0.0, mat_idx=1)

        # Exit side top & mid rails
        ox_top = 1200.0 if sy < 0 else 1182.0
        ox_mid = 1184.0 if sy < 0 else 1212.0
        K12.add_beam_ue(bm, (ox_top, sy, 94.0), (1500.0, sy, 98.0), 13.0, 14.0, mat_idx=1, bevel_cm=0.35)
        K12.add_beam_ue(bm, (ox_mid, sy, 49.0), (1500.0, sy, 52.0),  9.5, 10.5, mat_idx=1, bevel_cm=0.25)
        # Drooping snapped rail stubs hanging from exit break ends
        K12.add_beam_ue(bm, (ox_top + 4.0, sy, 94.0), (ox_top - 44.0, sy + (5.0 if sy < 0 else -5.0), 52.0), 11.5, 12.5, mat_idx=1, bevel_cm=0.3)
        add_splinter_tongue_ue(bm, ox_mid, sy, 49.0, -1.0, 23.0, 9.0, 9.5, droop_deg=20.0, yaw_deg=0.0, mat_idx=1)

        # Guardrail posts (center post at 1010 removed; inner edge posts 772 & 1248 slightly stressed inward!)
        for px, lean_x in [(535.0, 0.0), (772.0, +7.5), (1248.0, -7.5), (1485.0, 0.0)]:
            K12.add_beam_ue(bm, (px, sy, -28.0), (px + lean_x, sy, 114.0), 16.0, 16.0, mat_idx=1, bevel_cm=0.4)
            K12.add_box_ue(bm, (px + lean_x * 0.85, sy, 100.0), (20.0, 20.0, 12.0), mat_idx=3, bevel_cm=0.25)
            K12.add_box_ue(bm, (px + lean_x * 0.20, sy, 10.0),  (20.0, 20.0, 12.0), mat_idx=3, bevel_cm=0.25)

    # 7) Fallen Shattered Bridge Wreckage resting solidly on deep chasm floor / talus (Z ~ -470..-520)
    wreckage_planks = [
        ( 930.0, -180.0, 240.0, 28.0, 7.5, (14.0,  28.0,  11.0)),
        (1065.0,  -95.0, 210.0, 28.0, 7.5, (-9.0, -42.0,  16.0)),
        ( 985.0,  140.0, 265.0, 28.0, 7.5, (18.0,  64.0,  -8.0)),
        (1110.0, -245.0, 185.0, 26.0, 7.0, (-12.0, 19.0, -14.0)),
        ( 875.0,   65.0, 225.0, 26.0, 7.0, (8.0,  -55.0,  19.0)),
        (1025.0,   15.0, 310.0, 22.0, 24.0, (16.0, -22.0, 12.0)),  # Fallen snapped stringer chunk
        ( 955.0, -290.0, 155.0, 16.0, 16.0, (22.0,  47.0, -9.0)),  # Fallen center guardrail post
    ]
    for wx, wy, wlen, ww, wh, wrot in wreckage_planks:
        fz_w = sf4(wx, wy, -490.0)
        m_id = 1 if wh > 12.0 else 2
        K12.add_box_ue(bm, (wx, wy, fz_w + wh * 0.45), (wlen, ww, wh), rot_pyr=wrot, mat_idx=m_id, bevel_cm=0.4)

    # 8) East cliff rock-shelf curb & stone-footed handrail along Y = +435 (100% preserved intact bypass!)
    K12.add_beam_ue(bm, (575.0, 435.0, sf4(575, 435) + 92.0), (1445.0, 435.0, sf4(1445, 435) + 92.0), 12.0, 13.0, mat_idx=1, bevel_cm=0.3)
    K12.add_beam_ue(bm, (575.0, 435.0, sf4(575, 435) + 48.0), (1445.0, 435.0, sf4(1445, 435) + 48.0),  9.0, 10.0, mat_idx=1, bevel_cm=0.25)
    for px in (590.0, 870.0, 1150.0, 1430.0):
        fz_e = sf4(px, 435.0)
        K12.add_box_ue(bm, (px, 435.0, fz_e - 8.0), (34.0, 34.0, 38.0), mat_idx=0, bevel_cm=1.2)
        K12.add_beam_ue(bm, (px, 435.0, fz_e + 6.0), (px, 435.0, fz_e + 104.0), 15.0, 15.0, mat_idx=1, bevel_cm=0.4)
        K12.add_box_ue(bm, (px, 435.0, fz_e + 12.0), (20.0, 20.0, 10.0), mat_idx=3, bevel_cm=0.2)

    # 9) Overhead chasm timber winch beam + 6 hanging chains + 2 snapped center bridge-support chains
    K12.add_beam_ue(bm, (1010.0, -760.0, 620.0), (1010.0, 760.0, 620.0), 34.0, 38.0, mat_idx=1, bevel_cm=0.7)
    for cx, cy, z_end in [
        (780, -340, 270), (1240, -340, 290), (960, 310, 310),
        (1120, -450, 240), (1010, -220, 340), (1010, 220, 360),
    ]:
        cz_h = sc4(cx, cy, 0.0)
        K12.add_chain_span(bm, (cx, cy, cz_h + 25.0), (cx, cy, z_end), link_r=4.6, segs=6, mat_idx=3, sag_cm=0.0)
    # Two snapped iron chains dangling directly from the overhead beam (Z=620) down to Z=260..290 over the break!
    K12.add_chain_span(bm, (1010.0, -165.0, 608.0), (1010.0, -165.0, 275.0), link_r=4.4, segs=6, mat_idx=3, sag_cm=0.0)
    K12.add_chain_span(bm, (1010.0,  165.0, 608.0), (1010.0,  165.0, 250.0), link_r=4.4, segs=6, mat_idx=3, sag_cm=0.0)

    meta, _ = K12.export_r12_kit(
        bm, "SM_CAV_T_M4_Kit", KIT_FBX,
        ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"],
        floor_z_fn=lambda x, y: sf4(x, y),
    )
    return meta


def add_uv_box_ue(bm, uv_lay, center_ue, size_ue, u_range, v_range,
                  rot_pyr=(0.0, 0.0, 0.0), bevel_cm=0.0, front_uv_override=None):
    """Add a UE-cm box to BMesh with clean per-face UV mapping inside [u_range] x [v_range].
    If front_uv_override=(u0, u1, v0, v1) is given, the +X front face receives exact non-mirrored
    (UE +Y -> u0 left, UE -Y -> u1 right, UE +Z -> v1 top, UE -Z -> v0 bottom) mapping!
    """
    bm_tmp = bmesh.new()
    bmesh.ops.create_cube(bm_tmp, size=1.0)
    sx, sy, sz = size_ue
    for v in bm_tmp.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    if bevel_cm > 0.05 and front_uv_override is None:
        bmesh.ops.bevel(
            bm_tmp, geom=list(bm_tmp.edges), offset=bevel_cm,
            offset_type="OFFSET", segments=1, affect="EDGES", clamp_overlap=True,
        )

    # Rotation in UE cm: Pitch (Y), Yaw (Z), Roll (X)
    p_r, y_r, r_r = math.radians(rot_pyr[0]), math.radians(rot_pyr[1]), math.radians(rot_pyr[2])
    m_rot = Matrix.Rotation(y_r, 3, "Z") @ Matrix.Rotation(p_r, 3, "Y") @ Matrix.Rotation(r_r, 3, "X")
    c_ue = Vector(center_ue)

    # Pre-store local coords for UV projection
    local_pos = {v: v.co.copy() for v in bm_tmp.verts}
    vmap = {}
    for v in bm_tmp.verts:
        p_ue = (m_rot @ v.co) + c_ue
        vmap[v] = bm.verts.new((p_ue.x * 0.01, -p_ue.y * 0.01, p_ue.z * 0.01))

    u0, u1 = u_range
    v0, v1 = v_range
    for f in bm_tmp.faces:
        n_loc = f.normal.copy()
        # Reverse winding because Blender Y = -UE Y flips handedness!
        verts_dst = tuple(vmap[v] for v in reversed(f.verts))
        nf = bm.faces.new(verts_dst)
        nf.material_index = 0
        nf.smooth = False
        src_verts = list(reversed(f.verts))

        if front_uv_override is not None and n_loc.x > 0.85:
            fu0, fu1, fv0, fv1 = front_uv_override
            for lp, sv in zip(nf.loops, src_verts):
                lp_co = local_pos[sv]
                # UE +Y = viewer LEFT (fu0), UE -Y = viewer RIGHT (fu1), UE +Z = TOP (fv1)
                tu = (0.5 * sy - lp_co.y) / max(1e-5, sy)
                tv = (lp_co.z + 0.5 * sz) / max(1e-5, sz)
                lp[uv_lay].uv = (lerp(fu0, fu1, tu), lerp(fv0, fv1, tv))
        else:
            ax, ay, az = abs(n_loc.x), abs(n_loc.y), abs(n_loc.z)
            for lp, sv in zip(nf.loops, src_verts):
                lp_co = local_pos[sv]
                if ax >= ay and ax >= az:
                    tu = (lp_co.y + 0.5 * sy) / max(1e-5, sy)
                    tv = (lp_co.z + 0.5 * sz) / max(1e-5, sz)
                elif ay >= ax and ay >= az:
                    tu = (lp_co.x + 0.5 * sx) / max(1e-5, sx)
                    tv = (lp_co.z + 0.5 * sz) / max(1e-5, sz)
                else:
                    tu = (lp_co.x + 0.5 * sx) / max(1e-5, sx)
                    tv = (lp_co.y + 0.5 * sy) / max(1e-5, sy)
                tu = max(0.0, min(1.0, tu))
                tv = max(0.0, min(1.0, tv))
                lp[uv_lay].uv = (lerp(u0, u1, tu), lerp(v0, v1, tv))
    bm_tmp.free()


def build_bridge_warning_sign() -> dict:
    """Build SM_CAV_M4_BridgeWarningSign.fbx with exact non-mirrored UV mapping to T_CAV_M4_BridgeSign_{BC,N,ORM}."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    UV_FRONT = (0.004, 0.996, 0.444, 0.996)
    UV_WOOD  = (0.015, 0.485, 0.015, 0.425)
    UV_IRON  = (0.515, 0.735, 0.015, 0.425)
    UV_STONE = (0.765, 0.985, 0.015, 0.425)

    # 1) Grounded Cut-Limestone Plinth (deep -24cm underground skirt -> zero floating on rocky ground!)
    add_uv_box_ue(bm, uv_lay, (-6.5, 0.0, 0.0), (46.0, 48.0, 48.0), UV_STONE[:2], UV_STONE[2:], bevel_cm=2.2)
    # Stepped chamfered limestone collar around post base (Z = 22..30cm)
    add_uv_box_ue(bm, uv_lay, (-6.5, 0.0, 26.0), (31.0, 32.0, 8.0), UV_STONE[:2], UV_STONE[2:], bevel_cm=1.2)
    # Forged-iron post-shoe collar bolted into limestone plinth
    add_uv_box_ue(bm, uv_lay, (-6.5, 0.0, 33.5), (19.5, 19.5, 9.0), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.45)

    # 2) Heavy Rough-Hewn Oak Main Post (Z = 24..192 cm, behind board at X = -6.5 cm)
    add_uv_box_ue(bm, uv_lay, (-6.5, 0.0, 108.0), (15.0, 15.0, 168.0), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.6)

    # 3) Diagonal Timber Knee Braces supporting signboard laterally (+Y and -Y) — tucked cleanly INTO post sides!
    add_uv_box_ue(bm, uv_lay, (-5.5, -17.5, 102.0), (8.5, 31.0, 8.5), UV_WOOD[:2], UV_WOOD[2:], rot_pyr=(0.0, 0.0, -42.0), bevel_cm=0.4)
    add_uv_box_ue(bm, uv_lay, (-5.5,  17.5, 102.0), (8.5, 31.0, 8.5), UV_WOOD[:2], UV_WOOD[2:], rot_pyr=(0.0, 0.0,  42.0), bevel_cm=0.4)
    # Rear-to-front support corbel bracket tucked cleanly between post front & bottom frame rail
    add_uv_box_ue(bm, uv_lay, (-1.8, 0.0, 105.0), (14.5, 9.5, 16.0), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.5)

    # 4) Main Signboard Panel (108 x 60.5 x 5.2 cm, centered at X = +0.6 cm -> FRONT face at X = +3.2 cm!)
    #    Aspect ratio: 108.0 / 60.5 = 1.7851 == texture 2048 / 1146 = 1.7871 -> 1:1 square texels!
    add_uv_box_ue(
        bm, uv_lay, (0.6, 0.0, 146.25), (5.2, 108.0, 60.5),
        UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.0, front_uv_override=UV_FRONT,
    )

    # 5) Beveled Outer Oak Frame Molding around the board perimeter (3D depth without covering text!)
    # Top rail, bottom rail, left stile, right stile
    add_uv_box_ue(bm, uv_lay, (1.2, 0.0, 178.4), (6.8, 114.8, 4.4), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.45)
    add_uv_box_ue(bm, uv_lay, (1.2, 0.0, 114.1), (6.8, 114.8, 4.4), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.45)
    add_uv_box_ue(bm, uv_lay, (1.2, -55.4, 146.25), (6.8, 4.4, 60.5), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.45)
    add_uv_box_ue(bm, uv_lay, (1.2,  55.4, 146.25), (6.8, 4.4, 60.5), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.45)

    # 6) Rear Cross-Battens & Forged Iron Mounting Straps (360-degree solid craftsmanship!)
    for by in (-36.0, 36.0):
        add_uv_box_ue(bm, uv_lay, (-3.6, by, 146.25), (4.0, 10.5, 58.0), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.35)
    for bz in (130.0, 162.5):
        # Horizontal forged-iron clamp strap wrapping behind post and across rear battens
        add_uv_box_ue(bm, uv_lay, (-14.5, 0.0, bz), (1.8, 22.0, 5.2), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.2)
        for sy_b in (-8.5, 8.5):
            add_uv_box_ue(bm, uv_lay, (-7.2, sy_b, bz), (15.5, 1.8, 5.2), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.15)
            # Raised 3D bolt head on back strap
            add_uv_box_ue(bm, uv_lay, (-15.8, sy_b * 0.72, bz), (2.2, 2.8, 2.8), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.2)

    # 7) 3D Forged-Iron Corner Strap Wraps on outer frame corners (matches painted front L-brackets!)
    for cy_s in (-1.0, 1.0):
        for cz_s in (-1.0, 1.0):
            yc = cy_s * 54.5
            zc = 146.25 + cz_s * 30.8
            add_uv_box_ue(bm, uv_lay, (1.4, yc - cy_s * 4.5, zc + cz_s * 1.6), (7.6, 13.5, 2.4), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.2)
            add_uv_box_ue(bm, uv_lay, (1.4, yc + cy_s * 1.4, zc - cz_s * 4.5), (7.6, 2.4, 13.5), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.2)

    # 8) Pitched Overhanging Timber Drip-Eave Roof Cap (sheds cave water over the warning face!)
    # Front roof slope + rear slope + ridge beam
    add_uv_box_ue(bm, uv_lay, (2.5, 0.0, 189.0), (24.0, 126.0, 4.4), UV_WOOD[:2], UV_WOOD[2:], rot_pyr=(-16.0, 0.0, 0.0), bevel_cm=0.45)
    add_uv_box_ue(bm, uv_lay, (-14.5, 0.0, 189.0), (19.0, 126.0, 4.4), UV_WOOD[:2], UV_WOOD[2:], rot_pyr=(18.0, 0.0, 0.0), bevel_cm=0.45)
    add_uv_box_ue(bm, uv_lay, (-6.2, 0.0, 193.5), (7.5, 128.0, 5.2), UV_WOOD[:2], UV_WOOD[2:], bevel_cm=0.4)
    # Iron ridge straps across the eave cap
    for ry_s in (-46.0, 0.0, 46.0):
        add_uv_box_ue(bm, uv_lay, (-6.2, ry_s, 196.4), (9.0, 4.2, 1.4), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.15)

    # 9) Small Forged-Iron Side Lantern Hook on left side of post (storytelling silhouette detail)
    add_uv_box_ue(bm, uv_lay, (-6.5, -14.5, 166.0), (2.4, 16.0, 2.4), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.2)
    add_uv_box_ue(bm, uv_lay, (-6.5, -21.8, 169.5), (2.4, 2.4, 8.0), UV_IRON[:2], UV_IRON[2:], bevel_cm=0.2)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("SM_CAV_M4_BridgeWarningSign")
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_CAV_M4_BridgeWarningSign")
    me.materials.append(mat)
    me.update()

    obj = bpy.data.objects.new("SM_CAV_M4_BridgeWarningSign", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(SIGN_FBX), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    mn = [round(min(v[i] for v in ue_v), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_v), 2) for i in range(3)]
    return {
        "name": "SM_CAV_M4_BridgeWarningSign",
        "fbx": str(SIGN_FBX),
        "min_cm": mn,
        "max_cm": mx,
        "size_cm": [round(mx[i] - mn[i], 2) for i in range(3)],
        "tris": len(me.loop_triangles),
    }


def make_pbr_mat_sign(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(TEX_DIR / "T_CAV_M4_BridgeSign_BC.png"))
    nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(TEX_DIR / "T_CAV_M4_BridgeSign_ORM.png"))
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = bpy.data.images.load(str(TEX_DIR / "T_CAV_M4_BridgeSign_N.png"))
    tex_n.image.colorspace_settings.name = "Non-Color"
    # Convert DirectX normal (-Y) to Blender OpenGL (+Y) for accurate Eevee preview!
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
    nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_flat_mat(name: str, rgba, rough: float = 0.8, metal: float = 0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return mat


def render_verification_previews(sign_z_cm: float):
    """Render two fast Eevee visual QA shots: Signboard Close-up + M4 Broken Bridge Approach."""
    def setup_scene():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.resolution_x = 1280
        sc.render.resolution_y = 720
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.exposure = 0.4
        world = bpy.data.worlds.new("W")
        sc.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (0.04, 0.05, 0.065, 1.0)
        bg.inputs["Strength"].default_value = 0.7
        return sc

    def look_at(cam_obj, target_bl):
        direction = Vector(target_bl) - cam_obj.location
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Shot 1: Signboard Close-up (verifies non-mirrored text, proportions, bevels, plinth, brackets)
    sc = setup_scene()
    bpy.ops.import_scene.fbx(filepath=str(SIGN_FBX))
    sign_mat = make_pbr_mat_sign("M_SignPreview")
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(sign_mat)

    # Studio warm-torch key + cool cave fill + rim
    for lname, loc, energy, col, rad in [
        ("Key",  (2.2, -1.1, 2.3), 180.0, (1.0, 0.88, 0.72), 0.7),
        ("Fill", (2.0,  1.6, 1.5),  70.0, (0.65, 0.78, 1.0), 1.0),
        ("Rim",  (-1.8, 0.8, 2.6), 110.0, (0.75, 0.85, 1.0), 0.6),
    ]:
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.color = col
        ld.size = rad
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        bpy.context.collection.objects.link(lo)
        look_at(lo, (0.0, 0.0, 1.25))

    cd = bpy.data.cameras.new("CamSign")
    cd.lens = 42.0
    co = bpy.data.objects.new("CamSign", cd)
    co.location = (3.45, -0.45, 1.15)
    bpy.context.collection.objects.link(co)
    look_at(co, (0.0, 0.0, 0.98))
    sc.camera = co
    sc.render.filepath = str(WORK_DIR / "preview_m4_sign_closeup.png")
    bpy.ops.render.render(write_still=True)

    # Shot 2: Full M4 Broken Bridge Approach + Bridgehead Sign + East Bypass
    sc = setup_scene()
    sc.view_settings.exposure = -0.35
    bpy.ops.import_scene.fbx(filepath=str(TERRAIN_FBX))
    m_terr = make_flat_mat("M_Terr", (0.24, 0.23, 0.21, 1.0), 0.90)
    for obj in list(bpy.data.objects):
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(m_terr)

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(KIT_FBX))
    m_rock = make_flat_mat("M_Rock", (0.22, 0.21, 0.20, 1.0), 0.88)
    m_wood = make_flat_mat("M_Wood", (0.22, 0.16, 0.11, 1.0), 0.78)
    m_plank = make_flat_mat("M_Plank", (0.31, 0.23, 0.16, 1.0), 0.76)
    m_iron = make_flat_mat("M_Iron", (0.18, 0.18, 0.20, 1.0), 0.42, 0.85)
    slot_mats = {"MineRock": m_rock, "DarkWood": m_wood, "DeckPlank": m_plank, "ScaleIron": m_iron}
    for obj in set(bpy.data.objects) - before:
        if obj.type == "MESH":
            for i, sm in enumerate(obj.data.materials):
                if sm is not None:
                    for k, v in slot_mats.items():
                        if k in sm.name:
                            obj.data.materials[i] = v

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(SIGN_FBX))
    sign_mat2 = make_pbr_mat_sign("M_SignWorld")
    for obj in set(bpy.data.objects) - before:
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(sign_mat2)
            # Place in Blender coords: UE (x, y, z) -> Blender (x*0.01, -y*0.01, z*0.01), UE Yaw -> Blender -Yaw!
            obj.location = (SIGN_LOC_XY[0] * 0.01, -SIGN_LOC_XY[1] * 0.01, sign_z_cm * 0.01)
            obj.rotation_euler = (0.0, 0.0, math.radians(-SIGN_YAW_DEG))

    # Semi-transparent crimson air-wall visualization wireframe/plane ONLY in Blender preview (not in FBX!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(10.10, -0.25, 1.40))
    aw_obj = bpy.context.active_object
    aw_obj.scale = (0.96, 7.30, 3.80)
    m_aw = bpy.data.materials.new("M_AirWallGuide")
    m_aw.use_nodes = True
    m_aw.blend_method = "BLEND"
    bsdf_aw = m_aw.node_tree.nodes.get("Principled BSDF")
    bsdf_aw.inputs["Base Color"].default_value = (0.85, 0.12, 0.10, 1.0)
    bsdf_aw.inputs["Alpha"].default_value = 0.14
    bsdf_aw.inputs["Emission Color"].default_value = (0.95, 0.15, 0.12, 1.0)
    bsdf_aw.inputs["Emission Strength"].default_value = 0.6
    aw_obj.data.materials.append(m_aw)

    # Cave lighting matching M4's warm bridge light + cool chasm glow
    for lname, loc_ue, energy, col in [
        ("BridgeKey", (520,   40, 380), 2200.0, (1.0, 0.86, 0.68)),
        ("ChasmGlow", (1010, -140, -140), 2800.0, (0.45, 0.68, 1.0)),
        ("ExitFill",  (1380,  80, 340), 2200.0, (0.95, 0.84, 0.70)),
        ("BypassRim", (1010, 560, 290), 1600.0, (0.68, 0.80, 1.0)),
    ]:
        ld = bpy.data.lights.new(lname, "POINT")
        ld.energy = energy
        ld.color = col
        ld.shadow_soft_size = 1.2
        lo = bpy.data.objects.new(lname, ld)
        lo.location = (loc_ue[0] * 0.01, -loc_ue[1] * 0.01, loc_ue[2] * 0.01)
        bpy.context.collection.objects.link(lo)

    cd2 = bpy.data.cameras.new("CamBridge")
    cd2.lens = 24.0
    co2 = bpy.data.objects.new("CamBridge", cd2)
    # FPS approach view from entry landing showing bridgehead sign, broken chasm gap & far deck!
    co2.location = (0.75, 0.20, 2.05)
    bpy.context.collection.objects.link(co2)
    look_at(co2, (9.60, -0.45, 0.10))
    sc.camera = co2
    sc.render.filepath = str(WORK_DIR / "preview_m4_broken_bridge.png")
    bpy.ops.render.render(write_still=True)


def main():
    terr_bvh, t_mn, t_mx = load_fbx_as_ue_bvh(TERRAIN_FBX)
    shell_bvh, s_mn, s_mx = load_fbx_as_ue_bvh(SHELL_FBX)
    print(f"[M4-BVH] Terrain={t_mn}..{t_mx} | Shell={s_mn}..{s_mx}", flush=True)

    def sf4(x: float, y: float, z_hint: float = 0.0) -> float:
        hp, _, _, _ = terr_bvh.ray_cast(Vector((x, y, z_hint + 320.0)), Vector((0.0, 0.0, -1.0)), 1100.0)
        return float(hp.z) if hp is not None else z_hint

    def sc4(x: float, y: float, z_from: float = 0.0) -> float:
        hc, _, _, _ = shell_bvh.ray_cast(Vector((x, y, z_from + 120.0)), Vector((0.0, 0.0, 1.0)), 1800.0)
        return float(hc.z) if hc is not None else (z_from + 760.0)

    # Probe exact terrain elevation at bridgehead signboard footprint (5-point ground check!)
    sx, sy = SIGN_LOC_XY
    pts5 = [(sx, sy), (sx - 24, sy), (sx + 24, sy), (sx, sy - 24), (sx, sy + 24)]
    zs5 = [sf4(px, py, 0.0) for px, py in pts5]
    sign_z_cm = round(min(zs5), 2)
    print(f"[M4-SIGN-GROUND] XY={SIGN_LOC_XY} zs5={[round(z,2) for z in zs5]} -> seat_z={sign_z_cm} cm", flush=True)
    print(f"[M4-BYPASS-CHECK] sf4(575,435)={sf4(575,435):.2f}, sf4(1445,435)={sf4(1445,435):.2f}, sc4(780,-340)={sc4(780,-340):.2f}", flush=True)

    kit_meta = build_broken_m4_kit(sf4, sc4)
    sign_meta = build_bridge_warning_sign()

    render_verification_previews(sign_z_cm)

    meta = {
        "kit": kit_meta,
        "sign": sign_meta,
        "sign_placement": {
            "loc": [SIGN_LOC_XY[0], SIGN_LOC_XY[1], sign_z_cm],
            "rot_pyr": [0.0, SIGN_YAW_DEG, 0.0],
            "scale": [1.0, 1.0, 1.0],
            "ground_5pt_z": [round(z, 2) for z in zs5],
        },
        "air_wall": {
            "center_local_cm": [1010.0, 25.0, 260.0],
            "box_extent_cm": [48.0, 365.0, 560.0],
            "x_span_cm": [962.0, 1058.0],
            "y_span_cm": [-340.0, 390.0],
            "z_span_cm": [-300.0, 820.0],
        },
        "previews": [
            str(WORK_DIR / "preview_m4_sign_closeup.png"),
            str(WORK_DIR / "preview_m4_broken_bridge.png"),
        ],
    }
    META_JSON.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("M4_BROKEN_BUILD_OK", json.dumps({"kit_tris": kit_meta["tris"], "sign_tris": sign_meta["tris"], "sign_z": sign_z_cm}), flush=True)


if __name__ == "__main__":
    main()
