"""Step 20: Complete AAA Overhaul of SteleCantor's Pounce Grab & Approved DrownedNun-Class Fluid Torrent!
  1. Motion (Neural RTX 3080 Ti MotionBricks FP16 base `sc_mb_pounce_eldritch.npz` + Eldritch Horror Sculpting):
     - `A_SC_Pounce_Windup.fbx`   (55f / 0.90s @ 60fps): Broken-doll +58 deg neck snap -> Asymmetric quadruped
       spider-crouch (Right bronze-ring hand SLAMS knuckles-down on stone floor via 2-Bone IK, Left bare claw
       cocked high-back like praying mantis scythe!) -> Frozen stalking tension + 4-frame reverse -52 deg puppet
       head tick -> Explosive whip-uncoil launch (100% Closed Statue Face 0%).
     - `A_SC_Pounce_Flight.fbx`   (43f / 0.70s @ 60fps): Corkscrewing serpentine spine S-wave leap, asymmetric
       mantis-claw pincer arms, scissoring spider legs, unblinking broken-neck -44->+28 deg eye-lock (Closed 0%).
     - `A_SC_Pounce_PinSpray.fbx` (217f / 3.60s @ 60fps): Staggered asymmetric spider mount (ZERO robot symmetry!),
       asymmetric 2-Bone Arm IK shoulder pin -> TWO 4-frame broken-doll closed-face ticks -> hyper-extended reverse
       neck snap & 128% cranial rupture -> 3 irregular convulsive vomiting spasms -> 0.24s dead-cold snap-shut (0%).
  2. Approved FPSGAME Water/Fluid Construction (`DrownedNunR10/liquid.py` + `VisualR12/water.ush` / `DNW2`):
     - Synthesizes true 6-layer continuous twisted fluid sheath, braided arterial-crimson inner core, 5 detached
       peeling curling liquid skins, 6 skull-lip strands, 4 wake tendrils, erupting spray crown, and 150 fine
       ballistic teardrops EVERY frame -> bakes UE5 `SC_AbyssSpray_DNW2.bin` AND renders with true optical
       translucent/refractive wave-rippled Blender materials + backlit rim lighting!
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

TOOLS_SC = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\SteleCantor")
TOOLS_CW = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
for p in (str(TOOLS_SC), str(TOOLS_CW)):
    if p not in sys.path:
        sys.path.insert(0, p)

import step4_retarget_and_polish_chain_watcher_blender as ret
import step11_polish_basic_suite_blender as s11
import sc_abyss_fluid_builder as fluid

ROOT         = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\Rig_V1_20261223")
ANIMS_BLEND  = ROOT / "Master" / "SK_SteleCantor_Anims_V1.blend"
ANIM_DIR     = ROOT / "Animations"
RECEIPTS_DIR = ROOT / "Receipts"
FLUID_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\FluidVFX_V1")
MB_NPZ       = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SteleCantor\MotionBricks_Combat_20261224\Candidates\sc_mb_pounce_eldritch.npz")
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\eldritch_pounce_v2")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
FLUID_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T_WINDUP = 55    # 0.90s @ 60fps
OUT_T_FLIGHT = 43    # 0.70s @ 60fps
OUT_T_PIN    = 217   # 3.60s @ 60fps


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def sstep(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def snap_step(t: float, p: float = 3.2) -> float:
    """Uncanny horror puppet snap: crisp sudden acceleration with dead-stop settle."""
    t = clamp(t)
    return 1.0 - (1.0 - t) ** p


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
    a, e = math.radians(az_deg), math.radians(el_deg)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))).normalized()


def export_fbx(arm, action: bpy.types.Action, out_path: Path):
    arm.animation_data_create()
    arm.animation_data.action = action
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = int(round(action.frame_range[0]))
    scene.frame_end = int(round(action.frame_range[1]))
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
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


def extract_neural_dynamics(npz_path: Path, f0: int, f1: int, n_out: int) -> Dict[str, np.ndarray]:
    """Extract genuine organic hip sway, vertical weight wave, and spinal twist inertia from RTX 3080 Ti MotionBricks FP16!"""
    Rg_b, tr_b, _ = s11.load_smpl_exact_c0(npz_path, src_slice=(f0, f1))
    Q_src = ret.hemi_align(ret.rotmat_to_quat(Rg_b))
    src_t = np.linspace(0.0, len(Q_src) - 1, n_out)
    Q_60, tr_60 = ret.resample_with_times(Q_src, tr_b, src_t)
    Q_60 = ret.smooth_quats(Q_60, 5, cyclic=False)
    tr_60 = ret.gauss_smooth(tr_60, 5, cyclic=False)
    R_60 = ret.quat_to_rotmat(Q_60)

    # Extract relative Euler dynamics (degrees) from Pelvis (0) and Spine3 (9) + relative Pelvis height/lateral sway!
    pel_eul = np.zeros((n_out, 3))
    sp_eul = np.zeros((n_out, 3))
    for i in range(n_out):
        e_p = Matrix(R_60[i, 0].tolist()).to_euler("XYZ")
        e_s = Matrix((R_60[i, 0].T @ R_60[i, 9]).tolist()).to_euler("XYZ")
        pel_eul[i] = [math.degrees(e_p.x), math.degrees(e_p.y), math.degrees(e_p.z)]
        sp_eul[i] = [math.degrees(e_s.x), math.degrees(e_s.y), math.degrees(e_s.z)]
    # Normalize height wave & lateral sway to [-1..+1] organic envelopes
    tr_rel = tr_60 - tr_60[0:1, :]
    return {
        "pel_eul": pel_eul - pel_eul[0:1, :],
        "sp_eul": sp_eul - sp_eul[0:1, :],
        "sway_x": tr_rel[:, 0] * 100.0,
        "height_z": tr_rel[:, 2] * 100.0,
    }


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

        self.pose_idle0 = sample_action_pose(arm, bpy.data.actions["A_SC_Idle_Closed"], 0)
        self.idle_fl_pos = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).translation.copy()
        self.idle_fr_pos = (arm.matrix_world @ arm.pose.bones["foot_r"].matrix).translation.copy()
        self.idle_pel_delta = self.R_pel_rest @ self.pose_idle0["pelvis"][0]

        self.L_thigh = (self.rest_pos["calf_l"] - self.rest_pos["thigh_l"]).length
        self.L_calf = (self.rest_pos["foot_l"] - self.rest_pos["calf_l"]).length
        self.L_max = self.L_thigh + self.L_calf
        self.L_ua = (self.rest_pos["lowerarm_l"] - self.rest_pos["upperarm_l"]).length
        self.L_la = (self.rest_pos["hand_l"] - self.rest_pos["lowerarm_l"]).length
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

    def solve_dual_foot_ik(
        self, tgt_fl: Vector, tgt_fr: Vector, fyaw_l: float, fyaw_r: float,
        pole_l: Vector, pole_r: Vector, fpitch_l: float = 0.0, fpitch_r: float = 0.0,
    ):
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

        for side, tgt_f, fyaw, fpit, pl in (("l", tgt_fl, fyaw_l, fpitch_l, pole_l), ("r", tgt_fr, fyaw_r, fpitch_r, pole_r)):
            hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{side}"].matrix).translation.copy()
            kn_t, an_t = ret.solve_two_bone_leg_ik(hip_w, tgt_f, self.L_thigh, self.L_calf, pl)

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

            ft_rot = Matrix.Rotation(math.radians(fyaw), 3, "Z") @ Matrix.Rotation(math.radians(fpit), 3, "X")
            self.set_world_rot_keep_pos(f"foot_{side}", ft_rot @ self.rest_rot[f"foot_{side}"])
            self.set_world_rot_keep_pos(f"ball_{side}", Matrix.Rotation(math.radians(fyaw), 3, "Z") @ self.rest_rot[f"ball_{side}"])

    def solve_arm_ik_world(self, side: str, tgt_hand: Vector, pole: Vector, hand_aim: Vector, roll_deg: float = 0.0):
        arm = self.arm
        sh_w = (arm.matrix_world @ arm.pose.bones[f"upperarm_{side}"].matrix).translation.copy()
        el_t, wr_t = ret.solve_two_bone_leg_ik(sh_w, tgt_hand, self.L_ua, self.L_la, pole)
        self.aim_bone_world(f"upperarm_{side}", (el_t - sh_w).normalized(), roll_deg=roll_deg * 0.45)
        el_w = (arm.matrix_world @ arm.pose.bones[f"lowerarm_{side}"].matrix).translation.copy()
        self.aim_bone_world(f"lowerarm_{side}", (wr_t - el_w).normalized(), roll_deg=roll_deg * 0.55)
        self.aim_bone_world(f"hand_{side}", hand_aim.normalized(), roll_deg=0.0)
        s11.distribute_arm_twists(arm, side)
        if side == "r":
            arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

    def set_writhing_spider_fingers(self, side: str, base_c: float, phase: float, splay: float, twitch: float = 1.0):
        """Non-human independent per-finger spider writhing (index/middle/ring/pinky out of phase!)."""
        sgn = 1.0 if side == "l" else -1.0
        w1 = 14.0 * twitch * math.sin(phase * 1.0 + sgn * 0.4)
        w2 = 16.0 * twitch * math.sin(phase * 1.37 + 1.1)
        w3 = 18.0 * twitch * math.sin(phase * 1.73 + 2.3)
        w4 = 15.0 * twitch * math.sin(phase * 2.11 + 3.5)
        s11.set_30_fingers(
            self.arm, side,
            (base_c * 0.65, base_c * 0.75 + w1 * 0.3, base_c * 0.45),
            (clamp(base_c + w1, 2, 78), clamp(base_c + 18 + w1, 6, 88), clamp(base_c + 10 + w1 * 0.6, 4, 82)),
            (clamp(base_c + 4 + w2, 2, 78), clamp(base_c + 22 + w2, 6, 88), clamp(base_c + 12 + w2 * 0.6, 4, 82)),
            (clamp(base_c + 7 + w3, 2, 78), clamp(base_c + 24 + w3, 6, 88), clamp(base_c + 14 + w3 * 0.6, 4, 82)),
            (clamp(base_c + 10 + w4, 2, 78), clamp(base_c + 26 + w4, 6, 88), clamp(base_c + 16 + w4 * 0.6, 4, 82)),
            splay_deg=splay,
        )

    def save_action_and_export(
        self, action_name: str, out_t: int,
        pose_loc: Dict, pose_quat: Dict, pose_scale: Dict,
        ground_feet: bool = True,
        blend_start_pose: Dict | None = None, blend_start_frames: int = 0,
        planted_u_range: Tuple[float, float] = (0.05, 0.90),
    ) -> dict:
        arm, body = self.arm, self.body
        if blend_start_pose is not None and blend_start_frames > 1:
            for f in range(blend_start_frames):
                w = sstep(f / float(blend_start_frames - 1))
                for bn in self.all_bones:
                    l0, q0, s0 = blend_start_pose[bn]
                    pose_loc[bn][f] = l0.lerp(pose_loc[bn][f], w)
                    pose_quat[bn][f] = q0.slerp(pose_quat[bn][f], w)
                    pose_scale[bn][f] = s0.lerp(pose_scale[bn][f], w)

        body.modifiers["Armature"].show_viewport = True
        max_err, l_sole_max, r_sole_max = 0.0, -999.0, -999.0

        for f in range(out_t):
            u = f / float(max(1, out_t - 1))
            for bn in self.all_bones:
                pb = arm.pose.bones[bn]
                pb.rotation_mode = "QUATERNION"
                pb.location = pose_loc[bn][f]
                pb.rotation_quaternion = pose_quat[bn][f]
                pb.scale = pose_scale[bn][f]
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            if ground_feet:
                mz = ret.measure_foot_min_z(body, deps, self.foot_verts, all_verts=False)
                if abs(mz) > 0.02:
                    pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (self.m_pel_inv @ Vector((0.0, 0.0, -mz)))
                    arm.pose.bones["pelvis"].location = pose_loc["pelvis"][f]
                    bpy.context.view_layer.update()
                    deps = bpy.context.evaluated_depsgraph_get()
                    mz = ret.measure_foot_min_z(body, deps, self.foot_verts, all_verts=False)
                max_err = max(max_err, abs(mz))
                if planted_u_range[0] <= u <= planted_u_range[1]:
                    ev = body.evaluated_get(deps)
                    me = ev.to_mesh()
                    l_sole_max = max(l_sole_max, min(me.vertices[i].co.z for i in self.l_fv))
                    r_sole_max = max(r_sole_max, min(me.vertices[i].co.z for i in self.r_fv))
                    ev.to_mesh_clear()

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

        fbx_path = ANIM_DIR / f"{action_name}.fbx"
        export_fbx(arm, act, fbx_path)
        st = {
            "action": act, "fbx": str(fbx_path),
            "frames": out_t, "duration_s": round((out_t - 1) / float(FPS), 2),
            "max_floor_err_cm": round(float(max_err), 4),
            "l_sole_max_cm": round(float(l_sole_max), 2) if ground_feet else None,
            "r_sole_max_cm": round(float(r_sole_max), 2) if ground_feet else None,
        }
        print(f"[{action_name} V2 ELDRITCH OK] {out_t}f ({st['duration_s']}s) err={st['max_floor_err_cm']}cm L_sole={st['l_sole_max_cm']} R_sole={st['r_sole_max_cm']}", flush=True)
        return st


def build_eldritch_windup(h: RigHelper, mb_dyn: Dict[str, np.ndarray]) -> dict:
    """`A_SC_Pounce_Windup` (55f / 0.90s @ 60fps — "折颈蛛伏·扭曲蓄扑", 100% CLOSED FACE 0%):
    NO robotic symmetric frog crouch!
      - 0.00..0.18s: First move is a sudden 5-frame BROKEN-DOLL +58 deg lateral neck snap!
      - 0.18..0.52s: Neural-driven asymmetric quadruped spider-crouch: Right bronze-ring hand SLAMS knuckles-down
        onto the stone floor (2-Bone Arm IK!), Left bare clawed arm curls twisted HIGH-BACKWARD behind her ribs
        like a broken praying-mantis scythe, staggered predator feet digging into stone!
      - 0.52..0.68s: Uncanny dead-taut frozen crouch + high-freq spinal tremor + 4-frame REVERSE PUPPET HEAD TICK (+58 -> -52 deg)!
      - 0.68..0.90s: Violent whip-uncoil launch ripping Right hand off stone & corkscrewing hips into the air!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    # Wide staggered quadruped predator footprints (Left braced fwd, Right cocked deep back!)
    fl_coil = Vector((h.idle_fl_pos.x + 14.0, h.base_y - 28.0, h.ankle_z))
    fr_coil = Vector((h.idle_fr_pos.x - 16.0, h.base_y + 42.0, h.ankle_z))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_WINDUP):
        u = f / float(OUT_T_WINDUP - 1)
        t = f / float(FPS)
        h.reset_pose()

        # Blend organic neural lateral/vertical/rotational impulse from RTX 3080 Ti MotionBricks FP16!
        n_sway = clamp(float(mb_dyn["sway_x"][f]) * 0.25, -8.0, 8.0)
        n_yaw  = clamp(float(mb_dyn["pel_eul"][f, 2]) * 0.28, -12.0, 12.0)
        n_sp_r = clamp(float(mb_dyn["sp_eul"][f, 1]) * 0.30, -10.0, 10.0)

        # Creepy subtle high-frequency spine tremble during frozen stalking pause (0.48..0.68s)
        tremor = 1.4 * math.sin(68.0 * t) * math.exp(-((t - 0.58) / 0.11) ** 2)

        # Pelvis twists asymmetrically RIGHT (-26 deg) & drops deep (-70 cm) -> whips +20 deg LEFT on explosive launch!
        pel_x = knots_val(u, [(0.0, 0.0), (0.35, -14.0), (0.74, -18.0), (0.90, 4.0), (1.0, 8.0)]) + n_sway
        pel_y = knots_val(u, [(0.0, h.idle_pel_delta.y), (0.38, 12.0), (0.74, 18.0), (0.88, -16.0), (1.0, -44.0)])
        pel_z = knots_val(u, [(0.0, h.idle_pel_delta.z), (0.36, -64.0), (0.74, -70.0), (0.89, -24.0), (1.0, -2.0)]) + tremor
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(u, [(0.0, 6.0),  (0.36, 38.0), (0.74, 44.0), (0.90, 32.0), (1.0, 28.0)])
        pel_ry = knots_val(u, [(0.0, 0.0),  (0.36, -12.0), (0.74, -14.0), (1.0, 12.0)])  # Asymmetric hip cant!
        pel_rz = knots_val(u, [(0.0, 0.0),  (0.36, -26.0), (0.74, -28.0), (0.90, 10.0), (1.0, 20.0)]) + n_yaw * 0.4
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Grotesque asymmetric hunched S-curve spine (twisted opposite to hips + lateral bow!) -> snaps straight on launch!
        sp_pit = knots_val(u, [(0.0, 6.0),  (0.38, 36.0), (0.74, 40.0), (0.90, 16.0), (1.0, 18.0)])
        sp_rol = knots_val(u, [(0.0, 0.0),  (0.38, 18.0), (0.74, 22.0), (1.0, -16.0)]) + n_sp_r * 0.4
        sp_yaw = knots_val(u, [(0.0, 0.0),  (0.38, 16.0), (0.74, 18.0), (1.0, -14.0)])
        # Stagger spine segments for organic whip overlap!
        h.set_wdelta("spine_01", sp_pit * 0.22, sp_rol * 0.20, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp_pit * 0.36, sp_rol * 0.38, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp_pit * 0.42, sp_rol * 0.42, sp_yaw * 0.40)

        # UNCANNY BROKEN-DOLL PUPPET NECK SNAPS!!
        #   0.04..0.15s: Snaps violently to +58 deg lateral tilt (broken porcelain doll!)
        #   0.52..0.60s (4-5 frames!): VIOLENT REVERSE PUPPET TICK straight across to -52 deg!!
        if t < 0.04:
            hd_rol = 0.0
        elif t < 0.16:
            hd_rol = 58.0 * snap_step((t - 0.04) / 0.12, p=3.8)
        elif t < 0.52:
            hd_rol = 58.0 + 3.0 * math.sin(24.0 * t) * math.exp(-((t - 0.16) / 0.12) ** 2)
        elif t < 0.60:
            hd_rol = 58.0 - 110.0 * snap_step((t - 0.52) / 0.08, p=4.0)  # +58 -> -52 deg in 5 frames!
        else:
            hd_rol = -52.0 + 10.0 * sstep((t - 0.68) / 0.22)             # Stays eerily -42 deg cocked into takeoff!

        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.88 * tot_yaw  # Sealed marble human face STAYS DEAD-LOCKED GLARING AT TARGET!
        hd_pit = knots_val(u, [(0.0, -2.0), (0.36, -54.0), (0.74, -62.0), (1.0, -34.0)])
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # RIGHT ARM (+ SPIKED BRONZE RING): SLAMS KNUCKLES-DOWN ONTO STONE FLOOR like quadruped beast (0.24..0.74) -> RIPS UP ON LAUNCH!
        w_plant_r = sstep((u - 0.12) / 0.16) * (1.0 - sstep((u - 0.72) / 0.16))
        h.set_wdelta("clavicle_r", 8.0 * w_plant_r, 10.0 * w_plant_r, 8.0 * w_plant_r)
        bpy.context.view_layer.update()
        if w_plant_r > 0.02:
            tgt_hr_plant = Vector((-36.0, -64.0, 14.0))
            tgt_hr_air = Vector((-38.0, -108.0, 154.0))
            tgt_hr_idle = Vector((-38.0, -26.0, 132.0))
            tgt_hr = tgt_hr_idle.lerp(tgt_hr_plant, sstep((u - 0.05) / 0.20)) if u < 0.50 else tgt_hr_plant.lerp(tgt_hr_air, sstep((u - 0.72) / 0.26))
            h.solve_arm_ik_world(
                "r", tgt_hr,
                Vector((-0.82, 0.42, 0.38)).normalized(),
                Vector((0.08, -0.45, -0.88)) if u < 0.74 else Vector((0.0, -0.95, 0.25)),
                roll_deg=18.0 * w_plant_r,
            )
        else:
            az_r = knots_val(u, [(0.0, -48.0), (0.80, -34.0), (1.0, -14.0)])
            el_r = knots_val(u, [(0.0, -48.0), (0.80, -10.0), (1.0,   4.0)])
            h.aim_bone_world("upperarm_r", sph_dir(az_r, el_r))
            h.aim_bone_world("lowerarm_r", sph_dir(az_r + 12.0, el_r - 8.0))
            h.aim_bone_world("hand_r",     sph_dir(az_r + 14.0, el_r - 10.0))
            s11.distribute_arm_twists(arm, "r")
            arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # LEFT BARE CLAWED ARM: GROTESQUE PRAYING-MANTIS SCYTHE COCKED HIGH-BEHIND RIBS -> WHIPS WIDE-FORWARD ON LAUNCH!
        az_l = knots_val(u, [(0.0, 48.0), (0.34, 128.0), (0.74, 138.0), (0.88, 72.0), (1.0, 38.0)])
        el_l = knots_val(u, [(0.0, -48.0), (0.34, 20.0),  (0.74, 28.0),  (0.88, 22.0), (1.0, 18.0)])
        h.set_wdelta("clavicle_l", -8.0, -14.0, 14.0 * sstep((u - 0.12) / 0.22) * (1.0 - sstep((u - 0.74) / 0.20)))
        bpy.context.view_layer.update()
        # Crooked praying-mantis elbow bend (forearm drooping sharply down-forward from high raised elbow!)
        el_bend_az = knots_val(u, [(0.0, -12.0), (0.36, -42.0), (0.74, -46.0), (1.0, -12.0)])
        el_bend_el = knots_val(u, [(0.0, -10.0), (0.36, -68.0), (0.74, -72.0), (1.0, -12.0)])
        h.aim_bone_world("upperarm_l", sph_dir(az_l, el_l), roll_deg=26.0 * sstep(u / 0.35))
        h.aim_bone_world("lowerarm_l", sph_dir(az_l + el_bend_az, el_l + el_bend_el), roll_deg=-24.0)
        h.aim_bone_world("hand_l",     sph_dir(az_l + el_bend_az - 18.0, el_l + el_bend_el - 26.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "l")

        # STAGGERED DUAL-FOOT 2-BONE IK (Zero slide on crouch; explosive staggered toe-pushoff at u=0.82..1.00!)
        w_st = sstep(u / 0.28)
        tgt_fl = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z)).lerp(fl_coil, w_st)
        tgt_fr = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z)).lerp(fr_coil, w_st)
        # Right rear foot lifts slightly earlier as she steps back into coil (0.04..0.24)
        lift_r_back = 10.0 * math.sin(math.pi * clamp((u - 0.04) / 0.22)) if 0.04 < u < 0.26 else 0.0
        # Final explosive tiptoe pushoff (u=0.82..1.00)
        push_l = 12.0 * sstep((u - 0.84) / 0.16)
        push_r = 16.0 * sstep((u - 0.80) / 0.20)
        tgt_fl.z = h.ankle_z + push_l
        tgt_fr.z = h.ankle_z + lift_r_back + push_r
        h.solve_dual_foot_ik(
            tgt_fl, tgt_fr,
            fyaw_l=24.0 * w_st, fyaw_r=-16.0 * w_st,
            pole_l=Vector((0.64, -0.75, 0.14)).normalized(),   # Crooked spider knee flare!
            pole_r=Vector((-0.38, -0.90, 0.12)).normalized(),
            fpitch_l=-26.0 * sstep((u - 0.84) / 0.16),
            fpitch_r=-34.0 * sstep((u - 0.80) / 0.20),
        )

        # 100% SEALED MARBLE HUMAN FACE (0.0%) + INDEPENDENT WRITHING SPIDER CLAWS!
        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(u, [(0.0, 20.0), (0.60, 42.0), (1.0, 14.0)]), phase=t * 14.0, splay=22.0, twitch=1.2)
        h.set_writhing_spider_fingers("r", base_c=knots_val(u, [(0.0, 20.0), (0.45, 52.0), (1.0, 14.0)]), phase=t * 11.0 + 1.5, splay=16.0, twitch=0.6)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_Windup", OUT_T_WINDUP, pose_loc, pose_quat, pose_scale,
        ground_feet=True, blend_start_pose=h.pose_idle0, blend_start_frames=6,
        planted_u_range=(0.28, 0.78),
    )


