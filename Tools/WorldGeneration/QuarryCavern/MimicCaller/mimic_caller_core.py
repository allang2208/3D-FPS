"""FPSGAME 「模仿声音的求救者 (mimicCaller)」 side-grotto core (Blender 5.1, imported by the build/probe scripts).

Room-local convention == treasureVault V2 (FTreasureVaultHostSpec): UE room-local cm, +X forward, +Y right,
grotto-local frame (u = along out_dir from the wall mouth, v = +90 deg CCW of out_dir, z absolute room-local).

1) capture_rooms(): monkey-patches RV2.extract_room_vdb_shell_v2 / RV2.build_room_terrain_v2 / K12.export_r12_kit
   with cheap stubs and runs the AUTHORITATIVE room builders (exactly like rebuild_portal_and_ceiling_shells_20261209)
   to capture each host room's SDF, floor, calm mask, sockets, seeds and grid bounds (no production file is written:
   every module output path is redirected to the Work scratch folder).
2) GrottoSpec: analytic S-neck + low karst chamber SDF, floor target, hard walk-clear envelope.
"""
from __future__ import annotations

import math
import sys
import traceback
from pathlib import Path

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build_cavern_vdb_shell as VDB  # noqa: E402

WORK_DIR = Path(r"D:/FPS3D/FPSGAME/Work/MimicCaller")
SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller")
ROOMS_V2 = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2")
CATALOG = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/mine_cavern_catalog.json")
WORK_DIR.mkdir(parents=True, exist_ok=True)


def np_ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ss(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


# =====================================================================================
# 1) Authoritative room-function capture
# =====================================================================================
class _StopCapture(Exception):
    pass


def _box_bvh(z_floor=0.0, z_ceil=900.0):
    x0, x1, y0, y1 = -4000.0, 6000.0, -4000.0, 4000.0
    v = [Vector((x0, y0, z_floor)), Vector((x1, y0, z_floor)), Vector((x1, y1, z_floor)), Vector((x0, y1, z_floor)),
         Vector((x0, y0, z_ceil)), Vector((x1, y0, z_ceil)), Vector((x1, y1, z_ceil)), Vector((x0, y1, z_ceil))]
    f = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6)]
    return BVHTree.FromPolygons(v, f)


