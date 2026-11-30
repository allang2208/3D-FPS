"""Tailor the Male Elf Apprentice Outfit (Same-Palette Deep-Plum Short Robe + Unbleached Flax Linen
Under-Shirt + Charcoal Trousers + Cross-Body Leather Baldric + Spell Satchel & Scrolls) onto the
exact 163.5 cm Warehouse Keeper teen male body (342 bones).

Run via system Python (uses numba, scipy, skimage):
  python D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/author_elf_apprentice_outfit.py

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Apprentice/Assembly/outfit.json
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from numba import njit
from scipy.ndimage import binary_closing, distance_transform_edt, gaussian_filter, gaussian_filter1d
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

PROJECT = Path("D:/FPS3D/FPSGAME")
sys.path.insert(0, str(PROJECT / "Tools/WorldGeneration/VillageWarehouse"))
import teen_male_shape as tms  # noqa: E402

R2_DIR = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs"
SMITH_IN = PROJECT / "SourceAssets/VillageBlacksmithNPC20261118/BodyOutfit/Inputs"
KEEPER_BODY_R1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageWarehouse/Keeper/BodyR1")
APPR_ASM = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Apprentice/Assembly")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def smoothstep(lo: float, hi: float, x: np.ndarray | float) -> np.ndarray | float:
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-10)


def rot_axis_angle(axis: np.ndarray, deg: float) -> np.ndarray:
    u = unit(axis)
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    x, y, z = u
    return np.array(
        [
            [c + x * x * (1.0 - c), x * y * (1.0 - c) - z * s, x * z * (1.0 - c) + y * s],
            [y * x * (1.0 - c) + z * s, c + y * y * (1.0 - c), y * z * (1.0 - c) - x * s],
            [z * x * (1.0 - c) - y * s, z * y * (1.0 - c) + x * s, c + z * z * (1.0 - c)],
        ],
        dtype=np.float64,
    )


def row_normals(p: np.ndarray, tri: np.ndarray) -> np.ndarray:
    s = np.zeros_like(p)
    q = p[tri]
    fn = np.cross(q[:, 2] - q[:, 0], q[:, 1] - q[:, 0])
    for k in (0, 1, 2):
        np.add.at(s, tri[:, k], fn)
    return unit(s)


def clip_mesh(p: np.ndarray, tri: np.ndarray, fn) -> tuple[np.ndarray, np.ndarray]:
    dist = np.asarray(fn(p), dtype=np.float64)
    idx = dist >= 0.0
    old = np.flatnonzero(idx)
    ids = np.full(len(p), -1, dtype=np.int64)
    ids[old] = np.arange(len(old), dtype=np.int64)
    v = list(p[old])
    out = list(ids[tri[idx[tri].all(axis=1)]])
    lut: dict[tuple[int, int], int] = {}
    partial = tri[idx[tri].any(axis=1) & (~idx[tri].all(axis=1))]
    for face in partial:
        poly = []
        for i, j in zip(face, np.roll(face, -1)):
            ii, jj = int(i), int(j)
            if idx[ii]:
                poly.append(int(ids[ii]))
            if idx[ii] != idx[jj]:
                key = (min(ii, jj), max(ii, jj))
                if key not in lut:
                    denom = dist[ii] - dist[jj]
                    fac = 0.5 if abs(denom) < 1e-12 else float(dist[ii] / denom)
                    lut[key] = len(v)
                    v.append(p[ii] + (p[jj] - p[ii]) * fac)
                poly.append(lut[key])
        for k in range(1, len(poly) - 1):
            out.append([poly[0], poly[k], poly[k + 1]])
    return np.asarray(v, dtype=np.float64), np.asarray(out, dtype=np.int64)


def largest_component(p: np.ndarray, tri: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if len(tri) == 0:
        return p, tri
    edges = np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    n_v = len(p)
    adj = csr_matrix((np.ones(len(edges) * 2), (np.r_[edges[:, 0], edges[:, 1]], np.r_[edges[:, 1], edges[:, 0]])), shape=(n_v, n_v))
    _, labels = connected_components(adj, directed=False)
    tri_labels = labels[tri[:, 0]]
    vals, counts = np.unique(tri_labels, return_counts=True)
    kept_tris = tri[tri_labels == vals[int(np.argmax(counts))]]
    used, inv = np.unique(kept_tris, return_inverse=True)
    return p[used], inv.reshape(-1, 3)


def taubin_smooth_mesh(p: np.ndarray, tri: np.ndarray, active_mask: np.ndarray, passes: int = 3, lam: float = 0.36, mu: float = -0.34) -> np.ndarray:
    pts = p.copy()
    adj: list[list[int]] = [[] for _ in range(len(pts))]
    for a, b, c in tri:
        ia, ib, ic = int(a), int(b), int(c)
        adj[ia].extend((ib, ic))
        adj[ib].extend((ia, ic))
        adj[ic].extend((ia, ib))
    adj = [list(set(nb)) for nb in adj]
    act_ids = np.flatnonzero(active_mask)
    for _ in range(passes):
        for fac in (lam, mu):
            nxt = pts.copy()
            for vi in act_ids:
                nbs = adj[int(vi)]
                if nbs:
                    nxt[vi] = pts[vi] + fac * (pts[nbs].mean(axis=0) - pts[vi])
            pts = nxt
    return pts


def boundary_loops(p: np.ndarray, tri: np.ndarray, min_len: int = 8) -> list[np.ndarray]:
    edge = np.sort(np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    edges, counts = np.unique(edge, axis=0, return_counts=True)
    edges = edges[counts == 1]
    adj: dict[int, list[int]] = {}
    for i, j in edges:
        ii, jj = int(i), int(j)
        adj.setdefault(ii, []).append(jj)
        adj.setdefault(jj, []).append(ii)
    seen: set[int] = set()
    loops: list[np.ndarray] = []
    for start in adj:
        if start in seen:
            continue
        loop = []
        cur = start
        while cur not in seen:
            seen.add(cur)
            loop.append(cur)
            fresh = [k for k in adj[cur] if k not in seen]
            if not fresh:
                break
            cur = fresh[0]
        if len(loop) >= min_len:
            loops.append(np.asarray(loop, dtype=np.int64))
    return loops


@njit
def depth_raster(tris: np.ndarray, nx: int, nz: int) -> tuple[np.ndarray, np.ndarray]:
    low = np.full((nx, nz), np.inf)
    high = np.full((nx, nz), -np.inf)
    for idx in range(len(tris)):
        v = tris[idx]
        a0, a1, a2 = v[0, 0], v[0, 1], v[0, 2]
        b0, b1, b2 = v[1, 0], v[1, 1], v[1, 2]
        c0, c1, c2 = v[2, 0], v[2, 1], v[2, 2]
        x1, z1 = b0 - a0, b2 - a2
        x2, z2 = c0 - a0, c2 - a2
        den = x1 * z2 - z1 * x2
        if abs(den) < 1e-9:
            continue
        i0 = max(0, int(np.ceil(min(a0, b0, c0))))
        i1 = min(nx - 1, int(np.floor(max(a0, b0, c0))))
        k0 = max(0, int(np.ceil(min(a2, b2, c2))))
        k1 = min(nz - 1, int(np.floor(max(a2, b2, c2))))
        for i in range(i0, i1 + 1):
            for k in range(k0, k1 + 1):
                u = ((i - a0) * z2 - (k - a2) * x2) / den
                r = (x1 * (k - a2) - z1 * (i - a0)) / den
                if u < -1e-5 or r < -1e-5 or u + r > 1.00001:
                    continue
                y = a1 + u * (b1 - a1) + r * (c1 - a1)
                if y < low[i, k]:
                    low[i, k] = y
                if y > high[i, k]:
                    high[i, k] = y
    return low, high


class WeightBinder:
    def __init__(self, p: np.ndarray, weights: list):
        self.tree = cKDTree(p)
        self.w = weights

    def __call__(self, points: np.ndarray):
        pts = np.asarray(points, dtype=np.float64)
        single = pts.ndim == 1
        if single:
            pts = pts[None, :]
        ds, ids = self.tree.query(pts, k=4)
        fac = 1.0 / np.maximum(0.06, ds) ** 2
        fac /= np.sum(fac, axis=1, keepdims=True)
        res = []
        for ii, ff in zip(ids, fac):
            row: dict[int, float] = {}
            for vid, wf in zip(ii, ff):
                for j, w in self.w[int(vid)]:
                    jj = int(j)
                    row[jj] = row.get(jj, 0.0) + float(w) * float(wf)
            top = sorted(row.items(), key=lambda kv: -kv[1])[:8]
            s = sum(a for _, a in top)
            res.append([[int(j), round(float(w / s), 7)] for j, w in top if w / s > 1e-6] if s > 1e-9 else [[0, 1.0]])
        return res[0] if single else res


class SurfaceSampler:
    def __init__(self, pts: np.ndarray, tris: np.ndarray, vert_norms: np.ndarray | None = None):
        self.pts = np.asarray(pts, dtype=np.float64)
        self.tris = np.asarray(tris, dtype=np.int64)
        self.cloud = self.pts[self.tris]
        self.vnorms = row_normals(self.pts, self.tris) if vert_norms is None else np.asarray(vert_norms, dtype=np.float64)
        self.tri_xz = self.cloud[:, :, [0, 2]]
        self.xz_tree = cKDTree(self.tri_xz.mean(axis=1))

    def sample_xz(self, x: float, z: float, mode: str = "front", offset: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
        k_q = min(280, len(self.tris))
        ids = self.xz_tree.query([x, z], k=k_q)[1]
        t = self.tri_xz[ids]
        e = t[:, 1] - t[:, 0]
        f = t[:, 2] - t[:, 0]
        q = np.array([x, z], dtype=np.float64) - t[:, 0]
        den = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
        den[np.abs(den) < 1e-9] = np.nan
        u = (q[:, 0] * f[:, 1] - q[:, 1] * f[:, 0]) / den
        v = (e[:, 0] * q[:, 1] - e[:, 1] * q[:, 0]) / den
        ok = (u >= -0.005) & (v >= -0.005) & (u + v <= 1.005)
        if np.any(ok):
            cand = np.flatnonzero(ok)
            w0 = 1.0 - u[cand] - v[cand]
            y_vals = (
                w0 * self.cloud[ids[cand], 0, 1]
                + u[cand] * self.cloud[ids[cand], 1, 1]
                + v[cand] * self.cloud[ids[cand], 2, 1]
            )
            best_k = cand[int(np.argmax(y_vals) if mode == "front" else np.argmin(y_vals))]
            tri_id = int(ids[best_k])
            bary = np.clip(np.array([1.0 - u[best_k] - v[best_k], u[best_k], v[best_k]], dtype=np.float64), 0.0, 1.0)
            bary /= bary.sum()
            pt = bary @ self.cloud[tri_id]
            nm = unit(bary @ self.vnorms[self.tris[tri_id]])
            return pt + nm * offset, nm
        side_pts = self.pts[self.pts[:, 1] > 0.0] if mode == "front" else self.pts[self.pts[:, 1] < 0.0]
        side_nrms = self.vnorms[self.pts[:, 1] > 0.0] if mode == "front" else self.vnorms[self.pts[:, 1] < 0.0]
        vi = int(np.argmin((side_pts[:, 0] - x) ** 2 + (side_pts[:, 2] - z) ** 2))
        pt = np.array([x, side_pts[vi, 1], z], dtype=np.float64)
        nm = unit(side_nrms[vi])
        return pt + nm * offset, nm


def unroll_cylindrical(angle: np.ndarray, rr: float, vertical: np.ndarray) -> np.ndarray:
    a = angle.copy()
    wraps = np.ptp(a, axis=1) > math.pi
    a[wraps] = np.where(a[wraps] < 0.0, a[wraps] + math.tau, a[wraps])
    return np.stack([a * rr, vertical], axis=-1)


def main() -> None:
    t0 = time.time()
    APPR_ASM.mkdir(parents=True, exist_ok=True)
    orig_body = read_json(R2_DIR / "body_source.json")
    teen_pos = np.asarray(read_json(KEEPER_BODY_R1 / "teen_body_positions.json"), dtype=np.float64)
    teen_bones = read_json(KEEPER_BODY_R1 / "teen_bones.json")
    orig_pos = np.asarray(orig_body["positions"], dtype=np.float64)

    bone_names = [b["name"] for b in teen_bones]
    native_idx = {b["name"]: b["index"] for b in teen_bones}
    tbone_pos = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in teen_bones}
    b_map = {b["name"]: b for b in teen_bones}

    old_tree = cKDTree(orig_pos)
    new_tree = cKDTree(teen_pos)

    slots = ["Linen", "Robe", "Trim", "Trousers", "Leather", "Boot", "Sole", "Brass", "Scroll", "Thread"]
    ps: list[list[float]] = []
    tris: list[list[int]] = []
    uvs: list[list[list[float]]] = []
    mids: list[int] = []
    ns: list[list[list[float]]] = []
    weights: list[list[list[float | int]]] = []
    parts: dict[str, list[int]] = {}

    def start_part(name: str) -> None:
        parts[name] = [len(ps), len(tris)]

    def close_part(name: str) -> None:
        parts[name] += [len(ps), len(tris)]

    def mix_weights(pairs) -> list[list[float | int]]:
        dw: dict[int, float] = {}
        for row, k in pairs:
            for i, w in row:
                dw[int(i)] = dw.get(int(i), 0.0) + float(k) * float(w)
        top = sorted(dw.items(), key=lambda x: -x[1])[:8]
        s = sum(w for _, w in top)
        if s <= 1e-9:
            return [[native_idx["pelvis"], 1.0]]
        return [[i, round(w / s, 7)] for i, w in top]

    def body_bind(pos: np.ndarray) -> list[list[float | int]]:
        ds, idx = new_tree.query(pos, k=4)
        fac = 1.0 / (ds + 0.08) ** 2
        fac /= fac.sum()
        return mix_weights([(orig_body["weights"][int(j)], w) for j, w in zip(idx, fac)])

    def add_vert(pos: np.ndarray, w=None) -> int:
        ps.append(np.round(pos, 5).tolist())
        weights.append(body_bind(pos) if w is None else w)
        return len(ps) - 1

    def add_face(ids: list[int], tex: list[list[float]], slot: str, norm=None) -> None:
        orders = [[0, 1, 2]] if len(ids) == 3 else [[0, 1, 2], [0, 2, 3]]
        mid_id = slots.index(slot)
        for order in orders:
            v = [int(ids[i]) for i in order]
            tris.append(v)
            uvs.append([tex[i] for i in order])
            mids.append(mid_id)
            if norm is None:
                aa, bb, cc = np.array([ps[i] for i in v])
                n = np.cross(cc - aa, bb - aa)
                n /= max(float(np.linalg.norm(n)), 1e-9)
                ns.append([np.round(n, 5).tolist()] * 3)
            else:
                ns.append([norm[i] for i in order])

    def emit_indexed_part(name: str, part_pos: np.ndarray, part_tris: np.ndarray, part_uv_loops: np.ndarray, part_norms_v: np.ndarray, slot: str, part_weights: list) -> None:
        start_part(name)
        first = len(ps)
        for xyz, w_row in zip(part_pos, part_weights):
            ps.append(np.round(xyz, 5).tolist())
            weights.append(w_row)
        uv_arr = np.asarray(part_uv_loops, dtype=np.float64)
        if uv_arr.ndim == 2:
            uv_arr = uv_arr[part_tris]
        mid_id = slots.index(slot)
        for ti, tri in enumerate(part_tris):
            v0, v1, v2 = int(tri[0]), int(tri[1]), int(tri[2])
            tris.append([first + v0, first + v1, first + v2])
            uvs.append(np.round(uv_arr[ti], 6).tolist())
            mids.append(mid_id)
            ns.append([np.round(part_norms_v[v0], 5).tolist(), np.round(part_norms_v[v1], 5).tolist(), np.round(part_norms_v[v2], 5).tolist()])
        close_part(name)

    def add_outward_grid(name, coords, mat, uv_fn, ref_center_fn, binder=None, seam=False, min_outward_frac=0.80, per_vertex_weights=None, force_flip=None):
        arr = np.asarray(coords, dtype=np.float64)
        m, n, _ = arr.shape
        end_c = n if seam else (n - 1)
        raw_tris, raw_uvs, dots = [], [], []
        for r in range(m - 1):
            for c in range(end_c):
                c2 = (c + 1) % n
                uc2 = n if (seam and c2 == 0) else c2
                quad = [(r, c), (r, c2), (r + 1, c2), (r + 1, c)]
                quv = [uv_fn(r, c, m, n), uv_fn(r, uc2, m, n), uv_fn(r + 1, uc2, m, n), uv_fn(r + 1, c, m, n)]
                for sub in ([0, 1, 2], [0, 2, 3]):
                    t_rc = [quad[k] for k in sub]
                    p0, p1, p2 = [arr[rr, cc] for rr, cc in t_rc]
                    out_n = np.cross(p2 - p0, p1 - p0)
                    ctr = (p0 + p1 + p2) / 3.0
                    ref = np.asarray(ref_center_fn(ctr), dtype=np.float64)
                    dots.append(float(np.dot(out_n, ctr - ref)))
                    raw_tris.append(t_rc)
                    raw_uvs.append([quv[k] for k in sub])
        need_flip = force_flip if force_flip is not None else (float(np.mean(dots)) < 0.0)
        if need_flip:
            raw_tris = [t[::-1] for t in raw_tris]
            raw_uvs = [u[::-1] for u in raw_uvs]
            dots = [-d for d in dots]
        if force_flip is None:
            frac = float(np.mean(np.asarray(dots) > 0.0))
            assert frac >= min_outward_frac, f"{name}: outward check failed ({frac:.3f})"
        smooth = np.zeros_like(arr)
        for t_rc in raw_tris:
            p0, p1, p2 = [arr[rr, cc] for rr, cc in t_rc]
            fn = np.cross(p2 - p0, p1 - p0)
            for rr, cc in t_rc:
                smooth[rr, cc] += fn
        smooth = unit(smooth)
        start_part(name)
        vp = np.empty((m, n), dtype=np.int64)
        for r in range(m):
            for c in range(n):
                if per_vertex_weights is not None:
                    w_val = per_vertex_weights[r][c]
                elif binder is not None:
                    w_val = binder(arr[r, c])
                else:
                    w_val = None
                vp[r, c] = add_vert(arr[r, c], w_val)
        for t_rc, t_uv in zip(raw_tris, raw_uvs):
            add_face([int(vp[rr, cc]) for rr, cc in t_rc], t_uv, mat, norm=[np.round(smooth[rr, cc], 5).tolist() for rr, cc in t_rc])
        close_part(name)

    def add_tube(name, path_pts, radius, mat, binder=None, sides=8):
        path = np.asarray(path_pts, dtype=np.float64)
        rings = []
        for j, q in enumerate(path):
            axis = path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)]
            axis /= max(float(np.linalg.norm(axis)), 1e-8)
            ref = np.array([0.0, 1.0, 0.0]) if abs(axis[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
            v = unit(np.cross(axis, ref))
            w = unit(np.cross(axis, v))
            rings.append([q + radius * (v * math.cos(a) + w * math.sin(a)) for a in np.linspace(0.0, math.tau, sides, endpoint=False)])
        add_outward_grid(
            name, np.asarray(rings, dtype=np.float64), mat,
            lambda r, c, m, n: [0.25 * r, 0.15 * c / max(1, n)],
            lambda ctr: path[int(np.argmin(np.sum((path - ctr) ** 2, axis=1)))],
            binder=binder, seam=True, min_outward_frac=0.85,
        )

    def add_button(name, center_pt, normal_dir, radius, height, mat, binder=None):
        n0 = unit(normal_dir)
        ref = np.array([0.0, 0.0, 1.0]) if abs(n0[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        t1 = unit(np.cross(ref, n0))
        t2 = unit(np.cross(n0, t1))
        rings = []
        for rf, hf in ((1.0, 0.0), (0.96, 0.45), (0.72, 0.84), (0.35, 0.98), (0.04, 1.0)):
            rings.append([center_pt + n0 * (height * hf) + (radius * rf) * (t1 * math.cos(a) + t2 * math.sin(a)) for a in np.linspace(0.0, math.tau, 12, endpoint=False)])
        add_outward_grid(
            name, np.asarray(rings, dtype=np.float64), mat,
            lambda r, c, m, n: [c / 12.0, r / 4.0],
            lambda _ctr: center_pt - n0 * 0.4,
            binder=binder, seam=True, min_outward_frac=0.80,
        )

    # ------------------------------------------------------------------
    # 1. Teen-Fitted Boots & Dark Charcoal Trousers
    # ------------------------------------------------------------------
    body_tris = np.asarray(orig_body["triangles"], dtype=np.int64)
    teen_vnorm = np.zeros_like(teen_pos)
    t_edges = np.cross(teen_pos[body_tris[:, 1]] - teen_pos[body_tris[:, 0]], teen_pos[body_tris[:, 2]] - teen_pos[body_tris[:, 0]])
    for k in range(3):
        np.add.at(teen_vnorm, body_tris[:, k], -t_edges)
    teen_vnorm = unit(teen_vnorm)

    garments: dict[str, tuple[np.ndarray, np.ndarray, list]] = {}
    disp = teen_pos - orig_pos

    for item in ("boots", "trousers"):
        d = read_json(SMITH_IN / f"{item}.json")
        src = np.asarray(d["positions"], dtype=np.float64)
        ds, idx = old_tree.query(src, k=8)
        fac = 1.0 / (ds + 0.18) ** 2
        fac /= fac.sum(axis=1)[:, None]
        pos = src + np.sum(disp[idx] * fac[:, :, None], axis=1)

        if item == "boots":
            z_src = src[:, 2]
            z_blend = smoothstep(7.0, 19.0, z_src)
            pos[:, 2] = (z_src * 0.935) * (1.0 - z_blend) + pos[:, 2] * z_blend
            min_z = float(pos[:, 2].min())
            if abs(min_z) > 0.05:
                pos[:, 2] -= min_z
            for sgn_l, bname in ((1.0, "foot_l"), (-1.0, "foot_r")):
                leg_m = pos[:, 0] * sgn_l > 0.0
                if np.any(leg_m):
                    cx_l, cy_l = float(tbone_pos[bname][0]), float(tbone_pos[bname][1])
                    tuck_b = smoothstep(7.4, 11.2, pos[leg_m, 2]) * 0.34
                    pos[leg_m, 0] = cx_l + (pos[leg_m, 0] - cx_l) * (1.0 - tuck_b)
                    pos[leg_m, 1] = cy_l + (pos[leg_m, 1] - cy_l) * (1.0 - tuck_b)
        elif item == "trousers":
            tz = pos[:, 2].copy()
            waist_hi = tz > 86.0
            pos[waist_hi, 2] = np.interp(tz[waist_hi], [86.0, 96.0, 101.5], [86.0, 98.6, 102.0])
            crotch_lift = 2.2 * np.exp(-((pos[:, 2] - 72.0) / 7.5) ** 2) * (1.0 - smoothstep(4.0, 10.5, np.abs(pos[:, 0])))
            pos[:, 2] += crotch_lift
            _, bidx = new_tree.query(pos, k=1)
            out_n = teen_vnorm[bidx]
            signed = np.sum((pos - teen_pos[bidx]) * out_n, axis=1)
            pos += out_n * np.maximum(0.0, 0.42 - signed)[:, None]
            # Cleanly tuck trouser ankles INSIDE boot shafts (ZERO ragged sawtooth cuff overhang!)
            boots_pos = garments["boots"][0]
            for sgn_l, bname in ((1.0, "foot_l"), (-1.0, "foot_r")):
                b_leg = boots_pos[(boots_pos[:, 0] * sgn_l > 0.0) & (boots_pos[:, 2] >= 8.0)]
                if not len(b_leg):
                    continue
                b_top_z = float(np.percentile(b_leg[:, 2], 96.0))
                cx_l, cy_l = float(tbone_pos[bname][0]), float(tbone_pos[bname][1])
                ba = np.arctan2(b_leg[:, 0] - cx_l, b_leg[:, 1] - cy_l)
                br = np.hypot(b_leg[:, 0] - cx_l, b_leg[:, 1] - cy_l)
                for ti in np.flatnonzero((pos[:, 0] * sgn_l > 0.0) & (pos[:, 2] <= b_top_z + 3.5)):
                    vx, vy, vz = pos[ti]
                    dx, dy = vx - cx_l, vy - cy_l
                    vr, va = math.hypot(dx, dy), math.atan2(dx, dy)
                    # Smoothly taper trouser leg strictly inside the boot opening & pull below top edge cleanly!
                    t_tuck = float(1.0 - smoothstep(b_top_z - 2.5, b_top_z + 3.2, vz))
                    if t_tuck > 1e-3:
                        mask_b = (np.abs(b_leg[:, 2] - min(vz, b_top_z - 0.5)) < 2.2) & (np.abs(np.angle(np.exp(1j * (ba - va)))) < 0.55)
                        max_in_r = (float(br[mask_b].min()) - 0.48) if mask_b.any() else 3.6
                        max_in_r = max(2.2, max_in_r)
                        goal_r = vr * (1.0 - t_tuck) + min(vr, max_in_r) * t_tuck
                        if vr > 1e-4 and goal_r < vr:
                            sc_r = goal_r / vr
                            pos[ti, 0] = cx_l + dx * sc_r
                            pos[ti, 1] = cy_l + dy * sc_r
                    if vz < 10.2:
                        pos[ti, 2] = 10.2 + (vz - 10.2) * 0.12

        b_map_item = {i: native_idx[bn["name"]] for i, bn in enumerate(d["bones"]) if bn["name"] in native_idx}
        mapped_w = [
            mix_weights([([[b_map_item[i], w] for i, w in ww if i in b_map_item], 1.0)]) if any(i in b_map_item for i, _ in ww) else body_bind(xyz)
            for xyz, ww in zip(pos, d["weights"])
        ]
        garments[item] = (pos, np.asarray(d["triangles"], dtype=np.int64), mapped_w)
        start_part(item)
        first = len(ps)
        for xyz, mw in zip(pos, mapped_w):
            add_vert(xyz, mw)
        uv_scale = {"trousers": 3.5, "boots": 2.0}[item]
        for tri, uvs_row, norm_row in zip(d["triangles"], d["uv"], d["normals"]):
            slot = "Trousers" if item == "trousers" else ("Sole" if float(np.mean(pos[tri, 2])) < 1.35 else "Boot")
            add_face([first + i for i in tri], np.round(np.asarray(uvs_row) * uv_scale, 6).tolist(), slot, norm_row)
        close_part(item)

    trouser_pos, trouser_tris, trouser_weights = garments["trousers"]

    # ------------------------------------------------------------------
    # 2. Abducted-Arm (+46 deg) T-Pose Setup + Transformed Teen Neck Cloud
    # ------------------------------------------------------------------
    by_parent: dict[str, list[str]] = {}
    for b in teen_bones:
        if b["parent"] >= 0:
            by_parent.setdefault(bone_names[b["parent"]], []).append(b["name"])

    def descendants(root_name: str) -> set[str]:
        res, stack = set(), [root_name]
        while stack:
            cur = stack.pop()
            if cur not in res:
                res.add(cur)
                stack.extend(by_parent.get(cur, []))
        return res

    abduct_deg = 46.0
    abd_mats = [np.eye(4, dtype=np.float64) for _ in range(len(bone_names))]
    for side, deg in (("r", +abduct_deg), ("l", -abduct_deg)):
        ua = f"upperarm_{side}"
        pivot = tbone_pos[ua]
        R = rot_axis_angle(np.array([0.0, 1.0, 0.0]), deg)
        M = np.eye(4, dtype=np.float64)
        M[:3, :3] = R
        M[:3, 3] = pivot - R @ pivot
        for bn in descendants(ua) | descendants(f"upperarm_correctiveRoot_{side}"):
            if bn in native_idx:
                abd_mats[native_idx[bn]] = M

    def lbs(pts: np.ndarray, wlists: list, mats: list[np.ndarray]) -> np.ndarray:
        out = np.zeros_like(pts)
        for i, (pt, wl) in enumerate(zip(pts, wlists)):
            p4 = np.array([pt[0], pt[1], pt[2], 1.0], dtype=np.float64)
            acc = np.zeros(3, dtype=np.float64)
            for bi, w in wl:
                acc += float(w) * (mats[int(bi)] @ p4)[:3]
            out[i] = acc
        return out

    def inv_lbs(pts_posed: np.ndarray, wlists: list, mats: list[np.ndarray]) -> np.ndarray:
        out = np.zeros_like(pts_posed)
        for i, (pt, wl) in enumerate(zip(pts_posed, wlists)):
            M = np.zeros((4, 4), dtype=np.float64)
            for bi, w in wl:
                M += float(w) * mats[int(bi)]
            out[i] = np.linalg.solve(M[:3, :3], pt - M[:3, 3])
        return out

    def abd_joint(bn: str) -> np.ndarray:
        bi = native_idx[bn]
        return (abd_mats[bi] @ np.array(list(b_map[bn]["position"]) + [1.0], dtype=np.float64))[:3]

    abd_shoulders = {s: abd_joint("upperarm_" + ("l" if s > 0 else "r")) for s in (-1, 1)}
    abd_elbows = {s: abd_joint("lowerarm_" + ("l" if s > 0 else "r")) for s in (-1, 1)}
    abd_hands = {s: abd_joint("hand_" + ("l" if s > 0 else "r")) for s in (-1, 1)}

    bskin_mask = np.isin(orig_body["triangle_materials"], [0, 1, 3, 5])
    bf = body_tris[bskin_mask]
    ub = np.unique(bf)
    body_abd = teen_pos.copy()
    body_abd[ub] = lbs(teen_pos[ub], [orig_body["weights"][int(i)] for i in ub], abd_mats)

    orig_head = read_json(R2_DIR / "head_source.json")
    teen_head_pos = tms.transform_preview_head(orig_head, orig_body["bones"], teen_bones)
    oh_tris = np.asarray(orig_head["triangles"], dtype=np.int64)
    oh_neck_mask = (np.asarray(orig_head["triangle_materials"]) == 0) & (teen_head_pos[oh_tris, 2].min(axis=1) < 144.0)
    oh_neck_tris = oh_tris[oh_neck_mask]
    uh = np.unique(oh_neck_tris)
    neck_w_dict = {int(vi): [[native_idx["neck_01"], 0.65], [native_idx["spine_05"], 0.35]] for vi in uh}

    # ------------------------------------------------------------------
    # 3. LAYER 1: Continuous Abducted-Arm SDF Unbleached Linen Under-Shirt (Long Sleeves to Lower Forearm!)
    # ------------------------------------------------------------------
    x_span = max(56.0, float(np.abs(abd_hands[+1][0])) + 6.0)
    sh_pitch = 0.50
    sh_start = np.array([-x_span, -21.0, 88.0], dtype=np.float64)
    sh_end = np.array([x_span, 22.0, 147.0], dtype=np.float64)
    sh_sizes = np.ceil((sh_end - sh_start) / sh_pitch).astype(int) + 1

    sh_source_tris = np.concatenate([body_abd[bf], teen_head_pos[oh_neck_tris]], axis=0)
    lo, hi = depth_raster((sh_source_tris - sh_start) / sh_pitch, sh_sizes[0], sh_sizes[2])
    yy = np.arange(sh_sizes[1])[None, :, None]
    vol = binary_closing((yy >= lo[:, None, :]) & (yy <= hi[:, None, :]), iterations=1)
    sh_sdf = gaussian_filter((distance_transform_edt(vol) - distance_transform_edt(~vol)) * sh_pitch, 1.05)

    indices = np.indices(sh_sizes, sparse=True)
    gx, gy, gz = [sh_start[i] + indices[i] * sh_pitch for i in range(3)]
    xa = np.abs(gx)
    arm_ease = smoothstep(13.5, 19.5, xa) * (1.0 - smoothstep(46.0, 52.0, xa))
    waist_tuck = (1.0 - smoothstep(97.0, 102.5, gz)) * (1.0 - smoothstep(14.5, 18.0, xa))
    sh_offset = 0.48 + 0.28 * np.exp(-((gz - 114.0) / 15.0) ** 2) - 0.24 * waist_tuck + 0.42 * arm_ease
    for side in (-1, 1):
        sh_j, el_j = abd_shoulders[side], abd_elbows[side]
        upper = unit(el_j - sh_j)
        s_ax = (gx - el_j[0]) * upper[0] + (gy - el_j[1]) * upper[1] + (gz - el_j[2]) * upper[2]
        sh_offset = sh_offset + 0.36 * np.exp(-((s_ax + 1.0) / 7.5) ** 2) * smoothstep(20.0, 27.0, side * gx)

    sh_abd, sh_f, _, _ = marching_cubes(sh_sdf + sh_offset, 0.0, spacing=(sh_pitch,) * 3, allow_degenerate=False, gradient_direction="descent")
    sh_abd = sh_abd + sh_start
    sh_abd, sh_f = largest_component(sh_abd, sh_f)
    q_chk = sh_abd[sh_f]
    fn_chk = np.cross(q_chk[:, 2] - q_chk[:, 0], q_chk[:, 1] - q_chk[:, 0])
    front_chk = (q_chk.mean(1)[:, 1] > 7.0) & (np.abs(q_chk.mean(1)[:, 0]) < 6.0)
    if np.median(fn_chk[front_chk, 1]) < 0.0:
        sh_f = sh_f[:, ::-1]
    sh_abd_closed, sh_f_closed = sh_abd.copy(), sh_f.copy()

    # Clip shirt neckline, waist tuck, and neat 7/8 forearm sleeve length (~12.5 cm past elbow, showing rolled cuffs!)
    def shirt_neck_height(q: np.ndarray) -> np.ndarray:
        a_ang = np.arctan2(q[:, 0], q[:, 1] + 0.9)
        return 138.65 - 0.85 * np.cos(a_ang) - 4.0 * np.exp(-(a_ang / 0.36) ** 2)

    sh_abd, sh_f = clip_mesh(sh_abd, sh_f, lambda q: shirt_neck_height(q) - q[:, 2])
    sh_abd, sh_f = clip_mesh(sh_abd, sh_f, lambda q: q[:, 2] - 95.5)
    for side in (-1, 1):
        axis_arm = unit(abd_hands[side] - abd_elbows[side])
        el_j = abd_elbows[side]
        # Linen under-sleeves reach 12.2 cm along forearm (well beyond deep-plum robe's 3/4 sleeve at 5.2 cm!)
        sh_abd, sh_f = clip_mesh(sh_abd, sh_f, lambda q, s=side, ax=axis_arm, el=el_j: np.maximum(16.0 - s * q[:, 0], 12.2 - (q - el) @ ax))
    sh_abd, sh_f = largest_component(sh_abd, sh_f)

    bind_abd = WeightBinder(
        np.concatenate([body_abd[ub], teen_head_pos[uh]], axis=0),
        [orig_body["weights"][int(i)] for i in ub] + [neck_w_dict[int(i)] for i in uh],
    )
    sh_w = bind_abd(sh_abd)

    # 16-pass armpit Laplacian weight smoothing
    adj_sh = [[] for _ in range(len(sh_abd))]
    for i0, i1, i2 in sh_f:
        adj_sh[int(i0)].extend((int(i1), int(i2)))
        adj_sh[int(i1)].extend((int(i0), int(i2)))
        adj_sh[int(i2)].extend((int(i0), int(i1)))
    adj_sh = [list(set(nb)) for nb in adj_sh]
    w_mask = (
        smoothstep(9.5, 13.5, np.abs(sh_abd[:, 0]))
        * (1.0 - smoothstep(20.5, 25.5, np.abs(sh_abd[:, 0])))
        * smoothstep(113.5, 118.5, sh_abd[:, 2])
        * (1.0 - smoothstep(134.0, 138.0, sh_abd[:, 2]))
    )
    cur_w = [{int(k): float(v) for k, v in wl} for wl in sh_w]
    for _ in range(16):
        nxt_w = cur_w[:]
        for vi in np.flatnonzero(w_mask > 0.01):
            nbs = adj_sh[vi]
            if not nbs:
                continue
            alpha = 0.50 * float(w_mask[vi])
            acc_w = {k: (1.0 - alpha) * v for k, v in cur_w[vi].items()}
            inv_n = alpha / len(nbs)
            for nb in nbs:
                for k, v in cur_w[nb].items():
                    acc_w[k] = acc_w.get(k, 0.0) + inv_n * v
            top = sorted(acc_w.items(), key=lambda kv: -kv[1])[:8]
            s_tot = sum(v for _, v in top)
            nxt_w[vi] = {k: v / s_tot for k, v in top if v / s_tot > 1e-5}
        cur_w = nxt_w
    sh_w = [[[int(k), round(float(v), 7)] for k, v in sorted(d.items(), key=lambda kv: -kv[1])] for d in cur_w]

    sh_rest = inv_lbs(sh_abd, sh_w, abd_mats)
    sh_b_set = {int(vi) for lp in boundary_loops(sh_abd, sh_f, min_len=4) for vi in lp}
    sh_rest = taubin_smooth_mesh(sh_rest, sh_f, np.array([(vi not in sh_b_set) and (np.abs(sh_abd[vi, 0]) > 10.0) for vi in range(len(sh_rest))], dtype=bool), passes=4)

    q_rest_sh = sh_rest[sh_f]
    uv_shirt = unroll_cylindrical(np.arctan2(q_rest_sh[:, :, 0], q_rest_sh[:, :, 1] + 0.5), 14.0 / 20.0, q_rest_sh[:, :, 2] / 20.0)
    rest_shoulders = {s: tbone_pos["upperarm_" + ("l" if s > 0 else "r")] for s in (-1, 1)}
    rest_elbows = {s: tbone_pos["lowerarm_" + ("l" if s > 0 else "r")] for s in (-1, 1)}
    for side in (-1, 1):
        ax_r = unit(rest_elbows[side] - rest_shoulders[side])
        oth = unit(np.cross(ax_r, [0.0, 1.0, 0.0]))
        up_v = unit(np.cross(ax_r, oth))
        use = (q_rest_sh.mean(axis=1)[:, 0] * side > 14.5) & ((q_rest_sh.mean(axis=1) - rest_shoulders[side]) @ ax_r > 3.5)
        if np.any(use):
            r_vec = q_rest_sh[use] - rest_shoulders[side]
            uv_shirt[use] = unroll_cylindrical(np.arctan2(r_vec @ up_v, r_vec @ oth), 6.0 / 17.0, (r_vec @ ax_r) / 17.0)
    sh_norms_rest = row_normals(sh_rest, sh_f)
    emit_indexed_part("ApprenticeLinenUnderShirt", sh_rest, sh_f, uv_shirt, sh_norms_rest, "Linen", sh_w)
    print(f"[EA-SHIRT] verts={len(sh_rest)} tris={len(sh_f)} ({time.time()-t0:.1f}s)", flush=True)

    # ------------------------------------------------------------------
    # 4. LAYER 2: Continuous Abducted-Arm SDF Deep-Plum Apprentice Short Robe / Tunic
    #    - 3/4 wide apprentice sleeves (ending ~5.0 cm past elbow, showcasing linen under-sleeves!)
    #    - Mid-thigh flared tunic skirt (Z = 67.0 .. 138.0 cm) with clean front walking split!
    #    - Real 6-ring rolled cloth thickness + antique-gold woven trim borders!
    # ------------------------------------------------------------------
    sh_tris_abd = sh_abd_closed[sh_f_closed]
    trous_tris_up = trouser_pos[trouser_tris]
    trous_up_mask = trous_tris_up[:, :, 2].max(axis=1) >= 62.0
    robe_src_tris = np.concatenate([sh_tris_abd, trous_tris_up[trous_up_mask]], axis=0)

    r_pitch = 0.50
    r_start = np.array([-46.0, -21.0, 62.0], dtype=np.float64)
    r_end = np.array([46.0, 22.0, 144.0], dtype=np.float64)
    r_sizes = np.ceil((r_end - r_start) / r_pitch).astype(int) + 1

    r_lo, r_hi = depth_raster((robe_src_tris - r_start) / r_pitch, r_sizes[0], r_sizes[2])
    r_yy = np.arange(r_sizes[1])[None, :, None]
    r_vol = binary_closing((r_yy >= r_lo[:, None, :]) & (r_yy <= r_hi[:, None, :]), iterations=2)
    # Gently fill the narrow gap between upper thighs (Z = 62..84) AND bridge posterior gluteal valley (Z = 72..97)
    # so the apprentice wool tunic skirt drapes straight and naturally with ZERO gluteal shrink-wrap indentation!
    ri_idx = np.indices(r_sizes, sparse=True)
    rx, ry, rz = [r_start[i] + ri_idx[i] * r_pitch for i in range(3)]
    thigh_bridge = (rz >= 62.0) & (rz <= 85.0) & (np.abs(rx) <= 13.5) & (ry >= -9.0) & (ry <= 10.5)
    r_vol = r_vol | (thigh_bridge & (np.abs(rx) <= 8.4) & (ry >= -8.8) & (ry <= 8.5))
    # Fill posterior cleft smoothly across X in [-8.5..+8.5] for Z in [65..97]
    for iz in range(r_sizes[2]):
        z_val = float(r_start[2] + iz * r_pitch)
        if 64.0 <= z_val <= 97.5:
            x_center_mask = np.abs(r_start[0] + np.arange(r_sizes[0]) * r_pitch) <= 9.5
            sl = r_vol[:, :, iz]
            # Find back-most filled Y across hips for each Z slice and smoothly fill center back cleft!
            back_ys = []
            for ix in np.flatnonzero(x_center_mask):
                ys_filled = np.flatnonzero(sl[ix])
                if len(ys_filled):
                    back_ys.append(int(ys_filled[0]))
            if back_ys:
                y_back_env = int(np.percentile(back_ys, 15.0))
                for ix in np.flatnonzero(x_center_mask):
                    ys_filled = np.flatnonzero(sl[ix])
                    if len(ys_filled) and ys_filled[0] > y_back_env:
                        sl[ix, y_back_env:ys_filled[0] + 1] = True
    r_vol = binary_closing(r_vol, iterations=2)

    r_sdf = gaussian_filter((distance_transform_edt(r_vol) - distance_transform_edt(~r_vol)) * r_pitch, 1.35)

    # Tailored apprentice robe ease: snug shoulder/chest, cinched waist at Z=99.5, clean A-line mid-thigh skirt (smooth back falloff!), relaxed 3/4 sleeves!
    r_xa = np.abs(rx)
    waist_cinch = np.exp(-((rz - 99.6) / 4.2) ** 2) * (1.0 - smoothstep(14.5, 19.0, r_xa))
    skirt_flare = (1.0 - smoothstep(66.0, 96.5, rz)) * (1.0 - smoothstep(17.5, 22.5, r_xa))
    back_drape = 2.40 * smoothstep(-0.5, -8.0, ry) * (1.0 - smoothstep(67.0, 96.5, rz)) * (1.0 - smoothstep(14.5, 19.5, r_xa))
    sleeve_ease = smoothstep(15.5, 22.0, r_xa) * (1.0 - smoothstep(38.0, 44.0, r_xa))
    sk_ang = np.arctan2(rx, ry - 1.0)
    skirt_folds = 0.22 * skirt_flare * np.cos(sk_ang * 8.0)
    robe_ease = 0.62 - 0.14 * waist_cinch + 2.05 * skirt_flare + back_drape + skirt_folds + 0.65 * sleeve_ease

    rp_abd, rf, _, _ = marching_cubes(r_sdf + robe_ease, 0.0, spacing=(r_pitch,) * 3, allow_degenerate=False, gradient_direction="descent")
    rp_abd = rp_abd + r_start
    rp_abd, rf = largest_component(rp_abd, rf)
    qr_chk = rp_abd[rf]
    rn_chk = np.cross(qr_chk[:, 2] - qr_chk[:, 0], qr_chk[:, 1] - qr_chk[:, 0])
    rfront_chk = (qr_chk.mean(1)[:, 1] > 6.5) & (np.abs(qr_chk.mean(1)[:, 0]) < 6.0) & (qr_chk.mean(1)[:, 2] > 105.0)
    if np.median(rn_chk[rfront_chk, 1]) < 0.0:
        rf = rf[:, ::-1]

    # Cut 1: Strictly level mid-thigh back/side robe hem (Z = 68.0) with symmetric inverted-V front walking slit ONLY at y > 2.5!
    def robe_hem_fn(q: np.ndarray) -> np.ndarray:
        front_m = smoothstep(2.5, 7.5, q[:, 1])
        slit_z = 68.0 + 12.2 * front_m * np.exp(-((q[:, 0] / 3.4) ** 2))
        return q[:, 2] - slit_z

    # Cut 2: Modest V-neck apprentice tunic collar opening (revealing oatmeal flax linen shirt collar & throat!)
    def robe_neck_fn(q: np.ndarray) -> np.ndarray:
        ex = q[:, 0] / 7.2
        ey = (q[:, 1] + 0.9) / 6.2
        collar_hole = (np.hypot(ex, ey) - 1.0) * 6.6
        collar_open = np.maximum(134.2 - q[:, 2], collar_hole)
        top_cap = 139.5 - q[:, 2]
        y_blend = smoothstep(-1.5, 1.2, q[:, 1])
        v_dist = np.abs(q[:, 0]) - 0.34 * np.maximum(0.0, q[:, 2] - 122.0)
        v_open = np.maximum(122.0 - q[:, 2], v_dist)
        front_v = (1.0 - y_blend) * 10.0 + y_blend * v_open
        return np.minimum(np.minimum(collar_open, top_cap), front_v)

    rp_abd, rf = clip_mesh(rp_abd, rf, robe_hem_fn)
    rp_abd, rf = clip_mesh(rp_abd, rf, robe_neck_fn)
    # Cut 3: Clean 3/4 wide apprentice sleeves ending 4.8 cm past elbows (showing oatmeal linen sleeves beneath!)
    for side in (-1, 1):
        axis_arm = unit(abd_hands[side] - abd_elbows[side])
        el_j = abd_elbows[side]
        rp_abd, rf = clip_mesh(rp_abd, rf, lambda q, s=side, ax=axis_arm, el=el_j: np.maximum(16.0 - s * q[:, 0], 4.8 - (q - el) @ ax))
    rp_abd, rf = largest_component(rp_abd, rf)

    robe_loops = boundary_loops(rp_abd, rf, min_len=8)
    print(f"[EA-ROBE] Boundary loops={len(robe_loops)} lens={[len(l) for l in robe_loops]}", flush=True)
    # Relax boundary loops smoothly + strictly level the bottom hem loop (eliminates any back hem step!) + light Taubin smooth
    r_b_set = {int(vi) for lp in robe_loops for vi in lp}
    hem_loop = min(robe_loops, key=lambda l: float(np.mean(rp_abd[l, 2])))
    for _ in range(5):
        for lp in robe_loops:
            pts_lp = rp_abd[lp].copy()
            nxt_lp = pts_lp.copy()
            nl = len(pts_lp)
            for k in range(nl):
                nxt_lp[k] = pts_lp[k] + 0.44 * (0.5 * (pts_lp[(k - 1) % nl] + pts_lp[(k + 1) % nl]) - pts_lp[k])
            rp_abd[lp] = nxt_lp
    # Enforce strictly clean analytic hem Z along the bottom loop (back & sides flat at 68.0 cm!)
    hl_pts = rp_abd[hem_loop]
    hl_front = smoothstep(2.5, 7.5, hl_pts[:, 1])
    rp_abd[hem_loop, 2] = 68.0 + 12.2 * hl_front * np.exp(-((hl_pts[:, 0] / 3.4) ** 2))
    rp_abd = taubin_smooth_mesh(rp_abd, rf, np.array([vi not in r_b_set for vi in range(len(rp_abd))], dtype=bool), passes=4, lam=0.35, mu=-0.33)

    # Bind apprentice robe weights cleanly to finished abducted shirt (Z>=99) & trousers (Z<99)
    sh_bind_abd = WeightBinder(sh_abd, sh_w)
    tr_bind = WeightBinder(trouser_pos, trouser_weights)
    rw_sh = sh_bind_abd(rp_abd)
    rw_tr = tr_bind(rp_abd)
    t_blend = smoothstep(97.5, 102.0, rp_abd[:, 2])
    pelvis_id = native_idx["pelvis"]
    rw = []
    for vi_r, (ws, wt, tb) in enumerate(zip(rw_sh, rw_tr, t_blend)):
        base_w = mix_weights([(ws, float(tb)), (wt, 1.0 - float(tb))])
        # Anchor lower rear tunic skirt subtly to pelvis so left/right thigh pose delta never creates a step at X=0
        if rp_abd[vi_r, 2] < 95.0 and rp_abd[vi_r, 1] < 2.0:
            back_f = float(smoothstep(2.0, -3.5, rp_abd[vi_r, 1])) * float(1.0 - smoothstep(68.0, 95.0, rp_abd[vi_r, 2]))
            base_w = mix_weights([(base_w, 1.0 - 0.35 * back_f), ([[pelvis_id, 1.0]], 0.35 * back_f)])
        rw.append(base_w)
    # Smooth lower skirt weights across X=0 (18 Laplacian passes) so left/right thigh animation blends smoothly across the back hem!
    adj_r: list[set[int]] = [set() for _ in range(len(rp_abd))]
    for a, b, c in rf:
        a, b, c = int(a), int(b), int(c)
        adj_r[a].update((b, c))
        adj_r[b].update((a, c))
        adj_r[c].update((a, b))
    cur_rw = [{int(i): float(w) for i, w in row} for row in rw]
    skirt_w_mask = (1.0 - smoothstep(92.0, 100.0, rp_abd[:, 2])) * (1.0 - smoothstep(14.0, 19.0, np.abs(rp_abd[:, 0])))
    for _ in range(18):
        nxt_rw = cur_rw[:]
        for vi_r in np.flatnonzero(skirt_w_mask > 0.01):
            nbs = adj_r[vi_r]
            if not nbs:
                continue
            alpha = 0.55 * float(skirt_w_mask[vi_r])
            acc_w = {k: (1.0 - alpha) * v for k, v in cur_rw[vi_r].items()}
            inv_n = alpha / len(nbs)
            for nb in nbs:
                for k, v in cur_rw[nb].items():
                    acc_w[k] = acc_w.get(k, 0.0) + inv_n * v
            top = sorted(acc_w.items(), key=lambda kv: -kv[1])[:8]
            s_tot = sum(v for _, v in top)
            nxt_rw[vi_r] = {k: v / s_tot for k, v in top if v / s_tot > 1e-5}
        cur_rw = nxt_rw
    rw = [[[int(k), round(float(v), 7)] for k, v in sorted(d.items(), key=lambda kv: -kv[1])] for d in cur_rw]

    # Push rp_abd >= 0.36 cm outside sh_abd + outer trousers BEFORE extruding turned facings & trim!
    tr_norms = row_normals(trouser_pos, trouser_tris)
    tr_rad = unit(np.column_stack([trouser_pos[:, 0], trouser_pos[:, 1] - 1.4, np.zeros(len(trouser_pos))]))
    tr_outer_mask = (trouser_pos[:, 2] >= 64.0) & (np.sum(tr_norms * tr_rad, axis=1) > 0.30)
    trous_outer = trouser_pos[tr_outer_mask]
    sup_abd = np.concatenate([sh_abd, trous_outer], axis=0)
    sup_abd_tree = cKDTree(sup_abd)
    r_norms_pre = row_normals(rp_abd, rf)
    _, s_pre = sup_abd_tree.query(rp_abd, k=1)
    delta_r = np.zeros_like(rp_abd)
    for vi in range(len(rp_abd)):
        signed = float(np.dot(rp_abd[vi] - sup_abd[int(s_pre[vi])], r_norms_pre[vi]))
        if signed < 0.38:
            delta_r[vi] = r_norms_pre[vi] * min(0.38 - signed, 1.3)
    if np.any(delta_r):
        rp_abd = rp_abd + delta_r

    # Extrude 6-ring rolled cloth edge & inner facing along ALL robe boundary loops (hem, V-neck, L/R 3/4 cuffs)
    # + antique-gold woven Trim border band right along the outer rim of every boundary loop!
    r_norms_abd = row_normals(rp_abd, rf)
    tri_cent_r = rp_abd[rf].mean(axis=1)
    v_to_tr: list[list[int]] = [[] for _ in range(len(rp_abd))]
    for ti, (a, b, c) in enumerate(rf):
        v_to_tr[int(a)].append(ti)
        v_to_tr[int(b)].append(ti)
        v_to_tr[int(c)].append(ti)

    facing_parts_abd = []
    trim_parts_abd = []
    for li, loop_idx in enumerate(robe_loops):
        pts_l = rp_abd[loop_idx]
        nrms_l = r_norms_abd[loop_idx]
        w_l = [rw[int(vi)] for vi in loop_idx]
        t_in = np.zeros_like(pts_l)
        for k, vi in enumerate(loop_idx):
            c_avg = tri_cent_r[v_to_tr[int(vi)]].mean(axis=0)
            vec = c_avg - rp_abd[int(vi)]
            vec -= float(np.dot(vec, nrms_l[k])) * nrms_l[k]
            t_in[k] = unit(vec)
        t_in = unit(gaussian_filter1d(t_in, 1.0, axis=0, mode="wrap"))
        nrms_l = unit(gaussian_filter1d(nrms_l, 1.0, axis=0, mode="wrap"))

        # Turned-in cloth thickness + inner lining lip
        prof = [(0.00, 0.00), (0.02, -0.05), (-0.07, -0.10), (-0.16, -0.04), (-0.20, 0.35), (-0.22, 0.95)]
        rings_f = []
        ring_w = []
        for dn, dt in prof:
            r_pts = pts_l + dn * nrms_l + dt * t_in
            if dn < -0.05:
                d_s, _ = sup_abd_tree.query(r_pts, k=1)
                low = d_s < 0.06
                if np.any(low):
                    r_pts[low] += (0.06 - d_s[low])[:, None] * nrms_l[low]
            rings_f.append(r_pts)
            ring_w.append(w_l)
        rings_arr = np.asarray(rings_f, dtype=np.float64)
        mf, nf, _ = rings_arr.shape
        su_arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(np.vstack([pts_l, pts_l[0]]), axis=0), axis=1))] / 18.0
        rt_f, ruv_f, dots_f = [], [], []
        for r in range(mf - 1):
            for c in range(nf):
                c2 = (c + 1) % nf
                u2 = su_arc[nf] if c2 == 0 else su_arc[c2]
                quad = [(r, c), (r, c2), (r + 1, c2), (r + 1, c)]
                quv = [[su_arc[c], r / 6.0], [u2, r / 6.0], [u2, (r + 1) / 6.0], [su_arc[c], (r + 1) / 6.0]]
                for sub in ([0, 1, 2], [0, 2, 3]):
                    t_rc = [quad[k] for k in sub]
                    p0, p1, p2 = [rings_arr[rr, cc] for rr, cc in t_rc]
                    out_n = np.cross(p2 - p0, p1 - p0)
                    if r in (1, 2):
                        ref_d = unit(-0.35 * t_in[c] + 0.90 * nrms_l[c]) if r == 1 else unit(-t_in[c])
                        dots_f.append(float(np.dot(out_n, ref_d)))
                    rt_f.append(t_rc)
                    ruv_f.append([quv[k] for k in sub])
        if float(np.mean(dots_f)) < 0.0:
            rt_f = [t[::-1] for t in rt_f]
            ruv_f = [u[::-1] for u in ruv_f]
        facing_parts_abd.append((
            f"ApprenticeRobeFacing_{li}",
            rings_arr.reshape(-1, 3),
            np.asarray([[rr * nf + cc for rr, cc in t_rc] for t_rc in rt_f], dtype=np.int64),
            np.asarray(ruv_f, dtype=np.float64),
            [wr for rw_r in ring_w for wr in rw_r],
        ))

    # Inverse-LBS robe + facings back to rest pose
    rp_rest = inv_lbs(rp_abd, rw, abd_mats)
    # Rest-pose interior clearance safety pass (non-boundary vertices only)
    r_int_mask = np.array([vi not in r_b_set for vi in range(len(rp_rest))], dtype=bool)
    sup_rest = np.concatenate([sh_rest, trous_outer], axis=0)
    sup_rest_tree = cKDTree(sup_rest)
    rp_n_tmp = row_normals(rp_rest, rf)
    _, ci_r = sup_rest_tree.query(rp_rest, k=1)
    for vi in np.flatnonzero(r_int_mask):
        signed = float(np.dot(rp_rest[vi] - sup_rest[int(ci_r[vi])], rp_n_tmp[vi]))
        if signed < 0.24:
            rp_rest[vi] += rp_n_tmp[vi] * min(0.24 - signed, 1.1)

    q_rest_r = rp_rest[rf]
    uv_robe = unroll_cylindrical(np.arctan2(q_rest_r[:, :, 0], q_rest_r[:, :, 1] + 0.5), 14.0 / 20.0, q_rest_r[:, :, 2] / 20.0)
    for side in (-1, 1):
        ax_r = unit(rest_elbows[side] - rest_shoulders[side])
        oth = unit(np.cross(ax_r, [0.0, 1.0, 0.0]))
        up_v = unit(np.cross(ax_r, oth))
        use = (q_rest_r.mean(axis=1)[:, 0] * side > 14.5) & ((q_rest_r.mean(axis=1) - rest_shoulders[side]) @ ax_r > 3.5)
        if np.any(use):
            r_vec = q_rest_r[use] - rest_shoulders[side]
            uv_robe[use] = unroll_cylindrical(np.arctan2(r_vec @ up_v, r_vec @ oth), 6.0 / 17.0, (r_vec @ ax_r) / 17.0)
    rp_norms_rest = row_normals(rp_rest, rf)

    # Zero-artifact direct-surface antique-gold woven Trim border assignment along all 4 robe boundary loops!
    # Every robe triangle within 2.30 cm of a boundary loop gets seamless (arc_u, dist_v) UVs and slot="Trim" (ZERO double-layer crinkling!)
    trim_width = 2.30
    loop_trees = []
    loop_arcs = []
    for lp in robe_loops:
        lp_pts = rp_rest[lp]
        arc_cum = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(np.vstack([lp_pts, lp_pts[0]]), axis=0), axis=1))[:-1]]
        loop_trees.append(cKDTree(lp_pts))
        loop_arcs.append(arc_cum)

    v_dist = np.full(len(rp_rest), 999.0, dtype=np.float64)
    v_arc = np.zeros(len(rp_rest), dtype=np.float64)
    v_loop_id = np.full(len(rp_rest), -1, dtype=np.int32)
    for li, (ltree, larc) in enumerate(zip(loop_trees, loop_arcs)):
        ds_l, ids_l = ltree.query(rp_rest, k=1)
        closer = ds_l < v_dist
        v_dist[closer] = ds_l[closer]
        v_arc[closer] = larc[ids_l[closer]]
        v_loop_id[closer] = li

    # Emit robe triangles cleanly split into "Robe" (wool body) and "Trim" (seamless 2.3cm woven gold edge borders)
    start_part("ApprenticeDeepPlumShortRobe")
    first_r = len(ps)
    for xyz, w_row in zip(rp_rest, rw):
        ps.append(np.round(xyz, 5).tolist())
        weights.append(w_row)
    robe_mid = slots.index("Robe")
    trim_mid = slots.index("Trim")
    for ti, tri in enumerate(rf):
        v0, v1, v2 = int(tri[0]), int(tri[1]), int(tri[2])
        d_tri = (v_dist[v0] + v_dist[v1] + v_dist[v2]) / 3.0
        same_lp = (v_loop_id[v0] == v_loop_id[v1]) and (v_loop_id[v1] == v_loop_id[v2]) and (v_loop_id[v0] >= 0)
        if same_lp and d_tri <= trim_width:
            lp_len = float(loop_arcs[v_loop_id[v0]][-1]) + 0.5
            us = np.array([v_arc[v0], v_arc[v1], v_arc[v2]], dtype=np.float64)
            # Unwrap seam jump across loop end
            if np.ptp(us) > lp_len * 0.5:
                us = np.where(us < lp_len * 0.5, us + lp_len, us)
            vs_uv = np.clip(np.array([v_dist[v0], v_dist[v1], v_dist[v2]]) / trim_width, 0.02, 0.98)
            tri_uv = [[round(float(us[k] / 14.0), 6), round(float(vs_uv[k]), 6)] for k in range(3)]
            mids.append(trim_mid)
        else:
            tri_uv = np.round(uv_robe[ti], 6).tolist()
            mids.append(robe_mid)
        tris.append([first_r + v0, first_r + v1, first_r + v2])
        uvs.append(tri_uv)
        ns.append([np.round(rp_norms_rest[v0], 5).tolist(), np.round(rp_norms_rest[v1], 5).tolist(), np.round(rp_norms_rest[v2], 5).tolist()])
    close_part("ApprenticeDeepPlumShortRobe")

    for fn_m, fp_a, ft_a, fuv_a, fw_a in facing_parts_abd:
        fp_r = inv_lbs(fp_a, fw_a, abd_mats)
        emit_indexed_part(fn_m, fp_r, ft_a, fuv_a, row_normals(fp_r, ft_a), "Robe", fw_a)

    # ------------------------------------------------------------------
    # 5. Shirt Collar Stand + Modest Rolled Linen Under-Cuffs + Center-Front Linen Placket
    # ------------------------------------------------------------------
    sh_rest_bind = WeightBinder(sh_rest, sh_w)
    sh_loops_rest = boundary_loops(sh_rest, sh_f, min_len=8)
    neck_loop = max(sh_loops_rest, key=lambda l: float(np.mean(sh_rest[l, 2])))
    neck_center_xy = np.array([0.0, -0.9], dtype=np.float64)

    def interp_polar(pts_loop, center_xy, angles_arr):
        ray_xy = pts_loop[:, :2] - center_xy[None, :]
        theta = np.arctan2(ray_xy[:, 0], ray_xy[:, 1])
        ord_i = np.argsort(theta)
        return np.stack([np.interp(angles_arr, theta[ord_i], pts_loop[ord_i, c], period=math.tau) for c in range(3)], axis=-1)

    # Watertight 360° Linen Collar Stand + Inner Neck-Hugging Collar Seal (eliminates FPS top-down see-through gap!)
    head_npz_path = APPR_ASM / "head_stitched.npz"
    if head_npz_path.exists():
        _hnpz = np.load(head_npz_path)
        _hp = np.asarray(_hnpz["p"], dtype=np.float64)
        neck_cloud_ea = _hp[(_hp[:, 2] >= 134.0) & (_hp[:, 2] <= 141.5) & (np.abs(_hp[:, 0]) < 7.5)]
        neck_center_xy = np.median(neck_cloud_ea[:, :2], axis=0) if len(neck_cloud_ea) else np.array([0.0, -0.9], dtype=np.float64)
    else:
        neck_cloud_ea = np.zeros((0, 3), dtype=np.float64)

    def ea_neck_radius(ang_v: float, z_v: float) -> float:
        if len(neck_cloud_ea) == 0:
            return 4.65
        sub = neck_cloud_ea[np.abs(neck_cloud_ea[:, 2] - z_v) <= 1.5]
        if len(sub) == 0:
            sub = neck_cloud_ea
        rel = sub[:, :2] - neck_center_xy[None, :]
        aa = np.arctan2(rel[:, 0], rel[:, 1])
        da = np.abs(np.angle(np.exp(1j * (aa - ang_v))))
        band = rel[da <= 0.24]
        return float(np.max(np.linalg.norm(band, axis=1))) if len(band) else float(np.linalg.norm(rel[int(np.argmin(da))]))

    arc_stand = np.linspace(0.08, math.tau - 0.08, 85)
    qborder = gaussian_filter1d(interp_polar(sh_rest[neck_loop], neck_center_xy, arc_stand), 0.9, axis=0, mode="nearest")
    dr_collar = unit(np.column_stack([qborder[:, 0] - neck_center_xy[0], qborder[:, 1] - neck_center_xy[1], np.zeros(len(arc_stand))]))
    taper_c = 0.62 + 0.38 * smoothstep(0.08, 0.50, np.minimum(arc_stand, math.tau - arc_stand))
    # Build closed thick collar stand turning cleanly inward all the way down into the neck cylinder (ZERO see-through hole!)
    stand_rows = []
    for h_off, r_off in ((-0.35, 0.04), (0.35, 0.06), (1.10, 0.02), (1.72, -0.06), (1.58, -0.26), (0.90, -0.34), (-0.45, -0.42), (-2.20, -0.52)):
        pts_r = qborder.copy()
        pts_r[:, 2] += taper_c * h_off if h_off >= 0.0 else h_off
        if r_off <= -0.30:
            # Pull inner wall smoothly right onto neck surface (-0.08 cm) so ZERO background gap exists!
            for k_c, ang_c in enumerate(arc_stand):
                r_nk = ea_neck_radius(float(ang_c), float(pts_r[k_c, 2])) - 0.10
                r_cur = math.hypot(pts_r[k_c, 0] - neck_center_xy[0], pts_r[k_c, 1] - neck_center_xy[1])
                r_use = min(r_cur + r_off, r_nk + (0.04 if h_off > 0.0 else -0.14))
                pts_r[k_c, 0] = neck_center_xy[0] + dr_collar[k_c, 0] * r_use
                pts_r[k_c, 1] = neck_center_xy[1] + dr_collar[k_c, 1] * r_use
        else:
            pts_r = pts_r + dr_collar * r_off
        stand_rows.append(pts_r)
    stand_arr = np.asarray(stand_rows, dtype=np.float64)
    neck1_id = native_idx["neck_01"]
    spine5_id = native_idx["spine_05"]

    def ea_collar_bind(pt: np.ndarray) -> list:
        t_up = float(smoothstep(135.5, 139.5, pt[2]))
        return mix_weights([(sh_rest_bind(pt), 1.0 - 0.55 * t_up), ([[neck1_id, 0.65], [spine5_id, 0.35]], 0.55 * t_up)])

    add_outward_grid(
        "ApprenticeLinenCollarStand", stand_arr, "Linen",
        lambda r, c, m, n: [c / max(1, n - 1) * 1.6, r / max(1, m - 1) * 0.40],
        lambda ctr: np.array([neck_center_xy[0], neck_center_xy[1], ctr[2]]),
        binder=ea_collar_bind, seam=False, min_outward_frac=0.52,
    )
    # 360° Internal Collar-to-Neck Linen Gasket Ring (stays strictly inside collar stand & undershirt — ZERO front bib or high rim!)
    g_angs = np.linspace(0.0, math.tau, 64, endpoint=False)
    g_rows = []
    for rz_g, dr_g in ((137.0, -0.18), (136.2, 0.04), (135.2, 0.28), (134.0, 0.45)):
        row_g = []
        for ag in g_angs:
            front_dip = 1.6 * (max(0.0, math.cos(float(ag))) ** 2.0)
            z_g = rz_g - front_dip
            # Keep radius tucked strictly inside shirt/collar stand at the front throat!
            dr_use = dr_g * (1.0 - 0.55 * (max(0.0, math.cos(float(ag))) ** 2.0))
            r_g = ea_neck_radius(float(ag), z_g) + dr_use
            row_g.append([neck_center_xy[0] + math.sin(float(ag)) * r_g, neck_center_xy[1] + math.cos(float(ag)) * r_g, z_g])
        g_rows.append(row_g)
    add_outward_grid(
        "ApprenticeCollarInnerSeal", np.asarray(g_rows, dtype=np.float64), "Linen",
        lambda r, c, m, n: [c / max(1, n) * 2.0, r / max(1, m - 1) * 0.30],
        lambda ctr: np.array([neck_center_xy[0], neck_center_xy[1], ctr[2] - 2.5]),
        binder=ea_collar_bind, seam=True, min_outward_frac=0.55,
    )

    # Neat turned linen cuffs on lower forearms (where linen sleeves emerge from deep-plum 3/4 sleeves!)
    cuff_angles = np.arange(44) * math.tau / 44.0
    for side_s, tag_s in ((1, "l"), (-1, "r")):
        el_r, hd_r = tbone_pos[f"lowerarm_{tag_s}"], tbone_pos[f"hand_{tag_s}"]
        ax_r = unit(hd_r - el_r)
        e1_r = unit(np.cross(ax_r, [0.0, 1.0, 0.0]))
        e2_r = unit(np.cross(ax_r, e1_r))
        c_ctr = el_r + ax_r * 12.2
        cuff_rows = []
        for s_off, extra in ((-2.6, 0.06), (-2.3, 0.36), (-1.4, 0.44), (-0.4, 0.40), (0.15, 0.16), (0.10, -0.18), (-0.5, -0.20)):
            proj = (sh_rest - c_ctr) @ ax_r
            valid = (np.abs(proj - s_off) < 1.1) & (sh_rest[:, 0] * side_s > 22.0)
            if np.sum(valid) > 10:
                rel = sh_rest[valid] - (c_ctr + ax_r * s_off)
                th = np.arctan2(rel @ e2_r, rel @ e1_r)
                rr = np.hypot(rel @ e1_r, rel @ e2_r)
                ix = np.argsort(th)
                rad = gaussian_filter1d(np.interp(cuff_angles, th[ix], rr[ix], period=math.tau), 1.0, mode="wrap")
            else:
                rad = np.full(len(cuff_angles), 4.0)
            rays_c = np.cos(cuff_angles)[:, None] * e1_r + np.sin(cuff_angles)[:, None] * e2_r
            cuff_rows.append(c_ctr + ax_r * s_off + rays_c * (rad + extra)[:, None])
        c_centers = np.asarray([c_ctr + ax_r * s for s in (-2.6, -2.3, -1.4, -0.4, 0.15, 0.10, -0.5)])
        add_outward_grid(
            f"ApprenticeLinenCuff_{tag_s}", np.asarray(cuff_rows, dtype=np.float64), "Linen",
            lambda r, c, m, n: [c / 20.0, r / 6.0 * 0.35],
            lambda ctr, cc=c_centers: cc[int(np.argmin(np.sum((cc - ctr) ** 2, axis=1)))],
            binder=sh_rest_bind, seam=True, min_outward_frac=0.60,
        )

    # ------------------------------------------------------------------
    # 6. LAYER 3: Zero-Clipping Waist Belt + Cross-Body Leather Baldric + Spell Satchel & Scrolls
    # ------------------------------------------------------------------
    robe_bind = WeightBinder(rp_rest, rw)
    robe_sampler = SurfaceSampler(rp_rest, rf, rp_norms_rest)
    dressed_gp = np.concatenate([rp_rest[rf], sh_rest[sh_f], trouser_pos[trouser_tris]], axis=0)

    def torso_axis_at(z: float) -> np.ndarray:
        return np.array([0.0, 1.4 if z < 112.0 else 0.7, z], dtype=np.float64)

    def torso_ring_point(angle: float, z: float, dilation: float = 0.0) -> np.ndarray:
        ax = torso_axis_at(z)
        origin = ax[:2]
        ray = np.array([math.sin(angle), math.cos(angle)])
        ds = dressed_gp[:, :, 2] - z
        cut = (ds.min(axis=1) <= 0.0) & (ds.max(axis=1) >= 0.0)
        ts, vs = dressed_gp[cut], ds[cut]
        pts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            k = (vs[:, i] < 0.0) != (vs[:, j] < 0.0)
            s, f = ts[k, i, :2], ts[k, j, :2]
            q = vs[k, i] / (vs[k, i] - vs[k, j])
            pts.extend((s + q[:, None] * (f - s)).tolist())
        xy = np.array(pts) - origin
        max_x = np.interp(z, [68.0, 100.0, 118.0, 134.0], [18.5, 16.5, 17.0, 15.0])
        xy = xy[np.abs(xy[:, 0]) <= max_x]
        if len(xy) == 0:
            return np.array([origin[0] + ray[0] * (12.0 + dilation), origin[1] + ray[1] * (10.0 + dilation), z])
        ang = np.arctan2(xy[:, 0], xy[:, 1])
        da = np.abs(np.angle(np.exp(1j * (ang - angle))))
        band = xy[da < 0.16]
        rad = float(np.max(np.linalg.norm(band, axis=1))) if len(band) else float(np.linalg.norm(xy[np.argmin(da)]))
        return np.array([origin[0] + ray[0] * (rad + dilation), origin[1] + ray[1] * (rad + dilation), z])

    # 6A. Zero-clipping worn chestnut leather waist belt + cast antique-brass buckle
    angles = np.linspace(-math.pi, math.pi, 88, endpoint=False)
    belt_zs = np.linspace(97.6, 101.6, 7)
    r_band = rp_rest[(rp_rest[:, 2] >= 96.0) & (rp_rest[:, 2] <= 103.2)]
    r_ang = np.arctan2(r_band[:, 0], r_band[:, 1] - 1.4)
    r_rad = np.hypot(r_band[:, 0], r_band[:, 1] - 1.4)
    raw_r = np.zeros((len(belt_zs), len(angles)), dtype=np.float64)
    for ri, bz in enumerate(belt_zs):
        ax2 = torso_axis_at(float(bz))[:2]
        for ci, ang in enumerate(angles):
            pt = torso_ring_point(float(ang), float(bz), 0.0)
            rv = math.hypot(float(pt[0] - ax2[0]), float(pt[1] - ax2[1]))
            near = (np.abs(np.angle(np.exp(1j * (r_ang - float(ang))))) < 0.12) & (np.abs(r_band[:, 2] - float(bz)) < 1.1)
            if near.any():
                rv = max(rv, float(r_rad[near].max()))
            raw_r[ri, ci] = rv
    r_sm = gaussian_filter1d(raw_r, sigma=2.0, axis=1, mode="wrap")
    belt_coords = np.zeros((len(belt_zs), len(angles), 3), dtype=np.float64)
    for ri, bz in enumerate(belt_zs):
        ax2 = torso_axis_at(float(bz))[:2]
        bulge = 0.48 + 0.12 * math.sin(math.pi * (float(bz) - 97.6) / 4.0)
        for ci, ang in enumerate(angles):
            ro = max(float(r_sm[ri, ci]), float(raw_r[ri, ci])) + bulge
            belt_coords[ri, ci] = [ax2[0] + math.sin(float(ang)) * ro, ax2[1] + math.cos(float(ang)) * ro, float(bz)]
    add_outward_grid(
        "ApprenticeWaistBelt", belt_coords, "Leather",
        lambda r, c, m, n: [c / 14.0, r / 14.0],
        lambda ctr: torso_axis_at(float(ctr[2])),
        binder=robe_bind, seam=True, min_outward_frac=0.92,
    )
    center_b = torso_ring_point(0.02, 99.6, 0.92)
    cx, cy, cz = center_b
    bk_pts = []
    for rx_b, rz_b, st in ((2.1, -1.65, -90), (2.1, 1.65, 0), (-2.1, 1.65, 90), (-2.1, -1.65, 180)):
        for ang in np.linspace(st, st + 90, 6):
            th = math.radians(ang)
            bk_pts.append([cx + rx_b + 0.32 * math.cos(th), cy, cz + rz_b + 0.32 * math.sin(th)])
    bk_pts.append(bk_pts[0])
    add_tube("ApprenticeBeltBuckle", bk_pts, 0.22, "Brass", binder=robe_bind)
    add_tube("ApprenticeBeltProng", [[cx - 0.78, cy + 0.14, cz - 1.55], [cx - 0.56, cy + 0.24, cz], [cx - 0.30, cy + 0.28, cz + 1.55]], 0.16, "Brass", binder=robe_bind)

    # 6B. Continuous Over-The-Shoulder Cross-Body Worn Leather Baldric Strap (ZERO chest burial, ZERO shoulder float/cutoff!)
    strap_front = []
    strap_back = []
    # Diagonal from Left Trapezius (+9.4, 134.8) cleanly across front chest & upper back to Right Hip (-13.2, 99.6)!
    tan_xz = unit(np.array([-22.6, -35.2]))
    perp_xz = np.array([-tan_xz[1], tan_xz[0]])
    for t in np.linspace(0.03, 1.0, 30):
        sx_c = 9.4 * (1.0 - t) + (-13.2) * t
        sz_c = 134.8 * (1.0 - t) + 99.6 * t
        row_f, row_b = [], []
        for w_off, thick in ((-1.75, 0.30), (-1.45, 0.68), (0.0, 0.78), (1.45, 0.68), (1.75, 0.30)):
            px = sx_c + perp_xz[0] * w_off
            pz = sz_c + perp_xz[1] * w_off
            pf, _ = robe_sampler.sample_xz(float(px), float(pz), mode="front", offset=thick)
            pb, _ = robe_sampler.sample_xz(float(px), float(pz), mode="back", offset=thick)
            row_f.append(pf)
            row_b.append(pb)
        strap_front.append(row_f)
        strap_back.append(row_b)
    sf_arr = np.asarray(strap_front, dtype=np.float64)
    sb_arr = np.asarray(strap_back, dtype=np.float64)
    # Build smooth 9-row shoulder crest arch hugging the EXACT trapezius contour between sf_arr[0] and sb_arr[0]!
    sh_bridge = []
    sh_pts_band = rp_rest[(rp_rest[:, 0] >= 6.8) & (rp_rest[:, 0] <= 12.8) & (rp_rest[:, 2] >= 131.5)]
    for u_arch in np.linspace(0.0, 1.0, 11)[1:-1]:
        row_arch = (1.0 - u_arch) * sf_arr[0] + u_arch * sb_arr[0]
        for ci_a, (_, thick_a) in enumerate(((-1.75, 0.30), (-1.45, 0.68), (0.0, 0.78), (1.45, 0.68), (1.75, 0.30))):
            if len(sh_pts_band):
                near_sh = sh_pts_band[(np.abs(sh_pts_band[:, 0] - row_arch[ci_a, 0]) < 1.8) & (np.abs(sh_pts_band[:, 1] - row_arch[ci_a, 1]) < 2.2)]
                z_local = float(near_sh[:, 2].max()) if len(near_sh) else float(sh_pts_band[:, 2].max())
                row_arch[ci_a, 2] = max(row_arch[ci_a, 2], z_local + thick_a)
        sh_bridge.append(row_arch)
    baldric_full = np.concatenate([sf_arr[::-1], np.asarray(sh_bridge, dtype=np.float64), sb_arr], axis=0)
    # Multi-pass non-shrinking clearance projection against BOTH rp_rest AND sh_rest (guarantees 0 buried verts!)
    cloth_all_p = np.concatenate([rp_rest, sh_rest], axis=0)
    cloth_all_n = np.concatenate([rp_norms_rest, sh_norms_rest], axis=0)
    cloth_tree_b = cKDTree(cloth_all_p)
    for pass_b in range(6):
        if pass_b < 4:
            for ci in range(baldric_full.shape[1]):
                baldric_full[:, ci] = gaussian_filter1d(baldric_full[:, ci], sigma=1.0, axis=0, mode="nearest")
        for ri in range(len(baldric_full)):
            for ci in range(baldric_full.shape[1]):
                ds_b, ids_b = cloth_tree_b.query(baldric_full[ri, ci], k=8)
                min_g = 0.72 if ci in (1, 2, 3) else 0.28
                for db_k, idx_k in zip(ds_b, ids_b):
                    if db_k > 3.0:
                        continue
                    nm_b = cloth_all_n[int(idx_k)]
                    gap = float(np.dot(baldric_full[ri, ci] - cloth_all_p[int(idx_k)], nm_b))
                    if gap < min_g:
                        baldric_full[ri, ci] += nm_b * (min_g - gap)
    add_outward_grid(
        "ApprenticeBaldricContinuous", baldric_full, "Leather",
        lambda r, c, m, n: [c / max(1, n - 1) * 0.28, r / max(1, m - 1) * 4.4],
        lambda ctr: np.array([0.0, 0.6, min(ctr[2], 124.0)]),
        binder=robe_bind, seam=False, min_outward_frac=0.80,
    )
    # Brass baldric adjustment buckle flush on front chest strap (t ~ 0.42 -> ri in sf_arr[::-1])
    bb_row = baldric_full[16]
    bb_pt = bb_row[2].copy()
    _, bb_idx = cloth_tree_b.query(bb_pt, k=1)
    bb_nm = unit(cloth_all_n[int(bb_idx)])
    bb_pt = bb_pt + bb_nm * 0.14
    bb_w = robe_bind(bb_pt)
    tan_b = unit(baldric_full[15, 2] - baldric_full[17, 2])
    perp_b = unit(np.cross(bb_nm, tan_b))
    b_box = [
        bb_pt - perp_b * 1.9 - tan_b * 1.2,
        bb_pt + perp_b * 1.9 - tan_b * 1.2,
        bb_pt + perp_b * 1.9 + tan_b * 1.2,
        bb_pt - perp_b * 1.9 + tan_b * 1.2,
        bb_pt - perp_b * 1.9 - tan_b * 1.2,
    ]
    add_tube("ApprenticeBaldricBuckle", b_box, 0.20, "Brass", binder=lambda _p: bb_w, sides=6)

    # 6C. Right-Hip Leather Spell & Reagent Satchel + Tied Parchment Scrolls
    pelvis_w = [[native_idx["pelvis"], 0.85], [native_idx["spine_01"], 0.15]]
    pouch_bind = lambda _p: pelvis_w
    sat_ang = -1.88
    hip_pt = torso_ring_point(sat_ang, 91.0, 0.35)
    p_back = np.array([float(hip_pt[0]), float(hip_pt[1]), 91.0], dtype=np.float64)
    v_out = unit(np.array([math.sin(sat_ang), math.cos(sat_ang), 0.0]))
    w_up = np.array([0.0, 0.0, 1.0])
    u_tan = np.cross(w_up, v_out)
    to_sat = lambda du, dv, dw: p_back + du * u_tan + dv * v_out + dw * w_up
    sp = lambda val, exp_p: math.copysign(abs(val) ** exp_p, val)

    sat_w, sat_t, sat_h = 5.1, 1.65, 5.6
    body_lats = [-0.498 * math.pi] + list(np.linspace(-0.46 * math.pi, 0.46 * math.pi, 16)) + [0.498 * math.pi]
    sat_grid = []
    for li, lat in enumerate(body_lats):
        cl, sl = (0.02 if li in (0, len(body_lats) - 1) else math.cos(lat)), math.sin(lat)
        belly = 1.0 + 0.12 * max(0.0, -sl) - 0.10 * max(0.0, sl)
        sat_grid.append([
            to_sat(sat_w * sp(math.cos(lon), 0.44) * (abs(cl) ** 0.42) * belly,
                   sat_t * (1.0 + sp(math.sin(lon), 0.48) * (abs(cl) ** 0.44) * belly),
                   sat_h * sp(sl, 0.46))
            for lon in np.linspace(0.0, math.tau, 24, endpoint=False)
        ])
    add_outward_grid(
        "ApprenticeSpellSatchel", np.asarray(sat_grid, dtype=np.float64), "Leather",
        lambda r, c, m, n: [c / 24.0, r / max(1, m - 1)],
        lambda _ctr: to_sat(0.0, sat_t, 0.0),
        binder=pouch_bind, seam=True, min_outward_frac=0.86,
    )
    # Satchel flap + brass clasp + twin tied spell scrolls strapped cleanly atop the satchel
    flap_rows, flap_rim, flap_cores = [], [], []
    for uf in np.linspace(-1.0, 1.0, 17):
        du = uf * 5.25
        dw_tip = -1.5 - 1.85 * (max(0.0, 1.0 - uf * uf) ** 1.15)
        c_pts = np.asarray([(-0.10, 4.5), (0.45, 5.85), (1.85, 6.20), (3.15, 5.70), (3.70, 4.10), (3.75, 1.45), (3.60, dw_tip + 0.55), (3.44, dw_tip)], dtype=np.float64)
        for pv in c_pts:
            flap_cores.append(to_sat(du, float(pv[0]), float(pv[1])))
        n2d = []
        for idx_p in range(len(c_pts)):
            tan = c_pts[min(idx_p + 1, len(c_pts) - 1)] - c_pts[max(idx_p - 1, 0)]
            tan /= max(float(np.linalg.norm(tan)), 1e-8)
            n2d.append(np.array([-tan[1], tan[0]], dtype=np.float64))
        ht = 0.20 * (0.18 + 0.82 * (max(0.0, math.sin(math.pi * (uf + 1.0) * 0.5)) ** 0.35))
        prof_2d = (
            [c_pts[k] + ht * n2d[k] for k in range(len(c_pts))]
            + [c_pts[-1] - 0.13 * unit(c_pts[-1] - c_pts[-2])]
            + [c_pts[k] - ht * n2d[k] for k in range(len(c_pts) - 1, -1, -1)]
            + [c_pts[0] + 0.13 * unit(c_pts[0] - c_pts[1])]
        )
        flap_rows.append([to_sat(du, float(pv[0]), float(pv[1])) for pv in prof_2d])
        flap_rim.append(to_sat(du * 0.94, 3.76, dw_tip + 0.30))
    fc_arr = np.asarray(flap_cores, dtype=np.float64)
    add_outward_grid(
        "ApprenticeSatchelFlap", np.asarray(flap_rows, dtype=np.float64), "Leather",
        lambda r, c, m, n: [c / max(1, n), r / max(1, m - 1)],
        lambda ctr: fc_arr[int(np.argmin(np.sum((fc_arr - ctr) ** 2, axis=1)))],
        binder=pouch_bind, seam=True, min_outward_frac=0.84,
    )
    add_tube("ApprenticeSatchelStitch", flap_rim, 0.13, "Thread", binder=pouch_bind)
    add_button("ApprenticeSatchelClasp", to_sat(0.0, 3.80, -2.5), v_out, radius=0.52, height=0.34, mat="Brass", binder=pouch_bind)

    # Twin tied parchment spell scrolls resting cleanly atop satchel!
    for si, (dv_s, dw_s) in enumerate(((1.45, 7.05), (2.75, 6.45))):
        sc_pts = [to_sat(s, dv_s, dw_s) for s in np.linspace(-4.6, 4.6, 12)]
        add_tube(f"ApprenticeSpellScroll_{si}", sc_pts, 0.86, "Scroll", pouch_bind, sides=12)
        for du_tie in (-1.8, 1.8):
            tie_r = [to_sat(du_tie, dv_s + 0.92 * math.cos(a), dw_s + 0.92 * math.sin(a)) for a in np.linspace(0.0, math.tau, 15)]
            add_tube(f"ApprenticeScrollCord_{si}_{du_tie:+.1f}", tie_r, 0.12, "Thread", pouch_bind, sides=6)

    # Left-Hip Small Reagent Pouch + Brass Belt Loop
    l_ang = 1.72
    lhip = torso_ring_point(l_ang, 93.2, 0.35)
    lv_out = unit(np.array([math.sin(l_ang), math.cos(l_ang), 0.0]))
    lu_tan = np.cross(w_up, lv_out)
    to_lp = lambda du, dv, dw: np.array([lhip[0], lhip[1], 93.2]) + du * lu_tan + dv * lv_out + dw * w_up
    lp_grid = []
    for li, lat in enumerate(body_lats):
        cl, sl = (0.02 if li in (0, len(body_lats) - 1) else math.cos(lat)), math.sin(lat)
        lp_grid.append([
            to_lp(2.7 * sp(math.cos(lon), 0.50) * (abs(cl) ** 0.45),
                  1.2 * (1.0 + sp(math.sin(lon), 0.50) * (abs(cl) ** 0.45)),
                  3.2 * sp(sl, 0.48))
            for lon in np.linspace(0.0, math.tau, 20, endpoint=False)
        ])
    add_outward_grid(
        "ApprenticeLeftReagentPouch", np.asarray(lp_grid, dtype=np.float64), "Leather",
        lambda r, c, m, n: [c / 20.0, r / max(1, m - 1)],
        lambda _ctr: to_lp(0.0, 1.2, 0.0),
        binder=pouch_bind, seam=True, min_outward_frac=0.84,
    )
    add_button("ApprenticeLeftPouchStud", to_lp(0.0, 2.45, 0.2), lv_out, radius=0.40, height=0.25, mat="Brass", binder=pouch_bind)
    add_tube(
        "ApprenticeLeftPouchLoop",
        [to_lp(0.0, 0.10, 2.8), to_lp(0.0, 0.05, 5.4), to_lp(0.0, 0.25, 7.6), to_lp(0.0, 0.85, 7.9), to_lp(0.0, 1.15, 6.2), to_lp(0.0, 1.00, 2.8)],
        0.30,
        "Leather",
        pouch_bind,
    )

    # ------------------------------------------------------------------
    # 7. Quantitative Zero-Bleed-Through Quality Gates & Save outfit.json
    # ------------------------------------------------------------------
    p_arr = np.asarray(ps, dtype=np.float64)
    assert np.isfinite(p_arr).all(), "Non-finite apprentice outfit coordinates!"

    robe_tree = cKDTree(rp_rest)
    sh_in_robe = sh_rest[(np.abs(sh_rest[:, 0]) < 10.5) & (sh_rest[:, 2] >= 100.0) & (sh_rest[:, 2] <= 133.5)]
    cov_m = (sh_in_robe[:, 1] < -1.5) | (sh_in_robe[:, 2] < 120.5)
    sh_cov = sh_in_robe[cov_m]
    _, rv_idx = robe_tree.query(sh_cov, k=1)
    bleed_sh = np.sum((sh_cov - rp_rest[rv_idx]) * rp_norms_rest[rv_idx], axis=1)
    shirt_through_robe = int(np.sum(bleed_sh > 0.04))

    tr_cov = trouser_pos[tr_outer_mask & (trouser_pos[:, 2] >= 74.0) & (trouser_pos[:, 2] <= 98.5) & (np.abs(trouser_pos[:, 0]) > 4.5)]
    _, trv_idx = robe_tree.query(tr_cov, k=1)
    bleed_tr = np.sum((tr_cov - rp_rest[trv_idx]) * rp_norms_rest[trv_idx], axis=1)
    trousers_through_robe = int(np.sum(bleed_tr > 0.04))

    print(
        f"[EA-QA] shirt_through_robe={shirt_through_robe} (min_gap={float((-bleed_sh).min()):+.3f}cm) "
        f"trousers_through_robe={trousers_through_robe} (min_gap={float((-bleed_tr).min()):+.3f}cm)",
        flush=True,
    )
    assert shirt_through_robe == 0, f"Shirt pokes through apprentice robe at {shirt_through_robe} verts!"
    assert trousers_through_robe == 0, f"Trousers poke through apprentice robe at {trousers_through_robe} verts!"

    out = {
        "material_slots": slots,
        "positions": ps,
        "triangles": tris,
        "uv": uvs,
        "normals": ns,
        "triangle_materials": mids,
        "weights": weights,
        "parts": parts,
        "bones": teen_bones,
    }
    (APPR_ASM / "outfit.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"ELF_APPRENTICE_OUTFIT_AUTHORED verts={len(ps)} tris={len(tris)} time={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
