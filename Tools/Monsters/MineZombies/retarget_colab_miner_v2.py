"""FPSGAME Dedicated Blender 5.1 Retarget & 60fps Polish Pipeline for Colab HY-Motion -> MinerZombie V2 (55-Bone).

Upgrades raw 30fps SMPL-H `.npz` candidates from Colab HY-Motion 1.0 onto `MinerZombie_Master_V2.blend` (cm scale, 55 bones):
  1. Exact A-pose -> T-pose arm rest calibration (eliminates 42-deg drooping arms / thigh clipping!)
  2. 30 -> 60 FPS quaternion SLERP + Catmull-Rom root spline resampling + optional impact-peak timing alignment
  3. Zero-phase Gaussian smoothing + second-order spring-damper inertia (spine/neck/head/wrists)
  4. Centimeter-calibrated 2-Bone Analytical Leg IK foot locking + sole-to-floor grounding (Z=0 cm)
  5. Seamless cosine/smoothstep loop closure for Idle/Walk/Stagger cycles
  6. Exact 30-bone anatomical 5-finger grip layer (Pickaxe / Hammer / Lantern / Throw release opening!)
  7. 1:1 cm UE 5.8 Armature-only FBX export (`apply_unit_scale=False`, `FBX_SCALE_NONE`, `MinerZombieRoot` locked)
  8. Optional Cycles action-frame verification snapshot with real attached Helmet/Pickaxe/Hammer/Lantern props!
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

# Reuse pure-NumPy math utilities from MotionPipeline
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
import retarget_polish_blender as rpb  # noqa: E402

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
MASTER_BLEND = SRC / "BlenderMaster" / "MinerZombie_Master_V2.blend"
META_JSON = SRC / "BlenderMaster" / "character_meta_v2.json"
PROPS_BLEND = SRC / "Props" / "MineProps_Master.blend"

FINGER_PRESETS = {
    "pickaxe": {
        "Index":  (-66.0, -78.0, -48.0),
        "Middle": (-70.0, -82.0, -52.0),
        "Ring":   (-74.0, -84.0, -54.0),
        "Pinky":  (-76.0, -80.0, -50.0),
        "Thumb":  (-34.0, -46.0, -34.0),
    },
    "hammer": {
        "Index":  (-70.0, -82.0, -52.0),
        "Middle": (-74.0, -86.0, -56.0),
        "Ring":   (-78.0, -88.0, -58.0),
        "Pinky":  (-80.0, -84.0, -52.0),
        "Thumb":  (-38.0, -50.0, -36.0),
    },
    "lantern": {
        "Index":  (-74.0, -88.0, -56.0),
        "Middle": (-78.0, -92.0, -58.0),
        "Ring":   (-80.0, -92.0, -58.0),
        "Pinky":  (-78.0, -86.0, -54.0),
        "Thumb":  (-42.0, -52.0, -38.0),
    },
    "claw": {
        "Index":  (-26.0, -34.0, -22.0),
        "Middle": (-30.0, -38.0, -24.0),
        "Ring":   (-34.0, -42.0, -26.0),
        "Pinky":  (-38.0, -44.0, -28.0),
        "Thumb":  (-16.0, -22.0, -14.0),
    },
    "open": {
        "Index":  (6.0, 4.0, 2.0),
        "Middle": (6.0, 4.0, 2.0),
        "Ring":   (4.0, 2.0, 0.0),
        "Pinky":  (2.0, 0.0, 0.0),
        "Thumb":  (4.0, 2.0, 0.0),
    },
}


def apply_30_finger_pose(arm, side: str, style: str, strength: float = 1.0) -> None:
    cfg = FINGER_PRESETS[style]
    s = float(strength)
    for fname, (a1, a2, a3) in cfg.items():
        for seg_i, ang in enumerate((a1, a2, a3), start=1):
            pb = arm.pose.bones.get(f"{side}Hand{fname}{seg_i}")
            if pb is None:
                continue
            pb.rotation_mode = "QUATERNION"
            z_opp = 0.0
            if fname == "Thumb" and seg_i == 1 and style in ("pickaxe", "hammer", "lantern"):
                z_opp = math.radians((-10.0 if side == "Right" else 10.0) * max(0.0, s))
            pb.rotation_quaternion = Euler((math.radians(ang * s), 0.0, z_opp), "XYZ").to_quaternion()


def blend_30_finger_pose(arm, side: str, style_a: str, style_b: str, alpha: float) -> None:
    a = max(0.0, min(1.0, float(alpha)))
    ca, cb = FINGER_PRESETS[style_a], FINGER_PRESETS[style_b]
    for fname in ca:
        for seg_i in range(3):
            pb = arm.pose.bones.get(f"{side}Hand{fname}{seg_i + 1}")
            if pb is None:
                continue
            pb.rotation_mode = "QUATERNION"
            ang = ca[fname][seg_i] * (1.0 - a) + cb[fname][seg_i] * a
            za = (-10.0 if side == "Right" else 10.0) if (fname == "Thumb" and seg_i == 0 and style_a in ("pickaxe", "hammer", "lantern")) else 0.0
            zb = (-10.0 if side == "Right" else 10.0) if (fname == "Thumb" and seg_i == 0 and style_b in ("pickaxe", "hammer", "lantern")) else 0.0
            z_opp = math.radians(za * (1.0 - a) + zb * a)
            pb.rotation_quaternion = Euler((math.radians(ang), 0.0, z_opp), "XYZ").to_quaternion()


def compute_a_to_t_rest_corrections(arm, bone_map: Dict[str, str]) -> Dict[str, Matrix]:
    """Compute exact 0.000-deg orthonormal T-pose basis alignment for Left/Right Arm, ForeArm & Hand.
    Maps anatomical Hand frame (along=+hx, thumb_radial=+hy, dorsum=+hz) -> SMPL-H canonical T-pose
    (along=+/-X, thumb_radial=-Y forward, dorsum=+Z up) with det=+1 and ZERO parasitic twist!"""
    corr: Dict[str, Matrix] = {}
    for side, tx in (("Left", Vector((1.0, 0.0, 0.0))), ("Right", Vector((-1.0, 0.0, 0.0)))):
        p_arm = arm.data.bones[f"{side}Arm"].head_local.copy()
        p_fore = arm.data.bones[f"{side}ForeArm"].head_local.copy()
        p_hand = arm.data.bones[f"{side}Hand"].head_local.copy()
        p_mid = arm.data.bones[f"{side}HandMiddle1"].head_local.copy()
        p_idx = arm.data.bones[f"{side}HandIndex1"].head_local.copy()
        p_pnk = arm.data.bones[f"{side}HandPinky1"].head_local.copy()

        hx = (p_mid - p_hand).normalized()
        rad = p_idx - p_pnk
        hy = (rad - hx * rad.dot(hx)).normalized()
        hz = hx.cross(hy).normalized()
        if hz.z < 0.0:
            hz = -hz

        ty = Vector((0.0, -1.0, 0.0))
        tz = Vector((0.0, 0.0, 1.0))
        m_rest_h = Matrix((hx, hy, hx.cross(hy))).transposed()
        m_tgt_h = Matrix((tx, ty, tx.cross(ty))).transposed()
        corr[f"{side}Hand"] = (m_tgt_h @ m_rest_h.transposed()).normalized()

        for bname, p0, p1 in ((f"{side}Arm", p_arm, p_fore), (f"{side}ForeArm", p_fore, p_hand)):
            bx = (p1 - p0).normalized()
            bz = (hz - bx * hz.dot(bx)).normalized()
            by = bz.cross(bx).normalized()
            m_rest = Matrix((bx, by, bz)).transposed()
            m_tgt = Matrix((tx, tz.cross(tx).normalized(), tz)).transposed()
            corr[bname] = (m_tgt @ m_rest.transposed()).normalized()
    return corr


def clamp_smpl_x_twist_mat(R_mat: np.ndarray, max_deg: float) -> np.ndarray:
    """Gimbal-lock-free swing-twist clamp around SMPL-H local +X axis (humerus arm axis)."""
    q = Matrix(R_mat.tolist()).to_quaternion().normalized()
    q_tw = Quaternion((q.w, q.x, 0.0, 0.0))
    if q_tw.magnitude < 1e-6:
        return R_mat
    q_tw.normalize()
    q_sw = q @ q_tw.inverted()
    ang = q_tw.angle
    if ang > math.pi:
        ang -= 2.0 * math.pi
    lim = math.radians(max_deg)
    if abs(ang) > lim:
        sgn = 1.0 if q_tw.axis.x >= 0.0 else -1.0
        q_tw = Quaternion((sgn, 0.0, 0.0), max(-lim, min(lim, ang)))
    return np.array((q_sw @ q_tw).normalized().to_matrix(), dtype=np.float64)


def scale_cap_rotmat(R_mat: np.ndarray, scale: float, max_deg: float) -> np.ndarray:
    """Scale a local rotation cleanly along its exact axis-angle and cap magnitude at max_deg."""
    q = Matrix(R_mat.tolist()).to_quaternion().normalized()
    ax, ang = q.to_axis_angle()
    if ang > math.pi:
        ang -= 2.0 * math.pi
    ang_new = max(-math.radians(max_deg), min(math.radians(max_deg), ang * scale))
    if abs(ang_new) < 1e-6 or ax.length < 1e-6:
        return np.eye(3, dtype=np.float64)
    return np.array(Quaternion(ax.normalized(), ang_new).to_matrix(), dtype=np.float64)


# Authentic HY-Motion lantern-carry left-arm local axis-angle targets (measured from lantern_idle_v03.npz)
LANTERN_HOLD_LEFT_AA = {
    13: np.array([-0.3105,  0.0581, -0.4003], dtype=np.float64),
    16: np.array([-0.0935, -0.7866, -0.6371], dtype=np.float64),
    18: np.array([-0.4299, -0.7719,  0.2094], dtype=np.float64),
    20: np.array([ 0.4188,  0.0642, -0.0214], dtype=np.float64),
}

# Calm waist/rib-height front-left counterbalance lantern hold during right-hand hammer Slam (never rises to chin or hides behind leg!)
LANTERN_SLAM_HOLD_LEFT_AA = {
    13: np.array([-0.15,   0.04,  -0.32], dtype=np.float64),
    16: np.array([-0.12,  -0.48,  -1.02], dtype=np.float64),
    18: np.array([-0.24,  -0.68,   0.10], dtype=np.float64),
    20: np.array([ 0.25,   0.05,  -0.04], dtype=np.float64),
}

# Authentic HY-Motion right-arm hammer-guard pose (measured from lantern_idle_v03.npz; mirrored version for mirror_x=True)
HAMMER_GUARD_RIGHT_AA = {
    14: np.array([-0.5010,  0.2038,  0.4311], dtype=np.float64),
    17: np.array([ 0.9593, -0.7252,  0.6212], dtype=np.float64),
    19: np.array([-0.0886,  1.2158,  0.0868], dtype=np.float64),
    21: np.array([ 0.5281, -0.0729, -0.0414], dtype=np.float64),
}
HAMMER_GUARD_LEFT_PRE_MIRROR_AA = {
    13: np.array([-0.5010, -0.2038, -0.4311], dtype=np.float64),
    16: np.array([ 0.9593,  0.7252, -0.6212], dtype=np.float64),
    18: np.array([-0.0886, -1.2158, -0.0868], dtype=np.float64),
    20: np.array([ 0.5281,  0.0729,  0.0414], dtype=np.float64),
}


def sanitize_smplh_arm_joints(
    R_local: np.ndarray,
    right_weapon: bool,
    left_lantern: bool,
    left_arm_lantern_hold: bool = False,
    left_arm_slam_lantern: bool = False,
    right_arm_hammer_guard: bool = False,
    throw_wide_arc: bool = False,
    mirror_x: bool = False,
) -> np.ndarray:
    """V4 Full Upper-Body Anatomical Sanitization in SMPL-H Y-up local joint space:
      - Intervertebral Spine1/2/3 limits (+-26 deg/joint) & Neck/Head twist/pitch limits (zero neck twist!)
      - Collar (clavicle) damping (0.55x, cap 18 deg) -> eliminates armpit/back-shirt over-stretch!
      - Humerus (L/R_Shoulder) gimbal-lock-free axial X-twist clamp (+-65 deg)
      - Optional steady left-arm lantern-carry hold OR right-arm hammer guard blend
      - Transfers 65% of axial wrist pronation/supination cleanly up to ForeArm (+-68 deg)
      - Hard-clamps residual wrist axial twist to +-15 deg & elbow hinge to [0, 128 deg].
    """
    out = R_local.copy()
    T = out.shape[0]
    kern = np.array([0.1, 0.2, 0.4, 0.2, 0.1], dtype=np.float64)

    # 1) Optional calm left-arm lantern-carry stabilization (for Walk_B and front-left counterbalance during Slam!)
    if left_arm_lantern_hold or left_arm_slam_lantern:
        l_map = LANTERN_SLAM_HOLD_LEFT_AA if left_arm_slam_lantern else LANTERN_HOLD_LEFT_AA
        l_w = 0.88 if left_arm_slam_lantern else 0.78
        for j_idx, aa_tgt in l_map.items():
            q_tgt = Matrix(rpb.axis_angle_to_rotmat(aa_tgt).tolist()).to_quaternion().normalized()
            for t in range(T):
                q_src = Matrix(out[t, j_idx].tolist()).to_quaternion().normalized()
                if q_src.dot(q_tgt) < 0.0:
                    q_src = -q_src
                q_b = q_src.slerp(q_tgt, l_w).normalized()
                out[t, j_idx] = np.array(q_b.to_matrix(), dtype=np.float64)

    # 1B) Optional steady right-arm hammer counterbalance guard (for mirrored left-arm overhead Lantern Throw!)
    if right_arm_hammer_guard:
        guard_map = HAMMER_GUARD_LEFT_PRE_MIRROR_AA if mirror_x else HAMMER_GUARD_RIGHT_AA
        for j_idx, aa_tgt in guard_map.items():
            q_tgt = Matrix(rpb.axis_angle_to_rotmat(aa_tgt).tolist()).to_quaternion().normalized()
            for t in range(T):
                q_src = Matrix(out[t, j_idx].tolist()).to_quaternion().normalized()
                if q_src.dot(q_tgt) < 0.0:
                    q_src = -q_src
                q_b = q_src.slerp(q_tgt, 0.76).normalized()
                out[t, j_idx] = np.array(q_b.to_matrix(), dtype=np.float64)

    # 2) Intervertebral Spine1/2/3 & Neck/Head Euler bounds (eliminates spine kinks & extreme neck twisting!)
    euler_limits = {
        3:  ((-26.0, 26.0), (-24.0, 24.0), (-22.0, 22.0)),  # Spine1 (Spine02)
        6:  ((-26.0, 26.0), (-24.0, 24.0), (-22.0, 22.0)),  # Spine2 (Spine01)
        9:  ((-26.0, 26.0), (-24.0, 24.0), (-22.0, 22.0)),  # Spine3 (Spine)
        12: ((-28.0, 30.0), (-34.0, 34.0), (-20.0, 20.0)),  # Neck
        15: ((-32.0, 34.0), (-40.0, 40.0), (-22.0, 22.0)),  # Head
    }
    for j_idx, lims in euler_limits.items():
        ang = np.zeros((T, 3), dtype=np.float64)
        for t in range(T):
            e = Matrix(out[t, j_idx].tolist()).to_euler("XYZ")
            ang[t] = [e.x, e.y, e.z]
        ang = np.unwrap(ang, axis=0)
        for k in range(3):
            ang[:, k] -= round(float(np.median(ang[:, k])) / (2.0 * math.pi)) * 2.0 * math.pi
            ang[:, k] = np.clip(ang[:, k], math.radians(lims[k][0]), math.radians(lims[k][1]))
        if T >= 5:
            pad = np.pad(ang, ((2, 2), (0, 0)), mode="edge")
            for k in range(3):
                ang[:, k] = np.convolve(pad[:, k], kern, mode="valid")
        for t in range(T):
            out[t, j_idx] = np.array(Euler((ang[t, 0], ang[t, 1], ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    # 3) Collar damping (13, 14) & Humerus gimbal-lock-free axial twist clamp (16, 17)
    for t in range(T):
        out[t, 13] = scale_cap_rotmat(out[t, 13], 0.55, 18.0)
        out[t, 14] = scale_cap_rotmat(out[t, 14], 0.55, 18.0)
        out[t, 16] = clamp_smpl_x_twist_mat(out[t, 16], 65.0)
        out[t, 17] = clamp_smpl_x_twist_mat(out[t, 17], 65.0)

    # 4) Elbow & Wrist anatomical swing-twist sanitization (65% wrist axial twist -> forearm!)
    for side, e_idx, w_idx, sgn in (("L", 18, 20, +1.0), ("R", 19, 21, -1.0)):
        e_ang = np.zeros((T, 3), dtype=np.float64)
        w_ang = np.zeros((T, 3), dtype=np.float64)
        for t in range(T):
            ee = Matrix(out[t, e_idx].tolist()).to_euler("XYZ")
            we = Matrix(out[t, w_idx].tolist()).to_euler("XYZ")
            e_ang[t] = [ee.x, ee.y, ee.z]
            w_ang[t] = [we.x, we.y, we.z]
        e_ang = np.unwrap(e_ang, axis=0)
        w_ang = np.unwrap(w_ang, axis=0)
        for arr in (e_ang, w_ang):
            for k in range(3):
                arr[:, k] -= round(float(np.median(arr[:, k])) / (2.0 * math.pi)) * 2.0 * math.pi

        w_ang = (w_ang + math.pi) % (2.0 * math.pi) - math.pi
        wx_transfer = np.clip(w_ang[:, 0], math.radians(-110.0), math.radians(110.0)) * 0.65
        e_ang[:, 0] = np.clip(e_ang[:, 0] + wx_transfer, math.radians(-68.0), math.radians(68.0))
        w_ang[:, 0] = np.clip(w_ang[:, 0] - wx_transfer, math.radians(-15.0), math.radians(15.0))

        # CRITICAL V5 FIX: SMPL-H Y-up (+X Left, +Y Up, +Z Forward) anatomical elbow flexion signs!
        # Left forearm (+X) flexes FORWARD (+Z) via NEGATIVE Y [-128..+6 deg];
        # Right forearm (-X) flexes FORWARD (+Z) via POSITIVE Y [-6..+128 deg]!
        # For overhead lantern throw, cap throwing elbow flexion at 38 deg so the lit lantern sweeps wide & clear of the helmet!
        is_throw_arm = throw_wide_arc and ((side == "R" and mirror_x) or (side == "L" and not mirror_x))
        e_max = 38.0 if is_throw_arm else 128.0
        if sgn > 0:
            e_ang[:, 1] = np.clip(e_ang[:, 1], math.radians(-e_max), math.radians(6.0))
        else:
            e_ang[:, 1] = np.clip(e_ang[:, 1], math.radians(-6.0), math.radians(e_max))
        e_ang[:, 2] = np.clip(e_ang[:, 2], math.radians(-10.0), math.radians(10.0))

        # Realistic grip-dependent wrist flexion/extension (Z) and radial/ulnar deviation (Y)
        if side == "R" and right_weapon:
            w_ang[:, 1] = np.clip(w_ang[:, 1], math.radians(-18.0), math.radians(22.0))
            w_ang[:, 2] = np.clip(w_ang[:, 2], math.radians(-18.0), math.radians(18.0))
        elif side == "L" and left_lantern:
            w_ang[:, 1] = np.clip(w_ang[:, 1], math.radians(-24.0), math.radians(24.0))
            w_ang[:, 2] = np.clip(w_ang[:, 2], math.radians(-26.0), math.radians(26.0))
        else:
            w_ang[:, 1] = np.clip(w_ang[:, 1], math.radians(-24.0), math.radians(24.0))
            w_ang[:, 2] = np.clip(w_ang[:, 2], math.radians(-40.0), math.radians(36.0))

        for arr in (e_ang, w_ang):
            if T >= 5:
                pad = np.pad(arr, ((2, 2), (0, 0)), mode="edge")
                for k in range(3):
                    arr[:, k] = np.convolve(pad[:, k], kern, mode="valid")

        for t in range(T):
            out[t, e_idx] = np.array(Euler((e_ang[t, 0], e_ang[t, 1], e_ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)
            out[t, w_idx] = np.array(Euler((w_ang[t, 0], w_ang[t, 1], w_ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)
    return out


def compute_weapon_grip_local(arm, fwd_tilt_deg: float = 28.0) -> Matrix:
    """Compute exact RightHand-local matrix of SM_MinerPickaxe/Hammer (matches MinerZombie.cpp 28-deg ergonomic grip!)."""
    p_hand = arm.data.bones["RightHand"].head_local.copy()
    p_mid = arm.data.bones["RightHandMiddle1"].head_local.copy()
    p_idx = arm.data.bones["RightHandIndex1"].head_local.copy()
    p_pnk = arm.data.bones["RightHandPinky1"].head_local.copy()
    hx = (p_mid - p_hand).normalized()
    rad = p_idx - p_pnk
    hy = (rad - hx * rad.dot(hx)).normalized()
    hz = hx.cross(hy).normalized()
    if hz.z < 0.0:
        hz = -hz
    r_grip = p_hand + hx * 7.55 + hy * 0.15 - hz * 2.85
    a = math.radians(fwd_tilt_deg)
    pz = (hy * math.cos(a) + hx * math.sin(a)).normalized()
    px = (hx * math.cos(a) - hy * math.sin(a)).normalized()
    py = pz.cross(px).normalized()
    wm = Matrix.Translation(r_grip) @ Matrix((px, py, pz)).transposed().to_4x4()
    return arm.data.bones["RightHand"].matrix_local.inverted() @ wm


def clamp_bone_axial_twist(q: Quaternion, max_deg: float) -> Quaternion:
    """Swing-twist clamp around local bone +Y axis so bone never exceeds +-max_deg axial twist!"""
    q_tw = Quaternion((q.w, 0.0, q.y, 0.0))
    if q_tw.magnitude < 1e-6:
        return q.normalized()
    q_tw.normalize()
    q_sw = q @ q_tw.inverted()
    ang = q_tw.angle
    if ang > math.pi:
        ang -= 2.0 * math.pi
    lim = math.radians(max_deg)
    if abs(ang) > lim:
        axis_sign = 1.0 if q_tw.axis.y >= 0.0 else -1.0
        q_tw = Quaternion((0.0, axis_sign, 0.0), max(-lim, min(lim, ang)))
    return (q_sw @ q_tw).normalized()


def smoothstep01(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def _eval_smooth_keyframes(u: float, keys: List[Tuple[float, Any]]) -> Any:
    """Catmull-Rom-like Hermite smoothstep interpolation over sorted (u, val) keyframes (float or Vector)."""
    if u <= keys[0][0]:
        return keys[0][1].copy() if isinstance(keys[0][1], Vector) else keys[0][1]
    if u >= keys[-1][0]:
        return keys[-1][1].copy() if isinstance(keys[-1][1], Vector) else keys[-1][1]
    for i in range(len(keys) - 1):
        u0, v0 = keys[i]
        u1, v1 = keys[i + 1]
        if u0 <= u <= u1:
            t = smoothstep01((u - u0) / max(1e-6, u1 - u0))
            return v0.lerp(v1, t) if isinstance(v0, Vector) else (v0 * (1.0 - t) + v1 * t)
    return keys[-1][1].copy() if isinstance(keys[-1][1], Vector) else keys[-1][1]


def _solve_clean_arm_ik(arm, upper_name: str, lower_name: str, end_name: str, target_pos: Vector, pole_pos: Vector) -> None:
    """Analytical 2-Bone Arm IK with ZERO parasitic humerus/forearm roll:
    Constructs exact anatomical bone world frames directly from the (Shoulder, Elbow, Wrist) triangle
    using the armature's rest bone-local axes so RightForeArm stays a pure 1-DOF elbow hinge (0 deg twist!)."""
    p_sh = rpb.bone_world_mat(arm, upper_name).translation.copy()
    p_el_cur = rpb.bone_world_mat(arm, lower_name).translation.copy()
    p_wr_cur = rpb.bone_world_mat(arm, end_name).translation.copy()
    L1 = (p_el_cur - p_sh).length
    L2 = (p_wr_cur - p_el_cur).length
    if L1 < 1e-4 or L2 < 1e-4:
        return

    to_t = target_pos - p_sh
    d = max(abs(L1 - L2) + 0.5, min(L1 + L2 - 0.5, to_t.length))
    dir_t = to_t.normalized()
    pole_v = pole_pos - p_sh
    pole_perp = pole_v - dir_t * pole_v.dot(dir_t)
    if pole_perp.length < 1e-4:
        pole_perp = Vector((-1.0, 0.5, 0.0))
        pole_perp = pole_perp - dir_t * pole_perp.dot(dir_t)
    pole_perp.normalize()

    cos_a = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2.0 * L1 * d)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
    p_el = p_sh + (dir_t * cos_a + pole_perp * sin_a) * L1
    p_wr = p_sh + dir_t * d

    u_dir = (p_el - p_sh).normalized()
    f_dir = (p_wr - p_el).normalized()
    # Bend normal (elbow hinge axis) perpendicular to the IK triangle plane
    hinge = u_dir.cross(f_dir)
    if hinge.length < 1e-4:
        hinge = dir_t.cross(pole_perp)
    hinge.normalize()
    # Ensure consistent anatomical bend-normal orientation across frames
    u_perp = hinge.cross(u_dir).normalized()
    f_perp = hinge.cross(f_dir).normalized()

    # Align each bone's rest Y-axis -> bone_dir and rest bend axis -> hinge (derived from rest elbow bend!)
    def _place_bone(bname: str, b_head: Vector, b_dir: Vector, b_hinge: Vector, b_perp: Vector) -> None:
        b_rest = arm.data.bones[bname]
        # Rest bone +Y is along bone (head->tail); compute rest bend normal from rest arm -> forearm!
        r_sh = arm.data.bones[upper_name].head_local
        r_el = arm.data.bones[lower_name].head_local
        r_wr = arm.data.bones[end_name].head_local
        # In rest pose RightArm extends -X (forward -Y bend => hinge +Z); LeftArm extends +X (forward -Y bend => hinge -Z)!
        r_dir = (b_rest.tail_local - b_rest.head_local).normalized()
        r_h = Vector((0.0, 0.0, -1.0 if upper_name.startswith("Left") else 1.0))
        r_h = (r_h - r_dir * r_h.dot(r_dir)).normalized()
        r_p = r_h.cross(r_dir).normalized()
        M_rest_frame = Matrix((r_p, r_dir, r_h)).transposed()
        M_cur_frame = Matrix((b_perp, b_dir, b_hinge)).transposed()
        R_delta = M_cur_frame @ M_rest_frame.transposed()
        R_bone_rest = (arm.matrix_world @ b_rest.matrix_local).to_3x3().normalized()
        wm = (R_delta @ R_bone_rest).to_4x4()
        wm.translation = b_head.copy()
        rpb.set_bone_world_mat(arm, bname, wm)

    _place_bone(upper_name, p_sh, u_dir, hinge, u_perp)
    _place_bone(lower_name, p_el, f_dir, hinge, f_perp)


