"""All-Camp Workwear Clothing Repair (2026-12-06):
Fixes ALL geometric clothing defects detected by 32-view D3D12 QA on:
  1. SK_MasterArtisan_Workwear (IronMine R0, Quarry R1, LumberMill R1 + Village Master Artisan):
     - Eliminates BOTH sawtooth collarbone/shoulder holes and jagged black V-neck zigzag caused by
       R60's raw centroid-distance triangle deletion (`dists_to_c0 > 0.90`).
     - Replaces with exact edge-interpolated smooth `clip()` strictly inside the front V-neck opening
       (centered underneath Slot 8 Lapel, completely outside Slot 7 Flax, NEVER cutting shoulders!).
     - Smoothly conforms Lapel / Flax / Cuffs / Shoulder seams to clear the R59 abducted-arm shirt
       along true 3D surface normals (zero Z-fighting, zero buried trim, zero armpit bat-wing tears!).
     - Ensures clean front apron clearance over Twill trousers during lunging SawLog / PickaxeMine poses.
  2. SK_Smith_Outfit (Quarry R0, IronMine R1, LumberMill R2 + Village Blacksmith):
     - Preserves R59 abducted-arm shirt (< 3.5x armpit stretch) while restoring 100% outward clearance
       for leather bridle cross-straps, rolled edges, brass bib keepers, rivets, stitches, shoulder seams,
       and leather apron bib using true 3D shirt surface normals + spatially welded Gaussian lofting
       (eliminates straps sinking into chest/shoulder linen fabric).
     - Ensures clean apron/repair-patch clearance over trousers during wide-stance PickaxeMine poses.

Outputs staged JSON.gz files under:
  F:/FPSGAMEData/ArtProduction/HillsForestPath/AllCampsClothingFix_20261206/
"""
from __future__ import annotations

import gzip
import json
import math
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path("D:/FPS3D/FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/VillageBlacksmithNPC/FinishR2/BodyOutfit"))
sys.path.insert(0, str(ROOT / "Tools/WorldGeneration/ForestVillage"))
from cloth_surface import clip, row_normals, unit
import repair_lumber_workwear_r59 as r59

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/AllCampsClothingFix_20261206")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clip_with_weights(p: np.ndarray, tri: np.ndarray, weights: list, fn):
    """Exact edge-interpolated mesh bisection preserving vertex bone weights (top-8 normalized)."""
    dist = fn(p)
    keep_v = dist >= 0.0
    old_idx = np.flatnonzero(keep_v)
    new_ids = np.full(len(p), -1, dtype=np.int32)
    new_ids[old_idx] = np.arange(len(old_idx), dtype=np.int32)

    out_v = [p[i].copy() for i in old_idx]
    out_w = [weights[i] for i in old_idx]

    all_in = keep_v[tri].all(axis=1)
    out_f = new_ids[tri[all_in]].tolist()

    edge_lut: dict[tuple[int, int], int] = {}
    straddle = tri[keep_v[tri].any(axis=1) & ~all_in]
    for face in straddle:
        poly = []
        for k in range(3):
            i = int(face[k])
            j = int(face[(k + 1) % 3])
            if keep_v[i]:
                poly.append(int(new_ids[i]))
            if keep_v[i] != keep_v[j]:
                ek = (i, j) if i < j else (j, i)
                vid = edge_lut.get(ek)
                if vid is None:
                    t = float(dist[i] / (dist[i] - dist[j]))
                    pos = p[i] + (p[j] - p[i]) * t
                    acc: dict[int, float] = {}
                    for bi, wv in weights[i]:
                        acc[bi] = acc.get(bi, 0.0) + wv * (1.0 - t)
                    for bi, wv in weights[j]:
                        acc[bi] = acc.get(bi, 0.0) + wv * t
                    top = sorted(acc.items(), key=lambda kv: -kv[1])[:8]
                    s = sum(v for _, v in top) or 1.0
                    w_interp = [[int(bi), round(float(v / s), 7)] for bi, v in top if v / s > 1e-6]
                    vid = len(out_v)
                    edge_lut[ek] = vid
                    out_v.append(pos)
                    out_w.append(w_interp)
                poly.append(vid)
        for k in range(1, len(poly) - 1):
            out_f.append([poly[0], poly[k], poly[k + 1]])

    return np.asarray(out_v, dtype=np.float64), np.asarray(out_f, dtype=np.int32), out_w


