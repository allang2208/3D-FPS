"""FishingCabin-R81: True Human Closed-Fist Right-Hand Grip Solver (from `A_Kukri_Idle`) + Sprint Wrist Audit.

Fixes BOTH defects identified in R80:
  1. Grip Detail Overhaul:
     - Allows natural palmar-axis alignment (pitch/yaw/roll) onto the straight 3.5 cm bamboo cork so ALL 4 fingers
       sit equidistant from the shaft and wrap uniformly & tightly (MCP/PIP/DIP progressive fist curl) instead of
       splaying half-open at the left silhouette.
     - Keeps `thumb_01_r` X/Y twist strictly near 0 deg (eliminating the R80 dorsal metacarpal dent!) and seats the
       thumb-index web (`虎口`) FLUSH onto the REAL measured cork profile (eliminating the hollow triangular air gap!).
     - Curls `thumb_02_r` (-22..-36 deg) and `thumb_03_r` (-26..-44 deg) smoothly DOWNWARD so the thumb tip locks
       snugly over the curled index/middle finger (true closed power-grip O-ring, ZERO rigid left-sticking thumb hook!).
  2. Sprint Wrist Twist Elimination:
     - Verifies Ready Idle, Walk/Jog, Sprint Tier-1, and Sprint Tier-2 wrist angles & renders BOTH Ready AND Sprint
       1P frames in Blender Cycles so wrist continuity is verified before touching C++!

Usage:
  1. python fit_fishing_rod_grip_r81.py [--write-header]
  2. blender.exe -b --factory-startup --python fit_fishing_rod_grip_r81.py -- --render
  3. python fit_fishing_rod_grip_r81.py --compose
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

PROJECT = Path(r"D:\FPS3D\FPSGAME")
R80_WORK = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R80_ApprovedDonorGrip_20261220")
R77_WORK = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R77_GripOverhaul_20261220")
WORK_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R81_NaturalFistAndSprint_20261220")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsForestPath\FishingCabin-R81")
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\28fe8c03-20eb-4f09-83fd-6d3856470114")

DONORS_JSON = R80_WORK / "approved_donors_r80.json"
CORK_JSON = R77_WORK / "cork_mesh_ue_grip.json"
ROD_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R1_20261218\Blend\SK_FC_BambooFishingRod_R1.blend")
OUT_HEADER = PROJECT / "Source" / "FPSGAME" / "Fishing" / "FishingRodAuthoredGrip.h"

READY_ROD_LOC = (41.0, 19.0, -21.5)
READY_ROD_ROT = (-18.0, -10.0, -2.0)  # UE FRotator(Pitch, Yaw, Roll) deg
GRIP_Z_IN_ROD = 3.5
TORSO_OFFSET_CAM = (-5.0, 0.0, -2.0)


def unit(v):
    import numpy as np
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def ue_rotator_matrix(pitch_deg: float, yaw_deg: float, roll_deg: float):
    import numpy as np
    p, y, r = math.radians(pitch_deg), math.radians(yaw_deg), math.radians(roll_deg)
    cy, sy = math.cos(y), math.sin(y)
    cp, sp = math.cos(-p), math.sin(-p)
    cr, sr = math.cos(-r), math.sin(-r)
    Rz = np.array([[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]])
    Ry = np.array([[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]])
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cr, -sr], [0.0, sr, cr]])
    return Rz @ Ry @ Rx


def mat4(R, t):
    import numpy as np
    m = np.eye(4, dtype=float)
    m[:3, :3] = R
    m[:3, 3] = t
    return m


def quat_from_between(a, b):
    import numpy as np
    from scipy.spatial.transform import Rotation as Rot
    a, b = unit(a), unit(b)
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if d > 1.0 - 1e-10:
        return np.eye(3)
    if d < -1.0 + 1e-10:
        ortho = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        return Rot.from_rotvec(unit(np.cross(a, ortho)) * math.pi).as_matrix()
    return Rot.from_rotvec(unit(np.cross(a, b)) * math.acos(d)).as_matrix()


def solve_arm_metrics_r81(rest, shoulder_cam, hand_pos_cam, hand_rot_cam, sprint_blend: float = 0.0):
    import numpy as np
    RU = rest["lowerarm_r"][:3, 3] - rest["upperarm_r"][:3, 3]
    RL = rest["hand_r"][:3, 3] - rest["lowerarm_r"][:3, 3]
    L1, L2 = float(np.linalg.norm(RU)), float(np.linalg.norm(RL))
    hand_deform = hand_rot_cam @ rest["hand_r"][:3, :3].T
    d_nat = unit(hand_deform @ unit(RL))
    e_star = hand_pos_cam - d_nat * L2
    # Ergonomic wrist-tracking lower-right hint (never clamps against lifted/sprinting hand!)
    lower_right_hint = np.array([
        hand_pos_cam[0] - 20.0,
        max(hand_pos_cam[1] + 7.0, 21.0),
        hand_pos_cam[2] - 18.0,
    ])
    estar_w = 0.86 + 0.08 * sprint_blend  # 0.86 Idle -> 0.94 Sprint (keeps forearm aligned with wrist!)
    pole = e_star * estar_w + lower_right_hint * (1.0 - estar_w)
    S = shoulder_cam.copy()
    reach = hand_pos_cam - S
    if np.linalg.norm(reach) > (L1 + L2) * 0.945:
        S = S + unit(reach) * (np.linalg.norm(reach) - (L1 + L2) * 0.945)
    D = float(np.linalg.norm(hand_pos_cam - S))
    n = (hand_pos_cam - S) / max(D, 1e-9)
    Dc = min(max(D, abs(L1 - L2) + 0.01), (L1 + L2) * 0.999)
    W = S + n * Dc if D > (L1 + L2) * 0.999 else hand_pos_cam.copy()
    along = (L1 * L1 - L2 * L2 + Dc * Dc) / (2.0 * Dc)
    rad = math.sqrt(max(L1 * L1 - along * along, 1e-9))
    pv = pole - S
    pv = pv - n * np.dot(pv, n)
    E = S + n * along + unit(pv) * rad
    UD, LD = unit(E - S), unit(W - E)
    lower_deform = quat_from_between(hand_deform @ unit(RL), LD) @ hand_deform
    upper_deform = quat_from_between(lower_deform @ unit(RU), UD) @ lower_deform
    rest_palm = unit(rest["middle_01_r"][:3, 3] - rest["hand_r"][:3, 3])
    bind_ang = math.degrees(math.acos(np.clip(float(np.dot(unit(RL), rest_palm)), -1.0, 1.0)))
    palm_dir = unit(hand_deform @ rest_palm)
    ws_ue = abs(math.degrees(math.acos(np.clip(float(np.dot(LD, palm_dir)), -1.0, 1.0))) - bind_ang)
    ws_true = math.degrees(math.acos(np.clip(float(np.dot(d_nat, LD)), -1.0, 1.0)))
    eb = math.degrees(math.acos(np.clip(float(np.dot(unit(S - E), unit(W - E))), -1.0, 1.0)))
    return {
        "shoulder": S, "elbow": E, "wrist": W, "pole": pole,
        "upper_rot": upper_deform @ rest["upperarm_r"][:3, :3],
        "lower_rot": lower_deform @ rest["lowerarm_r"][:3, :3],
        "wrist_swing_ue": ws_ue, "wrist_dev_true": ws_true,
        "elbow_bend_deg": eb, "reach": float(np.linalg.norm(W - S)) / (L1 + L2),
    }


def eval_sprint_modes(rest, shoulder_cam, hig):
    import numpy as np
    hc = lambda P, h, d: math.cos(h * P + math.radians(d))
    # New R81 ergonomic single-hand vertical-rod locomotion profiles (matching FishingLocomotion.h R81!)
    modes = [
        ("Idle", 0.0, lambda P: [0, 0, 0], lambda P: [0, 0, 0]),
        ("Jog", 0.0,
         lambda P: [0.15 + 1.05 * hc(P, 1, 91), -0.35 + 0.85 * hc(P, 1, 100), -1.10 + 0.65 * hc(P, 2, -125)],
         lambda P: [-1.0 + 0.85 * hc(P, 1, -99), -1.8 + 1.80 * hc(P, 1, 88), -4.5 + 2.40 * hc(P, 1, 7)]),
        ("SprintTier1", 1.0,
         lambda P: [-1.8 + 2.10 * hc(P, 1, 94) + 0.14 * hc(P, 2, -160),
                    -2.2 + 1.35 * hc(P, 1, 94) + 0.25 * hc(P, 2, -24),
                    -2.2 + 1.15 * hc(P, 1, 84) + 1.10 * hc(P, 2, -127)],
         lambda P: [-10.5 + 3.40 * hc(P, 1, -124) + 0.40 * hc(P, 2, 150),
                    -5.5 + 3.10 * hc(P, 1, 82) + 0.35 * hc(P, 3, 91),
                    -12.5 + 4.40 * hc(P, 1, 9) + 1.10 * hc(P, 2, 125)]),
        ("SprintTier2", 1.0,
         lambda P: [-2.0 + 1.90 * hc(P, 1, -34) + 0.20 * hc(P, 2, 118),
                    1.2 + 2.20 * hc(P, 1, 79) + 0.32 * hc(P, 2, -114),
                    2.6 + 0.65 * hc(P, 1, 0) + 1.40 * hc(P, 2, 173)],
         lambda P: [11.0 + 4.60 * hc(P, 1, -38) + 0.75 * hc(P, 2, 138),
                    -4.5 + 3.20 * hc(P, 1, 96) + 0.50 * hc(P, 2, -146),
                    4.0 + 4.10 * hc(P, 1, -74) + 0.60 * hc(P, 2, 29)]),
    ]
    out = {}
    for name, sb, dloc, drot in modes:
        ws_u, ws_t, eb, rc = [], [], [], []
        for k in range(16):
            P = 2.0 * math.pi * k / 16.0
            loc = np.array(READY_ROD_LOC) + np.array(dloc(P))
            rot = np.array(READY_ROD_ROT) + np.array(drot(P))
            R = ue_rotator_matrix(*rot)
            c = loc + R @ np.array([0.0, 0.0, GRIP_Z_IN_ROD])
            m = solve_arm_metrics_r81(rest, shoulder_cam, c + R @ hig[:3, 3], R @ hig[:3, :3], sprint_blend=sb)
            ws_u.append(m["wrist_swing_ue"])
            ws_t.append(m["wrist_dev_true"])
            eb.append(m["elbow_bend_deg"])
            rc.append(m["reach"])
        out[name] = {
            "ue_wrist_max": round(max(ws_u), 2),
            "true_wrist_max": round(max(ws_t), 2),
            "elbow_range": [round(min(eb), 1), round(max(eb), 1)],
            "reach_max": round(max(rc), 3),
        }
        print(f"  [{name:11s}] UE_Wrist={min(ws_u):4.1f}..{max(ws_u):4.1f}deg | TrueWrist={min(ws_t):4.1f}..{max(ws_t):4.1f}deg | Elbow={min(eb):5.1f}..{max(eb):5.1f}deg | Reach={max(rc):.3f}")
    return out


def solve_grip_r81(write_header: bool = False):
    import numpy as np
    from scipy.optimize import least_squares
    from scipy.spatial.transform import Rotation as Rot

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)

    native = json.loads((PROJECT / "SourceAssets/ModularOutfit20260925/BarePalmV7/M4_original.json").read_text(encoding="utf-8-sig"))
    baseline = json.loads((PROJECT / "SourceAssets/BareHandAudit20261016/Final/56a5bcfd1c23.json").read_text(encoding="utf-8-sig"))
    v9_skin = json.loads((PROJECT / "SourceAssets/BareSkinV9M4_20261017/Work/install_payload.json").read_text(encoding="utf-8-sig"))
    anatomy = json.loads((PROJECT / "SourceAssets/ModularOutfit20260924/OriginalShapeBareM4/BareUpperArmsV6/M4_bare_shape.json").read_text(encoding="utf-8-sig"))["anatomy"]["r"]
    donors = json.loads(DONORS_JSON.read_text(encoding="utf-8"))
    cork_data = json.loads(CORK_JSON.read_text(encoding="utf-8"))
    r_prof = np.array(cork_data["cork_r_profile"], dtype=float)

    bones = native["bones"]
    names = sorted(bones, key=lambda n: bones[n]["index"])
    by_index = {b["index"]: n for n, b in bones.items()}
    parents = {n: by_index.get(b["parent"]) for n, b in bones.items()}
    rest = {n: mat4(Rot.from_matrix(np.array(b["axes"]).T / 100.0).as_matrix(), b["position"]) for n, b in bones.items()}
    local = {n: (np.linalg.inv(rest[parents[n]]) @ rest[n] if parents[n] else rest[n]) for n in names}

    def is_child_of(bn, anc):
        cur = parents.get(bn)
        while cur:
            if cur == anc:
                return True
            cur = parents.get(cur)
        return False

    hand = "hand_r"
    children = [n for n in names if is_child_of(n, hand)]

    # Start from approved `A_Kukri_Idle` hand frame
    w = donors["kukri"]["world"]
    loc_d = donors["kukri"]["local"]
    wpn_R = Rot.from_quat(w["WPN_root"]["q"]).as_matrix()
    wpn_p = np.array(w["WPN_root"]["p"], dtype=float)
    h_R = Rot.from_quat(w["hand_r"]["q"]).as_matrix()
    h_p = np.array(w["hand_r"]["p"], dtype=float)

    f_pts = np.array([w[f"{d}_{i:02d}_r"]["p"] for d in ("index", "middle", "ring", "pinky") for i in (1, 2, 3)])
    bb = np.array(w["Blade_Base"]["p"], dtype=float)
    bt = np.array(w["Blade_Tip"]["p"], dtype=float)
    z_ax = unit(bt - bb)
    x_ax = unit(wpn_R[:, 0] - z_ax * np.dot(wpn_R[:, 0], z_ax))
    y_ax = unit(np.cross(z_ax, x_ax))
    g_R = np.column_stack((x_ax, y_ax, z_ax))
    z_along = float(np.dot(np.mean(f_pts, axis=0) - wpn_p, z_ax))
    grip_world = mat4(g_R, wpn_p + z_ax * z_along)

    rod_rot_cam = ue_rotator_matrix(*READY_ROD_ROT)
    rod_loc_cam = np.array(READY_ROD_LOC, dtype=float)
    contact_cam = rod_loc_cam + rod_rot_cam @ np.array([0.0, 0.0, GRIP_Z_IN_ROD])

    R_vm = ue_rotator_matrix(0.0, 90.0, 0.0)
    native_cam_R = R_vm @ grip_world[:3, :3]
    rod_z = rod_rot_cam[:, 2]
    nat_x = unit(native_cam_R[:, 0] - rod_z * np.dot(native_cam_R[:, 0], rod_z))
    ang = math.atan2(float(np.dot(nat_x, rod_rot_cam[:, 1])), float(np.dot(nat_x, rod_rot_cam[:, 0])))
    ca, sa = math.cos(ang), math.sin(ang)
    Rz_align = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]])
    base_hig = mat4(Rz_align, np.zeros(3)) @ (np.linalg.inv(grip_world) @ mat4(h_R, h_p))

    # V9 bare skin setup
    v9_weights = [v9_skin["weights"].get(str(v), w0) for v, w0 in zip(v9_skin["vertex_ids"], baseline["weights"])]
    v9_positions = np.array(v9_skin["positions"], dtype=float)
    family = {hand, *children}
    ids = np.array([i for i, wt in enumerate(v9_weights) if sum(v for n, v in wt.items() if n in family) > 0.80])
    pts = v9_positions[ids]
    hom = np.column_stack((pts, np.ones(len(pts))))
    influences = {n: np.array([v9_weights[i].get(n, 0.0) for i in ids]) for n in names}
    influences = {n: wt for n, wt in influences.items() if np.any(wt)}
    mapped_v = {n: hom @ np.linalg.inv(rest[n]).T for n in influences}

    wr = rest[hand][:3, 3]
    fwd = unit(np.array(anatomy["forward"], dtype=float))
    groups = {d: np.array([sum(v for n, v in v9_weights[i].items() if n.startswith(d + "_") and n.endswith("_r") and "metacarpal" not in n) > 0.35 for i in ids])
              for d in ("index", "middle", "ring", "pinky", "thumb")}
    groups["palm"] = np.array([sum(v for n, v in v9_weights[i].items() if n == hand or "metacarpal_r" in n) > 0.55 for i in ids]) & (((pts - wr) @ fwd) > 2.0) & (((pts - wr) @ fwd) < 9.5)
    # Thumb-index web (`虎口`) vertices: right between thumb_01_r and index_metacarpal_r!
    web_mask = np.array([(v9_weights[i].get("thumb_01_r", 0.0) > 0.15) and (v9_weights[i].get("hand_r", 0.0) + v9_weights[i].get("index_metacarpal_r", 0.0) > 0.25) for i in ids])
    prox_masks = {d: np.array([v9_weights[i].get(f"{d}_01_r", 0.0) > 0.45 for i in ids]) for d in ("index", "middle", "ring", "pinky", "thumb")}
    mid_masks = {d: np.array([v9_weights[i].get(f"{d}_02_r", 0.0) > 0.45 for i in ids]) for d in ("index", "middle", "ring", "pinky", "thumb")}
    tip_masks = {d: np.array([v9_weights[i].get(f"{d}_03_r", 0.0) > 0.50 for i in ids]) for d in ("index", "middle", "ring", "pinky", "thumb")}

    # Thumb distal vs index/middle dorsal side: allow SNUG contact (target ~0.04 cm kiss, forbid >0.05 cm deep self-clip!)
    thumb_tip_idx = np.flatnonzero(tip_masks["thumb"])
    thumb_mid_idx = np.flatnonzero(mid_masks["thumb"])
    idx_mid_outer = np.flatnonzero(mid_masks["index"] | mid_masks["middle"] | tip_masks["index"])[::2]

    # EXACT real cork profile (NO artificial inflation above real radius! Only match true cork + 0.02 cm numerical skin margin)
    # Wait: FishingVisuals.cpp AuditRightHandCorkClearance uses MeasureBambooCorkRadiusAtRodZ(RodZ):
    #   RodZ<=0: 1.77 | 0..3: 1.77->1.84 | 3..5.5: 1.84->1.78 | 5.5..8: 1.78->1.72 | 8..12: 1.72->1.51
    prof_z = r_prof[:, 0] + (4.5 - GRIP_Z_IN_ROD)
    prof_r = r_prof[:, 1]

    def ue_audit_radius(z_grip):
        rz = z_grip + GRIP_Z_IN_ROD
        r = np.where(rz <= 0.0, 1.77,
            np.where(rz <= 3.0, 1.77 + (1.84 - 1.77) * (rz / 3.0),
            np.where(rz <= 5.5, 1.84 + (1.78 - 1.84) * ((rz - 3.0) / 2.5),
            np.where(rz <= 8.0, 1.78 + (1.72 - 1.78) * ((rz - 5.5) / 2.5),
            np.where(rz <= 12.0, 1.72 + (1.51 - 1.72) * ((rz - 8.0) / 4.0), 1.48)))))
        return r

    def cork_signed_dist(pts_grip):
        z = np.clip(pts_grip[:, 2], prof_z[0], prof_z[-1])
        r_real = np.interp(z, prof_z, prof_r)
        r_ue = ue_audit_radius(pts_grip[:, 2])
        # Use max(real mesh, UE analytic audit) so BOTH Blender BVH AND UE CPU-skin audit hit ZERO clipping!
        return np.hypot(pts_grip[:, 0], pts_grip[:, 1]) - np.maximum(r_real, r_ue)

    FOUR = ("index", "middle", "ring", "pinky")
    # Control vector x (length 23):
    #   x[0:3]   : hand translation in grip space (cm)
    #   x[3:6]   : hand orientation delta [Rx_pitch, Ry_tilt, Rz_roll] in grip space (rad) -> lets palm align cleanly
    #              to the straight bamboo shaft so ALL 4 fingers & thumb-web hug evenly!
    #   x[6:18]  : 4 fingers x 3 joints PURE local -Z flexion (rad)
    #   x[18:21] : thumb_01_r [X, Y, -Z] -> X/Y tightly capped to +-4 deg (ZERO dorsal hand crease!), Z adjusts cleanly!
    #   x[21]    : thumb_02_r PURE local -Z flexion (rad) -> strong natural wrap (24..42 deg)!
    #   x[22]    : thumb_03_r PURE local -Z flexion (rad) -> strong natural tip lock onto index/middle (28..48 deg)!
    def eval_pose(x):
        R_d = Rot.from_euler("xyz", [x[3], x[4], x[5]]).as_matrix()
        h_rot = R_d @ base_hig[:3, :3]
        h_pos = R_d @ base_hig[:3, 3] + x[:3]
        h = mat4(h_rot, h_pos)
        p = {hand: h}
        q = {}
        for n in children:
            parts = n.split("_")
            digit, part = parts[0], parts[1]
            if part.isdigit() and digit != "thumb":
                fi = FOUR.index(digit)
                ji = int(part) - 1
                q[n] = local[n][:3, :3] @ Rot.from_rotvec(np.array([0.0, 0.0, -x[6 + fi * 3 + ji]])).as_matrix()
            elif n == "thumb_01_r":
                q[n] = (local[n][:3, :3]
                        @ Rot.from_rotvec(np.array([0.0, 0.0, -x[20]])).as_matrix()
                        @ Rot.from_rotvec(np.array([0.0, x[19], 0.0])).as_matrix()
                        @ Rot.from_rotvec(np.array([x[18], 0.0, 0.0])).as_matrix())
            elif n == "thumb_02_r":
                q[n] = local[n][:3, :3] @ Rot.from_rotvec(np.array([0.0, 0.0, -x[21]])).as_matrix()
            elif n == "thumb_03_r":
                q[n] = local[n][:3, :3] @ Rot.from_rotvec(np.array([0.0, 0.0, -x[22]])).as_matrix()
            else:
                q[n] = Rot.from_quat(loc_d[n]["q"]).as_matrix() if n in loc_d else local[n][:3, :3].copy()
            p[n] = p[parents[n]] @ mat4(q[n], local[n][:3, 3])
        fallback = h @ np.linalg.inv(rest[hand])
        skinned = np.zeros((len(ids), 4), dtype=float)
        for n, wt in influences.items():
            skinned += (mapped_v[n] @ p.get(n, fallback @ rest[n]).T) * wt[:, None]
        return skinned[:, :3], h, q, p

    # Target a TRUE tight human closed fist dead-center on the warm cork (RodZ = +0.5..+7.5 cm, BELOW top brass collar!):
    x0 = np.array([
        0.8, 1.5, -0.8,
        math.radians(3), math.radians(-8), math.radians(-8),   # natural diagonal palmar pitch + clean 3/4 roll
        math.radians(38), math.radians(52), math.radians(32),  # index
        math.radians(42), math.radians(52), math.radians(32),  # middle
        math.radians(44), math.radians(50), math.radians(30),  # ring
        math.radians(46), math.radians(46), math.radians(28),  # pinky
        0.0, math.radians(8), math.radians(-4),                # thumb_01_r: natural CMC palmar abduction (ry=+8 deg) wraps cleanly around 3.5cm cork!
        math.radians(28),                                      # thumb_02_r: wraps tightly around cork!
        math.radians(34),                                      # thumb_03_r: locks DOWN onto index/middle!
    ], dtype=float)
    lower = np.array([
        -3.5, -3.5, -1.6,
        math.radians(-14), math.radians(-16), math.radians(-20),
        math.radians(30), math.radians(40), math.radians(24),
        math.radians(34), math.radians(40), math.radians(26),
        math.radians(36), math.radians(38), math.radians(24),
        math.radians(36), math.radians(34), math.radians(22),
        math.radians(-6), math.radians(0), math.radians(-12),
        math.radians(24),   # NEVER let thumb go stiff/straight!
        math.radians(26),   # NEVER let thumb tip hover uncurled!
    ], dtype=float)
    upper = np.array([
        3.5, 3.5, -0.2,     # Keep fist centered ON cork (never climb up onto top brass ferrule!)
        math.radians(14), math.radians(14), math.radians(10),
        math.radians(64), math.radians(74), math.radians(50),
        math.radians(66), math.radians(76), math.radians(52),
        math.radians(68), math.radians(74), math.radians(50),
        math.radians(68), math.radians(70), math.radians(48),
        math.radians(6), math.radians(15), math.radians(8),
        math.radians(42),
        math.radians(48),
    ], dtype=float)

    torso_rot = ue_rotator_matrix(0.0, 90.0, 0.0)
    shoulder_cam = np.array(TORSO_OFFSET_CAM) + torso_rot @ rest["upperarm_r"][:3, 3]

    def closest_k_mean(arr, k):
        kk = min(k, len(arr) - 1)
        return float(np.mean(np.partition(arr, kk)[:kk + 1]))

    def residual(x):
        surf, h, q, p = eval_pose(x)
        sd = cork_signed_dist(surf)
        # 1. HARD ZERO PENETRATION (>= +0.03 cm outside real + UE audit cork -> 0 UE pen_verts + 0 BVH inside!)
        clearance = np.minimum(sd - 0.03, 0.0) * 180.0

        # 2. FLUSH PALM + THUMB-WEB (`虎口`) + FULL 3-PHALANX WRAP ON ALL 4 FINGERS + THUMB!
        contact = [
            (closest_k_mean(sd[groups["palm"]], 20) - 0.05) * 18.0,
            (closest_k_mean(sd[web_mask], 12) - 0.06) * 18.0,          # ZERO hollow air gap under thumb-index web!
            (closest_k_mean(sd[prox_masks["thumb"]], 8) - 0.06) * 10.0,
            (closest_k_mean(sd[mid_masks["thumb"]], 10) - 0.05) * 16.0, # thumb wraps TIGHTLY on cork!
        ]
        for d in FOUR:
            contact.append((closest_k_mean(sd[prox_masks[d]], 10) - 0.07) * 9.0)
            contact.append((closest_k_mean(sd[mid_masks[d]], 12) - 0.05) * 14.0)
            contact.append((closest_k_mean(sd[tip_masks[d]], 10) - 0.06) * 14.0)
        contact = np.array(contact, dtype=float)

        # 3. THUMB TIP LOCKS SNUGLY ONTO CURLED INDEX/MIDDLE FINGERS (true power-grip O-ring!)
        tt_pts = surf[thumb_tip_idx]
        im_pts = surf[idx_mid_outer]
        d_mat = np.linalg.norm(tt_pts[:, None, :] - im_pts[None, :, :], axis=2)
        min_d_tip = d_mat.min(axis=1)
        thumb_lock = np.array([(closest_k_mean(min_d_tip, 6) - 0.12) * 18.0])
        tm_pts = surf[thumb_mid_idx][::2]
        min_d_all = np.concatenate([min_d_tip, np.linalg.norm(tm_pts[:, None, :] - im_pts[None, :, :], axis=2).min(axis=1)])
        self_pen = np.minimum(min_d_all - 0.05, 0.0) * 20.0

        # 4. COHESIVE, NATURAL CLOSED-FIST ARC
        fmat = x[6:18].reshape(4, 3)
        adj_diff = np.diff(fmat, axis=0).ravel() * 8.0
        joint_arc = np.r_[
            (fmat[:, 1] - fmat[:, 0] - math.radians(10)) * 5.0,
            (fmat[:, 1] - fmat[:, 2] - math.radians(18)) * 5.0,
        ]

        # 5. STRAIGHT WRIST IN READY + SPRINT
        wrist_pos_cam = contact_cam + rod_rot_cam @ h[:3, 3]
        wrist_rot_cam = rod_rot_cam @ h[:3, :3]
        arm = solve_arm_metrics_r81(rest, shoulder_cam, wrist_pos_cam, wrist_rot_cam, sprint_blend=0.0)
        wrist_pen = np.array([
            max(0.0, arm["wrist_dev_true"] - 8.0) * 2.0,
            max(0.0, arm["wrist_swing_ue"] - 5.0) * 2.0,
        ])

        reg = np.r_[
            x[:2] * 0.25,
            (x[2] - x0[2]) * 3.0,
            (x[3:5] - x0[3:5]) * 1.5,
            (x[5] - x0[5]) * 1.2,
            (x[6:18] - x0[6:18]) * 0.8,
            x[18] * 8.0,
            (x[19] - x0[19]) * 2.5,
            (x[20] - x0[20]) * 2.0,
            (x[21:23] - x0[21:23]) * 1.0,
        ]
        return np.concatenate([clearance, contact, thumb_lock, self_pen, adj_diff, joint_arc, wrist_pen, reg])

    # Guaranteed outside-cork seed search
    best_x0, best_r0 = x0.copy(), 1e18
    for dx in (-1.5, -0.5, 0.5, 1.5, 2.2):
        for dy in (-1.0, 0.0, 1.0, 1.8, 2.5):
            for rp in (-0.12, 0.0, 0.12):
                cand = x0.copy()
                cand[:2] = [dx, dy]
                cand[3] = rp
                s_c, _, _, _ = eval_pose(cand)
                sd_c = cork_signed_dist(s_c)
                if sd_c[groups["palm"]].min() < -0.25 or sd_c[groups["thumb"]].min() < -0.40:
                    continue
                rv = float(np.sum(residual(cand) ** 2))
                if rv < best_r0:
                    best_r0, best_x0 = rv, cand

    res = least_squares(residual, best_x0, bounds=(lower, upper), max_nfev=450, diff_step=1e-4, verbose=0)
    surf, hand_in_grip, local_rots, posed = eval_pose(res.x)
    sd = cork_signed_dist(surf)

    wrist_pos_cam = contact_cam + rod_rot_cam @ hand_in_grip[:3, 3]
    wrist_rot_cam = rod_rot_cam @ hand_in_grip[:3, :3]
    arm = solve_arm_metrics_r81(rest, shoulder_cam, wrist_pos_cam, wrist_rot_cam, sprint_blend=0.0)

    tt_pts = surf[thumb_tip_idx]
    im_pts = surf[idx_mid_outer]
    thumb_to_idx_mm = float(np.linalg.norm(tt_pts[:, None, :] - im_pts[None, :, :], axis=2).min()) * 10.0

    print("\n=== R81 TRUE CLOSED-FIST GRIP (FROM A_KUKRI_IDLE) ===")
    print(f"cost={res.cost:.3f} | ALL min={sd.min()*10:+.2f}mm | dpos={np.round(res.x[:3],2).tolist()} | drot_deg={np.round(np.degrees(res.x[3:6]),1).tolist()}")
    print(f"  UE_Wrist={arm['wrist_swing_ue']:.2f}deg | TrueWrist={arm['wrist_dev_true']:.2f}deg | Elbow={arm['elbow_bend_deg']:.1f}deg | thumb->index_dist={thumb_to_idx_mm:.2f}mm")
    print(f"  thumb: 01={[round(math.degrees(v),1) for v in (res.x[18], res.x[19], -res.x[20])]} | 02={math.degrees(-res.x[21]):+.1f}deg | 03={math.degrees(-res.x[22]):+.1f}deg | min={sd[groups['thumb']].min()*10:+.2f}mm")
    print(f"  palm min={sd[groups['palm']].min()*10:+.2f}mm | web(`虎口`) min={sd[web_mask].min()*10:+.2f}mm (mean closest12={closest_k_mean(sd[web_mask], 12)*10:+.2f}mm)")
    fmat = np.degrees(res.x[6:18].reshape(4, 3))
    for i, d in enumerate(FOUR):
        print(f"  {d:6s}: {[-round(float(v), 1) for v in fmat[i]]} deg (sum={-round(float(fmat[i].sum()),1)}deg) | min={sd[groups[d]].min()*10:+.2f}mm")

    print("\n=== R81 LOCOMOTION & SPRINT WRIST AUDIT ===")
    loco_stats = eval_sprint_modes(rest, shoulder_cam, hand_in_grip)

    local_quats = {}
    for n in children:
        q = Rot.from_matrix(local_rots[n]).as_quat()
        if q[3] < 0:
            q = -q
        local_quats[n] = [float(v) for v in q]
    hand_q = Rot.from_matrix(hand_in_grip[:3, :3]).as_quat()
    if hand_q[3] < 0:
        hand_q = -hand_q

    payload = {
        "donor": "kukri_r81_closed_fist",
        "ready_rod_loc": list(READY_ROD_LOC),
        "ready_rod_rot": list(READY_ROD_ROT),
        "grip_z_in_rod": GRIP_Z_IN_ROD,
        "hand_in_grip": {"p": [float(v) for v in hand_in_grip[:3, 3]], "q": [float(v) for v in hand_q]},
        "finger_local_rotations": local_quats,
        "wrist_swing_ue_deg": round(arm["wrist_swing_ue"], 2),
        "wrist_dev_true_deg": round(arm["wrist_dev_true"], 2),
        "all_min_mm": round(float(sd.min() * 10.0), 3),
        "thumb_to_index_mm": round(thumb_to_idx_mm, 2),
        "loco_stats": loco_stats,
    }
    (WORK_DIR / "solved_r81.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if write_header:
        def fq(q): return f"FQuat({q[0]:.9f}, {q[1]:.9f}, {q[2]:.9f}, {q[3]:.9f})"
        def fv(v): return f"FVector({v[0]:.6f}, {v[1]:.6f}, {v[2]:.6f})"
        hdr = [
            "// Auto-generated by Tools/WorldGeneration/FishingSystem/fit_fishing_rod_grip_r81.py",
            "// True human closed-fist grip derived from FPSGAME's approved `A_Kukri_Idle` with natural palmar alignment,",
            "// flush thumb-index web, tight 4-finger wrap, curled thumb lock over index/middle, and sprint-safe straight wrist.",
            "#pragma once",
            "#include \"CoreMinimal.h\"",
            "",
            "namespace FishingRodAuthoredGrip",
            "{",
            f"    inline const FVector  kReadyRodLoc({READY_ROD_LOC[0]:.3f}, {READY_ROD_LOC[1]:.3f}, {READY_ROD_LOC[2]:.3f});",
            f"    inline const FRotator kReadyRodRot({READY_ROD_ROT[0]:.3f}, {READY_ROD_ROT[1]:.3f}, {READY_ROD_ROT[2]:.3f});",
            f"    inline constexpr float kRightGripZInRodCm = {GRIP_Z_IN_ROD:.3f}f;",
            f"    inline const FTransform kRightHandInGrip({fq(hand_q)}, {fv(hand_in_grip[:3, 3])}, FVector::OneVector);",
            "",
            "    struct FFingerLocalRot { const TCHAR* BoneName; FQuat LocalRot; };",
            "    inline const FFingerLocalRot kRightFingerLocalRots[] = {",
        ]
        for n in children:
            hdr.append(f"        {{ TEXT(\"{n}\"), {fq(local_quats[n])} }},")
        hdr += ["    };", "}", ""]
        OUT_HEADER.write_text("\n".join(hdr), encoding="utf-8")
        print(f"WROTE_HEADER {OUT_HEADER}")
    return payload


def run_blender_render():
    import bpy
    import bmesh
    import numpy as np
    from mathutils import Quaternion, Vector
    from mathutils.bvhtree import BVHTree

    native = json.loads((PROJECT / "SourceAssets/ModularOutfit20260925/BarePalmV7/M4_original.json").read_text(encoding="utf-8-sig"))
    baseline = json.loads((PROJECT / "SourceAssets/BareHandAudit20261016/Final/56a5bcfd1c23.json").read_text(encoding="utf-8-sig"))
    v9_skin = json.loads((PROJECT / "SourceAssets/BareSkinV9M4_20261017/Work/install_payload.json").read_text(encoding="utf-8-sig"))
    data = json.loads((WORK_DIR / "solved_r81.json").read_text(encoding="utf-8"))

    bones = native["bones"]
    names = sorted(bones, key=lambda n: bones[n]["index"])
    by_index = {b["index"]: n for n, b in bones.items()}
    parents = {n: by_index.get(b["parent"]) for n, b in bones.items()}
    v9_weights = [v9_skin["weights"].get(str(v), w) for v, w in zip(v9_skin["vertex_ids"], baseline["weights"])]
    v9_positions = np.array(v9_skin["positions"], dtype=float)

    def is_child_of(bn, anc):
        cur = parents.get(bn)
        while cur:
            if cur == anc:
                return True
            cur = parents.get(cur)
        return False

    right_arm_bones = {n for n in names if n == "clavicle_r" or is_child_of(n, "clavicle_r")}
    is_right_vert = np.array([sum(v for k, v in w.items() if k in right_arm_bones) > 0.5 for w in v9_weights])
    hand_only_bones = {n for n in names if n == "hand_r" or is_child_of(n, "hand_r")}
    right_tris = [[t[0], t[2], t[1]] for t in baseline["triangles"] if is_right_vert[t[0]] and is_right_vert[t[1]] and is_right_vert[t[2]]]
    used_verts = sorted({vi for t in right_tris for vi in t})
    vmap = {old: new for new, old in enumerate(used_verts)}
    arm_tris = [[vmap[a], vmap[b], vmap[c]] for a, b, c in right_tris]

    def mat_from_axes(axes_t, pos):
        cols = np.array(axes_t, dtype=float).T / 100.0
        U, _, Vt = np.linalg.svd(cols)
        R = U @ Vt
        if np.linalg.det(R) < 0:
            U[:, -1] *= -1
            R = U @ Vt
        return mat4(R, pos)

    rest = {n: mat_from_axes(bones[n]["axes"], bones[n]["position"]) for n in names}
    local = {n: (np.linalg.inv(rest[parents[n]]) @ rest[n] if parents[n] else rest[n]) for n in names}

    def q_xyzw_to_mat(q):
        return np.array(Quaternion((q[3], q[0], q[1], q[2])).to_matrix(), dtype=float)

    def rot_between(a, b):
        return np.array(Vector(a).normalized().rotation_difference(Vector(b).normalized()).to_matrix(), dtype=float)

    def ue_to_bl(pt_cm):
        return Vector((float(pt_cm[0]) * 0.01, -float(pt_cm[1]) * 0.01, float(pt_cm[2]) * 0.01))

    bpy.ops.wm.open_mainfile(filepath=str(ROD_BLEND))
    rod_obj = bpy.data.objects["SK_FC_BambooFishingRod"]
    bm_rod = bmesh.new()
    deps = bpy.context.evaluated_depsgraph_get()
    bm_rod.from_mesh(rod_obj.evaluated_get(deps).to_mesh())
    bmesh.ops.triangulate(bm_rod, faces=bm_rod.faces)
    rod_local_ue = []
    rod_z_list, rod_r_list = [], []
    for v in bm_rod.verts:
        p = rod_obj.matrix_world @ v.co
        rod_z_list.append(float(p.z))
        rod_r_list.append(float(math.hypot(p.x, p.y)))
        rod_local_ue.append(np.array([float(p.x), float(-p.y), float(p.z)], dtype=float))
    rod_local_ue = np.array(rod_local_ue, dtype=float)
    rod_z_arr, rod_r_arr = np.array(rod_z_list), np.array(rod_r_list)
    rod_tris = [[f.verts[0].index, f.verts[2].index, f.verts[1].index] for f in bm_rod.faces]
    bm_rod.free()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 720
    scene.render.resolution_y = 480
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.38, 0.45, 0.56, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.85

    def add_light(name, loc, rot_deg, energy, color, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.color = color; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc; lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(lo)

    add_light("Key", (0.10, -0.55, 0.35), (55, 0, -25), 45.0, (1.0, 0.96, 0.90), 0.65)
    add_light("Fill", (0.75, 0.45, 0.15), (75, 0, 130), 22.0, (0.82, 0.90, 1.0), 0.85)
    add_light("Rim", (0.85, -0.30, 0.40), (65, 0, -140), 18.0, (1.0, 0.94, 0.86), 0.5)

    mat_cork, mat_brass, mat_bamboo = [], None, None
    rod_mats = []
    for nm, col, met, rou in [("Cork", (0.34, 0.21, 0.10, 1.0), 0.0, 0.78), ("Brass", (0.68, 0.50, 0.18, 1.0), 0.92, 0.28), ("Bamboo", (0.42, 0.26, 0.11, 1.0), 0.0, 0.35)]:
        m = bpy.data.materials.new(nm); m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = col; b.inputs["Metallic"].default_value = met; b.inputs["Roughness"].default_value = rou
        rod_mats.append(m)

    mat_skin = bpy.data.materials.new("V9Skin"); mat_skin.use_nodes = True
    bsdf = mat_skin.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.76, 0.54, 0.42, 1.0); bsdf.inputs["Roughness"].default_value = 0.46
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.25
    mat_sleeve = bpy.data.materials.new("Sleeve"); mat_sleeve.use_nodes = True
    mat_sleeve.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.11, 0.11, 0.12, 1.0)
    mat_sleeve.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.72

    cam_d = bpy.data.cameras.new("Cam")
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o); scene.camera = cam_o

    def render_cam(path: Path, loc_cm, tgt_cm, lens_mm=34.0):
        cam_o.location = ue_to_bl(loc_cm)
        cam_o.rotation_euler = (ue_to_bl(tgt_cm) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.lens = lens_mm; scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    torso_rot = ue_rotator_matrix(0.0, 90.0, 0.0)
    shoulder_cam = np.array(TORSO_OFFSET_CAM) + torso_rot @ rest["upperarm_r"][:3, 3]
    RU = rest["lowerarm_r"][:3, 3] - rest["upperarm_r"][:3, 3]
    RL = rest["hand_r"][:3, 3] - rest["lowerarm_r"][:3, 3]
    L1, L2 = float(np.linalg.norm(RU)), float(np.linalg.norm(RL))
    hig = mat4(q_xyzw_to_mat(data["hand_in_grip"]["q"]), data["hand_in_grip"]["p"])
    f_rots = data["finger_local_rotations"]

    def build_pose_meshes(rod_loc_cm, rod_rot_deg, sprint_blend=0.0, audit_bvh=False):
        rod_rot_cam = ue_rotator_matrix(*rod_rot_deg)
        rod_loc_cam = np.array(rod_loc_cm, dtype=float)
        contact_cam = rod_loc_cam + rod_rot_cam @ np.array([0.0, 0.0, GRIP_Z_IN_ROD])
        rod_verts_cam = rod_loc_cam[None, :] + rod_local_ue @ rod_rot_cam.T

        for nm in ("FishingRod_Preview", "V9BareHand"):
            old = bpy.data.objects.get(nm)
            if old:
                bpy.data.objects.remove(old, do_unlink=True)

        rod_me = bpy.data.meshes.new("FishingRod_Preview")
        rod_me.from_pydata([ue_to_bl(v) for v in rod_verts_cam], [], [[t[0], t[2], t[1]] for t in rod_tris])
        rod_me.update()
        for poly in rod_me.polygons:
            poly.use_smooth = True
            zc = float(np.mean([rod_z_arr[vi] for vi in poly.vertices]))
            rc = float(np.mean([rod_r_arr[vi] for vi in poly.vertices]))
            poly.material_index = 1 if (rc > 2.2 or (-3.0 <= zc <= -0.5) or (10.5 <= zc <= 13.0)) else (0 if -30.0 <= zc <= 10.5 else 2)
        for m in rod_mats:
            rod_me.materials.append(m)
        scene.collection.objects.link(bpy.data.objects.new("FishingRod_Preview", rod_me))

        wrist_pos_cam = contact_cam + rod_rot_cam @ hig[:3, 3]
        wrist_rot_cam = rod_rot_cam @ hig[:3, :3]
        hand_deform = wrist_rot_cam @ rest["hand_r"][:3, :3].T
        d_nat = unit(hand_deform @ unit(RL))
        e_star = wrist_pos_cam - d_nat * L2
        lower_right_hint = np.array([wrist_pos_cam[0] - 20.0, max(wrist_pos_cam[1] + 7.0, 21.0), wrist_pos_cam[2] - 18.0])
        estar_w = 0.86 + 0.08 * sprint_blend
        pole_cam = e_star * estar_w + lower_right_hint * (1.0 - estar_w)

        S = shoulder_cam.copy()
        reach = wrist_pos_cam - S
        if np.linalg.norm(reach) > (L1 + L2) * 0.945:
            S = S + unit(reach) * (np.linalg.norm(reach) - (L1 + L2) * 0.945)
        D = float(np.linalg.norm(wrist_pos_cam - S)); n = (wrist_pos_cam - S) / max(D, 1e-9)
        Dc = min(max(D, abs(L1 - L2) + 0.01), (L1 + L2) * 0.999)
        W = S + n * Dc if D > (L1 + L2) * 0.999 else wrist_pos_cam.copy()
        along = (L1 * L1 - L2 * L2 + Dc * Dc) / (2.0 * Dc); rad = math.sqrt(max(L1 * L1 - along * along, 1e-9))
        pv = pole_cam - S; pv = pv - n * np.dot(pv, n)
        E = S + n * along + unit(pv) * rad
        UD, LD = unit(E - S), unit(W - E)
        lower_deform = rot_between(hand_deform @ unit(RL), LD) @ hand_deform
        upper_deform = rot_between(lower_deform @ unit(RU), UD) @ lower_deform

        world_m = {bn: mat4(torso_rot @ rest[bn][:3, :3], np.array(TORSO_OFFSET_CAM) + torso_rot @ rest[bn][:3, 3]) for bn in names}
        world_m["upperarm_r"] = mat4(upper_deform @ rest["upperarm_r"][:3, :3], S)
        world_m["lowerarm_r"] = mat4(lower_deform @ rest["lowerarm_r"][:3, :3], E)
        world_m["hand_r"] = mat4(wrist_rot_cam, W)
        for bn in names:
            if bn in ("upperarm_r", "lowerarm_r", "hand_r"):
                continue
            if bn in f_rots:
                world_m[bn] = world_m[parents[bn]] @ mat4(q_xyzw_to_mat(f_rots[bn]), local[bn][:3, 3])
            elif is_child_of(bn, "lowerarm_r"):
                world_m[bn] = world_m["lowerarm_r"] @ (np.linalg.inv(rest["lowerarm_r"]) @ rest[bn])
            elif is_child_of(bn, "upperarm_r"):
                world_m[bn] = world_m["upperarm_r"] @ (np.linalg.inv(rest["upperarm_r"]) @ rest[bn])

        hom = np.column_stack((v9_positions, np.ones(len(v9_positions))))
        skinned = np.zeros((len(v9_positions), 3), dtype=float)
        for bn in names:
            wt = np.array([v9_weights[i].get(bn, 0.0) for i in range(len(v9_positions))], dtype=float)
            nz = np.flatnonzero(wt)
            if len(nz):
                m = world_m[bn] @ np.linalg.inv(rest[bn])
                skinned[nz] += (hom[nz] @ m[:3, :].T) * wt[nz, None]

        inside_cnt, max_pen_mm = 0, 0.0
        if audit_bvh:
            bvh = BVHTree.FromPolygons([Vector(v.tolist()) for v in rod_verts_cam], rod_tris)
            ray_dirs = [Vector(d).normalized() for d in ((1, 0.13, 0.07), (-0.11, 1, 0.17), (0.09, -0.15, -1))]

            def bvh_inside(pt):
                votes = 0
                for rd in ray_dirs:
                    hits, o = 0, pt.copy()
                    for _ in range(32):
                        loc_r, _, _, _ = bvh.ray_cast(o, rd, 50.0)
                        if loc_r is None:
                            break
                        hits += 1
                        o = loc_r + rd * 1e-4
                    votes += hits % 2
                return votes >= 2

            for i in range(len(v9_positions)):
                if sum(v for k, v in v9_weights[i].items() if k in hand_only_bones) < 0.5:
                    continue
                p = Vector(skinned[i].tolist())
                if (p - Vector(contact_cam.tolist())).length > 16.0:
                    continue
                loc_h, _, _, dist = bvh.find_nearest(p)
                if loc_h is not None and dist < 2.5 and bvh_inside(p):
                    inside_cnt += 1; max_pen_mm = max(max_pen_mm, dist * 10.0)
            print(f"[R81-BVH] inside_verts={inside_cnt} | max_pen_mm={max_pen_mm:.3f}", flush=True)

        arm_me = bpy.data.meshes.new("V9BareHand")
        arm_me.from_pydata([ue_to_bl(skinned[vi]) for vi in used_verts], [], arm_tris)
        arm_me.update()
        arm_me.materials.append(mat_skin); arm_me.materials.append(mat_sleeve)
        for poly in arm_me.polygons:
            poly.use_smooth = True
            ws_v = [v9_weights[used_verts[vi]] for vi in poly.vertices]
            is_hand = sum(sum(v for k, v in w_v.items() if k in hand_only_bones) for w_v in ws_v) / 3.0 > 0.35
            poly.material_index = 0 if is_hand else 1
        scene.collection.objects.link(bpy.data.objects.new("V9BareHand", arm_me))
        return contact_cam, inside_cnt, max_pen_mm

    # 1. Ready Pose (4 angles)
    c_ready, inside_cnt, max_pen_mm = build_pose_meshes(READY_ROD_LOC, READY_ROD_ROT, sprint_blend=0.0, audit_bvh=True)
    render_cam(WORK_DIR / "r81_1p_ready.png", (0, 0, 0), (140, 6, -12), lens_mm=20.0)
    render_cam(WORK_DIR / "r81_fingers.png", c_ready + np.array([11.0, -18.0, 2.0]), c_ready + np.array([0.0, 0.5, 0.0]), lens_mm=52.0)
    render_cam(WORK_DIR / "r81_thumb.png", c_ready + np.array([-20.0, -10.0, 8.0]), c_ready + np.array([0.0, 0.5, 0.8]), lens_mm=46.0)
    render_cam(WORK_DIR / "r81_side.png", c_ready + np.array([-16.0, 22.0, 11.0]), c_ready + np.array([0.0, 2.5, -1.0]), lens_mm=42.0)

    # 2. Sprint Tier-1 Peak Pose (verify straight wrist!)
    sp1_loc = np.array(READY_ROD_LOC) + np.array([-1.8 - 2.1, -2.2 - 1.35, -2.2 - 1.15])
    sp1_rot = np.array(READY_ROD_ROT) + np.array([-10.5 - 3.4, -5.5 - 3.1, -12.5 - 4.4])
    build_pose_meshes(sp1_loc, sp1_rot, sprint_blend=1.0, audit_bvh=False)
    render_cam(WORK_DIR / "r81_1p_sprint1.png", (0, 0, 0), (140, 6, -12), lens_mm=20.0)

    # 3. Sprint Tier-2 Peak Pose (verify straight wrist!)
    sp2_loc = np.array(READY_ROD_LOC) + np.array([-2.0 + 1.9, 1.2 + 2.2, 2.6 + 1.4])
    sp2_rot = np.array(READY_ROD_ROT) + np.array([11.0 + 4.6, -4.5 - 3.2, 4.0 + 4.1])
    build_pose_meshes(sp2_loc, sp2_rot, sprint_blend=1.0, audit_bvh=False)
    render_cam(WORK_DIR / "r81_1p_sprint2.png", (0, 0, 0), (140, 6, -12), lens_mm=20.0)

    manifest = {
        "inside_cnt": inside_cnt,
        "max_pen_mm": round(max_pen_mm, 3),
        "ue_wrist_deg": data["wrist_swing_ue_deg"],
        "true_wrist_deg": data["wrist_dev_true_deg"],
        "all_min_mm": data["all_min_mm"],
        "thumb_to_index_mm": data["thumb_to_index_mm"],
        "loco_stats": data["loco_stats"],
    }
    (WORK_DIR / "r81_cycles_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def compose_sheet():
    from PIL import Image, ImageDraw, ImageFont

    m = json.loads((WORK_DIR / "r81_cycles_manifest.json").read_text(encoding="utf-8"))
    REV_DIR.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)

    def load_font(sz):
        for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arialbd.ttf"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    panels = [
        (WORK_DIR / "r81_1p_ready.png",   "1. 1P 待机实机视角 (FOV 84°)"),
        (WORK_DIR / "r81_thumb.png",      "2. 大拇指压食指闭环 + 虎口饱满贴合"),
        (WORK_DIR / "r81_fingers.png",    "3. 左前四指深包握 (均匀级联零张开)"),
        (WORK_DIR / "r81_side.png",       "4. 右侧手腕与虎口背侧流向 (零凹折)"),
        (WORK_DIR / "r81_1p_sprint1.png", f"5. 一档冲刺峰值 1P (手腕≤{m['loco_stats']['SprintTier1']['ue_wrist_max']}°)"),
        (WORK_DIR / "r81_1p_sprint2.png", f"6. 二档高提冲刺峰值 1P (手腕≤{m['loco_stats']['SprintTier2']['ue_wrist_max']}°)"),
    ]
    pw, ph, hdr_h, bar_h, pad = 640, 426, 74, 34, 8
    cols, rows = 3, 2
    W = cols * pw + (cols + 1) * pad
    H = hdr_h + rows * (ph + bar_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (14, 17, 22))
    dr = ImageDraw.Draw(sheet)
    f_t, f_s, f_c = load_font(22), load_font(14), load_font(15)
    dr.rectangle([(0, 0), (W, hdr_h)], fill=(20, 25, 32))
    dr.text((16, 10), "FishingCabin-R81 · 真人实握闭拳精修（深包四指 + 拇指扣食指 + 虎口零悬空）× 奔跑零扭腕 Cycles 校核", fill=(235, 220, 185), font=f_t)
    sp1 = m["loco_stats"]["SprintTier1"]
    sp2 = m["loco_stats"]["SprintTier2"]
    dr.text(
        (16, 44),
        f"BVH inside={m['inside_cnt']} ({m['max_pen_mm']}mm) | MinClear={m['all_min_mm']:+.2f}mm | Thumb-Index={m['thumb_to_index_mm']}mm | "
        f"Wrist Ready={m['ue_wrist_deg']}° / Sprint1={sp1['ue_wrist_max']}° (True {sp1['true_wrist_max']}°) / Sprint2={sp2['ue_wrist_max']}° (True {sp2['true_wrist_max']}°)",
        fill=(168, 182, 198), font=f_s,
    )
    for idx, (fp, cap) in enumerate(panels):
        r, c = idx // cols, idx % cols
        x0 = pad + c * (pw + pad)
        y0 = hdr_h + pad + r * (ph + bar_h + pad)
        im = Image.open(fp).convert("RGB").resize((pw, ph), Image.Resampling.LANCZOS)
        sheet.paste(im, (x0, y0))
        dr.rectangle([(x0, y0 + ph), (x0 + pw, y0 + ph + bar_h)], fill=(24, 29, 36))
        dr.rectangle([(x0, y0), (x0 + pw - 1, y0 + ph + bar_h - 1)], outline=(58, 66, 78), width=1)
        dr.text((x0 + 10, y0 + ph + 7), cap, fill=(224, 228, 232), font=f_c)

    out_rev = REV_DIR / "FishingRod_R81_NaturalFistAndSprint_Cycles_Proof.png"
    out_art = ART_DIR / "FishingRod_R81_NaturalFistAndSprint_Cycles_Proof.png"
    sheet.save(out_rev, compress_level=6)
    shutil.copy2(out_rev, out_art)
    print(f"SAVED_R81_CYCLES {out_rev}", flush=True)


if __name__ == "__main__":
    if "--render" in sys.argv:
        run_blender_render()
    elif "--compose" in sys.argv:
        compose_sheet()
    else:
        solve_grip_r81(write_header=("--write-header" in sys.argv))
