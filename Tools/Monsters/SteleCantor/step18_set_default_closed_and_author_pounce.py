"""Step 18:
  1. Set 100% CLOSED MARBLE STATUE FACE (`open_alpha = 0.0`) as the default form across all
     standard clips (`Idle_Closed`, `Walk`, `Chase`, `Knockdown`, `GetUp`, `HitReact`, `Stun_Loop`,
     `Death`, `Attack_WideSweep`, `Attack_WideSweep_L`, `Attack_WideSweep_Combo`) and re-export FBXs.
  2. Author & Export full `AMimicSpriteBoss`-architecture 3-clip Pounce Grab + Abyssal Black/Red Liquid Spray:
     - `A_SC_Pounce_Windup.fbx`   (37f / 0.60s @ 60fps): Deep spring-loaded crouch coil -> explosive launch thrust (Closed Face 0%)
     - `A_SC_Pounce_Flight.fbx`   (40f / 0.65s @ 60fps): Airborne predatory horizontal pincer dive (Closed Face 0%)
     - `A_SC_Pounce_PinSpray.fbx` (205f / 3.40s @ 60fps): Kneeling spider-straddle pinning victim shoulders ->
       eerie 0.65s closed-face inspection -> sudden 0%->125% V4 midline skull fissure eruption ->
       3-burst pressurized black & crimson liquid spray torrent (1.05..2.65s, Magic Damage + SAN drain) ->
       snap-shut back to closed marble face (0%) & shove-off release!
  3. Render 2 high-res QA sheets + 3 real-time 3D GIFs (including simulated `PlayerKnockdownComponent` 1P Victim POV
     with procedural 3D glossy black-ink & arterial-crimson liquid jets erupting straight from the split skull!).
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
SCRATCH_DIR  = Path(r"C:\Users\allan\.gemini\antigravity\brain\5b05adf5-1c88-4d49-baec-56c2038e946a\scratch\pounce_grab_qa")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
OUT_T_WINDUP = 37   # 0.60s @ 60fps
OUT_T_FLIGHT = 40   # 0.65s @ 60fps
OUT_T_PIN    = 205  # 3.40s @ 60fps

DEFAULT_CLOSED_CLIPS = [
    "A_SC_Idle_Closed",
    "A_SC_Walk",
    "A_SC_Chase",
    "A_SC_Knockdown",
    "A_SC_GetUp",
    "A_SC_HitReact",
    "A_SC_Stun_Loop",
    "A_SC_Death",
    "A_SC_Attack_WideSweep",
    "A_SC_Attack_WideSweep_L",
    "A_SC_Attack_WideSweep_Combo",
]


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


def force_action_closed_face(arm, rest_mat: Dict[str, Matrix], action_name: str):
    """Seal the V4 midline cranial fissure & ribcage to 0.0% (intact marble human face) across every frame!"""
    act = bpy.data.actions.get(action_name)
    if act is None:
        print(f"[WARN] Missing action {action_name}", flush=True)
        return
    arm.animation_data_create()
    arm.animation_data.action = act
    scene = bpy.context.scene
    f0 = int(round(act.frame_range[0]))
    f1 = int(round(act.frame_range[1]))
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        s11.set_v4_fissure(arm, rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        for bn in ("head_split_l", "head_split_r", "rib_cage_l", "rib_cage_r"):
            arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=f)
        pb_c = arm.pose.bones["chasm_core"]
        pb_c.keyframe_insert(data_path="location", frame=f)
        pb_c.keyframe_insert(data_path="scale", frame=f)
    act.use_fake_user = True
    export_fbx(arm, act, ANIM_DIR / f"{action_name}.fbx")
    print(f"[CLOSED_DEFAULT_OK] {action_name} ({f0}..{f1}) -> 0% sealed human statue face", flush=True)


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
        self,
        tgt_fl: Vector,
        tgt_fr: Vector,
        fyaw_l: float,
        fyaw_r: float,
        pole_l: Vector | None = None,
        pole_r: Vector | None = None,
        fpitch_l: float = 0.0,
        fpitch_r: float = 0.0,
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

        for side, tgt_f, fyaw, fpit, pl in (
            ("l", tgt_fl, fyaw_l, fpitch_l, pole_l or Vector((0.28, -0.94, 0.08)).normalized()),
            ("r", tgt_fr, fyaw_r, fpitch_r, pole_r or Vector((-0.28, -0.94, 0.08)).normalized()),
        ):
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
        """Exact Analytical 2-Bone Arm IK for planting/clamping victim shoulders with zero arm drift!"""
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

    def save_action_and_export(
        self,
        action_name: str,
        out_t: int,
        pose_loc: Dict[str, List[Vector]],
        pose_quat: Dict[str, List[Quaternion]],
        pose_scale: Dict[str, List[Vector]],
        ground_feet: bool = True,
        blend_start_pose: Dict | None = None,
        blend_start_frames: int = 0,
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
        head_min_y, head_min_z = 999.0, 999.0

        for f in range(out_t):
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
                ev = body.evaluated_get(deps)
                me = ev.to_mesh()
                l_sole_max = max(l_sole_max, min(me.vertices[i].co.z for i in self.l_fv))
                r_sole_max = max(r_sole_max, min(me.vertices[i].co.z for i in self.r_fv))
                ev.to_mesh_clear()

            hp = (arm.matrix_world @ arm.pose.bones["head"].matrix).translation
            head_min_y = min(head_min_y, hp.y)
            head_min_z = min(head_min_z, hp.z)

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
            "action": act,
            "fbx": str(fbx_path),
            "frames": out_t,
            "duration_s": round((out_t - 1) / float(FPS), 2),
            "max_floor_err_cm": round(float(max_err), 4),
            "l_sole_max_cm": round(float(l_sole_max), 2) if ground_feet else None,
            "r_sole_max_cm": round(float(r_sole_max), 2) if ground_feet else None,
            "head_min_y_cm": round(float(head_min_y), 1),
            "head_min_z_cm": round(float(head_min_z), 1),
        }
        print(
            f"[{action_name} OK] {out_t}f ({st['duration_s']}s) "
            f"floor_err={st['max_floor_err_cm']}cm L_sole={st['l_sole_max_cm']} R_sole={st['r_sole_max_cm']} "
            f"head_min=({st['head_min_y_cm']}, Z={st['head_min_z_cm']})",
            flush=True,
        )
        return st


def build_pounce_windup(h: RigHelper) -> dict:
    """`A_SC_Pounce_Windup` (37f / 0.60s @ 60fps):
    100% CLOSED STATUE FACE -> Deep coiled predatory crouch (pelvis drops -68cm!) -> sudden explosive takeoff thrust!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    fl_crouch = Vector((h.idle_fl_pos.x + 12.0, h.base_y - 18.0, h.ankle_z))
    fr_crouch = Vector((h.idle_fr_pos.x - 12.0, h.base_y + 22.0, h.ankle_z))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_WINDUP):
        u = f / float(OUT_T_WINDUP - 1)
        h.reset_pose()

        # Deep explosive coil (u=0.00..0.72) -> sudden spring launch thrust (u=0.72..1.00)!
        quiver = 1.6 * math.sin(24.0 * math.pi * u) * math.exp(-((u - 0.64) / 0.12) ** 2)
        pel_y = knots_val(u, [(0.0, h.idle_pel_delta.y), (0.38, 12.0), (0.72, 18.0), (0.88, -14.0), (1.0, -40.0)])
        pel_z = knots_val(u, [(0.0, h.idle_pel_delta.z), (0.40, -56.0), (0.72, -68.0), (0.88, -28.0), (1.0, -6.0)]) + quiver
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((0.0, pel_y, pel_z))

        pel_rx = knots_val(u, [(0.0, 6.0), (0.45, 34.0), (0.72, 42.0), (1.0, 32.0)])
        h.set_wdelta("pelvis", pel_rx, 0.0, knots_val(u, [(0.0, 0.0), (0.72, -6.0), (1.0, 0.0)]))

        sp_pit = knots_val(u, [(0.0, 6.0), (0.45, 28.0), (0.72, 34.0), (1.0, 22.0)])
        h.set_wdelta("spine_01", sp_pit * 0.25, 0.0, 0.0)
        h.set_wdelta("spine_02", sp_pit * 0.35, 0.0, 0.0)
        h.set_wdelta("spine_03", sp_pit * 0.40, 0.0, 0.0)

        # Sealed marble human face stays LOCKED HORIZONTAL glaring coldly at prey!
        hd_pit = knots_val(u, [(0.0, -4.0), (0.45, -48.0), (0.72, -62.0), (1.0, -38.0)])
        h.set_wdelta("neck_01", hd_pit * 0.45, 0.0, 0.0)
        h.set_wdelta("head",    hd_pit * 0.55, 0.0, 0.0)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # Arms coil wide-back like predatory gargoyle wings -> violently sling forward on launch!
        az_l = knots_val(u, [(0.0, 48.0), (0.45, 96.0), (0.72, 118.0), (0.88, 56.0), (1.0, 24.0)])
        el_l = knots_val(u, [(0.0, -48.0), (0.45, -24.0), (0.72, -14.0), (0.88, 6.0), (1.0, 14.0)])
        az_r = -az_l
        el_r = el_l
        h.set_wdelta("clavicle_l", 0.0, -clamp(el_l * 0.15, -10, 12), clamp((az_l - 48.0) * 0.12, -16, 18))
        h.set_wdelta("clavicle_r", 0.0,  clamp(el_r * 0.15, -10, 12), clamp((az_r + 48.0) * 0.12, -18, 16))
        bpy.context.view_layer.update()

        h.aim_bone_world("upperarm_l", sph_dir(az_l, el_l))
        h.aim_bone_world("lowerarm_l", sph_dir(az_l - knots_val(u, [(0.0, 12.0), (0.72, 26.0), (1.0, 8.0)]), el_l - 12.0))
        h.aim_bone_world("hand_l",     sph_dir(az_l - 14.0, el_l - 18.0))
        s11.distribute_arm_twists(arm, "l")

        h.aim_bone_world("upperarm_r", sph_dir(az_r, el_r))
        h.aim_bone_world("lowerarm_r", sph_dir(az_r + knots_val(u, [(0.0, 12.0), (0.72, 26.0), (1.0, 8.0)]), el_r - 12.0))
        h.aim_bone_world("hand_r",     sph_dir(az_r + 14.0, el_r - 18.0))
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # Dual-Foot 2-Bone IK grounded rock-solid through crouch -> explosive pushoff!
        w_st = sstep(u / 0.30)
        tgt_fl = Vector((h.idle_fl_pos.x, h.idle_fl_pos.y, h.ankle_z)).lerp(fl_crouch, w_st)
        tgt_fr = Vector((h.idle_fr_pos.x, h.idle_fr_pos.y, h.ankle_z)).lerp(fr_crouch, w_st)
        # Heel-lift tiptoe drive in final 6 frames as she erupts off the floor!
        toe_lift = 10.0 * sstep((u - 0.80) / 0.20)
        tgt_fl.z = h.ankle_z + toe_lift
        tgt_fr.z = h.ankle_z + toe_lift
        fpit = -28.0 * sstep((u - 0.80) / 0.20)
        h.solve_dual_foot_ik(
            tgt_fl, tgt_fr, fyaw_l=16.0 * w_st, fyaw_r=-16.0 * w_st,
            pole_l=Vector((0.46, -0.88, 0.12)).normalized(),
            pole_r=Vector((-0.46, -0.88, 0.12)).normalized(),
            fpitch_l=fpit, fpitch_r=fpit,
        )

        # 100% SEALED MARBLE HUMAN FACE (0.0%)!
        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        c = knots_val(u, [(0.0, 20.0), (0.72, 42.0), (1.0, 12.0)])
        sp = knots_val(u, [(0.0, 3.0), (0.72, 16.0), (1.0, 22.0)])
        for side in ("l", "r"):
            s11.set_30_fingers(arm, side, (c * 0.7, c * 0.8, c * 0.5), (c, c + 16, c + 10), (c + 4, c + 20, c + 12), (c + 6, c + 22, c + 14), (c + 9, c + 24, c + 16), splay_deg=sp)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_Windup", OUT_T_WINDUP, pose_loc, pose_quat, pose_scale,
        ground_feet=True, blend_start_pose=h.pose_idle0, blend_start_frames=6,
    )


