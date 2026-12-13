"""Blender 5.1 + Native OpenVDB + True 2K Photoscanned Heightmap AAA Builder for
Pre-Boss 3-Route Convergence Chamber `R_Conv` ("断脉总汇玄关") in White Cliffs Quarry Cavern!

Built to the EXACT craftsmanship standard of R10 / R11 / R12 / M1..M8:
  1. SM_CAV_RConv_Shell.fbx   — 18 cm 3D OpenVDB watertight double-sided karst cathedral with
     stratified sedimentary wall ribs, cupola dome ribs, LINEAR 4-channel geological vertex colors
     (VC.a = 1.0 charcoal shale), and analytically locked universal superellipse throats at all 4 doors.
  2. SM_CAV_RConv_Terrain.fbx — 15 cm high-density (~135k tris) real 2K Quixel photoscanned heightmap
     terrain (`cavern_heightmap_disp`) with gently restrained central floor relief (flat/smooth center
     per user direction), organic sloped wall-base scree shoulders rising into karst rock walls, full
     4-channel functional geological vertex coloring (crushed limestone rail ballast corridors, tamped
     shale haulage lanes, damp seepage pockets, wall bedrock), universal 0.00 cm C2 hidden doorway skirts,
     and archival Hillshade PNG at F:/FPSGAMEData/ArtProduction/QuarryCavern/Heightmaps/RConv_Terrain_Hillshade.png.
  3. SM_CAV_RConv_Kit.fbx     — AAA industrial mine-cathedral architecture (6 resident materials:
     DarkWood, DeckPlank, RailSleeper, ScaleIron, Steel, HostRock):
       - Walkable Ø 8.5 m 3-way circular forged-iron & oak-plank Mine-Rail Turntable (outer cut-stone
         ashlar curb ring + 6 stone/iron bollards + 2 mechanical quarry switch lever stands + 36-segment
         steel bearing flange + 19 individually beveled oak deck planks + bolted steel center pivot hub)
       - 4 true I-beam steel-capped narrow-gauge rail tracks (gauge = 96 cm) with jittered dark sleepers,
         fishplate tie-clips, and timber wheel-guard check rails along all 4 branches
       - Suspended overhead octagonal braced oak & forged-iron Mine Hoist Truss Ring (Z = 580 cm) tied
         into all 4 pillars + central spoked cast-iron sheave pulley wheel (Ø 116 cm) + catenary forged-iron
         suspension chains anchored deep into the VDB cupola vault
       - 4 monumental R12-standard octagonal cut-stone + oak-cribbing + iron-hooped support pillars,
         each 5-point upward BVH raycast-fitted +95 cm solidly into the karst dome with flared capitals,
         vault struts, and wrought-iron wall lantern crane brackets (zero open flames!)
       - Monumental R12-standard cut-stone & curved-oak semicircular Boss Gatehouse (16 voussoirs +
         solid ashlar spandrel masonry + upper lintel bulkhead + twin lagged haulage bents)
       - 3 twin-bent stone-plinth & lagged-oak incoming branch portals + perimeter rock-bay retaining curbs
  4. Rich Grounded Karst & Quarry HISM Dressing (+0 MB extra VRAM, 100% resident dungeon assets!):
       - Flared-root M_CAV_VDB_TriplanarKarst ceiling stalactites (5-point ceiling slope probing)
       - Perimeter flared-root stalagmites, limestone boulders/rubble, and crushed stone chips
       - 4 themed mine work-bay alcoves (2 parked SM_CAV_R10_MineOreCart, SM_QRY_GravelScreen sorting
         station, timber shoring stacks, ashlar blocks, crates, barrels, sacks, buckets, rope, grounded tools)
       - 8 ue5-lighting-workflow compliant chiaroscuro pools (Unitless, k=5.6..6.4, InvExp=0.76..0.78, NoShadow)

Local Coordinate Space (Entry_Main = (0, 0, 0), inward +X):
  - Hall Center: (1300.0, 0.0, 0.0)
  - 4 Standardized Universal Superellipse Doorways (PORTAL_HW=204, PORTAL_H=390, spring_z=160, p=2.15):
      1. Entry_Main  : (   0.0,     0.0, 0.0), inward_yaw =   0.0 deg (outward 180 deg)
      2. Entry_Left  : ( 575.0, -1256.0, 0.0), inward_yaw = +60.0 deg (outward -120 deg)
      3. Entry_Right : ( 575.0, +1256.0, 0.0), inward_yaw = -60.0 deg (outward +120 deg)
      4. Exit_Boss   : (2600.0,     0.0, 0.0), inward_yaw = 180.0 deg (outward   0 deg)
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
import openvdb as vdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_vdb_shell as VDB
import build_cavern_vdb_tunnels as VTUN
import build_cavern_rooms_v2 as RV2
import build_cavern_r10_mine_room01 as R10B
import cavern_heightmap_disp as HMD
import sculpt_cavern_r12_kits as K12

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/ConvergenceRoom")
OUT_DIR.mkdir(parents=True, exist_ok=True)
HM_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Heightmaps")
HM_OUT.mkdir(parents=True, exist_ok=True)
PLAN_JSON = OUT_DIR / "rconv-plan-audit.json"

VOXEL_CM = 18.0
OUTER_THICK = 92.0
PORTAL_HW = 204.0
PORTAL_H = 390.0

CENTER_XY = (1300.0, 0.0)

SOCKETS = [
    {"name": "Entry_Main",  "pos": (   0.0,     0.0, 0.0), "inward_yaw":   0.0, "outward_yaw":  180.0},
    {"name": "Entry_Left",  "pos": ( 575.0, -1256.0, 0.0), "inward_yaw":  60.0, "outward_yaw": -120.0},
    {"name": "Entry_Right", "pos": ( 575.0, +1256.0, 0.0), "inward_yaw": -60.0, "outward_yaw":  120.0},
    {"name": "Exit_Boss",   "pos": (2600.0,     0.0, 0.0), "inward_yaw": 180.0, "outward_yaw":    0.0},
]

# 4 Monumental Octagonal Support Pillars (strictly >= 285 cm radial clearance to all 4 haulage corridors!)
PILLAR_XY = [
    (1768.0, -599.0),   # NE flank (-52 deg @ R=760)
    (1768.0, +599.0),   # SE flank (+52 deg @ R=760)
    ( 616.0, -395.0),   # NW flank (-150 deg @ R=790)
    ( 616.0, +395.0),   # SW flank (+150 deg @ R=790)
]


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _ss_s(e0: float, e1: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def _ss_np(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _dist_to_any_lane_scalar(x: float, y: float) -> float:
    """Minimum perpendicular distance from (x, y) to any of the 4 radial haulage corridors from CENTER_XY."""
    cx, cy = CENTER_XY
    best = 1e9
    for s in SOCKETS:
        px, py, _ = s["pos"]
        vx, vy = px - cx, py - cy
        l2 = vx * vx + vy * vy
        t = _clamp(((x - cx) * vx + (y - cy) * vy) / max(1.0, l2), 0.0, 1.0)
        dx = x - (cx + vx * t)
        dy = y - (cy + vy * t)
        d = math.hypot(dx, dy)
        if d < best:
            best = d
    return best


def sdf_superellipse_throat_dir(x: np.ndarray, y: np.ndarray, z: np.ndarray,
                                px: float, py: float, pz: float,
                                out_yaw_deg: float, len_in: float = 540.0, len_out: float = 220.0) -> np.ndarray:
    rad = math.radians(out_yaw_deg)
    fx, fy = math.cos(rad), math.sin(rad)
    lx, ly = -fy, fx
    rx, ry = x - px, y - py
    fwd = rx * fx + ry * fy
    lat = np.abs(rx * lx + ry * ly)

    t_clamped = np.clip(fwd, -len_in, len_out)
    dfwd = np.abs(fwd - t_clamped)
    flare = 2.5 * _ss_np(-60.0, 40.0, fwd)
    hw_t = PORTAL_HW + flare
    h_t = PORTAL_H + flare
    spring_z = 160.0
    crown_r = h_t - spring_z
    p_exp = 2.15
    dz_up = np.maximum(0.0, z - (pz + spring_z))
    r_cross = np.power(np.power(lat / hw_t, p_exp) + np.power(dz_up / crown_r, p_exp) + 1e-8, 1.0 / p_exp) - 1.0
    d_cross = r_cross * np.minimum(hw_t, crown_r)
    d_bot = (pz - 180.0) - z
    d_tube = np.maximum(d_cross, d_bot)
    return np.where(dfwd > 0.0, np.sqrt(np.maximum(d_tube, 0.0) ** 2 + dfwd ** 2) + np.minimum(d_tube, 0.0), d_tube)


def eval_rconv_sdf(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Stratified octagonal-vaulted karst cathedral centered at (1300, 0) + cupola + 4 locked universal throats."""
    cx, cy = CENTER_XY
    # 1) Main grand vaulted cavern (23.2m x 24.4m x 11.0m)
    d_main = VDB.sdf_chamber_dome(
        x, y, z, cx=cx, cy=cy, z_floor=-24.0, z_ceil=1090.0,
        rx_neg=1145.0, rx_pos=1145.0, ry_neg=1205.0, ry_pos=1205.0, dome_pow=2.22,
    )
    # 2) Elevated central cupola over the 3-way turntable & overhead hoist rig (ceiling ~1245 cm)
    d_cupola = VDB.sdf_chamber_dome(
        x, y, z, cx=cx, cy=cy, z_floor=220.0, z_ceil=1245.0,
        rx_neg=690.0, rx_pos=690.0, ry_neg=690.0, ry_pos=690.0, dome_pow=2.08,
    )
    d = VDB.smin_poly(d_main, d_cupola, 155.0)

    # 3) Union all 4 standardized superellipse throats cleanly
    throats = []
    for s in SOCKETS:
        px, py, pz = s["pos"]
        dt = sdf_superellipse_throat_dir(x, y, z, px, py, pz, s["outward_yaw"], len_in=580.0, len_out=220.0)
        throats.append((dt, s))
        d = VDB.smin_poly(d, dt, 82.0)

    # 4) Rich layered sedimentary karst fracture relief + subtle vaulted rock arch ribs (strictly away from doors!)
    seed = 77
    n_mac = VDB.value_noise3(x * 0.0022 + seed * 0.31, y * 0.0022 - seed * 0.17, z * 0.0034 + 1.1)
    n_mid = VDB.value_noise3(x * 0.0065 - seed * 0.23, y * 0.0065 + 3.7, z * 0.0092 - 2.3)
    n_fin = VDB.value_noise3(x * 0.0155 + 4.2, y * 0.0155 - 1.9, z * 0.0185 + 2.7)
    strata = np.sin(z * 0.036 + n_mac * 3.8 + (x - y) * 0.0019)
    ledge_step = np.sin(z * 0.016 + n_mac * 2.2) * 0.6 + 0.4 * np.cos(z * 0.052 + n_mid * 2.5)
    crag = (1.0 - np.abs(n_mid * 2.0 - 1.0)) * 2.0 - 1.0
    ang_c = np.arctan2(y - cy, x - cx)
    r_c = np.hypot(x - cx, y - cy)
    # Organic vault rock ribs in upper ceiling dome (z > 480) framing the cupola
    vault_rib = np.cos(ang_c * 6.0 + n_mac * 0.8) * _ss_np(460.0, 760.0, z) * _ss_np(320.0, 920.0, r_c)
    disp = 28.0 * strata + 18.0 * ledge_step + 24.0 * (n_mac - 0.5) + 16.0 * crag + 8.0 * (n_fin - 0.5) + 18.0 * vault_rib

    min_d_sock = np.full_like(x, 1e6, dtype=np.float32)
    for _, s in throats:
        px, py, _ = s["pos"]
        min_d_sock = np.minimum(min_d_sock, np.hypot(x - px, y - py))
    m_prot = _ss_np(240.0, 440.0, min_d_sock)
    d = d + disp * m_prot

    # Lock exact doorway mouths strictly to analytical throat SDF within 180 cm so collar & portcullis seal to < 1 cm
    for dt, s in throats:
        px, py, _ = s["pos"]
        rad = math.radians(s["outward_yaw"])
        fwd = (x - px) * math.cos(rad) + (y - py) * math.sin(rad)
        lat = np.abs(-(x - px) * math.sin(rad) + (y - py) * math.cos(rad))
        m_lock = _ss_np(-185.0, -65.0, fwd) * (1.0 - _ss_np(245.0, 345.0, lat))
        d = d * (1.0 - m_lock) + dt * m_lock
    return d


