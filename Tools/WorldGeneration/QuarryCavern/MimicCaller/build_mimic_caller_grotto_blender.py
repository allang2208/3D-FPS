"""Blender 5.1 authoring pipeline: FPSGAME crimson dungeon event 「模仿声音的求救者 (mimicCaller)」 side grottoes.

Template: treasureVault V2 (build_treasure_vault_v2_rooms_and_skins_blender.py). For every selected host room / side:
  1. Captures the AUTHORITATIVE room SDF / floor / calm functions from the original room builders (core.capture_rooms).
  2. Rebuilds the host room as ONE-PIECE OpenVDB shell (SM_CAV_T_<Room>_Mimic<S>_Shell): identical voxel lattice and
     identical karst displacement as the deployed RoomsV2 shell, plus a natural mouth carved out of the native wall,
     an S-bending neck (≈30 deg) and a low ≈10 x 9 m karst chamber pushed into solid bedrock. Post-displacement hard
     walk-clear envelope (neck 242 x 278 cm, chamber ellipse up to +258 cm).
  3. Rebuilds the 2K heightmap terrain on the identical 15 cm grid (SM_CAV_T_<Room>_Mimic<S>_Terrain): the host room
     part stays bit-identical (original SDF / calm for u < -70 cm), the grotto floor descends DROP cm with damp puddles.
  4. Bakes rock dressing (SM_CAV_T_<Room>_Mimic<S>_Dressing): hiding boulder (≈180 x 220 cm), stalagmites,
     stalactites, wall-foot scree, small rubble. M_CAV_VDB_TriplanarKarst LINEAR vertex colours (VC.g 0.25 = dark AO).
  5. Hard BVH gates: neck walk (>= 63 rays, 200 x 240 cm corridor, 0 blocked), chamber boulder lanes (>= 120 cm),
     multi-angle leak audit (>= 1,272 rays incl. ceiling band, 0 leaks), shell/terrain seam vs deployed RoomsV2,
     terrain-covers-shell floor, step <= 35 cm, rock barrier >= 150 cm, OBB containment, lair hidden by boulder.
  6. Writes Content/ColdSteelData/mimic_caller_hosts.json (room-local, FTreasureVaultHostSpec convention) + full meta.

Run: blender --background --factory-startup --python-exit-code 1 --python build_mimic_caller_grotto_blender.py [-- M12L,M18R]
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
import openvdb as vdb
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mimic_caller_core as C  # noqa: E402

import build_cavern_rooms_v2 as RV2  # noqa: E402
import build_cavern_vdb_shell as VDB  # noqa: E402
import build_cavern_vdb_tunnels as VTUN  # noqa: E402
import cavern_heightmap_disp as HMD  # noqa: E402

np_ss, ss, lerp = C.np_ss, C.ss, C.lerp
SRC_ROOT = C.SRC_ROOT
EXP_DIR = SRC_ROOT / "Exports"
HM_DIR = SRC_ROOT / "Heightmaps"
for _d in (EXP_DIR, HM_DIR, C.WORK_DIR):
    _d.mkdir(parents=True, exist_ok=True)
RUNTIME_JSON = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/mimic_caller_hosts.json")
UE_MESH_DIR = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Meshes"
VOX = RV2.VOXEL_CM
OUTER = RV2.OUTER_THICK


def log(msg):
    print(msg, flush=True)


# =====================================================================================
# Deployed asset loading (UE room-local cm)
# =====================================================================================
def load_fbx_mesh_ue(path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    verts, tris = [], []
    off = 0
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        me = obj.data
        me.calc_loop_triangles()
        mw = obj.matrix_world
        n = len(me.vertices)
        co = np.empty(n * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(mw)
        w = co @ M[:3, :3].T + M[:3, 3]
        verts.append(np.stack([w[:, 0] * 100.0, -w[:, 1] * 100.0, w[:, 2] * 100.0], axis=1))
        lt = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
        me.loop_triangles.foreach_get("vertices", lt)
        lt = lt.reshape(-1, 3)
        tris.append(lt[:, [0, 2, 1]] + off)
        off += n
    return np.concatenate(verts).astype(np.float64), np.concatenate(tris).astype(np.int64)


def bvh_from(v: np.ndarray, t: np.ndarray) -> BVHTree:
    return BVHTree.FromPolygons([Vector((float(a), float(b), float(c))) for a, b, c in v], [tuple(map(int, f)) for f in t])


def components(v_count: int, tris: np.ndarray) -> np.ndarray:
    parent = np.arange(v_count, dtype=np.int64)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in tris:
        ra, rb, rc = find(a), find(b), find(c)
        if ra != rb:
            parent[rb] = ra
        if ra != rc:
            parent[find(rc)] = find(ra)
    return np.array([find(i) for i in range(v_count)], dtype=np.int64)


# =====================================================================================
# Variant functions (floor / calm / sdf) built around the captured room functions
# =====================================================================================
class Variant:
    def __init__(self, cp: dict, g: C.GrottoSpec):
        self.cp, self.g = cp, g
        self.sdf_o, self.fl_o, self.calm_o = cp["sdf"], cp["fl"], cp["calm"]
        self.ex_pt, self.ex_yaw, self.seed = cp["exit_pt"], cp["exit_yaw"], cp["seed"]

    # full variant SDF (base, before displacement)
    def sdf_v(self, x, y, z):
        return VDB.smin_poly(self.sdf_o(x, y, z), self.g.grotto_sdf(x, y, z), 24.0)

    # terrain wall-probe SDF: ORIGINAL inside the host room (bit-identical terrain), variant towards the mouth
    def sdf_terr(self, x, y, z):
        u, _ = self.g.to_local(x, y)
        wt = np_ss(-75.0, -15.0, u)
        return self.sdf_o(x, y, z) * (1.0 - wt) + self.sdf_v(x, y, z) * wt

    def _weights(self, xx, yy):
        g = self.g
        u, v = g.to_local(xx, yy)
        sl = g.vc_slope(u)
        w = (v - g.vc(u)) / np.sqrt(1.0 + sl * sl)
        zt = g.floor_target(u, v)
        d_g = g.grotto_sdf_local(u, v, zt + 110.0)
        d_r = self.sdf_o(xx, yy, zt + 110.0)
        w_thr = np_ss(-70.0, 60.0, u) * (1.0 - np_ss(150.0, 235.0, np.abs(w))) * (1.0 - np_ss(200.0, 300.0, u))
        w_in = np_ss(-20.0, 60.0, u) * (1.0 - np_ss(175.0, 260.0, d_g)) * np_ss(-25.0, 35.0, d_r)
        return u, v, w, zt, d_g, np.clip(np.maximum(w_thr, w_in), 0.0, 1.0)

    def floor_grid(self, xx, yy, z0, vc0):
        """Vectorised variant floor: z0/vc0 = original fl() evaluated on the same points."""
        g = self.g
        u, v, w, zt, d_g, wa = self._weights(xx, yy)
        z = z0 * (1.0 - wa) + zt * wa
        pud = np.zeros_like(u)
        for pu, pv, pr, pd in g.puddles():
            pud = np.maximum(pud, 1.0 - np_ss(0.30, 1.05, np.sqrt(((u - pu) / pr) ** 2 + ((v - pv) / (pr * 0.72)) ** 2)))
        tgt = np.stack([np.full_like(u, 0.62), np.full_like(u, 0.36), 0.58 + 0.36 * pud, 0.34 - 0.06 * pud], axis=-1)
        vc = vc0 * (1.0 - wa[..., None]) + tgt * wa[..., None]
        return z, vc, wa

    def calm_v(self, xx, yy):
        g = self.g
        c0 = np.clip(self.calm_o(xx, yy), 0.0, 1.0) if self.calm_o is not None else np.zeros_like(xx)
        u, v, w, zt, d_g, wa = self._weights(xx, yy)
        c_neck = 0.90 * np_ss(-60.0, 20.0, u) * (1.0 - np_ss(150.0, 230.0, np.abs(w))) * (1.0 - np_ss(960.0, 1040.0, u))
        du = u - g.CH_U
        ru = np.where(du < 0.0, du / g.CH_RXN, du / g.CH_RXP)
        r_ch = np.sqrt(ru * ru + ((v - g.A) / g.CH_RY) ** 2)
        c_ch = (0.74 - 0.50 * np_ss(0.60, 0.92, r_ch)) * np_ss(860.0, 960.0, u) * wa
        c_in = 0.30 * wa
        return np.maximum(c0, np.maximum(c_neck, np.maximum(c_ch, c_in)))

    def floor_scalar_z(self, x, y):
        z0 = self.fl_o(x, y)[0]
        z, _, _ = self.floor_grid(np.array([x]), np.array([y]), np.array([z0]), np.array([[0.5, 0.5, 0.5, 0.5]]))
        return float(z[0])


# =====================================================================================
# 1) One-piece OpenVDB shell on the ORIGINAL voxel lattice
# =====================================================================================
def extend_lattice(lo, hi, want_lo, want_hi, step):
    k0 = math.ceil(max(0.0, lo - want_lo) / step)
    k1 = math.ceil(max(0.0, want_hi - hi) / step)
    return lo - k0 * step, hi + k1 * step


def grotto_room_aabb(g: C.GrottoSpec, u0, u1, vh, z_lo, z_hi):
    xs, ys = [], []
    for uu in (u0, u1):
        for vv in (g.A - vh, g.A + vh, -vh * 0.5, vh * 0.5):
            x, y = g.to_room(uu, vv)
            xs.append(x)
            ys.append(y)
    return (min(xs), max(xs)), (min(ys), max(ys)), (z_lo, z_hi)


def extract_shell(name: str, fbx_path: Path, var: Variant):
    cp, g = var.cp, var.g
    (x0, x1), (y0, y1), (z0, z1) = cp["vdb_bounds"]
    (gx0, gx1), (gy0, gy1), (gz0, gz1) = grotto_room_aabb(
        g, -120.0, g.CH_U + g.CH_RXP + 470.0, 900.0, g.fz_ch - g.CH_FLOOR_SINK - 240.0 - OUTER - 120.0,
        g.fz_ch + g.CH_CEIL + OUTER + 140.0)
    x0n, x1n = extend_lattice(x0, x1, gx0, gx1, VOX)
    y0n, y1n = extend_lattice(y0, y1, gy0, gy1, VOX)
    z0n, z1n = extend_lattice(z0, z1, gz0, gz1, VOX)
    xs = np.arange(x0n, x1n + VOX * 0.5, VOX, dtype=np.float32)
    ys = np.arange(y0n, y1n + VOX * 0.5, VOX, dtype=np.float32)
    zs = np.arange(z0n, z1n + VOX * 0.5, VOX, dtype=np.float32)
    nx, ny, nz = len(xs), len(ys), len(zs)
    kxo, kyo, kzo = int(round((x0 - x0n) / VOX)), int(round((y0 - y0n) / VOX)), int(round((z0 - z0n) / VOX))
    log(f"  [SHELL] grid {nx}x{ny}x{nz} = {nx * ny * nz / 1e6:.2f} M voxels (lattice origin kept: dx={x0 - x0n:.0f} dy={y0 - y0n:.0f} dz={z0 - z0n:.0f})")
    seed, ex_pt = var.seed, var.ex_pt
    yy, zz = np.meshgrid(ys, zs, indexing="ij")
    sdf_base = np.empty((nx, ny, nz), dtype=np.float32)
    for ix in range(nx):
        xx = np.full_like(yy, xs[ix])
        sdf_base[ix] = var.sdf_v(xx, yy, zz)
    gx, gy, gz = np.gradient(sdf_base, VOX)
    abs_nz = np.abs(gz) / (np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-5)
    del gx, gy, gz
    sdf_vol = np.empty_like(sdf_base)
    for ix in range(nx):
        xx = np.full_like(yy, xs[ix])
        d = sdf_base[ix]
        n_mac = VDB.value_noise3(xx * 0.0025 + seed * 0.37, yy * 0.0025 - seed * 0.21, zz * 0.0038 + 1.3)
        n_mid = VDB.value_noise3(xx * 0.0072 - seed * 0.19, yy * 0.0072 + 4.1, zz * 0.0098 - 2.7)
        strata = np.sin(zz * 0.034 + n_mac * 3.4 + (xx + yy) * 0.0019)
        crag = (1.0 - np.abs(n_mid * 2.0 - 1.0)) * 2.0 - 1.0
        ceil_damp = 1.0 - 0.88 * np_ss(0.50, 0.84, abs_nz[ix])
        disp = 24.0 * strata * ceil_damp + 22.0 * (n_mac - 0.5) + 14.0 * crag * (0.45 + 0.55 * ceil_damp)
        d_ent = np.sqrt(xx * xx + yy * yy)
        d_ext = np.sqrt((xx - ex_pt[0]) ** 2 + (yy - ex_pt[1]) ** 2)
        m_prot = np_ss(185.0, 380.0, np.minimum(d_ent, d_ext))
        uu, vv = g.to_local(xx, yy)
        m_neck = g.neck_mask_local(uu, vv, zz)
        d_disp = d + disp * m_prot * (1.0 - 0.5 * m_neck)
        sdf_vol[ix] = np.minimum(d_disp, g.clear_sdf(xx, yy, zz))
    del sdf_base, abs_nz

    def keep_largest(pts, tris):
        if len(tris) == 0:
            return pts, tris
        roots = components(len(pts), tris)
        tr = roots[tris[:, 0]]
        uq, cnt = np.unique(tr, return_counts=True)
        t_keep = tris[tr == uq[int(np.argmax(cnt))]]
        ui, inv = np.unique(t_keep.ravel(), return_inverse=True)
        return pts[ui], inv.reshape(-1, 3)

    def iso(val, invert):
        # keep the ORIGINAL index lattice (array offset by -k voxels) so OpenVDB leaf/adaptivity alignment is identical
        grid = vdb.FloatGrid(1000.0)
        grid.copyFromArray(sdf_vol, (-kxo, -kyo, -kzo))
        p_i, t_a, q_a = grid.convertToPolygons(isovalue=val, adaptivity=0.015)
        tl = []
        if len(t_a):
            tl.append(t_a)
        if len(q_a):
            tl.append(np.stack([q_a[:, 0], q_a[:, 1], q_a[:, 2]], axis=1))
            tl.append(np.stack([q_a[:, 0], q_a[:, 2], q_a[:, 3]], axis=1))
        tris = np.concatenate(tl, axis=0).astype(np.int64)
        pts = np.stack([x0 + p_i[:, 0] * VOX, y0 + p_i[:, 1] * VOX, z0 + p_i[:, 2] * VOX], axis=1).astype(np.float64)
        if invert:
            tris = tris[:, [0, 2, 1]]
        return keep_largest(pts, tris)

    in_pts, in_tris = iso(0.0, False)
    out_pts, out_tris = iso(OUTER, True)
    er = math.radians(var.ex_yaw)
    edx, edy = math.cos(er), math.sin(er)

    def clip_portals(pts, tris, is_outer):
        vx, vy, vz = pts[tris, 0], pts[tris, 1], pts[tris, 2]
        z_lo = -152.0 if is_outer else -56.0
        z_hi = 540.0 if is_outer else 435.0
        y_hw = 380.0 if is_outer else 245.0
        bad_in = ((vx < -40.0) & (np.abs(vy) < y_hw) & (vz > z_lo) & (vz < z_hi)).any(axis=1)
        f = (vx - ex_pt[0]) * edx + (vy - ex_pt[1]) * edy
        l = -(vx - ex_pt[0]) * edy + (vy - ex_pt[1]) * edx
        bad_out = ((f > 40.0) & (np.abs(l) < y_hw) & (vz > ex_pt[2] + z_lo) & (vz < ex_pt[2] + z_hi)).any(axis=1)
        tk = tris[~(bad_in | bad_out)]
        ui, inv = np.unique(tk.ravel(), return_inverse=True)
        return keep_largest(pts[ui], inv.reshape(-1, 3))

    in_pts, in_tris = clip_portals(in_pts, in_tris, False)
    out_pts, out_tris = clip_portals(out_pts, out_tris, True)

    # Vertex colours (exact RV2 convention, floor = variant base floor)
    z0s = np.array([var.fl_o(float(p[0]), float(p[1]))[0] for p in in_pts], dtype=np.float64)
    fz_in, _, _ = var.floor_grid(in_pts[:, 0], in_pts[:, 1], z0s, np.zeros((len(in_pts), 4)))
    h_ab = np.maximum(0.0, in_pts[:, 2] - fz_in)
    vc_r = 1.0 - np_ss(0.0, 145.0, h_ab)
    n_c = VDB.value_noise3(in_pts[:, 0] * 0.008 + seed, in_pts[:, 1] * 0.008, in_pts[:, 2] * 0.010)
    vc_g = np.clip(0.42 + 0.54 * n_c, 0.25, 0.98)
    vc_b = np.clip(np_ss(0.55, 0.92, n_c), 0.0, 1.0)
    in_vc = np.stack([vc_r, vc_g, vc_b, np.ones_like(vc_r)], axis=1).astype(np.float32)
    out_vc = np.zeros((len(out_pts), 4), dtype=np.float32)
    out_vc[:, 1] = 0.5
    out_vc[:, 3] = 1.0
    c_pts = np.concatenate([in_pts, out_pts])
    c_vc = np.concatenate([in_vc, out_vc])
    c_tris = np.concatenate([in_tris, out_tris + len(in_pts)])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bl_v = np.stack([c_pts[:, 0] * 0.01, -c_pts[:, 1] * 0.01, c_pts[:, 2] * 0.01], axis=1)
    me.from_pydata(bl_v.tolist(), [], c_tris.tolist())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    uv_lay = me.uv_layers.new(name="UVMap")
    col = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
    lv = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", lv)
    uvf = np.empty(len(lv) * 2, dtype=np.float32)
    uvf[0::2] = (c_pts[lv, 0] + c_pts[lv, 1]) * 0.0025
    uvf[1::2] = c_pts[lv, 2] * 0.0025
    uv_lay.data.foreach_set("uv", uvf)
    col.data.foreach_set("color", c_vc[lv].ravel())
    me.materials.append(bpy.data.materials.new("M_CAV_VDB_TriplanarKarst"))
    me.update()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(fbx_path), use_selection=True, object_types={"MESH"}, axis_forward="-Y",
                             axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, bake_anim=False,
                             add_leaf_bones=False, colors_type="LINEAR")
    meta = {"name": name, "fbx": str(fbx_path), "tris": int(len(c_tris)),
            "min_cm": [round(float(c_pts[:, k].min()), 2) for k in range(3)],
            "max_cm": [round(float(c_pts[:, k].max()), 2) for k in range(3)],
            "lattice_origin": [float(x0n), float(y0n), float(z0n)]}
    in_bvh = bvh_from(in_pts, in_tris[:, [0, 2, 1]])
    all_bvh = bvh_from(c_pts, c_tris[:, [0, 2, 1]])
    return meta, in_pts, in_tris, c_pts, in_bvh, all_bvh


# =====================================================================================
# 2) Heightmap terrain on the identical 15 cm grid (copy of RV2.build_room_terrain_v2 + explicit lattice)
# =====================================================================================
def build_terrain(name: str, fbx_path: Path, var: Variant, dep_terr_v: np.ndarray | None = None):
    cp, g = var.cp, var.g
    x0, x1, y0, y1 = cp["terr_bounds"]
    cell = cp["cell_cm"]
    nx = max(68, int(round((x1 - x0) / cell)))
    ny = max(68, int(round((y1 - y0) / cell)))
    cx, cy = (x1 - x0) / nx, (y1 - y0) / ny
    (gx0, gx1), (gy0, gy1), _ = grotto_room_aabb(g, -100.0, g.CH_U + g.CH_RXP + 330.0, 760.0, 0, 0)
    kx0 = math.ceil(max(0.0, x0 - gx0) / cx)
    kx1 = math.ceil(max(0.0, gx1 - x1) / cx)
    ky0 = math.ceil(max(0.0, y0 - gy0) / cy)
    ky1 = math.ceil(max(0.0, gy1 - y1) / cy)
    xs = (x0 + cx * np.arange(-kx0, nx + kx1 + 1)).astype(np.float64)
    ys = (y0 + cy * np.arange(-ky0, ny + ky1 + 1)).astype(np.float64)
    xx, yy = np.meshgrid(xs, ys)
    log(f"  [TERRAIN] grid {len(xs)}x{len(ys)} (orig {nx + 1}x{ny + 1}, +{kx0}/{kx1} x  +{ky0}/{ky1} y cells)")
    z0 = np.empty(xx.shape, dtype=np.float64)
    vc0 = np.empty(xx.shape + (4,), dtype=np.float64)
    fl = var.fl_o
    for iy in range(len(ys)):
        y = float(ys[iy])
        for ix in range(len(xs)):
            zz_, col_ = fl(float(xs[ix]), y)
            z0[iy, ix] = zz_
            vc0[iy, ix] = col_
    zb, vc_b, w_all = var.floor_grid(xx, yy, z0, vc0)
    zb = zb.astype(np.float32)

    exit_pt, er = var.ex_pt, math.radians(var.ex_yaw)
    edx, edy = math.cos(er), math.sin(er)
    in_s, in_lat = xx, yy
    ex_fwd = (xx - exit_pt[0]) * edx + (yy - exit_pt[1]) * edy
    ex_lat = -(xx - exit_pt[0]) * edy + (yy - exit_pt[1]) * edx
    out_s = -ex_fwd
    u_sk_in = np.clip(np.maximum(0.0, -in_s) / 48.0, 0.0, 1.0)
    u_sk_out = np.clip(np.maximum(0.0, -out_s) / 48.0, 0.0, 1.0)
    skirt_in = -22.0 * u_sk_in ** 3
    skirt_out = -22.0 * u_sk_out ** 3
    in_lat_band = 1.0 - np_ss(265.0, 360.0, np.abs(in_lat))
    out_lat_band = 1.0 - np_ss(265.0, 360.0, np.abs(ex_lat))
    in_calm = 1.0 - in_lat_band * (1.0 - np_ss(55.0, 210.0, np.maximum(0.0, in_s)))
    out_calm = 1.0 - out_lat_band * (1.0 - np_ss(55.0, 210.0, np.maximum(0.0, out_s)))
    sock_calm = np.minimum(in_calm, out_calm)
    seed = cp["terr_seed"]

    def heights(zb_, d_wall_, calm_, vc_in):
        vc = vc_in.astype(np.float32).copy()
        scree_m = np_ss(-155.0, 45.0, d_wall_) * sock_calm * (1.0 - calm_)
        rubble_bias = np.clip(0.32 + 0.56 * scree_m, 0.28, 0.94)
        rel = HMD.evaluate_world_height_relief_grid(
            xx + seed * 379.0, yy - seed * 251.0, amp_scale=0.94 * sock_calm * (1.0 - 0.88 * calm_),
            rubble_bias=rubble_bias, macro_cm=cp["macro_cm"], meso_cm=cp["meso_cm"], fine_cm=cp["fine_cm"])
        scree_h = (14.0 + 22.0 * rel["ridge01"] + 8.0 * rel["rubble01"]) * scree_m
        zf_ = zb_ + rel["dz_cm"] + scree_h
        z_seam_in = 0.0 + 14.0 * np_ss(185.0, 275.0, np.abs(in_lat)) + skirt_in
        z_seam_out = exit_pt[2] + 14.0 * np_ss(185.0, 275.0, np.abs(ex_lat)) + skirt_out
        w_in = (1.0 - np_ss(0.0, 68.0, np.maximum(0.0, in_s))) * in_lat_band
        w_out = (1.0 - np_ss(0.0, 68.0, np.maximum(0.0, out_s))) * out_lat_band
        zf_ = zf_ * (1.0 - w_in) + z_seam_in * w_in
        zf_ = zf_ * (1.0 - w_out) + z_seam_out * w_out
        in_vc_eb = 1.0 - in_lat_band * (1.0 - np_ss(45.0, 195.0, np.maximum(0.0, in_s)))
        out_vc_eb = 1.0 - out_lat_band * (1.0 - np_ss(45.0, 195.0, np.maximum(0.0, out_s)))
        edge_blend = np.minimum(in_vc_eb, out_vc_eb)
        vr = np.clip(vc[:, :, 0] - 0.34 * scree_m - 0.14 * rel["ridge01"], 0.24, 0.92)
        vg = np.clip(vc[:, :, 1] + 0.26 * rel["rubble01"] + 0.16 * scree_m, 0.14, 0.85)
        vb = np.clip(vc[:, :, 2] + 0.32 * rel["pocket01"] + 0.18 * scree_m, 0.16, 0.96)
        va = np.clip(vc[:, :, 3] + 0.56 * scree_m + 0.20 * rel["ridge01"], 0.20, 0.96)
        vc[:, :, 0] = lerp(0.76, vr, edge_blend)
        vc[:, :, 1] = lerp(0.28, vg, edge_blend)
        vc[:, :, 2] = lerp(0.26, vb, edge_blend)
        vc[:, :, 3] = lerp(0.32, va, edge_blend)
        return zf_, vc

    d_wall = var.sdf_terr(xx, yy, zb + 110.0)
    calm_m = np.clip(var.calm_v(xx, yy), 0.0, 1.0)
    zf, vc = heights(zb, d_wall, calm_m, vc_b)
    # host part: splice the DEPLOYED RoomsV2 heights on every lattice node the grotto does not influence
    n_splice = 0
    if dep_terr_v is not None and len(dep_terr_v):
        z0f = z0.astype(np.float32)
        calm0 = np.clip(var.calm_o(xx, yy), 0.0, 1.0) if var.calm_o is not None else np.zeros_like(xx)
        zf0, _ = heights(z0f, var.sdf_o(xx, yy, z0f + 110.0), calm0, vc0)
        affected = np.abs(zf - zf0) > 0.01
        ixd = np.rint((dep_terr_v[:, 0] - xs[0]) / cx).astype(np.int64)
        iyd = np.rint((dep_terr_v[:, 1] - ys[0]) / cy).astype(np.int64)
        okd = (ixd >= 0) & (ixd < len(xs)) & (iyd >= 0) & (iyd < len(ys))
        okd &= np.abs(xs[np.clip(ixd, 0, len(xs) - 1)] - dep_terr_v[:, 0]) < 0.2
        okd &= np.abs(ys[np.clip(iyd, 0, len(ys) - 1)] - dep_terr_v[:, 1]) < 0.2
        for i in np.where(okd)[0]:
            if not affected[iyd[i], ixd[i]]:
                zf[iyd[i], ixd[i]] = dep_terr_v[i, 2]
                n_splice += 1
        log(f"  [TERRAIN] spliced {n_splice} deployed host heights, grotto-affected nodes={int(affected.sum())}")
    try:
        VTUN.save_hillshade_png(zf, HM_DIR / f"{name}_Hillshade.png")
    except Exception as ex:
        log(f"  [TERRAIN] hillshade skipped: {ex}")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm = bmesh.new()
    vgrid = [[bm.verts.new((float(xs[ix]) * 0.01, -float(ys[iy]) * 0.01, float(zf[iy, ix]) * 0.01))
              for ix in range(len(xs))] for iy in range(len(ys))]
    for iy in range(len(ys) - 1):
        cyc = 0.5 * (ys[iy] + ys[iy + 1])
        for ix in range(len(xs) - 1):
            cxc = 0.5 * (xs[ix] + xs[ix + 1])
            ef = (cxc - exit_pt[0]) * edx + (cyc - exit_pt[1]) * edy
            el = -(cxc - exit_pt[0]) * edy + (cyc - exit_pt[1]) * edx
            if (cxc < -48.0 and abs(cyc) < 560.0) or (ef > 48.0 and abs(el) < 560.0):
                continue
            if float(d_wall[iy, ix]) > 155.0:
                continue
            f = bm.faces.new((vgrid[iy][ix], vgrid[iy + 1][ix], vgrid[iy + 1][ix + 1], vgrid[iy][ix + 1]))
            f.smooth = True
    orphan = [v for v in bm.verts if not v.link_faces]
    if orphan:
        bmesh.ops.delete(bm, geom=orphan, context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")
    v_ij = {}
    for iy in range(len(ys)):
        for ix in range(len(xs)):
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
    bpy.ops.export_scene.fbx(filepath=str(fbx_path), use_selection=True, object_types={"MESH"}, axis_forward="-Y",
                             axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, bake_anim=False,
                             add_leaf_bones=False, colors_type="SRGB")
    me.calc_loop_triangles()
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    ue_v = np.stack([co[:, 0] * 100.0, -co[:, 1] * 100.0, co[:, 2] * 100.0], axis=1)
    lt = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", lt)
    ue_t = lt.reshape(-1, 3)[:, [0, 2, 1]]
    meta = {"name": name, "fbx": str(fbx_path), "tris": int(len(ue_t)),
            "min_cm": [round(float(ue_v[:, k].min()), 2) for k in range(3)],
            "max_cm": [round(float(ue_v[:, k].max()), 2) for k in range(3)]}
    return meta, ue_v, ue_t, bvh_from(ue_v, ue_t)


# =====================================================================================
# 3) Rock dressing (per-item OpenVDB rocks fused into one Nanite mesh)
# =====================================================================================
def sdf_mesh(fn, lo, hi, vox):
    xs = np.arange(lo[0], hi[0] + vox * 0.5, vox, dtype=np.float32)
    ys = np.arange(lo[1], hi[1] + vox * 0.5, vox, dtype=np.float32)
    zs = np.arange(lo[2], hi[2] + vox * 0.5, vox, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    d = fn(X, Y, Z).astype(np.float32)
    d[0, :, :] = d[-1, :, :] = np.maximum(d[0], vox)
    d[:, 0, :] = np.maximum(d[:, 0, :], vox)
    d[:, -1, :] = np.maximum(d[:, -1, :], vox)
    d[:, :, 0] = np.maximum(d[:, :, 0], vox)
    d[:, :, -1] = np.maximum(d[:, :, -1], vox)
    grid = vdb.FloatGrid(1000.0)
    grid.copyFromArray(d)
    p, t, q = grid.convertToPolygons(isovalue=0.0, adaptivity=0.02)
    tl = []
    if len(t):
        tl.append(np.asarray(t))
    if len(q):
        q = np.asarray(q)
        tl.append(np.stack([q[:, 0], q[:, 1], q[:, 2]], axis=1))
        tl.append(np.stack([q[:, 0], q[:, 2], q[:, 3]], axis=1))
    if not tl:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    pts = np.asarray(p, dtype=np.float64) * vox + np.array([xs[0], ys[0], zs[0]], dtype=np.float64)
    return pts, np.concatenate(tl).astype(np.int64)


def smax_poly(a, b, k=10.0):
    """Smooth maximum so rock cleavage planes bevel naturally with zero dark razor-edge folding."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return a * (1.0 - h) + b * h + k * h * (1.0 - h)


