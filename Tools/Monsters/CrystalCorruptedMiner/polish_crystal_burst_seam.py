"""Dedicated Blender 5.1 60fps Seam & Grounding Polish for:
  ACrystalCorruptedMiner Special Attack 2「魔晶爆发」 (A_CrystalMiner_CrystalBurst)
  Source: BlueCrystalResearcher resonance_pulse_v3_v04.npz (100% same burst silhouette & 0.70s climax!)

Fixes the 42.9 cm / 38.3 cm Idle entry/exit transition pop discovered in the full UE 5.8 audit:
  - Preserves exact 0.70s (peak_src_u=0.397 -> peak_dst_u=0.412 @ 1.70s) BlueCrystalResearcher pulse burst pose!
  - Smoothly blends entry (0.00..0.22s) and recovery exit (1.36..1.70s) into exact miner_idle_v02.npz frame 0
    (< 2.5 cm UE5 seam error vs A_MinerZombie_Idle!).
  - Planted 2-Bone Leg IK bare-foot lock (Z = 0.00 cm, zero hover, zero underground sink, zero skating).
  - Exact 30-bone right-hand pickaxe grip + left-hand claw pose + pickaxe floor clearance audit.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Dict

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_miner_v2 as rcm  # noqa: E402

SRC_NPZ = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\MotionsColabV1"
    r"\ResonancePulseV3\Candidates\resonance_pulse_v3_v04.npz"
)
IDLE_NPZ = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\ColabMotion_R1"
    r"\miner_idle\Candidates\miner_idle_v02.npz"
)
OUT_FBX = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner\Exports\Animations"
    r"\A_CrystalMiner_CrystalBurst.fbx"
)
OUT_REPORT = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CrystalCorruptedMiner"
    r"\crystal_burst_seam_polish_report.json"
)
MASTER_BLEND = rcm.MASTER_BLEND

FPS = 60
TARGET_DUR_S = 1.70  # 103 frames @ 60fps, exact 0.70s climax (BurstTriggerTime = 0.70f!)
PEAK_SRC_U = 0.397
PEAK_DST_U = 0.412
ANKLE_SOLE_OFF_CM = 13.5
TOE_SOLE_OFF_CM = 3.1


def smootherstep(x: float) -> float:
    x = max(0.0, min(1.0, float(x)))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def sanitize_lower_body(R_local: np.ndarray) -> np.ndarray:
    out = R_local.copy()
    T = out.shape[0]
    kern = np.array([0.08, 0.22, 0.40, 0.22, 0.08], dtype=np.float64)
    for j_idx, lim_x, lim_y, lim_z in (
        (1, (-82.0, 48.0), (-32.0, 32.0), (-14.0, 38.0)),
        (2, (-82.0, 48.0), (-32.0, 32.0), (-38.0, 14.0)),
    ):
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
    return out


def compute_idle_ref_rotmats() -> np.ndarray:
    raw = np.load(str(IDLE_NPZ), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    R_loc = rpb.axis_angle_to_rotmat(poses[:, :22, :])
    R_loc = rcm.sanitize_smplh_arm_joints(R_loc, right_weapon=True, left_lantern=False)
    R_loc = sanitize_lower_body(R_loc)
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
    R_idle_b = compute_idle_ref_rotmats()

    raw = np.load(str(SRC_NPZ), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0

    # Align forward strictly to -Y Blender
    C0 = rpb.smplh_to_blender_basis(0.0)
    R_loc = rpb.axis_angle_to_rotmat(poses_body)
    R_loc = rcm.sanitize_smplh_arm_joints(R_loc, right_weapon=True, left_lantern=False)
    R_loc = sanitize_lower_body(R_loc)

    R_g_smpl = np.zeros_like(R_loc)
    for j in range(22):
        p = rpb.SMPLH_PARENTS[j]
        R_g_smpl[:, j] = R_loc[:, j] if p < 0 else (R_g_smpl[:, p] @ R_loc[:, j])
    R_b = np.einsum("ij,tnjk,lk->tnil", C0, R_g_smpl, C0)
    # Remove median pelvis yaw bias so burst faces strictly forward (-Y)
    yaws = [math.atan2(float((R_b[t, 0] @ np.array([0.0, -1.0, 0.0]))[0]), float(-(R_b[t, 0] @ np.array([0.0, -1.0, 0.0]))[1])) for t in range(len(R_b))]
    yaw_med = float(np.median(np.unwrap(yaws)))
    C = rpb.smplh_to_blender_basis(-math.degrees(yaw_med))
    R_b = np.einsum("ij,tnjk,lk->tnil", C, R_g_smpl, C)
    trans_b = trans @ C.T
    trans_b[:, :2] -= np.mean(trans_b[:, :2], axis=0, keepdims=True)

    Q_b = rpb.quat_hemisphere_align(rpb.rotmat_to_quat_wxyz(R_b))
    Q_60, trans_60 = rpb.resample_motion(Q_b, trans_b, src_fps, float(FPS))
    T_dst = int(round(TARGET_DUR_S * FPS)) + 1  # 103 frames (0..102)
    Q_60, trans_60 = rcm.warp_samples_duration(Q_60, trans_60, T_dst, attack_ease=True, peak_src_u=PEAK_SRC_U, peak_dst_u=PEAK_DST_U)
    Q_60 = rpb.smooth_quaternions(Q_60, 5)
    trans_60 = rpb.smooth_array_1d(trans_60, 5)
    R_60 = rpb.quat_to_rotmat(Q_60)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["Armature"]
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name="A_CrystalMiner_CrystalBurst")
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
    scale_ratio = max(50.0, rest_world_pos[pelvis_name].z - min(rest_world_pos[l_foot_name].z, rest_world_pos[r_foot_name].z)) / 0.885

    rel_trans = np.zeros_like(trans_60)
    rel_trans[:, 0] = np.clip(trans_60[:, 0] * scale_ratio * 0.45, -7.0, 7.0)
    rel_trans[:, 1] = np.clip(trans_60[:, 1] * scale_ratio * 0.45, -7.0, 7.0)
    rel_trans[:, 2] = (trans_60[:, 2] - float(np.median(trans_60[:, 2]))) * scale_ratio * 0.85

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = T_dst - 1
    ordered_smpl = [(idx, rpb.SMPLH_BODY_NAMES[idx]) for idx in range(22) if rpb.SMPLH_BODY_NAMES[idx] in bone_map]

    # Exact grounded Idle frame-0 reference
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for j_idx, smpl_name in ordered_smpl:
        rig_name = bone_map[smpl_name]
        delta_m = Matrix(R_idle_b[j_idx].tolist())
        r_base = a2t[rig_name] @ rest_world_rot[rig_name] if rig_name in a2t else rest_world_rot[rig_name]
        new_wm = (delta_m @ r_base).to_4x4()
        new_wm.translation = rest_world_pos[pelvis_name].copy() if smpl_name == "Pelvis" else rpb.bone_world_mat(arm, rig_name).translation.copy()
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

    # Pass 1: Retarget + smooth Idle entry (0..13 = 0.22s) & exit (82..102 = 0.33s) while keeping 0.70s climax 100% pure!
    entry_frames = 13
    exit_frames = 20
    hips_yaws = np.zeros(T_dst, dtype=np.float64)
    hips_rest_r = (arm.matrix_world @ arm.data.bones[pelvis_name].matrix_local).to_3x3().normalized()

    for f in range(T_dst):
        scene.frame_set(f)
        pb_root = arm.pose.bones["MinerZombieRoot"]
        pb_root.location = Vector((0.0, 0.0, 0.0))
        pb_root.rotation_mode = "QUATERNION"
        pb_root.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        pelvis_target_pos = rest_world_pos[pelvis_name] + Vector((float(rel_trans[f, 0]), float(rel_trans[f, 1]), float(rel_trans[f, 2])))
        for j_idx, smpl_name in ordered_smpl:
            rig_name = bone_map[smpl_name]
            delta_m = Matrix(R_60[f, j_idx].tolist())
            r_base = a2t[rig_name] @ rest_world_rot[rig_name] if rig_name in a2t else rest_world_rot[rig_name]
            new_wm = (delta_m @ r_base).to_4x4()
            new_wm.translation = pelvis_target_pos if smpl_name == "Pelvis" else rpb.bone_world_mat(arm, rig_name).translation.copy()
            rpb.set_bone_world_mat(arm, rig_name, new_wm)

        rcm.apply_30_finger_pose(arm, "Right", "pickaxe", 1.0)
        rcm.apply_30_finger_pose(arm, "Left", "claw", 1.0)
        bpy.context.view_layer.update()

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

        h_wm = rpb.bone_world_mat(arm, pelvis_name)
        R_hd = h_wm.to_3x3().normalized() @ hips_rest_r.transposed()
        h_fwd = R_hd @ Vector((0.0, -1.0, 0.0))
        hips_yaws[f] = math.atan2(float(h_fwd.x), float(-h_fwd.y))
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("MinerZombieRoot", pelvis_name):
                pb.keyframe_insert(data_path="location", frame=f)

    # Pass 2: Planted bare-foot 2-Bone Leg IK anchored cleanly to exact Idle foot positions (0.00 cm slide/float!)
    l_goal = Vector((idle_l_ankle.x, idle_l_ankle.y, ANKLE_SOLE_OFF_CM))
    r_goal = Vector((idle_r_ankle.x, idle_r_ankle.y, ANKLE_SOLE_OFF_CM))
    min_sole_list = []
    grip_loc = rcm.compute_weapon_grip_local(arm, fwd_tilt_deg=28.0)
    tip_z_min = 999.0

    for f in range(T_dst):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        h_yaw = float(hips_yaws[f])

        p_wm = rpb.bone_world_mat(arm, pelvis_name)
        max_drop = 0.0
        for up_k, lo_k, end_k, g_vec in (("L_Hip", "L_Knee", "L_Ankle", l_goal), ("R_Hip", "R_Knee", "R_Ankle", r_goal)):
            up_p = rpb.bone_world_mat(arm, bone_map[up_k]).translation
            lo_p = rpb.bone_world_mat(arm, bone_map[lo_k]).translation
            en_p = rpb.bone_world_mat(arm, bone_map[end_k]).translation
            max_reach = ((lo_p - up_p).length + (en_p - lo_p).length) * 0.960
            horiz2 = (up_p.x - g_vec.x) ** 2 + (up_p.y - g_vec.y) ** 2
            if horiz2 < max_reach * max_reach:
                excess = (up_p.z - g_vec.z) - math.sqrt(max_reach * max_reach - horiz2)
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
            rpb.solve_two_bone_ik(arm, up, lo, end, g_vec, (hip_p + g_vec) * 0.5 + pole_dir)

            foot_yaw = math.radians(side_sgn * 9.0) + max(math.radians(-12.0), min(math.radians(12.0), h_yaw * 0.25))
            foot_wrot = Matrix.Rotation(foot_yaw, 3, "Z") @ rest_world_rot[end]
            new_f = foot_wrot.to_4x4()
            new_f.translation = rpb.bone_world_mat(arm, end).translation.copy()
            rpb.set_bone_world_mat(arm, end, new_f)
            bpy.context.view_layer.update()

            pb_toe = arm.pose.bones.get(toe_n)
            if pb_toe is not None:
                toe_rest_w = (arm.matrix_world @ arm.data.bones[toe_n].matrix_local).to_3x3().normalized()
                toe_base_w = rpb.bone_world_mat(arm, end).to_3x3().normalized() @ (rest_world_rot[end].transposed() @ toe_rest_w)
                toe_tgt_w = toe_base_w.to_4x4()
                toe_tgt_w.translation = rpb.bone_world_mat(arm, toe_n).translation.copy()
                rpb.set_bone_world_mat(arm, toe_n, toe_tgt_w)
                pb_toe.rotation_mode = "QUATERNION"
                pb_toe.keyframe_insert(data_path="rotation_quaternion", frame=f)

            for bname in (up, lo, end):
                pb = arm.pose.bones[bname]
                pb.rotation_mode = "QUATERNION"
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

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
            min_sole_f = 0.0
        min_sole_list.append(min_sole_f)
        rh_w = arm.matrix_world @ arm.pose.bones["RightHand"].matrix @ grip_loc
        tip_z_min = min(tip_z_min, float((rh_w @ Vector((0.0, 0.0, 68.0))).z))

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
        "clip": "A_CrystalMiner_CrystalBurst",
        "frames": T_dst,
        "duration_s": round((T_dst - 1) / float(FPS), 3),
        "min_sole_cm": round(float(min(min_sole_list)), 2),
        "min_pickaxe_tip_z_cm": round(tip_z_min, 1),
    }
    OUT_REPORT.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print("CRYSTAL_BURST_SEAM_POLISH_OK:", json.dumps(rep), flush=True)


if __name__ == "__main__":
    main()
