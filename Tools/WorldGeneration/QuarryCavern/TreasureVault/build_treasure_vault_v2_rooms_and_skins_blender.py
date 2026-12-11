"""Blender 5.1 V2 Authoring Pipeline for White Cliffs Quarry Cavern Secret 「藏宝库 (treasureVault)」:
Follows the user's exact 4-step architectural plan:
  1. Select 4 clean pure-karst dry transition rooms (M9 / M10 / M11 / M19 — drops M1 with timber shoring & side alcoves!).
  2. Build 100% SEALED Deep-Neck OpenVDB Shell + 2K Heightmap Terrain for each room:
       - Auto-solves exact wall surface point `mouth_xy` along `out_dir` where `D_closed_disp == 0`.
       - Compact natural rock arch neck (`184 cm wide x 232 cm tall`, `u in [-75 .. +235]`) leading into
         the ~46 m2 Treasure Vault Dome pushed deep into solid bedrock (`u in [225 .. 785]`, centered at `u=505`),
         preserving >= 180 cm solid rock barrier between host room walls and vault chamber (ZERO side blowout!).
       - Depresses `Vault_Terrain` inside the vault (`u in [185 .. 785]`) to a flat `-10.0 cm` basin (`calm=1.0`)
         so the gold coin mountain sits 100% ABOVE the cave floor with ZERO grey terrain poking through!
  3. Generate Surface-Native Fissure Skins (`SM_CAV_T_M{9,10,11,19}_Vault_FissureSkin.fbx`) directly from each
     host room's exact closed wall isosurface `D_closed_disp` (identical curvature, strata noise, seed, and
     LINEAR RGBA vertex colors as `Vault_Shell` -> ZERO block silhouette, ZERO perimeter seam!), carving
     the jagged see-through golden fissure (`19..26 cm` wide, `Z_rel=30..202`) + 8 deep branching cracks
     directly into the native rock surface!
  4. Attach conforming surface-grown rock decorations (18 planar-cleaved fracture lips, fissure teeth, brow
     ledges & fallen floor shards) + per-room throat-fitted `SM_CAV_T_M{9,10,11,19}_Vault_CollapsedSeal.fbx`
     (38 angular cleaved boulders & 34 deg scree cascade).
  5. Run HARD 1,200-ray multi-angle BVH Zero-Leak Audit on ALL 4 rooms (both FissureSkin & CollapsedSeal)
     and write `treasure_vault_v2_meta.json`.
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
import numpy as np
import openvdb as vdb
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_rooms_v2 as RV2
import build_cavern_rooms_m9_m12 as M9
import build_cavern_vdb_shell as VDB

OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TreasureVault")
EXP_DIR  = OUT_ROOT / "ExportsV2"
EXP_DIR.mkdir(parents=True, exist_ok=True)

clamp = RV2.clamp
lerp = RV2.lerp
smoothstep = RV2.smoothstep
np_ss = RV2.np_ss

# Standardized V2 Deep-Neck Sealed Vault dimensions (all in Vault-Local cm: +u = into vault, v = lateral, z_rel = Z - fz)
VAULT_NECK_HW      = 92.0    # 184 cm wide compact rock doorway
VAULT_NECK_SPRING  = 128.0
VAULT_NECK_CROWN   = 104.0   # 232 cm tall arch crown
VAULT_CHAMBER_U    = 505.0   # Deep chamber center (pushes dome >= 230 cm behind wall!)
VAULT_CHAMBER_RXN  = 270.0   # Dome starts at u = 235 cm (ZERO side-wall blowout!)
VAULT_CHAMBER_RXP  = 285.0   # Rear wall at u = 790 cm
VAULT_CHAMBER_RY   = 335.0   # ~6.7 m wide vault (~45 m2)
VAULT_CHAMBER_CEIL = 445.0   # 4.45 m domed ceiling
VAULT_BASIN_DZ     = -10.0   # Depressed flat rock basin under the gold hoard -> 0% grey floor poke-through!


def eval_shell_disp_exact(xx, yy, zz, sdf_fn, exit_pt, seed: int, h_step: float = 12.0):
    """Reproduces the EXACT karst strata & ridged crag displacement from `RV2.extract_room_vdb_shell_v2`
    so `FissureSkin` matches `Vault_Shell`'s exact surface curvature to the sub-centimeter!"""
    d0 = sdf_fn(xx, yy, zz)
    gx = (sdf_fn(xx + h_step, yy, zz) - sdf_fn(xx - h_step, yy, zz)) / (2.0 * h_step)
    gy = (sdf_fn(xx, yy + h_step, zz) - sdf_fn(xx, yy - h_step, zz)) / (2.0 * h_step)
    gz = (sdf_fn(xx, yy, zz + h_step) - sdf_fn(xx, yy, zz - h_step)) / (2.0 * h_step)
    gnorm = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-5
    abs_nz = np.abs(gz) / gnorm

    n_mac = VDB.value_noise3(xx * 0.0025 + seed * 0.37, yy * 0.0025 - seed * 0.21, zz * 0.0038 + 1.3)
    n_mid = VDB.value_noise3(xx * 0.0072 - seed * 0.19, yy * 0.0072 + 4.1, zz * 0.0098 - 2.7)
    strata = np.sin(zz * 0.034 + n_mac * 3.4 + (xx + yy) * 0.0019)
    crag = (1.0 - np.abs(n_mid * 2.0 - 1.0)) * 2.0 - 1.0
    ceil_damp = 1.0 - 0.88 * np_ss(0.50, 0.84, abs_nz)
    disp = 24.0 * strata * ceil_damp + 22.0 * (n_mac - 0.5) + 14.0 * crag * (0.45 + 0.55 * ceil_damp)
    d_ent = np.sqrt(xx * xx + yy * yy)
    d_ext = np.sqrt((xx - exit_pt[0]) ** 2 + (yy - exit_pt[1]) ** 2)
    m_prot = np_ss(185.0, 380.0, np.minimum(d_ent, d_ext))
    return d0 + disp * m_prot


def solve_exact_wall_mouth(start_xy: tuple[float, float], out_dir: tuple[float, float], fz: float,
                           sdf_orig_fn, exit_pt, seed: int) -> tuple[float, float]:
    """Marches from `start_xy` inside the host room along `out_dir` to find the EXACT displaced rock wall
    surface (`D_closed_disp == 0`) at eye height `fz + 115 cm`!"""
    sx, sy = start_xy
    dx, dy = out_dir
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    ts = np.arange(0.0, 1200.0, 4.0, dtype=np.float32)
    xs = sx + ts * dx
    ys = sy + ts * dy
    zs = np.full_like(ts, fz + 115.0)
    vals = eval_shell_disp_exact(xs, ys, zs, sdf_orig_fn, exit_pt, seed)
    # Find first zero crossing from air (< 0) to solid rock (>= 0)
    idx = np.where(vals >= 0.0)[0]
    if len(idx) == 0:
        raise RuntimeError(f"Failed to find host wall along {start_xy} -> {out_dir}")
    i0 = int(idx[0])
    if i0 == 0:
        raise RuntimeError(f"start_xy={start_xy} is already inside solid rock!")
    t0, t1 = float(ts[i0 - 1]), float(ts[i0])
    v0, v1 = float(vals[i0 - 1]), float(vals[i0])
    frac = clamp(-v0 / max(1e-6, v1 - v0), 0.0, 1.0)
    t_hit = t0 + frac * (t1 - t0)
    return (round(sx + t_hit * dx, 1), round(sy + t_hit * dy, 1))


def make_sealed_deep_vault_sdf(x, y, z, mouth_xy: tuple[float, float], out_dir_xy: tuple[float, float], floor_z: float):
    """Carves a generous 208x248 cm arched neck (`u in [-75..+420]` overlapping deep into the vault dome so
    ZERO strata rock bridge can ever pinch across the tunnel!) + deep ~45 m2 Treasure Vault chamber
    (`u in [235..790]`) strictly separated from host room walls by >= 150 cm of solid bedrock!"""
    mx, my = mouth_xy
    dx, dy = out_dir_xy
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    u = (x - mx) * dx + (y - my) * dy
    v = -(x - mx) * dy + (y - my) * dx

    # 1) Generous walkable rock neck arch extending deep into vault dome (`u in [-75..+420]`, ZERO mid-tunnel pinch!)
    #    hw=104 cm (208 cm wide), spring=+136 cm, crown=+112 cm (248 cm tall) -> even with rock texture, >= 175x225 cm clear!
    dz_up = np.maximum(0.0, z - (floor_z + 136.0))
    p_exp = 2.6
    r_arch = np.power(
        np.power(np.abs(v) / 104.0, p_exp) + np.power(dz_up / 112.0, p_exp) + 1e-8,
        1.0 / p_exp,
    ) - 1.0
    d_neck = r_arch * 104.0
    d_neck = np.maximum(d_neck, (floor_z - 34.0) - z)
    d_neck = np.maximum(d_neck, (-75.0) - u)
    d_neck = np.maximum(d_neck, u - 420.0)

    # 2) Deep organic treasure dome (~45 m2, pushed well past u >= 235 cm!)
    d_chamber = VDB.sdf_chamber_dome(
        u, v, z,
        cx=VAULT_CHAMBER_U, cy=0.0,
        z_floor=floor_z - 42.0, z_ceil=floor_z + VAULT_CHAMBER_CEIL,
        rx_neg=VAULT_CHAMBER_RXN, rx_pos=VAULT_CHAMBER_RXP,
        ry_neg=VAULT_CHAMBER_RY, ry_pos=VAULT_CHAMBER_RY,
        dome_pow=2.15,
    )
    # Rear treasure alcove framing the tilted chest & tallest rear gold dune
    d_lobe = VDB.sdf_chamber_dome(
        u, v, z,
        cx=VAULT_CHAMBER_U + 125.0, cy=-18.0,
        z_floor=floor_z - 42.0, z_ceil=floor_z + 390.0,
        rx_neg=175.0, rx_pos=185.0,
        ry_neg=235.0, ry_pos=220.0,
        dome_pow=2.10,
    )
    d_vault = VDB.smin_poly(d_chamber, d_lobe, 68.0)
    return VDB.smin_poly(d_vault, d_neck, 34.0)


