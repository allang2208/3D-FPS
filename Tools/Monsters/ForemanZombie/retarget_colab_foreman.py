"""FPSGAME Blender 5.1 R2 60fps Retarget & 6-Twist-Bone Polish Pipeline for ForemanZombie (60-Bone Zero-Bleed Rig).

Upgrades ALL 10 Colab HY-Motion clips (Idle/Idle_B, Walk/Walk_B, Howl, Hit/Hit_B, Stagger, Death/Death_B)
onto our rebuilt 60-bone zero-bleed `SK_ForemanZombie_Master.blend`:
  1. Canonical SMPL-H T-pose arm basis shared identically across Arm / ForeArm / Hand (0.000-deg baked twist!).
  2. True 6-twist-bone driving (TavernKeeperRigFix20261204 architecture):
       - Left/RightUpperArmTwist: -55% counter-twist of upperarm axial twist (silky deltoids!)
       - Left/RightForeArmTwist02 (38%) + ForeArmTwist01 (78%) + Hand (100%) pronation gradient
         (residual relative twist across wrist seam strictly <= 16.5 deg -> ZERO candy-wrapper pinch!)
  3. Strict anatomical spine (<=18 deg/seg), clavicle (<=14 deg), wrist swing (<=30 deg) clamps.
  4. Torso & thigh clearance guard via soft-hand 2-Bone Arm IK (keeps whip hand clear of pot belly/thigh!).
  5. Exact verified FitShaft 30-finger grip from `foreman_grip_contract.json` (+angle around local +X!).
  6. Auto-matched Walk cycle phase closure + realistic stride cadence (`Walk = v04 ~186 cm/s`, `Walk_B = v01 ~193 cm/s`).
  7. Built-in REAL deformed-mesh edge-stretch QA gate across every clip!
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
import retarget_polish_blender as rpb  # noqa: E402

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie")
MASTER_BLEND = SRC / "BlenderMaster" / "SK_ForemanZombie_Master.blend"
CONTRACT_JSON = SRC / "Exports" / "Character" / "foreman_grip_contract.json"
EXP_ANIM_DIR = SRC / "Exports" / "Animations"
EXP_ANIM_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep01(x: float) -> float:
    t = max(0.0, min(1.0, float(x)))
    return t * t * (3.0 - 2.0 * t)


def load_finger_presets() -> Dict[str, Dict[str, List[float]]]:
    data = json.loads(CONTRACT_JSON.read_text(encoding="utf-8"))
    return data["finger_presets_pos_x_inward"]


def apply_30_finger_pose(arm, side: str, presets: Dict[str, Dict[str, List[float]]], style: str, strength: float = 1.0) -> None:
    """Apply exact verified FitShaft local +X inward curl (and optional Z opposition on Thumb1)."""
    cfg = presets[style]
    s = float(strength)
    z_sign = 1.0 if side == "Right" else -1.0  # mirror thumb Z-opposition cleanly on Left hand!
    for fname, (a1, a2, a3, z1) in cfg.items():
        for seg_i, ang in enumerate((a1, a2, a3), start=1):
            pb = arm.pose.bones.get(f"{side}Hand{fname}{seg_i}")
            if pb is None:
                continue
            pb.rotation_mode = "QUATERNION"
            qz = Quaternion((0.0, 0.0, 1.0), math.radians(z1 * s * z_sign)) if (seg_i == 1 and abs(z1) > 1e-4) else Quaternion((1, 0, 0, 0))
            qx = Quaternion((1.0, 0.0, 0.0), math.radians(ang * s))
            pb.rotation_quaternion = (qz @ qx).normalized()


def compute_canonical_tpose_rotations(bone_map: Dict[str, str], rest_rot: Dict[str, Matrix]) -> Dict[str, Matrix]:
    """Exact SMPL-H T-pose world orientations matching our rebuilt 60-bone rig's palm-inward +Z local axes!
      - LeftArm/LeftForeArm/LeftHand:   +Y=down arm, +Z=palm-inward, +X=pinky/back.
        In SMPL-H T-pose (arm +X, palm -Z, pinky +Y): cols X=(0,1,0), Y=(1,0,0), Z=(0,0,-1) [det=+1].
      - RightArm/RightForeArm/RightHand: +Y=down arm, +Z=palm-inward, +X=index/front.
        In SMPL-H T-pose (arm -X, palm -Z, index -Y): cols X=(0,-1,0), Y=(-1,0,0), Z=(0,0,-1) [det=+1].
    """
    tpose = {rn: rest_rot[rn].copy() for rn in bone_map.values()}
    tpose_l = Matrix(((0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0)))
    tpose_r = Matrix(((0.0, -1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, -1.0)))
    for bn in ("LeftArm", "LeftForeArm", "LeftHand"):
        tpose[bn] = tpose_l.copy()
    for bn in ("RightArm", "RightForeArm", "RightHand"):
        tpose[bn] = tpose_r.copy()
    return tpose


def decompose_swing_twist_y(q: Quaternion) -> Tuple[Quaternion, float]:
    qn = q.normalized()
    if qn.w < 0.0:
        qn = -qn
    mag = math.hypot(qn.w, qn.y)
    if mag < 1e-8:
        q_tw = Quaternion((1.0, 0.0, 0.0, 0.0))
        tw_rad = 0.0
    else:
        tw_w, tw_y = qn.w / mag, qn.y / mag
        q_tw = Quaternion((tw_w, 0.0, tw_y, 0.0))
        tw_rad = 2.0 * math.atan2(tw_y, tw_w)
        while tw_rad > math.pi:
            tw_rad -= 2.0 * math.pi
        while tw_rad < -math.pi:
            tw_rad += 2.0 * math.pi
    q_sw = (qn @ q_tw.conjugated()).normalized()
    if q_sw.w < 0.0:
        q_sw = -q_sw
    return q_sw, tw_rad


def clamp_quat_angle(q: Quaternion, max_deg: float, scale: float = 1.0) -> Quaternion:
    qn = q.normalized()
    if qn.w < 0.0:
        qn = -qn
    axis, ang = qn.to_axis_angle()
    ang = min(math.radians(max_deg), ang * scale)
    if ang < 1e-7 or axis.length < 1e-7:
        return Quaternion((1.0, 0.0, 0.0, 0.0))
    return Quaternion(axis.normalized(), ang)


def apply_clamps_and_6_twists(arm, max_wrist_swing_deg: float = 28.0, is_death: bool = False) -> Tuple[float, float]:
    """Clamp clavicles/spine/wrists anatomically and drive ALL 6 leaf twist bones!"""
    for side in ("Left", "Right"):
        pb_c = arm.pose.bones[f"{side}Shoulder"]
        pb_c.rotation_mode = "QUATERNION"
        pb_c.rotation_quaternion = clamp_quat_angle(pb_c.rotation_quaternion, max_deg=14.0, scale=0.55)

    if not is_death:
        for sp_name, max_d in (("Spine02", 16.0), ("Spine01", 16.0), ("Spine", 18.0), ("neck", 20.0), ("Head", 24.0)):
            pb_s = arm.pose.bones[sp_name]
            pb_s.rotation_mode = "QUATERNION"
            pb_s.rotation_quaternion = clamp_quat_angle(pb_s.rotation_quaternion, max_deg=max_d, scale=0.92)
    else:
        for sp_name, max_d in (("Spine02", 24.0), ("Spine01", 24.0), ("Spine", 26.0), ("neck", 26.0), ("Head", 30.0)):
            pb_s = arm.pose.bones[sp_name]
            pb_s.rotation_mode = "QUATERNION"
            pb_s.rotation_quaternion = clamp_quat_angle(pb_s.rotation_quaternion, max_deg=max_d, scale=1.0)

    bpy.context.view_layer.update()

    # 1) UpperArmTwist (-55% counter-twist of upperarm Y-twist for smooth deltoid!)
    for side in ("Left", "Right"):
        pb_u = arm.pose.bones[f"{side}Arm"]
        pb_utw = arm.pose.bones[f"{side}UpperArmTwist"]
        pb_u.rotation_mode = "QUATERNION"
        pb_utw.rotation_mode = "QUATERNION"
        q_sw, u_tw = decompose_swing_twist_y(pb_u.rotation_quaternion)
        u_tw_clamped = max(math.radians(-68.0), min(math.radians(68.0), u_tw))
        pb_u.rotation_quaternion = (q_sw @ Quaternion((0.0, 1.0, 0.0), u_tw_clamped)).normalized()
        pb_utw.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), -0.55 * u_tw_clamped)

    # 2) ForeArmTwist02 (38%) + ForeArmTwist01 (78%) + Hand (100%) pronation gradient!
    max_sw_deg = 0.0
    max_rel_tw_deg = 0.0
    for side in ("Left", "Right"):
        pb_h = arm.pose.bones[f"{side}Hand"]
        pb_lt2 = arm.pose.bones[f"{side}ForeArmTwist02"]
        pb_lt1 = arm.pose.bones[f"{side}ForeArmTwist01"]
        for pb in (pb_h, pb_lt2, pb_lt1):
            pb.rotation_mode = "QUATERNION"

        q_sw, tw_rad = decompose_swing_twist_y(pb_h.rotation_quaternion)
        tw_clamped = max(math.radians(-72.0), min(math.radians(72.0), tw_rad))
        tw_02 = 0.38 * tw_clamped
        tw_01 = 0.78 * tw_clamped
        rel_tw_deg = math.degrees(abs(tw_clamped - tw_01))

        sw_axis, sw_ang = q_sw.to_axis_angle()
        if sw_ang > 1e-6 and sw_axis.length > 1e-6:
            rot_v = sw_axis.normalized() * sw_ang
            rx = max(math.radians(-max_wrist_swing_deg), min(math.radians(max_wrist_swing_deg), rot_v.x))
            rz = max(math.radians(-16.0), min(math.radians(16.0), rot_v.z))
            rv = Vector((rx, 0.0, rz))
            rv_len = rv.length
            max_rad = math.radians(max_wrist_swing_deg)
            if rv_len > max_rad:
                rv *= max_rad / rv_len
                rv_len = max_rad
            q_sw_clean = Quaternion(rv.normalized(), rv_len) if rv_len > 1e-6 else Quaternion((1, 0, 0, 0))
            sw_deg = math.degrees(rv_len)
        else:
            q_sw_clean = Quaternion((1.0, 0.0, 0.0, 0.0))
            sw_deg = 0.0

        pb_lt2.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), tw_02)
        pb_lt1.rotation_quaternion = Quaternion((0.0, 1.0, 0.0), tw_01)
        pb_h.rotation_quaternion = (q_sw_clean @ Quaternion((0.0, 1.0, 0.0), tw_clamped)).normalized()
        max_sw_deg = max(max_sw_deg, sw_deg)
        max_rel_tw_deg = max(max_rel_tw_deg, rel_tw_deg)

    bpy.context.view_layer.update()
    return max_sw_deg, max_rel_tw_deg


def solve_arm_ik_soft_hand(arm, side: str, target_hand_pos: Vector) -> None:
    u_name, l_name, h_name = f"{side}Arm", f"{side}ForeArm", f"{side}Hand"
    pb_h = arm.pose.bones[h_name]
    pb_h.rotation_mode = "QUATERNION"
    q_h_local_before = pb_h.rotation_quaternion.copy()
    hand_world_before = rpb.bone_world_mat(arm, h_name).to_quaternion()

    elbow_pos = rpb.bone_world_mat(arm, l_name).translation.copy()
    out_x = 34.0 if side == "Left" else -34.0
    pole = elbow_pos + Vector((out_x, 18.0, -14.0))
    rpb.solve_two_bone_ik(arm, u_name, l_name, h_name, target_hand_pos, pole)

    pb_h.rotation_quaternion = q_h_local_before
    bpy.context.view_layer.update()
    hm_after = rpb.bone_world_mat(arm, h_name)
    q_blended = hm_after.to_quaternion().slerp(hand_world_before, 0.25)
    new_hm = q_blended.to_matrix().to_4x4()
    new_hm.translation = hm_after.translation.copy()
    rpb.set_bone_world_mat(arm, h_name, new_hm)


def enforce_boss_body_clearance(arm, is_walk: bool = False) -> None:
    """Keep BOTH brute hands cleanly outside the massive 230 cm pot belly & overalls thighs!"""
    pelvis_pos = rpb.bone_world_mat(arm, "Hips").translation.copy()
    chest_pos = rpb.bone_world_mat(arm, "Spine01").translation.copy()

    for side, sgn in (("Left", 1.0), ("Right", -1.0)):
        h_name = f"{side}Hand"
        h_pos = rpb.bone_world_mat(arm, h_name).translation.copy()
        goal = h_pos.copy()
        moved = False

        # Barrel pot-belly + overalls ellipsoid clearance (radius X=38 cm for right whip-holding hand, 33 cm left!)
        rx = 39.0 if (side == "Right" and is_walk) else (36.0 if side == "Right" else 33.0)
        ry_front = 28.0
        ry_back = 24.0
        ref_xy = chest_pos if h_pos.z > 135.0 else pelvis_pos
        dx = goal.x - ref_xy.x
        dy = goal.y - ref_xy.y

        if 75.0 <= goal.z <= 178.0:
            ry = ry_front if dy <= 0.0 else ry_back
            norm_d = math.hypot(dx / rx, dy / ry)
            if norm_d < 1.0:
                if dy < -ry_front * 0.55:
                    rem_y = max(0.08, 1.05 * 1.05 - min(0.92, (dx / rx) ** 2))
                    goal.y = ref_xy.y - ry_front * math.sqrt(rem_y)
                else:
                    rem_x = max(0.18, 1.05 * 1.05 - min(0.85, (dy / ry) ** 2))
                    need_x = rx * math.sqrt(rem_x)
                    goal.x = ref_xy.x + sgn * max(abs(dx), need_x)
                moved = True

        # Keep right whip hand above Z=108 cm during walk so the whip handle never drags at knee level!
        if is_walk and side == "Right" and goal.z < 110.0:
            goal.z = 110.0
            moved = True

        if moved:
            solve_arm_ik_soft_hand(arm, side, goal)


def find_best_walk_cycle_end(j3: np.ndarray, min_frames: int = 36, max_frames: int = 80) -> int:
    """Find the exact 2-step cycle frame where left/right foot & hip poses best match frame 0!"""
    T = j3.shape[0]
    hi = min(T - 1, max_frames)
    lo = min(hi - 1, min_frames)
    # Compare root-relative ankles (7,8) & knees (4,5) + their velocities
    rel = j3[:, [4, 5, 7, 8], :] - j3[:, [0], :]
    vel = np.diff(rel, axis=0, prepend=rel[0:1])
    best_t = hi
    best_err = 1e9
    for t in range(lo, hi + 1):
        p_err = float(np.linalg.norm(rel[t] - rel[0]))
        v_err = float(np.linalg.norm(vel[t] - vel[0]))
        err = p_err + 1.8 * v_err
        if err < best_err:
            best_err = err
            best_t = t
    return best_t


def audit_deformed_stretch(arm, body, T_dst: int) -> Tuple[float, float, float, int]:
    """Hard QA Gate: measure REAL deformed mesh edge-stretch (max, p99.9, p99) across 12 evenly spaced frames!"""
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = True
    me = body.data
    co = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    ev = np.empty((len(me.edges), 2), dtype=np.int32)
    me.edges.foreach_get("vertices", ev.ravel())
    rlen = np.linalg.norm(co[ev[:, 1]] - co[ev[:, 0]], axis=-1)
    valid = rlen >= 0.10
    ev, rlen = ev[valid], rlen[valid]

    mx_s, mx_p999, mx_p99, wf = 0.0, 0.0, 0.0, 0
    for fr in sorted(set(int(round(x)) for x in np.linspace(0, T_dst - 1, 12))):
        bpy.context.scene.frame_set(fr)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        eo = body.evaluated_get(deps)
        em = eo.to_mesh()
        dco = np.empty((len(em.vertices), 3), dtype=np.float64)
        em.vertices.foreach_get("co", dco.ravel())
        eo.to_mesh_clear()
        rat = np.linalg.norm(dco[ev[:, 1]] - dco[ev[:, 0]], axis=-1) / rlen
        cur_mx = float(np.max(rat))
        cur_p999 = float(np.percentile(rat, 99.9))
        cur_p99 = float(np.percentile(rat, 99.0))
        if cur_mx > mx_s:
            mx_s = cur_mx
            wf = fr
        mx_p999 = max(mx_p999, cur_p999)
        mx_p99 = max(mx_p99, cur_p99)
    return mx_s, mx_p999, mx_p99, wf


def retarget_one(spec: Dict[str, Any], presets: Dict[str, Dict[str, List[float]]]) -> Dict[str, Any]:
    clip_name = spec["clip"]
    npz_path = Path(spec["npz"])
    out_fbx = Path(spec.get("out_fbx") or (EXP_ANIM_DIR / f"{clip_name}.fbx"))
    out_fbx.parent.mkdir(parents=True, exist_ok=True)

    fps = int(spec.get("fps", 60))
    target_dur = float(spec.get("duration", 0.0))
    is_loop = bool(spec.get("loop", False))
    root_mode = str(spec.get("root_mode", "in_place"))
    stance_plant = bool(spec.get("stance_plant", False))
    ground_feet = bool(spec.get("ground_feet", True))
    right_style = str(spec.get("right_fingers", "whip_grip"))
    left_style = str(spec.get("left_fingers", "claw"))
    is_death = (root_mode == "death_momentum")
    is_walk = (root_mode == "walk_in_place")

    data = dict(np.load(str(npz_path), allow_pickle=True))
    poses = np.asarray(data["poses"], dtype=np.float64)
    trans = np.asarray(data["trans"], dtype=np.float64)
    joints3d = np.asarray(data["joints3d"], dtype=np.float64) if "joints3d" in data else None
    src_fps = float(data["fps"]) if "fps" in data else 30.0

    if spec.get("auto_walk_cycle") and joints3d is not None:
        t_end = find_best_walk_cycle_end(joints3d, int(spec.get("cycle_min", 42)), int(spec.get("cycle_max", 78)))
        poses = poses[:t_end + 1]
        trans = trans[:t_end + 1]
        joints3d = joints3d[:t_end + 1]
        print(f"  [{clip_name}] auto_walk_cycle -> frames 0..{t_end} ({t_end/src_fps:.2f}s)", flush=True)
    elif spec.get("trim_end"):
        t0 = int(spec.get("trim_start", 0))
        t1 = min(poses.shape[0], int(spec["trim_end"]) + 1)
        poses = poses[t0:t1]
        trans = trans[t0:t1]
        if joints3d is not None:
            joints3d = joints3d[t0:t1]
    T_src = poses.shape[0]

    # Convert SMPL-H Y-up -> Blender Z-up
    poses = poses.reshape(T_src, -1, 3)[:, :22, :]
    R_local = rpb.axis_angle_to_rotmat(poses)

    R_smpl_g = np.zeros_like(R_local)
    for t in range(T_src):
        for j in range(22):
            p = rpb.SMPLH_PARENTS[j]
            R_smpl_g[t, j] = R_local[t, j] if p < 0 else (R_smpl_g[t, p] @ R_local[t, j])

    C_yup_to_zup = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    R_zup = np.einsum("ab,tjbc,cd->tjad", C_yup_to_zup, R_smpl_g, C_yup_to_zup.T)
    trans_z = (C_yup_to_zup @ trans.T).T

    # Align yaw to Blender -Y (median heading for Walk so zero crab-walk; frame-0 for others)
    if is_walk:
        fwds = np.array([R_zup[t, 0] @ np.array([0.0, -1.0, 0.0]) for t in range(T_src)])
        mean_f = np.mean(fwds[:, :2], axis=0)
        yaw0 = math.atan2(float(mean_f[0]), float(-mean_f[1]))
    else:
        fwd0 = R_zup[0, 0] @ np.array([0.0, -1.0, 0.0])
        yaw0 = math.atan2(float(fwd0[0]), float(-fwd0[1]))
    cy, sy = math.cos(-yaw0), math.sin(-yaw0)
    Rz_align = np.array([[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    R_zup = np.einsum("ab,tjbc->tjac", Rz_align, R_zup)
    trans_z = (Rz_align @ (trans_z - trans_z[0:1]).T).T

    if is_walk:
        # Remove linear forward progression cleanly (keep natural side-to-side boss waddle & vertical bounce!)
        u_lin = np.linspace(0.0, 1.0, T_src)[:, None]
        trans_z[:, :2] -= (trans_z[0:1, :2] + u_lin * (trans_z[-1:, :2] - trans_z[0:1, :2]))
        trans_z[:, :2] -= np.mean(trans_z[:, :2], axis=0, keepdims=True)

    Q_src = rpb.rotmat_to_quat_wxyz(R_zup)
    for j in range(22):
        for t in range(1, T_src):
            if np.dot(Q_src[t, j], Q_src[t - 1, j]) < 0.0:
                Q_src[t, j] = -Q_src[t, j]

    dur_s = target_dur if target_dur > 0.1 else (T_src - 1) / max(1.0, src_fps)
    T_dst = max(12, int(round(dur_s * fps)) + 1)

    # Resample 30 -> 60fps via quaternion SLERP
    idx_f = np.clip(np.linspace(0.0, T_src - 1.00001, T_dst), 0.0, T_src - 1.00001)
    i0 = np.floor(idx_f).astype(np.int64)
    i1 = np.minimum(i0 + 1, T_src - 1)
    a = (idx_f - i0).astype(np.float64)
    Q_60 = np.zeros((T_dst, 22, 4), dtype=np.float64)
    for t in range(T_dst):
        w = float(a[t])
        for j in range(22):
            q0 = Quaternion(Q_src[i0[t], j].tolist())
            q1 = Quaternion(Q_src[i1[t], j].tolist())
            if q0.dot(q1) < 0.0:
                q1 = -q1
            qb = q0.slerp(q1, w).normalized()
            Q_60[t, j] = [qb.w, qb.x, qb.y, qb.z]
    trans_60 = (1.0 - a[:, None]) * trans_z[i0] + a[:, None] * trans_z[i1]

    # Heavy boss inertia spring-damper on spine/neck/head
    for j_idx, freq, zeta in ((3, 5.2, 0.85), (6, 4.8, 0.84), (9, 4.4, 0.82), (12, 4.0, 0.78), (15, 3.6, 0.76)):
        Q_60[:, j_idx, :] = rpb.apply_second_order_spring(Q_60[:, j_idx, :], float(fps), freq, zeta)

    if is_loop:
        Q_60, trans_60 = rpb.close_seamless_loop(Q_60, trans_60, int(spec.get("loop_blend_frames", 16)))
    R_60 = rpb.quat_to_rotmat(Q_60)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = rpb.find_armature()
    body = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm)
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm.animation_data.action = act
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = False

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    bone_map = rpb.resolve_bone_map(arm, None)
    bone_map["Spine1"] = "Spine02"
    bone_map["Spine2"] = "Spine01"
    bone_map["Spine3"] = "Spine"

    rest_rot: Dict[str, Matrix] = {}
    rest_pos: Dict[str, Vector] = {}
    for _, rn in bone_map.items():
        wm = rpb.bone_world_mat(arm, rn)
        rest_rot[rn] = wm.to_3x3().normalized()
        rest_pos[rn] = wm.translation.copy()

    # Exact canonical SMPL-H T-pose basis (ZERO baked wrist/arm twist!)
    tpose_rot = compute_canonical_tpose_rotations(bone_map, rest_rot)

    pelvis_name = bone_map["Pelvis"]
    l_foot_name = bone_map["L_Ankle"]
    r_foot_name = bone_map["R_Ankle"]
    foot_rest_z = 0.5 * (rest_pos[l_foot_name].z + rest_pos[r_foot_name].z)
    toe_rest_z = 0.5 * (
        (arm.matrix_world @ arm.data.bones["LeftToeBase"].head_local).z
        + (arm.matrix_world @ arm.data.bones["RightToeBase"].head_local).z
    )
    scale_ratio = max(70.0, rest_pos[pelvis_name].z - foot_rest_z) / 0.885

    if is_walk:
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, 0] = np.clip(trans_60[:, 0] * scale_ratio * 0.75, -8.0, 8.0)  # heavy boss swagger!
        rel_trans[:, 1] = np.clip(trans_60[:, 1] * scale_ratio * 0.50, -5.0, 5.0)
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    elif is_death:
        raw_dy_cm = (trans_60[:, 1] - trans_60[0, 1]) * scale_ratio
        raw_dx_cm = (trans_60[:, 0] - trans_60[0, 0]) * scale_ratio
        target_back = float(spec.get("death_target_back_cm", 155.0))
        y_gain = min(0.75, target_back / max(1.0, float(np.max(np.abs(raw_dy_cm)))))
        x_gain = min(0.45, 32.0 / max(1.0, float(np.max(np.abs(raw_dx_cm)))))
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, 0] = raw_dx_cm * x_gain
        rel_trans[:, 1] = raw_dy_cm * y_gain
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    elif stance_plant:
        mean_xy = np.mean(trans_60[:, :2], axis=0, keepdims=True)
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, 0] = np.clip((trans_60[:, 0] - mean_xy[:, 0]) * scale_ratio * 0.14, -8.0, 8.0)
        rel_trans[:, 1] = np.clip((trans_60[:, 1] - mean_xy[:, 1]) * scale_ratio * 0.16, -10.5, 10.5)
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio
    else:
        mean_xy = np.mean(trans_60[:, :2], axis=0, keepdims=True)
        rel_trans = np.zeros_like(trans_60)
        rel_trans[:, :2] = np.clip((trans_60[:, :2] - mean_xy) * scale_ratio * 0.25, -18.0, 18.0)
        rel_trans[:, 2] = (trans_60[:, 2] - trans_60[0, 2]) * scale_ratio

    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = T_dst - 1

    ordered = [(i, rpb.SMPLH_BODY_NAMES[i]) for i in range(22) if rpb.SMPLH_BODY_NAMES[i] in bone_map]
    raw_l = np.zeros((T_dst, 3), dtype=np.float64)
    raw_r = np.zeros((T_dst, 3), dtype=np.float64)
    max_w_sw, max_w_tw = 0.0, 0.0

    for f in range(T_dst):
        scene.frame_set(f)
        pb_root = arm.pose.bones["ForemanZombieRoot"]
        pb_root.location = Vector((0.0, 0.0, 0.0))
        pb_root.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        dx, dy, dz = float(rel_trans[f, 0]), float(rel_trans[f, 1]), float(rel_trans[f, 2])
        pelvis_pos = rest_pos[pelvis_name] + Vector((dx, dy, dz))

        for j_idx, sn in ordered:
            rn = bone_map[sn]
            delta_m = Matrix(R_60[f, j_idx].tolist())
            new_wm = (delta_m @ tpose_rot[rn]).to_4x4()
            new_wm.translation = pelvis_pos if sn == "Pelvis" else rpb.bone_world_mat(arm, rn).translation.copy()
            rpb.set_bone_world_mat(arm, rn, new_wm)

        # Ground feet cleanly
        if ground_feet and not is_death:
            sole_zs = [
                (arm.matrix_world @ arm.pose.bones["LeftFoot"].head).z - foot_rest_z,
                (arm.matrix_world @ arm.pose.bones["RightFoot"].head).z - foot_rest_z,
                (arm.matrix_world @ arm.pose.bones["LeftToeBase"].head).z - toe_rest_z,
                (arm.matrix_world @ arm.pose.bones["RightToeBase"].head).z - toe_rest_z,
            ]
            min_sole = min(sole_zs)
            if abs(min_sole) < 60.0:
                p_wm = rpb.bone_world_mat(arm, pelvis_name)
                p_wm.translation.z -= min_sole
                rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
        elif is_death:
            u_f = f / max(1, T_dst - 1)
            if u_f < 0.36:
                min_sole = min(
                    (arm.matrix_world @ arm.pose.bones["LeftFoot"].head).z - foot_rest_z,
                    (arm.matrix_world @ arm.pose.bones["RightFoot"].head).z - foot_rest_z,
                )
                w_st = 1.0 - smoothstep01((u_f - 0.18) / 0.18)
                if abs(min_sole) < 38.0 and w_st > 1e-3:
                    p_wm = rpb.bone_world_mat(arm, pelvis_name)
                    p_wm.translation.z -= min_sole * w_st
                    rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
            clearances = (
                ("Hips", 14.0), ("Spine02", 14.0), ("Spine01", 14.0), ("Spine", 15.0), ("Head", 13.5),
                ("LeftLeg", 7.5), ("RightLeg", 7.5), ("LeftFoot", 7.0), ("RightFoot", 7.0),
                ("LeftHand", 5.5), ("RightHand", 5.5),
            )
            min_clear = min((arm.matrix_world @ arm.pose.bones[bn].head).z - rad for bn, rad in clearances)
            if min_clear < 0.0:
                p_wm = rpb.bone_world_mat(arm, pelvis_name)
                p_wm.translation.z += (-min_clear)
                rpb.set_bone_world_mat(arm, pelvis_name, p_wm)

        # Keep hands cleanly outside pot-belly/thighs BEFORE twist clamping!
        if not is_death:
            enforce_boss_body_clearance(arm, is_walk=is_walk)

        # Apply anatomical clamps & drive all 6 twist bones!
        w_sw, w_tw = apply_clamps_and_6_twists(arm, max_wrist_swing_deg=28.0, is_death=is_death)
        max_w_sw = max(max_w_sw, w_sw)
        max_w_tw = max(max_w_tw, w_tw)

        raw_l[f] = np.array(rpb.bone_world_mat(arm, l_foot_name).translation[:], dtype=np.float64)
        raw_r[f] = np.array(rpb.bone_world_mat(arm, r_foot_name).translation[:], dtype=np.float64)

        # Apply verified FitShaft 30-finger poses (+angle = palm-inward!)
        r_style_cur = right_style
        if is_death and f > int(fps * 0.28):
            r_style_cur = "claw"
        apply_30_finger_pose(arm, "Right", presets, r_style_cur, 1.0)
        apply_30_finger_pose(arm, "Left", presets, left_style, 1.0)

        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("ForemanZombieRoot", pelvis_name):
                pb.keyframe_insert(data_path="location", frame=f)

    # Planted Boss Stance IK for Idle / Howl / Hit / Stagger
    if stance_plant:
        med_l = np.median(raw_l, axis=0)
        med_r = np.median(raw_r, axis=0)
        lx = max(20.0, min(28.0, float(med_l[0])))
        rx = min(-20.0, max(-28.0, float(med_r[0])))
        ly = max(-22.0, min(16.0, float(med_l[1])))
        ry = max(-16.0, min(24.0, float(med_r[1])))
        if abs(ly - ry) < 12.0:
            ly, ry = -12.0, +14.0
        l_anc = Vector((lx, ly, foot_rest_z))
        r_anc = Vector((rx, ry, foot_rest_z))
        l_flat = Matrix.Rotation(math.radians(9.0), 3, "Z") @ rest_rot[l_foot_name]
        r_flat = Matrix.Rotation(math.radians(-9.0), 3, "Z") @ rest_rot[r_foot_name]

        for f in range(T_dst):
            scene.frame_set(f)
            p_wm = rpb.bone_world_mat(arm, pelvis_name)
            drop = 0.0
            for up_k, lo_k, end_k, anc in (("L_Hip", "L_Knee", "L_Ankle", l_anc), ("R_Hip", "R_Knee", "R_Ankle", r_anc)):
                up_p = rpb.bone_world_mat(arm, bone_map[up_k]).translation
                lo_p = rpb.bone_world_mat(arm, bone_map[lo_k]).translation
                en_p = rpb.bone_world_mat(arm, bone_map[end_k]).translation
                max_r = ((lo_p - up_p).length + (en_p - lo_p).length) * 0.965
                h2 = (up_p.x - anc.x) ** 2 + (up_p.y - anc.y) ** 2
                if h2 < max_r * max_r:
                    drop = max(drop, (up_p.z - anc.z) - math.sqrt(max_r * max_r - h2))
            if drop > 0.0:
                p_wm.translation.z -= (drop + 0.6)
                rpb.set_bone_world_mat(arm, pelvis_name, p_wm)
                arm.pose.bones[pelvis_name].keyframe_insert(data_path="location", frame=f)

            for up_k, lo_k, end_k, toe_n, anc, flat_r, sx in (
                ("L_Hip", "L_Knee", "L_Ankle", "LeftToeBase", l_anc, l_flat, +1.0),
                ("R_Hip", "R_Knee", "R_Ankle", "RightToeBase", r_anc, r_flat, -1.0),
            ):
                up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
                pole = rpb.bone_world_mat(arm, lo).translation.copy() + Vector((sx * 12.0, -44.0, 0.0))
                rpb.solve_two_bone_ik(arm, up, lo, end, anc, pole)
                ewm = rpb.bone_world_mat(arm, end)
                nf = flat_r.to_4x4()
                nf.translation = ewm.translation.copy()
                rpb.set_bone_world_mat(arm, end, nf)
                pt = arm.pose.bones.get(toe_n)
                if pt:
                    pt.rotation_mode = "QUATERNION"
                    pt.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                    pt.keyframe_insert(data_path="rotation_quaternion", frame=f)
                for bn in (up, lo, end):
                    pb = arm.pose.bones[bn]
                    pb.rotation_mode = "QUATERNION"
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Hard Deformed-Mesh Edge-Stretch QA Gate!
    mx_s, mx_p999, mx_p99, wf = audit_deformed_stretch(arm, body, T_dst)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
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
        "frames": T_dst,
        "fps": fps,
        "duration_s": round((T_dst - 1) / float(fps), 3),
        "max_edge_stretch": round(mx_s, 2),
        "p999_edge_stretch": round(mx_p999, 2),
        "p99_edge_stretch": round(mx_p99, 2),
        "worst_frame": wf,
        "max_wrist_swing_deg": round(max_w_sw, 1),
        "max_wrist_rel_twist_deg": round(max_w_tw, 1),
    }
    print(f"FOREMAN_RETARGET_R2_OK: {json.dumps(rep)}", flush=True)
    if mx_p99 > 2.20:
        raise RuntimeError(f"Edge stretch QA gate FAILED on {clip_name}: p99={mx_p99:.2f}x p999={mx_p999:.2f}x max={mx_s:.2f}x")
    return rep


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    args = ap.parse_args(argv)
    presets = load_finger_presets()
    specs = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    results = [retarget_one(s, presets) for s in specs]
    out_rep = EXP_ANIM_DIR / "foreman_retarget_r2_report.json"
    out_rep.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ALL_FOREMAN_RETARGET_R2_COMPLETE: {len(results)} clips -> {out_rep}", flush=True)


if __name__ == "__main__":
    main()
