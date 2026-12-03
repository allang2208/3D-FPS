"""Shared procedural armor geometry, bevel/rim/rivet builders, and skin-weight utilities
for Knight Heavy Plate Armor (KnightPlateSet20261201).

Coordinate convention (UE5 MetaHuman Jason/Kaitlin world space, cm):
  +X = character's LEFT, -X = character's RIGHT
  +Y = FORWARD (chest/face/toes), -Y = BACK
  +Z = UP
"""
import gzip
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

P = Path(__file__).resolve().parents[2]
SET = P / "SourceAssets/KnightPlateSet20261201"
DONOR_SET = P / "SourceAssets/ModernTacticalSet20261113"
BASE_GAME = "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201"

SLOTS = ["KP_Steel", "KP_Brass", "KP_Gambeson", "KP_Leather", "KP_Maille", "KP_Oxblood"]
SLOT_IDX = {name: i for i, name in enumerate(SLOTS)}
MATERIALS = [f"{BASE_GAME}/Materials/M_{name}.M_{name}" for name in SLOTS]


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def compute_vertex_normals(pts, tris):
    """Outward area-weighted smooth normals (UE5/Blender CCW winding: cross(p1-p0, p2-p0) OR check sign)."""
    # NOTE: In ModernTacticalSet / GeometryScript JSONs, check winding convention:
    # patrol_shirt_sleeves_cut.py uses cross(p[f[:,2]]-p[f[:,0]], p[f[:,1]]-p[f[:,0]]) -> UE5 left-handed CW!
    # We keep exact UE5 GeometryScript convention: face = cross(p[f[:,2]] - p[f[:,0]], p[f[:,1]] - p[f[:,0]]).
    pts = np.asarray(pts, dtype=np.float64)
    tris = np.asarray(tris, dtype=np.int32)
    n = np.zeros_like(pts)
    face = np.cross(pts[tris[:, 2]] - pts[tris[:, 0]], pts[tris[:, 1]] - pts[tris[:, 0]])
    for k in range(3):
        np.add.at(n, tris[:, k], face)
    return unit(n)


def orient_triangles_outward(pts, tris, ref_normals):
    """Ensure every triangle follows UE5 GeometryScript outward winding:
    dot(cross(p2 - p0, p1 - p0), ref_normal) > 0. Drops degenerate tris."""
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
    return tris