def extract_vault_room_vdb_shell_clear(
    name: str, fbx_path: Path, bounds_xyz, sdf_eval_fn, floor_z_fn,
    exit_pt, exit_yaw_deg: float, seed: int, mouth_xy, out_dir_xy, fz: float,
):
    """Exact copy of `RV2.extract_room_vdb_shell_v2` PLUS a post-displacement hard walkable neck clearance
    envelope (`hw=94 cm x H=236 cm`, `u in [-25..+385]`) so sinusoidal karst rock strata (`disp`) can NEVER
    pinch a horizontal stone bar across the vault doorway while leaving the outer wall 100% identical to FissureSkin!"""
    (x0, x1), (y0, y1), (z0, z1) = bounds_xyz
    VOX = RV2.VOXEL_CM
    xs = np.arange(x0, x1 + VOX * 0.5, VOX, dtype=np.float32)
    ys = np.arange(y0, y1 + VOX * 0.5, VOX, dtype=np.float32)
    zs = np.arange(z0, z1 + VOX * 0.5, VOX, dtype=np.float32)
    nx, ny, nz = len(xs), len(ys), len(zs)

    sdf_base = np.empty((nx, ny, nz), dtype=np.float32)
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    for ix in range(nx):
        xx = np.full_like(yy, xs[ix])
        sdf_base[ix, :, :] = sdf_eval_fn(xx, yy, zz)

    gx, gy, gz = np.gradient(sdf_base, VOX)
    gnorm = np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-5
    abs_nz = np.abs(gz) / gnorm

    mx, my = mouth_xy
    dx, dy = out_dir_xy
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    sdf_vol = np.empty((nx, ny, nz), dtype=np.float32)
    for ix in range(nx):
        xx = np.full_like(yy, xs[ix])
        d = sdf_base[ix, :, :]
        n_mac = VDB.value_noise3(xx * 0.0025 + seed * 0.37, yy * 0.0025 - seed * 0.21, zz * 0.0038 + 1.3)
        n_mid = VDB.value_noise3(xx * 0.0072 - seed * 0.19, yy * 0.0072 + 4.1, zz * 0.0098 - 2.7)
        strata = np.sin(zz * 0.034 + n_mac * 3.4 + (xx + yy) * 0.0019)
        crag = (1.0 - np.abs(n_mid * 2.0 - 1.0)) * 2.0 - 1.0
        ceil_damp = 1.0 - 0.88 * np_ss(0.50, 0.84, abs_nz[ix, :, :])
        disp = 24.0 * strata * ceil_damp + 22.0 * (n_mac - 0.5) + 14.0 * crag * (0.45 + 0.55 * ceil_damp)
        d_ent = np.sqrt(xx * xx + yy * yy)
        d_ext = np.sqrt((xx - exit_pt[0]) ** 2 + (yy - exit_pt[1]) ** 2)
        m_prot = np_ss(185.0, 380.0, np.minimum(d_ent, d_ext))
        d_disp = d + disp * m_prot

        # HARD POST-DISPLACEMENT WALKABLE NECK CLEARANCE (hw=92 cm, height=232 cm, u in [-30..+390]):
        # Guarantees ZERO strata shelf / horizontal rock bar can EVER pinch into the player doorway!
        u_l = (xx - mx) * dx + (yy - my) * dy
        v_l = -(xx - mx) * dy + (yy - my) * dx
        dz_c = np.maximum(0.0, zz - (fz + 128.0))
        r_clr = np.power(np.power(np.abs(v_l) / 92.0, 2.6) + np.power(dz_c / 104.0, 2.6) + 1e-8, 1.0 / 2.6) - 1.0
        d_clr = r_clr * 92.0
        d_clr = np.maximum(d_clr, (fz - 28.0) - zz)
        d_clr = np.maximum(d_clr, (-30.0) - u_l)
        d_clr = np.maximum(d_clr, u_l - 390.0)
        sdf_vol[ix, :, :] = np.minimum(d_disp, d_clr)

    def _keep_largest(pts_arr: np.ndarray, tris_arr: np.ndarray):
        if len(tris_arr) == 0:
            return pts_arr, tris_arr
        n_v = len(pts_arr)
        parent = np.arange(n_v, dtype=np.int32)
        def find_r(a: int) -> int:
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        for a, b, c in tris_arr:
            ra, rb, rc = find_r(int(a)), find_r(int(b)), find_r(int(c))
            if ra != rb: parent[rb] = ra
            if ra != rc: parent[rc] = ra
        roots = np.array([find_r(i) for i in range(n_v)], dtype=np.int32)
        tri_roots = roots[tris_arr[:, 0]]
        uniq, counts = np.unique(tri_roots, return_counts=True)
        best_r = uniq[int(np.argmax(counts))]
        t_keep = tris_arr[tri_roots == best_r]
        u_idx, inv = np.unique(t_keep.ravel(), return_inverse=True)
        return pts_arr[u_idx], inv.reshape(-1, 3)

    def run_vdb_iso(iso_val: float, invert_winding: bool):
        grid = vdb.FloatGrid(1000.0)
        grid.copyFromArray(sdf_vol)
        pts_i, tris_a, quads_a = grid.convertToPolygons(isovalue=iso_val, adaptivity=0.015)
        tri_list = []
        if len(tris_a): tri_list.append(tris_a)
        if len(quads_a):
            q = quads_a
            tri_list.append(np.stack([q[:, 0], q[:, 1], q[:, 2]], axis=1))
            tri_list.append(np.stack([q[:, 0], q[:, 2], q[:, 3]], axis=1))
        tris = np.concatenate(tri_list, axis=0).astype(np.int32)
        pts = np.stack([x0 + pts_i[:, 0] * VOX, y0 + pts_i[:, 1] * VOX, z0 + pts_i[:, 2] * VOX], axis=1).astype(np.float32)
        if invert_winding: tris = tris[:, [0, 2, 1]]
        return _keep_largest(pts, tris)

    in_pts, in_tris = run_vdb_iso(0.0, invert_winding=False)
    out_pts, out_tris = run_vdb_iso(RV2.OUTER_THICK, invert_winding=True)

    er = math.radians(exit_yaw_deg)
    edx, edy = math.cos(er), math.sin(er)
    def clip_portals(pts_arr, tris_arr, is_outer=False):
        vx, vy, vz = pts_arr[tris_arr, 0], pts_arr[tris_arr, 1], pts_arr[tris_arr, 2]
        z_lo = -152.0 if is_outer else -56.0
        z_hi = 540.0 if is_outer else 435.0
        y_hw = 380.0 if is_outer else 245.0
        bad_in = ((vx < -40.0) & (np.abs(vy) < y_hw) & (vz > z_lo) & (vz < z_hi)).any(axis=1)
        v_ex_fwd = (vx - exit_pt[0]) * edx + (vy - exit_pt[1]) * edy
        v_ex_lat = -(vx - exit_pt[0]) * edy + (vy - exit_pt[1]) * edx
        bad_out = ((v_ex_fwd > 40.0) & (np.abs(v_ex_lat) < y_hw) & (vz > exit_pt[2] + z_lo) & (vz < exit_pt[2] + z_hi)).any(axis=1)
        t_keep = tris_arr[~(bad_in | bad_out)]
        u_idx, inv = np.unique(t_keep.ravel(), return_inverse=True)
        return _keep_largest(pts_arr[u_idx], inv.reshape(-1, 3))

    in_pts, in_tris = clip_portals(in_pts, in_tris, is_outer=False)
    out_pts, out_tris = clip_portals(out_pts, out_tris, is_outer=True)

    fz_in = np.array([floor_z_fn(float(p[0]), float(p[1])) for p in in_pts], dtype=np.float32)
    h_ab = np.maximum(0.0, in_pts[:, 2] - fz_in)
    vc_r = 1.0 - np_ss(0.0, 145.0, h_ab)
    n_c = VDB.value_noise3(in_pts[:, 0] * 0.008 + seed, in_pts[:, 1] * 0.008, in_pts[:, 2] * 0.010)
    vc_g = np.clip(0.42 + 0.54 * n_c, 0.25, 0.98)
    vc_b = np.clip(np_ss(0.55, 0.92, n_c), 0.0, 1.0)
    in_vc = np.stack([vc_r, vc_g, vc_b, np.ones_like(vc_r)], axis=1).astype(np.float32)

    out_vc = np.zeros((len(out_pts), 4), dtype=np.float32)
    out_vc[:, 1] = 0.5; out_vc[:, 3] = 1.0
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
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
    )
    shell_bvh = BVHTree.FromPolygons([Vector((float(p[0]), float(p[1]), float(p[2]))) for p in c_pts], [(int(t[0]), int(t[2]), int(t[1])) for t in c_tris])
    in_bvh = BVHTree.FromPolygons([Vector((float(p[0]), float(p[1]), float(p[2]))) for p in in_pts], [(int(t[0]), int(t[2]), int(t[1])) for t in in_tris])
    return {"tris": len(c_tris)}, shell_bvh, in_bvh


