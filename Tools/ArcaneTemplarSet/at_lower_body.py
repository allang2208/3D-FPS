"""Author 3P Sovereign Arcane-Templar Leg Armor (`pants` slot: Jason & Kaitlin x 5 boot-cut variants = 10 SkeletalMeshes)
and 3P Vertical-Fluted Platinum-Silver Greaves & Pointed Gothic Sabatons (`boots` slot: Jason & Kaitlin = 2 SkeletalMeshes).

Matched 1:1 to approved V3 concept art (arcane-templar-v3-turnaround.jpg & v3-female-parts.jpg):
  Leg Armor (`ue_arcane_templar_legs`):
    - Charcoal-ebony diamond-quilted gold-stitched arming trousers (AT_QuiltedSleeve)
    - Smoothly draped dark riveted 4-in-1 chainmail groin apron (AT_DarkMaille) peeking cleanly between
      the cuirass's twin vertical hanging gold-brocade stoles
    - Vertical-fluted Gothic AT_PlatinumSteel thigh Cuisses (3 crisp raised vertical Gothic flute ribs
      + subtle recessed blued-steel shadow grooves + AT_AntiqueGold lower rim + matte AT_EbonyLeather rear straps)
    - Sculpted Cathedral-Crest Winged Knee Poleyns (pointed central patella ridge, Gothic lateral fan-wing,
      upper/lower articulating collar lames, AT_AntiqueGold border trim)
  Boots (`ue_arcane_templar_boots`):
    - Tall closed anatomical vertical-fluted AT_PlatinumSteel Shin Greaves terminating cleanly just BELOW patella
      (zero conflict with `pants` knee poleyns!), central Gothic shin ridge + flanking vertical flutes,
      AT_AntiqueGold top & ankle trim + matte AT_EbonyLeather rear calf straps & gold buckles
    - Matte AT_EbonyLeather ankle gusset + 5-lame articulated pointed Gothic AT_PlatinumSteel Sabatons + dark battle sole
"""
import json
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d

from at_geom import (
    ArmorBuilder,
    DONOR_SET,
    SET,
    WeightSampler,
    compute_vertex_normals,
    normalize_weights,
    save_json,
    smoothstep,
    unit,
)

LEGS_OUT_DIR = SET / "LegArmor/Authored"
BOOTS_OUT_DIR = SET / "Boots/Authored"