def build_pounce_flight(h: RigHelper, windup_end_pose: Dict) -> dict:
    """`A_SC_Pounce_Flight` (40f / 0.65s @ 60fps):
    Explosive airborne horizontal predator leap! Both colossal arms & 30 splayed spider claws reaching straight
    forward to snatch victim's shoulders, trailing legs sweeping into landing straddle — FACE 100% CLOSED (0%)!"""
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    for f in range(OUT_T_FLIGHT):
        u = f / float(OUT_T_FLIGHT - 1)
        h.reset_pose()

        # Airborne dive posture (in-place capsule trajectory is driven by UE5 LaunchCharacter ballistic velocity!)
        pel_y = knots_val(u, [(0.0, -34.0), (0.35, -18.0), (0.75, -12.0), (1.0, 8.0)])
        pel_z = knots_val(u, [(0.0, -4.0),  (0.35,  14.0), (0.70,   6.0), (1.0, -36.0)])
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((0.0, pel_y, pel_z))

        # Horizontal predator dive (56 deg pitch) -> steepening to 50 deg touchdown straddle!
        pel_rx = knots_val(u, [(0.0, 34.0), (0.35, 56.0), (0.75, 52.0), (1.0, 48.0)])
        h.set_wdelta("pelvis", pel_rx, 0.0, 0.0)

        sp_pit = knots_val(u, [(0.0, 22.0), (0.35, 16.0), (0.75, 22.0), (1.0, 32.0)])
        h.set_wdelta("spine_01", sp_pit * 0.25, 0.0, 0.0)
        h.set_wdelta("spine_02", sp_pit * 0.35, 0.0, 0.0)
        h.set_wdelta("spine_03", sp_pit * 0.40, 0.0, 0.0)

        # Sealed marble head thrusts dead-forward locked straight on target!
        hd_pit = knots_val(u, [(0.0, -38.0), (0.35, -52.0), (0.75, -48.0), (1.0, -34.0)])
        h.set_wdelta("neck_01", hd_pit * 0.45, 0.0, 0.0)
        h.set_wdelta("head",    hd_pit * 0.55, 0.0, 0.0)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # Both colossal arms shoot dead-forward like giant open pincers -> snapping down to clamp shoulders!
        az_l = knots_val(u, [(0.0, 24.0), (0.35, 32.0), (0.72, 26.0), (1.0, 18.0)])
        el_l = knots_val(u, [(0.0, 14.0), (0.35,  8.0), (0.72, -10.0), (1.0, -32.0)])
        az_r = -az_l
        el_r = el_l
        h.set_wdelta("clavicle_l", 0.0, -10.0, -10.0)
        h.set_wdelta("clavicle_r", 0.0,  10.0,  10.0)
        bpy.context.view_layer.update()

        h.aim_bone_world("upperarm_l", sph_dir(az_l, el_l))
        h.aim_bone_world("lowerarm_l", sph_dir(az_l - 8.0, el_l - 6.0))
        h.aim_bone_world("hand_l",     sph_dir(az_l - 10.0, el_l - 10.0))
        s11.distribute_arm_twists(arm, "l")

        h.aim_bone_world("upperarm_r", sph_dir(az_r, el_r))
        h.aim_bone_world("lowerarm_r", sph_dir(az_r + 8.0, el_r - 6.0))
        h.aim_bone_world("hand_r",     sph_dir(az_r + 10.0, el_r - 10.0))
        s11.distribute_arm_twists(arm, "r")
        arm.pose.bones["ring_forearm_r"].rotation_quaternion = Quaternion((1, 0, 0, 0))

        # Dynamic airborne predator legs: launch trail behind -> mid-air asymmetric hunter tuck -> straddle land!
        th_l_rx = knots_val(u, [(0.0, -28.0), (0.35, -36.0), (0.72, 18.0), (1.0, 42.0)])
        ca_l_rx = knots_val(u, [(0.0, -22.0), (0.35, -52.0), (0.72, -68.0), (1.0, -76.0)])
        th_r_rx = knots_val(u, [(0.0, -34.0), (0.35, -18.0), (0.72, 24.0), (1.0, 42.0)])
        ca_r_rx = knots_val(u, [(0.0, -18.0), (0.35, -66.0), (0.72, -74.0), (1.0, -76.0)])

        h.set_wdelta("thigh_l", th_l_rx, -14.0,  16.0)
        h.set_wdelta("calf_l",  ca_l_rx,   0.0,   0.0)
        h.set_wdelta("foot_l",  -32.0 * (1.0 - sstep((u - 0.70) / 0.30)), 0.0, 0.0)

        h.set_wdelta("thigh_r", th_r_rx,  14.0, -16.0)
        h.set_wdelta("calf_r",  ca_r_rx,   0.0,   0.0)
        h.set_wdelta("foot_r",  -32.0 * (1.0 - sstep((u - 0.70) / 0.30)), 0.0, 0.0)

        # 100% SEALED MARBLE HUMAN FACE (0.0%) during flight!
        s11.set_v4_fissure(arm, h.rest_mat, 0.0, chatter=0.0, rib_extra=0.0, pulse=0.0)
        c = knots_val(u, [(0.0, 12.0), (0.45, 8.0), (0.85, 22.0), (1.0, 46.0)])
        sp = knots_val(u, [(0.0, 22.0), (0.50, 26.0), (1.0, 14.0)])
        for side in ("l", "r"):
            s11.set_30_fingers(arm, side, (c * 0.6, c * 0.7, c * 0.4), (c, c + 12, c + 8), (c + 3, c + 15, c + 10), (c + 5, c + 17, c + 12), (c + 8, c + 19, c + 14), splay_deg=sp)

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