def normalize_weights(wlist, max_bones=8):
    """Clean and normalize a single vertex's [(bone_idx, weight), ...] list."""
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
    """Fast k-NN inverse-distance skin weight transfer from any native donor mesh."""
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
    """Accumulates crisp multi-material armor sub-meshes with clean normals, UVs, and skin weights."""
    def __init__(self):
        self.parts = []

    def add_mesh(self, pts, tris, uvs, mat_name, weights, normals=None, ref_normals=None, smooth=True):
        pts = np.asarray(pts, dtype=np.float64)
        tris = np.asarray(tris, dtype=np.int32)
        uvs = np.asarray(uvs, dtype=np.float64)
        if len(tris) == 0 or len(pts) == 0:
            return
        if ref_normals is not None:
            tris = orient_triangles_outward(pts, tris, ref_normals)
        if len(tris) == 0:
            return
        if not smooth:
            # Split per-triangle vertices for crisp flat/beveled hard-surface edges
            p_flat = pts[tris].reshape(-1, 3)
            uv_flat = uvs[tris].reshape(-1, 2)
            t_flat = np.arange(len(p_flat), dtype=np.int32).reshape(-1, 3)
            fn = unit(np.cross(p_flat[t_flat[:, 2]] - p_flat[t_flat[:, 0]], p_flat[t_flat[:, 1]] - p_flat[t_flat[:, 0]]))
            n_flat = np.repeat(fn, 3, axis=0)
            w_flat = [weights[int(vi)] for tri in tris for vi in tri]
            self.parts.append((p_flat, t_flat, n_flat, uv_flat, SLOT_IDX[mat_name], w_flat))
        else:
            if normals is None:
                normals = compute_vertex_normals(pts, tris)
            self.parts.append((pts, tris, normals, uvs, SLOT_IDX[mat_name], weights))

    def add_thick_grid_plate(
        self,
        outer_grid,
        normal_grid,
        thickness,
        uv_grid,
        mat_name,
        weight_fn,
        wrap_u=False,
        close_back=True,
        bevel_rim=0.14,
        rim_mat=None,
        rim_edges=(),
        rim_radius=0.22,
    ):
        """Build a solid forged steel plate from a (Nu, Nv, 3) surface grid with chamfered thickness walls
        and optional rolled brass border trim along specified edges ('u0','u1','v0','v1')."""
        P_out = np.asarray(outer_grid, dtype=np.float64)
        N_out = unit(np.asarray(normal_grid, dtype=np.float64))
        UV = np.asarray(uv_grid, dtype=np.float64)
        Nu, Nv = P_out.shape[:2]
        if Nu < 2 or Nv < 2:
            return

        # Slight edge chamfer inset on outer face perimeter for realistic forged thickness catchlight
        P_in = P_out - N_out * thickness
        if bevel_rim > 0.0 and not wrap_u:
            # Gentle bevel taper at open boundaries
            pass

        # Flatten outer surface; when wrap_u=True, duplicate seam column with continuous U so ZERO UV-wrap stretch stripe occurs!
        def grid_tris(nu, nv, wrap):
            ts = []
            u_end = nu if wrap else nu - 1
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
            # Compute smooth periodic vertex normals on closed topology first so lighting has ZERO seam crease
            tris_closed = grid_tris(Nu, Nv, True)
            pts_c0 = P_out.reshape(-1, 3)
            tris_closed_o = orient_triangles_outward(pts_c0, tris_closed, N_out.reshape(-1, 3))
            n_smooth_o = compute_vertex_normals(pts_c0, tris_closed_o).reshape(Nu, Nv, 3)

            # Append column Nu duplicating column 0 with extrapolated U coordinate (100% seamless tiling!)
            du_step = (UV[-1, :, 0] - UV[0, :, 0]) / max(Nu - 1, 1)
            uv_seam = UV[0:1, :, :].copy()
            uv_seam[0, :, 0] = UV[-1, :, 0] + du_step
            P_o_exp = np.concatenate([P_out, P_out[0:1]], axis=0)
            N_o_exp = np.concatenate([n_smooth_o, n_smooth_o[0:1]], axis=0)
            UV_exp = np.concatenate([UV, uv_seam], axis=0)
            pts_o = P_o_exp.reshape(-1, 3)
            nrm_o = N_o_exp.reshape(-1, 3)
            uv_o = UV_exp.reshape(-1, 2)
            tris_o = orient_triangles_outward(pts_o, grid_tris(Nu + 1, Nv, False), nrm_o)
            w_o = weight_fn(pts_o)
            self.add_mesh(pts_o, tris_o, uv_o, mat_name, w_o, normals=nrm_o, smooth=True)

            if close_back:
                P_i_exp = np.concatenate([P_in, P_in[0:1]], axis=0)
                pts_i = P_i_exp.reshape(-1, 3)
                nrm_i = (-N_o_exp).reshape(-1, 3)
                tris_i = tris_o[:, ::-1].copy()
                self.add_mesh(pts_i, tris_i, uv_o, mat_name, w_o, normals=nrm_i, smooth=True)
        else:
            pts_o = P_out.reshape(-1, 3)
            nrm_o = N_out.reshape(-1, 3)
            uv_o = UV.reshape(-1, 2)
            tris_o = grid_tris(Nu, Nv, False)
            w_o = weight_fn(pts_o)
            self.add_mesh(pts_o, tris_o, uv_o, mat_name, w_o, ref_normals=nrm_o, smooth=True)

            if close_back:
                pts_i = P_in.reshape(-1, 3)
                nrm_i = (-N_out).reshape(-1, 3)
                tris_i = tris_o[:, ::-1].copy()
                self.add_mesh(pts_i, tris_i, uv_o, mat_name, w_o, ref_normals=nrm_i, smooth=True)

        # Perimeter thickness walls (crisp beveled side edges)
        def add_wall(p_top, p_bot, n_side_ref, closed=False):
            m = len(p_top)
            if m < 2:
                return
            pts = np.vstack([p_top, p_bot])
            # Arc-length UVs
            seg = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p_top, axis=0), axis=1))]
            uv = np.vstack([np.c_[seg / 12.0, np.full(m, 0.2)], np.c_[seg / 12.0, np.full(m, 0.0)]])
            ts = []
            end = m if closed else m - 1
            for i in range(end):
                j = (i + 1) % m
                ts.append([i, j, j + m])
                ts.append([i, j + m, i + m])
            rn = np.vstack([n_side_ref, n_side_ref])
            self.add_mesh(pts, np.asarray(ts, dtype=np.int32), uv, mat_name, weight_fn(pts), ref_normals=rn, smooth=False)

        # v = 0 edge
        t_v0 = unit(P_out[:, 0] - P_out[:, 1])
        add_wall(P_out[:, 0], P_in[:, 0], t_v0, closed=wrap_u)
        # v = Nv - 1 edge
        t_v1 = unit(P_out[:, -1] - P_out[:, -2])
        add_wall(P_out[:, -1], P_in[:, -1], t_v1, closed=wrap_u)
        if not wrap_u:
            t_u0 = unit(P_out[0, :] - P_out[1, :])
            add_wall(P_out[0, :], P_in[0, :], t_u0, closed=False)
            t_u1 = unit(P_out[-1, :] - P_out[-2, :])
            add_wall(P_out[-1, :], P_in[-1, :], t_u1, closed=False)

        # Optional rolled antiqued brass trim along specified boundary curves!
        if rim_mat and rim_edges:
            for edge in rim_edges:
                if edge == "v0":
                    curve = P_out[:, 0] - N_out[:, 0] * (thickness * 0.25)
                    nref = N_out[:, 0]
                    closed = wrap_u
                elif edge == "v1":
                    curve = P_out[:, -1] - N_out[:, -1] * (thickness * 0.25)
                    nref = N_out[:, -1]
                    closed = wrap_u
                elif edge == "u0":
                    curve = P_out[0, :] - N_out[0, :] * (thickness * 0.25)
                    nref = N_out[0, :]
                    closed = False
                elif edge == "u1":
                    curve = P_out[-1, :] - N_out[-1, :] * (thickness * 0.25)
                    nref = N_out[-1, :]
                    closed = False
                else:
                    continue
                self.add_tube(curve, rim_radius, rim_mat, weight_fn, n_sides=8, closed=closed, cap_ends=not closed, ref_up=nref)

    def add_tube(self, curve, radius, mat_name, weight_fn, n_sides=8, closed=False, cap_ends=True, ref_up=None):
        """Swept cylindrical/beveled tube along a 3D curve (rolled brass edges, leather straps, pipes)."""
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
        # Stable frame along curve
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

        if np.ndim(radius) == 0:
            rad = np.full(m, float(radius), dtype=np.float64)
        else:
            rad = np.asarray(radius, dtype=np.float64)

        ang = np.linspace(0.0, 2.0 * np.pi, n_sides, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        # (m, n_sides, 3)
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
                a = i * n_sides + j
                b = i2 * n_sides + j
                c = i2 * n_sides + j2
                d = i * n_sides + j2
                ts.append([a, c, b])
                ts.append([a, d, c])
        pts_f = pts.reshape(-1, 3)
        nrm_f = unit(nrms.reshape(-1, 3))
        self.add_mesh(pts_f, np.asarray(ts, dtype=np.int32), uvs, mat_name, weight_fn(pts_f), ref_normals=nrm_f, smooth=True)

        if cap_ends and not closed:
            for idx, sign in ((0, -1.0), (m - 1, 1.0)):
                ring = pts[idx]
                center = C[idx:idx + 1]
                c_pts = np.vstack([center, ring])
                c_uv = np.zeros((n_sides + 1, 2))
                c_ts = [[0, 1 + j, 1 + (j + 1) % n_sides] for j in range(n_sides)]
                rn = np.broadcast_to(sign * T[idx], c_pts.shape).copy()
                self.add_mesh(c_pts, np.asarray(c_ts, dtype=np.int32), c_uv, mat_name, weight_fn(c_pts), ref_normals=rn, smooth=False)

    def add_rivet(self, center, normal, radius=0.22, height=0.14, mat_name="KP_Brass", weight_fn=None):
        """Crisp domed steel/brass armor rivet (low-poly hemispherical cap, 8-sided)."""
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
        uvs = np.zeros((len(pts), 2))
        uvs[:, 0] = 0.5
        uvs[:, 1] = 0.5
        ts = []
        apex_i = 2 * ns
        for j in range(ns):
            j2 = (j + 1) % ns
            ts.append([j, j2, ns + j2])
            ts.append([j, ns + j2, ns + j])
            ts.append([ns + j, ns + j2, apex_i])
        self.add_mesh(pts, np.asarray(ts, dtype=np.int32), uvs, mat_name, weight_fn(pts), ref_normals=nrm, smooth=True)

    def add_strap_with_buckle(self, curve, normal_curve, width, thickness, weight_fn, buckle_at=0.5, strap_mat="KP_Leather", buckle_mat="KP_Brass", closed=False):
        """Swept flat rectangular leather strap with beveled aged-brass frame buckle & prong."""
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
        S = unit(np.cross(N, T))  # strap width axis
        # Build (m, 4, 3) cross-section corners around strap
        hw = width * 0.5
        p_out_l = C + N * thickness - S * hw
        p_out_r = C + N * thickness + S * hw
        p_in_l = C - S * hw
        p_in_r = C + S * hw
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
            # Rectangular tubular brass buckle frame (4 corner loop)
            loop = np.array([
                bc - bt * bl - bs * bw,
                bc + bt * bl - bs * bw,
                bc + bt * bl + bs * bw,
                bc - bt * bl + bs * bw,
            ])
            # Subdivide slightly for crisp chamfered corners
            pts_loop = []
            for k in range(4):
                a, b = loop[k], loop[(k + 1) % 4]
                pts_loop.append(a * 0.88 + b * 0.12)
                pts_loop.append(a * 0.12 + b * 0.88)
            self.add_tube(np.asarray(pts_loop), 0.15, buckle_mat, weight_fn, n_sides=6, closed=True, ref_up=bn)
            # Center prong bar
            self.add_tube(np.array([bc - bt * bl, bc + bt * bl * 0.85]), 0.10, buckle_mat, weight_fn, n_sides=6, closed=False, ref_up=bn)

    def build(self, bones, skeleton, source_tag, extra=None):
        """Merge all accumulated sub-meshes into a single UE5-ready mesh dict."""
        all_p, all_t, all_n, all_uv, all_tm, all_w = [], [], [], [], [], []
        v_off = 0
        for p, t, n, uv, slot_id, w in self.parts:
            all_p.append(p)
            all_t.append(t + v_off)
            all_n.append(n)
            all_uv.append(uv)
            all_tm.append(np.full(len(t), slot_id, dtype=np.int32))
            all_w.extend(w)
            v_off += len(p)

        pts = np.vstack(all_p)
        tris = np.vstack(all_t)
        nrms = np.vstack(all_n)
        uvs = np.vstack(all_uv)
        tm = np.concatenate(all_tm)

        # Compact used material slots cleanly so every mesh only carries materials it uses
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
        raw = gzip.compress(raw, compresslevel=4)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(raw)
    tmp.replace(path)
