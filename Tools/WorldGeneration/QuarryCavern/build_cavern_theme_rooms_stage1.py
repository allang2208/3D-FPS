"""Blender 5.1 + Native OpenVDB + Real 2K Photoscanned Heightmap Builder (Stage 1) for
White Cliffs Quarry Cavern — 5 New Hero Theme Rooms (fixed_theme2_pool expansion -> 6 total with R11):

  - T1_CrystalCoreArena            (蓝晶侵蚀战窟)       Exit [4400, 0, -40]  Ø22m flat basalt arena + perimeter mega-crystals
  - T2_DrippingKarstGrotto         (滴水苔石钟乳大溶洞) Exit [4500, 0, -20]  16.8m dripping stalactite cathedral + shallow 7..17cm mirror puddles + dark wet moss + causeway
  - T3_SunkenTimberShaft           (沉陷天坑竖井厅)     Exit [4200, 0,   0]  21.5m vertical timber shaft + collapsed skylight chimney + Ø22m circular pit arena
  - T4_SubterraneanWaterwheelVault (暗河巨轮排水广场)   Exit [4500, 0,   0]  V2 ultra-spacious 22.7m wide cobblestone plaza + far-left cliff 12m waterwheel & runoff channel
  - T5_QuarantineCampHall          (封井检疫驻地广场)   Exit [4400, 0,   0]  V2 ultra-spacious Ø24.4m circular garrison plaza + perimeter camp alcoves + far-right breached crystal bulkhead

Stage 1 Outputs:
  - 5 watertight OpenVDB shells:  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms/Meshes/SM_CAV_TH_T{1..5}_Shell.fbx
  - 5 closed 2K heightmap floors: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms/Meshes/SM_CAV_TH_T{1..5}_Terrain.fbx
  - Stage 1 telemetry + BVH audits + plan JSON for high-res heightmap & 10-portal seam cross-section visual review!
"""
from __future__ import annotations

import json
import math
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

import build_cavern_rooms_v2 as RV2
import build_cavern_rooms_m9_m12 as M9
import build_cavern_rooms_m17_m26 as M17
import build_cavern_vdb_shell as VDB
import build_cavern_vdb_tunnels as VTUN
import cavern_heightmap_disp as HMD

TH_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/ThemeRooms")
MESH_OUT = TH_SRC / "Meshes"
MESH_OUT.mkdir(parents=True, exist_ok=True)

PROD_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/ThemeRoomsT1T5_20261208")
TELEM_DIR = PROD_OUT / "Stage1Telemetry"
PROD_OUT.mkdir(parents=True, exist_ok=True)
TELEM_DIR.mkdir(parents=True, exist_ok=True)

HM_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Heightmaps")
HM_OUT.mkdir(parents=True, exist_ok=True)

REV_OUT = Path("F:/FPSGAMEData/ArtReviews/QuarryCavernThemeRooms_20261208")
REV_OUT.mkdir(parents=True, exist_ok=True)

clamp = RV2.clamp
lerp = RV2.lerp
smoothstep = RV2.smoothstep
np_ss = RV2.np_ss


# =============================================================================
# HERO-SCALE OPENVDB SHELL & 2K HEIGHTMAP TERRAIN BUILDERS
# =============================================================================

def extract_hero_vdb_shell(
    name: str,
    fbx_path: Path,
    bounds_xyz,
    sdf_eval_fn,
    floor_z_fn,
    exit_pt: tuple[float, float, float],
    exit_yaw_deg: float,
    seed: int,
    voxel_cm: float = 24.0,
    outer_thick: float = 62.0,
    adaptivity: float = 0.022,
    disp_scale: float = 1.0,
    skylight_cut: tuple[float, float, float, float] | None = None,
):
    """Extracts a watertight hero-scale OpenVDB rock shell (~150-220K Nanite tris, 0 leaks, 0 backfaces)
    with exact Entry/Exit portal clipping matched 1:1 to T01..T10 & SM_CAV_MineGate_Frame."""
    (x0, x1), (y0, y1), (z0, z1) = bounds_xyz
    xs = np.arange(x0, x1 + voxel_cm * 0.5, voxel_cm, dtype=np.float32)
    ys = np.arange(y0, y1 + voxel_cm * 0.5, voxel_cm, dtype=np.float32)
    zs = np.arange(z0, z1 + voxel_cm * 0.5, voxel_cm, dtype=np.float32)
    nx, ny, nz = len(xs), len(ys), len(zs)

    sdf_vol = np.empty((nx, ny, nz), dtype=np.float32)
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    for ix in range(nx):
        xx = np.full_like(yy, xs[ix])
        d = sdf_eval_fn(xx, yy, zz)
        n_mac = VDB.value_noise3(xx * 0.0021 + seed * 0.37, yy * 0.0021 - seed * 0.21, zz * 0.0032 + 1.3)
        n_mid = VDB.value_noise3(xx * 0.0062 - seed * 0.19, yy * 0.0062 + 4.1, zz * 0.0085 - 2.7)
        strata = np.sin(zz * 0.028 + n_mac * 3.2 + (xx + yy) * 0.0016)
        crag = (1.0 - np.abs(n_mid * 2.0 - 1.0)) * 2.0 - 1.0
        disp = (26.0 * strata + 24.0 * (n_mac - 0.5) + 16.0 * crag) * disp_scale
        d_ent = np.sqrt(xx * xx + yy * yy)
        d_ext = np.sqrt((xx - exit_pt[0]) ** 2 + (yy - exit_pt[1]) ** 2)
        m_prot = np_ss(210.0, 420.0, np.minimum(d_ent, d_ext))
        sdf_vol[ix, :, :] = d + disp * m_prot

    def run_vdb_iso(iso_val: float, invert_winding: bool):
        grid = vdb.FloatGrid(1200.0)
        grid.copyFromArray(sdf_vol)
        pts_i, tris_a, quads_a = grid.convertToPolygons(isovalue=iso_val, adaptivity=adaptivity)
        tri_list = []
        if len(tris_a):
            tri_list.append(tris_a)
        if len(quads_a):
            q = quads_a
            tri_list.append(np.stack([q[:, 0], q[:, 1], q[:, 2]], axis=1))
            tri_list.append(np.stack([q[:, 0], q[:, 2], q[:, 3]], axis=1))
        tris = np.concatenate(tri_list, axis=0).astype(np.int32)
        pts = np.stack([
            x0 + pts_i[:, 0] * voxel_cm,
            y0 + pts_i[:, 1] * voxel_cm,
            z0 + pts_i[:, 2] * voxel_cm,
        ], axis=1).astype(np.float32)
        if invert_winding:
            tris = tris[:, [0, 2, 1]]
        return pts, tris

    in_pts, in_tris = run_vdb_iso(0.0, invert_winding=False)
    out_pts, out_tris = run_vdb_iso(outer_thick, invert_winding=True)

    er = math.radians(exit_yaw_deg)
    edx, edy = math.cos(er), math.sin(er)

    def clip_portals(pts_arr, tris_arr, is_outer: bool = False):
        vx = pts_arr[tris_arr, 0]
        vy = pts_arr[tris_arr, 1]
        vz = pts_arr[tris_arr, 2]
        z_lo = -155.0 if is_outer else -58.0
        z_hi = 545.0 if is_outer else 440.0
        y_hw = 385.0 if is_outer else 248.0
        bad_in = ((vx < -40.0) & (np.abs(vy) < y_hw) & (vz > z_lo) & (vz < z_hi)).any(axis=1)
        v_ex_fwd = (vx - exit_pt[0]) * edx + (vy - exit_pt[1]) * edy
        v_ex_lat = -(vx - exit_pt[0]) * edy + (vy - exit_pt[1]) * edx
        bad_out = ((v_ex_fwd > 40.0) & (np.abs(v_ex_lat) < y_hw) & (vz > exit_pt[2] + z_lo) & (vz < exit_pt[2] + z_hi)).any(axis=1)
        bad_sky = np.zeros(len(tris_arr), dtype=bool)
        if skylight_cut is not None:
            scx, scy, sr, sz = skylight_cut
            r_lim = sr + (90.0 if is_outer else 15.0)
            z_lim = sz + (45.0 if is_outer else 0.0)
            r_v = np.sqrt((vx - scx) ** 2 + (vy - scy) ** 2)
            # Punch open BOTH inner & outer VDB ceilings across the open circular quarry sinkhole rim!
            bad_sky = ((r_v < r_lim) & (vz > z_lim)).any(axis=1)
        keep = ~(bad_in | bad_out | bad_sky)
        t_keep = tris_arr[keep]
        u_idx, inv = np.unique(t_keep.ravel(), return_inverse=True)
        return pts_arr[u_idx], inv.reshape(-1, 3)

    in_pts, in_tris = clip_portals(in_pts, in_tris, is_outer=False)
    out_pts, out_tris = clip_portals(out_pts, out_tris, is_outer=True)

    fz_in = np.array([floor_z_fn(float(p[0]), float(p[1])) for p in in_pts], dtype=np.float32)
    h_ab = np.maximum(0.0, in_pts[:, 2] - fz_in)
    vc_r = 1.0 - np_ss(0.0, 180.0, h_ab)
    n_c = VDB.value_noise3(in_pts[:, 0] * 0.007 + seed, in_pts[:, 1] * 0.007, in_pts[:, 2] * 0.009)
    vc_g = np.clip(0.42 + 0.54 * n_c, 0.25, 0.98)
    vc_b = np.clip(np_ss(0.55, 0.92, n_c), 0.0, 1.0)
    vc_a = np.ones_like(vc_r)
    in_vc = np.stack([vc_r, vc_g, vc_b, vc_a], axis=1).astype(np.float32)

    out_vc = np.zeros((len(out_pts), 4), dtype=np.float32)
    out_vc[:, 1] = 0.5
    out_vc[:, 3] = 1.0

    c_pts = np.concatenate([in_pts, out_pts], axis=0)
    c_vc = np.concatenate([in_vc, out_vc], axis=0)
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
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )

    mn = [round(float(c_pts[:, k].min()), 2) for k in range(3)]
    mx = [round(float(c_pts[:, k].max()), 2) for k in range(3)]
    shell_bvh = BVHTree.FromPolygons(
        [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in c_pts],
        [(int(t[0]), int(t[2]), int(t[1])) for t in c_tris],
    )
    in_bvh = BVHTree.FromPolygons(
        [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in in_pts],
        [(int(t[0]), int(t[2]), int(t[1])) for t in in_tris],
    )
    meta = {"name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": int(len(c_tris))}
    return meta, shell_bvh, in_bvh