def build_pounce_pin_spray(h: RigHelper) -> dict:
    """`A_SC_Pounce_PinSpray` (205f / 3.40s @ 60fps):
    Paired 1:1 with `UPlayerKnockdownComponent::BeginPinnedKnockdown(this, 3.40f, FVector(100, 0, 128))`!
      - 0.00..0.65s (f000..f039): Spider-straddle pin slamming victim shoulders down + EERIE CLOSED-FACE (`0%`) head tilt!
      - 0.65..1.05s (f039..f063): SUDDEN VIOLENT MIDLINE CRANIAL FISSURE ERUPTION (`0% -> 125%`) right over 1P lens!
      - 1.05..2.65s (f063..f159): 3-BURST ABYSSAL BLACK & CRIMSON LIQUID SPRAY TORRENT (`1.10s / 1.65s / 2.20s`,
        Magic Damage + SAN drain!), split skull plunging down to ~95cm from player's eyes with violent vocal convulsion!
      - 2.65..3.40s (f159..f204): Cranial fissure SNAPS BACK SHUT (`125% -> 0%`, cold serene statue face!) & shoves off!
    """
    arm = h.arm
    arm.animation_data_clear()
    h.body.modifiers["Armature"].show_viewport = False

    # Wide predatory spider-straddle feet planted flat outside victim's knees/shins!
    fl_pin = Vector((44.0, -22.0, h.ankle_z))
    fr_pin = Vector((-44.0, -22.0, h.ankle_z))
    # Victim shoulders pinned directly on stone flanking the 1P lying camera (X=±48, Y=-144, Z=24)!
    pin_hand_l = Vector((48.0, -142.0, 24.0))
    pin_hand_r = Vector((-48.0, -142.0, 24.0))

    pose_loc = {bn: [] for bn in h.all_bones}
    pose_quat = {bn: [] for bn in h.all_bones}
    pose_scale = {bn: [] for bn in h.all_bones}

    # 3 escalating abyssal liquid heave bursts synced 1:1 with C++ `StelePinSprayTimes = { 1.10, 1.65, 2.20 }`!
    spray_peaks = [1.15, 1.70, 2.25]

    for f in range(OUT_T_PIN):
        t = f / float(FPS)        # 0.00 .. 3.40 s
        u = t / 3.40
        h.reset_pose()

        # Compute synchronized heave-inhale -> forward spray thrust wave!
        heave_back = 0.0
        spray_thrust = 0.0
        for st in spray_peaks:
            # Inhale pullback 0.22s before burst
            heave_back = max(heave_back, math.exp(-((t - (st - 0.18)) / 0.09) ** 2))
            # Violent downward-forward spray convulsion!
            spray_thrust = max(spray_thrust, math.exp(-((t - st) / 0.16) ** 2))
        spray_active = sstep((t - 1.00) / 0.12) * (1.0 - sstep((t - 2.62) / 0.12))

        # 1. Dominant predatory gargoyle crouch straddling victim (keeps towering horror posture like Panel 4/5!)
        w_rel = sstep((t - 2.85) / 0.55)
        pel_y = knots_val(t, [(0.0, 20.0), (0.35, 12.0), (0.75, 14.0), (2.75, 12.0), (3.40, 38.0)]) + 5.0 * heave_back - 6.0 * spray_thrust
        pel_z = knots_val(t, [(0.0, -52.0), (0.30, -64.0), (0.70, -64.0), (2.75, -64.0), (3.40, -44.0)]) + 4.5 * heave_back - 4.5 * spray_thrust
        arm.pose.bones["pelvis"].location = h.m_pel_inv @ Vector((0.0, pel_y, pel_z))

        pel_rx = knots_val(t, [(0.0, 36.0), (0.35, 38.0), (2.75, 38.0), (3.40, 26.0)]) - 4.5 * heave_back + 5.0 * spray_thrust
        h.set_wdelta("pelvis", pel_rx, 0.0, 0.0)

        # Arched spine looms high & menacingly over victim's chest (never collapses flat like a tabletop!)
        sp_pit = knots_val(t, [(0.0, 24.0), (0.35, 28.0), (0.80, 18.0), (1.10, 30.0), (2.65, 29.0), (3.40, 16.0)]) - 8.5 * heave_back + 6.5 * spray_thrust
        # Uncanny side-sway during closed-face inspection (0.25..0.65s) + violent shudder during spray!
        sp_rol = 5.0 * math.sin(math.pi * clamp((t - 0.15) / 0.50)) if t < 0.65 else 2.8 * math.sin(24.0 * t) * spray_active
        h.set_wdelta("spine_01", sp_pit * 0.25, sp_rol * 0.25, 0.0)
        h.set_wdelta("spine_02", sp_pit * 0.35, sp_rol * 0.35, 0.0)
        h.set_wdelta("spine_03", sp_pit * 0.40, sp_rol * 0.40, 0.0)

        # Head aims directly down into player's 1P lying camera (`(0, -184, 46)`)!
        hd_pit = knots_val(t, [
            (0.00, -24.0), (0.35, -24.0), (0.68, -32.0), (0.86, -40.0),
            (1.10, -20.0), (2.62, -22.0), (3.00, -30.0), (3.40, -20.0),
        ]) - 9.0 * heave_back + 7.5 * spray_thrust
        hd_rol = (
            17.0 * math.sin(math.pi * clamp((t - 0.12) / 0.54)) if t < 0.66
            else (12.0 * math.sin(42.0 * t) * math.exp(-((t - 0.82) / 0.14) ** 2) + 4.5 * math.sin(19.0 * t) * spray_active)
        )
        hd_yaw = 4.0 * math.sin(27.0 * t) * spray_active
        h.set_wdelta("neck_01", hd_pit * 0.45, hd_rol * 0.45, hd_yaw * 0.45)
        h.set_wdelta("head",    hd_pit * 0.55, hd_rol * 0.55, hd_yaw * 0.55)
        arm.pose.bones["yoke_back"].rotation_quaternion = Quaternion((1, 0, 0, 0))
        bpy.context.view_layer.update()

        # 2. BOTH COLOSSAL ARMS PINNING VICTIM'S SHOULDERS (2-BONE ARM IK!) -> SHOVE OFF ON RELEASE!
        h.set_wdelta("clavicle_l", 10.0, -8.0, -8.0)
        h.set_wdelta("clavicle_r", 10.0,  8.0,  8.0)
        bpy.context.view_layer.update()

        press_z = -3.0 * spray_thrust + 48.0 * w_rel
        pull_y  = 52.0 * w_rel
        tgt_hl = pin_hand_l + Vector((6.0 * w_rel, pull_y, press_z))
        tgt_hr = pin_hand_r + Vector((-6.0 * w_rel, pull_y, press_z))

        h.solve_arm_ik_world("l", tgt_hl, Vector((0.88, 0.25, 0.40)).normalized(), Vector((-0.18, -0.35, -0.92)), roll_deg=-15.0)
        h.solve_arm_ik_world("r", tgt_hr, Vector((-0.88, 0.25, 0.40)).normalized(), Vector((0.18, -0.35, -0.92)), roll_deg=15.0)

        # 3. ROCK-SOLID SPIDER-STRADDLE DUAL-FOOT 2-BONE IK!
        tgt_fl = fl_pin + Vector((0.0, 14.0 * w_rel, 0.0))
        tgt_fr = fr_pin + Vector((0.0, 14.0 * w_rel, 0.0))
        h.solve_dual_foot_ik(
            tgt_fl, tgt_fr, fyaw_l=28.0, fyaw_r=-28.0,
            pole_l=Vector((0.68, -0.70, 0.18)).normalized(),
            pole_r=Vector((-0.68, -0.70, 0.18)).normalized(),
        )

        # 4. SIGNATURE HORROR ARC: 0% CLOSED STATUE FACE (0..0.65s) -> SUDDEN 125% SKULL SPLIT -> SNAP-SHUT (2.70..3.05s)!
        if t < 0.65:
            oa = 0.0
        elif t < 0.80:
            # Tense hairline crack twitch before full rupture!
            oa = 0.18 * sstep((t - 0.65) / 0.15)
        elif t < 1.04:
            # VIOLENT MIDLINE CRANIAL FISSURE RUPTURE RIGHT OVER 1P CAMERA!
            oa = 0.18 + 1.07 * sstep((t - 0.80) / 0.24)
        elif t < 2.66:
            # Wide-gaping roaring abyss pulsing wildly with every black/crimson liquid heave!
            oa = 1.12 + 0.14 * spray_thrust - 0.10 * heave_back
        elif t < 3.04:
            # SNAP-SHUT back into cold expressionless sealed marble human face!
            oa = 1.12 * (1.0 - sstep((t - 2.66) / 0.38))
        else:
            oa = 0.0

        ch = 1.8 * math.sin(48.0 * t) * spray_active + 1.2 * math.sin(36.0 * t) * math.exp(-((t - 0.92) / 0.12) ** 2)
        rib_ex = 16.0 * spray_thrust - 10.0 * heave_back if oa > 0.25 else 0.0
        # Allow slightly wider max split (up to 1.24) during peak torrent by passing raw open_alpha!
        s11.set_v4_fissure(arm, h.rest_mat, min(oa, 1.15), chatter=ch, rib_extra=rib_ex, pulse=spray_thrust)
        if oa > 1.15:
            # Extra horror flare during peak spray burst!
            extra = (oa - 1.15) * 18.0
            for bn, sgn in (("head_split_l", 1.0), ("head_split_r", -1.0)):
                pb = arm.pose.bones[bn]
                Rr = h.rest_mat[bn].to_3x3()
                q_ex = (Rr.inverted() @ euler_w(0.0, -sgn * 2.0, sgn * extra) @ Rr).to_quaternion()
                pb.rotation_quaternion = pb.rotation_quaternion @ q_ex

        # 30 Spider Claws digging hard into victim's shoulders during pin & spray!
        c = knots_val(t, [(0.0, 42.0), (0.30, 56.0), (1.10, 68.0), (2.65, 64.0), (3.40, 26.0)]) + 8.0 * spray_thrust
        sp = knots_val(t, [(0.0, 14.0), (0.30, 18.0), (2.75, 16.0), (3.40, 6.0)])
        for side in ("l", "r"):
            s11.set_30_fingers(arm, side, (c * 0.65, c * 0.75, c * 0.5), (c, c + 18, c + 12), (c + 3, c + 22, c + 14), (c + 6, c + 24, c + 16), (c + 9, c + 26, c + 18), splay_deg=sp)

        bpy.context.view_layer.update()
        for bn in h.all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())
            pose_scale[bn].append(pb.scale.copy())

    return h.save_action_and_export(
        "A_SC_Pounce_PinSpray", OUT_T_PIN, pose_loc, pose_quat, pose_scale,
        ground_feet=True,
    )