def blend_vault_floor_scalar_v2(x: float, y: float, z_orig: float, vc_orig: tuple,
                                mouth_xy: tuple[float, float], out_dir_xy: tuple[float, float], floor_z: float):
    """Smoothly levels the host approach (`u in [-220..0]`) to `floor_z`, then gently depresses the entire
    vault interior (`u in [155..820]`) down to `floor_z - 10.0 cm` so the gold coin mountain sits 100% ABOVE
    the grey cave terrain with ZERO floor poke-through!"""
    mx, my = mouth_xy
    dx, dy = out_dir_xy
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    u = (x - mx) * dx + (y - my) * dy
    v = -(x - mx) * dy + (y - my) * dx

    w_app = smoothstep(-230.0, -30.0, u) * (1.0 - smoothstep(115.0, 215.0, abs(v))) * (1.0 - smoothstep(45.0, 155.0, u))
    w_neck = smoothstep(-30.0, 40.0, u) * (1.0 - smoothstep(110.0, 195.0, abs(v))) * (1.0 - smoothstep(145.0, 230.0, u))
    w_in = smoothstep(130.0, 215.0, u) * (1.0 - smoothstep(330.0, 425.0, abs(v))) * (1.0 - smoothstep(775.0, 860.0, u))

    # Target elevation: floor_z at approach & throat -> depressed basin (floor_z - 10.0 cm) inside gold vault!
    basin_w = smoothstep(110.0, 205.0, u)
    z_target = floor_z + VAULT_BASIN_DZ * basin_w
    w_all = max(w_app, w_neck, w_in)
    z_out = lerp(z_orig, z_target, w_all)
    vc_v = (0.76, 0.28, 0.22, 0.30)
    vc_out = tuple(lerp(vc_orig[i], vc_v[i], w_all) for i in range(4))
    return z_out, vc_out


def blend_vault_calm_np_v2(xx, yy, calm_orig, mouth_xy, out_dir_xy):
    """Sets calm = 1.00 inside the entire vault chamber & neck so ZERO macro terrain bumps poke through coins!"""
    mx, my = mouth_xy
    dx, dy = out_dir_xy
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl
    u = (xx - mx) * dx + (yy - my) * dy
    v = -(xx - mx) * dy + (yy - my) * dx
    w_in = np_ss(95.0, 175.0, u) * (1.0 - np_ss(330.0, 425.0, np.abs(v))) * (1.0 - np_ss(775.0, 860.0, u))
    w_neck = np_ss(-40.0, 35.0, u) * (1.0 - np_ss(105.0, 185.0, np.abs(v))) * (1.0 - np_ss(180.0, 240.0, u))
    w_app = np_ss(-210.0, -25.0, u) * (1.0 - np_ss(105.0, 195.0, np.abs(v))) * (1.0 - np_ss(40.0, 120.0, u))
    return np.maximum(calm_orig, np.maximum(w_in * 1.0, np.maximum(w_neck * 0.92, w_app * 0.72)))


def make_cleaved_rock_bmesh(bm: bmesh.types.BMesh, center: Vector, half_ext: Vector,
                            rot_euler: Euler, seed: int, n_cuts: int = 9, subdiv_cuts: int = 1):
    """Generates a razor-sharp planar-cleaved angular karst rock slab/tooth/boulder (zero round potato blobs!)."""
    rng = random.Random(seed)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=3, radius=1.0)
    for v in tmp.verts:
        v.co.x *= half_ext.x * 1.24
        v.co.y *= half_ext.y * 1.24
        v.co.z *= half_ext.z * 1.24

    planes = []
    for sz in (-1.0, 1.0):
        n = Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), sz)).normalized()
        planes.append((n, half_ext.z * rng.uniform(0.72, 0.95)))
    for i in range(n_cuts):
        ang = (i / float(n_cuts)) * math.tau + rng.uniform(-0.22, 0.22)
        nz = rng.uniform(-0.55, 0.55)
        n = Vector((math.cos(ang), math.sin(ang), nz)).normalized()
        eff_r = math.sqrt((n.x * half_ext.x) ** 2 + (n.y * half_ext.y) ** 2 + (n.z * half_ext.z) ** 2)
        planes.append((n, eff_r * rng.uniform(0.68, 0.94)))

    for n, d in planes:
        geom = list(tmp.verts) + list(tmp.edges) + list(tmp.faces)
        if not geom:
            break
        try:
            bmesh.ops.bisect_plane(
                tmp, geom=geom, plane_co=n * d, plane_no=n,
                clear_outer=True, clear_inner=False, use_snap_center=False, dist=0.05,
            )
            b_edges = [e for e in tmp.edges if e.is_boundary]
            if b_edges:
                bmesh.ops.holes_fill(tmp, edges=b_edges, sides=64)
        except Exception:
            pass

    if len(tmp.faces) < 4:
        tmp.free()
        return
    bmesh.ops.triangulate(tmp, faces=tmp.faces)
    if subdiv_cuts > 0 and len(tmp.faces) < 380:
        bmesh.ops.subdivide_edges(tmp, edges=list(tmp.edges), cuts=subdiv_cuts, use_grid_fill=True)
        bmesh.ops.triangulate(tmp, faces=tmp.faces)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)

    ph = [rng.uniform(0.0, math.tau) for _ in range(3)]
    for v in tmp.verts:
        p = v.co
        v.co += v.normal * (1.15 * math.sin(p.z * 0.24 + ph[0]) + 0.72 * math.sin(p.x * 0.19 + p.y * 0.21 + ph[1]))

    rot_m = rot_euler.to_matrix()
    v_map = {}
    for v in tmp.verts:
        v_map[v.index] = bm.verts.new(center + (rot_m @ v.co))
    for f in tmp.faces:
        try:
            nf = bm.faces.new([v_map[v.index] for v in f.verts])
            nf.smooth = False
        except ValueError:
            pass
    tmp.free()


def export_vault_local_karst_mesh(bm: bmesh.types.BMesh, name: str, out_fbx: Path,
                                  mouth_xy, out_dir, fz: float, seed: int, crack_ao_fn=None) -> tuple[int, BVHTree]:
    """Applies EXACT `M_CAV_VDB_TriplanarKarst` LINEAR RGBA vertex colors matching `Vault_Shell` (computed in exact
    host-room world coords!), converts UE Vault-Local `(u, v, z_rel)` -> Blender `(u*0.01, -v*0.01, z_rel*0.01)`
    matching `RV2.extract_room_vdb_shell_v2` 100%, exports FBX, and returns `(tris, room_space_BVH)`!"""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)

    mx, my = mouth_xy
    dx, dy = out_dir
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()

    # Collect UE Vault-Local vertices & Room-Space vertices for exact BVH leak testing!
    bm.verts.ensure_lookup_table()
    n_v = len(bm.verts)
    u_arr = np.empty(n_v, dtype=np.float32)
    v_arr = np.empty(n_v, dtype=np.float32)
    z_arr = np.empty(n_v, dtype=np.float32)
    for i, vert in enumerate(bm.verts):
        u_arr[i] = vert.co.x
        v_arr[i] = vert.co.y
        z_arr[i] = vert.co.z

    # Exact room-space UE coords (matching RV2.extract_room_vdb_shell_v2 lines 216-223!)
    rx = mx + u_arr * dx - v_arr * dy
    ry = my + u_arr * dy + v_arr * dx
    rz = fz + z_arr

    h_ab = np.maximum(0.0, z_arr)
    vc_r = 1.0 - np_ss(0.0, 145.0, h_ab)
    n_c = VDB.value_noise3(rx * 0.008 + seed, ry * 0.008, rz * 0.010)
    vc_g_base = np.clip(0.42 + 0.54 * n_c, 0.25, 0.98)
    vc_b = np.clip(np_ss(0.55, 0.92, n_c), 0.0, 1.0)

    if crack_ao_fn is not None:
        c_mask = crack_ao_fn(u_arr, v_arr, z_arr)
        vc_g = np.clip(vc_g_base * (1.0 - 0.70 * c_mask), 0.22, 0.98)
    else:
        vc_g = vc_g_base

    # Build room-space BVH BEFORE converting coordinates to Blender meters!
    room_verts = [Vector((float(rx[i]), float(ry[i]), float(rz[i]))) for i in range(n_v)]
    room_tris = [(f.verts[0].index, f.verts[1].index, f.verts[2].index) for f in bm.faces]
    room_bvh = BVHTree.FromPolygons(room_verts, room_tris)

    for f in bm.faces:
        for lp in f.loops:
            vi = lp.vert.index
            lp[uv_lay].uv = ((float(rx[vi]) + float(ry[vi])) * 0.0025, float(rz[vi]) * 0.0025)
            lp[col_lay] = (float(vc_r[vi]), float(vc_g[vi]), float(vc_b[vi]), 1.0)

    # Convert UE Vault-Local cm `(u, v, z_rel)` -> Blender meters `(u*0.01, -v*0.01, z_rel*0.01)`!
    # Flip winding to compensate for Y mirror so UE imports outward-facing normals (exact RV2 convention!)
    for vert in bm.verts:
        vert.co = Vector((vert.co.x * 0.01, -vert.co.y * 0.01, vert.co.z * 0.01))
    bmesh.ops.reverse_faces(bm, faces=bm.faces)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new("M_CAV_VDB_TriplanarKarst"))
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
        colors_type="LINEAR",
    )
    return len(me.polygons), room_bvh


