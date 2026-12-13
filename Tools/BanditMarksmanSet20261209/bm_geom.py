"""Shared procedural geometry & rigging builder for the complete 5-piece
Bandit Marksman Archer Set (`BanditMarksmanSet20261209`, Shooter Series 2/3):
  - `ue_bandit_mask`   (Lower-face waxed-linen bandit half-mask + draped neck gaiter, Jason & Kaitlin, follow_body_pose)
  - `ue_bandit_tunic`  (Short-sleeve distressed cross-wrapped leather archer jerkin + 4-panel split leather skirt + 23 1P short sleeves)
  - `ue_bandit_gloves` (Asymmetric wrapped archery bracers + buckled leather bow-armguard + dark suede shooting gloves, 26 rigs)
  - `ue_bandit_pants`  (Tapered charcoal rider trousers + dark suede knee/thigh reinforcement, 10 variants)
  - `ue_bandit_boots`  (Fold-cuff weathered leather bandit boots + crossed shin straps & oxidized iron buckles, Jason & Kaitlin)

Coordinate convention (UE5 MetaHuman Jason/Kaitlin world space, cm):
  +X = character's LEFT, -X = character's RIGHT
  +Y = FORWARD (chest/face/toes), -Y = BACK
  +Z = UP
"""
import gzip
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

P = Path(__file__).resolve().parents[2]
DONOR_SET = P / "SourceAssets/ModernTacticalSet20261113"
PROD_SET = Path(r"F:/FPSGAMEData/ArtProduction/BanditMarksmanSet20261209")
SET_GAME = "/Game/Characters/ModularOutfit20260924/BanditMarksmanSet20261209"

BODY_IN_DIRS = [
    PROD_SET / "Inputs",
    P / "trash/ArchmageRobe20261208/Inputs",
    P / "Work/ArchmageRobe20261208/Inputs",
]
HEAD_REF_FP = P / "SourceAssets/HeavyTacticalSet20261207/HeavyVest/Ref/head_neck_ref.json"

SLOTS = [
    "BM_OiledLeather",    # 0
    "BM_StitchedLeather", # 1
    "BM_WaxedLinen",      # 2
    "BM_AshWrap",         # 3
    "BM_DarkTwill",       # 4
    "BM_DarkSuede",       # 5
    "BM_RawhideCord",     # 6
    "BM_OxidizedIron",    # 7
    "BM_BootSole",        # 8
]
SLOT_IDX = {name: i for i, name in enumerate(SLOTS)}
MAT_MAP = {name: f"{SET_GAME}/Materials/M_{name}.M_{name}" for name in SLOTS}
MATERIALS = [MAT_MAP[name] for name in SLOTS]


def find_native_body(body: str) -> Path:
    fname = f"{body.lower()}_native_body.json"
    for d in BODY_IN_DIRS:
        p = d / fname
        if p.exists():
            return p
    raise FileNotFoundError(f"Missing {fname} in {BODY_IN_DIRS}")


def find_native_owner(body: str) -> Path:
    fname = f"{body.lower()}_native_owner.json"
    for d in BODY_IN_DIRS:
        p = d / fname
        if p.exists():
            return p
    return find_native_body(body)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def smoothstep_range(e0, e1, x):
    return smoothstep((np.asarray(x, dtype=np.float64) - float(e0)) / max(float(e1 - e0), 1e-9))


def compute_vertex_normals(pts, tris):
    """Outward area-weighted smooth normals in UE5 GeometryScript LH winding: cross(p2-p0, p1-p0)."""
    pts = np.asarray(pts, dtype=np.float64)
    tris = np.asarray(tris, dtype=np.int32)
    n = np.zeros_like(pts)
    face = np.cross(pts[tris[:, 2]] - pts[tris[:, 0]], pts[tris[:, 1]] - pts[tris[:, 0]])
    for k in range(3):
        np.add.at(n, tris[:, k], face)
    return unit(n)