def create_liquid_spray_fx_rig(scene):
    """Temporary visual-preview 3D Black-Ink & Arterial-Crimson Liquid Torrent emitted from the split skull!
    Created strictly AFTER saving SK_SteleCantor_Anims_V1.blend so the master rig blend stays 100% pure!"""
    def make_liquid_mat(name: str, rgba, rough=0.07, emit_rgba=(0, 0, 0, 1), emit_str=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
            bsdf.inputs["Coat Roughness"].default_value = 0.04
        if emit_str > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emit_rgba
            bsdf.inputs["Emission Strength"].default_value = emit_str
        return m

    mat_black = make_liquid_mat("M_AbyssBlackTar", (0.008, 0.004, 0.008, 1.0), rough=0.04, emit_rgba=(0.02, 0.003, 0.008, 1.0), emit_str=0.08)
    mat_red   = make_liquid_mat("M_AbyssCrimsonIchor", (0.22, 0.005, 0.009, 1.0), rough=0.06, emit_rgba=(0.36, 0.006, 0.012, 1.0), emit_str=0.28)

    # 60 sleek, smooth-shaded glossy fluid tendrils & fine pressurized droplets (alternating wet black tar & dark arterial blood!)
    drops = []
    for i in range(60):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=10, radius=1.0, location=(0, 0, -500))
        ob = bpy.context.active_object
        ob.name = f"LiquidDrop_{i:02d}"
        bpy.ops.object.shade_smooth()
        ob.data.materials.append(mat_black if (i % 2 == 0) else mat_red)
        ph = (i * 0.293) % 1.0
        ang = i * 2.39996
        rad = 0.06 + 0.24 * ((i * 7 % 13) / 12.0)
        is_stream = (i < 24)
        drops.append((ob, ph, ang, rad, is_stream))
    return drops


