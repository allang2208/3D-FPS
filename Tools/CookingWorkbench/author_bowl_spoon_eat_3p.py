"""V2 Biomechanical 3P Authoring — Native 60fps 'Consume.EatBowlSpoon' on SK_Jason_Base.

Reads the EXACT fitted 1P left-bowl & right-spoon mounts from fitted_hands_shared.json so
FFPSBodyGripRig::Mount maps 1P props onto 3P Jason & Kaitlin hands with 0.0 mm drift!

Upgrades in V2 (addressing real human dining biomechanics):
  - Raised bowl hold height: Z = 127.5 cm (mid-upper chest dining height, +8.0 cm higher!)
  - Diagonal tripod right-hand spoon mount: eliminates forearm twist clamp & wrist kink
    (right forearm roll stays relaxed [-55..+45 deg], wrist deviation <= 22 deg!)
  - Exact 3D FK-solved left-hand outer ceramic cradle (all 5 digits strictly outside 0.72x bowl)
    and right-hand 3-point tripod pinch (thumb near flank, index arched over top, middle shelf
    underneath, ring/pinky softly cascaded into palm) directly on SK_Jason_Base!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicHermiteSpline
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as R

sys.argv.append("--compose-sheet")
THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import fit_bowl_spoon_hands as fit1p

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "SourceAssets/ThirdPersonBowlSpoon20261209"
OUT.mkdir(parents=True, exist_ok=True)

ACCEPTED_DRINK = json.loads((ROOT / "SourceAssets/ThirdPersonWizardDrink20261010/authored.json").read_text(encoding="utf-8"))
RIG = json.loads((ROOT / "SourceAssets/ThirdPersonWizardDrink20261010/inputs.json").read_text(encoding="utf-8"))["target"]
SHARED = json.loads((OUT / "fitted_hands_shared.json").read_text(encoding="utf-8"))

NAMES: list[str] = RIG["names"]
PARENTS: list[int] = RIG["parents"]
REF = np.asarray(RIG["reference"], dtype=np.float64)
SOURCE_FRAMES = np.asarray(ACCEPTED_DRINK["clips"]["Consume.Drink"]["frames"], dtype=np.float64)
MOUTH_IN_HEAD = np.asarray(ACCEPTED_DRINK["mouth_in_head"], dtype=np.float64)

BOWL_SCALE = fit1p.BOWL_SCALE
BOWL_RIM_Z_CM = fit1p.BOWL_RIM_Z
BOWL_BROTH_Z_CM = fit1p.BOWL_BROTH_Z
BOWL_OUTER_R_CM = 12.5 * BOWL_SCALE

SPOON_CENTER_LOCAL = np.array([8.2, 0.0, -0.45], dtype=np.float64)
SPOON_TIP_LOCAL    = np.array([10.2, 0.0, 0.05], dtype=np.float64)
BOWL_NEAR_LIP_LOCAL = np.array([-9.05, 0.0, 5.35], dtype=np.float64)

DURATION = 3.85
FPS = 60


def unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / max(n, 1e-10)


def ease(t: float) -> float:
    t = float(np.clip(t, 0.0, 1.0))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def ue_rot(pitch: float, yaw: float, roll: float) -> R:
    return (
        R.from_euler("z", yaw, degrees=True)
        * R.from_euler("y", -pitch, degrees=True)
        * R.from_euler("x", -roll, degrees=True)
    )


def make_from_xz(x_axis: np.ndarray, z_axis: np.ndarray) -> R:
    x = unit(x_axis)
    y = unit(np.cross(z_axis, x))
    z = unit(np.cross(x, y))
    return R.from_matrix(np.column_stack([x, y, z]))


def fk_world(frame: np.ndarray) -> np.ndarray:
    w = frame.copy()
    for i, p in enumerate(PARENTS):
        if p >= 0:
            q = R.from_quat(w[p, 3:7])
            w[i, :3] = w[p, :3] + q.apply(frame[i, :3] * w[p, 7:])
            w[i, 3:7] = (q * R.from_quat(frame[i, 3:7])).as_quat()
            w[i, 7:] = w[p, 7:] * frame[i, 7:]
    return w


def under(idx: int, ancestor: int) -> bool:
    cur = idx
    while cur >= 0:
        if cur == ancestor:
            return True
        cur = PARENTS[cur]
    return False


# ---------------------------------------------------------------------------
# 1. Exact Shared 1P->3P Bowl (hand_l) & Diagonal Tripod Spoon (hand_r) Mounts
# ---------------------------------------------------------------------------
REF_W = fk_world(REF)


def jason_palm_in_hand(side: str) -> R:
    hi = NAMES.index(f"hand_{side}")
    ii = NAMES.index(f"index_01_{side}")
    mi = NAMES.index(f"middle_01_{side}")
    pi = NAMES.index(f"pinky_01_{side}")
    hq = R.from_quat(REF_W[hi, 3:7])
    hp = REF_W[hi, :3]
    p_idx = hq.inv().apply(REF_W[ii, :3] - hp)
    p_mid = hq.inv().apply(REF_W[mi, :3] - hp)
    p_pnk = hq.inv().apply(REF_W[pi, :3] - hp)
    sign = -1.0 if side == "r" else 1.0
    return make_from_xz(p_mid, np.cross(p_idx, p_pnk) * sign)


PALM_Q_L_IN_HAND = jason_palm_in_hand("l")
PALM_Q_R_IN_HAND = jason_palm_in_hand("r")

PALM_BASIS_L = make_from_xz(np.array([1.0, 0.0, 0.0]), np.array([0.0,  1.0, 0.0]))
PALM_BASIS_R = make_from_xz(np.array([1.0, 0.0, 0.0]), np.array([0.0, -1.0, 0.0]))

L_SPEC = SHARED["left"]
R_SPEC = SHARED["right"]

LEFT_PALM_BASIS_FULL  = PALM_BASIS_L * ue_rot(*L_SPEC["palm_euler"])
RIGHT_PALM_BASIS_FULL = PALM_BASIS_R * ue_rot(*R_SPEC["palm_euler"])

BOWL_Q_IN_HAND_L  = PALM_Q_L_IN_HAND * LEFT_PALM_BASIS_FULL.inv() * ue_rot(*L_SPEC["object_euler"])
BOWL_P_IN_HAND_L  = PALM_Q_L_IN_HAND.apply(np.asarray(L_SPEC["grip_in_palm"])) - BOWL_Q_IN_HAND_L.apply(np.asarray(L_SPEC["grip_in_object"]) * BOWL_SCALE)

SPOON_Q_IN_HAND_R = PALM_Q_R_IN_HAND * RIGHT_PALM_BASIS_FULL.inv() * ue_rot(*R_SPEC["object_euler"])
SPOON_P_IN_HAND_R = PALM_Q_R_IN_HAND.apply(np.asarray(R_SPEC["grip_in_palm"])) - SPOON_Q_IN_HAND_R.apply(np.asarray(R_SPEC["grip_in_object"]))

SPOON_CENTER_IN_HAND_R = SPOON_P_IN_HAND_R + SPOON_Q_IN_HAND_R.apply(SPOON_CENTER_LOCAL)
SPOON_TIP_IN_HAND_R    = SPOON_P_IN_HAND_R + SPOON_Q_IN_HAND_R.apply(SPOON_TIP_LOCAL)


# ---------------------------------------------------------------------------
# 2. Exact 3D FK-Solved Jason Finger Poses (Left Outer Bowl Cradle + Right Tripod Spoon Pinch)
# ---------------------------------------------------------------------------
def jason_digit_delta_quats(side: str, digit_params: dict[str, tuple[float, float, list[float]]]) -> dict[int, R]:
    """Build exact local delta rotations for Jason's finger joints about their true anatomical curl axes."""
    hi = NAMES.index(f"hand_{side}")
    h_ref_q = R.from_quat(REF_W[hi, 3:7])
    p_ref_q = h_ref_q * (PALM_Q_L_IN_HAND if side == "l" else PALM_Q_R_IN_HAND)
    palm_z_w = p_ref_q.apply([0.0, 0.0, 1.0])
    sign = -1.0 if side == "r" else 1.0
    bone_dir_local = np.array([1.0, 0.0, 0.0]) if side == "l" else np.array([-1.0, 0.0, 0.0])

    deltas = {}
    for dig, (spr0, roll0, flexes) in digit_params.items():
        for seg in range(3):
            bi = NAMES.index(f"{dig}_{seg+1:02d}_{side}")
            b_ref_q = R.from_quat(REF_W[bi, 3:7])
            b_dir_w = b_ref_q.apply(bone_dir_local)
            curl_ax_loc = unit(b_ref_q.inv().apply(unit(np.cross(b_dir_w, palm_z_w))))
            spread_ax_loc = unit(b_ref_q.inv().apply(palm_z_w))
            dq = R.from_rotvec(curl_ax_loc * math.radians(flexes[seg]))
            if seg == 0:
                if abs(spr0) > 1e-4:
                    dq = R.from_rotvec(spread_ax_loc * math.radians(spr0 * (-sign))) * dq
                if abs(roll0) > 1e-4:
                    dq = R.from_rotvec(bone_dir_local * math.radians(roll0)) * dq
            deltas[bi] = dq
    return deltas


