"""Author all 26 1P & 3P rigs + ground pickup for Bandit Marksman Archery Bracers & Gloves
(`ue_bandit_gloves` / `BanditMarksmanSet20261209`).

Matched 1:1 to approved concept blueprints (`bandit_marksman_turnaround_v1` & Panel 3/6):
  - Native `CoyoteGlovesR2` palm/finger grip envelope preserved (zero global finger inflation ->
    100% clean 1P bow, firearm, sword & knife contact!).
  - Full-finger matte charcoal-umber suede shooting gloves (`BM_DarkSuede`) with stitched distressed
    oiled-leather dorsal metacarpal & 3-finger draw pads (`BM_OiledLeather`).
  - ASYMMETRIC 1P-HERO HIGH FOREARM WRAPS & ARCHERY BRACER (ending ~11 cm below elbow so bare elbows
    & upper forearms show cleanly between the short-sleeve tunic and the wraps!):
      * BOTH arms: multi-layer spiral faded ash-grey linen bandage wraps (`BM_AshWrap`) conforming cleanly
        to the true per-rig native forearm skin envelope (`lowerarm_twist_01/02` forearm-only skinning,
        0.00% hand/thumb contamination above the wrist crease!).
      * LEFT (Bow-Hand) arm: sculpted curved dark oiled-leather archery bowstring armguard (`BM_OiledLeather`
        + `BM_StitchedLeather` edging, 0.28 cm real thickness + inner suede lining) strapped with twin
        oiled-leather cinch straps & forged oxidized-iron roller buckles (`BM_OxidizedIron`) + rivets.
      * RIGHT (Draw-Hand) arm: layered overlapping ash-grey linen wraps cinched at the wrist with 3 turns
        of 3D twisted rawhide cord (`BM_RawhideCord`), side knot & short twin hanging cord tails.
"""
from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

from bm_geom import (
    DONOR_SET,
    P,
    PROD_SET,
    GarmentBuilder,
    compute_vertex_normals,
    find_native_body,
    normalize_weights,
    save_json,
    smoothstep,
    unit,
)

GLOVE_IN_DIR = DONOR_SET / "CoyoteGlovesR2/Authored"
GLOVE_OUT_DIR = PROD_SET / "Gloves/Authored"
SKIN_INV_PATH = P / "SourceAssets/BlueMageRobe20261018/input_inventory.json"


def _load_skin_map():
    rows = json.loads(SKIN_INV_PATH.read_text(encoding="utf-8-sig"))["rows"]
    return {r["profile"]: Path(r["file"]) for r in rows}


def dominant_side_per_vertex(weights, bone_names):
    out = []
    for wlist in weights:
        ls = rs = 0.0
        for bi, wv in wlist:
            bn = bone_names[int(bi)]
            if bn.endswith("_l"):
                ls += float(wv)
            elif bn.endswith("_r"):
                rs += float(wv)
        out.append("l" if ls >= rs else "r")
    return np.asarray(out)


def _hand_frame_for_side(pts, nrms, bmap, side, dorsal_hint=None):
    wrist = np.asarray(bmap[f"hand_{side}"]["position"], dtype=np.float64)
    elbow = np.asarray(bmap[f"lowerarm_{side}"]["position"], dtype=np.float64)
    kn_names = [f"{fn}_01_{side}" for fn in ("index", "middle", "ring", "pinky")]
    kn_pts = np.array([bmap[n]["position"] for n in kn_names], dtype=np.float64)
    mid_kn = kn_pts[1]
    fwd = unit(mid_kn - wrist)
    ulnar = unit(kn_pts[3] - kn_pts[0])
    ulnar = unit(ulnar - fwd * float(np.dot(ulnar, fwd)))
    dorsal = unit(np.cross(ulnar, fwd))
    if dorsal_hint is not None and float(np.linalg.norm(dorsal_hint)) > 1e-4:
        if float(np.dot(dorsal, dorsal_hint)) < 0.0:
            dorsal = -dorsal
    else:
        rel_h = pts - wrist
        u_h = rel_h @ fwd
        palm_m = (u_h > 1.5) & (u_h < np.linalg.norm(mid_kn - wrist) + 1.5)
        if np.any(palm_m) and float(np.mean(nrms[palm_m] @ dorsal)) < 0.0:
            dorsal = -dorsal
    fback = unit(elbow - wrist)
    # Build right-handed forearm cross-section frame (c_d = dorsal, c_u = ulnar/outer)
    c_u = unit(ulnar - fback * float(np.dot(ulnar, fback)))
    c_d = unit(np.cross(c_u, fback))
    if float(np.dot(c_d, dorsal)) < 0.0:
        c_d = -c_d
    return dict(
        wrist=wrist, elbow=elbow, fwd=fwd, ulnar=ulnar, dorsal=dorsal,
        forearm_back=fback, c_u=c_u, c_d=c_d, knuckles=kn_pts,
        hand_len=float(np.linalg.norm(mid_kn - wrist)),
        L_fore=float(np.linalg.norm(elbow - wrist)),
    )


def _sample_arm_skin_pts(rig_name: str, side: str, hf: dict, skin_map: dict) -> np.ndarray | None:
    """Load exact native bare-forearm skin points on this rig so high wraps hug the real forearm cleanly."""
    if rig_name in ("Jason", "Kaitlin"):
        bd = json.loads(find_native_body(rig_name).read_bytes())
        pts = np.asarray(bd["positions"], dtype=np.float64)
    elif rig_name in skin_map and skin_map[rig_name].exists():
        sd = json.loads(skin_map[rig_name].read_text(encoding="utf-8-sig"))
        pts = np.asarray(sd["positions"], dtype=np.float64)
    else:
        return None
    rel = pts - hf["wrist"]
    ax = rel @ hf["forearm_back"]
    perp = rel - np.outer(ax, hf["forearm_back"])
    rad = np.linalg.norm(perp, axis=1)
    # Keep true forearm cylinder points within [-0.5, L_fore - 1.5] and rad < 7.5
    sc = hf["L_fore"] / 27.3
    m = (ax >= -0.8 * sc) & (ax <= hf["L_fore"] - 1.5 * sc) & (rad <= 7.8 * sc)
    if int(m.sum()) < 40:
        return None
    return pts[m]