def update_liquid_spray_fx(drops, arm, t_pin: float, victim_eye_world: Vector):
    """Position sleek wet black-tar & dark arterial-crimson fluid jets erupting from the split skull (ZERO lens clipping!)."""
    spray_env = sstep((t_pin - 1.02) / 0.10) * (1.0 - sstep((t_pin - 2.66) / 0.14))
    if spray_env < 0.01:
        for ob, *_ in drops:
            ob.location = Vector((0, 0, -500))
            ob.scale = Vector((0.01, 0.01, 0.01))
        return

    # Mouth/fissure origin right at center-front of the vertical split skull fissure!
    head_m = arm.matrix_world @ arm.pose.bones["head"].matrix
    face_center = head_m.translation + (head_m.to_3x3() @ Vector((0.0, 14.0, 0.0)))
    fwd_init = (victim_eye_world - face_center).normalized()
    mouth_origin = face_center + fwd_init * 8.0
    # Aim slightly below the lens (toward victim's chin/chest at Z-14) and cap travel at 76% distance so streams rush past camera cleanly without blocking the face!
    aim_target = victim_eye_world + Vector((0.0, 6.0, -14.0))
    axis = (aim_target - mouth_origin)
    dist = max(25.0, axis.length)
    fwd = axis.normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(fwd.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    right = fwd.cross(up_ref).normalized()
    up = right.cross(fwd).normalized()

    burst = 0.60 + 0.55 * max(
        math.exp(-((t_pin - 1.15) / 0.18) ** 2),
        math.exp(-((t_pin - 1.70) / 0.18) ** 2),
        math.exp(-((t_pin - 2.25) / 0.18) ** 2),
    )
    q_dir = fwd.to_track_quat("Z", "Y")

    for i, (ob, ph, ang, rad, is_stream) in enumerate(drops):
        speed = 2.85 if is_stream else 3.55
        prog = (t_pin * speed + ph) % 1.0
        # Cone widens gracefully outward toward victim while stopping 24cm clear of lens near-plane!
        travel = 0.02 + 0.76 * prog
        spread = rad * (8.0 + 42.0 * prog) * burst
        swirl = ang + t_pin * (2.2 if i % 2 == 0 else -1.8)
        pos = (
            mouth_origin
            + fwd * (dist * travel)
            + right * (math.cos(swirl) * spread)
            + up * (math.sin(swirl) * spread)
            + Vector((0.0, 0.0, -14.0 * prog * prog))
        )
        ob.location = pos
        ob.rotation_euler = q_dir.to_euler()
        env_p = math.sin(math.pi * clamp(prog)) * spray_env * burst
        if is_stream:
            # Sleek viscous pressurized jet ribbons (NOT giant balloons!)
            r_xy = (0.75 + 0.95 * (1.0 - 0.35 * prog)) * env_p
            r_z = (5.2 + 5.8 * prog) * env_p
        else:
            # Fine whipping splatter droplets flanking the jet cone!
            r_xy = (0.55 + 0.85 * prog) * env_p
            r_z = (1.3 + 1.8 * prog) * env_p
        ob.scale = Vector((max(0.04, r_xy), max(0.04, r_xy), max(0.04, r_z)))


def render_all_previews(arm):
    scene = bpy.context.scene
    cam = s11.setup_studio(scene)
    drops = create_liquid_spray_fx_rig(scene)

    def aim(eye, tgt, lens=40.0, res=(540, 620)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.data.type = "PERSP"
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(tgt) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()

    def hide_drops():
        update_liquid_spray_fx(drops, arm, 0.0, Vector((0, -184, 46)))

    # ── 1. Sheet A: 4-Panel Verification of DEFAULT CLOSED HUMAN STATUE FACE across standard clips ─
    hide_drops()
    closed_checks = [
        ("A_SC_Idle_Closed",            0,  (55, -245, 290),  (0, 0, 295),   "1. IDLE DEFAULT (0% CLOSED FACE)"),
        ("A_SC_Chase",                  24, (135, -455, 210), (0, 0, 210),   "2. CHASE SPRINT (0% CLOSED FACE)"),
        ("A_SC_Attack_WideSweep",       38, (60, -520, 190),  (0, -30, 185), "3. RIGHT WIDE SWEEP (0% CLOSED FACE)"),
        ("A_SC_Attack_WideSweep_Combo", 72, (-45, -550, 190), (0, -45, 185), "4. 2-HIT COMBO HIT2 (0% CLOSED FACE)"),
    ]
    for idx, (cname, fr, eye, tgt, _) in enumerate(closed_checks):
        arm.animation_data.action = bpy.data.actions[cname]
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        aim(eye, tgt, lens=46.0 if idx == 0 else 40.0, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"closed_chk_{idx:02d}.png")
        bpy.ops.render.render(write_still=True)

    # Exact `PlayerKnockdownComponent` 1P lying victim eye in Boss local space:
    # Victim actor at y = -112 cm, Victim lying eye at Victim - VictimFwd * 72 cm => (0, -184 cm, Z = 46 cm)!
    EYE_1P_PIN = Vector((0.0, -184.0, 46.0))
    AIM_1P_PIN = Vector((0.0, -96.0, 142.0))

    # ── 2. Sheet B: 8-Panel Full Pounce-Grab-Spray Storyboard (Side + Exact 1P Victim POV!) ─
    pounce_shots = [
        ("A_SC_Pounce_Windup",   26,  (310, -340, 145), (0, 0, 118),  40.0, 0.0,  "1. DEEP CROUCH COIL (0.43s CLOSED)"),
        ("A_SC_Pounce_Windup",   36,  (310, -340, 155), (0, -25, 140),40.0, 0.0,  "2. EXPLOSIVE LAUNCH THRUST (0.60s)"),
        ("A_SC_Pounce_Flight",   18,  (360, -320, 185), (0, -20, 165),38.0, 0.0,  "3. AIRBORNE PINCER LEAP (CLOSED 0%)"),
        ("A_SC_Pounce_PinSpray", 26,  EYE_1P_PIN,       AIM_1P_PIN,   22.0, 0.43, "4. 1P PINNED: CLOSED-FACE STARE (0.43s)"),
        ("A_SC_Pounce_PinSpray", 58,  EYE_1P_PIN,       AIM_1P_PIN,   22.0, 0.97, "5. 1P HORROR: SKULL RIPS OPEN! (0.97s)"),
        ("A_SC_Pounce_PinSpray", 72,  EYE_1P_PIN,       AIM_1P_PIN,   22.0, 1.20, "6. 1P SPRAY: BLACK & CRIMSON ICHOR!"),
        ("A_SC_Pounce_PinSpray", 104, (295, -265, 140), (0, -78, 108), 38.0, 1.73, "7. STRADDLE SPRAY TORRENT (SIDE 3/4)"),
        ("A_SC_Pounce_PinSpray", 186, EYE_1P_PIN,       AIM_1P_PIN,   22.0, 3.10, "8. 1P RELEASE: FACE SNAPS SHUT (0%)"),
    ]
    for i, (cname, fr, eye, tgt, lens, t_pin, _) in enumerate(pounce_shots):
        arm.location = Vector((0, 0, 0))
        arm.animation_data.action = bpy.data.actions[cname]
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        if cname == "A_SC_Pounce_PinSpray":
            update_liquid_spray_fx(drops, arm, t_pin, EYE_1P_PIN)
        else:
            hide_drops()
        aim(eye, tgt, lens=lens, res=(540, 620))
        scene.render.filepath = str(SCRATCH_DIR / f"pounce_sheet_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    # ── 3. GIF 1: Continuous Full Pounce Sequence (Side 3/4 with REAL parabolic leap trajectory!) ─
    # Timeline: 0.00..0.60s Windup (at Y=+420) -> 0.60..1.25s Parabolic Leap (Y=+420 -> Y=0, arc Z=+120!)
    #           -> 1.25..4.65s Pin + Closed Stare + Skull Split + Black/Red Spray + Release (at Y=0)!
    # Sample 56 frames across 4.65s (83 ms/frame = 1:1 real time!)
    act_wu = bpy.data.actions["A_SC_Pounce_Windup"]
    act_fl = bpy.data.actions["A_SC_Pounce_Flight"]
    act_pn = bpy.data.actions["A_SC_Pounce_PinSpray"]

    gif_side_frames = []
    gif_1p_frames = []
    n_full = 58
    total_full_s = 4.65

    for k in range(n_full):
        gt = (k / float(n_full - 1)) * total_full_s
        if gt < 0.60:
            arm.location = Vector((0.0, 380.0, 0.0))
            arm.animation_data.action = act_wu
            scene.frame_set(int(round((gt / 0.60) * (OUT_T_WINDUP - 1))))
            bpy.context.view_layer.update()
            hide_drops()
            t_pin_local = -1.0
        elif gt < 1.25:
            u_fl = (gt - 0.60) / 0.65
            # Authentic ballistic parabola from Y=+380 to Y=0 with 105cm mid-air jump apex!
            arm.location = Vector((0.0, 380.0 * (1.0 - u_fl), 105.0 * 4.0 * u_fl * (1.0 - u_fl)))
            arm.animation_data.action = act_fl
            scene.frame_set(int(round(u_fl * (OUT_T_FLIGHT - 1))))
            bpy.context.view_layer.update()
            hide_drops()
            t_pin_local = -1.0
        else:
            t_pin_local = min(3.40, gt - 1.25)
            arm.location = Vector((0.0, 0.0, 0.0))
            arm.animation_data.action = act_pn
            scene.frame_set(int(round((t_pin_local / 3.40) * (OUT_T_PIN - 1))))
            bpy.context.view_layer.update()
            update_liquid_spray_fx(drops, arm, t_pin_local, EYE_1P_PIN)

        # Render Side 3/4 wide action cam tracking the entire leap & pin!
        cam_y_track = knots_val(gt, [(0.0, 210.0), (0.60, 200.0), (1.25, -55.0), (4.65, -60.0)])
        aim((485, cam_y_track - 190, 185), (0, cam_y_track, 122), lens=34.0, res=(384, 384))
        ps = SCRATCH_DIR / f"full_side_{k:03d}.png"
        scene.render.filepath = str(ps); bpy.ops.render.render(write_still=True)
        gif_side_frames.append((str(ps), gt, t_pin_local))

        # Render TRUE SIMULATED PLAYER 1P FIRST-PERSON CAMERA (exact PlayerKnockdownComponent curves!):
        stand_eye = Vector((0.0, -112.0, 165.0))
        if gt < 1.25:
            head_w = (arm.matrix_world @ arm.pose.bones["head"].matrix).translation.copy()
            eye_1p = stand_eye
            tgt_1p = Vector((0.0, head_w.y, clamp(head_w.z - 15.0, 110.0, 265.0)))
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

    # ── 4. GIF 3: Dedicated High-FPS 1P Pin & Black/Crimson Liquid Spray Close-up (46 frames / 3.40s) ─
    arm.location = Vector((0.0, 0.0, 0.0))
    arm.animation_data.action = act_pn
    pin_1p_frames = []
    n_pin_gif = 46
    for k in range(n_pin_gif):
        tp = (k / float(n_pin_gif - 1)) * 3.40
        scene.frame_set(int(round((tp / 3.40) * (OUT_T_PIN - 1))))
        bpy.context.view_layer.update()
        update_liquid_spray_fx(drops, arm, tp, EYE_1P_PIN)
        fall_a = sstep((tp - 0.04) / 0.44)
        eye_p = Vector((0.0, -138.0, 110.0)).lerp(EYE_1P_PIN, fall_a)
        aim(eye_p, AIM_1P_PIN, lens=22.0, res=(384, 420))
        pp = SCRATCH_DIR / f"pin_1p_{k:03d}.png"
        scene.render.filepath = str(pp); bpy.ops.render.render(write_still=True)
        pin_1p_frames.append((str(pp), tp))

    (SCRATCH_DIR / "pounce_meta.json").write_text(
        json.dumps(
            {
                "closed_labels": [x[4] for x in closed_checks],
                "pounce_labels": [x[6] for x in pounce_shots],
                "gif_side": gif_side_frames,
                "gif_1p": gif_1p_frames,
                "gif_pin_1p": pin_1p_frames,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("[ALL CLOSED-FACE + POUNCE-GRAB-SPRAY RENDERS DONE!]", flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ANIMS_BLEND))
    arm = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_SteleCantor"]
    rest_mat = {b.name: b.matrix_local.copy() for b in arm.data.bones}

    # 1) Enforce 100% CLOSED HUMAN STATUE FACE as default across all standard clips!
    for cname in DEFAULT_CLOSED_CLIPS:
        force_action_closed_face(arm, rest_mat, cname)

    # 2) Build & export the 3 MimicSprite-style Pounce Grab + Abyssal Spray clips!
    h = RigHelper(arm, body)
    st_wu = build_pounce_windup(h)
    wu_end = sample_action_pose(arm, st_wu["action"], OUT_T_WINDUP - 1)
    st_fl = build_pounce_flight(h, wu_end)
    st_pn = build_pounce_pin_spray(h)

    # 3) Atomically save spotless master blend BEFORE spawning preview liquid meshes!
    arm.location = Vector((0, 0, 0))
    for a in bpy.data.actions:
        a.use_fake_user = True
    tmp_blend = ANIMS_BLEND.with_name(ANIMS_BLEND.stem + "_tmp.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_blend))
    shutil.move(str(tmp_blend), str(ANIMS_BLEND))

    # 4) Update motion_contract_v1.json with default closed form & full Pounce Grab + SAN Spray contract!
    contract_path = RECEIPTS_DIR / "motion_contract_v1.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    contract["default_form"] = "closed_statue_face"
    contract["default_idle"] = "A_SC_Idle_Closed"
    contract["pounce_grab_contract"] = {
        "reference_architecture": "AMimicSpriteBoss (MimicSpritePounce.cpp) + UPlayerKnockdownComponent::BeginPinnedKnockdown + USymbioticHeartGrabComponent::ApplyUnblockableMagicAndSanity",
        "phases": ["Windup (0.60s)", "Flight (ballistic 0.50..0.82s)", "PinSpray (3.40s)", "Whiff (0.95s)", "Recover (0.55s)"],
        "boss_pin_standoff_cm": 112.0,
        "victim_1p_lying_eye_offset_cm": [-72.0, 0.0, 46.0],
        "captor_steady_aim_offset_local_cm": [96.0, 0.0, 142.0],
        "spray_window_s": [1.05, 2.65],
        "spray_burst_times_s": [1.15, 1.70, 2.25],
        "damage_type": "MagicDamage (CoreCombatFormula::Defense mdef + MagicVulnerabilityMultiplier + UCombatDirectDamage)",
        "sanity_drain": "UFPSSurvivalComponent::ApplySanityDamage per spray burst",
        "vfx": "Pitch-black tar (#080305) + arterial-crimson ichor (#7A050A) pressurized cone emitted from split skull chasm downward onto 1P camera + dark-red SAN screen-edge vignette",
    }
    contract["clips"]["A_SC_Pounce_Windup"] = {
        "frames": st_wu["frames"], "duration_s": st_wu["duration_s"], "loop": False,
        "default_face": "closed_0pct",
        "max_floor_err_cm": st_wu["max_floor_err_cm"],
        "l_sole_max_cm": st_wu["l_sole_max_cm"], "r_sole_max_cm": st_wu["r_sole_max_cm"],
        "fbx": st_wu["fbx"],
        "description": "投技·阶段 1 下蹲蓄力与爆发蹬地起跳（全程闭合石像人脸 0%，骨盆下压 -68cm 积蓄势能，末 6 帧爆发蹬出）",
    }
    contract["clips"]["A_SC_Pounce_Flight"] = {
        "frames": st_fl["frames"], "duration_s": st_fl["duration_s"], "loop": False,
        "default_face": "closed_0pct",
        "fbx": st_fl["fbx"],
        "description": "投技·阶段 2 爆发飞扑滞空（全程闭合石像人脸 0%，双巨臂与三十蛛爪前扑钳抓，适配 UE5 LaunchCharacter 弹道飞扑）",
    }
    contract["clips"]["A_SC_Pounce_PinSpray"] = {
        "frames": st_pn["frames"], "duration_s": st_pn["duration_s"], "loop": False,
        "face_arc": "0% closed (0..0.65s) -> violent split 125% (0.65..1.04s) -> 3-burst spray (1.05..2.65s) -> snap-shut 0% (2.66..3.04s)",
        "spray_burst_times_s": [1.15, 1.70, 2.25],
        "max_floor_err_cm": st_pn["max_floor_err_cm"],
        "l_sole_max_cm": st_pn["l_sole_max_cm"], "r_sole_max_cm": st_pn["r_sole_max_cm"],
        "fbx": st_pn["fbx"],
        "description": "投技·阶段 3 扑倒压制→正脸裂颅→黑红渊液喷射（复刻拟态魔晶 PlayerKnockdownComponent 1P 仰躺锁头镜头；0.65s 闭合石像歪头凝视后当面裂颅，三段喷射黑红液体造成魔法伤害与降 SAN，末段咔嚓闭合复归石像人脸并推起释放）",
    }
    contract_path.write_text(json.dumps(contract, ensure_ascii=False, indent=2), encoding="utf-8")

    # 5) Render QA sheets + 3 real-time GIFs with 3D black & crimson liquid jets!
    render_all_previews(arm)


if __name__ == "__main__":
    main()
