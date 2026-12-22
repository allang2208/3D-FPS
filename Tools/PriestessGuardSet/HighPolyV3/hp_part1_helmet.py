"""High-Poly Sculpt Component 1: Helmet (01_Helmet_HP)
Matched 1:1 to approved PriestessGuard_Armor_Concept_V3.jpg (Top-Center Close-Up) & Turnaround_V3.jpg:
  1. Sculpted Pointed Gothic Sallet-Barbute Skull Bowl with sharp central comb crest + 6 sweeping skull flutes
  2. Separate Riveted Overlapping Pointed Gothic Brow Reinforce Plate (V-peaked over eyes, thick bronze trim!)
  3. Separate Angular V-Prow Bevor Faceplate with:
       - REAL physical cut-through narrow dark ocular visor slit (pitched black recessed interior behind it!)
       - 6 REAL physical cut-through beveled vertical ventilation slots (3 left, 3 right — genuine open slots!)
       - Flared rolled antique-bronze chin/lower-neck border flange + ornate temple pivot rosettes!
  4. Real 3D Interlocking 4-in-1 Riveted Steel Chainmail Neck Aventail draped onto a bronze-trimmed steel collar rim
  5. Sculpted Tiered Fluted Antique-Bronze Rear Crest Plume Socket + 38 Organically Notched, Individually Curled
     Weathered Ash-Grey Feather Plumes sweeping gracefully up, back, and cascading down behind the helmet!
"""
from __future__ import annotations

import math
import bpy
import bmesh
from mathutils import Vector
import numpy as np

from hp_core import (
    add_rivet_batch,
    create_3d_chainmail_surface,
    create_bronze_trim_band,
    create_grid_surface,
    create_organic_feather_hp,
    create_tube_hp,
    ensure_collection,
    finalize_hp_object,
    smoothstep,
    ue_to_bl,
    unit,
)


