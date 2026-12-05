"""Blender 5.1 + Native OpenVDB Builder for White Cliffs Quarry Cavern —
8 Combat-Tuned Transition Small Rooms (M1..M8) + Spline-Ready Curved Mine Tunnel Kit!

Exports under F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/:
  1. SM_CAV_M_CurvedTunnelSeg.fbx     — 400cm spline-deformable (+X) curved rock+floor+timber tunnel sleeve (25cm rings!)
  2. SM_CAV_M_PortalSocketCollar.fbx  — Universal 3.8m x 3.8m overlapping rock+timber doorway seam collar
  3. For each room M1..M8 (local Entry Socket = (0,0,0) inward +X, standardized 3.8m x 3.8m portals):
     - SM_CAV_T_M{k}_Shell.fbx        — Native OpenVDB closed double-sided karst shell (0 leaks, LINEAR VCol!)
     - SM_CAV_T_M{k}_Terrain.fbx      — 20cm-grid 2K-relief walkable heightmap floor (M_CAV_R10_MineFloor VCol!)
     - SM_CAV_T_M{k}_Kit.fbx          — Bespoke combat-tuned architectural props/bridges/stairs/pillars/rails
     - Optional SM_CAV_T_M3_Water.fbx / SM_CAV_T_M4_AbyssMist.fbx
  4. transition-rooms-plan.json       — Full socket, bounds, neutral Event/Combat anchors & ue5-lighting-workflow lights
  5. transition_rooms_bvh_audit.json  — Automated 360-deg watertightness, headroom & socket grounding audit across all 8 rooms!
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

import build_cavern_r8_camp_and_terrain as R8
import build_cavern_vdb_shell as VDB
import cavern_heightmap_disp as HMD
import sculpt_cavern_r11_kits as K11
import sculpt_cavern_r12_kits as K12

TR_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms")
TR_SRC.mkdir(parents=True, exist_ok=True)
PROD_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms")
PROD_OUT.mkdir(parents=True, exist_ok=True)

VOXEL_CM = 20.0        # Crisp 20 cm VDB resolution for small rooms!
OUTER_THICK = 88.0     # 88 cm thick solid rock jacket -> 0 light leaks, rock-solid Lumen SDF!
PORTAL_HW = 195.0      # 3.90 m inner rock throat (frames crisp 3.8 m clear doorway!)
PORTAL_H  = 385.0      # 3.85 m arch height


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def np_ss(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# =============================================================================
# 1) SPLINE-READY CURVED MINE TUNNEL SEGMENT (Option A — USplineMeshComponent!)
#    Forward Axis = +X (0..400 cm), 17 rings (every 25cm) for silky-smooth bends!
#    Uses World-Space Triplanar rock & floor materials -> ZERO UV stretch on bends!
# =============================================================================
def sculpt_curved_tunnel_segment(fbx_path: Path):
    """Builds a 400 cm-long spline-deformable rock-and-timber tunnel segment along +X.
    End profiles at X=0 and X=400 are IDENTICAL so consecutive spline segments weld with 0.0mm seam!"""
    bm = bmesh.new()
    # Slots: 0=MineRock (Triplanar!), 1=MineFloor (World-space POM!), 2=DarkWood, 3=ScaleIron
    L = 400.0
    n_x = 16  # 17 rings -> 25 cm spacing -> silky smooth 60 deg bends in USplineMeshComponent!

    # Horseshoe cross-section around walkable flat floor (Y in [-196..+196], arch crown Z = 392 cm)
    # Floor width flat across Y in [-170..+170] at Z = 0.0, climbing smoothly up arched rock walls!
    n_arch = 20
    arch_angles = [math.pi * (i / n_arch) for i in range(n_arch + 1)]  # 0 (+Y right wall) -> pi (-Y left wall)

    def sample_rock_pt(x_cm: float, idx: int, outer: bool = False):
        # Periodic subtle rock roughness along X (sin/cos of 2*pi*x/L -> EXACT match at X=0 and X=L!)
        ang = arch_angles[idx]
        ca, sa = math.cos(ang), math.sin(ang)
        hw = 206.0
        spring_z = 162.0
        crown_r = 228.0
        if idx == 0:
            py, pz = hw, -14.0
        elif idx == n_arch:
            py, pz = -hw, -14.0
        else:
            # Smooth vertical-to-vaulted arch transition
            t_side = abs(ca)
            py = hw * ca
            pz = spring_z * min(1.0, sa * 2.2) + crown_r * (sa ** 1.12)
            # Keep bottom skirt cleanly below floor Z=0
            if idx in (1, n_arch - 1):
                pz = 74.0
            elif idx in (2, n_arch - 2):
                pz = 148.0
        if outer:
            # Solid 70 cm outward backing shell so Lumen SDF & shadow casters see thick rock!
            ny, nz = ca, max(0.15, sa)
            nl = math.hypot(ny, nz)
            return (x_cm, py + (ny / nl) * 72.0, pz + (nz / nl) * 72.0)
        # Subtle periodic karst rock strata ripple (STRICTLY outward >= 0 -> never narrows clearance!)
        px_p = math.tau * (x_cm / L)
        ripple = (
            6.5 * (0.5 + 0.5 * math.sin(px_p + idx * 1.15))
            + 3.5 * (0.5 + 0.5 * math.cos(px_p * 2.0 - idx * 0.85))
        ) * (0.0 if idx in (0, n_arch) else 1.0)
        ny, nz = ca, max(0.0, sa)
        nl = max(1e-4, math.hypot(ny, nz))
        return (x_cm, py + (ny / nl) * ripple, pz + (nz / nl) * ripple)

    # A) Inner & Outer Rock Arch Shell (mat_idx=0 MineRock)
    in_rings, out_rings = [], []
    for ix in range(n_x + 1):
        xc = L * (ix / n_x)
        r_in, r_out = [], []
        for ia in range(n_arch + 1):
            p = sample_rock_pt(xc, ia, outer=False)
            q = sample_rock_pt(xc, ia, outer=True)
            r_in.append(bm.verts.new((p[0] * 0.01, -p[1] * 0.01, p[2] * 0.01)))
            r_out.append(bm.verts.new((q[0] * 0.01, -q[1] * 0.01, q[2] * 0.01)))
        in_rings.append(r_in)
        out_rings.append(r_out)

    for ix in range(n_x):
        for ia in range(n_arch):
            # Inward-facing inner rock face
            fi = bm.faces.new((in_rings[ix][ia], in_rings[ix + 1][ia], in_rings[ix + 1][ia + 1], in_rings[ix][ia + 1]))
            fi.material_index = 0; fi.smooth = True
            # Outward-facing solid backing jacket
            fo = bm.faces.new((out_rings[ix][ia], out_rings[ix][ia + 1], out_rings[ix + 1][ia + 1], out_rings[ix + 1][ia]))
            fo.material_index = 0; fo.smooth = True
        # Seal lower wall base skirt cleanly below floor (-14 -> -60 cm)
        for end_i in (0, n_arch):
            v0, v1 = in_rings[ix][end_i], in_rings[ix + 1][end_i]
            w0, w1 = out_rings[ix][end_i], out_rings[ix + 1][end_i]
            fb = bm.faces.new((v0, w0, w1, v1) if end_i == 0 else (v0, v1, w1, w0))
            fb.material_index = 0; fb.smooth = False

    # B) Walkable Flat-Crowned Subdivided Shale Floor (mat_idx=1 MineFloor, 10 transverse strips for smooth bend!)
    n_fy = 10
    fl_rings = []
    for ix in range(n_x + 1):
        xc = L * (ix / n_x)
        px_p = math.tau * (xc / L)
        ring = []
        for iy in range(n_fy + 1):
            ty = -1.0 + 2.0 * (iy / n_fy)  # -1..+1
            py = ty * 224.0
            # Perfectly flat across walkable middle |ty| <= 0.78, gentle +7cm rocky curb lip at outer wall edges!
            edge = max(0.0, (abs(ty) - 0.78) / 0.22)
            pz = (edge * edge) * 9.5 + 0.8 * math.sin(px_p + ty * 3.1) * (1.0 - edge)
            ring.append(bm.verts.new((xc * 0.01, -py * 0.01, pz * 0.01)))
        fl_rings.append(ring)
    for ix in range(n_x):
        for iy in range(n_fy):
            ff = bm.faces.new((fl_rings[ix][iy], fl_rings[ix + 1][iy], fl_rings[ix + 1][iy + 1], fl_rings[ix][iy + 1]))
            ff.material_index = 1; ff.smooth = True

    # C) Authentic Mine Timber Shoring Bent centered at X = 200 cm (mat_idx=2 DarkWood, 3 ScaleIron)
    #    Clears Y in [-186..+186] and Z up to +360 cm -> full player standing + dodging headroom!
    bx = 200.0
    h_cap = 356.0
    for sy in (-1.0, 1.0):
        # Grounded stone/iron footing shoe + battered heavy oak timber post
        K12.add_box_ue(bm, (bx, sy * 196.0, -8.0), (40.0, 42.0, 56.0), mat_idx=0, bevel_cm=1.2)
        K12.add_beam_ue(bm, (bx, sy * 195.0, 14.0), (bx, sy * 176.0, h_cap), 26.0, 26.0, mat_idx=2, bevel_cm=0.7)
        K12.add_box_ue(bm, (bx, sy * 194.0, 20.0), (32.0, 32.0, 12.0), mat_idx=3, bevel_cm=0.3)
        # Diagonal knee brace supporting crown beam
        K12.add_beam_ue(bm, (bx, sy * 181.0, h_cap * 0.72), (bx, sy * 102.0, h_cap - 6.0), 19.0, 19.0, mat_idx=2, bevel_cm=0.5)
        K12.add_box_ue(bm, (bx, sy * 175.0, h_cap - 8.0), (32.0, 34.0, 22.0), mat_idx=3, bevel_cm=0.3)
    # Heavy overhead timber cap beam + center iron splice plate
    K12.add_box_ue(bm, (bx, 0.0, h_cap + 6.0), (28.0, 398.0, 30.0), mat_idx=2, bevel_cm=0.7)
    K12.add_box_ue(bm, (bx, 0.0, h_cap + 6.0), (34.0, 52.0, 34.0), mat_idx=3, bevel_cm=0.3)

    # Export with proper Floor Vertex Colors (R=0.80 dark slate, G=0.22 ballast, B=0.25 damp, A=0.22 rock!)
    # and clean normal recalculation!
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        # Ensure upward normal on floor faces
        if f.material_index == 1 and f.normal.z < 0.0:
            f.normal_flip()
        for lp in f.loops:
            co = lp.vert.co
            ux, uy, uz = co.x * 100.0, -co.y * 100.0, co.z * 100.0
            if f.material_index == 1:
                lp[uv_lay].uv = (ux / 400.0, uy / 400.0)
                edge = clamp((abs(uy) - 140.0) / 70.0, 0.0, 1.0)
                lp[col_lay] = (0.82 * (1.0 - 0.5 * edge), 0.28 * (1.0 - edge), 0.24 + 0.35 * edge, 0.25 + 0.65 * edge)
            elif f.material_index == 0:
                lp[uv_lay].uv = (ux / 200.0, (uy + uz) / 200.0)
                damp = clamp(1.0 - max(0.0, uz) / 140.0, 0.0, 1.0)
                lp[col_lay] = (damp, 0.72, 0.25, 1.0)
            else:
                lp[uv_lay].uv = (uz / 120.0, (ux + uy) / 90.0)
                mud = clamp(1.0 - max(0.0, uz) / 55.0, 0.0, 1.0)
                lp[col_lay] = (1.0 - mud, 0.85, 0.45, 1.0)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("SM_CAV_M_CurvedTunnelSeg")
    bm.to_mesh(me); bm.free()
    for mn in ("MineRock", "MineFloor", "DarkWood", "ScaleIron"):
        me.materials.append(bpy.data.materials.new(mn))
    me.update()
    obj = bpy.data.objects.new("SM_CAV_M_CurvedTunnelSeg", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    mn = [round(min(v[i] for v in ue_v), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_v), 2) for i in range(3)]
    meta = {"name": "SM_CAV_M_CurvedTunnelSeg", "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": len(me.loop_triangles)}
    print(f"[TUNNEL-KIT] {meta['name']} | bounds={mn}..{mx} tris={meta['tris']}")
    return meta


# =============================================================================
# 2) UNIVERSAL OVERLAPPING PORTAL SOCKET COLLAR (Seals ALL Room <-> Curved Tunnel Seams!)
#    Local origin = exact Socket Center (0, 0, 0), axis along X (-145..+145 cm)!
# =============================================================================
def sculpt_portal_socket_collar(fbx_path: Path):
    """Sculpts a heavy flared cut-stone & weathered oak mine portal collar spanning X=-145..+145 cm
    around a clear 380cm W x 375cm H arched opening — 100% seals ANY room-to-spline-tunnel junction!"""
    bm = bmesh.new()
    # Slots: 0=MineRock, 1=DarkWood, 2=ScaleIron
    hw = 190.0
    h_open = 368.0
    # Heavy flared solid stone portal wing cheeks & overhead spandrel mantle (buries deeply into BOTH room rock & tunnel!)
    for sy in (-1.0, 1.0):
        # Overlapping ashlar jamb blocks
        for zi in range(7):
            K12.add_box_ue(bm, (0.0, sy * (hw + 62.0), -40.0 + zi * 58.0),
                           (250.0, 134.0, 62.0), mat_idx=0, bevel_cm=2.2)
        # Wide outer rock-seal flange burying into irregular VDB doorway lips
        K12.add_box_ue(bm, (0.0, sy * (hw + 165.0), 195.0),
                       (220.0, 195.0, 580.0), mat_idx=0, bevel_cm=2.5)
        # Inner heavy battered oak timber jamb post + iron strap collars (at X = -78 & +78 cm)
        for bx in (-72.0, 72.0):
            K12.add_beam_ue(bm, (bx, sy * (hw + 4.0), -18.0), (bx, sy * (hw - 8.0), h_open),
                            28.0, 28.0, mat_idx=1, bevel_cm=0.7)
            K12.add_box_ue(bm, (bx, sy * (hw - 2.0), 185.0), (34.0, 34.0, 14.0), mat_idx=2, bevel_cm=0.3)
            K12.add_beam_ue(bm, (bx, sy * (hw - 4.0), h_open * 0.74), (bx, sy * (hw - 82.0), h_open - 4.0),
                            20.0, 20.0, mat_idx=1, bevel_cm=0.5)

    # Heavy crown stone lintel & tall upper rock seal hood (Z = 368..540 cm -> ZERO ceiling gap!)
    K12.add_box_ue(bm, (0.0, 0.0, h_open + 42.0), (260.0, hw * 2.0 + 460.0, 88.0), mat_idx=0, bevel_cm=2.5)
    K12.add_box_ue(bm, (0.0, 0.0, h_open + 128.0), (220.0, hw * 2.0 + 520.0, 128.0), mat_idx=0, bevel_cm=2.8)
    for bx in (-72.0, 72.0):
        K12.add_box_ue(bm, (bx, 0.0, h_open + 8.0), (30.0, hw * 2.0 + 52.0, 32.0), mat_idx=1, bevel_cm=0.7)
        K12.add_box_ue(bm, (bx, 0.0, h_open + 8.0), (36.0, 56.0, 36.0), mat_idx=2, bevel_cm=0.3)
    # Flush cut-stone threshold sill plate (Z = -18..+0.8 cm -> 0.0cm walk transition!)
    K12.add_box_ue(bm, (0.0, 0.0, -18.0), (240.0, hw * 2.0 + 40.0, 37.0), mat_idx=0, bevel_cm=1.4)

    meta, _ = K12.export_r12_kit(bm, "SM_CAV_M_PortalSocketCollar", fbx_path,
                                 ["MineRock", "DarkWood", "ScaleIron"], floor_z_fn=lambda _x, _y: 0.0)
    return meta


# =============================================================================
# 3) GENERIC OPENVDB WATERTIGHT SMALL-ROOM SHELL EXTRACTOR + 2K RELIEF TERRAIN
# =============================================================================
def extract_room_vdb_shell(name: str, fbx_path: Path, bounds_xyz, sdf_eval_fn, floor_z_fn,
                           entry_throat_clip_x: float, exit_pt, exit_yaw_deg: float, seed: int):
    """Evaluates a closed 3D geological karst SDF on a 20cm OpenVDB grid, clips clean Entry & Exit doorway
    throats, extracts double-sided (inner + 88cm outer backing) watertight mesh with LINEAR RGBA VCol!"""
    (x0, x1), (y0, y1), (z0, z1) = bounds_xyz
    xs = np.arange(x0, x1 + VOXEL_CM * 0.5, VOXEL_CM, dtype=np.float32)
    ys = np.arange(y0, y1 + VOXEL_CM * 0.5, VOXEL_CM, dtype=np.float32)
    zs = np.arange(z0, z1 + VOXEL_CM * 0.5, VOXEL_CM, dtype=np.float32)
    nx, ny, nz = len(xs), len(ys), len(zs)

    sdf_vol = np.empty((nx, ny, nz), dtype=np.float32)
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    for ix in range(nx):
        xx = np.full_like(yy, xs[ix])
        d = sdf_eval_fn(xx, yy, zz)
        # Add crisp stratified karst limestone strata & angular fracture relief (zeroed in doorway throats!)
        n_mac = VDB.value_noise3(xx * 0.0024 + seed * 0.37, yy * 0.0024 - seed * 0.21, zz * 0.0036 + 1.3)
        n_mid = VDB.value_noise3(xx * 0.0068 - seed * 0.19, yy * 0.0068 + 4.1, zz * 0.0095 - 2.7)
        strata = np.sin(zz * 0.032 + n_mac * 3.4 + (xx + yy) * 0.0018)
        crag = (1.0 - np.abs(n_mid * 2.0 - 1.0)) * 2.0 - 1.0
        disp = 24.0 * strata + 22.0 * (n_mac - 0.5) + 14.0 * crag
        # Protect doorway throats (within 320 cm of Entry or Exit) so portals stay 100% crisp & unobstructed!
        d_ent = np.sqrt(xx * xx + yy * yy)
        d_ext = np.sqrt((xx - exit_pt[0]) ** 2 + (yy - exit_pt[1]) ** 2)
        m_prot = np_ss(180.0, 380.0, np.minimum(d_ent, d_ext))
        sdf_vol[ix, :, :] = d + disp * m_prot

    # Extract Inner (iso=0.0) & Outer Backing (iso=+88.0) via Native OpenVDB!
    def run_vdb_iso(iso_val: float, invert_winding: bool):
        grid = vdb.FloatGrid()
        grid.copyFromArray(sdf_vol)
        pts_i, tris_a, quads_a = grid.convertToPolygons(isovalue=iso_val, adaptivity=0.025)
        tri_list = []
        if len(tris_a):
            tri_list.append(tris_a)
        if len(quads_a):
            q = quads_a
            tri_list.append(np.stack([q[:, 0], q[:, 1], q[:, 2]], axis=1))
            tri_list.append(np.stack([q[:, 0], q[:, 2], q[:, 3]], axis=1))
        tris = np.concatenate(tri_list, axis=0).astype(np.int32)
        pts = np.stack([
            x0 + pts_i[:, 0] * VOXEL_CM,
            y0 + pts_i[:, 1] * VOXEL_CM,
            z0 + pts_i[:, 2] * VOXEL_CM,
        ], axis=1).astype(np.float32)
        if invert_winding:
            tris = tris[:, [0, 2, 1]]
        return pts, tris

    in_pts, in_tris = run_vdb_iso(0.0, invert_winding=False)
    out_pts, out_tris = run_vdb_iso(OUTER_THICK, invert_winding=True)

    # Clip triangles protruding past exact Entry plane (x < entry_throat_clip_x) or Exit plane (proj_exit > 0)!
    er = math.radians(exit_yaw_deg)
    edx, edy = math.cos(er), math.sin(er)

    def clip_portals(pts_arr, tris_arr):
        cx = (pts_arr[tris_arr[:, 0], 0] + pts_arr[tris_arr[:, 1], 0] + pts_arr[tris_arr[:, 2], 0]) / 3.0
        cy = (pts_arr[tris_arr[:, 0], 1] + pts_arr[tris_arr[:, 1], 1] + pts_arr[tris_arr[:, 2], 1]) / 3.0
        cz = (pts_arr[tris_arr[:, 0], 2] + pts_arr[tris_arr[:, 1], 2] + pts_arr[tris_arr[:, 2], 2]) / 3.0
        # Clip ONLY the actual Entry & Exit doorway throat apertures (preserve 100% of rock walls & ceiling spandrels!)
        bad_in = (cx < entry_throat_clip_x) & (np.abs(cy) < 222.0) & (cz > -48.0) & (cz < 410.0)
        ex_fwd = (cx - exit_pt[0]) * edx + (cy - exit_pt[1]) * edy
        ex_lat = -(cx - exit_pt[0]) * edy + (cy - exit_pt[1]) * edx
        bad_out = (ex_fwd > 25.0) & (np.abs(ex_lat) < 222.0) & (cz > exit_pt[2] - 48.0) & (cz < exit_pt[2] + 410.0)
        keep = ~(bad_in | bad_out)
        t_keep = tris_arr[keep]
        u_idx, inv = np.unique(t_keep.ravel(), return_inverse=True)
        return pts_arr[u_idx], inv.reshape(-1, 3)

    in_pts, in_tris = clip_portals(in_pts, in_tris)
    out_pts, out_tris = clip_portals(out_pts, out_tris)

    # Compute LINEAR RGBA geological vertex colors for M_CAV_VDB_TriplanarKarst!
    fz_in = np.array([floor_z_fn(float(p[0]), float(p[1])) for p in in_pts], dtype=np.float32)
    h_ab = np.maximum(0.0, in_pts[:, 2] - fz_in)
    vc_r = 1.0 - np_ss(0.0, 140.0, h_ab)
    # Approximate cavity/ridge from local SDF gradient variation
    n_c = VDB.value_noise3(in_pts[:, 0] * 0.008 + seed, in_pts[:, 1] * 0.008, in_pts[:, 2] * 0.010)
    vc_g = np.clip(0.42 + 0.54 * n_c, 0.25, 0.98)
    vc_b = np.clip(np_ss(0.55, 0.92, n_c), 0.0, 1.0)
    vc_a = np.ones_like(vc_r)  # 1.0 = Mine Charcoal Shale Biome!
    in_vc = np.stack([vc_r, vc_g, vc_b, vc_a], axis=1).astype(np.float32)

    out_vc = np.zeros((len(out_pts), 4), dtype=np.float32)
    out_vc[:, 1] = 0.5
    out_vc[:, 3] = 1.0

    c_pts = np.concatenate([in_pts, out_pts], axis=0)
    c_vc  = np.concatenate([in_vc, out_vc], axis=0)
    c_tris = np.concatenate([in_tris, out_tris + len(in_pts)], axis=0)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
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
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )

    mn = [round(float(c_pts[:, k].min()), 2) for k in range(3)]
    mx = [round(float(c_pts[:, k].max()), 2) for k in range(3)]
    ue_v = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in c_pts]
    ue_t = [(int(t[0]), int(t[2]), int(t[1])) for t in c_tris]
    meta = {"name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": int(len(c_tris))}
    return meta, BVHTree.FromPolygons(ue_v, ue_t)


def build_room_terrain(name: str, fbx_path: Path, x0: float, x1: float, y0: float, y1: float,
                       eval_fn, entry_xy, exit_xy, exit_z: float, seed: int, cell_cm=22.0):
    """Builds a 2K-relief heightmap terrain mesh bound to M_CAV_R10_MineFloor (SRGB 4-ch VCol),
    guaranteed flush (0.0 cm) at Entry (0,0,0) and Exit (exit_xy, exit_z)!"""
    nx = max(48, int(round((x1 - x0) / cell_cm)))
    ny = max(48, int(round((y1 - y0) / cell_cm)))
    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    zb = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0, col = eval_fn(x, y)
            zb[iy, ix] = z0
            vc[iy, ix] = col

    # Calm displacement smoothly to 0.0 within 260 cm of Entry & Exit sockets for 0.0cm spline-tunnel handoff!
    d_in  = np.hypot(xx - entry_xy[0], yy - entry_xy[1])
    d_out = np.hypot(xx - exit_xy[0],  yy - exit_xy[1])
    sock_calm = np_ss(150.0, 320.0, np.minimum(d_in, d_out))
    rel = HMD.evaluate_world_height_relief_grid(
        xx + seed * 317.0, yy - seed * 211.0,
        amp_scale=0.58 * sock_calm, rubble_bias=np.full_like(xx, 0.42),
        macro_cm=5.4, meso_cm=1.3, fine_cm=0.30,
    )
    zf = zb + rel["dz_cm"]
    # Exact pin right inside doorway throat (±130cm)
    pin_in  = 1.0 - np_ss(90.0, 210.0, d_in)
    pin_out = 1.0 - np_ss(90.0, 210.0, d_out)
    zf = zf * (1.0 - pin_in)  + 0.0    * pin_in
    zf = zf * (1.0 - pin_out) + exit_z * pin_out

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [[bm.verts.new((float(xs[ix]) * 0.01, -float(ys[iy]) * 0.01, float(zf[iy, ix]) * 0.01))
              for ix in range(nx + 1)] for iy in range(ny + 1)]
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy + 1][ix], vgrid[iy + 1][ix + 1], vgrid[iy][ix + 1]))
            f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    dx_s = (x1 - x0) / nx
    dy_s = (y1 - y0) / ny
    for f in bm.faces:
        for lp in f.loops:
            ux, uy = lp.vert.co.x * 100.0, -lp.vert.co.y * 100.0
            lp[uv_lay].uv = (ux / 400.0, uy / 400.0)
            ix = int(clamp(round((ux - x0) / dx_s), 0, nx))
            iy = int(clamp(round((uy - y0) / dy_s), 0, ny))
            c = vc[iy, ix]
            lp[col_lay] = (float(c[0]), float(c[1]), float(c[2]), float(c[3]))

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.new("M_CAV_R10_MineFloor"))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_t = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in ue_v), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_v), 2) for i in range(3)]
    meta = {"name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": len(ue_t)}
    return meta, BVHTree.FromPolygons(ue_v, ue_t)


def add_flat_plane_fbx(name: str, fbx_path: Path, cx: float, cy: float, z: float, sx: float, sy: float, mat_slot: str):
    bm = bmesh.new()
    hx, hy = sx * 0.5, sy * 0.5
    vs = [
        bm.verts.new(((cx - hx) * 0.01, -(cy - hy) * 0.01, z * 0.01)),
        bm.verts.new(((cx + hx) * 0.01, -(cy - hy) * 0.01, z * 0.01)),
        bm.verts.new(((cx + hx) * 0.01, -(cy + hy) * 0.01, z * 0.01)),
        bm.verts.new(((cx - hx) * 0.01, -(cy + hy) * 0.01, z * 0.01)),
    ]
    f = bm.faces.new(tuple(vs))
    f.smooth = True
    bm.normal_update()
    if f.normal.z < 0.0:
        f.normal_flip()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, [(0.0, 0.0), (sx / 400.0, 0.0), (sx / 400.0, sy / 400.0), (0.0, sy / 400.0)]):
        lp[uv_lay].uv = uv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.new(mat_slot))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    mn = [round(cx - hx, 2), round(cy - hy, 2), round(z, 2)]
    mx = [round(cx + hx, 2), round(cy + hy, 2), round(z, 2)]
    return {"name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": 2}


def audit_room_bvh(room_id: str, shell_bvh: BVHTree, terr_bvh: BVHTree, kit_bvh: BVHTree,
                   exit_pt, exit_yaw_deg: float, audit_pts: list[tuple[float, float, float]]):
    """360-deg spherical GPU-backface watertightness + headroom + Entry/Exit socket floor height audit."""
    er = math.radians(exit_yaw_deg)
    edx, edy = math.cos(er), math.sin(er)
    open_leaks = 0
    min_hr = 9999.0

    for (vx, vy, vz) in audit_pts:
        # Standing headroom above floor
        hp_f, _ = R8.bvh_ray_down(terr_bvh, vx, vy, start_z=vz + 120.0)
        hp_k, _ = R8.bvh_ray_down(kit_bvh,  vx, vy, start_z=vz + 120.0)
        fz = max([h.z for h in (hp_f, hp_k) if h is not None] or [vz - 160.0])
        hc, _, _, _ = shell_bvh.ray_cast(Vector((vx, vy, fz + 80.0)), Vector((0.0, 0.0, 1.0)), 2200.0)
        if hc is not None:
            min_hr = min(min_hr, hc.z - fz)
        # 360-deg sphere rays (excluding ONLY open Entry & Exit 3.8m doorway apertures!)
        orig = Vector((vx, vy, fz + 165.0))
        for el_d in (-18, 0, 18, 42, 70):
            el = math.radians(el_d)
            cel, sel = math.cos(el), math.sin(el)
            for az_d in range(0, 360, 15):
                az = math.radians(az_d)
                rdir = Vector((cel * math.cos(az), cel * math.sin(az), sel)).normalized()
                # Check if ray passes through Entry aperture at cut plane x = -25 (|y|<=226, z in [-48..414])
                if rdir.x < -0.04:
                    t_e = (-25.0 - orig.x) / rdir.x
                    if t_e > 0.0:
                        pe = orig + rdir * t_e
                        if abs(pe.y) < 228.0 and -52.0 <= pe.z <= 416.0:
                            continue
                # Check if ray passes through Exit aperture at cut plane ex_fwd = +25
                denom = rdir.x * edx + rdir.y * edy
                if denom > 0.04:
                    t_o = ((exit_pt[0] + 25.0 * edx - orig.x) * edx + (exit_pt[1] + 25.0 * edy - orig.y) * edy) / denom
                    if t_o > 0.0:
                        po = orig + rdir * t_o
                        lat = -(po.x - exit_pt[0]) * edy + (po.y - exit_pt[1]) * edx
                        if abs(lat) < 228.0 and (exit_pt[2] - 52.0) <= po.z <= (exit_pt[2] + 416.0):
                            continue
                hp, _, _, _ = shell_bvh.ray_cast(orig, rdir, 4200.0)
                if hp is None and el_d < 0:
                    hp, _, _, _ = terr_bvh.ray_cast(orig, rdir, 4200.0)
                if hp is None:
                    open_leaks += 1
                    if open_leaks <= 5:
                        print(f"    [LEAK {room_id}] orig=({orig.x:.0f},{orig.y:.0f},{orig.z:.0f}) el={el_d} az={az_d} dir=({rdir.x:.2f},{rdir.y:.2f},{rdir.z:.2f})")

    # Socket exact elevation check
    he, _ = R8.bvh_ray_down(terr_bvh, 40.0, 0.0, start_z=200.0)
    ho, _ = R8.bvh_ray_down(terr_bvh, exit_pt[0] - edx * 40.0, exit_pt[1] - edy * 40.0, start_z=exit_pt[2] + 200.0)
    e_err = abs(he.z - 0.0) if he else 999.0
    o_err = abs(ho.z - exit_pt[2]) if ho else 999.0
    return {
        "room": room_id, "open_leaks": open_leaks, "min_headroom_cm": round(min_hr, 1),
        "entry_z_err_cm": round(e_err, 2), "exit_z_err_cm": round(o_err, 2),
        "pass": (open_leaks == 0 and min_hr >= 330.0 and e_err <= 2.5 and o_err <= 2.5),
    }


def make_portal_sdf(x, y, z, p0, p1, z0, z1):
    return VDB.sdf_arched_tunnel(x, y, z, [
        (p0[0], p0[1], z0, PORTAL_HW, PORTAL_H),
        (p1[0], p1[1], z1, PORTAL_HW, PORTAL_H),
    ])


# =============================================================================
# 4) BUILD ALL 8 COMBAT-TUNED TRANSITION SMALL ROOMS (M1 .. M8)
# =============================================================================
def build_all_8_rooms():
    rooms = []
    audits = []

    def add_room_kit(bm, room_code: str, mats: list[str], floor_fn):
        fbx = TR_SRC / f"SM_CAV_T_{room_code}_Kit.fbx"
        meta, (uv, ut) = K12.export_r12_kit(bm, f"SM_CAV_T_{room_code}_Kit", fbx, mats, floor_z_fn=floor_fn)
        return meta, BVHTree.FromPolygons(uv, ut)

    # -------------------------------------------------------------------------
    # M1: 环形矿柱采空室 (Ring Pillar Chamber — 17x15m, 185m2, H=7.6m, 360° Ring Loop!)
    # -------------------------------------------------------------------------
    ex1 = (1960.0, 0.0, 0.0)
    def sdf_m1(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 980.0, 0.0, -10.0, 760.0, 900.0, 900.0, 810.0, 810.0, 2.2)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1700.0, 0.0), (2140.0, 0.0), 0.0, 0.0)
        # Side carved tool alcoves (+/-Y)
        d_a1 = VDB.sdf_chamber_dome(x, y, z, 980.0, -760.0, -5.0, 420.0, 260.0, 260.0, 220.0, 220.0, 2.2)
        d_a2 = VDB.sdf_chamber_dome(x, y, z, 980.0,  760.0, -5.0, 420.0, 260.0, 260.0, 220.0, 220.0, 2.2)
        return VDB.smin_poly(VDB.smin_poly(d_main, np.minimum(d_in, d_out), 110.0), np.minimum(d_a1, d_a2), 95.0)

    def fl_m1(x, y):
        r = math.hypot(x - 980.0, y)
        berm = (1.0 - smoothstep(210.0, 320.0, r)) * 8.0
        return berm, (0.76, 0.25 + 0.5 * (1.0 - smoothstep(220.0, 350.0, r)), 0.24, 0.30)

    s1, sb1 = extract_room_vdb_shell("SM_CAV_T_M1_Shell", TR_SRC / "SM_CAV_T_M1_Shell.fbx",
                                     ((-340, 2360), (-1260, 1260), (-300, 1020)), sdf_m1, lambda x, y: fl_m1(x, y)[0],
                                     -25.0, ex1, 0.0, 101)
    t1, tb1 = build_room_terrain("SM_CAV_T_M1_Terrain", TR_SRC / "SM_CAV_T_M1_Terrain.fbx",
                                 -140, 2100, -1040, 1040, fl_m1, (0, 0), (1960, 0), 0.0, 101)
    bm = bmesh.new()
    # Central iron-hooped cut-stone & oak-cribbed pillar (R=220 -> leaves generous 5.2m circular combat ring!)
    K12.add_oct_prism_ue(bm, 980.0, 0.0, -90.0, 62.0, 238.0, 222.0, segs=8, mat_idx=0)
    K12.add_oct_prism_ue(bm, 980.0, 0.0, 56.0, 860.0, 204.0, 188.0, segs=8, mat_idx=0)
    for ci in range(8):
        a = math.radians(22.5 + ci * 45.0)
        K12.add_beam_ue(bm, (980.0 + 198.0 * math.cos(a), 198.0 * math.sin(a), 48.0),
                        (980.0 + 186.0 * math.cos(a), 186.0 * math.sin(a), 820.0), 22.0, 22.0, mat_idx=1, bevel_cm=0.6)
    for hz in (165.0, 345.0, 525.0):
        for ci in range(8):
            a0, a1 = math.radians(22.5 + ci * 45.0), math.radians(22.5 + (ci + 1) * 45.0)
            K12.add_beam_ue(bm, (980.0 + 214.0 * math.cos(a0), 214.0 * math.sin(a0), hz),
                            (980.0 + 214.0 * math.cos(a1), 214.0 * math.sin(a1), hz), 10.0, 16.0, mat_idx=2, bevel_cm=0.3)
    # 4 diagonal upper vault struts + flush circular cut-stone combat ring curb (R=450cm, +3cm flush!)
    for ci in range(4):
        a = math.radians(45.0 + ci * 90.0)
        K12.add_beam_ue(bm, (980.0 + 188.0 * math.cos(a), 188.0 * math.sin(a), 500.0),
                        (980.0 + 460.0 * math.cos(a), 460.0 * math.sin(a), 810.0), 24.0, 24.0, mat_idx=1, bevel_cm=0.6)
    for k in range(24):
        a0, a1 = math.tau * k / 24.0, math.tau * (k + 1) / 24.0
        K12.add_beam_ue(bm, (980.0 + 460.0 * math.cos(a0), 460.0 * math.sin(a0), 1.0),
                        (980.0 + 460.0 * math.cos(a1), 460.0 * math.sin(a1), 1.0), 34.0, 14.0, mat_idx=0, bevel_cm=0.8)
    # Timbered wall tool-alcove frames (+/-Y)
    for sy in (-1.0, 1.0):
        K12.add_box_ue(bm, (980.0, sy * 830.0, 115.0), (260.0, 48.0, 12.0), mat_idx=1, bevel_cm=0.4)
        for sx in (-125.0, 125.0):
            K12.add_beam_ue(bm, (980.0 + sx, sy * 820.0, -30.0), (980.0 + sx, sy * 820.0, 340.0), 22.0, 22.0, mat_idx=1)
    k1, kb1 = add_room_kit(bm, "M1", ["MineRock", "DarkWood", "ScaleIron"], lambda x, y: fl_m1(x, y)[0])
    audits.append(audit_room_bvh("M1", sb1, tb1, kb1, ex1, 0.0, [(450, 0, 0), (980, -480, 0), (980, 480, 0), (1500, 0, 0)]))
    rooms.append({
        "id": "M1_RingPillarChamber", "code": "M1", "name": "环形矿柱采空室", "tier": "standard", "area_m2": 185,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex1), "yaw": 0.0},
        "bounds_min": s1["min_cm"], "bounds_max": s1["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s1, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t1, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k1, "solid": True, "cast_shadow": True, "affect_df": True},
        ],
        "lights": [
            {"loc": [980.0, -480.0, 320.0], "intensity": 16.5, "radius": 1450.0, "falloff_exp": 6.4, "rgb": [168, 186, 210]},
            {"loc": [980.0,  480.0, 320.0], "intensity": 16.5, "radius": 1450.0, "falloff_exp": 6.4, "rgb": [202, 174, 142]},
            {"loc": [1520.0,   0.0, 280.0], "intensity": 14.0, "radius": 1350.0, "falloff_exp": 6.5, "rgb": [154, 176, 204]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1900.0, 0.0, 0.0],
            "E_Center": [980.0, -480.0, 0.0], "E_FlankA": [980.0, 520.0, 0.0], "E_FlankB": [1460.0, -340.0, 0.0],
            "E_High": [980.0, 740.0, 120.0], "E_SpawnA": [1420.0, 380.0, 0.0], "E_SpawnB": [1420.0, -380.0, 0.0], "E_SpawnC": [620.0, 480.0, 0.0],
        },
    })

    # -------------------------------------------------------------------------
    # M2: 弧形坍塌矿道岔口 (Collapsed Y-Switch — 16x12m, 148m2, H=5.8m, +45 deg Bend!)
    # -------------------------------------------------------------------------
    ex2 = (1560.0, 820.0, 0.0)
    eyaw2 = 45.0
    def sdf_m2(x, y, z):
        d_hub  = VDB.sdf_chamber_dome(x, y, z, 860.0, 120.0, -10.0, 580.0, 720.0, 740.0, 620.0, 640.0, 2.2)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (420.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1120.0, 380.0), (1720.0, 980.0), 0.0, 0.0)
        d_spur = VDB.sdf_arched_tunnel(x, y, z, [(820.0, -60.0, 0.0, 240.0, 420.0), (1380.0, -580.0, 0.0, 240.0, 400.0)])
        return VDB.smin_poly(VDB.smin_poly(d_hub, np.minimum(d_in, d_out), 110.0), d_spur, 110.0)

    def fl_m2(x, y):
        # Slight rubble mound inside collapsed dead-end spur around (1280, -490)
        dc = math.hypot(x - 1280.0, y - (-490.0))
        mnd = (1.0 - smoothstep(110.0, 290.0, dc)) * 32.0
        return mnd, (0.72, 0.45, 0.25, 0.38 + 0.45 * (1.0 - smoothstep(140.0, 320.0, dc)))

    s2, sb2 = extract_room_vdb_shell("SM_CAV_T_M2_Shell", TR_SRC / "SM_CAV_T_M2_Shell.fbx",
                                     ((-340, 2060), (-1060, 1340), (-300, 860)), sdf_m2, lambda x, y: fl_m2(x, y)[0],
                                     -25.0, ex2, eyaw2, 102)
    t2, tb2 = build_room_terrain("SM_CAV_T_M2_Terrain", TR_SRC / "SM_CAV_T_M2_Terrain.fbx",
                                 -140, 1780, -860, 1120, fl_m2, (0, 0), (ex2[0], ex2[1]), 0.0, 102)
    bm = bmesh.new()
    # Curving main narrow-gauge iron rails + sleepers from Entry (0,0) -> (780,0) -> Exit (1560, 820)
    pts_main = []
    for k in range(25):
        t = k / 24.0
        p0, p1, p2, p3 = Vector((40, 0, 0)), Vector((680, 0, 0)), Vector((1120, 360, 0)), Vector((1540, 800, 0))
        u = 1.0 - t
        pts_main.append((u**3)*p0 + 3*(u**2)*t*p1 + 3*u*(t**2)*p2 + (t**3)*p3)
    for k in range(len(pts_main) - 1):
        pa, pb = pts_main[k], pts_main[k + 1]
        dv = (pb - pa).normalized()
        lat = Vector((-dv.y, dv.x, 0.0))
        for sr in (-46.0, 46.0):
            K12.add_beam_ue(bm, (pa.x + lat.x * sr, pa.y + lat.y * sr, 5.5),
                            (pb.x + lat.x * sr, pb.y + lat.y * sr, 5.5), 5.0, 5.0, mat_idx=2, bevel_cm=0.2)
        if k % 2 == 0:
            K12.add_beam_ue(bm, (pa.x - lat.x * 78.0, pa.y - lat.y * 78.0, 1.5),
                            (pa.x + lat.x * 78.0, pa.y + lat.y * 78.0, 1.5), 14.0, 7.0, mat_idx=3, bevel_cm=0.3)
    # Collapsed dead-end spur rails + shattered oak pit-props & fallen boulders at (1180..1360, -400..-560)
    for k in range(6):
        t0, t1 = k / 6.0, (k + 1) / 6.0
        pa = Vector((660, 0, 0)).lerp(Vector((1220, -460, 0)), t0)
        pb = Vector((660, 0, 0)).lerp(Vector((1220, -460, 0)), t1)
        dv = (pb - pa).normalized(); lat = Vector((-dv.y, dv.x, 0.0))
        for sr in (-46.0, 46.0):
            K12.add_beam_ue(bm, (pa.x + lat.x * sr, pa.y + lat.y * sr, 5.5),
                            (pb.x + lat.x * sr, pb.y + lat.y * sr, 5.5), 5.0, 5.0, mat_idx=2, bevel_cm=0.2)
    # Dramatic cave-in boulder pile + snapped timber beams framing the dead-end pocket!
    for (bx, by, bz, sx, sy, sz, rot, sd) in [
        (1240, -490, 55, 195, 180, 145, (10, 25, -8), 201),
        (1340, -540, 85, 220, 210, 185, (-12, -30, 14), 202),
        (1160, -560, 42, 165, 150, 115, (8, 42, -5), 203),
    ]:
        K12.add_monolith_slab_ue(bm, (bx, by, bz), (sx, sy, sz), rot, sd, mat_idx=0)
    K12.add_beam_ue(bm, (1020, -290, -20), (1250, -460, 310), 26.0, 26.0, mat_idx=1, bevel_cm=0.6)
    K12.add_beam_ue(bm, (1150, -160, -20), (1320, -490, 240), 24.0, 24.0, mat_idx=1, bevel_cm=0.6)
    K12.add_beam_ue(bm, (1080, -450, 35),  (1290, -340, 185), 22.0, 22.0, mat_idx=1, bevel_cm=0.6)
    # Heavy oak junction shoring arch framing the Y-fork
    for (px, py) in [(540, -245), (540, 245), (1080, 540), (1280, 220)]:
        K12.add_beam_ue(bm, (px, py, -35), (px, py, 460), 26.0, 26.0, mat_idx=1, bevel_cm=0.6)
    K12.add_beam_ue(bm, (540, -255, 390), (540, 255, 390), 28.0, 30.0, mat_idx=1, bevel_cm=0.6)
    k2, kb2 = add_room_kit(bm, "M2", ["MineRock", "DarkWood", "ScaleIron", "RailSleeper"], lambda x, y: fl_m2(x, y)[0])
    audits.append(audit_room_bvh("M2", sb2, tb2, kb2, ex2, eyaw2, [(360, 0, 0), (840, 80, 0), (1200, 440, 0)]))
    rooms.append({
        "id": "M2_CollapsedYSwitch", "code": "M2", "name": "弧形坍塌矿道岔口", "tier": "compact", "area_m2": 148,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex2), "yaw": eyaw2},
        "bounds_min": s2["min_cm"], "bounds_max": s2["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s2, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t2, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k2, "solid": True, "cast_shadow": True, "affect_df": True},
        ],
        "lights": [
            {"loc": [780.0, 80.0, 290.0], "intensity": 17.5, "radius": 1380.0, "falloff_exp": 6.4, "rgb": [204, 174, 140]},
            {"loc": [1120.0, -280.0, 230.0], "intensity": 12.5, "radius": 1050.0, "falloff_exp": 6.6, "rgb": [146, 172, 200]},
            {"loc": [1260.0, 520.0, 260.0], "intensity": 14.0, "radius": 1180.0, "falloff_exp": 6.5, "rgb": [168, 186, 208]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1460.0, 720.0, 0.0],
            "E_Center": [840.0, 60.0, 0.0], "E_FlankA": [1040.0, -320.0, 0.0], "E_FlankB": [640.0, 380.0, 0.0],
            "E_High": [920.0, -390.0, 80.0], "E_SpawnA": [1160.0, 420.0, 0.0], "E_SpawnB": [1040.0, -300.0, 0.0], "E_SpawnC": [620.0, 360.0, 0.0],
        },
    })

    # -------------------------------------------------------------------------
    # M3: 浅水钟乳溶洞浅滩 (Flooded Karst Ford — 18x14m, 180m2, H=8.8m, ΔZ=-60cm!)
    # -------------------------------------------------------------------------
    ex3 = (1960.0, 420.0, -60.0)
    def sdf_m3(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 980.0, 210.0, -68.0, 850.0, 940.0, 940.0, 760.0, 760.0, 2.1)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (280.0, 0.0), 0.0, -18.0)
        d_out  = make_portal_sdf(x, y, z, (1680.0, 420.0), (2140.0, 420.0), -60.0, -60.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m3(x, y):
        # Smooth shallow seepage basin (water Z=-44 cm; basin floor Z=-58 cm -> only 14 cm deep, 100% smooth sprintable!)
        t_x = smoothstep(140.0, 1800.0, x)
        z_base = lerp(0.0, -60.0, t_x)
        r_b = math.hypot((x - 980.0) / 760.0, (y - 210.0) / 620.0)
        m_pool = 1.0 - smoothstep(0.72, 1.05, r_b)
        r_isl = math.hypot((x - 980.0) / 360.0, (y - 210.0) / 260.0)
        m_isl = 1.0 - smoothstep(0.75, 1.15, r_isl)
        z = lerp(z_base, -58.0, m_pool * 0.85)
        z = lerp(z, -24.0, m_isl * 0.90)
        wet = clamp(0.28 + 0.68 * m_pool * (1.0 - 0.65 * m_isl), 0.2, 0.96)
        return z, (0.65, 0.20, wet, 0.35 + 0.35 * m_pool)

    s3, sb3 = extract_room_vdb_shell("SM_CAV_T_M3_Shell", TR_SRC / "SM_CAV_T_M3_Shell.fbx",
                                     ((-340, 2360), (-920, 1340), (-360, 1140)), sdf_m3, lambda x, y: fl_m3(x, y)[0],
                                     -25.0, ex3, 0.0, 103)
    t3, tb3 = build_room_terrain("SM_CAV_T_M3_Terrain", TR_SRC / "SM_CAV_T_M3_Terrain.fbx",
                                 -140, 2100, -720, 1140, fl_m3, (0, 0), (ex3[0], ex3[1]), ex3[2], 103)
    w3 = add_flat_plane_fbx("SM_CAV_T_M3_Water", TR_SRC / "SM_CAV_T_M3_Water.fbx", 980.0, 210.0, -42.0, 1680.0, 1340.0, "CavernWater")
    bm = bmesh.new()
    # Broad smooth low weathered timber duckboard walkways + flat stone stepping slabs connecting Entry -> Island -> Exit!
    for (p0, p1) in [((240, 20, -14), (720, 145, -24)), ((1230, 275, -24), (1710, 400, -54))]:
        v0, v1 = Vector(p0), Vector(p1)
        dv = (v1 - v0).normalized(); lat = Vector((-dv.y, dv.x, 0.0))
        for sr in (-72.0, 72.0):
            K12.add_beam_ue(bm, v0 + lat * sr - Vector((0, 0, 14)), v1 + lat * sr - Vector((0, 0, 14)), 14.0, 14.0, mat_idx=1)
        n_pl = 14
        for pi in range(n_pl):
            pm = v0.lerp(v1, (pi + 0.5) / n_pl)
            yaw_p = math.degrees(math.atan2(dv.y, dv.x))
            K12.add_box_ue(bm, (pm.x, pm.y, pm.z), (28.0, 185.0, 7.0), rot_pyr=(0.0, yaw_p, 0.0), mat_idx=2, bevel_cm=0.4)
    # Flanking smooth low stone stepping pads across the South shallow ford for alternate combat path!
    for sx, sy, sz in [(480, -140, -38), (710, -210, -38), (980, -240, -38), (1240, -140, -40), (1480, 80, -44)]:
        K12.add_oct_prism_ue(bm, sx, sy, sz - 34.0, sz + 2.0, 96.0, 88.0, segs=7, mat_idx=0)
    # 10 Ceiling-anchored dark karst stalactites descending organically above the wet pool!
    rng3 = random.Random(103)
    for sx, sy in [(620, 420), (860, -280), (980, 560), (1180, -240), (1380, 480), (740, 180), (1220, 120), (540, -180), (1440, -80), (980, 220)]:
        hc, _, _, _ = sb3.ray_cast(Vector((sx, sy, 120.0)), Vector((0.0, 0.0, 1.0)), 1400.0)
        if hc is not None and hc.z > 480.0:
            sh = rng3.uniform(130.0, 215.0)
            K12.add_cyl_ue(bm, (sx, sy, hc.z + 32.0), (sx + rng3.uniform(-8, 8), sy + rng3.uniform(-8, 8), hc.z - sh),
                           rng3.uniform(22.0, 36.0), 3.0, segs=7, mat_idx=0)
    k3, kb3 = add_room_kit(bm, "M3", ["MineRock", "DarkWood", "DeckPlank"], lambda x, y: fl_m3(x, y)[0])
    audits.append(audit_room_bvh("M3", sb3, tb3, kb3, ex3, 0.0, [(420, 40, -15), (980, 210, -20), (980, -210, -40), (1540, 380, -45)]))
    rooms.append({
        "id": "M3_FloodedKarstFord", "code": "M3", "name": "浅水钟乳溶洞浅滩", "tier": "standard", "area_m2": 180,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex3), "yaw": 0.0},
        "bounds_min": s3["min_cm"], "bounds_max": s3["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s3, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t3, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k3, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "water", "meta": w3, "solid": False, "cast_shadow": False, "affect_df": False, "mat_tag": "water"},
        ],
        "lights": [
            {"loc": [980.0, 210.0, 260.0], "intensity": 18.0, "radius": 1650.0, "falloff_exp": 6.2, "rgb": [126, 174, 206]},
            {"loc": [460.0,  60.0, 240.0], "intensity": 13.0, "radius": 1220.0, "falloff_exp": 6.5, "rgb": [174, 182, 194]},
            {"loc": [1520.0, 360.0, 210.0], "intensity": 13.5, "radius": 1220.0, "falloff_exp": 6.5, "rgb": [132, 178, 210]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1880.0, 420.0, -60.0],
            "E_Center": [980.0, 210.0, -24.0], "E_FlankA": [980.0, -240.0, -38.0], "E_FlankB": [1120.0, 580.0, -44.0],
            "E_High": [980.0, 210.0, 80.0], "E_SpawnA": [1460.0, 260.0, -44.0], "E_SpawnB": [980.0, -240.0, -38.0], "E_SpawnC": [720.0, 540.0, -44.0],
        },
    })

    # -------------------------------------------------------------------------
    # M4: 竖井木桥裂隙堂 (Chasm Timber Bridge — 19x14m, 190m2, H=12.4m, Dual-Lane Combat!)
    # -------------------------------------------------------------------------
    ex4 = (2020.0, 0.0, 0.0)
    def sdf_m4(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 1010.0, 0.0, -560.0, 1240.0, 1010.0, 1010.0, 770.0, 770.0, 2.15)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1760.0, 0.0), (2200.0, 0.0), 0.0, 0.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m4(x, y):
        # Generous 6m North/South combat landings (X<660 & X>1360) + East cliff rock-shelf bypass (Y > +410)!
        # Deep rocky diagonal chasm in middle (X in [660..1360], Y < +400)!
        m_chasm_x = smoothstep(580.0, 740.0, x) * (1.0 - smoothstep(1280.0, 1440.0, x))
        m_bypass  = smoothstep(370.0, 460.0, y)
        m_chasm   = m_chasm_x * (1.0 - m_bypass)
        z = lerp(0.0, -520.0, m_chasm)
        return z, (0.74 * (1.0 - m_chasm), 0.22 * (1.0 - m_chasm), 0.25 + 0.55 * m_chasm, 0.30 + 0.65 * m_chasm)

    s4, sb4 = extract_room_vdb_shell("SM_CAV_T_M4_Shell", TR_SRC / "SM_CAV_T_M4_Shell.fbx",
                                     ((-340, 2420), (-1160, 1160), (-780, 1520)), sdf_m4, lambda x, y: fl_m4(x, y)[0],
                                     -25.0, ex4, 0.0, 104)
    t4, tb4 = build_room_terrain("SM_CAV_T_M4_Terrain", TR_SRC / "SM_CAV_T_M4_Terrain.fbx",
                                 -140, 2160, -960, 960, fl_m4, (0, 0), (ex4[0], ex4[1]), 0.0, 104)
    m4_mist = add_flat_plane_fbx("SM_CAV_T_M4_AbyssMist", TR_SRC / "SM_CAV_T_M4_AbyssMist.fbx", 1010.0, -60.0, -390.0, 1040.0, 1320.0, "AbyssMist")
    bm = bmesh.new()
    # Broad 4.8 m-wide Heavy Timber-and-Iron Main Mining Bridge spanning X = 520..1500, Y = -240..+240!
    for sy in (-215.0, -105.0, 105.0, 215.0):
        K12.add_beam_ue(bm, (500.0, sy, -18.0), (1520.0, sy, -18.0), 22.0, 28.0, mat_idx=1, bevel_cm=0.5)
    # Solid rock abutments & diagonal heavy oak truss struts bracing the bridge into the chasm cliff walls!
    for ax in (540.0, 1480.0):
        K12.add_box_ue(bm, (ax, 0.0, -180.0), (110.0, 520.0, 340.0), mat_idx=0, bevel_cm=2.0)
        for sy in (-215.0, 215.0):
            dx_s = 260.0 if ax < 1000 else -260.0
            K12.add_beam_ue(bm, (ax, sy, -260.0), (ax + dx_s, sy, -24.0), 26.0, 26.0, mat_idx=1, bevel_cm=0.6)
    # Solid continuous dark oak under-deck sheathing slab (Z=-7..-3.5cm -> zero arrow/loot/ray slip-through between planks!)
    K12.add_box_ue(bm, (1010.0, 0.0, -5.2), (985.0, 466.0, 4.0), mat_idx=1, bevel_cm=0.3)
    # Individual beveled bridge deck planks (Z = -4..+2 cm -> 0.0cm flush with landings!)
    n_bp = 30
    for pi in range(n_bp):
        px = lerp(520.0, 1500.0, (pi + 0.5) / n_bp)
        K12.add_box_ue(bm, (px, 0.0, -1.0), (29.5, 482.0, 7.0), mat_idx=2, bevel_cm=0.35)
    # Sturdy timber-and-iron bridge guardrails on both flanks + outer East cliff shelf guard posts!
    for sy in (-232.0, 232.0):
        K12.add_beam_ue(bm, (530.0, sy, 98.0), (1490.0, sy, 98.0), 12.0, 14.0, mat_idx=1, bevel_cm=0.3)
        K12.add_beam_ue(bm, (530.0, sy, 52.0), (1490.0, sy, 52.0), 9.0, 10.0, mat_idx=1, bevel_cm=0.25)
        for px in (540.0, 775.0, 1010.0, 1245.0, 1480.0):
            K12.add_beam_ue(bm, (px, sy, -28.0), (px, sy, 112.0), 15.0, 15.0, mat_idx=1, bevel_cm=0.4)
            K12.add_box_ue(bm, (px, sy, 100.0), (18.0, 18.0, 12.0), mat_idx=3, bevel_cm=0.2)
    # East cliff bypass curb & timber handrail along Y = +435
    K12.add_beam_ue(bm, (580.0, 425.0, 92.0), (1440.0, 425.0, 92.0), 11.0, 12.0, mat_idx=1, bevel_cm=0.3)
    for px in (600.0, 870.0, 1150.0, 1420.0):
        K12.add_beam_ue(bm, (px, 425.0, -25.0), (px, 425.0, 104.0), 14.0, 14.0, mat_idx=1, bevel_cm=0.3)
    # 4 Overhead Ceiling-Anchored Iron Chains hanging dramatically above the chasm!
    for cx, cy, z_end in [(780, -340, 290), (1240, -340, 310), (960, 310, 330), (1120, -450, 260)]:
        hc, _, _, _ = sb4.ray_cast(Vector((cx, cy, 200.0)), Vector((0.0, 0.0, 1.0)), 1500.0)
        if hc is not None:
            K12.add_chain_span(bm, (cx, cy, hc.z + 25.0), (cx, cy, z_end), link_r=4.6, segs=6, mat_idx=3, sag_cm=0.0)
    k4, kb4 = add_room_kit(bm, "M4", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], lambda x, y: fl_m4(x, y)[0])
    audits.append(audit_room_bvh("M4", sb4, tb4, kb4, ex4, 0.0, [(320, 0, 0), (1010, 0, 0), (1010, 560, 0), (1700, 0, 0)]))
    rooms.append({
        "id": "M4_ChasmTimberBridge", "code": "M4", "name": "竖井木桥裂隙堂", "tier": "vertical", "area_m2": 190,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex4), "yaw": 0.0},
        "bounds_min": s4["min_cm"], "bounds_max": s4["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s4, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t4, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k4, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "mist", "meta": m4_mist, "solid": False, "cast_shadow": False, "affect_df": False, "mat_tag": "abyss_mist"},
        ],
        "lights": [
            {"loc": [1010.0,   0.0, 320.0], "intensity": 18.5, "radius": 1750.0, "falloff_exp": 6.1, "rgb": [196, 174, 146]},
            {"loc": [1010.0, -180.0, -180.0], "intensity": 16.0, "radius": 1450.0, "falloff_exp": 6.2, "rgb": [104, 152, 204]},
            {"loc": [1010.0,  540.0, 260.0], "intensity": 13.0, "radius": 1200.0, "falloff_exp": 6.5, "rgb": [150, 174, 202]},
            {"loc": [1010.0,   0.0, 880.0], "intensity": 16.0, "radius": 1850.0, "falloff_exp": 6.0, "rgb": [122, 160, 204]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1940.0, 0.0, 0.0],
            "E_Center": [1010.0, 0.0, 4.0], "E_FlankA": [1010.0, 560.0, 0.0], "E_FlankB": [380.0, -340.0, 0.0],
            "E_High": [360.0, 260.0, 0.0], "E_SpawnA": [1620.0, 0.0, 0.0], "E_SpawnB": [1560.0, 420.0, 0.0], "E_SpawnC": [1580.0, -340.0, 0.0],
        },
    })

    # -------------------------------------------------------------------------
    # M5: 阶梯矿脉采掘台 (Stepped Ore Terrace — 18x15m, 205m2, H=9.2m, ΔZ=-240cm!)
    # -------------------------------------------------------------------------
    ex5 = (1980.0, 0.0, -240.0)
    def sdf_m5(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 990.0, 0.0, -255.0, 740.0, 960.0, 960.0, 800.0, 800.0, 2.2)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (240.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1740.0, 0.0), (2160.0, 0.0), -240.0, -240.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m5(x, y):
        # 3 Smooth Quarry Benches: Upper Z=0 (X<520), Mid Z=-120 (X=520..1080), Lower Basin Z=-240 (X>1080)
        # Smoothly ramped on +Y ore-chute side & terraced on -Y stairs side!
        t_chute = smoothstep(260.0, 380.0, y) * (1.0 - smoothstep(620.0, 740.0, y))
        z_ramp = lerp(0.0, -240.0, smoothstep(420.0, 1280.0, x))
        z_step = -120.0 * smoothstep(480.0, 560.0, x) - 120.0 * smoothstep(1040.0, 1120.0, x)
        z = lerp(z_step, z_ramp, t_chute)
        return z, (0.76, 0.30, 0.24 + 0.25 * smoothstep(1050.0, 1500.0, x), 0.34)

    s5, sb5 = extract_room_vdb_shell("SM_CAV_T_M5_Shell", TR_SRC / "SM_CAV_T_M5_Shell.fbx",
                                     ((-340, 2380), (-1160, 1160), (-540, 1040)), sdf_m5, lambda x, y: fl_m5(x, y)[0],
                                     -25.0, ex5, 0.0, 105)
    t5, tb5 = build_room_terrain("SM_CAV_T_M5_Terrain", TR_SRC / "SM_CAV_T_M5_Terrain.fbx",
                                 -140, 2120, -960, 960, fl_m5, (0, 0), (ex5[0], ex5[1]), ex5[2], 105)
    bm = bmesh.new()
    # Timber-revetted quarry bench retaining walls across the middle section (leaving stairs on -Y & ramp on +Y!)
    for bx, zb_top, zb_bot in [(520.0, 2.0, -125.0), (1080.0, -118.0, -245.0)]:
        K12.add_box_ue(bm, (bx, 0.0, 0.5 * (zb_top + zb_bot)), (36.0, 540.0, zb_top - zb_bot + 16.0), mat_idx=0, bevel_cm=1.5)
        K12.add_box_ue(bm, (bx + 12.0, 0.0, zb_top - 4.0), (24.0, 560.0, 18.0), mat_idx=1, bevel_cm=0.5)
        for py in (-240.0, -80.0, 80.0, 240.0):
            K12.add_beam_ue(bm, (bx + 20.0, py, zb_bot - 25.0), (bx + 20.0, py, zb_top + 12.0), 20.0, 20.0, mat_idx=1)
    # Wide 3.6m Rugged Timber-Edged Quarry Staircases on -Y flank (Y = -490, 16 smooth 15cm steps!)
    for si in range(16):
        sx = lerp(450.0, 1210.0, (si + 0.5) / 16.0)
        sz = -(si + 1) * 15.0
        K12.add_box_ue(bm, (sx, -490.0, sz - 24.0), (54.0, 350.0, 48.0), mat_idx=0, bevel_cm=1.2)
        K12.add_box_ue(bm, (sx + 22.0, -490.0, sz - 2.0), (10.0, 354.0, 9.0), mat_idx=1, bevel_cm=0.3)
    # Wide 3.2m Walkable Sloped Wooden Ore-Chute Ramp on +Y flank (Y = +500, X = 420..1280, Z = 0..-240!)
    n_rp = 24
    for pi in range(n_rp):
        t = (pi + 0.5) / n_rp
        px = lerp(420.0, 1280.0, t)
        pz = lerp(0.0, -240.0, t)
        K12.add_box_ue(bm, (px, 500.0, pz - 4.0), (42.0, 320.0, 12.0), rot_pyr=(-15.6, 0.0, 0.0), mat_idx=2, bevel_cm=0.35)
    for sy in (335.0, 665.0):
        K12.add_beam_ue(bm, (410.0, sy, 14.0), (1290.0, sy, -226.0), 18.0, 28.0, mat_idx=1, bevel_cm=0.5)
    k5, kb5 = add_room_kit(bm, "M5", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], lambda x, y: fl_m5(x, y)[0])
    audits.append(audit_room_bvh("M5", sb5, tb5, kb5, ex5, 0.0, [(280, 0, 0), (800, 0, -120), (820, -490, -120), (1500, 0, -240)]))
    rooms.append({
        "id": "M5_SteppedOreTerrace", "code": "M5", "name": "阶梯矿脉采掘台", "tier": "standard", "area_m2": 205,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex5), "yaw": 0.0},
        "bounds_min": s5["min_cm"], "bounds_max": s5["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s5, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t5, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k5, "solid": True, "cast_shadow": True, "affect_df": True},
        ],
        "lights": [
            {"loc": [360.0,   0.0, 260.0], "intensity": 24.5, "radius": 1720.0, "falloff_exp": 6.0, "rgb": [206, 178, 144]},
            {"loc": [980.0, -320.0, 120.0], "intensity": 26.0, "radius": 1850.0, "falloff_exp": 6.0, "rgb": [162, 184, 212]},
            {"loc": [980.0,  360.0, 130.0], "intensity": 23.0, "radius": 1700.0, "falloff_exp": 6.0, "rgb": [200, 174, 142]},
            {"loc": [1560.0,  0.0,  40.0], "intensity": 25.0, "radius": 1750.0, "falloff_exp": 6.0, "rgb": [146, 178, 212]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1900.0, 0.0, -240.0],
            "E_High": [320.0, 0.0, 0.0], "E_Center": [1460.0, 0.0, -240.0],
            "E_FlankA": [800.0, -490.0, -120.0], "E_FlankB": [820.0, 500.0, -110.0],
            "E_SpawnA": [1480.0, -340.0, -240.0], "E_SpawnB": [1480.0, 340.0, -240.0], "E_SpawnC": [820.0, 0.0, -120.0],
        },
    })

    # -------------------------------------------------------------------------
    # M6: 矮拱密柱支护室 (Timber Grid Vault — 15x13m, 152m2, H=5.4m, +60 deg Turn!)
    # -------------------------------------------------------------------------
    ex6 = (1380.0, 860.0, 0.0)
    eyaw6 = 60.0
    def sdf_m6(x, y, z):
        # Flatter low-slung heavy roof vault (dome_pow=3.2 -> slab-like underground room!)
        d_main = VDB.sdf_chamber_dome(x, y, z, 860.0, 140.0, -10.0, 540.0, 820.0, 840.0, 740.0, 740.0, 3.2)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        er = math.radians(eyaw6)
        d_out  = make_portal_sdf(x, y, z, (ex6[0] - 260.0 * math.cos(er), ex6[1] - 260.0 * math.sin(er)),
                                 (ex6[0] + 180.0 * math.cos(er), ex6[1] + 180.0 * math.sin(er)), 0.0, 0.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 100.0)

    def fl_m6(x, y):
        return 0.0, (0.78, 0.24, 0.28, 0.30)

    s6, sb6 = extract_room_vdb_shell("SM_CAV_T_M6_Shell", TR_SRC / "SM_CAV_T_M6_Shell.fbx",
                                     ((-340, 2120), (-980, 1440), (-300, 820)), sdf_m6, lambda x, y: 0.0,
                                     -25.0, ex6, eyaw6, 106)
    t6, tb6 = build_room_terrain("SM_CAV_T_M6_Terrain", TR_SRC / "SM_CAV_T_M6_Terrain.fbx",
                                 -140, 1840, -780, 1160, fl_m6, (0, 0), (ex6[0], ex6[1]), 0.0, 106)
    bm = bmesh.new()
    # 2x2 Staggered Heavy Stacked Oak Log-Crib Piers (generous 4.4-5.0m combat lanes between piers!)
    crib_pts = [(580.0, -240.0), (1140.0, -220.0), (580.0, 360.0), (1100.0, 340.0)]
    for (cx, cy) in crib_pts:
        hc, _, _, _ = sb6.ray_cast(Vector((cx, cy, 120.0)), Vector((0.0, 0.0, 1.0)), 900.0)
        z_top = (hc.z + 30.0) if hc is not None else 550.0
        # Stone plinth footing
        K12.add_box_ue(bm, (cx, cy, -10.0), (138.0, 138.0, 48.0), mat_idx=0, bevel_cm=1.4)
        # Authentic stacked alternating oak log-crib layers rising cleanly into the low slab ceiling!
        zc = 22.0
        layer = 0
        while zc < z_top:
            if layer % 2 == 0:
                for oy in (-42.0, 42.0):
                    K12.add_box_ue(bm, (cx, cy + oy, zc), (124.0, 26.0, 26.0), mat_idx=1, bevel_cm=0.6)
            else:
                for ox in (-42.0, 42.0):
                    K12.add_box_ue(bm, (cx + ox, cy, zc), (26.0, 124.0, 26.0), mat_idx=1, bevel_cm=0.6)
            zc += 26.0
            layer += 1
        # Iron corner clamping bands
        for hz in (140.0, 320.0):
            K12.add_box_ue(bm, (cx, cy, hz), (130.0, 130.0, 12.0), mat_idx=2, bevel_cm=0.25)
    # Heavy overhead tie-beams linking the 2x2 crib grid across the low slab roof!
    for (p0, p1) in [((580, -240), (1140, -220)), ((580, 360), (1100, 340)), ((580, -240), (580, 360)), ((1140, -220), (1100, 340))]:
        K12.add_beam_ue(bm, (p0[0], p0[1], 445.0), (p1[0], p1[1], 445.0), 30.0, 32.0, mat_idx=1, bevel_cm=0.6)
    k6, kb6 = add_room_kit(bm, "M6", ["MineRock", "DarkWood", "ScaleIron"], lambda x, y: 0.0)
    audits.append(audit_room_bvh("M6", sb6, tb6, kb6, ex6, eyaw6, [(320, 0, 0), (860, 60, 0), (860, -420, 0), (1220, 640, 0)]))
    rooms.append({
        "id": "M6_TimberGridVault", "code": "M6", "name": "矮拱密柱支护室", "tier": "compact", "area_m2": 152,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex6), "yaw": eyaw6},
        "bounds_min": s6["min_cm"], "bounds_max": s6["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s6, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t6, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k6, "solid": True, "cast_shadow": True, "affect_df": True},
        ],
        "lights": [
            {"loc": [860.0,   60.0, 290.0], "intensity": 26.5, "radius": 1680.0, "falloff_exp": 6.0, "rgb": [206, 176, 142]},
            {"loc": [420.0,  -40.0, 265.0], "intensity": 21.0, "radius": 1450.0, "falloff_exp": 6.0, "rgb": [158, 180, 208]},
            {"loc": [1220.0, 520.0, 275.0], "intensity": 22.0, "radius": 1520.0, "falloff_exp": 6.0, "rgb": [174, 190, 212]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1320.0, 760.0, 0.0],
            "E_Center": [860.0, 60.0, 0.0], "E_FlankA": [860.0, -450.0, 0.0], "E_FlankB": [380.0, 440.0, 0.0],
            "E_High": [860.0, 60.0, 60.0], "E_SpawnA": [1320.0, -160.0, 0.0], "E_SpawnB": [860.0, -440.0, 0.0], "E_SpawnC": [860.0, 560.0, 0.0],
        },
    })

    # -------------------------------------------------------------------------
    # M7: 矿渣筛分双翼厅 (Twin-Wing Sluice Chamber — 19x16m, 210m2, H=8.2m, High/Low Wings!)
    # -------------------------------------------------------------------------
    ex7 = (2020.0, 0.0, 0.0)
    def sdf_m7(x, y, z):
        # Cross / twin-wing cavern: broad central haulage spine + deep West & East wing bays!
        d_ctr  = VDB.sdf_chamber_dome(x, y, z, 1010.0, 0.0, -10.0, 820.0, 960.0, 960.0, 520.0, 520.0, 2.2)
        d_wing = VDB.sdf_chamber_dome(x, y, z, 1010.0, 0.0, -10.0, 680.0, 560.0, 560.0, 920.0, 920.0, 2.3)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1760.0, 0.0), (2200.0, 0.0), 0.0, 0.0)
        return VDB.smin_poly(VDB.smin_poly(d_ctr, d_wing, 130.0), np.minimum(d_in, d_out), 110.0)

    def fl_m7(x, y):
        return 0.0, (0.76, 0.34, 0.24, 0.32)

    s7, sb7 = extract_room_vdb_shell("SM_CAV_T_M7_Shell", TR_SRC / "SM_CAV_T_M7_Shell.fbx",
                                     ((-340, 2420), (-1240, 1240), (-300, 1100)), sdf_m7, lambda x, y: 0.0,
                                     -25.0, ex7, 0.0, 107)
    t7, tb7 = build_room_terrain("SM_CAV_T_M7_Terrain", TR_SRC / "SM_CAV_T_M7_Terrain.fbx",
                                 -140, 2160, -1040, 1040, fl_m7, (0, 0), (ex7[0], ex7[1]), 0.0, 107)
    bm = bmesh.new()
    # West (-Y) Recessed Wooden Ore-Sorting Sluices & Bin Hoppers (Y = -580..-840, X = 760..1260)
    for ox in (820.0, 1010.0, 1200.0):
        K12.add_box_ue(bm, (ox, -740.0, 55.0), (145.0, 130.0, 110.0), mat_idx=1, bevel_cm=0.6)
        K12.add_box_ue(bm, (ox, -660.0, 118.0), (110.0, 135.0, 14.0), rot_pyr=(0.0, 0.0, 24.0), mat_idx=2, bevel_cm=0.4)
        K12.add_box_ue(bm, (ox, -740.0, 108.0), (150.0, 138.0, 10.0), mat_idx=3, bevel_cm=0.25)
    # East (+Y) Elevated +90 cm Wooden Combat Platform Deck (Y = +450..+880, X = 700..1320) with DUAL Stairs!
    K12.add_box_ue(bm, (1010.0, 665.0, 82.0), (620.0, 420.0, 18.0), mat_idx=2, bevel_cm=0.5)
    for px in (720.0, 1010.0, 1300.0):
        for py in (470.0, 845.0):
            K12.add_box_ue(bm, (px, py, -10.0), (38.0, 38.0, 48.0), mat_idx=0, bevel_cm=1.0)
            K12.add_beam_ue(bm, (px, py, 10.0), (px, py, 84.0), 22.0, 22.0, mat_idx=1)
    # Dual short 6-step timber staircases (Entry-side X=520..700 & Exit-side X=1320..1500) -> zero dead-end trap!
    for side_s, x_st0, x_st1 in [(-1.0, 520.0, 700.0), (1.0, 1500.0, 1320.0)]:
        for si in range(6):
            t = (si + 0.5) / 6.0
            sx = lerp(x_st0, x_st1, t)
            sz = (si + 1) * 15.0
            K12.add_box_ue(bm, (sx, 580.0, sz - 12.0), (34.0, 220.0, 24.0), mat_idx=2, bevel_cm=0.35)
    # Platform low railing along front lip (leaving stairs clear!)
    K12.add_beam_ue(bm, (710.0, 462.0, 178.0), (1310.0, 462.0, 178.0), 10.0, 12.0, mat_idx=1)
    for px in (720.0, 1010.0, 1300.0):
        K12.add_beam_ue(bm, (px, 462.0, 84.0), (px, 462.0, 188.0), 14.0, 14.0, mat_idx=1)
    k7, kb7 = add_room_kit(bm, "M7", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], lambda x, y: 0.0)
    audits.append(audit_room_bvh("M7", sb7, tb7, kb7, ex7, 0.0, [(400, 0, 0), (1010, 0, 0), (1010, -480, 0), (1010, 660, 92)]))
    rooms.append({
        "id": "M7_TwinAlcoveSluice", "code": "M7", "name": "矿渣筛分双翼厅", "tier": "standard", "area_m2": 210,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex7), "yaw": 0.0},
        "bounds_min": s7["min_cm"], "bounds_max": s7["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s7, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t7, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k7, "solid": True, "cast_shadow": True, "affect_df": True},
        ],
        "lights": [
            {"loc": [1010.0,    0.0, 310.0], "intensity": 26.0, "radius": 1950.0, "falloff_exp": 6.0, "rgb": [172, 190, 214]},
            {"loc": [1010.0,  620.0, 290.0], "intensity": 23.0, "radius": 1620.0, "falloff_exp": 6.0, "rgb": [210, 178, 142]},
            {"loc": [1010.0, -540.0, 250.0], "intensity": 22.0, "radius": 1550.0, "falloff_exp": 6.0, "rgb": [152, 178, 208]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1940.0, 0.0, 0.0],
            "E_Center": [1010.0, 0.0, 0.0], "E_FlankA": [1010.0, -480.0, 0.0], "E_High": [1010.0, 665.0, 92.0],
            "E_FlankB": [1520.0, -240.0, 0.0], "E_SpawnA": [1010.0, 665.0, 92.0], "E_SpawnB": [1010.0, -460.0, 0.0], "E_SpawnC": [1560.0, 0.0, 0.0],
        },
    })

    # -------------------------------------------------------------------------
    # M8: 螺旋下沉岩龛洞 (Helical Karst Descent — 19x17m, 230m2, H=11.5m, ΔZ=-220cm +90° Turn!)
    # -------------------------------------------------------------------------
    ex8 = (1020.0, 1080.0, -220.0)
    eyaw8 = 90.0
    def sdf_m8(x, y, z):
        # Sweeping concave dome centered at (920, 160) enclosing Entry (0,0,0) -> +90° curved ramp -> Exit (1020,1080,-220)!
        d_main = VDB.sdf_chamber_dome(x, y, z, 940.0, 120.0, -240.0, 960.0, 960.0, 960.0, 900.0, 960.0, 2.1)
        d_in   = make_portal_sdf(x, y, z, (-180.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1020.0, 820.0), (1020.0, 1260.0), -220.0, -220.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m8(x, y):
        # Outer sweeping 5.2m curved ramp around center (940, 120) descending smoothly from Entry angle (-173 deg)
        # counter-clockwise through South (-90 deg) and East (0 deg) to Exit (+85 deg)!
        cx, cy = 940.0, 120.0
        r = math.hypot(x - cx, y - cy)
        ang = math.degrees(math.atan2(y - cy, x - cx))  # -180..+180
        # Map angle monotonically along the 260-deg sweeping outer arc from -172 deg -> -90 -> 0 -> +85 deg!
        t_arc = clamp((ang + 172.0) / 256.0, 0.0, 1.0)
        z_ramp = lerp(0.0, -220.0, t_arc)
        # Central sunken pit (r < 420 cm) sits cleanly at Z = -220 cm!
        m_ramp = smoothstep(380.0, 490.0, r)
        z = lerp(-220.0, z_ramp, m_ramp)
        return z, (0.72, 0.28, 0.30 + 0.35 * (1.0 - m_ramp), 0.35 + 0.30 * (1.0 - m_ramp))

    s8, sb8 = extract_room_vdb_shell("SM_CAV_T_M8_Shell", TR_SRC / "SM_CAV_T_M8_Shell.fbx",
                                     ((-340, 2220), (-1160, 1520), (-520, 1240)), sdf_m8, lambda x, y: fl_m8(x, y)[0],
                                     -25.0, ex8, eyaw8, 108)
    t8, tb8 = build_room_terrain("SM_CAV_T_M8_Terrain", TR_SRC / "SM_CAV_T_M8_Terrain.fbx",
                                 -140, 2020, -960, 1220, fl_m8, (0, 0), (ex8[0], ex8[1]), ex8[2], 108)
    bm = bmesh.new()
    # Curved Cut-Stone & Timber-Retained Perimeter Ramp Curb wrapping the sunken central pit (r=445 cm)!
    cx, cy = 940.0, 120.0
    n_arc = 26
    for k in range(n_arc):
        a0 = math.radians(lerp(-165.0, 75.0, k / n_arc))
        a1 = math.radians(lerp(-165.0, 75.0, (k + 1) / n_arc))
        am = 0.5 * (a0 + a1)
        t0, t1 = k / n_arc, (k + 1) / n_arc
        z0, z1 = lerp(0.0, -220.0, t0), lerp(0.0, -220.0, t1)
        # Leave 2 clean walkable shortcut openings into central sunken pit (near South & near Exit!)
        if k in (10, 11, 22, 23):
            continue
        p0 = (cx + 445.0 * math.cos(a0), cy + 445.0 * math.sin(a0), 0.5 * (z0 - 230.0))
        p1 = (cx + 445.0 * math.cos(a1), cy + 445.0 * math.sin(a1), 0.5 * (z1 - 230.0))
        h_wall = max(35.0, 0.5 * (z0 + z1) - (-245.0))
        K12.add_beam_ue(bm, (p0[0], p0[1], -245.0 + h_wall * 0.5), (p1[0], p1[1], -245.0 + h_wall * 0.5),
                        42.0, h_wall, mat_idx=0, bevel_cm=1.4)
        # Top timber handrail/curb capping the retaining ring
        K12.add_beam_ue(bm, (p0[0], p0[1], z0 + 6.0), (p1[0], p1[1], z1 + 6.0), 26.0, 14.0, mat_idx=1, bevel_cm=0.5)
    # Shortcut stone steps descending straight from South ramp (-75 deg, Z=-95) into sunken pit (Z=-220)!
    for si in range(8):
        r_st = lerp(455.0, 265.0, (si + 0.5) / 8.0)
        sz = lerp(-95.0, -220.0, (si + 1) / 8.0)
        ang_s = math.radians(-68.0)
        K12.add_box_ue(bm, (cx + r_st * math.cos(ang_s), cy + r_st * math.sin(ang_s), sz - 16.0),
                       (34.0, 210.0, 32.0), rot_pyr=(0.0, -68.0, 0.0), mat_idx=0, bevel_cm=1.0)
    # Subtle cold sapphire mineral druzy clusters glinting from rock wall crevices around the sunken pit!
    for ang_d, rad_c, zc in [(-120, 860, -40), (-30, 870, -110), (35, 860, -170), (140, 420, -225)]:
        ar = math.radians(ang_d)
        bx, by = cx + rad_c * math.cos(ar), cy + rad_c * math.sin(ar)
        K12.add_crystal_prism_ue(bm, (bx, by, zc - 20.0),
                                 (bx - math.cos(ar) * 45.0, by - math.sin(ar) * 45.0, zc + 125.0), 17.0, sides=6, mat_idx=3)
    k8, kb8 = add_room_kit(bm, "M8", ["MineRock", "DarkWood", "ScaleIron", "SapphireVein"], lambda x, y: fl_m8(x, y)[0])
    audits.append(audit_room_bvh("M8", sb8, tb8, kb8, ex8, eyaw8, [(300, 0, 0), (940, -560, -85), (1560, 120, -155), (940, 120, -220), (1020, 760, -220)]))
    rooms.append({
        "id": "M8_HelicalKarstDescent", "code": "M8", "name": "螺旋下沉岩龛洞", "tier": "vertical", "area_m2": 230,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
        "exit_socket": {"pos": list(ex8), "yaw": eyaw8},
        "bounds_min": s8["min_cm"], "bounds_max": s8["max_cm"],
        "meshes": [
            {"key": "shell", "meta": s8, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "terrain", "meta": t8, "solid": True, "cast_shadow": True, "affect_df": True},
            {"key": "kit", "meta": k8, "solid": True, "cast_shadow": True, "affect_df": True},
        ],
        "lights": [
            {"loc": [940.0,  120.0, 180.0], "intensity": 19.0, "radius": 1820.0, "falloff_exp": 6.1, "rgb": [126, 168, 214]},
            {"loc": [720.0, -560.0, 210.0], "intensity": 15.0, "radius": 1360.0, "falloff_exp": 6.4, "rgb": [196, 174, 146]},
            {"loc": [1520.0, 180.0, 110.0], "intensity": 15.0, "radius": 1380.0, "falloff_exp": 6.4, "rgb": [150, 178, 212]},
            {"loc": [940.0,  120.0, 680.0], "intensity": 15.0, "radius": 1750.0, "falloff_exp": 6.0, "rgb": [116, 154, 206]},
        ],
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1020.0, 980.0, -220.0],
            "E_Center": [940.0, 120.0, -220.0], "E_FlankA": [940.0, -560.0, -85.0], "E_FlankB": [1560.0, 120.0, -155.0],
            "E_High": [360.0, -260.0, -18.0], "E_SpawnA": [940.0, 120.0, -220.0], "E_SpawnB": [1520.0, 220.0, -165.0], "E_SpawnC": [1020.0, 680.0, -220.0],
        },
    })

    return rooms, audits


def main():
    t0 = time.time()
    tunnel_seg = sculpt_curved_tunnel_segment(TR_SRC / "SM_CAV_M_CurvedTunnelSeg.fbx")
    portal_col = sculpt_portal_socket_collar(TR_SRC / "SM_CAV_M_PortalSocketCollar.fbx")
    rooms, audits = build_all_8_rooms()

    failed = [a for a in audits if not a["pass"]]
    audit_rep = {"elapsed_sec": round(time.time() - t0, 1), "total_rooms": len(audits), "failed_count": len(failed), "audits": audits}
    (PROD_OUT / "transition_rooms_bvh_audit.json").write_text(json.dumps(audit_rep, indent=2, ensure_ascii=False), encoding="utf-8")

    plan = {
        "batch": "QuarryCavern-TransitionRooms-M1-M8",
        "tunnel_segment": tunnel_seg,
        "portal_collar": portal_col,
        "rooms": rooms,
    }
    plan_path = TR_SRC / "transition-rooms-plan.json"
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"TRANSITION_ROOMS_BLENDER_OK | rooms={len(rooms)} | bvh_failed={len(failed)} | sec={audit_rep['elapsed_sec']}")
    for a in audits:
        print(f"  {a['room']} | leaks={a['open_leaks']} | min_hr={a['min_headroom_cm']}cm | in_err={a['entry_z_err_cm']}cm | out_err={a['exit_z_err_cm']}cm | {'PASS' if a['pass'] else 'FAIL'}")
    if failed:
        raise RuntimeError(f"BVH audit failed on {len(failed)} rooms: {failed}")


if __name__ == "__main__":
    main()
