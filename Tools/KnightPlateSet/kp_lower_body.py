"""Author the 3P Knight Leg Armor (`pants` slot: Jason & Kaitlin × 5 boot-cut variants = 10 SkeletalMeshes)
and 3P Knight Greaves & Articulated Sabatons (`boots` slot: Jason & Kaitlin = 2 SkeletalMeshes).

Matches approved V1 concept sheets (KnightHeavyArmorDesign20261201):
  Leg Armor (`ue_knight_plate_legs`):
    - Charcoal diamond-quilted arming trousers (KP_Gambeson) with muted oxblood waistband trim (KP_Oxblood)
    - Heavy dark chestnut leather trouser waist belt + aged brass buckle (KP_Leather + KP_Brass)
    - Blackened riveted 4-in-1 European chainmail groin & hip gusset (KP_Maille)
    - Contoured front-and-outer dark-steel thigh Cuisses with crisp vertical Gothic spine ridge,
      rolled antiqued brass upper/lower borders, domed rivets & twin rear leather buckle straps
    - Sculpted Knee Poleyns (domed patella cop, central crest, upper & lower articulating collar lames,
      rolled brass trim, domed rivets & signature scalloped outer Gothic side fan-wing!)
    - Tapered quilted lower calves tailored cleanly to all 5 FPSGAME boot cuts (default/boot/short/high/tactical)
  Boots (`ue_knight_plate_boots`):
    - Anatomically contoured closed dark-steel Shin Greaves terminating cleanly just BELOW the patella
      (so knee poleyns belong to `pants` slot & boots mix cleanly with ANY trousers!), subtle shin crest,
      rolled antiqued brass top & ankle rims, inner quilted cuff liner, twin rear calf leather buckle straps
    - Rounded brass-riveted ankle pivot bosses
    - 5-lame articulated overlapping steel Sabatons with rounded-almond combat toe cap over thick
      dark-chestnut armored leather vamp & lugged battle outsole (flexes cleanly with `foot` -> `ball` bone!)
"""
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.spatial import cKDTree

from kp_geom import (
    ArmorBuilder,
    DONOR_SET,
    SET,
    compute_vertex_normals,
    normalize_weights,
    save_json,
    smoothstep,
    unit,
)

LEGS_OUT_DIR = SET / "LegArmor/Authored"
BOOTS_OUT_DIR = SET / "Boots/Authored"