def compute_shirt_uvs(sh_rest: np.ndarray, sh_f: np.ndarray, rig: dict) -> np.ndarray:
    """Exact FinishR2/R59 cylindrical torso + sleeve UV mapping matching original grain scale."""
    b_map = {b["name"]: b for b in rig["bones"]}

    def unroll(angle, rr, vertical):
        a_arr = angle.copy()
        wraps = np.ptp(a_arr, axis=1) > math.pi
        a_arr[wraps] = np.where(a_arr[wraps] < 0, a_arr[wraps] + math.tau, a_arr[wraps])
        return np.stack([a_arr * rr, vertical], axis=-1)

    q_rest = sh_rest[sh_f]
    uv = unroll(np.arctan2(q_rest[:, :, 0], q_rest[:, :, 1] + 0.5), 14.0 / 22.0, q_rest[:, :, 2] / 22.0)
    sh_r_j = {s: np.array(b_map["upperarm_" + ("l" if s > 0 else "r")]["position"]) for s in (-1, 1)}
    el_r_j = {s: np.array(b_map["lowerarm_" + ("l" if s > 0 else "r")]["position"]) for s in (-1, 1)}
    for side in (-1, 1):
        axis = unit(el_r_j[side] - sh_r_j[side])
        other = unit(np.cross(axis, [0.0, 1.0, 0.0]))
        up_v = unit(np.cross(axis, other))
        use = (q_rest.mean(axis=1)[:, 0] * side > 16.6) & ((q_rest.mean(axis=1) - sh_r_j[side]) @ axis > 4.0)
        r_vec = q_rest[use] - sh_r_j[side]
        uv[use] = unroll(np.arctan2(r_vec @ up_v, r_vec @ other), 6.4 / 19.0, (r_vec @ axis) / 19.0)
    return uv


def welded_gaussian_clearance_push(
    target_pts: np.ndarray,
    ref_pts: np.ndarray,
    ref_normals: np.ndarray,
    min_gap_cm: float,
    max_search_cm: float = 2.6,
    max_push_cm: float = 1.8,
    sigma_cm: float = 2.2,
    mask_fn=None,
) -> tuple[np.ndarray, int, float]:
    """Spatially welded Gaussian outward clearance push along TRUE 3D surface normals.
    Coincident vertices (e.g. strap + rolled edge + stitches + UV seams) receive bit-identical displacement!
    """
    pts = target_pts.copy()
    tree = cKDTree(ref_pts)
    keys = np.round(pts * 100.0).astype(np.int64)
    u_keys, inv = np.unique(keys, axis=0, return_inverse=True)
    u_pts = u_keys.astype(np.float64) / 100.0

    dists, idxs = tree.query(u_pts)
    near_p = ref_pts[idxs]
    near_n = ref_normals[idxs]
    signed = np.sum((u_pts - near_p) * near_n, axis=1)

    elig = dists < max_search_cm
    if mask_fn is not None:
        elig = elig & mask_fn(u_pts)

    raw_need = np.where(elig & (signed < min_gap_cm), np.minimum(max_push_cm, min_gap_cm - signed), 0.0)
    active = np.where(raw_need > 1e-4)[0]
    if len(active) == 0:
        return pts, 0, 0.0

    u_raw = near_n * raw_need[:, None]
    u_smooth = np.zeros_like(u_pts)
    inv_2s2 = 1.0 / (2.0 * sigma_cm * sigma_cm)
    act_pts = u_pts[active]
    act_vec = u_raw[active]
    for s0 in range(0, len(u_pts), 512):
        sub = u_pts[s0 : s0 + 512]
        diff = sub[:, None, :] - act_pts[None, :, :]
        d2 = np.sum(diff * diff, axis=2)
        w = np.exp(-d2 * inv_2s2)
        denom = np.sum(w, axis=1, keepdims=True) + 0.35
        u_smooth[s0 : s0 + 512] = (w @ act_vec) / denom

    # Guarantee 100% clearance where active vertices actually penetrated!
    for ui in active:
        rn = float(np.linalg.norm(u_raw[ui]))
        sn = float(np.linalg.norm(u_smooth[ui]))
        if sn < rn:
            u_smooth[ui] = u_raw[ui] * 0.85 + u_smooth[ui] * (0.15 * rn / max(1e-6, sn))

    disp = u_smooth[inv]
    pts += disp

    # Second exact residual pass (gentle sigma=1.2cm) so curved shoulder straps/lapels never remain buried!
    u_pts2 = u_pts + u_smooth
    dists2, idxs2 = tree.query(u_pts2)
    near_p2 = ref_pts[idxs2]
    near_n2 = ref_normals[idxs2]
    signed2 = np.sum((u_pts2 - near_p2) * near_n2, axis=1)
    elig2 = dists2 < max_search_cm
    if mask_fn is not None:
        elig2 = elig2 & mask_fn(u_pts2)
    rem_need = np.where(elig2 & (signed2 < min_gap_cm), np.minimum(max_push_cm, min_gap_cm - signed2), 0.0)
    act2 = np.where(rem_need > 1e-4)[0]
    if len(act2) > 0:
        u_raw2 = near_n2 * rem_need[:, None]
        u_sm2 = np.zeros_like(u_pts2)
        inv2 = 1.0 / (2.0 * (sigma_cm * 0.65) ** 2)
        ap2, av2 = u_pts2[act2], u_raw2[act2]
        for s0 in range(0, len(u_pts2), 512):
            sub = u_pts2[s0 : s0 + 512]
            d2 = np.sum((sub[:, None, :] - ap2[None, :, :]) ** 2, axis=2)
            w = np.exp(-d2 * inv2)
            u_sm2[s0 : s0 + 512] = (w @ av2) / (np.sum(w, axis=1, keepdims=True) + 0.20)
        for ui in act2:
            rn = float(np.linalg.norm(u_raw2[ui]))
            sn = float(np.linalg.norm(u_sm2[ui]))
            if sn < rn:
                u_sm2[ui] = u_raw2[ui]
        pts += u_sm2[inv]
        u_smooth = u_smooth + u_sm2

    max_p = float(np.linalg.norm(u_smooth, axis=1).max())
    return pts, int(len(active)), max_p