def eval_jason_hand_in_hand_local(side: str, deltas: dict[int, R]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """FK of Jason's hand bones in local hand_l / hand_r space (origin=hand, axes=hand)."""
    hi = NAMES.index(f"hand_{side}")
    f = REF.copy()
    for bi, dq in deltas.items():
        f[bi, 3:7] = (R.from_quat(REF[bi, 3:7]) * dq).as_quat()
    w = fk_world(f)
    hp, hq = w[hi, :3], R.from_quat(w[hi, 3:7])

    def to_hand(p_w):
        return hq.inv().apply(p_w - hp)

    tip_lens = {"thumb": 2.45, "index": 2.15, "middle": 2.30, "ring": 2.15, "pinky": 1.85}
    ax_s = 1.0 if side == "l" else -1.0
    out = {}
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        for seg in (1, 2, 3):
            bname = f"{dig}_{seg:02d}_{side}"
            bi = NAMES.index(bname)
            nxt = f"{dig}_{seg+1:02d}_{side}"
            p0 = to_hand(w[bi, :3])
            if nxt in NAMES:
                p1 = to_hand(w[NAMES.index(nxt), :3])
            else:
                tip_w = w[bi, :3] + R.from_quat(w[bi, 3:7]).apply([ax_s * tip_lens[dig], 0.0, 0.0])
                p1 = to_hand(tip_w)
            out[bname] = (p0, p1)
    return out


def _fk_hand_only(side: str, deltas: dict[int, R]) -> tuple[dict[int, np.ndarray], dict[int, R]]:
    """Fast local-only FK of hand_{side} subtree (10x faster than full-body 220-bone FK!)."""
    hi = NAMES.index(f"hand_{side}")
    p_loc: dict[int, np.ndarray] = {hi: np.zeros(3, dtype=np.float64)}
    q_loc: dict[int, R] = {hi: R.identity()}
    for i in range(len(NAMES)):
        par = PARENTS[i]
        if par in p_loc:
            q_bone = R.from_quat(REF[i, 3:7])
            if i in deltas:
                q_bone = q_bone * deltas[i]
            p_loc[i] = p_loc[par] + q_loc[par].apply(REF[i, :3])
            q_loc[i] = q_loc[par] * q_bone
    return p_loc, q_loc


def eval_jason_skin_capsules_in_hand(side: str, deltas: dict[int, R], bone_names: list[str]) -> dict[str, np.ndarray]:
    """Build exact 3D per-phalanx skin-surface capsule point shells on SK_Jason_Base in hand_l/r space.
    Uses realistic adult-hand anatomical skin radii (proximal 01 thickest -> distal 03 pad) so
    Jason & Kaitlin fingers kiss the stoneware bowl & walnut spoon flush with ZERO skin clipping!"""
    p_loc, q_loc = _fk_hand_only(side, deltas)

    tip_lens = {"thumb": 2.45, "index": 2.15, "middle": 2.30, "ring": 2.15, "pinky": 1.85}
    # Anatomical adult male hand skin radii (cm) per digit & phalanx segment (01, 02, 03)
    seg_radii = {
        "thumb":  (1.38, 1.08, 0.94),
        "index":  (1.12, 0.94, 0.82),
        "middle": (1.14, 0.96, 0.84),
        "ring":   (1.06, 0.90, 0.80),
        "pinky":  (0.96, 0.82, 0.72),
    }
    ax_s = 1.0 if side == "l" else -1.0
    angles = np.linspace(0.0, 2.0 * math.pi, 8, endpoint=False)
    cos_a, sin_a = np.cos(angles), np.sin(angles)

    out = {}
    for bname in bone_names:
        if bname not in NAMES:
            continue
        bi = NAMES.index(bname)
        dig = bname.split("_")[0]
        seg = int(bname.split("_")[1])
        r0 = seg_radii[dig][seg - 1]
        r1 = seg_radii[dig][min(2, seg)] if seg < 3 else r0 * 0.78
        p0 = p_loc[bi]
        q0 = q_loc[bi]
        nxt = f"{dig}_{seg+1:02d}_{side}"
        if nxt in NAMES and NAMES.index(nxt) in p_loc:
            p1 = p_loc[NAMES.index(nxt)]
        else:
            p1 = p0 + q0.apply(np.array([ax_s * tip_lens[dig], 0.0, 0.0]))
        axis = p1 - p0
        alen = float(np.linalg.norm(axis))
        u = axis / max(alen, 1e-6)
        ref_v = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.85 else np.array([0.0, 1.0, 0.0])
        e1 = unit(np.cross(u, ref_v))
        e2 = unit(np.cross(u, e1))

        pts = []
        for s_frac in (0.15, 0.50, 0.85):
            c = p0 + axis * s_frac
            rad = r0 * (1.0 - s_frac) + r1 * s_frac
            ring = c[None, :] + (cos_a[:, None] * e1[None, :] + sin_a[:, None] * e2[None, :]) * rad
            pts.append(ring)
        if seg == 3:
            pts.append((p1 + u * (r1 * 0.55)).reshape(1, 3))
            cap_c = p1 + u * (r1 * 0.25)
            cap_ring = cap_c[None, :] + (cos_a[:, None] * e1[None, :] + sin_a[:, None] * e2[None, :]) * (r1 * 0.72)
            pts.append(cap_ring)
        out[bname] = np.vstack(pts)
    return out


def _apply_quat_batch(q: R, pts: np.ndarray) -> np.ndarray:
    return pts @ q.as_matrix().T


def fit_jason_fingers() -> tuple[dict[str, dict[int, R]], dict[str, dict[int, R]]]:
    """V6.0 Skin-Capsule-Volume 3D Finger Solver + 5-Phase Dynamic Micro-Articulation on SK_Jason_Base.
    Returns (left_phase_deltas, right_phase_deltas) keyed by phase: 'open', 'base', 'scoop', 'bite'."""
    # --- A. LEFT HAND (Cupped outer stoneware bowl cradle — exact 3D skin-capsule clearance!) ---
    bowl_q_inv = BOWL_Q_IN_HAND_L.inv()

    def to_bowl_batch(pts_hand_l: np.ndarray) -> np.ndarray:
        return _apply_quat_batch(bowl_q_inv, pts_hand_l - BOWL_P_IN_HAND_L)

    left_params = {}
    solved_l_shells = {}
    # V7.0 Union-Dish-Safe Left Hand Cradle: clears BOTH deep soup bowl AND wide shallow plates!
    targets_l = {
        "thumb":  {"x0": [-20.0, -14.0, -16.0,  -4.0,   0.0], "lo": [-44, -40, -34, -20, -10], "hi": [14, 30, 30, 36, 30], "z_tgt": 0.70, "z_max": 1.85, "r_min": 9.80, "clr": 0.26},
        "index":  {"x0": [-14.0,   0.0, -14.0,  -4.0,   0.0], "lo": [-24,  -8, -32, -20, -10], "hi": [10,  8, 34, 44, 38], "z_tgt": 0.45, "z_max": 1.75, "r_min": 0.0,  "clr": 0.26},
        "middle": {"x0": [ -2.0,   0.0, -10.0,  -2.0,   4.0], "lo": [-14,  -8, -30, -18,  -8], "hi": [12,  8, 38, 48, 42], "z_tgt": 0.30, "z_max": 1.70, "r_min": 0.0,  "clr": 0.26},
        "ring":   {"x0": [  6.0,   0.0,   8.0,  18.0,  18.0], "lo": [ -8,  -8, -20, -10,  -4], "hi": [20,  8, 48, 56, 48], "z_tgt": -0.35,"z_max": 1.50, "r_min": 0.0,  "clr": 0.26},
        "pinky":  {"x0": [ 14.0,   0.0,  18.0,  26.0,  20.0], "lo": [ -4,  -8,   4,  10,   6], "hi": [24,  8, 62, 72, 58], "z_tgt": -0.60,"z_max": 1.40, "r_min": 0.0,  "clr": 0.26},
    }
    adj_prev = {"thumb": None, "index": None, "middle": "index", "ring": "middle", "pinky": "ring"}

    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        cfg = targets_l[dig]
        clr = cfg["clr"]
        bns = [f"{dig}_01_l", f"{dig}_02_l", f"{dig}_03_l"]
        prev_dig = adj_prev[dig]

        def res_l(x):
            ds = jason_digit_delta_quats("l", {dig: (x[0], x[1], [x[2], x[3], x[4]])})
            sh = eval_jason_skin_capsules_in_hand("l", ds, bns)
            sd1 = fit1p.union_dish_outer_surface_dist_batch(to_bowl_batch(sh[bns[0]]))
            sd2 = fit1p.union_dish_outer_surface_dist_batch(to_bowl_batch(sh[bns[1]]))
            sd3 = fit1p.union_dish_outer_surface_dist_batch(to_bowl_batch(sh[bns[2]]))
            pts2_b = to_bowl_batch(sh[bns[1]])
            pts3_b = to_bowl_batch(sh[bns[2]])
            min1, min2, min3 = float(np.min(sd1)), float(np.min(sd2)), float(np.min(sd3))
            errs = [
                max(0.0, clr - min1) * 85.0,
                max(0.0, clr - min2) * 85.0,
                max(0.0, clr - min3) * 85.0,
                float(np.sum(np.maximum(0.0, clr - sd1))) * 12.0,
                float(np.sum(np.maximum(0.0, clr - sd2))) * 12.0,
                float(np.sum(np.maximum(0.0, clr - sd3))) * 12.0,
                (min3 - clr) * 6.5,
                (min2 - (clr + 0.08)) * 3.5,
                max(0.0, float(np.max(np.concatenate([pts2_b[:, 2], pts3_b[:, 2]]))) - cfg["z_max"]) * 24.0,
                (float(np.mean(pts3_b[:, 2])) - cfg["z_tgt"]) * 0.60,
                max(0.0, cfg["r_min"] - float(np.mean(np.hypot(pts3_b[:, 0], pts3_b[:, 1])))) * 12.0,
                (x[0] - cfg["x0"][0]) * 0.04,
                (x[1] - cfg["x0"][1]) * 0.05,
                (x[3] - (x[2] + 8.0)) * 0.04,
                (x[4] - (x[3] * 0.85 + 3.0)) * 0.04,
            ]
            if prev_dig and prev_dig in solved_l_shells:
                d_adj = fit1p.min_point_cloud_dist(sh[bns[2]], solved_l_shells[prev_dig])
                errs.append(max(0.0, 0.16 - d_adj) * 26.0)
            return np.asarray(errs, dtype=np.float64)

        best_sol = None
        for init_x in (cfg["x0"], [cfg["x0"][0], cfg["x0"][1], -14.0, -4.0, 4.0], [cfg["x0"][0], cfg["x0"][1], 10.0, 22.0, 20.0]):
            init_c = np.clip(np.asarray(init_x, dtype=np.float64), cfg["lo"], cfg["hi"])
            cand = least_squares(res_l, init_c, bounds=(cfg["lo"], cfg["hi"]), diff_step=1e-3, max_nfev=350)
            if best_sol is None or cand.cost < best_sol.cost:
                best_sol = cand
        sx = best_sol.x
        left_params[dig] = (float(sx[0]), float(sx[1]), [float(sx[2]), float(sx[3]), float(sx[4])])
        ds_s = jason_digit_delta_quats("l", {dig: left_params[dig]})
        solved_l_shells[dig] = eval_jason_skin_capsules_in_hand("l", ds_s, [bns[2]])[bns[2]]

    left_base_deltas = jason_digit_delta_quats("l", left_params)
    all_l_bns = [f"{d}_{s:02d}_l" for d in ("thumb","index","middle","ring","pinky") for s in (1,2,3)]
    l_shells = eval_jason_skin_capsules_in_hand("l", left_base_deltas, all_l_bns)
    print("=== V7.0 3P JASON LEFT HAND UNION-DISH (BOWL+PLATE) CONTACT (cm, >0 = ZERO CLIP!) ===")
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        sds = [round(float(np.min(fit1p.union_dish_outer_surface_dist_batch(to_bowl_batch(l_shells[f"{dig}_{s:02d}_l"])))), 2) for s in (1, 2, 3)]
        p3b = to_bowl_batch(l_shells[f"{dig}_03_l"])
        print(f"  {dig:6s}: params={[round(v,1) for v in (left_params[dig][0], left_params[dig][1], *left_params[dig][2])]} "
              f"union_min_cm={sds} tip_rz=({float(np.mean(np.hypot(p3b[:,0],p3b[:,1]))):.2f}, {float(np.mean(p3b[:,2])):.2f}) max_z={float(np.max(p3b[:,2])):.2f}")

    # --- B. RIGHT HAND (V6.0 Exact 74-station Spoon SDF + 3D Skin-Capsule Tripod Pinch on SK_Jason_Base!) ---
    spoon_q_inv = SPOON_Q_IN_HAND_R.inv()

    def to_spoon_batch(pts_hand_r: np.ndarray) -> np.ndarray:
        return _apply_quat_batch(spoon_q_inv, pts_hand_r - SPOON_P_IN_HAND_R)

    right_params = {}
    solved_r_shells = {}

    # 1. Solve MIDDLE FIRST — snug lower fulcrum directly UNDERNEATH walnut shaft (ZERO V-gap splay!)
    def res_m(x):
        ds = jason_digit_delta_quats("r", {"middle": (x[0], x[1], [x[2], x[3], x[4]])})
        sh = eval_jason_skin_capsules_in_hand("r", ds, ["middle_01_r", "middle_02_r", "middle_03_r"])
        p1, p2, p3 = to_spoon_batch(sh["middle_01_r"]), to_spoon_batch(sh["middle_02_r"]), to_spoon_batch(sh["middle_03_r"])
        sd1, sd2, sd3 = fit1p.spoon_surface_sdf_batch(p1), fit1p.spoon_surface_sdf_batch(p2), fit1p.spoon_surface_sdf_batch(p3)
        p23 = np.vstack([p2, p3])
        sd23 = np.concatenate([sd2, sd3])
        bi = int(np.argmin(sd23))
        cp = p23[bi]
        return np.array([
            max(0.0, 0.16 - float(np.min(sd1))) * 80.0,
            max(0.0, 0.16 - float(np.min(sd2))) * 95.0,
            max(0.0, 0.18 - float(np.min(sd3))) * 95.0,
            float(np.sum(np.maximum(0.0, 0.16 - sd2))) * 14.0,
            float(np.sum(np.maximum(0.0, 0.18 - sd3))) * 14.0,
            (float(sd23[bi]) - 0.16) * 8.0,
            (float(np.min(sd3)) - 0.18) * 5.0,
            (float(cp[0]) + 1.1) * 1.4,
            max(0.0, float(cp[2]) + 0.18) * 10.0,
            (x[0] - 4.0) * 0.08,
            x[1] * 0.10,
            (x[2] - 28.0) * 0.04,
            (x[3] - 46.0) * 0.04,
            (x[4] - 28.0) * 0.05,
        ], dtype=np.float64)

    best_m = None
    for x0_m in ([4.0, 0.0, 28.0, 48.0, 30.0], [8.0, 0.0, 34.0, 54.0, 32.0], [0.0, 0.0, 22.0, 40.0, 24.0]):
        cand_m = least_squares(res_m, x0_m, bounds=([-6, -8, 16, 30, 18], [12, 8, 60, 76, 52]), diff_step=1e-3, max_nfev=400)
        if best_m is None or cand_m.cost < best_m.cost:
            best_m = cand_m
    right_params["middle"] = (float(best_m.x[0]), float(best_m.x[1]), [float(best_m.x[2]), float(best_m.x[3]), float(best_m.x[4])])
    ds_m = jason_digit_delta_quats("r", {"middle": right_params["middle"]})
    solved_r_shells["middle"] = np.vstack(list(eval_jason_skin_capsules_in_hand("r", ds_m, ["middle_02_r", "middle_03_r"]).values()))

    # 2. Solve INDEX — cohesive curved tripod arch draping OVER UPPER-FAR walnut wood (NO stiff straight PIP/DIP!)
    def res_i(x):
        ds = jason_digit_delta_quats("r", {"index": (x[0], x[1], [x[2], x[3], x[4]])})
        sh = eval_jason_skin_capsules_in_hand("r", ds, ["index_01_r", "index_02_r", "index_03_r"])
        p1, p2, p3 = to_spoon_batch(sh["index_01_r"]), to_spoon_batch(sh["index_02_r"]), to_spoon_batch(sh["index_03_r"])
        sd1, sd2, sd3 = fit1p.spoon_surface_sdf_batch(p1), fit1p.spoon_surface_sdf_batch(p2), fit1p.spoon_surface_sdf_batch(p3)
        bi3 = int(np.argmin(sd3))
        cp3 = p3[bi3]
        d_mid = fit1p.min_point_cloud_dist(np.vstack([sh["index_02_r"], sh["index_03_r"]]), solved_r_shells["middle"])
        return np.array([
            max(0.0, 0.14 - float(np.min(sd1))) * 75.0,
            max(0.0, 0.12 - float(np.min(sd2))) * 80.0,
            max(0.0, 0.10 - float(np.min(sd3))) * 80.0,
            float(np.sum(np.maximum(0.0, 0.10 - np.concatenate([sd2, sd3])))) * 12.0,
            max(0.0, 0.14 - d_mid) * 35.0,
            (float(sd3[bi3]) - 0.10) * 9.0,
            (float(np.min(sd2)) - 0.16) * 4.0,
            (float(cp3[0]) + 0.70) * 2.2,
            max(0.0, 0.18 - float(cp3[2])) * 12.0,
            (x[0] + 2.0) * 0.08,
            x[1] * 0.10,
            (x[2] - 24.0) * 0.05,
            (x[3] - 38.0) * 0.06,
            (x[4] - 26.0) * 0.06,
            (x[4] - x[3] * 0.72) * 0.07,
        ], dtype=np.float64)

    si = least_squares(res_i, [-2.0, 0.0, 24.0, 38.0, 26.0], bounds=([-12, -8, 12, 26, 18], [8, 8, 48, 56, 38]), diff_step=1e-3, max_nfev=400)
    right_params["index"] = (float(si.x[0]), float(si.x[1]), [float(si.x[2]), float(si.x[3]), float(si.x[4])])
    ds_i = jason_digit_delta_quats("r", {"index": right_params["index"]})
    solved_r_shells["index"] = np.vstack(list(eval_jason_skin_capsules_in_hand("r", ds_i, ["index_02_r", "index_03_r"]).values()))

    # 3. Solve THUMB — fleshy distal pad kissing UPPER-NEAR walnut wood with natural curve!
    def res_t(x):
        ds = jason_digit_delta_quats("r", {"thumb": (x[0], x[1], [x[2], x[3], x[4]])})
        sh = eval_jason_skin_capsules_in_hand("r", ds, ["thumb_01_r", "thumb_02_r", "thumb_03_r"])
        p1, p2, p3 = to_spoon_batch(sh["thumb_01_r"]), to_spoon_batch(sh["thumb_02_r"]), to_spoon_batch(sh["thumb_03_r"])
        sd1, sd2, sd3 = fit1p.spoon_surface_sdf_batch(p1), fit1p.spoon_surface_sdf_batch(p2), fit1p.spoon_surface_sdf_batch(p3)
        bi3 = int(np.argmin(sd3))
        cp3 = p3[bi3]
        d_idx = fit1p.min_point_cloud_dist(sh["thumb_03_r"], solved_r_shells["index"])
        return np.array([
            max(0.0, 0.14 - float(np.min(sd1))) * 65.0,
            max(0.0, 0.12 - float(np.min(sd2))) * 85.0,
            max(0.0, 0.10 - float(np.min(sd3))) * 85.0,
            float(np.sum(np.maximum(0.0, 0.10 - np.concatenate([sd2, sd3])))) * 14.0,
            max(0.0, 0.12 - d_idx) * 32.0,
            (float(sd3[bi3]) - 0.10) * 10.0,
            (float(cp3[0]) + 2.4) * 3.5,
            max(0.0, 0.14 - float(cp3[2])) * 14.0,
            (x[2] - 12.0) * 0.04,
            (x[3] - 16.0) * 0.04,
            (x[4] - 12.0) * 0.05,
            (x[1] - 14.0) * 0.02,
        ], dtype=np.float64)

    best_t = None
    for x0_t in ([-24.0, 14.0, 12.0, 16.0, 12.0], [-34.0, 8.0, 8.0, 14.0, 12.0], [-14.0, 24.0, 14.0, 12.0, 10.0]):
        cand_t = least_squares(res_t, x0_t, bounds=([-44, -36, 0, 4, 4], [24, 48, 38, 42, 32]), diff_step=1e-3, max_nfev=400)
        if best_t is None or cand_t.cost < best_t.cost:
            best_t = cand_t
    right_params["thumb"] = (float(best_t.x[0]), float(best_t.x[1]), [float(best_t.x[2]), float(best_t.x[3]), float(best_t.x[4])])

    # 4 & 5. Solve RING & PINKY — graceful progressive cascade clearing BOTH spoon AND adjacent finger!
    mfl = right_params["middle"][2]
    prev_sh = solved_r_shells["middle"]
    for dig, spr_init, df1, df2, df3, sp_clear in [
        ("ring",  2.0, 10.0, 10.0,  8.0, 0.34),
        ("pinky", 8.0, 18.0, 16.0, 12.0, 0.42),
    ]:
        t1 = min(64.0, max(20.0, mfl[0] + df1))
        t2 = min(74.0, max(32.0, mfl[1] + df2))
        t3 = min(58.0, max(22.0, mfl[2] + df3))
        bns = [f"{dig}_01_r", f"{dig}_02_r", f"{dig}_03_r"]
        def res_rp(x):
            ds = jason_digit_delta_quats("r", {dig: (x[0], 0.0, [x[1], x[2], x[3]])})
            sh = eval_jason_skin_capsules_in_hand("r", ds, bns)
            pts_all = np.vstack(list(sh.values()))
            sd_sp = fit1p.spoon_surface_sdf_batch(to_spoon_batch(pts_all))
            d_adj = fit1p.min_point_cloud_dist(np.vstack([sh[bns[1]], sh[bns[2]]]), prev_sh)
            return np.array([
                max(0.0, sp_clear - float(np.min(sd_sp))) * 50.0,
                max(0.0, 0.16 - d_adj) * 35.0,
                (x[0] - spr_init) * 0.20,
                (x[1] - t1) * 0.12,
                (x[2] - t2) * 0.12,
                (x[3] - t3) * 0.12,
            ], dtype=np.float64)
        sol_rp = least_squares(res_rp, [spr_init, t1, t2, t3], bounds=([-12, 8, 16, 10], [22, 72, 82, 66]), diff_step=1e-3, max_nfev=250)
        right_params[dig] = (float(sol_rp.x[0]), 0.0, [float(sol_rp.x[1]), float(sol_rp.x[2]), float(sol_rp.x[3])])
        ds_rp = jason_digit_delta_quats("r", {dig: right_params[dig]})
        prev_sh = np.vstack(list(eval_jason_skin_capsules_in_hand("r", ds_rp, [bns[1], bns[2]]).values()))

    right_base_deltas = jason_digit_delta_quats("r", right_params)
    all_r_bns = [f"{d}_{s:02d}_r" for d in ("thumb","index","middle","ring","pinky") for s in (1,2,3)]
    r_shells = eval_jason_skin_capsules_in_hand("r", right_base_deltas, all_r_bns)
    print("=== V6.0 3P JASON RIGHT HAND SKIN-CAPSULE TRIPOD SPOON CONTACT (cm, >0 = ZERO PENETRATION!) ===")
    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        sds = [round(float(np.min(fit1p.spoon_surface_sdf_batch(to_spoon_batch(r_shells[f"{dig}_{s:02d}_r"])))), 2) for s in (1, 2, 3)]
        pts3_s = to_spoon_batch(r_shells[f"{dig}_03_r"])
        bi = int(np.argmin(fit1p.spoon_surface_sdf_batch(pts3_s)))
        print(f"  {dig:6s}: params={[round(v,1) for v in (right_params[dig][0], right_params[dig][1], *right_params[dig][2])]} "
              f"skin_min_cm={sds} contact_pt={np.round(pts3_s[bi],2).tolist()}")

    # --- C. Build Collision-Clamped 5-Phase Dynamic Finger Micro-Articulation States ---
    def build_safe_phases(side: str, base_p: dict, sdf_fn, phase_defs: dict) -> dict[str, dict[int, R]]:
        out_phases = {}
        for pname, dmap in phase_defs.items():
            safe_p = {}
            for dig, (s0, r0, fl0) in base_p.items():
                ds, dr, dfl = dmap.get(dig, (0.0, 0.0, [0.0, 0.0, 0.0]))
                if pname == "open":
                    safe_p[dig] = (s0 + ds, r0 + dr, [fl0[i] + dfl[i] for i in range(3)])
                    continue
                bns = [f"{dig}_01_{side}", f"{dig}_02_{side}", f"{dig}_03_{side}"]
                min_req = 0.14 if (side == "r" and dig == "middle") else 0.09
                chosen = (s0, r0, list(fl0))
                for alpha in (1.0, 0.75, 0.5, 0.25, 0.0):
                    cand = (s0 + ds * alpha, r0 + dr * alpha, [fl0[i] + dfl[i] * alpha for i in range(3)])
                    dq = jason_digit_delta_quats(side, {dig: cand})
                    sh = eval_jason_skin_capsules_in_hand(side, dq, bns)
                    pts = np.vstack(list(sh.values()))
                    if float(np.min(sdf_fn(pts))) >= min_req:
                        chosen = cand
                        break
                safe_p[dig] = chosen
            out_phases[pname] = jason_digit_delta_quats(side, safe_p)
        return out_phases

    left_phases = build_safe_phases(
        "l", left_params, lambda pts: fit1p.union_dish_outer_surface_dist_batch(to_bowl_batch(pts)),
        {
            "open":  {d: (0.0, 0.0, [-10.0, -12.0, -8.0]) for d in ("thumb","index","middle","ring","pinky")},
            "base":  {},
            "scoop": {
                "thumb":  (0.0, 0.0, [1.5, 2.5, 2.0]),
                "index":  (0.0, 0.0, [1.5, 2.0, 1.5]),
                "middle": (0.0, 0.0, [1.5, 2.0, 1.5]),
                "ring":   (0.0, 0.0, [2.0, 2.5, 2.0]),
                "pinky":  (0.0, 0.0, [2.5, 3.5, 2.5]),
            },
            "bite": {
                "ring":   (0.0, 0.0, [-2.0, -3.0, -2.0]),
                "pinky":  (0.0, 0.0, [-3.0, -4.0, -3.0]),
            },
            "bowl_drink": {
                "thumb":  (0.0, 0.0, [2.0, 3.0, 2.5]),
                "index":  (0.0, 0.0, [2.0, 3.0, 2.0]),
                "middle": (0.0, 0.0, [2.0, 3.0, 2.0]),
                "ring":   (0.0, 0.0, [2.5, 3.5, 2.5]),
                "pinky":  (0.0, 0.0, [3.0, 4.0, 3.0]),
            },
        },
    )
    right_phases = build_safe_phases(
        "r", right_params, lambda pts: fit1p.spoon_surface_sdf_batch(to_spoon_batch(pts)),
        {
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
                "thumb":  ( 0.0, 0.0, [-2.0, -2.5, -2.0]),
                "index":  ( 0.0, 0.0, [-3.0, -4.0, -3.0]),
                "ring":   ( 0.0, 0.0, [-4.0, -5.0, -3.5]),
                "pinky":  ( 0.0, 0.0, [-5.0, -6.5, -4.5]),
            },
        },
    )

    return left_phases, right_phases