def build_eldritch_flight(h: RigHelper, windup_end_pose: Dict, mb_dyn: Dict[str, np.ndarray]) -> dict:
    """`A_SC_Pounce_Flight` (43f / 0.70s @ 60fps — "螺旋蛛跃·折颈飞扑", 100% CLOSED FACE 0%):
    NO stiff horizontal plank! Serpentine corkscrewing spine wave, asymmetric mantis-claw pincers,
    scissoring spider legs, and eerie broken-neck unblinking sealed-statue stare locked onto prey!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_FLIGHT):
        u = f / float(OUT_T_FLIGHT - 1)
        t = f / float(FPS)
        h.reset_pose()

        # Genuine neural leaping impulse + serpentine mid-air corkscrew!
        n_yaw = clamp(float(mb_dyn["pel_eul"][f, 2]) * 0.30, -14.0, 14.0)
        n_pit = clamp(float(mb_dyn["sp_eul"][f, 0]) * 0.25, -10.0, 10.0)

        pel_x = knots_val(u, [(0.0, 8.0), (0.45, -10.0), (0.85, -4.0), (1.0, 0.0)])
        pel_y = knots_val(u, [(0.0, -40.0), (0.35, -16.0), (0.72, -10.0), (1.0, 12.0)])
        pel_z = knots_val(u, [(0.0, -2.0),  (0.38,  18.0), (0.72,   6.0), (1.0, -42.0)])
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        # Corkscrewing predator dive (+20 -> -24 deg yaw spiral, asymmetrical bank!)
        pel_rx = knots_val(u, [(0.0, 30.0), (0.35, 58.0), (0.74, 52.0), (1.0, 38.0)])
        pel_ry = knots_val(u, [(0.0, 12.0), (0.45, -16.0), (0.82, 10.0), (1.0, 8.0)])
        pel_rz = knots_val(u, [(0.0, 20.0), (0.48, -24.0), (0.85, -12.0), (1.0, -10.0)]) + n_yaw * 0.35
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Traveling S-wave spine arch (spine_01 leads spine_03 so upper body whips like a striking serpent!)
        sp1_p = knots_val(clamp(u + 0.06), [(0.0, 4.0), (0.35, -8.0), (0.70, 22.0), (1.0, 26.0)]) + n_pit * 0.2
        sp2_p = knots_val(u,               [(0.0, 8.0), (0.35, -4.0), (0.70, 26.0), (1.0, 28.0)]) + n_pit * 0.3
        sp3_p = knots_val(clamp(u - 0.06), [(0.0, 12.0), (0.35, 4.0), (0.70, 30.0), (1.0, 30.0)]) + n_pit * 0.4
        sp_rol = knots_val(u, [(0.0, -16.0), (0.45, 22.0), (0.85, -10.0), (1.0, -6.0)])
        sp_yaw = knots_val(u, [(0.0, -14.0), (0.45, 26.0), (0.85, 10.0), (1.0, 8.0)])
        h.set_wdelta("spine_01", sp1_p * 0.28, sp_rol * 0.25, sp_yaw * 0.25)
        h.set_wdelta("spine_02", sp2_p * 0.36, sp_rol * 0.35, sp_yaw * 0.35)
        h.set_wdelta("spine_03", sp3_p * 0.42, sp_rol * 0.40, sp_yaw * 0.40)

        # UNCANNY BROKEN-NECK EYE-LOCK: Body spirals wildly while sealed marble face stays locked dead-on at prey!
        tot_yaw = pel_rz + sp_yaw
        hd_yaw = -0.92 * tot_yaw
        hd_pit = knots_val(u, [(0.0, -34.0), (0.38, -46.0), (0.75, -44.0), (1.0, -24.0)])
        hd_rol = knots_val(u, [(0.0, -42.0), (0.42, -38.0), (0.62, 34.0), (1.0, 24.0)])  # Mid-air creepy head flip!
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # ASYMMETRIC MANTIS-CLAW PINCER REACH (Cleanly flanking BOTH sides of head, ZERO face crossover!)
        # Right bronze-ring arm spears ahead-low hooking toward victim's left shoulder
        az_r = knots_val(u, [(0.0, -24.0), (0.40, -22.0), (0.76, -28.0), (1.0, -22.0)])
        el_r = knots_val(u, [(0.0,   4.0), (0.40,  -8.0), (0.76, -24.0), (1.0, -36.0)])
        # Left bare spider-claw arm flares wider & higher swooping around like a mantis scythe!
        az_l = knots_val(u, [(0.0,  44.0), (0.38,  54.0), (0.74,  38.0), (1.0,  26.0)])
        el_l = knots_val(u, [(0.0,  14.0), (0.38,  10.0), (0.74,  -8.0), (1.0, -34.0)])

        h.set_wdelta("clavicle_r", 6.0, 8.0, 10.0)
        h.set_wdelta("clavicle_l", -6.0, -10.0, -10.0)
        bpy.context.view_layer.update()

        h.aim_bone_world("upperarm_r", sph_dir(az_r, el_r), roll_deg=-16.0)
        h.aim_bone_world("lowerarm_r", sph_dir(az_r + 10.0, el_r - 10.0), roll_deg=12.0)
        h.aim_bone_world("hand_r",     sph_dir(az_r + 14.0, el_r - 14.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        h.aim_bone_world("upperarm_l", sph_dir(az_l, el_l), roll_deg=18.0)
        h.aim_bone_world("lowerarm_l", sph_dir(az_l - 14.0, el_l - 14.0), roll_deg=-14.0)
        h.aim_bone_world("hand_l",     sph_dir(az_l - 18.0, el_l - 18.0), roll_deg=0.0)
        s11.distribute_arm_twists(arm, "l")

        # ANALYTICAL 2-BONE AIRBORNE LEG IK (ZERO INVERTED KNEES, ZERO BROKEN ANKLES!!):
        # Left leg executes a predatory high spider-knee tuck forward; Right leg trails stretched back then snaps fwd!
        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation.copy()
        fl_air = pel_w + Vector((
            knots_val(u, [(0.0, 30.0), (0.40, 44.0), (1.0, 46.0)]),
            knots_val(u, [(0.0,  6.0), (0.40, -18.0), (1.0, -42.0)]),
            knots_val(u, [(0.0, -104.0), (0.40, -68.0), (1.0, -96.0)]),
        ))
        fr_air = pel_w + Vector((
            knots_val(u, [(0.0, -34.0), (0.40, -34.0), (1.0, -48.0)]),
            knots_val(u, [(0.0,  52.0), (0.40,  72.0), (1.0, -8.0)]),
            knots_val(u, [(0.0, -96.0), (0.40, -82.0), (1.0, -96.0)]),
        ))
        toe_pt = -34.0 * math.sin(math.pi * clamp(u))
        h.solve_dual_foot_ik(
            fl_air, fr_air,
            fyaw_l=knots_val(u, [(0.0, 18.0), (0.40, 26.0), (1.0, 32.0)]),
            fyaw_r=knots_val(u, [(0.0, -16.0), (0.40, -18.0), (1.0, -22.0)]),
            pole_l=Vector((0.58, -0.80, 0.22)).normalized(),
            pole_r=Vector((-0.44, -0.88, 0.16)).normalized(),
            fpitch_l=toe_pt, fpitch_r=toe_pt,
        )

        # 100% SEALED MARBLE FACE (0.0%) + INDEPENDENTLY WRITHING 30 CLAWS!
        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        h.set_writhing_spider_fingers("l", base_c=knots_val(u, [(0.0, 12.0), (0.50, 20.0), (1.0, 46.0)]), phase=t * 22.0, splay=26.0, twitch=1.35)
        h.set_writhing_spider_fingers("r", base_c=knots_val(u, [(0.0, 14.0), (0.50, 26.0), (1.0, 48.0)]), phase=t * 19.0 + 1.8, splay=22.0, twitch=1.15)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_Flight", OUT_T_FLIGHT, pose_loc, pose_quat, pose_scale,
        ground_feet=False, blend_start_pose=windup_end_pose, blend_start_frames=4,
    )


def build_eldritch_pin_spray(h: RigHelper) -> dict:
    """`A_SC_Pounce_PinSpray` (217f / 3.60s @ 60fps — "错位跨骑·折颈审视·裂颅黑红渊瀑"):
    ASYMMETRIC spider predator mount (ZERO mirror symmetry!):
      - 0.00..0.78s: TWO chilling 4-frame broken-doll puppet head ticks (+42 deg -> -38 deg) with 0% CLOSED FACE!
      - 0.78..1.20s: Hyper-extended reverse neck snap (-56 deg) -> hairline crack -> violent 128% SKULL RUPTURE!
      - 1.20..2.90s: 3 irregular convulsive gagging/retching spasms (1.26 / 1.82 / 2.38s) with corkscrewing head
        shakes & rapid fissure chatter driving the approved `DrownedNun` 6-layer continuous black+crimson fluid torrent!
      - 2.90..3.60s: 0.24s dead-cold snap-shut (0% serene marble face) + final eerie +20 deg head cock -> shove off!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    # STAGGERED ASYMMETRIC SPIDER MOUNT (Left foot forward-wide, Right foot back-wide — organic predator!)
    fl_pin = Vector((46.0, -40.0, h.ankle_z))
    fr_pin = Vector((-48.0, -6.0, h.ankle_z))
    # ASYMMETRIC SHOULDER PIN (Left spider-claw flat on right shoulder; Right heavy bronze-ring arm diagonal-high over left collarbone!)
    pin_hand_l = Vector((46.0, -148.0, 20.0))
    pin_hand_r = Vector((-40.0, -134.0, 28.0))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    spray_peaks = [1.26, 1.82, 2.38]

    for f in range(OUT_T_PIN):
        t = f / float(FPS)  # 0.00 .. 3.60 s
        h.reset_pose()

        # Irregular gagging inhale -> violent downward convulsive retch!
        heave_back = 0.0
        spray_thrust = 0.0
        spasm_side = 0.0
        for idx, st in enumerate(spray_peaks):
            heave_back = max(heave_back, math.exp(-((t - (st - 0.19)) / 0.09) ** 2))
            env_b = math.exp(-((t - st) / 0.16) ** 2)
            spray_thrust = max(spray_thrust, env_b)
            spasm_side += (1.0 if idx % 2 == 0 else -1.0) * env_b
        spray_active = sstep((t - 1.16) / 0.12) * (1.0 - sstep((t - 2.86) / 0.12))
        w_rel = sstep((t - 3.06) / 0.54)

        # 1. Canted, organic asymmetric spider pelvis (slight lean-in as she inspects your face!)
        pel_x = knots_val(t, [(0.0, 4.0), (0.40, -6.0), (0.78, 5.0), (2.90, -4.0), (3.60, 0.0)]) + 4.0 * spasm_side
        pel_y = knots_val(t, [(0.0, 18.0), (0.35, 10.0), (0.76, 4.0), (2.90, 10.0), (3.60, 38.0)]) + 6.0 * heave_back - 7.0 * spray_thrust
        pel_z = knots_val(t, [(0.0, -52.0), (0.30, -64.0), (0.76, -68.0), (2.90, -62.0), (3.60, -42.0)]) + 5.0 * heave_back - 5.5 * spray_thrust
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((pel_x, pel_y, pel_z))

        pel_rx = knots_val(t, [(0.0, 34.0), (0.35, 38.0), (0.76, 42.0), (2.90, 38.0), (3.60, 24.0)]) - 5.0 * heave_back + 6.0 * spray_thrust
        pel_ry = knots_val(t, [(0.0,  8.0), (0.76,  10.0), (2.90, 6.0), (3.60, 0.0)]) + 4.5 * spasm_side
        pel_rz = knots_val(t, [(0.0, -10.0), (0.76, -12.0), (2.90, -8.0), (3.60, 0.0)]) - 5.0 * spasm_side
        h.set_wdelta("pelvis", pel_rx, pel_ry, pel_rz)

        # Irregular arched spine + violent reverse neck/back whip right before skull rupture (0.78..0.98s)!
        rupture_arch = math.exp(-((t - 0.90) / 0.09) ** 2)
        sp_pit = knots_val(t, [(0.0, 22.0), (0.40, 28.0), (0.76, 32.0), (1.20, 30.0), (2.88, 28.0), (3.60, 16.0)]) - 16.0 * rupture_arch - 9.0 * heave_back + 8.0 * spray_thrust
        sp_rol = knots_val(t, [(0.0, -8.0), (0.45, -10.0), (0.76, 8.0), (2.90, -6.0), (3.60, 0.0)]) + 6.5 * spasm_side + 3.5 * math.sin(29.0 * t) * spray_active
        sp_yaw = knots_val(t, [(0.0,  8.0), (0.76,  10.0), (2.90, 6.0), (3.60, 0.0)]) + 7.5 * spasm_side
        h.set_wdelta("spine_01", sp_pit * 0.24, sp_rol * 0.24, sp_yaw * 0.24)
        h.set_wdelta("spine_02", sp_pit * 0.36, sp_rol * 0.36, sp_yaw * 0.36)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, sp_yaw * 0.40)

        # 2. CHILLING BROKEN-DOLL PUPPET HEAD TICKS -> REVERSE NECK SNAP -> CONVULSIVE SPRAY SHAKES!
        if t < 0.20:
            hd_rol = 22.0 * (1.0 - sstep(t / 0.16))
        elif t < 0.28:
            # PUPPET TICK #1 (4 frames!): snaps sharply to +42 deg right-tilt!
            hd_rol = 42.0 * snap_step((t - 0.20) / 0.08, p=4.2)
        elif t < 0.48:
            hd_rol = 42.0
        elif t < 0.56:
            # PUPPET TICK #2 (4 frames!): snaps straight across to -38 deg left-tilt!
            hd_rol = 42.0 - 80.0 * snap_step((t - 0.48) / 0.08, p=4.2)
        elif t < 0.78:
            hd_rol = -38.0
        elif t < 1.18:
            # Seizure shudder while skull splits!
            hd_rol = -38.0 * (1.0 - sstep((t - 0.78) / 0.24)) + 16.0 * math.sin(52.0 * t) * math.exp(-((t - 0.96) / 0.14) ** 2)
        elif t < 2.90:
            # Violent irregular gagging/corkscrewing head convulsions during liquid spray!
            hd_rol = 14.0 * spasm_side + 7.5 * math.sin(23.0 * t) * spray_active
        elif t < 3.16:
            # Sudden eerie dead-cold snap-back to +20 deg sideways tilt after face closes!
            hd_rol = 20.0 * snap_step((t - 2.94) / 0.12, p=3.6)
        else:
            hd_rol = 20.0 * (1.0 - sstep((t - 3.16) / 0.44))

        hd_pit = knots_val(t, [
            (0.00, -24.0), (0.40, -24.0), (0.76, -22.0),
            (1.18, -18.0), (2.88, -20.0), (3.15, -26.0), (3.60, -18.0),
        ]) - 34.0 * rupture_arch - 11.0 * heave_back + 9.0 * spray_thrust
        hd_yaw = -(pel_rz + sp_yaw) * 0.85 + 6.5 * math.sin(31.0 * t) * spray_active
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.42, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.58, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # 3. ASYMMETRIC 2-BONE ARM IK SHOULDER PIN -> UNEVEN SHOVE-OFF ON RELEASE!
        h.set_wdelta("clavicle_l", 10.0, -10.0, -8.0)
        h.set_wdelta("clavicle_r", 14.0,   6.0, 10.0)
        bpy.context.view_layer.update()

        tgt_hl = pin_hand_l + Vector((8.0 * w_rel, 54.0 * w_rel, -3.5 * spray_thrust + 48.0 * w_rel))
        tgt_hr = pin_hand_r + Vector((-10.0 * w_rel, 46.0 * w_rel, -4.0 * spray_thrust + 56.0 * sstep((t - 2.98) / 0.55)))
        h.solve_arm_ik_world("l", tgt_hl, Vector((0.88, 0.22, 0.42)).normalized(), Vector((-0.20, -0.35, -0.91)), roll_deg=-18.0)
        h.solve_arm_ik_world("r", tgt_hr, Vector((-0.82, 0.34, 0.46)).normalized(), Vector((0.22, -0.32, -0.92)), roll_deg=22.0)

        # 4. STAGGERED ASYMMETRIC DUAL-FOOT 2-BONE IK!
        tgt_fl = fl_pin + Vector((0.0, 16.0 * w_rel, 0.0))
        tgt_fr = fr_pin + Vector((0.0, 12.0 * w_rel, 0.0))
        h.solve_dual_foot_ik(
            tgt_fl, tgt_fr, fyaw_l=32.0, fyaw_r=-22.0,
            pole_l=Vector((0.72, -0.66, 0.18)).normalized(),
            pole_r=Vector((-0.62, -0.76, 0.16)).normalized(),
        )

        # 5. SIGNATURE HORROR ARC: 0% CLOSED STATUE FACE (0..0.78s) -> 128% SKULL RUPTURE -> 0.24s SNAP-SHUT (2.90..3.14s)!
        if t < 0.78:
            oa = 0.0
        elif t < 0.96:
            oa = 0.22 * sstep((t - 0.78) / 0.18)
        elif t < 1.20:
            oa = 0.22 + 1.06 * snap_step((t - 0.96) / 0.24, p=2.6)
        elif t < 2.90:
            oa = 1.14 + 0.16 * spray_thrust - 0.12 * heave_back
        elif t < 3.14:
            # VIOLENT 0.24s DEAD-COLD SNAP SHUT back to serene sealed marble human face!
            oa = 1.14 * (1.0 - snap_step((t - 2.90) / 0.24, p=3.2))
        else:
            oa = 0.0

        ch = 2.0 * math.sin(54.0 * t) * spray_active + 1.4 * math.sin(42.0 * t) * math.exp(-((t - 1.04) / 0.12) ** 2)
        rib_ex = 18.0 * spray_thrust - 12.0 * heave_back + 10.0 * rupture_arch if oa > 0.20 else 0.0
        s11.set_v4_fissure(arm, h.rest_mat, min(oa, 1.15), chatter=ch, rib_extra=rib_ex, pulse=spray_thrust)
        if oa > 1.15:
            extra = (oa - 1.15) * 20.0
            for bn, sgn in (("head_split_l", 1.0), ("head_split_r", -1.0)):
                pb = arm.pose.bones[bn]
                Rr = h.rest_mat[bn].to_3x3()
                pb.rotation_quaternion = pb.rotation_quaternion @ (Rr.inverted() @ euler_w(0.0, -sgn * 2.5, sgn * extra) @ Rr).to_quaternion()

        # 30 Spider claws digging & twitching violently into victim's shoulders during rupture & spray!
        bc = knots_val(t, [(0.0, 42.0), (0.35, 56.0), (1.20, 66.0), (2.90, 62.0), (3.60, 24.0)]) + 8.0 * spray_thrust
        h.set_writhing_spider_fingers("l", base_c=bc, phase=t * 18.0, splay=18.0, twitch=0.65 + 0.65 * spray_active)
        h.set_writhing_spider_fingers("r", base_c=bc, phase=t * 16.0 + 1.4, splay=16.0, twitch=0.55 + 0.65 * spray_active)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_PinSpray", OUT_T_PIN, pose_loc, pose_quat, pose_scale,
        ground_feet=True, planted_u_range=(0.04, 0.94),
    )