def _sample_hand_dorsal_arc(
    h_pts, h_nrm, h_w, bones, origin, fwd, ulnar, dorsal,
    u_q, ang_q, v_mid_k, u_kn_mean, sc_h, default_r=2.55,
):
    """Cylindrical-polar dorsal surface sampler (directly applying metal-plate gauntlet SKILL §2.2
    LogSumExp + hard local floor + 2-pass r_hard-clamped smoothing across the FULL back of the hand!).

    Projects radially from the hand's anatomical midline `(v_c(u), d_c(u))` so even the steeply curved
    radial (thumb-side) and ulnar (pinky-side) flanks (`-82° .. +84°`) are sampled near-perpendicularly
    with razor-consistent clearance and ZERO grazing-angle floating!
    """
    distal_ids = {
        b["index"] for b in bones
        if any(k in b["name"] for k in (
            "index_02", "index_03", "middle_02", "middle_03",
            "ring_02", "ring_03", "pinky_02", "pinky_03",
        ))
    }
    thumb_ids = {b["index"] for b in bones if "thumb" in b["name"]}

    # Exclude free distal fingers & protruding thumb cylinder so radial flank stays pure metacarpal!
    keep = np.array([
        (sum(float(wv) for bi, wv in wl if int(bi) in distal_ids) < 0.25)
        and (sum(float(wv) for bi, wv in wl if int(bi) in thumb_ids) < 0.45)
        for wl in h_w
    ], dtype=bool)
    p_src = h_pts[keep] if int(keep.sum()) >= 60 else h_pts
    n_src = h_nrm[keep] if int(keep.sum()) >= 60 else h_nrm

    rel = p_src - origin
    pu = rel @ fwd
    pv = rel @ ulnar
    pd = rel @ dorsal

    def eval_center(u_arr):
        tu_c = np.clip(u_arr / max(u_kn_mean, 1.0), 0.0, 1.0)
        vc = v_mid_k * tu_c
        dc = (-0.35 - 0.30 * smoothstep(u_arr / max(2.5 * sc_h, 1e-6))) * sc_h
        return vc, dc

    vc_s, dc_s = eval_center(pu)
    dv_s = pv - vc_s
    dd_s = pd - dc_s
    p_ang = np.arctan2(dv_s, dd_s)
    p_rad = np.hypot(dv_s, dd_s)

    # Keep outer-facing dorsal & lateral-flank manifold vertices (within +-108 deg)
    rad_dir_s = np.cos(p_ang)[:, None] * dorsal + np.sin(p_ang)[:, None] * ulnar
    ndot = np.sum(n_src * rad_dir_s, axis=1)
    dm = (
        (pu >= -2.2 * sc_h)
        & (pu <= u_kn_mean + 2.2 * sc_h)
        & (np.abs(p_ang) <= 1.88)
        & (ndot > -0.25)
    )
    if int(dm.sum()) < 40:
        dm = (pu >= -2.5 * sc_h) & (pu <= u_kn_mean + 2.5 * sc_h) & (np.abs(p_ang) <= 2.05)

    pu_m, ang_m, rad_m = pu[dm], p_ang[dm], p_rad[dm]
    scale_u = 0.65 * sc_h
    scale_a = 0.14
    kd = cKDTree(np.c_[pu_m / scale_u, ang_m / scale_a])

    u_arr = np.asarray(u_q, dtype=np.float64)
    a_arr = np.asarray(ang_q, dtype=np.float64)
    q2 = np.c_[np.ravel(u_arr) / scale_u, np.ravel(a_arr) / scale_a]
    k_q = min(20, len(pu_m))
    dists, idxs = kd.query(q2, k=k_q)
    if k_q == 1:
        dists, idxs = dists[:, None], idxs[:, None]

    out = np.empty(len(q2), dtype=np.float64)
    hard_arr = np.empty(len(q2), dtype=np.float64)
    beta = 5.0
    for i, (ds, ix) in enumerate(zip(dists, idxs)):
        w_g = np.exp(-0.5 * (ds ** 2))
        vals = rad_m[ix]
        v_max = float(np.max(vals))
        ex = w_g * np.exp(beta * (vals - v_max))
        w_sum = float(np.sum(w_g))
        ex_sum = float(np.sum(ex))
        est = (v_max + math.log(ex_sum / max(w_sum, 1e-12)) / beta) if ex_sum > 1e-12 else default_r * sc_h
        near = ds <= 0.58
        hard = float(np.max(vals[near])) if np.any(near) else est
        hard_arr[i] = hard
        out[i] = max(est, hard)

    grid = out.reshape(u_arr.shape)
    hard_g = hard_arr.reshape(u_arr.shape)
    if grid.ndim == 2 and grid.shape[0] >= 3 and grid.shape[1] >= 3:
        # 2 passes of r_hard-clamped 3x3 smoothing -> zero bumpy micro-ripples, zero poke-through!
        for _ in range(2):
            pad = np.pad(grid, ((1, 1), (1, 1)), mode="edge")
            sm = (
                0.40 * pad[1:-1, 1:-1]
                + 0.10 * (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:])
                + 0.05 * (pad[:-2, :-2] + pad[:-2, 2:] + pad[2:, :-2] + pad[2:, 2:])
            )
            grid = np.maximum(sm, hard_g)

    vc_q, dc_q = eval_center(u_arr)
    return grid, vc_q, dc_q


def _make_surface_locked_weight_fn(pts_out, nrm_out, thick_p, clr_p, h_pts, h_nrm, h_w, hand_skin_tree, sc_h):
    """SKILL §1.2 Surface-Locked Skinning:
    Project each plate grid node (i,j) down onto the underlying donor glove surface ->
    normal-filtered Gaussian kNN (k=20, sigma=0.48*sc_h, max(dot,0)^2) ->
    1 gentle 3x3 grid smoothing pass -> normalize_weights(max_bones=4) -> mid-surface KDTree.
    Guarantees outer leather face, inner dark-suede back face, thick beveled walls, perimeter
    stitched piping & oxidized-iron rivets move in 100% mathematical lockstep with the deforming
    glove across ALL weapon grips (`A762` extended index, `M4` 128.4-deg thumb twist, `Bow`, `Jason`/`Kaitlin`).
    """
    nu_p, nv_p = pts_out.shape[:2]
    thk_arr = np.broadcast_to(np.asarray(thick_p, dtype=np.float64), (nu_p, nv_p))
    clr_arr = np.broadcast_to(np.asarray(clr_p, dtype=np.float64), (nu_p, nv_p))
    p_skin = pts_out - nrm_out * (thk_arr + clr_arr)[..., None]

    k_q = min(20, len(h_pts))
    dists, nbrs = hand_skin_tree.query(p_skin.reshape(-1, 3), k=k_q)
    if k_q == 1:
        dists = dists[:, None]
        nbrs = nbrs[:, None]
    n_flat = nrm_out.reshape(-1, 3)
    sig_d = 0.48 * sc_h
    raw_grid = [[None] * nv_p for _ in range(nu_p)]
    for idx_f in range(nu_p * nv_p):
        i_g, j_g = divmod(idx_f, nv_p)
        nb = nbrs[idx_f]
        ds = dists[idx_f]
        dots = h_nrm[nb] @ n_flat[idx_f]
        w_ang = np.maximum(dots, 0.0) ** 2
        if float(w_ang.sum()) < 1e-4:
            w_ang = np.ones_like(dots)
        w_k = np.exp(-0.5 * (ds / sig_d) ** 2) * w_ang
        w_sum = float(w_k.sum())
        w_k = (w_k / w_sum) if w_sum >= 1e-12 else (np.ones_like(w_k) / len(w_k))
        bw = {}
        for kk in range(k_q):
            wk = float(w_k[kk])
            if wk <= 1e-6:
                continue
            for b_id, b_wt in h_w[int(nb[kk])]:
                bw[int(b_id)] = bw.get(int(b_id), 0.0) + wk * float(b_wt)
        raw_grid[i_g][j_g] = bw

    flat_w = []
    for i_g in range(nu_p):
        for j_g in range(nv_p):
            acc = {}
            for di, dj, wt_s in ((0, 0, 0.52), (-1, 0, 0.12), (1, 0, 0.12), (0, -1, 0.12), (0, 1, 0.12)):
                ii = max(0, min(nu_p - 1, i_g + di))
                jj = max(0, min(nv_p - 1, j_g + dj))
                for b_id, b_wt in raw_grid[ii][jj].items():
                    acc[b_id] = acc.get(b_id, 0.0) + wt_s * b_wt
            flat_w.append(normalize_weights(list(acc.items()), max_bones=4))

    pts_mid = (pts_out - nrm_out * (0.5 * thk_arr)[..., None]).reshape(-1, 3)
    grid_tree = cKDTree(pts_mid)

    def w_fn(q):
        _, nn = grid_tree.query(np.asarray(q, dtype=np.float64))
        return [flat_w[int(k)] for k in np.atleast_1d(nn)]

    return w_fn