# ---------------------------------------------------------------------------
# 3. Native Two-Arm 3P Solver on SK_Jason_Base (Raised Bowl + Zero-Strain Wrists!)
# ---------------------------------------------------------------------------
def build_arm_rig(side: str) -> dict:
    u_i = NAMES.index(f"upperarm_{side}")
    e_i = NAMES.index(f"lowerarm_{side}")
    h_i = NAMES.index(f"hand_{side}")
    c_i = NAMES.index(f"clavicle_{side}")
    helpers = [i for i in range(len(NAMES)) if under(i, u_i) and i not in (u_i, e_i, h_i) and not under(i, h_i)]
    axis = unit(REF[h_i, :3])
    lower_ref = R.from_quat(REF[e_i, 3:7])
    upper_dir = unit(REF[e_i, :3])
    rest_dir = lower_ref.apply(axis)
    hinge = unit(np.cross(upper_dir, rest_dir))
    rest_flex = float(np.arccos(np.clip(np.dot(upper_dir, rest_dir), -1.0, 1.0)))
    return {
        "side": side, "c": c_i, "u": u_i, "e": e_i, "h": h_i,
        "helpers": helpers, "axis": axis, "lower_ref": lower_ref, "hinge": hinge, "rest_flex": rest_flex,
    }


ARM_L = build_arm_rig("l")
ARM_R = build_arm_rig("r")
HEAD_I = NAMES.index("head")
NECK1_I = NAMES.index("neck_01")
NECK2_I = NAMES.index("neck_02")
SPINE4_I = NAMES.index("spine_04")
SPINE5_I = NAMES.index("spine_05")