def solve_pickaxe_overhead_strike(arm, T_dst: int, fps: int, spec: Dict[str, Any], grip_loc: Matrix) -> None:
    """V6 Kinematic Overhead Pickaxe Cleave Solver (Anatomical Zero-Twist Edition):
    1. Centers torso/chest yaw gently toward the enemy so the zombie faces the target it cleaves (eliminates 65-deg sideways torso twist!).
    2. Drives RightArm + RightForeArm via clean zero-twist 2-bone IK along a true overhead forward-downward pickaxe chop arc.
    3. Derives target pickaxe shaft pitch organically from the live forearm angle + subtle anatomical wrist cock/snap
       so RightHand NEVER kinks (<=25 deg) and RightForeArm twist stays natural (<=60 deg), while at impact:
       - Shaft (+Z) stretches cleanly FORWARD toward the enemy (+0.85..+0.98 Fwd),
       - Sharp curved Spike (+X) drives 90%+ STRAIGHT DOWN-FORWARD into the target,
       - Tip stays cleanly at player chest/torso height (Tip Fwd ~ +105..118 cm, Tip Z ~ 75..100 cm, zero underground!).
    """
    style = spec.get("pickaxe_cleave_style")
    if not style:
        return
    scene = bpy.context.scene
    peak_u = float(spec.get("peak_dst_u", 0.492))
    R_grip_inv = grip_loc.to_3x3().normalized().transposed()

    p_sh0 = arm.data.bones["RightArm"].head_local.copy()
    p_el0 = arm.data.bones["RightForeArm"].head_local.copy()
    p_wr0 = arm.data.bones["RightHand"].head_local.copy()
    L_upper = (p_el0 - p_sh0).length
    L_lower = (p_wr0 - p_el0).length
    max_reach = (L_upper + L_lower) * 0.93

    # Step 1: Soft-center excessive spine/pelvis yaw toward forward (-Y) during combat strike so chest faces enemy!
    for f in range(T_dst):
        u = f / max(1, T_dst - 1)
        w_t = smoothstep01(u / 0.16) * smoothstep01((1.0 - u) / 0.20)
        if w_t < 1e-4:
            continue
        scene.frame_set(f)
        bpy.context.view_layer.update()
        # Measure chest forward vector (-Y in rest!) and damp excessive Z-yaw > 16 deg cleanly across Spine02/Spine01/Spine
        sp_wm = rpb.bone_world_mat(arm, "Spine")
        sp_rest = (arm.matrix_world @ arm.data.bones["Spine"].matrix_local).to_3x3().normalized()
        R_sp_delta = sp_wm.to_3x3().normalized() @ sp_rest.transposed()
        chest_fwd = R_sp_delta @ Vector((0.0, -1.0, 0.0))
        yaw = math.atan2(chest_fwd.x, -chest_fwd.y)  # +yaw = turned left (+X), -yaw = turned right (-X)
        # Keep organic athletic windup coil (~-14 deg right @ windup) -> forward cleave (~+10 deg left @ impact)
        want_yaw = math.radians(-14.0 * math.exp(-((u - 0.30) / 0.15) ** 2) + 8.0 * math.exp(-((u - peak_u) / 0.16) ** 2))
        excess = yaw - want_yaw
        if abs(excess) > math.radians(4.0):
            corr = -excess * 0.72 * w_t
            q_corr = Quaternion(Vector((0.0, 0.0, 1.0)), corr / 3.0)
            for bn in ("Spine02", "Spine01", "Spine"):
                wm = rpb.bone_world_mat(arm, bn)
                new_m = (q_corr.to_matrix() @ wm.to_3x3()).to_4x4()
                new_m.translation = wm.translation.copy()
                rpb.set_bone_world_mat(arm, bn, new_m)
                pb = arm.pose.bones[bn]
                pb.rotation_mode = "QUATERNION"
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Step 2: Define shoulder-relative hand arc & natural strike plane for all 3 distinct variants
    if style == "diagonal":
        hand_keys = [
            (0.00, Vector((-14.0, -18.0, -34.0))),
            (0.16, Vector((-30.0,  -4.0, +16.0))),
            (0.30, Vector((-32.0,  +6.0, +38.0))),   # High wide right-shoulder windup (30+ cm clear of helmet!)
            (0.41, Vector((-18.0, -24.0, +34.0))),   # Over-the-top acceleration
            (peak_u, Vector(( -4.0, -48.0, -18.0))), # Diagonal forward chest cleave
            (0.62, Vector(( +4.0, -38.0, -36.0))),   # Follow-through arrest
            (0.80, Vector((-10.0, -24.0, -36.0))),
            (1.00, Vector((-14.0, -18.0, -34.0))),
        ]
        plane_tilt_deg = 16.0
        plane_yaw_deg = 6.0
    elif style == "heavy_smash":
        hand_keys = [
            (0.00, Vector((-12.0, -16.0, -36.0))),
            (0.18, Vector((-26.0,  -2.0, +18.0))),
            (0.32, Vector((-26.0,  +8.0, +42.0))),   # Extra-high heavy overhead windup clear right of helmet!
            (0.42, Vector((-14.0, -22.0, +36.0))),   # High whip
            (peak_u, Vector(( -8.0, -46.0, -26.0))), # Deep crushing downward cleave
            (0.64, Vector(( -6.0, -36.0, -40.0))),   # Low heavy arrest cleanly above floor
            (0.82, Vector((-10.0, -22.0, -38.0))),
            (1.00, Vector((-12.0, -16.0, -36.0))),
        ]
        plane_tilt_deg = 6.0
        plane_yaw_deg = 2.0
    else:
        hand_keys = [
            (0.00, Vector((-12.0, -18.0, -34.0))),
            (0.17, Vector((-26.0,  -2.0, +16.0))),
            (0.30, Vector((-24.0,  +6.0, +40.0))),   # High overhead windup clearly outside right ear (zero helmet graze!)
            (0.41, Vector((-14.0, -24.0, +36.0))),   # Straight over-the-top drop
            (peak_u, Vector(( -8.0, -48.0, -20.0))), # Crisp vertical forward chest cleave
            (0.62, Vector(( -6.0, -38.0, -36.0))),   # Clean arrest
            (0.80, Vector((-10.0, -24.0, -36.0))),
            (1.00, Vector((-12.0, -18.0, -34.0))),
        ]
        plane_tilt_deg = 4.0
        plane_yaw_deg = 0.0

    R_plane = Matrix.Rotation(math.radians(plane_yaw_deg), 3, "Z") @ Matrix.Rotation(math.radians(-plane_tilt_deg), 3, "Y")
    fwd_p = (R_plane @ Vector((0.0, -1.0, 0.0))).normalized()
    up_p = (R_plane @ Vector((0.0, 0.0, 1.0))).normalized()

    orig_poses: Dict[int, Dict[str, Quaternion]] = {}
    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        orig_poses[f] = {
            bn: arm.pose.bones[bn].rotation_quaternion.copy()
            for bn in ("RightArm", "RightForeArm", "RightHand")
        }

    for f in range(T_dst):
        u = f / max(1, T_dst - 1)
        w = smoothstep01(u / 0.14) * smoothstep01((1.0 - u) / 0.18)
        if w < 1e-4:
            continue

        scene.frame_set(f)
        bpy.context.view_layer.update()

        sh_w = rpb.bone_world_mat(arm, "RightArm").translation.copy()
        rel_off = _eval_smooth_keyframes(u, hand_keys)
        if rel_off.length > max_reach:
            rel_off = rel_off.normalized() * max_reach
        hand_goal = sh_w + rel_off

        # Elbow pole tracks cleanly outside-right (-X) and sweeps smoothly forward-up during overhead windup -> down-back at cleave!
        pole_wind = smoothstep01((u - 0.10) / 0.18) * smoothstep01((0.50 - u) / 0.16)
        elbow_pole = sh_w + Vector((-24.0 - 12.0 * pole_wind, -12.0 * pole_wind + 18.0 * (1.0 - pole_wind), -24.0 + 38.0 * pole_wind))
        _solve_clean_arm_ik(arm, "RightArm", "RightForeArm", "RightHand", hand_goal, elbow_pole)

        # Measure live forearm direction projected into strike plane so shaft follows forearm NATURALLY (+62 deg grip - wrist snap)!
        p_el_w = rpb.bone_world_mat(arm, "RightForeArm").translation
        p_wr_w = rpb.bone_world_mat(arm, "RightHand").translation
        fa_dir = (p_wr_w - p_el_w).normalized()
        fa_f = fa_dir.dot(fwd_p)
        fa_u = fa_dir.dot(up_p)
        fa_pitch = math.atan2(fa_u, fa_f)  # radians in strike plane: 0=fwd, +pi/2=up, -pi/2=down

        # Natural 28-deg grip puts Shaft (+Z) at +62 deg from forearm (+Hx).
        # Add subtle anatomical wrist cock (+12 deg @ windup) -> crisp ulnar snap (-18 deg @ impact/follow) so:
        #   - Wrist deviation NEVER exceeds +-18 deg!
        #   - At impact (fa_pitch ~ -42 deg), Shaft sits at (-42 + 62 - 18) = +2 deg DEAD HORIZONTAL FORWARD & Spike drives 99% STRAIGHT DOWN!
        cock = math.radians(10.0) * math.exp(-((u - 0.30) / 0.13) ** 2)
        snap = math.radians(-18.0) * math.exp(-((u - peak_u) / 0.16) ** 2) - math.radians(10.0) * smoothstep01((u - peak_u) / 0.18) * smoothstep01((0.82 - u) / 0.18)
        th = min(math.radians(118.0), fa_pitch + math.radians(62.0) + cock + snap)

        sh_dir = (fwd_p * math.cos(th) + up_p * math.sin(th)).normalized()
        sp_dir = (fwd_p * math.sin(th) - up_p * math.cos(th)).normalized()
        lat_dir = sh_dir.cross(sp_dir).normalized()  # exact right-handed Y = Z x X
        R_pick_w = Matrix((sp_dir, lat_dir, sh_dir)).transposed()
        R_rh_tgt_w = (R_pick_w @ R_grip_inv).normalized()

        # Align RightForeArm axial roll smoothly toward R_rh_tgt_w (capped at +-58 deg anatomical pronation!)
        rf_wm = rpb.bone_world_mat(arm, "RightForeArm")
        rf_axis = ((arm.matrix_world @ arm.pose.bones["RightForeArm"].tail) - (arm.matrix_world @ arm.pose.bones["RightForeArm"].head)).normalized()
        rh_wm_cur = rpb.bone_world_mat(arm, "RightHand")
        # Compare dorsal normal (+Z in RightHand bone rest -> world) perpendicular to forearm axis!
        ref_v = Vector((0.0, 0.0, 1.0))
        cur_p = (rh_wm_cur.to_3x3() @ ref_v)
        cur_p = cur_p - rf_axis * cur_p.dot(rf_axis)
        tgt_p = (R_rh_tgt_w @ ref_v)
        tgt_p = tgt_p - rf_axis * tgt_p.dot(rf_axis)
        if cur_p.length > 0.15 and tgt_p.length > 0.15:
            cur_p.normalize()
            tgt_p.normalize()
            roll_a = math.atan2((cur_p.cross(tgt_p)).dot(rf_axis), max(-1.0, min(1.0, cur_p.dot(tgt_p))))
            roll_clamped = max(math.radians(-62.0), min(math.radians(62.0), roll_a))
            q_roll = Quaternion(rf_axis, roll_clamped)
            rf_new = (q_roll.to_matrix() @ rf_wm.to_3x3()).to_4x4()
            rf_new.translation = rf_wm.translation.copy()
            rpb.set_bone_world_mat(arm, "RightForeArm", rf_new)
            # Clamp RightForeArm local axial twist to <=65 deg
            pb_rf = arm.pose.bones["RightForeArm"]
            pb_rf.rotation_quaternion = clamp_bone_axial_twist(pb_rf.rotation_quaternion, 65.0)

        rh_wm_after = rpb.bone_world_mat(arm, "RightHand")
        rh_new = R_rh_tgt_w.to_4x4()
        rh_new.translation = rh_wm_after.translation.copy()
        rpb.set_bone_world_mat(arm, "RightHand", rh_new)

        # Keep residual RightHand local angles strictly anatomical (<= 18 deg twist, <= 28 deg bend)
        pb_rh = arm.pose.bones["RightHand"]
        e_rh = pb_rh.rotation_quaternion.to_euler("YXZ")
        pb_rh.rotation_quaternion = Euler((
            max(math.radians(-26.0), min(math.radians(26.0), e_rh.x)),
            max(math.radians(-18.0), min(math.radians(18.0), e_rh.y)),
            max(math.radians(-28.0), min(math.radians(28.0), e_rh.z)),
        ), "YXZ").to_quaternion().normalized()

        if w < 0.999:
            for bn in ("RightArm", "RightForeArm", "RightHand"):
                pb = arm.pose.bones[bn]
                q0 = orig_poses[f][bn]
                q1 = pb.rotation_quaternion.copy()
                if q0.dot(q1) < 0.0:
                    q1 = -q1
                pb.rotation_quaternion = q0.slerp(q1, w).normalized()

        for bn in ("RightArm", "RightForeArm", "RightHand"):
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)


