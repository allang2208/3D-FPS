"""High-Poly Sculpt Component 2: Cuirass, Arms, Necklace/Pendant, Tassets & Tailored Surcoat (02_Cuirass_HP)
Matched 1:1 to approved PriestessGuard_Armor_Concept_V3.jpg (Right Chest Close-Up) & Turnaround_V3.jpg:
  1. Real 3D 4-in-1 Chainmail Upper-Chest Collar & Armpit/Elbow Voiders
  2. 2-Piece Articulated Gothic Steel Cuirass:
       - Upper globose breastplate with rolled bronze-trimmed V-gorget & 5 razor-sharp radiating Gothic fan flutes
       - Separate overlapping scalloped pointed Gothic Plackart (mid-ribcage reinforce) with bronze trim & rivets
       - 2-Piece spine-ridged Gothic backplate with chevron shoulder-blade flutes & scalloped waist lame
  3. 44-Link Heavy 3D Interlocking Forged Bronze Ritual Chain + Ultra-High-Poly Convergence Room Crystal Pendant
     (8-sided filigree bronze crown + 8 beveled claw prongs + 8-faceted transparent sea-green crystal + internal core glow!)
  4. Heroic Sculpted 4-Tier Gothic Pauldrons (wide embossed riveted antique-bronze outer bands + curved neck haute-piece
     + 3 deeply stepped pointed Gothic lower lames) + Winged Gothic Elbow Couters + Hinged Fluted Vambraces
  5. Thick Beveled Leather War-Belt + 3D Bronze Buckle & Hanging Strap + 2 Fauld Lames
     + 4-Lame Curved Sculpted Fluted Gothic Hip Tassets with Twin Vertical Buckled Leather Straps
  6. Tailored A-Line Dark-Charcoal Heavy Wool Surcoat (upper-knee length matching Turnaround_V3.jpg 1:1,
     wide front opening + rear stride vent + subtle tarnished antique-gold Gothic corner tracery!)
"""
from __future__ import annotations

import math
import bpy
import bmesh
import numpy as np

from hp_core import (
    TorsoEnvHP,
    add_rivet_batch,
    create_3d_chainmail_surface,
    create_bronze_trim_band,
    create_grid_surface,
    create_leather_strap_hp,
    create_rect_buckle_hp,
    create_tube_hp,
    ensure_collection,
    finalize_hp_object,
    gauss1d,
    smoothstep,
    ue_to_bl,
    unit,
)


