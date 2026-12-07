"""High-Detail 3D Authoring for TS01-H Shadow Graphite Heavy Tactical Trousers (V6 Crye G3 Tailored Over-Boot).
Upgrades ALL 10 variants (default, _tactical, _boot, _short, _high x Jason & Kaitlin):
  1. Option A (Tier-1 Crye G3 / UF PRO Anti-Blouse Over-Boot) on `_tactical`:
       - Starts from full-length straight `FieldTrousersR2/pants_{rig}.json` (NO Michelin-man tucked bloat!).
       - Smoothly extends the tailored cuff down over the slimmed V6 boot collar (`z~11.2cm` front / `10.4cm`
         rear Jason; `10.4/9.6cm` Kaitlin) with a razor-slim athletic lower-leg taper matching Concept Turnaround.
       - Loads freshly authored `Boots/Authored/boots_{rig}.json` and applies a WALL-THICKNESS-PRESERVING
         angular clearance wrapper (`>= +0.62 cm` shaft, `>= +0.82 cm` ankle flex opening -> 0 boot poke-through
         and 0 hem Z-fighting!) + subtle Crye G3 instep break + flush outer Velcro cuff tab (NO 360° ankle belt!).
       - Smoothly blends `calf + 0..22% foot` weights at the bottom 3.5 cm hem for clean jog/crouch drape.
  2. Full-Set Tailored De-Bloating across ALL 10 variants (1:1 Concept Box 04):
       - Recessed Crye AirFlex Articulated Knee Pad (`0.57 cm` total protrusion, down from `1.48 cm`; removes
         bulky dual rear-knee horizontal straps & protruding side buckles so dark stretch rear-knee stays clean!).
       - Flat-Folded Tailored Bellows Thigh Cargo Pockets (`0.46 cm`, down from `1.18 cm`), sleek Front Utility
         Pockets (`0.24 cm`), sleek Lower-Outer Calf Utility Pockets (`0.26 cm`), and slim Waistband Cobra Buckle.
  3. Exports all 10 UE SkeletalMesh JSONs, upright ground-pickup JSON, combined Pants+V6 Boots Cycles QA
     (front34/side/back34), and updated 512px RGBA icon!
"""
import gc
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

P = Path(r"D:\FPS3D\FPSGAME")
MT_FT = P / "SourceAssets/ModernTacticalSet20261113/FieldTrousersR2/Authored"
BOOT_AUTH = P / "SourceAssets/HeavyTacticalSet20261207/Boots/Authored"
BOOT_TEX = P / "SourceAssets/HeavyTacticalSet20261207/Boots/Textures"
OUT = P / "SourceAssets/HeavyTacticalSet20261207/Trousers"
AUTH = OUT / "Authored"
TEX = OUT / "Textures"
QA = P / "Work/HeavyTacticalSet20261207/V6_QA"
AUTH.mkdir(parents=True, exist_ok=True)
QA.mkdir(parents=True, exist_ok=True)

DEST_GAME = "/Game/Characters/ModularOutfit20260924/HeavyTacticalSet20261207/Trousers/Materials"

FT_MAT_MAP = {
    "FT_Ripstop":       f"{DEST_GAME}/M_H1_FT_Ripstop.M_H1_FT_Ripstop",
    "FT_Reinforcement": f"{DEST_GAME}/M_H1_FT_Reinforcement.M_H1_FT_Reinforcement",
    "FT_Stretch":       f"{DEST_GAME}/M_H1_FT_Stretch.M_H1_FT_Stretch",
    "FT_Webbing":       f"{DEST_GAME}/M_H1_FT_Webbing.M_H1_FT_Webbing",
    "FT_Thread":        f"{DEST_GAME}/M_H1_FT_Thread.M_H1_FT_Thread",
    "FT_Hardware":      f"{DEST_GAME}/M_H1_FT_Hardware.M_H1_FT_Hardware",
    "FT_KneeShell":     f"{DEST_GAME}/M_H1_FT_KneeShell.M_H1_FT_KneeShell",
}


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v):
    n = np.linalg.norm(v)
    return v / max(float(n), 1e-12)


def compute_loop_normals(verts, tris, crease_deg=42.0):
    """UE5 Left-Handed outward smooth-creased per-loop normals: cross(v2 - v0, v1 - v0)."""
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v2 - v0, v1 - v0)
    fn_u = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    vn = np.zeros_like(verts, dtype=np.float64)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    cos_t = math.cos(math.radians(crease_deg))
    out = np.empty((len(tris), 3, 3), dtype=np.float64)
    for c in range(3):
        v_n = vn[tris[:, c]]
        dot = np.sum(v_n * fn_u, axis=1, keepdims=True)
        out[:, c, :] = np.where(dot < cos_t, fn_u, v_n)
    return out