def build_rconv_shell(dst_fbx: Path):
    t0 = time.time()
    x0, x1 = -260.0, 2860.0
    y0, y1 = -1840.0, 1840.0
    z0, z1 = -360.0, 1500.0

    xs = np.arange(x0, x1 + VOXEL_CM * 0.5, VOXEL_CM, dtype=np.float32)
    ys = np.arange(y0, y1 + VOXEL_CM * 0.5, VOXEL_CM, dtype=np.float32)
    zs = np.arange(z0, z1 + VOXEL_CM * 0.5, VOXEL_CM, dtype=np.float32)
    nx, ny, nz = len(xs), len(ys), len(zs)
    print(f"[RCONV-SHELL] VDB Grid: {nx}x{ny}x{nz} ({nx*ny*nz/1e6:.2f}M voxels @ {VOXEL_CM}cm)")

    sdf_vol = np.empty((nx, ny, nz), dtype=np.float32)
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    for ix in range(nx):
        xx = np.full_like(yy, xs[ix])
        sdf_vol[ix, :, :] = np.clip(eval_rconv_sdf(xx, yy, zz), -140.0, 350.0)
    sdf_vol[:2, :, :] = 350.0; sdf_vol[-2:, :, :] = 350.0
    sdf_vol[:, :2, :] = 350.0; sdf_vol[:, -2:, :] = 350.0
    sdf_vol[:, :, :2] = 350.0; sdf_vol[:, :, -2:] = 350.0

    def _run_iso(iso_val: float, want_inward: bool):
        grid = vdb.FloatGrid(350.0)
        grid.copyFromArray(sdf_vol)
        pts_i, tris_a, quads_a = grid.convertToPolygons(isovalue=iso_val, adaptivity=0.02 if want_inward else 0.25)
        tl = []
        if len(tris_a):
            tl.append(tris_a.astype(np.int32))
        if len(quads_a):
            q = quads_a.astype(np.int32)
            tl.append(q[:, [0, 1, 2]])
            tl.append(q[:, [0, 2, 3]])
        tris = np.concatenate(tl, axis=0)
        pts = np.empty_like(pts_i, dtype=np.float32)
        pts[:, 0] = x0 + pts_i[:, 0] * VOXEL_CM
        pts[:, 1] = y0 + pts_i[:, 1] * VOXEL_CM
        pts[:, 2] = z0 + pts_i[:, 2] * VOXEL_CM

        # Clip open doorway mouths at exact socket planes (pad = +44 cm for telescopic overlap with adjacent throats)
        tri_c = (pts[tris[:, 0]] + pts[tris[:, 1]] + pts[tris[:, 2]]) / 3.0
        keep = np.ones(len(tris), dtype=bool)
        for s in SOCKETS:
            px, py, _ = s["pos"]
            rad = math.radians(s["outward_yaw"])
            fwd = (tri_c[:, 0] - px) * math.cos(rad) + (tri_c[:, 1] - py) * math.sin(rad)
            lat = np.abs(-(tri_c[:, 0] - px) * math.sin(rad) + (tri_c[:, 1] - py) * math.cos(rad))
            keep &= ~((fwd > 44.0) & (lat < 360.0))
        tris = tris[keep]

        # Auto-verify winding against analytical UE SDF gradient using TRUE Blender (-Y) face normals!
        # CRITICAL: Line 315 negates Y (bl_v = (x, -y, z)) without reversing triangle indices; therefore
        # face normals MUST be evaluated in Blender (-Y) coordinates and mirrored back to UE (+Y) before
        # comparing against the UE SDF gradient, otherwise BOTH inner & outer shells end up 100% inverted!
        n_s = min(6000, len(tris))
        st = max(1, len(tris) // n_s)
        st_t = tris[::st]
        pts_bl = np.stack([pts[:, 0] * 0.01, -pts[:, 1] * 0.01, pts[:, 2] * 0.01], axis=1)
        fn_bl = np.cross(pts_bl[st_t[:, 1]] - pts_bl[st_t[:, 0]], pts_bl[st_t[:, 2]] - pts_bl[st_t[:, 0]])
        fn = np.stack([fn_bl[:, 0], -fn_bl[:, 1], fn_bl[:, 2]], axis=1)
        fn = fn / np.maximum(1e-6, np.linalg.norm(fn, axis=1, keepdims=True))
        ct = (pts[st_t[:, 0]] + pts[st_t[:, 1]] + pts[st_t[:, 2]]) / 3.0
        eps = 10.0
        gx = eval_rconv_sdf(ct[:, 0] + eps, ct[:, 1], ct[:, 2]) - eval_rconv_sdf(ct[:, 0] - eps, ct[:, 1], ct[:, 2])
        gy = eval_rconv_sdf(ct[:, 0], ct[:, 1] + eps, ct[:, 2]) - eval_rconv_sdf(ct[:, 0], ct[:, 1] - eps, ct[:, 2])
        gz = eval_rconv_sdf(ct[:, 0], ct[:, 1], ct[:, 2] + eps) - eval_rconv_sdf(ct[:, 0], ct[:, 1], ct[:, 2] - eps)
        gn = np.stack([gx, gy, gz], axis=1)
        gn = gn / np.maximum(1e-6, np.linalg.norm(gn, axis=1, keepdims=True))
        avg_dot = float(np.mean(np.sum(fn * gn, axis=1)))
        need_flip = (avg_dot > 0.0) if want_inward else (avg_dot < 0.0)
        if need_flip:
            tris = tris[:, [0, 2, 1]]
            avg_dot = -avg_dot
        print(f"  [RCONV-WIND] inward={want_inward} flip={need_flip} ue_front_dot={avg_dot:+.3f} tris={len(tris):,}")
        if want_inward:
            assert avg_dot < -0.45, f"RConv inner shell winding check FAILED: dot={avg_dot:+.3f}"
        else:
            assert avg_dot > +0.45, f"RConv outer shell winding check FAILED: dot={avg_dot:+.3f}"

        # Keep only the largest contiguous shell component (strips 100% of floating VDB fragments!)
        used = np.unique(tris)
        remap = np.full(len(pts), -1, dtype=np.int32)
        remap[used] = np.arange(len(used), dtype=np.int32)
        c_p, c_t = pts[used], remap[tris]
        parent = list(range(len(c_p)))
        def _find(a: int) -> int:
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        for a, b, c in c_t:
            ra, rb, rc = _find(int(a)), _find(int(b)), _find(int(c))
            if ra != rb:
                parent[rb] = ra
            if ra != rc:
                parent[rc] = ra
        roots = np.array([_find(i) for i in range(len(c_p))], dtype=np.int32)
        t_roots = roots[c_t[:, 0]]
        uniq_r, cnt_r = np.unique(t_roots, return_counts=True)
        keep_r = uniq_r[int(np.argmax(cnt_r))]
        t_main = c_t[t_roots == keep_r]
        u2, inv2 = np.unique(t_main.ravel(), return_inverse=True)
        return c_p[u2], inv2.reshape(-1, 3)

    in_pts, in_tris = _run_iso(0.0, want_inward=True)
    out_pts, out_tris = _run_iso(OUTER_THICK, want_inward=False)

    # LINEAR 4-channel geological vertex colors for M_CAV_VDB_TriplanarKarst (VC.a = 1.0 deep charcoal shale!)
    h_ab = np.maximum(0.0, in_pts[:, 2])
    n_c = VDB.value_noise3(in_pts[:, 0] * 0.0085 + 3.1, in_pts[:, 1] * 0.0085 - 2.4, in_pts[:, 2] * 0.011)
    vc_r = 1.0 - _ss_np(0.0, 155.0, h_ab)                        # capillary floor damp skirt
    vc_g = np.clip(0.38 + 0.56 * n_c, 0.24, 0.96)                # crevice AO variation
    vc_b = np.clip(_ss_np(0.52, 0.90, n_c), 0.0, 1.0)            # dry limestone ridge highlights
    vc_a = np.ones_like(vc_r)
    in_vc = np.stack([vc_r, vc_g, vc_b, vc_a], axis=1).astype(np.float32)

    out_vc = np.zeros((len(out_pts), 4), dtype=np.float32)
    out_vc[:, 1] = 0.5
    out_vc[:, 3] = 1.0

    c_pts = np.concatenate([in_pts, out_pts], axis=0)
    c_vc = np.concatenate([in_vc, out_vc], axis=0)
    c_tris = np.concatenate([in_tris, out_tris + len(in_pts)], axis=0)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("SM_CAV_RConv_Shell")
    obj = bpy.data.objects.new("SM_CAV_RConv_Shell", me)
    bpy.context.collection.objects.link(obj)
    bl_v = np.stack([c_pts[:, 0] * 0.01, -c_pts[:, 1] * 0.01, c_pts[:, 2] * 0.01], axis=1)
    me.from_pydata(bl_v.tolist(), [], c_tris.tolist())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    uv_lay = me.uv_layers.new(name="UVMap")
    col_attr = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    lv = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", lv)
    uv_flat = np.empty(len(lv) * 2, dtype=np.float32)
    uv_flat[0::2] = (c_pts[lv, 0] + c_pts[lv, 1]) * 0.0025
    uv_flat[1::2] = c_pts[lv, 2] * 0.0025
    uv_lay.data.foreach_set("uv", uv_flat)
    col_attr.data.foreach_set("color", c_vc[lv].ravel())
    me.materials.append(bpy.data.materials.new("M_CAV_VDB_TriplanarKarst"))
    me.update()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(dst_fbx), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )

    ue_v = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in c_pts]
    ue_t = [(int(t[0]), int(t[2]), int(t[1])) for t in c_tris]
    bvh = BVHTree.FromPolygons(ue_v, ue_t)
    mn = c_pts.min(axis=0).tolist()
    mx = c_pts.max(axis=0).tolist()
    print(f"[RCONV-SHELL] Exported {dst_fbx.name} in {time.time()-t0:.2f}s | tris={len(c_tris):,} bounds={[round(v,2) for v in mn]}..{[round(v,2) for v in mx]}")
    return {"min_cm": [round(v, 2) for v in mn], "max_cm": [round(v, 2) for v in mx], "tris": int(len(c_tris))}, bvh


def build_rconv_terrain(dst_fbx: Path):
    """Builds 15 cm high-density TRUE 2K Quixel photoscanned heightmap terrain (~135k tris):
      - Gently flat/restrained micro-relief in central turntable & 4 radial haulage lanes (±2 cm natural tamped earth)
      - Organic raised rocky wall-base scree shoulders (+16..+36 cm) melting seamlessly into curved karst walls
      - Full 4-channel geological vertex colors (crushed limestone rail ballast corridors, tamped quarry shale,
        damp wheel-rut pockets, perimeter karst bedrock) matching M_CAV_R10_MineFloor
      - Exact 0.00 cm universal doorway weld + C2 cubic hidden overlap skirts at ALL 4 doorways
      - Archives 2K Hillshade PNG to Heightmaps/RConv_Terrain_Hillshade.png!
    """
    t0 = time.time()
    x0, x1 = -160.0, 2760.0
    y0, y1 = -1640.0, 1640.0
    cell_cm = 15.0
    nx = int(round((x1 - x0) / cell_cm))
    ny = int(round((y1 - y0) / cell_cm))
    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)
    cx, cy = CENTER_XY

    # 1) Distance to central turntable hub & 4 radial rail lines (vectorized!)
    rc = np.hypot(xx - cx, yy - cy)
    calm_hub = 1.0 - _ss_np(385.0, 515.0, rc)  # 1.0 across turntable & outer masonry curb ring

    min_rail_d = np.full_like(xx, 1e6, dtype=np.float32)
    min_lane_d = np.full_like(xx, 1e6, dtype=np.float32)
    sock_calm = np.ones_like(xx, dtype=np.float32)
    edge_blend_vc = np.ones_like(xx, dtype=np.float32)

    sock_info = []
    for s in SOCKETS:
        px, py, _ = s["pos"]
        rad = math.radians(s["outward_yaw"])
        fx, fy = math.cos(rad), math.sin(rad)
        lx, ly = -fy, fx
        # Longitudinal & lateral relative to socket plane (in_s > 0 inside room, in_s < 0 outside past doorway)
        in_s = -((xx - px) * fx + (yy - py) * fy)
        lat = np.abs((xx - px) * lx + (yy - py) * ly)
        lat_band = 1.0 - _ss_np(265.0, 360.0, lat)
        s_calm = 1.0 - lat_band * (1.0 - _ss_np(55.0, 220.0, np.maximum(0.0, in_s)))
        sock_calm = np.minimum(sock_calm, s_calm)
        vc_eb = 1.0 - lat_band * (1.0 - _ss_np(45.0, 205.0, np.maximum(0.0, in_s)))
        edge_blend_vc = np.minimum(edge_blend_vc, vc_eb)
        sock_info.append((in_s, lat, lat_band, s))

        # Distance to segment [Center -> Socket] for rail ballast bed & lane smoothness
        vx, vy = px - cx, py - cy
        l2 = vx * vx + vy * vy
        t_seg = np.clip(((xx - cx) * vx + (yy - cy) * vy) / max(1.0, l2), 0.0, 1.0)
        d_seg = np.hypot(xx - (cx + vx * t_seg), yy - (cy + vy * t_seg))
        min_lane_d = np.minimum(min_lane_d, d_seg)
        # Rail tracks run from R=240..d_sock-210
        d_len = math.hypot(vx, vy)
        t_rail = np.clip(((xx - cx) * vx + (yy - cy) * vy) / max(1.0, l2), 230.0 / d_len, (d_len - 210.0) / d_len)
        d_rail = np.hypot(xx - (cx + vx * t_rail), yy - (cy + vy * t_rail))
        min_rail_d = np.minimum(min_rail_d, d_rail)

    # Pillar footprint calmness (subtle rocky plinth skirt around all 4 octagonal pillars)
    min_pillar_d = np.full_like(xx, 1e6, dtype=np.float32)
    for px, py in PILLAR_XY:
        min_pillar_d = np.minimum(min_pillar_d, np.hypot(xx - px, yy - py))
    pillar_skirt_m = 1.0 - _ss_np(115.0, 215.0, min_pillar_d)

    # 2) Probe OpenVDB wall distance at Z = +110 cm -> automatic natural scree banks rising into perimeter karst walls!
    d_wall = eval_rconv_sdf(xx, yy, np.full_like(xx, 110.0))
    lane_keep = 1.0 - _ss_np(245.0, 345.0, min_lane_d)
    scree_m = _ss_np(-175.0, 50.0, d_wall) * sock_calm * (1.0 - calm_hub) * (1.0 - lane_keep * 0.98)

    # 3) Real 2K Quixel photoscanned heightmap evaluation!
    #    Restrained & gently flat across walkable center/lanes (user requested flat/subtle center),
    #    richer sculpted strata & rubble relief along perimeter wall-base scree shoulders!
    walk_flat = np.clip(np.maximum(calm_hub, lane_keep * 0.72), 0.0, 1.0)
    amp_grid = (0.34 * (1.0 - 0.65 * walk_flat) + 0.66 * scree_m) * sock_calm * (1.0 - calm_hub * 0.96)
    rubble_bias = np.clip(0.30 + 0.56 * scree_m + 0.28 * pillar_skirt_m, 0.25, 0.92)
    rel = HMD.evaluate_world_height_relief_grid(
        xx + 77.0 * 379.0, yy - 77.0 * 251.0,
        amp_scale=amp_grid, rubble_bias=rubble_bias,
        macro_cm=6.8, meso_cm=1.9, fine_cm=0.42,
    )
    scree_h = (15.0 + 21.0 * rel["ridge01"] + 7.5 * rel["rubble01"]) * scree_m
    pillar_mound = (5.0 + 4.5 * rel["rubble01"]) * pillar_skirt_m * sock_calm
    zf = rel["dz_cm"] + scree_h + pillar_mound

    # Pin exact Z = 0.00 cm under central turntable pit/curb & across all 4 doorways + C2 cubic hidden overlap skirts!
    zf = zf * (1.0 - calm_hub)
    for in_s, lat, lat_band, _ in sock_info:
        u_sk = np.clip(np.maximum(0.0, -in_s) / 48.0, 0.0, 1.0)
        skirt = -22.0 * (u_sk * u_sk * u_sk)
        z_seam = 14.0 * _ss_np(185.0, 275.0, lat) + skirt
        w_s = (1.0 - _ss_np(0.0, 72.0, np.maximum(0.0, in_s))) * lat_band
        zf = zf * (1.0 - w_s) + z_seam * w_s

    # Archive 2K Hillshade Heightmap PNG matching R11/R12/M1..M8 pipeline!
    VTUN.save_hillshade_png(zf, HM_OUT / "RConv_Terrain_Hillshade.png")

    # 4) Functional 4-Channel Geological Vertex Colors (sRGB in BYTE_COLOR -> Linear matches M_CAV_R10_MineFloor!)
    #    R = Compacted Shale Dirt, G = Crushed Limestone Rail Ballast, B = Damp Seepage Pockets, A = Karst Bedrock
    ballast_m = np.maximum(1.0 - _ss_np(72.0, 132.0, min_rail_d), 1.0 - _ss_np(355.0, 465.0, rc))
    vr = np.clip(0.76 - 0.30 * ballast_m - 0.36 * scree_m - 0.16 * pillar_skirt_m - 0.12 * rel["ridge01"], 0.24, 0.90)
    vg = np.clip(0.28 + 0.42 * ballast_m + 0.22 * rel["rubble01"] + 0.14 * scree_m, 0.16, 0.86)
    vb = np.clip(0.26 + 0.34 * rel["pocket01"] * (1.0 - calm_hub * 0.7) + 0.22 * scree_m + 0.14 * pillar_skirt_m, 0.16, 0.92)
    va = np.clip(0.32 + 0.18 * ballast_m + 0.56 * scree_m + 0.30 * pillar_skirt_m + 0.18 * rel["ridge01"], 0.22, 0.96)

    vc_r = _lerp(0.76, vr, edge_blend_vc)
    vc_g = _lerp(0.28, vg, edge_blend_vc)
    vc_b = _lerp(0.26, vb, edge_blend_vc)
    vc_a = _lerp(0.32, va, edge_blend_vc)

    # Build Blender mesh & clip faces past >48 cm outside any doorway or >155 cm inside solid rock!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [
        [bm.verts.new((float(xs[ix]) * 0.01, -float(ys[iy]) * 0.01, float(zf[iy, ix]) * 0.01)) for ix in range(nx + 1)]
        for iy in range(ny + 1)
    ]
    for iy in range(ny):
        cy_c = 0.5 * (float(ys[iy]) + float(ys[iy + 1]))
        for ix in range(nx):
            cx_c = 0.5 * (float(xs[ix]) + float(xs[ix + 1]))
            skip = False
            for s in SOCKETS:
                px, py, _ = s["pos"]
                rad = math.radians(s["outward_yaw"])
                fwd = (cx_c - px) * math.cos(rad) + (cy_c - py) * math.sin(rad)
                lat = abs(-(cx_c - px) * math.sin(rad) + (cy_c - py) * math.cos(rad))
                if fwd > 48.0 and lat < 540.0:
                    skip = True
                    break
            if skip:
                continue
            if float(d_wall[iy, ix]) > 155.0:
                continue
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy + 1][ix], vgrid[iy + 1][ix + 1], vgrid[iy][ix + 1]))
            f.smooth = True

    orph = [v for v in bm.verts if not v.link_faces]
    if orph:
        bmesh.ops.delete(bm, geom=orph, context="VERTS")
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0.0:
            f.normal_flip()
    bm.normal_update()

    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    inv_dx = nx / (x1 - x0)
    inv_dy = ny / (y1 - y0)
    for f in bm.faces:
        for lp in f.loops:
            wx = lp.vert.co.x * 100.0
            wy = -lp.vert.co.y * 100.0
            lp[uv_lay].uv = (wx / 400.0, wy / 400.0)
            gix = int(_clamp(round((wx - x0) * inv_dx), 0, nx))
            giy = int(_clamp(round((wy - y0) * inv_dy), 0, ny))
            lp[col_lay] = (float(vc_r[giy, gix]), float(vc_g[giy, gix]), float(vc_b[giy, gix]), float(vc_a[giy, gix]))

    me = bpy.data.meshes.new("SM_CAV_RConv_Terrain")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new("M_CAV_R10_MineFloor"))
    me.update()

    obj = bpy.data.objects.new("SM_CAV_RConv_Terrain", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(dst_fbx), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )

    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_t = [(lt.vertices[0], lt.vertices[2], lt.vertices[1]) for lt in me.loop_triangles]
    bvh = BVHTree.FromPolygons(ue_v, ue_t)
    xs_v = [v.x for v in ue_v]; ys_v = [v.y for v in ue_v]; zs_v = [v.z for v in ue_v]
    mn = [round(min(xs_v), 2), round(min(ys_v), 2), round(min(zs_v), 2)]
    mx = [round(max(xs_v), 2), round(max(ys_v), 2), round(max(zs_v), 2)]
    print(f"[RCONV-TERR] Exported {dst_fbx.name} in {time.time()-t0:.2f}s | tris={len(ue_t):,} bounds={mn}..{mx}")
    return {"min_cm": mn, "max_cm": mx, "tris": len(ue_t)}, bvh


