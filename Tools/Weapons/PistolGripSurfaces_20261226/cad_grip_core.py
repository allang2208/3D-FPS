"""Conformal 3D CAD Grip Panel Engine for FPSGAME PistolGripSurfaces_20261226.

Runs inside Blender 5.1 Python (bpy / bmesh / mathutils.bvhtree / numpy).
Builds true boundary-conforming 3D CNC-beveled grip panels strictly aligned to each pistol's
exact solved 3D grip-rake frame (origin, e_side, e_fwd, e_up), projected conformally onto the
real host pistol mesh with positive clearance guarantee (zero Z-fighting, zero jagged edges,
zero floating skirt) and 100% grip-rake-parallel metric UV0!

MaterialID conventions (baked to MaterialID.png for 4K PBR synthesis):
  0 = Background / unused
  1 = Main anti-slip stipple bed (Granular / Diamond / QuickDot / Viper Scales)
  2 = Outer CNC beveled border frame (satin-matte dark polymer / gunmetal / rubber rim)
  3 = Inner recessed CNC shadow gutter (dark AO trough separating border & stipple bed)
  4 = Machined dark gunmetal steel bushing / grip screw grommet collar
  5 = Brushed copper-bronze PVD inlay pinstripe channel (Pit Viper 2011 VIP Scales)
  6 = 3D CNC-machined copper-bronze Viper Crest medallion & bezel (Pit Viper 2011 VIP Scales)
"""
import json, math, struct
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\RefTruth")
MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\Model_R1")


# ---------------------------------------------------------------------------
# Coordinate conversions:
#   UE-cm (x, y, z) <-> Blender-mm (x*10, -y*10, z*10)
#   Notice Y-reflection flips handedness: UE CW triangles (a,b,c) become Blender CCW (a,b,c)!
#   And exporting back (x*0.1, -y*0.1, z*0.1) with same (a,b,c) restores UE outward CW!
# ---------------------------------------------------------------------------
def ue_cm_to_bl_mm(pts_ue: np.ndarray) -> np.ndarray:
    out = np.empty_like(pts_ue, dtype=np.float64)
    out[:, 0] = pts_ue[:, 0] * 10.0
    out[:, 1] = -pts_ue[:, 1] * 10.0
    out[:, 2] = pts_ue[:, 2] * 10.0
    return out


def bl_mm_to_ue_cm(pts_bl: np.ndarray) -> np.ndarray:
    out = np.empty_like(pts_bl, dtype=np.float32)
    out[:, 0] = pts_bl[:, 0] * 0.1
    out[:, 1] = -pts_bl[:, 1] * 0.1
    out[:, 2] = pts_bl[:, 2] * 0.1
    return out


def load_ref_bin_bl_mm(filename: str):
    data = (REF_DIR / filename).read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    v_ue = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=8).reshape(nv, 3).copy()
    tris = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=8 + nv * 12).reshape(nt, 3).copy()
    return ue_cm_to_bl_mm(v_ue), tris


class GripFrame:
    """Exact orthonormal 3D frame in Blender-mm coordinates:
       p_bl = origin + s * e_side + v * e_fwd + u * e_up
       Note: We keep right-handed basis (det([e_side, e_fwd, e_up]) = +1 or -1 tracked explicitly).
    """
    def __init__(self, frame_dict: dict):
        o_ue = np.array(frame_dict["origin_ue_cm"], dtype=np.float64)
        es_ue = np.array(frame_dict["e_side_ue"], dtype=np.float64)
        ef_ue = np.array(frame_dict["e_fwd_ue"], dtype=np.float64)
        eu_ue = np.array(frame_dict["e_up_ue"], dtype=np.float64)

        self.origin = np.array([o_ue[0] * 10.0, -o_ue[1] * 10.0, o_ue[2] * 10.0], dtype=np.float64)
        self.e_side = np.array([es_ue[0], -es_ue[1], es_ue[2]], dtype=np.float64)
        self.e_fwd  = np.array([ef_ue[0], -ef_ue[1], ef_ue[2]], dtype=np.float64)
        self.e_up   = np.array([eu_ue[0], -eu_ue[1], eu_ue[2]], dtype=np.float64)
        self.e_side /= np.linalg.norm(self.e_side)
        self.e_fwd  /= np.linalg.norm(self.e_fwd)
        self.e_up   /= np.linalg.norm(self.e_up)
        self.det = float(np.linalg.det(np.stack([self.e_side, self.e_fwd, self.e_up], axis=1)))

    def to_world(self, s_mm, v_mm, u_mm) -> np.ndarray:
        return self.origin + s_mm * self.e_side + v_mm * self.e_fwd + u_mm * self.e_up

    def to_world_batch(self, svu: np.ndarray) -> np.ndarray:
        return (
            self.origin[None, :]
            + svu[:, 0:1] * self.e_side[None, :]
            + svu[:, 1:2] * self.e_fwd[None, :]
            + svu[:, 2:3] * self.e_up[None, :]
        )

    def to_local_batch(self, pts_bl: np.ndarray) -> np.ndarray:
        d = pts_bl - self.origin[None, :]
        return np.stack([d @ self.e_side, d @ self.e_fwd, d @ self.e_up], axis=-1)


def build_host_bvh(host_bin: str, fr: GripFrame, crop_box_mm=None):
    """Build Blender BVHTree of real host mesh cropped around grip for fast exact conformal projection."""
    verts, tris = load_ref_bin_bl_mm(host_bin)
    if crop_box_mm is not None:
        svu = fr.to_local_batch(verts)
        smax, vmin, vmax, umin, umax = crop_box_mm
        vmask = (
            (np.abs(svu[:, 0]) <= smax)
            & (svu[:, 1] >= vmin) & (svu[:, 1] <= vmax)
            & (svu[:, 2] >= umin) & (svu[:, 2] <= umax)
        )
        tmask = vmask[tris[:, 0]] | vmask[tris[:, 1]] | vmask[tris[:, 2]]
        tris_sub = tris[tmask]
        used = np.unique(tris_sub)
        remap = np.full(len(verts), -1, dtype=np.int32)
        remap[used] = np.arange(len(used), dtype=np.int32)
        verts_sub = verts[used]
        tris_sub = remap[tris_sub]
    else:
        verts_sub, tris_sub = verts, tris

    v_list = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in verts_sub]
    f_list = [(int(t[0]), int(t[1]), int(t[2])) for t in tris_sub]
    bvh = BVHTree.FromPolygons(v_list, f_list, all_triangles=True)
    return bvh, verts_sub, tris_sub


# ---------------------------------------------------------------------------
# 2D Analytical CAD Polygon Utilities (in grip-rake (v_mm, u_mm) plane!)
# ---------------------------------------------------------------------------
def poly_signed_area(pts: np.ndarray) -> float:
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def ensure_ccw(pts: np.ndarray) -> np.ndarray:
    pts = np.asarray(pts, dtype=np.float64)
    return pts[::-1].copy() if poly_signed_area(pts) < 0 else pts.copy()