class LegTubeFrame:
    def __init__(self, pts, mask, p_top, p_bot, side):
        self.side = side
        self.sgn = 1.0 if side == "l" else -1.0
        self.p0 = np.asarray(p_top, dtype=np.float64)
        self.p1 = np.asarray(p_bot, dtype=np.float64)
        vec = self.p1 - self.p0
        self.L = float(np.linalg.norm(vec))
        self.ax = vec / max(self.L, 1e-6)
        fwd = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        self.fwd = unit(fwd - self.ax * float(np.dot(fwd, self.ax)))
        lat = np.array([self.sgn, 0.0, 0.0], dtype=np.float64)
        lat = lat - self.ax * float(np.dot(lat, self.ax)) - self.fwd * float(np.dot(lat, self.fwd))
        self.lat = unit(lat)

        lpts = pts[mask]
        s_v, th_v, r_v = self.world_to_leg(lpts)
        self.s_min = float(np.percentile(s_v, 1.0))
        self.s_max = float(np.percentile(s_v, 99.0))

        ns, nt = 48, 48
        self.s_grid = np.linspace(max(-3.0, self.s_min), min(self.L + 3.0, self.s_max), ns)
        self.th_grid = np.linspace(-np.pi, np.pi, nt, endpoint=False)
        R_tab = np.full((ns, nt), np.nan, dtype=np.float64)
        ds = (self.s_grid[-1] - self.s_grid[0]) / max(ns - 1, 1)
        dth = 2.0 * np.pi / nt
        for i, sg in enumerate(self.s_grid):
            ms = np.abs(s_v - sg) <= max(ds * 1.4, 1.0)
            if not np.any(ms):
                continue
            ths, rs = th_v[ms], r_v[ms]
            for j, tg in enumerate(self.th_grid):
                da = np.abs(((ths - tg + np.pi) % (2.0 * np.pi)) - np.pi)
                mt = da <= dth * 1.35
                if np.any(mt):
                    R_tab[i, j] = float(np.percentile(rs[mt], 98.5))
        for i in range(ns):
            ok = np.isfinite(R_tab[i])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[i] = np.interp(self.th_grid, self.th_grid[idx], R_tab[i, idx], period=2.0 * np.pi)
        for j in range(nt):
            ok = np.isfinite(R_tab[:, j])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[:, j] = np.interp(self.s_grid, self.s_grid[idx], R_tab[idx, j])
        R_tab = gaussian_filter1d(R_tab, sigma=0.85, axis=1, mode="wrap")
        R_tab = gaussian_filter1d(R_tab, sigma=0.85, axis=0, mode="nearest")
        self.R_tab = np.clip(R_tab, 3.2, 13.8)

    def world_to_leg(self, pts):
        rel = np.asarray(pts, dtype=np.float64) - self.p0
        s = rel @ self.ax
        af, al = rel @ self.fwd, rel @ self.lat
        return s, np.arctan2(al, af), np.sqrt(af * af + al * al)

    def sample_r(self, s, theta):
        s_arr = np.asarray(s, dtype=np.float64)
        th_arr = ((np.asarray(theta, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        ns, nt = self.R_tab.shape
        fs = np.clip((s_arr - self.s_grid[0]) / max(self.s_grid[-1] - self.s_grid[0], 1e-6) * (ns - 1), 0.0, ns - 1.0001)
        ft = ((th_arr + np.pi) / (2.0 * np.pi) * nt) % nt
        i0, j0 = np.floor(fs).astype(np.int32), np.floor(ft).astype(np.int32) % nt
        i1, j1 = np.minimum(i0 + 1, ns - 1), (j0 + 1) % nt
        ws, wt = fs - i0, ft - np.floor(ft)
        r0 = self.R_tab[i0, j0] * (1.0 - wt) + self.R_tab[i0, j1] * wt
        r1 = self.R_tab[i1, j0] * (1.0 - wt) + self.R_tab[i1, j1] * wt
        return r0 * (1.0 - ws) + r1 * ws

    def eval(self, s, theta, clearance, bump=0.0):
        s, theta = np.asarray(s, dtype=np.float64), np.asarray(theta, dtype=np.float64)
        r = self.sample_r(s, theta) + clearance + bump
        nrm = unit(np.cos(theta)[..., None] * self.fwd + np.sin(theta)[..., None] * self.lat)
        return self.p0 + s[..., None] * self.ax + r[..., None] * nrm, nrm


def build_leg_armor_variant(body, suffix):
    is_female = (body == "Kaitlin")
    sc = 0.94 if is_female else 1.00
    sc_leg = 0.91 if is_female else 1.00
    name = f"legs{suffix}_{body}"
    src_path = DONOR_SET / f"FieldTrousersR2/Authored/pants{suffix}_{body}.json"
    donor = json.loads(src_path.read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    slots = donor["material_slots"]
    bones = donor["bones"]
    bmap = {b["name"]: b for b in bones}
    weights = donor["weights"]

    drop_names = {"FT_Hardware", "FT_Thread", "FT_Webbing", "FT_Zipper", "FT_Button"}
    keep_s = {i for i, n in enumerate(slots) if n not in drop_names}
    base_tris = tris[np.array([int(m) in keep_s for m in tms], dtype=bool)]
    used_v = np.unique(base_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris]
    b_w = [weights[int(i)] for i in used_v]

    th_l = np.asarray(bmap["thigh_l"]["position"], dtype=np.float64)
    th_r = np.asarray(bmap["thigh_r"]["position"], dtype=np.float64)
    cf_l = np.asarray(bmap["calf_l"]["position"], dtype=np.float64)
    cf_r = np.asarray(bmap["calf_r"]["position"], dtype=np.float64)
    pel = np.asarray(bmap["pelvis"]["position"], dtype=np.float64)

    # V20 CONTINUOUS ATHLETIC ANATOMICAL LEG SLIMMING (eliminates baggy FieldTrousersR2 cargo pockets & 20 cm balloon knees!):
    # Smoothly sculpts thigh -> knee -> calf with ZERO un-clamped knee gap, keeping clean breathing space between inner thighs!
    for side, p_th, p_cf, sgn in (("l", th_l, cf_l, 1.0), ("r", th_r, cf_r, -1.0)):
        ax = unit(p_cf - p_th)
        L_th = float(np.linalg.norm(p_cf - p_th))
        p_ft = np.asarray(bmap[f"foot_{side}"]["position"], dtype=np.float64)
        ax_sh = unit(p_ft - p_cf)
        L_sh = float(np.linalg.norm(p_ft - p_cf))

        # 1) Thigh + Knee continuous taper (s_a/L_th in [-0.04, 1.12] -> covers hip transition cleanly through full knee!)
        idx = np.flatnonzero((b_pts[:, 0] * sgn > 0.6) & (b_pts[:, 2] < p_th[2] + 1.5 * sc) & (b_pts[:, 2] >= p_cf[2] - 3.5 * sc))
        if len(idx):
            rel = b_pts[idx] - p_th
            s_a = rel @ ax
            t_th = np.clip(s_a / max(L_th, 1.0), 0.0, 1.12)
            rad_v = rel - s_a[:, None] * ax
            r_cur = np.linalg.norm(rad_v, axis=1)
            # Athletic knight leg radius: upper thigh 8.5 -> mid thigh 6.9 -> sleek knee 5.25 cm!
            r_cap = np.interp(
                t_th,
                [0.00, 0.14, 0.35, 0.60, 0.82, 0.96, 1.05, 1.12],
                [9.40, 8.35, 7.45, 6.55, 5.70, 5.22, 5.10, 5.05],
            ) * sc_leg
            # Smoothly blend in over upper hip transition (t_th 0.0..0.12) so waist/pelvis stays seamless
            blend_in = smoothstep(t_th / 0.12)
            excess = np.maximum(0.0, r_cur - r_cap) * blend_in
            if np.any(excess > 0.0):
                b_pts[idx] -= unit(rad_v) * (excess * 0.94)[:, None]
            # Extra slight medial thigh tailoring for crisp inner-thigh silhouette separation
            m_med = (b_pts[idx, 0] * sgn < 3.6 * sc) & (t_th > 0.14) & (t_th < 0.88)
            if np.any(m_med):
                pull_m = (3.6 * sc - b_pts[idx[m_med], 0] * sgn) * 0.24
                b_pts[idx[m_med], 0] += sgn * pull_m

        # 2) Calf + Ankle continuous taper (strictly inside sleek V20 greaves on boot-cut variants -> ZERO cloth bleed!)
        cidx = np.flatnonzero((b_pts[:, 0] * sgn > 0.4) & (b_pts[:, 2] < p_cf[2] - 2.0 * sc))
        if len(cidx):
            rel_c = b_pts[cidx] - p_cf
            s_c = rel_c @ ax_sh
            t_sh = np.clip(s_c / max(L_sh, 1.0), 0.0, 1.0)
            rad_c = rel_c - s_c[:, None] * ax_sh
            rc_cur = np.linalg.norm(rad_c, axis=1)
            if suffix in ("_boot", "_high", "_tactical", "_short"):
                rc_cap = np.interp(t_sh, [0.0, 0.20, 0.50, 0.80, 1.0], [4.90, 4.78, 4.02, 3.22, 3.05]) * sc_leg
                pull_k = 0.96
            else:
                rc_cap = np.interp(t_sh, [0.0, 0.22, 0.52, 0.82, 1.0], [5.25, 5.20, 4.45, 3.68, 3.55]) * sc_leg
                pull_k = 0.92
            ex_c = np.maximum(0.0, rc_cur - rc_cap)
            if np.any(ex_c > 0.0):
                b_pts[cidx] -= unit(rad_c) * (ex_c * pull_k)[:, None]

    wsampler = WeightSampler(b_pts, b_w, k=5)

    m_fly = (np.abs(b_pts[:, 0]) < 7.5 * sc) & (b_pts[:, 2] > pel[2] - 15.0 * sc) & (b_pts[:, 2] < pel[2] + 3.0 * sc) & (b_pts[:, 1] > pel[1] - 1.5 * sc)
    if np.any(m_fly):
        y_med_fly = float(np.percentile(b_pts[m_fly, 1], 70.0))
        b_pts[m_fly, 1] -= np.maximum(0.0, b_pts[m_fly, 1] - y_med_fly) * 0.65

    b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
    is_left = b_pts[:, 0] >= 0.0
    ang_leg = np.arctan2(b_pts[:, 0] - np.where(is_left, th_l[0], th_r[0]), b_pts[:, 1] - np.where(is_left, th_l[1], th_r[1]))
    b_uv[:, 0] = (ang_leg + np.pi) * 8.0 / 28.0
    b_uv[:, 1] = (b_pts[:, 2] - 12.0) / 28.0

    builder = ArmorBuilder()
    b_nrm = compute_vertex_normals(b_pts, b_tris)
    builder.add_mesh(b_pts, b_tris, b_uv, "AT_QuiltedSleeve", b_w, normals=b_nrm, smooth=True)

    # 1. DRAPED DARK RIVETED MAILLE GROIN APRON (peeks cleanly between twin hanging gold stoles -> exact V3!)
    bi_pel = bmap["pelvis"]["index"]
    bi_th_l = bmap["thigh_l"]["index"]
    bi_th_r = bmap["thigh_r"]["index"]

    def w_brayette(q):
        q = np.asarray(q, dtype=np.float64)
        out = []
        for pt in q:
            td = smoothstep((pel[2] - pt[2]) / (14.5 * sc))
            if abs(pt[0]) < 2.2 * sc:
                out.append(normalize_weights([(bi_pel, 1.0 - 0.16 * td), (bi_th_l, 0.08 * td), (bi_th_r, 0.08 * td)]))
            elif pt[0] > 0.0:
                tx = smoothstep((pt[0] - 1.5 * sc) / (7.5 * sc)) * 0.42 * td
                out.append(normalize_weights([(bi_pel, 1.0 - tx), (bi_th_l, tx)]))
            else:
                tx = smoothstep((-pt[0] - 1.5 * sc) / (7.5 * sc)) * 0.42 * td
                out.append(normalize_weights([(bi_pel, 1.0 - tx), (bi_th_r, tx)]))
        return out

    Nu_m, Nv_m = 23, 17
    UM, TM = np.meshgrid(np.linspace(-1.0, 1.0, Nu_m), np.linspace(0.0, 1.0, Nv_m), indexing="ij")
    XM = UM * (9.6 - 7.2 * (TM ** 1.35)) * sc
    ZM = (pel[2] + 3.4 * sc) * (1.0 - TM) + (pel[2] - (11.5 - 3.6 * (UM ** 2)) * sc) * TM
    front_cloth = b_pts[(np.abs(b_pts[:, 0]) < 12.5 * sc) & (b_pts[:, 2] > pel[2] - 17.0 * sc) & (b_pts[:, 2] < pel[2] + 6.0 * sc) & (b_pts[:, 1] > pel[1] - 1.0 * sc)]
    YM = np.zeros_like(XM)
    y_fb = float(np.percentile(front_cloth[:, 1], 88.0)) if len(front_cloth) else (pel[1] + 10.5 * sc)
    for i in range(Nu_m):
        for j in range(Nv_m):
            m_loc = (np.abs(front_cloth[:, 0] - XM[i, j]) < 2.6 * sc) & (np.abs(front_cloth[:, 2] - ZM[i, j]) < 2.4 * sc)
            YM[i, j] = float(np.percentile(front_cloth[m_loc, 1], 97.0)) if np.any(m_loc) else y_fb
    YM = gaussian_filter(0.5 * (YM + YM[::-1, :]), sigma=(1.6, 1.4), mode="nearest")
    YM += 0.85 * sc + 0.55 * sc * (1.0 - UM ** 2) * np.sin(np.pi * np.clip(TM, 0.05, 0.95)) - 0.55 * sc * (UM ** 2) * (0.4 + 0.6 * TM)
    for i in range(Nu_m):
        for j in range(Nv_m):
            m_chk = (np.abs(front_cloth[:, 0] - XM[i, j]) < 1.8 * sc) & (np.abs(front_cloth[:, 2] - ZM[i, j]) < 1.8 * sc)
            if np.any(m_chk):
                YM[i, j] = max(YM[i, j], float(front_cloth[m_chk, 1].max()) + 0.42 * sc)
    YM = gaussian_filter(YM, sigma=(0.75, 0.75), mode="nearest")
    pts_ml = np.stack([XM, YM, ZM], axis=-1)
    nrm_ml = unit(np.cross(np.gradient(pts_ml, axis=1), np.gradient(pts_ml, axis=0)))
    nrm_ml[nrm_ml[..., 1] < 0.0] *= -1.0
    uv_ml = np.stack([XM / 11.0, (ZM - 60.0) / 11.0], axis=-1)
    builder.add_thick_grid_plate(pts_ml, nrm_ml, 0.22, uv_ml, "AT_DarkMaille", w_brayette, wrap_u=False, close_back=True)

    def push_outside_leg(pts_arr, nrm_arr, leg_fr, min_clear=0.28):
        orig_sh = pts_arr.shape
        q = pts_arr.reshape(-1, 3).copy()
        n = nrm_arr.reshape(-1, 3)
        # Exclude medial crotch bridge (|X| < 2.6*sc) so thigh cuisse NEVER gets pushed inward across centerline!
        leg_cloth = b_pts[(b_pts[:, 0] * leg_fr.sgn > 2.6 * sc) & (b_pts[:, 2] < leg_fr.p0[2] + 3.0) & (b_pts[:, 2] > leg_fr.p1[2] - 10.0)]
        sc_all, thc_all, rc_all = leg_fr.world_to_leg(leg_cloth)

        def clamp_pass(arr_q, mc):
            sq, thq, rq = leg_fr.world_to_leg(arr_q)
            for idx_q in range(len(arr_q)):
                m = (np.abs(sc_all - sq[idx_q]) < 1.35 * sc) & (np.abs(((thc_all - thq[idx_q] + np.pi) % (2.0 * np.pi)) - np.pi) < 0.16)
                if np.any(m):
                    need = float(rc_all[m].max()) + mc - float(rq[idx_q])
                    if need > 0.0:
                        arr_q[idx_q] += n[idx_q] * need
            return arr_q

        q = clamp_pass(q, min_clear + 0.08 * sc)
        out_p = q.reshape(orig_sh)
        if out_p.ndim == 2 and len(out_p) >= 5:
            out_p = gaussian_filter1d(out_p, sigma=0.75, axis=0, mode="nearest")
        elif out_p.ndim == 3:
            out_p = gaussian_filter(out_p, sigma=(0.65, 0.65, 0.0), mode="nearest")
        return clamp_pass(out_p.reshape(-1, 3), min_clear).reshape(orig_sh)

    # 2. V20 SLEEK TAILORED VERTICAL-FLUTED GOTHIC THIGH CUISSES + SHARP V-CHEVRON KNEE POLEYNS!
    for side, p_th, p_cf, sgn in (("l", th_l, cf_l, 1.0), ("r", th_r, cf_r, -1.0)):
        bi_th = bmap[f"thigh_{side}"]["index"]
        bi_cf = bmap[f"calf_{side}"]["index"]
        # Exclude medial crotch bridge (|X| < 2.6*sc) from LegTubeFrame so thigh radius never spikes inward at crotch!
        m_th = (b_pts[:, 0] * sgn > 2.6 * sc) & (b_pts[:, 2] < p_th[2] + 2.0) & (b_pts[:, 2] > p_cf[2] - 8.0)
        fr = LegTubeFrame(b_pts, m_th, p_th, p_cf, side)
        # Smooth anatomical cap on upper-medial R_tab to prevent any residual crotch-seam bulge
        s_cap_vec = np.interp(
            np.clip(fr.s_grid / max(fr.L, 1.0), 0.0, 1.15),
            [0.0, 0.25, 0.55, 0.85, 1.0, 1.15],
            [8.25, 7.60, 6.70, 5.75, 5.35, 5.20],
        ) * sc_leg
        fr.R_tab = np.minimum(fr.R_tab, s_cap_vec[:, None])

        def w_cuisse(q, _bi_th=bi_th):
            return wsampler.sample(q, rigid_bone=_bi_th, blend_rigid=0.76)

        def w_poleyn(q, _bi_th=bi_th, _bi_cf=bi_cf, _p_cf=p_cf):
            q = np.asarray(q, dtype=np.float64)
            out = []
            for pt in q:
                tk = smoothstep((_p_cf[2] + 2.5 * sc - pt[2]) / (7.5 * sc))
                out.append(normalize_weights([(_bi_th, 1.0 - 0.55 * tk), (_bi_cf, 0.55 * tk)]))
            return out

        # 2a. Sleek Contoured Hard-Creased Gothic Thigh Cuisse (tailored front+lateral armor, clean medial hose -> ZERO crotch ear!)
        s_c0 = 5.6 * sc
        s_c1 = fr.L - 4.4 * sc
        # Exact angle vector with index 14 = exact 0.0 centerline (-0.26*pi medial .. +0.52*pi lateral -> athletic inner-thigh gap!)
        th_c_lo = np.linspace(-0.26 * np.pi, 0.0, 15)
        th_c_hi = np.linspace(0.0, 0.52 * np.pi, 25)[1:]
        th_c_vec = np.concatenate([th_c_lo, th_c_hi])  # len=39, index 14 = 0.0
        i_c_mid = 14
        Nu_c, Nv_c = len(th_c_vec), 22
        TH_C, SS_C_RAW = np.meshgrid(th_c_vec, np.linspace(s_c0, s_c1, Nv_c), indexing="ij")
        t_c = (SS_C_RAW - s_c0) / max(s_c1 - s_c0, 1e-6)
        # Authentic Gothic upper diagonal sweep: rises cleanly on outer hip, sweeps softly down on upper-medial edge
        hip_rise = -2.0 * sc * np.clip(TH_C / (0.48 * np.pi), 0.0, 1.0) * (1.0 - t_c)
        medial_cut = 4.6 * sc * (np.clip(-TH_C / (0.26 * np.pi), 0.0, 1.0) ** 1.25) * (1.0 - t_c)
        knee_v_drop = 1.0 * sc * np.exp(-((TH_C / 0.24) ** 2)) * (t_c ** 1.4)
        SS_C = SS_C_RAW + hip_rise + medial_cut + knee_v_drop
        pts_c_base, nrm_c = fr.eval(SS_C, TH_C, 0.26 * sc)
        pts_c_base = push_outside_leg(pts_c_base, nrm_c, fr, min_clear=0.18 * sc)
        # Sculpted hollow-ground Gothic keel & flanking ribs (sharp split-normal central keel at i=14!)
        env_c_v = 0.35 + 0.65 * np.sin(np.pi * np.clip(t_c, 0.04, 0.96))
        keel_c = 0.36 * sc * (np.clip(1.0 - np.abs(TH_C) / 0.13, 0.0, 1.0) ** 1.45)
        rib1_c = 0.21 * sc * np.exp(-(((np.abs(TH_C) - 0.22) / 0.062) ** 2))
        rib2_c = 0.15 * sc * np.exp(-(((TH_C - 0.38) / 0.065) ** 2))
        pts_c = pts_c_base + nrm_c * ((keel_c + rib1_c + rib2_c) * env_c_v)[..., None]
        uv_c = np.stack([(TH_C + np.pi) * 8.0 / 28.0, (SS_C - s_c0) / 28.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_c, nrm_c, 0.24 * sc, uv_c, "AT_PlatinumSteel", w_cuisse,
            wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
            rim_mat="AT_AntiqueGold", rim_edges=("v1",), rim_radius=0.10 * sc,
            crease_u=(i_c_mid,),
        )
        # 3 Slim Recessed Concave AT_BluedSteel Vertical Gothic Flutes (centered cleanly on slimmed front+outer thigh!)
        for th_ctr, th_hw in ((-0.115, 0.024), (0.115, 0.024), (0.285, 0.022)):
            TW_b, TS_b = np.meshgrid(np.linspace(-1.0, 1.0, 5), np.linspace(0.08, 0.92, 18), indexing="ij")
            taper_b = np.maximum(0.0, np.sin(np.pi * (TS_b - 0.08) / 0.84)) ** 0.42
            th_b = th_ctr + TW_b * th_hw * taper_b
            fi = np.interp(th_b, th_c_vec, np.arange(Nu_c))
            fj = np.clip(TS_b * (Nv_c - 1), 0.0, Nv_c - 1.001)
            i0 = np.clip(np.floor(fi).astype(np.int32), 0, Nu_c - 2)
            j0 = np.clip(np.floor(fj).astype(np.int32), 0, Nv_c - 2)
            wi, wj = (fi - i0)[..., None], (fj - j0)[..., None]
            p_b = (
                pts_c[i0, j0] * (1 - wi) * (1 - wj)
                + pts_c[i0 + 1, j0] * wi * (1 - wj)
                + pts_c[i0, j0 + 1] * (1 - wi) * wj
                + pts_c[i0 + 1, j0 + 1] * wi * wj
            )
            n_b = unit(
                nrm_c[i0, j0] * (1 - wi) * (1 - wj)
                + nrm_c[i0 + 1, j0] * wi * (1 - wj)
                + nrm_c[i0, j0 + 1] * (1 - wi) * wj
                + nrm_c[i0 + 1, j0 + 1] * wi * wj
            )
            p_b = p_b + n_b * ((0.03 + 0.05 * (TW_b ** 2)) * sc)[..., None]
            uv_b = np.stack([(TW_b + 1.0) * 0.4, TS_b * 1.5], axis=-1)
            builder.add_thick_grid_plate(
                p_b, n_b, 0.08 * sc, uv_b, "AT_BluedSteel", w_cuisse,
                wrap_u=False, close_back=False, crease_u=(1, 3),
            )

        # Twin Slim Matte Black Leather Rear Thigh Retaining Straps + Gold Buckles
        for s_frac in (0.34, 0.72):
            s_st = s_c0 + s_frac * (s_c1 - s_c0)
            th_st = np.linspace(0.52 * np.pi, 1.54 * np.pi, 22)
            sp, sn = fr.eval(np.full_like(th_st, s_st), th_st, 0.24 * sc)
            sp = push_outside_leg(sp, sn, fr, min_clear=0.18 * sc)
            builder.add_strap_with_buckle(
                sp, sn, width=1.15 * sc, thickness=0.18, weight_fn=w_cuisse, buckle_at=0.45,
                strap_mat="AT_EbonyLeather", buckle_mat="AT_AntiqueGold", closed=False,
            )

        # 2b. Tight V-Chevron Articulated Knee Collar Lames (sleek, compact, ZERO fat horizontal cylinder drums!)
        th_k_lo = np.linspace(-0.38 * np.pi, 0.0, 13)
        th_k_hi = np.linspace(0.0, 0.44 * np.pi, 13)[1:]
        th_k_vec = np.concatenate([th_k_lo, th_k_hi])  # len=25, index 12 = 0.0
        for s0, s1, clr_k, v_sgn, rim_k in (
            (fr.L - 5.2 * sc, fr.L - 1.8 * sc, 0.38 * sc,  1.0, ("v0",)),
            (fr.L + 1.6 * sc, fr.L + 4.8 * sc, 0.38 * sc,  1.0, ("v1",)),
        ):
            TH_K, SS_K_RAW = np.meshgrid(th_k_vec, np.linspace(s0, s1, 7), indexing="ij")
            v_chev = v_sgn * 1.15 * sc * (np.clip(1.0 - np.abs(TH_K) / (0.36 * np.pi), 0.0, 1.0) ** 1.25)
            SS_K = SS_K_RAW + v_chev
            pk, nk = fr.eval(SS_K, TH_K, clr_k)
            pk = push_outside_leg(pk, nk, fr, min_clear=0.22 * sc)
            pk = pk + nk * (0.28 * sc * (np.clip(1.0 - np.abs(TH_K) / 0.26, 0.0, 1.0) ** 1.35))[..., None]
            uv_k = np.stack([(TH_K + np.pi) * 6.0 / 24.0, (SS_K - fr.L) / 24.0], axis=-1)
            builder.add_thick_grid_plate(
                pk, nk, 0.20 * sc, uv_k, "AT_PlatinumSteel", w_poleyn,
                wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
                rim_mat="AT_AntiqueGold", rim_edges=rim_k, rim_radius=0.09 * sc,
                crease_u=(12,),
            )

        # Hero Sleek Faceted Gothic V-Pointed Knee Poleyn (tight athletic silhouette, crisp 4-quadrant split-normal keel,
        # sleek flat lateral Gothic leaf-wing & pointed lower V-tongue nesting over shin greave — ZERO balloon bulge!)
        th_p_lo = np.linspace(-0.40 * np.pi, 0.0, 17)
        th_p_hi = np.linspace(0.0, 0.50 * np.pi, 17)[1:]
        th_p_vec = np.concatenate([th_p_lo, th_p_hi])  # len=33, index 16 = 0.0
        ss_p_vec = np.linspace(fr.L - 3.9 * sc, fr.L + 4.2 * sc, 15)  # len=15, index 7 = patella center
        TH_P, SS_P = np.meshgrid(th_p_vec, ss_p_vec, indexing="ij")
        t_p_norm = (SS_P - fr.L) / (4.1 * sc)
        # Sharp Gothic diamond V-apexes (upper gable -1.2*sc, elongated lower V-shield tongue +2.1*sc!)
        v_apex_top = -1.25 * sc * np.clip(-t_p_norm, 0.0, 1.0) * (np.clip(1.0 - np.abs(TH_P) / (0.34 * np.pi), 0.0, 1.0) ** 1.30)
        v_apex_bot =  2.15 * sc * np.clip( t_p_norm, 0.0, 1.0) * (np.clip(1.0 - np.abs(TH_P) / (0.36 * np.pi), 0.0, 1.0) ** 1.35)
        SS_P_mod = SS_P + v_apex_top + v_apex_bot
        ds_p = (SS_P_mod - fr.L) / (3.4 * sc)
        pp_base, np_ = fr.eval(SS_P_mod, TH_P, 0.48 * sc)
        pp_base = push_outside_leg(pp_base, np_, fr, min_clear=0.28 * sc)
        cop_p = 0.76 * sc * np.exp(-(ds_p ** 2) - ((TH_P / 0.44) ** 2))
        cathedral_ridge = 0.48 * sc * (np.clip(1.0 - np.abs(TH_P) / 0.26, 0.0, 1.0) ** 1.35) * np.exp(-((ds_p / 1.15) ** 2))
        wing_p = 0.36 * sc * np.exp(-(((TH_P - 0.41 * np.pi) / 0.13) ** 2)) * np.exp(-((ds_p / 0.72) ** 2))
        pp = pp_base + np_ * (cop_p + cathedral_ridge + wing_p)[..., None]
        uv_p = np.stack([(TH_P + np.pi) * 6.0 / 24.0, (SS_P_mod - fr.L) / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pp, np_, 0.24 * sc, uv_p, "AT_PlatinumSteel", w_poleyn,
            wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
            rim_mat="AT_AntiqueGold", rim_edges=("v1",), rim_radius=0.10 * sc,
            crease_u=(16,), crease_v=(7,),
        )

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor.get("skeleton", ""),
        source_tag=f"ArcaneTemplarSet20261202/LegArmor/{name}",
        extra={"body": body, "boot_cut": suffix or "_default"},
    )
    save_json(LEGS_OUT_DIR / f"{name}.json.gz", out_mesh, gz=True)
    return name, len(out_mesh["positions"]), len(out_mesh["triangles"]), out_mesh["material_slots"]


def build_arcane_boots(body):
    is_female = (body == "Kaitlin")
    sc = 0.94 if is_female else 1.00
    sc_leg = 0.92 if is_female else 1.00
    donor = json.loads((DONOR_SET / f"RidgeBootsR2/Authored/boots_{body}.json").read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    slots = donor["material_slots"]
    bones = donor["bones"]
    bmap = {b["name"]: b for b in bones}
    weights = donor["weights"]

    outsole_s = {i for i, n in enumerate(slots) if n == "RB_Outsole"}
    foot_ref_s = {i for i, n in enumerate(slots) if n in ("RB_Suede", "RB_Textile", "RB_Outsole")}
    out_tris = tris[np.array([int(m) in outsole_s for m in tms], dtype=bool)]
    ref_pts = pts[np.unique(tris[np.array([int(m) in foot_ref_s for m in tms], dtype=bool)])]

    used_v = np.unique(out_tris)
    o_z_min = float(np.percentile(pts[used_v, 2], 1.0))

    # V21: Discard borrowed modern RidgeBootsR2 tactical outsole completely; build 100% footprint-matched
    # medieval knight forged leather welt sole + sculpted arch + precision-matched Gothic chevron anti-slip tread!
    builder = ArmorBuilder()

    for side, sgn in (("l", 1.0), ("r", -1.0)):
        p_cf = np.asarray(bmap[f"calf_{side}"]["position"], dtype=np.float64)
        p_ft = np.asarray(bmap[f"foot_{side}"]["position"], dtype=np.float64)
        p_bl = np.asarray(bmap[f"ball_{side}"]["position"], dtype=np.float64)
        bi_cf = bmap[f"calf_{side}"]["index"]
        bi_ft = bmap[f"foot_{side}"]["index"]
        bi_bl = bmap[f"ball_{side}"]["index"]

        lpts = ref_pts[ref_pts[:, 0] * sgn > 0.5]
        ax = unit(p_ft - p_cf)
        L_sh = float(np.linalg.norm(p_ft - p_cf))
        fwd = unit(np.array([0.0, 1.0, 0.0]) - ax * float(ax[1]))
        lat = unit(np.array([sgn, 0.0, 0.0]) - ax * float(ax[0] * sgn) - fwd * float(fwd[0] * sgn))

        s_g0 = 5.4 * sc
        s_g1 = L_sh - 0.5 * sc

        def eval_greave_spline(s_arr, th_arr, radial_off=0.0, crest_amp=0.0):
            t = np.clip((s_arr - s_g0) / max(s_g1 - s_g0, 1e-6), 0.0, 1.0)
            # V20 ANATOMICAL SCULPTED GOTHIC GREAVE TAPER (graceful calf belly -> ultra-sleek tapered ankle!)
            r_lat = np.interp(t, [0.00, 0.22, 0.50, 0.78, 0.92, 1.00], [5.35, 5.55, 4.75, 3.85, 3.72, 3.92]) * sc_leg
            r_front = np.interp(t, [0.00, 0.22, 0.50, 0.78, 0.92, 1.00], [5.15, 5.05, 4.55, 4.02, 3.95, 4.18]) * sc_leg
            r_back = np.interp(t, [0.00, 0.24, 0.52, 0.78, 0.92, 1.00], [5.45, 6.25, 5.15, 4.00, 3.90, 4.12]) * sc_leg
            ct, st = np.cos(th_arr), np.sin(th_arr)
            r_ap = np.where(ct >= 0.0, r_front, r_back)
            r_base = np.sqrt((r_ap * ct) ** 2 + (r_lat * st) ** 2 + 1e-12)
            # Sharp central Gothic shin keel + 2 crisp sculpted flanking ribs tapering smoothly to narrow ankle!
            keel = crest_amp * (np.clip(1.0 - np.abs(th_arr) / 0.16, 0.0, 1.0) ** 1.45)
            flank = 0.36 * crest_amp * np.exp(-(((np.abs(th_arr) - 0.27) / 0.065) ** 2))
            crest = (keel + flank) * (0.65 + 0.35 * np.sin(np.pi * t))
            top_fl = 0.24 * sc * smoothstep((0.14 - t) / 0.14)
            r = r_base + radial_off + top_fl + crest
            nrm = unit(ct[..., None] * fwd + st[..., None] * lat)
            c_shift = (0.28 * sc * np.sin(np.pi * t))[..., None] * fwd
            return p_cf + s_arr[..., None] * ax + c_shift + r[..., None] * nrm, nrm

        def w_greave(q, _bi_cf=bi_cf):
            return [[[int(_bi_cf), 1.0]] for _ in range(len(q))]

        # 1. V20 SLEEK ANATOMICAL VERTICAL-FLUTED GOTHIC SHIN GREAVE (EXACT V3 Boots — ZERO bulky front straps!)
        #    - Top collar arches cleanly with shallow Gothic front contour beneath Knee Poleyn
        #    - Bottom ankle arches UP gracefully at front instep flex & sweeps DOWN around ankle bones
        #    - Razor split-normal central shin keel (crease_u=(19,)) + 2 slim recessed tempered-steel flutes!
        th_g_vec = np.linspace(-0.54 * np.pi, 0.54 * np.pi, 39)  # len=39, index 19 = exact 0.0 centerline!
        i_g_mid = 19
        TH_G, SS_G_RAW = np.meshgrid(th_g_vec, np.linspace(s_g0, s_g1, 22), indexing="ij")
        t_g = (SS_G_RAW - s_g0) / max(s_g1 - s_g0, 1e-6)
        top_arch = -1.35 * sc * (1.0 - t_g) * np.exp(-((TH_G / 0.38) ** 2))
        bot_arch = (-1.45 * sc * np.exp(-((TH_G / 0.44) ** 2)) + 0.65 * sc * np.exp(-(((np.abs(TH_G) - 0.46 * np.pi) / 0.25) ** 2))) * (t_g ** 2.0)
        SS_G_mod = SS_G_RAW + top_arch + bot_arch
        pts_gf, nrm_gf = eval_greave_spline(SS_G_mod, TH_G, radial_off=0.18 * sc, crest_amp=0.46 * sc)
        uv_gf = np.stack([(TH_G + np.pi) * 6.0 / 26.0, (SS_G_mod - s_g0) / 26.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_gf, nrm_gf, 0.24 * sc, uv_gf, "AT_PlatinumSteel", w_greave,
            wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
            rim_mat="AT_AntiqueGold", rim_edges=("v0", "v1"), rim_radius=0.11 * sc,
            crease_u=(i_g_mid,),
        )
        # 2 Slim Recessed Concave AT_BluedSteel Vertical Fluting Channels flanking central shin keel
        for th_ctr in (-0.155, 0.155):
            TW_gb, TS_gb = np.meshgrid(np.linspace(-1.0, 1.0, 5), np.linspace(0.08, 0.90, 18), indexing="ij")
            taper_gb = np.maximum(0.0, np.sin(np.pi * (TS_gb - 0.08) / 0.82)) ** 0.42
            th_gb = th_ctr + TW_gb * 0.028 * taper_gb
            ss_gb = (
                s_g0 + TS_gb * (s_g1 - s_g0)
                - 1.35 * sc * (1.0 - TS_gb) * np.exp(-((th_gb / 0.38) ** 2))
                - 1.45 * sc * (TS_gb ** 2.0) * np.exp(-((th_gb / 0.44) ** 2))
            )
            p_gb, n_gb = eval_greave_spline(ss_gb, th_gb, radial_off=(0.20 + 0.05 * (TW_gb ** 2)) * sc, crest_amp=0.46 * sc)
            uv_gb = np.stack([(TW_gb + 1.0) * 0.4, TS_gb * 1.5], axis=-1)
            builder.add_thick_grid_plate(
                p_gb, n_gb, 0.08 * sc, uv_gb, "AT_BluedSteel", w_greave,
                wrap_u=False, close_back=False, crease_u=(1, 3),
            )

        # Rear contoured half-greave with sculpted Achilles centerline ridge (zero boxy seam!)
        th_gr_vec = np.linspace(0.48 * np.pi, 1.52 * np.pi, 27)  # index 13 = exact pi (rear center)
        TH_GR, SS_GR = np.meshgrid(th_gr_vec, np.linspace(s_g0 + 0.4 * sc, s_g1 - 0.1 * sc, 20), indexing="ij")
        pts_gr, nrm_gr = eval_greave_spline(SS_GR, TH_GR, radial_off=0.04 * sc, crest_amp=0.0)
        ach_ridge = 0.18 * sc * (np.clip(1.0 - np.abs(TH_GR - np.pi) / 0.18, 0.0, 1.0) ** 1.35)
        pts_gr = pts_gr + nrm_gr * ach_ridge[..., None]
        uv_gr = np.stack([(TH_GR + np.pi) * 6.0 / 26.0, (SS_GR - s_g0) / 26.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_gr, nrm_gr, 0.20 * sc, uv_gr, "AT_PlatinumSteel", w_greave,
            wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
            rim_mat="AT_AntiqueGold", rim_edges=("v0", "v1"), rim_radius=0.095 * sc,
            crease_u=(13,),
        )

        # Subtle dark leather interior top cuff liner tucked strictly INSIDE top greave rim (ZERO chunky cloth cylinder!)
        ALN, SLN = np.meshgrid(np.linspace(-np.pi, np.pi, 32, endpoint=False), np.linspace(s_g0 - 0.5 * sc, s_g0 + 2.0 * sc, 6), indexing="ij")
        p_ln, n_ln = eval_greave_spline(SLN, ALN, radial_off=-0.24 * sc, crest_amp=0.0)
        builder.add_thick_grid_plate(p_ln, n_ln, 0.16 * sc, np.stack([(ALN + np.pi) * 6.0 / 24.0, (SLN - s_g0) / 24.0], axis=-1), "AT_EbonyLeather", w_greave, wrap_u=True, close_back=True)

        # V20 AUTHENTIC LATERAL/REAR GREAVE BUCKLE CLASPS (EXACT V3 Boots — front shin stays 100% sleek & unobstructed!)
        for s_frac in (0.24, 0.72):
            s_cl = s_g0 + s_frac * (s_g1 - s_g0)
            # Short refined ebony leather clasp strap across ONLY the outer-rear hinge seam (th in [0.40*pi, 0.74*pi])
            th_cl = np.linspace(0.40 * np.pi, 0.74 * np.pi, 10)
            p_cl, n_cl = eval_greave_spline(np.full_like(th_cl, s_cl), th_cl, radial_off=0.30 * sc, crest_amp=0.0)
            builder.add_strap_with_buckle(
                p_cl, n_cl, width=0.95 * sc, thickness=0.18 * sc, weight_fn=w_greave, buckle_at=0.32,
                strap_mat="AT_EbonyLeather", buckle_mat="AT_AntiqueGold", closed=False,
            )
            # Crisp steel hinge rivet anchoring strap on front-outer seam & rear-outer seam
            for r_h_th in (0.42 * np.pi, 0.70 * np.pi):
                rp_h, rn_h = eval_greave_spline(np.array([s_cl]), np.array([r_h_th]), radial_off=0.38 * sc)
                builder.add_rivet(rp_h[0], rn_h[0], radius=0.22 * sc, height=0.14 * sc, mat_name="AT_PlatinumSteel", weight_fn=w_greave)
        # Refined antique-gold malleolus ankle pivot bosses on inner & outer ankle bones
        for r_th in (-0.48 * np.pi, 0.48 * np.pi):
            ap, an = eval_greave_spline(np.array([s_g1 - 0.1 * sc]), np.array([r_th]), radial_off=0.26 * sc)
            builder.add_rivet(ap[0], an[0], radius=0.40 * sc, height=0.22 * sc, mat_name="AT_AntiqueGold", weight_fn=w_greave)

        # 2. V21 FOOTPRINT-MATCHED POINTED GOTHIC SABATONS + BESPOKE ANTI-SLIP CHEVRON COMBAT SOLE (100% matched!)
        f_pts = lpts[lpts[:, 2] < p_ft[2] + 5.0]
        y_heel_raw, y_toe = float(np.percentile(f_pts[:, 1], 1.5)), float(np.percentile(f_pts[:, 1], 99.5))
        y_heel = y_heel_raw + 1.10 * sc
        z_ground = o_z_min
        z_sole = z_ground + 1.24 * sc
        y_start, y_end = p_ft[1] + 0.4 * sc, y_toe - 5.2 * sc
        y_toe_tip = y_toe + 1.15 * sc

        def foot_width_height(yv):
            t_f = np.clip((yv - y_heel) / max(y_toe - y_heel, 1.0), 0.0, 1.0)
            hw = np.interp(t_f, [0.00, 0.24, 0.52, 0.76, 0.90, 1.00], [3.90, 4.02, 4.35, 4.52, 3.65, 1.55]) * sc_leg
            ht = np.interp(t_f, [0.00, 0.24, 0.50, 0.74, 0.90, 1.00], [6.35, 6.60, 5.15, 3.85, 2.75, 1.15]) * sc_leg
            xc = p_ft[0] + np.clip((yv - p_ft[1]) / max(p_bl[1] - p_ft[1], 1.0), 0.0, 1.3) * (p_bl[0] - p_ft[0]) * 0.75
            return xc, hw, ht

        def w_sabaton(q, _y_bl=p_bl[1], _bi_ft=bi_ft, _bi_bl=bi_bl):
            q = np.asarray(q, dtype=np.float64)
            return [normalize_weights([(_bi_ft, 1.0 - smoothstep((pt[1] - (_y_bl - 2.5 * sc)) / (4.5 * sc))), (_bi_bl, smoothstep((pt[1] - (_y_bl - 2.5 * sc)) / (4.5 * sc)))]) for pt in q]

        # 2a. Full-wrap matte ebony leather ankle flex gusset & inner foot bootie (strictly INSIDE heel cup -> ZERO rear poke!)
        ag_l, sg_l = np.linspace(-np.pi, np.pi, 32, endpoint=False), np.linspace(s_g1 - 3.6 * sc, s_g1 + 2.6 * sc, 10)
        AGL, SGL = np.meshgrid(ag_l, sg_l, indexing="ij")
        p_ank, n_ank = eval_greave_spline(SGL, AGL, radial_off=-0.16 * sc, crest_amp=0.0)
        p_ank[..., 2] = np.maximum(p_ank[..., 2], z_sole - 0.08 * sc)
        builder.add_thick_grid_plate(
            p_ank, n_ank, 0.18 * sc, np.stack([(AGL + np.pi) * 4.0 / 24.0, (SGL - s_g1) / 14.0], axis=-1),
            "AT_EbonyLeather", w_sabaton, wrap_u=True, close_back=True,
        )
        # Inner dark leather foot liner starts at p_ft[1] + 0.2*sc (strictly under sabaton lames -> ZERO heel-side poke!)
        af, yf = np.linspace(-0.5 * np.pi, 0.5 * np.pi, 18), np.linspace(p_ft[1] + 0.2 * sc, y_toe - 0.6 * sc, 12)
        AF, YF = np.meshgrid(af, yf, indexing="ij")
        pts_fl = np.zeros((18, 12, 3), dtype=np.float64)
        for j, yv in enumerate(yf):
            xci, hwi, hti = foot_width_height(yv)
            pts_fl[:, j, 0] = xci + (hwi - 0.30 * sc) * np.sin(af)
            pts_fl[:, j, 1] = yv
            pts_fl[:, j, 2] = (z_sole - 0.18 * sc) + (hti - 0.32 * sc) * np.cos(af)
        builder.add_thick_grid_plate(pts_fl, unit(np.stack([np.sin(AF), np.zeros_like(AF), np.cos(AF)], axis=-1)), 0.16 * sc, np.stack([AF / 4.0, YF / 12.0], axis=-1), "AT_EbonyLeather", w_sabaton, wrap_u=False, close_back=False)

        # 2b. V21 ANATOMICAL ROUNDED HEEL COUNTER + LOW POLISHED STEEL HEEL-ARMOR CAP (zero sole poke, smooth Lame 0 tuck!)
        heel_depth_bot = max(5.0 * sc_leg, (p_ft[1] - y_heel) + 0.10 * sc)
        heel_depth_top = 4.10 * sc_leg
        ah_vec = np.linspace(0.35 * np.pi, 1.65 * np.pi, 29)  # index 14 = exact pi (rear center)
        tz_h_vec = np.linspace(0.0, 1.0, 13)
        AH, TZH = np.meshgrid(ah_vec, tz_h_vec, indexing="ij")
        rear_w_h = np.clip(-np.cos(AH), 0.0, 1.0)
        z_h_top = (p_ft[2] - 1.65 * sc) + (2.25 * sc) * (rear_w_h ** 0.85)
        ZH = (z_sole - 0.14 * sc) * (1.0 - TZH) + z_h_top * TZH
        t_inward = smoothstep((TZH - 0.15) / 0.85)
        r_y_h = heel_depth_bot * (1.0 - t_inward) + heel_depth_top * t_inward
        r_x_h = (4.18 * sc_leg) * (1.0 - 0.08 * t_inward)
        h_spine = 0.16 * sc * (np.clip(1.0 - np.abs(AH - np.pi) / 0.22, 0.0, 1.0) ** 1.35) * (1.0 - 0.4 * TZH)
        fwd_cheek = 1.95 * sc * (1.0 - 0.58 * TZH) * (np.sin(AH) ** 2)
        pts_h = np.stack([
            p_ft[0] + r_x_h * np.sin(AH),
            p_ft[1] + (r_y_h + h_spine) * np.cos(AH) + fwd_cheek,
            ZH,
        ], axis=-1)
        du_h, dv_h = np.gradient(pts_h, axis=0), np.gradient(pts_h, axis=1)
        nrm_h_raw = unit(np.cross(du_h, dv_h))
        nrm_h_ref = unit(np.stack([np.sin(AH), np.cos(AH), 0.25 * TZH], axis=-1))
        nrm_h = np.where((nrm_h_raw * nrm_h_ref).sum(axis=-1, keepdims=True) < 0.0, -nrm_h_raw, nrm_h_raw)
        builder.add_thick_grid_plate(
            pts_h, nrm_h, 0.20 * sc, np.stack([AH * 4.0 / 22.0, ZH / 18.0], axis=-1),
            "AT_EbonyLeather", w_sabaton, wrap_u=False, close_back=True,
        )
        TZH_cap = np.linspace(0.0, 0.56, 8)
        AH_c, TZC = np.meshgrid(ah_vec, TZH_cap, indexing="ij")
        rw_c = np.clip(-np.cos(AH_c), 0.0, 1.0)
        z_top_c = (p_ft[2] - 1.65 * sc) + (2.25 * sc) * (rw_c ** 0.85)
        ZHC = (z_sole - 0.12 * sc) * (1.0 - TZC) + z_top_c * TZC
        ti_c = smoothstep((TZC - 0.15) / 0.85)
        ry_c = (heel_depth_bot * (1.0 - ti_c) + heel_depth_top * ti_c) + 0.14 * sc
        rx_c = (4.18 * sc_leg) * (1.0 - 0.08 * ti_c) + 0.14 * sc
        hs_c = 0.18 * sc * (np.clip(1.0 - np.abs(AH_c - np.pi) / 0.22, 0.0, 1.0) ** 1.35)
        fc_c = 1.95 * sc * (1.0 - 0.58 * TZC) * (np.sin(AH_c) ** 2)
        pts_hc = np.stack([p_ft[0] + rx_c * np.sin(AH_c), p_ft[1] + (ry_c + hs_c) * np.cos(AH_c) + fc_c, ZHC], axis=-1)
        du_hc, dv_hc = np.gradient(pts_hc, axis=0), np.gradient(pts_hc, axis=1)
        n_hc_raw = unit(np.cross(du_hc, dv_hc))
        n_hc_ref = unit(np.stack([np.sin(AH_c), np.cos(AH_c), 0.20 * TZC], axis=-1))
        n_hc = np.where((n_hc_raw * n_hc_ref).sum(axis=-1, keepdims=True) < 0.0, -n_hc_raw, n_hc_raw)
        builder.add_thick_grid_plate(
            pts_hc, n_hc, 0.18 * sc, np.stack([AH_c * 5.0 / 22.0, ZHC / 22.0], axis=-1),
            "AT_PlatinumSteel", w_sabaton, wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
            crease_u=(14,),
        )
        # Refined flush closed ankle retaining strap positioned cleanly BELOW gold greave lower rim & malleolus rivet!
        a_sp = np.linspace(-np.pi, np.pi, 36, endpoint=False)
        p_sp, n_sp = eval_greave_spline(np.full_like(a_sp, s_g1 + 0.72 * sc), a_sp, radial_off=0.05 * sc, crest_amp=0.0)
        builder.add_strap_with_buckle(
            p_sp, n_sp, width=0.78 * sc, thickness=0.14 * sc, weight_fn=w_sabaton,
            buckle_at=0.74 if side == "l" else 0.26,
            strap_mat="AT_EbonyLeather", buckle_mat="AT_AntiqueGold", closed=True,
        )

        # 2c. 4 Articulated V-Chevron Faceted Gothic Sabaton Lames (smooth continuous instep-to-toe arch!)
        ang_s = np.linspace(-0.50 * np.pi, 0.50 * np.pi, 27)  # len=27, index 13 = exact 0.0 dorsal keel!
        i_s_mid = 13
        for li in range(4):
            y0 = y_start + (li / 4) * (y_end - y_start) - 0.50 * sc
            y1 = y_start + ((li + 1) / 4) * (y_end - y_start) + 0.90 * sc
            yy_s = np.linspace(y0, y1, 6)
            ANG_S, YY_S = np.meshgrid(ang_s, yy_s, indexing="ij")
            pts_s = np.zeros((27, 6, 3), dtype=np.float64)
            nrm_s = np.zeros((27, 6, 3), dtype=np.float64)
            v_chev_y = 0.76 * sc * (np.clip(1.0 - np.abs(ang_s) / (0.42 * np.pi), 0.0, 1.0) ** 1.35)
            for j, yv in enumerate(yy_s):
                yv_row = yv + v_chev_y
                xc_f, hw_f, ht_f = foot_width_height(yv_row)
                lame_lift = (0.12 + 0.10 * (j / 5.0)) * sc
                rx_f, rz_f = hw_f + lame_lift, ht_f + lame_lift
                crest_s = 0.34 * sc * (np.clip(1.0 - np.abs(ang_s) / 0.30, 0.0, 1.0) ** 1.45)
                pts_s[:, j, 0] = xc_f + rx_f * np.sign(np.sin(ang_s)) * (np.abs(np.sin(ang_s)) ** 0.84)
                pts_s[:, j, 1] = yv_row
                pts_s[:, j, 2] = (z_sole - 0.16 * sc) + (rz_f + crest_s) * (np.cos(ang_s) ** 0.84)
                nrm_s[:, j, :] = unit(np.c_[np.sin(ang_s) / np.maximum(rx_f, 0.5), np.zeros(27), np.cos(ang_s) / np.maximum(rz_f, 0.5)])
            builder.add_thick_grid_plate(
                pts_s, nrm_s, 0.22 * sc, np.stack([(ANG_S + 0.5 * np.pi) * 6.0 / 22.0, (YY_S - y_start) / 22.0], axis=-1),
                "AT_PlatinumSteel", w_sabaton, wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
                crease_u=(i_s_mid,),
            )

        # 2d. Sleek Balanced Pointed Gothic Sabaton Toe Cap (continuous tangent arch from Lame 3 -> ZERO dorsal kink!)
        ang_t = np.linspace(-0.50 * np.pi, 0.50 * np.pi, 29)  # len=29, index 14 = exact 0.0 dorsal keel!
        i_t_mid = 14
        ANG_T, T_T = np.meshgrid(ang_t, np.linspace(0.0, 1.0, 16), indexing="ij")
        v_chev_t = 0.76 * sc * (np.clip(1.0 - np.abs(ANG_T) / (0.42 * np.pi), 0.0, 1.0) ** 1.35) * (1.0 - T_T)
        xc_t, hw_t, ht_t = foot_width_height(y_end)
        # Cleanly overlaps Lame 3 (+0.29*sc vs +0.22*sc) with seamless Gothic spear-point sweep -> ZERO cheek graze!
        rx_t = (hw_t + 0.29 * sc) * (np.clip(1.0 - (T_T ** 1.56), 0.0004, 1.0) ** 0.68)
        rz_t = (ht_t + 0.29 * sc) * (np.clip(1.0 - (T_T ** 1.68), 0.0004, 1.0) ** 0.60)
        y_tc = (y_end - 0.40 * sc) + v_chev_t + T_T * (y_toe_tip - (y_end - 0.40 * sc))
        keel_t = 0.35 * sc * (np.clip(1.0 - np.abs(ANG_T) / 0.30, 0.0, 1.0) ** 1.45) * (1.0 - 0.88 * (T_T ** 1.15))
        # Subtle natural 0.14*sc toe-spring curve matching the bespoke sole underneath!
        toe_spring = 0.14 * sc * (T_T ** 2.4)
        pts_tc = np.stack([
            xc_t + rx_t * np.sign(np.sin(ANG_T)) * (np.abs(np.sin(ANG_T)) ** 0.86),
            y_tc,
            (z_sole - 0.16 * sc) + toe_spring + (rz_t + keel_t) * (np.cos(ANG_T) ** 0.86),
        ], axis=-1)
        nrm_tc = unit(np.stack([np.sin(ANG_T), T_T * 0.92, np.cos(ANG_T)], axis=-1))
        builder.add_thick_grid_plate(
            pts_tc, nrm_tc, 0.22 * sc, np.stack([(ANG_T + 0.5 * np.pi) * 5.0 / 20.0, T_T * 6.0 / 20.0], axis=-1),
            "AT_PlatinumSteel", w_sabaton, wrap_u=False, close_back=True, wall_mat_name="AT_BluedSteel",
            crease_u=(i_t_mid,),
        )

        # 2e. V21 100% FOOTPRINT-MATCHED MEDIEVAL FORGED LEATHER SOLE + SCULPTED ARCH + BESPOKE ANTI-SLIP CHEVRON TREAD!
        #     Every vertex from rear heel apex to pointed Gothic toe tip follows the EXACT sabaton & heel counter footprint!
        y_heel_apex = p_ft[1] - (heel_depth_bot + 0.30 * sc)
        y_heel_front = p_ft[1] + 2.3 * sc
        y_arch_end = p_ft[1] + 7.2 * sc
        heel_ry_sole = p_ft[1] - y_heel_apex
        heel_rx_sole = 4.32 * sc_leg + 0.16 * sc

        def sole_footprint(y_val):
            yv = np.asarray(y_val, dtype=np.float64)
            xc_s, hw_s, _ = foot_width_height(yv)
            # 1) Rounded rear heel ellipse matching steel heel counter pts_hc EXACTLY!
            t_hl = np.clip((p_ft[1] - yv) / max(heel_ry_sole, 1.0), 0.0, 0.999)
            hw_hl = heel_rx_sole * np.sqrt(np.maximum(0.002, 1.0 - (t_hl ** 2)))
            # 2) Midfoot & forefoot matching sabaton lames + slight refined arch waist taper!
            arch_waist = -0.26 * sc * np.exp(-(((yv - (p_ft[1] + 4.8 * sc)) / (2.4 * sc)) ** 2))
            hw_mid = hw_s + 0.28 * sc + arch_waist
            # 3) Pointed Gothic toe matching pts_tc EXACTLY all the way to y_toe_tip!
            t_tp = np.clip((yv - (y_end - 0.40 * sc)) / max(y_toe_tip - (y_end - 0.40 * sc), 1.0), 0.0, 0.999)
            hw_tp = (hw_t + 0.30 * sc) * (np.clip(1.0 - (t_tp ** 1.56), 0.001, 1.0) ** 0.68)
            hw_out = np.where(yv < p_ft[1], hw_hl, np.where(yv <= (y_end - 0.40 * sc), hw_mid, hw_tp))
            xc_out = np.where(yv < p_ft[1], p_ft[0], np.where(yv <= (y_end - 0.40 * sc), xc_s, xc_t))
            # Sculpted sole underside elevation (heel block -> raised medieval arch -> forefoot pad -> slight toe spring)
            arch_bump = 0.46 * sc * np.exp(-(((yv - (p_ft[1] + 4.8 * sc)) / (1.85 * sc)) ** 2))
            t_sp_y = np.clip((yv - (y_toe_tip - 2.6 * sc)) / (2.6 * sc), 0.0, 1.0)
            toe_lift_s = 0.16 * sc * (t_sp_y ** 2.2)
            z_bot_base = z_ground + 0.32 * sc + arch_bump + toe_lift_s
            return xc_out, hw_out, z_bot_base

        # Solid closed full-footprint forged leather midsole & stitched welt rim!
        Nu_sl, Nv_sl = 15, 56
        u_sl = np.linspace(-1.0, 1.0, Nu_sl)
        y_sl = np.linspace(y_heel_apex, y_toe_tip - 0.08 * sc, Nv_sl)
        USL, YSL = np.meshgrid(u_sl, y_sl, indexing="ij")
        xc_sl, hw_sl, zb_sl = sole_footprint(YSL)
        # Subtle crisp welt chamfer at u = +/-1
        edge_bevel = np.where(np.abs(USL) >= 0.99, -0.05 * sc, 0.0)
        z_top_sl = np.full_like(YSL, z_sole - 0.10 * sc) + 0.14 * sc * (np.clip((YSL - (y_end - 0.40 * sc)) / max(y_toe_tip - (y_end - 0.40 * sc), 1.0), 0.0, 1.0) ** 2.4) + edge_bevel
        # Build top-to-bottom solid slab by extruding top surface down to exact z_bot_base per vertex!
        pts_sl_top = np.stack([xc_sl + USL * hw_sl, YSL, z_top_sl], axis=-1)
        pts_sl_bot = np.stack([xc_sl + USL * (hw_sl - 0.08 * sc), YSL, zb_sl], axis=-1)
        uv_sl = np.stack([(USL + 1.0) * 0.5, (YSL - y_heel_apex) / 14.0], axis=-1)
        # Top seal plate + bottom face + closed perimeter welt walls!
        n_up = np.broadcast_to(np.array([0.0, 0.0, 1.0]), pts_sl_top.shape).copy()
        n_dn = np.broadcast_to(np.array([0.0, 0.0, -1.0]), pts_sl_bot.shape).copy()
        # Use thick plate for upper stitched welt slab + downward solid heel/forefoot base for crisp edges
        thick_sl = np.maximum(0.28 * sc, z_top_sl - zb_sl)
        # Construct clean watertight variable-thickness sole via direct grid surfaces (top, bottom, left/right/front/back walls)
        def _sole_tris(nu, nv, flip=False):
            ts = []
            for i in range(nu - 1):
                for j in range(nv - 1):
                    a, b, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + (j + 1), i * nv + (j + 1)
                    if flip:
                        ts.append([a, b, c]); ts.append([a, c, d])
                    else:
                        ts.append([a, c, b]); ts.append([a, d, c])
            return np.asarray(ts, dtype=np.int32)

        t_sl_top = _sole_tris(Nu_sl, Nv_sl, flip=False)
        p_t_flat = pts_sl_top.reshape(-1, 3)
        n_t_ref = n_up.reshape(-1, 3)
        # Orient top upward & bottom downward cleanly
        from at_geom import orient_triangles_outward
        t_sl_top, _ = orient_triangles_outward(p_t_flat, t_sl_top, n_t_ref)
        builder.add_mesh(p_t_flat, t_sl_top, uv_sl.reshape(-1, 2), "AT_EbonyLeather", w_sabaton(p_t_flat), normals=n_t_ref, smooth=True)
        p_b_flat = pts_sl_bot.reshape(-1, 3)
        n_b_ref = n_dn.reshape(-1, 3)
        t_sl_bot, _ = orient_triangles_outward(p_b_flat, _sole_tris(Nu_sl, Nv_sl, flip=True), n_b_ref)
        builder.add_mesh(p_b_flat, t_sl_bot, uv_sl.reshape(-1, 2), "AT_EbonyLeather", w_sabaton(p_b_flat), normals=n_b_ref, smooth=True)

        # Perimeter welt walls (left edge i=0, right edge i=Nu_sl-1, rear j=0, front j=Nv_sl-1)
        def _add_sole_wall(p_top_edge, p_bot_edge, n_out_ref, mat_w="AT_EbonyLeather"):
            m = len(p_top_edge)
            pw = np.vstack([p_top_edge, p_bot_edge])
            seg = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p_top_edge, axis=0), axis=1))]
            uvw = np.vstack([np.c_[seg / 10.0, np.full(m, 0.25)], np.c_[seg / 10.0, np.zeros(m)]])
            tw = []
            for k in range(m - 1):
                tw.append([k, k + 1, k + 1 + m])
                tw.append([k, k + 1 + m, k + m])
            rn = np.vstack([n_out_ref, n_out_ref])
            tw_o, _ = orient_triangles_outward(pw, np.asarray(tw, dtype=np.int32), rn)
            builder.add_mesh(pw, tw_o, uvw, mat_w, w_sabaton(pw), ref_normals=rn, smooth=False)

        _add_sole_wall(pts_sl_top[0, :], pts_sl_bot[0, :], np.broadcast_to(np.array([-1.0, 0.0, 0.0]), (Nv_sl, 3)))
        _add_sole_wall(pts_sl_top[-1, :], pts_sl_bot[-1, :], np.broadcast_to(np.array([1.0, 0.0, 0.0]), (Nv_sl, 3)))
        _add_sole_wall(pts_sl_top[:, 0], pts_sl_bot[:, 0], np.broadcast_to(np.array([0.0, -1.0, 0.0]), (Nu_sl, 3)))
        _add_sole_wall(pts_sl_top[:, -1], pts_sl_bot[:, -1], np.broadcast_to(np.array([0.0, 1.0, 0.0]), (Nu_sl, 3)))

        # BESPOKE PRECISION-MATCHED GOTHIC CHEVRON ANTI-SLIP TREAD LUGS (防滑纹 — reaches exact z_ground, 100% clipped to footprint!)
        def add_tread_chevron(y_ctr, bar_len, chev_sweep, lug_h, mat_lug="AT_EbonyLeather", split_mid=True):
            # Build crisp beveled left & right angled chevron grip bars dynamically fitted to local sole width!
            sides_u = ((-0.94, -0.10), (0.10, 0.94)) if split_mid else ((-0.94, 0.94),)
            for ua, ub in sides_u:
                u_l = np.linspace(ua, ub, 7)
                v_l = np.linspace(-0.5, 0.5, 5)
                UL, VL = np.meshgrid(u_l, v_l, indexing="ij")
                y_l = y_ctr + VL * bar_len + chev_sweep * (1.0 - np.abs(UL))
                xc_l, hw_l, zb_l = sole_footprint(y_l)
                hw_safe = np.maximum(0.25 * sc, hw_l - 0.16 * sc)
                # Beveled trapezoidal lug profile (crisp chamfered edges for realistic anti-slip tread blocks!)
                is_cham_u = (np.abs(UL - ua) < 0.05) | (np.abs(UL - ub) < 0.05)
                is_cham_v = (np.abs(VL) >= 0.48)
                cham = np.where(is_cham_u | is_cham_v, 0.09 * sc, 0.0)
                z_lug_bot = np.maximum(z_ground, zb_l - lug_h) + cham
                p_lg = np.stack([xc_l + UL * hw_safe, y_l, z_lug_bot], axis=-1)
                n_lg = np.broadcast_to(np.array([0.0, 0.0, -1.0]), p_lg.shape).copy()
                uv_lg = np.stack([(UL + 1.0) * 0.5, VL + 0.5], axis=-1)
                # Extrude upward into sole base (+lug_h + 0.08*sc) so every lug is solidly anchored with zero float!
                builder.add_thick_grid_plate(
                    p_lg, n_lg, lug_h + 0.06 * sc, uv_lg, mat_lug, w_sabaton,
                    wrap_u=False, close_back=True, wall_mat_name=mat_lug,
                    crease_u=(1, 5), crease_v=(1, 3),
                )

        # 1) Heel Anti-Slip Tread: 3 curved chevron grip bars + forged dark-iron horseshoe heel protector at rear!
        y_heel_treads = np.linspace(y_heel_apex + 1.65 * sc, y_heel_front - 0.65 * sc, 3)
        for _yh in y_heel_treads:
            add_tread_chevron(_yh, bar_len=1.05 * sc, chev_sweep=-0.45 * sc, lug_h=0.32 * sc, mat_lug="AT_EbonyLeather", split_mid=True)
        # Rear forged dark-iron horseshoe heel tap flush along exact rounded heel curve!
        add_tread_chevron(y_heel_apex + 0.72 * sc, bar_len=0.72 * sc, chev_sweep=-0.35 * sc, lug_h=0.31 * sc, mat_lug="AT_BluedSteel", split_mid=False)

        # 2) Forefoot Anti-Slip Tread: 7 precision Gothic V-chevron grip bars tapering seamlessly into pointed toe!
        y_fore_treads = np.linspace(y_arch_end + 0.60 * sc, y_toe_tip - 2.30 * sc, 7)
        for _idx_f, _yf in enumerate(y_fore_treads):
            bl = (1.15 - 0.05 * _idx_f) * sc
            sw = (0.72 - 0.03 * _idx_f) * sc
            add_tread_chevron(_yf, bar_len=bl, chev_sweep=sw, lug_h=0.31 * sc, mat_lug="AT_EbonyLeather", split_mid=True)
        # Front forged dark-steel pointed toe-tap plate matching exact pointed Gothic toe tip!
        add_tread_chevron(y_toe_tip - 1.18 * sc, bar_len=0.88 * sc, chev_sweep=0.42 * sc, lug_h=0.26 * sc, mat_lug="AT_BluedSteel", split_mid=False)

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor.get("skeleton", ""),
        source_tag=f"ArcaneTemplarSet20261202/Boots/boots_{body}",
        extra={"body": body},
    )
    save_json(BOOTS_OUT_DIR / f"boots_{body}.json.gz", out_mesh, gz=True)
    print(f"  AT_BOOTS   {body:7s}: verts={len(out_mesh['positions']):6d} tris={len(out_mesh['triangles']):6d} slots={out_mesh['material_slots']}", flush=True)


def main():
    for body in ("Jason", "Kaitlin"):
        for suffix in ("", "_boot", "_short", "_high", "_tactical"):
            name, nv, nt, sl = build_leg_armor_variant(body, suffix)
            print(f"  AT_LEGS    {name:22s}: verts={nv:6d} tris={nt:6d} slots={sl}", flush=True)
    for body in ("Jason", "Kaitlin"):
        build_arcane_boots(body)


if __name__ == "__main__":
    main()