def capture_rooms(codes: set[str]) -> dict:
    import build_cavern_rooms_v2 as RV2
    import build_cavern_rooms_m9_m12 as M9
    import build_cavern_rooms_m13_m16 as M13
    import build_cavern_rooms_m17_m26 as M17
    import sculpt_cavern_r12_kits as K12

    scratch = WORK_DIR / "capture_scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    for mod in (RV2, M9, M13, M17):
        for attr in ("V2_SRC", "PROD_OUT", "HM_OUT", "TELEM_DIR", "REV_OUT"):
            if hasattr(mod, attr):
                setattr(mod, attr, scratch)

    cap: dict[str, dict] = {}
    want = set(codes)

    def stub_extract(name, fbx_path, bounds_xyz, sdf_eval_fn, floor_z_fn, exit_pt, exit_yaw_deg, seed):
        code = name.split("_")[3]
        cap.setdefault(code, {}).update(dict(
            shell_name=name, vdb_bounds=tuple(tuple(map(float, b)) for b in bounds_xyz), sdf=sdf_eval_fn,
            floor_z_fn=floor_z_fn, exit_pt=tuple(map(float, exit_pt)), exit_yaw=float(exit_yaw_deg), seed=int(seed)))
        meta = {"name": name, "fbx": str(fbx_path), "min_cm": [-1, -1, -1], "max_cm": [1, 1, 1], "tris": 0}
        b = _box_bvh()
        return meta, b, b

    def stub_terrain(code, name, fbx_path, x0, x1, y0, y1, eval_fn, exit_pt, exit_yaw_deg, sdf_eval_fn, seed,
                     macro_cm=10.2, meso_cm=2.2, fine_cm=0.44, cell_cm=15.0, calm_mask_fn=None):
        cap.setdefault(code, {}).update(dict(
            terrain_name=name, terr_bounds=(float(x0), float(x1), float(y0), float(y1)), fl=eval_fn,
            terr_sdf=sdf_eval_fn, terr_seed=int(seed), macro_cm=float(macro_cm), meso_cm=float(meso_cm),
            fine_cm=float(fine_cm), cell_cm=float(cell_cm), calm=calm_mask_fn))
        if want <= {k for k, v in cap.items() if "fl" in v and "sdf" in v}:
            raise _StopCapture()
        return {"name": name, "fbx": str(fbx_path), "min_cm": [0, 0, 0], "max_cm": [1, 1, 1], "tris": 0}, _box_bvh(0.0, 0.5)

    tiny = ([Vector((-9e4, -9e4, -9e4)), Vector((-9e4 + 1, -9e4, -9e4)), Vector((-9e4, -9e4 + 1, -9e4))], [(0, 1, 2)])

    def stub_kit(bm, name, fbx_path, *a, **k):
        try:
            bm.free()
        except Exception:
            pass
        return {"name": name, "fbx": str(fbx_path), "tris": 0, "min_cm": [0, 0, 0], "max_cm": [0, 0, 0]}, tiny

    orig = (RV2.extract_room_vdb_shell_v2, RV2.build_room_terrain_v2, K12.export_r12_kit,
            getattr(M17, "sample_heightmap_grid_for_review", None))
    RV2.extract_room_vdb_shell_v2 = stub_extract
    RV2.build_room_terrain_v2 = stub_terrain
    K12.export_r12_kit = stub_kit
    if orig[3] is not None:
        M17.sample_heightmap_grid_for_review = lambda *a, **k: None

    def done() -> bool:
        return want <= {k for k, v in cap.items() if "fl" in v and "sdf" in v}

    runs = []
    if want & {"M9", "M10", "M11", "M12"}:
        runs.append(("M9..M12", lambda: M9.build_m9_to_m12()))
    if want & {"M13", "M14", "M15", "M16"}:
        runs.append(("M13..M16", lambda: M13.build_m13_to_m16()))
    if want & {f"M{i}" for i in range(17, 27)}:
        runs.append(("M17..M26", lambda: M17.build_m17_to_m26_stage1(only_codes=want & {f"M{i}" for i in range(17, 27)})))
    for c in sorted(want & {f"M{i}" for i in range(1, 9)}):
        runs.append((c, lambda c=c: RV2.build_all_8_rooms_v2(only_room=c)))
    try:
        for label, fn in runs:
            if done():
                break
            try:
                fn()
            except _StopCapture:
                pass
            except Exception as ex:  # downstream audits on stub BVHs may complain; captures stay valid
                print(f"[CAPTURE-NOTE] {label}: {type(ex).__name__}: {str(ex)[:200]}", flush=True)
                traceback.print_exc(limit=2)
    finally:
        RV2.extract_room_vdb_shell_v2, RV2.build_room_terrain_v2, K12.export_r12_kit = orig[:3]
        if orig[3] is not None:
            M17.sample_heightmap_grid_for_review = orig[3]
    missing = [c for c in want if c not in cap or "fl" not in cap[c] or "sdf" not in cap[c]]
    if missing:
        raise RuntimeError(f"capture_rooms: missing {missing}")
    return {c: cap[c] for c in want}


def eval_disp(xx, yy, zz, sdf_fn, exit_pt, seed, h_step=12.0):
    """Exact RV2 shell displacement (D_closed_disp) for arbitrary sample arrays."""
    d0 = sdf_fn(xx, yy, zz)
    gx = (sdf_fn(xx + h_step, yy, zz) - sdf_fn(xx - h_step, yy, zz)) / (2.0 * h_step)
    gy = (sdf_fn(xx, yy + h_step, zz) - sdf_fn(xx, yy - h_step, zz)) / (2.0 * h_step)
    gz = (sdf_fn(xx, yy, zz + h_step) - sdf_fn(xx, yy, zz - h_step)) / (2.0 * h_step)
    abs_nz = np.abs(gz) / (np.sqrt(gx * gx + gy * gy + gz * gz) + 1e-5)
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