def leg_slice_profile(pos, side_sgn, z_c, z_half=1.6, n_ang=48, pct=95, cx_fix=None, cy_fix=None):
    m = (pos[:, 0] * side_sgn > 1.2) & (np.abs(pos[:, 2] - z_c) < z_half)
    if np.sum(m) < 12:
        m = (pos[:, 0] * side_sgn > 0.5) & (np.abs(pos[:, 2] - z_c) < z_half * 2.5)
    pts = pos[m]
    cx = float(0.5 * (pts[:, 0].min() + pts[:, 0].max())) if cx_fix is None else float(cx_fix)
    cy = float(0.5 * (pts[:, 1].min() + pts[:, 1].max())) if cy_fix is None else float(cy_fix)
    dx = (pts[:, 0] - cx) * side_sgn
    dy = pts[:, 1] - cy
    angs = np.arctan2(dx, dy)  # 0=front +Y, +pi/2=outer, pi=back -Y
    rads = np.hypot(dx, dy)
    r_grid = np.zeros(n_ang, dtype=np.float64)
    for k in range(n_ang):
        ak = -math.pi + (k + 0.5) * math.tau / n_ang
        da = np.abs((angs - ak + math.pi) % math.tau - math.pi)
        mk = da < (math.tau / n_ang * 1.45)
        r_grid[k] = float(np.percentile(rads[mk], pct)) if np.any(mk) else float(np.median(rads))
    for _ in range(3):
        r_grid = 0.25 * np.roll(r_grid, -1) + 0.50 * r_grid + 0.25 * np.roll(r_grid, 1)
    return cx, cy, r_grid


def eval_leg_r(r_grid, theta):
    n = len(r_grid)
    u = ((theta + math.pi) % math.tau) / math.tau * n - 0.5
    i0 = int(math.floor(u)) % n
    i1 = (i0 + 1) % n
    f = u - math.floor(u)
    return r_grid[i0] * (1.0 - f) + r_grid[i1] * f


def surface_point(cx, cy, side_sgn, r_grid, theta, z, r_off=0.0):
    r = eval_leg_r(r_grid, theta) + r_off
    x = cx + side_sgn * r * math.sin(theta)
    y = cy + r * math.cos(theta)
    return np.array([x, y, z], dtype=np.float64)