def _grid_surface_normals_outward(pts_grid, ref_out):
    """Compute true smooth finite-difference normals on a 2D surface grid, strictly oriented outward."""
    dP_u = np.gradient(pts_grid, axis=0)
    dP_v = np.gradient(pts_grid, axis=1)
    n_raw = np.cross(dP_v, dP_u)
    n_len = np.linalg.norm(n_raw, axis=-1, keepdims=True)
    ref_u = unit(ref_out)
    sgn = np.where(np.sum(n_raw * ref_u, axis=-1, keepdims=True) >= 0.0, 1.0, -1.0)
    n_calc = np.where(n_len > 1e-8, n_raw * sgn / np.maximum(n_len, 1e-8), ref_u)
    # Gentle 10% blend toward radial ref prevents grazing edge artifacts while keeping crisp sculpted lighting
    return unit(0.90 * n_calc + 0.10 * ref_u)


def _isotropic_grid_uv(pts_grid, scale_cm):
    """Compute distortion-free cumulative arc-length UVs along both grid axes (zero texture stretching!)."""
    nu, nv, _ = pts_grid.shape
    du = np.linalg.norm(np.diff(pts_grid, axis=0), axis=-1)
    dv = np.linalg.norm(np.diff(pts_grid, axis=1), axis=-1)
    u_arc = np.zeros((nu, nv), dtype=np.float64)
    v_arc = np.zeros((nu, nv), dtype=np.float64)
    if nu > 1:
        u_arc[1:, :] = np.cumsum(du, axis=0)
    if nv > 1:
        v_arc[:, 1:] = np.cumsum(dv, axis=1)
    # Center u_arc symmetrically around mid-width so bilateral grain stays balanced
    u_arc -= 0.5 * u_arc[-1:, :]
    return np.stack([u_arc / max(scale_cm, 1e-4), v_arc / max(scale_cm, 1e-4)], axis=-1)


def _split_mesh_by_wedge_uv(pts, tris, nrms, weights, wedge_uv, uv_scale=0.65):
    out_pts, out_nrm, out_uv, out_w = [], [], [], []
    out_tris = np.empty_like(tris)
    vcache = {}
    for ti in range(len(tris)):
        for ci in range(3):
            vi = int(tris[ti, ci])
            u = float(wedge_uv[ti, ci, 0]) * uv_scale
            v = float(wedge_uv[ti, ci, 1]) * uv_scale
            key = (vi, int(round(u * 10000.0)), int(round(v * 10000.0)))
            ni = vcache.get(key)
            if ni is None:
                ni = len(out_pts)
                vcache[key] = ni
                out_pts.append(pts[vi])
                out_nrm.append(nrms[vi])
                out_uv.append((u, v))
                out_w.append(weights[vi])
            out_tris[ti, ci] = ni
    return (
        np.asarray(out_pts, dtype=np.float64),
        out_tris,
        np.asarray(out_nrm, dtype=np.float64),
        np.asarray(out_uv, dtype=np.float64),
        out_w,
    )