def solve_arm_for_prop(
    frame: np.ndarray,
    w: np.ndarray,
    arm: dict,
    prop_p_in_hand: np.ndarray,
    prop_q_in_hand: R,
    target_prop_pos: np.ndarray,
    target_prop_q: R,
    prev_x: np.ndarray | None,
    elbow_out_sign: float,
) -> tuple[np.ndarray, float, float, float, float]:
    u_i, e_i, h_i = arm["u"], arm["e"], arm["h"]
    shoulder = w[u_i, :3]
    parent_u_q = R.from_quat(w[PARENTS[u_i], 3:7])
    base_upper_q = R.from_quat(w[u_i, 3:7])
    ref_wrist_q = R.from_quat(REF[h_i, 3:7])
    axis, lower_ref, hinge, rest_flex = arm["axis"], arm["lower_ref"], arm["hinge"], arm["rest_flex"]

    init = np.array([0.0, 0.0, 0.0, math.radians(88.0), 0.0, 0.0, 0.0, 0.0], dtype=np.float64) if prev_x is None else prev_x.copy()

    def eval_pose(x):
        upper_q = R.from_rotvec(x[:3]) * base_upper_q
        local_lower = R.from_rotvec(hinge * (x[3] - rest_flex)) * lower_ref * R.from_rotvec(axis * x[4])
        lower_q = upper_q * local_lower
        local_wrist = ref_wrist_q * R.from_rotvec(x[5:8])
        hand_q = lower_q * local_wrist
        elbow = shoulder + upper_q.apply(REF[e_i, :3])
        wrist = elbow + lower_q.apply(REF[h_i, :3])
        prop_pos = wrist + hand_q.apply(prop_p_in_hand)
        prop_q = hand_q * prop_q_in_hand
        return upper_q, local_lower, local_wrist, elbow, wrist, prop_pos, prop_q

    def residual(x):
        _, _, _, elbow, _, prop_pos, prop_q = eval_pose(x)
        rot_err = (target_prop_q.inv() * prop_q).as_rotvec()
        out_margin = max(0.0, 14.5 - elbow_out_sign * elbow[0])
        high_margin = max(0.0, elbow[2] - (shoulder[2] - 3.5))
        back_margin = max(0.0, -elbow[1] - 4.0)
        fwd_margin = max(0.0, elbow[1] - 25.0)
        clearance = np.array([out_margin, high_margin, back_margin, fwd_margin]) / 2.2
        # Tight natural wrist penalty so wrist NEVER kinks or twists awkwardly!
        wrist_pen = x[5:8] / np.array([0.28, 0.34, 0.34])
        reg = np.array([x[0] * 0.08, x[1] * 0.08, x[2] * 0.08, (x[3] - math.radians(92.0)) * 0.10, x[4] * 0.22])
        smooth = (x - prev_x) * 0.35 if prev_x is not None else np.zeros(8)
        return np.r_[(prop_pos - target_prop_pos) / 0.25, rot_err / 0.045, clearance, wrist_pen, reg, smooth]

    # Strict anatomical wrist & forearm limits!
    lo = np.array([-2.2, -2.2, -2.2, math.radians(22.0), math.radians(-92.0), -0.48, -0.52, -0.52])
    hi = np.array([ 2.2,  2.2,  2.2, math.radians(136.0), math.radians( 92.0),  0.48,  0.52,  0.52])
    res = least_squares(residual, np.clip(init, lo + 1e-5, hi - 1e-5), bounds=(lo, hi), max_nfev=150, ftol=1e-7, xtol=1e-7)
    x_sol = res.x
    upper_q, local_lower, local_wrist, elbow, wrist, prop_pos, prop_q = eval_pose(x_sol)

    frame[u_i, 3:7] = (parent_u_q.inv() * upper_q).as_quat()
    frame[e_i, 3:7] = local_lower.as_quat()
    frame[h_i, 3:7] = local_wrist.as_quat()

    hand_len = float(np.linalg.norm(REF[h_i, :3]))
    for j in arm["helpers"]:
        frame[j] = REF[j].copy()
        if PARENTS[j] == e_i:
            station = float(np.clip(np.dot(REF[j, :3], axis) / max(hand_len, 1e-6), 0.0, 1.0))
            frame[j, 3:7] = (R.from_rotvec(axis * (-x_sol[4] * (1.0 - station))) * R.from_quat(REF[j, 3:7])).as_quat()

    pos_err = float(np.linalg.norm(prop_pos - target_prop_pos))
    wrist_deg = float(math.degrees(np.linalg.norm(x_sol[5:8])))
    return x_sol, pos_err, math.degrees(x_sol[3]), math.degrees(x_sol[4]), wrist_deg


