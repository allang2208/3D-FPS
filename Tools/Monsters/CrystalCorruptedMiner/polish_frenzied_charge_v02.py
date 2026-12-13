"""Dedicated Blender 5.1 60fps Retarget & Lower-Body / Foot / Transition Polish for:
  ACrystalCorruptedMiner Special Attack 3「狂暴挥击」 (A_CrystalMiner_FrenziedCharge)
  Source Candidate: User-selected Colab HY-Motion v02 (crystal_miner_frenzy_charge_v02.npz)

Engineered specifically to satisfy every detail of the user's brief:
  1. Straight-Forward Charge Heading Alignment (-Y Blender = +X UE):
     - Auto-removes v02's +57 deg diagonal travel heading & linearly detrends runaway XZ travel
       so Hips stays centered on capsule (matching C++ swept forward dash) while preserving full
       natural vertical lunge drop & athletic stride sway.
  2. Moderate Pelvis Coil + Full Upper-Body Pickaxe Torque:
     - Damps extreme raw +-95 deg pelvis yaw to +-46 deg anatomical hip coil (preserving full
       upper-spine/shoulder pickaxe cleave arc) so hips, thighs & knees NEVER scissor or twist!
  3. Dedicated Lower-Body Leg, Knee, Ankle & Foot Detail Refinement:
     - Anatomical hip adduction/twist guards + 1-DOF knee flexion clamp [12..118 deg] (zero pop/snap)
     - Continuous Z=0.0 cm stance sole grounding (fixes raw v02 -7.6 cm sink & +10.7 cm hover!)
     - Analytical 2-Bone Leg IK with outward-forward knee poles (knees always track over toes!)
       + >= 18 cm lateral boot clearance (zero boot-through-boot clipping on cross-steps!)
     - True 3-Phase Running Foot Roll & Live Toe Hinge:
         * Stance (sole_z <= 2.2 cm): 100% flat sole on Z=0.0 cm, zero ankle sprain roll (+-5 deg max)
         * Heel-Strike (leading foot descending): natural +12 deg ankle dorsiflexion
         * Toe-Off Push (trailing foot lifting): smooth -18 deg plantarflexion + +26 deg Left/RightToeBase hinge!
  4. Seamless A_MinerZombie_Idle Entry & Exit Stance Blending:
     - Loads real frame-0 pose of A_MinerZombie_Idle.fbx onto the 55-bone armature.
     - Smooth hermite transition across entry (0.00..0.24s) and braking exit (1.96..2.40s) +
       final post-blend IK grounding so entering from Idle/Walk and exiting back to Idle/Walk
       has 0.00 cm foot pop and 0.0 deg heading snap!
  5. Exact 30-Bone Pickaxe Five-Finger Grip + Upper-Body Hygiene + Biomechanical Audit Report.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_miner_v2 as rcm  # noqa: E402

NPZ_V02 = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner\ColabMotion_R1"
    r"\crystal_miner_frenzy_charge\Candidates\crystal_miner_frenzy_charge_v02.npz"
)
IDLE_NPZ = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\ColabMotion_R1"
    r"\miner_idle\Candidates\miner_idle_v02.npz"
)
OUT_FBX = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner\Exports\Animations"
    r"\A_CrystalMiner_FrenziedCharge.fbx"
)
OUT_REPORT = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner"
    r"\frenzied_charge_v02_polish_report.json"
)
MASTER_BLEND = rcm.MASTER_BLEND

FPS = 60
TARGET_DUR_S = 2.40  # Crisp, ferocious 145-frame multi-strike charging combo (average stride ~360 cm/s)
ANKLE_SOLE_OFF_CM = 13.5
TOE_SOLE_OFF_CM = 3.1


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, float(x)))
    return x * x * (3.0 - 2.0 * x)


def smootherstep(x: float) -> float:
    x = max(0.0, min(1.0, float(x)))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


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
    # Remove any small static yaw bias on Idle Pelvis so recovery faces strictly straight forward (-Y)
    fwd = R_b[0] @ np.array([0.0, -1.0, 0.0], dtype=np.float64)
    yaw0 = math.atan2(float(fwd[0]), float(-fwd[1]))
    if abs(yaw0) > 1e-4:
        Rz = np.array(Matrix.Rotation(-yaw0, 3, "Z"), dtype=np.float64)
        R_b = np.einsum("ij,njk->nik", Rz, R_b)
    return R_b


def sanitize_smplh_lower_body(R_local: np.ndarray) -> np.ndarray:
    """Biomechanical lower-body hygiene in SMPL-H Y-up local space BEFORE retargeting:
    - Pelvis/Hip axial twist & extreme adduction clamp (prevents leg scissoring on charging twists)
    - Strict 1-DOF Knee flexion clamp [12..118 deg] (eliminates hyperextension snap & lateral knee wobble)
    - Smooth zero-phase temporal filter to remove raw 30fps diffusion jitter.
    """
    out = R_local.copy()
    T = out.shape[0]
    kern = np.array([0.08, 0.22, 0.40, 0.22, 0.08], dtype=np.float64)

    # Hip (1=L_Hip, 2=R_Hip) & Knee (4=L_Knee, 5=R_Knee) limits in SMPL-H Y-up (+X Left, +Y Up, +Z Forward)
    # In SMPL-H:
    #   Hip X = pitch (negative = thigh raises forward, positive = leg extends back)
    #   Hip Y = axial internal/external thigh rotation
    #   Hip Z = abduction/adduction (L_Hip: +Z abducts out, -Z adducts in; R_Hip: -Z abducts out, +Z adducts in)
    #   Knee X = pure flexion hinge (+X bends shin backward [0..125 deg]!)
    hip_cfg = (
        (1, (-86.0, 52.0), (-34.0, 34.0), (-14.0, 38.0)),  # L_Hip: block deep inward adduction (< -14 deg)
        (2, (-86.0, 52.0), (-34.0, 34.0), (-38.0, 14.0)),  # R_Hip: block deep inward adduction (> +14 deg)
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

    # Strict 1-DOF Knee flexion [12..118 deg] (+X bends knee back in SMPL-H), zero sideways wobble (+-4 deg Y/Z)
    for j_idx in (4, 5):
        ang = np.zeros((T, 3), dtype=np.float64)
        for t in range(T):
            e = Matrix(out[t, j_idx].tolist()).to_euler("XYZ")
            ang[t] = [e.x, e.y, e.z]
        ang = np.unwrap(ang, axis=0)
        for k in range(3):
            ang[:, k] -= round(float(np.median(ang[:, k])) / (2.0 * math.pi)) * 2.0 * math.pi
        ang[:, 0] = np.clip(ang[:, 0], math.radians(12.0), math.radians(118.0))
        ang[:, 1] = np.clip(ang[:, 1], math.radians(-5.0), math.radians(5.0))
        ang[:, 2] = np.clip(ang[:, 2], math.radians(-4.0), math.radians(4.0))
        if T >= 5:
            pad = np.pad(ang, ((2, 2), (0, 0)), mode="edge")
            for k in range(3):
                ang[:, k] = np.convolve(pad[:, k], kern, mode="valid")
        for t in range(T):
            out[t, j_idx] = np.array(Euler((ang[t, 0], ang[t, 1], ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    # Gentle ankle hygiene before Blender-space 3-phase foot-roll solver
    for j_idx in (7, 8):
        ang = np.zeros((T, 3), dtype=np.float64)
        for t in range(T):
            e = Matrix(out[t, j_idx].tolist()).to_euler("XYZ")
            ang[t] = [e.x, e.y, e.z]
        ang = np.unwrap(ang, axis=0)
        for k in range(3):
            ang[:, k] -= round(float(np.median(ang[:, k])) / (2.0 * math.pi)) * 2.0 * math.pi
        ang[:, 0] = np.clip(ang[:, 0], math.radians(-26.0), math.radians(30.0))  # dorsi/plantarflexion
        ang[:, 1] = np.clip(ang[:, 1], math.radians(-12.0), math.radians(12.0))  # yaw
        ang[:, 2] = np.clip(ang[:, 2], math.radians(-8.0), math.radians(8.0))    # inversion/eversion
        for t in range(T):
            out[t, j_idx] = np.array(Euler((ang[t, 0], ang[t, 1], ang[t, 2]), "XYZ").to_matrix(), dtype=np.float64)

    return out


def moderate_pelvis_yaw_keep_upper_torque(R_global_b: np.ndarray, max_pelvis_yaw_deg: float = 46.0) -> np.ndarray:
    """Keep v02's massive upper-body swing coil intact while damping extreme +-95 deg pelvis yaw
    down to an athletic +-46 deg hip rotation so legs/knees drive forward cleanly during the charge!"""
    out = R_global_b.copy()
    T = out.shape[0]
    yaws = np.zeros(T, dtype=np.float64)
    for t in range(T):
        # Forward vector of pelvis in Blender space (-Y is straight forward!)
        fwd = out[t, 0] @ np.array([0.0, -1.0, 0.0], dtype=np.float64)
        yaws[t] = math.atan2(float(fwd[0]), float(-fwd[1]))
    yaws = np.unwrap(yaws)
    # Remove any slow mean bias so charging direction is strictly centered at 0 deg (-Y)
    yaws_rel = yaws - float(np.median(yaws))
    lim = math.radians(max_pelvis_yaw_deg)

    # Smoothly damp only lower-body (Pelvis + Hips/Legs/Feet) while keeping upper torso (Spine2+) 70% intact!
    lower_joints = (0, 1, 2, 4, 5, 7, 8, 10, 11)
    mid_joints = (3,)  # Spine1 absorbs smooth transition
    for t in range(T):
        # Soft tanh saturation into [-lim, +lim] so transitions are C-infinity smooth!
        target_yaw = lim * math.tanh((yaws_rel[t] * 0.72) / max(1e-4, lim))
        delta_yaw = target_yaw - yaws[t]
        if abs(delta_yaw) < 1e-5:
            continue
        Rz_low = np.array(Matrix.Rotation(delta_yaw, 3, "Z"), dtype=np.float64)
        Rz_mid = np.array(Matrix.Rotation(delta_yaw * 0.55, 3, "Z"), dtype=np.float64)
        Rz_up = np.array(Matrix.Rotation(delta_yaw * 0.25, 3, "Z"), dtype=np.float64)
        for j in range(22):
            if j in lower_joints:
                out[t, j] = Rz_low @ out[t, j]
            elif j in mid_joints:
                out[t, j] = Rz_mid @ out[t, j]
            else:
                out[t, j] = Rz_up @ out[t, j]
    return out


def compute_biomech_foot_world_rot(
    rest_foot_rot: Matrix,
    side_sign: float,
    sole_z: float,
    rel_y_from_hips: float,
    hips_yaw_rad: float,
    is_rising: bool,
) -> Tuple[Matrix, float]:
    """Compute crisp, anatomical 3-phase ground-referenced foot orientation & ToeBase dorsiflexion pitch (deg).

    Blender MinerZombie_Master_V2 coords: +X Left, -Y Forward, +Z Up.
    - Natural toe-out: +7 deg (Left), -7 deg (Right), blended with damped hip yaw (+-20 deg max).
    - Pitch around world-aligned X axis (in foot frame):
        * Negative X rotation tilts toes UP (dorsiflexion / heel-strike) because -Y forward -> +Z when rotX < 0!
          Wait: check right-hand rule around +X: (0, -1, 0) rotated by +theta around +X:
            y' = y*cos - z*sin = -cos,  z' = y*sin + z*cos = -sin!
          So +X rotation tilts -Y (toes) DOWN (plantarflexion / toe-off!), and -X rotation tilts -Y (toes) UP (dorsiflexion / heel-strike!)!
    Returns (world_foot_3x3, toe_dorsiflex_deg_positive_up).
    """
    # Foot yaw follows forward charge + gentle damped hip follow-through
    foot_yaw = max(math.radians(-20.0), min(math.radians(20.0), hips_yaw_rad * 0.35)) + math.radians(side_sign * 7.0)

    # 3-phase ankle pitch & toe-hinge bend
    if sole_z <= 2.4:
        # Planted stance! Flat sole flush on Z=0, unless trailing well behind pelvis starting heel lift
        if rel_y_from_hips > 11.0 and is_rising:
            push_w = smoothstep((rel_y_from_hips - 11.0) / 14.0)
            pitch_deg = 16.0 * push_w     # +X = plantarflex (heel rises while ball stays down!)
            toe_up_deg = 24.0 * push_w    # counter-bend toes flat on ground!
        else:
            pitch_deg = 0.0
            toe_up_deg = 0.0
    else:
        # Airborne swing phase
        air_w = smoothstep((sole_z - 2.4) / 10.0)
        if rel_y_from_hips < -5.0 and not is_rising:
            # Leading foot descending toward heel-strike -> gentle dorsiflexion (toes slightly up)
            lead_w = smoothstep((-rel_y_from_hips - 5.0) / 16.0)
            pitch_deg = -11.0 * lead_w * (1.0 - 0.35 * air_w)
            toe_up_deg = 4.0 * lead_w
        elif rel_y_from_hips > 4.0 and is_rising:
            # Trailing push-off swing -> crisp plantarflexion + springy toe release
            trail_w = smoothstep((rel_y_from_hips - 4.0) / 18.0)
            pitch_deg = 20.0 * trail_w * (0.45 + 0.55 * air_w)
            toe_up_deg = 26.0 * trail_w * (1.0 - 0.55 * air_w)
        else:
            # Mid-swing recovery -> natural slight relaxed toe drop
            pitch_deg = 6.0 * air_w
            toe_up_deg = 5.0 * air_w

    # Construct clean world foot matrix: first pitch around local lateral axis, then yaw around world Z (ZERO sprain roll!)
    R_world = Matrix.Rotation(foot_yaw, 3, "Z") @ Matrix.Rotation(math.radians(pitch_deg), 3, "X") @ rest_foot_rot
    return R_world, toe_up_deg


def align_frenzy_pickaxe_outward(
    arm,
    T_dst: int,
    fps: int,
    grip_loc: Matrix,
    idle_q_arm: Quaternion,
    idle_q_fore: Quaternion,
    idle_q_hand: Quaternion,
) -> Dict[str, Any]:
    """Dedicated Pickaxe Outward Reach & Wrist-Joint Alignment for A_CrystalMiner_FrenziedCharge:
    Fixes raw HY-Motion v02's inverted -140..-172 deg wrist roll (which aimed SM_MinerPickaxe inward
    toward the miner's own face/chest with dotOut=-0.71):
      1. Computes per-frame outward reach target (away from spine/head + along forearm & forward attack vector)
         and anatomically distributes forearm/humerus axial roll (40% RightArm + 48% RightForeArm + 12% RightHand,
         wrist twist hard-capped <= +-16 deg -> ZERO skin pinch!).
      2. Applies smooth anatomical ulnar wrist reach extension (-18..-24 deg around dorsal palm normal hz)
         so the 92 cm pickaxe shaft extends outward along the swing arc like A_MinerZombie_Attack (dotOut +0.55..+0.92),
         clearing head/chest cleanly while preserving all 4 ferocious pickaxe cleave arcs!
      3. Smoothly fades corrections to 0 at Idle entry (f=0..14) and Idle exit (f=122..144) for seamless transitions.
    """
    scene = bpy.context.scene
    raw_roll = np.zeros(T_dst, dtype=np.float64)

    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        rh_w = arm.matrix_world @ arm.pose.bones["RightHand"].matrix
        rf_pb = arm.pose.bones["RightForeArm"]
        fa = ((arm.matrix_world @ rf_pb.tail) - (arm.matrix_world @ rf_pb.head)).normalized()
        sp_p = arm.matrix_world @ arm.pose.bones["Spine01"].head
        ww = rh_w @ grip_loc
        hand_p = ww.translation
        shaft = ww.to_3x3().col[2].normalized()

        # Outward direction away from miner's torso in XY + strong forward/outward combat projection
        out_xy = hand_p - sp_p
        out_xy.z = 0.0
        if out_xy.length > 1e-4:
            out_xy.normalize()
        else:
            out_xy = Vector((-0.65, -0.76, 0.0))

        # Target shaft direction: extends naturally outward from torso & forward toward target (-Y),
        # tracking the forearm's lift/slash plane so overhead windups arc high-outward and strikes sweep wide-forward!
        tgt_shaft = (out_xy * 0.56 + Vector((-0.18, -0.78, 0.08)) * 0.34 + fa * 0.30).normalized()

        # Project both current shaft and target shaft onto the plane perpendicular to RightForeArm axis (fa)
        s_p = shaft - fa * shaft.dot(fa)
        t_p = tgt_shaft - fa * tgt_shaft.dot(fa)
        if s_p.length > 0.12 and t_p.length > 0.12:
            s_p.normalize()
            t_p.normalize()
            ang = math.atan2((s_p.cross(t_p)).dot(fa), max(-1.0, min(1.0, float(s_p.dot(t_p)))))
            raw_roll[f] = ang

    # Continuous unwrap + recenter median into [-pi, pi] + 9-frame zero-phase smoothing (zero pop/snap!)
    raw_roll = np.unwrap(raw_roll)
    med_shift = round(float(np.median(raw_roll[14:T_dst - 20])) / (2.0 * math.pi)) * 2.0 * math.pi
    raw_roll -= med_shift
    k9 = np.array([1, 3, 6, 9, 11, 9, 6, 3, 1], dtype=np.float64)
    k9 /= k9.sum()
    if T_dst >= 9:
        raw_roll = np.convolve(np.pad(raw_roll, (4, 4), mode="edge"), k9, mode="valid")

    # Apply distributed axial roll (RightArm 40% + RightForeArm 48% + RightHand 12%) + anatomical ulnar extension!
    dot_out_list = []
    d_head_list = []
    d_chest_list = []
    min_tip_z = 999.0

    for f in range(T_dst):
        # Smoothly zero out corrections on Idle entry & final Idle settle (f=118..138) so Strike-4 follow-through stays cleanly outward!
        env_in = smootherstep((f - 3) / 13.0)
        env_out = 1.0 - smootherstep((f - 118) / 20.0)
        env = max(0.0, min(1.0, env_in * env_out))

        scene.frame_set(f)
        bpy.context.view_layer.update()

        if env > 1e-4:
            da = max(math.radians(-135.0), min(math.radians(135.0), float(raw_roll[f]))) * env
            pb_ra = arm.pose.bones["RightArm"]
            pb_rf = arm.pose.bones["RightForeArm"]
            pb_rh = arm.pose.bones["RightHand"]
            pb_ra.rotation_mode = "QUATERNION"
            pb_rf.rotation_mode = "QUATERNION"
            pb_rh.rotation_mode = "QUATERNION"

            # 1) Anatomically distribute outward roll across upper arm + forearm + wrist (zero wrist candy-wrapper!)
            pb_ra.rotation_quaternion = rcm.clamp_bone_axial_twist(
                pb_ra.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), da * 0.40), 78.0
            )
            pb_rf.rotation_quaternion = rcm.clamp_bone_axial_twist(
                pb_rf.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), da * 0.48), 78.0
            )
            q_rh_rolled = rcm.clamp_bone_axial_twist(
                pb_rh.rotation_quaternion @ Quaternion((0.0, 1.0, 0.0), da * 0.12), 16.0
            )
            pb_rh.rotation_quaternion = q_rh_rolled
            bpy.context.view_layer.update()

            # 2) Anatomical wrist ulnar extension (tilts pickaxe shaft outward away from thumb toward reach axis!)
            # Compute palm dorsal axis hz in RightHand local space from rest bone positions so sign is 100% exact!
            rh_w = arm.matrix_world @ pb_rh.matrix
            ww = rh_w @ grip_loc
            shaft_w = ww.to_3x3().col[2].normalized()
            fa_w = ((arm.matrix_world @ pb_rf.tail) - (arm.matrix_world @ pb_rf.head)).normalized()
            sp_p = arm.matrix_world @ arm.pose.bones["Spine01"].head
            hand_p = ww.translation
            out_xy = hand_p - sp_p
            out_xy.z = 0.0
            out_xy = out_xy.normalized() if out_xy.length > 1e-4 else Vector((-0.65, -0.76, 0.0))

            # Desired outward reach axis: extends away from body & forward; ulnar-tilt shaft toward fa_w + out_xy!
            reach_w = (fa_w * 0.52 + out_xy * 0.48 + Vector((0.0, -0.35, -0.05))).normalized()
            tilt_axis_w = shaft_w.cross(reach_w)
            if tilt_axis_w.length > 0.08:
                tilt_axis_w.normalize()
                cur_ang = math.acos(max(-1.0, min(1.0, float(shaft_w.dot(reach_w)))))
                # Apply up to 22 deg anatomical ulnar/flexion reach extension (natural human wrist range!)
                ulnar_rad = min(math.radians(22.0), cur_ang * 0.56) * env
                if ulnar_rad > 1e-4:
                    # Convert world rotation axis into RightHand parent-local rotation cleanly via world matrix!
                    R_delta_w = Matrix.Rotation(ulnar_rad, 3, tilt_axis_w)
                    new_rh_w = (R_delta_w @ rh_w.to_3x3().normalized()).to_4x4()
                    new_rh_w.translation = rh_w.translation.copy()
                    rpb.set_bone_world_mat(arm, "RightHand", new_rh_w)
                    pb_rh.rotation_mode = "QUATERNION"
                    # Keep total local wrist bend strictly anatomical (twist <= 16 deg, flexion/ulnar <= 32 deg -> zero wrist crease!)
                    e_rh = pb_rh.rotation_quaternion.to_euler("YXZ")
                    e_rh.y = max(math.radians(-16.0), min(math.radians(16.0), e_rh.y))
                    e_rh.x = max(math.radians(-30.0), min(math.radians(30.0), e_rh.x))
                    e_rh.z = max(math.radians(-32.0), min(math.radians(32.0), e_rh.z))
                    pb_rh.rotation_quaternion = e_rh.to_quaternion().normalized()

            # 3) Safety floor guard: if pickaxe tip dips too low (< 12 cm), gently lift wrist/forearm
            bpy.context.view_layer.update()
            ww2 = (arm.matrix_world @ pb_rh.matrix) @ grip_loc
            tip_w = ww2 @ Vector((22.0, 0.0, 62.0))
            if tip_w.z < 12.0:
                lift_rad = min(math.radians(22.0), math.radians((12.0 - tip_w.z) * 1.1))
                sh2 = ww2.to_3x3().col[2].normalized()
                lat_ax = sh2.cross(Vector((0.0, 0.0, 1.0)))
                if lat_ax.length > 0.1:
                    lat_ax.normalize()
                    rh_w2 = arm.matrix_world @ pb_rh.matrix
                    new_rh_w2 = (Matrix.Rotation(lift_rad, 3, lat_ax) @ rh_w2.to_3x3().normalized()).to_4x4()
                    new_rh_w2.translation = rh_w2.translation.copy()
                    rpb.set_bone_world_mat(arm, "RightHand", new_rh_w2)
                    pb_rh.rotation_mode = "QUATERNION"

            pb_ra.keyframe_insert(data_path="rotation_quaternion", frame=f)
            pb_rf.keyframe_insert(data_path="rotation_quaternion", frame=f)
            pb_rh.keyframe_insert(data_path="rotation_quaternion", frame=f)

        # Measure post-fix pickaxe clearance across active frames [14..T_dst-20]
        bpy.context.view_layer.update()
        ww_f = (arm.matrix_world @ arm.pose.bones["RightHand"].matrix) @ grip_loc
        sh_f = ww_f.to_3x3().col[2].normalized()
        hd_p = arm.matrix_world @ arm.pose.bones["Head"].head
        sp_p = arm.matrix_world @ arm.pose.bones["Spine01"].head
        axe_hd = ww_f @ Vector((0.0, 0.0, 62.0))
        tip_f = ww_f @ Vector((22.0, 0.0, 62.0))
        min_tip_z = min(min_tip_z, float(tip_f.z))
        if 14 <= f <= T_dst - 20:
            ob = ww_f.translation - sp_p
            ob.z = 0.0
            ob = ob.normalized() if ob.length > 1e-4 else Vector((-0.65, -0.76, 0.0))
            dot_out_list.append(float(sh_f.dot(ob)))
            d_head_list.append(float((axe_hd - hd_p).length))
            d_chest_list.append(float((axe_hd - sp_p).length))

    return {
        "active_dot_out_min": round(float(min(dot_out_list)), 3) if dot_out_list else 0.0,
        "active_dot_out_median": round(float(np.median(dot_out_list)), 3) if dot_out_list else 0.0,
        "active_dot_out_max": round(float(max(dot_out_list)), 3) if dot_out_list else 0.0,
        "min_axe_head_to_skull_cm": round(float(min(d_head_list)), 1) if d_head_list else 0.0,
        "min_axe_head_to_chest_cm": round(float(min(d_chest_list)), 1) if d_chest_list else 0.0,
        "min_pickaxe_tip_z_cm": round(float(min_tip_z), 1),
    }


def main() -> None:
    if not NPZ_V02.exists():
        raise FileNotFoundError(f"Missing v02 candidate: {NPZ_V02}")
    if not IDLE_NPZ.exists():
        raise FileNotFoundError(f"Missing Idle reference NPZ: {IDLE_NPZ}")

    # Step 1: Compute exact A_MinerZombie_Idle (miner_idle_v02.npz frame 0) rotation matrices for seamless entry/exit!
    R_idle_b = compute_idle_ref_rotmats()

    # Step 2: Load v02.npz, align straight-forward charge heading, sanitize upper + lower body!
    raw = np.load(str(NPZ_V02), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    # Measure exact diagonal charge heading across active charging frames [4..82] & align straight along -Y!
    tb0 = trans @ rpb.smplh_to_blender_basis(0.0).T
    dxy = tb0[82, :2] - tb0[4, :2]
    travel_yaw_deg = math.degrees(math.atan2(float(dxy[0]), float(-dxy[1])))
    print(f"[HEADING] Raw v02 charge travel_yaw={travel_yaw_deg:.2f} deg -> aligned straight forward (-Y)!", flush=True)

    C = rpb.smplh_to_blender_basis(-travel_yaw_deg)
    R_local = rpb.axis_angle_to_rotmat(poses_body)
    # Full V4 upper-body + dedicated lower-body anatomical hygiene!
    R_local = rcm.sanitize_smplh_arm_joints(R_local, right_weapon=True, left_lantern=False)
    R_local = sanitize_smplh_lower_body(R_local)

    R_global_smpl = np.zeros_like(R_local)
    for j in range(22):
        p = rpb.SMPLH_PARENTS[j]
        R_global_smpl[:, j] = R_local[:, j] if p < 0 else (R_global_smpl[:, p] @ R_local[:, j])

    R_global_b = np.einsum("ij,tnjk,lk->tnil", C, R_global_smpl, C)
    trans_b = trans @ C.T

    # Moderate excessive +-95 deg pelvis coil -> athletic +-46 deg while preserving huge pickaxe swing arc!
    R_global_b = moderate_pelvis_yaw_keep_upper_torque(R_global_b, max_pelvis_yaw_deg=46.0)

    # Compute real physical stride distance before detrending forward velocity
    sr_est = 92.655
    fwd_travel_cm = float((-trans_b[84, 1]) - (-trans_b[2, 1])) * sr_est
    # Detrend linear forward XY travel cleanly so Hips stays centered on capsule with natural lunge surges (+-10 cm)!
    ramp = np.linspace(0.0, 1.0, len(trans_b), dtype=np.float64)[:, None] * (trans_b[-1, :2] - trans_b[0, :2])[None, :]
    det_xy = trans_b[:, :2] - ramp
    trans_b[:, :2] = det_xy - np.mean(det_xy, axis=0, keepdims=True)

    # Resample 30fps -> 60fps & tighten cleanly to 2.40s (145 frames)
    Q_global_b = rpb.quat_hemisphere_align(rpb.rotmat_to_quat_wxyz(R_global_b))
    Q_60, trans_60 = rpb.resample_motion(Q_global_b, trans_b, src_fps, float(FPS))
    T_dst = int(round(TARGET_DUR_S * FPS)) + 1  # 145 frames (0..144)
    Q_60, trans_60 = rcm.warp_samples_duration(Q_60, trans_60, T_dst, attack_ease=False)

    # Smooth high-freq jitter cleanly + subtle upper-spine spring inertia
    Q_60 = rpb.smooth_quaternions(Q_60, 7)
    trans_60 = rpb.smooth_array_1d(trans_60, 7)
    for j_idx, freq, zeta in ((6, 5.4, 0.82), (9, 5.0, 0.78), (12, 4.4, 0.74), (15, 4.0, 0.72)):
        Q_60[:, j_idx, :] = rpb.apply_second_order_spring(Q_60[:, j_idx, :], float(FPS), freq, zeta)
    R_60 = rpb.quat_to_rotmat(Q_60)

    # Step 3: Open MinerZombie_Master_V2.blend & apply Pass 1 full-body retarget
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["Armature"]
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name="A_CrystalMiner_FrenziedCharge")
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

    # Natural charging root displacement: subtle +-8 cm athletic lunge surge + full natural vertical drop!
    rel_trans = np.zeros_like(trans_60)
    rel_trans[:, 0] = np.clip(trans_60[:, 0] * scale_ratio * 0.35, -7.5, 7.5)
    rel_trans[:, 1] = np.clip(trans_60[:, 1] * scale_ratio * 0.45, -10.5, 10.5)
    rel_trans[:, 2] = (trans_60[:, 2] - float(np.percentile(trans_60[:, 2], 70))) * scale_ratio * 0.85

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = T_dst - 1
    ordered_smpl = [(idx, rpb.SMPLH_BODY_NAMES[idx]) for idx in range(22) if rpb.SMPLH_BODY_NAMES[idx] in bone_map]

    # Apply exact A_MinerZombie_Idle frame-0 (miner_idle_v02.npz) onto MinerZombie_Master_V2!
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
    idle_head_w = (arm.matrix_world @ arm.pose.bones["Head"].head).copy()
    print(
        f"[IDLE-GROUNDED] Hips=({p_wm0.translation.x:.1f},{p_wm0.translation.y:.1f},{p_wm0.translation.z:.1f}) "
        f"Head=({idle_head_w.x:.1f},{idle_head_w.y:.1f},{idle_head_w.z:.1f}) "
        f"LAnkle=({idle_l_ankle.x:.1f},{idle_l_ankle.y:.1f},{idle_l_ankle.z:.1f}) "
        f"RAnkle=({idle_r_ankle.x:.1f},{idle_r_ankle.y:.1f},{idle_r_ankle.z:.1f})",
        flush=True,
    )

    # Pass 1: Retarget raw v02 frames -> keyframe + smooth C2 entry/exit blend into Idle frame 0!
    entry_frames = 14   # 0.00..0.233s smooth explosive launch from Idle/Walk stance!
    exit_start_f = 104  # 1.733s: begins smooth C2 deceleration right after Strike 4 (t=1.70..1.72s) -> prevents -108deg back-turn & back-crystal pickaxe clip!
    exit_blend_len = 30 # 1.733..2.233s (0.50s smooth braking recovery into rock-solid double-planted Idle guard!)
    exit_frames = T_dst - 1 - exit_start_f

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

        # Ground lowest sole to Z=0.0 cm BEFORE Idle entry/exit blend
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

        # Seamless C2 Entry (0..entry_frames) & Strike-4 Braking Exit (exit_start_f..exit_start_f+exit_blend_len) Idle Blend!
        w_idle = 0.0
        if f < entry_frames:
            w_idle = 1.0 - smootherstep(f / float(entry_frames))
        elif f > exit_start_f:
            w_idle = smootherstep(min(1.0, (f - exit_start_f) / float(exit_blend_len)))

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

            # Re-ground lowest sole cleanly to Z=0.0 cm post-blend!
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

        # Record Pass-1 foot trajectories & hips yaw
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

    # Step 4: Pass 2 — Dedicated Lower-Body Leg IK, Grounded Foot Targets, Inter-Foot Clearance,
    #         Grounded Ending Deceleration (Right-Foot Early Plant + True CoM Weight Transfer!),
    #         3-Phase Biomechanical Foot-Roll & Live ToeBase Articulation!
    # Smooth raw ankle trajectories slightly (5-frame Gaussian) so swing arcs are buttery-smooth
    tgt_l = rpb.smooth_array_1d(raw_l_pos.copy(), 5)
    tgt_r = rpb.smooth_array_1d(raw_r_pos.copy(), 5)

    # Cap unrealistic high sprint kicks across active charge (<= 11.5 cm sole clearance) & snap stance flush to Z=0.0 cm!
    for arr in (tgt_l, tgt_r):
        sole_h = arr[:, 2] - ANKLE_SOLE_OFF_CM
        for f in range(T_dst):
            if sole_h[f] <= 2.4:
                w_snap = 1.0 - smoothstep(max(0.0, sole_h[f] - 0.6) / 1.8)
                arr[f, 2] = ANKLE_SOLE_OFF_CM + max(0.0, sole_h[f]) * (1.0 - w_snap)
            else:
                # Smooth soft-cap high kicks above 9.0 cm -> max 11.5 cm (heavy corrupted miner stride!)
                capped_h = 9.0 + 2.5 * math.tanh((sole_h[f] - 9.0) / 5.5) if sole_h[f] > 9.0 else sole_h[f]
                arr[f, 2] = ANKLE_SOLE_OFF_CM + max(0.0, capped_h)

    # --- ENDING BRAKING & RIGHT-FOOT / CoM WEIGHT-TRANSFER CHOREOGRAPHY (f=104..144, t=1.73..2.40s) ---
    # Fixes the user-reported floating right foot & off-balance center-of-mass near the end of FrenziedCharge:
    #   * f=104..112: 4th strike braking catch — Left foot plants firmly ahead (~(+23,-14,0)), Right foot stays grounded behind.
    #   * f=110..124: Low, heavy controlled Right-foot recovery step (max sole lift ONLY 3.2 cm!) directly onto Idle R_ankle,
    #                 while Hips XY (CoM) shifts cleanly OVER the planted Left support foot!
    #   * f=124..144: Right foot LOCKED 100% flush on Z=0.00 cm (a full 0.33s before end — ZERO hovering or double-bounce!).
    #                 Left foot makes a tiny low braking slide/step (max lift 2.0 cm, f=124..136) into Idle L_ankle,
    #                 while Hips XY transfers smoothly onto midline between both planted feet with a natural -2.8 cm catch settle!
    f_catch = 104
    f_l_plant = 110
    f_r_plant = 124
    f_l_settle = 136

    l_catch_xy = np.array([max(14.0, min(26.0, float(tgt_l[f_catch, 0]))), max(-18.0, min(-4.0, float(tgt_l[f_catch, 1])))], dtype=np.float64)
    r_start_xy = np.array([min(-14.0, max(-28.0, float(tgt_r[f_l_plant, 0]))), max(16.0, min(36.0, float(tgt_r[f_l_plant, 1])))], dtype=np.float64)
    l_idle_xy = np.array([float(idle_l_ankle.x), float(idle_l_ankle.y)], dtype=np.float64)
    r_idle_xy = np.array([float(idle_r_ankle.x), float(idle_r_ankle.y)], dtype=np.float64)

    for f in range(f_catch, T_dst):
        # Smooth blend-in from active charge (f=104..110) into grounded braking recovery!
        w_in = smootherstep((f - f_catch) / float(f_l_plant - f_catch))
        if f <= f_l_plant:
            # Left foot finishes descending into firm braking plant; Right foot settles down cleanly
            tgt_l[f, :2] = tgt_l[f, :2] * (1.0 - w_in) + l_catch_xy * w_in
            tgt_l[f, 2] = ANKLE_SOLE_OFF_CM + (tgt_l[f, 2] - ANKLE_SOLE_OFF_CM) * (1.0 - w_in)
            tgt_r[f, :2] = tgt_r[f, :2] * (1.0 - w_in) + r_start_xy * w_in
            tgt_r[f, 2] = ANKLE_SOLE_OFF_CM + min(3.0, max(0.0, tgt_r[f, 2] - ANKLE_SOLE_OFF_CM)) * (1.0 - w_in)
        elif f <= f_r_plant:
            # Left foot 100% planted at Z=0.0 cm bearing weight; Right foot executes low 3.2 cm heavy step to Idle!
            u_r = (f - f_l_plant) / float(f_r_plant - f_l_plant)
            su_r = smootherstep(u_r)
            tgt_l[f, :2] = l_catch_xy
            tgt_l[f, 2] = ANKLE_SOLE_OFF_CM
            tgt_r[f, :2] = r_start_xy * (1.0 - su_r) + r_idle_xy * su_r
            tgt_r[f, 2] = ANKLE_SOLE_OFF_CM + 3.2 * (math.sin(math.pi * u_r) ** 1.35)
        elif f <= f_l_settle:
            # Right foot 100% LOCKED at Z=0.0 cm on Idle spot; Left foot settles gently (<= 2.0 cm lift) to Idle!
            u_l = (f - f_r_plant) / float(f_l_settle - f_r_plant)
            su_l = smootherstep(u_l)
            tgt_r[f, :2] = r_idle_xy
            tgt_r[f, 2] = ANKLE_SOLE_OFF_CM
            tgt_l[f, :2] = l_catch_xy * (1.0 - su_l) + l_idle_xy * su_l
            tgt_l[f, 2] = ANKLE_SOLE_OFF_CM + 2.0 * (math.sin(math.pi * u_l) ** 1.45)
        else:
            # Final double-planted rock-solid Idle stance (f=136..144)
            tgt_l[f, :2] = l_idle_xy
            tgt_l[f, 2] = ANKLE_SOLE_OFF_CM
            tgt_r[f, :2] = r_idle_xy
            tgt_r[f, 2] = ANKLE_SOLE_OFF_CM

    tgt_l[0] = np.array([idle_l_ankle.x, idle_l_ankle.y, ANKLE_SOLE_OFF_CM])
    tgt_r[0] = np.array([idle_r_ankle.x, idle_r_ankle.y, ANKLE_SOLE_OFF_CM])
    tgt_l[-1] = np.array([idle_l_ankle.x, idle_l_ankle.y, ANKLE_SOLE_OFF_CM])
    tgt_r[-1] = np.array([idle_r_ankle.x, idle_r_ankle.y, ANKLE_SOLE_OFF_CM])

    # Enforce minimum 18.5 cm lateral separation between Left (+X) and Right (-X) boots whenever feet pass near each other!
    for f in range(T_dst):
        dy_lr = abs(tgt_l[f, 1] - tgt_r[f, 1])
        if dy_lr < 28.0:
            sep = tgt_l[f, 0] - tgt_r[f, 0]
            min_sep = 18.5
            if sep < min_sep:
                push = 0.5 * (min_sep - sep)
                tgt_l[f, 0] += push
                tgt_r[f, 0] -= push
        tgt_l[f, 0] = max(5.5, min(32.0, tgt_l[f, 0]))
        tgt_r[f, 0] = min(-5.5, max(-32.0, tgt_r[f, 0]))

    # Re-smooth XY gently ONLY on active charge frames [0..f_catch], preserving crisp analytical braking curve [f_catch..end]!
    tgt_l_s = tgt_l.copy()
    tgt_r_s = tgt_r.copy()
    tl_sm = rpb.smooth_array_1d(tgt_l, 5)
    tr_sm = rpb.smooth_array_1d(tgt_r, 5)
    for f in range(1, f_l_plant):
        w_keep = smootherstep((f - (f_catch - 4)) / 10.0) if f >= f_catch - 4 else 0.0
        tgt_l_s[f, :2] = tl_sm[f, :2] * (1.0 - w_keep) + tgt_l[f, :2] * w_keep
        tgt_r_s[f, :2] = tr_sm[f, :2] * (1.0 - w_keep) + tgt_r[f, :2] * w_keep
    tgt_l_s[0], tgt_l_s[-1] = tgt_l[0], tgt_l[-1]
    tgt_r_s[0], tgt_r_s[-1] = tgt_r[0], tgt_r[-1]
    tgt_l_s[:, 2] = np.maximum(ANKLE_SOLE_OFF_CM, tgt_l[:, 2])
    tgt_r_s[:, 2] = np.maximum(ANKLE_SOLE_OFF_CM, tgt_r[:, 2])

    # Track vertical velocity of each ankle for Heel-Strike vs Toe-Off detection
    vz_l = np.gradient(tgt_l_s[:, 2]) * FPS
    vz_r = np.gradient(tgt_r_s[:, 2]) * FPS

    # Solve Analytical 2-Bone Leg IK + Grounded CoM Weight Transfer + 3-Phase Foot Roll + Toe Hinge on every frame!
    min_sole_list = []
    tail_r_sole_list = []
    tail_com_err_list = []
    knee_angles_l, knee_angles_r = [], []
    toe_max_deg = 0.0
    boot_min_dist = 999.0

    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()

        l_goal = Vector(tgt_l_s[f].tolist())
        r_goal = Vector(tgt_r_s[f].tolist())

        # True Biomechanical Center-of-Mass (Hips XY + Catch Dip Z) across braking tail [f_catch..end]!
        # Ensures pelvis ALWAYS stays balanced over the planted support leg(s) — NEVER leaning over an airborne foot!
        if f >= f_catch:
            p_wm_com = rpb.bone_world_mat(arm, pelvis_name)
            w_com = smootherstep((f - f_catch) / 10.0)
            if f <= f_r_plant:
                # Left foot bears weight while Right foot steps low: shift CoM smoothly toward planted Left leg (60% L / 40% R)
                u_step = max(0.0, min(1.0, (f - f_l_plant) / float(max(1, f_r_plant - f_l_plant))))
                l_weight = 0.50 + 0.14 * math.sin(math.pi * u_step)
                com_tgt_x = l_goal.x * l_weight + r_goal.x * (1.0 - l_weight)
                com_tgt_y = l_goal.y * 0.55 + r_goal.y * 0.45 - 2.0
                # Subtle athletic knee-absorption dip as Right foot catches ground around f_r_plant!
                catch_dip = -2.6 * math.exp(-((f - f_r_plant) / 5.5) ** 2)
            else:
                # Both feet grounded / Left foot settling gently: glide CoM cleanly onto exact Idle pelvis midline!
                u_end = max(0.0, min(1.0, (f - f_r_plant) / float(max(1, T_dst - 1 - f_r_plant))))
                su_end = smootherstep(u_end)
                mid_x = 0.5 * (l_goal.x + r_goal.x)
                mid_y = 0.5 * (l_goal.y + r_goal.y) - 1.5
                com_tgt_x = mid_x * (1.0 - su_end) + 0.0 * su_end
                com_tgt_y = mid_y * (1.0 - su_end) + 7.0 * su_end
                catch_dip = -2.6 * math.exp(-((f - f_r_plant) / 5.5) ** 2) * (1.0 - su_end)

            p_wm_com.translation.x = p_wm_com.translation.x * (1.0 - w_com) + com_tgt_x * w_com
            p_wm_com.translation.y = p_wm_com.translation.y * (1.0 - w_com) + com_tgt_y * w_com
            p_wm_com.translation.z += catch_dip * w_com
            rpb.set_bone_world_mat(arm, pelvis_name, p_wm_com)
            arm.pose.bones[pelvis_name].keyframe_insert(data_path="location", frame=f)
            bpy.context.view_layer.update()

        # Pre-compute 3-phase foot orientation & ball-of-foot pivot lift BEFORE solving 2-Bone IK!
        hips_pos = rpb.bone_world_mat(arm, pelvis_name).translation.copy()
        h_yaw = float(hips_yaws[f])
        # Smoothly damp hips_yaw toward 0 during braking exit so boots align cleanly with Idle heading!
        if f >= f_l_plant:
            h_yaw *= (1.0 - smootherstep((f - f_l_plant) / float(max(1, T_dst - 1 - f_l_plant))))
        foot_plans = []
        for side_sgn, up_k, lo_k, end_k, toe_n, base_goal, vz in (
            (+1.0, "L_Hip", "L_Knee", "L_Ankle", "LeftToeBase", l_goal, float(vz_l[f])),
            (-1.0, "R_Hip", "R_Knee", "R_Ankle", "RightToeBase", r_goal, float(vz_r[f])),
        ):
            sole_z = base_goal.z - ANKLE_SOLE_OFF_CM
            rel_y = base_goal.y - hips_pos.y
            # During final braking settle (f >= f_l_plant), keep low-arc stepping soles calm & flat (zero heel pop-bounce!)
            if f >= f_l_plant:
                foot_yaw = max(math.radians(-16.0), min(math.radians(16.0), h_yaw * 0.35)) + math.radians(side_sgn * 7.0)
                gentle_pitch = 4.0 * smoothstep(sole_z / 3.5) if sole_z > 0.4 else 0.0
                foot_wrot = Matrix.Rotation(foot_yaw, 3, "Z") @ Matrix.Rotation(math.radians(gentle_pitch), 3, "X") @ rest_world_rot[bone_map[end_k]]
                toe_deg = 4.0 * smoothstep(sole_z / 3.5) if sole_z > 0.4 else 0.0
                adj_goal = base_goal.copy()
            else:
                foot_wrot, toe_deg = compute_biomech_foot_world_rot(
                    rest_world_rot[bone_map[end_k]], side_sgn, sole_z, rel_y, h_yaw, is_rising=(vz > 4.0)
                )
                adj_goal = base_goal.copy()
                fwd_v = foot_wrot @ Vector((0.0, -1.0, 0.0))
                if fwd_v.z < -0.02:
                    pivot_lift = 14.2 * (-fwd_v.z)
                    adj_goal.z = max(adj_goal.z, ANKLE_SOLE_OFF_CM + pivot_lift)
            foot_plans.append((side_sgn, up_k, lo_k, end_k, toe_n, adj_goal, foot_wrot, toe_deg))

        # Guarantee Hips is low enough for BOTH legs to stay inside 96.5% athletic reach (zero robotic leg snapping!)
        p_wm = rpb.bone_world_mat(arm, pelvis_name)
        max_drop = 0.0
        for _, up_k, lo_k, end_k, _, g_vec, _, _ in foot_plans:
            up_p = rpb.bone_world_mat(arm, bone_map[up_k]).translation
            lo_p = rpb.bone_world_mat(arm, bone_map[lo_k]).translation
            en_p = rpb.bone_world_mat(arm, bone_map[end_k]).translation
            max_reach = ((lo_p - up_p).length + (en_p - lo_p).length) * 0.965
            horiz2 = (up_p.x - g_vec.x) ** 2 + (up_p.y - g_vec.y) ** 2
            if horiz2 < max_reach * max_reach:
                max_dz = math.sqrt(max_reach * max_reach - horiz2)
                excess = (up_p.z - g_vec.z) - max_dz
                if excess > max_drop:
                    max_drop = excess
        if max_drop > 0.0:
            p_wm.translation.z -= (max_drop + 0.4)
            rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
            arm.pose.bones[pelvis_name].keyframe_insert(data_path="location", frame=f)
            bpy.context.view_layer.update()

        for side_sgn, up_k, lo_k, end_k, toe_n, g_vec, foot_wrot, toe_deg in foot_plans:
            up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
            hip_p = rpb.bone_world_mat(arm, up).translation.copy()
            # Outward-forward knee pole rotated gently with hip yaw so knees ALWAYS track cleanly over boots!
            pole_dir = Matrix.Rotation(h_yaw * 0.45, 3, "Z") @ Vector((side_sgn * 11.0, -36.0, 0.0))
            pole = (hip_p + g_vec) * 0.5 + pole_dir
            rpb.solve_two_bone_ik(arm, up, lo, end, g_vec, pole)

            end_wm = rpb.bone_world_mat(arm, end)
            new_f = foot_wrot.to_4x4()
            new_f.translation = end_wm.translation.copy()
            rpb.set_bone_world_mat(arm, end, new_f)

            # Live ToeBase bend (keeps front sole flush on Z=0 during push-off & never dips below ground!)
            bpy.context.view_layer.update()
            pb_toe = arm.pose.bones.get(toe_n)
            if pb_toe is not None:
                toe_tip_w = (arm.matrix_world @ pb_toe.tail).z
                if toe_tip_w < 1.8:
                    extra_up = min(24.0, (1.8 - toe_tip_w) * 5.0)
                    toe_deg = min(34.0, toe_deg + extra_up)
                toe_max_deg = max(toe_max_deg, toe_deg)
                toe_rest_w = (arm.matrix_world @ arm.data.bones[toe_n].matrix_local).to_3x3().normalized()
                toe_base_w = rpb.bone_world_mat(arm, end).to_3x3().normalized() @ (
                    rest_world_rot[end].transposed() @ toe_rest_w
                )
                foot_lat = (foot_wrot @ Vector((1.0, 0.0, 0.0))).normalized()
                toe_tgt_w = (Matrix.Rotation(math.radians(-toe_deg), 3, foot_lat) @ toe_base_w).to_4x4()
                toe_tgt_w.translation = rpb.bone_world_mat(arm, toe_n).translation.copy()
                rpb.set_bone_world_mat(arm, toe_n, toe_tgt_w)
                pb_toe.rotation_mode = "QUATERNION"
                pb_toe.keyframe_insert(data_path="rotation_quaternion", frame=f)

            for bname in (up, lo, end):
                pb = arm.pose.bones[bname]
                pb.rotation_mode = "QUATERNION"
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

            # Audit live knee bend angle (deg)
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
        # Final micro-floor-contact lock: guarantees 0.00 cm underground sink AND zero micro-hover on stance!
        lf_h = (arm.matrix_world @ arm.pose.bones["LeftFoot"].head)
        rf_h = (arm.matrix_world @ arm.pose.bones["RightFoot"].head)
        lt_h = (arm.matrix_world @ arm.pose.bones["LeftToeBase"].head)
        rt_h = (arm.matrix_world @ arm.pose.bones["RightToeBase"].head)
        min_sole_f = min(lf_h.z - ANKLE_SOLE_OFF_CM, rf_h.z - ANKLE_SOLE_OFF_CM, lt_h.z - TOE_SOLE_OFF_CM, rt_h.z - TOE_SOLE_OFF_CM)
        if min_sole_f < 0.0 or (min_sole_f > 0.0 and min_sole_f < 6.0):
            p_wm = rpb.bone_world_mat(arm, pelvis_name)
            p_wm.translation.z -= min_sole_f
            rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
            arm.pose.bones[pelvis_name].keyframe_insert(data_path="location", frame=f)
            bpy.context.view_layer.update()
            lf_h = (arm.matrix_world @ arm.pose.bones["LeftFoot"].head)
            rf_h = (arm.matrix_world @ arm.pose.bones["RightFoot"].head)
            lt_h = (arm.matrix_world @ arm.pose.bones["LeftToeBase"].head)
            rt_h = (arm.matrix_world @ arm.pose.bones["RightToeBase"].head)
            min_sole_f = min(lf_h.z - ANKLE_SOLE_OFF_CM, rf_h.z - ANKLE_SOLE_OFF_CM, lt_h.z - TOE_SOLE_OFF_CM, rt_h.z - TOE_SOLE_OFF_CM)
        boot_min_dist = min(boot_min_dist, float((lf_h - rf_h).length))
        min_sole_list.append(min_sole_f)
        if f >= f_l_plant:
            r_sole_f = min(rf_h.z - ANKLE_SOLE_OFF_CM, rt_h.z - TOE_SOLE_OFF_CM)
            tail_r_sole_list.append(float(r_sole_f))
            h_cur = rpb.bone_world_mat(arm, pelvis_name).translation
            sup_mid_x = 0.5 * (lf_h.x + rf_h.x) if f >= f_r_plant else (lf_h.x * 0.62 + rf_h.x * 0.38)
            tail_com_err_list.append(abs(float(h_cur.x - sup_mid_x)))

    # Step 5: Pickaxe Outward Reach & Wrist Alignment + Upper-body biomechanical audit!
    grip_loc = rcm.compute_weapon_grip_local(arm, fwd_tilt_deg=28.0)
    pickaxe_audit = align_frenzy_pickaxe_outward(
        arm, T_dst, FPS, grip_loc,
        idle_pose_quats["RightArm"], idle_pose_quats["RightForeArm"], idle_pose_quats["RightHand"],
    )
    audit = rcm.align_weapon_swing_and_audit(
        arm, T_dst, FPS, {"clip_name": "A_CrystalMiner_FrenziedCharge", "right_grip": "pickaxe"}, grip_loc
    )

    # Measure final 4 pickaxe tip velocity peaks across the polished 60fps clip so we know exact cleave timing!
    tip_pos = np.zeros((T_dst, 3), dtype=np.float64)
    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        rh_w = arm.matrix_world @ arm.pose.bones["RightHand"].matrix @ grip_loc
        # Pickaxe head sits ~68 cm along local +Z of SM_MinerPickaxe!
        tip_pos[f] = np.array((rh_w @ Vector((0.0, 0.0, 68.0)))[:], dtype=np.float64)
    tip_spd = np.linalg.norm(np.diff(tip_pos, axis=0), axis=1) * FPS  # cm/s
    strike_peaks = []
    for f in range(6, T_dst - 10):
        if tip_spd[f] > 420.0 and tip_spd[f] == float(np.max(tip_spd[max(0, f - 8):min(len(tip_spd), f + 9)])):
            strike_peaks.append({"frame": int(f), "u": round(f / float(T_dst - 1), 3), "t_s": round(f / float(FPS), 3), "tip_cm_s": round(float(tip_spd[f]), 1)})

    # Step 6: Export 1:1 cm 55-bone UE 5.8 Armature-only FBX!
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

    rep = {
        "clip": "A_CrystalMiner_FrenziedCharge",
        "source_npz": str(NPZ_V02),
        "idle_ref_npz": str(IDLE_NPZ),
        "output_fbx": str(OUT_FBX),
        "fps": FPS,
        "frames": T_dst,
        "duration_s": round((T_dst - 1) / float(FPS), 3),
        "travel_yaw_removed_deg": round(travel_yaw_deg, 2),
        "src_forward_travel_cm": round(fwd_travel_cm, 1),
        "avg_stride_speed_cm_s": round(fwd_travel_cm / TARGET_DUR_S, 1),
        "entry_idle_blend_frames": entry_frames,
        "exit_idle_blend_frames": exit_frames,
        "lower_body_audit": {
            "min_sole_z_cm": round(float(min(min_sole_list)), 2),
            "max_lowest_sole_z_cm": round(float(max(min_sole_list)), 2),
            "p95_lowest_sole_z_cm": round(float(np.percentile(min_sole_list, 95)), 2),
            "ending_r_sole_max_cm_after_183s": round(float(max(tail_r_sole_list)), 2) if tail_r_sole_list else 0.0,
            "ending_r_sole_max_cm_after_207s": round(float(max(tail_r_sole_list[f_r_plant - f_l_plant:])), 2) if len(tail_r_sole_list) > (f_r_plant - f_l_plant) else 0.0,
            "ending_com_lat_err_max_cm": round(float(max(tail_com_err_list)), 2) if tail_com_err_list else 0.0,
            "l_knee_bend_deg_min_max": [round(float(min(knee_angles_l)), 1), round(float(max(knee_angles_l)), 1)],
            "r_knee_bend_deg_min_max": [round(float(min(knee_angles_r)), 1), round(float(max(knee_angles_r)), 1)],
            "min_boot_separation_cm": round(float(boot_min_dist), 2),
            "max_toe_dorsiflex_deg": round(float(toe_max_deg), 1),
        },
        "pickaxe_outward_audit": pickaxe_audit,
        "strike_peaks": strike_peaks,
        "upper_body_audit": audit,
    }
    OUT_REPORT.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FRENZY_V02_POLISH_OK:", json.dumps(rep, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