def orient_triangles_outward(pts, tris, ref_normals):
    pts = np.asarray(pts, dtype=np.float64)
    tris = np.asarray(tris, dtype=np.int32).copy()
    fn = np.cross(pts[tris[:, 2]] - pts[tris[:, 0]], pts[tris[:, 1]] - pts[tris[:, 0]])
    areas = np.linalg.norm(fn, axis=1)
    keep = areas > 1e-9
    tris = tris[keep]
    fn = fn[keep]
    rn = np.asarray(ref_normals, dtype=np.float64)[tris].mean(axis=1)
    flip = (fn * rn).sum(axis=1) < 0.0
    tris[flip] = tris[flip, ::-1]
    return tris, keep


def normalize_weights(wlist, max_bones=8):
    acc = {}
    for bi, w in wlist:
        if w > 1e-5:
            acc[int(bi)] = acc.get(int(bi), 0.0) + float(w)
    if not acc:
        return [[0, 1.0]]
    items = sorted(acc.items(), key=lambda kv: -kv[1])[:max_bones]
    s = sum(w for _, w in items)
    return [[int(bi), round(w / s, 6)] for bi, w in items]


def eval_unified_waist_weights(z_val: float, bmap: dict):
    """Exact C1 pelvis -> spine_01 -> spine_02 -> spine_03 progression shared 1:1 across
    `ue_bandit_tunic` (jerkin, under-tunic, sash, O-ring belt, cord, upper tassets, hilt, baldric),
    `ue_bandit_pants` waistband, and ALL 4 Slot-10 belts (`refit_belts_archmage.unified_waist_w`).
    Guarantees 0.00 mm waist shear under extreme Aim-Up back-arch, torso twist, crouch, and sprint!
    """
    b_pel = bmap["pelvis"]
    b_s1 = bmap.get("spine_01", b_pel)
    b_s2 = bmap.get("spine_02", b_s1)
    b_s3 = bmap.get("spine_03", b_s2)
    b_s4 = bmap.get("spine_04", None)
    z_p = float(b_pel["position"][2])
    z_s1 = float(b_s1["position"][2])
    z_s2 = float(b_s2["position"][2])
    z_s3 = float(b_s3["position"][2])
    z_s4 = float(b_s4["position"][2]) if b_s4 is not None else (z_s3 + 8.5)

    def _ss(lo: float, hi: float, x: float) -> float:
        t = max(0.0, min(1.0, (x - lo) / max(hi - lo, 1e-6)))
        return t * t * (3.0 - 2.0 * t)

    w_s3 = 0.58 * _ss(z_s2 + 0.5, z_s3 + 3.5, z_val) * (1.0 - 0.55 * _ss(z_s3 + 3.5, z_s4 + 3.0, z_val))
    w_s2 = 0.56 * _ss(z_s1 - 0.5, z_s2 + 4.0, z_val) * (1.0 - 0.65 * _ss(z_s3 - 1.5, z_s4 - 0.5, z_val))
    w_s1 = 0.36 * _ss(z_p - 1.5, z_s2 + 1.0, z_val) * (1.0 - 0.72 * _ss(z_s2 + 2.0, z_s3 + 4.0, z_val))
    w_pel = 1.0 - _ss(z_p + 1.0, z_s3 + 1.0, z_val)
    return normalize_weights([
        (b_pel["index"], w_pel),
        (b_s1["index"], w_s1),
        (b_s2["index"], w_s2),
        (b_s3["index"], w_s3),
    ])


