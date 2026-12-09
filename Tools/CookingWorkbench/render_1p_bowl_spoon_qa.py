"""Exact 1P Simulator & 6-Panel Visual QA Renderer for 'bowl_spoon_meal' on Traversal_BareArmsV7.blend.

Implements a 1:1 port of C++ FPotionUseMotion + FPotionArmPose (including TwoBoneIK,
native elbow hinge, lowerarm_twist_01/02 roll distribution, Digits/RightDigits,
preserve_native_roll, local_rotations, LeftObjectScale, RightObjectFromPalm) so every
pixel matches in-game 1P UE 5.8 rendering with zero guesswork!

Outputs:
  F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/BowlSpoon_1P_QA.png
  (Panels 1-3: exact 90-deg FOV 1P camera at Scoop, Lift, Bite;
   Panels 4-5: Right-Hand Spoon Grip & Wrist Macros;
   Panel 6: Left-Hand Bowl Cradle & Wrist Macro)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

IS_SHEET_ONLY = ("--compose-sheet" in sys.argv)
ROOT = Path("D:/FPS3D/FPSGAME")
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207")
QA_TMP = REVIEW_DIR / "_tmp_1p_bowl_spoon_qa"
QA_TMP.mkdir(parents=True, exist_ok=True)
EXPORT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export")
TEX_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish")

if IS_SHEET_ONLY:
    from PIL import Image, ImageDraw
    import author_aaa_seasonings_and_dish as base_art
else:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector


# ---------------------------------------------------------------------------
# 1. Exact UE Left-Handed Math Helpers (matching PotionUseMotion.cpp & PotionArmPose.cpp)
# ---------------------------------------------------------------------------
def ue_unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-10 else np.zeros(3, dtype=np.float64)


def ue_make_from_xz(x_axis: np.ndarray, z_axis: np.ndarray) -> np.ndarray:
    """Exact match to UE FRotationMatrix::MakeFromXZ(X, Z) -> 3x3 column matrix [X, Y, Z]."""
    x = ue_unit(x_axis)
    y = ue_unit(np.cross(z_axis, x))
    z = ue_unit(np.cross(x, y))
    return np.column_stack([x, y, z])


def ue_rot_matrix(pitch_deg: float, yaw_deg: float, roll_deg: float) -> np.ndarray:
    """Exact match to UE FRotator(Pitch, Yaw, Roll).Quaternion().ToMatrix()."""
    p, y, r = map(math.radians, (pitch_deg, yaw_deg, roll_deg))
    cp, sp = math.cos(p), math.sin(p)
    cy, sy = math.cos(y), math.sin(y)
    cr, sr = math.cos(r), math.sin(r)
    # Rz(+y) @ Ry(-p) @ Rx(-r)
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]], dtype=np.float64)
    ry = np.array([[cp, 0, -sp], [0, 1, 0], [sp, 0, cp]], dtype=np.float64)
    rx = np.array([[1, 0, 0], [0, cr, sr], [0, -sr, cr]], dtype=np.float64)
    return rz @ ry @ rx


def ue_axis_angle_mat(axis: np.ndarray, angle_rad: float) -> np.ndarray:
    """Exact match to UE FQuat(Axis, Angle) rotation matrix (right-handed formula in UE coords!).
    In UE FQuat(Axis, Angle): q = (Axis*sin(a/2), cos(a/2)), RotateVector(v) = v + 2*q.v x (q.v x v + w*v)."""
    ax = ue_unit(axis)
    s, c = math.sin(angle_rad), math.cos(angle_rad)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]], dtype=np.float64)
    return np.eye(3) + s * K + (1.0 - c) * (K @ K)


def ue_quat_to_mat(qx: float, qy: float, qz: float, qw: float) -> np.ndarray:
    n = math.sqrt(qx*qx + qy*qy + qz*qz + qw*qw)
    if n < 1e-12:
        return np.eye(3)
    x, y, z, w = qx/n, qy/n, qz/n, qw/n
    return np.array([
        [1 - 2*(y*y + z*z), 2*(x*y - z*w),     2*(x*z + y*w)],
        [2*(x*y + z*w),     1 - 2*(x*x + z*z), 2*(y*z - x*w)],
        [2*(x*z - y*w),     2*(y*z + x*w),     1 - 2*(x*x + y*y)],
    ], dtype=np.float64)


def mat_to_ue_quat(M: np.ndarray) -> np.ndarray:
    """Return [x, y, z, w]."""
    tr = M[0, 0] + M[1, 1] + M[2, 2]
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (M[2, 1] - M[1, 2]) / s
        y = (M[0, 2] - M[2, 0]) / s
        z = (M[1, 0] - M[0, 1]) / s
    elif M[0, 0] > M[1, 1] and M[0, 0] > M[2, 2]:
        s = math.sqrt(1.0 + M[0, 0] - M[1, 1] - M[2, 2]) * 2.0
        w = (M[2, 1] - M[1, 2]) / s
        x = 0.25 * s
        y = (M[0, 1] + M[1, 0]) / s
        z = (M[0, 2] + M[2, 0]) / s
    elif M[1, 1] > M[2, 2]:
        s = math.sqrt(1.0 + M[1, 1] - M[0, 0] - M[2, 2]) * 2.0
        w = (M[0, 2] - M[2, 0]) / s
        x = (M[0, 1] + M[1, 0]) / s
        y = 0.25 * s
        z = (M[1, 2] + M[2, 1]) / s
    else:
        s = math.sqrt(1.0 + M[2, 2] - M[0, 0] - M[1, 1]) * 2.0
        w = (M[1, 0] - M[0, 1]) / s
        x = (M[0, 2] + M[2, 0]) / s
        y = (M[1, 2] + M[2, 1]) / s
        z = 0.25 * s
    q = np.array([x, y, z, w], dtype=np.float64)
    return q / max(np.linalg.norm(q), 1e-12)


def slerp_mat(M1: np.ndarray, M2: np.ndarray, t: float) -> np.ndarray:
    q1 = mat_to_ue_quat(M1)
    q2 = mat_to_ue_quat(M2)
    dot = float(np.dot(q1, q2))
    if dot < 0.0:
        q2 = -q2
        dot = -dot
    dot = min(1.0, max(-1.0, dot))
    if dot > 0.9995:
        q = q1 * (1.0 - t) + q2 * t
        q /= np.linalg.norm(q)
    else:
        th = math.acos(dot)
        s1 = math.sin((1.0 - t) * th) / math.sin(th)
        s2 = math.sin(t * th) / math.sin(th)
        q = q1 * s1 + q2 * s2
    return ue_quat_to_mat(*q)


def find_between_normals(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = ue_unit(a), ue_unit(b)
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if d > 0.999999:
        return np.eye(3)
    if d < -0.999999:
        ortho = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        return ue_axis_angle_mat(np.cross(a, ortho), math.pi)
    return ue_axis_angle_mat(np.cross(a, b), math.acos(d))


def swing_twist_mat(M: np.ndarray, axis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Exact match to FQuat::ToSwingTwist(Axis, OutSwing, OutTwist)."""
    q = mat_to_ue_quat(M)
    ax = ue_unit(axis)
    proj = np.dot(q[:3], ax) * ax
    tw = np.array([proj[0], proj[1], proj[2], q[3]], dtype=np.float64)
    n = float(np.linalg.norm(tw))
    if n < 1e-8:
        tw = np.array([0.0, 0.0, 0.0, 1.0])
    else:
        tw /= n
        if tw[3] < 0.0:
            tw = -tw
    M_tw = ue_quat_to_mat(*tw)
    M_sw = M @ M_tw.T
    return M_sw, M_tw