def _add_radial_voussoir_ue(bm, x_ctr: float, y_ctr: float, z_ctr: float, depth_x: float,
                            r_in: float, r_out: float, a0: float, a1: float,
                            mat_idx: int = 5, bevel_cm: float = 1.6):
    """Creates an exact 3D tapered radial wedge stone (voussoir) in the YZ plane (arch facing ±X)
    with clean chamfered ashlar joints — ZERO stair-stepping or axis-rotation bugs!"""
    hx = 0.5 * depth_x * 0.01
    x0 = x_ctr * 0.01 - hx
    x1 = x_ctr * 0.01 + hx
    # Shrink angular gap slightly (0.4 deg) so beveled stone joints read crisply in light
    da = 0.004
    aa0, aa1 = a0 + da, a1 - da
    pts_yz = [
        (y_ctr + r_in  * math.cos(aa0), z_ctr + r_in  * math.sin(aa0)),
        (y_ctr + r_out * math.cos(aa0), z_ctr + r_out * math.sin(aa0)),
        (y_ctr + r_out * math.cos(aa1), z_ctr + r_out * math.sin(aa1)),
        (y_ctr + r_in  * math.cos(aa1), z_ctr + r_in  * math.sin(aa1)),
    ]
    v_front = [bm.verts.new((x0, -py * 0.01, pz * 0.01)) for py, pz in pts_yz]
    v_back  = [bm.verts.new((x1, -py * 0.01, pz * 0.01)) for py, pz in pts_yz]
    faces = [
        bm.faces.new((v_front[0], v_front[1], v_front[2], v_front[3])),
        bm.faces.new((v_back[3],  v_back[2],  v_back[1],  v_back[0])),
    ]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(bm.faces.new((v_front[i], v_back[i], v_back[j], v_front[j])))
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    if bevel_cm > 0.05:
        edges = list({e for f in faces for e in f.edges})
        res = bmesh.ops.bevel(bm, geom=edges, offset=bevel_cm * 0.01, segments=1, affect="EDGES", clamp_overlap=True)
        for nf in res.get("faces", []):
            nf.material_index = mat_idx
            nf.smooth = False


def _add_curved_spandrel_panel_ue(bm, x_ctr: float, y_ctr: float, z_ctr: float, depth_x: float,
                                  r_arc: float, a0: float, a1: float, z_top: float,
                                  mat_idx: int = 5, bevel_cm: float = 1.2):
    """Fills the exact masonry spandrel wedge between a circular arch extrados (r_arc) and a flat
    horizontal entablature frieze (z_top) -> 100% smooth circular curve, ZERO staircase teeth!"""
    y0 = y_ctr + r_arc * math.cos(a0)
    z0 = z_ctr + r_arc * math.sin(a0)
    y1 = y_ctr + r_arc * math.cos(a1)
    z1 = z_ctr + r_arc * math.sin(a1)
    if z_top - max(z0, z1) < 2.0 and z_top - min(z0, z1) < 6.0:
        return
    zt0 = max(z_top, z0 + 4.0)
    zt1 = max(z_top, z1 + 4.0)
    hx = 0.5 * depth_x * 0.01
    x0 = x_ctr * 0.01 - hx
    x1 = x_ctr * 0.01 + hx
    pts_yz = [(y0, z0), (y0, zt0), (y1, zt1), (y1, z1)]
    v_front = [bm.verts.new((x0, -py * 0.01, pz * 0.01)) for py, pz in pts_yz]
    v_back  = [bm.verts.new((x1, -py * 0.01, pz * 0.01)) for py, pz in pts_yz]
    faces = [
        bm.faces.new((v_front[0], v_front[1], v_front[2], v_front[3])),
        bm.faces.new((v_back[3],  v_back[2],  v_back[1],  v_back[0])),
    ]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(bm.faces.new((v_front[i], v_back[i], v_back[j], v_front[j])))
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    if bevel_cm > 0.05:
        edges = list({e for f in faces for e in f.edges})
        res = bmesh.ops.bevel(bm, geom=edges, offset=bevel_cm * 0.01, segments=1, affect="EDGES", clamp_overlap=True)
        for nf in res.get("faces", []):
            nf.material_index = mat_idx
            nf.smooth = False


def _add_rail_switch_stand(bm, cx: float, cy: float, zf: float, yaw_deg: float,
                           m_sleep: int, m_iron: int, m_steel: int):
    """Sculpts an authentic slim open-frame quarry harp-style rail-switch throw stand seated cleanly
    on dedicated gravel-embedded dark sleepers outside the turntable curb (ZERO curb clipping,
    ZERO boxy cow-spotted flat walls!)."""
    rad = math.radians(yaw_deg)
    fx, fy = math.cos(rad), math.sin(rad)
    lx, ly = -fy, fx

    def pt(u, v, z):
        return (cx + fx * u + lx * v, cy + fy * u + ly * v, zf + z)

    # 1) Compact twin dark-oak switch sleepers buried cleanly -10 cm into floor gravel (no curb overlap!)
    for sv in (-16.0, 16.0):
        K12.add_box_ue(bm, pt(0.0, sv, -4.0), (68.0, 15.0, 14.0), rot_pyr=(0.0, yaw_deg, 0.0), mat_idx=m_sleep, bevel_cm=0.5)
    # 2) Chamfered blackened cast-iron base bedplate + central spindle bearing boss + 4 corner anchor bolts
    K12.add_box_ue(bm, pt(0.0, 0.0, 5.5), (34.0, 44.0, 6.5), rot_pyr=(0.0, yaw_deg, 0.0), mat_idx=m_iron, bevel_cm=0.4)
    K12.add_cyl_ue(bm, pt(0.0, 0.0, 8.0), pt(0.0, 0.0, 14.5), 6.2, 5.2, segs=10, mat_idx=m_iron)
    for su in (-12.0, 12.0):
        for sv in (-16.0, 16.0):
            K12.add_cyl_ue(bm, pt(su, sv, 8.2), pt(su, sv, 10.6), 2.0, 1.8, segs=6, mat_idx=m_steel)
    # 3) Open-frame harp A-frame stand (slender cast-iron side legs + horizontal cross-bar + notched crown arch!)
    for su in (-12.0, 12.0):
        K12.add_beam_ue(bm, pt(su, -15.0, 8.0), pt(su * 0.72, -6.5, 58.0), 5.0, 5.5, mat_idx=m_iron, bevel_cm=0.25)
        K12.add_beam_ue(bm, pt(su, +15.0, 8.0), pt(su * 0.72, +6.5, 58.0), 5.0, 5.5, mat_idx=m_iron, bevel_cm=0.25)
    # Cross-yoke & curved slotted harp quadrant arch at top (open daylight passes cleanly through center!)
    K12.add_beam_ue(bm, pt(-11.0, 0.0, 26.0), pt(11.0, 0.0, 26.0), 12.0, 5.5, mat_idx=m_iron, bevel_cm=0.2)
    n_arc = 7
    for i in range(n_arc):
        a0 = math.radians(-62.0 + 124.0 * (i / n_arc))
        a1 = math.radians(-62.0 + 124.0 * ((i + 1) / n_arc))
        r_q = 26.0
        for sv in (-5.5, 5.5):
            p0 = pt(r_q * math.sin(a0), sv, 44.0 + r_q * math.cos(a0))
            p1 = pt(r_q * math.sin(a1), sv, 44.0 + r_q * math.cos(a1))
            K12.add_beam_ue(bm, p0, p1, 3.6, 5.2, mat_idx=m_iron, bevel_cm=0.15)
    # 4) Slender forged-iron throw lever + teardrop cast counterweight + full-height grounded target spindle!
    K12.add_beam_ue(bm, pt(-2.0, 0.0, 18.0), pt(28.0, 0.0, 102.0), 3.8, 4.2, mat_idx=m_iron, bevel_cm=0.15)
    K12.add_cyl_ue(bm, pt(22.0, -5.5, 88.0), pt(22.0, 5.5, 88.0), 7.8, 7.8, segs=10, mat_idx=m_iron)
    K12.add_cyl_ue(bm, pt(28.0, 0.0, 100.0), pt(31.0, 0.0, 110.0), 2.2, 2.0, segs=8, mat_idx=m_steel)
    # Full-height central target spindle seated cleanly from base bearing (z=10) through crown (z=70) to vane (z=100)!
    K12.add_cyl_ue(bm, pt(0.0, 0.0, 10.0), pt(0.0, 0.0, 98.0), 2.5, 2.1, segs=8, mat_idx=m_iron)
    K12.add_box_ue(bm, pt(0.0, 0.0, 94.0), (2.8, 16.0, 16.0), rot_pyr=(0.0, yaw_deg, 45.0), mat_idx=m_iron, bevel_cm=0.2)
    K12.add_box_ue(bm, pt(0.0, 0.0, 94.0), (3.6, 7.5, 7.5), rot_pyr=(0.0, yaw_deg, 45.0), mat_idx=m_steel, bevel_cm=0.15)
    # 5) Grounded forged-iron linkage rod tucking solidly into the stone curb edge + ground guide clevis!
    K12.add_beam_ue(bm, pt(0.0, 0.0, 8.5), pt(66.0, 0.0, 3.2), 3.4, 3.4, mat_idx=m_iron, bevel_cm=0.12)
    K12.add_box_ue(bm, pt(48.0, 0.0, 1.5), (14.0, 12.0, 9.0), rot_pyr=(0.0, yaw_deg, 0.0), mat_idx=m_iron, bevel_cm=0.3)