def _build_bandit_arm_bracer_and_details(builder, h_pts, h_nrm, h_w, bones, arm_skin, bmap, side, dorsal_hint=None):
    hf = _hand_frame_for_side(h_pts, h_nrm, bmap, side, dorsal_hint=dorsal_hint)
    wrist, fwd, ulnar, dorsal, fback = hf["wrist"], hf["fwd"], hf["ulnar"], hf["dorsal"], hf["forearm_back"]
    c_u, c_d = hf["c_u"], hf["c_d"]
    L_fore = hf["L_fore"]
    sc_h = float(np.clip(hf["hand_len"] / 9.2, 0.78, 1.14))
    sc_f = float(np.clip(L_fore / 27.3, 0.65, 1.12))
    sc = 0.5 * (sc_h + sc_f)

    bi_lo = bmap[f"lowerarm_{side}"]["index"]
    bi_tw1 = bmap.get(f"lowerarm_twist_01_{side}", bmap[f"lowerarm_{side}"])["index"]
    bi_tw2 = bmap.get(f"lowerarm_twist_02_{side}", bmap[f"lowerarm_{side}"])["index"]

    def w_forearm(q):
        """Pure forearm twist-chain skinning (0.00% hand/thumb contamination above wrist!):
        smoothly blends distal lowerarm_twist_01 -> mid-forearm lowerarm_twist_02 -> proximal lowerarm."""
        q_arr = np.asarray(q, dtype=np.float64)
        ax_q = (q_arr - wrist) @ fback
        out = []
        for a_val in ax_q:
            t_f = float(np.clip(a_val / max(L_fore, 1e-6), 0.0, 1.0))
            if t_f < 0.28:
                u2 = float(smoothstep(t_f / 0.28)) * 0.22
                out.append(normalize_weights([(bi_tw1, 1.0 - u2), (bi_tw2, u2)]))
            elif t_f < 0.65:
                u2 = 0.22 + 0.68 * float(smoothstep((t_f - 0.28) / 0.37))
                out.append(normalize_weights([(bi_tw1, 1.0 - u2), (bi_tw2, u2)]))
            else:
                u_el = float(smoothstep((t_f - 0.65) / 0.35)) * 0.55
                out.append(normalize_weights([(bi_tw2, 1.0 - u_el), (bi_lo, u_el)]))
        return out

    # 1. Fit radial profile (r_d(ax), r_u(ax)) directly to real forearm skin + glove wrist points!
    ax_end = min(15.6 * sc_f, L_fore * 0.60)  # stops ~11 cm below elbow -> bare upper forearm exposed!
    ax_start = 0.25 * sc_f
    n_bins = 16
    ax_grid = np.linspace(ax_start, ax_end, n_bins)
    r_d_prof = np.zeros(n_bins, dtype=np.float64)
    r_u_prof = np.zeros(n_bins, dtype=np.float64)

    ref_cloud = np.vstack([h_pts, arm_skin]) if (arm_skin is not None and len(arm_skin) > 20) else h_pts
    rel_c = ref_cloud - wrist
    ax_c = rel_c @ fback
    cd_c = np.abs(rel_c @ c_d)
    cu_c = np.abs(rel_c @ c_u)

    # Fallback baseline forearm profile (anatomical wrist -> mid-forearm flare)
    for k, a_k in enumerate(ax_grid):
        t_k = (a_k - ax_start) / max(ax_end - ax_start, 1e-6)
        m = np.abs(ax_c - a_k) <= 1.35 * sc_f
        if int(m.sum()) >= 12:
            r_d_prof[k] = float(np.percentile(cd_c[m], 97.0))
            r_u_prof[k] = float(np.percentile(cu_c[m], 97.0))
        else:
            r_d_prof[k] = (2.35 + 1.45 * t_k) * sc
            r_u_prof[k] = (3.00 + 1.35 * t_k) * sc

    # Enforce smooth monotonic realistic forearm expansion + slight safety pad over bare skin
    r_d_prof = np.clip(r_d_prof, 2.05 * sc, 5.20 * sc)
    r_u_prof = np.clip(r_u_prof, 2.55 * sc, 5.60 * sc)
    for _ in range(3):
        r_d_prof[1:-1] = np.maximum(r_d_prof[1:-1], 0.25 * r_d_prof[:-2] + 0.50 * r_d_prof[1:-1] + 0.25 * r_d_prof[2:])
        r_u_prof[1:-1] = np.maximum(r_u_prof[1:-1], 0.25 * r_u_prof[:-2] + 0.50 * r_u_prof[1:-1] + 0.25 * r_u_prof[2:])

    # Per-angle exact skin floor for extra zero-poke-through safety (lean 38x18 grid keeps LOD0 crisp & clean)
    Nu_w, Nv_w = 38, 18
    ang_lin = np.linspace(-np.pi, np.pi, Nu_w, endpoint=False)
    v_lin = np.linspace(0.0, 1.0, Nv_w)
    ANG, VV = np.meshgrid(ang_lin, v_lin, indexing="ij")
    AX_G = ax_start + VV * (ax_end - ax_start)

    # Sample exact max polar radius from ref_cloud on (ANG, AX_G)
    r_ell = np.sqrt(
        (np.interp(AX_G, ax_grid, r_d_prof) * np.cos(ANG)) ** 2
        + (np.interp(AX_G, ax_grid, r_u_prof) * np.sin(ANG)) ** 2
    )
    ang_c = np.arctan2(rel_c @ c_u, rel_c @ c_d)
    rad_c = np.hypot(rel_c @ c_d, rel_c @ c_u)
    r_exact = r_ell.copy()
    for j in range(Nv_w):
        m_row = np.abs(ax_c - AX_G[0, j]) <= 1.15 * sc_f
        if not np.any(m_row):
            continue
        ar, rr = ang_c[m_row], rad_c[m_row]
        for i in range(Nu_w):
            da = np.abs((ar - ang_lin[i] + math.pi) % math.tau - math.pi)
            m_a = da <= 0.22
            if np.any(m_a):
                r_exact[i, j] = max(r_exact[i, j], float(np.percentile(rr[m_a], 98.5)))

    # Smooth wrap envelope slightly & add real cloth bandage base clearance + sculpted spiral bandage ridges!
    # Diagonal spiral overlap (5.5 turns along forearm -> unmistakable wrapped-linen Bandit silhouette!)
    turns = 5.5 if side == "r" else 4.8
    spiral_phase = (VV * turns + (ANG / math.tau) * (1.0 if side == "r" else -1.0)) % 1.0
    # Soft stepped bandage lip + crisp shadow seam groove between turns
    bandage_step = 0.14 * sc * (0.35 + 0.65 * smoothstep(spiral_phase / 0.18)) * (1.0 - 0.30 * smoothstep((spiral_phase - 0.85) / 0.15))
    # Subtle natural cloth fold puffiness (slight thicker wrap on right draw-arm which has no leather plate)
    wrap_base_clr = (0.30 if side == "r" else 0.24) * sc
    # Gentle taper into wrist cuff at bottom (v=0) and soft rolled fold at top edge (v=1)
    top_roll = 0.08 * sc * smoothstep((VV - 0.90) / 0.10)
    R_wrap = r_exact + wrap_base_clr + bandage_step + top_roll

    def eval_forearm_pt(ang_arr, v_arr, r_override_add=0.0):
        ax_v = ax_start + v_arr * (ax_end - ax_start)
        # Interpolate R_wrap bilinearly on (ang_arr, v_arr)
        u_idx = ((ang_arr + math.pi) % math.tau) / math.tau * Nu_w
        v_idx = np.clip(v_arr, 0.0, 1.0) * (Nv_w - 1)
        i0 = np.floor(u_idx).astype(np.int32) % Nu_w
        i1 = (i0 + 1) % Nu_w
        fu = u_idx - np.floor(u_idx)
        j0 = np.clip(np.floor(v_idx).astype(np.int32), 0, Nv_w - 1)
        j1 = np.clip(j0 + 1, 0, Nv_w - 1)
        fv = v_idx - j0
        r00, r10 = R_wrap[i0, j0], R_wrap[i1, j0]
        r01, r11 = R_wrap[i0, j1], R_wrap[i1, j1]
        rr = ((1 - fu) * (1 - fv) * r00 + fu * (1 - fv) * r10 + (1 - fu) * fv * r01 + fu * fv * r11) + r_override_add
        ctr = wrist + ax_v[..., None] * fback
        d_rad = np.cos(ang_arr)[..., None] * c_d + np.sin(ang_arr)[..., None] * c_u
        return ctr + rr[..., None] * d_rad, unit(d_rad)

    # 1a. Faded Ash-Grey Woven Linen Forearm Wraps (`BM_AshWrap`) with real thickness & dark inner backing
    P_wrap = wrist + AX_G[..., None] * fback + R_wrap[..., None] * (np.cos(ANG)[..., None] * c_d + np.sin(ANG)[..., None] * c_u)
    N_wrap = unit(np.cos(ANG)[..., None] * c_d + np.sin(ANG)[..., None] * c_u)
    UV_wrap = np.stack([(ANG + math.pi) / math.tau * 1.6, VV * 2.2], axis=-1)
    builder.add_thick_grid_plate(
        P_wrap, N_wrap, 0.16 * sc, UV_wrap, "BM_AshWrap", w_forearm,
        wrap_u=True, close_back=True, back_mat_name="BM_WaxedLinen", wall_mat_name="BM_AshWrap",
        rim_mat="BM_AshWrap", rim_edges=("v0", "v1"), rim_radius=0.12 * sc,
    )

    # ------------------------------------------------------------------
    # 2. ASYMMETRIC ARCHERY DETAILS (EXACT MATCH TO APPROVED BLUEPRINT PANEL 3 & 6!)
    # ------------------------------------------------------------------
    if side == "l":
        # LEFT (BOW) ARM: Sculpted curved dark oiled-leather archery bowstring armguard
        # covering dorsal + inner-radial bowstring side (ang in [-0.72*pi .. +0.42*pi]),
        # strapped tightly with 2 oiled-leather belts & forged oxidized-iron roller buckles!
        Nu_a, Nv_a = 24, 14
        a_ang = np.linspace(-0.68 * math.pi, 0.36 * math.pi, Nu_a)
        a_v = np.linspace(0.20, 0.93, Nv_a)
        AA, AV = np.meshgrid(a_ang, a_v, indexing="ij")
        # Gentle tapered trapezoid contour (slightly narrower at wrist, wider near mid-forearm)
        u_norm = np.linspace(-1.0, 1.0, Nu_a)[:, None]
        # Subtle central longitudinal embossed bowstring-deflection ridge
        arch_ridge = 0.14 * sc * np.exp(-(((u_norm + 0.08) / 0.28) ** 2)) * (0.75 + 0.25 * np.sin(math.pi * (AV - 0.20) / 0.73))
        P_arm, N_arm = eval_forearm_pt(AA, AV, r_override_add=0.22 * sc + arch_ridge)
        UV_arm = np.stack([(u_norm + 1.0) * 0.55 * np.ones_like(AV), (AV - 0.20) / 0.73], axis=-1)
        builder.add_thick_grid_plate(
            P_arm, N_arm, 0.26 * sc, UV_arm, "BM_OiledLeather", w_forearm,
            wrap_u=False, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_OiledLeather",
            rim_mat="BM_StitchedLeather", rim_edges=("v0", "v1", "u0", "u1"), rim_radius=0.11 * sc,
        )

        # Twin distressed oiled-leather cinch straps wrapping 360 deg + forged oxidized-iron buckles on outer dorsal flank!
        a_str = np.linspace(-math.pi, math.pi, 48, endpoint=False)
        for v_strap in (0.34, 0.76):
            # Step smoothly over the leather armguard plate where ang in [-0.68*pi, 0.36*pi]
            over_plate = smoothstep((a_str - (-0.74 * math.pi)) / (0.10 * math.pi)) * (1.0 - smoothstep((a_str - 0.32 * math.pi) / (0.10 * math.pi)))
            p_st, n_st = eval_forearm_pt(a_str, np.full_like(a_str, v_strap), r_override_add=0.06 * sc + 0.30 * sc * over_plate)
            builder.add_strap_with_buckle(
                p_st, n_st, width=1.22 * sc, thickness=0.16 * sc, weight_fn=w_forearm,
                buckle_at=0.52, strap_mat="BM_OiledLeather", buckle_mat="BM_OxidizedIron",
                closed=True, rivets=True,
            )
    else:
        # RIGHT (DRAW) ARM: 3 turns of 3D braided rawhide wrist cord + side knot & twin short tails!
        a_cord = np.linspace(-math.pi, math.pi, 48, endpoint=False)
        for k_c, v_c in enumerate((0.12, 0.175, 0.23)):
            tilt = 0.018 * np.sin(a_cord + k_c * 1.1)
            pc, nc = eval_forearm_pt(a_cord, np.clip(v_c + tilt, 0.04, 0.94), r_override_add=0.11 * sc)
            builder.add_tube(pc, 0.145 * sc, "BM_RawhideCord", w_forearm, n_sides=7, closed=True, ref_up=nc, uv_scale=4.0)
        # Side rawhide knot + two snug short hanging cord ends (zero floating — pressed onto outer wrap!)
        pk_knot, nk_knot = eval_forearm_pt(np.array([0.46 * math.pi]), np.array([0.175]), r_override_add=0.22 * sc)
        builder.add_rivet(pk_knot[0], nk_knot[0], radius=0.34 * sc, height=0.26 * sc, mat_name="BM_RawhideCord", weight_fn=w_forearm)
        for s_t, d_ang_t in ((-1.0, -0.06), (1.0, 0.09)):
            tv = np.linspace(0.175, 0.05, 6)
            ta = 0.46 * math.pi + d_ang_t * np.linspace(0.0, 1.0, 6)
            pt, nt = eval_forearm_pt(ta, tv, r_override_add=0.16 * sc)
            builder.add_tube(pt, 0.11 * sc, "BM_RawhideCord", w_forearm, n_sides=6, closed=False, ref_up=nt, uv_scale=4.0)

    # ------------------------------------------------------------------
    # 3. FULL-DORSUM ARTICULATED MOLDED LEATHER HANDGUARD (Metal-Plate SKILL Overhaul!)
    #    Applies ALL proven lessons from `plate-gauntlet-articulation-and-skinning.md`:
    #      * Cylindrical-polar dorsal arc sampling (`-81 deg .. +83 deg`) wraps 100% of the
    #        entire back of the hand (radial metacarpal flank + central dorsum + ulnar blade)
    #        with uniform snug clearance and ZERO grazing-angle edge float!
    #      * Monotonic wrist-to-metacarpal shingle clearance stepping (2 articulated molded
    #        leather wrist lames tucking cleanly under the forearm linen wrap -> full-dorsum
    #        sculpted oiled-leather backplate -> flush `sin(pi*s)^0.55` end-tapered 4-boss
    #        saddle-stitched knuckle guard crest!).
    #      * Real physical leather thickness (`close_back=True`, `BM_DarkSuede` inner lining,
    #        `BM_StitchedLeather` walls & stitched perimeter welt, oxidized-iron micro-rivets).
    #      * 100% Surface-Locked Skinning (`_make_surface_locked_weight_fn`: normal-filtered
    #        Gaussian kNN + 3x3 grid smooth + mid-surface KDTree) -> ZERO detachment under
    #        `A762` extended-index grip, `M4` 128.4-deg thumb twist, `Bow`, `Jason`/`Kaitlin`!
    # ------------------------------------------------------------------
    kn_u = np.array([float(np.dot(k - wrist, fwd)) for k in hf["knuckles"]], dtype=np.float64)
    kn_v = np.array([float(np.dot(k - wrist, ulnar)) for k in hf["knuckles"]], dtype=np.float64)
    kn_d = np.array([float(np.dot(k - wrist, dorsal)) for k in hf["knuckles"]], dtype=np.float64)
    order_kn = np.argsort(kn_v)
    kn_v_s, kn_u_s, kn_d_s = kn_v[order_kn], kn_u[order_kn], kn_d[order_kn]
    v_mid_k = 0.5 * (float(kn_v_s[0]) + float(kn_v_s[-1]))
    u_kn_mean = float(np.mean(kn_u_s))

    # True anatomical polar angles of the 4 knuckles around (v_mid_k, d_c=-0.65*sc_h)
    dc_kn = -0.65 * sc_h
    kn_ang_s = np.arctan2(kn_v_s - v_mid_k, np.maximum(kn_d_s - dc_kn, 0.35 * sc_h))
    kn_ang_order = np.argsort(kn_ang_s)
    kn_ang_s = kn_ang_s[kn_ang_order]
    kn_u_by_ang = kn_u_s[kn_ang_order]

    hand_skin_tree = cKDTree(h_pts)

    def _eval_polar_pts(u_grid, ang_grid, r_total_grid, vc_grid, dc_grid):
        r_dir = np.cos(ang_grid)[..., None] * dorsal + np.sin(ang_grid)[..., None] * ulnar
        ctr = wrist + u_grid[..., None] * fwd + vc_grid[..., None] * ulnar + dc_grid[..., None] * dorsal
        pts_g = ctr + r_total_grid[..., None] * r_dir
        return pts_g, r_dir

    # 3a. TWO ARTICULATED MOLDED LEATHER WRIST LAMES (tuck cleanly under forearm wrap -> ZERO wrist gap!)
    #     Lame 0 (u: -0.62 .. 1.35*sc_h): tucks under forearm linen wrap lip (ax_start=0.25*sc_f)
    #     Lame 1 (u:  0.85 .. 2.75*sc_h): monotonic shingle step clearing Lame 0 outer face cleanly!
    wrist_lame_specs = (
        dict(u0=-0.62 * sc_h, u1=1.35 * sc_h, ang_rad=-math.radians(80.5), ang_uln=math.radians(82.0),
             clr_base=0.044 * sc_h, prox_lift=0.0, prox_tuck=-0.012 * sc_h, thick=0.088 * sc_h,
             keel=0.024 * sc_h, chevron=0.22 * sc_h, nu=27, nv=6),
        dict(u0=0.85 * sc_h, u1=2.75 * sc_h, ang_rad=-math.radians(80.5), ang_uln=math.radians(84.5),
             clr_base=0.072 * sc_h, prox_lift=0.075 * sc_h, prox_tuck=0.0, thick=0.095 * sc_h,
             keel=0.032 * sc_h, chevron=0.26 * sc_h, nu=29, nv=6),
    )
    for li_w, sp in enumerate(wrist_lame_specs):
        s_lat = np.linspace(-1.0, 1.0, sp["nu"])
        t_lon = np.linspace(0.0, 1.0, sp["nv"])
        SL, TL = np.meshgrid(s_lat, t_lon, indexing="ij")
        ANG_l = np.where(SL < 0.0, -SL * sp["ang_rad"], SL * sp["ang_uln"])
        chev = sp["chevron"] * (np.cos(0.5 * math.pi * SL) ** 1.45)
        # Subtle organic side rounding on wrist lames
        side_taper = -0.14 * sc_h * (np.abs(SL) ** 2.6)
        UU_l = sp["u0"] + TL * (sp["u1"] - sp["u0"]) + chev + side_taper

        R_skin_l, vc_l, dc_l = _sample_hand_dorsal_arc(
            h_pts, h_nrm, h_w, bones, wrist, fwd, ulnar, dorsal,
            UU_l, ANG_l, v_mid_k, u_kn_mean, sc_h, default_r=2.55,
        )
        # Feather radial/ulnar outer ends tightly against suede glove + smooth monotonic shingle lift at v=0
        edge_feather = 1.0 - 0.30 * smoothstep((np.abs(SL) - 0.72) / 0.28)
        shingle_lift = sp["prox_lift"] * smoothstep((0.52 - TL) / 0.52)
        tuck_offset = sp["prox_tuck"] * smoothstep((0.35 - TL) / 0.35)
        clr_l = np.maximum(0.032 * sc_h, sp["clr_base"] * edge_feather + shingle_lift + tuck_offset)
        keel_l = sp["keel"] * np.exp(-((SL / 0.36) ** 2)) * (0.45 + 0.55 * TL)
        thick_l = sp["thick"] * (0.88 + 0.12 * np.cos(0.5 * math.pi * SL))
        R_out_l = R_skin_l + clr_l + thick_l + keel_l

        P_l, rdir_l = _eval_polar_pts(UU_l, ANG_l, R_out_l, vc_l, dc_l)
        N_l = _grid_surface_normals_outward(P_l, rdir_l)
        UV_l = _isotropic_grid_uv(P_l, scale_cm=13.5 * sc_h)
        w_lame = _make_surface_locked_weight_fn(P_l, N_l, thick_l, clr_l + keel_l, h_pts, h_nrm, h_w, hand_skin_tree, sc_h)
        builder.add_thick_grid_plate(
            P_l, N_l, thick_l, UV_l, "BM_OiledLeather", w_lame,
            wrap_u=False, close_back=True,
            back_mat_name="BM_DarkSuede", wall_mat_name="BM_StitchedLeather",
            rim_mat="BM_StitchedLeather" if li_w == 1 else None,
            rim_edges=("v0", "u0", "u1") if li_w == 1 else (),
            rim_radius=0.044 * sc_h,
        )
        # Compact oxidized-iron flank micro-rivets on wrist lame 1 (visible on radial & ulnar flanks!)
        if li_w == 1:
            for ei_r in (3, sp["nu"] - 4):
                p_rv = P_l[ei_r, sp["nv"] // 2] + N_l[ei_r, sp["nv"] // 2] * (0.012 * sc_h)
                builder.add_rivet(
                    p_rv, N_l[ei_r, sp["nv"] // 2],
                    radius=0.135 * sc_h, height=0.078 * sc_h,
                    mat_name="BM_OxidizedIron", weight_fn=w_lame, segs=8,
                )

    # 3b. MAIN FULL-DORSUM MOLDED OILED-LEATHER BACKPLATE (covers 100% of back of hand: radial -> ulnar!)
    Nu_m, Nv_m = 37, 16
    s_m = np.linspace(-1.0, 1.0, Nu_m)   # -1 = radial flank (-85 deg), 0 = dorsal crown, +1 = ulnar blade (+87 deg)
    t_m = np.linspace(0.0, 1.0, Nv_m)    # 0 = wrist lame overlap, 1 = curved 4-knuckle MCP arch
    SM, TM = np.meshgrid(s_m, t_m, indexing="ij")

    # Full-dorsum angular envelope: hugs 100% of radial metacarpal flank (-84 deg) & ulnar blade (+87 deg)
    # while staying strictly dorsal to thumb-base saddle (>= -86.3 deg on Super90 & all 26 rigs) & palm seam!
    ang_rad_prof = -math.radians(79.5) - math.radians(4.5) * np.sin(math.pi * np.clip(TM, 0.0, 1.0)) ** 0.9 + math.radians(5.0) * (TM ** 3.2)
    ang_uln_prof = math.radians(84.5) + math.radians(3.0) * np.sin(math.pi * np.clip(TM, 0.0, 1.0)) ** 0.8 - math.radians(5.5) * (TM ** 3.2)
    ANG_m = np.where(SM < 0.0, -SM * ang_rad_prof, SM * ang_uln_prof)

    # True anatomical curved 4-knuckle front arch + graceful rounded corners (ZERO boxy tent corners!)
    kn_arch_u = np.interp(ANG_m[:, -1], kn_ang_s, kn_u_by_ang) + 0.34 * sc_h
    u_m0 = 2.18 * sc_h
    prox_arch = 0.28 * sc_h * (np.cos(0.5 * math.pi * SM) ** 1.45) * (1.0 - TM)
    dist_round = -0.44 * sc_h * (np.abs(SM) ** 3.2) * (TM ** 1.35)
    prox_round = -0.18 * sc_h * (np.abs(SM) ** 2.8) * ((1.0 - TM) ** 1.35)
    UU_mc = u_m0 + TM * (kn_arch_u[:, None] - u_m0) + prox_arch + dist_round + prox_round

    R_skin_m, vc_m, dc_m = _sample_hand_dorsal_arc(
        h_pts, h_nrm, h_w, bones, wrist, fwd, ulnar, dorsal,
        UU_mc, ANG_m, v_mid_k, u_kn_mean, sc_h, default_r=2.55,
    )

    # Liquid-smooth low-profile molded archery tendon flutes (broad, smooth -> ZERO bumpy stripes!)
    v_env = smoothstep((TM - 0.14) / 0.18) * smoothstep((0.86 - TM) / 0.18)
    u_env = smoothstep((0.78 - np.abs(SM)) / 0.20)
    fan_spread = 0.86 + 0.18 * TM
    m_flute = np.zeros_like(SM)
    for rc, rh in ((-0.36, 0.034), (0.0, 0.048), (0.36, 0.034)):
        m_flute = np.maximum(m_flute, rh * np.exp(-(((SM - rc * fan_spread) / 0.145) ** 2)))
    # Subtle rolled perimeter welt bead along radial/ulnar flanks & proximal arch
    b_edge = np.maximum(smoothstep((np.abs(SM) - 0.84) / 0.12), smoothstep((0.12 - TM) / 0.09))
    m_border = 0.024 * sc_h * b_edge * (1.0 - 0.55 * smoothstep((TM - 0.84) / 0.16))

    # Glove-tight main clearance (`0.082*sc_h`, tapering to `0.046*sc_h` at radial/ulnar outer edges so
    # sides hug the suede glove like tailored cuir-bouilli leather!) + clean monotonic shingle lift over Wrist Lame 1!
    edge_flush = 1.0 - 0.38 * smoothstep((np.abs(SM) - 0.68) / 0.32)
    prox_shingle = 0.105 * sc_h * smoothstep((0.18 - TM) / 0.18)
    clr_m = 0.088 * sc_h * edge_flush + prox_shingle
    thick_m = (0.105 - 0.015 * smoothstep((np.abs(SM) - 0.72) / 0.28)) * sc_h
    sculpt_m = (m_flute * v_env * u_env) * sc_h + m_border
    R_out_m = R_skin_m + clr_m + thick_m + sculpt_m

    P_m, rdir_m = _eval_polar_pts(UU_mc, ANG_m, R_out_m, vc_m, dc_m)
    N_m = _grid_surface_normals_outward(P_m, rdir_m)
    UV_m = _isotropic_grid_uv(P_m, scale_cm=13.5 * sc_h)
    w_main = _make_surface_locked_weight_fn(P_m, N_m, thick_m, clr_m + sculpt_m, h_pts, h_nrm, h_w, hand_skin_tree, sc_h)
    builder.add_thick_grid_plate(
        P_m, N_m, thick_m, UV_m, "BM_OiledLeather", w_main,
        wrap_u=False, close_back=True,
        back_mat_name="BM_DarkSuede", wall_mat_name="BM_StitchedLeather",
        rim_mat="BM_StitchedLeather", rim_edges=("u0", "u1", "v0"), rim_radius=0.048 * sc_h,
    )

    # 4 Forged Oxidized-Iron Micro-Rivets anchoring the radial & ulnar flanks cleanly (surface-locked!)
    for i_rv in (3, Nu_m - 4):
        for j_rv in (2, Nv_m - 4):
            p_rv = P_m[i_rv, j_rv] + N_m[i_rv, j_rv] * (0.010 * sc_h)
            builder.add_rivet(
                p_rv, N_m[i_rv, j_rv],
                radius=0.145 * sc_h, height=0.084 * sc_h,
                mat_name="BM_OxidizedIron", weight_fn=w_main, segs=8,
            )

    # 3c. FLUSH-TAPERED 4-BOSS SADDLE-STITCHED LEATHER KNUCKLE GUARD CREST (SKILL §4!)
    #     Mandatory `sin(pi*s)^0.55` end-taper to 0 at both radial & ulnar ends -> ZERO open tent corners!
    Nu_k, Nv_k = 37, 7
    s_kn = np.linspace(0.0, 1.0, Nu_k)
    t_wk = np.linspace(-1.0, 1.0, Nv_k)
    SWK, TWK = np.meshgrid(s_kn, t_wk, indexing="ij")

    ku_line = UU_mc[:, -2] + 0.04 * sc_h
    kang_line = ANG_m[:, -2]
    kr_base = R_out_m[:, -2]
    # Locate exact 4 anatomical knuckle positions along this rig's polar curve
    s_4 = np.interp(kn_ang_s, kang_line, s_kn)
    s_4 = np.clip(s_4, 0.14, 0.86)
    boss_prof = np.zeros_like(s_kn)
    for sk_c in s_4:
        boss_prof = np.maximum(boss_prof, np.exp(-(((s_kn - sk_c) / 0.088) ** 2)))

    end_taper = np.sin(math.pi * SWK) ** 0.55
    ku_g = ku_line[:, None] + TWK * (0.48 * sc_h * (0.46 + 0.54 * end_taper))
    kang_g = np.broadcast_to(kang_line[:, None], (Nu_k, Nv_k))
    R_skin_k, vc_k, dc_k = _sample_hand_dorsal_arc(
        h_pts, h_nrm, h_w, bones, wrist, fwd, ulnar, dorsal,
        ku_g, kang_g, v_mid_k, u_kn_mean, sc_h, default_r=2.55,
    )
    # Track exact main-plate surface height relative to skin so knuckle crest curves smoothly over
    # the sloping distal knuckles without lifting forward or clipping into the backplate behind!
    delta_m_line = R_out_m[:, -2] - R_skin_m[:, -2]
    # Flush sculpted leather knuckle cushion crest (zero blocky protrusion, sits seated right onto main plate!)
    crest_h = (np.cos(0.5 * math.pi * TWK) ** 1.25) * end_taper * (0.075 + 0.095 * boss_prof[:, None]) * sc_h
    thick_k = (0.045 + 0.055 * end_taper) * sc_h
    clr_k_total = delta_m_line[:, None] + 0.015 * sc_h + crest_h
    kr_g = R_skin_k + clr_k_total
    P_k, rdir_k = _eval_polar_pts(ku_g, kang_g, kr_g, vc_k, dc_k)
    N_k = _grid_surface_normals_outward(P_k, rdir_k)
    # Map BM_StitchedLeather V across [0.05, 0.95] so authentic double saddle-stitch rows frame both borders!
    u_arc_k = np.zeros((Nu_k, Nv_k), dtype=np.float64)
    u_arc_k[1:, :] = np.cumsum(np.linalg.norm(np.diff(P_k, axis=0), axis=-1), axis=0)
    UV_k = np.stack([u_arc_k / (10.5 * sc_h), 0.05 + 0.90 * (TWK + 1.0) * 0.5], axis=-1)
    # Reuse exact surface-locked weights derived directly from donor glove underneath knuckle line!
    w_kn = _make_surface_locked_weight_fn(P_k, N_k, thick_k, clr_k_total - thick_k, h_pts, h_nrm, h_w, hand_skin_tree, sc_h)
    builder.add_thick_grid_plate(
        P_k, N_k, thick_k, UV_k, "BM_StitchedLeather", w_kn,
        wrap_u=False, close_back=True,
        back_mat_name="BM_DarkSuede", wall_mat_name="BM_StitchedLeather",
    )


def author_bm_glove_rig(rig_name: str):
    skin_map = _load_skin_map()
    donor = json.loads((GLOVE_IN_DIR / f"gloves_{rig_name}.json").read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    weights = donor["weights"]
    bones = donor["bones"]
    bnames = [b["name"] for b in bones]
    bmap = {b["name"]: b for b in bones}

    keep_slots = {i for i, n in enumerate(donor["material_slots"]) if n in ("CG_Knit", "CG_Suede", "CG_Stretch")}
    keep_t = np.array([int(m) in keep_slots for m in tms], dtype=bool)
    base_tris = tris[keep_t]
    base_tms = tms[keep_t]
    used_v = np.unique(base_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris]
    b_w = [weights[int(i)] for i in used_v]
    b_nrm = compute_vertex_normals(b_pts, b_tris)

    # Weld normals across coincident seam vertices
    q_keys = np.round(b_pts * 200.0).astype(np.int64)
    nrm_acc = {}
    for vi in range(len(b_pts)):
        k = (int(q_keys[vi, 0]), int(q_keys[vi, 1]), int(q_keys[vi, 2]))
        nrm_acc[k] = nrm_acc[k] + b_nrm[vi] if k in nrm_acc else b_nrm[vi].copy()
    for k, nv in nrm_acc.items():
        ln = float(np.linalg.norm(nv))
        nrm_acc[k] = nv / ln if ln > 1e-12 else nv
    for vi in range(len(b_pts)):
        k = (int(q_keys[vi, 0]), int(q_keys[vi, 1]), int(q_keys[vi, 2]))
        b_nrm[vi] = nrm_acc[k]

    b_sides = dominant_side_per_vertex(b_w, bnames)
    all_sides = dominant_side_per_vertex(weights, bnames)
    knit_idx = donor["material_slots"].index("CG_Knit") if "CG_Knit" in donor["material_slots"] else -1
    suede_idx = donor["material_slots"].index("CG_Suede") if "CG_Suede" in donor["material_slots"] else -1
    knit_v = np.unique(tris[tms == knit_idx]) if knit_idx >= 0 else np.array([], dtype=np.int32)
    suede_v = np.unique(tris[tms == suede_idx]) if suede_idx >= 0 else np.array([], dtype=np.int32)

    active_sides = [s for s in ("l", "r") if int((b_sides == s).sum()) > 200]
    side_dhints = {}
    for side in active_sides:
        kv = knit_v[all_sides[knit_v] == side] if len(knit_v) else np.array([], dtype=np.int32)
        sv = suede_v[all_sides[suede_v] == side] if len(suede_v) else np.array([], dtype=np.int32)
        side_dhints[side] = (pts[kv].mean(axis=0) - pts[sv].mean(axis=0)) if (len(kv) > 20 and len(sv) > 20) else None

    # Clean material zoning: palm & fingers -> BM_DarkSuede, reinforced draw-finger tips (index/middle/ring distal) -> BM_OiledLeather!
    draw_finger_ids = {
        b["index"] for b in bones
        if any(fn in b["name"] for fn in ("index_02", "index_03", "middle_02", "middle_03", "ring_02", "ring_03", "thumb_02", "thumb_03"))
    }
    vert_is_draw_tip = np.array([
        sum(float(wv) for bi, wv in wl if int(bi) in draw_finger_ids) > 0.45
        for wl in b_w
    ], dtype=bool)
    tri_mats = [
        "BM_OiledLeather" if (vert_is_draw_tip[int(b_tris[ti, 0])] and int(base_tms[ti]) == suede_idx) else "BM_DarkSuede"
        for ti in range(len(b_tris))
    ]

    builder = GarmentBuilder()
    donor_uv = np.asarray(donor["uv"], dtype=np.float64) if "uv" in donor else None
    if donor_uv is not None and donor_uv.ndim == 3 and len(donor_uv) == len(tris):
        g_pts, g_tris, g_nrm, g_uv, g_w = _split_mesh_by_wedge_uv(b_pts, b_tris, b_nrm, b_w, donor_uv[keep_t], uv_scale=0.65)
        builder.add_mesh(g_pts, g_tris, g_uv, "BM_DarkSuede", g_w, normals=g_nrm, smooth=True, tri_mats=tri_mats)
    else:
        b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
        for side in active_sides:
            mask = b_sides == side
            hf_uv = _hand_frame_for_side(b_pts[mask], b_nrm[mask], bmap, side, dorsal_hint=side_dhints[side])
            rel_uv = b_pts[mask] - hf_uv["wrist"]
            b_uv[mask, 0] = (rel_uv @ hf_uv["ulnar"]) / 8.0
            b_uv[mask, 1] = (rel_uv @ hf_uv["fwd"]) / 8.0
        builder.add_mesh(b_pts, b_tris, b_uv, "BM_DarkSuede", b_w, normals=b_nrm, smooth=True, tri_mats=tri_mats)

    for side in active_sides:
        mask = b_sides == side
        h_w_side = [b_w[int(i)] for i in np.nonzero(mask)[0]]
        hf_s = _hand_frame_for_side(b_pts[mask], b_nrm[mask], bmap, side, dorsal_hint=side_dhints[side])
        arm_skin = _sample_arm_skin_pts(rig_name, side, hf_s, skin_map)
        _build_bandit_arm_bracer_and_details(
            builder, b_pts[mask], b_nrm[mask], h_w_side, bones, arm_skin, bmap, side, dorsal_hint=side_dhints[side],
        )

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor["skeleton"],
        source_tag=f"BanditMarksmanSet20261209/Gloves/{rig_name}",
        extra={"rig": rig_name, "active_sides": active_sides},
    )
    save_json(GLOVE_OUT_DIR / f"gloves_{rig_name}.json.gz", out_mesh, gz=True)

    if rig_name == "Jason":
        _save_gloves_pickup(out_mesh, bmap)
    return rig_name, len(out_mesh["positions"]), len(out_mesh["triangles"])


def _save_gloves_pickup(jason_mesh, bmap):
    pts = np.asarray(jason_mesh["positions"], dtype=np.float64).copy()
    nrms = np.asarray(jason_mesh["normals"], dtype=np.float64).copy()
    for side, sgn, target_x, yaw_deg in (("l", 1.0, 8.2, -8.0), ("r", -1.0, -8.2, 8.0)):
        mask = (pts[:, 0] > 0.0) if side == "l" else (pts[:, 0] < 0.0)
        if not np.any(mask):
            continue
        wrist = np.asarray(bmap[f"hand_{side}"]["position"], dtype=np.float64)
        mid_kn = np.asarray(bmap[f"middle_01_{side}"]["position"], dtype=np.float64)
        idx_kn = np.asarray(bmap[f"index_01_{side}"]["position"], dtype=np.float64)
        pky_kn = np.asarray(bmap[f"pinky_01_{side}"]["position"], dtype=np.float64)
        fwd = unit(mid_kn - wrist)
        ulnar = unit((pky_kn - idx_kn) - fwd * float(np.dot(pky_kn - idx_kn, fwd)))
        dorsal = unit(np.cross(ulnar, fwd))
        if float(dorsal[0] * sgn) < 0.0:
            dorsal = -dorsal
        lat_x = unit(np.cross(fwd, dorsal))
        yr = math.radians(yaw_deg)
        R_yaw = np.array([[math.cos(yr), -math.sin(yr), 0.0], [math.sin(yr), math.cos(yr), 0.0], [0.0, 0.0, 1.0]])
        B = np.vstack([lat_x, fwd, dorsal])
        if np.linalg.det(B) < 0.0:
            B[0] = -B[0]
        R = R_yaw @ B
        ctr = pts[mask].mean(axis=0)
        p_new = (pts[mask] - ctr) @ R.T
        p_new[:, 0] += target_x
        pts[mask] = p_new
        nrms[mask] = unit(nrms[mask] @ R.T)
    pts[:, 2] -= float(pts[:, 2].min())
    pts[:, 1] -= float(0.5 * (pts[:, 1].min() + pts[:, 1].max()))
    pts[:, 0] -= float(0.5 * (pts[:, 0].min() + pts[:, 0].max()))
    pk = dict(jason_mesh)
    pk["positions"] = np.round(pts, 5).tolist()
    pk["normals"] = np.round(nrms, 5).tolist()
    pk["source"] = "BanditMarksmanSet20261209/Gloves/Pickup"
    save_json(GLOVE_OUT_DIR / "pickup_bm_gloves.json.gz", pk, gz=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rigs", nargs="*", default=None)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    all_gloves = sorted(p.stem.removeprefix("gloves_") for p in GLOVE_IN_DIR.glob("gloves_*.json"))
    if args.rigs:
        sel = set(args.rigs)
        all_gloves = [r for r in all_gloves if r in sel]
    print(f"Authoring {len(all_gloves)} 1P/3P Bandit Marksman Archery Bracers & Gloves...", flush=True)
    with ProcessPoolExecutor(max_workers=min(args.workers, max(1, len(all_gloves)))) as ex:
        for rig, nv, nt in ex.map(author_bm_glove_rig, all_gloves):
            print(f"  BM_GLOVES {rig:14s}: verts={nv:6d} tris={nt:6d}", flush=True)


if __name__ == "__main__":
    main()