def solve_lantern_underhand_fling(arm, T_dst: int, fps: int, spec: Dict[str, Any]) -> None:
    """V7.1 Anatomical Underhand/Low-Sidearm Lantern Fling Solver (ZERO shoulder dislocation, ZERO arm pinch!):
    - Levels excessive lateral spine tilt so LeftShoulder never drops into a stepped cliff.
    - Drives BOTH clavicles with natural scapulohumeral rhythm (30% shoulder follow on LeftShoulder; calm level RightShoulder).
    - Drives LeftArm + LeftForeArm via zero-twist 2-bone IK along a natural downward-hanging pendulum sling arc
      (hand sweeps low beside left hip, never hyper-extended behind spine and NEVER raised overhead!), keeping
      LeftArm total rotation <= 50 deg and axial twist <= 28 deg (ZERO LBS shoulder candy-wrapper crush!).
    - Drives RightArm + RightForeArm via clean zero-twist 2-bone IK in a relaxed weighty low hammer counterbalance
      hanging naturally at the right hip (eliminating the 74-deg chicken-wing pinch!).
    """
    style = spec.get("lantern_throw_style")
    if not style:
        return
    scene = bpy.context.scene
    rel_u = float(spec.get("peak_dst_u", 0.483))

    def _arm_max_reach(side: str) -> float:
        p0 = arm.data.bones[f"{side}Arm"].head_local
        p1 = arm.data.bones[f"{side}ForeArm"].head_local
        p2 = arm.data.bones[f"{side}Hand"].head_local
        return ((p1 - p0).length + (p2 - p1).length) * 0.94

    l_max_reach = _arm_max_reach("Left")
    r_max_reach = _arm_max_reach("Right")

    # Step 1: Cohesive athletic torso coil (+left on backswing -> -right on forward whip) + damp excessive lateral spine slump!
    coil_deg = 24.0 if style == "low_sidearm_fling" else 20.0
    snap_deg = -16.0 if style == "low_sidearm_fling" else -12.0
    sp_rest = (arm.matrix_world @ arm.data.bones["Spine"].matrix_local).to_3x3().normalized()
    for f in range(T_dst):
        u = f / max(1, T_dst - 1)
        w_t = smoothstep01(u / 0.14) * smoothstep01((1.0 - u) / 0.18)
        scene.frame_set(f)
        bpy.context.view_layer.update()
        sp_wm = rpb.bone_world_mat(arm, "Spine")
        R_sp_delta = sp_wm.to_3x3().normalized() @ sp_rest.transposed()
        chest_fwd = R_sp_delta @ Vector((0.0, -1.0, 0.0))
        chest_left = R_sp_delta @ Vector((1.0, 0.0, 0.0))
        yaw = math.atan2(chest_fwd.x, -chest_fwd.y)
        # Lateral shoulder slump roll (+ = left shoulder dipped down)
        lat_roll = math.atan2(-chest_left.z, max(0.2, math.hypot(chest_left.x, chest_left.y)))
        want_yaw = math.radians(
            coil_deg * math.exp(-((u - 0.28) / 0.13) ** 2)
            + snap_deg * math.exp(-((u - rel_u) / 0.15) ** 2)
        )
        # Keep shoulders nearly level (+-4 deg max organic tilt); +rot around (0,-1,0) lifts +X (left shoulder) UP!
        want_roll = max(math.radians(-4.0), min(math.radians(4.0), lat_roll * 0.25))
        corr_yaw = -(yaw - want_yaw) * 0.80 * w_t
        corr_roll = +(lat_roll - want_roll) * 0.88
        q_corr = Quaternion(Vector((0.0, 0.0, 1.0)), corr_yaw / 3.0) @ Quaternion(Vector((0.0, -1.0, 0.0)), corr_roll / 3.0)
        for bn in ("Spine02", "Spine01", "Spine"):
            wm = rpb.bone_world_mat(arm, bn)
            new_m = (q_corr.to_matrix() @ wm.to_3x3()).to_4x4()
            new_m.translation = wm.translation.copy()
            rpb.set_bone_world_mat(arm, bn, new_m)
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Step 2: Natural anatomical shoulder-relative hand trajectories (+X Left, -Y Forward, +Z Up)
    # Torso coil (+20..24 deg) already carries the left shoulder back organically, so LeftArm stays comfortably
    # within anatomical extension (~35..48 deg, ZERO deltoid fold or shoulder step!).
    if style == "low_sidearm_fling":
        l_hand_keys = [
            (0.00,  Vector((+14.0, -32.0, -26.0))),  # Exact front-waist lantern carry hold
            (0.14,  Vector((+26.0,  -8.0, -36.0))),  # Smooth low sweep outward
            (0.29,  Vector((+28.0, +16.0, -37.0))),  # Anatomical low-sidearm backswing beside left hip (zero fold!)
            (0.40,  Vector((+26.0, -18.0, -36.0))),  # Low forward acceleration whip
            (rel_u, Vector(( +9.0, -54.0,  -6.0))),  # Crisp chest-height forward fling release!
            (0.63,  Vector(( +0.0, -44.0,  +6.0))),  # Clean forward follow-through (never overhead!)
            (0.83,  Vector((+15.0, -36.0, -18.0))),  # Smooth recovery
            (1.00,  Vector((+14.0, -32.0, -26.0))),  # Back to carry hold
        ]
    else:
        l_hand_keys = [
            (0.00,  Vector((+14.0, -32.0, -26.0))),  # Exact front-waist lantern carry hold
            (0.13,  Vector((+21.0,  -8.0, -39.0))),  # Natural pendulum drop past left hip
            (0.28,  Vector((+22.0, +17.0, -41.0))),  # Deep natural downward-back underhand windup (ZERO shoulder cliff!)
            (0.39,  Vector((+20.0, -14.0, -42.0))),  # Low pendulum whip trough accelerating forward
            (rel_u, Vector((+12.0, -54.0,  -2.0))),  # Violent forward-upward sling release at chest height!
            (0.62,  Vector(( +8.0, -46.0, +10.0))),  # Natural forward follow-through at shoulder-front height!
            (0.82,  Vector((+15.0, -36.0, -16.0))),  # Arm relaxes down
            (1.00,  Vector((+14.0, -32.0, -26.0))),  # Back to carry hold
        ]

    # Relaxed weighty right-hand rock-hammer counterbalance hanging cleanly outside right hip (ZERO chicken-wing, ZERO hip clip!)
    r_hand_keys = [
        (0.00,  Vector((-22.0, -12.0, -40.0))),  # Natural low right-side hammer carry
        (0.28,  Vector((-24.0, -18.0, -38.0))),  # Subtle forward counterbalance during left backswing
        (rel_u, Vector((-25.0,  +6.0, -40.0))),  # Subtle rear counterbalance as left arm whips forward!
        (0.66,  Vector((-24.0, +10.0, -41.0))),  # Recoil hold
        (1.00,  Vector((-22.0, -12.0, -40.0))),  # Back to low carry
    ]

    l_sh_rest = (arm.matrix_world @ arm.data.bones["LeftShoulder"].matrix_local).to_3x3().normalized()
    r_sh_rest = (arm.matrix_world @ arm.data.bones["RightShoulder"].matrix_local).to_3x3().normalized()

    for f in range(T_dst):
        u = f / max(1, T_dst - 1)
        scene.frame_set(f)
        bpy.context.view_layer.update()

        back_w = math.exp(-((u - 0.28) / 0.14) ** 2)
        fwd_w = math.exp(-((u - rel_u) / 0.14) ** 2) + 0.55 * smoothstep01((u - rel_u) / 0.14) * smoothstep01((0.78 - u) / 0.18)

        # --- Scapulohumeral Rhythm: Smooth clavicle tracking so shoulder cloth flows organically with BOTH arms! ---
        # LeftShoulder: gently retracts backward (-10 deg Z-yaw) on backswing, protracts (+10 deg) & lifts (+6 deg) on fling!
        sp_wm = rpb.bone_world_mat(arm, "Spine")
        R_sp_cur = sp_wm.to_3x3().normalized() @ sp_rest.transposed()
        l_clav_q = (
            Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-10.0 * back_w + 10.0 * fwd_w))
            @ Quaternion(Vector((0.0, -1.0, 0.0)), math.radians(-3.0 * back_w + 5.0 * fwd_w))
        )
        l_sh_wm = rpb.bone_world_mat(arm, "LeftShoulder")
        l_sh_new = (R_sp_cur @ l_clav_q.to_matrix() @ l_sh_rest).to_4x4()
        l_sh_new.translation = l_sh_wm.translation.copy()
        rpb.set_bone_world_mat(arm, "LeftShoulder", l_sh_new)

        # RightShoulder: calm natural counterbalance (+-5 deg, ZERO 40-deg wrench!)
        r_clav_q = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-5.0 * back_w + 6.0 * fwd_w))
        r_sh_wm = rpb.bone_world_mat(arm, "RightShoulder")
        r_sh_new = (R_sp_cur @ r_clav_q.to_matrix() @ r_sh_rest).to_4x4()
        r_sh_new.translation = r_sh_wm.translation.copy()
        rpb.set_bone_world_mat(arm, "RightShoulder", r_sh_new)

        # --- Left Arm (Lantern Sling) Zero-Twist Analytical 2-Bone IK ---
        l_sh_w = rpb.bone_world_mat(arm, "LeftArm").translation.copy()
        l_off = _eval_smooth_keyframes(u, l_hand_keys)
        if l_off.length > l_max_reach:
            l_off = l_off.normalized() * l_max_reach
        # Elbow pole hangs NATURALLY DOWN-OUTWARD-BACK (-Z dominant!) so humerus never twists/folds at deltoid!
        side_boost = 8.0 if style == "low_sidearm_fling" else 0.0
        l_pole = l_sh_w + Vector((+18.0 + side_boost, +22.0 + 10.0 * back_w, -38.0 + 6.0 * fwd_w))
        _solve_clean_arm_ik(arm, "LeftArm", "LeftForeArm", "LeftHand", l_sh_w + l_off, l_pole)

        # Hard-clamp LeftArm axial twist <= 28 deg so LBS shoulder deltoid stays 100% plump & smooth!
        pb_la = arm.pose.bones["LeftArm"]
        pb_la.rotation_mode = "QUATERNION"
        pb_la.rotation_quaternion = clamp_bone_axial_twist(pb_la.rotation_quaternion, 28.0)

        # Gentle anatomical LeftForeArm roll: neutral on carry/backswing -> natural underhand supination (+32 deg) at fling!
        sup_deg = (
            10.0
            - 10.0 * back_w
            + 28.0 * math.exp(-((u - rel_u) / 0.16) ** 2)
            + 18.0 * smoothstep01((u - rel_u) / 0.15) * smoothstep01((0.82 - u) / 0.18)
        )
        pb_lf = arm.pose.bones["LeftForeArm"]
        pb_lf.rotation_mode = "QUATERNION"
        pb_lf.rotation_quaternion = clamp_bone_axial_twist(
            pb_lf.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), math.radians(-sup_deg)),
            50.0,
        )

        flick_deg = (
            -12.0 * back_w
            + 18.0 * math.exp(-((u - rel_u) / 0.11) ** 2)
            + 8.0 * smoothstep01((u - rel_u) / 0.15) * smoothstep01((0.80 - u) / 0.18)
        )
        pb_lh = arm.pose.bones["LeftHand"]
        pb_lh.rotation_mode = "QUATERNION"
        pb_lh.rotation_quaternion = Euler((math.radians(flick_deg), 0.0, math.radians(-5.0 * back_w)), "XYZ").to_quaternion().normalized()

        # --- Right Arm (Relaxed Low Hammer Counterbalance) Zero-Twist Analytical 2-Bone IK ---
        r_sh_w = rpb.bone_world_mat(arm, "RightArm").translation.copy()
        r_off = _eval_smooth_keyframes(u, r_hand_keys)
        if r_off.length > r_max_reach:
            r_off = r_off.normalized() * r_max_reach
        r_pole = r_sh_w + Vector((-18.0, +24.0, -38.0))
        _solve_clean_arm_ik(arm, "RightArm", "RightForeArm", "RightHand", r_sh_w + r_off, r_pole)
        pb_ra = arm.pose.bones["RightArm"]
        pb_ra.rotation_mode = "QUATERNION"
        pb_ra.rotation_quaternion = clamp_bone_axial_twist(pb_ra.rotation_quaternion, 24.0)
        pb_rf = arm.pose.bones["RightForeArm"]
        pb_rf.rotation_mode = "QUATERNION"
        pb_rf.rotation_quaternion = clamp_bone_axial_twist(pb_rf.rotation_quaternion, 36.0)
        pb_rh = arm.pose.bones["RightHand"]
        pb_rh.rotation_mode = "QUATERNION"
        pb_rh.rotation_quaternion = Euler((math.radians(-6.0), 0.0, 0.0), "XYZ").to_quaternion().normalized()

        for bn in ("LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand", "RightShoulder", "RightArm", "RightForeArm", "RightHand"):
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)