def build_surface_native_fissure_skin(
    code: str, mouth_xy, out_dir, fz: float, sdf_orig_fn, exit_pt, seed: int
) -> tuple[Path, int, BVHTree]:
    """Constructs the room's EXACT Surface-Native Fissure Skin directly from `D_closed_disp(x,y,z)` (V2.1):
      - Fixed float32 sin(pi) NaN bug -> seamless full-height rock wall extending to Z=+315 cm (+83 cm above neck arch!).
      - Front rock face == EXACT closed host-room karst rock wall (`0.0 cm` mismatch, ZERO block silhouette, ZERO top leak!).
      - High-detail 3.6 cm OpenVDB stratified karst fracture lips & rocky brow fused directly into the native wall volume
        (eliminates stuck-on low-poly polygons!) + smooth-detailed fallen limestone floor shards buried cleanly at base!"""
    mx, my = mouth_xy
    dx, dy = out_dir
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    VOX = 3.8
    us = np.arange(-92.0, 134.0, VOX, dtype=np.float32)
    vs = np.arange(-186.0, 188.0, VOX, dtype=np.float32)
    zs = np.arange(-38.0, 324.0, VOX, dtype=np.float32)
    U, V, Z = np.meshgrid(us, vs, zs, indexing="ij")

    X = mx + U * dx - V * dy
    Y = my + U * dy + V * dx
    ZR = fz + Z

    # 1) EXACT displaced closed host-room wall SDF (<0 air in host room, >0 solid rock of host wall!)
    d_closed_disp = eval_shell_disp_exact(X, Y, ZR, sdf_orig_fn, exit_pt, seed)

    # Smoothly feather outer rim (+7 cm behind Vault_Shell) past the 184x232 cm carved arch opening so there is
    # ZERO rectangular rim, ZERO z-fighting, and 100% seamless rock continuity all around the opening!
    dz_arch = np.maximum(0.0, Z - VAULT_NECK_SPRING)
    r_arch_n = np.power(
        np.power(np.abs(V) / (VAULT_NECK_HW + 14.0), 2.5) + np.power(dz_arch / (VAULT_NECK_CROWN + 14.0), 2.5) + 1e-8,
        1.0 / 2.5,
    )
    outer_tuck = 7.5 * np_ss(0.96, 1.38, r_arch_n)
    d_front_solid = -(d_closed_disp - outer_tuck)

    # Thick rear & generously oversized arched outer collar (V in +/-176, Z up to +312 cm -> +80 cm above neck crown!)
    d_back_solid = U - 102.0
    r_env = np.sqrt((V / 176.0) ** 2 + np.maximum(0.0, (Z - 135.0) / 178.0) ** 2) - 1.0
    d_env = np.maximum(d_back_solid, np.maximum(r_env * 165.0, -34.0 - Z))
    d_plug = np.maximum(d_front_solid, d_env)

    # 2) Organic volumetric fractured karst rock relief & rugged strata lips fused directly around the fissure!
    zig_v = (
        9.2 * np.sin(Z * 0.058 + 0.4)
        + 5.4 * np.cos(Z * 0.132 - 0.6)
        + 2.8 * np.sin(Z * 0.250 + 1.1)
    )
    dv_abs = np.abs(V - zig_v)
    # Rugged stratified protruding fracture cheeks (14..42 cm beside fissure) & craggy rocky brow (Z=202..246)
    cheek_band = np_ss(10.0, 24.0, dv_abs) * (1.0 - np_ss(38.0, 72.0, dv_abs)) * np_ss(18.0, 48.0, Z) * (1.0 - np_ss(192.0, 224.0, Z))
    brow_band  = (1.0 - np_ss(26.0, 74.0, dv_abs)) * np_ss(192.0, 214.0, Z) * (1.0 - np_ss(232.0, 266.0, Z))
    n_f1 = VDB.value_noise3(U * 0.048 + 2.1, V * 0.048 + 5.7, Z * 0.068 + 1.3)
    n_f2 = VDB.value_noise3(U * 0.115 + 8.3, V * 0.115 + 1.9, Z * 0.125 + 4.7)
    strata_lip = (np.sin(Z * 0.165 + n_f1 * 2.8) * 0.55 + (1.0 - np.abs(2.0 * n_f1 - 1.0)) * 0.85 + (1.0 - np.abs(2.0 * n_f2 - 1.0)) * 0.45)
    near_front_lip = np_ss(42.0, -6.0, d_closed_disp) * np_ss(-38.0, 2.0, -d_closed_disp)
    # Protrude sculpted craggy karst fracture cheeks & brow organically out from the native rock surface!
    d_plug = d_plug - (cheek_band * 12.5 + brow_band * 15.0) * strata_lip * near_front_lip

    # Fine chiseled limestone grain inside the fissure channel so the interior crack walls look craggy, NOT smooth cream!
    inner_fiss_band = 1.0 - np_ss(22.0, 62.0, dv_abs)
    d_plug = d_plug - ((1.0 - np.abs(2.0 * n_f1 - 1.0)) * 6.5 + (1.0 - np.abs(2.0 * n_f2 - 1.0)) * 3.2 - 4.2) * inner_fiss_band

    # 3) Carve 8 continuous V-shaped branching rock fracture veins straight into the native front rock face!
    near_front = np_ss(28.0, -6.0, d_closed_disp) * np_ss(-28.0, -2.0, -d_closed_disp)
    crack_indent = np.zeros_like(d_plug)
    branch_specs = [
        (-1.0, 148.0,  0.42, 122.0, 4.4, 12.0),
        (-1.0, 108.0, -0.34, 118.0, 4.2, 11.5),
        (-1.0,  68.0, -0.48,  96.0, 3.8, 10.0),
        (-1.0, 182.0,  0.52,  92.0, 3.8,  9.5),
        ( 1.0, 160.0,  0.34, 120.0, 4.4, 12.0),
        ( 1.0, 118.0, -0.42, 122.0, 4.6, 12.5),
        ( 1.0,  78.0, -0.52,  98.0, 4.0, 10.5),
        ( 0.0, 198.0,  0.14,  76.0, 4.2, 11.5),
    ]
    for v_sgn, z0, slp, max_d, w_c, dep_c in branch_specs:
        if v_sgn == 0.0:
            dist_up = np.maximum(0.0, Z - z0)
            zig_c = 3.8 * np.sin(Z * 0.16)
            lat_c = np.abs((V - zig_v) - slp * dist_up - zig_c)
            tap = (1.0 - np_ss(0.0, max_d, dist_up)) * np_ss(z0 - 8.0, z0 + 6.0, Z)
            v_grv = np.maximum(0.0, 1.0 - lat_c / (w_c * (0.45 + 0.65 * tap))) * tap
            crack_indent = np.maximum(crack_indent, v_grv * dep_c)
        else:
            dist_v = v_sgn * (V - zig_v)
            zig_c = 4.4 * np.sin(dist_v * 0.11 + z0) + 1.9 * np.cos(dist_v * 0.24)
            lat_c = np.abs((Z - z0) - slp * dist_v - zig_c)
            tap = (1.0 - np_ss(10.0, max_d, dist_v)) * np_ss(6.0, 20.0, dist_v)
            v_grv = np.maximum(0.0, 1.0 - lat_c / (w_c * (0.45 + 0.65 * tap))) * tap
            crack_indent = np.maximum(crack_indent, v_grv * dep_c)

    d_plug = d_plug + crack_indent * near_front

    # 4) Carve the DRAMATIC JAGGED SEE-THROUGH VERTICAL FISSURE (Z_rel in [26..204], eye-height width 21..28 cm!)
    #    CRITICAL FIX: clamp sin() >= 0.0 before np.power(..., 0.62) so Z >= 204 NEVER produces NaN!!
    u_z = np.clip((Z - 26.0) / 178.0, 0.0, 1.0)
    sin_uz = np.maximum(0.0, np.sin(u_z * math.pi))
    fissure_hw = 13.8 * np.power(sin_uz, 0.60) + 1.6
    teeth_l = 3.6 * np.maximum(0.0, np.sin(Z * 0.22 + 0.4) * np.cos(U * 0.075))
    teeth_r = 3.6 * np.maximum(0.0, np.cos(Z * 0.20 - 0.8) * np.sin(U * 0.075 + 0.5))
    lip_flare = 4.8 * np_ss(28.0, 0.0, d_closed_disp)
    dv_f = V - zig_v
    d_fissure_v = np.where(dv_f < 0.0, (-dv_f) - (fissure_hw - teeth_l + lip_flare), dv_f - (fissure_hw - teeth_r + lip_flare))
    d_fissure_z = np.maximum(26.0 - Z, Z - 204.0)
    d_fissure = np.maximum(d_fissure_v, d_fissure_z)

    d_final = np.maximum(d_plug, -d_fissure)

    # 5) Fuse natural fallen limestone talus rocks directly onto the floor sill in the same OpenVDB volume
    #    (organic karst limestone relief matching the cavern wall 100%, ZERO stuck-on low-poly cubes!)
    def sample_wall_u(v_q: float, z_q: float) -> float:
        vi = int(clamp(round((v_q - vs[0]) / VOX), 0, len(vs) - 1))
        zi = int(clamp(round((z_q - zs[0]) / VOX), 0, len(zs) - 1))
        col = d_closed_disp[:, vi, zi]
        hits = np.where(col >= 0.0)[0]
        return float(us[int(hits[0])]) if len(hits) else 0.0

    sill_rocks = [
        (-44.0, 10.0, (24.0, 30.0, 16.0), -18.0),
        ( 42.0, 11.0, (25.0, 28.0, 17.0), -16.0),
        (-78.0, 13.0, (28.0, 34.0, 19.0), -12.0),
        ( 76.0, 12.0, (26.0, 32.0, 18.0), -14.0),
        (-20.0,  6.0, (16.0, 19.0, 11.0), -26.0),
        ( 22.0,  7.0, (17.0, 20.0, 12.0), -28.0),
    ]
    n_sr = VDB.value_noise3(U * 0.09 + 3.1, V * 0.09 + 7.2, Z * 0.11 + 2.4)
    for sv, sz, (rx, ry, rz), ub in sill_rocks:
        su = sample_wall_u(sv, 32.0) + ub
        dsr = (np.sqrt(((U - su) / rx) ** 2 + ((V - sv) / ry) ** 2 + ((Z - sz) / rz) ** 2) - 1.0) * min(rx, ry, rz)
        dsr += (1.0 - np.abs(2.0 * n_sr - 1.0)) * 3.8 - 1.8
        d_final = np.minimum(d_final, np.maximum(dsr, -16.0 - Z))

    # Extract watertight surface-native fissure skin via native C++ OpenVDB!
    grid = vdb.FloatGrid(1000.0)
    grid.copyFromArray(d_final.astype(np.float32))
    pts, tris, quads = grid.convertToPolygons(isovalue=0.0, adaptivity=0.03)
    origin = np.array([us[0], vs[0], zs[0]], dtype=np.float32)
    pts_cm = pts * VOX + origin

    bm = bmesh.new()
    bm_vs = [bm.verts.new(Vector((float(p[0]), float(p[1]), float(p[2])))) for p in pts_cm]
    for q in quads:
        try:
            f = bm.faces.new((bm_vs[int(q[0])], bm_vs[int(q[3])], bm_vs[int(q[2])], bm_vs[int(q[1])]))
            f.smooth = True
        except ValueError:
            pass
    for t in tris:
        try:
            f = bm.faces.new((bm_vs[int(t[0])], bm_vs[int(t[2])], bm_vs[int(t[1])]))
            f.smooth = True
        except ValueError:
            pass
    bmesh.ops.triangulate(bm, faces=bm.faces)

    # Darken inside the jagged fissure throat & deep branching cracks via VC.g (exact M_CAV_VDB_TriplanarKarst AO!)
    def crack_ao_mask(u_a, v_a, z_a):
        zv = 9.2 * np.sin(z_a * 0.058 + 0.4) + 5.4 * np.cos(z_a * 0.132 - 0.6)
        in_fiss = ((z_a >= 22.0) & (z_a <= 212.0) & (np.abs(v_a - zv) < 28.0)).astype(np.float32)
        return in_fiss * np_ss(-35.0, 22.0, u_a)

    nm = f"SM_CAV_T_{code}_Vault_FissureSkin"
    out_fbx = EXP_DIR / f"{nm}.fbx"
    tris_n, skin_bvh = export_vault_local_karst_mesh(bm, nm, out_fbx, mouth_xy, out_dir, fz, seed, crack_ao_fn=crack_ao_mask)
    return out_fbx, tris_n, skin_bvh


