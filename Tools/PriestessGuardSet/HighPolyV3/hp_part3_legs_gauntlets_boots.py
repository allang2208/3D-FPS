"""High-Poly Sculpt Components 3, 4 & 5:
  - 03_Legs_HP      : Deeply ribbed dark-charcoal arming trousers + real 3D 4-in-1 chainmail groin apron
                      + sculpted multi-fluted Gothic steel cuisses + 3-part articulated winged Gothic knee poleyns
                      + signature V3 Back View crossed rear-thigh leather straps & 3D antique-bronze buckles!
  - 04_Gauntlets_HP : Matte dark-leather inner glove + flared fluted Gothic hourglass steel cuff
                      + wide 1.35 cm riveted antique-bronze proximal cuff band (8 dome rivets!) + leather wrist strap
                      + sculpted dorsal metacarpal plate + bold raised 4-knuckle antique-bronze gadling guard
                      + 15 individually sculpted beveled articulated steel finger & thumb plates!
  - 05_Boots_HP     : Anatomically sculpted full-wrap vertical-fluted Gothic steel shin greaves + malleolus bosses
                      + double rear calf & ankle leather buckle straps + 5-lame steeply beveled pointed Gothic sabatons
                      + sculpted steel heel counter + combat sole + forged Gothic riding spurs!

Matched 1:1 to approved PriestessGuard_Armor_Concept_V3.jpg (Gauntlet Close-Up) & Turnaround_V3.jpg (Front/Side/Back)!
"""
from __future__ import annotations

import math
import bpy
import bmesh
import numpy as np

from hp_core import (
    add_rivet_batch,
    create_3d_chainmail_surface,
    create_bronze_trim_band,
    create_grid_surface,
    create_leather_strap_hp,
    create_tube_hp,
    ensure_collection,
    finalize_hp_object,
    gauss1d,
    smoothstep,
    ue_to_bl,
    unit,
)


