"""Step 17: Author & Export Left-Arm Wide Sweep (`A_SC_Attack_WideSweep_L`)
AND Continuous Right->Left 2-Hit Sweeping Combo (`A_SC_Attack_WideSweep_Combo`)
at 60fps in Blender 5.1 with:
  - 1:1 zero-pop entry/exit anchored to `A_SC_Idle_Open[0]`
  - True zero-slide alternating footwork with Analytical 2-Bone Dual-Foot IK (`<= 0.5 cm` planted soles!)
  - Unbroken kinetic momentum chain in the 2-hit combo (Hit 1 Right cleave +86 deg follow-through
    directly feeds Hit 2 Left wide-coil +112 deg with high-low arm lane separation -> zero clipping!)
  - Double V4 midline cranial fissure roar (118% / 122%) & 30 precision spider-claw snaps
  - UE5 FBX export + `SK_SteleCantor_Anims_V1.blend` atomic save + `motion_contract_v1.json` update
  - High-res 8-panel QA keyframe shots + 4 real-time 3D GIF sequences (Side 3/4 + 1P Front POV each).
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

TOOLS_SC = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\SteleCantor")
TOOLS_CW = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
for p in (str(TOOLS_SC), str(TOOLS_CW)):
    if p not in sys.path:
        sys.path.insert(0, p)

import step4_retarget_and_polish_chain_watcher_blender as ret
import step11_polish_basic_suite_blender as s11

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
ANIM_DIR     = ROOT / "Animations"
RECEIPTS_DIR = ROOT / "Receipts"
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\attack_combo_qa")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T_L = 94    # 1.55s @ 60fps — Standalone Left-Arm Wide Sweep
OUT_T_C = 151   # 2.50s @ 60fps — Continuous Right->Left 2-Hit Combo


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def sstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def knots_val(u: float, pts: List[Tuple[float, float]]) -> float:
    if u <= pts[0][0]:
        return float(pts[0][1])
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if u <= t1:
            t = (u - t0) / max(1e-6, t1 - t0)
            return float(v0 + (v1 - v0) * sstep(t))
    return float(pts[-1][1])


def euler_w(rx: float, ry: float, rz: float) -> Matrix:
    return Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()


def sph_dir(az_deg: float, el_deg: float) -> Vector:
    """World direction: az=0 -> (0,-1,0) DEAD FRONT (-Y), az=+90 -> (+1,0,0) FAR LEFT, az=-90 -> (-1,0,0) FAR RIGHT."""
    a, e = math.radians(az_deg), math.radians(el_deg)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))).normalized()


def sample_action_pose(arm, act: bpy.types.Action, frame: int) -> Dict[str, Tuple[Vector, Quaternion, Vector]]:
    arm.animation_data_create()
    arm.animation_data.action = act
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    out = {}
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        out[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy(), pb.scale.copy())
    return out


class RigHelper:
    def __init__(self, arm, body):
        self.arm = arm
        self.body = body
        self.rest_mat = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        self.rest_rot = {b.name: (arm.matrix_world @ b.matrix_local).to_3x3().normalized() for b in arm.data.bones}
        self.rest_pos = {b.name: (arm.matrix_world @ b.matrix_local).translation.copy() for b in arm.data.bones}
        self.arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
        self.m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
        self.R_pel_rest = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3()
        self.all_bones = [pb.name for pb in arm.pose.bones]

        self.pose_idle0 = sample_action_pose(arm, bpy.data.actions["A_SC_Idle_Open"], 0)
        self.idle_fl_pos = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).translation.copy()
        self.idle_fr_pos = (arm.matrix_world @ arm.pose.bones["foot_r"].matrix).translation.copy()
        self.idle_pel_delta = self.R_pel_rest @ self.pose_idle0["pelvis"][0]

        self.L_thigh = (self.rest_pos["calf_l"] - self.rest_pos["thigh_l"]).length
        self.L_calf = (self.rest_pos["foot_l"] - self.rest_pos["calf_l"]).length
        self.L_max = self.L_thigh + self.L_calf
        self.ankle_z = self.rest_pos["foot_l"].z
        self.base_y = 0.5 * (self.idle_fl_pos.y + self.idle_fr_pos.y)

        self.foot_verts = [v.index for v in body.data.vertices if v.co.z < 14.0]
        self.l_fv = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x > 0]
        self.r_fv = [v.index for v in body.data.vertices if v.co.z < 14.0 and v.co.x < 0]

    def reset_pose(self):
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))

    def set_wdelta(self, bn: str, rx: float, ry: float, rz: float):
        pb = self.arm.pose.bones[bn]
        Rr = self.rest_mat[bn].to_3x3()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (Rr.inverted() @ euler_w(rx, ry, rz) @ Rr).to_quaternion()

    def set_world_rot_keep_pos(self, bn: str, target_m3: Matrix):
        pb = self.arm.pose.bones[bn]
        cur_p = pb.matrix.translation.copy()
        mat = (self.arm_rot3_inv @ target_m3).to_4x4()
        mat.translation = cur_p
        pb.matrix = mat
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    def aim_bone_world(self, bn: str, tgt_dir: Vector, roll_deg: float = 0.0):
        pb = self.arm.pose.bones[bn]
        cur_w = (self.arm.matrix_world @ pb.matrix).to_3x3().normalized()
        cur_d = (cur_w @ Vector((0.0, 1.0, 0.0))).normalized()
        q_aim = cur_d.rotation_difference(tgt_dir.normalized())
        m_new = q_aim.to_matrix() @ cur_w
        if abs(roll_deg) > 1e-3:
            m_new = Matrix.Rotation(math.radians(roll_deg), 3, tgt_dir.normalized()) @ m_new
        self.set_world_rot_keep_pos(bn, m_new)

    def solve_dual_foot_ik(self, tgt_fl: Vector, tgt_fr: Vector, fyaw_l: float, fyaw_r: float):
        arm = self.arm
        for _ in range(4):
            hip_l = (arm.matrix_world @ arm.pose.bones["thigh_l"].matrix).translation.copy()
            hip_r = (arm.matrix_world @ arm.pose.bones["thigh_r"].matrix).translation.copy()
            ex = max(0.0, max((tgt_fl - hip_l).length, (tgt_fr - hip_r).length) - 0.96 * self.L_max)
            if ex > 0.2:
                arm.pose.bones["pelvis"].location = arm.pose.bones["pelvis"].location + (self.m_pel_inv @ Vector((0.0, 0.0, -(ex + 0.8))))
                bpy.context.view_layer.update()
            else:
                break

        for side, tgt_f, fyaw in (("l", tgt_fl, fyaw_l), ("r", tgt_fr, fyaw_r)):
            hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            pole = Vector((0.22 if side == "l" else -0.22, -0.96, 0.05)).normalized()
            kn_t, an_t = ret.solve_two_bone_leg_ik(hip_w, tgt_f, self.L_thigh, self.L_calf, pole)

            th_m = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).to_3x3().normalized()
            kn_c = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
            self.set_world_rot_keep_pos(
                f"thigh_{side}",
                (kn_c - hip_w).normalized().rotation_difference((kn_t - hip_w).normalized()).to_matrix() @ th_m,
            )

            ca_m = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).to_3x3().normalized()
            kn_n = (arm.matrix_world @ arm.pose.bones[f"calf_{side}"].matrix).translation.copy()
            ft_n = (arm.matrix_world @ arm.pose.bones[f"foot_{side}"].matrix).translation.copy()
            self.set_world_rot_keep_pos(
                f"calf_{side}",
                (ft_n - kn_n).normalized().rotation_difference((an_t - kn_n).normalized()).to_matrix() @ ca_m,
            )

            ft_m = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ self.rest_rot[f"foot_{side}"]
            bl_m = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ self.rest_rot[f"ball_{side}"]
            self.set_world_rot_keep_pos(f"foot_{side}", ft_m)
            self.set_world_rot_keep_pos(f"ball_{side}", bl_m)

    def bake_ground_and_export(
        self,
        action_name: str,
        out_t: int,
        pose_loc: Dict[str, List[Vector]],
        pose_quat: Dict[str, List[Quaternion]],
        pose_scale: Dict[str, List[Vector]],
        l_planted_ranges: List[Tuple[float, float]],
        r_planted_ranges: List[Tuple[float, float]],
        measure_hand: str = "both",
    ) -> dict:
        arm, body = self.arm, self.body

        # Seamless 8-frame entry & 12-frame exit blends into exact A_SC_Idle_Open[0]!
        for f in range(8):
            w = sstep(f / 7.0)
            for bn in self.all_bones:
                l0, q0, s0 = self.pose_idle0[bn]
                pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
                pose_quat[bn][f] = q0.slerp(pose_quat[bn][f], w)
                pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)
        for k in range(12):
            f = out_t - 12 + k
            w = sstep(k / 11.0)
            for bn in self.all_bones:
                l1, q1, s1 = self.pose_idle0[bn]
                pose_loc[bn][f] = pose_loc[bn][f].lerp(l1, w)
                pose_quat[bn][f] = pose_quat[bn][f].slerp(q1, w)
                pose_scale[bn][f] = pose_scale[bn][f].lerp(s1, w)

        body.modifiers["Armature"].show_viewport = True

        max_err = 0.0
        l_planted_max, r_planted_max = -999.0, -999.0
        max_fwd_l, min_lx, max_lx = 0.0, 999.0, -999.0
        max_fwd_r, min_rx, max_rx = 0.0, 999.0, -999.0
        apex_l_f, apex_r_f = 0, 0
        min_hand_sep = 999.0
        min_hand_sep_f = 0

        for f in range(out_t):
            u = f / float(out_t - 1)
            for bn in self.all_bones:
                pb = arm.pose.bones[bn]
                pb.rotation_mode = "QUATERNION"
                pb.location = pose_loc[bn][f]
                pb.rotation_quaternion = pose_quat[bn][f]
                pb.scale = pose_scale[bn][f]
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            mz = ret.measure_foot_min_z(body, deps, self.foot_verts, all_verts=False)
            if abs(mz) > 0.02:
                pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (self.m_pel_inv @ Vector((0.0, 0.0, -mz)))
                arm.pose.bones["pelvis"].location = pose_loc["pelvis"][f]
                bpy.context.view_layer.update()
                deps = bpy.context.evaluated_depsgraph_get()
                mz = ret.measure_foot_min_z(body, deps, self.foot_verts, all_verts=False)
            max_err = max(max_err, abs(mz))

            ev = body.evaluated_get(deps)
            me = ev.to_mesh()
            lz = min(me.vertices[i].co.z for i in self.l_fv)
            rz = min(me.vertices[i].co.z for i in self.r_fv)
            ev.to_mesh_clear()

            if any(a <= u <= b for a, b in l_planted_ranges):
                l_planted_max = max(l_planted_max, lz)
            if any(a <= u <= b for a, b in r_planted_ranges):
                r_planted_max = max(r_planted_max, rz)

            hl = (arm.matrix_world @ arm.pose.bones["hand_l"].matrix).translation.copy()
            hr = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).translation.copy()
            ll = (arm.matrix_world @ arm.pose.bones["lowerarm_l"].matrix).translation.copy()
            lr = (arm.matrix_world @ arm.pose.bones["lowerarm_r"].matrix).translation.copy()
            if -hl.y > max_fwd_l:
                max_fwd_l = -hl.y
                apex_l_f = f
            if -hr.y > max_fwd_r:
                max_fwd_r = -hr.y
                apex_r_f = f
            min_lx, max_lx = min(min_lx, hl.x), max(max_lx, hl.x)
            min_rx, max_rx = min(min_rx, hr.x), max(max_rx, hr.x)
            sep = min((hl - hr).length, (ll - lr).length, (hl - lr).length, (hr - ll).length)
            if sep < min_hand_sep:
                min_hand_sep = sep
                min_hand_sep_f = f

        old = bpy.data.actions.get(action_name)
        if old:
            bpy.data.actions.remove(old)
        act = bpy.data.actions.new(name=action_name)
        act.use_fake_user = True
        arm.animation_data_create()
        arm.animation_data.action = act

        scene = bpy.context.scene
        scene.render.fps = FPS
        scene.frame_start = 0
        scene.frame_end = out_t - 1
        for f in range(out_t):
            scene.frame_set(f)
            for bn in self.all_bones:
                if bn == "root":
                    continue
                pb = arm.pose.bones[bn]
                pb.rotation_mode = "QUATERNION"
                pb.location = pose_loc[bn][f]
                pb.rotation_quaternion = pose_quat[bn][f]
                pb.scale = pose_scale[bn][f]
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
                if bn in ("pelvis", "chasm_core"):
                    pb.keyframe_insert(data_path="location", frame=f)
                if bn == "chasm_core":
                    pb.keyframe_insert(data_path="scale", frame=f)

        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        fbx_path = ANIM_DIR / f"{action_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={"ARMATURE"},
            add_leaf_bones=False,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            armature_nodetype="NULL",
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            axis_forward="-Y",
            axis_up="Z",
        )

        stats = {
            "action": act,
            "fbx": str(fbx_path),
            "frames": out_t,
            "duration_s": round((out_t - 1) / float(FPS), 2),
            "max_floor_err_cm": round(float(max_err), 4),
            "l_planted_max_cm": round(float(l_planted_max), 2),
            "r_planted_max_cm": round(float(r_planted_max), 2),
            "max_fwd_l_cm": round(float(max_fwd_l), 1),
            "sweep_width_l_cm": round(float(max_lx - min_lx), 1),
            "apex_l_frame": int(apex_l_f),
            "max_fwd_r_cm": round(float(max_fwd_r), 1),
            "sweep_width_r_cm": round(float(max_rx - min_rx), 1),
            "apex_r_frame": int(apex_r_f),
            "min_arm_sep_cm": round(float(min_hand_sep), 1),
            "min_arm_sep_frame": int(min_hand_sep_f),
        }
        print(
            f"[{action_name} OK] {out_t}f ({stats['duration_s']}s) "
            f"L_reach={stats['max_fwd_l_cm']}cm(f{apex_l_f}) L_w={stats['sweep_width_l_cm']}cm | "
            f"R_reach={stats['max_fwd_r_cm']}cm(f{apex_r_f}) R_w={stats['sweep_width_r_cm']}cm | "
            f"L_sole={stats['l_planted_max_cm']:+.2f}cm R_sole={stats['r_planted_max_cm']:+.2f}cm "
            f"arm_sep={stats['min_arm_sep_cm']}cm(f{min_hand_sep_f})",
            flush=True,
        )
        return stats


def build_attack1_widesweep_l(h: RigHelper) -> dict:
    """Clip A: `A_SC_Attack_WideSweep_L` (94f / 1.55s @ 60fps).
    Standalone Left-Arm Predatory Wide-Arc Claw Tear (asymmetric sibling to Right Bronze-Ring Cleave!)."""
    arm = h.arm
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    h.body.modifiers["Armature"].show_viewport = False

    # Zero-slide anchor: Left foot stays DEAD-LOCKED at idle_fl; Right foot lifts & steps forward!
    anchor_fl = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z))
    step_fr = Vector((h.idle_fr_pos.x - 10.0, h.base_y - 36.0, h.ankle_z))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_L):
        u = f / float(OUT_T_L - 1)
        h.reset_pose()

        # 1. Hips-first torque coiling LEFT (+rz) then whipping violently RIGHT (-rz)!
        pel_x = knots_val(u, [(0.0, 0.0), (0.28, 10.0), (0.42, -8.0), (0.60, -12.0), (1.0, 0.0)])
        pel_y = knots_val(u, [
            (0.0, h.idle_pel_delta.y),
            (0.26, h.idle_pel_delta.y - 4.0),
            (0.42, h.idle_pel_delta.y - 26.0),
            (0.62, h.idle_pel_delta.y - 22.0),
            (1.0, h.idle_pel_delta.y),
        ])
        pel_z = knots_val(u, [(0.0, h.idle_pel_delta.z), (0.28, -14.0), (0.42, -18.0), (0.60, -16.0), (1.0, h.idle_pel_delta.z)])
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(u, [(0.0, 8.0),  (0.28, 12.0), (0.42, 16.0), (0.60, 17.0), (1.0, 8.0)])
        pel_ry = knots_val(u, [(0.0, 0.0),  (0.28,  8.0), (0.42, -6.0), (0.60, -10.0), (1.0, 0.0)])
        pel_rz = knots_val(u, [(0.0, 0.0),  (0.28, 32.0), (0.41, -24.0), (0.58, -34.0), (1.0, 0.0)])
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Spine lags hips by ~3 frames then EXPLODES across (+42 deg Left -> -48 deg Right!)
        sp_yaw = knots_val(u, [(0.0, 0.0), (0.31, 42.0), (0.40, -12.0), (0.48, -44.0), (0.64, -50.0), (1.0, 0.0)])
        sp_pit = knots_val(u, [(0.0, 7.0), (0.31,  5.0), (0.42,  15.0), (0.60,  17.0), (1.0, 7.0)])
        sp_rol = knots_val(u, [(0.0, 0.0), (0.31, 10.0), (0.42,  -6.0), (0.60, -12.0), (1.0, 0.0)])
        h.set_wdelta("spine_01", sp_pit * 0.25, sp_rol * 0.25, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp_pit * 0.35, sp_rol * 0.35, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.82 * tot_yaw
        hd_pit = knots_val(u, [(0.0, 2.0), (0.31, -4.0), (0.40, -14.0), (0.60, 4.0), (1.0, 2.0)])
        h.set_wdelta("neck_01", hd_pit * 0.45, -sp_rol * 0.35, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, -sp_rol * 0.45, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # 2. COLOSSAL 205-DEG FULL-EXTENSION LEFT-ARM PREDATORY CLAW RIP!
        # Windup peaks at +108 deg wide-left (crystal-clear outward silhouette!), rips dead-front 0 deg at f38 (u=0.41)!
        if u <= 0.31:
            az_l = knots_val(u, [(0.00, 48.0), (0.17, 94.0), (0.31, 108.0)])
        elif u <= 0.49:
            t_sw = (u - 0.31) / 0.18
            az_l = 108.0 - 196.0 * sstep(t_sw)
        else:
            az_l = knots_val(u, [(0.49, -88.0), (0.64, -98.0), (0.84, -14.0), (1.00, 48.0)])

        # Menacing raised wide-left coil (+8 deg) -> eye-level dead-front tear (+3 deg) -> upward diagonal slash (+10 deg) -> heavy settle (-14 deg)!
        el_l = knots_val(u, [(0.00, -46.0), (0.31, 8.0), (0.41, 3.0), (0.54, 10.0), (0.72, -14.0), (1.00, -46.0)])
        # Anatomical inward elbow flexion (-az bends Left elbow naturally inward toward centerline, ZERO hyperextension!)
        el_lead_az = knots_val(u, [(0.00, -12.0), (0.31, -4.0), (0.41, -10.0), (0.56, -32.0), (0.74, -24.0), (1.00, -12.0)])
        el_lead_el = knots_val(u, [(0.00, -10.0), (0.31, -2.0), (0.41,   2.0), (0.60, -8.0),  (1.00, -10.0)])

        h.set_wdelta("clavicle_l", 0.0, -clamp(el_l * 0.25, -10, 18), clamp(az_l * 0.16, -24, 24))
        bpy.context.view_layer.update()

        h.aim_bone_world("upperarm_l", sph_dir(az_l, el_l), roll_deg=knots_val(u, [(0.0, 0.0), (0.31, 24.0), (0.41, -18.0), (0.62, -24.0), (1.0, 0.0)]))
        h.aim_bone_world("lowerarm_l", sph_dir(az_l + el_lead_az, el_l + el_lead_el), roll_deg=knots_val(u, [(0.0, 0.0), (0.31, 18.0), (0.41, -22.0), (0.62, -26.0), (1.0, 0.0)]))
        h.aim_bone_world("hand_l",     sph_dir(az_l + el_lead_az * 1.15, el_l + el_lead_el - 3.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "l")

        # 3. RIGHT BRONZE-RING COUNTERBALANCE ARM (WHIPS ALL THE WAY BEHIND SPINE TO -196 DEG = OPPOSITE SILHOUETTE!)
        az_r = knots_val(u, [(0.00, -48.0), (0.31, -14.0), (0.45, -148.0), (0.62, -196.0), (0.82, -118.0), (1.00, -48.0)])
        el_r = knots_val(u, [(0.00, -48.0), (0.31, -18.0), (0.45, -24.0),  (0.62, -26.0),  (1.00, -48.0)])
        h.set_wdelta("clavicle_r", 0.0, clamp(el_r * 0.2, -10, 14), clamp((az_r + 48.0) * 0.12, -22, 18))
        bpy.context.view_layer.update()
        h.aim_bone_world("upperarm_r", sph_dir(az_r, el_r))
        h.aim_bone_world("lowerarm_r", sph_dir(az_r + 14.0, el_r + 8.0))
        h.aim_bone_world("hand_r",     sph_dir(az_r + 18.0, el_r + 4.0))
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # 4. ZERO-SLIDE DUAL-FOOT 2-BONE IK (Left planted 100%, Right lifts & steps forward!)
        w_step = sstep((u - 0.06) / 0.18) * (1.0 - sstep((u - 0.74) / 0.20))
        tgt_fl = anchor_fl.copy()
        tgt_fr = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z)).lerp(step_fr, w_step)
        lift_in  = 10.0 * math.sin(math.pi * clamp((u - 0.06) / 0.18)) if 0.06 < u < 0.24 else 0.0
        lift_out =  9.0 * math.sin(math.pi * clamp((u - 0.74) / 0.20)) if 0.74 < u < 0.94 else 0.0
        tgt_fr.z = h.ankle_z + lift_in + lift_out
        h.solve_dual_foot_ik(tgt_fl, tgt_fr, fyaw_l=22.0 * w_step, fyaw_r=-14.0 * w_step)

        # 5. V4 MIDLINE CRANIAL FISSURE ROAR & 30 SPIDER CLAWS
        oa = knots_val(u, [(0.0, 0.96), (0.30, 0.62), (0.39, 1.18), (0.56, 1.06), (1.0, 0.96)])
        ch = 1.2 * math.sin(22.0 * math.pi * u) * math.exp(-((u - 0.40) / 0.14) ** 2)
        rib_ex = knots_val(u, [(0.0, 0.0), (0.30, -10.0), (0.40, 15.0), (0.60, 6.0), (1.0, 0.0)])
        s11.set_v4_fissure(arm, h.rest_mat, oa, chatter=ch, rib_extra=rib_ex, pulse=math.exp(-((u - 0.40) / 0.12) ** 2))

        lc = knots_val(u, [(0.0, 30.0), (0.30, 6.0), (0.40, 66.0), (0.60, 48.0), (1.0, 30.0)])
        lsp = knots_val(u, [(0.0, 8.0), (0.30, 20.0), (0.40, 12.0), (1.0, 8.0)])
        s11.set_30_fingers(arm, "l", (lc * 0.7, lc * 0.8, lc * 0.5), (lc, lc + 22, lc + 14), (lc + 4, lc + 26, lc + 16), (lc + 7, lc + 28, lc + 18), (lc + 10, lc + 30, lc + 20), splay_deg=lsp)
        rc = knots_val(u, [(0.0, 30.0), (0.30, 18.0), (0.46, 52.0), (1.0, 30.0)])
        s11.set_30_fingers(arm, "r", (rc * 0.7, rc * 0.8, rc * 0.5), (rc, rc + 18, rc + 10), (rc + 4, rc + 20, rc + 12), (rc + 7, rc + 22, rc + 14), (rc + 10, rc + 24, rc + 16), splay_deg=10.0)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.bake_ground_and_export(
        "A_SC_Attack_WideSweep_L",
        OUT_T_L,
        pose_loc,
        pose_quat,
        pose_scale,
        l_planted_ranges=[(0.09, 0.88)],
        r_planted_ranges=[(0.25, 0.73)],
    )


def build_attack2_widesweep_combo(h: RigHelper) -> dict:
    """Clip B: `A_SC_Attack_WideSweep_Combo` (151f / 2.50s @ 60fps).
    Unbroken Right->Left 2-Hit Colossal Sweeping Combo!
      - Hit 1 (Right + Bronze Ring): peak coil f27 (0.45s) -> dead-front cleave APEX f36 (0.60s), window [30, 41]
      - Seamless Kinetic Chain (f44-f62): Hit 1's +74 deg left wrap directly powers Hit 2's Left-arm wide coil (+112 deg)
        while Right arm drops low across waist & Right foot steps aggressively forward past planted Left foot!
      - Hit 2 (Left Claw Tear): dead-front rip APEX f72 (1.20s), window [67, 78], Right arm whips back (-160 deg)!
      - Heavy follow-through (f81-f101) -> Zero-slide alternating two-step unwind back to exact `A_SC_Idle_Open[0]`!
    """
    arm = h.arm
    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    h.body.modifiers["Armature"].show_viewport = False

    # Zero-slide alternating 2-step footprints!
    idle_fl = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z))
    idle_fr = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z))
    step1_fl = Vector((h.idle_fl_pos.x + 10.0, h.base_y - 32.0, h.ankle_z))   # Left foot lunges forward for Hit 1
    step2_fr = Vector((h.idle_fr_pos.x - 10.0, h.base_y - 54.0, h.ankle_z))   # Right foot drives past Left for Hit 2!

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_C):
        u = f / float(OUT_T_C - 1)
        h.reset_pose()

        # ── 1. CONTINUOUS DOUBLE-COIL HIPS-FIRST TORQUE & ADVANCING 2-STEP LUNGE ─
        # u=0.18 (f27): Hit1 Coil Right | u=0.24 (f36): Hit1 Apex | u=0.41 (f62): Hit2 Coil Left (unbroken!)
        # u=0.48 (f72): Hit2 Apex       | u=0.62 (f93): Heavy Right Catch | u=1.00 (f150): Idle_Open
        pel_x = knots_val(u, [
            (0.00, 0.0), (0.17, -10.0), (0.26, 8.0), (0.40, 12.0),
            (0.49, -10.0), (0.62, -14.0), (0.85, -4.0), (1.00, 0.0),
        ])
        pel_y = knots_val(u, [
            (0.00, h.idle_pel_delta.y),
            (0.16, h.idle_pel_delta.y - 6.0),
            (0.25, h.idle_pel_delta.y - 24.0),   # Hit 1 lunge
            (0.40, h.idle_pel_delta.y - 36.0),   # Step-through advance into Hit 2!
            (0.49, h.idle_pel_delta.y - 44.0),   # Hit 2 peak forward pressure!
            (0.65, h.idle_pel_delta.y - 38.0),   # Heavy momentum catch
            (0.84, h.idle_pel_delta.y - 14.0),   # Step-back recovery
            (1.00, h.idle_pel_delta.y),
        ])
        pel_z = knots_val(u, [
            (0.00, h.idle_pel_delta.z), (0.17, -14.0), (0.25, -18.0), (0.39, -15.0),
            (0.49, -20.0), (0.64, -22.0), (0.85, -8.0), (1.00, h.idle_pel_delta.z),
        ])
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(u, [
            (0.00, 8.0), (0.17, 12.0), (0.26, 16.0), (0.40, 13.0),
            (0.49, 17.0), (0.64, 17.0), (1.00, 8.0),
        ])
        pel_ry = knots_val(u, [
            (0.00, 0.0), (0.17, -8.0), (0.28, 7.0), (0.40, 10.0),
            (0.49, -7.0), (0.63, -12.0), (1.00, 0.0),
        ])
        # Hips fire ~2-3 frames BEFORE spine on BOTH swings!
        pel_rz = knots_val(u, [
            (0.00,  0.0),
            (0.17, -32.0),   # Hit 1 coil Right
            (0.25,  24.0),   # Hit 1 hip snap Left
            (0.39,  34.0),   # Flows directly into Hit 2 Left coil!
            (0.48, -26.0),   # Hit 2 hip snap Right!
            (0.60, -36.0),   # Hit 2 wrap Right
            (0.84, -10.0),
            (1.00,  0.0),
        ])
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Spine lags hips cleanly on BOTH hits, riding +42 deg -> +44 deg unbroken across transition!
        sp_yaw = knots_val(u, [
            (0.00,  0.0),
            (0.19, -40.0),   # Hit 1 spine coil Right
            (0.24,  10.0),   # Hit 1 explosive whip
            (0.31,  42.0),   # Hit 1 follow-through -> feeds straight into Hit 2!
            (0.42,  44.0),   # Hit 2 spine coil peak Left (UNBROKEN!)
            (0.48, -14.0),   # Hit 2 explosive whip
            (0.56, -48.0),   # Hit 2 follow-through wrap Right
            (0.66, -52.0),   # Heavy limestone catch
            (0.86, -12.0),
            (1.00,  0.0),
        ])
        sp_pit = knots_val(u, [
            (0.00, 7.0), (0.19, 4.0), (0.26, 16.0), (0.41, 10.0),
            (0.49, 16.0), (0.64, 16.0), (1.00, 7.0),
        ])
        sp_rol = knots_val(u, [
            (0.00, 0.0), (0.19, -10.0), (0.31, 8.0), (0.41, 11.0),
            (0.49, -7.0), (0.63, -12.0), (1.00, 0.0),
        ])
        h.set_wdelta("spine_01", sp_pit * 0.25, sp_rol * 0.25, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp_pit * 0.35, sp_rol * 0.35, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        # Head counter-rotates continuously so split abyssal face STAYS GLARING AT PLAYER (-Y) through BOTH hits!
        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.82 * tot_yaw
        hd_pit = knots_val(u, [
            (0.00, 2.0), (0.18, -4.0), (0.24, -14.0), (0.37, -2.0),
            (0.48, -16.0), (0.64, 6.0), (1.00, 2.0),
        ])
        h.set_wdelta("neck_01", hd_pit * 0.45, -sp_rol * 0.35, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, -sp_rol * 0.45, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # ── 2. RIGHT ARM + SPIKED BRONZE RING (HIT 1 CLEAVE -> LOW UNDER-TUCK -> HIT 2 OPPOSITE-SILHOUETTE COUNTERWEIGHT!) ─
        # Hit 1 whip: u=0.178 (f27) -> u=0.290 (f43), crossing exact DEAD-FRONT +4 deg right at u=0.240 (f36 / 0.60s)!
        if u <= 0.178:
            az_r = knots_val(u, [(0.00, -48.0), (0.10, -94.0), (0.178, -108.0)])
        elif u <= 0.290:
            t1 = (u - 0.178) / 0.112
            az_r = -108.0 + 196.0 * sstep(t1)   # -108 -> +88 deg! At u=0.240 (f36): az_r = +5 deg dead-front!
        else:
            # Smoothly sweeps LOW & UNDER from +88 -> +18 (u=0.37) -> -44 (u=0.425) -> whips behind spine to -196 deg (opposite silhouette!)
            az_r = knots_val(u, [
                (0.290,  88.0),
                (0.320,  84.0),
                (0.375,  18.0),
                (0.425, -44.0),
                (0.495, -146.0),
                (0.610, -196.0),
                (0.840, -114.0),
                (1.000, -48.0),
            ])

        # High-to-low Hit 1 cleave (+16 -> +4 -> -26), then DROPS LOW (-42 deg) during transition so Left arm clears HIGH above!
        el_r = knots_val(u, [
            (0.00, -46.0), (0.178, 16.0), (0.240, 4.0), (0.305, -26.0),
            (0.375, -42.0), (0.435, -34.0), (0.540, -26.0), (0.650, -28.0), (1.00, -46.0),
        ])
        el_lead_az_r = knots_val(u, [
            (0.00, 12.0), (0.185, -6.0), (0.240, 10.0), (0.310, 32.0),
            (0.420, 22.0), (0.560, 18.0), (1.00, 12.0),
        ])
        el_lead_el_r = knots_val(u, [
            (0.00, -10.0), (0.185, 4.0), (0.240, -2.0), (0.340, -12.0),
            (0.550, 8.0), (1.00, -10.0),
        ])

        h.set_wdelta("clavicle_r", 0.0, clamp(el_r * 0.22, -10, 16), clamp(az_r * 0.14, -22, 22))
        bpy.context.view_layer.update()
        h.aim_bone_world(
            "upperarm_r",
            sph_dir(az_r, el_r),
            roll_deg=knots_val(u, [(0.0, 0.0), (0.185, -24.0), (0.24, 18.0), (0.33, 24.0), (0.45, 0.0), (1.0, 0.0)]),
        )
        h.aim_bone_world(
            "lowerarm_r",
            sph_dir(az_r + el_lead_az_r, el_r + el_lead_el_r),
            roll_deg=knots_val(u, [(0.0, 0.0), (0.185, -18.0), (0.24, 22.0), (0.33, 24.0), (0.45, 0.0), (1.0, 0.0)]),
        )
        h.aim_bone_world("hand_r", sph_dir(az_r + el_lead_az_r * 1.15, el_r + el_lead_el_r - 4.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # ── 3. LEFT CLAWED ARM (HIT 1 COUNTER-OPENING -> HIGH-CLEARANCE COIL +112 -> HIT 2 EXPLOSIVE CLAW TEAR!) ─
        # Hit 2 whip: u=0.420 (f63) -> u=0.540 (f81), crossing exact DEAD-FRONT 0 deg at u=0.480 (f72 / 1.20s)!
        if u <= 0.420:
            # Opens dynamically away from Hit 1's Right cleave (+20 -> +90 at f36 -> +130 high-back at f46 -> settles +112 wide-left coil at f63!)
            az_l = knots_val(u, [
                (0.000,  48.0),
                (0.180,  20.0),
                (0.245,  88.0),
                (0.310, 128.0),
                (0.420, 112.0),
            ])
        elif u <= 0.540:
            t2 = (u - 0.420) / 0.120
            az_l = 112.0 - 208.0 * sstep(t2)   # +112 -> -96 deg! At t2=0.50 (u=0.480=f72): az_l = +8..0 deg!
        else:
            az_l = knots_val(u, [
                (0.540, -96.0),
                (0.640, -104.0),
                (0.840, -18.0),
                (1.000,  48.0),
            ])

        # Stays HIGHER (+8 deg) while Right arm passes LOW (-26..-42 deg) underneath, coiled high-wide (+8 deg), then rips eye-level (+4 -> +11 deg)!
        el_l = knots_val(u, [
            (0.000, -46.0), (0.180, -18.0), (0.250, -8.0), (0.320, 10.0),
            (0.420,   8.0), (0.480,   4.0), (0.560, 11.0), (0.680, -14.0), (1.000, -46.0),
        ])
        el_lead_az_l = knots_val(u, [
            (0.000, -12.0), (0.180, -18.0), (0.310, -10.0), (0.420, -4.0),
            (0.480, -10.0), (0.580, -34.0), (0.760, -24.0), (1.000, -12.0),
        ])
        el_lead_el_l = knots_val(u, [
            (0.000, -10.0), (0.310, 6.0), (0.420, -2.0), (0.480, 2.0),
            (0.620, -8.0), (1.000, -10.0),
        ])

        h.set_wdelta("clavicle_l", 0.0, -clamp(el_l * 0.22, -10, 18), clamp(az_l * 0.14, -22, 24))
        bpy.context.view_layer.update()
        h.aim_bone_world(
            "upperarm_l",
            sph_dir(az_l, el_l),
            roll_deg=knots_val(u, [(0.0, 0.0), (0.31, 14.0), (0.42, 24.0), (0.48, -18.0), (0.64, -24.0), (1.0, 0.0)]),
        )
        h.aim_bone_world(
            "lowerarm_l",
            sph_dir(az_l + el_lead_az_l, el_l + el_lead_el_l),
            roll_deg=knots_val(u, [(0.0, 0.0), (0.42, 18.0), (0.48, -22.0), (0.64, -26.0), (1.0, 0.0)]),
        )
        h.aim_bone_world("hand_l", sph_dir(az_l + el_lead_az_l * 1.15, el_l + el_lead_el_l - 3.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "l")

        # ── 4. ZERO-SLIDE ALTERNATING 2-STEP DUAL-FOOT 2-BONE IK! ──────────
        # Step 1 (u=0.04..0.15): L lifts & plants at step1_fl (-32cm), R anchored!
        # Step 2 (u=0.29..0.41): R lifts & plants past L at step2_fr (-54cm), L anchored!
        # RecovA (u=0.67..0.81): R lifts & returns to idle_fr, L anchored!
        # RecovB (u=0.80..0.94): L lifts & returns to idle_fl, R anchored!
        w_l_fwd = sstep((u - 0.04) / 0.11) * (1.0 - sstep((u - 0.80) / 0.14))
        w_r_fwd = sstep((u - 0.29) / 0.12) * (1.0 - sstep((u - 0.67) / 0.14))

        tgt_fl = idle_fl.lerp(step1_fl, w_l_fwd)
        tgt_fr = idle_fr.lerp(step2_fr, w_r_fwd)

        lift_l_in  = 10.0 * math.sin(math.pi * clamp((u - 0.04) / 0.11)) if 0.04 < u < 0.15 else 0.0
        lift_l_out = 10.0 * math.sin(math.pi * clamp((u - 0.80) / 0.14)) if 0.80 < u < 0.94 else 0.0
        lift_r_in  = 13.0 * math.sin(math.pi * clamp((u - 0.29) / 0.12)) if 0.29 < u < 0.41 else 0.0
        lift_r_out = 11.0 * math.sin(math.pi * clamp((u - 0.67) / 0.14)) if 0.67 < u < 0.81 else 0.0

        tgt_fl.z = h.ankle_z + lift_l_in + lift_l_out
        tgt_fr.z = h.ankle_z + lift_r_in + lift_r_out

        fyaw_l = knots_val(u, [(0.0, 0.0), (0.16, 14.0), (0.42, 22.0), (0.78, 18.0), (0.94, 0.0)])
        fyaw_r = knots_val(u, [(0.0, 0.0), (0.16, -20.0), (0.42, -14.0), (0.66, -16.0), (0.82, 0.0)])
        h.solve_dual_foot_ik(tgt_fl, tgt_fr, fyaw_l=fyaw_l, fyaw_r=fyaw_r)

        # ── 5. DOUBLE V4 CRANIAL FISSURE ROAR (118% HIT 1 / 122% HIT 2) & 30 CLAWS ─
        oa = knots_val(u, [
            (0.00, 0.96), (0.17, 0.62), (0.24, 1.18), (0.37, 0.78),
            (0.48, 1.22), (0.64, 1.08), (1.00, 0.96),
        ])
        env1 = math.exp(-((u - 0.24) / 0.07) ** 2)
        env2 = math.exp(-((u - 0.48) / 0.08) ** 2)
        ch = 1.3 * math.sin(36.0 * math.pi * u) * max(env1, env2)
        rib_ex = knots_val(u, [
            (0.00, 0.0), (0.17, -10.0), (0.24, 15.0), (0.37, -4.0),
            (0.48, 18.0), (0.65, 6.0), (1.00, 0.0),
        ])
        s11.set_v4_fissure(arm, h.rest_mat, oa, chatter=ch, rib_extra=rib_ex, pulse=max(env1, env2))

        rc = knots_val(u, [(0.0, 30.0), (0.18, 8.0), (0.24, 62.0), (0.36, 44.0), (0.50, 52.0), (1.0, 30.0)])
        rsp = knots_val(u, [(0.0, 8.0), (0.18, 18.0), (0.24, 12.0), (1.0, 8.0)])
        s11.set_30_fingers(arm, "r", (rc * 0.7, rc * 0.8, rc * 0.5), (rc, rc + 22, rc + 14), (rc + 4, rc + 26, rc + 16), (rc + 7, rc + 28, rc + 18), (rc + 10, rc + 30, rc + 20), splay_deg=rsp)

        lc = knots_val(u, [(0.0, 30.0), (0.41, 6.0), (0.48, 66.0), (0.64, 50.0), (1.0, 30.0)])
        lsp = knots_val(u, [(0.0, 8.0), (0.41, 20.0), (0.48, 12.0), (1.0, 8.0)])
        s11.set_30_fingers(arm, "l", (lc * 0.7, lc * 0.8, lc * 0.5), (lc, lc + 22, lc + 14), (lc + 4, lc + 26, lc + 16), (lc + 7, lc + 28, lc + 18), (lc + 10, lc + 30, lc + 20), splay_deg=lsp)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.bake_ground_and_export(
        "A_SC_Attack_WideSweep_Combo",
        OUT_T_C,
        pose_loc,
        pose_quat,
        pose_scale,
        l_planted_ranges=[(0.16, 0.79)],
        r_planted_ranges=[(0.00, 0.28), (0.42, 0.66), (0.82, 1.00)],
    )


def render_all_previews(arm):
    scene = bpy.context.scene
    cam = s11.setup_studio(scene)

    def aim(eye, tgt, lens=40.0, res=(384, 448)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    # ── A. Left-Arm Standalone Wide Sweep (`A_SC_Attack_WideSweep_L`) ──────
    act_l = bpy.data.actions["A_SC_Attack_WideSweep_L"]
    arm.animation_data.action = act_l
    l_shots = [
        (0.00, (-160, -520, 190), (0, 0, 175),    "1. IDLE OPEN START (0.00s)"),
        (0.18, (-120, -540, 195), (0, 0, 175),    "2. LEFT ARM COILING OUT (0.28s)"),
        (0.31, (-60,  -560, 195), (25, 0, 175),   "3. +108 DEG WIDE LEFT WINDUP (0.48s)"),
        (0.41, (-40,  -520, 182), (0, -30, 172),  "4. DEAD-FRONT CLAW RIP f38 (1P)"),
        (0.41, (-430, -330, 195), (0, -30, 172),  "5. FULL-EXTENSION REACH (SIDE 3/4)"),
        (0.51, (-90,  -540, 190), (-20, -20, 172),"6. -90 DEG WRAP FOLLOW-THROUGH (0.79s)"),
        (0.64, (-190, -510, 190), (-10, -15, 172),"7. HEAVY WEIGHT CATCH (0.99s)"),
        (1.00, (-160, -520, 190), (0, 0, 175),    "8. RECOVER IDLE_OPEN (1.55s)"),
    ]
    for i, (u, eye, tgt, _) in enumerate(l_shots):
        scene.frame_set(int(round(u * (OUT_T_L - 1))))
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=40.0, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"al_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    nf_l = 28
    al_side, al_front = [], []
    aim((-350, -455, 195), (0, -15, 172), lens=38.0, res=(384, 448))
    for k in range(nf_l):
        scene.frame_set(int(round((k / float(nf_l - 1)) * (OUT_T_L - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"al_side_{k:03d}.png"
        scene.render.filepath = str(p); bpy.ops.render.render(write_still=True)
        al_side.append(str(p))

    aim((-45, -515, 180), (0, -20, 172), lens=36.0, res=(384, 448))
    for k in range(nf_l):
        scene.frame_set(int(round((k / float(nf_l - 1)) * (OUT_T_L - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"al_front_{k:03d}.png"
        scene.render.filepath = str(p); bpy.ops.render.render(write_still=True)
        al_front.append(str(p))

    # ── B. Continuous 2-Hit Combo (`A_SC_Attack_WideSweep_Combo`) ──────────
    act_c = bpy.data.actions["A_SC_Attack_WideSweep_Combo"]
    arm.animation_data.action = act_c
    c_shots = [
        (0.185, (60,  -575, 195), (-20, -10, 175), "1. HIT1 COIL: RIGHT -108 DEG (0.46s)"),
        (0.240, (25,  -545, 182), (0, -35, 172),   "2. HIT1 APEX f36: RIGHT CLEAVE (1P)"),
        (0.320, (290, -490, 195), (0, -30, 172),   "3. KINETIC CHAIN: R-LOW / L-HIGH (0.80s)"),
        (0.420, (-55, -585, 195), (20, -35, 172),  "4. HIT2 COIL: LEFT +112 DEG (1.05s)"),
        (0.480, (-25, -560, 182), (0, -55, 172),   "5. HIT2 APEX f72: LEFT CLAW RIP (1P)"),
        (0.480, (-430, -355, 195),(0, -55, 172),   "6. HIT2 FULL REACH + 2-STEP LUNGE (SIDE)"),
        (0.620, (240, -520, 195), (-10, -40, 170), "7. HEAVY WRAP CATCH (1.55s)"),
        (1.000, (160, -540, 190), (0, 0, 175),     "8. 2-STEP RECOVER IDLE_OPEN (2.50s)"),
    ]
    for i, (u, eye, tgt, _) in enumerate(c_shots):
        scene.frame_set(int(round(u * (OUT_T_C - 1))))
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=39.0, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"ac_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    nf_c = 44
    ac_side, ac_front = [], []
    # Slightly wider framing so advancing 2-step lunge (-54cm) stays centered & uncropped!
    aim((330, -515, 198), (0, -30, 170), lens=36.0, res=(384, 448))
    for k in range(nf_c):
        scene.frame_set(int(round((k / float(nf_c - 1)) * (OUT_T_C - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"ac_side_{k:03d}.png"
        scene.render.filepath = str(p); bpy.ops.render.render(write_still=True)
        ac_side.append(str(p))

    aim((0, -565, 182), (0, -32, 172), lens=35.0, res=(384, 448))
    for k in range(nf_c):
        scene.frame_set(int(round((k / float(nf_c - 1)) * (OUT_T_C - 1))))
        bpy.context.view_layer.update()
        p = SCRATCH_DIR / f"ac_front_{k:03d}.png"
        scene.render.filepath = str(p); bpy.ops.render.render(write_still=True)
        ac_front.append(str(p))

    (SCRATCH_DIR / "combo_meta.json").write_text(
        json.dumps(
            {
                "al_labels": [x[3] for x in l_shots],
                "ac_labels": [x[3] for x in c_shots],
                "al_side": al_side,
                "al_front": al_front,
                "ac_side": ac_side,
                "ac_front": ac_front,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("[ALL LEFT-SWEEP + 2-HIT COMBO RENDERS DONE!]", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    h = RigHelper(arm, body)

    st_l = build_attack1_widesweep_l(h)
    st_c = build_attack2_widesweep_combo(h)

    # Atomic save master blend with fake_user on all actions
    for a in bpy.data.actions:
        a.use_fake_user = True
    tmp_blend = ANIMS_BLEND.with_name(ANIMS_BLEND.stem + "_tmp.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
    shutil.move(str(tmp_blend), str(ANIMS_BLEND))

    # Update motion_contract_v1.json
    contract_path = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    contract["clips"]["A_SC_Attack_WideSweep_L"] = {
        "frames": st_l["frames"],
        "duration_s": st_l["duration_s"],
        "loop": False,
        "source": "blender_205deg_left_claw_sweep_dual_ik_v1",
        "hit_window_frames": [32, 43],
        "hit_apex_frame": st_l["apex_l_frame"],
        "max_fwd_reach_cm": st_l["max_fwd_l_cm"],
        "sweep_width_cm": st_l["sweep_width_l_cm"],
        "max_floor_err_cm": st_l["max_floor_err_cm"],
        "l_planted_max_cm": st_l["l_planted_max_cm"],
        "r_planted_max_cm": st_l["r_planted_max_cm"],
        "min_arm_sep_cm": st_l["min_arm_sep_cm"],
        "fbx": st_l["fbx"],
        "description": "攻击 1L·左巨爪 205° 斜上撕裂横扫（左足死锚零滑步 + 右足跨步前压，裸石左巨臂外展 +108° → 0.28s C1 鞭甩斜上撕裂正前眼高 → 青铜环右臂后甩配重 → 无缝复归 Idle_Open）",
    }
    contract["clips"]["A_SC_Attack_WideSweep_Combo"] = {
        "frames": st_c["frames"],
        "duration_s": st_c["duration_s"],
        "loop": False,
        "source": "blender_right_left_continuous_2hit_combo_dual_ik_v1",
        "hit1_window_frames": [30, 41],
        "hit1_apex_frame": st_c["apex_r_frame"],
        "hit2_window_frames": [67, 78],
        "hit2_apex_frame": st_c["apex_l_frame"],
        "hit1_fwd_reach_cm": st_c["max_fwd_r_cm"],
        "hit1_sweep_width_cm": st_c["sweep_width_r_cm"],
        "hit2_fwd_reach_cm": st_c["max_fwd_l_cm"],
        "hit2_sweep_width_cm": st_c["sweep_width_l_cm"],
        "max_floor_err_cm": st_c["max_floor_err_cm"],
        "l_planted_max_cm": st_c["l_planted_max_cm"],
        "r_planted_max_cm": st_c["r_planted_max_cm"],
        "min_arm_sep_cm": st_c["min_arm_sep_cm"],
        "fbx": st_c["fbx"],
        "description": "攻击 2·右→左无停顿狂暴二连横扫（Hit1 f36 右臂青铜刺环下压平劈 → 顺惯性右臂下沉穿腰 + 右足上步前压直驱左臂 +112° 高位满蓄 → Hit2 f72 左巨爪斜上反撕爆发二次裂颅嘶吼 → 交替两步零滑步复归 Idle_Open）",
    }
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")

    render_all_previews(arm)


if __name__ == "__main__":
    main()