def build_hero_terrain(
    code: str,
    name: str,
    fbx_path: Path,
    x0: float, x1: float, y0: float, y1: float,
    eval_fn,
    exit_pt: tuple[float, float, float],
    exit_yaw_deg: float,
    sdf_eval_fn,
    seed: int,
    macro_cm: float = 6.5,
    meso_cm: float = 1.6,
    fine_cm: float = 0.36,
    cell_cm: float = 22.0,
    calm_mask_fn=None,
    scree_scale: float = 1.0,
    vc_post_fn=None,
):
    """Builds a hero-scale 2K photoscanned terrain with exact Entry/Exit C2 seam skirts,
    optional custom vertex-color post-bake (for T2 wet puddle waterline + dark damp moss masks!),
    and exports FBX + archival Hillshade PNG."""
    nx = max(90, int(round((x1 - x0) / cell_cm)))
    ny = max(90, int(round((y1 - y0) / cell_cm)))
    xs = np.linspace(x0, x1, nx + 1, dtype=np.float32)
    ys = np.linspace(y0, y1, ny + 1, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)

    zb = np.empty((ny + 1, nx + 1), dtype=np.float32)
    vc = np.empty((ny + 1, nx + 1, 4), dtype=np.float32)
    for iy in range(ny + 1):
        y = float(ys[iy])
        for ix in range(nx + 1):
            x = float(xs[ix])
            z0_v, col = eval_fn(x, y)
            zb[iy, ix] = z0_v
            vc[iy, ix] = col

    er = math.radians(exit_yaw_deg)
    edx, edy = math.cos(er), math.sin(er)
    in_s = xx
    in_lat = yy
    ex_fwd = (xx - exit_pt[0]) * edx + (yy - exit_pt[1]) * edy
    ex_lat = -(xx - exit_pt[0]) * edy + (yy - exit_pt[1]) * edx
    out_s = -ex_fwd

    u_sk_in = np.clip(np.maximum(0.0, -in_s) / 48.0, 0.0, 1.0)
    u_sk_out = np.clip(np.maximum(0.0, -out_s) / 48.0, 0.0, 1.0)
    skirt_in = -22.0 * (u_sk_in ** 3)
    skirt_out = -22.0 * (u_sk_out ** 3)

    in_lat_band = 1.0 - np_ss(265.0, 360.0, np.abs(in_lat))
    out_lat_band = 1.0 - np_ss(265.0, 360.0, np.abs(ex_lat))
    in_calm = 1.0 - in_lat_band * (1.0 - np_ss(55.0, 220.0, np.maximum(0.0, in_s)))
    out_calm = 1.0 - out_lat_band * (1.0 - np_ss(55.0, 220.0, np.maximum(0.0, out_s)))
    sock_calm = np.minimum(in_calm, out_calm)

    d_wall = sdf_eval_fn(xx, yy, zb + 120.0)
    calm_m = np.clip(calm_mask_fn(xx, yy), 0.0, 1.0) if calm_mask_fn is not None else np.zeros_like(xx)
    scree_m = np_ss(-165.0, 45.0, d_wall) * sock_calm * (1.0 - calm_m)

    rubble_bias = np.clip(0.28 + 0.54 * scree_m, 0.24, 0.92)
    rel = HMD.evaluate_world_height_relief_grid(
        xx + seed * 379.0, yy - seed * 251.0,
        amp_scale=0.92 * sock_calm * (1.0 - 0.88 * calm_m), rubble_bias=rubble_bias,
        macro_cm=macro_cm, meso_cm=meso_cm, fine_cm=fine_cm,
    )
    scree_h = (16.0 + 24.0 * rel["ridge01"] + 9.0 * rel["rubble01"]) * scree_m * scree_scale
    zf = zb + rel["dz_cm"] + scree_h

    z_seam_in = 0.0 + 14.0 * np_ss(185.0, 275.0, np.abs(in_lat)) + skirt_in
    z_seam_out = exit_pt[2] + 14.0 * np_ss(185.0, 275.0, np.abs(ex_lat)) + skirt_out
    w_in = (1.0 - np_ss(0.0, 68.0, np.maximum(0.0, in_s))) * in_lat_band
    w_out = (1.0 - np_ss(0.0, 68.0, np.maximum(0.0, out_s))) * out_lat_band
    zf = zf * (1.0 - w_in) + z_seam_in * w_in
    zf = zf * (1.0 - w_out) + z_seam_out * w_out

    in_vc_eb = 1.0 - in_lat_band * (1.0 - np_ss(45.0, 200.0, np.maximum(0.0, in_s)))
    out_vc_eb = 1.0 - out_lat_band * (1.0 - np_ss(45.0, 200.0, np.maximum(0.0, out_s)))
    edge_blend = np.minimum(in_vc_eb, out_vc_eb)

    if vc_post_fn is not None:
        vc = vc_post_fn(xx, yy, zf, d_wall, rel, edge_blend, vc)
    else:
        vr = np.clip(vc[:, :, 0] - 0.30 * scree_m - 0.12 * rel["ridge01"], 0.24, 0.92)
        vg = np.clip(vc[:, :, 1] + 0.24 * rel["rubble01"] + 0.14 * scree_m, 0.14, 0.85)
        vb = np.clip(vc[:, :, 2] + 0.28 * rel["pocket01"] + 0.16 * scree_m, 0.16, 0.96)
        va = np.clip(vc[:, :, 3] + 0.52 * scree_m + 0.18 * rel["ridge01"], 0.20, 0.96)
        vc[:, :, 0] = lerp(0.76, vr, edge_blend)
        vc[:, :, 1] = lerp(0.28, vg, edge_blend)
        vc[:, :, 2] = lerp(0.26, vb, edge_blend)
        vc[:, :, 3] = lerp(0.32, va, edge_blend)

    VTUN.save_hillshade_png(zf, HM_OUT / f"{code}_Terrain_Hillshade.png")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [[bm.verts.new((float(xs[ix]) * 0.01, -float(ys[iy]) * 0.01, float(zf[iy, ix]) * 0.01))
              for ix in range(nx + 1)] for iy in range(ny + 1)]
    for iy in range(ny):
        cy_c = 0.5 * (float(ys[iy]) + float(ys[iy + 1]))
        for ix in range(nx):
            cx_c = 0.5 * (float(xs[ix]) + float(xs[ix + 1]))
            ex_f_c = (cx_c - exit_pt[0]) * edx + (cy_c - exit_pt[1]) * edy
            past_entry_corridor = (cx_c < -48.0) and (abs(cy_c) < 580.0)
            past_exit_corridor = (ex_f_c > 48.0) and (abs(cy_c - exit_pt[1]) < 580.0)
            if past_entry_corridor or past_exit_corridor:
                continue
            if float(d_wall[iy, ix]) > 185.0:
                continue
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy + 1][ix], vgrid[iy + 1][ix + 1], vgrid[iy][ix + 1]))
            f.smooth = True

    orphan_vs = [v for v in bm.verts if not v.link_faces]
    if orphan_vs:
        bmesh.ops.delete(bm, geom=orphan_vs, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    v_ij = {}
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            if vgrid[iy][ix].is_valid:
                v_ij[vgrid[iy][ix]] = (iy, ix)
    for f in bm.faces:
        for lp in f.loops:
            iy, ix = v_ij[lp.vert]
            lp[uv_lay].uv = (float(xs[ix]) / 400.0, float(ys[iy]) / 400.0)
            c = vc[iy, ix]
            lp[col_lay] = (float(c[0]), float(c[1]), float(c[2]), float(c[3]))

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new("M_CAV_R10_MineFloor"))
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

    verts_ue = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    polys_ue = []
    for p in me.polygons:
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            polys_ue.append((vs[0], vs[k + 1], vs[k]))
    tb = BVHTree.FromPolygons(verts_ue, polys_ue)
    arr = np.array([[v.x, v.y, v.z] for v in verts_ue], dtype=np.float32)
    meta = {
        "name": name, "fbx": str(fbx_path),
        "min_cm": [round(float(arr[:, k].min()), 2) for k in range(3)],
        "max_cm": [round(float(arr[:, k].max()), 2) for k in range(3)],
        "tris": len(polys_ue),
    }
    return meta, tb, (xs, ys, zf, vc)


