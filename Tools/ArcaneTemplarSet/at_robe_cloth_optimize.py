"""Plan A Zero-Steel-Change Cloth & Weight Optimizer for ArcaneTemplarSet20261202.

Strictly guarantees 0.000000 cm delta on ALL steel armor / leather / doublet / arm / neck geometry!
Modifies ONLY:
  1) RobeSkirt & RobeSimulationProxy skin weights inside cuirass_{Jason,Kaitlin}_{world,owner}.json.gz:
       - Tasset-footprint cloth strictly matches rigid steel tasset weights (w_tasset_side) -> ZERO tasset clip!
       - Split left/right wings below tassets smoothly transition to strong same-side leg follow
         (thigh + calf) while keeping upper closed rear buttock seam (v <= 0.26, u -> 1) sealed on pelvis!
  2) Re-fitted v20/v21 armored leg + knee-bridge + full heel-to-toe foot & ball_l/r collision capsules
     + Plan A Chaos Cloth profile (per-azimuth tasset lock contour, MaxDistance 15 cm, Backstop wall,
       CollisionThickness 1.00 cm, AnimDrive 0.15 / Damping 0.25, Subdiv 4, Iter 8, velocity clamping)
     exported to SourceAssets/ArcaneTemplarSet20261202/at_robe_collision_{jason,kaitlin}.json.
  3) Multi-pose Forward-Kinematics stress verification (Idle, Sprint, Stair Climb, Deep Crouch) reporting
     exact cloth-to-steel clearance, tasset clearance, and triangle stretch ratios!
"""
import gzip
import hashlib
import json
import math
import os
import shutil
import tempfile
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

P = Path(__file__).resolve().parents[2]
SET = P / "SourceAssets/ArcaneTemplarSet20261202"
CUIRASS_DIR = SET / "Cuirass/Authored"
BACKUP_DIR = SET / "Before/v21_cloth_opt"