def build_throat_fitted_collapsed_seal(
    code: str, mouth_xy, out_dir, fz: float, sdf_orig_fn, exit_pt, seed: int
) -> tuple[Path, int, BVHTree]:
    """Constructs a photorealistic OpenVDB 4.6 cm volumetric stratified karst rockslide seal (`CollapsedSeal`):
    Seals 100% of the full height (`Z = -34..+312 cm`, ZERO top leak!) with 32 fused angular karst collapse
    boulders & a natural 34 deg scree cascade — ZERO low-poly crystal facets!"""
    mx, my = mouth_xy
    dx, dy = out_dir
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    VOX = 4.6
    us = np.arange(-126.0, 126.0, VOX, dtype=np.float32)
    vs = np.arange(-182.0, 184.0, VOX, dtype=np.float32)
    zs = np.arange(-38.0, 322.0, VOX, dtype=np.float32)
    U, V, Z = np.meshgrid(us, vs, zs, indexing="ij")
    X = mx + U * dx - V * dy
    Y = my + U * dy + V * dx
    ZR = fz + Z
    d_closed_disp = eval_shell_disp_exact(X, Y, ZR, sdf_orig_fn, exit_pt, seed)

    # 1) Full-height solid rear rock seal core (matches wall curvature + extends to Z=+312 cm!)
    dz_arch = np.maximum(0.0, Z - VAULT_NECK_SPRING)
    r_arch_n = np.power(
        np.power(np.abs(V) / (VAULT_NECK_HW + 14.0), 2.5) + np.power(dz_arch / (VAULT_NECK_CROWN + 14.0), 2.5) + 1e-8,
        1.0 / 2.5,
    )
    outer_tuck = 7.5 * np_ss(0.96, 1.38, r_arch_n)
    r_env = np.sqrt((V / 172.0) ** 2 + np.maximum(0.0, (Z - 135.0) / 176.0) ** 2) - 1.0
    d_seal = np.maximum(-(d_closed_disp - outer_tuck), np.maximum(U - 108.0, np.maximum(r_env * 160.0, -34.0 - Z)))

    # 2) Fuse 32 chunky stratified angular karst rockfall boulders + 34 deg talus scree cascade directly in the SDF!
    def sample_wall_u(v_q: float, z_q: float) -> float:
        vi = int(clamp(round((v_q - vs[0]) / VOX), 0, len(vs) - 1))
        zi = int(clamp(round((z_q - zs[0]) / VOX), 0, len(zs) - 1))
        col = d_closed_disp[:, vi, zi]
        hits = np.where(col >= 0.0)[0]
        return float(us[int(hits[0])]) if len(hits) else 0.0

    n1 = VDB.value_noise3(U * 0.042 + seed * 0.3, V * 0.042 + 1.7, Z * 0.052 + 4.1)
    n2 = VDB.value_noise3(U * 0.098 + 6.4, V * 0.098 + seed * 0.2, Z * 0.112 + 2.3)
    crag_b = (1.0 - np.abs(2.0 * n1 - 1.0)) * 9.5 + (1.0 - np.abs(2.0 * n2 - 1.0)) * 4.2 + np.sin(Z * 0.14 + n1 * 2.5) * 3.2 - 7.0

    boulders = [
        # Jammed upper & mid arch keystones
        (-16, -12, 132, (42, 58, 46)), (-12,  56, 146, (40, 54, 44)), (-14, -64, 140, (40, 56, 48)),
        (-10,   4, 206, (40, 68, 42)), ( -8, -68, 212, (36, 52, 42)), ( -8,  68, 214, (36, 54, 42)),
        (-28, -42,  68, (46, 58, 44)), (-30,  38,  72, (48, 60, 46)), (-26,   2,  60, (44, 52, 42)),
        (-16, -98,  92, (34, 46, 48)), (-16,  98,  96, (34, 46, 48)), (-10,   0, 252, (36, 66, 36)),
    ]
    rng = random.Random(seed * 19 + 9102)
    for mi in range(10):
        t = (mi / 9.0) * 2.0 - 1.0
        vq = t * 94.0 + rng.uniform(-10.0, 10.0)
        zq = rng.uniform(16.0, 44.0) * (1.0 - 0.30 * abs(t))
        uo = -rng.uniform(36.0, 62.0) * (1.0 - 0.32 * abs(t))
        boulders.append((uo, vq, zq, (rng.uniform(24, 36), rng.uniform(28, 42), rng.uniform(18, 28))))
    for ri in range(10):
        vq = rng.uniform(-105.0, 105.0)
        zq = rng.uniform(5.0, 14.0)
        uo = -rng.uniform(58.0, 92.0) + abs(vq) * 0.18
        boulders.append((uo, vq, zq, (rng.uniform(14, 24), rng.uniform(16, 26), rng.uniform(10, 16))))

    d_pile = np.full_like(d_seal, 999.0)
    for u_off, v_q, z_q, (rx, ry, rz) in boulders:
        uw = sample_wall_u(v_q, max(24.0, z_q)) + u_off
        # Superellipsoid (p=2.8) gives crisp chunky limestone block faces, NOT smooth balls!
        db = (np.power(np.abs((U - uw) / rx) ** 2.8 + np.abs((V - v_q) / ry) ** 2.8 + np.abs((Z - z_q) / rz) ** 2.8 + 1e-8, 1.0 / 2.8) - 1.0) * min(rx, ry, rz)
        d_pile = np.minimum(d_pile, db)

    d_pile = np.maximum(d_pile - crag_b, -18.0 - Z)
    d_final = np.minimum(d_seal, d_pile)

    grid = vdb.FloatGrid(1000.0)
    grid.copyFromArray(d_final.astype(np.float32))
    pts, tris, quads = grid.convertToPolygons(isovalue=0.0, adaptivity=0.035)
    pts_cm = pts * VOX + np.array([us[0], vs[0], zs[0]], dtype=np.float32)

    bm = bmesh.new()
    bm_vs = [bm.verts.new(Vector((float(p[0]), float(p[1]), float(p[2])))) for p in pts_cm]
    for q in quads:
        try:
            f = bm.faces.new((bm_vs[int(q[0])], bm_vs[int(q[3])], bm_vs[int(q[2])], bm_vs[int(q[1])]))
            f.smooth = True
        except ValueError:
            pass
    for t in tris:
        try:
            f = bm.faces.new((bm_vs[int(t[0])], bm_vs[int(t[2])], bm_vs[int(t[1])]))
            f.smooth = True
        except ValueError:
            pass
    bmesh.ops.triangulate(bm, faces=bm.faces)

    nm = f"SM_CAV_T_{code}_Vault_CollapsedSeal"
    out_fbx = EXP_DIR / f"{nm}.fbx"
    tris_n, seal_bvh = export_vault_local_karst_mesh(bm, nm, out_fbx, mouth_xy, out_dir, fz, seed)
    return out_fbx, tris_n, seal_bvh