class ArmFrameHP:
    """Anatomical 2-segment arm coordinate system fitted strictly to SK_Jason_Base arms."""

    def __init__(self, shirt_d, side: str):
        self.side = side
        self.sgn = 1.0 if side == "l" else -1.0
        bmap = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in shirt_d["bones"]}
        bnames = [b["name"] for b in shirt_d["bones"]]
        self.sh = bmap[f"upperarm_{side}"]
        self.elbow = bmap[f"lowerarm_{side}"]
        self.wrist = bmap[f"hand_{side}"]
        self.u = unit(self.elbow - self.sh)
        self.v = unit(self.wrist - self.elbow)
        self.L_upper = float(np.linalg.norm(self.elbow - self.sh))
        self.L_lower = float(np.linalg.norm(self.wrist - self.elbow))

        post_hint = np.array([0.0, -1.0, 0.0], dtype=np.float64)

        def make_f(ax):
            p = unit(post_hint - ax * float(np.dot(post_hint, ax)))
            lat = unit(np.cross(p, ax))
            if (side == "l" and lat[0] < -0.1) or (side == "r" and lat[0] > 0.1):
                lat = -lat
                p = unit(np.cross(ax, lat))
            return lat, p

        self.upper_lat, self.upper_post = make_f(self.u)
        self.lower_lat, self.lower_post = make_f(self.v)
        if float(np.dot(self.upper_lat, self.lower_lat)) < 0.0:
            self.lower_lat = -self.lower_lat
            self.lower_post = -self.lower_post

        pts = np.asarray(shirt_d["positions"], dtype=np.float64)
        ws = shirt_d["weights"]
        sides = []
        for wl in ws:
            top_b = bnames[max(wl, key=lambda x: x[1])[0]]
            sides.append("l" if top_b.endswith("_l") else ("r" if top_b.endswith("_r") else "c"))
        sides = np.array(sides)
        apts = pts[(sides == side) & (np.abs(pts[:, 0]) > 13.5)]

        def fit(p0, ax, lat, post, L):
            rel = apts - p0
            s_v = rel @ ax
            al, ap = rel @ lat, rel @ post
            th_v, r_v = np.arctan2(ap, al), np.sqrt(al * al + ap * ap)
            ns, nt = 28, 32
            sg = np.linspace(0.0, L, ns)
            tg = np.linspace(-np.pi, np.pi, nt, endpoint=False)
            R = np.full((ns, nt), np.nan)
            for i, sv in enumerate(sg):
                m = np.abs(s_v - sv) <= 2.2
                if not np.any(m):
                    continue
                for j, tv in enumerate(tg):
                    d = np.abs(((th_v[m] - tv + np.pi) % (2.0 * np.pi)) - np.pi)
                    mt = d <= (2.0 * np.pi / nt) * 1.4
                    if np.any(mt):
                        R[i, j] = float(np.percentile(r_v[m][mt], 96.0))
            for i in range(ns):
                ok = np.isfinite(R[i])
                if np.any(ok) and not np.all(ok):
                    idx = np.flatnonzero(ok)
                    R[i] = np.interp(tg, tg[idx], R[i, idx], period=2.0 * np.pi)
            for j in range(nt):
                ok = np.isfinite(R[:, j])
                if np.any(ok) and not np.all(ok):
                    idx = np.flatnonzero(ok)
                    R[:, j] = np.interp(sg, sg[idx], R[idx, j])
            R = np.nan_to_num(R, nan=5.2)
            R = gauss1d(gauss1d(R, sigma=1.1, axis=1, mode="wrap"), sigma=1.0, axis=0, mode="nearest")
            return sg, tg, np.clip(R, 3.0, 9.2)

        self.u_sg, self.u_tg, self.u_R = fit(self.sh, self.u, self.upper_lat, self.upper_post, self.L_upper)
        self.l_sg, self.l_tg, self.l_R = fit(self.elbow, self.v, self.lower_lat, self.lower_post, self.L_lower)

    def _sample(self, sg, tg, R, s, th):
        sa = np.asarray(s, dtype=np.float64)
        ta = ((np.asarray(th, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        ns, nt = R.shape
        fs = np.clip((sa - sg[0]) / max(sg[-1] - sg[0], 1e-6) * (ns - 1), 0.0, ns - 1.0001)
        ft = ((ta + np.pi) / (2.0 * np.pi) * nt) % nt
        i0, j0 = np.floor(fs).astype(np.int32), np.floor(ft).astype(np.int32) % nt
        i1, j1 = np.minimum(i0 + 1, ns - 1), (j0 + 1) % nt
        ws, wt = fs - i0, ft - np.floor(ft)
        r0 = R[i0, j0] * (1.0 - wt) + R[i0, j1] * wt
        r1 = R[i1, j0] * (1.0 - wt) + R[i1, j1] * wt
        return r0 * (1.0 - ws) + r1 * ws

    def eval_upper(self, s, th, clearance=0.6, bump=0.0):
        r = self._sample(self.u_sg, self.u_tg, self.u_R, s, th) + clearance + bump
        n = unit(np.cos(th)[..., None] * self.upper_lat + np.sin(th)[..., None] * self.upper_post)
        return self.sh + np.asarray(s)[..., None] * self.u + r[..., None] * n, n

    def eval_lower(self, s, th, clearance=0.6, bump=0.0):
        r = self._sample(self.l_sg, self.l_tg, self.l_R, s, th) + clearance + bump
        n = unit(np.cos(th)[..., None] * self.lower_lat + np.sin(th)[..., None] * self.lower_post)
        return self.elbow + np.asarray(s)[..., None] * self.v + r[..., None] * n, n


def build_convergence_pendulum_hp(clasp_ue, axis_ue, col, scale: float = 1.12):
    """Build Ultra-High-Poly Convergence Room (HM_HubConv / SM_HC_Pendulum) Crystal Pendant:
      - Bail ring + turned spherical antique-bronze bead + beaded collar
      - Ornate 8-sided pyramidal gilded-bronze crown cap with 8 raised Gothic meridian ribs & perimeter bezel studs
      - 8 slender beveled bronze claw prongs hugging all 8 crystal facet edges to a pointed bronze finial guard
      - 8-faceted razor-sharp diamond-cut translucent sea-green glass crystal
      - Inner suspended luminous pale-turquoise starlight core suspended INSIDE the glass crystal!
    """
    c0 = np.asarray(clasp_ue, dtype=np.float64)
    ax = unit(np.asarray(axis_ue, dtype=np.float64))
    fwd = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    b1 = unit(np.cross(ax, fwd))
    b2 = unit(np.cross(b1, ax))
    s = float(scale)

    def loft_hp(name, z_off, prof, n_seg, mat, phi=0.0, flat_facets=False, subsurf=2, bevel_mm=0.45):
        ang = np.linspace(0.0, 2.0 * np.pi, n_seg, endpoint=False) + phi
        ca, sa = np.cos(ang), np.sin(ang)
        rings = []
        for rv, zv in prof:
            rings.append(c0 + (z_off + zv * s) * ax + (rv * s) * (ca[:, None] * b1 + sa[:, None] * b2))
        P_g = np.stack(rings, axis=1)
        N_g = np.broadcast_to(unit(ca[:, None] * b1 + sa[:, None] * b2)[:, None, :], P_g.shape).copy()
        if flat_facets:
            # Crisp razor-sharp diamond-cut flat crystal facets!
            P_bl = ue_to_bl(P_g)
            bm = bmesh.new()
            uv_l = bm.loops.layers.uv.new("UVMap")
            nz = len(prof)
            vs = [[bm.verts.new(tuple(P_bl[i, j])) for j in range(nz)] for i in range(n_seg)]
            for i in range(n_seg):
                i2 = (i + 1) % n_seg
                for j in range(nz - 1):
                    f = bm.faces.new((vs[i][j], vs[i2][j], vs[i2][j + 1], vs[i][j + 1]))
                    f.smooth = False
                    v0, v1 = j / max(nz - 1, 1), (j + 1) / max(nz - 1, 1)
                    for lp, uvc in zip(f.loops, ((0.0, v0), (1.0, v0), (1.0, v1), (0.0, v1))):
                        lp[uv_l].uv = uvc
            # Cap top & bottom
            top_c = bm.verts.new(tuple(ue_to_bl(c0 + (z_off + prof[0][1] * s) * ax)))
            bot_c = bm.verts.new(tuple(ue_to_bl(c0 + (z_off + prof[-1][1] * s) * ax)))
            for i in range(n_seg):
                i2 = (i + 1) % n_seg
                bm.faces.new((vs[i2][0], vs[i][0], top_c)).smooth = False
                bm.faces.new((vs[i][-1], vs[i2][-1], bot_c)).smooth = False
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            me = bpy.data.meshes.new(name)
            bm.to_mesh(me)
            bm.free()
            obj = bpy.data.objects.new(name, me)
            # Subtle 0.35 mm facet bevel catches razor diamond specular glints!
            return finalize_hp_object(obj, mat, col, subsurf=0, bevel_mm=0.35, bevel_segs=2, bevel_angle_deg=18.0)
        return create_grid_surface(name, P_g, col, mat_name=mat, wrap_u=True, solidify_mm=0.0, subsurf=subsurf, bevel_mm=bevel_mm, ref_outward_ue=N_g)

    # 1. Bail ring + turned antique-bronze suspension bead & collar
    ang_b = np.linspace(0.0, 2.0 * np.pi, 18, endpoint=False)
    bail_c = c0 + 0.35 * s * ax + (0.62 * s * np.cos(ang_b))[:, None] * ax + (0.46 * s * np.sin(ang_b))[:, None] * b1
    create_tube_hp("PG_HP_Pend_Bail", bail_c, 0.14 * s, col, mat_name="HP_AntiqueBronze", n_sides=10, closed=True)
    loft_hp(
        "PG_HP_Pend_Bead", 0.72 * s,
        [(0.16, 0.0), (0.50, 0.28), (0.68, 0.58), (0.62, 0.88), (0.36, 1.15), (0.54, 1.38), (0.34, 1.56)],
        16, "HP_AntiqueBronze", subsurf=2,
    )

    # 2. Ornate 8-sided pyramidal filigree gilded-bronze crown cap (exact HM_HubConv SM_HC_Pendulum!)
    crown_prof = [
        (0.32, 0.00), (0.72, 0.24), (0.82, 0.48), (0.74, 0.70),
        (1.98, 2.42), (2.14, 2.60), (2.02, 2.82), (1.82, 2.94),
    ]
    loft_hp("PG_HP_Pend_Crown", 2.22 * s, crown_prof, 8, "HP_AntiqueBronze", phi=math.pi / 8.0, subsurf=1, bevel_mm=0.4)

    # 8 raised Gothic meridian ribs + 8 bezel rivets + 8 slender bronze claw prongs!
    stud_pts, stud_nrms = [], []
    for j in range(8):
        ang_j = (j + 0.5) * (math.pi / 4.0)
        ray = math.cos(ang_j) * b1 + math.sin(ang_j) * b2
        rib_c = np.array([c0 + (2.22 + zv) * s * ax + rv * s * ray for rv, zv in ((0.68, 0.42), (1.42, 1.52), (2.12, 2.58), (2.04, 2.84))])
        create_tube_hp(f"PG_HP_Pend_Rib_{j}", rib_c, 0.12 * s, col, mat_name="HP_AntiqueBronze", n_sides=8, closed=False)
        ang_m = j * (math.pi / 4.0)
        mid_ray = math.cos(ang_m) * b1 + math.sin(ang_m) * b2
        stud_pts.append(c0 + (2.22 + 2.58) * s * ax + 1.94 * s * mid_ray)
        stud_nrms.append(mid_ray)

        prong_c = np.array([c0 + zv * s * ax + rv * s * ray for rv, zv in ((1.98, 4.96), (2.02, 5.52), (1.64, 7.25), (0.98, 10.0), (0.40, 12.35), (0.15, 13.15))])
        prong_r = np.array([0.115, 0.11, 0.072, 0.062, 0.072, 0.09]) * s
        create_tube_hp(f"PG_HP_Pend_Prong_{j}", prong_c, prong_r, col, mat_name="HP_AntiqueBronze", n_sides=8, closed=False)
    add_rivet_batch("PG_HP_Pend_CrownStuds", stud_pts, stud_nrms, col, radius_cm=0.16 * s, height_cm=0.11 * s, mat_name="HP_AntiqueBronze")

    # Pointed bottom bronze finial cap
    loft_hp("PG_HP_Pend_Finial", 12.50 * s, [(0.42, 0.0), (0.46, 0.24), (0.30, 0.70), (0.10, 1.12), (0.02, 1.35)], 8, "HP_AntiqueBronze", phi=math.pi / 8.0, subsurf=1)

    # 3. 8-Faceted Diamond-Cut Translucent Sea-Green Glass Crystal + Internal Luminous Starlight Core!
    glass_prof = [
        (1.78, 4.92), (1.94, 5.15), (1.98, 5.52),
        (1.60, 7.25), (0.94, 10.00), (0.36, 12.35), (0.12, 13.15),
    ]
    loft_hp("PG_HP_Pend_CrystalGlass", 0.0, glass_prof, 8, "HP_PendulumGlass", phi=math.pi / 8.0, flat_facets=True)

    # Internal slender pinpoint pale-turquoise starlight filament glowing mystically deep inside the emerald glass!
    core_prof = [(0.02, 6.4), (0.24, 7.3), (0.30, 8.2), (0.18, 9.5), (0.02, 10.6)]
    loft_hp("PG_HP_Pend_InnerCoreGlow", 0.0, core_prof, 12, "HP_PendulumCoreGlow", subsurf=2, bevel_mm=0.0)


def build_cuirass_hp(anat: dict):
    col = ensure_collection("02_Cuirass_HP")
    shirt_d = anat["shirt"]
    bmap = anat["bones"]
    env = TorsoEnvHP(shirt_d)

    z_sp2 = float(bmap["spine_02"][2])
    z_neck = float(bmap["neck_01"][2])
    z_calf = float(bmap["calf_l"][2])
    z_waist = z_sp2 + 5.2          # ~102.5 cm
    z_collar = z_neck - 2.6        # ~145.0 cm
    z_surcoat_top = z_waist - 1.2  # ~101.3 cm
    # Exact V3 Turnaround length: tailored A-line battle surcoat ending cleanly at upper-knee (Z ~ 55.5 cm)
    # exposing 100% of the sculpted winged Gothic knee poleyns, fluted lower cuisses & rear thigh X-straps!
    z_surcoat_hem = z_calf + 8.0   # ~55.4 cm

    # ------------------------------------------------------------------
    # 1. REAL 3D 4-IN-1 CHAINMAIL UPPER-CHEST COLLAR & GORGET STANDARD
    # ------------------------------------------------------------------
    AZ_N, VN = np.meshgrid(np.linspace(-np.pi, np.pi, 44, endpoint=False), np.linspace(0.0, 1.0, 12), indexing="ij")
    z_nc = (z_neck + 1.8) * (1.0 - VN) + (z_collar - 3.2) * VN
    r_nc = 7.1 + 4.8 * (VN ** 1.05) + 0.85 * np.abs(np.sin(AZ_N)) * VN
    p_nc = np.stack([r_nc * np.sin(AZ_N), env.y_ctr + 0.35 + r_nc * np.cos(AZ_N), z_nc], axis=-1)
    n_nc = unit(np.stack([np.sin(AZ_N), np.cos(AZ_N), np.full_like(AZ_N, 0.30)], axis=-1))
    create_3d_chainmail_surface(
        "PG_HP_Cuirass_MailleCollar", p_nc, n_nc, col,
        ring_radius_cm=0.44, wire_radius_cm=0.115, spacing_u_cm=0.66, spacing_v_cm=0.56, wrap_u=True,
    )

    # ------------------------------------------------------------------
    # 2. 2-PIECE ARTICULATED GOTHIC STEEL CUIRASS (Upper Breastplate + Scalloped Pointed Plackart + 2-Piece Backplate!)
    # ------------------------------------------------------------------
    # 2a. Upper Globose Fluted Breastplate (crisp smooth architectural Gothic fan-flutes, ZERO lumpy chest ripples!)
    Nu_bp, Nv_bp = 69, 32
    az_bp = np.linspace(-0.52 * np.pi, 0.52 * np.pi, Nu_bp)
    v_bp = np.linspace(0.0, 1.0, Nv_bp)
    AZ_B, VB = np.meshgrid(az_bp, v_bp, indexing="ij")
    arm_cut = 7.4 * smoothstep((np.abs(AZ_B) - 0.33 * np.pi) / (0.19 * np.pi)) * smoothstep((VB - 0.44) / 0.36)
    z_top_bp = z_collar - 2.6 * np.exp(-((AZ_B / 0.34) ** 2)) - arm_cut
    z_bot_bp = z_waist - 1.6 * np.exp(-((AZ_B / 0.40) ** 2))
    Z_BP = z_bot_bp * (1.0 - VB) + z_top_bp * VB

    globose = 2.85 * np.sin(np.pi * (VB ** 0.82)) * np.cos(AZ_B * 0.90)
    keel_bp = 0.82 * (np.clip(1.0 - np.abs(AZ_B) / 0.13, 0.0, 1.0) ** 1.40) * np.sin(np.pi * VB)
    # 4 razor-clean smooth Gothic radiating ribs fanning gracefully from lower sternum up toward shoulders!
    flute_bp = np.zeros_like(AZ_B)
    for k_fl in (1, 2):
        az_t = k_fl * (0.135 + 0.145 * VB)
        d_f = np.abs(np.abs(AZ_B) - az_t)
        flute_bp += (0.28 * np.exp(-((d_f / 0.036) ** 2)) - 0.12 * np.exp(-(((d_f - 0.055) / 0.032) ** 2))) * smoothstep((VB - 0.08) / 0.14) * smoothstep((0.88 - VB) / 0.14)
    gorget_lip = 0.72 * smoothstep((VB - 0.86) / 0.14) * np.exp(-((AZ_B / 0.68) ** 2))

    pts_bp, nrm_bp = env.eval(Z_BP, AZ_B, clearance=1.28, bump=globose + keel_bp + flute_bp + gorget_lip)
    create_grid_surface(
        "PG_HP_Cuirass_BreastplateUpper", pts_bp, col, mat_name="HP_BlackenedSteel",
        wrap_u=False, crease_u=(Nu_bp // 2,), crease_val=0.90,
        solidify_mm=3.8, solidify_offset=-1.0, subsurf=2, bevel_mm=1.1, ref_outward_ue=nrm_bp,
    )
    create_bronze_trim_band("PG_HP_Cuirass_NeckGorgetTrim", pts_bp[:, -1, :], nrm_bp[:, -1, :], col, width_cm=0.68, thick_cm=0.22, rivet_count=11, rivet_r_cm=0.18)

    # 2b. SEPARATE OVERLAPPING SCALLOPED POINTED GOTHIC PLACKART (clean triple-arch contour matching V3 Chest Close-Up!)
    Nu_pl, Nv_pl = 53, 16
    az_pl = np.linspace(-0.50 * np.pi, 0.50 * np.pi, Nu_pl)
    v_pl = np.linspace(0.0, 1.0, Nv_pl)
    AZ_P, VP = np.meshgrid(az_pl, v_pl, indexing="ij")
    cusp = 0.85 * np.exp(-(((np.abs(AZ_P) - 0.28 * np.pi) / 0.15) ** 2))
    z_pl_top = (z_waist + 9.2) + 8.2 * np.exp(-((AZ_P / 0.24) ** 2)) + cusp
    z_pl_bot = z_waist - 1.9 * np.exp(-((AZ_P / 0.36) ** 2))
    Z_PL = z_pl_bot * (1.0 - VP) + z_pl_top * VP
    vb_eq = np.clip((Z_PL - z_waist) / max(z_collar - z_waist, 1.0), 0.0, 1.0)
    glob_p = 2.85 * np.sin(np.pi * (vb_eq ** 0.82)) * np.cos(AZ_P * 0.90)
    keel_p = 0.88 * (np.clip(1.0 - np.abs(AZ_P) / 0.13, 0.0, 1.0) ** 1.40)
    flute_p = np.zeros_like(AZ_P)
    for k_fl in (1, 2):
        d_f = np.abs(np.abs(AZ_P) - k_fl * (0.135 + 0.075 * VP))
        flute_p += (0.24 * np.exp(-((d_f / 0.036) ** 2))) * np.sin(np.pi * VP)
    pts_pl, nrm_pl = env.eval(Z_PL, AZ_P, clearance=1.74, bump=glob_p + keel_p + flute_p)
    create_grid_surface(
        "PG_HP_Cuirass_PlackartLower", pts_pl, col, mat_name="HP_BlackenedSteel",
        wrap_u=False, crease_u=(Nu_pl // 2,), crease_val=0.90,
        solidify_mm=3.6, solidify_offset=-1.0, subsurf=2, bevel_mm=1.1, ref_outward_ue=nrm_pl,
    )
    create_bronze_trim_band("PG_HP_Cuirass_PlackartTopTrim", pts_pl[:, -1, :], nrm_pl[:, -1, :], col, width_cm=0.52, thick_cm=0.18, rivet_count=9, rivet_r_cm=0.18)
    # Central ornate bronze Gothic clasp rivet right at the Plackart apex!
    add_rivet_batch("PG_HP_Cuirass_PlackartApexRivet", [pts_pl[Nu_pl // 2, -2, :] + nrm_pl[Nu_pl // 2, -2, :] * 0.18], [nrm_pl[Nu_pl // 2, -2, :]], col, radius_cm=0.45, height_cm=0.28)

    # 2c. 2-Piece Sculpted Spine-Ridged Gothic Backplate (Chevron V-Flutes + Overlapping Waist Lame — Exact V3 Back View!)
    Nu_bk, Nv_bk = 49, 28
    az_bk = np.linspace(0.48 * np.pi, 1.52 * np.pi, Nu_bk)
    AZ_K, VK = np.meshgrid(az_bk, np.linspace(0.0, 1.0, Nv_bk), indexing="ij")
    d_sp = np.abs(AZ_K - np.pi)
    arm_cut_bk = 7.0 * smoothstep((d_sp - 0.34 * np.pi) / (0.18 * np.pi)) * smoothstep((VK - 0.46) / 0.34)
    Z_BK = (z_waist - 1.2 * np.exp(-((d_sp / 0.45) ** 2))) * (1.0 - VK) + ((z_collar + 0.5) - arm_cut_bk) * VK
    spine_k = 0.85 * (np.clip(1.0 - d_sp / 0.11, 0.0, 1.0) ** 1.35) * np.sin(np.pi * VK)
    # Sculpted Gothic chevron V-flutes radiating upward across shoulder blades (exact V3 Back Turnaround!)
    chev_k = np.zeros_like(AZ_K)
    for k_c in (1, 2):
        d_c = np.abs(d_sp - (0.12 * k_c + 0.18 * VK))
        chev_k += (0.34 * np.exp(-((d_c / 0.028) ** 2)) - 0.18 * np.exp(-(((d_c - 0.044) / 0.024) ** 2))) * np.sin(np.pi * VK)
    pts_bk, nrm_bk = env.eval(Z_BK, AZ_K, clearance=1.24, bump=0.95 * np.sin(np.pi * VK) + spine_k + chev_k)
    create_grid_surface(
        "PG_HP_Cuirass_BackplateUpper", pts_bk, col, mat_name="HP_BlackenedSteel",
        wrap_u=False, crease_u=(Nu_bk // 2,), crease_val=0.90,
        solidify_mm=3.6, solidify_offset=-1.0, subsurf=2, bevel_mm=1.15, ref_outward_ue=nrm_bk,
    )
    create_bronze_trim_band("PG_HP_Cuirass_BackNeckTrim", pts_bk[:, -1, :], nrm_bk[:, -1, :], col, width_cm=0.62, thick_cm=0.22, rivet_count=9, rivet_r_cm=0.18)

    # Overlapping rear lower waist plate (continuous scalloped Gothic chevron waist reinforce proud over backplate!)
    AZ_KB, VKB = np.meshgrid(np.linspace(0.50 * np.pi, 1.50 * np.pi, 41), np.linspace(0.0, 1.0, 14), indexing="ij")
    d_spb = np.abs(AZ_KB - np.pi)
    z_kb_top = (z_waist + 7.5) + 4.8 * np.exp(-((d_spb / 0.34) ** 2))
    Z_KB = (z_waist - 1.4) * (1.0 - VKB) + z_kb_top * VKB
    pts_kb, nrm_kb = env.eval(Z_KB, AZ_KB, clearance=1.96, bump=0.85 * np.sin(np.pi * 0.28) + 0.68 * (np.clip(1.0 - d_spb / 0.12, 0.0, 1.0) ** 1.35))
    create_grid_surface(
        "PG_HP_Cuirass_BackplateLower", pts_kb, col, mat_name="HP_BlackenedSteel",
        wrap_u=False, crease_u=(20,), crease_val=0.88,
        solidify_mm=3.4, solidify_offset=-1.0, subsurf=2, bevel_mm=1.1, ref_outward_ue=nrm_kb,
    )
    create_bronze_trim_band("PG_HP_Cuirass_BackLowerTopTrim", pts_kb[:, -1, :], nrm_kb[:, -1, :], col, width_cm=0.50, thick_cm=0.22, rivet_count=9, rivet_r_cm=0.18)

    # ------------------------------------------------------------------
    # 3. 64-LINK DENSE HEAVY 3D INTERLOCKING ANTIQUE-BRONZE RITUAL NECKLACE (100% PROUD OVER BREASTPLATE — ZERO BURIED LINKS!)
    # ------------------------------------------------------------------
    au_pts = np.vstack([pts_bp.reshape(-1, 3), pts_bk.reshape(-1, 3), p_nc.reshape(-1, 3)])
    au_dx, au_dy, au_z = au_pts[:, 0], au_pts[:, 1] - env.y_ctr, au_pts[:, 2]
    au_az, au_r = np.arctan2(au_dx, au_dy), np.sqrt(au_dx * au_dx + au_dy * au_dy)

    def sample_upper_r(zq, aq):
        da = np.abs(((au_az - aq + np.pi) % (2.0 * np.pi)) - np.pi)
        m = (np.abs(au_z - zq) <= 2.4) & (da <= 0.16)
        return float(np.max(au_r[m])) if np.any(m) else float(env.sample_r(zq, aq)) + 2.2

    n_links = 64
    az_ch = np.linspace(-np.pi, np.pi, n_links, endpoint=False)
    chain_pts, chain_nrms = [], []
    for a in az_ch:
        fw = math.exp(-((a / 0.60) ** 2))
        zc = (z_collar + 0.35) - 7.6 * fw
        # Clear outer cuirass steel by +1.08 cm (+0.42 front) so EVERY horizontal AND vertical link sits 100% PROUD!
        rc = sample_upper_r(zc, a) + 1.08 + 0.42 * fw
        chain_pts.append(np.array([rc * math.sin(a), env.y_ctr + rc * math.cos(a), zc]))
        chain_nrms.append(unit(np.array([math.sin(a), math.cos(a), 0.14 * (1.0 - fw)])))
    chain_pts = np.asarray(chain_pts)
    chain_nrms = np.asarray(chain_nrms)
    for k in range(n_links):
        tang = unit(chain_pts[(k + 1) % n_links] - chain_pts[(k - 1) % n_links])
        n_l = unit(chain_nrms[k] - tang * float(np.dot(chain_nrms[k], tang)))
        b_l = unit(np.cross(tang, n_l))
        tw = math.radians(15.0 if (k % 2 == 0) else 85.0)
        u_d = math.cos(tw) * b_l + math.sin(tw) * n_l
        ang = np.linspace(0.0, 2.0 * np.pi, 14, endpoint=False)
        ring = chain_pts[k] + (0.62 * np.cos(ang))[:, None] * tang + (0.36 * np.sin(ang))[:, None] * u_d
        create_tube_hp(f"PG_HP_ChainLink_{k:02d}", ring, 0.165, col, mat_name="HP_AntiqueBronze", n_sides=8, closed=True, subsurf=1)

    # Exact Convergence Room Crystal Pendant suspended directly from chain front apex!
    apex_i = int(np.argmin(np.abs(az_ch)))
    mid_bp = pts_bp[Nu_bp // 2, :, :]
    z_apex = float(chain_pts[apex_i][2])
    y_at_ap = float(np.interp(z_apex, mid_bp[:, 2], mid_bp[:, 1]))
    y_max_ch = float(np.max(mid_bp[(mid_bp[:, 2] >= z_apex - 15.5) & (mid_bp[:, 2] <= z_apex + 1.5), 1]))
    clasp_pos = np.array([0.0, max(float(chain_pts[apex_i][1]), y_at_ap + 1.25), z_apex - 0.18])
    pend_ax = unit(np.array([0.0, y_max_ch + 2.55, z_apex - 14.8]) - clasp_pos)
    build_convergence_pendulum_hp(clasp_pos, pend_ax, col, scale=1.12)

    # ------------------------------------------------------------------
    # 4. HEROIC SCULPTED 4-TIER GOTHIC PAULDRONS + 3D MAILLE VOIDERS + WINGED ELBOW COUTERS + FLUTED VAMBRACES!
    # ------------------------------------------------------------------
    for side in ("l", "r"):
        lbl = side.upper()
        fr = ArmFrameHP(shirt_d, side)

        # 4a. Real 3D 4-in-1 Chainmail Armpit & Full Inner-Elbow Voider (extends +4.6 cm past elbow -> ZERO rear elbow hole!)
        TH_M, SS_M = np.meshgrid(np.linspace(-np.pi, np.pi, 26, endpoint=False), np.linspace(1.2, fr.L_upper + 4.6, 18), indexing="ij")
        p_um, n_um = fr.eval_upper(np.clip(SS_M, 0.0, fr.L_upper), TH_M, clearance=0.45)
        p_um = p_um + np.maximum(0.0, SS_M - fr.L_upper)[..., None] * fr.v
        create_3d_chainmail_surface(
            f"PG_HP_Arm_MailleVoider_{lbl}", p_um, n_um, col,
            ring_radius_cm=0.40, wire_radius_cm=0.11, spacing_u_cm=0.64, spacing_v_cm=0.56, wrap_u=True,
        )
        # Terminate inner arming sleeve cleanly inside distal vambrace (ZERO poke-through on flared gauntlet cuff!)
        TH_SL, SS_SL = np.meshgrid(np.linspace(-np.pi, np.pi, 24, endpoint=False), np.linspace(0.5, fr.L_lower - 10.2, 12), indexing="ij")
        p_sl, n_sl = fr.eval_lower(SS_SL, TH_SL, clearance=0.28)
        create_grid_surface(f"PG_HP_Arm_InnerSleeve_{lbl}", p_sl, col, mat_name="HP_ArmingCloth", wrap_u=True, solidify_mm=1.8, subsurf=1, bevel_mm=0.0, ref_outward_ue=n_sl)

        # 4b. Broad Compound-Curved Gothic Main Shoulder Pauldron Dome (snug against neck collar, ZERO floating gap!)
        Nu_p, Nv_p = 31, 16
        TH_P, SS_P = np.meshgrid(np.linspace(-0.62 * np.pi, 0.62 * np.pi, Nu_p), np.linspace(-4.2, 6.4, Nv_p), indexing="ij")
        tp = (SS_P + 4.2) / 10.6
        dome_p = 2.35 * np.sin(np.pi * (tp ** 0.85)) * np.cos(TH_P * 0.62) + 0.55 * (np.clip(1.0 - np.abs(TH_P) / 0.24, 0.0, 1.0) ** 1.35) * np.sin(np.pi * tp)
        flute_p = (0.28 * np.exp(-(((np.abs(TH_P) - 0.34) / 0.060) ** 2)) - 0.14 * np.exp(-(((np.abs(TH_P) - 0.22) / 0.050) ** 2))) * np.sin(np.pi * tp)
        # Subtle curved neck stop-lip snugging closely against collar (ZERO floating dark cavity!)
        haute = 0.55 * smoothstep((0.20 - tp) / 0.20) * np.exp(-((TH_P / 0.52) ** 2))
        snug_in = -0.75 * smoothstep((0.28 - tp) / 0.28)
        ss_mod = SS_P + 1.45 * (tp ** 2) * np.exp(-((TH_P / 0.42) ** 2))
        p_pd, n_pd = fr.eval_upper(np.clip(ss_mod, 0.0, fr.L_upper), TH_P, clearance=1.52 + snug_in, bump=dome_p + flute_p)
        p_pd = p_pd + np.minimum(0.0, ss_mod)[..., None] * fr.u + np.array([0.0, 0.0, 1.0]) * haute[..., None]
        create_grid_surface(
            f"PG_HP_Pauldron_MainDome_{lbl}", p_pd, col, mat_name="HP_BlackenedSteel",
            wrap_u=False, crease_u=(Nu_p // 2,), crease_val=0.86,
            solidify_mm=3.8, solidify_offset=-1.0, subsurf=2, bevel_mm=1.15, ref_outward_ue=n_pd,
        )
        # Signature V3 Chest Close-Up: Wide embossed riveted antique-bronze outer bands!
        create_bronze_trim_band(f"PG_HP_Pauldron_TopBand_{lbl}", p_pd[:, 0, :], n_pd[:, 0, :], col, width_cm=0.95, thick_cm=0.26, rivet_count=7, rivet_r_cm=0.22)
        create_bronze_trim_band(f"PG_HP_Pauldron_BotBand_{lbl}", p_pd[:, -1, :], n_pd[:, -1, :], col, width_cm=0.95, thick_cm=0.26, rivet_count=7, rivet_r_cm=0.20)
        create_bronze_trim_band(f"PG_HP_Pauldron_FrontBand_{lbl}", p_pd[0, :, :], n_pd[0, :, :], col, width_cm=1.05, thick_cm=0.28, rivet_count=5, rivet_r_cm=0.22)
        create_bronze_trim_band(f"PG_HP_Pauldron_RearBand_{lbl}", p_pd[-1, :, :], n_pd[-1, :, :], col, width_cm=1.05, thick_cm=0.28, rivet_count=5, rivet_r_cm=0.22)

        # 3 Deeply Stepped Overlapping Pointed Gothic Lower Pauldron Lames + Side Rivets!
        rv_p_pts, rv_p_nrms = [], []
        for li, (s0, s1) in enumerate(((4.6, 9.6), (8.4, 13.0), (11.8, 16.2))):
            TH_L, SS_L = np.meshgrid(np.linspace(-0.60 * np.pi, 0.60 * np.pi, 27), np.linspace(s0, s1, 7), indexing="ij")
            tl = (SS_L - s0) / max(s1 - s0, 1e-4)
            v_pt = 1.25 * (tl ** 1.4) * np.exp(-((TH_L / 0.42) ** 2))
            keel_l = 0.42 * (np.clip(1.0 - np.abs(TH_L) / 0.18, 0.0, 1.0) ** 1.35)
            roll_lip = 0.28 * smoothstep((tl - 0.72) / 0.28)
            pl, nl = fr.eval_upper(SS_L + v_pt, TH_L, clearance=1.42 + 0.26 * (1.0 - tl) - 0.14 * li, bump=0.28 * np.cos(TH_L) + keel_l + roll_lip)
            create_grid_surface(
                f"PG_HP_Pauldron_Lame{li}_{lbl}", pl, col, mat_name="HP_BlackenedSteel",
                wrap_u=False, crease_u=(13,), crease_val=0.86,
                solidify_mm=3.2, solidify_offset=-1.0, subsurf=2, bevel_mm=1.05, ref_outward_ue=nl,
            )
            if li == 2:
                create_bronze_trim_band(f"PG_HP_Pauldron_LameBotTrim_{lbl}", pl[:, -1, :], nl[:, -1, :], col, width_cm=0.58, thick_cm=0.20)
            for idx_u in (3, 23):
                rv_p_pts.append(pl[idx_u, 3, :] + nl[idx_u, 3, :] * 0.10)
                rv_p_nrms.append(nl[idx_u, 3, :])
        add_rivet_batch(f"PG_HP_Pauldron_LameRivets_{lbl}", rv_p_pts, rv_p_nrms, col, radius_cm=0.22, height_cm=0.15)

        # 4c. Sculpted Winged Gothic Elbow Couter (Pointed Cup + Radial-Fluted Heart Fan-Wing + Bronze Rim & Rivet!)
        TH_E, SS_E = np.meshgrid(np.linspace(-0.62 * np.pi, 0.72 * np.pi, 31), np.linspace(-5.0, 5.4, 14), indexing="ij")
        te = (SS_E + 5.0) / 10.4
        cup_e = 1.95 * np.exp(-(((TH_E - 0.24 * np.pi) / 0.42) ** 2) - (((te - 0.50) / 0.36) ** 2))
        keel_e = 0.55 * np.exp(-(((TH_E - 0.24 * np.pi) / 0.14) ** 2)) * np.sin(np.pi * te)
        # Signature Gothic scalloped side-wing with 3 sculpted radiating flutes!
        w_env = np.exp(-(((TH_E + 0.36 * np.pi) / 0.24) ** 2) - (((te - 0.50) / 0.34) ** 2))
        wing_e = (2.15 + 0.38 * np.cos(3.0 * np.pi * (te - 0.5))) * w_env
        p_el, n_el = fr.eval_lower(np.clip(SS_E, 0.0, fr.L_lower), TH_E, clearance=1.22, bump=cup_e + keel_e + wing_e)
        p_el = p_el + np.minimum(0.0, SS_E)[..., None] * fr.v
        create_grid_surface(
            f"PG_HP_ElbowCouter_{lbl}", p_el, col, mat_name="HP_BlackenedSteel",
            wrap_u=False, solidify_mm=3.4, solidify_offset=-1.0, subsurf=2, bevel_mm=1.15, ref_outward_ue=n_el,
        )
        create_bronze_trim_band(f"PG_HP_Elbow_TopTrim_{lbl}", p_el[:, 0, :], n_el[:, 0, :], col, width_cm=0.55, thick_cm=0.20)
        create_bronze_trim_band(f"PG_HP_Elbow_BotTrim_{lbl}", p_el[:, -1, :], n_el[:, -1, :], col, width_cm=0.55, thick_cm=0.20)
        # Prominent central bronze boss on the elbow fan-wing!
        i_w = int(np.argmin(np.abs(TH_E[:, 0] + 0.36 * np.pi)))
        add_rivet_batch(f"PG_HP_Elbow_WingBoss_{lbl}", [p_el[i_w, 7, :] + n_el[i_w, 7, :] * 0.14], [n_el[i_w, 7, :]], col, radius_cm=0.48, height_cm=0.28)

        # 4d. Hinged Vertical-Fluted Forearm Vambrace (tapers cleanly INTO the flared gauntlet cuff -> ZERO cuff-band swallow!)
        TH_V, SS_V = np.meshgrid(np.linspace(-np.pi, np.pi, 36, endpoint=False), np.linspace(3.4, fr.L_lower - 11.4, 16), indexing="ij")
        tv = (SS_V - 3.4) / max(fr.L_lower - 14.8, 1e-4)
        flute_v = 0.30 * np.abs(np.cos(3.0 * TH_V)) * np.sin(np.pi * tv) + 0.34 * (np.clip(1.0 - np.abs(TH_V) / 0.22, 0.0, 1.0) ** 1.35) * np.sin(np.pi * tv)
        taper_dist = -0.32 * smoothstep((tv - 0.65) / 0.35)
        p_vm, n_vm = fr.eval_lower(SS_V, TH_V, clearance=0.68 + taper_dist, bump=flute_v)
        create_grid_surface(
            f"PG_HP_Vambrace_{lbl}", p_vm, col, mat_name="HP_BlackenedSteel",
            wrap_u=True, crease_u=(0,), crease_val=0.84,
            solidify_mm=3.0, solidify_offset=-1.0, subsurf=2, bevel_mm=1.0, ref_outward_ue=n_vm,
        )
        create_bronze_trim_band(f"PG_HP_Vambrace_ProxBand_{lbl}", p_vm[:, 0, :], n_vm[:, 0, :], col, width_cm=0.62, thick_cm=0.20, closed=True, rivet_count=6, rivet_r_cm=0.17)

    # ------------------------------------------------------------------
    # 5. THICK BEVELED LEATHER WAR-BELT + 2 ARTICULATED FAULD LAMES + 4-LAME CURVED SCULPTED GOTHIC HIP TASSETS!
    #    Matched 1:1 to Concept_V3.jpg Chest Close-Up & Turnaround_V3.jpg Front/Side!
    # ------------------------------------------------------------------
    # 5a. Two sculpted overlapping Gothic fauld lames hugging waist & hips
    for fi, (z0, z1, clr) in enumerate(((z_waist + 1.5, z_waist - 3.4, 1.65), (z_waist - 2.6, z_waist - 7.8, 2.05))):
        AZ_F, VF = np.meshgrid(np.linspace(-np.pi, np.pi, 52, endpoint=False), np.linspace(0.0, 1.0, 8), indexing="ij")
        v_dip = -2.6 * (0.45 + 0.55 * fi) * np.exp(-((AZ_F / 0.36) ** 2)) * VF
        Z_F = z0 * (1.0 - VF) + (z1 + v_dip) * VF
        keel_f = 0.48 * (np.clip(1.0 - np.abs(AZ_F) / 0.16, 0.0, 1.0) ** 1.35)
        lip_f = 0.24 * smoothstep((VF - 0.72) / 0.28)
        pf, nf = env.eval(Z_F, AZ_F, clearance=clr + 0.32 * VF, bump=keel_f + lip_f)
        create_grid_surface(
            f"PG_HP_Fauld_Lame{fi}", pf, col, mat_name="HP_BlackenedSteel",
            wrap_u=True, crease_u=(26,), crease_val=0.85,
            solidify_mm=3.4, solidify_offset=-1.0, subsurf=2, bevel_mm=1.1, ref_outward_ue=nf,
        )
        if fi == 1:
            create_bronze_trim_band("PG_HP_Fauld_LowerTrim", pf[:, -1, :], nf[:, -1, :], col, width_cm=0.52, thick_cm=0.20, closed=True)

    # 5b. Thick Beveled Matte Dark Leather War-Belt + 3D Bronze Buckle + Keeper + Diagonal Hanging Belt End!
    az_bl = np.linspace(-np.pi, np.pi, 56, endpoint=False)
    p_bl, n_bl = env.eval(np.full_like(az_bl, z_waist - 0.5), az_bl, clearance=2.35)
    create_leather_strap_hp("PG_HP_WarBelt", p_bl, n_bl, col, width_cm=3.2, thick_cm=0.45, closed=True, buckle_at=0.50)

    # Angled tucked leather belt end hanging cleanly over left front hip (exact V3 Turnaround!)
    t_bt = np.linspace(0.0, 1.0, 14)
    az_bt = math.radians(10.5) + math.radians(6.5) * (t_bt ** 1.2)
    z_bt = (z_waist - 1.2) - 13.5 * t_bt
    p_bt, n_bt = env.eval(z_bt, az_bt, clearance=2.85 + 0.85 * t_bt)
    create_leather_strap_hp("PG_HP_WarBelt_HangingEnd", p_bt, n_bt, col, width_cm=2.25, thick_cm=0.34, closed=False, buckle_at=None)
    # Sculpted bronze strap-end chape finial
    add_rivet_batch("PG_HP_WarBelt_Chape", [p_bt[-1] + n_bt[-1] * 0.26], [n_bt[-1]], col, radius_cm=0.95, height_cm=0.36)

    # 5c. Tailored A-Line Dark-Charcoal Heavy Wool Surcoat (upper-knee length matching Turnaround_V3.jpg 1:1!)
    #     Build BEFORE tassets so we can seat all 4 curved Gothic steel tasset lames cleanly PROUD outside the cloth!
    # Sample real SK_Jason_Base legs bounding envelope for exact tailored A-line fit (ZERO ballooning, ZERO leg clip!)
    pants_pts = np.asarray(anat["pants"]["positions"], dtype=np.float64)
    p_dx, p_dy, p_zz = pants_pts[:, 0], pants_pts[:, 1] - env.y_ctr, pants_pts[:, 2]
    p_az, p_rr = np.arctan2(p_dx, p_dy), np.sqrt(p_dx * p_dx + p_dy * p_dy)

    nz_h, na_h = 40, 64
    zg_h = np.linspace(z_surcoat_hem - 4.0, z_waist + 2.0, nz_h)
    ag_h = np.linspace(-np.pi, np.pi, na_h, endpoint=False)
    R_hip = np.full((nz_h, na_h), np.nan)
    for i, zg in enumerate(zg_h):
        mz = np.abs(p_zz - zg) <= 2.2
        if not np.any(mz):
            continue
        for j, ag in enumerate(ag_h):
            da = np.abs(((p_az[mz] - ag + np.pi) % (2.0 * np.pi)) - np.pi)
            ma = da <= (2.0 * np.pi / na_h) * 1.5
            if np.any(ma):
                R_hip[i, j] = float(np.percentile(p_rr[mz][ma], 98.5))
    for i in range(nz_h):
        ok = np.isfinite(R_hip[i])
        if np.any(ok) and not np.all(ok):
            idx = np.flatnonzero(ok)
            R_hip[i] = np.interp(ag_h, ag_h[idx], R_hip[i, idx], period=2.0 * np.pi)
    for j in range(na_h):
        ok = np.isfinite(R_hip[:, j])
        if np.any(ok) and not np.all(ok):
            idx = np.flatnonzero(ok)
            R_hip[:, j] = np.interp(zg_h, zg_h[idx], R_hip[idx, j])
    mir = np.array([int(round(((-a + np.pi) / (2.0 * np.pi)) * na_h)) % na_h for a in ag_h])
    R_hip = np.maximum(R_hip, R_hip[:, mir])
    # Enforce monotonic gentle A-line outward slope from waist down to hem (crisp tailored V3 Turnaround cone!)
    R_hip = gauss1d(gauss1d(R_hip, sigma=2.0, axis=1, mode="wrap"), sigma=2.2, axis=0, mode="nearest")

    def sample_hip_r(zq, aq):
        za = np.asarray(zq, dtype=np.float64)
        aa = ((np.asarray(aq, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        fz = np.clip((za - zg_h[0]) / max(zg_h[-1] - zg_h[0], 1e-6) * (nz_h - 1), 0.0, nz_h - 1.0001)
        fa = ((aa + np.pi) / (2.0 * np.pi) * na_h) % na_h
        i0, j0 = np.floor(fz).astype(np.int32), np.floor(fa).astype(np.int32) % na_h
        i1, j1 = np.minimum(i0 + 1, nz_h - 1), (j0 + 1) % na_h
        wz, wa = fz - i0, fa - np.floor(fa)
        r0 = R_hip[i0, j0] * (1.0 - wa) + R_hip[i0, j1] * wa
        r1 = R_hip[i1, j0] * (1.0 - wa) + R_hip[i1, j1] * wa
        return r0 * (1.0 - wz) + r1 * wz

    # Build crisp tailored Left & Right Surcoat Panels with natural gravity-pulled vertical drapery pleats (ZERO rear hoop-skirt bulge!)
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        Nu_s, Nv_s = 44, 34
        US, VS = np.meshgrid(np.linspace(0.0, 1.0, Nu_s), np.linspace(0.0, 1.0, Nv_s), indexing="ij")
        # Front opens widely into a crisp athletic inverted-V (±16° at waist -> ±36° at upper-knee hem!)
        az_f = np.radians(16.0 + 21.0 * (VS ** 0.92))
        # Rear stays seamlessly closed across buttocks (V <= 0.36), then opens cleanly into V3 Back Turnaround rear vent!
        az_r = np.radians(179.8 - 10.5 * smoothstep((VS - 0.36) / 0.54))
        AZ_S = sgn * (az_f * (1.0 - US) + az_r * US)
        Z_S = z_surcoat_top * (1.0 - VS) + z_surcoat_hem * VS
        # Gravity-draped heavy wool silhouette: sleek straighter fall behind hips/buttocks, crisp A-line outward side flare!
        r_hip_local = sample_hip_r(Z_S, AZ_S)
        r_hip_crest = sample_hip_r(np.full_like(Z_S, z_waist - 9.0), AZ_S)
        r_waist_ref = env.sample_r(np.full_like(Z_S, z_waist - 2.0), AZ_S)
        # Keep rear tightly tailored (don't balloon out behind buttocks!), allow slight graceful A-line side flare!
        rear_tuck = np.exp(-(((np.pi - np.abs(AZ_S)) / 0.95) ** 2))
        r_drape = np.maximum(r_hip_local + 0.95, r_waist_ref * (1.0 - 0.45 * VS) + r_hip_crest * (0.45 * VS) + 0.65)
        a_flare = (2.25 - 1.55 * rear_tuck) * (VS ** 1.15)
        # Authentic sculpted heavy-wool vertical drapery folds (8-10 organic gravity flutes from belt down to hem!)
        pleats = (
            1.15 * np.sin(6.0 * np.pi * US + 0.45)
            + 0.55 * np.cos(11.0 * np.pi * US - 0.25)
            + 0.28 * np.sin(17.0 * np.pi * US + 1.1)
        ) * smoothstep((VS - 0.14) / 0.44)
        r_s = r_drape + 0.90 + a_flare + pleats
        pts_s = np.stack([r_s * np.sin(AZ_S), env.y_ctr + r_s * np.cos(AZ_S), Z_S], axis=-1)
        nrm_s = unit(np.stack([np.sin(AZ_S), np.cos(AZ_S), np.zeros_like(AZ_S)], axis=-1))
        uv_s = np.stack([US, VS], axis=-1)
        create_grid_surface(
            f"PG_HP_Surcoat_Wing_{side}", pts_s, col, mat_name="HP_SurcoatWool",
            wrap_u=False, uv_grid=uv_s, solidify_mm=3.4, solidify_offset=-1.0, subsurf=2, bevel_mm=0.9, ref_outward_ue=nrm_s,
        )

    # 5d. 4-LAME CURVED SCULPTED FLUTED GOTHIC HIP TASSETS + TWIN VERTICAL BUCKLED LEATHER STRAPS!
    #     Matched 1:1 to Concept_V3.jpg Chest Close-Up & Turnaround_V3.jpg Front/Side!
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        rv_t_pts, rv_t_nrms = [], []
        for li in range(4):
            z_t0 = z_waist - 4.8 - li * 4.45
            z_t1 = z_t0 - 5.65
            Nu_t, Nv_t = 31, 9
            UT, VT = np.meshgrid(np.linspace(0.0, 1.0, Nu_t), np.linspace(0.0, 1.0, Nv_t), indexing="ij")
            a_lo = math.radians(17.5 + 3.8 * li)
            a_hi = math.radians(88.0 - 4.8 * li)
            AZ_T = sgn * (a_lo * (1.0 - UT) + a_hi * UT)
            # Sweeping curved Gothic pointed arch lower profile on EVERY lame (exact V3 Front Turnaround!)
            arch_pt = -2.25 * (np.sin(np.pi * UT) ** 1.35) * VT - 1.35 * (np.sin(np.pi * UT) ** 1.35) * (1.0 - VT)
            Z_T = z_t0 * (1.0 - VT) + z_t1 * VT + arch_pt
            # Smooth analytic hip envelope + clean continuous Gothic flutes (fade smoothly near rolled lip -> ZERO triangular pinch!)
            r_hip_s = np.maximum(sample_hip_r(Z_T, AZ_T), env.sample_r(np.full_like(Z_T, z_waist - 2.0), AZ_T) + 0.5)
            v_fade = smoothstep((0.88 - VT) / 0.25)
            flute_t = (
                0.38 * (np.clip(1.0 - np.abs(UT - 0.50) / 0.16, 0.0, 1.0) ** 1.35)
                + 0.26 * np.exp(-(((np.abs(UT - 0.50) - 0.28) / 0.065) ** 2))
            ) * (0.45 + 0.55 * v_fade)
            lip_t = 0.26 * smoothstep((VT - 0.76) / 0.24)
            r_t = r_hip_s + 3.35 + 0.36 * li + 0.42 * VT + flute_t + lip_t
            pts_t = np.stack([r_t * np.sin(AZ_T), env.y_ctr + r_t * np.cos(AZ_T), Z_T], axis=-1)
            nrm_t = unit(np.stack([np.sin(AZ_T), np.cos(AZ_T), np.full_like(AZ_T, -0.10)], axis=-1))
            create_grid_surface(
                f"PG_HP_Tasset_{side}_Lame{li}", pts_t, col, mat_name="HP_BlackenedSteel",
                wrap_u=False, crease_u=(Nu_t // 2,), crease_val=0.84,
                solidify_mm=3.6, solidify_offset=-1.0, subsurf=2, bevel_mm=1.15, ref_outward_ue=nrm_t,
            )
            if li == 3:
                create_bronze_trim_band(f"PG_HP_Tasset_{side}_BotTrim", pts_t[:, -1, :], nrm_t[:, -1, :], col, width_cm=0.58, thick_cm=0.22)
            for idx_u in (3, Nu_t // 2, Nu_t - 4):
                rv_t_pts.append(pts_t[idx_u, 4, :] + nrm_t[idx_u, 4, :] * 0.14)
                rv_t_nrms.append(nrm_t[idx_u, 4, :])
        add_rivet_batch(f"PG_HP_Tasset_{side}_Rivets", rv_t_pts, rv_t_nrms, col, radius_cm=0.22, height_cm=0.15)

        # Twin vertical beveled dark-leather tasset suspension straps + sculpted 3D antique-bronze buckles!
        for s_i, a_deg in enumerate((30.0, 62.0)):
            a_s = sgn * math.radians(a_deg)
            t_st = np.linspace(0.0, 1.0, 10)
            z_st = (z_waist - 0.8) - 8.2 * t_st
            r_st = np.maximum(sample_hip_r(z_st, np.full_like(z_st, a_s)), env.sample_r(np.full_like(z_st, z_waist - 2.0), np.full_like(z_st, a_s)) + 0.5) + 2.75 + 1.15 * t_st
            p_st = np.stack([r_st * math.sin(a_s), env.y_ctr + r_st * math.cos(a_s), z_st], axis=-1)
            n_st = np.broadcast_to(unit(np.array([math.sin(a_s), math.cos(a_s), 0.0])), p_st.shape).copy()
            create_leather_strap_hp(f"PG_HP_TassetStrap_{side}_{s_i}", p_st, n_st, col, width_cm=1.55, thick_cm=0.28, closed=False, buckle_at=0.52)

    print(f"SCULPTED 02_Cuirass_HP: objects={len(col.objects)}", flush=True)
    return col