class LegTubeFrame:
    """Anatomical cylindrical coordinate frame along one leg segment (thigh: hip -> knee, OR shin: knee -> ankle)
    fitted strictly to that leg's native donor vertices so steel cuisses, poleyns, and greaves NEVER clip cloth!

    Coordinates:
      s     : distance down from top joint (cm). 0 at hip/knee -> L at knee/ankle.
      theta : angle around leg (rad):
              0      = +Y (dead front shin/thigh crest!)
              +pi/2  = lateral outer side (+X on left leg, -X on right leg!)
              -pi/2  = medial inner side (facing opposite leg)
              +/-pi  = -Y (dead rear calf/hamstring)
    """
    def __init__(self, pts, mask, p_top, p_bot, side):
        self.side = side
        self.sgn = 1.0 if side == "l" else -1.0
        self.p0 = np.asarray(p_top, dtype=np.float64)
        self.p1 = np.asarray(p_bot, dtype=np.float64)
        vec = self.p1 - self.p0
        self.L = float(np.linalg.norm(vec))
        self.ax = vec / max(self.L, 1e-6)  # points downward along leg!
        # Forward (+Y projected perpendicular to leg axis)
        fwd = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        self.fwd = unit(fwd - self.ax * float(np.dot(fwd, self.ax)))
        # Lateral outward (+X for left leg, -X for right leg)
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
        af = rel @ self.fwd
        al = rel @ self.lat
        theta = np.arctan2(al, af)  # 0 = front, +pi/2 = outer lateral, -pi/2 = inner medial
        rad = np.sqrt(af * af + al * al)
        return s, theta, rad

    def sample_r(self, s, theta):
        s_arr = np.asarray(s, dtype=np.float64)
        th_arr = ((np.asarray(theta, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        ns, nt = self.R_tab.shape
        fs = np.clip((s_arr - self.s_grid[0]) / max(self.s_grid[-1] - self.s_grid[0], 1e-6) * (ns - 1), 0.0, ns - 1.0001)
        ft = ((th_arr + np.pi) / (2.0 * np.pi) * nt) % nt
        i0 = np.floor(fs).astype(np.int32)
        i1 = np.minimum(i0 + 1, ns - 1)
        j0 = np.floor(ft).astype(np.int32) % nt
        j1 = (j0 + 1) % nt
        ws = fs - i0
        wt = ft - np.floor(ft)
        r0 = self.R_tab[i0, j0] * (1.0 - wt) + self.R_tab[i0, j1] * wt
        r1 = self.R_tab[i1, j0] * (1.0 - wt) + self.R_tab[i1, j1] * wt
        return r0 * (1.0 - ws) + r1 * ws

    def eval(self, s, theta, clearance, bump=0.0):
        s = np.asarray(s, dtype=np.float64)
        theta = np.asarray(theta, dtype=np.float64)
        r = self.sample_r(s, theta) + clearance + bump
        nrm = unit(np.cos(theta)[..., None] * self.fwd + np.sin(theta)[..., None] * self.lat)
        pts = self.p0 + s[..., None] * self.ax + r[..., None] * nrm
        return pts, nrm


def build_leg_armor_variant(body, suffix):
    """Build one boot-cut variant of Knight Leg Armor (`pants{suffix}_{body}.json.gz`)."""
    is_female = (body == "Kaitlin")
    sc = 0.95 if is_female else 1.00
    donor = json.loads((DONOR_SET / f"FieldTrousersR2/Authored/pants{suffix}_{body}.json").read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    slots = donor["material_slots"]
    bones = donor["bones"]
    bmap = {b["name"]: b for b in bones}
    weights = donor["weights"]

    # Keep ONLY clean trouser fabric shell (drop cargo pockets/zippers/hardware/thread from FieldTrousersR2!)
    # FieldTrousersR2 slots: FT_Ripstop, FT_Stretch, FT_Reinforcement, FT_Webbing, FT_Hardware, FT_Thread, ...
    drop_names = {"FT_Hardware", "FT_Thread", "FT_Webbing", "FT_Zipper", "FT_Button"}
    keep_s = {i for i, n in enumerate(slots) if n not in drop_names}
    keep_t = np.array([int(m) in keep_s for m in tms], dtype=bool)
    base_tris = tris[keep_t]

    used_v = np.unique(base_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v].copy()
    b_tris = v_remap[base_tris]
    b_w = [weights[int(i)] for i in used_v]

    # Gently pull baggy tactical cargo pockets inward on outer thighs so cuisses sit sleekly without bulky bumps!
    th_l = np.asarray(bmap["thigh_l"]["position"], dtype=np.float64)
    th_r = np.asarray(bmap["thigh_r"]["position"], dtype=np.float64)
    cf_l = np.asarray(bmap["calf_l"]["position"], dtype=np.float64)
    cf_r = np.asarray(bmap["calf_r"]["position"], dtype=np.float64)
    pel = np.asarray(bmap["pelvis"]["position"], dtype=np.float64)

    # Smooth any protruding cargo pocket bulge on mid-thigh (Z in [54, 78]) slightly toward thigh axis
    for side, p_th, p_cf, sgn in (("l", th_l, cf_l, 1.0), ("r", th_r, cf_r, -1.0)):
        ax = unit(p_cf - p_th)
        L_th = float(np.linalg.norm(p_cf - p_th))
        m_leg = (b_pts[:, 0] * sgn > 1.5) & (b_pts[:, 2] < p_th[2] - 2.0) & (b_pts[:, 2] > p_cf[2] + 3.0)
        idx = np.flatnonzero(m_leg)
        if len(idx):
            rel = b_pts[idx] - p_th
            s_a = rel @ ax
            rad_v = rel - s_a[:, None] * ax
            r_cur = np.linalg.norm(rad_v, axis=1)
            # Soft cap outer thigh radius (slim tailored arming hose instead of baggy cargo pockets!)
            r_cap = np.interp(s_a / L_th, [0.0, 0.35, 0.70, 1.0], [10.6 * sc, 9.8 * sc, 8.2 * sc, 6.8 * sc])
            excess = np.maximum(0.0, r_cur - r_cap)
            if np.any(excess > 0.0):
                b_pts[idx] -= unit(rad_v) * (excess * 0.72)[:, None]

        # On boot-tuck variants, taper lower calf cleanly below knee so quilted trousers slide cleanly INSIDE steel greaves!
        if suffix in ("_boot", "_high", "_tactical", "_short"):
            p_ft = np.asarray(bmap[f"foot_{side}"]["position"], dtype=np.float64)
            ax_sh = unit(p_ft - p_cf)
            L_sh = float(np.linalg.norm(p_ft - p_cf))
            m_cf = (b_pts[:, 0] * sgn > 0.5) & (b_pts[:, 2] < p_cf[2] - 2.5 * sc)
            cidx = np.flatnonzero(m_cf)
            if len(cidx):
                rel_c = b_pts[cidx] - p_cf
                s_c = rel_c @ ax_sh
                rad_c = rel_c - s_c[:, None] * ax_sh
                rc_cur = np.linalg.norm(rad_c, axis=1)
                rc_cap = np.interp(s_c / max(L_sh, 1.0), [0.0, 0.25, 0.55, 1.0], [6.4 * sc, 5.7 * sc, 5.1 * sc, 4.3 * sc])
                ex_c = np.maximum(0.0, rc_cur - rc_cap)
                if np.any(ex_c > 0.0):
                    b_pts[cidx] -= unit(rad_c) * (ex_c * 0.88)[:, None]


    # Gently tuck loose cargo-pants center-crotch fly pleats slightly back so brown under-trousers lie neat beneath the draped maille brayette!
    m_fly = (np.abs(b_pts[:, 0]) < 7.5 * sc) & (b_pts[:, 2] > pel[2] - 15.0 * sc) & (b_pts[:, 2] < pel[2] + 3.0 * sc) & (b_pts[:, 1] > pel[1] - 1.5 * sc)
    if np.any(m_fly):
        y_med_fly = float(np.percentile(b_pts[m_fly, 1], 70.0))
        excess_y = np.maximum(0.0, b_pts[m_fly, 1] - y_med_fly)
        b_pts[m_fly, 1] -= excess_y * 0.65

    # Clean diamond-quilting UVs across the warm brown quilted arming trousers + russet-oxblood waistband trim!
    b_uv = np.zeros((len(b_pts), 2), dtype=np.float64)
    z_top_w = float(np.percentile(b_pts[:, 2], 99.5))
    # Continuous leg cylindrical UVs (30 cm tile -> crisp ~2.5 cm diamond quilting!)
    is_left = b_pts[:, 0] >= 0.0
    cx_leg = np.where(is_left, th_l[0], th_r[0])
    cy_leg = np.where(is_left, th_l[1], th_r[1])
    ang_leg = np.arctan2(b_pts[:, 0] - cx_leg, b_pts[:, 1] - cy_leg)
    b_uv[:, 0] = (ang_leg + np.pi) * 8.0 / 30.0
    b_uv[:, 1] = (b_pts[:, 2] - 12.0) / 30.0

    # Oxblood top waistband piping strip (top 1.6 cm of trousers!)
    is_ox_v = b_pts[:, 2] > (z_top_w - 1.6 * sc)

    builder = ArmorBuilder()
    b_nrm = compute_vertex_normals(b_pts, b_tris)
    tri_ox = is_ox_v[b_tris].mean(axis=1) > 0.5
    tri_gm = ~tri_ox

    if np.any(tri_gm):
        builder.add_mesh(b_pts, b_tris[tri_gm], b_uv, "KP_Gambeson", b_w, normals=b_nrm, smooth=True)
    if np.any(tri_ox):
        builder.add_mesh(b_pts, b_tris[tri_ox], b_uv * 2.0, "KP_Oxblood", b_w, normals=b_nrm, smooth=True)

    # ------------------------------------------------------------------
    # SCULPTED DRAPED BLACKENED RIVETED MAILLE BRAYETTE / GROIN SKIRT (ZERO CRUMPLED CLOTH FOLDS!)
    # ------------------------------------------------------------------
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
    u_m = np.linspace(-1.0, 1.0, Nu_m)
    t_m = np.linspace(0.0, 1.0, Nv_m)  # 0 = tucked cleanly under fauld/skirt, 1 = clean medieval pointed-U Gothic groin apron!
    UM, TM = np.meshgrid(u_m, t_m, indexing="ij")
    half_w_m = (9.6 - 7.8 * (TM ** 1.35)) * sc
    XM = UM * half_w_m
    z_m_top = pel[2] + 3.4 * sc
    z_m_bot = pel[2] - (11.2 - 3.6 * (UM ** 2)) * sc
    ZM = z_m_top * (1.0 - TM) + z_m_bot * TM

    # Sample smooth maximum trouser front Y over the groin region so draped maille hangs cleanly OUTSIDE cloth with zero pinch!
    front_cloth = b_pts[(np.abs(b_pts[:, 0]) < 12.5 * sc) & (b_pts[:, 2] > pel[2] - 17.0 * sc) & (b_pts[:, 2] < pel[2] + 6.0 * sc) & (b_pts[:, 1] > pel[1] - 1.0 * sc)]
    YM = np.zeros_like(XM)
    y_fallback = float(np.percentile(front_cloth[:, 1], 88.0)) if len(front_cloth) else (pel[1] + 10.5 * sc)
    for i in range(Nu_m):
        for j in range(Nv_m):
            m_loc = (np.abs(front_cloth[:, 0] - XM[i, j]) < 2.6 * sc) & (np.abs(front_cloth[:, 2] - ZM[i, j]) < 2.4 * sc)
            YM[i, j] = float(np.percentile(front_cloth[m_loc, 1], 97.0)) if np.any(m_loc) else y_fallback
    # Enforce exact left-right symmetry & smooth gravity drape (ZERO cloth creases or center crotch pinch!)
    YM = 0.5 * (YM + YM[::-1, :])
    YM = gaussian_filter(YM, sigma=(1.6, 1.4), mode="nearest")
    # Convex forward drape clearance + gentle horizontal curvature wrapping cleanly toward inner thighs
    drape_bow = 0.85 * sc + 0.55 * sc * (1.0 - UM ** 2) * np.sin(np.pi * np.clip(TM, 0.05, 0.95)) - 0.55 * sc * (UM ** 2) * (0.4 + 0.6 * TM)
    YM = YM + drape_bow

    # Hard positive clearance guard: push any point forward if a cloth vertex still approaches within 0.38 cm
    for i in range(Nu_m):
        for j in range(Nv_m):
            m_chk = (np.abs(front_cloth[:, 0] - XM[i, j]) < 1.8 * sc) & (np.abs(front_cloth[:, 2] - ZM[i, j]) < 1.8 * sc)
            if np.any(m_chk):
                YM[i, j] = max(YM[i, j], float(front_cloth[m_chk, 1].max()) + 0.42 * sc)
    YM = gaussian_filter(YM, sigma=(0.75, 0.75), mode="nearest")

    pts_ml = np.stack([XM, YM, ZM], axis=-1)
    # Outward front-drape normals
    t_u = np.gradient(pts_ml, axis=0)
    t_v = np.gradient(pts_ml, axis=1)
    nrm_ml = unit(np.cross(t_v, t_u))
    # Ensure normals point forward (+Y)
    flip_n = nrm_ml[..., 1] < 0.0
    nrm_ml[flip_n] = -nrm_ml[flip_n]
    uv_ml = np.stack([XM / 11.5, (ZM - 60.0) / 11.5], axis=-1)
    builder.add_thick_grid_plate(pts_ml, nrm_ml, 0.22, uv_ml, "KP_Maille", w_brayette, wrap_u=False, close_back=True)

    # Helper: exact per-vertex clearance pushout guaranteeing ZERO cloth poke-through on thigh plates & leather straps!
    cloth_tree = cKDTree(b_pts)

    def push_outside_leg(pts_arr, nrm_arr, leg_fr, min_clear=0.28):
        """Cylindrical (s, theta) global clearance guard against ALL base trouser vertices on this leg -> GUARANTEED 0 buried verts!"""
        orig_sh = pts_arr.shape
        q = pts_arr.reshape(-1, 3).copy()
        n = nrm_arr.reshape(-1, 3)
        leg_cloth = b_pts[(b_pts[:, 0] * leg_fr.sgn > 0.2) & (b_pts[:, 2] < leg_fr.p0[2] + 4.0) & (b_pts[:, 2] > leg_fr.p1[2] - 10.0)]
        sc_all, thc_all, rc_all = leg_fr.world_to_leg(leg_cloth)

        def clamp_pass(arr_q, mc):
            sq, thq, rq = leg_fr.world_to_leg(arr_q)
            for idx_q in range(len(arr_q)):
                ds = np.abs(sc_all - sq[idx_q])
                da = np.abs(((thc_all - thq[idx_q] + np.pi) % (2.0 * np.pi)) - np.pi)
                m = (ds < 1.35 * sc) & (da < 0.16)
                if np.any(m):
                    need = float(rc_all[m].max()) + mc - float(rq[idx_q])
                    if need > 0.0:
                        arr_q[idx_q] += n[idx_q] * need
            return arr_q

        # Pass 1: push out with smooth margin, smooth gently, then Pass 2 hard-floor guarantee (ZERO post-smooth dip!)
        q = clamp_pass(q, min_clear + 0.08 * sc)
        out_p = q.reshape(orig_sh)
        if out_p.ndim == 2 and len(out_p) >= 5:
            out_p = gaussian_filter1d(out_p, sigma=0.75, axis=0, mode="nearest")
        elif out_p.ndim == 3:
            out_p = gaussian_filter(out_p, sigma=(0.65, 0.65, 0.0), mode="nearest")
        q2 = clamp_pass(out_p.reshape(-1, 3), min_clear)
        return q2.reshape(orig_sh)

    # ------------------------------------------------------------------
    # LEFT & RIGHT STEEL THIGH CUISSES + SCULPTED FAN-WING KNEE POLEYNS
    # ------------------------------------------------------------------
    for side, p_th, p_cf, sgn in (("l", th_l, cf_l, 1.0), ("r", th_r, cf_r, -1.0)):
        bi_th = bmap[f"thigh_{side}"]["index"]
        bi_cf = bmap[f"calf_{side}"]["index"]
        # Select native trouser vertices on this leg (from hip down past knee)
        lmask = (b_pts[:, 0] * sgn > 0.5) & (b_pts[:, 2] < p_th[2] + 3.0) & (b_pts[:, 2] > p_cf[2] - 9.0)
        fr = LegTubeFrame(b_pts, lmask, p_th, p_cf, side)

        # Keep each plate, its rolled rim and its fasteners on a single link.
        # The trousers and mail underneath retain their original flexible skin.
        def w_cuisse(q):
            return [[[bi_th, 1.0]] for _ in q]

        def w_shin(q):
            return [[[bi_cf, 1.0]] for _ in q]

        knee_bone = bmap[f"calf_knee_{side}"]["index"]
        def w_poleyn(q):
            return [[[knee_bone, 1.0]] for _ in q]

        # 1. Front & Outer Steel Thigh Cuisse (cleanly arched brow, rounded inner groin bevel, ZERO cloth clip!)
        s_c0 = 7.6 * sc
        s_c1 = fr.L - 5.2 * sc
        Nu_c, Nv_c = 28, 16
        # theta: -0.26*pi (smooth medial margin clear of draped maille brayette!) -> 0 (front crest) -> +0.60*pi (outer thigh)
        th_c = np.linspace(-0.26 * np.pi, 0.60 * np.pi, Nu_c)
        sv_c = np.linspace(s_c0, s_c1, Nv_c)
        TH_C, SS_C = np.meshgrid(th_c, sv_c, indexing="ij")
        t_c = (SS_C - s_c0) / max(s_c1 - s_c0, 1e-6)
        # Authentic medieval cuisse brow arch + graceful downward inner-groin bevel (eliminates jagged crotch corner!)
        inner_bevel = 2.4 * sc * (1.0 - t_c) * smoothstep((-TH_C - 0.06 * np.pi) / (0.20 * np.pi))
        SS_C_mod = SS_C - 2.1 * sc * (1.0 - t_c) * np.exp(-((TH_C / 0.36) ** 2)) + inner_bevel
        # Crisp vertical Gothic central thigh crest + subtle flanking flutes!
        crest_c = 0.56 * sc * np.exp(-((TH_C / 0.16) ** 2))
        flute_c = -0.10 * sc * np.exp(-(((np.abs(TH_C) - 0.28) / 0.12) ** 2)) * np.sin(np.pi * t_c)
        pts_c, nrm_c = fr.eval(SS_C_mod, TH_C, 0.68 * sc, crest_c + flute_c)
        pts_c = push_outside_leg(pts_c, nrm_c, fr, min_clear=0.35 * sc)
        uv_c = np.stack([(TH_C + np.pi) * 6.5 / 30.0, SS_C_mod / 30.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_c, nrm_c, 0.28, uv_c, "KP_Steel", w_cuisse,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0", "v1"), rim_radius=0.125 * sc,
        )
        # Twin Dark Saddle-Leather Thigh Buckle Straps cleanly below gluteal fold (s_frac=0.48, 0.78) -> 100% outside brown gambeson!
        for s_frac in (0.48, 0.78):
            s_st = s_c0 + s_frac * (s_c1 - s_c0)
            # Runs strictly from outer cuisse rim (+0.58*pi) around rear hamstring to inner cuisse rim (+1.75*pi = -0.25*pi)
            a_st = np.linspace(0.58 * np.pi, 1.75 * np.pi, 26)
            p_st, n_st = fr.eval(np.full_like(a_st, s_st), a_st, 0.56 * sc)
            p_st = push_outside_leg(p_st, n_st, fr, min_clear=0.26 * sc)
            builder.add_strap_with_buckle(p_st, n_st, width=1.65 * sc, thickness=0.24, weight_fn=w_cuisse, buckle_at=0.45, closed=False)
            # Domed brass anchor rivets pinning each strap cleanly onto the outer & inner cuisse rims!
            builder.add_rivet(p_st[0] + n_st[0] * 0.24, n_st[0], radius=0.19 * sc, height=0.13 * sc, mat_name="KP_Brass", weight_fn=w_cuisse)
            builder.add_rivet(p_st[-1] + n_st[-1] * 0.24, n_st[-1], radius=0.19 * sc, height=0.13 * sc, mat_name="KP_Brass", weight_fn=w_cuisse)

        # 2. Articulated Knee Poleyn Upper & Lower Collar Lames (arched Gothic brow over patella, 0 cloth clip!)
        for s0, s1, clr_l, rim_e in (
            (fr.L - 7.6 * sc, fr.L - 3.4 * sc, 0.92 * sc, ("v0",)),
            (fr.L + 3.2 * sc, fr.L + 7.2 * sc, 0.90 * sc, ("v1",)),
        ):
            Nu_l, Nv_l = 24, 7
            th_l_g = np.linspace(-0.42 * np.pi, 0.62 * np.pi, Nu_l)
            sv_l_g = np.linspace(s0, s1, Nv_l)
            TH_L, SS_L = np.meshgrid(th_l_g, sv_l_g, indexing="ij")
            # Pointed central arch away from patella center
            sgn_dir = -1.0 if s0 < fr.L else 1.0
            SS_L = SS_L + sgn_dir * 1.1 * sc * np.exp(-((TH_L / 0.42) ** 2))
            ridge_l = 0.48 * sc * np.exp(-((TH_L / 0.16) ** 2))
            pts_l, nrm_l = fr.eval(SS_L, TH_L, clr_l, ridge_l)
            uv_l = np.stack([(TH_L + np.pi) * 6.0 / 26.0, (SS_L - fr.L) / 26.0], axis=-1)
            builder.add_thick_grid_plate(
                pts_l, nrm_l, 0.26, uv_l, "KP_Steel", w_cuisse if s0 < fr.L else w_shin,
                wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=rim_e, rim_radius=0.115 * sc,
            )

        # 3. Sculpted Pointed Gothic Knee Poleyn Cop + Signature Scalloped Outer Fan-Wing!
        Nu_k, Nv_k = 36, 15
        th_k = np.linspace(-0.44 * np.pi, 0.90 * np.pi, Nu_k)
        sv_k = np.linspace(-1.0, 1.0, Nv_k)
        TH_K, SN_K = np.meshgrid(th_k, sv_k, indexing="ij")
        # Authentic Gothic diamond/pointed silhouette: tallest vertically over front kneecap (theta=0),
        # slimmed down along lateral sides, then flaring out into scalloped outer fan-wing (+0.45..+0.90*pi)!
        wing_k = smoothstep((TH_K - 0.36 * np.pi) / (0.26 * np.pi))
        scallop_k = 1.0 + 0.18 * np.cos(SN_K * np.pi * 2.5)
        half_h = (3.4 + 1.8 * np.exp(-((TH_K / 0.38) ** 2)) + 1.6 * wing_k) * sc
        SS_K_mod = fr.L + SN_K * half_h
        d_pat = np.sqrt((TH_K / 0.50) ** 2 + (SN_K / 0.92) ** 2)
        pat_dome = 1.65 * sc * np.clip(1.0 - d_pat ** 2, 0.0, 1.0) ** 0.72
        # Crisp transverse horizontal keel crest + vertical patella spine
        pat_crest = (
            0.52 * sc * np.exp(-((SN_K / 0.20) ** 2)) * np.exp(-((TH_K / 0.72) ** 2))
            + 0.35 * sc * np.exp(-((TH_K / 0.15) ** 2)) * (1.0 - 0.5 * SN_K ** 2)
        )
        wing_flare_k = 1.85 * sc * wing_k * (1.0 - 0.28 * SN_K ** 2) * scallop_k
        pts_k, nrm_k = fr.eval(SS_K_mod, TH_K, 1.08 * sc, pat_dome + pat_crest + wing_flare_k)
        uv_k = np.stack([(TH_K + np.pi) * 6.0 / 24.0, (SS_K_mod - fr.L) / 24.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_k, nrm_k, 0.28, uv_k, "KP_Steel", w_poleyn,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("u1", "v0", "v1"), rim_radius=0.16 * sc,
        )
        for r_th in (-0.30 * np.pi, 0.70 * np.pi):
            rp, rn = fr.eval(fr.L, r_th, 1.95 * sc if r_th > 0 else 1.25 * sc)
            builder.add_rivet(rp, rn, radius=0.22 * sc, height=0.15 * sc, mat_name="KP_Brass", weight_fn=w_poleyn)

        # Rear knee dark saddle-leather retaining strap (guaranteed outside brown quilted cloth!)
        a_ks = np.linspace(0.62 * np.pi, 1.62 * np.pi, 20)
        pk, nk = fr.eval(np.full_like(a_ks, fr.L + 1.0 * sc), a_ks, 0.56 * sc)
        pk = push_outside_leg(pk, nk, fr, min_clear=0.26 * sc)
        builder.add_strap_with_buckle(pk, nk, width=1.45 * sc, thickness=0.22, weight_fn=w_poleyn, buckle_at=0.5, closed=False)

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor.get("skeleton", ""),
        source_tag=f"KnightPlateSet20261201/LegArmor/legs{suffix}_{body}",
        extra={"body": body, "cut": suffix or "default"},
    )
    out_path = LEGS_OUT_DIR / f"legs{suffix}_{body}.json.gz"
    save_json(out_path, out_mesh, gz=True)
    return f"legs{suffix}_{body}", len(out_mesh["positions"]), len(out_mesh["triangles"]), out_mesh["material_slots"]


# ==============================================================================
# 3P KNIGHT GREAVES & ARTICULATED 5-LAME STEEL SABATONS (`boots` SLOT!)
# ==============================================================================

def build_knight_boots(body):
    """Build Jason or Kaitlin Sleek Anatomical Closed Steel Greaves + 100% Steel 5-Lame Articulated Sabatons
    over a thick lugged dark-leather battle outsole (`boots_{body}.json.gz`).
    Greave terminates cleanly just below the patella (knee poleyn belongs to `pants` slot for clean mix-and-match!).
    """
    is_female = (body == "Kaitlin")
    sc = 0.95 if is_female else 1.00
    donor = json.loads((DONOR_SET / f"RidgeBootsR2/Authored/boots_{body}.json").read_bytes())
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    slots = donor["material_slots"]
    bones = donor["bones"]
    bmap = {b["name"]: b for b in bones}
    weights = donor["weights"]

    # Keep ONLY the rugged dark lugged battle outsole (`RB_Outsole`) from RidgeBootsR2 (NO bulky brown hiking upper
    # poking through the steel sabatons, and NO exposed rear-knee calf skin clipping through trousers!).
    outsole_s = {i for i, n in enumerate(slots) if n == "RB_Outsole"}
    foot_ref_s = {i for i, n in enumerate(slots) if n in ("RB_Suede", "RB_Textile", "RB_Outsole")}
    out_tris = tris[np.array([int(m) in outsole_s for m in tms], dtype=bool)]
    ref_v = np.unique(tris[np.array([int(m) in foot_ref_s for m in tms], dtype=bool)])
    ref_pts = pts[ref_v]

    used_v = np.unique(out_tris)
    v_remap = np.full(len(pts), -1, dtype=np.int32)
    v_remap[used_v] = np.arange(len(used_v), dtype=np.int32)
    o_pts = pts[used_v].copy()
    # Flatten the upper mudguard & rear heel bumper of RidgeBoots outsole so ONLY the rugged sole stays below steel sabatons!
    o_z_min = float(np.percentile(o_pts[:, 2], 1.0))
    o_pts[:, 2] = np.minimum(o_pts[:, 2], o_z_min + 2.15 * sc)
    o_tris = v_remap[out_tris]
    o_w = [weights[int(i)] for i in used_v]
    o_nrm = compute_vertex_normals(o_pts, o_tris)
    o_uv = np.c_[(o_pts[:, 0] + o_pts[:, 2] * 0.5) / 14.0, o_pts[:, 1] / 14.0]

    builder = ArmorBuilder()
    # Rugged dark waxed saddle-leather battle outsole foundation (clean dark contrast under steel sabatons!)
    builder.add_mesh(o_pts, o_tris, o_uv, "KP_Leather", o_w, normals=o_nrm, smooth=True)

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

        # ------------------------------------------------------------------
        # 1. SLEEK ANATOMICAL CLOSED DARK-STEEL SHIN GREAVE (ZERO LUMPY STEPS!)
        # ------------------------------------------------------------------
        # Pure anatomical forged shin/calf spline (muscular gastrocnemius curve tapering cleanly into sleek ankle!)
        s_g0 = 5.4 * sc            # cleanly below knee poleyn lower rim (~41.9 cm Jason / ~41.5 cm Kaitlin)
        s_g1 = L_sh - 0.6 * sc     # right at ankle joint

        def eval_greave_spline(s_arr, th_arr, radial_off=0.0, crest_amp=0.0):
            t = np.clip((s_arr - s_g0) / max(s_g1 - s_g0, 1e-6), 0.0, 1.0)
            # Smooth anatomical radius profile along shin (cm):
            # Front shin: gentle taper 6.3 -> 4.9 cm; Rear calf muscle swell peaking at t=0.28 (7.3 cm) -> sleek ankle (4.8 cm)!
            r_lat = np.interp(t, [0.0, 0.25, 0.55, 0.85, 1.0], [6.55, 6.75, 5.85, 4.95, 5.15]) * sc
            r_front = np.interp(t, [0.0, 0.25, 0.55, 0.85, 1.0], [6.35, 6.15, 5.55, 5.15, 5.45]) * sc
            r_back = np.interp(t, [0.0, 0.26, 0.55, 0.85, 1.0], [6.65, 7.65, 6.35, 5.15, 5.35]) * sc
            # Blend front (+cos) vs back (-cos) vs lateral (sin)
            ct = np.cos(th_arr)
            st = np.sin(th_arr)
            r_ap = np.where(ct >= 0.0, r_front, r_back)
            r_base = np.sqrt((r_ap * ct) ** 2 + (r_lat * st) ** 2 + 1e-12)
            # Subtle sharp anterior shin crest along theta=0
            crest = crest_amp * np.exp(-((th_arr / 0.16) ** 2)) * (0.75 + 0.25 * np.sin(np.pi * t))
            # Gentle flare at very top opening so quilted trousers tuck in cleanly with zero poke-through!
            top_fl = 0.42 * sc * smoothstep((0.16 - t) / 0.16)
            r = r_base + radial_off + top_fl + crest
            nrm = unit(ct[..., None] * fwd + st[..., None] * lat)
            # Slight anterior shift along center of shin for natural tibial alignment
            c_shift = (0.35 * sc * np.sin(np.pi * t))[..., None] * fwd
            pts_o = p_cf + s_arr[..., None] * ax + c_shift + r[..., None] * nrm
            return pts_o, nrm

        def w_greave(q, _bi_cf=bi_cf):
            return [[[int(_bi_cf), 1.0]] for _ in range(len(q))]

        # Front Shin Shell (outer overlapping half-greave with sharp Gothic shin crest + arched top brow!)
        Nu_g, Nv_g = 34, 20
        th_g = np.linspace(-0.56 * np.pi, 0.56 * np.pi, Nu_g)
        sv_g = np.linspace(s_g0, s_g1, Nv_g)
        TH_G, SS_G = np.meshgrid(th_g, sv_g, indexing="ij")
        t_g = (SS_G - s_g0) / max(s_g1 - s_g0, 1e-6)
        SS_G_mod = SS_G - 1.5 * sc * (1.0 - t_g) * np.exp(-((TH_G / 0.42) ** 2))
        pts_gf, nrm_gf = eval_greave_spline(SS_G_mod, TH_G, radial_off=0.22 * sc, crest_amp=0.65 * sc)
        uv_gf = np.stack([(TH_G + np.pi) * 6.0 / 28.0, (SS_G_mod - s_g0) / 28.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_gf, nrm_gf, 0.26, uv_gf, "KP_Steel", w_greave,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0", "v1"), rim_radius=0.17 * sc,
        )

        # Rear Calf Nested Half-Greave (completes 360-deg sleek closed tubular steel greave!)
        Nu_gr, Nv_gr = 26, 18
        th_gr = np.linspace(0.50 * np.pi, 1.50 * np.pi, Nu_gr)
        sv_gr = np.linspace(s_g0 + 0.6 * sc, s_g1 - 0.2 * sc, Nv_gr)
        TH_GR, SS_GR = np.meshgrid(th_gr, sv_gr, indexing="ij")
        pts_gr, nrm_gr = eval_greave_spline(SS_GR, TH_GR, radial_off=0.04 * sc, crest_amp=0.0)
        uv_gr = np.stack([(TH_GR + np.pi) * 6.0 / 28.0, (SS_GR - s_g0) / 28.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_gr, nrm_gr, 0.22, uv_gr, "KP_Steel", w_greave,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0", "v1"), rim_radius=0.12 * sc,
        )

        # Inner dark quilted boot collar cuff peeking 1.2 cm above greave top rim (clean dark closure, ZERO skin!)
        Nu_ln, Nv_ln = 32, 6
        a_ln = np.linspace(-np.pi, np.pi, Nu_ln, endpoint=False)
        s_ln = np.linspace(s_g0 - 1.4 * sc, s_g0 + 2.2 * sc, Nv_ln)
        ALN, SLN = np.meshgrid(a_ln, s_ln, indexing="ij")
        p_ln, n_ln = eval_greave_spline(SLN, ALN, radial_off=-0.30 * sc, crest_amp=0.0)
        uv_ln = np.stack([(ALN + np.pi) * 6.0 / 24.0, (SLN - s_g0) / 24.0], axis=-1)
        builder.add_thick_grid_plate(p_ln, n_ln, 0.20, uv_ln, "KP_Gambeson", w_greave, wrap_u=True, close_back=True)

        # Twin Dark Chestnut Leather Calf Buckle Straps + Aged Brass Buckles (exact Sheet 1 & Sheet 2!)
        for s_frac in (0.24, 0.72):
            s_st = s_g0 + s_frac * (s_g1 - s_g0)
            a_st = np.linspace(-np.pi, np.pi, 36, endpoint=False)
            p_st, n_st = eval_greave_spline(np.full_like(a_st, s_st), a_st, radial_off=0.45 * sc, crest_amp=0.25 * sc)
            builder.add_strap_with_buckle(p_st, n_st, width=1.55 * sc, thickness=0.24, weight_fn=w_greave, buckle_at=0.72, closed=True)

        # Lateral & Medial Domed Brass Ankle Pivot Bosses!
        for r_th in (-0.50 * np.pi, 0.50 * np.pi):
            ap, an = eval_greave_spline(np.array([s_g1 - 0.5 * sc]), np.array([r_th]), radial_off=0.32 * sc)
            builder.add_rivet(ap[0], an[0], radius=0.58 * sc, height=0.34 * sc, mat_name="KP_Brass", weight_fn=w_greave)

        # ------------------------------------------------------------------
        # 2. 100% FULL-COVERAGE 5-LAME ARTICULATED STEEL SABATON + ROUNDED COMBAT TOE CAP!
        # ------------------------------------------------------------------
        f_pts = lpts[lpts[:, 2] < p_ft[2] + 5.0]
        y_heel = float(np.percentile(f_pts[:, 1], 1.5))
        y_toe = float(np.percentile(f_pts[:, 1], 99.5))
        x_fc = float(np.median(f_pts[:, 0]))
        z_sole = float(np.percentile(f_pts[:, 2], 2.0)) + 1.85 * sc  # seats cleanly right atop the dark lugged outsole!

        # Smooth anatomical foot width & instep height splines derived from actual outsole envelope
        # (guaranteed wider & cleaner than outsole edges -> ZERO brown boot poking through!)
        def foot_width_height(yv):
            t_f = np.clip((yv - y_heel) / max(y_toe - y_heel, 1.0), 0.0, 1.0)
            # Heel (4.7 cm half-width) -> arch (4.5) -> ball (5.55) -> rounded combat toe (4.6)
            hw = np.interp(t_f, [0.0, 0.25, 0.55, 0.78, 0.92, 1.0], [4.65, 4.75, 5.15, 5.65, 4.95, 2.80]) * sc
            # Instep height above z_sole: ankle arch (7.6 cm) -> mid instep (5.5) -> toe box (3.7) -> tip (1.6)
            ht = np.interp(t_f, [0.0, 0.25, 0.52, 0.76, 0.92, 1.0], [7.20, 7.80, 5.75, 4.15, 3.15, 1.40]) * sc
            # Slight natural medial/lateral center offset following bone foot->ball
            xc = p_ft[0] + np.clip((yv - p_ft[1]) / max(p_bl[1] - p_ft[1], 1.0), 0.0, 1.3) * (p_bl[0] - p_ft[0]) * 0.75
            return xc, hw, ht

        def w_sabaton(q, _y_bl=p_bl[1], _bi_ft=bi_ft, _bi_bl=bi_bl):
            q = np.asarray(q, dtype=np.float64)
            out = []
            for pt in q:
                tb = smoothstep((pt[1] - (_y_bl - 2.5 * sc)) / (4.5 * sc))
                out.append(normalize_weights([(_bi_ft, 1.0 - tb), (_bi_bl, tb)]))
            return out

        # 2a. Closed Dark-Steel Heel Counter Cup (gracefully swept side transition into instep sabaton -> ZERO harsh vertical wall!)
        Nu_h, Nv_h = 28, 10
        ah = np.linspace(0.34 * np.pi, 1.66 * np.pi, Nu_h)
        zh = np.linspace(z_sole - 0.65 * sc, p_ft[2] + 1.8 * sc, Nv_h)
        AH, ZH = np.meshgrid(ah, zh, indexing="ij")
        tz_h = (ZH - z_sole) / max(p_ft[2] + 1.8 * sc - z_sole, 1.0)
        # Sweep lower heel edge slightly forward toward mid-foot arch for authentic articulated sabaton heel contour!
        fwd_sweep = 1.6 * sc * (1.0 - tz_h) * (np.sin(AH) ** 2)
        hx = p_ft[0] + (5.35 * sc * (1.0 - 0.06 * tz_h)) * np.sin(AH)
        hy = (p_ft[1] - 0.15 * sc) + (6.45 * sc * (1.0 - 0.08 * tz_h)) * np.cos(AH) + fwd_sweep
        pts_h = np.stack([hx, hy, ZH], axis=-1)
        nrm_h = unit(np.stack([np.sin(AH), np.cos(AH), np.zeros_like(AH)], axis=-1))
        uv_h = np.stack([AH * 5.0 / 22.0, ZH / 22.0], axis=-1)
        builder.add_thick_grid_plate(pts_h, nrm_h, 0.24, uv_h, "KP_Steel", w_sabaton, wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v1",), rim_radius=0.115 * sc)

        # 2b. 5 Crisp Overlapping Super-Elliptical Arched Steel Sabaton Lames (100% coverage from ankle to toe cap!)
        y_start = p_ft[1] - 0.4 * sc
        y_end = y_toe - 4.6 * sc
        n_lames = 5
        for li in range(n_lames):
            y0 = y_start + (li / n_lames) * (y_end - y_start) - 0.55 * sc
            y1 = y_start + ((li + 1) / n_lames) * (y_end - y_start) + 1.15 * sc
            Nu_s, Nv_s = 26, 6
            ang_s = np.linspace(-0.50 * np.pi, 0.50 * np.pi, Nu_s)
            yy_s = np.linspace(y0, y1, Nv_s)
            ANG_S, YY_S = np.meshgrid(ang_s, yy_s, indexing="ij")
            pts_s = np.zeros((Nu_s, Nv_s, 3), dtype=np.float64)
            nrm_s = np.zeros((Nu_s, Nv_s, 3), dtype=np.float64)
            for j, yv in enumerate(yy_s):
                xc_f, hw_f, ht_f = foot_width_height(yv)
                # Shingled outward step at leading edge of each articulated plate!
                lame_lift = (0.18 + 0.14 * (j / max(Nv_s - 1, 1))) * sc
                rx_f = hw_f + lame_lift
                rz_f = ht_f + lame_lift
                crest_s = 0.30 * sc * np.exp(-((ang_s / 0.22) ** 2))
                # Super-ellipse exponent 0.82 hugs vertical side walls right down into the dark battle outsole!
                sx = np.sign(np.sin(ang_s)) * (np.abs(np.sin(ang_s)) ** 0.82)
                cz = np.cos(ang_s) ** 0.82
                pts_s[:, j, 0] = xc_f + rx_f * sx
                pts_s[:, j, 1] = yv
                pts_s[:, j, 2] = (z_sole - 0.35 * sc) + (rz_f + crest_s) * cz
                nrm_s[:, j, :] = unit(np.c_[np.sin(ang_s) / rx_f, np.zeros(Nu_s), np.cos(ang_s) / rz_f])
            uv_s = np.stack([(ANG_S + 0.5 * np.pi) * 6.0 / 22.0, (YY_S - y_start) / 22.0], axis=-1)
            rim_e = ("v0",) if li == 0 else ()
            builder.add_thick_grid_plate(
                pts_s, nrm_s, 0.23, uv_s, "KP_Steel", w_sabaton,
                wrap_u=False, close_back=True,
                rim_mat="KP_Brass" if rim_e else None, rim_edges=rim_e, rim_radius=0.14 * sc,
            )

        # 2c. Sculpted Rounded-Almond Forged Combat Steel Toe Cap (100% sealed apex -> ZERO front V-notch!)
        xc_t, hw_t, ht_t = foot_width_height(y_end)
        Nu_tc, Nv_tc = 28, 14
        ang_tc = np.linspace(-0.50 * np.pi, 0.50 * np.pi, Nu_tc)
        t_tc = np.linspace(0.0, 1.0, Nv_tc)
        ANG_T, T_T = np.meshgrid(ang_tc, t_tc, indexing="ij")
        rx_t = (hw_t + 0.46 * sc) * np.sqrt(np.clip(1.0 - (T_T ** 2.2), 0.0004, 1.0))
        rz_t = (ht_t + 0.46 * sc) * np.sqrt(np.clip(1.0 - (T_T ** 1.95), 0.0004, 1.0))
        y_tc = (y_end - 0.6 * sc) + T_T * ((y_toe + 1.45 * sc) - (y_end - 0.6 * sc))
        sx_t = np.sign(np.sin(ANG_T)) * (np.abs(np.sin(ANG_T)) ** 0.82)
        cz_t = np.cos(ANG_T) ** 0.82
        crest_tc = 0.24 * sc * np.exp(-((ANG_T / 0.24) ** 2)) * (1.0 - T_T)
        pts_tc = np.stack([
            xc_t + rx_t * sx_t,
            y_tc,
            (z_sole - 0.35 * sc) + (rz_t + crest_tc) * cz_t,
        ], axis=-1)
        nrm_tc = unit(np.stack([np.sin(ANG_T), T_T * 0.85, np.cos(ANG_T)], axis=-1))
        uv_tc = np.stack([(ANG_T + 0.5 * np.pi) * 5.0 / 20.0, T_T * 6.0 / 20.0], axis=-1)
        builder.add_thick_grid_plate(
            pts_tc, nrm_tc, 0.23, uv_tc, "KP_Steel", w_sabaton,
            wrap_u=False, close_back=True, rim_mat="KP_Brass", rim_edges=("v0",), rim_radius=0.115 * sc,
        )

        # Dark charcoal inner-foot baffle tucked safely inside steel heel cup & sabaton lames (0 external heel poke-through!)
        xc_b, hw_b, _ = foot_width_height(0.5 * (y_heel + y_toe))
        Nu_fl, Nv_fl = 16, 10
        af = np.linspace(-0.5 * np.pi, 0.5 * np.pi, Nu_fl)
        yf = np.linspace(y_heel + 3.4 * sc, y_toe - 0.8 * sc, Nv_fl)
        AF, YF = np.meshgrid(af, yf, indexing="ij")
        pts_fl = np.zeros((Nu_fl, Nv_fl, 3), dtype=np.float64)
        for j, yv in enumerate(yf):
            xci, hwi, hti = foot_width_height(yv)
            pts_fl[:, j, 0] = xci + (hwi - 0.45 * sc) * np.sin(af)
            pts_fl[:, j, 1] = yv
            pts_fl[:, j, 2] = z_sole + (hti - 0.50 * sc) * np.cos(af)
        nrm_fl = unit(np.stack([np.sin(AF), np.zeros_like(AF), np.cos(AF)], axis=-1))
        uv_fl = np.stack([AF / 4.0, YF / 12.0], axis=-1)
        builder.add_thick_grid_plate(pts_fl, nrm_fl, 0.15, uv_fl, "KP_Gambeson", w_sabaton, wrap_u=False, close_back=False)

    out_mesh = builder.build(
        bones=bones,
        skeleton=donor.get("skeleton", ""),
        source_tag=f"KnightPlateSet20261201/Boots/boots_{body}",
        extra={"body": body},
    )
    out_path = BOOTS_OUT_DIR / f"boots_{body}.json.gz"
    save_json(out_path, out_mesh, gz=True)
    print(f"KP_BOOTS   {body:7s}: verts={len(out_mesh['positions']):6d} tris={len(out_mesh['triangles']):6d} slots={out_mesh['material_slots']}", flush=True)


def main():
    # Build all 10 Leg Armor variants (Jason & Kaitlin × 5 boot cuts)
    for body in ("Jason", "Kaitlin"):
        for suffix in ("", "_boot", "_short", "_high", "_tactical"):
            name, nv, nt, sl = build_leg_armor_variant(body, suffix)
            print(f"KP_LEGS    {name:22s}: verts={nv:6d} tris={nt:6d} slots={sl}", flush=True)
    # Build both Greaves & Sabatons Boots
    for body in ("Jason", "Kaitlin"):
        build_knight_boots(body)


if __name__ == "__main__":
    main()