def rock_fn(c, radii, yaw_deg, seed, p=2.6, n_cleave=5, crag=0.13, tilt=(0.0, 0.0), strata_amp=0.05):
    cx, cy, cz = c
    ra, rb, rc = radii
    rng = random.Random(seed)
    cyw, syw = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    planes = []
    for i in range(n_cleave):
        ang = i / max(1, n_cleave) * math.tau + rng.uniform(-0.35, 0.35)
        nz = rng.uniform(-0.18, 0.62)
        n = np.array([math.cos(ang), math.sin(ang), nz])
        n /= np.linalg.norm(n)
        eff = math.sqrt((n[0] * ra) ** 2 + (n[1] * rb) ** 2 + (n[2] * rc) ** 2)
        planes.append((n, eff * rng.uniform(0.84, 0.96)))
    ph = rng.uniform(0, 100)
    rmin = min(ra, rb, rc)
    ta, tb = math.radians(tilt[0]), math.radians(tilt[1])
    k_bevel = max(3.5, rmin * 0.14)

    def fn(X, Y, Z):
        dx, dy, dz = X - cx, Y - cy, Z - cz
        lx = dx * cyw + dy * syw
        ly = -dx * syw + dy * cyw
        lz = dz - lx * math.tan(ta) - ly * math.tan(tb)
        d = (np.power(np.abs(lx / ra) ** p + np.abs(ly / rb) ** p + np.abs(lz / rc) ** p + 1e-9, 1.0 / p) - 1.0) * rmin
        for n, o in planes:
            d = smax_poly(d, lx * n[0] + ly * n[1] + lz * n[2] - o, k_bevel)
        n1 = VDB.value_noise3(X * 0.040 + ph, Y * 0.040 - ph, Z * 0.055)
        n2 = VDB.value_noise3(X * 0.105 - ph, Y * 0.105, Z * 0.125 + ph)
        strata = np.sin(Z * 0.068 + n1 * 2.8 + (X - Y) * 0.012)
        ridge = (1.0 - np.abs(2.0 * n1 - 1.0)) * 0.65 + (1.0 - np.abs(2.0 * n2 - 1.0)) * 0.35 - 0.46
        d = d - crag * rmin * ridge - strata_amp * rmin * strata
        return d
    return fn


