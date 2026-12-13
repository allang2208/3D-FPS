"""Author 10 SkeletalMesh variants (Jason & Kaitlin x 5 boot-cut profiles) + pickup for
Bandit Marksman Tapered Rider Trousers (`ue_bandit_pants` / `BanditMarksmanSet20261209`).

Matched 1:1 to approved concept blueprints (`bandit_marksman_turnaround_v1` & Panel 4):
  - Matte charcoal-black heavy 2/2 twill tailored trousers (`BM_DarkTwill`) with agile tapered leg cut,
    natural pelvic/seat ease, and subtle knee articulation pleats.
  - Waistband with dark oiled-leather trim & 6 belt loops (`BM_OiledLeather`) + knotted front braided
    rawhide drawstring (`BM_RawhideCord`), strictly pelvis/spine_01 weighted on upper 4.2 cm so crouch
    never distorts the waist.
  - Matte dark charcoal-suede knee & inner-thigh riding/archery-kneel reinforcement patches (`BM_DarkSuede`)
    edged cleanly with slim stitched leather welts (`BM_OiledLeather`).
  - Clean 5-boot-cut lower calf taper compatible with Bandit Fold-Cuff Boots and all wardrobe boots.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

from bm_geom import (
    PROD_SET,
    GarmentBuilder,
    WeightSampler,
    blend_weights_with_unified_waist,
    compute_vertex_normals,
    find_native_body,
    normalize_weights,
    save_json,
    smoothstep,
    unit,
)

PANTS_OUT_DIR = PROD_SET / "Pants/Authored"


def _sanitize_waist_weights(pts, weights, bmap, z_top, sc):
    """Unify upper pelvis & waistband skinning 1:1 with `ue_bandit_tunic` and Slot-10 belts
    via `eval_unified_waist_weights` (zero thigh pull & zero waist shear during AimUp/Crouch/Sprint!)."""
    return blend_weights_with_unified_waist(pts, weights, bmap, sc=sc, mode="lower")


def build_bm_pants_variant(body: str, suffix: str):
    is_female = (body == "Kaitlin")
    sc = 0.94 if is_female else 1.00
    name = f"pants{suffix}_{body}"

    donor = json.loads(find_native_body(body).read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    bones = donor["bones"]
    bmap = {b["name"]: b for b in bones}
    weights = donor["weights"]

    th_l = np.asarray(bmap["thigh_l"]["position"], dtype=np.float64)
    th_r = np.asarray(bmap["thigh_r"]["position"], dtype=np.float64)
    cf_l = np.asarray(bmap["calf_l"]["position"], dtype=np.float64)
    cf_r = np.asarray(bmap["calf_r"]["position"], dtype=np.float64)
    ft_l = np.asarray(bmap["foot_l"]["position"], dtype=np.float64)
    ft_r = np.asarray(bmap["foot_r"]["position"], dtype=np.float64)

    z_top = 102.2 if is_female else 104.5
    z_ankle = 12.8 if is_female else 13.9
    z_crotch = float(0.5 * (th_l[2] + th_r[2])) - 7.0 * sc
    z_knee = float(0.5 * (cf_l[2] + cf_r[2]))

    # Exact 5 boot-cut heights matching FPSGAME wardrobe boots
    boot_cut_z = {
        "":      z_ankle,
        "_low":  17.5 * sc,
        "_mid":  26.5 * sc,
        "_high": 32.5 * sc,
        "_boot": 32.0 * sc,
    }[suffix]

    # Include spine_02 so ZERO anterior waist triangles get dropped (100% watertight high waist!)
    lower_ids = {
        b["index"] for b in bones
        if b["name"].startswith(("pelvis", "spine_01", "spine_02", "thigh", "calf", "foot", "ball"))
    }
    v_is_lower = np.array([
        sum(float(w) for bi, w in wl if int(bi) in lower_ids) > 0.50
        for wl in weights
    ], dtype=bool)
    v_in_z = (pts[:, 2] <= z_top + 1.5) & (pts[:, 2] >= boot_cut_z - 1.5) & (np.abs(pts[:, 0]) < 24.0)
    t_keep = v_is_lower[tris].all(axis=1) & v_in_z[tris].all(axis=1)
    kept_tris = tris[t_keep]

    used_v = np.unique(kept_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    p = pts[used_v].copy()
    f = v_remap[kept_tris]
    w = [weights[int(i)] for i in used_v]
    n = compute_vertex_normals(p, f)

    # Clamp boundary vertices cleanly to z_top and boot_cut_z
    p[:, 2] = np.clip(p[:, 2], boot_cut_z, z_top)

    # Tailored agile rider-trouser cloth ease (snug waist fit for zero tunic/shirt poke-through, sleek boot-tuck below z_boot_tuck!)
    z_tuck_top = 34.5 if not is_female else 32.2
    tuck_f = 1.0 - smoothstep((p[:, 2] - (z_tuck_top - 4.5 * sc)) / (4.5 * sc)) if suffix in ("_mid", "_high", "_boot") else np.zeros(len(p))
    base_ease = (0.58 if is_female else 0.65) * sc
    waist_slim_t = smoothstep((p[:, 2] - (z_top - 6.8 * sc)) / (6.8 * sc))
    waist_target = (0.45 if is_female else 0.45) * sc
    pelvis_ease = 0.24 * sc * smoothstep((p[:, 2] - z_crotch) / (10.0 * sc)) * (1.0 - smoothstep((p[:, 2] - (z_top - 7.5 * sc)) / (4.5 * sc)))
    # Subtle knee articulation pleats & natural drape around knee
    knee_pleat = 0.16 * sc * np.exp(-(((p[:, 2] - z_knee) / (3.8 * sc)) ** 2)) * np.clip(n[:, 1], 0.0, 1.0)
    upper_ease = base_ease * (1.0 - waist_slim_t) + waist_target * waist_slim_t
    ease = (upper_ease + pelvis_ease + knee_pleat) * (1.0 - 0.65 * tuck_f) + 0.18 * sc * tuck_f
    p = p + n * ease[:, None]

    # Smooth pelvic/crotch seat slightly so trousers drape like tailored twill rather than vacuum skin
    crotch_m = (p[:, 2] > z_crotch - 4.0 * sc) & (p[:, 2] < z_crotch + 10.0 * sc) & (np.abs(p[:, 0]) < 8.5 * sc)
    if np.any(crotch_m):
        p[crotch_m, 1] += 0.25 * sc * np.where(p[crotch_m, 1] > 0.0, 1.0, -0.6)

    n = compute_vertex_normals(p, f)
    w = _sanitize_waist_weights(p, w, bmap, z_top, sc)
    wsampler = WeightSampler(p, w, k=4)

    # Cylindrical trouser UVs (physical 22 cm twill tile)
    uv = np.zeros((len(p), 2), dtype=np.float64)
    for sgn, th_b, cf_b in ((1.0, th_l, cf_l), (-1.0, th_r, cf_r)):
        m = (p[:, 0] * sgn >= 0.0)
        cx = np.where(p[m, 2] > z_crotch, 0.0, 0.5 * (th_b[0] + cf_b[0]))
        cy = 0.5 * (th_b[1] + cf_b[1])
        ang = np.arctan2(p[m, 0] - cx, p[m, 1] - cy)
        uv[m, 0] = (ang + math.pi) / math.tau * 2.2
        uv[m, 1] = p[m, 2] / 22.0

    # Keep the main rider trousers 100% seamless tailored cavalry-twill (`BM_DarkTwill`) —
    # ZERO jagged per-triangle zigzag material seams across the crotch/inner thigh!
    builder = GarmentBuilder()
    builder.add_mesh(p, f, uv, "BM_DarkTwill", w, normals=n, smooth=True)
    p_kd = cKDTree(p)

    # 1. Sculpted Contoured Inner-Thigh Suede Riding-Grip Panels (`BM_DarkSuede`, KDTree-projected & Gaussian-smoothed -> ZERO wavy edges!)
    #    AND Ergonomic Arched Articulated Kneeling Guards with Twin Flex-Pleats, Rear Cinch Strap & Iron Buckle!
    for side, sgn, th_b, cf_b, ft_b in (("l", 1.0, th_l, cf_l, ft_l), ("r", -1.0, th_r, cf_r, ft_r)):
        # 1a. Ultra-Smooth Conformal 3D Inner-Thigh Velvety Suede Riding Panel (sewn flush, razor-clean almond contour!)
        m_th = (p[:, 0] * sgn > 0.3) & (p[:, 2] >= z_knee + 4.5 * sc) & (p[:, 2] <= z_crotch + 1.0 * sc)
        if int(m_th.sum()) >= 24:
            tp = p[m_th]
            tn = n[m_th]
            tp_kd = cKDTree(tp)
            Nu_it, Nv_it = 16, 16
            z_it0, z_it1 = z_knee + 7.6 * sc, z_crotch - 2.2 * sc
            P_it = np.zeros((Nu_it, Nv_it, 3), dtype=np.float64)
            N_it = np.zeros((Nu_it, Nv_it, 3), dtype=np.float64)
            a_center = -0.50 * math.pi * sgn  # inward medial face of thigh
            for j in range(Nv_it):
                tv = j / (Nv_it - 1)
                zj = z_it0 + (z_it1 - z_it0) * tv
                span_a = (0.06 + 0.19 * math.sin(tv * math.pi)) * math.pi
                mj = np.abs(tp[:, 2] - zj) <= 2.5 * sc
                pts_j = tp[mj] if int(mj.sum()) >= 8 else tp
                cx_j, cy_j = float(np.median(pts_j[:, 0])), float(np.median(pts_j[:, 1]))
                for i in range(Nu_it):
                    tu = (i / (Nu_it - 1)) * 2.0 - 1.0
                    a_ij = ((a_center + tu * span_a + math.pi) % math.tau) - math.pi
                    d_r = np.array([math.sin(a_ij), math.cos(a_ij), 0.0])
                    q_pt = np.array([cx_j, cy_j, zj]) + (10.5 * sc) * d_r
                    _, idx_k = tp_kd.query(q_pt, k=min(8, len(tp)))
                    ps = tp[idx_k].mean(axis=0)
                    ns = unit(tn[idx_k].mean(axis=0))
                    # Feather smoothly to +0.04 cm at edges and +0.13 cm at center!
                    loft = (0.04 + 0.09 * math.sin(tv * math.pi) * (1.0 - tu * tu)) * sc
                    P_it[i, j] = ps + ns * loft
                    N_it[i, j] = ns
            for ax_s in (0, 1):
                P_it = gaussian_filter1d(P_it, sigma=1.05, axis=ax_s, mode="nearest")
            # Re-verify strict positive outward clearance above trouser mesh (`>= +0.05*sc`)
            flat_it = P_it.reshape(-1, 3)
            _, idx_c = tp_kd.query(flat_it, k=4)
            ps_c = tp[idx_c].mean(axis=1)
            ns_c = unit(tn[idx_c].mean(axis=1))
            sd_c = np.sum((flat_it - ps_c) * ns_c, axis=1)
            need_p = sd_c < (0.05 * sc)
            if np.any(need_p):
                flat_it[need_p] += ns_c[need_p] * ((0.06 * sc) - sd_c[need_p])[:, None]
            P_it = flat_it.reshape(P_it.shape)
            N_it = ns_c.reshape(N_it.shape)
            UV_it = np.stack([np.linspace(0.0, 0.55, Nu_it)[:, None] * np.ones((1, Nv_it)), np.linspace(0.0, 0.65, Nv_it)[None, :] * np.ones((Nu_it, 1))], axis=-1)
            builder.add_thick_grid_plate(
                P_it, N_it, 0.08 * sc, UV_it, "BM_DarkSuede", wsampler.sample,
                wrap_u=False, close_back=False,
            )

        # 1b. Sculpted Ergonomic Arched Kneeling Guard (`BM_DarkSuede` + 2 Horizontal Flex-Pleats + Slim Cinch Strap & Buckle!)
        m_leg = (p[:, 0] * sgn > 0.4) & (p[:, 2] >= z_knee - 10.0 * sc) & (p[:, 2] <= z_knee + 12.0 * sc)
        if int(m_leg.sum()) < 20:
            continue
        lp = p[m_leg]
        Nu_k, Nv_k = 20, 16
        ang_k = np.linspace(-0.44 * math.pi, 0.44 * math.pi, Nu_k)
        P_kn = np.zeros((Nu_k, Nv_k, 3), dtype=np.float64)
        N_kn = np.zeros((Nu_k, Nv_k, 3), dtype=np.float64)
        for i in range(Nu_k):
            tu = (i / (Nu_k - 1)) * 2.0 - 1.0  # -1..+1 across knee width
            # Arched ergonomic kneeling-pad silhouette: taller over kneecap center, tapered cleanly at sides!
            arch_ext = (2.60 * (1.0 - tu * tu)) * sc
            z_lo_i = z_knee - (5.6 * sc + 0.85 * arch_ext)
            z_hi_i = z_knee + (5.8 * sc + arch_ext)
            a_i = ang_k[i]
            d_r = np.array([math.sin(a_i), math.cos(a_i), 0.0])
            for j in range(Nv_k):
                tv = j / (Nv_k - 1)
                zj = z_lo_i + (z_hi_i - z_lo_i) * tv
                mj = np.abs(lp[:, 2] - zj) <= 1.8 * sc
                if not np.any(mj):
                    mj = np.ones(len(lp), dtype=bool)
                pts_j = lp[mj]
                cx_j, cy_j = float(np.median(pts_j[:, 0])), float(np.median(pts_j[:, 1]))
                ang_j = np.arctan2(pts_j[:, 0] - cx_j, pts_j[:, 1] - cy_j)
                rad_j = np.hypot(pts_j[:, 0] - cx_j, pts_j[:, 1] - cy_j)
                da = np.abs((ang_j - a_i + math.pi) % math.tau - math.pi)
                ma = da <= 0.24
                r_k = float(np.percentile(rad_j[ma], 93.0)) if np.any(ma) else float(np.median(rad_j))
                # Twin crisp horizontal articulation cushioning bolsters across the patella + soft beveled edge!
                pleat_rib = 0.34 * sc * (0.52 + 0.48 * math.cos((tv - 0.5) * 4.0 * math.pi)) * math.sin(tv * math.pi) * (1.0 - 0.45 * tu * tu)
                edge_bev = (0.10 + 0.12 * math.sin(tv * math.pi) * (1.0 - 0.45 * tu * tu)) * sc
                P_kn[i, j] = np.array([cx_j, cy_j, zj]) + (r_k + edge_bev + pleat_rib) * d_r
                N_kn[i, j] = d_r
        # Recompute smooth curved 3D normals so kneecap pleats catch lighting crisply
        dPk_u = np.gradient(P_kn, axis=0)
        dPk_v = np.gradient(P_kn, axis=1)
        Nk_raw = np.cross(dPk_v, dPk_u)
        Nk_sgn = np.where(np.sum(Nk_raw * N_kn, axis=-1, keepdims=True) >= 0.0, 1.0, -1.0)
        N_kn = unit(Nk_raw * Nk_sgn)
        UV_kn = np.stack([np.linspace(0.0, 0.55, Nu_k)[:, None] * np.ones((1, Nv_k)), np.linspace(0.0, 0.55, Nv_k)[None, :] * np.ones((Nu_k, 1))], axis=-1)
        builder.add_thick_grid_plate(
            P_kn, N_kn, 0.20 * sc, UV_kn, "BM_DarkSuede", wsampler.sample,
            wrap_u=False, close_back=False, rim_mat="BM_StitchedLeather",
            rim_edges=("v0", "v1", "u0", "u1"), rim_radius=0.10 * sc,
        )
        # Oxidized-iron reinforcement rivets at outer knee-patch corners
        for j_rv in (2, Nv_k - 3):
            i_rv = Nu_k - 2 if sgn > 0 else 1
            builder.add_rivet(P_kn[i_rv, j_rv] + N_kn[i_rv, j_rv] * (0.14 * sc), N_kn[i_rv, j_rv], radius=0.22 * sc, height=0.14 * sc, mat_name="BM_OxidizedIron", weight_fn=wsampler.sample)

        # Slim oiled-leather lower-knee cinch strap & miniature forged iron buckle on outer flank!
        z_str = z_knee - 5.2 * sc
        ms_j = np.abs(lp[:, 2] - z_str) <= 1.8 * sc
        if int(ms_j.sum()) >= 12:
            pts_s = lp[ms_j]
            cx_s, cy_s = float(np.median(pts_s[:, 0])), float(np.median(pts_s[:, 1]))
            ang_s = np.arctan2(pts_s[:, 0] - cx_s, pts_s[:, 1] - cy_s)
            rad_s = np.hypot(pts_s[:, 0] - cx_s, pts_s[:, 1] - cy_s)
            a_ks = np.linspace(-math.pi, math.pi, 36, endpoint=False)
            c_ks, n_ks = [], []
            for ak in a_ks:
                da = np.abs((ang_s - ak + math.pi) % math.tau - math.pi)
                ma = da <= 0.26
                rk = float(np.percentile(rad_s[ma], 91.0)) if np.any(ma) else float(np.median(rad_s))
                # Step snugly over front knee-guard pad (`|ak| < 0.44*pi`), tight flush hug around calf/back!
                over_kn = 0.18 * sc * float(smoothstep((0.46 * math.pi - abs(ak)) / (0.10 * math.pi)))
                dr = np.array([math.sin(ak), math.cos(ak), 0.0])
                c_ks.append(np.array([cx_s, cy_s, z_str]) + (rk + 0.08 * sc + over_kn) * dr)
                n_ks.append(dr)
            # Place miniature iron roller buckle on outer lateral side of knee (`+pi/2` left, `-pi/2` right)
            b_at = 0.75 if sgn > 0 else 0.25
            builder.add_strap_with_buckle(
                np.asarray(c_ks), np.asarray(n_ks), width=1.15 * sc, thickness=0.14 * sc, weight_fn=wsampler.sample,
                buckle_at=b_at, strap_mat="BM_OiledLeather", buckle_mat="BM_OxidizedIron", closed=True, rivets=True,
            )

    # 2. Tailored Low-Profile Waistband (`BM_DarkTwill` outer + `BM_DarkSuede` inner lining + 6 slim leather belt loops + flat rawhide drawstring!)
    #    Cleanly visible when worn standalone with cropped/tucked tops, yet <= +0.92 cm total radial stack so NEVER pokes through tunics/shirts!
    m_w = np.abs(p[:, 2] - (z_top - 1.35 * sc)) <= 2.0 * sc
    if int(m_w.sum()) > 20:
        wp = p[m_w]
        wx_c, wy_c = float(wp[:, 0].mean()), float(wp[:, 1].mean())
        wa = np.arctan2(wp[:, 0] - wx_c, wp[:, 1] - wy_c)
        wr = np.hypot(wp[:, 0] - wx_c, wp[:, 1] - wy_c)
        a_ring = np.linspace(-math.pi, math.pi, 48, endpoint=False)
        r_ring = np.array([
            float(np.percentile(wr[np.abs((wa - a + math.pi) % math.tau - math.pi) <= 0.22], 93.0))
            if np.any(np.abs((wa - a + math.pi) % math.tau - math.pi) <= 0.22) else float(np.median(wr))
            for a in a_ring
        ]) + 0.08 * sc
        r_ring = 0.25 * np.roll(r_ring, -1) + 0.50 * r_ring + 0.25 * np.roll(r_ring, 1)
        c_waist = np.column_stack([wx_c + r_ring * np.sin(a_ring), wy_c + r_ring * np.cos(a_ring), np.full_like(a_ring, z_top - 1.35 * sc)])
        n_waist = unit(np.column_stack([np.sin(a_ring), np.cos(a_ring), np.zeros_like(a_ring)]))
        builder.add_strap_with_buckle(
            c_waist, n_waist, width=2.65 * sc, thickness=0.14 * sc, weight_fn=wsampler.sample,
            buckle_at=None, strap_mat="BM_DarkTwill", closed=True, rivets=False,
        )
        # Soft dark velvety suede interior waistband lining (clean finish visible inside standalone trousers & pickup!)
        c_w_in = np.column_stack([wx_c + (r_ring - 0.22 * sc) * np.sin(a_ring), wy_c + (r_ring - 0.22 * sc) * np.cos(a_ring), np.full_like(a_ring, z_top - 1.45 * sc)])
        builder.add_strap_with_buckle(
            c_w_in, -n_waist, width=2.85 * sc, thickness=0.10 * sc, weight_fn=wsampler.sample,
            buckle_at=None, strap_mat="BM_DarkSuede", closed=True, rivets=False,
        )
        # 6 flush low-profile oiled-leather trouser belt loops neatly spaced around waistband
        for a_lp in (-0.75 * math.pi, -0.45 * math.pi, -0.18 * math.pi, 0.18 * math.pi, 0.45 * math.pi, 0.75 * math.pi):
            i_lp = int(np.argmin(np.abs(a_ring - a_lp)))
            p_lp, n_lp = c_waist[i_lp] + n_waist[i_lp] * (0.10 * sc), n_waist[i_lp]
            lp_c = np.array([p_lp + np.array([0.0, 0.0, dz * sc]) + n_lp * (0.06 * sc * math.cos(dz / 1.45 * 0.5 * math.pi)) for dz in np.linspace(-1.40, 1.40, 6)])
            builder.add_tube(lp_c, 0.11 * sc, "BM_OiledLeather", wsampler.sample, n_sides=6, closed=False, ref_up=n_lp)
        # Compact flat front braided rawhide trouser drawstring knot (stays strictly inside tunic under-layer!)
        p_fr = np.array([wx_c, wy_c + float(r_ring[24]) + 0.13 * sc, z_top - 1.35 * sc])
        n_fr = np.array([0.0, 1.0, 0.0])
        builder.add_rivet(p_fr, n_fr, radius=0.30 * sc, height=0.14 * sc, mat_name="BM_RawhideCord", weight_fn=wsampler.sample)
        for s_d in (-1.0, 1.0):
            pts_d = np.array([
                p_fr + np.array([s_d * 0.18 * sc, 0.07 * sc, -0.1 * sc]),
                p_fr + np.array([s_d * 0.72 * sc, 0.08 * sc, -1.8 * sc]),
                p_fr + np.array([s_d * 0.98 * sc, 0.06 * sc, -3.9 * sc]),
            ])
            builder.add_tube(pts_d, 0.085 * sc, "BM_RawhideCord", wsampler.sample, n_sides=6, closed=False, ref_up=n_fr, uv_scale=4.0)

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor["skeleton"],
        source_tag=f"BanditMarksmanSet20261209/Pants/{name}",
        extra={"body": body, "boot_cut": suffix},
    )
    save_json(PANTS_OUT_DIR / f"{name}.json.gz", out_mesh, gz=True)

    if body == "Jason" and suffix == "":
        _save_pants_pickup(out_mesh)
    return name, len(out_mesh["positions"]), len(out_mesh["triangles"])


def _save_pants_pickup(jason_mesh):
    pts = np.asarray(jason_mesh["positions"], dtype=np.float64).copy()
    nrms = np.asarray(jason_mesh["normals"], dtype=np.float64).copy()
    # Lay neatly folded flat on ground: rotate 90 deg around X so front (+Y) faces +Z up!
    ctr = pts.mean(axis=0)
    p = pts - ctr
    # Compress Y thickness slightly & fold legs neatly
    p_flat = np.column_stack([p[:, 0] * 0.88, -p[:, 2] * 0.52, p[:, 1] * 0.45])
    n_flat = unit(np.column_stack([nrms[:, 0], -nrms[:, 2], nrms[:, 1]]))
    p_flat[:, 2] -= float(p_flat[:, 2].min())
    p_flat[:, 0] -= float(0.5 * (p_flat[:, 0].min() + p_flat[:, 0].max()))
    p_flat[:, 1] -= float(0.5 * (p_flat[:, 1].min() + p_flat[:, 1].max()))
    pk = dict(jason_mesh)
    pk["positions"] = np.round(p_flat, 5).tolist()
    pk["normals"] = np.round(n_flat, 5).tolist()
    pk["source"] = "BanditMarksmanSet20261209/Pants/Pickup"
    save_json(PANTS_OUT_DIR / "pickup_bm_pants.json.gz", pk, gz=True)


def main():
    print("Authoring 10 Bandit Marksman Rider Trousers variants (Jason & Kaitlin x 5 boot cuts)...", flush=True)
    for body in ("Jason", "Kaitlin"):
        for suf in ("", "_low", "_mid", "_high", "_boot"):
            nm, nv, nt = build_bm_pants_variant(body, suf)
            print(f"  BM_PANTS {nm:20s}: verts={nv:6d} tris={nt:6d}", flush=True)


if __name__ == "__main__":
    main()