def align_weapon_swing_and_audit(arm, T_dst: int, fps: int, spec: Dict[str, Any], grip_loc: Matrix) -> Dict[str, Any]:
    """Pass 2B: Align RightForeArm axial pronation + gentle RightHand ulnar snap so Pickaxe Spike / Hammer Face
    leads cleanly forward-downward along the strike plane (dot >= 0.85, zero sideways paddle slap, zero forearm clip!),
    and audit final anatomical wrist/forearm twist metrics across all frames."""
    scene = bpy.context.scene
    w_align = spec.get("weapon_align", None)  # "strike" | "carry" | None
    peak_u = float(spec.get("peak_dst_u", 0.567))
    is_lantern = "Lantern" in spec["clip_name"]
    tip_local = Vector((0.0, 0.0, 32.0)) if is_lantern else Vector((24.0, 0.0, 58.0))
    chisel_local = Vector((-24.0, 0.0, 58.0))

    # Sample current weapon trajectory
    tips = []
    spks = []
    f_axes = []
    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        rh_w = arm.matrix_world @ arm.pose.bones["RightHand"].matrix
        rf_pb = arm.pose.bones["RightForeArm"]
        f_axis = ((arm.matrix_world @ rf_pb.tail) - (arm.matrix_world @ rf_pb.head)).normalized()
        ww = rh_w @ grip_loc
        tips.append((ww @ tip_local).copy())
        spks.append(ww.to_3x3().col[0].normalized())
        f_axes.append(f_axis)

    if w_align == "strike" and not spec.get("pickaxe_cleave_style"):
        imp_f = max(4, min(T_dst - 4, int(round(peak_u * (T_dst - 1)))))
        # Measure actual downswing velocity vector over the strike window [imp-6 .. imp+2]
        v_sum = Vector((0.0, 0.0, 0.0))
        for k in range(max(1, imp_f - 6), min(T_dst - 1, imp_f + 3)):
            v_sum += (tips[k] - tips[k - 1])
        # Canonical overhead forward-downward chop plane in Blender (-Y forward, -Z down)
        v_canon = Vector((0.0, -0.58, -0.81)).normalized()
        if v_sum.length > 5.0 and (-v_sum.y > -0.25 or -v_sum.z > 0.25):
            v_strike = (v_sum.normalized() * 0.68 + v_canon * 0.32).normalized()
        else:
            v_strike = v_canon

        # Compute smooth axial roll delta around RightForeArm bone axis to bring spike into strike plane!
        raw_d = np.zeros(T_dst, dtype=np.float64)
        for f in range(T_dst):
            fa = f_axes[f]
            sp = spks[f] - fa * spks[f].dot(fa)
            vp = v_strike - fa * v_strike.dot(fa)
            if sp.length > 0.15 and vp.length > 0.15:
                sp.normalize()
                vp.normalize()
                raw_d[f] = math.atan2((sp.cross(vp)).dot(fa), max(-1.0, min(1.0, sp.dot(vp))))
        raw_d = np.unwrap(raw_d)
        # Re-center around [-pi, pi] at impact frame so we always take shortest anatomical pronation!
        ref_shift = round(raw_d[imp_f] / (2.0 * math.pi)) * 2.0 * math.pi
        raw_d -= ref_shift
        # Smooth delta over 11 frames so pronation transitions organically
        k11 = np.array([1, 2, 4, 6, 8, 10, 8, 6, 4, 2, 1], dtype=np.float64)
        k11 /= k11.sum()
        if T_dst >= 11:
            raw_d = np.convolve(np.pad(raw_d, (5, 5), mode="edge"), k11, mode="valid")

        for f in range(T_dst):
            u = f / max(1, T_dst - 1)
            env = smoothstep01((u - 0.10) / 0.22) * smoothstep01((0.94 - u) / 0.20)
            da = max(math.radians(-78.0), min(math.radians(78.0), float(raw_d[f]))) * env
            if abs(da) < 1e-4 and env < 1e-4:
                continue
            scene.frame_set(f)
            bpy.context.view_layer.update()
            pb_ra = arm.pose.bones["RightArm"]
            pb_rf = arm.pose.bones["RightForeArm"]
            pb_rh = arm.pose.bones["RightHand"]
            pb_ra.rotation_mode = "QUATERNION"
            pb_rf.rotation_mode = "QUATERNION"
            pb_rh.rotation_mode = "QUATERNION"
            # Anatomically distribute axial strike-plane alignment across Humerus (45%) + ForeArm (45%) + Wrist (10%)!
            pb_ra.rotation_quaternion = clamp_bone_axial_twist(pb_ra.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), da * 0.45), 72.0)
            pb_rf.rotation_quaternion = clamp_bone_axial_twist(pb_rf.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), da * 0.45), 72.0)

            # Subtle radial windup cock (+8 deg @ u~0.35) -> crisp ulnar snap-down (-10 deg @ impact!) around dorsal +Z!
            cock = 8.0 * math.exp(-((u - (peak_u - 0.20)) / 0.12) ** 2)
            snap = -10.0 * math.exp(-((u - peak_u) / 0.11) ** 2)
            q_rh_new = pb_rh.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), da * 0.10) @ Quaternion((0.0, 0.0, 1.0), math.radians((cock + snap) * env))
            pb_rh.rotation_quaternion = clamp_bone_axial_twist(q_rh_new, 16.0)
            pb_ra.keyframe_insert(data_path="rotation_quaternion", frame=f)
            pb_rf.keyframe_insert(data_path="rotation_quaternion", frame=f)
            pb_rh.keyframe_insert(data_path="rotation_quaternion", frame=f)

    elif w_align == "carry":
        # Ensure carried pickaxe/hammer spike faces cleanly DOWN-FORWARD (-Z, -Y) rather than upside-down (+Z) or backward!
        mean_down_fwd = float(np.mean([-s.y * 0.45 - s.z * 0.85 for s in spks]))
        if mean_down_fwd < 0.35:
            v_carry = Vector((0.0, -0.45, -0.89)).normalized()
            ds = []
            for f in range(T_dst):
                fa = f_axes[f]
                sp = spks[f] - fa * spks[f].dot(fa)
                vp = v_carry - fa * v_carry.dot(fa)
                if sp.length > 0.15 and vp.length > 0.15:
                    sp.normalize(); vp.normalize()
                    ds.append(math.atan2((sp.cross(vp)).dot(fa), max(-1.0, min(1.0, sp.dot(vp)))))
            if ds:
                ds_u = np.unwrap(np.array(ds, dtype=np.float64))
                med = float(np.median(ds_u))
                med = (med + math.pi) % (2.0 * math.pi) - math.pi
                bias = max(math.radians(-145.0), min(math.radians(145.0), med * 0.90))
                for f in range(T_dst):
                    scene.frame_set(f)
                    pb_ra = arm.pose.bones["RightArm"]
                    pb_rf = arm.pose.bones["RightForeArm"]
                    pb_ra.rotation_mode = "QUATERNION"
                    pb_rf.rotation_mode = "QUATERNION"
                    pb_ra.rotation_quaternion = clamp_bone_axial_twist(pb_ra.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), bias * 0.48), 76.0)
                    pb_rf.rotation_quaternion = clamp_bone_axial_twist(pb_rf.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), bias * 0.52), 76.0)
                    pb_ra.keyframe_insert(data_path="rotation_quaternion", frame=f)
                    pb_rf.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Final hard audit pass across ALL frames!
    def seg_dist(p: Vector, a: Vector, b: Vector) -> float:
        ab = b - a
        l2 = ab.length_squared
        if l2 < 1e-8:
            return (p - a).length
        t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
        return (p - (a + ab * t)).length

    max_rw = [0.0, 0.0, 0.0]
    max_lw = [0.0, 0.0, 0.0]
    max_rf_tw = 0.0
    max_lf_tw = 0.0
    min_chisel = 999.0
    f_tips = []
    f_spks = []
    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        for bn, acc in (("RightHand", max_rw), ("LeftHand", max_lw)):
            q = arm.pose.bones[bn].rotation_quaternion
            e = q.to_euler("YXZ")
            for k in range(3):
                acc[k] = max(acc[k], abs(math.degrees(e[k])))
        for bn, is_r in (("RightForeArm", True), ("LeftForeArm", False)):
            q = arm.pose.bones[bn].rotation_quaternion
            qt = Quaternion((q.w, 0.0, q.y, 0.0))
            tw = abs(math.degrees(qt.normalized().angle)) if qt.magnitude > 1e-6 else 0.0
            if tw > 180.0:
                tw = 360.0 - tw
            if is_r:
                max_rf_tw = max(max_rf_tw, tw)
            else:
                max_lf_tw = max(max_lf_tw, tw)
        rh_w = arm.matrix_world @ arm.pose.bones["RightHand"].matrix
        ww = rh_w @ grip_loc
        f_tips.append((ww @ tip_local).copy())
        f_spks.append(ww.to_3x3().col[0].normalized())
        if not is_lantern and spec.get("right_grip") == "pickaxe":
            rf_a = arm.matrix_world @ arm.pose.bones["RightForeArm"].head
            rf_b = arm.matrix_world @ arm.pose.bones["RightForeArm"].tail
            min_chisel = min(min_chisel, seg_dist(ww @ chisel_local, rf_a, rf_b))

    audit = {
        "rw_max_yxz_deg": [round(x, 1) for x in max_rw],
        "lw_max_yxz_deg": [round(x, 1) for x in max_lw],
        "rf_twist_deg": round(max_rf_tw, 1),
        "lf_twist_deg": round(max_lf_tw, 1),
        "chisel_forearm_min_cm": round(min_chisel, 1) if min_chisel < 500.0 else None,
    }
    if w_align == "strike":
        # Measure strike velocity right in the impact window [peak_u - 0.10 .. peak_u + 0.08] (avoiding windup peak!)
        spds = [0.0] + [(f_tips[i] - f_tips[i - 1]).length * fps for i in range(1, T_dst)]
        lo = max(2, int(round((peak_u - 0.10) * (T_dst - 1))))
        hi = min(T_dst - 2, int(round((peak_u + 0.08) * (T_dst - 1))))
        pk = max(range(lo, hi + 1), key=lambda i: spds[i])
        vel = (f_tips[min(T_dst - 1, pk + 1)] - f_tips[max(0, pk - 1)]).normalized()
        sd = f_spks[pk]
        audit["strike_peak_s"] = round(pk / float(fps), 3)
        audit["strike_vel_fdr"] = [round(-vel.y, 2), round(-vel.z, 2), round(-vel.x, 2)]
        audit["strike_spike_fdr"] = [round(-sd.y, 2), round(-sd.z, 2), round(-sd.x, 2)]
        audit["strike_dot_vel_spike"] = round(float(vel.dot(sd)), 2)
    return audit