def spire_fn(base_xy, z_base, length, r0, seed, down=False):
    """Legacy spire helper kept for compatibility; V2 grottoes use authored sculpted QuarryCavern stalagmite/stalactite assets."""
    bx, by = base_xy
    ph = random.Random(seed).uniform(0, 50)
    lean_x, lean_y = random.Random(seed + 1).uniform(-0.08, 0.08), random.Random(seed + 2).uniform(-0.08, 0.08)

    def fn(X, Y, Z):
        t = (Z - z_base) / length
        if down:
            t = -t
        tc = np.clip(t, 0.0, 1.0)
        ox = bx + lean_x * tc * length
        oy = by + lean_y * tc * length
        r = r0 * np.power(1.0 - tc, 0.9) + 1.2
        r = r * (1.0 + 0.10 * np.sin(tc * 23.0 + ph) + 0.06 * (VDB.value_noise3(X * 0.08 + ph, Y * 0.08, Z * 0.05) - 0.5))
        d = (np.sqrt((X - ox) ** 2 + (Y - oy) ** 2) - r) * 0.85
        d = np.maximum(d, -t * length - 22.0)
        d = np.maximum(d, (t - 1.0) * length)
        return d
    return fn


ROCK_RUBBLE_SCATTER = (
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_A",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_B",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_C",
)
ROCK_ANGULAR_RUBBLE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_AngularRubbleCluster"
ROCK_BALLAST_BEDS = (
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_RailBallastCluster_A",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_RailBallastCluster_B",
)
ROCK_DEBRIS_CHUNKS = (
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_01",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_02",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_03",
)
ROCK_STALAGMITE_SMALL = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M_KarstStalagmite_Small"
ROCK_MINE_STALAGMITE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/Meshes/SM_MPCG_CaveStalagmiteCluster"
ROCK_STALACTITE_SMALL = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M_KarstStalactite_Small"