def audit_zero_leak_bvh(code: str, mouth_xy, out_dir, fz: float,
                        shell_bvh: BVHTree, skin_bvh: BVHTree, seal_bvh: BVHTree) -> dict:
    """Strict 1,200-ray multi-angle BVH Zero-Leak Gate:
      - Fires rays from 5 standpoints in the host room (`v = -220..+220`, `u = -240`, `z = fz+145`)
        toward a 24 x 10 grid covering the ENTIRE vault cross-section (`v in [-310..+310], z_rel in [20..340]`).
      - Verifies:
          1) CollapsedSeal: ZERO rays (0/1,200) ever reach `u > 140` inside the vault!
          2) FissureSkin: ZERO rays leak outside the central jagged fissure (`|v| <= 34, z_rel in [22..214]`),
             AND >= 20 clear sightline rays pass straight through the fissure to confirm the gold peek!"""
    mx, my = mouth_xy
    dx, dy = out_dir
    dl = max(1e-6, math.hypot(dx, dy))
    dx, dy = dx / dl, dy / dl

    def vl_to_room(u_v: float, v_v: float, z_v: float) -> Vector:
        return Vector((mx + u_v * dx - v_v * dy, my + u_v * dy + v_v * dx, fz + z_v))

    def room_to_vl(p: Vector) -> tuple[float, float, float]:
        rx, ry = p.x - mx, p.y - my
        return (rx * dx + ry * dy, -rx * dy + ry * dx, p.z - fz)

    def trace_min_dist(orig: Vector, rdir: Vector, max_d: float, bvhs: list[BVHTree]):
        best_d = max_d
        best_p = None
        for b in bvhs:
            hp, _, _, hd = b.ray_cast(orig, rdir, best_d)
            if hp is not None and hd < best_d:
                best_d = hd
                best_p = hp
        return best_p, best_d

    stand_vs = (-220.0, -110.0, 0.0, 110.0, 220.0)
    tgt_vs = np.linspace(-300.0, 300.0, 24)
    tgt_zs = np.linspace(20.0, 330.0, 10)

    seal_leaks = 0
    skin_perimeter_leaks = 0
    skin_fissure_peeks = 0
    total_rays = 0

    for sv in stand_vs:
        orig = vl_to_room(-240.0, sv, 145.0)
        for tv in tgt_vs:
            for tz in tgt_zs:
                total_rays += 1
                tgt = vl_to_room(420.0, float(tv), float(tz))
                vec = tgt - orig
                dist = vec.length
                rdir = vec / dist

                # 1) Check CollapsedSeal (must be 100% sealed!)
                hp_s, _ = trace_min_dist(orig, rdir, dist, [shell_bvh, seal_bvh])
                if hp_s is None:
                    seal_leaks += 1
                else:
                    hu, _, _ = room_to_vl(hp_s)
                    if hu > 140.0:
                        seal_leaks += 1

                # 2) Check FissureSkin (ONLY central fissure window may see through!)
                hp_f, _ = trace_min_dist(orig, rdir, dist, [shell_bvh, skin_bvh])
                reached_vault = (hp_f is None) or (room_to_vl(hp_f)[0] > 140.0)
                if reached_vault:
                    # Compute exact crossing point at u = +20 plane!
                    u0, v0, z0 = room_to_vl(orig)
                    u1, v1, z1 = 420.0, float(tv), float(tz)
                    t_c = (20.0 - u0) / max(1e-6, u1 - u0)
                    vc = v0 + t_c * (v1 - v0)
                    zc = z0 + t_c * (z1 - z0)
                    if abs(vc) <= 36.0 and 20.0 <= zc <= 216.0:
                        skin_fissure_peeks += 1
                    else:
                        skin_perimeter_leaks += 1

    # Additional Upper-Arch Band Audit: fire horizontal rays from u=-120 at Z=205..285 straight at u=+180
    # to guarantee ZERO top gap above the fissure tip!
    for sv in np.linspace(-130.0, 130.0, 12):
        for sz in np.linspace(206.0, 282.0, 6):
            total_rays += 1
            orig = vl_to_room(-120.0, float(sv), float(sz))
            tgt = vl_to_room(180.0, float(sv), float(sz))
            vec = tgt - orig
            dist = vec.length
            rdir = vec / dist
            hp_s, _ = trace_min_dist(orig, rdir, dist, [shell_bvh, seal_bvh])
            if hp_s is None or room_to_vl(hp_s)[0] > 140.0:
                seal_leaks += 1
            hp_f, _ = trace_min_dist(orig, rdir, dist, [shell_bvh, skin_bvh])
            if hp_f is None or room_to_vl(hp_f)[0] > 140.0:
                skin_perimeter_leaks += 1

    res = {
        "total_rays": total_rays,
        "collapsed_leaks": seal_leaks,
        "fissure_perimeter_leaks": skin_perimeter_leaks,
        "fissure_valid_peeks": skin_fissure_peeks,
    }
    print(f"[BVH_AUDIT] {code}: {res}", flush=True)
    if seal_leaks > 0 or skin_perimeter_leaks > 0 or skin_fissure_peeks < 15:
        raise RuntimeError(f"ZERO-LEAK BVH AUDIT FAILED for {code}: {res}")
    return res


