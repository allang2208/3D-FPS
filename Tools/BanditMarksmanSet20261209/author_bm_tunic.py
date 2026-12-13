"""Author V2 Masterpiece Dual-Gender 3P World/Owner Short-Sleeve Leather Archer Tunics (`Jason` & `Kaitlin`) +
ALL 23 1P Short-Sleeve Weapon Rigs + Ground Pickup for `ue_bandit_tunic` (`BanditMarksmanSet20261209`).

V2 Architectural & Craftsmanship Overhaul (resolving ALL macro QA findings):
  1. ZERO floating shoulder slabs & ZERO hollow collar gaps: BOTH the charcoal waxed-linen under-tunic
     (`BM_WaxedLinen`) AND the distressed oiled-leather archer jerkin (`BM_OiledLeather`) are built as
     TRUE CONTINUOUS CONFORMAL GARMENT SHELLS derived directly from the native MetaHuman body manifold
     (chest -> clavicles -> trapezius -> neck base -> back -> deltoids -> armpits -> mid-bicep short sleeves),
     smoothed with tangential garment loft & strict >= skin clearance!
  2. ZERO waist/crotch gaps: the conformal waxed-linen under-tunic extends cleanly down to `z_waist - 17.5 cm`
     (overlapping >18 cm with high-waist `ue_bandit_pants`), wrapped by a 9.5 cm folded charcoal linen
     waist under-sash AND inner linen under-apron panels beneath the 4-panel split leather tassets!
  3. Substantial multi-layered silhouette & fine hardware craft:
     - Tailored stand/turned leather collar hugging the rear & side neck base smoothly into V-neck lapels.
     - 8 forged oxidized-iron V-neck grommets + 3-tier criss-cross braided rawhide lacing + knotted lace tips.
     - Sculpted asymmetric cross-wrap chest lapel flap secured by 3 horizontal leather buckle-tab straps
       with forged oxidized-iron roller buckles & dome rivets along the right rib seam.
     - Curved conformal layered leather shoulder mantles (split pauldron overlays hugging the real deltoid
       dome, 0.00 mm floating!) with double-stitched piping, 4 iron rivets/side & right-shoulder bow-sling pad.
     - Smooth continuous geodesic cross-body archer baldric harness (ZERO waist kink!) with forged iron
       chest buckle, keeper loop, 3 stitched utility/wax loops & riveted iron D-ring (flat back for backpacks!).
     - 2-tier layered 4-panel split leather tassets (overlapping upper hip-fauld plates with corner iron rivets
       over double-stitched mid-thigh lower leather panels, pure pelvis -> thigh skinning, zero Chaos Cloth!).
     - Heavy 4.1 cm beveled waist belt + iconic forged oxidized-iron O-ring buckle + keeper loop + iron-tipped
       belt tongue + double braided rawhide waist cord & knot + belt-looped 3D right-hip leather field pouch
       + iron-mounted 3D left-hip bandit dagger & scabbard with suspension frog!
"""
from __future__ import annotations

import gzip
import json
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

from bm_geom import (
    HEAD_REF_FP,
    P,
    PROD_SET,
    GarmentBuilder,
    WeightSampler,
    blend_weights_with_unified_waist,
    compute_vertex_normals,
    eval_unified_waist_weights,
    find_native_body,
    normalize_weights,
    save_json,
    smoothstep,
    unit,
)

FACE_CLOUDS_FP = PROD_SET / "Inputs/face_neck_clouds.json.gz"
TUNIC_OUT_DIR = PROD_SET / "Tunic/Authored"
FP_OUT_DIR = PROD_SET / "FP/Authored"
SKIN_INV_PATH = P / "SourceAssets/BlueMageRobe20261018/input_inventory.json"


def _eval_polar_torso_surface(pts, z_arr, ang_arr, z_min_b, z_max_b, pad_cm=0.0):
    """Fit smooth polar radius R(ang, z) around vertical torso/pelvis centerline from native body vertices."""
    m_b = (pts[:, 2] >= z_min_b - 2.0) & (pts[:, 2] <= z_max_b + 2.0) & (np.abs(pts[:, 0]) < 24.0)
    tpts = pts[m_b]
    Nu, Nv = len(ang_arr), len(z_arr)
    cx_z = np.zeros(Nv, dtype=np.float64)
    cy_z = np.zeros(Nv, dtype=np.float64)
    R = np.zeros((Nu, Nv), dtype=np.float64)

    for j, zj in enumerate(z_arr):
        mj = np.abs(tpts[:, 2] - zj) <= 1.8
        if int(mj.sum()) < 16:
            mj = np.abs(tpts[:, 2] - zj) <= 4.0
        pj = tpts[mj]
        x_lim = 17.5 if zj > (z_min_b + 0.65 * (z_max_b - z_min_b)) else 19.5
        pj = pj[np.abs(pj[:, 0]) <= x_lim]
        if len(pj) < 12:
            pj = tpts[mj]
        cx = float(np.median(pj[:, 0])) * 0.15
        cy = float(0.5 * (np.percentile(pj[:, 1], 10.0) + np.percentile(pj[:, 1], 90.0)))
        cx_z[j], cy_z[j] = cx, cy
        ang_j = np.arctan2(pj[:, 0] - cx, pj[:, 1] - cy)  # 0=+Y front, +pi/2=+X left, pi=-Y back
        rad_j = np.hypot(pj[:, 0] - cx, pj[:, 1] - cy)
        for i, a in enumerate(ang_j if False else ang_arr):
            da = np.abs((ang_j - a + math.pi) % math.tau - math.pi)
            ma = da <= 0.24
            if np.any(ma):
                R[i, j] = float(np.percentile(rad_j[ma], 96.0))
            else:
                R[i, j] = float(np.median(rad_j))

    R_sm = gaussian_filter1d(R, sigma=1.4, axis=0, mode="wrap")
    R_sm = gaussian_filter1d(R_sm, sigma=1.1, axis=1, mode="nearest")
    R = np.maximum(R, R_sm) + pad_cm
    R = gaussian_filter1d(R, sigma=0.8, axis=0, mode="wrap")
    return cx_z, cy_z, R


def _eval_split_skirt_weights(pts, bmap, z_waist, z_hem, side_hint=None, sc=1.0):
    """Unified C1 waist-to-thigh skinning for 2-tier 4-panel split leather tassets, pouch, tongue & sheath.
    - Above `z_thigh_start` (`thigh_z + 3.6*sc` ~ 90.0 cm Jason / 92.4 cm Kaitlin): 100% `eval_unified_waist_weights(z)`
      (ZERO thigh pull inside the waist / Slot-10 belt band -> ZERO AimUp / Crouch belt clipping!).
    - Below `z_thigh_start`: brisk ergonomic hip-flexor transition (`11.0*sc` span) matching anterior thigh lift
      so deep Crouch Walk NEVER pokes upper-thigh pants through front leather tassets!
    """
    bi_tl = bmap["thigh_l"]["index"]
    bi_tr = bmap["thigh_r"]["index"]
    z_th_joint = 0.5 * (float(bmap["thigh_l"]["position"][2]) + float(bmap["thigh_r"]["position"][2]))
    z_th_start = z_th_joint + 3.6 * sc
    z_th_span = max(11.0 * sc, 6.0)
    out = []
    for pt in pts:
        z = float(pt[2])
        uw = eval_unified_waist_weights(z, bmap)
        if z >= z_th_start:
            out.append(uw)
            continue
        t_h = float(np.clip((z_th_start - z) / z_th_span, 0.0, 1.0))
        w_th = 0.90 * (0.35 * t_h + 0.65 * float(smoothstep(t_h)))
        if w_th <= 1e-4:
            out.append(uw)
            continue
        acc = {int(bi): float(wv) * (1.0 - w_th) for bi, wv in uw}
        if side_hint == "l":
            acc[bi_tl] = acc.get(bi_tl, 0.0) + w_th
        elif side_hint == "r":
            acc[bi_tr] = acc.get(bi_tr, 0.0) + w_th
        else:
            s_l = float(smoothstep((float(pt[0]) + 2.5) / 5.0))
            acc[bi_tl] = acc.get(bi_tl, 0.0) + w_th * s_l
            acc[bi_tr] = acc.get(bi_tr, 0.0) + w_th * (1.0 - s_l)
        out.append(normalize_weights(acc.items()))
    return out


def _laplacian_smooth_mesh(p: np.ndarray, f: np.ndarray, iters: int = 5, lam: float = 0.42):
    """Uniform umbrella Laplacian smoothing (preserves garment drape smoothness without shrinking boundary loops)."""
    n_v = len(p)
    adj = [set() for _ in range(n_v)]
    for a, b, c in f:
        adj[a].add(b); adj[a].add(c)
        adj[b].add(a); adj[b].add(c)
        adj[c].add(a); adj[c].add(b)
    cur = p.copy()
    for _ in range(iters):
        nxt = cur.copy()
        for vi, nbrs in enumerate(adj):
            if len(nbrs) >= 2:
                avg = cur[list(nbrs)].mean(axis=0)
                nxt[vi] = cur[vi] * (1.0 - lam) + avg * lam
        cur = nxt
    return cur