SMPLH_MIRROR_IDX = {
    0: 0, 1: 2, 2: 1, 3: 3, 4: 5, 5: 4, 6: 6,
    7: 8, 8: 7, 9: 9, 10: 11, 11: 10, 12: 12,
    13: 14, 14: 13, 15: 15, 16: 17, 17: 16,
    18: 19, 19: 18, 20: 21, 21: 20,
}


def mirror_smplh_global_b(R_global_b: np.ndarray, trans_b: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Lossless sagittal X-mirror in Blender Z-up space (+X left <-> -X right, preserves det=+1)."""
    M = np.diag([-1.0, 1.0, 1.0])
    R_mir = np.zeros_like(R_global_b)
    for dst_j in range(22):
        src_j = SMPLH_MIRROR_IDX[dst_j]
        R_mir[:, dst_j] = np.einsum("ij,tjk,kl->til", M, R_global_b[:, src_j], M)
    tr_mir = trans_b.copy()
    tr_mir[:, 0] *= -1.0
    return R_mir, tr_mir


def detect_wrist_peak_u(R_global_b: np.ndarray, trans_b: np.ndarray, side: str, mode: str) -> float:
    """Estimate normalized [0..1] timing of impact (downward smash) or forward throw release from SMPL-H kinematics."""
    # SMPL-H approx bone offsets in Blender Z-up meters: (x, -z, y) of SMPLH_DEFAULT_OFFSETS
    # Fast FK for target hand wrist height & forward (-Y) position:
    T = R_global_b.shape[0]
    if T < 6:
        return 0.50
    C0 = rpb.smplh_to_blender_basis(0.0)
    # Approximate joint offsets (meters in SMPL-H Y-up)
    offs_s = np.array([
        [0.0, 0.0, 0.0], [0.065, -0.09, -0.01], [-0.065, -0.09, -0.01], [0.0, 0.11, -0.025],
        [0.03, -0.38, -0.01], [-0.03, -0.38, -0.01], [0.0, 0.135, 0.005],
        [-0.015, -0.40, -0.04], [0.015, -0.40, -0.04], [0.0, 0.055, 0.025],
        [0.025, -0.055, 0.125], [-0.025, -0.055, 0.125], [0.0, 0.215, -0.04],
        [0.08, 0.12, -0.035], [-0.08, 0.12, -0.035], [0.0, 0.095, 0.045],
        [0.095, 0.03, -0.015], [-0.095, 0.03, -0.015], [0.255, -0.015, -0.025],
        [-0.255, -0.015, -0.025], [0.255, 0.005, 0.005], [-0.255, 0.005, 0.005],
    ], dtype=np.float64)
    offs_b = offs_s @ C0.T
    P = np.zeros((T, 22, 3), dtype=np.float64)
    P[:, 0] = trans_b
    for j in range(1, 22):
        p = rpb.SMPLH_PARENTS[j]
        P[:, j] = P[:, p] + np.einsum("tij,j->ti", R_global_b[:, p], offs_b[j])
    w_idx = 20 if side == "L" else 21
    wpos = P[:, w_idx]  # (T, 3) in Blender Z-up, -Y forward!
    i_lo = max(2, int(T * 0.22))
    i_hi = min(T - 3, int(T * 0.80))
    if mode == "smash":
        # True crushing impact frame: locate peak downward velocity right after apex, then advance to the actual
        # forward-downward impact strike trough (chest/waist cleave) rather than stopping mid-air at shoulder height!
        apex = int(np.argmax(wpos[i_lo:i_hi, 2])) + i_lo
        sub_lo = min(T - 3, apex + 1)
        sub_hi = min(T - 2, max(sub_lo + 2, int(T * 0.85)))
        dz = np.diff(wpos[:, 2])
        v_peak = int(np.argmin(dz[sub_lo:sub_hi])) + sub_lo
        # Find lowest hand height within [v_peak .. v_peak + 8] (true strike bottom / impact cleave!)
        tr_hi = min(T - 2, v_peak + 8)
        best = int(np.argmin(wpos[v_peak : tr_hi + 1, 2])) + v_peak
        best = min(T - 2, max(v_peak + 2, best))
    elif mode == "overhead_throw":
        # Overhead forward hurl release = frame right after highest hand apex where forward velocity (-dy) peaks HIGH!
        apex = int(np.argmax(wpos[i_lo:i_hi, 2])) + i_lo
        sub_lo = min(T - 3, max(i_lo, apex))
        sub_hi = min(T - 2, max(sub_lo + 2, apex + max(6, int(T * 0.16))))
        vy = -np.diff(wpos[:, 1])  # positive = accelerating straight forward (-Y)!
        best = int(np.argmax(vy[sub_lo:sub_hi])) + sub_lo + 1
        best = min(T - 2, best)
    else:
        # Throw release = peak forward (-Y) speed!
        vy = -np.diff(wpos[:, 1])  # positive = moving forward (-Y)!
        best = int(np.argmax(vy[i_lo:i_hi])) + i_lo + 1
    return float(max(0.25, min(0.78, best / max(1, T - 1))))


def warp_samples_duration(
    Q: np.ndarray,
    trans: np.ndarray,
    target_frames: int,
    peak_src_u: Optional[float] = None,
    peak_dst_u: Optional[float] = None,
    attack_ease: bool = False,
) -> Tuple[np.ndarray, np.ndarray]:
    """Resample (T, J, 4) and (T, 3) cleanly to target_frames with optional piecewise-smooth impact-peak alignment."""
    T = Q.shape[0]
    out_Q = np.zeros((target_frames, Q.shape[1], 4), dtype=np.float64)
    out_tr = np.zeros((target_frames, 3), dtype=np.float64)
    p_in = 1.18 if attack_ease else 1.08
    p_out = 1.22 if attack_ease else 1.08
    for k in range(target_frames):
        u = k / max(1, target_frames - 1)
        if peak_src_u is not None and peak_dst_u is not None and 0.05 < peak_src_u < 0.95 and 0.05 < peak_dst_u < 0.95:
            # Smooth C1 remap mapping peak_dst_u -> peak_src_u (heavier tension windup -> snappy strike -> weighted follow-through!)
            if u <= peak_dst_u:
                t = u / peak_dst_u
                u_s = peak_src_u * (t ** p_in)
            else:
                t = (u - peak_dst_u) / (1.0 - peak_dst_u)
                u_s = peak_src_u + (1.0 - peak_src_u) * (1.0 - (1.0 - t) ** p_out)
        else:
            u_s = u
        tau = max(0.0, min(T - 1.0, u_s * (T - 1)))
        i0 = int(math.floor(tau))
        i1 = min(T - 1, i0 + 1)
        frac = tau - i0
        out_Q[k] = rpb.slerp_pair(Q[i0], Q[i1], frac)
        out_tr[k] = trans[i0] * (1.0 - frac) + trans[i1] * frac
    return rpb.quat_hemisphere_align(out_Q), out_tr


def detect_contact_runs_cm(foot_pos_cm: np.ndarray, fps: float, height_tol_cm: float = 5.5, vel_tol_cm_s: float = 28.0) -> np.ndarray:
    T = foot_pos_cm.shape[0]
    if T < 4:
        return np.zeros(T, dtype=bool)
    min_z = float(np.min(foot_pos_cm[:, 2]))
    dt = 1.0 / max(fps, 1.0)
    vel = np.zeros(T, dtype=np.float64)
    vel[1:] = np.linalg.norm(np.diff(foot_pos_cm[:, :2], axis=0), axis=-1) / dt
    vel[0] = vel[1]
    contact = (foot_pos_cm[:, 2] <= min_z + height_tol_cm) & (vel <= vel_tol_cm_s)
    out = contact.copy()
    min_len = max(3, int(round(fps * 0.06)))
    i = 0
    while i < T:
        if not out[i]:
            i += 1
            continue
        j = i
        while j < T and out[j]:
            j += 1
        if (j - i) < min_len:
            out[i:j] = False
        i = j
    return out


def measure_foot_slide_cm(foot_pos_cm: np.ndarray, fps: float) -> float:
    if foot_pos_cm.shape[0] < 2:
        return 0.0
    dt = 1.0 / max(fps, 1.0)
    min_z = float(np.min(foot_pos_cm[:, 2]))
    in_c = (foot_pos_cm[:-1, 2] <= min_z + 6.0) & (foot_pos_cm[1:, 2] <= min_z + 6.0)
    if not np.any(in_c):
        return 0.0
    vel = np.linalg.norm(np.diff(foot_pos_cm[:, :2], axis=0), axis=-1) / dt
    return float(np.mean(vel[in_c]))


def find_full_gait_cycle(R_global_b: np.ndarray, trans_b: np.ndarray) -> Tuple[int, int]:
    """Find longest exact integer stride cycle [i0, i1] where (L_Ankle_fwd - R_Ankle_fwd) crosses zero
    in the same direction so looping walk clips have identical start/end leg phase (zero pop!)."""
    T = R_global_b.shape[0]
    if T < 30:
        return 0, T - 1
    C0 = rpb.smplh_to_blender_basis(0.0)
    offs_s = np.array([
        [0.0, 0.0, 0.0], [0.065, -0.09, -0.01], [-0.065, -0.09, -0.01], [0.0, 0.11, -0.025],
        [0.03, -0.38, -0.01], [-0.03, -0.38, -0.01], [0.0, 0.135, 0.005],
        [-0.015, -0.40, -0.04], [0.015, -0.40, -0.04], [0.0, 0.055, 0.025],
        [0.025, -0.055, 0.125], [-0.025, -0.055, 0.125], [0.0, 0.215, -0.04],
        [0.08, 0.12, -0.035], [-0.08, 0.12, -0.035], [0.0, 0.095, 0.045],
        [0.095, 0.03, -0.015], [-0.095, 0.03, -0.015], [0.255, -0.015, -0.025],
        [-0.255, -0.015, -0.025], [0.255, 0.005, 0.005], [-0.255, 0.005, 0.005],
    ], dtype=np.float64)
    offs_b = offs_s @ C0.T
    P = np.zeros((T, 22, 3), dtype=np.float64)
    P[:, 0] = trans_b
    for j in range(1, 22):
        p = rpb.SMPLH_PARENTS[j]
        P[:, j] = P[:, p] + np.einsum("tij,j->ti", R_global_b[:, p], offs_b[j])
    diff_lr = (-P[:, 7, 1]) - (-P[:, 8, 1])  # +Y_fwd = -Y in Blender
    z_up = [i for i in range(2, T - 2) if diff_lr[i - 1] <= 0.0 < diff_lr[i]]
    z_dn = [i for i in range(2, T - 2) if diff_lr[i - 1] >= 0.0 > diff_lr[i]]
    best = (0, T - 1)
    best_span = 0
    for arr in (z_up, z_dn):
        if len(arr) >= 2:
            span = arr[-1] - arr[0]
            if span >= 24 and span > best_span:
                best_span = span
                best = (arr[0], arr[-1])
    return best


def retarget_clip(spec: Dict[str, Any]) -> Dict[str, Any]:
    clip_name = spec["clip_name"]
    npz_path = Path(spec["npz_path"])
    out_fbx = Path(spec["output_fbx"])
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    fps = int(spec.get("fps", 60))
    is_loop = bool(spec.get("loop", False))
    root_mode = spec.get("root_mode", "in_place")
    foot_lock = bool(spec.get("foot_lock", True))
    if root_mode == "walk_in_place":
        foot_lock = False  # NEVER foot-lock moving in-place walks (freezes stance foot -> +140 cm/s ice skating!)
    ground_feet = bool(spec.get("ground_feet", True))
    right_style = spec.get("right_grip", "pickaxe")
    left_style = spec.get("left_grip", "claw")
    left_arm_lantern_hold = bool(spec.get("left_arm_lantern_hold", False))
    left_arm_slam_lantern = bool(spec.get("left_arm_slam_lantern", False))
    right_arm_hammer_guard = bool(spec.get("right_arm_hammer_guard", False))
    stance_plant = bool(spec.get("stance_plant", False))
    throw_arc_polish = bool(spec.get("throw_arc_polish", False))
    attack_ease = bool(spec.get("attack_ease", False))
    throw_release_s = spec.get("throw_release_s", None)
    target_dur_s = spec.get("target_duration_s", None)
    walk_target_speed = spec.get("walk_target_speed_cm_s", None)
    peak_src_u = spec.get("peak_src_u", None)
    peak_dst_u = spec.get("peak_dst_u", None)
    auto_peak = spec.get("auto_peak", None)  # e.g. {"side": "R", "mode": "smash"} or {"side": "L", "mode": "overhead_throw"}
    mirror_x = bool(spec.get("mirror_x", False))
    yaw_offset = float(spec.get("yaw_offset_deg", 0.0))

    raw = np.load(str(npz_path), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    # Auto-align travel heading for walk_in_place (straight forward -Y) OR death_momentum (straight backward +Y)!
    travel_yaw_removed = 0.0
    if root_mode == "walk_in_place" and len(trans) >= 12:
        tb0 = trans @ rpb.smplh_to_blender_basis(0.0).T
        dxy0 = tb0[-4, :2] - tb0[3, :2]
        if float(np.linalg.norm(dxy0)) > 0.15:
            travel_yaw_removed = math.degrees(math.atan2(float(dxy0[0]), float(-dxy0[1])))
    elif root_mode == "death_momentum" and len(trans) >= 12:
        tb0 = trans @ rpb.smplh_to_blender_basis(0.0).T
        dxy0 = tb0[-1, :2] - tb0[0, :2]
        if float(np.linalg.norm(dxy0)) > 0.25:
            # Blender +Y is straight backward (-Forward); align fall direction directly along +Y!
            travel_yaw_removed = math.degrees(math.atan2(float(-dxy0[0]), float(dxy0[1])))

    C = rpb.smplh_to_blender_basis(yaw_offset - travel_yaw_removed)
    R_local = rpb.axis_angle_to_rotmat(poses_body)
    # V4 Full Upper-Body Sanitization (spine/neck/head limits, collar damping, humerus twist, elbow/wrist swing-twist!)
    R_local = sanitize_smplh_arm_joints(
        R_local,
        right_weapon=(right_style in ("pickaxe", "hammer")),
        left_lantern=(left_style == "lantern" or throw_release_s is not None),
        left_arm_lantern_hold=left_arm_lantern_hold,
        left_arm_slam_lantern=left_arm_slam_lantern,
        right_arm_hammer_guard=right_arm_hammer_guard,
        throw_wide_arc=throw_arc_polish,
        mirror_x=mirror_x,
    )
    R_global_smpl = np.zeros_like(R_local)
    for j in range(22):
        p = rpb.SMPLH_PARENTS[j]
        R_global_smpl[:, j] = R_local[:, j] if p < 0 else (R_global_smpl[:, p] @ R_local[:, j])

    R_global_b = np.einsum("ij,tnjk,lk->tnil", C, R_global_smpl, C)
    trans_b = trans @ C.T
    if mirror_x:
        R_global_b, trans_b = mirror_smplh_global_b(R_global_b, trans_b)

    # Walk-in-place exact gait-cycle trim, linear XY velocity detrend (ZERO 105cm drift/snap!), & uniform speed calibration!
    walk_meta: Dict[str, Any] = {}
    if root_mode == "walk_in_place":
        c0, c1 = find_full_gait_cycle(R_global_b, trans_b)
        R_global_b = R_global_b[c0 : c1 + 1]
        trans_b = trans_b[c0 : c1 + 1].copy()
        # Exact V3 rig scale ratio: (Hips Z 95.5 - Ankle Z 13.5) / 0.885 = 92.655 cm/m
        sr_est = 92.655
        fwd_dist_cm = max(15.0, float((-trans_b[-1, 1]) - (-trans_b[0, 1])) * sr_est)
        raw_dur = max(0.2, (len(trans_b) - 1) / src_fps)
        raw_spd = fwd_dist_cm / raw_dur
        if walk_target_speed is not None and float(walk_target_speed) > 10.0:
            target_dur_s = fwd_dist_cm / float(walk_target_speed)
            final_spd = float(walk_target_speed)
        else:
            final_spd = raw_spd
        # Detrend linear XY travel so Hips stays centered on capsule with ONLY natural +-2.5cm hip sway!
        ramp = np.linspace(0.0, 1.0, len(trans_b), dtype=np.float64)[:, None] * (trans_b[-1, :2] - trans_b[0, :2])[None, :]
        det = trans_b[:, :2] - ramp
        trans_b[:, :2] = det - np.mean(det, axis=0, keepdims=True)
        walk_meta = {
            "travel_yaw_removed_deg": round(travel_yaw_removed, 2),
            "cycle_src_frames": [int(c0), int(c1)],
            "stride_dist_cm": round(fwd_dist_cm, 1),
            "raw_spd_cm_s": round(raw_spd, 1),
            "final_spd_cm_s": round(final_spd, 1),
        }

    if auto_peak and peak_src_u is None:
        peak_src_u = detect_wrist_peak_u(R_global_b, trans_b, auto_peak["side"], auto_peak["mode"])

    Q_global_b = rpb.quat_hemisphere_align(rpb.rotmat_to_quat_wxyz(R_global_b))

    Q_60, trans_60 = rpb.resample_motion(Q_global_b, trans_b, src_fps, float(fps))
    if target_dur_s is not None:
        tgt_f = max(12, int(round(float(target_dur_s) * fps)) + 1)
        Q_60, trans_60 = warp_samples_duration(Q_60, trans_60, tgt_f, peak_src_u, peak_dst_u, attack_ease=attack_ease)

    # Smooth jitter cleanly
    Q_60 = rpb.smooth_quaternions(Q_60, 7)
    trans_60 = rpb.smooth_array_1d(trans_60, 7)

    # Throw follow-through polish: hold left throwing arm high/forward through release instead of plunging to knee like a hammer chop!
    # Keep LeftHand (20) rotation rigidly tied to LeftForeArm (18)'s local offset so wrist NEVER over-bends during slerp!
    if throw_arc_polish and peak_dst_u is not None:
        f_rel = max(4, min(Q_60.shape[0] - 8, int(round(float(peak_dst_u) * (Q_60.shape[0] - 1)))))
        T_q = Q_60.shape[0]
        # Capture original local wrist rotation relative to forearm for every frame before modifying forearm!
        R_pre = rpb.quat_to_rotmat(Q_60)
        R_lw_local = np.einsum("tji,tjk->tik", R_pre[:, 18], R_pre[:, 20])  # R_forearm^T @ R_wrist
        q_rel_arm = Q_60[f_rel].copy()
        q_end_arm = Q_60[-1].copy()
        for f in range(f_rel + 1, T_q):
            dt_rel = (f - f_rel) / max(1.0, float(T_q - 1 - f_rel))
            if dt_rel < 0.42:
                w_hold = 0.58 * math.sin(math.pi * (dt_rel / 0.42))
                for j_arm in (13, 16, 18):
                    Q_60[f, j_arm] = rpb.slerp_pair(Q_60[f, j_arm], q_rel_arm[j_arm], w_hold)
            else:
                w_rec = smoothstep01((dt_rel - 0.42) / 0.58)
                for j_arm in (13, 16, 18):
                    Q_60[f, j_arm] = rpb.slerp_pair(Q_60[f, j_arm], q_end_arm[j_arm], 0.35 * w_rec)
        # Recompute global LeftHand (20) cleanly from modified LeftForeArm (18) * preserved anatomical local wrist!
        R_post_fa = rpb.quat_to_rotmat(Q_60[:, 18])
        R_post_lw = np.einsum("tij,tjk->tik", R_post_fa, R_lw_local)
        Q_60[:, 20] = rpb.quat_hemisphere_align(rpb.rotmat_to_quat_wxyz(R_post_lw))
        Q_60 = rpb.smooth_quaternions(Q_60, 5)

    # Subtle second-order spring inertia on Spine2/Spine3/Neck/Head ONLY (NEVER global wrists -> prevents swing wrist lag!)
    for j_idx, freq, zeta in (
        (6, 5.2, 0.80),
        (9, 4.8, 0.78),
        (12, 4.2, 0.74),
        (15, 3.8, 0.72),
    ):
        Q_60[:, j_idx, :] = rpb.apply_second_order_spring(Q_60[:, j_idx, :], float(fps), freq, zeta)

    if is_loop:
        Q_60, trans_60 = rpb.close_seamless_loop(Q_60, trans_60, int(spec.get("loop_blend_frames", 16)))

    T_dst = Q_60.shape[0]
    R_60 = rpb.quat_to_rotmat(Q_60)

    # Open MinerZombie_Master_V2.blend (55 bones, cm scale!)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["Armature"]
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm.animation_data.action = act
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for mod in getattr(obj, "modifiers", []):
                if getattr(mod, "show_viewport", False):
                    mod.show_viewport = False
                    disabled_mods.append(mod)

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    bone_map = rpb.resolve_bone_map(arm, None)
    # CRITICAL V3 FIX: Meshy SK_MinerZombie_Base spine naming is inverted bottom->top!
    # Hierarchy: Hips (Z=95.5) -> Spine02 (Z=106.5) -> Spine01 (Z=120.5) -> Spine (Z=134.0) -> neck -> Head!
    bone_map["Spine1"] = "Spine02"
    bone_map["Spine2"] = "Spine01"
    bone_map["Spine3"] = "Spine"
    # Hard assertion: every mapped bone's parent MUST appear earlier in ordered_smpl!
    _seen_rig = set()
    _mapped_rig_set = set(bone_map.values())
    for _idx in range(22):
        _sn = rpb.SMPLH_BODY_NAMES[_idx]
        if _sn not in bone_map:
            continue
        _rn = bone_map[_sn]
        _pb_par = arm.data.bones[_rn].parent
        if _pb_par is not None and _pb_par.name in _mapped_rig_set and _pb_par.name not in _seen_rig:
            raise RuntimeError(f"Retarget hierarchy inversion! {_rn} processed before parent {_pb_par.name}!")
        _seen_rig.add(_rn)
    a2t = compute_a_to_t_rest_corrections(arm, bone_map)

    rest_world_rot: Dict[str, Matrix] = {}
    rest_world_pos: Dict[str, Vector] = {}
    for smpl_name, rig_name in bone_map.items():
        wm = rpb.bone_world_mat(arm, rig_name)
        rest_world_rot[rig_name] = wm.to_3x3().normalized()
        rest_world_pos[rig_name] = wm.translation.copy()

    rig_pelvis_z = rest_world_pos[bone_map["Pelvis"]].z
    rig_foot_z = min(rest_world_pos[bone_map["L_Ankle"]].z, rest_world_pos[bone_map["R_Ankle"]].z)
    scale_ratio = max(50.0, rig_pelvis_z - rig_foot_z) / 0.885  # maps meters -> cm cleanly!

    # Compute relative root displacement in cm
    if root_mode == "walk_in_place":
        # trans_60[:, :2] is already linearly detrended & centered -> pure natural +-3.5cm gait sway, ZERO drift!
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, :2] = np.clip(trans_60[:, :2] * scale_ratio, -4.5, 4.5)
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    elif root_mode == "death_momentum":
        # V7 Natural Inertial Backward Fall: preserve smooth unclipped backward travel (~115..140 cm along +Y backward)
        # so pre-ragdoll animation visibly staggers backward AND carries live 150..210 cm/s momentum into Chaos ragdoll!
        xy_scale = float(spec.get("death_xy_scale", 0.56))
        lat_scale = float(spec.get("death_lat_scale", 0.38))
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, 0] = (trans_60[:, 0] - trans_60[0, 0]) * scale_ratio * lat_scale
        rel_trans[:, 1] = (trans_60[:, 1] - trans_60[0, 1]) * scale_ratio * xy_scale
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    elif root_mode == "death_in_place":
        # Compress excessive 200..330 cm horizontal slide into tight 36 cm collapse so corpse NEVER slides into slopes/walls!
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, :2] = np.clip((trans_60[:, :2] - trans_60[0:1, :2]) * scale_ratio * 0.18, -36.0, 36.0)
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    elif stance_plant:
        # Stationary planted combat: subtle athletic weight transfer (<=7.5cm) so feet stay 100% glued with ZERO moonwalk!
        mean_xy = np.mean(trans_60[:, :2], axis=0, keepdims=True)
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, 0] = np.clip((trans_60[:, 0] - mean_xy[:, 0]) * scale_ratio * 0.14, -6.5, 6.5)
        rel_trans[:, 1] = np.clip((trans_60[:, 1] - mean_xy[:, 1]) * scale_ratio * 0.16, -8.5, 8.5)
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    elif root_mode == "in_place":
        mean_xy = np.mean(trans_60[:, :2], axis=0, keepdims=True)
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, :2] = np.clip((trans_60[:, :2] - mean_xy) * scale_ratio * 0.30, -18.0, 18.0)
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    else:
        rel_trans = (trans_60 - trans_60[0:1, :]) * scale_ratio

    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = T_dst - 1

    ordered_smpl = [(idx, rpb.SMPLH_BODY_NAMES[idx]) for idx in range(22) if rpb.SMPLH_BODY_NAMES[idx] in bone_map]
    pelvis_name = bone_map["Pelvis"]
    l_foot_name = bone_map["L_Ankle"]
    r_foot_name = bone_map["R_Ankle"]
    raw_l_foot = np.zeros((T_dst, 3), dtype=np.float64)
    raw_r_foot = np.zeros((T_dst, 3), dtype=np.float64)

    for f in range(T_dst):
        scene.frame_set(f)
        # Lock MinerZombieRoot at origin identity
        pb_root = arm.pose.bones["MinerZombieRoot"]
        pb_root.location = Vector((0.0, 0.0, 0.0))
        pb_root.rotation_mode = "QUATERNION"
        pb_root.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        dx, dy, dz = float(rel_trans[f, 0]), float(rel_trans[f, 1]), float(rel_trans[f, 2])
        pelvis_target_pos = rest_world_pos[pelvis_name] + Vector((dx, dy, dz))

        for j_idx, smpl_name in ordered_smpl:
            rig_name = bone_map[smpl_name]
            delta_m = Matrix(R_60[f, j_idx].tolist())
            r_base = a2t[rig_name] @ rest_world_rot[rig_name] if rig_name in a2t else rest_world_rot[rig_name]
            target_rot = delta_m @ r_base
            cur_wm = rpb.bone_world_mat(arm, rig_name)
            new_wm = target_rot.to_4x4()
            new_wm.translation = pelvis_target_pos if smpl_name == "Pelvis" else cur_wm.translation.copy()
            rpb.set_bone_world_mat(arm, rig_name, new_wm)

        # Ground feet cleanly to Z=0.0 cm on standing/locomotion/combat clips; clamp full body >= Z=0.0 cm on death_in_place!
        if ground_feet:
            sole_zs = []
            for fb_name, off in (("LeftFoot", 13.5), ("RightFoot", 13.5), ("LeftToeBase", 3.1), ("RightToeBase", 3.1)):
                sole_zs.append((arm.matrix_world @ arm.pose.bones[fb_name].head).z - off)
            min_sole = min(sole_zs)
            if abs(min_sole) < 45.0:
                p_wm = rpb.bone_world_mat(arm, pelvis_name)
                p_wm.translation.z -= min_sole
                rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
        elif root_mode in ("death_in_place", "death_momentum"):
            # Continuous true ground-contact tracking (both anti-sink UP AND anti-float DOWN!):
            # - death_in_place (e.g. Demolisher kneeling self-destruct): lowest physical contact surface
            #   (toes/feet/knees/torso/head/hands) stays flush on Z=0 across 0..100% — zero mid-air kneeling!
            # - death_momentum (Miner/Lantern backward stagger-fall): feet/toes stay grounded during upright
            #   stumble and transition smoothly to full-body ground contact through ragdoll handoff & fall end,
            #   preventing 11..26 cm mid-air toe hover while preserving full backward-inertia velocity!
            u_f = f / max(1, T_dst - 1)
            body_clearances = (
                ("Hips", 10.5), ("Spine02", 10.0), ("Spine01", 10.0), ("Spine", 11.0), ("Head", 10.5),
                ("LeftLeg", 5.5), ("RightLeg", 5.5), ("LeftFoot", 5.5), ("RightFoot", 5.5),
                ("LeftToeBase", 3.0), ("RightToeBase", 3.0),
            )
            sole_clearances = (
                ("LeftFoot", 13.5), ("RightFoot", 13.5),
                ("LeftToeBase", 3.1), ("RightToeBase", 3.1),
            )
            if root_mode == "death_in_place":
                # Keep supporting feet/toes/knees continuously flush on Z=0.0 cm throughout standing -> kneeling collapse
                kneel_contacts = (
                    ("LeftToeBase", 3.1), ("RightToeBase", 3.1),
                    ("LeftFoot", 13.5 if u_f < 0.28 else 7.5),
                    ("RightFoot", 13.5 if u_f < 0.28 else 7.5),
                    ("LeftLeg", 6.0), ("RightLeg", 6.0),
                    ("Hips", 10.5), ("Spine02", 10.0), ("Spine01", 10.0), ("Spine", 11.0), ("Head", 10.5),
                )
                min_contact = min((arm.matrix_world @ arm.pose.bones[bn].head).z - rad for bn, rad in kneel_contacts)
                p_wm = rpb.bone_world_mat(arm, pelvis_name)
                p_wm.translation.z -= min_contact
                rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
            else:
                # death_momentum: blend upright sole reference (u <= 0.45) -> full-body lowest contact (u >= 0.45)
                # Always pull DOWN if floating above Z=0 and push UP if sinking below Z=0!
                min_sole = min((arm.matrix_world @ arm.pose.bones[bn].head).z - off for bn, off in sole_clearances)
                min_body = min((arm.matrix_world @ arm.pose.bones[bn].head).z - rad for bn, rad in body_clearances)
                w_sole = 1.0 - smoothstep01((u_f - 0.30) / 0.26)
                eff_clear = min_sole * w_sole + min_body * (1.0 - w_sole)
                p_wm = rpb.bone_world_mat(arm, pelvis_name)
                if eff_clear > 0.0:
                    # Allow at most 2.0 cm transient stumble clearance; pull any higher levitation cleanly down to floor
                    p_wm.translation.z -= max(0.0, eff_clear - 2.0 * (1.0 - w_sole))
                    rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
                min_clear_after = min((arm.matrix_world @ arm.pose.bones[bn].head).z - rad for bn, rad in body_clearances)
                if min_clear_after < 0.0:
                    p_wm = rpb.bone_world_mat(arm, pelvis_name)
                    p_wm.translation.z += (-min_clear_after)
                    rpb.set_bone_world_mat(arm, pelvis_name, p_wm)

        raw_l_foot[f] = np.array(rpb.bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
        raw_r_foot[f] = np.array(rpb.bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)

        # Apply exact 30-bone 5-finger anatomical grip poses!
        t_sec = f / float(fps)
        apply_30_finger_pose(arm, "Right", right_style, 1.0)
        if throw_release_s is not None:
            tr = float(throw_release_s)
            if t_sec < tr - 0.06:
                apply_30_finger_pose(arm, "Left", "lantern", 1.0)
            elif t_sec < tr + 0.06:
                blend_30_finger_pose(arm, "Left", "lantern", "open", (t_sec - (tr - 0.06)) / 0.12)
            elif t_sec < tr + 0.45:
                apply_30_finger_pose(arm, "Left", "open", 1.0)
            else:
                blend_30_finger_pose(arm, "Left", "open", "claw", min(1.0, (t_sec - (tr + 0.45)) / 0.25))
        else:
            apply_30_finger_pose(arm, "Left", left_style, 1.0)

        for pb in arm.pose.bones:
            if pb.rotation_mode != "QUATERNION":
                pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("MinerZombieRoot", pelvis_name):
                pb.keyframe_insert(data_path="location", frame=f)

    pre_l = measure_foot_slide_cm(raw_l_foot, float(fps))
    pre_r = measure_foot_slide_cm(raw_r_foot, float(fps))
    post_l, post_r = pre_l, pre_r

    # Pass 2: Planted Combat Stance (ZERO moonwalk!) OR Standard 2-Bone Analytical Leg IK Foot Locking!
    foot_span_meta: Dict[str, float] = {}
    if stance_plant:
        # For underhand lantern throw, damp excessive Pelvis Z-yaw (> +-16 deg) BEFORE leg IK so knees & thighs NEVER scissor/cross!
        if spec.get("lantern_throw_style"):
            hips_rest = (arm.matrix_world @ arm.data.bones[pelvis_name].matrix_local).to_3x3().normalized()
            for f in range(T_dst):
                scene.frame_set(f)
                bpy.context.view_layer.update()
                h_wm = rpb.bone_world_mat(arm, pelvis_name)
                R_hd = h_wm.to_3x3().normalized() @ hips_rest.transposed()
                h_fwd = R_hd @ Vector((0.0, -1.0, 0.0))
                h_yaw = math.atan2(h_fwd.x, -h_fwd.y)
                clamped_yaw = max(math.radians(-14.0), min(math.radians(14.0), h_yaw * 0.45))
                delta_yaw = clamped_yaw - h_yaw
                if abs(delta_yaw) > 1e-4:
                    q_dy = Quaternion(Vector((0.0, 0.0, 1.0)), delta_yaw)
                    new_h = (q_dy.to_matrix() @ h_wm.to_3x3()).to_4x4()
                    new_h.translation = h_wm.translation.copy()
                    rpb.set_bone_world_mat(arm, pelvis_name, new_h)
                    pb_h = arm.pose.bones[pelvis_name]
                    pb_h.rotation_mode = "QUATERNION"
                    pb_h.keyframe_insert(data_path="rotation_quaternion", frame=f)

        # Compute solid athletic shoulder-width fighter stance anchors from clip median grounded positions!
        # Left foot slightly forward (-Y), Right foot braced slightly back (+Y); Z locked to flat sole height (13.5 cm)!
        med_l = np.median(raw_l_foot, axis=0)
        med_r = np.median(raw_r_foot, axis=0)
        if spec.get("lantern_throw_style"):
            # Wide grounded athletic bowler/slinger stance (39 cm lateral width, right foot slightly forward to oppose left-hand throw!)
            lx, ly = +19.5, +11.0
            rx, ry = -19.5, -13.0
        else:
            lx = max(14.5, min(22.0, float(med_l[0])))
            rx = min(-14.5, max(-22.0, float(med_r[0])))
            ly = max(-18.0, min(14.0, float(med_l[1])))
            ry = max(-12.0, min(22.0, float(med_r[1])))
            # Ensure clean athletic fore-aft stagger if feet were too aligned
            if abs(ly - ry) < 10.0:
                ly = -10.0
                ry = +12.0
        l_anchor = Vector((lx, ly, 13.5))
        r_anchor = Vector((rx, ry, 13.5))

        # Slight natural outward toe yaw for grounded flat feet (+8 deg left, -8 deg right)
        l_flat_rot = Matrix.Rotation(math.radians(8.0), 3, "Z") @ rest_world_rot[l_foot_name]
        r_flat_rot = Matrix.Rotation(math.radians(-8.0), 3, "Z") @ rest_world_rot[r_foot_name]

        post_l_arr = np.zeros_like(raw_l_foot)
        post_r_arr = np.zeros_like(raw_r_foot)
        for f in range(T_dst):
            scene.frame_set(f)
            # First ensure Hips is low enough that BOTH planted feet stay inside 96% leg reach (athletic knee bend, ZERO snap!)
            p_wm = rpb.bone_world_mat(arm, pelvis_name)
            max_need_drop = 0.0
            for up_k, lo_k, end_k, anc in (("L_Hip", "L_Knee", "L_Ankle", l_anchor), ("R_Hip", "R_Knee", "R_Ankle", r_anchor)):
                up_p = rpb.bone_world_mat(arm, bone_map[up_k]).translation
                lo_p = rpb.bone_world_mat(arm, bone_map[lo_k]).translation
                en_p = rpb.bone_world_mat(arm, bone_map[end_k]).translation
                max_reach = ((lo_p - up_p).length + (en_p - lo_p).length) * 0.965
                horiz2 = (up_p.x - anc.x) ** 2 + (up_p.y - anc.y) ** 2
                if horiz2 < max_reach * max_reach:
                    max_dz = math.sqrt(max_reach * max_reach - horiz2)
                    excess = (up_p.z - anc.z) - max_dz
                    if excess > max_need_drop:
                        max_need_drop = excess
            if max_need_drop > 0.0:
                p_wm.translation.z -= (max_need_drop + 0.5)
                rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
                pb_p = arm.pose.bones[pelvis_name]
                pb_p.keyframe_insert(data_path="location", frame=f)

            for up_k, lo_k, end_k, toe_n, anc, flat_r, sgn_x in (
                ("L_Hip", "L_Knee", "L_Ankle", "LeftToeBase", l_anchor, l_flat_rot, +1.0),
                ("R_Hip", "R_Knee", "R_Ankle", "RightToeBase", r_anchor, r_flat_rot, -1.0),
            ):
                up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
                knee_pos = rpb.bone_world_mat(arm, lo).translation.copy()
                # Outward-forward knee pole guarantees knees track cleanly over toes (zero knock-knees!)
                pole = knee_pos + Vector((sgn_x * 9.0, -34.0, 0.0))
                rpb.solve_two_bone_ik(arm, up, lo, end, anc, pole)
                # Keep foot sole flat on Z=0.0 cm ground!
                end_wm = rpb.bone_world_mat(arm, end)
                new_f = flat_r.to_4x4()
                new_f.translation = end_wm.translation.copy()
                rpb.set_bone_world_mat(arm, end, new_f)
                pb_toe = arm.pose.bones.get(toe_n)
                if pb_toe is not None:
                    pb_toe.rotation_mode = "QUATERNION"
                    pb_toe.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                    pb_toe.keyframe_insert(data_path="rotation_quaternion", frame=f)
                for bname in (up, lo, end):
                    pb = arm.pose.bones[bname]
                    if pb.rotation_mode != "QUATERNION":
                        pb.rotation_mode = "QUATERNION"
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            post_l_arr[f] = np.array(rpb.bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
            post_r_arr[f] = np.array(rpb.bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)
        post_l = measure_foot_slide_cm(post_l_arr, float(fps))
        post_r = measure_foot_slide_cm(post_r_arr, float(fps))
        foot_span_meta = {
            "L_xy_cm": round(float(np.linalg.norm(post_l_arr[:, :2].max(0) - post_l_arr[:, :2].min(0))), 2),
            "R_xy_cm": round(float(np.linalg.norm(post_r_arr[:, :2].max(0) - post_r_arr[:, :2].min(0))), 2),
        }
    elif foot_lock:
        c_l = detect_contact_runs_cm(raw_l_foot, float(fps))
        c_r = detect_contact_runs_cm(raw_r_foot, float(fps))
        t_l, w_l = rpb.compute_locked_targets(raw_l_foot, c_l, blend_frames=max(4, fps // 12))
        t_r, w_r = rpb.compute_locked_targets(raw_r_foot, c_r, blend_frames=max(4, fps // 12))
        post_l_arr = np.zeros_like(raw_l_foot)
        post_r_arr = np.zeros_like(raw_r_foot)
        for f in range(T_dst):
            scene.frame_set(f)
            for up_k, lo_k, end_k, targ_arr, w_arr in (
                ("L_Hip", "L_Knee", "L_Ankle", t_l, w_l),
                ("R_Hip", "R_Knee", "R_Ankle", t_r, w_r),
            ):
                w = float(w_arr[f])
                if w > 1e-4:
                    up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
                    cur_end = rpb.bone_world_mat(arm, end).translation.copy()
                    goal = cur_end.lerp(Vector(targ_arr[f].tolist()), w)
                    knee_pos = rpb.bone_world_mat(arm, lo).translation.copy()
                    pole = knee_pos + Vector((0.0, -25.0, 0.0))  # 25 cm forward knee pole!
                    rpb.solve_two_bone_ik(arm, up, lo, end, goal, pole)
                    for bname in (up, lo, end):
                        pb = arm.pose.bones[bname]
                        if pb.rotation_mode != "QUATERNION":
                            pb.rotation_mode = "QUATERNION"
                        pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            post_l_arr[f] = np.array(rpb.bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
            post_r_arr[f] = np.array(rpb.bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)
        post_l = measure_foot_slide_cm(post_l_arr, float(fps))
        post_r = measure_foot_slide_cm(post_r_arr, float(fps))

    # Pass 2B: V6/V7 Kinematic Pickaxe Cleave, Underhand Lantern Fling & Hard Biomechanical Audit!
    grip_loc = compute_weapon_grip_local(arm, fwd_tilt_deg=28.0)
    solve_pickaxe_overhead_strike(arm, T_dst, fps, spec, grip_loc)
    solve_lantern_underhand_fling(arm, T_dst, fps, spec)
    audit = align_weapon_swing_and_audit(arm, T_dst, fps, spec, grip_loc)

    # Export 1:1 cm 55-bone UE5 Armature-only FBX!
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )

    rep = {
        "clip": clip_name,
        "input_npz": str(npz_path),
        "output_fbx": str(out_fbx),
        "mirror_x": mirror_x,
        "peak_src_u": round(peak_src_u, 3) if peak_src_u is not None else None,
        "peak_dst_u": round(peak_dst_u, 3) if peak_dst_u is not None else None,
        "frames": T_dst,
        "fps": fps,
        "duration_s": round((T_dst - 1) / float(fps), 3),
        "slide_cm_s": {"pre_L": round(pre_l, 1), "post_L": round(post_l, 1), "pre_R": round(pre_r, 1), "post_R": round(post_r, 1)},
        "foot_span_cm": foot_span_meta,
        "walk_meta": walk_meta,
        "audit": audit,
    }
    w_info = f" walk={walk_meta}" if walk_meta else ""
    f_info = f" stance={foot_span_meta}" if foot_span_meta else ""
    print(f"RETARGETED {clip_name:24s} RW={audit['rw_max_yxz_deg']} LW={audit['lw_max_yxz_deg']} RFtw={audit['rf_twist_deg']} LFtw={audit['lf_twist_deg']} ch={audit['chisel_forearm_min_cm']} dot={audit.get('strike_dot_vel_spike')} pk={audit.get('strike_peak_s')} spk={audit.get('strike_spike_fdr')}{f_info}{w_info}", flush=True)

    # Optional visual verification snapshot on actual 55-bone mesh + attached hero props!
    snap_frames = spec.get("snap_frames")
    if snap_frames:
        for mod in disabled_mods:
            mod.show_viewport = True
        render_prop_snaps(clip_name, arm, snap_frames, Path(spec["snap_dir"]), is_lantern=("Lantern" in clip_name), throw_release_s=throw_release_s)

    print(f"COLAB_RETARGET_OK: {json.dumps(rep)}", flush=True)
    return rep


def render_prop_snaps(clip_name: str, arm, frames: List[int], snap_dir: Path, is_lantern: bool, throw_release_s: Optional[float]) -> None:
    snap_dir.mkdir(parents=True, exist_ok=True)
    meta = json.loads(META_JSON.read_text(encoding="utf-8"))
    att = meta["attachments"]
    want = ["SM_MinerHelmet", "SM_MinerHammer", "SM_MinerLantern"] if is_lantern else ["SM_MinerHelmet", "SM_MinerPickaxe"]
    with bpy.data.libraries.load(str(PROPS_BLEND), link=False) as (df, dt):
        dt.objects = [n for n in want if n in df.objects]
    props = {}
    for o in dt.objects:
        if o:
            bpy.context.collection.objects.link(o)
            props[o.name] = o

    bindings = [(props["SM_MinerHelmet"], "Head", att["Helmet_on_Head"])]
    if is_lantern:
        bindings.append((props["SM_MinerHammer"], "RightHand", att["Hammer_on_RightHand"]))
        bindings.append((props["SM_MinerLantern"], "LeftHand", att["Lantern_on_LeftHand"]))
    else:
        bindings.append((props["SM_MinerPickaxe"], "RightHand", att["Pickaxe_on_RightHand"]))

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 576
    scene.render.resolution_y = 576
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("SnapW")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = world.node_tree.nodes.new("ShaderNodeBackground")
        out_n = next((n for n in world.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or world.node_tree.nodes.new("ShaderNodeOutputWorld")
        world.node_tree.links.new(bg.outputs[0], out_n.inputs[0])
    bg.inputs[0].default_value = (0.11, 0.12, 0.14, 1.0)
    bg.inputs[1].default_value = 0.85

    ld = bpy.data.lights.new("K", type="AREA"); ld.energy = 2600000; ld.size = 140
    lo = bpy.data.objects.new("K", ld); bpy.context.collection.objects.link(lo)
    lo.location = (170, -240, 215)
    lo.rotation_euler = (Vector((0, 0, 92)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("C"); cam_d.lens = 42
    cam = bpy.data.objects.new("C", cam_d); bpy.context.collection.objects.link(cam)
    if "Death" in clip_name:
        cam.location = (290, -40, 125)
        cam.rotation_euler = (Vector((0, 48, 62)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    else:
        cam.location = (170, -235, 118)
        cam.rotation_euler = (Vector((0, -8, 92)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    grip_loc_live = compute_weapon_grip_local(arm, fwd_tilt_deg=28.0)
    for f in frames:
        scene.frame_set(int(f))
        bpy.context.view_layer.update()
        t_sec = f / 60.0
        for pobj, bname, sp in bindings:
            bm_w = arm.matrix_world @ arm.pose.bones[bname].matrix
            if bname == "RightHand" and pobj.name in ("SM_MinerPickaxe", "SM_MinerHammer"):
                loc_m = grip_loc_live
            else:
                loc_m = Matrix.Translation(Vector(sp["location_cm"])) @ Euler([math.radians(a) for a in sp["rotation_deg_xyz"]], "XYZ").to_matrix().to_4x4()
            t, q, _ = (bm_w @ loc_m).decompose()
            if pobj.name == "SM_MinerLantern" and throw_release_s is not None:
                # Swiveling-bail pendulum physics matching LanternMinerZombie.cpp 1:1!
                # Blender: +X Left, -Y Forward, +Z Up; lantern body hangs along -Z from bail pivot at origin.
                # Positive X rotation tilts -Z bottom toward +Y (backward); Negative X rotation tilts -Z bottom toward -Y (forward-up)!
                tr = float(throw_release_s)
                if t_sec <= tr * 0.58:
                    a = smoothstep01(t_sec / max(0.05, tr * 0.58))
                    pitch_deg = 34.0 * a
                    roll_deg = -10.0 * a
                else:
                    a = smoothstep01((t_sec - tr * 0.58) / max(0.05, tr * 0.42))
                    pitch_deg = 34.0 * (1.0 - a) + (-56.0) * a
                    roll_deg = -10.0 * (1.0 - a) + 6.0 * a
                q = Euler((math.radians(pitch_deg), math.radians(roll_deg), 0.0), "XYZ").to_quaternion()
            pobj.location = t
            pobj.rotation_mode = "QUATERNION"
            pobj.rotation_quaternion = q
            pobj.scale = (100.0, 100.0, 100.0)
        if throw_release_s is not None and "SM_MinerLantern" in props:
            props["SM_MinerLantern"].hide_render = (t_sec > throw_release_s + 0.04)
        scene.render.filepath = str(snap_dir / f"proof_{clip_name}_f{int(f):03d}.png")
        bpy.ops.render.render(write_still=True)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True, help="JSON list of clip retarget specs")
    ap.add_argument("--out-report", required=True)
    args = ap.parse_args(argv)
    specs = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    results = [retarget_clip(sp) for sp in specs]
    Path(args.out_report).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ALL {len(results)} COLAB HY-MOTION CLIPS RETARGETED TO 55-BONE 60FPS FBX!", flush=True)


if __name__ == "__main__":
    main()