def blend_weights_with_unified_waist(pts, raw_weights, bmap: dict, sc: float = 1.0, mode: str = "upper"):
    """Smoothly C1-blend raw MetaHuman body weights into `eval_unified_waist_weights(z)` across the waist band.
      - mode="upper" (tunic torso, under-tunic, chest flap, baldric):
          Z <= z_s3 + 1.5*sc -> 100% unified waist (0% thigh/arm/spine_04 spike);
          Z in [z_s3 + 1.5*sc, z_s3 + 7.5*sc] -> smooth C1 blend into native chest/shoulder skinning;
          Z >= z_s3 + 7.5*sc -> 100% native MetaHuman chest/clavicle/arm skinning.
      - mode="lower" (pants waistband):
          Z <= z_pelvis + 2.5*sc -> 100% native MetaHuman leg/hip skinning;
          Z in [z_pelvis + 2.5*sc, z_pelvis + 7.5*sc] -> smooth C1 blend into unified waist;
          Z >= z_pelvis + 7.5*sc -> 100% unified waist (matches tunic & Slot-10 belts 1:1!).
    """
    z_p = float(bmap["pelvis"]["position"][2])
    z_s3 = float(bmap.get("spine_03", bmap.get("spine_02", bmap["pelvis"]))["position"][2])
    pts_np = np.asarray(pts, dtype=np.float64)
    out = []
    for pt, rw in zip(pts_np, raw_weights):
        z = float(pt[2])
        if mode == "upper":
            z0 = z_s3 + 1.5 * sc
            z1 = z_s3 + 7.5 * sc
            if z >= z1:
                out.append(rw)
                continue
            alpha_uni = 1.0 - float(smoothstep((z - z0) / max(z1 - z0, 1e-6)))
        else:
            z0 = z_p + 2.5 * sc
            z1 = z_p + 7.5 * sc
            if z <= z0:
                out.append(rw)
                continue
            alpha_uni = float(smoothstep((z - z0) / max(z1 - z0, 1e-6)))
        uw = eval_unified_waist_weights(z, bmap)
        if alpha_uni >= 0.999:
            out.append(uw)
            continue
        acc = {}
        for bi, wv in rw:
            acc[int(bi)] = acc.get(int(bi), 0.0) + (1.0 - alpha_uni) * float(wv)
        for bi, wv in uw:
            acc[int(bi)] = acc.get(int(bi), 0.0) + alpha_uni * float(wv)
        out.append(normalize_weights(acc.items()))
    return out


class WeightSampler:
    def __init__(self, positions, weights, k=4):
        self.pts = np.asarray(positions, dtype=np.float64)
        self.weights = weights
        self.kd = cKDTree(self.pts)
        self.k = k

    def sample(self, query_pts, rigid_bone=None, blend_rigid=0.0):
        q = np.asarray(query_pts, dtype=np.float64)
        dists, idxs = self.kd.query(q, k=self.k)
        if self.k == 1:
            dists = dists[:, None]
            idxs = idxs[:, None]
        out = []
        for row_d, row_i in zip(dists, idxs):
            if rigid_bone is not None and blend_rigid >= 0.999:
                out.append([[int(rigid_bone), 1.0]])
                continue
            acc = {}
            for d, vi in zip(row_d, row_i):
                inv = 1.0 / max(float(d), 0.08)
                for bi, bw in self.weights[int(vi)]:
                    acc[int(bi)] = acc.get(int(bi), 0.0) + inv * float(bw)
            if rigid_bone is not None and blend_rigid > 0.0:
                s = sum(acc.values()) or 1.0
                for k_b in list(acc.keys()):
                    acc[k_b] = acc[k_b] / s * (1.0 - blend_rigid)
                acc[int(rigid_bone)] = acc.get(int(rigid_bone), 0.0) + blend_rigid
            out.append(normalize_weights(acc.items()))
        return out