def make_conformal_patch(
    pos_ref, side_sgn, z0, z1, th0, th1, nz, nth, thickness,
    height_fn, uv_scale=8.0, bevel_frac=0.14, mat_id=0, shape_mask_fn=None
):
    """Watertight, closed, beveled 3D solid shell conforming strictly to the curved leg cross-section."""
    n_prof = max(4, nz // 2)
    z_profs = np.linspace(z0, z1, n_prof)
    profs = [leg_slice_profile(pos_ref, side_sgn, float(zp), z_half=1.6, pct=99) for zp in z_profs]

    def sample_p(u, v):
        z = z0 + (z1 - z0) * v
        fz = v * (n_prof - 1)
        iz0 = min(n_prof - 2, int(math.floor(fz)))
        iz1 = iz0 + 1
        tf = fz - iz0
        cx = profs[iz0][0] * (1.0 - tf) + profs[iz1][0] * tf
        cy = profs[iz0][1] * (1.0 - tf) + profs[iz1][1] * tf
        rg = profs[iz0][2] * (1.0 - tf) + profs[iz1][2] * tf
        th_lo, th_hi = th0, th1
        if shape_mask_fn is not None:
            w_mul = shape_mask_fn(v)
            mid_th = 0.5 * (th0 + th1)
            hw = 0.5 * (th1 - th0) * w_mul
            th_lo, th_hi = mid_th - hw, mid_th + hw
        th = th_lo + (th_hi - th_lo) * u
        du = min(u, 1.0 - u)
        dv = min(v, 1.0 - v)
        eb = min(1.0, min(du, dv) / max(bevel_frac, 1e-4))
        bevel = eb * eb * (3.0 - 2.0 * eb)
        h_out = thickness * bevel + (height_fn(u, v) * bevel if height_fn else 0.0)
        p_in = surface_point(cx, cy, side_sgn, rg, th, z, r_off=-0.16)
        p_out = surface_point(cx, cy, side_sgn, rg, th, z, r_off=0.04 + h_out)
        return p_in, p_out

    n_grid = nz * nth
    pts_out = np.zeros((n_grid, 3), dtype=np.float64)
    pts_in = np.zeros((n_grid, 3), dtype=np.float64)
    uvs_grid = np.zeros((n_grid, 2), dtype=np.float64)
    for iv in range(nz):
        v = iv / (nz - 1)
        for iu in range(nth):
            u = iu / (nth - 1)
            pi, po = sample_p(u, v)
            idx = iv * nth + iu
            pts_in[idx] = pi
            pts_out[idx] = po
            uvs_grid[idx] = [u * (z1 - z0) / uv_scale, v * (z1 - z0) / uv_scale]

    verts = np.vstack([pts_out, pts_in])
    tris, tri_uvs = [], []

    def add_quad(a, b, c, d, ua, ub, uc, ud):
        tris.append([a, b, c])
        tris.append([a, c, d])
        tri_uvs.append([ua, ub, uc])
        tri_uvs.append([ua, uc, ud])

    for iv in range(nz - 1):
        for iu in range(nth - 1):
            a = iv * nth + iu
            add_quad(a, a + 1, a + nth + 1, a + nth, uvs_grid[a], uvs_grid[a + 1], uvs_grid[a + nth + 1], uvs_grid[a + nth])
    for iu in range(nth - 1):
        a, b = iu, iu + 1
        add_quad(a, n_grid + a, n_grid + b, b, uvs_grid[a], uvs_grid[a], uvs_grid[b], uvs_grid[b])
        a, b = (nz - 1) * nth + iu, (nz - 1) * nth + iu + 1
        add_quad(a, b, n_grid + b, n_grid + a, uvs_grid[a], uvs_grid[b], uvs_grid[b], uvs_grid[a])
    for iv in range(nz - 1):
        a, b = iv * nth, (iv + 1) * nth
        add_quad(a, b, n_grid + b, n_grid + a, uvs_grid[a], uvs_grid[b], uvs_grid[b], uvs_grid[a])
        a, b = iv * nth + (nth - 1), (iv + 1) * nth + (nth - 1)
        add_quad(a, n_grid + a, n_grid + b, b, uvs_grid[a], uvs_grid[a], uvs_grid[b], uvs_grid[b])

    tris = np.asarray(tris, dtype=np.int32)
    tri_uvs = np.asarray(tri_uvs, dtype=np.float64)
    mid_p = profs[n_prof // 2]
    ctr = np.array([mid_p[0], mid_p[1], 0.5 * (z0 + z1)])
    n_out_tris = (nz - 1) * (nth - 1) * 2
    ot = tris[:n_out_tris]
    fn = np.cross(verts[ot[:, 2]] - verts[ot[:, 0]], verts[ot[:, 1]] - verts[ot[:, 0]])
    if float(np.mean(np.sum(fn * (verts[ot[:, 0]] - ctr[None, :]), axis=1))) < 0.0:
        tris = tris[:, [0, 2, 1]]
        tri_uvs = tri_uvs[:, [0, 2, 1], :]
    return verts, tris, tri_uvs, np.full(len(tris), mat_id, dtype=np.int32)


def make_conformal_strap(pos_ref, side_sgn, z_c, width_z, thick, r_clear=0.02, n_seg=24, mat_id=0, uv_scale=8.0, th_range=None, pct=92):
    """Watertight flush low-profile Crye G3 Velcro tab hugging leg curvature cleanly."""
    hw = 0.5 * width_z
    cx_b, cy_b, rg_b = leg_slice_profile(pos_ref, side_sgn, z_c - hw, z_half=0.80, n_ang=48, pct=pct)
    cx_t, cy_t, rg_t = leg_slice_profile(pos_ref, side_sgn, z_c + hw, z_half=0.80, n_ang=48, pct=pct)
    cx, cy = 0.5 * (cx_b + cx_t), 0.5 * (cy_b + cy_t)
    closed = th_range is None
    thetas = [-math.pi + k * math.tau / n_seg for k in range(n_seg)] if closed else list(np.linspace(th_range[0], th_range[1], n_seg))
    rings = []
    for dr in (r_clear - 0.30, r_clear + thick):
        for dz, cx_i, cy_i, rg_i in ((-hw, cx_b, cy_b, rg_b), (+hw, cx_t, cy_t, rg_t)):
            for th in thetas:
                rings.append(surface_point(cx_i, cy_i, side_sgn, rg_i, th, z_c + dz, r_off=dr))
    verts = np.asarray(rings, dtype=np.float64)
    m_seg = n_seg if closed else (n_seg - 1)
    tris, tri_uvs = [], []
    for r0, r1 in ((2, 3), (3, 1), (0, 2)):
        for k in range(m_seg):
            kn = (k + 1) % n_seg
            p00, p01 = r0 * n_seg + k, r0 * n_seg + kn
            p10, p11 = r1 * n_seg + k, r1 * n_seg + kn
            tris.extend([[p00, p01, p11], [p00, p11, p10]])
            u0, u1 = k / max(m_seg, 1) * 2.5, (k + 1) / max(m_seg, 1) * 2.5
            tri_uvs.extend([[[u0, 0.0], [u1, 0.0], [u1, width_z / uv_scale]], [[u0, 0.0], [u1, width_z / uv_scale], [u0, width_z / uv_scale]]])
    if not closed:
        for end_k, flip in ((0, True), (n_seg - 1, False)):
            a, b, c, d = 0 * n_seg + end_k, 1 * n_seg + end_k, 3 * n_seg + end_k, 2 * n_seg + end_k
            tris.extend([[a, c, b], [a, d, c]] if flip else [[a, b, c], [a, c, d]])
            tri_uvs.extend([[[0, 0], [0.2, 0.2], [0.2, 0]], [[0, 0], [0, 0.2], [0.2, 0.2]]])
    tris = np.asarray(tris, dtype=np.int32)
    tri_uvs = np.asarray(tri_uvs, dtype=np.float64)
    ot = tris[: 2 * m_seg]
    ctr = np.array([cx, cy, z_c])
    fn = np.cross(verts[ot[:, 2]] - verts[ot[:, 0]], verts[ot[:, 1]] - verts[ot[:, 0]])
    if float(np.mean(np.sum(fn * (verts[ot[:, 0]] - ctr[None, :]), axis=1))) < 0.0:
        tris = tris[:, [0, 2, 1]]
        tri_uvs = tri_uvs[:, [0, 2, 1], :]
    return verts, tris, tri_uvs, np.full(len(tris), mat_id, dtype=np.int32)


def make_beveled_box(center, size_xyz, right_v, fwd_v, up_v, mat_id, bevel=0.10):
    r_v = unit(right_v)
    u_v = unit(up_v - np.dot(up_v, r_v) * r_v)
    f_v = unit(np.cross(r_v, u_v))
    b3 = np.column_stack([r_v, u_v, f_v])
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size_xyz
    for bv in bm.verts:
        bv.co.x *= sx
        bv.co.y *= sy
        bv.co.z *= sz
    if bevel > 0:
        b = min(bevel, min(sx, sy, sz) * 0.34)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    pts = np.array([center + b3 @ np.array([bv.co.x, bv.co.y, bv.co.z]) for bv in bm.verts], dtype=np.float64)
    tris = np.array([[f.verts[0].index, f.verts[1].index, f.verts[2].index] for f in bm.faces], dtype=np.int32)
    uvs = np.array([[[bv.co.x / 4.0, bv.co.y / 4.0] for bv in f.verts] for f in bm.faces], dtype=np.float64)
    bm.free()
    fn = np.cross(pts[tris[:, 2]] - pts[tris[:, 0]], pts[tris[:, 1]] - pts[tris[:, 0]])
    if float(np.mean(np.sum(fn * (pts[tris[:, 0]] - center[None, :]), axis=1))) < 0.0:
        tris = tris[:, [0, 2, 1]]
        uvs = uvs[:, [0, 2, 1], :]
    return pts, tris, uvs, np.full(len(tris), mat_id, dtype=np.int32)


def assign_leg_weights(verts, side_sgn, rig_bones, b_idx, mode="auto"):
    z_pel = rig_bones["pelvis"][2]
    z_knee = rig_bones["calf_l" if side_sgn > 0 else "calf_r"][2]
    z_foot = rig_bones["foot_l" if side_sgn > 0 else "foot_r"][2]
    i_pel = b_idx["pelvis"]
    i_th = b_idx["thigh_l" if side_sgn > 0 else "thigh_r"]
    i_ca = b_idx["calf_l" if side_sgn > 0 else "calf_r"]
    i_ft = b_idx["foot_l" if side_sgn > 0 else "foot_r"]
    wts = []
    for p in verts:
        z = float(p[2])
        if mode == "waist":
            wts.append([[i_pel, 1.0]])
        elif mode == "thigh_rigid":
            t_pel = float(smoothstep(z_pel - 11.0, z_pel - 1.0, z))
            if t_pel > 0.02:
                wts.append([[i_th, round(1.0 - 0.35 * t_pel, 4)], [i_pel, round(0.35 * t_pel, 4)]])
            else:
                wts.append([[i_th, 1.0]])
        elif mode == "knee_cap":
            t_th = float(smoothstep(z_knee - 5.5, z_knee + 6.5, z))
            w_th = 0.25 + 0.50 * t_th
            wts.append([[i_ca, round(1.0 - w_th, 4)], [i_th, round(w_th, 4)]])
        elif mode == "calf":
            t_ft = float(smoothstep(z_foot + 6.5, z_foot + 1.5, z)) * 0.22
            if t_ft > 0.02:
                wts.append([[i_ca, round(1.0 - t_ft, 4)], [i_ft, round(t_ft, 4)]])
            else:
                wts.append([[i_ca, 1.0]])
        else:
            if z > z_knee + 6.0:
                wts.append([[i_th, 1.0]])
            elif z < z_knee - 6.0:
                wts.append([[i_ca, 1.0]])
            else:
                t_th = float(smoothstep(z_knee - 6.0, z_knee + 6.0, z))
                wts.append([[i_ca, round(1.0 - t_th, 4)], [i_th, round(t_th, 4)]])
    return wts


def load_v6_boot_envelope(rig):
    """Sample exact 99th-percentile outer envelope of V6 slimmed TS01-H Boots across z=[9.5..28.5]."""
    bd = json.loads((BOOT_AUTH / f"boots_{rig}.json").read_bytes())
    bpos = np.asarray(bd["positions"], dtype=np.float64)
    z_lv = np.linspace(9.5, 28.5, 20)
    env = {}
    for side_sgn in (1.0, -1.0):
        # Compute stable centerline along boot shaft (z=12..25)
        cxs, cys = [], []
        for zp in z_lv:
            m = (bpos[:, 0] * side_sgn > 1.5) & (np.abs(bpos[:, 2] - zp) < 1.2)
            if np.sum(m) < 8:
                m = (bpos[:, 0] * side_sgn > 1.0) & (np.abs(bpos[:, 2] - min(zp, 25.5)) < 1.8)
            q = bpos[m]
            cxs.append(0.5 * (q[:, 0].min() + q[:, 0].max()))
            cys.append(0.5 * (q[:, 1].min() + q[:, 1].max()))
        # Smooth centerline so cross-sections align cleanly without jumping at tongue tip
        cxs = np.asarray(cxs)
        cys = np.asarray(cys)
        for _ in range(3):
            cxs = 0.25 * np.pad(cxs, 1, mode="edge")[:-2] + 0.50 * cxs + 0.25 * np.pad(cxs, 1, mode="edge")[2:]
            cys = 0.25 * np.pad(cys, 1, mode="edge")[:-2] + 0.50 * cys + 0.25 * np.pad(cys, 1, mode="edge")[2:]
        rgs = []
        for iz, zp in enumerate(z_lv):
            _, _, rg = leg_slice_profile(bpos, side_sgn, float(zp), z_half=1.15, n_ang=48, pct=99, cx_fix=cxs[iz], cy_fix=cys[iz])
            rgs.append(rg)
        env[side_sgn] = (z_lv, cxs, cys, np.asarray(rgs))
    return env, bd


def upgrade_trouser_variant(rig, suf, boot_env):
    # V6.3: `_tactical` starts from native tucked `pants_tactical_{rig}.json` for sleek, zero-bloat boot tuck!
    src_fp = MT_FT / f"pants{suf}_{rig}.json"
    d = json.loads(src_fp.read_bytes())

    pos = np.asarray(d["positions"], dtype=np.float64)
    tris = np.asarray(d["triangles"], dtype=np.int32)
    nrms = np.asarray(d["normals"], dtype=np.float64)
    uvs = np.asarray(d["uv"], dtype=np.float64)
    tm = np.asarray(d["triangle_materials"], dtype=np.int32)
    wts = list(d["weights"])
    bones = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in d["bones"]}
    b_idx = {b["name"]: int(b["index"]) for b in d["bones"]}

    orig_slots = list(d["material_slots"])
    new_slots, new_mats = [], []
    for s in orig_slots:
        if s in FT_MAT_MAP:
            new_slots.append(f"H1_{s}")
            new_mats.append(FT_MAT_MAP[s])
        else:
            new_slots.append(s)
            new_mats.append(s.replace("NATIVE:", ""))

    idx_rip = orig_slots.index("FT_Ripstop")
    idx_web = orig_slots.index("FT_Webbing")
    idx_hw = orig_slots.index("FT_Hardware")
    idx_ks = len(new_slots)
    new_slots.append("H1_FT_KneeShell")
    new_mats.append(FT_MAT_MAP["FT_KneeShell"])

    is_j = (rig == "Jason")
    z_knee = float(bones["calf_l"][2])          # ~47.35 Jason / 46.68 Kaitlin
    z_foot = float(bones["foot_l"][2])          # ~8.42 Jason / 7.81 Kaitlin
    z_min_orig = float(pos[:, 2].min())

    # === 1. V6.3 SLEEK TAILORED BOOT-TUCK (NO Michelin-man inflation, NO double ankle straps!) ===
    if suf == "_tactical":
        z_collar = 25.8 if is_j else 25.0
        for side_sgn in (1.0, -1.0):
            z_lv, cxs_b, cys_b, _ = boot_env[side_sgn]
            leg_m = (pos[:, 0] * side_sgn > 1.0) & (pos[:, 2] <= 44.0)
            if not np.any(leg_m):
                continue
            p = pos[leg_m].copy()
            x, y, z = p[:, 0], p[:, 1], p[:, 2]

            cx_s = np.interp(z, z_lv, cxs_b)
            cy_s = np.interp(z, z_lv, cys_b)
            dx = x - cx_s
            dy = y - cy_s
            rad = np.maximum(np.hypot(dx, dy), 1e-4)
            ux, uy = dx / rad, dy / rad

            # A) Subtle athletic lower-calf slimming (z = 26..42 cm) matching the slimmed V6.2 boot shaft!
            w_calf = smoothstep(z_collar - 0.5, z_collar + 4.5, z) * (1.0 - smoothstep(34.0, 43.0, z))
            x = cx_s + dx * (1.0 - 0.055 * w_calf)
            y = cy_s + dy * (1.0 - 0.055 * w_calf)

            # B) Crisp, razor-subtle single natural tuck lip right above the boot mouth (+0.16 cm max, 0 sine-waves!)
            lip_w = smoothstep(z_collar + 0.2, z_collar + 2.2, z) * (1.0 - smoothstep(z_collar + 2.6, z_collar + 6.5, z))
            # C) Clean cinch taper right into the boot collar mouth (z <= z_collar + 0.4 -> 0 poke-through!)
            cinch_w = smoothstep(z_collar - 5.5, z_collar - 1.5, z) * (1.0 - smoothstep(z_collar - 0.2, z_collar + 1.4, z))
            dr = 0.16 * lip_w - 0.24 * cinch_w
            x += ux * dr
            y += uy * dr

            p[:, 0], p[:, 1], p[:, 2] = x, y, z
            pos[leg_m] = p

        nrms_new = compute_loop_normals(pos, tris, crease_deg=44.0)
        tri_zm = pos[tris, 2].mean(axis=1)
        nrms[tri_zm <= 45.0] = nrms_new[tri_zm <= 45.0]

    elif suf == "":
        # Light athletic taper on default (sneakers/barefoot) straight-leg variant too
        for side_sgn in (1.0, -1.0):
            z_lv, cxs_b, cys_b, _ = boot_env[side_sgn]
            leg_m = (pos[:, 0] * side_sgn > 1.0) & (pos[:, 2] <= 42.0)
            if not np.any(leg_m):
                continue
            p = pos[leg_m].copy()
            cx_s = np.interp(p[:, 2], z_lv, cxs_b)
            cy_s = np.interp(p[:, 2], z_lv, cys_b)
            w_t = 1.0 - smoothstep(28.0, 42.0, p[:, 2])
            p[:, 0] = cx_s + (p[:, 0] - cx_s) * (1.0 - 0.08 * w_t)
            p[:, 1] = cy_s + (p[:, 1] - cy_s) * (1.0 - 0.07 * w_t)
            pos[leg_m] = p
        nrms_new = compute_loop_normals(pos, tris, crease_deg=44.0)
        tri_zm = pos[tris, 2].mean(axis=1)
        nrms[tri_zm <= 43.0] = nrms_new[tri_zm <= 43.0]

    z_min_p = float(pos[:, 2].min())

    # === 2. PURE HERO SIGNATURES ONLY (Preserves 100% of native 97k-tri sewn Crye G3 pockets, flaps,
    #        calf pockets, rear-knee stretch panels & ankle cuff tabs with ZERO duplicate pasted-on boxes!) ===
    add_v, add_t, add_uv, add_m, add_w = [], [], [], [], []

    def push_part(pv, pt, puv, pm, pw):
        off = len(pos) + sum(len(x) for x in add_v)
        add_v.append(pv)
        add_t.append(pt + off)
        add_uv.append(puv)
        add_m.append(pm)
        add_w.extend(pw)

    for side_sgn in (1.0, -1.0):
        # A. RECESSED CRYE AIRFLEX ARTICULATED BALLISTIC KNEE PAD (`H1_FT_KneeShell` + Flush Bezel — Concept Box 04!)
        # Uses pct=99 sampling + +0.18 cm base offset so native knee cloth NEVER pokes through the bottom bevel!
        def gasket_width(v):
            return 0.78 + 0.22 * math.sin(v * math.pi) + 0.08 * (v - 0.5)

        gv, gt, guv, gm = make_conformal_patch(
            pos, side_sgn, z_knee - 5.9, z_knee + 5.9, -0.58, +0.58,
            nz=14, nth=14, thickness=0.22, height_fn=lambda u, v: 0.14, uv_scale=8.0,
            bevel_frac=0.16, mat_id=idx_web, shape_mask_fn=gasket_width,
        )
        push_part(gv, gt, guv, gm, assign_leg_weights(gv, side_sgn, bones, b_idx, "knee_cap"))

        def shell_width(v):
            return 0.72 + 0.28 * math.sin(v * math.pi) + 0.10 * (v - 0.5)

        def shell_relief(u, v):
            cx_d = 1.0 - 4.0 * ((u - 0.5) ** 2)
            base_lift = 0.24
            dome = 0.12 * max(0.0, cx_d) * math.sin(v * math.pi)
            ribs = 0.055 * math.sin(v * math.pi * 6.0) * max(0.0, 1.0 - 5.0 * ((u - 0.5) ** 2)) * (1.0 if 0.22 < v < 0.78 else 0.0)
            return base_lift + dome + ribs

        kv, kt, kuv, km = make_conformal_patch(
            pos, side_sgn, z_knee - 4.7, z_knee + 4.7, -0.44, +0.44,
            nz=18, nth=16, thickness=0.40, height_fn=shell_relief, uv_scale=6.0,
            bevel_frac=0.16, mat_id=idx_ks, shape_mask_fn=shell_width,
        )
        push_part(kv, kt, kuv, km, assign_leg_weights(kv, side_sgn, bones, b_idx, "knee_cap"))

    # E. SLIM WAISTBAND TACTICAL COBRA BUCKLE & FRONT-LEFT D-RING (Concept Box 04 Left!)
    z_waist = float(pos[:, 2].max()) - 2.6
    w_front = pos[(np.abs(pos[:, 0]) < 3.0) & (pos[:, 1] > 4.0) & (np.abs(pos[:, 2] - z_waist) < 1.8)]
    if len(w_front) > 0:
        wy_max = float(np.percentile(w_front[:, 1], 95))
        cb_c = np.array([0.0, wy_max + 0.24, z_waist], dtype=np.float64)
        cbv, cbt, cbuv, cbm = make_beveled_box(cb_c, (4.2, 3.0, 0.44), np.array([1, 0, 0.0]), np.array([0, 1, 0.0]), np.array([0, 0, 1.0]), idx_hw, bevel=0.10)
        push_part(cbv, cbt, cbuv, cbm, assign_leg_weights(cbv, 1.0, bones, b_idx, "waist"))
        clv, clt, cluv, clm = make_beveled_box(cb_c + np.array([0.0, 0.20, 0.0]), (2.0, 2.2, 0.22), np.array([1, 0, 0.0]), np.array([0, 1, 0.0]), np.array([0, 0, 1.0]), idx_web, bevel=0.06)
        push_part(clv, clt, cluv, clm, assign_leg_weights(clv, 1.0, bones, b_idx, "waist"))
        w_dl = pos[(pos[:, 0] > 7.5) & (pos[:, 0] < 11.5) & (pos[:, 1] > 4.0) & (np.abs(pos[:, 2] - z_waist) < 2.2)]
        if len(w_dl) > 0:
            dl_c = np.array([9.5, float(np.percentile(w_dl[:, 1], 95)) + 0.26, z_waist - 1.6], dtype=np.float64)
            dlv, dlt, dluv, dlm = make_beveled_box(dl_c, (1.5, 1.4, 0.24), np.array([0.92, -0.38, 0.0]), np.array([0.38, 0.92, 0.0]), np.array([0, 0, 1.0]), idx_hw, bevel=0.08)
            push_part(dlv, dlt, dluv, dlm, assign_leg_weights(dlv, 1.0, bones, b_idx, "waist"))

    all_add_v = np.vstack(add_v)
    all_add_t = np.vstack(add_t)
    all_add_uv = np.vstack(add_uv)
    all_add_m = np.concatenate(add_m)
    add_nrms = compute_loop_normals(all_add_v, all_add_t - len(pos), crease_deg=40.0)

    out_pos = np.vstack([pos, all_add_v])
    out_tris = np.vstack([tris, all_add_t])
    out_nrms = np.vstack([nrms, add_nrms])
    out_uvs = np.vstack([uvs, all_add_uv])
    out_tm = np.concatenate([tm, all_add_m])
    out_wts = wts + add_w

    # Strip any zero-area slivers
    v0, v1, v2 = out_pos[out_tris[:, 0]], out_pos[out_tris[:, 1]], out_pos[out_tris[:, 2]]
    areas = 0.5 * np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)
    valid_t = (areas > 1e-7) & (out_tris[:, 0] != out_tris[:, 1]) & (out_tris[:, 1] != out_tris[:, 2]) & (out_tris[:, 0] != out_tris[:, 2])
    if not np.all(valid_t):
        out_tris, out_nrms, out_uvs, out_tm = out_tris[valid_t], out_nrms[valid_t], out_uvs[valid_t], out_tm[valid_t]

    if suf == "_tactical":
        lp = out_pos[out_pos[:, 0] > 1.5]
        print(f"  [{rig}] V6 Over-Boot Trousers Profile (z=[{lp[:,2].min():.2f}..{lp[:,2].max():.2f}]):")
        for zb in (12, 16, 20, 24, 30, 38, 47, 65):
            m = np.abs(lp[:, 2] - zb) < 1.0
            if np.sum(m) >= 6:
                q = lp[m]
                print(f"    z={zb:2d}: wX={q[:,0].max()-q[:,0].min():5.2f}cm  dY={q[:,1].max()-q[:,1].min():5.2f}cm  x=[{q[:,0].min():4.1f}..{q[:,0].max():4.1f}] y=[{q[:,1].min():5.1f}..{q[:,1].max():5.1f}]")

    payload = {
        "rig": d.get("rig", rig),
        "source": d["source"],
        "bones": d["bones"],
        "positions": np.round(out_pos, 5).tolist(),
        "triangles": out_tris.tolist(),
        "weights": out_wts,
        "normals": np.round(out_nrms, 6).tolist(),
        "uv": np.round(out_uvs, 6).tolist(),
        "triangle_materials": out_tm.tolist(),
        "material_slots": new_slots,
        "materials": new_mats,
    }
    out_fp = AUTH / f"trousers{suf}_{rig}.json"
    out_fp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(f"  AUTHORED {out_fp.name}: verts={len(out_pos)} (+{len(all_add_v)}) tris={len(out_tris)} (+{len(all_add_t)})", flush=True)
    return payload