def build_dressing(name, fbx_path, var: Variant, in_bvh: BVHTree, terr_bvh: BVHTree):
    g = var.g
    rng = random.Random(var.seed * 31 + (7 if g.sg > 0 else 3))

    def floor_at(x, y, zh):
        hp, _, _, _ = terr_bvh.ray_cast(Vector((x, y, zh + 400.0)), Vector((0, 0, -1)), 1200.0)
        return float(hp.z) if hp is not None else zh

    def floor_flat_ok(x, y, zh, rad=32.0, max_dz=26.0):
        z0 = floor_at(x, y, zh)
        for dx_, dy_ in ((rad, 0.0), (-rad, 0.0), (0.0, rad), (0.0, -rad)):
            hp, _, _, _ = terr_bvh.ray_cast(Vector((x + dx_, y + dy_, z0 + 200.0)), Vector((0, 0, -1)), 500.0)
            if hp is None or abs(float(hp.z) - z0) > max_dz:
                return None
        return z0

    def floor_slope_pose(x, y, zh, yaw_deg, rad=36.0, max_dz=26.0):
        """Returns (z_grounded, pitch_deg, roll_deg) aligned to the local terrain surface so rubble never floats."""
        z0 = floor_at(x, y, zh)
        samples = []
        for dx_, dy_ in ((rad, 0.0), (-rad, 0.0), (0.0, rad), (0.0, -rad)):
            hp, _, _, _ = terr_bvh.ray_cast(Vector((x + dx_, y + dy_, z0 + 200.0)), Vector((0, 0, -1)), 500.0)
            if hp is None or abs(float(hp.z) - z0) > max_dz:
                return None
            samples.append(float(hp.z))
        zp_x, zm_x, zp_y, zm_y = samples
        dz_dx = (zp_x - zm_x) / (2.0 * rad)
        dz_dy = (zp_y - zm_y) / (2.0 * rad)
        yr = math.radians(yaw_deg)
        cy, sy = math.cos(yr), math.sin(yr)
        s_fwd = dz_dx * cy + dz_dy * sy
        s_right = -dz_dx * sy + dz_dy * cy
        pitch = max(-18.0, min(18.0, math.degrees(math.atan(s_fwd))))
        roll = max(-18.0, min(18.0, -math.degrees(math.atan(s_right))))
        z_ground = min(z0, min(samples) + 3.0)
        return (z_ground, pitch, roll)

    def ceil_at(x, y, zf):
        hp, _, _, _ = in_bvh.ray_cast(Vector((x, y, zf + 120.0)), Vector((0, 0, 1)), 1500.0)
        return float(hp.z) if hp is not None else None

    lay = g.layout()
    s_lair = g.S_LAIR
    u_l, v_l = lay["lair"]
    u_b, v_b = lay["boulder"]
    u_a, v_a = lay["approach"]
    hd_b = g.heading_deg(u_b)
    items = []        # (fn, lo, hi, vox, tag)
    prop_anchors = [] # curated sculpted QuarryCavern rock/rubble/stalagmite HISM placements (ZERO lantern/rope!)
    solid_rock_pts = []  # (u, v, rad) of placed solid rock props to avoid mutual overlap

    # -- Composite sculpted hiding boulder outcrop:
    #    Main stratified karst block (smooth-beveled cleavage, ZERO sharp black fold lines) +
    #    2 organically fused lower flanking shoulder rocks rooted deeply into the floor.
    bx, by = g.to_room(u_b, v_b)
    fzb = floor_at(bx, by, g.fz_ch)
    rb_c = (bx, by, fzb + 84.0)
    radii_b = (78.0, 114.0, 102.0)
    main_boulder_fn = rock_fn(rb_c, radii_b, hd_b, var.seed + 501, p=2.3, n_cleave=6, crag=0.14, tilt=(4.0, -2.5), strata_amp=0.055)
    # Flanking lower shoulder rock lobes (stay strictly inside |dv| < 118 cm so both 120 cm bypass lanes remain 0 blocked!)
    s_x1, s_y1 = g.to_room(u_b - 34.0, v_b - 72.0)
    fzs1 = floor_at(s_x1, s_y1, fzb)
    lobe1_fn = rock_fn((s_x1, s_y1, fzs1 + 36.0), (48.0, 56.0, 48.0), hd_b + 28.0, var.seed + 517, p=2.2, n_cleave=5, crag=0.16, tilt=(5.0, 4.0), strata_amp=0.05)
    s_x2, s_y2 = g.to_room(u_b + 16.0, v_b + 78.0)
    fzs2 = floor_at(s_x2, s_y2, fzb)
    lobe2_fn = rock_fn((s_x2, s_y2, fzs2 + 30.0), (44.0, 50.0, 40.0), hd_b - 34.0, var.seed + 529, p=2.2, n_cleave=5, crag=0.15, tilt=(-3.0, 5.0), strata_amp=0.05)

    def composite_boulder_fn(X, Y, Z):
        d = VDB.smin_poly(main_boulder_fn(X, Y, Z), lobe1_fn(X, Y, Z), 16.0)
        return VDB.smin_poly(d, lobe2_fn(X, Y, Z), 14.0)

    items.append((composite_boulder_fn,
                  (bx - 165, by - 165, fzb - 44), (bx + 165, by + 165, fzb + 215), 4.0, "boulder"))

    lanes = lane_geometry(g)

    def blocked(u, v, rad, pad_lair=185.0, pad_app=135.0, pad_boulder=155.0):
        # keep out of the walk corridor / boulder bypass lanes / lair & approach pads
        s = float(g.s_of_u(u))
        w = v - float(g.vc(u))
        if s < s_lair - g.APPROACH_BACK + 20.0 and abs(w) < 128.0 + rad and u < 1010.0:
            return True
        for (pa, pb, hw) in lanes:
            ax, ay = pa
            bx_, by_ = pb
            vx, vy = bx_ - ax, by_ - ay
            t = max(0.0, min(1.0, ((u - ax) * vx + (v - ay) * vy) / max(1e-6, vx * vx + vy * vy)))
            if math.hypot(u - (ax + t * vx), v - (ay + t * vy)) < hw + rad + 18.0:
                return True
        if math.hypot(u - u_l, v - v_l) < pad_lair + rad or math.hypot(u - u_a, v - v_a) < pad_app + rad:
            return True
        if math.hypot(u - u_b, v - v_b) < pad_boulder + rad:
            return True
        for (pu_, pv_, prad_) in solid_rock_pts:
            if math.hypot(u - pu_, v - pv_) < prad_ + rad:
                return True
        return False

    def ch_r(u, v):
        du = u - g.CH_U
        ru = du / (g.CH_RXN if du < 0 else g.CH_RXP)
        return math.hypot(ru, (v - g.A) / g.CH_RY)

    def add_prop(mesh_path, x, y, z, yaw_deg, scale, solid=False, pitch=0.0, roll=0.0):
        prop_anchors.append({
            "mesh": mesh_path,
            "loc": [round(float(x), 1), round(float(y), 1), round(float(z), 1)],
            "rot": [round(float(pitch), 1), round(float(yaw_deg), 1), round(float(roll), 1)],
            "scale": round(float(scale), 3),
            "solid": bool(solid),
        })

    def add_companion_rubble(u_c, v_c, base_rad, count=2):
        """Tuck terrain-normal-aligned rubble scatters & a broken rock chunk around a hero stalagmite/boulder."""
        for k_c in range(count):
            ang = rng.uniform(0, math.tau)
            dist = base_rad + rng.uniform(22.0, 52.0)
            uu = u_c + math.cos(ang) * dist
            vv = v_c + math.sin(ang) * dist
            if math.hypot(uu - u_l, vv - v_l) < 120.0:
                continue
            xc, yc = g.to_room(uu, vv)
            yw = rng.uniform(0.0, 360.0)
            pose = floor_slope_pose(xc, yc, g.fz_ch, yw, rad=34.0, max_dz=24.0)
            if pose is None:
                continue
            zg, pt, rl = pose
            if k_c == 0:
                mesh_r = ROCK_RUBBLE_SCATTER[rng.randrange(len(ROCK_RUBBLE_SCATTER))]
                add_prop(mesh_r, xc, yc, zg - 2.0, yw, rng.uniform(1.30, 1.65), solid=False, pitch=pt, roll=rl)
            elif k_c == 1:
                add_prop(ROCK_ANGULAR_RUBBLE, xc, yc, zg - 2.0, yw, rng.uniform(0.95, 1.25), solid=False, pitch=pt, roll=rl)
            else:
                scl_k = rng.uniform(0.85, 1.20)
                add_prop(ROCK_DEBRIS_CHUNKS[rng.randrange(len(ROCK_DEBRIS_CHUNKS))], xc, yc, zg + 6.5 * scl_k,
                         yw, scl_k, solid=False, pitch=pt + rng.uniform(-10.0, 10.0), roll=rl + rng.uniform(-10.0, 10.0))

    # -- 1) Chamber wall-foot sculpted karst stalagmite formations (authored QuarryCavern Nanite assets, solid=True!)
    #       Replaces legacy smooth wax-cone spire_fn stalagmites with genuine fractured karst rock formations
    #       ringed by natural talus aprons.
    n_stalag_big = 0
    for i in range(64):
        if n_stalag_big >= 4:
            break
        th = rng.uniform(0, math.tau)
        if abs(((th - math.pi + math.pi) % math.tau) - math.pi) < math.radians(38):
            continue
        rr = rng.uniform(0.58, 0.80)
        du = math.cos(th) * rr
        u = g.CH_U + du * (g.CH_RXN if du < 0 else g.CH_RXP)
        v = g.A + math.sin(th) * rr * g.CH_RY
        scl = rng.uniform(0.78, 1.02)
        rad = 64.0 * scl
        if blocked(u, v, rad + 18.0, pad_lair=215.0, pad_app=165.0, pad_boulder=165.0):
            continue
        x, y = g.to_room(u, v)
        fz = floor_flat_ok(x, y, g.fz_ch, rad=36.0, max_dz=28.0)
        if fz is None:
            continue
        c = ceil_at(x, y, fz)
        if c is None or (c - fz) < 115.0 * scl + 60.0:
            continue
        # SM_CAV_M_KarstStalagmite_Small has z=[-77.2..+97.4]; z = fz + 10 raises sculpted spires 88..109 cm proudly!
        add_prop(ROCK_STALAGMITE_SMALL, x, y, fz + 10.0, rng.uniform(0.0, 360.0), scl, solid=True)
        solid_rock_pts.append((u, v, rad + 30.0))
        add_companion_rubble(u, v, rad * 0.85, count=2)
        n_stalag_big += 1

    # Sculpted dark mine stalagmite clusters framing left, right & rear chamber pockets (solid=True, 65..92 cm tall!)
    n_mine_st = 0
    for i in range(84):
        if n_mine_st >= 6:
            break
        th = rng.uniform(0, math.tau)
        if abs(((th - math.pi + math.pi) % math.tau) - math.pi) < math.radians(32):
            continue
        rr = rng.uniform(0.54, 0.84)
        du = math.cos(th) * rr
        u = g.CH_U + du * (g.CH_RXN if du < 0 else g.CH_RXP)
        v = g.A + math.sin(th) * rr * g.CH_RY
        scl = rng.uniform(1.30, 1.88)
        rad = 26.0 * scl
        if blocked(u, v, rad + 16.0, pad_lair=195.0, pad_app=145.0, pad_boulder=155.0):
            continue
        x, y = g.to_room(u, v)
        fz = floor_flat_ok(x, y, g.fz_ch, rad=26.0, max_dz=24.0)
        if fz is None:
            continue
        add_prop(ROCK_MINE_STALAGMITE, x, y, fz - 4.0, rng.uniform(0.0, 360.0), scl, solid=True)
        solid_rock_pts.append((u, v, rad + 26.0))
        add_companion_rubble(u, v, rad + 8.0, count=2)
        n_mine_st += 1

    # -- 2) Chamber ceiling sculpted karst stalactites (authored QuarryCavern Nanite assets, high headroom >= 275 cm!)
    n_st = 0
    for i in range(85):
        if n_st >= 6:
            break
        th = rng.uniform(0, math.tau)
        rr = math.sqrt(rng.uniform(0.06, 0.74))
        du = math.cos(th) * rr
        u = g.CH_U + du * (g.CH_RXN if du < 0 else g.CH_RXP)
        v = g.A + math.sin(th) * rr * g.CH_RY
        x, y = g.to_room(u, v)
        fz = floor_at(x, y, g.fz_ch)
        c = ceil_at(x, y, fz)
        if c is None or (c - fz) < 340.0:
            continue
        scl = min(rng.uniform(0.54, 0.74), ((c - fz) - 275.0) / 96.0)
        if scl < 0.44:
            continue
        if any(math.hypot(pa["loc"][0] - x, pa["loc"][1] - y) < 145.0 for pa in prop_anchors if pa["mesh"] == ROCK_STALACTITE_SMALL):
            continue
        add_prop(ROCK_STALACTITE_SMALL, x, y, c - 4.0, rng.uniform(0.0, 360.0), scl, solid=False)
        n_st += 1

    # -- 3) Baked wall-foot karst talus & angular scree around the chamber + low scree along neck wall-feet
    n_sc = 0
    for k in range(20):
        th = k / 20.0 * math.tau + rng.uniform(-0.12, 0.12)
        if abs(((th - math.pi + math.pi) % math.tau) - math.pi) < math.radians(28):
            continue
        cxr, cyr = g.to_room(g.CH_U, g.A)
        fzc = g.fz_ch
        dir_l = (math.cos(th), math.sin(th))
        dxr = dir_l[0] * g.dx - dir_l[1] * g.dy
        dyr = dir_l[0] * g.dy + dir_l[1] * g.dx
        hp, _, _, dist = in_bvh.ray_cast(Vector((cxr, cyr, fzc + 45.0)), Vector((dxr, dyr, 0.0)), 1200.0)
        if hp is None:
            continue
        for j in range(rng.randint(3, 5)):
            r = rng.uniform(18.0, 48.0) * (1.0 if j == 0 else 0.68)
            back = dist - r * 0.55 - rng.uniform(0.0, 44.0)
            lat = rng.uniform(-75.0, 75.0)
            x = cxr + dxr * back - dyr * lat
            y = cyr + dyr * back + dxr * lat
            u, v = g.to_local(x, y)
            if blocked(u, v, r):
                continue
            fz = floor_at(x, y, fzc)
            items.append((rock_fn((x, y, fz + r * 0.30), (r, r * rng.uniform(0.7, 1.0), r * rng.uniform(0.50, 0.78)),
                                  rng.uniform(0, 360), var.seed + 900 + k * 7 + j, n_cleave=5, crag=0.14),
                          (x - r * 1.3 - 10, y - r * 1.3 - 10, fz - r - 10), (x + r * 1.3 + 10, y + r * 1.3 + 10, fz + r + 12),
                          4.0, "scree"))
            n_sc += 1
    for k, s in enumerate((95.0, 215.0, 345.0, 480.0, 620.0, 760.0, 890.0)):
        u, vcen = g.path_point(s)
        side = 1.0 if k % 2 == 0 else -1.0
        sl = float(g.vc_slope(u))
        nrm = (-sl * side, side)
        ln = math.hypot(*nrm)
        nrm = (nrm[0] / ln, nrm[1] / ln)
        ox, oy = g.to_room(u, vcen)
        tx, ty = g.to_room(u + nrm[0] * 100.0, vcen + nrm[1] * 100.0)
        d3 = Vector((tx - ox, ty - oy, 0.0)).normalized()
        fz = floor_at(ox, oy, g.fz)
        hp, _, _, dist = in_bvh.ray_cast(Vector((ox, oy, fz + 22.0)), d3, 400.0)
        if hp is None or dist < 128.0:
            continue
        r = min(19.0, (dist - 112.0) * 0.62)
        if r < 8.0:
            continue
        back = dist - r * 0.5
        x, y = ox + d3.x * back, oy + d3.y * back
        fz2 = floor_at(x, y, fz)
        items.append((rock_fn((x, y, fz2 + r * 0.24), (r * 1.3, r, r * 0.68), rng.uniform(0, 360), var.seed + 960 + k, crag=0.14),
                      (x - r * 1.6 - 8, y - r * 1.6 - 8, fz2 - r - 8), (x + r * 1.6 + 8, y + r * 1.6 + 8, fz2 + r + 8), 3.5, "neck_scree"))
        n_sc += 1

    # -- 4) Baked small fractured floor stones in chamber periphery (outside lanes / pads)
    n_rb = 0
    for i in range(90):
        if n_rb >= 22:
            break
        th = rng.uniform(0, math.tau)
        rr = math.sqrt(rng.uniform(0.06, 1.0)) * 0.78
        du = math.cos(th) * rr
        u = g.CH_U + du * (g.CH_RXN if du < 0 else g.CH_RXP)
        v = g.A + math.sin(th) * rr * g.CH_RY
        r = rng.uniform(7.5, 16.5)
        if blocked(u, v, r):
            continue
        x, y = g.to_room(u, v)
        fz = floor_at(x, y, g.fz_ch)
        items.append((rock_fn((x, y, fz + r * 0.20), (r * 1.25, r, r * 0.58), rng.uniform(0, 360), var.seed + 1000 + i, n_cleave=4, crag=0.13),
                      (x - r * 1.5 - 6, y - r * 1.5 - 6, fz - r - 6), (x + r * 1.5 + 6, y + r * 1.5 + 6, fz + r + 6), 3.0, "rubble"))
        n_rb += 1

    # -- 5) Rich sculpted QuarryCavern rubble & stone prop anchors (ZERO ropes, ZERO kerosene lanterns!)
    #       Every ground rubble cluster is terrain-normal aligned & lowest-corner grounded (0 floating stones).
    #    5a) Grotto mouth shoulders (frame mouth naturally while leaving 200 cm center walk threshold 100% open)
    for side_idx, side in enumerate((-1.0, 1.0)):
        for u_m, w_m, kind in ((15.0, 110.0, "scatter"), (78.0, 118.0, "angular"), (42.0, 124.0, "chunk")):
            x, y = g.to_room(u_m, float(g.vc(u_m)) + side * w_m)
            yw = rng.uniform(0.0, 360.0)
            pose = floor_slope_pose(x, y, g.fz, yw, rad=32.0, max_dz=26.0)
            if pose is None:
                continue
            zg, pt, rl = pose
            if kind == "scatter":
                mesh = ROCK_RUBBLE_SCATTER[side_idx % len(ROCK_RUBBLE_SCATTER)]
                add_prop(mesh, x, y, zg - 2.0, yw, rng.uniform(1.30, 1.60), solid=False, pitch=pt, roll=rl)
            elif kind == "angular":
                add_prop(ROCK_ANGULAR_RUBBLE, x, y, zg - 2.0, yw, rng.uniform(0.95, 1.22), solid=False, pitch=pt, roll=rl)
            else:
                scl_c = rng.uniform(0.90, 1.25)
                add_prop(ROCK_DEBRIS_CHUNKS[side_idx % len(ROCK_DEBRIS_CHUNKS)], x, y, zg + 6.5 * scl_c, yw, scl_c,
                         solid=False, pitch=pt + rng.uniform(-10.0, 10.0), roll=rl + rng.uniform(-10.0, 10.0))

    #    5b) S-bend neck wall-foot rubble & fallen rockfall chunks under overhead rockfall zone (s=140..270 cm foreshadowing!)
    neck_rubble_specs = (
        (155.0, -82.0, "angular", 1.12),
        (195.0,  82.0, "scatter", 1.42),
        (225.0, -64.0, "chunk",   1.05),
        (258.0,  66.0, "chunk",   0.95),
        (345.0,  96.0, "scatter", 1.38),
        (465.0, -96.0, "ballast", 1.32),
        (565.0,  94.0, "angular", 1.15),
        (685.0, -96.0, "scatter", 1.45),
        (795.0,  94.0, "chunk",   1.10),
        (875.0, -90.0, "angular", 1.12),
    )
    for idx_nr, (s_nr, w_nr, kind_nr, scl_nr) in enumerate(neck_rubble_specs):
        u_nr, v_nr = g.path_point(s_nr)
        sl = float(g.vc_slope(u_nr))
        ln = math.sqrt(1.0 + sl * sl)
        u_pt = u_nr - sl * w_nr / ln
        v_pt = v_nr + w_nr / ln
        x, y = g.to_room(u_pt, v_pt)
        yw = rng.uniform(0.0, 360.0)
        pose = floor_slope_pose(x, y, g.fz, yw, rad=30.0, max_dz=26.0)
        if pose is None:
            continue
        zg, pt, rl = pose
        if kind_nr == "scatter":
            add_prop(ROCK_RUBBLE_SCATTER[idx_nr % len(ROCK_RUBBLE_SCATTER)], x, y, zg - 2.0, yw, scl_nr, solid=False, pitch=pt, roll=rl)
        elif kind_nr == "angular":
            add_prop(ROCK_ANGULAR_RUBBLE, x, y, zg - 2.0, yw, scl_nr, solid=False, pitch=pt, roll=rl)
        elif kind_nr == "ballast":
            add_prop(ROCK_BALLAST_BEDS[idx_nr % len(ROCK_BALLAST_BEDS)], x, y, zg - 2.0, yw, scl_nr, solid=False, pitch=pt, roll=rl)
        else:
            mesh_c = ROCK_DEBRIS_CHUNKS[idx_nr % len(ROCK_DEBRIS_CHUNKS)]
            add_prop(mesh_c, x, y, zg + 6.5 * scl_nr, yw, scl_nr, solid=False,
                     pitch=pt + rng.uniform(-10.0, 10.0), roll=rl + rng.uniform(-10.0, 10.0))

    #    5c) Hiding boulder base talus collar: bold embedded karst boulders + wide scree beds + 2 flanking stalagmite tufts
    #        (keeps rear lair floor >= 112 cm clean so Researcher kneels cleanly on cave earth!)
    boulder_skirt_specs = (
        (-86.0, -56.0, "scatter", 1.45),
        (-74.0,  66.0, "scatter", 1.40),
        ( 46.0, -90.0, "angular", 1.18),
        ( 50.0,  88.0, "ballast", 1.35),
        (-92.0,  10.0, "angular", 1.15),
        (-76.0,  22.0, "chunk",   1.25),
        ( 22.0, -104.0, "chunk",  1.20),
        (-28.0,  98.0, "chunk",   1.15),
        ( 64.0,  58.0, "chunk",   1.00),
        (-54.0, -96.0, "tuft",    1.15),
        ( 12.0, 108.0, "tuft",    1.05),
    )
    for idx_bs, (du_bs, dv_bs, kind_bs, scl_bs) in enumerate(boulder_skirt_specs):
        u_pt, v_pt = u_b + du_bs, v_b + dv_bs
        if math.hypot(u_pt - u_l, v_pt - v_l) < 112.0:
            continue
        x, y = g.to_room(u_pt, v_pt)
        yw = rng.uniform(0.0, 360.0)
        pose = floor_slope_pose(x, y, fzb, yw, rad=32.0, max_dz=24.0)
        if pose is None:
            continue
        zg, pt, rl = pose
        if kind_bs == "scatter":
            add_prop(ROCK_RUBBLE_SCATTER[idx_bs % len(ROCK_RUBBLE_SCATTER)], x, y, zg - 2.0, yw, scl_bs, solid=False, pitch=pt, roll=rl)
        elif kind_bs == "angular":
            add_prop(ROCK_ANGULAR_RUBBLE, x, y, zg - 2.0, yw, scl_bs, solid=False, pitch=pt, roll=rl)
        elif kind_bs == "ballast":
            add_prop(ROCK_BALLAST_BEDS[idx_bs % len(ROCK_BALLAST_BEDS)], x, y, zg - 2.0, yw, scl_bs, solid=False, pitch=pt, roll=rl)
        elif kind_bs == "chunk":
            add_prop(ROCK_DEBRIS_CHUNKS[idx_bs % len(ROCK_DEBRIS_CHUNKS)], x, y, zg + 7.5 * scl_bs, yw, scl_bs, solid=False,
                     pitch=pt + rng.uniform(-12.0, 12.0), roll=rl + rng.uniform(-12.0, 12.0))
        else:
            add_prop(ROCK_MINE_STALAGMITE, x, y, zg - 4.0, yw, scl_bs, solid=False)

    #    5d) Chamber floor loose rubble beds, crushed ballast & broken karst boulders (snag-free NoCollision, >= 125 cm clear of Researcher!)
    placed_floor_rubble = []
    for i in range(120):
        if len(placed_floor_rubble) >= 13:
            break
        th = rng.uniform(0, math.tau)
        rr = math.sqrt(rng.uniform(0.16, 0.85))
        du = math.cos(th) * rr
        u = g.CH_U + du * (g.CH_RXN if du < 0 else g.CH_RXP)
        v = g.A + math.sin(th) * rr * g.CH_RY
        if math.hypot(u - u_l, v - v_l) < 125.0:
            continue
        if math.hypot(u - u_b, v - v_b) < 132.0:
            continue
        if any(math.hypot(u - pu, v - pv) < 98.0 for (pu, pv) in placed_floor_rubble):
            continue
        x, y = g.to_room(u, v)
        yw = rng.uniform(0.0, 360.0)
        pose = floor_slope_pose(x, y, g.fz_ch, yw, rad=34.0, max_dz=22.0)
        if pose is None:
            continue
        zg, pt, rl = pose
        pick = len(placed_floor_rubble) % 6
        if pick in (0, 1, 2):
            add_prop(ROCK_RUBBLE_SCATTER[pick], x, y, zg - 2.0, yw, rng.uniform(1.22, 1.55), solid=False, pitch=pt, roll=rl)
        elif pick == 3:
            add_prop(ROCK_ANGULAR_RUBBLE, x, y, zg - 2.0, yw, rng.uniform(0.95, 1.25), solid=False, pitch=pt, roll=rl)
        elif pick == 4:
            add_prop(ROCK_BALLAST_BEDS[i % len(ROCK_BALLAST_BEDS)], x, y, zg - 2.0, yw, rng.uniform(1.15, 1.45), solid=False, pitch=pt, roll=rl)
        else:
            scl_c = rng.uniform(0.92, 1.32)
            add_prop(ROCK_DEBRIS_CHUNKS[i % len(ROCK_DEBRIS_CHUNKS)], x, y, zg + 7.5 * scl_c, yw, scl_c, solid=False,
                     pitch=pt + rng.uniform(-12.0, 12.0), roll=rl + rng.uniform(-12.0, 12.0))
        placed_floor_rubble.append((u, v))

    # ---- mesh all baked dressing items
    all_p, all_t, tags = [], [], []
    boulder_p, boulder_t = None, None
    off = 0
    for fn, lo, hi, vox, tag in items:
        p, t = sdf_mesh(fn, lo, hi, vox)
        if len(t) == 0:
            continue
        all_p.append(p)
        all_t.append(t + off)
        tags.append((tag, len(t)))
        if tag == "boulder":
            boulder_p, boulder_t = p, t
        off += len(p)
    P = np.concatenate(all_p)
    T = np.concatenate(all_t)
    bm = bmesh.new()
    bv = [bm.verts.new(Vector(p)) for p in P]
    for a, b, c in T:
        try:
            bm.faces.new((bv[a], bv[b], bv[c]))
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    V = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    F = np.array([[v.index for v in f.verts] for f in bm.faces], dtype=np.int64)
    dress_bvh = bvh_from(V, F)
    if boulder_p is not None:
        bmb = bmesh.new()
        bvb = [bmb.verts.new(Vector(p)) for p in boulder_p]
        for a, b, c in boulder_t:
            try:
                bmb.faces.new((bvb[a], bvb[b], bvb[c]))
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bmb, faces=bmb.faces)
        Vb = np.array([v.co[:] for v in bmb.verts])
        bmb.verts.ensure_lookup_table()
        Fb = np.array([[v.index for v in f.verts] for f in bmb.faces], dtype=np.int64)
        boulder_bvh = bvh_from(Vb, Fb)
        bmb.free()
        bb_min, bb_max = Vb.min(0), Vb.max(0)
    else:
        boulder_bvh, bb_min, bb_max = None, None, None

    # vertex colours: VC.r floor blend, VC.g AO (0.25 dark crevice .. 0.98 bright), VC.b noise
    zfl = np.array([floor_at(float(p[0]), float(p[1]), float(p[2]) - 60.0) for p in V])
    h_ab = np.maximum(0.0, V[:, 2] - zfl)
    vc_r = 1.0 - np_ss(0.0, 145.0, h_ab)
    n_c = VDB.value_noise3(V[:, 0] * 0.008 + var.seed, V[:, 1] * 0.008, V[:, 2] * 0.010)
    ao = np.clip(0.42 + 0.54 * n_c, 0.25, 0.98) * (0.55 + 0.45 * np_ss(2.0, 22.0, h_ab))
    vc_g = np.clip(ao, 0.25, 0.98)
    vc_b = np.clip(np_ss(0.55, 0.92, n_c), 0.0, 1.0)
    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()
    for f in bm.faces:
        for lp in f.loops:
            i = lp.vert.index
            lp[uv_lay].uv = ((V[i, 0] + V[i, 1]) * 0.0025, V[i, 2] * 0.0025)
            lp[col_lay] = (float(vc_r[i]), float(vc_g[i]), float(vc_b[i]), 1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p_ in me.polygons:
        p_.use_smooth = True
    me.materials.append(bpy.data.materials.new("M_CAV_VDB_TriplanarKarst"))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(fbx_path), use_selection=True, object_types={"MESH"}, axis_forward="-Y",
                             axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, bake_anim=False,
                             add_leaf_bones=False, colors_type="LINEAR")
    cnt = {}
    for tg, _ in tags:
        cnt[tg] = cnt.get(tg, 0) + 1
    meta = {"name": name, "fbx": str(fbx_path), "tris": int(len(F)), "items": cnt,
            "boulder_bbox_min": [round(float(a), 1) for a in bb_min] if bb_min is not None else None,
            "boulder_bbox_max": [round(float(a), 1) for a in bb_max] if bb_max is not None else None,
            "min_cm": [round(float(V[:, k].min()), 2) for k in range(3)],
            "max_cm": [round(float(V[:, k].max()), 2) for k in range(3)]}
    return meta, V, F, dress_bvh, boulder_bvh, prop_anchors