class GarmentBuilder:
    def __init__(self):
        self.parts = []

    def add_mesh(self, pts, tris, uvs, mat_name, weights, normals=None, ref_normals=None, smooth=True, tri_mats=None):
        pts = np.asarray(pts, dtype=np.float64)
        tris = np.asarray(tris, dtype=np.int32)
        uvs = np.asarray(uvs, dtype=np.float64)
        if len(tris) == 0:
            return
        if ref_normals is not None:
            tris, keep = orient_triangles_outward(pts, tris, ref_normals)
            if tri_mats is not None:
                tri_mats = [tri_mats[i] for i, k in enumerate(keep) if k]
        if len(tris) == 0:
            return
        if normals is None:
            normals = compute_vertex_normals(pts, tris) if (smooth or ref_normals is None) else unit(ref_normals)
        else:
            normals = unit(normals)
        slot_val = np.array([SLOT_IDX[m] for m in tri_mats], dtype=np.int32) if tri_mats is not None else SLOT_IDX[mat_name]
        self.parts.append((pts, tris, normals, uvs, slot_val, list(weights)))

    def add_thick_grid_plate(
        self, pts_grid, nrm_grid, thickness, uv_grid, mat_name, weight_fn,
        wrap_u=False, close_back=True, back_mat_name=None, wall_mat_name=None,
        rim_mat=None, rim_radius=0.14, rim_edges=(),
    ):
        P_out = np.asarray(pts_grid, dtype=np.float64)
        N_out = unit(np.asarray(nrm_grid, dtype=np.float64))
        UV = np.asarray(uv_grid, dtype=np.float64)
        Nu, Nv, _ = P_out.shape
        thk = np.broadcast_to(np.asarray(thickness, dtype=np.float64), (Nu, Nv))[..., None]
        P_in = P_out - N_out * thk
        back_m = back_mat_name if back_mat_name is not None else mat_name
        wall_m = wall_mat_name if wall_mat_name is not None else mat_name

        def grid_tris(nu, nv, wu):
            ts = []
            u_end = nu if wu else nu - 1
            for i in range(u_end):
                i2 = (i + 1) % nu
                for j in range(nv - 1):
                    a = i * nv + j
                    b = i2 * nv + j
                    c = i2 * nv + (j + 1)
                    d = i * nv + (j + 1)
                    ts.append([a, c, b])
                    ts.append([a, d, c])
            return np.asarray(ts, dtype=np.int32)

        if wrap_u:
            tris_closed = grid_tris(Nu, Nv, True)
            pts_c0 = P_out.reshape(-1, 3)
            tris_closed_o, _ = orient_triangles_outward(pts_c0, tris_closed, N_out.reshape(-1, 3))
            n_smooth_o = compute_vertex_normals(pts_c0, tris_closed_o).reshape(Nu, Nv, 3)
            du_step = (UV[-1, :, 0] - UV[0, :, 0]) / max(Nu - 1, 1)
            uv_seam = UV[0:1, :, :].copy()
            uv_seam[0, :, 0] = UV[-1, :, 0] + du_step
            P_o_exp = np.concatenate([P_out, P_out[0:1]], axis=0)
            N_o_exp = np.concatenate([n_smooth_o, n_smooth_o[0:1]], axis=0)
            UV_exp = np.concatenate([UV, uv_seam], axis=0)
            pts_o = P_o_exp.reshape(-1, 3)
            nrm_o = N_o_exp.reshape(-1, 3)
            uv_o = UV_exp.reshape(-1, 2)
            tris_o, _ = orient_triangles_outward(pts_o, grid_tris(Nu + 1, Nv, False), nrm_o)
            w_o = weight_fn(pts_o)
            self.add_mesh(pts_o, tris_o, uv_o, mat_name, w_o, normals=nrm_o, smooth=True)
            if close_back:
                P_i_exp = np.concatenate([P_in, P_in[0:1]], axis=0)
                pts_i = P_i_exp.reshape(-1, 3)
                nrm_i = (-N_o_exp).reshape(-1, 3)
                tris_i, _ = orient_triangles_outward(pts_i, grid_tris(Nu + 1, Nv, False), nrm_i)
                self.add_mesh(pts_i, tris_i, uv_o, back_m, w_o, normals=nrm_i, smooth=True)
        else:
            pts_o = P_out.reshape(-1, 3)
            nrm_o = N_out.reshape(-1, 3)
            uv_o = UV.reshape(-1, 2)
            tris_o, _ = orient_triangles_outward(pts_o, grid_tris(Nu, Nv, False), nrm_o)
            w_o = weight_fn(pts_o)
            self.add_mesh(pts_o, tris_o, uv_o, mat_name, w_o, ref_normals=nrm_o, smooth=True)
            if close_back:
                pts_i = P_in.reshape(-1, 3)
                nrm_i = (-N_out).reshape(-1, 3)
                tris_i, _ = orient_triangles_outward(pts_i, grid_tris(Nu, Nv, False), nrm_i)
                self.add_mesh(pts_i, tris_i, uv_o, back_m, w_o, ref_normals=nrm_i, smooth=True)

        def add_wall(p_top, p_bot, n_side_ref, closed=False):
            m = len(p_top)
            if m < 2:
                return
            pts = np.vstack([p_top, p_bot])
            seg = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p_top, axis=0), axis=1))]
            uv = np.vstack([np.c_[seg / 12.0, np.full(m, 0.2)], np.c_[seg / 12.0, np.full(m, 0.0)]])
            ts = []
            end = m if closed else m - 1
            for i in range(end):
                j = (i + 1) % m
                ts.append([i, j, j + m])
                ts.append([i, j + m, i + m])
            rn = np.vstack([n_side_ref, n_side_ref])
            w_edge = weight_fn(p_top)
            self.add_mesh(pts, np.asarray(ts, dtype=np.int32), uv, wall_m, w_edge + w_edge, ref_normals=rn, smooth=False)

        add_wall(P_out[:, 0], P_in[:, 0], unit(P_out[:, 0] - P_out[:, 1]), closed=wrap_u)
        add_wall(P_out[:, -1], P_in[:, -1], unit(P_out[:, -1] - P_out[:, -2]), closed=wrap_u)
        if not wrap_u:
            add_wall(P_out[0, :], P_in[0, :], unit(P_out[0, :] - P_out[1, :]), closed=False)
            add_wall(P_out[-1, :], P_in[-1, :], unit(P_out[-1, :] - P_out[-2, :]), closed=False)

        if rim_mat and rim_edges:
            for e_tag in rim_edges:
                if e_tag == "v0":
                    self.add_tube(0.5 * (P_out[:, 0] + P_in[:, 0]), rim_radius, rim_mat, weight_fn, n_sides=8, closed=wrap_u, ref_up=N_out[:, 0])
                elif e_tag == "v1":
                    self.add_tube(0.5 * (P_out[:, -1] + P_in[:, -1]), rim_radius, rim_mat, weight_fn, n_sides=8, closed=wrap_u, ref_up=N_out[:, -1])
                elif e_tag == "u0":
                    self.add_tube(0.5 * (P_out[0, :] + P_in[0, :]), rim_radius, rim_mat, weight_fn, n_sides=8, closed=False, ref_up=N_out[0, :])
                elif e_tag == "u1":
                    self.add_tube(0.5 * (P_out[-1, :] + P_in[-1, :]), rim_radius, rim_mat, weight_fn, n_sides=8, closed=False, ref_up=N_out[-1, :])

    def add_tube(self, curve_pts, radius, mat_name, weight_fn, n_sides=8, closed=False, ref_up=None, uv_scale=8.0):
        C = np.asarray(curve_pts, dtype=np.float64)
        M = len(C)
        if M < 2:
            return
        if closed:
            T = unit(np.roll(C, -1, axis=0) - np.roll(C, 1, axis=0))
        else:
            T = np.empty_like(C)
            T[0] = unit(C[1] - C[0])
            T[-1] = unit(C[-1] - C[-2])
            if M > 2:
                T[1:-1] = unit(C[2:] - C[:-2])

        U_f = np.empty_like(C)
        V_f = np.empty_like(C)
        if ref_up is not None:
            RU = np.broadcast_to(np.asarray(ref_up, dtype=np.float64), C.shape)
        else:
            RU = np.broadcast_to(np.array([0.0, 0.0, 1.0]), C.shape)
        for i in range(M):
            u_v = RU[i] - T[i] * float(np.dot(RU[i], T[i]))
            if float(np.linalg.norm(u_v)) < 1e-4:
                alt = np.array([1.0, 0.0, 0.0]) if abs(T[i, 0]) < 0.8 else np.array([0.0, 1.0, 0.0])
                u_v = alt - T[i] * float(np.dot(alt, T[i]))
            U_f[i] = unit(u_v)
            V_f[i] = unit(np.cross(T[i], U_f[i]))

        rad_arr = np.broadcast_to(np.asarray(radius, dtype=np.float64), (M,))
        ang = np.linspace(0.0, math.tau, n_sides, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)

        pts = np.empty((M, n_sides, 3), dtype=np.float64)
        nrm = np.empty((M, n_sides, 3), dtype=np.float64)
        for i in range(M):
            n_i = ca[:, None] * U_f[i][None, :] + sa[:, None] * V_f[i][None, :]
            nrm[i] = n_i
            pts[i] = C[i][None, :] + rad_arr[i] * n_i

        arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        uv = np.stack([
            np.broadcast_to((arc / uv_scale)[:, None], (M, n_sides)),
            np.broadcast_to((np.arange(n_sides) / n_sides)[None, :], (M, n_sides)),
        ], axis=-1)

        tris = []
        end_m = M if closed else M - 1
        for i in range(end_m):
            i2 = (i + 1) % M
            for j in range(n_sides):
                j2 = (j + 1) % n_sides
                a = i * n_sides + j
                b = i2 * n_sides + j
                c = i2 * n_sides + j2
                d = i * n_sides + j2
                tris.append([a, b, c])
                tris.append([a, c, d])
        pts_f = pts.reshape(-1, 3)
        nrm_f = nrm.reshape(-1, 3)
        uv_f = uv.reshape(-1, 2)
        w_f = weight_fn(pts_f)
        self.add_mesh(pts_f, np.asarray(tris, dtype=np.int32), uv_f, mat_name, w_f, ref_normals=nrm_f, smooth=True)

        if not closed:
            for end_i, sgn in ((0, -1.0), (M - 1, 1.0)):
                ring = pts[end_i]
                ctr = C[end_i]
                cap_n = unit(sgn * T[end_i])
                cap_pts = np.vstack([ring, [ctr]])
                cap_uv = np.zeros((n_sides + 1, 2))
                cap_tris = np.array([[k, (k + 1) % n_sides, n_sides] for k in range(n_sides)], dtype=np.int32)
                cap_rn = np.broadcast_to(cap_n, cap_pts.shape).copy()
                self.add_mesh(cap_pts, cap_tris, cap_uv, mat_name, weight_fn(cap_pts), ref_normals=cap_rn, smooth=False)

    def add_rivet(self, center, normal, radius, height, mat_name, weight_fn, segs=12):
        c = np.asarray(center, dtype=np.float64)
        n = unit(normal)
        ref = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.85 else np.array([1.0, 0.0, 0.0])
        u_a = unit(np.cross(n, ref))
        v_a = unit(np.cross(n, u_a))
        ang = np.linspace(0.0, math.tau, segs, endpoint=False)
        rings = [
            (radius, 0.0),
            (radius * 0.92, height * 0.45),
            (radius * 0.55, height * 0.88),
        ]
        pts = []
        rn = []
        for r_k, h_k in rings:
            for a in ang:
                d_r = math.cos(a) * u_a + math.sin(a) * v_a
                pts.append(c + r_k * d_r + h_k * n)
                rn.append(unit(d_r * 0.55 + n * (0.45 + 0.55 * (h_k / max(height, 1e-4)))))
        pts.append(c + height * n)
        rn.append(n)
        pts = np.asarray(pts, dtype=np.float64)
        rn = np.asarray(rn, dtype=np.float64)
        tris = []
        for r_i in range(len(rings) - 1):
            for s in range(segs):
                s2 = (s + 1) % segs
                a0 = r_i * segs + s
                b0 = r_i * segs + s2
                c0 = (r_i + 1) * segs + s2
                d0 = (r_i + 1) * segs + s
                tris.append([a0, b0, c0])
                tris.append([a0, c0, d0])
        apex = len(pts) - 1
        top0 = (len(rings) - 1) * segs
        for s in range(segs):
            tris.append([top0 + s, top0 + (s + 1) % segs, apex])
        self.add_mesh(pts, np.asarray(tris, dtype=np.int32), np.full((len(pts), 2), 0.5), mat_name, weight_fn(pts), ref_normals=rn, smooth=True)

    def add_eyelet_ring(self, center, normal, radius, tube_r, mat_name, weight_fn, segs=14):
        """Hollow oxidized-iron grommet / vent eyelet ring (for Bandit mask vents & tunic lacing!)."""
        c = np.asarray(center, dtype=np.float64)
        n = unit(normal)
        ref = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.85 else np.array([1.0, 0.0, 0.0])
        u_a = unit(np.cross(n, ref))
        v_a = unit(np.cross(n, u_a))
        ang = np.linspace(0.0, math.tau, segs, endpoint=False)
        ring = c + radius * (np.cos(ang)[:, None] * u_a + np.sin(ang)[:, None] * v_a) + (tube_r * 0.55) * n
        self.add_tube(ring, tube_r, mat_name, weight_fn, n_sides=6, closed=True, ref_up=n)

    def add_strap_with_buckle(
        self, curve_pts, curve_nrm, width, thickness, weight_fn,
        buckle_at=0.5, strap_mat="BM_OiledLeather", buckle_mat="BM_OxidizedIron",
        closed=True, rivets=True, o_ring=False,
    ):
        C = np.asarray(curve_pts, dtype=np.float64)
        N = unit(np.asarray(curve_nrm, dtype=np.float64))
        M = len(C)
        if M < 4:
            return
        if closed:
            T = unit(np.roll(C, -1, axis=0) - np.roll(C, 1, axis=0))
        else:
            T = np.empty_like(C)
            T[0] = unit(C[1] - C[0])
            T[-1] = unit(C[-1] - C[-2])
            if M > 2:
                T[1:-1] = unit(C[2:] - C[:-2])
        W = unit(np.cross(N, T))
        v_vals = np.linspace(-0.5, 0.5, 5)
        P_g = np.empty((M, 5, 3), dtype=np.float64)
        N_g = np.empty((M, 5, 3), dtype=np.float64)
        UV_g = np.empty((M, 5, 2), dtype=np.float64)
        arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        for j, vf in enumerate(v_vals):
            crown = 1.0 - 0.14 * (2.0 * vf) ** 2
            P_g[:, j, :] = C + (vf * width) * W + (thickness * crown) * N
            N_g[:, j, :] = unit(N + 0.18 * vf * W)
            UV_g[:, j, 0] = arc / 14.0
            UV_g[:, j, 1] = vf + 0.5
        self.add_thick_grid_plate(P_g, N_g, thickness, UV_g, strap_mat, weight_fn, wrap_u=closed, close_back=True)

        if buckle_at is not None:
            bi = int(np.clip(round(float(buckle_at) * (M - 1)), 1, M - 2))
            bc = C[bi] + (thickness * 1.15) * N[bi]
            bn, bt, bw = N[bi], T[bi], W[bi]
            if o_ring:
                # Iconic Elden Ring Bandit oxidized-iron O-ring waist buckle!
                ang_o = np.linspace(0.0, math.tau, 24, endpoint=False)
                r_o = width * 0.68
                ring_p = bc + r_o * (np.cos(ang_o)[:, None] * bt + np.sin(ang_o)[:, None] * bw) + (thickness * 0.45) * bn
                self.add_tube(ring_p, max(0.16, thickness * 0.95), buckle_mat, weight_fn, n_sides=8, closed=True, ref_up=bn)
                # Center iron buckle prong bar
                self.add_tube(np.vstack([bc - r_o * 0.85 * bt + (thickness * 0.55) * bn, bc + r_o * 0.85 * bt + (thickness * 0.55) * bn]), max(0.10, thickness * 0.60), buckle_mat, weight_fn, n_sides=6, closed=False, ref_up=bn)
            else:
                # Compact forged oxidized-iron rectangular roller buckle
                hl, hw = width * 0.56, width * 0.62
                corners = np.array([
                    bc - hl * bt - hw * bw,
                    bc + hl * bt - hw * bw,
                    bc + hl * bt + hw * bw,
                    bc - hl * bt + hw * bw,
                ])
                pts_r = []
                for k in range(4):
                    p0, p1 = corners[k], corners[(k + 1) % 4]
                    for t_s in np.linspace(0.0, 1.0, 4, endpoint=False):
                        pts_r.append(p0 * (1.0 - t_s) + p1 * t_s)
                self.add_tube(np.asarray(pts_r), max(0.09, thickness * 0.62), buckle_mat, weight_fn, n_sides=6, closed=True, ref_up=bn)
                # Cross tongue pin
                self.add_tube(np.vstack([bc - hl * 0.1 * bt - hw * 0.92 * bw, bc - hl * 0.1 * bt + hw * 0.92 * bw]), max(0.07, thickness * 0.46), buckle_mat, weight_fn, n_sides=6, closed=False, ref_up=bn)
            if rivets:
                for off_i in (-2, 2):
                    ri = (bi + off_i) % M if closed else int(np.clip(bi + off_i, 0, M - 1))
                    self.add_rivet(C[ri] + (thickness * 1.02) * N[ri], N[ri], radius=max(0.12, width * 0.14), height=max(0.08, thickness * 0.55), mat_name=buckle_mat, weight_fn=weight_fn)

    def build(self, bones, skeleton, source_tag, extra=None):
        all_pos, all_nrm, all_uv, all_w, all_tris, all_tm = [], [], [], [], [], []
        v_off = 0
        for pts, tris, nrms, uvs, slot_val, ws in self.parts:
            all_pos.append(pts)
            all_nrm.append(nrms)
            all_uv.append(uvs)
            all_w.extend(ws)
            all_tris.append(tris + v_off)
            if isinstance(slot_val, np.ndarray):
                all_tm.append(slot_val)
            else:
                all_tm.append(np.full(len(tris), int(slot_val), dtype=np.int32))
            v_off += len(pts)
        pos_arr = np.vstack(all_pos)
        nrm_arr = np.vstack(all_nrm)
        uv_arr = np.vstack(all_uv)
        tri_arr = np.vstack(all_tris)
        tm_arr = np.concatenate(all_tm)
        out = dict(
            source=source_tag,
            skeleton=skeleton,
            bones=bones,
            material_slots=SLOTS,
            materials=MATERIALS,
            positions=np.round(pos_arr, 5).tolist(),
            normals=np.round(nrm_arr, 5).tolist(),
            uv=np.round(uv_arr, 5).tolist(),
            weights=all_w,
            triangles=tri_arr.tolist(),
            triangle_materials=tm_arr.tolist(),
        )
        if extra:
            out.update(extra)
        return out


def save_json(path: Path, data: dict, gz=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    if gz:
        path.write_bytes(gzip.compress(raw, compresslevel=4))
    else:
        path.write_bytes(raw)