def build_helmet_hp(anat: dict):
    col = ensure_collection("01_Helmet_HP")
    # Exact SK_Jason_Base head center in UE cm
    O = np.array([0.0, 1.30, 161.35], dtype=np.float64)

    # ------------------------------------------------------------------
    # 1. SCULPTED GOTHIC SKULL BOWL + CONTINUOUS KEEL CREST (ZERO CROWN POLE DIMPLE!) + 6 RADIATING FLUTES
    # ------------------------------------------------------------------
    Nu_d, Nv_d = 65, 28
    az_d = np.linspace(-np.pi, np.pi, Nu_d, endpoint=False)
    phi_d = np.linspace(0.012, 0.62 * np.pi, Nv_d)
    AZ, PH = np.meshgrid(az_d, phi_d, indexing="ij")
    sa, ca = np.sin(AZ), np.cos(AZ)

    rx = 10.35
    ry = np.where(ca >= 0.0, 11.75, 12.15)
    rz = 12.95

    # Rear sallet tail gently flaring outward over nape (exact V3 Side View!)
    nape_tail = 2.05 * np.exp(-(((np.pi - np.abs(AZ)) / 0.62) ** 2)) * smoothstep((PH - 0.40 * np.pi) / 0.18)
    phi_eff = PH + 0.03 * np.exp(-((AZ / 0.32) ** 2)) * smoothstep((PH - 0.34 * np.pi) / 0.18) + 0.085 * np.exp(-(((np.pi - np.abs(AZ)) / 0.62) ** 2)) * smoothstep((PH - 0.34 * np.pi) / 0.18)
    sp, cp = np.sin(phi_eff), np.cos(phi_eff)

    # Base smooth dome coordinates first, then add Cartesian X-continuous Gothic median comb crest (100% smooth over crown pole!)
    x_raw = rx * sp * sa
    y_raw = (ry * sp + nape_tail) * ca
    z_raw = rz * cp
    # Continuous razor-crisp Gothic median comb crest along X=0 sweeping cleanly from brow peak straight over crown INTO bronze plume socket!
    y_norm = y_raw / 12.0
    comb_len_m = smoothstep((y_norm + 0.90) / 0.22) * smoothstep((1.06 - y_norm) / 0.18)
    comb = 2.45 * (np.clip(1.0 - np.abs(x_raw) / 1.85, 0.0, 1.0) ** 1.35) * comb_len_m
    # 3 pairs of crisp sweeping Gothic skull flutes radiating across temples & crown (exact V3 Helmet Close-Up!)
    flutes = np.zeros_like(AZ)
    for a_fl, amp in ((0.28, 0.34), (0.52, 0.36), (0.78, 0.28)):
        d_f = np.abs(np.abs(AZ) - a_fl)
        flutes += amp * (np.exp(-((d_f / 0.038) ** 2)) - 0.50 * np.exp(-(((d_f - 0.060) / 0.028) ** 2))) * smoothstep((PH - 0.15 * np.pi) / 0.16) * smoothstep((0.55 * np.pi - PH) / 0.14)

    pts_dome = np.stack([
        O[0] + x_raw + flutes * sa,
        O[1] + y_raw + 0.45 * comb * ca * smoothstep((PH - 0.12) / 0.20) + 0.55 * flutes * ca,
        O[2] + 2.05 + z_raw + comb * np.maximum(0.28, cp),
    ], axis=-1)
    nrm_dome = unit(pts_dome - (O + np.array([0.0, 0.0, 1.0])))
    create_grid_surface(
        "PG_HP_Helm_SkullDome", pts_dome, col, mat_name="HP_BlackenedSteel",
        wrap_u=True, crease_u=(0, Nu_d // 2), crease_val=0.88,
        solidify_mm=3.6, solidify_offset=-1.0, subsurf=2, bevel_mm=1.1, ref_outward_ue=nrm_dome,
    )
    # Sculpted rear nape bronze trim band + temple-to-nape rivets
    create_bronze_trim_band(
        "PG_HP_Helm_NapeRim", pts_dome[:, -1, :], nrm_dome[:, -1, :], col,
        width_cm=0.62, thick_cm=0.22, closed=True, rivet_count=14, rivet_r_cm=0.18,
    )

    # ------------------------------------------------------------------
    # 2. SEPARATE OVERLAPPING POINTED GOTHIC BROW REINFORCE PLATE (Signature V3 Close-Up Detail!)
    #    - Sits cleanly proud (+0.45 cm) over front skull dome with central Gothic V-peak up the median ridge
    #    - Beveled overhanging brow visor flange with antique-bronze trim casting sharp shadow into ocular slit!
    # ------------------------------------------------------------------
    Nu_br, Nv_br = 41, 14
    az_br = np.linspace(-0.56 * np.pi, 0.56 * np.pi, Nu_br)
    v_br = np.linspace(0.0, 1.0, Nv_br)  # 0 = upper scalloped Gothic peak edge, 1 = overhanging visor brow rim
    AZ_B, VB = np.meshgrid(az_br, v_br, indexing="ij")
    # Upper edge rises sharply at center (az=0) into a dramatic Gothic widow's peak (exact V3 Close-Up!)
    phi_top = 0.25 * np.pi + 0.19 * np.pi * (1.0 - np.exp(-((AZ_B / 0.28) ** 2)))
    phi_bot = 0.535 * np.pi + 0.025 * np.exp(-((AZ_B / 0.28) ** 2))
    PH_B = phi_top * (1.0 - VB) + phi_bot * VB
    sp_b, cp_b = np.sin(PH_B), np.cos(PH_B)
    sa_b, ca_b = np.sin(AZ_B), np.cos(AZ_B)
    ry_b = np.where(ca_b >= 0.0, 11.75, 12.15)
    keel_b = 1.45 * (np.clip(1.0 - np.abs(AZ_B) / 0.14, 0.0, 1.0) ** 1.35)
    visor_flare = 1.45 * (VB ** 1.8) * np.exp(-((AZ_B / 0.65) ** 2))
    pts_brow = np.stack([
        O[0] + (rx * sp_b + 0.52 + 0.35 * visor_flare) * sa_b,
        O[1] + (ry_b * sp_b + 0.58 + visor_flare + 0.55 * keel_b) * ca_b,
        O[2] + 2.05 + rz * cp_b + 0.55 * keel_b * np.maximum(0.15, cp_b),
    ], axis=-1)
    nrm_brow = unit(pts_brow - (O + np.array([0.0, 0.0, 1.0])))
    create_grid_surface(
        "PG_HP_Helm_BrowReinforce", pts_brow, col, mat_name="HP_BlackenedSteel",
        wrap_u=False, crease_u=(Nu_br // 2,), crease_val=0.92,
        solidify_mm=3.8, solidify_offset=-1.0, subsurf=2, bevel_mm=1.2, ref_outward_ue=nrm_brow,
    )
    # Antique-bronze sculpted borders along upper scalloped peak & lower brow visor edge + perimeter rivets!
    create_bronze_trim_band("PG_HP_Helm_BrowTopTrim", pts_brow[:, 0, :], nrm_brow[:, 0, :], col, width_cm=0.52, thick_cm=0.20, rivet_count=9, rivet_r_cm=0.17)
    create_bronze_trim_band("PG_HP_Helm_BrowBotTrim", pts_brow[:, -1, :], nrm_brow[:, -1, :], col, width_cm=0.58, thick_cm=0.22)

    # ------------------------------------------------------------------
    # 3. SEPARATE POINTED GOTHIC BEVOR FACEPLATE WITH REAL CUT-THROUGH OCULAR SLIT & 6 REAL CUT-THROUGH BREATHING SLOTS!
    #    - Look at Concept_V3.jpg Helmet Close-Up: razor-sharp V-prow chin, 6 tall narrow open vertical slots
    #      separated by crisp chamfered steel bars, rolled antique-bronze chin flange & temple pivot rosettes!
    # ------------------------------------------------------------------
    # Construct exact faceplate surface evaluator (u in [-1, 1] -> az, v in [0, 1] -> ocular lip to flared chin rim)
    def eval_bevor(u_arr, v_arr):
        az = u_arr * (0.58 * np.pi)
        # Sharp forward Gothic prow tapering cleanly down to pointed chin keel
        prow = 3.25 * ((1.0 - 0.58 * np.abs(u_arr)) ** 1.30) * (1.0 - 0.16 * v_arr)
        keel = 1.05 * (np.clip(1.0 - np.abs(u_arr) / 0.14, 0.0, 1.0) ** 1.35)
        # Flared outward rolled neck/chin lip at bottom (v -> 1.0) just like V3 Close-Up!
        chin_flare = 0.85 * smoothstep((v_arr - 0.78) / 0.22) * np.exp(-((az / 0.78) ** 2))
        z_top = O[2] - 1.35 - 0.55 * np.exp(-((az / 0.36) ** 2))
        z_bot = O[2] - 12.15 - 1.85 * np.exp(-((az / 0.32) ** 2)) + 2.65 * (np.abs(u_arr) ** 1.65)
        z = z_top * (1.0 - v_arr) + z_bot * v_arr
        r_x = 10.75 * (1.0 - 0.16 * v_arr) + 0.45 * chin_flare
        r_y = 12.25 * (1.0 - 0.10 * v_arr) + prow + keel + chin_flare
        p = np.stack([O[0] + r_x * np.sin(az), O[1] + r_y * np.cos(az), z], axis=-1)
        n = unit(np.stack([np.sin(az), np.cos(az), np.full_like(az, -0.15)], axis=-1))
        return p, n

    # Build faceplate mesh with 6 REAL OPEN VERTICAL SLOTS (omitting quad faces inside the 6 slot windows so
    # SOLIDIFY + BEVEL automatically creates 6 razor-sharp chamfered recessed breathing cutouts!!):
    # U-grid aligned exactly to the 6 breathing slots (3 left, 3 right: |u| in [0.09..0.14], [0.21..0.26], [0.33..0.38]!)
    u_pos = np.array([
        0.00, 0.045, 0.090, 0.140, 0.175,
        0.210, 0.260, 0.295,
        0.330, 0.380, 0.440, 0.520, 0.620, 0.740, 0.870, 1.000,
    ], dtype=np.float64)
    u_full = np.concatenate([-u_pos[:0:-1], u_pos])
    v_full = np.array([0.00, 0.06, 0.14, 0.22, 0.34, 0.48, 0.62, 0.74, 0.80, 0.88, 0.94, 1.00], dtype=np.float64)
    UU, VV = np.meshgrid(u_full, v_full, indexing="ij")
    pts_bv, nrm_bv = eval_bevor(UU, VV)
    P_bv_bl = ue_to_bl(pts_bv)
    Nu_bv, Nv_bv = len(u_full), len(v_full)

    slot_ranges_u = [(0.090, 0.140), (0.210, 0.260), (0.330, 0.380)]

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("UVMap")
    cr_l = bm.edges.layers.float.new("crease_edge")
    verts_bv = [[bm.verts.new(tuple(P_bv_bl[i, j])) for j in range(Nv_bv)] for i in range(Nu_bv)]
    for i in range(Nu_bv - 1):
        u_mid = 0.5 * abs(u_full[i] + u_full[i + 1])
        in_slot_u = any(lo + 1e-4 < u_mid < hi - 1e-4 for lo, hi in slot_ranges_u)
        for j in range(Nv_bv - 1):
            v_mid = 0.5 * (v_full[j] + v_full[j + 1])
            # Cut 6 genuine open Gothic ventilation slots spanning v in [0.14 .. 0.80]!
            if in_slot_u and (0.145 < v_mid < 0.795):
                continue
            f = bm.faces.new((verts_bv[i][j], verts_bv[i + 1][j], verts_bv[i + 1][j + 1], verts_bv[i][j + 1]))
            for lp, (iu, jv) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv_l].uv = ((u_full[iu] + 1.0) * 0.5, v_full[jv])

    # Crease central chin prow keel + every open breathing slot boundary edge so SubD keeps razor-crisp Gothic slots!
    i_center = int(np.argmin(np.abs(u_full)))
    for j in range(Nv_bv - 1):
        e = bm.edges.get((verts_bv[i_center][j], verts_bv[i_center][j + 1]))
        if e is not None:
            e[cr_l] = 0.94
    for e in bm.edges:
        if e.is_boundary:
            e[cr_l] = 0.86

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Ensure outward (+Y_ue = -Y_bl) on center front face
    bm.faces.ensure_lookup_table()
    if bm.faces:
        mid_f = min(bm.faces, key=lambda f: abs(f.calc_center_median().x))
        mid_f.normal_update()
        if mid_f.normal.y > 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

    me_bv = bpy.data.meshes.new("PG_HP_Helm_BevorFaceplate")
    bm.to_mesh(me_bv)
    bm.free()
    obj_bv = bpy.data.objects.new("PG_HP_Helm_BevorFaceplate", me_bv)
    finalize_hp_object(obj_bv, "HP_BlackenedSteel", col, solidify_mm=4.2, solidify_offset=-1.0, subsurf=2, bevel_mm=1.15)

    # Ornate antique-bronze trim bands along upper ocular rim & flared lower chin/neck flange + temple pivot rosettes!
    create_bronze_trim_band("PG_HP_Helm_VisorLowerLip", pts_bv[:, 0, :], nrm_bv[:, 0, :], col, width_cm=0.52, thick_cm=0.22)
    create_bronze_trim_band("PG_HP_Helm_ChinFlangeTrim", pts_bv[:, -1, :], nrm_bv[:, -1, :], col, width_cm=0.72, thick_cm=0.26, rivet_count=9, rivet_r_cm=0.18)
    # Ornate sculpted cheek/temple visor pivot rosettes (3-tiered bronze boss matching V3 Close-Up!)
    for sgn, lbl in ((1.0, "L"), (-1.0, "R")):
        pv = O + np.array([sgn * 10.85, -0.35, -1.25])
        n_pv = np.array([sgn, 0.0, 0.0])
        add_rivet_batch(f"PG_HP_Helm_PivotBase_{lbl}", [pv], [n_pv], col, radius_cm=1.05, height_cm=0.42, mat_name="HP_AntiqueBronze")
        add_rivet_batch(f"PG_HP_Helm_PivotCap_{lbl}", [pv + n_pv * 0.34], [n_pv], col, radius_cm=0.54, height_cm=0.38, mat_name="HP_AntiqueBronze")

    # Pitch-black shadowed inner cavity cylinder behind ocular slit & 6 real cut-through ventilation slots!
    AZ_I, VI = np.meshgrid(np.linspace(-np.pi, np.pi, 36, endpoint=False), np.linspace(0.0, 1.0, 12), indexing="ij")
    pts_in = np.stack([
        O[0] + 9.2 * np.sin(AZ_I),
        O[1] + 10.6 * np.cos(AZ_I),
        (O[2] + 3.5) * (1.0 - VI) + (O[2] - 11.8) * VI,
    ], axis=-1)
    create_grid_surface("PG_HP_Helm_DarkInterior", pts_in, col, mat_name="HP_ShadowCavity", wrap_u=True, solidify_mm=2.0, subsurf=1, bevel_mm=0.0)

    # ------------------------------------------------------------------
    # 4. REAL 3D INTERLOCKING 4-IN-1 RIVETED STEEL CHAINMAIL NECK AVENTAIL (Exact V3 Close-Up!)
    # ------------------------------------------------------------------
    AZ_A, VA = np.meshgrid(np.linspace(-np.pi, np.pi, 48, endpoint=False), np.linspace(0.0, 1.0, 16), indexing="ij")
    z_a0 = O[2] - 9.2 - 1.4 * np.exp(-((AZ_A / 0.55) ** 2))
    z_a1 = O[2] - 20.6 - 1.2 * np.exp(-((AZ_A / 0.72) ** 2))
    Z_A = z_a0 * (1.0 - VA) + z_a1 * VA
    rx_a = 7.5 + 3.2 * (VA ** 1.15) + 0.22 * np.sin(8.0 * AZ_A) * VA
    ry_a = 8.1 + 2.8 * (VA ** 1.15) + 0.18 * np.cos(6.0 * AZ_A) * VA
    pts_av = np.stack([O[0] + rx_a * np.sin(AZ_A), O[1] - 0.45 + ry_a * np.cos(AZ_A), Z_A], axis=-1)
    nrm_av = unit(np.stack([np.sin(AZ_A), np.cos(AZ_A), np.full_like(AZ_A, 0.25)], axis=-1))
    create_3d_chainmail_surface(
        "PG_HP_Helm_ChainmailAventail", pts_av, nrm_av, col,
        ring_radius_cm=0.46, wire_radius_cm=0.125, spacing_u_cm=0.66, spacing_v_cm=0.56, wrap_u=True,
    )

    # ------------------------------------------------------------------
    # 5. SCULPTED TIERED ANTIQUE-BRONZE PLUME SOCKET + 38 ORGANICALLY CURLED WEATHERED ASH-GREY FEATHERS!
    #    Matched 1:1 to Concept_V3.jpg Helmet Close-Up & Turnaround Side/Back!
    # ------------------------------------------------------------------
    sock_base = O + np.array([0.0, -5.5, 13.0], dtype=np.float64)
    sock_ax = unit(np.array([0.0, -0.52, 0.85], dtype=np.float64))
    sock_b1 = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    sock_b2 = unit(np.cross(sock_ax, sock_b1))

    # Tiered fluted antique-bronze crest socket with double beaded collars & flared petal lip
    sock_prof = [
        (1.65, -1.0), (1.92, 0.0), (1.58, 0.55), (1.36, 1.45),
        (1.74, 2.05), (1.56, 2.55), (1.88, 3.05), (1.52, 3.35),
    ]
    ang_s = np.linspace(0.0, 2.0 * np.pi, 24, endpoint=False)
    flute_s = 1.0 + 0.06 * np.cos(12.0 * ang_s)
    rings_s = []
    for rv, zv in sock_prof:
        rings_s.append(sock_base + zv * sock_ax + (rv * flute_s)[:, None] * (np.cos(ang_s)[:, None] * sock_b1 + np.sin(ang_s)[:, None] * sock_b2))
    P_sock = np.stack(rings_s, axis=1)
    N_sock = np.broadcast_to(unit(np.cos(ang_s)[:, None] * sock_b1 + np.sin(ang_s)[:, None] * sock_b2)[:, None, :], P_sock.shape).copy()
    create_grid_surface(
        "PG_HP_Helm_PlumeSocket", P_sock, col, mat_name="HP_AntiqueBronze",
        wrap_u=True, solidify_mm=2.4, solidify_offset=-1.0, subsurf=2, bevel_mm=0.6, ref_outward_ue=N_sock,
    )

    # 42 Lush Layered, Deeply Wind-Notched Weathered Ash-Grey Feather Plumes (1:1 Concept_V3.jpg Helmet Close-Up & Side View!)
    plume_root = sock_base + 1.85 * sock_ax
    rng = np.random.default_rng(20261222)
    plume_tiers = [
        # (count, spread_x, length_cm, arch_h, drop_cm, half_w_cm)
        (12, 2.2, 29.5, 11.2, 22.0, 1.65),  # Tall sweeping outer ostrich arch plumes
        (16, 4.8, 27.5,  8.0, 26.8, 1.60),  # Full cascading mid plumes with feathery layered depth
        (14, 3.8, 23.5,  5.0, 28.2, 1.45),  # Lower sweeping nape wisps
    ]
    f_idx = 0
    for t_i, (cnt, sp_x, base_len, base_arch, base_drop, base_hw) in enumerate(plume_tiers):
        for k in range(cnt):
            frac = (k / max(cnt - 1, 1)) * 2.0 - 1.0
            c_fac = math.cos(frac * 0.44 * math.pi)
            L_f = base_len * (0.82 + 0.26 * c_fac) + float(rng.uniform(-2.6, 2.8))
            H_f = base_arch * (0.80 + 0.24 * c_fac) + float(rng.uniform(-1.1, 1.2))
            D_f = base_drop * (0.85 + 0.18 * (1.0 - c_fac)) + float(rng.uniform(-2.2, 2.6))
            hw = base_hw * float(rng.uniform(0.84, 1.18))

            Nv_f = 20
            t = np.linspace(0.0, 1.0, Nv_f)
            # Sweeping wind-tossed organic plume S-curve emerging from bronze socket, fanning & curling delicately at tips!
            curl_x = (frac * 3.2 + float(rng.uniform(-2.4, 2.4))) * (t ** 1.9)
            curl_y = float(rng.uniform(-3.6, 1.8)) * (t ** 2.0)
            curl_z = float(rng.uniform(-1.4, 1.6)) * np.sin(np.pi * t)
            y_c = -L_f * (0.62 * t + 0.26 * np.sin(0.82 * np.pi * t)) + curl_y
            z_c = H_f * np.sin(np.pi * (t ** 0.70)) - D_f * (t ** 1.90) + curl_z
            x_c = frac * (0.28 + sp_x * (np.sin(np.pi * (t ** 0.66)) ** 0.78)) + curl_x
            spine = plume_root + np.stack([x_c, y_c, z_c], axis=-1)

            tang = np.zeros_like(spine)
            tang[1:-1] = spine[2:] - spine[:-2]
            tang[0] = spine[1] - spine[0]
            tang[-1] = spine[-1] - spine[-2]
            tang = unit(tang)
            roll = frac * 0.72 + float(rng.uniform(-0.38, 0.38))
            side_hint = np.array([math.cos(roll), 0.18 * math.sin(roll), -0.46 * math.sin(roll)])
            f_lat = unit(side_hint - tang * (tang @ side_hint)[:, None])
            f_nrm = unit(np.cross(f_lat, tang))

            create_organic_feather_hp(
                f"PG_HP_Helm_Plume_{t_i}_{k:02d}", spine, f_lat, f_nrm, hw, col,
                mat_name="HP_GreyPlume", seed=20261222 + f_idx * 41,
            )
            f_idx += 1

    print(f"SCULPTED 01_Helmet_HP: objects={len(col.objects)}", flush=True)
    return col
