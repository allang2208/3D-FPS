"""Dedicated Blender 5.1 60fps Retarget & Grotesque Convulsion / Planted-Stance Polish for:
  ACrystalCorruptedMiner Special Attack 1「吟唱」 (A_CrystalMiner_Chant)
  Source Candidate: User-selected Colab HY-Motion v02 (crystal_miner_chant_v02.npz)

Engineered specifically for the Boss's grotesque crystal-corrupted chant ("仰头、身体抽搐的畸形吟唱"):
  1. Preserves 100% of v02's Signature Grotesque Silhouette & Timing:
     - Tightens cleanly from 2.37s (30fps) -> 2.25s (136 frames @ 60fps) so v02's violent skyward
       head-throw-back & crooked neck wrench hits full climax RIGHT at ChantTriggerTime = 0.58s
       (zero C++ recompile needed!) and sustains spasmodic tremors throughout the 1.15s blue sonic ring.
     - Expands Spine/Neck/Head anatomical horror bounds (Neck X [-42..+32], Head X [-48..+34],
       Head Z [-48..+32]) so v02's skyward gaze (+34 deg) & eerie -71 deg crooked neck roll are NEVER clipped!
     - Preserves crisp upper-body spasms via light 3-frame filtering + subtle bounded multi-harmonic
       crystal-resonance convulsive tremor (6.8–10.3 Hz, smoothly windowed inside 0.32..1.72s) on
       Spine3 / Neck / Head / L&R Shoulders.
  2. Rock-Solid Planted Bare-Foot Lower Body (Z = 0.00 cm, Zero Float / Zero Skate):
     - Removes v02's +10 deg facing bias -> faces strictly straight forward (-Y Blender = +X UE).
     - Eliminates raw v02 5–7.5 cm mid-clip foot hover & 19.7 cm/s foot slide by anchoring both bare
       feet cleanly onto Z = 0.00 cm via Analytical 2-Bone Leg IK + outward knee poles + 96.5% reach
       pelvis drop, while knees & hips recoil organically under the shuddering upper torso.
  3. Seamless A_MinerZombie_Idle Frame-0 Entry (0.00..0.22s) & Exit (1.90..2.25s) Transition:
     - Exact miner_idle_v02.npz frame-0 pose blend -> zero pop entering or exiting Idle/Walk.
  4. Exact 30-Bone Pickaxe Five-Finger Grip + Floor Clearance & Biomechanical Audit.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_miner_v2 as rcm  # noqa: E402

NPZ_V02 = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner\ColabMotion_R1"
    r"\crystal_miner_chant\Candidates\crystal_miner_chant_v02.npz"
)
IDLE_NPZ = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\ColabMotion_R1"
    r"\miner_idle\Candidates\miner_idle_v02.npz"
)
OUT_FBX = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner\Exports\Animations"
    r"\A_CrystalMiner_Chant.fbx"
)
OUT_REPORT = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner"
    r"\chant_v02_polish_report.json"
)
MASTER_BLEND = rcm.MASTER_BLEND

FPS = 60
TARGET_DUR_S = 2.25  # 136 frames @ 60fps -> aligns v02 skyward head-throw-back climax right onto ChantTriggerTime=0.58s!
ANKLE_SOLE_OFF_CM = 13.5
TOE_SOLE_OFF_CM = 3.1


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, float(x)))
    return x * x * (3.0 - 2.0 * x)


def smootherstep(x: float) -> float:
    x = max(0.0, min(1.0, float(x)))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def sanitize_smplh_lower_body(R_local: np.ndarray) -> np.ndarray:
    """Clean lower-body anatomical hygiene in SMPL-H Y-up local space."""
    out = R_local.copy()
    T = out.shape[0]
    kern = np.array([0.08, 0.22, 0.40, 0.22, 0.08], dtype=np.float64)

    hip_cfg = (
        (1, (-82.0, 48.0), (-32.0, 32.0), (-14.0, 38.0)),
        (2, (-82.0, 48.0), (-32.0, 32.0), (-38.0, 14.0)),
    )
    for j_idx, lim_x, lim_y, lim_z in hip_cfg:
        ang = np.zeros((T, 3), dtype=np.float64)
        for t in range(T):
            e = Matrix(out[t, j_idx].tolist()).to_euler("XYZ")
            ang[t] = [e.x, e.y, e.z]
        ang = np.unwrap(ang, axis=0)
        for k, lim in enumerate((lim_x, lim_y, lim_z)):
            ang[:, k] -= round(float(np.median(ang[:, k])) / (2.0 * math.pi)) * 2.0 * math.pi
            ang[:, k] = np.clip(ang[:, k], math.radians(lim[0]), math.radians(lim[1]))
        if T >= 5:
            pad = np.pad(ang, ((2, 2), (0, 0)), mode="edge")
            for k in range(3):
                ang[:, k] = np.convolve(pad[:, k], kern, mode="valid")
        for t in range(T):
            out[t, j_idx] = np.array(Euler((ang[t, 0], ang[t, 1], ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    for j_idx in (4, 5):
        ang = np.zeros((T, 3), dtype=np.float64)
        for t in range(T):
            e = Matrix(out[t, j_idx].tolist()).to_euler("XYZ")
            ang[t] = [e.x, e.y, e.z]
        ang = np.unwrap(ang, axis=0)
        for k in range(3):
            ang[:, k] -= round(float(np.median(ang[:, k])) / (2.0 * math.pi)) * 2.0 * math.pi
        ang[:, 0] = np.clip(ang[:, 0], math.radians(10.0), math.radians(115.0))
        ang[:, 1] = np.clip(ang[:, 1], math.radians(-5.0), math.radians(5.0))
        ang[:, 2] = np.clip(ang[:, 2], math.radians(-4.0), math.radians(4.0))
        if T >= 5:
            pad = np.pad(ang, ((2, 2), (0, 0)), mode="edge")
            for k in range(3):
                ang[:, k] = np.convolve(pad[:, k], kern, mode="valid")
        for t in range(T):
            out[t, j_idx] = np.array(Euler((ang[t, 0], ang[t, 1], ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    for j_idx in (7, 8):
        ang = np.zeros((T, 3), dtype=np.float64)
        for t in range(T):
            e = Matrix(out[t, j_idx].tolist()).to_euler("XYZ")
            ang[t] = [e.x, e.y, e.z]
        ang = np.unwrap(ang, axis=0)
        for k in range(3):
            ang[:, k] -= round(float(np.median(ang[:, k])) / (2.0 * math.pi)) * 2.0 * math.pi
        ang[:, 0] = np.clip(ang[:, 0], math.radians(-24.0), math.radians(24.0))
        ang[:, 1] = np.clip(ang[:, 1], math.radians(-12.0), math.radians(12.0))
        ang[:, 2] = np.clip(ang[:, 2], math.radians(-8.0), math.radians(8.0))
        for t in range(T):
            out[t, j_idx] = np.array(Euler((ang[t, 0], ang[t, 1], ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    return out


def sanitize_chant_upper_body(R_local: np.ndarray) -> np.ndarray:
    """Dedicated upper-body horror-chant hygiene in SMPL-H Y-up local space:
    - PRESERVES v02's deep skyward head-throw-back (-39.8 deg Head X, -32 deg Neck X) & crooked grotesque
      neck roll (-46 deg Head Z -> -71 deg world head roll!) without clipping or over-smoothing spasms.
    - STILL enforces full arm/collar/forearm/wrist anatomical safety (zero armpit collapse or wrist candy-wrap!).
    """
    out = R_local.copy()
    T = out.shape[0]
    kern3 = np.array([0.15, 0.70, 0.15], dtype=np.float64)  # Light 3-tap preserves crisp spasmodic twitches!

    # Expanded grotesque horror spine/neck/head bounds (never clips v02's signature sky-arch or crooked neck!)
    euler_limits = {
        3:  ((-30.0, 32.0), (-26.0, 26.0), (-24.0, 24.0)),  # Spine1
        6:  ((-30.0, 32.0), (-26.0, 26.0), (-24.0, 24.0)),  # Spine2
        9:  ((-32.0, 32.0), (-28.0, 28.0), (-24.0, 24.0)),  # Spine3
        12: ((-42.0, 32.0), (-36.0, 36.0), (-32.0, 32.0)),  # Neck (full skyward arch!)
        15: ((-48.0, 34.0), (-54.0, 54.0), (-48.0, 34.0)),  # Head (full sky-gaze + crooked -46 deg tilt!)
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
        if T >= 3 and j_idx in (3, 6):
            pad = np.pad(ang, ((1, 1), (0, 0)), mode="edge")
            for k in range(3):
                ang[:, k] = np.convolve(pad[:, k], kern3, mode="valid")
        for t in range(T):
            out[t, j_idx] = np.array(Euler((ang[t, 0], ang[t, 1], ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    # Collar damping & humerus axial twist guard (slightly looser 0.62x/22 deg so hunched shoulder shudders pop!)
    for t in range(T):
        out[t, 13] = rcm.scale_cap_rotmat(out[t, 13], 0.62, 22.0)
        out[t, 14] = rcm.scale_cap_rotmat(out[t, 14], 0.62, 22.0)
        out[t, 16] = rcm.clamp_smpl_x_twist_mat(out[t, 16], 65.0)
        out[t, 17] = rcm.clamp_smpl_x_twist_mat(out[t, 17], 65.0)

    # Elbow & Wrist anatomical swing-twist sanitization (65% wrist axial twist -> forearm, crisp 3-tap filter!)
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

        if sgn > 0:
            e_ang[:, 1] = np.clip(e_ang[:, 1], math.radians(-128.0), math.radians(6.0))
        else:
            e_ang[:, 1] = np.clip(e_ang[:, 1], math.radians(-6.0), math.radians(128.0))
        e_ang[:, 2] = np.clip(e_ang[:, 2], math.radians(-10.0), math.radians(10.0))

        if side == "R":
            w_ang[:, 1] = np.clip(w_ang[:, 1], math.radians(-18.0), math.radians(22.0))
            w_ang[:, 2] = np.clip(w_ang[:, 2], math.radians(-18.0), math.radians(18.0))
        else:
            w_ang[:, 1] = np.clip(w_ang[:, 1], math.radians(-26.0), math.radians(26.0))
            w_ang[:, 2] = np.clip(w_ang[:, 2], math.radians(-42.0), math.radians(38.0))

        for arr in (e_ang, w_ang):
            if T >= 3:
                pad = np.pad(arr, ((1, 1), (0, 0)), mode="edge")
                for k in range(3):
                    arr[:, k] = np.convolve(pad[:, k], kern3, mode="valid")

        for t in range(T):
            out[t, e_idx] = np.array(Euler((e_ang[t, 0], e_ang[t, 1], e_ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)
            out[t, w_idx] = np.array(Euler((w_ang[t, 0], w_ang[t, 1], w_ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    return out


def apply_spasmodic_crystal_tremor(R_local_60: np.ndarray, fps: float) -> np.ndarray:
    """Layer a subtle, eerie, multi-harmonic crystal-seizure shudder onto the resampled 60fps local rotations
    ONLY during the active chant convulsion window (0.30..1.76s) so twitching reads vividly at gameplay distance!
    Also gives a gentle +10 deg skyward arch boost right around the 0.58..1.20s climax so eye-crystals blaze upward!"""
    out = R_local_60.copy()
    T = out.shape[0]
    for f in range(T):
        t_s = f / fps
        # Smooth convulsion tremor envelope [0.28s .. 1.78s]
        env_tr = smoothstep((t_s - 0.28) / 0.16) * smoothstep((1.78 - t_s) / 0.24)
        # Skyward climax accent envelope [0.38s .. 1.38s], peaking at 0.58..0.95s
        env_sky = smoothstep((t_s - 0.36) / 0.18) * smoothstep((1.42 - t_s) / 0.30)

        if env_tr < 1e-4 and env_sky < 1e-4:
            continue

        # Incommensurate jerky pulse oscillators (creates genuine non-robotic spasmodic twitches!)
        p1 = math.sin(2.0 * math.pi * 6.8 * t_s) + 0.55 * math.sin(2.0 * math.pi * 11.4 * t_s + 0.7)
        p2 = math.sin(2.0 * math.pi * 8.3 * t_s + 1.3) + 0.45 * math.cos(2.0 * math.pi * 13.7 * t_s)
        p3 = math.sin(2.0 * math.pi * 7.5 * t_s + 2.4) + 0.50 * math.sin(2.0 * math.pi * 12.1 * t_s + 0.2)

        # Apply subtle local Euler perturbation in SMPL-H Y-up space (+X pitch down / -X pitch UP to sky!)
        deltas = {
            6:  (-4.5 * env_sky + 1.2 * env_tr * p1,  1.4 * env_tr * p2,  1.8 * env_tr * p3),  # Spine2 subtle arch + tremor
            9:  (-5.5 * env_sky + 1.6 * env_tr * p2,  1.8 * env_tr * p3,  2.4 * env_tr * p1),  # Spine3 arch + chest shudder
            12: (-5.0 * env_sky + 2.2 * env_tr * p3,  2.4 * env_tr * p1,  3.2 * env_tr * p2),  # Neck sky-tilt + jerky twist
            15: (-6.5 * env_sky + 2.8 * env_tr * p2,  2.6 * env_tr * p3,  3.6 * env_tr * p1),  # Head extra sky-arch + twitch!
            13: ( 1.8 * env_tr * p1,                  1.5 * env_tr * p2,  2.2 * env_tr * p3),  # L_Collar twitch
            14: (-1.8 * env_tr * p2,                 -1.5 * env_tr * p1, -2.2 * env_tr * p3),  # R_Collar twitch
            16: ( 3.2 * env_tr * p3,                  2.5 * env_tr * p1,  3.8 * env_tr * p2),  # L_Shoulder convulsion
            17: ( 2.8 * env_tr * p2,                 -2.2 * env_tr * p3, -3.2 * env_tr * p1),  # R_Shoulder convulsion (with pickaxe!)
            18: ( 1.6 * env_tr * p1,                  3.0 * env_tr * p2,  1.0 * env_tr * p3),  # L_Elbow spasm
        }
        for j_idx, (dx, dy, dz) in deltas.items():
            dR = np.array(Euler((math.radians(dx), math.radians(dy), math.radians(dz)), "XYZ").to_matrix(), dtype=np.float64)
            out[f, j_idx] = out[f, j_idx] @ dR
    return out


def compute_idle_ref_rotmats() -> np.ndarray:
    """Compute exact Blender-space global (22, 3, 3) pose rotation matrices of A_MinerZombie_Idle (miner_idle_v02.npz frame 0)."""
    raw = np.load(str(IDLE_NPZ), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    R_loc = rpb.axis_angle_to_rotmat(poses[:, :22, :])
    R_loc = rcm.sanitize_smplh_arm_joints(R_loc, right_weapon=True, left_lantern=False)
    R_loc = sanitize_smplh_lower_body(R_loc)
    R_g = np.zeros((22, 3, 3), dtype=np.float64)
    for j in range(22):
        p = rpb.SMPLH_PARENTS[j]
        R_g[j] = R_loc[0, j] if p < 0 else (R_g[p] @ R_loc[0, j])
    C0 = rpb.smplh_to_blender_basis(0.0)
    R_b = np.einsum("ij,njk,lk->nil", C0, R_g, C0)
    fwd = R_b[0] @ np.array([0.0, -1.0, 0.0], dtype=np.float64)
    yaw0 = math.atan2(float(fwd[0]), float(-fwd[1]))
    if abs(yaw0) > 1e-4:
        Rz = np.array(Matrix.Rotation(-yaw0, 3, "Z"), dtype=np.float64)
        R_b = np.einsum("ij,njk->nik", Rz, R_b)
    return R_b


def main() -> None:
    if not NPZ_V02.exists():
        raise FileNotFoundError(f"Missing chant v02 candidate: {NPZ_V02}")
    if not IDLE_NPZ.exists():
        raise FileNotFoundError(f"Missing Idle reference NPZ: {IDLE_NPZ}")

    R_idle_b = compute_idle_ref_rotmats()

    # Step 1: Load v02.npz, measure mean foot-forward yaw (+10.05 deg), sanitize upper (horror-preserving) + lower body!
    raw = np.load(str(NPZ_V02), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    j3d = np.asarray(raw["joints3d"], dtype=np.float64)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    # Measure mean foot facing yaw in SMPL-H Y-up (+Z forward) -> align straight to Blender -Y!
    foot_fwd = (j3d[:, 10] - j3d[:, 7]) + (j3d[:, 11] - j3d[:, 8])
    foot_fwd[:, 1] = 0.0
    ff = np.mean(foot_fwd, axis=0)
    ff /= max(1e-8, float(np.linalg.norm(ff)))
    facing_yaw_deg = math.degrees(math.atan2(float(ff[0]), float(ff[2])))
    print(f"[HEADING] Raw chant v02 facing_yaw={facing_yaw_deg:.2f} deg -> aligned straight forward (-Y)!", flush=True)

    # Note: In smplh_to_blender_basis(yaw_deg), +X_smpl -> +X_bl, +Z_smpl -> -Y_bl, +Y_smpl -> +Z_bl.
    # A SMPL vector rotated +facing_yaw_deg from +Z toward +X maps to (-Y rotated CCW by -facing_yaw_deg around +Z_bl).
    # Rotate by +facing_yaw_deg in Blender Z to bring it strictly to -Y! Let's verify via Pelvis forward vector below!
    C0 = rpb.smplh_to_blender_basis(0.0)
    ff_bl = C0 @ ff
    bl_yaw_deg = math.degrees(math.atan2(float(ff_bl[0]), float(-ff_bl[1])))
    C = rpb.smplh_to_blender_basis(-bl_yaw_deg)
    ff_chk = C @ ff
    print(f"[HEADING-CHECK] Aligned foot_fwd_bl=({ff_chk[0]:+.3f}, {ff_chk[1]:+.3f}, {ff_chk[2]:+.3f}) (target 0, -1, 0)", flush=True)

    R_local = rpb.axis_angle_to_rotmat(poses_body)
    R_local = sanitize_chant_upper_body(R_local)
    R_local = sanitize_smplh_lower_body(R_local)

    # Resample local rotations 30fps -> 60fps & tighten gently to TARGET_DUR_S = 2.25s (136 frames)
    Q_loc = rpb.quat_hemisphere_align(rpb.rotmat_to_quat_wxyz(R_local))
    trans_b = trans @ C.T
    trans_b[:, :2] -= np.mean(trans_b[:, :2], axis=0, keepdims=True)
    Q_loc_60, trans_60 = rpb.resample_motion(Q_loc, trans_b, src_fps, float(FPS))
    T_dst = int(round(TARGET_DUR_S * FPS)) + 1  # 136 frames (0..135)
    Q_loc_60, trans_60 = rcm.warp_samples_duration(Q_loc_60, trans_60, T_dst, attack_ease=False)

    # Light smoothing: 5-tap on lower body/root, crisp 3-tap on upper body so spasms stay razor sharp!
    Q_loc_60_sm = Q_loc_60.copy()
    Q_low = rpb.smooth_quaternions(Q_loc_60, 5)
    Q_hi = rpb.smooth_quaternions(Q_loc_60, 3)
    for j_idx in range(22):
        if j_idx in (0, 1, 2, 3, 4, 5, 7, 8, 10, 11):
            Q_loc_60_sm[:, j_idx, :] = Q_low[:, j_idx, :]
        else:
            Q_loc_60_sm[:, j_idx, :] = Q_hi[:, j_idx, :]
    trans_60 = rpb.smooth_array_1d(trans_60, 5)

    # Layer subtle bounded crystal-resonance spasmodic tremor & sky-arch climax boost in 60fps local space!
    R_loc_60 = rpb.quat_to_rotmat(Q_loc_60_sm)
    R_loc_60 = apply_spasmodic_crystal_tremor(R_loc_60, float(FPS))

    # Forward kinematics in SMPL-H -> map into Blender world rotations
    R_global_smpl = np.zeros_like(R_loc_60)
    for j in range(22):
        p = rpb.SMPLH_PARENTS[j]
        R_global_smpl[:, j] = R_loc_60[:, j] if p < 0 else (R_global_smpl[:, p] @ R_loc_60[:, j])
    R_60 = np.einsum("ij,tnjk,lk->tnil", C, R_global_smpl, C)

    # Step 2: Open MinerZombie_Master_V2.blend & compute exact Idle reference pose
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["Armature"]
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name="A_CrystalMiner_Chant")
    arm.animation_data.action = act
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for mod in getattr(obj, "modifiers", []):
                if getattr(mod, "show_viewport", False):
                    mod.show_viewport = False

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    bone_map = rpb.resolve_bone_map(arm, None)
    bone_map["Spine1"] = "Spine02"
    bone_map["Spine2"] = "Spine01"
    bone_map["Spine3"] = "Spine"
    a2t = rcm.compute_a_to_t_rest_corrections(arm, bone_map)

    rest_world_rot: Dict[str, Matrix] = {}
    rest_world_pos: Dict[str, Vector] = {}
    for _, rig_name in bone_map.items():
        wm = rpb.bone_world_mat(arm, rig_name)
        rest_world_rot[rig_name] = wm.to_3x3().normalized()
        rest_world_pos[rig_name] = wm.translation.copy()

    pelvis_name = bone_map["Pelvis"]
    l_foot_name = bone_map["L_Ankle"]
    r_foot_name = bone_map["R_Ankle"]
    rig_pelvis_z = rest_world_pos[pelvis_name].z
    rig_foot_z = min(rest_world_pos[l_foot_name].z, rest_world_pos[r_foot_name].z)
    scale_ratio = max(50.0, rig_pelvis_z - rig_foot_z) / 0.885

    rel_trans = np.zeros_like(trans_60)
    rel_trans[:, 0] = np.clip(trans_60[:, 0] * scale_ratio * 0.55, -8.0, 8.0)
    rel_trans[:, 1] = np.clip(trans_60[:, 1] * scale_ratio * 0.55, -8.0, 8.0)
    rel_trans[:, 2] = (trans_60[:, 2] - float(np.median(trans_60[:, 2]))) * scale_ratio * 0.90

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = T_dst - 1
    ordered_smpl = [(idx, rpb.SMPLH_BODY_NAMES[idx]) for idx in range(22) if rpb.SMPLH_BODY_NAMES[idx] in bone_map]

    # Exact grounded A_MinerZombie_Idle frame-0 pose
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    for j_idx, smpl_name in ordered_smpl:
        rig_name = bone_map[smpl_name]
        delta_m = Matrix(R_idle_b[j_idx].tolist())
        r_base = a2t[rig_name] @ rest_world_rot[rig_name] if rig_name in a2t else rest_world_rot[rig_name]
        target_rot = delta_m @ r_base
        cur_wm = rpb.bone_world_mat(arm, rig_name)
        new_wm = target_rot.to_4x4()
        new_wm.translation = rest_world_pos[pelvis_name].copy() if smpl_name == "Pelvis" else cur_wm.translation.copy()
        rpb.set_bone_world_mat(arm, rig_name, new_wm)
        bpy.context.view_layer.update()
    rcm.apply_30_finger_pose(arm, "Right", "pickaxe", 1.0)
    rcm.apply_30_finger_pose(arm, "Left", "claw", 1.0)
    bpy.context.view_layer.update()
    idle_sole_z = min(
        (arm.matrix_world @ arm.pose.bones["LeftFoot"].head).z - ANKLE_SOLE_OFF_CM,
        (arm.matrix_world @ arm.pose.bones["RightFoot"].head).z - ANKLE_SOLE_OFF_CM,
        (arm.matrix_world @ arm.pose.bones["LeftToeBase"].head).z - TOE_SOLE_OFF_CM,
        (arm.matrix_world @ arm.pose.bones["RightToeBase"].head).z - TOE_SOLE_OFF_CM,
    )
    p_wm0 = rpb.bone_world_mat(arm, pelvis_name)
    p_wm0.translation.z -= idle_sole_z
    rpb.set_bone_world_mat(arm, pelvis_name, p_wm0)
    bpy.context.view_layer.update()
    idle_hips_loc_basis = arm.pose.bones[pelvis_name].location.copy()
    idle_pose_quats = {pb.name: pb.matrix_basis.to_quaternion().normalized() for pb in arm.pose.bones}
    idle_l_ankle = rpb.bone_world_mat(arm, l_foot_name).translation.copy()
    idle_r_ankle = rpb.bone_world_mat(arm, r_foot_name).translation.copy()

    # Pass 1: Retarget full body + smooth Idle entry (0..13 = 0.22s) & exit (114..135 = 0.35s)
    entry_frames = 13   # 0.00..0.217s
    exit_frames = 21    # 1.90..2.250s

    raw_l_pos = np.zeros((T_dst, 3), dtype=np.float64)
    raw_r_pos = np.zeros((T_dst, 3), dtype=np.float64)
    hips_yaws = np.zeros(T_dst, dtype=np.float64)
    hips_rest_r = (arm.matrix_world @ arm.data.bones[pelvis_name].matrix_local).to_3x3().normalized()

    for f in range(T_dst):
        scene.frame_set(f)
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

        rcm.apply_30_finger_pose(arm, "Right", "pickaxe", 1.0)
        rcm.apply_30_finger_pose(arm, "Left", "claw", 1.0)

        sole_z_raw = min(
            (arm.matrix_world @ arm.pose.bones["LeftFoot"].head).z - ANKLE_SOLE_OFF_CM,
            (arm.matrix_world @ arm.pose.bones["RightFoot"].head).z - ANKLE_SOLE_OFF_CM,
            (arm.matrix_world @ arm.pose.bones["LeftToeBase"].head).z - TOE_SOLE_OFF_CM,
            (arm.matrix_world @ arm.pose.bones["RightToeBase"].head).z - TOE_SOLE_OFF_CM,
        )
        p_wm = rpb.bone_world_mat(arm, pelvis_name)
        p_wm.translation.z -= sole_z_raw
        rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
        bpy.context.view_layer.update()

        w_idle = 0.0
        if f < entry_frames:
            w_idle = 1.0 - smootherstep(f / float(entry_frames))
        elif f > (T_dst - 1 - exit_frames):
            w_idle = smootherstep((f - (T_dst - 1 - exit_frames)) / float(exit_frames))

        if w_idle > 1e-4:
            for pb in arm.pose.bones:
                if pb.name == "MinerZombieRoot" or pb.name not in idle_pose_quats:
                    continue
                pb.rotation_mode = "QUATERNION"
                q_cur = pb.rotation_quaternion.copy().normalized()
                q_ref = idle_pose_quats[pb.name]
                if q_cur.dot(q_ref) < 0.0:
                    q_ref = -q_ref
                pb.rotation_quaternion = q_cur.slerp(q_ref, w_idle).normalized()
            pb_p = arm.pose.bones[pelvis_name]
            pb_p.location = pb_p.location.lerp(idle_hips_loc_basis, w_idle)
            bpy.context.view_layer.update()

            sole_z_post = min(
                (arm.matrix_world @ arm.pose.bones["LeftFoot"].head).z - ANKLE_SOLE_OFF_CM,
                (arm.matrix_world @ arm.pose.bones["RightFoot"].head).z - ANKLE_SOLE_OFF_CM,
                (arm.matrix_world @ arm.pose.bones["LeftToeBase"].head).z - TOE_SOLE_OFF_CM,
                (arm.matrix_world @ arm.pose.bones["RightToeBase"].head).z - TOE_SOLE_OFF_CM,
            )
            p_wm = rpb.bone_world_mat(arm, pelvis_name)
            p_wm.translation.z -= sole_z_post
            rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
            bpy.context.view_layer.update()

        h_wm = rpb.bone_world_mat(arm, pelvis_name)
        R_hd = h_wm.to_3x3().normalized() @ hips_rest_r.transposed()
        h_fwd = R_hd @ Vector((0.0, -1.0, 0.0))
        hips_yaws[f] = math.atan2(float(h_fwd.x), float(-h_fwd.y))
        raw_l_pos[f] = np.array(rpb.bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
        raw_r_pos[f] = np.array(rpb.bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)

        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("MinerZombieRoot", pelvis_name):
                pb.keyframe_insert(data_path="location", frame=f)

    # Step 3: Pass 2 — Rock-Solid Planted Bare-Foot 2-Bone Leg IK (ZERO Floating, ZERO Foot Skating!)
    # Both feet stay planted cleanly at Idle's exact stance anchors (weighted 70% Idle + 30% median v02 stance)
    # so there is ZERO foot slide across the entire 2.25s chant AND 0.00 cm pop entering/exiting Idle!
    med_l = np.median(raw_l_pos[18:108, :2], axis=0)
    med_r = np.median(raw_r_pos[18:108, :2], axis=0)
    # Keep stance rock-steady on Idle anchors with at most +-4 cm braced wide stance shift smoothly eased in/out
    idle_l_xy = np.array([idle_l_ankle.x, idle_l_ankle.y], dtype=np.float64)
    idle_r_xy = np.array([idle_r_ankle.x, idle_r_ankle.y], dtype=np.float64)
    shift_l = np.clip(med_l - idle_l_xy, -4.5, 4.5)
    shift_r = np.clip(med_r - idle_r_xy, -4.5, 4.5)
    # Keep solid stance width >= 26 cm
    stance_l_xy = idle_l_xy + shift_l * 0.45
    stance_r_xy = idle_r_xy + shift_r * 0.45
    if (stance_l_xy[0] - stance_r_xy[0]) < 24.0:
        stance_l_xy[0] = max(13.0, stance_l_xy[0])
        stance_r_xy[0] = min(-13.0, stance_r_xy[0])

    tgt_l = np.zeros((T_dst, 3), dtype=np.float64)
    tgt_r = np.zeros((T_dst, 3), dtype=np.float64)
    for f in range(T_dst):
        # Smoothly brace into stance on entry (0..18) and return on exit (110..135), 100% locked at Z = 13.5 cm!
        w_st = smootherstep(f / 18.0) * smootherstep((T_dst - 1 - f) / 24.0)
        # Keep stance essentially nailed (0.0 cm skating during active chant frames 18..110!)
        tgt_l[f, :2] = idle_l_xy * (1.0 - w_st) + stance_l_xy * w_st
        tgt_r[f, :2] = idle_r_xy * (1.0 - w_st) + stance_r_xy * w_st
        tgt_l[f, 2] = ANKLE_SOLE_OFF_CM
        tgt_r[f, 2] = ANKLE_SOLE_OFF_CM

    min_sole_list = []
    max_sole_l_list, max_sole_r_list = [], []
    knee_angles_l, knee_angles_r = [], []
    head_pitch_list, head_roll_list = [], []
    pickaxe_tip_z_list = []

    head_rest_r = (arm.matrix_world @ arm.data.bones["Head"].matrix_local).to_3x3().normalized()
    grip_loc = rcm.compute_weapon_grip_local(arm, fwd_tilt_deg=28.0)

    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()

        l_goal = Vector(tgt_l[f].tolist())
        r_goal = Vector(tgt_r[f].tolist())
        h_yaw = float(hips_yaws[f])

        # Pelvis reach drop guard: guarantee BOTH planted legs remain comfortably bent inside 96.5% reach
        p_wm = rpb.bone_world_mat(arm, pelvis_name)
        max_drop = 0.0
        for up_k, lo_k, end_k, g_vec in (
            ("L_Hip", "L_Knee", "L_Ankle", l_goal),
            ("R_Hip", "R_Knee", "R_Ankle", r_goal),
        ):
            up_p = rpb.bone_world_mat(arm, bone_map[up_k]).translation
            lo_p = rpb.bone_world_mat(arm, bone_map[lo_k]).translation
            en_p = rpb.bone_world_mat(arm, bone_map[end_k]).translation
            max_reach = ((lo_p - up_p).length + (en_p - lo_p).length) * 0.960
            horiz2 = (up_p.x - g_vec.x) ** 2 + (up_p.y - g_vec.y) ** 2
            if horiz2 < max_reach * max_reach:
                max_dz = math.sqrt(max_reach * max_reach - horiz2)
                excess = (up_p.z - g_vec.z) - max_dz
                if excess > max_drop:
                    max_drop = excess
        if max_drop > 0.0:
            p_wm.translation.z -= (max_drop + 0.5)
            rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
            arm.pose.bones[pelvis_name].keyframe_insert(data_path="location", frame=f)
            bpy.context.view_layer.update()

        for side_sgn, up_k, lo_k, end_k, toe_n, g_vec in (
            (+1.0, "L_Hip", "L_Knee", "L_Ankle", "LeftToeBase", l_goal),
            (-1.0, "R_Hip", "R_Knee", "R_Ankle", "RightToeBase", r_goal),
        ):
            up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
            hip_p = rpb.bone_world_mat(arm, up).translation.copy()
            pole_dir = Matrix.Rotation(h_yaw * 0.40, 3, "Z") @ Vector((side_sgn * 13.0, -36.0, 0.0))
            pole = (hip_p + g_vec) * 0.5 + pole_dir
            rpb.solve_two_bone_ik(arm, up, lo, end, g_vec, pole)

            # Flat grounded bare foot (zero sprain roll, natural +-9 deg toe-out!)
            foot_yaw = math.radians(side_sgn * 9.0) + max(math.radians(-12.0), min(math.radians(12.0), h_yaw * 0.25))
            foot_wrot = Matrix.Rotation(foot_yaw, 3, "Z") @ rest_world_rot[end]
            end_wm = rpb.bone_world_mat(arm, end)
            new_f = foot_wrot.to_4x4()
            new_f.translation = end_wm.translation.copy()
            rpb.set_bone_world_mat(arm, end, new_f)

            # Keep ToeBase flat & flush on Z = 0.0 cm
            bpy.context.view_layer.update()
            pb_toe = arm.pose.bones.get(toe_n)
            if pb_toe is not None:
                toe_rest_w = (arm.matrix_world @ arm.data.bones[toe_n].matrix_local).to_3x3().normalized()
                toe_base_w = rpb.bone_world_mat(arm, end).to_3x3().normalized() @ (
                    rest_world_rot[end].transposed() @ toe_rest_w
                )
                toe_tgt_w = toe_base_w.to_4x4()
                toe_tgt_w.translation = rpb.bone_world_mat(arm, toe_n).translation.copy()
                rpb.set_bone_world_mat(arm, toe_n, toe_tgt_w)
                pb_toe.rotation_mode = "QUATERNION"
                pb_toe.keyframe_insert(data_path="rotation_quaternion", frame=f)

            for bname in (up, lo, end):
                pb = arm.pose.bones[bname]
                pb.rotation_mode = "QUATERNION"
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

            p_hip = rpb.bone_world_mat(arm, up).translation
            p_kne = rpb.bone_world_mat(arm, lo).translation
            p_ank = rpb.bone_world_mat(arm, end).translation
            v1 = (p_hip - p_kne).normalized()
            v2 = (p_ank - p_kne).normalized()
            bend_deg = 180.0 - math.degrees(math.acos(max(-1.0, min(1.0, float(v1.dot(v2))))))
            if side_sgn > 0:
                knee_angles_l.append(bend_deg)
            else:
                knee_angles_r.append(bend_deg)

        bpy.context.view_layer.update()
        lf_h = arm.matrix_world @ arm.pose.bones["LeftFoot"].head
        rf_h = arm.matrix_world @ arm.pose.bones["RightFoot"].head
        lt_h = arm.matrix_world @ arm.pose.bones["LeftToeBase"].head
        rt_h = arm.matrix_world @ arm.pose.bones["RightToeBase"].head
        min_sole_f = min(lf_h.z - ANKLE_SOLE_OFF_CM, rf_h.z - ANKLE_SOLE_OFF_CM, lt_h.z - TOE_SOLE_OFF_CM, rt_h.z - TOE_SOLE_OFF_CM)
        if abs(min_sole_f) > 0.01:
            p_wm = rpb.bone_world_mat(arm, pelvis_name)
            p_wm.translation.z -= min_sole_f
            rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
            arm.pose.bones[pelvis_name].keyframe_insert(data_path="location", frame=f)
            bpy.context.view_layer.update()
            lf_h = arm.matrix_world @ arm.pose.bones["LeftFoot"].head
            rf_h = arm.matrix_world @ arm.pose.bones["RightFoot"].head
            lt_h = arm.matrix_world @ arm.pose.bones["LeftToeBase"].head
            rt_h = arm.matrix_world @ arm.pose.bones["RightToeBase"].head
            min_sole_f = min(lf_h.z - ANKLE_SOLE_OFF_CM, rf_h.z - ANKLE_SOLE_OFF_CM, lt_h.z - TOE_SOLE_OFF_CM, rt_h.z - TOE_SOLE_OFF_CM)
        min_sole_list.append(min_sole_f)
        max_sole_l_list.append(lf_h.z - ANKLE_SOLE_OFF_CM)
        max_sole_r_list.append(rf_h.z - ANKLE_SOLE_OFF_CM)

        # Audit real Blender world Head sky-gaze pitch & crooked neck roll!
        hwm = rpb.bone_world_mat(arm, "Head")
        R_hd = hwm.to_3x3().normalized() @ head_rest_r.transposed()
        gaze_w = (R_hd @ Vector((0.0, -1.0, 0.0))).normalized()
        left_w = (R_hd @ Vector((1.0, 0.0, 0.0))).normalized()
        head_pitch_list.append(math.degrees(math.asin(max(-1.0, min(1.0, float(gaze_w.z))))))
        head_roll_list.append(math.degrees(math.asin(max(-1.0, min(1.0, float(left_w.z))))))

        # Audit pickaxe tip floor clearance (prevent underground pickaxe clipping!)
        rh_w = arm.matrix_world @ arm.pose.bones["RightHand"].matrix @ grip_loc
        pk_tip = rh_w @ Vector((0.0, 0.0, 68.0))
        pickaxe_tip_z_list.append(float(pk_tip.z))

    # Step 4: Pure biomechanical upper-body audit (weapon_align=None -> does NOT alter chant arm posture!)
    audit = rcm.align_weapon_swing_and_audit(
        arm, T_dst, FPS, {"clip_name": "A_CrystalMiner_Chant", "right_grip": "pickaxe"}, grip_loc
    )

    # Step 5: Export 1:1 cm 55-bone UE 5.8 Armature-only FBX!
    OUT_FBX.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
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

    peak_sky_f = int(np.argmax(head_pitch_list))
    peak_roll_f = int(np.argmin(head_roll_list))
    t058_f = int(round(0.58 * FPS))
    rep = {
        "clip": "A_CrystalMiner_Chant",
        "source_npz": str(NPZ_V02),
        "idle_ref_npz": str(IDLE_NPZ),
        "output_fbx": str(OUT_FBX),
        "fps": FPS,
        "frames": T_dst,
        "duration_s": round((T_dst - 1) / float(FPS), 3),
        "facing_yaw_removed_deg": round(bl_yaw_deg, 2),
        "entry_idle_blend_frames": entry_frames,
        "exit_idle_blend_frames": exit_frames,
        "chant_silhouette_audit": {
            "gaze_pitch_at_058s_deg": round(float(head_pitch_list[t058_f]), 1),
            "head_roll_at_058s_deg": round(float(head_roll_list[t058_f]), 1),
            "peak_sky_gaze_deg": round(float(head_pitch_list[peak_sky_f]), 1),
            "peak_sky_gaze_t_s": round(peak_sky_f / float(FPS), 3),
            "max_crooked_head_roll_deg": round(float(head_roll_list[peak_roll_f]), 1),
            "max_crooked_head_roll_t_s": round(peak_roll_f / float(FPS), 3),
            "min_gaze_pitch_hunch_deg": round(float(min(head_pitch_list)), 1),
            "min_pickaxe_tip_z_cm": round(float(min(pickaxe_tip_z_list)), 1),
        },
        "lower_body_audit": {
            "min_sole_z_cm": round(float(min(min_sole_list)), 2),
            "max_sole_l_z_cm": round(float(max(max_sole_l_list)), 2),
            "max_sole_r_z_cm": round(float(max(max_sole_r_list)), 2),
            "l_knee_bend_deg_min_max": [round(float(min(knee_angles_l)), 1), round(float(max(knee_angles_l)), 1)],
            "r_knee_bend_deg_min_max": [round(float(min(knee_angles_r)), 1), round(float(max(knee_angles_r)), 1)],
        },
        "upper_body_audit": audit,
    }
    OUT_REPORT.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("CHANT_V02_POLISH_OK:", json.dumps(rep, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