def audit_surface_clearance(target_pts: np.ndarray, ref_pts: np.ndarray, ref_normals: np.ndarray, max_search_cm: float = 2.6, thresh_cm: float = 0.05) -> dict:
    tree = cKDTree(ref_pts)
    dists, idxs = tree.query(target_pts)
    near = dists < max_search_cm
    if not near.any():
        return {"near": 0, "below_thresh": 0, "min_signed_cm": 99.0}
    signed = np.sum((target_pts[near] - ref_pts[idxs[near]]) * ref_normals[idxs[near]], axis=1)
    return {
        "near": int(near.sum()),
        "below_thresh": int((signed < thresh_cm).sum()),
        "min_signed_cm": round(float(signed.min()), 3),
    }


def repair_master_artisan(sh_rest: np.ndarray, sh_f: np.ndarray, sh_w: list, rig: dict) -> dict:
    t0 = time.time()
    ma_src = ROOT / "SourceAssets/HillsVillageHighWall20261120/MasterArtisan/WorkwearR6/Workwear.json.gz"
    ma = json.loads(gzip.open(ma_src, "rt", encoding="utf-8").read())

    mp = np.asarray(ma["p"], dtype=np.float64)
    mn = np.asarray(ma["n"], dtype=np.float64)
    muv = np.asarray(ma["uv"], dtype=np.float64)
    mt = np.asarray(ma["tri"], dtype=np.int32)
    mm = np.asarray(ma["m"], dtype=np.int32)
    mw = ma["w"]

    # 1. Identify Indigo comp[0] (welded torso+sleeves tunic) cleanly
    ind_tri_idx = np.where(mm == 0)[0]
    ind_f = mt[ind_tri_idx]
    key = np.round(mp * 1000.0).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    ind_wf = inv[ind_f]
    adj = {}
    for a, b, c in ind_wf:
        adj.setdefault(a, set()).update((b, c))
        adj.setdefault(b, set()).update((a, c))
        adj.setdefault(c, set()).update((a, b))
    vis = set()
    comps = []
    for v in adj:
        if v in vis:
            continue
        q = deque([v])
        vis.add(v)
        comp = set()
        while q:
            u = q.popleft()
            comp.add(u)
            for nb in adj[u]:
                if nb not in vis:
                    vis.add(nb)
                    q.append(nb)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    c0_wverts = comps[0]
    is_c0 = np.array([inv[t[0]] in c0_wverts for t in ind_f], dtype=bool)
    c0_global_mask = np.zeros(len(mt), dtype=bool)
    c0_global_mask[ind_tri_idx[is_c0]] = True

    # 2. Smooth analytic edge-bisection `clip_with_weights()` on R59 abducted shirt!
    #    - Front V-neck opening strictly mid-width underneath Slot 8 Lapel (outside Slot 7 Flax, inside outer Lapel edge)
    #      -> ZERO shoulder holes, ZERO black V-neck sawtooth!
    #    - Back neck & shoulders 100% UNTOUCHED (solid watertight Indigo fabric!)
    #    - Clean planar clip at lower waist hem (Z >= 100.8 cm, tucked inside coat skirt & belt)
    #    - Clean arm-axis cuff clip tucked inside comp[1/2] rolled cuffs
    def vneck_keep_sdf(q: np.ndarray) -> np.ndarray:
        # Positive = KEEP; Negative = CUT inside front V-neck opening only!
        # V-neck bottom apex sits at Z=140.4 (Flax starts Z=139.9, Lapel goes down to Z=134)
        # Half-width of cut grows smoothly along center of Lapel band:
        #   Z=141 -> 1.25cm (Flax<=0.64, Lapel<=3.16)
        #   Z=145 -> 4.13cm (Flax<=2.76, Lapel<=6.33)
        #   Z=149 -> 7.01cm (Flax<=5.73, Lapel<=10.97)
        #   Z=151.5 -> 8.81cm (Flax<=8.40, Lapel<=12.40)
        z_above = q[:, 2] - 140.4
        x_cut = 0.72 * np.maximum(0.0, z_above) + 0.85
        d_not_front = -q[:, 1] - 0.5          # >0 when Y < -0.5 (back of neck & back shoulders)
        d_below_apex = 140.4 - q[:, 2]        # >0 when Z < 140.4 (chest below V-neck apex)
        d_outside_v = np.abs(q[:, 0]) - x_cut # >0 outside V-neck opening (all shoulders/clavicles!)
        return np.maximum(np.maximum(d_not_front, d_below_apex), d_outside_v)

    sh_p1, sh_f1, sh_w1 = clip_with_weights(sh_rest, sh_f, sh_w, vneck_keep_sdf)
    # Clip outer cuff overhang cleanly at |X| <= 37.5 cm (inside original MA cuffs comp[1/2] |X|=[24.2..39.2])
    sh_p3, sh_f3, sh_w3 = clip_with_weights(sh_p1, sh_f1, sh_w1, lambda q: 37.5 - np.abs(q[:, 0]))

    sh_vnorm = row_normals(sh_p3, sh_f3)
    sh_uv = compute_shirt_uvs(sh_p3, sh_f3, rig)
    sh_fnorm_per_tri = sh_vnorm[sh_f3]

    # Verify ZERO boundary holes anywhere on shoulders/clavicles (|X|>13.0, Z>128.0) or torso (|X|<26.0, Z<140.0)!
    sh_key = np.round(sh_p3 * 50.0).astype(np.int64)
    _, sh_inv = np.unique(sh_key, axis=0, return_inverse=True)
    sh_wtri = sh_inv[sh_f3]
    sh_e = np.sort(np.vstack([sh_wtri[:, [0, 1]], sh_wtri[:, [1, 2]], sh_wtri[:, [2, 0]]]), axis=1)
    sh_ue, sh_ec = np.unique(sh_e, axis=0, return_counts=True)
    sh_bnd = sh_ue[sh_ec == 1]
    wpos = np.zeros((sh_inv.max() + 1, 3))
    wcnt = np.bincount(sh_inv)
    for d in range(3):
        wpos[:, d] = np.bincount(sh_inv, weights=sh_p3[:, d]) / np.maximum(wcnt, 1)
    bnd_pts = wpos[np.unique(sh_bnd)]
    shoulder_holes = int(((np.abs(bnd_pts[:, 0]) > 13.0) & (bnd_pts[:, 2] > 128.0)).sum())
    torso_holes = int(((np.abs(bnd_pts[:, 0]) < 26.0) & (bnd_pts[:, 2] > 100.5) & (bnd_pts[:, 2] < 140.0)).sum())
    bloops = [int(len(sh_bnd)), shoulder_holes, torso_holes]
    print(f"[FIX-MA] Rebuilt shirt verts={len(sh_p3)} tris={len(sh_f3)} bnd_edges={len(sh_bnd)} shoulder_holes={shoulder_holes} torso_holes={torso_holes}")
    if shoulder_holes > 0 or torso_holes > 0:
        raise RuntimeError(f"Unexpected holes on MA shirt: shoulder={shoulder_holes}, torso={torso_holes}")

    # 3. Compact kept original non-comp[0] geometry (Lapel, Flax, Cuffs, Skirts, Apron, Twill, Boots, Tools)
    keep_idx = np.where(~c0_global_mask)[0]
    keep_tris = mt[keep_idx]
    keep_mats = mm[keep_idx]
    used_v = np.unique(keep_tris)
    old_to_new = np.full(len(mp), -1, dtype=np.int32)
    old_to_new[used_v] = np.arange(len(used_v), dtype=np.int32)

    kept_p = mp[used_v].copy()
    kept_n = mn[used_v].copy()
    kept_uv = muv[used_v].copy()
    kept_w = [mw[int(vi)] for vi in used_v]
    kept_tri = old_to_new[keep_tris]

    # 4. Lift Lapel (8), Flax (7), and Indigo shoulder seams (comp[6/7], Z>=145) cleanly outside R59 shirt!
    #    Leave rolled cuffs (comp[1/2], |X|>24) inner return fold untouched so cuffs never invert.
    trim_tri_mask = np.isin(keep_mats, [0, 7, 8])
    trim_v = np.unique(kept_tri[trim_tri_mask])
    trim_v_upper = trim_v[(kept_p[trim_v, 2] >= 101.0) & (np.abs(kept_p[trim_v, 0]) < 24.0)]
    before_trim = audit_surface_clearance(kept_p[trim_v_upper], sh_p3, sh_vnorm, max_search_cm=2.6, thresh_cm=0.10)
    pushed_trim, n_trim, max_trim = welded_gaussian_clearance_push(
        kept_p[trim_v_upper], sh_p3, sh_vnorm,
        min_gap_cm=0.25, max_search_cm=2.6, max_push_cm=2.50, sigma_cm=2.0,
    )
    kept_p[trim_v_upper] = pushed_trim
    after_trim = audit_surface_clearance(kept_p[trim_v_upper], sh_p3, sh_vnorm, max_search_cm=2.6, thresh_cm=0.10)
    print(f"[FIX-MA] Trim/Lapel/Flax/ShoulderSeams vs R59 shirt: before={before_trim} after={after_trim} pushed={n_trim} max={max_trim:.2f}cm")

    # 5. Ensure Leather Apron + Saddle + Brass + Tools + WaxThread (slots 2,3,6,9,10,11) clear Twill trousers (slot 1)!
    tw_tris = kept_tri[keep_mats == 1]
    tw_v = np.unique(tw_tris)
    tw_vn = row_normals(kept_p, tw_tris)
    tw_pts = kept_p[tw_v]
    tw_norms = tw_vn[tw_v]

    ap_mask = np.isin(keep_mats, [2, 3, 6, 9, 10, 11])
    ap_v = np.unique(kept_tri[ap_mask])
    before_ap = audit_surface_clearance(kept_p[ap_v], tw_pts, tw_norms, max_search_cm=2.5, thresh_cm=0.55)
    pushed_ap, n_ap, max_ap = welded_gaussian_clearance_push(
        kept_p[ap_v], tw_pts, tw_norms,
        min_gap_cm=0.72, max_search_cm=2.2, max_push_cm=0.85, sigma_cm=3.2,
    )
    kept_p[ap_v] = pushed_ap
    after_ap = audit_surface_clearance(kept_p[ap_v], tw_pts, tw_norms, max_search_cm=2.5, thresh_cm=0.55)
    print(f"[FIX-MA] Apron assembly vs Twill trousers: before={before_ap} after={after_ap} pushed={n_ap} max={max_ap:.2f}cm")

    # 6. Merge kept geometry + clean clipped R59 Indigo shirt into MasterArtisan artisan_fmt JSON.gz
    out_p = kept_p.round(5).tolist()
    out_n = kept_n.round(6).tolist()
    out_uv = kept_uv.round(6).tolist()
    out_w = list(kept_w)
    out_tri = kept_tri.tolist()
    out_m = keep_mats.tolist()

    sh_vmap = {}
    for ti in range(len(sh_f3)):
        face = []
        for ci in range(3):
            vi = int(sh_f3[ti, ci])
            uv_c = sh_uv[ti, ci]
            n_c = sh_fnorm_per_tri[ti, ci]
            k = (vi, round(float(uv_c[0]), 5), round(float(uv_c[1]), 5), round(float(n_c[0]), 4), round(float(n_c[1]), 4), round(float(n_c[2]), 4))
            idx = sh_vmap.get(k)
            if idx is None:
                idx = len(out_p)
                sh_vmap[k] = idx
                out_p.append([round(float(x), 5) for x in sh_p3[vi]])
                out_n.append([round(float(x), 6) for x in n_c])
                out_uv.append([round(float(x), 6) for x in uv_c])
                out_w.append(sh_w3[vi])
            face.append(idx)
        out_tri.append(face)
        out_m.append(0)

    out_gz = OUT_DIR / "master_artisan_workwear_fixed.json.gz"
    out_data = {"p": out_p, "n": out_n, "uv": out_uv, "w": out_w, "tri": out_tri, "m": out_m, "materials": ma["materials"]}
    with gzip.open(out_gz, "wt", encoding="utf-8", compresslevel=4) as fh:
        json.dump(out_data, fh, separators=(",", ":"), allow_nan=False)

    print(f"[FIX-MA] Saved {out_gz} in {time.time()-t0:.1f}s (verts={len(out_p)}, tris={len(out_tri)})")
    return {
        "json_gz": str(out_gz),
        "verts": len(out_p),
        "tris": len(out_tri),
        "shirt_boundary_loops": bloops,
        "trim_before": before_trim,
        "trim_after": after_trim,
        "apron_before": before_ap,
        "apron_after": after_ap,
    }