def fillet_polygon(ctrl_pts, radii, arc_segs=6) -> np.ndarray:
    """Round corners of a closed CCW control polygon with exact circular fillet arcs."""
    pts = ensure_ccw(np.asarray(ctrl_pts, dtype=np.float64))
    n = len(pts)
    if np.isscalar(radii):
        radii = [float(radii)] * n
    out = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]
        r = float(radii[i])
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1 = np.linalg.norm(v1)
        l2 = np.linalg.norm(v2)
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append(p_curr)
            continue
        u1 = v1 / l1
        u2 = v2 / l2
        cos_a = float(np.clip(np.dot(u1, u2), -0.9999, 0.9999))
        ang = math.acos(cos_a)
        if ang > math.pi - 0.03 or ang < 0.05:
            out.append(p_curr)
            continue
        tan_half = math.tan(0.5 * ang)
        dist = min(r / max(tan_half, 1e-4), 0.44 * min(l1, l2))
        r_eff = dist * tan_half
        t1 = p_curr + u1 * dist
        t2 = p_curr + u2 * dist
        bis = u1 + u2
        bis_len = np.linalg.norm(bis)
        if bis_len < 1e-6:
            out.append(p_curr)
            continue
        bis /= bis_len
        ctr = p_curr + bis * (r_eff / max(math.sin(0.5 * ang), 1e-4))
        a1 = math.atan2(t1[1] - ctr[1], t1[0] - ctr[0])
        a2 = math.atan2(t2[1] - ctr[1], t2[0] - ctr[0])
        # Shortest angular sweep from a1 to a2
        da = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
        for s in range(arc_segs + 1):
            a = a1 + da * (s / float(arc_segs))
            out.append(np.array([ctr[0] + r_eff * math.cos(a), ctr[1] + r_eff * math.sin(a)]))
    return np.asarray(out, dtype=np.float64)


def resample_closed_polyline(pts: np.ndarray, step_mm: float = 1.25) -> np.ndarray:
    """Uniformly arc-length resample a closed CCW polyline."""
    pts = ensure_ccw(pts)
    closed = np.vstack([pts, pts[0:1]])
    segs = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(segs)])
    total = float(cum[-1])
    n_out = max(16, int(round(total / step_mm)))
    ts = np.linspace(0.0, total, n_out, endpoint=False)
    xs = np.interp(ts, cum, closed[:, 0])
    ys = np.interp(ts, cum, closed[:, 1])
    return np.stack([xs, ys], axis=-1)


def smooth_closed_polyline(pts: np.ndarray, iters: int = 3, lam: float = 0.35) -> np.ndarray:
    """Taubin-like gentle smoothing (no shrinkage!) on a closed polyline."""
    p = pts.copy()
    for _ in range(iters):
        avg = 0.5 * (np.roll(p, -1, axis=0) + np.roll(p, 1, axis=0))
        p = p + lam * (avg - p)
        avg2 = 0.5 * (np.roll(p, -1, axis=0) + np.roll(p, 1, axis=0))
        p = p - (lam * 1.02) * (avg2 - p)
    return p


def inward_offset_polyline(pts: np.ndarray, d_mm: float, miter_cap: float = 1.35) -> np.ndarray:
    """Offset a closed CCW polyline inward by d_mm with strict anti-fold / anti-swallowtail protection!"""
    if abs(d_mm) < 1e-6:
        return pts.copy()
    pts = ensure_ccw(pts)
    n = len(pts)
    # Multi-step tiny incremental offsets + folded-edge collapse prevent ANY swallowtail pinches at concave/tight corners!
    steps = max(1, int(math.ceil(abs(d_mm) / 0.30)))
    dd = d_mm / steps
    p = pts.copy()
    for _ in range(steps):
        p_prev = np.roll(p, 1, axis=0)
        p_next = np.roll(p, -1, axis=0)
        e1 = p - p_prev
        e2 = p_next - p
        l1 = np.linalg.norm(e1, axis=1, keepdims=True)
        l2 = np.linalg.norm(e2, axis=1, keepdims=True)
        u1 = e1 / np.maximum(l1, 1e-8)
        u2 = e2 / np.maximum(l2, 1e-8)
        # Inward normals for CCW polygon: (-ey, ex)
        n1 = np.stack([-u1[:, 1], u1[:, 0]], axis=-1)
        n2 = np.stack([-u2[:, 1], u2[:, 0]], axis=-1)
        bis = n1 + n2
        blen = np.linalg.norm(bis, axis=1, keepdims=True)
        bis = np.where(blen > 1e-5, bis / np.maximum(blen, 1e-5), n1)
        denom = np.sum(bis * n1, axis=1, keepdims=True)
        scale = np.clip(1.0 / np.maximum(denom, 0.45), 1.0, miter_cap)
        p_new = p + bis * (dd * scale)
        # Detect any edge that reversed or collapsed (swallowtail inversion!) and smoothly relax its endpoints!
        e_old = np.roll(p, -1, axis=0) - p
        e_new = np.roll(p_new, -1, axis=0) - p_new
        dot_e = np.sum(e_old * e_new, axis=1)
        len_old2 = np.sum(e_old * e_old, axis=1) + 1e-10
        folded = (dot_e < 0.20 * len_old2)
        if np.any(folded):
            fold_v = folded | np.roll(folded, 1)
            for _r in range(4):
                avg = 0.5 * (np.roll(p_new, 1, axis=0) + np.roll(p_new, -1, axis=0))
                p_new = np.where(fold_v[:, None], 0.45 * p_new + 0.55 * avg, p_new)
        # Gentle corner-safe smoothing
        p = 0.84 * p_new + 0.08 * np.roll(p_new, 1, axis=0) + 0.08 * np.roll(p_new, -1, axis=0)
    return p