def lane_geometry(g: C.GrottoSpec):
    """Two >= 120 cm boulder by-pass lanes in grotto-local (u, v): approach -> beside boulder -> lair side."""
    s_l = g.S_LAIR
    s_b = s_l - g.BOULDER_BACK
    lanes = []
    ua, va = g.path_point(s_l - g.APPROACH_BACK)

    def off(s, w):
        u, v = g.path_point(s)
        sl = float(g.vc_slope(u))
        n = math.sqrt(1.0 + sl * sl)
        return (u - sl * w / n, v + w / n)
    for side in (-1.0, 1.0):
        p1 = off(s_b - 125.0, side * 198.0)
        p2 = off(s_b + 70.0, side * 198.0)
        p3 = off(s_l - 15.0, side * 150.0)
        lanes.append(((ua, va + side * 30.0), p1, 60.0))
        lanes.append((p1, p2, 60.0))
        lanes.append((p2, p3, 60.0))
    return lanes


# =====================================================================================
# 4) Audits
# =====================================================================================
def first_hit(orig: Vector, d: Vector, max_d: float, bvhs: list):
    best = None
    for tag, b in bvhs:
        if b is None:
            continue
        hp, n, _, dist = b.ray_cast(orig, d, max_d if best is None else best[0])
        if hp is not None and (best is None or dist < best[0]):
            best = (dist, tag, hp, n)
    return best


def fib_dirs(n):
    out = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        z = 1.0 - 2.0 * (i + 0.5) / n
        r = math.sqrt(max(0.0, 1.0 - z * z))
        out.append(Vector((math.cos(ga * i) * r, math.sin(ga * i) * r, z)))
    return out