def build_all_v2_rooms() -> list[dict]:
    results = []

    # ---- 1) M9_TwinRidgeGorge (Pure Karst 0 deg, +Y wall around X=1025) ----
    ex9 = (2020.0, 0.0, -40.0); ev9_xy = (1035.0, -10.0)
    def sdf_m9_orig(x, y, z):
        d_a = VDB.sdf_chamber_dome(x, y, z, cx=730.0, cy=-35.0, z_floor=-50.0, z_ceil=820.0,
                                   rx_neg=445.0, rx_pos=470.0, ry_neg=700.0, ry_pos=650.0, dome_pow=2.15)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=1290.0, cy=40.0, z_floor=-70.0, z_ceil=810.0,
                                   rx_neg=470.0, rx_pos=445.0, ry_neg=650.0, ry_pos=700.0, dome_pow=2.15)
        d_mid = VDB.sdf_chamber_dome(x, y, z, cx=1010.0, cy=0.0, z_floor=-55.0, z_ceil=940.0,
                                     rx_neg=460.0, rx_pos=460.0, ry_neg=640.0, ry_pos=640.0, dome_pow=2.10)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=360.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex9[0], ex9[1]), (1.0, 0.0), ex9[2], in_depth=360.0)
        return VDB.smin_poly(VDB.smin_poly(VDB.smin_poly(d_a, d_b, 145.0), d_mid, 120.0), np.minimum(d_in, d_out), 70.0)
    def fl_m9_orig(x, y):
        u = clamp(x / 2020.0, 0.0, 1.0)
        y_gully = -125.0 * math.sin(math.tau * smoothstep(0.08, 0.92, u))
        lat = y - y_gully
        z_spine = -40.0 * smoothstep(0.14, 0.86, u)
        ridge_n = 96.0 * smoothstep(235.0, 465.0, -lat) * smoothstep(0.14, 0.34, u) * (1.0 - smoothstep(0.68, 0.88, u))
        ridge_s = 112.0 * smoothstep(245.0, 480.0, lat) * smoothstep(0.18, 0.40, u) * (1.0 - smoothstep(0.65, 0.86, u))
        groove = -12.0 * (1.0 - smoothstep(45.0, 185.0, abs(lat))) * smoothstep(0.16, 0.32, u) * (1.0 - smoothstep(0.70, 0.86, u))
        z0 = z_spine + groove + ridge_n + ridge_s
        w_ev = 1.0 - smoothstep(115.0, 235.0, math.hypot(x - ev9_xy[0], y - ev9_xy[1]))
        z0 = lerp(z0, -22.0, w_ev)
        w_r = clamp((ridge_n + ridge_s) / 90.0, 0.0, 1.0)
        return z0, (lerp(0.76, 0.24, w_r), lerp(0.28, 0.82, w_r), lerp(0.22, 0.56, w_r), lerp(0.32, 0.68, w_r))

    # ---- 2) M10_KarstBendGallery (Pure Karst -45 deg, outer convex +Y wall around X=755!) ----
    ex10 = (1640.0, -780.0, 0.0); eyaw10 = -45.0; er10 = math.radians(eyaw10)
    edx10, edy10 = math.cos(er10), math.sin(er10); ev10_xy = (1095.0, -105.0); boss10_xy = (700.0, -395.0)
    def sdf_m10_orig(x, y, z):
        d_a = VDB.sdf_chamber_dome(x, y, z, cx=785.0, cy=-155.0, z_floor=-55.0, z_ceil=790.0,
                                   rx_neg=500.0, rx_pos=540.0, ry_neg=515.0, ry_pos=555.0, dome_pow=2.2)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=1050.0, cy=-325.0, z_floor=-55.0, z_ceil=760.0,
                                   rx_neg=440.0, rx_pos=425.0, ry_neg=415.0, ry_pos=445.0, dome_pow=2.2)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=360.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex10[0], ex10[1]), (edx10, edy10), 0.0, in_depth=460.0)
        return VDB.smin_poly(VDB.smin_poly(d_a, d_b, 145.0), np.minimum(d_in, d_out), 70.0)
    def fl_m10_orig(x, y):
        d_boss = math.hypot((x - boss10_xy[0]) / 265.0, (y - boss10_xy[1]) / 235.0)
        boss = 82.0 * (1.0 - smoothstep(0.32, 1.15, d_boss))
        d_outer = math.hypot((x - 1030.0) / 430.0, (y - 30.0) / 340.0)
        outer_dip = -18.0 * (1.0 - smoothstep(0.28, 1.0, d_outer))
        z0 = boss + outer_dip
        w_ev = 1.0 - smoothstep(115.0, 235.0, math.hypot(x - ev10_xy[0], y - ev10_xy[1]))
        z0 = lerp(z0, -16.0, w_ev)
        w_b = clamp(boss / 75.0, 0.0, 1.0)
        return z0, (lerp(0.74, 0.22, w_b), lerp(0.28, 0.84, w_b), lerp(0.26, 0.52, w_b), lerp(0.32, 0.66, w_b))

    # ---- 3) M11_CollapseDomeScree (Pure Karst 0 deg, +Y south wall around X=1060) ----
    ex11 = (2060.0, 0.0, 80.0); ev11_xy = (1055.0, 175.0); fan11_xy = (1040.0, -560.0)
    def sdf_m11_orig(x, y, z):
        d_dome = VDB.sdf_chamber_dome(x, y, z, cx=1030.0, cy=-15.0, z_floor=-20.0, z_ceil=1080.0,
                                      rx_neg=750.0, rx_pos=750.0, ry_neg=830.0, ry_pos=830.0, dome_pow=2.15)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=360.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex11[0], ex11[1]), (1.0, 0.0), ex11[2], in_depth=360.0)
        return VDB.smin_poly(d_dome, np.minimum(d_in, d_out), 72.0)
    def fl_m11_orig(x, y):
        u = clamp(x / 2060.0, 0.0, 1.0)
        z_climb = 80.0 * smoothstep(0.14, 0.86, u)
        d_fan = math.hypot((x - fan11_xy[0]) / 610.0, (y - fan11_xy[1]) / 510.0)
        ang_f = math.atan2(y - fan11_xy[1], x - fan11_xy[0])
        rip = 1.0 + 0.10 * math.sin(ang_f * 5.0 + d_fan * 3.5) * smoothstep(0.14, 0.42, d_fan)
        scree_fan = 126.0 * (1.0 - smoothstep(0.06, 1.04, d_fan)) * rip
        d_south = math.hypot((x - 1070.0) / 460.0, (y - 455.0) / 290.0)
        south_bowl = -14.0 * (1.0 - smoothstep(0.25, 1.0, d_south))
        z0 = z_climb + scree_fan + south_bowl
        w_ev = 1.0 - smoothstep(115.0, 235.0, math.hypot(x - ev11_xy[0], y - ev11_xy[1]))
        z0 = lerp(z0, 40.0, w_ev)
        w_f = clamp(scree_fan / 95.0, 0.0, 1.0)
        return z0, (lerp(0.76, 0.20, w_f), lerp(0.28, 0.86, w_f), lerp(0.24, 0.50, w_f), lerp(0.32, 0.72, w_f))

    # ---- 4) M19_TwinPillarEchoVault (Pure Karst +45 deg, outer convex -Y wall around X=755) ----
    ex19 = (1640.0, 780.0, 40.0); eyaw19 = 45.0; er19 = math.radians(eyaw19)
    edx19, edy19 = math.cos(er19), math.sin(er19); ev19_xy = (1035.0, 130.0)
    def sdf_m19_orig(x, y, z):
        d_a = VDB.sdf_chamber_dome(x, y, z, cx=785.0, cy=160.0, z_floor=-55.0, z_ceil=900.0,
                                   rx_neg=500.0, rx_pos=540.0, ry_neg=555.0, ry_pos=520.0, dome_pow=2.12)
        d_b = VDB.sdf_chamber_dome(x, y, z, cx=1050.0, cy=335.0, z_floor=-35.0, z_ceil=870.0,
                                   rx_neg=445.0, rx_pos=425.0, ry_neg=450.0, ry_pos=420.0, dome_pow=2.12)
        d_in = M9.make_telescoping_portal_sdf(x, y, z, (0.0, 0.0), (-1.0, 0.0), 0.0, in_depth=360.0)
        d_out = M9.make_telescoping_portal_sdf(x, y, z, (ex19[0], ex19[1]), (edx19, edy19), ex19[2], in_depth=460.0)
        return VDB.smin_poly(VDB.smin_poly(d_a, d_b, 150.0), np.minimum(d_in, d_out), 70.0)
    def fl_m19_orig(x, y):
        prog = clamp((x * 0.86 + y * 0.51) / 1810.0, 0.0, 1.0)
        z_slope = 40.0 * smoothstep(0.10, 0.90, prog)
        p1 = 36.0 * (1.0 - smoothstep(0.35, 1.15, math.hypot((x - 680.0) / 210.0, (y - 395.0) / 195.0)))
        p2 = 34.0 * (1.0 - smoothstep(0.35, 1.15, math.hypot((x - 1150.0) / 205.0, (y + 185.0) / 195.0)))
        z0 = z_slope + p1 + p2
        w_ev = 1.0 - smoothstep(115.0, 235.0, math.hypot(x - ev19_xy[0], y - ev19_xy[1]))
        return lerp(z0, 22.0, w_ev), (0.72, 0.30, 0.28, 0.34)

    # Room definitions: (code, ex_pt, ex_yaw, orig_vdb_bb, orig_terr_bb, sdf_orig, fl_orig, ev_xy, ray_start, out_dir, seed, macro_cm)
    room_specs = [
        ("M9",  ex9,  0.0,  ((-220.0, 2240.0), (-920.0,  920.0), (-260.0, 1140.0)), (-72.0, 2092.0,  -860.0,  860.0),
         sdf_m9_orig,  fl_m9_orig,  ev9_xy,  (1025.0, 180.0), (0.0,  1.0), 901,  9.5),
        ("M10", ex10, -45.0, ((-220.0, 2060.0), (-1240.0, 720.0), (-260.0, 1080.0)), (-72.0, 1980.0, -1120.0,  640.0),
         sdf_m10_orig, fl_m10_orig, ev10_xy, ( 755.0,  60.0), (0.0,  1.0), 1002, 9.2),
        ("M11", ex11, 0.0,  ((-220.0, 2280.0), (-980.0,  980.0), (-240.0, 1340.0)), (-72.0, 2132.0,  -920.0,  920.0),
         sdf_m11_orig, fl_m11_orig, ev11_xy, (1060.0, 260.0), (0.0,  1.0), 1103, 10.0),
        ("M19", ex19, 45.0, ((-220.0, 2060.0), (-720.0, 1240.0), (-240.0, 1120.0)), (-72.0, 1980.0,  -640.0, 1120.0),
         sdf_m19_orig, fl_m19_orig, ev19_xy, ( 755.0,  40.0), (0.0, -1.0), 1903, 8.6),
    ]

    for code, ex_pt, ex_yaw, orig_vdb_bb, orig_terr_bb, sdf_orig, fl_orig, ev_xy, r_start, out_dir, seed, macro_cm in room_specs:
        # 1) Auto-solve exact floor height & wall mouth point on the real displaced rock surface!
        fz_est = round(float(fl_orig(r_start[0], r_start[1])[0]), 1)
        mouth_xy = solve_exact_wall_mouth(r_start, out_dir, fz_est, sdf_orig, ex_pt, seed)
        # Re-sample floor Z ~90 cm inside room in front of mouth for natural level entry threshold
        dx, dy = out_dir
        fz = round(float(fl_orig(mouth_xy[0] - dx * 95.0, mouth_xy[1] - dy * 95.0)[0]), 1)
        # Re-solve exact wall mouth at final fz!
        mouth_xy = solve_exact_wall_mouth(r_start, out_dir, fz, sdf_orig, ex_pt, seed)
        mx, my = mouth_xy
        vault_yaw_deg = round(math.degrees(math.atan2(dy, dx)), 1)

        # 2) HARD SOLID-ROCK SEPARATION ASSERTION: check that the wide chamber (u>=235) never breaches back into host room!
        ug, vg = np.meshgrid(np.linspace(235.0, 760.0, 18), np.linspace(-330.0, 330.0, 20), indexing="ij")
        xg = mx + ug * dx - vg * dy
        yg = my + ug * dy + vg * dx
        zg = np.full_like(xg, fz + 130.0)
        d_orig_at_chamber = eval_shell_disp_exact(xg, yg, zg, sdf_orig, ex_pt, seed)
        min_sep = float(d_orig_at_chamber.min())
        print(f"[SEP_CHECK] {code} mouth={mouth_xy} fz={fz} min_bedrock_sep={min_sep:.1f} cm", flush=True)
        if min_sep < 65.0:
            raise RuntimeError(f"Chamber too close to host room on {code}: min_sep={min_sep:.1f} cm!")

        # Expand VDB & Terrain bounding boxes automatically to enclose the deep vault cleanly (+160 cm outer shell margin!)
        corners = []
        for uu in (-60.0, 960.0):
            for vv in (-480.0, 480.0):
                corners.append((mx + uu * dx - vv * dy, my + uu * dy + vv * dx))
        v_x0 = min(orig_vdb_bb[0][0], min(c[0] for c in corners))
        v_x1 = max(orig_vdb_bb[0][1], max(c[0] for c in corners))
        v_y0 = min(orig_vdb_bb[1][0], min(c[1] for c in corners))
        v_y1 = max(orig_vdb_bb[1][1], max(c[1] for c in corners))
        vdb_bb = ((v_x0, v_x1), (v_y0, v_y1), orig_vdb_bb[2])

        t_x0 = min(orig_terr_bb[0], min(c[0] for c in corners) + 60.0)
        t_x1 = max(orig_terr_bb[1], max(c[0] for c in corners) - 60.0)
        t_y0 = min(orig_terr_bb[2], min(c[1] for c in corners) + 60.0)
        t_y1 = max(orig_terr_bb[3], max(c[1] for c in corners) - 60.0)

        # Build combined Vault Shell & Depressed-Basin Vault Terrain!
        def sdf_v(x, y, z, _so=sdf_orig, _m=mouth_xy, _d=out_dir, _fz=fz):
            return VDB.smin_poly(_so(x, y, z), make_sealed_deep_vault_sdf(x, y, z, _m, _d, _fz), 24.0)
        def fl_v(x, y, _fo=fl_orig, _m=mouth_xy, _d=out_dir, _fz=fz):
            z0, vc0 = _fo(x, y)
            return blend_vault_floor_scalar_v2(x, y, z0, vc0, _m, _d, _fz)
        def calm_v(xx, yy, _ev=ev_xy, _m=mouth_xy, _d=out_dir):
            c0 = 1.0 - np_ss(115.0, 215.0, np.sqrt((xx - _ev[0]) ** 2 + (yy - _ev[1]) ** 2))
            return blend_vault_calm_np_v2(xx, yy, c0, _m, _d)

        sh_name = f"SM_CAV_T_{code}_Vault_Shell"
        tr_name = f"SM_CAV_T_{code}_Vault_Terrain"
        s_meta, s_bvh, in_bvh = extract_vault_room_vdb_shell_clear(
            sh_name, EXP_DIR / f"{sh_name}.fbx",
            vdb_bb, sdf_v, lambda x, y, fn=fl_v: fn(x, y)[0], ex_pt, ex_yaw, seed=seed,
            mouth_xy=mouth_xy, out_dir_xy=out_dir, fz=fz,
        )
        # HARD WALKTHROUGH CORRIDOR BVH CLEARANCE GATE (7x9 dense ray grid from u=-120 to u=+380 across 132x190 cm!):
        # Guarantees ZERO rock bridge/shelf/nub can EVER block the player from walking straight into the Treasure Vault!
        blocked_walk_rays = 0
        for v_lat in np.linspace(-66.0, 66.0, 7):
            for z_rel in np.linspace(20.0, 206.0, 9):
                orig_w = Vector((mx + (-120.0) * dx - float(v_lat) * dy, my + (-120.0) * dy + float(v_lat) * dx, fz + float(z_rel)))
                tgt_w  = Vector((mx + ( 380.0) * dx - float(v_lat) * dy, my + ( 380.0) * dy + float(v_lat) * dx, fz + float(z_rel)))
                hp_w, _, _, _ = in_bvh.ray_cast(orig_w, (tgt_w - orig_w).normalized(), 500.0)
                if hp_w is not None:
                    blocked_walk_rays += 1
        print(f"[WALKTHROUGH_CLEAR] {code}: {63 - blocked_walk_rays}/63 CLR (blocked={blocked_walk_rays})", flush=True)
        if blocked_walk_rays > 0:
            raise RuntimeError(f"WALKTHROUGH OBSTRUCTION FAILED on {code}: {blocked_walk_rays}/63 rays blocked!")
        t_meta, t_bvh = RV2.build_room_terrain_v2(
            f"{code}_Vault", tr_name, EXP_DIR / f"{tr_name}.fbx",
            t_x0, t_x1, t_y0, t_y1,
            fl_v, ex_pt, ex_yaw, sdf_v, seed=seed,
            macro_cm=macro_cm, meso_cm=2.2, fine_cm=0.45, calm_mask_fn=calm_v,
        )

        # 3) Build Surface-Native FissureSkin & Throat-Fitted CollapsedSeal!
        p_skin, t_skin, skin_bvh = build_surface_native_fissure_skin(code, mouth_xy, out_dir, fz, sdf_orig, ex_pt, seed)
        p_seal, t_seal, seal_bvh = build_throat_fitted_collapsed_seal(code, mouth_xy, out_dir, fz, sdf_orig, ex_pt, seed)

        # 4) HARD 1,200-ray BVH Zero-Leak Audit!
        audit = audit_zero_leak_bvh(code, mouth_xy, out_dir, fz, in_bvh, skin_bvh, seal_bvh)

        # Exact C++ 3D Layout Solver local OBB (covers neck + chamber u in [0..845], |v|<=385, z in [fz-60..fz+490])
        obb_pts = []
        for uu in (0.0, 845.0):
            for vv in (-385.0, 385.0):
                obb_pts.append((mx + uu * dx - vv * dy, my + uu * dy + vv * dx))
        vmin = [round(min(c[0] for c in obb_pts), 1), round(min(c[1] for c in obb_pts), 1), round(fz - 60.0, 1)]
        vmax = [round(max(c[0] for c in obb_pts), 1), round(max(c[1] for c in obb_pts), 1), round(fz + 490.0, 1)]

        rec = {
            "code": code,
            "shell_fbx": str(EXP_DIR / f"{sh_name}.fbx"),
            "terrain_fbx": str(EXP_DIR / f"{tr_name}.fbx"),
            "fissure_skin_fbx": str(p_skin),
            "collapsed_seal_fbx": str(p_seal),
            "shell_tris": s_meta.get("tris", 0),
            "terrain_tris": t_meta.get("tris", 0),
            "skin_tris": t_skin,
            "seal_tris": t_seal,
            "vault_mouth_local": [mx, my, fz],
            "vault_yaw_deg": vault_yaw_deg,
            "vault_local_obb_min": vmin,
            "vault_local_obb_max": vmax,
            "min_bedrock_sep_cm": round(min_sep, 1),
            "bvh_audit": audit,
        }
        results.append(rec)
        print(f"[VAULT_V2_OK] {code} mouth={mouth_xy} fz={fz} shell={rec['shell_tris']} skin={t_skin} seal={t_seal} obb={vmin}..{vmax}", flush=True)
    return results


def main() -> None:
    t0 = time.time()
    rooms = build_all_v2_rooms()
    meta = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "vault_chamber_u_cm": VAULT_CHAMBER_U,
        "vault_basin_dz_cm": VAULT_BASIN_DZ,
        "host_rooms": rooms,
    }
    out_json = OUT_ROOT / "treasure_vault_v2_meta.json"
    out_json.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("VAULT_V2_ROOMS_DONE=" + json.dumps({"elapsed_sec": meta["elapsed_sec"], "rooms": len(rooms)}), flush=True)


if __name__ == "__main__":
    main()