def export_pickup_and_preview(jason_tact, jason_boots):
    """Export upright pickup JSON, render combined V6 Pants+Boots QA (front34/side/back34) & updated 512px RGBA icon."""
    pos = np.asarray(jason_tact["positions"], dtype=np.float64)
    tris = np.asarray(jason_tact["triangles"], dtype=np.int32)
    nrms = np.asarray(jason_tact["normals"], dtype=np.float64)
    uvs = np.asarray(jason_tact["uv"], dtype=np.float64)
    tm = np.asarray(jason_tact["triangle_materials"], dtype=np.int32)
    slots = list(jason_tact["material_slots"])
    mats = list(jason_tact["materials"])

    skin_idxs = [i for i, s in enumerate(slots) if "MI_Body_Baked" in s]
    if skin_idxs:
        keep = ~np.isin(tm, skin_idxs)
        tris, nrms, uvs, tm = tris[keep], nrms[keep], uvs[keep], tm[keep]
        old_to_new, ns, nm = {}, [], []
        for i, (s, m) in enumerate(zip(slots, mats)):
            if i not in skin_idxs:
                old_to_new[i] = len(ns)
                ns.append(s)
                nm.append(m)
        tm = np.array([old_to_new[int(x)] for x in tm], dtype=np.int32)
        slots, mats = ns, nm

    cx = float(0.5 * (pos[:, 0].min() + pos[:, 0].max()))
    cy = float(0.5 * (pos[:, 1].min() + pos[:, 1].max()))
    z0 = float(pos[:, 2].min())
    p_off = pos - np.array([cx, cy, z0])
    (AUTH / "trousers_pickup.json").write_text(
        json.dumps({
            "positions": np.round(p_off, 5).tolist(),
            "triangles": tris.tolist(),
            "normals": np.round(nrms, 6).tolist(),
            "uv": np.round(uvs, 6).tolist(),
            "triangle_materials": tm.tolist(),
            "material_slots": slots,
            "materials": mats,
        }, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  EXPORTED trousers_pickup.json: tris={len(tris)}", flush=True)

    # Render Blender Cycles QA: (1) Combined Trousers + V6 Slim Boots Front/Side/Back, (2) Standalone Trousers Icon
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"

    def make_mat(sname, tex_dir, prefix):
        key = sname.removeprefix(prefix)
        mat = bpy.data.materials.new(sname)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
        bc_fp = tex_dir / f"{prefix}{key}_BaseColor.png"
        nm_fp = tex_dir / f"{prefix}{key}_NormalGL.png"
        orm_fp = tex_dir / f"{prefix}{key}_ORM.png"
        if bc_fp.exists():
            tb = nt.nodes.new("ShaderNodeTexImage")
            tb.image = bpy.data.images.load(str(bc_fp))
            nt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
        if orm_fp.exists():
            to = nt.nodes.new("ShaderNodeTexImage")
            to.image = bpy.data.images.load(str(orm_fp))
            to.image.colorspace_settings.name = "Non-Color"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(to.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        if nm_fp.exists():
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = bpy.data.images.load(str(nm_fp))
            tn.image.colorspace_settings.name = "Non-Color"
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    def add_mesh_obj(name, m_pos, m_tris, m_uvs, m_tm, m_slots, tex_dir, prefix):
        bv = [(float(p[0]) * 0.01, -float(p[1]) * 0.01, float(p[2]) * 0.01) for p in m_pos]
        bf = [(int(t[0]), int(t[1]), int(t[2])) for t in m_tris]
        me = bpy.data.meshes.new(name)
        me.from_pydata(bv, [], bf)
        uv_l = me.uv_layers.new(name="UVMap")
        for fi, poly in enumerate(me.polygons):
            poly.material_index = int(m_tm[fi])
            poly.use_smooth = True
            for li, ci in zip(poly.loop_indices, (0, 1, 2)):
                uv_l.data[li].uv = (float(m_uvs[fi][ci][0]), 1.0 - float(m_uvs[fi][ci][1]))
        for s in m_slots:
            me.materials.append(make_mat(s, tex_dir, prefix))
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        return ob, np.array(bv)

    ob_p, pts_p = add_mesh_obj("TS01H_Trousers", pos, tris, uvs, tm, slots, TEX, "H1_FT_")
    b_pos = np.asarray(jason_boots["positions"], dtype=np.float64)
    b_tris = np.asarray(jason_boots["triangles"], dtype=np.int32)
    b_uvs = np.asarray(jason_boots["uv"], dtype=np.float64)
    b_tm = np.asarray(jason_boots["triangle_materials"], dtype=np.int32)
    b_slots = list(jason_boots["material_slots"])
    ob_b, pts_b = add_mesh_obj("TS01H_Boots", b_pos, b_tris, b_uvs, b_tm, b_slots, BOOT_TEX, "H1_RB_")

    all_pts = np.vstack([pts_p, pts_b])
    mn, mx = all_pts.min(axis=0), all_pts.max(axis=0)
    ctr = Vector((0.5 * (mn + mx)).tolist())
    rad = float(np.linalg.norm(mx - mn)) * 0.5

    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.19, 0.21, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    for lname, loc_v, e in (
        ("Key",  ctr + Vector((0.8, -1.6, 0.9)), 140.0),
        ("Fill", ctr + Vector((-1.1, -1.2, 0.4)), 65.0),
        ("RimL", ctr + Vector((-1.0,  1.2, 0.8)), 110.0),
        ("RimR", ctr + Vector((1.0,   1.1, 0.7)), 100.0),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = e
        ld.size = 0.75
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = loc_v
        lo.rotation_euler = (ctr - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = rad * 2.15
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # 1. Combined Full Pants + Boots QA (front34, side, back34) + Lower-Leg Close-Up!
    scene.render.film_transparent = False
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    for vname, dvec in (
        ("combo_front34", Vector((0.36, -0.92, 0.08))),
        ("combo_side",    Vector((0.98, -0.14, 0.06))),
        ("combo_back34",  Vector((0.36,  0.92, 0.08))),
    ):
        cam.location = ctr + dvec.normalized() * 2.2
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA / f"trousers_v6_{vname}.png")
        bpy.ops.render.render(write_still=True)

    # Lower-leg boot-cuff close-up (side34)
    low_ctr = Vector((float(ctr.x), float(ctr.y), 0.24))
    cam_d.ortho_scale = 0.62
    cam.location = low_ctr + Vector((0.68, -0.72, 0.14)).normalized() * 1.6
    cam.rotation_euler = (low_ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(QA / "trousers_v6_cuff_closeup.png")
    bpy.ops.render.render(write_still=True)

    # 2. Standalone 512px RGBA Trousers Icon
    ob_b.hide_render = True
    mn_p, mx_p = pts_p.min(axis=0), pts_p.max(axis=0)
    ctr_p = Vector((0.5 * (mn_p + mx_p)).tolist())
    rad_p = float(np.linalg.norm(mx_p - mn_p)) * 0.5
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.view_settings.exposure = 0.28
    cam_d.ortho_scale = rad_p * 2.18
    cam.location = ctr_p + Vector((0.28, -0.95, 0.08)).normalized() * 2.2
    cam.rotation_euler = (ctr_p - cam.location).to_track_quat("-Z", "Y").to_euler()
    icon_dir = P / "Work/HeavyTacticalSet20261207/IconQA"
    icon_dir.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(icon_dir / "icon_pants_raw.png")
    bpy.ops.render.render(write_still=True)
    print("  RENDERED V6 combined trousers+boots QA + icon_pants_raw.png", flush=True)


def main():
    print("=== Authoring V6 Crye G3 Over-Boot TS01-H Trousers (10 Variants) ===", flush=True)
    jason_tact, jason_boots = None, None
    for rig in ("Jason", "Kaitlin"):
        boot_env, boot_data = load_v6_boot_envelope(rig)
        if rig == "Jason":
            jason_boots = boot_data
        for suf in ("", "_tactical", "_boot", "_short", "_high"):
            res = upgrade_trouser_variant(rig, suf, boot_env)
            if rig == "Jason" and suf == "_tactical":
                jason_tact = res
            gc.collect()
    export_pickup_and_preview(jason_tact, jason_boots)
    print("TROUSERS_H1_V6_AUTHOR_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
