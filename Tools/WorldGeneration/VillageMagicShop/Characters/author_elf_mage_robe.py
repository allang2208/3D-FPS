"""Author the Upgraded Ornate Purple Archmage Robe on Kaitlin's female MetaHuman skeleton (342 bones)
and render 6-view Cycles review sheets in Blender 5.1.

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/author_elf_mage_robe.py"

Upgrades over starter BlueMageRobe (keeping identical 342-bone skeleton for player/NPC compatibility):
  1. Royal amethyst jacquard velvet damask (EM_Fabric), sweeping tiered celestial gold skirt (EM_Skirt),
     rich antique champagne-gold embroidery (EM_Embroidery), midnight-indigo silk lining (EM_Lining).
  2. Double-layered scalloped royal velvet shoulder mantle/capelet (Mantle_Lower + Mantle_Upper)
     surface-draped over shoulders/upper torso with turned edges, silk underside, 3D gold edge piping,
     and twin shoulder brooches with amethyst cabochons (old novice RobeHood omitted).
  3. 3D sculpted winged antique-gold collar clasp + faceted royal amethyst cabochon at throat.
  4. 3D sculpted wide V-peak dark-aubergine leather corset waist belt (replacing flat RobeBelt) with
     gold trim rails, ornate filigree oval amethyst buckle, front-left hanging embroidered swallowtail
     stole tab with gold tassel finial, and right-hip hanging 3D brass mini-astrolabe charm on chain.
  5. 3D gold-piped gauntlet cuff accents + 4 outer-seam antique-gold wrist buttons per forearm.
  6. Sleek tailored dark-aubergine heeled leather mage boots (exact ground Z=0, zero skirt clipping).
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np

try:
    import bpy
    from mathutils import Matrix, Quaternion, Vector
    HAS_BPY = True
except ImportError:
    HAS_BPY = False

if not HAS_BPY:
    from scipy.ndimage import gaussian_filter1d
    from scipy.spatial import cKDTree

PROJECT = Path("D:/FPS3D/FPSGAME")
NUN_IN = PROJECT / "SourceAssets/ChapelNun20261115/ProductionR1/Inputs"
PROD_MAGE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Mage")
TEX_DIR = PROD_MAGE / "Textures"
ASM_DIR = PROD_MAGE / "Assembly"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/CharactersR1/Mage")


def smoothstep(lo: float, hi: float, x: np.ndarray | float) -> np.ndarray | float:
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-10)


def row_normals(p: np.ndarray, tri: np.ndarray) -> np.ndarray:
    s = np.zeros_like(p, dtype=np.float64)
    q = p[tri]
    fn = np.cross(q[:, 2] - q[:, 0], q[:, 1] - q[:, 0])
    for k in (0, 1, 2):
        np.add.at(s, tri[:, k], fn)
    return unit(s)


def _rot_from_vec_to_vec(v_from: np.ndarray, v_to: np.ndarray) -> np.ndarray:
    a = unit(v_from)
    b = unit(v_to)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        return np.eye(3) if d > 0.0 else -np.eye(3)
    vx = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + vx + vx @ vx * ((1.0 - d) / (s * s))


def _axis_angle_mat3(axis: np.ndarray, deg: float) -> np.ndarray:
    ax = unit(np.asarray(axis, dtype=np.float64))
    th = math.radians(deg)
    k = np.array([[0.0, -ax[2], ax[1]], [ax[2], 0.0, -ax[0]], [-ax[1], ax[0], 0.0]], dtype=np.float64)
    return np.eye(3) + math.sin(th) * k + (1.0 - math.cos(th)) * (k @ k)


class WeightBinder:
    def __init__(self, pts: np.ndarray, weights: list):
        self.tree = cKDTree(pts)
        self.w = weights

    def __call__(self, q: np.ndarray) -> list:
        pts = np.asarray(q, dtype=np.float64)
        single = pts.ndim == 1
        if single:
            pts = pts[None, :]
        ds, ids = self.tree.query(pts, k=4)
        fac = 1.0 / np.maximum(0.08, ds) ** 2
        fac /= np.sum(fac, axis=1, keepdims=True)
        out = []
        for ii, ff in zip(ids, fac):
            row: dict[int, float] = {}
            for vid, wf in zip(ii, ff):
                for j, w in self.w[int(vid)]:
                    jj = int(j)
                    row[jj] = row.get(jj, 0.0) + float(w) * float(wf)
            top = sorted(row.items(), key=lambda kv: -kv[1])[:8]
            s = sum(v for _, v in top)
            out.append([[int(j), round(float(v / s), 7)] for j, v in top if v / s > 1e-6] if s > 1e-9 else [[0, 1.0]])
        return out[0] if single else out


class MeshAccumulator:
    def __init__(self, slot_names: list[str], fallback_binder: WeightBinder):
        self.slots = slot_names
        self.fallback_binder = fallback_binder
        self.ps: list[list[float]] = []
        self.tris: list[list[int]] = []
        self.uvs: list[list[list[float]]] = []
        self.mids: list[int] = []
        self.ns: list[list[list[float]]] = []
        self.weights: list[list[list[float | int]]] = []
        self.parts: dict[str, list[int]] = {}

    def start_part(self, name: str) -> None:
        self.parts[name] = [len(self.ps), len(self.tris)]

    def close_part(self, name: str) -> None:
        self.parts[name] += [len(self.ps), len(self.tris)]

    def add_vert(self, pos: np.ndarray, w=None) -> int:
        self.ps.append(np.round(pos, 5).tolist())
        self.weights.append(self.fallback_binder(pos) if w is None else w)
        return len(self.ps) - 1

    def add_face(self, ids: list[int], tex: list[list[float]], slot: str, norm=None) -> None:
        orders = [[0, 1, 2]] if len(ids) == 3 else [[0, 1, 2], [0, 2, 3]]
        mid = self.slots.index(slot)
        for order in orders:
            v = [int(ids[i]) for i in order]
            self.tris.append(v)
            self.uvs.append([tex[i] for i in order])
            self.mids.append(mid)
            if norm is None:
                aa, bb, cc = np.array([self.ps[i] for i in v])
                n = np.cross(cc - aa, bb - aa)
                n /= max(float(np.linalg.norm(n)), 1e-9)
                self.ns.append([np.round(n, 5).tolist()] * 3)
            else:
                self.ns.append([norm[i] for i in order])

    def add_outward_grid(
        self,
        name: str,
        coords: np.ndarray,
        mat: str,
        uv_fn,
        ref_center_fn,
        binder=None,
        seam: bool = False,
        min_outward_frac: float = 0.78,
        force_flip: bool | None = None,
    ) -> None:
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
        mean_dot = float(np.mean(dots))
        need_flip = force_flip if force_flip is not None else (mean_dot < 0.0)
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

        self.start_part(name)
        vp = np.empty((m, n), dtype=np.int64)
        for r in range(m):
            for c in range(n):
                w_val = binder(arr[r, c]) if binder is not None else None
                vp[r, c] = self.add_vert(arr[r, c], w_val)
        for t_rc, t_uv in zip(raw_tris, raw_uvs):
            self.add_face(
                [int(vp[rr, cc]) for rr, cc in t_rc],
                t_uv,
                mat,
                norm=[np.round(smooth[rr, cc], 5).tolist() for rr, cc in t_rc],
            )
        self.close_part(name)

    def add_tube(self, name: str, path_pts, radius: float, mat: str, binder=None, sides: int = 8, closed: bool = False) -> None:
        path = np.asarray(path_pts, dtype=np.float64)
        rings = []
        n_p = len(path)
        for j, q in enumerate(path):
            if closed:
                axis = path[(j + 1) % n_p] - path[(j - 1) % n_p]
            else:
                axis = path[min(j + 1, n_p - 1)] - path[max(j - 1, 0)]
            axis /= max(float(np.linalg.norm(axis)), 1e-8)
            ref = np.array([0.0, 1.0, 0.0]) if abs(axis[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
            v = unit(np.cross(axis, ref))
            w = unit(np.cross(axis, v))
            rings.append([q + radius * (v * math.cos(a) + w * math.sin(a)) for a in np.linspace(0.0, math.tau, sides, endpoint=False)])
        if closed:
            rings.append(rings[0])
        self.add_outward_grid(
            name,
            np.asarray(rings, dtype=np.float64),
            mat,
            lambda r, c, m, n: [0.22 * r, c / max(1, n)],
            lambda ctr: path[int(np.argmin(np.sum((path - ctr) ** 2, axis=1)))],
            binder=binder,
            seam=True,
            min_outward_frac=0.82,
        )

    def add_cabochon(self, name: str, center: np.ndarray, normal_dir: np.ndarray, rx: float, rz: float, height: float, mat: str, binder=None, rings_n: int = 7, segs_n: int = 16) -> None:
        n0 = unit(normal_dir)
        ref = np.array([0.0, 0.0, 1.0]) if abs(n0[2]) < 0.92 else np.array([1.0, 0.0, 0.0])
        t1 = unit(np.cross(ref, n0))
        t2 = unit(np.cross(n0, t1))
        rings = []
        for k in range(rings_n):
            phi = (k / (rings_n - 1)) * (0.49 * math.pi)
            cr = max(0.03, math.cos(phi))
            sh = math.sin(phi)
            rings.append([
                center + n0 * (height * sh) + t1 * (rx * cr * math.cos(a)) + t2 * (rz * cr * math.sin(a))
                for a in np.linspace(0.0, math.tau, segs_n, endpoint=False)
            ])
        self.add_outward_grid(
            name,
            np.asarray(rings, dtype=np.float64),
            mat,
            lambda r, c, m, n: [c / max(1, n), r / max(1, m - 1)],
            lambda _ctr: center - n0 * 0.5,
            binder=binder,
            seam=True,
            min_outward_frac=0.80,
        )

    def add_button(self, name: str, center: np.ndarray, normal_dir: np.ndarray, radius: float, height: float, mat: str, binder=None) -> None:
        self.add_cabochon(name, center, normal_dir, radius, radius, height, mat, binder=binder, rings_n=5, segs_n=12)

    def add_double_sided_sheet(
        self,
        name: str,
        outer_grid: np.ndarray,
        inner_grid: np.ndarray,
        outer_mat: str,
        inner_mat: str,
        uv_outer_fn,
        uv_inner_fn,
        ref_center_fn,
        binder,
        seam: bool = False,
        cap_bottom: bool = True,
        cap_sides: bool = True,
        cap_top: bool = False,
    ) -> None:
        """Emit outer sheet (outward normals) + inner lining sheet (inward normals) + closed rim lip."""
        self.add_outward_grid(f"{name}_outer", outer_grid, outer_mat, uv_outer_fn, ref_center_fn, binder=binder, seam=seam, min_outward_frac=0.72)
        # Inner sheet flips winding so normals point inward toward body (away from outer)
        arr = np.asarray(inner_grid, dtype=np.float64)
        m, n, _ = arr.shape
        end_c = n if seam else (n - 1)
        raw_tris, raw_uvs, dots = [], [], []
        for r in range(m - 1):
            for c in range(end_c):
                c2 = (c + 1) % n
                uc2 = n if (seam and c2 == 0) else c2
                quad = [(r, c), (r, c2), (r + 1, c2), (r + 1, c)]
                quv = [uv_inner_fn(r, c, m, n), uv_inner_fn(r, uc2, m, n), uv_inner_fn(r + 1, uc2, m, n), uv_inner_fn(r + 1, c, m, n)]
                for sub in ([0, 1, 2], [0, 2, 3]):
                    t_rc = [quad[k] for k in sub]
                    p0, p1, p2 = [arr[rr, cc] for rr, cc in t_rc]
                    out_n = np.cross(p2 - p0, p1 - p0)
                    ctr = (p0 + p1 + p2) / 3.0
                    ref = np.asarray(ref_center_fn(ctr), dtype=np.float64)
                    dots.append(float(np.dot(out_n, ctr - ref)))
                    raw_tris.append(t_rc)
                    raw_uvs.append([quv[k] for k in sub])
        if float(np.mean(dots)) > 0.0:
            raw_tris = [t[::-1] for t in raw_tris]
            raw_uvs = [u[::-1] for u in raw_uvs]
        smooth = np.zeros_like(arr)
        for t_rc in raw_tris:
            p0, p1, p2 = [arr[rr, cc] for rr, cc in t_rc]
            fn = np.cross(p2 - p0, p1 - p0)
            for rr, cc in t_rc:
                smooth[rr, cc] += fn
        smooth = unit(smooth)
        self.start_part(f"{name}_inner")
        vp = np.empty((m, n), dtype=np.int64)
        for r in range(m):
            for c in range(n):
                vp[r, c] = self.add_vert(arr[r, c], binder(arr[r, c]))
        for t_rc, t_uv in zip(raw_tris, raw_uvs):
            self.add_face([int(vp[rr, cc]) for rr, cc in t_rc], t_uv, inner_mat, norm=[np.round(smooth[rr, cc], 5).tolist() for rr, cc in t_rc])
        self.close_part(f"{name}_inner")

        # Turned bevel rim stitching outer & inner along top edge (row 0), bottom edge (row m-1), and open sides
        if cap_top:
            mid_top = 0.5 * (outer_grid[0] + inner_grid[0])
            mid_top = mid_top.copy()
            mid_top[:, 2] += 0.08
            rim_top = np.stack([inner_grid[0], mid_top, outer_grid[0]], axis=0)
            self.add_outward_grid(
                f"{name}_rim_top",
                rim_top,
                outer_mat,
                lambda r, c, mm, nn: [c / max(1, nn), r * 0.05],
                lambda ctr: ctr - np.array([0.0, 0.0, 2.0]),
                binder=binder,
                seam=seam,
                force_flip=False,
            )
        if cap_bottom:
            mid_bot = 0.5 * (outer_grid[-1] + inner_grid[-1])
            rim_bot = np.stack([outer_grid[-1], mid_bot, inner_grid[-1]], axis=0)
            self.add_outward_grid(
                f"{name}_rim_bot",
                rim_bot,
                outer_mat,
                lambda r, c, mm, nn: [c / max(1, nn), r * 0.05],
                lambda ctr: ctr + np.array([0.0, 0.0, 2.0]),
                binder=binder,
                seam=seam,
                force_flip=False,
            )
        if cap_sides and not seam:
            for col_i, s_tag in ((0, "L"), (n - 1, "R")):
                mid_s = 0.5 * (outer_grid[:, col_i] + inner_grid[:, col_i])
                rim_s = np.stack([outer_grid[:, col_i], mid_s, inner_grid[:, col_i]], axis=0)
                self.add_outward_grid(
                    f"{name}_rim_{s_tag}",
                    rim_s,
                    outer_mat,
                    lambda r, c, mm, nn: [c / max(1, nn), r * 0.05],
                    lambda ctr: ctr - np.array([0.0, 2.0, 0.0]),
                    binder=binder,
                    seam=False,
                    force_flip=(col_i == 0),
                )


def torso_ray_radius(pts_cloud: np.ndarray, origin_xy: np.ndarray, ang: float, z: float, z_tol: float = 1.6, ang_tol: float = 0.14, max_x: float = 22.0) -> float:
    """Measure outer radial envelope of pts_cloud from origin_xy at azimuth ang (0=+Y front, pi=-Y back) & height z."""
    mask = (np.abs(pts_cloud[:, 2] - z) <= z_tol) & (np.abs(pts_cloud[:, 0]) <= max_x)
    sub = pts_cloud[mask]
    if len(sub) == 0:
        return 10.5
    rel = sub[:, :2] - origin_xy[None, :]
    a = np.arctan2(rel[:, 0], rel[:, 1])
    da = np.abs(np.angle(np.exp(1j * (a - ang))))
    band = rel[da <= ang_tol]
    if len(band) == 0:
        return float(np.linalg.norm(rel[int(np.argmin(da))]))
    return float(np.max(np.linalg.norm(band, axis=1)))


def build_mage_outfit_json() -> tuple[dict, list[dict]]:
    t0 = time.time()
    ASM_DIR.mkdir(parents=True, exist_ok=True)
    robe = json.loads((NUN_IN / "native_robe.json").read_text(encoding="utf-8-sig"))
    body = json.loads((NUN_IN / "native_body.json").read_text(encoding="utf-8-sig"))

    bones = robe["bones"]
    bone_idx = {b["name"]: b["index"] for b in bones}
    bpos = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in bones}

    rp = np.asarray(robe["positions"], dtype=np.float64)
    rt = np.asarray(robe["triangles"], dtype=np.int64)
    ru = np.asarray(robe["uv"], dtype=np.float64)
    rn = np.asarray(robe["normals"], dtype=np.float64)
    rm = np.asarray(robe["triangle_materials"], dtype=np.int32)
    rw = robe["weights"]
    rmats = [m["slot"] for m in robe["materials"]]

    # Slot palette for the Upgraded Purple Archmage Robe
    slots = ["Fabric", "Skirt", "Embroidery", "Lining", "Leather", "Gold", "Amethyst"]
    slot_map = {
        "RobeBody": "Fabric",
        "RobeSleeves": "Fabric",
        "RobeCuffs": "Embroidery",
        "SleeveLining": "Lining",
        "RobeSkirt": "Skirt",
        "RobeEmbroidery": "Embroidery",
        "TorsoLining": "Lining",
        # Deliberately omit old RobeHood (replaced by royal scalloped mantle),
        # old flat RobeBelt/RobeSilver/RobeGem (replaced by sculpted 3D corset belt, winged clasp, buckle, astrolabe),
        # and hidden RobeSimulationProxy!
    }

    # Build filtered base robe cloud for exact surface fitting & weight binding
    # Strip the old wide open nun hood-collar flange from RobeEmbroidery (Z>133.5), TorsoLining (Z>134.5 & back tongue),
    # and RobeBody/RobeSleeves/SleeveLining upper shoulder peaks (Z>135.8) so our tailored standing collar & double velvet mantle
    # form a 100% smooth couture shoulder silhouette with ZERO jagged poke-through!
    tri_ctrs = rp[rt].mean(axis=1)
    keep_mask = np.array([
        (rmats[int(m)] in slot_map)
        and not (rmats[int(m)] == "TorsoLining" and tri_ctrs[ti, 1] < -4.5 and tri_ctrs[ti, 2] > 112.0)
        and not (rmats[int(m)] == "TorsoLining" and tri_ctrs[ti, 2] > 134.5)
        and not (rmats[int(m)] == "SleeveLining" and abs(tri_ctrs[ti, 0]) < 15.0 and tri_ctrs[ti, 1] < -4.5 and tri_ctrs[ti, 2] > 113.0)
        and not (rmats[int(m)] == "RobeEmbroidery" and tri_ctrs[ti, 2] > 133.5)
        and not (rmats[int(m)] in ("RobeBody", "RobeSleeves", "SleeveLining") and tri_ctrs[ti, 2] > 135.8)
        for ti, m in enumerate(rm)
    ], dtype=bool)
    kept_tris = rt[keep_mask]
    kept_mids_old = rm[keep_mask]
    kept_uv = ru[keep_mask]
    kept_n = rn[keep_mask]

    used_v, inv_v = np.unique(kept_tris, return_inverse=True)
    base_pos = rp[used_v].copy()
    base_w = [rw[int(i)] for i in used_v]
    base_tris = inv_v.reshape(-1, 3)

    # Add subtle organic vertical cloth drapery ripples to lower skirt (Z < 92 cm) so it drapes naturally instead of a rigid cone!
    skirt_sid_pre = rmats.index("RobeSkirt")
    skirt_local_v = np.unique(base_tris[kept_mids_old == skirt_sid_pre])
    for vi_s in skirt_local_v:
        z_s = float(base_pos[vi_s, 2])
        if z_s < 92.0:
            x_s, y_s = float(base_pos[vi_s, 0]), float(base_pos[vi_s, 1]) - 1.5
            r_s = math.hypot(x_s, y_s)
            if r_s > 6.0:
                ang_s = math.atan2(x_s, y_s)
                t_d = ((92.0 - z_s) / 88.0) ** 1.35
                # Soft natural velvet folds (plus subtle extra outward ease so folds NEVER clip boots!)
                drape_r = t_d * (0.35 + 0.42 * math.cos(ang_s * 10.0) + 0.22 * math.sin(ang_s * 6.0 + 0.7))
                base_pos[vi_s, 0] += (x_s / r_s) * drape_r
                base_pos[vi_s, 1] += (y_s / r_s) * drape_r

    robe_binder = WeightBinder(base_pos, base_w)
    acc = MeshAccumulator(slots, robe_binder)

    # 1. Emit upgraded base robe meshes (re-textured onto our royal amethyst velvet/damask/gold PBR set)
    acc.start_part("BasePurpleArchmageRobe")
    for xyz, w_row in zip(base_pos, base_w):
        acc.add_vert(xyz, w_row)
    for tri, uv_r, n_r, old_m in zip(base_tris, kept_uv, kept_n, kept_mids_old):
        new_slot = slot_map[rmats[int(old_m)]]
        # Tile Fabric UV slightly finer so damask medallions read crisp and aristocratic across torso & sleeves
        uv_use = uv_r.copy()
        if new_slot == "Fabric":
            uv_use = uv_use * 1.45
        acc.add_face(tri.tolist(), np.round(uv_use, 6).tolist(), new_slot, norm=np.round(n_r, 5).tolist())
    acc.close_part("BasePurpleArchmageRobe")

    # Separate clouds for precise zero-clipping surface fitting (use KEPT base geometry so stripped hood/shoulder peaks don't distort!)
    def slot_verts(slot_name: str) -> np.ndarray:
        sid = rmats.index(slot_name)
        vs = np.unique(rt[(rm == sid) & keep_mask])
        return rp[vs]

    body_shell = slot_verts("RobeBody")
    sleeve_shell = slot_verts("RobeSleeves")
    sleeve_lin_shell = slot_verts("SleeveLining")
    skirt_shell = slot_verts("RobeSkirt")
    cuff_shell = slot_verts("RobeCuffs")
    upper_cloud = np.concatenate([body_shell, sleeve_shell, sleeve_lin_shell], axis=0)
    waist_cloud = np.concatenate([body_shell[body_shell[:, 2] <= 112.0], skirt_shell[skirt_shell[:, 2] >= 84.0]], axis=0)

    # Helper to guarantee outward clearance over a target surface cloud
    upper_tree = cKDTree(upper_cloud)
    upper_all_n = row_normals(rp, rt)
    skirt_tree = cKDTree(skirt_shell)
    skirt_sid = rmats.index("RobeSkirt")
    skirt_v_ids = np.unique(rt[rm == skirt_sid])
    skirt_binder = WeightBinder(rp[skirt_v_ids], [rw[int(i)] for i in skirt_v_ids])
    cuff_sid = rmats.index("RobeCuffs")
    cuff_v_ids = np.unique(rt[rm == cuff_sid])
    cuff_binder = WeightBinder(rp[cuff_v_ids], [rw[int(i)] for i in cuff_v_ids])

    # ------------------------------------------------------------------
    # 2A. UPGRADE A0: Watertight Royal Velvet Standing Collar + 360° Domed Collar-to-Mantle Yoke
    # ------------------------------------------------------------------
    # Measure the ACTUAL stitched Meshy neck contour directly from head_stitched.npz so the collar hugs
    # the neck with exact +0.16 cm clearance (ZERO hollow gap from top-down FPS angle, ZERO skin poke-through!).
    head_npz_path = ASM_DIR / "head_stitched.npz"
    if head_npz_path.exists():
        _hnpz = np.load(head_npz_path)
        _hp = np.asarray(_hnpz["p"], dtype=np.float64)
        neck_cloud = _hp[(_hp[:, 2] >= 134.8) & (_hp[:, 2] <= 142.2) & (np.abs(_hp[:, 0]) < 7.2)]
        neck_xy = np.median(neck_cloud[:, :2], axis=0)
    else:
        neck_cloud = np.zeros((0, 3), dtype=np.float64)
        neck_xy = np.array([0.0, 0.2], dtype=np.float64)

    def neck_ray_radius(ang: float, z: float) -> float:
        if len(neck_cloud) == 0:
            return 4.55
        mask = np.abs(neck_cloud[:, 2] - z) <= 1.25
        sub = neck_cloud[mask] if np.any(mask) else neck_cloud
        rel = sub[:, :2] - neck_xy[None, :]
        a = np.arctan2(rel[:, 0], rel[:, 1])
        da = np.abs(np.angle(np.exp(1j * (a - ang))))
        band = rel[da <= 0.20]
        if len(band) == 0:
            return float(np.linalg.norm(rel[int(np.argmin(da))]))
        return float(np.max(np.linalg.norm(band, axis=1)))

    n_col_ang = 72
    col_angs = np.linspace(0.0, math.tau, n_col_ang, endpoint=False)
    col_c_front = np.cos(col_angs)
    col_s_side = np.abs(np.sin(col_angs))
    col_back_v = np.maximum(0.0, -col_c_front)

    # Smooth continuous 360° neck radius envelope (guaranteed >= raw neck radius at every azimuth!)
    neck_r_raw = np.array([max(neck_ray_radius(float(a), 138.0), neck_ray_radius(float(a), 140.0)) for a in col_angs], dtype=np.float64)
    neck_r_sm = np.maximum(neck_r_raw, gaussian_filter1d(neck_r_raw, sigma=2.0, mode="wrap"))

    def neck_r_interp(ang: float) -> float:
        a_mod = ang % math.tau
        return float(np.interp(a_mod, np.append(col_angs, math.tau), np.append(neck_r_sm, neck_r_sm[0])))

    neck1_id = bone_idx["neck_01"]
    spine5_id = bone_idx["spine_05"]

    def collar_binder(pt: np.ndarray) -> list:
        # Smooth weight blend: upper collar tracks neck_01/spine_05 in lockstep with lower neck cylinder;
        # lower yoke tracks spine_05/clavicles from robe_binder so idle breathing never cracks open a gap!
        w_robe = robe_binder(pt)
        t_up = float(smoothstep(135.8, 140.4, pt[2]))
        merged: dict[int, float] = {}
        for bk, bv in w_robe:
            merged[int(bk)] = merged.get(int(bk), 0.0) + (1.0 - 0.55 * t_up) * float(bv)
        merged[neck1_id] = merged.get(neck1_id, 0.0) + 0.35 * t_up
        merged[spine5_id] = merged.get(spine5_id, 0.0) + 0.20 * t_up
        pairs = sorted(merged.items(), key=lambda it: -it[1])[:8]
        tot = sum(v for _, v in pairs)
        return [[int(bk), round(float(bv / tot), 7)] for bk, bv in pairs if bv / tot > 1e-6] if tot > 1e-9 else [[spine5_id, 1.0]]

    # 2A-1. Fitted Royal Velvet Standing Collar (360° couture archmage gorget hugging the neck with ZERO void!)
    n_col_row = 9
    col_z_top = 140.4 - 1.35 * np.maximum(0.0, col_c_front) ** 1.6 + 1.10 * (col_back_v ** 1.3)
    col_z_bot = 133.2 - 0.90 * np.maximum(0.0, col_c_front) + 1.10 * col_back_v
    col_outer = np.zeros((n_col_row, n_col_ang, 3), dtype=np.float64)
    col_inner = np.zeros((n_col_row, n_col_ang, 3), dtype=np.float64)
    for ri, tv in enumerate(np.linspace(0.0, 1.0, n_col_row)):
        # Upper 55% hugs silk-tight around neck (+0.05..+0.64 cm, zero dark crescent gap); lower 45% flares smoothly inside chest/yoke
        flare = 1.90 * (smoothstep(0.45, 1.0, tv) ** 1.25)
        in_hug = 0.05 * (1.0 - smoothstep(0.0, 0.25, tv)) - 0.10 * smoothstep(0.15, 0.45, tv)
        for ci, ang in enumerate(col_angs):
            zc = float(col_z_top[ci] * (1.0 - tv) + col_z_bot[ci] * tv)
            rn_c = max(float(neck_r_sm[ci]), neck_ray_radius(float(ang), zc))
            r_in = rn_c + in_hug + flare * 0.70
            r_out = rn_c + 0.64 + flare
            sx, sy = math.sin(float(ang)), math.cos(float(ang))
            col_outer[ri, ci] = [neck_xy[0] + sx * r_out, neck_xy[1] + sy * r_out, zc]
            col_inner[ri, ci] = [neck_xy[0] + sx * r_in, neck_xy[1] + sy * r_in, zc]

    acc.add_double_sided_sheet(
        "ArchmageInnerCollar",
        col_outer,
        col_inner,
        "Fabric",
        "Fabric",
        lambda r, c, m, n: [c / max(1, n) * 2.4, r / max(1, m - 1) * 0.45],
        lambda r, c, m, n: [c / max(1, n) * 2.0, r / max(1, m - 1) * 0.45],
        lambda ctr: np.array([neck_xy[0], neck_xy[1], ctr[2]]),
        binder=collar_binder,
        seam=True,
        cap_top=True,
        cap_bottom=True,
        cap_sides=False,
    )
    # Crisp 3D antique-gold braided trim piping along the full 360° standing collar top rim + subtle base collar fillet
    col_rim_path = 0.5 * (col_outer[0] + col_inner[0])
    col_rim_path[:, 2] += 0.10
    acc.add_tube("InnerCollarGoldRim", col_rim_path, 0.17, "Gold", binder=collar_binder, sides=8, closed=True)
    col_base_gold = col_outer[3].copy()
    acc.add_tube("InnerCollarBaseGoldRim", col_base_gold, 0.14, "Gold", binder=collar_binder, sides=8, closed=True)

    # 2A-2. Continuous 360° Internal Collar-to-Chest Velvet Seal (raised flush into standing collar base -> ZERO black crescent trench!)
    n_yk_row = 12
    yk_z_in = 139.2 - 0.55 * np.maximum(0.0, col_c_front) ** 1.5 + 0.90 * (col_back_v ** 1.2)
    yk_z_out = 132.4 + 0.80 * col_s_side + 1.40 * col_back_v
    yk_r_out = np.zeros(n_col_ang, dtype=np.float64)
    for ci, ang in enumerate(col_angs):
        r_body_env = torso_ray_radius(upper_cloud, neck_xy, float(ang), float(yk_z_out[ci]), z_tol=2.0, ang_tol=0.18, max_x=15.0)
        # Tuck bottom edge smoothly INSIDE RobeBody (-0.75 cm) so the front chest embroidery rises seamlessly into the clasp!
        r_target = r_body_env - 0.75
        yk_r_out[ci] = max(float(neck_r_sm[ci]) + 1.8, min(r_target, float(neck_r_sm[ci]) + 4.2))
    yk_r_out = gaussian_filter1d(yk_r_out, sigma=2.2, mode="wrap")

    yk_outer = np.zeros((n_yk_row, n_col_ang, 3), dtype=np.float64)
    yk_inner = np.zeros((n_yk_row, n_col_ang, 3), dtype=np.float64)
    for ri, tv in enumerate(np.linspace(0.0, 1.0, n_yk_row)):
        r_t = float(tv ** 0.88)
        z_t = float(tv ** 1.15)
        for ci, ang in enumerate(col_angs):
            r_start = float(neck_r_sm[ci]) + 0.18
            front_w = max(0.0, float(col_c_front[ci])) ** 1.8
            mid_bulge = 0.25 * front_w * math.sin(tv * math.pi)
            r_cur = r_start * (1.0 - r_t) + float(yk_r_out[ci]) * r_t + mid_bulge
            z_cur = float(yk_z_in[ci]) * (1.0 - z_t) + float(yk_z_out[ci]) * z_t
            sx, sy = math.sin(float(ang)), math.cos(float(ang))
            yk_outer[ri, ci] = [neck_xy[0] + sx * r_cur, neck_xy[1] + sy * r_cur, z_cur]
            yk_inner[ri, ci] = [neck_xy[0] + sx * max(r_start - 0.04, r_cur - 0.24), neck_xy[1] + sy * max(r_start - 0.04, r_cur - 0.24), z_cur - 0.26]

    acc.add_double_sided_sheet(
        "ArchmageCollarYoke",
        yk_outer,
        yk_inner,
        "Fabric",
        "Lining",
        lambda r, c, m, n: [c / max(1, n) * 2.4, r / max(1, m - 1) * 0.55],
        lambda r, c, m, n: [c / max(1, n) * 2.0, r / max(1, m - 1) * 0.55],
        lambda ctr: np.array([neck_xy[0], neck_xy[1], ctr[2] - 2.5]),
        binder=collar_binder,
        seam=True,
        cap_top=False,
        cap_bottom=True,
        cap_sides=False,
    )
    print(
        f"EM_COLLAR_YOKE neck_xy=({neck_xy[0]:.2f},{neck_xy[1]:.2f}) "
        f"neck_r=[{neck_r_sm.min():.2f},{neck_r_sm.max():.2f}] "
        f"col_z_top=[{col_z_top.min():.2f},{col_z_top.max():.2f}]",
        flush=True,
    )

    # ------------------------------------------------------------------
    # 2B. UPGRADE A: Double-Layered Scalloped Royal Velvet Shoulder Mantle / Capelet
    # ------------------------------------------------------------------
    # Spans cleanly from the outer base of ArchmageInnerCollar across ArchmageCollarYoke & shoulders,
    # parted cleanly at center front (ang in [0.18, 2*pi - 0.18]) over the solid velvet yoke so the winged clasp shines!
    def build_mantle_tier(
        tag: str,
        z_top_front: float,
        z_top_back: float,
        drop_front: float,
        drop_side: float,
        drop_back: float,
        base_offset: float,
        flare_extra: float,
        scallop_amp: float,
        scallop_freq: int,
        thickness: float,
        outer_mat: str,
        pipe_radius: float,
        embroidered_hem_rows: int = 0,
    ) -> tuple[np.ndarray, np.ndarray]:
        n_ang = 96
        n_row = 20
        # Azimuth 0 = center front (+Y); leave crisp center-front lapel opening +/- 0.16 rad over solid ArchmageCollarYoke
        angs = np.linspace(0.16, math.tau - 0.16, n_ang)
        c_front = np.cos(angs)           # +1 front, -1 back
        s_side = np.abs(np.sin(angs))    # +1 over shoulders
        z_top_arr = z_top_back + (z_top_front - z_top_back) * (0.5 + 0.5 * c_front)
        back_v = np.maximum(0.0, -c_front) ** 1.5
        front_lapel = np.maximum(0.0, c_front) ** 1.4
        sc_env = smoothstep(0.28, 0.72, np.minimum(angs, math.tau - angs))
        scallop = scallop_amp * sc_env * (0.5 - 0.5 * np.cos(scallop_freq * angs))
        drop_arr = (
            drop_side * (s_side ** 1.1)
            + drop_back * back_v
            + drop_front * front_lapel
            + scallop
        )
        z_bot_arr = z_top_arr - drop_arr

        # Measure smooth continuous shoulder-base radius envelope & seat top ring LOCKED INSIDE ArchmageInnerCollar (ZERO black gap!)
        origin_xy = neck_xy.copy()
        r_collar_arr = np.array([neck_r_interp(float(a)) + 0.06 for a in angs], dtype=np.float64)
        r_sh_raw = np.zeros(n_ang, dtype=np.float64)
        for ci, ang in enumerate(angs):
            r_mid = torso_ray_radius(upper_cloud, origin_xy, float(ang), 130.5, z_tol=2.2, ang_tol=0.18, max_x=19.2)
            r_cap = 15.0 + 2.6 * (s_side[ci] ** 1.15) + 1.2 * back_v[ci]
            r_sh_raw[ci] = min(max(r_mid, r_collar_arr[ci] + 4.5), r_cap)
        r_sh_arr = gaussian_filter1d(r_sh_raw, sigma=3.8, mode="nearest")
        # Natural graceful downward slope over feminine trapezius & deltoid (ZERO boxy 90° shoulder pads!)
        z_sh_arr = z_top_arr - (6.4 + 3.0 * (s_side ** 1.05) + 1.0 * back_v)

        # Build graceful sloped shoulder curve (tv in [0, 0.52]) transitioning seamlessly into vertical capelet drape!
        rad_mat = np.zeros((n_row, n_ang), dtype=np.float64)
        z_mat = np.zeros((n_row, n_ang), dtype=np.float64)
        split_tv = 0.52
        for ri, tv in enumerate(np.linspace(0.0, 1.0, n_row)):
            if tv <= split_tv:
                u = tv / split_tv
                # Natural trapezius slope from collar base -> smooth rounded deltoid shoulder cap!
                r_frac = math.sin(u * 0.5 * math.pi) ** 0.94
                z_frac = 0.54 * u + 0.46 * (1.0 - math.cos(u * 0.5 * math.pi))
                for ci in range(n_ang):
                    rad_mat[ri, ci] = r_collar_arr[ci] + (r_sh_arr[ci] - r_collar_arr[ci]) * r_frac
                    z_mat[ri, ci] = z_top_arr[ci] - (z_top_arr[ci] - z_sh_arr[ci]) * z_frac
            else:
                u = (tv - split_tv) / (1.0 - split_tv)
                for ci, ang in enumerate(angs):
                    z_cur = z_sh_arr[ci] * (1.0 - u) + z_bot_arr[ci] * u
                    z_mat[ri, ci] = z_cur
                    r_env = torso_ray_radius(upper_cloud, origin_xy, float(ang), float(z_cur), z_tol=1.8, ang_tol=0.18, max_x=19.8)
                    r_cap = 15.6 + 3.0 * (s_side[ci] ** 1.1) + 1.4 * back_v[ci]
                    r_target = max(r_sh_arr[ci] + 0.65 * u, min(r_env, r_cap))
                    rad_mat[ri, ci] = r_sh_arr[ci] * (1.0 - u) + r_target * u

        for ri in range(1, n_row):
            rad_mat[ri] = gaussian_filter1d(rad_mat[ri], sigma=2.2, mode="nearest")
            z_mat[ri] = gaussian_filter1d(z_mat[ri], sigma=1.6, mode="nearest")
        for ri in range(1, n_row):
            rad_mat[ri] = np.maximum(rad_mat[ri], rad_mat[ri - 1] * (0.985 + 0.015 * (s_side ** 1.2)))
        for ci in range(n_ang):
            # Smooth rows 1..end while keeping row 0 STRICTLY PINNED inside ArchmageInnerCollar!
            rad_mat[1:, ci] = gaussian_filter1d(rad_mat[1:, ci], sigma=1.1, mode="nearest")
            z_mat[1:, ci] = gaussian_filter1d(z_mat[1:, ci], sigma=0.9, mode="nearest")
        rad_mat[0, :] = r_collar_arr
        z_mat[0, :] = z_top_arr

        outer_grid = np.zeros((n_row, n_ang, 3), dtype=np.float64)
        inner_grid = np.zeros((n_row, n_ang, 3), dtype=np.float64)
        for ri, tv in enumerate(np.linspace(0.0, 1.0, n_row)):
            ease = 0.0 if ri == 0 else (base_offset * smoothstep(0.04, 0.35, tv) + flare_extra * (tv ** 1.45))
            wave = 0.22 * (tv ** 1.7) * np.sin(angs * 9.0) * sc_env
            for ci, ang in enumerate(angs):
                r_o = rad_mat[ri, ci] + ease + wave[ci]
                r_i = max(rad_mat[ri, ci] + max(0.0, ease - thickness), r_o - thickness) if ri > 0 else max(r_o - 0.14, r_collar_arr[ci] - 0.14)
                sx, sy = math.sin(float(ang)), math.cos(float(ang))
                outer_grid[ri, ci] = [origin_xy[0] + sx * r_o, origin_xy[1] + sy * r_o, z_mat[ri, ci]]
                inner_grid[ri, ci] = [origin_xy[0] + sx * r_i, origin_xy[1] + sy * r_i, z_mat[ri, ci] - 0.06 * (1.0 - tv)]

        # Multi-pass outward clearance WITH continuous smoothing on every pass (rows 2..end only; row 0 stays locked inside collar!)
        for pass_i in range(20):
            moved = 0
            for ri in range(2, n_row):
                pts_row = outer_grid[ri]
                ds_u, idx_u = upper_tree.query(pts_row, k=1)
                for ci in range(n_ang):
                    ray_xy = unit(np.array([pts_row[ci, 0] - origin_xy[0], pts_row[ci, 1] - origin_xy[1], 0.0]))
                    diff = pts_row[ci] - upper_cloud[int(idx_u[ci])]
                    rad_gap = float(np.dot(diff[:2], ray_xy[:2]))
                    min_gap = max(base_offset, 0.44) + 0.22 * (ri / (n_row - 1))
                    if ds_u[ci] < 3.2 and rad_gap < min_gap:
                        push = min(min_gap - rad_gap, 4.5)
                        outer_grid[ri, ci, :2] += ray_xy[:2] * push
                        inner_grid[ri, ci, :2] += ray_xy[:2] * max(0.0, push - 0.06)
                        moved += 1
                if pass_i < 10:
                    sm_o = gaussian_filter1d(outer_grid[ri], sigma=2.2, axis=0, mode="nearest")
                    r_cur = np.hypot(outer_grid[ri, :, 0] - origin_xy[0], outer_grid[ri, :, 1] - origin_xy[1])
                    r_sm = np.hypot(sm_o[:, 0] - origin_xy[0], sm_o[:, 1] - origin_xy[1])
                    r_best = np.maximum(r_cur, r_sm)
                    ang_r = np.arctan2(sm_o[:, 0] - origin_xy[0], sm_o[:, 1] - origin_xy[1])
                    outer_grid[ri, :, 0] = origin_xy[0] + np.sin(ang_r) * r_best
                    outer_grid[ri, :, 1] = origin_xy[1] + np.cos(ang_r) * r_best
                    inner_grid[ri, :, 0] = origin_xy[0] + np.sin(ang_r) * np.maximum(r_best - thickness, r_best * 0.96)
                    inner_grid[ri, :, 1] = origin_xy[1] + np.cos(ang_r) * np.maximum(r_best - thickness, r_best * 0.96)
            if pass_i >= 4 and moved == 0:
                break
        # Final 2D butter-smooth along rows 1..end (row 0 stays PINNED tightly inside ArchmageInnerCollar!)
        for ci in range(n_ang):
            sm_x = gaussian_filter1d(outer_grid[1:, ci, 0], sigma=1.25, mode="nearest")
            sm_y = gaussian_filter1d(outer_grid[1:, ci, 1], sigma=1.25, mode="nearest")
            sm_z = gaussian_filter1d(outer_grid[1:, ci, 2], sigma=1.45, mode="nearest")
            r_cur = np.hypot(outer_grid[1:, ci, 0] - origin_xy[0], outer_grid[1:, ci, 1] - origin_xy[1])
            r_sm = np.hypot(sm_x - origin_xy[0], sm_y - origin_xy[1])
            r_best = np.maximum(r_cur, r_sm)
            ang_c = np.arctan2(sm_x - origin_xy[0], sm_y - origin_xy[1])
            outer_grid[1:, ci, 0] = origin_xy[0] + np.sin(ang_c) * r_best
            outer_grid[1:, ci, 1] = origin_xy[1] + np.cos(ang_c) * r_best
            outer_grid[1:, ci, 2] = sm_z
            inner_grid[1:, ci, 0] = origin_xy[0] + np.sin(ang_c) * np.maximum(r_best - thickness, r_best * 0.96)
            inner_grid[1:, ci, 1] = origin_xy[1] + np.cos(ang_c) * np.maximum(r_best - thickness, r_best * 0.96)
            inner_grid[1:, ci, 2] = sm_z
        for ri in range(1, n_row):
            outer_grid[ri, :, 2] = np.minimum(outer_grid[ri, :, 2], outer_grid[ri - 1, :, 2] - 0.12)
            inner_grid[ri, :, 2] = np.minimum(inner_grid[ri, :, 2], inner_grid[ri - 1, :, 2] - 0.12)
        for _pf in range(3):
            for ri in range(2, n_row):
                pts_row = outer_grid[ri]
                ds_u, idx_u = upper_tree.query(pts_row, k=1)
                for ci in range(n_ang):
                    for org in (origin_xy, np.array([0.0, 0.2], dtype=np.float64)):
                        ray_xy = unit(np.array([pts_row[ci, 0] - org[0], pts_row[ci, 1] - org[1], 0.0]))
                        diff = pts_row[ci] - upper_cloud[int(idx_u[ci])]
                        rad_gap = float(np.dot(diff[:2], ray_xy[:2]))
                        min_gap = max(base_offset, 0.54) + 0.20 * (ri / (n_row - 1))
                        if ds_u[ci] < 3.6 and rad_gap < min_gap:
                            push = min(min_gap - rad_gap, 4.5)
                            outer_grid[ri, ci, :2] += ray_xy[:2] * push
                            inner_grid[ri, ci, :2] += ray_xy[:2] * max(0.0, push - 0.06)

        if embroidered_hem_rows > 0:
            # Split cleanly: lush matte velvet damask (Fabric) over shoulder top + ornate celestial Embroidery ONLY along scalloped hem border!
            split_r = n_row - 1 - embroidered_hem_rows
            acc.add_double_sided_sheet(
                f"{tag}_top",
                outer_grid[:split_r + 1],
                inner_grid[:split_r + 1],
                "Fabric",
                "Lining",
                lambda r, c, m, n: [c / max(1, n - 1) * 2.2, r / max(1, m - 1) * 0.65],
                lambda r, c, m, n: [c / max(1, n - 1) * 2.0, r / max(1, m - 1) * 0.65],
                lambda ctr: np.array([origin_xy[0], origin_xy[1], ctr[2] - 1.5]),
                binder=robe_binder,
                seam=False,
                cap_top=False,
                cap_bottom=False,
            )
            acc.add_double_sided_sheet(
                f"{tag}_hemband",
                outer_grid[split_r:],
                inner_grid[split_r:],
                "Embroidery",
                "Lining",
                lambda r, c, m, n: [c / max(1, n - 1) * 2.6, 0.04 + 0.92 * (r / max(1, m - 1))],
                lambda r, c, m, n: [c / max(1, n - 1) * 2.0, r / max(1, m - 1) * 0.4],
                lambda ctr: np.array([origin_xy[0], origin_xy[1], ctr[2] - 1.5]),
                binder=robe_binder,
                seam=False,
                cap_top=False,
                cap_bottom=True,
            )
        else:
            acc.add_double_sided_sheet(
                tag,
                outer_grid,
                inner_grid,
                outer_mat,
                "Lining",
                lambda r, c, m, n: [c / max(1, n - 1) * 2.4, r / max(1, m - 1) * 0.95],
                lambda r, c, m, n: [c / max(1, n - 1) * 2.0, r / max(1, m - 1) * 1.0],
                lambda ctr: np.array([origin_xy[0], origin_xy[1], ctr[2] - 1.5]),
                binder=robe_binder,
                seam=False,
                cap_top=False,
            )

        # Continuous 3D antique-gold beaded trim piping tracing the full scalloped bottom & front lapel edges
        hem_path = outer_grid[-1].copy()
        hem_path[:, 2] -= 0.06
        acc.add_tube(f"{tag}_gold_hem_piping", hem_path, pipe_radius, "Gold", binder=robe_binder, sides=8)
        for col_i, s_tag in ((0, "L"), (n_ang - 1, "R")):
            acc.add_tube(f"{tag}_gold_lapel_{s_tag}", outer_grid[:, col_i], pipe_radius * 0.85, "Gold", binder=robe_binder, sides=6)

        return outer_grid, inner_grid

    # Lower primary velvet mantle (graceful feminine drape over shoulders & V-pointed upper back)
    mantle_lo_out, _ = build_mantle_tier(
        tag="ArchmageMantleLower",
        z_top_front=137.8,
        z_top_back=139.6,
        drop_front=13.5,
        drop_side=15.8,
        drop_back=25.5,
        base_offset=0.36,
        flare_extra=0.72,
        scallop_amp=1.35,
        scallop_freq=10,
        thickness=0.30,
        outer_mat="Fabric",
        pipe_radius=0.20,
    )

    # Upper scalloped velvet mantle overlay tier (matte damask shoulder top + gilded celestial embroidered scalloped border!)
    mantle_hi_out, _ = build_mantle_tier(
        tag="ArchmageMantleUpper",
        z_top_front=138.4,
        z_top_back=140.0,
        drop_front=8.2,
        drop_side=10.4,
        drop_back=15.8,
        base_offset=0.70,
        flare_extra=0.78,
        scallop_amp=1.05,
        scallop_freq=12,
        thickness=0.26,
        outer_mat="Fabric",
        pipe_radius=0.17,
        embroidered_hem_rows=6,
    )

    # Twin sculpted antique-gold shoulder brooches + faceted amethyst studs flush-seated on upper mantle shoulder crest
    for side_s, tag_s in ((1, "L"), (-1, "R")):
        ci_br = 15 if side_s > 0 else (mantle_hi_out.shape[1] - 16)
        br_pt = mantle_hi_out[4, ci_br].copy()
        br_nrm = unit(np.array([0.65 * (br_pt[0] - neck_xy[0]), 0.80 * (br_pt[1] - neck_xy[1]) + 3.0, 8.5]))
        br_w = robe_binder(br_pt)
        acc.add_cabochon(f"ShoulderBroochBezel_{tag_s}", br_pt - br_nrm * 0.04, br_nrm, 1.25, 1.60, 0.34, "Gold", binder=lambda _p, w=br_w: w)
        acc.add_cabochon(f"ShoulderBroochGem_{tag_s}", br_pt + br_nrm * 0.22, br_nrm, 0.82, 1.12, 0.40, "Amethyst", binder=lambda _p, w=br_w: w)

    # ------------------------------------------------------------------
    # 3. UPGRADE B: 3D Winged Antique-Gold Collar Clasp + Faceted Amethyst Cabochon
    # ------------------------------------------------------------------
    # Seat flush directly onto the front face of ArchmageInnerCollar / ArchmageCollarYoke at ang=0!
    front_col_pt = col_outer[2, 0].copy()
    front_yk_pt = yk_outer[2, 0].copy()
    clasp_y = max(float(front_col_pt[1]), float(front_yk_pt[1])) + 0.36
    clasp_ctr = np.array([neck_xy[0], clasp_y, 137.45], dtype=np.float64)
    clasp_nrm = unit(np.array([0.0, 0.95, 0.30]))
    clasp_w = collar_binder(clasp_ctr)

    # Central baroque gold bezel + faceted royal amethyst gem
    acc.add_cabochon("CollarClaspBezel", clasp_ctr - clasp_nrm * 0.08, clasp_nrm, 1.45, 1.85, 0.44, "Gold", binder=lambda _p: clasp_w, rings_n=6, segs_n=18)
    acc.add_cabochon("CollarClaspAmethyst", clasp_ctr + clasp_nrm * 0.24, clasp_nrm, 0.96, 1.32, 0.54, "Amethyst", binder=lambda _p: clasp_w, rings_n=7, segs_n=18)

    # Sculpted curved gilded filigree wings hugging tightly along the velvet collar & mantle lapels!
    r_clasp_arc = float(clasp_ctr[1] - neck_xy[1])
    for side_s, tag_s in ((1, "L"), (-1, "R")):
        for feather_i, (dz0, dz1, span_ang, rad_f) in enumerate(((0.48, 0.95, 0.68, 0.23), (0.04, 0.18, 0.58, 0.21), (-0.44, -0.62, 0.46, 0.18))):
            wing_path = []
            for t in np.linspace(0.0, 1.0, 9):
                ang_w = side_s * (0.18 + span_ang * t)
                r_w = max(r_clasp_arc, neck_r_interp(ang_w) + 0.82) + 0.12 * math.sin(t * math.pi)
                wx = neck_xy[0] + r_w * math.sin(ang_w)
                wy = neck_xy[1] + r_w * math.cos(ang_w)
                wz = clasp_ctr[2] + dz0 * (1.0 - t) + dz1 * t + 0.20 * math.sin(t * math.pi)
                wing_path.append([wx, wy, wz])
            acc.add_tube(f"CollarClaspWing_{tag_s}_{feather_i}", wing_path, rad_f, "Gold", binder=lambda _p: clasp_w, sides=8)

    # ------------------------------------------------------------------
    # 4. UPGRADE C: Sculpted Wide V-Peak Dark-Aubergine Corset Belt + Filigree Buckle + Stole Tab + Brass Mini-Astrolabe
    # ------------------------------------------------------------------
    n_b_ang = 96
    n_b_row = 11
    b_angs = np.linspace(-math.pi, math.pi, n_b_ang, endpoint=False)
    belt_origin = np.array([0.0, 2.1], dtype=np.float64)

    # Corset silhouette: graceful downward V-dip at center front (Z=94.0..106.0) & subtle V-dip at center back!
    b_top_z = np.zeros(n_b_ang)
    b_bot_z = np.zeros(n_b_ang)
    for ci, ang in enumerate(b_angs):
        cf = math.cos(float(ang))
        front_peak = max(0.0, cf) ** 2.2
        back_peak = max(0.0, -cf) ** 2.0
        b_top_z[ci] = 104.8 + 1.15 * front_peak + 0.45 * back_peak
        b_bot_z[ci] = 97.6 - 2.95 * front_peak - 1.15 * back_peak

    belt_raw_r = np.zeros((n_b_row, n_b_ang), dtype=np.float64)
    belt_z_mat = np.zeros((n_b_row, n_b_ang), dtype=np.float64)
    for ri, tv in enumerate(np.linspace(0.0, 1.0, n_b_row)):
        for ci, ang in enumerate(b_angs):
            bz = b_bot_z[ci] * (1.0 - tv) + b_top_z[ci] * tv
            belt_z_mat[ri, ci] = bz
            belt_raw_r[ri, ci] = torso_ray_radius(waist_cloud, belt_origin, float(ang), float(bz), z_tol=1.5, ang_tol=0.14, max_x=18.0)

    belt_sm_r = gaussian_filter1d(belt_raw_r, sigma=2.2, axis=1, mode="wrap")
    belt_outer = np.zeros((n_b_row, n_b_ang, 3), dtype=np.float64)
    belt_inner = np.zeros((n_b_row, n_b_ang, 3), dtype=np.float64)
    for ri, tv in enumerate(np.linspace(0.0, 1.0, n_b_row)):
        # Subtle sculpted leather corset pillow crown
        crown = 0.24 * math.sin(tv * math.pi)
        for ci, ang in enumerate(b_angs):
            r_surf = max(float(belt_sm_r[ri, ci]), float(belt_raw_r[ri, ci]))
            r_o = r_surf + 0.48 + crown
            r_i = r_surf + 0.14
            sx, sy = math.sin(float(ang)), math.cos(float(ang))
            belt_outer[ri, ci] = [belt_origin[0] + sx * r_o, belt_origin[1] + sy * r_o, belt_z_mat[ri, ci]]
            belt_inner[ri, ci] = [belt_origin[0] + sx * r_i, belt_origin[1] + sy * r_i, belt_z_mat[ri, ci]]

    acc.add_double_sided_sheet(
        "ArchmageCorsetBelt",
        belt_outer,
        belt_inner,
        "Leather",
        "Leather",
        lambda r, c, m, n: [c / max(1, n) * 4.0, r / max(1, m - 1) * 0.65],
        lambda r, c, m, n: [c / max(1, n) * 4.0, r / max(1, m - 1) * 0.65],
        lambda ctr: np.array([belt_origin[0], belt_origin[1], ctr[2]]),
        binder=robe_binder,
        seam=True,
        cap_bottom=True,
        cap_sides=False,
    )
    # Closed top rim of corset belt + 3D antique-gold upper & lower corset trim rails
    acc.add_tube("CorsetGoldRimTop", belt_outer[-1], 0.20, "Gold", binder=robe_binder, sides=8, closed=True)
    acc.add_tube("CorsetGoldRimBot", belt_outer[0], 0.22, "Gold", binder=robe_binder, sides=8, closed=True)

    # Center-front ornate filigree antique-gold oval buckle + amethyst centerpiece (seated flush at ang=0)
    ci_front = int(np.argmin(np.abs(b_angs)))
    bk_ctr = belt_outer[n_b_row // 2, ci_front].copy()
    bk_nrm = unit(np.array([0.0, 1.0, -0.08]))
    bk_w = robe_binder(bk_ctr)
    # Sculpted oval gold buckle frame loop
    bk_frame = []
    for a in np.linspace(0.0, math.tau, 28, endpoint=False):
        bx = 2.65 * math.cos(a)
        bz = 2.35 * math.sin(a)
        # Follow gentle belly curvature
        by = bk_ctr[1] + 0.36 - 0.045 * (bx * bx)
        bk_frame.append([bk_ctr[0] + bx, by, bk_ctr[2] + bz])
    acc.add_tube("BeltFiligreeBuckleFrame", bk_frame, 0.34, "Gold", binder=lambda _p: bk_w, sides=10, closed=True)
    # Inner filigree crossbars + central royal amethyst oval cabochon
    acc.add_cabochon("BeltBuckleBackplate", bk_ctr + bk_nrm * 0.06, bk_nrm, 2.25, 1.95, 0.32, "Gold", binder=lambda _p: bk_w, rings_n=5, segs_n=16)
    acc.add_cabochon("BeltBuckleAmethyst", bk_ctr + bk_nrm * 0.34, bk_nrm, 1.25, 1.05, 0.48, "Amethyst", binder=lambda _p: bk_w, rings_n=6, segs_n=16)
    # Flanking antique-gold filigree belt bosses at +/- 6.5 cm
    for side_s, tag_s in ((1, "L"), (-1, "R")):
        ci_st = int(np.argmin(np.abs(b_angs - side_s * 0.45)))
        st_pt = belt_outer[n_b_row // 2, ci_st].copy()
        st_n = unit(np.array([st_pt[0] - belt_origin[0], st_pt[1] - belt_origin[1], 0.0]))
        st_w = robe_binder(st_pt)
        acc.add_button(f"CorsetSideBoss_{tag_s}", st_pt + st_n * 0.04, st_n, 0.72, 0.34, "Gold", binder=lambda _p, w=st_w: w)

    # Front-Left Hanging Gold-Embroidered Swallowtail Stole Ribbon Tab (Z = 52.0 .. 97.5 cm)
    # Strictly hugs RobeSkirt (+0.42 cm) and inherits exact RobeSkirt weights so it flows seamlessly!
    stole_n_z = 22
    stole_n_u = 9
    stole_out = np.zeros((stole_n_z, stole_n_u, 3), dtype=np.float64)
    stole_in = np.zeros((stole_n_z, stole_n_u, 3), dtype=np.float64)
    stole_ang_ctr = 0.44  # Front-left hip (+X, +Y)
    for ri, tv in enumerate(np.linspace(0.0, 1.0, stole_n_z)):
        sz_base = 95.4 * (1.0 - tv) + 52.0 * tv
        half_ang = 0.145 + 0.045 * tv  # Gently flares from ~3.8 cm at waist to ~6.4 cm at pointed tip
        for ci, uu in enumerate(np.linspace(-1.0, 1.0, stole_n_u)):
            # Swallowtail pointed V-tip at bottom!
            tip_dip = (1.0 - abs(uu)) * 4.8 * (tv ** 3.2)
            sz = sz_base - tip_dip
            ang = stole_ang_ctr + uu * half_ang
            r_sk = torso_ray_radius(skirt_shell, belt_origin, float(ang), float(sz), z_tol=2.0, ang_tol=0.14, max_x=28.0)
            sx, sy = math.sin(float(ang)), math.cos(float(ang))
            stole_out[ri, ci] = [belt_origin[0] + sx * (r_sk + 0.48), belt_origin[1] + sy * (r_sk + 0.48), sz]
            stole_in[ri, ci] = [belt_origin[0] + sx * (r_sk + 0.20), belt_origin[1] + sy * (r_sk + 0.20), sz]
    for ci in range(stole_n_u):
        stole_out[:, ci] = gaussian_filter1d(stole_out[:, ci], sigma=1.1, axis=0, mode="nearest")
        stole_in[:, ci] = gaussian_filter1d(stole_in[:, ci], sigma=1.1, axis=0, mode="nearest")

    acc.add_double_sided_sheet(
        "FrontLeftStoleTab",
        stole_out,
        stole_in,
        "Embroidery",
        "Lining",
        lambda r, c, m, n: [r / max(1, m - 1) * 1.4, c / max(1, n - 1)],
        lambda r, c, m, n: [c / max(1, n - 1), r / max(1, m - 1)],
        lambda ctr: np.array([belt_origin[0], belt_origin[1], ctr[2]]),
        binder=skirt_binder,
        seam=False,
    )
    # Gold trim piping on stole edges + antique-gold finial bead & tassel at V-tip
    acc.add_tube("StoleEdgeL", stole_out[:, 0], 0.14, "Gold", binder=skirt_binder, sides=6)
    acc.add_tube("StoleEdgeR", stole_out[:, -1], 0.14, "Gold", binder=skirt_binder, sides=6)
    acc.add_tube("StoleTipV", stole_out[-1], 0.16, "Gold", binder=skirt_binder, sides=6)
    tip_pt = stole_out[-1, stole_n_u // 2].copy()
    tip_w = skirt_binder(tip_pt)
    acc.add_tube("StoleTassel", [tip_pt, tip_pt + np.array([0.1, 0.2, -3.6])], 0.36, "Gold", binder=lambda _p: tip_w, sides=8)

    # Right-Hip Hanging 3D Brass Mini-Astrolabe Armillary Charm (signature Archmage detail!)
    ast_ang = -0.68  # Front-right hip (-X, +Y)
    ci_ast = int(np.argmin(np.abs(b_angs - ast_ang)))
    ast_anchor = belt_outer[0, ci_ast].copy()
    ast_rad_dir = unit(np.array([math.sin(ast_ang), math.cos(ast_ang), 0.0]))
    ast_tan_dir = unit(np.cross(np.array([0.0, 0.0, 1.0]), ast_rad_dir))
    r_sk_ast = torso_ray_radius(skirt_shell, belt_origin, ast_ang, 85.5, z_tol=2.2, ang_tol=0.16, max_x=28.0)
    ast_ctr = np.array([belt_origin[0] + math.sin(ast_ang) * (r_sk_ast + 2.3), belt_origin[1] + math.cos(ast_ang) * (r_sk_ast + 2.3), 85.5], dtype=np.float64)
    ast_w = skirt_binder(ast_ctr)

    # Small sculpted gold belt D-ring hanging neatly off corset bottom rim + curved chain down to astrolabe crown
    ring_ctr = ast_anchor + np.array([0.0, 0.0, -0.45])
    dring_pts = [ring_ctr + 0.52 * (ast_tan_dir * math.cos(a) + np.array([0.0, 0.0, 1.0]) * math.sin(a)) for a in np.linspace(0.0, math.tau, 14, endpoint=False)]
    acc.add_tube("AstrolabeBeltRing", dring_pts, 0.14, "Gold", binder=lambda _p: ast_w, sides=6, closed=True)
    chain_top = ring_ctr + np.array([0.0, 0.0, -0.45])
    chain_bot = ast_ctr + np.array([0.0, 0.0, 3.4])
    chain_mid = 0.5 * (chain_top + chain_bot) + ast_rad_dir * 0.45
    acc.add_tube("AstrolabeChain", [chain_top, chain_mid, chain_bot], 0.16, "Gold", binder=lambda _p: ast_w, sides=6)
    # 3 Concentric Interlocking 3D Armillary Brass Rings (outer meridian, tilted ecliptic, inner equatorial)
    up_z = np.array([0.0, 0.0, 1.0])
    ring_specs = [
        ("OuterMeridian", 3.35, ast_tan_dir, up_z, 0.22),
        ("EclipticRing", 2.75, unit(ast_tan_dir * 0.72 + ast_rad_dir * 0.69), unit(up_z * 0.85 - ast_rad_dir * 0.52), 0.18),
        ("InnerEquatorial", 2.15, unit(ast_tan_dir * 0.55 - ast_rad_dir * 0.83), unit(up_z * 0.90 + ast_tan_dir * 0.43), 0.15),
    ]
    for r_tag, r_rad, u_ax, v_ax, tube_r in ring_specs:
        r_pts = [ast_ctr + r_rad * (u_ax * math.cos(a) + v_ax * math.sin(a)) for a in np.linspace(0.0, math.tau, 24, endpoint=False)]
        acc.add_tube(f"Astrolabe_{r_tag}", r_pts, tube_r, "Gold", binder=lambda _p: ast_w, sides=8, closed=True)
    # Central axis pin + glowing amethyst mini-orb inside the astrolabe!
    acc.add_tube("AstrolabeAxisPin", [ast_ctr - up_z * 3.3, ast_ctr + up_z * 3.3], 0.12, "Gold", binder=lambda _p: ast_w, sides=6)
    acc.add_cabochon("AstrolabeAmethystCoreA", ast_ctr, ast_rad_dir, 0.75, 0.75, 0.75, "Amethyst", binder=lambda _p: ast_w, rings_n=5, segs_n=12)
    acc.add_cabochon("AstrolabeAmethystCoreB", ast_ctr, -ast_rad_dir, 0.75, 0.75, 0.75, "Amethyst", binder=lambda _p: ast_w, rings_n=5, segs_n=12)

    # ------------------------------------------------------------------
    # 5. UPGRADE D: Sculpted Gold Cuff Trim Rings & 4 Outer-Seam Antique-Gold Forearm Buttons per Wrist
    # ------------------------------------------------------------------
    for side_s, tag_s in ((1, "l"), (-1, "r")):
        el_p = bpos[f"lowerarm_{tag_s}"]
        hd_p = bpos[f"hand_{tag_s}"]
        arm_ax = unit(hd_p - el_p)
        e1 = unit(np.cross(arm_ax, np.array([0.0, 0.0, 1.0])))
        e2 = unit(np.cross(arm_ax, e1))
        c_pts = cuff_shell[cuff_shell[:, 0] * side_s > 0.0]
        if len(c_pts) > 20:
            proj = (c_pts - el_p) @ arm_ax
            p_min, p_max = float(np.percentile(proj, 8)), float(np.percentile(proj, 92))
            # Two raised antique-gold metallic cuff piping rings framing the embroidered cuff band!
            for r_tag, s_val in (("Prox", p_min + 0.35), ("Dist", p_max - 0.35)):
                band = c_pts[np.abs(proj - s_val) < 1.1]
                if len(band) >= 12:
                    ctr = el_p + arm_ax * s_val
                    rel = band - ctr
                    th = np.arctan2(rel @ e2, rel @ e1)
                    rr = np.hypot(rel @ e1, rel @ e2)
                    ord_i = np.argsort(th)
                    th_s = np.linspace(-math.pi, math.pi, 32, endpoint=False)
                    rr_s = gaussian_filter1d(np.interp(th_s, th[ord_i], rr[ord_i], period=math.tau), 1.0, mode="wrap") + 0.18
                    ring_3d = [ctr + (e1 * math.cos(float(a)) + e2 * math.sin(float(a))) * float(r0) for a, r0 in zip(th_s, rr_s)]
                    acc.add_tube(f"CuffGoldPiping_{tag_s}_{r_tag}", ring_3d, 0.14, "Gold", binder=cuff_binder, sides=6, closed=True)
            # 4 small antique-gold cuff buttons along the outer dorsal/lateral seam
            out_dir = unit(np.array([side_s * 0.85, -0.35, -0.25]))
            for bi, s_b in enumerate(np.linspace(p_min + 0.7, p_max - 0.7, 4)):
                band = c_pts[np.abs(proj - s_b) < 1.3]
                if len(band) >= 6:
                    scores = (band - (el_p + arm_ax * s_b)) @ out_dir
                    bp_pt = band[int(np.argmax(scores))]
                    bw = cuff_binder(bp_pt)
                    acc.add_button(f"CuffGoldButton_{tag_s}_{bi}", bp_pt + out_dir * 0.08, out_dir, 0.34, 0.22, "Gold", binder=lambda _p, w=bw: w)

    # ------------------------------------------------------------------
    # 6. Sleek Dark-Aubergine Heeled Leather Mage Boots (exact Z=0 ground contact, zero skirt clipping!)
    # ------------------------------------------------------------------
    body_pos = np.asarray(body["positions"], dtype=np.float64)
    body_tris = np.asarray(body["triangles"], dtype=np.int64)
    body_mids = np.asarray(body["triangle_materials"], dtype=np.int32)
    body_slots = [m["slot"] for m in body["materials"]]
    body_w = body["weights"]
    # Extract foot + lower calf cloud from Kaitlin native_body
    leg_mask = np.isin(body_mids, [i for i, s in enumerate(body_slots) if s in ("SkinLower_4_4", "SkinLower_4_1", "SkinRest", "RobeStairHidden_11", "RobeStairHidden_15", "RobeStairHidden_16")])
    leg_vs = np.unique(body_tris[leg_mask])
    leg_pts = body_pos[leg_vs]
    leg_binder = WeightBinder(leg_pts, [body_w[int(i)] for i in leg_vs])

    for side_s, tag_s in ((1, "l"), (-1, "r")):
        foot_p = bpos[f"foot_{tag_s}"]
        calf_p = bpos[f"calf_{tag_s}"]
        sub_l = leg_pts[leg_pts[:, 0] * side_s > 0.0]
        # Build clean closed lofted mage boot shell from Z=0.0 (sole) up to Z=26.5 cm (tucked cleanly inside RobeSkirt!)
        n_bz = 24
        n_ba = 32
        zs_b = np.linspace(0.0, 26.5, n_bz)
        angs_b = np.linspace(-math.pi, math.pi, n_ba, endpoint=False)
        boot_grid = np.zeros((n_bz, n_ba, 3), dtype=np.float64)
        cx_foot = float(foot_p[0])
        for ri, bz in enumerate(zs_b):
            # Center follows ankle->calf subtly, shifts forward in toebox below Z=7.5
            cy_c = float(foot_p[1]) + 5.5 * (1.0 - float(smoothstep(0.0, 8.5, bz)))
            cx_c = cx_foot + (float(calf_p[0]) - cx_foot) * float(smoothstep(8.0, 38.0, bz))
            sl = sub_l[np.abs(sub_l[:, 2] - max(bz, 1.2)) < 1.8]
            for ci, ang in enumerate(angs_b):
                sx, sy = math.sin(float(ang)), math.cos(float(ang))
                if len(sl) >= 8:
                    rel = sl[:, :2] - np.array([cx_c, cy_c])
                    a = np.arctan2(rel[:, 0], rel[:, 1])
                    da = np.abs(np.angle(np.exp(1j * (a - ang))))
                    bd = rel[da < 0.28]
                    r_base = float(np.max(np.linalg.norm(bd, axis=1))) if len(bd) else 4.2
                else:
                    r_base = 4.4
                # Sleek pointed toe refinement below Z=5.5 cm
                toe_ext = 1.6 * max(0.0, math.cos(float(ang))) ** 3.0 * (1.0 - float(smoothstep(1.5, 6.5, bz)))
                r_out = r_base + 0.42 + toe_ext
                boot_grid[ri, ci] = [cx_c + sx * r_out, cy_c + sy * r_out, bz]
            boot_grid[ri] = gaussian_filter1d(boot_grid[ri], sigma=1.1, axis=0, mode="wrap")
        # Close sole flat at Z=0.0 with crisp inset center ring
        sole_ctr = boot_grid[0].mean(axis=0)
        sole_ring = boot_grid[0] * 0.15 + sole_ctr * 0.85
        sole_ring[:, 2] = 0.0
        boot_full = np.vstack([sole_ring[None, :, :], boot_grid])
        acc.add_outward_grid(
            f"ArchmageBoot_{tag_s}",
            boot_full,
            "Leather",
            lambda r, c, m, n: [c / max(1, n) * 2.0, r / max(1, m - 1) * 2.0],
            lambda ctr, xf=cx_foot: np.array([xf, 2.5, max(1.0, ctr[2])]),
            binder=leg_binder,
            seam=True,
            min_outward_frac=0.80,
        )
        # Subtle antique-gold ankle trim band at Z=15.5 cm
        ri_trim = int(np.argmin(np.abs(zs_b - 15.5)))
        acc.add_tube(f"ArchmageBootGoldTrim_{tag_s}", boot_grid[ri_trim], 0.15, "Gold", binder=leg_binder, sides=6, closed=True)

    # Quantitative Check: finite coords + valid weights + zero mantle penetration into RobeBody!
    p_arr = np.asarray(acc.ps, dtype=np.float64)
    assert np.isfinite(p_arr).all(), "Non-finite Elf Archmage outfit coordinates!"

    # Check mantle_lo_out vs upper_cloud clearance
    d_chk, idx_chk = upper_tree.query(mantle_lo_out[2:].reshape(-1, 3), k=1)
    origin_chk = np.array([0.0, 0.2])
    m_pts = mantle_lo_out[2:].reshape(-1, 3)
    m_ray = unit(np.column_stack([m_pts[:, 0] - origin_chk[0], m_pts[:, 1] - origin_chk[1], np.zeros(len(m_pts))]))
    m_gap = np.sum((m_pts - upper_cloud[idx_chk])[:, :2] * m_ray[:, :2], axis=1)
    bleed_cnt = int(np.sum((d_chk < 1.8) & (m_gap < -0.05)))
    print(f"[ELF-MAGE-QA] verts={len(acc.ps)} tris={len(acc.tris)} mantle_bleed_verts={bleed_cnt} time={time.time()-t0:.1f}s", flush=True)
    assert bleed_cnt == 0, f"Mantle bleeds into RobeBody at {bleed_cnt} vertices!"

    out = {
        "material_slots": slots,
        "positions": acc.ps,
        "triangles": acc.tris,
        "uv": acc.uvs,
        "normals": acc.ns,
        "triangle_materials": acc.mids,
        "weights": acc.weights,
        "parts": acc.parts,
        "bones": bones,
    }
    (ASM_DIR / "outfit.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return out, bones


def load_em_material(name: str, slot: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    sh = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(sh.outputs[0], out.inputs["Surface"])

    if slot == "Mannequin":
        sh.inputs["Base Color"].default_value = (0.76, 0.70, 0.65, 1.0)
        sh.inputs["Roughness"].default_value = 0.52
        return mat
    if slot == "SkinHands":
        sh.inputs["Base Color"].default_value = (0.78, 0.61, 0.52, 1.0)
        sh.inputs["Roughness"].default_value = 0.46
        sh.inputs["Subsurface Weight"].default_value = 0.12
        return mat

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    for ch in ("BC", "N", "ORM"):
        p = TEX_DIR / f"T_EM_{slot}_{ch}.png"
        if not p.exists():
            continue
        node = img_node(p, ch != "BC")
        if ch == "BC":
            l.new(node.outputs["Color"], sh.inputs["Base Color"])
        elif ch == "N":
            sep = n.new("ShaderNodeSeparateColor")
            comb = n.new("ShaderNodeCombineColor")
            inv = n.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1.0
            l.new(node.outputs["Color"], sep.inputs[0])
            l.new(sep.outputs[0], comb.inputs[0])
            l.new(sep.outputs[1], inv.inputs[1])
            l.new(inv.outputs[0], comb.inputs[1])
            l.new(sep.outputs[2], comb.inputs[2])
            nm = n.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.85
            l.new(comb.outputs[0], nm.inputs["Color"])
            l.new(nm.outputs["Normal"], sh.inputs["Normal"])
        elif ch == "ORM":
            sep = n.new("ShaderNodeSeparateColor")
            l.new(node.outputs["Color"], sep.inputs[0])
            l.new(sep.outputs[1], sh.inputs["Roughness"])
            l.new(sep.outputs[2], sh.inputs["Metallic"])

    if slot == "Fabric" or slot == "Skirt":
        sh.inputs["Sheen Weight"].default_value = 0.32
        sh.inputs["Sheen Roughness"].default_value = 0.45
    elif slot == "Amethyst":
        sh.inputs["Coat Weight"].default_value = 0.85
        sh.inputs["Coat Roughness"].default_value = 0.06
        sh.inputs["Emission Color"].default_value = (0.38, 0.12, 0.72, 1.0)
        sh.inputs["Emission Strength"].default_value = 0.18
    return mat


def create_bl_mesh(name, p_ue, tris, uv_loops, norms_ue, slot_names, tri_mids, bone_names, weights, rig_obj, reflection):
    me = bpy.data.meshes.new(name)
    verts_bl = (np.asarray(p_ue, dtype=np.float64) @ reflection).tolist()
    me.from_pydata(verts_bl, [], np.asarray(tris, dtype=np.int32).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for s in slot_names:
        me.materials.append(load_em_material(f"EM_{s}", s))
    me.polygons.foreach_set("material_index", np.asarray(tri_mids, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", [True] * len(tris))
    if uv_loops is not None:
        uv_flat = np.asarray(uv_loops, dtype=np.float32).copy()
        if uv_flat.ndim == 2:
            uv_flat = uv_flat[tris]
        uv_flat[:, :, 1] = 1.0 - uv_flat[:, :, 1]
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv_flat.ravel())
    if norms_ue is not None:
        ns = np.asarray(norms_ue, dtype=np.float32)
        if ns.ndim == 2:
            ns = ns[tris]
        ns_bl = unit(ns.reshape(-1, 3) @ reflection).tolist()
        me.normals_split_custom_set(ns_bl)
    me.update()

    groups = {i: ob.vertex_groups.new(name=bn) for i, bn in enumerate(bone_names)}
    for vi, ws in enumerate(weights):
        for bi, val in ws:
            if val > 0.0:
                groups[int(bi)].add([vi], float(val), "REPLACE")
    ob.parent = rig_obj
    mod = ob.modifiers.new("ElfMageRig", "ARMATURE")
    mod.object = rig_obj
    return ob


def apply_graceful_mage_pose(rig_obj: bpy.types.Object, bones: list[dict], reflection: np.ndarray) -> None:
    """Pose the Elf Archmage in a dignified upright contrapposto standing idle with arms gracefully lowered."""
    bind = np.repeat(np.eye(4)[None, :, :], len(bones), axis=0)
    for i, b in enumerate(bones):
        bind[i, :3, :3] = np.asarray(b["axes"]).T
        bind[i, :3, 3] = b["position"]
    by_name = {b["name"]: b["index"] for b in bones}
    children: dict[int, list[int]] = {b["index"]: [] for b in bones}
    for b in bones:
        if b["parent"] >= 0:
            children[b["parent"]].append(b["index"])

    def rotate_subtree(posed: np.ndarray, bone_name: str, rot3: np.ndarray) -> None:
        idx = by_name.get(bone_name)
        if idx is None:
            return
        pivot = posed[idx, :3, 3].copy()
        xf = np.eye(4)
        xf[:3, :3] = rot3
        xf[:3, 3] = pivot - rot3 @ pivot
        stack = [idx]
        while stack:
            cur = stack.pop()
            posed[cur] = xf @ posed[cur]
            stack.extend(children[cur])

    posed = bind.copy()
    # Gentle dignified posture: subtle shoulder drop + relaxed lowered arms clear of skirt & astrolabe!
    rotate_subtree(posed, "spine_02", _axis_angle_mat3([0, 0, 1], 3.0))
    rotate_subtree(posed, "spine_04", _axis_angle_mat3([0, 0, 1], -2.0))
    rotate_subtree(posed, "clavicle_l", _axis_angle_mat3([0, 1, 0], 4.0))
    rotate_subtree(posed, "clavicle_r", _axis_angle_mat3([0, 1, 0], -4.0))

    # Left arm: poised gently outward-forward; Right arm: relaxed clear of right-hip astrolabe charm
    arm_cfgs = (
        ("l", unit(np.array([0.24, -0.02, -0.97])), unit(np.array([0.08, 0.32, -0.94])), -10.0),
        ("r", unit(np.array([-0.26, 0.04, -0.96])), unit(np.array([-0.14, 0.28, -0.95])), 10.0),
    )
    for side, g_u, g_l, pron in arm_cfgs:
        ui, li, hi = by_name[f"upperarm_{side}"], by_name[f"lowerarm_{side}"], by_name[f"hand_{side}"]
        rotate_subtree(posed, f"upperarm_{side}", _rot_from_vec_to_vec(unit(posed[li, :3, 3] - posed[ui, :3, 3]), g_u))
        rotate_subtree(posed, f"lowerarm_{side}", _rot_from_vec_to_vec(unit(posed[hi, :3, 3] - posed[li, :3, 3]), g_l))
        l_ax = unit(posed[hi, :3, 3] - posed[li, :3, 3])
        rotate_subtree(posed, f"lowerarm_{side}", _axis_angle_mat3(l_ax, pron))

    refl4 = np.eye(4)
    refl4[:3, :3] = reflection
    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in bones}
    targets: dict[str, Matrix] = {}
    for i, b in enumerate(bones):
        nm = b["name"]
        pb = bone_objs.get(nm)
        if not pb:
            continue
        pb.rotation_mode = "QUATERNION"
        if nm == "root":
            targets[nm] = pb.bone.matrix_local.copy()
            pb.location = Vector((0, 0, 0))
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            continue
        change_ue = posed[i] @ np.linalg.inv(bind[i])
        change_bl = refl4 @ change_ue @ refl4
        rest = pb.bone.matrix_local
        goal = Matrix(change_bl.tolist()) @ rest
        targets[nm] = goal
        if pb.parent and pb.parent.name in targets:
            loc_m = pb.parent.bone.matrix_local.inverted_safe() @ rest
            basis = loc_m.inverted_safe() @ targets[pb.parent.name].inverted_safe() @ goal
        else:
            basis = rest.inverted_safe() @ goal
        _, rot_q, _ = basis.decompose()
        pb.location = Vector((0, 0, 0))
        pb.rotation_quaternion = rot_q
        pb.scale = Vector((1, 1, 1))


def render_mage_review(outfit: dict, bones: list[dict]) -> None:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    body = json.loads((NUN_IN / "native_body.json").read_text(encoding="utf-8-sig"))
    head = json.loads((NUN_IN / "native_head.json").read_text(encoding="utf-8-sig"))
    bone_names = [b["name"] for b in bones]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    reflection = np.diag([1.0, -1.0, 1.0])

    arm = bpy.data.armatures.new("SK_ElfMage_Skeleton")
    rig_obj = bpy.data.objects.new("Armature", arm)
    scene.collection.objects.link(rig_obj)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = {}
    for b in bones:
        eb = arm.edit_bones.new(b["name"])
        eb.head = Vector((np.asarray(b["position"]) @ reflection).tolist())
        basis = reflection @ np.asarray(b["axes"]).T @ reflection
        eb.tail = eb.head + Vector(basis[:, 1]) * 2.0
        eb.align_roll(Vector(basis[:, 2]))
        edit[b["index"]] = eb
        if b["parent"] in edit:
            eb.parent = edit[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    # 1. Upgraded Purple Archmage Robe + Boots
    create_bl_mesh(
        "EM_PurpleArchmageRobe",
        outfit["positions"], outfit["triangles"], outfit["uv"], outfit["normals"],
        outfit["material_slots"], outfit["triangle_materials"], bone_names, outfit["weights"],
        rig_obj, reflection,
    )

    # 2. Exposed Kaitlin hands for clean visual context
    bp = np.asarray(body["positions"], dtype=np.float64)
    bt = np.asarray(body["triangles"], dtype=np.int64)
    bm = np.asarray(body["triangle_materials"], dtype=np.int32)
    bslots = [m["slot"] for m in body["materials"]]
    hand_mask = np.array([bslots[int(m)] == "SkinHands" for m in bm], dtype=bool)
    htris = bt[hand_mask]
    hv, hinv = np.unique(htris, return_inverse=True)
    create_bl_mesh(
        "EM_ExposedHands",
        bp[hv], hinv.reshape(-1, 3), None, None,
        ["SkinHands"], np.zeros(len(htris), dtype=np.int32), bone_names, [body["weights"][int(i)] for i in hv],
        rig_obj, reflection,
    )

    # 3. Neutral studio porcelain mannequin head/neck ONLY for Cycles collar proportion check (slot 0 of native_head)
    hp = np.asarray(head["positions"], dtype=np.float64)
    ht = np.asarray(head["triangles"], dtype=np.int64)
    hm = np.asarray(head["triangle_materials"], dtype=np.int32)
    hmask = hm == 0
    ht_k = ht[hmask]
    huv, hinv2 = np.unique(ht_k, return_inverse=True)
    bidx_map = {b["name"]: b["index"] for b in bones}
    hw_static = [[[bidx_map["head"], 1.0]] if hp[int(i), 2] > 144.0 else [[bidx_map["neck_01"], 0.7], [bidx_map["spine_05"], 0.3]] for i in huv]
    create_bl_mesh(
        "EM_PreviewMannequinHead",
        hp[huv], hinv2.reshape(-1, 3), None, None,
        ["Mannequin"], np.zeros(len(ht_k), dtype=np.int32), bone_names, hw_static,
        rig_obj, reflection,
    )

    apply_graceful_mage_pose(rig_obj, bones, reflection)
    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "ElfMage_BodyR1.blend"))

    # Studio Cycles Lighting (neutral cool-warm museum studio matching WarehouseKeeper)
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.24, 0.25, 0.29, 1.0)
        bg.inputs["Strength"].default_value = 0.50

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    def add_area(name, loc, power, size, rgb):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = "DISK"
        li.size = size
        li.energy = power * 10000.0
        li.color = rgb
        ob = bpy.data.objects.new(name, li)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 95)) - ob.location).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (-240, -340, 290), 560, 220, (1.0, 0.95, 0.89))
    add_area("Fill", (260, -260, 210), 320, 240, (0.86, 0.91, 1.0))
    add_area("Rim", (40, 260, 260), 460, 180, (0.96, 0.95, 1.0))

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.type = "ORTHO"
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("AuditCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def render_shot(fname: str, yaw_deg: float, loc: tuple, look_at: tuple, ortho_cm: float, res=(900, 1200)):
        scene.render.resolution_x, scene.render.resolution_y = res
        rig_obj.rotation_euler.z = math.radians(yaw_deg)
        cam.location = loc
        cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.ortho_scale = ortho_cm
        scene.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)

    for fname, ang in [
        ("01_front.png", 0.0),
        ("02_three_quarter.png", 35.0),
        ("03_side.png", 90.0),
        ("04_back.png", 180.0),
    ]:
        render_shot(fname, ang, (0.0, -450.0, 88.0), (0.0, 0.0, 84.0), 186.0)

    # Critical detail close-ups
    render_shot("05_collar_mantle_closeup.png", 20.0, (0.0, -340.0, 134.0), (0.0, 0.0, 128.0), 58.0, res=(960, 960))
    render_shot("06_corset_astrolabe_closeup.png", -28.0, (0.0, -340.0, 94.0), (0.0, 0.0, 88.0), 62.0, res=(960, 960))
    print(f"ELF_MAGE_R1_CYCLES_COMPLETE -> {REVIEW_DIR}", flush=True)


if __name__ == "__main__":
    if HAS_BPY:
        outfit_data = json.loads((ASM_DIR / "outfit.json").read_text(encoding="utf-8-sig"))
        render_mage_review(outfit_data, outfit_data["bones"])
    else:
        build_mage_outfit_json()