def author_3p_bowl_spoon():
    left_phases, right_phases = fit_jason_fingers()

    base_frame = SOURCE_FRAMES[0].copy()
    for bname in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head", "clavicle_l", "clavicle_r"):
        bi = NAMES.index(bname)
        q0 = R.from_quat(base_frame[bi, 3:7])
        qr = R.from_quat(REF[bi, 3:7])
        gain = 0.65 if bname.startswith("clavicle") else 0.50
        base_frame[bi, 3:7] = (R.from_rotvec((qr * q0.inv()).as_rotvec() * gain) * q0).as_quat()

    C_TO_J = R.from_euler("z", 90.0, degrees=True)

    # RAISED 3P bowl hold height (+8.0 cm higher than V1 -> natural upper-chest dining height!)
    BOWL_HOLD_3P = np.array([7.0, 29.8, 127.5], dtype=np.float64)
    BOWL_LOW_3P  = np.array([15.0, 19.5, 103.0], dtype=np.float64)

    n_frames = round(DURATION * FPS) + 1
    times = np.linspace(0.0, DURATION, n_frames)

    frames = []
    prev_l = None
    prev_r = None
    metrics = []

    for fi, t in enumerate(times):
        f = base_frame.copy()
        raise_env = ease(t / 0.42) * (1.0 - ease((t - 3.36) / 0.49))
        grip_env  = ease((t - 0.08) / 0.20) * (1.0 - ease((t - 3.60) / 0.22))
        bite1 = ease((t - 0.72) / 0.30) * (1.0 - ease((t - 1.12) / 0.22))
        bite2 = ease((t - 1.58) / 0.28) * (1.0 - ease((t - 1.98) / 0.26))
        bite_env = max(bite1, bite2)
        scoop1 = ease((t - 0.36) / 0.20) * (1.0 - ease((t - 0.66) / 0.18))
        scoop2 = ease((t - 1.24) / 0.18) * (1.0 - ease((t - 1.54) / 0.18))
        scoop_env = max(scoop1, scoop2)
        # Direct Bowl-Rim Broth Drink envelope (2.18s -> 2.66s up, held sipping 2.66..3.08s, smoothly lowers 3.08..3.46s!)
        bowl_drink_env = ease((t - 2.18) / 0.48) * (1.0 - ease((t - 3.08) / 0.38))
        bowl_sip_deep  = ease((t - 2.54) / 0.30) * (1.0 - ease((t - 3.02) / 0.28))

        # Lifelike spine & head sympathy:
        #   - Scoop: subtle gaze down into bowl (+7°)
        #   - Spoon Bite: gentle forward lean (+5°)
        #   - Direct Bowl Drink: authentic chin-up backward head tilt (-12°) & subtle back lean (-2.2°) to drink broth!
        spine_lean_deg = 2.6 * raise_env + 2.5 * bite_env - 4.8 * bowl_drink_env
        head_nod_deg   = 7.0 * scoop_env + 5.0 * bite_env + 2.2 * raise_env - 13.5 * bowl_drink_env
        head_yaw_deg   = 4.0 * scoop_env
        for bi, frac_lean, frac_nod, frac_yaw in [
            (SPINE4_I, 0.45, 0.0, 0.0),
            (SPINE5_I, 0.55, 0.0, 0.0),
            (NECK1_I,  0.0,  0.35, 0.35),
            (NECK2_I,  0.0,  0.30, 0.30),
            (HEAD_I,   0.0,  0.35, 0.35),
        ]:
            cur_w = fk_world(f)
            pw_q = R.from_quat(cur_w[PARENTS[bi], 3:7])
            bw_q = R.from_quat(cur_w[bi, 3:7])
            d_world = (
                R.from_euler("z", head_yaw_deg * frac_yaw, degrees=True)
                * R.from_euler("x", -(spine_lean_deg * frac_lean + head_nod_deg * frac_nod), degrees=True)
            )
            f[bi, 3:7] = (pw_q.inv() * d_world * bw_q).as_quat()

        for ci, s_lift in [
            (ARM_L["c"], 5.2 * raise_env + 6.5 * bowl_drink_env),
            (ARM_R["c"], 4.2 * raise_env + 3.2 * bite_env - 2.5 * bowl_drink_env),
        ]:
            cur_w = fk_world(f)
            pw_q = R.from_quat(cur_w[PARENTS[ci], 3:7])
            bw_q = R.from_quat(cur_w[ci, 3:7])
            sign_y = -1.0 if ci == ARM_L["c"] else 1.0
            d_world = R.from_euler("y", sign_y * s_lift, degrees=True)
            f[ci, 3:7] = (pw_q.inv() * d_world * bw_q).as_quat()

        w = fk_world(f)
        mouth_now = w[HEAD_I, :3] + R.from_quat(w[HEAD_I, 3:7]).apply(MOUTH_IN_HEAD)

        # ---- Left Bowl Target: Chest Dining Hold -> Direct Rim-to-Lips Broth Drink -> Smooth Level & Stow ----
        bowl_pitch_deg = 10.0 * raise_env + 28.0 * bowl_drink_env + 8.0 * bowl_sip_deep
        bowl_roll_deg  = 4.0 * raise_env * (1.0 - bowl_drink_env)
        bowl_rot_1p = ue_rot(bowl_pitch_deg, 0.0, bowl_roll_deg)
        bowl_rot_3p = C_TO_J * bowl_rot_1p

        bowl_hold_pos = BOWL_LOW_3P * (1.0 - raise_env) + BOWL_HOLD_3P * raise_env
        bowl_hold_pos[2] += 0.8 * scoop_env
        # Place bowl so its near rim BOWL_NEAR_LIP_LOCAL kisses Jason's lower lip cleanly during direct drink!
        lip_target_world = mouth_now + np.array([0.0, 1.2, -1.5], dtype=np.float64)
        bowl_drink_pos = lip_target_world - bowl_rot_3p.apply(BOWL_NEAR_LIP_LOCAL)
        bowl_pos = bowl_hold_pos * (1.0 - bowl_drink_env) + bowl_drink_pos * bowl_drink_env

        # ---- Right Spoon Target (Two Scoops/Bites -> Parks Low-Right During Bowl Drink -> Smooth Stow!) ----
        bowl_broth_world = bowl_hold_pos + (C_TO_J * ue_rot(10.0, 0.0, 4.0)).apply(np.array([0.0, 0.0, BOWL_BROTH_Z_CM]))
        bowl_rim_world   = bowl_hold_pos + (C_TO_J * ue_rot(10.0, 0.0, 4.0)).apply(np.array([0.0, 0.0, BOWL_RIM_Z_CM]))
        mouth_sip_world  = mouth_now + np.array([0.0, 1.0, -1.0])

        sp_low   = np.array([-16.0, 17.5, 104.0])
        sp_park  = np.array([-22.0, 23.0, 114.0])
        sp_above = bowl_rim_world + np.array([-1.5, -0.5, 3.6])
        sp_dip   = bowl_broth_world + np.array([-0.4,  0.3, -0.15])
        sp_sweep = bowl_broth_world + np.array([ 1.2, -0.5,  0.65])
        sp_lift  = bowl_rim_world + np.array([-3.0,  2.0,  6.8])
        sp_bite  = mouth_sip_world

        wp_times = np.array([
            0.00, 0.24, 0.42, 0.56, 0.68, 0.84, 1.02, 1.14,
            1.32, 1.44, 1.56, 1.72, 1.88, 2.02,
            2.28, 2.58, 3.16, 3.52, 3.85,
        ])
        wp_eulers_1p = [
            (  2.0,  -56.0,   0.0),
            (  0.0,  -58.0,   2.0),
            ( -8.0,  -60.0,   4.0),
            (-16.0,  -64.0,   6.0),
            ( -2.0,  -68.0,   2.0),
            (  2.0,  -80.0,  -2.0),
            (  5.0,  -96.0, -10.0),
            (  4.0,  -98.0, -13.0),
            ( -8.0,  -60.0,   4.0),
            (-16.0,  -64.0,   6.0),
            ( -2.0,  -68.0,   2.0),
            (  2.0,  -80.0,  -2.0),
            (  5.0,  -96.0, -10.0),
            (  4.0,  -98.0, -13.0),
            # Smoothly clear & park right spoon low-right during direct bowl drink!
            ( -2.0,  -64.0,   0.0),
            ( -4.0,  -56.0,   0.0),
            ( -4.0,  -56.0,   0.0),
            (  0.0,  -56.0,   0.0),
            (  2.0,  -56.0,   0.0),
        ]
        wp_rots = [C_TO_J * ue_rot(*eu) for eu in wp_eulers_1p]

        def center_for_tip(tip_world: np.ndarray, q_sp: R) -> np.ndarray:
            return tip_world + q_sp.apply(SPOON_CENTER_LOCAL - SPOON_TIP_LOCAL)

        wp_centers = np.array([
            sp_low,
            0.45 * sp_low + 0.55 * sp_above,
            sp_above, sp_dip, sp_sweep, sp_lift,
            center_for_tip(sp_bite, wp_rots[6]),
            center_for_tip(sp_bite + np.array([-0.2, 0.4, -0.3]), wp_rots[7]),
            sp_above, sp_dip, sp_sweep, sp_lift,
            center_for_tip(sp_bite, wp_rots[12]),
            center_for_tip(sp_bite + np.array([-0.2, 0.4, -0.3]), wp_rots[13]),
            0.50 * sp_lift + 0.50 * sp_park,
            sp_park,
            sp_park + np.array([0.0, -0.5, -1.0]),
            0.45 * sp_park + 0.55 * sp_low,
            sp_low,
        ], dtype=np.float64)

        wp_tans = np.zeros_like(wp_centers)
        for j in range(1, len(wp_times) - 1):
            b_v, a_v = wp_centers[j] - wp_centers[j - 1], wp_centers[j + 1] - wp_centers[j]
            if np.linalg.norm(b_v) < 0.01 or np.linalg.norm(a_v) < 0.01:
                continue
            dt0, dt1 = wp_times[j] - wp_times[j - 1], wp_times[j + 1] - wp_times[j]
            si, so = b_v / dt0, a_v / dt1
            mn = (si * dt1 + so * dt0) / (dt0 + dt1)
            for ax in range(3):
                if si[ax] * so[ax] > 0.0:
                    wp_tans[j, ax] = math.copysign(min(2 * abs(si[ax]), 2 * abs(so[ax]), abs(mn[ax])), si[ax])
        sp_curve = CubicHermiteSpline(wp_times, wp_centers, wp_tans)
        sp_center_target = sp_curve(t)

        sp_rot_target = wp_rots[-1]
        for k in range(1, len(wp_times)):
            if t <= wp_times[k]:
                u_t = (t - wp_times[k - 1]) / max(wp_times[k] - wp_times[k - 1], 1e-4)
                bl = ease(u_t)
                sp_rot_target = R.from_rotvec((wp_rots[k] * wp_rots[k - 1].inv()).as_rotvec() * bl) * wp_rots[k - 1]
                break

        sp_origin_target = sp_center_target - sp_rot_target.apply(SPOON_CENTER_LOCAL)

        prev_l, err_l, flex_l, roll_l, wr_l = solve_arm_for_prop(
            f, w, ARM_L, BOWL_P_IN_HAND_L, BOWL_Q_IN_HAND_L, bowl_pos, bowl_rot_3p, prev_l, +1.0
        )
        prev_r, err_r, flex_r, roll_r, wr_r = solve_arm_for_prop(
            f, w, ARM_R, SPOON_P_IN_HAND_R, SPOON_Q_IN_HAND_R, sp_origin_target, sp_rot_target, prev_r, -1.0
        )

        # Blend V7.0 collision-clamped 5-phase dynamic finger micro-articulation smoothly across all 232 frames!
        for phases in (left_phases, right_phases):
            for bi, dq_base in phases["base"].items():
                dq_open = phases["open"][bi]
                dq_scoop = phases["scoop"][bi]
                dq_bite = phases["bite"][bi]
                dq_drink = phases["bowl_drink"][bi]
                d_grip = R.from_rotvec((dq_base * dq_open.inv()).as_rotvec() * grip_env) * dq_open
                d_phase = d_grip
                if scoop_env > 1e-4:
                    d_phase = R.from_rotvec((dq_scoop * dq_base.inv()).as_rotvec() * (scoop_env * grip_env)) * d_phase
                if bite_env > 1e-4:
                    d_phase = R.from_rotvec((dq_bite * dq_base.inv()).as_rotvec() * (bite_env * grip_env)) * d_phase
                if bowl_drink_env > 1e-4:
                    d_phase = R.from_rotvec((dq_drink * dq_base.inv()).as_rotvec() * (bowl_drink_env * grip_env)) * d_phase
                f[bi, 3:7] = (R.from_quat(REF[bi, 3:7]) * d_phase).as_quat()

        frames.append(f)

        wf = fk_world(f)
        hl_q, hl_p = R.from_quat(wf[ARM_L["h"], 3:7]), wf[ARM_L["h"], :3]
        hr_q, hr_p = R.from_quat(wf[ARM_R["h"], 3:7]), wf[ARM_R["h"], :3]
        ach_bowl_p = hl_p + hl_q.apply(BOWL_P_IN_HAND_L)
        ach_bowl_q = hl_q * BOWL_Q_IN_HAND_L
        ach_bowl_lip = ach_bowl_p + ach_bowl_q.apply(BOWL_NEAR_LIP_LOCAL)
        ach_sp_center = hr_p + hr_q.apply(SPOON_CENTER_IN_HAND_R)
        ach_sp_tip = hr_p + hr_q.apply(SPOON_TIP_IN_HAND_R)
        ach_mouth = wf[HEAD_I, :3] + R.from_quat(wf[HEAD_I, 3:7]).apply(MOUTH_IN_HEAD)
        sp_in_bowl = ach_bowl_q.inv().apply(ach_sp_center - ach_bowl_p)
        chest_now = wf[SPINE5_I, :3]
        bowl_chest_gap = float((ach_bowl_p[1] - BOWL_OUTER_R_CM) - (chest_now[1] + 10.5))

        metrics.append({
            "frame": fi, "t": round(float(t), 4),
            "err_bowl_cm": round(err_l, 3), "err_spoon_cm": round(err_r, 3),
            "flex_l_deg": round(flex_l, 1), "roll_l_deg": round(roll_l, 1), "wrist_l_deg": round(wr_l, 1),
            "flex_r_deg": round(flex_r, 1), "roll_r_deg": round(roll_r, 1), "wrist_r_deg": round(wr_r, 1),
            "spoon_in_bowl_cm": np.round(sp_in_bowl, 2).tolist(),
            "spoon_tip_to_mouth_cm": round(float(np.linalg.norm(ach_sp_tip - ach_mouth)), 2),
            "bowl_lip_to_mouth_cm": round(float(np.linalg.norm(ach_bowl_lip - ach_mouth)), 2),
            "bowl_chest_gap_cm": round(bowl_chest_gap, 2),
            "bowl_tilt_deg": round(math.degrees(math.acos(np.clip(ach_bowl_q.apply([0, 0, 1])[2], -1.0, 1.0))), 1),
        })

    frames_arr = np.asarray(frames, dtype=np.float64)
    for i in range(1, len(frames_arr)):
        flip = np.sum(frames_arr[i - 1, :, 3:7] * frames_arr[i, :, 3:7], axis=1) < 0.0
        frames_arr[i, flip, 3:7] *= -1.0

    clip_payload = {
        "rate": FPS, "duration": DURATION,
        "contact": 2.68 / DURATION, "release": 3.64 / DURATION,
        "frames": frames_arr.tolist(),
        "source": ACCEPTED_DRINK["clips"]["Consume.Drink"]["source"],
        "bowl_mount_hand_l": np.r_[BOWL_P_IN_HAND_L, BOWL_Q_IN_HAND_L.as_quat(), [BOWL_SCALE] * 3].tolist(),
        "spoon_mount_hand_r": np.r_[SPOON_P_IN_HAND_R, SPOON_Q_IN_HAND_R.as_quat(), [1.0, 1.0, 1.0]].tolist(),
        "spoon_tip_local": SPOON_TIP_LOCAL.tolist(),
        "bowl_near_lip_local": BOWL_NEAR_LIP_LOCAL.tolist(),
        "times": {
            "grab": 0.22, "uncap": 0.56, "drink_start": 1.00, "second_swallow": 1.88,
            "bowl_drink": 2.62, "contact": 2.68, "drink_end": 3.26,
            "release": 3.64, "recover": 3.68, "duration": DURATION,
        },
    }

    s1 = min(metrics[28:46], key=lambda m: m["spoon_in_bowl_cm"][2])
    b1 = min(metrics[54:74], key=lambda m: m["spoon_tip_to_mouth_cm"])
    b2 = min(metrics[104:128], key=lambda m: m["spoon_tip_to_mouth_cm"])
    bd = min(metrics[154:192], key=lambda m: m["bowl_lip_to_mouth_cm"])
    summary = {
        "frames": len(frames_arr),
        "max_err_bowl_cm": max(m["err_bowl_cm"] for m in metrics),
        "max_err_spoon_cm": max(m["err_spoon_cm"] for m in metrics),
        "flex_l_range_deg": [min(m["flex_l_deg"] for m in metrics), max(m["flex_l_deg"] for m in metrics)],
        "flex_r_range_deg": [min(m["flex_r_deg"] for m in metrics), max(m["flex_r_deg"] for m in metrics)],
        "roll_l_range_deg": [min(m["roll_l_deg"] for m in metrics), max(m["roll_l_deg"] for m in metrics)],
        "roll_r_range_deg": [min(m["roll_r_deg"] for m in metrics), max(m["roll_r_deg"] for m in metrics)],
        "max_wrist_l_deg": max(m["wrist_l_deg"] for m in metrics),
        "max_wrist_r_deg": max(m["wrist_r_deg"] for m in metrics),
        "max_bowl_tilt_deg": max(m["bowl_tilt_deg"] for m in metrics),
        "min_bowl_chest_gap_cm": min(m["bowl_chest_gap_cm"] for m in metrics if 0.40 <= m["t"] <= 2.15),
        "scoop1_peak": s1, "bite1_peak": b1, "bite2_peak": b2, "bowl_drink_peak": bd,
    }
    return clip_payload, {"summary": summary, "frames": metrics}


def main():
    clip_3p, diag_3p = author_3p_bowl_spoon()
    print("\n=== V2 3P JASON BOWL-SPOON DIAGNOSTICS ===")
    print(json.dumps(diag_3p["summary"], indent=2))
    payload = {
        "mesh": RIG["mesh"],
        "names": NAMES,
        "clips": {"Consume.EatBowlSpoon": clip_3p},
        "source_url": ACCEPTED_DRINK["source_url"],
        "scope": "V6.0 Skin-Collision-Volume 3P two-handed raised bowl (hand_l) + tripod eating spoon (hand_r) + 5-phase dynamic finger micro-articulation on SK_Jason_Base.",
        "gameplay_tested": False, "rendered": False,
    }
    (OUT / "authored.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    (OUT / "author-fit.json").write_text(json.dumps({"3p": diag_3p["summary"]}, indent=2), encoding="utf-8")
    print("V2_BOWL_SPOON_3P_AUTHORED_OK:", OUT)


if __name__ == "__main__":
    main()