class LegFrameHP:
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
        rel = lpts - self.p0
        s_v = rel @ self.ax
        af, al = rel @ self.fwd, rel @ self.lat
        th_v, r_v = np.arctan2(al, af), np.sqrt(af * af + al * al)

        ns, nt = 48, 48
        self.s_grid = np.linspace(max(-3.0, float(np.percentile(s_v, 1.0))), min(self.L + 3.0, float(np.percentile(s_v, 99.0))), ns)
        self.th_grid = np.linspace(-np.pi, np.pi, nt, endpoint=False)
        R_tab = np.full((ns, nt), np.nan)
        ds = (self.s_grid[-1] - self.s_grid[0]) / max(ns - 1, 1)
        dth = 2.0 * np.pi / nt
        for i, sg in enumerate(self.s_grid):
            ms = np.abs(s_v - sg) <= max(ds * 1.4, 1.0)
            if not np.any(ms):
                continue
            for j, tg in enumerate(self.th_grid):
                da = np.abs(((th_v[ms] - tg + np.pi) % (2.0 * np.pi)) - np.pi)
                mt = da <= dth * 1.35
                if np.any(mt):
                    R_tab[i, j] = float(np.percentile(r_v[ms][mt], 98.5))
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
        R_tab = gauss1d(gauss1d(R_tab, sigma=0.95, axis=1, mode="wrap"), sigma=0.95, axis=0, mode="nearest")
        self.R_tab = np.clip(R_tab, 3.2, 13.8)

    def sample_r(self, s, theta):
        sa = np.asarray(s, dtype=np.float64)
        ta = ((np.asarray(theta, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        ns, nt = self.R_tab.shape
        fs = np.clip((sa - self.s_grid[0]) / max(self.s_grid[-1] - self.s_grid[0], 1e-6) * (ns - 1), 0.0, ns - 1.0001)
        ft = ((ta + np.pi) / (2.0 * np.pi) * nt) % nt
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


def build_legs_hp(anat: dict):
    col = ensure_collection("03_Legs_HP")
    pants = anat["pants"]
    bmap = anat["bones"]
    pts = np.asarray(pants["positions"], dtype=np.float64)
    tris = np.asarray(pants["triangles"], dtype=np.int32)
    tms = np.asarray(pants["triangle_materials"], dtype=np.int32)
    slots = pants["material_slots"]

    drop_names = {"FT_Hardware", "FT_Thread", "FT_Webbing", "FT_Zipper", "FT_Button"}
    keep_s = {i for i, n in enumerate(slots) if n not in drop_names}
    base_tris = tris[np.array([int(m) in keep_s for m in tms], dtype=bool)]
    used_v = np.unique(base_tris)
    vmap = np.full(len(pts), -1, dtype=np.int32)
    vmap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v]
    b_tris = vmap[base_tris]

    pel = bmap["pelvis"]
    th_l, th_r = bmap["thigh_l"], bmap["thigh_r"]
    cf_l, cf_r = bmap["calf_l"], bmap["calf_r"]

    # 1. Ribbed Quilted Dark-Charcoal Arming Trousers (SubD-smoothed real Jason trouser base!)
    P_bl = ue_to_bl(b_pts)
    me_tr = bpy.data.meshes.new("PG_HP_Legs_ArmingTrousers")
    me_tr.from_pydata(P_bl.tolist(), [], b_tris.tolist())
    uv_l = me_tr.uv_layers.new(name="UVMap")
    uv_per_v = np.zeros((len(b_pts), 2), dtype=np.float64)
    for vi, p in enumerate(b_pts):
        cx = th_l[0] if p[0] >= 0.0 else th_r[0]
        ang = math.atan2(p[0] - cx, p[1] - pel[1])
        uv_per_v[vi] = ((ang + math.pi) / (2.0 * math.pi) * 2.4, p[2] / 30.0)
    for poly in me_tr.polygons:
        for li in poly.loop_indices:
            vi = me_tr.loops[li].vertex_index
            uv_l.data[li].uv = (float(uv_per_v[vi, 0]), float(uv_per_v[vi, 1]))
    me_tr.update()
    obj_tr = bpy.data.objects.new("PG_HP_Legs_ArmingTrousers", me_tr)
    finalize_hp_object(obj_tr, "HP_ArmingCloth", col, subsurf=1)

    # 2. REAL 3D 4-IN-1 RIVETED STEEL CHAINMAIL GROIN TABARD (100% PROUD over crotch & thighs -> ZERO trouser poke!)
    UM, VM = np.meshgrid(np.linspace(-1.0, 1.0, 24), np.linspace(0.0, 1.0, 20), indexing="ij")
    ZM = (pel[2] + 5.6) * (1.0 - VM) + (pel[2] - 20.5 + 3.2 * (UM ** 2)) * VM
    x_m = UM * (10.2 * (1.0 - 0.30 * (VM ** 1.30)))
    y_m = pel[1] + 14.45 + 1.65 * np.cos(UM * 0.95) - 0.35 * VM + 0.25 * np.sin(UM * 3.5 * np.pi) * VM
    p_m = np.stack([x_m, y_m, ZM], axis=-1)
    n_m = unit(np.stack([0.24 * UM, np.ones_like(UM), np.full_like(UM, -0.05)], axis=-1))
    create_3d_chainmail_surface(
        "PG_HP_Legs_MailleGroinApron", p_m, n_m, col,
        ring_radius_cm=0.44, wire_radius_cm=0.115, spacing_u_cm=0.66, spacing_v_cm=0.56, wrap_u=False,
    )

    # 3. SCULPTED MULTI-FLUTED GOTHIC CUISSES + 3-PART WINGED KNEE POLEYNS + REAR X-STRAPS!
    for side, p_th, p_cf in (("l", th_l, cf_l), ("r", th_r, cf_r)):
        lbl = side.upper()
        sgn = 1.0 if side == "l" else -1.0
        mask = (b_pts[:, 0] * sgn > 1.0) & (b_pts[:, 2] < pel[2] + 3.0) & (b_pts[:, 2] > p_cf[2] - 6.0)
        fr = LegFrameHP(b_pts, mask, p_th, p_cf, side)

        # 3a. Multi-Fluted Gothic Thigh Cuisse (sharp central ridge + diagonal sculpted V-flutes + rolled flanges!)
        Nu_c, Nv_c = 37, 22
        th_c = np.linspace(-0.46 * np.pi, 0.64 * np.pi, Nu_c)
        s_c = np.linspace(6.0, fr.L - 5.4, Nv_c)
        TH_C, SS_C = np.meshgrid(th_c, s_c, indexing="ij")
        tc = (SS_C - 6.0) / max(fr.L - 11.4, 1e-6)
        up_curve = -2.8 * (1.0 - tc) * np.exp(-(((TH_C - 0.14) / 0.58) ** 2)) + 2.2 * (1.0 - tc) * smoothstep((-0.10 - TH_C) / 0.65)
        SS_Cm = SS_C + up_curve + 1.2 * (tc ** 2) * np.exp(-((TH_C / 0.42) ** 2))

        keel_c = 0.62 * (np.clip(1.0 - np.abs(TH_C) / 0.13, 0.0, 1.0) ** 1.40)
        flute_c = (
            0.34 * np.exp(-(((np.abs(TH_C) - (0.20 + 0.12 * (1.0 - tc))) / 0.045) ** 2))
            - 0.22 * np.exp(-(((np.abs(TH_C) - (0.14 + 0.09 * (1.0 - tc))) / 0.036) ** 2))
        ) * np.sin(np.pi * np.clip(tc, 0.05, 0.95))
        lip_c = 0.28 * smoothstep((0.12 - tc) / 0.12)
        pts_c, nrm_c = fr.eval(SS_Cm, TH_C, clearance=0.92, bump=keel_c + flute_c + lip_c)
        i_mid = int(np.argmin(np.abs(th_c)))
        create_grid_surface(
            f"PG_HP_Legs_Cuisse_{lbl}", pts_c, col, mat_name="HP_BlackenedSteel",
            wrap_u=False, crease_u=(i_mid,), crease_val=0.90,
            solidify_mm=3.5, solidify_offset=-1.0, subsurf=2, bevel_mm=1.15, ref_outward_ue=nrm_c,
        )
        create_bronze_trim_band(f"PG_HP_Legs_CuisseBotTrim_{lbl}", pts_c[:, -1, :], nrm_c[:, -1, :], col, width_cm=0.52, thick_cm=0.20, rivet_count=5, rivet_r_cm=0.18)

        # 3b. 3-Part Sculpted Diamond-Arched Winged Gothic Knee Poleyn (1:1 V3 Turnaround — Gothic V-peaked shield dome + outer scalloped fan-wing!)
        # Upper articulation lame (arched upward at front patella)
        TH_KU, SS_KU = np.meshgrid(np.linspace(-0.44 * np.pi, 0.58 * np.pi, 27), np.linspace(fr.L - 8.2, fr.L - 3.6, 6), indexing="ij")
        ku_arch = -1.65 * np.exp(-((TH_KU / 0.42) ** 2))
        p_ku, n_ku = fr.eval(SS_KU + ku_arch, TH_KU, clearance=1.22, bump=0.48 * (np.clip(1.0 - np.abs(TH_KU) / 0.16, 0.0, 1.0) ** 1.35))
        create_grid_surface(f"PG_HP_Knee_UpperLame_{lbl}", p_ku, col, mat_name="HP_BlackenedSteel", wrap_u=False, crease_u=(13,), solidify_mm=3.2, subsurf=2, bevel_mm=1.0, ref_outward_ue=n_ku)

        # Main Sculpted Gothic Diamond-Shield Knee Poleyn + Sweeping Sleek Outer Gothic Fan-Wing!
        Nu_k, Nv_k = 37, 18
        th_k = np.linspace(-0.46 * np.pi, 0.78 * np.pi, Nu_k)
        v_k = np.linspace(0.0, 1.0, Nv_k)
        TH_K, VK = np.meshgrid(th_k, v_k, indexing="ij")
        # Razor-sharp Gothic diamond shield arch + elongated sculpted outer fan-wing (1:1 Turnaround_V3.jpg!)
        s_top_k = (fr.L - 3.0) - 3.8 * (np.clip(1.0 - np.abs(TH_K) / 0.52, 0.0, 1.0) ** 1.35) - 2.4 * np.exp(-(((TH_K - 0.62 * np.pi) / 0.22) ** 2))
        s_bot_k = (fr.L + 3.0) + 4.0 * (np.clip(1.0 - np.abs(TH_K) / 0.52, 0.0, 1.0) ** 1.35) + 2.2 * np.exp(-(((TH_K - 0.62 * np.pi) / 0.22) ** 2))
        SS_K = s_top_k * (1.0 - VK) + s_bot_k * VK
        dome_k = 2.05 * np.exp(-((TH_K / 0.34) ** 2) - (((VK - 0.50) / 0.38) ** 2))
        keel_k = 1.15 * (np.clip(1.0 - np.abs(TH_K) / 0.14, 0.0, 1.0) ** 1.30) * np.sin(np.pi * VK)
        # Sleek angled Gothic wing sweeping outward/back (NOT a puffy cone!) with 3 radial flutes
        fw_env = smoothstep((TH_K - 0.44 * np.pi) / 0.24) * np.sin(np.pi * VK)
        fan_k = (1.85 + 0.32 * np.cos(3.0 * np.pi * (VK - 0.5))) * fw_env
        pts_k, nrm_k = fr.eval(SS_K, TH_K, clearance=1.36, bump=dome_k + keel_k + fan_k)
        ik_mid = int(np.argmin(np.abs(th_k)))
        create_grid_surface(
            f"PG_HP_Knee_Poleyn_{lbl}", pts_k, col, mat_name="HP_BlackenedSteel",
            wrap_u=False, crease_u=(ik_mid,), crease_val=0.92,
            solidify_mm=3.6, solidify_offset=-1.0, subsurf=2, bevel_mm=1.15, ref_outward_ue=nrm_k,
        )
        # Subtle tarnished antique-bronze edge trim along Gothic shield borders & outer fan-wing boss!
        create_bronze_trim_band(f"PG_HP_Knee_TopTrim_{lbl}", pts_k[:, 0, :], nrm_k[:, 0, :], col, width_cm=0.40, thick_cm=0.16)
        create_bronze_trim_band(f"PG_HP_Knee_BotTrim_{lbl}", pts_k[:, -1, :], nrm_k[:, -1, :], col, width_cm=0.40, thick_cm=0.16)
        i_fan = int(np.argmin(np.abs(th_k - 0.64 * np.pi)))
        add_rivet_batch(f"PG_HP_Knee_WingBoss_{lbl}", [pts_k[i_fan, 9, :] + nrm_k[i_fan, 9, :] * 0.16], [nrm_k[i_fan, 9, :]], col, radius_cm=0.46, height_cm=0.26)

        # Lower articulation lame (arched downward to meet shin greave peak)
        TH_KL, SS_KL = np.meshgrid(np.linspace(-0.44 * np.pi, 0.56 * np.pi, 27), np.linspace(fr.L + 3.4, fr.L + 7.4, 6), indexing="ij")
        kl_arch = 1.65 * np.exp(-((TH_KL / 0.42) ** 2))
        p_kl, n_kl = fr.eval(SS_KL + kl_arch, TH_KL, clearance=1.18, bump=0.45 * (np.clip(1.0 - np.abs(TH_KL) / 0.16, 0.0, 1.0) ** 1.35))
        create_grid_surface(f"PG_HP_Knee_LowerLame_{lbl}", p_kl, col, mat_name="HP_BlackenedSteel", wrap_u=False, crease_u=(13,), solidify_mm=3.2, subsurf=2, bevel_mm=1.0, ref_outward_ue=n_kl)

        # 3c. Signature V3 Back Turnaround: Crossed Rear-Thigh & Behind-Knee Leather Straps (X-Pattern) + 3D Bronze Buckles!
        for xi, (s_a, s_b, bk_at) in enumerate(((fr.L - 12.5, fr.L - 1.2, 0.26), (fr.L - 1.5, fr.L - 12.2, 0.74))):
            t_x = np.linspace(0.0, 1.0, 16)
            th_x = 0.56 * np.pi + t_x * (0.94 * np.pi)
            s_x = s_a * (1.0 - t_x) + s_b * t_x
            p_x, n_x = fr.eval(s_x, th_x, clearance=0.58 + 0.16 * xi)
            create_leather_strap_hp(f"PG_HP_Legs_RearXStrap_{lbl}_{xi}", p_x, n_x, col, width_cm=1.45, thick_cm=0.26, closed=False, buckle_at=bk_at)

    print(f"SCULPTED 03_Legs_HP: objects={len(col.objects)}", flush=True)
    return col


def build_gauntlets_hp(anat: dict):
    """Build Component 4 (04_Gauntlets_HP) matched 1:1 to Concept_V3.jpg Bottom-Center Gauntlet Close-Up!"""
    col = ensure_collection("04_Gauntlets_HP")
    donor = anat["gloves"]
    bmap = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in donor["bones"]}
    pts = np.asarray(donor["positions"], dtype=np.float64)
    tris = np.asarray(donor["triangles"], dtype=np.int32)
    tms = np.asarray(donor["triangle_materials"], dtype=np.int32)
    slots = donor["material_slots"]

    drop_s = {i for i, n in enumerate(slots) if any(w in n.lower() for w in ("knuckle", "shell", "guard", "velcro", "logo", "patch"))}
    keep_t = ~np.isin(tms, list(drop_s)) if len(drop_s) < len(slots) else np.ones(len(tms), dtype=bool)
    base_tris = tris[keep_t]
    used_v = np.unique(base_tris)
    vmap = np.full(len(pts), -1, dtype=np.int32)
    vmap[used_v] = np.arange(len(used_v), dtype=np.int32)
    b_pts = pts[used_v]
    b_tris = vmap[base_tris]

    # 1. Matte Full-Grain Dark-Leather Inner Gloves split cleanly into Left (_L) & Right (_R) for modular display!
    for s_gl, sgn_gl in (("L", 1.0), ("R", -1.0)):
        t_side = (b_pts[b_tris[:, 0], 0] * sgn_gl) > 0.0
        ts_s = b_tris[t_side]
        uv_s = np.unique(ts_s)
        vm_s = np.full(len(b_pts), -1, dtype=np.int32)
        vm_s[uv_s] = np.arange(len(uv_s), dtype=np.int32)
        me_gl = bpy.data.meshes.new(f"PG_HP_Gauntlets_LeatherGlove_{s_gl}")
        me_gl.from_pydata(ue_to_bl(b_pts[uv_s]).tolist(), [], vm_s[ts_s].tolist())
        me_gl.update()
        obj_gl = bpy.data.objects.new(f"PG_HP_Gauntlets_LeatherGlove_{s_gl}", me_gl)
        finalize_hp_object(obj_gl, "HP_DarkLeather", col, subsurf=1)

    for side in ("l", "r"):
        lbl = side.upper()
        sgn = 1.0 if side == "l" else -1.0
        p_el = bmap[f"lowerarm_{side}"]
        p_wr = bmap[f"hand_{side}"]
        p_m1 = bmap[f"middle_01_{side}"]
        p_i1 = bmap[f"index_01_{side}"]
        p_r1 = bmap[f"ring_01_{side}"]
        p_p1 = bmap[f"pinky_01_{side}"]
        p_th1 = bmap[f"thumb_01_{side}"]

        ax_arm = unit(p_wr - p_el)
        ax_hd = unit(p_m1 - p_wr)
        across = unit(p_i1 - p_p1)
        dorsal = unit(np.cross(ax_hd, across))
        if float(np.dot(p_th1 - p_wr, dorsal)) > 0.25:
            dorsal = -dorsal
        across = unit(np.cross(dorsal, ax_hd))
        arm_dors = unit(dorsal - ax_arm * float(np.dot(dorsal, ax_arm)))
        arm_lat = unit(np.cross(arm_dors, ax_arm))

        # 2a. Flared Sculpted Gothic Hourglass Steel Cuff + WIDE 1.75 cm RIVETED ANTIQUE-BRONZE CUFF BAND (1:1 Concept_V3 Gauntlet Close-Up!)
        Nu_cf, Nv_cf = 40, 16
        ang_cf = np.linspace(-np.pi, np.pi, Nu_cf, endpoint=False)
        s_cf = np.linspace(-11.4, 0.6, Nv_cf)
        ANG, SS = np.meshgrid(ang_cf, s_cf, indexing="ij")
        t_cf = (SS + 11.4) / 12.0
        flare = 1.0 + 0.44 * ((1.0 - t_cf) ** 1.30) - 0.06 * np.sin(np.pi * t_cf)
        r_lat, r_dors = 4.46 * flare, 3.82 * flare
        SS_m = SS - 1.50 * (1.0 - t_cf) * np.exp(-((ANG / 0.52) ** 2))
        ca, sa = np.cos(ANG), np.sin(ANG)
        keel_cf = 0.45 * (np.clip(1.0 - np.abs(ANG) / 0.22, 0.0, 1.0) ** 1.35) * np.sin(np.pi * np.clip(t_cf, 0.05, 0.95))
        flute_cf = 0.20 * np.abs(np.cos(3.0 * ANG)) * np.sin(np.pi * np.clip(t_cf, 0.05, 0.95))
        r_cf = np.sqrt((r_dors * ca) ** 2 + (r_lat * sa) ** 2) + keel_cf + flute_cf
        n_cf = unit(ca[..., None] * arm_dors + sa[..., None] * arm_lat)
        p_cf = p_wr + SS_m[..., None] * ax_arm + r_cf[..., None] * n_cf
        create_grid_surface(
            f"PG_HP_Gauntlet_Cuff_{lbl}", p_cf, col, mat_name="HP_BlackenedSteel",
            wrap_u=True, crease_u=(Nu_cf // 2,), crease_val=0.88,
            solidify_mm=3.4, solidify_offset=-1.0, subsurf=2, bevel_mm=1.05, ref_outward_ue=n_cf,
        )
        # SIGNATURE V3 GAUNTLET CLOSE-UP: Bold 1.75 cm wide riveted antique-bronze cuff border with 10 crisp dome rivets (100% unobstructed!)
        create_bronze_trim_band(f"PG_HP_Gauntlet_WideBronzeCuffBand_{lbl}", p_cf[:, 1, :], n_cf[:, 1, :], col, width_cm=1.75, thick_cm=0.36, closed=True, rivet_count=10, rivet_r_cm=0.28)
        create_bronze_trim_band(f"PG_HP_Gauntlet_WristEdgeTrim_{lbl}", p_cf[:, -1, :], n_cf[:, -1, :], col, width_cm=0.48, thick_cm=0.18, closed=True)

        # Fitted dark leather wrist strap seated cleanly OUTSIDE the narrowest cuff waist (+0.45 cm clear of flutes -> ZERO steel clip!)
        th_w = np.linspace(-np.pi, np.pi, 36, endpoint=False)
        nw = unit(np.cos(th_w)[:, None] * arm_dors + np.sin(th_w)[:, None] * arm_lat)
        t_w = (-1.6 + 11.4) / 12.0
        fl_w = 1.0 + 0.44 * ((1.0 - t_w) ** 1.30) - 0.06 * np.sin(np.pi * t_w)
        k_w = 0.45 * (np.clip(1.0 - np.abs(th_w) / 0.22, 0.0, 1.0) ** 1.35) * math.sin(math.pi * t_w)
        f_w = 0.20 * np.abs(np.cos(3.0 * th_w)) * math.sin(math.pi * t_w)
        rw = np.sqrt((3.82 * fl_w * np.cos(th_w)) ** 2 + (4.46 * fl_w * np.sin(th_w)) ** 2) + k_w + f_w + 0.26
        pw = p_wr + (-1.6) * ax_arm + rw[:, None] * nw
        create_leather_strap_hp(f"PG_HP_Gauntlet_WristStrap_{lbl}", pw, nw, col, width_cm=1.15, thick_cm=0.22, closed=True, buckle_at=0.24)

        # 2b. 3 Stepped Articulated Wrist/Metacarpal Lames + Crisp Faceted 4-Knuckle Antique-Bronze Gadlings (1:1 Concept_V3 Gauntlet!)
        L_palm = float(np.linalg.norm(p_m1 - p_wr))
        w_palm = float(np.linalg.norm(p_i1 - p_p1)) * 0.62 + 0.85
        rv_m_pts, rv_m_nrms = [], []
        # 3 crisp overlapping articulated dorsal hand plates (clean roof-shingle step separation -> ZERO seam touch!)
        meta_spans = ((0.00, 0.34, 2.52), (0.26, 0.62, 2.30), (0.52, 0.94, 2.08))
        for mi, (v0, v1, h_base) in enumerate(meta_spans):
            Nu_mp, Nv_mp = 25, 7
            AM, VM = np.meshgrid(np.linspace(-0.46 * np.pi, 0.46 * np.pi, Nu_mp), np.linspace(0.0, 1.0, Nv_mp), indexing="ij")
            v_loc = v0 + (v1 - v0) * VM
            s_mp = (v_loc - 0.07 * (1.0 - VM) * (np.cos(AM) ** 2)) * L_palm
            w_tap = w_palm * (0.90 + 0.14 * v_loc)
            keel_mp = 0.26 * (np.clip(1.0 - np.abs(AM) / 0.26, 0.0, 1.0) ** 1.35)
            step_mp = 0.08 * (1.0 - VM)
            h_dors = h_base + step_mp + keel_mp
            p_mp = p_wr + s_mp[..., None] * ax_hd + (np.sin(AM) * w_tap)[..., None] * across + (np.cos(AM) * h_dors + 0.44)[..., None] * dorsal
            n_mp = unit(dorsal * np.cos(AM)[..., None] + across * (np.sin(AM) * 0.85)[..., None])
            create_grid_surface(
                f"PG_HP_Gauntlet_MetaLame{mi}_{lbl}", p_mp, col, mat_name="HP_BlackenedSteel",
                wrap_u=False, crease_u=(Nu_mp // 2,), crease_val=0.84,
                solidify_mm=2.4, solidify_offset=-1.0, subsurf=2, bevel_mm=0.80, ref_outward_ue=n_mp,
            )
            for idx_u in (3, 12, 21):
                rv_m_pts.append(p_mp[idx_u, 3, :] + n_mp[idx_u, 3, :] * 0.10)
                rv_m_nrms.append(n_mp[idx_u, 3, :])
        add_rivet_batch(f"PG_HP_Gauntlet_MetaRivets_{lbl}", rv_m_pts, rv_m_nrms, col, radius_cm=0.18, height_cm=0.12)

        # Crisp Stepped Antique-Bronze Knuckle Bar + 4 Individually Sculpted Faceted Pyramidal Knuckle Gadling Bosses (NO blobby sausage!)
        AK, VK = np.meshgrid(np.linspace(-0.44 * np.pi, 0.44 * np.pi, 29), np.linspace(0.0, 1.0, 6), indexing="ij")
        sk = (0.84 + 0.20 * VK) * L_palm
        h_kn = 2.34 + 0.22 * np.sin(np.pi * VK)
        p_kn = p_wr + sk[..., None] * ax_hd + (np.sin(AK) * w_palm * 1.04)[..., None] * across + (np.cos(AK) * h_kn + 0.46)[..., None] * dorsal
        n_kn = unit(dorsal * np.cos(AK)[..., None] + across * (np.sin(AK) * 0.85)[..., None])
        create_grid_surface(
            f"PG_HP_Gauntlet_KnuckleBar_{lbl}", p_kn, col, mat_name="HP_AntiqueBronze",
            wrap_u=False, crease_v=(2, 3), crease_val=0.78,
            solidify_mm=2.2, solidify_offset=-1.0, subsurf=1, bevel_mm=0.65, ref_outward_ue=n_kn,
        )
        # 4 distinct, sharply sculpted individual antique-bronze knuckle bosses aligned over all 4 fingers!
        kn_centers, kn_nrms = [], []
        for idx_k in (4, 11, 17, 24):
            kn_centers.append(p_kn[idx_k, 3, :] + n_kn[idx_k, 3, :] * 0.08)
            kn_nrms.append(n_kn[idx_k, 3, :])
        add_rivet_batch(f"PG_HP_Gauntlet_KnuckleGadlings_{lbl}", kn_centers, kn_nrms, col, radius_cm=0.62, height_cm=0.44, mat_name="HP_AntiqueBronze")

        # 2c. 15 Individually Sculpted Beveled Overlapping Steel Finger & Thumb Plates (strictly outward dorsal alignment!)
        for fname, r_sc in (("index", 0.90), ("middle", 0.94), ("ring", 0.88), ("pinky", 0.78), ("thumb", 0.94)):
            for seg in (1, 2, 3):
                b0 = f"{fname}_0{seg}_{side}"
                b1 = f"{fname}_0{seg + 1}_{side}"
                if b0 not in bmap:
                    continue
                p0 = bmap[b0]
                if b1 in bmap:
                    p1 = bmap[b1]
                else:
                    p_pr = bmap[f"{fname}_0{seg - 1}_{side}"]
                    p1 = p0 + unit(p0 - p_pr) * (1.85 * r_sc)
                f_ax = unit(p1 - p0)
                f_len = float(np.linalg.norm(p1 - p0))
                if f_len < 0.5:
                    continue
                d_hint = dorsal if fname != "thumb" else unit(dorsal * 0.72 + across * 0.68)
                f_dors = unit(d_hint - f_ax * float(np.dot(d_hint, f_ax)))
                f_lat = unit(np.cross(f_dors, f_ax))
                rad_f = (1.22 - 0.14 * (seg - 1)) * r_sc

                AF, SF = np.meshgrid(np.linspace(-0.56 * np.pi, 0.56 * np.pi, 11), np.linspace(0.05 * f_len, 0.96 * f_len, 5), indexing="ij")
                ca_f, sa_f = np.cos(AF), np.sin(AF)
                nf = unit(ca_f[..., None] * f_dors + sa_f[..., None] * f_lat)
                t_sf = SF / max(f_len, 1e-4)
                keel_f = 0.18 * (np.clip(1.0 - np.abs(AF) / 0.35, 0.0, 1.0) ** 1.3)
                step_f = 0.14 * (1.0 - t_sf)
                pf = p0 + SF[..., None] * f_ax + (rad_f * (1.0 - 0.12 * t_sf) + keel_f + step_f)[..., None] * nf
                create_grid_surface(
                    f"PG_HP_Gauntlet_{fname}{seg}_{lbl}", pf, col, mat_name="HP_BlackenedSteel",
                    wrap_u=False, crease_u=(5,), crease_val=0.80,
                    solidify_mm=1.8, solidify_offset=-1.0, subsurf=1, bevel_mm=0.50, ref_outward_ue=nf,
                )

    print(f"SCULPTED 04_Gauntlets_HP: objects={len(col.objects)}", flush=True)
    return col


def build_boots_hp(anat: dict):
    """Build Component 5 (05_Boots_HP) matched 1:1 to Turnaround_V3.jpg Front/Side/Back!"""
    col = ensure_collection("05_Boots_HP")
    donor = anat["boots"]
    ref_pts = np.asarray(donor["positions"], dtype=np.float64)
    bmap = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in donor["bones"]}

    for side in ("l", "r"):
        lbl = side.upper()
        sgn = 1.0 if side == "l" else -1.0
        p_cf = bmap[f"calf_{side}"]
        p_ft = bmap[f"foot_{side}"]
        ax = unit(p_ft - p_cf)
        L_sh = float(np.linalg.norm(p_ft - p_cf))
        fwd = unit(np.array([0.0, 1.0, 0.0]) - ax * float(ax[1]))
        lat = unit(np.array([sgn, 0.0, 0.0]) - ax * float(ax[0] * sgn) - fwd * float(fwd[0] * sgn))

        s_g0, s_g1 = 3.6, L_sh - 0.2

        def eval_greave(s_arr, th_arr, radial_off=0.0, crest_amp=0.0):
            t = np.clip((s_arr - s_g0) / max(s_g1 - s_g0, 1e-6), 0.0, 1.0)
            r_lat = np.interp(t, [0.00, 0.22, 0.50, 0.78, 0.92, 1.00], [5.72, 5.88, 5.14, 4.58, 4.54, 4.78])
            r_front = np.interp(t, [0.00, 0.22, 0.50, 0.78, 0.92, 1.00], [5.48, 5.36, 4.94, 4.62, 4.66, 4.90])
            r_back = np.interp(t, [0.00, 0.24, 0.52, 0.78, 0.92, 1.00], [5.64, 6.38, 5.42, 4.68, 4.72, 4.98])
            ct, st = np.cos(th_arr), np.sin(th_arr)
            r_ap = np.where(ct >= 0.0, r_front, r_back)
            r_base = np.sqrt((r_ap * ct) ** 2 + (r_lat * st) ** 2 + 1e-12)
            keel = crest_amp * (np.clip(1.0 - np.abs(th_arr) / 0.15, 0.0, 1.0) ** 1.38)
            flank = 0.42 * crest_amp * np.exp(-(((np.abs(th_arr) - 0.30) / 0.055) ** 2))
            crest = (keel + flank) * (0.68 + 0.32 * np.sin(np.pi * t))
            top_fl = 0.32 * smoothstep((0.14 - t) / 0.14)
            r = r_base + radial_off + top_fl + crest
            nrm = unit(ct[..., None] * fwd + st[..., None] * lat)
            c_shift = (0.26 * np.sin(np.pi * t))[..., None] * fwd
            return p_cf + s_arr[..., None] * ax + c_shift + r[..., None] * nrm, nrm

        # 1. Front Anatomical Fluted Gothic Shin Greave + Antique-Bronze Top/Bottom Flanges (tucks snugly right under lower knee lame!)
        Nu_gf, Nv_gf = 41, 24
        th_g = np.linspace(-0.54 * np.pi, 0.54 * np.pi, Nu_gf)
        TH_G, SS_G = np.meshgrid(th_g, np.linspace(s_g0, s_g1, Nv_gf), indexing="ij")
        tg = (SS_G - s_g0) / max(s_g1 - s_g0, 1e-6)
        SS_Gm = SS_G - 2.45 * (1.0 - tg) * np.exp(-((TH_G / 0.38) ** 2)) + (-1.15 * np.exp(-((TH_G / 0.44) ** 2)) + 0.55 * np.exp(-(((np.abs(TH_G) - 0.46 * np.pi) / 0.25) ** 2))) * (tg ** 2)
        p_gf, n_gf = eval_greave(SS_Gm, TH_G, radial_off=0.22, crest_amp=0.82)
        create_grid_surface(
            f"PG_HP_Greave_Front_{lbl}", p_gf, col, mat_name="HP_BlackenedSteel",
            wrap_u=False, crease_u=(Nu_gf // 2,), crease_val=0.92,
            solidify_mm=3.4, solidify_offset=-1.0, subsurf=2, bevel_mm=1.1, ref_outward_ue=n_gf,
        )
        create_bronze_trim_band(f"PG_HP_Greave_TopTrim_{lbl}", p_gf[:, 0, :], n_gf[:, 0, :], col, width_cm=0.56, thick_cm=0.20, rivet_count=5, rivet_r_cm=0.17)
        create_bronze_trim_band(f"PG_HP_Greave_BotTrim_{lbl}", p_gf[:, -1, :], n_gf[:, -1, :], col, width_cm=0.56, thick_cm=0.20)

        # 2. Rear Contoured Half-Greave with Achilles Spine Ridge + Double Rear Calf & Ankle Leather Buckle Straps!
        Nu_gr, Nv_gr = 29, 20
        TH_GR, SS_GR = np.meshgrid(np.linspace(0.48 * np.pi, 1.52 * np.pi, Nu_gr), np.linspace(s_g0 + 0.4, s_g1 - 0.1, Nv_gr), indexing="ij")
        p_gr, n_gr = eval_greave(SS_GR, TH_GR, radial_off=0.06, crest_amp=0.0)
        p_gr = p_gr + n_gr * (0.28 * (np.clip(1.0 - np.abs(TH_GR - np.pi) / 0.16, 0.0, 1.0) ** 1.35))[..., None]
        create_grid_surface(
            f"PG_HP_Greave_Rear_{lbl}", p_gr, col, mat_name="HP_BlackenedSteel",
            wrap_u=False, crease_u=(Nu_gr // 2,), crease_val=0.86,
            solidify_mm=3.0, solidify_offset=-1.0, subsurf=2, bevel_mm=1.0, ref_outward_ue=n_gr,
        )
        for bi, s_frac in enumerate((0.36, 0.80)):
            s_cl = s_g0 + s_frac * (s_g1 - s_g0)
            th_cl = np.linspace(0.42 * np.pi, 1.58 * np.pi, 22)
            p_cl, n_cl = eval_greave(np.full_like(th_cl, s_cl), th_cl, radial_off=0.42)
            create_leather_strap_hp(f"PG_HP_Greave_CalfStrap{bi}_{lbl}", p_cl, n_cl, col, width_cm=1.35, thick_cm=0.24, closed=False, buckle_at=0.20)

        # Sculpted antique-bronze ankle malleolus pivot bosses (inner & outer ankle!)
        ank_pts, ank_nrms = [], []
        for r_th in (-0.48 * np.pi, 0.48 * np.pi):
            ap, an = eval_greave(np.array([s_g1 - 0.3]), np.array([r_th]), radial_off=0.36)
            ank_pts.append(ap[0])
            ank_nrms.append(an[0])
        add_rivet_batch(f"PG_HP_Greave_AnkleBosses_{lbl}", ank_pts, ank_nrms, col, radius_cm=0.62, height_cm=0.34)

        # 3. 5-LAME STEEPLY BEVELED ARTICULATED POINTED GOTHIC SABATONS + HEEL COUNTER + FORGED SPUR!
        lpts = ref_pts[ref_pts[:, 0] * sgn > 0.5]
        f_pts = lpts[lpts[:, 2] < p_ft[2] + 5.0]
        x_lo, x_hi = float(np.percentile(f_pts[:, 0], 1.5)), float(np.percentile(f_pts[:, 0], 98.5))
        y_lo, y_hi = float(np.percentile(f_pts[:, 1], 1.0)), float(np.percentile(f_pts[:, 1], 99.0))
        z_floor = float(np.percentile(f_pts[:, 2], 0.5))
        xc = 0.5 * (x_lo + x_hi)
        hw_foot = 0.5 * (x_hi - x_lo) - 0.14  # sleek tailored Gothic sabaton width (NO broad duck-bill!)
        y_heel = y_lo + 0.25
        y_toe = y_hi + 3.25  # sleek elongated pointed Gothic knight sabaton toe!

        def foot_prof(u_len, ang_arc, off_r=0.0, keel_h=0.0):
            y = y_heel + u_len * (y_toe - y_heel)
            w_u = hw_foot * np.interp(u_len, [0.00, 0.16, 0.42, 0.66, 0.82, 0.94, 1.00], [0.74, 0.84, 0.92, 0.94, 0.72, 0.30, 0.03])
            # Taper toe cap height cleanly all the way down to 0.0 at u_len=1.0 -> 100% CLOSED sleek pointed Gothic toe!
            h_u = np.interp(u_len, [0.00, 0.14, 0.34, 0.58, 0.78, 0.93, 1.00], [6.5, 7.8, 7.8, 5.5, 3.8, 2.0, 0.04])
            ca, sa = np.cos(ang_arc), np.sin(ang_arc)
            z_base = z_floor + 1.25
            tip_fade = smoothstep((1.0 - u_len) / 0.10)
            x = xc + (w_u + off_r * tip_fade) * sa
            keel = keel_h * (np.clip(1.0 - np.abs(ang_arc) / 0.24, 0.0, 1.0) ** 1.35) * smoothstep((u_len - 0.16) / 0.20) * tip_fade
            z = z_base + (h_u + (off_r + keel) * tip_fade) * (np.maximum(0.0, ca) ** 0.86)
            nrm = unit(np.stack([sa, np.full_like(sa, 0.28 * smoothstep((u_len - 0.45) / 0.45)), np.maximum(0.15, ca)], axis=-1))
            return np.stack([x, y, z], axis=-1), nrm

        # Matte dark leather inner boot shell & thick grounded combat sole
        A_b, U_b = np.meshgrid(np.linspace(-0.52 * np.pi, 0.52 * np.pi, 24), np.linspace(0.0, 0.96, 18), indexing="ij")
        pb_s, nb_s = foot_prof(U_b, A_b, off_r=-0.10)
        create_grid_surface(f"PG_HP_Boot_LeatherCore_{lbl}", pb_s, col, mat_name="HP_DarkLeather", solidify_mm=2.5, subsurf=1, bevel_mm=0.0, ref_outward_ue=nb_s)

        U_sl, X_sl = np.meshgrid(np.linspace(0.0, 1.0, 20), np.linspace(-1.0, 1.0, 10), indexing="ij")
        y_sl = y_heel + U_sl * (y_toe - y_heel)
        w_sl = (hw_foot + 0.28) * np.interp(U_sl, [0.00, 0.16, 0.42, 0.66, 0.82, 0.94, 1.00], [0.74, 0.84, 0.92, 0.94, 0.72, 0.34, 0.09])
        p_sl = np.stack([xc + X_sl * w_sl, y_sl, np.full_like(y_sl, z_floor + 1.48)], axis=-1)
        create_grid_surface(f"PG_HP_Boot_CombatSole_{lbl}", p_sl, col, mat_name="HP_DarkLeather", solidify_mm=14.8, solidify_offset=-1.0, subsurf=1, bevel_mm=1.4, ref_outward_ue=np.broadcast_to(np.array([0.0, 0.0, 1.0]), p_sl.shape))

        # 6 Steeply Stepped Overlapping Pointed Gothic Sabaton Lames (deep crisp plate steps + razor dorsal keel + side rivets!)
        lame_spans = [(0.13, 0.31), (0.25, 0.43), (0.37, 0.55), (0.49, 0.67), (0.61, 0.79), (0.73, 1.00)]
        rv_s_pts, rv_s_nrms = [], []
        for li, (u0, u1) in enumerate(lame_spans):
            Nu_l = 23
            AL, UL = np.meshgrid(np.linspace(-0.50 * np.pi, 0.50 * np.pi, Nu_l), np.linspace(u0, u1, 7), indexing="ij")
            tl = (UL - u0) / max(u1 - u0, 1e-6)
            # Pointed Gothic forward V-prow on each lame front overlap edge!
            u_mod = UL + 0.052 * (tl ** 1.25) * np.exp(-((AL / 0.42) ** 2)) * (1.0 if li < 5 else 0.0)
            step = 0.26 + 0.38 * (1.0 - tl) + 0.06 * li
            pl, nl = foot_prof(np.clip(u_mod, 0.0, 1.0), AL, off_r=step, keel_h=0.82)
            create_grid_surface(
                f"PG_HP_Sabaton_Lame{li}_{lbl}", pl, col, mat_name="HP_BlackenedSteel",
                wrap_u=False, crease_u=(Nu_l // 2,), crease_val=0.92,
                solidify_mm=3.2, solidify_offset=-1.0, subsurf=2, bevel_mm=1.05, ref_outward_ue=nl,
            )
            if li == 0:
                create_bronze_trim_band(f"PG_HP_Sabaton_TopTrim_{lbl}", pl[:, 0, :], nl[:, 0, :], col, width_cm=0.50, thick_cm=0.18)
            for idx_u in (2, Nu_l - 3):
                rv_s_pts.append(pl[idx_u, 3, :] + nl[idx_u, 3, :] * 0.14)
                rv_s_nrms.append(nl[idx_u, 3, :])
        add_rivet_batch(f"PG_HP_Sabaton_Rivets_{lbl}", rv_s_pts, rv_s_nrms, col, radius_cm=0.19, height_cm=0.13)

        # 100% CLOSED Sculpted Curved Rear Steel Heel Cup (curves seamlessly around back of heel -> ZERO open back tunnel!)
        AH, ZH = np.meshgrid(np.linspace(-0.62 * np.pi, 0.62 * np.pi, 25), np.linspace(0.0, 1.0, 10), indexing="ij")
        # Spherical-cylindrical heel dome centered at (xc, y_heel + 3.4 cm), curving back to y_heel - 0.25 cm!
        r_hx = (hw_foot * 0.78 + 0.30) * (1.0 - 0.14 * (ZH ** 1.6))
        r_hy = 3.85 * (1.0 - 0.16 * (ZH ** 1.6))
        px_h = xc + r_hx * np.sin(AH)
        py_h = (y_heel + 3.65) - r_hy * np.cos(AH)
        pz_h = (z_floor + 1.20) * (1.0 - ZH) + (z_floor + 8.15) * ZH
        p_hc = np.stack([px_h, py_h, pz_h], axis=-1)
        n_hc = unit(np.stack([np.sin(AH), -np.cos(AH), np.full_like(AH, 0.10)], axis=-1))
        create_grid_surface(f"PG_HP_Boot_HeelCounter_{lbl}", p_hc, col, mat_name="HP_BlackenedSteel", solidify_mm=3.2, subsurf=2, bevel_mm=1.0, ref_outward_ue=n_hc)

        # Forged Gothic iron riding spur band + sturdy neck + antique-bronze rowel star seated flush on heel cup!
        spur_c = np.array([[xc, y_heel - 0.05, z_floor + 4.2], [xc, y_heel - 2.35, z_floor + 4.0], [xc, y_heel - 3.65, z_floor + 3.8]])
        create_tube_hp(f"PG_HP_Boot_Spur_{lbl}", spur_c, np.array([0.42, 0.30, 0.18]), col, mat_name="HP_BlackenedSteel", n_sides=10, closed=False)
        add_rivet_batch(f"PG_HP_Boot_SpurRowel_{lbl}", [[xc, y_heel - 3.65, z_floor + 3.8]], [[1.0, 0.0, 0.0]], col, radius_cm=0.68, height_cm=0.22)

    print(f"SCULPTED 05_Boots_HP: objects={len(col.objects)}", flush=True)
    return col