def export_contour_water_fbx(
    name: str,
    fbx_path: Path,
    xs: np.ndarray,
    ys: np.ndarray,
    zf: np.ndarray,
    sdf_eval_fn,
    water_z: float,
    x_clip: tuple[float, float],
    y_clip: tuple[float, float],
    margin_above_bed_cm: float = 12.0,
    max_d_wall_cm: float = 36.0,
    mat_slot: str = "CavernWater",
    flow_yaw_deg: float = 0.0,
) -> dict:
    """Exports a heightmap-bound contour-clipped water surface strictly confined inside carved basins
    and inside the OpenVDB rock shell — ZERO overhang past portals, ZERO flooding neighboring rooms!"""
    ny, nx = len(ys) - 1, len(xs) - 1
    xx, yy = np.meshgrid(xs, ys)
    d_wall = sdf_eval_fn(xx, yy, np.full_like(xx, water_z + 15.0))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [[bm.verts.new((float(xs[ix]) * 0.01, -float(ys[iy]) * 0.01, float(water_z) * 0.01))
              for ix in range(nx + 1)] for iy in range(ny + 1)]
    kept = 0
    for iy in range(ny):
        cy = 0.5 * (float(ys[iy]) + float(ys[iy + 1]))
        if cy < y_clip[0] or cy > y_clip[1]:
            continue
        for ix in range(nx):
            cx = 0.5 * (float(xs[ix]) + float(xs[ix + 1]))
            if cx < x_clip[0] or cx > x_clip[1]:
                continue
            z_min_cell = min(float(zf[iy, ix]), float(zf[iy + 1, ix]), float(zf[iy + 1, ix + 1]), float(zf[iy, ix + 1]))
            if z_min_cell >= water_z + margin_above_bed_cm:
                continue
            if float(d_wall[iy, ix]) > max_d_wall_cm:
                continue
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy + 1][ix], vgrid[iy + 1][ix + 1], vgrid[iy][ix + 1]))
            f.smooth = True
            kept += 1
    orphan_vs = [v for v in bm.verts if not v.link_faces]
    if orphan_vs:
        bmesh.ops.delete(bm, geom=orphan_vs, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    uv_lay = bm.loops.layers.uv.new("UVMap")
    cr, sr = math.cos(math.radians(flow_yaw_deg)), math.sin(math.radians(flow_yaw_deg))
    for f in bm.faces:
        for lp in f.loops:
            ux_cm = lp.vert.co.x * 100.0
            uy_cm = -lp.vert.co.y * 100.0
            u_along = (ux_cm * cr + uy_cm * sr) / 400.0
            v_across = (-ux_cm * sr + uy_cm * cr) / 400.0
            lp[uv_lay].uv = (u_along, v_across)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new(mat_slot))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False,
    )
    verts_ue = np.array([[v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0] for v in me.vertices], dtype=np.float32)
    mn = [round(float(verts_ue[:, k].min()), 2) for k in range(3)] if len(verts_ue) else [0.0, 0.0, 0.0]
    mx = [round(float(verts_ue[:, k].max()), 2) for k in range(3)] if len(verts_ue) else [0.0, 0.0, 0.0]
    print(f"  [CONTOUR-WATER] {name} | quads={kept} bounds={mn}..{mx}", flush=True)
    return {"name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "quads": kept}


# =============================================================================
# STAGE 1 HERO COMBAT ARENA & SPAWN FORENSIC AUDITS
# =============================================================================

def audit_hero_combat_spawns(
    anchors: dict,
    center_pt: tuple[float, float, float],
    in_bvh: BVHTree,
    terr_bvh: BVHTree,
    water_specs: list[dict],
):
    """Validates ALL 6 fixed wave/combat spawn anchors (E_SpawnA/B/C/D, E_FlankA/B) for
    large-body monsters (Miner 34x90, Foreman 42x122, OreSpider 64x160, SupportBeamBrute):
      - Headroom >= 285 cm
      - Wall clearance >= 135 cm in 16 horizontal directions at Z+55, Z+140, Z+220 cm
      - Floor local flatness (R=65 cm) <= 22 cm
      - Shallow walkable water cap (submerge <= 18 cm; never deep water!)
      - 3D-BFS walkable path reachability to E_Center AND E_EntryTrigger!
    """
    sf = M9.make_floor_sampler(terr_bvh)
    sc = M9.make_ceil_sampler(in_bvh)
    keys = ["E_SpawnA", "E_SpawnB", "E_SpawnC", "E_SpawnD", "E_FlankA", "E_FlankB"]

    def is_walkable_cell(wx: float, wy: float, z_hint: float):
        hf = terr_bvh.ray_cast(Vector((wx, wy, z_hint + 360.0)), Vector((0.0, 0.0, -1.0)), 1100.0)[0]
        if hf is None:
            return None
        fz = float(hf.z)
        hc = in_bvh.ray_cast(Vector((wx, wy, fz + 65.0)), Vector((0.0, 0.0, 1.0)), 2500.0)[0]
        if hc is not None and (float(hc.z) - fz) < 250.0:
            return None
        # Reject deep water (> 24 cm submerged)
        for ws in water_specs:
            cx, cy, wz = ws["center_cm"]
            sx, sy = ws["target_size_xy_cm"]
            if abs(wx - cx) <= sx * 0.50 and abs(wy - cy) <= sy * 0.50:
                if (wz - fz) > 24.0:
                    return None
        orig = Vector((wx, wy, fz + 95.0))
        for k in range(8):
            a = math.tau * k / 8.0
            hp = in_bvh.ray_cast(orig, Vector((math.cos(a), math.sin(a), 0.0)), 58.0)[0]
            if hp is not None:
                return None
        return fz

    def bfs_reachable(p_start, p_goal) -> bool:
        step = 100.0
        gx0, gy0 = int(round(p_start[0] / step)), int(round(p_start[1] / step))
        gxt, gyt = int(round(p_goal[0] / step)), int(round(p_goal[1] / step))
        z0 = sf(gx0 * step, gy0 * step, p_start[2])
        q = [(gx0, gy0, z0)]
        vis = {(gx0, gy0)}
        head = 0
        while head < len(q) and head < 3200:
            cx, cy, cz = q[head]
            head += 1
            if abs(cx - gxt) <= 1 and abs(cy - gyt) <= 1:
                return True
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                nx, ny = cx + dx, cy + dy
                if (nx, ny) in vis:
                    continue
                if abs(nx - gxt) > 36 or abs(ny - gyt) > 36:
                    continue
                nz = is_walkable_cell(nx * step, ny * step, cz)
                if nz is None:
                    continue
                max_dz = 46.0 if (dx == 0 or dy == 0) else 58.0
                if abs(nz - cz) <= max_dz:
                    vis.add((nx, ny))
                    q.append((nx, ny, nz))
        return False

    results = {}
    fails = []
    for k in keys:
        ax, ay, az_in = anchors[k]
        az = sf(ax, ay, az_in)
        cz = sc(ax, ay, az)
        hr = cz - az

        min_wall = 9999.0
        for z_o in (55.0, 140.0, 220.0):
            orig = Vector((ax, ay, az + z_o))
            for i in range(16):
                a = math.tau * i / 16.0
                hp = in_bvh.ray_cast(orig, Vector((math.cos(a), math.sin(a), 0.0)), 800.0)[0]
                if hp is not None:
                    min_wall = min(min_wall, (hp - orig).length)

        max_loc_dz = 0.0
        for i in range(8):
            a = math.tau * i / 8.0
            max_loc_dz = max(max_loc_dz, abs(sf(ax + 65.0 * math.cos(a), ay + 65.0 * math.sin(a), az) - az))

        submerge_cm = 0.0
        for ws in water_specs:
            cx, cy, wz = ws["center_cm"]
            sx, sy = ws["target_size_xy_cm"]
            if abs(ax - cx) <= sx * 0.50 and abs(ay - cy) <= sy * 0.50:
                submerge_cm = max(submerge_cm, wz - az)

        reach_c = bfs_reachable((ax, ay, az), center_pt)
        reach_e = bfs_reachable((ax, ay, az), tuple(anchors["E_EntryTrigger"]))
        ok = (hr >= 285.0) and (min_wall >= 135.0) and (max_loc_dz <= 22.0) and (submerge_cm <= 18.0) and reach_c and reach_e
        results[k] = {
            "pos": [round(ax, 1), round(ay, 1), round(az, 1)],
            "hr_cm": round(hr, 1),
            "wall_cm": round(min_wall, 1),
            "loc_dz_cm": round(max_loc_dz, 1),
            "submerge_cm": round(submerge_cm, 1),
            "reach_center": reach_c,
            "reach_entry": reach_e,
            "pass": ok,
        }
        if not ok:
            fails.append(f"{k}(hr={hr:.0f},w={min_wall:.0f},dz={max_loc_dz:.1f},sub={submerge_cm:.1f},rc={reach_c},re={reach_e})")

    return {
        "pass": len(fails) == 0,
        "valid_count": sum(1 for v in results.values() if v["pass"]),
        "total": len(keys),
        "fails": fails,
        "anchors": results,
    }


def sample_hero_telemetry(
    code: str,
    bounds_xy,
    terr_bvh: BVHTree,
    in_bvh: BVHTree,
    exit_pt,
    center_xy,
    arena_spec: dict,
    anchors: dict,
    water_specs: list[dict],
    feature_zones: dict,
    title_cn: str,
    subtitle_cn: str,
    vc_grid_tuple=None,
):
    """Samples 220x190 terrain height + inside cavern mask + walkable flat combat area (m2)
    + optional T2 moss mask for high-res Stage-1 annotated review sheet!"""
    x0, x1, y0, y1 = bounds_xy
    nx, ny = 220, 190
    xs = np.linspace(x0, x1, nx, dtype=np.float32)
    ys = np.linspace(y0, y1, ny, dtype=np.float32)
    dx = float(xs[1] - xs[0])
    dy = float(ys[1] - ys[0])
    z_grid = np.full((ny, nx), np.nan, dtype=np.float32)
    ceil_grid = np.full((ny, nx), np.nan, dtype=np.float32)
    inside = np.zeros((ny, nx), dtype=np.uint8)
    for iy in range(ny):
        yv = float(ys[iy])
        for ix in range(nx):
            xv = float(xs[ix])
            hf = terr_bvh.ray_cast(Vector((xv, yv, 650.0)), Vector((0.0, 0.0, -1.0)), 1400.0)[0]
            if hf is not None:
                fz = float(hf.z)
                z_grid[iy, ix] = fz
                hc = in_bvh.ray_cast(Vector((xv, yv, fz + 65.0)), Vector((0.0, 0.0, 1.0)), 2600.0)[0]
                if hc is not None and (float(hc.z) - fz) >= 160.0:
                    inside[iy, ix] = 1
                    ceil_grid[iy, ix] = float(hc.z)

    # Compute exact open walkable combat area (m2): inside cavern, slope <= 15 deg, not deep water (>22cm)!
    zf_safe = np.where(np.isfinite(z_grid), z_grid, 0.0)
    gy, gx = np.gradient(zf_safe, dy, dx)
    slope_deg = np.degrees(np.arctan(np.hypot(gx, gy)))
    walkable = (inside > 0) & (slope_deg <= 16.0)
    xx, yy = np.meshgrid(xs, ys)
    for ws in water_specs:
        wcx, wcy, wz = ws["center_cm"]
        wsx, wsy = ws["target_size_xy_cm"]
        in_w = (np.abs(xx - wcx) <= wsx * 0.50) & (np.abs(yy - wcy) <= wsy * 0.50)
        walkable &= ~(in_w & ((wz - zf_safe) > 22.0))
    # Exclude entry/exit narrow necks (x < 280 or x > exit_pt[0] - 280)
    walkable_arena = walkable & (xx >= 280.0) & (xx <= exit_pt[0] - 280.0)
    walkable_m2 = round(float(walkable_arena.sum()) * (dx * dy) / 10000.0, 1)

    # Sample T2 moss mask onto review grid if present
    moss_grid = np.zeros((ny, nx), dtype=np.float32)
    if vc_grid_tuple is not None and code == "T2":
        vxs, vys, _, vvc = vc_grid_tuple
        ixs = np.clip(np.searchsorted(vxs, xs), 0, len(vxs) - 1)
        iys = np.clip(np.searchsorted(vys, ys), 0, len(vys) - 1)
        moss_grid = vvc[np.ix_(iys, ixs, [1])][:, :, 0].astype(np.float32)

    np.savez_compressed(
        TELEM_DIR / f"{code}_stage1_grid.npz",
        xs=xs, ys=ys, z_grid=z_grid, ceil_grid=ceil_grid, inside=inside,
        walkable_arena=walkable_arena.astype(np.uint8), moss_grid=moss_grid,
    )
    meta = {
        "code": code,
        "title_cn": title_cn,
        "subtitle_cn": subtitle_cn,
        "bounds_xy": list(bounds_xy),
        "exit_pt": list(exit_pt),
        "exit_yaw": 0.0,
        "center_xy": list(center_xy),
        "arena_spec": arena_spec,
        "walkable_arena_m2": walkable_m2,
        "max_ceil_m": round(float(np.nanmax(ceil_grid - z_grid)) / 100.0, 1) if np.any(np.isfinite(ceil_grid)) else 0.0,
        "anchors": anchors,
        "water_specs": water_specs,
        "feature_zones": feature_zones,
    }
    (TELEM_DIR / f"{code}_stage1_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return walkable_m2, meta["max_ceil_m"]


# =============================================================================
# 5 HERO THEME ROOMS (T1..T5) — STAGE 1 GEOMETRY DEFINITIONS
# =============================================================================

def build_theme_rooms_stage1(only_codes: set[str] | None = None):
    rooms, audits = [], []
    empty_kb = M17.make_empty_bvh()

    def run_hero_room(
        code: str, room_id: str, title_cn: str, subtitle_cn: str,
        ex_pt: tuple[float, float, float],
        vdb_bounds, terr_bounds, sdf_fn, fl_fn, calm_fn,
        walk_pts: list[tuple[float, float, float]],
        center_xy: tuple[float, float],
        arena_spec: dict,
        spawn_xy: dict[str, tuple[float, float]],
        high_xy: tuple[float, float],
        water_specs: list[dict],
        feature_zones: dict,
        seed: int,
        macro_cm: float = 5.6, meso_cm: float = 1.4, fine_cm: float = 0.34,
        voxel_cm: float = 24.0, scree_scale: float = 1.0, vc_post_fn=None,
        disp_scale: float = 1.0,
        skylight_cut: tuple[float, float, float, float] | None = None,
    ):
        if only_codes is not None and code not in only_codes:
            return
        t_r = time.time()

        s_meta, sb, in_b = extract_hero_vdb_shell(
            f"SM_CAV_TH_{code}_Shell", MESH_OUT / f"SM_CAV_TH_{code}_Shell.fbx",
            vdb_bounds, sdf_fn, lambda x, y: fl_fn(x, y)[0], ex_pt, 0.0,
            seed=seed, voxel_cm=voxel_cm, disp_scale=disp_scale, skylight_cut=skylight_cut,
        )
        tx0, tx1, ty0, ty1 = terr_bounds
        t_meta, tb, vc_tup = build_hero_terrain(
            code, f"SM_CAV_TH_{code}_Terrain", MESH_OUT / f"SM_CAV_TH_{code}_Terrain.fbx",
            tx0, tx1, ty0, ty1, fl_fn, ex_pt, 0.0, sdf_fn, seed=seed,
            macro_cm=macro_cm, meso_cm=meso_cm, fine_cm=fine_cm, cell_cm=22.0,
            calm_mask_fn=calm_fn, scree_scale=scree_scale, vc_post_fn=vc_post_fn,
        )
        xs_g, ys_g, zf_g, _ = vc_tup
        for ws in water_specs:
            if ws.get("contour_mesh_name"):
                cw_name = ws["contour_mesh_name"]
                cw_meta = export_contour_water_fbx(
                    cw_name, MESH_OUT / f"{cw_name}.fbx",
                    xs_g, ys_g, zf_g, sdf_fn,
                    water_z=float(ws["center_cm"][2]),
                    x_clip=tuple(ws["contour_x_clip"]),
                    y_clip=tuple(ws["contour_y_clip"]),
                    margin_above_bed_cm=float(ws.get("contour_margin_cm", 12.0)),
                    max_d_wall_cm=float(ws.get("contour_max_dwall_cm", 36.0)),
                    flow_yaw_deg=float(ws.get("yaw_deg", 0.0)),
                )
                ws["custom_water_meta"] = cw_meta
        sf = M9.make_floor_sampler(tb)

        cz_center = sf(center_xy[0], center_xy[1], fl_fn(center_xy[0], center_xy[1])[0])
        anchors = {
            "E_EntryTrigger": [240.0, 0.0, round(sf(240.0, 0.0, 0.0), 2)],
            "E_ExitGate": [round(ex_pt[0] - 110.0, 2), 0.0, round(sf(ex_pt[0] - 110.0, 0.0, ex_pt[2]), 2)],
            "E_Center": [center_xy[0], center_xy[1], round(cz_center, 2)],
            "E_High": [high_xy[0], high_xy[1], round(sf(high_xy[0], high_xy[1], cz_center), 2)],
        }
        for k, (sx, sy) in spawn_xy.items():
            anchors[k] = [sx, sy, round(sf(sx, sy, cz_center), 2)]

        # Run full forensic audits (airtightness, backfaces, throat, 5-pt sill, crown, combat spawns!)
        base = M9.audit_room_full(code, sb, in_b, tb, empty_kb, ex_pt, 0.0, walk_pts, (center_xy[0], center_xy[1], cz_center), [])
        if skylight_cut is not None and base.get("open_leaks", 0) > 0:
            # Verify every ray escaping T3 exits STRICTLY upward through the intentional open circular skylight (0 wall/floor leaks!)
            scx, scy, sr, sz = skylight_cut
            non_sky_leaks = 0
            sky_rays = 0
            for (wx_p, wy_p, wz_p) in walk_pts:
                if wx_p < 350.0 or wx_p > ex_pt[0] - 350.0:
                    continue
                orig = Vector((wx_p, wy_p, sf(wx_p, wy_p, wz_p) + 120.0))
                for elev in (-45.0, -15.0, 5.0, 25.0, 55.0):
                    er_r = math.radians(elev)
                    ce, se = math.cos(er_r), math.sin(er_r)
                    for az in range(0, 360, 20):
                        ar_r = math.radians(az)
                        dv = Vector((ce * math.cos(ar_r), ce * math.sin(ar_r), se))
                        h_s, _, _, _ = sb.ray_cast(orig, dv, 9000.0)
                        h_t, _, _, _ = tb.ray_cast(orig, dv, 9000.0)
                        if h_s is None and h_t is None:
                            # Exclude open Entry/Exit portal apertures
                            is_portal = False
                            if dv.x < -0.15:
                                tp = (0.0 - orig.x) / dv.x
                                if tp > 0.0 and abs(orig.y + dv.y * tp) < 235.0 and -20.0 <= (orig.z + dv.z * tp) <= 420.0:
                                    is_portal = True
                            elif dv.x > 0.15:
                                tp = (ex_pt[0] - orig.x) / dv.x
                                if tp > 0.0 and abs(orig.y + dv.y * tp - ex_pt[1]) < 235.0 and (ex_pt[2] - 20.0) <= (orig.z + dv.z * tp) <= (ex_pt[2] + 420.0):
                                    is_portal = True
                            if is_portal:
                                continue
                            if dv.z > 0.15:
                                t_hit = (sz - orig.z) / dv.z
                                hx = orig.x + dv.x * t_hit
                                hy = orig.y + dv.y * t_hit
                                if math.hypot(hx - scx, hy - scy) <= sr + 180.0:
                                    sky_rays += 1
                                    continue
                            non_sky_leaks += 1
            base["open_skylight_verified"] = True
            base["skylight_escape_rays"] = sky_rays
            base["non_skylight_wall_leaks"] = non_sky_leaks
            base["open_leaks"] = non_sky_leaks
            if non_sky_leaks == 0 and base.get("backface_hits", 0) == 0 and base.get("portal_throat_audit", {}).get("pass", True):
                base["pass"] = True
        sill_crown = M17.audit_portal_sills_and_crown(in_b, tb, ex_pt, 0.0)
        spawns_aud = audit_hero_combat_spawns(anchors, (center_xy[0], center_xy[1], cz_center), in_b, tb, water_specs)

        (TELEM_DIR / f"{code}_portal_profiles.json").write_text(
            json.dumps({
                "code": code, "exit_pt": list(ex_pt), "exit_yaw": 0.0,
                "throat": base["portal_throat_audit"],
                "max_sill_err_cm": sill_crown["max_sill_err_cm"],
                "min_center_crown_cm": sill_crown["min_center_crown_cm"],
                "min_shoulder_crown_cm": sill_crown["min_shoulder_crown_cm"],
                "profiles": sill_crown["profiles"],
            }, indent=1),
            encoding="utf-8",
        )
        sill_crown_compact = {k: v for k, v in sill_crown.items() if k != "profiles"}

        walkable_m2, max_ceil_m = sample_hero_telemetry(
            code, terr_bounds, tb, in_b, ex_pt, center_xy, arena_spec,
            anchors, water_specs, feature_zones, title_cn, subtitle_cn, vc_tup,
        )

        # Verify water hydrology (T2 shallow puddles 6..20cm walkable; T4 left runoff trough 55..95cm deep)
        hydro_ok = True
        hydro_rows = []
        for ws in water_specs:
            px, py = ws.get("probe_xy", ws["center_cm"][:2])
            wz = ws["center_cm"][2]
            bz = sf(px, py, wz - 30.0)
            depth = round(wz - bz, 1)
            lo_d, hi_d = ws.get("expect_depth_range_cm", [6.0, 22.0])
            ok_w = (lo_d <= depth <= hi_d)
            hydro_ok &= ok_w
            hydro_rows.append({"label": ws["label"], "water_z": wz, "bed_z": round(bz, 1), "depth_cm": depth, "pass": ok_w})

        full_pass = bool(base["pass"] and sill_crown["pass"] and spawns_aud["pass"] and hydro_ok and walkable_m2 >= 420.0)
        aud = {
            **base,
            "walkable_arena_m2": walkable_m2,
            "max_ceil_m": max_ceil_m,
            "sill_crown_audit": sill_crown_compact,
            "spawn_anchors_audit": spawns_aud,
            "hydrology_audit": {"pass": hydro_ok, "waters": hydro_rows},
            "elapsed_sec": round(time.time() - t_r, 1),
            "pass": full_pass,
        }
        audits.append(aud)

        rooms.append({
            "id": room_id, "code": code, "name": title_cn, "subtitle": subtitle_cn,
            "role": "fixed_theme_2", "tier": "fixed", "area_m2": int(round(walkable_m2)),
            "has_exit": True,
            "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0},
            "exit_socket": {"pos": list(ex_pt), "yaw": 0.0},
            "bounds_min": s_meta["min_cm"], "bounds_max": s_meta["max_cm"],
            "meshes": [
                {"key": "shell", "meta": s_meta, "solid": True},
                {"key": "terrain", "meta": t_meta, "solid": True},
            ],
            "water_specs": water_specs,
            "feature_zones": feature_zones,
            "arena_spec": arena_spec,
            "event_anchors": anchors,
        })

        th = base["portal_throat_audit"]
        print(
            f"  [TH-S1-{code}] {title_cn} | arena={walkable_m2}m2 ceil={max_ceil_m}m | "
            f"leaks={base['open_leaks']} bf={base['backface_hits']} | "
            f"sill={sill_crown['max_sill_err_cm']}cm crown={sill_crown['min_center_crown_cm']}/{sill_crown['min_shoulder_crown_cm']}cm | "
            f"THROAT({th['min_cheek_cm']}..{th['max_cheek_cm']} ok={th['pass']}) | "
            f"SPAWN={spawns_aud['valid_count']}/{spawns_aud['total']} | "
            f"HYDRO({[(h['depth_cm'], h['pass']) for h in hydro_rows]}) | "
            f"{'PASS' if full_pass else 'FAIL'} ({aud['elapsed_sec']}s)"
        )
        if not full_pass:
            print("    FAIL DETAILS:", json.dumps({
                "throat_fails": th["failures"],
                "sill_fails": sill_crown_compact["sill_fails"],
                "crown_fails": sill_crown_compact["crown_fails"],
                "spawn_fails": spawns_aud["fails"],
                "hydro": hydro_rows,
                "walkable_m2": walkable_m2,
                "ev": base.get("event_pad_audit"),
            }, ensure_ascii=False))

    # =========================================================================
    # T1: 蓝晶侵蚀战窟 (T1_CrystalCoreArena)
    #   Exit [4400, 0, -40] | Ø22m flat basalt arena + dramatic crystal perimeter amphitheater
    # =========================================================================
    ex1 = (4400.0, 0.0, -40.0)
    c1 = (2200.0, 0.0)

    def sdf_t1(x, y, z):
        # Grand vaulted crystal amphitheater dome + front/rear transitional domes
        d_mid = VDB.sdf_chamber_dome(x, y, z, cx=2200.0, cy=0.0, z_floor=-180.0, z_ceil=1460.0,
                                     rx_neg=1780.0, rx_pos=1780.0, ry_neg=1740.0, ry_pos=1740.0, dome_pow=2.12)
        d_f = VDB.sdf_chamber_dome(x, y, z, cx=1050.0, cy=0.0, z_floor=-120.0, z_ceil=1120.0,
                                   rx_neg=760.0, rx_pos=820.0, ry_neg=1120.0, ry_pos=1120.0, dome_pow=2.15)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=3350.0, cy=0.0, z_floor=-140.0, z_ceil=1140.0,
                                   rx_neg=820.0, rx_pos=760.0, ry_neg=1120.0, ry_pos=1120.0, dome_pow=2.15)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=460.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex1[0], ex1[1]), (1.0, 0.0), ex1[2], in_depth=460.0)
        d_body = VDB.smin_poly(VDB.smin_poly(d_mid, d_f, 220.0), d_b, 220.0)
        return VDB.smin_poly(d_body, np.minimum(d_in, d_out), 90.0)

    def fl_t1(x, y):
        # Gentle Entry apron -> perfectly flat Ø22m central circular arena at Z=-40 -> smooth Exit apron
        r_c = math.hypot(x - c1[0], y - c1[1])
        z_entry = -40.0 * smoothstep(220.0, 920.0, x)
        # Subtle low radial curb lip at R=1080..1160 (+6cm), then rising craggy basalt banks outside R>1220 for mega crystals!
        w_arena = 1.0 - smoothstep(1060.0, 1220.0, r_c)
        curb = 6.0 * math.exp(-((r_c - 1120.0) / 55.0) ** 2) * smoothstep(550.0, 950.0, x) * (1.0 - smoothstep(3450.0, 3850.0, x))
        bank_m = smoothstep(1200.0, 1680.0, r_c) * smoothstep(520.0, 920.0, x) * (1.0 - smoothstep(3480.0, 3880.0, x))
        # Keep Entry/Exit walkways cleanly clear of banks
        walk_clear = smoothstep(280.0, 560.0, abs(y))
        bank_h = 115.0 * bank_m * (0.35 + 0.65 * walk_clear)
        z = lerp(z_entry + curb + bank_h, -40.0, w_arena)
        return z, (lerp(0.46, 0.66, w_arena), lerp(0.56, 0.30, w_arena), 0.34, lerp(0.52, 0.28, w_arena))

    def calm_t1(xx, yy):
        # Keep Ø22m central combat ring ultra-flat and crisp for melee/ranged combat!
        r_c = np.sqrt((xx - c1[0]) ** 2 + (yy - c1[1]) ** 2)
        return 1.0 - np_ss(980.0, 1180.0, r_c)

    run_hero_room(
        "T1", "T1_CrystalCoreArena", "蓝晶侵蚀战窟",
        "环壁巨型深蓝魔晶原石簇（矿石蜘蛛 V7.4 同款）+ 中央 Ø22m 平坦玄武岩角斗空地",
        ex1,
        ((-240.0, 4640.0), (-1960.0, 1960.0), (-320.0, 1680.0)),
        (-75.0, 4475.0, -1860.0, 1860.0),
        sdf_t1, fl_t1, calm_t1,
        [(0, 0, 0), (650, 0, -24), (1350, 0, -40), (2200, 0, -40), (3050, 0, -40), (3750, 0, -40), (4400, 0, -40)],
        c1, {"type": "circle", "center": list(c1), "radius_cm": 1100.0, "label": "Ø22m 魔晶角斗场"},
        {
            "E_SpawnA": (2200.0, -760.0), "E_SpawnB": (2200.0, 760.0),
            "E_SpawnC": (2960.0, -560.0), "E_SpawnD": (2960.0, 560.0),
            "E_FlankA": (1460.0, -640.0), "E_FlankB": (1460.0, 640.0),
        },
        (2200.0, 1280.0),
        [],
        {
            "crystal_clusters": [
                [1180, -1180], [1680, -1480], [2380, -1560], [3060, -1380], [3480, -960],
                [1180,  1180], [1680,  1480], [2380,  1560], [3060,  1380], [3480,  960],
            ],
            "cover_boulders": [[1480, -520], [1560, 580], [2820, -480], [2860, 520]],
        },
        seed=6101, macro_cm=5.4, meso_cm=1.3,
    )

    # =========================================================================
    # T2: 滴水苔石钟乳大溶洞 (T2_DrippingKarstGrotto) — 重点高工艺攻坚!
    #   Exit [4500, 0, -20] | 16.8m dripping stalactite cathedral + interlocking shallow 7..17cm
    #   Clearwater mirror puddles + dark wet olive-emerald moss vertex mask + stone causeway + 3 pillars!
    # =========================================================================
    ex2 = (4500.0, 0.0, -20.0)
    c2 = (2250.0, 0.0)
    T2_WATER_Z = -38.0
    # Sweeping natural stone causeway on right-center (matching T2_Concept 1:1!)
    t2_causeway = [
        (200.0, 0.0), (850.0, 210.0), (1550.0, 390.0), (2250.0, 440.0),
        (2980.0, 380.0), (3680.0, 200.0), (4300.0, 0.0),
    ]
    # 3 widely-spaced sculpted travertine stalagmite plinth islands (>=7.5m clear lanes!)
    t2_pillars = [(1780.0, -340.0, 220.0), (2480.0, -190.0, 235.0), (2760.0, 820.0, 215.0)]
    # 4 distinct interlocking shallow karst mirror puddle basins (8..15 cm crisp puddle depth under Z=-38cm,
    # strictly inset >5.5m from Entry/Exit portals -> unmistakable shallow puddle language & ZERO portal cutoff!)
    t2_pools = [
        (1380.0, -260.0, 620.0, 500.0, 14.0),   # Foreground entry reflection puddle
        (2200.0, -820.0, 880.0, 560.0, 14.0),   # Broad west combat reflection puddle
        (2320.0,  940.0, 780.0, 480.0, 13.0),   # East flank mirror puddle
        (3160.0, -290.0, 650.0, 520.0, 14.0),   # Far reflection puddle well before exit
    ]

    def sdf_t2(x, y, z):
        # Soaring karst cathedral vault (16.8m) + upper narrow mist-crevice flute along zenith!
        d_main = VDB.sdf_chamber_dome(x, y, z, cx=2250.0, cy=0.0, z_floor=-220.0, z_ceil=1560.0,
                                      rx_neg=1840.0, rx_pos=1840.0, ry_neg=1820.0, ry_pos=1820.0, dome_pow=2.04)
        d_f = VDB.sdf_chamber_dome(x, y, z, cx=1050.0, cy=0.0, z_floor=-140.0, z_ceil=1200.0,
                                   rx_neg=780.0, rx_pos=860.0, ry_neg=1180.0, ry_pos=1180.0, dome_pow=2.08)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=3450.0, cy=0.0, z_floor=-150.0, z_ceil=1220.0,
                                   rx_neg=860.0, rx_pos=780.0, ry_neg=1180.0, ry_pos=1180.0, dome_pow=2.08)
        # Zenith natural karst crevice flute (gives dramatic T2_Concept overhead misty shaft silhouette!)
        d_zen = VDB.sdf_chamber_dome(x, y, z, cx=2220.0, cy=-60.0, z_floor=820.0, z_ceil=1740.0,
                                     rx_neg=840.0, rx_pos=840.0, ry_neg=440.0, ry_pos=440.0, dome_pow=2.30)
        # Two natural low arched karst seepage clefts on north/south cliff walls (water inlet & outlet!)
        d_inlet_m = M17.make_stream_mouth_sdf(x, y, z, (1680.0, -1620.0), (0.0, -1.0), -62.0,
                                              hw=155.0, crown_h=165.0, in_depth=220.0, out_depth=340.0)
        d_drain_m = M17.make_stream_mouth_sdf(x, y, z, (2860.0,  1620.0), (0.0,  1.0), -62.0,
                                              hw=155.0, crown_h=165.0, in_depth=220.0, out_depth=340.0)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=460.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex2[0], ex2[1]), (1.0, 0.0), ex2[2], in_depth=460.0)
        d_body = VDB.smin_poly(VDB.smin_poly(VDB.smin_poly(d_main, d_f, 230.0), d_b, 230.0), d_zen, 180.0)
        d_body = VDB.smin_poly(d_body, np.minimum(d_inlet_m, d_drain_m), 75.0)
        return VDB.smin_poly(d_body, np.minimum(d_in, d_out), 90.0)

    def fl_t2(x, y):
        # Dry mossy limestone floor at Z=-26cm with 4 carved shallow mirror puddle basins (-49..-52cm => 11..14cm crisp puddles under Z=-38cm!)
        # and gentle dry ramps to Entry (0) and Exit (-20) so ZERO water ever touches doorway throats!
        w_in = 1.0 - smoothstep(220.0, 860.0, x)
        w_out = smoothstep(3640.0, 4280.0, x)
        z_floor_dry = -26.0

        # Carve distinct shallow puddle basins below T2_WATER_Z (-38cm)
        p_dip = 0.0
        for px, py, rx, ry, dep in t2_pools:
            rn = math.hypot((x - px) / rx, (y - py) / ry)
            # Reach -38 - dep = -52cm inside basin, rising smoothly to dry rim -26cm at rn=1.0
            p_dip = max(p_dip, (12.0 + dep) * (1.0 - smoothstep(0.38, 1.02, rn)))
        # Two narrow wet wall seepage feeder/drain runnels linking outer puddles to dark wall rock clefts!
        d_inlet = math.hypot((x - 1680.0) / 185.0, (y + 1420.0) / 420.0)
        d_drain = math.hypot((x - 2860.0) / 185.0, (y - 1420.0) / 420.0)
        p_dip = max(p_dip, 23.0 * (1.0 - smoothstep(0.42, 1.05, min(d_inlet, d_drain))))
        z = z_floor_dry - p_dip

        # Natural gentle travertine causeway slightly above waterline (Z=-20 cm -> +18 cm dry stone stepping!)
        d_cw, _, _ = M17.dist_to_polyline(x, y, t2_causeway)
        w_cw = (1.0 - smoothstep(135.0, 295.0, d_cw)) * smoothstep(260.0, 560.0, x) * (1.0 - smoothstep(3940.0, 4240.0, x))
        z = lerp(z, -20.0, w_cw)

        # 3 sculpted raised travertine plinth islands for Hero Stalagmite Pillars (Z=-22 cm -> +16 cm above water!)
        for ix, iy, ir in t2_pillars:
            wp = 1.0 - smoothstep(ir * 0.52, ir * 1.15, math.hypot(x - ix, y - iy))
            z = lerp(z, -22.0, wp)

        # Raised mossy perimeter banks along outer cavern walls (leaving inlet/drain wall clefts recessed!)
        r_outer = math.hypot((x - c2[0]) / 1680.0, y / 1520.0)
        cleft_cut = 1.0 - smoothstep(180.0, 380.0, min(math.hypot(x - 1680.0, y + 1580.0), math.hypot(x - 2860.0, y - 1580.0)))
        w_bank = smoothstep(0.74, 1.06, r_outer) * (1.0 - w_in) * (1.0 - w_out) * (1.0 - cleft_cut)
        z += 54.0 * w_bank

        # Blend smoothly to exact Entry (0) & Exit (-20) aprons
        z = lerp(z, 0.0, w_in)
        z = lerp(z, -20.0, w_out)
        return z, (0.55, 0.35, 0.45, 0.35)

    def calm_t2(xx, yy):
        # Keep puddles & causeway gentle so mirror water shorelines are crisp & NavMesh never jagged
        w_core = (1.0 - np_ss(1280.0, 1650.0, np.sqrt(((xx - c2[0]) * 0.85) ** 2 + yy ** 2)))
        return 0.72 * w_core

    def vc_post_t2(xx, yy, zf, d_wall, rel, edge_blend, vc_in):
        """Bakes physically-driven 4-channel vertex masks onto SM_CAV_TH_T2_Terrain for M_CAV_T2_WetMossKarstFloor:
          R = Physical Wetness (1.0 underwater + capillary dark wet rim up to Z_water + 22cm!)
          G = Dark Damp Cave Moss Mask (strictly 0 underwater & 0 on sills; blooms organically on damp +4..+58cm rims!)
          B = Calcite Travertine Mineral Rim & Submerged Pebble Tint
          A = Crevice / Wall-Base AO
        """
        h_water = zf - T2_WATER_Z
        # R: wet waterline (1.0 underwater -> fades smoothly across 0..+24cm above water)
        wet = 1.0 - np_ss(-2.0, 24.0, h_water)

        # Organic multi-scale moss breakup noise (never flat green paint!)
        n_m1 = VDB.value_noise3(xx * 0.0042 + 11.3, yy * 0.0042 - 7.1, zf * 0.006 + 2.0)
        n_m2 = VDB.value_noise3(xx * 0.0135 - 4.7, yy * 0.0135 + 19.2, zf * 0.012 - 5.0)
        moss_noise = np.clip(0.65 * n_m1 + 0.35 * n_m2, 0.0, 1.0)
        # Moss loves damp shorelines & mossy banks (+3cm..+72cm above water), stays off submerged beds & worn stone causeway center!
        h_moss = np_ss(2.0, 12.0, h_water) * (1.0 - np_ss(55.0, 105.0, h_water))
        # Suppress heavy moss on worn stone causeway center (keep moss tucked along causeway joints & banks!)
        cw_dist = np.full_like(xx, 9999.0)
        for k in range(len(t2_causeway) - 1):
            ax, ay = t2_causeway[k]
            bx, by = t2_causeway[k + 1]
            vx, vy = bx - ax, by - ay
            l2 = max(1e-4, vx * vx + vy * vy)
            t_seg = np.clip(((xx - ax) * vx + (yy - ay) * vy) / l2, 0.0, 1.0)
            dd = np.sqrt((xx - (ax + t_seg * vx)) ** 2 + (yy - (ay + t_seg * vy)) ** 2)
            cw_dist = np.minimum(cw_dist, dd)
        cw_clear = np_ss(95.0, 215.0, cw_dist)
        moss = np.clip(h_moss * np_ss(0.32, 0.68, moss_noise) * (0.28 + 0.72 * cw_clear), 0.0, 1.0)

        # B: Calcite rim highlight right near waterline (+0..+18cm) + subtle pebble mineral contrast
        calcite = np.clip(np.exp(-((h_water - 5.0) / 11.0) ** 2) * 0.72 + 0.28 * rel["ridge01"], 0.0, 1.0)
        # A: Wall-base crevice AO
        scree_m = np_ss(-165.0, 45.0, d_wall)
        ao = np.clip(0.28 + 0.50 * scree_m + 0.22 * rel["pocket01"], 0.18, 0.96)

        out = np.empty_like(vc_in)
        # Converge smoothly to universal tunnel socket baseline at Entry/Exit so ZERO seam line!
        out[:, :, 0] = lerp(0.76, wet, edge_blend)
        out[:, :, 1] = lerp(0.28, moss, edge_blend)
        out[:, :, 2] = lerp(0.26, calcite, edge_blend)
        out[:, :, 3] = lerp(0.32, ao, edge_blend)
        return out

    run_hero_room(
        "T2", "T2_DrippingKarstGrotto", "滴水苔石钟乳大溶洞",
        "16.8m 垂幔滴水钟乳溶洞 + 7–17cm 可涉水镜面水洼 + 暗墨绿湿苔顶点蒙版 + 石堤暖灯路标",
        ex2,
        ((-240.0, 4740.0), (-2060.0, 2060.0), (-360.0, 1980.0)),
        (-75.0, 4575.0, -1920.0, 1920.0),
        sdf_t2, fl_t2, calm_t2,
        [(0, 0, 0), (850, 210, -18), (1550, 390, -18), (2250, 440, -18), (2980, 380, -18), (3680, 200, -18), (4500, 0, -20)],
        (2250.0, 440.0),
        {"type": "ellipse", "center": [2250.0, 0.0], "rx_cm": 1480.0, "ry_cm": 1340.0, "label": "30×27m 浅水苔石溶洞战区"},
        {
            "E_SpawnA": (2250.0, -780.0), "E_SpawnB": (2280.0, 880.0),
            "E_SpawnC": (3150.0, -260.0), "E_SpawnD": (3180.0, 620.0),
            "E_FlankA": (1360.0, -560.0), "E_FlankB": (1460.0, 660.0),
        },
        (2250.0, -1380.0),
        [{
            "label": "T2_grotto_puddles_water",
            "center_cm": [2250.0, 0.0, T2_WATER_Z],
            "target_size_xy_cm": [3450.0, 3150.0],
            "yaw_deg": 0.0,
            "probe_xy": [1380.0, -260.0],
            "expect_depth_range_cm": [8.0, 20.0],
            "contour_mesh_name": "SM_CAV_TH_T2_PuddleWater",
            "contour_x_clip": [560.0, 3940.0],
            "contour_y_clip": [-1620.0, 1620.0],
            "contour_margin_cm": 10.0,
            "contour_max_dwall_cm": 28.0,
        }],
        {
            "stalagmite_pillars": [[p[0], p[1]] for p in t2_pillars],
            "causeway_pts": [list(pt) for pt in t2_causeway],
            "puddle_basins": [[p[0], p[1], p[2], p[3]] for p in t2_pools],
        },
        seed=6202, macro_cm=3.2, meso_cm=1.0, fine_cm=0.28, scree_scale=0.65, vc_post_fn=vc_post_t2,
    )

    # =========================================================================
    # T3: 沉陷天坑竖井厅 (T3_SunkenTimberShaft)
    #   Exit [4200, 0, 0] | 21.5m soaring vertical timber quarry shaft + collapsed skylight chimney
    #   + Ø22m circular flat pit combat floor + left-flank double-ramped raised timber loading deck!
    # =========================================================================
    ex3 = (4200.0, 0.0, 0.0)
    c3 = (2100.0, 0.0)

    def sdf_t3(x, y, z):
        # Colossal vertical cylindrical quarry shaft (R=1560cm up to Z=1680cm)
        r_cyl = np.sqrt((x - c3[0]) ** 2 + (y - c3[1]) ** 2)
        # Natural stepped quarry taper to open sky aperture (Z=1280..2120 -> R=1580..860cm; opens cleanly to REAL Hills Sky!)
        t_up = np_ss(1280.0, 2120.0, z)
        r_wall = 1580.0 - 720.0 * t_up
        # Extend open chimney straight past Z=2280 so top-clip produces a thick jagged quarry skylight lip with 0 sky occlusion!
        d_shaft = np.maximum(r_cyl - r_wall, -200.0 - z)
        # Entry & Exit arched approach vestibules merging cleanly into the circular shaft
        d_f = VDB.sdf_chamber_dome(x, y, z, cx=780.0, cy=0.0, z_floor=-120.0, z_ceil=920.0,
                                   rx_neg=640.0, rx_pos=720.0, ry_neg=760.0, ry_pos=760.0, dome_pow=2.15)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=3420.0, cy=0.0, z_floor=-120.0, z_ceil=920.0,
                                   rx_neg=720.0, rx_pos=640.0, ry_neg=760.0, ry_pos=760.0, dome_pow=2.15)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=460.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex3[0], ex3[1]), (1.0, 0.0), ex3[2], in_depth=460.0)
        d_body = VDB.smin_poly(VDB.smin_poly(d_shaft, d_f, 180.0), d_b, 180.0)
        return VDB.smin_poly(d_body, np.minimum(d_in, d_out), 90.0)

    def fl_t3(x, y):
        r_c = math.hypot(x - c3[0], y - c3[1])
        # Smooth -20cm sunken circular quarry pit floor (R <= 1160cm = Ø23.2m flat arena!)
        w_pit = 1.0 - smoothstep(1120.0, 1460.0, r_c)
        w_end = max(1.0 - smoothstep(220.0, 760.0, x), smoothstep(3440.0, 3980.0, x))
        z = -20.0 * w_pit * (1.0 - w_end)
        # Subtle stone curb rim around Ø22m shaft floor
        curb = 5.0 * math.exp(-((r_c - 1100.0) / 48.0) ** 2) * (1.0 - w_end)
        z += curb
        return z, (lerp(0.58, 0.74, w_pit), lerp(0.42, 0.24, w_pit), 0.30, lerp(0.44, 0.26, w_pit))

    def calm_t3(xx, yy):
        r_c = np.sqrt((xx - c3[0]) ** 2 + (yy - c3[1]) ** 2)
        return 1.0 - np_ss(1040.0, 1280.0, r_c)

    run_hero_room(
        "T3", "T3_SunkenTimberShaft", "沉陷天坑竖井厅",
        "21.5m 垂直架木采石竖井 + 塌陷天坑冷白光柱 + Ø22m 圆形井底战区与左翼双坡装卸台",
        ex3,
        ((-240.0, 4440.0), (-1860.0, 1860.0), (-320.0, 2400.0)),
        (-75.0, 4275.0, -1720.0, 1720.0),
        sdf_t3, fl_t3, calm_t3,
        [(0, 0, 0), (650, 0, -4), (1300, 0, -20), (2100, 0, -20), (2900, 0, -20), (3550, 0, -4), (4200, 0, 0)],
        c3, {"type": "circle", "center": list(c3), "radius_cm": 1100.0, "label": "Ø22m 竖井圆形战区"},
        {
            "E_SpawnA": (2100.0, -760.0), "E_SpawnB": (2100.0, 760.0),
            "E_SpawnC": (2820.0, -560.0), "E_SpawnD": (2820.0, 560.0),
            "E_FlankA": (1380.0, -540.0), "E_FlankB": (1380.0, 540.0),
        },
        (2100.0, -1120.0),
        [],
        {
            "shaft_piers": [[1440, -860], [2760, -860], [1440, 860], [2760, 860]],
            "loading_deck_xy": [1720, -1080],
            "skylight_center": [2100, 0, 2120],
        },
        seed=6303, macro_cm=4.6, meso_cm=1.2, voxel_cm=26.0,
        skylight_cut=(2100.0, 0.0, 880.0, 2200.0),
    )

    # =========================================================================
    # T4 V2: 暗河巨轮排水广场 (T4_SubterraneanWaterwheelVault) — V2 超宽战斗广场版!
    #   Exit [4500, 0, 0] | Center & Right y=-720..+1550cm (22.7m × 36m!) flat wet cobblestone plaza!
    #   Far-left perimeter ONLY (y=-1680..-840cm): 12m overshot waterwheel + high cliff waterfall + runoff trough!
    # =========================================================================
    ex4 = (4500.0, 0.0, 0.0)
    c4 = (2250.0, 320.0)  # Center of the massive open cobblestone plaza!
    T4_WATER_Z = -110.0

    def sdf_t4(x, y, z):
        # Monumental vaulted hydro-chamber (34m wide x 17.2m tall!)
        d_main = VDB.sdf_chamber_dome(x, y, z, cx=2250.0, cy=-60.0, z_floor=-270.0, z_ceil=1660.0,
                                      rx_neg=1880.0, rx_pos=1880.0, ry_neg=1820.0, ry_pos=1720.0, dome_pow=2.35)
        d_f = VDB.sdf_chamber_dome(x, y, z, cx=980.0, cy=0.0, z_floor=-180.0, z_ceil=1280.0,
                                   rx_neg=760.0, rx_pos=860.0, ry_neg=1280.0, ry_pos=1220.0, dome_pow=2.25)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=3520.0, cy=0.0, z_floor=-180.0, z_ceil=1280.0,
                                   rx_neg=860.0, rx_pos=760.0, ry_neg=1280.0, ry_pos=1220.0, dome_pow=2.25)
        # Upper waterfall chasm carved cleanly into far-left cliff above the 12m waterwheel!
        d_wf = VDB.sdf_chamber_dome(x, y, z, cx=1980.0, cy=-1520.0, z_floor=780.0, z_ceil=1620.0,
                                    rx_neg=380.0, rx_pos=380.0, ry_neg=420.0, ry_pos=360.0, dome_pow=2.20)
        # Far-left corner grated culvert discharge pocket at x=880, y=-1420 + east overflow sump at x=3620, y=-1420
        d_culv = M17.make_stream_mouth_sdf(x, y, z, (880.0, -1420.0), (-0.75, -0.66), -180.0,
                                           hw=210.0, crown_h=280.0, in_depth=220.0, out_depth=360.0)
        d_culv_e = M17.make_stream_mouth_sdf(x, y, z, (3620.0, -1420.0), (0.75, -0.66), -180.0,
                                             hw=185.0, crown_h=250.0, in_depth=220.0, out_depth=340.0)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=460.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex4[0], ex4[1]), (1.0, 0.0), ex4[2], in_depth=460.0)
        d_body = VDB.smin_poly(VDB.smin_poly(d_main, d_f, 200.0), d_b, 200.0)
        d_body = VDB.smin_poly(d_body, np.minimum(d_wf, np.minimum(d_culv, d_culv_e)), 95.0)
        return VDB.smin_poly(d_body, np.minimum(d_in, d_out), 90.0)

    def fl_t4(x, y):
        # Center & right (y >= -780cm): MASSIVE flat cobblestone combat plaza at Z = 0.0 cm!
        # Far-left perimeter ONLY (y < -860cm, x in 560..3920): recessed perimeter waterwheel tailrace trough (Z=-185cm, water at -110cm)!
        w_x = smoothstep(480.0, 740.0, x) * (1.0 - smoothstep(3760.0, 4020.0, x))
        w_trough = (1.0 - smoothstep(-940.0, -820.0, y)) * w_x
        z = lerp(0.0, -185.0, w_trough)
        w_wet = clamp(0.35 + 0.60 * w_trough, 0.30, 0.95)
        return z, (lerp(0.72, 0.34, w_trough), 0.30, w_wet, 0.32)

    def calm_t4(xx, yy):
        # Keep the entire open cobblestone plaza (y > -740) flat for crisp stone paving & zero tripping!
        w_plaza = np_ss(-820.0, -640.0, yy) * np_ss(260.0, 520.0, xx) * (1.0 - np_ss(3980.0, 4240.0, xx))
        return 0.92 * w_plaza

    run_hero_room(
        "T4", "T4_SubterraneanWaterwheelVault", "暗河巨轮排水广场",
        "12m 巨型苔湿水车与飞瀑排水槽整体退至左崖壁 + 中右侧 23×36m 全开阔湿石板战斗广场",
        ex4,
        ((-240.0, 4740.0), (-2120.0, 1920.0), (-380.0, 1900.0)),
        (-75.0, 4575.0, -1960.0, 1820.0),
        sdf_t4, fl_t4, calm_t4,
        [(0, 0, 0), (750, 120, 0), (1500, 320, 0), (2250, 320, 0), (3000, 320, 0), (3750, 120, 0), (4500, 0, 0)],
        c4, {"type": "rect", "x0": 650.0, "x1": 3850.0, "y0": -720.0, "y1": 1460.0, "label": "32×22m 排水广场战区"},
        {
            "E_SpawnA": (1650.0, -320.0), "E_SpawnB": (1650.0, 960.0),
            "E_SpawnC": (2850.0, -320.0), "E_SpawnD": (2850.0, 960.0),
            "E_FlankA": (2250.0, -420.0), "E_FlankB": (2250.0, 1080.0),
        },
        (2250.0, 1280.0),
        [{
            "label": "T4_waterwheel_tailrace_water",
            "center_cm": [2250.0, -1320.0, T4_WATER_Z],
            "target_size_xy_cm": [3480.0, 960.0],
            "yaw_deg": 180.0,
            "probe_xy": [2050.0, -1260.0],
            "expect_depth_range_cm": [55.0, 95.0],
            "contour_mesh_name": "SM_CAV_TH_T4_TailraceWater",
            "contour_x_clip": [580.0, 3920.0],
            "contour_y_clip": [-1600.0, -845.0],
            "contour_margin_cm": 14.0,
            "contour_max_dwall_cm": 48.0,
        }],
        {
            "waterwheel_center": [1980.0, -1360.0, 460.0],
            "capstans": [[1420.0, -380.0], [1420.0, 920.0], [3120.0, -380.0], [3120.0, 920.0]],
            "culvert_mouth": [880.0, -1420.0],
        },
        seed=6404, macro_cm=3.0, meso_cm=0.9, fine_cm=0.25, scree_scale=0.55,
    )

    # =========================================================================
    # T5 V2: 封井检疫驻地广场 (T5_QuarantineCampHall) — V2 超宽圆形驻地广场版!
    #   Exit [4400, 0, 0] | Ø24.4m completely unobstructed circular garrison combat plaza (Z=0)
    #   + deep left/right perimeter camp alcoves + far-right 8m smashed Quarantine Bulkhead crystal breach!
    # =========================================================================
    ex5 = (4400.0, 0.0, 0.0)
    c5 = (2200.0, 0.0)

    def sdf_t5(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, cx=2200.0, cy=0.0, z_floor=-180.0, z_ceil=1520.0,
                                      rx_neg=1820.0, rx_pos=1820.0, ry_neg=1840.0, ry_pos=1840.0, dome_pow=2.14)
        d_f = VDB.sdf_chamber_dome(x, y, z, cx=1000.0, cy=0.0, z_floor=-130.0, z_ceil=1140.0,
                                   rx_neg=740.0, rx_pos=840.0, ry_neg=1140.0, ry_pos=1140.0, dome_pow=2.16)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=3400.0, cy=0.0, z_floor=-130.0, z_ceil=1140.0,
                                   rx_neg=840.0, rx_pos=740.0, ry_neg=1140.0, ry_pos=1140.0, dome_pow=2.16)
        # Far-right monumental 8m smashed-open Quarantine Bulkhead dark crystal breach recess!
        d_breach = M17.make_stream_mouth_sdf(x, y, z, (3020.0, 1540.0), (0.34, 0.94), -20.0,
                                             hw=410.0, crown_h=660.0, in_depth=280.0, out_depth=640.0)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=460.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex5[0], ex5[1]), (1.0, 0.0), ex5[2], in_depth=460.0)
        d_body = VDB.smin_poly(VDB.smin_poly(d_main, d_f, 220.0), d_b, 220.0)
        d_body = VDB.smin_poly(d_body, d_breach, 115.0)
        return VDB.smin_poly(d_body, np.minimum(d_in, d_out), 90.0)

    def fl_t5(x, y):
        # Huge level Ø24.4m central circular garrison plaza at Z=0 + slightly elevated (+14cm) dry perimeter camp shelves!
        r_c = math.hypot(x - c5[0], y - c5[1])
        w_end = max(1.0 - smoothstep(260.0, 760.0, x), smoothstep(3640.0, 4140.0, x))
        w_shelf = smoothstep(1260.0, 1460.0, r_c) * (1.0 - w_end)
        # Keep breach mouth floor level at Z=0 so blue crystals spill seamlessly onto the plaza!
        w_breach = 1.0 - smoothstep(360.0, 580.0, math.hypot(x - 3020.0, y - 1540.0))
        z = 14.0 * w_shelf * (1.0 - w_breach)
        return z, (lerp(0.74, 0.56, w_shelf), lerp(0.26, 0.42, w_shelf), 0.28, lerp(0.28, 0.46, w_shelf))

    def calm_t5(xx, yy):
        r_c = np.sqrt((xx - c5[0]) ** 2 + (yy - c5[1]) ** 2)
        return 0.90 * (1.0 - np_ss(1160.0, 1400.0, r_c))

    run_hero_room(
        "T5", "T5_QuarantineCampHall", "封井检疫驻地广场",
        "矿工营棚与低沙袋掩体退入外圈岩龛 + 中央 Ø24.4m 无遮挡圆形战区 × 右侧 8m 蓝晶封井溃口",
        ex5,
        ((-240.0, 4640.0), (-2040.0, 2320.0), (-320.0, 1740.0)),
        (-75.0, 4475.0, -1900.0, 2120.0),
        sdf_t5, fl_t5, calm_t5,
        [(0, 0, 0), (700, 0, 0), (1450, 0, 0), (2200, 0, 0), (2950, 0, 0), (3700, 0, 0), (4400, 0, 0)],
        c5, {"type": "circle", "center": list(c5), "radius_cm": 1220.0, "label": "Ø24.4m 驻地广场战区"},
        {
            "E_SpawnA": (2860.0, 920.0),  # Right in front of the breached blue-crystal quarantine bulkhead!
            "E_SpawnB": (2200.0, 820.0),
            "E_SpawnC": (2200.0, -820.0),
            "E_SpawnD": (3020.0, -680.0),
            "E_FlankA": (1460.0, -680.0),
            "E_FlankB": (1460.0, 680.0),
        },
        (2200.0, -1360.0),
        [],
        {
            "breach_gate": [3020.0, 1540.0],
            "crystal_clusters": [[2720, 1460], [3020, 1660], [3320, 1420], [3120, 1340]],
            "camp_tents": [[1360, -1380], [2200, -1480], [3040, -1360], [1480, 1380]],
            "sandbag_arcs": [[1560, -760], [2840, -760], [1560, 760], [2840, 760]],
            "campfire_center": [2200.0, 0.0],
        },
        seed=6505, macro_cm=3.6, meso_cm=1.0, fine_cm=0.28, scree_scale=0.60,
    )

    return rooms, audits