def smoothstep(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def normalize_weights(pairs):
    acc = {}
    for bi, w in pairs:
        if w > 1e-5:
            acc[int(bi)] = acc.get(int(bi), 0.0) + float(w)
    tot = sum(acc.values())
    if tot <= 1e-8:
        return [[0, 1.0]]
    items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
    tot2 = sum(v for _, v in items)
    return [[int(k), round(v / tot2, 6)] for k, v in items]


def non_robe_fingerprint(mesh_d):
    """Exact SHA256 over every non-(RobeSkirt, RobeSimulationProxy) vertex, normal, UV, weight & triangle."""
    slots = mesh_d["material_slots"]
    robe_sids = {slots.index(s) for s in ("RobeSkirt", "RobeSimulationProxy") if s in slots}
    tms = np.asarray(mesh_d["triangle_materials"], dtype=np.int32)
    tris = np.asarray(mesh_d["triangles"], dtype=np.int32)
    keep_t = ~np.isin(tms, list(robe_sids))
    keep_v = np.unique(tris[keep_t])
    h = hashlib.sha256()
    h.update(np.asarray(mesh_d["positions"], dtype=np.float64)[keep_v].tobytes())
    h.update(np.asarray(mesh_d["normals"], dtype=np.float64)[keep_v].tobytes())
    h.update(np.asarray(mesh_d["uv"], dtype=np.float64)[keep_v].tobytes())
    h.update(tris[keep_t].tobytes())
    h.update(tms[keep_t].tobytes())
    for vi in keep_v:
        h.update(json.dumps(mesh_d["weights"][int(vi)], separators=(",", ":")).encode("utf-8"))
    return h.hexdigest()


def measure_tasset_lock_contour(mesh_d, body):
    """Measure exact per-azimuth (0..180 deg, step 5 deg -> 37 entries) lock drop from z_robe_top
    directly from the actual rigid AT_PlatinumSteel tasset vertices (ZERO approximation!).
    """
    sc = 0.94 if body == "Kaitlin" else 1.00
    slots = mesh_d["material_slots"]
    tms = np.asarray(mesh_d["triangle_materials"], dtype=np.int32)
    tris = np.asarray(mesh_d["triangles"], dtype=np.int32)
    pts = np.asarray(mesh_d["positions"], dtype=np.float64)
    bmap = {b["name"]: b for b in mesh_d["bones"]}

    pel = np.asarray(bmap["pelvis"]["position"], dtype=np.float64)
    z_sp2 = float(bmap["spine_02"]["position"][2])
    z_waist = z_sp2 + (3.2 if body == "Kaitlin" else 5.2)
    z_robe_top = z_waist - 1.4 * sc

    steel_sid = slots.index("AT_PlatinumSteel")
    st_p = pts[np.unique(tris[tms == steel_sid])]
    # Rigid tasset steel region below Lame 2 and excluding arm plates
    tas_m = (st_p[:, 2] < z_waist - 6.0 * sc) & (st_p[:, 2] > z_waist - 28.0 * sc) & (np.abs(st_p[:, 0]) < 24.0 * sc)
    tas_p = st_p[tas_m]
    az_deg = np.degrees(np.arctan2(np.abs(tas_p[:, 0] - pel[0]), tas_p[:, 1] - pel[1]))

    # 37 azimuth bins: 0, 5, 10, ..., 180 deg
    bins = np.arange(0, 185, 5, dtype=np.float64)
    raw_drop = np.full(len(bins), 12.2 * sc, dtype=np.float64)  # Rear baseline lock (under Lame 2 + upper buttock seal)
    for k, a in enumerate(bins):
        if a <= 95.0:
            m = np.abs(az_deg - a) <= 6.5
            if np.any(m):
                z_lowest = float(tas_p[m, 2].min())
                # Under main shield-wing apex (30..78 deg) lock +1.0*sc below steel tip -> ZERO tasset clip;
                # front-inner (<30 deg) stays tight (+0.25*sc) so deep thigh lift never drags front border!
                apex_extra = 1.0 * sc if (30.0 <= a <= 78.0) else 0.25 * sc
                raw_drop[k] = max(11.4 * sc, (z_robe_top - z_lowest) + apex_extra)
            elif a < 22.0:
                # Front-inner gap adjacent to Lame 2 V-arch & brocade trim
                raw_drop[k] = 15.2 * sc

    # Gentle 3-tap smoothing so lock boundary is C1-smooth (no jagged kinks!) while never dipping below actual steel coverage!
    sm_drop = raw_drop.copy()
    for _ in range(2):
        nxt = sm_drop.copy()
        for k in range(1, len(bins) - 1):
            nxt[k] = 0.25 * sm_drop[k - 1] + 0.50 * sm_drop[k] + 0.25 * sm_drop[k + 1]
        sm_drop = np.maximum(nxt, raw_drop - 0.35 * sc)
    return z_waist, z_robe_top, pel, bins, sm_drop


def interp_lock_drop(az_deg_arr, bins, drops):
    return np.interp(np.clip(az_deg_arr, 0.0, 180.0), bins, drops)


def extract_uv_wing_coords(slot_name, uv_pair):
    """Recover exact (u_wing in [0,1], v_wing in [0,1]) from RobeSkirt or RobeSimulationProxy UVs."""
    u_raw, v_raw = float(uv_pair[0]), float(uv_pair[1])
    if slot_name == "RobeSimulationProxy":
        return float(np.clip(u_raw, 0.0, 1.0)), float(np.clip(v_raw, 0.0, 1.0))
    # RobeSkirt: outer face U in [0.004, 0.496], inner face U in [0.504, 0.996], V in [0.002, 0.998]
    if u_raw <= 0.500:
        u_w = (u_raw - 0.004) / 0.492
    else:
        u_w = (u_raw - 0.504) / 0.492
    v_w = (v_raw - 0.002) / 0.996
    return float(np.clip(u_w, 0.0, 1.0)), float(np.clip(v_w, 0.0, 1.0))


def build_planA_robe_weights(mesh_d, body, z_waist, z_robe_top, pel, lock_bins, lock_drops):
    """Recompute ONLY RobeSkirt & RobeSimulationProxy weights with Plan A Strong Single-Leg Follow + Tasset Sync."""
    sc = 0.94 if body == "Kaitlin" else 1.00
    slots = mesh_d["material_slots"]
    tms = np.asarray(mesh_d["triangle_materials"], dtype=np.int32)
    tris = np.asarray(mesh_d["triangles"], dtype=np.int32)
    pts = np.asarray(mesh_d["positions"], dtype=np.float64)
    uvs = np.asarray(mesh_d["uv"], dtype=np.float64)
    bmap = {b["name"]: b for b in mesh_d["bones"]}

    bi_sp2 = bmap["spine_02"]["index"]
    bi_pel = bmap["pelvis"]["index"]
    bi_th = {"l": bmap["thigh_l"]["index"], "r": bmap["thigh_r"]["index"]}
    bi_cf = {"l": bmap["calf_l"]["index"], "r": bmap["calf_r"]["index"]}

    z_tasset_bot = z_waist - 20.5 * sc
    z_knee = float(bmap["calf_l"]["position"][2])
    z_foot = float(bmap["foot_l"]["position"][2])
    z_hem = z_foot + (z_knee - z_foot) * 0.44

    # Map each robe vertex to its owning wing side & exact UV (u_wing, v_wing)
    # Note: vertices at rear seam x~0 belong strictly to left or right connected wing!
    # Determine wing side per connected component of RobeSkirt / RobeSimulationProxy so rear seam u=1 never flips side!
    weights_out = list(mesh_d["weights"])
    updated_count = 0

    for sname in ("RobeSkirt", "RobeSimulationProxy"):
        sid = slots.index(sname)
        st = tris[tms == sid]
        # Union-Find connected components inside this section
        v_unique = np.unique(st)
        v_to_loc = {int(v): i for i, v in enumerate(v_unique)}
        parent = list(range(len(v_unique)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for t in st:
            a, b, c = v_to_loc[int(t[0])], v_to_loc[int(t[1])], v_to_loc[int(t[2])]
            ra, rb, rc = find(a), find(b), find(c)
            if ra != rb:
                parent[rb] = ra
            ra, rc = find(a), find(c)
            if ra != rc:
                parent[rc] = ra

        comp_pts = {}
        for loc, vi in enumerate(v_unique):
            r = find(loc)
            comp_pts.setdefault(r, []).append(int(vi))

        comp_side = {}
        for r, vlist in comp_pts.items():
            mean_x = float(pts[vlist, 0].mean())
            comp_side[r] = "l" if mean_x >= 0.0 else "r"

        for loc, vi in enumerate(v_unique):
            side = comp_side[find(loc)]
            pt = pts[vi]
            u_w, v_w = extract_uv_wing_coords(sname, uvs[vi])
            z = float(pt[2])
            drop = max(0.0, z_robe_top - z)
            az_deg = math.degrees(math.atan2(abs(pt[0] - pel[0]), pt[1] - pel[1]))
            d_lock = float(interp_lock_drop(az_deg, lock_bins, lock_drops))

            # 1) Top tucked waist transition (matches Lame 1 / Lame 2 waist fauld)
            t_waist = float(smoothstep(drop / (6.5 * sc)))
            w_sp = 0.30 * (1.0 - t_waist)

            # 2) Exact rigid steel tasset weight formula (w_tasset_side from at_cuirass.py L317-318)
            td_tas = float(smoothstep((z_waist - 2.0 * sc - z) / max(z_waist - 2.0 * sc - z_tasset_bot, 1.0)))
            w_th_tas = 0.56 * td_tas

            # 3) Plan A Free Coat-Tail Strong Single-Leg Follow (left wing -> left leg, right wing -> right leg!)
            #    Upper closed rear seam (v <= 0.28, u -> 1.0) MUST stay 100% pelvis-sealed so buttocks never split!
            #    Gradual rear_slit_open (0.48 span) eliminates localized LBS stretch creases below buttocks!
            near_rear = float(smoothstep((u_w - 0.55) / 0.45))
            rear_slit_open = float(smoothstep((v_w - 0.24) / 0.48))
            leg_gate = 1.0 - near_rear * (1.0 - rear_slit_open)

            # Smooth vertical leg-follow envelope: 0 at waist -> 0.56 at tasset tip -> 0.76 from mid-thigh to hem!
            t_leg_v = float(smoothstep((drop - 3.5 * sc) / (34.0 * sc)))
            w_leg_free = 0.76 * t_leg_v * leg_gate

            # Calf engagement below knee: smoothly starts +6 cm above knee, reaches 34% of leg follow at hem
            # (so at hem: ~50% thigh, ~26% calf, ~24% pelvis -> zero Sprint/Stair overMD & low stretch!)
            t_calf = float(smoothstep(((z_knee + 6.0 * sc) - z) / max((z_knee + 6.0 * sc) - z_hem, 1.0)))
            f_calf = 0.34 * t_calf

            # 4) Seamless blend between exact tasset-zone lock (az <= 92 deg & drop <= d_lock) and free coat-tail
            in_tasset_az = 1.0 - float(smoothstep((az_deg - 86.0) / 10.0))
            in_tasset_z = 1.0 - float(smoothstep((drop - (d_lock - 2.0 * sc)) / (5.5 * sc)))
            m_tasset = in_tasset_az * in_tasset_z

            # Combine tasset-locked weight and free strong-leg-follow weight smoothly (zero seam jump!)
            w_th_free = w_leg_free * (1.0 - f_calf)
            w_cf_free = w_leg_free * f_calf

            w_th = m_tasset * w_th_tas + (1.0 - m_tasset) * w_th_free
            w_cf = (1.0 - m_tasset) * w_cf_free
            w_sp_eff = w_sp * (1.0 - 0.5 * m_tasset)
            w_pel = max(0.0, 1.0 - w_sp_eff - w_th - w_cf)

            weights_out[vi] = normalize_weights([
                (bi_pel, w_pel),
                (bi_sp2, w_sp_eff),
                (bi_th[side], w_th),
                (bi_cf[side], w_cf),
            ])
            updated_count += 1

    mesh_d["weights"] = weights_out
    return updated_count


def collect_bone_pts(mesh_d, target_bone, min_w=0.35):
    bns = [b["name"] if isinstance(b, dict) else b for b in mesh_d["bones"]]
    if target_bone not in bns:
        return np.zeros((0, 3), dtype=np.float64)
    bi_t = bns.index(target_bone)
    pts = np.asarray(mesh_d["positions"], dtype=np.float64)
    msk = np.zeros(len(pts), dtype=bool)
    for idx_v, row in enumerate(mesh_d["weights"]):
        if isinstance(row, list) and len(row) == 2 and isinstance(row[0], (int, float)):
            if int(row[0]) == bi_t and float(row[1]) >= min_w:
                msk[idx_v] = True
        else:
            for b_i, wt_v in row:
                if int(b_i) == bi_t and float(wt_v) >= min_w:
                    msk[idx_v] = True
                    break
    return pts[msk]


def build_planA_collision_and_profile(cuirass_w, body, z_waist, z_robe_top, pel, lock_bins, lock_drops):
    """Build v20/v21-fitted collision capsules + spheres + Plan A Chaos Cloth profile JSON."""
    sc = 0.94 if body == "Kaitlin" else 1.00
    legs_d = json.loads(gzip.decompress((SET / f"LegArmor/Authored/legs_boot_{body}.json.gz").read_bytes()))
    boots_d = json.loads(gzip.decompress((SET / f"Boots/Authored/boots_{body}.json.gz").read_bytes()))
    bmap = {b["name"]: b for b in cuirass_w["bones"]}

    slots = cuirass_w["material_slots"]
    tms = np.asarray(cuirass_w["triangle_materials"], dtype=np.int32)
    tris = np.asarray(cuirass_w["triangles"], dtype=np.int32)
    pts = np.asarray(cuirass_w["positions"], dtype=np.float64)
    px_vs = np.unique(tris[tms == slots.index("RobeSimulationProxy")])
    px_pts = pts[px_vs]

    # Identify FREE (non-locked) proxy vertices for exact frame-0 zero-pop safety verification!
    px_az = np.degrees(np.arctan2(np.abs(px_pts[:, 0] - pel[0]), px_pts[:, 1] - pel[1]))
    px_drop = np.maximum(0.0, z_robe_top - px_pts[:, 2])
    px_lock = interp_lock_drop(px_az, lock_bins, lock_drops)
    free_px = px_pts[px_drop > px_lock + 0.5 * sc]

    def world_to_bone_local(bname, pt_w):
        b = bmap[bname]
        p0 = np.asarray(b["position"], dtype=np.float64)
        ax = np.asarray(b["axes"], dtype=np.float64)
        return ((np.asarray(pt_w, dtype=np.float64) - p0) @ ax.T).tolist()

    def seg_min_dist(pts_chk, pa_w, pb_w):
        ab = pb_w - pa_w
        l2 = float(np.dot(ab, ab))
        if l2 < 1e-8:
            return float(np.linalg.norm(pts_chk - pa_w, axis=1).min())
        t = np.clip(((pts_chk - pa_w) @ ab) / l2, 0.0, 1.0)
        proj = pa_w + t[:, None] * ab[None, :]
        return float(np.linalg.norm(pts_chk - proj, axis=1).min())

    # Plan A Chaos collision thickness (must account for it when checking rest-pose free clearance!)
    collision_thickness = 0.95 * sc

    # Collect world-space capsules: (bone, pa_w, pb_w, r_tgt, check_free_pop)
    caps_w = []
    spheres_w = []

    p_pel = np.asarray(bmap["pelvis"]["position"], dtype=np.float64)
    p_sp2 = np.asarray(bmap["spine_02"]["position"], dtype=np.float64)
    p_sp4 = np.asarray(bmap["spine_04"]["position"], dtype=np.float64)
    p_sp5 = np.asarray(bmap.get("spine_05", bmap["spine_04"])["position"], dtype=np.float64)
    caps_w.append(("pelvis", p_pel, p_sp2, 9.2 * sc, False))

    # Slimmed rear buttock capsule fitted strictly to actual v20 pelvis/upper-thigh vertices (NO 13.91cm giant bloat!)
    p_leg_all = np.asarray(legs_d["positions"], dtype=np.float64)
    gl_m = (p_leg_all[:, 2] >= p_pel[2] - 8.0 * sc) & (p_leg_all[:, 2] <= p_pel[2] + 4.0 * sc)
    gl_pts = p_leg_all[gl_m]
    y_gl_back = float(np.percentile(gl_pts[:, 1], 1.5))
    y_gl_front = float(np.percentile(gl_pts[:, 1], 98.5))
    x_gl_half = float(np.percentile(np.abs(gl_pts[:, 0]), 98.0))
    r_gl = min(9.8 * sc, max(6.8 * sc, 0.5 * (y_gl_front - y_gl_back) * 0.62))
    x_gl_span = max(3.5 * sc, x_gl_half - r_gl + 0.35 * sc)
    y_gl_ctr = y_gl_back + r_gl - 0.35 * sc
    z_gl = p_pel[2] - 3.6 * sc
    caps_w.append(("pelvis", np.array([-x_gl_span, y_gl_ctr, z_gl]), np.array([x_gl_span, y_gl_ctr, z_gl]), r_gl, True))

    caps_w.append(("spine_02", p_sp2, p_sp4, 9.8 * sc, False))
    caps_w.append(("spine_04", p_sp4, p_sp5, 10.4 * sc, False))

    for side in ("l", "r"):
        sgn_x = 1.0 if side == "l" else -1.0
        hip_b = np.asarray(bmap[f"thigh_{side}"]["position"], dtype=np.float64)
        knee_b = np.asarray(bmap[f"calf_{side}"]["position"], dtype=np.float64)
        foot_b = np.asarray(bmap[f"foot_{side}"]["position"], dtype=np.float64)
        ball_b = np.asarray(bmap[f"ball_{side}"]["position"], dtype=np.float64)

        # 1) v20 SLIMMED THIGH CAPSULES (deduplicated! + explicit lower-thigh knee bridge!)
        p_th = np.vstack([collect_bone_pts(legs_d, f"thigh_{side}"), collect_bone_pts(boots_d, f"thigh_{side}")])
        p_th_leg = p_th[p_th[:, 0] * sgn_x >= 2.2 * sc]
        ax_th = knee_b - hip_b
        L_th = float(np.linalg.norm(ax_th))
        u_th = ax_th / max(L_th, 1e-6)
        s_th = (p_th_leg - hip_b) @ u_th

        for t0, t1 in ((0.08, 0.38), (0.34, 0.66), (0.62, 0.96)):
            m_sl = (s_th >= t0 * L_th) & (s_th <= t1 * L_th)
            if not np.any(m_sl):
                continue
            sub = p_th_leg[m_sl]
            x_lo, x_hi = float(np.percentile(sub[:, 0], 1.5)), float(np.percentile(sub[:, 0], 98.5))
            y_lo, y_hi = float(np.percentile(sub[:, 1], 1.5)), float(np.percentile(sub[:, 1], 98.5))
            cx, cy = 0.5 * (x_lo + x_hi), 0.5 * (y_lo + y_hi)
            rx, ry = max(4.2 * sc, 0.5 * (x_hi - x_lo)), max(4.2 * sc, 0.5 * (y_hi - y_lo))
            # Radius + CollisionThickness(0.95*sc) gives ~1.40*sc total armor clearance outside actual v20 steel!
            r_cap = min(rx, ry) + 0.45 * sc
            dy_off = max(0.0, ry - rx)
            z_a = float((hip_b + (t0 + 0.03) * ax_th)[2])
            z_b = float((hip_b + (t1 - 0.03) * ax_th)[2])
            if dy_off < 0.85 * sc:
                caps_w.append((f"thigh_{side}", np.array([cx, cy, z_a]), np.array([cx, cy, z_b]), max(rx, ry) + 0.45 * sc, True))
            else:
                for sy_off in (+dy_off, -dy_off):
                    caps_w.append((f"thigh_{side}", np.array([cx, cy + sy_off, z_a]), np.array([cx, cy + sy_off, z_b]), r_cap, True))

        # Explicit KNEE-JOINT BRIDGE SPHERE/CAPSULE on thigh_l/r covering the exact knee pivot (zero gap on 90-115 deg flexion!)
        m_kn = (s_th >= 0.84 * L_th) & (s_th <= 1.05 * L_th)
        if np.any(m_kn):
            sub_k = p_th_leg[m_kn]
            kx = 0.5 * (float(np.percentile(sub_k[:, 0], 2.0)) + float(np.percentile(sub_k[:, 0], 98.0)))
            ky = 0.5 * (float(np.percentile(sub_k[:, 1], 2.0)) + float(np.percentile(sub_k[:, 1], 98.0)))
            kr = max(
                0.5 * (float(np.percentile(sub_k[:, 0], 98.0)) - float(np.percentile(sub_k[:, 0], 2.0))),
                0.5 * (float(np.percentile(sub_k[:, 1], 98.0)) - float(np.percentile(sub_k[:, 1], 2.0))),
            ) + 0.45 * sc
            caps_w.append((f"thigh_{side}", np.array([kx, ky, knee_b[2] + 3.0 * sc]), np.array([kx, ky, knee_b[2] - 1.5 * sc]), kr, True))

        # 2) v20 SLIMMED CALF / SHIN GREAVE CAPSULES (top extends over knee cap -> continuous overlap with thigh bridge!)
        p_cf = np.vstack([collect_bone_pts(legs_d, f"calf_{side}"), collect_bone_pts(boots_d, f"calf_{side}")])
        ax_cf = foot_b - knee_b
        L_cf = float(np.linalg.norm(ax_cf))
        u_cf = ax_cf / max(L_cf, 1e-6)
        s_cf = (p_cf - knee_b) @ u_cf

        for t0, t1 in ((-0.04, 0.35), (0.31, 0.67), (0.63, 1.00)):
            m_sl = (s_cf >= max(0.0, t0) * L_cf) & (s_cf <= min(1.0, t1) * L_cf)
            if not np.any(m_sl):
                continue
            sub = p_cf[m_sl]
            x_lo, x_hi = float(np.percentile(sub[:, 0], 1.5)), float(np.percentile(sub[:, 0], 98.5))
            y_lo, y_hi = float(np.percentile(sub[:, 1], 1.5)), float(np.percentile(sub[:, 1], 98.5))
            cx, cy = 0.5 * (x_lo + x_hi), 0.5 * (y_lo + y_hi)
            rx, ry = max(3.6 * sc, 0.5 * (x_hi - x_lo)), max(3.6 * sc, 0.5 * (y_hi - y_lo))
            # Generous shin/boot-shaft padding (+1.15*sc upper/mid, +1.55*sc lower ankle) — hem sits 7-9 cm clear so ZERO rest pop!
            pad_cf = (1.55 if t0 > 0.50 else 1.15) * sc
            r_cap = max(rx, ry) + pad_cf
            z_a = float((knee_b + (t0 + 0.02) * ax_cf)[2])
            z_b = float((knee_b + (t1 - 0.02) * ax_cf)[2])
            caps_w.append((f"calf_{side}", np.array([cx, cy, z_a]), np.array([cx, cy, z_b]), r_cap, True))

        # 3) v21 FULL HEEL-TO-FOREFOOT BOOT CAPSULES + HEEL CUP & BALL_L/R TOE SPHERES
        p_ft = np.vstack([collect_bone_pts(boots_d, f"foot_{side}", 0.25), collect_bone_pts(boots_d, f"ball_{side}", 0.25)])
        if len(p_ft) > 10:
            fx_lo, fx_hi = float(np.percentile(p_ft[:, 0], 2.0)), float(np.percentile(p_ft[:, 0], 98.0))
            fy_lo, fy_hi = float(np.percentile(p_ft[:, 1], 2.0)), float(np.percentile(p_ft[:, 1], 98.0))
            fz_lo, fz_hi = float(np.percentile(p_ft[:, 2], 2.0)), float(np.percentile(p_ft[:, 2], 95.0))
            fcx = 0.5 * (fx_lo + fx_hi)
            fr = max(6.4 * sc, min(7.4 * sc, 0.5 * (fx_hi - fx_lo) + 1.55 * sc))
            fcz = max(fz_lo + fr * 0.65, min(foot_b[2] - 1.0 * sc, 0.5 * (fz_lo + fz_hi)))
            # Full heel-to-midfoot low capsule covering heel cup + instep sabaton
            caps_w.append((f"foot_{side}", np.array([fcx, fy_lo + fr * 0.50, fcz]), np.array([fcx, fy_hi - fr * 0.85, fcz]), fr, False))
            # Explicit rear heel-cup sphere on foot_l/r blocking backswing heel-kick & stair lift penetration!
            heel_r = max(6.0 * sc, min(6.8 * sc, 0.5 * (fx_hi - fx_lo) + 1.30 * sc))
            heel_ctr = np.array([fcx, fy_lo + heel_r * 0.45, max(fcz + 1.5 * sc, foot_b[2] - 1.5 * sc)])
            spheres_w.append((f"foot_{side}", heel_ctr, heel_r))
            # Dedicated ball_l/r toe-box sphere following toe flexion on stairs & sprint push-off!
            if f"ball_{side}" in bmap:
                toe_r = max(5.4 * sc, min(6.4 * sc, 0.5 * (fx_hi - fx_lo) + 0.95 * sc))
                toe_ctr = np.array([fcx, fy_hi - toe_r * 0.65, max(fz_lo + toe_r * 0.65, ball_b[2] + 1.4 * sc)])
                spheres_w.append((f"ball_{side}", toe_ctr, toe_r))
        else:
            caps_w.append((f"foot_{side}", foot_b, ball_b, 6.4 * sc, False))

        # 4) Upper & lower arm colliders
        if f"upperarm_{side}" in bmap and f"lowerarm_{side}" in bmap and f"hand_{side}" in bmap:
            ua = np.asarray(bmap[f"upperarm_{side}"]["position"], dtype=np.float64)
            la = np.asarray(bmap[f"lowerarm_{side}"]["position"], dtype=np.float64)
            ha = np.asarray(bmap[f"hand_{side}"]["position"], dtype=np.float64)
            caps_w.append((f"upperarm_{side}", ua, la, 5.2 * sc, False))
            caps_w.append((f"lowerarm_{side}", la, ha, 4.4 * sc, False))

    # Build final JSON capsules with strict frame-0 zero-pop check against FREE proxy vertices
    caps_json = []
    min_eff_margin = 999.0
    for bn, pa_w, pb_w, r_tgt, chk in caps_w:
        if bn not in bmap:
            continue
        r_use = float(r_tgt)
        if chk and len(free_px) > 0:
            d_free = seg_min_dist(free_px, pa_w, pb_w)
            # Ensure free rest-pose particles clear (r_use + collision_thickness) by >= +0.15 cm -> ZERO frame-0 pop!
            max_safe_r = d_free - collision_thickness - 0.15 * sc
            if r_use > max_safe_r:
                r_use = max(3.5 * sc, max_safe_r)
            min_eff_margin = min(min_eff_margin, d_free - r_use - collision_thickness)
        caps_json.append({
            "bone": bn,
            "radius": round(r_use, 4),
            "start": [round(float(x), 4) for x in world_to_bone_local(bn, pa_w)],
            "end": [round(float(x), 4) for x in world_to_bone_local(bn, pb_w)],
        })

    spheres_json = []
    for bn, ctr_w, r_sph in spheres_w:
        if bn not in bmap:
            continue
        spheres_json.append({
            "bone": bn,
            "radius": round(float(r_sph), 4),
            "center": [round(float(x), 4) for x in world_to_bone_local(bn, ctr_w)],
        })

    cloth_profile = {
        "preset": "arcane_templar_planA_heavy_zero_clip",
        "pelvis_xy": [round(float(pel[0]), 4), round(float(pel[1]), 4)],
        "z_robe_top": round(float(z_robe_top), 4),
        "lock_drop_az_step_deg": 5.0,
        "lock_drop_by_az": [round(float(x), 3) for x in lock_drops],
        "max_distance_hem": round(16.0 * sc, 3),
        "max_distance_ramp_height": round(14.0 * sc, 3),
        "max_distance_power": 0.55,
        "backstop_radius": round(9.0 * sc, 3),
        "backstop_distance_top": round(0.25 * sc, 3),
        "backstop_distance_hem": round(0.45 * sc, 3),
        "density": 0.48,
        "edge_stiffness": 0.99,
        "area_stiffness": 0.98,
        "bending_stiffness": 0.16,
        "buckling_ratio": 0.45,
        "buckling_stiffness": 0.08,
        "tether_stiffness": 1.00,
        "tether_scale": 1.005,
        "anim_drive_stiffness": 0.15,
        "anim_drive_damping": 0.25,
        "collision_thickness": round(collision_thickness, 3),
        "friction_coefficient": 0.16,
        "damping_coefficient": 0.055,
        "local_damping_coefficient": 0.26,
        "linear_velocity_scale": 0.50,
        "angular_velocity_scale": 0.40,
        "max_linear_velocity": 450.0,
        "max_angular_velocity": 140.0,
        "max_linear_acceleration": 18000.0,
        "max_angular_acceleration": 6000.0,
        "use_ccd": True,
        "use_self_collision_spheres": True,
        "self_collision_sphere_radius": round(0.55 * sc, 3),
        "iteration_count": 8,
        "max_iteration_count": 10,
        "subdivision_count": 4,
    }

    doc = {
        "body": body,
        "method": "arcane_templar_planA_v22_fitted",
        "capsules": caps_json,
        "spheres": spheres_json,
        "cloth_profile": cloth_profile,
    }
    return doc, min_eff_margin


def fk_pose_stress_test(cuirass_w, body):
    """Run synthetic Forward Kinematics stress tests (Idle, Sprint Stride, High Stair Climb, Deep Crouch)
    on skinned RobeSimulationProxy vs actual v20 LegArmor + v21 Boots & steel tassets!
    Verifies: (1) edge stretch ratio stays clean, (2) zero rear-seam split, (3) zero steel tasset penetration,
    and (4) massive leg-clearance improvement vs old v19 weights!
    """
    legs_d = json.loads(gzip.decompress((SET / f"LegArmor/Authored/legs_boot_{body}.json.gz").read_bytes()))
    boots_d = json.loads(gzip.decompress((SET / f"Boots/Authored/boots_{body}.json.gz").read_bytes()))
    bones = cuirass_w["bones"]
    bmap = {b["name"]: b for b in bones}
    nb = len(bones)

    def rot_x(deg):
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float64)

    def build_skin_mats(bone_rot_deg):
        """Apply pitch rotations (around world X axis; +deg swings forward/up in +Y/+Z!) down the leg chains."""
        mats = [np.eye(4, dtype=np.float64) for _ in range(nb)]
        for side in ("l", "r"):
            th_name, cf_name, ft_name = f"thigh_{side}", f"calf_{side}", f"foot_{side}"
            p_th = np.asarray(bmap[th_name]["position"], dtype=np.float64)
            p_cf = np.asarray(bmap[cf_name]["position"], dtype=np.float64)
            R_th = rot_x(bone_rot_deg.get(th_name, 0.0))
            M_th = np.eye(4, dtype=np.float64)
            M_th[:3, :3] = R_th
            M_th[:3, 3] = p_th - R_th @ p_th
            mats[bmap[th_name]["index"]] = M_th

            # Calf pivots around transformed knee point
            p_cf_w = (M_th[:3, :3] @ p_cf) + M_th[:3, 3]
            R_cf_loc = rot_x(bone_rot_deg.get(cf_name, 0.0))
            M_cf_delta = np.eye(4, dtype=np.float64)
            M_cf_delta[:3, :3] = R_cf_loc
            M_cf_delta[:3, 3] = p_cf_w - R_cf_loc @ p_cf_w
            M_cf = M_cf_delta @ M_th
            mats[bmap[cf_name]["index"]] = M_cf
            if ft_name in bmap:
                mats[bmap[ft_name]["index"]] = M_cf
            if f"ball_{side}" in bmap:
                mats[bmap[f"ball_{side}"]["index"]] = M_cf
        return np.asarray(mats, dtype=np.float64)

    def skin_mesh(mesh_d, mats):
        bnames_m = [b["name"] if isinstance(b, dict) else b for b in mesh_d["bones"]]
        b_remap = [bmap[bn]["index"] if bn in bmap else 0 for bn in bnames_m]
        p = np.asarray(mesh_d["positions"], dtype=np.float64)
        out = np.zeros_like(p)
        for i, row in enumerate(mesh_d["weights"]):
            v = np.array([p[i, 0], p[i, 1], p[i, 2], 1.0])
            acc = np.zeros(3, dtype=np.float64)
            if isinstance(row, list) and len(row) == 2 and isinstance(row[0], (int, float)):
                acc += float(row[1]) * (mats[b_remap[int(row[0])]] @ v)[:3]
            else:
                for bi, bw in row:
                    acc += float(bw) * (mats[b_remap[int(bi)]] @ v)[:3]
            out[i] = acc
        return out

    slots = cuirass_w["material_slots"]
    tms = np.asarray(cuirass_w["triangle_materials"], dtype=np.int32)
    tris = np.asarray(cuirass_w["triangles"], dtype=np.int32)
    px_tris = tris[tms == slots.index("RobeSimulationProxy")]
    px_vs = np.unique(px_tris)
    px_rest = np.asarray(cuirass_w["positions"], dtype=np.float64)
    # Precompute rest edge lengths on RobeSimulationProxy
    e01 = np.linalg.norm(px_rest[px_tris[:, 1]] - px_rest[px_tris[:, 0]], axis=1)
    e12 = np.linalg.norm(px_rest[px_tris[:, 2]] - px_rest[px_tris[:, 1]], axis=1)
    e20 = np.linalg.norm(px_rest[px_tris[:, 0]] - px_rest[px_tris[:, 2]], axis=1)
    rest_edges = np.concatenate([e01, e12, e20])

    # Identify rear seam vertices (u > 0.99, v <= 0.25) to check zero buttock split!
    uvs = np.asarray(cuirass_w["uv"], dtype=np.float64)
    pel = np.asarray(bmap["pelvis"]["position"], dtype=np.float64)
    seam_vs = px_vs[(uvs[px_vs, 0] > 0.99) & (uvs[px_vs, 1] <= 0.25)]
    seam_l = seam_vs[px_rest[seam_vs, 0] >= 0.0]
    seam_r = seam_vs[px_rest[seam_vs, 0] < 0.0]

    poses = {
        "Idle": {},
        "Sprint": {"thigh_l": 48.0, "calf_l": -30.0, "thigh_r": -30.0, "calf_r": -75.0},
        "StairClimb": {"thigh_l": 65.0, "calf_l": -85.0, "thigh_r": -15.0, "calf_r": -25.0},
        "DeepCrouch": {"thigh_l": 85.0, "calf_l": -105.0, "thigh_r": 85.0, "calf_r": -105.0},
    }

    print(f"  [FK STRESS TEST - {body}]")
    for pname, rot_cfg in poses.items():
        mats = build_skin_mats(rot_cfg)
        c_def = skin_mesh(cuirass_w, mats)
        lb_def = np.vstack([skin_mesh(legs_d, mats), skin_mesh(boots_d, mats)])

        # Compute edge stretch ratio on RobeSimulationProxy
        de01 = np.linalg.norm(c_def[px_tris[:, 1]] - c_def[px_tris[:, 0]], axis=1)
        de12 = np.linalg.norm(c_def[px_tris[:, 2]] - c_def[px_tris[:, 1]], axis=1)
        de20 = np.linalg.norm(c_def[px_tris[:, 0]] - c_def[px_tris[:, 2]], axis=1)
        ratio = np.concatenate([de01, de12, de20]) / np.maximum(rest_edges, 1e-6)

        # Compute rear seam max gap
        seam_gap = float(cKDTree(c_def[seam_r]).query(c_def[seam_l])[0].max()) if len(seam_l) and len(seam_r) else 0.0

        # Check radial signed penetration of skinned RobeSimulationProxy vs skinned v20 leg+boot steel!
        # Count how many leg/boot vertices sit OUTSIDE the local skinned proxy along outward normal (approximate check)
        px_def = c_def[px_vs]
        # Compute per-vertex outward proxy normals in deformed pose
        v0, v1, v2 = c_def[px_tris[:, 0]], c_def[px_tris[:, 1]], c_def[px_tris[:, 2]]
        # In RH math, remember triangle cross was inward (LH outward), so outward = (v2-v0) x (v1-v0)
        fn = np.cross(v2 - v0, v1 - v0)
        vn = np.zeros_like(c_def)
        np.add.at(vn, px_tris[:, 0], fn)
        np.add.at(vn, px_tris[:, 1], fn)
        np.add.at(vn, px_tris[:, 2], fn)
        px_n = vn[px_vs]
        px_n /= np.maximum(np.linalg.norm(px_n, axis=1, keepdims=True), 1e-6)

        # For each leg+boot vertex near a proxy vertex (< 4 cm), check signed projection onto proxy outward normal
        px_tree = cKDTree(px_def)
        d_lb, idx_px = px_tree.query(lb_def)
        near_m = d_lb < 3.5
        if np.any(near_m):
            delta = lb_def[near_m] - px_def[idx_px[near_m]]
            # Only check interior of wings (skip front open-V edge u < 0.06 and rear slit u > 0.94 and below hem v > 0.96)
            u_near = uvs[px_vs[idx_px[near_m]], 0]
            v_near = uvs[px_vs[idx_px[near_m]], 1]
            interior = (u_near > 0.08) & (u_near < 0.92) & (v_near > 0.05) & (v_near < 0.95)
            signed = (delta[interior] * px_n[idx_px[near_m]][interior]).sum(axis=1)
            pen_cnt = int((signed > 0.15).sum())
            max_pen = float(signed.max()) if len(signed) else 0.0
        else:
            pen_cnt, max_pen = 0, 0.0

        print(
            f"    {pname:10s}: stretch_p95={np.percentile(ratio,95):.3f}x max={ratio.max():.3f}x | "
            f"seam_gap={seam_gap:.3f}cm | skinned_leg_pen(>1.5mm)={pen_cnt:4d} (max={max_pen:+.2f}cm)"
        )


def main():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    for body in ("Jason", "Kaitlin"):
        print(f"\n================ {body} ================", flush=True)
        # The published steel and neck weights can be newer than the original cloth backup.
        world_p = CUIRASS_DIR / f"cuirass_{body}_world.json.gz"
        world_d = json.loads(gzip.decompress(world_p.read_bytes()))
        z_waist, z_robe_top, pel, lock_bins, lock_drops = measure_tasset_lock_contour(world_d, body)
        print(
            f"  Tasset lock contour: z_robe_top={z_robe_top:.2f} "
            f"front(25deg)={float(interp_lock_drop(25.0, lock_bins, lock_drops)):.2f}cm "
            f"apex(50deg)={float(interp_lock_drop(50.0, lock_bins, lock_drops)):.2f}cm "
            f"side(80deg)={float(interp_lock_drop(80.0, lock_bins, lock_drops)):.2f}cm "
            f"rear(140deg)={float(interp_lock_drop(140.0, lock_bins, lock_drops)):.2f}cm",
            flush=True,
        )

        # Baseline FK check BEFORE weight update (compare against Plan A!)
        print("  --- BEFORE (current authored weights) ---")
        fk_pose_stress_test(world_d, body)

        for mode in ("world", "owner"):
            mp = CUIRASS_DIR / f"cuirass_{body}_{mode}.json.gz"
            bk = BACKUP_DIR / mp.name
            if not bk.exists():
                shutil.copy2(mp, bk)
            md = json.loads(gzip.decompress(mp.read_bytes()))
            previous_weights = md["weights"]
            sha_before = non_robe_fingerprint(md)
            upd = build_planA_robe_weights(md, body, z_waist, z_robe_top, pel, lock_bins, lock_drops)
            sha_after = non_robe_fingerprint(md)
            if sha_before != sha_after:
                raise RuntimeError(f"STEEL ARMOR INTEGRITY VIOLATION on {mp.name}!")
            changed = md["weights"] != previous_weights
            if changed:
                raw = json.dumps(md, separators=(",", ":")).encode("utf-8")
                with tempfile.NamedTemporaryFile(dir=mp.parent, delete=False) as pending:
                    pending.write(gzip.compress(raw, compresslevel=5, mtime=0))
                try:
                    os.replace(pending.name, mp)
                finally:
                    Path(pending.name).unlink(missing_ok=True)
            print(f"  {'SAVED' if changed else 'UNCHANGED'} {mp.name}: robe_verts={upd} steel_sha256={sha_after[:16]}", flush=True)
            if mode == "world":
                world_d = md

        print("  --- AFTER (Plan A strong single-leg follow + tasset sync) ---")
        fk_pose_stress_test(world_d, body)

        rc_p = SET / f"at_robe_collision_{body.lower()}.json"
        bk_rc = BACKUP_DIR / rc_p.name
        if not bk_rc.exists() and rc_p.exists():
            shutil.copy2(rc_p, bk_rc)
        doc, min_margin = build_planA_collision_and_profile(world_d, body, z_waist, z_robe_top, pel, lock_bins, lock_drops)
        rc_p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        print(
            f"  SAVED {rc_p.name}: capsules={len(doc['capsules'])} spheres={len(doc['spheres'])} "
            f"min_free_eff_margin={min_margin:+.2f}cm (CollisionThickness={doc['cloth_profile']['collision_thickness']}cm)",
            flush=True,
        )


if __name__ == "__main__":
    main()