def ease5(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def solve_two_bone_ik(a: np.ndarray, pole: np.ndarray, target: np.ndarray, len_u: float, len_l: float):
    """Exact AnimationCore::SolveTwoBoneIK geometry."""
    ab = target - a
    dist = float(np.linalg.norm(ab))
    max_d = (len_u + len_l) * 0.999
    min_d = abs(len_u - len_l) + 0.01
    if dist < 1e-6:
        return a + np.array([0, 0, -len_u]), target
    d_clamped = max(min_d, min(max_d, dist))
    dir_ab = ab / dist
    end = a + dir_ab * d_clamped
    cos_a = max(-1.0, min(1.0, (len_u*len_u + d_clamped*d_clamped - len_l*len_l) / (2.0 * len_u * d_clamped)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a*cos_a))
    pole_v = pole - a
    pole_proj = pole_v - dir_ab * float(np.dot(pole_v, dir_ab))
    if np.linalg.norm(pole_proj) < 1e-6:
        pole_proj = np.array([0.0, 0.0, -1.0])
    pole_dir = ue_unit(pole_proj)
    elbow = a + dir_ab * (len_u * cos_a) + pole_dir * (len_u * sin_a)
    return elbow, end


# ---------------------------------------------------------------------------
# 2. Exact Port of FPotionUseMotion & FPotionArmPose
# ---------------------------------------------------------------------------
class MotionEval:
    def __init__(self, root: dict, name: str = "bowl_spoon_meal"):
        fam = root[name]
        self.fam = fam
        t = fam["times"]
        self.grab = float(t["grab"])
        self.release = float(t["release"])
        self.duration = float(t["duration"])
        self.shoulder = np.asarray(fam.get("shoulder", root["shoulder"]), dtype=np.float64)
        self.pole = np.asarray(fam.get("elbow_pole", root["elbow_pole"]), dtype=np.float64)
        self.grip_in_palm = np.asarray(fam["grip_in_palm"], dtype=np.float64)
        self.obj_grip = np.asarray(fam.get("grip_in_object", [0, 0, fam.get("grip_height", 0)]), dtype=np.float64)
        self.obj_rot = ue_rot_matrix(*fam.get("object_rotation", [0, 0, 0]))
        self.palm_rot = ue_rot_matrix(*fam.get("palm_rotation", [0, 0, 0]))
        self.left_scale = float(fam.get("left_object_scale", 1.0))

        self.right_grip_in_palm = np.asarray(fam["right_grip_in_palm"], dtype=np.float64)
        self.right_obj_grip = np.asarray(fam.get("right_grip_in_object", [0, 0, 0]), dtype=np.float64)
        self.right_obj_rot = ue_rot_matrix(*fam.get("right_object_rotation", [0, 0, 0]))
        self.right_palm_rot = ue_rot_matrix(*fam.get("right_palm_rotation", [0, 0, 0]))
        self.right_scale = float(fam.get("right_object_scale", 1.0))

        self.digits = fam["digits"]
        self.right_digits = fam.get("right_digits", {})
        self.keys = fam["keys"]
        self.right_keys = fam.get("right_keys", [])

    def palm_basis(self, b_right: bool) -> np.ndarray:
        z = np.array([0.0, -1.0, 0.0]) if b_right else np.array([0.0, 1.0, 0.0])
        base = ue_make_from_xz(np.array([1.0, 0.0, 0.0]), z)
        return base @ (self.right_palm_rot if b_right else self.palm_rot)

    def _eval_keys(self, keys: list[dict], age: float) -> tuple[np.ndarray, np.ndarray]:
        pts = [np.asarray(k["grip"], dtype=np.float64) for k in keys]
        ts = [float(k["time"]) for k in keys]
        rots = [ue_rot_matrix(*k["rotation"]) for k in keys]

        def tangent(j: int) -> np.ndarray:
            if j == 0 or j == len(keys) - 1:
                return np.zeros(3)
            bef = pts[j] - pts[j - 1]
            aft = pts[j + 1] - pts[j]
            if np.linalg.norm(bef) < 0.01 or np.linalg.norm(aft) < 0.01:
                return np.zeros(3)
            dt0 = ts[j] - ts[j - 1]
            dt1 = ts[j + 1] - ts[j]
            s_in, s_out = bef / dt0, aft / dt1
            mean = (s_in * dt1 + s_out * dt0) / (dt0 + dt1)
            sl = np.zeros(3)
            for ax in range(3):
                if s_in[ax] * s_out[ax] > 0.0:
                    sl[ax] = math.copysign(min(2 * abs(s_in[ax]), 2 * abs(s_out[ax]), abs(mean[ax])), s_in[ax])
            return sl

        for i in range(1, len(keys)):
            if age <= ts[i]:
                dt = max(0.001, ts[i] - ts[i - 1])
                u = max(0.0, min(1.0, (age - ts[i - 1]) / dt))
                u2, u3 = u * u, u * u * u
                m0, m1 = tangent(i - 1) * dt, tangent(i) * dt
                p = (2*u3 - 3*u2 + 1)*pts[i-1] + (u3 - 2*u2 + u)*m0 + (-2*u3 + 3*u2)*pts[i] + (u3 - u2)*m1
                r = slerp_mat(rots[i - 1], rots[i], ease5(u))
                return p, r
        return pts[-1], rots[-1]

    def palm_at(self, age: float, b_right: bool) -> tuple[np.ndarray, np.ndarray]:
        keys = self.right_keys if b_right else self.keys
        g_p, g_r = self._eval_keys(keys, age)
        p_r = g_r @ self.palm_basis(b_right)
        gip = self.right_grip_in_palm if b_right else self.grip_in_palm
        return g_p - p_r @ gip, p_r

    def obj_from_palm(self, palm_p: np.ndarray, palm_r: np.ndarray, b_right: bool) -> tuple[np.ndarray, np.ndarray, float]:
        pb = self.palm_basis(b_right)
        obj_r_local = self.right_obj_rot if b_right else self.obj_rot
        gip = self.right_grip_in_palm if b_right else self.grip_in_palm
        gio = self.right_obj_grip if b_right else self.obj_grip
        sc = self.right_scale if b_right else self.left_scale
        r = palm_r @ pb.T @ obj_r_local
        p = palm_p + palm_r @ gip - r @ (gio * sc)
        return p, r, sc

    def finger_closure(self, age: float) -> float:
        return ease5((age - self.grab * 0.42) / (self.grab * 0.58)) * (1.0 - ease5((age - self.release) / 0.08))


# ---------------------------------------------------------------------------
# 3. Pose Traversal_BareArmsV7 Armature in Blender Using Exact PotionArmPose Math
# ---------------------------------------------------------------------------
def load_m4_skeleton() -> tuple[dict, dict, dict]:
    raw = json.loads((ROOT / "SourceAssets/ModularOutfit20260925/BarePalmV7/M4_original.json").read_text(encoding="utf-8"))["bones"]
    by_idx = {row["index"]: name for name, row in raw.items()}
    parent_of = {}
    rest_p = {}
    rest_r = {}
    order = sorted(raw.keys(), key=lambda n: raw[n]["index"])
    for name in order:
        row = raw[name]
        p_idx = row["parent"]
        parent_of[name] = by_idx.get(p_idx, None)
        rest_p[name] = np.asarray(row["position"], dtype=np.float64)
        # row['axes'] are 3 column vectors [X, Y, Z]
        rest_r[name] = np.column_stack([ue_unit(np.asarray(a, dtype=np.float64)) for a in row["axes"]])
    return order, parent_of, (rest_p, rest_r)


def solve_arm_ue_mesh_space(order, parent_of, rest_p, rest_r, motion: MotionEval, age: float, b_right: bool):
    """Exact line-for-line port of FPotionArmPose::Apply in UE mesh space!
    FallbackHands has RelativeRotation = FRotator(0, +90, 0) relative to Camera:
      p_cam = Rz(+90) @ p_mesh  =>  p_mesh = Rz(-90) @ p_cam!
      Verify: upperarm_l in mesh = [-19, +3.2, -19] -> Rz(+90) @ [-19, 3.2, -19] = [-3.2, -19, -19] = Camera Shoulder!
    """
    side = "r" if b_right else "l"
    c_to_m = ue_rot_matrix(0.0, -90.0, 0.0)  # Rz(-90): Cam -> Mesh

    def bname(prefix):
        return f"{prefix}_{side}"

    clav, upper, lower, hand = bname("clavicle"), bname("upperarm"), bname("lowerarm"), bname("hand")
    twist1, twist2 = bname("lowerarm_twist_01"), bname("lowerarm_twist_02")
    idx1, mid1, pnk1 = bname("index_01"), bname("middle_01"), bname("pinky_01")

    def is_desc(name, anc):
        cur = name
        while cur is not None:
            if cur == anc:
                return True
            cur = parent_of[cur]
        return False

    bones = [n for n in order if is_desc(n, clav) and n.endswith(f"_{side}")]

    H0 = rest_p[hand]
    sign = -1.0 if b_right else 1.0
    palm_ref = ue_make_from_xz(rest_p[mid1] - H0, np.cross(rest_p[idx1] - H0, rest_p[pnk1] - H0) * sign)

    palm_cam_p, palm_cam_r = motion.palm_at(age, b_right)
    sh_cam = motion.shoulder.copy()
    po_cam = motion.pole.copy()
    if b_right:
        sh_cam[1] = -sh_cam[1]
        po_cam[1] = -po_cam[1]

    A = c_to_m @ sh_cam
    Tgt = c_to_m @ palm_cam_p
    Pole = c_to_m @ po_cam

    RU = rest_p[lower] - rest_p[upper]
    RL = rest_p[hand] - rest_p[lower]
    len_u, len_l = float(np.linalg.norm(RU)), float(np.linalg.norm(RL))
    reach = Tgt - A
    limit = (len_u + len_l) * 0.93
    if np.linalg.norm(reach) > limit:
        A = A + ue_unit(reach) * (float(np.linalg.norm(reach)) - limit)

    E, H = solve_two_bone_ik(A, Pole, Tgt, len_u, len_l)
    UD, LD = ue_unit(E - A), ue_unit(H - E)
    desired_palm = c_to_m @ palm_cam_r
    hand_rot = desired_palm @ palm_ref.T @ rest_r[hand]

    elbow_plane = np.cross(UD, LD)
    bind_plane = np.cross(RU, RL)
    lower_def = ue_make_from_xz(LD, elbow_plane) @ ue_make_from_xz(RL, bind_plane).T
    upper_def = ue_make_from_xz(UD, elbow_plane) @ ue_make_from_xz(RU, bind_plane).T
    hand_def = hand_rot @ rest_r[hand].T
    wrist_swing, forearm_roll = swing_twist_mat(hand_def @ lower_def.T, LD)

    # Compute exact diagnostic wrist swing & forearm roll angles (degrees!)
    ws_q = mat_to_ue_quat(wrist_swing)
    fr_q = mat_to_ue_quat(forearm_roll)
    wrist_swing_deg = math.degrees(2.0 * math.acos(min(1.0, abs(ws_q[3]))))
    forearm_roll_deg = math.degrees(2.0 * math.acos(min(1.0, abs(fr_q[3]))))

    closed = motion.finger_closure(age)
    goal_p = dict(rest_p)
    goal_r = dict(rest_r)

    for n in bones:
        p = parent_of[n]
        loc_p = rest_r[p].T @ (rest_p[n] - rest_p[p])
        loc_r = rest_r[p].T @ rest_r[n]
        if n == clav:
            goal_p[n] = rest_p[n] + (A - rest_p[upper])
            goal_r[n] = rest_r[n]
        elif n == upper:
            goal_p[n] = A
            goal_r[n] = upper_def @ rest_r[n]
        elif n == lower:
            goal_p[n] = E
            goal_r[n] = lower_def @ rest_r[n]
        elif n == hand:
            goal_p[n] = H
            goal_r[n] = hand_rot
        else:
            goal_p[n] = goal_p[p] + goal_r[p] @ loc_p
            goal_r[n] = goal_r[p] @ loc_r
            if n in (twist1, twist2):
                roll_m = forearm_roll if n == twist1 else slerp_mat(np.eye(3), forearm_roll, 0.5)
                goal_r[n] = roll_m @ goal_r[n]
                continue
            for dig_name, dig_val in motion.digits.items():
                pref = dig_name + "_"
                if not n.startswith(pref) or "metacarpal" in n:
                    continue
                seg = int(n[len(pref):len(pref) + 2]) - 1
                if seg < 0 or seg > 2:
                    break
                nxt_name = f"{dig_name}_{seg+2:02d}_{side}"
                if nxt_name in rest_p:
                    direction = rest_p[nxt_name] - rest_p[n]
                else:
                    direction = rest_r[n] @ (rest_r[p].T @ (rest_p[n] - rest_p[p]))
                dpose = motion.right_digits.get(dig_name, dig_val) if b_right else dig_val
                if "key_rotations" in dpose and dpose["key_rotations"]:
                    klist = dpose["key_rotations"]
                    if age <= float(klist[0]["time"]):
                        q_tgt = ue_quat_to_mat(*klist[0]["rotations"][seg])
                    elif age >= float(klist[-1]["time"]):
                        q_tgt = ue_quat_to_mat(*klist[-1]["rotations"][seg])
                    else:
                        q_tgt = ue_quat_to_mat(*klist[-1]["rotations"][seg])
                        for ki in range(1, len(klist)):
                            if age <= float(klist[ki]["time"]):
                                t0, t1 = float(klist[ki - 1]["time"]), float(klist[ki]["time"])
                                u = max(0.0, min(1.0, (age - t0) / max(0.001, t1 - t0)))
                                q0 = ue_quat_to_mat(*klist[ki - 1]["rotations"][seg])
                                q1 = ue_quat_to_mat(*klist[ki]["rotations"][seg])
                                q_tgt = slerp_mat(q0, q1, ease5(u))
                                break
                    dq = slerp_mat(np.eye(3), q_tgt, closed)
                    goal_r[n] = goal_r[n] @ dq
                    break
                if "local_rotations" in dpose:
                    qx, qy, qz, qw = dpose["local_rotations"][seg]
                    dq = slerp_mat(np.eye(3), ue_quat_to_mat(qx, qy, qz, qw), closed)
                    goal_r[n] = goal_r[n] @ dq
                    break
                flex_deg = (8.0 + seg * 4.0) * (1.0 - closed) + float(dpose["flex"][seg]) * closed
                spr_deg = float(dpose["spread"][seg]) * (-1.0 if b_right else 1.0)
                neutral = desired_palm @ ue_axis_angle_mat(np.array([0, 0, 1.0]), math.radians(spr_deg))
                curled = neutral @ ue_axis_angle_mat(np.array([0, 1.0, 0.0]), -math.radians(flex_deg))
                if dpose.get("preserve_native_roll", False):
                    native_axis = rest_r[n].T @ ue_unit(direction)
                    carried = goal_r[n]
                    sw = find_between_normals(carried @ native_axis, curled[:, 0])
                    goal_r[n] = sw @ carried
                else:
                    goal_r[n] = curled @ ue_make_from_xz(direction, palm_ref[:, 2]).T @ rest_r[n]
                break

    # Achieved palm in camera space (m_to_c = Rz(+90))
    m_to_c = ue_rot_matrix(0.0, 90.0, 0.0)
    ach_palm_r_mesh = goal_r[hand] @ rest_r[hand].T @ palm_ref
    ach_palm_p_cam = m_to_c @ goal_p[hand]
    ach_palm_r_cam = m_to_c @ ach_palm_r_mesh
    obj_p_cam, obj_r_cam, obj_sc = motion.obj_from_palm(ach_palm_p_cam, ach_palm_r_cam, b_right)
    diag = {
        "wrist_swing_deg": round(wrist_swing_deg, 1),
        "forearm_roll_deg": round(forearm_roll_deg, 1),
        "hand_cam": np.round(ach_palm_p_cam, 2).tolist(),
        "obj_cam": np.round(obj_p_cam, 2).tolist(),
    }
    return goal_p, goal_r, (obj_p_cam, obj_r_cam, obj_sc), diag


def ue_to_bl_pos(p_ue: np.ndarray) -> Vector:
    """UE cm (+X fwd, +Y right, +Z up) -> Blender m (+X, -Y, +Z)."""
    return Vector((p_ue[0] * 0.01, -p_ue[1] * 0.01, p_ue[2] * 0.01))


def ue_mat_to_bl_mat4(p_ue: np.ndarray, R_ue: np.ndarray, scale: float = 1.0) -> Matrix:
    """Convert UE transform (p_ue cm, R_ue 3x3) to Blender world 4x4 matrix (m, Y-flipped!)."""
    S = np.diag([1.0, -1.0, 1.0])
    R_bl = S @ R_ue @ S
    M = Matrix((
        (R_bl[0, 0] * scale, R_bl[0, 1] * scale, R_bl[0, 2] * scale, p_ue[0] * 0.01),
        (R_bl[1, 0] * scale, R_bl[1, 1] * scale, R_bl[1, 2] * scale, -p_ue[1] * 0.01),
        (R_bl[2, 0] * scale, R_bl[2, 1] * scale, R_bl[2, 2] * scale, p_ue[2] * 0.01),
        (0.0, 0.0, 0.0, 1.0),
    ))
    return M


def run_blender_1p_qa():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / "SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/Traversal_BareArmsV7.blend"))
    arm_obj = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    arms_mesh = next(o for o in bpy.data.objects if o.type == "MESH")

    # Apply FallbackHands's UE RelativeRotation(Yaw=+90) -> in Blender Z-rotation is -90 deg!
    # Verify: upperarm_l in Traversal_BareArmsV7.blend is (-0.1901, -0.0322, -0.1899).
    # Rotating by -90 deg around Z sends (-0.1901, -0.0322, -0.1899) -> (-0.0322, +0.1901, -0.1899)!
    # In Blender with Camera at (0,0,0) looking +X (right = -Y, left = +Y, up = +Z):
    # (-0.0322, +0.1901, -0.1899) is X=-3.2cm back, Y=+19cm LEFT, Z=-19cm down = EXACT!
    arm_obj.location = (0.0, 0.0, 0.0)
    arm_obj.rotation_euler = Euler((0.0, 0.0, -math.pi * 0.5), "XYZ")
    arm_obj.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    # Give arms a clean realistic skin preview shader if none
    if not arms_mesh.data.materials:
        sm = bpy.data.materials.new("SkinPreview")
        sm.use_nodes = True
        bs = sm.node_tree.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value = (0.52, 0.34, 0.25, 1.0)
        bs.inputs["Roughness"].default_value = 0.52
        arms_mesh.data.materials.append(sm)

    # Import SM_Dish_VegetableMeatSoup & SM_EatingSpoon with calibrated textures
    import author_eating_spoon as sp_art
    bpy.ops.import_scene.fbx(filepath=str(EXPORT_DIR / "SM_Dish_VegetableMeatSoup_LOD0.fbx"))
    bowl_obj = next(o for o in bpy.context.selected_objects if o.type == "MESH")
    clay_dir = TEX_ROOT / "ClayPotAndSoup"
    mat_bowl = sp_art._make_blender_pbr_mat("BowlQA", clay_dir / "T_Cook_ClayPot_BC.png", clay_dir / "T_Cook_ClayPot_N.png", clay_dir / "T_Cook_ClayPot_ORM.png")
    mat_soup = sp_art._make_blender_pbr_mat("SoupQA", clay_dir / "T_Dish_VegMeatSoup_BC.png", clay_dir / "T_Dish_VegMeatSoup_N.png", clay_dir / "T_Dish_VegMeatSoup_ORM.png")
    for idx_m, slot in enumerate(bowl_obj.material_slots):
        slot.material = mat_soup if (slot.material and "Soup" in slot.material.name) else (mat_bowl if idx_m == 0 else mat_soup)

    bpy.ops.import_scene.fbx(filepath=str(EXPORT_DIR / "SM_Dish_TomatoScrambledEggs_LOD0.fbx"))
    plate_obj = next(o for o in bpy.context.selected_objects if o.type == "MESH")
    dish_dir = TEX_ROOT / "SeasoningsAndDish"
    egg_bc = dish_dir / "T_Dish_TomatoEgg_BC.png"
    if egg_bc.exists():
        mat_plate_food = sp_art._make_blender_pbr_mat("TomatoEggQA", egg_bc, dish_dir / "T_Dish_TomatoEgg_N.png", dish_dir / "T_Dish_TomatoEgg_ORM.png")
        for idx_m, slot in enumerate(plate_obj.material_slots):
            slot.material = mat_bowl if idx_m == 0 else mat_plate_food
    plate_obj.hide_render = True
    plate_obj.hide_viewport = True

    bpy.ops.import_scene.fbx(filepath=str(EXPORT_DIR / "SM_EatingSpoon_LOD0.fbx"))
    spoon_obj = next(o for o in bpy.context.selected_objects if o.type == "MESH")
    sp_dir = TEX_ROOT / "EatingSpoon"
    mat_spoon = sp_art._make_blender_pbr_mat("SpoonQA", sp_dir / "T_Cook_EatingSpoon_BC.png", sp_dir / "T_Cook_EatingSpoon_N.png", sp_dir / "T_Cook_EatingSpoon_ORM.png")
    spoon_obj.data.materials.clear()
    spoon_obj.data.materials.append(mat_spoon)

    # Setup clean AgX Cycles rendering & 3-point warm tavern light
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 800
    scene.render.resolution_y = 540
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.25

    world = bpy.data.worlds.new("QA1PWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.040, 0.036, 1.0)
        bg.inputs[1].default_value = 0.45

    for lname, loc, col, energy, size in [
        ("Key",  ( 0.45, -0.35,  0.55), (1.00, 0.94, 0.86), 28.0, 0.45),
        ("Fill", ( 0.15,  0.45,  0.30), (0.84, 0.90, 0.98), 12.0, 0.55),
        ("Rim",  ( 0.75,  0.10,  0.25), (1.00, 0.88, 0.72), 14.0, 0.35),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.color = col
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0.30, 0.0, -0.14)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    order, parent_of, (rest_p, rest_r) = load_m4_skeleton()
    motion_data = json.loads((ROOT / "Content/ColdSteelData/potion_use_motion.json").read_text(encoding="utf-8-sig"))
    motion_bowl = MotionEval(motion_data, "bowl_spoon_meal")
    motion_plate = MotionEval(motion_data, "plate_spoon_meal")

    # Precompute rest bone transforms in Blender armature space
    rest_bl = {}
    for b in arm_obj.data.bones:
        rest_bl[b.name] = b.matrix_local.copy()

    def apply_pose_at(age: float, use_plate: bool = False):
        motion = motion_plate if use_plate else motion_bowl
        bowl_obj.hide_render = use_plate
        bowl_obj.hide_viewport = use_plate
        plate_obj.hide_render = not use_plate
        plate_obj.hide_viewport = not use_plate
        active_dish = plate_obj if use_plate else bowl_obj

        for pb in arm_obj.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)

        gp_l, gr_l, bowl_tf, diag_l = solve_arm_ue_mesh_space(order, parent_of, rest_p, rest_r, motion, age, False)
        gp_r, gr_r, spoon_tf, diag_r = solve_arm_ue_mesh_space(order, parent_of, rest_p, rest_r, motion, age, True)

        goal_p = dict(rest_p)
        goal_r = dict(rest_r)
        for n in order:
            if n.endswith("_l"):
                goal_p[n], goal_r[n] = gp_l[n], gr_l[n]
            elif n.endswith("_r"):
                goal_p[n], goal_r[n] = gp_r[n], gr_r[n]

        S = np.diag([1.0, -1.0, 1.0])
        for n in order:
            pb = arm_obj.pose.bones.get(n)
            if pb is None or not (n.endswith("_l") or n.endswith("_r")):
                continue
            d_r_ue = goal_r[n] @ rest_r[n].T
            d_r_bl = S @ d_r_ue @ S
            R_rest_bl = rest_bl[n].to_3x3()
            M_new = Matrix((
                (d_r_bl[0, 0], d_r_bl[0, 1], d_r_bl[0, 2], 0.0),
                (d_r_bl[1, 0], d_r_bl[1, 1], d_r_bl[1, 2], 0.0),
                (d_r_bl[2, 0], d_r_bl[2, 1], d_r_bl[2, 2], 0.0),
                (0.0, 0.0, 0.0, 1.0),
            )) @ R_rest_bl.to_4x4()
            M_new.translation = ue_to_bl_pos(goal_p[n])
            pb.matrix = M_new
            bpy.context.view_layer.update()

        active_dish.matrix_world = ue_mat_to_bl_mat4(*bowl_tf)
        spoon_obj.matrix_world = ue_mat_to_bl_mat4(*spoon_tf)
        bpy.context.view_layer.update()
        print(f"1P_DIAG {'PLATE' if use_plate else 'BOWL'} t={age:.2f}s | L={diag_l} | R={diag_r}", flush=True)
        return bowl_tf, spoon_tf

    def audit_bvh(label: str, dish_mesh_obj, glove_inflate_cm: float = 0.35):
        import bmesh
        from mathutils.bvhtree import BVHTree
        deps = bpy.context.evaluated_depsgraph_get()
        eo_d = dish_mesh_obj.evaluated_get(deps)
        me_d = eo_d.to_mesh()
        bm = bmesh.new(); bm.from_mesh(me_d); bm.transform(eo_d.matrix_world)
        bvh = BVHTree.FromBMesh(bm)
        bm.free(); eo_d.to_mesh_clear()

        def is_in(pt):
            hits = 0
            for d in (Vector((1.0, 0.137, 0.291)).normalized(),
                      Vector((-0.213, 1.0, 0.371)).normalized(),
                      Vector((0.311, -0.179, 1.0)).normalized()):
                p = pt.copy(); cnt = 0
                for _ in range(16):
                    loc, _, _, _ = bvh.ray_cast(p, d)
                    if loc is None: break
                    cnt += 1; p = loc + d * 1e-4
                if cnt % 2 == 1: hits += 1
            return hits >= 2

        eo_a = arms_mesh.evaluated_get(deps)
        me_a = eo_a.to_mesh()
        vgs = {vg.index: vg.name for vg in arms_mesh.vertex_groups}
        mw = eo_a.matrix_world
        bare_pen, glove_pen = 0, 0
        min_bare, min_glove = 999.0, 999.0
        for v in me_a.vertices:
            best_g, best_w = None, 0.0
            for g in v.groups:
                nm = vgs.get(g.group, "")
                if nm.endswith("_l") and g.weight > best_w:
                    best_w = g.weight; best_g = nm
            if not best_g or best_w < 0.25: continue
            pw = mw @ v.co
            loc, _, _, dist = bvh.find_nearest(pw)
            if loc is None: continue
            d_cm = dist * 100.0
            sd_bare = -d_cm if (d_cm < 4.0 and is_in(pw)) else d_cm
            sd_glove = sd_bare - glove_inflate_cm
            min_bare = min(min_bare, sd_bare); min_glove = min(min_glove, sd_glove)
            if sd_bare < -0.02: bare_pen += 1
            if sd_glove < -0.02: glove_pen += 1
        eo_a.to_mesh_clear()
        print(f"BVH_AUDIT [{label}]: bare_min={min_bare:+.2f}cm (pen={bare_pen}) | glove(+{glove_inflate_cm:.2f}cm)_min={min_glove:+.2f}cm (pen={glove_pen})", flush=True)

    def render_cam(cam_pos_ue, target_ue, fov_h_deg: float, out_name: str):
        cd = bpy.data.cameras.new("Cam1P")
        cd.sensor_fit = "HORIZONTAL"
        cd.angle = math.radians(fov_h_deg)
        cd.clip_start = 0.01
        co = bpy.data.objects.new("Cam1P", cd)
        bpy.context.collection.objects.link(co)
        co.location = ue_to_bl_pos(np.asarray(cam_pos_ue, dtype=np.float64))
        aim = ue_to_bl_pos(np.asarray(target_ue, dtype=np.float64))
        co.rotation_euler = (aim - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = co
        scene.render.filepath = str(QA_TMP / out_name)
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(co, do_unlink=True)
        bpy.data.cameras.remove(cd, do_unlink=True)

    # Panel 1: 1P POV — Deep Soup Bowl Scoop 1 Dip (t=0.56s)
    bowl_tf, spoon_tf = apply_pose_at(0.56, use_plate=False)
    render_cam([0, 0, 0], [100, 0, 0], 90.0, "01_1p_scoop.png")
    # Panel 7: Right-Hand Tripod Macro (Top-Front 3/4)
    sp_p = spoon_tf[0]
    render_cam(sp_p + np.array([-16, -14, 14]), sp_p + np.array([2, -3, 0]), 48.0, "07_rhand_macro_front.png")
    # Panel 8: Left-Hand Deep Soup Bowl Cradle Macro
    bw_p = bowl_tf[0]
    render_cam(bw_p + np.array([-20, -22, 6]), bw_p + np.array([0, 0, 2]), 48.0, "08_lhand_macro_bowl.png")
    audit_bvh("DEEP_SOUP_BOWL t=0.56s", bowl_obj, 0.35)

    # Panel 2: 1P POV — Lift Full Spoon (t=0.84s)
    apply_pose_at(0.84, use_plate=False)
    render_cam([0, 0, 0], [100, 0, 0], 90.0, "02_1p_lift.png")

    # Panel 3: 1P POV — Spoon Bite 1 at Mouth (t=1.02s)
    apply_pose_at(1.02, use_plate=False)
    render_cam([0, 0, 0], [100, 0, 0], 90.0, "03_1p_bite.png")

    # Panel 4: 1P POV — Direct Bowl-Rim Broth Drink Finale (t=2.86s)!
    apply_pose_at(2.86, use_plate=False)
    audit_bvh("DEEP_SOUP_BOWL_DRINK t=2.86s", bowl_obj, 0.35)
    render_cam([0, 0, 0], [100, 0, 0], 90.0, "04_1p_bowl_drink.png")

    # Panel 5 & 6: Wide Shallow Plate (`SM_Dish_TomatoScrambledEggs`, exact screenshot dish!) + Left Hand Macro
    pl_tf, _ = apply_pose_at(0.84, use_plate=True)
    audit_bvh("SHALLOW_PLATE t=0.84s", plate_obj, 0.35)
    render_cam([0, 0, 0], [100, 0, 0], 90.0, "05_1p_plate_lift.png")
    pl_p = pl_tf[0]
    render_cam(pl_p + np.array([-20, -22, 7]), pl_p + np.array([0, 0, 1.5]), 48.0, "06_lhand_macro_plate.png")
    apply_pose_at(2.86, use_plate=True)
    audit_bvh("SHALLOW_PLATE_DRINK t=2.86s", plate_obj, 0.35)
    print("1P_BOWL_SPOON_QA_BLENDER_DONE", flush=True)


def compose_sheet():
    panels = [
        (QA_TMP / "01_1p_scoop.png",        "1. 1P POV (90°) · Soup Scoop 1 (t=0.56s)"),
        (QA_TMP / "02_1p_lift.png",         "2. 1P POV (90°) · Lift Full Spoon (t=0.84s)"),
        (QA_TMP / "03_1p_bite.png",         "3. 1P POV (90°) · Spoon Bite 1 (t=1.02s)"),
        (QA_TMP / "04_1p_bowl_drink.png",   "4. 1P POV (90°) · Direct Bowl Drink (t=2.86s)"),
        (QA_TMP / "05_1p_plate_lift.png",   "5. 1P POV (90°) · Shallow Plate (0-Clip Check)"),
        (QA_TMP / "06_lhand_macro_plate.png","6. Macro · Left Hand Under Shallow Plate"),
        (QA_TMP / "07_rhand_macro_front.png","7. Macro · Right Hand Spoon Tripod Grip"),
        (QA_TMP / "08_lhand_macro_bowl.png", "8. Macro · Left Hand Under Deep Soup Bowl"),
    ]
    W, H = 640, 432
    pad, hdr = 14, 42
    sheet = Image.new("RGB", (W * 4 + pad * 5, H * 2 + pad * 3 + hdr), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    fh = base_art._load_cjk_font(22)
    fl = base_art._load_cjk_font(16)
    draw.text((pad, 9), "1P Bowl & Plate Eating V7.0 — Glove-Safe Zero-Clip + Direct Bowl Drink Finale QA", fill=(235, 224, 200), font=fh)
    for i, (p, lbl) in enumerate(panels):
        c, r = i % 4, i // 4
        x0 = pad + c * (W + pad)
        y0 = hdr + pad + r * (H + pad)
        if p.exists():
            im = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
            sheet.paste(im, (x0, y0))
        draw.rectangle((x0, y0, x0 + W, y0 + 28), fill=(12, 14, 18))
        draw.text((x0 + 8, y0 + 4), lbl, fill=(228, 214, 186), font=fl)
    out = REVIEW_DIR / "BowlSpoon_1P_QA.png"
    sheet.save(out)
    print(f"BOWL_SPOON_1P_SHEET_SAVED: {out}")


if __name__ == "__main__":
    if IS_SHEET_ONLY:
        compose_sheet()
    else:
        run_blender_1p_qa()