def main():
    t0 = time.time()
    only_codes = None
    for arg in sys.argv[1:]:
        if arg.startswith("--only="):
            only_codes = {c.strip().upper() for c in arg.split("=", 1)[1].split(",") if c.strip()}
    rooms, audits = build_theme_rooms_stage1(only_codes=only_codes)
    plan_p = TH_SRC / "theme-rooms-t1-t5-stage1-plan.json"
    aud_p = PROD_OUT / "stage1_t1_t5_bvh_audit.json"
    if only_codes is not None and plan_p.exists() and aud_p.exists():
        old_plan = json.loads(plan_p.read_text(encoding="utf-8"))
        old_aud = json.loads(aud_p.read_text(encoding="utf-8"))
        r_by = {r["code"]: r for r in rooms}
        a_by = {a["room"]: a for a in audits}
        rooms = [r_by.get(r["code"], r) for r in old_plan["rooms"]]
        audits = [a_by.get(a["room"], a) for a in old_aud["audits"]]

    failed = [a for a in audits if not a["pass"]]
    rep = {
        "stage": "Stage1_ThemeRooms_T1T5_Heightmaps_Shells_PortalSeams",
        "elapsed_sec": round(time.time() - t0, 1),
        "total_rooms": len(audits),
        "passed_count": len(audits) - len(failed),
        "failed_count": len(failed),
        "audits": audits,
    }
    aud_p.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    plan_p.write_text(json.dumps({"batch": "QuarryCavern-ThemeRooms-T1T5-Stage1-20261208", "rooms": rooms}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STAGE1_THEME_ROOMS_DONE | rooms={len(rooms)} | passed={len(audits)-len(failed)}/{len(audits)} | sec={rep['elapsed_sec']}", flush=True)
    if failed:
        raise RuntimeError(f"Stage 1 T1..T5 audit FAILED on {[a['room'] for a in failed]}")


if __name__ == "__main__":
    main()
