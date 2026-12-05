"""Blender 5.1 + Native OpenVDB + Real 2K Photoscanned Heightmap AAA Rebuild for
White Cliffs Quarry Cavern — All 8 Combat-Tuned Transition Small Rooms (M1..M8, V2).

Upgrades every single room M1..M8 to the exact AAA geological, architectural, grounding, and
prop-richness standard of R10 / R11 / R12:
  - 18 cm 3D OpenVDB closed double-sided karst shells (+92 cm solid jacket, 0 leaks, 0 backfaces,
    ±48 cm doorway throat overlap matching V2 OpenVDB curved tunnels!)
  - 15 cm high-density real 2K Quixel photoscanned random-seed heightmap terrains (macro=10.2cm,
    meso=2.2cm, raised rocky wall-base scree shoulders, exact 0.00cm socket weld + hidden -14.5cm
    downward overlap skirts + universal socket VCol -> ZERO floor layering!)
  - Archival 2K Hillshade Heightmap PNGs under F:/FPSGAMEData/ArtProduction/QuarryCavern/Heightmaps/
  - Bespoke grounded architecture per room (staggered scratched oak planks, buried stone plinths,
    iron straps, enclosed stair cheek walls, jagged terraced chasm cliffs, derailed ore carts,
    creosote rail sleepers, timber cribbing with ceiling lagging, industrial grizzly ore sluices,
    clean amphitheater stone ring with zero stray beams & zero neon pencil crystals!)
  - Rich grounded Quixel/Project mine prop HISM dressing (18-32 props per room strictly outside
    wide melee/dodge circulation lanes!)

Outputs under F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2/.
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
import sculpt_cavern_r12_kits as K12
import build_cavern_vdb_tunnels as VTUN

TR_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms")
V2_SRC = TR_SRC / "RoomsV2"
V2_SRC.mkdir(parents=True, exist_ok=True)
PROD_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms")
PROD_OUT.mkdir(parents=True, exist_ok=True)
HM_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Heightmaps")
HM_OUT.mkdir(parents=True, exist_ok=True)

VOXEL_CM = 18.0
OUTER_THICK = 92.0
PORTAL_HW = 204.0
PORTAL_H  = 390.0

QUIXEL_PROPS = dict(VTUN.QUIXEL_PROPS)
QUIXEL_PROPS.update({
    "ore_cart":     ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_MineOreCart", ""),
    "shoring_prop": ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/SM_CAV_R10_TimberShoringProp", ""),
    "ladder":       ("/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_ladder_ukimedmaw/ukimedmaw_tier_2/StaticMeshes/SM_ukimedmaw_tier_2",
                     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_Ladder"),
    "pulley":       ("/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_double_pulley_vcejeaq/vcejeaq_tier_2/StaticMeshes/SM_vcejeaq_tier_2", ""),
    "hammer":       ("/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_iron_hammer_ubilcc2iw/SM_ubilcc2iw_tier_2/StaticMeshes/SM_SM_ubilcc2iw_tier_2", ""),
    "offcut_crib":  ("/Game/WorldGeneration/TemperateHills/VillageCarpenter/YardDetail/SM_CarpenterOffcutCrib",
                     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank"),
    "ashlar_stack": ("/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_AshlarStackB", ""),
    "gravel_screen":("/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_GravelScreen", ""),
})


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


def make_portal_sdf(x, y, z, p0, p1, z0, z1):
    return VDB.sdf_arched_tunnel(x, y, z, [
        (p0[0], p0[1], z0, PORTAL_HW, PORTAL_H),
        (p1[0], p1[1], z1, PORTAL_HW, PORTAL_H),
    ])


# =============================================================================
# 1) OPENVDB ROOM SHELL EXTRACTOR V2 (18cm voxel, ±48cm throat overlap, 0 backfaces!)
# =============================================================================
def extract_room_vdb_shell_v2(name: str, fbx_path: Path, bounds_xyz, sdf_eval_fn, floor_z_fn,
                              exit_pt, exit_yaw_deg: float, seed: int):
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
        n_mac = VDB.value_noise3(xx * 0.0025 + seed * 0.37, yy * 0.0025 - seed * 0.21, zz * 0.0038 + 1.3)
        n_mid = VDB.value_noise3(xx * 0.0072 - seed * 0.19, yy * 0.0072 + 4.1, zz * 0.0098 - 2.7)
        strata = np.sin(zz * 0.034 + n_mac * 3.4 + (xx + yy) * 0.0019)
        crag = (1.0 - np.abs(n_mid * 2.0 - 1.0)) * 2.0 - 1.0
        disp = 24.0 * strata + 22.0 * (n_mac - 0.5) + 15.0 * crag
        d_ent = np.sqrt(xx * xx + yy * yy)
        d_ext = np.sqrt((xx - exit_pt[0]) ** 2 + (yy - exit_pt[1]) ** 2)
        m_prot = np_ss(185.0, 380.0, np.minimum(d_ent, d_ext))
        sdf_vol[ix, :, :] = d + disp * m_prot

    def run_vdb_iso(iso_val: float, invert_winding: bool):
        # CRITICAL: background=+1000.0 (solid bedrock outside grid) prevents OpenVDB from generating
        # a giant outer bounding-box shell on positive OUTER_THICK isovalues!
        grid = vdb.FloatGrid(1000.0)
        grid.copyFromArray(sdf_vol)
        pts_i, tris_a, quads_a = grid.convertToPolygons(isovalue=iso_val, adaptivity=0.015)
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

    er = math.radians(exit_yaw_deg)
    edx, edy = math.cos(er), math.sin(er)

    def clip_portals(pts_arr, tris_arr, is_outer=False):
        vx = pts_arr[tris_arr, 0]
        vy = pts_arr[tris_arr, 1]
        vz = pts_arr[tris_arr, 2]
        # Keep in_pts solid below z=-56cm so sunken rooms (M5/M8) never punch through under-portal bedrock!
        z_lo = -152.0 if is_outer else -56.0
        z_hi = 540.0 if is_outer else 435.0
        y_hw = 380.0 if is_outer else 245.0
        bad_in = ((vx < -40.0) & (np.abs(vy) < y_hw) & (vz > z_lo) & (vz < z_hi)).any(axis=1)
        v_ex_fwd = (vx - exit_pt[0]) * edx + (vy - exit_pt[1]) * edy
        v_ex_lat = -(vx - exit_pt[0]) * edy + (vy - exit_pt[1]) * edx
        bad_out = ((v_ex_fwd > 40.0) & (np.abs(v_ex_lat) < y_hw) & (vz > exit_pt[2] + z_lo) & (vz < exit_pt[2] + z_hi)).any(axis=1)
        keep = ~(bad_in | bad_out)
        t_keep = tris_arr[keep]
        u_idx, inv = np.unique(t_keep.ravel(), return_inverse=True)
        return pts_arr[u_idx], inv.reshape(-1, 3)

    in_pts, in_tris = clip_portals(in_pts, in_tris, is_outer=False)
    out_pts, out_tris = clip_portals(out_pts, out_tris, is_outer=True)

    fz_in = np.array([floor_z_fn(float(p[0]), float(p[1])) for p in in_pts], dtype=np.float32)
    h_ab = np.maximum(0.0, in_pts[:, 2] - fz_in)
    vc_r = 1.0 - np_ss(0.0, 145.0, h_ab)
    n_c = VDB.value_noise3(in_pts[:, 0] * 0.008 + seed, in_pts[:, 1] * 0.008, in_pts[:, 2] * 0.010)
    vc_g = np.clip(0.42 + 0.54 * n_c, 0.25, 0.98)
    vc_b = np.clip(np_ss(0.55, 0.92, n_c), 0.0, 1.0)
    vc_a = np.ones_like(vc_r)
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


# =============================================================================
# 2) TRUE 2K HEIGHTMAP ROOM TERRAIN V2 (15cm grid, scree wall shoulders, -14.5cm socket skirt!)
# =============================================================================
def build_room_terrain_v2(code: str, name: str, fbx_path: Path, x0: float, x1: float, y0: float, y1: float,
                          eval_fn, exit_pt, exit_yaw_deg: float, sdf_eval_fn, seed: int,
                          macro_cm=10.2, meso_cm=2.2, fine_cm=0.44, cell_cm=15.0, calm_mask_fn=None):
    """Builds a dramatic 2K photoscanned random-seed heightmap terrain (15 cm grid) matching R11/R12:
      - Automatic raised rocky wall-base scree shoulders where OpenVDB wall nears the floor!
      - Exact Z=0.00 cm / exit_z weld at both sockets with hidden -14.5 cm downward overlap skirts!
      - Universal socket vertex color (0.76, 0.28, 0.26, 0.32) -> ZERO room-tunnel seam layering!
      - Saves archival Hillshade PNG to Heightmaps/{code}_Terrain_Hillshade.png!
    """
    nx = max(68, int(round((x1 - x0) / cell_cm)))
    ny = max(68, int(round((y1 - y0) / cell_cm)))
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
    # Signed outward projection past Entry (x < 0) and Exit (ex_fwd > 0)
    past_in  = np.where(np.abs(yy) < 280.0, np.maximum(0.0, -xx), 0.0)
    ex_fwd   = (xx - exit_pt[0]) * edx + (yy - exit_pt[1]) * edy
    ex_lat   = -(xx - exit_pt[0]) * edy + (yy - exit_pt[1]) * edx
    past_out = np.where(np.abs(ex_lat) < 280.0, np.maximum(0.0, ex_fwd), 0.0)
    past_amt = np.maximum(past_in, past_out)
    skirt_dip = -14.5 * np_ss(2.0, 52.0, past_amt)

    d_in  = np.hypot(xx, yy)
    d_out = np.hypot(xx - exit_pt[0], yy - exit_pt[1])
    d_sock = np.minimum(d_in, d_out)
    sock_calm = np_ss(100.0, 270.0, d_sock)

    # Probe OpenVDB rock wall distance at Z = zb + 110 cm -> automatic rocky scree bank along ALL walls!
    d_wall = sdf_eval_fn(xx, yy, zb + 110.0)  # negative inside room, 0 at wall, positive in solid rock!
    calm_m = np.clip(calm_mask_fn(xx, yy), 0.0, 1.0) if calm_mask_fn is not None else np.zeros_like(xx)
    scree_m = np_ss(-155.0, 45.0, d_wall) * sock_calm * (1.0 - calm_m)

    rubble_bias = np.clip(0.32 + 0.56 * scree_m, 0.28, 0.94)
    rel = HMD.evaluate_world_height_relief_grid(
        xx + seed * 379.0, yy - seed * 251.0,
        amp_scale=0.94 * sock_calm * (1.0 - 0.88 * calm_m), rubble_bias=rubble_bias,
        macro_cm=macro_cm, meso_cm=meso_cm, fine_cm=fine_cm,
    )
    scree_h = (14.0 + 22.0 * rel["ridge01"] + 8.0 * rel["rubble01"]) * scree_m
    zf = zb + rel["dz_cm"] + scree_h + skirt_dip

    # Pin exact doorway throat line (within 46 cm of socket plane, inside room!) to exact 0.00 cm / exit_z!
    pin_in  = (1.0 - np_ss(0.0, 46.0, np.abs(xx))) * (1.0 - np_ss(175.0, 225.0, np.abs(yy))) * (past_in <= 1.0)
    pin_out = (1.0 - np_ss(0.0, 46.0, np.abs(ex_fwd))) * (1.0 - np_ss(175.0, 225.0, np.abs(ex_lat))) * (past_out <= 1.0)
    zf = zf * (1.0 - pin_in)  + 0.0        * pin_in
    zf = zf * (1.0 - pin_out) + exit_pt[2] * pin_out

    # Modulate 4-channel geological vertex colors with heightmap ridge/pocket/scree signals + match socket baseline!
    edge_blend = np_ss(40.0, 195.0, d_sock)
    vr = np.clip(vc[:, :, 0] - 0.34 * scree_m - 0.14 * rel["ridge01"], 0.24, 0.92)
    vg = np.clip(vc[:, :, 1] + 0.26 * rel["rubble01"] + 0.16 * scree_m, 0.14, 0.85)
    vb = np.clip(vc[:, :, 2] + 0.32 * rel["pocket01"] + 0.18 * scree_m, 0.16, 0.96)
    va = np.clip(vc[:, :, 3] + 0.56 * scree_m + 0.20 * rel["ridge01"], 0.20, 0.96)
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
    v_ij = {}
    for iy in range(ny + 1):
        for ix in range(nx + 1):
            v_ij[vgrid[iy][ix]] = (iy, ix)
    for f in bm.faces:
        for lp in f.loops:
            iy, ix = v_ij[lp.vert]
            lp[uv_lay].uv = (float(xs[ix]) / 400.0, float(ys[iy]) / 400.0)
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
    mn = [round(min(v[k] for v in ue_v), 2) for k in range(3)]
    mx = [round(max(v[k] for v in ue_v), 2) for k in range(3)]
    meta = {"name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "tris": len(ue_t)}
    bvh = BVHTree.FromPolygons(ue_v, ue_t)
    return meta, bvh


def make_sampler(terr_bvh: BVHTree, in_bvh: BVHTree):
    def sample_floor(x: float, y: float, z_hint: float = 0.0) -> float:
        hp, _, _, _ = terr_bvh.ray_cast(Vector((x, y, z_hint + 320.0)), Vector((0.0, 0.0, -1.0)), 900.0)
        return float(hp.z) if hp is not None else z_hint

    def sample_ceil(x: float, y: float, z_from: float = 0.0) -> float:
        hc, _, _, _ = in_bvh.ray_cast(Vector((x, y, z_from + 120.0)), Vector((0.0, 0.0, 1.0)), 1800.0)
        return float(hc.z) if hc is not None else (z_from + 600.0)

    return sample_floor, sample_ceil


def add_flat_plane_fbx(name: str, fbx_path: Path, cx: float, cy: float, z: float, sx: float, sy: float, mat_slot: str):
    bm = bmesh.new()
    hx, hy = sx * 0.5, sy * 0.5
    vs = [
        bm.verts.new(((cx - hx) * 0.01, -(cy - hy) * 0.01, z * 0.01)),
        bm.verts.new(((cx + hx) * 0.01, -(cy - hy) * 0.01, z * 0.01)),
        bm.verts.new(((cx + hx) * 0.01, -(cy + hy) * 0.01, z * 0.01)),
        bm.verts.new(((cx - hx) * 0.01, -(cy + hy) * 0.01, z * 0.01)),
    ]
    f = bm.faces.new(tuple(vs)); f.smooth = True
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
    return {"name": name, "fbx": str(fbx_path), "min_cm": [round(cx - hx, 2), round(cy - hy, 2), round(z, 2)],
            "max_cm": [round(cx + hx, 2), round(cy + hy, 2), round(z, 2)], "tris": 2}


def audit_room_v2(code: str, shell_bvh: BVHTree, in_bvh: BVHTree, terr_bvh: BVHTree, kit_bvh: BVHTree,
                  exit_pt, exit_yaw_deg: float, audit_pts):
    er = math.radians(exit_yaw_deg)
    edx, edy = math.cos(er), math.sin(er)
    open_leaks = 0
    bf_hits = 0
    min_hr = 9999.0
    for (vx, vy, vz) in audit_pts:
        hp_f, _ = R8.bvh_ray_down(terr_bvh, vx, vy, start_z=vz + 140.0)
        hp_k, _ = R8.bvh_ray_down(kit_bvh,  vx, vy, start_z=vz + 140.0)
        fz = max([h.z for h in (hp_f, hp_k) if h is not None] or [vz - 160.0])
        hc, hn, _, _ = in_bvh.ray_cast(Vector((vx, vy, fz + 80.0)), Vector((0.0, 0.0, 1.0)), 2200.0)
        if hc is not None:
            min_hr = min(min_hr, hc.z - fz)
            if hn.z > 0.05:
                bf_hits += 1
        orig = Vector((vx, vy, fz + 165.0))
        for el_d in (-18, 0, 18, 42, 70):
            el = math.radians(el_d)
            cel, sel = math.cos(el), math.sin(el)
            for az_d in range(0, 360, 15):
                az = math.radians(az_d)
                rdir = Vector((cel * math.cos(az), cel * math.sin(az), sel)).normalized()
                if rdir.x < -0.04:
                    t_e = (-24.0 - orig.x) / rdir.x
                    if t_e > 0.0:
                        pe = orig + rdir * t_e
                        if abs(pe.y) < 236.0 and -58.0 <= pe.z <= 426.0:
                            continue
                denom = rdir.x * edx + rdir.y * edy
                if denom > 0.04:
                    t_o = ((exit_pt[0] + 24.0 * edx - orig.x) * edx + (exit_pt[1] + 24.0 * edy - orig.y) * edy) / denom
                    if t_o > 0.0:
                        po = orig + rdir * t_o
                        lat = -(po.x - exit_pt[0]) * edy + (po.y - exit_pt[1]) * edx
                        if abs(lat) < 236.0 and (exit_pt[2] - 58.0) <= po.z <= (exit_pt[2] + 426.0):
                            continue
                hp, _, _, _ = shell_bvh.ray_cast(orig, rdir, 4400.0)
                if hp is None:
                    hp, _, _, _ = terr_bvh.ray_cast(orig, rdir, 4400.0)
                if hp is None:
                    open_leaks += 1

    he, _ = R8.bvh_ray_down(terr_bvh, 8.0, 0.0, start_z=200.0)
    ho, _ = R8.bvh_ray_down(terr_bvh, exit_pt[0] - edx * 8.0, exit_pt[1] - edy * 8.0, start_z=exit_pt[2] + 200.0)
    e_err = abs(he.z - 0.0) if he else 999.0
    o_err = abs(ho.z - exit_pt[2]) if ho else 999.0
    return {
        "room": code, "open_leaks": open_leaks, "backface_hits": bf_hits,
        "min_headroom_cm": round(min_hr, 1), "entry_z_err_cm": round(e_err, 2), "exit_z_err_cm": round(o_err, 2),
        "pass": (open_leaks == 0 and bf_hits == 0 and min_hr >= 330.0 and e_err <= 1.5 and o_err <= 1.5),
    }


PROP_CLEAR_RADII = {
    "barrel": 36.0, "crate_a": 40.0, "crate_b": 42.0, "bucket": 24.0, "rope": 24.0,
    "pickaxe": 42.0, "shovel": 40.0, "hammer": 22.0, "sack": 30.0, "log_pile": 56.0,
    "ore_cart": 88.0, "ashlar_stack": 68.0, "gravel_screen": 64.0, "shoring_prop": 36.0,
}


def make_hism_builder(sample_floor, kit_bvh: BVHTree = None):
    groups: dict[str, list] = {}
    placed_ground: list[tuple[str, float, float, float, float]] = []

    def sample_surf(px: float, py: float) -> float:
        fz = sample_floor(px, py)
        if kit_bvh is not None:
            hk, _, _, _ = kit_bvh.ray_cast(Vector((px, py, fz + 65.0)), Vector((0.0, 0.0, -1.0)), 140.0)
            if hk is not None and hk.z > fz:
                return float(hk.z)
        return fz

    def add(pkey: str, x: float, y: float, yaw: float, scale: float = 1.0, z_off: float = -2.0,
            z_override=None, pitch: float = 0.0, roll: float = 0.0):
        # Multi-point surface-aware placement for flat lying tools (pickaxe / shovel / hammer):
        # Probes 9 points across the full 88cm footprint against BOTH terrain AND kit meshes so
        # NO handle or pickaxe head can EVER sink into undulating floor bumps or clip rails!
        if pkey == "pickaxe" and abs(pitch) < 1.0 and abs(roll) < 1.0:
            pitch = 0.0
            roll = 90.0
            if z_override is None:
                pts = [(x, y)]
                for rad_p in (40.0 * scale, 82.0 * scale):
                    for a_d in (0.0, 90.0, 180.0, 270.0):
                        ar = math.radians(yaw + a_d)
                        pts.append((x + rad_p * math.cos(ar), y + rad_p * math.sin(ar)))
                zs = [sample_surf(px, py) for px, py in pts]
                z = max(zs) + 4.4 * scale
            else:
                z = float(z_override)
        elif pkey == "shovel" and abs(pitch) < 1.0 and abs(roll) < 1.0:
            pitch = 88.0
            roll = 14.0
            if z_override is None:
                pts = [(x, y)]
                for rad_p in (36.0 * scale, 72.0 * scale):
                    for a_d in (0.0, 90.0, 180.0, 270.0):
                        ar = math.radians(yaw + a_d)
                        pts.append((x + rad_p * math.cos(ar), y + rad_p * math.sin(ar)))
                zs = [sample_surf(px, py) for px, py in pts]
                z = max(zs) + 4.2 * scale
            else:
                z = float(z_override)
        else:
            z = (sample_floor(x, y) + z_off) if z_override is None else float(z_override)

        if pkey in PROP_CLEAR_RADII:
            placed_ground.append((pkey, x, y, z, PROP_CLEAR_RADII[pkey] * scale))

        groups.setdefault(pkey, []).append({
            "loc": [round(x, 2), round(y, 2), round(z, 2)],
            "rot_pyr": [round(pitch, 2), round(yaw, 2), round(roll, 2)],
            "scale": [round(scale, 3), round(scale, 3), round(scale, 3)],
        })

    def finalize(room_code: str = "?"):
        # Automated prop-to-prop overlap guard: fails build immediately if any two ground props clip!
        for i in range(len(placed_ground)):
            k1, x1, y1, z1, r1 = placed_ground[i]
            for j in range(i + 1, len(placed_ground)):
                k2, x2, y2, z2, r2 = placed_ground[j]
                if abs(z1 - z2) > 95.0:
                    continue
                d = math.hypot(x2 - x1, y2 - y1)
                min_d = (r1 + r2) * 0.90
                if d < min_d:
                    raise RuntimeError(
                        f"[{room_code}] Prop overlap detected: {k1}@({x1:.1f},{y1:.1f}) vs {k2}@({x2:.1f},{y2:.1f}) "
                        f"dist={d:.1f}cm < min_clear={min_d:.1f}cm!"
                    )
        out = []
        solid_keys = {
            "ore_cart", "barrel", "crate_a", "crate_b", "log_pile", "shoring_prop",
            "ashlar_stack", "offcut_crib", "gravel_screen", "pickaxe", "shovel",
            "stalagmite_sm", "stalagmite_cl",
        }
        for pkey, insts in groups.items():
            mpath, mmat = QUIXEL_PROPS[pkey]
            out.append({
                "mesh": mpath,
                "mat_overrides": [mmat] if mmat else [],
                "solid": (pkey in solid_keys),
                "cast_shadow": (pkey in ("ore_cart", "stalagmite_sm", "stalagmite_cl")),
                "instances": insts,
            })
        return out

    return add, finalize


def add_scree_cluster(bm, cx: float, cy: float, sample_floor, rng: random.Random, seed_base: int, count: int = 4, r_min=18.0, r_max=65.0):
    for i in range(count):
        ang = rng.uniform(0.0, math.tau)
        rad = rng.uniform(r_min, r_max)
        bx, by = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
        bz = sample_floor(bx, by) + rng.uniform(-2.0, 6.0)
        VTUN.add_rounded_boulder_ue(
            bm, (bx, by, bz),
            (rng.uniform(18.0, 32.0), rng.uniform(15.0, 28.0), rng.uniform(11.0, 20.0)),
            seed_base + i * 17, mat_idx=0,
        )


def add_r8_stalactites_hism(add_h, pts, sample_floor, sample_ceil, rng: random.Random, min_clear=295.0, allow_hero=False):
    """Places unified flared-root M_CAV_VDB_TriplanarKarst stalactites using 5-point ceiling slope probing
    so wide rock-apron bases bury 100% seamlessly into curved OpenVDB ceilings (ZERO cut-top edges or color seam!)."""
    for idx, (sx, sy) in enumerate(pts):
        fz = sample_floor(sx, sy)
        pr_r = 52.0
        cz0  = sample_ceil(sx, sy, fz)
        czxp = sample_ceil(sx + pr_r, sy, fz)
        czxm = sample_ceil(sx - pr_r, sy, fz)
        czyp = sample_ceil(sx, sy + pr_r, fz)
        czym = sample_ceil(sx, sy - pr_r, fz)
        cz_5 = (cz0, czxp, czxm, czyp, czym)
        if (max(cz_5) - min(cz_5)) > 108.0:
            continue  # Skip steep vertical walls where flared canopy would overhang
        cz_seat = min(cz_5) + 16.0
        avail = cz_seat - (fz + min_clear)
        if avail < 58.0:
            continue
        yaw = rng.uniform(-180.0, 180.0)
        p_t = clamp(math.degrees(math.atan2(czxp - czxm, 2.0 * pr_r)) * 0.25, -8.0, 8.0)
        r_t = clamp(math.degrees(math.atan2(czyp - czym, 2.0 * pr_r)) * 0.25, -8.0, 8.0)
        if allow_hero and avail >= 235.0 and (idx % 4 == 0):
            sc = clamp(avail / 245.0, 0.78, 1.15)
            add_h("stal_hero", sx, sy, yaw, sc, z_override=cz_seat, pitch=p_t, roll=r_t)
        elif avail >= 185.0 and (idx % 3 == 0):
            sc = clamp(avail / 215.0, 0.72, 1.02)
            add_h("stal_curtain", sx, sy, yaw, sc, z_override=cz_seat, pitch=p_t, roll=r_t)
        elif avail >= 120.0:
            sc = clamp(avail / 155.0, 0.65, 0.96)
            add_h("stal_med", sx, sy, yaw, sc, z_override=cz_seat, pitch=p_t, roll=r_t)
        else:
            sc = clamp(avail / 100.0, 0.62, 0.92)
            add_h("stal_drip", sx, sy, yaw, sc, z_override=cz_seat, pitch=p_t, roll=r_t)


# =============================================================================
# 3) BUILD ALL 8 AAA COMBAT-TUNED SMALL ROOMS (M1 .. M8)
# =============================================================================
def build_all_8_rooms_v2():
    rooms, audits = [], []

    def export_kit(bm, code: str, mats: list[str], sample_floor):
        fbx = V2_SRC / f"SM_CAV_T_{code}_Kit.fbx"
        meta, (uv, ut) = K12.export_r12_kit(bm, f"SM_CAV_T_{code}_Kit", fbx, mats, floor_z_fn=lambda x, y: sample_floor(x, y))
        return meta, BVHTree.FromPolygons(uv, ut)

    # =========================================================================
    # M1: 环形矿柱采空室 (Ring Pillar Chamber — 185m2, H=7.6m)
    # =========================================================================
    ex1 = (1960.0, 0.0, 0.0)
    def sdf_m1(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 980.0, 0.0, -45.0, 790.0, 910.0, 910.0, 820.0, 820.0, 2.2)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1700.0, 0.0), (2160.0, 0.0), 0.0, 0.0)
        d_a1 = VDB.sdf_chamber_dome(x, y, z, 980.0, -790.0, -25.0, 440.0, 290.0, 290.0, 240.0, 240.0, 2.2)
        d_a2 = VDB.sdf_chamber_dome(x, y, z, 980.0,  790.0, -25.0, 440.0, 290.0, 290.0, 240.0, 240.0, 2.2)
        return VDB.smin_poly(VDB.smin_poly(d_main, np.minimum(d_in, d_out), 110.0), np.minimum(d_a1, d_a2), 95.0)

    def fl_m1(x, y):
        r = math.hypot(x - 980.0, y)
        berm = (1.0 - smoothstep(215.0, 340.0, r)) * 14.0
        track = -4.5 * math.exp(-((r - 455.0) / 110.0) ** 2)
        return berm + track, (0.78, 0.24 + 0.35 * (1.0 - smoothstep(230.0, 380.0, r)), 0.26, 0.30)

    s1, sb1, in1 = extract_room_vdb_shell_v2("SM_CAV_T_M1_Shell", V2_SRC / "SM_CAV_T_M1_Shell.fbx",
                                             ((-360, 2380), (-1320, 1320), (-320, 1080)), sdf_m1, lambda x, y: fl_m1(x, y)[0], ex1, 0.0, 101)
    t1, tb1 = build_room_terrain_v2("M1", "SM_CAV_T_M1_Terrain", V2_SRC / "SM_CAV_T_M1_Terrain.fbx",
                                    -120, 2080, -1080, 1080, fl_m1, ex1, 0.0, sdf_m1, 101)
    sf1, sc1 = make_sampler(tb1, in1)
    rng1 = random.Random(1011)
    bm = bmesh.new()
    # Hero Central Octagonal Stone-and-Oak-Cribbed Pillar with Stepped Plinth, Struts & Chains!
    cz_ctr = sc1(980.0, 0.0, 0.0)
    K12.add_oct_prism_ue(bm, 980.0, 0.0, -90.0, 36.0, 256.0, 240.0, segs=8, mat_idx=0)
    K12.add_oct_prism_ue(bm, 980.0, 0.0, 30.0, 74.0, 230.0, 218.0, segs=8, mat_idx=0)
    K12.add_oct_prism_ue(bm, 980.0, 0.0, 68.0, cz_ctr + 45.0, 204.0, 186.0, segs=8, mat_idx=0)
    for ci in range(8):
        a = math.radians(22.5 + ci * 45.0)
        K12.add_beam_ue(bm, (980.0 + 206.0 * math.cos(a), 206.0 * math.sin(a), 54.0),
                        (980.0 + 188.0 * math.cos(a), 188.0 * math.sin(a), cz_ctr + 20.0), 24.0, 24.0, mat_idx=1, bevel_cm=0.7)
    for hz in (145.0, 295.0, 445.0, 595.0):
        if hz < cz_ctr - 40.0:
            for ci in range(8):
                a0, a1 = math.radians(22.5 + ci * 45.0), math.radians(22.5 + (ci + 1) * 45.0)
                K12.add_beam_ue(bm, (980.0 + 216.0 * math.cos(a0), 216.0 * math.sin(a0), hz),
                                (980.0 + 216.0 * math.cos(a1), 216.0 * math.sin(a1), hz), 11.0, 17.0, mat_idx=3, bevel_cm=0.3)
    # 8 Heavy Overhead Struts wedged cleanly into the real VDB roof + 4 Hanging Iron Chains!
    for ci in range(8):
        a = math.radians(ci * 45.0)
        ox, oy = 980.0 + 475.0 * math.cos(a), 475.0 * math.sin(a)
        cz_o = sc1(ox, oy, 0.0)
        K12.add_beam_ue(bm, (980.0 + 186.0 * math.cos(a), 186.0 * math.sin(a), min(480.0, cz_ctr - 220.0)),
                        (ox, oy, cz_o + 22.0), 24.0, 24.0, mat_idx=1, bevel_cm=0.6)
        if ci % 2 == 1:
            K12.add_chain_span(bm, (ox, oy, cz_o + 15.0), (ox, oy, max(280.0, cz_o - 165.0)), link_r=4.0, segs=6, mat_idx=3, sag_cm=0.0)
    # Scree talus grounding boulders around central pillar plinth!
    add_scree_cluster(bm, 980.0, 0.0, sf1, rng1, 1100, count=10, r_min=245.0, r_max=290.0)
    # Flush circular dressed-stone ring & radial sleepers following exact 2K heightmap Z!
    for k in range(28):
        a0, a1 = math.tau * k / 28.0, math.tau * (k + 1) / 28.0
        p0x, p0y = 980.0 + 455.0 * math.cos(a0), 455.0 * math.sin(a0)
        p1x, p1y = 980.0 + 455.0 * math.cos(a1), 455.0 * math.sin(a1)
        z0, z1 = sf1(p0x, p0y) + 1.2, sf1(p1x, p1y) + 1.2
        K12.add_beam_ue(bm, (p0x, p0y, z0), (p1x, p1y, z1), 32.0, 12.0, mat_idx=0, bevel_cm=0.9)
    # Authentic Framed Miner Supply Alcoves (+/-Y) with stone shoes, crown beams, lagging & shelf!
    for sy in (-1.0, 1.0):
        ay = sy * 825.0
        cz_a = sc1(980.0, sy * 740.0, 0.0)
        h_al = min(cz_a - 15.0, 355.0)
        for sx in (-165.0, 165.0):
            fz_p = sf1(980.0 + sx, ay)
            K12.add_box_ue(bm, (980.0 + sx, ay, fz_p - 6.0), (44.0, 44.0, 56.0), mat_idx=0, bevel_cm=1.6)
            K12.add_beam_ue(bm, (980.0 + sx, ay, fz_p + 14.0), (980.0 + sx, ay, h_al), 24.0, 24.0, mat_idx=1, bevel_cm=0.6)
            K12.add_box_ue(bm, (980.0 + sx, ay, fz_p + 20.0), (30.0, 30.0, 11.0), mat_idx=3, bevel_cm=0.3)
        K12.add_beam_ue(bm, (980.0 - 185.0, ay, h_al + 6.0), (980.0 + 185.0, ay, h_al + 6.0), 26.0, 28.0, mat_idx=1, bevel_cm=0.6)
        K12.add_box_ue(bm, (980.0, sy * 855.0, sf1(980.0, sy * 840.0) + 108.0), (310.0, 54.0, 12.0), mat_idx=2, bevel_cm=0.4)
    k1, kb1 = export_kit(bm, "M1", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], sf1)
    add_h1, fin_h1 = make_hism_builder(sf1, kb1)
    add_r8_stalactites_hism(add_h1, [(520, -480), (540, 480), (1420, -480), (1440, 480), (760, -610), (1200, 610), (760, 610), (1200, -610)], sf1, sc1, rng1)
    for ang_d in range(25, 360, 45):
        ar = math.radians(ang_d)
        add_h1("rubble_a" if ang_d % 90 < 45 else "rubble_b", 980.0 + 735.0 * math.cos(ar), 695.0 * math.sin(ar), rng1.uniform(-180, 180), rng1.uniform(0.65, 1.05), -6.0)
    # Alcove miner supply dressing (+Y & -Y) + pillar-foot tools (generous clearance, 0 overlaps!)
    add_h1("log_pile", 915.0, -825.0, 4.0, 0.78); add_h1("barrel", 1075.0, -795.0, 25.0, 0.98)
    add_h1("crate_a", 1110.0, -895.0, -14.0, 0.92); add_h1("pickaxe", 995.0, -715.0, 42.0, 1.05)
    add_h1("crate_b", 915.0, 825.0, 12.0, 0.95); add_h1("barrel", 1065.0, 845.0, -35.0, 1.0)
    add_h1("sack", 995.0, 755.0, 60.0, 0.96); add_h1("rope", 825.0, 745.0, 18.0, 0.95)
    add_h1("ladder", 1125.0, 770.0, -168.0, 0.92, -4.0, pitch=14.0)
    add_h1("bucket", 980.0 + 295.0, 95.0, 22.0, 0.95); add_h1("shovel", 980.0 - 295.0, -95.0, -35.0, 1.0)
    add_h1("stone_rub", 680.0, -580.0, 15.0, 0.95); add_h1("stone_rub", 1290.0, 560.0, 120.0, 0.92)
    audits.append(audit_room_v2("M1", sb1, in1, tb1, kb1, ex1, 0.0, [(450, 0, 0), (980, -480, 0), (980, 480, 0), (1500, 0, 0)]))
    rooms.append({
        "id": "M1_RingPillarChamber", "code": "M1", "name": "环形矿柱采空室", "tier": "standard", "area_m2": 185,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex1), "yaw": 0.0},
        "bounds_min": s1["min_cm"], "bounds_max": s1["max_cm"],
        "meshes": [{"key": "shell", "meta": s1, "solid": True}, {"key": "terrain", "meta": t1, "solid": True}, {"key": "kit", "meta": k1, "solid": True}],
        "his_instances": fin_h1("M1"),
        "lights": [
            {"loc": [560.0,    0.0, 290.0], "intensity": 20.5, "radius": 1520.0, "falloff_exp": 6.1, "rgb": [204, 176, 142]},
            {"loc": [980.0, -510.0, 310.0], "intensity": 21.5, "radius": 1580.0, "falloff_exp": 6.1, "rgb": [154, 182, 212]},
            {"loc": [980.0,  510.0, 310.0], "intensity": 21.5, "radius": 1580.0, "falloff_exp": 6.1, "rgb": [206, 176, 142]},
            {"loc": [1460.0,   0.0, 290.0], "intensity": 19.5, "radius": 1480.0, "falloff_exp": 6.2, "rgb": [152, 178, 208]},
        ],
        "event_prop_yaw_deg": -155.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1900.0, 0.0, 0.0],
            "E_Center": [980.0, -480.0, 0.0], "E_EventProp": [980.0, 490.0, 0.0], "E_EventPropLookAt": [798.74, 405.48, 0.0],
            "E_FlankA": [980.0, 520.0, 0.0], "E_FlankB": [1460.0, -340.0, 0.0],
            "E_High": [980.0, 740.0, 110.0], "E_SpawnA": [1420.0, 380.0, 0.0], "E_SpawnB": [1420.0, -380.0, 0.0], "E_SpawnC": [620.0, 480.0, 0.0],
        },
    })

    # =========================================================================
    # M2: 弧形坍塌矿道岔口 (Collapsed Y-Switch — 148m2, H=5.8m, +45 deg Bend!)
    # =========================================================================
    ex2 = (1560.0, 820.0, 0.0); eyaw2 = 45.0
    def sdf_m2(x, y, z):
        d_hub  = VDB.sdf_chamber_dome(x, y, z, 860.0, 120.0, -45.0, 610.0, 730.0, 750.0, 630.0, 650.0, 2.2)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (420.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1120.0, 380.0), (1740.0, 1000.0), 0.0, 0.0)
        d_spur = VDB.sdf_arched_tunnel(x, y, z, [(820.0, -60.0, 0.0, 248.0, 420.0), (1410.0, -600.0, 0.0, 248.0, 400.0)])
        return VDB.smin_poly(VDB.smin_poly(d_hub, np.minimum(d_in, d_out), 110.0), d_spur, 110.0)

    def fl_m2(x, y):
        dc = math.hypot(x - 1290.0, y - (-500.0))
        mnd = (1.0 - smoothstep(110.0, 340.0, dc)) * 42.0
        return mnd, (0.74, 0.42, 0.25, 0.36 + 0.48 * (1.0 - smoothstep(140.0, 360.0, dc)))

    s2, sb2, in2 = extract_room_vdb_shell_v2("SM_CAV_T_M2_Shell", V2_SRC / "SM_CAV_T_M2_Shell.fbx",
                                             ((-360, 2080), (-1100, 1380), (-320, 900)), sdf_m2, lambda x, y: fl_m2(x, y)[0], ex2, eyaw2, 102)
    t2, tb2 = build_room_terrain_v2("M2", "SM_CAV_T_M2_Terrain", V2_SRC / "SM_CAV_T_M2_Terrain.fbx",
                                    -120, 1800, -880, 1140, fl_m2, ex2, eyaw2, sdf_m2, 102)
    sf2, sc2 = make_sampler(tb2, in2)
    rng2 = random.Random(1022)
    bm = bmesh.new()
    # Curving main narrow-gauge rail + FULL creosote sleepers conforming to exact 2K heightmap Z!
    pts_main = []
    for k in range(29):
        t = k / 28.0; u = 1.0 - t
        p0, p1, p2, p3 = Vector((60, 0, 0)), Vector((680, 0, 0)), Vector((1120, 360, 0)), Vector((1500, 760, 0))
        pts_main.append((u**3)*p0 + 3*(u**2)*t*p1 + 3*u*(t**2)*p2 + (t**3)*p3)
    for k in range(len(pts_main) - 1):
        pa, pb = pts_main[k], pts_main[k + 1]
        dv = (pb - pa).normalized(); lat = Vector((-dv.y, dv.x, 0.0))
        for sr in (-46.0, 46.0):
            ax, ay = pa.x + lat.x * sr, pa.y + lat.y * sr
            bx, by = pb.x + lat.x * sr, pb.y + lat.y * sr
            K12.add_beam_ue(bm, (ax, ay, sf2(ax, ay) + 5.2), (bx, by, sf2(bx, by) + 5.2), 4.8, 5.2, mat_idx=3, bevel_cm=0.2)
        smx, smy = 0.5 * (pa.x + pb.x), 0.5 * (pa.y + pb.y)
        z_sl_l = sf2(smx - lat.x * 74.0, smy - lat.y * 74.0)
        z_sl_r = sf2(smx + lat.x * 74.0, smy + lat.y * 74.0)
        z_sl_c = sf2(smx, smy)
        z_sl_m = min(z_sl_l, z_sl_r, z_sl_c) + 0.6
        K12.add_beam_ue(bm, (smx - lat.x * 78.0, smy - lat.y * 78.0, z_sl_m),
                        (smx + lat.x * 78.0, smy + lat.y * 78.0, z_sl_m), 14.0, 11.5, mat_idx=4, bevel_cm=0.35)
    # Dead-end collapsed spur track WITH deeply bedded dark creosote sleepers + Y-fork switch lever!
    for k in range(11):
        pa = Vector((640, 0, 0)).lerp(Vector((1200, -455, 0)), k / 11.0)
        pb = Vector((640, 0, 0)).lerp(Vector((1200, -455, 0)), (k + 1) / 11.0)
        dv = (pb - pa).normalized(); lat = Vector((-dv.y, dv.x, 0.0))
        for sr in (-46.0, 46.0):
            ax, ay = pa.x + lat.x * sr, pa.y + lat.y * sr
            bx, by = pb.x + lat.x * sr, pb.y + lat.y * sr
            K12.add_beam_ue(bm, (ax, ay, sf2(ax, ay) + 5.2), (bx, by, sf2(bx, by) + 5.2), 4.8, 5.2, mat_idx=3, bevel_cm=0.2)
        smx, smy = 0.5 * (pa.x + pb.x), 0.5 * (pa.y + pb.y)
        z_sl_l = sf2(smx - lat.x * 74.0, smy - lat.y * 74.0)
        z_sl_r = sf2(smx + lat.x * 74.0, smy + lat.y * 74.0)
        z_sl_c = sf2(smx, smy)
        z_sl_m = min(z_sl_l, z_sl_r, z_sl_c) + 0.6
        K12.add_beam_ue(bm, (smx - lat.x * 78.0, smy - lat.y * 78.0, z_sl_m),
                        (smx + lat.x * 78.0, smy + lat.y * 78.0, z_sl_m), 14.0, 11.5, mat_idx=4, bevel_cm=0.35)
    # Iron rail switch-throw stand cleanly BESIDE the Y-fork (855, -20 — clear of BOTH tracks!)
    fz_sw = sf2(855.0, -20.0)
    K12.add_box_ue(bm, (855.0, -20.0, fz_sw + 6.0), (42.0, 36.0, 26.0), mat_idx=3, bevel_cm=0.4)
    K12.add_beam_ue(bm, (855.0, -20.0, fz_sw + 14.0), (838.0, -45.0, fz_sw + 92.0), 5.0, 5.0, mat_idx=3, bevel_cm=0.2)
    # Multi-tier Dramatic Rounded Limestone Cave-In Boulder Pile + Crushed Timber Portal Behind Cart!
    for idx_b, (bx, by, bz_o, sx, sy_b, sz, _rot) in enumerate([
        (1255, -495, 36, 110, 95, 82, (0, 0, 0)),
        (1355, -555, 58, 128, 115, 102, (0, 0, 0)),
        (1185, -565, 28, 92, 82, 66, (0, 0, 0)),
        (1300, -405, 22, 78, 68, 56, (0, 0, 0)),
        (1170, -495, 14, 65, 58, 44, (0, 0, 0)),
        (1235, -615, 42, 98, 86, 72, (0, 0, 0)),
    ]):
        VTUN.add_rounded_boulder_ue(bm, (bx, by, sf2(bx, by) + bz_o), (sx, sy_b, sz), 2100 + idx_b * 13, mat_idx=0)
    # Crushed heavy oak mine frame beams wedged cleanly BEHIND the derailed ore cart (x >= 1165, ZERO clipping!)
    K12.add_beam_ue(bm, (1175, -455, sf2(1175, -455) - 18), (1320, -535, sc2(1320, -535, 0) + 15), 26.0, 26.0, mat_idx=1, bevel_cm=0.7)
    K12.add_beam_ue(bm, (1245, -335, sf2(1245, -335) - 18), (1350, -520, sf2(1350, -520) + 225), 24.0, 24.0, mat_idx=1, bevel_cm=0.7)
    K12.add_beam_ue(bm, (1165, -545, sf2(1165, -545) + 22), (1310, -390, sf2(1310, -390) + 175), 22.0, 22.0, mat_idx=1, bevel_cm=0.6)
    K12.add_box_ue(bm, (1240, -470, sf2(1240, -470) + 145), (34.0, 34.0, 16.0), rot_pyr=(18, -32, 12), mat_idx=3, bevel_cm=0.3)
    # 3 Full Authentic Grounded Mine Timber Portal Bents (Bent 3 post at (825,-365) cleanly OUTSIDE spur track!)
    for (pL, pR) in [((490, -250), (490, 250)), ((950, 495), (1225, 210)), ((740, 360), (825, -365))]:
        cz_m = min(sc2(0.5 * (pL[0] + pR[0]), 0.5 * (pL[1] + pR[1]), 0.0) - 18.0, 388.0)
        for px, py in (pL, pR):
            fz_p = sf2(px, py)
            K12.add_box_ue(bm, (px, py, fz_p - 6.0), (48.0, 48.0, 58.0), mat_idx=0, bevel_cm=1.8)
            K12.add_beam_ue(bm, (px, py, fz_p + 14.0), (px, py, cz_m + 6.0), 26.0, 26.0, mat_idx=1, bevel_cm=0.7)
            K12.add_box_ue(bm, (px, py, fz_p + 20.0), (33.0, 33.0, 12.0), mat_idx=3, bevel_cm=0.3)
            K12.add_box_ue(bm, (px, py, cz_m - 6.0), (33.0, 33.0, 18.0), mat_idx=3, bevel_cm=0.3)
            add_scree_cluster(bm, px, py, sf2, rng2, 2400 + int(px), count=2, r_min=18.0, r_max=44.0)
        K12.add_beam_ue(bm, (pL[0], pL[1], cz_m + 8.0), (pR[0], pR[1], cz_m + 8.0), 28.0, 30.0, mat_idx=1, bevel_cm=0.7)
        # Diagonal knee braces
        vL, vR = Vector((pL[0], pL[1], 0)), Vector((pR[0], pR[1], 0))
        dLR = (vR - vL).normalized()
        K12.add_beam_ue(bm, (pL[0], pL[1], cz_m * 0.72), (pL[0] + dLR.x * 95.0, pL[1] + dLR.y * 95.0, cz_m - 2.0), 19.0, 19.0, mat_idx=1, bevel_cm=0.5)
        K12.add_beam_ue(bm, (pR[0], pR[1], cz_m * 0.72), (pR[0] - dLR.x * 95.0, pR[1] - dLR.y * 95.0, cz_m - 2.0), 19.0, 19.0, mat_idx=1, bevel_cm=0.5)
    k2, kb2 = export_kit(bm, "M2", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron", "RailSleeper"], sf2)
    add_h2, fin_h2 = make_hism_builder(sf2, kb2)
    add_r8_stalactites_hism(add_h2, [(640, 340), (880, 420), (860, -240), (1120, 450), (620, -260)], sf2, sc2, rng2)
    # Hero Derailed Tilted Mine Ore Cart solidly grounded on spur gravel stop (ZERO floating wheels or beam clipping!)
    add_h2("ore_cart", 1065.0, -345.0, -39.0, 0.96, z_off=-5.5, pitch=3.5, roll=-7.0)
    add_h2("rubble_a", 1140.0, -440.0, 22.0, 1.15, -8.0); add_h2("rubble_b", 1210.0, -380.0, -65.0, 1.05, -8.0)
    add_h2("rubble_a", 580.0, 420.0, 40.0, 0.85, -6.0); add_h2("rubble_b", 820.0, 560.0, 110.0, 0.90, -6.0)
    add_h2("rubble_a", 1280.0, 190.0, -15.0, 0.82, -6.0); add_h2("stone_rub", 960.0, -340.0, 35.0, 1.05)
    # Relocated pickaxe cleanly OFF the dead-end spur track onto open SW gravel (695, -285 -> >115cm clear of all sleepers!)
    add_h2("log_pile", 590.0, 340.0, 14.0, 0.76); add_h2("barrel", 685.0, 445.0, 20.0, 0.98)
    add_h2("crate_a", 785.0, 475.0, -18.0, 0.92); add_h2("pickaxe", 695.0, -295.0, -28.0, 1.05)
    add_h2("shovel", 835.0, 390.0, -25.0, 1.0); add_h2("rope", 585.0, -245.0, 12.0, 0.95)
    add_h2("crate_b", 525.0, -345.0, 24.0, 0.88); add_h2("bucket", 1255.0, 255.0, -40.0, 0.96)
    audits.append(audit_room_v2("M2", sb2, in2, tb2, kb2, ex2, eyaw2, [(360, 0, 0), (840, 80, 0), (1200, 440, 0)]))
    rooms.append({
        "id": "M2_CollapsedYSwitch", "code": "M2", "name": "弧形坍塌矿道岔口", "tier": "compact", "area_m2": 148,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex2), "yaw": eyaw2},
        "bounds_min": s2["min_cm"], "bounds_max": s2["max_cm"],
        "meshes": [{"key": "shell", "meta": s2, "solid": True}, {"key": "terrain", "meta": t2, "solid": True}, {"key": "kit", "meta": k2, "solid": True}],
        "his_instances": fin_h2("M2"),
        "lights": [
            {"loc": [780.0,   80.0, 290.0], "intensity": 20.5, "radius": 1480.0, "falloff_exp": 6.2, "rgb": [206, 176, 142]},
            {"loc": [1080.0, -300.0, 240.0], "intensity": 18.0, "radius": 1280.0, "falloff_exp": 6.3, "rgb": [152, 180, 212]},
            {"loc": [1260.0,  520.0, 265.0], "intensity": 18.5, "radius": 1350.0, "falloff_exp": 6.3, "rgb": [168, 188, 212]},
        ],
        "event_prop_yaw_deg": 180.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1460.0, 720.0, 0.0],
            "E_Center": [840.0, 60.0, 0.0], "E_EventProp": [1090.0, 20.0, 0.0], "E_EventPropLookAt": [890.0, 20.0, 0.0],
            "E_FlankA": [1040.0, -320.0, 0.0], "E_FlankB": [640.0, 380.0, 0.0],
            "E_High": [920.0, -390.0, 80.0], "E_SpawnA": [1160.0, 420.0, 0.0], "E_SpawnB": [1040.0, -300.0, 0.0], "E_SpawnC": [620.0, 360.0, 0.0],
        },
    })

    # =========================================================================
    # M3: 浅水钟乳溶洞浅滩 (Flooded Karst Ford — 180m2, H=8.8m, ΔZ=-60cm)
    # =========================================================================
    ex3 = (1960.0, 420.0, -60.0)
    def sdf_m3(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 980.0, 210.0, -95.0, 880.0, 950.0, 950.0, 780.0, 780.0, 2.1)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (280.0, 0.0), 0.0, -18.0)
        d_out  = make_portal_sdf(x, y, z, (1680.0, 420.0), (2160.0, 420.0), -60.0, -60.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m3(x, y):
        t_x = smoothstep(140.0, 1800.0, x)
        z_base = lerp(0.0, -60.0, t_x)
        r_b = math.hypot((x - 980.0) / 770.0, (y - 210.0) / 630.0)
        m_pool = 1.0 - smoothstep(0.72, 1.05, r_b)
        r_isl = math.hypot((x - 980.0) / 380.0, (y - 210.0) / 285.0)
        m_isl = 1.0 - smoothstep(0.72, 1.15, r_isl)
        z = lerp(z_base, -62.0, m_pool * 0.88)
        z = lerp(z, -20.0, m_isl * 0.92)
        wet = clamp(0.28 + 0.68 * m_pool * (1.0 - 0.68 * m_isl), 0.22, 0.96)
        return z, (0.64, 0.22, wet, 0.34 + 0.35 * m_pool)

    s3, sb3, in3 = extract_room_vdb_shell_v2("SM_CAV_T_M3_Shell", V2_SRC / "SM_CAV_T_M3_Shell.fbx",
                                             ((-360, 2380), (-960, 1380), (-380, 1180)), sdf_m3, lambda x, y: fl_m3(x, y)[0], ex3, 0.0, 103)
    t3, tb3 = build_room_terrain_v2("M3", "SM_CAV_T_M3_Terrain", V2_SRC / "SM_CAV_T_M3_Terrain.fbx",
                                    -120, 2080, -760, 1180, fl_m3, ex3, 0.0, sdf_m3, 103, macro_cm=8.8)
    sf3, sc3 = make_sampler(tb3, in3)
    rng3 = random.Random(1033)
    w3 = add_flat_plane_fbx("SM_CAV_T_M3_Water", V2_SRC / "SM_CAV_T_M3_Water.fbx", 980.0, 210.0, -44.0, 1700.0, 1360.0, "CavernWater")
    bm = bmesh.new()
    # Continuous Arched Weathered Timber Trestle Walkways WITH driven pilings, stone shoes, stringers & staggered planks!
    for seg_i, (p0, p1) in enumerate([((185, 10, -8), (695, 140, -18)), ((1255, 280, -18), (1765, 410, -54))]):
        v0, v1 = Vector(p0), Vector(p1)
        dv = (v1 - v0).normalized(); lat = Vector((-dv.y, dv.x, 0.0))
        yaw_p = math.degrees(math.atan2(dv.y, dv.x))
        # Twin heavy stringers + driven oak piling legs buried into pool bedrock
        for sr in (-78.0, 78.0):
            K12.add_beam_ue(bm, v0 + lat * sr - Vector((0, 0, 11)), v1 + lat * sr - Vector((0, 0, 11)), 15.0, 16.0, mat_idx=1, bevel_cm=0.5)
            for pf in (0.12, 0.50, 0.88):
                pp = v0.lerp(v1, pf) + lat * sr
                fz_b = sf3(pp.x, pp.y, pp.z)
                K12.add_box_ue(bm, (pp.x, pp.y, fz_b - 6.0), (30.0, 30.0, 34.0), rot_pyr=(0.0, yaw_p, 0.0), mat_idx=0, bevel_cm=1.2)
                K12.add_beam_ue(bm, (pp.x, pp.y, fz_b), (pp.x, pp.y, pp.z - 4.0), 16.0, 16.0, mat_idx=1, bevel_cm=0.4)
            # Low weathered side curb rails along walkway edges
            K12.add_beam_ue(bm, v0 + lat * (sr * 1.18) + Vector((0, 0, 7)), v1 + lat * (sr * 1.18) + Vector((0, 0, 7)), 10.0, 12.0, mat_idx=1, bevel_cm=0.35)
        n_pl = 18
        for pi in range(n_pl):
            pm = v0.lerp(v1, (pi + 0.5) / n_pl)
            K12.add_box_ue(bm, (pm.x, pm.y, pm.z + rng3.uniform(-0.8, 0.8)),
                           (26.5, rng3.uniform(184.0, 198.0), 6.8),
                           rot_pyr=(rng3.uniform(-1.0, 1.0), yaw_p + rng3.uniform(-2.0, 2.0), rng3.uniform(-1.2, 1.2)),
                           mat_idx=2, bevel_cm=0.4)
    # Natural flat-topped rounded limestone stepping ledges across South ford (alternate flanking lane!)
    for idx_s, (sx, sy, sz) in enumerate([(470, -145, -36), (705, -215, -36), (980, -245, -36), (1245, -145, -38), (1495, 75, -42)]):
        VTUN.add_rounded_boulder_ue(bm, (sx, sy, sz - 14.0), (92.0, 82.0, 28.0), 3100 + idx_s * 17, mat_idx=0, flat_top=True)
    # Shoreline calcified limestone mound collars anchoring every upright karst stalagmite cluster!
    m3_stalagmite_sites = [
        (430, 435, "med", 0.88), (1470, -210, "med", 0.92), (765, 725, "med", 0.86),
        (1255, 710, "med", 0.90), (605, -430, "drip", 0.92), (1385, -275, "drip", 0.86),
        (515, 560, "drip", 0.78), (1545, 595, "med", 0.82),
    ]
    for idx_m, (mx, my, _kind, _sc) in enumerate(m3_stalagmite_sites):
        fz_m = sf3(mx, my, -45.0)
        # Organic flowstone limestone collar mound burying the stalagmite base smoothly into pool bed
        VTUN.add_rounded_boulder_ue(bm, (mx, my, fz_m - 6.0), (54.0, 48.0, 18.0), 3500 + idx_m * 23, mat_idx=0)
    k3, kb3 = export_kit(bm, "M3", ["MineRock", "DarkWood", "DeckPlank"], sf3)
    add_h3, fin_h3 = make_hism_builder(sf3, kb3)
    # Unified flared-root M_CAV_VDB_TriplanarKarst ceiling stalactites (5-point slope probe -> ZERO cut-top seam!)
    add_r8_stalactites_hism(
        add_h3,
        [(620, 420), (860, -280), (980, 560), (1180, -240), (1380, 480), (740, 180), (1220, 120),
         (540, -180), (1440, -80), (980, 220), (420, 320), (1540, 180), (820, 620), (1160, 640), (720, -420), (1280, -340)],
        sf3, sc3, rng3, min_clear=295.0, allow_hero=True,
    )
    # Unified upright flared-flowstone M_CAV_VDB_TriplanarKarst shoreline stalagmites (5-point floor probe!)
    # ringed by dark MineWallRock satellite clusters -> ZERO pale white contrast or floating skirts!
    for idx_m, (mx, my, kind, sc_m) in enumerate(m3_stalagmite_sites):
        fz_5 = [sf3(mx + dx, my + dy, -45.0) for dx, dy in ((0, 0), (45, 0), (-45, 0), (0, 45), (0, -45))]
        fz_seat = min(fz_5) + 2.0
        pkey_st = "stalagmite_cl" if kind == "med" else "stalagmite_sm"
        add_h3(pkey_st, mx, my, rng3.uniform(-180.0, 180.0), sc_m * 0.96, z_override=fz_seat,
               pitch=rng3.uniform(-3.0, 3.0), roll=rng3.uniform(-3.0, 3.0))
        for sat_i in range(2):
            ang_s = rng3.uniform(0.0, math.tau)
            r_s = rng3.uniform(44.0, 68.0)
            sx_s, sy_s = mx + r_s * math.cos(ang_s), my + r_s * math.sin(ang_s)
            add_h3("stalagmite_sat", sx_s, sy_s, rng3.uniform(-180.0, 180.0), rng3.uniform(1.15, 1.65),
                   z_override=sf3(sx_s, sy_s, -45.0) - 6.0)
    # Dry central island abandoned miner outpost vignette (clean >= 105 cm spacing -> ZERO prop clipping!)
    add_h3("crate_a", 940.0, 375.0, 18.0, 0.90); add_h3("barrel", 1065.0, 355.0, -25.0, 0.96)
    add_h3("bucket", 1135.0, 265.0, 40.0, 0.96); add_h3("rope", 855.0, 285.0, -12.0, 0.95)
    add_h3("pickaxe", 945.0, 225.0, 48.0, 1.05); add_h3("stone_slab", 815.0, 105.0, 28.0, 0.95, -4.0)
    add_h3("stone_slab", 1150.0, 375.0, -52.0, 0.88, -4.0)
    for rx, ry in [(480, 420), (740, 680), (1220, 710), (1480, 760), (540, -340), (1020, -440), (1440, -180)]:
        add_h3("rubble_a" if rx % 200 < 100 else "rubble_b", rx, ry, rng3.uniform(-180, 180), rng3.uniform(0.75, 1.10), -8.0)
        add_h3("stone_rub", rx + rng3.uniform(-60, 60), ry + rng3.uniform(-60, 60), rng3.uniform(-180, 180), rng3.uniform(0.75, 1.15), -6.0)
    audits.append(audit_room_v2("M3", sb3, in3, tb3, kb3, ex3, 0.0, [(420, 40, -15), (980, 210, -20), (980, -210, -40), (1540, 380, -45)]))
    rooms.append({
        "id": "M3_FloodedKarstFord", "code": "M3", "name": "浅水钟乳溶洞浅滩", "tier": "standard", "area_m2": 180,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex3), "yaw": 0.0},
        "bounds_min": s3["min_cm"], "bounds_max": s3["max_cm"],
        "meshes": [{"key": "shell", "meta": s3, "solid": True}, {"key": "terrain", "meta": t3, "solid": True},
                   {"key": "kit", "meta": k3, "solid": True}, {"key": "water", "meta": w3, "solid": False, "cast_shadow": False, "affect_df": False, "mat_tag": "water"}],
        "his_instances": fin_h3("M3"),
        "lights": [
            {"loc": [980.0, 210.0, 280.0], "intensity": 23.0, "radius": 1780.0, "falloff_exp": 6.0, "rgb": [132, 182, 214]},
            {"loc": [460.0,  60.0, 250.0], "intensity": 19.0, "radius": 1450.0, "falloff_exp": 6.2, "rgb": [196, 178, 152]},
            {"loc": [1520.0, 360.0, 220.0], "intensity": 19.5, "radius": 1450.0, "falloff_exp": 6.2, "rgb": [136, 184, 214]},
            {"loc": [980.0, -240.0, 240.0], "intensity": 17.5, "radius": 1380.0, "falloff_exp": 6.2, "rgb": [126, 172, 206]},
        ],
        "event_prop_yaw_deg": 165.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1880.0, 420.0, -60.0],
            "E_Center": [980.0, 210.0, -20.0], "E_EventProp": [1040.0, 120.0, -20.0], "E_EventPropLookAt": [846.81, 171.76, -20.0],
            "E_FlankA": [980.0, -240.0, -36.0], "E_FlankB": [1120.0, 580.0, -44.0],
            "E_High": [980.0, 210.0, 80.0], "E_SpawnA": [1460.0, 260.0, -44.0], "E_SpawnB": [980.0, -240.0, -36.0], "E_SpawnC": [720.0, 540.0, -44.0],
        },
    })

    # =========================================================================
    # M4: 竖井木桥裂隙堂 (Chasm Timber Bridge — 190m2, H=12.4m)
    # =========================================================================
    ex4 = (2020.0, 0.0, 0.0)
    def sdf_m4(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 1010.0, 0.0, -560.0, 1260.0, 1020.0, 1020.0, 790.0, 790.0, 2.15)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1760.0, 0.0), (2220.0, 0.0), 0.0, 0.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m4(x, y):
        # Terraced jagged cliff drop instead of smooth extruded slope!
        w_n = 28.0 * math.sin(x * 0.011 + y * 0.008) + 18.0 * math.cos(y * 0.017 - x * 0.006)
        m_chasm_x = smoothstep(565.0 + w_n, 715.0 + w_n, x) * (1.0 - smoothstep(1305.0 - w_n, 1455.0 - w_n, x))
        m_bypass  = smoothstep(365.0 + 0.5 * w_n, 455.0 + 0.5 * w_n, y)
        m_chasm   = m_chasm_x * (1.0 - m_bypass)
        # Add craggy terraced rock ledges down the chasm cliff face!
        z_raw = lerp(0.0, -520.0, m_chasm)
        terr_step = 26.0 * math.sin(z_raw * 0.042) * m_chasm * (1.0 - m_chasm) * 4.0
        z = z_raw + terr_step
        return z, (0.74 * (1.0 - m_chasm), 0.24 * (1.0 - m_chasm), 0.26 + 0.52 * m_chasm, 0.30 + 0.65 * m_chasm)

    s4, sb4, in4 = extract_room_vdb_shell_v2("SM_CAV_T_M4_Shell", V2_SRC / "SM_CAV_T_M4_Shell.fbx",
                                             ((-360, 2440), (-1200, 1200), (-800, 1560)), sdf_m4, lambda x, y: fl_m4(x, y)[0], ex4, 0.0, 104)
    t4, tb4 = build_room_terrain_v2("M4", "SM_CAV_T_M4_Terrain", V2_SRC / "SM_CAV_T_M4_Terrain.fbx",
                                    -120, 2140, -980, 980, fl_m4, ex4, 0.0, sdf_m4, 104)
    sf4, sc4 = make_sampler(tb4, in4)
    rng4 = random.Random(1044)
    m4_mist = add_flat_plane_fbx("SM_CAV_T_M4_AbyssMist", V2_SRC / "SM_CAV_T_M4_AbyssMist.fbx", 1010.0, -60.0, -390.0, 1080.0, 1340.0, "AbyssMist")
    bm = bmesh.new()
    # Natural Rounded Limestone Cliff Buttress Outcrops strictly OUTSIDE bridge planks (|y| >= 380, cz <= -195!)
    for idx_c, (cx, cy, cz, sx, sy_c, sz, _rot) in enumerate([
        (610, -385, -195, 92, 95, 160, (0, 0, 0)),   (630, 385, -195, 86, 88, 155, (0, 0, 0)),
        (1410, -385, -195, 94, 95, 160, (0, 0, 0)),  (1390, 385, -195, 88, 88, 155, (0, 0, 0)),
        (780, 415, -180, 128, 72, 168, (0, 0, 0)),   (1010, 420, -185, 138, 76, 172, (0, 0, 0)),
        (1240, 415, -180, 128, 72, 168, (0, 0, 0)),  (820, -560, -200, 135, 100, 185, (0, 0, 0)),
        (1200, -560, -200, 135, 100, 185, (0, 0, 0)),
    ]):
        VTUN.add_rounded_boulder_ue(bm, (cx, cy, cz), (sx, sy_c, sz), 4100 + idx_c * 19, mat_idx=0)
    # Broad 4.8m Heavy Oak-and-Iron Mining Bridge with Solid Under-Deck Sheathing, Staggered Planks & Buried Approach Aprons!
    for sy in (-215.0, -105.0, 105.0, 215.0):
        K12.add_beam_ue(bm, (490.0, sy, -18.0), (1530.0, sy, -18.0), 22.0, 28.0, mat_idx=1, bevel_cm=0.5)
    for ax in (535.0, 1485.0):
        K12.add_box_ue(bm, (ax, 0.0, -185.0), (120.0, 535.0, 350.0), mat_idx=0, bevel_cm=2.2)
        # Tapered buried timber approach apron marrying bridge seamlessly to uneven rock landing!
        ap_x = ax - 42.0 if ax < 1000 else ax + 42.0
        K12.add_box_ue(bm, (ap_x, 0.0, -3.5), (65.0, 490.0, 12.0), rot_pyr=(3.5 if ax < 1000 else -3.5, 0.0, 0.0), mat_idx=1, bevel_cm=0.6)
        for sy in (-215.0, 215.0):
            dx_s = 270.0 if ax < 1000 else -270.0
            K12.add_beam_ue(bm, (ax, sy, -265.0), (ax + dx_s, sy, -24.0), 26.0, 26.0, mat_idx=1, bevel_cm=0.6)
            K12.add_box_ue(bm, (ax + dx_s * 0.92, sy, -22.0), (34.0, 34.0, 22.0), mat_idx=3, bevel_cm=0.3)
    # Solid under-deck sheathing (zero plank-gap ray drop!) + 32 varied scratched-oak planks!
    K12.add_box_ue(bm, (1010.0, 0.0, -5.2), (995.0, 468.0, 4.2), mat_idx=1, bevel_cm=0.3)
    n_bp = 32
    for pi in range(n_bp):
        px = lerp(515.0, 1505.0, (pi + 0.5) / n_bp)
        K12.add_box_ue(bm, (px, rng4.uniform(-4.0, 4.0), -0.8 + rng4.uniform(-0.5, 0.5)),
                       (28.0, rng4.uniform(474.0, 492.0), 7.0),
                       rot_pyr=(rng4.uniform(-0.6, 0.6), rng4.uniform(-0.8, 0.8), 0.0), mat_idx=2, bevel_cm=0.35)
    # Heavy bolted guardrails on bridge + East cliff bypass WITH buried cut-stone plinth shoes!
    for sy in (-232.0, 232.0):
        K12.add_beam_ue(bm, (520.0, sy, 98.0), (1500.0, sy, 98.0), 13.0, 14.0, mat_idx=1, bevel_cm=0.35)
        K12.add_beam_ue(bm, (520.0, sy, 52.0), (1500.0, sy, 52.0), 9.5, 10.5, mat_idx=1, bevel_cm=0.25)
        for px in (535.0, 772.0, 1010.0, 1248.0, 1485.0):
            K12.add_beam_ue(bm, (px, sy, -28.0), (px, sy, 114.0), 16.0, 16.0, mat_idx=1, bevel_cm=0.4)
            K12.add_box_ue(bm, (px, sy, 100.0), (20.0, 20.0, 12.0), mat_idx=3, bevel_cm=0.25)
            K12.add_box_ue(bm, (px, sy, 10.0),  (20.0, 20.0, 12.0), mat_idx=3, bevel_cm=0.25)
    # East cliff rock-shelf curb & stone-footed handrail along Y = +435
    K12.add_beam_ue(bm, (575.0, 435.0, sf4(575, 435) + 92.0), (1445.0, 435.0, sf4(1445, 435) + 92.0), 12.0, 13.0, mat_idx=1, bevel_cm=0.3)
    K12.add_beam_ue(bm, (575.0, 435.0, sf4(575, 435) + 48.0), (1445.0, 435.0, sf4(1445, 435) + 48.0), 9.0, 10.0, mat_idx=1, bevel_cm=0.25)
    for px in (590.0, 870.0, 1150.0, 1430.0):
        fz_e = sf4(px, 435.0)
        K12.add_box_ue(bm, (px, 435.0, fz_e - 8.0), (34.0, 34.0, 38.0), mat_idx=0, bevel_cm=1.2)
        K12.add_beam_ue(bm, (px, 435.0, fz_e + 6.0), (px, 435.0, fz_e + 104.0), 15.0, 15.0, mat_idx=1, bevel_cm=0.4)
        K12.add_box_ue(bm, (px, 435.0, fz_e + 12.0), (20.0, 20.0, 10.0), mat_idx=3, bevel_cm=0.2)
    # Overhead chasm timber winch beam + 6 hanging heavy iron chains + stalactites!
    K12.add_beam_ue(bm, (1010.0, -760.0, 620.0), (1010.0, 760.0, 620.0), 34.0, 38.0, mat_idx=1, bevel_cm=0.7)
    for cx, cy, z_end in [(780, -340, 270), (1240, -340, 290), (960, 310, 310), (1120, -450, 240), (1010, -220, 340), (1010, 220, 360)]:
        cz_h = sc4(cx, cy, 0.0)
        K12.add_chain_span(bm, (cx, cy, cz_h + 25.0), (cx, cy, z_end), link_r=4.6, segs=6, mat_idx=3, sag_cm=0.0)
    k4, kb4 = export_kit(bm, "M4", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], sf4)
    add_h4, fin_h4 = make_hism_builder(sf4, kb4)
    add_r8_stalactites_hism(add_h4, [(420, -360), (440, 380), (1580, -360), (1600, 380), (880, -520), (1140, -520)], sf4, sc4, rng4, min_clear=360.0, allow_hero=True)
    # Bridgehead mining supplies, rubble & timber stacks (strictly outside bridge/bypass lane, generous spacing!)
    for rx, ry in [(340, -440), (460, -410), (350, 440), (1620, -420), (1640, 440), (1520, -450)]:
        add_h4("rubble_a" if rx < 1000 else "rubble_b", rx, ry, rng4.uniform(-180, 180), rng4.uniform(0.75, 1.05), -6.0)
    add_h4("crate_a", 425.0, -330.0, 18.0, 0.94); add_h4("barrel", 340.0, -400.0, -22.0, 0.98)
    add_h4("log_pile", 405.0, 375.0, 6.0, 0.78); add_h4("rope", 495.0, 305.0, 34.0, 0.95)
    add_h4("crate_b", 1585.0, -320.0, -14.0, 0.92); add_h4("barrel", 1670.0, -390.0, 44.0, 0.98)
    add_h4("sack", 1585.0, 365.0, 12.0, 0.94); add_h4("bucket", 1500.0, 305.0, -35.0, 0.96)
    add_h4("stone_rub", 1010.0, 610.0, 28.0, 0.95); add_h4("stone_rub", 1290.0, 595.0, -45.0, 0.92)
    audits.append(audit_room_v2("M4", sb4, in4, tb4, kb4, ex4, 0.0, [(320, 0, 0), (1010, 0, 0), (1010, 560, 0), (1700, 0, 0)]))
    rooms.append({
        "id": "M4_ChasmTimberBridge", "code": "M4", "name": "竖井木桥裂隙堂", "tier": "vertical", "area_m2": 190,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex4), "yaw": 0.0},
        "bounds_min": s4["min_cm"], "bounds_max": s4["max_cm"],
        "meshes": [{"key": "shell", "meta": s4, "solid": True}, {"key": "terrain", "meta": t4, "solid": True},
                   {"key": "kit", "meta": k4, "solid": True}, {"key": "mist", "meta": m4_mist, "solid": False, "cast_shadow": False, "affect_df": False, "mat_tag": "abyss_mist"}],
        "his_instances": fin_h4("M4"),
        "lights": [
            {"loc": [1010.0,    0.0, 320.0], "intensity": 20.5, "radius": 1820.0, "falloff_exp": 6.1, "rgb": [202, 178, 148]},
            {"loc": [1010.0, -180.0, -180.0], "intensity": 18.0, "radius": 1520.0, "falloff_exp": 6.2, "rgb": [108, 158, 212]},
            {"loc": [1010.0,  560.0, 260.0], "intensity": 17.5, "radius": 1350.0, "falloff_exp": 6.3, "rgb": [154, 180, 210]},
            {"loc": [1010.0,    0.0, 880.0], "intensity": 17.5, "radius": 1900.0, "falloff_exp": 6.0, "rgb": [126, 164, 210]},
        ],
        "event_prop_yaw_deg": 180.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1940.0, 0.0, 0.0],
            "E_Center": [1010.0, 0.0, 4.0], "E_EventProp": [1680.0, 0.0, 0.0], "E_EventPropLookAt": [1480.0, 0.0, 0.0],
            "E_FlankA": [1010.0, 560.0, 0.0], "E_FlankB": [380.0, -340.0, 0.0],
            "E_High": [360.0, 260.0, 0.0], "E_SpawnA": [1620.0, 0.0, 0.0], "E_SpawnB": [1560.0, 420.0, 0.0], "E_SpawnC": [1580.0, -340.0, 0.0],
        },
    })

    # =========================================================================
    # M5: 阶梯矿脉采掘台 (Stepped Ore Terrace — 205m2, H=9.2m, ΔZ=-240cm)
    # =========================================================================
    ex5 = (1980.0, 0.0, -240.0)
    def sdf_m5(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 990.0, 0.0, -285.0, 770.0, 970.0, 970.0, 820.0, 820.0, 2.2)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (240.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1740.0, 0.0), (2180.0, 0.0), -240.0, -240.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m5(x, y):
        # Central 3-tier stepped quarry terraces (Upper Z=0, Mid Z=-120, Lower Z=-240)
        z_step = -120.0 * smoothstep(480.0, 560.0, x) - 120.0 * smoothstep(1040.0, 1120.0, x)
        # Clean LINEAR recessed quarry chute trench (-42 cm below wooden ramp deck!) along +Y ramp (y=310..700)
        # so stone bedrock NEVER intrudes up through the wooden trestle ramp planks!
        m_ramp_y = smoothstep(275.0, 335.0, y) * (1.0 - smoothstep(670.0, 740.0, y))
        m_ramp_x = smoothstep(385.0, 440.0, x) * (1.0 - smoothstep(1260.0, 1320.0, x))
        z_lin_ramp = lerp(0.0, -240.0, clamp((x - 420.0) / 860.0, 0.0, 1.0))
        z_ramp_bed = z_lin_ramp - 42.0 * m_ramp_x
        z = lerp(z_step, z_ramp_bed, m_ramp_y)
        # Clean recessed sub-grade stair bed (-28 cm below linear tread slope!) along -Y stone stairs (y=-690..-295)
        # so middle terrace bedrock NEVER bulges out through steps 6..10!
        m_st_y = smoothstep(-725.0, -660.0, y) * (1.0 - smoothstep(-330.0, -270.0, y))
        m_st_x = smoothstep(415.0, 465.0, x) * (1.0 - smoothstep(1195.0, 1245.0, x))
        z_lin_st = lerp(0.0, -240.0, clamp((x - 450.0) / 760.0, 0.0, 1.0))
        z_st_bed = z_lin_st - 28.0 * m_st_x
        z = lerp(z, z_st_bed, m_st_y)
        return z, (0.76, 0.30, 0.24 + 0.25 * smoothstep(1050.0, 1500.0, x), 0.34)

    def calm_m5(xx, yy):
        # Suppress wall-base scree swell & upward macro bumps inside BOTH the +Y wooden ramp & -Y staircase corridors!
        mx_r = np_ss(380.0, 440.0, xx) * (1.0 - np_ss(1260.0, 1325.0, xx))
        my_r = np_ss(275.0, 335.0, yy) * (1.0 - np_ss(670.0, 745.0, yy))
        mx_s = np_ss(415.0, 470.0, xx) * (1.0 - np_ss(1190.0, 1245.0, xx))
        my_s = np_ss(-725.0, -655.0, yy) * (1.0 - np_ss(-330.0, -270.0, yy))
        return np.maximum(mx_r * my_r, mx_s * my_s)

    s5, sb5, in5 = extract_room_vdb_shell_v2("SM_CAV_T_M5_Shell", V2_SRC / "SM_CAV_T_M5_Shell.fbx",
                                             ((-360, 2400), (-1200, 1200), (-560, 1080)), sdf_m5, lambda x, y: fl_m5(x, y)[0], ex5, 0.0, 105)
    t5, tb5 = build_room_terrain_v2("M5", "SM_CAV_T_M5_Terrain", V2_SRC / "SM_CAV_T_M5_Terrain.fbx",
                                    -120, 2100, -980, 980, fl_m5, ex5, 0.0, sdf_m5, 105, macro_cm=9.0, calm_mask_fn=calm_m5)
    sf5, sc5 = make_sampler(tb5, in5)
    rng5 = random.Random(1055)
    bm = bmesh.new()
    # Heavy Cut-Stone & Buttressed Oak Quarry Retaining Walls across mid terraces (grounded deeply + scree talus!)
    for bi, (bx, zb_top, zb_bot) in enumerate([(520.0, 4.0, -128.0), (1080.0, -116.0, -248.0)]):
        K12.add_box_ue(bm, (bx, 0.0, 0.5 * (zb_top + zb_bot)), (46.0, 560.0, zb_top - zb_bot + 26.0), mat_idx=0, bevel_cm=2.0)
        K12.add_box_ue(bm, (bx + 14.0, 0.0, zb_top - 2.0), (28.0, 580.0, 20.0), mat_idx=1, bevel_cm=0.6)
        for py in (-250.0, -85.0, 85.0, 250.0):
            K12.add_box_ue(bm, (bx + 26.0, py, zb_bot - 6.0), (38.0, 38.0, 42.0), mat_idx=0, bevel_cm=1.4)
            K12.add_beam_ue(bm, (bx + 24.0, py, zb_bot - 15.0), (bx + 22.0, py, zb_top + 14.0), 22.0, 22.0, mat_idx=1, bevel_cm=0.6)
            K12.add_box_ue(bm, (bx + 24.0, py, zb_top - 4.0), (28.0, 28.0, 12.0), mat_idx=3, bevel_cm=0.25)
    # Enclosed Solid Stone-and-Timber Quarry Staircase on -Y Flank (ZERO bulging stone intrusion!)
    for si in range(16):
        sx = lerp(450.0, 1210.0, (si + 0.5) / 16.0)
        sz = -(si + 1) * 15.0
        # Full-depth solid masonry riser block extending all the way down into bedrock (-275 cm)
        h_blk = (sz - (-275.0))
        K12.add_box_ue(bm, (sx, -490.0, -275.0 + 0.5 * h_blk), (54.0, 355.0, h_blk), mat_idx=0, bevel_cm=1.4)
        K12.add_box_ue(bm, (sx + 21.0, -490.0, sz - 2.0), (12.0, 358.0, 9.0), mat_idx=1, bevel_cm=0.35)
    # Solid stepped dressed-stone stair cheek walls + continuous oak handrails on -Y staircase!
    for sy_c in (-312.0, -668.0):
        # Continuous sloped stone cheek stringer parapet grounding both edges of the stairs cleanly
        for ci in range(8):
            t0_c = ci / 8.0
            cx_c = lerp(445.0, 1215.0, (ci + 0.5) / 8.0)
            cz_c = lerp(18.0, -222.0, (ci + 0.5) / 8.0)
            h_ch = cz_c - (-275.0)
            K12.add_box_ue(bm, (cx_c, sy_c, -275.0 + 0.5 * h_ch), (104.0, 32.0, h_ch), mat_idx=0, bevel_cm=1.4)
        K12.add_beam_ue(bm, (440.0, sy_c, 96.0), (1220.0, sy_c, -144.0), 12.0, 13.0, mat_idx=1, bevel_cm=0.3)
        K12.add_beam_ue(bm, (440.0, sy_c, 52.0), (1220.0, sy_c, -188.0), 9.0, 10.0, mat_idx=1, bevel_cm=0.25)
        for px_r, pz_r in [(450, 0), (705, -80), (960, -160), (1210, -240)]:
            K12.add_beam_ue(bm, (px_r, sy_c, pz_r - 22.0), (px_r, sy_c, pz_r + 104.0), 16.0, 16.0, mat_idx=1, bevel_cm=0.4)
            K12.add_box_ue(bm, (px_r, sy_c, pz_r + 94.0), (20.0, 20.0, 10.0), mat_idx=3, bevel_cm=0.2)
    # Elevated Heavy Oak Ore-Chute Trestle Ramp (+Y Flank) spanning ABOVE the carved bedrock trench (ZERO stone intrusion!)
    # Twin heavy under-deck stringers + solid dark-oak sub-deck sheathing (zero plank-crack see-through!)
    for sy_s in (356.0, 644.0):
        K12.add_beam_ue(bm, (410.0, sy_s, -15.0), (1290.0, sy_s, -255.0), 20.0, 24.0, mat_idx=1, bevel_cm=0.5)
    K12.add_box_ue(bm, (850.0, 500.0, -127.0), (882.0, 316.0, 7.0), rot_pyr=(-15.59, 0.0, 0.0), mat_idx=1, bevel_cm=0.3)
    # Flush timber top/bottom threshold aprons marrying ramp seamlessly to upper Z=0 and lower Z=-240 rock floors!
    K12.add_box_ue(bm, (405.0, 500.0, -2.5), (48.0, 342.0, 11.0), rot_pyr=(-6.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.4)
    K12.add_box_ue(bm, (1295.0, 500.0, -242.5), (48.0, 342.0, 11.0), rot_pyr=(-6.0, 0.0, 0.0), mat_idx=1, bevel_cm=0.4)
    # 26 Staggered scratched-oak ramp planks sitting proud & crisp above sub-deck
    n_rp = 26
    for pi in range(n_rp):
        t = (pi + 0.5) / n_rp
        px = lerp(420.0, 1280.0, t); pz = lerp(1.5, -238.5, t)
        K12.add_box_ue(bm, (px, 500.0 + rng5.uniform(-2.5, 2.5), pz - 2.0), (37.0, rng5.uniform(320.0, 332.0), 9.0),
                       rot_pyr=(-15.59, rng5.uniform(-0.7, 0.7), 0.0), mat_idx=2, bevel_cm=0.35)
    # Heavy chamfered oak side curb rails + 4 pairs of grounded trestle bents on cut-stone plinth shoes!
    for sy in (334.0, 666.0):
        K12.add_beam_ue(bm, (408.0, sy, 14.0), (1292.0, sy, -226.0), 20.0, 26.0, mat_idx=1, bevel_cm=0.6)
        for px_t, pz_t in [(520, -28), (740, -89), (960, -151), (1180, -212)]:
            fz_t = sf5(px_t, sy, pz_t - 40.0)
            K12.add_box_ue(bm, (px_t, sy, fz_t - 6.0), (36.0, 36.0, 42.0), mat_idx=0, bevel_cm=1.3)
            K12.add_beam_ue(bm, (px_t, sy, fz_t + 6.0), (px_t, sy, pz_t), 20.0, 20.0, mat_idx=1, bevel_cm=0.5)
            K12.add_box_ue(bm, (px_t, sy, fz_t + 12.0), (25.0, 25.0, 10.0), mat_idx=3, bevel_cm=0.25)
    # Inner drop-off timber safety handrail along y = 334 matching the -Y staircase!
    K12.add_beam_ue(bm, (415.0, 334.0, 96.0), (1285.0, 334.0, -144.0), 12.0, 13.0, mat_idx=1, bevel_cm=0.3)
    K12.add_beam_ue(bm, (415.0, 334.0, 52.0), (1285.0, 334.0, -188.0), 9.0, 10.0, mat_idx=1, bevel_cm=0.25)
    for px_r, pz_r in [(420, 0), (705, -80), (995, -160), (1280, -240)]:
        K12.add_beam_ue(bm, (px_r, 334.0, pz_r - 12.0), (px_r, 334.0, pz_r + 104.0), 16.0, 16.0, mat_idx=1, bevel_cm=0.4)
        K12.add_box_ue(bm, (px_r, 334.0, pz_r + 94.0), (20.0, 20.0, 10.0), mat_idx=3, bevel_cm=0.2)
    # Heavy Braced Ore-Hoist Timber Gantry Arch + Knee Braces + Iron Corner Plates & Hanging Chain above lower terrace!
    for sy in (-320.0, 320.0):
        fz_p = sf5(1380.0, sy, -240.0)
        K12.add_box_ue(bm, (1380.0, sy, fz_p - 6.0), (48.0, 48.0, 58.0), mat_idx=0, bevel_cm=1.8)
        K12.add_beam_ue(bm, (1380.0, sy, fz_p + 12.0), (1380.0, sy, 184.0), 28.0, 28.0, mat_idx=1, bevel_cm=0.7)
        K12.add_box_ue(bm, (1380.0, sy, fz_p + 18.0), (34.0, 34.0, 12.0), mat_idx=3, bevel_cm=0.25)
        K12.add_box_ue(bm, (1380.0, sy, 174.0), (36.0, 36.0, 22.0), mat_idx=3, bevel_cm=0.3)
        # Diagonal knee brace & outward stability buttress strut!
        K12.add_beam_ue(bm, (1380.0, sy, 85.0), (1380.0, sy * 0.68, 178.0), 19.0, 19.0, mat_idx=1, bevel_cm=0.5)
    K12.add_beam_ue(bm, (1380.0, -350.0, 186.0), (1380.0, 350.0, 186.0), 30.0, 34.0, mat_idx=1, bevel_cm=0.7)
    K12.add_box_ue(bm, (1380.0, 0.0, 186.0), (38.0, 58.0, 38.0), mat_idx=3, bevel_cm=0.3)
    K12.add_box_ue(bm, (1380.0, 190.0, 186.0), (40.0, 44.0, 40.0), mat_idx=3, bevel_cm=0.3)
    K12.add_chain_span(bm, (1380.0, 190.0, 175.0), (1380.0, 190.0, -45.0), link_r=4.2, segs=6, mat_idx=3, sag_cm=0.0)
    k5, kb5 = export_kit(bm, "M5", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], sf5)
    add_h5, fin_h5 = make_hism_builder(sf5, kb5)
    add_r8_stalactites_hism(add_h5, [(640, -520), (1280, -480), (1460, 460), (780, 540), (1580, -340), (1560, 340)], sf5, sc5, rng5)
    # Parked Mine Ore Cart at base of ore ramp + supplies relocated cleanly onto MIDDLE GRAND TERRACE
    # (BOTH upper -Y stair mouth & +Y wooden ramp mouth are now 100% CLEAR & unobstructed!)
    add_h5("ore_cart", 1415.0, 465.0, 12.0, 0.94, 0.0)
    add_h5("barrel", 625.0, -210.0, -25.0, 0.96); add_h5("crate_a", 725.0, -225.0, 14.0, 0.92)
    add_h5("rope", 855.0, -205.0, 12.0, 0.94); add_h5("log_pile", 855.0, 195.0, 6.0, 0.78)
    add_h5("pickaxe", 665.0, 165.0, 38.0, 1.05)
    add_h5("crate_b", 1575.0, -455.0, -20.0, 0.94); add_h5("barrel", 1665.0, -365.0, 35.0, 0.98)
    add_h5("sack", 1530.0, 545.0, 25.0, 0.96); add_h5("bucket", 1320.0, 275.0, -18.0, 0.96)
    add_h5("shovel", 1500.0, 355.0, -42.0, 1.0)
    for rx, ry in [(555, -240), (555, 210), (1115, -220), (1115, 220), (1560, 560), (1620, -520)]:
        add_h5("rubble_a" if rx % 200 < 100 else "rubble_b", rx, ry, rng5.uniform(-180, 180), rng5.uniform(0.70, 1.05), -6.0)
    audits.append(audit_room_v2("M5", sb5, in5, tb5, kb5, ex5, 0.0, [(280, 0, 0), (800, 0, -120), (820, -490, -120), (1500, 0, -240)]))
    rooms.append({
        "id": "M5_SteppedOreTerrace", "code": "M5", "name": "阶梯矿脉采掘台", "tier": "standard", "area_m2": 205,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex5), "yaw": 0.0},
        "bounds_min": s5["min_cm"], "bounds_max": s5["max_cm"],
        "meshes": [{"key": "shell", "meta": s5, "solid": True}, {"key": "terrain", "meta": t5, "solid": True}, {"key": "kit", "meta": k5, "solid": True}],
        "his_instances": fin_h5("M5"),
        "lights": [
            {"loc": [360.0,    0.0, 265.0], "intensity": 23.0, "radius": 1720.0, "falloff_exp": 6.0, "rgb": [206, 178, 144]},
            {"loc": [980.0, -320.0, 130.0], "intensity": 24.5, "radius": 1850.0, "falloff_exp": 6.0, "rgb": [162, 184, 212]},
            {"loc": [980.0,  360.0, 135.0], "intensity": 22.5, "radius": 1700.0, "falloff_exp": 6.0, "rgb": [200, 174, 142]},
            {"loc": [1560.0,   0.0,  45.0], "intensity": 24.0, "radius": 1750.0, "falloff_exp": 6.0, "rgb": [146, 178, 212]},
        ],
        "event_prop_yaw_deg": 180.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1900.0, 0.0, -240.0],
            "E_High": [320.0, 0.0, 0.0], "E_Center": [1460.0, 0.0, -240.0],
            "E_EventProp": [1495.0, 0.0, -240.0], "E_EventPropLookAt": [1295.0, 0.0, -240.0],
            "E_FlankA": [800.0, -490.0, -120.0], "E_FlankB": [820.0, 500.0, -110.0],
            "E_SpawnA": [1480.0, -340.0, -240.0], "E_SpawnB": [1480.0, 340.0, -240.0], "E_SpawnC": [820.0, 0.0, -120.0],
        },
    })

    # =========================================================================
    # M6: 矮拱密柱支护室 (Timber Grid Vault — 152m2, H=5.4m, +60 deg Turn!)
    # =========================================================================
    ex6 = (1380.0, 860.0, 0.0); eyaw6 = 60.0
    def sdf_m6(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 860.0, 140.0, -45.0, 565.0, 830.0, 850.0, 750.0, 750.0, 3.2)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        er = math.radians(eyaw6)
        d_out  = make_portal_sdf(x, y, z, (ex6[0] - 260.0 * math.cos(er), ex6[1] - 260.0 * math.sin(er)),
                                 (ex6[0] + 200.0 * math.cos(er), ex6[1] + 200.0 * math.sin(er)), 0.0, 0.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 100.0)

    def fl_m6(x, y):
        # Subtle worn mine floor undulations + slight raised pads under crib piers
        return 0.0, (0.76, 0.28, 0.28, 0.32)

    s6, sb6, in6 = extract_room_vdb_shell_v2("SM_CAV_T_M6_Shell", V2_SRC / "SM_CAV_T_M6_Shell.fbx",
                                             ((-360, 2140), (-1020, 1480), (-320, 860)), sdf_m6, lambda x, y: 0.0, ex6, eyaw6, 106)
    t6, tb6 = build_room_terrain_v2("M6", "SM_CAV_T_M6_Terrain", V2_SRC / "SM_CAV_T_M6_Terrain.fbx",
                                    -120, 1860, -820, 1180, fl_m6, ex6, eyaw6, sdf_m6, 106, macro_cm=10.6)
    sf6, sc6 = make_sampler(tb6, in6)
    rng6 = random.Random(1066)
    bm = bmesh.new()
    # 2x2 Authentic Heavy Load-Bearing Oak Log-Crib Piers (stepped masonry plinth + rubble base + vertical iron rods + ceiling lagging mats!)
    crib_pts = [(580.0, -240.0), (1140.0, -220.0), (580.0, 360.0), (1100.0, 340.0)]
    for pi, (cx, cy) in enumerate(crib_pts):
        fz_c = sf6(cx, cy)
        z_top = sc6(cx, cy, fz_c) + 28.0
        # Two-step battered dressed-stone masonry base buried -45 cm into bedrock!
        K12.add_box_ue(bm, (cx, cy, fz_c - 10.0), (168.0, 168.0, 68.0), mat_idx=0, bevel_cm=2.2)
        K12.add_box_ue(bm, (cx, cy, fz_c + 32.0), (144.0, 144.0, 26.0), mat_idx=0, bevel_cm=1.6)
        add_scree_cluster(bm, cx, cy, sf6, rng6, 6100 + pi * 23, count=5, r_min=75.0, r_max=115.0)
        # Stacked alternating heavy oak crib logs with subtle natural hand-hewn variation
        zc = fz_c + 54.0
        layer = 0
        while zc < z_top:
            if layer % 2 == 0:
                for oy in (-42.0, 42.0):
                    K12.add_box_ue(bm, (cx + rng6.uniform(-2, 2), cy + oy, zc), (128.0, 26.0, 26.0),
                                   rot_pyr=(0.0, rng6.uniform(-1.5, 1.5), 0.0), mat_idx=1, bevel_cm=0.7)
            else:
                for ox in (-42.0, 42.0):
                    K12.add_box_ue(bm, (cx + ox, cy + rng6.uniform(-2, 2), zc), (26.0, 128.0, 26.0),
                                   rot_pyr=(0.0, rng6.uniform(-1.5, 1.5), 0.0), mat_idx=1, bevel_cm=0.7)
            zc += 26.0; layer += 1
        # 4 Vertical Forged-Iron Corner Tie-Rods + 3 Clamping Straps locking the crib stack together!
        for sx in (-56.0, 56.0):
            for sy in (-56.0, 56.0):
                K12.add_beam_ue(bm, (cx + sx, cy + sy, fz_c + 34.0), (cx + sx, cy + sy, z_top - 25.0), 8.0, 8.0, mat_idx=3, bevel_cm=0.2)
        for hz in (fz_c + 150.0, fz_c + 310.0, min(z_top - 55.0, fz_c + 445.0)):
            K12.add_box_ue(bm, (cx, cy, hz), (136.0, 136.0, 12.0), mat_idx=3, bevel_cm=0.25)
        # Wide overhead timber ceiling-pressure cribbing mat wedged tight into the low karst slab roof!
        K12.add_box_ue(bm, (cx, cy, min(z_top - 32.0, 478.0)), (195.0, 195.0, 20.0), mat_idx=2, bevel_cm=0.6)
    # Heavy interlocking overhead oak tie-beams + diagonal knee braces + partial roof lagging!
    for (p0, p1) in [((580, -240), (1140, -220)), ((580, 360), (1100, 340)), ((580, -240), (580, 360)), ((1140, -220), (1100, 340))]:
        K12.add_beam_ue(bm, (p0[0], p0[1], 448.0), (p1[0], p1[1], 448.0), 30.0, 32.0, mat_idx=1, bevel_cm=0.7)
    for lx in (720.0, 860.0, 1000.0):
        K12.add_beam_ue(bm, (lx, -230.0, 468.0), (lx, 350.0, 468.0), 26.0, 11.0, mat_idx=2, bevel_cm=0.35)
    k6, kb6 = export_kit(bm, "M6", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], sf6)
    add_h6, fin_h6 = make_hism_builder(sf6, kb6)
    # Perimeter timber storage, shoring jacks, barrels, crates & rubble!
    add_h6("log_pile", 860.0, -565.0, 8.0, 0.82); add_h6("shoring_prop", 1460.0, -145.0, -35.0, 0.92)
    add_h6("shoring_prop", 345.0, 460.0, 48.0, 0.90); add_h6("crate_a", 730.0, -565.0, -12.0, 0.94)
    add_h6("barrel", 995.0, -545.0, 30.0, 0.98); add_h6("crate_b", 445.0, 560.0, 22.0, 0.92)
    add_h6("sack", 535.0, 595.0, -15.0, 0.95); add_h6("rope", 1365.0, -320.0, 42.0, 0.95)
    add_h6("bucket", 1250.0, -345.0, -20.0, 0.96); add_h6("hammer", 690.0, -190.0, 35.0, 1.0, 1.0)
    add_h6("log_pile", 1425.0, 40.0, -68.0, 0.78); add_h6("crate_b", 1335.0, 145.0, -24.0, 0.90)
    for rx, ry in [(340, -380), (620, -580), (1220, -490), (1490, -220), (1480, 220), (640, 660), (350, 520)]:
        add_h6("rubble_a" if rx % 200 < 100 else "rubble_b", rx, ry, rng6.uniform(-180, 180), rng6.uniform(0.70, 1.05), -6.0)
    audits.append(audit_room_v2("M6", sb6, in6, tb6, kb6, ex6, eyaw6, [(320, 0, 0), (860, 60, 0), (860, -420, 0), (1220, 640, 0)]))
    rooms.append({
        "id": "M6_TimberGridVault", "code": "M6", "name": "矮拱密柱支护室", "tier": "compact", "area_m2": 152,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex6), "yaw": eyaw6},
        "bounds_min": s6["min_cm"], "bounds_max": s6["max_cm"],
        "meshes": [{"key": "shell", "meta": s6, "solid": True}, {"key": "terrain", "meta": t6, "solid": True}, {"key": "kit", "meta": k6, "solid": True}],
        "his_instances": fin_h6("M6"),
        "lights": [
            {"loc": [860.0,   60.0, 290.0], "intensity": 25.0, "radius": 1680.0, "falloff_exp": 6.0, "rgb": [206, 176, 142]},
            {"loc": [420.0,  -40.0, 265.0], "intensity": 20.5, "radius": 1450.0, "falloff_exp": 6.0, "rgb": [158, 180, 208]},
            {"loc": [1220.0, 520.0, 275.0], "intensity": 21.5, "radius": 1520.0, "falloff_exp": 6.0, "rgb": [174, 190, 212]},
        ],
        "event_prop_yaw_deg": 175.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1320.0, 760.0, 0.0],
            "E_Center": [860.0, 60.0, 0.0], "E_EventProp": [850.0, 60.0, 0.0], "E_EventPropLookAt": [650.76, 77.43, 0.0],
            "E_FlankA": [860.0, -450.0, 0.0], "E_FlankB": [380.0, 440.0, 0.0],
            "E_High": [860.0, 60.0, 60.0], "E_SpawnA": [1320.0, -160.0, 0.0], "E_SpawnB": [860.0, -440.0, 0.0], "E_SpawnC": [860.0, 560.0, 0.0],
        },
    })

    # =========================================================================
    # M7: 矿渣筛分双翼厅 (Twin-Wing Sluice Chamber — 210m2, H=8.2m)
    # =========================================================================
    ex7 = (2020.0, 0.0, 0.0)
    def sdf_m7(x, y, z):
        d_ctr  = VDB.sdf_chamber_dome(x, y, z, 1010.0, 0.0, -45.0, 840.0, 970.0, 970.0, 540.0, 540.0, 2.2)
        d_wing = VDB.sdf_chamber_dome(x, y, z, 1010.0, 0.0, -45.0, 700.0, 580.0, 580.0, 940.0, 940.0, 2.3)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1760.0, 0.0), (2220.0, 0.0), 0.0, 0.0)
        return VDB.smin_poly(VDB.smin_poly(d_ctr, d_wing, 130.0), np.minimum(d_in, d_out), 110.0)

    def fl_m7(x, y):
        # Subtle haulage trough along central spine + raised gravel slag heaps along West (-Y) sluice mouth!
        m_slag = smoothstep(-480.0, -760.0, y) * (1.0 - smoothstep(260.0, 440.0, abs(x - 1010.0)))
        z_slag = 24.0 * m_slag
        return z_slag, (0.76 - 0.30 * m_slag, 0.32 + 0.38 * m_slag, 0.24, 0.30 + 0.45 * m_slag)

    s7, sb7, in7 = extract_room_vdb_shell_v2("SM_CAV_T_M7_Shell", V2_SRC / "SM_CAV_T_M7_Shell.fbx",
                                             ((-360, 2440), (-1280, 1280), (-320, 1140)), sdf_m7, lambda x, y: fl_m7(x, y)[0], ex7, 0.0, 107)
    t7, tb7 = build_room_terrain_v2("M7", "SM_CAV_T_M7_Terrain", V2_SRC / "SM_CAV_T_M7_Terrain.fbx",
                                    -120, 2140, -1080, 1080, fl_m7, ex7, 0.0, sdf_m7, 107, macro_cm=9.8)
    sf7, sc7 = make_sampler(tb7, in7)
    rng7 = random.Random(1077)
    bm = bmesh.new()
    # Central Narrow-Gauge Spur Rail Line branching from Entry (220,0) -> West Sluice Loading Bay (1010, -450)!
    pts_m7 = []
    for k in range(18):
        t = k / 17.0; u = 1.0 - t
        p0, p1, p2, p3 = Vector((220, -25, 0)), Vector((660, -25, 0)), Vector((940, -180, 0)), Vector((1010, -440, 0))
        pts_m7.append((u**3)*p0 + 3*(u**2)*t*p1 + 3*u*(t**2)*p2 + (t**3)*p3)
    for k in range(len(pts_m7) - 1):
        pa, pb = pts_m7[k], pts_m7[k + 1]
        dv = (pb - pa).normalized(); lat = Vector((-dv.y, dv.x, 0.0))
        for sr in (-44.0, 44.0):
            ax, ay = pa.x + lat.x * sr, pa.y + lat.y * sr
            bx, by = pb.x + lat.x * sr, pb.y + lat.y * sr
            K12.add_beam_ue(bm, (ax, ay, sf7(ax, ay) + 5.0), (bx, by, sf7(bx, by) + 5.0), 4.6, 5.0, mat_idx=3, bevel_cm=0.2)
        smx, smy = 0.5 * (pa.x + pb.x), 0.5 * (pa.y + pb.y)
        z_sl_l = sf7(smx - lat.x * 72.0, smy - lat.y * 72.0)
        z_sl_r = sf7(smx + lat.x * 72.0, smy + lat.y * 72.0)
        z_sl_c = sf7(smx, smy)
        z_sl_m = min(z_sl_l, z_sl_r, z_sl_c) + 0.6
        K12.add_beam_ue(bm, (smx - lat.x * 74.0, smy - lat.y * 74.0, z_sl_m),
                        (smx + lat.x * 74.0, smy + lat.y * 74.0, z_sl_m), 14.0, 11.5, mat_idx=4, bevel_cm=0.35)
    # West (-Y) HERO Industrial Ore-Sorting Sluice Hoppers, Slatted Grizzly Chutes & Overhead Winch Gantry!
    for ox in (790.0, 1010.0, 1230.0):
        fz_h = sf7(ox, -745.0)
        # Heavy oak bunker frame + iron collar bands + angled timber ore hopper box
        K12.add_box_ue(bm, (ox, -755.0, fz_h + 70.0), (175.0, 145.0, 145.0), mat_idx=1, bevel_cm=0.7)
        K12.add_box_ue(bm, (ox, -755.0, fz_h + 132.0), (184.0, 154.0, 12.0), mat_idx=3, bevel_cm=0.3)
        K12.add_box_ue(bm, (ox, -755.0, fz_h + 45.0),  (184.0, 154.0, 12.0), mat_idx=3, bevel_cm=0.3)
        # Angled slatted iron-and-oak grizzly rock-screening chute projecting forward to Y = -575!
        K12.add_box_ue(bm, (ox, -645.0, fz_h + 115.0), (140.0, 175.0, 14.0), rot_pyr=(0.0, 0.0, 26.0), mat_idx=2, bevel_cm=0.4)
        for gx in (-54.0, -27.0, 0.0, 27.0, 54.0):
            K12.add_beam_ue(bm, (ox + gx, -720.0, fz_h + 158.0), (ox + gx, -575.0, fz_h + 90.0), 4.5, 6.0, mat_idx=3, bevel_cm=0.15)
        add_scree_cluster(bm, ox, -560.0, sf7, rng7, 7100 + int(ox), count=4, r_min=15.0, r_max=68.0)
    # Overhead timber gantry beam spanning the West Ore-Sorting Wing + hanging iron chain!
    for gx in (675.0, 1345.0):
        fz_g = sf7(gx, -640.0)
        K12.add_box_ue(bm, (gx, -640.0, fz_g - 6.0), (46.0, 46.0, 56.0), mat_idx=0, bevel_cm=1.6)
        K12.add_beam_ue(bm, (gx, -640.0, fz_g + 12.0), (gx, -640.0, 395.0), 26.0, 26.0, mat_idx=1, bevel_cm=0.7)
        K12.add_box_ue(bm, (gx, -640.0, fz_g + 18.0), (33.0, 33.0, 12.0), mat_idx=3, bevel_cm=0.3)
    K12.add_beam_ue(bm, (660.0, -640.0, 400.0), (1360.0, -640.0, 400.0), 28.0, 32.0, mat_idx=1, bevel_cm=0.7)
    K12.add_chain_span(bm, (1010.0, -620.0, 395.0), (1010.0, -620.0, 195.0), link_r=4.2, segs=6, mat_idx=3, sag_cm=0.0)
    # East (+Y) Elevated +90cm Timber Combat Platform: Staggered Planks + Cross-Bracing + Stone Plinths + Dual Solid Stairs!
    K12.add_box_ue(bm, (1010.0, 665.0, 76.0), (620.0, 415.0, 10.0), mat_idx=1, bevel_cm=0.4)  # Under-deck joists/sheathing
    for pi in range(20):
        px = lerp(705.0, 1315.0, (pi + 0.5) / 20.0)
        K12.add_box_ue(bm, (px, 665.0 + rng7.uniform(-3, 3), 85.0 + rng7.uniform(-0.5, 0.5)),
                       (29.0, rng7.uniform(416.0, 428.0), 8.0), mat_idx=2, bevel_cm=0.35)
    for px in (720.0, 1010.0, 1300.0):
        for py in (470.0, 845.0):
            fz_p = sf7(px, py)
            K12.add_box_ue(bm, (px, py, fz_p - 8.0), (44.0, 44.0, 52.0), mat_idx=0, bevel_cm=1.5)
            K12.add_beam_ue(bm, (px, py, fz_p + 10.0), (px, py, 82.0), 24.0, 24.0, mat_idx=1, bevel_cm=0.6)
            K12.add_box_ue(bm, (px, py, fz_p + 16.0), (30.0, 30.0, 10.0), mat_idx=3, bevel_cm=0.25)
    # Diagonal X-bracing under front platform face!
    K12.add_beam_ue(bm, (720.0, 470.0, sf7(720, 470) + 12.0), (1010.0, 470.0, 74.0), 12.0, 12.0, mat_idx=1, bevel_cm=0.3)
    K12.add_beam_ue(bm, (1010.0, 470.0, sf7(1010, 470) + 12.0), (1300.0, 470.0, 74.0), 12.0, 12.0, mat_idx=1, bevel_cm=0.3)
    # Dual solid enclosed 6-step timber staircases (Entry-side & Exit-side) + railings!
    for side_s, x_st0, x_st1 in [(-1.0, 520.0, 700.0), (1.0, 1500.0, 1320.0)]:
        for si in range(6):
            sx = lerp(x_st0, x_st1, (si + 0.5) / 6.0); sz = (si + 1) * 15.0
            K12.add_box_ue(bm, (sx, 580.0, 0.5 * sz - 12.0), (34.0, 224.0, sz + 24.0), mat_idx=1, bevel_cm=0.4)
            K12.add_box_ue(bm, (sx, 580.0, sz - 2.0), (35.0, 228.0, 6.0), mat_idx=2, bevel_cm=0.3)
    K12.add_beam_ue(bm, (710.0, 462.0, 180.0), (1310.0, 462.0, 180.0), 12.0, 13.0, mat_idx=1, bevel_cm=0.35)
    K12.add_beam_ue(bm, (710.0, 462.0, 134.0), (1310.0, 462.0, 134.0), 9.0, 10.0, mat_idx=1, bevel_cm=0.25)
    for px in (720.0, 1010.0, 1300.0):
        K12.add_beam_ue(bm, (px, 462.0, 82.0), (px, 462.0, 190.0), 15.0, 15.0, mat_idx=1, bevel_cm=0.4)
        K12.add_box_ue(bm, (px, 462.0, 180.0), (19.0, 19.0, 11.0), mat_idx=3, bevel_cm=0.2)
    k7, kb7 = export_kit(bm, "M7", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron", "RailSleeper"], sf7)
    add_h7, fin_h7 = make_hism_builder(sf7, kb7)
    add_r8_stalactites_hism(add_h7, [(560, -340), (1460, -340), (560, 340), (1460, 340), (1010, -320), (1010, 280)], sf7, sc7, rng7)
    # Hero Parked Ore Cart at West sluice loading mouth + platform supplies & industrial slag mounds!
    add_h7("ore_cart", 1010.0, -455.0, 90.0, 0.95, 0.0)
    add_h7("gravel_screen", 645.0, -560.0, 22.0, 0.85)
    add_h7("crate_a", 845.0, 770.0, 10.0, 0.90, z_override=90.0); add_h7("barrel", 1190.0, 775.0, -25.0, 0.96, z_override=90.0)
    add_h7("sack", 935.0, 795.0, 40.0, 0.92, z_override=90.0); add_h7("rope", 1095.0, 735.0, 18.0, 0.92, z_override=90.0)
    add_h7("log_pile", 460.0, -395.0, 18.0, 0.78); add_h7("barrel", 1555.0, -355.0, -35.0, 0.98)
    add_h7("crate_b", 1645.0, -280.0, 14.0, 0.92); add_h7("shovel", 875.0, -485.0, -28.0, 1.0)
    add_h7("pickaxe", 1150.0, -490.0, 45.0, 1.05); add_h7("bucket", 685.0, 415.0, 12.0, 0.95)
    for rx, ry in [(790, -560), (1010, -560), (1230, -560), (420, 390), (1580, 410), (1540, -420), (460, -420)]:
        add_h7("rubble_a" if rx % 200 < 100 else "rubble_b", rx, ry, rng7.uniform(-180, 180), rng7.uniform(0.75, 1.15), -6.0)
    audits.append(audit_room_v2("M7", sb7, in7, tb7, kb7, ex7, 0.0, [(400, 0, 0), (1010, 0, 0), (1010, -480, 0), (1010, 660, 92)]))
    rooms.append({
        "id": "M7_TwinAlcoveSluice", "code": "M7", "name": "矿渣筛分双翼厅", "tier": "standard", "area_m2": 210,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex7), "yaw": 0.0},
        "bounds_min": s7["min_cm"], "bounds_max": s7["max_cm"],
        "meshes": [{"key": "shell", "meta": s7, "solid": True}, {"key": "terrain", "meta": t7, "solid": True}, {"key": "kit", "meta": k7, "solid": True}],
        "his_instances": fin_h7("M7"),
        "lights": [
            {"loc": [1010.0,    0.0, 310.0], "intensity": 24.5, "radius": 1950.0, "falloff_exp": 6.0, "rgb": [172, 190, 214]},
            {"loc": [1010.0,  620.0, 290.0], "intensity": 22.5, "radius": 1620.0, "falloff_exp": 6.0, "rgb": [210, 178, 142]},
            {"loc": [1010.0, -540.0, 250.0], "intensity": 22.5, "radius": 1580.0, "falloff_exp": 6.0, "rgb": [152, 180, 212]},
        ],
        "event_prop_yaw_deg": 175.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1940.0, 0.0, 0.0],
            "E_Center": [1010.0, 0.0, 0.0], "E_EventProp": [1040.0, 110.0, 0.0], "E_EventPropLookAt": [840.76, 127.43, 0.0],
            "E_FlankA": [1010.0, -480.0, 0.0], "E_High": [1010.0, 665.0, 92.0],
            "E_FlankB": [1520.0, -240.0, 0.0], "E_SpawnA": [1010.0, 665.0, 92.0], "E_SpawnB": [1010.0, -460.0, 0.0], "E_SpawnC": [1560.0, 0.0, 0.0],
        },
    })

    # =========================================================================
    # M8: 螺旋下沉岩龛洞 (Helical Karst Descent — 230m2, H=11.5m, ΔZ=-220cm +90°!)
    # =========================================================================
    ex8 = (1020.0, 1080.0, -220.0); eyaw8 = 90.0
    def sdf_m8(x, y, z):
        d_main = VDB.sdf_chamber_dome(x, y, z, 940.0, 120.0, -265.0, 990.0, 970.0, 970.0, 910.0, 970.0, 2.1)
        d_in   = make_portal_sdf(x, y, z, (-200.0, 0.0), (260.0, 0.0), 0.0, 0.0)
        d_out  = make_portal_sdf(x, y, z, (1020.0, 820.0), (1020.0, 1280.0), -220.0, -220.0)
        return VDB.smin_poly(d_main, np.minimum(d_in, d_out), 120.0)

    def fl_m8(x, y):
        cx, cy = 940.0, 120.0
        r = math.hypot(x - cx, y - cy)
        # Shift branch cut into solid NW rock wall at +138 deg -> ZERO vertical cliff jump near Entry (y=0)!
        ang = math.degrees(math.atan2(y - cy, x - cx))  # -180..+180
        # Map continuous CCW arc: Entry (~-173 deg) -> South (-90) -> East (0) -> Exit (+85 deg)
        # Angles in (+138..+180) wrap cleanly into (-222..-180) so NW entry shoulder stays smooth at Z=0!
        ang_u = (ang - 360.0) if ang > 138.0 else ang
        # Smooth organic rock shoulder transition between Exit (+85 deg, Z=-220) and NW wall (+138 deg, Z=0)
        if ang_u > 85.0:
            t_back = smoothstep(92.0, 136.0, ang_u)
            z_ramp = lerp(-220.0, 0.0, t_back)
        else:
            t_arc = clamp((ang_u + 172.0) / 257.0, 0.0, 1.0)
            z_ramp = lerp(0.0, -220.0, t_arc)
        m_ramp = smoothstep(385.0, 485.0, r)
        z = lerp(-220.0, z_ramp, m_ramp)
        return z, (0.72, 0.28, 0.30 + 0.34 * (1.0 - m_ramp), 0.34 + 0.30 * (1.0 - m_ramp))

    s8, sb8, in8 = extract_room_vdb_shell_v2("SM_CAV_T_M8_Shell", V2_SRC / "SM_CAV_T_M8_Shell.fbx",
                                             ((-360, 2240), (-1200, 1560), (-540, 1280)), sdf_m8, lambda x, y: fl_m8(x, y)[0], ex8, eyaw8, 108)
    t8, tb8 = build_room_terrain_v2("M8", "SM_CAV_T_M8_Terrain", V2_SRC / "SM_CAV_T_M8_Terrain.fbx",
                                    -120, 2040, -980, 1240, fl_m8, ex8, eyaw8, sdf_m8, 108, macro_cm=9.4)
    sf8, sc8 = make_sampler(tb8, in8)
    rng8 = random.Random(1088)
    bm = bmesh.new()
    # Continuous Clean Amphitheater Stone Retaining Ring (FIXED: stops cleanly at Exit opening, ZERO stray beam!)
    cx, cy = 940.0, 120.0
    n_arc = 24
    for k in range(n_arc):
        # Arc runs cleanly from Entry ramp (-162 deg) around South/East to Exit stair opening (+42 deg)
        # Leaving ONE clean wide shortcut staircase opening at South (-78..-56 deg -> k=9,10) and wide open Exit mouth (+42..+120 deg)!
        if k in (9, 10):
            continue
        a0 = math.radians(lerp(-162.0, 42.0, k / n_arc))
        a1 = math.radians(lerp(-162.0, 42.0, (k + 1) / n_arc))
        t0 = clamp((math.degrees(a0) + 172.0) / 256.0, 0.0, 1.0)
        t1 = clamp((math.degrees(a1) + 172.0) / 256.0, 0.0, 1.0)
        z0, z1 = lerp(0.0, -220.0, t0), lerp(0.0, -220.0, t1)
        p0x, p0y = cx + 445.0 * math.cos(a0), cy + 445.0 * math.sin(a0)
        p1x, p1y = cx + 445.0 * math.cos(a1), cy + 445.0 * math.sin(a1)
        h_wall = max(48.0, 0.5 * (z0 + z1) - (-255.0))
        K12.add_beam_ue(bm, (p0x, p0y, -255.0 + h_wall * 0.5), (p1x, p1y, -255.0 + h_wall * 0.5), 48.0, h_wall, mat_idx=0, bevel_cm=1.6)
        K12.add_beam_ue(bm, (p0x, p0y, z0 + 8.0), (p1x, p1y, z1 + 8.0), 30.0, 15.0, mat_idx=1, bevel_cm=0.5)
    # Stepped dressed-stone end-buttress piers with weathered oak cap slabs (ZERO black Lego iron blocks!)
    for end_ang_d in (-162.0, -86.0, -58.0, 42.0):
        ar = math.radians(end_ang_d)
        px, py = cx + 445.0 * math.cos(ar), cy + 445.0 * math.sin(ar)
        tz = lerp(0.0, -220.0, clamp((end_ang_d + 172.0) / 256.0, 0.0, 1.0))
        h_p = max(62.0, tz + 26.0 - (-255.0))
        K12.add_box_ue(bm, (px, py, -255.0 + 0.5 * h_p), (66.0, 66.0, h_p), rot_pyr=(0.0, end_ang_d, 0.0), mat_idx=0, bevel_cm=2.0)
        K12.add_box_ue(bm, (px, py, tz + 26.0), (72.0, 72.0, 14.0), rot_pyr=(0.0, end_ang_d, 0.0), mat_idx=1, bevel_cm=0.8)
    # Rounded natural quarry cliff buttresses breaking up the NW +98..+136 deg transition slope!
    for bi, (ang_nw, r_nw, sx_n, sy_n, sz_n) in enumerate([
        (104.0, 615.0, 125.0, 105.0, 135.0),
        (120.0, 605.0, 140.0, 115.0, 155.0),
        (136.0, 620.0, 130.0, 108.0, 145.0),
    ]):
        arn = math.radians(ang_nw)
        bxn, byn = cx + r_nw * math.cos(arn), cy + r_nw * math.sin(arn)
        VTUN.add_rounded_boulder_ue(bm, (bxn, byn, sf8(bxn, byn, -120.0) - 22.0), (sx_n, sy_n, sz_n), 8500 + bi * 29, mat_idx=0)
    # Solid Enclosed Shortcut Stone Steps descending from South ramp (-72 deg, Z=-95) into sunken pit (Z=-220)!
    ang_s = math.radians(-72.0)
    for si in range(8):
        r_st = lerp(455.0, 255.0, (si + 0.5) / 8.0)
        sz = lerp(-92.0, -220.0, (si + 1) / 8.0)
        h_st = sz - (-255.0)
        K12.add_box_ue(bm, (cx + r_st * math.cos(ang_s), cy + r_st * math.sin(ang_s), -255.0 + 0.5 * h_st),
                       (34.0, 220.0, h_st), rot_pyr=(0.0, -72.0, 0.0), mat_idx=0, bevel_cm=1.2)
        K12.add_box_ue(bm, (cx + r_st * math.cos(ang_s), cy + r_st * math.sin(ang_s), sz - 2.0),
                       (12.0, 224.0, 7.0), rot_pyr=(0.0, -72.0, 0.0), mat_idx=1, bevel_cm=0.3)
    # 5 VDB-Raycast Grounded Battered Outer-Cliff Timber Shoring Ribs + Curved 2-Segment Waler Rails:
    # Measures exact real OpenVDB rock radius at every rib & midpoint so NO timber joint or waler beam EVER
    # clips into rock wall bumps, while horizontal oak blocking struts wedge each post solidly into the cliff!
    def probe_m8_wall_r(ang_deg: float, z_base_est: float) -> float:
        ar_p = math.radians(ang_deg)
        rdir = Vector((math.cos(ar_p), math.sin(ar_p), 0.0))
        rs = []
        for dz in (55.0, 165.0, 275.0):
            hw, _, _, _ = in8.ray_cast(Vector((cx, cy, z_base_est + dz)), rdir, 1250.0)
            if hw is not None:
                rs.append(math.hypot(hw.x - cx, hw.y - cy))
        return min(rs) if rs else 860.0

    rib_joints = []
    for ang_b in (-135.0, -90.0, -45.0, 0.0, 40.0):
        ar = math.radians(ang_b)
        ca, sa = math.cos(ar), math.sin(ar)
        fz_est = sf8(cx + 760.0 * ca, cy + 760.0 * sa, -100.0)
        r_wall = probe_m8_wall_r(ang_b, fz_est)
        # Stand post cleanly IN FRONT of the rock wall (ZERO wall clipping through joints!)
        r_base = clamp(r_wall - 68.0, 690.0, 770.0)
        r_top  = clamp(r_wall - 44.0, 710.0, 792.0)
        bx, by = cx + r_base * ca, cy + r_base * sa
        fz_b = sf8(bx, by, fz_est)
        tx, ty = cx + r_top * ca, cy + r_top * sa
        tz = fz_b + 282.0
        K12.add_box_ue(bm, (bx, by, fz_b - 8.0), (54.0, 54.0, 58.0), rot_pyr=(0.0, ang_b, 0.0), mat_idx=0, bevel_cm=1.6)
        K12.add_beam_ue(bm, (bx, by, fz_b + 12.0), (tx, ty, tz), 26.0, 26.0, mat_idx=1, bevel_cm=0.7)
        # Forged iron shoe collar & upper knee splice collar cleanly proud of rock!
        K12.add_box_ue(bm, (bx, by, fz_b + 18.0), (34.0, 34.0, 12.0), rot_pyr=(0.0, ang_b, 0.0), mat_idx=3, bevel_cm=0.3)
        K12.add_box_ue(bm, (tx, ty, tz - 12.0), (34.0, 34.0, 22.0), rot_pyr=(0.0, ang_b, 0.0), mat_idx=3, bevel_cm=0.3)
        # Horizontal oak blocking struts wedging the post back solidly INTO living bedrock!
        r_emb = r_wall + 55.0
        for z_st in (tz - 18.0, tz - 128.0):
            t_s = clamp((z_st - fz_b) / 282.0, 0.0, 1.0)
            r_cur = lerp(r_base, r_top, t_s)
            K12.add_beam_ue(bm, (cx + r_cur * ca, cy + r_cur * sa, z_st),
                            (cx + r_emb * ca, cy + r_emb * sa, z_st), 20.0, 20.0, mat_idx=1, bevel_cm=0.5)
        # Heavy angled upper cap timber bracing cleanly up into the sloped overhang
        ux, uy = cx + (r_top - 115.0) * ca, cy + (r_top - 115.0) * sa
        cz_u = sc8(ux, uy, fz_b)
        K12.add_beam_ue(bm, (tx, ty, tz - 10.0), (ux, uy, min(tz + 145.0, cz_u + 18.0)), 22.0, 22.0, mat_idx=1, bevel_cm=0.6)
        add_scree_cluster(bm, bx, by, sf8, rng8, 8200 + int(abs(ang_b)), count=3, r_min=22.0, r_max=50.0)
        rib_joints.append((ang_b, r_top, tx, ty, tz - 18.0, fz_b))
    # 2-Segment Curved Timber Waler Rails with VDB-probed midpoint clearance + forged-iron splice plates!
    for ri in range(len(rib_joints) - 1):
        a0, r0_t, x0_t, y0_t, z0_t, fz0 = rib_joints[ri]
        a1, r1_t, x1_t, y1_t, z1_t, fz1 = rib_joints[ri + 1]
        am = 0.5 * (a0 + a1)
        arm = math.radians(am)
        r_wm = probe_m8_wall_r(am, 0.5 * (fz0 + fz1))
        # Ensure midpoint bows INWARD of the curved rock wall (at least 46 cm clear -> ZERO wall poke-through!)
        r_mid = min(0.5 * (r0_t + r1_t) + 14.0, r_wm - 46.0)
        xm, ym = cx + r_mid * math.cos(arm), cy + r_mid * math.sin(arm)
        zm = 0.5 * (z0_t + z1_t)
        for z_off_w, tw, th in ((0.0, 20.0, 24.0), (-110.0, 16.0, 18.0)):
            pA = (x0_t, y0_t, z0_t + z_off_w)
            pM = (xm,   ym,   zm   + z_off_w)
            pB = (x1_t, y1_t, z1_t + z_off_w)
            K12.add_beam_ue(bm, pA, pM, tw, th, mat_idx=1, bevel_cm=0.5)
            K12.add_beam_ue(bm, pM, pB, tw, th, mat_idx=1, bevel_cm=0.5)
            K12.add_box_ue(bm, pM, (tw + 8.0, tw + 8.0, th + 6.0), rot_pyr=(0.0, am, 0.0), mat_idx=3, bevel_cm=0.25)
            # Rear blocking wedge pinning the waler splice solidly against the cliff face
            K12.add_beam_ue(bm, pM, (cx + (r_wm + 48.0) * math.cos(arm), cy + (r_wm + 48.0) * math.sin(arm), zm + z_off_w),
                            16.0, 16.0, mat_idx=1, bevel_cm=0.4)
    # Central Sunken Pit Survey / Hoist Stone Plinth + 4 Dramatic Hanging Iron Chains + 12 Karst Stalactites (ZERO neon crystals!)
    fz_p0 = sf8(cx, cy, -220.0)
    K12.add_oct_prism_ue(bm, cx, cy, fz_p0 - 40.0, fz_p0 + 38.0, 125.0, 110.0, segs=8, mat_idx=0)
    K12.add_beam_ue(bm, (cx - 48.0, cy, fz_p0 + 30.0), (cx - 48.0, cy, fz_p0 + 210.0), 20.0, 20.0, mat_idx=1, bevel_cm=0.5)
    K12.add_beam_ue(bm, (cx + 48.0, cy, fz_p0 + 30.0), (cx + 48.0, cy, fz_p0 + 210.0), 20.0, 20.0, mat_idx=1, bevel_cm=0.5)
    K12.add_beam_ue(bm, (cx - 65.0, cy, fz_p0 + 205.0), (cx + 65.0, cy, fz_p0 + 205.0), 24.0, 24.0, mat_idx=1, bevel_cm=0.5)
    K12.add_box_ue(bm, (cx, cy, fz_p0 + 145.0), (105.0, 36.0, 36.0), mat_idx=3, bevel_cm=0.4)  # Iron winch drum
    for ch_a in (-130.0, -40.0, 45.0, 145.0):
        ar = math.radians(ch_a)
        hx, hy = cx + 260.0 * math.cos(ar), cy + 260.0 * math.sin(ar)
        cz_h = sc8(hx, hy, -220.0)
        K12.add_chain_span(bm, (hx, hy, cz_h + 25.0), (hx, hy, max(120.0, cz_h - 320.0)), link_r=4.6, segs=6, mat_idx=3, sag_cm=0.0)
    k8, kb8 = export_kit(bm, "M8", ["MineRock", "DarkWood", "DeckPlank", "ScaleIron"], sf8)
    add_h8, fin_h8 = make_hism_builder(sf8, kb8)
    add_r8_stalactites_hism(add_h8, [(cx + 480 * math.cos(math.radians(a)), cy + 480 * math.sin(math.radians(a))) for a in range(0, 360, 36)], sf8, sc8, rng8, min_clear=360.0, allow_hero=True)
    # Grounded amphitheater & helical ramp mine clutter + scree (ashlar_stack moved clear of NW boulders -> ZERO clipping!)
    add_h8("crate_a", cx + 215.0, cy + 115.0, 22.0, 0.92); add_h8("barrel", cx - 225.0, cy - 115.0, -30.0, 0.98)
    add_h8("rope", cx + 105.0, cy - 215.0, 40.0, 0.96); add_h8("bucket", cx - 145.0, cy + 205.0, -15.0, 0.96)
    add_h8("pickaxe", cx + 195.0, cy - 145.0, 55.0, 1.05); add_h8("log_pile", cx + 665.0, cy - 295.0, 72.0, 0.78)
    add_h8("crate_b", cx - 235.0, cy - 665.0, 18.0, 0.92); add_h8("barrel", cx - 125.0, cy - 710.0, -25.0, 0.98)
    add_h8("sack", cx + 525.0, cy + 545.0, 32.0, 0.95); add_h8("ashlar_stack", cx + 385.0, cy + 625.0, 22.0, 0.85)
    for ang_r in range(-150, 180, 42):
        ar = math.radians(ang_r)
        add_h8("rubble_a" if ang_r % 84 < 42 else "rubble_b", cx + 780.0 * math.cos(ar), cy + 780.0 * math.sin(ar), rng8.uniform(-180, 180), rng8.uniform(0.75, 1.15), -6.0)
        if ang_r % 84 == 0:
            add_h8("stone_rub", cx + 380.0 * math.cos(ar), cy + 380.0 * math.sin(ar), rng8.uniform(-180, 180), 0.95, -5.0)
    audits.append(audit_room_v2("M8", sb8, in8, tb8, kb8, ex8, eyaw8, [(300, 0, 0), (940, -560, -85), (1560, 120, -155), (940, 120, -220), (1020, 760, -220)]))
    rooms.append({
        "id": "M8_HelicalKarstDescent", "code": "M8", "name": "螺旋下沉岩龛洞", "tier": "vertical", "area_m2": 230,
        "entry_socket": {"pos": [0.0, 0.0, 0.0], "yaw": 0.0}, "exit_socket": {"pos": list(ex8), "yaw": eyaw8},
        "bounds_min": s8["min_cm"], "bounds_max": s8["max_cm"],
        "meshes": [{"key": "shell", "meta": s8, "solid": True}, {"key": "terrain", "meta": t8, "solid": True}, {"key": "kit", "meta": k8, "solid": True}],
        "his_instances": fin_h8("M8"),
        "lights": [
            {"loc": [940.0,  120.0, 190.0], "intensity": 21.5, "radius": 1880.0, "falloff_exp": 6.1, "rgb": [146, 178, 212]},
            {"loc": [720.0, -560.0, 215.0], "intensity": 19.5, "radius": 1480.0, "falloff_exp": 6.2, "rgb": [204, 176, 144]},
            {"loc": [1520.0, 180.0, 120.0], "intensity": 19.5, "radius": 1480.0, "falloff_exp": 6.2, "rgb": [162, 184, 212]},
            {"loc": [940.0,  120.0, 680.0], "intensity": 17.5, "radius": 1820.0, "falloff_exp": 6.0, "rgb": [132, 166, 208]},
        ],
        "event_prop_yaw_deg": -135.0,
        "event_anchors": {
            "E_EntryTrigger": [220.0, 0.0, 0.0], "E_ExitGate": [1020.0, 980.0, -220.0],
            "E_Center": [940.0, 315.0, -220.0], "E_EventProp": [1010.0, 575.0, -220.0], "E_EventPropLookAt": [868.58, 433.58, -220.0],
            "E_FlankA": [940.0, -560.0, -85.0], "E_FlankB": [1560.0, 120.0, -155.0],
            "E_High": [360.0, -260.0, -18.0], "E_SpawnA": [1120.0, 140.0, -220.0], "E_SpawnB": [1520.0, 220.0, -165.0], "E_SpawnC": [1020.0, 680.0, -220.0],
        },
    })

    return rooms, audits


def main():
    t0 = time.time()
    rooms, audits = build_all_8_rooms_v2()
    failed = [a for a in audits if not a["pass"]]
    rep = {"elapsed_sec": round(time.time() - t0, 1), "total_rooms": len(audits), "failed_count": len(failed), "audits": audits}
    (PROD_OUT / "transition_rooms_v2_bvh_audit.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    plan = {"batch": "QuarryCavern-TransitionRooms-V2-AAA", "rooms": rooms}
    (V2_SRC / "transition-rooms-v2-plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ROOMS_V2_AAA_BLENDER_OK | rooms={len(rooms)} | failed={len(failed)} | sec={rep['elapsed_sec']}")
    for a in audits:
        print(f"  [ROOM-V2] {a['room']} | leaks={a['open_leaks']} bf={a['backface_hits']} | hr={a['min_headroom_cm']}cm | seam={a['entry_z_err_cm']}/{a['exit_z_err_cm']}cm | {'PASS' if a['pass'] else 'FAIL'}")
    if failed:
        raise RuntimeError(f"Rooms V2 BVH audit failed on {len(failed)} rooms: {failed}")


if __name__ == "__main__":
    main()