def solve_wall(start_xy, out_dir, z_probe, sdf_fn, exit_pt, seed, max_t=1400.0):
    sx, sy = start_xy
    dx, dy = out_dir
    ts = np.arange(0.0, max_t, 3.0, dtype=np.float32)
    xs = (sx + ts * dx).astype(np.float32)
    ys = (sy + ts * dy).astype(np.float32)
    zs = np.full_like(ts, z_probe)
    vals = eval_disp(xs, ys, zs, sdf_fn, exit_pt, seed)
    idx = np.where(vals >= 0.0)[0]
    if len(idx) == 0 or idx[0] == 0:
        return None
    i0 = int(idx[0])
    v0, v1 = float(vals[i0 - 1]), float(vals[i0])
    t = float(ts[i0 - 1]) + 3.0 * min(1.0, max(0.0, -v0 / max(1e-6, v1 - v0)))
    return (sx + t * dx, sy + t * dy)


# =====================================================================================
# 2) Grotto design (grotto-local u/v, absolute z)
# =====================================================================================
class GrottoSpec:
    # Neck / mouth
    HW_MOUTH = 140.0          # 280 cm carve (≈ 260 cm visible after karst displacement)
    HW_NECK = 134.0
    SPRING_MOUTH = 162.0
    CROWN_MOUTH = 146.0       # ≈ 308 cm carve height at the mouth (≈ 300 visible)
    SPRING_NECK = 150.0
    CROWN_NECK = 140.0
    U_S0, U_S1 = 190.0, 690.0  # S-bend span (500 cm, peak heading ≈ 30 deg)
    S_SHIFT = 190.0
    U_NECK_END = 1000.0
    # Chamber (10 x 9 m low karst chamber)
    CH_U = 1300.0
    CH_RXN, CH_RXP, CH_RY = 470.0, 430.0, 490.0
    CH_CEIL = 430.0
    CH_FLOOR_SINK = 45.0
    # Floor descent
    DROP = 90.0
    U_D0, U_D1 = 120.0, 900.0
    # Walk-clear envelope
    CLR_HW, CLR_SPRING, CLR_CROWN = 126.0, 152.0, 128.0
    CLR_CH_TOP = 258.0
    # Encounter layout (path distance from mouth)
    S_LAIR = 1450.0
    BOULDER_BACK = 190.0      # boulder centre in front of lair
    APPROACH_BACK = 350.0

    def __init__(self, mouth_xy, out_dir, fz, bend_sign=1.0, seed=0, drop=None):
        self.mx, self.my = float(mouth_xy[0]), float(mouth_xy[1])
        l = math.hypot(out_dir[0], out_dir[1])
        self.dx, self.dy = out_dir[0] / l, out_dir[1] / l
        self.fz = float(fz)
        self.sg = 1.0 if bend_sign >= 0 else -1.0
        self.seed = int(seed)
        if drop is not None:
            self.DROP = float(drop)
        self.fz_ch = self.fz - self.DROP
        self.A = self.sg * self.S_SHIFT
        # Path-length table s(u)
        uu = np.linspace(-100.0, 2000.0, 4201)
        sl = np.sqrt(1.0 + self.vc_slope(uu) ** 2)
        s = np.concatenate([[0.0], np.cumsum(0.5 * (sl[1:] + sl[:-1]) * np.diff(uu))])
        s -= np.interp(0.0, uu, s)
        self._uu, self._ss = uu, s

    # ---- frames
    def to_room(self, u, v):
        return self.mx + u * self.dx - v * self.dy, self.my + u * self.dy + v * self.dx

    def to_local(self, x, y):
        rx, ry = x - self.mx, y - self.my
        return rx * self.dx + ry * self.dy, -rx * self.dy + ry * self.dx

    # ---- centerline
    def vc(self, u):
        t = np.clip((u - self.U_S0) / (self.U_S1 - self.U_S0), 0.0, 1.0)
        return self.A * t * t * (3.0 - 2.0 * t)

    def vc_slope(self, u):
        t = np.clip((u - self.U_S0) / (self.U_S1 - self.U_S0), 0.0, 1.0)
        return self.A * 6.0 * t * (1.0 - t) / (self.U_S1 - self.U_S0)

    def s_of_u(self, u):
        return np.interp(u, self._uu, self._ss)

    def u_of_s(self, s):
        return float(np.interp(s, self._ss, self._uu))

    def path_point(self, s):
        u = self.u_of_s(s)
        return u, float(self.vc(u))

    def heading_deg(self, u):
        base = math.degrees(math.atan2(self.dy, self.dx))
        return base + math.degrees(math.atan(float(self.vc_slope(u))))

    # ---- floor target (absolute z)
    def floor_target(self, u, v):
        z = self.fz - self.DROP * np_ss(self.U_D0, self.U_D1, u)
        # damp puddle depressions + gentle undulation inside the chamber only
        w_ch = np_ss(900.0, 1000.0, u)
        und = 4.0 * np.sin(u * 0.011 + self.seed) * np.cos(v * 0.013 - self.seed * 0.7)
        pud = np.zeros_like(u)
        for pu, pv, pr, pd in self.puddles():
            pud = pud - pd * (1.0 - np_ss(0.35, 1.0, np.sqrt(((u - pu) / pr) ** 2 + ((v - pv) / (pr * 0.72)) ** 2)))
        return z + w_ch * und + pud

    def puddles(self):
        A = self.A
        return [(1060.0, A + self.sg * 250.0, 95.0, 8.0), (1520.0, A - self.sg * 210.0, 120.0, 9.0),
                (1330.0, A + self.sg * 330.0, 80.0, 7.0), (760.0, self.vc(760.0) * 1.0, 70.0, 5.0)]

    # ---- SDF parts (room x,y,z arrays)
    def neck_sdf(self, u, v, z):
        sl = self.vc_slope(u)
        w = (v - self.vc(u)) / np.sqrt(1.0 + sl * sl)
        zt = self.fz - self.DROP * np_ss(self.U_D0, self.U_D1, u)
        t_in = np_ss(0.0, 320.0, u)
        n1 = VDB.value_noise3(u * 0.011 + self.seed * 0.31, z * 0.009 + 3.7, np.full_like(u, 1.7 + self.seed * 0.13))
        n2 = VDB.value_noise3(u * 0.007 - 4.1, np.full_like(u, 2.3 + self.seed * 0.11), z * 0.004)
        hw = lerp(self.HW_MOUTH, self.HW_NECK, t_in) + 16.0 * (n1 - 0.5)
        spring = lerp(self.SPRING_MOUTH, self.SPRING_NECK, t_in) + 14.0 * (n2 - 0.5)
        crown = lerp(self.CROWN_MOUTH, self.CROWN_NECK, t_in)
        dz = np.maximum(0.0, z - (zt + spring))
        r = np.power(np.power(np.abs(w) / hw, 2.6) + np.power(dz / crown, 2.6) + 1e-8, 1.0 / 2.6) - 1.0
        d = r * hw
        d = np.maximum(d, (zt - 42.0) - z)
        d = np.maximum(d, (-70.0) - u)
        d = np.maximum(d, u - self.U_NECK_END)
        return d

    def chamber_sdf(self, u, v, z):
        A, sg = self.A, self.sg
        zf = self.fz_ch - self.CH_FLOOR_SINK
        d_main = VDB.sdf_chamber_dome(u, v, z, cx=self.CH_U, cy=A, z_floor=zf, z_ceil=self.fz_ch + self.CH_CEIL,
                                      rx_neg=self.CH_RXN, rx_pos=self.CH_RXP, ry_neg=self.CH_RY, ry_pos=self.CH_RY,
                                      dome_pow=2.2)
        d_lobe = VDB.sdf_chamber_dome(u, v, z, cx=self.CH_U + 170.0, cy=A - sg * 250.0, z_floor=zf,
                                      z_ceil=self.fz_ch + 370.0, rx_neg=290.0, rx_pos=270.0, ry_neg=270.0,
                                      ry_pos=270.0, dome_pow=2.15)
        d_alc = VDB.sdf_chamber_dome(u, v, z, cx=self.CH_U - 210.0, cy=A + sg * 300.0, z_floor=zf,
                                     z_ceil=self.fz_ch + 320.0, rx_neg=230.0, rx_pos=230.0, ry_neg=220.0,
                                     ry_pos=220.0, dome_pow=2.15)
        return VDB.smin_poly(VDB.smin_poly(d_main, d_lobe, 90.0), d_alc, 80.0)

    def grotto_sdf_local(self, u, v, z):
        return VDB.smin_poly(self.chamber_sdf(u, v, z), self.neck_sdf(u, v, z), 70.0)

    def grotto_sdf(self, x, y, z):
        u, v = self.to_local(x, y)
        return self.grotto_sdf_local(u, v, z)

    def neck_mask_local(self, u, v, z):
        """1 inside/near the neck (displacement damping), 0 elsewhere."""
        return 1.0 - np_ss(-50.0, 45.0, self.neck_sdf(u, v, z))

    def clear_sdf(self, x, y, z):
        """Hard post-displacement walk-clear envelope (neck 242 x 278 cm, chamber ellipse up to +258 cm)."""
        u, v = self.to_local(x, y)
        sl = self.vc_slope(u)
        w = (v - self.vc(u)) / np.sqrt(1.0 + sl * sl)
        zt = self.fz - self.DROP * np_ss(self.U_D0, self.U_D1, u)
        dz = np.maximum(0.0, z - (zt + self.CLR_SPRING))
        r = np.power(np.power(np.abs(w) / self.CLR_HW, 4.0) + np.power(dz / self.CLR_CROWN, 4.0) + 1e-8, 0.25) - 1.0
        d_n = r * self.CLR_HW
        d_n = np.maximum(d_n, (zt - 30.0) - z)
        d_n = np.maximum(d_n, (-82.0) - u)
        d_n = np.maximum(d_n, u - 1010.0)
        du = u - self.CH_U
        ru = np.where(du < 0.0, du / (self.CH_RXN * 0.77), du / (self.CH_RXP * 0.77))
        rv = (v - self.A) / (self.CH_RY * 0.77)
        d_c = (np.sqrt(ru * ru + rv * rv) - 1.0) * 300.0
        d_c = np.maximum(d_c, (self.fz_ch - 30.0) - z)
        d_c = np.maximum(d_c, z - (self.fz_ch + self.CLR_CH_TOP))
        return np.minimum(d_n, d_c)

    # ---- encounter layout (grotto-local)
    def layout(self):
        u_l, v_l = self.path_point(self.S_LAIR)
        u_b, v_b = self.path_point(self.S_LAIR - self.BOULDER_BACK)
        u_a, v_a = self.path_point(self.S_LAIR - self.APPROACH_BACK)
        return {"lair": (u_l, v_l), "boulder": (u_b, v_b), "approach": (u_a, v_a),
                "chamber_center": (self.CH_U, self.A)}

    def air_samples(self):
        """Grotto air sample points (room x,y,z) with path distance s >= 250 (barrier probe)."""
        pts = []
        for s in np.arange(250.0, 960.0, 45.0):
            u, vcen = self.path_point(float(s))
            zt = float(self.fz - self.DROP * ss(self.U_D0, self.U_D1, u))
            for w in (-140.0, -70.0, 0.0, 70.0, 140.0):
                for zr in (0.0, 140.0, 290.0):
                    pts.append((u, vcen + w, zt + zr))
        for u in np.arange(830.0, 1740.0, 70.0):
            for v in np.arange(-500.0, 501.0, 70.0):
                for zr in (0.0, 200.0, 400.0):
                    pts.append((float(u), float(self.A + v), self.fz_ch + zr))
        P = np.array(pts, dtype=np.float32)
        d = self.grotto_sdf_local(P[:, 0], P[:, 1], P[:, 2])
        P = P[d < 0.0]
        x, y = self.to_room(P[:, 0], P[:, 1])
        return np.stack([x, y, P[:, 2]], axis=1).astype(np.float32), P