def _add_wall_lantern_bracket(bm, base_pt, dir_xy, m_iron: int, m_wood: int):
    """Sculpts a compact oak-corbelled forged-iron wall lantern bracket bolted tightly onto the
    pillar hoop (zero floating silhouette, zero open flames)."""
    bx, by, bz = base_pt
    dx, dy = dir_xy
    dlen = max(1e-4, math.hypot(dx, dy))
    dx /= dlen; dy /= dlen
    yaw = math.degrees(math.atan2(dy, dx))
    # Bolted iron vertical wall backing plate + sturdy oak corbel arm hugging the pillar tightly
    K12.add_box_ue(bm, (bx, by, bz), (10.0, 24.0, 74.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=m_iron, bevel_cm=0.3)
    tip = (bx + dx * 44.0, by + dy * 44.0, bz + 22.0)
    K12.add_beam_ue(bm, (bx - dx * 6.0, by - dy * 6.0, bz + 22.0), tip, 12.0, 14.0, mat_idx=m_wood, bevel_cm=0.3)
    K12.add_beam_ue(bm, (bx - dx * 4.0, by - dy * 4.0, bz - 20.0), (bx + dx * 36.0, by + dy * 36.0, bz + 18.0), 9.0, 9.0, mat_idx=m_wood, bevel_cm=0.25)
    K12.add_box_ue(bm, tip, (14.0, 16.0, 18.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=m_iron, bevel_cm=0.25)
    # Compact hexagonal forged-iron mine lantern housing
    hx, hy, hz = tip[0], tip[1], tip[2] - 10.0
    K12.add_cyl_ue(bm, tip, (hx, hy, hz), 2.4, 2.4, segs=6, mat_idx=m_iron)
    K12.add_oct_prism_ue(bm, hx, hy, hz - 10.0, hz, 16.0, 5.5, segs=6, mat_idx=m_iron)
    K12.add_oct_prism_ue(bm, hx, hy, hz - 38.0, hz - 32.0, 13.0, 15.0, segs=6, mat_idx=m_iron)
    for k in range(6):
        a = k * math.pi / 3.0
        px = hx + 12.5 * math.cos(a)
        py = hy + 12.5 * math.sin(a)
        K12.add_cyl_ue(bm, (px, py, hz - 34.0), (px, py, hz - 9.0), 1.7, 1.7, segs=5, mat_idx=m_iron)


def build_rconv_kit(dst_fbx: Path, shell_bvh: BVHTree, terr_bvh: BVHTree):
    """Sculpts AAA R10/R11/R12-caliber industrial quarry convergence architecture (~40k+ beveled tris):
      Material slots:
        0 = DarkWood    (M_CAV_R10_MineWeatheredOak)
        1 = DeckPlank   (MI_CAV_R10_MineDeckPlank)
        2 = RailSleeper (MI_CAV_R10_MineRailSleeper)
        3 = ScaleIron   (MI_DarkForgedIron)
        4 = Steel       (M_CarpenterSteel)
        5 = HostRock    (MI_CAV_R10_MineWallRock)
    """
    t0 = time.time()
    M_WOOD, M_DECK, M_SLEEP, M_IRON, M_STEEL, M_ROCK = 0, 1, 2, 3, 4, 5
    bm = bmesh.new()
    cx, cy = CENTER_XY
    rng = random.Random(20261206)

    def sample_floor(x: float, y: float) -> float:
        hit = terr_bvh.ray_cast(Vector((x, y, 260.0)), Vector((0.0, 0.0, -1.0)), 520.0)[0]
        return float(hit.z) if hit is not None else 0.0

    def sample_ceil(x: float, y: float, z_start: float = 180.0) -> float:
        hit = shell_bvh.ray_cast(Vector((x, y, z_start)), Vector((0.0, 0.0, 1.0)), 1800.0)[0]
        return float(hit.z) if hit is not None else 1020.0

    # =========================================================================
    # 1) HERO CENTERPIECE: Ø 8.5 m 3-Way Industrial Mine-Rail Turntable Hub!
    #    Modeled directly after R10's iconic turntable + R12's flush ashlar curb ring!
    # =========================================================================
    R_CURB_IN, R_CURB_OUT = 368.0, 424.0
    R_PIT_OUT, R_DECK = 258.0, 240.0
    n_curb = 32
    n_ring = 36

    # 1A) Outer chamfered cut-stone ashlar curb ring (32 blocks, buried -28 cm, top flush Z = +3.6 cm!)
    for i in range(n_curb):
        am = math.tau * (i + 0.5) / n_curb
        rm = 0.5 * (R_CURB_IN + R_CURB_OUT)
        seg_l = 2.0 * rm * math.sin(math.pi / n_curb) + 3.0
        px, py = cx + rm * math.cos(am), cy + rm * math.sin(am)
        yaw = math.degrees(am) + 90.0
        K12.add_box_ue(bm, (px, py, -12.0), (seg_l, R_CURB_OUT - R_CURB_IN, 31.0),
                       rot_pyr=(0.0, yaw, 0.0), mat_idx=M_ROCK, bevel_cm=1.4)
        # Inner flush riveted forged-iron compression rim band (recessed snug at curb top Z=+3.6 cm)
        ri_m = R_CURB_IN - 5.5
        seg_i = 2.0 * ri_m * math.sin(math.pi / n_curb) + 2.0
        K12.add_box_ue(bm, (cx + ri_m * math.cos(am), cy + ri_m * math.sin(am), -5.4),
                       (seg_i, 12.0, 18.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_IRON, bevel_cm=0.4)
        if i % 2 == 0:
            # Sunken forged-iron masonry cramp tying adjacent cut-stone curb blocks snugly (top Z=+4.0 cm)
            a_j = math.tau * i / n_curb
            K12.add_box_ue(bm, (cx + rm * math.cos(a_j), cy + rm * math.sin(a_j), 2.9),
                           (7.5, 34.0, 2.2), rot_pyr=(0.0, math.degrees(a_j) + 90.0, 0.0), mat_idx=M_IRON, bevel_cm=0.25)

    # 6 Carved Octagonal Quarry Stone Mooring Bollards (matte weathered cut-stone body + thin blackened iron band!)
    for b_deg in (-150.0, -86.0, -32.0, 32.0, 86.0, 150.0):
        br = math.radians(b_deg)
        bx, by = cx + 404.0 * math.cos(br), cy + 404.0 * math.sin(br)
        zf = sample_floor(bx, by)
        # Stepped hewn stone base -> tapered octagonal stone shaft -> carved neck groove -> domed stone cap!
        K12.add_oct_prism_ue(bm, bx, by, zf - 28.0, zf + 7.0, 27.0, 25.0, segs=8, mat_idx=M_ROCK)
        K12.add_oct_prism_ue(bm, bx, by, zf + 6.0,  zf + 26.0, 22.0, 19.5, segs=8, mat_idx=M_ROCK)
        K12.add_oct_prism_ue(bm, bx, by, zf + 25.0, zf + 31.0, 17.5, 19.5, segs=8, mat_idx=M_ROCK)
        K12.add_oct_prism_ue(bm, bx, by, zf + 30.0, zf + 36.5, 19.5, 13.0, segs=8, mat_idx=M_ROCK)
        # Thin recessed blackened forged-iron binding collar & side mooring ring (zero bright mushroom cap!)
        K12.add_oct_prism_ue(bm, bx, by, zf + 16.0, zf + 21.0, 21.8, 21.4, segs=8, mat_idx=M_IRON)
        K12.add_torus_ring_ue(bm, (bx - 21.5 * math.cos(br), by - 21.5 * math.sin(br), zf + 18.5),
                              (math.cos(br), math.sin(br), 0.0), 6.0, 1.5, maj_segs=12, min_segs=6, mat_idx=M_IRON)

    # Flush radial cut-stone paving wedges inlaid between turntable iron pit (R=262) & outer curb (R=366)!
    n_pave = 24
    for i in range(n_pave):
        a0 = math.tau * (i + 0.06) / n_pave
        a1 = math.tau * (i + 0.94) / n_pave
        am = 0.5 * (a0 + a1)
        deg_w = ((math.degrees(am) + 180.0) % 360.0) - 180.0
        # Keep rail beds exposed gravel ballast right along the 4 rail rays
        if any(abs(((deg_w - ray + 180.0) % 360.0) - 180.0) < 11.5 for ray in (0.0, 120.0, -120.0, 180.0)):
            continue
        rm = 314.0
        seg_w = 2.0 * rm * math.sin(0.5 * (a1 - a0))
        px, py = cx + rm * math.cos(am), cy + rm * math.sin(am)
        K12.add_box_ue(bm, (px, py, -8.5), (seg_w, 92.0, 20.5),
                       rot_pyr=(0.0, math.degrees(am) + 90.0, 0.0), mat_idx=M_ROCK, bevel_cm=1.3)

    # 2 Slim Open-Frame Quarry Harp Rail-Switch Stands cleanly OUTSIDE the outer curb ring (R = 468 cm -> 0 overlap!)
    for sw_deg in (-59.0, 59.0):
        sr = math.radians(sw_deg)
        sx, sy = cx + 468.0 * math.cos(sr), cy + 468.0 * math.sin(sr)
        _add_rail_switch_stand(bm, sx, sy, sample_floor(sx, sy), sw_deg + 180.0, M_SLEEP, M_IRON, M_STEEL)

    # 1B) Recessed Circular Forged-Iron Turntable Pit Drum & Machined Steel Bearing Flange (R = 240..258 cm)
    for i in range(n_ring):
        am = math.tau * (i + 0.5) / n_ring
        chord = 2.0 * R_PIT_OUT * math.sin(math.pi / n_ring) + 2.2
        px, py = cx + R_PIT_OUT * math.cos(am), cy + R_PIT_OUT * math.sin(am)
        yaw = math.degrees(am) + 90.0
        # Deep forged-iron pit collar wall (Z = -24..+4.2 cm -> ultra-flush walkable, zero air gap!)
        K12.add_box_ue(bm, (px, py, -9.9), (chord, 18.0, 28.2), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_IRON, bevel_cm=0.7)
        # Beveled bright steel bearing rim flange (top Z = +4.8 cm)
        r_fl = R_PIT_OUT - 3.5
        K12.add_box_ue(bm, (cx + r_fl * math.cos(am), cy + r_fl * math.sin(am), 3.6),
                       (chord, 11.0, 2.4), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_STEEL, bevel_cm=0.4)
        # Inner circular oak-deck binding hoop (top Z = +4.8 cm)
        chord_in = 2.0 * R_DECK * math.sin(math.pi / n_ring) + 1.8
        K12.add_box_ue(bm, (cx + R_DECK * math.cos(am), cy + R_DECK * math.sin(am), 2.8),
                       (chord_in, 8.5, 4.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_IRON, bevel_cm=0.4)

    # 8 forged-iron rim locking dog housings & perimeter bolt rivets around the pit drum
    for k in range(8):
        ang = math.radians(22.5 + 45.0 * k)
        lx, ly = cx + (R_PIT_OUT + 8.0) * math.cos(ang), cy + (R_PIT_OUT + 8.0) * math.sin(ang)
        K12.add_box_ue(bm, (lx, ly, 3.6), (22.0, 16.0, 5.2), rot_pyr=(0.0, math.degrees(ang), 0.0), mat_idx=M_IRON, bevel_cm=0.4)
        K12.add_cyl_ue(bm, (lx, ly, 5.8), (lx, ly, 7.6), 3.0, 2.6, segs=6, mat_idx=M_STEEL)

    # Solid watertight iron under-plate beneath deck planks (Z = -20..+0.4 cm)
    K12.add_cyl_ue(bm, (cx, cy, -20.0), (cx, cy, 0.4), R_DECK + 5.0, R_DECK + 5.0, segs=36, mat_idx=M_IRON)

    # 1C) 19 Individually Beveled Rough-Hewn Oak Deck Planks spanning circular turntable (Z = +0.2..+4.2 cm)
    plank_w = 23.0
    for ip in range(-9, 10):
        py_off = ip * (plank_w + 1.4)
        if abs(py_off) >= R_DECK - 8.0:
            continue
        half_len = math.sqrt(max(120.0, (R_DECK - 4.0) ** 2 - py_off * py_off))
        pz = 2.2 + 0.25 * math.sin(ip * 1.7)
        K12.add_box_ue(bm, (cx, cy + py_off, pz), (half_len * 2.0, plank_w, 4.2), mat_idx=M_DECK, bevel_cm=0.6)

    # 4 radial forged-iron deck truss plates framing the turntable deck
    for a_deg in (-60.0, 60.0, -150.0, 150.0):
        ar = math.radians(a_deg)
        p0 = (cx + 50.0 * math.cos(ar), cy + 50.0 * math.sin(ar), 4.4)
        p1 = (cx + (R_DECK - 8.0) * math.cos(ar), cy + (R_DECK - 8.0) * math.sin(ar), 4.4)
        K12.add_beam_ue(bm, p0, p1, 16.0, 1.8, mat_idx=M_IRON, bevel_cm=0.25)

    # 1D) Central Riveted Cast-Iron & Machined-Steel Turntable Pivot Hub (R = 46 cm, flush walkable <= +7.2 cm!)
    K12.add_cyl_ue(bm, (cx, cy, 3.0), (cx, cy, 5.4), 46.0, 43.0, segs=24, mat_idx=M_IRON)
    K12.add_cyl_ue(bm, (cx, cy, 5.2), (cx, cy, 6.6), 22.0, 19.5, segs=16, mat_idx=M_STEEL)
    K12.add_cyl_ue(bm, (cx, cy, 6.4), (cx, cy, 7.2), 9.0, 7.5, segs=12, mat_idx=M_IRON)
    for k in range(12):
        a = math.tau * k / 12.0
        rx, ry = cx + 34.0 * math.cos(a), cy + 34.0 * math.sin(a)
        K12.add_cyl_ue(bm, (rx, ry, 5.0), (rx, ry, 6.4), 2.4, 2.1, segs=6, mat_idx=M_STEEL)

    # 1E) Crossing I-Beam Steel-Capped Rails ON the Turntable Deck (0°/180° spine + ±120° branches!)
    for ray_deg in (0.0, 180.0, -120.0, 120.0):
        rr = math.radians(ray_deg)
        fx, fy = math.cos(rr), math.sin(rr)
        lx, ly = -fy, fx
        for side in (-48.0, 48.0):
            r0 = 42.0 if ray_deg in (0.0, 180.0) else 58.0
            r1 = R_DECK - 2.0
            p0 = (cx + fx * r0 + lx * side, cy + fy * r0 + ly * side, 5.8)
            p1 = (cx + fx * r1 + lx * side, cy + fy * r1 + ly * side, 5.8)
            K12.add_beam_ue(bm, p0, p1, 6.2, 3.6, mat_idx=M_IRON, bevel_cm=0.25)
            K12.add_beam_ue(bm, (p0[0], p0[1], 7.8), (p1[0], p1[1], 7.8), 4.4, 2.0, mat_idx=M_STEEL, bevel_cm=0.2)

    # =========================================================================
    # 2) FOUR CONVERGING NARROW-GAUGE I-BEAM RAIL TRACKS + JITTERED SLEEPERS!
    #    Terrain-conforming Z along all 4 branches (from R_PIT_OUT to socket - 215 cm)
    # =========================================================================
    for s in SOCKETS:
        px, py, _ = s["pos"]
        rad = math.radians(s["outward_yaw"])
        fx, fy = math.cos(rad), math.sin(rad)
        lx, ly = -fy, fx
        d_total = math.hypot(px - cx, py - cy)
        r_start = R_PIT_OUT + 14.0
        r_end = d_total - 215.0
        n_sl = int((r_end - r_start) / 64.0)
        for k in range(n_sl + 1):
            rr = r_start + (r_end - r_start) * (k / max(1, n_sl))
            sx, sy = cx + fx * rr, cy + fy * rr
            zf = sample_floor(sx, sy)
            # Subtle organic sleeper wear jitter (matches R10/R11/R12 dark sleepers!)
            jyaw = s["outward_yaw"] + rng.uniform(-1.4, 1.4)
            jroll = rng.uniform(-0.8, 0.8)
            K12.add_box_ue(bm, (sx, sy, zf - 2.2), (17.5, 138.0, 11.5),
                           rot_pyr=(0.0, jyaw, jroll), mat_idx=M_SLEEP, bevel_cm=0.5)
            # Forged-iron rail tie-plates & spike lugs at ±48 cm on every sleeper
            for side in (-48.0, 48.0):
                K12.add_box_ue(bm, (sx + lx * side, sy + ly * side, zf + 3.8),
                               (15.0, 14.0, 2.2), rot_pyr=(0.0, s["outward_yaw"], 0.0), mat_idx=M_IRON, bevel_cm=0.2)

        # Continuous segmented terrain-hugging I-beam steel rails (web ScaleIron + top crown Steel!)
        n_rseg = 10
        for side in (-48.0, 48.0):
            for rs in range(n_rseg):
                ra = _lerp(r_start - 14.0, r_end + 8.0, rs / n_rseg)
                rb = _lerp(r_start - 14.0, r_end + 8.0, (rs + 1) / n_rseg)
                ax, ay = cx + fx * ra + lx * side, cy + fy * ra + ly * side
                bx, by = cx + fx * rb + lx * side, cy + fy * rb + ly * side
                za = sample_floor(ax, ay)
                zb = sample_floor(bx, by)
                K12.add_beam_ue(bm, (ax, ay, za + 5.8), (bx, by, zb + 5.8), 6.2, 4.4, mat_idx=M_IRON, bevel_cm=0.25)
                K12.add_beam_ue(bm, (ax, ay, za + 8.6), (bx, by, zb + 8.6), 4.4, 2.4, mat_idx=M_STEEL, bevel_cm=0.2)
            # Heavy beveled oak wheel-guard check rails flanking the approach to the turntable rim
            gx0, gy0 = cx + fx * (R_PIT_OUT + 18.0) + lx * (side * 1.48), cy + fy * (R_PIT_OUT + 18.0) + ly * (side * 1.48)
            gx1, gy1 = cx + fx * (R_CURB_OUT + 32.0) + lx * (side * 1.48), cy + fy * (R_CURB_OUT + 32.0) + ly * (side * 1.48)
            K12.add_beam_ue(bm, (gx0, gy0, sample_floor(gx0, gy0) + 4.0),
                            (gx1, gy1, sample_floor(gx1, gy1) + 4.0), 14.0, 12.0, mat_idx=M_WOOD, bevel_cm=0.4)

    # =========================================================================
    # 3) FOUR MONUMENTAL OCTAGONAL STONE + OAK-CRIBBING + IRON-HOOPED PILLARS!
    #    Modeled directly on R12's sculpt_four_cover_pillars (BVH ceiling-fitted!)
    # =========================================================================
    pillar_ceil_z = []
    for pi, (px, py) in enumerate(PILLAR_XY):
        zf = sample_floor(px, py)
        # 5-point upward BVH raycast into VDB dome -> embed +95 cm solidly into rock ceiling!
        ceil_hits = []
        for ox, oy in [(0.0, 0.0), (85.0, 0.0), (-85.0, 0.0), (0.0, 85.0), (0.0, -85.0)]:
            hp = shell_bvh.ray_cast(Vector((px + ox, py + oy, zf + 220.0)), Vector((0.0, 0.0, 1.0)), 1800.0)[0]
            if hp is not None:
                ceil_hits.append(float(hp.z))
        z_ceil = max(ceil_hits) if ceil_hits else 960.0
        pillar_ceil_z.append(z_ceil)
        z_top = z_ceil + 95.0
        z_bot = zf - 85.0

        # Battered 2-step octagonal ashlar stone plinth base (R = 108 -> 94 -> 84 cm)
        K12.add_oct_prism_ue(bm, px, py, z_bot, zf + 36.0, 110.0, 102.0, segs=8, mat_idx=M_ROCK)
        K12.add_oct_prism_ue(bm, px, py, zf + 34.0, zf + 98.0, 96.0, 84.0, segs=8, mat_idx=M_ROCK)

        # Massive octagonal ashlar stone shaft rising all the way into the vault ceiling!
        K12.add_oct_prism_ue(bm, px, py, zf + 94.0, z_ceil - 135.0, 78.0, 72.0, segs=8, mat_idx=M_ROCK)

        # Flared corbelled octagonal stone capital locking deep into the vault rock
        K12.add_oct_prism_ue(bm, px, py, z_ceil - 140.0, z_ceil - 45.0, 74.0, 112.0, segs=8, mat_idx=M_ROCK)
        K12.add_oct_prism_ue(bm, px, py, z_ceil - 50.0, z_top, 116.0, 130.0, segs=8, mat_idx=M_ROCK)

        # 8 vertical weathered-oak timber cribbing corner posts hugging the octagonal stone shaft
        z_crib_top = min(z_ceil - 115.0, zf + 860.0)
        for ci in range(8):
            a = math.radians(22.5 + ci * 45.0)
            r_cb = 76.0
            K12.add_beam_ue(
                bm,
                (px + r_cb * math.cos(a), py + r_cb * math.sin(a), zf + 36.0),
                (px + (r_cb - 4.0) * math.cos(a), py + (r_cb - 4.0) * math.sin(a), z_crib_top),
                18.0, 18.0, mat_idx=M_WOOD, bevel_cm=0.5,
            )

        # Horizontal riveted oak & forged-iron binding hoops every 185 cm up the shaft
        z_hoop = zf + 128.0
        while z_hoop < z_crib_top - 32.0:
            t_h = _clamp((z_hoop - (zf + 94.0)) / max(1.0, z_ceil - 230.0 - zf), 0.0, 1.0)
            r_h = _lerp(86.0, 80.0, t_h)
            for ci in range(8):
                a0 = math.radians(22.5 + ci * 45.0)
                a1 = math.radians(22.5 + (ci + 1) * 45.0)
                K12.add_beam_ue(bm, (px + r_h * math.cos(a0), py + r_h * math.sin(a0), z_hoop),
                                (px + r_h * math.cos(a1), py + r_h * math.sin(a1), z_hoop),
                                15.0, 19.0, mat_idx=M_WOOD, bevel_cm=0.4)
                K12.add_beam_ue(bm, (px + (r_h + 6.5) * math.cos(a0), py + (r_h + 6.5) * math.sin(a0), z_hoop),
                                (px + (r_h + 6.5) * math.cos(a1), py + (r_h + 6.5) * math.sin(a1), z_hoop),
                                6.0, 10.5, mat_idx=M_IRON, bevel_cm=0.2)
            z_hoop += 185.0

        # 4 diagonal oak vault-strut brackets radiating from upper shaft deep into the karst dome
        z_br0 = z_ceil - 280.0
        for ci in range(4):
            a = math.radians(45.0 + ci * 90.0)
            K12.add_beam_ue(bm, (px + 72.0 * math.cos(a), py + 72.0 * math.sin(a), z_br0),
                            (px + 205.0 * math.cos(a), py + 205.0 * math.sin(a), z_ceil + 28.0),
                            21.0, 21.0, mat_idx=M_WOOD, bevel_cm=0.5)

        # Compact oak-corbelled wall lantern bracket mounted tightly onto the inner face of each pillar!
        to_c = (cx - px, cy - py)
        tc_len = math.hypot(to_c[0], to_c[1])
        ux, uy = to_c[0] / tc_len, to_c[1] / tc_len
        _add_wall_lantern_bracket(bm, (px + ux * 84.0, py + uy * 84.0, zf + 265.0), (ux, uy), M_IRON, M_WOOD)

    # =========================================================================
    # 4) SUSPENDED OVERHEAD OCTAGONAL MINE HOIST TRUSS & SPOKED SHEAVE WHEEL!
    #    Sits cleanly at Z = 575..880 cm (> 5.5 m clear standing headroom everywhere!)
    # =========================================================================
    Z_RING = 580.0
    R_TRUSS = 435.0
    n_oct = 8
    oct_pts = []
    for k in range(n_oct):
        a = math.radians(22.5 + 45.0 * k)
        oct_pts.append((cx + R_TRUSS * math.cos(a), cy + R_TRUSS * math.sin(a)))

    # Double-chord octagonal braced timber gantry ring with riveted iron corner gussets
    for k in range(n_oct):
        p0 = oct_pts[k]
        p1 = oct_pts[(k + 1) % n_oct]
        K12.add_beam_ue(bm, (p0[0], p0[1], Z_RING), (p1[0], p1[1], Z_RING), 28.0, 32.0, mat_idx=M_WOOD, bevel_cm=0.7)
        K12.add_beam_ue(bm, (p0[0], p0[1], Z_RING + 62.0), (p1[0], p1[1], Z_RING + 62.0), 22.0, 24.0, mat_idx=M_WOOD, bevel_cm=0.5)
        # Vertical king-post & X-brace truss ties between lower and upper octagon ring chords
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        K12.add_beam_ue(bm, (mx, my, Z_RING), (mx, my, Z_RING + 62.0), 16.0, 16.0, mat_idx=M_WOOD, bevel_cm=0.4)
        K12.add_beam_ue(bm, (p0[0], p0[1], Z_RING + 8.0), (mx, my, Z_RING + 56.0), 12.0, 12.0, mat_idx=M_IRON, bevel_cm=0.2)
        K12.add_beam_ue(bm, (p1[0], p1[1], Z_RING + 8.0), (mx, my, Z_RING + 56.0), 12.0, 12.0, mat_idx=M_IRON, bevel_cm=0.2)
        # Heavy riveted iron corner gusset collars
        K12.add_box_ue(bm, (p0[0], p0[1], Z_RING), (42.0, 42.0, 40.0), rot_pyr=(0.0, 22.5 + 45.0 * k, 0.0), mat_idx=M_IRON, bevel_cm=0.4)

    # 4 heavy radial timber & iron cross-trusses tying the overhead octagon ring into ALL 4 monumental pillars!
    for px, py in PILLAR_XY:
        dx, dy = px - cx, py - cy
        dl = math.hypot(dx, dy)
        ux, uy = dx / dl, dy / dl
        q0 = (cx + ux * (R_TRUSS - 8.0), cy + uy * (R_TRUSS - 8.0))
        q1 = (px - ux * 55.0, py - uy * 55.0)
        K12.add_beam_ue(bm, (q0[0], q0[1], Z_RING), (q1[0], q1[1], Z_RING), 30.0, 34.0, mat_idx=M_WOOD, bevel_cm=0.7)
        K12.add_beam_ue(bm, (q0[0], q0[1], Z_RING + 62.0), (q1[0], q1[1], Z_RING + 85.0), 22.0, 24.0, mat_idx=M_WOOD, bevel_cm=0.5)
        # Diagonal knee brace down onto the pillar shaft (stays Z >= 455 cm -> huge clearance!)
        K12.add_beam_ue(bm, (q1[0], q1[1], Z_RING - 115.0),
                        (_lerp(q1[0], q0[0], 0.48), _lerp(q1[1], q0[1], 0.48), Z_RING - 6.0),
                        22.0, 22.0, mat_idx=M_WOOD, bevel_cm=0.5)
        # Iron anchor collar at pillar junction
        K12.add_box_ue(bm, (q1[0], q1[1], Z_RING), (42.0, 42.0, 44.0),
                       rot_pyr=(0.0, math.degrees(math.atan2(uy, ux)), 0.0), mat_idx=M_IRON, bevel_cm=0.4)

    # Central twin-beam hoist carriage spanning across the octagon (along X, Y = ±42 cm)
    for sy in (-42.0, 42.0):
        K12.add_beam_ue(bm, (cx - R_TRUSS + 10.0, cy + sy, Z_RING + 18.0),
                        (cx + R_TRUSS - 10.0, cy + sy, Z_RING + 18.0), 24.0, 30.0, mat_idx=M_WOOD, bevel_cm=0.6)
        K12.add_box_ue(bm, (cx, cy + sy, Z_RING + 20.0), (92.0, 32.0, 38.0), mat_idx=M_IRON, bevel_cm=0.4)
    # Cross-beams boxing the sheave wheel bay
    for sx in (-82.0, 82.0):
        K12.add_beam_ue(bm, (cx + sx, cy - 58.0, Z_RING + 18.0), (cx + sx, cy + 58.0, Z_RING + 18.0),
                        22.0, 26.0, mat_idx=M_WOOD, bevel_cm=0.5)

    # Hero Spoked Cast-Iron Mine Hoist Sheave Wheel (Ø 116 cm, vertical in XZ plane at center Z = 656 cm!)
    Z_WH = Z_RING + 76.0
    K12.add_torus_ring_ue(bm, (cx, cy, Z_WH), (0.0, 1.0, 0.0), 58.0, 9.5, maj_segs=24, min_segs=8, mat_idx=M_IRON)
    K12.add_torus_ring_ue(bm, (cx, cy, Z_WH), (0.0, 1.0, 0.0), 49.0, 5.0, maj_segs=24, min_segs=6, mat_idx=M_STEEL)
    K12.add_cyl_ue(bm, (cx, cy - 54.0, Z_WH), (cx, cy + 54.0, Z_WH), 8.5, 8.5, segs=12, mat_idx=M_STEEL)
    K12.add_cyl_ue(bm, (cx, cy - 16.0, Z_WH), (cx, cy + 16.0, Z_WH), 18.0, 18.0, segs=14, mat_idx=M_IRON)
    for k in range(8):
        a = math.tau * k / 8.0
        K12.add_beam_ue(bm, (cx, cy, Z_WH),
                        (cx + 52.0 * math.cos(a), cy, Z_WH + 52.0 * math.sin(a)),
                        7.0, 8.5, mat_idx=M_IRON, bevel_cm=0.25)

    # 4 heavy forged-iron suspension chains anchoring the gantry ring up into the VDB cupola rock ceiling!
    for k in (0, 2, 4, 6):
        opx, opy = oct_pts[k]
        z_c = sample_ceil(opx, opy, Z_RING + 80.0)
        K12.add_chain_span(bm, (opx, opy, Z_RING + 66.0), (opx * 0.92 + cx * 0.08, opy * 0.92 + cy * 0.08, z_c + 35.0),
                           link_r=5.2, segs=10, mat_idx=M_IRON, sag_cm=8.0)
    # 2 taut forged-iron hoist tie chains anchoring the sheave carriage to upper iron collars on the East pillars!
    for pi in (0, 1):
        px, py = PILLAR_XY[pi]
        to_c = (cx - px, cy - py)
        tl = math.hypot(to_c[0], to_c[1])
        ux, uy = to_c[0] / tl, to_c[1] / tl
        K12.add_chain_span(
            bm,
            (cx + 56.0, cy + (26.0 if py > 0 else -26.0), Z_RING + 12.0),
            (px + ux * 84.0, py + uy * 84.0, 488.0),
            link_r=4.6, segs=12, mat_idx=M_IRON, sag_cm=28.0,
        )

    # =========================================================================
    # 5) MONUMENTAL CARVED CUT-STONE & CURVED-OAK BOSS GATEHOUSE (Exit_Boss, X = 2135..2480)
    #    True 24-voussoir radial tapered semicircular arch + smooth curved spandrel + molded
    #    impost capitals + corbelled stone entablature cornice + sculpted iron Boss Crest!
    # =========================================================================
    xa = 2135.0
    za = sample_floor(xa, 0.0)
    arch_hw = 224.0
    spring_z = za + 216.0
    r_vous_in = 222.0
    r_vous_out = 282.0
    z_frieze = spring_z + r_vous_out + 38.0   # 536 cm

    # 5A) Battered Plinths -> Coursed Chamfered Ashlar Gatehouse Pilasters -> Molded Impost Capitals!
    for sy in (-1.0, 1.0):
        py_pier = sy * (arch_hw + 76.0)
        # 2-step chamfered ashlar base plinth buried -48 cm into floor
        K12.add_box_ue(bm, (xa, py_pier, za - 12.0), (138.0, 168.0, 74.0), mat_idx=M_ROCK, bevel_cm=2.2)
        K12.add_box_ue(bm, (xa, py_pier, za + 36.0), (126.0, 152.0, 26.0), mat_idx=M_ROCK, bevel_cm=1.8)
        # 4 clean coursed ashlar pilaster tiers with recessed chamfered joints
        for zi in range(4):
            z_blk = za + 68.0 + zi * 37.0
            bw = 138.0 if zi % 2 == 0 else 132.0
            bd = 114.0 if zi % 2 == 0 else 108.0
            K12.add_box_ue(bm, (xa, py_pier, z_blk), (bd, bw, 35.5), mat_idx=M_ROCK, bevel_cm=1.6)
        # 3-step projecting Molded Stone Impost Capital carrying the radial arch springers cleanly!
        K12.add_box_ue(bm, (xa, py_pier - sy * 4.0, spring_z - 14.0), (126.0, 156.0, 14.0), mat_idx=M_ROCK, bevel_cm=1.4)
        K12.add_box_ue(bm, (xa, py_pier - sy * 6.0, spring_z + 1.0),  (138.0, 170.0, 18.0), mat_idx=M_ROCK, bevel_cm=1.6)
        # Coursed upper ashlar cheek wall filling |y|=274..352 seamlessly between arch spandrel & outer buttress (ZERO vertical slot!)
        h_upper = z_frieze - (spring_z + 6.0)
        for uci in range(5):
            z_u = (spring_z + 6.0) + (uci + 0.5) * (h_upper / 5.0)
            K12.add_box_ue(bm, (xa + 12.0, sy * 314.0, z_u),
                           (104.0, 84.0, h_upper / 5.0 - 1.5), mat_idx=M_ROCK, bevel_cm=1.4)
        # Side outer flanking buttress walls tying pilasters seamlessly into East curved cavern walls
        K12.add_box_ue(bm, (xa + 16.0, sy * (arch_hw + 174.0), 0.5 * (za - 30.0 + z_frieze)),
                       (120.0, 124.0, z_frieze - za + 30.0), mat_idx=M_ROCK, bevel_cm=1.8)
        # Inner beveled oak jamb post + bolted blackened-iron tie-straps
        K12.add_box_ue(bm, (xa + 12.0, sy * (arch_hw + 2.0), za + 104.0), (62.0, 34.0, 240.0), mat_idx=M_WOOD, bevel_cm=0.7)
        for sz_i in (44.0, 120.0, 194.0):
            K12.add_box_ue(bm, (xa + 12.0, sy * (arch_hw + 2.0), za + sz_i), (68.0, 38.0, 12.0), mat_idx=M_IRON, bevel_cm=0.3)

    # 5B) 24 TRUE RADIAL TAPERED CUT-STONE VOUSSOIRS + SMOOTH CURVED SPANDREL WALL (ZERO STAIR-STEPS!)
    n_vous = 24
    for vi in range(n_vous):
        a0 = math.pi * (vi / n_vous)
        a1 = math.pi * ((vi + 1) / n_vous)
        is_key = (vi in (11, 12))
        if not is_key:
            # Alternating subtle masonry relief depth (116 / 124 cm) for crisp carved stone rhythm
            dep = 124.0 if (vi % 2 == 0) else 116.0
            r_out_v = r_vous_out + (4.0 if vi % 2 == 0 else 0.0)
            _add_radial_voussoir_ue(bm, xa - 2.0, 0.0, spring_z, dep, r_vous_in, r_out_v, a0, a1, mat_idx=M_ROCK, bevel_cm=1.6)
        # Smooth recessed ashlar spandrel panel cleanly filling r_vous_out..z_frieze (zero jagged steps!)
        _add_curved_spandrel_panel_ue(bm, xa + 12.0, 0.0, spring_z, 102.0, r_vous_out - 6.0, a0, a1, z_frieze, mat_idx=M_ROCK, bevel_cm=1.0)
        # Smooth 24-segment curved beveled oak inner arch ring snugly recessed behind front stone voussoirs!
        p0 = (xa + 14.0, (r_vous_in - 7.0) * math.cos(a0), spring_z + (r_vous_in - 7.0) * math.sin(a0))
        p1 = (xa + 14.0, (r_vous_in - 7.0) * math.cos(a1), spring_z + (r_vous_in - 7.0) * math.sin(a1))
        dv = (Vector(p1) - Vector(p0)).normalized()
        K12.add_beam_ue(bm, tuple(Vector(p0) - dv * 5.0), tuple(Vector(p1) + dv * 5.0),
                        62.0, 28.0, mat_idx=M_WOOD, bevel_cm=0.5)
        if vi in (4, 9, 14, 19):
            am = 0.5 * (a0 + a1)
            ca_m, sa_m = math.cos(am), math.sin(am)
            K12.add_beam_ue(
                bm,
                (xa + 14.0, (r_vous_in - 20.0) * ca_m, spring_z + (r_vous_in - 20.0) * sa_m),
                (xa + 14.0, (r_vous_in + 6.0) * ca_m, spring_z + (r_vous_in + 6.0) * sa_m),
                66.0, 11.0, mat_idx=M_IRON, bevel_cm=0.25,
            )

    # 5C) Hero Carved Projecting Trapezoidal Stone Keystone + Sculpted Forged-Iron Boss Escutcheon Crest!
    a_k0 = math.pi * (11.0 / n_vous)
    a_k1 = math.pi * (13.0 / n_vous)
    _add_radial_voussoir_ue(bm, xa - 8.0, 0.0, spring_z, 134.0, r_vous_in - 6.0, r_vous_out + 24.0, a_k0, a_k1, mat_idx=M_ROCK, bevel_cm=2.0)
    # Sculpted layered blackened-iron Boss Escutcheon Shield & Keystone Clamps mounted onto the carved keystone!
    zk_ctr = spring_z + r_vous_in + 46.0
    xk_face = xa - 77.0
    K12.add_box_ue(bm, (xk_face, 0.0, zk_ctr), (9.0, 52.0, 66.0), mat_idx=M_IRON, bevel_cm=1.4)
    K12.add_box_ue(bm, (xk_face - 4.5, 0.0, zk_ctr), (6.5, 34.0, 34.0), rot_pyr=(0.0, 0.0, 45.0), mat_idx=M_IRON, bevel_cm=0.9)
    K12.add_box_ue(bm, (xk_face - 8.0, 0.0, zk_ctr), (5.0, 15.0, 15.0), rot_pyr=(0.0, 0.0, 45.0), mat_idx=M_STEEL, bevel_cm=0.4)
    K12.add_box_ue(bm, (xk_face - 2.0, 0.0, zk_ctr), (6.5, 66.0, 9.5), mat_idx=M_IRON, bevel_cm=0.3)
    K12.add_box_ue(bm, (xk_face - 2.0, 0.0, zk_ctr), (6.5, 9.5, 78.0), mat_idx=M_IRON, bevel_cm=0.3)
    # Upper & lower forged-iron keystone wrap clamps locking the shield into the stone crest
    for dz_cl in (-39.0, 39.0):
        K12.add_box_ue(bm, (xk_face + 12.0, 0.0, zk_ctr + dz_cl), (28.0, 38.0, 7.5), mat_idx=M_IRON, bevel_cm=0.3)
    for sy_r in (-19.0, 19.0):
        for sz_r in (-23.0, 23.0):
            K12.add_cyl_ue(bm, (xk_face - 2.0, sy_r, zk_ctr + sz_r), (xk_face - 6.5, sy_r, zk_ctr + sz_r), 2.6, 2.2, segs=6, mat_idx=M_STEEL)

    # 5D) Multi-Tier Carved Stone Entablature Cornice with 11 Corbel Brackets & Rock-Locking Upper Bulkhead!
    # Lower architrave trim bar -> 11 carved stone dentil corbels -> overhanging beveled cornice -> deep vault lock!
    K12.add_box_ue(bm, (xa + 4.0, 0.0, z_frieze + 10.0), (124.0, 790.0, 22.0), mat_idx=M_ROCK, bevel_cm=1.6)
    for ci in range(-5, 6):
        K12.add_box_ue(bm, (xa - 10.0, ci * 72.0, z_frieze + 26.0), (144.0, 28.0, 22.0), mat_idx=M_ROCK, bevel_cm=1.4)
    K12.add_box_ue(bm, (xa - 8.0, 0.0, z_frieze + 46.0), (156.0, 836.0, 24.0), mat_idx=M_ROCK, bevel_cm=2.0)
    K12.add_box_ue(bm, (xa + 22.0, 0.0, z_frieze + 108.0), (138.0, 880.0, 108.0), mat_idx=M_ROCK, bevel_cm=2.0)

    # Twin battered oak haulage bents behind the stone Boss Arch (X = 2310 & 2465) with staggered crown & side lagging!
    boss_bents = [2310.0, 2465.0]
    for bi, gx in enumerate(boss_bents):
        zf = sample_floor(gx, 0.0)
        h_cap = 388.0
        for sy in (-1.0, 1.0):
            K12.add_box_ue(bm, (gx, sy * 218.0, zf - 14.0), (52.0, 54.0, 72.0), mat_idx=M_ROCK, bevel_cm=1.5)
            K12.add_beam_ue(bm, (gx, sy * 216.0, zf + 18.0), (gx, sy * 194.0, zf + h_cap), 32.0, 32.0, mat_idx=M_WOOD, bevel_cm=0.8)
            K12.add_box_ue(bm, (gx, sy * 214.0, zf + 24.0), (38.0, 38.0, 14.0), mat_idx=M_IRON, bevel_cm=0.4)
            K12.add_beam_ue(bm, (gx, sy * 200.0, zf + h_cap * 0.72), (gx, sy * 114.0, zf + h_cap - 8.0), 24.0, 24.0, mat_idx=M_WOOD, bevel_cm=0.6)
            K12.add_box_ue(bm, (gx, sy * 192.0, zf + h_cap - 8.0), (40.0, 42.0, 26.0), mat_idx=M_IRON, bevel_cm=0.4)
        K12.add_box_ue(bm, (gx, 0.0, zf + h_cap + 10.0), (36.0, 452.0, 36.0), mat_idx=M_WOOD, bevel_cm=0.8)
        K12.add_box_ue(bm, (gx, 0.0, zf + h_cap + 10.0), (42.0, 72.0, 42.0), mat_idx=M_IRON, bevel_cm=0.4)

    # Staggered oak crown & side lagging bridging Boss Arch -> Bent 1 -> Bent 2
    for x_a, x_b in [(xa + 42.0, boss_bents[0]), (boss_bents[0], boss_bents[1])]:
        for ci in range(-3, 4):
            K12.add_beam_ue(bm, (x_a, ci * 52.0, 418.0), (x_b, ci * 52.0, 418.0), 30.0, 12.0, mat_idx=M_WOOD, bevel_cm=0.4)
        for sy in (-1.0, 1.0):
            for hz in (105.0, 190.0, 275.0, 345.0):
                ly = sy * _lerp(222.0, 200.0, hz / 390.0)
                K12.add_beam_ue(bm, (x_a, ly, hz), (x_b, ly, hz), 12.0, 30.0, mat_idx=M_WOOD, bevel_cm=0.4)

    # =========================================================================
    # 6) THREE GROUNDED TWIN-BENT INCOMING BRANCH PORTALS (Entry_Main/Left/Right)
    # =========================================================================
    for s in SOCKETS[:3]:
        px, py, _ = s["pos"]
        rad = math.radians(s["outward_yaw"])
        fx, fy = math.cos(rad), math.sin(rad)
        lx, ly = -fy, fx
        yaw = s["outward_yaw"]
        h_cap = 378.0

        bent_ds = [285.0, 465.0]
        for dist_in in bent_ds:
            ax, ay = px - fx * dist_in, py - fy * dist_in
            zf = sample_floor(ax, ay)
            for sy in (-1.0, 1.0):
                bx, by = ax + lx * (sy * 212.0), ay + ly * (sy * 212.0)
                tx, ty = ax + lx * (sy * 194.0), ay + ly * (sy * 194.0)
                # Stepped stone plinth + iron base shoe + battered oak jamb post
                K12.add_box_ue(bm, (bx, by, zf - 14.0), (54.0, 56.0, 72.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_ROCK, bevel_cm=1.5)
                K12.add_box_ue(bm, (bx, by, zf + 24.0), (38.0, 38.0, 14.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_IRON, bevel_cm=0.4)
                K12.add_beam_ue(bm, (bx, by, zf + 18.0), (tx, ty, zf + h_cap), 30.0, 30.0, mat_idx=M_WOOD, bevel_cm=0.8)
                # Diagonal knee brace + iron top corner tie-plate
                K12.add_beam_ue(bm, (ax + lx * (sy * 198.0), ay + ly * (sy * 198.0), zf + h_cap * 0.72),
                                (ax + lx * (sy * 114.0), ay + ly * (sy * 114.0), zf + h_cap - 6.0),
                                22.0, 22.0, mat_idx=M_WOOD, bevel_cm=0.5)
                K12.add_box_ue(bm, (tx, ty, zf + h_cap - 8.0), (38.0, 40.0, 24.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_IRON, bevel_cm=0.4)
            # Crown cap beam + central iron crest strap
            K12.add_box_ue(bm, (ax, ay, zf + h_cap + 10.0), (36.0, 444.0, 34.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_WOOD, bevel_cm=0.8)
            K12.add_box_ue(bm, (ax, ay, zf + h_cap + 10.0), (42.0, 68.0, 40.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_IRON, bevel_cm=0.4)

        # Staggered crown lagging & low cut-stone wing retaining curbs connecting the twin bents!
        a0x, a0y = px - fx * bent_ds[0], py - fy * bent_ds[0]
        a1x, a1y = px - fx * bent_ds[1], py - fy * bent_ds[1]
        for ci in (-3, -2, -1, 0, 1, 2, 3):
            if ci == 0:
                K12.add_beam_ue(bm, (a0x, a0y, h_cap + 34.0), (a1x, a1y, h_cap + 34.0), 28.0, 14.0, mat_idx=M_IRON, bevel_cm=0.3)
            else:
                off = ci * 56.0
                K12.add_beam_ue(bm, (a0x + lx * off, a0y + ly * off, h_cap + 34.0),
                                (a1x + lx * off, a1y + ly * off, h_cap + 34.0), 30.0, 12.0, mat_idx=M_WOOD, bevel_cm=0.4)
        for sy in (-1.0, 1.0):
            # Low cut-stone wing curb running along outer side of twin bents into the chamber rock bay
            wx, wy = 0.5 * (a0x + a1x) + lx * (sy * 238.0), 0.5 * (a0y + a1y) + ly * (sy * 238.0)
            K12.add_box_ue(bm, (wx, wy, sample_floor(wx, wy) + 6.0), (220.0, 52.0, 62.0),
                           rot_pyr=(0.0, yaw, 0.0), mat_idx=M_ROCK, bevel_cm=1.6)

    # =========================================================================
    # 7) PERIMETER CUT-STONE RETAINING CURBS IN THE 4 CURVED ROCK WALL BAYS!
    #    Strictly clear of all 4 doorway throats -> gives grounded architectural enclosure!
    # =========================================================================
    n_perim = 36
    for i in range(n_perim):
        a0 = math.tau * i / n_perim
        a1 = math.tau * (i + 1) / n_perim
        am = 0.5 * (a0 + a1)
        deg = math.degrees(am)
        # Wrap to [-180, 180] and keep wide clearance around all 4 doorway rays (0°, ±120°, 180°)
        deg_w = ((deg + 180.0) % 360.0) - 180.0
        if any(abs(((deg_w - ray + 180.0) % 360.0) - 180.0) < 23.0 for ray in (0.0, 120.0, -120.0, 180.0)):
            continue
        rx_c, ry_c = 1045.0, 1085.0
        p0 = (cx + rx_c * math.cos(a0), cy + ry_c * math.sin(a0))
        p1 = (cx + rx_c * math.cos(a1), cy + ry_c * math.sin(a1))
        mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        seg_l = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) + 14.0
        yaw = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        zf = sample_floor(mx, my)
        # Cut-stone curb buried -48 cm into scree, rising +32 cm above floor + chamfered coping capstone!
        K12.add_box_ue(bm, (mx, my, zf - 8.0), (seg_l, 56.0, 82.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_ROCK, bevel_cm=2.0)
        K12.add_box_ue(bm, (mx, my, zf + 34.0), (seg_l + 4.0, 64.0, 13.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_ROCK, bevel_cm=1.4)
        if i % 3 == 0:
            # Periodic weathered-oak retaining cribbing post anchored back into the karst rock wall!
            K12.add_box_ue(bm, (p0[0], p0[1], zf + 16.0), (68.0, 68.0, 92.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_ROCK, bevel_cm=1.8)
            K12.add_box_ue(bm, (p0[0], p0[1], zf + 62.0), (74.0, 74.0, 10.0), rot_pyr=(0.0, yaw, 0.0), mat_idx=M_IRON, bevel_cm=0.4)

    # Export with R10B's 3D PCA grain-aligned UVs & per-piece weathering vertex colors!
    meta, (ue_v, ue_t) = R10B.export_timber_kit(
        bm, "SM_CAV_RConv_Kit", dst_fbx,
        ["DarkWood", "DeckPlank", "RailSleeper", "ScaleIron", "Steel", "HostRock"],
        floor_z_fn=sample_floor,
    )
    print(f"[RCONV-KIT] Exported {dst_fbx.name} in {time.time()-t0:.2f}s | tris={len(ue_t):,}")
    return meta, BVHTree.FromPolygons(ue_v, ue_t)


def build_rconv_hism_dressing(shell_bvh: BVHTree, terr_bvh: BVHTree, kit_bvh: BVHTree):
    """Places rich, grounded, zero-overlap karst formations & authentic quarry storytelling props across
    the 4 perimeter bays & vaulted ceiling using 100% resident dungeon HISM assets (+0 MB extra VRAM!)."""
    cx, cy = CENTER_XY
    rng = random.Random(20261207)

    def sample_floor(x: float, y: float) -> float:
        hit = terr_bvh.ray_cast(Vector((x, y, 260.0)), Vector((0.0, 0.0, -1.0)), 520.0)[0]
        return float(hit.z) if hit is not None else 0.0

    def sample_ceil(x: float, y: float, z_floor: float = 0.0) -> float:
        hit = shell_bvh.ray_cast(Vector((x, y, z_floor + 120.0)), Vector((0.0, 0.0, 1.0)), 1800.0)[0]
        return float(hit.z) if hit is not None else 980.0

    def is_clear_of_lanes_and_pillars(x: float, y: float, margin_lane: float = 245.0, margin_hub: float = 465.0) -> bool:
        if math.hypot(x - cx, y - cy) < margin_hub:
            return False
        if _dist_to_any_lane_scalar(x, y) < margin_lane:
            return False
        for px, py in PILLAR_XY:
            if math.hypot(x - px, y - py) < 155.0:
                return False
        # Must lie comfortably inside open cavern floor (not buried in solid VDB rock!)
        if float(eval_rconv_sdf(np.array([x], dtype=np.float32), np.array([y], dtype=np.float32), np.array([90.0], dtype=np.float32))[0]) > -45.0:
            return False
        return True

    add_h, finalize_h = RV2.make_hism_builder(sample_floor, kit_bvh=kit_bvh)

    # 1) Ceiling Flared-Root Karst Stalactites (5-point ceiling slope probing -> buried deep into outer dome bays!)
    #    Keep clear of the central hoist rig AND the 4 doorway sightlines so zero stalactites dangle in front of arches!
    stal_pts = []
    for ring_r, count in [(740.0, 14), (940.0, 16)]:
        for k in range(count):
            a = math.tau * (k + rng.uniform(-0.18, 0.18)) / count
            deg_w = ((math.degrees(a) + 180.0) % 360.0) - 180.0
            if any(abs(((deg_w - ray + 180.0) % 360.0) - 180.0) < 20.0 for ray in (0.0, 120.0, -120.0, 180.0)):
                continue
            sx = cx + ring_r * math.cos(a)
            sy = cy + ring_r * math.sin(a)
            if any(math.hypot(sx - px, sy - py) < 220.0 for px, py in PILLAR_XY):
                continue
            stal_pts.append((sx, sy))
    RV2.add_r8_stalactites_hism(add_h, stal_pts, sample_floor, sample_ceil, rng, min_clear=435.0, allow_hero=False)

    # Track ground clearances so random boulders/stalagmites NEVER collide with curated alcove props!
    _prop_rad = {
        "barrel": 36.0, "crate_a": 40.0, "crate_b": 42.0, "bucket": 24.0, "rope": 24.0,
        "pickaxe": 42.0, "shovel": 40.0, "hammer": 22.0, "sack": 30.0, "log_pile": 56.0,
        "ore_cart": 88.0, "ashlar_stack": 68.0, "gravel_screen": 64.0, "shoring_prop": 36.0,
        "offcut_crib": 56.0, "rubble_a": 45.0, "rubble_b": 52.0, "stalagmite_sm": 42.0, "stalagmite_cl": 58.0,
    }
    placed_guard: list[tuple[float, float, float]] = []

    def try_place_ground(pkey: str, x: float, y: float, yaw: float, sc: float, z_off: float = -2.0,
                         margin_lane: float = 220.0, margin_hub: float = 445.0) -> bool:
        if not is_clear_of_lanes_and_pillars(x, y, margin_lane=margin_lane, margin_hub=margin_hub):
            return False
        rad = _prop_rad.get(pkey, 36.0) * sc + 16.0
        if pkey != "chips":
            for ox, oy, orad in placed_guard:
                if math.hypot(x - ox, y - oy) < (rad + orad):
                    return False
            placed_guard.append((x, y, rad))
        add_h(pkey, x, y, yaw, sc, z_off=z_off)
        return True

    # 2) Four Authentic Grounded Quarry Work-Bay Alcoves (100% dark mine-calibrated props, ZERO floating shoring sticks!)
    curated_props = [
        # --- NE Bay (North flank between Entry_Left (-120 deg) & Exit_Boss (0 deg), Y < 0) ---
        ("ore_cart",      1410.0, -845.0,  -28.0, 1.00,  0.0),
        ("ashlar_stack",  1635.0, -895.0,   18.0, 0.86,  0.0),
        ("log_pile",      1175.0, -895.0,  -72.0, 0.96,  0.0),
        ("crate_b",       1740.0, -790.0,   52.0, 1.04,  0.0),
        ("crate_a",       1255.0, -765.0,   32.0, 1.04,  0.0),
        ("barrel",        1355.0, -700.0,  112.0, 1.00,  0.0),
        ("rope",          1545.0, -760.0,   45.0, 1.05,  0.0),
        ("pickaxe",       1460.0, -685.0,   64.0, 1.00,  0.0),
        ("chips",         1450.0, -810.0,   12.0, 1.15, -2.0),

        # --- SE Bay (South flank between Entry_Right (+120 deg) & Exit_Boss (0 deg), Y > 0) ---
        ("ore_cart",      1415.0, +845.0,  +24.0, 1.00,  0.0),
        ("log_pile",      1175.0, +885.0,  +68.0, 0.96,  0.0),
        ("offcut_crib",   1645.0, +870.0,  -22.0, 0.88,  0.0),
        ("crate_b",       1285.0, +760.0,  -38.0, 1.04,  0.0),
        ("barrel",        1560.0, +745.0,  -85.0, 1.00,  0.0),
        ("sack",          1640.0, +695.0,   72.0, 1.05,  0.0),
        ("bucket",        1195.0, +735.0,   20.0, 1.00,  0.0),
        ("shovel",        1375.0, +710.0,  -52.0, 1.00,  0.0),
        ("hammer",        1505.0, +825.0,  115.0, 1.05,  0.0),
        ("chips",         1380.0, +815.0,  -40.0, 1.15, -2.0),

        # --- NW Bay (West-North flank between Entry_Main (180 deg) & Entry_Left (-120 deg), Y < 0) ---
        ("log_pile",       445.0, -595.0,   26.0, 0.92,  0.0),
        ("crate_a",        530.0, -705.0,  -44.0, 1.00,  0.0),
        ("barrel",         425.0, -695.0,   88.0, 0.98,  0.0),
        ("ashlar_stack",   630.0, -650.0,  -15.0, 0.84,  0.0),
        ("rope",           565.0, -565.0,   14.0, 1.00,  0.0),
        ("bucket",         485.0, -490.0,  -62.0, 1.00,  0.0),

        # --- SW Bay (West-South flank between Entry_Main (180 deg) & Entry_Right (+120 deg), Y > 0) ---
        ("ashlar_stack",   455.0, +605.0,  -28.0, 0.84,  0.0),
        ("crate_b",        550.0, +725.0,   38.0, 1.00,  0.0),
        ("barrel",         435.0, +720.0,  -75.0, 0.98,  0.0),
        ("sack",           615.0, +625.0,  110.0, 1.04,  0.0),
        ("pickaxe",        535.0, +525.0,  -42.0, 1.00,  0.0),

        # --- Boss Gatehouse Flanking Guard Bays (grounded supply stacks — ZERO floating shoring sticks!) ---
        ("log_pile",      1995.0, -575.0,   34.0, 0.90,  0.0),
        ("barrel",        1940.0, -455.0,  140.0, 1.00,  0.0),
        ("crate_a",       2035.0, -430.0,  -18.0, 1.00,  0.0),
        ("log_pile",      1995.0, +575.0,  -34.0, 0.90,  0.0),
        ("barrel",        1940.0, +455.0, -140.0, 1.00,  0.0),
        ("sack",          2030.0, +435.0,   62.0, 1.04,  0.0),
    ]

    placed_curated = 0
    for pkey, px, py, yaw, sc, zb in curated_props:
        if try_place_ground(pkey, px, py, yaw, sc, z_off=zb, margin_lane=220.0, margin_hub=440.0):
            placed_curated += 1

    # 3) Perimeter Karst Stalagmites & Limestone Boulders/Rubble nestled into the 4 wall-base scree bays!
    for i in range(44):
        a = math.tau * (i + rng.uniform(-0.2, 0.2)) / 44.0
        deg_w = ((math.degrees(a) + 180.0) % 360.0) - 180.0
        if any(abs(((deg_w - ray + 180.0) % 360.0) - 180.0) < 24.0 for ray in (0.0, 120.0, -120.0, 180.0)):
            continue
        r_b = rng.uniform(875.0, 1020.0)
        bx, by = cx + r_b * math.cos(a), cy + r_b * math.sin(a)
        yaw = rng.uniform(-180.0, 180.0)
        if i % 4 == 0:
            ok = try_place_ground("stalagmite_cl" if (i % 8 == 0) else "stalagmite_sm", bx, by, yaw, rng.uniform(0.75, 1.15), z_off=-8.0, margin_lane=235.0, margin_hub=470.0)
        elif i % 3 == 0:
            ok = try_place_ground("rubble_b", bx, by, yaw, rng.uniform(0.68, 1.08), z_off=-6.0, margin_lane=235.0, margin_hub=470.0)
        else:
            ok = try_place_ground("rubble_a", bx, by, yaw, rng.uniform(0.62, 1.02), z_off=-5.0, margin_lane=235.0, margin_hub=470.0)
        if ok and i % 2 == 0:
            add_h("chips", bx + rng.uniform(-55, 55), by + rng.uniform(-55, 55), rng.uniform(-180, 180), rng.uniform(0.8, 1.2), z_off=-2.0)

    # Subtle stone chips hugging the 4 monumental pillar plinth bases
    for px, py in PILLAR_XY:
        for k in range(3):
            a = math.tau * k / 3.0 + rng.uniform(-0.3, 0.3)
            add_h("chips", px + 118.0 * math.cos(a), py + 118.0 * math.sin(a), rng.uniform(-180, 180), rng.uniform(0.75, 1.05), z_off=-2.0)

    his_groups = finalize_h()
    # Dark wet mine-calibrated overrides covering EVERY material slot (AshlarStackB has 7 slots, StoneChipsScatterA has 3!)
    _rock_m = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock"
    _oak_m = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak"
    for g in his_groups:
        mesh_p = g.get("mesh", "")
        if "SM_QRY_AshlarStackB" in mesh_p:
            # Slots: 0=DarkWood, 1=FreshLime, 2=LimeStone, 3=Oak, 4=Stone, 5=OiledOak, 6=WeatheredBed
            g["mat_overrides"] = [_oak_m, _rock_m, _rock_m, _oak_m, _rock_m, _oak_m, _rock_m]
        elif "SM_QRY_StoneChipsScatterA" in mesh_p:
            # Slots: 0=FreshLime, 1=LimeStone, 2=Stone
            g["mat_overrides"] = [_rock_m, _rock_m, _rock_m]
    total_inst = sum(len(g["instances"]) for g in his_groups)
    print(f"[RCONV-HISM] Built {len(his_groups)} resident HISM groups ({total_inst} grounded instances, curated={placed_curated}/{len(curated_props)})")
    return his_groups


def audit_rconv(shell_bvh, terr_bvh, kit_bvh):
    probes = {}
    for s in SOCKETS:
        px, py, pz = s["pos"]
        hf = terr_bvh.ray_cast(Vector((px, py, 260.0)), Vector((0.0, 0.0, -1.0)), 500.0)[0]
        hc = shell_bvh.ray_cast(Vector((px, py, 40.0)), Vector((0.0, 0.0, 1.0)), 1400.0)[0]
        fz = float(hf.z) if hf is not None else None
        cz = float(hc.z) if hc is not None else None
        err = abs(fz - pz) if fz is not None else 999.0
        hr = (cz - fz) if (fz is not None and cz is not None) else None
        probes[s["name"]] = {
            "expected_z": pz, "actual_z": round(fz, 2) if fz is not None else None,
            "err_cm": round(err, 2), "headroom_cm": round(hr, 1) if hr is not None else None,
        }

    # Walkability scan along all 4 branches from each socket -> Center (1300, 0)
    cx, cy = CENTER_XY
    lanes = {}
    for s in SOCKETS:
        px, py, _ = s["pos"]
        prev_z = None
        max_step = 0.0
        min_hr = 9999.0
        for i in range(33):
            t = i / 32.0
            x = px + (cx - px) * t
            y = py + (cy - py) * t
            hf = terr_bvh.ray_cast(Vector((x, y, 240.0)), Vector((0.0, 0.0, -1.0)), 400.0)[0]
            hk_f = kit_bvh.ray_cast(Vector((x, y, 40.0)), Vector((0.0, 0.0, -1.0)), 60.0)[0]
            fz = max(float(hf.z) if hf else -999.0, float(hk_f.z) if hk_f else -999.0)
            hc_s = shell_bvh.ray_cast(Vector((x, y, fz + 40.0)), Vector((0.0, 0.0, 1.0)), 1500.0)[0]
            hc_k = kit_bvh.ray_cast(Vector((x, y, fz + 40.0)), Vector((0.0, 0.0, 1.0)), 1500.0)[0]
            cz = min(float(hc_s.z) if hc_s else 9999.0, float(hc_k.z) if hc_k else 9999.0)
            if fz < -100.0 or cz > 9000.0:
                max_step = 999.0; min_hr = 0.0; break
            if prev_z is not None:
                max_step = max(max_step, abs(fz - prev_z))
            min_hr = min(min_hr, cz - fz)
            prev_z = fz
        lanes[s["name"]] = {"max_step_cm": round(max_step, 2), "min_headroom_cm": round(min_hr, 1)}

    # 360-deg watertightness check from center (1300, 0, 180)
    vp = Vector((cx, cy, 180.0))
    leaks = 0
    for iz in range(9):
        elev = math.radians(-30.0 + 15.0 * iz)
        for ia in range(32):
            az = math.tau * ia / 32.0
            d = Vector((math.cos(elev) * math.cos(az), math.cos(elev) * math.sin(az), math.sin(elev))).normalized()
            if shell_bvh.ray_cast(vp, d, 5000.0)[0] is None and terr_bvh.ray_cast(vp, d, 5000.0)[0] is None:
                aims_door = any(
                    d.dot((Vector((s["pos"][0], s["pos"][1], 190.0)) - vp).normalized()) > 0.88
                    for s in SOCKETS
                )
                if not aims_door:
                    leaks += 1

    passed = (
        all(p["err_cm"] <= 0.3 and (p["headroom_cm"] or 0.0) >= 340.0 for p in probes.values())
        and all(lr["max_step_cm"] <= 6.5 and lr["min_headroom_cm"] >= 340.0 for lr in lanes.values())
        and leaks == 0
    )
    return {"passed": passed, "probes": probes, "lanes": lanes, "unexpected_leaks": leaks}


def main():
    shell_meta, shell_bvh = build_rconv_shell(OUT_DIR / "SM_CAV_RConv_Shell.fbx")
    terr_meta,  terr_bvh  = build_rconv_terrain(OUT_DIR / "SM_CAV_RConv_Terrain.fbx")
    kit_meta,   kit_bvh   = build_rconv_kit(OUT_DIR / "SM_CAV_RConv_Kit.fbx", shell_bvh, terr_bvh)
    his_groups = build_rconv_hism_dressing(shell_bvh, terr_bvh, kit_bvh)
    audit = audit_rconv(shell_bvh, terr_bvh, kit_bvh)

    # 8 ue5-lighting-workflow compliant chiaroscuro practical pools (0 shadow casters, Unitless, k=5.6..6.4, InvExp=0.76..0.78!)
    lights = [
        {"label": "RConv_Light_TurntableKey", "loc": [1300.0,     0.0, 465.0], "intensity": 30.0, "radius": 1860.0, "falloff_exp": 5.9, "rgb": [244, 186, 124], "source_radius": 150.0, "soft_source_radius": 215.0, "inv_exp": 0.78, "spec_scale": 0.16, "max_draw": 5800.0, "fade_range": 1000.0},
        {"label": "RConv_Light_VaultUpRig",   "loc": [1300.0,     0.0, 775.0], "intensity": 20.0, "radius": 1720.0, "falloff_exp": 5.6, "rgb": [206, 178, 148], "source_radius": 170.0, "soft_source_radius": 240.0, "inv_exp": 0.78, "spec_scale": 0.16, "max_draw": 5800.0, "fade_range": 1000.0},
        {"label": "RConv_Light_BossGate",     "loc": [2240.0,     0.0, 320.0], "intensity": 28.0, "radius": 1520.0, "falloff_exp": 6.0, "rgb": [252, 148,  86], "source_radius": 135.0, "soft_source_radius": 195.0, "inv_exp": 0.76, "spec_scale": 0.16, "max_draw": 5600.0, "fade_range": 1000.0},
        {"label": "RConv_Light_MainEntry",    "loc": [ 340.0,     0.0, 275.0], "intensity": 22.0, "radius": 1440.0, "falloff_exp": 5.9, "rgb": [166, 194, 226], "source_radius": 130.0, "soft_source_radius": 190.0, "inv_exp": 0.76, "spec_scale": 0.16, "max_draw": 5400.0, "fade_range": 1000.0},
        {"label": "RConv_Light_LeftEntry",    "loc": [ 670.0, -1090.0, 275.0], "intensity": 23.0, "radius": 1480.0, "falloff_exp": 5.8, "rgb": [168, 194, 224], "source_radius": 135.0, "soft_source_radius": 195.0, "inv_exp": 0.76, "spec_scale": 0.16, "max_draw": 5400.0, "fade_range": 1000.0},
        {"label": "RConv_Light_RightEntry",   "loc": [ 670.0,  1090.0, 275.0], "intensity": 23.0, "radius": 1480.0, "falloff_exp": 5.8, "rgb": [168, 194, 224], "source_radius": 135.0, "soft_source_radius": 195.0, "inv_exp": 0.76, "spec_scale": 0.16, "max_draw": 5400.0, "fade_range": 1000.0},
        {"label": "RConv_Light_PillarNE",     "loc": [1580.0,  -640.0, 265.0], "intensity": 14.5, "radius": 1080.0, "falloff_exp": 6.4, "rgb": [238, 178, 114], "source_radius":  95.0, "soft_source_radius": 145.0, "inv_exp": 0.76, "spec_scale": 0.20, "max_draw": 5200.0, "fade_range": 950.0},
        {"label": "RConv_Light_PillarSE",     "loc": [1580.0,   640.0, 265.0], "intensity": 14.5, "radius": 1080.0, "falloff_exp": 6.4, "rgb": [238, 178, 114], "source_radius":  95.0, "soft_source_radius": 145.0, "inv_exp": 0.76, "spec_scale": 0.20, "max_draw": 5200.0, "fade_range": 950.0},
    ]

    plan = {
        "id": "R_Conv_TriRouteHall",
        "title": "断脉总汇玄关",
        "role": "convergence_hub",
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket":  {"pos": [2600.0, 0.0, 0.0], "yaw": 0.0},
        "extra_entries": [
            {"name": "Entry_Left",  "pos": [575.0, -1256.0, 0.0], "yaw":  60.0},
            {"name": "Entry_Right", "pos": [575.0,  1256.0, 0.0], "yaw": -60.0},
        ],
        "bounds_min": shell_meta["min_cm"],
        "bounds_max": shell_meta["max_cm"],
        "shell": shell_meta,
        "terrain": terr_meta,
        "kit": kit_meta,
        "his_instances": his_groups,
        "lights": lights,
        "audit": audit,
    }
    PLAN_JSON.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[RCONV-AUDIT]", json.dumps(audit, indent=2))
    if not audit["passed"]:
        raise RuntimeError(f"R_Conv BVH audit FAILED: {audit}")
    print("RCONV_BUILD_OK")


if __name__ == "__main__":
    main()