def points_in_polygon(pts_2d: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Vectorized ray-casting point-in-polygon test."""
    px, py = pts_2d[:, 0], pts_2d[:, 1]
    x1, y1 = poly[:, 0], poly[:, 1]
    x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
    inside = np.zeros(len(pts_2d), dtype=bool)
    for i in range(len(poly)):
        cond = ((y1[i] > py) != (y2[i] > py)) & (
            px < (x2[i] - x1[i]) * (py - y1[i]) / (y2[i] - y1[i] + 1e-12) + x1[i]
        )
        inside ^= cond
    return inside


def signed_dist_to_polygon(pts_2d: np.ndarray, poly: np.ndarray) -> np.ndarray:
    """Positive INSIDE poly, negative OUTSIDE poly (true Euclidean mm distance)."""
    p1 = poly
    p2 = np.roll(poly, -1, axis=0)
    seg = p2 - p1
    seg_len2 = np.sum(seg * seg, axis=1) + 1e-12
    min_d2 = np.full(len(pts_2d), 1e18, dtype=np.float64)
    for i in range(len(poly)):
        w = pts_2d - p1[i]
        t = np.clip((w[:, 0] * seg[i, 0] + w[:, 1] * seg[i, 1]) / seg_len2[i], 0.0, 1.0)
        dx = w[:, 0] - t * seg[i, 0]
        dy = w[:, 1] - t * seg[i, 1]
        d2 = dx * dx + dy * dy
        min_d2 = np.minimum(min_d2, d2)
    dist = np.sqrt(min_d2)
    inside = points_in_polygon(pts_2d, poly)
    return np.where(inside, dist, -dist)


# ---------------------------------------------------------------------------
# Conformal Host Surface Height Sampler (Zero Z-fighting + Smooth Anti-Facet!)
# ---------------------------------------------------------------------------
class HostSideSampler:
    """Projects (v_mm, u_mm) onto the REAL host mesh on side_sign (+1 or -1).
    Combines:
      1) Exact lateral raycast onto host_bvh from s = side_sign * 42 mm toward s = 0
      2) Smooth low-pass filtered heightfield (r = 1.8 mm) so coarse host facets never ripple CNC bevels
      3) Positive safety clamp s_eff >= s_raw_max_local + min_clear_mm so raised medallions NEVER poke through!
    """
    def __init__(self, bvh: BVHTree, fr: GripFrame, side_sign: float,
                 v_range, u_range, grid_step_mm: float = 0.65,
                 smooth_sigma_mm: float = 1.5, bridge_zones=None, use_locmax: bool = True):
        self.bvh = bvh
        self.fr = fr
        self.side_sign = float(side_sign)
        self.v0, self.v1 = float(v_range[0]) - 3.0, float(v_range[1]) + 3.0
        self.u0, self.u1 = float(u_range[0]) - 3.0, float(u_range[1]) + 3.0
        self.nv = max(16, int(math.ceil((self.v1 - self.v0) / grid_step_mm)) + 1)
        self.nu = max(16, int(math.ceil((self.u1 - self.u0) / grid_step_mm)) + 1)
        self.vs = np.linspace(self.v0, self.v1, self.nv)
        self.us = np.linspace(self.u0, self.u1, self.nu)
        self.dv = self.vs[1] - self.vs[0]
        self.du = self.us[1] - self.us[0]

        ray_dir = Vector(tuple(-self.side_sign * fr.e_side))
        s_raw = np.full((self.nu, self.nv), np.nan, dtype=np.float64)
        for iu, u in enumerate(self.us):
            for iv, v in enumerate(self.vs):
                p_start = fr.to_world(self.side_sign * 40.0, v, u)
                hit, nrm, idx, dist = bvh.ray_cast(Vector(tuple(p_start)), ray_dir, 45.0)
                if hit is not None:
                    h_np = np.array([hit.x, hit.y, hit.z], dtype=np.float64)
                    s_val = float(np.dot(h_np - fr.origin, fr.e_side)) * self.side_sign
                    if s_val > 2.0:
                        s_raw[iu, iv] = s_val

        # Fill any missed border rays via nearest valid neighbor propagation
        valid = np.isfinite(s_raw)
        if not np.any(valid):
            s_raw[:] = 14.5
            valid[:] = True
        for _ in range(18):
            if np.all(valid):
                break
            acc = np.zeros_like(s_raw)
            cnt = np.zeros_like(s_raw)
            for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                shifted = np.roll(np.roll(s_raw, di, axis=0), dj, axis=1)
                sh_v = np.roll(np.roll(valid, di, axis=0), dj, axis=1)
                if di == 1: sh_v[0, :] = False
                elif di == -1: sh_v[-1, :] = False
                if dj == 1: sh_v[:, 0] = False
                elif dj == -1: sh_v[:, -1] = False
                acc += np.where(sh_v, shifted, 0.0)
                cnt += sh_v.astype(np.float64)
            fill = (~valid) & (cnt > 0)
            s_raw = np.where(fill, acc / np.maximum(cnt, 1.0), s_raw)
            valid |= fill
        s_raw = np.where(np.isfinite(s_raw), s_raw, float(np.nanmedian(s_raw)))
        self.s_raw = s_raw.copy()

        # Separable Gaussian smooth for ripple-free CNC border flow
        s_sm = s_raw.copy()
        rad_v = max(1, int(round(smooth_sigma_mm / self.dv)))
        rad_u = max(1, int(round(smooth_sigma_mm / self.du)))
        kv = np.exp(-0.5 * (np.arange(-rad_v, rad_v + 1) * self.dv / max(smooth_sigma_mm, 0.1)) ** 2)
        kv /= kv.sum()
        ku = np.exp(-0.5 * (np.arange(-rad_u, rad_u + 1) * self.du / max(smooth_sigma_mm, 0.1)) ** 2)
        ku /= ku.sum()
        # Convolve along V then U with edge padding
        tmp = np.pad(s_sm, ((0, 0), (rad_v, rad_v)), mode="edge")
        out_v = np.zeros_like(s_sm)
        for k, w in enumerate(kv):
            out_v += w * tmp[:, k:k + self.nv]
        tmp2 = np.pad(out_v, ((rad_u, rad_u), (0, 0)), mode="edge")
        out_u = np.zeros_like(s_sm)
        for k, w in enumerate(ku):
            out_u += w * tmp2[k:k + self.nu, :]
        self.s_smooth = out_u

        # Optional bridge zones (e.g. M1911 center gold medallion!) — enforce flat/convex bridge >= max host bump!
        if bridge_zones:
            uu_g, vv_g = np.meshgrid(self.us, self.vs, indexing="ij")
            for (vc, uc, rv, ru, extra_mm) in bridge_zones:
                r_norm = np.sqrt(((vv_g - vc) / rv) ** 2 + ((uu_g - uc) / ru) ** 2)
                in_z = r_norm < 1.15
                if np.any(in_z):
                    peak = float(np.max(self.s_raw[in_z])) + float(extra_mm)
                    blend = np.clip((1.15 - r_norm) / 0.35, 0.0, 1.0)
                    blend = blend * blend * (3.0 - 2.0 * blend)
                    self.s_smooth = np.maximum(self.s_smooth, self.s_smooth * (1.0 - blend) + peak * blend)

        # Compute local 3x3 max of s_raw so we can clamp interior relief safely above ANY micro-ridge!
        # On steeply curved front/back straps (use_locmax=False), use exact s_raw so slope doesn't add artificial puffing!
        if use_locmax:
            p_raw = np.pad(self.s_raw, 1, mode="edge")
            s_locmax = self.s_raw.copy()
            for di in range(3):
                for dj in range(3):
                    s_locmax = np.maximum(s_locmax, p_raw[di:di + self.nu, dj:dj + self.nv])
            self.s_locmax = s_locmax
        else:
            self.s_locmax = self.s_raw.copy()

    def _bilerp(self, grid: np.ndarray, v: np.ndarray, u: np.ndarray) -> np.ndarray:
        fv = np.clip((v - self.v0) / self.dv, 0.0, self.nv - 1.0001)
        fu = np.clip((u - self.u0) / self.du, 0.0, self.nu - 1.0001)
        iv = fv.astype(np.int32)
        iu = fu.astype(np.int32)
        tv = fv - iv
        tu = fu - iu
        g00 = grid[iu, iv]
        g01 = grid[iu, iv + 1]
        g10 = grid[iu + 1, iv]
        g11 = grid[iu + 1, iv + 1]
        return (g00 * (1 - tv) + g01 * tv) * (1 - tu) + (g10 * (1 - tv) + g11 * tv) * tu

    def eval_s(self, v: np.ndarray, u: np.ndarray, relief_mm: np.ndarray,
               clamp_above_raw: np.ndarray = None) -> np.ndarray:
        """Return signed s_mm = side_sign * s_abs."""
        s_base = self._bilerp(self.s_smooth, v, u)
        s_abs = s_base + relief_mm
        if clamp_above_raw is not None:
            s_floor = self._bilerp(self.s_locmax, v, u) + clamp_above_raw
            s_abs = np.where(clamp_above_raw > -5.0, np.maximum(s_abs, s_floor), s_abs)
        return self.side_sign * s_abs


# ---------------------------------------------------------------------------
# Conformal 3D Boundary-Conforming CAD Side Panel Mesh Builder
# ---------------------------------------------------------------------------
def build_conformal_side_panel(
    bm: bmesh.types.BMesh,
    mat_id_layer,
    uv_layer,
    outer_poly: np.ndarray,
    sampler: HostSideSampler,
    fr: GripFrame,
    uv_origin_vu: tuple,
    uv_scale_inv: float,
    uv_offset: tuple,
    border_profile: list,
    bed_relief_mm: float = 0.44,
    bed_grid_mm: float = 1.65,
    poly_step_mm: float = 1.35,
    holes: list = None,
    medallions: list = None,
    sculpt_fn=None,
    is_high: bool = False,
):
    """Build a razor-crisp boundary-conforming 3D CNC side panel directly into `bm`.

    Args:
      outer_poly: closed CCW (N,2) polygon in (v_mm, u_mm)
      border_profile: list of tuples (offset_in_mm, relief_mm, min_raw_clear_mm, mat_id_strip_to_next)
        Example:
          (0.00, -0.14, -99.0, 2)  # Ring 0: seated skirt tucked inside host
          (0.55, +0.62, +0.16, 2)  # Ring 1: outer 45-deg CNC bevel crest
          (1.75, +0.62, +0.16, 3)  # Ring 2: inner edge of satin bevel frame
          (2.25, +0.34, +0.12, 3)  # Ring 3: recessed CNC shadow gutter bottom
          (2.75, +0.46, +0.18, 1)  # Ring 4: outer boundary of stipple bed
      holes: optional list of dicts {vc, uc, r_in, r_bevel, r_out, r_gutter, h_bevel, mat_collar}
             for countersunk steel screw grommets!
      medallions: optional list of dicts {vc, uc, r_moat_out, r_moat_in, r_rim, h_rim, mat_id, crest_fn}
             for Pit Viper 2011 3D recessed bronze Viper Crest medallion!
      sculpt_fn: optional callable(v_arr, u_arr, d_bed_arr) -> extra_relief_mm for HighPoly 3D scales!
    """
    side_sign = sampler.side_sign
    # Resample outer boundary smoothly
    step_use = poly_step_mm * (0.55 if is_high else 1.0)
    ring0 = resample_closed_polyline(outer_poly, step_mm=step_use)
    n_ring = len(ring0)

    # Auto-insert a hard-surface support loop 0.38 mm inside the last border ring at exact bed_relief_mm
    # so smooth vertex normals from the recessed gutter NEVER bleed onto the flat stipple bed!
    last_off, last_rel, last_clr, last_mid = border_profile[-1]
    eff_profile = list(border_profile) + [(last_off + 0.38, bed_relief_mm, last_clr, 1)]

    # Generate concentric offset rings 0..K with exact 1-to-1 vertex correspondence!
    rings_2d = []
    for off_mm, _, _, _ in eff_profile:
        rings_2d.append(inward_offset_polyline(ring0, off_mm))

    inner_bed_poly = rings_2d[-1]
    bed_step = bed_grid_mm * (0.36 if is_high else 1.0)

    # Build interior grid points strictly inside inner_bed_poly (and outside any holes/medallions)
    vmin, umin = inner_bed_poly.min(axis=0)
    vmax, umax = inner_bed_poly.max(axis=0)
    gv = np.arange(vmin + bed_step * 0.5, vmax, bed_step)
    gu = np.arange(umin + bed_step * 0.5, umax, bed_step)
    gvv, guu = np.meshgrid(gv, gu)
    cand = np.stack([gvv.ravel(), guu.ravel()], axis=-1)
    d_in = signed_dist_to_polygon(cand, inner_bed_poly)
    keep = d_in > (bed_step * 0.52)

    if holes:
        for h in holes:
            rh = np.hypot(cand[:, 0] - h["vc"], cand[:, 1] - h["uc"])
            keep &= rh > (h["r_gutter"] + bed_step * 0.45)
    if medallions:
        for md in medallions:
            rm = np.hypot(cand[:, 0] - md["vc"], cand[:, 1] - md["uc"])
            keep &= rm > (md["r_moat_out"] + bed_step * 0.45)

    int_pts = cand[keep]

    # Helper to map (v, u) -> UV0 strictly aligned to grip rake!
    v_o, u_o = uv_origin_vu
    u0_uv, v0_uv = uv_offset
    def to_uv(vv, uu):
        return (u0_uv + (vv - v_o) * uv_scale_inv, v0_uv + (uu - u_o) * uv_scale_inv)

    # Helper to project 2D (v, u) arrays -> Blender 3D vertices
    def create_bm_verts(pts_2d: np.ndarray, relief_arr: np.ndarray, clear_arr: np.ndarray):
        vv = pts_2d[:, 0]
        uu = pts_2d[:, 1]
        ss = sampler.eval_s(vv, uu, relief_arr, clamp_above_raw=clear_arr)
        svu = np.stack([ss, vv, uu], axis=-1)
        w3 = fr.to_world_batch(svu)
        return [bm.verts.new((float(p[0]), float(p[1]), float(p[2]))) for p in w3]

    # Determine outward face winding for this side_sign and frame det!
    # For a CCW 2D triangle in (v, u), cross(e_fwd, e_up) = det_sign * e_side.
    # Let's check dot(cross(e_fwd, e_up), side_sign * e_side):
    orient_dot = float(np.dot(np.cross(fr.e_fwd, fr.e_up), side_sign * fr.e_side))
    flip_tri = orient_dot < 0.0

    def add_face(verts_ccw, uvs_ccw, mid_val: int):
        v_seq = list(reversed(verts_ccw)) if flip_tri else list(verts_ccw)
        u_seq = list(reversed(uvs_ccw)) if flip_tri else list(uvs_ccw)
        try:
            f = bm.faces.new(v_seq)
            f.smooth = True
            f[mat_id_layer] = int(mid_val)
            for loop, uv in zip(f.loops, u_seq):
                loop[uv_layer].uv = uv
            return f
        except ValueError:
            return None

    # 1. Create concentric border ring vertices & connect crisp quad strips!
    ring_bm = []
    ring_uv = []
    for k, (off_mm, rel_mm, clr_mm, _) in enumerate(eff_profile):
        pts = rings_2d[k]
        rel = np.full(len(pts), rel_mm, dtype=np.float64)
        clr = np.full(len(pts), clr_mm, dtype=np.float64)
        ring_bm.append(create_bm_verts(pts, rel, clr))
        ring_uv.append([to_uv(p[0], p[1]) for p in pts])

    for k in range(len(eff_profile) - 1):
        mid_val = eff_profile[k][3]
        rA, rB = ring_bm[k], ring_bm[k + 1]
        uA, uB = ring_uv[k], ring_uv[k + 1]
        for i in range(n_ring):
            j = (i + 1) % n_ring
            # Ring A is outer (CCW), Ring B is inner (CCW):
            # Quad (A[i], A[j], B[j], B[i]) is CCW in 2D (outward normal)!
            add_face([rA[i], rA[j], rB[j], rB[i]], [uA[i], uA[j], uB[j], uB[i]], mid_val)

    # 2. Build circular screw hole grommet rings (if any) & medallion rings (if any)!
    hole_outer_loops = []  # list of (pts_2d_cw, bm_verts_cw, uvs_cw) for constrained bed fill
    if holes:
        n_seg = 36 if is_high else 22
        ang = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        for h in holes:
            vc, uc = h["vc"], h["uc"]
            # Concentric rings from inner tucked bore -> chamfered collar top -> outer collar bevel -> gutter -> bed edge
            h_spec = [
                (h["r_in"],              -0.12, -99.0, h.get("mat_collar", 4)),
                (h["r_in"] + 0.35,       h.get("h_bevel", 0.66), 0.16, h.get("mat_collar", 4)),
                (h["r_out"] - 0.35,      h.get("h_bevel", 0.66), 0.16, h.get("mat_collar", 4)),
                (h["r_out"],             0.34, 0.12, 3),
                (h["r_gutter"],          bed_relief_mm, 0.18, 1),
            ]
            h_rings_bm, h_rings_uv, h_rings_2d = [], [], []
            for rad, rel_mm, clr_mm, _ in h_spec:
                pts = np.stack([vc + rad * ca, uc + rad * sa], axis=-1)
                h_rings_2d.append(pts)
                h_rings_bm.append(create_bm_verts(pts, np.full(n_seg, rel_mm), np.full(n_seg, clr_mm)))
                h_rings_uv.append([to_uv(p[0], p[1]) for p in pts])
            for k in range(len(h_spec) - 1):
                mid_v = h_spec[k][3]
                rIn, rOut = h_rings_bm[k], h_rings_bm[k + 1]
                uIn, uOut = h_rings_uv[k], h_rings_uv[k + 1]
                for i in range(n_seg):
                    j = (i + 1) % n_seg
                    # rOut is outside rIn (both CCW): (rOut[i], rOut[j], rIn[j], rIn[i]) is CCW!
                    add_face([rOut[i], rOut[j], rIn[j], rIn[i]], [uOut[i], uOut[j], uIn[j], uIn[i]], mid_v)
            hole_outer_loops.append((h_rings_2d[-1], h_rings_bm[-1], h_rings_uv[-1]))

    if medallions:
        n_seg = 48 if is_high else 28
        ang = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        for md in medallions:
            vc, uc = md["vc"], md["uc"]
            m_mat = md.get("mat_id", 6)
            r_disk = md["r_rim"] - 0.65
            # Concentric rings from disk edge -> raised bronze bevel rim -> recessed dark moat -> bed edge
            m_spec = [
                (r_disk,              0.50, 0.18, m_mat),
                (md["r_rim"] - 0.25,  md.get("h_rim", 0.78), 0.20, m_mat),
                (md["r_rim"],         md.get("h_rim", 0.78), 0.20, m_mat),
                (md["r_moat_in"],     0.28, 0.12, 3),
                (md["r_moat_out"],    bed_relief_mm, 0.18, 1),
            ]
            m_rings_bm, m_rings_uv, m_rings_2d = [], [], []
            for rad, rel_mm, clr_mm, _ in m_spec:
                pts = np.stack([vc + rad * ca, uc + rad * sa], axis=-1)
                m_rings_2d.append(pts)
                m_rings_bm.append(create_bm_verts(pts, np.full(n_seg, rel_mm), np.full(n_seg, clr_mm)))
                m_rings_uv.append([to_uv(p[0], p[1]) for p in pts])
            for k in range(len(m_spec) - 1):
                mid_v = m_spec[k][3]
                rIn, rOut = m_rings_bm[k], m_rings_bm[k + 1]
                uIn, uOut = m_rings_uv[k], m_rings_uv[k + 1]
                for i in range(n_seg):
                    j = (i + 1) % n_seg
                    add_face([rOut[i], rOut[j], rIn[j], rIn[i]], [uOut[i], uOut[j], uIn[j], uIn[i]], mid_v)

            # Fill medallion interior disk (dense polar rings on HighPoly for 3D Viper Crest relief!)
            n_rad = 14 if is_high else 4
            prev_bm = m_rings_bm[0]
            prev_uv = m_rings_uv[0]
            for ir in range(n_rad - 1, 0, -1):
                rad = r_disk * (ir / float(n_rad))
                pts = np.stack([vc + rad * ca, uc + rad * sa], axis=-1)
                rel = np.full(n_seg, 0.48, dtype=np.float64)
                if is_high and md.get("crest_fn") is not None:
                    rel = rel + md["crest_fn"](pts[:, 0] - vc, pts[:, 1] - uc, r_disk)
                cur_bm = create_bm_verts(pts, rel, np.full(n_seg, 0.18))
                cur_uv = [to_uv(p[0], p[1]) for p in pts]
                for i in range(n_seg):
                    j = (i + 1) % n_seg
                    add_face([prev_bm[i], prev_bm[j], cur_bm[j], cur_bm[i]],
                             [prev_uv[i], prev_uv[j], cur_uv[j], cur_uv[i]], m_mat)
                prev_bm, prev_uv = cur_bm, cur_uv
            # Center fan
            c_rel = 0.48
            if is_high and md.get("crest_fn") is not None:
                c_rel += float(md["crest_fn"](np.array([0.0]), np.array([0.0]), r_disk)[0])
            c_bm = create_bm_verts(np.array([[vc, uc]]), np.array([c_rel]), np.array([0.18]))[0]
            c_uv = to_uv(vc, uc)
            for i in range(n_seg):
                j = (i + 1) % n_seg
                add_face([prev_bm[i], prev_bm[j], c_bm], [prev_uv[i], prev_uv[j], c_uv], m_mat)

            hole_outer_loops.append((m_rings_2d[-1], m_rings_bm[-1], m_rings_uv[-1]))

    # 3. Triangulate stipple bed seamlessly between inner_bed_poly, int_pts, and any hole_outer_loops!
    # Use clean 2D Delaunay triangulation (`scipy.spatial.Delaunay` or pure Blender `mathutils.geometry.delaunay_2d_cdt`)!
    from mathutils.geometry import delaunay_2d_cdt
    all_2d = []
    all_bm = []
    all_uv = []
    # Add outer bed ring vertices (Ring -1)
    idx_outer_start = 0
    for p, bv, uv in zip(inner_bed_poly, ring_bm[-1], ring_uv[-1]):
        all_2d.append(Vector((float(p[0]), float(p[1]))))
        all_bm.append(bv)
        all_uv.append(uv)
    edges = [(i, (i + 1) % n_ring) for i in range(n_ring)]

    # Add hole outer loops as constrained boundary edges
    for h_pts, h_bm, h_uv in hole_outer_loops:
        h_start = len(all_2d)
        nh = len(h_pts)
        for p, bv, uv in zip(h_pts, h_bm, h_uv):
            all_2d.append(Vector((float(p[0]), float(p[1]))))
            all_bm.append(bv)
            all_uv.append(uv)
        for i in range(nh):
            edges.append((h_start + i, h_start + (i + 1) % nh))

    # Add interior grid points (with optional HighPoly 3D relief sculpting!)
    if len(int_pts) > 0:
        rel_int = np.full(len(int_pts), bed_relief_mm, dtype=np.float64)
        if is_high and sculpt_fn is not None:
            d_bed = signed_dist_to_polygon(int_pts, inner_bed_poly)
            if holes:
                for h in holes:
                    d_bed = np.minimum(d_bed, np.hypot(int_pts[:, 0] - h["vc"], int_pts[:, 1] - h["uc"]) - h["r_gutter"])
            if medallions:
                for md in medallions:
                    d_bed = np.minimum(d_bed, np.hypot(int_pts[:, 0] - md["vc"], int_pts[:, 1] - md["uc"]) - md["r_moat_out"])
            rel_int = rel_int + sculpt_fn(int_pts[:, 0], int_pts[:, 1], d_bed)
        int_bm = create_bm_verts(int_pts, rel_int, np.full(len(int_pts), 0.16))
        for p, bv in zip(int_pts, int_bm):
            all_2d.append(Vector((float(p[0]), float(p[1]))))
            all_bm.append(bv)
            all_uv.append(to_uv(p[0], p[1]))

    # Constrained Delaunay Triangulation (output_type=0 = all triangles inside convex hull; filter centroids!)
    cdt_verts, cdt_edges, cdt_faces, orig_verts, _, _ = delaunay_2d_cdt(all_2d, edges, [], 0, 1e-4)

    # Map every CDT vertex back to our existing bm vert (or create new if CDT inserted a Steiner point)
    cdt_bm = []
    cdt_uv = []
    for ci, ov_list in enumerate(orig_verts):
        if ov_list:
            oi = ov_list[0]
            cdt_bm.append(all_bm[oi])
            cdt_uv.append(all_uv[oi])
        else:
            cv = cdt_verts[ci]
            vv, uu = np.array([cv.x]), np.array([cv.y])
            rel = np.array([bed_relief_mm])
            if is_high and sculpt_fn is not None:
                d_b = signed_dist_to_polygon(np.array([[cv.x, cv.y]]), inner_bed_poly)
                rel = rel + sculpt_fn(vv, uu, d_b)
            cdt_bm.append(create_bm_verts(np.array([[cv.x, cv.y]]), rel, np.array([0.16]))[0])
            cdt_uv.append(to_uv(cv.x, cv.y))

    # Filter triangles whose centroids are strictly INSIDE inner_bed_poly AND OUTSIDE all holes/medallions
    centroids = []
    valid_face_idxs = []
    for fi, face in enumerate(cdt_faces):
        if len(face) != 3:
            continue
        p0, p1, p2 = cdt_verts[face[0]], cdt_verts[face[1]], cdt_verts[face[2]]
        # Skip degenerate slivers
        area2 = (p1.x - p0.x) * (p2.y - p0.y) - (p1.y - p0.y) * (p2.x - p0.x)
        if abs(area2) < 1e-6:
            continue
        centroids.append(((p0.x + p1.x + p2.x) / 3.0, (p0.y + p1.y + p2.y) / 3.0))
        valid_face_idxs.append((fi, area2 < 0))

    if centroids:
        c_arr = np.asarray(centroids, dtype=np.float64)
        in_ok = points_in_polygon(c_arr, inner_bed_poly)
        if holes:
            for h in holes:
                in_ok &= np.hypot(c_arr[:, 0] - h["vc"], c_arr[:, 1] - h["uc"]) > h["r_gutter"] - 1e-3
        if medallions:
            for md in medallions:
                in_ok &= np.hypot(c_arr[:, 0] - md["vc"], c_arr[:, 1] - md["uc"]) > md["r_moat_out"] - 1e-3
        for idx_c, (fi, is_cw) in enumerate(valid_face_idxs):
            if not in_ok[idx_c]:
                continue
            a, b, c = cdt_faces[fi]
            if is_cw:
                a, b, c = a, c, b
            add_face([cdt_bm[a], cdt_bm[b], cdt_bm[c]], [cdt_uv[a], cdt_uv[b], cdt_uv[c]], 1)


# ---------------------------------------------------------------------------
# Conformal Frontstrap / Backstrap Strip Builder (projects along ±e_fwd!)
# ---------------------------------------------------------------------------
def build_conformal_strap_panel(
    bm: bmesh.types.BMesh,
    mat_id_layer,
    uv_layer,
    bvh: BVHTree,
    fr: GripFrame,
    fwd_sign: float,
    s_half_mm: float,
    u_lo_mm: float,
    u_hi_mm: float,
    uv_origin_su: tuple,
    uv_scale_inv: float,
    uv_offset: tuple,
    corner_r_mm: float = 1.8,
    bevel_w_mm: float = 1.4,
    gutter_w_mm: float = 0.45,
    bed_relief_mm: float = 0.36,
    is_high: bool = False,
    sculpt_fn=None,
):
    """Build a crisp CNC-bordered frontstrap (+fwd) or backstrap (-fwd) conformal inlay strip!"""
    # Build a synthetic sampler oriented along fwd_sign * e_fwd in (s_mm, u_mm) plane!
    # Temporarily create a rotated GripFrame where e_side_new = e_fwd, e_fwd_new = -e_side (or +e_side)
    sub_fr = GripFrame.__new__(GripFrame)
    sub_fr.origin = fr.origin.copy()
    sub_fr.e_side = fr.e_fwd.copy()
    sub_fr.e_fwd  = -fr.e_side.copy()
    sub_fr.e_up   = fr.e_up.copy()
    sub_fr.det = float(np.linalg.det(np.stack([sub_fr.e_side, sub_fr.e_fwd, sub_fr.e_up], axis=1)))

    ctrl = [
        (-s_half_mm, u_lo_mm),
        (+s_half_mm, u_lo_mm),
        (+s_half_mm, u_hi_mm),
        (-s_half_mm, u_hi_mm),
    ]
    outer_poly = fillet_polygon(ctrl, corner_r_mm, arc_segs=6 if is_high else 4)
    sampler = HostSideSampler(
        bvh, sub_fr, fwd_sign,
        v_range=(-s_half_mm - 2.0, s_half_mm + 2.0),
        u_range=(u_lo_mm - 2.0, u_hi_mm + 2.0),
        grid_step_mm=0.55,
        smooth_sigma_mm=0.65,
        use_locmax=False,
    )
    b_prof = [
        (0.00,                      -0.18, -99.0, 2),
        (0.45,                      bed_relief_mm + 0.14, 0.08, 2),
        (bevel_w_mm,                bed_relief_mm + 0.14, 0.08, 3),
        (bevel_w_mm + gutter_w_mm,  bed_relief_mm - 0.10, 0.06, 3),
        (bevel_w_mm + gutter_w_mm + 0.35, bed_relief_mm, 0.08, 1),
    ]
    build_conformal_side_panel(
        bm, mat_id_layer, uv_layer,
        outer_poly, sampler, sub_fr,
        uv_origin_vu=uv_origin_su,
        uv_scale_inv=uv_scale_inv,
        uv_offset=uv_offset,
        border_profile=b_prof,
        bed_relief_mm=bed_relief_mm,
        bed_grid_mm=1.65,
        poly_step_mm=1.25,
        sculpt_fn=sculpt_fn,
        is_high=is_high,
    )


# ---------------------------------------------------------------------------
# Pit Viper 2011 VIP Scales 3D Sculptor + 3D Viper Crest Medallion Sculptor!
# ---------------------------------------------------------------------------
def viper_scales_sculpt_mm(v_mm: np.ndarray, u_mm: np.ndarray, d_bed: np.ndarray,
                           scale_w: float = 3.2, scale_h: float = 4.2, depth_mm: float = 0.24) -> np.ndarray:
    """True 3D overlapping shield-shaped viper scales strictly aligned ALONG u_mm (grip rake)!"""
    # Taper relief smoothly to 0 within 0.6 mm of the recessed gutter border
    fade = np.clip(d_bed / 0.65, 0.0, 1.0)
    fade = fade * fade * (3.0 - 2.0 * fade)

    # Staggered brickwork of shield scales pointing downward (-u_mm) along grip rake!
    row_f = u_mm / scale_h
    row_i = np.floor(row_f)
    col_shift = (row_i.astype(np.int64) & 1) * 0.5
    col_f = v_mm / scale_w + col_shift

    best_h = np.zeros_like(v_mm, dtype=np.float64)
    # Check current & upper neighbor rows for realistic overlapping shingle relief!
    for dr in (0, 1):
        r_idx = row_i + dr
        sh = (r_idx.astype(np.int64) & 1) * 0.5
        c_idx = np.floor(v_mm / scale_w + sh + 0.5)
        vc = (c_idx - sh) * scale_w
        uc = (r_idx + 0.5) * scale_h
        # Local normalized coords inside scale cell: x in [-0.5, 0.5], y in [-0.5, 0.5] (y=-0.5 is pointed lower tip)
        lx = (v_mm - vc) / (scale_w * 0.52)
        ly = (u_mm - uc) / (scale_h * 0.58)
        # Shield / diamond viper scale SDF: wider at top (ly > 0), pointed V-tip at bottom (ly < 0)!
        width_at_y = np.where(ly >= 0.0, 1.0 - 0.18 * ly, np.clip(1.0 + 0.92 * ly, 0.0, 1.0))
        in_y = (ly >= -1.05) & (ly <= 0.85)
        dist_edge = np.minimum(width_at_y - np.abs(lx), 0.85 - ly)
        # Convex dome + crisp median dorsal keel ridge along lx = 0!
        dome = np.clip(dist_edge / 0.32, 0.0, 1.0)
        dome = np.sqrt(np.maximum(dome, 0.0))
        keel = 0.22 * np.exp(-((lx / 0.24) ** 2)) * np.clip(dist_edge * 2.5, 0.0, 1.0)
        # Shingle slope: lower tip (ly < 0) stands prouder over the scale below it!
        shingle = 0.55 + 0.45 * np.clip((0.6 - ly) / 1.4, 0.0, 1.0)
        h_s = np.where(in_y & (dist_edge > 0.0), (0.78 * dome + keel) * shingle, 0.0)
        best_h = np.maximum(best_h, h_s)

    return best_h * depth_mm * fade


def viper_crest_medallion_sculpt_mm(dv: np.ndarray, du: np.ndarray, r_disk: float) -> np.ndarray:
    """3D CNC-machined triangular Viper Crest fang emblem inside circular bronze medallion!"""
    # Normalize to [-1, 1] inside disk
    x = dv / max(r_disk, 1e-4)
    y = du / max(r_disk, 1e-4)
    r = np.hypot(x, y)
    # Inverted tactical shield triangle (base at y = +0.48, apex at y = -0.68)
    d_top = 0.48 - y
    d_left = (x * 0.86 + (y + 0.68) * 0.52)
    d_right = (-x * 0.86 + (y + 0.68) * 0.52)
    d_tri = np.minimum(d_top, np.minimum(d_left, d_right))
    # Outer raised shield frame + twin fangs descending from top inside shield!
    frame = np.clip((0.18 - np.abs(d_tri - 0.14)) / 0.08, 0.0, 1.0) * (d_tri > 0.02)
    # Twin viper fangs + central diamond slit
    fang_l = np.exp(-(((x + 0.19) / 0.09) ** 2)) * np.clip((0.36 - np.abs(y - 0.02)) / 0.12, 0.0, 1.0)
    fang_r = np.exp(-(((x - 0.19) / 0.09) ** 2)) * np.clip((0.36 - np.abs(y - 0.02)) / 0.12, 0.0, 1.0)
    core   = np.exp(-((x / 0.11) ** 2 + ((y - 0.14) / 0.16) ** 2))
    crest  = np.clip(np.maximum(frame * 0.95, np.maximum(fang_l + fang_r, core) * 0.85), 0.0, 1.0)
    # Subtle outer chamfer ring inside disk
    inner_ring = np.clip((0.08 - np.abs(r - 0.88)) / 0.04, 0.0, 1.0) * 0.45
    return np.maximum(crest, inner_ring) * 0.32


# ---------------------------------------------------------------------------
# Export Mesh (Blender-mm -> UE-cm .bin with positions, normals, UVs, matIDs, tris)
# ---------------------------------------------------------------------------
def export_bmesh_to_ue_bin(bm: bmesh.types.BMesh, uv_layer, mat_id_layer, out_path: Path):
    """Export triangulated Blender BMesh to compact UE-ready .bin (exact UE-cm, normals, UV0, matIDs)."""
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()

    # Build split-vertex arrays per face-loop (preserves sharp UV seams & smooth/bevel normals cleanly!)
    # Use crease-aware per-loop normal via Blender Mesh object so Weighted/Smooth bevel normals are crisp!
    me = bpy.data.meshes.new("_tmp_export")
    bm.to_mesh(me)
    me.update()

    # Store face mat_ids from bm before freeing or read in exact face order
    face_mids = [int(f[mat_id_layer]) for f in bm.faces]
    uv_data = me.uv_layers.active.data if me.uv_layers.active else None

    # Deduplicate vertices by (pos_q, nrm_q, uv_q) for clean compact UE mesh!
    v_map = {}
    out_pos = []
    out_nrm = []
    out_uv  = []
    out_tris = []
    out_mids = []

    # Compute corner normals (Blender 5.1 uses corner_normals!)
    cnorms = me.corner_normals
    verts_co = me.vertices
    for fi, poly in enumerate(me.polygons):
        assert poly.loop_total == 3
        tri_idx = []
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            co = verts_co[vi].co
            no = cnorms[li].vector
            uv = uv_data[li].uv if uv_data else (0.0, 0.0)
            # Quantize key
            key = (
                round(co.x, 4), round(co.y, 4), round(co.z, 4),
                round(no.x, 3), round(no.y, 3), round(no.z, 3),
                round(uv[0], 5), round(uv[1], 5),
            )
            idx = v_map.get(key)
            if idx is None:
                idx = len(out_pos)
                v_map[key] = idx
                # Convert Blender-mm -> UE-cm (x*0.1, -y*0.1, z*0.1), n_ue=(nx, -ny, nz), uv_ue=(u, 1-v)
                out_pos.append((co.x * 0.1, -co.y * 0.1, co.z * 0.1))
                nl = math.sqrt(no.x * no.x + no.y * no.y + no.z * no.z) or 1.0
                out_nrm.append((no.x / nl, -no.y / nl, no.z / nl))
                out_uv.append((uv[0], 1.0 - uv[1]))
            tri_idx.append(idx)
        out_tris.append(tuple(tri_idx))
        out_mids.append(face_mids[fi] if fi < len(face_mids) else 1)

    bpy.data.meshes.remove(me)

    nv = len(out_pos)
    nt = len(out_tris)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as f:
        f.write(struct.pack("<II", nv, nt))
        f.write(np.asarray(out_pos, dtype="<f4").tobytes())
        f.write(np.asarray(out_nrm, dtype="<f4").tobytes())
        f.write(np.asarray(out_uv,  dtype="<f4").tobytes())
        f.write(np.asarray(out_tris, dtype="<u4").tobytes())
        f.write(np.asarray(out_mids, dtype="<i4").tobytes())
    return nv, nt


def verify_bvh_clearance(bm: bmesh.types.BMesh, mat_id_layer, bvh: BVHTree, fr: GripFrame):
    """Quantitative BVH clearance check: verify stipple bed sits cleanly OUTSIDE host (0 poke-through, 0 floating)."""
    bed_dists = []
    max_gap = 0.0
    for f in bm.faces:
        if int(f[mat_id_layer]) != 1:
            continue
        c = f.calc_center_median()
        loc, nrm, idx, dist = bvh.find_nearest(c)
        if loc is None:
            continue
        # Signed distance relative to face normal
        delta = c - loc
        sgn = 1.0 if delta.dot(f.normal) >= 0.0 else -1.0
        sd = sgn * float(dist)
        bed_dists.append(sd)
        if sd > max_gap:
            max_gap = sd
    if not bed_dists:
        return {"bed_faces": 0}
    arr = np.asarray(bed_dists, dtype=np.float64)
    return {
        "bed_faces": int(len(arr)),
        "p01_mm": round(float(np.percentile(arr, 1)), 3),
        "p50_mm": round(float(np.median(arr)), 3),
        "p99_mm": round(float(np.percentile(arr, 99)), 3),
        "min_mm": round(float(arr.min()), 3),
        "max_mm": round(float(arr.max()), 3),
        "neg_pct": round(float(np.mean(arr < 0.0) * 100.0), 2),
    }


def make_blender_object(name: str, bm: bmesh.types.BMesh, uv_layer, mat_id_layer):
    """Materialize BMesh into a Blender Object with per-MaterialID colored slots for CAD preview & baking."""
    me = bpy.data.meshes.new(name)
    # Assign material indices based on mat_id_layer so Embree & Clay Preview know every MaterialID!
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    for f in bm.faces:
        f.material_index = max(0, min(6, int(f[mat_id_layer])))
    bm.to_mesh(me)
    me.update()
    # Attach 7 distinct MatID materials
    palette = [
        ("MATID_0_Unused",    (0.10, 0.10, 0.10, 1.0), 0.0, 0.8),
        ("MATID_1_Stipple",   (0.11, 0.12, 0.13, 1.0), 0.0, 0.72),
        ("MATID_2_Border",    (0.18, 0.20, 0.23, 1.0), 0.15, 0.42),
        ("MATID_3_Gutter",    (0.05, 0.05, 0.06, 1.0), 0.10, 0.65),
        ("MATID_4_SteelRing", (0.34, 0.37, 0.42, 1.0), 0.88, 0.32),
        ("MATID_5_BronzePin", (0.76, 0.54, 0.28, 1.0), 0.94, 0.26),
        ("MATID_6_ViperCrest",(0.80, 0.57, 0.29, 1.0), 0.95, 0.24),
    ]
    for mname, col, met, rgh in palette:
        mat = bpy.data.materials.get(mname)
        if mat is None:
            mat = bpy.data.materials.new(mname)
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = col
                bsdf.inputs["Metallic"].default_value = met
                bsdf.inputs["Roughness"].default_value = rgh
        me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj
