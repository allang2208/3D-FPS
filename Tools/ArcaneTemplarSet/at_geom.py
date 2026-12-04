"""Shared procedural armor & robe-cloth geometry library for Sovereign Arcane-Templar Heavy Plate-Robe
(ArcaneTemplarSet20261202).

Coordinate convention (UE5 MetaHuman Jason/Kaitlin world space, cm):
  +X = character's LEFT, -X = character's RIGHT
  +Y = FORWARD (chest/face/toes), -Y = BACK
  +Z = UP

Material slots include exact UE5 Chaos Cloth section names:
  - 'RobeSkirt'           -> M_AT_RobeSkirt (bound to Chaos Cloth asset via BuildMageRobeDrapeForBody!)
  - 'RobeSimulationProxy' -> hidden single-sheet Chaos Cloth extraction proxy (auto-disabled after build)
"""
import gzip
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

P = Path(__file__).resolve().parents[2]
SET = P / "SourceAssets/ArcaneTemplarSet20261202"
DONOR_SET = P / "SourceAssets/ModernTacticalSet20261113"
BASE_GAME = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202"

SLOTS = [
    "AT_PlatinumSteel",
    "AT_BluedSteel",
    "AT_AntiqueGold",
    "AT_RobeVelvet",
    "AT_GoldBrocade",
    "AT_ClaretSilk",
    "AT_QuiltedSleeve",
    "AT_EbonyLeather",
    "AT_DarkMaille",
    "RobeSkirt",
    "RobeSimulationProxy",
]
SLOT_IDX = {name: i for i, name in enumerate(SLOTS)}
MAT_MAP = {
    "AT_PlatinumSteel": f"{BASE_GAME}/Materials/M_AT_PlatinumSteel.M_AT_PlatinumSteel",
    "AT_BluedSteel": f"{BASE_GAME}/Materials/M_AT_BluedSteel.M_AT_BluedSteel",
    "AT_AntiqueGold": f"{BASE_GAME}/Materials/M_AT_AntiqueGold.M_AT_AntiqueGold",
    "AT_RobeVelvet": f"{BASE_GAME}/Materials/M_AT_RobeVelvet.M_AT_RobeVelvet",
    "AT_GoldBrocade": f"{BASE_GAME}/Materials/M_AT_GoldBrocade.M_AT_GoldBrocade",
    "AT_ClaretSilk": f"{BASE_GAME}/Materials/M_AT_ClaretSilk.M_AT_ClaretSilk",
    "AT_QuiltedSleeve": f"{BASE_GAME}/Materials/M_AT_QuiltedSleeve.M_AT_QuiltedSleeve",
    "AT_EbonyLeather": f"{BASE_GAME}/Materials/M_AT_EbonyLeather.M_AT_EbonyLeather",
    "AT_DarkMaille": f"{BASE_GAME}/Materials/M_AT_DarkMaille.M_AT_DarkMaille",
    "RobeSkirt": f"{BASE_GAME}/Materials/M_AT_RobeSkirt.M_AT_RobeSkirt",
    "RobeSimulationProxy": f"{BASE_GAME}/Materials/M_AT_RobeVelvet.M_AT_RobeVelvet",
}
MATERIALS = [MAT_MAP[name] for name in SLOTS]


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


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
    """Ensure every triangle follows UE5 GeometryScript outward winding: dot(cross(p2-p0, p1-p0), ref_normal) > 0."""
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
            inv = 1.0 / np.maximum(row_d, 1e-4)
            inv /= inv.sum()
            acc = {}
            for wi, vi in zip(inv, row_i):
                for bi, bw in self.weights[int(vi)]:
                    acc[int(bi)] = acc.get(int(bi), 0.0) + float(wi) * float(bw)
            if rigid_bone is not None and blend_rigid > 0.0:
                for k in list(acc.keys()):
                    acc[k] *= (1.0 - blend_rigid)
                acc[int(rigid_bone)] = acc.get(int(rigid_bone), 0.0) + float(blend_rigid)
            out.append(normalize_weights(acc.items()))
        return out


class ArmorBuilder:
    """Multi-material armor & robe mesh accumulator supporting per-triangle material grids (for two-tone
    platinum-silver & recessed blued-steel Gothic fluting!) and seamless periodic normals/UVs."""
    def __init__(self):
        self.parts = []

    def add_authored_plate(self, mesh, bone_index):
        """Append a finished rigid plate without reprocessing its split normals or UV seams."""
        slot_ids = np.array([SLOT_IDX[name] for name in mesh["material_slots"]], dtype=np.int32)
        points = np.asarray(mesh["positions"], dtype=np.float64)
        self.parts.append((points, np.asarray(mesh["triangles"], dtype=np.int32),
                           np.asarray(mesh["normals"]), np.asarray(mesh["uv"]),
                           slot_ids[mesh["triangle_materials"]], [[[bone_index, 1.0]]] * len(points)))

    def add_mesh(self, pts, tris, uvs, mat_name, weights, normals=None, ref_normals=None, smooth=True, tri_mats=None):
        pts = np.asarray(pts, dtype=np.float64)
        tris = np.asarray(tris, dtype=np.int32)
        uvs = np.asarray(uvs, dtype=np.float64)
        if len(pts) == 0 or len(tris) == 0:
            return
        tm_arr = None
        if tri_mats is not None:
            tm_arr = np.asarray([SLOT_IDX[m] if isinstance(m, str) else int(m) for m in tri_mats], dtype=np.int32)
        if ref_normals is not None:
            tris, keep = orient_triangles_outward(pts, tris, ref_normals)
            if tm_arr is not None:
                tm_arr = tm_arr[keep]
            if len(tris) == 0:
                return
        if normals is not None:
            nrms = unit(np.asarray(normals, dtype=np.float64))
        elif smooth:
            nrms = compute_vertex_normals(pts, tris)
        else:
            p_exp = pts[tris].reshape(-1, 3)
            uv_exp = uvs[tris].reshape(-1, 2)
            w_exp = [weights[int(vi)] for vi in tris.reshape(-1)]
            fn = unit(np.cross(pts[tris[:, 2]] - pts[tris[:, 0]], pts[tris[:, 1]] - pts[tris[:, 0]]))
            n_exp = np.repeat(fn, 3, axis=0)
            t_exp = np.arange(len(p_exp), dtype=np.int32).reshape(-1, 3)
            slot_id = SLOT_IDX[mat_name] if tm_arr is None else tm_arr
            self.parts.append((p_exp, t_exp, n_exp, uv_exp, slot_id, w_exp))
            return
        slot_id = SLOT_IDX[mat_name] if tm_arr is None else tm_arr
        self.parts.append((pts, tris, nrms, uvs, slot_id, weights))

    def add_thick_grid_plate(
        self,
        pts_grid,
        nrm_grid,
        thickness,
        uv_grid,
        mat_name,
        weight_fn,
        wrap_u=False,
        close_back=True,
        rim_mat=None,
        rim_edges=(),
        rim_radius=0.16,
        outer_mat_grid=None,
        back_mat_name=None,
        crease_u=(),
        crease_v=(),
        wall_mat_name=None,
    ):
        """Extrude a structured (Nu, Nv, 3) armor or robe plate inward along nrm_grid by thickness,
        with clean side walls, optional rolled antique-gold rim tubes, optional back material (e.g., ClaretSilk),
        optional per-vertex outer_mat_grid (Nu, Nv), and optional split-normal hard-surface crease indices
        (crease_u, crease_v) so forged plate ridges & stepped bevel frames snap crisply under lighting!"""
        P_out = np.asarray(pts_grid, dtype=np.float64)
        N_out = unit(np.asarray(nrm_grid, dtype=np.float64))
        UV = np.asarray(uv_grid, dtype=np.float64)
        Nu, Nv, _ = P_out.shape
        P_in = P_out - N_out * float(thickness)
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

        def make_tri_mats(nu, nv, tris_arr, mgrid):
            if mgrid is None:
                return None
            flat = np.asarray(mgrid).reshape(-1)
            # Assign per-QUAD uniform material (both triangles of each grid quad share one material!)
            # Eliminates diagonal sawtooth/zigzag boundaries along flute channels and stepped borders.
            out = []
            n_t = len(tris_arr)
            for qi in range(0, n_t, 2):
                t0 = tris_arr[qi]
                if qi + 1 < n_t:
                    t1 = tris_arr[qi + 1]
                    qverts = set(int(x) for x in t0) | set(int(x) for x in t1)
                    qvals = [flat[v] for v in qverts]
                    if all(v == "AT_BluedSteel" for v in qvals):
                        m_q = "AT_BluedSteel"
                    elif all(v == "AT_AntiqueGold" for v in qvals):
                        m_q = "AT_AntiqueGold"
                    elif "AT_BluedSteel" in qvals or "AT_AntiqueGold" in qvals:
                        m_q = next((v for v in qvals if v not in ("AT_BluedSteel", "AT_AntiqueGold")), flat[min(qverts)])
                    else:
                        m_q = flat[min(qverts)]
                    out.append(m_q)
                    out.append(m_q)
                else:
                    out.append(flat[int(t0[0])])
            return out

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
            mgrid_exp = np.concatenate([outer_mat_grid, outer_mat_grid[0:1]], axis=0) if outer_mat_grid is not None else None
            if crease_u or crease_v:
                u_cuts = sorted({0, Nu} | {int(c) for c in crease_u if 0 < int(c) < Nu})
                v_cuts = sorted({0, Nv - 1} | {int(c) for c in crease_v if 0 < int(c) < Nv - 1})
                N_out_exp = np.concatenate([N_out, N_out[0:1]], axis=0)
                for i0, i1 in zip(u_cuts[:-1], u_cuts[1:]):
                    for j0, j1 in zip(v_cuts[:-1], v_cuts[1:]):
                        p_sub = P_o_exp[i0:i1 + 1, j0:j1 + 1, :]
                        n_sub = N_out_exp[i0:i1 + 1, j0:j1 + 1, :]
                        uv_sub = UV_exp[i0:i1 + 1, j0:j1 + 1, :]
                        mg_sub = mgrid_exp[i0:i1 + 1, j0:j1 + 1] if mgrid_exp is not None else None
                        pts_s = p_sub.reshape(-1, 3)
                        nrm_s = n_sub.reshape(-1, 3)
                        uv_s = uv_sub.reshape(-1, 2)
                        ts_s, _ = orient_triangles_outward(pts_s, grid_tris(i1 - i0 + 1, j1 - j0 + 1, False), nrm_s)
                        tm_s = make_tri_mats(i1 - i0 + 1, j1 - j0 + 1, ts_s, mg_sub)
                        self.add_mesh(pts_s, ts_s, uv_s, mat_name, weight_fn(pts_s), ref_normals=nrm_s, smooth=True, tri_mats=tm_s)
            else:
                pts_o = P_o_exp.reshape(-1, 3)
                nrm_o = N_o_exp.reshape(-1, 3)
                uv_o = UV_exp.reshape(-1, 2)
                tris_o_raw = grid_tris(Nu + 1, Nv, False)
                tris_o, keep_o = orient_triangles_outward(pts_o, tris_o_raw, nrm_o)
                tm_o = make_tri_mats(Nu + 1, Nv, tris_o, mgrid_exp)
                w_o = weight_fn(pts_o)
                self.add_mesh(pts_o, tris_o, uv_o, mat_name, w_o, normals=nrm_o, smooth=True, tri_mats=tm_o)
            if close_back:
                P_i_exp = np.concatenate([P_in, P_in[0:1]], axis=0)
                pts_i = P_i_exp.reshape(-1, 3)
                nrm_i = (-N_o_exp).reshape(-1, 3)
                uv_i = UV_exp.reshape(-1, 2)
                tris_i_raw = grid_tris(Nu + 1, Nv, False)
                tris_i, _ = orient_triangles_outward(pts_i, tris_i_raw, nrm_i)
                self.add_mesh(pts_i, tris_i, uv_i, back_m, weight_fn(pts_i), normals=nrm_i, smooth=True)
        else:
            u_cuts = sorted({0, Nu - 1} | {int(c) for c in crease_u if 0 < int(c) < Nu - 1})
            v_cuts = sorted({0, Nv - 1} | {int(c) for c in crease_v if 0 < int(c) < Nv - 1})
            for i0, i1 in zip(u_cuts[:-1], u_cuts[1:]):
                for j0, j1 in zip(v_cuts[:-1], v_cuts[1:]):
                    p_sub = P_out[i0:i1 + 1, j0:j1 + 1, :]
                    n_sub = N_out[i0:i1 + 1, j0:j1 + 1, :]
                    uv_sub = UV[i0:i1 + 1, j0:j1 + 1, :]
                    mg_sub = outer_mat_grid[i0:i1 + 1, j0:j1 + 1] if outer_mat_grid is not None else None
                    pts_s = p_sub.reshape(-1, 3)
                    nrm_s = n_sub.reshape(-1, 3)
                    uv_s = uv_sub.reshape(-1, 2)
                    ts_s, _ = orient_triangles_outward(pts_s, grid_tris(i1 - i0 + 1, j1 - j0 + 1, False), nrm_s)
                    tm_s = make_tri_mats(i1 - i0 + 1, j1 - j0 + 1, ts_s, mg_sub)
                    self.add_mesh(pts_s, ts_s, uv_s, mat_name, weight_fn(pts_s), ref_normals=nrm_s, smooth=True, tri_mats=tm_s)
            if close_back:
                pts_i = P_in.reshape(-1, 3)
                nrm_i = (-N_out).reshape(-1, 3)
                uv_i = UV.reshape(-1, 2)
                tris_i_raw = grid_tris(Nu, Nv, False)
                tris_i, _ = orient_triangles_outward(pts_i, tris_i_raw, nrm_i)
                self.add_mesh(pts_i, tris_i, uv_i, back_m, weight_fn(pts_i), ref_normals=nrm_i, smooth=True)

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
            self.add_mesh(pts, np.asarray(ts, dtype=np.int32), uv, wall_m, weight_fn(pts), ref_normals=rn, smooth=False)

        t_v0 = unit(P_out[:, 0] - P_out[:, 1])
        add_wall(P_out[:, 0], P_in[:, 0], t_v0, closed=wrap_u)
        t_v1 = unit(P_out[:, -1] - P_out[:, -2])
        add_wall(P_out[:, -1], P_in[:, -1], t_v1, closed=wrap_u)
        if not wrap_u:
            t_u0 = unit(P_out[0, :] - P_out[1, :])
            add_wall(P_out[0, :], P_in[0, :], t_u0, closed=False)
            t_u1 = unit(P_out[-1, :] - P_out[-2, :])
            add_wall(P_out[-1, :], P_in[-1, :], t_u1, closed=False)

        if rim_mat and rim_edges:
            for edge in rim_edges:
                if edge == "v0":
                    curve, nref, closed = P_out[:, 0] - N_out[:, 0] * (thickness * 0.25), N_out[:, 0], wrap_u
                elif edge == "v1":
                    curve, nref, closed = P_out[:, -1] - N_out[:, -1] * (thickness * 0.25), N_out[:, -1], wrap_u
                elif edge == "u0":
                    curve, nref, closed = P_out[0, :] - N_out[0, :] * (thickness * 0.25), N_out[0, :], False
                elif edge == "u1":
                    curve, nref, closed = P_out[-1, :] - N_out[-1, :] * (thickness * 0.25), N_out[-1, :], False
                else:
                    continue
                self.add_tube(curve, rim_radius, rim_mat, weight_fn, n_sides=8, closed=closed, cap_ends=not closed, ref_up=nref)

    def add_tube(self, curve, radius, mat_name, weight_fn, n_sides=8, closed=False, cap_ends=True, ref_up=None):
        C = np.asarray(curve, dtype=np.float64)
        m = len(C)
        if m < 2:
            return
        if closed:
            T = unit(np.roll(C, -1, axis=0) - np.roll(C, 1, axis=0))
        else:
            T = np.zeros_like(C)
            T[1:-1] = C[2:] - C[:-2]
            T[0] = C[1] - C[0]
            T[-1] = C[-1] - C[-2]
            T = unit(T)
        if ref_up is not None:
            U = np.asarray(ref_up, dtype=np.float64)
            if U.ndim == 1:
                U = np.broadcast_to(U, C.shape).copy()
            U = U - T * (U * T).sum(axis=1, keepdims=True)
            bad = np.linalg.norm(U, axis=1) < 1e-4
            if np.any(bad):
                fb = np.where(np.abs(T[:, 2:3]) < 0.9, [0.0, 0.0, 1.0], [1.0, 0.0, 0.0])
                U[bad] = fb[bad] - T[bad] * (fb[bad] * T[bad]).sum(axis=1, keepdims=True)
            B1 = unit(U)
        else:
            B1 = np.zeros_like(C)
            fb = np.array([0.0, 0.0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            B1[0] = unit(fb - T[0] * np.dot(fb, T[0]))
            for i in range(1, m):
                v = B1[i - 1] - T[i] * np.dot(B1[i - 1], T[i])
                if np.linalg.norm(v) < 1e-5:
                    fb = np.array([0.0, 0.0, 1.0]) if abs(T[i, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
                    v = fb - T[i] * np.dot(fb, T[i])
                B1[i] = unit(v)
        B2 = unit(np.cross(T, B1))
        rad = np.full(m, float(radius), dtype=np.float64) if np.ndim(radius) == 0 else np.asarray(radius, dtype=np.float64)
        ang = np.linspace(0.0, 2.0 * np.pi, n_sides, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        nrms = ca[None, :, None] * B1[:, None, :] + sa[None, :, None] * B2[:, None, :]
        pts = C[:, None, :] + rad[:, None, None] * nrms
        arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        uu = np.broadcast_to((arc / 12.0)[:, None], (m, n_sides))
        vv = np.broadcast_to((ang / (2.0 * np.pi))[None, :], (m, n_sides))
        uvs = np.stack([uu, vv], axis=-1).reshape(-1, 2)
        ts = []
        end = m if closed else m - 1
        for i in range(end):
            i2 = (i + 1) % m
            for j in range(n_sides):
                j2 = (j + 1) % n_sides
                a, b, c, d = i * n_sides + j, i2 * n_sides + j, i2 * n_sides + j2, i * n_sides + j2
                ts.append([a, c, b])
                ts.append([a, d, c])
        pts_f = pts.reshape(-1, 3)
        nrm_f = unit(nrms.reshape(-1, 3))
        self.add_mesh(pts_f, np.asarray(ts, dtype=np.int32), uvs, mat_name, weight_fn(pts_f), ref_normals=nrm_f, smooth=True)
        if cap_ends and not closed:
            for idx, sign in ((0, -1.0), (m - 1, 1.0)):
                ring = pts[idx]
                c_pts = np.vstack([C[idx:idx + 1], ring])
                c_uv = np.zeros((n_sides + 1, 2))
                c_ts = [[0, 1 + j, 1 + (j + 1) % n_sides] for j in range(n_sides)]
                rn = np.broadcast_to(sign * T[idx], c_pts.shape).copy()
                self.add_mesh(c_pts, np.asarray(c_ts, dtype=np.int32), c_uv, mat_name, weight_fn(c_pts), ref_normals=rn, smooth=False)

    def add_rivet(self, center, normal, radius=0.20, height=0.13, mat_name="AT_AntiqueGold", weight_fn=None):
        c = np.asarray(center, dtype=np.float64)
        n = unit(normal)
        fb = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        b1 = unit(np.cross(n, fb))
        b2 = unit(np.cross(n, b1))
        ns = 8
        ang = np.linspace(0.0, 2.0 * np.pi, ns, endpoint=False)
        ring0 = c + radius * (np.cos(ang)[:, None] * b1 + np.sin(ang)[:, None] * b2) - 0.03 * n
        ring1 = c + (radius * 0.62) * (np.cos(ang)[:, None] * b1 + np.sin(ang)[:, None] * b2) + (height * 0.72) * n
        apex = (c + height * n)[None, :]
        pts = np.vstack([ring0, ring1, apex])
        nrm = unit(pts - (c - 0.1 * n))
        uvs = np.full((len(pts), 2), 0.5)
        ts = []
        apex_i = 2 * ns
        for j in range(ns):
            j2 = (j + 1) % ns
            ts.append([j, j2, ns + j2])
            ts.append([j, ns + j2, ns + j])
            ts.append([ns + j, ns + j2, apex_i])
        self.add_mesh(pts, np.asarray(ts, dtype=np.int32), uvs, mat_name, weight_fn(pts), ref_normals=nrm, smooth=True)

    def add_rect_buckle(self, center, normal, up_dir, width=1.65, height=2.05, bar_r=0.20, mat_name="AT_BluedSteel", pin_mat="AT_AntiqueGold", weight_fn=None):
        """Build a genuine 3D hollow rectangular forged buckle frame + tongue pin seated cleanly on a vertical/horizontal strap."""
        c = np.asarray(center, dtype=np.float64)
        n = unit(normal)
        u = np.asarray(up_dir, dtype=np.float64)
        u = unit(u - n * float(np.dot(u, n)))
        r = unit(np.cross(u, n))
        hw, hh = 0.5 * float(width), 0.5 * float(height)
        c0 = c - hw * r + hh * u
        c1 = c + hw * r + hh * u
        c2 = c + hw * r - hh * u
        c3 = c - hw * r - hh * u
        for pa, pb in ((c0, c1), (c1, c2), (c2, c3), (c3, c0)):
            self.add_tube(np.vstack([pa, pb]), bar_r, mat_name, weight_fn, n_sides=6, closed=False, cap_ends=True, ref_up=n)
        # Central horizontal roller bar & vertical pin
        self.add_tube(np.vstack([c - hw * r, c + hw * r]), bar_r * 0.85, mat_name, weight_fn, n_sides=6, closed=False, cap_ends=True, ref_up=n)
        self.add_tube(np.vstack([c + 0.08 * bar_r * n, c - hh * 0.92 * u + 0.35 * bar_r * n]), bar_r * 0.65, pin_mat, weight_fn, n_sides=6, closed=False, cap_ends=True, ref_up=n)

    def add_medallion_clasp(self, center, normal, radius=2.1, thickness=0.55, mat_name="AT_AntiqueGold", weight_fn=None):
        """Museum-grade sculpted circular hammered antique-gold Gothic seal-clasp (signature V3 right shoulder brooch):
        flush backing flange, beaded outer rope bezel, recessed chased ring, embossed 8-ray Gothic crest & center boss!"""
        c = np.asarray(center, dtype=np.float64)
        n = unit(normal)
        fb = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        b1 = unit(np.cross(n, fb))
        b2 = unit(np.cross(n, b1))
        ns = 32
        ang = np.linspace(0.0, 2.0 * np.pi, ns, endpoint=False)
        # 8-ray Gothic compass relief modulation inside the inner disc
        ray_mod = 0.5 + 0.5 * np.cos(8.0 * ang)
        radii_h = [
            (radius * 1.05, -0.18, 0.0),
            (radius * 1.02, thickness * 0.58, 0.0),
            (radius * 0.88, thickness * 0.84, 0.0),
            (radius * 0.74, thickness * 0.36, 0.0),
            (radius * 0.56, thickness * 0.62, thickness * 0.24),
            (radius * 0.34, thickness * 0.78, thickness * 0.16),
            (radius * 0.15, thickness * 1.02, 0.0),
        ]
        rings = []
        for r_v, h_v, r_amp in radii_h:
            hh = h_v + r_amp * ray_mod
            rings.append(c + r_v * (np.cos(ang)[:, None] * b1 + np.sin(ang)[:, None] * b2) + hh[:, None] * n)
        apex = (c + thickness * 1.08 * n)[None, :]
        pts = np.vstack(rings + [apex])
        nrm = unit(pts - (c - 1.6 * n))
        uvs = np.zeros((len(pts), 2))
        rel = pts - c
        uvs[:, 0] = 0.5 + (rel @ b1) / (2.4 * radius)
        uvs[:, 1] = 0.5 + (rel @ b2) / (2.4 * radius)
        ts = []
        n_r = len(rings)
        for ri in range(n_r - 1):
            for j in range(ns):
                j2 = (j + 1) % ns
                a, b, d, e = ri * ns + j, ri * ns + j2, (ri + 1) * ns + j2, (ri + 1) * ns + j
                ts.append([a, d, b])
                ts.append([a, e, d])
        apex_i = n_r * ns
        last_off = (n_r - 1) * ns
        for j in range(ns):
            j2 = (j + 1) % ns
            ts.append([last_off + j, apex_i, last_off + j2])
        self.add_mesh(pts, np.asarray(ts, dtype=np.int32), uvs, mat_name, weight_fn(pts), ref_normals=nrm, smooth=True)
        # Sculpted outer bezel torus ring + 16 hammered gold bezel studs (zero flat ring!)
        ring_pts = c + (radius * 0.96) * (np.cos(ang)[:, None] * b1 + np.sin(ang)[:, None] * b2) + (thickness * 0.62) * n
        self.add_tube(ring_pts, radius * 0.095, mat_name, weight_fn, n_sides=8, closed=True, ref_up=n)
        for bi in range(16):
            th_b = bi * (2.0 * np.pi / 16.0)
            bp = c + (radius * 0.94) * (math.cos(th_b) * b1 + math.sin(th_b) * b2) + (thickness * 0.72) * n
            self.add_rivet(bp, n, radius=radius * 0.085, height=thickness * 0.22, mat_name=mat_name, weight_fn=weight_fn)

    def add_strap_with_buckle(self, curve, normal_curve, width, thickness, weight_fn, buckle_at=0.5, strap_mat="AT_EbonyLeather", buckle_mat="AT_AntiqueGold", closed=False):
        C = np.asarray(curve, dtype=np.float64)
        N = unit(np.asarray(normal_curve, dtype=np.float64))
        m = len(C)
        if m < 2:
            return
        if closed:
            T = unit(np.roll(C, -1, axis=0) - np.roll(C, 1, axis=0))
        else:
            T = np.zeros_like(C)
            T[1:-1] = C[2:] - C[:-2]
            T[0] = C[1] - C[0]
            T[-1] = C[-1] - C[-2]
            T = unit(T)
        S = unit(np.cross(N, T))
        hw = width * 0.5
        p_out_l = C + N * thickness - S * hw
        p_out_r = C + N * thickness + S * hw
        outer_grid = np.stack([p_out_l, p_out_r], axis=1)
        nrm_grid = np.stack([N, N], axis=1)
        arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        uv_grid = np.stack([
            np.c_[arc / 14.0, np.zeros(m)],
            np.c_[arc / 14.0, np.full(m, width / 14.0)],
        ], axis=1)
        self.add_thick_grid_plate(outer_grid, nrm_grid, thickness, uv_grid, strap_mat, weight_fn, wrap_u=closed, close_back=True)

        if buckle_at is not None:
            bi = int(np.clip(round(buckle_at * (m - 1)), 0, m - 1))
            bc = C[bi] + N[bi] * (thickness + 0.14)
            bt, bs, bn = T[bi], S[bi], N[bi]
            bl = width * 0.58
            bw = width * 0.64
            loop = np.array([
                bc - bt * bl - bs * bw,
                bc + bt * bl - bs * bw,
                bc + bt * bl + bs * bw,
                bc - bt * bl + bs * bw,
            ])
            pts_loop = []
            for k in range(4):
                a, b = loop[k], loop[(k + 1) % 4]
                pts_loop.append(a * 0.88 + b * 0.12)
                pts_loop.append(a * 0.12 + b * 0.88)
            self.add_tube(np.asarray(pts_loop), 0.15, buckle_mat, weight_fn, n_sides=6, closed=True, ref_up=bn)
            self.add_tube(np.array([bc - bt * bl, bc + bt * bl * 0.85]), 0.10, buckle_mat, weight_fn, n_sides=6, closed=False, ref_up=bn)

    def build(self, bones, skeleton, source_tag, extra=None):
        all_p, all_t, all_n, all_uv, all_tm, all_w = [], [], [], [], [], []
        v_off = 0
        for p, t, n, uv, slot_id, w in self.parts:
            all_p.append(p)
            all_t.append(t + v_off)
            all_n.append(n)
            all_uv.append(uv)
            if np.ndim(slot_id) == 0:
                all_tm.append(np.full(len(t), int(slot_id), dtype=np.int32))
            else:
                all_tm.append(np.asarray(slot_id, dtype=np.int32))
            all_w.extend(w)
            v_off += len(p)

        pts = np.vstack(all_p)
        tris = np.vstack(all_t)
        nrms = np.vstack(all_n)
        uvs = np.vstack(all_uv)
        tm = np.concatenate(all_tm)

        used_ids = sorted(set(int(x) for x in tm))
        remap = {old: new for new, old in enumerate(used_ids)}
        tm_compact = [remap[int(x)] for x in tm]
        slots = [SLOTS[i] for i in used_ids]
        mats = [MATERIALS[i] for i in used_ids]

        out = {
            "source": source_tag,
            "skeleton": skeleton,
            "bones": bones,
            "positions": np.round(pts, 5).tolist(),
            "triangles": tris.tolist(),
            "normals": np.round(nrms, 5).tolist(),
            "uv": np.round(uvs, 5).tolist(),
            "weights": all_w,
            "material_slots": slots,
            "materials": mats,
            "triangle_materials": tm_compact,
        }
        if extra:
            out.update(extra)
        return out


def save_json(path, data, gz=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if gz:
        raw = gzip.compress(raw, compresslevel=4, mtime=0)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)