def build_optical_fluid_materials() -> List[bpy.types.Material]:
    """True Blender 5.1 Optical Fluid Materials mirroring approved `SteleCantor_AbyssFluid.ush` (`water.ush`)!
    - Slot 0 (Kind 0,5 Main Torrent + Lip Strands): DITHERED fast zero-artifact swirling pitch-black tar (60%)
      braided with rich dark arterial-crimson veins (40%), ultra-wet clearcoat 1.0 & multi-octave wave bump!
    - Slot 1 (Kind 4 Inner Crimson Veins): Deep dark coagulated arterial blood (ZERO neon pink!)
    - Slot 2 (Kind 1,2,3 Peeling Translucent Skins, Crown & Droplets): Glossy dark translucent water curtains!"""
    def make_mat(name: str, stops, alpha_face: float, alpha_edge: float, rough: float, bump_str: float, scale_n: float, emit_col, emit_s: float, render_method: str = "DITHERED"):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = render_method
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], out.inputs[0])

        texcoord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.name = "FlowMap"
        mapping.inputs["Scale"].default_value = (scale_n, scale_n * 0.42, scale_n)
        nt.links.new(texcoord.outputs["Object"], mapping.inputs["Vector"])

        noise1 = nt.nodes.new("ShaderNodeTexNoise")
        noise1.inputs["Scale"].default_value = 3.8
        noise1.inputs["Detail"].default_value = 7.0
        noise1.inputs["Roughness"].default_value = 0.56
        noise1.inputs["Distortion"].default_value = 2.4
        nt.links.new(mapping.outputs["Vector"], noise1.inputs["Vector"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_str
        bump.inputs["Distance"].default_value = 0.9
        nt.links.new(noise1.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.36
        nt.links.new(bump.outputs["Normal"], lw.inputs["Normal"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        # Clear default stops and install rich multi-stop obsidian-black <-> arterial-crimson swirl!
        cr = ramp.color_ramp
        while len(cr.elements) > 2:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position, cr.elements[0].color = stops[0]
        cr.elements[1].position, cr.elements[1].color = stops[-1]
        for pos, col in stops[1:-1]:
            e = cr.elements.new(pos)
            e.color = col
        nt.links.new(noise1.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

        if render_method in ("BLENDED", "DITHERED") and alpha_face < 0.80:
            a_mix = nt.nodes.new("ShaderNodeMapRange")
            a_mix.inputs["From Min"].default_value = 0.0
            a_mix.inputs["From Max"].default_value = 1.0
            a_mix.inputs["To Min"].default_value = alpha_face
            a_mix.inputs["To Max"].default_value = alpha_edge
            nt.links.new(lw.outputs["Fresnel"], a_mix.inputs["Value"])
            nt.links.new(a_mix.outputs["Result"], bsdf.inputs["Alpha"])
        else:
            bsdf.inputs["Alpha"].default_value = alpha_edge

        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["IOR"].default_value = 1.38
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.95
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Coat Roughness"].default_value = 0.02
        if emit_s > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emit_col
            bsdf.inputs["Emission Strength"].default_value = emit_s
        return m

    # Slot 0 (Main Torrent + Strands): 60% Pitch-Black Obsidian Tar swirled with 40% Deep Coagulated Arterial Blood!
    m_black_sheet = make_mat(
        "M_SC_Fluid_BlackSheet",
        [
            (0.00, (0.003, 0.001, 0.004, 1.0)),
            (0.52, (0.008, 0.002, 0.005, 1.0)),
            (0.68, (0.095, 0.003, 0.006, 1.0)),
            (0.88, (0.240, 0.007, 0.010, 1.0)),
        ],
        alpha_face=0.88, alpha_edge=0.96,
        rough=0.032, bump_str=0.48, scale_n=0.14,
        emit_col=(0.035, 0.001, 0.003, 1.0), emit_s=0.06,
        render_method="DITHERED",
    )
    # Slot 1 (Inner Braided Arterial Ribbons): Rich Dark Coagulated Blood (ZERO bright pink!)
    m_crimson_core = make_mat(
        "M_SC_Fluid_CrimsonCore",
        [
            (0.00, (0.012, 0.002, 0.004, 1.0)),
            (0.35, (0.085, 0.003, 0.005, 1.0)),
            (0.85, (0.220, 0.006, 0.009, 1.0)),
        ],
        alpha_face=0.92, alpha_edge=0.98,
        rough=0.042, bump_str=0.42, scale_n=0.18,
        emit_col=(0.120, 0.003, 0.005, 1.0), emit_s=0.10,
        render_method="DITHERED",
    )
    # Slot 2 (Peeling Curling Water Skins, Spray Crown & Fine Droplets): Glossy Wet Dark-Ink/Blood Translucent Curtains!
    m_froth_spray = make_mat(
        "M_SC_Fluid_FrothSpray",
        [
            (0.00, (0.004, 0.001, 0.005, 1.0)),
            (0.55, (0.018, 0.003, 0.006, 1.0)),
            (0.85, (0.185, 0.006, 0.009, 1.0)),
        ],
        alpha_face=0.45, alpha_edge=0.88,
        rough=0.035, bump_str=0.38, scale_n=0.20,
        emit_col=(0.065, 0.002, 0.004, 1.0), emit_s=0.08,
        render_method="DITHERED",
    )
    return [m_black_sheet, m_crimson_core, m_froth_spray]


def update_fluid_mesh_object(fluid_obj, mats, arm, t_pin: float, victim_eye_world: Vector):
    """Rebuild the 6-layer DrownedNun-architecture continuous quad fluid mesh directly on `fluid_obj` for frame `t_pin`!"""
    me = fluid_obj.data
    me.clear_geometry()

    head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
    hm3 = head_m.to_3x3().normalized()
    # Center DEAD INSIDE the gaping vertical split skull chasm & fangs!
    face_center = head_m.translation + (hm3 @ Vector((0.0, 21.0, 0.0)))
    aim_target = victim_eye_world + Vector((0.0, 28.0, -20.0))  # Stops 28cm clear of 1P lens & fans across victim's chest!
    fwd_init = (aim_target - face_center).normalized()
    mouth_origin = face_center + fwd_init * 4.0

    # Local head right/up axes in world space for lip tendrils
    head_up = (hm3 @ Vector((0.0, 1.0, 0.0))).normalized()
    head_right = head_up.cross(fwd_init).normalized()

    verts, quads, kinds, uvs = fluid.build_abyssal_spray_frame(
        t_pin,
        np.array([mouth_origin.x, mouth_origin.y, mouth_origin.z], dtype=np.float64),
        np.array([aim_target.x, aim_target.y, aim_target.z], dtype=np.float64),
        np.array([head_right.x, head_right.y, head_right.z], dtype=np.float64),
        np.array([head_up.x, head_up.y, head_up.z], dtype=np.float64),
    )

    # Animate shader UV flow offset for genuine moving ripple advection!
    for m in mats:
        mp = m.node_tree.nodes.get("FlowMap")
        if mp:
            mp.inputs["Location"].default_value = (0.0, -t_pin * 1.65, t_pin * 0.45)

    if len(verts) == 0 or len(quads) == 0:
        return verts, quads, kinds

    me.from_pydata(verts.tolist(), [], quads.tolist())
    # Assign per-face optical material slot: Kind 0,5 -> Swirling Black-Crimson Main Torrent(0); Kind 4 -> Deep Crimson Core(1); Kind 1,2,3 -> Translucent Peeling Curtains/Crown/Droplets(2)
    slot_map = {0: 0, 5: 0, 4: 1, 1: 2, 2: 2, 3: 2}
    mat_idx = [slot_map.get(int(k), 0) for k in kinds]
    me.polygons.foreach_set("material_index", mat_idx)
    me.polygons.foreach_set("use_smooth", [True] * len(quads))
    me.update()
    return verts, quads, kinds


def bake_dnw2_for_ue5(arm, victim_eye_world: Vector):
    """Bake 72-frame (20 Hz over 3.60s) exact `DNW2` binary fluid cache `SC_AbyssSpray_DNW2.bin` for UE 5.8!"""
    act_pn = bpy.data.actions["A_SC_Pounce_PinSpray"]
    arm.animation_data.action = act_pn
    arm.location = Vector((0, 0, 0))
    scene = bpy.context.scene
    frames_data = []
    n_dnw = 73  # 20 Hz over 3.60s matching DrownedNunWater.cpp!
    for k in range(n_dnw):
        tp = (k / float(n_dnw - 1)) * 3.60
        scene.frame_set(int(round((tp / 3.60) * (OUT_T_PIN - 1))))
        bpy.context.view_layer.update()
        head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
        hm3 = head_m.to_3x3().normalized()
        face_center = head_m.translation + (hm3 @ Vector((0.0, 21.0, 0.0)))
        aim_target = victim_eye_world + Vector((0.0, 28.0, -20.0))
        fwd_init = (aim_target - face_center).normalized()
        mouth_origin = face_center + fwd_init * 4.0
        head_up = (hm3 @ Vector((0.0, 1.0, 0.0))).normalized()
        head_right = head_up.cross(fwd_init).normalized()
        v, q, fk, _ = fluid.build_abyssal_spray_frame(
            tp,
            np.array([mouth_origin.x, mouth_origin.y, mouth_origin.z], dtype=np.float64),
            np.array([aim_target.x, aim_target.y, aim_target.z], dtype=np.float64),
            np.array([head_right.x, head_right.y, head_right.z], dtype=np.float64),
            np.array([head_up.x, head_up.y, head_up.z], dtype=np.float64),
        )
        frames_data.append((v, q, fk))
    out_bin = FLUID_DIR / "SC_AbyssSpray_DNW2.bin"
    fluid.export_dnw2_cache(frames_data, out_bin)
    return out_bin


def setup_wet_optics_studio(scene):
    """Enhanced `DrownedNun VisualR12`-style rim-lit studio so wet glossy black+crimson liquid gleams like real fluid photography!"""
    cam = s11.setup_studio(scene)
    # Add crisp wet-specular grazing backlight & side-rim so dark translucent liquid catches bright Fresnel highlights!
    for nm, loc, tgt, e, sz, col in [
        ("Fluid_BackRim", (-220, 140, 260), (0, -120, 100), 2200, 180, (1.0, 0.90, 0.90)),
        ("Fluid_SpecKey", (220, -290, 240), (0, -120, 100), 1600, 160, (1.0, 0.96, 0.94)),
        ("Fluid_LowCrimson", (0, -240, 35), (0, -110, 115), 480, 120, (1.0, 0.45, 0.45)),
    ]:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.energy = e
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return cam


def render_all_previews(arm):
    scene = bpy.context.scene
    cam = setup_wet_optics_studio(scene)

    fluid_mesh = bpy.data.meshes.new("SC_AbyssFluid_Mesh")
    fluid_obj = bpy.data.objects.new("SC_AbyssFluid_Obj", fluid_mesh)
    scene.collection.objects.link(fluid_obj)
    mats = build_optical_fluid_materials()
    for m in mats:
        fluid_obj.data.materials.append(m)

    def aim(eye, tgt, lens=40.0, res=(540, 620)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    EYE_1P_PIN = Vector((0.0, -184.0, 46.0))
    AIM_1P_PIN = Vector((0.0, -96.0, 142.0))

    # ── Sheet 1: 8-Panel New Uncanny Eldritch Pounce Motion Audit ─
    motion_shots = [
        ("A_SC_Pounce_Windup",   8,   (210, -420, 210), (0, -10, 195), 42.0, -1.0, "1. BROKEN-DOLL +58° NECK SNAP (0.13s)"),
        ("A_SC_Pounce_Windup",   26,  (295, -350, 138), (0, -15, 108), 38.0, -1.0, "2. QUADRUPED KNUCKLE-SLAM COIL (0.43s)"),
        ("A_SC_Pounce_Windup",   36,  (70,  -435, 132), (0, -15, 118), 40.0, -1.0, "3. 4-FRAME REVERSE -52° PUPPET TICK!"),
        ("A_SC_Pounce_Windup",   54,  (310, -340, 165), (0, -30, 145), 38.0, -1.0, "4. WHIP-UNCOIL EXPLOSIVE LAUNCH (0.90s)"),
        ("A_SC_Pounce_Flight",   18,  (355, -310, 185), (0, -15, 162), 38.0, -1.0, "5. CORKSCREW MANTIS-CLAW LEAP (SIDE)"),
        ("A_SC_Pounce_Flight",   22,  (35,  -455, 165), (0, -15, 165), 36.0, -1.0, "6. BROKEN-NECK LEAP STRAIGHT AT 1P!"),
        ("A_SC_Pounce_PinSpray", 34,  EYE_1P_PIN,       AIM_1P_PIN,    22.0, 0.57, "7. 1P ASYMMETRIC PIN + PUPPET TICK (0%)"),
        ("A_SC_Pounce_PinSpray", 70,  EYE_1P_PIN,       AIM_1P_PIN,    22.0, 1.17, "8. 1P VIOLENT SKULL RUPTURE (128%)"),
    ]
    for i, (cname, fr, eye, tgt, lens, tp, _) in enumerate(motion_shots):
        arm.location = Vector((0, 0, 0))
        arm.animation_data.action = bpy.data.actions[cname]
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        update_fluid_mesh_object(fluid_obj, mats, arm, tp, EYE_1P_PIN)
        aim(eye, tgt, lens=lens, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"motion_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    # ── Sheet 2: 4-Panel Dedicated Approved `DrownedNun` Multi-Layer Optical Fluid Close-Up QA ─
    fluid_shots = [
        (78,  1.30, EYE_1P_PIN,       AIM_1P_PIN,          22.0, "1. 1P VICTIM POV: BURST 1 BLACK+CRIMSON TORRENT"),
        (110, 1.83, EYE_1P_PIN,       AIM_1P_PIN,          22.0, "2. 1P VICTIM POV: BURST 2 PEELING SKINS + VEINS"),
        (110, 1.83, (260, -235, 132), (0, -108, 102),      40.0, "3. SIDE 3/4 RIM-LIT OPTICAL FLUID TORRENT"),
        (144, 2.40, (145, -245, 128), (0, -108, 118),      46.0, "4. MACRO: SKULL-LIP STRANDS, CROWN & CURLING SKINS"),
    ]
    arm.animation_data.action = bpy.data.actions["A_SC_Pounce_PinSpray"]
    arm.location = Vector((0, 0, 0))
    for i, (fr, tp, eye, tgt, lens, _) in enumerate(fluid_shots):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        update_fluid_mesh_object(fluid_obj, mats, arm, tp, EYE_1P_PIN)
        aim(eye, tgt, lens=lens, res=(580, 640))
        scene.render.filepath = str(SCRATCH_DIR / f"fluid_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    # ── 3 Real-Time 3D GIFs! ─
    # Timeline: 0.00..0.90s Windup (at Y=+380) -> 0.90..1.60s Ballistic Corkscrew Leap (Y=+380->0, Z=+110) -> 1.60..5.20s PinSpray!
    act_wu = bpy.data.actions["A_SC_Pounce_Windup"]
    act_fl = bpy.data.actions["A_SC_Pounce_Flight"]
    act_pn = bpy.data.actions["A_SC_Pounce_PinSpray"]

    gif_side_frames, gif_1p_frames = [], []
    n_full = 64
    total_full_s = 5.20
    for k in range(n_full):
        gt = (k / float(n_full - 1)) * total_full_s
        if gt < 0.90:
            arm.location = Vector((0.0, 380.0, 0.0))
            arm.animation_data.action = act_wu
            scene.frame_set(int(round((gt / 0.90) * (OUT_T_WINDUP - 1))))
            bpy.context.view_layer.update()
            t_pin_local = -1.0
        elif gt < 1.60:
            u_fl = (gt - 0.90) / 0.70
            arm.location = Vector((0.0, 380.0 * (1.0 - u_fl), 110.0 * 4.0 * u_fl * (1.0 - u_fl)))
            arm.animation_data.action = act_fl
            scene.frame_set(int(round(u_fl * (OUT_T_FLIGHT - 1))))
            bpy.context.view_layer.update()
            t_pin_local = -1.0
        else:
            t_pin_local = min(3.60, gt - 1.60)
            arm.location = Vector((0.0, 0.0, 0.0))
            arm.animation_data.action = act_pn
            scene.frame_set(int(round((t_pin_local / 3.60) * (OUT_T_PIN - 1))))
            bpy.context.view_layer.update()
        update_fluid_mesh_object(fluid_obj, mats, arm, t_pin_local, EYE_1P_PIN)

        cam_y_track = knots_val(gt, [(0.0, 230.0), (0.90, 210.0), (1.60, -55.0), (5.20, -60.0)])
        aim((475, cam_y_track - 190, 178), (0, cam_y_track, 118), lens=34.0, res=(384, 384))
        ps = SCRATCH_DIR / f"full_side_{k:03d}.png"
        scene.render.filepath = str(ps); bpy.ops.render.render(write_still=True)
        gif_side_frames.append((str(ps), gt, t_pin_local))

        stand_eye = Vector((0.0, -112.0, 165.0))
        if gt < 1.60:
            head_w = (arm.matrix_world @ arm.pose.bones["head"].matrix).translation.copy()
            eye_1p = stand_eye
            tgt_1p = Vector((0.0, head_w.y, clamp(head_w.z - 12.0, 105.0, 265.0)))
        else:
            fall_a = sstep((t_pin_local - 0.05) / 0.51)
            eye_1p = stand_eye.lerp(EYE_1P_PIN, fall_a)
            if t_pin_local < 0.18:
                jolt = 4.5 * math.sin(t_pin_local * 55.0) * (1.0 - t_pin_local / 0.18)
                eye_1p = eye_1p + Vector((jolt * 0.5, 0.0, jolt))
            tgt_1p = AIM_1P_PIN
        aim(eye_1p, tgt_1p, lens=22.0, res=(384, 384))
        p1 = SCRATCH_DIR / f"full_1p_{k:03d}.png"
        scene.render.filepath = str(p1); bpy.ops.render.render(write_still=True)
        gif_1p_frames.append((str(p1), gt, t_pin_local))

    # Dedicated 1P Pin + Optical Fluid Torrent Close-up GIF (48 frames over 3.60s)
    arm.location = Vector((0.0, 0.0, 0.0))
    arm.animation_data.action = act_pn
    pin_1p_frames = []
    n_pin_gif = 48
    for k in range(n_pin_gif):
        tp = (k / float(n_pin_gif - 1)) * 3.60
        scene.frame_set(int(round((tp / 3.60) * (OUT_T_PIN - 1))))
        bpy.context.view_layer.update()
        update_fluid_mesh_object(fluid_obj, mats, arm, tp, EYE_1P_PIN)
        fall_a = sstep((tp - 0.04) / 0.44)
        eye_p = Vector((0.0, -138.0, 110.0)).lerp(EYE_1P_PIN, fall_a)
        aim(eye_p, AIM_1P_PIN, lens=22.0, res=(384, 420))
        pp = SCRATCH_DIR / f"pin_1p_{k:03d}.png"
        scene.render.filepath = str(pp); bpy.ops.render.render(write_still=True)
        pin_1p_frames.append((str(pp), tp))

    (SCRATCH_DIR / "eldritch_meta.json").write_text(
        json.dumps(
            {
                "motion_labels": [x[6] for x in motion_shots],
                "fluid_labels": [x[5] for x in fluid_shots],
                "gif_side": gif_side_frames,
                "gif_1p": gif_1p_frames,
                "gif_pin_1p": pin_1p_frames,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("[ALL ELDRITCH POUNCE + DNW2 FLUID OPTICS RENDERS DONE!]", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    h = RigHelper(arm, body)

    # Extract genuine RTX 3080 Ti MotionBricks FP16 neural dynamics for Windup & Flight!
    dyn_wu = extract_neural_dynamics(MB_NPZ, 0, 25, OUT_T_WINDUP)
    dyn_fl = extract_neural_dynamics(MB_NPZ, 25, 46, OUT_T_FLIGHT)

    st_wu = build_eldritch_windup(h, dyn_wu)
    wu_end = sample_action_pose(arm, st_wu["action"], OUT_T_WINDUP - 1)
    st_fl = build_eldritch_flight(h, wu_end, dyn_fl)
    st_pn = build_eldritch_pin_spray(h)

    # Atomically save master blend BEFORE adding temporary preview fluid mesh!
    arm.location = Vector((0, 0, 0))
    for a in bpy.data.actions:
        a.use_fake_user = True
    tmp_blend = ANIMS_BLEND.with_name(ANIMS_BLEND.stem + "_tmp.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
    shutil.move(str(tmp_blend), str(ANIMS_BLEND))

    # Bake real UE 5.8 `DNW2` binary fluid cache!
    dnw2_bin = bake_dnw2_for_ue5(arm, Vector((0.0, -184.0, 46.0)))

    # Update motion_contract_v1.json
    contract_path = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    contract["pounce_grab_contract"] = {
        "reference_architecture": "AMimicSpriteBoss (MimicSpritePounce.cpp) + UPlayerKnockdownComponent::BeginPinnedKnockdown + USymbioticHeartGrabComponent::ApplyUnblockableMagicAndSanity + DrownedNunWater (DNW2 / water.ush)",
        "phases": ["Windup (0.90s)", "Flight (ballistic 0.50..0.82s)", "PinSpray (3.60s)", "Whiff (0.95s)", "Recover (0.55s)"],
        "boss_pin_standoff_cm": 112.0,
        "victim_1p_lying_eye_offset_cm": [-72.0, 0.0, 46.0],
        "captor_steady_aim_offset_local_cm": [96.0, 0.0, 142.0],
        "spray_window_s": [1.18, 2.90],
        "spray_burst_times_s": [1.26, 1.82, 2.38],
        "damage_type": "MagicDamage (CoreCombatFormula::Defense mdef + MagicVulnerabilityMultiplier + UCombatDirectDamage)",
        "sanity_drain": "UFPSSurvivalComponent::ApplySanityDamage per spray burst",
        "approved_fluid_system": {
            "source_architecture": "DrownedNunR10/liquid.py + VisualR12/water.ush + UDNWaterSurface (DNW2)",
            "hlsl_shader": str(FLUID_DIR / "SteleCantor_AbyssFluid.ush"),
            "dnw2_binary_cache": str(dnw2_bin),
            "layers": ["60x24 twisted obsidian sheath (Kind 0)", "40x14 braided arterial-crimson core (Kind 4)", "5x 34x6 peeling curling liquid skins (Kind 3/4)", "6 skull-lip strands + 4 wake ribbons (Kind 5)", "48x10 erupting spray crown (Kind 2)", "150 velocity-aligned micro-droplets (Kind 1)"],
        },
    }
    contract["clips"]["A_SC_Pounce_Windup"] = {
        "frames": st_wu["frames"], "duration_s": st_wu["duration_s"], "loop": False,
        "source": "motionbricks_fp16_eldritch_spider_coil_v2",
        "default_face": "closed_0pct",
        "max_floor_err_cm": st_wu["max_floor_err_cm"],
        "l_sole_max_cm": st_wu["l_sole_max_cm"], "r_sole_max_cm": st_wu["r_sole_max_cm"],
        "fbx": st_wu["fbx"],
        "description": "投技 V2·折颈蛛伏蓄力（MotionBricks FP16 神经基底 + 折颈 +58° 歪头 → 右青铜环手砸地撑重、左爪高位螳螂镰倒勾 → 死寂微颤 + 4 帧反向 -52° 断颈咔嚓抽搐 → 爆发鞭甩蹬射，全程闭合人脸 0%）",
    }
    contract["clips"]["A_SC_Pounce_Flight"] = {
        "frames": st_fl["frames"], "duration_s": st_fl["duration_s"], "loop": False,
        "source": "motionbricks_fp16_corkscrew_spider_leap_v2",
        "default_face": "closed_0pct",
        "fbx": st_fl["fbx"],
        "description": "投技 V2·螺旋蛛跃飞扑（MotionBricks FP16 飞跃惯性 + 脊椎蛇行 S 波螺旋扭转、非对称螳螂双爪钳扑、错步剪刀腿 + 折颈死盯目标，全程闭合人脸 0%）",
    }
    contract["clips"]["A_SC_Pounce_PinSpray"] = {
        "frames": st_pn["frames"], "duration_s": st_pn["duration_s"], "loop": False,
        "source": "eldritch_asymmetric_pin_dnw2_fluid_v2",
        "face_arc": "0% closed w/ 2 puppet head ticks (0..0.78s) -> reverse neck snap & 128% rupture (0.78..1.20s) -> 3 irregular vomiting spasms (1.20..2.90s) -> 0.24s snap-shut 0%",
        "spray_burst_times_s": [1.26, 1.82, 2.38],
        "max_floor_err_cm": st_pn["max_floor_err_cm"],
        "l_sole_max_cm": st_pn["l_sole_max_cm"], "r_sole_max_cm": st_pn["r_sole_max_cm"],
        "fbx": st_pn["fbx"],
        "description": "投技 V2·错位跨骑压肩→折颈二次凝视→裂颅黑红水体喷瀑（非对称蛛姿跨骑，复刻溺亡修女 DNW2 六层连续水体网格 + T3/Clearwater 光学流纹着色器喷射黑红渊液，三段魔法伤害+降SAN）",
    }
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")

    render_all_previews(arm)


if __name__ == "__main__":
    main()
