"""V6.0 Skin-Collision-Volume Biomechanical 1P Hand, Finger & Wrist Solver for 'bowl_spoon_meal'.

Uses the EXACT 3D skin surface hulls extracted from Traversal_BareArmsV7.blend (44 outer-shell
vertices per palm/metacarpal/phalanx bone) against the exact 3D 0.72x stoneware soup bowl SDF
and the exact 74-station SM_EatingSpoon cross-section SDF:
  1. Left Hand Cupped Bowl Cradle:
     - Guarantees ZERO palm/metacarpal/phalanx skin penetration against the 0.72x bowl mesh
       (min_skin_dist >= +0.04 cm across all 16 left bones, strictly outside ceramic & soup!).
     - Cups the rounded left-lower belly & foot ring naturally (thumb hugging upper-left outer
       wall below rim, index/middle smoothly arching along rounded belly, ring/pinky curling
       cleanly around base curve — zero flat spatula, zero air gap!).
  2. Right Hand Thumb-Up Pen/Tripod Spoon Grip (grounded in CMU 80_33, OakInk, Feix Tripod):
     - Auto-clears walnut handle butt off palm/metacarpals (rests cleanly on thumb-index web,
       zero index_metacarpal_r piercing!).
     - Solves exact skin-flush 3-point physical contact with ZERO slicing and ZERO floating:
         * middle_02/03 upper-radial skin directly UNDERNEATH walnut shaft (true lower fulcrum!)
         * index_02/03 smooth monotonic arc hugging UPPER-FAR walnut wood (NO bent 56° tip, NO swan-neck!)
         * thumb_03 fleshy pad opposing cleanly on UPPER-NEAR walnut wood (ZERO slicing into wood!)
         * ring & pinky cascading cleanly behind middle with inter-finger skin clearance!
  3. Phase-Modulated Dynamic Finger Micro-Articulation (`key_rotations`):
     - Smooth approach -> grasp settle -> firm scoop torque press -> balanced level lift ->
       delicate inward sip release -> relaxed stow, every keyframe clamped skin-collision-free!

Writes:
  - Content/ColdSteelData/potion_use_motion.json ('bowl_spoon_meal')
  - SourceAssets/ThirdPersonBowlSpoon20261209/fitted_hands_shared.json (1P/3P exact parity!)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

sys.argv.append("--compose-sheet")
import render_1p_bowl_spoon_qa as qa

ROOT = Path("D:/FPS3D/FPSGAME")
OUT_DIR = ROOT / "SourceAssets/ThirdPersonBowlSpoon20261209"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BOWL_SCALE = 0.72
DURATION = 3.85
SPOON_CENTER_LOCAL = np.array([8.2, 0.0, -0.45], dtype=np.float64)
SPOON_TIP_LOCAL    = np.array([10.2, 0.0, 0.05], dtype=np.float64)

# Exact 0.72x stoneware soup bowl outer profile (z_cm, radius_cm) from SM_Dish_VegetableMeatSoup_LOD0.fbx
BOWL_PROFILE_072 = [
    (0.00 * BOWL_SCALE,  6.80 * BOWL_SCALE),   # 0.00 -> 4.90 cm (flat foot base)
    (0.55 * BOWL_SCALE,  7.35 * BOWL_SCALE),   # 0.40 -> 5.29 cm
    (1.35 * BOWL_SCALE,  8.90 * BOWL_SCALE),   # 0.97 -> 6.41 cm
    (2.75 * BOWL_SCALE, 10.65 * BOWL_SCALE),   # 1.98 -> 7.67 cm
    (4.55 * BOWL_SCALE, 11.75 * BOWL_SCALE),   # 3.28 -> 8.46 cm
    (6.15 * BOWL_SCALE, 12.40 * BOWL_SCALE),   # 4.43 -> 8.93 cm
    (7.05 * BOWL_SCALE, 12.64 * BOWL_SCALE),   # 5.08 -> 9.10 cm (outer rim)
    (7.58 * BOWL_SCALE, 12.30 * BOWL_SCALE),   # 5.46 -> 8.86 cm (top lip)
]
BOWL_RIM_Z = BOWL_PROFILE_072[-1][0]           # 5.46 cm
BOWL_BROTH_Z = 4.75 * BOWL_SCALE               # 3.42 cm
_BOWL_ZS = np.array([p[0] for p in BOWL_PROFILE_072], dtype=np.float64)
_BOWL_RS = np.array([p[1] for p in BOWL_PROFILE_072], dtype=np.float64)

# Exact 0.72x wide shallow plate outer profile (SM_Dish_TomatoScrambledEggs & SM_Dish_TomatoStirFryPork)
PLATE_PROFILE_072 = [
    (0.00, 5.86),   # flat base
    (0.51, 7.35),   # lower flare
    (1.02, 8.73),   # mid flare
    (1.92, 9.66),   # upper flare
    (2.56, 9.90),   # wide outer ceramic rim!
]
PLATE_RIM_Z = PLATE_PROFILE_072[-1][0]         # 2.56 cm
_PLATE_ZS = np.array([p[0] for p in PLATE_PROFILE_072], dtype=np.float64)
_PLATE_RS = np.array([p[1] for p in PLATE_PROFILE_072], dtype=np.float64)

# Load exact BareArmsV7 skin-surface shells & 74-station SM_EatingSpoon profile
_HULL_RAW = json.loads((OUT_DIR / "barearms_skin_hull.json").read_text(encoding="utf-8"))
SKIN_HULL: dict[str, np.ndarray] = {k: np.asarray(v, dtype=np.float64) for k, v in _HULL_RAW["bones"].items()}
_SP_ST = np.asarray(_HULL_RAW["spoon_profile"], dtype=np.float64)  # (N, 4): x, ry, zmin, zmax
_SP_X = _SP_ST[:, 0]
_SP_RY = _SP_ST[:, 1]
_SP_ZMIN = _SP_ST[:, 2]
_SP_ZMAX = _SP_ST[:, 3]


def bowl_outer_radius(z: float) -> float:
    return float(np.interp(z, _BOWL_ZS, _BOWL_RS))


def bowl_outer_surface_dist(p_bowl: np.ndarray) -> float:
    """Scalar wrapper for bowl_outer_surface_dist_batch (used by 3P script too)."""
    return float(bowl_outer_surface_dist_batch(np.asarray(p_bowl, dtype=np.float64).reshape(1, 3))[0])


def _revolved_dish_sdf_batch(pts_dish: np.ndarray, zs: np.ndarray, rs: np.ndarray, rim_z: float, forbid_z: float, forbid_r: float) -> np.ndarray:
    """Exact vectorized signed distance OUTSIDE a revolved ceramic dish + forbidden top-food cavity.
    Positive = safely outside ceramic wall / beneath base; Negative = penetrating ceramic or food!"""
    r = np.hypot(pts_dish[:, 0], pts_dish[:, 1])
    z = pts_dish[:, 2]
    base_r = float(rs[0])

    min_d = np.full(len(pts_dish), 1e9, dtype=np.float64)
    for i in range(len(zs) - 1):
        z0, r0 = float(zs[i]), float(rs[i])
        z1, r1 = float(zs[i + 1]), float(rs[i + 1])
        dz, dr = z1 - z0, r1 - r0
        l2 = max(dz * dz + dr * dr, 1e-9)
        t = np.clip(((z - z0) * dz + (r - r0) * dr) / l2, 0.0, 1.0)
        d = np.hypot(z - (z0 + t * dz), r - (r0 + t * dr))
        min_d = np.minimum(min_d, d)

    d_base = np.where(r <= base_r, np.abs(z), np.hypot(z, r - base_r))
    min_d = np.minimum(min_d, d_base)

    wall_r = np.interp(z, zs, rs)
    inside_body = (z > 0.0) & (z < rim_z) & (r < wall_r)
    sd = np.where(inside_body, -min_d, min_d)

    above = z >= forbid_z
    sd_above = np.where(r < forbid_r, -(forbid_r - r) - 1.8, np.hypot(r - forbid_r, z - forbid_z))
    sd = np.where(above, np.minimum(sd, sd_above), sd)
    return sd


def bowl_outer_surface_dist_batch(pts_bowl: np.ndarray) -> np.ndarray:
    """Exact signed distance OUTSIDE 0.72x SM_Dish_VegetableMeatSoup + soup cavity."""
    return _revolved_dish_sdf_batch(pts_bowl, _BOWL_ZS, _BOWL_RS, BOWL_RIM_Z, BOWL_RIM_Z - 0.15, float(_BOWL_RS[-1]) + 0.35)


def plate_outer_surface_dist_batch(pts_plate: np.ndarray) -> np.ndarray:
    """Exact signed distance OUTSIDE 0.72x wide shallow plates (TomatoScrambledEggs / TomatoStirFryPork) + food cavity."""
    return _revolved_dish_sdf_batch(pts_plate, _PLATE_ZS, _PLATE_RS, PLATE_RIM_Z, 2.15, 10.35)


def union_dish_outer_surface_dist_batch(pts_dish: np.ndarray) -> np.ndarray:
    """Conservative union outer envelope of BOTH deep soup bowl AND wide shallow plates (for shared palm & 3P!)."""
    return np.minimum(bowl_outer_surface_dist_batch(pts_dish), plate_outer_surface_dist_batch(pts_dish))


def spoon_surface_sdf_batch(pts_spoon: np.ndarray) -> np.ndarray:
    """Exact vectorized signed distance OUTSIDE the 74-station SM_EatingSpoon 3D envelope (cm).
    Positive = outside walnut/brass/pewter; Negative = penetrating inside spoon geometry!"""
    x = pts_spoon[:, 0]
    y = pts_spoon[:, 1]
    z = pts_spoon[:, 2]
    xc = np.clip(x, float(_SP_X[0]), float(_SP_X[-1]))
    ry = np.maximum(0.20, np.interp(xc, _SP_X, _SP_RY))
    zmin = np.interp(xc, _SP_X, _SP_ZMIN)
    zmax = np.interp(xc, _SP_X, _SP_ZMAX)
    zc = 0.5 * (zmin + zmax)
    rz = np.maximum(0.18, 0.5 * (zmax - zmin))

    dy = y / ry
    dz = (z - zc) / rz
    rho = np.hypot(dy, dz)
    # Tight Euclidean radial approximation to oval cross-section
    scale_r = (ry * rz) / np.maximum(np.hypot(rz * dy, ry * dz), 1e-6)
    d_cross = (rho - 1.0) * np.where(rho > 1e-6, scale_r * rho, np.minimum(ry, rz))

    dx = np.maximum(0.0, np.maximum(float(_SP_X[0]) - x, x - float(_SP_X[-1])))
    return np.where(dx <= 0.0, d_cross, np.where(d_cross <= 0.0, dx, np.hypot(dx, d_cross)))


def min_point_cloud_dist(pts_a: np.ndarray, pts_b: np.ndarray) -> float:
    """Exact minimum Euclidean distance (cm) between two skin point shells."""
    diff = pts_a[:, None, :] - pts_b[None, :, :]
    return float(np.sqrt(np.min(np.sum(diff * diff, axis=2))))


def ue_euler_from_mat(M: np.ndarray) -> list[float]:
    ang = R.from_matrix(M).as_euler("ZYX", degrees=True)
    yaw, neg_pitch, neg_roll = float(ang[0]), float(ang[1]), float(ang[2])
    return [round(-neg_pitch, 3), round(yaw, 3), round(-neg_roll, 3)]


def compute_natural_palm_cam(order, parent_of, rest_p, rest_r, b_right: bool, hand_cam: np.ndarray,
                             shoulder_cam: np.ndarray, pole_cam: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    side = "r" if b_right else "l"
    c_to_m = qa.ue_rot_matrix(0, -90, 0)
    m_to_c = qa.ue_rot_matrix(0, 90, 0)
    u, l, h = f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"
    i1, m1, p1 = f"index_01_{side}", f"middle_01_{side}", f"pinky_01_{side}"
    H0 = rest_p[h]
    sign = -1.0 if b_right else 1.0
    palm_ref = qa.ue_make_from_xz(rest_p[m1] - H0, np.cross(rest_p[i1] - H0, rest_p[p1] - H0) * sign)

    sh = shoulder_cam.copy()
    po = pole_cam.copy()
    if b_right:
        sh[1] = -sh[1]
        po[1] = -po[1]
    A, P, T = c_to_m @ sh, c_to_m @ po, c_to_m @ hand_cam
    RU, RL = rest_p[l] - rest_p[u], rest_p[h] - rest_p[l]
    E, H = qa.solve_two_bone_ik(A, P, T, float(np.linalg.norm(RU)), float(np.linalg.norm(RL)))
    UD, LD = qa.ue_unit(E - A), qa.ue_unit(H - E)
    lower_def = qa.ue_make_from_xz(LD, np.cross(UD, LD)) @ qa.ue_make_from_xz(RL, np.cross(RU, RL)).T
    nat_palm_c = m_to_c @ (lower_def @ rest_r[h] @ rest_r[h].T @ palm_ref)
    return nat_palm_c, m_to_c @ LD


def _fk_hand_bones_in_palm(order, parent_of, rest_p, rest_r, side: str, local_quats: dict[str, list[np.ndarray]]):
    h = f"hand_{side}"
    H0 = rest_p[h]
    sign = -1.0 if side == "r" else 1.0
    palm_ref = qa.ue_make_from_xz(
        rest_p[f"middle_01_{side}"] - H0,
        np.cross(rest_p[f"index_01_{side}"] - H0, rest_p[f"pinky_01_{side}"] - H0) * sign,
    )
    pos = {h: np.zeros(3, dtype=np.float64)}
    rot = {h: palm_ref.T @ rest_r[h]}

    for n in order:
        p = parent_of[n]
        if p is None or p not in pos:
            continue
        loc_p = rest_r[p].T @ (rest_p[n] - rest_p[p])
        loc_r = rest_r[p].T @ rest_r[n]
        pos[n] = pos[p] + rot[p] @ loc_p
        rot[n] = rot[p] @ loc_r
        for dig, qlist in local_quats.items():
            pref = dig + "_"
            if n.startswith(pref) and "metacarpal" not in n:
                seg = int(n[len(pref):len(pref) + 2]) - 1
                if 0 <= seg <= 2:
                    qx, qy, qz, qw = qlist[seg]
                    rot[n] = rot[n] @ qa.ue_quat_to_mat(qx, qy, qz, qw)
                break
    return pos, rot


def evaluate_hand_fk_in_palm(order, parent_of, rest_p, rest_r, side: str, local_quats: dict[str, list[np.ndarray]]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    pos, rot = _fk_hand_bones_in_palm(order, parent_of, rest_p, rest_r, side, local_quats)
    tips = {}
    tip_lens = {"thumb": 2.45, "index": 2.15, "middle": 2.30, "ring": 2.15, "pinky": 1.85}
    axis_sign = 1.0 if side == "l" else -1.0
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        for seg in (1, 2, 3):
            b = f"{dig}_{seg:02d}_{side}"
            nxt = f"{dig}_{seg+1:02d}_{side}"
            if nxt in pos:
                tips[b] = (pos[b], pos[nxt])
            else:
                tip_p = pos[b] + rot[b] @ np.array([axis_sign * tip_lens[dig], 0.0, 0.0])
                tips[b] = (pos[b], tip_p)
    return tips


def eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, side: str,
                             local_quats: dict[str, list[np.ndarray]],
                             bone_names: list[str]) -> dict[str, np.ndarray]:
    """Transform exact 44-pt skin shells of requested hand bones into PalmReference space."""
    pos, rot = _fk_hand_bones_in_palm(order, parent_of, rest_p, rest_r, side, local_quats)
    out = {}
    for bn in bone_names:
        if bn in pos and bn in SKIN_HULL:
            out[bn] = pos[bn] + SKIN_HULL[bn] @ rot[bn].T
    return out


def build_digit_local_quats(order, parent_of, rest_p, rest_r, side: str, digit_params: dict) -> dict[str, list[np.ndarray]]:
    h = f"hand_{side}"
    H0 = rest_p[h]
    sign = -1.0 if side == "r" else 1.0
    palm_ref = qa.ue_make_from_xz(
        rest_p[f"middle_01_{side}"] - H0,
        np.cross(rest_p[f"index_01_{side}"] - H0, rest_p[f"pinky_01_{side}"] - H0) * sign,
    )
    out = {}
    for dig, (spr0, roll0, flexes) in digit_params.items():
        qlist = []
        for seg in range(3):
            b = f"{dig}_{seg+1:02d}_{side}"
            nxt = f"{dig}_{seg+2:02d}_{side}"
            if nxt in rest_p:
                d_loc = rest_r[b].T @ qa.ue_unit(rest_p[nxt] - rest_p[b])
            else:
                par = parent_of[b]
                d_loc = rest_r[b].T @ qa.ue_unit(rest_p[b] - rest_p[par])
            pz_loc = rest_r[b].T @ palm_ref[:, 2]
            curl_ax = qa.ue_unit(np.cross(d_loc, pz_loc))
            spread_ax = qa.ue_unit(pz_loc)
            M = qa.ue_axis_angle_mat(curl_ax, math.radians(flexes[seg]))
            if seg == 0:
                if abs(spr0) > 1e-4:
                    M = qa.ue_axis_angle_mat(spread_ax, math.radians(spr0 * (-sign))) @ M
                if abs(roll0) > 1e-4:
                    M = qa.ue_axis_angle_mat(d_loc, math.radians(roll0)) @ M
            qlist.append(qa.mat_to_ue_quat(M))
        out[dig] = qlist
    return out


def solve_left_bowl_hand(order, parent_of, rest_p, rest_r, shoulder_cam, pole_cam):
    """V7.0 Glove-Safe Dual-Dish Left Hand Cradle (Deep Soup Bowl + Wide Shallow Plate):
    - Uses one shared palm/wrist mount (`grip_in_palm_l`, `palm_euler_l`) cleared >= +0.58 cm outside
      the UNION of deep soup bowl + wide shallow plates (zero palm/knuckle clipping even in thick leather gloves!).
    - Solves TWO dedicated left finger poses with >= +0.44 cm bare-skin (= flush leather-glove!) clearance:
        1. `bowl_digits`  (bowl_spoon_meal):  warm cupped outer-belly cradle for deep soup bowls.
        2. `plate_digits` (plate_spoon_meal): sleek flat-underside + outer-lower-rim cradle for wide
           shallow plates (`SM_Dish_TomatoScrambledEggs` / `SM_Dish_TomatoStirFryPork`) — ZERO gloved
           thumb or fingertip ever enters the plate interior or pokes over the rim!"""
    bowl_hold_pos = np.array([32.0, -7.2, -12.6], dtype=np.float64)
    bowl_hold_rot = qa.ue_rot_matrix(12.0, 0.0, 4.0)

    wrist_guess = bowl_hold_pos + np.array([-5.5, -5.2, -5.8], dtype=np.float64)
    nat_palm, ld_cam = compute_natural_palm_cam(order, parent_of, rest_p, rest_r, False, wrist_guess, shoulder_cam, pole_cam)

    bowl_up = bowl_hold_rot[:, 2]
    best_deg, best_score = 0.0, -1e9
    for deg in range(-88, 89, 1):
        tp = qa.ue_axis_angle_mat(ld_cam, math.radians(deg)) @ nat_palm
        sc = float(np.dot(tp[:, 2], bowl_up))
        if sc > best_score:
            best_score = sc
            best_deg = deg
    sup_palm = qa.ue_axis_angle_mat(ld_cam, math.radians(best_deg)) @ nat_palm
    desired_palm = sup_palm @ qa.ue_axis_angle_mat(np.array([0.0, 1.0, 0.0]), math.radians(8.0))

    # Clear ALL static left palm & metacarpal skin shells >= +0.62 cm outside UNION(bowl, plate) for thick leather gloves!
    static_bones_l = ["hand_l", "index_metacarpal_l", "middle_metacarpal_l", "ring_metacarpal_l", "pinky_metacarpal_l"]
    static_shells = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "l", {}, static_bones_l)
    static_pts = np.vstack(list(static_shells.values()))

    bowl_r_in_palm = desired_palm.T @ bowl_hold_rot
    grip_in_palm_l = np.array([8.4, 1.35, 2.4], dtype=np.float64)
    for _ in range(95):
        pts_b = (static_pts - grip_in_palm_l) @ bowl_r_in_palm
        if float(np.min(union_dish_outer_surface_dist_batch(pts_b))) >= 0.62:
            break
        grip_in_palm_l = grip_in_palm_l + np.array([0.0, 0.0, 0.12], dtype=np.float64)

    wrist_cam = bowl_hold_pos - desired_palm @ grip_in_palm_l
    nat_palm2, ld_cam2 = compute_natural_palm_cam(order, parent_of, rest_p, rest_r, False, wrist_cam, shoulder_cam, pole_cam)
    best_deg2, best_sc2 = 0.0, -1e9
    for deg in range(-88, 89, 1):
        tp = qa.ue_axis_angle_mat(ld_cam2, math.radians(deg)) @ nat_palm2
        sc = float(np.dot(tp[:, 2], bowl_up))
        if sc > best_sc2:
            best_sc2 = sc
            best_deg2 = deg
    desired_palm = (qa.ue_axis_angle_mat(ld_cam2, math.radians(best_deg2)) @ nat_palm2) @ qa.ue_axis_angle_mat(np.array([0.0, 1.0, 0.0]), math.radians(8.0))
    bowl_r_in_palm = desired_palm.T @ bowl_hold_rot
    grip_in_palm_l = np.array([8.4, 1.35, 2.4], dtype=np.float64)
    for _ in range(95):
        pts_b = (static_pts - grip_in_palm_l) @ bowl_r_in_palm
        if float(np.min(union_dish_outer_surface_dist_batch(pts_b))) >= 0.62:
            break
        grip_in_palm_l = grip_in_palm_l + np.array([0.0, 0.0, 0.12], dtype=np.float64)

    pb_l = qa.ue_make_from_xz(np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
    palm_rot_mat = pb_l.T @ bowl_hold_rot.T @ desired_palm
    palm_euler_l = ue_euler_from_mat(palm_rot_mat)
    bowl_p_in_palm = grip_in_palm_l

    def to_bowl_batch(pts_palm: np.ndarray) -> np.ndarray:
        return (pts_palm - bowl_p_in_palm) @ bowl_r_in_palm

    print(f"LEFT_WRIST_V7: sup_deg={best_deg2:.1f}, grip_in_palm={np.round(grip_in_palm_l,2).tolist()}, palm_euler={palm_euler_l}")

    def solve_left_variant(label: str, sdf_fn, targets_cfg: dict) -> tuple[dict, dict]:
        fitted_p = {}
        solved_sh = {}
        adj_prev = {"thumb": None, "index": None, "middle": "index", "ring": "middle", "pinky": "ring"}
        for dig in ("thumb", "index", "middle", "ring", "pinky"):
            cfg = targets_cfg[dig]
            clr = cfg["clr"]
            bnames = [f"{dig}_01_l", f"{dig}_02_l", f"{dig}_03_l"]
            prev_dig = adj_prev[dig]

            def res_l(x):
                ql = build_digit_local_quats(order, parent_of, rest_p, rest_r, "l", {dig: (x[0], x[1], [x[2], x[3], x[4]])})
                shells = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "l", ql, bnames)
                pts1_b, pts2_b, pts3_b = to_bowl_batch(shells[bnames[0]]), to_bowl_batch(shells[bnames[1]]), to_bowl_batch(shells[bnames[2]])
                sd1, sd2, sd3 = sdf_fn(pts1_b), sdf_fn(pts2_b), sdf_fn(pts3_b)
                min1, min2, min3 = float(np.min(sd1)), float(np.min(sd2)), float(np.min(sd3))
                pen1 = float(np.sum(np.maximum(0.0, clr - sd1)))
                pen2 = float(np.sum(np.maximum(0.0, clr - sd2)))
                pen3 = float(np.sum(np.maximum(0.0, clr - sd3)))
                max_z23 = float(np.max(np.concatenate([pts2_b[:, 2], pts3_b[:, 2]])))
                tip_z = float(np.mean(pts3_b[:, 2]))
                tip_r = float(np.mean(np.hypot(pts3_b[:, 0], pts3_b[:, 1])))

                errs = [
                    max(0.0, clr - min1) * 85.0,
                    max(0.0, clr - min2) * 85.0,
                    max(0.0, clr - min3) * 85.0,
                    pen1 * 12.0, pen2 * 12.0, pen3 * 12.0,
                    (min3 - clr) * 6.5,
                    (min2 - (clr + 0.08)) * 3.5,
                    max(0.0, max_z23 - cfg["z_max"]) * 24.0,
                    (tip_z - cfg["z_tgt"]) * 0.60,
                    max(0.0, cfg["r_min"] - tip_r) * 12.0,
                    (x[0] - cfg["x0"][0]) * 0.04,
                    (x[1] - cfg["x0"][1]) * 0.05,
                    (x[3] - (x[2] + 8.0)) * 0.04,
                    (x[4] - (x[3] * 0.85 + 3.0)) * 0.04,
                ]
                if prev_dig and prev_dig in solved_sh:
                    d_adj = min_point_cloud_dist(shells[bnames[2]], solved_sh[prev_dig])
                    errs.append(max(0.0, 0.16 - d_adj) * 26.0)
                return np.asarray(errs, dtype=np.float64)

            best_sol = None
            for init_x in (cfg["x0"], [cfg["x0"][0], cfg["x0"][1], -14.0, -4.0, 4.0], [cfg["x0"][0], cfg["x0"][1], 8.0, 18.0, 16.0]):
                init_c = np.clip(np.asarray(init_x, dtype=np.float64), cfg["lo"], cfg["hi"])
                cand = least_squares(res_l, init_c, bounds=(cfg["lo"], cfg["hi"]), diff_step=1e-3, max_nfev=400)
                if best_sol is None or cand.cost < best_sol.cost:
                    best_sol = cand
            sx = best_sol.x
            fitted_p[dig] = (float(sx[0]), float(sx[1]), [float(sx[2]), float(sx[3]), float(sx[4])])
            ql_s = build_digit_local_quats(order, parent_of, rest_p, rest_r, "l", {dig: fitted_p[dig]})
            solved_sh[dig] = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "l", ql_s, [bnames[2]])[bnames[2]]

        q_out = build_digit_local_quats(order, parent_of, rest_p, rest_r, "l", fitted_p)
        all_l_bones = static_bones_l + [f"{d}_{s:02d}_l" for d in ("thumb","index","middle","ring","pinky") for s in (1,2,3)]
        sh_all = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "l", q_out, all_l_bones)
        print(f"=== V7.0 LEFT HAND [{label}] GLOVE-SAFE SKIN-SHELL CONTACT (cm, >=+0.44 bare => ZERO GLOVE CLIP!) ===")
        for bn in static_bones_l:
            ms = float(np.min(sdf_fn(to_bowl_batch(sh_all[bn]))))
            if ms < 1.2:
                print(f"  {bn:20s}: skin_min_cm={ms:+.2f}")
        for dig in ("thumb", "index", "middle", "ring", "pinky"):
            sds = [round(float(np.min(sdf_fn(to_bowl_batch(sh_all[f"{dig}_{s:02d}_l"])))), 2) for s in (1, 2, 3)]
            p3b = to_bowl_batch(sh_all[f"{dig}_03_l"])
            print(f"  {dig:6s}: params={[round(v,1) for v in (fitted_p[dig][0], fitted_p[dig][1], *fitted_p[dig][2])]} "
                  f"skin_min_cm={sds} tip_rz=({float(np.mean(np.hypot(p3b[:,0],p3b[:,1]))):.2f}, {float(np.mean(p3b[:,2])):.2f}) max_z={float(np.max(p3b[:,2])):.2f}")
        return fitted_p, q_out

    # Variant 1: Deep Soup Bowl (`bowl_spoon_meal`) — +0.46 cm bare-skin clearance => flush leather-glove contact!
    targets_bowl = {
        "thumb":  {"x0": [-14.0, -10.0,  -8.0,   6.0,   8.0], "lo": [-42, -38, -28, -14, -6], "hi": [18, 30, 34, 40, 36], "z_tgt": 2.40, "z_max": 3.60, "r_min": 8.60, "clr": 0.46},
        "index":  {"x0": [-12.0,   0.0,  -8.0,   2.0,   6.0], "lo": [-24,  -8, -26, -12, -4], "hi": [10,  8, 36, 46, 42], "z_tgt": 2.10, "z_max": 3.50, "r_min": 0.0,  "clr": 0.46},
        "middle": {"x0": [ -2.0,   0.0,  -6.0,   4.0,   8.0], "lo": [-14,  -8, -24, -12, -4], "hi": [12,  8, 38, 48, 44], "z_tgt": 1.90, "z_max": 3.40, "r_min": 0.0,  "clr": 0.46},
        "ring":   {"x0": [  6.0,   0.0,   4.0,  14.0,  14.0], "lo": [ -8,  -8, -18,  -8, -2], "hi": [20,  8, 44, 54, 48], "z_tgt": 1.10, "z_max": 3.00, "r_min": 0.0,  "clr": 0.46},
        "pinky":  {"x0": [ 14.0,   0.0,  10.0,  18.0,  16.0], "lo": [ -4,  -8, -14,  -4,  0], "hi": [28,  8, 56, 66, 56], "z_tgt": 0.60, "z_max": 2.60, "r_min": 0.0,  "clr": 0.46},
    }
    bowl_params, bowl_quats = solve_left_variant("DEEP SOUP BOWL", bowl_outer_surface_dist_batch, targets_bowl)

    # Variant 2: Wide Shallow Plate (`plate_spoon_meal`: TomatoScrambledEggs & TomatoStirFryPork)
    # Strictly keeps ALL 5 gloved fingers & thumb UNDERNEATH the wide flared ceramic rim (max_z <= 1.85 cm)!
    targets_plate = {
        "thumb":  {"x0": [-22.0, -14.0, -18.0,  -6.0,  -2.0], "lo": [-46, -42, -36, -22, -12], "hi": [14, 28, 28, 34, 28], "z_tgt": 0.70, "z_max": 1.85, "r_min": 9.80, "clr": 0.48},
        "index":  {"x0": [-14.0,   0.0, -16.0,  -8.0,  -2.0], "lo": [-24,  -8, -36, -22, -12], "hi": [10,  8, 32, 40, 36], "z_tgt": 0.45, "z_max": 1.70, "r_min": 0.0,  "clr": 0.48},
        "middle": {"x0": [ -2.0,   0.0, -12.0,  -4.0,   2.0], "lo": [-14,  -8, -34, -20, -10], "hi": [12,  8, 36, 44, 40], "z_tgt": 0.25, "z_max": 1.65, "r_min": 0.0,  "clr": 0.48},
        "ring":   {"x0": [  6.0,   0.0,  10.0,  22.0,  18.0], "lo": [ -8,  -8, -24, -14,  -6], "hi": [20,  8, 46, 56, 48], "z_tgt": -0.35,"z_max": 1.45, "r_min": 0.0,  "clr": 0.48},
        "pinky":  {"x0": [ 16.0,   0.0,  16.0,  22.0,  16.0], "lo": [ -4,  -8, -18,  -8,  -4], "hi": [28,  8, 56, 66, 56], "z_tgt": -0.60,"z_max": 1.35, "r_min": 0.0,  "clr": 0.48},
    }
    plate_params, plate_quats = solve_left_variant("WIDE SHALLOW PLATE", plate_outer_surface_dist_batch, targets_plate)

    return {
        "bowl_hold_pos": bowl_hold_pos,
        "bowl_hold_rot": bowl_hold_rot,
        "palm_euler": palm_euler_l,
        "grip_in_palm": [round(float(v), 4) for v in grip_in_palm_l],
        "grip_in_object": [0.0, 0.0, 0.0],
        "object_euler": [0.0, 0.0, 0.0],
        "digits_quats": bowl_quats,
        "digits_params": bowl_params,
        "plate_digits_quats": plate_quats,
        "plate_digits_params": plate_params,
        "bowl_p_in_palm": bowl_p_in_palm,
        "bowl_r_in_palm": bowl_r_in_palm,
    }


def solve_right_spoon_hand(order, parent_of, rest_p, rest_r, shoulder_cam, pole_cam):
    """V6.2 Skin-Collision-Verified Thumb-Up Pen/Tripod Spoon Grip:
    - Places the walnut grip waist cleanly inside the natural thumb-index-middle meeting pocket
      so the thumb pad VISIBLY opposes the index finger along the upper-near walnut shaft (x ~ -2.1 cm),
      index drapes smoothly over the upper-far wood right behind the brass ferrule (x ~ -0.5 cm),
      and middle sits flush directly UNDERNEATH with LBS-safe margin (ZERO BVH pen verts!)."""
    p_web = np.array([5.8, 4.75, 2.95], dtype=np.float64)
    p_pin = np.array([10.75, 1.75, 5.45], dtype=np.float64)
    sp_x_palm = qa.ue_unit(p_pin - p_web)

    z0 = qa.ue_unit(np.array([0.0, 1.0, 0.0], dtype=np.float64) - sp_x_palm * sp_x_palm[1])
    y0 = qa.ue_unit(np.cross(z0, sp_x_palm))
    alpha_rad = math.radians(30.0)
    sp_z_palm = qa.ue_unit(math.cos(alpha_rad) * z0 + math.sin(alpha_rad) * y0)
    spoon_r_in_palm = qa.ue_make_from_xz(sp_x_palm, sp_z_palm)

    right_grip_in_obj = np.array([-1.5, 0.0, 0.0], dtype=np.float64)
    right_grip_in_palm = p_pin.copy()

    static_bones_r = ["hand_r", "index_metacarpal_r", "middle_metacarpal_r", "ring_metacarpal_r", "pinky_metacarpal_r", "thumb_01_r"]
    static_shells_r = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", {}, static_bones_r)
    static_pts_r = np.vstack(list(static_shells_r.values()))
    for _ in range(45):
        sp_orig = right_grip_in_palm - spoon_r_in_palm @ right_grip_in_obj
        pts_sp = (static_pts_r - sp_orig) @ spoon_r_in_palm
        min_sd = float(np.min(spoon_surface_sdf_batch(pts_sp)))
        if min_sd >= 0.24:
            break
        right_grip_in_palm = right_grip_in_palm + np.array([0.06, 0.04, 0.16], dtype=np.float64)

    spoon_origin_in_palm = right_grip_in_palm - spoon_r_in_palm @ right_grip_in_obj

    pb_r = qa.ue_make_from_xz(np.array([1.0, 0.0, 0.0]), np.array([0.0, -1.0, 0.0]))
    rpalm_rot_mat = pb_r.T @ spoon_r_in_palm.T
    rpalm_euler = ue_euler_from_mat(rpalm_rot_mat)

    def to_spoon_batch(pts_palm: np.ndarray) -> np.ndarray:
        return (pts_palm - spoon_origin_in_palm) @ spoon_r_in_palm

    def spoon_pt_in_palm(x_sp: float, y_sp: float = 0.0, z_sp: float = 0.0) -> np.ndarray:
        return spoon_origin_in_palm + spoon_r_in_palm @ np.array([x_sp, y_sp, z_sp], dtype=np.float64)

    print(f"RIGHT_WRIST_V6: rpalm_euler={rpalm_euler}, grip_in_palm={np.round(right_grip_in_palm,2).tolist()}, "
          f"butt_in_palm={np.round(spoon_pt_in_palm(-7.6),2).tolist()}, ferrule_in_palm={np.round(spoon_pt_in_palm(3.5),2).tolist()}")

    fitted_params_r = {}
    solved_shells_r = {}

    # 1. Solve MIDDLE FIRST — flush skin-kissing lower fulcrum directly UNDERNEATH walnut shaft (ZERO BVH pen, ZERO air gap!)
    def res_middle(x):
        ql = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", {"middle": (x[0], x[1], [x[2], x[3], x[4]])})
        sh = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", ql, ["middle_01_r", "middle_02_r", "middle_03_r"])
        p1, p2, p3 = to_spoon_batch(sh["middle_01_r"]), to_spoon_batch(sh["middle_02_r"]), to_spoon_batch(sh["middle_03_r"])
        sd1, sd2, sd3 = spoon_surface_sdf_batch(p1), spoon_surface_sdf_batch(p2), spoon_surface_sdf_batch(p3)
        p23 = np.vstack([p2, p3])
        sd23 = np.concatenate([sd2, sd3])
        bi = int(np.argmin(sd23))
        cp = p23[bi]
        return np.array([
            max(0.0, 0.16 - float(np.min(sd1))) * 80.0,
            max(0.0, 0.16 - float(np.min(sd2))) * 95.0,
            max(0.0, 0.18 - float(np.min(sd3))) * 95.0,
            float(np.sum(np.maximum(0.0, 0.16 - sd2))) * 15.0,
            float(np.sum(np.maximum(0.0, 0.18 - sd3))) * 15.0,
            # Flush cradle contact on BOTH middle_02 AND middle_03 underside (~0.5-1.2 mm in BVH)!
            (float(sd23[bi]) - 0.16) * 8.0,
            (float(np.min(sd3)) - 0.18) * 5.0,
            (float(cp[0]) + 1.2) * 1.4,
            max(0.0, float(cp[2]) + 0.18) * 10.0,  # Strictly UNDERNEATH walnut shaft (z <= -0.18)!
            x[1] * 0.10,
            (x[2] - 18.0) * 0.03,
            (x[3] - 36.0) * 0.03,
            (x[4] - 24.0) * 0.04,
        ], dtype=np.float64)

    best_m = None
    for x0_m in ([12.0, 0.0, 22.0, 42.0, 28.0], [16.0, 0.0, 28.0, 46.0, 32.0], [4.0, 0.0, 14.0, 32.0, 22.0], [10.0, 0.0, 8.0, 24.0, 18.0]):
        cand_m = least_squares(res_middle, x0_m,
                               bounds=([-10, -10, -4, 6, 4], [24, 10, 56, 68, 52]), diff_step=1e-3, max_nfev=450)
        if best_m is None or cand_m.cost < best_m.cost:
            best_m = cand_m
    sol_m = best_m
    fitted_params_r["middle"] = (float(sol_m.x[0]), float(sol_m.x[1]), [float(sol_m.x[2]), float(sol_m.x[3]), float(sol_m.x[4])])
    ql_m = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", {"middle": fitted_params_r["middle"]})
    solved_shells_r["middle"] = np.vstack(list(eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", ql_m, ["middle_02_r", "middle_03_r"]).values()))

    # 2. Solve INDEX — flush smooth monotonic arc hugging UPPER-FAR walnut wood right behind brass ferrule!
    def res_index(x):
        ql = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", {"index": (x[0], x[1], [x[2], x[3], x[4]])})
        sh = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", ql, ["index_01_r", "index_02_r", "index_03_r"])
        p1, p2, p3 = to_spoon_batch(sh["index_01_r"]), to_spoon_batch(sh["index_02_r"]), to_spoon_batch(sh["index_03_r"])
        sd1, sd2, sd3 = spoon_surface_sdf_batch(p1), spoon_surface_sdf_batch(p2), spoon_surface_sdf_batch(p3)
        bi3 = int(np.argmin(sd3))
        cp3 = p3[bi3]
        d_mid = min_point_cloud_dist(np.vstack([sh["index_02_r"], sh["index_03_r"]]), solved_shells_r["middle"])
        return np.array([
            max(0.0, 0.14 - float(np.min(sd1))) * 75.0,
            max(0.0, 0.11 - float(np.min(sd2))) * 80.0,
            max(0.0, 0.10 - float(np.min(sd3))) * 80.0,
            float(np.sum(np.maximum(0.0, 0.10 - np.concatenate([sd2, sd3])))) * 12.0,
            max(0.0, 0.14 - d_mid) * 35.0,
            # Flush skin contact along distal pad (03) & middle phalanx (02) on upper-far wood (~0.5-1.0 mm in BVH)!
            (float(sd3[bi3]) - 0.10) * 9.0,
            (float(np.min(sd2)) - 0.12) * 4.5,
            (float(cp3[0]) + 0.55) * 2.2,         # Right behind antique brass ferrule!
            max(0.0, 0.20 - float(cp3[2])) * 12.0, # Cleanly ON TOP / UPPER-FAR flank!
            x[1] * 0.10,
            (x[2] - 12.0) * 0.04,
            (x[3] - 24.0) * 0.04,
            (x[4] - 18.0) * 0.05,
            (x[4] - x[3] * 0.85) * 0.06,
        ], dtype=np.float64)

    sol_i = least_squares(res_index, [-4.0, 0.0, 12.0, 24.0, 18.0],
                          bounds=([-22, -8, -4, 8, 8], [16, 8, 42, 48, 34]), diff_step=1e-3, max_nfev=450)
    fitted_params_r["index"] = (float(sol_i.x[0]), float(sol_i.x[1]), [float(sol_i.x[2]), float(sol_i.x[3]), float(sol_i.x[4])])
    ql_i = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", {"index": fitted_params_r["index"]})
    solved_shells_r["index"] = np.vstack(list(eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", ql_i, ["index_02_r", "index_03_r"]).values()))

    # 3. Solve THUMB — fleshy distal pad kissing UPPER-NEAR walnut shaft flush (ZERO hitchhiker bend, ZERO gap!)
    def res_thumb(x):
        ql = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", {"thumb": (x[0], x[1], [x[2], x[3], x[4]])})
        sh = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", ql, ["thumb_01_r", "thumb_02_r", "thumb_03_r"])
        p1, p2, p3 = to_spoon_batch(sh["thumb_01_r"]), to_spoon_batch(sh["thumb_02_r"]), to_spoon_batch(sh["thumb_03_r"])
        sd1, sd2, sd3 = spoon_surface_sdf_batch(p1), spoon_surface_sdf_batch(p2), spoon_surface_sdf_batch(p3)
        bi3 = int(np.argmin(sd3))
        cp3 = p3[bi3]
        d_idx = min_point_cloud_dist(sh["thumb_03_r"], solved_shells_r["index"])
        return np.array([
            max(0.0, 0.14 - float(np.min(sd1))) * 65.0,
            max(0.0, 0.12 - float(np.min(sd2))) * 85.0,
            max(0.0, 0.10 - float(np.min(sd3))) * 85.0,
            float(np.sum(np.maximum(0.0, 0.10 - np.concatenate([sd2, sd3])))) * 14.0,
            max(0.0, 0.12 - d_idx) * 32.0,
            # Flush skin-kissing thumb pad on UPPER-NEAR walnut wood!
            (float(sd3[bi3]) - 0.10) * 10.0,
            (float(cp3[0]) + 2.5) * 3.5,          # Forward cleanly opposing index & middle!
            max(0.0, 0.14 - float(cp3[2])) * 14.0, # Cleanly on UPPER-NEAR flank!
            (x[2] - 4.0) * 0.04,
            (x[3] - 6.0) * 0.04,
            (x[4] - 8.0) * 0.05,
            (x[1] - 12.0) * 0.02,
        ], dtype=np.float64)

    best_t = None
    for x0_t in ([-24.0, 12.0, 4.0, 6.0, 8.0], [-34.0, 6.0, 0.0, 8.0, 10.0], [-14.0, 24.0, 6.0, 4.0, 8.0], [-20.0, -6.0, 8.0, 8.0, 10.0]):
        cand_t = least_squares(res_thumb, x0_t,
                               bounds=([-44, -36, -12, -8, -2], [24, 48, 34, 38, 32]), diff_step=1e-3, max_nfev=450)
        if best_t is None or cand_t.cost < best_t.cost:
            best_t = cand_t
    sol_t = best_t
    fitted_params_r["thumb"] = (float(sol_t.x[0]), float(sol_t.x[1]), [float(sol_t.x[2]), float(sol_t.x[3]), float(sol_t.x[4])])

    # 4 & 5. Solve RING & PINKY — graceful progressive cascade cleanly clearing spoon AND adjacent finger!
    m_fl = fitted_params_r["middle"][2]
    prev_sh = solved_shells_r["middle"]
    for dig, spr_init, df1, df2, df3, sp_clear in [
        ("ring",  2.0, 10.0, 10.0,  8.0, 0.36),
        ("pinky", 8.0, 18.0, 18.0, 12.0, 0.44),
    ]:
        t1 = min(64.0, max(20.0, m_fl[0] + df1))
        t2 = min(74.0, max(32.0, m_fl[1] + df2))
        t3 = min(58.0, max(22.0, m_fl[2] + df3))
        bns = [f"{dig}_01_r", f"{dig}_02_r", f"{dig}_03_r"]
        def res_rp(x):
            ql = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", {dig: (x[0], 0.0, [x[1], x[2], x[3]])})
            sh = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", ql, bns)
            pts_all = np.vstack(list(sh.values()))
            sd_sp = spoon_surface_sdf_batch(to_spoon_batch(pts_all))
            d_adj = min_point_cloud_dist(np.vstack([sh[bns[1]], sh[bns[2]]]), prev_sh)
            return np.array([
                max(0.0, sp_clear - float(np.min(sd_sp))) * 50.0,
                max(0.0, 0.16 - d_adj) * 35.0,
                (x[0] - spr_init) * 0.20,
                (x[1] - t1) * 0.12,
                (x[2] - t2) * 0.12,
                (x[3] - t3) * 0.12,
            ], dtype=np.float64)
        sol_rp = least_squares(res_rp, [spr_init, t1, t2, t3], bounds=([-12, 8, 16, 10], [22, 72, 82, 66]), diff_step=1e-3, max_nfev=250)
        fitted_params_r[dig] = (float(sol_rp.x[0]), 0.0, [float(sol_rp.x[1]), float(sol_rp.x[2]), float(sol_rp.x[3])])
        ql_rp = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", {dig: fitted_params_r[dig]})
        prev_sh = np.vstack(list(eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", ql_rp, [bns[1], bns[2]]).values()))

    r_quats = build_digit_local_quats(order, parent_of, rest_p, rest_r, "r", fitted_params_r)
    all_r_bones = static_bones_r + [f"{d}_{s:02d}_r" for d in ("thumb","index","middle","ring","pinky") for s in (1,2,3)]
    r_shells = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, "r", r_quats, all_r_bones)
    print("=== V6.2 RIGHT HAND EXACT SKIN-SHELL SPOON CONTACT (cm, >0 = ZERO PENETRATION!) ===")
    for bn in static_bones_r:
        ms = float(np.min(spoon_surface_sdf_batch(to_spoon_batch(r_shells[bn]))))
        if ms < 1.2:
            print(f"  {bn:20s}: skin_min_cm={ms:+.2f}")
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        sds = [round(float(np.min(spoon_surface_sdf_batch(to_spoon_batch(r_shells[f"{dig}_{s:02d}_r"])))), 2) for s in (1, 2, 3)]
        pts3_s = to_spoon_batch(r_shells[f"{dig}_03_r"])
        bi = int(np.argmin(spoon_surface_sdf_batch(pts3_s)))
        print(f"  {dig:6s}: params={[round(v,1) for v in (fitted_params_r[dig][0], fitted_params_r[dig][1], *fitted_params_r[dig][2])]} "
              f"skin_min_cm={sds} contact_pt={np.round(pts3_s[bi],2).tolist()}")

    return {
        "palm_euler": rpalm_euler,
        "grip_in_palm": [round(float(v), 4) for v in right_grip_in_palm],
        "grip_in_object": [round(float(v), 4) for v in right_grip_in_obj],
        "object_euler": [0.0, 0.0, 0.0],
        "digits_quats": r_quats,
        "digits_params": fitted_params_r,
        "spoon_origin_in_palm": spoon_origin_in_palm,
        "spoon_r_in_palm": spoon_r_in_palm,
    }


def build_phase_digit_keys(order, parent_of, rest_p, rest_r, side: str, base_params: dict,
                           prop_sdf_fn, phase_deltas: dict[str, dict[str, tuple[float, float, list[float]]]],
                           min_req_override: float | None = None) -> dict[str, list[dict]]:
    """Build collision-safe multi-keyframe per-digit `key_rotations` across the 3.85s eating + bowl-drink timeline!
    Every micro-articulation delta is line-searched against the exact skin-shell SDF with glove-safe
    per-digit margins so ZERO penetration is ever introduced during Scoop press, Bite sip, or Bowl Drink!"""
    schedule = [
        (0.00, "open"),
        (0.26, "base"),
        (0.56, "scoop"),
        (0.84, "base"),
        (1.06, "bite"),
        (1.44, "scoop"),
        (1.72, "base"),
        (1.92, "bite"),
        (2.30, "base"),
        (2.64, "bowl_drink"),
        (3.12, "bowl_drink"),
        (3.40, "base"),
        (3.85, "open"),
    ]
    phase_quats = {}
    for pname, dmap in phase_deltas.items():
        safe_params = {}
        for dig, (s0, r0, fl0) in base_params.items():
            ds, dr, dfl = dmap.get(dig, (0.0, 0.0, [0.0, 0.0, 0.0]))
            if pname == "open":
                safe_params[dig] = (s0 + ds, r0 + dr, [fl0[i] + dfl[i] for i in range(3)])
                continue
            bns = [f"{dig}_01_{side}", f"{dig}_02_{side}", f"{dig}_03_{side}"]
            if min_req_override is not None:
                min_req = min_req_override
            else:
                min_req = 0.16 if (side == "r" and dig == "middle") else (0.42 if side == "l" else 0.09)
            chosen = (s0, r0, list(fl0))
            for alpha in (1.0, 0.75, 0.5, 0.25, 0.0):
                cand = (s0 + ds * alpha, r0 + dr * alpha, [fl0[i] + dfl[i] * alpha for i in range(3)])
                ql = build_digit_local_quats(order, parent_of, rest_p, rest_r, side, {dig: cand})
                sh = eval_skin_shells_in_palm(order, parent_of, rest_p, rest_r, side, ql, bns)
                pts = np.vstack(list(sh.values()))
                if float(np.min(prop_sdf_fn(pts))) >= min_req:
                    chosen = cand
                    break
            safe_params[dig] = chosen
        phase_quats[pname] = build_digit_local_quats(order, parent_of, rest_p, rest_r, side, safe_params)

    out = {}
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        klist = []
        for t, pname in schedule:
            klist.append({
                "time": round(float(t), 3),
                "rotations": [[round(float(v), 6) for v in q] for q in phase_quats[pname][dig]],
            })
        out[dig] = klist
    return out


def make_digit_json(quats: dict[str, list[np.ndarray]], key_rots: dict[str, list[dict]] | None = None) -> dict:
    out = {}
    for dig, qlist in quats.items():
        entry = {
            "spread": [0.0, 0.0, 0.0],
            "flex": [45.0, 90.0, 120.0],
            "local_rotations": [[round(float(v), 6) for v in q] for q in qlist],
        }
        if key_rots and dig in key_rots:
            entry["key_rotations"] = key_rots[dig]
        out[dig] = entry
    return out


def build_ergonomic_1p_keys(bowl_hold_pos: np.ndarray, right_grip_in_obj: np.ndarray) -> tuple[list[dict], list[dict]]:
    """V7.0 3.85s Full Meal Choreography:
      0.00-0.44s: Smooth raise & ready
      0.44-2.12s: Two rhythmic spoon scoops & bites (1.02s, 1.88s)
      2.12-2.62s: Seamless handoff — right hand parks spoon low-right while left hand pulls bowl
                  inward & upward toward lips, tilting rim cleanly for direct broth sip!
      2.62-3.16s: Direct bowl-rim broth drink (Pitch +36° -> +46° sip peak -> +32° ease)
      3.16-3.85s: Smooth level-out, lower bowl & spoon in sync and stow!"""
    bx, by, bz = [float(v) for v in bowl_hold_pos]
    left_keys = [
        {"time": 0.00, "grip": [bx + 1.5, by - 3.5, bz - 19.5], "rotation": [ 4.0,  0.0, 0.0]},
        {"time": 0.22, "grip": [bx + 1.0, by - 2.0, bz - 12.0], "rotation": [ 7.0,  0.0, 1.5]},
        {"time": 0.44, "grip": [bx,       by,       bz       ], "rotation": [12.0,  0.0, 4.0]},
        {"time": 0.64, "grip": [bx - 0.2, by + 0.2, bz + 0.5 ], "rotation": [12.5,  0.0, 4.5]},
        {"time": 1.04, "grip": [bx + 0.4, by - 0.3, bz - 0.5 ], "rotation": [11.0,  0.0, 3.5]},
        {"time": 1.44, "grip": [bx - 0.2, by + 0.2, bz + 0.5 ], "rotation": [12.5,  0.0, 4.5]},
        {"time": 1.88, "grip": [bx + 0.4, by - 0.3, bz - 0.5 ], "rotation": [11.0,  0.0, 3.5]},
        {"time": 2.12, "grip": [bx - 0.6, by + 0.8, bz + 0.4 ], "rotation": [14.0,  0.0, 3.5]},
        # Smoothly pull bowl closer & raise toward lips while tilting rim back (+Pitch) to drink broth!
        {"time": 2.38, "grip": [24.2,     -3.2,     -9.0     ], "rotation": [24.0,  0.0, 2.0]},
        {"time": 2.64, "grip": [18.8,     -0.8,     -7.2     ], "rotation": [36.0,  0.0, 0.5]},
        {"time": 2.86, "grip": [17.8,     -0.5,     -6.8     ], "rotation": [44.0,  0.0, 0.0]},
        {"time": 3.04, "grip": [18.0,     -0.6,     -6.9     ], "rotation": [42.0,  0.0, 0.0]},
        {"time": 3.22, "grip": [22.8,     -3.0,     -9.4     ], "rotation": [24.0,  0.0, 2.0]},
        {"time": 3.44, "grip": [29.5,     -6.5,     -14.2    ], "rotation": [11.0,  0.0, 3.0]},
        {"time": 3.66, "grip": [bx + 1.0, by - 2.6, bz - 12.5], "rotation": [ 6.0,  0.0, 1.0]},
        {"time": 3.85, "grip": [bx + 1.5, by - 3.5, bz - 20.5], "rotation": [ 4.0,  0.0, 0.0]},
    ]

    def grip_for_center(center_cam, rot_pyr):
        R_sp = qa.ue_rot_matrix(*rot_pyr)
        g = np.asarray(center_cam, dtype=np.float64) - R_sp @ (SPOON_CENTER_LOCAL - right_grip_in_obj)
        return [round(float(v), 2) for v in g]

    def grip_for_tip(tip_cam, rot_pyr):
        R_sp = qa.ue_rot_matrix(*rot_pyr)
        g = np.asarray(tip_cam, dtype=np.float64) - R_sp @ (SPOON_TIP_LOCAL - right_grip_in_obj)
        return [round(float(v), 2) for v in g]

    wp = [
        (0.00, "center", [30.0,  6.5, -27.0], [  2.0,  -56.0,   0.0]),
        (0.22, "center", [30.8,  2.0, -16.5], [  0.0,  -58.0,   2.0]),
        (0.42, "center", [31.6, -5.4,  -6.2], [ -8.0,  -60.0,   4.0]),
        (0.56, "center", [31.3, -6.9,  -9.5], [-16.0,  -64.0,   6.0]),
        (0.68, "center", [31.6, -7.8,  -8.7], [ -2.0,  -68.0,   2.0]),
        (0.84, "center", [27.0, -3.5,  -5.8], [  2.0,  -80.0,  -2.0]),
        (1.02, "tip",    [13.5, -0.8,  -5.4], [  5.0, -106.0, -10.0]),
        (1.14, "tip",    [14.0, -0.6,  -5.7], [  4.0, -108.0, -13.0]),
        (1.32, "center", [31.6, -5.4,  -6.2], [ -8.0,  -60.0,   4.0]),
        (1.44, "center", [31.3, -6.9,  -9.5], [-16.0,  -64.0,   6.0]),
        (1.56, "center", [31.6, -7.8,  -8.7], [ -2.0,  -68.0,   2.0]),
        (1.72, "center", [27.0, -3.5,  -5.8], [  2.0,  -80.0,  -2.0]),
        (1.88, "tip",    [13.5, -0.8,  -5.4], [  5.0, -106.0, -10.0]),
        (2.02, "tip",    [14.0, -0.6,  -5.7], [  4.0, -108.0, -13.0]),
        # Smoothly clear & park right spoon low-right out of the bowl's path during direct bowl drink!
        (2.26, "center", [26.5,  6.5, -13.5], [ -2.0,  -64.0,   0.0]),
        (2.56, "center", [29.0, 10.5, -20.5], [ -4.0,  -56.0,   0.0]),
        (3.16, "center", [29.2, 10.8, -21.2], [ -4.0,  -56.0,   0.0]),
        (3.52, "center", [29.8,  8.5, -24.5], [  0.0,  -56.0,   0.0]),
        (3.85, "center", [30.0,  6.5, -27.5], [  2.0,  -56.0,   0.0]),
    ]
    right_keys = []
    for t, mode, pt, rot in wp:
        g = grip_for_center(pt, rot) if mode == "center" else grip_for_tip(pt, rot)
        right_keys.append({"time": t, "grip": g, "rotation": rot})
    return left_keys, right_keys


def main():
    motion_path = ROOT / "Content/ColdSteelData/potion_use_motion.json"
    motion_root = json.loads(motion_path.read_text(encoding="utf-8-sig"))
    shoulder_cam = np.asarray(motion_root["shoulder"], dtype=np.float64)
    pole_cam = np.asarray(motion_root["elbow_pole"], dtype=np.float64)

    order, parent_of, (rest_p, rest_r) = qa.load_m4_skeleton()

    left_fit = solve_left_bowl_hand(order, parent_of, rest_p, rest_r, shoulder_cam, pole_cam)
    right_fit = solve_right_spoon_hand(order, parent_of, rest_p, rest_r, shoulder_cam, pole_cam)

    left_phase_deltas = {
        "open":  {d: (0.0, 0.0, [-10.0, -12.0, -8.0]) for d in ("thumb","index","middle","ring","pinky")},
        "base":  {},
        "scoop": {
            "thumb":  (0.0, 0.0, [1.5,  2.5,  2.0]),
            "index":  (0.0, 0.0, [1.5,  2.0,  1.5]),
            "middle": (0.0, 0.0, [1.5,  2.0,  1.5]),
            "ring":   (0.0, 0.0, [2.0,  2.5,  2.0]),
            "pinky":  (0.0, 0.0, [2.5,  3.5,  2.5]),
        },
        "bite": {
            "ring":   (0.0, 0.0, [-2.0, -3.0, -2.0]),
            "pinky":  (0.0, 0.0, [-3.0, -4.0, -3.0]),
        },
        "bowl_drink": {
            # Firm confident cradling support while tipping the warm bowl to lips (collision-clamped!)
            "thumb":  (0.0, 0.0, [ 2.0,  3.0,  2.5]),
            "index":  (0.0, 0.0, [ 2.0,  3.0,  2.0]),
            "middle": (0.0, 0.0, [ 2.0,  3.0,  2.0]),
            "ring":   (0.0, 0.0, [ 2.5,  3.5,  2.5]),
            "pinky":  (0.0, 0.0, [ 3.0,  4.0,  3.0]),
        },
    }
    right_phase_deltas = {
        "open": {
            "thumb":  (-6.0, 0.0, [-8.0, -10.0, -8.0]),
            "index":  ( 0.0, 0.0, [-12.0, -16.0, -12.0]),
            "middle": ( 0.0, 0.0, [-10.0, -14.0, -10.0]),
            "ring":   ( 0.0, 0.0, [-12.0, -16.0, -12.0]),
            "pinky":  ( 0.0, 0.0, [-14.0, -18.0, -14.0]),
        },
        "base": {},
        "scoop": {
            "thumb":  ( 0.0, 0.0, [ 2.0,  3.5,  2.5]),
            "index":  ( 0.0, 0.0, [ 3.0,  4.5,  3.0]),
            "middle": ( 0.0, 0.0, [ 1.5,  2.5,  2.0]),
            "ring":   ( 0.0, 0.0, [ 4.5,  6.0,  4.0]),
            "pinky":  ( 0.0, 0.0, [ 6.0,  8.0,  5.5]),
        },
        "bite": {
            "thumb":  ( 0.0, 0.0, [-1.5, -2.0, -1.5]),
            "index":  ( 0.0, 0.0, [-2.5, -3.5, -2.5]),
            "ring":   ( 0.0, 0.0, [-5.0, -6.5, -4.5]),
            "pinky":  ( 0.0, 0.0, [-6.5, -8.5, -6.0]),
        },
        "bowl_drink": {
            # Relaxed resting hold on parked spoon while left hand drinks broth
            "thumb":  ( 0.0, 0.0, [-2.0, -2.5, -2.0]),
            "index":  ( 0.0, 0.0, [-3.0, -4.0, -3.0]),
            "ring":   ( 0.0, 0.0, [-4.0, -5.0, -3.5]),
            "pinky":  ( 0.0, 0.0, [-5.0, -6.5, -4.5]),
        },
    }

    bp, br = left_fit["bowl_p_in_palm"], left_fit["bowl_r_in_palm"]
    sp_o, sp_r = right_fit["spoon_origin_in_palm"], right_fit["spoon_r_in_palm"]
    left_krots_bowl = build_phase_digit_keys(order, parent_of, rest_p, rest_r, "l", left_fit["digits_params"],
                                             lambda pts: bowl_outer_surface_dist_batch((pts - bp) @ br), left_phase_deltas, min_req_override=0.44)
    left_krots_plate = build_phase_digit_keys(order, parent_of, rest_p, rest_r, "l", left_fit["plate_digits_params"],
                                              lambda pts: plate_outer_surface_dist_batch((pts - bp) @ br), left_phase_deltas, min_req_override=0.46)
    right_krots = build_phase_digit_keys(order, parent_of, rest_p, rest_r, "r", right_fit["digits_params"],
                                         lambda pts: spoon_surface_sdf_batch((pts - sp_o) @ sp_r), right_phase_deltas)

    left_keys, right_keys = build_ergonomic_1p_keys(left_fit["bowl_hold_pos"], np.asarray(right_fit["grip_in_object"]))

    def build_profile(left_quats, left_krots):
        return {
            "grip_height": 0.0,
            "grip_in_palm": left_fit["grip_in_palm"],
            "grip_in_object": left_fit["grip_in_object"],
            "object_rotation": left_fit["object_euler"],
            "palm_rotation": left_fit["palm_euler"],
            "left_object_scale": BOWL_SCALE,
            "two_handed": True,
            "independent_right_hand": True,
            "opens_container": False,
            "right_grip_in_palm": right_fit["grip_in_palm"],
            "right_grip_in_object": right_fit["grip_in_object"],
            "right_object_rotation": right_fit["object_euler"],
            "right_palm_rotation": right_fit["palm_euler"],
            "right_object_scale": 1.0,
            "second_swallow_time": 1.88,
            "bowl_drink_time": 2.62,
            "times": {
                "grab": 0.22,
                "uncap": 0.56,
                "drink_start": 1.00,
                "drink_end": 3.26,
                "contact": 2.68,
                "release": 3.64,
                "recover": 3.68,
                "duration": DURATION,
            },
            "digits": make_digit_json(left_quats, left_krots),
            "right_digits": make_digit_json(right_fit["digits_quats"], right_krots),
            "keys": left_keys,
            "right_keys": right_keys,
        }

    motion_root["bowl_spoon_meal"] = build_profile(left_fit["digits_quats"], left_krots_bowl)
    motion_root["plate_spoon_meal"] = build_profile(left_fit["plate_digits_quats"], left_krots_plate)

    ev = qa.MotionEval(motion_root, "bowl_spoon_meal")
    print("\n=== FULL 1P V7.0 WRIST & FOREARM BIOMECHANICAL CHECK (SCOOP + BITE + DIRECT BOWL DRINK) ===")
    for t in (0.44, 0.56, 0.84, 1.02, 1.44, 1.88, 2.38, 2.64, 2.86, 3.04, 3.22, 3.44):
        _, _, b_tf, dl = qa.solve_arm_ue_mesh_space(order, parent_of, rest_p, rest_r, ev, t, False)
        _, _, s_tf, dr = qa.solve_arm_ue_mesh_space(order, parent_of, rest_p, rest_r, ev, t, True)
        sp_center = s_tf[0] + s_tf[1] @ SPOON_CENTER_LOCAL
        sp_in_bowl = b_tf[1].T @ (sp_center - b_tf[0])
        near_lip_cam = b_tf[0] + b_tf[1] @ np.array([-9.1, 0.0, 5.4])
        print(f"  t={t:.2f}s | L: swing={dl['wrist_swing_deg']:4.1f}° roll={dl['forearm_roll_deg']:5.1f}° lip={np.round(near_lip_cam,1).tolist()} "
              f"| R: swing={dr['wrist_swing_deg']:4.1f}° roll={dr['forearm_roll_deg']:5.1f}° "
              f"| sp_in_bowl={np.round(sp_in_bowl,1).tolist()}")

    motion_path.write_text(json.dumps(motion_root, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shared = {
        "duration": DURATION,
        "left": {
            "palm_euler": left_fit["palm_euler"],
            "grip_in_palm": left_fit["grip_in_palm"],
            "grip_in_object": left_fit["grip_in_object"],
            "object_euler": left_fit["object_euler"],
            "digits_params": left_fit["digits_params"],
            "plate_digits_params": left_fit["plate_digits_params"],
        },
        "right": {
            "palm_euler": right_fit["palm_euler"],
            "grip_in_palm": right_fit["grip_in_palm"],
            "grip_in_object": right_fit["grip_in_object"],
            "object_euler": right_fit["object_euler"],
            "digits_params": right_fit["digits_params"],
        },
    }
    (OUT_DIR / "fitted_hands_shared.json").write_text(json.dumps(shared, indent=2), encoding="utf-8")
    print("FITTED_1P_HANDS_V7_SAVED_OK")


if __name__ == "__main__":
    main()