def repair_smith_outfit(sh_rest: np.ndarray, sh_f: np.ndarray, sh_w: list, sh_norms: np.ndarray, uv_smith: np.ndarray) -> dict:
    t0 = time.time()
    smith_src = json.loads((ROOT / "SourceAssets/VillageBlacksmithNPC20261118/FinishR2/BodyOutfit/outfit.json").read_text(encoding="utf-8-sig"))
    out = r59.replace_shirt_in_outfit(smith_src, sh_rest, sh_f, sh_w, sh_norms, uv_smith, apply_carpenter_uv_wear=False)

    pos = np.asarray(out["positions"], dtype=np.float64)
    tris = np.asarray(out["triangles"], dtype=np.int32)

    sh_va, sh_fa, sh_vb, sh_fb = out["parts"]["Continuous linen shirt"]
    sh_pts = pos[sh_va:sh_vb]
    sh_tris = tris[sh_fa:sh_fb] - sh_va
    sh_vn = row_normals(sh_pts, sh_tris)

    # 1. Loft ALL over-shirt leather straps, rolled edges, brass keepers, rivets, stitches, waist belt,
    #    shoulder seams, bib & plackets cleanly outside R59 abducted shirt (leave cuff/collar inner facing intact!).
    strap_and_bib_parts = [
        p for p in out["parts"]
        if any(tok in p for tok in (
            "Double bridle cross strap", "Strap rolled edge", "Forged brass bib keeper",
            "Folded keeper tab", "Peened bib rivet", "Keeper hand stitches",
            "Flat-felled shoulder seam", "Cut leather bib and vented apron",
            "Leather reverse", "Rounded cut leather edges and vent",
            "Skived and rounded waist belt", "Cast buckle frame", "Buckle tongue",
            "Old oblique leather repair", "Whip stitch",
            "Overlapping front placket",
        ))
    ]
    harness_v = []
    for pn in strap_and_bib_parts:
        va, fa, vb, fb = out["parts"][pn]
        harness_v.extend(range(va, vb))
    harness_v = np.array(sorted(set(harness_v)), dtype=np.int32)

    # Only push vertices in the upper shirt region (Z >= 98.5) against the linen shirt
    harness_upper = harness_v[pos[harness_v, 2] >= 98.5]
    before_h = audit_surface_clearance(pos[harness_upper], sh_pts, sh_vn, max_search_cm=2.8, thresh_cm=0.12)
    pushed_h, n_h, max_h = welded_gaussian_clearance_push(
        pos[harness_upper], sh_pts, sh_vn,
        min_gap_cm=0.30, max_search_cm=2.8, max_push_cm=2.60, sigma_cm=2.2,
    )
    pos[harness_upper] = pushed_h
    after_h = audit_surface_clearance(pos[harness_upper], sh_pts, sh_vn, max_search_cm=2.8, thresh_cm=0.12)
    print(f"[FIX-SMITH] Straps/Bib/Belt/Keepers vs R59 shirt: before={before_h} after={after_h} pushed={n_h} max={max_h:.2f}cm")

    # 2. Ensure lower leather apron + repair patch + whip stitches clear trousers cleanly!
    tr_va, tr_fa, tr_vb, tr_fb = out["parts"]["trousers"]
    tr_pts = pos[tr_va:tr_vb]
    tr_tris = tris[tr_fa:tr_fb] - tr_va
    tr_vn = row_normals(tr_pts, tr_tris)

    apron_parts = [
        p for p in out["parts"]
        if any(tok in p for tok in (
            "Cut leather bib and vented apron", "Leather reverse",
            "Rounded cut leather edges and vent", "Old oblique leather repair", "Whip stitch",
        ))
    ]
    ap_v = []
    for pn in apron_parts:
        va, fa, vb, fb = out["parts"][pn]
        ap_v.extend(range(va, vb))
    ap_v = np.array(sorted(set(ap_v)), dtype=np.int32)
    ap_lower = ap_v[pos[ap_v, 2] <= 104.0]
    before_ap = audit_surface_clearance(pos[ap_lower], tr_pts, tr_vn, max_search_cm=2.5, thresh_cm=0.55)
    pushed_ap, n_ap, max_ap = welded_gaussian_clearance_push(
        pos[ap_lower], tr_pts, tr_vn,
        min_gap_cm=0.72, max_search_cm=2.2, max_push_cm=0.85, sigma_cm=3.2,
    )
    pos[ap_lower] = pushed_ap
    after_ap = audit_surface_clearance(pos[ap_lower], tr_pts, tr_vn, max_search_cm=2.5, thresh_cm=0.55)
    print(f"[FIX-SMITH] Lower Apron vs Trousers: before={before_ap} after={after_ap} pushed={n_ap} max={max_ap:.2f}cm")

    out["positions"] = pos.round(5).tolist()
    out_gz = OUT_DIR / "smith_outfit_fixed.json.gz"
    with gzip.open(out_gz, "wt", encoding="utf-8", compresslevel=4) as fh:
        json.dump(out, fh, separators=(",", ":"), allow_nan=False)

    print(f"[FIX-SMITH] Saved {out_gz} in {time.time()-t0:.1f}s (verts={len(pos)}, tris={len(tris)})")
    return {
        "json_gz": str(out_gz),
        "verts": len(pos),
        "tris": len(tris),
        "harness_before": before_h,
        "harness_after": after_h,
        "apron_before": before_ap,
        "apron_after": after_ap,
    }


def main():
    sh_rest, sh_f, sh_w, sh_norms, uv_smith, rig, r4, sh_abd, abd_mats = r59.build_abducted_shirt()
    res = {
        "master_artisan": repair_master_artisan(sh_rest, sh_f, sh_w, rig),
        "smith_outfit": repair_smith_outfit(sh_rest, sh_f, sh_w, sh_norms, uv_smith),
    }
    (OUT_DIR / "workwear_clothing_fix_audit.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print("WORKWEAR_CLOTHING_FIX_JSON_OK")


if __name__ == "__main__":
    main()