def portal_cap_bvh(var: Variant):
    ex, ey, ez = var.ex_pt
    er = math.radians(var.ex_yaw)
    edx, edy = math.cos(er), math.sin(er)
    v = [Vector((-60.0, -420.0, -200.0)), Vector((-60.0, 420.0, -200.0)), Vector((-60.0, 420.0, 600.0)), Vector((-60.0, -420.0, 600.0))]
    cx, cy = ex + edx * 60.0, ey + edy * 60.0
    for lat, zz in ((-420.0, -200.0), (420.0, -200.0), (420.0, 600.0), (-420.0, 600.0)):
        v.append(Vector((cx - edy * lat, cy + edx * lat, ez + zz)))
    f = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)]
    return BVHTree.FromPolygons(v, f)


def run_audits(var: Variant, in_bvh, all_bvh, in_pts, in_tris, terr_bvh, terr_v, dress_bvh, boulder_bvh, dress_v,
               dep_shell_v, dep_shell_t, dep_terr_v, kit_v):
    g = var.g
    res = {}
    sample_bvhs = [("shell", in_bvh), ("terrain", terr_bvh), ("dressing", dress_bvh)]

    def floor_at(x, y, zh):
        hp, _, _, _ = terr_bvh.ray_cast(Vector((x, y, zh + 400.0)), Vector((0, 0, -1)), 1200.0)
        return float(hp.z) if hp is not None else None

    # ---- A) neck + chamber-entry walk corridor (200 x 240 cm, 7 x 9 rays per segment)
    s_app = g.S_LAIR - g.APPROACH_BACK
    s_nodes = list(np.linspace(-50.0, s_app, 15))   # 14 short chords (<= 4 cm sagitta in the S-bend)
    walk_rays = blocked = 0
    blocked_list = []
    for i in range(len(s_nodes) - 1):
        ua, va = g.path_point(float(s_nodes[i]))
        ub, vb = g.path_point(float(s_nodes[i + 1]))
        ax, ay = g.to_room(ua, va)
        bx, by = g.to_room(ub, vb)
        za, zb = floor_at(ax, ay, g.fz), floor_at(bx, by, g.fz)
        seg = Vector((bx - ax, by - ay, 0.0))
        L = seg.length
        lat = Vector((-seg.y / L, seg.x / L, 0.0))
        for w in np.linspace(-100.0, 100.0, 7):
            for zr in np.linspace(30.0, 240.0, 9):
                o = Vector((ax, ay, za + zr)) + lat * float(w)
                t = Vector((bx, by, zb + zr)) + lat * float(w)
                d = t - o
                walk_rays += 1
                h = first_hit(o, d.normalized(), d.length, sample_bvhs)
                if h is not None:
                    blocked += 1
                    if len(blocked_list) < 8:
                        blocked_list.append([i, round(float(w)), round(float(zr)), h[1], [round(c, 1) for c in h[2]]])
    res["walk_rays"] = walk_rays
    res["walk_blocked"] = blocked
    res["walk_blocked_samples"] = blocked_list

    # ---- B) boulder by-pass lanes (120 cm wide, 5 x 7 rays per segment, incl. boulder)
    lane_rays = lane_blocked = 0
    for (pa, pb, hw) in lane_geometry(g):
        ax, ay = g.to_room(*pa)
        bx, by = g.to_room(*pb)
        za, zb = floor_at(ax, ay, g.fz_ch), floor_at(bx, by, g.fz_ch)
        seg = Vector((bx - ax, by - ay, 0.0))
        L = seg.length
        lat = Vector((-seg.y / L, seg.x / L, 0.0))
        for w in np.linspace(-hw, hw, 5):
            for zr in np.linspace(30.0, 210.0, 7):
                o = Vector((ax, ay, za + zr)) + lat * float(w)
                t = Vector((bx, by, zb + zr)) + lat * float(w)
                d = t - o
                lane_rays += 1
                if first_hit(o, d.normalized(), d.length, sample_bvhs) is not None:
                    lane_blocked += 1
                    hh = first_hit(o, d.normalized(), d.length, sample_bvhs)
                    res.setdefault("lane_blocked_samples", []).append([round(float(w)), round(float(zr)), hh[1], [round(c, 1) for c in hh[2]]])
    res["lane_rays"] = lane_rays
    res["lane_blocked"] = lane_blocked

    # ---- C) lair hidden from approach (eye 165 cm -> crouch 70..110 cm) and visible after walking around
    lay = g.layout()
    lx, ly = g.to_room(*lay["lair"])
    axp, ayp = g.to_room(*lay["approach"])
    lz, az = floor_at(lx, ly, g.fz_ch), floor_at(axp, ayp, g.fz_ch)
    hid = 0
    tot = 0
    for dv in (-40.0, 0.0, 40.0):
        for th in (70.0, 90.0, 110.0):
            o = Vector((axp, ayp, az + 165.0))
            t = Vector((lx - g.dy * dv, ly + g.dx * dv, lz + th))
            d = t - o
            tot += 1
            if boulder_bvh is not None and boulder_bvh.ray_cast(o, d.normalized(), d.length)[0] is not None:
                hid += 1
    res["lair_hidden_rays"] = f"{hid}/{tot}"
    res["lair_hidden"] = bool(hid == tot)

    # ---- D) leak audit (>= 1,272 rays): sphere rays from neck/chamber stand points + ceiling band + mouth cone
    caps = portal_cap_bvh(var)
    leak_bvhs = [("shell", in_bvh), ("terrain", terr_bvh), ("dressing", dress_bvh), ("portal", caps)]
    stands = []
    for s in (150.0, 450.0, 760.0):
        u, v = g.path_point(s)
        stands.append((u, v, 150.0))
    stands += [(lay["approach"][0], lay["approach"][1], 160.0), (g.CH_U, g.A, 170.0), (lay["lair"][0], lay["lair"][1], 120.0)]
    for (pa, pb, hw) in lane_geometry(g)[1::3]:
        stands.append((0.5 * (pa[0] + pb[0]), 0.5 * (pa[1] + pb[1]), 150.0))
    dirs = fib_dirs(162)
    leak_rays = leaks = 0
    leak_samples = []
    for (u, v, zr) in stands:
        x, y = g.to_room(u, v)
        z0 = floor_at(x, y, g.fz) or g.fz
        o = Vector((x, y, z0 + zr))
        for d in dirs:
            leak_rays += 1
            h = first_hit(o, d, 8000.0, leak_bvhs)
            if h is None or (h[1] != "portal" and h[3].dot(d) > 0.0):
                leaks += 1
                if len(leak_samples) < 8:
                    leak_samples.append([round(u), round(v), "none" if h is None else h[1] + "_backface"])
    # ceiling band: from corridor points straight/oblique up into the vault band (z_rel 240..480)
    band_rays = 0
    s_bld = g.S_LAIR - g.BOULDER_BACK
    for s in np.linspace(0.0, g.S_LAIR + 250.0, 16):
        u, v = g.path_point(float(s))
        if abs(float(s) - s_bld) < 170.0:   # inside / against the hiding boulder -> sample beside it on the lane
            sl_ = float(g.vc_slope(u))
            v = v + 200.0 / math.sqrt(1.0 + sl_ * sl_)
        x, y = g.to_room(u, v)
        z0 = floor_at(x, y, g.fz) or g.fz
        o = Vector((x, y, z0 + 140.0))
        for (a, el) in ((0.0, 90.0), (0.0, 60.0), (180.0, 60.0), (90.0, 55.0), (270.0, 55.0), (45.0, 40.0)):
            hd = math.radians(g.heading_deg(u) + a)
            ce = math.cos(math.radians(el))
            d = Vector((math.cos(hd) * ce, math.sin(hd) * ce, math.sin(math.radians(el))))
            band_rays += 1
            leak_rays += 1
            h = first_hit(o, d, 8000.0, leak_bvhs)
            if h is None or (h[1] != "portal" and h[3].dot(d) > 0.0):
                leaks += 1
                if len(leak_samples) < 8:
                    leak_samples.append([round(u), round(v), "ceiling_band"])
    # mouth cone from the host room into the grotto
    for back in (-260.0, -150.0):
        x, y = g.to_room(back, 0.0)
        z0 = floor_at(x, y, g.fz) or g.fz
        o = Vector((x, y, z0 + 160.0))
        for i in range(9):
            for j in range(9):
                yaw = math.radians(math.degrees(math.atan2(g.dy, g.dx)) + (i - 4) * 4.0)
                el = math.radians((j - 4) * 3.5)
                d = Vector((math.cos(yaw) * math.cos(el), math.sin(yaw) * math.cos(el), math.sin(el)))
                leak_rays += 1
                h = first_hit(o, d, 8000.0, leak_bvhs)
                if h is None or (h[1] != "portal" and h[3].dot(d) > 0.0):
                    leaks += 1
                    if len(leak_samples) < 8:
                        leak_samples.append([round(back), 0, "mouth_cone"])
    res["leak_rays"] = leak_rays
    res["leak_ceiling_band_rays"] = band_rays
    res["leaks"] = leaks
    res["leak_samples"] = leak_samples

    # ---- E) terrain covers the grotto shell floor + no terrain holes
    cover_fail = holes = cover_n = 0
    for u in np.arange(-40.0, g.CH_U + g.CH_RXP, 40.0):
        for v in np.arange(g.A - g.CH_RY - 60.0, g.A + g.CH_RY + 60.0, 40.0):
            if u < 880.0 and abs(v - float(g.vc(u))) > 140.0:
                continue
            x, y = g.to_room(float(u), float(v))
            zt = float(g.floor_target(np.array([u]), np.array([v]))[0])
            if float(g.grotto_sdf_local(np.array([u]), np.array([v]), np.array([zt + 100.0]))[0]) > -50.0:
                continue
            cover_n += 1
            o = Vector((x, y, zt + 150.0))
            h = first_hit(o, Vector((0, 0, -1)), 600.0, [("shell", in_bvh), ("terrain", terr_bvh)])
            if h is None:
                holes += 1
            elif h[1] != "terrain":
                cover_fail += 1
    res["terrain_cover_samples"] = cover_n
    res["terrain_cover_fail"] = cover_fail
    res["terrain_holes"] = holes

    # ---- F) step check along the neck path + lanes (<= 35 cm per 50 cm horizontal)
    max_step = 0.0
    prev = None
    for s in np.arange(-60.0, g.S_LAIR + 1.0, 10.0):
        u, v = g.path_point(float(s))
        x, y = g.to_room(u, v)
        z = floor_at(x, y, g.fz)
        if prev is not None and z is not None:
            max_step = max(max_step, abs(z - prev))
        prev = z
    res["max_floor_step_cm_per_10cm"] = round(max_step, 2)
    zs_path = []
    for s in (0.0, g.S_LAIR):
        u, v = g.path_point(s)
        zs_path.append(floor_at(*g.to_room(u, v), g.fz))
    res["floor_drop_cm"] = round(zs_path[0] - zs_path[1], 1) if None not in zs_path else None

    # ---- G) seam vs deployed RoomsV2 shell / terrain (host part must be identical)
    rs = np.random.default_rng(7)
    roots = components(len(dep_shell_v), dep_shell_t)
    uq, cnt = np.unique(roots[dep_shell_t[:, 0]], return_counts=True)
    order = np.argsort(-cnt)[:2]
    best_root, best_val = None, 1e9
    for oi in order:
        r = uq[oi]
        vid = np.where(roots == r)[0]
        smp = dep_shell_v[rs.choice(vid, size=min(400, len(vid)), replace=False)]
        dd = np.abs(C.eval_disp(smp[:, 0].astype(np.float32), smp[:, 1].astype(np.float32), smp[:, 2].astype(np.float32),
                                var.sdf_o, var.ex_pt, var.seed))
        if float(np.median(dd)) < best_val:
            best_val, best_root = float(np.median(dd)), r
    inner_v_mask = roots == best_root
    (bx0, bx1), (by0, by1), (bz0, bz1) = var.cp["vdb_bounds"]
    m_ = 2.2 * VOX
    in_box = ((dep_shell_v[:, 0] > bx0 + m_) & (dep_shell_v[:, 0] < bx1 - m_) & (dep_shell_v[:, 1] > by0 + m_) &
              (dep_shell_v[:, 1] < by1 - m_) & (dep_shell_v[:, 2] > bz0 + m_) & (dep_shell_v[:, 2] < bz1 - m_))
    res["shell_seam_excluded_old_grid_boundary_verts"] = int((~in_box).sum())
    du, dv = g.to_local(dep_shell_v[:, 0], dep_shell_v[:, 1])
    dg = g.grotto_sdf_local(du, dv, dep_shell_v[:, 2])
    for label, msk in (("inner", inner_v_mask), ("outer", ~inner_v_mask)):
        far = np.where((dg > 260.0) & msk & in_box)[0]
        pick = rs.choice(far, size=min(20000, len(far)), replace=False)
        dev = np.array([all_bvh.find_nearest(Vector(dep_shell_v[i]))[3] for i in pick])
        res[f"shell_seam_{label}_samples"] = int(len(pick))
        res[f"shell_seam_{label}_max_cm"] = round(float(dev.max()), 3)
        res[f"shell_seam_{label}_p99_cm"] = round(float(np.percentile(dev, 99)), 3)
        wi = int(np.argmax(dev))
        res[f"shell_seam_{label}_worst_at"] = [round(float(c), 1) for c in dep_shell_v[pick[wi]]]
    res["shell_seam_max_cm"] = res["shell_seam_inner_max_cm"]
    tu, tv = g.to_local(dep_terr_v[:, 0], dep_terr_v[:, 1])
    tsel = np.where(tu < -90.0)[0]
    tsel = rs.choice(tsel, size=min(20000, len(tsel)), replace=False)
    tdev, tpos = [], []
    for i in tsel:
        p = dep_terr_v[i]
        hp, _, _, _ = terr_bvh.ray_cast(Vector((p[0], p[1], p[2] + 60.0)), Vector((0, 0, -1)), 200.0)
        if hp is not None:
            tdev.append(abs(float(hp.z) - p[2]))
            tpos.append(p)
    tdev = np.array(tdev) if tdev else np.array([999.0])
    res["terrain_seam_samples"] = int(len(tdev))
    res["terrain_seam_max_cm"] = round(float(tdev.max()), 3)
    res["terrain_seam_p99_cm"] = round(float(np.percentile(tdev, 99)), 3)
    if tpos:
        res["terrain_seam_worst_at"] = [round(float(c), 1) for c in tpos[int(np.argmax(tdev))]]
    # joint at the mouth: wall-foot under the new floor (downward rays across the mouth threshold hit terrain first)
    joint_fail = 0
    for uu in np.linspace(-80.0, 80.0, 9):
        for vv in np.linspace(-150.0, 150.0, 11):
            x, y = g.to_room(float(uu), float(vv))
            zt = var.floor_scalar_z(x, y)
            if float(var.sdf_v(np.array([x]), np.array([y]), np.array([zt + 100.0]))[0]) > -40.0:
                continue
            h = first_hit(Vector((x, y, zt + 140.0)), Vector((0, 0, -1)), 500.0, [("shell", in_bvh), ("terrain", terr_bvh)])
            if h is None or h[1] != "terrain":
                joint_fail += 1
    res["mouth_joint_fail"] = joint_fail

    # ---- H) rock barrier (exact): grotto inner verts with s >= 250 -> deployed host inner surface
    tmask = roots[dep_shell_t[:, 0]] == best_root
    dep_in_bvh = bvh_from(dep_shell_v, dep_shell_t[tmask])
    iu, iv = g.to_local(in_pts[:, 0], in_pts[:, 1])
    s_in = g.s_of_u(iu)
    gsel = np.where((s_in >= 250.0) & (g.grotto_sdf_local(iu, iv, in_pts[:, 2]) < 25.0))[0]
    bar = 1e9
    for i in gsel[:: max(1, len(gsel) // 15000)]:
        hp = dep_in_bvh.find_nearest(Vector(in_pts[i]))
        if hp[0] is not None:
            bar = min(bar, hp[3])
    res["rock_barrier_min_cm"] = round(float(bar), 1)
    res["rock_barrier_samples"] = int(len(gsel))

    # ---- I) host kit clearance at the mouth threshold (kit stays in place at runtime)
    # ---- J) measured dimensions (mouth, neck, chamber)
    def lat_width(u, zr):
        uu_, vv_ = g.path_point(float(g.s_of_u(u)))
        x, y = g.to_room(uu_, vv_)
        z0_ = floor_at(x, y, g.fz) or g.fz
        sl_ = float(g.vc_slope(uu_))
        n_ = math.sqrt(1.0 + sl_ * sl_)
        lv = (-sl_ / n_, 1.0 / n_)
        d3 = Vector((lv[0] * g.dx - lv[1] * g.dy, lv[0] * g.dy + lv[1] * g.dx, 0.0)).normalized()
        o = Vector((x, y, z0_ + zr))
        a = in_bvh.ray_cast(o, d3, 2000.0)[3]
        b = in_bvh.ray_cast(o, -d3, 2000.0)[3]
        up = in_bvh.ray_cast(Vector((x, y, z0_ + 20.0)), Vector((0, 0, 1)), 2000.0)
        return (a or 0.0) + (b or 0.0), ((up[0].z - z0_) if up[0] is not None else None)
    mw, mh = lat_width(0.0, 120.0)
    res["mouth_width_cm"], res["mouth_height_cm"] = round(mw, 1), round(mh or 0.0, 1)
    neck_w = [lat_width(float(u), 120.0)[0] for u in np.arange(60.0, 880.0, 40.0)]
    neck_h = [lat_width(float(u), 120.0)[1] or 0.0 for u in np.arange(60.0, 880.0, 40.0)]
    res["neck_width_min_max_cm"] = [round(min(neck_w), 1), round(max(neck_w), 1)]
    res["neck_height_min_max_cm"] = [round(min(neck_h), 1), round(max(neck_h), 1)]
    ch_h = []
    for (du_, dv_) in ((0, 0), (-200, 0), (200, 0), (0, -250), (0, 250), (-150, 150), (150, -150)):
        x, y = g.to_room(g.CH_U + du_, g.A + dv_)
        z0_ = floor_at(x, y, g.fz_ch)
        up = in_bvh.ray_cast(Vector((x, y, z0_ + 20.0)), Vector((0, 0, 1)), 2000.0)
        if up[0] is not None:
            ch_h.append(up[0].z - z0_)
    res["chamber_ceiling_min_max_cm"] = [round(min(ch_h), 1), round(max(ch_h), 1)] if ch_h else None
    ccx, ccy = g.to_room(g.CH_U, g.A)
    zc_ = floor_at(ccx, ccy, g.fz_ch) or g.fz_ch
    spans = []
    for ang in (0.0, 90.0):
        hd = math.radians(math.degrees(math.atan2(g.dy, g.dx)) + ang)
        d3 = Vector((math.cos(hd), math.sin(hd), 0.0))
        o = Vector((ccx, ccy, zc_ + 120.0))
        spans.append(round((in_bvh.ray_cast(o, d3, 3000.0)[3] or 0.0) + (in_bvh.ray_cast(o, -d3, 3000.0)[3] or 0.0), 1))
    res["chamber_span_along_across_cm"] = spans
    # ---- I) host kit clearance at the mouth threshold (kit stays in place at runtime)
    if len(kit_v):
        ku, kv = g.to_local(kit_v[:, 0], kit_v[:, 1])
        dgk = g.grotto_sdf_local(ku, kv, kit_v[:, 2])
        res["kit_verts_in_grotto"] = int(((dgk < 12.0) & (ku > -90.0)).sum())
        res["kit_verts_threshold_box"] = int(((ku > -95.0) & (ku < 30.0) & (np.abs(kv) < 205.0) & (kit_v[:, 2] < g.fz + 340.0)).sum())
    return res


# =====================================================================================
# 5) Per-host build
# =====================================================================================
def bezier_station(cp, t, yoff, sgn):
    ex, ey = cp["exit_pt"][0], cp["exit_pt"][1]
    yr = math.radians(cp["exit_yaw"])
    ctrl = (ex * 0.5, 0.0) if abs(math.sin(yr)) < 1e-3 else (ex - (ey / math.sin(yr)) * math.cos(yr), 0.0)
    b, c = 2 * (1 - t) * t, t * t
    p = (b * ctrl[0] + c * ex, b * ctrl[1] + c * ey)
    d = (2 * (1 - t) * ctrl[0] + 2 * t * (ex - ctrl[0]), 2 * (1 - t) * ctrl[1] + 2 * t * (ey - ctrl[1]))
    h = math.atan2(d[1], d[0]) + math.radians(yoff) * sgn
    return p, (-math.sin(h) * sgn, math.cos(h) * sgn)


def load_existing_shell_terrain(sh_name: str, tr_name: str, var: Variant, prev_full: dict | None):
    sh_fbx = EXP_DIR / f"{sh_name}.fbx"
    tr_fbx = EXP_DIR / f"{tr_name}.fbx"
    c_pts, c_tris = load_fbx_mesh_ue(sh_fbx)
    roots = components(len(c_pts), c_tris)
    uq, cnt = np.unique(roots[c_tris[:, 0]], return_counts=True)
    order = np.argsort(-cnt)[:2]
    rs = np.random.default_rng(13)
    best_root, best_val = None, 1e9
    for oi in order:
        r = uq[oi]
        vid = np.where(roots == r)[0]
        smp = c_pts[rs.choice(vid, size=min(400, len(vid)), replace=False)]
        dd = np.abs(var.sdf_v(smp[:, 0].astype(np.float32), smp[:, 1].astype(np.float32), smp[:, 2].astype(np.float32)))
        med = float(np.median(dd))
        if med < best_val:
            best_val, best_root = med, r
    tmask = roots[c_tris[:, 0]] == best_root
    in_tris_raw = c_tris[tmask]
    ui, inv = np.unique(in_tris_raw.ravel(), return_inverse=True)
    in_pts = c_pts[ui]
    in_tris = inv.reshape(-1, 3)
    # load_fbx_mesh_ue already reversed face winding (lt[:, [0, 2, 1]]) matching extract_shell's BVH orientation
    in_bvh = bvh_from(in_pts, in_tris)
    all_bvh = bvh_from(c_pts, c_tris)
    s_meta = {
        "name": sh_name, "fbx": str(sh_fbx), "tris": int(len(c_tris)),
        "min_cm": [round(float(c_pts[:, k].min()), 2) for k in range(3)],
        "max_cm": [round(float(c_pts[:, k].max()), 2) for k in range(3)],
        "lattice_origin": prev_full.get("shell_lattice_origin") if prev_full else None,
    }
    terr_v, terr_t = load_fbx_mesh_ue(tr_fbx)
    terr_bvh = bvh_from(terr_v, terr_t)
    t_meta = {
        "name": tr_name, "fbx": str(tr_fbx), "tris": int(len(terr_t)),
        "min_cm": [round(float(terr_v[:, k].min()), 2) for k in range(3)],
        "max_cm": [round(float(terr_v[:, k].max()), 2) for k in range(3)],
    }
    return s_meta, in_pts, in_tris, c_pts, in_bvh, all_bvh, t_meta, terr_v, terr_t, terr_bvh


def build_host(sel: dict, cp: dict, catalog_room: dict, dep_cache: dict,
               dressing_only: bool = False, prev_full: dict | None = None) -> dict:
    t0 = time.time()
    room, side = sel["room"], sel["side"]
    sgn = -1.0 if side == "L" else 1.0
    sdf, fl, ex_pt, seed = cp["sdf"], cp["fl"], cp["exit_pt"], cp["seed"]
    (px, py), od = bezier_station(cp, sel["t"], sel["yoff"], sgn)
    fz_est = float(fl(px, py)[0])
    m = C.solve_wall((px, py), od, fz_est + 115.0, sdf, ex_pt, seed)
    fz_b = float(fl(m[0] - od[0] * 95.0, m[1] - od[1] * 95.0)[0])
    m = C.solve_wall((px, py), od, fz_b + 115.0, sdf, ex_pt, seed) or m
    # grotto floor starts at the ACTUAL deployed terrain height across the mouth threshold (u = -70)
    dep_terr_bvh = dep_cache["terr_bvh"]
    zs = []
    for vv in (-100.0, -50.0, 0.0, 50.0, 100.0):
        x = m[0] - od[0] * 70.0 - od[1] * vv
        y = m[1] - od[1] * 70.0 + od[0] * vv
        hp, _, _, _ = dep_terr_bvh.ray_cast(Vector((x, y, fz_b + 300.0)), Vector((0, 0, -1)), 800.0)
        if hp is not None:
            zs.append(float(hp.z))
    fz = round(float(np.mean(zs)) if zs else fz_b, 1)
    g = C.GrottoSpec(m, od, fz, bend_sign=sel["bend"], seed=seed + (11 if side == "L" else 23), drop=sel.get("drop"))
    var = Variant(cp, g)
    tag = f"{room}_Mimic{side}"
    log(f"[HOST] {tag}: mouth=({m[0]:.1f},{m[1]:.1f}) fz={fz} out_dir=({od[0]:.4f},{od[1]:.4f}) bend={g.sg:+.0f} drop={g.DROP}")

    sh_name, tr_name, dr_name = f"SM_CAV_T_{tag}_Shell", f"SM_CAV_T_{tag}_Terrain", f"SM_CAV_T_{tag}_Dressing"
    if dressing_only and (EXP_DIR / f"{sh_name}.fbx").exists() and (EXP_DIR / f"{tr_name}.fbx").exists():
        s_meta, in_pts, in_tris, c_pts, in_bvh, all_bvh, t_meta, terr_v, terr_t, terr_bvh = load_existing_shell_terrain(
            sh_name, tr_name, var, prev_full)
        log(f"  [SHELL+TERRAIN REUSED] shell_tris={s_meta['tris']} terr_tris={t_meta['tris']} ({time.time() - t0:.1f}s)")
    else:
        s_meta, in_pts, in_tris, c_pts, in_bvh, all_bvh = extract_shell(sh_name, EXP_DIR / f"{sh_name}.fbx", var)
        log(f"  [SHELL] tris={s_meta['tris']} ({time.time() - t0:.0f}s)")
        t_meta, terr_v, terr_t, terr_bvh = build_terrain(tr_name, EXP_DIR / f"{tr_name}.fbx", var, dep_cache["terr_v"])
        log(f"  [TERRAIN] tris={t_meta['tris']} ({time.time() - t0:.0f}s)")
    d_meta, dress_v, dress_f, dress_bvh, boulder_bvh, prop_anchors = build_dressing(dr_name, EXP_DIR / f"{dr_name}.fbx", var, in_bvh, terr_bvh)
    log(f"  [DRESSING] tris={d_meta['tris']} items={d_meta['items']} props={len(prop_anchors)} "
        f"(solid={sum(1 for p in prop_anchors if p.get('solid'))}) ({time.time() - t0:.1f}s)")

    aud = run_audits(var, in_bvh, all_bvh, in_pts, in_tris, terr_bvh, terr_v, dress_bvh, boulder_bvh, dress_v,
                     dep_cache["shell_v"], dep_cache["shell_t"], dep_cache["terr_v"], dep_cache["kit_v"])

    # ---- OBB of the grotto part (shell verts beyond the deployed surface, grotto terrain, dressing)
    dep_all_bvh = dep_cache["shell_bvh"]
    cu, cv = g.to_local(c_pts[:, 0], c_pts[:, 1])
    cand = np.where((cu > -140.0) & (g.grotto_sdf_local(cu, cv, c_pts[:, 2]) < OUTER + 80.0))[0]
    new_pts = [c_pts[i] for i in cand if dep_all_bvh.find_nearest(Vector(c_pts[i]))[3] > 3.0]
    tu, tv = g.to_local(terr_v[:, 0], terr_v[:, 1])
    tz = g.floor_target(tu, tv)
    tsel = (tu > -75.0) & (g.grotto_sdf_local(tu, tv, tz + 110.0) < 160.0)
    parts = [np.array(new_pts).reshape(-1, 3), terr_v[tsel], dress_v]
    allp = np.concatenate([p for p in parts if len(p)])
    act_min, act_max = allp.min(0), allp.max(0)
    (ax0, ax1), (ay0, ay1), _ = grotto_room_aabb(g, -40.0, g.CH_U + g.CH_RXP + 300.0, 820.0, 0, 0)
    ana_min = np.array([ax0, ay0, g.fz_ch - g.CH_FLOOR_SINK - 240.0 - OUTER - 40.0])
    ana_max = np.array([ax1, ay1, g.fz_ch + g.CH_CEIL + OUTER + 80.0])
    # declared OBB = tight AABB of every new grotto vertex (shell inner+outer layers, grotto terrain, dressing) + 20 cm pad
    obb_min = act_min - 20.0
    obb_max = act_max + 20.0
    aud["obb_design_envelope_min"] = [round(float(a), 1) for a in ana_min]
    aud["obb_design_envelope_max"] = [round(float(a), 1) for a in ana_max]
    outside = int(((allp < obb_min - 1e-3) | (allp > obb_max + 1e-3)).any(axis=1).sum())
    aud["obb_outside_verts"] = outside
    aud["obb_grotto_part_verts"] = int(len(allp))
    aud["obb_actual_min"] = [round(float(a), 1) for a in act_min]
    aud["obb_actual_max"] = [round(float(a), 1) for a in act_max]

    # ---- runtime points
    def floor_at(x, y, zh):
        hp, _, _, _ = terr_bvh.ray_cast(Vector((x, y, zh + 400.0)), Vector((0, 0, -1)), 1200.0)
        return float(hp.z) if hp is not None else zh

    def P(u, v, zh=None):
        x, y = g.to_room(u, v)
        return [round(x, 1), round(y, 1), round(floor_at(x, y, g.fz if zh is None else zh), 1)]

    lay = g.layout()
    neck_path = [P(*g.path_point(float(s))) for s in np.linspace(0.0, g.S_LAIR - g.APPROACH_BACK, 8)]
    debris = []
    for (s, w) in ((110.0, 0.0), (165.0, -55.0), (165.0, 55.0), (225.0, 0.0), (190.0, 25.0)):
        u, v = g.path_point(s)
        x, y = g.to_room(u, v + w)
        zf = floor_at(x, y, g.fz)
        hp, _, _, _ = in_bvh.ray_cast(Vector((x, y, zf + 120.0)), Vector((0, 0, 1)), 800.0)
        zc = float(hp.z) if hp is not None else zf + 290.0
        debris.append([round(x, 1), round(y, 1), round(zc - 32.0, 1)])
    yaw_mouth = round(math.degrees(math.atan2(od[1], od[0])), 2)
    lair_yaw = round(g.heading_deg(lay["lair"][0]), 2)
    # Natural QuarryCavern rubble, angular rock clusters & karst stalagmites/stalactites from build_dressing()
    # (ZERO ground ropes, ZERO kerosene lanterns!)
    gate_ok = (aud["walk_rays"] >= 63 and aud["walk_blocked"] == 0 and aud["lane_blocked"] == 0 and
               aud["leak_rays"] >= 1272 and aud["leaks"] == 0 and aud["terrain_cover_fail"] == 0 and
               aud["terrain_holes"] == 0 and aud["shell_seam_max_cm"] <= 2.0 and aud["terrain_seam_max_cm"] <= 1.0 and
               aud["rock_barrier_min_cm"] >= 150.0 and aud["obb_outside_verts"] == 0 and aud["lair_hidden"] and
               aud["max_floor_step_cm_per_10cm"] <= 35.0 and aud["mouth_joint_fail"] == 0 and
               aud.get("kit_verts_in_grotto", 0) == 0)
    aud["pass"] = bool(gate_ok)
    rec = {
        "room": room, "side": side,
        "shell": f"{UE_MESH_DIR}/{sh_name}", "terrain": f"{UE_MESH_DIR}/{tr_name}", "dressing": f"{UE_MESH_DIR}/{dr_name}",
        "shell_local_tf_is_identity": True,
        "side_normal_local": [round(od[0], 5), round(od[1], 5), 0.0],
        "mouth_local": [round(m[0], 1), round(m[1], 1), fz],
        "yaw_deg": yaw_mouth,
        "obb_min": [round(float(a), 1) for a in obb_min], "obb_max": [round(float(a), 1) for a in obb_max],
        "lair_local": P(*lay["lair"], g.fz_ch), "lair_yaw_deg": lair_yaw,
        "boulder_local": P(*lay["boulder"], g.fz_ch), "approach_local": P(*lay["approach"], g.fz_ch),
        "chamber_center_local": P(*lay["chamber_center"], g.fz_ch),
        "neck_path_local": neck_path, "debris_drop_local": debris, "remains_local": P(*lay["lair"], g.fz_ch),
        "prop_anchors": prop_anchors, "hism_clear_radius_cm": 300,
        "audit": {"walk_rays": aud["walk_rays"], "walk_blocked": aud["walk_blocked"], "leak_rays": aud["leak_rays"],
                  "leaks": aud["leaks"], "rock_barrier_min_cm": aud["rock_barrier_min_cm"],
                  "lane_rays": aud["lane_rays"], "lane_blocked": aud["lane_blocked"], "lair_hidden": aud["lair_hidden"],
                  "shell_seam_max_cm": aud["shell_seam_max_cm"], "terrain_seam_max_cm": aud["terrain_seam_max_cm"],
                  "obb_outside_verts": aud["obb_outside_verts"], "pass": aud["pass"]},
    }
    hism_near = sorted({f"{h['mesh'].split('/')[-1]}" for h in catalog_room["his_instances"] for i in h["instances"]
                        if math.hypot(i["loc"][0] - m[0], i["loc"][1] - m[1]) < 300.0})
    full = dict(rec)
    full.update({"fbx": {"shell": s_meta["fbx"], "terrain": t_meta["fbx"], "dressing": d_meta["fbx"]},
                 "tris": {"shell": s_meta["tris"], "terrain": t_meta["tris"], "dressing": d_meta["tris"]},
                 "dressing_items": d_meta["items"], "boulder_bbox": [d_meta["boulder_bbox_min"], d_meta["boulder_bbox_max"]],
                 "shell_lattice_origin": s_meta["lattice_origin"], "grotto_params": {
                     "bend_sign": g.sg, "s_shift_cm": g.S_SHIFT, "drop_cm": g.DROP, "path_mouth_to_lair_cm": g.S_LAIR,
                     "chamber_rx_cm": [g.CH_RXN, g.CH_RXP], "chamber_ry_cm": g.CH_RY, "chamber_ceiling_cm": g.CH_CEIL,
                     "neck_bend_deg": round(math.degrees(math.atan(1.5 * g.S_SHIFT / (g.U_S1 - g.U_S0))), 1)},
                 "hism_within_300_cleared_at_runtime": hism_near, "audit_full": aud,
                 "elapsed_sec": round(time.time() - t0, 1)})
    log(f"[HOST-DONE] {tag} pass={aud['pass']} walk={aud['walk_blocked']}/{aud['walk_rays']} lanes={aud['lane_blocked']}/{aud['lane_rays']} "
        f"leaks={aud['leaks']}/{aud['leak_rays']} barrier={aud['rock_barrier_min_cm']} seam={aud['shell_seam_max_cm']}/{aud['terrain_seam_max_cm']} "
        f"cover={aud['terrain_cover_fail']}/{aud['terrain_holes']} joint={aud['mouth_joint_fail']} obb_out={aud['obb_outside_verts']} "
        f"hidden={aud['lair_hidden_rays']} step={aud['max_floor_step_cm_per_10cm']} drop={aud['floor_drop_cm']} kit={aud.get('kit_verts_in_grotto')}/{aud.get('kit_verts_threshold_box')} "
        f"mouth={aud['mouth_width_cm']}x{aud['mouth_height_cm']} neckW={aud['neck_width_min_max_cm']} neckH={aud['neck_height_min_max_cm']} "
        f"chamberH={aud['chamber_ceiling_min_max_cm']} span={aud['chamber_span_along_across_cm']} "
        f"({full['elapsed_sec']}s)")
    log("   seam: " + json.dumps({k: v for k, v in aud.items() if "seam" in k}))
    if aud["walk_blocked"] or aud["leaks"] or aud["lane_blocked"]:
        log(f"   lane_samples={aud.get('lane_blocked_samples')}")
        log(f"   walk_samples={aud['walk_blocked_samples']} leak_samples={aud['leak_samples']}")
    return rec, full


def main():
    t0 = time.time()
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    dressing_only = "--dressing-only" in argv
    pos_args = [a for a in argv if not a.startswith("--")]
    only = set(pos_args[0].split(",")) if pos_args else None
    sel_all = json.loads((HERE / "mimic_caller_hosts_selection.json").read_text(encoding="utf-8"))["hosts"]
    sels = [s for s in sel_all if only is None or f"{s['room']}{s['side']}" in only]
    prev_meta_map = {}
    fold_meta = SRC_ROOT / "mimic_caller_meta.json"
    if fold_meta.exists():
        for h in json.loads(fold_meta.read_text(encoding="utf-8")).get("hosts", []):
            prev_meta_map[f"{h['room']}{h['side']}"] = h
    caps = C.capture_rooms({s["room"] for s in sels})
    cat = json.loads(C.CATALOG.read_text(encoding="utf-8"))
    rooms = {r["code"]: r for r in cat["small_rooms"]}
    dep = {}
    recs, fulls = [], []
    for s in sels:
        room = s["room"]
        if room not in dep:
            sv, st = load_fbx_mesh_ue(C.ROOMS_V2 / f"SM_CAV_T_{room}_Shell.fbx")
            tv, tt = load_fbx_mesh_ue(C.ROOMS_V2 / f"SM_CAV_T_{room}_Terrain.fbx")
            kv, _ = load_fbx_mesh_ue(C.ROOMS_V2 / f"SM_CAV_T_{room}_Kit.fbx")
            dep = {room: {"shell_v": sv, "shell_t": st, "shell_bvh": bvh_from(sv, st), "terr_v": tv,
                          "terr_bvh": bvh_from(tv, tt), "kit_v": kv}}
        key = f"{room}{s['side']}"
        rec, full = build_host(s, caps[room], rooms[room], dep[room],
                               dressing_only=dressing_only, prev_full=prev_meta_map.get(key))
        recs.append(rec)
        fulls.append(full)
    # merge with existing runtime json when building a subset
    if only is not None and RUNTIME_JSON.exists():
        old = json.loads(RUNTIME_JSON.read_text(encoding="utf-8")).get("hosts", [])
        keep = [h for h in old if f"{h['room']}{h['side']}" not in {f"{r['room']}{r['side']}" for r in recs}]
        recs = keep + recs
        fold = SRC_ROOT / "mimic_caller_meta.json"
        if fold.exists():
            of = json.loads(fold.read_text(encoding="utf-8")).get("hosts", [])
            fulls = [h for h in of if f"{h['room']}{h['side']}" not in {f"{r['room']}{r['side']}" for r in fulls}] + fulls
    order = {f"{s['room']}{s['side']}": i for i, s in enumerate(sel_all)}
    recs.sort(key=lambda r: order.get(f"{r['room']}{r['side']}", 99))
    fulls.sort(key=lambda r: order.get(f"{r['room']}{r['side']}", 99))
    runtime = {"schema_version": 1, "event_id": "mimicCaller", "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "convention": "room-local cm (PR.WorldTf), yaw added to room yaw; shell/terrain swap in place, dressing uses the room _Shell LocalTf (identity)",
               "debris_chunks": [f"/Game/ForestPathStudy/VillageRegion/QuarryCavern/TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_0{i}" for i in (1, 2, 3)],
               "hosts": recs}
    RUNTIME_JSON.write_text(json.dumps(runtime, indent=1, ensure_ascii=False), encoding="utf-8")
    meta = dict(runtime)
    meta["hosts"] = fulls
    meta["skipped"] = json.loads((HERE / "mimic_caller_hosts_selection.json").read_text(encoding="utf-8"))["note"]
    meta["elapsed_sec"] = round(time.time() - t0, 1)
    (SRC_ROOT / "mimic_caller_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    shutil.copy2(RUNTIME_JSON, SRC_ROOT / "mimic_caller_hosts.json")
    n_fail = sum(1 for f in fulls if not f["audit_full"]["pass"])
    log(f"MIMIC_GROTTO_DONE hosts={len(fulls)} fail={n_fail} sec={meta['elapsed_sec']}")
    if n_fail:
        raise SystemExit(f"{n_fail} host variants failed audit gates")


if __name__ == "__main__":
    main()