def _extract_conformal_garment_shell(
    body_pts: np.ndarray,
    body_tris: np.ndarray,
    body_weights: list,
    bmap: dict,
    h_verts: np.ndarray,
    sc: float,
    z_bot: float,
    z_neck_cut: float,
    arm_cut_frac: float,
    v_cut_depth: float,
    v_cut_half_w: float,
    base_offset_cm: float,
    shoulder_extra_cm: float,
    chest_loft_cm: float,
    is_owner: bool,
    z_owner_cut: float,
    smooth_iters: int = 5,
    arm_cuff_roll_cm: float = 0.0,
    waist_flare_cm: float = 0.0,
    waist_flare_z: float = 104.5,
    unify_waist: bool = False,
):
    """Extract a 100% continuous, topologically watertight conformal garment shell directly from the native
    MetaHuman body manifold (chest + clavicles + trapezius + neck base + back + deltoids + armpits + short sleeves)!
    Eliminates floating shoulder slabs, disconnected collar gaps, and skin poke-through forever!"""
    sh_l = np.asarray(bmap["upperarm_l"]["position"], dtype=np.float64)
    el_l = np.asarray(bmap["lowerarm_l"]["position"], dtype=np.float64)
    sh_r = np.asarray(bmap["upperarm_r"]["position"], dtype=np.float64)
    el_r = np.asarray(bmap["lowerarm_r"]["position"], dtype=np.float64)
    ax_l, L_l = unit(el_l - sh_l), float(np.linalg.norm(el_l - sh_l))
    ax_r, L_r = unit(el_r - sh_r), float(np.linalg.norm(el_r - sh_r))

    # Include ALL upperarm/lowerarm twist bones cleanly (MetaHuman uses upperarm_twist_01_l, lowerarm_twist_02_l, etc.!)
    arm_prefixes = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "metacarpal", "wrist")
    arm_l_ids = {b["index"] for b in bmap.values() if b["name"].endswith("_l") and b["name"].startswith(arm_prefixes)}
    arm_r_ids = {b["index"] for b in bmap.values() if b["name"].endswith("_r") and b["name"].startswith(arm_prefixes)}
    head_neck_ids = {b["index"] for b in bmap.values() if b["name"] in ("head", "neck_02")}

    # Compute along-arm projection for every body vertex
    s_l = (body_pts - sh_l) @ ax_l
    s_r = (body_pts - sh_r) @ ax_r

    w_al = np.array([sum(w for bi, w in wl if int(bi) in arm_l_ids) for wl in body_weights])
    w_ar = np.array([sum(w for bi, w in wl if int(bi) in arm_r_ids) for wl in body_weights])
    w_hn = np.array([sum(w for bi, w in wl if int(bi) in head_neck_ids) for wl in body_weights])

    # Measure ACTUAL real neck-seam top Z of SK_{Jason,Kaitlin}_Base (body mesh terminates below neck_01!)
    neck_ring_pts = body_pts[(np.abs(body_pts[:, 0]) < 8.5 * sc) & (body_pts[:, 2] > float(sh_l[2]) - 4.0 * sc)]
    z_real_neck = float(np.percentile(neck_ring_pts[:, 2], 97.0)) if len(neck_ring_pts) > 10 else z_neck_cut

    z_top_eff = z_owner_cut if is_owner else (z_real_neck + 2.5 * sc)
    y_chest_mid = float(bmap["spine_04"]["position"][1])

    # Vertex keep mask: continuous torso + shoulders + collarbones + proximal short sleeves (strictly truncated at arm_cut_frac!)
    keep_v = (body_pts[:, 2] >= z_bot - 1.2) & (body_pts[:, 2] <= z_top_eff) & (w_hn < 0.45)
    if is_owner:
        keep_v &= (w_al < 0.35) & (w_ar < 0.35)
    else:
        # Truncate BOTH arms cleanly by bone weight AND outer-deltoid X gate (keeps underarm/armpit 100% sealed!)
        keep_v &= ~(((w_al > 0.35) & (body_pts[:, 0] > float(sh_l[0]) + 1.8 * sc)) & (s_l > arm_cut_frac * L_l))
        keep_v &= ~(((w_ar > 0.35) & (body_pts[:, 0] < float(sh_r[0]) - 1.8 * sc)) & (s_r > arm_cut_frac * L_r))
        # Crisp narrow tailored V-neck cutout on front sternum (anchored to real body neck seam, NOT floating high!)
        if v_cut_depth > 0.1:
            ax_abs = np.abs(body_pts[:, 0])
            z_v_floor = (z_real_neck - v_cut_depth) + np.clip(ax_abs / max(v_cut_half_w, 1e-3), 0.0, 1.4) * (v_cut_depth * 1.05)
            in_v_cut = (body_pts[:, 1] > y_chest_mid + 2.0 * sc) & (ax_abs < v_cut_half_w) & (body_pts[:, 2] > z_v_floor)
            keep_v &= ~in_v_cut

    t_keep = keep_v[body_tris].all(axis=1)
    kept_tris = body_tris[t_keep]

    used_v = np.unique(kept_tris)
    v_remap = np.full(len(body_pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    p0 = body_pts[used_v].copy()
    f = v_remap[kept_tris]
    w = [body_weights[int(i)] for i in used_v]
    n0 = compute_vertex_normals(p0, f)

    # Smooth garment loft & thickness offsets (bridges chest hollows/clavicle dips, stays flat on upper back!)
    p_sm = _laplacian_smooth_mesh(p0, f, iters=smooth_iters, lam=0.45)
    n_sm = compute_vertex_normals(p_sm, f)

    # Ensure smoothed garment never dips inward below original skin (enforces hard positive normal clearance!)
    delta_n = np.sum((p_sm - p0) * n0, axis=1)
    # Blend smoothed tangential loft (82%) while preserving strict positive outward displacement
    p_loft = p_sm + n0 * np.maximum(0.0, -delta_n)[:, None]

    # Regional tailored thickness: extra volume on shoulders/chest/deltoids, sleek & flat on upper back for backpacks!
    z_sh_ref = float(sh_l[2])
    sh_zone = smoothstep((p0[:, 2] - (z_sh_ref - 5.0 * sc)) / (9.0 * sc))
    back_zone = smoothstep((-n0[:, 1] - 0.25) / 0.55)
    front_chest = smoothstep((n0[:, 1] - 0.15) / 0.55) * smoothstep((p0[:, 2] - (z_bot + 16.0 * sc)) / (16.0 * sc))
    # Subtle rolled sleeve cuff swell right near arm_cut_frac!
    s_l_u = s_l[used_v]
    s_r_u = s_r[used_v]
    w_al_u = w_al[used_v]
    w_ar_u = w_ar[used_v]
    cuff_l = smoothstep((s_l_u - (arm_cut_frac - 0.10) * L_l) / (0.10 * L_l)) * (w_al_u > 0.30)
    cuff_r = smoothstep((s_r_u - (arm_cut_frac - 0.10) * L_r) / (0.10 * L_r)) * (w_ar_u > 0.30)
    cuff_swell = arm_cuff_roll_cm * np.maximum(cuff_l, cuff_r)

    waist_zone = smoothstep((waist_flare_z + 7.5 * sc - p0[:, 2]) / (8.5 * sc)) if waist_flare_cm > 1e-4 else np.zeros(len(p0))
    off = (
        base_offset_cm
        + shoulder_extra_cm * sh_zone * (1.0 - 0.45 * back_zone)
        + chest_loft_cm * front_chest
        + cuff_swell
        + waist_flare_cm * waist_zone * (1.0 - 0.15 * back_zone)
        - 0.16 * sc * back_zone * smoothstep((p0[:, 2] - (z_sh_ref - 14.0 * sc)) / (14.0 * sc))
    )
    p_out = p_loft + n_sm * off[:, None]

    # Hard trapezius / neck-base skin clearance gate using head_neck_ref (0.00 mm trapezius poke-through!)
    if not is_owner and len(h_verts) > 0:
        neck_skin = h_verts[h_verts[:, 2] <= z_neck_cut + 2.5 * sc]
        if len(neck_skin) > 10:
            n_kd = cKDTree(neck_skin)
            d_n, i_n = n_kd.query(p_out, k=1)
            too_close = d_n < (base_offset_cm * 0.85)
            if np.any(too_close):
                push_dir = unit(p_out[too_close] - neck_skin[i_n[too_close]])
                p_out[too_close] = neck_skin[i_n[too_close]] + push_dir * (base_offset_cm * 0.92)

    # Final gentle polish pass while holding hard clearance >= (base_offset_cm + waist_flare) * 0.88 above p0
    p_out = _laplacian_smooth_mesh(p_out, f, iters=2, lam=0.25)
    min_floor = (base_offset_cm + waist_flare_cm * waist_zone * (1.0 - 0.15 * back_zone))
    cur_clr = np.sum((p_out - p0) * n0, axis=1)
    need_push = cur_clr < (min_floor * 0.88)
    if np.any(need_push):
        p_out[need_push] += n0[need_push] * ((min_floor[need_push] * 0.92) - cur_clr[need_push])[:, None]

    if unify_waist:
        w = blend_weights_with_unified_waist(p_out, w, bmap, sc=sc, mode="upper")

    n_out = compute_vertex_normals(p_out, f)

    # Clean physical-scale UVs (26 cm tile, zero stretching across shoulders/arms!)
    # Blend cylindrical torso UV with top-down shoulder UV seamlessly on upper trapezius
    cx_m = float(bmap["spine_03"]["position"][0])
    cy_m = float(bmap["spine_03"]["position"][1])
    ang_v = np.arctan2(p_out[:, 0] - cx_m, p_out[:, 1] - cy_m)
    uv = np.zeros((len(p_out), 2), dtype=np.float64)
    uv[:, 0] = (ang_v + math.pi) / math.tau * 3.0
    uv[:, 1] = (p_out[:, 2] - z_bot) / (26.0 * sc)

    # Build thick inner backing + closed rim edges (real volumetric garment thickness, zero paper-thin edges!)
    thick = 0.24 * sc
    p_in = p_out - n_out * thick
    f_in = f[:, ::-1]
    n_in = -n_out

    # Detect open boundary edges (V-neck rim, sleeve openings, bottom waist hem) to close with solid stitched edge walls!
    from collections import Counter
    edge_cnt = Counter()
    dir_edges = []
    for a, b, c in f:
        for u_e, v_e in ((a, b), (b, c), (c, a)):
            edge_cnt[(min(u_e, v_e), max(u_e, v_e))] += 1
            dir_edges.append((u_e, v_e))
    bnd_edges = [(u_e, v_e) for (u_e, v_e) in dir_edges if edge_cnt[(min(u_e, v_e), max(u_e, v_e))] == 1]

    wall_pts, wall_tris, wall_uvs, wall_nrms, wall_w = [], [], [], [], []
    for idx_e, (u_e, v_e) in enumerate(bnd_edges):
        b0 = len(wall_pts)
        po0, po1 = p_out[u_e], p_out[v_e]
        pi0, pi1 = p_in[u_e], p_in[v_e]
        e_vec = po1 - po0
        n_w = unit(np.cross(e_vec, n_out[u_e]))
        seg_l = float(np.linalg.norm(e_vec)) / 10.0
        wall_pts.extend([po0, po1, pi1, pi0])
        wall_nrms.extend([n_w, n_w, n_w, n_w])
        wall_uvs.extend([[0.0, 0.2], [seg_l, 0.2], [seg_l, 0.0], [0.0, 0.0]])
        wall_w.extend([w[u_e], w[v_e], w[v_e], w[u_e]])
        wall_tris.append([b0, b0 + 1, b0 + 2])
        wall_tris.append([b0, b0 + 2, b0 + 3])

    return dict(
        p_out=p_out, f_out=f, n_out=n_out, uv_out=uv, w_out=w,
        p_in=p_in, f_in=f_in, n_in=n_in,
        wall_pts=np.asarray(wall_pts, dtype=np.float64) if wall_pts else np.zeros((0, 3)),
        wall_tris=np.asarray(wall_tris, dtype=np.int32) if wall_tris else np.zeros((0, 3), dtype=np.int32),
        wall_nrms=np.asarray(wall_nrms, dtype=np.float64) if wall_nrms else np.zeros((0, 3)),
        wall_uvs=np.asarray(wall_uvs, dtype=np.float64) if wall_uvs else np.zeros((0, 2)),
        wall_w=wall_w,
        bnd_edges=bnd_edges,
    )


def _add_shell_to_builder(builder: GarmentBuilder, sh: dict, outer_mat: str, inner_mat: str = "BM_DarkSuede", wall_mat: str | None = None):
    builder.add_mesh(sh["p_out"], sh["f_out"], sh["uv_out"], outer_mat, sh["w_out"], normals=sh["n_out"], smooth=True)
    builder.add_mesh(sh["p_in"], sh["f_in"], sh["uv_out"], inner_mat, sh["w_out"], normals=sh["n_in"], smooth=True)
    if len(sh["wall_tris"]) > 0:
        builder.add_mesh(sh["wall_pts"], sh["wall_tris"], sh["wall_uvs"], wall_mat or outer_mat, sh["wall_w"], normals=sh["wall_nrms"], smooth=False)


def _trace_boundary_loops(bnd_edges):
    """Order undirected/directed boundary edges into continuous vertex-index chains."""
    nxt = {}
    for u_e, v_e in bnd_edges:
        nxt.setdefault(u_e, []).append(v_e)
    visited = set()
    loops = []
    for start in list(nxt.keys()):
        if start in visited:
            continue
        chain = [start]
        visited.add(start)
        cur = start
        while True:
            cands = [nb for nb in nxt.get(cur, []) if nb not in visited]
            if not cands:
                break
            cur = cands[0]
            visited.add(cur)
            chain.append(cur)
        if len(chain) >= 6:
            closed = start in nxt.get(chain[-1], [])
            loops.append((chain, closed))
    return loops


def build_bm_tunic_3p(body: str, is_owner: bool = False):
    is_female = (body == "Kaitlin")
    sc = 0.94 if is_female else 1.00
    tag = "Owner" if is_owner else "World"

    donor = json.loads(find_native_body(body).read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    bones = donor["bones"]
    bmap = {b["name"]: b for b in bones}
    weights = donor["weights"]

    head_ref = json.loads(HEAD_REF_FP.read_text(encoding="utf-8-sig"))[body]
    h_verts = np.asarray(head_ref["verts"], dtype=np.float64)
    # Load FULL exact SKM_{Jason,Kaitlin}_head_Customizable cloud (includes collarbones, trapezius & upper back!)
    fc_all = json.loads(gzip.decompress(FACE_CLOUDS_FP.read_bytes()))
    head_cloud = np.asarray(fc_all[body]["positions"], dtype=np.float64)
    wsampler = WeightSampler(pts, weights, k=6)

    p_n1 = np.asarray(bmap["neck_01"]["position"], dtype=np.float64)
    p_sh_l = np.asarray(bmap["upperarm_l"]["position"], dtype=np.float64)
    p_sh_r = np.asarray(bmap["upperarm_r"]["position"], dtype=np.float64)
    p_el_l = np.asarray(bmap["lowerarm_l"]["position"], dtype=np.float64)
    p_el_r = np.asarray(bmap["lowerarm_r"]["position"], dtype=np.float64)

    z_waist = 104.5 if not is_female else 102.0
    # True neck-collar reference anchored to neck_01 (covers FULL MetaHuman head-mesh trapezius/clavicle zone!)
    z_neck_base = float(p_n1[2]) - 1.2 * sc
    z_hem = 72.5 if not is_female else 70.0
    z_owner_cut = 118.5 if not is_female else 113.5

    # Combined anatomical upper skin cloud (Body + Head-Mesh trapezius/clavicles/neck -> ZERO scoop-neck gap!)
    full_upper_skin = np.vstack([
        pts[(pts[:, 2] >= z_waist - 4.0 * sc) & (np.abs(pts[:, 0]) <= abs(float(p_sh_l[0])) + 8.5 * sc)],
        head_cloud[head_cloud[:, 2] <= float(p_n1[2]) + 5.5 * sc],
    ])
    full_upper_kd = cKDTree(full_upper_skin)

    bi_sp5 = bmap.get("spine_05", bmap["spine_04"])["index"]
    bi_n1 = bmap["neck_01"]["index"]

    def yoke_weight_fn(q_arr):
        """Anatomical shoulder-yoke skinning: real MetaHuman clavicle/upperarm/spine weights from body_pts on shoulders,
        blending smoothly to spine_05 -> neck_01 inside the central neck cylinder & stand collar!"""
        q = np.asarray(q_arr, dtype=np.float64)
        base_w = wsampler.sample(q)
        out_w = []
        for pt, bw in zip(q, base_w):
            r_nk = math.hypot(float(pt[0]), float(pt[1]) - float(p_n1[1]))
            z_rel = float(pt[2]) - (float(p_sh_l[2]) + 1.5 * sc)
            # Only blend neck/spine_05 near the central neck ring; outer trapezius/deltoids keep 100% body clavicle weights!
            w_cen = float(smoothstep((10.5 * sc - r_nk) / (4.2 * sc))) * float(smoothstep(z_rel / (4.5 * sc)))
            if w_cen < 0.02:
                out_w.append(bw)
                continue
            w_n1_frac = 0.25 + 0.35 * float(smoothstep((float(pt[2]) - (float(p_n1[2]) - 3.2 * sc)) / (3.2 * sc)))
            acc = {int(bi): float(wt) * (1.0 - w_cen) for bi, wt in bw}
            acc[bi_sp5] = acc.get(bi_sp5, 0.0) + w_cen * (1.0 - w_n1_frac)
            acc[bi_n1] = acc.get(bi_n1, 0.0) + w_cen * w_n1_frac
            out_w.append(normalize_weights(list(acc.items())))
        return out_w

    # Unified waist-coherent torso weight sampler (matches sash, O-ring belt, pants & Slot-10 belts 1:1!)
    def w_torso_fn(q_arr):
        q = np.asarray(q_arr, dtype=np.float64)
        return blend_weights_with_unified_waist(q, wsampler.sample(q), bmap, sc=sc, mode="upper")

    def w_belt_fn(q_arr):
        q = np.asarray(q_arr, dtype=np.float64)
        return [eval_unified_waist_weights(float(pt[2]), bmap) for pt in q]

    Nu_t = 72
    ang_t = np.linspace(-math.pi, math.pi, Nu_t, endpoint=False)

    builder = GarmentBuilder()

    # =========================================================================
    # 1. LAYER 1: CONTINUOUS CONFORMAL CHARCOAL WAXED-LINEN UNDER-TUNIC (`BM_WaxedLinen`)
    #    Seamless torso + armpits + mid-bicep short sleeves (`arm_cut_frac=0.51`, sealing Kaitlin's native tee!)
    #    Tucks cleanly behind `P_sash` + `P_in_ap` (`z_bot = z_waist - 4.8*sc`) with smooth waist flare
    #    STRICTLY OUTSIDE `ue_bandit_pants` waistband (`>= 1.24*sc` outer / `>= 1.00*sc` inner) -> ZERO pants Z-fight!
    # =========================================================================
    sh_ut = _extract_conformal_garment_shell(
        body_pts=pts, body_tris=tris, body_weights=weights, bmap=bmap, h_verts=full_upper_skin, sc=sc,
        z_bot=z_waist - 4.8 * sc,
        z_neck_cut=z_neck_base,
        arm_cut_frac=0.51,
        v_cut_depth=6.2 * sc,
        v_cut_half_w=4.2 * sc,
        base_offset_cm=0.64 * sc,
        shoulder_extra_cm=0.34 * sc,
        chest_loft_cm=0.22 * sc,
        is_owner=is_owner,
        z_owner_cut=z_owner_cut,
        smooth_iters=5,
        arm_cuff_roll_cm=0.36 * sc,
        waist_flare_cm=0.62 * sc,
        waist_flare_z=z_waist,
        unify_waist=True,
    )
    _add_shell_to_builder(builder, sh_ut, "BM_WaxedLinen", "BM_DarkSuede", "BM_WaxedLinen")

    # =========================================================================
    # 2. LAYER 2: CONTINUOUS CONFORMAL OILED-LEATHER ARCHER JERKIN (`BM_OiledLeather`)
    #    Wraps torso + deltoids + short leather cap sleeves (`arm_cut_frac=0.34`) smoothly over Layer 1,
    #    flaring cleanly outside `sh_ut` & `ue_bandit_pants` at waist while keeping upper back sleek for backpacks!
    # =========================================================================
    sh_jk = _extract_conformal_garment_shell(
        body_pts=pts, body_tris=tris, body_weights=weights, bmap=bmap, h_verts=full_upper_skin, sc=sc,
        z_bot=z_waist - 2.2 * sc,
        z_neck_cut=z_neck_base,
        arm_cut_frac=0.34,
        v_cut_depth=10.5 * sc,
        v_cut_half_w=6.2 * sc,
        base_offset_cm=1.34 * sc,
        shoulder_extra_cm=0.56 * sc,
        chest_loft_cm=0.42 * sc,
        is_owner=is_owner,
        z_owner_cut=z_owner_cut,
        smooth_iters=7,
        arm_cuff_roll_cm=0.22 * sc,
        waist_flare_cm=0.44 * sc,
        waist_flare_z=z_waist,
        unify_waist=True,
    )
    _add_shell_to_builder(builder, sh_jk, "BM_OiledLeather", "BM_DarkSuede", "BM_StitchedLeather")

    yoke_lin_pts = np.zeros((0, 3), dtype=np.float64)
    yoke_lin_nrm = np.zeros((0, 3), dtype=np.float64)
    yoke_lea_pts = np.zeros((0, 3), dtype=np.float64)
    yoke_lea_nrm = np.zeros((0, 3), dtype=np.float64)

    if not is_owner:
        # ---------------------------------------------------------------------
        # 2a. V3 FULL-SHOULDER CONFORMAL YOKE + TAILORED STAND COLLAR (100% SEALING METAHUMAN HEAD-SEAM!)
        #     Ray-cast dome from interior heart core `O` over COMBINED `full_upper_skin` (body + head trapezius/clavicles!).
        #     Eliminates ALL bare shoulder skin, Kaitlin's white tank-top strap & sawtooth back-neck edges forever!
        # ---------------------------------------------------------------------
        O_core = np.array([0.0, float(p_sh_l[1]) + 0.8 * sc, float(p_sh_l[2]) - 8.2 * sc], dtype=np.float64)
        # Filter cloud to torso + clavicles + trapezius + neck + proximal deltoid caps (exclude forearms/chin)
        m_yref = (
            (full_upper_skin[:, 2] >= float(p_sh_l[2]) - 12.0 * sc)
            & (full_upper_skin[:, 2] <= float(p_n1[2]) + 4.0 * sc)
            & (np.abs(full_upper_skin[:, 0]) <= abs(float(p_sh_l[0])) + 6.6 * sc)
        )
        yref = full_upper_skin[m_yref]
        d_yref = yref - O_core
        r_yref = np.linalg.norm(d_yref, axis=1)
        th_yref = np.arccos(np.clip(d_yref[:, 2] / np.maximum(r_yref, 1e-6), -1.0, 1.0))  # 0=+Z up, pi/2=horiz
        az_yref = np.arctan2(d_yref[:, 0], d_yref[:, 1])  # 0=+Y front, +pi/2=+X left, pi=-Y back

        # Measure real skin neck-cylinder radius & upper shoulder profile for smooth theta_top(a) & R_skin(a, th)
        Nu_y, Nv_y = 72, 24
        az_y = np.linspace(-math.pi, math.pi, Nu_y, endpoint=False)
        th_grid_ref = np.linspace(0.22, 1.44, 34)
        R_dome_ref = np.zeros((Nu_y, len(th_grid_ref)), dtype=np.float64)
        for j, th_t in enumerate(th_grid_ref):
            m_th = np.abs(th_yref - th_t) <= 0.11
            if int(m_th.sum()) < 16:
                m_th = np.abs(th_yref - th_t) <= 0.20
            az_s, r_s = az_yref[m_th], r_yref[m_th]
            for i, a in enumerate(az_y):
                da = np.abs((az_s - a + math.pi) % math.tau - math.pi)
                ma = da <= 0.22
                if np.any(ma):
                    R_dome_ref[i, j] = float(np.percentile(r_s[ma], 98.8))
                else:
                    ma2 = da <= 0.42
                    R_dome_ref[i, j] = float(np.percentile(r_s[ma2], 97.5)) if np.any(ma2) else float(np.median(r_s))

        R_sm = gaussian_filter1d(R_dome_ref, sigma=1.35, axis=0, mode="wrap")
        R_sm = gaussian_filter1d(R_sm, sigma=1.10, axis=1, mode="nearest")
        R_dome_ref = np.maximum(R_dome_ref, R_sm)
        R_dome_ref = gaussian_filter1d(R_dome_ref, sigma=0.75, axis=0, mode="wrap")

        def eval_dome_r(i_az: int, th_val: float) -> float:
            return float(np.interp(th_val, th_grid_ref, R_dome_ref[i_az]))

        # Find exact theta where ray hits target neck height `z_target` along each azimuth
        def find_theta_for_z(i_az: int, z_target: float) -> float:
            best_th = 0.36
            best_err = 1e9
            for th_c in np.linspace(0.24, 1.15, 65):
                rc = eval_dome_r(i_az, th_c)
                zc = O_core[2] + rc * math.cos(th_c)
                err = abs(zc - z_target)
                if err < best_err:
                    best_err = err
                    best_th = float(th_c)
            return best_th

        # --- Layer 1B: Full-Shoulder Waxed-Linen Inner Yoke & High Neck-Base Collar (`BM_WaxedLinen`) ---
        P_yl = np.zeros((Nu_y, Nv_y, 3), dtype=np.float64)
        N_yl = np.zeros((Nu_y, Nv_y, 3), dtype=np.float64)
        P_yk = np.zeros((Nu_y, Nv_y, 3), dtype=np.float64)
        N_yk = np.zeros((Nu_y, Nv_y, 3), dtype=np.float64)

        for i, a in enumerate(az_y):
            at = abs(a)
            sa, ca = math.sin(a), math.cos(a)
            is_sh = abs(sa)  # 1 at left/right shoulder, 0 at front/back
            is_bk = max(0.0, -ca)
            is_fr = max(0.0, ca)

            # Inner Waxed-Linen top neckline: snug high side/back neck hug rising cleanly into Bandit Half-Mask!
            v_lin_dip = math.exp(-((at / 0.28) ** 2))
            side_lift = 1.45 * sc * math.sin(min(at, math.pi))
            z_top_lin = (float(p_n1[2]) - 0.7 * sc + side_lift) - (6.6 * sc) * v_lin_dip
            th_top_lin = find_theta_for_z(i, z_top_lin)
            # Tuck linen inner yoke cleanly INSIDE the outer leather yoke capelet (zero gray sliver peeking out!)
            th_bot_lin = 1.08 + 0.14 * is_sh - 0.04 * is_bk

            # Outer Oiled-Leather Stand Collar + Full-Shoulder Tailored Yoke Mantle:
            # Snug tailored stand collar around sides/back (ZERO wide gap revealing side-neck skin!), sweeping into crisp V-neck!
            v_lea_dip = math.exp(-((at / 0.38) ** 2.1))
            z_top_lea = (float(p_n1[2]) - 0.4 * sc + 0.65 * sc * is_sh) - (13.8 * sc) * v_lea_dip
            th_top_lea = find_theta_for_z(i, z_top_lea)
            # Graceful curved medieval hunter yoke contour (soft curved capelet across chest, deltoids & shoulder blades!)
            yoke_v_curve = 0.12 * (is_fr ** 1.4) + 0.10 * (is_bk ** 1.4)
            th_bot_lea = 1.14 + 0.18 * is_sh + yoke_v_curve

            for j in range(Nv_y):
                tv = j / (Nv_y - 1)  # 0 = top neck/collar edge -> 1 = lower chest/back/deltoid overlap

                # Inner Waxed-Linen Yoke point (snugger near top neck rim so it hugs neck tightly under collar!)
                th_l = th_top_lin + (th_bot_lin - th_top_lin) * (tv ** 0.96)
                d_l = np.array([math.sin(th_l) * sa, math.sin(th_l) * ca, math.cos(th_l)])
                r_l_skin = eval_dome_r(i, th_l)
                neck_hug_l = (1.0 - v_lin_dip) * float(smoothstep((0.26 - tv) / 0.26))
                trap_pad = 0.26 * sc * is_sh * math.sin(tv * math.pi)
                off_l = (0.90 - 0.34 * neck_hug_l + trap_pad - 0.24 * (tv ** 2.0) - 0.12 * is_bk * tv) * sc
                P_yl[i, j] = O_core + (r_l_skin + off_l) * d_l
                N_yl[i, j] = d_l

                # Outer Oiled-Leather Yoke + Sculpted Stand Collar point (snug tailored collar hug -> zero side gap!)
                th_k = th_top_lea + (th_bot_lea - th_top_lea) * (tv ** 0.96)
                d_k = np.array([math.sin(th_k) * sa, math.sin(th_k) * ca, math.cos(th_k)])
                r_k_skin = eval_dome_r(i, th_k)
                col_mask = (1.0 - v_lea_dip) * float(smoothstep((0.24 - tv) / 0.24))
                # Pull collar rim INWARD to hug the neck/linen collar cleanly (`-0.58*sc*col_mask`) instead of flaring wide!
                col_hug = -0.58 * sc * col_mask
                trap_pad_k = 0.36 * sc * is_sh * math.sin(tv * math.pi)
                bottom_feather = -0.34 * sc * (tv ** 2.6)
                off_k = (1.64 + trap_pad_k + col_hug + bottom_feather - 0.26 * is_bk * tv) * sc
                z_col_lift = (0.85 * sc) * col_mask
                P_yk[i, j] = O_core + (r_k_skin + off_k) * d_k + np.array([0.0, 0.0, z_col_lift])
                N_yk[i, j] = d_k

        # Smooth both yokes tangentially, then enforce HARD KDTree clearance against `full_upper_skin`!
        for arr_p, min_clr in ((P_yl, 0.56 * sc), (P_yk, 1.05 * sc)):
            arr_p[:] = gaussian_filter1d(arr_p, sigma=0.95, axis=0, mode="wrap")
            arr_p[:] = gaussian_filter1d(arr_p, sigma=0.75, axis=1, mode="nearest")
            flat_p = arr_p.reshape(-1, 3)
            d_sk, idx_sk = full_upper_kd.query(flat_p, k=1)
            too_cl = d_sk < min_clr
            if np.any(too_cl):
                push_v = unit(flat_p[too_cl] - full_upper_skin[idx_sk[too_cl]])
                flat_p[too_cl] = full_upper_skin[idx_sk[too_cl]] + push_v * (min_clr + 0.06 * sc)
            arr_p[:] = flat_p.reshape(arr_p.shape)

        # Ensure outer leather yoke stays strictly proud of inner linen yoke everywhere (`>= +0.40*sc`)!
        yl_kd = cKDTree(P_yl.reshape(-1, 3))
        yk_flat = P_yk.reshape(-1, 3)
        d_yl, idx_yl = yl_kd.query(yk_flat, k=1)
        too_in = d_yl < (0.40 * sc)
        if np.any(too_in):
            push_k = unit(yk_flat[too_in] - O_core)
            yk_flat[too_in] += push_k * ((0.44 * sc) - d_yl[too_in])[:, None]
        P_yk = yk_flat.reshape(P_yk.shape)

        # Recompute smooth outward normals directly from yoke surfaces
        for P_arr, N_arr in ((P_yl, N_yl), (P_yk, N_yk)):
            du = np.roll(P_arr, -1, axis=0) - np.roll(P_arr, 1, axis=0)
            dv = np.gradient(P_arr, axis=1)
            n_c = np.cross(dv, du)
            # Ensure outward away from O_core
            sgn_out = np.where(np.sum(n_c * (P_arr - O_core), axis=-1, keepdims=True) >= 0.0, 1.0, -1.0)
            N_arr[:] = unit(n_c * sgn_out)

        UV_y = np.stack([
            np.broadcast_to(np.linspace(0.0, 2.8, Nu_y, endpoint=False)[:, None], (Nu_y, Nv_y)),
            np.broadcast_to(np.linspace(0.0, 1.25, Nv_y)[None, :], (Nu_y, Nv_y)),
        ], axis=-1)
        builder.add_thick_grid_plate(
            P_yl, N_yl, 0.24 * sc, UV_y, "BM_WaxedLinen", yoke_weight_fn,
            wrap_u=True, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_WaxedLinen",
            rim_mat="BM_WaxedLinen", rim_edges=("v0",), rim_radius=0.14 * sc,
        )
        builder.add_thick_grid_plate(
            P_yk, N_yk, 0.28 * sc, UV_y, "BM_OiledLeather", yoke_weight_fn,
            wrap_u=True, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_StitchedLeather",
            rim_mat="BM_StitchedLeather", rim_edges=("v0", "v1"), rim_radius=0.14 * sc,
        )
        # 6 Forged oxidized-iron yoke-mantle dome rivets pinning the tailored shoulder yoke along front chest & shoulders!
        for ang_rv in (-0.65, -1.25, -2.05, 0.65, 1.25, 2.05):
            i_rv = int(np.argmin(np.abs(az_y - ang_rv)))
            j_rv = Nv_y - 3
            builder.add_rivet(P_yk[i_rv, j_rv] + N_yk[i_rv, j_rv] * (0.20 * sc), N_yk[i_rv, j_rv], radius=0.28 * sc, height=0.18 * sc, mat_name="BM_OxidizedIron", weight_fn=yoke_weight_fn)

        yoke_lin_pts = P_yl.reshape(-1, 3)
        yoke_lin_nrm = N_yl.reshape(-1, 3)
        yoke_lea_pts = P_yk.reshape(-1, 3)
        yoke_lea_nrm = N_yk.reshape(-1, 3)

        # ---------------------------------------------------------------------
        # 2a-2. CLEAN CIRCULARIZED 3D ROLLED SHORT-SLEEVE CUFF BANDS (STRICTLY ARM-ONLY VERTS -> ZERO ARMPIT SPIKES!)
        # ---------------------------------------------------------------------
        arm_pref_c = ("upperarm", "lowerarm")
        for side_c, p_sh_c, p_el_c in (("l", p_sh_l, p_el_l), ("r", p_sh_r, p_el_r)):
            ax_c = unit(p_el_c - p_sh_c)
            L_c = float(np.linalg.norm(p_el_c - p_sh_c))
            ref_c = np.array([0.0, 0.0, 1.0]) if abs(ax_c[2]) < 0.85 else np.array([0.0, 1.0, 0.0])
            ua_c = unit(ref_c - ax_c * float(np.dot(ref_c, ax_c)))
            va_c = unit(np.cross(ax_c, ua_c))

            side_arm_ids = {b["index"] for b in bmap.values() if b["name"].endswith(f"_{side_c}") and b["name"].startswith(arm_pref_c)}
            w_side_arm = np.array([sum(wt for bi, wt in wl if int(bi) in side_arm_ids) for wl in weights])
            bi_up_c = bmap[f"upperarm_{side_c}"]["index"]
            bi_tw1_c = bmap.get(f"upperarm_twist_01_{side_c}", bmap[f"upperarm_{side_c}"])["index"]
            bi_tw2_c = bmap.get(f"upperarm_twist_02_{side_c}", bmap[f"upperarm_{side_c}"])["index"]

            def w_cuff_arm(q_arr, _sh=p_sh_c, _ax=ax_c, _L=L_c, _u=bi_up_c, _t1=bi_tw1_c, _t2=bi_tw2_c):
                q_np = np.asarray(q_arr, dtype=np.float64)
                sv = (q_np - _sh) @ _ax
                return [
                    normalize_weights([(_u, 1.0 - 0.50 * float(np.clip(s / max(_L, 1e-6), 0.0, 1.0))),
                                       (_t1, 0.32 * float(np.clip(s / max(_L, 1e-6), 0.0, 1.0))),
                                       (_t2, 0.18 * float(np.clip(s / max(_L, 1e-6), 0.0, 1.0)))])
                    for s in sv
                ]

            rel_b = pts - p_sh_c
            s_b = rel_b @ ax_c
            perp_b = rel_b - np.outer(s_b, ax_c)
            r_b = np.linalg.norm(perp_b, axis=1)
            # STRICT real-arm filter (`w_side_arm > 0.72` & `r_b <= 7.6*sc`) -> ZERO ribcage/armpit vertices ever included!
            m_arm_c = (s_b >= 0.28 * L_c) & (s_b <= 0.62 * L_c) & (r_b <= 7.6 * sc) & (w_side_arm > 0.72)
            as_b = s_b[m_arm_c]
            aa_b = np.arctan2(perp_b[m_arm_c] @ va_c, perp_b[m_arm_c] @ ua_c)
            ar_b = r_b[m_arm_c]

            Nu_cf = 36
            th_cf = np.linspace(-math.pi, math.pi, Nu_cf, endpoint=False)

            def build_cuff_band(s0_f, s1_f, pad_cm, roll_cm, mat_c, rim_c):
                Nv_cf = 8
                s_arr = np.linspace(s0_f * L_c, s1_f * L_c, Nv_cf)
                R_cf = np.zeros((Nu_cf, Nv_cf), dtype=np.float64)
                for j, sj in enumerate(s_arr):
                    mj = np.abs(as_b - sj) <= 2.4 * sc
                    if int(mj.sum()) < 8:
                        R_cf[:, j] = 5.4 * sc
                        continue
                    aj, rj = aa_b[mj], ar_b[mj]
                    for i, th in enumerate(th_cf):
                        da = np.abs((aj - th + math.pi) % math.tau - math.pi)
                        ma = da <= 0.34
                        R_cf[i, j] = float(np.percentile(rj[ma], 96.5)) if np.any(ma) else float(np.median(rj))
                R_cf = gaussian_filter1d(R_cf, sigma=1.4, axis=0, mode="wrap")
                R_cf = gaussian_filter1d(R_cf, sigma=0.9, axis=1, mode="nearest")
                P_cf = np.zeros((Nu_cf, Nv_cf, 3), dtype=np.float64)
                N_cf = np.zeros((Nu_cf, Nv_cf, 3), dtype=np.float64)
                for j, sj in enumerate(s_arr):
                    tv = j / (Nv_cf - 1)
                    roll = roll_cm * math.sin(tv * math.pi)
                    ctr = p_sh_c + sj * ax_c
                    for i, th in enumerate(th_cf):
                        dr = math.cos(th) * ua_c + math.sin(th) * va_c
                        P_cf[i, j] = ctr + (R_cf[i, j] + pad_cm + roll) * dr
                        N_cf[i, j] = dr
                UV_cf = np.stack([(np.broadcast_to(th_cf[:, None], (Nu_cf, Nv_cf)) + math.pi) / math.tau * 2.0, np.broadcast_to(np.linspace(0.0, 0.55, Nv_cf)[None, :], (Nu_cf, Nv_cf))], axis=-1)
                builder.add_thick_grid_plate(
                    P_cf, N_cf, 0.22 * sc, UV_cf, mat_c, w_cuff_arm,
                    wrap_u=True, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name=rim_c,
                    rim_mat=rim_c, rim_edges=("v1",), rim_radius=0.17 * sc,
                )

            # Strictly mid-bicep rolled waxed-linen cuff (`0.40..0.53`, well below armpit crease, seals Kaitlin's tee cleanly!)
            build_cuff_band(0.40, 0.53, 0.80 * sc, 0.34 * sc, "BM_WaxedLinen", "BM_WaxedLinen")
            # Strictly mid-upperarm stitched leather cap-sleeve hem (`0.31..0.38`, zero armpit crease overlap!)
            build_cuff_band(0.31, 0.38, 1.48 * sc, 0.18 * sc, "BM_StitchedLeather", "BM_StitchedLeather")

    # Build UNIFIED shell KDTrees (torso + closed full-shoulder yoke!) for ALL chest/shoulder hardware projection!
    uni_ut_pts = np.vstack([sh_ut["p_out"], yoke_lin_pts]) if len(yoke_lin_pts) else sh_ut["p_out"]
    uni_ut_nrm = np.vstack([sh_ut["n_out"], yoke_lin_nrm]) if len(yoke_lin_nrm) else sh_ut["n_out"]
    uni_jk_pts = np.vstack([sh_jk["p_out"], yoke_lea_pts]) if len(yoke_lea_pts) else sh_jk["p_out"]
    uni_jk_nrm = np.vstack([sh_jk["n_out"], yoke_lea_nrm]) if len(yoke_lea_nrm) else sh_jk["n_out"]

    m_jk_torso = np.abs(uni_jk_pts[:, 0]) <= 16.5 * sc
    jk_t_pts = uni_jk_pts[m_jk_torso]
    jk_t_nrm = uni_jk_nrm[m_jk_torso]
    jk_torso_kd = cKDTree(jk_t_pts)
    jk_kd = cKDTree(uni_jk_pts)
    ut_kd = cKDTree(uni_ut_pts)

    def project_to_shell(kd, s_pts, s_nrms, q_pt, offset_cm=0.0):
        _, idx = kd.query(q_pt, k=min(6, len(s_pts)))
        p_s = s_pts[idx].mean(axis=0)
        n_s = unit(s_nrms[idx].mean(axis=0))
        return p_s + n_s * offset_cm, n_s

    def enforce_surface_clearance(pts_arr, nrm_arr, kd, s_pts, s_nrms, min_off_cm):
        """Post-smooth hard clearance guarantee so chest straps & baldric NEVER sink into Kaitlin's bust or chest flap!"""
        out_p = pts_arr.copy()
        out_n = nrm_arr.copy()
        for k_i in range(len(out_p)):
            _, idx = kd.query(out_p[k_i], k=min(6, len(s_pts)))
            p_s = s_pts[idx].mean(axis=0)
            n_s = unit(s_nrms[idx].mean(axis=0))
            signed_d = float(np.dot(out_p[k_i] - p_s, n_s))
            if signed_d < min_off_cm:
                out_p[k_i] = out_p[k_i] + n_s * (min_off_cm - signed_d)
            out_n[k_i] = n_s
        return out_p, out_n

    if not is_owner:
        # ---------------------------------------------------------------------
        # 2b. V-NECK LACING RIG (8 Forged Iron Grommets + 3-Tier Criss-Cross Rawhide Cord + Hanging Knot Tips!)
        #     Anchored strictly inside the visible open V-neck window of `P_yk` on top of `P_yl`!
        # ---------------------------------------------------------------------
        z_v0 = float(p_n1[2]) - 11.8 * sc
        z_v1 = float(p_n1[2]) - 6.0 * sc
        e_l_pts, e_r_pts = [], []
        for k_l in range(4):
            fk = k_l / 3.0
            zk = z_v0 + fk * (z_v1 - z_v0)
            xw = (1.35 + 1.85 * fk) * sc
            ql = np.array([+xw, float(p_n1[1]) + 18.0 * sc, zk])
            qr = np.array([-xw, float(p_n1[1]) + 18.0 * sc, zk])
            pl, nl = project_to_shell(ut_kd, uni_ut_pts, uni_ut_nrm, ql, offset_cm=0.34 * sc)
            pr, nr = project_to_shell(ut_kd, uni_ut_pts, uni_ut_nrm, qr, offset_cm=0.34 * sc)
            builder.add_eyelet_ring(pl, nl, 0.26 * sc, 0.085 * sc, "BM_OxidizedIron", wsampler.sample)
            builder.add_eyelet_ring(pr, nr, 0.26 * sc, 0.085 * sc, "BM_OxidizedIron", wsampler.sample)
            e_l_pts.append((pl, nl))
            e_r_pts.append((pr, nr))
        for k_l in range(3):
            pl0, nl0 = e_l_pts[k_l]
            pr0, nr0 = e_r_pts[k_l]
            pl1, nl1 = e_l_pts[k_l + 1]
            pr1, nr1 = e_r_pts[k_l + 1]
            mid_a = 0.5 * (pl0 + pr1) + unit(nl0 + nr1) * (0.34 * sc)
            mid_b = 0.5 * (pr0 + pl1) + unit(nr0 + nl1) * (0.34 * sc)
            builder.add_tube(np.vstack([pl0 + nl0 * (0.10 * sc), mid_a, pr1 + nr1 * (0.10 * sc)]), 0.125 * sc, "BM_RawhideCord", wsampler.sample, n_sides=6, closed=False, ref_up=nl0, uv_scale=3.5)
            builder.add_tube(np.vstack([pr0 + nr0 * (0.10 * sc), mid_b, pl1 + nl1 * (0.10 * sc)]), 0.125 * sc, "BM_RawhideCord", wsampler.sample, n_sides=6, closed=False, ref_up=nr0, uv_scale=3.5)
        p_vk, n_vk = project_to_shell(ut_kd, uni_ut_pts, uni_ut_nrm, np.array([0.0, float(p_n1[1]) + 20.0 * sc, z_v0 - 0.6 * sc]), offset_cm=0.44 * sc)
        builder.add_rivet(p_vk, n_vk, radius=0.38 * sc, height=0.28 * sc, mat_name="BM_RawhideCord", weight_fn=wsampler.sample)
        for s_ag in (-1.0, 1.0):
            p_end, _ = project_to_shell(ut_kd, uni_ut_pts, uni_ut_nrm, p_vk + np.array([s_ag * 1.05 * sc, 2.0 * sc, -3.2 * sc]), offset_cm=0.44 * sc)
            p_mid = 0.5 * (p_vk + p_end) + n_vk * (0.18 * sc)
            builder.add_tube(np.vstack([p_vk, p_mid, p_end]), 0.11 * sc, "BM_RawhideCord", wsampler.sample, n_sides=6, closed=False, ref_up=n_vk, uv_scale=3.0)
            builder.add_tube(np.vstack([p_end, p_end + np.array([s_ag * 0.12 * sc, 0.0, -0.75 * sc])]), 0.14 * sc, "BM_OxidizedIron", wsampler.sample, n_sides=6, closed=False, ref_up=n_vk)

        # ---------------------------------------------------------------------
        # 2c. SCULPTED ASYMMETRIC CROSS-WRAP CHEST LAPEL FLAP + 3 HORIZONTAL RIB BUCKLE-TABS!
        #     Higher grid density (24x22) + post-smooth clearance against UNIFIED chest surface -> ZERO sinking on Kaitlin's bust!
        # ---------------------------------------------------------------------
        Nu_fl, Nv_fl = 24, 22
        P_fl = np.zeros((Nu_fl, Nv_fl, 3), dtype=np.float64)
        N_fl = np.zeros((Nu_fl, Nv_fl, 3), dtype=np.float64)
        z_fl_bot = z_waist + (2.3 if is_female else 1.8) * sc
        z_fl_top = float(p_n1[2]) - 11.2 * sc
        for j in range(Nv_fl):
            tv = j / (Nv_fl - 1)
            zj = z_fl_bot + (z_fl_top - z_fl_bot) * tv
            x_left = (11.2 + 1.2 * tv) * sc
            x_right = (-8.8 + 11.8 * (tv ** 1.05)) * sc
            for i in range(Nu_fl):
                tu = i / (Nu_fl - 1)
                xq = x_right + (x_left - x_right) * tu
                p_s, n_s = project_to_shell(jk_torso_kd, jk_t_pts, jk_t_nrm, np.array([xq, float(p_n1[1]) + 26.0 * sc, zj]), offset_cm=0.46 * sc)
                P_fl[i, j] = p_s
                N_fl[i, j] = n_s
        for ax_s in (0, 1):
            P_fl = gaussian_filter1d(P_fl, sigma=0.7, axis=ax_s, mode="nearest")
        p_fl_flat, n_fl_flat = enforce_surface_clearance(P_fl.reshape(-1, 3), N_fl.reshape(-1, 3), jk_torso_kd, jk_t_pts, jk_t_nrm, 0.42 * sc)
        P_fl = p_fl_flat.reshape(P_fl.shape)
        N_fl = n_fl_flat.reshape(N_fl.shape)
        UV_fl = np.stack([np.linspace(0.0, 1.3, Nu_fl)[:, None] * np.ones((1, Nv_fl)), np.linspace(0.0, 1.5, Nv_fl)[None, :] * np.ones((Nu_fl, 1))], axis=-1)
        builder.add_thick_grid_plate(
            P_fl, N_fl, 0.28 * sc, UV_fl, "BM_OiledLeather", w_torso_fn,
            wrap_u=False, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_StitchedLeather",
            rim_mat="BM_StitchedLeather", rim_edges=("u0", "v0"), rim_radius=0.14 * sc,
        )

        # Build UNIFIED Front-Chest Target KDTree INCLUDING `P_fl` outer face so ALL buckles & baldric ride cleanly ON TOP!
        chest_outer_pts = np.vstack([jk_t_pts, p_fl_flat])
        chest_outer_nrm = np.vstack([jk_t_nrm, n_fl_flat])
        chest_outer_kd = cKDTree(chest_outer_pts)

        # 3 Horizontal Leather Rib Buckle-Tab Closures with Forged Iron Roller Buckles along the diagonal lapel seam!
        for tv_tab in (0.20, 0.48, 0.75):
            zt = z_fl_bot + (z_fl_top - z_fl_bot) * tv_tab
            x_edge = (-8.8 + 11.8 * (tv_tab ** 1.05)) * sc
            pts_tab, nrm_tab = [], []
            for dx in np.linspace(-3.8 * sc, 3.6 * sc, 11):
                ps, ns = project_to_shell(chest_outer_kd, chest_outer_pts, chest_outer_nrm, np.array([x_edge + dx, float(p_n1[1]) + 26.0 * sc, zt]), offset_cm=0.40 * sc)
                ps[2] = zt  # keep all 3 buckle straps crisp & truly horizontal!
                pts_tab.append(ps)
                nrm_tab.append(ns)
            pts_tab = gaussian_filter1d(np.asarray(pts_tab), sigma=0.65, axis=0, mode="nearest")
            nrm_tab = unit(gaussian_filter1d(np.asarray(nrm_tab), sigma=0.65, axis=0, mode="nearest"))
            pts_tab, nrm_tab = enforce_surface_clearance(pts_tab, nrm_tab, chest_outer_kd, chest_outer_pts, chest_outer_nrm, 0.36 * sc)
            builder.add_strap_with_buckle(
                pts_tab, nrm_tab,
                width=1.55 * sc, thickness=0.22 * sc, weight_fn=w_torso_fn,
                buckle_at=0.50, strap_mat="BM_OiledLeather", buckle_mat="BM_OxidizedIron",
                closed=False, rivets=True,
            )

        # ---------------------------------------------------------------------
        # 2d. CURVED CONFORMAL OUTER-DELTOID LAYERED LEATHER PAULDRON CAPS (+ 4 Iron Rivets/Side!)
        #     Hugs strictly the outer deltoid dome below the shoulder yoke (NEVER touches the neck collar!)
        # ---------------------------------------------------------------------
        for side, sgn, p_sh, p_el in (("l", 1.0, p_sh_l, p_el_l), ("r", -1.0, p_sh_r, p_el_r)):
            Nu_m, Nv_m = 14, 12
            P_m = np.zeros((Nu_m, Nv_m, 3), dtype=np.float64)
            N_m = np.zeros((Nu_m, Nv_m, 3), dtype=np.float64)
            for i in range(Nu_m):
                tu = i / (Nu_m - 1)  # 0 = acromion crest -> 1 = mid-deltoid cap hem
                for j in range(Nv_m):
                    tv = (j / (Nv_m - 1)) * 2.0 - 1.0  # -1 = back deltoid -> +1 = front deltoid
                    fb_span = (4.2 + 2.6 * math.sin(tu * 0.85 * math.pi)) * sc
                    x_q = sgn * ((abs(float(p_sh[0])) + 0.4 * sc) * (1.0 - tu) + (abs(float(p_sh[0])) + 6.8 * sc) * tu)
                    z_q = (float(p_sh[2]) + 3.0 * sc) * (1.0 - tu) + (float(p_sh[2]) - 5.2 * sc) * tu - 1.8 * sc * (tv * tv)
                    y_q = float(p_sh[1]) + tv * fb_span
                    off_m = (0.28 + 0.16 * math.sin(tu * math.pi)) * sc
                    p_s, n_s = project_to_shell(jk_kd, uni_jk_pts, uni_jk_nrm, np.array([x_q, y_q, z_q]), offset_cm=off_m)
                    P_m[i, j] = p_s
                    N_m[i, j] = n_s
            for axis_i in (0, 1):
                P_m = gaussian_filter1d(P_m, sigma=0.75, axis=axis_i, mode="nearest")
            pm_flat, nm_flat = enforce_surface_clearance(P_m.reshape(-1, 3), N_m.reshape(-1, 3), jk_kd, uni_jk_pts, uni_jk_nrm, 0.28 * sc)
            P_m = pm_flat.reshape(P_m.shape)
            N_m = nm_flat.reshape(N_m.shape)
            UV_m = np.stack([np.linspace(0.0, 1.0, Nu_m)[:, None] * np.ones((1, Nv_m)), np.linspace(0.0, 1.0, Nv_m)[None, :] * np.ones((Nu_m, 1))], axis=-1)
            builder.add_thick_grid_plate(
                P_m, N_m, 0.26 * sc, UV_m, "BM_StitchedLeather", yoke_weight_fn,
                wrap_u=False, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_OiledLeather",
                rim_mat="BM_OiledLeather", rim_edges=("u0", "u1", "v0", "v1"), rim_radius=0.13 * sc,
            )
            for ii, jj in ((2, 2), (2, Nv_m - 3), (Nu_m - 3, 2), (Nu_m - 3, Nv_m - 3)):
                builder.add_rivet(P_m[ii, jj] + N_m[ii, jj] * (0.20 * sc), N_m[ii, jj], radius=0.26 * sc, height=0.17 * sc, mat_name="BM_OxidizedIron", weight_fn=yoke_weight_fn)

        # ---------------------------------------------------------------------
        # 2e. SMOOTH STRAIGHT 45-DEGREE DIAGONAL CROSS-BODY ARCHER BALDRIC HARNESS
        #     Sweeps OVER the real right shoulder ridge (`O_core` shoulder pass -> ZERO collarbone elbow kink!),
        #     hugs Kaitlin's bust cleanly (`n_b=96` + bust clearance), tucks under left O-ring waist belt!
        # ---------------------------------------------------------------------
        n_b = 96
        c_bal = np.zeros((n_b, 3), dtype=np.float64)
        n_bal = np.zeros((n_b, 3), dtype=np.float64)
        is_fr_arr = np.zeros(n_b, dtype=np.float64)
        z_sh_crest = float(p_sh_r[2]) + 4.2 * sc
        z_lo_b = z_waist + (1.4 if is_female else 0.9) * sc
        x_sh_r = -11.8 * sc  # sits cleanly mid-shoulder well outside the stand collar!
        a_bot = +0.58        # left front-side hip
        for k in range(n_b):
            tk = k / n_b
            if tk < 0.5:
                u_f = tk / 0.5
                a_k = (-0.50 * math.pi) * (1.0 - u_f) + a_bot * u_f
                w_crest = math.exp(-((u_f / 0.22) ** 2))
                z_k = z_sh_crest * (1.0 - u_f) + z_lo_b * u_f
                q_ray = np.array([
                    x_sh_r * w_crest + (15.5 * sc * math.sin(a_k)) * (1.0 - w_crest),
                    (float(p_sh_r[1]) + 2.2 * sc) * w_crest + (float(p_n1[1]) + 1.0 * sc + 15.5 * sc * math.cos(a_k)) * (1.0 - w_crest),
                    z_k + 4.8 * sc * w_crest,
                ])
                is_fr = max(0.0, math.cos(a_k)) * (1.0 - w_crest) + 0.65 * w_crest
            else:
                u_b = (tk - 0.5) / 0.5
                a_k = a_bot + (1.50 * math.pi - a_bot) * u_b
                a_k = ((a_k + math.pi) % math.tau) - math.pi
                w_crest = math.exp(-(((1.0 - u_b) / 0.22) ** 2))
                z_k = z_lo_b * (1.0 - u_b) + z_sh_crest * u_b
                q_ray = np.array([
                    x_sh_r * w_crest + (15.5 * sc * math.sin(a_k)) * (1.0 - w_crest),
                    (float(p_sh_r[1]) - 1.8 * sc) * w_crest + (float(p_n1[1]) + 1.0 * sc + 15.5 * sc * math.cos(a_k)) * (1.0 - w_crest),
                    z_k + 4.8 * sc * w_crest,
                ])
                is_fr = 0.45 * w_crest
            is_fr_arr[k] = is_fr
            bust_extra = (0.48 * sc * is_fr) if (is_female and tk < 0.36) else 0.0
            off_b = (0.24 + 0.30 * is_fr) * sc + bust_extra
            ps, ns = project_to_shell(chest_outer_kd, chest_outer_pts, chest_outer_nrm, q_ray, offset_cm=off_b)
            c_bal[k] = ps
            n_bal[k] = ns
        c_bal = gaussian_filter1d(c_bal, sigma=1.45, axis=0, mode="wrap")
        n_bal = unit(gaussian_filter1d(n_bal, sigma=1.45, axis=0, mode="wrap"))
        for k in range(n_b):
            bust_min = (0.46 * sc * is_fr_arr[k]) if (is_female and (k / n_b) < 0.36) else 0.0
            min_c = (0.28 + 0.24 * is_fr_arr[k]) * sc + bust_min
            c_bal[k:k+1], n_bal[k:k+1] = enforce_surface_clearance(c_bal[k:k+1], n_bal[k:k+1], chest_outer_kd, chest_outer_pts, chest_outer_nrm, min_c)
        c_bal = gaussian_filter1d(c_bal, sigma=0.55, axis=0, mode="wrap")
        for k in range(n_b):
            bust_min = (0.42 * sc * is_fr_arr[k]) if (is_female and (k / n_b) < 0.36) else 0.0
            min_c = (0.24 + 0.22 * is_fr_arr[k]) * sc + bust_min
            c_bal[k:k+1], n_bal[k:k+1] = enforce_surface_clearance(c_bal[k:k+1], n_bal[k:k+1], chest_outer_kd, chest_outer_pts, chest_outer_nrm, min_c)
        builder.add_strap_with_buckle(
            c_bal, n_bal, width=2.55 * sc, thickness=0.22 * sc, weight_fn=w_torso_fn,
            buckle_at=0.20, strap_mat="BM_StitchedLeather", buckle_mat="BM_OxidizedIron",
            closed=True, rivets=True,
        )
        # 3 compact stitched leather utility/bow-wax loops + riveted oxidized-iron D-ring on front-chest baldric!
        for k_lp in (22, 27, 31):
            p_lp = c_bal[k_lp] + n_bal[k_lp] * (0.24 * sc)
            n_lp = n_bal[k_lp]
            t_lp = unit(c_bal[(k_lp + 1) % n_b] - c_bal[(k_lp - 1) % n_b])
            w_lp = unit(np.cross(n_lp, t_lp))
            lp_curve = np.array([
                p_lp + w_lp * (u_w * 1.40 * sc) + n_lp * (0.40 * sc * math.cos(u_w * 0.5 * math.pi))
                for u_w in np.linspace(-1.0, 1.0, 7)
            ])
            builder.add_tube(lp_curve, 0.21 * sc, "BM_OiledLeather", w_torso_fn, n_sides=6, closed=False, ref_up=n_lp)
        p_dr = c_bal[36] + n_bal[36] * (0.35 * sc)
        builder.add_eyelet_ring(p_dr, n_bal[36], radius=0.80 * sc, tube_r=0.16 * sc, mat_name="BM_OxidizedIron", weight_fn=w_torso_fn, segs=16)

    # =========================================================================
    # 3. LAYER 3: CONFORMAL HOURGLASS-FITTED CHARCOAL WAXED-LINEN WAIST UNDER-SASH (`BM_WaxedLinen`)
    #    Built strictly proud of flared `sh_jk` (zero jerkin/sash collision!) with UNIFIED waist weights!
    # =========================================================================
    Nv_sk = 18
    z_sk = np.linspace(z_waist, z_hem, Nv_sk)
    cx_s, cy_s, R_s = _eval_polar_torso_surface(pts, z_sk, ang_t, z_hem, z_waist, pad_cm=2.38 * sc)
    for i in range(Nu_t):
        for j in range(1, Nv_sk):
            R_s[i, j] = max(R_s[i, j], R_s[i, j - 1] + 0.19 * sc)
    R_s = gaussian_filter1d(R_s, sigma=1.8, axis=0, mode="wrap")

    Nv_sash = 10
    z_sash = np.linspace(z_waist - 3.6 * sc, z_waist + 3.2 * sc, Nv_sash)
    cx_sa, cy_sa, R_sa = _eval_polar_torso_surface(pts, z_sash, ang_t, z_waist - 4.0 * sc, z_waist + 4.0 * sc, pad_cm=2.08 * sc)
    P_sash = np.zeros((Nu_t, Nv_sash, 3), dtype=np.float64)
    N_sash = np.zeros((Nu_t, Nv_sash, 3), dtype=np.float64)
    for j, zs in enumerate(z_sash):
        tv = j / (Nv_sash - 1)
        pleat = 0.16 * sc * (0.5 + 0.5 * math.sin(tv * 2.5 * math.tau))
        # Taper top rim smoothly onto flared jerkin -> ZERO floating bucket gap AND ZERO jerkin poke-through!
        taper = -0.14 * sc * (tv ** 1.8) + 0.12 * sc * math.sin(tv * math.pi)
        for i, a in enumerate(ang_t):
            d_r = np.array([math.sin(a), math.cos(a), 0.0])
            r_ij = R_sa[i, j] + taper + pleat + 0.08 * sc * math.sin(a * 2.0 + tv * 4.0)
            P_sash[i, j] = np.array([cx_sa[j], cy_sa[j], zs]) + r_ij * d_r
            N_sash[i, j] = d_r
    # Enforce hard positive clearance >= +0.16*sc over `sh_jk` outer face everywhere on sash!
    ps_flat = P_sash.reshape(-1, 3)
    ns_flat = N_sash.reshape(-1, 3)
    _, idx_jk_s = jk_torso_kd.query(ps_flat, k=4)
    jk_p_s = jk_t_pts[idx_jk_s].mean(axis=1)
    jk_n_s = unit(jk_t_nrm[idx_jk_s].mean(axis=1))
    sd_jk = np.sum((ps_flat - jk_p_s) * jk_n_s, axis=1)
    need_s = sd_jk < (0.18 * sc)
    if np.any(need_s):
        ps_flat[need_s] += ns_flat[need_s] * ((0.22 * sc) - sd_jk[need_s])[:, None]
    P_sash = gaussian_filter1d(ps_flat.reshape(P_sash.shape), sigma=0.8, axis=0, mode="wrap")
    UV_sash = np.stack([(np.broadcast_to(ang_t[:, None], (Nu_t, Nv_sash)) + math.pi) / math.tau * 3.2, np.broadcast_to(np.linspace(0.0, 0.85, Nv_sash), (Nu_t, Nv_sash))], axis=-1)
    builder.add_thick_grid_plate(
        P_sash, N_sash, 0.22 * sc, UV_sash, "BM_WaxedLinen", w_belt_fn,
        wrap_u=True, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_WaxedLinen",
    )

    # =========================================================================
    # 4. 2-TIER LAYERED 4-PANEL SPLIT TASSETS (Inner Linen Hip Apron + Outer Double-Stitched Leather
    #    Skirt Panels + Overlapping Upper Hip-Fauld Plates with Corner Iron Rivets!)
    # =========================================================================
    panel_specs = [
        ("FL",  0.045 * math.pi,  0.480 * math.pi, "l"),
        ("BL",  0.520 * math.pi,  0.955 * math.pi, "l"),
        ("FR", -0.480 * math.pi, -0.045 * math.pi, "r"),
        ("BR", -0.955 * math.pi, -0.520 * math.pi, "r"),
    ]
    for pname, a0, a1, pside in panel_specs:
        Nu_p = 18
        a_p = np.linspace(a0, a1, Nu_p)
        w_pan_fn = lambda q, ps=pside: _eval_split_skirt_weights(q, bmap, z_waist, z_hem, side_hint=ps, sc=sc)

        # 4a. Inner Charcoal Waxed-Linen Hip Under-Apron Panel (sits -0.48 cm inside outer leather, cleanly outside pants!)
        P_in_ap = np.zeros((Nu_p, Nv_sk, 3), dtype=np.float64)
        N_in_ap = np.zeros((Nu_p, Nv_sk, 3), dtype=np.float64)
        P_pan = np.zeros((Nu_p, Nv_sk, 3), dtype=np.float64)
        N_pan = np.zeros((Nu_p, Nv_sk, 3), dtype=np.float64)
        for j in range(Nv_sk):
            t_d = j / max(Nv_sk - 1, 1)
            flare_add = 1.75 * sc * (t_d ** 1.32)
            a_mid = 0.5 * (a0 + a1)
            for i, a_raw in enumerate(a_p):
                a_use = a_mid + (a_raw - a_mid) * (0.94 + 0.06 * (1.0 - t_d))
                u_f = ((a_use + math.pi) % math.tau) / math.tau * Nu_t
                i0 = int(math.floor(u_f)) % Nu_t
                i1 = (i0 + 1) % Nu_t
                fu = u_f - math.floor(u_f)
                r_base = R_s[i0, j] * (1.0 - fu) + R_s[i1, j] * fu
                wave = 0.24 * sc * math.sin(2.0 * math.pi * (i / max(Nu_p - 1, 1))) * t_d
                # Subtle front-thigh crouch drape ease on anterior panels (`cos(a) > 0`) -> ZERO crouch thigh poke!
                front_ease = 0.52 * sc * max(0.0, math.cos(a_use)) * math.sin(t_d * math.pi)
                r_ij = r_base + flare_add + wave + front_ease
                d_r = np.array([math.sin(a_use), math.cos(a_use), 0.0])
                P_pan[i, j] = np.array([cx_s[j], cy_s[j], z_sk[j]]) + r_ij * d_r
                N_pan[i, j] = unit(d_r + np.array([0.0, 0.0, 0.08 * t_d]))
                P_in_ap[i, j] = np.array([cx_s[j], cy_s[j], z_sk[j] - 0.8 * sc - 1.2 * sc * t_d]) + (r_ij - 0.48 * sc) * d_r
                N_in_ap[i, j] = N_pan[i, j]

        UV_ap = np.stack([np.linspace(0.0, 1.4, Nu_p)[:, None] * np.ones((1, Nv_sk)), np.linspace(0.0, 1.4, Nv_sk)[None, :] * np.ones((Nu_p, 1))], axis=-1)
        builder.add_thick_grid_plate(
            P_in_ap, N_in_ap, 0.18 * sc, UV_ap, "BM_WaxedLinen", w_pan_fn,
            wrap_u=False, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_WaxedLinen",
        )

        # 4b. Outer Thick Double-Stitched Leather Lower Tasset Skirt Panel
        UV_pan = np.stack([
            np.linspace(0.0, 1.2, Nu_p)[:, None] * np.ones((1, Nv_sk)),
            np.linspace(0.95, 0.02, Nv_sk)[None, :] * np.ones((Nu_p, 1)),
        ], axis=-1)
        builder.add_thick_grid_plate(
            P_pan, N_pan, 0.34 * sc, UV_pan, "BM_StitchedLeather", w_pan_fn,
            wrap_u=False, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_OiledLeather",
            rim_mat="BM_OiledLeather", rim_edges=("v1", "u0", "u1"), rim_radius=0.14 * sc,
        )

        # 4c. Tier-2 Overlapping Upper Hip-Fauld Leather Plate (tucks neatly under `c_belt`, +0.38 cm proud + corner rivets!)
        Nv_fa = 8
        P_fa = P_pan[:, :Nv_fa, :].copy()
        N_fa = N_pan[:, :Nv_fa, :].copy()
        for j in range(Nv_fa):
            tv_f = j / (Nv_fa - 1)
            for i in range(Nu_p):
                tu_f = (i / (Nu_p - 1)) * 2.0 - 1.0
                arch_drop = 1.4 * sc * (1.0 - tu_f * tu_f) * (tv_f ** 1.4)
                P_fa[i, j] += N_fa[i, j] * (0.34 * sc) + np.array([0.0, 0.0, -0.85 * sc - arch_drop])
        UV_fa = np.stack([
            np.linspace(0.0, 1.2, Nu_p)[:, None] * np.ones((1, Nv_fa)),
            np.linspace(0.92, 0.04, Nv_fa)[None, :] * np.ones((Nu_p, 1)),
        ], axis=-1)
        builder.add_thick_grid_plate(
            P_fa, N_fa, 0.28 * sc, UV_fa, "BM_StitchedLeather", w_pan_fn,
            wrap_u=False, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_OiledLeather",
            rim_mat="BM_OiledLeather", rim_edges=("v1",), rim_radius=0.12 * sc,
        )
        # 2 forged oxidized-iron reinforcement rivets near the lower corners of each upper hip-fauld plate!
        for i_rv in (2, Nu_p - 3):
            builder.add_rivet(P_fa[i_rv, Nv_fa - 2] + N_fa[i_rv, Nv_fa - 2] * (0.20 * sc), N_fa[i_rv, Nv_fa - 2], radius=0.28 * sc, height=0.18 * sc, mat_name="BM_OxidizedIron", weight_fn=w_pan_fn)

    # =========================================================================
    # 5. HEAVY BEVELED WAIST BELT + FORGED IRON O-RING BUCKLE + KEEPER + METAL-TIPPED TONGUE
    #    + DOUBLE BRAIDED RAWHIDE CORD + BELT-LOOPED 3D POUCH + IRON-MOUNTED DAGGER & SHEATH
    #    ALL strictly sharing `eval_unified_waist_weights` across waist -> ZERO shear in AimUp / Twist / Crouch!
    # =========================================================================
    z_belt_c = z_waist + (1.25 if is_female else 0.70) * sc
    a_belt = np.linspace(-math.pi, math.pi, 64, endpoint=False)
    # Hug snugly right onto `P_sash` / `P_fa` (0.00 mm rear crouch rim gap!)
    r_belt = np.interp(a_belt, ang_t, R_s[:, 0]) + 0.48 * sc
    c_belt = np.column_stack([cx_s[0] + r_belt * np.sin(a_belt), cy_s[0] + r_belt * np.cos(a_belt), np.full_like(a_belt, z_belt_c)])
    n_belt = unit(np.column_stack([np.sin(a_belt), np.cos(a_belt), np.zeros_like(a_belt)]))
    builder.add_strap_with_buckle(
        c_belt, n_belt, width=4.00 * sc, thickness=0.38 * sc, weight_fn=w_belt_fn,
        buckle_at=0.50, strap_mat="BM_StitchedLeather", buckle_mat="BM_OxidizedIron",
        closed=True, rivets=True, o_ring=True,
    )
    # Leather belt keeper loop beside O-ring buckle
    i_kp = int(np.argmin(np.abs(a_belt - (-0.085 * math.pi))))
    p_kp, n_kp = c_belt[i_kp] + n_belt[i_kp] * (0.42 * sc), n_belt[i_kp]
    kp_curve = np.array([p_kp + np.array([0.0, 0.0, dz * sc]) + n_kp * (0.18 * sc * math.cos(dz / 2.25 * 0.5 * math.pi)) for dz in np.linspace(-2.20, 2.20, 7)])
    builder.add_tube(kp_curve, 0.27 * sc, "BM_OiledLeather", w_belt_fn, n_sides=6, closed=False, ref_up=n_kp)

    # Hanging riveted belt tongue with forged oxidized-iron strap-end chape!
    t_tg = np.linspace(0.0, 1.0, 12)
    a_tg = -0.105 - 0.02 * t_tg
    z_tg = (z_waist - 0.6 * sc) - 14.5 * sc * t_tg
    c_tg = np.zeros((12, 3), dtype=np.float64)
    n_tg = np.zeros((12, 3), dtype=np.float64)
    for k in range(12):
        j_k = int(np.clip(np.searchsorted(-z_sk, -z_tg[k]), 0, Nv_sk - 1))
        i_k = int(np.argmin(np.abs(ang_t - a_tg[k])))
        r_k = R_s[i_k, j_k] + 1.75 * sc * ((j_k / max(Nv_sk - 1, 1)) ** 1.32) + 0.86 * sc
        d_r = np.array([math.sin(a_tg[k]), math.cos(a_tg[k]), 0.0])
        c_tg[k] = np.array([cx_s[j_k], cy_s[j_k], z_tg[k]]) + r_k * d_r
        n_tg[k] = d_r
    w_tg_fn = lambda q: _eval_split_skirt_weights(q, bmap, z_waist, z_hem, side_hint="r", sc=sc)
    builder.add_strap_with_buckle(
        c_tg, n_tg, width=2.30 * sc, thickness=0.22 * sc, weight_fn=w_tg_fn,
        buckle_at=None, strap_mat="BM_StitchedLeather", closed=False, rivets=False,
    )
    # Forged iron strap-end chape + rivet at bottom tip of belt tongue
    builder.add_strap_with_buckle(
        c_tg[-3:], n_tg[-3:], width=2.40 * sc, thickness=0.26 * sc, weight_fn=w_tg_fn,
        buckle_at=None, strap_mat="BM_OxidizedIron", closed=False, rivets=False,
    )
    builder.add_rivet(c_tg[-2] + n_tg[-2] * (0.28 * sc), n_tg[-2], radius=0.24 * sc, height=0.15 * sc, mat_name="BM_OxidizedIron", weight_fn=w_tg_fn)

    # Double-wrapped braided rawhide waist cord + sculpted knot + twin hanging cord tails with iron aglets!
    for z_off_c, phase_c in ((-2.25 * sc, 0.0), (-2.80 * sc, 1.4)):
        z_c_arr = z_belt_c + z_off_c + 0.30 * sc * np.sin(a_belt * 2.0 + phase_c)
        c_cord = np.column_stack([cx_s[0] + (r_belt + 0.40 * sc) * np.sin(a_belt), cy_s[0] + (r_belt + 0.40 * sc) * np.cos(a_belt), z_c_arr])
        builder.add_tube(c_cord, 0.24 * sc, "BM_RawhideCord", w_belt_fn, n_sides=8, closed=True, ref_up=n_belt, uv_scale=4.0)
    i_kn = int(np.argmin(np.abs(a_belt - 0.16 * math.pi)))
    p_kn = c_belt[i_kn] + n_belt[i_kn] * (0.68 * sc) + np.array([0.0, 0.0, -2.1 * sc])
    builder.add_rivet(p_kn, n_belt[i_kn], radius=0.68 * sc, height=0.48 * sc, mat_name="BM_RawhideCord", weight_fn=w_belt_fn)
    w_fl_fn = lambda q: _eval_split_skirt_weights(q, bmap, z_waist, z_hem, side_hint="l", sc=sc)
    for da_t, drop_t in ((-0.05, 9.0 * sc), (0.08, 11.0 * sc)):
        t_s = np.linspace(0.0, 1.0, 9)
        pts_t = np.zeros((9, 3), dtype=np.float64)
        for k, ts in enumerate(t_s):
            ak = 0.16 * math.pi + da_t * ts
            zk = (z_waist - 1.9 * sc) - drop_t * ts
            jk = int(np.clip(np.searchsorted(-z_sk, -zk), 0, Nv_sk - 1))
            ik = int(np.argmin(np.abs(ang_t - ak)))
            rk = R_s[ik, jk] + 1.75 * sc * ((jk / max(Nv_sk - 1, 1)) ** 1.32) + 0.88 * sc
            pts_t[k] = np.array([cx_s[jk] + rk * math.sin(ak), cy_s[jk] + rk * math.cos(ak), zk])
        builder.add_tube(pts_t, 0.19 * sc, "BM_RawhideCord", w_fl_fn, n_sides=6, closed=False, ref_up=n_belt[i_kn], uv_scale=3.5)
        builder.add_tube(np.vstack([pts_t[-1], pts_t[-1] + np.array([0.0, 0.0, -0.95 * sc])]), 0.23 * sc, "BM_OxidizedIron", w_fl_fn, n_sides=6, closed=False, ref_up=n_belt[i_kn])

    # Upgraded Belt-Looped 3D Right-Hip Sculpted Leather Field Pouch (`ang ~ -0.43*pi`, zero floating!)
    a_pch = -0.43 * math.pi
    j_pch = int(np.clip(np.searchsorted(-z_sk, -(z_waist - 5.6 * sc)), 0, Nv_sk - 1))
    i_pch = int(np.argmin(np.abs(ang_t - a_pch)))
    n_pch = unit(np.array([math.sin(a_pch), math.cos(a_pch), 0.0]))
    t_pch = unit(np.cross(np.array([0.0, 0.0, 1.0]), n_pch))
    u_pch = np.array([0.0, 0.0, 1.0])
    r_pch = R_s[i_pch, j_pch] + 1.75 * sc * ((j_pch / max(Nv_sk - 1, 1)) ** 1.32) + 0.65 * sc
    ctr_pch = np.array([cx_s[j_pch], cy_s[j_pch], z_waist - 5.8 * sc]) + r_pch * n_pch
    Nu_p2, Nv_p2 = 12, 12
    up2, vp2 = np.meshgrid(np.linspace(-1.0, 1.0, Nu_p2), np.linspace(-1.0, 1.0, Nv_p2), indexing="ij")
    dome_p = 2.8 * sc * np.sqrt(np.clip(1.0 - 0.50 * (up2 ** 2) - 0.34 * (vp2 ** 2), 0.08, 1.0))
    P_p2 = ctr_pch + (up2 * 4.2 * sc)[..., None] * t_pch + (vp2 * 4.8 * sc)[..., None] * u_pch + dome_p[..., None] * n_pch
    N_p2 = unit(n_pch + 0.35 * up2[..., None] * t_pch + 0.25 * vp2[..., None] * u_pch)
    UV_p2 = np.stack([(up2 + 1.0) * 0.55, (vp2 + 1.0) * 0.55], axis=-1)
    w_pch_fn = lambda q: _eval_split_skirt_weights(q, bmap, z_waist, z_hem, side_hint="r", sc=sc)
    builder.add_thick_grid_plate(P_p2, N_p2, 2.5 * sc, UV_p2, "BM_OiledLeather", w_pch_fn, wrap_u=False, close_back=True, back_mat_name="BM_OiledLeather")
    # Curved stitched pouch lid flap + vertical clasp strap + forged iron buckle stud + 2 belt hanger loops!
    uf2, vf2 = np.meshgrid(np.linspace(-1.0, 1.0, 10), np.linspace(0.0, 1.0, 7), indexing="ij")
    P_flp = ctr_pch + (uf2 * 4.35 * sc)[..., None] * t_pch + ((0.4 + 4.3 * vf2) * sc)[..., None] * u_pch + (3.05 * sc * (1.0 - 0.26 * (uf2 ** 2)) * (0.85 + 0.15 * np.sin(math.pi * vf2)))[..., None] * n_pch
    N_flp = np.broadcast_to(n_pch, P_flp.shape).copy()
    builder.add_thick_grid_plate(P_flp, N_flp, 0.26 * sc, np.stack([(uf2 + 1.0) * 0.55, vf2 * 0.65], axis=-1), "BM_StitchedLeather", w_pch_fn, wrap_u=False, close_back=True, rim_mat="BM_OiledLeather", rim_edges=("v0",), rim_radius=0.10 * sc)
    builder.add_rivet(ctr_pch + (3.18 * sc) * n_pch + (1.1 * sc) * u_pch, n_pch, radius=0.44 * sc, height=0.26 * sc, mat_name="BM_OxidizedIron", weight_fn=w_pch_fn)
    for dt_lp in (-2.2 * sc, 2.2 * sc):
        h_pts = np.array([
            ctr_pch + dt_lp * t_pch + (4.2 * sc) * u_pch + (0.6 * sc) * n_pch,
            ctr_pch + dt_lp * t_pch + (6.8 * sc) * u_pch + (0.9 * sc) * n_pch,
            ctr_pch + dt_lp * t_pch + (8.4 * sc) * u_pch + (0.3 * sc) * n_pch,
        ])
        builder.add_tube(h_pts, 0.36 * sc, "BM_OiledLeather", w_belt_fn, n_sides=6, closed=False, ref_up=n_pch)

    # Upgraded Left-Hip Iron-Mounted Bandit Dagger & Leather Scabbard (`ang ~ +0.50*pi`, ergonomic side-rear cant!)
    # Sits cleanly outside O-ring belt & sash with unified waist weights -> ZERO rib/sash poke during 45-deg Aim-Up arch!
    a_sh = 0.50 * math.pi
    j_sh = int(np.clip(np.searchsorted(-z_sk, -(z_waist - 8.8 * sc)), 0, Nv_sk - 1))
    i_sh = int(np.argmin(np.abs(ang_t - a_sh)))
    n_sh = unit(np.array([math.sin(a_sh), math.cos(a_sh), 0.0]))
    r_sh = R_s[i_sh, j_sh] + 1.75 * sc * ((j_sh / max(Nv_sk - 1, 1)) ** 1.32) + 1.15 * sc
    p_sh_top = np.array([cx_s[0] + (R_s[i_sh, 0] + 1.38 * sc) * math.sin(a_sh), cy_s[0] + (R_s[i_sh, 0] + 1.38 * sc) * math.cos(a_sh), z_waist - 2.0 * sc])
    p_sh_bot = np.array([cx_s[j_sh] + r_sh * math.sin(a_sh + 0.14), cy_s[j_sh] + r_sh * math.cos(a_sh + 0.14), z_waist - 18.8 * sc])
    sh_curve = np.array([p_sh_top * (1.0 - t) + p_sh_bot * t for t in np.linspace(0.0, 1.0, 12)])
    sh_rads = np.interp(np.linspace(0.0, 1.0, 12), [0.0, 0.15, 0.85, 1.0], [1.16, 1.06, 0.68, 0.36]) * sc
    w_sh_fn = lambda q: _eval_split_skirt_weights(q, bmap, z_waist, z_hem, side_hint="l", sc=sc)
    builder.add_tube(sh_curve, sh_rads, "BM_OiledLeather", w_sh_fn, n_sides=10, closed=False, ref_up=n_sh, uv_scale=7.0)
    # Forged iron sheath throat mount, mid-locket band, and chape tip!
    builder.add_tube(sh_curve[:2], [1.28 * sc, 1.20 * sc], "BM_OxidizedIron", w_sh_fn, n_sides=10, closed=False, ref_up=n_sh)
    builder.add_tube(sh_curve[4:6], [1.02 * sc, 0.94 * sc], "BM_OxidizedIron", w_sh_fn, n_sides=10, closed=False, ref_up=n_sh)
    builder.add_tube(sh_curve[-2:], [0.64 * sc, 0.32 * sc], "BM_OxidizedIron", w_sh_fn, n_sides=10, closed=False, ref_up=n_sh)
    hilt_dir = unit((p_sh_top - p_sh_bot) + 0.14 * n_sh)
    hilt_pts = np.array([p_sh_top + hilt_dir * (d * sc) for d in (0.0, 1.8, 3.8, 5.4)])
    builder.add_tube(hilt_pts, [0.92 * sc, 0.70 * sc, 0.78 * sc, 0.86 * sc], "BM_RawhideCord", w_belt_fn, n_sides=8, closed=False, ref_up=n_sh, uv_scale=2.8)
    # Curved forged iron crossguard & faceted iron pommel cap
    t_sh_g = unit(np.cross(hilt_dir, n_sh))
    cg_pts = np.array([
        p_sh_top + hilt_dir * (0.2 * sc) - t_sh_g * (2.4 * sc),
        p_sh_top + hilt_dir * (0.55 * sc),
        p_sh_top + hilt_dir * (0.2 * sc) + t_sh_g * (2.4 * sc),
    ])
    builder.add_tube(cg_pts, 0.30 * sc, "BM_OxidizedIron", w_belt_fn, n_sides=7, closed=False, ref_up=n_sh)
    builder.add_rivet(hilt_pts[-1], hilt_dir, radius=0.98 * sc, height=0.74 * sc, mat_name="BM_OxidizedIron", weight_fn=w_belt_fn, segs=8)

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor.get("skeleton", "/Game/MetaHumans/Common/Female/Tall/NormalWeight/Body/metahuman_base_skel.metahuman_base_skel"),
        source_tag=f"BanditMarksmanSet20261209/TunicV2/{body}_{tag}",
        extra={"body": body, "is_owner": is_owner},
    )
    save_json(TUNIC_OUT_DIR / f"tunic_{body}_{tag.lower()}.json.gz", out_mesh, gz=True)

    if body == "Jason" and not is_owner:
        _save_tunic_pickup(out_mesh)
    return f"{body}_{tag}", len(out_mesh["positions"]), len(out_mesh["triangles"])


def _save_tunic_pickup(jason_mesh):
    pts = np.asarray(jason_mesh["positions"], dtype=np.float64).copy()
    nrms = np.asarray(jason_mesh["normals"], dtype=np.float64).copy()
    ctr = pts.mean(axis=0)
    p = pts - ctr
    p_flat = np.column_stack([p[:, 0] * 0.85, -p[:, 2] * 0.78, p[:, 1] * 0.42])
    n_flat = unit(np.column_stack([nrms[:, 0], -nrms[:, 2], nrms[:, 1]]))
    p_flat[:, 2] -= float(p_flat[:, 2].min())
    p_flat[:, 0] -= float(0.5 * (p_flat[:, 0].min() + p_flat[:, 0].max()))
    p_flat[:, 1] -= float(0.5 * (p_flat[:, 1].min() + p_flat[:, 1].max()))
    pk = dict(jason_mesh)
    pk["positions"] = np.round(p_flat, 5).tolist()
    pk["normals"] = np.round(n_flat, 5).tolist()
    pk["source"] = "BanditMarksmanSet20261209/TunicV2/Pickup"
    save_json(TUNIC_OUT_DIR / "pickup_bm_tunic.json.gz", pk, gz=True)


def author_1p_short_sleeve_rig(row: dict):
    """Author 1P short-sleeve upper-arm cap (`BM_OiledLeather` + `BM_WaxedLinen` rolled hem) on each of the 23 1P weapon rigs,
    stopping at mid-bicep so bare elbows & upper forearms lead seamlessly into `ue_bandit_gloves` archery bracers!"""
    profile = row["profile"]
    skin = json.loads(Path(row["file"]).read_text(encoding="utf-8-sig"))
    bones = skin["bones"]
    bnames = sorted(bones.keys())
    b_list = [dict(name=bn, index=i, position=bones[bn]["position"]) for i, bn in enumerate(bnames)]
    b_idx = {bn: i for i, bn in enumerate(bnames)}

    pts_all = np.asarray(skin["positions"], dtype=np.float64)
    sides_all = np.array([
        "l" if sum(v for n, v in w.items() if n.endswith("_l")) >= sum(v for n, v in w.items() if n.endswith("_r")) else "r"
        for w in skin["weights"]
    ])
    w_idx_all = [[[b_idx[n], float(v)] for n, v in w.items() if n in b_idx] for w in skin["weights"]]

    builder = GarmentBuilder()
    for side in ("l", "r"):
        if f"upperarm_{side}" not in bones or f"lowerarm_{side}" not in bones:
            continue
        m_s = sides_all == side
        if int(m_s.sum()) < 80:
            continue
        sh = np.asarray(bones[f"upperarm_{side}"]["position"], dtype=np.float64)
        el = np.asarray(bones[f"lowerarm_{side}"]["position"], dtype=np.float64)
        ax = unit(el - sh)
        L_up = float(np.linalg.norm(el - sh))
        sc = float(np.clip(L_up / 28.5, 0.65, 1.15))
        ref = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.88 else np.array([0.0, 1.0, 0.0])
        u_a = unit(ref - ax * float(np.dot(ref, ax)))
        v_a = unit(np.cross(ax, u_a))

        pts_s = pts_all[m_s]
        bi_up = b_idx[f"upperarm_{side}"]
        bi_tw1 = b_idx.get(f"upperarm_twist_01_{side}", bi_up)
        bi_tw2 = b_idx.get(f"upperarm_twist_02_{side}", bi_up)

        def w_upper(q):
            q_arr = np.asarray(q, dtype=np.float64)
            sv = (q_arr - sh) @ ax
            out = []
            for s in sv:
                t = float(np.clip(s / max(L_up, 1e-6), 0.0, 1.0))
                out.append(normalize_weights([(bi_up, 1.0 - 0.55 * t), (bi_tw1, 0.35 * t), (bi_tw2, 0.20 * t)]))
            return out

        rel = pts_s - sh
        s_v = rel @ ax
        perp = rel - np.outer(s_v, ax)
        r_v = np.linalg.norm(perp, axis=1)
        m_arm = (s_v >= 0.0) & (s_v <= L_up * 0.65) & (r_v <= 11.5 * sc)
        if int(m_arm.sum()) < 20:
            continue
        as_v = s_v[m_arm]
        a_ang = np.arctan2(perp[m_arm] @ v_a, perp[m_arm] @ u_a)
        a_rad = r_v[m_arm]

        Nu, Nv = 40, 12
        th_lin = np.linspace(-math.pi, math.pi, Nu, endpoint=False)
        s_lin = np.linspace(1.0 * sc, L_up * 0.50, Nv)
        R_arm = np.zeros((Nu, Nv), dtype=np.float64)
        for j, sj in enumerate(s_lin):
            mj = np.abs(as_v - sj) <= 2.4 * sc
            if int(mj.sum()) < 8:
                R_arm[:, j] = 5.4 * sc
                continue
            aj, rj = a_ang[mj], a_rad[mj]
            for i, th in enumerate(th_lin):
                da = np.abs((aj - th + math.pi) % math.tau - math.pi)
                ma = da <= 0.32
                R_arm[i, j] = float(np.percentile(rj[ma], 96.0)) if np.any(ma) else float(np.median(rj))
        R_arm = gaussian_filter1d(R_arm, sigma=1.4, axis=0, mode="wrap")
        R_arm = gaussian_filter1d(R_arm, sigma=1.0, axis=1, mode="nearest")

        # 1. Rolled Charcoal Waxed-Linen 1P Short Sleeve
        t_len = np.linspace(0.0, 1.0, Nv)[None, :]
        cuff_roll = 0.42 * sc * smoothstep((t_len - 0.78) / 0.16)
        R_l1 = R_arm + (0.68 + 0.16 * t_len) * sc + cuff_roll
        P_l1 = np.zeros((Nu, Nv, 3), dtype=np.float64)
        N_l1 = np.zeros((Nu, Nv, 3), dtype=np.float64)
        for j, sj in enumerate(s_lin):
            ctr = sh + sj * ax
            for i, th in enumerate(th_lin):
                d_r = math.cos(th) * u_a + math.sin(th) * v_a
                P_l1[i, j] = ctr + R_l1[i, j] * d_r
                N_l1[i, j] = d_r
        UV_l1 = np.stack([(np.broadcast_to(th_lin[:, None], (Nu, Nv)) + math.pi) / math.tau * 2.0, np.broadcast_to(t_len, (Nu, Nv)) * 1.1], axis=-1)
        builder.add_thick_grid_plate(
            P_l1, N_l1, 0.22 * sc, UV_l1, "BM_WaxedLinen", w_upper,
            wrap_u=True, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_WaxedLinen",
            rim_mat="BM_WaxedLinen", rim_edges=("v1",), rim_radius=0.18 * sc,
        )

        # 2. Outer Layered Distressed Oiled-Leather Short Cap Sleeve (ends at 34% upperarm)
        Nv_c = 8
        s_cap = np.linspace(0.6 * sc, L_up * 0.34, Nv_c)
        t_cap = np.linspace(0.0, 1.0, Nv_c)[None, :]
        P_c1 = np.zeros((Nu, Nv_c, 3), dtype=np.float64)
        N_c1 = np.zeros((Nu, Nv_c, 3), dtype=np.float64)
        for j, sj in enumerate(s_cap):
            ctr = sh + sj * ax
            j_ref = int(np.clip(np.searchsorted(s_lin, sj), 0, Nv - 1))
            for i, th in enumerate(th_lin):
                d_r = math.cos(th) * u_a + math.sin(th) * v_a
                P_c1[i, j] = ctr + (R_l1[i, j_ref] + (0.42 + 0.14 * smoothstep(t_cap[0, j])) * sc) * d_r
                N_c1[i, j] = d_r
        UV_c1 = np.stack([(np.broadcast_to(th_lin[:, None], (Nu, Nv_c)) + math.pi) / math.tau * 2.0, np.broadcast_to(t_cap, (Nu, Nv_c)) * 0.85], axis=-1)
        builder.add_thick_grid_plate(
            P_c1, N_c1, 0.22 * sc, UV_c1, "BM_OiledLeather", w_upper,
            wrap_u=True, close_back=True, back_mat_name="BM_DarkSuede", wall_mat_name="BM_OiledLeather",
            rim_mat="BM_StitchedLeather", rim_edges=("v1",), rim_radius=0.14 * sc,
        )

    out = builder.build(
        bones=b_list,
        skeleton=skin.get("skeleton", ""),
        source_tag=f"BanditMarksmanSet20261209/FP/{profile}",
        extra={"profile": profile},
    )
    save_json(FP_OUT_DIR / f"tunic_fp_{profile}.json.gz", out, gz=True)
    return profile, len(out["positions"]), len(out["triangles"])


def main():
    TUNIC_OUT_DIR.mkdir(parents=True, exist_ok=True)
    FP_OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Authoring V2 Continuous-Conformal 3P Bandit Short-Sleeve Tunics (Jason & Kaitlin)...", flush=True)
    for body in ("Jason", "Kaitlin"):
        for is_own in (False, True):
            tag, nv, nt = build_bm_tunic_3p(body, is_owner=is_own)
            print(f"  BM_TUNIC_V2 {tag:14s}: verts={nv:6d} tris={nt:6d}", flush=True)

    if os.environ.get("BM_SKIP_FP", "0") != "1":
        inv = json.loads(SKIN_INV_PATH.read_text(encoding="utf-8-sig"))
        rows = [r for r in inv["rows"] if r["profile"] != "Body"]
        print(f"Authoring {len(rows)} 1P Bandit Marksman Short-Sleeve weapon rigs...", flush=True)
        with ProcessPoolExecutor(max_workers=6) as ex:
            for prof, nv, nt in ex.map(author_1p_short_sleeve_rig, rows):
                print(f"  BM_TUNIC_1P {prof:14s}: verts={nv:6d} tris={nt:6d}", flush=True)


if __name__ == "__main__":
    main()
